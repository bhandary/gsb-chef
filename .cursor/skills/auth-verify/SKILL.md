---
name: auth-verify
description: Check Google sign-in and per-user API keys in auth.py and user_keys.py. Use when changing login_with_google, sessions, AES-GCM key storage, or /auth/keys.
---

# Auth verification

Google OpenID Connect is the only sign-in. Email verification tokens and SMTP are gone. Per-user OpenAI and Tavily keys are encrypted at rest with AES-256-GCM (`GSB_ENCRYPTION_KEY`).

## Command

```bash
.venv/bin/python -m pytest tests/test_auth.py tests/test_google_oidc.py tests/test_user_keys.py tests/test_provider_keys.py -q
```

`pytest.ini` collects `tests/`, so a plain `pytest` run includes these files.

## Promises

- First Google login creates a `users` row with `google_sub` and `email_verified_at`. Returning users match `google_sub`, then verified email.
- Session tokens are stored as SHA-256 (`sessions.token_hash`). The SQLite file does not contain the raw session token.
- `GET /auth/keys` returns `{ set, last4 }` only. `PUT /auth/keys` never echoes plaintext. Ciphertext in `user_api_keys` is not the raw key. Ciphertext is bound to `user_id:openai` or `user_id:tavily` as AEAD associated data.
- User A cannot read or decrypt user B's keys. `/auth/keys/material` requires `X-Gsb-Service-Token` matching `GSB_SERVICE_TOKEN` in addition to the Bearer session, and is not proxied by the Next.js UI.
- The agent does not fall back to `OPENAI_API_KEY` / `TAVILY_API_KEY`. Missing keys raise `MissingAPIKeyError` mentioning Settings.

## What this does not cover

- A live Google password in the browser. Use the Authlib mock in `tests/test_google_oidc.py`.
- Railway, SMTP, and email verification links.
