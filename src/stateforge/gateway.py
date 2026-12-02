"""A request-construction extension for unmodified native tool loops.

Both control and treatment use this transport. Only treatment inserts a
request-local StateForge block. Headers and credentials are never recorded.
"""
from __future__ import annotations

import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
import urllib.error
import urllib.request

from .prompt import inject_anthropic, inject_chat
from .state import State
from .tracker import Tracker


class Gateway:
    def __init__(self, key, output, method="native", model="deepseek-v4.1-flash", upstream="https://maasapi.casdao.com"):
        self.key = key
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=True)
        self.method = method
        self.model = model
        self.upstream = upstream.rstrip("/")
        self.state = State()
        self.summary = ""
        self.turn = 0
        self.current_user = ""
        self.pending = False
        self.events = []
        self.seen = set()
        self.lock = threading.RLock()
        self.tracker = Tracker(key, self.upstream + "/v1/chat/completions", model, self.record)
        self.server = None

    def record(self, kind, data):
        # Defense in depth for provider errors; auth headers never enter data.
        text = json.dumps({"time": time.time(), "turn": self.turn, "kind": kind, **data}, ensure_ascii=False).replace(self.key, "[REDACTED]")
        with self.lock:
            with (self.output / "events.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(text + "\n")

    def begin_turn(self, text):
        with self.lock:
            self.turn += 1
            self.current_user = text
            self.pending = True
            self.record("user", {"text": text})

    def observe(self, messages):
        for item in messages:
            if item.get("role") not in {"assistant", "tool", "user"}:
                continue
            # Anthropic wraps tool results in user messages. Plain user input
            # is supplied directly, not relabelled as environment evidence.
            if item.get("role") == "user":
                content = item.get("content", [])
                if not isinstance(content, list) or not any(x.get("type") == "tool_result" for x in content):
                    continue
            text = json.dumps(item, ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(text.encode()).hexdigest()
            if digest not in self.seen:
                self.seen.add(digest)
                self.events.append({"id": "e" + str(len(self.seen)), "text": text})

    def prepare(self, body, path):
        with self.lock:
            original = json.loads(json.dumps(body))
            body["model"] = self.model
            messages = body.get("messages", [])
            self.observe(messages)
            main = bool(body.get("tools"))
            # Auxiliary requests retain native behavior. Tracking happens once
            # at the actual tool-loop request after each scheduled user edit.
            if main and self.pending:
                if self.method in {"stateforge", "no_invalidation"}:
                    try:
                        self.state = self.tracker.update(self.state, self.current_user, self.events, invalidate_derived=self.method != "no_invalidation")
                    except Exception as error:
                        # Preserve the previous estimate and record the failed
                        # update; never inject oracle state or hide the event.
                        self.record("tracker_error", {"error_type": type(error).__name__, "error": str(error)})
                        self.state = self.state.failed_update("The latest tracker update failed; use the current user message to revise the previous estimate.")
                elif self.method == "recap":
                    try:
                        self.summary = self.tracker.recap(self.summary, self.current_user, self.events)
                    except Exception as error:
                        self.record("recap_error", {"error_type":type(error).__name__, "error":str(error)})
                self.events = []
                self.pending = False
            injected = main and self.method in {"stateforge", "no_invalidation", "recap"}
            if injected:
                injection = ("<current_task_recap>\nThis is a fallible summary of the public conversation. Follow the user's explicit instructions if they conflict with it.\n" + self.summary + "\n</current_task_recap>") if self.method == "recap" else self.state.render()
                if path.startswith("/v1/messages"):
                    body = inject_anthropic(body, injection, self.current_user)
                else:
                    body = inject_chat(body, injection, self.current_user)
            self.record("agent_request", {"path": path, "native_request": original, "sent_request": body, "state_injected": injected})
            return body

    def start(self, port=0):
        gateway = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def send_json(self, code, value):
                payload = json.dumps(value).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):
                if self.path.rstrip("/") in {"/v1/models", "/models"}:
                    self.send_json(200, {"object": "list", "data": [{"id": gateway.model, "object": "model", "owned_by": "configured-provider"}]})
                else:
                    self.send_json(404, {"error": "Unknown local endpoint"})

            def do_POST(self):
                start = time.monotonic()
                path = self.path
                if path.startswith("/chat/completions"):
                    path = "/v1" + path
                elif path.startswith("/messages"):
                    path = "/v1" + path
                if not path.startswith(("/v1/chat/completions", "/v1/messages")):
                    self.send_json(404, {"error": "Unknown local endpoint"})
                    return
                data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                try:
                    body = json.loads(data)
                    body = gateway.prepare(body, path)
                    preparation_seconds = time.monotonic() - start
                    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + gateway.key}
                    if path.startswith("/v1/messages"):
                        headers["x-api-key"] = gateway.key
                        headers["anthropic-version"] = self.headers.get("anthropic-version", "2023-06-01")
                        if self.headers.get("anthropic-beta"):
                            headers["anthropic-beta"] = self.headers["anthropic-beta"]
                    request = urllib.request.Request(gateway.upstream + path, data=json.dumps(body).encode(), headers=headers)
                    inference_started = time.monotonic()
                    with urllib.request.urlopen(request) as response:
                        self.send_response(response.status)
                        self.send_header("Content-Type", response.headers.get("Content-Type", "application/json"))
                        self.send_header("Connection", "close")
                        self.end_headers()
                        chunks = []
                        while True:
                            chunk = response.read1(65536)
                            if not chunk:
                                break
                            chunks.append(chunk)
                            self.wfile.write(chunk)
                            self.wfile.flush()
                        response_text = b"".join(chunks).decode("utf-8", errors="replace")
                        gateway.record("agent_response", {"path": path, "status": response.status, "body": response_text, "seconds": time.monotonic()-inference_started, "preparation_seconds":preparation_seconds})
                        self.close_connection = True
                except urllib.error.HTTPError as error:
                    detail = error.read().decode(errors="replace").replace(gateway.key, "[REDACTED]")
                    gateway.record("provider_error", {"path": path, "status": error.code, "body": detail, "seconds": time.monotonic()-start})
                    self.send_json(error.code, {"error": {"type": "upstream_error", "message": detail}})
                except (BrokenPipeError, ConnectionResetError):
                    gateway.record("client_disconnected", {"path": path, "seconds": time.monotonic()-start})
                except Exception as error:
                    gateway.record("gateway_error", {"path": path, "error_type": type(error).__name__, "error": str(error)})
                    self.send_json(502, {"error": {"type": "gateway_error", "message": str(error).replace(gateway.key, "[REDACTED]")}})

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self.server.server_address[1]

    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
