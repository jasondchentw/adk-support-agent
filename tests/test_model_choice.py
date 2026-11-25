"""SUPPORT_AGENT_MODEL 決定 agent 用哪個模型。這裡只檢查選擇邏輯，不連任何服務。"""
import importlib

import pytest

import support_agent.agent as agent_module


@pytest.fixture(autouse=True)
def restore_baseline():
    """每個測試結束後把模組還原成規則版，免得影響其他測試檔。"""
    yield
    importlib.reload(agent_module)      # conftest 已把 SUPPORT_AGENT_MODEL 設成 baseline


def load(monkeypatch, model, api_base=None, thinking=None):
    monkeypatch.setenv("SUPPORT_AGENT_MODEL", model)
    if thinking is None:
        monkeypatch.delenv("SUPPORT_AGENT_THINKING", raising=False)
    else:
        monkeypatch.setenv("SUPPORT_AGENT_THINKING", thinking)
    if api_base is None:
        monkeypatch.delenv("SUPPORT_AGENT_API_BASE", raising=False)
    else:
        monkeypatch.setenv("SUPPORT_AGENT_API_BASE", api_base)
    return importlib.reload(agent_module).root_agent.model


def test_local_vllm_model_goes_through_litellm(monkeypatch):
    model = load(monkeypatch, "hosted_vllm/some-model")
    assert type(model).__name__ == "LiteLlm"
    assert model.model == "hosted_vllm/some-model"
    assert model._additional_args["api_base"] == "http://localhost:8000/v1"
    assert model._additional_args["temperature"] == 0


def test_api_base_can_be_overridden(monkeypatch):
    model = load(monkeypatch, "hosted_vllm/some-model", "http://10.0.0.5:9000/v1")
    assert model._additional_args["api_base"] == "http://10.0.0.5:9000/v1"


def test_thinking_is_left_to_the_server_by_default(monkeypatch):
    assert "extra_body" not in load(monkeypatch, "hosted_vllm/some-model")._additional_args


def test_thinking_switch_is_sent_with_each_request(monkeypatch):
    on = load(monkeypatch, "hosted_vllm/some-model", thinking="on")._additional_args["extra_body"]
    off = load(monkeypatch, "hosted_vllm/some-model", thinking="OFF")._additional_args["extra_body"]
    assert on == {"chat_template_kwargs": {"enable_thinking": True}}
    assert off == {"chat_template_kwargs": {"enable_thinking": False}}


def test_gemini_name_is_passed_through(monkeypatch):
    assert load(monkeypatch, "gemini-3.5-flash") == "gemini-3.5-flash"


def test_baseline_uses_the_rule_based_model(monkeypatch):
    assert type(load(monkeypatch, "baseline")).__name__ == "BaselineLlm"
