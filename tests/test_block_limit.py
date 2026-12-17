from __future__ import annotations

import unittest

from fixtures import (
    DONE_REPLY,
    SECONDHAND_CLAIM,
    SOURCED_REPLY,
    UNSOURCED_CLAIM,
    stop,
    subagent_handback,
    subagent_stop,
)
from support import HookCase, required

from says_who.messages import at_limit_line
from says_who.passes import BLOCK_CAP


class ALaterPassAfterABlock(HookCase):
    def stop(self, reply, *, again) -> dict | None:
        return self.fire(stop(reply, stop_hook_active=again))

    def test_a_rewrite_that_keeps_the_old_marked_line_and_adds_a_new_one_lists_both(self) -> None:
        required(self.stop(UNSOURCED_CLAIM, again=False))

        result = required(self.stop(f"{UNSOURCED_CLAIM}\n{SECONDHAND_CLAIM}", again=True))

        assert result["decision"] == "block"
        assert UNSOURCED_CLAIM in result["reason"], "the line still marked was not sent back"
        assert SECONDHAND_CLAIM in result["reason"], "the line marked in the rewrite was missed"

    def test_a_rewrite_with_every_mark_resolved_draws_nothing(self) -> None:
        required(self.stop(UNSOURCED_CLAIM, again=False))

        assert self.stop(SOURCED_REPLY, again=True) is None


class AMainSessionReplyStillMarkedAfterTwoBlocks(HookCase):
    def test_the_person_is_told_and_claude_is_sent_nothing_until_the_next_turn(self) -> None:
        for index in range(BLOCK_CAP):
            blocked = required(self.fire(stop(UNSOURCED_CLAIM, stop_hook_active=index > 0)))
            assert blocked["decision"] == "block"

        at_limit = self.fire(stop(UNSOURCED_CLAIM, stop_hook_active=True))
        assert at_limit == {"systemMessage": at_limit_line(1, BLOCK_CAP)}, at_limit

        next_turn = required(self.fire(stop(UNSOURCED_CLAIM, stop_hook_active=False)))
        assert next_turn["decision"] == "block", "the next turn started with the limit spent"


class ASubagentReportDeniedTwice(HookCase):
    def handback(self) -> dict | None:
        return self.fire(subagent_handback(UNSOURCED_CLAIM))

    def assert_denied(self, result) -> None:
        specific = required(result)["hookSpecificOutput"]
        assert specific["permissionDecision"] == "deny", result

    def test_the_third_handback_is_let_through_and_a_clean_closing_text_draws_nothing(self) -> None:
        self.assert_denied(self.handback())
        self.assert_denied(self.handback())

        third = self.handback()
        assert third == {"systemMessage": at_limit_line(1, BLOCK_CAP)}, third

        assert self.fire(subagent_stop(DONE_REPLY)) is None

    def test_a_denied_handback_and_a_blocked_stop_together_reach_the_limit(self) -> None:
        self.assert_denied(self.handback())
        blocked = required(self.fire(subagent_stop(UNSOURCED_CLAIM)))
        assert blocked["decision"] == "block"

        next_handback = self.handback()

        assert next_handback == {"systemMessage": at_limit_line(1, BLOCK_CAP)}, next_handback


if __name__ == "__main__":
    unittest.main()
