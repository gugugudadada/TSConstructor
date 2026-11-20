# LOCAC/SCMA 操作指南（含真实执行结果）

> 对应故事：[`locac-scma-story.md`](locac-scma-story.md)
> 执行日期：2026-11-19
> 数据：`public/data/case1118/locac-scma`（99 样本 × 301 点，0–3000 s）
> 参考样本：`LOCAC_050`（不进入浏览器，仅冻结后对照）
> 性质：**回顾性参考对照**。预研阶段已查看过参考与相邻曲线，不宣称严格盲测。
> 复现脚本：`scripts/case1118/run-scma.mjs`、`scripts/case1118/evaluate-scma.py`、`scripts/nppad/replay-check.mjs`

---

## 1. 案例要解决的问题

用户需要构造的是**接近饱和边界的过冷度形态**，而不是一个中间 severity 编号：

- 早期过冷裕量接近零；
- 是否允许短暂负值，需要领域判断；
- 后期应平滑恢复到明显正过冷度；
- 不能出现无解释的过零或突然跳变。

SCMA 是连续热工状态量，允许平滑混合与渐变；这与 WSPY 的离散执行器规则相反，是案例设计的关键区别。

## 2. 数据准备

```bash
python3 scripts/case1118/preprocess.py \
  --case locac-scma \
  --data-root /Users/lanhu/Projects/NuclearPowerPlantAccidentData-main \
  --out public/data/case1118/locac-scma

python3 scripts/case1118/validate.py --root public/data/case1118/locac-scma
```

实际结果：`99 samples, 301 points, heldout=['LOCAC_050']`。

打开：

```text
http://localhost:5174/?ds=locac-scma
```

顶部应显示 `NPPAD · LOCAC · SCMA`，变量 `Temp Loop A subcooling margin (SCMA) — °C`。

## 3. 步骤一：任务声明与素材角色

```js
const t = window.__t2;
t.setTargetNew({
  name: 'LOCAC cold-leg subcooling critical transient',
  desc: 'Researcher-defined hypothesis: early subcooling margin stays near zero (test both non-negative and short negative trough), then recovers smoothly. SCMA semantics and negative values require expert confirmation.',
});
t.addRef('LOCAC_044', ['base']);
t.addRef('LOCAC_056', ['segment']);
t.addRef('LOCAC_075', ['segment']);
t.selectBase('LOCAC_044');
```

| 样本 | 角色 | 研究用途 |
| --- | --- | --- |
| `LOCAC_044` | 基源 | 早期接近零，后期恢复很弱 |
| `LOCAC_056` | 片段 | 具有明显恢复过程的备选供体 |
| `LOCAC_075` | 片段 | 早期有负谷的对照素材 |

领域观察（预研）：

```text
LOCAC_044：早期约 -0.12°C @ 350 s，3000 s 仅回到约 0.06°C；
LOCAC_056：早期最低约 +2.23°C，约 1970 s 出现约 30.1°C 的恢复峰，末端约 18.6°C；
LOCAC_075：早期约 -3.34°C @ 130 s，后段恢复并出现峰值；
LOCAC_050：早期最低约 +0.37°C @ 140 s，随后持续恢复，末端约 27.8°C。
```

## 4. 步骤二：批次 A——早期非负 + 平滑恢复

### 4.1 配方

```js
const t = window.__t2;
t.addDeform({ anchor: 35, width: 5, amp: 0.15 });    // 局部抬升早期低谷
const troughId = t.store.steps.at(-1).id;
t.addDeform({ anchor: 300, width: 100, amp: 25 });   // 平滑恢复项
const tailId = t.store.steps.at(-1).id;

t.setStepVary(troughId, 'pos', false);
t.setStepVary(troughId, 'amp', false);
t.setStepVary(troughId, 'width', false);
t.setStepVary(tailId, 'pos', false);
t.setStepVary(tailId, 'amp', false);   // 关键，原因见 §8 缺陷 L-1
t.setStepVary(tailId, 'width', true);  // 仅变化恢复时间尺度
```

为什么用 deform 而不是 transplant：

- SCMA 是连续状态量，平滑的 gaussian 调整符合热惯性与恢复过程的形态；
- 端点 restore 问题少；
- 不会因接缝把末端值突然拉回基源。

### 4.2 泛化设置

```text
基源替换：关闭
片段/纹理源替换：关闭
参数扰动：0（锁定恢复幅值）
区间平移：0
区间长度：0.08（恢复宽度 ±8%）
残差注入：0
```

### 4.3 生成与冻结

```text
数量：6
seed：20261119
```

导出：

```text
artifacts/case1118/locac-scma/candidates/frozen-A-nonnegative-recovery.json
artifacts/case1118/locac-scma/recipes/frozen-A-nonnegative-recovery-recipe.json
```

SHA-256（实际值）：

```text
candidate 2a0d5899237de220fbbc8389816cdfd459e7676042489436eb2113ed43e9b883
recipe    63747fd8b25ad6a32128576af5419de8e7533cf023fb2c9ae9c70f099d3cb705
```

重放：

```bash
node scripts/nppad/replay-check.mjs \
  artifacts/case1118/locac-scma/candidates/frozen-A-nonnegative-recovery.json \
  --data public/data/case1118/locac-scma
```

实际结果：`6/6 条候选在容差内可复现`。

## 5. 步骤三：批次 B——允许短暂负谷

### 5.1 配方差异

只改一处：

```js
t.updateStep(troughId, { amp: -1.5 });
```

其余步骤、泛化轴和 seed 不变，数量改为 3。

领域含义：这是与 A **相互竞争的物理假设**，不是“更差的候选”。专家需要判断短时负值在该模型中是否可解释。

导出：

```text
candidates/frozen-B-negative-trough.json
recipes/frozen-B-negative-trough-recipe.json
```

```text
candidate a1632f91c50f36a47c7ff01921802af73b615c919bb739341f179ef196b69980
recipe    95406c03a8393a76582f13a5ec0014daf5354b9f53dc65252e90a22791a118a7
```

重放：`3/3 条候选在容差内可复现`。

## 6. 冻结后评估

```bash
python3 scripts/case1118/evaluate-scma.py \
  --candidate artifacts/case1118/locac-scma/candidates/frozen-A-nonnegative-recovery.json \
  --data-root /Users/lanhu/Projects/NuclearPowerPlantAccidentData-main \
  --out artifacts/case1118/locac-scma/evaluation-A-nonnegative-recovery.json
```

对 B 同样执行一次。

### 6.1 结果

| 批次 | 候选数 | MAE (°C) | 早期最小值 | 负值点 | 过零次数 | 末端/峰值 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **A 非负早期 + 恢复** | 6 | **1.14–2.29** | +0.46 ~ +1.11 @340 s | 0 | 0 | 约 25.06 @2960–2970 s |
| B 允许负谷 + 恢复 | 3 | 1.56–2.33 | −0.52 ~ −1.00 @350 s | 7–10 | 2 | 约 25.06 @2960 s |

### 6.2 基线

| 方法 | MAE (°C) |
| --- | ---: |
| LOCAC_044 原样使用 | 9.23 |
| LOCAC_056 原样使用 | 12.09 |
| LOCAC_075 原样使用 | 5.32 |
| LOCAC_100 原样使用 | 5.05 |
| LOCAC 44/56 中点插值 | 6.78 |

### 6.3 解释与诚实边界

1. **构造显著优于所有简单基线**（1.14–2.29 vs 5.05–12.09）。这是本案例与原 LOCA-P 案例最重要的区别。
2. **两类假设可以同时量化**：A 无非负约束违反，B 有 7–10 个负值点和 2 次过零，MAE 只略差。哪个更合理不是数值决定的，而是领域判断。
3. **回顾性偏差必须声明**：恢复幅度与宽度是在查看参考与相邻曲线后选定的。冻结后评估保证“没有用评估结果回头改参”，但不能消除预研先验。
4. **maxJump ≈ 5.95 不是新引入的伪影**：基源本身在该时段就有约 6°C/10 s 的变化；构造没有显著增加最大跳变。
5. **单变量限制**：SCMA 不能证明与 P/TAVG/流量/水位一致；需要后续多变量检查和专家核验。

## 7. 领域知识如何实际改变操作

| 领域判断 | 实际配方变化 |
| --- | --- |
| 早期应接近零但可以讨论是否过零 | A 用 +0.15°C 局部抬升；B 显式改为 −1.5°C 形成负谷 |
| 恢复应是连续热过程 | 用宽 gaussian（width≈100 点）而不是阶跃或离散移植 |
| 恢复时间尺度可讨论，幅值由假设固定 | 锁定 amp，仅让 width 变化 ±8% |
| 不允许无依据的过零 | A 报告过零 0 次；B 标为 2 次并需专家判断 |
| 需要检查二次下坠与末端跳变 | 评估输出峰值时间、末端值和最大逐点跳变 |

## 8. 过程中发现的问题与缺陷

| 编号 | 现象 | 影响 | 处理 |
| --- | --- | --- | --- |
| **L-1** | `instantiateSteps` 对 `deform` 的 amp 在启用变异时硬钳制到 **±10**；本案例需要 25°C | 首次冻结的 6 条候选末端只有 10.1°C（应为 25.1），MAE 与形态全部失真，但生成仍返回成功 | 锁定 amp、仅变化 width；首次尝试归档到 `artifacts/case1118/locac-scma/attempt1-clamped-amp/`；该缺陷应作为系统修复项 |
| **L-2** | `transplant` 接缝端点保留基源值（seam=1 时首尾不替换） | 设计阶段测试：用 LOCAC_100 移植后，索引 299 达 28.4°C 而末点仍为 0.1°C，产生约 28°C 的末端突降 | 放弃移植方案，改用平滑 deform；记录为该操作在连续量上的边界缺陷 |
| L-3 | 参考样本在预研中已查看 | 不能声称严格盲测 | 文档明确标为回顾性参考对照 |
| L-4 | SCMA 负值与过零的物理解释未核实 | 不能断言“负值=沸腾”或“负值=错误” | 列为专家访谈首要问题 |
| L-5 | 评估脚本早期只包含 44/56/75 基线 | 缺失更接近参考的 LOCAC_100 对照 | 已补充 LOCAC_100（MAE 5.05） |

## 9. 对用户三点要求的满足情况

| 要求 | 满足方式 |
| --- | --- |
| 明确用户需求 | 构造“接近饱和边界、随后恢复”的临界过冷度候选，用于诊断规则讨论与模型压力测试 |
| 领域知识实际改变操作 | 过零假设区分 A/B；恢复过程用平滑项；幅值锁定、时间尺度可变 |
| 源/目标有结构 | 低谷、近零平台、恢复段、峰值时间；不是同一形态的数值缩放 |
| 简单基线不能轻易解决 | 最近邻 5.05–12.09、中点 6.78，构造 1.14–2.29 |
| 有验收对象 | 最小值/时间、过零次数、恢复斜率、峰值、末端、最大跳变 + 专家判断 |

## 10. 局限与专家问题

局限：

- 回顾性参考对照，非盲测；
- 单变量 SCMA，不能证明多变量物理一致；
- 恢复幅度受过预研影响；
- 没有真实领域专家反馈（D 类为空）。

建议向专家确认：

1. SCMA 在 PCTRAN 中的计算口径是什么？
2. 早期短暂负谷（约 −0.5 ~ −1.0°C，7–10 个采样点）应如何解释？
3. “接近零但不过零”是合理约束，还是研究者偏好？
4. 恢复段应同时检查 P、TAVG、TSAT、安注流量中的哪些变量？
5. 约 25°C、在 3000 s 附近达到的恢复是否具有讨论价值？
6. A/B 两类候选中，哪些可用于教学或模型压力测试，哪些不应使用？

## 11. 产物索引

```text
artifacts/case1118/locac-scma/
├─ freeze-manifest.json
├─ attempt1-clamped-amp/                # 因 deform amp 钳制而失败的首次冻结
├─ candidates/frozen-A-nonnegative-recovery.json
├─ candidates/frozen-B-negative-trough.json
├─ recipes/frozen-A-nonnegative-recovery-recipe.json
├─ recipes/frozen-B-negative-trough-recipe.json
├─ evaluation-A-nonnegative-recovery.json
└─ evaluation-B-negative-trough.json
```

一键复现：

```bash
python3 scripts/case1118/preprocess.py --case locac-scma --data-root /path/NuclearPowerPlantAccidentData-main --out public/data/case1118/locac-scma
node scripts/case1118/run-scma.mjs
node scripts/nppad/replay-check.mjs artifacts/case1118/locac-scma/candidates/frozen-A-nonnegative-recovery.json --data public/data/case1118/locac-scma
python3 scripts/case1118/evaluate-scma.py --candidate artifacts/case1118/locac-scma/candidates/frozen-A-nonnegative-recovery.json --data-root /path/NuclearPowerPlantAccidentData-main --out artifacts/case1118/locac-scma/evaluation-A-nonnegative-recovery.json
```