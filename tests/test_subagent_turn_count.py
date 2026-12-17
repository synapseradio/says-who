"""Tests for the block count of a subagent's turn: handback denials and SubagentStop blocks add up to two.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_subagent_turn_count.py -v

A subagent that delivers its report through SubagentHandback is denied at
most BLOCK_CAP times in a turn, and one that ends on SubagentStop is blocked at
most that often; a subagent can meet both hooks in one turn, and the harness
ends a subagent whose report is refused too often. The tests drive the hook
scripts for one agent_id and one data folder. A main session's Stop still
starts its count over at each pass that follows no block.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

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
    hook_output,
    isolated_environment,
    run_hook,
)

from says_who.messages import at_limit_line
from says_who.passes import BLOCK_CAP


class TurnCase(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        self.env = isolated_environment(root / "home", plugin_data=root / "data")

    def run_pass(self, script, payload) -> dict | None:
        code, stdout, stderr = run_hook(payload, env=self.env, script=script)
        assert code == 0, f"exit {code}: {stderr}"
        return hook_output(stdout)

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
