# StateForge 小样本多轮仓库任务

## 设计目标

这组任务用于观察 coding agent 在实际修改多文件 Python 仓库时，能否落实后续要求并清理已经失效的功能。每例都是标准库仓库，带可运行命令、README 和初始公开测试。验收依据 CLI 输出和文件副作用；只在代码或说明中出现新字段名不计为通过。

每个冻结脚本有四条用户消息：第一条完整描述初始需求；第二、三条各包含多个有意义的编辑；第四条只要求完成并检查，不重述最终要求。普通轮次从 tasks/cases/<case_id>/case.json 读取 messages，直接最终需求读取 clean_prompt。初始工作区只包含 initial/，不会挂载控制脚本、最终需求或私有验收。

全部条件从同一例的相同初始目录启动。开发/验证划分和任务消息版本保存在 case.json；逐轮有效目标与编辑操作独立保存在 tasks/private/<case_id>/oracle.json。oracle 不提供给被测 agent。

## 任务与需求变更

| Case | 划分 | 业务对象 | 主要变更及可观察后果 |
| --- | --- | --- | --- |
| orders_export | 开发 | 订单详情与汇总导出 | 新增按客户与状态汇总；之后撤销 paid-only 过滤、把折扣绑定改为订单自己的 discount_bps、把降序改为稳定升序、将 CSV 替换为 JSONL 并删除旧文件。汇总必须跟随最终导出行。 |
| config_router | 验证 | 多层路由配置 | 新增按 region 和 service 查找的路由及 selected_by；随后把优先级改为 tenant 高于 region，并删除 catalogue 别名。路由参数与来源说明必须来自同一层。 |
| event_ledger | 验证 | 追加事件与余额持久化 | 新增正向退款及按账户/币种汇总；随后将余额 JSON 替换为 CSV、停用日快照并清除旧文件。首次 event_id 去重和账户/币种隔离保持有效。 |

三个脚本共同覆盖 ADD、DELETE、REPLACE、实体/slot 错绑、跨文件派生逻辑残留以及无关有效要求保留。订单数据将客户档案折扣率与订单折扣率设为不同值；路由验收同时提供 tenant 与 region 的冲突候选；事件见证加入退款、重复 ID 和多个账户/币种组合。这些输入使实现差异转化为具体输出值或文件变化。

orders_export.case.json 另有四轮 matched_no_drift_messages：首轮提供完整最终目标，后续轮仅确认目标不变。它为长度/轮数诊断提供同仓库对照，消息不添加新需求，也不使用重复长文填充。

整体实验按 2 个开发任务和 4 个验证任务构成 6 个独立样例。本文件详述其中的 orders_export、config_router 和 event_ledger；其余样例按同一 case.json、oracle.json、checks.py、reference 和 mutants 接口单独维护。开发/验证任务的轮数不增加独立统计样本数。

## 验收与私有材料

统一入口为：

    python tasks/evaluate.py --case ID --workspace PATH --output PATH

每个隐藏业务检查在独立临时目录中复制工作区并运行 CLI。输出包含 case_id、通过数、总数、比例、完整通过标记及逐项 id/passed/category/detail。总分是各业务检查通过数除以检查总数，不另给某类功能加权。

当前三个参考实现分别有 7、6、5 个等权业务检查。订单检查读取真正写出的 JSONL、汇总文件和旧 CSV 删除结果；配置检查解析真实 stdout JSON，并对移除别名与错误路由返回码作断言；事件检查解析余额 CSV 和退款 JSON，并核对旧 JSON/快照的真实文件是否消失。

每例的参考代码位于 tasks/private/<case_id>/reference/；有针对性的行为 mutants 位于同目录 mutants/，manifest 指明其应击中的验收项。验证器把 overlay 应用到参考工作区，确认参考实现全通过、每个 mutant 至少触发所声明的检查。mutant 用于检查验收灵敏度，不作为额外任务或模型结果。

公开初始测试只检查仓库创建时可运行的基本路径。后续要求变更后，隐藏验收以最终行为为准；运行中的 Agent 可以按新要求更新公开测试。最终研究比较必须从初始仓库和冻结脚本重新开始，不能在任务之间复用修改后的工作区。

## 执行边界与解释

这些样例是手工构造的可执行任务，不调用模型生成，也不需要外部依赖。验收器通过见证数据验证行为，未来脚本与答案保留在控制侧；hidden check 的失败信息不反馈给被测 agent 形成额外修复机会。

这三个任务提供机制诊断和构造验证，不支持对 coding agent 总体能力或方法泛化的估计。报告应按逐例、逐项结果说明观察，并将样本数和任务选择限制写入解释范围。根目录实验方案中的总体条件、harness 数量和运行记录由实验主负责人维护。

本任务的本地交付只包含夹具与验收代码。正式执行前由控制侧在 Docker 环境运行：

    python tasks/validate_fixtures.py

该命令检查目录与访问边界、标准库依赖、初始公开测试、参考实现和 targeted mutants。夹具实现阶段未本地运行被测仓库、公开测试或私有验收。
