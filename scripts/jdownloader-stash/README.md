# JDownloader → Stash hook

JDownloader Event Scripter scripts. When a package finishes (or one of its archives finishes
extracting), JD asks Stash to run **scan → auto tag → generate** on that folder. It uses the
task defaults saved in the Stash UI.

Which packages go to Stash (first match wins, checked on package + link comments):
1. `#nostash` in a comment → no
2. `#stash` in a comment → yes. Type it in the **Comment** field of the "Analyse and Add Links" popup.
3. Otherwise → yes if the save folder contains `/stash/`

Right-click **Toggle Stash** flips the decision by writing `#stash` / `#nostash` into the package comment.
The menu entry must be added once via Menu Manager (see below).
The result is written back to the comment: `#stash [queued 14:02 jobs 12,13,14]` or `#stash [ERROR ...]`.
The folder must be inside a Stash library (`/mnt/mateus/stash/1/...`), otherwise you get an ERROR.

- JD: homelab VM `~/app/homelab/jdownloader`, host `/mnt` bind-mounted at `/mnt` (same paths as Stash)
- Stash: LXC 108 `192.168.2.36:9999`, library `/mnt/mateus/stash/1` (same CIFS share `//192.168.2.11/mateus`)
- Path mapping (identity `/mnt/` → `/mnt/`) is in `common.js`. Downloads outside a Stash library are rejected with an error in the comment.

Install (JD must be stopped, because it overwrites its config on exit):
```
cd ~/app/homelab/jdownloader && docker compose stop jdownloader-2
STASH_API_KEY=... sudo -E python3 install.py <this-dir> ./jdownloader-2
docker compose start jdownloader-2
```
If the "Toggle Stash" entry is missing from the right-click menu, add it in JD:
right-click → Open Menu Manager → select where to put it → Add Action → "EventScripter Trigger" →
set its name to "Toggle Stash" → Save. Do the same in the LinkGrabber tab.
Offline logic test: `node test-logic.js`.
