"""Contract test for where the batch pass keeps its record of reported lines.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_ledger_location.py -v

The record goes in a `verify-marks` folder inside the folder named by
CLAUDE_PLUGIN_DATA, which Claude Code exports to every hook and keeps across
plugin updates (https://code.claude.com/docs/en/plugins-reference). Where the
variable is unset or empty, no record is kept anywhere. The folder name and
the absence of a fallback are the plugin's own decisions, which no page states.
"""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from says_who.ledger import state_dir


class TheRecordLivesOnlyInThePluginsDataDirectory(unittest.TestCase):
    def test_the_record_goes_under_plugin_data_or_nowhere(self) -> None:
        rows = (
            (
                "plugin data is named",
                {"CLAUDE_PLUGIN_DATA": "/tmp/data"},
                Path("/tmp/data") / "verify-marks",
            ),
            ("plugin data is unset", {}, None),
            ("plugin data is empty", {"CLAUDE_PLUGIN_DATA": ""}, None),
        )
        for label, env, expected in rows:
            with self.subTest(label), patch.dict(os.environ, env, clear=True):
                assert state_dir() == expected


if __name__ == "__main__":
    unittest.main()
