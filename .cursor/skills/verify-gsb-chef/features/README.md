# gsb-chef verification map

This directory is the source for user-facing checks of GSB Chef. Read it before driving the app, then follow one feature file. The harness is Playwright against the browser UI in `web/`, with curl against auth/agent where noted.

Launch, mint-session, doctor, evidence, and cleanup are specified in `../SKILL.md`.

## Baseline preconditions

- One instance started by `bash .cursor/skills/verify-gsb-chef/scripts/launch.sh`.
- A local session minted by `.venv/bin/python .cursor/skills/verify-gsb-chef/scripts/mint-session.py` (Google cannot finish headlessly on the default launch).
- `bash .cursor/skills/verify-gsb-chef/scripts/doctor.sh` prints `DOCTOR OK`.
- The browser origin is `http://127.0.0.1:3000`.
- The auth database is the launch `GSB_AUTH_DB`, not `data/auth.db`.
- Do not drive a server you did not start for this run. A second instance cannot bind 8000, 2024, or 3000, and it would share `.langgraph_api`.
- Never hit Railway or https://web-production-346c6.up.railway.app from this skill.

## Driving conventions

- Open Chrome through Playwright as `../SKILL.md` describes. Wait for the heading `GSB Chef` or, once signed in, the ingredient placeholder. Do not act on the `Loading…` screen.
- Prefer the accessible names in the feature files over CSS selectors.
- Capture the click and the resulting state into the launch run's `evidence/` directory.
- If a precondition is missing, report the feature as not verified and name the missing piece. Do not change the journey so it passes.

## Features

- [Google sign-in](./google-login.md) — authorize redirect and not-configured state; real Google password cannot finish locally.
- [Login and session gate](./login-and-session.md) — signed-out gate, minted session, sign out.
- [API keys in the gear menu](./provider-keys.md) — save OpenAI/Tavily stand-ins encrypted on the account (default proof journey).
- [Chat with the chef](./chef-chat.md) — streaming recipe reply; needs real account keys.
- [Missing-key error](./missing-key-error.md) — chat without account keys surfaces Settings.
- [Thumbs feedback](./feedback.md) — up/down on a chef reply; LangSmith optional.

`signup-and-verification.md` is retained as a pointer: email sign-up is retired; first Google login creates the account (unit tests cover the token exchange).
