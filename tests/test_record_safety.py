"""Regression tests for what the hooks do when their record cannot be kept, and when a subagent starts again.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_record_safety.py -v

Each test drives the hook scripts in child processes, as the harness does. A
record that cannot be written is imitated with a file-size limit of 0 in the
child, which fails every write the way a full disk does and, unlike `chmod`,
binds a process running as root.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fixtures import (
    UNSOURCED_CLAIM,
    USER_REQUEST,
    assistant_text,
    post_tool_batch,
    stop,
    subagent_handback,
    subagent_start,
    user_text,
    write_transcript,
)
from support import (
    POST_TOOL_BATCH,
    STOP,
    SUBAGENT_HANDBACK,
    SUBAGENT_START,
    hook_output,
    isolated_environment,
    required,
    run_hook,
)

from says_who.messages import at_limit_line, unsourced_line
from says_who.passes import BLOCK_CAP


class RecordCase(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.env = isolated_environment(self.root / "home", plugin_data=self.root / "data")

    def run_pass(self, script, payload, *, env=None, cannot_write_files=False) -> dict | None:
        code, stdout, stderr = run_hook(
            payload,
            env=self.env if env is None else env,
            script=script,
            cannot_write_files=cannot_write_files,
        )
        assert code == 0, f"exit {code}: {stderr}"
        return hook_output(stdout)

    def denied(self, result) -> bool:
        return result is not None and "hookSpecificOutput" in result

    def assert_person_line_alone(self, result, line) -> None:
        assert result == {"systemMessage": line}, (
            f"expected the person line {line!r} alone: {result}"
        )


class ARecordThatCannotBeWrittenSendsAReplyBackOnce(RecordCase):
    def test_four_passes_of_one_turn_draw_one_block(self) -> None:
        results = [
            self.run_pass(
                STOP, stop(UNSOURCED_CLAIM, stop_hook_active=index > 0), cannot_write_files=True
            )
            for index in range(4)
        ]

        blocked = [result is not None and result.get("decision") == "block" for result in results]
        assert blocked == [True, False, False, False], f"the passes blocked as {blocked}: {results}"
        for result in results[1:]:
            self.assert_person_line_alone(result, unsourced_line(1))


class WithNoPluginDataFolderNothingIsWritten(RecordCase):
    def test_the_first_stop_blocks_a_continued_one_shows_the_person_a_line_and_a_handback_is_allowed(
        self,
    ) -> None:
        home, temporary = self.root / "home", self.root / "temporary"
        home.mkdir()
        temporary.mkdir()
        env = {**isolated_environment(home), "TMPDIR": str(temporary)}
        transcript = write_transcript(
            self.root / "session.jsonl", user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM)
        )
        before = sorted(self.root.rglob("*"))

        first = required(
            self.run_pass(STOP, stop(UNSOURCED_CLAIM, transcript_path=transcript), env=env)
        )
        continued = self.run_pass(
            STOP,
            stop(UNSOURCED_CLAIM, stop_hook_active=True, transcript_path=transcript),
            env=env,
        )
        handback = self.run_pass(SUBAGENT_HANDBACK, subagent_handback(UNSOURCED_CLAIM), env=env)

        assert sorted(self.root.rglob("*")) == before, "a hook wrote a file"
        assert first["decision"] == "block", "the first stop was not sent back"
        self.assert_person_line_alone(continued, unsourced_line(1))
        assert not self.denied(handback), "a handback was denied with no record to count it"
        self.assert_person_line_alone(handback, unsourced_line(1))


class ASubagentStartBeginsItsTurnOverAndASessionStartDoesNot(RecordCase):
    def denials(self, count: int) -> list[bool]:
        return [
            self.denied(self.run_pass(SUBAGENT_HANDBACK, subagent_handback(UNSOURCED_CLAIM)))
            for _ in range(count)
        ]

    def test_a_subagent_start_lets_the_same_agent_be_denied_twice_again(self) -> None:
        assert self.denials(3) == [True, True, False], "the turn did not reach its limit"

        started = self.run_pass(SUBAGENT_START, subagent_start())

        assert started is not None, "the rule text was not delivered"
        assert self.denials(3) == [True, True, False], "the count did not start over"

    def test_a_subagent_start_without_an_agent_id_leaves_the_sessions_count_alone(self) -> None:
        for index in range(BLOCK_CAP):
            result = required(
                self.run_pass(STOP, stop(UNSOURCED_CLAIM, stop_hook_active=index > 0))
            )
            assert result["decision"] == "block"

        self.run_pass(SUBAGENT_START, subagent_start(agent_id=None))

        later = self.run_pass(STOP, stop(UNSOURCED_CLAIM, stop_hook_active=True))
        self.assert_person_line_alone(later, at_limit_line(1, BLOCK_CAP))


class ABatchThatCannotStoreItsRecordStaysSilent(RecordCase):
    def test_a_write_batch_with_a_marked_line_prints_nothing_and_exits_clean(self) -> None:
        transcript = write_transcript(
            self.root / "session.jsonl", user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM)
        )

        result = self.run_pass(
            POST_TOOL_BATCH,
            post_tool_batch(transcript_path=transcript),
            cannot_write_files=True,
        )

        assert result is None, f"the batch printed {result}, though it could not note the line"


if __name__ == "__main__":
    unittest.main()
