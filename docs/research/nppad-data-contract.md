# NPPAD 数据契约（第二轮冻结）

> 状态：**FROZEN for implementation**。  
> 本契约基于本轮重新检查：`Operation_csv_data/LOCA/` 100 个文件全部存在，1–100 连续；每个文件前 301 点严格为 `0, 10, …, 3000 s`；P/TAVG 列存在且单位为 bar/°C。  
> 数据源：`D:\learn\project\dataset\NuclearPowerPlantAccidentData-main`  
> 原始论文：Qi et al., Scientific Data 9:766 (2022), DOI `10.1038/s41597-022-01879-1`。

## 1. 标识

| 字段 | 值/规则 | 示例 |
| --- | --- | --- |
| Dataset ID | `nppad` | `nppad` |
| Dataset name | `NPPAD · LOCA · P`（按变量显示时更新） | — |
| Scenario ID | `LOCA` | `LOCA` |
| Scenario name | Loss of Coolant Accident (Hot Leg) | — |
| Sample ID | `LOCA_<3位severity>`，构造池样本保持稳定 | `LOCA_001`、`LOCA_044`、`LOCA_056` |
| Severity | 文件名整数；50 = 50% of 100 cm² reference break area | 50 |
| Variable ID | 官方缩写 | `P`、`TAVG` |
| Variable name | 官方英文名 | Press RCS / Temp RCS average |
| Unit | 官方单位 | bar / °C |

注意：

- **severity 不是类别标签**；className 统一为 `LOCA`。
- **severity 50 不是行业通用的“中等严重程度”等级**，只是本数据集 50% of 100 cm² 的设定。
- 样本 ID 不因变量切换改变。
- 不将多个变量拼接为一条序列。

## 2. 时间

| 字段 | 值 |
| --- | --- |
| original time | 每样本 CSV 的 `TIME` 秒 |
| window start | 0 s |
| window end | 3000 s |
| step | 10 s |
| point count | 301 |
| processed time | `0, 10, …, 3000` |
| mapping | `processedIndex i ↔ originalTime[i]`，原始索引 0–300 对应 0–3000 s |
| event time | **不假定 0 s 是事故注入**；原文说明事故在 20 s 注入，但本契约只记录原始 TIME，不把 20 s 硬编码为所有样本事件 |

处理规则：

- 仅取 `0 ≤ TIME ≤ 3000`；每个 LOCA 文件均满足 301 点。
- **不进行二次插值**；如果某样本不满足 301 点/10 s 网格，停止该样本并报错。
- 不截取前 150 点；不把索引轴当秒。
- 对原始时间不做归一化。

## 3. 原始来源与预处理

| 字段 | 值 |
| --- | --- |
| original source root | `Operation_csv_data/LOCA/<severity>.csv` |
| original columns | `TIME` + 官方 96 变量 |
| preprocess version | `nppad-v1.0.0` |
| construction pool | severity `1–44`, `56–100`（89 个样本） |
| held-out pool | severity `45–55`（11 个样本） |
| main target | severity 50（仅评估） |
| auxiliary checks | 45, 55；可选 46–49、51–54 |
| held-out in browser | **禁止** |
| dose data | 不进入本轮 Operation Adapter |

## 4. 缺失值策略

- 读取时 `NaN/Inf/非数值` 即为无效值。
- 当前 LOCA P/TAVG 在 0–3000 s 内无缺失；若未来变量有缺失：
  - 缺失段 ≤ 1 个采样点且两侧有值：记录 `imputed`，不静默；
  - 更长缺失：拒绝该样本进入工作集；
  - 不允许默认零填充/线性插值掩盖。
- 保留 `missing` 元数据（本版本为 0）。

## 5. 变量选择（本轮启用）

| Variable ID | Name | Unit | 文件 |
| --- | --- | --- | --- |
| `P` | Press RCS | bar | `public/data/nppad/LOCA/P.json` |
| `TAVG` | Temp RCS average | °C | `public/data/nppad/LOCA/TAVG.json` |

变量选择只显示已预处理的变量；若后续扩展，必须先完成对应变量的离线验证，不能硬编码单位。

## 6. 数据版本与产物

```text
public/data/nppad/
├─ manifest.json       # dataset/scenario/source pool/heldout count/time/config
├─ variables.json      # P/TAVG dictionary
├─ scenarios.json      # LOCA metadata
└─ LOCA/
   ├─ P.json           # 89 construction-pool samples × 301
   └─ TAVG.json
```

- `manifest.json` 只写 held-out 的 severity 范围/计数，不写 held-out 样本 values/source IDs。
- 每个变量文件包含 `time: [0..3000]` 与样本 `{id, severity, sourceFile, values[301]}`。
- 不生成包含全部变量/全部样本的巨型 JSON。
- 浏览器只加载当前变量文件。

## 7. 导出元数据

Recipe/候选导出必须包含：

```json
{
  "datasetId": "nppad",
  "scenarioId": "LOCA",
  "variableId": "P",
  "variableName": "Press RCS",
  "unit": "bar",
  "sourceSampleIds": [],
  "sourceSeverities": [],
  "targetSeverity": 50,
  "timeMapping": { "start": 0, "end": 3000, "interval": 10, "count": 301 },
  "preprocessVersion": "nppad-v1.0.0"
}
```

- `targetSeverity` 只是构造目标，不等于候选的真实仿真 severity。
- 候选不得标称为 PCTRAN severity 50 的真实仿真结果。
- `sourceSeverities` 记录实际来源 severity（可能多个）。

## 8. 完整性检查（实现前）

- [x] LOCA 文件 1–100 全部存在。
- [x] 每个文件前 301 点严格递增、步长 10、起点 0、终点 3000。
- [x] P 与 TAVG 列存在于 LOCA 97 列模板。
- [x] 构造池 89 个、held-out 11 个。
- [x] P/TAVG 在 0–3000 s 无缺失（待 preprocess 再断言）。
- [x] held-out 不进入 public 数据包。
- [x] 没有把 Dose 数据混入 Operation。
- [x] 原始数据不修改。
