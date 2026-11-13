# TSConstructor2 系统总览（当前版）

> 文档状态：**CURRENT / canonical**（2026-11-13）  
> 当前工作分支：`1112`（基于 `main` 的 `43b43f2`）  
> 本文替代 `docs/current-system-guide.md` 与 `docs/IDEA_A_univariate_interactive_construction.md`。  
> 旧文已归档到 `docs/archive/`，仅作历史参考，不再作为当前实现或需求依据。

## 0. 一句话定位

TSConstructor2 是一个浏览器端的**单变量时序类别构造与实验工具**：用户从已有样本中取材，在时间轴上选区，叠加组件/编辑操作，形成可执行、可导出、可追溯的 recipe，并据此批量生成候选。

当前系统同时服务两类数据：

- UCR 一维数据集：Wafer、ECG5000；
- NPPAD 核电事故仿真数据：LOCA 热段事故的 P/TAVG 单变量工作空间。

## 1. 背景与研究问题

### 1.1 研究背景

- 目标类别样本稀缺、缺失，或目标条件在可用构造集中不存在。
- 纯随机增广缺少语义控制；黑盒生成器缺少细粒度编辑与可解释性。
- 需要把用户的领域知识转成**可检查、可复用、可泛化**的构造过程，而不是只生成一条“看起来像”的曲线。

### 1.2 当前研究问题

- **RQ1 表达**：用户如何通过区间选择、直接编辑与组件组合表达目标时序模式？
- **RQ2 泛化**：如何把一次编辑转成 recipe，并在不同基源/片段/参数下生成受控差异？
- **RQ3 检查**：哪些可视反馈能帮助判断候选是否符合目标、是否具有多样性、是否出现不自然接缝？

### 1.3 研究诚信

- 领域事实、数据事实、研究者解释、外部专家反馈必须分开记录。
- 本轮 NPPAD 研究的 A/B/C/D 分级见 `docs/case-study/nppad-domain-knowledge.md`。
- 没有真实专家反馈时，不得写成“专家认可”或“长期协同设计”。

## 2. 技术架构

```text
Vue 3 + Vite
├─ src/data/            数据集注册、UCR loader、NPPAD adapter
├─ src/store.js         会话状态、目标/素材/选区/配方/候选
├─ src/engine/
│  ├─ recipe.js         一维 recipe 执行与泛化
│  ├─ structures.js     几何结构检测（参考叠加层）
│  ├─ structureAdapter.js  统一结构实例
│  ├─ structureMatching.js 命名/自定义结构目标匹配
│  ├─ pca.js / embed.js / umapWrap.js
│  ├─ ops.js            mulberry32 / 余弦窗 / 时间映射
│  └─ metrics.js        统计与读数
├─ src/components/      UI 组件
└─ scripts/             评估、结构、NPPAD 预处理/审核
```

### 2.1 数据流

```text
数据集文件
  ↓
data adapter → samples[{id,class,values,metadata}]
  ↓
store.dataset / sampleIndex / rawValues
  ↓
目标类别 + 素材架 + 选区 + recipe steps
  ↓
runRecipe → stages / contribs / final values
  ↓
泛化轴 → candidates / batches
  ↓
候选查看 / 导出
```

### 2.2 关键契约

1. **目标类别是任务 scope**；切换目标会重建工作容器。
2. **投影基底按会话冻结**；PCA/t-SNE/UMAP 切换显式重算。
3. **读数走登记口径**；粗糙度、尾部差、结构计数等不自动决定“质量”。
4. **确定性**：随机使用 `mulberry32` 种子链。
5. **不静默失败**：不可执行的操作/匹配失败保留前值并记录原因。

## 3. 当前界面结构

### 3.1 两列 + 阶段

```text
Dock（数据集 / 目标 / 计数 / 撤销 / 导出 / 导入 / 记录 / 帮助）
┌─────────────────────────────┬──────────────────────────────────────┐
│ 左副列                       │ 右主列                                │
│ 阶段条                       │ 工作模板条                            │
│ 目标类别                     │ 编辑画布                              │
│ 类分布条                     │ 方法 + 配方                           │
│ 结构面（PCA/t-SNE/UMAP）     │ 泛化控制                              │
│ 参考素材架                   │ 生成条                                │
│ 样本列表                     │                                       │
└─────────────────────────────┴──────────────────────────────────────┘
```

- 当前 `1112` 基线的阶段按钮仍是「探索与定位 / 候选审查与检查」。
- 在 `1105` 分支上另有「构造（认知与编码）/ 验证与交付」以及 RulePanel/RuleBoard；**这些尚未合并到 1112**。
- 候选查看器目前仍是“临时候选查看器”，不是完整质量评价系统。

### 3.2 左副列

- **目标类别**：新建类别 / 缺类重建；确定后清空素材、配方、候选、选区（记录保留）。
- **类分布条**：按计数显示类别；可过滤样本列表。
- **结构面**：PCA/t-SNE/UMAP；点选/框选/拖拽/缩放/重拟合；显示素材与工作模板投影点。
- **参考素材架**：基源 / 片段 / 纹理角色可叠加；片段可拖拽区间；点击基源行可切换工作基源。
- **样本列表**：勾选加入素材架；按粗糙度/尾部差排序；点击展开样本仪。
  - NPPAD 时显示场景/变量/单位/时间范围，并增加 Severity 列。

### 3.3 右主列

- **工作模板条**：基源、配方摘要、目标；NPPAD 时显示场景/变量/单位/时间范围。
- **编辑画布**：选区、点拖拽、层叠结果、目标/克隆带、结构叠加、悬停读数。
  - NPPAD 时横轴显示真实秒（0–3000 s），而不是数组索引。
- **方法面板**：组件 / 编辑 / 素材入口。
- **配方面板**：步骤排序、启停、参数、源、落点、`vary`。
- **泛化控制**：基源替换、片段/纹理源替换、参数/位置/宽度扰动、残差注入。
- **生成条**：数量、seed、生成候选、导出全部批次。

## 4. 核心对象

| 对象 | 含义 |
| --- | --- |
| `target` | 目标类别/任务 scope；`new` 或 `missing` |
| `refs` | 素材架条目，含 sampleId、roles、seg |
| `activeBaseId` | 当前工作基源；可点击素材架切换 |
| `regions` | 多个选区，至少 3 点；操作区间/克隆落点 |
| `steps` | 有序 recipe 步骤；执行序 = 列表序 |
| `customStructures` | 用户从选区保存的自定义结构模板 |
| `activeTarget` | 当前操作目标：选区/命名结构/自定义结构 |
| `candidates` | 当前批候选 |
| `batches` | 本会话所有批次，用于全量导出 |
| `records` | 操作记录 |

## 5. Recipe 与编辑语义

### 5.1 操作步

- `component`：脉冲、平台、趋势、震荡、噪声。
- `deform`：点拖拽（高斯影响）。
- `warp`：区间时间形变。
- `erase`：端点保留的余弦桥接。
- `shift`：区间整体水平刚体平移，名称「平移」。
- `scale`：区间幅值缩放，支持羽化。
- `transplant`：从片段源克隆到落点。
- `texture`：借纹理源残差注入。

### 5.2 目标

- 选区目标：使用规范区间。
- 命名结构目标：按类型、相对位置、宽度、方向/强度重新匹配。
- 自定义结构目标：归一化模板 + 宽度缩放 + 相关性匹配。
- 目标匹配失败 → 步骤级失败，保留前值并记录原因；不静默回退绝对坐标。
- 同一目标 id 的步骤共享累计平移偏移；前序 `shift` 会使后续步骤自动跟随。

### 5.3 泛化

- 基源替换、片段/纹理源替换、参数扰动、锚点/位置变化、宽度变化、残差注入。
- 每条候选记录差异签名与 recipe 快照。
- 同 seed 同输入应可复现。

## 6. NPPAD 接入（1112 当前实现）

### 6.1 数据

- 数据源：NPPAD `Operation_csv_data/LOCA/`，100 个 severity 文件。
- 当前预处理变量：`P`（Press RCS，bar）、`TAVG`（Temp RCS average，°C）。
- 时间窗口：0–3000 s，10 s，301 点。
- 构造池：severity 1–44、56–100，共 89 个样本。
- Held-out：45–55，11 个样本；**不进入浏览器数据包**。
- 目标 severity：50（研究者构造目标，不是候选的真实仿真 severity）。

数据文件：

```text
public/data/nppad/
├─ manifest.json
├─ variables.json
├─ scenarios.json
└─ LOCA/
   ├─ P.json
   └─ TAVG.json
```

### 6.2 Adapter

- `src/data/nppad/`：加载 manifest/variables/当前变量文件，构建单变量 dataset。
- 浏览器只加载当前变量，不加载 15 GB 原始 MDB。
- 单场景只有一个 `LOCA` 类；NPPAD loader 不走 UCR `buildDataset` 的“至少 2 类”限制。
- 每个样本保留稳定 ID（`LOCA_001`…）、severity、sourceFile、301 点 values。

### 6.3 变量切换

- DockBar 变量下拉：`Press RCS (P) — bar`、`Temp RCS average (TAVG) — °C`。
- 保留：dataset、scenario、target、refs、activeBaseId、currentId。
- 清理：steps、regions、customStructures、activeTarget、preview、candidates、batches、undo。
- 重算：stats、yRange、PCA、结构检测。
- 旧异步请求/旧投影 worker 有 request token，不能覆盖新变量。
- 变量失败时保留旧变量并 toast。

### 6.4 导出

NPPAD 时 recipe/候选导出增加：

- datasetId / scenarioId / variableId / variableName / unit；
- sourceSampleIds / sourceSeverities；
- targetSeverity（50，附注“构造目标，非真实 severity”）；
- timeMapping（0–3000 s / 10 s / 301）；
- preprocessVersion。

## 7. 当前状态

### 7.1 已完成

- UCR 数据加载与 Wafer/ECG5000 回归。
- 目标类别、素材架、选区、结构叠加、recipe、泛化、候选查看与导出。
- NPPAD 数据审计（18 场景、1,217 CSV、96 个官方变量）。
- NPPAD 预处理（LOCA P/TAVG，构造池 89 样本）。
- NPPAD Adapter、变量切换、时间轴显示、导出元数据。
- Held-out 45–55 浏览器隔离。
- NPPAD 专用数据/状态测试。
- 第一轮 Case Study 方案与证据计划（尚未执行真实案例）。

### 7.2 通过验证

```text
npm run build        通过
node --test scripts/ 15/15 pass
python scripts/nppad/validation.py --root public/data/nppad
  → OK manifest/2 variables/89 construction samples; heldout absent
```

浏览器实测：

- NPPAD：89 样本、301 点、P/TAVG 切换。
- Wafer：1000 样本、2 类、152 点。
- ECG5000：500 样本、5 类、140 点。

### 7.3 已知边界

- 候选查看器仍是临时视图，没有完整质量评价/自动裁决。
- NPPAD 目前只接入 P/TAVG；其他 94 个变量未预处理。
- 单场景只含 `LOCA` 一个类；现有目标/缺类 UI 不能直接表达 severity 50 目标。
- 未执行 NPPAD Case Study；没有真实 recipe/候选/held-out 结果。
- 变功率扩展 11/12 场景存在时间断层，未接入。
- 1105 的 RulePanel/RuleBoard/采纳闭环/局部性等未合并到 1112。
- NPPAD 原始 MDB 15.17 GB 不进入浏览器；只使用预处理后的单变量文件。

## 8. 分支状态

| 分支 | 内容 |
| --- | --- |
| `main` | 稳定基线 + 数据/文档清理；不含 NPPAD、不含 1105 功能 |
| `1105` | 规则表 RulePanel、候选采纳、phase-2 RuleBoard、局部性核对、可量化规则自动判 |
| `1112` | 第一轮 NPPAD 审计 + 第二轮 NPPAD Adapter/变量工作空间；当前 NPPAD 工作分支 |

如果要把 1105 的规则/判据能力带入 NPPAD：先合并 1105，再重新执行 Wafer/ECG/NPPAD 回归；不要把 1112 当成已包含这些功能。

## 9. TODO / 计划

### P0：NPPAD Case Study 执行

1. 明确 severity 50 的构造目标表达方式（target class / target severity 元数据）。
2. 从构造池选择基源/片段/纹理，实际执行第一次 recipe。
3. 记录迭代、失败、修正；不要编造成功过程。
4. 冻结 recipe/候选后，使用 `scripts/nppad/evaluate-heldout.py` 对 held-out 45–55 做离线评估。
5. 整理截图、recipe、候选、评估 JSON/CSV、反思。

### P1：Adapter 完善

- 增加更多官方变量（先 audit + validation，再进入 public）。
- 处理单场景单类别与目标类别 UI 的冲突。
- 为 NPPAD 提供明确的数值约束 scope（目标 severity/变量级约束）。
- 评估变量切换时是否保留规则表文字（取决于是否合并 1105）。

### P2：系统闭环（若合并 1105）

- RulePanel/RuleBoard 与 NPPAD 变量切换整合。
- 候选采纳/局部性/自动判据在 NPPAD 上的验收。
- 避免旧变量 recipe/约束/核对记录残留。

### P3：数据扩展

- 变功率扩展时间断层核验与修复方案。
- 如需要，增加更多事故场景；必须重新做 held-out 隔离和审计。
- 明确 dose 数据的辅助用途，不默认与 Operation 合并。

## 10. 文件索引

### 数据与 adapter

- `src/data/datasets.js`
- `src/data/loader.js`
- `src/data/nppad/{index,metadata,parser}.js`
- `public/data/nppad/`

### 引擎

- `src/engine/recipe.js`
- `src/engine/structures.js`
- `src/engine/structureAdapter.js`
- `src/engine/structureMatching.js`
- `src/engine/pca.js`
- `src/engine/embed.js`
- `src/engine/umapWrap.js`
- `src/engine/ops.js`
- `src/engine/metrics.js`

### 状态与 UI

- `src/store.js`
- `src/App.vue`
- `src/components/DockBar.vue`
- `src/components/EditCanvas.vue`
- `src/components/NavList.vue`
- `src/components/SampleInstrument.vue`
- `src/components/RecipePanel.vue`
- `src/components/CandidateViewer.vue`

### NPPAD 文档

- `docs/research/nppad-data-audit.md`
- `docs/research/nppad-data-profile.json`
- `docs/research/nppad-data-contract.md`
- `docs/research/nppad-preprocessing.md`
- `docs/research/nppad-adapter-design.md`
- `docs/research/nppad-second-round-report.md`
- `docs/case-study/nppad-case-protocol.md`
- `docs/case-study/nppad-domain-knowledge.md`
- `docs/case-study/nppad-requirements.md`
- `docs/case-study/nppad-evidence-plan.md`

### 脚本

- `scripts/nppad/audit.py`
- `scripts/nppad/preprocess.py`
- `scripts/nppad/validation.py`
- `scripts/nppad/evaluate-heldout.py`
- `scripts/nppad-data.test.mjs`
- `scripts/nppad-store.test.mjs`

## 11. 文档治理

本文是当前 canonical 系统总览。  
`docs/current-system-guide.md` 与 `docs/IDEA_A_univariate_interactive_construction.md` 已归档到 `docs/archive/`：

- `current-system-guide` 主要描述 NPPAD 接入前的旧界面与阶段模型，已过时；
- `IDEA_A` 是早期研究概念稿，不是当前实现说明，也不是冻结需求；
- 新工作以本文 + `docs/research/` + `docs/case-study/` 为准。
- Git 历史仍保留旧文；归档目录可随时由用户删除。
