"""Contract tests for where a turn starts, run from the plugin root.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_turn_boundary.py -v

A pass after a block reads the reply the block sent back, so the hook's own
feedback continues the turn, as loaded skill text does. A message sent to an
agent from a person, a coordinator or another subagent starts a new one.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fixtures import (
    DRAFT_CLAIM,
    NEW_CLAIM,
    RERUN_QUESTION,
    REWRITTEN_CLAIM,
    assistant_text,
    hook_feedback,
    message_to_finished_subagent,
    skill_text,
    stop,
    subagent_start,
    subagent_stop,
    user_text,
    write_transcript,
)
from support import (
    STOP,
    SUBAGENT_START,
    SUBAGENT_STOP,
    hook_output,
    isolated_environment,
    required,
    run_hook,
)

from says_who.scan import last_turn_text


class InjectedTextContinuesTheTurn(unittest.TestCase):
    def test_the_draft_stays_in_the_turn_after_hook_feedback_and_after_skill_text(self) -> None:
        for name, line in (("hook feedback", hook_feedback()), ("skill text", skill_text())):
            with self.subTest(injected=name), tempfile.TemporaryDirectory() as scratch:
                root = Path(scratch)
                transcript = write_transcript(
                    root / "transcript.jsonl",
                    user_text(RERUN_QUESTION),
                    assistant_text(DRAFT_CLAIM),
                    line,
                    assistant_text(REWRITTEN_CLAIM),
                )
                env = isolated_environment(root / "home", plugin_data=root / "data")
                with mock.patch.dict(os.environ, env, clear=True):
                    texts = last_turn_text(Path(transcript))
                assert texts == [DRAFT_CLAIM, REWRITTEN_CLAIM], texts


class AMessageThatSetsAnAgentToWorkStartsATurn(unittest.TestCase):
    """A message from a person, a coordinator or another subagent starts a turn.

    The first reply after it is judged on its own, for the main session's reply
    and for a subagent's report.
    """

    SENDERS = ("human", "coordinator", "peer")

    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def reports(self, sender, *, delegate) -> tuple[Path, dict[str, str]]:
        """An agent whose draft was blocked, whose rewrite went through, and who then got a message."""
        home = self.root / f"{sender}-{'delegate' if delegate else 'main'}"
        home.mkdir()
        transcript = home / "agent.jsonl"
        env = isolated_environment(home, plugin_data=home / "data")
        lines = [user_text(RERUN_QUESTION), assistant_text(DRAFT_CLAIM)]
        write_transcript(transcript, *lines)
        blocked = self.report(transcript, env, DRAFT_CLAIM, again=False, delegate=delegate)
        assert "decision" in required(blocked)
        lines += [hook_feedback(), assistant_text(REWRITTEN_CLAIM)]
        write_transcript(transcript, *lines)
        assert self.report(transcript, env, REWRITTEN_CLAIM, again=True, delegate=delegate) is None
        lines.append(message_to_finished_subagent(sender))
        write_transcript(transcript, *lines)
        if delegate:
            code, _, stderr = run_hook(subagent_start(), env=env, script=SUBAGENT_START)
            assert code == 0, stderr
        return transcript, env

    def report(self, transcript, env, message, *, again, delegate) -> dict | None:
        if delegate:
            payload = subagent_stop(
                message, stop_hook_active=again, agent_transcript_path=str(transcript)
            )
        else:
            payload = stop(message, stop_hook_active=again, transcript_path=str(transcript))
        code, stdout, stderr = run_hook(
            payload, env=env, script=SUBAGENT_STOP if delegate else STOP
        )
        assert code == 0, f"{stdout}{stderr}"
        return hook_output(stdout)

    def test_a_corrected_report_goes_through_after_the_message(self) -> None:
        for delegate in (False, True):
            for sender in self.SENDERS:
                with self.subTest(sender=sender, delegate=delegate):
                    transcript, env = self.reports(sender, delegate=delegate)
                    result = self.report(
                        transcript, env, REWRITTEN_CLAIM, again=False, delegate=delegate
                    )
                    assert result is None, result

    def test_a_claim_marked_after_the_message_is_blocked_twice_and_listed_alone(self) -> None:
        for delegate in (False, True):
            for sender in self.SENDERS:
                with self.subTest(sender=sender, delegate=delegate):
                    transcript, env = self.reports(sender, delegate=delegate)
                    for again in (False, True):
                        result = required(
                            self.report(transcript, env, NEW_CLAIM, again=again, delegate=delegate)
                        )
                        assert result.get("decision") == "block", result
                        assert NEW_CLAIM in result["reason"]
                        assert DRAFT_CLAIM not in result["reason"], "an answered line was sent back"
                    last = required(
                        self.report(transcript, env, NEW_CLAIM, again=True, delegate=delegate)
                    )
                    assert "decision" not in last, last


if __name__ == "__main__":
    unittest.main()
