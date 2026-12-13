# Login and session gate

The chat stays behind a Google session. A signed-in user can sign out. The session cookie is what the next page load trusts.

## Sub-features

- `gate-signed-out` shows the Google card, not the composer, when `/api/auth/me` is 401.
- `logout` returns to the Google card and `/api/auth/me` is 401 again.

## How to get to it (user POV)

- Open `http://127.0.0.1:3000/` while signed out.
- Choose Sign in with Google (needs a real OAuth client).
- After a session, choose Sign out in the chat header.

## Driving it with Playwright

Preconditions:

- `DOCTOR OK` on the launch instance.
- Use a fresh Playwright browser context so it does not inherit another session.
- Completing Google sign-in needs a real client. The default launch does not have one. Unit tests in `tests/test_google_oidc.py` cover first login, returning users, and session cookies.

- **Signed-out gate.** Go to `http://127.0.0.1:3000/`. Wait for the heading `GSB Chef`. The ingredient placeholder is absent. `GET /api/auth/me` returns 401 and `{"error":"Sign in required."}`.
- **Sign out.** After a session exists, click `Sign out`. The Google card returns and `GET /api/auth/me` returns 401.

## Gotchas

- `gsb_session` is httpOnly. A check of `document.cookie` misses a valid session. Use the Playwright cookie jar or `/api/auth/me`.
