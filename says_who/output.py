"""The JSON outputs a hook prints.

`systemMessage` reaches the user alone, per
https://code.claude.com/docs/en/hooks. Each constructor taking `person` puts
that one line there and the model's text in the field the model reads.
"""


def block(reason, person) -> dict:
    """A Stop or SubagentStop block whose `reason` the model reads."""
    return {"decision": "block", "reason": reason, "systemMessage": person}


def deny(reason, person) -> dict:
    """A PreToolUse denial whose `reason` the model reads, per https://code.claude.com/docs/en/hooks."""
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        },
        "systemMessage": person,
    }


def context(event, text, person) -> dict:
    """Output handing `text` to the model as `additionalContext` on `event`."""
    return {
        "hookSpecificOutput": {"hookEventName": event, "additionalContext": text},
        "systemMessage": person,
    }


def person_only(person) -> dict:
    """Output showing the user `person` and handing the model nothing."""
    return {"systemMessage": person}


def model_only_context(event, text) -> dict:
    """Output handing `text` to the model as `additionalContext`, hidden from the user."""
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}
