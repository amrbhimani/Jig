"""scripts/version.py: one version, and every engine pin moved and checked with it."""

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "version.py"
pytestmark = pytest.mark.skipif(not SCRIPT.exists(), reason="not a repository checkout")

OLD = "3ae1042c5e9cbd6b6e1dc898e85d5c50a94e92e4"
PIN = "git+https://github.com/amrbhimani/Jig@{}#subdirectory=engine"
UNPINNED = 'uv tool install "git+https://github.com/amrbhimani/Jig#subdirectory=engine"\n'


@pytest.fixture
def repo(tmp_path):
    """A small copy of the files the script reads, and the script loaded from inside it."""
    def put(rel, text):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    put("engine/pyproject.toml", '[project]\nname = "jig-cad"\nversion = "0.1.0"\n')
    put("engine/uv.lock", '[[package]]\nname = "jig-cad"\nversion = "0.1.0"\n')
    put("engine/src/jig/__init__.py", "from importlib.metadata import version\n")
    put("plugin/.claude-plugin/plugin.json", '{"name": "jig", "version": "0.1.0"}')
    put(".claude-plugin/marketplace.json", '{"plugins": [{"name": "jig", "version": "0.1.0"}]}')
    put("plugin/.mcp.json", '{"from": "${JIG_ENGINE_SOURCE:-' + PIN.format(OLD) + '}"}')
    put("plugin/skills/jig-planner/references/engine.md",
        'uvx --from "${JIG_ENGINE_SOURCE:-' + PIN.format(OLD) + '}" jig mcp\n')
    put("README.md", UNPINNED)
    put("docs/guide/getting-started.md", UNPINNED)
    put("CHANGELOG.md", f"## [0.2.0] - 2026-12-21\n\nWas {PIN.format(OLD)}\n\n## [0.1.0]\n")
    put("scripts/version.py", SCRIPT.read_text(encoding="utf-8"))
    (tmp_path / "docs/guide/picture.png").write_bytes(b"\x89PNG\xff\xfe")
    spec = importlib.util.spec_from_file_location("version_script", tmp_path / "scripts/version.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.put = put
    return module


def text(repo, rel):
    return (repo.ROOT / rel).read_text(encoding="utf-8")


def test_set_moves_every_pin_and_the_tag_check_then_passes(repo):
    repo.set_version("0.2.0")
    for rel in ("plugin/.mcp.json", "plugin/skills/jig-planner/references/engine.md"):
        assert PIN.format("v0.2.0") in text(repo, rel) and OLD not in text(repo, rel)
    assert text(repo, "README.md") == UNPINNED  # an install line on main stays on main
    assert OLD in text(repo, "CHANGELOG.md")  # a record of the past is left alone
    assert repo.check("v0.2.0") == []


def test_a_tagged_install_line_moves_and_is_checked(repo):
    repo.put("docs/guide/getting-started.md", PIN.format("v0.1.0"))
    repo.set_version("0.2.0")
    assert text(repo, "docs/guide/getting-started.md") == PIN.format("v0.2.0")
    repo.put("docs/guide/getting-started.md", PIN.format("v0.1.0"))
    [problem] = repo.check("v0.2.0")
    assert "docs/guide/getting-started.md" in problem and "v0.1.0" in problem


@pytest.mark.parametrize("rel", ["plugin/.mcp.json",
                                 "plugin/skills/jig-planner/references/engine.md"])
def test_the_tag_check_fails_when_a_pin_disagrees_or_is_missing(repo, rel):
    repo.set_version("0.2.0")
    repo.put(rel, PIN.format(OLD))
    [problem] = repo.check("v0.2.0")
    assert rel in problem and OLD in problem
    repo.put(rel, UNPINNED)
    [problem] = repo.check("v0.2.0")
    assert rel in problem and "no engine pin" in problem
    assert repo.check(None) == []  # between releases the pin may be a commit


def test_set_keeps_the_layout_of_the_json_files(repo):
    before = text(repo, ".claude-plugin/marketplace.json")
    repo.set_version("0.2.0")
    assert text(repo, ".claude-plugin/marketplace.json") == before.replace("0.1.0", "0.2.0")


@pytest.mark.parametrize("changelog", ["## [0.2.0] - not yet tagged\n", "## [0.1.0] - 2026-12-21\n"])
def test_the_tag_check_needs_a_dated_changelog_section(repo, changelog):
    repo.set_version("0.2.0")
    repo.put("CHANGELOG.md", changelog)
    [problem] = repo.check("v0.2.0")
    assert "CHANGELOG.md" in problem


def test_the_repository_agrees_with_itself():
    spec = importlib.util.spec_from_file_location("version_script_repo", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.check(None) == []
    # the plugin's own two; an install line may name the last release while they name a newer commit
    refs = {ref for path in module.PIN_REQUIRED for ref in module.pins()[path]}
    assert len(refs) == 1, f"engine pins disagree: {refs}"


def test_release_checks_the_tag_this_version_will_get(repo, capsys):
    repo.set_version("0.2.0")
    assert repo.main(["--release"]) == 0
    assert "tag v0.2.0" in capsys.readouterr().out
    repo.put("CHANGELOG.md", "## [0.2.0] - not yet tagged\n")
    assert repo.main(["--release"]) == 1


def test_the_release_workflow_publishes_only_from_a_tag():
    """It also runs on release-* branches, as a rehearsal: every job that can write or upload needs a tag."""
    text = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    jobs = re.split(r"(?m)^  (?=[\w-]+:$)", text.split("\njobs:\n")[1])
    publishing = [j for j in jobs if re.search(r": write|gh release|uv publish", j)]
    assert len(publishing) == 2
    for job in publishing:
        assert re.search(r"(?m)^    if: github\.ref_type == 'tag'( &&|$)", job), job.splitlines()[0]
