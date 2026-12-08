"""Contract test for where a turn starts, run from the plugin root.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_turn_boundary.py -v

A pass after a block reads the reply the block sent back, so the hook's own
feedback continues the turn rather than starting a new one.
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import assistant_text, isolated_environment, user_text

from says_who.scan import last_turn_text


def hook_feedback(text: str) -> str:
    """A Stop hook's feedback line, as the transcript records it."""
    return json.dumps(
        {"type": "user", "isMeta": True, "message": {"role": "user", "content": text}}
    )


class HookFeedbackContinuesTheTurn(unittest.TestCase):
    def test_the_draft_a_block_sent_back_stays_in_the_turn(self) -> None:
        draft = "The cache key changed [?]."
        rewrite = "The cache key changed (scan.py:12)."
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            transcript = root / "transcript.jsonl"
            lines = [
                user_text("why does every run reinstall?"),
                assistant_text(draft),
                hook_feedback("Stop hook feedback: your reply carries unchecked claims."),
                assistant_text(rewrite),
            ]
            transcript.write_text("\n".join(lines) + "\n")
            env = isolated_environment(root / "home", state_dir=root / "state")
            with mock.patch.dict(os.environ, env, clear=True):
                texts = last_turn_text(transcript)
        assert texts == [draft, rewrite], texts


if __name__ == "__main__":
    unittest.main()
