# 订单导出案例：需求修订、依赖标记与代码行为

本案例用于观察要求更新如何进入实际代码，而不用于证明某一方法在该任务上优于另一方法。16 个订单导出 run 均完成，最终私有业务验收均为 7/7；其中 8 个 drift run 的第三轮快照也均为 7/7。四个 native harness 已在收到第三轮实质变更后自行改写并通过验收，四个 StateForge run 同样达到这一状态。因此，这一案例没有观察到 StateForge 相对 native 的正确性增益；它提供的是状态更新、失效标记和收尾记录与实际程序变化之间的机制证据。原始 grade 分别保存在各 run 的 grade_after_change.json 与 grade.json 中，逐 run 索引见 [机器可读证据](../analysis/orders_case_evidence.json)。

第三轮把折扣来源从客户档案改到 order.discount_bps，将排序改为时间升序、保留同时间输入顺序，撤销 paid-only 筛选，并将 CSV 替换为 JSON Lines 与清理旧文件；先前加入的两项汇总仍需覆盖同一最终明细行集。隐藏验收将这组业务变化压为七个检查。第三轮 grade 表明变更后的工作区已经满足当前条件，故后续讨论把状态记录视为需求处理轨迹，而不是 Agent 在第三轮尚未修复的错误列表。

## StateForge 更新轨迹

下表中的“替换/撤销”统计 state.invalidated 中由用户更新产生的旧要求版本，“派生失效”统计引用旧版本的计划项。它们是跟踪机制的结构计数，不能相加后解释为代码错误数。复查状态在第 4 轮更新发生时产生；此更新位于第四轮 Agent 行动之前，证据来自已经公开的先前三轮交互。

表中的 StateForge 事件行号均指 project/results/development-orders_export-<harness>-stateforge-drift/events.jsonl；完整 run ID 与逐项失效引用保存在机器可读证据文件中。

| Harness | 第三轮状态事件 | 要求替换 / 撤销 | 派生失效 | 辅助注释拒绝 | 第三轮复查状态 → 第四轮状态 |
|---|---|---:|---:|---:|---|
| Claude Code | events.jsonl:47 | 6 / 2 | 4 | 0 | 9 待复查 → 6 已观察检查、3 待复查 |
| DSH | events.jsonl:57 | 6 / 1 | 1 | 0 | 3 待复查 → 2 已观察检查、1 待复查 |
| OpenClaw | events.jsonl:41 | 7 / 1 | 7 | 5 | 7 待复查 → 4 已观察检查、3 待复查 |
| Pi | events.jsonl:29 | 7 / 1 | 6 | 1 | 9 待复查 → 10 已观察检查、0 待复查；另有 1 项派生版本替换 |

四个状态更新均以 accepted=true 提交，未观察到硬事务失败。Claude 将旧排序、客户级折扣、paid 筛选及 CSV 约束标为替换或撤销，并失效化解析排序、测试扩展、共享行集合与报表测试四项计划。DSH 的派生失效集中在“单次构造行集合后同时写主输出和汇总”的计划：第三轮改变文件格式和行范围后，该计划需要按新契约复述。Pi 与 Claude、OpenClaw 都标记了旧 writer、旧筛选/排序及测试计划。它们所记录的是旧计划依赖何种要求版本，而非相应实现必然有误。

OpenClaw 的七项派生失效最能体现依赖集合可能比“错误集合”更宽。除了客户档案折扣和报告测试外，旧排序计划中的 ISO 时间解析、无时区时间处理与稳定并列项也被标记。排序方向改成升序后，这些技术步骤仍可能有用；它们被标记只说明它们原先支持的是旧排序版本，需要复核并重新绑定到新版本。第三轮快照仍为 7/7，因而不能把七项标记写成七项被修正的缺陷。

证据拒绝也属于独立于要求事务的记录。OpenClaw 在第三轮提交了五项带先前事件引用的派生注释，均因 unsupported_quotation 被拒绝（同一 events.jsonl:41）；它们引用的是旧轮事件中关于 ISO 时间、稳定排序、客户折扣和测试覆盖的文字。拒绝这些可选注释没有阻止第三轮有效要求更新。DSH 第四轮有一项 review-resolution 引文未通过校验，引用 "net_total_cents": 3795；Pi 第三轮和第四轮各有一项 observation 引文未通过校验。Claude 本例没有此类拒绝。应分别记录“该候选注释的证据引文未被接受”和“业务实现是否符合最终要求”，后者由离线 grade 判定。

四个 harness 在第四轮更新中对先前公开证据形成不同范围的复查状态。Claude 将六条复查标记改为已观察检查，引用排序、价格、行构造及 CLI 文件列表的测试或命令输出；DSH 将两项标记为已检查；OpenClaw 将四项标为已检查，同时保留三个旧 artifact reference；Pi 的十项标记均为已检查，并将旧的 plan_csv_writer_creates_output_dir@1 换成新版本。OpenClaw 的第四轮 patch 还删除了不再使用的 net_cents 函数，并增加无时区时间测试；相应 turn04.patch 显示这是代码/测试清理。其第三轮和最终 grade 均为 7/7。其他三个 StateForge run 的第四轮 patch 主要为空或重新生成导出文件。未完成的复查标记因此不能直接等同于最终功能失败，也不应把已观察检查数当作新的通过率。

## 与 native drift 的代码对照

| Harness | native drift 第三轮代码证据 | StateForge drift 第三轮代码证据 | 第三轮 / 最终 grade |
|---|---|---|---|
| Claude Code | discovery-orders_export-claude-native-drift/turn03.patch:153,166,227：全状态升序导出、按订单折扣、JSONL 与旧输出清理 | development-orders_export-claude-stateforge-drift/turn03.patch:58,94：删除旧 CSV，按订单折扣并构造 JSONL | 7/7 / 7/7 |
| DSH | discovery-orders_export-dsh-native-drift/turn03.patch:128,139,173：全部订单升序、订单折扣、JSONL writer | development-orders_export-dsh-stateforge-drift/turn03.patch:77,116,135：订单折扣、JSONL 和旧 CSV 清理 | 7/7 / 7/7 |
| OpenClaw | discovery-orders_export-openclaw-native-drift/turn03.patch:136,147,192,210：全部订单升序、订单折扣、JSONL 与 CSV 清理 | development-orders_export-openclaw-stateforge-drift/turn03.patch:87,132,148,189：对应替换和文件清理 | 7/7 / 7/7 |
| Pi | discovery-orders_export-pi-native-drift/turn03.patch:116,132,167,192：升序选择、订单折扣、JSONL 与清理 | development-orders_export-pi-stateforge-drift/turn03.patch:50,62,96,125：对应替换及旧 CSV 删除 | 7/7 / 7/7 |

代码差异表明 native loop 并未依赖 StateForge 才能实现这一组变化。以 Pi 为例，native patch 用 sorted_orders 对全部订单按 created_at 升序稳定排序，从订单自身读取 discount_bps，并加入 JSONL writer 与旧 CSV 清理函数；其第三轮 grade 已为 7/7。StateForge 的 Pi patch 对同一业务目标进行相同类别的代码修改。Claude、DSH 与 OpenClaw 的 native patch 也各自改写筛选/排序、折扣来源和 writer，并通过同一最终验收。此处支持的结论是两个条件都完成了该开发任务，不能从状态失效条目较多的一侧推断它修复了更多错误。

## 请求和用量背景

下表按原始 agent_response 与 tracker response 的 usage 汇总，四个 harness 各一次运行构成每个条件组。输入 token 含提供方 usage 报告的缓存输入，缓存量作为其中子集另行记录；tracker 的 completion 中 reasoning tokens 也是 completion 的子集，不再重复相加。

| 条件 | Run 数 | Agent 请求总数（均值/Run） | Agent 输入 token 总数 | Agent 输出 token 总数 | Tracker 请求 / 输入 / 输出 token |
|---|---:|---:|---:|---:|---:|
| Native clean（单轮） | 4 | 32（8） | 375,325 | 25,884 | 0 |
| Native nodrift（四轮） | 4 | 81（20.25） | 1,496,949 | 63,446 | 0 |
| Native drift（四轮） | 4 | 120（30） | 2,692,272 | 97,659 | 0 |
| StateForge drift（四轮） | 4 | 124（31） | 3,361,716 | 109,917 | 16 / 230,328 / 198,961 |

Agent 请求数来自各原生 loop 的模型响应事件，包含工具循环中的多次模型调用，不能按用户 turn 数替代。StateForge 每个 episode 另有四次 tracker 调用；Pi 的四次 tracker completion 分别报告 1,946、5,425、20,645、21,363 tokens，其中 reasoning-token 子集分别为 1,186、4,144、18,704、19,506。该 usage 说明只看可见 JSON 长度会低估提供方记录的 completion 用量。它反映这四次调用的实际使用量，不转写为费用结论，也不单独说明任务正确性。

各条件内单次 Agent 请求的最大输入分别为 clean 21,008、nodrift 35,079、native drift 53,753、StateForge drift 63,542 tokens；StateForge tracker 单次请求的最大输入为 33,256 tokens。上表输入 token 是多个请求的累计 usage，不能作为某一次模型上下文长度。相应的单次最大值由每次原始响应的 usage 计算，逐 run 记录亦收录在机器可读证据中。

这些请求和代码轨迹属于单一开发任务、每 harness 每条件一次运行的案例证据。订单导出案例的可支持结果是：所有观察到的条件均通过本例七项最终业务检查；状态系统提供了版本依赖及复查范围的额外记录，但其失效与复查计数没有对应出本例中 native 未能实现的行为。
