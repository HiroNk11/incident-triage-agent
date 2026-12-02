from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from agent.provider import OpenAIProvider


def test_sdk_adapter(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("USE_REAL_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    client = Mock()
    message = Mock()
    message.model_dump.return_value = {"role": "assistant", "content": "done"}
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=message)],
        usage=SimpleNamespace(prompt_tokens=25, completion_tokens=8))
    constructor = Mock(return_value=client)
    monkeypatch.setattr("openai.OpenAI", constructor)
    output = OpenAIProvider().complete([], [], 100)
    assert output["input_tokens"] == 25
    assert output["output_tokens"] == 8
    assert client.chat.completions.create.call_args.kwargs["max_completion_tokens"] == 100
    assert constructor.call_args.kwargs["max_retries"] == 0


def test_unsupported_provider(monkeypatch):
    monkeypatch.setenv("USE_REAL_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "unsupported")
    with pytest.raises(ValueError, match="supports"):
        OpenAIProvider()


def test_structured_baseline_uses_no_tools(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("USE_REAL_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    client = Mock()
    message = Mock()
    message.model_dump.return_value = {"role": "assistant", "content": '{"content":"fixed"}'}
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=message)],
        usage=SimpleNamespace(prompt_tokens=20, completion_tokens=9))
    monkeypatch.setattr("openai.OpenAI", Mock(return_value=client))
    output = OpenAIProvider().complete_structured([], {"type": "object"}, 1000)
    options = client.chat.completions.create.call_args.kwargs
    assert "tools" not in options
    assert options["response_format"]["json_schema"]["strict"] is True
    assert output["input_tokens"] == 20 and output["output_tokens"] == 9


@pytest.mark.parametrize("standard,legacy,expected", [
    ("unit-test-standard", "unit-test-legacy", "unit-test-standard"),
    ("unit-test-standard", None, "unit-test-standard"),
    (None, "unit-test-legacy", "unit-test-legacy"),
])
def test_key_configuration_precedence(monkeypatch, standard, legacy, expected):
    for name, value in [("OPENAI_API_KEY", standard), ("API_KEY", legacy)]:
        monkeypatch.delenv(name, raising=False)
        if value:
            monkeypatch.setenv(name, value)
    monkeypatch.setenv("USE_REAL_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_MODEL", "unit-test-model")
    constructor = Mock()
    monkeypatch.setattr("openai.OpenAI", constructor)
    OpenAIProvider()
    assert constructor.call_args.kwargs["api_key"] == expected


def test_missing_key_fails_before_creating_client(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setenv("USE_REAL_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    constructor = Mock()
    monkeypatch.setattr("openai.OpenAI", constructor)
    with pytest.raises(ValueError, match="Set OPENAI_API_KEY"):
        OpenAIProvider()
    constructor.assert_not_called()


@pytest.mark.parametrize("flag", [None, "false", "TRUE", "1", "yes"])
def test_live_provider_requires_exact_explicit_flag(monkeypatch, flag):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.delenv("USE_REAL_LLM", raising=False)
    if flag is not None:
        monkeypatch.setenv("USE_REAL_LLM", flag)
    constructor = Mock()
    monkeypatch.setattr("openai.OpenAI", constructor)
    with pytest.raises(ValueError, match="USE_REAL_LLM=true"):
        OpenAIProvider()
    constructor.assert_not_called()


def test_default_evaluation_is_offline_even_with_ambient_key(monkeypatch, tmp_path):
    from benchmark.evaluate import evaluate
    monkeypatch.delenv("USE_REAL_LLM", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setattr("benchmark.evaluate.OpenAIProvider", lambda: pytest.fail("Unexpected paid provider"))
    report, _, _ = evaluate(incident="01_item_quantities.json", mode="baseline", log_root=tmp_path)
    assert report.offline
    assert all(r.input_tokens == r.output_tokens == 0 for r in report.results)


def test_cli_defaults_to_offline_without_benchmark_import(monkeypatch, tmp_path):
    import sys
    import json
    from agent import cli
    from agent.fixtures import BENCHMARK
    monkeypatch.delenv("USE_REAL_LLM", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(cli, "OpenAIProvider", lambda: pytest.fail("Unexpected live client"))
    # A console entry point need not have the checkout root on sys.path.
    monkeypatch.setitem(sys.modules, "benchmark", None)
    monkeypatch.setattr(sys, "argv", ["triage", str(BENCHMARK / "incidents/01_item_quantities.json"), "--logs", str(tmp_path / "runs")])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == 0
    report = json.loads(next((tmp_path / "runs").glob("*.json")).read_text(encoding="utf-8"))
    assert report["input_tokens"] == report["output_tokens"] == 0
