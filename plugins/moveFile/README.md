# Move File

A frontend for Stash's `moveFiles` mutation, which has existed in the backend since
[#3557](https://github.com/stashapp/stash/pull/3557) but has no UI of its own in core Stash.

## Requirements

- **CommunityScriptsUILibrary** (from the CommunityScripts source), for reading settings.
- Python side: `stashapp-tools` (stashapi) in the Python environment Stash runs plugins with
  (`requirements.txt`). If the CommunityScripts **PythonDepManager** plugin can be imported,
  it installs it automatically.

## Installation

Add the source `https://mateus3355.github.io/stash-plugins/main/index.yml` in
Settings → Plugins → Available Plugins, then install "Move File".

## Usage

- A **Move File** button on a scene's File Info tab moves that scene's file.
- A **Move N Files…** item in the scene list's `...` bulk-operations dropdown appears whenever
  scenes are selected. It moves every selected scene's file(s) to one destination folder.

Both open the same dialog. It uses Stash's own folder browser (`FolderSelect`, the component
behind the native "Select folders" dialog) and then calls `moveFiles`. That moves the file(s)
on disk **and** updates the database in one transaction, so no rescan is needed. On success it
can also queue an **Auto Tag** job for the destination folder, and delete source folders left
empty (see Settings).

## Small vs. large moves

- **Small selections** (at or below the **Background Task Threshold** setting,
  default 20) call `moveFiles` directly from the browser, then refetch the page's
  active queries in place, without a full reload.
- **Large selections** instead call `runPluginTask` with the file ids and
  destination baked into its `args_map` (no fixed task definition needed - Stash
  runs the plugin with exactly those arguments), so the move happens as a job in
  the **Task Queue** instead of holding the browser on a long request. You'll see
  a confirmation and can check progress/logs there.

The Python side (`moveFile.py`) also chunks large batches into groups of 50 before
calling `moveFiles` - the mutation runs as a single database transaction, so one
bad file (e.g. a name collision at the destination) would otherwise roll back the
entire batch; chunking means it only takes out its own chunk, and the log says
which one failed.

## Settings

| Setting | Type | Default | Description |
|---|---|---|---|
| `taskThreshold` | NUMBER | 20 | Moves of more files than this run as a background task. |
| `autoTagAfterMove` | BOOLEAN | on | Queue Auto Tag for the destination folder after a successful move. |
| `deleteEmptySourceFolders` | BOOLEAN | on | Delete source folders left completely empty on disk. |

"Default" is the value used while a setting is unset. Stash's settings page shows unset
checkboxes as unchecked.

**Auto Tag After Move** sends `paths: [destination]` together with `performers/studios/tags: ["*"]`.
Those lists are match *criteria*, and an omitted list means "match nothing", which is also why
the native Auto Tag button always sends the wildcards. A direct move queues the job right after
`moveFiles` succeeds; a failure there is only logged, since the move already happened. A
background move queues it from `moveFile.py` once its batches finish. Either way it only fires
if at least one file moved.

**Delete Empty Source Folders.** The browser can't touch the filesystem, so a direct move runs
the check through `runPluginOperation`, and a background move runs it as the last step of its job.
Safety rules:

- "Empty" means a real `os.listdir()` finds nothing. Folders holding files Stash never scanned
  (subtitles, `.nfo`, ...) are kept.
- A configured library path is **never** deleted.
- Deletion uses `os.rmdir()`, which only succeeds on a truly empty directory.
- Only the immediate source folders are checked; it doesn't cascade to parents.

## Notes / current limitations

- Scoped to **scenes** only for now - the bulk dropdown item targets the main
  Scenes list specifically. The same approach could be extended to Images/
  Galleries if wanted.
- The destination folder field is Stash's own `FolderSelect` component when it's
  available (browses real directories server-side, seeded with your configured
  library paths as starting suggestions) - it falls back to a plain text field
  only if that component hasn't been loaded by the main app yet in this session.
  Either way, `moveFiles` itself validates the path is within a library path and
  the dialog shows the error if it isn't.
- For a single scene, the current folder is pre-filled as the default so an
  in-place rename-of-folder-only isn't necessary just to see where the file
  currently lives.
- The single-scene button hooks `SceneFileInfoPanel` directly via
  `PluginApi.patch.after(...)` - it's a real `PatchComponent`, and its props
  already carry the scene's file id/path, so no DOM scraping or extra GraphQL
  query is needed. (An earlier version anchored to the "reveal in file manager"
  button instead, which turned out to be a bad choice: that button renders
  nothing at all unless Stash detects it's being accessed via `localhost` -
  meaning it - and Move File's button - would silently vanish on any
  remote/reverse-proxied setup.)
- The bulk dropdown item is injected as a plain DOM node (not a real
  react-bootstrap `Dropdown.Item`), because the scene list's operations menu has
  no official plugin extension point - `otherOperations` is built inline inside
  `FilteredSceneList` and never passed down as a patchable prop. The live
  selection itself *is* exposed as a prop on the `SceneList` component though, so
  that part is captured cleanly via `PluginApi.patch.before("SceneList", ...)`
  rather than scraped from checkboxes in the DOM.
- `FolderSelect` runs its directory browsing through an Apollo query, and this
  plugin's modal is mounted into its own detached `ReactDOM.render` root
  (outside the main app's `<ApolloProvider>`), so it's wrapped in its own
  `ApolloProvider` using the same client instance the app itself uses
  (`PluginApi.utils.StashService.getClient()`). All of the plugin's own GraphQL
  calls go through that client too.
