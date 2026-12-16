"""Fail when a file in the repository holds a personal path, an email address or a private name.

The repository is public. This scans every file git tracks (text files only) for:

- home-folder paths: /Users/<name>/, /home/<name>/, C:\\Users\\<name>\\ (placeholders such as
  /Users/you or /home/runner are allowed);
- email addresses (example.com / example.org and GitHub's noreply addresses are allowed);
- private names: the Fusion hub and project names in the git-ignored jig-local.json at the repo
  root or above it (a worktree's main checkout), when it exists (so the check is strongest on a developer's machine), plus any words in
  the JIG_PRIVATE_WORDS environment variable (comma separated; for CI secrets).

    python scripts/check_private.py            # exit 1 and list file:line on any hit

Standard library only. To allow one line on purpose, end it with `# private-ok`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER_USERS = {"you", "your-name", "yourname", "name", "user", "username", "runner", "me",
                     "<you>", "<user>", "<name>", "example", "jig", "shared", "public", "..."}
HOME_RE = re.compile(r"(?:/Users/|/home/|[A-Za-z]:\\\\?Users\\\\?)([^/\\\s\"'`<>)]+)")  # private-ok
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
EMAIL_OK = re.compile(r"@(?:example\.(?:com|org|net)|users\.noreply\.github\.com|noreply\.github\.com)$"
                      r"|^git@github\.com$|^noreply@", re.IGNORECASE)
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".brep", ".step", ".stp", ".stl", ".3mf", ".npz",
               ".npy", ".whl", ".gz", ".zip", ".pdf", ".ico", ".lock"}
ALLOW_MARK = "private-ok"


def private_words() -> list[str]:
    words = [w.strip() for w in os.environ.get("JIG_PRIVATE_WORDS", "").split(",") if w.strip()]
    local = next((d / "jig-local.json" for d in [ROOT, *ROOT.parents]
                  if (d / "jig-local.json").is_file()), None)
    if local is not None:
        try:
            cfg = json.loads(local.read_text(encoding="utf-8"))
        except ValueError:
            cfg = {}

        def walk(v, key=""):
            if isinstance(v, dict):
                for k, x in v.items():
                    walk(x, k)
            elif isinstance(v, list):
                for x in v:
                    walk(x, key)
            elif isinstance(v, str) and any(t in key for t in ("hub", "project", "team")) \
                    and not key.endswith("_id") and len(v) >= 4:
                words.append(v)

        walk(cfg)
    # Generic folder names, and single lowercase words (a project called "practice" would match
    # ordinary English everywhere), are not checked: they say nothing on their own.
    return sorted({w for w in words if w.lower() not in {"parts", "test-robot", "export-checks"}
                   and not re.fullmatch(r"[a-z]+", w)})


def tracked_files() -> list[Path]:
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True,
                         check=True).stdout.decode("utf-8", "replace")
    return [ROOT / p for p in out.split("\0") if p]


def scan(files: list[Path], words: list[str]) -> list[str]:
    hits = []
    word_res = [(w, re.compile(re.escape(w), re.IGNORECASE)) for w in words]
    for f in files:
        if f.suffix.lower() in SKIP_SUFFIX or not f.is_file():
            continue
        data = f.read_bytes()
        if b"\0" in data[:4096]:
            continue
        text = data.decode("utf-8", "replace")
        rel = f.relative_to(ROOT).as_posix()
        for n, line in enumerate(text.splitlines(), 1):
            if ALLOW_MARK in line:
                continue
            for m in HOME_RE.finditer(line):
                user = m.group(1).rstrip(".,;:")
                if user.lower() not in PLACEHOLDER_USERS and not user.startswith(("<", "$", "{", "%", "[", "(", "*", "\\")):
                    hits.append(f"{rel}:{n}: home-folder path ({m.group(0)}...)")
            for m in EMAIL_RE.finditer(line):
                if not EMAIL_OK.search(m.group(0)):
                    hits.append(f"{rel}:{n}: email address")
            for w, rx in word_res:
                if rx.search(line):
                    hits.append(f"{rel}:{n}: private name from jig-local.json or JIG_PRIVATE_WORDS")
    return hits


def main() -> int:
    words = private_words()
    files = tracked_files()
    hits = scan(files, words)
    for h in hits:
        print(h)
    src = "jig-local.json and " if any((d / "jig-local.json").is_file()
                                       for d in [ROOT, *ROOT.parents]) else ""
    print(f"checked {len(files)} tracked files for home paths, emails and {len(words)} private "
          f"names ({src}JIG_PRIVATE_WORDS): {'FAIL, ' + str(len(hits)) + ' hits' if hits else 'clean'}")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
