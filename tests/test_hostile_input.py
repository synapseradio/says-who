"""Regression tests for input the hooks cannot read: they finish in time, and a marked claim still goes back.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_hostile_input.py -v

A reply or a transcript is text the model and the tools wrote, and a hook that
stalls or crashes on it lets the reply through unchecked. Each test drives the
Stop hook's script in a child process, as the harness does.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from fixtures import (
    DONE_REPLY,
    UNSOURCED_CLAIM,
    USER_REQUEST,
    assistant_text,
    claim_under,
    stop,
    user_text,
    write_transcript,
)
from support import HOOK_TIMEOUT, STOP, hook_output, isolated_environment, required, run_hook

LONE_SURROGATE = "\ud800"


class HostileCase(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.env = isolated_environment(self.root / "home", plugin_data=self.root / "data")

    def run_stop(self, payload) -> tuple[int, str, dict | None]:
        """The Stop hook's exit code, its stderr and its output, failing the test where it outlasts HOOK_TIMEOUT."""
        try:
            code, stdout, stderr = run_hook(payload, env=self.env, script=STOP)
        except subprocess.TimeoutExpired:
            self.fail(f"the hook took longer than {HOOK_TIMEOUT} seconds")
        return code, stderr, hook_output(stdout)


class AReplyOfUnclosedQuotesIsStillChecked(HostileCase):
    def test_a_marked_line_after_200000_unclosed_quotes_and_a_blank_line_is_blocked_in_time(
        self,
    ) -> None:
        reply = "\u2018" * 200_000 + "\n\n" + UNSOURCED_CLAIM

        code, stderr, result = self.run_stop(stop(reply))

        assert code == 0, stderr
        output = required(result)
        assert output["decision"] == "block"
        assert UNSOURCED_CLAIM in output["reason"]


class AnUnreadableTranscriptLineDoesNotStopTheCheck(HostileCase):
    def test_each_kind_of_unreadable_line_still_leads_to_a_block(self) -> None:
        claim_with_surrogate = claim_under("[?]").replace("widget", f"widget{LONE_SURROGATE}")
        rows = (
            (
                "a line that is a number",
                [user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM), "5"],
                UNSOURCED_CLAIM,
            ),
            (
                "a line of 100,000 opening brackets",
                [user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM), "[" * 100_000],
                UNSOURCED_CLAIM,
            ),
            (
                "a lone surrogate in the marked line",
                [user_text(USER_REQUEST), assistant_text(claim_with_surrogate)],
                claim_with_surrogate,
            ),
        )
        for index, (label, lines, claim) in enumerate(rows):
            with self.subTest(label):
                transcript = write_transcript(self.root / f"session-{index}.jsonl", *lines)

                code, stderr, result = self.run_stop(stop(DONE_REPLY, transcript_path=transcript))

                assert code == 0, stderr
                output = required(result)
                assert output["decision"] == "block", "the marked claim went unchecked"
                assert claim in output["reason"]

    def test_a_payload_that_is_not_an_object_exits_silently(self) -> None:
        code, stderr, result = self.run_stop([])

        assert code == 0, stderr
        assert result is None, f"the hook printed {result}"


if __name__ == "__main__":
    unittest.main()
