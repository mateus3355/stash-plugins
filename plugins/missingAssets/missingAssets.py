try:  # PythonDepManager (CommunityScripts) if importable, else Stash's Python env
    from PythonDepManager import ensure_import

    ensure_import("stashapi:stashapp-tools>=0.2.58")
except ImportError:
    pass

import json
import os
import sys

import stashapi.log as log
from stashapi.stashapp import StashInterface

# How many scenes (or missing-cover/missing-phash hits) to fetch per GraphQL page - just a
# batch size, not a cap on how many are found.
PAGE_SIZE = 500

PARENT_TAG_NAME = "Missing Assets"
PARENT_TAG_DESCRIPTION = (
    "Parent tag for scenes missing a generated asset - see which child tag(s) a scene has "
    "for which one. Created/maintained by the Missing Assets plugin's tasks."
)

# Must match the plugin's yml filename (without extension) - that's how a plugin's own
# settings (Settings -> Plugins -> Missing Assets) are looked up back from it.
PLUGIN_ID = "missingAssets"

# (result key, tag name, tag description, plugin "disable" setting key) - the result key
# matches scan()'s own return dict, and is also the id each find_scenes_* page is grouped by
# in scan_and_tag(). The setting key is one of this plugin's own BOOLEAN settings (yml) -
# checking it in Settings -> Plugins stops that one category being scanned/tagged at all,
# without touching any tag or scene it already created while it was on. Named as a
# *disable* flag, not an enable one, specifically so its own unset-by-default state (Stash's
# Settings -> Plugins UI renders an unset BOOLEAN setting as unchecked, regardless of what a
# plugin itself would otherwise default it to) already means "not disabled" - no mismatch
# between what the checkbox shows and what's actually happening, and nothing needs touching
# for every category to keep being tracked by default.
CHILD_TAGS = [
    ("missingCover", "Missing Cover", "No cover image set for this scene at all.", "disableCover"),
    ("missingPhash", "Missing Phash", "No perceptual hash fingerprint for this scene.", "disablePhash"),
    ("missingSprite", "Missing Sprite", "The hover-scrub thumbnail sprite hasn't been generated for this scene.", "disableSprite"),
    ("missingPreview", "Missing Scene Preview", "The scene's own hover-preview video hasn't been generated.", "disablePreview"),
    ("missingMarkerPreview", "Missing Marker Preview", "At least one of this scene's markers is missing its own preview video/image/screenshot.", "disableMarkerPreview"),
    ("noMarkers", "No Markers", "This scene has no scene markers at all.", "disableNoMarkers"),
    ("noFingerprint", "No Fingerprint", "No checksum/oshash of this server's active naming algorithm - sprite/preview/marker-preview can't be checked for this scene at all.", "disableNoFingerprint"),
]


class MissingAssetsAPI:
    """The plugin-specific GraphQL calls, on top of stashapi's StashInterface. Generic
    operations use stashapi's own helpers; queries stashapi has no exact equivalent for
    (an exact-name tag lookup without alias matching, the is_missing / per-scene file
    pages) are kept here as-is."""

    def __init__(self, stash):
        self.stash = stash

    def get_configuration(self):
        """generatedPath and videoFileNamingAlgorithm - both needed to compute where a
        generated file (sprite/preview/marker preview) would live on disk for a given scene,
        since Stash doesn't track their existence in the database at all (unlike cover/phash,
        which are real columns/rows and so have their own native is_missing filter)."""
        data = self.stash.call_GQL(
            """
query MissingAssetsConfiguration {
  configuration {
    general {
      generatedPath
      videoFileNamingAlgorithm
    }
  }
}"""
        )
        return data["configuration"]["general"]

    def get_plugin_settings(self, plugin_id):
        """This plugin's saved settings - {} if nothing has been saved yet. runPluginTask
        only passes a task's own defaultArgs, so the plugin fetches its settings itself."""
        return self.stash.find_plugin_config(plugin_id)

    def find_tag(self, name):
        """Exact-name match only. stashapi's find_tag also matches aliases, which could
        pick up an unrelated user tag."""
        data = self.stash.call_GQL(
            """
query MissingAssetsFindTag($filter: String!) {
  findTags(tag_filter: { name: { value: $filter, modifier: EQUALS } }) {
    tags { id name }
  }
}""",
            {"filter": name},
        )
        for tag in data.get("findTags", {}).get("tags", []):
            if tag["name"] == name:
                return tag
        return None

    def create_tag(self, name, description="", parent_ids=None):
        tag_input = {"name": name, "description": description}
        if parent_ids:
            tag_input["parent_ids"] = parent_ids
        return self.stash.create_tag(tag_input)

    def destroy_tag(self, tag_id):
        self.stash.destroy_tag(tag_id)

    def count_scenes_missing(self, field):
        """A quick count for a native is_missing field (cover/phash) - these are real
        database columns/rows, so the database itself can answer this without walking every
        scene, unlike the file-based checks this plugin otherwise has to do."""
        data = self.stash.call_GQL(
            """
query MissingAssetsCount($isMissing: String) {
  findScenes(scene_filter: { is_missing: $isMissing }, filter: { per_page: 0 }) {
    count
  }
}""",
            {"isMissing": field},
        )
        return data["findScenes"]["count"]

    def find_scenes_missing_page(self, field, page, per_page):
        """One page of {id, title} for a native is_missing field (cover/phash)."""
        data = self.stash.call_GQL(
            """
query MissingAssetsMissingPage($isMissing: String, $page: Int!, $perPage: Int!) {
  findScenes(
    scene_filter: { is_missing: $isMissing }
    filter: { page: $page, per_page: $perPage, sort: "id", direction: ASC }
  ) {
    scenes { id title }
  }
}""",
            {"isMissing": field, "page": page, "perPage": per_page},
        )
        return data["findScenes"]["scenes"]

    def find_scenes_page(self, page, per_page):
        """One page of every scene's id/title/files/fingerprints plus its markers'
        id/seconds - everything needed to compute (and check the existence of) its generated
        sprite, scene preview, and per-marker preview files on disk. Scene.checksum/.oshash
        no longer exist on the GraphQL schema, so the hash is read off a file's fingerprints.
        There's no primary_file_id on Scene either, so files[0] stands in for it."""
        data = self.stash.call_GQL(
            """
query MissingAssetsScenesPage($page: Int!, $perPage: Int!) {
  findScenes(filter: { page: $page, per_page: $perPage, sort: "id", direction: ASC }) {
    count
    scenes {
      id
      title
      files { id fingerprints { type value } }
      scene_markers { id seconds }
    }
  }
}""",
            {"page": page, "perPage": per_page},
        )
        return data["findScenes"]

    def find_scene_ids_with_tag(self, tag_id):
        """Every scene id currently carrying tag_id - the "should remove" side of keeping a
        tag's membership in sync with a fresh scan."""
        data = self.stash.call_GQL(
            """
query MissingAssetsScenesWithTag($tagId: ID!) {
  findScenes(
    scene_filter: { tags: { modifier: INCLUDES, value: [$tagId] } }
    filter: { per_page: -1 }
  ) {
    scenes { id }
  }
}""",
            {"tagId": tag_id},
        )
        return {s["id"] for s in data["findScenes"]["scenes"]}

    def bulk_set_tag(self, scene_ids, tag_id, mode, chunk_size=500):
        """Adds or removes tag_id on every id in scene_ids via bulkSceneUpdate - a handful
        of calls regardless of library size. Chunked so a very large id list doesn't go
        into a single pathologically large request."""
        scene_ids = list(scene_ids)
        for i in range(0, len(scene_ids), chunk_size):
            chunk = scene_ids[i : i + chunk_size]
            self.stash.update_scenes({"ids": chunk, "tag_ids": {"mode": mode, "ids": [tag_id]}})


def enabled_categories(stash):
    """Which result keys are actually enabled, per this plugin's own settings (Settings ->
    Plugins -> Missing Assets) - a category is enabled unless its own "disable" setting has
    been explicitly checked, so a fresh install (nothing saved yet) behaves exactly like
    before this was configurable at all."""
    settings = stash.get_plugin_settings(PLUGIN_ID)
    return {key for key, _, _, disable_key in CHILD_TAGS if not settings.get(disable_key, False)}


# ---------------------------------------------------------------------------
# Hash / generated-path helpers
# ---------------------------------------------------------------------------


def primary_file(scene):
    """The scene's primary VideoFile dict, or None if it has no files at all. There's no
    primary_file_id on Scene (despite being in the raw .graphql schema source - that part of
    it is stale, no resolver actually backs it), so files[0] is the closest available
    stand-in - the same file a single-file scene (the overwhelming majority) would resolve
    to either way."""
    files = scene.get("files") or []
    return files[0] if files else None


def scene_hash(scene, algorithm):
    """The hash a generated file for this scene would be named after - same hash Stash
    itself uses (models.Scene.GetHash): the primary file's checksum (MD5) or oshash
    fingerprint, depending on the server's own videoFileNamingAlgorithm setting. None if
    that scene has no file, or no fingerprint of the relevant type at all."""
    f = primary_file(scene)
    if not f:
        return None
    fp_type = "md5" if algorithm == "MD5" else "oshash"
    for fp in f.get("fingerprints") or []:
        if fp["type"] == fp_type:
            return fp["value"]
    return None


def sprite_path(generated_path, h):
    return os.path.join(generated_path, "vtt", f"{h}_sprite.jpg")


def preview_path(generated_path, h):
    return os.path.join(generated_path, "screenshots", f"{h}.mp4")


def marker_screenshot_path(generated_path, h, seconds):
    # int(), not round() - this truncates toward zero, same as Stash's own marker generator
    # (internal/manager/task_generate_markers.go: `seconds := int(sceneMarker.Seconds)`), so
    # e.g. a marker at 12.9s is looked for at "12.jpg", not "13.jpg".
    return os.path.join(generated_path, "markers", h, f"{int(seconds)}.jpg")


def _entry(scene):
    return {"id": scene["id"], "title": scene.get("title") or ""}


# ---------------------------------------------------------------------------
# The scan itself
# ---------------------------------------------------------------------------


def _collect_missing_pages(stash, field, total_count, page_size=PAGE_SIZE):
    """Every {id, title} for a native is_missing field (cover/phash) - these are real
    database columns/rows, so the database already knows the full list; no need to walk
    every scene to find them, unlike the file-based checks below."""
    if total_count <= 0:
        return []
    results = []
    page = 1
    while True:
        scenes = stash.find_scenes_missing_page(field, page, page_size)
        if not scenes:
            break
        results.extend(scenes)
        if len(scenes) < page_size:
            break
        page += 1
    return results


def scan(stash, page_size=PAGE_SIZE, enabled=None):
    """Walks the whole library once, cross-referencing the database against what's actually
    on disk in the generated-content folder, for everything that isn't itself tracked in the
    database (sprite/scene-preview/marker-preview files are plain generated files - Stash
    doesn't record whether they exist, only builds a URL for them unconditionally, so the
    only way to know is to check the filesystem directly). Cover and phash *are* tracked in
    the database (scenes.cover_blob, the fingerprints table), so those two use Stash's own
    native is_missing filter instead of a file check - faster, and the authoritative source.

    enabled, if given, is the set of result keys to actually check (see enabled_categories) -
    everything else comes back as an empty list, and the per-scene file checks (and even the
    hash lookup itself) are skipped entirely once every file-based category is disabled, not
    just left to run and be discarded."""
    if enabled is None:
        enabled = {key for key, *_ in CHILD_TAGS}

    config = stash.get_configuration()
    generated_path = config.get("generatedPath") or ""
    algorithm = config.get("videoFileNamingAlgorithm") or "OSHASH"

    missing_cover = (
        _collect_missing_pages(stash, "cover", stash.count_scenes_missing("cover"), page_size)
        if "missingCover" in enabled
        else []
    )
    missing_phash = (
        _collect_missing_pages(stash, "phash", stash.count_scenes_missing("phash"), page_size)
        if "missingPhash" in enabled
        else []
    )

    missing_sprite = []
    missing_preview = []
    missing_marker_preview = []
    no_markers = []
    no_fingerprint = []

    file_based_enabled = enabled & {
        "missingSprite",
        "missingPreview",
        "missingMarkerPreview",
        "noMarkers",
        "noFingerprint",
    }

    page = 1
    total = None
    scanned = 0
    while True:
        result = stash.find_scenes_page(page, page_size)
        if total is None:
            total = result["count"]
        scenes = result["scenes"]
        if not scenes:
            break

        for scene in scenes:
            scanned += 1
            log.progress(scanned / total if total else 1)

            if not file_based_enabled:
                continue

            h = scene_hash(scene, algorithm)
            if not h:
                if "noFingerprint" in enabled:
                    no_fingerprint.append(_entry(scene))
                continue

            if "missingSprite" in enabled and not os.path.isfile(sprite_path(generated_path, h)):
                missing_sprite.append(_entry(scene))
            if "missingPreview" in enabled and not os.path.isfile(preview_path(generated_path, h)):
                missing_preview.append(_entry(scene))

            markers = scene.get("scene_markers") or []
            if not markers:
                if "noMarkers" in enabled:
                    no_markers.append(_entry(scene))
                continue
            if "missingMarkerPreview" in enabled:
                for marker in markers:
                    if not os.path.isfile(marker_screenshot_path(generated_path, h, marker["seconds"])):
                        missing_marker_preview.append(
                            {
                                "sceneId": scene["id"],
                                "sceneTitle": scene.get("title") or "",
                                "markerId": marker["id"],
                                "seconds": marker["seconds"],
                            }
                        )

        if len(scenes) < page_size:
            break
        page += 1

    log.progress(1)
    log.info(
        f"Scanned {scanned} scene(s). Missing: cover={len(missing_cover)} phash={len(missing_phash)} "
        f"sprite={len(missing_sprite)} preview={len(missing_preview)} "
        f"marker preview={len(missing_marker_preview)} no markers={len(no_markers)} "
        f"no fingerprint={len(no_fingerprint)}"
    )

    return {
        "totalScanned": scanned,
        "missingCover": missing_cover,
        "missingPhash": missing_phash,
        "missingSprite": missing_sprite,
        "missingPreview": missing_preview,
        "missingMarkerPreview": missing_marker_preview,
        "noMarkers": no_markers,
        "noFingerprint": no_fingerprint,
    }


# ---------------------------------------------------------------------------
# Tag tasks
# ---------------------------------------------------------------------------


def ensure_tags(stash):
    """Finds or creates the "Missing Assets" parent tag and its 7 children, and returns
    {result key: tag id}. Safe to call every time (scan_and_tag does, so tags always exist
    even if "Create Tags" was never run on its own first) - a tag that already exists is
    left exactly as it is, never recreated or duplicated."""
    parent = stash.find_tag(PARENT_TAG_NAME)
    if parent is None:
        parent = stash.create_tag(PARENT_TAG_NAME, PARENT_TAG_DESCRIPTION)
        log.info(f"Created parent tag '{PARENT_TAG_NAME}' (ID: {parent['id']})")
    else:
        log.info(f"Parent tag already exists: '{PARENT_TAG_NAME}' (ID: {parent['id']})")

    tag_ids = {}
    for key, name, description, _ in CHILD_TAGS:
        tag = stash.find_tag(name)
        if tag is None:
            tag = stash.create_tag(name, description, parent_ids=[parent["id"]])
            log.info(f"Created tag '{name}' (ID: {tag['id']})")
        else:
            log.info(f"Tag already exists: '{name}' (ID: {tag['id']})")
        tag_ids[key] = tag["id"]
    return tag_ids


def scan_and_tag(stash):
    """Scans the library, then brings each *enabled* child tag's membership exactly in line
    with what's actually missing right now - adding it to scenes newly found, and taking it
    back off scenes that no longer qualify (e.g. a preview that's since been generated), so
    re-running this after fixing some of them keeps the tags accurate instead of just
    accumulating. A disabled category (Settings -> Plugins -> Missing Assets) is skipped
    entirely - not scanned, and its tag's existing membership is left exactly as it is rather
    than being torn down."""
    enabled = enabled_categories(stash)
    tag_ids = ensure_tags(stash)
    found = scan(stash, enabled=enabled)

    category_scene_ids = {
        "missingCover": {e["id"] for e in found["missingCover"]},
        "missingPhash": {e["id"] for e in found["missingPhash"]},
        "missingSprite": {e["id"] for e in found["missingSprite"]},
        "missingPreview": {e["id"] for e in found["missingPreview"]},
        "missingMarkerPreview": {m["sceneId"] for m in found["missingMarkerPreview"]},
        "noMarkers": {e["id"] for e in found["noMarkers"]},
        "noFingerprint": {e["id"] for e in found["noFingerprint"]},
    }

    for key, name, _, _ in CHILD_TAGS:
        if key not in enabled:
            log.info(f"'{name}': tracking disabled - skipped (existing tags left as-is).")
            continue

        tag_id = tag_ids[key]
        should_have = category_scene_ids[key]
        currently_tagged = stash.find_scene_ids_with_tag(tag_id)

        to_add = should_have - currently_tagged
        to_remove = currently_tagged - should_have

        if to_add:
            stash.bulk_set_tag(sorted(to_add, key=int), tag_id, "ADD")
        if to_remove:
            stash.bulk_set_tag(sorted(to_remove, key=int), tag_id, "REMOVE")

        log.info(
            f"'{name}': {len(should_have)} scene(s) tagged (+{len(to_add)} / -{len(to_remove)})."
        )

    log.info(f"Done. Scanned {found['totalScanned']} scene(s).")


def remove_tags(stash):
    """Removes every tag this plugin created (untagging every scene first), and the parent
    tag too - leaves anything else in the library completely alone."""
    for key, name, _, _ in CHILD_TAGS:
        tag = stash.find_tag(name)
        if tag is None:
            log.info(f"Tag '{name}' doesn't exist - nothing to remove.")
            continue
        tagged = stash.find_scene_ids_with_tag(tag["id"])
        if tagged:
            stash.bulk_set_tag(sorted(tagged, key=int), tag["id"], "REMOVE")
        stash.destroy_tag(tag["id"])
        log.info(f"Removed tag '{name}' (untagged {len(tagged)} scene(s)).")

    parent = stash.find_tag(PARENT_TAG_NAME)
    if parent is None:
        log.info(f"Tag '{PARENT_TAG_NAME}' doesn't exist - nothing to remove.")
        return
    stash.destroy_tag(parent["id"])
    log.info(f"Removed parent tag '{PARENT_TAG_NAME}'.")


def main():
    json_input = json.loads(sys.stdin.read())
    mode = (json_input.get("args") or {}).get("mode", "scan_and_tag")
    stash = MissingAssetsAPI(StashInterface(json_input["server_connection"]))

    try:
        if mode == "create_tags":
            ensure_tags(stash)
        elif mode == "remove_tags":
            remove_tags(stash)
        elif mode == "scan_and_tag":
            scan_and_tag(stash)
        else:
            log.exit(err=f"unknown mode: {mode}")
    except Exception as e:
        log.error(f"Task failed: {e}")
        log.exit(err=str(e))

    log.exit("ok")


if __name__ == "__main__":
    main()
