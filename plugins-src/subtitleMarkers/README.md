# Subtitle Markers build

`plugins/subtitleMarkers/subtitleMarkers.js` (the UI file Stash actually loads, per
`plugins/subtitleMarkers/subtitleMarkers.yml`) is a compiled bundle, not hand-written. This
directory is its source - modelled on the Folder Browser plugin's own
`build/` (see its README for the fuller rationale on compiling real Stash
components in rather than re-implementing look-alikes).

`plugins/subtitleMarkers/subtitleMarkers.py` (the server-side task that does the actual work) is
plain, hand-written Python - nothing here builds it.

## Layout

Paths: this directory is `plugins-src/subtitleMarkers/`. The build writes the bundle to
`plugins/subtitleMarkers/subtitleMarkers.js` (committed - the deploy only zips `plugins/`), and the
tests live in `tests/subtitleMarkers/`. `src/*` imports resolve against the Stash UI source
given by the `STASH_SRC` env var (default: the sibling checkout
`../../../stash/ui/v2.5`, i.e. `stash/` next to this repo); `tsconfig.json`'s
`baseUrl` points at the same default (tsc can't read env vars - edit it if your
checkout lives elsewhere). Build against the source your Stash instance actually
runs (for this server: the `mateus3355/stash` fork, branch
`wip/devcontainer-2026-12-20`).

## Rebuilding the UI

Requires a local checkout of the Stash monorepo (`ui/v2.5/src` is imported
directly via the `src/*` alias in `vite.config.ts` and `tsconfig.json`).

```sh
yarn install
yarn typecheck   # tsc --noEmit - catches real type errors; vite build itself doesn't type-check
yarn build        # vite build, then copies dist/subtitleMarkers.js over plugins/subtitleMarkers/subtitleMarkers.js
yarn test          # exercises the deployed plugins/subtitleMarkers/subtitleMarkers.js in jsdom against real
                    # react-bootstrap/react-router-dom/@apollo/client/react-select (not
                    # simplified stubs), then runs the Python unit tests for subtitleMarkers.py
```

## Testing the Python side alone

```sh
python3 -m unittest discover -s ../../tests/subtitleMarkers -p 'test_*.py'
```

Only tests `subtitleMarkers.py`'s own logic (parsing, matching, dedup) via a
fake Stash client (`call_GQL`) - no real Stash server or network calls. If
`stashapp-tools` isn't installed, the test stubs `stashapi` itself.

## Known issues

- Vite's class-field helper (`var `LO`, `jO`, `Z``) is emitted *before* the bundle's IIFE, so
  three short `var`s land in the page's global scope. Other bundles emit the same
  (semantically identical) helpers under other names, so nothing breaks today, but a
  collision with another plugin's global is possible. Fix when next rebuilding, e.g. by
  wrapping the output in a function via a rollup `banner`/`footer`.
- The bundle compiles in `SceneQueue.fromSceneIDTimeList` and the `qt=` queue
  parameter, which only exist in the `mateus3355/stash` fork (branch
  `wip/devcontainer-2026-12-20`). Building against stock Stash fails there.
