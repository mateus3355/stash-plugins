# Stash Zoom

Adds zoom and pan controls to the scene player's video filter panel.

## Requirements
- [CommunityScriptsUILibrary](https://github.com/stashapp/CommunityScripts/tree/main/plugins/CommunityScriptsUILibrary)
  (install it from the Community source)

## Installation
Add the source `https://mateus3355.github.io/stash-plugins/main/index.yml` in
Settings → Plugins → Available Plugins, then install "Stash Zoom".

## Usage
Open a scene → **Filters** tab. The plugin adds:
- **X Slider / Y Slider**: pan the video (-200% … 200%). Click the value to reset it.
- A wider **Scale** range (50% … 400%). Click the value to reset it to 100%.
- **Save Zoom / Clear Saved**: store the current X/Y/scale for this scene in the scene's
  `stashZoom` custom field. The values are applied again when the scene is opened.
- **Sticky Player**: keeps the player pinned at the top while you scroll the tabs.
- A preset dropdown, if presets are configured (see Settings).

Keyboard shortcuts (ignored while typing in a text field):

| Keys | Action |
|---|---|
| Shift+A / Shift+D | X offset +1 / -1 |
| Shift+W / Shift+S | Y offset +1 / -1 |
| Shift+Z / Shift+X | scale +1 / -1 |

It also turns off the player's A-B loop when you switch to another scene by any means
(queue, related scenes, browser navigation). Stash itself only does this for its own skip buttons.

## Settings
| Setting | Type | Default | Description |
|---|---|---|---|
| Persist Filters (`persistent`) | STRING | empty | JSON array of presets: `[{"name": "Left", "x": "23%", "y": "0%", "scale": "100%"}]` |
