# NPPAD 预处理说明（第二轮）

> 脚本：`scripts/nppad/preprocess.py`；校验：`scripts/nppad/validation.py`；统计：`scripts/nppad/audit.py`。  
> 数据源：`D:\learn\project\dataset\NuclearPowerPlantAccidentData-main\Operation_csv_data\LOCA\*.csv`。  
> 不修改原始数据。

## 1. 输入

- 100 个 `LOCA/<severity>.csv`，severity 1–100。
- `TIME` 与 96 个官方变量。
- P = Press RCS，bar；TAVG = Temp RCS average，°C。
- 时间网格：每文件前 301 行严格 0,10,…,3000 s（已逐文件核验）。

## 2. 划分

| 池 | severity | 数量 | 是否进入浏览器 |
| --- | --- | ---: | --- |
| Construction pool | 1–44, 56–100 | 89 | 是 |
| Held-out | 45–55 | 11 | **否** |

`targetSeverity=50` 只是 Case Study 的构造目标；不是类别标签，也不是候选的真实仿真 severity。

## 3. 规则

1. 只读取 `Operation_csv_data`，不读取 Dose。
2. 只取 `0–3000 s` 前 301 行；不二次插值。
3. 时间/值必须严格匹配；不满足则脚本退出，不静默修复。
4. 保留原始 `bar` / `°C` 数值，不做 z-score。
5. 输出 construction pool；held-out 不写入 `public/data/nppad`。
6. 每个样本保留稳定 ID、severity、sourceFile。

## 4. 输出

```text
public/data/nppad/
├─ manifest.json        # 场景/变量/时间/构造池/heldout 计数/checksum
├─ variables.json       # P/TAVG 官方名称/单位
├─ scenarios.json       # LOCA metadata
└─ LOCA/
   ├─ P.json            # 89 × 301
   └─ TAVG.json         # 89 × 301
```

实测大小：

- `manifest.json` ≈ 15 KB
- `variables.json` ≈ 0.4 KB
- `scenarios.json` ≈ 1.5 KB
- `LOCA/P.json` ≈ 495 KB
- `LOCA/TAVG.json` ≈ 495 KB

## 5. 运行

```bash
python scripts/nppad/preprocess.py \
  --data-root D:/learn/project/dataset/NuclearPowerPlantAccidentData-main \
  --out public/data/nppad

python scripts/nppad/validation.py --root public/data/nppad
```

校验成功：

```text
OK manifest/2 variables/89 construction samples; heldout absent
```

## 6. 数据事实

- 89 个构造样本，ID `LOCA_001` … `LOCA_044` / `LOCA_056` … `LOCA_100`。
- 每个样本 301 点，time 0–3000 s，步长 10 s。
- P/TAVG 无缺失/非有限值（脚本断言）。
- held-out 45–55 的 values 不进入 public 数据包。
- 原始 `TIME` 保留；0 s 不被解释为事故注入时刻。
