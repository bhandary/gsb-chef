# Google OAuth and Railway env vars

GSB Chef signs users in with Google OpenID Connect (authorization code + PKCE). Email verification links and SMTP are not used. Each signed-in user stores their own OpenAI and Tavily API keys, encrypted at rest on the auth server.

## 1. Create or choose a GCP project

1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Create a project (for example `gsb-chef`) or select an existing one.
3. Stay in that project for the consent screen and the OAuth client.

## 2. OAuth consent screen

1. APIs & Services → OAuth consent screen.
2. User type: **External** (or **Internal** if every user is in your Google Workspace).
3. App name: `GSB Chef`. Add a support email and a developer contact email.
4. Scopes: add only these. They are the default OpenID scopes and are **non-sensitive**:
   - `openid`
   - `email` (`https://www.googleapis.com/auth/userinfo.email`)
   - `profile` (`https://www.googleapis.com/auth/userinfo.profile`)
5. The app requests no other Google APIs. These scopes normally **do not require a full CASA/security verification**. Publishing still requires you to finish the branding (app name, emails, homepage / privacy policy URLs when Google asks). Google can still review branding if you move from Testing to In production.
6. Publishing:
   - **Testing**: only Google accounts listed as test users can sign in. Add Manju and anyone else who should try the app.
   - **In production**: any Google account can sign in. Complete the remaining consent-screen fields Google marks required. You should not need a sensitive-scope verification for `openid` / `email` / `profile` alone.

## 3. OAuth client

1. APIs & Services → Credentials → Create credentials → **OAuth client ID**.
2. Application type: **Web application**.
3. Name: `GSB Chef web`.

### Authorized JavaScript origins

Add each origin the browser actually uses, with no path and no trailing slash:

- `http://127.0.0.1:3000`
- `http://localhost:3000`
- `https://web-production-346c6.up.railway.app`

### Authorized redirect URIs

The callback path in this repo is **`/api/auth/google/callback`** on the **web** origin (not the auth service). `APP_BASE_URL` plus that path must match these entries exactly, with no trailing slash:

- `http://127.0.0.1:3000/api/auth/google/callback`
- `http://localhost:3000/api/auth/google/callback`
- `https://web-production-346c6.up.railway.app/api/auth/google/callback`

Do not add `https://auth-production-a833.up.railway.app/...`. The browser never talks to the auth port for Google.

4. Copy the client ID and client secret. Do not commit them.

## 4. How the flow works

1. The UI sends the browser to `/api/auth/google/start` on the web origin.
2. The Next.js start route asks the auth server for the authorize URL, sets an HttpOnly, Secure (except local http), SameSite=Lax `gsb_oauth` cookie bound to OAuth `state`, and redirects only to `https://accounts.google.com`.
3. The auth server (Authlib) built that URL with `response_type=code`, PKCE `S256`, `state`, `nonce`, and scope `openid email profile`.
4. Google returns to `${APP_BASE_URL}/api/auth/google/callback`.
5. The Next.js callback posts `code`, `state`, and the binder from `gsb_oauth`. Authlib exchanges the code, checks `state` / `nonce` / ID token signature / issuer `https://accounts.google.com` / audience / expiry, and requires `email_verified`. A missing or mismatched binder is rejected. The cookie is then cleared.
6. First login creates a user. Returning users are matched by Google `sub`, then by an already-verified email. A `gsb_session` cookie is set (Secure except local http). A new login invalidates previous sessions for that user.

Do not set `GOOGLE_DISCOVERY_URL` or `GSB_TEST_MODE` in production. Those exist so tests can serve a local discovery document.

## 5. Env vars by Railway service

Generate the encryption key once and paste it only on **auth**:

```bash
python -c "import os, base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

Generate the service token once and paste the **same** value on **auth** and **agent**:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

The encryption value is 32 random bytes, urlsafe-base64 encoded. Keys at rest use **AES-256-GCM** with `user_id:openai` or `user_id:tavily` as AEAD associated data. If `GSB_ENCRYPTION_KEY` is missing or does not decode to 32 bytes, or if `GSB_SERVICE_TOKEN` is missing or shorter than 32 characters, the auth process exits at startup (`python -m auth_app` and `uvicorn auth_app:app`). The agent process also exits at boot if `GSB_SERVICE_TOKEN` is missing or too short.

The auth origin is public. Treat it as untrusted network: do not call `GET /auth/keys/material` from a browser. That route requires `X-Gsb-Service-Token` in addition to a user session. The web UI never proxies it.

Placeholders below are not real secrets.

### auth (public: `https://auth-production-a833.up.railway.app`)

The service is reachable from the internet. Only the agent should hold `GSB_SERVICE_TOKEN`. Session cookies live on the **web** origin, not here.

| Variable | Required | Notes |
| --- | --- | --- |
| `GOOGLE_CLIENT_ID` | yes | OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | yes | OAuth client secret |
| `APP_BASE_URL` | yes | Browser origin, no trailing slash: `https://web-production-346c6.up.railway.app` |
| `GSB_ENCRYPTION_KEY` | yes | Output of the encryption command above |
| `GSB_SERVICE_TOKEN` | yes | Output of the service-token command above; same value as agent |
| `GSB_AUTH_DB` | no | Defaults to `data/auth.db` |
| `AUTH_HOST` | no | Bind address inside the service |
| `AUTH_PORT` | no | Port Railway injects |
| `LANGSMITH_TRACING` | no | `true` only if thumbs feedback should reach LangSmith |
| `LANGSMITH_API_KEY` | no | Auth server only; never sent to the browser |
| `LANGSMITH_PROJECT` | no | Must match the agent service if tracing is on |

### agent (private)

| Variable | Required | Notes |
| --- | --- | --- |
| `AUTH_API_URL` | yes | Auth origin the agent can reach, e.g. `https://auth-production-a833.up.railway.app` or the Railway private URL |
| `GSB_SERVICE_TOKEN` | yes | Same value as auth, at least 32 characters. The agent exits at boot if this is unset or too short |
| `LANGSMITH_TRACING` | no | Same as auth if you want traces |
| `LANGSMITH_API_KEY` | no | Agent traces; not user OpenAI/Tavily keys |
| `LANGSMITH_PROJECT` | no | Must match auth if tracing is on |

The agent loads OpenAI and Tavily keys from the auth server for the signed-in user. It does **not** use `OPENAI_API_KEY` or `TAVILY_API_KEY`.

### web (public: `https://web-production-346c6.up.railway.app`)

| Variable | Required | Notes |
| --- | --- | --- |
| `AUTH_API_URL` | yes | `https://auth-production-a833.up.railway.app` (or the private URL) |
| `LANGGRAPH_API_URL` | yes | Private agent origin Railway gives the web service |
| `NEXT_PUBLIC_API_URL` | yes | Same-origin proxy: `https://web-production-346c6.up.railway.app/api` |
| `NEXT_PUBLIC_ASSISTANT_ID` | yes | `agent` |

`GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GSB_ENCRYPTION_KEY` / `APP_BASE_URL` are not read by web. Agent reads `GSB_SERVICE_TOKEN` and `AUTH_API_URL` only. Session cookies are `Secure` on https requests; they skip `Secure` only when the browser request itself is `http://localhost` or `http://127.0.0.1`.

## 6. Variables to remove

These are unused after this change. Delete them from every Railway service so a leftover SMTP or global key cannot fail or leak into a request:

- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS`
- `GSB_VERIFICATION_TTL_SECONDS`
- `OPENAI_API_KEY`, `TAVILY_API_KEY` (no global fallback for user requests)
- `GOOGLE_DISCOVERY_URL`, `GSB_TEST_MODE` (tests only)

## Local development

Root `.env`:

```
APP_BASE_URL=http://127.0.0.1:3000
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GSB_ENCRYPTION_KEY=<generated value>
GSB_SERVICE_TOKEN=<generated value>
AUTH_API_URL=http://127.0.0.1:8000
```

`web/.env`:

```
NEXT_PUBLIC_API_URL=http://127.0.0.1:3000/api
NEXT_PUBLIC_ASSISTANT_ID=agent
LANGGRAPH_API_URL=http://127.0.0.1:2024
AUTH_API_URL=http://127.0.0.1:8000
```

Register both `http://127.0.0.1:3000` and `http://localhost:3000` redirect URIs if you open the app on either host.
