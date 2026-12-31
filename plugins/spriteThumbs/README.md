# Sprite Thumbnails

Replaces the screenshot on scene cards with the scene's generated sprite sheet, the
contact sheet used for the scrubber preview. Hovering a card zooms into the frame under the cursor.

## Requirements
- Scenes need a generated sprite: Settings → Tasks → Generate, with "Sprites" enabled.
  Scenes without one keep their normal screenshot.

## Installation
Add the source `https://mateus3355.github.io/stash-plugins/main/index.yml` in
Settings → Plugins → Available Plugins, then install "Sprite Thumbnails".

## Usage
**Off by default.** Toggle it with the "Sprite Thumbnails: Off/On" button in the toolbar
above any scene list. That covers the Scenes page and embedded lists such as a performer's or tag's Scenes tab.
- The choice is stored per browser (`localStorage`).
- It applies immediately to cards already on screen.
- While it is on, the normal animated hover preview is suppressed.

It patches the `SceneCard.Image` component, so it affects every scene card in the UI.

## Settings
No plugin settings. The hover zoom level (default 9x) matches Stash's default 81-frame (9x9)
sprite grid. If you use a different sprite count, override it in custom CSS with
`:root { --sprite-thumb-zoom: <n>; }`.
