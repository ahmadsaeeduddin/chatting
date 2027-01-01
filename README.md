# Chat API

A small FastAPI app that stores users, friend requests, and messages in SQLite. The API lives in `src/chat_api.py`. See [RoadMap.md](RoadMap.md) for the four phases.

## Run locally

From the project directory, start the server with `uv`.

```bash
uv run uvicorn --app-dir src chat_api:app --reload
```

Open the [chat app](http://127.0.0.1:8000/) or the [interactive API docs](http://127.0.0.1:8000/docs). The API creates `chat.db` on first startup and keeps the data between local restarts.

## Run Phase 2 with Docker

Start Docker, then build and start the app from the project directory.

```bash
docker compose up --build --detach --wait
docker compose ps
docker compose logs --follow server
```

Open the [chat app](http://127.0.0.1:6969/) or [API docs](http://127.0.0.1:6969/docs). Compose publishes the app on localhost.

To practice persistence, send a message and recreate the container.

```bash
docker compose down
docker compose up --detach --wait
```

Open the conversation again and check that the message is still there. The `chat-data` volume holds Docker's SQLite database at `/data/chat.db`. It is separate from the `chat.db` file used by the local `uv` command.

## Open Relay on a phone

Connect the laptop and phone to the same trusted Wi-Fi. On the laptop, start Relay in Wi-Fi mode.

```bash
bash start-lan.sh
```

Open the [QR page on the laptop](http://127.0.0.1:6969/connect) and scan it with the phone's camera. Use the sign-in page that opens to create or access an account. The laptop and phone use the same database. Wi-Fi mode uses HTTP on your local network.

Run `bash start-lan.sh` again if your laptop's Wi-Fi address changes. You can also pass the laptop's Wi-Fi IPv4 address as the first argument to select it directly. To return to laptop-only access, run `docker compose up --detach --wait`.

## Publish and deploy a release

1. Create a Docker Hub repository named `relay`. In Docker Hub, create a personal access token with Read & Write repository access.
2. In GitHub, open **Settings → Secrets and variables → Actions**. Add `DOCKERHUB_USERNAME` under **Variables** and `DOCKERHUB_TOKEN` under **Secrets**. Enter the token directly in GitHub.
3. Merge your changes into `main`. After the smoke checks pass, Actions publishes that same image under `docker.io/YOUR_DOCKERHUB_USERNAME/relay:COMMIT_SHA`. The run summary includes the full image name and the laptop command.
4. On the laptop, copy the command from the Actions summary. If the Docker Hub repository is private, run `docker login` on the laptop first.

```bash
bash start-lan.sh --image docker.io/YOUR_DOCKERHUB_USERNAME/relay:COMMIT_SHA
docker compose logs --follow --timestamps server
```

The launcher pulls the release, replaces the container, and waits for `/health`. It uses the existing `chat-data` volume and keeps the Wi-Fi QR page available. To roll back, run the same command with the previous successful image tag.

## Try a conversation

1. Choose **Create an account**, pick a username, and enter a password of at least 15 characters.
2. Have your friend create an account in their browser. To test both accounts yourself, use a normal window for one and a private window for the other.
3. Search for your friend's username under **People** and choose **Add**. Your friend can accept under **Requests**.
4. Open the conversation under **Chats** to exchange messages. Use **Sign out** when you are done.

Older test users and messages stay in SQLite. Test usernames are reserved because those profiles were created without passwords. Choose a new username when registering.

For the API, `POST /auth/register` creates an account and `POST /auth/login` starts a session. Send `username` and `password` as JSON. Keep the session cookie for subsequent calls and send `X-Relay-Request: 1` on POST requests. `GET /users` lists registered usernames and IDs for finding friends. To send a friend request or message, pass the recipient's ID. The API gets the sender from the session.
