#!/usr/bin/env python3
"""Claude Code Stop hook: Claude may not finish while the offline checks fail.

Runs what CI runs without Docker: the Go checks when webhook/ changed, then pytest. No key, no model call
(tests use the rule-based baseline); credential env vars are removed first.
  exit 0 = Claude may stop; exit 2 = Claude is sent back, stderr is the reason.
Skipped when the code equals origin/main (CI checked it) or equals the last state that passed here.
After MAX_BLOCKS failures in one turn it lets Claude stop and warns the user, so it cannot loop forever.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

MAX_BLOCKS = 3
TOTAL_SECONDS = 360  # below the 420 s hook timeout: a hook that times out would let Claude stop unchecked
ROOT = Path(__file__).resolve().parents[2]
GO = ["webhook"]
ALL = ["support_agent", "evals", "tests", "deploy", "bench", "webhook", ".claude", "run_eval.sh",
       "requirements.txt", "Dockerfile", ".dockerignore", ".gcloudignore"]
CREDENTIAL = re.compile(r"^(GOOGLE_API_KEY|GOOGLE_APPLICATION_CREDENTIALS|GEMINI_|OPENAI_|ANTHROPIC_|.*_API_KEY$|.*_SECRET$|.*_TOKEN$)")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def fingerprint(paths):
    out = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *paths).stdout
    h = hashlib.sha256()
    for name in sorted(set(filter(None, out.split("\0")))):
        h.update(name.encode() + b"\0")
        p = ROOT / name
        if p.is_file():
            h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def same_as_main(paths):
    untracked = git("ls-files", "--others", "--exclude-standard", "--", *paths).stdout.strip()
    return not untracked and git("diff", "--quiet", "origin/main", "--", *paths).returncode == 0


def run(cmd, cwd, env, deadline):
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=max(1, deadline - time.time()))
    except subprocess.TimeoutExpired:
        return f"`{' '.join(cmd)}` did not finish in time."
    if r.returncode == 0:
        return None
    tail = "\n".join((r.stdout + "\n" + r.stderr).strip().splitlines()[-60:])
    return f"`{' '.join(cmd)}` failed. Last lines:\n{tail}"


def first_failure(need_go, need_py):
    env = {k: v for k, v in os.environ.items() if not CREDENTIAL.match(k)}
    env.update(SUPPORT_AGENT_MODEL="baseline", NO_COLOR="1")
    deadline = time.time() + TOTAL_SECONDS
    if need_go:  # first: it is the quicker of the two
        if not shutil.which("go"):
            return "webhook/ changed but Go is not installed, so its checks cannot run here. Say so in your reply."
        r = subprocess.run(["gofmt", "-l", "."], cwd=ROOT / "webhook", capture_output=True, text=True)
        if r.returncode or r.stdout.strip():
            return f"gofmt: these files need formatting (run `gofmt -w` on them):\n{r.stdout}{r.stderr}"
        for cmd in (["go", "vet", "./..."], ["go", "test", "-race", "-count=1", "./..."]):
            failure = run(cmd, ROOT / "webhook", env, deadline)
            if failure:
                return failure
    if need_py:
        venv = ROOT / ".venv" / "bin" / "python"
        py = str(venv) if venv.exists() else sys.executable
        if subprocess.run([py, "-c", "import pytest, google.adk"], capture_output=True).returncode:
            return ("The Python dependencies are not installed. Run:\n"
                    "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt rank_bm25")
        return run([py, "-m", "pytest", "-q"], ROOT, env, deadline)
    return None


def main():
    try:
        hook_input = json.load(sys.stdin)
    except ValueError:
        hook_input = {}
    state_file = Path(git("rev-parse", "--absolute-git-dir").stdout.strip()) / "adk-stop-check.json"
    try:
        state = json.loads(state_file.read_text())
    except (OSError, ValueError):
        state = {}
    now = {"go": fingerprint(GO), "all": fingerprint(ALL)}
    need_go = state.get("go") != now["go"] and not same_as_main(GO)
    need_py = state.get("all") != now["all"] and not same_as_main(ALL)
    if not (need_go or need_py):
        return 0

    failure = first_failure(need_go, need_py)
    passed = {k: state[k] for k in ("go", "all") if k in state}
    if not failure:
        state_file.write_text(json.dumps(now))
        return 0
    blocks = (state.get("blocks", 0) if hook_input.get("stop_hook_active") else 0) + 1
    if blocks > MAX_BLOCKS:
        state_file.write_text(json.dumps(passed))
        first = failure.splitlines()[0]
        print(json.dumps({"systemMessage": f"Checks STILL FAIL after {MAX_BLOCKS} attempts; Claude was allowed to stop. Do not merge this. {first}"}))
        return 0
    state_file.write_text(json.dumps({**passed, "blocks": blocks}))
    print(f"{failure}\n\nNot done yet ({blocks}/{MAX_BLOCKS}). Fix the cause. Do not delete, skip or loosen a test, and do not edit "
          "this hook, to get past it. If the test itself is wrong, or you cannot fix this, say so plainly and show the failing output.",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
