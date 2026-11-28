"""Developer tool: record the edits made to stock CarPhone files as patch hunks.

    python tools/make_patches.py <stock Update dir> <modified Update dir> patches/stock_v4_2026-11-04.json

Each hunk stores a few lines of context before/after plus the old and new
lines, so build_firmware.py can apply it by exact, unique text match.
"""
import difflib
import hashlib
import json
import os
import sys

FILES = ["main.py", "Views/settings.py", "Views/battery.py", "translations.py"]
CONTEXT = 3


def hunks(old_lines, new_lines):
    sm = difflib.SequenceMatcher(a=old_lines, b=new_lines, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        out.append({
            "before": "".join(old_lines[max(0, i1 - CONTEXT):i1]),
            "old": "".join(old_lines[i1:i2]),
            "new": "".join(new_lines[j1:j2]),
            "after": "".join(old_lines[i2:i2 + CONTEXT]),
        })
    return out


def main(stock, modified, out_path):
    spec = {"base": "80s Engineering CarPhone V4 (2026-11-04)", "files": {}}
    for f in FILES:
        with open(os.path.join(stock, f), "rb") as fh:
            old_b = fh.read()
        with open(os.path.join(modified, f), "rb") as fh:
            new_b = fh.read()
        old = old_b.decode("utf-8").splitlines(keepends=True)
        new = new_b.decode("utf-8").splitlines(keepends=True)
        spec["files"][f] = {
            "stock_sha256": hashlib.sha256(old_b).hexdigest(),
            "result_sha256": hashlib.sha256(new_b).hexdigest(),
            "hunks": hunks(old, new),
        }
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(spec, fh, indent=1, ensure_ascii=False)
    print("wrote", out_path, {f: len(v["hunks"]) for f, v in spec["files"].items()})


if __name__ == "__main__":
    main(*sys.argv[1:4])
