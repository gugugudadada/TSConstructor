# NPPAD 第二轮交付报告

> 状态：**NPPAD Adapter + 单变量工作空间已接入；未执行 Case Study，不做候选质量评分**。  
> 基线：`1112`，第二轮代码提交 `7b2ed42`。  
> 数据契约：`docs/research/nppad-data-contract.md`。

## 1. 修改的文件

| 文件 | 修改 |
| --- | --- |
| `src/App.vue` | 工作模板条显示 NPPAD 场景/变量/单位/时间 |
| `src/components/DockBar.vue` | NPPAD 变量下拉 + 切换 |
| `src/components/EditCanvas.vue` | 横轴显示真实秒；悬停读数显示秒 |
| `src/components/NavList.vue` | NPPAD 场景/变量/时间提示；Severity 列 |
| `src/components/SampleInstrument.vue` | 样本级 scenario/severity/variable/unit/time |
| `src/data/datasets.js` | 注册 `nppad` 数据集 |
| `src/store.js` | NPPAD 加载分支；变量切换生命周期；异步 token；NPPAD 导出元数据 |
| `src/style.css` | 变量下拉样式 |
| `docs/case-study/nppad-case-protocol.md` | 接入状态与数据契约引用 |
| `docs/case-study/nppad-evidence-plan.md` | 预处理产物状态更新 |

## 2. 新增的文件

### Adapter

- `src/data/nppad/index.js`
- `src/data/nppad/metadata.js`
- `src/data/nppad/parser.js`

### 浏览器数据

- `public/data/nppad/manifest.json`
- `public/data/nppad/variables.json`
- `public/data/nppad/scenarios.json`
- `public/data/nppad/LOCA/P.json`
- `public/data/nppad/LOCA/TAVG.json`

### 预处理与验证

- `scripts/nppad/preprocess.py`
- `scripts/nppad/validation.py`
- `scripts/nppad/evaluate-heldout.py`
- `scripts/nppad-data.test.mjs`
- `scripts/nppad-store.test.mjs`

### 文档与截图

- `docs/research/nppad-data-contract.md`
- `docs/research/nppad-adapter-design.md`
- `docs/research/nppad-preprocessing.md`
- `docs/research/assets/nppad-ui.png`

## 3. Adapter 架构

```text
DockBar 变量选择
    ↓
store.setNppadVariable(varId)
    ↓
loadNppadVariableDoc(manifest, varId, base)
    ↓
buildNppadDataset(manifest, variables.json, variableDoc)
    ↓
dataset { classes:[LOCA], samples:89×301, nppad metadata }
    ↓
applyDataset + PCA + yRange
    ↓
保留 refs/target/activeBase；清理 steps/regions/candidates/undo
```

- 浏览器只加载当前变量文件；不加载其他变量。
- 不把 Dose 数据当作 Operation 数据。
- `values` 仍是现有 recipe/editor 使用的一维数组。
- 单场景只有一个 `LOCA` 类，NPPAD loader 绕过 `buildDataset` 的“至少 2 类”限制。
- 原始 CSV 不修改；浏览器数据是 89 个构造池样本。

## 4. 实际预处理统计

```text
LOCA 原始文件：100（severity 1–100 全部存在）
构造池：89（1–44, 56–100）
Held-out：11（45–55）——不进入 public
每样本：301 点，0–3000 s，10 s
变量：P（bar）、TAVG（°C）
P/TAVG 缺失：0
```

产物：

```text
manifest.json       15,366 bytes
scenarios.json       1,486 bytes
variables.json         440 bytes
LOCA/P.json         495,252 bytes
LOCA/TAVG.json      494,540 bytes
```

校验结果：

```text
OK manifest/2 variables/89 construction samples; heldout absent
```

## 5. 变量切换状态流程

```text
选择新变量
  ↓
检查 variableFiles
  ↓
nppadReqSeq++ / loading=true
  ↓
fetch 变量文件
  ↓
过期请求丢弃
  ↓
替换 89 个样本 values（ID/301 点/time 不变）
  ↓
重算 stats / yRange / PCA / basis
  ↓
保留 dataset/scenario/target/refs/activeBaseId/currentId
  ↓
清理 steps/regions/customStructures/activeTarget/preview/candidates/batches/undo
  ↓
loading=false + toast
```

- `basisSeq` token 防止旧投影 worker 覆盖新变量。
- 变量读取失败：保留旧变量并 toast，不静默替换。
- P ↔ TAVG 往返测试通过。

## 6. UI 改动截图

![NPPAD UI](assets/nppad-ui.png)

文件：`docs/research/assets/nppad-ui.png`。

截图可见：

- 数据集：`NPPAD · LOCA · Press RCS (bar)`
- 变量下拉：`Press RCS (P) — bar`
- 工作模板：`LOCA · Press RCS (bar) · 0–3000s`
- 样本列表：89 条、Severity 列、P/TAVG 元信息
- 画布横轴：0、500、1000、1500、2000、2500、3000 s

## 7. Wafer / ECG5000 回归

浏览器实测：

| 数据集 | 样本数 | 类数 | 长度 | 错误 |
| --- | ---: | ---: | ---: | --- |
| Wafer | 1000 | 2 | 152 | 无 |
| ECG5000 | 500 | 5 | 140 | 无 |

自动化：

- `npm run build`：通过
- `node --test scripts/`：**15/15 pass**
  - 其中 NPPAD 数据测试 4 个
  - NPPAD 状态切换测试 1 个
  - 原有结构测试 10 个

## 8. NPPAD 加载与操作测试

通过 `window.__t2` 浏览器实测：

- 加载 NPPAD：89 个样本、1 个 `LOCA` 类、301 点
- 变量下拉：`Press RCS (P) — bar`、`Temp RCS average (TAVG) — °C`
- P → TAVG：
  - values 变为 TAVG（首值 310）
  - steps/regions/candidates/activeTarget 清空
  - refs/activeBase/target 保留
- TAVG → P：恢复 P，refs 仍保留
- 生成 1 条候选：301 点，`baseId=LOCA_010`
- 导出候选 JSON：
  - `nppad.targetSeverity=50`
  - `nppad.sourceSeverities=[10]`
  - `nppad.timeMapping={start:0,end:3000,step:10,count:301}`
  - 每个候选带 `sourceSampleIds/sourceSeverities`
  - 没有把候选标成真实 PCTRAN severity 50

## 9. Held-out 隔离证明

- `public/data/nppad` 只含 89 个构造池样本；severity 45–55 的 values 不在浏览器包。
- 浏览器实际样本 severity：最小 1、最大 100，45–55 列表为空。
- `scripts/nppad/validation.py` 检查：
  - manifest 构造池 89
  - heldout 11、`inBrowser=false`
  - 变量文件不含 heldout severity
  - 每个变量 89 样本 × 301 点
  - checksum 匹配
- 输出：`OK manifest/2 variables/89 construction samples; heldout absent`
- 独立评估脚本 `scripts/nppad/evaluate-heldout.py` 只在冻结后读取原始 held-out CSV，输出 MAE/RMSE/关键节点误差；本轮未把它接入编辑器。

## 10. 尚未解决

- 当前只预处理 P、TAVG；其他 94 个官方变量尚未进入浏览器包。
- 单场景只有 `LOCA` 一个类；目标类别/缺类重建 UI 不适合表达“severity 50 构造目标”，需在 Case Study 执行前确定目标表达方式（targetSeverity 目前只在导出元数据）。
- 变量切换是否保留规则表文字尚未在本分支生效（1112 基线无 1105 的规则表）；若合并规则功能，应保留文字、清空 mappedStepIds/核对记录。
- `targetSeverity=50` 是构造目标，不是候选真实仿真 severity；不能声称候选是 PCTRAN severity 50。
- 未执行真实 Case Study；没有实际 recipe/候选/held-out 结果，不能声称构造效果。
- 变功率扩展 11/12 场景时间断层未解决，本轮未接入。
- NPPAD 原始 MDB 15.17 GB 未进入仓库/浏览器。

## 11. Git diff 与提交

```text
7b2ed42 feat: add NPPAD adapter and single-variable workspace
```

统计：

```text
27 files changed, 2026 insertions(+), 35 deletions(-)
```

主要新增文件：

```text
src/data/nppad/{index,metadata,parser}.js
public/data/nppad/{manifest,variables,scenarios}.json
public/data/nppad/LOCA/{P,TAVG}.json
scripts/nppad/{preprocess,validation,evaluate-heldout}.py
scripts/nppad-data.test.mjs
scripts/nppad-store.test.mjs
docs/research/{nppad-data-contract,nppad-adapter-design,nppad-preprocessing}.md
docs/research/assets/nppad-ui.png
```

未纳入提交的用户文件：

```text
docs/meeting/1105/1105.md
docs/meeting/1105/nppad.md
docs/review/20261021-stageAB/
docs/review/20261112-plan/
docs/review/20261221-stageAB/* deletions
```

本轮未 push。
