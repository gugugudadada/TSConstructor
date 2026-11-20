#!/usr/bin/env python3
"""Build the independent 1118 case packages without touching frozen LOCA data.

python3 scripts/case1118/preprocess.py --case flb-wspy \
  --data-root /path/NuclearPowerPlantAccidentData-main \
  --out public/data/case1118/flb-wspy
python3 scripts/case1118/preprocess.py --case locac-scma \
  --data-root /path/NuclearPowerPlantAccidentData-main \
  --out public/data/case1118/locac-scma
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

VERSION = "case1118-v1.0.0"
CASES = {
    "flb-wspy": {
        "scenarios": ["FLB", "RW", "LR"],
        "variable": "WSPY",
        "variableName": "Flow Pressurizer spray",
        "unit": "t/hr",
        "end": 1500,
        "heldout": [("FLB", 80)],
        "targetSeverity": 80,
        "targetScenario": "FLB",
    },
    "locac-scma": {
        "scenarios": ["LOCAC"],
        "variable": "SCMA",
        "variableName": "Temp Loop A subcooling margin",
        "unit": "°C",
        "end": 3000,
        "heldout": [("LOCAC", 50)],
        "targetSeverity": 50,
        "targetScenario": "LOCAC",
    },
}
SCENARIO_NAMES = {
    "FLB": "Feedwater Line Break",
    "RW": "Rod Withdrawal",
    "LR": "Load Rejection",
    "LOCAC": "Loss of Coolant Accident (Cold Leg)",
}


def read_series(path: Path, variable: str, count: int):
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)[:count]
    if len(rows) != count:
        raise ValueError(f"{path}: expected {count} rows, got {len(rows)}")
    if variable not in (reader.fieldnames or []):
        raise ValueError(f"{path}: missing {variable}")
    time = [float(r["TIME"]) for r in rows]
    expected = [i * 10 for i in range(count)]
    if any(abs(a - b) > 1e-9 for a, b in zip(time, expected)):
        raise ValueError(f"{path}: invalid time grid")
    values = [float(r[variable]) for r in rows]
    if any(not math.isfinite(v) for v in values):
        raise ValueError(f"{path}: non-finite {variable}")
    return values


def build_case(case_id: str, data_root: Path, out: Path):
    cfg = CASES[case_id]
    count = cfg["end"] // 10 + 1
    heldout = set(cfg["heldout"])
    samples = []
    for scenario in cfg["scenarios"]:
        severities = range(1, 100) if scenario == "LR" else range(1, 101)
        for severity in severities:
            if (scenario, severity) in heldout:
                continue
            source = f"Operation_csv_data/{scenario}/{severity}.csv"
            values = read_series(data_root / source, cfg["variable"], count)
            samples.append({
                "id": f"{scenario}_{severity:03d}",
                "scenarioId": scenario,
                "severity": severity,
                "sourceFile": source,
                "values": values,
            })
    expected = (100 if case_id == "locac-scma" else 299) - len(heldout)
    if len(samples) != expected:
        raise ValueError(f"sample count {len(samples)} != {expected}")
    ids = [s["id"] for s in samples]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate sample IDs")
    if set(ids) & {f"{s}_{v:03d}" for s, v in heldout}:
        raise ValueError("held-out sample leaked into package")

    out.mkdir(parents=True, exist_ok=True)
    variable = cfg["variable"]
    variable_doc = {
        "spec": VERSION,
        "datasetId": "nppad",
        "scenarioId": cfg["targetScenario"] if len(cfg["scenarios"]) == 1 else "MULTI",
        "variableId": variable,
        "variableName": cfg["variableName"],
        "unit": cfg["unit"],
        "time": [i * 10 for i in range(count)],
        "samples": samples,
    }
    text = json.dumps(variable_doc, ensure_ascii=False, separators=(",", ":"))
    (out / f"{variable}.json").write_text(text, encoding="utf-8")
    checksum = hashlib.sha256(text.encode("utf-8")).hexdigest()

    variable_meta = {
        variable: {
            "id": variable,
            "name": cfg["variableName"],
            "unit": cfg["unit"],
            "officialLabel": f"{cfg['variableName']} ({cfg['unit']})",
            "source": "NPPAD README Table 2 / Operation_csv_data",
        }
    }
    (out / "variables.json").write_text(json.dumps({"spec": VERSION, "items": list(variable_meta.values())}, ensure_ascii=False, indent=2), encoding="utf-8")
    scenario_docs = []
    for scenario in cfg["scenarios"]:
        subset = [s for s in samples if s["scenarioId"] == scenario]
        scenario_docs.append({
            "id": scenario,
            "name": SCENARIO_NAMES[scenario],
            "count": len(subset),
            "severityDefinition": "scenario-specific severity code from NPPAD README Table 1",
        })
    (out / "scenarios.json").write_text(json.dumps({"spec": VERSION, "items": scenario_docs}, ensure_ascii=False, indent=2), encoding="utf-8")

    heldout_ids = [f"{s}_{v:03d}" for s, v in cfg["heldout"]]
    manifest_samples = [{k: v for k, v in s.items() if k != "values"} for s in samples]
    manifest = {
        "spec": VERSION,
        "datasetId": "nppad",
        "datasetName": f"NPPAD · {case_id}",
        "scenarioId": cfg["targetScenario"] if len(cfg["scenarios"]) == 1 else "MULTI",
        "scenarioName": SCENARIO_NAMES[cfg["targetScenario"]] if len(cfg["scenarios"]) == 1 else "Multi-scenario actuator study",
        "scenarios": scenario_docs,
        "time": {"start": 0, "end": cfg["end"], "step": 10, "count": count},
        "defaultVariable": variable,
        "targetSeverity": cfg["targetSeverity"],
        "targetScenario": cfg["targetScenario"],
        "variables": variable_meta,
        "variableFiles": {variable: f"{variable}.json"},
        "samples": manifest_samples,
        "counts": {"constructionPool": len(samples), "heldout": len(heldout_ids), "total": len(samples) + len(heldout_ids)},
        "constructionPool": {"count": len(samples), "mode": "open-no-severity-holdout-except-reference"},
        "heldout": {"count": len(heldout_ids), "sampleIds": heldout_ids, "inBrowser": False},
        "source": {
            "root": "Operation_csv_data",
            "readme": "README.md",
            "paper": "Qi et al., Scientific Data 9:766 (2022), DOI 10.1038/s41597-022-01879-1",
        },
        "preprocessVersion": VERSION,
        "checksums": {variable: checksum},
        "warnings": [
            f"reference sample(s) {', '.join(heldout_ids)} are excluded from the browser package",
            "reference-backed retrospective case; prior data scouting prevents a strict blind claim",
            "severity is metadata; scenarioId is the class label",
        ],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out}: {len(samples)} samples, {count} points, heldout={heldout_ids}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", choices=sorted(CASES), required=True)
    ap.add_argument("--data-root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    build_case(args.case, args.data_root, args.out)


if __name__ == "__main__":
    main()
