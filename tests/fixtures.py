"""Invented sample data for every says-who test: sentences, hook payloads and transcript lines.

Each sentence and each payload shape is written here once. The subjects are
widgets, shelves and sprockets, so no sample reads as a real project, company
or customer. The payload fields are the ones https://code.claude.com/docs/en/hooks
documents for each event, with a builder per event.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

UNSOURCED_MARK = "[?]"
SECONDHAND_MARK = "[.?]"
MARKS = (UNSOURCED_MARK, SECONDHAND_MARK)


def claim_under(mark: str) -> str:
    """The sample claim, ending on `mark`."""
    return f"The widget has no other owners {mark}."


UNSOURCED_CLAIM = claim_under(UNSOURCED_MARK)
SECONDHAND_CLAIM = claim_under(SECONDHAND_MARK)
LATER_CLAIM = "The widget migration ran on every shelf [.?]."
FINAL_CLAIM = "The widget cache is shared across shelves [?]."
STALE_CLAIM = "The old widget reply stands unverified [?]."
COUNT_CLAIM = "The widget count is twelve [?]."
ORCHESTRATOR_CLAIM = "The orchestrator's widget claim stands unverified [?]."
DELEGATE_CLAIM = "The shelf list covers every widget [?]."
DRAFT_CLAIM = "The widget key changed [?]."
NEW_CLAIM = "The widget label changed too [?]."
LEDGER_CLAIM = "The sample volume holds seventy-one widgets [?]."
LEDGER_QUESTION = "how big is the sample"
LEDGER_WORDS = ("sample", "volume", "widgets", "seventy-one")

REWRITTEN_CLAIM = "The widget key changed (widgets.txt:12)."
SHELF_REPLY = "The widget shelf loads cleanly (shelf.txt:3)."
SOURCED_REPLY = "Every widget claim carries its source."
CHECKED_REPLY = "I checked it (widgets.txt:1)."
INTRO_LINE = "Here is what I found."
DONE_REPLY = "Done."

USER_REQUEST = "count the widgets on the shelf"
EARLIER_REQUEST = "list the gadgets in the crate"
RERUN_QUESTION = "why does every widget run repack?"
SHELF_REQUEST = "do the shelf-list task"
FOLLOW_UP_MESSAGE = "A new message: check the label too."
HOOK_FEEDBACK_TEXT = "Stop hook feedback: your reply carries unchecked claims."
SKILL_TEXT = "Base directory for this skill: /skills/sample"


def numbered_claim(index: int) -> str:
    """A claim no other sample sentence repeats, one per `index`."""
    return f"Widget claim {index} holds [?]."


# Transcript lines, as Claude Code records them in a session's .jsonl file.


def entry(kind: str, content: object) -> str:
    """One transcript line."""
    return json.dumps({"type": kind, "message": {"role": kind, "content": content}})


def user_text(text: str) -> str:
    return entry("user", text)


def assistant_text(text: str) -> str:
    return entry("assistant", [{"type": "text", "text": text}])


def tool_use(tool_use_id: str = "t1", name: str = "Read") -> str:
    return entry("assistant", [{"type": "tool_use", "id": tool_use_id, "name": name, "input": {}}])


def tool_result(tool_use_id: str = "t1") -> str:
    return entry("user", [{"type": "tool_result", "tool_use_id": tool_use_id, "content": "ok"}])


def injected_text(content: object, **fields: object) -> str:
    """A user entry Claude Code writes itself, flagged `isMeta`."""
    return json.dumps(
        {"type": "user", "isMeta": True, "message": {"role": "user", "content": content}, **fields}
    )


def hook_feedback() -> str:
    return injected_text(HOOK_FEEDBACK_TEXT)


def skill_text() -> str:
    return injected_text([{"type": "text", "text": SKILL_TEXT}])


def message_to_finished_subagent(sender: str) -> str:
    """A message sent to a subagent that already reported, from `sender`'s origin."""
    return injected_text(FOLLOW_UP_MESSAGE, origin={"kind": sender})


def write_transcript(path: Path, *lines: str) -> str:
    """Write `lines` as the transcript at `path`, returning the path as a string."""
    path.write_text("\n".join(lines) + "\n")
    return str(path)


# Hook payloads, one builder per event. A builder leaves out a field whose
# argument is None, which is how a test sends a payload without it.

SESSION_ID = "session-one"
AGENT_ID = "agent-one"
WORK_FOLDER = "/work/widgets"
MISSING_TRANSCRIPT = "/nonexistent/widgets/transcript.jsonl"


def tool_call(name: str, tool_use_id: str | None = None) -> dict:
    """One entry of a PostToolBatch payload's `tool_calls`."""
    return {
        "tool_name": name,
        "tool_input": {},
        "tool_use_id": tool_use_id or f"toolu-{name}",
        "tool_response": "ok",
    }


def _present(fields: dict) -> dict:
    return {key: value for key, value in fields.items() if value is not None}


def session_start(
    *,
    source: str = "startup",
    session_id: str = SESSION_ID,
    transcript_path: str = MISSING_TRANSCRIPT,
    **fields: object,
) -> dict:
    return {
        "session_id": session_id,
        "transcript_path": transcript_path,
        "cwd": WORK_FOLDER,
        "hook_event_name": "SessionStart",
        "source": source,
        **fields,
    }


def subagent_start(
    *,
    agent_id: str | None = AGENT_ID,
    session_id: str = SESSION_ID,
    transcript_path: str = MISSING_TRANSCRIPT,
    **fields: object,
) -> dict:
    return _present(
        {
            "session_id": session_id,
            "transcript_path": transcript_path,
            "cwd": WORK_FOLDER,
            "hook_event_name": "SubagentStart",
            "agent_id": agent_id,
            "agent_type": "general-purpose",
            **fields,
        }
    )


def post_tool_batch(
    *,
    tool_calls: Sequence[dict] | None = (tool_call("Edit"),),
    session_id: str = SESSION_ID,
    transcript_path: str = MISSING_TRANSCRIPT,
    agent_id: str | None = None,
    **fields: object,
) -> dict:
    return _present(
        {
            "session_id": session_id,
            "transcript_path": transcript_path,
            "cwd": WORK_FOLDER,
            "permission_mode": "default",
            "hook_event_name": "PostToolBatch",
            "tool_calls": None if tool_calls is None else list(tool_calls),
            "agent_id": agent_id,
            **fields,
        }
    )


def subagent_handback(
    message: str,
    *,
    agent_id: str = AGENT_ID,
    session_id: str = SESSION_ID,
    transcript_path: str = MISSING_TRANSCRIPT,
    **fields: object,
) -> dict:
    """The PreToolUse payload for the `SubagentHandback` tool, whose input carries the report."""
    return {
        "session_id": session_id,
        "transcript_path": transcript_path,
        "cwd": WORK_FOLDER,
        "permission_mode": "default",
        "hook_event_name": "PreToolUse",
        "tool_name": "SubagentHandback",
        "tool_input": {"message": message},
        "tool_use_id": "toolu-handback",
        "agent_id": agent_id,
        "agent_type": "general-purpose",
        **fields,
    }


def stop(
    reply: str,
    *,
    stop_hook_active: bool = False,
    session_id: str = SESSION_ID,
    transcript_path: str = MISSING_TRANSCRIPT,
    **fields: object,
) -> dict:
    return {
        "session_id": session_id,
        "transcript_path": transcript_path,
        "cwd": WORK_FOLDER,
        "permission_mode": "default",
        "hook_event_name": "Stop",
        "stop_hook_active": stop_hook_active,
        "last_assistant_message": reply,
        "background_tasks": [],
        "session_crons": [],
        **fields,
    }


def subagent_stop(
    reply: str,
    *,
    stop_hook_active: bool = False,
    agent_id: str = AGENT_ID,
    session_id: str = SESSION_ID,
    transcript_path: str = MISSING_TRANSCRIPT,
    agent_transcript_path: str = MISSING_TRANSCRIPT,
    **fields: object,
) -> dict:
    return {
        "session_id": session_id,
        "transcript_path": transcript_path,
        "cwd": WORK_FOLDER,
        "permission_mode": "default",
        "hook_event_name": "SubagentStop",
        "stop_hook_active": stop_hook_active,
        "agent_id": agent_id,
        "agent_type": "general-purpose",
        "agent_transcript_path": agent_transcript_path,
        "last_assistant_message": reply,
        "background_tasks": [],
        "session_crons": [],
        **fields,
    }


def payload_for(event: str | None, **fields: object) -> dict:
    """A payload for the event named `event`, whatever its builder needs, with `fields` over it.

    An event no builder covers gets the fields every event carries, and None
    leaves out the event's name.
    """
    builders = {
        "SessionStart": session_start,
        "SubagentStart": subagent_start,
        "PostToolBatch": post_tool_batch,
        "PreToolUse": lambda **extra: subagent_handback(SOURCED_REPLY, **extra),
        "Stop": lambda **extra: stop(SOURCED_REPLY, **extra),
        "SubagentStop": lambda **extra: subagent_stop(SOURCED_REPLY, **extra),
    }
    if event in builders:
        return builders[event](**fields)
    common = {"session_id": SESSION_ID, "transcript_path": MISSING_TRANSCRIPT, "cwd": WORK_FOLDER}
    return _present({**common, "hook_event_name": event, **fields})


def payload_text(event: str | None, **fields: object) -> str:
    """The JSON text of `payload_for`, as a hook reads it on stdin."""
    return json.dumps(payload_for(event, **fields))


def payload_with_every_kind_of_value(event: str) -> str:
    """The JSON text of a payload that holds each JSON value type, nested, over several lines."""
    return json.dumps(
        payload_for(
            event,
            tool_input={
                "command": 'echo "} {" \\ done',
                "nested": {"deep": [1, -2.5e3, {"k": []}]},
            },
            flags=[True, False, None],
            text='a } brace, a { brace, and a "quote"',
        ),
        indent=2,
    )


# Payload texts a hook cannot read as JSON, each with the event whose name it still carries.
TRUNCATED_PAYLOAD = '{"hook_event_name": "Stop", '
MALFORMED_PAYLOADS = (
    ("a bare word where a member belongs", '{"hook_event_name":"Stop", garbage}', "Stop"),
    ("a missing colon", '{"hook_event_name":"PreToolUse", "session_id" "abc"}', "PreToolUse"),
    ("a missing comma", '{"hook_event_name":"SubagentStop" "session_id":"abc"}', "SubagentStop"),
    (
        "an unclosed string",
        '{"hook_event_name":"PostToolBatch", "session_id":"abc}',
        "PostToolBatch",
    ),
    ("an unclosed inner object", '{"hook_event_name":"Stop", "tool_input":{"a":1}', "Stop"),
    ("an array closed by a brace", '{"hook_event_name":"PreToolUse", "list":[1, 2}', "PreToolUse"),
)


def payload_holding_raw_string(content: str) -> str:
    """Payload text whose `text` string holds `content` as written, with no escaping applied."""
    return '{"hook_event_name":"PreToolUse","text":"' + content + '"}'
