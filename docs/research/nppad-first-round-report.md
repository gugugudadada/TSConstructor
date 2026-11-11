# NPPAD 第一轮调研与设计总报告

> 状态：**Stage A 数据审查 + Stage B 案例设计完成；未修改现有业务代码**。  
> 本轮只新增离线审计脚本、数据统计和设计文档。  
> 数据根目录：`D:\learn\project\dataset\NuclearPowerPlantAccidentData-main`  
> 分支：`1112`（基于 `main`）

## A. 系统兼容性审计

### A.1 可以直接复用

- **recipe 引擎**：`src/engine/recipe.js` 的 `applyStep/instantiateSteps/runRecipe` 仍按一维数组工作；NPPAD 只需要把选定变量压成一维 `values`。
- **结构检测/匹配**：`structures.js`、`structureAdapter.js`、`structureMatching.js` 对一维序列工作；NPPAD 不需要改检测逻辑。
- **投影**：PCA/t-SNE/UMAP 已支持任意等长一维样本；变量切换后重算即可。
- **UI 主流程**：目标类别、素材架、编辑画布、配方面板、泛化、候选查看、导出均可复用。
- **规则表/判据板**：本轮已实现的 rules/ruleBoard 与数据集无关，可继续用于 NPPAD。

### A.2 必须新增/修改

| 文件/层 | 现状 | NPPAD 所需 |
| --- | --- | --- |
| `src/data/datasets.js` | 只有 Wafer/ECG 的 UCR 文本 | 注册 NPPAD 数据集和入口 |
| `src/data/loader.js` | `parseTxt` + `buildDataset`：要求等长、至少 2 类 | 新增 NPPAD manifest/单变量 loader；允许单场景/单类别或绕过“至少 2 类”限制 |
| `src/store.js` | `init` 直接 fetch 单个文件并 buildDataset；只有 dataset 级状态 | 新增 NPPAD 场景/变量/时间/源集状态；变量切换重建工作区 |
| `EditCanvas.vue` | 横轴显示数组索引 | 显示实际秒/事件相对秒；保留索引→时间映射 |
| `SampleInstrument.vue` / `NavList.vue` | 只显示一维 values | 显示变量名、单位、severity、时间范围 |
| `DockBar.vue` | 数据集菜单固定 UCR | 增加 NPPAD 场景/变量入口或二级选择 |
| 导出/导入 | 只带 values/recipe/baseIds | 增加 dataset/scenario/variable/severity/timeMapping/preprocessVersion |

### A.3 关键兼容风险

1. `buildDataset` 要求 ≥2 类。NPPAD 主案例若只加载 LOCA，只有一个 scenario 类，会直接报错。**NPPAD loader 不能直接复用这个限制**；应单独构建 dataset，或在 manifest 里用 severity band 作为类别。
2. 现有 store 只保存 `values`，没有 `time`。NPPAD 的 10 s 步长与 0–3,000 s 窗口必须显式保存；否则用户会把索引误当秒。
3. 切换物理变量必须清空 `refs/steps/regions/activeTarget/candidates`，否则旧 P 的 recipe 会被错误应用到 TAVG。可以复用 `onTargetChanged` 的重建思路，但变量切换是否保留 rules 需裁决。
4. 不能把 15.17 GB 原始 MDB 放进浏览器；必须先离线转成单变量、单场景的小文件。
5. `Variable_Power_Data` 的 MDB 虽然可读，但 11/12 条存在 0 s 后时间断层；不能直接进入本轮主案例。

## B. 数据审查结论

完整审计见 `docs/research/nppad-data-audit.md`，机器统计见 `docs/research/nppad-data-profile.json`。

### B.1 规模

- 18 个运行/事故工况，1,217 个 `Operation_csv_data` 文件。
- 96 个官方运行变量 + `TIME`；25 个 SLBIC 文件额外有 3 个未文档化恒零列。
- 原始 MDB 3,651 个文件、约 15.17 GB；运行 CSV 0.59 GB；剂量 CSV 0.09 GB。
- `Variable_Power_Data` 12 个场景、39 个文件、0.10 GB。

### B.2 数据质量

- 1,217 个 CSV 全部可解析；无缺失/NaN/Inf/非数值、无重复时间、无时间倒序；步长全部 10 s。
- 不同文件结束时间 100–7,200 s；LOCA 为 3,010–4,740 s，行数 302–475。
- 25 个 SLBIC 文件（1–25）多出 `WPCS/WPMU/WPFW`，25 个样本全部恒零，README 未记录；适配层必须 warning + 丢弃。
- `WLR` 83.6%、`LVCR` 85.1% 样本恒定；`LVCR` 出现负值；`DNBR` 极端值 13,525。
- 变功率扩展 11/12 场景存在 0 s 后大跨度时间跳变（例如 0→1370 s），不能无条件插值。

### B.3 变量选择

- **P（Press RCS，bar）**：全库非恒定、缺失 0、LOCA 动态强，主变量。
- TAVG：全库非恒定，备用变量。
- WLR/LVCR：大量恒定，不适合作为主案例变量。
- WHPI/WECS：可做辅助解释，但不作为主编辑变量。
- DNBR：全域非恒定但极端值/量纲风险，不主用。

## C. 案例选择建议

### 主案例

**LOCA hot-leg + P（Press RCS）中间严重度瞬态构造**

- 数据：`Operation_csv_data/LOCA/`，100 个 severity。
- 窗口：0–3,000 s（301 点，10 s）。
- 目标：使用 severity 1–40 与 56–100 源样本，构造接近 held-out **severity 50** 的 P 瞬态；45–55 全部作为 held-out 评估，不进入构造。
- 理由：
  - P 的领域语义明确、全库非恒定；
  - LOCA 有 100 个连续 severity；
  - P 在 0–3,000 s 内对 severity 有可观察差异；
  - 可复用现有单变量 recipe 操作；
  - 数据质量在候选场景中最好。
- 风险：
  - 这是研究者定义的构造任务，不是真实运行人员需求；
  - 单变量 P 不能保证与 TAVG/流量/水位物理一致；
  - severity 编号与破口面积的精确物理映射未核实。

### 备选案例

**LOCAC cold-leg + P**：同样 100 个 severity、P 动态强，用于检验热段/冷段差异。  
**第二备选变量**：LOCA + TAVG，用于检验变量切换与状态重建，但曲线动态较弱。

## D. 领域知识结论

完整来源记录见 `docs/case-study/nppad-domain-knowledge.md`。

- **A 类**：NPPAD 由 PCTRAN 生成，三环路 PWR；事故约 20 s 注入、10 s 采样、平均约 4,000 s；LOCA 论文验证描述了 RCS 压力下降、安全壳压力上升、HPI/accumulator/LPSI 分段投入、堆芯水位先降后回升。
- **B 类**：本地 1,217 个 CSV 的实际范围、恒定率、时间范围、额外列、变功率时间断层。
- **C 类**：主案例目标、变量选择和 held-out severity 方案是研究者解释/设计。
- **D 类**：**无**。本轮没有真实领域专家反馈；不得写成专家认可。
- **不确定性**：severity 端点 101/110、RI 负号、LVCR 负值、DNBR 极值、变功率断层未解释；需后续核验。

## E. 数据接入技术方案

### E.1 预处理产物

建议离线生成：

```text
public/data/nppad/
├─ manifest.json              # 数据集版本、场景、变量、窗口、源集
├─ variables.json             # 96 个官方变量 + 单位/说明/来源
├─ LOCA/
│  ├─ P.json                  # 100 个样本 × 301 点 + 元数据
│  └─ TAVG.json
└─ LOCAC/
   └─ P.json
```

- 不复制原始 MDB/CSV。
- P/TAVG 单场景数据量约数百 KB，适合浏览器。
- 每个变量文件保留：stable id、scenario、severity、sourceFile、time[]、values[]、window、preprocessVersion。
- `manifest.json` 记录原始数据路径/版本、窗口、排除规则、checksum。

### E.2 统一时间轴

- LOCA：固定 `0–3000 s`，10 s，301 点；所有 100 个 LOCA 样本均满足。
- 事件时间：保留原始 `TIME` 与官方注入时刻（20 s）；不把 20 s 硬编码为所有扩展场景的事件。
- 处理后索引与原始时间一一映射：`index i ↔ time 10*i`。
- 变功率扩展：先解决时间断层；本轮不进入主案例。
- 禁止无条件截前 150 点、禁止忽略断层、禁止把不同实际时间范围按索引硬拼。

### E.3 数据模型

```js
{
  id: "nppad:LOCA:P:050",
  label: "LOCA",
  scenario: { code: "LOCA", name: "Loss of Coolant Accident (Hot Leg)" },
  variable: { code: "P", name: "Press RCS", unit: "bar" },
  severity: { code: 50, source: "filename" },
  source: { dataset: "NPPAD", file: "Operation_csv_data/LOCA/50.csv", version: "..." },
  time: [0, 10, ..., 3000],
  values: [155.5, ...],
  meta: { window: [0, 3000], step: 10, preprocessVersion: "nppad-v1" }
}
```

`label` 与 `scenario`、`severity` 分开；样本 ID 不随变量切换改变。

### E.4 变量切换

新增：

```js
store.nppad = {
  scenario: 'LOCA',
  variable: 'P',
  available: ['P','TAVG',...],
  metadata: {...},
  holdout: { severity: [45,55] }
}
```

切换变量时：

1. 提示“将清空当前选区/配方/候选”；
2. 只替换 values/metadata，不改变样本 ID；
3. 重算 stats、PCA/t-SNE/UMAP、结构检测；
4. 清空 refs、regions、steps、activeTarget、candidates；
5. 保留 rules 或清空需用户裁决（本轮建议保留规则文字、清除映射/核对）；
6. 更新 yRange、列表排序、画布时间轴。

### E.5 UI

- DockBar/数据集信息区增加紧凑变量选择：`Press RCS (P) [bar]`，带搜索。
- NavList/SampleInstrument 显示 severity、变量、时间范围。
- EditCanvas 横轴显示秒/事件相对秒；导出保留索引→时间映射。
- 不新增大量可视化组件；不重做 CandidateViewer。

### E.6 导出

Recipe/候选导出新增：

```json
{
  "dataset": "NPPAD",
  "scenario": "LOCA",
  "variable": "P",
  "severity": 50,
  "window": [0, 3000],
  "timeMapping": { "step": 10, "origin": 0 },
  "preprocessVersion": "nppad-v1"
}
```

## F. Case Study 研究方案

完整 protocol：`docs/case-study/nppad-case-protocol.md`。  
需求：`docs/case-study/nppad-requirements.md`。  
证据计划：`docs/case-study/nppad-evidence-plan.md`。

摘要：

- 主案例：LOCA-P held-out severity 50。
- 七幕：背景 → 探索 → 第一次构造 → 迭代 → 泛化 → 结果解释 → 反思。
- 目标不是“复现整条曲线”，而是形成可复现、可解释、承认单变量限制的构造过程。
- 45–55 只在评估阶段读取；不得用于调参。
- 真实专家反馈本轮为空；后续有限核验单独记录 D 类。

## G. 后续开发计划与风险

### G.1 第一轮之后建议顺序

1. **用户裁决**：主案例/变量/窗口/held-out 范围/变量切换是否保留 rules。
2. **预处理脚本**：`scripts/nppad/preprocess.py` + `validate.py`，生成 manifest/变量文件；先只做 LOCA P/TAVG。
3. **Adapter**：`src/data/nppad/`（parser/metadata/variables/resample/validation）。
4. **数据集注册**：`datasets.js` + `store.init` 分支；保持 UCR 兼容。
5. **变量选择 UI**：DockBar + 状态重建。
6. **时间轴显示**：EditCanvas/SampleInstrument/导出映射。
7. **回归**：Wafer/ECG/原有 recipe/结构/候选生成/导入导出。
8. **案例执行**：实际编辑、日志、recipe/候选/截图、held-out 对照。
9. **可选专家核验**：D 类记录。

### G.2 文件级修改范围（预估）

```text
src/data/datasets.js
src/data/loader.js
src/data/nppad/{index,parser,metadata,variables,resample,validation}.js
src/store.js
src/components/DockBar.vue
src/components/EditCanvas.vue
src/components/NavList.vue
src/components/SampleInstrument.vue
src/App.vue
scripts/nppad/{preprocess,validate}.py
docs/case-study/nppad-*.md
public/data/nppad/...
```

不改：`src/engine/structures.js`、`recipe.js`、`structureAdapter.js`、`structureMatching.js`（除非明确发现接口缺口并另行裁决）。

### G.3 风险

1. 单场景单类别与现有 `buildDataset` 2 类要求冲突。
2. 时间轴/索引语义变化会触及画布、配方区间导出。
3. 变功率扩展时间断层未解决，不能纳入主案例。
4. severity 映射/端点语义未核实。
5. 单变量编辑不能保证多变量物理一致性。
6. 没有真实专家反馈，领域结论只能到 C 类。
7. 本轮未执案例，不能写“实验表明系统有效”。

## H. 研究方法参照

本轮按任务书要求把设计研究流程与严谨性要求作为检查项，而不是只写功能说明：

- **Sedlmair, Meyer & Munzner (2012), Design Study Methodology**  
  DOI `10.1109/TVCG.2012.213`。本轮对应其 Learn/Winnow/Cast 的早期阶段：先审查数据与领域资料，再收敛案例；尚未进入完整 Deploy/Reflect。
- **Meyer & Dykes (2020), Criteria for Rigor in Visualization Design Study**  
  DOI `10.1109/TVCG.2019.2934539`。当前自评：
  - Informed：数据审计 + 公开论文/README；
  - Reflexive：A/B/C/D 分级，明确无 D 类；
  - Abundant：1,217 样本全量统计；
  - Plausible：主/备案例与 held-out 设计；
  - Resonant：尚未获得领域反馈，不能声称；
  - Transparent：审计脚本、profile JSON、证据计划。
- **Satkunarajan et al. (2026), Can LLMs Simulate Target Users in Visualization Case Studies?**  
  DOI `10.1111/cgf.70446`。本轮没有用 LLM 模拟目标用户；LLM 只作为资料阅读/整理辅助，不生成 D 类证据。

## 本轮交付物

- `docs/research/nppad-data-audit.md`
- `docs/research/nppad-data-profile.json`
- `docs/research/nppad-first-round-report.md`（本文件）
- `docs/case-study/nppad-domain-knowledge.md`
- `docs/case-study/nppad-requirements.md`
- `docs/case-study/nppad-case-protocol.md`
- `docs/case-study/nppad-evidence-plan.md`
- `scripts/nppad/audit.py`

**本轮未修改现有业务代码。**
