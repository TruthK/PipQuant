import json
from pathlib import Path

import pytest
from zhihu_intel.agent import AgentError, run_pi
from zhihu_intel.settings import PiSettings

SECTIONS = (
    "一、总体统计",
    "二、创作者逐人汇总",
    "三、主题分类与观点统计",
    "四、必要事实补充与信息缺口",
)
REPORT = "# 知乎财经创作者观点简报｜2026-11-23\n\n" + "\n\n".join(
    f"## {heading}\n\n内容。" for heading in SECTIONS
)


def _script(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "fake_pi.py"
    path.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys, time\n"
        f"DUMP = {str(tmp_path)!r}\n"
        "open(DUMP + '/args.json', 'w', encoding='utf-8').write(json.dumps(sys.argv[1:], ensure_ascii=False))\n"
        "open(DUMP + '/env.json', 'w', encoding='utf-8').write(json.dumps(dict(os.environ), ensure_ascii=False))\n"
        + body,
        encoding="utf-8",
    )
    path.chmod(0o755)
    return path


def _settings(script: Path, tmp_path: Path, timeout: float = 5) -> PiSettings:
    (tmp_path / "skills").mkdir(exist_ok=True)
    return PiSettings(
        command=str(script),
        api_key="secret-key",
        provider="deepseek",
        model="fake-model",
        reasoning="max",
        timeout_seconds=timeout,
        skills_dir=tmp_path / "skills",
    )


def _run(settings: PiSettings, tmp_path: Path):
    return run_pi(
        settings,
        repo_root=tmp_path,
        manifest_path=tmp_path / "manifest.json",
        contents_path=tmp_path / "contents.jsonl",
    )


def test_run_pi_builds_command_and_returns_report(tmp_path):
    script = _script(tmp_path, f"print({REPORT!r})\n")
    settings = _settings(script, tmp_path)

    report = _run(settings, tmp_path)

    assert report.strip() == REPORT.strip()
    args = json.loads((tmp_path / "args.json").read_text(encoding="utf-8"))
    assert "--print" in args
    assert "--no-session" in args
    assert "--approve" in args
    assert "--offline" in args
    assert "--no-context-files" in args
    assert "--no-skills" in args
    assert args[args.index("--provider") + 1] == "deepseek"
    assert args[args.index("--model") + 1] == "fake-model"
    assert args[args.index("--api-key") + 1] == "secret-key"
    assert args[args.index("--thinking") + 1] == "max"
    assert args[args.index("--skill") + 1] == str(tmp_path / "skills")
    assert "/skill:zhihu-intel" in args[-1]

    env = json.loads((tmp_path / "env.json").read_text(encoding="utf-8"))
    assert "DEEPSEEK_API_KEY" not in env
    assert set(env) == {"PATH", "HOME", "LANG", "LC_ALL"}


def test_run_pi_reports_nonzero_exit(tmp_path):
    script = _script(tmp_path, "sys.stderr.write('boom')\nsys.exit(3)\n")

    with pytest.raises(AgentError, match="退出码 3"):
        _run(_settings(script, tmp_path), tmp_path)


def test_run_pi_reports_timeout(tmp_path):
    script = _script(tmp_path, "time.sleep(2)\n")

    with pytest.raises(AgentError, match="超时"):
        _run(_settings(script, tmp_path, timeout=0.2), tmp_path)


def test_run_pi_rejects_extra_section(tmp_path):
    script = _script(tmp_path, f"print({REPORT!r} + '\\n## 五、风险提示\\n')\n")

    with pytest.raises(AgentError, match="简报标题"):
        _run(_settings(script, tmp_path), tmp_path)
