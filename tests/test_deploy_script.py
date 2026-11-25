"""檢查 Cloud Run 部署腳本：用 DRY_RUN 印出要執行的指令，不連 Google Cloud。

確認安全設定沒被改壞，並在有 gcloud 的環境用 `gcloud ... --help` 核對每個參數名稱都存在，
避免真正部署時才發現拼錯。
"""
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "deploy" / "cloudrun.sh"

# 腳本裡用到的 gcloud 指令。新增指令時要加進來，這裡才會檢查它的參數
COMMANDS = [
    ("run", "services", "add-iam-policy-binding"),
    ("run", "services", "delete"),
    ("run", "deploy"),
    ("iam", "service-accounts", "create"),
    ("projects", "add-iam-policy-binding"),
    ("secrets", "add-iam-policy-binding"),
    ("secrets", "create"),
    ("services", "enable"),
]


def plan(*args, **env):
    result = subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True,
                            env={**os.environ, "DRY_RUN": "1", "PROJECT_ID": "demo-project", **env})
    assert result.returncode == 0, result.stderr
    calls = []
    for line in result.stdout.splitlines():
        if not line.startswith("+ "):
            continue
        line = line[2:].split("| ", 1)[-1]            # openssl ... | gcloud ...：只看 gcloud 那段
        tokens = shlex.split(line)
        if tokens and tokens[0] == "gcloud":
            tokens = tokens[1:]
            if tokens[:1] == ["--project"]:               # 每個指令都帶，拿掉才好認出是哪個指令
                assert tokens[1] == "demo-project"
                tokens = tokens[2:]
            calls.append(tokens)
    return calls


def command_of(tokens):
    words = [t for t in tokens if not t.startswith("-")]
    for cmd in COMMANDS:
        if tuple(words[:len(cmd)]) == cmd:
            return cmd
    raise AssertionError(f"沒列在 COMMANDS 的指令：{tokens}")


def flags_of(tokens):
    return [t.split("=")[0] for t in tokens if t.startswith("--")]


def deploy(calls, service):
    [call] = [c for c in calls if command_of(c) == ("run", "deploy") and service in c]
    return call


def value(call, flag):
    return call[call.index(flag) + 1]


def test_requires_project_id():
    result = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True,
                            env={k: v for k, v in os.environ.items() if k != "PROJECT_ID"} | {"DRY_RUN": "1"})
    assert result.returncode != 0 and "PROJECT_ID" in result.stderr


def test_agent_requires_login_and_uses_its_own_service_account():
    agent = deploy(plan(), "support-agent")
    assert "--no-allow-unauthenticated" in agent and "--allow-unauthenticated" not in agent
    assert value(agent, "--service-account").startswith("support-agent-sa@")
    env = value(agent, "--set-env-vars")
    assert "GOOGLE_GENAI_USE_ENTERPRISE=1" in env and "API_KEY" not in env   # 用服務帳號，不用金鑰


def test_webhook_secret_comes_from_secret_manager_and_runs_single_instance():
    calls = plan()
    webhook = deploy(calls, "support-webhook")
    assert value(webhook, "--set-secrets") == "WEBHOOK_SECRET=webhook-secret:latest"
    env = value(webhook, "--set-env-vars")
    assert "WEBHOOK_SECRET" not in env and "AGENT_TOKEN" not in env
    assert "AGENT_AUTH=google" in env
    assert value(webhook, "--max-instances") == "1"            # 去重存在記憶體
    assert value(webhook, "--service-account").startswith("support-webhook-sa@")


def test_only_the_webhook_can_invoke_the_agent():
    [binding] = [c for c in plan() if command_of(c) == ("run", "services", "add-iam-policy-binding")]
    assert "support-agent" in binding and value(binding, "--role") == "roles/run.invoker"
    assert value(binding, "--member").startswith("serviceAccount:support-webhook-sa@")


def test_local_model_setting_does_not_leak_into_the_deploy():
    # 本機評測常設 SUPPORT_AGENT_MODEL=hosted_vllm/...，部署不能跟著用
    agent = deploy(plan(SUPPORT_AGENT_MODEL="hosted_vllm/qwen"), "support-agent")
    assert "SUPPORT_AGENT_MODEL=gemini-3.5-flash" in value(agent, "--set-env-vars")


def test_non_gemini_model_is_rejected():
    result = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True,
                            env={**os.environ, "DRY_RUN": "1", "PROJECT_ID": "demo-project",
                                 "DEPLOY_MODEL": "hosted_vllm/qwen"})
    assert result.returncode != 0 and "DEPLOY_MODEL" in result.stderr


def test_retry_waits_and_gives_up(tmp_path):
    # 把 retry 單獨拿出來跑：前兩次失敗、第三次成功；sleep 換成記錄
    script = SCRIPT.read_text()
    func = script[script.index("retry() {"):script.index("\n}\n", script.index("retry() {")) + 3]
    test = tmp_path / "t.sh"
    test.write_text(f"""DRY_RUN=
sleep() {{ echo "sleep $1" >> {tmp_path}/log; }}
{func}
calls=0
flaky() {{ calls=$((calls + 1)); [[ $calls -ge 3 ]]; }}
retry 4 flaky && echo ok-after-$calls
retry 2 false || echo gave-up
""")
    out = subprocess.run(["bash", str(test)], capture_output=True, text=True)
    assert out.stdout.split() == ["ok-after-3", "gave-up"], out.stderr
    assert (tmp_path / "log").read_text().split("\n")[:3] == ["sleep 30", "sleep 60", "sleep 30"]


def test_down_deletes_both_services():
    calls = plan("down")
    assert [command_of(c) for c in calls] == [("run", "services", "delete")] * 2


# CI 設 REQUIRE_GCLOUD=1：沒有 gcloud 就算失敗，不要默默跳過
@pytest.mark.skipif(not shutil.which("gcloud") and not os.environ.get("REQUIRE_GCLOUD"), reason="沒有安裝 gcloud")
def test_every_flag_exists_in_gcloud():
    calls = plan() + plan("down")
    helps = {}
    for call in calls:
        cmd = command_of(call)
        if cmd not in helps:
            out = subprocess.run(["gcloud", *cmd, "--help"], capture_output=True, text=True,
                                 env={**os.environ, "CLOUDSDK_CORE_DISABLE_PROMPTS": "1", "PAGER": "cat"})
            assert out.returncode == 0, out.stderr
            helps[cmd] = out.stdout
        for flag in flags_of(call):
            name = flag[2:]
            positive = name[3:] if name.startswith("no-") else name
            pattern = rf"--(\[no-\])?{re.escape(positive)}\b|--{re.escape(name)}\b"
            assert re.search(pattern, helps[cmd]), f"gcloud {' '.join(cmd)} 沒有 {flag}"
