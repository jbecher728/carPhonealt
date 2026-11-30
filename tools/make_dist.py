#!/usr/bin/env python3
"""Make the download zips in dist/.

    python tools/make_dist.py                      # add-ons + builder zip
    python tools/make_dist.py V4_software.zip      # ...and the full SD card zip

dist/carPhonealt_addons_builder.zip  - add-ons, patches, tools, docs, tests (no stock files)
dist/CarPhone_V4_CELL_full_SD.zip    - complete SD card, built by tools/build_firmware.py
"""
import os
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
ADDON_PATHS = ["README.md", "NOTICE.md", "CHANGELOG.md", ".gitignore",
               "addons", "patches", "tools", "docs", "tests"]
PREFIX = "carPhonealt-addons-builder"


def addons_zip():
    out = os.path.join(DIST, "carPhonealt_addons_builder.zip")
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in ADDON_PATHS:
            full = os.path.join(ROOT, p)
            if os.path.isfile(full):
                z.write(full, PREFIX + "/" + p)
                n += 1
                continue
            for dirpath, dirs, files in os.walk(full):
                dirs[:] = sorted(d for d in dirs if d != "__pycache__")
                for fn in sorted(files):
                    if fn.endswith((".pyc", ".mpy")):
                        continue
                    f = os.path.join(dirpath, fn)
                    z.write(f, PREFIX + "/" + os.path.relpath(f, ROOT).replace(os.sep, "/"))
                    n += 1
    print("wrote", out, "(%d files)" % n)


def full_zip(stock):
    out = os.path.join(DIST, "CarPhone_V4_CELL_full_SD.zip")
    subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "build_firmware.py"), stock,
                           "--dir", os.path.join(ROOT, "firmware", "SD_card"), "--out", out])


if __name__ == "__main__":
    os.makedirs(DIST, exist_ok=True)
    addons_zip()
    if len(sys.argv) > 1:
        full_zip(sys.argv[1])
