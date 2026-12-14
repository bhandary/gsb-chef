# Missing-key error

A signed-in user sends ingredients without an OpenAI key and sees an error that tells them to add it in Settings. This is the failure path, not a recipe. There is no environment-key fallback.

## Sub-features

- `missing-keys-prompt` shows a status region with a Settings link when the account has no keys.
- `send-without-keys` submits the composer when the account has no OpenAI key.
- `missing-openai-toast` shows the missing `OPENAI_API_KEY` Settings text.

## How to get to it (user POV)

- Sign in with Google (or mint a local session) and land on the chat.
- Leave the gear menu empty.
- Type ingredients and choose Send.

## Driving it with Playwright

Preconditions:

- `DOCTOR OK` and a minted session in a fresh browser context, so the account has no stored keys (do not run `drive-provider-keys.sh` first on this user, or remove the keys).
- The langgraph process must not be used as a fallback: `OPENAI_API_KEY` and `TAVILY_API_KEY` are ignored even if present.

- **Banner.** A `role=status` region tells the user to add keys in Settings.
- **Send.** Wait for the ingredient placeholder. Fill `rice and coconut`. Click `Send`.
- **Read the toast.** In the notifications region (`role` `region`, name `Notifications alt+T`), a toast titled `An error occurred. Please try again.` appears, and its description contains `OPENAI_API_KEY is not set for this account. Add it in Settings.`
- **Save the text.** Write the toast description into the run's `evidence/missing-key-toast.txt` and screenshot `evidence/missing-key-toast.png`.
- **Stop there.** Do not fill the gear menu with a made-up key and send again in order to get a different error.

## Gotchas

- A toast that says `using the account API key ending in` means a key was present. That is not this feature. Report the last four characters only.
- Tavily is not consulted when the OpenAI key is already missing. Do not expect a Tavily message on this path.
- The composer error is a toast, not the red account-form paragraph.
- That same sentence is copied into the Next.js dev error container `#nextjs__container_errors_desc`. A page-wide text locator matches the toast and that container. Read the description from the notifications region.
- This path does not verify that the chef can produce a recipe.
