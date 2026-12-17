"""Commit a frozen Jig brief version to git (spec 6.3: the brief is frozen and versioned in git).

    commit_brief.py <brief.json>

Run right after `jig brief freeze`. Commits the frozen contract (brief.json, brief.md,
brief.lock.json and versions/) in one commit whose message names the version, and nothing else:
other staged or changed files are left as they are. Never pushes. Prints one JSON line:

    {"committed": true, "version": 3, "commit": "<sha>", "message": "..."}
    {"committed": false, "version": 3, "why": "...", "say": "<one line for the user>"}

Standard library only.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)


def skip(version, why: str, say: str) -> int:
    print(json.dumps({"committed": False, "version": version, "why": why, "say": say}))
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(json.dumps({"committed": False, "why": "usage", "say": "usage: commit_brief.py <brief.json>"}))
        return 2
    brief = Path(argv[0]).resolve()
    d = brief.parent
    try:
        lock = json.loads((d / "brief.lock.json").read_text(encoding="utf-8"))
        last = lock["versions"][-1]
    except (OSError, ValueError, KeyError, IndexError):
        return skip(None, "not_frozen", "The brief has no brief.lock.json version yet: freeze it first; nothing committed.")
    v = last.get("version")
    if git(d, "rev-parse", "--show-toplevel").returncode != 0:
        return skip(v, "not_a_repository", f"Brief version {v} is frozen (brief.lock.json, versions/) but not committed: "
                                           "this project is not a git repository.")
    paths = [p for p in ("brief.json", "brief.md", "brief.lock.json", "versions") if (d / p).exists()]
    ignored = [p for p in paths if git(d, "check-ignore", "-q", p).returncode == 0]
    if ignored:
        return skip(v, "ignored", f"Brief version {v} is frozen but not committed: git ignores {', '.join(ignored)} here.")
    if not git(d, "status", "--porcelain", "--", *paths).stdout.strip():
        return skip(v, "already_committed", f"Brief version {v} is already committed; nothing to do.")
    try:
        name = json.loads(brief.read_text(encoding="utf-8")).get("name") or d.name
    except (OSError, ValueError):
        name = d.name
    subject = f"Jig brief {name}: version {v}"
    body = f"Frozen by {last.get('approved_by')} on {last.get('approved_on')}; sha256 {last.get('sha256')}."
    if last.get("note"):
        body += f"\n\n{last['note']}"
    add = git(d, "add", "--", *paths)
    if add.returncode != 0:
        return skip(v, "git_add_failed", f"Brief version {v} is frozen but not committed: git add said: {add.stderr.strip()[:200]}")
    # With paths, `git commit` takes only those paths: the user's other staged work stays staged, uncommitted.
    c = git(d, "commit", "-q", "-m", subject, "-m", body, "--", *paths)
    if c.returncode != 0:
        return skip(v, "git_commit_failed", f"Brief version {v} is frozen but not committed: git commit said: "
                                            f"{(c.stderr or c.stdout).strip()[:300]}")
    sha = git(d, "rev-parse", "--short", "HEAD").stdout.strip()
    print(json.dumps({"committed": True, "version": v, "commit": sha, "message": subject}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
