import py_compile
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILLS = REPO_ROOT / "skills"
NAMES = {"zhihu-intel", "mediacrawler", "baostock", "akshare"}


def test_skill_frontmatter_and_references_exist():
    for name in NAMES:
        skill_dir = SKILLS / name
        text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        assert text.startswith("---\n")
        assert re.search(rf"^name:\s*{re.escape(name)}$", text, re.MULTILINE)
        assert re.search(r"^description:\s*\S", text, re.MULTILINE)
        for relative in re.findall(r"`(references/[^`]+\.md)`", text):
            assert (skill_dir / relative).is_file(), relative
        for relative in re.findall(r"`(scripts/[^`]+\.py)`", text):
            assert (skill_dir / relative).is_file(), relative


def test_skill_scripts_compile_and_do_not_read_environment(tmp_path):
    for index, path in enumerate(
        sorted((SKILLS / "zhihu-intel/scripts").glob("*.py"))
        + sorted((SKILLS / "baostock/scripts").glob("*.py"))
    ):
        py_compile.compile(
            str(path),
            cfile=str(tmp_path / f"{index}-{path.stem}.pyc"),
            doraise=True,
        )
        text = path.read_text(encoding="utf-8")
        assert "os.environ" not in text
        assert "getenv" not in text


def test_skills_readme_lists_all_skills():
    text = (SKILLS / "README.md").read_text(encoding="utf-8")

    for name in NAMES:
        assert f"`{name}`" in text
