# Chat API learning roadmap

Build a small Python REST API for two people to add each other as friends and exchange messages. An admin uses the same API to manage users, inspect activity, and check service health. Use the app to practice Docker, deployment, and maintenance.

## Phase 1 — Build the REST API locally

- Start with one FastAPI file, one SQLite database, and `GET /health`.
- Add endpoints to create users, send and accept friend requests, send a message to a friend, and read a conversation. Use two test user IDs while learning the flow locally.
- **Done when** you can use `curl` or the FastAPI docs to create two users, add them as friends, and exchange messages.

## Phase 2 — Run it with Docker

- Update the existing Dockerfile to start the API. Use Docker Compose to publish the port and mount a volume for the SQLite database.
- Practice building the image, starting and stopping the container, and reading its logs.
- **Done when** the same requests work through Docker and your messages survive recreating the container.

## Phase 3 — Deploy and update it

- Add registration and login before exposing the API publicly. Use the signed-in user's identity for friend and message actions. Regular users can read only their own conversations.
- Set up one admin account. Add `/admin` endpoints to create and list users, view friend requests, and read any conversation. Require the admin role for these endpoints and exercise them with `curl` or the FastAPI docs.
- Pick a host when we reach this phase. Deploy one container with HTTPS, persistent storage, and secrets supplied through the deployment environment.
- **Done when** two accounts can chat over HTTPS, the admin can create a user and inspect a conversation, regular users get `403` on admin endpoints, and you can roll back a deployment.

## Phase 4 — Monitor and maintain it

- Record request counts, response times, and errors. Add an uptime check for `/health` and practice diagnosing a failure from the logs.
- Add `GET /admin/stats` to show user, friendship, and message counts alongside request and error counts. Use `/health` to check whether the API and database are responding.
- Limit message sends per user and return HTTP `429` when the limit is reached. Back up SQLite and practice restoring it.
- **Done when** you can send a message and see the count increase, verify the rate limit, detect an outage, and restore messages from a backup.
