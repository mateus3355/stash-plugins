# StashDB Query Tool

Adds a button to the Stash toolbar, next to Stats/Settings/Help. It opens a standalone GraphQL
query tool for browsing and searching any stash-box instance (StashDB, PMVStash, FansDB, ...).

## Requirements
- None. To pick endpoints automatically, configure them in
  Settings → Metadata Providers → Stash-box Endpoints.

## Installation
Add the source `https://mateus3355.github.io/stash-plugins/main/index.yml` in
Settings → Plugins → Available Plugins, then install "StashDB Query Tool".

## Usage
Click the database icon in the toolbar. The tool opens in a new tab.
- Pick one of the stash-box endpoints configured in this Stash instance. Its URL and API key
  are loaded from Stash.
- Or choose "Manual / Custom" and enter an endpoint and API key yourself.
  These are remembered in the browser's `localStorage`.

Files:
- `stashBoxQuery.js`: adds the toolbar button (`MainNavBar.UtilityItems` patch).
- `stashdb-query-tool.html`: the tool itself, served as a plugin asset at
  `<stash>/plugin/stashBoxQuery/assets/stashdb-query-tool.html`.

## Settings
None.
