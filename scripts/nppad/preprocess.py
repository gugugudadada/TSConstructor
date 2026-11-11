#!/usr/bin/env python3
"""NPPAD 正式预处理：LOCA construction pool → 单变量浏览器数据。

用法：
  python scripts/nppad/preprocess.py \
    --data-root D:/learn/project/dataset/NuclearPowerPlantAccidentData-main \
    --out public/data/nppad

只读取 Operation_csv_data/LOCA；不读取 Dose，不写入 held-out 样本值。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

SCENARIO = "LOCA"
SCENARIO_NAME = "Loss of Coolant Accident (Hot Leg)"
DATASET_ID = "nppad"
PREPROCESS_VERSION = "nppad-v1.0.0"
WINDOW_START = 0
WINDOW_END = 3000
STEP = 10
COUNT = 301
CONSTRUCTION = list(range(1, 45)) + list(range(56, 101))
HELDOUT = list(range(45, 56))
VARIABLES = {
    "P": {"name": "Press RCS", "unit": "bar"},
    "TAVG": {"name": "Temp RCS average", "unit": "°C"},
}


def parse_variable_dictionary(readme: Path) -> dict:
    out = {}
    for line in readme.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("|"):
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) == 4 and parts[0].isdigit():
            out[parts[3]] = {"id": int(parts[0]), "label": parts[1], "unit": parts[2], "source": "NPPAD README Table 2"}
    return out


def load_loca(data_root: Path):
    folder = data_root / "Operation_csv_data" / SCENARIO
    if not folder.exists():
        raise SystemExit(f"LOCA folder missing: {folder}")
    rows_by_sev = {}
    for sev in range(1, 101):
        p = folder / f"{sev}.csv"
        if not p.exists():
            raise SystemExit(f"missing LOCA severity file: {p}")
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            data = list(reader)
        if "TIME" not in (reader.fieldnames or []):
            raise SystemExit(f"missing TIME: {p}")
        if "P" not in reader.fieldnames or "TAVG" not in reader.fieldnames:
            raise SystemExit(f"missing P/TAVG: {p}")
        rows = data[:COUNT]
        if len(rows) != COUNT:
            raise SystemExit(f"{p} has only {len(rows)} rows, expected {COUNT}")
        for i, r in enumerate(rows):
            t = float(r["TIME"])
            if abs(t - (WINDOW_START + i * STEP)) > 1e-9:
                raise SystemExit(f"time grid mismatch: {p} row {i}: {t}")
        rows_by_sev[sev] = rows
    return rows_by_sev


def safe_float(v):
    try:
        x = float(v)
    except Exception:
        return None
    if x != x or x in (float("inf"), float("-inf")):
        return None
    return x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    root = Path(args.data_root)
    out = Path(args.out)
    rows_by_sev = load_loca(root)
    readme_vars = parse_variable_dictionary(root / "README.md")

    # 完整性：构造池 + held-out 必须覆盖 1–100，且不重叠
    assert sorted(CONSTRUCTION + HELDOUT) == list(range(1, 101))
    assert not (set(CONSTRUCTION) & set(HELDOUT))

    out.mkdir(parents=True, exist_ok=True)
    (out / SCENARIO).mkdir(parents=True, exist_ok=True)
    time = [WINDOW_START + i * STEP for i in range(COUNT)]
    variable_meta = {}
    by_var = {v: [] for v in VARIABLES}
    source_samples = []
    for sev in CONSTRUCTION:
        rows = rows_by_sev[sev]
        sample_id = f"LOCA_{sev:03d}"
        source_file = f"Operation_csv_data/{SCENARIO}/{sev}.csv"
        source_samples.append({"id": sample_id, "severity": sev, "sourceFile": source_file, "label": SCENARIO})
        for vid, meta in VARIABLES.items():
            vals = [safe_float(r[vid]) for r in rows]
            if any(v is None for v in vals):
                raise SystemExit(f"invalid/missing {vid} in {source_file}")
            by_var[vid].append({"id": sample_id, "severity": sev, "sourceFile": source_file, "values": vals})
            if vid not in variable_meta:
                official = readme_vars.get(vid, {})
                variable_meta[vid] = {
                    "id": vid,
                    "name": meta["name"],
                    "unit": meta["unit"],
                    "officialLabel": official.get("label"),
                    "source": "NPPAD README Table 2 / Operation_csv_data",
                }
    # 校验字段定义与 README 一致
    for vid, meta in VARIABLES.items():
        official = readme_vars.get(vid)
        if not official:
            raise SystemExit(f"variable {vid} not found in README Table 2")

    checksums = {}
    for vid, rows in by_var.items():
        payload = {
            "spec": PREPROCESS_VERSION,
            "datasetId": DATASET_ID,
            "scenarioId": SCENARIO,
            "variableId": vid,
            "variableName": VARIABLES[vid]["name"],
            "unit": VARIABLES[vid]["unit"],
            "time": time,
            "samples": rows,
        }
        path = out / SCENARIO / f"{vid}.json"
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        path.write_text(text, encoding="utf-8")
        checksums[vid] = hashlib.sha256(text.encode("utf-8")).hexdigest()

    variables = {
        "spec": PREPROCESS_VERSION,
        "items": list(variable_meta.values()),
    }
    (out / "variables.json").write_text(json.dumps(variables, ensure_ascii=False, indent=2), encoding="utf-8")
    scenario = {
        "spec": PREPROCESS_VERSION,
        "id": SCENARIO,
        "name": SCENARIO_NAME,
        "severity": {"definition": "percent of 100 cm2 reference break area", "values": [1, 100]},
        "constructionPool": {"severities": CONSTRUCTION, "count": len(CONSTRUCTION)},
        "heldout": {"severities": HELDOUT, "count": len(HELDOUT), "inBrowser": False},
    }
    (out / "scenarios.json").write_text(json.dumps(scenario, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {
        "spec": PREPROCESS_VERSION,
        "datasetId": DATASET_ID,
        "datasetName": "NPPAD · LOCA",
        "scenarioId": SCENARIO,
        "scenarioName": SCENARIO_NAME,
        "time": {"start": WINDOW_START, "end": WINDOW_END, "step": STEP, "count": COUNT},
        "defaultVariable": "P",
        "targetSeverity": 50,
        "variables": variable_meta,
        "variableFiles": {vid: f"{SCENARIO}/{vid}.json" for vid in VARIABLES},
        "samples": source_samples,
        "counts": {"constructionPool": len(CONSTRUCTION), "heldout": len(HELDOUT), "totalLoca": 100},
        "constructionPool": {"severities": CONSTRUCTION, "count": len(CONSTRUCTION)},
        "heldout": {"severities": HELDOUT, "count": len(HELDOUT), "inBrowser": False},
        "source": {
            "root": "Operation_csv_data/LOCA",
            "readme": "README.md",
            "paper": "Qi et al., Scientific Data 9:766 (2022), DOI 10.1038/s41597-022-01879-1",
        },
        "preprocessVersion": PREPROCESS_VERSION,
        "checksums": checksums,
        "warnings": [
            "held-out severity 45-55 is not included in this browser data package",
            "raw time is preserved; 0 s is not assumed to be the accident injection time",
            "only P and TAVG are preprocessed in this round",
        ],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out}")
    print(f"construction={len(CONSTRUCTION)} heldout={len(HELDOUT)} variables={list(VARIABLES)}")


if __name__ == "__main__":
    main()
