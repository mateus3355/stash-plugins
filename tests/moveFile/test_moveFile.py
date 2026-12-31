"""moveFile.py against a fake stashapi StashInterface and a temp directory tree.

Run: python3 -m unittest discover -s tests/moveFile
"""
import io
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "plugins", "moveFile"))


class Exit(Exception):
    def __init__(self, output=None, err=None):
        self.output, self.err = output, err


_log = types.ModuleType("stashapi.log")
for _name in ("trace", "debug", "info", "warning", "error", "progress"):
    setattr(_log, _name, lambda *a, **k: None)


def _exit(msg=None, err=None):
    raise Exit(msg, err)


_log.exit = _exit
_stashapp = types.ModuleType("stashapi.stashapp")
_stashapp.StashInterface = object
sys.modules.update({"stashapi": types.ModuleType("stashapi"), "stashapi.log": _log, "stashapi.stashapp": _stashapp})

import moveFile  # noqa: E402


class FakeStash:
    instance = None
    settings = {}
    library = []
    fail_batches = set()

    def __init__(self, conn):
        self.moves, self.autotags = [], []
        self._batch = 0
        FakeStash.instance = self

    def find_plugin_config(self, plugin_id):
        return dict(FakeStash.settings)

    def call_GQL(self, query, variables=None):
        assert "stashes" in query
        return {"configuration": {"general": {"stashes": [{"path": p} for p in FakeStash.library]}}}

    def move_files(self, move_input):
        self._batch += 1
        if self._batch in FakeStash.fail_batches:
            raise Exception("collision")
        self.moves.append(move_input)
        return True

    def metadata_autotag(self, paths, performers, studios, tags):
        self.autotags.append((paths, performers, studios, tags))
        return {"metadataAutoTag": "7"}


def run(args):
    stdin = json.dumps({"server_connection": {}, "args": args})
    with mock.patch.object(moveFile, "StashInterface", FakeStash), mock.patch("sys.stdin", io.StringIO(stdin)):
        try:
            moveFile.main()
        except Exit as e:
            return e
    raise AssertionError("no log.exit")


class MoveFileTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        FakeStash.settings, FakeStash.fail_batches = {}, set()
        FakeStash.library = [self.root]

    def test_moves_in_chunks_then_autotags_and_cleans(self):
        empty = os.path.join(self.root, "empty"); os.mkdir(empty)
        full = os.path.join(self.root, "full"); os.mkdir(full)
        open(os.path.join(full, "keep.nfo"), "w").close()
        dest = os.path.join(self.root, "dest")
        e = run({"mode": "move_files", "file_ids": [str(i) for i in range(120)],
                 "destination_folder": dest, "source_folders": [empty, full, self.root]})
        self.assertEqual(e.output, "ok")
        self.assertEqual([len(m["ids"]) for m in FakeStash.instance.moves], [50, 50, 20])
        self.assertEqual(FakeStash.instance.autotags, [([dest], ["*"], ["*"], ["*"])])
        self.assertFalse(os.path.exists(empty))          # empty -> removed
        self.assertTrue(os.path.exists(full))            # has untracked file -> kept
        self.assertTrue(os.path.exists(self.root))       # library path -> never removed

    def test_settings_can_disable_followups(self):
        empty = os.path.join(self.root, "empty"); os.mkdir(empty)
        FakeStash.settings = {"autoTagAfterMove": False, "deleteEmptySourceFolders": False}
        run({"mode": "move_files", "file_ids": ["1"], "destination_folder": "/d", "source_folders": [empty]})
        self.assertEqual(FakeStash.instance.autotags, [])
        self.assertTrue(os.path.exists(empty))

    def test_failed_batch_does_not_stop_others(self):
        FakeStash.fail_batches = {1}
        run({"mode": "move_files", "file_ids": [str(i) for i in range(60)], "destination_folder": "/d"})
        self.assertEqual([len(m["ids"]) for m in FakeStash.instance.moves], [10])
        self.assertEqual(len(FakeStash.instance.autotags), 1)

    def test_clean_empty_folders_operation(self):
        empty = os.path.join(self.root, "e2"); os.mkdir(empty)
        e = run({"mode": "clean_empty_folders", "source_folders": [empty], "destination_folder": "/d"})
        self.assertEqual(e.output, "ok")
        self.assertFalse(os.path.exists(empty))

    def test_unknown_mode_is_an_error(self):
        self.assertIn("unknown mode", run({}).err)


if __name__ == "__main__":
    unittest.main()
