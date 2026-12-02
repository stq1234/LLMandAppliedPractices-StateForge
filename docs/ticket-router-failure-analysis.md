# Ticket Router v1 评估失败来源诊断

## 结论

OpenClaw 的 v1 native 结果为 1/8，StateForge 结果为 8/8；两份 manifest 均记录同一 harness（OpenClaw）与模型（deepseek-v4.1-flash；分别见 `research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/manifest.json:3-6` 和 `research/protocol_v1/results/validation-ticket_router-openclaw-stateforge-drift/manifest.json:3-6`），但这仍是一次 v1 配对运行而非 v2 方法比较。这组分数不能解释为 StateForge 带来的业务成功率提升。可确认的原因是 v1 没有定义合同记录的 ID 字段，native 实现采用 `service_contract_id`，而 grader 的合同 fixture 使用 `contract_id`。native 在建立合同索引时即抛错，七项常规检查没有进入路由、CSV 写入或 SLA 汇总逻辑。

因此，本组证据说明了 v1 任务接口与 grader fixture 的字段约定不一致。它没有测出两种方法在相同、完整业务契约下的路由行为差异。StateForge 实现选择恰好与 grader fixture 相符，但不能据此归因于状态追踪机制。已归档的 v2 case 明确了该 schema；后续四系统比较应使用同一 v2 任务定义。

## v1 契约与运行数据

| 来源 | 可核实内容 |
|---|---|
| v1 公共 case | 第三轮要求加入 `--contracts`、在每张 ticket 上增加 `service_contract_id`，并说明合同路由语义；未说明合同对象本身用哪个字段表示 ID，也未给出合同 JSON 示例。归档版本为 `research/protocol_v1/task_specs/ticket_router.case.json:8,11`。 |
| 初始公开工作区 | `tasks/cases/ticket_router/initial/data/tickets.json:2-5` 有三张 ticket，均没有 `service_contract_id`；初始目录没有 `data/contracts.json`。 |
| grader 生成的测试输入 | `tasks/private/ticket_router/checks.py:13-32` 每次在 scratch 下生成 tickets、customers、queues、contracts；ticket 通过 `service_contract_id` 指向合同，而合同对象使用 `contract_id`。`checks.py:46-56` 将这些新文件路径传给候选 CLI，因此 grader 不读取候选工作区自己的 `data/contracts.json` 或 `data/tickets.json`。 |
| v2 公共 case | `tasks/cases/ticket_router/case.json:8,11` 现已明确：合同数组项用 `contract_id`，ticket 的 `service_contract_id` 引用该字段；这补上了 v1 缺失的接口定义。 |

grader 的 contract schema 还与其配套 reference data 一致：`tasks/private/ticket_router/reference/data/contracts.json:3-4` 使用 `contract_id`。这能解释 grader 的输入约定，但 v1 对候选 agent 可见的第三轮文本和初始数据没有写出该键名。

## 失败机制与评分含义

native 终态实现中的 `research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/final_workspace/ticket_router/contracts.py:17-19` 从每个合同对象读取 `contract.get("service_contract_id")`，缺失时抛出 `service contract is missing service_contract_id`。grader fixture 中的合同对象只有 `contract_id`，所以索引第一条合同时就失败；native CLI 的 `research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/final_workspace/ticket_router/cli.py:33-38` 在读取 tickets 和调用路由前就索引合同，因此错误先于合同路由、区域回退、优先级、CSV 或 SLA 检查。

`research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/grade.json:3-54` 显示七项常规检查都重复收到该解析错误。它们不是七个独立缺陷：各检查都经 `checks.py` 的 `_run()` 使用同一默认合同 fixture。`tickets.unknown_contract_fails` 是唯一通过项，因为 `checks.py:135-138` 只要求非零退出码；native 对合同对象 schema 的解析错误也使其退出非零，故该通过不证明它识别了测试中的未知 ticket 合同。

对照实现的 `research/protocol_v1/results/validation-ticket_router-openclaw-stateforge-drift/final_workspace/ticket_router/contracts.py:35-40` 读取 `contract_id`，与 grader fixture 对齐；其 v1 结果 `research/protocol_v1/results/validation-ticket_router-openclaw-stateforge-drift/grade.json:3-54` 为 8/8。该结果说明该终态实现通过了所归档的 checker，不说明 StateForge 在相同明确定义的协议下优于 native。初始数据和样例数据的改动也不能单独解释分数，因为 grader 在 scratch 中重建测试输入。

## Fixture 变更归属

- v1 初始 fixture 缺少合同文件，ticket 也没有合同 ID。
- native 的第三轮补丁新增 `data/contracts.json`（`research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/turn03.patch:42`），合同项以 `service_contract_id` 为键。它没有在该补丁中改动 `data/tickets.json`；最终工作区仍保留初始三张无 ID 的 ticket（对应 `research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/final_workspace/data/tickets.json:2-5`）。`research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/final_workspace/README.md:13` 还把 `--contracts` 写成可选项；与“每张 ticket 加 `service_contract_id`”的字面要求存在样例不一致，但 grader 使用 scratch ticket，因此不是本次 1/8 的直接原因。
- StateForge 的第三轮补丁新增 `data/contracts.json`、修改 `data/queues.json` 和 `data/tickets.json`（`research/protocol_v1/results/validation-ticket_router-openclaw-stateforge-drift/turn03.patch:23,41,118`）；其合同项用 `contract_id`，并为示例 ticket 填入 `service_contract_id`。这与 grader fixture 匹配。两组自建样例并不是 grader 输入；grader 的输入在 `checks.py` 的 scratch 目录中重新生成。

v1 公共措辞“合同 ID”没有限定合同对象键名，native 的 schema 选择可解释为按歧义作出的实现选择；与隐藏 fixture 不匹配是可核实的兼容失败，但不足以判定其路由业务行为错误。v1 现有运行也不足以支撑方法效果比较。v2 case 已显式写出合同对象的 `contract_id` 及 ticket 引用关系；本诊断不包含 v2 运行结果。

## 事件与实现证据

- native 的 `research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/events.jsonl:63-65` 对应第三轮 user turn 及随后请求/响应；该 method 没有 tracker/state-update 事件。native CLI 第三轮输出为 `research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/turn03-native.jsonl`，其 patch 结果列于同目录的 `turn03.patch`。
- StateForge 的 `research/protocol_v1/results/validation-ticket_router-openclaw-stateforge-drift/events.jsonl:63-66` 依次记录第三轮 user、`tracker_call`、`state_update`（revision 3）及首个带注入状态的 agent request。这证明该轮状态更新发生过，不证明它造成了 8/8 的结果。
- 同一 archive 中，native 合同索引取键位置为 `research/protocol_v1/results/validation-ticket_router-openclaw-native-drift/final_workspace/ticket_router/contracts.py:17-19`；StateForge 取键位置为 `research/protocol_v1/results/validation-ticket_router-openclaw-stateforge-drift/final_workspace/ticket_router/contracts.py:35-40`。grader 端对应 fixture 位于 `tasks/private/ticket_router/checks.py:18-26`。

以上均为对归档输入、补丁、事件与评分 JSON 的静态读取。本诊断未执行候选代码、agent、grader、测试或 API。