"""Run selected frozen episodes in remote Docker, with one in-memory secret.

This launcher schedules only explicitly selected tasks. It does not impose
API, token, step, or billing limits. All model and code execution is remote.
"""
import argparse
import getpass
import json
from pathlib import Path
import re
import shlex
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise argparse.ArgumentTypeError("Use letters, numbers, underscores and hyphens")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="a6000")
    parser.add_argument("--remote-root", default="~/LLM/stateforge")
    parser.add_argument("--image", default="stateforge-lab:20261202")
    parser.add_argument("--harness", choices=["pi", "openclaw", "dsh", "claude"])
    parser.add_argument("--case", type=identifier)
    parser.add_argument("--condition", choices=["clean", "drift", "nodrift"], default="drift")
    parser.add_argument("--method", choices=["native", "stateforge", "no_invalidation", "recap"], default="native")
    parser.add_argument("--run-id", type=identifier)
    parser.add_argument("--queue", type=Path, help="JSON list of explicitly selected episode arguments")
    args = parser.parse_args()
    if args.queue:
        queue = json.loads(args.queue.read_text(encoding="utf-8"))
    else:
        if not all((args.harness, args.case, args.run_id)):
            parser.error("--harness, --case and --run-id are required without --queue")
        queue = [{"harness":args.harness, "case":args.case, "condition":args.condition, "method":args.method, "run_id":args.run_id}]
    credential = getpass.getpass("API key (memory only): ")
    remote_info = subprocess.check_output(["ssh", "-n", args.host, "printf '%s\\n' \"$HOME\"; id -u; id -g"], text=True).strip().splitlines()
    remote_home, user_id, group_id = remote_info
    remote_root = args.remote_root.replace("~/", remote_home + "/", 1)
    if not remote_root.startswith(remote_home + "/LLM/"):
        raise SystemExit("Remote root must remain under the authorized LLM directory")
    q = shlex.quote
    for job in queue:
        run_id, case_id = identifier(job["run_id"]), identifier(job["case"])
        case_path = ROOT / "tasks" / "cases" / case_id / "case.json"
        case = json.loads(case_path.read_text(encoding="utf-8"))
        if job["condition"] == "clean":
            messages = [case["clean_prompt"]]
        elif job["condition"] == "nodrift":
            messages = case["matched_no_drift_messages"]
        else:
            messages = case["messages"]
        payload = {"case_id":case_id, "harness":job["harness"], "method":job["method"], "condition":job["condition"], "messages":messages}
        workspace = remote_root + "/workspaces/" + run_id
        output = remote_root + "/results/" + run_id
        initial = remote_root + "/tasks/cases/" + case_id + "/initial"
        runtime = remote_root + "/runtime"
        prepare = "set -e\n" + "\n".join([
            f"test ! -e {q(output)}",
            f"test ! -e {q(workspace)}",
            f"mkdir -p {q(workspace)} {q(output)}",
            f"cp -a {q(initial + '/.')} {q(workspace + '/')}",
        ])
        subprocess.run(["ssh", "-n", args.host, prepare], check=True)
        command = shlex.join([
            "docker", "run", "--rm", "-i", "--name", "stateforge-" + run_id,
            "--label", "experiment=stateforge", "--user", user_id + ":" + group_id,
            "--cpus=2", "--memory=4g", "--pids-limit=256", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--env", "HOME=/tmp/agent-home",
            "--env", "PYTHONPATH=/runtime/src", "--env", "PYTHONDONTWRITEBYTECODE=1",
            "--env", "PYTHONUNBUFFERED=1", "--workdir", "/workspace",
            "--mount", f"type=bind,source={runtime},target=/runtime,readonly",
            "--mount", f"type=bind,source={workspace},target=/workspace",
            "--mount", f"type=bind,source={output},target=/results",
            "--entrypoint", "python3", args.image, "-m", "stateforge.episode",
        ])
        print(f"Starting {run_id}", flush=True)
        process = subprocess.Popen(["ssh", args.host, command], stdin=subprocess.PIPE)
        process.stdin.write((credential + "\n" + json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
        process.stdin.close()
        code = process.wait()
        if code:
            raise SystemExit(code)
    del credential


if __name__ == "__main__":
    main()
