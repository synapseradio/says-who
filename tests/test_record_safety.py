from __future__ import annotations

import unittest

from fixtures import (
    UNSOURCED_CLAIM,
    USER_REQUEST,
    assistant_text,
    post_tool_batch,
    stop,
    subagent_handback,
    subagent_start,
    user_text,
)
from support import HookCase, required

from says_who.messages import unsourced_line


def denied(result) -> bool:
    return result is not None and "hookSpecificOutput" in result


class WhereRecordsCannotBeWrittenTheHooksFallBackToTheirLeastDisruptiveAnswer(HookCase):
    def assert_person_line_alone(self, result, line) -> None:
        assert result == {"systemMessage": line}, (
            f"expected the person line {line!r} alone: {result}"
        )

    def test_a_stop_blocks_once_and_a_handback_is_let_through(self) -> None:
        transcript = self.transcript(user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM))

        first = required(
            self.fire(
                stop(UNSOURCED_CLAIM, transcript_path=transcript), cannot_write_files=True
            )
        )
        continued = self.fire(
            stop(UNSOURCED_CLAIM, stop_hook_active=True, transcript_path=transcript),
            cannot_write_files=True,
        )
        handback = self.fire(subagent_handback(UNSOURCED_CLAIM), cannot_write_files=True)

        assert first["decision"] == "block", "the first stop was not sent back"
        self.assert_person_line_alone(continued, unsourced_line(1))
        assert not denied(handback), "a handback was denied with no record to count it"
        self.assert_person_line_alone(handback, unsourced_line(1))

    def test_a_write_batch_with_a_marked_line_prints_nothing(self) -> None:
        transcript = self.transcript(user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM))

        result = self.fire(post_tool_batch(transcript_path=transcript), cannot_write_files=True)

        assert result is None, f"the batch printed {result}, though it could not note the line"


class ASubagentStartBeginsItsTurnOver(HookCase):
    def denials(self, count: int) -> list[bool]:
        return [denied(self.fire(subagent_handback(UNSOURCED_CLAIM))) for _ in range(count)]

    def test_a_subagent_start_lets_the_same_agent_be_denied_twice_again(self) -> None:
        assert self.denials(3) == [True, True, False], "the turn did not reach its limit"

        started = self.fire(subagent_start())

        assert started is not None, "the rule text was not delivered"
        assert self.denials(3) == [True, True, False], "the count did not start over"


if __name__ == "__main__":
    unittest.main()
