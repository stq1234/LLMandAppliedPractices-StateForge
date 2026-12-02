# Pi 与 OpenClaw 工程接入

本文对应当前 `src/stateforge/native.py`、`gateway.py` 与 `episode.py`。实验对话由 supervisor 分轮送入官方原生 CLI；agent loop、工具、session 持久化和 compaction 都由原 harness 管理。下文的 context hooks 是可选扩展点；实际 tracker 注入由 Python API gateway 在请求边界完成。

## 固定版本与运行链路

| Harness | npm 包 | Node 运行时 | 本地发行包 |
|---|---|---|---|
| Pi | `@earendil-works/pi-coding-agent@1.6.0` | `>=22.19.0` | `downloads/pi-coding-agent-1.6.0.tgz` |
| OpenClaw | `openclaw@2026.11.7` | `>=24.16.0 <25` 或 `>=26.1.0` | `downloads/openclaw-2026.11.7.tgz` |

版本源码快照：Pi `faac585884ae2c013a6b1400f3e9e77f10b34bac`，OpenClaw `e31bbf056de321127988ec5c1a36ff1b59297de0`。发行包来自 npm official registry，SHA-512 integrity 与对应版本 metadata 核对。四个官方 native CLI 均已在 Docker 中验证，Node 使用 24.22.3。项目 `Dockerfile` 使用 `downloads/` 的本地 tarball，先略过 npm scripts，再单独运行 Claude/DSH/OpenClaw 确需的安装脚本；Pi 没有安装生命周期脚本。

`episode.run_episode()` 只允许在 Docker 中运行，默认工作区 `/workspace`、结果目录 `/results`；它为 episode 生成 UUID，再逐 turn 调用 `Gateway.begin_turn()` 与 `NativeHarness.run()`。gateway 绑定 `127.0.0.1` 上的动态端口；Pi/OpenClaw 使用 OpenAI-compatible `/v1/chat/completions`。NativeHarness 为一轮启动一个 CLI 子进程并重复使用 episode UUID。tracker treatment 只在当前 user turn 的首个含 tools 请求上更新一次；本轮 state 只加入 gateway 转发的请求副本，不回写 native session。`method=native` control 不更新 tracker、不注入状态。

## Pi

当前 adapter 在 `$HOME/pi` 创建 `models.json`，并把 `PI_CODING_AGENT_DIR` 设为该目录、`PI_CODING_AGENT_SESSION_DIR` 设为 `$HOME/pi/sessions`。配置与调用参数如下，gateway port 在 episode 初始化时动态分配：

```json
{
  "providers": {
    "stateforge": {
      "baseUrl": "http://127.0.0.1:<gateway-port>/v1",
      "api": "openai-completions",
      "apiKey": "stateforge-local",
      "models": [
        {
          "id": "deepseek-v4.1-flash",
          "name": "DeepSeek V4.1 Flash",
          "contextWindow": 1000000,
          "maxTokens": 384000
        }
      ]
    }
  }
}
```

`apiKey` 仅是 Pi 要求可用模型配置的本地占位值。StateForge gateway 不验证该入站 key；它只监听 loopback，并向上游请求附加 episode 的 provider credential。模型字段仅描述已核对的模型能力。

实际命令由 `NativeHarness.run()` 用 argv 数组构造，`cwd` 为 episode workspace，用户文本是最后一个位置参数：

```sh
pi --mode json --session-dir "$HOME/pi/sessions" \
  --session-id "$EPISODE_SESSION_ID" \
  --provider stateforge --model deepseek-v4.1-flash "$USER_TEXT"
```

`--mode json` 将 Pi 原生事件流写入 `turnNN-native.jsonl`。该进程在当前 turn 后退出；相同的 session directory 与 session id 使下一个进程继续原 session。`native_state/pi/` 保存拷贝的模型配置和 session 文件。

## OpenClaw

当前 adapter 在 `$HOME/openclaw` 生成配置，并设置 `OPENCLAW_STATE_DIR` 与 `OPENCLAW_CONFIG_PATH`。下列片段对应 `NativeHarness`，其中 provider 使用兼容模型能力字段，agent 默认项不含 `agents.defaults.contextTokens`：

```json
{
  "models": {
    "mode": "merge",
    "providers": {
      "stateforge": {
        "baseUrl": "http://127.0.0.1:<gateway-port>/v1",
        "api": "openai-completions",
        "auth": "none",
        "models": [
          {
            "id": "deepseek-v4.1-flash",
            "name": "DeepSeek V4.1 Flash",
            "contextWindow": 1000000,
            "contextTokens": 1000000,
            "maxTokens": 384000
          }
        ]
      }
    }
  },
  "agents": {
    "defaults": {
      "model": {
        "primary": "stateforge/deepseek-v4.1-flash",
        "fallbacks": []
      }
    },
    "entries": {
      "main": {
        "workspace": "/workspace",
        "sandbox": { "mode": "off" },
        "tools": { "profile": "coding" }
      }
    }
  },
  "tools": {
    "exec": {
      "host": "gateway",
      "mode": "full"
    }
  }
}
```

`tools.exec.host` 的值 `gateway` 是 OpenClaw 自己的本地执行位置设置；`--local` 模式下命令在运行 OpenClaw 的 harness 容器内执行。它既不是 StateForge HTTP gateway，也不是远程宿主授权。配置使用 coding tool profile、容器内 workspace 和 OpenClaw 自身 sandbox off；外层 Docker 仍是执行边界。`auth: none` 使 OpenClaw 不发送入站 provider key，符合当前 loopback gateway 不校验入站认证的实现。

`NativeHarness.run()` 的命令为：

```sh
openclaw agent --local --agent main \
  --session-id "$EPISODE_SESSION_ID" \
  --model stateforge/deepseek-v4.1-flash \
  --message-file - --json --timeout 0
```

prompt 通过 stdin 提交，`--timeout 0` 关闭 CLI 的默认单次尝试 deadline。相同 episode session id 与 `OPENCLAW_STATE_DIR` 用于所有 turn。stdout 原样写入 `turnNN-native.jsonl`；输出目录的 `native_state/openclaw/` 保存 native 配置与 session 状态。

OpenClaw 本地执行路径的版本源码定位保留如下：在锁定版本 `2026.11.7` 中，`src/agents/bash-tools.exec-host-gateway.ts:1137` 的 gateway 执行分支直接调用 `runExecProcess`，传递当前工作目录与环境，并明确使用 `sandbox: undefined`、`containerWorkdir: null`。`src/agents/bash-tools.exec-runtime.ts:603` 随后将该工作目录交给进程 supervisor 的 spawn 路径。因此本实验 `agent --local` 配合 `tools.exec.host="gateway"` 时，命令在运行 OpenClaw CLI 的外层实验容器内执行；这里的 gateway 是 OpenClaw 的执行位置名称，不是 StateForge HTTP 转发服务，也不是远程宿主执行授权。

## 请求注入与可选 harness hooks

当前实现不通过 Pi/OpenClaw plugin hook 注入 tracker。两者在源代码中都提供可选扩展点：

- Pi 的 `context` / `context_with_system` 可在模型请求前构造上下文；`before_agent_start` 返回的 message 会进入 session transcript，不适合作为本方法的临时状态。位置见 `vendor/pi/pi-1.6.0/packages/coding-agent/src/core/agent-session.ts`，compaction 与 session 管理由 `src/core/compaction/compaction.ts` 和 `src/core/session-manager.ts` 提供。
- OpenClaw 的 `before_prompt_build` hook 可返回 `prependContext` / `appendContext`。位置见 `vendor/openclaw/openclaw-2026.11.7/docs/plugins/hooks/prompt-and-session.md` 与 `src/agents/harness/context-engine-lifecycle.ts`；ContextEngine 的 `assemble()` / `compact()` 契约在 `src/context-engine/types.ts`。本实验未实现 tracker plugin，也未以 hook 改写 prompt。

实际 request-local 边界统一是 `gateway.py` 调用 `prompt.py`：它在深拷贝请求上添加状态，保留原生 session transcript 与工具循环。`events.jsonl` 记录 native request、sent request、tracker calls 与响应；`turnNN-native.jsonl` 是 CLI 原始事件流。`native_state/`、snapshots 和 patch 文件随 episode 输出保存。

## 源码与测试定位

Pi CLI/RPC/SDK 说明见 `vendor/pi/pi-1.6.0/packages/coding-agent/docs/cli-integration.md`、`docs/cli.md`、`docs/rpc-commands.md` 与 `docs/sdk.md`。OpenClaw CLI、provider、tool policy 见 `vendor/openclaw/openclaw-2026.11.7/docs/cli/agent.md`、`docs/concepts/model-providers/custom-providers.md`、`docs/gateway/config-tools/tool-policy.md` 和 `docs/tools/exec.md`。

可定向阅读的原生测试源码路径为：Pi `packages/coding-agent/test/rpc.test.ts`、`sdk-session-manager.test.ts`、`session-manager/build-context.test.ts`、`agent-session-compaction.test.ts`、`extensions-runner.test.ts`；OpenClaw `src/agents/agent-command-local.test.ts`、`src/agents/command/transcript-persistence.test.ts`、`src/agents/embedded-agent-runner.prompt-cache.test.ts` 与 `src/agents/embedded-agent-runner/run/attempt-prompt-build.decision.test.ts`。这些路径用于源码定位；本次文档修订未运行 harness、API 或测试。