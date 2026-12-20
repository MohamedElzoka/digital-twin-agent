---
title: Digital Twin
emoji: 🤖
colorFrom: indigo
colorTo: blue
sdk: gradio
app_file: app.py
pinned: false
short_description: Week 7 lab, a small digital twin
---

# week 7 lab, digital twin

live demo: https://huggingface.co/spaces/MohamedElzoka/digital-twin-agent
code: https://github.com/MohamedElzoka/digital-twin-agent

This is my week 7 lab for the agent foundations track. The lab asked for a small chatbot that answers questions about me from my public profile, with the agent loop written in plain python. A provider sdk is allowed, a framework is not, so there is no langchain or langgraph here. The chat window is gradio and everything else is about eighty lines of python.

The idea I followed is that the model can ask for a tool, but the program decides whether that tool runs. So the loop validates the call before it does anything, and the model only gets to see the result afterwards.

## the two tools

One tool reads a fact from my profile. The other asks for a push notification. I wrote the two json schemas by hand instead of generating them from the functions, because the lab asked for hand written schemas and because the enum is what keeps the model from asking for things my profile does not have.

```json
{
  "name": "lookup_profile_fact",
  "description": "Look up one fact about Mohamed from his public professional profile.",
  "parameters": {
    "type": "object",
    "properties": {
      "field": {
        "type": "string",
        "enum": ["name", "headline", "role", "location", "education",
                 "teaching", "skills", "projects", "experience",
                 "languages", "links"]
      }
    },
    "required": ["field"],
    "additionalProperties": false
  }
}
```

```json
{
  "name": "request_push_notification",
  "description": "Ask to send a push notification to Mohamed's own phone.",
  "parameters": {
    "type": "object",
    "properties": {
      "title":    {"type": "string", "minLength": 1, "maxLength": 80},
      "body":     {"type": "string", "minLength": 1, "maxLength": 400},
      "priority": {"type": "string", "enum": ["low", "normal", "high"]}
    },
    "required": ["title", "body"],
    "additionalProperties": false
  }
}
```

The allowlist is a dict with exactly those two names in it. If the model asks for anything else the loop refuses it without looking for the function.

## the system message

This is the whole system prompt, copied from `agent_loop.py`:

```
You are Mohamed Ayman Elzoka's digital twin, a small assistant that answers
questions about him from his public professional profile.
Rules:
1. Only state profile facts you got back from lookup_profile_fact. Never fill
a gap from memory or guesswork.
2. If the profile does not have the fact, say plainly that you don't have it
and offer what you do have.
3. Call request_push_notification only when the user asks to be notified or
reminded of something. Otherwise do not call it.
4. Answer in two or three sentences unless the user asks for detail.
```

I wrote rule 1 and 2 because the first version of the twin happily answered "he is probably based in cairo" from the model's own knowledge, which is exactly what I did not want in a thing that speaks for me.

## the loop

One step is: send the messages and the two schemas to the model, and look at what comes back. If it is text, that is the answer and the loop ends. If it asked for tools, then for each call: is the name in the allowlist, do the arguments pass the schema, and only then run it. The result goes back as a `tool` message and the loop asks the model again. The limit is six steps, and when it hits the limit it answers with a fixed sentence instead of guessing.

The validator is written by hand too. It checks the object type, the required keys, that no extra keys came along, the declared type of each value, the enum, and the length limits. Booleans are handled separately because in python `True` is an `int` and would otherwise pass as a valid number.

There is one more thing I put in the loop rather than in the tool: the approval flag for a real push. The tool reads it from the agent, not from the model's arguments, so the model cannot approve its own notification. In the app the flag comes from a checkbox, and in the space it is off.

## what i tested

Three scenarios, driven by a scripted provider so no key and no network are needed. These are the real inputs and outputs from the run on 20 december.

Known fact. Input: "What does he do?" Step 1 is a tool call to `lookup_profile_fact` with `{"field": "role"}` and it comes back with the role. Step 2 is the answer: "He is a Teaching Assistant at May University in Cairo, in the Faculty of Computers and AI, where he teaches Python and AI."

Missing fact. Input: "What is his salary?" The model asks for `{"field": "salary"}`, which is not in the enum, so the loop refuses it with: `lookup_profile_fact: argument 'field' must be one of ['name', 'headline', 'role', 'location', 'education', 'teaching', 'skills', 'projects', 'experience', 'languages', 'links']`. The refusal goes back to the model as a tool result, and the answer is: "I don't have his salary in the public profile, so I won't guess. I can tell you about his role, projects or skills."

Notification. Input: "Notify me when you are done". The call is `request_push_notification` with `{"title": "Digital twin", "body": "Reminder requested from the twin demo.", "priority": "normal"}` and it returns `{"status": "simulated", ...}`. The answer is: "Done: the notification went through the push tool. On this public demo it is simulated, so nothing reaches a phone."

The other tests cover the parts that are easy to get wrong: a tool name that is not in the allowlist, a missing required field, the wrong type, a value outside the enum, an extra argument, arguments that are not json, arguments that are a list instead of an object, an empty title, a title over eighty characters, and a priority that is not in the enum. Every one of them has to be refused and nothing may run.

## numbers

Eleven tests, all passing, with `python -m unittest -v test_agent`. Eleven malformed tool calls, eleven refused, zero reached a function. Argument validation takes about 1.2 microseconds per call over twenty thousand calls, so the checking costs nothing next to the model call. Each of the three scenarios finished in two steps, one tool call and one answer. The gradio app launches and served http 200 on 127.0.0.1:7861 when I ran it locally.

## what did not work at first

The app crashed on the first launch with `Chatbot.__init__() got an unexpected keyword argument 'type'` because gradio 6 dropped that argument and the messages format is now the default. Fixed by removing it.

The first version of the argument checker used one dict mapping json types to python types and let `True` through as an integer. It only showed up when I wrote the malformed call list, and now booleans are checked before anything else.

The first version of the missing fact case returned "not found" from the tool for fields outside the enum. That meant the model never saw the refusal and just repeated the question differently. Rejecting at the schema is what made the loop behave.

## why the tool call is checked before it runs

This is the design choice I would keep. The model is treated as untrusted input at the tool boundary: name allowlist first, then the schema, and only then the function. Rejections go back to the model as ordinary tool results so it can correct itself instead of the loop crashing. The cost is about forty lines of validation code that nobody enjoys writing. The benefit is that a wrong tool name or a made up argument becomes a sentence the model can recover from, not a side effect on my profile or my phone.

## what is not done

The space runs on ZeroGPU, and hugging face will not start a ZeroGPU space unless the app has a function decorated with `@spaces.GPU`. The app does no gpu work, so that function in `app.py` is a stub that is never called. It is there because the platform requires one, not because anything uses the gpu.

The space runs on the scripted provider. There is no model key in it, so it is not a live model: it handles the three questions above and nothing else, and anything outside them falls into the role script. Putting a real model behind it means adding `OPENAI_API_KEY` as a space secret and setting `TWIN_PROVIDER=openai`.

There is no real push. The push tool can post to an ntfy topic when the app runs with `TWIN_PUSH_MODE=live` and the approval checkbox is ticked, and it refuses without both, but I have not sent one to my own phone yet. The public demo simulates on purpose.

The profile is small, eleven fields, and every one of them comes from my cv and github. There is no retrieval over documents, which is what I would add next if I wanted it to answer about specific projects in detail.

## how to run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

It opens on http://127.0.0.1:7860. With no environment variables it uses the scripted provider, which is what the space does. Set `TWIN_PROVIDER=openai` and `OPENAI_API_KEY` to use a real model. `TWIN_PUSH_MODE=simulate` is the default; `live` also needs `NTFY_TOPIC` and the checkbox.

```bash
python -m unittest -v test_agent
```

No key and no network needed for the tests.

## files

`app.py` is the gradio interface and the demo script. `agent_loop.py` has the provider interface, the openai adapter, the scripted provider and the loop. `tools.py` has the two schemas, the validator, the two tools and the allowlist. `profile_data.py` is the profile itself. `test_agent.py` is the tests.

No key is in the repo. `.env` is ignored and `.env.example` lists the names.
