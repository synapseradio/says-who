"""Contract test for the reported-lines record: it discloses no conversation text.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_ledger_content.py -v

README.md, "How it works", says the plugin keeps a fingerprint of each line it
has sent, never the text. The test holds that no word of a reported line
reaches a file in the plugin's data folder.
"""

import tempfile
import unittest
from pathlib import Path

from fixtures import (
    LEDGER_CLAIM,
    LEDGER_QUESTION,
    LEDGER_WORDS,
    assistant_text,
    post_tool_batch,
    user_text,
    write_transcript,
)
from support import POST_TOOL_BATCH, isolated_environment, run_hook


class TheRecordHoldsNoTextOfAReportedLine(unittest.TestCase):
    def test_a_reported_line_leaves_no_word_of_itself_in_the_record(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            plugin_data = root / "data"
            transcript = write_transcript(
                root / "session.jsonl", user_text(LEDGER_QUESTION), assistant_text(LEDGER_CLAIM)
            )
            payload = post_tool_batch(session_id="disclosure-case", transcript_path=transcript)
            env = isolated_environment(root / "home", plugin_data=plugin_data)
            code, out, err = run_hook(payload, env=env, script=POST_TOOL_BATCH)
            assert code == 0, err
            assert LEDGER_CLAIM in out, "the report itself must still carry the line"
            files = sorted(path for path in plugin_data.rglob("*") if path.is_file())
            assert files, "the batch pass must have written a record to check"
            for path in files:
                written = path.read_text()
                for fragment in (LEDGER_CLAIM, *LEDGER_WORDS):
                    assert fragment not in written, (
                        f"{path.name} holds {fragment!r} from the reported line, "
                        "so the record discloses conversation text"
                    )


if __name__ == "__main__":
    unittest.main()
