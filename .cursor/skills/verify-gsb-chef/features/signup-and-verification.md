# Google sign-in (replaces email verification)

Email sign-up, verification links, and SMTP are retired. Creating an account is the first Google sign-in.

## Sub-features

- `google-first-login` creates a `users` row with `google_sub` and `email_verified_at`.
- `google-return` matches the same `sub` and does not create a second user.
- `verified-session` makes `GET /api/auth/me` return that email.

## How to get to it (user POV)

- Open `http://127.0.0.1:3000/` while signed out.
- Choose Sign in with Google.

## Driving it with Playwright

A real Google password is out of scope for the launch harness (`GOOGLE_CLIENT_ID` is cleared). Prefer:

- Browser UI checks in [google-login.md](./google-login.md) for the not-configured card and authorize redirect with a fake client id.
- `.venv/bin/python .cursor/skills/verify-gsb-chef/scripts/mint-session.py` for a local authenticated session used by other features.
- `tests/test_google_oidc.py` for the token exchange, PKCE, nonce, audience, expiry, and unverified-email checks.
- `tests/test_auth.py` for first login vs returning users.

Do not look for `/verify`, `/api/auth/signup`, or a verification link in the auth log. `drive-signup.sh` exits 1.

## Gotchas

- Headless Google OAuth cannot complete with launch defaults. Do not add a production auth bypass; use the skill-local mint helper.
