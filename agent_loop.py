"""The loop, in plain python.

One step is: ask the provider for a reply. If it is text, that is the answer.
If it asks for tools, check the name and the arguments, run the ones that pass,
send the results back, and ask again. Stop at the step limit.

No framework. The provider sits behind a small interface so the loop can run
against the real sdk or against a script with no key and no network.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Protocol

from tools import ALLOWED_TOOLS, TOOL_SCHEMAS, validate_arguments

MAX_STEPS = 6

SYSTEM_PROMPT = (
    "You are Mohamed Ayman Elzoka's digital twin, a small assistant that answers "
    "questions about him from his public professional profile.\n"
    "Rules:\n"
    "1. Only state profile facts you got back from lookup_profile_fact. Never fill "
    "a gap from memory or guesswork.\n"
    "2. If the profile does not have the fact, say plainly that you don't have it "
    "and offer what you do have.\n"
    "3. Call request_push_notification only when the user asks to be notified or "
    "reminded of something. Otherwise do not call it.\n"
    "4. Answer in two or three sentences unless the user asks for detail."
)

LIMIT_ANSWER = (
    "I couldn't finish that within my step limit, and I'd rather stop than guess. "
    "Try asking about one thing at a time."
)


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: Any


@dataclass
class ModelReply:
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)


class Provider(Protocol):
    def complete(self, messages: list[dict], tools: list[dict]) -> ModelReply:
        ...


class ScriptedProvider:
    """Replays a fixed list of replies.

    Used by the tests and by the space, so the loop can be run end to end
    without a key and without a network call.
    """

    def __init__(self, replies: list[ModelReply]):
        self._replies = list(replies)
        self.calls = 0

    def complete(self, messages: list[dict], tools: list[dict]) -> ModelReply:
        self.calls += 1
        if not self._replies:
            return ModelReply(content="(script finished)")
        return self._replies.pop(0)


class OpenAIProvider:
    """One chat completion per step."""

    def __init__(self, model: str | None = None):
        from openai import OpenAI  # imported here so the tests need no key

        self.client = OpenAI()
        self.model = model or os.getenv("TWIN_MODEL", "gpt-4o-mini")

    def complete(self, messages: list[dict], tools: list[dict]) -> ModelReply:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=[{"type": "function", "function": schema} for schema in tools],
            tool_choice="auto",
            temperature=0.2,
        )
        message = response.choices[0].message
        calls = [
            ToolCall(id=call.id, name=call.function.name, arguments=call.function.arguments)
            for call in (message.tool_calls or [])
        ]
        return ModelReply(content=message.content, tool_calls=calls)


@dataclass
class Step:
    n: int
    kind: str  # tool, rejected, answer or limit
    detail: str
    result: Any = None


@dataclass
class AgentResult:
    answer: str
    steps: list[Step]

    @property
    def tool_runs(self) -> list[Step]:
        return [step for step in self.steps if step.kind == "tool"]

    @property
    def rejections(self) -> list[Step]:
        return [step for step in self.steps if step.kind == "rejected"]


class DigitalTwinAgent:
    """The loop. One instance per conversation is fine, it keeps no state."""

    def __init__(
        self,
        provider: Provider,
        max_steps: int = MAX_STEPS,
        allow_live_push: bool = False,
        system_prompt: str = SYSTEM_PROMPT,
    ):
        self.provider = provider
        self.max_steps = max_steps
        self.allow_live_push = allow_live_push
        self.system_prompt = system_prompt

    def respond(self, user_message: str, history: list[dict] | None = None) -> AgentResult:
        messages: list[dict] = [{"role": "system", "content": self.system_prompt}]
        for turn in history or []:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": user_message})

        steps: list[Step] = []

        for step_no in range(1, self.max_steps + 1):
            reply = self.provider.complete(messages, TOOL_SCHEMAS)

            if not reply.tool_calls:
                answer = (reply.content or "").strip() or "I don't have an answer for that."
                steps.append(Step(step_no, "answer", answer))
                return AgentResult(answer, steps)

            messages.append(
                {
                    "role": "assistant",
                    "content": reply.content or "",
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.name,
                                "arguments": call.arguments
                                if isinstance(call.arguments, str)
                                else json.dumps(call.arguments),
                            },
                        }
                        for call in reply.tool_calls
                    ],
                }
            )

            for call in reply.tool_calls:
                schema = next((item for item in TOOL_SCHEMAS if item["name"] == call.name), None)

                if call.name not in ALLOWED_TOOLS or schema is None:
                    reason = f"tool {call.name!r} is not in the allowlist"
                    steps.append(Step(step_no, "rejected", reason))
                    messages.append(self._tool_message(call.id, {"error": reason}))
                    continue

                arguments, error = validate_arguments(schema, call.arguments)
                if error is not None:
                    reason = f"{call.name}: {error}"
                    steps.append(Step(step_no, "rejected", reason))
                    messages.append(self._tool_message(call.id, {"error": reason}))
                    continue

                # the approval flag comes from here, never from the model's arguments
                extra = {"allow_live": self.allow_live_push} if call.name == "request_push_notification" else {}

                try:
                    result = ALLOWED_TOOLS[call.name](**arguments, **extra)
                except Exception as exc:  # a broken tool should not kill the chat
                    reason = f"{call.name} raised {type(exc).__name__}: {exc}"
                    steps.append(Step(step_no, "rejected", reason))
                    messages.append(self._tool_message(call.id, {"error": reason}))
                    continue

                steps.append(Step(step_no, "tool", f"{call.name}({json.dumps(arguments, ensure_ascii=False)})", result))
                messages.append(self._tool_message(call.id, result))

        steps.append(Step(self.max_steps + 1, "limit", f"stopped after {self.max_steps} steps"))
        return AgentResult(LIMIT_ANSWER, steps)

    @staticmethod
    def _tool_message(call_id: str, payload: Any) -> dict:
        return {
            "role": "tool",
            "tool_call_id": call_id,
            "content": json.dumps(payload, ensure_ascii=False, default=str),
        }
