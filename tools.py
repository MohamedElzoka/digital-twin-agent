"""The two tools and the json schemas for them.

The model is not trusted at this boundary. A call runs only if the name is in
the allowlist at the bottom of the file and the arguments pass the checks
above it. When a call is refused, the reason goes back to the model as a
normal tool result, so it can try something else instead of the loop dying.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from profile_data import FACTS

# the two schemas, written by hand rather than generated from the functions

LOOKUP_SCHEMA = {
    "name": "lookup_profile_fact",
    "description": (
        "Look up one fact about Mohamed from his public professional profile. "
        "Use it for anything about his role, education, skills, projects, "
        "experience, languages or links."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "field": {
                "type": "string",
                "description": "Which profile fact to read.",
                "enum": [
                    "name",
                    "headline",
                    "role",
                    "location",
                    "education",
                    "teaching",
                    "skills",
                    "projects",
                    "experience",
                    "languages",
                    "links",
                ],
            }
        },
        "required": ["field"],
        "additionalProperties": False,
    },
}

NOTIFY_SCHEMA = {
    "name": "request_push_notification",
    "description": (
        "Ask to send a push notification to Mohamed's own phone. Use it only "
        "when he explicitly asks to be notified or to be reminded of something."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Short notification title.",
                "minLength": 1,
                "maxLength": 80,
            },
            "body": {
                "type": "string",
                "description": "Notification text, one or two sentences.",
                "minLength": 1,
                "maxLength": 400,
            },
            "priority": {
                "type": "string",
                "description": "Delivery priority.",
                "enum": ["low", "normal", "high"],
            },
        },
        "required": ["title", "body"],
        "additionalProperties": False,
    },
}

TOOL_SCHEMAS = [LOOKUP_SCHEMA, NOTIFY_SCHEMA]

# the checks that run before anything is allowed to execute



def validate_arguments(schema: dict, raw_args) -> tuple[dict | None, str | None]:
    """Check one call against its schema.

    Returns the cleaned arguments and None when the call is fine, or None and a
    reason when it is not. Unknown keys, wrong types, values outside the enum
    and missing required fields are all refused.
    """
    params = schema["parameters"]

    if raw_args is None:
        raw_args = {}
    if isinstance(raw_args, str):
        try:
            raw_args = json.loads(raw_args)
        except json.JSONDecodeError as exc:
            return None, f"arguments were not valid JSON: {exc}"
    if not isinstance(raw_args, dict):
        return None, "arguments must be a JSON object"

    allowed = set(params["properties"])
    unexpected = set(raw_args) - allowed
    if unexpected and params.get("additionalProperties") is False:
        return None, f"unexpected argument(s): {sorted(unexpected)}"

    missing = [name for name in params.get("required", []) if name not in raw_args]
    if missing:
        return None, f"missing required argument(s): {missing}"

    clean: dict = {}
    for name, value in raw_args.items():
        spec = params["properties"].get(name)
        if spec is None:
            continue
        declared = spec.get("type")
        # bool is a subclass of int in python, so it is checked first
        if declared == "boolean":
            ok_type = isinstance(value, bool)
        elif declared == "integer":
            ok_type = isinstance(value, int) and not isinstance(value, bool)
        elif declared == "number":
            ok_type = isinstance(value, (int, float)) and not isinstance(value, bool)
        elif declared == "string":
            ok_type = isinstance(value, str)
        elif declared == "object":
            ok_type = isinstance(value, dict)
        elif declared == "array":
            ok_type = isinstance(value, list)
        else:
            ok_type = True
        if not ok_type:
            return None, f"argument {name!r} must be of type {spec.get('type')}"

        if "enum" in spec and value not in spec["enum"]:
            return None, f"argument {name!r} must be one of {spec['enum']}"
        if isinstance(value, str):
            if "minLength" in spec and len(value) < spec["minLength"]:
                return None, f"argument {name!r} is shorter than {spec['minLength']}"
            if "maxLength" in spec and len(value) > spec["maxLength"]:
                return None, f"argument {name!r} is longer than {spec['maxLength']}"
        clean[name] = value

    return clean, None


# the tools themselves


def lookup_profile_fact(field: str) -> dict:
    """Read one fact from the profile. A field that is not there comes back as not found."""
    value = FACTS.get(field)
    if value is None:
        return {
            "found": False,
            "field": field,
            "note": "not in the public profile",
        }
    return {"found": True, "field": field, "value": value}


def request_push_notification(
    title: str,
    body: str,
    priority: str = "normal",
    *,
    allow_live: bool = False,
) -> dict:
    """Send a push, or pretend to.

    Live sending needs two things that have nothing to do with the model: the
    app set to live, and the approval checkbox. The flag for the checkbox is
    passed in by the loop, so a tool call cannot approve itself. The public
    demo stays in simulate mode and never touches the network.
    """
    mode = os.getenv("TWIN_PUSH_MODE", "simulate").strip().lower()

    if mode != "live":
        return {
            "status": "simulated",
            "title": title,
            "body": body,
            "priority": priority,
            "note": "public demo: nothing was sent",
        }

    if not allow_live:
        return {
            "status": "blocked",
            "reason": "live push needs the user's approval checkbox in the UI",
        }

    topic = os.getenv("NTFY_TOPIC", "").strip()
    if not topic:
        return {"status": "error", "reason": "NTFY_TOPIC is not set in the environment"}

    request = urllib.request.Request(
        f"https://ntfy.sh/{urllib.parse.quote(topic)}",
        data=body.encode("utf-8"),
        headers={
            "Title": title.encode("ascii", "replace").decode("ascii"),
            "Priority": {"low": "2", "normal": "3", "high": "4"}.get(priority, "3"),
            "Tags": "robot",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return {
                "status": "sent",
                "http_status": response.status,
                "title": title,
                "priority": priority,
            }
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as exc:
        return {"status": "error", "reason": f"push failed: {exc}"}


# the allowlist. if a name is not in this dict the loop will not run it

ALLOWED_TOOLS = {
    "lookup_profile_fact": lookup_profile_fact,
    "request_push_notification": request_push_notification,
}
