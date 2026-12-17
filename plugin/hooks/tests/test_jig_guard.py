"""Tests for the Jig safety hooks. Run from the repo root:

    uv run --no-project --python 3.12 --with pytest pytest plugin/hooks/tests -q
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[1] / "jig_guard.py"
FUSION = "mcp__autodesk-fusion__fusion_mcp_execute"

GOOD_READ = """import sys, importlib
import fcad; importlib.reload(fcad)
def run(_context: str):
    fcad.expect_doc(robot_copy=True)
    print(fcad.doc_info())
"""
GOOD_WRITE = """# Pulley A - new document in the work folder
import fcad
def run(_context: str):
    fcad.guard_write(new_doc=True)
    folder = fcad.work_folder('parts')
    doc.saveAs('Pulley A', folder, '', '')
"""


def call(mode, payload, tmp_path, env_extra=None):
    env = {"CLAUDE_PLUGIN_DATA": str(tmp_path / "data"), "PATH": "/usr/bin:/bin"}
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, str(GUARD), mode], input=json.dumps(payload), capture_output=True,
                       text=True, env=env, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else None


def script(src, read_only=False, **extra):
    return {"tool_name": FUSION, "tool_use_id": extra.pop("tid", "t1"), "cwd": extra.pop("cwd", "/"),
            "tool_input": {"featureType": "script", "object": {"script": src, "readOnly": read_only}}, **extra}


def test_script_without_assertion_is_denied(tmp_path):
    d = call("fusion-pre", script("def run(_c):\n    pass\n", read_only=True), tmp_path)
    assert d["permissionDecision"] == "deny" and "assert the active document" in d["permissionDecisionReason"]


def test_read_only_with_assertion_has_no_opinion(tmp_path):
    assert call("fusion-pre", script(GOOD_READ, read_only=True), tmp_path) is None


def test_write_with_guard_asks(tmp_path):
    d = call("fusion-pre", script(GOOD_WRITE), tmp_path)
    assert d["permissionDecision"] == "ask" and "WRITE" in d["permissionDecisionReason"]


CANDIDATES = '# ruff: noqa\n"""Runs inside Autodesk Fusion, read-only. Lists the documents."""\ndef run(_c):\n    print("JIG_CANDIDATES {}")\n'
IMPORT_HIDDEN = ('# ruff: noqa\n"""Runs inside Autodesk Fusion, read-only except the hidden pass below."""\n'
                 "class R:\n    def guard(self):\n        pass\ndef run(_c):\n    R().guard()\n")


def test_candidate_listing_needs_no_document_only_when_read_only(tmp_path):
    assert call("fusion-pre", script(CANDIDATES, read_only=True), tmp_path) is None
    d = call("fusion-pre", script(CANDIDATES, read_only=False), tmp_path)
    assert d["permissionDecision"] == "deny"


MARKED = '# jig: no-active-document\n"""Runs inside Autodesk Fusion, read-only. Lists the hubs."""\ndef run(_c):\n    print("ok")\n'


def test_marker_comment_exempts_only_a_read_only_script(tmp_path):
    assert call("fusion-pre", script(MARKED, read_only=True), tmp_path) is None
    d = call("fusion-pre", script(MARKED, read_only=False), tmp_path)
    assert d["permissionDecision"] == "deny"


def test_write_reason_quotes_the_scripts_own_description(tmp_path):
    d = call("fusion-pre", script(IMPORT_HIDDEN), tmp_path)
    assert d["permissionDecision"] == "ask"
    assert "read-only except the hidden pass" in d["permissionDecisionReason"]
    assert "ruff" not in d["permissionDecisionReason"]


def test_save_without_folder_guard_is_denied(tmp_path):
    src = "def run(_c):\n    fcad.expect_doc()\n    doc.saveAs('x', f, '', '')\n"
    d = call("fusion-pre", script(src), tmp_path)
    assert d["permissionDecision"] == "deny" and "work-folder guard" in d["permissionDecisionReason"]


def test_protected_path_with_save_is_denied(tmp_path):
    team = tmp_path / "team"
    team.mkdir()
    (team / "jig-team.json").write_text(json.dumps({"fusion": {"never_edit": ["competition"], "robot_originals": ["competition/robot"]}}))
    src = GOOD_WRITE + "    fcad.find_file('competition/robot')\n"
    d = call("fusion-pre", script(src, cwd=str(team)), tmp_path)
    assert d["permissionDecision"] == "deny" and "protected paths" in d["permissionDecisionReason"]


@pytest.mark.parametrize("bad", ["app.executeTextCommand('x')", "dataFile.deleteMe()", "df.moveToFolder(f)",
                                 "d.dataFile.name = 'x'", "dataFile.name='x'"])
def test_forbidden_calls(tmp_path, bad):
    d = call("fusion-pre", script(GOOD_READ + "    " + bad + "\n", read_only=True), tmp_path)
    assert d["permissionDecision"] == "deny"


def test_one_script_at_a_time(tmp_path):
    assert call("fusion-pre", script(GOOD_READ, read_only=True, tid="a"), tmp_path) is None
    d = call("fusion-pre", script(GOOD_READ, read_only=True, tid="b"), tmp_path)
    assert d["permissionDecision"] == "deny" and "one script at a time" in d["permissionDecisionReason"]
    call("fusion-post", {"tool_name": FUSION, "tool_use_id": "a"}, tmp_path)
    assert call("fusion-pre", script(GOOD_READ, read_only=True, tid="b"), tmp_path) is None


def test_subagent_never_drives_fusion(tmp_path):
    d = call("fusion-pre", script(GOOD_READ, read_only=True, agent_id="x1", agent_type="jig:builder"), tmp_path)
    assert d["permissionDecision"] == "deny"


def test_save_and_other_features(tmp_path):
    d = call("fusion-pre", {"tool_name": FUSION, "tool_input": {"featureType": "document", "object": {"operation": "save"}}}, tmp_path)
    assert d["permissionDecision"] == "ask"
    d = call("fusion-pre", {"tool_name": FUSION, "tool_input": {"featureType": "purchase", "object": {}}}, tmp_path)
    assert d["permissionDecision"] == "deny"
    assert call("fusion-pre", {"tool_name": FUSION, "tool_input": {"featureType": "document", "object": {"operation": "open", "fileId": "x"}}}, tmp_path) is None
    d = call("fusion-pre", {"tool_name": "mcp__autodesk-fusion__fusion_mcp_update", "tool_input": {"featureType": "undo"}}, tmp_path)
    assert d["permissionDecision"] == "ask"


def transcript(tmp_path, text):
    p = tmp_path / "t.jsonl"
    rows = [{"type": "user", "message": {"content": "Our transfer jams."}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Plan..."}]}},
            {"type": "user", "message": {"content": text}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}]
    p.write_text("\n".join(json.dumps(r) for r in rows))
    return str(p)


def test_freeze_needs_go(tmp_path):
    h = {"tool_name": "mcp__plugin_jig_jig__brief_freeze", "tool_input": {"brief": "b.json", "by": "user"}}
    d = call("freeze", {**h, "transcript_path": transcript(tmp_path, "Why not belts on all three runs?")}, tmp_path)
    assert d["permissionDecision"] == "deny"
    assert call("freeze", {**h, "transcript_path": transcript(tmp_path, "OK. Go.")}, tmp_path) is None
    d = call("freeze", {**h, "agent_id": "a", "transcript_path": transcript(tmp_path, "OK. Go.")}, tmp_path)
    assert d["permissionDecision"] == "deny"


def test_freeze_via_bash(tmp_path):
    h = {"tool_name": "Bash", "tool_input": {"command": "jig brief freeze brief.json --by user"},
         "transcript_path": transcript(tmp_path, "looks good, but wait")}
    assert call("freeze", h, tmp_path)["permissionDecision"] == "deny"
    assert call("freeze", {**h, "tool_input": {"command": "jig brief validate brief.json"}}, tmp_path) is None


def test_files(tmp_path):
    d = call("files", {"tool_name": "Write", "tool_input": {"file_path": "/w/brief.lock.json"}}, tmp_path)
    assert d["permissionDecision"] == "deny"
    d = call("files", {"tool_name": "Edit", "tool_input": {"file_path": "/w/brief.json"}, "agent_id": "b", "agent_type": "jig:builder"}, tmp_path)
    assert d["permissionDecision"] == "deny"
    assert call("files", {"tool_name": "Edit", "tool_input": {"file_path": "/w/brief.json"}}, tmp_path) is None
    assert call("files", {"tool_name": "Write", "tool_input": {"file_path": "/w/parts/pulley-a.yaml"}, "agent_id": "b"}, tmp_path) is None


def test_checkers_write_only_reports(tmp_path):
    d = call("files", {"tool_name": "Write", "tool_input": {"file_path": "/w/parts/fin.yaml"}, "agent_id": "f", "agent_type": "jig:fit-checker"}, tmp_path)
    assert d["permissionDecision"] == "deny"
    assert call("files", {"tool_name": "Write", "tool_input": {"file_path": "/w/run/reports/fit.md"}, "agent_id": "f", "agent_type": "jig:fit-checker"}, tmp_path) is None


def test_comparing_a_file_name_is_not_a_rename(tmp_path):
    # jig fusion-script finds its own documents with `d.dataFile.name == plan['doc_name']`; a dry walk
    # of /jig:send-to-fusion found the rename rule refusing every script the engine writes.
    src = GOOD_WRITE + "    hits = [d for d in docs if d.dataFile.name == 'Pulley A']\n"
    d = call("fusion-pre", script(src), tmp_path)
    assert d["permissionDecision"] == "ask"


def two_part_brief(tmp_path):
    d = tmp_path / "brief"
    (d / "parts").mkdir(parents=True)
    (d / "run" / "reports").mkdir(parents=True)
    (d / "brief.json").write_text(json.dumps({"parts": [{"id": "plate"}, {"id": "bracket", "file": "bkt.yaml"}]}))
    return d


def builder(path, agent, tmp_path, session="s1"):
    h = {"tool_name": "Write", "tool_input": {"file_path": str(path)}, "agent_id": agent,
         "agent_type": "jig:builder", "session_id": session}
    return call("files", h, tmp_path)


def test_each_builder_owns_one_part(tmp_path):
    d = two_part_brief(tmp_path)
    assert builder(d / "parts" / "plate.yaml", "A", tmp_path) is None          # A claims plate
    assert builder(d / "parts" / "bkt.yaml", "B", tmp_path) is None            # B claims bracket
    assert builder(d / "run" / "reports" / "builder-plate.md", "A", tmp_path) is None
    r = builder(d / "parts" / "bkt.yaml", "A", tmp_path)                       # A may not touch B's part
    assert r["permissionDecision"] == "deny" and "yours is plate" in r["permissionDecisionReason"]
    r = builder(d / "run" / "reports" / "builder-bracket.md", "A", tmp_path)
    assert r["permissionDecision"] == "deny"


def test_a_part_with_a_running_builder_is_refused_to_a_second(tmp_path):
    d = two_part_brief(tmp_path)
    assert builder(d / "parts" / "plate.yaml", "A", tmp_path) is None
    r = builder(d / "parts" / "plate.yaml", "C", tmp_path)
    assert r["permissionDecision"] == "deny" and "another builder" in r["permissionDecisionReason"]
    # When A stops (SubagentStop), the next loop's builder may take the part over.
    call("agent-stop", {"hook_event_name": "SubagentStop", "agent_id": "A", "session_id": "s1"}, tmp_path)
    assert builder(d / "parts" / "plate.yaml", "C", tmp_path) is None


def test_builder_writes_nothing_else(tmp_path):
    d = two_part_brief(tmp_path)
    for path, words in [(d / "parts" / "helper.yaml", "never adds a part"),
                        (d / "run" / "reports" / "builder.md", "builder-<its part id>.md"),
                        (d / "run" / "summary.json", "writes only its own part file"),
                        (tmp_path / "elsewhere.yaml", "writes only its own part file")]:
        r = builder(path, "A", tmp_path)
        assert r["permissionDecision"] == "deny" and words in r["permissionDecisionReason"], path


def test_claims_are_per_session(tmp_path):
    d = two_part_brief(tmp_path)
    assert builder(d / "parts" / "plate.yaml", "A", tmp_path, session="s1") is None
    r = builder(d / "parts" / "plate.yaml", "A", tmp_path, session="s2")       # same agent id, other session
    assert r["permissionDecision"] == "deny"
