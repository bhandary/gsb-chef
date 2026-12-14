# gsb-chef verification map

This directory is the source for user-facing checks of gsb-chef. Read it before driving the app, then follow one feature file. The harness is Playwright against the browser UI in `web/`.

Launch, doctor, evidence, and cleanup are specified in `../SKILL.md`. Keep the map current with `/maintain-verification-skill` when the UI, routes, or auth flow change.

## Baseline preconditions

- One instance started by `bash .cursor/skills/verify-gsb-chef/scripts/launch.sh`.
- `bash .cursor/skills/verify-gsb-chef/scripts/doctor.sh` prints `DOCTOR OK`.
- The browser origin is `http://127.0.0.1:3000`.
- The auth database is the launch `GSB_AUTH_DB`, not `data/auth.db`, and its user and session tables are empty before sign-in.
- `GOOGLE_CLIENT_ID` is empty in the default auth process, so the card says Google is not configured.
- Do not drive a server you did not start for this run. A second instance cannot bind 8000, 2024, or 3000, and it would share `.langgraph_api`.

## Driving conventions

- Open Chrome through Playwright as `../SKILL.md` describes. Wait for the heading `GSB Chef` or, once signed in, the ingredient placeholder. Do not act on the `Loading…` screen.
- Prefer the accessible names in the feature files over CSS selectors.
- Capture the click and the resulting state.
- Leave evidence in the launch run's `evidence/` directory.
- If a precondition is missing, report the feature as not verified and name the missing piece. Do not change the journey so it passes.

## Features

- [Google sign-in](./signup-and-verification.md) replaces email verification. First Google login creates the account; unit tests cover the token exchange.
- [Login and session gate](./login-and-session.md) keeps the chat behind a session and signs out.
- [Login page and Google sign-in](./google-login.md) opens `/login`, shows the not-configured state on the default launch, and keeps `/api` behind the session.
- [Chat with the chef](./chef-chat.md) sends leftover ingredients and expects a GSB Konkani recipe. This needs the signed-in account's OpenAI and Tavily keys. The empty composer is about four lines tall.
- [API keys in the gear menu](./provider-keys.md) stores OpenAI and Tavily keys on the account, encrypted.
- [Missing-key error](./missing-key-error.md) shows the error when a chat is sent with no account key.
- [Thumbs feedback](./feedback.md) marks a finished chef reply up or down and records the request the UI sends.
