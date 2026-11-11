# NPPAD Adapter 设计（第二轮）

> 状态：**已实现**。本轮不包含 Case Study 执行，也不做候选质量评价。  
> 数据契约：`docs/research/nppad-data-contract.md`；预处理：`docs/research/nppad-preprocessing.md`。

## 1. 目标

把 NPPAD 多变量事故轨迹转换为现有 recipe/editor 可用的一维样本集合；不修改 `recipe.js` 的输入接口。

## 2. 模块

```text
src/data/nppad/
├─ index.js       # 入口：加载 manifest + variables + 当前变量
├─ metadata.js    # fetch JSON / manifest 校验
└─ parser.js      # 变量 doc → dataset；时间/长度/held-out 校验
```

### 浏览器加载链

```text
DATASETS['nppad'].file = /data/nppad/manifest.json
        ↓
loadNppadManifest
        ↓
/data/nppad/variables.json
        ↓
/data/nppad/LOCA/<variable>.json
        ↓
buildNppadDataset
        ↓
store.dataset + store.nppad
```

- 浏览器只加载当前变量文件；不加载其他变量。
- 原始 MDB/15 GB 数据不进入浏览器。
- `dataset.classes` 只有 `LOCA` 一个类；NPPAD loader 不走 `buildDataset` 的“至少 2 类”限制。
- `dataset.nppad` 保存 scenario/variable/unit/time/heldout 元数据。

## 3. 数据模型

```js
{
  id: "LOCA_001",
  class: "LOCA",
  values: [/* 301 个 P 值 */],
  severity: 1,
  sourceFile: "Operation_csv_data/LOCA/1.csv",
  variableId: "P"
}
```

`dataset.nppad`：

```js
{
  datasetId: "nppad",
  scenarioId: "LOCA",
  scenarioName: "Loss of Coolant Accident (Hot Leg)",
  variableId: "P",
  variableName: "Press RCS",
  unit: "bar",
  time: [0, 10, ..., 3000],
  timeMeta: { start: 0, end: 3000, step: 10, count: 301 },
  constructionPool: { severities: [1..44,56..100], count: 89 },
  heldout: { severities: [45..55], count: 11, inBrowser: false },
  preprocessVersion: "nppad-v1.0.0"
}
```

## 4. 变量切换生命周期

`store.setNppadVariable(variableId)`：

```text
检查变量可用
  ↓
nppadReqSeq++ / loading=true
  ↓
fetch 变量文件
  ↓
若 request 已过期 → 丢弃结果
  ↓
build dataset（同 89 个 ID、301 点）
  ↓
applyDataset（values/stats/yRange/PCA/basis）
  ↓
保留：dataset/scenario/target/refs/activeBaseId/currentId
  ↓
清理：steps/regions/customStructures/activeTarget/preview/candidates/batches/undo
  ↓
若后续分支包含规则表：保留规则文字，清空 mappedStepIds/核对记录（当前 1112 基线尚无规则表）
  ↓
loading=false / toast
```

- 旧异步 basis worker 有 `basisSeq` token，避免覆盖新变量。
- 变量文件失败时保留旧变量并 toast；不把旧变量数据替换成空。
- 保留 refs 的前提：所有变量共享同一 301 点时间索引；preprocess 已保证。
- 数值约束/旧编辑状态随旧变量清理；目标场景文本保留。

## 5. UI

- `DockBar.vue`：NPPAD 时显示变量下拉，格式 `Name (ID) — unit`，切换时调用 `setNppadVariable`。
- `NavList.vue`：显示场景/变量/单位/时间范围；增加 severity 列。
- `SampleInstrument.vue`：显示样本 ID、scenario、variable/unit、severity、时间范围；横轴显示秒。
- `EditCanvas.vue`：横轴使用 `dataset.nppad.time`，显示 0、500、…、3000 s；悬停读数显示秒。
- `App.vue`：工作模板条显示 NPPAD 场景/变量/单位/时间范围。

## 6. 导出

`exportRecipe` / `exportCandidates` / `exportAllBatches` 增加：

- `nppad.datasetId/scenarioId/variableId/variableName/unit`
- `nppad.sourceSampleIds/sourceSeverities`
- `nppad.targetSeverity`（50，研究者构造目标，不是候选真实 severity）
- `nppad.targetSeverityNote`
- `nppad.timeMapping`
- `nppad.preprocessVersion`
- 每个候选增加 `sourceSampleIds/sourceSeverities`

候选不会因目标为 50 而被标成 PCTRAN severity 50 的真实仿真结果。

## 7. Held-out 隔离

- `public/data/nppad` 只包含 construction pool 89 个样本。
- `manifest.heldout.inBrowser=false`。
- parser 再次拒绝 severity 45–55。
- 浏览器端无法从 `public/data/nppad` 读取 45–55 的 values。
- `scripts/nppad/validation.py` 检查 manifest/变量文件/checksum/301 点/held-out 缺失。

## 8. 限制

- 目前只预处理 P、TAVG；其他变量需要先扩展 preprocess + validation。
- 单变量 P/TAVG 不保证与流量、水位、温度等物理一致。
- 未修改 `recipe.js` / `structures.js`。
- 未执行 Case Study，不能声称构造结果已经完成。
