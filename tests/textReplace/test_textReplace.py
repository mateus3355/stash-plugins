"""Runs textReplace.main() end-to-end against a fake stashapi StashInterface.

Run: python3 -m unittest discover -s tests/textReplace
"""
import io
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

PLUGIN_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "plugins", "textReplace")
sys.path.insert(0, PLUGIN_DIR)


class Exit(Exception):
    def __init__(self, output=None, err=None):
        self.output, self.err = output, err


# Stub stashapi (pip: stashapp-tools) so the test runs without it; log.exit raises Exit.
_log = types.ModuleType("stashapi.log")
for _name in ("trace", "debug", "info", "warning", "error", "progress"):
    setattr(_log, _name, lambda *a, **k: None)


def _exit(msg=None, err=None):
    raise Exit(msg, err)


_log.exit = _exit
_stashapp = types.ModuleType("stashapi.stashapp")
_stashapp.StashInterface = object
sys.modules.update({"stashapi": types.ModuleType("stashapi"), "stashapi.log": _log, "stashapi.stashapp": _stashapp})

import textReplace  # noqa: E402


class FakeStash:
    settings = {}

    def __init__(self, conn):
        self.queries, self.commits = [], []

    def find_plugin_config(self, plugin_id):
        assert plugin_id == "textReplace"
        return dict(FakeStash.settings)

    def sql_query(self, sql, args):
        self.queries.append((sql, args))
        if sql.startswith("SELECT id, title AS value FROM scenes"):
            return {"columns": ["id", "value"], "rows": [[1, "Hello World"], [2, "hello world"]]}
        return {"columns": ["id", "value"], "rows": []}

    def sql_commit(self, sql, args):
        self.commits.append((sql, args))
        return {"rows_affected": 1}


def run(settings, mode, plugin_dir):
    FakeStash.settings = settings
    stdin = json.dumps({"server_connection": {"PluginDir": plugin_dir}, "args": {"mode": mode} if mode else {}})
    with mock.patch.object(textReplace, "StashInterface", FakeStash), mock.patch("sys.stdin", io.StringIO(stdin)):
        try:
            textReplace.main()
        except Exit as e:
            return e
    raise AssertionError("main() did not call log.exit")


class TextReplaceMainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_empty_find_text_is_an_error(self):
        e = run({}, "preview", self.tmp)
        self.assertIsNone(e.output)
        self.assertIn("Find Text setting is empty", e.err)

    def test_preview_reports_and_writes_csv_without_writing_db(self):
        e = run({"findText": "World", "replaceText": "There", "caseSensitive": True}, "preview", self.tmp)
        self.assertIsNone(e.err)
        self.assertIn("1 item(s) would be changed", e.output)
        csvs = [f for f in os.listdir(self.tmp) if f.startswith("textReplace_preview_")]
        self.assertEqual(len(csvs), 1)

    def test_missing_mode_defaults_to_preview(self):
        e = run({"findText": "World", "replaceText": "There"}, None, self.tmp)
        self.assertIn("would be changed", e.output)

    def test_apply_updates_via_sql_commit(self):
        e = run({"findText": "world", "replaceText": "there", "caseSensitive": False}, "apply", self.tmp)
        self.assertIn("2 item(s) were changed", e.output)

    def test_same_find_and_replace_is_a_noop(self):
        e = run({"findText": "a", "replaceText": "a"}, "apply", self.tmp)
        self.assertEqual(e.output, "ok - nothing to do")


if __name__ == "__main__":
    unittest.main()
