#!/usr/bin/env python3
"""FLB/WSPY post-freeze evaluation: event metrics plus strong baselines.

Only run after the candidate batch has been exported, hashed and replayed.

  python3 scripts/case1118/evaluate-flb.py \
    --candidate artifacts/case1118/flb-wspy/candidates/frozen.json \
    --data-root /path/NuclearPowerPlantAccidentData-main \
    --out artifacts/case1118/flb-wspy/evaluation.json
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

VARIABLE = "WSPY"
COUNT = 151
REFERENCE = ("FLB", 80)


def read_values(data_root: Path, scenario: str, severity: int):
    path = data_root / "Operation_csv_data" / scenario / f"{severity}.csv"
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))[:COUNT]
    if len(rows) != COUNT:
        raise SystemExit(f"{path}: expected {COUNT} rows")
    return [float(r[VARIABLE]) for r in rows]


def segments(values, eps=1e-6):
    out, start, prev = [], None, None
    for i, v in enumerate(values):
        active = abs(v) > eps
        if active and start is None:
            start = i
        elif not active and start is not None:
            out.append((start, i - 1))
            start = None
        prev = i
    if start is not None:
        out.append((start, len(values) - 1))
    return out


def metrics(values, reference):
    segs = segments(values)
    active_idx = [i for i, v in enumerate(values) if abs(v) > 1e-6]
    ref_segs = segments(reference)
    # tolerance-based event overlap: an event counts as matched if a reference
    # event starts within +/-2 samples (20 s)
    ref_starts = [s for s, _ in ref_segs]
    matched, missed = 0, []
    for s, _ in segs:
        if any(abs(s - r) <= 2 for r in ref_starts):
            matched += 1
        else:
            missed.append(s * 10)
    spatial = []
    for i, v in enumerate(values):
        r = reference[i]
        spatial.append(abs(v - r))
    mae = sum(spatial) / len(spatial)
    rmse = math.sqrt(sum(x * x for x in spatial) / len(spatial))
    levels = sorted({round(v, 1) for v in values if abs(v) > 1e-6})
    ref_levels = sorted({round(v, 1) for v in reference if abs(v) > 1e-6})
    first = active_idx[0] * 10 if active_idx else None
    ref_first = next((i * 10 for i, v in enumerate(reference) if abs(v) > 1e-6), None)
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "firstActive_s": first,
        "referenceFirstActive_s": ref_first,
        "firstActiveError_s": None if first is None or ref_first is None else first - ref_first,
        "eventCount": len(segs),
        "referenceEventCount": len(ref_segs),
        "eventsMatchedWithin20s": matched,
        "unmatchedEventStarts_s": missed,
        "activePoints": len(active_idx),
        "referenceActivePoints": sum(1 for v in reference if abs(v) > 1e-6),
        "totalSpray": round(sum(abs(v) for v in values), 2),
        "referenceTotalSpray": round(sum(abs(v) for v in reference), 2),
        "levels": levels,
        "referenceLevels": ref_levels,
        "levelsOutsideReference": [x for x in levels if not any(abs(x - r) <= 2.0 for r in ref_levels)],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True, type=Path)
    ap.add_argument("--data-root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    doc = json.loads(args.candidate.read_text(encoding="utf-8"))
    if doc.get("nppad", {}).get("variableId") != VARIABLE:
        raise SystemExit(f"expected variable {VARIABLE}")
    reference = read_values(args.data_root, *REFERENCE)

    baselines = {}
    for name, (scen, sev) in {
        "FLB_074": ("FLB", 74),
        "FLB_086": ("FLB", 86),
        "RW_080": ("RW", 80),
        "RW_086": ("RW", 86),
        "LR_080": ("LR", 80),
    }.items():
        try:
            baselines[name] = metrics(read_values(args.data_root, scen, sev), reference)
        except FileNotFoundError:
            continue
    left = read_values(args.data_root, "FLB", 74)
    right = read_values(args.data_root, "FLB", 86)
    baseline_mid = metrics([(a + b) / 2 for a, b in zip(left, right)], reference)
    # best simple integer shift of FLB_074, reported as a baseline not a result
    best_shift = None
    for k in range(-10, 11):
        shifted = [0.0] * COUNT
        for i, v in enumerate(left):
            if 0 <= i + k < COUNT:
                shifted[i + k] = v
        m = metrics(shifted, reference)
        if best_shift is None or m["mae"] < best_shift["metrics"]["mae"]:
            best_shift = {"shiftPoints": k, "metrics": m}

    rows = []
    for c in doc.get("candidates", []):
        rows.append({"candidateId": c.get("id"), "allStepsOk": c.get("allStepsOk"), **metrics(c["values"], reference)})
    rows.sort(key=lambda r: r["mae"])

    payload = {
        "case": "flb-wspy",
        "reference": {"sampleId": "FLB_080", "scenario": "FLB", "severity": 80,
                      "note": "reference-backed retrospective comparison; not an untouched blind target"},
        "primaryCandidateRule": "pre-declared: first candidate of the frozen batch; all candidates reported",
        "baselines": {"FLB_044_056_midpoint": baseline_mid, "bestIntegerShiftOfFLB_074": best_shift, **baselines},
        "candidates": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {args.out} ({len(rows)} candidates)")
    for r in rows[:6]:
        print(f"{r['candidateId']}: MAE={r['mae']} first={r['firstActive_s']}s events={r['eventCount']} "
              f"levels={r['levels']} outsideRef={r['levelsOutsideReference']}")
    print("baseline midpoint MAE:", baseline_mid["mae"], "| best shift:", best_shift["shiftPoints"], best_shift["metrics"]["mae"])


if __name__ == "__main__":
    main()