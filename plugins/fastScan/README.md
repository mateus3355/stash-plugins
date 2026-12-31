# Fast Scan

Adds a **Fast Scan Folder** button to performer and tag pages. It runs Scan, Generate
(covers/sprites/phashes/markers) and Auto Tag on just the folders behind that entity's
content, instead of the whole library.

## Requirements

- Python side (the maintenance task): `stashapp-tools` (stashapi) in the Python environment
  Stash runs plugins with (`requirements.txt`). If the CommunityScripts **PythonDepManager**
  plugin can be imported, it installs it automatically.

## Installation

Add the source `https://mateus3355.github.io/stash-plugins/main/index.yml` in
Settings → Plugins → Available Plugins, then install "Fast Scan".

## Usage

- **Performer page:** the button sits under the details panel (`PerformerDetailsPanel.DetailGroup` patch).
- **Tag page:** the button is added to the details toolbar. Stash has no patchable tag
  component, so this one is DOM-injected on `stash:location`.

On click, the folders are the union of:

- the entity's stored `content_folders` custom field (see the task below), and
- the folders of its 10 most recent scenes, so brand-new content is covered.

Subfolders are collapsed into their parents before the jobs are queued. Every extra path adds
an `OR` to Stash's SQL, and a few dozen paths can overflow SQLite's parser stack.

## Settings

None.

## Tasks

**Update Content Folders** (Settings → Tasks → Plugin Tasks → Fast Scan). For every performer
and tag, it collects the folders of all its scenes, images and galleries, with no sampling. It
stores them as a JSON array in the `content_folders` custom field, because custom fields only
accept scalars.

Run it after large library reorganisations, or schedule it periodically. For example, with
FileMonitor, add `{"task": "fastScan", "taskName": "Update Content Folders", "taskQue": true, ...}`
to `task_scheduler` in `filemonitor_config.py`.

The Python side also has `scan_performers` / `scan_tags` modes. They queue one scan of every
performer's/tag's recent-scene folders and are only reachable via `runPluginOperation` /
`runPluginTask` args; no task or button exposes them.
