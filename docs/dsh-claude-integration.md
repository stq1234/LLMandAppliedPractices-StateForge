# DSH 与 Claude Code 工程接入

本文记录当前 StateForge 原生 harness 的实际接入方式。统一入口在 `src/stateforge/episode.py`、`native.py`、`gateway.py` 与 `prompt.py`；本机/容器修改本文件时只做源码核对，不据此启动 CLI 或模型请求。

## 当前运行链路

`episode.run_episode()` 要求在 Docker 内运行，默认工作区为 `/workspace`、结果目录为 `/results`。它为每个 episode 生成一个 session UUID，启动只监听 `127.0.0.1` 的 Python gateway，再逐个用户 turn 调用 `Gateway.begin_turn()` 和 `NativeHarness.run(text, turn)`。每个 turn 启动一次对应的官方 CLI 子进程；session、agent loop、原生工具定义/执行与 compaction 均留给该 harness。

Gateway 绑定动态 loopback 端口，只接收 Chat Completions 与 Anthropic Messages 两种请求路径。客户端的 provider base URL 是 `http://127.0.0.1:<port>`；Chat Completions provider 在 URL 后带 `/v1`，Anthropic provider 使用裸 host。Gateway 把模型字段设为 `deepseek-v4.1-flash`，接收 native request 的副本；treatment 的一轮 tracker 状态只在本轮首个含 tools 的主请求上更新一次，随后临时插入该副本。Anthropic 路径在当前 user message 前置 text block；Chat Completions 路径在当前 user message 前插入 state user message。它不写回 native transcript，不拆分 tool call 与 tool result；原生 compaction 后找不到原始 user 文本时，`prompt.py` 选择安全的 user 消息边界回退。control 的 `method=native` 不调用 tracker、不注入状态。

这些名字相近的接口要分开理解：StateForge Python API gateway 只转发模型请求；OpenClaw 的 `tools.exec.host="gateway"` 指 OpenClaw 在本地 harness 容器中执行命令，见 `pi-openclaw-integration.md`。

`episode.py` 的输出根默认为 `/results`，可按容器挂载配置替换。主要记录为：

- `events.jsonl`：gateway 侧的用户 turn、tracker/recap 请求与状态更新、native/sent request、模型响应及错误。它记录请求正文和工具事件，不记录 HTTP header；写入时会对记录中的上游 key 字符串做脱敏。日志仍含 prompt、状态和工具结果，应按实验数据保护。
- `turnNN-native.jsonl`、`turnNN-stderr.log`、`turnNN-command.json`：各原生 CLI 的 stdout、stderr 与 argv/cwd。
- `native_state/`：episode 结束时从本地 `HOME` 复制的 DSH/Claude/Pi/OpenClaw session 与配置状态；`snapshots/`、`turnNN.patch`、`final_workspace/` 和 `final.patch` 保存工作区演进。

## 固定版本、官方包与 Docker

| Harness / runtime | 版本 |
|---|---|
| DSH | `@deepseek-ai/dsh@0.2.3-alpha.2` |
| Claude Code | `@anthropic-ai/claude-code@2.1.330`、Linux x64 native package `2.1.330` |
| Node | `24.22.3 linux-x64` |

本实验实际使用官方原生 CLI 与 session/tool loop；四个 CLI 版本均已在 Docker 中验证。安装方式以项目 `Dockerfile` 为准：从 `downloads/` 使用本地发行包安装四个 harness，Node 归档由 Python 标准库解开，npm 全局安装先用 `--ignore-scripts`。Dockerfile 随后定向运行 Claude 的 `install.cjs`、DSH 的 `ensure-spawn-helper.mjs` 和 OpenClaw 的 `postinstall-bundled-plugins.mjs`。Claude wrapper 安装脚本将预编译 Linux binary 放到 CLI 入口；DSH 脚本恢复 node-pty helper 执行权限；OpenClaw 脚本完成 bundled plugin 初始化。Pi 不需要生命周期脚本。本地检查未发现需手工构建的 Koffi addon。

已下载发行包完整性按官方 registry integrity 与 Node SHASUMS 核对；DSH 源码 tarball 可完整读取，但无独立发布 checksum，故没有声称与发布者校验和比对。撤回的 Claude Code 2.1.88 包与泄漏 source map 未使用。具体归档信息保存在 `downloads/`、`vendor/`；正式运行依赖以 Dockerfile 为准。

## DSH headless

`NativeHarness.configure_dsh()` 在 `$HOME/dsh/profiles/headless/cordis.patch.yml` 写入 provider 和默认模型配置；若容器未设置 HOME，adapter 使用 `/tmp/agent-home/dsh`。以下为相同 Cordis overlay 的可读写法：

```yaml
- id: agent-default-model
  config:
    provider: stateforge
    model: deepseek-v4.1-flash

- id: llm-pi-ai
  config:
    providers:
      stateforge:
        api: anthropic-messages
        baseURL: http://127.0.0.1:<gateway-port>
        apiKeyEnv: GATEWAY_API_KEY
        models:
          - id: deepseek-v4.1-flash
            contextWindow: 1000000
            maxTokens: 384000
```

`baseURL` 不附加 `/v1`；headless provider 会形成 Anthropic Messages 路径，gateway 映射到 `/v1/messages`。DSH CLI 没有通用 `--model` 参数，模型由 `agent-default-model` 选择。`NativeHarness` 设置 `DSH_HOME`、`GATEWAY_API_KEY=stateforge-local`、`DSH_PERMISSION_MODE=danger-full-access`，实际命令为：

```sh
dsh --profile headless --json \
  --permission-mode danger-full-access --approval-policy never -
```

任务文本经 stdin 发送。首轮从 `--json` NDJSON 输出的 `session` 事件提取 session ID；后续 turn 用 `--session-id <id>` 续接，不创建新会话。headless profile 的原生持久化、session query 和 compaction 继续生效。`danger-full-access` 是已配置的 DSH permission preset；容器提供隔离边界，命令不挂人工审批。

`turnNN-native.jsonl` 保存原生 stdout 事件，其中的 session/tool_call/tool_result/text/final 是进程输出视图，不等同于持久 transcript。原生 session 文件在 `$HOME/dsh/sessions`，随 `native_state/` 保存；默认存储可压缩为 zstd。DSH 内部扩展如 `session-log-deepseek` 面向它自己的 DeepSeek adapter；当前 custom provider 是 `llm-pi-ai`，不能据此推断日志上传给 DeepSeek。

## Claude Code CLI

`NativeHarness` 使用以下本地 gateway 与模型环境；`ANTHROPIC_BASE_URL` 是裸 host，不附 `/v1`：

```sh
ANTHROPIC_BASE_URL=http://127.0.0.1:<gateway-port>
ANTHROPIC_AUTH_TOKEN=stateforge-local
ANTHROPIC_MODEL=deepseek-v4.1-flash
ANTHROPIC_DEFAULT_OPUS_MODEL=deepseek-v4.1-flash
ANTHROPIC_DEFAULT_SONNET_MODEL=deepseek-v4.1-flash
ANTHROPIC_DEFAULT_HAIKU_MODEL=deepseek-v4.1-flash
CLAUDE_CODE_SUBAGENT_MODEL=deepseek-v4.1-flash
DISABLE_AUTOUPDATER=1
CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
```

`ANTHROPIC_AUTH_TOKEN` 是 CLI 发给 loopback gateway 的本地占位值，**gateway 不校验该入站 token**；gateway 只绑定 loopback，并用 episode 启动时提供的上游 credential 添加真实 provider 认证。Claude CLI 不接触该真实 key，`events.jsonl` 不记录请求 header。

实际 CLI argv 为 `claude --print --verbose --output-format stream-json --model deepseek-v4.1-flash --dangerously-skip-permissions`。首轮追加 `--session-id <episode-uuid>`，后续轮追加 `--resume <episode-uuid>`，prompt 由 stdin 传入。每个 user turn 启动新 CLI 进程但续接同一 Claude session；`--resume` 与 `--session-id` 不会在一次调用中同时传递。stdout 原样保存至 `turnNN-native.jsonl`，Claude 自己管理 transcript 和 compaction，tracker state 仅存在于 gateway 当前转发请求的副本中。

## 源码扩展点与测试定位

Pi 的 `context` / `context_with_system` 和 OpenClaw plugin 的 `before_prompt_build` 是 harness 自带的可选请求上下文扩展点，源码位置与接入边界见 `pi-openclaw-integration.md`。它们不是当前实验的 tracker 接入实现；当前实现统一用 Python 请求 gateway。`before_agent_start` 返回的持久 message 会进入会话，不能当作 request-local 注入。

DSH headless 入口与 provider 路由可从以下源码阅读：`vendor/dsh/source/deepseek-harness-dsh-v0.2.3-alpha.2/packages/bundle/headless/src/index.ts`、`packages/bundle/headless/src/startup.ts`、`packages/llm/llm-pi-ai/`、`packages/core/agent-default-model/`。发布 npm package 不应假设仓库开发依赖 `dsh-hooks-claude-code` 会随全局安装提供。

DSH 可定向检查的原生测试源码路径为 `packages/bundle/headless/tests/headless.spec.ts`、`packages/bundle/headless/tests/json-stream.spec.ts`、`apps/cli/tests/profiles/headless/tests/resume.e2e.ts`、`compaction.e2e.ts` 与 `full-loop.e2e.ts`。它们是源码定位，不是本次文档编辑中运行的测试。Claude Code CLI 参数依据官方 2.1.330 Linux x64 包的静态 inspection；未读取 2.1.88 source map。