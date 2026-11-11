#!/usr/bin/env python3
"""校验 NPPAD 浏览器数据包，不读取 held-out 值。"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

HELDOUT = set(range(45, 56))
ALLOWED = set(range(1, 45)) | set(range(56, 101))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="public/data/nppad")
    args = ap.parse_args()
    root = Path(args.root)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    variables = json.loads((root / "variables.json").read_text(encoding="utf-8"))
    errors = []
    if manifest["counts"]["constructionPool"] != 89:
        errors.append("constructionPool != 89")
    if manifest["counts"]["heldout"] != 11:
        errors.append("heldout != 11")
    if manifest["heldout"]["inBrowser"] is not False:
        errors.append("heldout.inBrowser must be false")
    if set(s for s in manifest["constructionPool"]["severities"]) != ALLOWED:
        errors.append("constructionPool severities mismatch")
    if set(manifest["heldout"]["severities"]) != HELDOUT:
        errors.append("heldout severities mismatch")
    sample_ids = [s["id"] for s in manifest["samples"]]
    if len(sample_ids) != len(set(sample_ids)):
        errors.append("duplicate sample ids")
    if any(int(s["severity"]) in HELDOUT for s in manifest["samples"]):
        errors.append("heldout severity leaked into manifest samples")
    for item in variables["items"]:
        vid = item["id"]
        rel = manifest["variableFiles"].get(vid)
        if not rel:
            errors.append(f"missing variable file for {vid}")
            continue
        path = root / rel
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc["time"] != list(range(0, 3001, 10)):
            errors.append(f"{vid}: bad time grid")
        if len(doc["samples"]) != 89:
            errors.append(f"{vid}: sample count != 89")
        ids = [s["id"] for s in doc["samples"]]
        if ids != sample_ids:
            errors.append(f"{vid}: sample ids differ from manifest")
        for s in doc["samples"]:
            if s["severity"] in HELDOUT:
                errors.append(f"{vid}: heldout severity leaked {s['id']}")
            if len(s["values"]) != 301:
                errors.append(f"{vid}: {s['id']} length != 301")
            if any((not isinstance(v, (int, float)) or not math.isfinite(v)) for v in s["values"]):
                errors.append(f"{vid}: {s['id']} non-finite value")
        actual = hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
        if actual != manifest["checksums"].get(vid):
            errors.append(f"{vid}: checksum mismatch")
    if errors:
        print("FAIL")
        for e in errors:
            print("-", e)
        raise SystemExit(1)
    print(f"OK manifest/2 variables/{len(sample_ids)} construction samples; heldout absent")


if __name__ == "__main__":
    main()
