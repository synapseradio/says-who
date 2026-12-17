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
