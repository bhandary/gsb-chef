# Login and session gate

The chat stays behind a Google session. A signed-in user can sign out. The session cookie is what the next page load trusts.

## Sub-features

- `gate-signed-out` shows the Google card, not the composer, when `/api/auth/me` is 401.
- `minted-session` makes `/api/auth/me` return the local verify email after `mint-session.py`.
- `logout` returns to the Google card and `/api/auth/me` is 401 again.

## How to get to it (user POV)

- Open `http://127.0.0.1:3000/` while signed out.
- Choose Sign in with Google (needs a real OAuth client on a non-default launch).
- After a session, choose Sign out in the chat header.

## Driving it with Playwright

Preconditions:

- `DOCTOR OK` on the launch instance (doctor itself requires a minted session for the authenticated checks).
- Use a fresh Playwright browser context so it does not inherit another session.

- **Signed-out gate.** Without cookies, go to `http://127.0.0.1:3000/`. Wait for the heading `GSB Chef`. The ingredient placeholder is absent. `GET /api/auth/me` returns 401 and `{"error":"Sign in required."}`.
- **Minted session.** Run `.venv/bin/python .cursor/skills/verify-gsb-chef/scripts/mint-session.py`. Add `session.cookie` from `evidence/session.json`. Reload `/`. The composer placeholder appears. `GET /api/auth/me` returns 200 with `verify-local@example.com`.
- **Sign out.** Click `Sign out`. The Google card returns and `GET /api/auth/me` returns 401.

Completing a real Google sign-in needs a real OAuth client. The default launch clears `GOOGLE_CLIENT_ID`. Unit tests in `tests/test_google_oidc.py` cover first login, returning users, and session cookies.

## Gotchas

- `gsb_session` is httpOnly. A check of `document.cookie` misses a valid session. Use the Playwright cookie jar or `/api/auth/me`.
- Minting writes into the launch `GSB_AUTH_DB` only. Prefer this skill helper over adding a test bypass to production auth code.
- Doctor's anonymous checks still expect 401 without a Cookie header; authenticated checks use the minted token.
