import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "plugins", "missingAssets"))

# stashapi (pip: stashapp-tools) is only needed at runtime; stub it so the plugin's
# logic can be tested without it installed.
try:
    import stashapi.log  # noqa: F401
except ImportError:
    import types

    _log = types.ModuleType("stashapi.log")
    for _name in ("trace", "debug", "info", "warning", "error", "progress"):
        setattr(_log, _name, lambda *a, **k: None)
    _log.exit = lambda *a, **k: sys.exit()
    _stashapp = types.ModuleType("stashapi.stashapp")
    _stashapp.StashInterface = object
    sys.modules.update({"stashapi": types.ModuleType("stashapi"), "stashapi.log": _log, "stashapi.stashapp": _stashapp})

from missingAssets import (
    CHILD_TAGS,
    PARENT_TAG_NAME,
    PLUGIN_ID,
    primary_file,
    scene_hash,
    sprite_path,
    preview_path,
    marker_screenshot_path,
    scan,
    enabled_categories,
    ensure_tags,
    scan_and_tag,
    remove_tags,
    MissingAssetsAPI,
)


class FakeStash:
    """A fake StashInterface - scenes, cover-missing/phash-missing id sets, and
    generatedPath/videoFileNamingAlgorithm all given directly (no network involved), plus a
    real in-memory tag store (id -> {id, name}) and scene/tag membership (tag id -> set of
    scene ids) that create_tag/destroy_tag/bulk_set_tag actually mutate, so the ADD/REMOVE
    diffing in scan_and_tag can be exercised end-to-end."""

    def __init__(
        self,
        scenes,
        generated_path,
        algorithm="OSHASH",
        missing_cover=None,
        missing_phash=None,
        existing_tags=None,
        scene_tags=None,
        plugin_settings=None,
    ):
        self.scenes = scenes
        self.generated_path = generated_path
        self.algorithm = algorithm
        self.missing_cover = missing_cover or []
        self.missing_phash = missing_phash or []
        self.plugin_settings = plugin_settings or {}

        self.tags = {}
        self._next_tag_id = 1
        for t in existing_tags or []:
            self.tags[t["id"]] = dict(t)
            self._next_tag_id = max(self._next_tag_id, int(t["id"]) + 1)

        self.scene_tags = {k: set(v) for k, v in (scene_tags or {}).items()}
        self.destroyed_tag_ids = []
        self.bulk_calls = []  # list of (scene_ids, tag_id, mode)

    def get_configuration(self):
        return {"generatedPath": self.generated_path, "videoFileNamingAlgorithm": self.algorithm}

    def get_plugin_settings(self, plugin_id):
        assert plugin_id == PLUGIN_ID
        return dict(self.plugin_settings)

    def count_scenes_missing(self, field):
        return len(self.missing_cover if field == "cover" else self.missing_phash)

    def find_scenes_missing_page(self, field, page, per_page):
        entries = self.missing_cover if field == "cover" else self.missing_phash
        start = (page - 1) * per_page
        return entries[start : start + per_page]

    def find_scenes_page(self, page, per_page):
        start = (page - 1) * per_page
        page_scenes = self.scenes[start : start + per_page]
        return {"count": len(self.scenes), "scenes": page_scenes}

    def find_tag(self, name):
        for t in self.tags.values():
            if t["name"] == name:
                return t
        return None

    def create_tag(self, name, description="", parent_ids=None):
        tag_id = str(self._next_tag_id)
        self._next_tag_id += 1
        tag = {"id": tag_id, "name": name, "parent_ids": list(parent_ids or [])}
        self.tags[tag_id] = tag
        return tag

    def destroy_tag(self, tag_id):
        self.destroyed_tag_ids.append(tag_id)
        self.tags.pop(tag_id, None)
        self.scene_tags.pop(tag_id, None)

    def find_scene_ids_with_tag(self, tag_id):
        return set(self.scene_tags.get(tag_id, set()))

    def bulk_set_tag(self, scene_ids, tag_id, mode):
        self.bulk_calls.append((list(scene_ids), tag_id, mode))
        current = self.scene_tags.setdefault(tag_id, set())
        if mode == "ADD":
            current.update(scene_ids)
        elif mode == "REMOVE":
            current.difference_update(scene_ids)


def make_file(id, fingerprints):
    return {"id": id, "fingerprints": [{"type": t, "value": v} for t, v in fingerprints.items()]}


def make_scene(id, title="", files=None, markers=None):
    return {
        "id": id,
        "title": title,
        "files": files or [],
        "scene_markers": markers or [],
    }


class PrimaryFileAndHashTests(unittest.TestCase):
    def test_primary_file_defaults_to_the_first_file(self):
        # There's no primary_file_id on the real Scene type (despite being in the raw
        # .graphql schema source - stale there too, same as checksum/oshash), so files[0] is
        # the only available stand-in.
        f1 = make_file("f1", {"oshash": "h1"})
        f2 = make_file("f2", {"oshash": "h2"})
        scene = make_scene("1", files=[f1, f2])
        self.assertEqual(primary_file(scene), f1)

    def test_primary_file_is_none_with_no_files(self):
        self.assertIsNone(primary_file(make_scene("1")))

    def test_scene_hash_uses_oshash_by_default(self):
        scene = make_scene("1", files=[make_file("f1", {"md5": "md5abc", "oshash": "oshash123"})])
        self.assertEqual(scene_hash(scene, "OSHASH"), "oshash123")

    def test_scene_hash_uses_md5_for_md5_algorithm(self):
        scene = make_scene("1", files=[make_file("f1", {"md5": "md5abc", "oshash": "oshash123"})])
        self.assertEqual(scene_hash(scene, "MD5"), "md5abc")

    def test_scene_hash_is_none_when_that_fingerprint_type_is_missing(self):
        scene = make_scene("1", files=[make_file("f1", {"oshash": "oshash123"})])
        self.assertIsNone(scene_hash(scene, "MD5"))

    def test_scene_hash_is_none_with_no_files_at_all(self):
        self.assertIsNone(scene_hash(make_scene("1"), "OSHASH"))


class PathHelperTests(unittest.TestCase):
    def test_sprite_and_preview_paths(self):
        self.assertEqual(sprite_path("/gen", "abc"), os.path.join("/gen", "vtt", "abc_sprite.jpg"))
        self.assertEqual(preview_path("/gen", "abc"), os.path.join("/gen", "screenshots", "abc.mp4"))

    def test_marker_screenshot_path_truncates_seconds_toward_zero(self):
        self.assertEqual(
            marker_screenshot_path("/gen", "abc", 12.9),
            os.path.join("/gen", "markers", "abc", "12.jpg"),
        )


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.generated_path = self.tmpdir.name
        os.makedirs(os.path.join(self.generated_path, "vtt"))
        os.makedirs(os.path.join(self.generated_path, "screenshots"))
        os.makedirs(os.path.join(self.generated_path, "markers"))

    def touch(self, *relpath):
        full = os.path.join(self.generated_path, *relpath)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, "a").close()

    def oshash_scene(self, id, title, h, markers=None):
        return make_scene(id, title, files=[make_file("f-" + id, {"oshash": h})], markers=markers)

    def test_scene_with_everything_present_is_reported_nowhere(self):
        self.touch("vtt", "h1_sprite.jpg")
        self.touch("screenshots", "h1.mp4")
        self.touch("markers", "h1", "30.jpg")
        scene = self.oshash_scene("1", "Complete Scene", "h1", markers=[{"id": "m1", "seconds": 30.0}])
        stash = FakeStash([scene], self.generated_path)

        result = scan(stash, page_size=10)

        self.assertEqual(result["missingSprite"], [])
        self.assertEqual(result["missingPreview"], [])
        self.assertEqual(result["missingMarkerPreview"], [])
        self.assertEqual(result["noMarkers"], [])
        self.assertEqual(result["noFingerprint"], [])
        self.assertEqual(result["totalScanned"], 1)

    def test_missing_sprite_and_preview_are_each_reported(self):
        scene = self.oshash_scene("1", "Bare Scene", "h1")
        stash = FakeStash([scene], self.generated_path)

        result = scan(stash, page_size=10)

        self.assertEqual(result["missingSprite"], [{"id": "1", "title": "Bare Scene"}])
        self.assertEqual(result["missingPreview"], [{"id": "1", "title": "Bare Scene"}])

    def test_scene_with_no_markers_is_reported_and_not_checked_for_marker_previews(self):
        self.touch("vtt", "h1_sprite.jpg")
        self.touch("screenshots", "h1.mp4")
        scene = self.oshash_scene("1", "No Markers Scene", "h1")
        stash = FakeStash([scene], self.generated_path)

        result = scan(stash, page_size=10)

        self.assertEqual(result["noMarkers"], [{"id": "1", "title": "No Markers Scene"}])
        self.assertEqual(result["missingMarkerPreview"], [])

    def test_a_marker_missing_its_own_preview_is_reported_with_its_timestamp(self):
        self.touch("vtt", "h1_sprite.jpg")
        self.touch("screenshots", "h1.mp4")
        scene = self.oshash_scene("1", "Marker Scene", "h1", markers=[{"id": "m1", "seconds": 42.5}])
        stash = FakeStash([scene], self.generated_path)

        result = scan(stash, page_size=10)

        self.assertEqual(
            result["missingMarkerPreview"],
            [{"sceneId": "1", "sceneTitle": "Marker Scene", "markerId": "m1", "seconds": 42.5}],
        )
        self.assertEqual(result["noMarkers"], [])

    def test_a_marker_whose_preview_exists_is_not_reported(self):
        self.touch("vtt", "h1_sprite.jpg")
        self.touch("screenshots", "h1.mp4")
        self.touch("markers", "h1", "42.jpg")
        scene = self.oshash_scene("1", "Marker Scene", "h1", markers=[{"id": "m1", "seconds": 42.5}])
        stash = FakeStash([scene], self.generated_path)

        result = scan(stash, page_size=10)

        self.assertEqual(result["missingMarkerPreview"], [])

    def test_scene_with_no_fingerprint_of_the_active_algorithm_cannot_be_checked(self):
        scene = make_scene("1", "No Hash Scene", files=[make_file("f1", {"md5": "md5abc"})])
        stash = FakeStash([scene], self.generated_path, algorithm="OSHASH")

        result = scan(stash, page_size=10)

        self.assertEqual(result["noFingerprint"], [{"id": "1", "title": "No Hash Scene"}])
        self.assertEqual(result["missingSprite"], [])
        self.assertEqual(result["missingPreview"], [])
        self.assertEqual(result["noMarkers"], [])

    def test_missing_cover_and_phash_come_from_the_native_filter_not_a_file_check(self):
        scene = self.oshash_scene("1", "Scene", "h1")
        self.touch("vtt", "h1_sprite.jpg")
        self.touch("screenshots", "h1.mp4")
        stash = FakeStash(
            [scene],
            self.generated_path,
            missing_cover=[{"id": "1", "title": "Scene"}],
            missing_phash=[{"id": "1", "title": "Scene"}],
        )

        result = scan(stash, page_size=10)

        self.assertEqual(result["missingCover"], [{"id": "1", "title": "Scene"}])
        self.assertEqual(result["missingPhash"], [{"id": "1", "title": "Scene"}])

    def test_paginates_across_multiple_pages_of_scenes(self):
        scenes = [self.oshash_scene(str(i), f"Scene {i}", f"h{i}") for i in range(1, 6)]
        stash = FakeStash(scenes, self.generated_path)

        result = scan(stash, page_size=2)

        self.assertEqual(result["totalScanned"], 5)
        self.assertEqual(len(result["missingSprite"]), 5)

    def test_empty_library_scans_cleanly(self):
        stash = FakeStash([], self.generated_path)
        result = scan(stash, page_size=10)
        self.assertEqual(result["totalScanned"], 0)
        self.assertEqual(result["missingSprite"], [])

    def test_a_disabled_category_comes_back_empty_even_though_it_would_otherwise_match(self):
        scene = self.oshash_scene("1", "Bare Scene", "h1")
        stash = FakeStash([scene], self.generated_path)

        result = scan(stash, page_size=10, enabled={"missingPreview"})

        self.assertEqual(result["missingSprite"], [])  # disabled - not even checked
        self.assertEqual(result["missingPreview"], [{"id": "1", "title": "Bare Scene"}])
        # Scenes are still counted as scanned either way.
        self.assertEqual(result["totalScanned"], 1)

    def test_disabling_every_file_based_category_skips_the_hash_lookup_entirely(self):
        # A scene with no fingerprint at all would normally land in noFingerprint - but with
        # every file-based category (including noFingerprint itself) disabled, scene_hash is
        # never even consulted, so nothing is reported for it.
        scene = make_scene("1", "No Hash Scene", files=[])
        stash = FakeStash([scene], self.generated_path, missing_cover=[{"id": "1", "title": "No Hash Scene"}])

        result = scan(stash, page_size=10, enabled={"missingCover"})

        self.assertEqual(result["missingCover"], [{"id": "1", "title": "No Hash Scene"}])
        self.assertEqual(result["noFingerprint"], [])
        self.assertEqual(result["totalScanned"], 1)


class EnabledCategoriesTests(unittest.TestCase):
    def test_everything_is_enabled_when_nothing_has_been_configured_yet(self):
        stash = FakeStash([], "/gen")
        self.assertEqual(enabled_categories(stash), {key for key, *_ in CHILD_TAGS})

    def test_checking_a_disable_setting_turns_off_just_that_one_category(self):
        stash = FakeStash([], "/gen", plugin_settings={"disableSprite": True})
        enabled = enabled_categories(stash)
        self.assertNotIn("missingSprite", enabled)
        self.assertEqual(enabled, {key for key, *_ in CHILD_TAGS} - {"missingSprite"})

    def test_an_explicitly_false_disable_setting_still_means_enabled(self):
        stash = FakeStash([], "/gen", plugin_settings={"disableSprite": False})
        self.assertIn("missingSprite", enabled_categories(stash))


class EnsureTagsTests(unittest.TestCase):
    def test_creates_the_parent_and_all_seven_children_when_none_exist(self):
        stash = FakeStash([], "/gen")

        tag_ids = ensure_tags(stash)

        self.assertEqual(len(tag_ids), len(CHILD_TAGS))
        parent = stash.find_tag(PARENT_TAG_NAME)
        self.assertIsNotNone(parent)
        for key, name, _, _ in CHILD_TAGS:
            tag = stash.tags[tag_ids[key]]
            self.assertEqual(tag["name"], name)
            self.assertEqual(tag["parent_ids"], [parent["id"]])

    def test_reuses_tags_that_already_exist_instead_of_recreating_them(self):
        existing_parent = {"id": "1", "name": PARENT_TAG_NAME, "parent_ids": []}
        existing_child = {"id": "2", "name": CHILD_TAGS[0][1], "parent_ids": ["1"]}
        stash = FakeStash([], "/gen", existing_tags=[existing_parent, existing_child])

        tag_ids = ensure_tags(stash)

        self.assertEqual(tag_ids[CHILD_TAGS[0][0]], "2")
        # Only the 6 still-missing children got created, not an 8th parent or a duplicate.
        self.assertEqual(len(stash.tags), 1 + len(CHILD_TAGS))


class ScanAndTagTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.generated_path = self.tmpdir.name
        os.makedirs(os.path.join(self.generated_path, "vtt"))
        os.makedirs(os.path.join(self.generated_path, "screenshots"))
        os.makedirs(os.path.join(self.generated_path, "markers"))

    def test_tags_a_newly_missing_scene(self):
        scene = make_scene("1", "Bare Scene", files=[make_file("f1", {"oshash": "h1"})])
        stash = FakeStash([scene], self.generated_path)

        scan_and_tag(stash)

        sprite_tag = stash.find_tag("Missing Sprite")
        self.assertEqual(stash.find_scene_ids_with_tag(sprite_tag["id"]), {"1"})

    def test_untags_a_scene_that_no_longer_qualifies(self):
        # Scene "1" used to be missing its sprite (hence already tagged), but the file exists
        # now - re-running must take the tag back off, not leave it stale.
        scene = make_scene("1", "Fixed Scene", files=[make_file("f1", {"oshash": "h1"})])
        open(os.path.join(self.generated_path, "vtt", "h1_sprite.jpg"), "a").close()
        open(os.path.join(self.generated_path, "screenshots", "h1.mp4"), "a").close()

        existing_parent = {"id": "1", "name": PARENT_TAG_NAME, "parent_ids": []}
        existing_sprite_tag = {"id": "2", "name": "Missing Sprite", "parent_ids": ["1"]}
        stash = FakeStash(
            [scene],
            self.generated_path,
            existing_tags=[existing_parent, existing_sprite_tag],
            scene_tags={"2": {"1"}},
        )

        scan_and_tag(stash)

        self.assertEqual(stash.find_scene_ids_with_tag("2"), set())
        self.assertIn((["1"], "2", "REMOVE"), stash.bulk_calls)

    def test_a_scene_that_still_qualifies_is_left_tagged_and_not_re_added(self):
        scene = make_scene("1", "Still Bare", files=[make_file("f1", {"oshash": "h1"})])
        existing_parent = {"id": "1", "name": PARENT_TAG_NAME, "parent_ids": []}
        existing_sprite_tag = {"id": "2", "name": "Missing Sprite", "parent_ids": ["1"]}
        stash = FakeStash(
            [scene],
            self.generated_path,
            existing_tags=[existing_parent, existing_sprite_tag],
            scene_tags={"2": {"1"}},
        )

        scan_and_tag(stash)

        self.assertEqual(stash.find_scene_ids_with_tag("2"), {"1"})
        # No bulk call was needed at all for this tag - already exactly right.
        self.assertFalse(any(t == "2" for _, t, _ in stash.bulk_calls))

    def test_a_disabled_category_is_skipped_and_its_existing_tag_membership_untouched(self):
        # Scene "1" is tagged Missing Sprite from a previous run, and still has no sprite
        # file now either - but tracking is disabled, so it must be left exactly as it is,
        # not synced (even though nothing would actually change if it were).
        scene = make_scene("1", "Bare Scene", files=[make_file("f1", {"oshash": "h1"})])
        existing_parent = {"id": "1", "name": PARENT_TAG_NAME, "parent_ids": []}
        existing_sprite_tag = {"id": "2", "name": "Missing Sprite", "parent_ids": ["1"]}
        stash = FakeStash(
            [scene],
            self.generated_path,
            existing_tags=[existing_parent, existing_sprite_tag],
            scene_tags={"2": {"1"}},
            plugin_settings={"disableSprite": True},
        )

        scan_and_tag(stash)

        self.assertEqual(stash.find_scene_ids_with_tag("2"), {"1"})
        self.assertFalse(any(t == "2" for _, t, _ in stash.bulk_calls))


class RemoveTagsTests(unittest.TestCase):
    def test_untags_every_scene_and_destroys_every_tag_this_plugin_made(self):
        parent = {"id": "1", "name": PARENT_TAG_NAME, "parent_ids": []}
        sprite_tag = {"id": "2", "name": "Missing Sprite", "parent_ids": ["1"]}
        stash = FakeStash(
            [], "/gen", existing_tags=[parent, sprite_tag], scene_tags={"2": {"5", "6"}}
        )

        remove_tags(stash)

        self.assertEqual(set(stash.destroyed_tag_ids), {"1", "2"})
        self.assertEqual(stash.tags, {})

    def test_does_nothing_destructive_when_no_tags_exist_yet(self):
        stash = FakeStash([], "/gen")
        remove_tags(stash)  # must not raise
        self.assertEqual(stash.destroyed_tag_ids, [])


class RecordingStash:
    """Stands in for stashapi's StashInterface: records calls, returns canned data."""

    def __init__(self, gql_result=None, plugin_config=None):
        self.calls = []
        self.gql_result = gql_result or {}
        self.plugin_config = plugin_config or {}

    def call_GQL(self, query, variables=None):
        self.calls.append(("call_GQL", query, variables))
        return self.gql_result

    def find_plugin_config(self, plugin_id):
        self.calls.append(("find_plugin_config", plugin_id))
        return dict(self.plugin_config)

    def create_tag(self, tag_input):
        self.calls.append(("create_tag", tag_input))
        return {"id": "9", "name": tag_input["name"]}

    def destroy_tag(self, tag_id):
        self.calls.append(("destroy_tag", tag_id))

    def update_scenes(self, update_input):
        self.calls.append(("update_scenes", update_input))


class MissingAssetsAPITests(unittest.TestCase):
    def test_settings_come_from_stashapi_plugin_config(self):
        raw = RecordingStash(plugin_config={"disableCover": True})
        self.assertEqual(MissingAssetsAPI(raw).get_plugin_settings(PLUGIN_ID), {"disableCover": True})
        self.assertEqual(raw.calls, [("find_plugin_config", PLUGIN_ID)])

    def test_create_tag_only_sends_parent_ids_when_given(self):
        raw = RecordingStash()
        api = MissingAssetsAPI(raw)
        api.create_tag("A", "d")
        api.create_tag("B", "d", parent_ids=["1"])
        self.assertEqual(raw.calls[0], ("create_tag", {"name": "A", "description": "d"}))
        self.assertEqual(raw.calls[1], ("create_tag", {"name": "B", "description": "d", "parent_ids": ["1"]}))

    def test_find_tag_is_exact_name_match(self):
        raw = RecordingStash(gql_result={"findTags": {"tags": [{"id": "1", "name": "missing cover"}, {"id": "2", "name": "Missing Cover"}]}})
        self.assertEqual(MissingAssetsAPI(raw).find_tag("Missing Cover"), {"id": "2", "name": "Missing Cover"})

    def test_bulk_set_tag_is_chunked(self):
        raw = RecordingStash()
        MissingAssetsAPI(raw).bulk_set_tag([str(i) for i in range(5)], "7", "ADD", chunk_size=2)
        sent = [c[1] for c in raw.calls]
        self.assertEqual([len(u["ids"]) for u in sent], [2, 2, 1])
        self.assertTrue(all(u["tag_ids"] == {"mode": "ADD", "ids": ["7"]} for u in sent))


if __name__ == "__main__":
    unittest.main()
