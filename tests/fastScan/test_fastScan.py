"""fastScan.py against a fake stashapi StashInterface.

Run: python3 -m unittest discover -s tests/fastScan
"""
import io
import json
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "plugins", "fastScan"))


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

import fastScan  # noqa: E402


class FakeStash:
    instance = None

    def __init__(self, conn):
        self.gql = []
        FakeStash.instance = self

    def find_performers(self, filter, fragment):
        assert filter == {"per_page": -1} and fragment == "id name"
        return [{"id": "1", "name": "P"}]

    def find_tags(self, filter, fragment):
        return [{"id": "5", "name": "T"}]

    def call_GQL(self, query, variables=None):
        self.gql.append((query, variables))
        if "findScenes" in query:
            return {"findScenes": {"scenes": [{"files": [{"path": "/lib/a/x.mp4"}, {"path": "/lib/a/b/y.mp4"}]}]}}
        if "findImages" in query:
            return {"findImages": {"images": [{"visual_files": [{"path": "/lib/c/i.jpg"}]}]}}
        if "findGalleries" in query:
            return {"findGalleries": {"galleries": [{"folder": {"path": "/lib/c/sub"}, "files": []}]}}
        if "Update" in query:
            return {"performerUpdate": {"id": variables["input"]["id"]}, "tagUpdate": {"id": variables["input"]["id"]}}
        if "metadataScan" in query:
            return {"metadataScan": "42"}
        raise AssertionError(query)


def run(mode):
    stdin = json.dumps({"server_connection": {}, "args": {"mode": mode} if mode else {}})
    with mock.patch.object(fastScan, "StashInterface", FakeStash), mock.patch("sys.stdin", io.StringIO(stdin)):
        try:
            fastScan.main()
        except Exit as e:
            return e
    raise AssertionError("no log.exit")


class FastScanTests(unittest.TestCase):
    def test_update_content_folders_writes_collapsed_folders(self):
        e = run("update_content_folders")
        self.assertEqual(e.output, "ok")
        updates = [v for q, v in FakeStash.instance.gql if "Update" in q]
        self.assertEqual(len(updates), 2)  # one performer + one tag
        stored = json.loads(updates[0]["input"]["custom_fields"]["partial"]["content_folders"])
        self.assertEqual(stored, ["/lib/a", "/lib/c"])

    def test_scan_performers_sends_paths_only(self):
        run("scan_performers")
        scans = [v for q, v in FakeStash.instance.gql if "metadataScan" in q]
        self.assertEqual(scans, [{"input": {"paths": ["/lib/a"]}}])

    def test_unknown_or_missing_mode_is_an_error(self):
        self.assertIn("unknown mode", run(None).err)

    def test_collapse_to_minimal_folders(self):
        f = fastScan.FastScanAPI.collapse_to_minimal_folders
        self.assertEqual(f({"/a/b", "/a", "/ab", "/a/b/c/"}), ["/a", "/ab"])


if __name__ == "__main__":
    unittest.main()
