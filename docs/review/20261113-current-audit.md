# TSConstructor2 当前问题审查与修复优先级

> 审查日期：2026-11-13  
> 范围：当前工作区的 Vue/UI、session store、recipe/structure/embedding 引擎、Wafer/NPPAD 评估脚本及现行文档。  
> 方法：代码路径审查、Node 最小复现、现有构建/测试与数据校验；合并多轮审查结果并去除重复项。  
> 状态：**仅审查，未修改产品代码或实验数据。**  
> 本文是问题审查记录，不替代 `docs/system-comprehensive-guide.md` 的当前系统说明地位。

## 1. 总体结论

项目目前可以构建并演示主要构造流程，但还不能据此认为：

- 核心画布交互均正确；
- 候选一定完整执行了配方；
- 导出文件一定能够复现候选；
- Wafer 离线分数一定具有所声明的类别语义；
- NPPAD held-out 实验满足严格的数据隔离要求。

最需要优先处理的是：

1. **研究有效性**：NPPAD protocol 将 held-out 数值用于迭代检查，存在目标信息泄漏。
2. **数据边界**：NPPAD adapter 对缺失/非法 severity 的样本会失败开放。
3. **核心交互**：点拖拽方向相反；结构面叠加层被布局裁掉。
4. **执行与复现**：失败状态、残差注入和生成时配置没有完整进入候选/导出。
5. **跨单位正确性**：NPPAD 配方可以在 P/TAVG 之间无警告导入。

### 优先级定义

| 优先级 | 含义 |
| --- | --- |
| P0 | 破坏 held-out/数据隔离或研究结论有效性，应先于新实验修复 |
| P1 | 导致核心功能反向/不可用、错误波形、错误目标、失败不可见或结果不可复现 |
| P2 | 特定交互/输入下出错，或影响评估、兼容性、文档契约和证据完整性 |
| P3 | 较低影响的行为问题、事实错误或待核实工程事项 |

## 2. 研究有效性与 NPPAD 数据边界

### A-01 · P0 · 实验 protocol 存在 held-out 信息泄漏

**位置**

- `docs/case-study/nppad-case-protocol.md:38`：直接给出 severity 45/50/55 的精确末端压力。
- `docs/case-study/nppad-case-protocol.md:86`：声明不把 target 45–55 的信息用于调参。
- `docs/case-study/nppad-case-protocol.md:93`：却要求迭代时检查末端是否落在 held-out 的 34.5–42.3 bar 范围。
- `docs/case-study/nppad-case-protocol.md:148`：再次声明不使用 held-out 调参。

**问题与影响**

精确目标值和迭代验收范围属于目标信息。若按该 protocol 构造，后续 severity 50 结果不能再称为严格的 untouched held-out 泛化评估。

当前文档说明真实案例尚未执行，因此这是** protocol 缺陷**，不是声称已有实验结果被污染。

**修复方向**

- 构造协议只保留训练侧可获得的领域约束和形态约束。
- 将 held-out 数值、参考曲线和误差指标移到冻结后评估文档。
- 在构造日志中明确冻结时间，冻结后再读取 held-out。

### A-02 · P0 · NPPAD held-out 校验会失败开放

**位置**：`src/data/nppad/parser.js:16-21`。

**问题与影响**

当前只判断：

```js
if (s.severity >= 45 && s.severity <= 55) ...
```

当 `severity` 缺失、`undefined` 或非数值时，比较结果为 `false`，样本反而可能通过。adapter 也没有交叉验证 `LOCA_050` 这类稳定 ID 与 severity 是否一致。

因此，格式错误的变量文件可能绕过浏览器端 held-out 防线。当前仓库数据通过校验，**这是边界校验缺陷，不是已发生泄漏的证据**。

**修复方向**

以下情况全部拒绝：

- severity 缺失、非有限数或非整数；
- ID 不符合稳定格式；
- ID 中的编号与 severity 不一致；
- 样本与 manifest 中的 ID/severity 清单不一致；
- 任何 held-out 编号出现在构造包中。

### A-03 · P1 · 配方导入忽略 NPPAD 变量和场景兼容性

**位置**

- `src/store.js:1317-1333`：只比较 `payload.dataset.id`。
- `src/store.js:1009-1026`：导出中已有 NPPAD 场景、变量、单位和预处理版本，但导入未使用。

**触发与影响**

导出压力 P 配方，切换到温度 TAVG 后导入，两者 dataset ID 都是 `nppad`，样本 ID 也相同，因此不会报告 mismatch。压力单位下标定的操作会保持启用并作用于温度值。未来增加场景后也存在同类问题。

**修复方向**

导入时校验 `scenarioId + variableId + preprocessVersion`。不匹配时拒绝导入或要求显式确认，并说明跨单位复用的风险；不能只比较 dataset ID。

## 3. 核心代码问题

### B-01 · P1 · 点拖拽方向相反

**位置**

- `src/components/EditCanvas.vue:81-91`、`:105-117`
- `src/engine/recipe.js:259-263`

`amp` 使用 `v0 - v1`，引擎又将 `amp` 加到波形上。由于向上拖动时值增大，向上拖会产生负幅值。

**结果**：向上拖 → 波形向下；向下拖 → 波形向上。预览和提交均受影响。

### B-02 · P1 · 结构面叠加层被裁出可见区域

**位置**

- `src/components/StructureSurface.vue:243-245`
- `src/style.css:181-182`

两个 canvas 都在普通文档流中，静态 canvas 已占满容器；`.ss-wrap` 设置 `overflow:hidden`，而 `.ss-overlay` 没有绝对定位。

**结果**：工作模板点、基源到模板的连接线、框选反馈等被绘制到静态 canvas 下方并裁掉。静态散点仍显示，容易掩盖该故障。

### B-03 · P1 · 非法导入区间可生成 `NaN`，导出后变成 `null`

**位置**

- `src/store.js:514-519`：`normSpan` 不验证数组及有限端点。
- `src/store.js:1174-1263`：多个导入分支依赖该校验。

**已复现**

```text
导入: ok=true, imported=1, skipped=0
span: [NaN, NaN]
values: [0, NaN, NaN, NaN, 4]
```

JSON 序列化会把非有限值转成 `null`，形成损坏候选。

**修复方向**：导入和执行入口都验证 `Array.isArray(span)`、长度 2、有限数值及有效范围；非法步骤必须拒绝，不能进入 recipe。

### B-04 · P1 · 运行时失败没有进入候选和导出，且可继续进入训练

**位置**

- `src/engine/recipe.js:393-407`：失败记录在 `stages`。
- `src/store.js:948-970`：生成只保留 `run.values`，不检查失败 stages。
- `src/store.js:1057-1063`、`:1093-1101`：导出缺少失败状态。
- `scripts/wafer-1nn.mjs:193-203`：接受所有导出候选。

**触发与影响**

删除纹理供体、使用不可执行的 transplant/warp，或参数变化导致操作不可行时，步骤被跳过，候选仍按完整数量生成并返回成功。未变化或仅部分构造的波形可能被当成有效合成样本训练。

这违反项目的“失败显式、可追溯”契约，也使旧导出无法证明当时所有步骤均执行成功。

### B-05 · P1 · 候选导出混用旧候选与当前配方/泛化轴

**位置**

- `src/store.js:820-879`：配方编辑不使候选失效。
- `src/store.js:1036-1063`：候选来自旧批次，顶层 recipe/axes 来自当前状态。
- `src/components/RecipePanel.vue:142-147`、`src/components/DockBar.vue:85`：常见触发入口。

**结果**

“生成 → 改 slider/axis → 导出”会产生旧候选值与新生成配置并列的不一致文件。单次导出还没有保留每个候选的 `recipeVersion`。

**修复方向**：批次冻结时保存完整源 recipe、axes、目标和数据上下文；导出使用该快照。或者在任何生成配置变化后明确使当前候选失效。

### B-06 · P1 · 残差注入不可完整重放，且供体溯源不完整

**位置**

- `src/store.js:951-955`：`runRecipe` 后额外注入残差。
- `src/store.js:966-969`：只保存 `inst.steps`。
- `src/store.js:1029-1034`：来源只统计 baseId 和 step.source。

**影响**

- 候选的可执行 steps 不包含最后的残差操作，仅凭 baseId、steps 和 noiseSeed 无法重放最终 values。
- tag 中强度被四舍五入到两位小数，不是精确执行参数。
- 仅用于残差注入的供体不会进入候选级 `sourceSampleIds/sourceSeverities`。
- `evaluate-heldout.py` 会复制这份不完整的来源信息。

**修复方向**：将残差注入表示为带精确参数和供体的可执行步骤，或保存等价的 post-op；来源收集必须覆盖所有实际值贡献者。

### B-07 · P1 · 默认组件宽度可超过声明范围，导入前后行为不同

**位置**

- `src/store.js:688-699`：直接使用 `span[1] - span[0]`，未按参数 min/max 钳制。
- `src/engine/recipe.js:84-115`：各组件有不同宽度上限。
- `src/store.js:1192-1194`：导入时才执行钳制。

**已确认的例子**

Wafer 无选区时 pulse 宽度为 151，而其上限为 60。导出重新导入后宽度变成 60，波形随之改变。

**修复方向**：创建步骤时就按组件定义钳制，并增加“创建 → 导出 → 导入 → 执行一致”的 round-trip 测试。

### B-08 · P1 · 越界平移会静默截断片段

**位置**

- `src/engine/recipe.js:344-376`
- `src/store.js:806-813`：delta 上限只考虑片段长度，不考虑数组边界。

**已复现**

长度 10 的序列，将 `[7,9]` 平移 `+2`：

```text
输入: [0,1,2,3,4,5,6,7,8,9]
输出: [0,1,2,3,4,5,6,6,7.5,7]
```

源值 8、9 被丢弃，源区间又已被桥接覆盖，步骤仍返回成功。

**修复方向**：按源位置限制可行 delta，或将越界平移标记为失败并保留前值。

### B-09 · P1 · NPPAD 变量加载期间仍可编辑/生成，完成后工作被清空

**位置**

- `src/components/GenerateBar.vue:24`：生成 gate 不检查 `store.nppad.loading`。
- `src/store.js:194-252`：变量加载完成后清理 steps、regions、candidates、batches 和 undo。

**结果**：慢速切换时，用户可基于旧变量继续编辑或生成；新变量到达后这些工作被清除。应在加载期间锁定相关编辑入口，或明确排队/取消切换。

### B-10 · P1 · 导入的无 ID 目标会共享错误匹配结果

**位置**

- `src/store.js:1174-1183`：原样保留 `raw.target`。
- `src/engine/structureMatching.js:211-242`：使用 `target.id ?? label ?? kind` 分组。

**结果**

两个没有 ID/label、但区间不同的 region 目标都会归入 `"region"`，第二步复用第一步的匹配区间。相同 ID 但描述不同的导入目标也存在冲突风险。

**修复方向**：导入时验证并重建目标身份；`kind` 不能作为多个独立目标的默认共享键。

### B-11 · P2 · t-SNE perplexity 校准目标不符合定义

**位置**：`src/engine/embed.js:22-26`、`:49-60`。

当前直接比较未归一化权重之和与 perplexity；标准实现应使归一化概率的熵匹配 `log(perplexity)`。因此当前 `perplexity: 30` 不代表声明的有效近邻数。

当 `n <= 31` 时，可用邻居最多为 `n-1`，目标甚至不可达。该问题影响投影解释，不直接改变 recipe 数值。

### B-12 · P2 · 自定义结构匹配没有歧义检查

**位置**：`src/engine/structureMatching.js:172-186`；命名结构的歧义处理见 `:98-100`。

多个自定义候选得分相同或非常接近时，当前直接选择排序靠前者，没有像命名结构一样报告歧义。应增加 margin 检查并返回候选及失败原因。

### B-13 · P2 · 平坦区间可以保存为自定义结构，但永远无法匹配

**位置**

- `src/store.js:550-583`
- `src/engine/structureMatching.js:144-176`

常量片段被归一化为全零模板，相关性最高为 0，低于 0.55 阈值。保存和绑定看似成功，但目标步骤之后全部失败。

应在保存时拒绝低方差模板并提示，而不是延迟到生成阶段暴露。

### B-14 · P2 · 克隆源反向拖拽丢失初始锚点

**位置**：`src/components/SourceCorner.vue:46-60`。

从 100 向左拖到 90，再向右拖到 95，当前逻辑提交 `[90,95]`，正确结果应为 `[95,100]`。应始终保存 mousedown 的固定锚点。

### B-15 · P2 · 结构面纯向左/向上框选会被误判为点击

**位置**：`src/components/StructureSurface.vue:156-180`。

拖拽时将矩形规范化为最小 x/y；释放时又使用规范化后的 `b.x0/b.y0` 计算位移。纯向左或向上拖动时，释放点与规范化起点重合，从而进入点击分支。

应使用初始按下坐标和释放坐标计算拖动距离。

### B-16 · P2 · 克隆落点高亮使用源宽度而非实际目标宽度

**位置**

- `src/components/EditCanvas.vue:193-207`
- `src/engine/recipe.js:278-301`

当源段重采样到不同长度的目标区间时，引擎修改整个目标区间，但高亮仍按源段长度绘制，视觉反馈与实际操作范围不一致。

### B-17 · P3 · 数据集显式切换会触发第二次离开确认

**位置**

- `src/components/DockBar.vue:28-40`
- `src/main.js:28-32`

用户在自定义对话框确认切换后，`location.assign` 又触发全局 `beforeunload`。取消浏览器确认会中止已确认的切换，且自定义对话框已经关闭。

受控切换应使用已有的 `window.__t2SkipGuard` 或等价机制。

### B-18 · P3 · 参数编辑不进入撤销栈，撤销粒度不符合直觉

**位置**

- `src/components/RecipePanel.vue:142-147`
- `src/store.js:659-684`、`:820-825`

添加组件后调整 slider，`updateStep` 不保存 undo 快照。此时 Ctrl/Cmd+Z 会恢复“添加组件之前”的状态，删除整个组件，而不是撤销刚才的参数变化。

可在 slider 开始拖动时保存一次快照、结束时提交，避免每个 input 事件都产生一条撤销记录。

## 4. Wafer 与离线评估问题

### C-01 · P1 研究风险 · 自定义评估未验证候选类别语义

**位置**

- `scripts/wafer-1nn.mjs:8-10`、`:188-203`
- `scripts/wafer-suite.mjs:67-77`、`:93-100`
- 示例导出 `scripts/wafer_test/tsc2-candidates-all-task1.json:21-23`

脚本明确将自定义模式定义为“稀有类增强”，因此统一赋予 `rareLabel` 是有意设计，**不是单纯的赋值 bug**。

真正的风险是：脚本不检查 `doc.target` 或候选类别语义，而随仓库导出的 target 只有 version、候选只有通用 `"target"` 标签。suite 随后直接报告稀有类 P/R/F1。

因此，现有分数只有在外部确认“所有候选确实代表 Wafer 缺陷类”后才成立。建议增加显式目标类别断言或不匹配时拒绝运行，避免将脚本假设误写成候选自身的 provenance。

### C-02 · P2 · 1NN 对非有限候选值缺少校验

**位置**

- `scripts/wafer-1nn.mjs:89-105`
- `scripts/wafer-1nn.mjs:193-198`

当前只检查 values 长度：

- `NaN` 样本计入训练数量，但距离无法胜出，实际上不参与有效最近邻；
- `null` 经 `Number(null)` 变成 0，被当作真实波形值。

当前随仓库提供的三份 JSON 都是有限数值，因此这是输入校验缺陷，不是现有文件损坏的证据。

### C-03 · P2 · `tune.mjs` 可以将失败配方报告为 PASS

**位置**

- `scripts/tune.mjs:40-46`
- `scripts/tune.mjs:78-83`

`failed` 已计算但不参与 `ok`；`poolPass` 也只检查最终指纹阈值。因此可能出现 `PASS ... ✗STEP:...`，或将部分执行的配方计入 poolPass。

`PASS` 和 `poolPass` 必须同时要求没有失败步骤。

## 5. 工程命令、运行时与文档偏差

### D-01 · P2 · `test:wafer:custom` 引用不存在的文件

**位置**：`package.json:14`。

已实际运行，结果为 `ENOENT`：缺少 `scripts/wafer_test/tsc2-candidates-all-task-20261021-165736.json`。

应改为现有导出、移除失效快捷命令，或要求调用者显式传入文件。

### D-02 · P2 · 声明 Node 18 支持，但完整测试套件使用了更高版本 API

**位置**

- `package.json:6-8`
- `README.md:10`
- `CLAUDE.md:9`
- `scripts/nppad-data.test.mjs:8`
- `scripts/nppad-store.test.mjs:9`

两个测试使用 `import.meta.dirname`，Node 18 不支持。应改用 `fileURLToPath(import.meta.url)`，或明确提升测试运行版本；若继续依赖该 API，Node 版本至少应是包含它的 20.11+。

这不证明浏览器应用本身一定不能运行于 Node 18，但当前“完整测试命令支持 Node 18”的声明不成立。

### D-03 · P2 · NPPAD 导出契约与实际 JSON 不一致

**位置**

- `docs/research/nppad-data-contract.md:100-114`
- `src/store.js:1009-1026`、`:1038-1055`
- `public/data/nppad/manifest.json:7-12`

差异包括：

- 文档将变量/来源元数据写在根级，实际主要位于 `nppad` 下；
- 文档示例使用 `timeMapping.interval`，实际字段为 `step`。

应以实际冻结 schema 为准修正文档，并增加示例 JSON 或 schema 校验，防止消费者按错误字段读取。

### D-04 · P3 · NPPAD 案例源集范围不一致

**位置**

- `docs/case-study/nppad-case-protocol.md:14`：severity 1–40、56–100。
- `docs/research/nppad-data-contract.md:56` 与 `docs/system-comprehensive-guide.md:170`：severity 1–44、56–100。

protocol 的排除行又只排除 45–55，使 41–44 的使用意图不清。应统一为冻结契约，或明确案例额外排除 41–44 的研究理由。

### D-05 · P2 · protocol/证据计划要求 DTW，但评估脚本未实现

**位置**

- `docs/case-study/nppad-case-protocol.md:108-124`
- `docs/case-study/nppad-evidence-plan.md:60`
- `scripts/nppad/evaluate-heldout.py:26-46`

脚本当前计算 MAE、RMSE、bias、端点和极值等，没有 DTW。应实现并固定窗口参数，或从当前证据承诺中移除 DTW。

### D-06 · P3 · ECG 类 4 被错误描述为“次稀少类”

**位置**：`src/data/datasets.js:20`。

实际 `ECG5000_TRAIN` 计数：

```text
类 5: 2
类 3: 10
类 4: 19
类 2: 177
类 1: 292
```

次稀少类是类 3。该问题不影响类别匹配，但影响实验设计说明的准确性。

### D-07 · P3 待核实 · 依赖安装报告一个 moderate 漏洞

`npm ci` 报告 1 个 moderate severity vulnerability。本轮未进一步审计受影响包、调用路径或修复版本，因此不能据此断言存在可利用漏洞，也不应直接执行可能引入破坏性升级的 `npm audit fix --force`。

## 6. 已执行的基线验证

| 命令/检查 | 结果 | 说明 |
| --- | --- | --- |
| `npm ci` | 成功 | 安装锁定依赖；报告 1 个 moderate 漏洞 |
| `npm run build` | 通过 | Vite 生产构建成功 |
| `node --test scripts/` | 15/15 通过 | 现有测试全绿 |
| 单个 named test | 通过 | `--test-name-pattern` 用法已验证 |
| `python3 scripts/nppad/validation.py --root public/data/nppad` | 通过 | 当前包为 2 变量、89 构造样本，held-out absent |
| `npm run test:wafer:custom` | 失败 | 硬编码的 JSON 文件不存在 |
| 非法 warp 导入复现 | 确认 | 接受非法 span 并产生 NaN |
| 越界 shift 复现 | 确认 | 截断片段且未报告失败 |
| ECG 类别计数 | 确认 | 类 3 才是次稀少类 |

**测试全绿不代表上述问题不存在。** 当前 15 个测试主要覆盖：

- NPPAD 数据构建与一次变量切换；
- 结构适配；
- 少量结构匹配路径。

缺少系统覆盖的区域包括：

- recipe 导入/导出 round-trip；
- 生成失败传播和残差复现；
- 操作边界条件；
- 导出快照一致性；
- 画布鼠标交互和 canvas 布局；
- t-SNE perplexity 数值口径；
- Wafer 输入语义及异常候选；
- NPPAD 跨变量/跨场景导入。

## 7. 建议修复顺序

### 阶段 0：先恢复研究与数据隔离可信度

对应：A-01、A-02、A-03、C-01。

1. 分离构造 protocol 与冻结后评估 protocol，移除构造阶段的 held-out 数值和范围。
2. NPPAD adapter 对缺失/非法/不一致元数据 fail closed，并交叉验证 manifest。
3. 配方导入增加变量、场景、预处理版本兼容检查。
4. Wafer 自定义评估要求明确的类别语义断言。

### 阶段 1：保证执行结果、候选与导出一致

对应：B-03 至 B-08、B-10、B-13、C-02、C-03。

1. 在导入、创建和执行边界统一做有限数值与区间校验。
2. 将失败 stages 及原因保存到候选和导出；明确失败候选是拒绝、保留但标记，还是禁止进入训练。
3. 批次生成时冻结 recipe、axes、目标和数据上下文，导出只读取该快照。
4. 将残差注入纳入可执行描述，保存精确参数及所有供体。
5. 创建组件时钳制参数；平移在边界处限制或显式失败。
6. 导入时重建目标身份；保存自定义结构时拒绝低方差模板。
7. 评估脚本拒绝非有限值，tune 的通过条件包含无失败步骤。

### 阶段 2：修复核心交互与投影口径

对应：B-01、B-02、B-09、B-11、B-12、B-14 至 B-18。

1. 修正点拖拽符号和结构面 overlay 定位。
2. 变量加载期间禁用旧变量编辑/生成。
3. 修正各类拖拽锚点和克隆目标高亮。
4. 按归一化概率熵实现 t-SNE perplexity 校准，并覆盖小样本。
5. 为自定义结构补充歧义检测。
6. 处理重复离开确认及 slider 撤销粒度。

### 阶段 3：统一脚本、运行时和文档契约

对应：D-01 至 D-07。

修复失效命令和 Node 版本声明，统一 NPPAD schema、源集范围和 DTW 证据口径，修正 ECG 类别说明，并单独完成依赖漏洞审计。

## 8. 建议补充的回归测试

1. **Import/round-trip**
   - 非数组、NaN、字符串、Infinity、缺失端点全部拒绝。
   - 默认组件创建后立即满足参数范围。
   - 导出再导入后 steps 和执行值一致。
   - 两个无 ID 的独立 target 不共享匹配结果。
   - P/TAVG 或跨场景导入被阻止或显式警告。

2. **Generation/provenance**
   - 缺供体、越界 transplant/warp/shift 的失败原因进入候选与导出。
   - 修改 recipe/axes 后，不生成旧候选与新配置的混合导出。
   - 带残差候选从保存的完整描述逐点重放。
   - source IDs/severities 覆盖 base、segment、texture 和 residual donor。

3. **Structure**
   - 平坦自定义结构在保存时被拒绝。
   - 两个同分/近似同分自定义结构返回歧义。
   - 无匹配、歧义和不可执行步骤均遵循同一失败契约。

4. **Embedding**
   - 多组样本数下验证有效 perplexity 容差。
   - 覆盖 `n <= perplexity + 1` 的小样本行为。

5. **浏览器交互**
   - 向上/向下点拖拽方向正确。
   - 工作模板点、连接线和框选矩形实际可见。
   - 四个方向框选及反向克隆源拖拽结果正确。
   - NPPAD 加载时编辑入口不可产生将被清除的工作。
   - 克隆高亮与实际目标区间一致。

6. **离线评估**
   - NaN、Infinity、null、非数值、错误长度候选均拒绝。
   - 类别语义不明确时不静默赋予稀有类标签。
   - 失败候选不能被当作成功合成样本。
   - `tune` 只有全步骤成功且阈值满足时才报告 PASS。

## 9. 审查边界与谨慎解释

- 本轮未形成完整的浏览器端自动化走查记录；UI 结论来自具体事件计算、模板与 CSS 布局路径审查。
- 原始 NPPAD 数据不在仓库中，本轮未运行真实 held-out 评估。
- 当前 NPPAD 构造包校验通过，不能将 A-02 解读为现有包已经泄漏。
- 当前三份 Wafer JSON 数值有限，不能将 C-02 解读为现有文件已经损坏。
- 旧导出缺少失败 stages，无法反向证明历史候选全部执行成功；同样不能仅凭这一点断言历史指标已被失败候选污染。
- Wafer 稀有类分数依赖外部类别语义确认，不能仅凭导出中的通用 `"target"` 标签证明其含义。
- 本文没有修改代码、数据或既有实验结果。

## 9.1 2026-11-19 新案例执行中发现的补充缺陷

在 FLB/WSPY 与 LOCAC/SCMA 两个案例的实际构造中新增确认：

| 编号 | 缺陷 | 证据 | 影响 |
| --- | --- | --- | --- |
| B-19 | `instantiateSteps` 对 `deform` 的 `amp` 在启用变异时硬钳制到 ±10 | LOCAC 首次冻结中 amp=25 被静默改为 10，末端从 25.1°C 变成 10.1°C | 大单位变量（°C/bar 等）的恢复幅值无法变异；生成仍报成功 |
| B-20 | `transplant` 接缝端点不替换（seam=1 时首尾保留基源值） | LOCAC 设计测试：移植 LOCAC_100 后索引 299≈28.4°C、末点仍 0.1°C | 连续变量出现末端突降；离散变量 alpha<1 时产生不存在的中间档位 |
| B-21 | `replay-check.mjs` 假定 `dataset.id==='nppad'` 且变量在 `LOCA/` | 新数据包首次重放直接失败 | 已修复为按 manifest.variableFiles 解析并以 `nppad.datasetId` 校验 |
| B-22 | 导出顶层 `dataset.id` 是注册表 ID，而数据身份在 `nppad` 元数据中 | `flb-wspy` 导出被旧脚本误判为非 NPPAD | 已写入操作指南，避免外部脚本按顶层 ID 判断 |

对应修复建议：

- 将 deform 幅值钳制改为基于数据尺度或变量单位的上限，并在钳制发生时记录警告/失败状态；
- 为 transplant 增加“保持端点值不变/显式端点策略”选项，或对离散变量强制 alpha=1 且 seam 处理端点；
- 在生成与导出中加入“档位集合检查”（离散变量）与“端点连续性检查”（连续变量）。

## 10. 最终判断

当前状态更适合定义为：

> **主流程可运行、现有测试通过，但核心交互、执行失败传播、候选复现和实验隔离仍有实质缺口的构造原型。**

在用于正式实验或论文证据前，至少应完成阶段 0 和阶段 1，并用新增回归测试证明：构造输入合法、失败可见、候选可复现、来源完整、held-out 信息未参与构造。
