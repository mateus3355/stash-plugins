# Plugin standard

These rules are based on the [stashapp/CommunityScripts](https://github.com/stashapp/CommunityScripts)
conventions and the official [plugin docs](https://docs.stashapp.cc/in-app-manual/plugins/).
Every plugin in `plugins/` follows them.

General rule: **don't re-implement what Stash or the shared libraries already provide.**
That means `PluginApi`, `CommunityScriptsUILibrary` (csLib) and `stashapi`. Only refactor
code when doing so removes such duplication or fixes a real problem. Behaviour must stay the same.

Third-party or non-plugin code is left as-is: `filemonitor` (FileMonitor by David
Maisonave), `sift-console`, `userscripts/`.

## Layout

```
plugins/<pluginId>/
  <pluginId>.yml          plugin manifest; the file name is the plugin ID
  <pluginId>.js / .css    UI code (or the built bundle for React plugins)
  <pluginId>.py           Python backend entry point
  requirements.txt        Python deps (for manual install / documentation)
  README.md               see the template below
plugins-src/<pluginId>/   source + build config for bundled (React/TS) plugins; never shipped
tests/<pluginId>/         tests; never shipped
```

- The folder name, the yml file name and the `configuration.plugins` key are the same camelCase ID.
- Runtime data (logs, caches, reports) must not be committed. It belongs in `.gitignore`.

## Manifest (`<pluginId>.yml`)

Keys always appear in this order. Omit the ones that don't apply.

```yaml
name: Human Name
# requires: CommunityScriptsUILibrary
description: One line, single-line scalar (build_site.sh greps it).
version: 1.2.0
url: https://github.com/mateus3355/stash-plugins/tree/main/plugins/<pluginId>
ui:
  requires:
    - CommunityScriptsUILibrary
  javascript:
    - <pluginId>.js
  css:
    - <pluginId>.css
settings:
  someSetting:
    displayName: Some Setting
    description: What it does.
    type: BOOLEAN            # BOOLEAN | NUMBER | STRING
exec:
  - python
  - "{pluginDir}/<pluginId>.py"
interface: raw
tasks:
  - name: Do Thing
    description: What the task does.
    defaultArgs:
      mode: doThing
hooks:
  - name: On Scene Update
    description: ...
    triggeredBy:
      - Scene.Update.Post
```

- `version` is SemVer `x.y.z`. Bump it on every user-visible change; `build_site.sh` appends the git hash.
- `# requires:` is a YAML comment read by `build_site.sh`. Stash only resolves it inside
  this repo's index, and dependencies from other sources are silently skipped. So also list the dependency in the README.
- UI plugins that use csLib declare it in **both** `# requires:` and `ui.requires`. The latter controls load order.
- `exec` always uses `python`, which Stash maps to its configured `python_path`.

## UI JavaScript

Model: CommunityScripts `tagCopyPaste` / `stashNotes`.

```js
(function () {
  "use strict";

  const PLUGIN_ID = "myPlugin";
  const DEFAULTS = { enabled: true };
  const { React, patch, libraries, utils, Event } = window.PluginApi;

  async function getSettings() {
    return { ...DEFAULTS, ...(await csLib.getConfiguration(PLUGIN_ID, {})) };
  }

  patch.after("SceneCard.Details", (props, _, result) => result);
  Event.addEventListener("stash:location", (e) => { /* e.detail.data.location.pathname */ });
})();
```

- **No globals.** Everything goes inside one IIFE with `"use strict"`.
- **Settings:** `csLib.getConfiguration(PLUGIN_ID, {})` merged over `DEFAULTS`; write them with `csLib.setConfiguration`.
  Inside React components, `PluginApi.GQL.useConfigurationQuery()` works too.
- **GraphQL:**
  - Use `csLib.callGQL({ query, variables })`. It respects `<base href>` and returns `data`.
  - When GraphQL errors must reach the user, use `utils.StashService.getClient()` with
    `libraries.Apollo.gql`. Apollo throws on errors.
  - Never hand-roll `fetch("/graphql")` helpers, and never read `window.__APOLLO_CLIENT__`.
- **UI integration:** prefer `PluginApi.patch` (`before` / `instead` / `after`), `register.route`
  and `PluginApi.components` / `libraries` (Bootstrap, FontAwesome, ...) over DOM injection.
  Read `PluginApi.components.X` inside the render function, not at load time.
  - Use DOM observation only when no patch point exists. In that case scope it, and use
    `csLib.PathElementListener` / `csLib.waitForElement` instead of custom polling.
- **Page changes:** use `PluginApi.Event` `stash:location`, not URL polling.
- **Event listeners** added on scene/page change must be removed or added once, so they don't pile up.
- Comments are in English and explain *why*, not what.

## Python backend

Model: CommunityScripts `tagScenesWithPerfTags` / `image_date_from_metadata`.

```python
try:  # PythonDepManager (CommunityScripts) if importable, else Stash's Python env
    from PythonDepManager import ensure_import
    ensure_import("stashapi:stashapp-tools>=0.2.58")
except ImportError:
    pass

import json
import sys

import stashapi.log as log
from stashapi.stashapp import StashInterface

PLUGIN_ID = "myPlugin"
DEFAULTS = {"someSetting": False}


def main():
    data = json.loads(sys.stdin.read())
    stash = StashInterface(data["server_connection"])
    settings = {**DEFAULTS, **stash.find_plugin_config(PLUGIN_ID)}
    args = data.get("args") or {}
    mode = args.get("mode")
    if mode == "doThing":
        do_thing(stash, settings)       # log.progress(i / total) in loops
    else:
        log.exit(err=f"unknown mode: {mode}")
    log.exit("ok")


if __name__ == "__main__":
    main()
```

- **Client:** use `stashapi` (pip `stashapp-tools`). No per-plugin `log.py` or `stash_interface.py` copies.
  - Use `stash.call_GQL(query, variables)` for queries stashapi has no helper for.
  - Use `stash.find_*` / `update_*` / `metadata_*` helpers where they exist.
- **Why the try/except:** Stash puts only the plugin's *source* folder (`plugins/<source>/`) on
  `PYTHONPATH`, so `PythonDepManager` (installed under `plugins/community/`) isn't importable from
  this repo's plugins. Its absence must therefore not be fatal. On our server `stashapp-tools` is
  installed in Stash's venv (`python_path`).
- **Logging:** use `stashapi.log` (`log.info`, `log.progress`, ...). Return results with
  `log.exit(output)` / `log.exit(err=...)`, which prints `{"output": ...}` / `{"error": ...}`.
- **Reading input:** use `args.get(...)`, never `args["mode"]` (an operation call may omit it).
- Each plugin keeps a `requirements.txt` listing `stashapp-tools>=0.2.58` and anything else it imports.

## Bundled React plugins

Model: [Valkyr-JS/StashPluginTemplate](https://github.com/Valkyr-JS/StashPluginTemplate) (source separate from output).

- Source, `package.json`, the bundler config and lock files live in `plugins-src/<pluginId>/`.
- The build writes the bundle to `plugins/<pluginId>/<pluginId>.js`, which is committed, because the deploy only zips `plugins/`.
- Build paths come from env vars (e.g. `STASH_SRC`), not hardcoded absolute paths.

## README template

```markdown
# Plugin Name

One-line description.

## Requirements
- Stash vX.Y+; dependencies (e.g. CommunityScriptsUILibrary)

## Installation
Add the source `https://mateus3355.github.io/stash-plugins/main/index.yml` in
Settings → Plugins → Available Plugins, then install "Plugin Name".

## Usage
What it adds to the UI / which tasks to run.

## Settings
| Setting | Type | Default | Description |
|---|---|---|---|

## Tasks / Hooks   (backend plugins only)
```
