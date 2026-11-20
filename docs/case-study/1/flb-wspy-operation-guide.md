# FLB/WSPY 操作指南（含真实执行结果）

> 对应故事：[`flb-wspy-story.md`](flb-wspy-story.md)
> 执行日期：2026-11-19
> 数据：`public/data/case1118/flb-wspy`（298 样本 × 151 点，0–1500 s，FLB/RW/LR）
> 参考样本：`FLB_080`（不进入浏览器，仅冻结后对照）
> 性质：**回顾性参考对照**。参数选择前研究者已查看过部分参考曲线，不宣称严格盲测。
> 复现脚本：`scripts/case1118/run-flb.mjs`、`scripts/case1118/evaluate-flb.py`、`scripts/nppad/replay-check.mjs`

---

## 1. 案例要解决的问题

用户不是要“更像某条压力曲线”，而是要构造一组**保持真实执行器语义**的喷淋时序候选：

- 首次喷淋时刻改变；
- 脉冲组数量与密度可解释；
- 只使用真实存在的流量档位（约 64 / 136 t/hr）；
- 每个改动都能说明来自哪条素材、哪一步操作。

WSPY 是离散的执行器输出，不是连续状态量。这个事实决定了后面几乎所有的操作选择。

## 2. 数据准备

### 2.1 生成数据包

```bash
python3 scripts/case1118/preprocess.py \
  --case flb-wspy \
  --data-root /Users/lanhu/Projects/NuclearPowerPlantAccidentData-main \
  --out public/data/case1118/flb-wspy
```

结果：`298 samples, 151 points, heldout=['FLB_080']`。FLB/RW/LR 分别作为 `scenarioId` 标签，severity 保留为元数据。

### 2.2 校验

```bash
python3 scripts/case1118/validate.py --root public/data/case1118/flb-wspy
```

预期：`OK ... 298 samples, 151 points, heldout=['FLB_080']`。

### 2.3 打开工作区

```bash
npm run dev
```

```text
http://localhost:5174/?ds=flb-wspy
```

确认顶部显示 `NPPAD · FLB/RW/LR · WSPY`，变量为 `Flow Pressurizer spray (WSPY) — t/hr`，每条曲线 151 点。

## 3. 步骤一：声明任务与选素材

### 3.1 新建研究目标

左侧「目标类别」→「新建类别」：

```text
名称：FLB spray timing study
描述：Researcher-defined event-level construction target; align the first spray activation and test whether same/cross-scenario pulse groups can be reused without fabricating non-existent actuator levels.
```

不要使用「缺类重建」：这里不是隐藏样本，而是有明确的控制时序问题。

### 3.2 设置素材架

| 样本 | 角色 | 用途 |
| --- | --- | --- |
| `FLB_074` | 基源 | 提供完整的喷淋序列与真实档位 |
| `FLB_086` | 片段 | 同场景、较高 severity 的脉冲节奏 |
| `RW_080` | 片段 | 跨事故机制的密集脉冲窗口 |
| `RW_086` | 片段 | 第二个跨事故供体 |

操作：在样本列表勾选 `FLB_074` → 点「＋基源」；再分别勾选 `FLB_086`、`RW_080`、`RW_086` → 点「＋片段」；点击素材架中的 `FLB_074` 使其成为 `★ 工作基源`。

控制台等价写法：

```js
const t = window.__t2;
t.setTargetNew({ name: 'FLB spray timing study', desc: 'Researcher-defined event-level construction target; align the first spray activation and test whether same/cross-scenario pulse groups can be reused without fabricating non-existent actuator levels.' });
t.addRef('FLB_074', ['base']);
t.addRef('FLB_086', ['segment']);
t.addRef('RW_080', ['segment']);
t.addRef('RW_086', ['segment']);
t.selectBase('FLB_074');
```

### 3.3 先看结构，不急着生成

观察 `FLB_074` 的喷淋结构（0–1500 s）：

```text
首次动作 590 s；末次动作 1290 s；共 19 段、23 个活动采样点；
档位主要为 64.1–65.4 t/hr 和 136.2 t/hr。
```

这给出两条领域规则：

1. 平移只能作用于**由零值包住的整段喷淋块**，否则桥接会留下不属于控制器的中间值；
2. 不允许通过 alpha 混合制造 26、38.5、95.3 这类不存在的档位。

## 4. 步骤二：批次 A——整段时间对齐（正结果）

### 4.1 构造

在画布上划出不包括首尾零值的喷淋块较难精确到索引，推荐控制台：

```js
const t = window.__t2;
t.addShift({ span: [59, 129], delta: -1, feather: 0 });
t.setStepVary(t.store.steps.at(-1).id, 'pos', false);
```

解释：

- 索引 59 = 590 s，129 = 1290 s；
- delta −1 表示整体提前 10 s；
- 该段左右邻居均为 0，桥接结果为零，不会产生伪档位；
- 锁定位置变化，避免生成时再次漂移。

### 4.2 泛化设置

```text
基源替换：关闭
片段/纹理源替换：关闭
参数扰动：0
区间平移：0
区间长度：0
残差注入：0
```

本批只有 1 条候选：这是“最小干预”对照，不是多样性批次。

### 4.3 生成

```text
数量：1
seed：20261119
```

点击「生成候选 ×1」。

### 4.4 冻结与自证

点击「导出候选」「导出配方」，保存为：

```text
artifacts/case1118/flb-wspy/candidates/frozen-A-shift.json
artifacts/case1118/flb-wspy/recipes/frozen-A-shift-recipe.json
```

SHA-256（实际值）：

```text
candidate 67fd2b3dbc663e7d4f46c353fb8f76619683e4bb62a8cae0c89428b832e4f8a2
recipe    fdf9fbcef298ca37641534465d74a5097c599d2a882bd57c66d921d8601c029b
```

重放：

```bash
node scripts/nppad/replay-check.mjs \
  artifacts/case1118/flb-wspy/candidates/frozen-A-shift.json \
  --data public/data/case1118/flb-wspy
```

实际结果：`1/1 条候选在容差内可复现`，maxDiff ≈ 4.7e-5。

## 5. 步骤三：批次 B——同场景/跨场景供体替换（负结果）

### 5.1 构造

在批次 A 的配方上追加一个局部移植：

```js
const t = window.__t2;
t.addTransplant({
  source: 'RW_080',
  srcSpan: [100, 119],
  dstSpan: [100, 119],
  alpha: 1,
  seam: 1,
});
const id = t.store.steps.at(-1).id;
t.setStepVary(id, 'pos', false);
t.setStepVary(id, 'width', false);
t.setStepVary(id, 'amp', false);   // 关键：禁止 alpha 混合
t.setStepVary(id, 'src', true);    // 仅允许供体替换
```

领域理由：

- 窗口 1000–1190 s 是后期动作密度差异最明显的区间；
- `alpha=1, seam=1` 表示**整段替换为真实供体值**，不产生中间档位；
- 只允许换供体，不允许改变窗口位置和宽度，避免把动作搬到没有依据的时间。

### 5.2 泛化设置

```text
基源替换：关闭
片段/纹理源替换：开启
参数扰动：0
区间平移：0
区间长度：0
残差注入：0
```

### 5.3 生成与冻结

```text
数量：6
seed：20261119
```

导出为 `frozen-B-level-preserving.json` / `frozen-B-level-preserving-recipe.json`。

```text
candidate 128a6d886b0bb31326109047e3ce9bfd01baa2671353ec5a43b24d51b81f055d
recipe    9bc8657e8c70c3416d76fdcf7a8b08fa1b849583020c2cc9d244a336e4983b2c
```

重放：`6/6 条候选在容差内可复现`。

## 6. 步骤四：批次 C——alpha 混合负对照（被拒绝）

### 6.1 构造

把批次 B 的移植参数改为：

```js
t.updateStep(id, { alpha: 0.6, seam: 2 });
```

关闭源替换，生成 2 条，导出为 `frozen-C-alpha-control.json`。

```text
candidate 7ccc3d81087874c9675b7767c19c229e73077c5703745ef956df38c04d2ea5f7
recipe    cf3054d504c0f4ce43cec393d70c27a8213868c478c43de6afd94fa1303be0f0
```

重放：`2/2 条候选在容差内可复现`。

**但这一批在领域约束上失败**，见下一节。

## 7. 冻结后评估（只与参考对照，不回头调参）

```bash
python3 scripts/case1118/evaluate-flb.py \
  --candidate artifacts/case1118/flb-wspy/candidates/frozen-A-shift.json \
  --data-root /Users/lanhu/Projects/NuclearPowerPlantAccidentData-main \
  --out artifacts/case1118/flb-wspy/evaluation-A-shift.json
```

对 B、C 各执行一次（输出到对应文件）。

### 7.1 结果

| 批次 | 候选 | MAE (t/hr) | 事件数 | 活动点 | 伪档位 |
| --- | ---: | ---: | ---: | ---: | --- |
| **A 整段 −1 点** | 1 | **12.03** | 19 | 23 | 无 |
| B 全替换供体 | 3（FLB_086） | 14.69 | 15 | 19 | 无 |
| B 全替换供体 | 3（RW 供体） | 16.06 | 19 | 24 | 无 |
| C alpha=0.6 | 2 | 14.15 | 21 | 27 | **26 / 38.5 / 81.7 / 95.3 / 107.5 / 107.7** |

### 7.2 基线

| 方法 | MAE (t/hr) |
| --- | ---: |
| FLB_074 原样使用 | 27.04 |
| FLB_086 原样使用 | 22.23 |
| RW_080 原样使用 | 25.42 |
| RW_086 原样使用 | 25.08 |
| LR_080 原样使用 | 18.57 |
| FLB 74/86 中点插值 | 24.63 |
| 最佳整数平移（−1 点） | 12.03 |

### 7.3 必须诚实说明的解释

1. **最优基线就是配方本身**：最佳整数平移 −1 点得到 12.03，与批次 A 相同。本案例没有击败一个全局搜索基线，它证明的是：在明确领域规则下，最小、可解释的整段对齐就能显著优于逐点插值和直接换样本。
2. **跨标签供体没有带来收益**：RW 供体全替换后 MAE 16.06，比 A 差；同场景 FLB_086 供体 14.69，也比 A 差。这不是失败数据，而是“跨类素材不能自动视作更好”的证据。
3. **alpha 混合被领域规则否决**：C 的 MAE 看起来尚可（14.15），但制造了 6 个原数据中不存在的档位。数值指标不能替代执行器语义检查。
4. **部分平移没有意义**：只平移首个脉冲组 MAE 27.09，只平移前半段 22.68，只平移后半段 16.39。整段对齐才是可解释的最小干预。

## 8. 过程中发现的问题与缺陷

| 编号 | 现象 | 影响 | 处理 |
| --- | --- | --- | --- |
| F-1 | `transplant` 在 alpha<1 或 seam>1 时产生中间档位 | 对离散执行器变量属于语义错误，MAE 仍可能看起来正常 | 领域规则：离散量只用 alpha=1、seam=1；C 批次作为反例保留 |
| F-2 | `transplant` 的接缝端点不替换（seam=1 时首尾保留基源值） | 对连续量会造成末端突降（见 LOCAC 指南） | WSPY 中喷淋块两端为 0，未触发；跨变量时需警惕 |
| F-3 | `replay-check.mjs` 原先假定 `dataset.id === 'nppad'` 且变量文件在 `LOCA/` | 新数据包重放直接失败 | 已改为按 manifest.variableFiles 解析，并校验 nppad 元数据 |
| F-4 | 导出顶层 `dataset.id` 是注册表 ID（`flb-wspy`），不是 `nppad` | 外部脚本易误判 | 文档写明：数据身份看 `nppad.datasetId/variableId` |
| F-5 | `deform` amp 在启用变异时被钳制到 ±10 | 本案例未用 deform；在 LOCAC 案例中导致首次冻结失真 | 见 LOCAC 指南；案例中锁定 amp |
| F-6 | 事件指标脚本只按 ±2 点（20 s）判断事件是否匹配 | 对密集脉冲可能偏宽松 | 报告同时给出事件数、活动点数和档位，避免只看匹配数 |

## 9. 对用户需求与领域知识要求的满足情况

| 要求 | 满足方式 |
| --- | --- |
| 明确用户需求 | 构造可讨论的喷淋时序候选，用于控制器行为分析与诊断模型压力测试 |
| 领域知识实际改变操作 | 档位合法性否决 alpha 混合；整段零边界决定 shift 范围；跨标签供体只允许局部全替换 |
| 源/目标有结构 | 零背景、离散档位、首次启动、脉冲组与密度 |
| 简单基线不能轻易解决 | 中点 24.63、最近邻 22.23–27.04、LR 18.57；最小对齐 12.03 |
| 有验收对象 | 事件指标 + 档位合法性 + 专家评审问题；不只报 MAE |

## 10. 局限与专家问题

局限：

- 参考样本 FLB_080 在预研中已被查看，属于回顾性对照；
- WSPY 单变量不能证明整个事故过程物理一致；
- 跨标签供体只验证了少量窗口，不代表所有 RW/LR 片段可复用；
- 没有真实核电从业者反馈，D 类证据为空。

建议向专家确认：

1. FLB 中喷淋首次动作提前 10 s 是否属于可讨论的控制差异？
2. 64/136 t/hr 的档位是否确实应被视为离散输出，禁止插值？
3. 把 RW 的后期脉冲窗口整段替换进 FLB，在物理上是否可能对应同一种控制模式？
4. 事件密度变化需要同时检查哪些变量才能判断合理性？
5. 哪一批候选可以用于教学或模型压力测试，哪一批不应使用？

## 11. 产物索引

```text
artifacts/case1118/flb-wspy/
├─ freeze-manifest.json
├─ candidates/frozen-A-shift.json
├─ candidates/frozen-B-level-preserving.json
├─ candidates/frozen-C-alpha-control.json
├─ recipes/frozen-A-shift-recipe.json
├─ recipes/frozen-B-level-preserving-recipe.json
├─ recipes/frozen-C-alpha-control-recipe.json
├─ evaluation-A-shift.json
├─ evaluation-B-level-preserving.json
└─ evaluation-C-alpha-control.json
```

一键复现：

```bash
python3 scripts/case1118/preprocess.py --case flb-wspy --data-root /path/NuclearPowerPlantAccidentData-main --out public/data/case1118/flb-wspy
node scripts/case1118/run-flb.mjs
node scripts/nppad/replay-check.mjs artifacts/case1118/flb-wspy/candidates/frozen-A-shift.json --data public/data/case1118/flb-wspy
python3 scripts/case1118/evaluate-flb.py --candidate artifacts/case1118/flb-wspy/candidates/frozen-A-shift.json --data-root /path/NuclearPowerPlantAccidentData-main --out artifacts/case1118/flb-wspy/evaluation-A-shift.json
```