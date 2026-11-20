#!/usr/bin/env python3
"""LOCAC/SCMA post-freeze evaluation: shape and constraint metrics.

  python3 scripts/case1118/evaluate-scma.py \
    --candidate artifacts/case1118/locac-scma/candidates/frozen.json \
    --data-root /path/NuclearPowerPlantAccidentData-main \
    --out artifacts/case1118/locac-scma/evaluation.json
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

VARIABLE = "SCMA"
COUNT = 301
REFERENCE = ("LOCAC", 50)


def read_values(data_root: Path, scenario: str, severity: int):
    path = data_root / "Operation_csv_data" / scenario / f"{severity}.csv"
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))[:COUNT]
    if len(rows) != COUNT:
        raise SystemExit(f"{path}: expected {COUNT} rows")
    return [float(r[VARIABLE]) for r in rows]


def zero_crossings(values):
    out = []
    for i in range(len(values) - 1):
        a, b = values[i], values[i + 1]
        if (a > 0 > b) or (a < 0 < b):
            out.append(i * 10)
        elif a == 0:
            out.append(i * 10)
    return out


def metrics(values, reference):
    n = len(values)
    diffs = [abs(a - b) for a, b in zip(values, reference)]
    mae = sum(diffs) / n
    rmse = math.sqrt(sum(d * d for d in diffs) / n)
    imin = min(range(n), key=lambda i: values[i])
    # recovery: last minimum to the later maximum
    tail = values[imin:]
    peak_offset = max(range(len(tail)), key=lambda i: tail[i])
    peak_i = imin + peak_offset
    window = max(1, math.ceil((peak_i - imin) / 10))
    slope = (values[peak_i] - values[imin]) / window if peak_i > imin else 0.0
    crossings = zero_crossings(values)
    low_window = sum(1 for v in values if -0.5 <= v <= 1.0) * 10
    # largest sample-to-sample jump, a simple seam proxy
    jumps = [abs(values[i + 1] - values[i]) for i in range(n - 1)]
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "minValue": round(values[imin], 4),
        "minTime_s": imin * 10,
        "endValue": round(values[-1], 4),
        "zeroCrossings": len(crossings),
        "firstCrossing_s": crossings[0] if crossings else None,
        "negativePoints": sum(1 for v in values if v < 0),
        "lowWindow_s": low_window,
        "recoveryPeak": round(values[peak_i], 4),
        "recoveryPeakTime_s": peak_i * 10,
        "recoverySlope_C_per_10s": round(slope, 5),
        "maxPointJump": round(max(jumps), 4),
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
    for name, sev in {"LOCAC_044": 44, "LOCAC_056": 56, "LOCAC_075": 75, "LOCAC_100": 100}.items():
        baselines[name] = metrics(read_values(args.data_root, "LOCAC", sev), reference)
    left = read_values(args.data_root, "LOCAC", 44)
    right = read_values(args.data_root, "LOCAC", 56)
    baselines["LOCAC_044_056_midpoint"] = metrics([(a + b) / 2 for a, b in zip(left, right)], reference)

    rows = []
    for c in doc.get("candidates", []):
        rows.append({"candidateId": c.get("id"), "allStepsOk": c.get("allStepsOk"), **metrics(c["values"], reference)})
    rows.sort(key=lambda r: r["mae"])

    payload = {
        "case": "locac-scma",
        "reference": {"sampleId": "LOCAC_050", "scenario": "LOCAC", "severity": 50,
                      "note": "reference-backed retrospective comparison; not an untouched blind target"},
        "primaryCandidateRule": "pre-declared: first candidate of the frozen batch; all candidates reported",
        "baselines": baselines,
        "candidates": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {args.out} ({len(rows)} candidates)")
    for r in rows[:6]:
        print(f"{r['candidateId']}: MAE={r['mae']} min={r['minValue']}@{r['minTime_s']}s "
              f"crossings={r['zeroCrossings']} peak={r['recoveryPeak']}@{r['recoveryPeakTime_s']}s")
    print("baseline 44/56 midpoint MAE:", baselines["LOCAC_044_056_midpoint"]["mae"])


if __name__ == "__main__":
    main()