#!/usr/bin/env python3
"""Build a ready-to-install CarPhone V4-CELL SD card from the official software.

    python tools/build_firmware.py V4_software.zip
    python tools/build_firmware.py V4_software.zip --out CarPhone_V4_CELL_SD.zip
    python tools/build_firmware.py path/to/extracted/V4_SD  --dir build/SD_card

The input is 80s Engineering's own V4 download (zip or extracted folder). If
you leave it out, the script tries to download it from 80s Engineering.

What it does:
  1. copies the stock SD card (sounds, voices, Update folder)
  2. adds the CarPhone-alt files from addons/Update and addons/T9
  3. applies the recorded edits (patches/*.json) to the stock files they touch
  4. checks every result against the expected SHA-256 and, if mpy-cross is
     installed, compiles every .py file for the CarPhone's Pico 2 (RP2350) as a syntax check
  5. writes a zip whose contents go straight onto the SD card

Needs only Python 3.8+. Optional: pip install mpy-cross
"""
import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = os.path.join(ROOT, "addons")
PATCHES = os.path.join(ROOT, "patches", "stock_v4_2026-11-04.json")
STOCK_URL = "https://cdn.shopify.com/s/files/1/0904/5812/8763/files/V4_software.zip?v=1794849740"


class BuildError(Exception):
    pass


def log(*a):
    print("  ", *a)


def find_sd_root(path):
    """Locate the folder that contains Update/main.py."""
    for dirpath, dirnames, filenames in os.walk(path):
        if os.path.basename(dirpath) == "Update" and "main.py" in filenames:
            return os.path.dirname(dirpath)
    raise BuildError("could not find Update/main.py in " + path)


def get_stock(src, work):
    if src is None:
        log("downloading the official V4 software from 80s Engineering ...")
        data = urllib.request.urlopen(STOCK_URL, timeout=60).read()
        src = os.path.join(work, "V4_software.zip")
        with open(src, "wb") as f:
            f.write(data)
    if os.path.isdir(src):
        return find_sd_root(src)
    if not zipfile.is_zipfile(src):
        raise BuildError(src + " is not a zip file or folder")
    dest = os.path.join(work, "stock")
    with zipfile.ZipFile(src) as z:
        for m in z.infolist():
            name = m.filename
            if name.startswith("/") or ".." in name.replace("\\", "/").split("/"):
                raise BuildError("unsafe path in zip: " + name)
        z.extractall(dest)
    return find_sd_root(dest)


def apply_hunks(text, hunks, fname):
    """Locate every edit in the untouched stock text first, then apply them
    all at once, so neighbouring edits can't disturb each other's context."""
    spans = []
    for n, h in enumerate(hunks, 1):
        probe = h["before"] + h["old"] + h["after"]
        count = text.count(probe)
        if count == 1:
            start = text.index(probe) + len(h["before"])
        elif h["old"] and text.count(h["old"]) == 1:
            start = text.index(h["old"])          # context differs, core is unique
        else:
            raise BuildError("%s: edit %d/%d did not match (%d places). Is this the V4 2026-11-04 software?"
                             % (fname, n, len(hunks), count))
        spans.append((start, start + len(h["old"]), h["new"]))
    spans.sort()
    for (s1, e1, _), (s2, _, _) in zip(spans, spans[1:]):
        if s2 < e1:
            raise BuildError(fname + ": overlapping edits")
    for start, end, new in reversed(spans):
        text = text[:start] + new + text[end:]
    return text


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def build(stock_root, out_dir, strict=True, arch="armv7emsp"):
    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    shutil.copytree(stock_root, out_dir, ignore=shutil.ignore_patterns("__pycache__", "._*", ".DS_Store"))
    upd = os.path.join(out_dir, "Update")

    with open(PATCHES, encoding="utf-8") as f:
        spec = json.load(f)
    print("[1/4] patching stock files")
    for fname, info in spec["files"].items():
        path = os.path.join(upd, fname)
        if not os.path.exists(path):
            raise BuildError("stock file missing: " + fname)
        if sha(path) != info["stock_sha256"]:
            msg = "%s differs from the V4 2026-11-04 release" % fname
            if strict:
                raise BuildError(msg + " (use --force to try anyway)")
            log("warning:", msg)
        with open(path, encoding="utf-8", newline="") as fh:
            text = fh.read()
        text = apply_hunks(text, info["hunks"], fname)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        ok = sha(path) == info["result_sha256"]
        log(fname, "%d edits" % len(info["hunks"]), "OK" if ok else "(applied, checksum differs)")
        if strict and not ok:
            raise BuildError(fname + ": result checksum mismatch")

    print("[2/4] adding CarPhone-alt files")
    for sub in ("Update", "T9"):
        src = os.path.join(ADDONS, sub)
        for dirpath, _, files in os.walk(src):
            for fn in files:
                if fn.endswith((".pyc", ".mpy")):
                    continue
                s = os.path.join(dirpath, fn)
                rel = os.path.relpath(s, src)
                d = os.path.join(out_dir, sub, rel)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.copy2(s, d)
                log(sub + "/" + rel.replace(os.sep, "/"))

    print("[3/4] compile check")
    mpy = shutil.which("mpy-cross")
    if not mpy:
        log("mpy-cross not installed - skipped (pip install mpy-cross)")
    else:
        bad = 0
        n = 0
        tmp = os.path.join(tempfile.gettempdir(), "carphone_check.mpy")
        for dirpath, _, files in os.walk(upd):
            for fn in files:
                if fn.endswith(".py"):
                    n += 1
                    r = subprocess.run([mpy, "-march=" + arch, "-o", tmp, os.path.join(dirpath, fn)],
                                       capture_output=True, text=True)
                    if r.returncode:
                        bad += 1
                        log("FAIL", fn, r.stderr.strip())
        log("%d files compiled (%s), %d failed" % (n, arch, bad))
        if bad:
            raise BuildError("compile errors")


def zip_dir(src, out_zip, prefix="SD_card"):
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, _, files in os.walk(src):
            for fn in sorted(files):
                p = os.path.join(dirpath, fn)
                z.write(p, os.path.join(prefix, os.path.relpath(p, src)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stock", nargs="?", help="official V4_software.zip or extracted folder (omit to download)")
    ap.add_argument("--out", default="CarPhone_V4_CELL_SD.zip", help="output zip")
    ap.add_argument("--dir", help="also leave the built SD card files in this folder")
    ap.add_argument("--force", action="store_true", help="patch even if stock files differ from V4 2026-11-04")
    ap.add_argument("--arch", default="armv7emsp",
                    help="mpy-cross arch for the compile check: armv7emsp = Pico 2 / RP2350 (default), armv6m = original Pico / RP2040")
    a = ap.parse_args()
    work = tempfile.mkdtemp(prefix="carphone_build_")
    try:
        stock = get_stock(a.stock, work)
        out_dir = a.dir or os.path.join(work, "SD_card")
        build(stock, out_dir, strict=not a.force, arch=a.arch)
        print("[4/4] packaging")
        zip_dir(out_dir, a.out)
        log("wrote", a.out)
        print("\nDone. Copy the contents of SD_card/ onto the CarPhone's SD card,\n"
              "then run Settings > General > Update on the phone.")
    except BuildError as e:
        print("\nBUILD FAILED:", e)
        sys.exit(1)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
