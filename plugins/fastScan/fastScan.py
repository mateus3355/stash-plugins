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

stash = None

# Custom field key used to persist each performer/tag's known content
# folders. Stored as a JSON-encoded string, because Stash custom fields
# only accept scalar values (not lists) — see update_content_folders().
CONTENT_FOLDERS_FIELD = "content_folders"


def main():
    global stash

    json_input = json.loads(sys.stdin.read())
    mode = (json_input.get("args") or {}).get("mode")
    stash = FastScanAPI(StashInterface(json_input["server_connection"]))

    # scan_performers / scan_tags aren't exposed as tasks or called by fastScan.js;
    # they stay reachable via runPluginOperation / runPluginTask args.
    if mode == "scan_performers":
        scan_all_entity_folders("performer")
    elif mode == "scan_tags":
        scan_all_entity_folders("tag")
    elif mode == "update_content_folders":
        update_content_folders("performer")
        update_content_folders("tag")
    else:
        log.exit(err=f"unknown mode: {mode}")

    log.exit("ok")


# ---------------------------------------------------------------------------
# Folder helpers
# ---------------------------------------------------------------------------

def common_folder(file_paths):
    """Return the deepest common ancestor directory of a list of file paths."""
    # print the file paths for debugging
    log.info(f"Finding common folder for paths: {file_paths}")
    if not file_paths:
        return None
    dirs = [os.path.dirname(p) for p in file_paths]
    if not dirs:
        return None
    common = os.path.commonpath(dirs)
    return common if common else None


# ---------------------------------------------------------------------------
# Bulk entity scan
# ---------------------------------------------------------------------------

def scan_all_entity_folders(entity_type):
    if entity_type == "performer":
        entities = stash.find_all_performers()
        filter_key = "performers"
    else:
        entities = stash.find_all_tags()
        filter_key = "tags"

    total = len(entities)
    log.info(f"Found {total} {entity_type}(s). Collecting folder paths…")

    scan_paths = set()
    skipped = 0

    for j, entity in enumerate(entities):
        log.progress(j / total if total > 0 else 1)

        scene_filter = {filter_key: {"modifier": "INCLUDES", "value": [entity["id"]]}}
        paths = stash.find_scene_paths(scene_filter, limit=10)

        if not paths:
            skipped += 1
            continue

        folder = common_folder(paths)
        if folder:
            scan_paths.add(folder)

    log.progress(1)

    if not scan_paths:
        log.info(f"No scannable folders found for any {entity_type}.")
        return

    log.info(
        f"Triggering scan of {len(scan_paths)} unique folder(s) "
        f"({skipped} {entity_type}(s) had no scenes and were skipped)."
    )

    job_id = stash.metadata_scan(list(scan_paths))
    log.info(f"Scan job queued (job ID: {job_id}).")


# ---------------------------------------------------------------------------
# Content-folders maintenance task
# ---------------------------------------------------------------------------

def update_content_folders(entity_type):
    """Iterates every performer or tag, collects the full set of unique
    folders backing its scenes/images/galleries, and stores that list as
    a custom field ("content_folders") on the entity. Fast Scan (the
    per-entity button) reads this field to know the complete folder set
    for Generate/AutoTag, instead of guessing from a handful of scenes.
    """
    entities = (
        stash.find_all_performers() if entity_type == "performer" else stash.find_all_tags()
    )
    total = len(entities)
    log.info(f"Updating content folders for {total} {entity_type}(s)…")

    updated = 0
    cleared = 0
    for i, entity in enumerate(entities):
        log.progress(i / total if total > 0 else 1)

        folders = stash.find_entity_folders(entity_type, entity["id"])
        stash.set_custom_field(
            entity_type, entity["id"], CONTENT_FOLDERS_FIELD, json.dumps(folders)
        )
        if folders:
            updated += 1
            log.debug(
                f"[{entity_type}] '{entity['name']}': {len(folders)} folder(s)."
            )
        else:
            cleared += 1

    log.progress(1)
    log.info(
        f"Done. {updated} {entity_type}(s) have content folders; "
        f"{cleared} {entity_type}(s) had none (field cleared)."
    )


class FastScanAPI:
    """The plugin-specific GraphQL calls, on top of stashapi's StashInterface."""

    def __init__(self, stash):
        self.stash = stash

    def find_all_performers(self):
        """Every performer, as {id, name}."""
        return self.stash.find_performers(filter={"per_page": -1}, fragment="id name")

    def find_all_tags(self):
        """Every tag, as {id, name}."""
        return self.stash.find_tags(filter={"per_page": -1}, fragment="id name")

    def find_scene_paths(self, scene_filter, limit=10):
        data = self.stash.call_GQL(
            """query FindPaths($sf: SceneFilterType, $f: FindFilterType) {
              findScenes(scene_filter: $sf, filter: $f) {
                scenes { files { path } }
              }
            }""",
            {
                "sf": scene_filter,
                "f": {"per_page": limit, "sort": "date", "direction": "DESC"},
            },
        )
        scenes = data.get("findScenes", {}).get("scenes", [])
        return [f["path"] for s in scenes for f in s.get("files", [])]

    def metadata_scan(self, paths):
        """Scan of just `paths`. Not stashapi's metadata_scan: that one adds the scan
        defaults saved in the UI, and this has always sent the paths alone."""
        data = self.stash.call_GQL(
            """mutation MetadataScan($input: ScanMetadataInput!) {
              metadataScan(input: $input)
            }""",
            {"input": {"paths": paths}},
        )
        return data.get("metadataScan")

    def _entity_filter(self, entity_type, entity_id):
        entity_key = "performers" if entity_type == "performer" else "tags"
        return {entity_key: {"modifier": "INCLUDES", "value": [entity_id]}}

    def find_entity_folders(self, entity_type, entity_id):
        """Returns the sorted list of unique folders containing every scene,
        image, and gallery associated with the given performer or tag.
        Unlike find_scene_paths(), this is unbounded (per_page: -1) — it's
        meant for the periodic maintenance task, not the interactive button.
        """
        entity_filter = self._entity_filter(entity_type, entity_id)
        folders = set()

        scene_data = self.stash.call_GQL(
            """query FastScanEntityScenes($sf: SceneFilterType, $f: FindFilterType) {
              findScenes(scene_filter: $sf, filter: $f) {
                scenes { files { path } }
              }
            }""",
            {"sf": entity_filter, "f": {"per_page": -1}},
        )
        for scene in scene_data.get("findScenes", {}).get("scenes", []):
            for f in scene.get("files", []):
                folders.add(self._parent_folder(f["path"]))

        image_data = self.stash.call_GQL(
            """query FastScanEntityImages($imf: ImageFilterType, $f: FindFilterType) {
              findImages(image_filter: $imf, filter: $f) {
                images {
                  visual_files {
                    ... on ImageFile { path }
                    ... on VideoFile { path }
                  }
                }
              }
            }""",
            {"imf": entity_filter, "f": {"per_page": -1}},
        )
        for image in image_data.get("findImages", {}).get("images", []):
            for f in image.get("visual_files", []):
                if f.get("path"):
                    folders.add(self._parent_folder(f["path"]))

        gallery_data = self.stash.call_GQL(
            """query FastScanEntityGalleries($gf: GalleryFilterType, $f: FindFilterType) {
              findGalleries(gallery_filter: $gf, filter: $f) {
                galleries {
                  folder { path }
                  files { path }
                }
              }
            }""",
            {"gf": entity_filter, "f": {"per_page": -1}},
        )
        for gallery in gallery_data.get("findGalleries", {}).get("galleries", []):
            folder = gallery.get("folder")
            if folder and folder.get("path"):
                folders.add(folder["path"])
            for f in gallery.get("files", []):
                folders.add(self._parent_folder(f["path"]))

        folders.discard(None)
        folders.discard("")
        return self.collapse_to_minimal_folders(folders)

    @staticmethod
    def _parent_folder(path):
        normalised = path.replace("\\", "/")
        slash = normalised.rfind("/")
        return normalised[:slash] if slash > 0 else normalised

    @staticmethod
    def collapse_to_minimal_folders(folders):
        """Drops any folder that's a subdirectory of another folder already
        in the set. Stash matches `paths` with a `LIKE 'folder/%'` prefix,
        so a parent folder already covers every descendant — passing both
        is redundant. More importantly, each extra path adds one more
        nested `OR (...)` to Stash's generated SQL; a few dozen paths is
        enough to blow SQLite's parser stack ("parser stack overflow"), so
        collapsing here isn't just tidiness, it avoids that failure.
        """
        ordered = sorted({f.rstrip("/") for f in folders if f})
        minimal = []
        for folder in ordered:
            if minimal and (folder == minimal[-1] or folder.startswith(minimal[-1] + "/")):
                continue
            minimal.append(folder)
        return minimal

    def set_custom_field(self, entity_type, entity_id, field_name, value):
        """Sets a single custom field (leaving all other custom fields
        untouched) on a performer or tag.
        """
        mutation, id_field = (
            ("performerUpdate", "PerformerUpdateInput")
            if entity_type == "performer"
            else ("tagUpdate", "TagUpdateInput")
        )
        data = self.stash.call_GQL(
            f"""mutation FastScanSetCustomField($input: {id_field}!) {{
              {mutation}(input: $input) {{ id }}
            }}""",
            {
                "input": {
                    "id": entity_id,
                    "custom_fields": {"partial": {field_name: value}},
                }
            },
        )
        return data.get(mutation)


if __name__ == "__main__":
    log.info("Starting fast scan plugin...")
    main()
