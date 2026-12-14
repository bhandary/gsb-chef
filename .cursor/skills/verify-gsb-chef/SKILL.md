---
name: verify-gsb-chef
description: Drive the real GSB Chef app (browser chat UI in web/, auth_app on SQLite, LangGraph agent) and prove behavior with evidence. Use when a change can affect Google sign-in, the session gate, the chef chat, the gear-menu API keys, the missing-key error, or thumbs feedback, and when you need a recorded browser path instead of a unit test.
---

# Verify gsb-chef

Drive the running app the way a user does. Product commands live in the root `README.md`. The helpers below pin host, port, an empty auth database, throwaway secrets, and log delivery so a proof does not share `data/auth.db` and never talks to Railway or https://web-production-346c6.up.railway.app.

Keep this map current with `/maintain-verification-skill`.

## Side by side

Two instances cannot run side by side.

- Auth listens on `127.0.0.1:8000` (`AUTH_HOST`, `AUTH_PORT`). The UI proxies with `AUTH_API_URL=http://127.0.0.1:8000`.
- `langgraph dev` listens on `127.0.0.1:2024`. The browser uses `NEXT_PUBLIC_API_URL=http://127.0.0.1:3000/api` (Next proxies to LangGraph).
- Next listens on `127.0.0.1:3000`.
- `langgraph dev` stores local API state in repo-root `.langgraph_api`.
- `GSB_AUTH_DB` can point at another SQLite file (this skill does that), but the UI still calls port 8000.

`scripts/launch.sh` exits if any of those three ports already has a listener. Stop with `scripts/cleanup.sh` before launching again. Do not kill whatever else is bound to those ports by process name.

## Launch

From the repo root, with `.venv` and `web/node_modules` already installed (`README.md` setup):

```bash
bash .cursor/skills/verify-gsb-chef/scripts/launch.sh
```

The script creates `verification-runs/<UTC stamp>/` with an empty `data/` directory. It does not copy or delete `data/auth.db`. `auth.py` creates the schema on the first connection. It starts three process groups with bash job control (`set -m`):

```bash
APP_BASE_URL=http://127.0.0.1:3000 \
  GOOGLE_CLIENT_ID= GOOGLE_CLIENT_SECRET= GOOGLE_DISCOVERY_URL= \
  GSB_ENCRYPTION_KEY="<generated 32-byte urlsafe-base64>" \
  GSB_SERVICE_TOKEN="<generated token_urlsafe(32), length >= 32>" \
  GSB_AUTH_DB="$RUN/data/auth.db" AUTH_HOST=127.0.0.1 AUTH_PORT=8000 \
  .venv/bin/python -m auth_app

AUTH_API_URL=http://127.0.0.1:8000 GSB_SERVICE_TOKEN="<same generated token>" \
  LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false \
  .venv/bin/langgraph dev --no-browser --host 127.0.0.1 --port 2024

cd web
env -u CURSOR_AGENT \
  NEXT_PUBLIC_API_URL=http://127.0.0.1:3000/api NEXT_PUBLIC_ASSISTANT_ID=agent \
  AUTH_API_URL=http://127.0.0.1:8000 LANGGRAPH_API_URL=http://127.0.0.1:2024 \
  ./node_modules/.bin/next dev --hostname 127.0.0.1 --port 3000
```

Always run Next with `CURSOR_AGENT` unset (`env -u CURSOR_AGENT …`). Next.js 16.x can throw `SecurityFatalError` when that variable is set. Separately, when this machine is detected as an agent and a security advisory applies, the first `next dev` may exit after logging `Retry the same command to continue the original task.` That process can answer HTTP 200 before it exits. `launch.sh` does not treat that response as ready; it starts the same `next dev` once more. It does not upgrade Next.js.

`GOOGLE_CLIENT_ID` is cleared in the auth process so a developer `.env` cannot turn Google on during a default launch. `launch.sh` generates one-off `GSB_ENCRYPTION_KEY` and `GSB_SERVICE_TOKEN` for that run. Never put real production secrets into the launch environment.

READY means the app is usable, not only that a process answered. `launch.sh` waits until all of these are true:

- `GET http://127.0.0.1:8000/auth/me` returns 401 and `{"error":"Sign in required."}` (`curl -f` treats 401 as failure; check the status code).
- `GET http://127.0.0.1:2024/ok` returns 200 and `{"ok":true,...}`.
- `POST http://127.0.0.1:2024/assistants/search` with `{}` returns a row whose `graph_id` and `name` are `agent`.
- `GET http://127.0.0.1:3000/` returns 200 and the body contains `<title>GSB Chef</title>`.
- `GET http://127.0.0.1:3000/api/auth/me` returns 401 and `{"error":"Sign in required."}`.
- Playwright Chrome sees heading `GSB Chef` and either `Sign in with Google` or `Google sign-in is not configured`.
- `users` and `sessions` are empty before minting.

The script prints `READY` and the run directory, writes `verification-runs/current` → that directory, and `instance.json` with HEAD, process-group ids, logs, and `GSB_AUTH_DB`.

Teardown is `scripts/cleanup.sh`.

### Local authenticated session (required before Doctor / Drive)

Google sign-in cannot finish headlessly with the launch defaults. Mint a local session into the launch SQLite file (skill-only helper; does not change app code):

```bash
.venv/bin/python .cursor/skills/verify-gsb-chef/scripts/mint-session.py
```

This inserts a `users` row (`verify-local@example.com`, fake `google_sub`) and a `sessions` row whose `token_hash` is the SHA-256 of a fresh token, then writes `evidence/session.json` (cookie shape for Playwright). It never prints the raw token. Confirm with `GET /auth/me` Bearer before returning `SESSION OK`.

## Doctor

Run after launch and mint, before driving. Read-only: process state, git HEAD, listeners, HTTP, and the minted session.

```bash
bash .cursor/skills/verify-gsb-chef/scripts/doctor.sh
```

It passes only when:

- `verification-runs/current/instance.json` and `evidence/session.json` exist.
- `git rev-parse HEAD` equals the launch HEAD.
- Each recorded process-group leader is alive.
- Listeners on 8000, 2024, and 3000 belong to that launch's auth, langgraph, and web groups (ownership via `/proc`, not process name).
- Anonymous `GET` auth `/auth/me` is 401 `Sign in required.`
- LangGraph `/ok` is 200 with `ok: true`; `/assistants/search` includes `graph_id` `agent`.
- Web `/` is 200 with `<title>GSB Chef</title>`; anonymous `/api/auth/me` and `/api/ok` are 401.
- Minted session: auth `GET /auth/me` with `Authorization: Bearer <token>` returns 200 and the minted email; web `GET /api/auth/me` and `GET /api/ok` with `Cookie: gsb_session=<token>` return 200 (me includes the email).

Prints `DOCTOR OK` or `DOCTOR FAIL` (exit 1). Do not drive a `DOCTOR FAIL` instance.

## Drive

Browser harness: Playwright `1.64.1` from `web/node_modules/@playwright/test`, Chrome channel:

```javascript
chromium.launch({ channel: "chrome", args: ["--no-sandbox", "--disable-dev-shm-usage"] })
```

Resolve the package from the UI project (`WEB_PACKAGE=<repo>/web/package.json`) via `createRequire`. Open `http://127.0.0.1:3000/`. Wait for heading `GSB Chef` (or the ingredient placeholder once signed in). First paint may be `Loading…`.

Load the minted cookie from `evidence/session.json` with `context.addCookies([session.cookie])` before navigating.

Stable handles:

| What the user sees | Handle |
| --- | --- |
| Google sign-in | link `Sign in with Google` |
| Google not configured | text `Google sign-in is not configured` |
| Chat composer | placeholder `List leftover ingredients, for example rice, coconut, and curry leaves` |
| Send | button `Send` |
| Gear menu | button `API key settings` |
| Key dialog heading | heading `Recipe API keys` |
| OpenAI field | label `OpenAI API key`, id `openai` |
| Tavily field | label `Tavily API key`, id `tavily` |
| Save keys | button `Save` |
| Remove OpenAI key | button `Remove OpenAI key` |
| Remove Tavily key | button `Remove Tavily key` |
| Dismiss the dialog | button `Cancel` |
| Missing keys prompt | `role=status` with a Settings button |
| End the session | button `Sign out` |
| Thumbs up | button `Thumbs up` |
| Thumbs down | button `Thumbs down` |

Browser routes: `/`, `/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/auth/google`, `GET /api/auth/google/start`, `GET /api/auth/google/callback`, `GET /api/auth/keys`, `PUT /api/auth/keys`, `POST /api/feedback`. Next proxies to auth. Cookie `gsb_session` is httpOnly.

### Settings key form (default proof journey)

```bash
bash .cursor/skills/verify-gsb-chef/scripts/drive-provider-keys.sh
```

Uses stand-in keys `sk-local-proof-0000` and `tvly-local-proof-0000` only. Confirms masked `set (…0000)`, `GET /api/auth/keys` without plaintext, and ciphertext in `user_api_keys`. Never prints decrypted values. Do not send a chat afterward with those stand-ins.

Other feature recipes live under `features/`. A real Google password cannot finish from launch defaults. A streaming chef reply needs real OpenAI and Tavily keys on the account—stop and report if absent; do not invent keys.

## Evidence

Artifacts go in `evidence_dir` from `instance.json` (`verification-runs/<stamp>/evidence/`). `verification-runs/` is gitignored. Cleanup does not delete it.

Proof standards:

- Exercise the real UI path (or documented API proxy), not a unit test alone.
- Side effects must match: e.g. `user_api_keys` ciphertext present; stand-in plaintext absent from the SQLite file and from `GET /api/auth/keys`; session stored as `token_hash` only.
- Never print or commit decrypted keys or the raw `gsb_session` token (it may exist only inside gitignored `session.json` for the harness).
- Mocks only at existing external boundaries (Google OAuth, OpenAI, Tavily, LangSmith). Prefer skill-local minting over app-code auth bypasses.

`drive-provider-keys.sh` writes `keys-me.json`, `keys-put.json`, `keys-get.json`, `keys-form-empty.png`, `keys-form-set.png`, `keys-db-rows.txt`, and `keys-proof.txt`.

## Cleanup

```bash
bash .cursor/skills/verify-gsb-chef/scripts/cleanup.sh
```

Signals only the process groups in `instance.json` (`SIGTERM`, then `SIGKILL`). Never selects by process name. Leaves `verification-runs/<stamp>/` (database, logs, evidence) in place. Does not remove repo `data/` or `.langgraph_api`.

After cleanup, confirm the evidence directory still exists on disk.

## Helpers

Scripts under `.cursor/skills/verify-gsb-chef/scripts/` are executable.

```bash
bash .cursor/skills/verify-gsb-chef/scripts/launch.sh
.venv/bin/python .cursor/skills/verify-gsb-chef/scripts/mint-session.py
bash .cursor/skills/verify-gsb-chef/scripts/doctor.sh
bash .cursor/skills/verify-gsb-chef/scripts/drive-provider-keys.sh
bash .cursor/skills/verify-gsb-chef/scripts/drive-feedback.sh
bash .cursor/skills/verify-gsb-chef/scripts/cleanup.sh
python3 .cursor/skills/verify-gsb-chef/scripts/ports.py listeners 8000 2024 3000
```

`ports.py` is the read-only listener lookup. `drive-signup.sh` exits 1 (email sign-up retired). `mint-session.py` is the local stand-in for Google login.
