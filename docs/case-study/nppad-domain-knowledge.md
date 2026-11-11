# NPPAD 领域知识记录（第一轮）

> 证据类型：**A 文献事实 / B 数据事实 / C 研究者解释 / D 外部核验**。  
> 本轮没有真实领域专家参与，因此 **D 类为空**；不得把 LLM 输出或研究者解释写成专家意见。  
> 主要来源：NPPAD 原始论文 Qi et al. (2022), *Scientific Data* 9:766, DOI `10.1038/s41597-022-01879-1`；官方 README Table 1/2；`Variable_Power_Data/manifest.csv`。

## K1 三环路 PWR 的基本结构

- 类型：**A**
- 命题：NPPAD 的仿真对象是典型三环路压水堆；一回路包含反应堆压力容器、稳压器、主泵、蒸汽发生器一次侧和主管道，二回路通过蒸汽发生器、汽轮机、凝汽器形成热工转换，三回路为辅助/冷却系统。
- 来源：NPPAD 论文 “Description of nuclear power plants” 与 Fig. 1；论文摘要说明典型 PWR。
- 可支持：P（RCS 压力）、TAVG（RCS 平均温度）、LVPZ（稳压器水位）、WRCA/WRCB（冷却剂流量）等变量属于一回路/RCS 语义。
- 适用范围：PCTRAN 的三环路 PWR 模型，不等同于任何具体商业电厂。
- 不确定性：论文没有给出该模型对应的具体电厂型号/几何参数。

## K2 NPPAD 的生成方式

- 类型：**A**
- 命题：数据由 PCTRAN 仿真生成；原始发布包含 18 种运行/事故工况、1,217 个样本；每个样本包含运行参数、剂量、变量字典与瞬态报告。
- 来源：NPPAD 论文 Abstract、Data Records、Workflow overview；README “Introduction to the dataset”。
- 可支持：NPPAD 适合作为“仿真事故时序”的案例数据，不是实测数据。
- 不确定性：PCTRAN 的版本/输入参数在论文与本地文件中未完全展开。

## K3 采样与事故注入时间

- 类型：**A**
- 命题：原始 NPPAD 事故在全功率运行 **20 s** 注入；采样步长 **10 s**；平均仿真约 **4,000 s**。
- 来源：NPPAD 论文 Workflow overview：“each accident was inserted at the 20 s moment… time step … 10 s … average simulation time ~4000 s”。
- 可支持：时间窗口必须保留秒/相对时间语义，不能把索引当作秒。
- 不确定性：各样本实际结束时间不同（本审计 100–7,200 s）；20 s 对本地 CSV 的每条样本是否完全一致，需要 Transient Report/官方说明逐条核对。

## K4 LOCA 的压力与安注系统瞬态

- 类型：**A**（来自论文技术验证段；不是对本地每条曲线的重新证明）
- 命题：论文对 large LOCA 的 PCTRAN 验证描述：一回路冷却剂大量流失后 RCS 压力快速下降；安全壳压力上升，随后安全壳喷淋投入；HPI、accumulator、LPSI 随压力阈值依次投入；堆芯水位先下降后回升，燃料包壳/峰值燃料温度先升高后下降。
- 来源：NPPAD 论文 “Technical Validation — Normal operation with a large LOCA”、Figs. 12–13。
- 可支持：以 `P`（RCS 压力）作为 LOCA 主变量具有领域依据；`WHPI/WECS/LVCR/TFPK` 可作为辅助核验通道。
- 适用范围：large LOCA 的定性过程；不能直接外推到所有 small-break 或所有严重度。
- 不确定性：论文没有给出本地 1–100 severity 与 break area 的完整换算；本地 LOCA 的 P 曲线并不随 severity 单调（B 类数据事实）。

## K5 变量语义

- 类型：**A**（变量字典）+ **B**（实际取值范围）
- 命题：
  - `P` = Press RCS，单位 bar；
  - `TAVG` = Temp RCS average，单位 °C；
  - `LVPZ` = Level Pressurizer，单位 %；
  - `WLR` = Flow RCS leak，单位 t/hr；
  - `WHPI` = Flow HPI，单位 t/hr；
  - `WECS` = Flow Total ECCS，单位 t/hr；
  - `LVCR` = Level Core water，单位 M；
  - `DNBR` = Ratio Departure from nucleate boiling，单位 −。
- 来源：NPPAD README Table 2；本审计 `nppad-data-profile.json` 的实际范围/恒定率。
- 可支持：P/TAVG 适合作为主编辑变量；WLR/LVCR 不适合全库主案例（大量恒定/负值）。
- 不确定性：`DNBR` 极端值、`LVCR` 负值的物理含义需专家核验。

## K6 变功率扩展

- 类型：**A**（manifest/README）+ **B**（本地 MDB 读取）
- 命题：仓库另有 12 个变功率场景，功率变化速率 1%/min；事故注入时刻 905–2303 s 不等；每个场景 `case1.mdb/case1.txt/case1dose.mdb`。
- 来源：`Variable_Power_Data/manifest.csv`、`Variable_Power_Data/README.md`；本审计用 Access 驱动读取 12 个 `PlotData`。
- 可支持：可作为方案 C 的候选数据；但 11/12 场景存在 0 s 后时间大跨度跳变（B 类），必须先修复/标记，不能直接用于本轮主案例。
- 不确定性：时间断层是否为原始输出缺失、模拟器分段输出或数据导出问题，需向数据提供者核对。

## K7 仿真数据的解释边界

- 类型：**C 研究者解释**
- 命题：NPPAD 的范围与趋势可用于提出可视分析任务，但不能把仿真值当成真实电厂测量值或安全分析结论。
- 依据：A（论文明确 PCTRAN 仿真） + B（本审计发现负值/极端值/时间断层）。
- 需要外部核验：单变量 P 的编辑是否会破坏与 TAVG/流量/水位等变量的物理一致性；本轮不做多变量联合编辑，因此不能声称物理一致。

## K8 本研究中的知识缺口

- 类型：**C 研究者解释**
- 缺口：
  1. LOCA severity 编号与实际破口面积的精确映射（1–100 是否严格线性/百分比）；
  2. LLB/SLBIC 101、SGBTR 110 的额外文件语义；
  3. RI 负号的精确插入方向；
  4. `LVCR` 负值、`DNBR` 极值的物理/数值解释；
  5. Variable_Power 时间断层原因；
  6. 领域从业者对“中间 severity LOCA-P 构造任务”的接受度。
- 处理：不填补；写入 DECISIONS/后续专家核验问题。

## 来源记录模板（后续使用）

```text
知识编号：
领域命题：
来源标题：
作者/机构：
发表年份：
DOI/URL：
对应章节或页码：
可支持的结论：
适用范围：
不确定性：
证据类型：A/B/C/D
```
