"""Tests for the `enforce` plugin option: off, the rules are still delivered and no enforcement hook acts.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_mode.py -v

Claude Code exports the option to each hook as CLAUDE_PLUGIN_OPTION_ENFORCE. Each
hook case runs the real script in a child process under an isolated environment,
with that variable set to `false`. The enforcement hooks get the payloads that
draw output when the option is on, so a silent hook is the option's doing and no
payload's.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from fixtures import (
    UNSOURCED_CLAIM,
    USER_REQUEST,
    assistant_text,
    post_tool_batch,
    session_start,
    stop,
    subagent_handback,
    subagent_start,
    subagent_stop,
    user_text,
)
from support import (
    POST_TOOL_BATCH,
    SESSION_START,
    STOP,
    SUBAGENT_HANDBACK,
    SUBAGENT_START,
    SUBAGENT_STOP,
    required,
)
from test_verify_marks import HookCase

from says_who.delivery import rule_text

OPTION = "CLAUDE_PLUGIN_OPTION_ENFORCE"


class EnforceCase(HookCase):
    def environment(self, value: str) -> dict[str, str]:
        """The case's isolated environment with the option set to `value`."""
        return {**self.env, OPTION: value}

    def run_with(self, value: str, script: Path, payload: dict) -> dict | None:
        return self.run_pass(payload, script, env=self.environment(value))


class WithEnforceOffNoEnforcementHookActs(EnforceCase):
    def test_each_enforcement_hook_stays_silent_and_exits_clean(self) -> None:
        transcript = self.transcript(user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM))
        hooks = (
            ("Stop", STOP, stop(UNSOURCED_CLAIM, session_id="stop-session")),
            ("SubagentStop", SUBAGENT_STOP, subagent_stop(UNSOURCED_CLAIM, agent_id="stop-agent")),
            ("handback", SUBAGENT_HANDBACK, subagent_handback(UNSOURCED_CLAIM)),
            ("batch", POST_TOOL_BATCH, post_tool_batch(transcript_path=transcript)),
        )
        for hook, script, payload in hooks:
            with self.subTest(hook=hook):
                result = self.run_with("false", script, payload)
                assert result is None, f"the {hook} hook acted with enforce off: {result}"


class WithEnforceOffTheRulesAreStillDelivered(EnforceCase):
    def test_each_start_delivers_the_same_rule_text_as_with_enforce_on(self) -> None:
        starts = (
            ("session start", SESSION_START, session_start()),
            ("subagent start", SUBAGENT_START, subagent_start()),
        )
        expected = rule_text()
        assert expected, "the shipped rule file holds no rule text to compare against"
        for label, script, payload in starts:
            with self.subTest(start=label):
                result = required(self.run_with("false", script, payload))
                specific = result["hookSpecificOutput"]
                assert specific["hookEventName"] == payload["hook_event_name"]
                assert specific["additionalContext"] == expected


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
