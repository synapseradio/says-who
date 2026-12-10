"""Tests for the verify-marks hook on a mark in a reply, a delegate report, and an open turn.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_verify_marks.py -v

Each test drives the entrypoint through stdin the way the harness does, with
every fixture built in a temporary directory under an isolated environment.
The stories come from README.md: the Stop hook sends back a reply ending on a
mark, the SubagentStop hook does the same for a delegate's report, and the
PostToolBatch hook shows each marked line once per session and never blocks.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from support import (
    POST_TOOL_BATCH,
    STOP,
    SUBAGENT_HANDBACK,
    SUBAGENT_STOP,
    assistant_text,
    entry,
    hook_output,
    isolated_environment,
    required,
    run_hook,
    user_text,
)

from says_who.ledger import fingerprint, state_path, write_turn

TOKENS = ("[?]", "[.?]")


def tool_result() -> str:
    return entry("user", [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}])


def assistant_tool_use() -> str:
    return entry("assistant", [{"type": "tool_use", "id": "t1", "name": "Read", "input": {}}])


class HookCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.env = isolated_environment(self.root / "home", state_dir=self.root / "state")

    def transcript(self, *lines, name="session.jsonl") -> str:
        path = self.root / name
        path.write_text("\n".join(lines) + "\n")
        return str(path)

    def run_pass(self, payload, script, *, env=None) -> dict | None:
        code, out, err = run_hook(payload, env=self.env if env is None else env, script=script)
        assert code == 0, err
        return hook_output(out)

    def enforcement_runs(self, line: str, tag: str) -> dict[str, tuple[Path, dict]]:
        """A payload per enforcement hook, each presenting `line` as the model's text.

        `tag` keeps each run's agent and session distinct, so that no run meets
        a per-turn block limit or a line already shown in an earlier one.
        """
        transcript = self.transcript(user_text("do the thing"), assistant_text(line), name=tag)
        reply = {"stop_hook_active": False, "last_assistant_message": line}
        return {
            "Stop": (STOP, reply),
            "SubagentStop": (SUBAGENT_STOP, reply),
            "handback": (
                SUBAGENT_HANDBACK,
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "SubagentHandback",
                    "tool_input": {"message": line},
                    "agent_id": f"agent-{tag}",
                },
            ),
            "batch": (
                POST_TOOL_BATCH,
                {
                    "hook_event_name": "PostToolBatch",
                    "session_id": f"session-{tag}",
                    "transcript_path": transcript,
                    "tool_calls": [{"tool_name": "Edit", "tool_input": {}, "tool_use_id": "e1"}],
                },
            ),
        }

    def stop(self, message, *, delegate=False, **extra) -> dict | None:
        payload = {"stop_hook_active": False, "last_assistant_message": message, **extra}
        return self.run_pass(payload, SUBAGENT_STOP if delegate else STOP)

    def assert_person_sees(self, result, expected, *marked_lines) -> None:
        """The person line equals `expected`, is one line, and quotes none of the marked lines."""
        line = result.get("systemMessage")
        assert line == expected, f"the person line is {line!r}"
        assert "\n" not in line, "the person line spans several lines"
        for marked in marked_lines:
            assert marked not in line, "the person line repeats a marked line"


class AReplyEndingOnAMarkIsSentBack(HookCase):
    def test_each_mark_blocks_the_stop_and_lists_its_line(self) -> None:
        for token in TOKENS:
            with self.subTest(mark=token):
                line = f"The endpoint has no other callers {token}."
                result = required(self.stop(line))
                assert result["decision"] == "block"
                assert line in result["reason"]

    def test_the_person_sees_one_short_line_that_counts_the_lines_sent_back(self) -> None:
        from says_who.messages import sent_back_line

        one = "The endpoint has no other callers [?]."
        two = ("The endpoint has no other callers [?].", "The vendor dropped the flag [.?].")
        single = required(self.stop(one, session_id="one"))
        assert f"- {one}" in single["reason"], "the model was not sent the marked line"
        self.assert_person_sees(single, sent_back_line(1), one)

        double = required(self.stop("\n".join(two), session_id="two"))
        self.assert_person_sees(double, sent_back_line(2), *two)
        assert sent_back_line(2) != sent_back_line(1), "the line does not tell one from two"

    def test_only_the_turn_since_the_last_user_message_is_read(self) -> None:
        transcript = self.transcript(
            user_text("earlier question"),
            assistant_text("Old reply, still unverified [?]."),
            user_text("do the thing"),
            assistant_text("The endpoint has no other callers [?]."),
            assistant_tool_use(),
            tool_result(),
        )
        result = required(self.stop("Done.", transcript_path=transcript))
        assert result["decision"] == "block"
        assert "The endpoint has no other callers [?]." in result["reason"]
        assert "Old reply" not in result["reason"]


class AMarkThatIsCodeOrTalkAboutAMarkDoesNotBlock(HookCase):
    """README.md: fenced code, any code span, and a line naming the mark do not count."""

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
                "The rule reads `state the premise marked [?] in the same message`.",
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
                "That total came back from the nightly job at 58 log files `` `[.?]` ``.",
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


class AClauseEndingOnARetiredMarkDrawsNothing(HookCase):
    RETIRED_TOKENS = ("[^?]", "[!?]")

    def test_none_of_the_four_hooks_acts_on_it(self) -> None:
        for index, token in enumerate(self.RETIRED_TOKENS):
            line = f"The rollout can wait for the next release {token}."
            for hook, (script, payload) in self.enforcement_runs(line, f"retired-{index}").items():
                with self.subTest(hook=hook, token=token):
                    result = self.run_pass(payload, script)
                    assert result is None, f"the {hook} hook acted on {token}: {result}"


class ADelegateReportIsSentBackLikeAReply(HookCase):
    def test_a_mark_in_the_report_blocks_it_and_lists_its_line(self) -> None:
        settle = "The count is 12 [?]."
        result = required(self.stop(settle, delegate=True))
        assert result["decision"] == "block"
        assert settle in result["reason"]
        from says_who.messages import sent_back_line

        self.assert_person_sees(result, sent_back_line(1), settle)

    def test_a_mark_in_a_sibling_agents_work_is_not_held_against_the_delegate(self) -> None:
        session = self.transcript(
            user_text("earlier orchestrator turn"),
            assistant_text("A sibling agent's finding stands unverified [?]."),
        )
        own = self.transcript(
            user_text("do the route-table task"),
            assistant_text("The route-table loads cleanly, source verified."),
            name="agent-this-one.jsonl",
        )
        result = self.stop(
            "The route-table loads cleanly, source verified.",
            delegate=True,
            transcript_path=session,
            agent_transcript_path=own,
        )
        assert result is None, "a delegate was handed a mark the orchestrator wrote"


class AHandbackReportIsCheckedBeforeItIsDelivered(HookCase):
    MARKED = "The endpoint has no other callers [?]."

    def handback(self, message, *, key="agent-one") -> dict | None:
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "SubagentHandback",
            "tool_input": {"message": message},
            "agent_id": key,
        }
        return self.run_pass(payload, SUBAGENT_HANDBACK)

    def test_a_report_carrying_an_unsourced_mark_is_denied_with_that_line(self) -> None:
        result = required(self.handback(f"Findings:\n{self.MARKED}"))
        specific = result["hookSpecificOutput"]
        assert specific["permissionDecision"] == "deny"
        assert self.MARKED in specific["permissionDecisionReason"]
        from says_who.messages import sent_back_line

        self.assert_person_sees(result, sent_back_line(1), self.MARKED)

    def test_after_two_blocks_in_the_turn_the_report_is_allowed(self) -> None:
        buried = f"Here is what I found.\n{self.MARKED}"
        for attempt in range(2):
            denied = required(self.handback(buried))
            assert denied["hookSpecificOutput"]["permissionDecision"] == "deny", attempt
        result = required(self.handback(buried))
        assert "hookSpecificOutput" not in result, "a third denial strands the subagent"
        from says_who.messages import at_limit_line
        from says_who.passes import BLOCK_CAP

        self.assert_person_sees(result, at_limit_line(1, BLOCK_CAP), self.MARKED)


class ABatchShowsEachMarkedLineOnceAndNeverBlocks(HookCase):
    def batch(self, transcript, session_id="session-one", **extra) -> dict | None:
        payload = {
            "hook_event_name": "PostToolBatch",
            "session_id": session_id,
            "transcript_path": transcript,
            **extra,
        }
        result = self.run_pass(payload, POST_TOOL_BATCH)
        assert "decision" not in (result or {}), "a batch pass never blocks the loop"
        return result

    def context_of(self, result) -> str:
        specific = required(result)["hookSpecificOutput"]
        assert specific["hookEventName"] == "PostToolBatch"
        return specific["additionalContext"]

    def test_a_line_is_shown_once_per_session_and_a_later_one_is_shown_when_written(self) -> None:
        first = "The endpoint has no other callers [?]."
        later = "The migration ran on every shard [.?]."
        unmarked = self.transcript(user_text("do the thing"), assistant_text("All sourced."))
        assert self.batch(unmarked) is None, "an unmarked turn draws no context"

        opening = (user_text("do the thing"), assistant_text(first), assistant_tool_use())
        assert first in self.context_of(self.batch(self.transcript(*opening)))
        assert self.batch(self.transcript(*opening)) is None, "a shown line must not repeat"

        grown = self.transcript(*opening, tool_result(), assistant_text(later))
        context = self.context_of(self.batch(grown))
        assert later in context
        assert first not in context, "the shown line stays shown"

        assert first in self.context_of(self.batch(self.transcript(*opening), "session-two")), (
            "a new session starts with nothing shown"
        )

    def test_the_person_sees_one_short_line_for_a_notice(self) -> None:
        from says_who.messages import mid_turn_line

        line = "The endpoint has no other callers [?]."
        opening = (user_text("do the thing"), assistant_text(line), assistant_tool_use())
        result = required(self.batch(self.transcript(*opening)))
        assert line in result["hookSpecificOutput"]["additionalContext"]
        self.assert_person_sees(result, mid_turn_line(1), line)

    def test_a_delegate_is_shown_its_own_marks_and_the_main_thread_keeps_its_own(self) -> None:
        orchestrator = "The orchestrator's own claim stands unverified [?]."
        delegate = "The route-table lists every region [?]."
        session = self.transcript(user_text("do the thing"), assistant_text(orchestrator))
        subagents = self.root / "session" / "subagents"
        subagents.mkdir(parents=True)
        (subagents / "agent-two.jsonl").write_text(
            "\n".join([user_text("do the route-table task"), assistant_text(delegate)]) + "\n"
        )

        context = self.context_of(self.batch(session, agent_id="two"))
        assert delegate in context
        assert orchestrator not in context, "a delegate must not be handed the orchestrator's mark"

        main = self.context_of(self.batch(session))
        assert orchestrator in main, "a delegate's batch must not use up the main thread's lines"
        assert delegate not in main

    def test_a_line_the_turn_record_holds_is_not_sent_again(self) -> None:
        line = "The endpoint has no other callers [?]."
        transcript = self.transcript(user_text("do the thing"), assistant_text(line))
        directory = self.root / "state"
        directory.mkdir()
        assert write_turn(state_path(directory, "session-three-stop-sent"), [fingerprint(line)], 1)

        assert self.batch(transcript, "session-three") is None, "a block already listed the line"
        assert line in self.context_of(self.batch(transcript, "session-four")), (
            "another session's turn record holds nothing"
        )

    def test_the_notice_waits_for_a_batch_holding_a_write_call(self) -> None:
        line = "The endpoint has no other callers [?]."
        transcript = self.transcript(user_text("do the thing"), assistant_text(line))

        def calls(*names) -> list:
            return [{"tool_name": name, "tool_input": {}, "tool_use_id": name} for name in names]

        reads = self.batch(transcript, "session-reads", tool_calls=calls("Read", "Bash"))
        assert reads is None, "a batch of reads and commands draws no notice"
        writes = self.batch(transcript, "session-writes", tool_calls=calls("Read", "Edit"))
        assert line in self.context_of(writes)
        sends = self.batch(transcript, "session-sends", tool_calls=calls("SendMessage"))
        assert line in self.context_of(sends)
        assert line in self.context_of(self.batch(transcript, "session-bare", tool_calls=None)), (
            "a payload without the field runs the pass as before"
        )


class AStopChecksOnlyTheMarksNotYetHandedBack(HookCase):
    HANDED = "The endpoint has no other callers [?]."
    LATE = "The migration ran on every shard [.?]."
    FINAL = "The cache is shared across sessions [?]."
    OPENING = (user_text("do the thing"), assistant_text(HANDED), assistant_tool_use())

    def hand_back_the_opening(self) -> None:
        batched = self.run_pass(
            {
                "hook_event_name": "PostToolBatch",
                "session_id": "session-one",
                "transcript_path": self.transcript(*self.OPENING),
            },
            POST_TOOL_BATCH,
        )
        assert self.HANDED in required(batched)["hookSpecificOutput"]["additionalContext"]

    def stop_on(self, transcript, reply) -> dict | None:
        return self.stop(reply, session_id="session-one", transcript_path=transcript)

    def test_a_line_a_batch_handed_back_and_a_later_message_dealt_with_does_not_block(self) -> None:
        self.hand_back_the_opening()
        dealt = self.transcript(
            *self.OPENING, tool_result(), assistant_text("I checked it (hooks/stop.py:1).")
        )
        assert self.stop_on(dealt, "Done.") is None, "the model already holds this line"

    def test_the_final_reply_and_a_line_no_batch_handed_back_still_block(self) -> None:
        self.hand_back_the_opening()
        grown = self.transcript(*self.OPENING, tool_result(), assistant_text(self.LATE))
        result = required(self.stop_on(grown, f"{self.HANDED}\n{self.FINAL}"))
        assert result["decision"] == "block"
        for line in (self.HANDED, self.LATE, self.FINAL):
            assert f"- {line}" in result["reason"], f"{line} went unreported"


if __name__ == "__main__":
    unittest.main()
