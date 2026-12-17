"""Tests for the mark checks on a reply, a delegate report, a handback and an open turn.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_verify_marks.py -v

Each test drives a hook script through stdin the way the harness does, with
every fixture built in a temporary directory under an isolated environment.
README.md, "How it works", says a hook sends back a reply or a helper's report
that carries a mark, and that mid-turn a hook lists the marked lines without
blocking. The tests hold both, and that the mid-turn list shows each marked
line once per session.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fixtures import (
    CHECKED_REPLY,
    COUNT_CLAIM,
    DELEGATE_CLAIM,
    DONE_REPLY,
    EARLIER_REQUEST,
    FINAL_CLAIM,
    INTRO_LINE,
    LATER_CLAIM,
    MARKS,
    ORCHESTRATOR_CLAIM,
    SECONDHAND_CLAIM,
    SHELF_REPLY,
    SHELF_REQUEST,
    SOURCED_REPLY,
    STALE_CLAIM,
    UNSOURCED_CLAIM,
    USER_REQUEST,
    assistant_text,
    claim_under,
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
from support import (
    POST_TOOL_BATCH,
    STOP,
    SUBAGENT_HANDBACK,
    SUBAGENT_STOP,
    hook_output,
    isolated_environment,
    required,
    run_hook,
)

from says_who.ledger import fingerprint, state_path, write_turn
from says_who.messages import at_limit_line, mid_turn_line, sent_back_line
from says_who.passes import BLOCK_CAP


class HookCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.env = isolated_environment(self.root / "home", plugin_data=self.root / "data")

    def transcript(self, *lines, name="session.jsonl") -> str:
        return write_transcript(self.root / name, *lines)

    def run_pass(self, payload, script, *, env=None) -> dict | None:
        code, out, err = run_hook(payload, env=self.env if env is None else env, script=script)
        assert code == 0, err
        return hook_output(out)

    def stop(self, message, *, delegate=False, **extra) -> dict | None:
        if delegate:
            return self.run_pass(subagent_stop(message, **extra), SUBAGENT_STOP)
        return self.run_pass(stop(message, **extra), STOP)

    def assert_person_sees(self, result, expected, *marked_lines) -> None:
        """The person line equals `expected`, is one line, and quotes none of the marked lines."""
        line = result.get("systemMessage")
        assert line == expected, f"the person line is {line!r}"
        assert "\n" not in line, "the person line spans several lines"
        for marked in marked_lines:
            assert marked not in line, "the person line repeats a marked line"


class AReplyEndingOnAMarkIsSentBack(HookCase):
    def test_each_mark_blocks_the_stop_and_lists_its_line(self) -> None:
        for token in MARKS:
            with self.subTest(mark=token):
                line = claim_under(token)
                result = required(self.stop(line))
                assert result["decision"] == "block"
                assert line in result["reason"]

    def test_the_person_sees_one_short_line_that_counts_the_lines_sent_back(self) -> None:
        two = (UNSOURCED_CLAIM, SECONDHAND_CLAIM)
        single = required(self.stop(UNSOURCED_CLAIM, session_id="one"))
        assert f"- {UNSOURCED_CLAIM}" in single["reason"], "the model was not sent the marked line"
        self.assert_person_sees(single, sent_back_line(1), UNSOURCED_CLAIM)

        double = required(self.stop("\n".join(two), session_id="two"))
        self.assert_person_sees(double, sent_back_line(2), *two)
        assert sent_back_line(2) != sent_back_line(1), "the line does not tell one from two"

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


class AMarkThatIsCodeOrTalkAboutAMarkDoesNotBlock(HookCase):
    """A mark in code formatting, or beside its own name, is no claim.

    README.md, "Good to know", says the hooks skip a mark in backticks or after
    its name. DESIGN.md, "What the scan counts as a claim", adds quoted text and
    a block quote. Each row also holds fenced code, which neither page names,
    and a bare mark on the same line, which stays a claim.
    """

    def test_which_marks_count(self) -> None:
        in_words = "The unsourced mark, `[?]`, says no source is on file"
        # (label, reply, blocks)
        rows = (
            (
                "a fenced block",
                "Here it is:\n```\nmark it `[?]` when no source exists\n```\nThat is all.",
                False,
            ),
            (
                "a longer code span",
                "The rule reads `end the clause with a mark [?] before the punctuation`.",
                False,
            ),
            (
                "a glyph in a code span beside its own name",
                "The secondhand mark, `[.?]`, is what a delegate's claim carries.",
                False,
            ),
            (
                "a glyph straight after its own name",
                "That sentence needed the unsourced mark [?] at the end of its first clause.",
                False,
            ),
            (
                "a quoted glyph beside its own name",
                'The unsourced mark, "[?]", was missing from that sentence.',
                False,
            ),
            (
                "a table pairing each mark with its name",
                "| Mark | Name |\n| --- | --- |\n| `[?]` | the unsourced mark |\n"
                "| `[.?]` | the secondhand mark |\n",
                False,
            ),
            (
                "a quoted run holding a mark",
                'The session wrote "the cache is stale [?]" and stopped.',
                False,
            ),
            (
                "a glyph in a double-backtick span on a line that names no mark",
                "That total came back from the scheduled job at 7 files `` `[.?]` ``.",
                False,
            ),
            (
                "a glyph in a code span beside a different mark's name",
                "Unlike the unsourced mark, this count came back from a delegate `[.?]`.",
                False,
            ),
            (
                "a bare mark on a line documenting the same mark",
                f"{in_words}, and nobody else calls it [?].",
                True,
            ),
            (
                "a bare mark beside a quoted one",
                "The `[?]` rule applies here: nobody else calls it [?].",
                True,
            ),
        )
        for label, reply, blocks in rows:
            with self.subTest(label):
                result = self.stop(reply)
                if blocks:
                    assert required(result)["decision"] == "block"
                else:
                    assert result is None, "a mark that is no claim drew output"


class ADelegateReportIsSentBackLikeAReply(HookCase):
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


class AHandbackReportIsCheckedBeforeItIsDelivered(HookCase):
    def handback(self, message, *, key="agent-one") -> dict | None:
        return self.run_pass(subagent_handback(message, agent_id=key), SUBAGENT_HANDBACK)

    def test_a_report_carrying_an_unsourced_mark_is_denied_with_that_line(self) -> None:
        result = required(self.handback(f"Findings:\n{UNSOURCED_CLAIM}"))
        specific = result["hookSpecificOutput"]
        assert specific["permissionDecision"] == "deny"
        assert UNSOURCED_CLAIM in specific["permissionDecisionReason"]
        self.assert_person_sees(result, sent_back_line(1), UNSOURCED_CLAIM)

    def test_after_two_blocks_in_the_turn_the_report_is_allowed(self) -> None:
        buried = f"{INTRO_LINE}\n{UNSOURCED_CLAIM}"
        for attempt in range(2):
            denied = required(self.handback(buried))
            assert denied["hookSpecificOutput"]["permissionDecision"] == "deny", attempt
        result = required(self.handback(buried))
        assert "hookSpecificOutput" not in result, "a third denial strands the subagent"
        self.assert_person_sees(result, at_limit_line(1, BLOCK_CAP), UNSOURCED_CLAIM)


class ABatchShowsEachMarkedLineOnceAndNeverBlocks(HookCase):
    def batch(self, transcript, session_id="session-one", **extra) -> dict | None:
        payload = post_tool_batch(session_id=session_id, transcript_path=transcript, **extra)
        result = self.run_pass(payload, POST_TOOL_BATCH)
        assert "decision" not in (result or {}), "a batch pass never blocks the loop"
        return result

    def context_of(self, result) -> str:
        specific = required(result)["hookSpecificOutput"]
        assert specific["hookEventName"] == "PostToolBatch"
        return specific["additionalContext"]

    def test_a_line_is_shown_once_per_session_and_a_later_one_is_shown_when_written(self) -> None:
        unmarked = self.transcript(user_text(USER_REQUEST), assistant_text(SOURCED_REPLY))
        assert self.batch(unmarked) is None, "an unmarked turn draws no context"

        opening = (user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM), tool_use())
        assert UNSOURCED_CLAIM in self.context_of(self.batch(self.transcript(*opening)))
        assert self.batch(self.transcript(*opening)) is None, "a shown line must not repeat"

        grown = self.transcript(*opening, tool_result(), assistant_text(LATER_CLAIM))
        context = self.context_of(self.batch(grown))
        assert LATER_CLAIM in context
        assert UNSOURCED_CLAIM not in context, "the shown line stays shown"

        assert UNSOURCED_CLAIM in self.context_of(
            self.batch(self.transcript(*opening), "session-two")
        ), "a new session starts with nothing shown"

    def test_the_person_sees_one_short_line_for_a_notice(self) -> None:
        opening = (user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM), tool_use())
        result = required(self.batch(self.transcript(*opening)))
        assert UNSOURCED_CLAIM in self.context_of(result)
        self.assert_person_sees(result, mid_turn_line(1), UNSOURCED_CLAIM)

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

    def test_a_line_the_turn_record_holds_is_not_sent_again(self) -> None:
        transcript = self.transcript(user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM))
        directory = self.root / "data" / "verify-marks"
        directory.mkdir(parents=True)
        assert write_turn(
            state_path(directory, "session-three-stop-sent"), [fingerprint(UNSOURCED_CLAIM)], 1
        )

        assert self.batch(transcript, "session-three") is None, "a block already listed the line"
        assert UNSOURCED_CLAIM in self.context_of(self.batch(transcript, "session-four")), (
            "another session's turn record holds nothing"
        )

    def test_the_notice_waits_for_a_batch_holding_a_write_call(self) -> None:
        transcript = self.transcript(user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM))

        def calls(*names) -> list:
            return [tool_call(name) for name in names]

        reads = self.batch(transcript, "session-reads", tool_calls=calls("Read", "Bash"))
        assert reads is None, "a batch of reads and commands draws no notice"
        writes = self.batch(transcript, "session-writes", tool_calls=calls("Read", "Edit"))
        assert UNSOURCED_CLAIM in self.context_of(writes)
        sends = self.batch(transcript, "session-sends", tool_calls=calls("SendMessage"))
        assert UNSOURCED_CLAIM in self.context_of(sends)
        bare = self.batch(transcript, "session-bare", tool_calls=None)
        assert UNSOURCED_CLAIM in self.context_of(bare), (
            "a payload without the field runs the pass as before"
        )


class AStopChecksOnlyTheMarksNotYetHandedBack(HookCase):
    OPENING = (user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM), tool_use())

    def hand_back_the_opening(self) -> None:
        batched = self.run_pass(
            post_tool_batch(transcript_path=self.transcript(*self.OPENING)), POST_TOOL_BATCH
        )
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
            assert f"- {line}" in result["reason"], f"{line} went unreported"


if __name__ == "__main__":
    unittest.main()
