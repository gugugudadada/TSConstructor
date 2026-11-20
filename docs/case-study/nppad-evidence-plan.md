# NPPAD 证据计划（第一轮）

> 目标：让案例的每个关键结论都能追溯到数据、文献、操作或真实反馈；不伪造专家与实验。  
> 关联：`nppad-case-protocol.md`、`nppad-domain-knowledge.md`、`nppad-requirements.md`。

## 1. 证据等级

| 等级 | 含义 | 本案例中的例子 |
| --- | --- | --- |
| A | 可靠公开文献 | NPPAD 论文对 LOCA/PCTRAN 的说明 |
| B | 实际数据计算 | LOCA 样本数、severity 范围、P 范围、时间步长 |
| C | 研究者解释/设计 | “中间 severity P 构造”任务、操作选择理由 |
| D | 外部真实反馈 | 领域从业者实际审阅意见（本轮为空） |

## 2. 证据清单与存放位置

| 证据 | 文件/位置 | 状态 |
| --- | --- | --- |
| 数据统计与质量 | `docs/research/nppad-data-profile.json`、`nppad-data-audit.md` | 已完成 |
| 领域知识来源 | `docs/case-study/nppad-domain-knowledge.md` | 已完成 |
| 需求映射 | `docs/case-study/nppad-requirements.md` | 已完成 |
| Case protocol | `docs/case-study/nppad-case-protocol.md` | 已完成 |
| 数据预处理配置 | `public/data/nppad/manifest.json` + `scripts/nppad/preprocess.py` | 已实现（浏览器只含构造池） |
| 源集/held-out manifest | `public/data/nppad/manifest.json`；held-out 只记录范围，不进入浏览器 | 已实现 |
| Recipe 导出 | `artifacts/nppad-case/recipes/` | 待执行 |
| 候选导出 | `artifacts/nppad-case/candidates/` | 待执行 |
| 冻结记录（SHA-256/时间戳/checksum） | `docs/case-study/nppad-case-log.md` 冻结点小节 + `artifacts/nppad-case/manifest.json` | 待执行 |
| 每轮操作日志 | `docs/case-study/nppad-case-log.md` | 待执行 |
| 截图 | `artifacts/nppad-case/screenshots/` | 待执行 |
| 对照指标 | `artifacts/nppad-case/evaluation.json` | 待执行 |
| 专家反馈 | `docs/case-study/nppad-expert-review.md` | 未开始（D 类为空） |

## 3. 每个结论的最小证据

| 结论 | 最小证据 |
| --- | --- |
| NPPAD 适合作为仿真事故案例 | A 论文 + B 数据计数 |
| P 作为主变量合理 | B 非恒定率/范围 + A LOCA 压力响应 |
| 不使用 WLR/LVCR 作主变量 | B 恒定率/负值 |
| 0–3000 s 窗口合理 | B LOCA 最短 302 行 + 步长 10 s |
| 构造任务有效 | C protocol + 实际 recipe/候选 + held-out 对照 |
| 结构匹配是否有效 | 实际操作日志 + 失败/成功记录 |
| 单变量限制 | 操作记录 + 未参与的辅助通道（TAVG/WLR 等）+ 反思 |
| 领域正确性 | D 类反馈；没有则明确写“未验证” |

## 4. 可复现性

必须保存：

- 原始数据路径与版本（不复制 15 GB 原始 MDB）。
- 预处理脚本版本、配置、窗口、排除规则。
- 每个源样本的 stable ID、scenario、severity、原始文件。
- held-out 45–55 的清单与排除原因。
- recipe（steps、参数、target、seed）。
- 候选导出（values、recipe、base ID、time mapping）。
- 操作日志与截图文件名。

## 5. 评价指标（仅离线，须与 `scripts/nppad/evaluate-heldout.py` 实际支持对齐）

- RMSE / MAE（P，bar，0–3000 s）。
- bias、最大绝对误差。
- 初始基线差、末端差、最小值差；0/500/1000/1500/2000/2500/3000 s 检查点误差。
- severity 45/55 中点线性基线（linearBaseline）作对照。
- DTW **本轮不评估**（脚本未实现，见 `docs/review/20261113-current-audit.md` D-05），证据口径不含 DTW。
- 人工审阅：是否出现不自然接缝、是否保持单调/转折结构、是否可由步骤解释。
- 不把上述指标做成产品评分/自动裁决模块。
- **评估纪律**：仅冻结后运行（见 protocol §7.1）；主候选选择规则先于评估写入 case log；附全批指标表防 cherry-pick。

## 6. 外部核验计划

- 第一轮：2 页背景材料，核对事故类型、P 语义、单位、NPPAD 来源、研究者解释；记录正确/错误/不严谨/无法判断。
- 第二轮：3–5 组“原始 vs 编辑 vs 候选”，请其判断基本合理/明显疑问/不合理/无法判断。
- 反馈文档必须区分“专家认可”“专家提问”“无法判断”“研究者修正”。
- 若只完成一轮，不得写成长期协同设计。

## 7. 风险与缺口

- 没有真实专家反馈前，所有领域解释只能是 C 类。
- held-out 50 本身是仿真样本，不是“真实目标”；构造成功不等于物理正确。
- 单变量 P 不能代表多变量 RCS 状态；不能据此声称事故诊断/安全结论。
- 变功率扩展时间断层未解决，本轮不作为主案例。
