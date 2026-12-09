"""Tests for the `enforce` plugin option: off, the rules are still delivered and no enforcement hook acts.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_mode.py -v

Claude Code exports the option to each hook as CLAUDE_PLUGIN_OPTION_ENFORCE. Each
hook case runs the real script in a child process under an isolated environment,
with that variable set, empty, or absent. The enforcement hooks get the payloads
that draw output when the option is on, so a silent hook with the option off is
the option's doing and no payload's.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from support import (
    POST_TOOL_BATCH,
    SESSION_START,
    STOP,
    SUBAGENT_HANDBACK,
    SUBAGENT_START,
    SUBAGENT_STOP,
    assistant_text,
    hook_output,
    required,
    run_hook,
    user_text,
)
from test_verify_marks import HookCase

from says_who.delivery import rule_text

OPTION = "CLAUDE_PLUGIN_OPTION_ENFORCE"
UNSET = None
ON_VALUES = (UNSET, "", "true")
MARKED = "The endpoint has no other callers [?]."


class EnforceCase(HookCase):
    def environment(self, value: str | None) -> dict[str, str]:
        """The case's isolated environment with the option set to `value`, or absent for None."""
        env = {key: item for key, item in self.env.items() if key != OPTION}
        if value is not None:
            env[OPTION] = value
        return env

    def enforcement_runs(self, tag: str) -> dict[str, tuple[Path, dict]]:
        """A payload per enforcement hook that draws output with the option on.

        `tag` keeps each run's agent and session distinct, so that no run meets
        a per-turn block limit or a line already shown in an earlier one.
        """
        transcript = self.transcript(user_text("do the thing"), assistant_text(MARKED), name=tag)
        reply = {"stop_hook_active": False, "last_assistant_message": MARKED}
        return {
            "Stop": (STOP, reply),
            "SubagentStop": (SUBAGENT_STOP, reply),
            "handback": (
                SUBAGENT_HANDBACK,
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "SubagentHandback",
                    "tool_input": {"message": MARKED},
                    "agent_id": f"agent-{tag}",
                },
            ),
            "batch": (
                POST_TOOL_BATCH,
                {
                    "hook_event_name": "PostToolBatch",
                    "session_id": f"session-{tag}",
                    "transcript_path": transcript,
                    "tool_calls": [{"tool_name": "Edit", "tool_input": {}, "tool_use_id": "e1"}],
                },
            ),
        }

    def run_with(self, value: str | None, script: Path, payload: dict) -> dict | None:
        code, out, err = run_hook(payload, env=self.environment(value), script=script)
        assert code == 0, err
        return hook_output(out)


class WithEnforceOffNoEnforcementHookActs(EnforceCase):
    def test_each_enforcement_hook_stays_silent_and_exits_clean(self) -> None:
        for hook, (script, payload) in self.enforcement_runs("off").items():
            with self.subTest(hook=hook):
                result = self.run_with("false", script, payload)
                assert result is None, f"the {hook} hook acted with enforce off: {result}"


class WithEnforceOffTheRulesAreStillDelivered(EnforceCase):
    def test_each_start_delivers_the_same_rule_text_as_with_enforce_on(self) -> None:
        starts = (
            ("session start", SESSION_START, {"hook_event_name": "SessionStart", "source": "startup"}),
            ("subagent start", SUBAGENT_START, {"hook_event_name": "SubagentStart"}),
        )
        expected = rule_text()
        assert expected, "the shipped rule file holds no rule text to compare against"
        for value in ("false", *ON_VALUES):
            for label, script, payload in starts:
                with self.subTest(enforce=value, start=label):
                    result = required(self.run_with(value, script, payload))
                    specific = result["hookSpecificOutput"]
                    assert specific["hookEventName"] == payload["hook_event_name"]
                    assert specific["additionalContext"] == expected


class WithEnforceUnsetEmptyOrTrueEveryEnforcementHookActs(EnforceCase):
    def test_a_marked_claim_is_still_caught_by_each_hook(self) -> None:
        for index, value in enumerate(ON_VALUES):
            for hook, (script, payload) in self.enforcement_runs(f"on-{index}").items():
                with self.subTest(enforce=value, hook=hook):
                    result = required(self.run_with(value, script, payload))
                    if hook in ("Stop", "SubagentStop"):
                        assert result["decision"] == "block"
                    elif hook == "handback":
                        assert result["hookSpecificOutput"]["permissionDecision"] == "deny"
                    else:
                        assert MARKED in result["hookSpecificOutput"]["additionalContext"]


class OnlyFalseZeroNoAndOffTurnEnforcementOff(unittest.TestCase):
    def test_other_values_and_an_unset_setting_keep_enforcement_on(self) -> None:
        from says_who.mode import OPTION_ENV, enforcing

        assert OPTION_ENV == OPTION
        # (label, value, enforcing)
        rows = (
            ("false", "false", False),
            ("zero", "0", False),
            ("no", "no", False),
            ("off", "off", False),
            ("padded and capitalized", "  False\n", False),
            ("upper case", "OFF", False),
            ("mixed case", "No", False),
            ("true", "true", True),
            ("one", "1", True),
            ("yes", "yes", True),
            ("on", "on", True),
            ("a word that is not an off value", "disabled", True),
            ("a truncated off value", "fals", True),
            ("empty", "", True),
            ("spaces only", "   ", True),
        )
        for label, value, expected in rows:
            with self.subTest(label):
                assert enforcing({OPTION: value}) is expected
        assert enforcing({}) is True, "an unset option reads as on"


if __name__ == "__main__":
    unittest.main()
