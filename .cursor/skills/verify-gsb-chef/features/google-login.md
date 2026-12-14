# Login page and Google sign-in

`/` and `/login` show the same Google sign-in card. The web `/api` proxy refuses LangGraph calls that do not have a session.

## Sub-features

- `login-page` shows the Google card, not an email form.
- `google-not-configured` explains that Google is unset when `GOOGLE_CLIENT_ID` is empty. That is how `launch.sh` starts.
- `google-authorize-redirect` sends the browser to `https://accounts.google.com/o/oauth2/v2/auth` with `client_id`, `redirect_uri`, `code_challenge`, `code_challenge_method=S256`, `state`, `nonce`, and scopes `openid email profile` when a client id and secret are set.
- `proxy-session-required` makes `GET /api/ok` on the web origin return 401 without a `gsb_session` cookie.

## How to get to it (user POV)

- Open `http://127.0.0.1:3000/` or `/login` while signed out.
- The heading is GSB Chef. There is no Email or Password field.
- With no Google client, the card says Google sign-in is not configured.
- With `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` set on the auth server, and `APP_BASE_URL` set to `http://127.0.0.1:3000`, choose Sign in with Google. The browser leaves for accounts.google.com. A real Google account cannot finish from a fake client id.

## Driving it with Playwright

Preconditions:

- `DOCTOR OK` on the launch instance. Doctor also checks that `GET http://127.0.0.1:3000/api/ok` is 401 `{"error":"Sign in required."}`.
- Use a fresh Playwright browser context.
- Launch Chrome with `channel: "chrome"` and args `--no-sandbox` and `--disable-dev-shm-usage`, from `@playwright/test` resolved via `createRequire(<repo>/web/package.json)`.
- The default launch clears `GOOGLE_CLIENT_ID`.

- **Login page.** Go to `http://127.0.0.1:3000/login`. Wait for the heading `GSB Chef`. The ingredient placeholder is absent. The Email label is absent.
- **Google hidden.** The link `Sign in with Google` is absent. The page shows `Google sign-in is not configured`. `GET /api/auth/google` returns `{"enabled":false}`.
- **Proxy closed.** `GET http://127.0.0.1:3000/api/ok` with no cookie returns 401 and `{"error":"Sign in required."}`. `GET http://127.0.0.1:2024/ok` still returns 200. The agent process is not the session gate.
- **Authorize redirect.** This step is a separate auth and web process, not the cleared launch. Set `GOOGLE_CLIENT_ID` to a non-secret fake id such as `test-client-id.apps.googleusercontent.com`, set `GOOGLE_CLIENT_SECRET` to any non-empty fake value, and set `APP_BASE_URL=http://127.0.0.1:3000`. Open `/login`, wait until the link `Sign in with Google` is visible, and click it. Capture the first request whose URL contains `accounts.google.com`. It must include `client_id` equal to the fake id, `redirect_uri` equal to `http://127.0.0.1:3000/api/auth/google/callback`, `code_challenge`, `code_challenge_method=S256`, `state`, `nonce`, and scopes including `openid`, `email`, and `profile`. Stop there. Google will reject the fake client. Do not type a real Google password.

## Gotchas

- `launch.sh` sets `GOOGLE_CLIENT_ID` empty so a developer `.env` cannot turn Google on during a default launch.
- The redirect URI is on the web origin, not port 8000. `APP_BASE_URL` must be the origin the browser is using, without a path or a trailing slash.
- A real Google login needs an OAuth client whose authorized redirect URIs include that callback. This skill does not complete one.
- `gsb_session` and `gsb_oauth` are httpOnly. The proxy reads `gsb_session` from the cookie header and asks the auth server `/auth/me`. Do not send the cookie value to LangGraph yourself, and do not log it.
- The authorization code arrives on the callback query string. The Next route posts it to the auth server and must not print it.
