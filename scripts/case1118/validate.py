#!/usr/bin/env python3
"""Validate independent 1118 packages, including held-out sample-ID isolation."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def validate(root: Path):
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    variables = json.loads((root / "variables.json").read_text(encoding="utf-8"))
    expected_ids = [s["id"] for s in manifest["samples"]]
    heldout = set(manifest["heldout"].get("sampleIds", []))
    if len(expected_ids) != manifest["counts"]["constructionPool"]:
        raise ValueError("constructionPool count mismatch")
    if len(expected_ids) != len(set(expected_ids)):
        raise ValueError("duplicate sample IDs")
    if set(expected_ids) & heldout:
        raise ValueError("held-out IDs leaked into manifest samples")
    for item in variables["items"]:
        vid = item["id"]
        path = root / manifest["variableFiles"][vid]
        text = path.read_text(encoding="utf-8")
        doc = json.loads(text)
        if doc["time"] != list(range(manifest["time"]["start"], manifest["time"]["end"] + 1, manifest["time"]["step"])):
            raise ValueError(f"{vid}: time grid mismatch")
        if [s["id"] for s in doc["samples"]] != expected_ids:
            raise ValueError(f"{vid}: sample IDs differ from manifest")
        for s in doc["samples"]:
            if s["id"] in heldout:
                raise ValueError(f"held-out sample leaked: {s['id']}")
            if len(s["values"]) != manifest["time"]["count"]:
                raise ValueError(f"{s['id']}: wrong point count")
            if any(not math.isfinite(v) for v in s["values"]):
                raise ValueError(f"{s['id']}: non-finite value")
            if s["scenarioId"] not in {x["id"] for x in manifest["scenarios"]}:
                raise ValueError(f"{s['id']}: unknown scenario")
        actual = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if actual != manifest["checksums"][vid]:
            raise ValueError(f"{vid}: checksum mismatch")
    print(f"OK {root}: {len(expected_ids)} samples, {manifest['time']['count']} points, heldout={sorted(heldout)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=Path)
    args = ap.parse_args()
    validate(args.root)


if __name__ == "__main__":
    main()
