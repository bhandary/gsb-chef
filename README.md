# GSB Chef

A Gaud Saraswat Brahmin Konkani chef. Tell it which ingredients you have left over and it searches for recipes.

The Python agent is served with the LangGraph dev server. The browser UI in `web/` is [Agent Chat UI](https://github.com/langchain-ai/agent-chat-ui) at commit `2624b821a4542e115a7e8eb8917e4cfb42397ce6` (MIT, Copyright (c) 2025 Brace Sproul; see `web/LICENSE`), with Google sign-in and per-account API key settings added.

## Requirements

- Python 3.11 or newer
- Node.js 22
- pnpm 10.5.1 (declared in `web/package.json`)

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

cd web
pnpm install
cp .env.example .env
cd ..
```

Generate `GSB_ENCRYPTION_KEY` and `GSB_SERVICE_TOKEN` and put them in the root `.env`:

```bash
python -c "import os, base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

`.env` files are local. Do not commit them.

Google sign-in is required. Follow [docs/google-oauth-setup.md](docs/google-oauth-setup.md) to create the OAuth client, then set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `APP_BASE_URL`.

## Run

Start each process in its own terminal from the repository root, with the virtualenv active for the Python commands.

```bash
python -m auth_app
```

```bash
langgraph dev
```

```bash
cd web && pnpm dev
```

Open http://localhost:3000 (or http://127.0.0.1:3000; register both Google redirect URIs).

1. Sign in with Google.
2. Open the gear icon and enter an OpenAI API key and a Tavily API key for this account.
3. Send a message listing leftover ingredients.

The graph id is `agent`. The browser talks to the web origin `/api` proxy. The Next.js server forwards those requests to the LangGraph server at http://127.0.0.1:2024.

## Accounts

Sign-in is Google only. The auth server listens on http://127.0.0.1:8000. The chat page calls it through the Next.js routes under `/api/auth`, which keep the session cookie on the UI origin.

Google sign-in uses Authlib's OpenID Connect authorization-code flow with PKCE. The web origin sets an HttpOnly `gsb_oauth` cookie bound to OAuth `state`. The auth server checks that binder, then `state`, `nonce`, and the ID token signature, issuer (`https://accounts.google.com`), audience, and expiry against Google's discovery document, and it requires `email_verified`. The requested scopes are `openid`, `email`, and `profile`. A first login creates the user. Returning users are matched by Google `sub`, then by an already-verified email. The browser then gets an httpOnly `gsb_session` cookie (`Secure` except on local http). The server stores only the SHA-256 hash of that session token. Sessions last 14 days and rotate on each Google login.

The redirect URI is `${APP_BASE_URL}/api/auth/google/callback` on the web origin, because the browser never calls the auth port directly. Do not set `GOOGLE_DISCOVERY_URL` or `GSB_TEST_MODE`; they exist so tests can serve a local discovery document.

Email verification links and SMTP are not used. Password sign-up is not used.

The chat page requires a session. The Next.js `/api` proxy checks `gsb_session` with the auth server before it forwards anything to LangGraph, and it returns 401 `{"error":"Sign in required."}` when the cookie is missing or rejected. The LangGraph port itself still accepts requests that reach it directly; do not expose that port.

## API keys

Each user stores their own OpenAI and Tavily keys on the auth server. They are encrypted at rest with AES-256-GCM using `GSB_ENCRYPTION_KEY`. The settings UI shows only whether a key is set and, at most, its last four characters. APIs that the browser calls never return plaintext keys.

The Next.js proxy attaches the session to LangGraph requests. The agent service loads that user's keys from `GET /auth/keys/material` on the auth server, sending `GSB_SERVICE_TOKEN`. Auth and the agent both refuse to start if that token is missing or shorter than 32 characters. Keys stay in process memory for about 15 minutes, keyed by a random id. They are not written into LangGraph run config. There is no fallback to `OPENAI_API_KEY` or `TAVILY_API_KEY` on the agent. If a key is missing, the chef returns an error that tells the user to add it in Settings. The auth origin is public, so do not treat a session cookie on that host as enough to read decrypted keys.

Leave `LANGSMITH_TRACING` false unless you want traces to leave the machine.

## Feedback

Each finished chef reply can be marked thumbs up or thumbs down. The buttons call `POST /api/feedback` on the web origin. That route checks the `gsb_session` cookie, then the auth server checks the same session again and calls `langsmith.Client.create_feedback` with `key="user_sentiment"`, `score=1` for liked and `score=0` for disliked, and `trace_id` set to the LangGraph run id. Clicking the selected thumb again only clears the highlight. Nothing is sent.

The trace id is the run id LangGraph assigns to that reply:

- While the reply is streaming, `useStream`'s `onCreated` callback receives `{ run_id, thread_id }`. The UI remembers that run id for assistant messages that appear during the run.
- After a reload, the stream provider reads the LangGraph `useStream().history` checkpoint list and uses `metadata.run_id` from the earliest checkpoint that still contains that assistant message. A normal run writes the run id on the checkpoint that first stores the reply. That getter is not copied when the stream object is spread, so the provider reads it directly.
- `getMessagesMetadata(message).streamMetadata.run_id` is used only when the two sources above are absent. That field is the id attached to the streamed message and is not kept after a reload.

LangSmith treats that root run id as the trace id when `LANGSMITH_TRACING=true`. Set `LANGSMITH_API_KEY` as well. Both stay in the server environment. If either is missing, the buttons still show when a run id is known, and the server responds `503` with `{"error":"feedback not configured"}`. The key is not included in that response.

The auth server resolves the project with `langsmith.utils.get_tracer_project` (`LANGSMITH_PROJECT`, or the SDK default name `default` when that is unset), looks the project up once with `read_project`, and passes its id as `session_id` on `create_feedback`. The agent server and the auth server must use the same `LANGSMITH_PROJECT`, so the feedback lands on the project that holds the trace. If that lookup fails, the click is still sent without a project id.

## Tests

```bash
source .venv/bin/activate
pytest
```

The UI typecheck, lint, and production build:

```bash
cd web
pnpm exec tsc --noEmit
pnpm lint
env -u CURSOR_AGENT pnpm build
```
