"""Tests for the passes after a block: a line still marked is sent back again, and at the block limit only the person is told.

uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_later_passes.py -v
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fixtures import (
    INTRO_LINE,
    SECONDHAND_CLAIM,
    SOURCED_REPLY,
    UNSOURCED_CLAIM,
    numbered_claim,
    stop,
)
from support import (
    STOP,
    hook_output,
    isolated_environment,
    required,
    run_hook,
)

from says_who.messages import at_limit_line
from says_who.passes import BLOCK_CAP

# The harness overrides a turn's next block after eight consecutive
# continuations, per https://code.claude.com/docs/en/hooks.
HARNESS_CONTINUATION_LIMIT = 8


class HookCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name)
        self.env = isolated_environment(root / "home", plugin_data=root / "data")

    def stop(self, message, *, again, key="session-one") -> dict | None:
        code, stdout, stderr = run_hook(
            stop(message, stop_hook_active=again, session_id=key), env=self.env, script=STOP
        )
        assert code == 0, f"{stdout}{stderr}"
        return hook_output(stdout)

    def assert_blocks_on(self, result, line) -> None:
        assert result is not None, "a finding the model was never sent went unreported"
        assert result.get("decision") == "block", "the finding never reached the model"
        assert f"- {line}" in result["reason"]


class ALaterPassAfterABlock(HookCase):
    def test_a_line_still_marked_after_a_block_is_sent_back_again_wherever_it_sits(self) -> None:
        for name, redone in (
            ("opening", UNSOURCED_CLAIM),
            ("buried", f"{INTRO_LINE}\n{UNSOURCED_CLAIM}"),
        ):
            with self.subTest(redone=name):
                self.assert_blocks_on(
                    self.stop(UNSOURCED_CLAIM, again=False, key=name), UNSOURCED_CLAIM
                )
                self.assert_blocks_on(self.stop(redone, again=True, key=name), UNSOURCED_CLAIM)

    def test_a_mark_first_written_after_the_block_is_sent_back(self) -> None:
        self.assert_blocks_on(self.stop(UNSOURCED_CLAIM, again=False), UNSOURCED_CLAIM)
        self.assert_blocks_on(
            self.stop(f"{UNSOURCED_CLAIM}\n{SECONDHAND_CLAIM}", again=True), SECONDHAND_CLAIM
        )

    def test_a_resolved_rewrite_draws_nothing(self) -> None:
        self.assert_blocks_on(self.stop(UNSOURCED_CLAIM, again=False), UNSOURCED_CLAIM)
        assert self.stop(SOURCED_REPLY, again=True) is None

    def test_fresh_marks_stop_blocking_before_the_harness_gives_up_on_the_turn(self) -> None:
        written = []
        for index in range(HARNESS_CONTINUATION_LIMIT):
            written.append(numbered_claim(index))
            result = required(self.stop("\n".join(written), again=index > 0))
            if "decision" not in result:
                assert "hookSpecificOutput" not in result, "the model is sent text past the limit"
                assert result["systemMessage"] == at_limit_line(len(written), BLOCK_CAP), (
                    "the person is not told how many marked lines the reply was left holding"
                )
                return
        self.fail("every pass blocked, so the turn runs until the harness ends it")


if __name__ == "__main__":
    unittest.main()
