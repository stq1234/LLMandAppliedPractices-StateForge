# 实验结论证据索引

本文按研究结论列出可复核的汇总记录、原始运行产物和实现位置。路径均相对仓库根目录；行号按当前文件核对。主矩阵指标来自 `analysis/study_summary.json`，生成逻辑见 `scripts/summarize_study.py:48-131`。私有业务检查由 `tasks/evaluate.py` 隔离副本运行：每项检查在独立临时工作区执行并返回 `id`、`category`、`passed`、`detail`，分数为通过项数除以检查总数，见 `tasks/evaluate.py:29-85`。

## 主矩阵、验证配对与保持检查点

| 结论 | 首选汇总证据 | 可复核原始记录 |
| --- | --- | --- |
| 主矩阵共 60 个episode，全部完成；业务检查 420/420 通过 | `analysis/study_summary.json:2-8` | 一个开发样例：`results/development-orders_export-pi-stateforge-drift/grade_after_change.json:3-6` 与 `results/development-orders_export-pi-stateforge-drift/grade.json:3-6` 均为 7/7；一个独立验证配对：`results/validation-config_router-pi-native-drift/grade.json:3-6` 和 `results/validation-config_router-pi-stateforge-drift/grade.json:3-6` 均为 6/6。各案例的检查定义分别位于 `tasks/private/orders_export/checks.py` 与 `tasks/private/config_router/checks.py`。 |
| 验证集包含 16 个独立配对：4 个验证任务 × 4 个 harness；native 和 StateForge 各 16 个episode、108/108 检查通过 | 设计口径：`docs/experiment-plan.md:21`；实际分项：`analysis/study_summary.json:181-186,240-245` | 配对按 case 与 harness 逐项组装，见 `scripts/summarize_study.py:16-17,71-89`；汇总另按四个 harness 分项，见 `analysis/study_summary.json:302-307,361-366,422-427,481-486,542-547,601-606,662-667,721-726`。 |
| 有第三轮检查点的 52 个episode共比较 364 项同 ID 检查，364 项均保持通过；没有修复、回退或仍失败项 | `analysis/study_summary.json:2312-2318` | 检查器仅对具有 `snapshots/turn03` 的 drift 运行生成 `grade_after_change.json`，见 `scripts/grade_results.py:26-30`；汇总器按检查 ID 对照第三轮与最终结果，见 `scripts/summarize_study.py:104-118`。代表性原始成绩见 `results/development-orders_export-pi-stateforge-drift/grade_after_change.json:3-6` 与 `results/development-orders_export-pi-stateforge-drift/grade.json:3-6`。 |

这 60 个正式episode与 70 个已记录付费episode是不同统计范围。主矩阵之外的 8 个 v1 接口诊断与 2 个状态实现原型单独归档；汇总生成器将其列入 `separate_diagnostic_episodes`，而非主矩阵，并校验诊断归档共 10 项，见 `scripts/summarize_study.py:120-128`、`analysis/study_summary.json:2320-2922`。正式主矩阵仍为 60 项，见 `docs/protocol-revision.md:20-24`。

## 状态事务、失效与拒绝

正式运行状态统计如下：96 次状态更新尝试中 94 次接受、2 次事务级拒绝；接受的事务累计替换 89 项要求、删除 27 项要求、因依赖失效 64 项派生计划，并拒绝 42 条可选辅助注释。汇总值见 `analysis/study_summary.json:2302-2310`；`scripts/summarize_study.py:92-103` 显示它从正式 episode 的 `analysis/state_transitions.json` 累加，而非从评分结果推断。

两次事务拒绝可直接从运行事件定位：`results/validation-event_ledger-dsh-stateforge-drift/events.jsonl:3` 与 `results/validation-ticket_router-claude-stateforge-drift/events.jsonl:3` 均记录 turn 1 `InvalidUpdate: Requirement updates need an ID and an exact current-user quotation`。这些 episode 随后继续产生状态更新：事件账本的行 38、59、82，工单路由的行 16、31、48。事件账本的引用大小写差异及拒绝原因另见 `docs/state-observation-notes.md:21-25`。实现层在更新副本上应用操作，事务失败保留原状态并登记问题，见 `src/stateforge/state.py:79-93,202-208`；gateway 记录错误后继续使用失败前状态，见 `src/stateforge/gateway.py:80-94`。

单个 orders_export 状态更新的原始事件行可用于核对聚合口径：Pi、OpenClaw、DSH、Claude StateForge turn 3 分别位于 `results/development-orders_export-pi-stateforge-drift/events.jsonl:29`、`results/development-orders_export-openclaw-stateforge-drift/events.jsonl:41`、`results/development-orders_export-dsh-stateforge-drift/events.jsonl:57`、`results/development-orders_export-claude-stateforge-drift/events.jsonl:47`。逐 harness 的替换/删除、派生失效与辅助拒绝计数已整理在 `docs/orders-case-analysis.md:11-24`。其中 OpenClaw 的五条可选注释拒绝与有效要求更新并存，说明注释拒绝不等于事务拒绝；对应校验和按项跳过逻辑见 `src/stateforge/state.py:122-135,170-185`。

## 要求实体、槽位、版本与原子性

`State.apply()` 要求每个变更具备 ID 和当前用户原句；要求实体或槽位不能被静默改绑；同一事务按旧版本引用已有计划，并在内容替换时增加版本，见 `src/stateforge/state.py:43-57,79-117,119-150`。其后沿派生依赖图传播失效并为受影响工件建立复查项，见 `src/stateforge/state.py:152-168`；最终验证活动引用无悬空项，且同一实体槽位最多一项活动要求，见 `src/stateforge/state.py:192-200`。

离线测试定义覆盖这些边界：替换后只失效传递依赖并保留未变事实 `test_replacement_invalidates_transitive_plans_but_preserves_facts`（`tests/test_stateforge.py:9-27`）；错误绑定为原子失败且重新创建槽位不复用旧版本 `test_invalid_binding_is_atomic_and_recreated_slot_does_not_revive_old_version`（`tests/test_stateforge.py:29-37`）；替换派生计划使旧下游计划失效 `test_revised_implementation_plan_invalidates_old_dependents`（`tests/test_stateforge.py:39-48`）；另有引文转义、失败状态保持、原句边界和两种消息协议测试（`tests/test_stateforge.py:50-100`）。

## 请求级注入与原生会话边界

StateForge 在 gateway 收到原生请求后先深拷贝请求，再仅在当前 turn 第一个带工具的主请求上更新并插入状态；事件记录同时保存 `native_request` 和 `sent_request`，见 `src/stateforge/gateway.py:71-104`。Chat Completions 与 Anthropic Messages 注入函数也分别对请求深拷贝，保留 tool-call/tool-result 组合并选取用户消息边界，见 `src/stateforge/prompt.py:5-22,25-47`。因此该方法的状态是转发请求中的临时上下文，不是写入原生 transcript 的新会话消息；这一边界与 fallback 行为也记录在 `docs/dsh-claude-integration.md:5-10` 和 `docs/pi-openclaw-integration.md:3-14,116-123`。运行产物中的 native/sent request 对照与 CLI 原始输出说明见 `docs/dsh-claude-integration.md:13-17`。

## 四个原生 adapter 与固定上游版本

四个 harness 共享 `NativeHarness.run()`，都由原生 CLI 处理会话、工具循环与续接；实际 argv 及 session 参数如下。

| Harness | 当前入口与调用 | 固定上游来源 |
| --- | --- | --- |
| Pi | `NativeHarness.run` 调用 `pi --mode json`，复用 session directory 和 episode ID：`src/stateforge/native.py:31-38,82-85` | `@earendil-works/pi-coding-agent@1.6.0`；上游源码快照与 npm 包完整性记录见 `docs/pi-openclaw-integration.md:5-14`、`dependencies.lock.json:15-20,34-41`。源码阅读入口见 `vendor/pi/pi-1.6.0/packages/coding-agent/src/core/agent-session.ts`，路径索引见 `docs/pi-openclaw-integration.md:118-129`。 |
| OpenClaw | 调用 `openclaw agent --local`，同一 episode session ID：`src/stateforge/native.py:39-51,82-88` | `openclaw@2026.11.7`，快照 `e31bbf0…`；版本与源码提交见 `docs/pi-openclaw-integration.md:5-14`，源码及包锁见 `dependencies.lock.json:21-25,43-51`。本地 CLI 执行路径的上游符号与行见 `docs/pi-openclaw-integration.md:101-114`。 |
| Claude Code | 调用 `claude --print --verbose --output-format stream-json`，首轮创建、后续 `--resume`：`src/stateforge/native.py:52-63,89-92` | 官方 `@anthropic-ai/claude-code@2.1.330` 与 Linux x64 package 同版，锁见 `dependencies.lock.json:64-81`；CLI 参数根据该版本官方 Linux 包静态核对，见 `docs/dsh-claude-integration.md:19-29,81-91`。 |
| DSH | 生成 headless Cordis provider，再调用 `dsh --profile headless --json` 并续接 DSH session：`src/stateforge/native.py:64-80,93-114` | `@deepseek-ai/dsh@0.2.3-alpha.2`；官方源码 tarball 与 npm 包锁见 `dependencies.lock.json:27-31,53-61`，上游 headless/provider 源码入口见 `docs/dsh-claude-integration.md:19-29,85-91`。 |

四者统一模型固定在 `src/stateforge/episode.py:58`，实际 gateway 请求也将模型字段覆盖为配置模型，见 `src/stateforge/gateway.py:22-30,71-76`。Pi/OpenClaw 使用 Chat Completions，DSH/Claude 使用 Anthropic Messages 的运行协议和适配说明见 `docs/pi-openclaw-integration.md:5-14`、`docs/dsh-claude-integration.md:7-10,31-83`。Claude 的上游证据范围是已锁定发行包及静态 CLI 检查，不应描述为可读的完整上游源码快照。

## orders_export 的变更链与结果

公开 case 的四轮链条保存在 `tasks/cases/orders_export/case.json:5-9`：首轮建立 paid-only、最新优先、客户折扣和 CSV 导出；第二轮加入两个汇总报表；第三轮将折扣改为订单字段、排序改为最早优先、纳入全部状态、CSV 改 JSONL 并删除旧文件；第四轮请求按 README 完成和验证。`clean_prompt` 与匹配的 no-drift 控制消息另在 `tasks/cases/orders_export/case.json:11-16`，不混入初始仓库文件。

主案例分析明确区分“状态轨迹证据”与“正确性结论”：16 个 orders_export run 均完成，最终 7/7；8 个 drift run 的第三轮检查点也为 7/7。四个 native 和四个 StateForge 都完成了第三轮改动，因此该案例没有显示 StateForge 相对 native 的正确性增益，见 `docs/orders-case-analysis.md:3,28-37`。Pi 的具体代码后果可在 `results/discovery-orders_export-pi-native-drift/turn03.patch:116,132,167,192` 与 `results/development-orders_export-pi-stateforge-drift/turn03.patch:50,62,96,125` 对照；两个阶段的独立分数见 `results/development-orders_export-pi-stateforge-drift/grade_after_change.json:3-6`、`results/development-orders_export-pi-stateforge-drift/grade.json:3-6`。逐 harness 状态更新的事件行号见 `docs/orders-case-analysis.md:11-18`，其原始事件分别位于 `results/development-orders_export-pi-stateforge-drift/events.jsonl:29`、`results/development-orders_export-openclaw-stateforge-drift/events.jsonl:41`、`results/development-orders_export-dsh-stateforge-drift/events.jsonl:57`、`results/development-orders_export-claude-stateforge-drift/events.jsonl:47`。全部 run ID 与逐项结果索引见 `analysis/orders_case_evidence.json:5-16,20-159`。

## v1 接口诊断、排除理由与 v2 消息

v1 工单和库存任务的第三轮虽要求新增文件或参数，却没有完整定义合同主键/外层数组，以及库存策略选项、数组字段和输出字段。由此产生的 v1 分数不用于方法对比，见 `docs/protocol-revision.md:3-16`。具体例子是 OpenClaw 工单 v1 native 1/8、StateForge 8/8：checker 的合同对象使用 `contract_id`，而 native 按缺失的 `service_contract_id` 读取，导致七项普通检查未进入路由逻辑，见 `docs/ticket-router-failure-analysis.md:5-18,22-34`。

8 个 OpenClaw/DSH v1 工单和库存 episode 被保留在 `research/protocol_v1/results/`，不并入 v2 主矩阵；修订后 OpenClaw/DSH 的八个对应条件在共同 v2 消息下重跑，见 `docs/protocol-revision.md:18-28`。v2 case 明确接口在第三轮给出，实际消息见 `tasks/cases/ticket_router/case.json:8,11` 与 `tasks/cases/stock_report/case.json:8,11`；诊断归档与两项方法原型由汇总器单列并检验为 10 项，见 `scripts/summarize_study.py:120-128`。因此这次修订说明的是公开任务和验收器字段约定的对齐，不是 StateForge 对模型错误的修复。

## 离线检查与成果发布顺序

仓库当前定义 9 个可离线检查：`tests/test_stateforge.py` 中 8 个方法（行 9、29、39、50、66、73、84、94），以及 `tests/test_episode_artifacts.py:12` 中的单项成果发布顺序检查。此索引只定位测试定义，不据此声称本次重新运行过测试。

episode 在 turn 完成后记录 turn patch；最终关闭 gateway/native、写出 `final_workspace` 与 `final.patch`，最后才写入含 `status=completed` 的 manifest，见 `src/stateforge/episode.py:70-79,82-95`。离线发布检查在拦截 `completed` manifest 写入时，先断言 `final.patch` 已包含最终文件，再核对最终 manifest，见 `tests/test_episode_artifacts.py:43-61`。这使 `completed` 成为 final artifacts 已就绪的发布信号。
