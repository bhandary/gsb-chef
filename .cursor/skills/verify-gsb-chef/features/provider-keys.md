# API keys in the gear menu

A signed-in user opens the gear, pastes an OpenAI key and a Tavily key, and saves them on their account. Later chat requests use those keys. The UI never shows a saved key in full.

## Sub-features

- `open-gear` shows the Recipe API keys form and the masked set / not set state.
- `save-keys` stores ciphertext on the auth server for this user.
- `remove-key` clears one saved value.
- `cancel` closes the form without writing.

## How to get to it (user POV)

- Sign in with Google and land on the chat.
- Choose the gear button in the header, labeled API key settings.
- Paste into OpenAI API key and Tavily API key, then choose Save, Remove, or Cancel.

## Driving it with Playwright

Preconditions:

- `DOCTOR OK` and a signed-in session.
- Use a fresh browser context. Do not type a real key. A proof of the form uses obvious stand-in strings and must not send a chat afterward.

- **Open.** Click the button `API key settings`. The heading `Recipe API keys` is visible, with labels `OpenAI API key` and `Tavily API key`. The form says the keys are not set.
- **Cancel.** Fill `sk-cancel-not-used` into OpenAI API key, click `Cancel`, and open the gear again. The status is still not set.
- **Save.** Fill `sk-local-proof-0000` into OpenAI API key and `tvly-local-proof-0000` into Tavily API key. Click `Save`. The heading is gone.
- **Masked status.** Open the gear again. The page shows `OpenAI: set (…0000)` and `Tavily: set (…0000)`. The input values are empty. `GET /api/auth/keys` returns those last4 values and does not contain `sk-local-proof-0000`.
- **Database.** Query the launch `GSB_AUTH_DB`. The stand-in strings do not appear in the file. `user_api_keys` has ciphertext for this user.
- **Remove.** Click `Remove OpenAI key`. The OpenAI status is not set.

## Gotchas

- The gear control is a button, not a link. The form is not a `dialog` element. Match the heading `Recipe API keys`.
- Saved keys belong to the account, not to localStorage and not to a LangGraph origin.
- Saving a stand-in and then sending a chat proves the missing or rejected key path, not this form.
- Do not grep a real key into a log.
