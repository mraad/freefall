"""Blank directory settings must never silently select the working directory."""

import json
import os

import pytest

from freefall import cli
from freefall.config import ConfigError, load_config


@pytest.mark.parametrize("name", ["data_dir", "runs_dir"])
@pytest.mark.parametrize("source", ["toml", "environment", "override"])
def test_blank_storage_directory_names_the_setting(tmp_path, monkeypatch, name, source):
    path = tmp_path / "config.toml"
    path.write_text(f'{name} = ""\n' if source == "toml" else "", encoding="utf-8")
    env = f"FREEFALL_{name.upper()}"
    monkeypatch.delenv(env, raising=False)
    if source == "environment":
        monkeypatch.setenv(env, " \t")

    with pytest.raises(ConfigError, match=name):
        load_config(path, {name: ""} if source == "override" else None)


def test_an_empty_data_directory_cannot_write_notes_here(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cfg = tmp_path / "config.toml"
    cfg.write_text('data_dir = "saved"\n', encoding="utf-8")
    monkeypatch.setenv("FREEFALL_DATA_DIR", "")

    assert cli.main(["notes", "--config", str(cfg), "--json", "add", "Mail", "Example"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert not result["ok"] and "data_dir" in result["error"]
    assert not (tmp_path / "app-notes.json").exists()


def test_an_empty_runs_directory_stops_before_session_setup(tmp_path, monkeypatch, capsys):
    cfg = tmp_path / "config.toml"
    cfg.write_text("", encoding="utf-8")
    monkeypatch.setenv("FREEFALL_RUNS_DIR", "")
    monkeypatch.setattr(cli, "_run_async", lambda *_: pytest.fail("started a session"))

    assert cli.main(["run", "--config", str(cfg), "--text", "test", "--dry-run"]) == 2
    assert "runs_dir" in capsys.readouterr().err


def test_only_the_final_paths_matter_and_an_explicit_dot_is_valid(tmp_path, monkeypatch):
    path = tmp_path / "config.toml"
    path.write_text('data_dir = ""\nruns_dir = ""\n', encoding="utf-8")
    monkeypatch.setenv("FREEFALL_DATA_DIR", "my saved data")
    monkeypatch.setenv("FREEFALL_RUNS_DIR", "")

    cfg = load_config(path, {"runs_dir": "."})
    assert (cfg.data_dir, cfg.runs_dir) == ("my saved data", ".")


@pytest.mark.parametrize("planner", ["fake:demo", "ollama:example", "lmstudio:x", "vllm:x", "openai-compatible:x"])
def test_local_planner_checker_default_respects_explicit_choice(tmp_path, monkeypatch, planner):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.delenv("FREEFALL_DECIDER", raising=False)
    path = tmp_path / "config.toml"
    path.write_text("")
    assert load_config(path, {"provider": planner}).decider == "local"
    path.write_text('decider = "structured:ollama:x"')
    assert load_config(path, {"provider": planner}).decider == "structured:ollama:x"
    monkeypatch.setenv("FREEFALL_DECIDER", "fake")
    assert load_config(path, {"provider": planner}).decider == "fake"
    assert load_config(path, {"provider": planner, "decider": "local"}).decider == "local"


def test_run_log_privacy_and_retention(tmp_path):
    from freefall.clock import ActionTiming, SessionClock
    from freefall.telemetry import Telemetry, read_run

    cfg = cli.Config(runs_dir=str(tmp_path), log_retention_days=1)
    log = Telemetry.configured(cfg, SessionClock())
    log.event("turn_done", text="private")
    log.event("timing", **ActionTiming(1, 1, 'type "private"', extra={"error": "private"}).to_dict())
    log.event("run_done", status="done", summary="private")
    log.close()
    assert "private" not in log.path.read_text()
    assert read_run(log.path)[1]["command"] == "type"

    os.utime(log.path, (1, 1))
    other = tmp_path / "legacy.jsonl"
    other.write_text("keep")
    os.utime(other, (1, 1))
    cfg.log_text = True
    again = Telemetry.configured(cfg, SessionClock())
    again.event("turn_done", text="private")
    again.close()
    assert "private" in again.path.read_text()
    assert not log.path.exists() and other.read_text() == "keep"
    cfg.log_retention_days = 0
    assert Telemetry.configured(cfg, SessionClock()).path is None


def test_remote_compatible_server_keeps_normal_checker(tmp_path, monkeypatch):
    monkeypatch.delenv("FREEFALL_DECIDER", raising=False)
    monkeypatch.setenv("FREEFALL_OLLAMA_BASE_URL", "https://example.org/v1")
    path = tmp_path / "config.toml"
    path.write_text('provider = "ollama:x"')
    assert load_config(path).decider == cli.Config().decider
