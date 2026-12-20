"""Gradio UI for the digital twin.

Run it with:  python app.py
The UI owns the approval checkbox; the model never sees it as a tool argument.
"""

from __future__ import annotations

import json
import os

import gradio as gr

from agent_loop import (
    DigitalTwinAgent,
    ModelReply,
    OpenAIProvider,
    ScriptedProvider,
    ToolCall,
)

# Offline demo script: the same three scenarios the lab asks for, so the app
# runs with no API key. With TWIN_PROVIDER=openai the real model drives the loop.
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
        info="Off by default. Only works when the app runs in live mode with a topic configured.",
    )
    send = gr.Button("Send", variant="primary")

    send.click(chat, [message_box, chatbot, allow_live], [chatbot, trace_box])
    message_box.submit(chat, [message_box, chatbot, allow_live], [chatbot, trace_box])

if __name__ == "__main__":
    demo.launch()
