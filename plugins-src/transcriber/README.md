# Transcriber build

`plugins/transcriber/transcriber.js` (the UI file Stash actually loads, per
`plugins/transcriber/transcriber.yml`) is a compiled bundle, not hand-written. This
directory is its source.

Most of this is plain `react-bootstrap` primitives, same as before. The one
exception is the folder/language picker, which uses Stash's own real
`FolderSelect` (`src/components/Shared/FolderSelect/FolderSelect` - same
component Scan/Clean task dialogs use, and the same one Subtitle Markers'
own picker uses), so there is a `src/*` alias and `@apollo/client`/
`react-intl` externals after all (FolderSelect's `useDirectory` is an Apollo
query; it also calls `useIntl()`). The bundle is still much smaller than
Folder Browser/Subtitle Markers since nothing else here pulls in Stash's
generated GraphQL types/TagSelect/etc.

`plugins/transcriber/plugin.py` (the server-side script Stash actually runs) is plain,
hand-written Python - nothing here builds it.

## Layout

Paths: this directory is `plugins-src/transcriber/`. The build writes the bundle to
`plugins/transcriber/transcriber.js` (committed - the deploy only zips `plugins/`), and the
tests live in `tests/transcriber/`. `src/*` imports resolve against the Stash UI source
given by the `STASH_SRC` env var (default: the sibling checkout
`../../../stash/ui/v2.5`, i.e. `stash/` next to this repo); `tsconfig.json`'s
`baseUrl` points at the same default (tsc can't read env vars - edit it if your
checkout lives elsewhere). Build against the source your Stash instance actually
runs (for this server: the `mateus3355/stash` fork, branch
`wip/devcontainer-2026-12-20`).

## Rebuilding the UI

```sh
yarn install
yarn typecheck   # tsc --noEmit - catches real type errors; vite build itself doesn't type-check
yarn build        # vite build, then copies dist/transcriber.js over plugins/transcriber/transcriber.js
yarn test          # exercises the deployed plugins/transcriber/transcriber.js in jsdom against real
                    # react-bootstrap/react-router-dom (not simplified stubs), then runs the
                    # Python unit tests for plugin.py
```

## Testing the Python side alone

```sh
python3 -m unittest discover -s ../../tests/transcriber -p 'test_*.py'
```

Tests `plugin.py`'s own logic (reading/summarizing state files, the
start/stop/restart dispatch, the JSON-RPC output envelope) with a fake
`run()` (the `subprocess.run` call) and a temp state directory - no real
systemd, no real `sudo`, no network calls.

## Known issues

- Vite's class-field helper (`var `Us`, `Bs`, `ee``) is emitted *before* the bundle's IIFE, so
  three short `var`s land in the page's global scope. Other bundles emit the same
  (semantically identical) helpers under other names, so nothing breaks today, but a
  collision with another plugin's global is possible. Fix when next rebuilding, e.g. by
  wrapping the output in a function via a rollup `banner`/`footer`.
