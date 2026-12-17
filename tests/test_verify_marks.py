from __future__ import annotations

import unittest

from fixtures import (
    CHECKED_REPLY,
    COUNT_CLAIM,
    DELEGATE_CLAIM,
    DONE_REPLY,
    EARLIER_REQUEST,
    FINAL_CLAIM,
    LATER_CLAIM,
    ORCHESTRATOR_CLAIM,
    SECONDHAND_CLAIM,
    SECONDHAND_MARK,
    SHELF_REPLY,
    SHELF_REQUEST,
    SOURCED_REPLY,
    STALE_CLAIM,
    UNSOURCED_CLAIM,
    UNSOURCED_MARK,
    USER_REQUEST,
    assistant_text,
    post_tool_batch,
    stop,
    subagent_handback,
    subagent_stop,
    tool_call,
    tool_result,
    tool_use,
    user_text,
    write_transcript,
)
from support import HookCase, required

from says_who.marks import MARK_NAMES
from says_who.messages import mid_turn_line, sent_back_line

UNSOURCED_NAME = MARK_NAMES[UNSOURCED_MARK]


class MarkCase(HookCase):
    def stop(self, message, *, delegate=False, **extra) -> dict | None:
        if delegate:
            return self.fire(subagent_stop(message, **extra))
        return self.fire(stop(message, **extra))

    def assert_person_sees(self, result, expected, *marked_lines) -> None:
        line = result.get("systemMessage")
        assert line == expected, f"the person line is {line!r}"
        assert "\n" not in line, "the person line spans several lines"
        for marked in marked_lines:
            assert marked not in line, "the person line repeats a marked line"


class AReplyEndingOnAMarkIsSentBack(MarkCase):
    def test_a_line_under_each_mark_is_sent_back_and_the_person_sees_one_short_line(self) -> None:
        two = (UNSOURCED_CLAIM, SECONDHAND_CLAIM)

        result = required(self.stop("\n".join(two)))

        assert result["decision"] == "block"
        for claim in two:
            assert claim in result["reason"], f"{claim} was not sent back"
        self.assert_person_sees(result, sent_back_line(2), *two)

    def test_only_the_turn_since_the_last_user_message_is_read(self) -> None:
        transcript = self.transcript(
            user_text(EARLIER_REQUEST),
            assistant_text(STALE_CLAIM),
            user_text(USER_REQUEST),
            assistant_text(UNSOURCED_CLAIM),
            tool_use(),
            tool_result(),
        )
        result = required(self.stop(DONE_REPLY, transcript_path=transcript))
        assert result["decision"] == "block"
        assert UNSOURCED_CLAIM in result["reason"]
        assert STALE_CLAIM not in result["reason"]


class AMarkThatIsCodeOrTalkAboutAMarkDoesNotBlock(MarkCase):
    def test_which_marks_count(self) -> None:
        documented = (
            f"{UNSOURCED_NAME.capitalize()}, `{UNSOURCED_MARK}`, says no source is on file"
        )
        rows = (
            ("inline code", f"Write it as `{UNSOURCED_MARK}` after the clause.", False),
            (
                "a double-backtick span holding a backticked mark",
                f"That total came back from the scheduled job at 7 files `` `{SECONDHAND_MARK}` ``.",
                False,
            ),
            (
                "a closed fenced block",
                f"Here it is:\n```\n{UNSOURCED_CLAIM}\n```\nThat is all.",
                False,
            ),
            ("a block quote", f"> {UNSOURCED_CLAIM}", False),
            (
                "a mark inside a quotation",
                f'The session wrote "the cache is stale {UNSOURCED_MARK}" and stopped.',
                False,
            ),
            (
                "a mark inside a quotation that wraps onto the next line",
                f'The session wrote "the cache is\nstale {UNSOURCED_MARK}" and stopped.',
                False,
            ),
            (
                "the name straight before the bare mark",
                f"That sentence needed {UNSOURCED_NAME} {UNSOURCED_MARK} at the end of its clause.",
                False,
            ),
            (
                "the name beside the quoted mark",
                f'{UNSOURCED_NAME.capitalize()}, "{UNSOURCED_MARK}", was missing from that sentence.',
                False,
            ),
            (
                "a bare mark alone between quotation marks on a line without its name",
                f'The reply ended with "{UNSOURCED_MARK}" and nothing else.',
                True,
            ),
            (
                "a bare mark on a line that also documents the same mark in code",
                f"{documented}, and nobody else calls it {UNSOURCED_MARK}.",
                True,
            ),
        )
        for number, (label, reply, blocks) in enumerate(rows):
            with self.subTest(label):
                result = self.stop(reply, session_id=f"row-{number}")
                if blocks:
                    assert required(result)["decision"] == "block"
                else:
                    assert result is None, "a mark that is no claim drew output"


class ADelegateReportIsSentBackLikeAReply(MarkCase):
    def test_a_mark_in_the_report_blocks_it_and_lists_its_line(self) -> None:
        result = required(self.stop(COUNT_CLAIM, delegate=True))
        assert result["decision"] == "block"
        assert COUNT_CLAIM in result["reason"]
        self.assert_person_sees(result, sent_back_line(1), COUNT_CLAIM)

    def test_a_mark_in_a_sibling_agents_work_is_not_held_against_the_delegate(self) -> None:
        session = self.transcript(
            user_text(EARLIER_REQUEST),
            assistant_text(ORCHESTRATOR_CLAIM),
        )
        own = self.transcript(
            user_text(SHELF_REQUEST),
            assistant_text(SHELF_REPLY),
            name="agent-this-one.jsonl",
        )
        result = self.stop(
            SHELF_REPLY,
            delegate=True,
            transcript_path=session,
            agent_transcript_path=own,
        )
        assert result is None, "a delegate was handed a mark the orchestrator wrote"


class AHandbackReportIsCheckedBeforeItIsDelivered(MarkCase):
    def test_a_report_carrying_an_unsourced_mark_is_denied_with_that_line(self) -> None:
        result = required(self.fire(subagent_handback(f"Findings:\n{UNSOURCED_CLAIM}")))
        specific = result["hookSpecificOutput"]
        assert specific["permissionDecision"] == "deny"
        assert UNSOURCED_CLAIM in specific["permissionDecisionReason"]
        self.assert_person_sees(result, sent_back_line(1), UNSOURCED_CLAIM)


class ABatchShowsEachMarkedLineOnceAndNeverBlocks(MarkCase):
    def batch(self, transcript, session_id="session-one", **extra) -> dict | None:
        payload = post_tool_batch(session_id=session_id, transcript_path=transcript, **extra)
        result = self.fire(payload)
        assert "decision" not in (result or {}), "a batch pass never blocks the loop"
        return result

    def context_of(self, result) -> str:
        specific = required(result)["hookSpecificOutput"]
        assert specific["hookEventName"] == "PostToolBatch"
        return specific["additionalContext"]

    def test_a_line_is_shown_once_and_a_later_one_is_shown_when_written(self) -> None:
        turn = [user_text(USER_REQUEST), assistant_text(SOURCED_REPLY), tool_use()]
        assert self.batch(self.transcript(*turn)) is None, "an unmarked turn draws no context"

        turn += [tool_result(), assistant_text(UNSOURCED_CLAIM), tool_use("t2")]
        opening = required(self.batch(self.transcript(*turn)))
        assert UNSOURCED_CLAIM in self.context_of(opening)
        self.assert_person_sees(opening, mid_turn_line(1), UNSOURCED_CLAIM)
        assert self.batch(self.transcript(*turn)) is None, "a shown line must not repeat"

        turn += [tool_result("t2"), assistant_text(LATER_CLAIM)]
        context = self.context_of(self.batch(self.transcript(*turn)))
        assert LATER_CLAIM in context
        assert UNSOURCED_CLAIM not in context, "the shown line stays shown"

    def test_a_delegate_is_shown_its_own_marks_and_the_main_thread_keeps_its_own(self) -> None:
        session = self.transcript(user_text(USER_REQUEST), assistant_text(ORCHESTRATOR_CLAIM))
        subagents = self.root / "session" / "subagents"
        subagents.mkdir(parents=True)
        write_transcript(
            subagents / "agent-two.jsonl",
            user_text(SHELF_REQUEST),
            assistant_text(DELEGATE_CLAIM),
        )

        context = self.context_of(self.batch(session, agent_id="two"))
        assert DELEGATE_CLAIM in context
        assert ORCHESTRATOR_CLAIM not in context, (
            "a delegate must not be handed the orchestrator's mark"
        )

        main = self.context_of(self.batch(session))
        assert ORCHESTRATOR_CLAIM in main, (
            "a delegate's batch must not use up the main thread's lines"
        )
        assert DELEGATE_CLAIM not in main

    def test_a_line_a_stop_already_sent_back_is_not_listed_again(self) -> None:
        transcript = self.transcript(user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM))
        required(self.stop(UNSOURCED_CLAIM, transcript_path=transcript))

        assert self.batch(transcript) is None, "a block already listed the line"

    def test_the_notice_waits_for_a_batch_holding_a_write_call(self) -> None:
        rows = (
            ("Read with Bash", ("Read", "Bash"), False),
            ("Edit", ("Edit",), True),
            ("Write", ("Write",), True),
            ("NotebookEdit", ("NotebookEdit",), True),
            ("Agent", ("Agent",), True),
            ("SendMessage", ("SendMessage",), True),
        )
        for label, names, notices in rows:
            with self.subTest(label):
                session_id = f"session-{label}"
                transcript = self.transcript(
                    user_text(USER_REQUEST),
                    assistant_text(UNSOURCED_CLAIM),
                    name=f"{session_id}.jsonl",
                )
                result = self.batch(
                    transcript,
                    session_id,
                    tool_calls=[tool_call(name) for name in names],
                )
                if notices:
                    assert UNSOURCED_CLAIM in self.context_of(result)
                else:
                    assert result is None, "a batch of reads and commands draws no notice"


class AStopChecksOnlyTheMarksNotYetHandedBack(MarkCase):
    OPENING = (user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM), tool_use())

    def hand_back_the_opening(self) -> None:
        batched = self.fire(post_tool_batch(transcript_path=self.transcript(*self.OPENING)))
        assert UNSOURCED_CLAIM in required(batched)["hookSpecificOutput"]["additionalContext"]

    def stop_on(self, transcript, reply) -> dict | None:
        return self.stop(reply, transcript_path=transcript)

    def test_a_line_a_batch_handed_back_and_a_later_message_dealt_with_does_not_block(self) -> None:
        self.hand_back_the_opening()
        dealt = self.transcript(*self.OPENING, tool_result(), assistant_text(CHECKED_REPLY))
        assert self.stop_on(dealt, DONE_REPLY) is None, "the model already holds this line"

    def test_the_final_reply_and_a_line_no_batch_handed_back_still_block(self) -> None:
        self.hand_back_the_opening()
        grown = self.transcript(*self.OPENING, tool_result(), assistant_text(LATER_CLAIM))
        result = required(self.stop_on(grown, f"{UNSOURCED_CLAIM}\n{FINAL_CLAIM}"))
        assert result["decision"] == "block"
        for line in (UNSOURCED_CLAIM, LATER_CLAIM, FINAL_CLAIM):
            assert line in result["reason"], f"{line} went unreported"


if __name__ == "__main__":
    unittest.main()
