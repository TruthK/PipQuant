from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from helpers import write_plugin_config
from zhihu_intel.settings import SettingsError, load_settings


def _mutated(tmp_path: Path, mutate) -> Path:
    path = write_plugin_config(tmp_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutate(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def test_loads_defaults_and_resolves_paths(tmp_path):
    settings = load_settings(write_plugin_config(tmp_path), repo_root=tmp_path)

    assert len(settings.creators) == 2
    assert settings.creators[0].name == "作者甲"
    assert settings.pi.command == "pi"
    assert settings.pi.model == "fake-model"
    assert settings.pi.reasoning == "max"
    assert settings.search.base_url == "https://example.invalid/v1/tools"
    assert settings.paths.temp_dir == tmp_path / "work"
    assert settings.paths.report_dir == tmp_path / "reports"
    assert settings.mode == "no-crawl"


def test_mode_override_wins(tmp_path):
    path = write_plugin_config(tmp_path, mode="no-crawl")
    settings = load_settings(path, repo_root=tmp_path, mode_override="inspect")
    assert settings.mode == "inspect"


def test_unknown_top_level_key_is_rejected(tmp_path):
    path = _mutated(tmp_path, lambda data: data.update({"unexpected": 1}))
    with pytest.raises(SettingsError, match="未知配置项"):
        load_settings(path, repo_root=tmp_path)


def test_unknown_nested_key_is_rejected(tmp_path):
    path = _mutated(tmp_path, lambda data: data["pi"].update({"parallelism": 3}))
    with pytest.raises(SettingsError, match="pi"):
        load_settings(path, repo_root=tmp_path)


def test_pi_requires_key_model_and_only_max_reasoning(tmp_path):
    path = _mutated(tmp_path, lambda data: data["pi"].update({"model": ""}))
    with pytest.raises(SettingsError, match="pi.model"):
        load_settings(path, repo_root=tmp_path)

    path = _mutated(tmp_path, lambda data: data["pi"].update({"api_key": ""}))
    with pytest.raises(SettingsError, match="pi.api_key"):
        load_settings(path, repo_root=tmp_path)

    path = _mutated(tmp_path, lambda data: data["pi"].update({"reasoning": "high"}))
    with pytest.raises(SettingsError, match="pi.reasoning"):
        load_settings(path, repo_root=tmp_path)


def test_search_requires_key_and_valid_url(tmp_path):
    path = _mutated(tmp_path, lambda data: data["search"].update({"api_key": ""}))
    with pytest.raises(SettingsError, match="search.api_key"):
        load_settings(path, repo_root=tmp_path)

    path = _mutated(
        tmp_path, lambda data: data["search"].update({"base_url": "ftp://x"})
    )
    with pytest.raises(SettingsError, match="search.base_url"):
        load_settings(path, repo_root=tmp_path)


def test_duplicate_creator_ids_are_rejected(tmp_path):
    creators = [
        {"id": "alpha", "name": "甲", "url": "https://www.zhihu.com/people/alpha"},
        {"id": "alpha", "name": "乙", "url": "https://www.zhihu.com/people/alpha"},
    ]
    path = write_plugin_config(tmp_path, creators=creators)
    with pytest.raises(SettingsError, match="重复 id"):
        load_settings(path, repo_root=tmp_path)


def test_duplicate_creator_names_are_rejected(tmp_path):
    creators = [
        {"id": "alpha", "name": "同名", "url": "https://www.zhihu.com/people/alpha"},
        {"id": "beta", "name": "同名", "url": "https://www.zhihu.com/people/beta"},
    ]
    path = write_plugin_config(tmp_path, creators=creators)
    with pytest.raises(SettingsError, match="重复 name"):
        load_settings(path, repo_root=tmp_path)


def test_creator_url_must_match_id(tmp_path):
    creators = [
        {"id": "alpha", "name": "甲", "url": "https://www.zhihu.com/people/beta"}
    ]
    path = write_plugin_config(tmp_path, creators=creators)
    with pytest.raises(SettingsError, match="url 与 id 不一致"):
        load_settings(path, repo_root=tmp_path)


def test_invalid_mode_and_login_type_are_rejected(tmp_path):
    path = _mutated(tmp_path, lambda data: data["run"].update({"mode": "auto"}))
    with pytest.raises(SettingsError, match="run.mode"):
        load_settings(path, repo_root=tmp_path)

    path = _mutated(tmp_path, lambda data: data["crawl"].update({"login_type": "sms"}))
    with pytest.raises(SettingsError, match="crawl.login_type"):
        load_settings(path, repo_root=tmp_path)


def test_search_max_results_is_bounded(tmp_path):
    path = _mutated(tmp_path, lambda data: data["search"].update({"max_results": 51}))
    with pytest.raises(SettingsError, match="max_results"):
        load_settings(path, repo_root=tmp_path)
