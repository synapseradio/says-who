def block(reason, person) -> dict:
    return {"decision": "block", "reason": reason, "systemMessage": person}


def deny(reason, person) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        },
        "systemMessage": person,
    }


def context(event, text, person) -> dict:
    return {**model_only_context(event, text), "systemMessage": person}


def person_only(person) -> dict:
    return {"systemMessage": person}


def model_only_context(event, text) -> dict:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}
