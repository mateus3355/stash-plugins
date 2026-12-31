# Missing Assets

Tags scenes that are missing a generated asset under a **Missing Assets** parent tag,
with one child tag per missing-asset type. Task-only: no nav item or custom page.

## Requirements

- `stashapp-tools` (stashapi) in the Python environment Stash runs plugins with (`requirements.txt`).
  If the CommunityScripts **PythonDepManager** plugin can be imported, it installs it automatically.
- Runs on the Stash server itself, because it reads the generated-content folder directly.

## Installation

Add the source `https://mateus3355.github.io/stash-plugins/main/index.yml` in
Settings → Plugins → Available Plugins, then install "Missing Assets".

## Usage

Run the tasks from Settings → Tasks → Plugin Tasks. Then browse, select and bulk-generate
from the Tags page, or from the Scenes page filtered by tag. This plugin only finds and labels
scenes; it doesn't generate anything itself.

Child tags:

| Tag | Meaning |
|---|---|
| Missing Cover | No cover image set for the scene. |
| Missing Phash | No perceptual hash fingerprint, so duplicate detection can't compare the scene. |
| Missing Sprite | The hover-scrub thumbnail sprite hasn't been generated. |
| Missing Scene Preview | The scene's hover-preview video hasn't been generated. |
| Missing Marker Preview | At least one marker is missing its preview video, image or screenshot. |
| No Markers | The scene has no markers at all. |
| No Fingerprint | No checksum/oshash of the server's naming algorithm, so sprite, preview and marker preview can't be looked up on disk. |

## Settings

Every type is tracked by default. Each **Disable &lt;type&gt;** checkbox stops **Scan and Tag**
from scanning and syncing that type. Disabling doesn't untag or delete anything: the type's
existing tag and its scenes are left as they are. Re-enabling picks the type up again on the
next scan. The boxes render unchecked by default; that is Stash's settings UI for unset values,
not the plugin turning anything off.

| Setting | Type | Default | Description |
|---|---|---|---|
| `disableCover` | BOOLEAN | off | Stop tracking Missing Cover. |
| `disablePhash` | BOOLEAN | off | Stop tracking Missing Phash. |
| `disableSprite` | BOOLEAN | off | Stop tracking Missing Sprite. |
| `disablePreview` | BOOLEAN | off | Stop tracking Missing Scene Preview. |
| `disableMarkerPreview` | BOOLEAN | off | Stop tracking Missing Marker Preview. |
| `disableNoMarkers` | BOOLEAN | off | Stop tracking No Markers. |
| `disableNoFingerprint` | BOOLEAN | off | Stop tracking No Fingerprint. |

## Tasks

- **Scan and Tag** scans every scene and tags each one under the matching child tag. It creates
  the tags first if needed. Re-running keeps membership in sync: a scene that no longer
  qualifies (for example, its preview was generated since) gets the tag removed.
- **Create Tags** creates the parent and child tags without scanning.
- **Remove Tags** untags every scene, then deletes every tag this plugin created, including
  the parent. Nothing else is touched.

## How it works

- **Cover and phash** come from the database, through Stash's native `is_missing` scene filter.
  Both are real columns/rows, so no scene walk is needed.
- **Sprites, scene previews and marker previews** are plain generated files that Stash doesn't
  track, so the plugin checks the filesystem directly. Stash's generator names them after the
  primary file's hash: MD5 or oshash, per Settings → Library → Generated file naming. The plugin
  builds the same paths:
  - `<generatedPath>/vtt/<hash>_sprite.jpg`
  - `<generatedPath>/screenshots/<hash>.mp4`
  - `<generatedPath>/markers/<hash>/<seconds>.jpg`, with seconds truncated like Stash's own generator does
- **Tagging is done in bulk** (`bulkSceneUpdate`): a handful of calls regardless of library size.
- Runs as a tracked background job. Progress and the summary go to Settings → Logs.
