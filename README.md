# mateus3355 Stash plugins

Personal plugins for [Stash](https://github.com/stashapp/stash).

## Installation

In Stash, open Settings → Plugins → Available Plugins → Add Source and enter:

```
https://mateus3355.github.io/stash-plugins/main/index.yml
```

Several UI plugins need **CommunityScriptsUILibrary**. Install it from the Community (stable)
source: `https://stashapp.github.io/CommunityScripts/stable/index.yml`.
Python plugins need `stashapp-tools` in Stash's Python environment (`pip install stashapp-tools`).

## Plugins

| Plugin | What it does |
|---|---|
| [fastScan](plugins/fastScan) | "Fast Scan" button on performer/tag pages: scan, generate and auto-tag only that entity's folders |
| [filemonitor](plugins/filemonitor) | FileMonitor by David Maisonave: watches library folders and runs scans/tasks (third-party, with local edits) |
| [folderBrowser](plugins/folderBrowser) | "Folders" page to browse the library by folder |
| [markdownDetails](plugins/markdownDetails) | Rich-text editor for the details field |
| [missingAssets](plugins/missingAssets) | Tasks that tag scenes missing covers, phashes, sprites or previews |
| [moveFile](plugins/moveFile) | Move scene files from the file panel or the scene list |
| [spriteThumbs](plugins/spriteThumbs) | Show sprite sheets instead of scene card thumbnails |
| [stashBoxQuery](plugins/stashBoxQuery) | Toolbar button that opens a stash-box GraphQL query tool |
| [stashImage](plugins/stashImage) | Lightbox tweaks: clicks don't change or close the image, and footer links open in a new tab |
| [stashZoom](plugins/stashZoom) | Zoom and pan sliders in the scene player, saved per scene |
| [subtitleMarkers](plugins/subtitleMarkers) | Search subtitles for a phrase and create markers or a timed play queue |
| [textReplace](plugins/textReplace) | Find and replace text in metadata, with preview |
| [transcriber](plugins/transcriber) | Dashboard and control for the Whisper GPU transcription service |

`plugins/sift-console` is a standalone HTML prototype, not a plugin. `scripts/` and
`userscripts/` hold helper scripts that aren't Stash plugins.

## Development

- Conventions every plugin follows: [STANDARD.md](STANDARD.md).
- Bundled React plugins keep their source in `plugins-src/<id>/`; tests are in `tests/<id>/`.
- Pushing to `main` builds the index with `build_site.sh` and publishes it to GitHub Pages
  (`.github/workflows/deploy.yml`).

Docs:
[plugins](https://docs.stashapp.cc/in-app-manual/plugins/) ·
[external plugins](https://docs.stashapp.cc/in-app-manual/plugins/externalplugins/) ·
[embedded plugins](https://docs.stashapp.cc/in-app-manual/plugins/embeddedplugins/) ·
[UI plugin API](https://docs.stashapp.cc/in-app-manual/plugins/uipluginapi/)

## Server notes

Stash runs natively on LXC 108 (`/root/stash-app`, systemd `stash`). See https://docs.stashapp.cc/installation/linux/

```sh
systemctl status stash
journalctl -u stash --since "20 minutes ago" > stash.log

# update the binary
cd /root/stash-app/
systemctl stop stash
curl -L -o stash-linux https://github.com/stashapp/stash/releases/download/v0.31.1/stash-linux
chmod +x stash-linux
systemctl start stash
```

Browser-console helpers:

```js
document.querySelectorAll(".form-check-input").forEach(e => e.click())
document.querySelectorAll(".separator").forEach(e => e.nextElementSibling.querySelector(".form-check-input").click())
```

## License

[AGPL-3.0](LICENCE)
