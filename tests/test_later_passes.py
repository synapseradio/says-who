"""Tests for the passes after a block: a line still marked is sent back again, and at the block limit only the person is told.

uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_later_passes.py -v
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from support import (
    STOP,
    SUBAGENT_STOP,
    hook_output,
    isolated_environment,
    required,
    run_hook,
)

FIRST = "The parser keeps three tests [?]."
SECOND = "The vendor said the flag is gone [.?]."
MENTION = "The unsourced mark, `[?]`, ends a clause nobody sourced."
PROSE = "Here is what I found."
# The harness overrides a turn's next block after eight consecutive
# continuations, per https://code.claude.com/docs/en/hooks.
HARNESS_CONTINUATION_LIMIT = 8


def assert_a_block_or_the_person_line_alone(result) -> None:
    """A block holds a model text and a one-line person line that differs from it; else the line stands alone."""
    line = result.get("systemMessage")
    assert isinstance(line, str), f"no line reaches the person: {result}"
    assert line, "the person line is empty"
    assert "\n" not in line, "the person line spans several lines"
    if "decision" in result:
        assert result["decision"] == "block"
        assert line != result["reason"], "the person is shown the full model text"
    else:
        assert set(result) == {"systemMessage"}, f"an unblocked output carries more: {result}"


class HookCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name)
        self.env = isolated_environment(root / "home", state_dir=root / "state")

    def stop(
        self, message, *, again, key="session-one", delegate=False, in_process=False
    ) -> dict | None:
        payload = {
            "stop_hook_active": again,
            "last_assistant_message": message,
            ("agent_id" if delegate else "session_id"): key,
        }
        code, stdout, stderr = run_hook(
            payload,
            env=self.env,
            script=SUBAGENT_STOP if delegate else STOP,
            in_process=in_process,
        )
        assert code == 0, f"{stdout}{stderr}"
        return hook_output(stdout)

    def assert_blocks_on(self, result, line) -> None:
        assert result is not None, "a finding the model was never sent went unreported"
        assert result.get("decision") == "block", "the finding never reached the model"
        assert f"- {line}" in result["reason"]


class EveryOutputIsABlockOrALineForThePersonAlone(HookCase):
    def test_every_stop_and_subagent_stop_output_is_a_block_with_a_distinct_person_line_or_a_person_line_alone(
        self,
    ) -> None:
        from says_who.passes import BLOCK_CAP

        messages = (FIRST, f"{PROSE}\n{FIRST}", MENTION)
        for delegate in (False, True):
            for message in messages:
                key = f"{delegate}-{message}"
                for index in range(BLOCK_CAP + 1):
                    with self.subTest(delegate=delegate, message=message, pass_number=index + 1):
                        result = self.stop(
                            message, again=index > 0, key=key, delegate=delegate, in_process=True
                        )
                        if result is not None:
                            assert_a_block_or_the_person_line_alone(result)


class ALaterPassAfterABlock(HookCase):
    def test_a_line_still_marked_after_a_block_is_sent_back_again_wherever_it_sits(self) -> None:
        for name, redone in (("opening", FIRST), ("buried", f"{PROSE}\n{FIRST}")):
            with self.subTest(redone=name):
                self.assert_blocks_on(self.stop(FIRST, again=False, key=name), FIRST)
                self.assert_blocks_on(self.stop(redone, again=True, key=name), FIRST)

    def test_a_mark_first_written_after_the_block_is_sent_back(self) -> None:
        self.assert_blocks_on(self.stop(FIRST, again=False), FIRST)
        self.assert_blocks_on(self.stop(f"{FIRST}\n{SECOND}", again=True), SECOND)

    def test_a_resolved_rewrite_draws_nothing(self) -> None:
        self.assert_blocks_on(self.stop(FIRST, again=False), FIRST)
        assert self.stop("Every claim carries its source.", again=True) is None

    def test_fresh_marks_stop_blocking_before_the_harness_gives_up_on_the_turn(self) -> None:
        written = []
        for index in range(HARNESS_CONTINUATION_LIMIT):
            written.append(f"Claim {index} holds [?].")
            result = required(self.stop("\n".join(written), again=index > 0))
            if "decision" not in result:
                assert "hookSpecificOutput" not in result, "the model is sent text past the limit"
                from says_who.messages import at_limit_line
                from says_who.passes import BLOCK_CAP

                assert result["systemMessage"] == at_limit_line(len(written), BLOCK_CAP), (
                    "the person is not told how many marked lines the reply was left holding"
                )
                return
        self.fail("every pass blocked, so the turn runs until the harness ends it")


if __name__ == "__main__":
    unittest.main()
