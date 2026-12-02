# StateForge 文献证据包

截至 2026-12-02。文献身份、出版状态及支持点以原论文或正式会议/期刊记录为准；每篇的版本、已读范围、支持命题和 StateForge 关系推断见同目录的 `literature.json`。检索使用公开题名、作者和方法关键词，没有把未发表实验结果或内部文件内容发给外部服务。

## 文献关系

### 生成模型与上下文表示

- **Attention Is All You Need（NeurIPS 2017）**给出自回归解码器中的因果掩码、缩放点积注意力、多头注意力、位置前馈网络与位置编码。它适合支持本章对“上下文如何进入模型计算”的必要说明；原论文任务是序列转换，不能当作现代对话 agent 外部状态管理的证据。引用键：`vaswani2017attention`。

### 多轮需求、长上下文与任务交互

- **Laban et al.（ICLR 2026）**对完整规格与分片后逐轮披露的指令进行对比，并区分 Fully-specified、Sharded、Concat、Recap、Snowball 等条件。该工作支持把多轮需求保持与恢复作为需要单独测试的能力；它的实验是模拟对话任务，不能当作 StateForge 工具使用结果。引用键：`laban2026multiturn`。
- **SWE-INTERACT（arXiv 2026）**把代码任务转成用户模拟器逐步披露需求、检查工作区并反馈修改的交互过程。它提供了单轮 issue-resolution 之外的评测先例，但不是状态管理系统。引用键：`raghavendra2026sweinteract`。
- **Lost in the Middle（TACL 2024）**在多文档问答和键值检索任务中改变证据在长输入里的位置，报告中间位置的相关信息较难利用。它说明窗口长度不能替代有效检索与位置安排，但不能直接外推为多轮 agent 的实测失败率。引用键：`liu2024lostmiddle`。
- **SWE-bench（ICLR 2024）**以预先给定的 issue 与代码库作为输入、以补丁和测试验证任务完成，代表成熟的单任务仓库修复协议。写 StateForge 的多轮任务协议时，应与这种一次性、完整规格设置区分。引用键：`jimenez2024swebench`。

### 基础 agent、工具接口与记忆机制

- **ReAct（ICLR 2023）**交错生成推理、行动和环境观察，可用于说明原生工具循环。它不包含 StateForge 所述的用户要求槽位或计划版本机制。引用键：`yao2023react`。
- **SWE-agent（NeurIPS 2024）**研究 agent-computer interface 如何组织文件浏览、编辑、执行命令与返回反馈；其历史处理也记录在附录。它改变并设计交互接口；项目简述中的 StateForge 则是在现有 agent 请求前临时注入状态。引用键：`yang2024sweagent`。
- **MemGPT（arXiv 2023/2024）**以层次化记忆和控制流扩展有限上下文；**Reflexion（NeurIPS 2023）**将环境反馈写成跨试次反思；**A-Mem（NeurIPS 2025）**动态构建和演化语义关联记忆。三者分别覆盖上下文分页、试错反思和语义记忆组织，可帮助界定 StateForge 的设计对象：依项目简述，它维护的是显式用户要求、槽位与版本及其派生依赖，不是通用上下文分页、反思缓冲或语义笔记图。引用键：`packer2023memgpt`、`shinn2023reflexion`、`xu2025amem`。

### 外部状态与长时程 runtime 的最近邻

这些工作是定位 StateForge 时最需要正面讨论的近邻，不宜被放在一般背景里一笔带过。

- **LongHorizon-Harness（arXiv 2026，v2）**把任务状态置于执行器外，以 Manage-Execute-Audit 循环分配子任务、在新上下文中执行，并由只读审计器核验环境变化。其状态跨轮次由审计报告承载。它与 StateForge 都在现有 agent 周围维护显式状态；差异应限于实际实现：StateForge 项目简述所说的是用户意图实体/槽位/版本、依赖计划失效和请求时 gateway 注入，而不是三个角色的 MEA 分工。引用键：`ma2026longhorizonharness`。
- **Ledger（arXiv 2026，v1）**从读、改、命令事件确定性维护仓库执行账本；一条路径在模型生成动作前注入状态视图，另一条路径在命令执行前治理重复或无效动作。这与 StateForge “在原生请求边界加入状态”有直接运行时重叠。StateForge 可作的窄化区分，是其被定义为面向用户要求和派生计划的槽位/版本账本；不要写成首个状态注入层，也不要暗示其具有 Ledger 的命令治理。引用键：`wang2026ledger`。
- **StateTape（arXiv 2026，v1）**根据代码符号图和写操作识别可能失真的仓库证据，并沿依赖边检索下一编辑需要的上下文。它与版本失效和依赖传播机制相关；区别是它解决代码仓库内的动作条件上下文新鲜度/选择，StateForge 简述所指的是更高层用户实体槽位及其派生计划。引用键：`yu2026statetape`。
- **StateHarness（arXiv 2026，v1）**在对话外持久化任务状态、事件日志、关系笔记和操作指引，更新简短工作摘要，查找可能受修改影响的相关文件，并可在执行异常时重查旧证据。它与 StateForge 都涉及跨步骤的可演化状态与后续决策支持，是关于“长期状态维护”贡献边界的重要近邻。应把区别限定在项目简述中明确的表示、版本和失效规则，不据此宣称绝对新颖。论文还报告完成与一致性指标并不总同向；其回归数值只属于该论文。引用键：`zou2026stateharness`。
- **StateGuard（arXiv 2026，v1）**将数据分析中的约束、带版本变量、中间结论及跨状态关系建成外部状态图，按运行证据检查状态有效性，并沿依赖关系定位与修复失效产物；方法还包括经理模块的反事实监督与有效性引导策略优化。它与 StateForge 的“版本化状态—依赖失效”直接重叠，应列为最近邻。能够区别的范围是状态对象与学习/运行机制：StateGuard 面向数据分析产物并训练状态管理器；StateForge 简述面向用户意图槽位与派生计划，由 gateway 临时注入请求且不改权重。引用键：`liao2026stateguard`。
- **PoS（arXiv 2026，v1）**在推理期显式维护包含当前世界估计和未解决任务要求的 belief state，对状态一致性和任务进展进行监测，并针对停滞模式恢复。它与 StateForge 都把可更新任务信息置于原始对话历史之外；StateForge 简述则将重点放在用户实体/槽位/版本及其计划依赖失效。引用键：`luo2026pos`。

## 可直接转入正文的论证顺序

1. 先以 ReAct 概括 agent 的推理—行动—观察循环，再以 MemGPT 与 Lost in the Middle 说明记忆分页和长上下文利用是相关但不同的问题。
2. 用 Laban et al. 与 SWE-INTERACT 引出用户逐轮补充目标时的任务发现、要求保留与执行修订问题；用 SWE-bench 说明传统完整规格代码任务未覆盖同一交互过程。
3. 用 SWE-agent 交代工具接口会影响 agent 可执行的操作及其观察；再把 Reflexion、A-Mem 放入不同记忆机制谱系。
4. 将 StateForge 与 StateGuard、PoS、LongHorizon-Harness、Ledger、StateTape、StateHarness 逐项比较表示对象、状态更新/失效规则、验证权威和注入/动作治理边界。对 StateForge 的区别来自项目提供的设计描述；文献支持的是近邻方法，不是 StateForge 效果证据。

## 引用与解释边界

- `literature.json` 的 `source_supported_points` 是原文支持的概述；`relation_to_stateforge_inference` 是基于项目简述作的比较推断。正文写作时不要把推断改写成原文结论。
- StateTape、LongHorizon-Harness、SWE-INTERACT、Ledger、StateHarness、StateGuard、PoS 在本次核验中均为 arXiv 预印本，需按预印本身份标注；LongHorizon-Harness 的 arXiv 记录主分类为 cs.CV，页面未显示会议/期刊发表状态。不能用预印本的外部实验结果替代 StateForge 的实际运行结果，也不能跨任务、模型或 verifier 直接比成绩。
- 所有引用仅承担背景、相关工作与评测设计论据。StateForge 的样本量、模型设置、基线、日志观察和指标必须由本项目实际方法与实验记录支撑；外部论文不能补出或推定 StateForge 的实验值。
- Reflexion 的 NeurIPS 2023 正式记录列五位作者，arXiv v4 另列 Edward Berman；本包的引用键采用正式会议版本作者表。
- 当前来源集覆盖对话可靠性、上下文管理、工具接口、编码 agent 基准和最直接的长时程状态 runtime 近邻。它足以支持报告的相关工作结构，但不构成对所有长期记忆、agent runtime 或近期预印本的穷尽性新颖性审计。

