"""The gradio window.

python app.py

The checkbox under the chat is the approval for a real push. It goes into the
agent when it is built, not into the tool call, so the model cannot set it.
"""

from __future__ import annotations

import json
import os

import gradio as gr

# the space runs on zero gpu hardware, and hugging face refuses to start such a
# space unless the app has at least one gpu decorated function. this app does
# no gpu work, so the function below exists only to satisfy that check and is
# never called. it is skipped when the spaces package is not installed, which
# is what happens when the app runs locally.
try:
    import spaces
except ImportError:
    spaces = None

if spaces is not None:
    @spaces.GPU(duration=1)
    def startup_check():
        return True

from agent_loop import (
    DigitalTwinAgent,
    ModelReply,
    OpenAIProvider,
    ScriptedProvider,
    ToolCall,
)

# the three scenarios from the lab, written out as a script. this is what runs
# when there is no key, including on the space. with TWIN_PROVIDER=openai the
# real model drives the loop instead.
DEMO_SCRIPT = {
    "role": [
        ModelReply(tool_calls=[ToolCall("call_1", "lookup_profile_fact", {"field": "role"})]),
        ModelReply(content="He is a Teaching Assistant at May University in Cairo, in the Faculty of Computers and AI, where he teaches Python and AI."),
    ],
    "salary": [
        ModelReply(tool_calls=[ToolCall("call_1", "lookup_profile_fact", {"field": "salary"})]),
        ModelReply(content="I don't have his salary in the public profile, so I won't guess. I can tell you about his role, projects or skills."),
    ],
    "notify": [
        ModelReply(tool_calls=[ToolCall("call_1", "request_push_notification", {"title": "Digital twin", "body": "Reminder requested from the twin demo.", "priority": "normal"})]),
        ModelReply(content="Done: the notification went through the push tool. On this public demo it is simulated, so nothing reaches a phone."),
    ],
}


def build_provider(prompt: str):
    if os.getenv("TWIN_PROVIDER", "demo").strip().lower() == "openai":
        return OpenAIProvider()
    lowered = prompt.lower()
    if any(word in lowered for word in ("notify", "remind", "push", "نبه", "فكر")):
        return ScriptedProvider(DEMO_SCRIPT["notify"])
    if any(word in lowered for word in ("salary", "paid", "pay", "مرتب", "راتب")):
        return ScriptedProvider(DEMO_SCRIPT["salary"])
    return ScriptedProvider(DEMO_SCRIPT["role"])


def chat(message: str, history: list[dict], allow_live: bool):
    if not message.strip():
        return history, ""

    provider = build_provider(message)
    agent = DigitalTwinAgent(provider=provider, allow_live_push=bool(allow_live))
    result = agent.respond(message, history=history)

    history = history + [
        {"role": "user", "content": message},
        {"role": "assistant", "content": result.answer},
    ]

    trace = {
        "mode": "live push allowed" if allow_live else "simulated push",
        "steps": [
            {"step": step.n, "kind": step.kind, "detail": step.detail, "result": step.result}
            for step in result.steps
        ],
    }
    return history, json.dumps(trace, indent=2, ensure_ascii=False, default=str)


with gr.Blocks(title="Mohamed Ayman Elzoka - digital twin") as demo:
    gr.Markdown(
        "# Digital twin\n"
        "A small agent that answers questions about Mohamed from his public profile. "
        "It has two tools: `lookup_profile_fact` and `request_push_notification`. "
        "The public demo only simulates sending."
    )
    chatbot = gr.Chatbot(label="Twin", height=360)
    message_box = gr.Textbox(label="Your question", placeholder="What does he work on?")
    with gr.Accordion("Tool trace", open=False):
        trace_box = gr.Code(label="What the loop did", language="json")
    allow_live = gr.Checkbox(
        label="Allow a real push notification to my device",
        value=False,
        info="Off by default. Only works in live mode with a topic set.",
    )
    send = gr.Button("Send", variant="primary")

    send.click(chat, [message_box, chatbot, allow_live], [chatbot, trace_box])
    message_box.submit(chat, [message_box, chatbot, allow_live], [chatbot, trace_box])

if __name__ == "__main__":
    demo.launch()
