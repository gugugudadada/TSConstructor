#!/usr/bin/env python3
"""NPPAD held-out 独立离线评估。

只在构造结果冻结后运行；不进入构造阶段，不反馈给编辑器。
读取导出的候选 JSON + 原始 held-out CSV，输出 MAE/RMSE/关键节点误差。
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def read_series(path: Path, variable: str):
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))[:301]
    if len(rows) != 301:
        raise SystemExit(f"{path} 不足 301 行")
    for i, r in enumerate(rows):
        if abs(float(r["TIME"]) - i * 10) > 1e-9:
            raise SystemExit(f"{path} 时间网格错误")
    return [float(r[variable]) for r in rows]


def metrics(candidate, target, times):
    n = min(len(candidate), len(target))
    diffs = [candidate[i] - target[i] for i in range(n)]
    mae = sum(abs(x) for x in diffs) / n
    rmse = (sum(x * x for x in diffs) / n) ** 0.5
    points = {}
    for t in (0, 500, 1000, 1500, 2000, 2500, 3000):
        i = min(n - 1, t // 10)
        points[str(t)] = {"candidate": candidate[i], "target": target[i], "error": candidate[i] - target[i]}
    return {
        "mae": mae,
        "rmse": rmse,
        "bias": sum(diffs) / n,
        "maxAbsError": max(abs(x) for x in diffs),
        "initialError": candidate[0] - target[0],
        "endError": candidate[n - 1] - target[n - 1],
        "minCandidate": min(candidate),
        "minTarget": min(target),
        "points": points,
        "n": n,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True, help="导出的 candidates JSON")
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--target-severity", type=int, default=50)
    ap.add_argument("--out", default="artifacts/nppad-heldout-eval.json")
    args = ap.parse_args()
    payload = json.loads(Path(args.candidate).read_text(encoding="utf-8"))
    npmeta = payload.get("nppad") or {}
    variable = npmeta.get("variableId") or "P"
    scenario = npmeta.get("scenarioId") or "LOCA"
    target_sev = args.target_severity
    data_root = Path(args.data_root)
    target_path = data_root / "Operation_csv_data" / scenario / f"{target_sev}.csv"
    if not target_path.exists():
        raise SystemExit(f"target severity file missing: {target_path}")
    target = read_series(target_path, variable)
    # 简单 severity 线性插值基线（50 时取 45/55 均值；其他目标取最近两端中点省略）
    baseline = None
    if target_sev == 50:
        left = read_series(data_root / "Operation_csv_data" / scenario / "45.csv", variable)
        right = read_series(data_root / "Operation_csv_data" / scenario / "55.csv", variable)
        baseline = [(a + b) / 2 for a, b in zip(left, right)]

    rows = []
    for c in payload.get("candidates", []):
        vals = c.get("values")
        if not isinstance(vals, list) or len(vals) < 301:
            continue
        m = metrics([float(x) for x in vals[:301]], target, None)
        rows.append({
            "candidateId": c.get("id"),
            "sourceSampleIds": c.get("sourceSampleIds", []),
            "sourceSeverities": c.get("sourceSeverities", []),
            **m,
            "linearBaseline": metrics(baseline, target, None) if baseline else None,
        })
    out = {
        "kind": "nppad-heldout-evaluation",
        "candidateFile": str(Path(args.candidate)),
        "scenario": scenario,
        "variable": variable,
        "targetSeverity": target_sev,
        "targetSource": str(target_path),
        "heldoutNote": "held-out 仅用于冻结后评估；不得在构造阶段反馈",
        "candidates": rows,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    csv_path = out_path.with_suffix(".csv")
    if rows:
        keys = ["candidateId", "mae", "rmse", "bias", "maxAbsError", "initialError", "endError", "minCandidate", "minTarget"]
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k) for k in keys})
    print(f"wrote {out_path} ({len(rows)} candidates)")
    if rows:
        for r in rows:
            print(f"{r['candidateId']}: MAE={r['mae']:.3f} RMSE={r['rmse']:.3f} endErr={r['endError']:.3f}")


if __name__ == "__main__":
    main()
