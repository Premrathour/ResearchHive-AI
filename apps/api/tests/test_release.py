"""Release defaults, startup validation and secret boundaries."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from scripts import local_runtime

from app.config import Settings

ROOT = Path(__file__).resolve().parents[3]


def test_release_environment():
    settings = Settings(_env_file=ROOT / ".env.example")
    assert settings.offline_mode and settings.llm_provider == "ollama"
    assert settings.llm_model == "qwen2.5:3b"
    assert settings.embedding_device == "cpu" and settings.embedding_provider == "bge"
    assert settings.llm_concurrency == 1 and settings.llm_context_tokens == 4096
    assert settings.llm_max_tokens == 512
    assert not any(
        key and key.get_secret_value()
        for key in (settings.llm_api_key, settings.openalex_api_key, settings.tavily_api_key)
    )


def test_reject_no_prompt_space():
    with pytest.raises(ValidationError, match="prompt space"):
        Settings(_env_file=None, llm_context_tokens=2048, llm_max_tokens=1792)


def test_launch_config(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "location with spaces"
    monkeypatch.setenv("QDRANT_PATH", str(folder / "index"))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{folder}/storage/db.sqlite")
    monkeypatch.setenv("LLM_API_KEY", "PRIVATE_TEST_ONLY")
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("LLM_MODEL", "PRIVATE_TEST_ONLY")
    local_runtime.configure()
    output = capsys.readouterr().out
    assert "PRIVATE_TEST_ONLY" not in output and "location with spaces" not in output
    assert json.loads(output)["llm"] == "mock"
    assert (folder / "index").is_dir() and (folder / "storage").is_dir()
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://PRIVATE_TEST_ONLY.invalid")
    with pytest.raises(SystemExit, match="Invalid configuration"):
        local_runtime.configure()


@pytest.mark.parametrize("name", ["Setup", "Start", "Stop", "Test"])
def test_windows_entry_points(name):
    batch = (ROOT / f"{name}.bat").read_text()
    assert f'"%~dp0scripts\\windows.ps1" -Action {name} %*' in batch
    assert "exit /b %result%" in batch
    script = (ROOT / "scripts/windows.ps1").read_text().lower()
    assert all(
        unsafe not in script
        for unsafe in ("set-executionpolicy", "stop-process", "taskkill", "ollama pull", "runas")
    )
