# Markdown Details

Replaces the plain details/description textarea with a rich-text editor
([Quill](https://quilljs.com/) 2), and renders the stored HTML on detail pages.

## Requirements
- Network access to `cdn.jsdelivr.net`. Quill 2.0.3 is loaded from the CDN, and Stash allows
  external plugin URLs in its CSP automatically.

## Installation
Add the source `https://mateus3355.github.io/stash-plugins/main/index.yml` in
Settings → Plugins → Available Plugins, then install "Markdown Details".

## Usage
- **Edit mode:** the details field becomes a Quill editor on Scene, Performer, Studio,
  Gallery and Image pages, as do the description (Tag) and synopsis (Group) fields. The toolbar has
  bold/italic/underline/strike, quote, code block, lists, indent, link and clear formatting.
  - Content is saved as HTML in the normal field.
  - Bare URLs, typed or pasted, become links automatically.
- **View mode:** fields whose content is HTML are rendered as HTML. Plain-text fields stay as they are,
  but bare URLs become clickable links that open in a new tab.
- The Edit/Delete buttons are shown above the details, using CSS order only.

Rendered HTML is not sanitised, so only use it with details you trust (scraped details are inserted as-is).

## Settings
None.
