"""Jig safety hooks (spec section 7, ARCHITECTURE "Fusion rules").

Run by Claude Code with the hook's JSON on stdin:

    jig_guard.py fusion-pre    PreToolUse on any Fusion MCP execute/update/read call: every write
                               asks; a read asks once per document per session (spec 7)
    jig_guard.py fusion-post   PostToolUse on the same calls (releases the one-script lock and
                               remembers which documents the user let Jig read)
    jig_guard.py freeze        PreToolUse on brief_freeze (MCP) and Bash: approval needs a user "go"
    jig_guard.py files         PreToolUse on Write/Edit: approval records are never hand-edited,
                               subagents never edit a brief, and each builder writes only the
                               one part it owns (spec 6.4)
    jig_guard.py agent-stop    SubagentStop: a finished builder gives up the part it owned
    jig_guard.py web           PreToolUse on web tools (fetch, search, browser): while the project
                               holds a snapshot of a real robot, ask first (spec 7, team data
                               stays private)

Standard library only. A refusal prints a PreToolUse JSON decision ("deny" or "ask") with the
reason; no output means "no opinion" and Claude Code's normal permission rules apply.
Set JIG_HOOK_LOG to a file path to append every hook input (for rehearsals and debugging).
"""

from __future__ import annotations

import ast
import fcntl
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

LOCK_TTL_S = 90  # one Fusion MCP call times out after about 60 s
CLAIM_TTL_S = 2 * 3600  # a builder's claim on its part, if its SubagentStop never came

# A Fusion script "asserts the active document" when it calls one of these. The heuristic is
# textual: it proves the call is present, not that it runs first or checks the right name.
ASSERT_PATTERNS = [
    r"\bexpect_doc\s*\(",          # ftc-cad helpers (fcad.expect_doc)
    r"\bguard_write\s*\(",         # ftc-cad helpers (fcad.guard_write)
    r"\.guard\s*\(\s*\)",          # jig fusion-script / fusion-import-script runtimes
    r"#\s*jig:\s*asserts-active-document",  # marker for other generated scripts
]
# A read-only script that never touches the active document may skip the assertion when it is one
# of these (textual, like the rest): the jig fusion-candidates-script listing reads the hub's
# folders only, and opens nothing.
READ_ONLY_NO_DOC_PATTERNS = [
    r"\bJIG_CANDIDATES\b",                      # jig fusion-candidates-script
    r"#\s*jig:\s*no-active-document",           # marker for other generated read-only scripts
]
# Saving is allowed only from a script that also proves where it saves.
SAVE_GUARD_PATTERNS = [r"\bguard_write\s*\(", r"\bwork_folder\s*\(", r"\.guard\s*\(\s*\)"]
SAVE_PATTERNS = [r"\.saveAs\s*\(", r"\.save\s*\(", r"\.close\s*\(\s*True"]
FORBIDDEN = [
    (r"executeTextCommand", "uses Application.executeTextCommand, which no safety check covers"),
    (r"(?i)(data_?file|data_?folder|parent_?folder|df)\w*(\.\w+)*\.deleteMe\s*\(",
     "deletes a file or folder in the hub"),
    (r"\.moveToFolder\s*\(", "moves a file in the hub"),
    (r"(?i)\bdataFile\w*\.name\s*=(?!=)", "renames a file in the hub"),  # an assignment, not a comparison (==)
]
APPROVAL = re.compile(r"\b(go|go ahead|approved?|approve it|build it|yes|yep|do it|ship it)\b", re.I)


def out(decision: str, reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": decision,
                                             "permissionDecisionReason": "Jig safety: " + reason}}))


def describe(script: str) -> str:
    """The script's own first line about itself: its docstring's first line, else its first comment
    that is not a linter directive."""
    m = re.search(r'^\s*(?:#[^\n]*\n\s*)*(?:"""|\'\'\')\s*([^\n]+)', script)
    if m:
        return m.group(1).strip()
    for ln in script.splitlines():
        t = ln.strip()
        if t.startswith("#") and not re.match(r"#\s*(ruff|noqa|type:|pylint|flake8|-\*-)", t):
            return t.strip("# ").strip()
    return ""


def data_dir() -> Path:
    d = os.environ.get("CLAUDE_PLUGIN_DATA") or os.path.join(tempfile.gettempdir(), "jig-plugin")
    p = Path(d)
    p.mkdir(parents=True, exist_ok=True)
    return p


def find_team(cwd: str) -> dict:
    d = Path(cwd or ".").resolve()
    for p in [d, *d.parents]:
        f = p / "jig-team.json"
        if f.is_file():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return {}
    return {}


def in_subagent(h: dict) -> bool:
    return bool(h.get("agent_id") or h.get("agent_type"))


# ---------------------------------------------------------------- Fusion

def lock_path() -> Path:
    return data_dir() / "fusion.lock"


def take_lock(h: dict) -> str | None:
    """None when the lock is ours now; otherwise the reason it is held."""
    lp = lock_path()
    if lp.exists():
        try:
            held = json.loads(lp.read_text())
        except (OSError, ValueError):
            held = {}
        age = time.time() - float(held.get("t", 0))
        if age < LOCK_TTL_S and held.get("id") != h.get("tool_use_id"):
            return f"another Fusion call started {age:.0f} s ago is still running; Fusion runs one script at a time. Wait for it to finish."
    lp.write_text(json.dumps({"t": time.time(), "id": h.get("tool_use_id"), "session": h.get("session_id")}))
    return None


ACTIVE = "the active Fusion document (Jig cannot tell which from this call, so it asks every time)"


def read_target(h: dict) -> tuple[str | None, str] | None:
    """What a Fusion read reads: (key to remember the user's yes by, or None to ask every time;
    words for the question). None: the call reads no team data (API documentation)."""
    name = h.get("tool_name", "")
    ti = h.get("tool_input") or {}
    if name.endswith("electronics_read"):
        return None, "the active Fusion electronics document (asked every time)"
    if name.endswith("fusion_mcp_read"):
        q = ti.get("queryType")
        if q == "apiDocumentation":
            return None
        if q in ("projects", "document"):
            return "hub-lists", "the hub's project and document lists (names only)"
        if q == "licensing":
            return "licence", "your Fusion licence and account status"
        return None, ACTIVE
    script = ((ti.get("object") or {}).get("script")) or ""
    if re.search(r"\bJIG_CANDIDATES\b", script):
        return "hub-lists", "the team project's document list (names, versions, dates; no document is opened)"
    m = re.search(r"^PLAN = json\.loads\(('.*')\)\s*$", script, re.M)
    if m:
        try:
            plan = json.loads(ast.literal_eval(m.group(1)))
        except (ValueError, SyntaxError):
            plan = {}
        doc = plan.get("doc_name") or plan.get("copy_name")
        if doc:
            return f"doc:{doc}", f'the document "{doc}"'
    m = re.search(r"\bexpect_doc\s*\(\s*(?:name\s*=\s*)?['\"]([^'\"]+)['\"]", script)
    if m:
        return f"doc:{m.group(1)}", f'the document "{m.group(1)}"'
    return None, ACTIVE


def reads_file() -> Path:
    return data_dir() / "fusion-reads.json"


def read_approved(session: str | None, key: str) -> bool:
    try:
        return key in json.loads(reads_file().read_text(encoding="utf-8")).get(session or "", [])
    except (OSError, ValueError):
        return False


def remember_read(session: str | None, key: str) -> None:
    try:
        d = json.loads(reads_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    keys = d.setdefault(session or "", [])
    if key not in keys:
        keys.append(key)
    reads_file().write_text(json.dumps(d), encoding="utf-8")


def ask_read(h: dict) -> None:
    """Spec 7: ask before any Fusion read, once per document per session."""
    t = read_target(h)
    if t is None:
        return None
    key, words = t
    if key and read_approved(h.get("session_id"), key):
        return None
    once = " Your yes covers this document for the rest of the session." if key else ""
    return out("ask", f"a Fusion READ of {words}. Jig reads your team's CAD only with your OK.{once}")


def fusion_pre(h: dict) -> None:
    name = h.get("tool_name", "")
    ti = h.get("tool_input") or {}
    if in_subagent(h):
        return out("deny", "Fusion is driven only by the main conversation (the planner), one script at a time; subagents never call it.")
    if name.endswith("_read"):
        return ask_read(h)
    if name.endswith("fusion_mcp_update"):
        return out("ask", f"undo/redo ({ti.get('featureType')}) changes the ACTIVE Fusion document. Check which document is active first; never undo in the team's own files.")
    ft = ti.get("featureType")
    obj = ti.get("object") or {}
    if ft == "document":
        op = obj.get("operation")
        if op == "save":
            return out("ask", "saving the active Fusion document. Allowed only for a new Jig document in the team's work folder, after the user approved the build.")
        if op == "close" and obj.get("userConfirmedSaveAndClose"):
            return out("ask", "closing the active Fusion document WITH a save. Never save the team's own documents.")
        return None  # open, or close without saving: normal permission rules
    if ft != "script":
        return out("deny", f"Fusion featureType {ft!r} is not part of Jig's work (only scripts and document open/close/save are).")
    script = obj.get("script") or ""
    read_only = bool(obj.get("readOnly"))
    exempt = read_only and any(re.search(p, script) for p in READ_ONLY_NO_DOC_PATTERNS)
    if not exempt and not any(re.search(p, script) for p in ASSERT_PATTERNS):
        return out("deny", "every Fusion script must assert the active document first (fcad.expect_doc(...) or fcad.guard_write(...) from ftc-cad, or a script written by jig fusion-script / fusion-import-script). Add it and retry.")
    for pat, why in FORBIDDEN:
        if re.search(pat, script):
            return out("deny", f"the script {why}. Jig never does that.")
    saves = any(re.search(p, script) for p in SAVE_PATTERNS)
    if not read_only:
        if saves and not any(re.search(p, script) for p in SAVE_GUARD_PATTERNS):
            return out("deny", "the script saves a document without the work-folder guard (fcad.guard_write / fcad.work_folder, or a jig-generated script's guard).")
        team = find_team(h.get("cwd", ""))
        fz = team.get("fusion") or {}
        protected = [p for p in (fz.get("never_edit") or []) + (fz.get("robot_originals") or []) if p]
        hits = [p for p in protected if p in script]
        if hits and saves:
            return out("deny", f"the script names protected paths {hits} from jig-team.json (never_edit / robot_originals) and saves. Jig writes only new documents in the work folder.")
    held = take_lock(h)
    if held:
        return out("deny", held)
    if not read_only:
        return out("ask", f"a Fusion WRITE script ({'saves a document' if saves else 'does not save'}; asserts the active document). {describe(script)[:160]} Approve only if the user agreed to this write.")
    return ask_read(h)  # read-only script with an assertion: ask once per document


def is_read(h: dict) -> bool:
    ti = h.get("tool_input") or {}
    return h.get("tool_name", "").endswith("_read") or (
        ti.get("featureType") == "script" and bool((ti.get("object") or {}).get("readOnly")))


def fusion_post(h: dict) -> None:
    if is_read(h):
        t = read_target(h)
        if t and t[0]:
            remember_read(h.get("session_id"), t[0])  # it ran, so the user said yes (or rules allowed it)
    lp = lock_path()
    try:
        held = json.loads(lp.read_text())
    except (OSError, ValueError):
        return
    if held.get("id") in (None, h.get("tool_use_id")):
        lp.unlink(missing_ok=True)


# ---------------------------------------------------------------- brief approval

def last_user_text(transcript: str) -> str | None:
    try:
        lines = Path(transcript).read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for ln in reversed(lines):
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if e.get("type") != "user" or e.get("isMeta") or e.get("isSidechain"):
            continue
        c = (e.get("message") or {}).get("content")
        if isinstance(c, str):
            return c
        if isinstance(c, list):
            texts = [b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"]
            if texts and not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                return "\n".join(texts)
    return None


def freeze(h: dict) -> None:
    name = h.get("tool_name", "")
    ti = h.get("tool_input") or {}
    if name == "Bash":
        if not re.search(r"\bjig\b.*\bbrief\s+freeze\b", ti.get("command", "")):
            return None
    if in_subagent(h):
        return out("deny", "only the planner records the user's approval of a brief; a subagent may never freeze one.")
    text = last_user_text(h.get("transcript_path", ""))
    if text is None:
        return out("ask", "could not read the conversation to confirm the user said go. Freeze only if the user approved this exact brief.")
    if not APPROVAL.search(text):
        return out("deny", f"freezing records the USER's approval, and their last message does not approve anything ({text[:80]!r}). Show the plan and what changed, and wait for their go.")
    return None


# ---------------------------------------------------------------- files

def brief_part_ids(brief_dir: Path) -> dict[str, str]:
    """{file name: part id} for the parts of the brief in brief_dir ({} when there is none)."""
    try:
        b = json.loads((brief_dir / "brief.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {(pt.get("file") or f"{pt.get('id')}.yaml"): pt.get("id") for pt in b.get("parts") or [] if pt.get("id")}


def builder_target(p: Path) -> tuple[Path, str] | str:
    """(brief folder, part id) a builder's write belongs to, or the reason it belongs to none."""
    if p.parent.name == "parts" and (p.parent.parent / "brief.json").is_file():
        ids = brief_part_ids(p.parent.parent)
        return (p.parent.parent, ids[p.name]) if p.name in ids else \
            f"{p.name} is not a part file of this brief (its parts: {', '.join(sorted(ids.values()))}); a builder never adds a part"
    if p.parent.name == "reports" and p.parent.parent.name == "run" and (p.parent.parent.parent / "brief.json").is_file():
        ids = set(brief_part_ids(p.parent.parent.parent).values())
        m = re.fullmatch(r"builder-(.+)\.md", p.name)
        if m and m.group(1) in ids:
            return (p.parent.parent.parent, m.group(1))
        return f"a builder's report is run/reports/builder-<its part id>.md, not {p.name}"
    return "a builder writes only its own part file (<brief>/parts/<part id>.yaml) and its report (run/reports/builder-<part id>.md)"


def claims_file() -> Path:
    return data_dir() / "builder-claims.json"


def with_claims(fn):
    """Runs fn(claims) under an exclusive lock and saves what it leaves; returns fn's result."""
    with open(data_dir() / "builder-claims.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            claims = json.loads(claims_file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            claims = {}
        now = time.time()
        claims = {k: v for k, v in claims.items() if now - float(v.get("t", 0)) < CLAIM_TTL_S}
        result = fn(claims)
        claims_file().write_text(json.dumps(claims), encoding="utf-8")
        return result


def builder_write(h: dict, p: Path) -> None:
    """Spec 6.4: each builder owns one part. Its first write to a part file or a builder report claims
    that part; a second part, or a part another running builder owns, is refused."""
    t = builder_target(p)
    if isinstance(t, str):
        return out("deny", t + ".")
    brief_dir, part = t
    key = f"{brief_dir.resolve()}#{part}"
    me = f"{h.get('session_id')}/{h.get('agent_id')}"

    def decide(claims: dict) -> str | None:
        mine = claims.get(me)
        if mine and mine["part"] != key:
            return f"each builder owns one part, and yours is {mine['part'].rsplit('#', 1)[1]}: {part} belongs to its own builder. Report what you needed instead."
        if any(k != me and v["part"] == key for k, v in claims.items()):
            return f"{part} is being built by another builder; you may write only your own part."
        claims[me] = {"part": key, "t": time.time()}
        return None
    why = with_claims(decide)
    return out("deny", why) if why else None


def agent_stop(h: dict) -> None:
    me = f"{h.get('session_id')}/{h.get('agent_id')}"
    with_claims(lambda claims: claims.pop(me, None))


def files(h: dict) -> None:
    ti = h.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    p = Path(path)
    if p.name.endswith(".lock.json") or p.parent.name == "versions" and p.suffix == ".json":
        return out("deny", f"{p.name} is an approval record written by `jig brief freeze`; it is never edited by hand.")
    role = (h.get("agent_type") or "").split(":")[-1]
    if role in ("fit-checker", "physics-checker", "reviewer") and p.parent.name != "reports":
        return out("deny", f"the {role} only reports (run/reports/{role.split('-')[0]}.md); it never edits parts, the brief or engine output.")
    if in_subagent(h) and (p.name == "brief.json" or p.name == "brief.md" or re.fullmatch(r"brief.*\.json", p.name)):
        return out("deny", "the brief is the contract: builders and checkers never change it. A requirement that cannot be met stops the build and goes back to the planner.")
    if role == "builder":
        return builder_write(h, p)
    return None


# ---------------------------------------------------------------- web (team data stays private)

TEST_ROBOT_SOURCES = {"jig.testrobot"}
TEST_ROBOT_NAMES = {"jig-test-robot"}


def project_roots(cwd: str) -> list[Path]:
    """Folders holding jig-team.json or jig-local.json, from cwd upward."""
    d = Path(cwd or ".").resolve()
    return [p for p in [d, *d.parents] if (p / "jig-team.json").is_file() or (p / "jig-local.json").is_file()]


def real_robot_snapshots(cwd: str) -> list[str]:
    """Snapshots in the project that are not the synthetic Jig test robot: jig.snapshot from the
    team config and every robots/<name>/ (or robots/<name>/snapshot/) with a snapshot manifest."""
    found = []
    for root in project_roots(cwd):
        candidates = list(root.glob("robots/*/manifest.json")) + list(root.glob("robots/*/*/manifest.json"))
        try:
            snap = (json.loads((root / "jig-team.json").read_text(encoding="utf-8")).get("jig") or {}).get("snapshot")
        except (OSError, ValueError):
            snap = None
        if snap:
            candidates.append(root / snap / "manifest.json")
        for m in candidates:
            try:
                man = json.loads(m.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if man.get("format") != "jig-robot-snapshot":
                continue
            if man.get("source_application") in TEST_ROBOT_SOURCES or man.get("robot_name") in TEST_ROBOT_NAMES:
                continue
            rel = os.path.relpath(m.parent, root)
            if rel not in found:
                found.append(rel)
    return found


def web(h: dict) -> None:
    if in_subagent(h):
        return None  # Jig's own agents have no web tools; others follow normal permissions
    real = real_robot_snapshots(h.get("cwd", ""))
    if not real:
        return None
    return out("ask", f"this project holds a Jig snapshot of a real robot ({', '.join(real[:3])}). Team data stays private: "
                      "no part or document names, sizes, file contents or pictures of the robot may go into a web "
                      "request (URL, search words, form, page script). Approve only if this request carries none.")


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    raw = sys.stdin.read()
    log = os.environ.get("JIG_HOOK_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"mode": mode, "t": time.time(), "input": raw}) + "\n")
    try:
        h = json.loads(raw or "{}")
        {"fusion-pre": fusion_pre, "fusion-post": fusion_post, "freeze": freeze, "files": files,
         "agent-stop": agent_stop, "web": web}.get(mode, lambda _h: None)(h)
    except Exception as e:  # fail closed for Fusion, open (normal permissions) for the rest
        if mode == "fusion-pre":
            out("deny", f"the safety hook could not check this call ({type(e).__name__}: {e}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
