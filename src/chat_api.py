import sqlite3
from collections.abc import Iterator
from contextlib import asynccontextmanager, closing, contextmanager
from hashlib import scrypt, sha256
from io import BytesIO
from os import environ
from pathlib import Path
from secrets import compare_digest, token_bytes, token_urlsafe
from time import time
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr, StringConstraints
from qrcode import make as make_qr
from qrcode.image.pure import PyPNGImage

DatabaseId = Annotated[int, Field(gt=0, le=2**63 - 1)]
WEB_DIR = Path(__file__).with_name("web")
DB_PATH = Path(environ.get("CHAT_DB_PATH", "chat.db"))
LAN_URL = environ.get("RELAY_LAN_URL") or None
SESSION_COOKIE = "relay_session"
SESSION_SECONDS = 7 * 24 * 60 * 60
USERNAME = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=50,
                                            pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]*$")]


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(DB_PATH)) as connection, connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with database() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS credentials (
                user_id INTEGER PRIMARY KEY REFERENCES users(id),
                salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token_hash BLOB PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES credentials(user_id),
                expires_at INTEGER NOT NULL
            );

            CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires_at);

            CREATE TABLE IF NOT EXISTS auth_attempts (
                client TEXT PRIMARY KEY,
                minute INTEGER NOT NULL,
                attempts INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS friend_requests (
                id INTEGER PRIMARY KEY,
                sender_id INTEGER NOT NULL REFERENCES users(id),
                recipient_id INTEGER NOT NULL REFERENCES users(id),
                accepted INTEGER NOT NULL DEFAULT 0
            );

            CREATE UNIQUE INDEX IF NOT EXISTS one_request_per_pair
            ON friend_requests (min(sender_id, recipient_id), max(sender_id, recipient_id));

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY,
                sender_id INTEGER NOT NULL REFERENCES users(id),
                recipient_id INTEGER NOT NULL REFERENCES users(id),
                text TEXT NOT NULL,
                sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)
    yield


app = FastAPI(title="Chat API", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.get("/", include_in_schema=False)
def chat_ui():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/connect", include_in_schema=False)
def connect_phone():
    return FileResponse(WEB_DIR / "connect.html")


@app.get("/connect/config", include_in_schema=False)
def connect_config():
    return JSONResponse({"url": LAN_URL}, headers={"Cache-Control": "no-store"})


@app.get("/connect/qr.png", include_in_schema=False)
def connect_qr():
    if LAN_URL is None:
        raise HTTPException(404, "Wi-Fi sharing is off")
    image = BytesIO()
    make_qr(LAN_URL, image_factory=PyPNGImage).save(image)
    return Response(image.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


class Credentials(BaseModel):
    username: USERNAME
    password: SecretStr


class FriendRequest(BaseModel):
    recipient_id: DatabaseId


class Message(BaseModel):
    recipient_id: DatabaseId
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path in {"/auth/register", "/auth/login"}:
        return JSONResponse({"detail": "Enter a valid username and password."}, status_code=422)
    return await request_validation_exception_handler(request, exc)


def require_write_header(x_relay_request: Annotated[str | None, Header()] = None):
    if x_relay_request != "1":
        raise HTTPException(403, "Send X-Relay-Request: 1 for write requests")


WRITE_REQUEST = [Depends(require_write_header)]


def limit_auth_attempts(request: Request):
    client = request.client.host if request.client else "unknown"
    now = int(time())
    minute = now // 60
    with database() as connection:
        connection.execute("DELETE FROM auth_attempts WHERE minute < ?", (minute,))
        cursor = connection.execute(
            """
            INSERT INTO auth_attempts (client, minute, attempts) VALUES (?, ?, 1)
            ON CONFLICT(client) DO UPDATE SET attempts = attempts + 1 WHERE attempts < 20
            """,
            (client, minute),
        )
        if cursor.rowcount == 0:
            raise HTTPException(429, "Too many attempts. Try again in a minute.",
                                headers={"Retry-After": str(60 - now % 60)})


def password_hash(password: str, salt: bytes) -> bytes:
    return scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024**2, dklen=32)


def session_hash(request: Request) -> bytes | None:
    token = request.cookies.get(SESSION_COOKIE, "")
    if len(token) != 43 or not token.isascii():
        return None
    return sha256(token.encode()).digest()


def create_session(connection: sqlite3.Connection, user_id: int, request: Request, response: Response):
    token = token_urlsafe(32)
    now = int(time())
    connection.execute("DELETE FROM sessions WHERE expires_at <= ? OR token_hash = ?", (now, session_hash(request)))
    connection.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (sha256(token.encode()).digest(), user_id, now + SESSION_SECONDS),
    )
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
                        samesite="strict", secure=request.url.scheme == "https")


def signed_in_user(request: Request, response: Response,
                   x_relay_user: Annotated[str | None, Header()] = None) -> sqlite3.Row:
    token_hash = session_hash(request)
    if token_hash is None:
        raise HTTPException(401, "Sign in to continue")
    with database() as connection:
        user = connection.execute(
            """
            SELECT users.id, users.username FROM sessions JOIN users ON users.id = sessions.user_id
            WHERE token_hash = ? AND expires_at > ?
            """,
            (token_hash, int(time())),
        ).fetchone()
    if user is None:
        raise HTTPException(401, "Sign in to continue")
    if x_relay_user is not None and x_relay_user != str(user["id"]):
        raise HTTPException(409, "The signed-in account changed. Refresh and try again.")
    response.headers["Cache-Control"] = "no-store"
    return user


SignedInUser = Annotated[sqlite3.Row, Depends(signed_in_user)]


def require_friendship(connection: sqlite3.Connection, user_id: int, friend_id: int) -> None:
    request = connection.execute(
        """
        SELECT id FROM friend_requests
        WHERE accepted = 1 AND (
            (sender_id = ? AND recipient_id = ?) OR (sender_id = ? AND recipient_id = ?)
        )
        """,
        (user_id, friend_id, friend_id, user_id),
    ).fetchone()
    if request is None:
        raise HTTPException(403, "Accept a friend request before chatting")


@app.get("/health")
def health():
    try:
        with database() as connection:
            connection.execute("SELECT id FROM users LIMIT 1").fetchone()
    except sqlite3.Error:
        raise HTTPException(503, "Database unavailable")
    return {"status": "ok"}


@app.post("/auth/register", status_code=201, dependencies=WRITE_REQUEST)
def register(credentials: Credentials, request: Request, response: Response):
    password = credentials.password.get_secret_value()
    if not 15 <= len(password) <= 128:
        raise HTTPException(422, "Use between 15 and 128 characters for the password")
    limit_auth_attempts(request)
    salt = token_bytes(16)
    digest = password_hash(password, salt)
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT id FROM users WHERE username = ? COLLATE NOCASE",
                              (credentials.username,)).fetchone():
            raise HTTPException(409, "Username already exists")
        user_id = connection.execute("INSERT INTO users (username) VALUES (?)", (credentials.username,)).lastrowid
        connection.execute("INSERT INTO credentials (user_id, salt, password_hash) VALUES (?, ?, ?)",
                           (user_id, salt, digest))
        create_session(connection, user_id, request, response)
        return {"id": user_id, "username": credentials.username}


@app.post("/auth/login", dependencies=WRITE_REQUEST)
def login(credentials: Credentials, request: Request, response: Response):
    password = credentials.password.get_secret_value()
    if not 15 <= len(password) <= 128:
        raise HTTPException(401, "Incorrect username or password")
    limit_auth_attempts(request)
    with database() as connection:
        user = connection.execute(
            """
            SELECT users.id, users.username, credentials.salt, credentials.password_hash
            FROM users JOIN credentials ON credentials.user_id = users.id
            WHERE users.username = ? COLLATE NOCASE
            """,
            (credentials.username,),
        ).fetchone()
        salt = user["salt"] if user else bytes(16)
        expected = user["password_hash"] if user else bytes(32)
        if not compare_digest(password_hash(password, salt), expected) or user is None:
            raise HTTPException(401, "Incorrect username or password")
        create_session(connection, user["id"], request, response)
        return {"id": user["id"], "username": user["username"]}


@app.get("/auth/me")
def current_user(user: SignedInUser):
    return dict(user)


@app.post("/auth/logout", status_code=204, dependencies=WRITE_REQUEST)
def logout(request: Request, response: Response, _user: SignedInUser):
    with database() as connection:
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (session_hash(request),))
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="strict", secure=request.url.scheme == "https")


@app.get("/users")
def list_users(_user: SignedInUser):
    with database() as connection:
        users = connection.execute(
            "SELECT id, username FROM users JOIN credentials ON credentials.user_id = users.id ORDER BY username, id"
        )
        return [dict(user) for user in users]


@app.post("/friend-requests", status_code=201, dependencies=WRITE_REQUEST)
def send_friend_request(request: FriendRequest, user: SignedInUser):
    if user["id"] == request.recipient_id:
        raise HTTPException(400, "Choose another user")

    with database() as connection:
        recipient = connection.execute("SELECT user_id FROM credentials WHERE user_id = ?",
                                       (request.recipient_id,)).fetchone()
        if recipient is None:
            raise HTTPException(404, "User does not exist")

        cursor = connection.execute(
            """
            INSERT INTO friend_requests (sender_id, recipient_id) VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            (user["id"], request.recipient_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(409, "A friend request already exists for these users")
        return {"id": cursor.lastrowid}


@app.get("/friend-requests")
def list_friend_requests(user: SignedInUser, include_all: bool = False):
    user_id = user["id"]
    with database() as connection:
        if include_all:
            requests = connection.execute(
                """
                SELECT id, sender_id, recipient_id, accepted FROM friend_requests
                WHERE sender_id = ? OR recipient_id = ? ORDER BY id
                """,
                (user_id, user_id),
            )
            return [dict(request) for request in requests]

        requests = connection.execute(
            "SELECT id, sender_id FROM friend_requests WHERE recipient_id = ? AND accepted = 0 ORDER BY id",
            (user_id,),
        )
        return [dict(request) for request in requests]


@app.post("/friend-requests/{request_id}/accept", dependencies=WRITE_REQUEST)
def accept_friend_request(request_id: DatabaseId, user: SignedInUser):
    with database() as connection:
        cursor = connection.execute(
            "UPDATE friend_requests SET accepted = 1 WHERE id = ? AND recipient_id = ?",
            (request_id, user["id"]),
        )
        if cursor.rowcount == 0:
            raise HTTPException(404, "Friend request not found for this user")
        return {"id": request_id, "accepted": True}


@app.post("/messages", status_code=201, dependencies=WRITE_REQUEST)
def send_message(message: Message, user: SignedInUser):
    with database() as connection:
        require_friendship(connection, user["id"], message.recipient_id)
        cursor = connection.execute(
            "INSERT INTO messages (sender_id, recipient_id, text) VALUES (?, ?, ?)",
            (user["id"], message.recipient_id, message.text),
        )
        return {"id": cursor.lastrowid}


@app.get("/messages")
def read_conversation(friend_id: DatabaseId, user: SignedInUser):
    user_id = user["id"]
    with database() as connection:
        require_friendship(connection, user_id, friend_id)
        messages = connection.execute(
            """
            SELECT id, sender_id, recipient_id, text, sent_at FROM messages
            WHERE (sender_id = ? AND recipient_id = ?) OR (sender_id = ? AND recipient_id = ?)
            ORDER BY id
            """,
            (user_id, friend_id, friend_id, user_id),
        )
        return [dict(message) for message in messages]
