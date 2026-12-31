# Chat API

A small FastAPI app that stores users, friend requests, and messages in SQLite. The API lives in `src/chat_api.py`. See [RoadMap.md](RoadMap.md) for the four phases.

## Run Phase 1 locally

From the project directory, start the server with `uv`.

```bash
uv run uvicorn --app-dir src chat_api:app --reload
```

Open the [interactive API docs](http://127.0.0.1:8000/docs) or use `curl`. The API creates `chat.db` on first startup and keeps the data between restarts. This phase uses test user IDs in place of a login so you can practice the REST flow locally.

## Try a conversation

Start with a health check and create two users.

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/users -H 'Content-Type: application/json' -d '{"username":"alice"}'
curl http://127.0.0.1:8000/users -H 'Content-Type: application/json' -d '{"username":"bob"}'
```

The examples below use user IDs `1` and `2` and friend request ID `1`. Use the IDs from your responses if your database already has data. Alice sends a request and Bob finds and accepts it.

```bash
curl http://127.0.0.1:8000/friend-requests -H 'Content-Type: application/json' -d '{"sender_id":1,"recipient_id":2}'
curl 'http://127.0.0.1:8000/friend-requests?user_id=2'
curl http://127.0.0.1:8000/friend-requests/1/accept -H 'Content-Type: application/json' -d '{"user_id":2}'
```

Now both users can send messages and read the same conversation in order.

```bash
curl http://127.0.0.1:8000/messages -H 'Content-Type: application/json' -d '{"sender_id":1,"recipient_id":2,"text":"Hi Bob"}'
curl http://127.0.0.1:8000/messages -H 'Content-Type: application/json' -d '{"sender_id":2,"recipient_id":1,"text":"Hey Alice"}'
curl 'http://127.0.0.1:8000/messages?user_id=2&friend_id=1'
```
