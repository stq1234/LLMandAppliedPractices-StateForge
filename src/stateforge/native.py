"""Configuration-only adapters to the four official native harness CLIs."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess


MODEL = "deepseek-v4.1-flash"


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


class NativeHarness:
    def __init__(self, name, workspace, output, session_id, port):
        self.name = name
        self.workspace = Path(workspace)
        self.output = Path(output)
        self.session_id = session_id
        self.dsh_session = None
        self.home = Path(os.environ.get("HOME", "/tmp/agent-home"))
        self.home.mkdir(parents=True, exist_ok=True)
        self.env = dict(os.environ)
        self.env.update({"TERM":"dumb", "NO_COLOR":"1", "CI":"1"})
        self.base = f"http://127.0.0.1:{port}"
        if name == "pi":
            directory = self.home / "pi"
            self.env["PI_CODING_AGENT_DIR"] = str(directory)
            self.env["PI_CODING_AGENT_SESSION_DIR"] = str(directory / "sessions")
            dump(directory / "models.json", {"providers":{"stateforge":{
                "baseUrl":self.base + "/v1", "api":"openai-completions", "apiKey":"stateforge-local",
                "models":[{"id":MODEL, "name":"DeepSeek V4.1 Flash", "contextWindow":1000000, "maxTokens":384000}],
            }}})
        elif name == "openclaw":
            directory = self.home / "openclaw"
            self.env["OPENCLAW_STATE_DIR"] = str(directory)
            self.env["OPENCLAW_CONFIG_PATH"] = str(directory / "openclaw.json")
            dump(directory / "openclaw.json", {
                "models":{"mode":"merge", "providers":{"stateforge":{
                    "baseUrl":self.base + "/v1", "api":"openai-completions", "auth":"none",
                    "models":[{"id":MODEL, "name":"DeepSeek V4.1 Flash", "contextWindow":1000000, "contextTokens":1000000, "maxTokens":384000}],
                }}},
                "agents":{"defaults":{"model":{"primary":"stateforge/" + MODEL, "fallbacks":[]}},
                          "entries":{"main":{"workspace":str(self.workspace), "sandbox":{"mode":"off"}, "tools":{"profile":"coding"}}}},
                "tools":{"exec":{"host":"gateway", "mode":"full"}},
            })
        elif name == "claude":
            self.env.update({
                "ANTHROPIC_AUTH_TOKEN":"stateforge-local",
                "ANTHROPIC_BASE_URL":self.base,
                "ANTHROPIC_MODEL":MODEL,
                "ANTHROPIC_DEFAULT_OPUS_MODEL":MODEL,
                "ANTHROPIC_DEFAULT_SONNET_MODEL":MODEL,
                "ANTHROPIC_DEFAULT_HAIKU_MODEL":MODEL,
                "CLAUDE_CODE_SUBAGENT_MODEL":MODEL,
                "DISABLE_AUTOUPDATER":"1",
                "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC":"1",
            })
        elif name == "dsh":
            self.configure_dsh()
        else:
            raise ValueError(f"Unknown native harness: {name}")

    def configure_dsh(self):
        directory = self.home / "dsh"
        self.env.update({"DSH_HOME":str(directory), "GATEWAY_API_KEY":"stateforge-local", "DSH_PERMISSION_MODE":"danger-full-access"})
        # JSON is a YAML subset. This is an ordinary Cordis profile overlay;
        # session persistence/query and the native tools remain mounted.
        dump(directory / "profiles" / "headless" / "cordis.patch.yml", [
            {"id":"agent-default-model", "config":{"provider":"stateforge", "model":MODEL}},
            {"id":"llm-pi-ai", "config":{"providers":{"stateforge":{
                "api":"anthropic-messages", "baseURL":self.base, "apiKeyEnv":"GATEWAY_API_KEY",
                "models":[{"id":MODEL, "contextWindow":1000000, "maxTokens":384000}],
            }}}},
        ])

    def run(self, text, turn):
        input_text = None
        if self.name == "pi":
            command = ["pi", "--mode", "json", "--session-dir", self.env["PI_CODING_AGENT_SESSION_DIR"], "--session-id", self.session_id, "--provider", "stateforge", "--model", MODEL, text]
        elif self.name == "openclaw":
            command = ["openclaw", "agent", "--local", "--agent", "main", "--session-id", self.session_id, "--model", "stateforge/"+MODEL, "--message-file", "-", "--json", "--timeout", "0"]
            input_text = text
        elif self.name == "claude":
            command = ["claude", "--print", "--verbose", "--output-format", "stream-json", "--model", MODEL, "--dangerously-skip-permissions"]
            command += ["--session-id" if turn == 1 else "--resume", self.session_id]
            input_text = text
        else:
            command = ["dsh", "--profile", "headless", "--json", "--permission-mode", "danger-full-access", "--approval-policy", "never"]
            if self.dsh_session:
                command += ["--session-id", self.dsh_session]
            command += ["-"]
            input_text = text
        dump(self.output / f"turn{turn:02d}-command.json", {"argv":command, "cwd":"/workspace"})
        with (self.output / f"turn{turn:02d}-native.jsonl").open("w", encoding="utf-8") as out, (self.output / f"turn{turn:02d}-stderr.log").open("w", encoding="utf-8") as err:
            process = subprocess.Popen(command, cwd=self.workspace, env=self.env, stdin=subprocess.PIPE, stdout=out, stderr=err, text=True, encoding="utf-8")
            process.communicate(input=input_text)
        if self.name == "dsh" and not self.dsh_session:
            for line in (self.output / f"turn{turn:02d}-native.jsonl").read_text(encoding="utf-8").splitlines():
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if event.get("type") == "session":
                    self.dsh_session = event.get("sessionId") or event.get("data", {}).get("sessionId")
                    if self.dsh_session:
                        break
            if process.returncode == 0 and not self.dsh_session:
                raise RuntimeError("DSH did not emit a resumable session identity")
        return process.returncode

    def close(self):
        # Native sessions are research evidence. They contain only a local
        # placeholder credential; the real provider key never reaches a CLI.
        if self.home.exists():
            shutil.copytree(self.home, self.output / "native_state", ignore=shutil.ignore_patterns("node_modules", "cache", ".cache"), dirs_exist_ok=True)
