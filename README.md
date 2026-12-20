# Digital Twin - Agent Foundations, Week 7

A small Gradio chatbot that answers questions about me from my public professional profile.
The agent loop is plain Python: a provider SDK is used for the model call, no agent framework.

Two tools, both with hand-written JSON schemas:

| Tool | What it does |
| --- | --- |
| `lookup_profile_fact` | Reads one fact (role, education, skills, projects, experience, languages, links) from `profile_data.py`. Unknown fields come back as "not found", never invented. |
| `request_push_notification` | Sends a push to my phone. The public demo only simulates it; a live send needs a topic in the environment and the approval checkbox in the UI. |

## Public demo

No public Hugging Face Space yet: the demo runs locally with no API key (see below), and a
Space needs the model key in Space Secrets before it is worth publishing. To deploy one: create
a Gradio Space, upload these files, add `OPENAI_API_KEY` and `TWIN_PROVIDER=openai` under
Settings > Variables and secrets, and leave `TWIN_PUSH_MODE=simulate`.

## How to run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

It opens on http://127.0.0.1:7860.

Two modes, set in the environment (see `.env.example`, never commit a real `.env`):

- `TWIN_PROVIDER=demo` (default): the model is a scripted provider that replays the three
  scenarios below, so the app and the loop run with no key and no network.
- `TWIN_PROVIDER=openai`: `OpenAIProvider` in `agent_loop.py` makes one chat-completions call
  per step with the tool schemas attached. Needs `OPENAI_API_KEY`.

Tests need no key and no network:

```bash
python -m unittest -v test_agent
```

## What the loop does

`agent_loop.DigitalTwinAgent.respond`:

1. Sends the system prompt, the history and the user message to the provider with both tool schemas.
2. If the reply is text, that is the answer.
3. If the reply asks for tools, for each call: check the name against the allowlist, validate the
   arguments against the hand-written schema, run it only if both pass, and append the result as a
   `role: tool` message. Rejections are appended the same way, with the reason, so the model can
   correct itself.
4. Repeat until an answer arrives or `MAX_STEPS` (6) is reached. At the limit the agent returns a
   fixed "I'd rather stop than guess" answer instead of looping.

## What passed

Run on 20 December 2026, Python 3.10, `python -m unittest -v test_agent`:

- 11 tests, all passing.
- Known fact: "What does he do?" -> one `lookup_profile_fact(role)` call, then a text answer.
- Missing fact: "What is his salary?" -> the call is rejected because `salary` is not in the schema
  enum, and the answer says the profile does not have it.
- Notification: the push tool runs and reports `simulated`; nothing is sent from the demo.
- Live push with no approval: `blocked`. Live push with approval but no topic: `error`, no request.
- Step limit: a provider that always asks for tools stops after 3 steps in the test (6 in the app)
  and returns the fallback answer.
- The Gradio app launches and serves HTTP 200 on 127.0.0.1:7861, and all three scenarios above were
  driven through `app.chat()` with the expected step kinds.

## One thing I measured

Argument validation cost and rejection coverage. Over 20,000 calls, `validate_arguments` takes
about 1.2 microseconds per call. Across the 11 malformed tool calls in `test_agent.MALFORMED_CALLS`
(unknown tool name, missing required field, wrong type, out-of-enum value, extra argument,
non-JSON arguments, arguments as a list, empty and over-long strings, bad priority), 11 of 11 were
rejected and 0 reached a tool function. Each of the three scenarios answered in 2 steps.

## One design choice

The model is treated as untrusted input at the tool boundary. The allowlist and the hand-written
validator run before any function call, and the approval flag for a real push is injected by the
UI (`DigitalTwinAgent(allow_live_push=...)`), never read from the model's arguments, so the model
cannot approve its own notification. The cost is a few extra lines of validation code per tool; the
benefit is that a malformed or invented tool call becomes a message the model can recover from
instead of a side effect.

## Layout

```
app.py           Gradio UI, demo script, approval checkbox
agent_loop.py    provider interface, OpenAI adapter, scripted provider, the loop
tools.py         hand-written schemas, validation, the two tools, allowlist
profile_data.py  the public profile the twin is allowed to talk about
test_agent.py    loop, validation and scenario tests
```

## Secrets

No key is in this repo. `.env` is git-ignored; `.env.example` shows the names. On a Space, keys go
in Space Secrets and the push topic in Space variables.
