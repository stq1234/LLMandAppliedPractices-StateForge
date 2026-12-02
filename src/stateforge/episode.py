"""Run a staged task through an actual native harness, entirely in Docker.

stdin: runtime credential line, then one JSON episode description.
The description is held by the supervisor, never written into the agent's
workspace; hidden grading code and oracle state are not accepted as inputs.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

from .gateway import Gateway


def write_json(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def snapshot(workspace, destination):
    shutil.copytree(workspace, destination, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "node_modules"))


def diff_trees(before, after):
    before, after = Path(before), Path(after)
    names = {p.relative_to(before) for p in before.rglob("*") if p.is_file()} | {p.relative_to(after) for p in after.rglob("*") if p.is_file()}
    lines = []
    for name in sorted(names):
        old = (before / name).read_text(encoding="utf-8", errors="replace").splitlines(True) if (before / name).exists() else []
        new = (after / name).read_text(encoding="utf-8", errors="replace").splitlines(True) if (after / name).exists() else []
        lines.extend(difflib.unified_diff(old, new, fromfile="a/" + name.as_posix(), tofile="b/" + name.as_posix()))
    return "".join(lines)


def run_episode(config, key):
    if not Path("/.dockerenv").exists():
        raise RuntimeError("Harness execution requires Docker")
    if config["method"] != "native" and (Path(__file__).resolve().parents[2] / "HOLD_METHOD_RUNS").exists():
        raise RuntimeError("Method revision in progress; the next episode was not started")
    from .native import NativeHarness
    workspace = Path(config.get("workspace", "/workspace"))
    output = Path(config.get("output", "/results"))
    output.mkdir(parents=True, exist_ok=True)
    if (output / "manifest.json").exists():
        raise RuntimeError("Episode output already exists; inspect it before repeating a run")
    session_id = str(uuid.uuid4())
    harness = config["harness"]
    method = config["method"]
    started = time.time()
    manifest = {"case_id":config["case_id"], "harness":harness, "method":method, "condition":config["condition"], "model":"deepseek-v4.1-flash", "session_id":session_id, "started":started, "status":"running", "turns":[]}
    source_dir = Path(__file__).resolve().parent
    manifest["runtime_source_sha256"] = {name:hashlib.sha256((source_dir / name).read_bytes()).hexdigest() for name in ("state.py", "tracker.py", "prompt.py", "gateway.py", "native.py")}
    write_json(output / "manifest.json", manifest)
    snapshot(workspace, output / "snapshots" / "turn00")
    gateway = Gateway(key, output, method=method)
    port = gateway.start()
    native = NativeHarness(harness, workspace, output, session_id, port)
    try:
        for index, message in enumerate(config["messages"], 1):
            text = message if isinstance(message, str) else message["content"]
            gateway.begin_turn(text)
            turn_start = time.time()
            print(json.dumps({"event":"turn_started", "turn":index, "harness":harness, "case":config["case_id"], "method":method}), flush=True)
            code = native.run(text, index)
            snapshot(workspace, output / "snapshots" / f"turn{index:02d}")
            previous = output / "snapshots" / f"turn{index-1:02d}"
            current = output / "snapshots" / f"turn{index:02d}"
            (output / f"turn{index:02d}.patch").write_text(diff_trees(previous, current), encoding="utf-8")
            manifest["turns"].append({"index":index, "message":text, "exit_code":code, "seconds":time.time()-turn_start})
            write_json(output / "manifest.json", manifest)
            print(json.dumps({"event":"turn_finished", **manifest["turns"][-1]}), flush=True)
            if code:
                raise RuntimeError(f"Native {harness} exited with {code} in turn {index}")
        manifest["status"] = "completed"
    except Exception as error:
        manifest["status"] = "execution_error"
        manifest["error"] = str(error).replace(key, "[REDACTED]")
        raise
    finally:
        native.close()
        gateway.close()
        manifest["seconds"] = time.time()-started
        snapshot(workspace, output / "final_workspace")
        (output / "final.patch").write_text(diff_trees(output / "snapshots" / "turn00", output / "final_workspace"), encoding="utf-8")
        # Publish completion only after consumers can read both final artifacts.
        write_json(output / "manifest.json", manifest)
        print(json.dumps({"event":"episode_finished", "status":manifest["status"], "seconds":manifest["seconds"]}), flush=True)


def main():
    key = sys.stdin.readline().strip()
    config = json.loads(sys.stdin.readline())
    if not key:
        raise SystemExit("No runtime credential supplied")
    run_episode(config, key)


if __name__ == "__main__":
    main()
