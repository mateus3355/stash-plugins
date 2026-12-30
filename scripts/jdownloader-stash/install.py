#!/usr/bin/env python3
"""Install the Stash scripts into JDownloader's Event Scripter config.

Run on the homelab VM with JDownloader STOPPED (JD overwrites its config on exit):
  STASH_API_KEY=... sudo -E python3 install.py <scripts-dir> <jd-config-dir>
Replaces any existing scripts whose name starts with "Stash:"; backs up the file first.
"""
import json, os, shutil, sys, time

src, cfgdir = sys.argv[1], sys.argv[2]
key = os.environ["STASH_API_KEY"]
path = os.path.join(cfgdir, "cfg", "org.jdownloader.extensions.eventscripter.EventScripterExtension.scripts.json")
read = lambda f: open(os.path.join(src, f)).read()
common = read("common.js").replace("__STASH_API_KEY__", key)

new = [
    ("Stash: Toggle Stash", "DOWNLOAD_TABLE_CONTEXT_MENU_BUTTON", common + "\n" + read("toggle-downloadlist.js")),
    ("Stash: Toggle Stash (LinkGrabber)", "LINKGRABBER_TABLE_CONTEXT_MENU_BUTTON", common + "\n" + read("toggle-linkgrabber.js")),
    ("Stash: send finished package", "ON_PACKAGE_FINISHED", common + "\n" + read("on-package-finished.js")),
    ("Stash: send extracted archive", "ON_ARCHIVE_EXTRACTED", common + "\n" + read("on-archive-extracted.js")),
]

scripts = json.load(open(path)) if os.path.exists(path) else []
if os.path.exists(path):
    shutil.copy2(path, path + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
scripts = [s for s in scripts if not str(s.get("name", "")).startswith("Stash:")]
base = int(time.time() * 1000)
for i, (name, trigger, code) in enumerate(new):
    scripts.append({"eventTrigger": trigger, "eventTriggerSettings": {}, "id": base + i,
                    "name": name, "script": code, "enabled": True})
json.dump(scripts, open(path, "w"))
print("installed %d scripts into %s" % (len(new), path))
