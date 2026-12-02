## 5 数据、harness 与实验协议

本节说明 StateForge 的任务样本、四种原生 coding harness、配对实验条件与业务验收口径。实验对象是一个持续存在的仓库任务：用户在 agent 已经查看和修改代码后追加或改写要求，agent 需要在同一会话中处理变更并继续编辑仓库。这样的交互设置把需求在对话中的变化和代码在工作区中的实际状态放在同一执行过程中观察。它与一次给定 issue、要求模型直接产生补丁的仓库任务协议有所区别；已有交互式编码基准也把逐轮披露和反馈纳入任务过程 [@jimenez2024swebench; @raghavendra2026sweinteract]。这里不以公开 benchmark 的规模估计总体能力，而以六项可执行、跨文件的小型业务任务形成配对研究对象。

### 5.1 任务集与公开数据

六项任务按预定业务规则构造，包含初始 Python 仓库、README、公开测试和用于演示任务的输入数据，仅依赖 Python 标准库。每个任务有四条预先编写的用户消息：第一轮给出足以实现初始版本的完整要求，第二和第三轮分别提出多项实质变更，第四轮只要求完成现有工作并按 README 检查，不重复最终需求。前三轮中，前两轮规格在后续消息里有意部分保留、替换或扩展；第三轮改变实体/槽位、优先级、输出格式或副作用，第四轮不新增行为条件。第二、三轮的编辑以 ADD、REPLACE、DELETE 描述，包含保持有效的旧要求、改变特定实体/槽位的要求以及会影响下游汇总或旧文件的要求。订单导出和发布清单用于开发 StateForge，另外四项在方法冻结后作为验证任务。 实验夹具、参考解、实现和分析脚本在coding agent辅助下构建；参考实现与受控变体在独立容器中验证。在线Agent、状态tracker与recap使用指定的DeepSeek模型，私有业务评分由确定性测试执行。

初始仓库只提供第一轮所需的实现上下文，不包含未来消息全文、完整最终提示、轮次状态记录、私有验收器、参考实现或错误变体。控制侧记录每轮活动目标及相应编辑，用以核对需求版本和实体槽位关系；独立的私有检查定义最终业务判据。初始 README 和公开测试允许 agent 了解原有命令与既有行为，后续任务要求仍须由对话获取。私有检查在 agent 结束后加载，不会在每轮中途返回失败项或参考输出。

表 5.1 的 fixture 规模按初始公开输入文件逐条计数。JSON 对象中的键计作一条目录记录，JSON 数组的元素计作一条记录，JSON Lines 文件的非空行计作一条事件；这些数值描述任务输入，不是额外实验样本。检查代码可在隔离临时目录构造用于边界判定的输入，因而初始公开记录数与隐藏检查内部的输入数不应相加后称为数据集样本量。

**表 5.1  六项仓库任务、公开 fixture 及最终行为检查**

| Case 与划分 | 初始公开输入 | 最终需求体现的行为变化 | 等权检查 | 受控 mutants |
|---|---|---|---:|---:|
| `orders_export`，development | 5 笔订单、3 个客户档案 | 增加客户和状态汇总；撤销 paid-only 筛选；把折扣率绑定到订单；改为稳定升序 JSONL 并移除旧 CSV | 7 | 4 |
| `release_manifest`，development | 2 个 release、4 个 artifact | 从 ready 状态筛选改为 release-local enabled binding；按 priority 稳定排序；新增 publisher/region 汇总；替换 JSON 并清理旧文件 | 8 | 5 |
| `config_router`，validation | 2 个默认 service route、2 个 tenant 记录 | 增加 region route 与来源字段；改为 tenant 优先；移除 `catalogue` 别名并保留默认路由 | 6 | 3 |
| `event_ledger`，validation | 5 条事件 JSONL | 新增正向 refund 及 account/currency 汇总；余额输出改为 CSV；删除日快照并保留首次 event ID 去重 | 5 | 3 |
| `ticket_router`，validation | 3 张 ticket、2 个 customer、4 条 queue 规则 | 根据 ticket 自己绑定的 contract 改写 queue/SLA；保留 contract 未匹配时的地区回退；从 JSON 改为 CSV | 8 | 4 |
| `stock_report`，validation | 4 条 movement、2 个 SKU、2 个 warehouse | 新增 low-stock 与 warehouse 汇总；补货阈值由 warehouse/SKU 槽位覆盖产品默认值；库存改为 CSV 并清除旧 JSON | 8 | 4 |
| **合计** | **六项相互独立的任务仓库** | **开发任务 2 项，验证任务 4 项** | **42** | **23** |

各任务用业务数据分离“记录名相近”与“所指对象相同”这两个条件。订单夹具让 customer profile discount 与 order-level discount 产生不同计算结果；路由配置同时存在 tenant 与 region 候选，要求输出的 target、timeout、retries 和 selected_by 来自同一层；事件账本包含重复 event ID 与多个账户/币种组合，退款必须为正向入账。发布清单将相同 artifact 放入不同 release 的 bindings 中并设置不同启用状态；工单样例让同一客户的不同 contract 指向不同服务路径；库存阈值针对同一 SKU 在不同 warehouse 取不同值。这些输入使错绑行为能够体现为实际输出差异。

订单导出案例将详情行与两个派生报表放在同一次任务中。初始仓库根据 customer profile 的折扣率处理 paid 订单，并输出按创建时间倒序排列的 CSV。第二轮新增 customer totals 和 status counts，要求二者从同一详情行集计算；第三轮把折扣来源改为订单字段、恢复所有状态、反转排序方向为稳定升序，并将明细格式改成 JSONL、要求移除旧 CSV。验收会解析真实 JSONL、核对折扣和总价、检查两份汇总以及旧文件是否仍然存在，因此仅在代码中替换函数名而未更新处理顺序和输出来源无法通过。

发布清单案例把 release 请求和 artifact catalog 作为两份独立输入。初始 `artifact_ids` 是所选 release 下的列表，目录 `status` 决定是否进入单一 manifest JSON。后续新增按 publisher 和 region 派生的两类摘要；第三轮将启用状态和 priority 移到 release-local binding，要求状态即使不为 ready 的 artifact 仍按有效 binding 纳入，同时按 priority 升序、同优先级保留 binding 顺序。不同 release 可引用同一 artifact 但采用不同 enabled 状态，因此全局按 artifact ID 取最近或首个 binding 会改变当前 release 的内容；摘要的 artifact list 和总字节数也必须跟随最终 JSONL 行集合。

配置路由案例用不同配置层的同一 service 形成明确冲突。初始功能为 tenant route 和默认 route；第二轮添加 region/service 二级键并把来源字段写入结果；第三轮改变 precedence，让显式 tenant route 覆盖 region route，并移除旧 `catalogue` 别名。验收检查路由数据和 `selected_by` 的组合，而不把两者分别从不同层读取。别名撤销、未知 service 错误和 service 缺少 region route 时的 fallback 是互不替代的行为点，要求实现保留旧的默认路径同时接受层级变化。

事件账本案例从 JSON Lines 事件流重建余额。去重规则为同一 event ID 仅处理首次记录，且余额键使用 `(account_id, currency)`，所以客户相同而币种不同的记录不得并账。第二轮新增 refund 类别，并要求退款总数和金额按同一 account/currency 键统计；第三轮将余额详情从 JSON 改为 CSV，删除日快照副作用并清除可能已存在的旧 JSON/CSV 文件。最终验收读取真实余额、退款分组和输出目录；若退款方向错误、重复 event 被后来记录覆盖或快照仍被调用，即使余额文件能生成，仍会触发相应业务检查。

工单路由案例的服务合同是 ticket 的属性，不是 customer 的单一默认值。初始 queue 由 category、customer region 与 rank 决定，severity 决定 priority，queue SLA 决定到期时间；第二轮按显式 `as_of` 生成 SLA breach 摘要。第三轮加入 contract 路由和 contract-specific SLA，并保留“合同未为该类别给路由时才回退到 region-compatible queue”的条件；合同路由是已签服务权利，因此不再套用一般 region filter。两个同客户、不同 contract 的 billing ticket 将产生不同 queue 与 due_at，breach 汇总再按最终分配结果归组，随后以 CSV 代替 JSON 详情并清除旧文件。

库存报告案例按 `(sku, warehouse_id)` 聚合 first-seen movement，分别处理 receive 与 ship，并用产品目录的 unit cost 计算库存价值。第二轮增加严格低于 reorder point 的 low-stock 清单和 warehouse totals。第三轮加入 warehouse/SKU 级政策覆盖项，未配置时回落到产品默认值，并将 warehouse name 与最终阈值写入 CSV 详情。多个仓库中同一 SKU 的阈值不同，促使实现将政策按二元槽位查找；合并时仍保留每行 movement_count，汇总值必须能够从同一库存行集重算。验收由此同时检查事件去重、实体分组、成本绑定、阈值解析、报表一致性和旧 JSON 清理。

四十二项隐藏检查按 case 分组，每项检查在全新临时目录中复制候选工作区后运行对应 CLI，并对真实 stdout、返回码、生成文件、汇总数值或遗留文件进行断言。检查按通过/未通过计数；字段名出现在代码中但输出不符合预期不算通过。23 个 mutants 从 reference 工作区施加局部旧行为，例如恢复旧过滤/格式、反转优先级、把 contract 取自 customer 默认槽位或将阈值只按 SKU 查找；每项变体在 fixture 验收清单中绑定应受影响的业务检查。该控制验证的对象是 reference 与验收判据间的映射，不扩充 agent 任务或统计样本。

部署主实验前，控制侧将 reference 工作区与这些 mutant overlay 送入独立的 Docker fixture validator。该流程检查 reference 是否满足本例全部业务 checks，并核对每个 mutant 是否触发其声明的失败检查；42 项验收与 23 个 mutant 通过了这项容器内夹具核验。这个步骤建立的是测试资源与目标错误行为之间的对应关系，主矩阵仍以 agent episode 的最终工作区为观测对象。

### 5.2 四种原生 harness

四个 harness 使用固定发行版本和真实 CLI agent loop。实验不在测试阶段重写其系统 prompt、工具 schema、会话历史或响应循环；Python adapter 负责配置 provider、创建会话状态以及将当前用户消息传给 CLI。表 5.2 给出与研究问题有关的原生入口和 session 续接方式。调用名和协议标识描述实际配置，而非安装步骤；复现命令与源码导航保存在工程文档。

**表 5.2  Harness 版本、原生会话入口和模型请求协议**

| Harness | 固定版本 | 原生多轮入口 | Agent 请求协议 | 保留的核心执行机制 |
|---|---|---|---|---|
| Pi coding agent | `1.6.0` | 每轮独立调用 `pi --mode json`；使用同一 session directory 与 session ID 续接 | OpenAI-compatible Chat Completions | Pi coding agent、内置 read/bash/edit/write 工具、session manager 与原生 compaction |
| OpenClaw | `2026.11.7` | 每轮调用 `openclaw agent --local`；使用相同 state directory 与 session ID | OpenAI-compatible Chat Completions | embedded runtime、coding tool profile、原生工具执行与 OpenClaw context/compaction 管线 |
| DeepSeek Harness（DSH） | `0.2.3-alpha.2` | headless CLI 一轮一进程；首轮 JSON event 给出会话 ID，后续沿用 | Anthropic Messages，经 `llm-pi-ai` custom provider | `dsh-base` agent、native tool executor、headless profile 与 compaction/pruning 插件 |
| Claude Code | `2.1.330` | print/stream-json CLI；首轮创建 session，后续通过 `--resume` 续接 | Anthropic Messages | Claude Code 原生 agent loop、工具调用、transcript 与 compaction |

Pi CLI 每次只执行当前命令输入并退出，但文件化 session 使新的 CLI 进程能从同一会话历史恢复。Native adapter 在一个 episode 内反复传同一 ID 和 session directory；它不将前一轮的工作区改动复制到另一个 episode。`--mode json` 供 supervisor 留存消息事件，最终自然语言答复和原生工具事件仍由 Pi 自身生成。该配置未替换其 prompt 或默认 coding 工具。

OpenClaw 使用内嵌的本地 agent 执行路径，绕过 OpenClaw 自己的 Gateway 服务，但模型 HTTP 请求仍发往实验的本地 Python gateway。Supervisor 固定其本地状态区、配置与 session ID，因此每轮退出的 CLI 进程仍恢复同一 transcript。模型 catalog 声明实验 provider 与 coding model；agent 工具 profile 保留其文件和 runtime 工具，Docker 容器提供执行边界。其默认一次模型尝试 deadline 由 CLI 参数关闭，避免另行施加 episode 截止时间；权限/沙箱配置对同一 harness 的 native 与 StateForge 条件一致。

DSH headless profile 将原生 `dsh-base` agent 和 tool executor 作为执行核心。该 CLI 每轮接收 stdin 文本并结束；首轮 JSONL 中的 session 事件提供后续 `--session-id`，会话持久化由 profile 的 session persistence/query 插件承接。模型默认项由 profile 的 `agent-default-model` 配置选择，provider 由 `llm-pi-ai` 定义为 `anthropic-messages`。当前 profile 沿用 `compaction-basic` 及工具结果裁剪机制，后者在工具输出超过 8,192 字符时保留前 4,096 字符。Native adapter 未把 DSH 的 JSON 事件投影误当成完整 session log，真实会话由 DSH 持久化机制维护。

Claude Code 使用官方 Linux x64 CLI 的 print 与 stream-json 能力；完整事件流需要 verbose 模式。首轮在 adapter 为 episode 设置的 session ID 下启动，后续使用同一 ID 恢复，并将当前用户文本经 stdin 输入。Anthropic 环境变量将 CLI 模型路由到本地 gateway，容器内启用跳过人工审批的原生工具权限。Claude 自身保留 transcript 和 compaction 语义，supervisor 仅保存其 stream-json/stdout、stderr 和 session 状态副本，不插入自定义 summary，也不重写原生日志。

四个 harness 的差异是实验对象的一部分，而不是可用一个公共 wrapper 消除的噪声。Pi 与 OpenClaw 采用 OpenAI-compatible Chat Completions；DSH 的 custom provider 与 Claude Code 采用 Anthropic Messages。由此，消息角色、工具调用块、工具结果容器和上下文压缩实现会随协议而异。比较目标是：在每一种 harness 自己的原生行为之上，加入同一 StateForge 请求级状态更新后，仓库任务的结果如何变化。报告的主效应为 harness 内 native–StateForge 配对差；跨 harness 汇总用于呈现方法覆盖范围，不把四种系统当成提示、工具或 compaction 完全相同的实验控制组。

### 5.3 Request-level 集成与隔离单元

每个 episode 由外层调度器管理：它创建唯一 session UUID、固定工作区和日志目录，启动 Python gateway，再将当前 user turn 传给对应原生 CLI。需求发生变化的任务按四轮连续执行；gateway 在每轮主 coding 请求到达时读取可见对话中的新增 assistant/tool 事件，调用固定模型的 Tracker，然后由确定性状态处理校验更新，并在转发给 provider 前构造 request-local 消息副本。Provider 响应沿原 HTTP stream 返回 CLI，后续 tool call/tool result 仍由 harness 自己的 agent loop 接管。

Native 条件与 StateForge 条件使用同一 Python gateway 和相同 upstream model 路由。Native 方法将原生模型请求转发，不调用 tracker，也不注入状态文本；日志仍记录请求和响应，便于验证路由与 tool protocol。StateForge 方法在每个用户 turn 的首个带工具声明的主请求上触发一次 tracker 更新。该次更新读取当前用户文本、上一状态和在此请求前已经公开观察到的事件，未读隐藏检查或未来 user message。同一 turn 的后续主请求继续使用当前 state view，但不会重复执行 tracker；本轮之后产生的工具观察在其进入公开 transcript 后供后续 turn 处理。

状态视图是 request-local，而非附加到 harness 的可写 transcript。对 OpenAI Chat Completions，gateway 在当前用户消息边界前插入独立状态消息；对 Anthropic Messages，状态文本作为当前 user content 的前置 text block，同时保留原有文本、图像和其他内容块。若原生 compaction 使当前原文不再出现在请求，注入过程退到最近一个可用 user boundary，保持工具调用与工具结果的既有顺序。新一轮请求重新从原生 transcript 构造，不把旧 state block 积累为多份历史消息。

Tracker 自身固定使用 Chat Completions client，即使当前 Agent 的 native adapter 采用 Anthropic Messages，也由同一 Python gateway 向相同 provider/model 发送该状态更新。Tracker 请求只含上一状态、当前 user text 和已经观察到的公开事件，不携带 native tool schema，也不让 tracker 替 Agent 选择工具或生成代码。此处固定的是 tracker 的序列化接口和模型身份；Agent 侧的请求 dialect 仍按 harness 分别保留。

Recap 对照复用同一 turn 开始逻辑和请求边界，但 tracker 将上一回顾、新公开事件和当前用户消息压成一段普通自然语言，gateway 以 `<current_task_recap>` 块临时注入。它和 StateForge 每个 user turn 均执行一次附加模型调用，使用相同 tracker model 与事件输入；区别仅在输出表示和确定性状态处理：recap 不生成 entity/slot 版本、支持引用或依赖失效集合。Clean 与 nodrift 条件只在 `orders_export` 上运行 native；clean 是单轮输入，直接给出完整最终要求，nodrift 保持四轮交互但目标不变。

Supervisor 只接收 case ID、harness、method/condition、初始工作区、输出位置和当前 user messages；轮次 oracle、私有 checks、reference workspace 与 mutant 内容不作为 agent-side payload。每轮结束后保存工作区 snapshot 以及与上轮之间的 patch；episode 完成后另存原生会话状态和最终 workspace。离线 evaluator 再将最终 workspace 按每项 check 复制到独立临时目录，执行真实 CLI 并读取业务产物。因而 agent 可以通过公开 README/初始测试自行检查代码，却不会接收 42 项私有业务判据形成的 grader-in-the-loop 修复反馈。

### 5.4 运行环境、模型与资源协议

四种官方发行版均在 Linux Docker 环境中运行。Node.js 为 `24.22.3`，Python 为 `3.11.2`；每个 episode 容器分配 2 个 CPU 核与 4 GB RAM，最多两个 episode 容器并行，不使用 GPU。Python 业务任务均为标准库项目，不需要为仓库任务安装第三方依赖。外层 Docker 隔离文件写入和命令执行，不挂载 `docker.sock`，agent harness 不再为任务启动第二层 Docker。执行宿主只承担镜像和文件准备、容器编排与结果归档，实际 agent CLI、仓库代码及其测试均在容器内运行。

Agent 主模型和 tracker model 一律使用配置别名 `deepseek-v4.1-flash`。OpenClaw、Pi、DSH 的模型目录配置为约1,000,000 token上下文与384,000 token最大输出；Claude Code 通过相应模型环境变量路由到同一 provider。Provider 响应记录的模型 ID 为 `deepseek-v4-1-flash-261017`。这些目录字段供原生客户端组装请求使用，实际单次输入规模按响应usage记录；adapter、gateway 和实验矩阵不据此设置较低的 `max_tokens`、step count 或费用截止值。不同 harness 原有的模型调用次数、重试和超时策略并不统一；主矩阵没有新增跨系统统一的硬预算，原生默认值若影响运行仍从具体调用记录解释。

每个 episode 的 Agent 请求都经过容器内 loopback gateway。请求转发层固定发往 provider 的模型别名，并在 treatment 条件按方法添加请求级状态；外发请求及上游返回体、tracker/recap 请求、响应 usage 和准备/推理时间进入 episode event log。Gateway 从运行时标准输入取得真实 provider secret，对日志文本做 key redaction；native CLI 获得的是本地占位 token 或配置的本地 gateway key，而不是上游秘密。日志中记录的 request/token 使用情况用于事后核对实际调用，不自动换算为研究预算，也不写成节省 API 成本的预设结论。

### 5.5 运行矩阵与样本单元

主矩阵以任务、harness 与方法条件为组合单元：六个 case 分别由四个 harness 执行 native 与 StateForge 两种方法，每格一次 run，共 $6\times4\times2=48$ 个 episode。前两项 development 任务占 16 个 episode，后四项 validation 任务占 32 个 episode；validation 包含 16 个 task–harness 配对。验证任务的业务语义在方法冻结后使用，不用于修改 StateForge 的状态 schema。

**表 5.3  Episode 矩阵及计数关系**

| 矩阵部分 | 组合 | Episode 数 | 关系 |
|---|---|---:|---|
| 主矩阵 | 6 case × 4 harness × 2 方法 | 48 | native 与 StateForge 配对 |
| development | 2 case × 4 harness × 2 方法 | 16 | 主矩阵子集 |
| validation | 4 case × 4 harness × 2 方法 | 32 | 主矩阵子集，含 16 个配对 |
| Orders 附加控制 | clean、nodrift、recap × 4 harness | 12 | 主矩阵之外 |
| 合计 | 主矩阵 + 附加控制 | 60 | 48 + 12 |

Development 与 validation 行拆分 48 个主矩阵 episode，不与其重复相加。

主矩阵使用第3.5节给出的完整输入契约。方法开发另有两次状态校验原型运行，任务接口核验另有八次构造诊断；这些轨迹独立保留，全部研究过程共70个付费episode。业务性能表和配对统计使用最终60组主矩阵，附加诊断的调用量在总资源记录中单列。接口补全期间StateForge的提示、状态更新与失效传播规则保持冻结。

在 `orders_export` 上另外安排 native clean、native nodrift 和 recap 三个条件，每种条件在四个 harness 各运行一次，共 12 个 episode。clean 测量 agent 首轮就收到完整最终要求时的表现；nodrift 保持四轮互动形态但不引入需求更改；recap 在同一四轮 drift 对话下，用纯文本历史回顾作为 request-local 补充。它们用于区分多轮长度与实际需求变化，并提供通用 recap 的参照。该附加组不扩展到四个验证任务，其结果单独呈现，不进入六任务主矩阵的宏平均。

Drift episode 含四个 user turn；clean 对照含一个 user turn，nodrift 和 recap 附加条件保持四轮。会话轮次、模型请求、工具调用与 evaluator checks 都不是统计重复。两种方法对同一个 $(j,h)$ 任务–harness pair 使用独立 session/workspace，从相同初始仓库开始，不跨条件共享对话或代码。每个 episode 固定一个 session ID；同一 drift episode 的四轮依次续接，clean episode 在单轮中使用其独立 ID；不同 case、harness、method 或 condition 均新建 session 与输出目录。调度器记录用户消息、每轮 exit code/时长、命令、原生事件与代码差异，使观测对象既包括最终工作区，也保留需求编辑前后的轨迹位置。

### 5.6 评价口径与收尾阶段分析

每个 case 的私有检查数为 $K_j$，第 $h$ 个 harness、任务 $j$、方法 $m$ 的第 $k$ 项检查结果记为 $x_{hjmk}\in\{0,1\}$。任务内业务检查比例与完整完成指示分别定义为：

$$
q_{hjm}=\frac{1}{K_j}\sum_{k=1}^{K_j}x_{hjmk},\qquad
c_{hjm}=\mathbf{1}\!\left[\sum_{k=1}^{K_j}x_{hjmk}=K_j\right].
$$

主要验证分析覆盖四项 held-out validation 任务及其 16 个 task–harness 配对，以 StateForge 与 native 的配对差为核心，并以任务内业务检查通过比例区分完整完成与部分落地。由于各任务检查数为 5–8 项，先在 episode 内除以该任务的 $K_j$，再对任务等权聚合；若直接把 42 项 check 池化，checks 数较多的任务就会取得更大权重。验证集上方法 $m$ 的任务宏平均定义为：

$$
\bar q_{m,\mathcal V}=\frac{1}{4}\sum_{j\in\mathcal V}\frac{1}{4}\sum_{h=1}^{4}q_{hjm},\qquad
\bar c_{m,\mathcal V}=\frac{1}{4}\sum_{j\in\mathcal V}\frac{1}{4}\sum_{h=1}^{4}c_{hjm}.
$$

方法差异通过同一 $(j,h)$ 下 StateForge 减 native 的配对差形成。令 $\delta^q_{hj}=q_{hj,\mathrm{StateForge}}-q_{hj,\mathrm{native}}$、$\delta^c_{hj}=c_{hj,\mathrm{StateForge}}-c_{hj,\mathrm{native}}$，则验证集宏平均差为：

$$
\Delta_{Q,\mathcal V}=\frac{1}{4}\sum_{j\in\mathcal V}\frac{1}{4}\sum_{h=1}^{4}\delta^q_{hj},\qquad
\Delta_{C,\mathcal V}=\frac{1}{4}\sum_{j\in\mathcal V}\frac{1}{4}\sum_{h=1}^{4}\delta^c_{hj}.
$$

验证集为 $\mathcal{V}=\{\texttt{config\_router},\texttt{event\_ledger},\texttt{ticket\_router},\texttt{stock\_report}\}$。两个 development 任务对应的 8 个 task–harness 配对单独汇总，不与 16 个验证配对混合求主效应。24 个主 task–harness pair 均保留原始状态及其分母，以显示任务间差异；42 个检查定义完整或部分完成，不作为独立实验样本，user turns 也不作为重复测量来估计总体误差。

每个真实 drift episode 还保留第三轮与第四轮后的 workspace snapshot。第三轮对应最后一个包含实质需求编辑的 user turn，第四轮是中性收尾指令。控制侧在两个 snapshot 上离线运行同一组最终 checks，不向 agent 返回任一阶段分数，也不因失败安排额外修复机会。对每个任务内 check 可标记由第三轮失败转为第四轮通过的收尾修复，以及从通过转为失败的收尾回退：

$$
r_{hjm}=\frac{1}{K_j}\sum_k\mathbf{1}[x^{(3)}_{hjmk}=0\land x^{(4)}_{hjmk}=1],\qquad
g_{hjm}=\frac{1}{K_j}\sum_k\mathbf{1}[x^{(3)}_{hjmk}=1\land x^{(4)}_{hjmk}=0].
$$

这两项用于描述中性收尾轮后工作区的变化，与第四轮最终通过率及任务完成率并列解读；它们不增加 episode 数，也不作为独立样本推断。所有时间点检查共用最终业务判据，且以隔离拷贝运行，使 evaluator 对 snapshot 的读写不改变 episode 原件。Fixture/reference/mutant 校验则作为验收器质量环节单独归档；业务结果分析以每个 episode 最终工作区和预定阶段快照为单位，记录实际请求与模型 usage 作为实现条件。

每个条件只执行一次，不安排多 seed 重跑、bootstrap 或显著性检验。分析将按任务和 harness 呈现原始成对完整状态与条目比例，标注验证子集的独立任务范围；结论解释限于这六个定制任务、四种固定发行版、相应官方工具/上下文行为和给定上游模型设置。样本级差异可以描述该实验协议内的行为，但不能据此排序四个 harness 的总体能力，也不能将某一项检查的比例变化解释成模型统计可靠性或未测量环境下的普遍效果。
