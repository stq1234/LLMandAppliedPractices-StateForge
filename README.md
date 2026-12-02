# StateForge

StateForge 为原生 coding agent 维护带实体、槽位、版本和依赖关系的当前需求状态。仓库包含四套实际 harness 的模型请求适配、六个多模块编程任务、冻结的对照矩阵、独立验收器，以及实验轨迹和论文报告。

研究使用 Pi coding agent、OpenClaw、DeepSeek Harness 和 Claude Code 的原生会话与工具循环。StateForge 接入模型请求构造边界；Agent 和 tracker 均使用 `deepseek-v4.1-flash`。模型权重不训练，隐藏验收不反馈给 Agent。

## 报告与关键结果

- 最终报告：[Word 文档](manuscript/StateForge_report.docx) 与 [Markdown 版本](manuscript/StateForge_report.md)（Word版73页）；逐项证据入口见[实验结论证据索引](docs/evidence-index.md)，机器可读汇总见 [`analysis/study_summary.json`](analysis/study_summary.json)。报告页数与文件哈希记录在 [`metadata/report-layout.json`](metadata/report-layout.json)。
- 主矩阵包含60个episode，420/420项业务检查通过。独立验证集中，native与StateForge各完成16个episode，双方均为108/108项检查通过，完成率没有提升。
- 在独立验证集中，StateForge总模型输出用量为native的2.487倍，平均episode时长为1.912倍。整个主矩阵的96次状态事务中94次被接受。
- 主结果之外的8个v1接口诊断和2个方法原型另行归档，未纳入主矩阵效果估计。

## 实验入口

- `experiments/discovery-native.json`：16 个开发集原生和交互控制条件。
- `experiments/development-methods.json`：8 个 StateForge 开发条件及4个普通摘要对照。
- `experiments/validation.json`：4 个独立任务、4 个 harness、2 种方法，共32个条件。
- 三份主队列合计60个 episode；其他子队列用于分批调度，是主队列的子集，不能再重复相加运行。
- `experiments/method-freeze.json` 保存验证开始时冻结的方法文件标识。两次方法开发原型和八次任务接口诊断另归档在 `research/`，不混入主矩阵。

每个条件只运行一次。Drift、无变更和摘要条件为4个用户轮次，clean为1轮。第三轮后的工作区与第四轮最终工作区使用同一最终业务验收标准离线评价。完整任务完成与逐项检查通过比例分别统计；验证集16个配对是主要评价单元。

工单路由和库存报告使用接口说明补全后的任务v2。原有八次OpenClaw/DSH运行因公开消息没有完整声明验收器所用的JSON结构或CLI参数，保留为构造诊断，随后在统一v2消息下重新运行所有相应条件。当前三份主队列和任务文件直接复现最终60组；研究过程中总计70个付费episode，另有一次微小的连通性请求。具体边界与版本记录见 `docs/protocol-revision.md`，原诊断分数不进入方法效果统计。

## 环境与发行版

执行平台为 Linux x86_64、Docker、Node.js 24.22.3、Python 3.11。四套发行版固定为 Pi 1.6.0、OpenClaw 2026.11.7、DSH 0.2.3-alpha.2、Claude Code 2.1.330。`metadata/runtime.json` 记录源码提交与实际模型标识，`dependencies.lock.json` 记录发行包下载地址和 SHA-256。

课件中的 Claude Code 2.1.88 历史材料与本次实际执行的2.1.330发行版分开标识。Claude Code 使用官方发行包，不在本仓库重新分发其二进制或历史泄露源码。其他上游源码及大型发行包也通过固定来源获取，避免复制整套第三方项目。

Agent 容器使用2个CPU、4 GB内存，不使用GPU，不挂载Docker socket。工作区、只读运行时代码及结果目录是实验容器的挂载范围。每个队列依次执行；本次最多两个Agent episode容器并行。CPU和内存配置用于隔离宿主资源，不构成API计费或生成步数限制。

## 准备发行包与镜像

在可联网的本地电脑下载并核对发行包；此步骤只处理归档，不执行 harness：

```text
python scripts/fetch_dependencies.py --include-source
python scripts/pack_runtime.py
python scripts/pack_tasks.py
```

将 `Dockerfile`、`.dockerignore`、所需 `downloads/` 文件、运行时归档及任务归档传到远程独立目录。Windows 工作环境采用项目规范指定的 `remote_upload.py` 逐文件上传并验证SHA-256；有其他传输工具的复现环境可以使用等价的字节完整传输。目标目录示例为 `~/LLM/stateforge`。

在远程项目根目录构建镜像：

```sh
mkdir -p runtime results workspaces analysis
docker build -t stateforge-lab:20261202 .
tar -xzf runtime.tar.gz -C runtime
tar -xzf tasks.tar.gz
```

完整任务归档保留在实验控制侧，Agent只得到当前case的`initial`工作区；不要将`tasks/private`挂载到Agent容器。运行时归档默认不包含测试文件。

默认Dockerfile以固定Node发行镜像构建。原实验使用服务器已有的 `dsh-eval:current` 作为基础镜像，再安装同一组固定Node和harness发行包；对应镜像标识保存在 `metadata/docker-image.json`。可通过 `--build-arg BASE_IMAGE=<已有兼容镜像>` 指定基础镜像。npm依赖安装在镜像内进行，依赖注册表需要在构建时可达；GitHub源码归档已在本地下载，不要求服务器访问GitHub。

## 运行与凭据

在本地配置指向实验服务器的SSH别名。启动器会查询远程用户的home、UID和GID，并把工作目录约束在该用户的`LLM`子目录内。示例中的别名应替换为本机配置的别名：

```text
python scripts/run_remote.py --host research-server --remote-root ~/LLM/stateforge --queue experiments/discovery-native.json
python scripts/run_remote.py --host research-server --remote-root ~/LLM/stateforge --queue experiments/development-methods.json
python scripts/run_remote.py --host research-server --remote-root ~/LLM/stateforge --queue experiments/validation.json
```

API key由启动器在终端隐藏输入，只通过标准输入进入容器内进程内存。不要将key写进脚本、命令行参数、配置文件或镜像。Native CLI使用容器内网关的占位token；上游认证由网关添加，请求日志不记录认证头。

当前上游服务根地址为 `https://maasapi.casdao.com`，Agent适配分别使用 `/v1/chat/completions` 和 `/v1/messages`，tracker使用前者。可接收的模型名、工具协议及响应格式需要与该服务兼容。不同服务的模型别名和API行为应在独立实验中重新核对。

单独重放一个条件时指定新run ID：

```text
python scripts/run_remote.py --host research-server --harness pi --case orders_export --condition drift --method stateforge --run-id replay-orders-pi-stateforge
```

启动器遇到已存在的结果或工作区会拒绝覆盖。检查已有manifest后再决定重跑；原始运行保留在原目录。队列只列出设计中的任务，不安装API费用监控或token硬截止机制。

## 离线验收、分析与报告重建

所有业务代码执行、测试和验收均在Docker内进行。`tasks/validate_fixtures.py` 检查参考实现及有针对性的旧行为mutant；`tasks/evaluate.py` 对指定工作区运行私有业务检查；`scripts/grade_results.py` 为已完成episode生成最终与第三轮检查点成绩，并复用已有grade。以下统计、绘图和报告命令只读取已保存的结果与章节文件，不启动模型或harness。

### 离线检查与统计

将源码挂载到 `/src`、`tests/` 挂载到 `/checks`，在无网络容器中运行九项单元检查（`test_stateforge.py` 八项、`test_episode_artifacts.py` 一项）：

```sh
PYTHONPATH=/src python3 -m unittest discover -s /checks -p 'test_stateforge.py'
PYTHONPATH=/src python3 -m unittest discover -s /checks -p 'test_episode_artifacts.py'
```

评价与分析容器分别挂载脚本、完整任务和结果后，可在容器内运行：

```sh
python3 /grade_results.py --results /results --tasks /tasks
python3 /analyze_results.py --results /results --output /analysis
python3 /analyze_states.py --results /results --output /analysis
```

以上命令表示容器内入口。评价容器需要读写结果以保存grade；分析容器只读原始结果并写入独立analysis目录。它们可以使用 `--network=none`，不会发出模型请求。`analyze_results.py` 统计Agent、tracker和recap的实际响应usage；`analyze_states.py` 统计事务接受、依赖失效和辅助注释拒绝，后者不等同于语义正确率。

### 本地分析与图表重建

Python 3.11 环境中的汇总脚本只使用标准库。分析图表需要安装 `analysis` 可选依赖组中的 Matplotlib 与 NumPy：

```sh
python -m pip install -e ".[analysis]"
python scripts/analyze_results.py --results results --output analysis
python scripts/analyze_states.py --results results --output analysis
python scripts/analyze_turns.py --results results --output-dir analysis
python scripts/summarize_study.py --root .
python scripts/plot_results.py
python scripts/plot_turns.py
```

两项绘图脚本从仓库内的 `analysis/` 读取汇总文件，并将正式图表写入 `figures/results/`。重建方法图还需可执行的 Node.js 与可由 Node 加载的 `sharp` 模块；脚本通过参数接收二者位置：

```sh
python scripts/draw_method_figures.py --output-dir ccfa-workfiles/report-build/rebuilt-method-figures --node node --node-modules path/to/node_modules
```

### 报告重建

Word 构建器需要 `report` 可选依赖组中的 `python-docx` 和 `lxml`。以下命令将文档写入已有的临时构建目录，不覆盖已归档报告：

```sh
python -m pip install -e ".[report]"
python scripts/assemble_manuscript.py --output ccfa-workfiles/report-build/rebuilt-StateForge_report.md
python scripts/build_report.py --sections manuscript/sections --output ccfa-workfiles/report-build/rebuilt-StateForge_report.docx --references references/literature.json
```

如需刷新目录并导出PDF，另需 Windows、Microsoft Word 和 `pywin32`；脚本通过独立且不可见的 Word COM 实例处理文档，不操作用户已打开的窗口：

```powershell
python -m pip install -e ".[word-render]"
python scripts/render_report_word.py ccfa-workfiles/report-build/rebuilt-StateForge_report.docx --pdf ccfa-workfiles/report-build/rebuilt-StateForge_report.pdf --update-fields
```

## 证据组织

每个结果目录保存manifest、逐轮原生输出、转发事件、代码差异、每轮快照、最终工作区、原生会话状态与离线grade。事件行号可将报告中的机制观察定位到需求变更、tracker更新或工具返回。`analysis/` 保存可重建的表格；`docs/` 保存任务设计、源码调用路径和案例分析依据。

累积输入token是多次请求usage的和，不是单次上下文窗口大小；缓存命中输入单列。状态更新成功表示结构与来源约束通过，不表示状态语义已经独立判真。所有质量结论以实际验收和对应公开轨迹共同解释。

方法原型和正式矩阵使用独立目录，避免将开发重试作为新的独立样本。任务完成率的分母为episode或明确的任务–harness配对，不能将内部检查项、工具调用或用户轮次当作重复样本。

## 清理

episode容器通过 `--rm` 自动删除。结果确认保存后，仅删除本实验命名的残留容器及本实验构建的镜像；不要使用全局 `docker system prune`，也不要删除共享基础镜像。`downloads/`、`vendor/` 和临时构建目录由 `.gitignore` 排除，可通过固定清单重新取得；论文、分析代码和最终结果属于归档内容。
