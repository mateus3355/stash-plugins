#!/usr/bin/env python3
"""One-off: rewrite JDownloader paths /output/... -> /mnt/... after changing the bind mount
from /mnt:/output to /mnt:/mnt. Run with JD STOPPED:  sudo python3 migrate-output-to-mnt.py <jd-config-dir>
Backs up every file it changes (*.bak-output). Only the newest downloadList/linkcollector zip is rewritten."""
import glob, os, re, shutil, sys, zipfile
root = sys.argv[1]
PAT = re.compile(r'(?<=")/output(?=[/"])')
def fix_text(s): return PAT.subn("/mnt", s)
changed = 0
for f in glob.glob(os.path.join(root, "cfg", "**", "*.json"), recursive=True):
    s = open(f, encoding="utf-8").read(); n, k = fix_text(s)
    if k:
        shutil.copy2(f, f + ".bak-output"); open(f, "w", encoding="utf-8").write(n)
        print("%3d  %s" % (k, os.path.relpath(f, root))); changed += 1
for prefix in ("downloadList", "linkcollector"):
    zs = sorted(glob.glob(os.path.join(root, "cfg", prefix + "*.zip")),
                key=lambda p: int(re.search(r"(\d+)\.zip$", p).group(1)))
    if not zs: continue
    z = zs[-1]; zin = zipfile.ZipFile(z); total = 0; items = []
    for info in zin.infolist():
        data = zin.read(info)
        try:
            t, k = fix_text(data.decode("utf-8")); data = t.encode("utf-8"); total += k
        except UnicodeDecodeError: pass
        items.append((info, data))
    zin.close()
    if total:
        shutil.copy2(z, z + ".bak-output")
        with zipfile.ZipFile(z + ".tmp", "w", zipfile.ZIP_DEFLATED) as zout:
            for info, data in items: zout.writestr(info, data)
        os.replace(z + ".tmp", z); print("%3d  %s" % (total, os.path.relpath(z, root))); changed += 1
print("files changed:", changed)
