"""Tests for the loop.

python -m unittest -v test_agent

No key and no network. The scenarios use the scripted provider and the push
tool stays in simulate mode. MALFORMED_CALLS at the top is the list of bad
tool calls the loop has to refuse.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

from agent_loop import (
    LIMIT_ANSWER,
    DigitalTwinAgent,
    ModelReply,
    ScriptedProvider,
    ToolCall,
)
from profile_data import FACTS
from tools import LOOKUP_SCHEMA, NOTIFY_SCHEMA, TOOL_SCHEMAS, lookup_profile_fact

# every bad tool call the loop has to refuse: name, arguments, and why
MALFORMED_CALLS = [
    ("delete_repository", {"repo": "digital-twin"}, "tool is not in the allowlist"),
    ("lookup_profile_fact", {}, "required argument missing"),
    ("lookup_profile_fact", {"field": 42}, "wrong type"),
    ("lookup_profile_fact", {"field": "salary"}, "value outside the schema enum"),
    ("lookup_profile_fact", {"field": "role", "extra": "x"}, "unexpected argument"),
    ("lookup_profile_fact", "this is not json", "arguments are not JSON"),
    ("lookup_profile_fact", ["role"], "arguments are not an object"),
    ("request_push_notification", {"title": "", "body": "hi"}, "empty title"),
    ("request_push_notification", {"title": "x" * 81, "body": "hi"}, "title too long"),
    ("request_push_notification", {"title": "hi", "body": "there", "priority": "urgent"}, "priority outside the enum"),
    ("request_push_notification", {"title": "hi"}, "body missing"),
]


def agent_with(replies, **kwargs):
    return DigitalTwinAgent(provider=ScriptedProvider(replies), **kwargs)


class KnownFactTest(unittest.TestCase):
    def test_known_fact_is_looked_up_and_answered(self):
        result = agent_with(
            [
                ModelReply(tool_calls=[ToolCall("c1", "lookup_profile_fact", {"field": "role"})]),
                ModelReply(content="He is a Teaching Assistant at May University in Cairo."),
            ]
        ).respond("What does he do?")

        self.assertEqual(len(result.tool_runs), 1)
        self.assertEqual(result.rejections, [])
        self.assertTrue(result.tool_runs[0].result["found"])
        self.assertIn("Teaching Assistant", result.answer)
        self.assertEqual(len(result.steps), 2)


class MissingFactTest(unittest.TestCase):
    def test_out_of_enum_field_is_rejected_then_refused_in_words(self):
        result = agent_with(
            [
                ModelReply(tool_calls=[ToolCall("c1", "lookup_profile_fact", {"field": "salary"})]),
                ModelReply(content="I don't have his salary in the public profile."),
            ]
        ).respond("What is his salary?")

        self.assertEqual(result.tool_runs, [])
        self.assertEqual(len(result.rejections), 1)
        self.assertIn("must be one of", result.rejections[0].detail)
        self.assertIn("don't have", result.answer)

    def test_tool_reports_unknown_field_instead_of_inventing(self):
        self.assertEqual(lookup_profile_fact("salary"), {"found": False, "field": "salary", "note": "not in the public profile"})


class NotificationTest(unittest.TestCase):
    def test_push_is_simulated_in_demo_mode(self):
        result = agent_with(
            [
                ModelReply(tool_calls=[ToolCall("c1", "request_push_notification", {"title": "Twin", "body": "Hello", "priority": "high"})]),
                ModelReply(content="Sent (simulated)."),
            ]
        ).respond("Notify me that you are ready.")

        self.assertEqual(result.tool_runs[0].result["status"], "simulated")

    def test_live_push_is_blocked_without_human_approval(self):
        with mock.patch.dict(os.environ, {"TWIN_PUSH_MODE": "live"}, clear=False):
            result = agent_with(
                [
                    ModelReply(tool_calls=[ToolCall("c1", "request_push_notification", {"title": "Twin", "body": "Hello"})]),
                    ModelReply(content="I need your approval first."),
                ],
                allow_live_push=False,
            ).respond("Notify me.")

        self.assertEqual(result.tool_runs[0].result["status"], "blocked")

    def test_live_push_without_topic_errors_instead_of_sending(self):
        with mock.patch.dict(os.environ, {"TWIN_PUSH_MODE": "live", "NTFY_TOPIC": ""}, clear=False):
            result = agent_with(
                [
                    ModelReply(tool_calls=[ToolCall("c1", "request_push_notification", {"title": "Twin", "body": "Hello"})]),
                    ModelReply(content="No topic configured."),
                ],
                allow_live_push=True,
            ).respond("Notify me.")

        self.assertEqual(result.tool_runs[0].result["status"], "error")


class MalformedCallTest(unittest.TestCase):
    def test_every_malformed_call_is_refused_and_none_execute(self):
        for name, arguments, reason in MALFORMED_CALLS:
            with self.subTest(reason=reason):
                result = agent_with(
                    [
                        ModelReply(tool_calls=[ToolCall("c1", name, arguments)]),
                        ModelReply(content="Sorry, I can't do that."),
                    ]
                ).respond("Do the thing.")

                self.assertEqual(result.tool_runs, [], f"{name} executed with {arguments!r}")
                self.assertEqual(len(result.rejections), 1, f"{name} with {arguments!r} was not rejected")


class StepLimitTest(unittest.TestCase):
    def test_loop_stops_at_the_limit_instead_of_looping_forever(self):
        looping = ModelReply(tool_calls=[ToolCall("c1", "lookup_profile_fact", {"field": "role"})])
        agent = DigitalTwinAgent(provider=ScriptedProvider([looping] * 20), max_steps=3)
        result = agent.respond("Loop please.")

        self.assertEqual(result.answer, LIMIT_ANSWER)
        self.assertEqual(len(result.tool_runs), 3)
        self.assertEqual(result.steps[-1].kind, "limit")


class SchemaTest(unittest.TestCase):
    def test_schema_enum_matches_the_profile_fields(self):
        self.assertEqual(sorted(LOOKUP_SCHEMA["parameters"]["properties"]["field"]["enum"]), sorted(FACTS))

    def test_each_tool_has_a_schema_and_an_allowlist_entry(self):
        from tools import ALLOWED_TOOLS

        self.assertEqual([schema["name"] for schema in TOOL_SCHEMAS], sorted(ALLOWED_TOOLS))

    def test_notification_schema_requires_title_and_body(self):
        self.assertEqual(sorted(NOTIFY_SCHEMA["parameters"]["required"]), ["body", "title"])


if __name__ == "__main__":
    unittest.main()
