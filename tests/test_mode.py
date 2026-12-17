from __future__ import annotations

import unittest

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
from support import HookCase, required

from says_who.delivery import rule_text


class WithEnforceOffNoEnforcementHookActs(HookCase):
    def test_each_enforcement_hook_stays_silent_and_exits_clean(self) -> None:
        transcript = self.transcript(user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM))
        hooks = (
            ("Stop", stop(UNSOURCED_CLAIM, session_id="stop-session")),
            ("SubagentStop", subagent_stop(UNSOURCED_CLAIM, agent_id="stop-agent")),
            ("handback", subagent_handback(UNSOURCED_CLAIM)),
            ("batch", post_tool_batch(transcript_path=transcript)),
        )
        for hook, payload in hooks:
            with self.subTest(hook=hook):
                result = self.fire(payload, env=self.enforce_set_to("false"))
                assert result is None, f"the {hook} hook acted with enforce off: {result}"


class WithEnforceOffTheRulesAreStillDelivered(HookCase):
    def test_each_start_delivers_the_same_rule_text_as_with_enforce_on(self) -> None:
        starts = (
            ("session start", session_start()),
            ("subagent start", subagent_start()),
        )
        expected = rule_text()
        assert expected, "the shipped rule file holds no rule text to compare against"
        for label, payload in starts:
            with self.subTest(start=label):
                result = required(self.fire(payload, env=self.enforce_set_to("false")))
                specific = result["hookSpecificOutput"]
                assert specific["hookEventName"] == payload["hook_event_name"]
                assert specific["additionalContext"] == expected


class OnlyFalseZeroNoAndOffTurnEnforcementOff(HookCase):
    def test_other_values_and_an_unset_setting_keep_enforcement_on(self) -> None:
        rows = (
            ("false", "false", False),
            ("zero", "0", False),
            ("no, capitalized", "No", False),
            ("off, upper case", "OFF", False),
            ("true", "true", True),
            ("empty", "", True),
            ("missing", None, True),
        )
        for number, (label, value, blocks) in enumerate(rows):
            with self.subTest(label):
                result = self.fire(
                    stop(UNSOURCED_CLAIM, session_id=f"mode-{number}"),
                    env=self.enforce_set_to(value),
                )
                if blocks:
                    assert required(result)["decision"] == "block"
                else:
                    assert result is None, f"enforce {value!r} did not turn enforcement off"


if __name__ == "__main__":
    unittest.main()
