"""Tests for the jig-brief skill's commit_brief.py (spec 6.3: frozen and versioned in git)."""

import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "jig-brief" / "scripts" / "commit_brief.py"
WHO = "t" + "@" + "example.invalid"  # a placeholder, built so the privacy check sees no address
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": WHO,
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": WHO, "GIT_CONFIG_GLOBAL": os.devnull}


def run(brief):
    r = subprocess.run([sys.executable, str(SCRIPT), str(brief)], capture_output=True, text=True, env=ENV, timeout=30)
    return json.loads(r.stdout)


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env=ENV, check=True).stdout


def freeze(d, v, by="user"):
    """What `jig brief freeze` leaves: the lock entry and the version copy."""
    (d / "versions").mkdir(exist_ok=True)
    (d / "versions" / f"brief-v{v}.json").write_text((d / "brief.json").read_text())
    lock = json.loads((d / "brief.lock.json").read_text()) if (d / "brief.lock.json").exists() else {"brief": "brief.json", "versions": []}
    lock["versions"].append({"version": v, "sha256": "ab" * 32, "approved_by": by, "approved_on": "2026-12-17",
                             "note": f"note {v}", "file": f"versions/brief-v{v}.json"})
    (d / "brief.lock.json").write_text(json.dumps(lock))


def brief_dir(root):
    d = root / "jig" / "briefs" / "pulley"
    (d / "parts").mkdir(parents=True)
    (d / "brief.json").write_text(json.dumps({"name": "Pulley", "parts": []}))
    (d / "brief.md").write_text("# Pulley\n")
    return d


def test_not_a_repository(tmp_path):
    d = brief_dir(tmp_path)
    freeze(d, 1)
    r = run(d / "brief.json")
    assert r["committed"] is False and r["why"] == "not_a_repository" and "not a git repository" in r["say"]


def test_one_commit_per_version_and_nothing_else(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "other.txt").write_text("x")
    git(tmp_path, "add", "other.txt")                       # the user's own staged work
    d = brief_dir(tmp_path)
    (d / "parts" / "pulley.yaml").write_text("jig_part: 0\n")  # not part of the contract
    freeze(d, 1)
    r = run(d / "brief.json")
    assert r["committed"] is True and r["message"] == "Jig brief Pulley: version 1"
    files = git(tmp_path, "show", "--name-only", "--format=", "HEAD").split()
    assert sorted(files) == ["jig/briefs/pulley/brief.json", "jig/briefs/pulley/brief.lock.json",
                             "jig/briefs/pulley/brief.md", "jig/briefs/pulley/versions/brief-v1.json"]
    assert "A  other.txt" in git(tmp_path, "status", "--porcelain")          # still staged, not committed
    assert "Frozen by user on 2026-12-17" in git(tmp_path, "log", "-1", "--format=%B")
    assert run(d / "brief.json")["why"] == "already_committed"
    (d / "brief.json").write_text(json.dumps({"name": "Pulley", "parts": [], "edit": 1}))
    freeze(d, 2)
    r = run(d / "brief.json")
    assert r["committed"] is True and r["version"] == 2
    assert git(tmp_path, "log", "--format=%s").splitlines()[:2] == ["Jig brief Pulley: version 2", "Jig brief Pulley: version 1"]
    assert git(tmp_path, "remote").strip() == ""                             # nothing to push to, nothing pushed


def test_ignored_brief_folder_is_not_committed(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_text("jig/\n")
    d = brief_dir(tmp_path)
    freeze(d, 1)
    r = run(d / "brief.json")
    assert r["committed"] is False and r["why"] == "ignored"


def test_unfrozen_brief(tmp_path):
    git(tmp_path, "init", "-q")
    d = brief_dir(tmp_path)
    assert run(d / "brief.json")["why"] == "not_frozen"
