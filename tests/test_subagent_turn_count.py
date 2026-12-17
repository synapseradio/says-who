from __future__ import annotations

import unittest

from fixtures import (
    SOURCED_REPLY,
    UNSOURCED_CLAIM,
    stop,
    subagent_handback,
    subagent_stop,
)
from support import (
    STOP,
    SUBAGENT_HANDBACK,
    SUBAGENT_STOP,
    HookCase,
)

from says_who.messages import at_limit_line
from says_who.passes import BLOCK_CAP


class TurnCase(HookCase):
    def handback(self, message=UNSOURCED_CLAIM) -> dict | None:
        return self.run_pass(SUBAGENT_HANDBACK, subagent_handback(message))

    def subagent_stop(self, reply=UNSOURCED_CLAIM) -> dict | None:
        return self.run_pass(SUBAGENT_STOP, subagent_stop(reply))

    def assert_denied(self, result) -> None:
        assert result is not None, "the handback was allowed"
        assert result["hookSpecificOutput"]["permissionDecision"] == "deny", result

    def assert_blocked(self, result) -> None:
        assert result is not None, "the report was let through"
        assert result.get("decision") == "block", result

    def assert_person_line_alone(self, result) -> None:
        assert result == {"systemMessage": at_limit_line(1, BLOCK_CAP)}, result


class ASubagentTurnHoldsAtMostTwoBlocksAcrossBothHooks(TurnCase):
    def test_after_two_denials_the_report_is_let_through_and_later_passes_only_tell_the_person(
        self,
    ) -> None:
        self.assert_denied(self.handback())
        self.assert_denied(self.handback())
        self.assert_person_line_alone(self.handback())

        self.assert_person_line_alone(self.subagent_stop())
        self.assert_person_line_alone(self.handback())

    def test_a_denial_and_a_block_together_reach_the_limit(self) -> None:
        self.assert_denied(self.handback())
        self.assert_blocked(self.subagent_stop())

        self.assert_person_line_alone(self.handback())

    def test_a_clean_report_leaves_the_count_in_place(self) -> None:
        self.assert_denied(self.handback())
        self.assert_denied(self.handback())

        assert self.subagent_stop(SOURCED_REPLY) is None

        self.assert_person_line_alone(self.handback())


class AMainSessionsStopStartsOverAtEachFirstPass(TurnCase):
    def test_a_pass_that_follows_no_block_is_blocked_again_after_two_blocks(self) -> None:
        for index in range(BLOCK_CAP):
            result = self.run_pass(STOP, stop(UNSOURCED_CLAIM, stop_hook_active=index > 0))
            self.assert_blocked(result)
        self.assert_person_line_alone(
            self.run_pass(STOP, stop(UNSOURCED_CLAIM, stop_hook_active=True))
        )

        again = self.run_pass(STOP, stop(UNSOURCED_CLAIM, stop_hook_active=False))

        self.assert_blocked(again)


if __name__ == "__main__":
    unittest.main()
