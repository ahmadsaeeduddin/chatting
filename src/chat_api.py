import sqlite3
from collections.abc import Iterator
from contextlib import asynccontextmanager, closing, contextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, StringConstraints

DatabaseId = Annotated[int, Field(gt=0, le=2**63 - 1)]


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect("chat.db")) as connection, connection:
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


class User(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class FriendRequest(BaseModel):
    sender_id: DatabaseId
    recipient_id: DatabaseId


class AcceptFriendRequest(BaseModel):
    user_id: DatabaseId


class Message(BaseModel):
    sender_id: DatabaseId
    recipient_id: DatabaseId
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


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


@app.post("/users", status_code=201)
def create_user(user: User):
    with database() as connection:
        cursor = connection.execute(
            "INSERT INTO users (username) VALUES (?) ON CONFLICT(username) DO NOTHING",
            (user.username,),
        )
        if cursor.rowcount == 0:
            raise HTTPException(409, "Username already exists")
        return {"id": cursor.lastrowid, "username": user.username}


@app.post("/friend-requests", status_code=201)
def send_friend_request(request: FriendRequest):
    if request.sender_id == request.recipient_id:
        raise HTTPException(400, "Choose another user")

    with database() as connection:
        user_count = connection.execute(
            "SELECT COUNT(*) FROM users WHERE id IN (?, ?)",
            (request.sender_id, request.recipient_id),
        ).fetchone()[0]
        if user_count != 2:
            raise HTTPException(404, "User does not exist")

        cursor = connection.execute(
            """
            INSERT INTO friend_requests (sender_id, recipient_id) VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            (request.sender_id, request.recipient_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(409, "A friend request already exists for these users")
        return {"id": cursor.lastrowid}


@app.get("/friend-requests")
def list_incoming_requests(user_id: DatabaseId):
    with database() as connection:
        requests = connection.execute(
            "SELECT id, sender_id FROM friend_requests WHERE recipient_id = ? AND accepted = 0 ORDER BY id",
            (user_id,),
        )
        return [dict(request) for request in requests]


@app.post("/friend-requests/{request_id}/accept")
def accept_friend_request(request_id: DatabaseId, acceptance: AcceptFriendRequest):
    with database() as connection:
        cursor = connection.execute(
            "UPDATE friend_requests SET accepted = 1 WHERE id = ? AND recipient_id = ?",
            (request_id, acceptance.user_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(404, "Friend request not found for this user")
        return {"id": request_id, "accepted": True}


@app.post("/messages", status_code=201)
def send_message(message: Message):
    with database() as connection:
        require_friendship(connection, message.sender_id, message.recipient_id)
        cursor = connection.execute(
            "INSERT INTO messages (sender_id, recipient_id, text) VALUES (?, ?, ?)",
            (message.sender_id, message.recipient_id, message.text),
        )
        return {"id": cursor.lastrowid}


@app.get("/messages")
def read_conversation(user_id: DatabaseId, friend_id: DatabaseId):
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
