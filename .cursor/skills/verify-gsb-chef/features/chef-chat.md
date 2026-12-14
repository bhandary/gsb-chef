# Chat with the chef

A signed-in user lists leftover ingredients, sends them, and reads a recipe suggestion from the agent. The agent is instructed to suggest only Gaud Saraswat Brahmin (GSB) Konkani recipes. The UI streams the reply through the Next `/api` proxy to LangGraph.

## Sub-features

- `composer` shows the ingredient box and Send after a verified session. The empty box is a textarea about four lines tall (`min-h-28` on the textarea in `web/src/components/thread/index.tsx`).
- `send-ingredients` submits the text the user typed.
- `recipe-reply` streams the agent's recipe text into the thread. The system prompt in `gsb_chef.py` limits those suggestions to Gaud Saraswat Brahmin (GSB) Konkani cuisine. Model comes from `OPENAI_MODEL` (default `gpt-4o-mini`).

## How to get to it (user POV)

- Sign in with Google (or mint a local session) so the chat replaces the account form.
- Save real OpenAI and Tavily keys in the gear menu.
- Type leftover ingredients into the box whose placeholder is `List leftover ingredients, for example rice, coconut, and curry leaves`.
- Choose Send and watch the streamed reply.

## Driving it with Playwright

Preconditions:

- `DOCTOR OK`, and a session cookie from `mint-session.py` (or a real Google session).
- Both an OpenAI key and a Tavily key are saved on that account in the gear menu. Environment `OPENAI_API_KEY` / `TAVILY_API_KEY` are not used by the agent.
- If either key is missing, stop. Report which one is absent. Do not invent a key, do not ask for a real key, and do not call this feature verified because the missing-key toast appeared.

- **Focus the composer.** Wait for the placeholder `List leftover ingredients, for example rice, coconut, and curry leaves`. The empty textarea includes `min-h-28`. At a 16px root font size its client height is 112px, about four lines.
- **Enter ingredients.** Fill that textbox with `rice, coconut, and curry leaves`. The button `Send` becomes enabled.
- **Send.** Click `Send`. The button label becomes `Cancel` while the run is in progress (streaming).
- **Read the reply.** Wait until `Cancel` is gone and the thread contains a reply that is not the user's ingredient line. That reply is the agent's GSB Konkani recipe suggestion. Screenshot the thread into the run's `evidence/chef-reply.png`.
- **Record the failure if the provider rejects the key.** A toast titled `An error occurred. Please try again.` whose description names `OpenAI request failed` or `Tavily search failed` means the request was sent and the provider refused it. Save the toast text. That is not a recipe proof.

## Gotchas

- This journey cannot pass locally without real provider keys on the account. Stand-in keys from the provider-keys proof are not enough.
- Send stays disabled while the textbox is empty.
- Enter in the textbox submits the form. Shift+Enter does not.
- The assistant id the UI sends is `agent`. Doctor already required that graph on port 2024.
- There is no environment-key fallback on the agent. Missing keys raise an error that mentions Settings.
