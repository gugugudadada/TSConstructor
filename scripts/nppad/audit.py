#!/usr/bin/env python3
"""NPPAD 第一轮离线数据审计（只读原始数据，不修改原始文件）。

用法：
  python scripts/nppad/audit.py \
    --data-root D:/learn/project/dataset/NuclearPowerPlantAccidentData-main \
    --out docs/research/nppad-data-profile.json

输出聚合统计，不复制原始 CSV；不包含完整序列。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

SCENARIOS = {
    "Normal": {"type": "Normal operating", "severity_unit": None, "severity_source": None},
    "LOCA": {"type": "Loss of Coolant Accident (Hot Leg)", "severity_unit": "% of 100 cm2", "severity_source": "Table 1"},
    "LOCAC": {"type": "Loss of Coolant Accident (Cold Leg)", "severity_unit": "% of 100 cm2", "severity_source": "Table 1"},
    "SLBIC": {"type": "Steam Line Break Inside Containment", "severity_unit": "% of 100 cm2", "severity_source": "Table 1"},
    "SLBOC": {"type": "Steam Line Break Outside Containment", "severity_unit": "% of 100 cm2", "severity_source": "Table 1"},
    "SP": {"type": "Spark Presence for Hydrogen Burn", "severity_unit": None, "severity_source": None},
    "LACP": {"type": "Loss of AC Power", "severity_unit": None, "severity_source": None},
    "LOF": {"type": "Loss of Flow (Locked Rotor)", "severity_unit": None, "severity_source": None},
    "ATWS": {"type": "Anticipated Transient Without Scram", "severity_unit": None, "severity_source": None},
    "TT": {"type": "Turbine Trip", "severity_unit": None, "severity_source": None},
    "SGATR": {"type": "Steam Generator A Tube Rupture", "severity_unit": "% of 1 full tube rupture", "severity_source": "Table 1"},
    "SGBTR": {"type": "Steam Generator B Tube Rupture", "severity_unit": "% of 1 full tube rupture", "severity_source": "Table 1"},
    "RW": {"type": "Rod Withdrawal", "severity_unit": "% (+/-) withdrawn", "severity_source": "Table 1"},
    "RI": {"type": "Rod Insertion", "severity_unit": "% (+/-) insertion", "severity_source": "Table 1"},
    "FLB": {"type": "Feedwater Line Break", "severity_unit": "% of 100 cm2", "severity_source": "Table 1"},
    "MD": {"type": "Moderator Dilution", "severity_unit": "% of unborated injection", "severity_source": "Table 1"},
    "LR": {"type": "Load Rejection", "severity_unit": "% of full load rejected", "severity_source": "Table 1"},
    "LLB": {"type": "Letdown Line Break in auxiliary buildings", "severity_unit": "% of nominal letdown flow", "severity_source": "Table 1"},
}

SELECTED = ["P", "TAVG", "THA", "THB", "TCA", "TCB", "WRCA", "WRCB", "LVPZ", "WLR", "WHPI", "WECS", "LVCR", "DNBR", "PSGA", "PSGB", "QMWT", "PWNT", "PWR", "TBLD", "LVCR", "PRB", "TRB", "FRCL"]


def parse_readme_variables(readme: Path) -> dict:
    out = {}
    if not readme.exists():
        return out
    for line in readme.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("|"):
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) != 4 or not parts[0].isdigit():
            continue
        out[parts[3]] = {"id": int(parts[0]), "label": parts[1], "unit": parts[2], "name": parts[3], "source": "NPPAD README Table 2"}
    return out


def numeric(v: str):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except Exception:
        return None


def summarize_values(vals):
    if not vals:
        return {"n": 0, "missing": 0, "min": None, "max": None, "mean": None, "std": None, "median": None, "range": None, "constant": True}
    mn, mx = min(vals), max(vals)
    mean = sum(vals) / len(vals)
    std = statistics.pstdev(vals) if len(vals) > 1 else 0.0
    med = statistics.median(vals)
    return {"n": len(vals), "missing": 0, "min": mn, "max": mx, "mean": mean, "std": std, "median": med,
            "range": mx - mn, "constant": (mx - mn) <= 1e-12}


def file_severity(path: Path):
    try:
        return int(path.stem)
    except Exception:
        return None


def audit_operation(root: Path, readme: Path):
    op_dir = root / "Operation_csv_data"
    variables = parse_readme_variables(readme)
    scenario_out = {}
    global_var = defaultdict(lambda: {"availableSamples": 0, "cells": 0, "missing": 0, "constantSamples": 0,
                                      "min": math.inf, "max": -math.inf, "ranges": [], "stds": []})
    anomalies = []
    headers_seen = Counter()
    header_examples = {}
    for d in sorted([p for p in op_dir.iterdir() if p.is_dir()], key=lambda p: p.name):
        files = sorted([p for p in d.iterdir() if p.suffix.lower() == ".csv"], key=lambda p: file_severity(p) if file_severity(p) is not None else 10**9)
        rows_count, starts, ends, steps, severities = [], [], [], [], []
        per_var = defaultdict(lambda: {"samples": 0, "cells": 0, "missing": 0, "constant": 0, "min": math.inf, "max": -math.inf, "ranges": [], "stds": [], "relativeRanges": []})
        file_rows = []
        for f in files:
            with f.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.reader(fh)
                try:
                    header = next(reader)
                except StopIteration:
                    anomalies.append({"file": str(f), "issue": "empty file"})
                    continue
                header = [h.strip() for h in header]
                headers_seen[tuple(header)] += 1
                header_examples.setdefault(tuple(header), str(f.relative_to(root)))
                if "TIME" not in header:
                    anomalies.append({"file": str(f), "issue": "missing TIME column"})
                    continue
                ti = header.index("TIME")
                data = []
                nonnumeric = 0
                bad_width = 0
                for row in reader:
                    if not row:
                        continue
                    if len(row) != len(header):
                        bad_width += 1
                        continue
                    data.append(row)
                    for j, v in enumerate(row):
                        if j == ti:
                            continue
                        if numeric(v) is None:
                            nonnumeric += 1
                if bad_width:
                    anomalies.append({"file": str(f), "issue": f"row width mismatch x{bad_width}"})
                times = [numeric(r[ti]) for r in data]
                times = [t for t in times if t is not None]
                if not times:
                    anomalies.append({"file": str(f), "issue": "no numeric TIME"})
                    continue
                if any(times[i] <= times[i - 1] for i in range(1, len(times))):
                    anomalies.append({"file": str(f), "issue": "TIME not strictly increasing"})
                diffs = [round(times[i] - times[i - 1], 6) for i in range(1, len(times))]
                row_meta = {"file": f.name, "severity": file_severity(f), "rows": len(data), "columns": len(header),
                            "timeStart": times[0], "timeEnd": times[-1],
                            "stepMin": min(diffs) if diffs else None, "stepMax": max(diffs) if diffs else None,
                            "stepMedian": statistics.median(diffs) if diffs else None,
                            "duplicateTimes": len(times) - len(set(times)), "nonNumericCells": nonnumeric,
                            "headerMismatch": len(header) != len(set(header))}
                file_rows.append(row_meta)
                rows_count.append(len(data)); starts.append(times[0]); ends.append(times[-1])
                steps.extend(diffs); severities.append(file_severity(f))
                for j, name in enumerate(header):
                    if j == ti:
                        continue
                    vals = [numeric(r[j]) for r in data]
                    present = [v for v in vals if v is not None]
                    agg = per_var[name]
                    agg["samples"] += 1
                    agg["cells"] += len(vals)
                    agg["missing"] += len(vals) - len(present)
                    if present:
                        s = summarize_values(present)
                        if s["constant"]:
                            agg["constant"] += 1
                        agg["min"] = min(agg["min"], s["min"])
                        agg["max"] = max(agg["max"], s["max"])
                        agg["ranges"].append(s["range"])
                        agg["stds"].append(s["std"])
                        denom = max(1e-12, abs(s["median"]))
                        agg["relativeRanges"].append(s["range"] / denom)
                    gv = global_var[name]
                    gv["availableSamples"] += 1
                    gv["cells"] += len(vals)
                    gv["missing"] += len(vals) - len(present)
                    if present:
                        s = summarize_values(present)
                        if s["constant"]:
                            gv["constantSamples"] += 1
                        gv["min"] = min(gv["min"], s["min"])
                        gv["max"] = max(gv["max"], s["max"])
                        gv["ranges"].append(s["range"])
                        gv["stds"].append(s["std"])
        scenario_vars = {}
        for name, a in per_var.items():
            med_range = statistics.median(a["ranges"]) if a["ranges"] else None
            med_std = statistics.median(a["stds"]) if a["stds"] else None
            scenario_vars[name] = {
                "samples": a["samples"], "constantSamples": a["constant"], "constantRatio": a["constant"] / a["samples"] if a["samples"] else None,
                "missing": a["missing"], "missingRatio": a["missing"] / a["cells"] if a["cells"] else None,
                "min": a["min"] if a["min"] != math.inf else None, "max": a["max"] if a["max"] != -math.inf else None,
                "medianRange": med_range, "medianStd": med_std,
                "medianRelativeRange": statistics.median(a["relativeRanges"]) if a["relativeRanges"] else None,
            }
        scenario_out[d.name] = {
            "meta": SCENARIOS.get(d.name, {"type": "unknown", "severity_unit": None, "severity_source": None}),
            "fileCount": len(files), "severityValues": sorted(set(s for s in severities if s is not None)),
            "severityMin": min([s for s in severities if s is not None], default=None),
            "severityMax": max([s for s in severities if s is not None], default=None),
            "time": {
                "rowsMin": min(rows_count) if rows_count else None, "rowsMax": max(rows_count) if rows_count else None,
                "startMin": min(starts) if starts else None, "startMax": max(starts) if starts else None,
                "endMin": min(ends) if ends else None, "endMax": max(ends) if ends else None,
                "stepMin": min(steps) if steps else None, "stepMax": max(steps) if steps else None,
                "stepMedian": statistics.median(steps) if steps else None,
            },
            "files": file_rows,
            "variables": scenario_vars,
        }
    global_out = {}
    for name, a in global_var.items():
        n = a["availableSamples"]
        global_out[name] = {
            "documented": name in variables,
            "label": variables.get(name, {}).get("label"),
            "unit": variables.get(name, {}).get("unit"),
            "source": variables.get(name, {}).get("source"),
            "availableSamples": n,
            "missing": a["missing"],
            "cells": a["cells"],
            "missingRatio": a["missing"] / a["cells"] if a["cells"] else None,
            "constantRatio": a["constantSamples"] / n if n else None,
            "observedMin": a["min"] if a["min"] != math.inf else None,
            "observedMax": a["max"] if a["max"] != -math.inf else None,
            "medianRange": statistics.median(a["ranges"]) if a["ranges"] else None,
            "medianStd": statistics.median(a["stds"]) if a["stds"] else None,
        }
    return {
        "root": str(op_dir), "fileCount": sum(len(list((op_dir / d).glob("*.csv"))) for d in [p for p in op_dir.iterdir() if p.is_dir()]),
        "scenarios": scenario_out, "variables": global_out,
        "headerVariants": [
            {
                "columns": len(k),
                "count": v,
                "example": header_examples.get(k),
                "extraColumns": [x for x in k if x != "TIME" and x not in variables],
            }
            for k, v in headers_seen.most_common()
        ],
        "headers": [list(k) for k in headers_seen],
        "anomalies": anomalies[:200], "anomalyCount": len(anomalies),
    }


def audit_dose(root: Path):
    dose_dir = root / "Dose_csv_data"
    if not dose_dir.exists():
        return {"exists": False}
    files = sorted(dose_dir.rglob("*.csv"))
    sample = None
    if files:
        with files[0].open("r", encoding="utf-8-sig", newline="") as fh:
            r = csv.reader(fh)
            header = next(r, [])
            n = sum(1 for _ in r)
            sample = {"file": str(files[0].relative_to(root)), "columns": header, "rows": n}
    return {"exists": True, "fileCount": len(files), "sample": sample}


def audit_variable_power(root: Path):
    vp = root / "Variable_Power_Data"
    if not vp.exists():
        return {"exists": False}
    manifest = []
    mf = vp / "manifest.csv"
    if mf.exists():
        with mf.open("r", encoding="utf-8-sig", newline="") as fh:
            manifest = list(csv.DictReader(fh))
    try:
        import pyodbc
    except Exception:
        pyodbc = None
    dirs = []
    for d in sorted([p for p in vp.iterdir() if p.is_dir()], key=lambda p: p.name):
        txt = d / "case1.txt"
        mdb = d / "case1.mdb"
        profile = {"readable": False}
        if pyodbc and mdb.exists():
            try:
                cn = pyodbc.connect(f"Driver={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={mdb};ReadOnly=True", timeout=5)
                cur = cn.cursor()
                cur.execute("SELECT * FROM PlotData")
                cols = [x[0] for x in cur.description]
                data = cur.fetchall()
                cn.close()
                ti = cols.index("TIME")
                times = [float(r[ti]) for r in data]
                diffs = [round(times[i] - times[i - 1], 6) for i in range(1, len(times))]
                def col_stats(name):
                    if name not in cols:
                        return None
                    vals = [float(r[cols.index(name)]) for r in data if r[cols.index(name)] is not None]
                    return summarize_values(vals)
                profile = {
                    "readable": True,
                    "columns": len(cols),
                    "rows": len(data),
                    "timeStart": times[0] if times else None,
                    "timeEnd": times[-1] if times else None,
                    "stepMin": min(diffs) if diffs else None,
                    "stepMax": max(diffs) if diffs else None,
                    "duplicateTimes": len(times) - len(set(times)),
                    "P": col_stats("P"),
                    "TAVG": col_stats("TAVG"),
                    "undocumentedColumns": [c for c in cols if c not in parse_readme_variables(root / "README.md") and c != "TIME"],
                }
            except Exception as e:
                profile = {"readable": False, "error": str(e)}
        dirs.append({
            "name": d.name,
            "mdb": str((d / "case1.mdb").relative_to(root)),
            "dose_mdb": str((d / "case1dose.mdb").relative_to(root)),
            "transientTextBytes": txt.stat().st_size if txt.exists() else None,
            "transientTextLines": len(txt.read_text(encoding="utf-8", errors="replace").splitlines()) if txt.exists() else None,
            "profile": profile,
        })
    return {"exists": True, "manifest": manifest, "directories": dirs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    root = Path(args.data_root)
    readme = root / "README.md"
    top = {}
    for d in sorted([p for p in root.iterdir() if p.is_dir()], key=lambda p: p.name):
        files = [p for p in d.rglob("*") if p.is_file()]
        top[d.name] = {"files": len(files), "bytes": sum(p.stat().st_size for p in files)}
    result = {
        "spec": "nppad-first-round-audit-v1",
        "generatedBy": "scripts/nppad/audit.py",
        "dataRoot": str(root),
        "source": {
            "repo": "https://github.com/thu-inet/NuclearPowerPlantAccidentData",
            "paper": "Qi et al., Scientific Data 9, 766 (2022), https://doi.org/10.1038/s41597-022-01879-1",
            "license": "MIT",
        },
        "inventory": {
            "topLevel": top,
            "operationCsv": audit_operation(root, readme) if (root / "Operation_csv_data").exists() else None,
            "doseCsv": audit_dose(root),
            "variablePower": audit_variable_power(root),
        },
        "notes": [
            "原始 Operation_csv_data 为 MDB 转 CSV；不修改原始数据。",
            "原始事故注入时刻：论文说明事故在全功率运行 20 s 时注入，采样步长 10 s；个别扩展场景见 Variable_Power_Data/manifest.csv。",
            "文件夹 Normal 与 README 表 1 的 NORM 命名不一致，本审计以实际目录 Normal 为准。",
            "文件编号按 README 为严重程度；RI 使用负编号表示插入方向，不能简单取绝对值。",
        ],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    op = result["inventory"]["operationCsv"]
    print(f"wrote {out}")
    if op:
        print(f"scenarios={len(op['scenarios'])} files={op['fileCount']} variables={len(op['variables'])} anomalies={op['anomalyCount']}")
        for name, s in op["scenarios"].items():
            t = s["time"]
            print(f"{name:8s} files={s['fileCount']:3d} rows={t['rowsMin']}-{t['rowsMax']} time={t['endMin']}-{t['endMax']} sev={s['severityMin']}..{s['severityMax']}")


if __name__ == "__main__":
    main()
