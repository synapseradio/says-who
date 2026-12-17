from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

UNSOURCED_MARK = "[?]"
SECONDHAND_MARK = "[.?]"


def claim_under(mark: str) -> str:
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
DONE_REPLY = "Done."

USER_REQUEST = "count the widgets on the shelf"
EARLIER_REQUEST = "list the gadgets in the crate"
RERUN_QUESTION = "why does every widget run repack?"
SHELF_REQUEST = "do the shelf-list task"
FOLLOW_UP_MESSAGE = "A new message: check the label too."
HOOK_FEEDBACK_TEXT = "Stop hook feedback: your reply carries unchecked claims."
SKILL_TEXT = "Base directory for this skill: /skills/sample"


def entry(kind: str, content: object, **fields: object) -> str:
    return json.dumps({"type": kind, "message": {"role": kind, "content": content}, **fields})


def user_text(text: str) -> str:
    return entry("user", text)


def assistant_text(text: str) -> str:
    return entry("assistant", [{"type": "text", "text": text}])


def tool_use(tool_use_id: str = "t1") -> str:
    return entry("assistant", [{"type": "tool_use", "id": tool_use_id, "name": "Read", "input": {}}])


def tool_result(tool_use_id: str = "t1") -> str:
    return entry("user", [{"type": "tool_result", "tool_use_id": tool_use_id, "content": "ok"}])


def injected_text(content: object, **fields: object) -> str:
    return entry("user", content, isMeta=True, **fields)


def hook_feedback() -> str:
    return injected_text(HOOK_FEEDBACK_TEXT)


def skill_text() -> str:
    return injected_text([{"type": "text", "text": SKILL_TEXT}])


def sent_message(sender: str, *, injected: bool) -> str:
    origin = {"kind": sender}
    if injected:
        return injected_text(FOLLOW_UP_MESSAGE, origin=origin)
    return entry("user", FOLLOW_UP_MESSAGE, origin=origin)


def write_transcript(path: Path, *lines: str) -> str:
    path.write_text("\n".join(lines) + "\n")
    return str(path)


SESSION_ID = "session-one"
AGENT_ID = "agent-one"
WORK_FOLDER = "/work/widgets"
MISSING_TRANSCRIPT = "/nonexistent/widgets/transcript.jsonl"


def tool_call(name: str) -> dict:
    return {
        "tool_name": name,
        "tool_input": {},
        "tool_use_id": f"toolu-{name}",
        "tool_response": "ok",
    }


def session_start(**fields: object) -> dict:
    return {
        "session_id": SESSION_ID,
        "transcript_path": MISSING_TRANSCRIPT,
        "cwd": WORK_FOLDER,
        "hook_event_name": "SessionStart",
        "source": "startup",
        **fields,
    }


def subagent_start(*, agent_id: str = AGENT_ID, session_id: str = SESSION_ID) -> dict:
    return {
        "session_id": session_id,
        "transcript_path": MISSING_TRANSCRIPT,
        "cwd": WORK_FOLDER,
        "hook_event_name": "SubagentStart",
        "agent_id": agent_id,
        "agent_type": "general-purpose",
    }


def post_tool_batch(
    *,
    tool_calls: Sequence[dict] = (tool_call("Edit"),),
    session_id: str = SESSION_ID,
    transcript_path: str = MISSING_TRANSCRIPT,
    **fields: object,
) -> dict:
    return {
        "session_id": session_id,
        "transcript_path": transcript_path,
        "cwd": WORK_FOLDER,
        "permission_mode": "default",
        "hook_event_name": "PostToolBatch",
        "tool_calls": list(tool_calls),
        **fields,
    }


def subagent_handback(message: str) -> dict:
    return {
        "session_id": SESSION_ID,
        "transcript_path": MISSING_TRANSCRIPT,
        "cwd": WORK_FOLDER,
        "permission_mode": "default",
        "hook_event_name": "PreToolUse",
        "tool_name": "SubagentHandback",
        "tool_input": {"message": message},
        "tool_use_id": "toolu-handback",
        "agent_id": AGENT_ID,
        "agent_type": "general-purpose",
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


def payload_for(event: str, **fields: object) -> dict:
    builders = {
        "SessionStart": session_start,
        "SubagentStart": subagent_start,
        "PostToolBatch": post_tool_batch,
        "PreToolUse": lambda: subagent_handback(SOURCED_REPLY),
        "Stop": lambda **extra: stop(SOURCED_REPLY, **extra),
        "SubagentStop": lambda **extra: subagent_stop(SOURCED_REPLY, **extra),
    }
    return builders[event](**fields)


def payload_text(event: str, **fields: object) -> str:
    return json.dumps(payload_for(event, **fields), separators=(",", ":"), ensure_ascii=False)
