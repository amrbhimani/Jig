"""Runs the stages for a frozen brief and its parts, and reruns only what an edit reaches.

Run folder (stages exchange these files, never conversation):

    state.json            loops per check, token budget, the brief hash of the last run
    built/<part>.brep     the built parts (stage 1 writes, stages 2 and 3 read) + <part>.json
    checks/<check>.json   each check's fingerprint and last result (reused while unchanged)
    stage-<stage>.json    short: status, failures with their numbers, tightest margins, unknowns
    stage-<stage>.detail.json   every check's full result (stage-part, stage-fit, stage-physics);
                          a stage left out because an earlier one failed is status not_run + reason
    style-profile.json    the robot's style profile, keyed by snapshot
    summary.json          the run's outcome: status, next failure for the builder, reruns. It holds
                          every stage run on this frozen brief: a stage this call did not run keeps
                          its last result (marked from_loop) while its checks' inputs are unchanged;
                          a part stage met only by one-part calls is marked from_parts
    stage-part.<id>.json, stage-part.<id>.detail.json, summary.<id>.json
                          the same for a one-part call (`check --part`)

One call is one loop. A check that fails in two loops (with its part of the approved brief
unchanged) stops the pipeline: it goes back to the planner and the user (spec 6.4).
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from jig.core import JigError, round_floats
from jig.pipeline import moving
from jig.pipeline.brief import canonical, require_frozen
from jig.pipeline.impact import fingerprint, plan_checks, restate
from jig.pipeline.results import TIGHTEST, headline, stage_summary

STAGE_ORDER = ("part", "fit", "physics")
MAX_FAILED_LOOPS = 2


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(round_floats(obj, 6), indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _safe(cid: str) -> str:
    return cid.replace(":", "__").replace("/", "_")


def snapshot_id(snapshot_dir: str | Path | None) -> str | None:
    if snapshot_dir is None:
        return None
    root = Path(snapshot_dir)
    h = hashlib.sha256()
    # team.json: the marks (differs), named poses and field tags are part of what the fit stage checks
    for name in ("manifest.json", "structure.json", "motion.json", "team.json"):
        p = root / name
        if p.is_file():
            h.update(p.read_bytes())
    return h.hexdigest()


def _stage_status(results: list[dict]) -> str:
    st = {r["status"] for r in results}
    if "fail" in st:
        return "fail"
    if "unknown" in st or "borderline" in st:
        return "review" if "borderline" in st and "unknown" not in st else "unknown"
    return "pass"


def _before_after(cid: str, old: dict, new: dict) -> dict:
    """What a rerun changed for one check: status and its deciding number, before and after."""
    def side(r):
        h = headline(r) or {}
        out = {"status": r["status"]}
        for k in ("what", "value", "limit", "unit"):
            if k in h:
                out[k] = h[k]
        if r["status"] != "pass" and r.get("message"):
            out["message"] = r["message"]
        return out

    return {"id": cid, "before": side(old), "after": side(new)}


def _req_key(plan) -> str:
    """The check's contract: everything in the approved brief it depends on. An approved edit that
    reaches a check gives it fresh loops; the builder's own part-file changes do not."""
    return _sha(canonical(plan.deps).encode())


class Runner:
    def __init__(self, brief_path, parts_dir, *, run_dir, snapshot=None, workers: int = 4,
                 audit_deadline_s: float | None = None) -> None:
        self.brief_path = Path(brief_path)
        self.parts_dir = Path(parts_dir)
        self.run_dir = Path(run_dir)
        # a snapshot folder, or an already loaded snapshot (shared between runs to save the load)
        self._snap = snapshot if hasattr(snapshot, "occurrences") else None
        self.snapshot_dir = None if snapshot is None else (Path(snapshot.root) if self._snap is not None else Path(snapshot))
        self.workers = max(1, workers)
        self.audit_deadline_s = audit_deadline_s

    # ------------------------------------------------------------ helpers

    def _file_hashes(self, brief, only: set[str] | None = None) -> dict[str, str | None]:
        """sha256 of each part file (None when missing); with only, those parts' files and no others
        (a builder checking its own part never reads another builder's half-written file)."""
        out = {}
        for p in brief.parts:
            if only is not None and p.id not in only:
                continue
            f = self.parts_dir / p.filename
            out[p.id] = _sha(f.read_bytes()) if f.is_file() else None
        return out

    def snapshot(self):
        if self._snap is None:
            from jig.snapshot.loader import load

            self._snap = load(self.snapshot_dir)
        return self._snap

    def _build_all(self, brief, need: set[str], file_hashes) -> tuple[dict, dict, dict]:
        """Built shapes (part frame) for the parts in need; rebuild only what changed."""
        from jig.measure import load_shape
        from jig.part import Cache
        from jig.pipeline.partcheck import build_part

        bdir = self.run_dir / "built"
        bdir.mkdir(parents=True, exist_ok=True)
        shapes, results, errors, rebuilt = {}, {}, {}, []

        def key(p):
            return _sha(canonical({"file": file_hashes.get(p.id), "params": p.params, "name": p.filename}).encode())

        def one(p):
            meta = _read(bdir / f"{p.id}.json")
            k = key(p)
            cache = Cache()
            if meta and meta.get("key") == k and (bdir / f"{p.id}.brep").is_file() and meta.get("error") is None:
                # reuse the shape; a cheap rebuild of the result object is only needed by part checks
                return p.id, load_shape(bdir / f"{p.id}.brep"), None, None, False
            if meta and (bdir / f"{p.id}.brep").is_file():
                (bdir / "previous").mkdir(exist_ok=True)
                (bdir / f"{p.id}.brep").replace(bdir / "previous" / f"{p.id}.brep")
            try:
                if file_hashes.get(p.id) is None:
                    raise JigError("part_file_missing", f"part {p.id!r}: no file {p.filename!r} in the parts folder", part=p.id,
                                   fix=f"write the part file {p.filename!r}, or point --parts at the folder that holds it")
                br = build_part(p, self.parts_dir, cache)
                shape = br.shape() if br is not None else load_shape(self.parts_dir / p.filename)
            except JigError as e:
                _write(bdir / f"{p.id}.json", {"key": k, "error": {"code": e.code, "message": e.message}})
                return p.id, None, None, {"code": e.code, "message": e.message}, True
            from build123d import export_brep

            export_brep(shape, str(bdir / f"{p.id}.brep"))
            from jig import measure

            _write(bdir / f"{p.id}.json", {"key": k, "error": None, **measure.summary(shape)})
            return p.id, shape, br, None, True

        todo = [p for p in brief.parts if p.id in need]
        with ThreadPoolExecutor(self.workers) as ex:
            for pid, shape, br, err, did in ex.map(one, todo):
                if err:
                    errors[pid] = err
                else:
                    shapes[pid] = shape
                    if br is not None:
                        results[pid] = br
                if did and not err:
                    rebuilt.append(pid)
        self._rebuilt = sorted(rebuilt)
        return shapes, results, errors

    # ------------------------------------------------------------ the run

    def run(self, *, stages=STAGE_ORDER, tokens_used: int = 0, token_budget: int | None = None, stop_on_fail: bool = True,
            part: str | None = None) -> dict:
        """One `jig check` call. part: only the part stage's checks of that one part, reading only its
        file, written to stage-part.<id>.json and summary.<id>.json (the run's own stage-part.json and
        summary.json are left to whole-stage calls). Calls on one run folder take turns (a lock), so
        builders checking their own parts in parallel never read each other's half-written state."""
        self.run_dir.mkdir(parents=True, exist_ok=True)
        with _dir_lock(self.run_dir / ".lock"):
            return self._run(stages=stages, tokens_used=tokens_used, token_budget=token_budget, stop_on_fail=stop_on_fail,
                             part=part)

    def _run(self, *, stages, tokens_used, token_budget, stop_on_fail, part) -> dict:
        t0 = time.perf_counter()
        if int(tokens_used) < 0:
            raise JigError("bad_tokens", f"tokens_used is {tokens_used}; it is the tokens spent since the last run, so 0 or more",
                           value=tokens_used, fix="pass the tokens this loop spent (added to the run's total), never a negative number")
        if token_budget is not None and int(token_budget) <= 0:
            raise JigError("bad_tokens", f"token_budget is {token_budget}; it must be more than 0", value=token_budget,
                           fix="pass the whole run's budget in tokens, or leave it out")
        brief, _raw, approval = require_frozen(self.brief_path)
        if part is not None:
            if tuple(stages) != ("part",):
                raise JigError("bad_option", "--part checks one part's own requirements, which are the part stage's",
                               part=part, stages=list(stages), fix="pass --stage part with --part, or leave --part out")
            if part not in {p.id for p in brief.parts}:
                raise JigError("unknown_part", f"the brief has no part {part!r}", part=part,
                               fix=f"use one of {sorted(p.id for p in brief.parts)}")
        sfx = "" if part is None else f".{_safe(part)}"
        state = _read(self.run_dir / "state.json") or {"loop": 0, "tokens_used": 0, "token_budget": None, "checks": {}, "history": []}
        state["loop"] += 1
        state["tokens_used"] += int(tokens_used)
        if token_budget is not None:
            state["token_budget"] = int(token_budget)
        plans = plan_checks(brief)
        left_out = []
        if part is not None:
            mine = [c for c in plans if c.stage == "part" and part in c.parts]
            left_out = [c.id for c in mine if not set(c.geometry_of) <= {part}]  # they need another part built
            plans = [c for c in mine if c.id not in left_out]
        by_id = {c.id: c for c in plans}
        # loops restart for a check whose requirement changed (a new contract)
        for cid, c in by_id.items():
            rec = state["checks"].get(cid)
            if rec is not None and rec.get("req_key") != _req_key(c):
                state["checks"][cid] = {"failed_loops": 0, "req_key": _req_key(c)}
        state["brief_sha256"] = approval["sha256"]
        state["brief_version"] = approval["version"]
        summary: dict = {"brief": brief.name, "brief_version": approval["version"], "brief_sha256": approval["sha256"],
                         "loop": state["loop"], "tokens_used": state["tokens_used"], "tokens_added": int(tokens_used),
                         "token_budget": state["token_budget"]}
        if part is not None:
            summary["part"] = part
            if left_out:
                summary["left_out"] = left_out
        if state["token_budget"] is not None and state["tokens_used"] > state["token_budget"]:
            summary.update(status="over_budget", message=f"{state['tokens_used']} tokens used against a budget of {state['token_budget']}; stopped before loop {state['loop']}.")
            _write(self.run_dir / "state.json", state)
            _write(self.run_dir / f"summary{sfx}.json", summary)
            return summary
        stuck = sorted(cid for cid, rec in state["checks"].items() if cid in by_id and rec.get("failed_loops", 0) >= MAX_FAILED_LOOPS)
        if stuck:
            summary.update(status="stopped", back_to_planner=stuck,
                           message=f"{', '.join(stuck)} failed in {MAX_FAILED_LOOPS} loops; the planner must bring it to the user (change the brief or the plan).",
                           stopped_on=self._last_failures(stuck))
            state["loop"] -= 1
            _write(self.run_dir / "state.json", state)
            _write(self.run_dir / f"summary{sfx}.json", summary)
            return summary

        # the approved edit since the last run, restated value by value (its consequences in
        # numbers follow, from the checks it reran)
        # (a one-part call leaves it to the next whole-stage call)
        if part is None:
            last = _read(self.run_dir / "brief.last.json")
            if last is not None and last.get("sha256") != approval["sha256"]:
                summary["restated"] = restate(last["raw"], _raw)
            _write(self.run_dir / "brief.last.json", {"sha256": approval["sha256"], "raw": _raw})

        hashes = self._file_hashes(brief, None if part is None else {part})
        snap_id = snapshot_id(self.snapshot_dir)
        fps = {c.id: fingerprint(c, hashes, snap_id) for c in plans}
        cdir = self.run_dir / "checks"

        def cached(cid):
            rec = _read(cdir / f"{_safe(cid)}.json")
            if rec and rec.get("fingerprint") == fps[cid] and self._reusable(rec):
                return rec["result"]
            return None

        selected = [s for s in STAGE_ORDER if s in stages]
        todo = {c.id for c in plans if c.stage in selected and cached(c.id) is None}
        need_geom = set()
        for c in plans:
            if c.id in todo:
                need_geom |= set(c.geometry_of)
                if c.stage == "fit":  # the overlay places every placed part
                    need_geom |= {p.id for p in brief.parts if p.placement is not None}
        self._rebuilt = []
        shapes, build_results, build_errors = self._build_all(brief, need_geom, hashes) if need_geom else ({}, {}, {})
        # fit and physics checks read only the built geometry: a part-file change that leaves the
        # shape as it was (its material line, a comment) does not rerun them
        bdir = self.run_dir / "built"
        shape_hashes = {p.id: _sha((bdir / f"{p.id}.brep").read_bytes()) for p in brief.parts
                        if p.id not in build_errors and (bdir / f"{p.id}.brep").is_file()}
        sfps = {c.id: fingerprint(c, shape_hashes, snap_id) for c in plans
                if c.stage in ("fit", "physics") and all(pid in shape_hashes for pid in c.geometry_of)}
        same_shape = []
        for cid in sorted(todo):
            rec = _read(cdir / f"{_safe(cid)}.json")
            if cid in sfps and rec and rec.get("shape_fingerprint") == sfps[cid] and self._reusable(rec):
                rec["fingerprint"] = fps[cid]
                _write(cdir / f"{_safe(cid)}.json", rec)
                todo.discard(cid)
                same_shape.append(cid)
        executed, reused = [], []
        # {stage: (detail, short)} for every selected stage, not_run ones too (as _earlier_stages gives)
        this_call: dict[str, tuple[dict, dict]] = {}
        consequences: list[dict] = []
        blocked_by = None  # the failed stage that keeps the later ones from running
        for stage in STAGE_ORDER:
            if stage not in selected:
                continue
            sp = [c for c in plans if c.stage == stage]
            if blocked_by is not None:
                short = {"stage": stage, "status": "not_run", "reason": f"the {blocked_by} stage failed"}
                this_call[stage] = ({**short, "checks": []}, short)
                _write(self.run_dir / f"stage-{stage}{sfx}.json", short)
                _write(self.run_dir / f"stage-{stage}{sfx}.detail.json", this_call[stage][0])
                continue
            ts = time.perf_counter()
            results: dict[str, dict] = {}
            run_now = [c for c in sp if c.id in todo]
            for c in sp:
                if c.id not in todo:
                    results[c.id] = {**cached(c.id), "reused": True}
                    reused.append(c.id)
            if run_now:
                fresh = self._run_stage(stage, brief, run_now, shapes, build_results, build_errors)
                for c in run_now:
                    r = fresh[c.id]
                    prev = _read(cdir / f"{_safe(c.id)}.json")
                    if prev is not None:
                        consequences.append(_before_after(c.id, prev["result"], r))
                    rec = {"fingerprint": fps[c.id], "result": r}
                    if (r.get("measured") or {}).get("not_measured"):
                        rec["audit_deadline_s"] = self.audit_deadline_s  # reused only under the same deadline
                    if c.id in sfps:
                        rec["shape_fingerprint"] = sfps[c.id]
                    _write(cdir / f"{_safe(c.id)}.json", rec)
                    results[c.id] = {**r, "reused": False}
                    executed.append(c.id)
            ordered = [results[c.id] for c in sp]
            out = {"stage": stage, "status": _stage_status(ordered), "checks": ordered,
                   "counts": {s: sum(1 for r in ordered if r["status"] == s) for s in ("pass", "fail", "unknown", "borderline", "accepted")},
                   "rerun": [c.id for c in run_now], "time_s": time.perf_counter() - ts}
            if part is not None:
                out["part"] = part
            if stage == "physics":
                out["to_reviewer"] = [r["id"] for r in ordered if r.get("to_reviewer")]
            _write(self.run_dir / f"stage-{stage}{sfx}.detail.json", {**out, "brief_sha256": approval["sha256"], "loop": state["loop"]})
            short = stage_summary(stage, ordered, status=out["status"], counts=out["counts"], rerun=out["rerun"],
                                  time_s=out["time_s"], to_reviewer=out.get("to_reviewer"))
            this_call[stage] = (out, short)
            _write(self.run_dir / f"stage-{stage}{sfx}.json", short)
            if out["status"] == "fail" and stop_on_fail:
                blocked_by = stage
        # loops
        failed_now = []
        for st, _ in this_call.values():
            for r in st["checks"]:
                rec = state["checks"].setdefault(r["id"], {"failed_loops": 0, "req_key": _req_key(by_id[r["id"]])})
                rec["req_key"] = _req_key(by_id[r["id"]])
                rec["last_status"] = r["status"]
                if r["status"] == "fail":
                    rec["failed_loops"] += 1
                    failed_now.append(r)
        stuck = sorted(r["id"] for r in failed_now if state["checks"][r["id"]]["failed_loops"] >= MAX_FAILED_LOOPS)
        # stages this call did not run keep their last result while its inputs are unchanged
        # (a one-part call reports its own checks only)
        earlier = {} if part is not None else self._earlier_stages([s for s in STAGE_ORDER if s not in this_call], plans, cached,
                                                                    approval["sha256"])
        known = {**earlier, **this_call}
        stage_out = {s: known[s][0] for s in STAGE_ORDER if s in known}
        stage_short = {s: known[s][1] for s in stage_out}
        failed_all = failed_now + [r for s, (d, _) in earlier.items() for r in d["checks"] if r["status"] == "fail"]
        statuses = [st["status"] for st in stage_out.values()]
        if stuck:
            status = "stopped"
        elif "fail" in statuses:
            status = "fail"
        elif any(s in ("unknown", "review") for s in statuses):
            status = "review"
        else:
            status = "pass"
        tight = sorted((t | {"stage": s} for s, o in stage_short.items() for t in o.get("tightest", [])), key=lambda t: t["margin_ratio"])
        unknowns = list(dict.fromkeys(u for o in stage_short.values() for u in o.get("unknowns", [])))
        summary.update(
            status=status,
            stages={s: {"status": o["status"], **({"counts": o["counts"]} if "counts" in o else {}),
                        **({"reason": o["reason"]} if "reason" in o else {}),
                        **({"from_loop": o["loop"]} if s in earlier else {}),
                        **({"from_parts": o["from_parts"]} if s in earlier and o.get("from_parts") else {})}
                    for s, o in stage_out.items()},
            rerun=sorted(executed), reused=sorted(reused), rebuilt=self._rebuilt,
            failures=[{"id": r["id"], "stage": r["stage"], "message": r.get("message")} for r in failed_all],
            loops={cid: rec["failed_loops"] for cid, rec in sorted(state["checks"].items()) if rec.get("failed_loops")},
            time_s=time.perf_counter() - t0,
        )
        if consequences:
            summary["consequences"] = consequences
        if same_shape:
            summary["reused_same_shape"] = same_shape
        if tight:
            summary["tightest"] = tight[:TIGHTEST]
        if unknowns:
            summary["unknowns"] = unknowns
        not_passed = [{"id": r["id"], "stage": r["stage"], "status": r["status"], "message": r.get("message")}
                      for o in stage_out.values() for r in o["checks"] if r["status"] in ("unknown", "borderline")]
        if not_passed:
            summary["to_check"] = not_passed
        if failed_all:
            summary["next_failure"] = failed_all[0].get("message")
        if stuck:
            summary["back_to_planner"] = stuck
            summary["message"] = (f"{', '.join(stuck)} failed in {MAX_FAILED_LOOPS} loops; the planner must bring it to the user "
                                  "(change the brief or the plan).")
            summary["stopped_on"] = self._last_failures(stuck)
        accepted = [{"id": r["id"], "stage": r["stage"], "accepted": r.get("accepted", []), "message": r.get("message")}
                    for o in stage_out.values() for r in o["checks"] if r["status"] == "accepted"]
        if accepted:
            summary["accepted"] = accepted  # risks the user accepted, still present: the planner says so
        cut = [{"id": r["id"], "cut_off": r["cut_off"]} for r in stage_out.get("fit", {}).get("checks", []) if r.get("cut_off")]
        if cut:
            summary["audit_cut_off"] = cut  # the fit stage's audit stopped at its deadline for these checks
        for key in moving.KEYS:
            if stage_short.get("fit", {}).get(key):
                summary[key] = stage_short["fit"][key]
        if "to_reviewer" in stage_out.get("physics", {}):  # absent, not empty, when physics did not run
            summary["to_reviewer"] = stage_out["physics"]["to_reviewer"]
        state["history"].append({"loop": state["loop"], "brief_version": approval["version"], "status": status,
                                 "rerun": len(executed), "reused": len(reused), "failed": [r["id"] for r in failed_now],
                                 **({"part": part} if part is not None else {})})
        _write(self.run_dir / "state.json", state)
        _write(self.run_dir / f"summary{sfx}.json", summary)
        return summary

    def _reusable(self, rec: dict) -> bool:
        """A result the audit did not finish (measured.not_measured) is kept only for a call with the
        same audit deadline: a longer one may measure what this one could not."""
        if not ((rec.get("result") or {}).get("measured") or {}).get("not_measured"):
            return True
        return rec.get("audit_deadline_s") == self.audit_deadline_s

    def _earlier_stages(self, stages, plans, cached, brief_sha) -> dict[str, tuple[dict, dict]]:
        """{stage: (detail, short)} for each of these stages whose checks all ran in earlier calls on
        this frozen brief and are still current (same requirement, part files and snapshot). The
        results are the checks' current ones (run/checks/), so a later one-part call's result is
        never hidden behind an older whole-stage file; `loop` is the newest call that ran any of
        them. A part stage met only by one-part calls (stage-part.<id>.detail.json) carries
        from_parts: {part: loop}. A stage whose inputs changed since is left out."""
        out = {}
        for stage in stages:
            ids = [c.id for c in plans if c.stage == stage]
            if not ids or any(cached(cid) is None for cid in ids):
                continue
            sources = []  # (loop, part or None, ids in it)
            whole = _read(self.run_dir / f"stage-{stage}.detail.json")
            if whole and whole.get("brief_sha256") == brief_sha and whole.get("status") != "not_run":
                sources.append((whole.get("loop", 0), None, {r["id"] for r in whole["checks"]}))
            for f in sorted(self.run_dir.glob(f"stage-{stage}.*.detail.json")):
                d = _read(f)
                if d and d.get("brief_sha256") == brief_sha and d.get("status") != "not_run" and d.get("part"):
                    sources.append((d.get("loop", 0), d["part"], {r["id"] for r in d["checks"]}))
            newest = {}
            for cid in ids:
                having = [src for src in sources if cid in src[2]]
                if not having:
                    break
                newest[cid] = max(having, key=lambda src: src[0])
            else:
                ordered = [{**cached(cid), "reused": True} for cid in ids]
                counts = {k: sum(1 for r in ordered if r["status"] == k) for k in ("pass", "fail", "unknown", "borderline", "accepted")}
                detail = {"stage": stage, "status": _stage_status(ordered), "checks": ordered, "counts": counts,
                          "loop": max(src[0] for src in newest.values())}
                parts = {src[1]: src[0] for src in newest.values() if src[1] is not None}
                if parts:
                    detail["from_parts"] = dict(sorted(parts.items()))
                if stage == "physics":
                    detail["to_reviewer"] = [r["id"] for r in ordered if r.get("to_reviewer")]
                short = stage_summary(stage, ordered, status=detail["status"], counts=counts, rerun=[], time_s=0.0,
                                      to_reviewer=detail.get("to_reviewer"))
                out[stage] = (detail, short)
        return out

    def _last_failures(self, ids) -> list[dict]:
        """The last failing result of each check, with its numbers, for the planner."""
        out = []
        for cid in ids:
            rec = _read(self.run_dir / "checks" / f"{_safe(cid)}.json") or {}
            r = rec.get("result") or {}
            row = {"id": cid, "message": r.get("message")}
            h = headline(r)
            if h:
                row.update({k: h[k] for k in ("what", "value", "limit", "unit") if k in h})
            else:
                row.update(measured=r.get("measured"), limit=r.get("limit"))
            out.append(row)
        return out

    # ------------------------------------------------------------ stages

    def _run_stage(self, stage, brief, plans, shapes, build_results, build_errors) -> dict[str, dict]:
        out: dict[str, dict] = {}
        broken = []
        for c in plans:
            bad = [pid for pid in c.geometry_of if pid in build_errors]
            if bad:
                pid = bad[0]
                e = build_errors[pid]
                out[c.id] = {"id": c.id, "kind": c.kind, "stage": stage, "parts": c.parts, "status": "fail", "measured": {}, "limit": {},
                             "message": f"{c.id}: part {pid!r} did not build ({e['code']}): {e['message']}", "build_error": e}
                broken.append(c.id)
        plans = [c for c in plans if c.id not in broken]
        if not plans:
            return out
        if stage == "part":
            out.update(self._part_stage(brief, plans, shapes, build_results))
        elif stage == "fit":
            out.update(self._fit_stage(brief, plans, shapes))
        else:
            out.update(self._physics_stage(brief, plans, shapes, build_results))
        return out

    def _part_stage(self, brief, plans, shapes, build_results) -> dict:
        from jig.part import Cache, build
        from jig.pipeline.partcheck import PartContext, run_check

        by_part: dict[str, list] = {}
        for c in plans:
            by_part.setdefault(c.parts[0], []).append(c)

        def one(pid):
            p = brief.part(pid)
            path = self.parts_dir / p.filename
            br = build_results.get(pid)
            cache = Cache()
            if br is None and path.suffix.lower() in (".yaml", ".yml"):
                br = build(path, {k: str(v) for k, v in p.params.items()} or None, cache=cache)
            ctx = PartContext(brief, p, path, br, shapes[pid], cache)
            return {c.id: run_check(brief.requirement(c.id), ctx) for c in by_part[pid]}

        res: dict = {}
        with ThreadPoolExecutor(self.workers) as ex:
            for r in ex.map(one, sorted(by_part)):
                res.update(r)
        return res

    def _style_profile(self) -> dict:
        from jig.pipeline import style

        sid = snapshot_id(self.snapshot_dir)
        path = self.run_dir / "style-profile.json"
        rec = _read(path)
        if rec and rec.get("snapshot_id") == sid:
            return rec["profile"]
        prof = style.extract(self.snapshot())
        _write(path, {"snapshot_id": sid, "profile": prof})
        return json.loads(json.dumps(round_floats(prof, 6)))

    def _fit_stage(self, brief, plans, shapes) -> dict:
        from jig.pipeline import fit

        if self.snapshot_dir is None:
            return {c.id: {"id": c.id, "kind": c.kind, "stage": "fit", "parts": c.parts, "status": "unknown", "measured": {}, "limit": {},
                           "message": f"{c.id}: no robot snapshot was given, so the part cannot be placed and checked in the robot."} for c in plans}
        snap = self.snapshot()
        ov = fit.make_overlay(snap, brief, shapes)
        ctx = fit.FitContext(brief, ov, shapes, audit_deadline_s=self.audit_deadline_s)
        out = {}
        profile = None
        for c in plans:
            tc = time.perf_counter()
            try:
                if c.kind == "style":
                    profile = profile or self._style_profile()
                    out[c.id] = fit.check_style(brief.part(c.parts[0]), ctx, profile)
                elif c.kind == "shared_interface":
                    out[c.id] = fit.check_shared_interface(next(i for i in brief.interfaces if i.id == c.id), ctx)
                else:
                    r = brief.requirement(c.id)
                    fn = {"clearance": fit.check_clearance, "interface": fit.check_interface, "tool_access": fit.check_tool_access,
                          "keep_out": fit.check_keep_out_robot}[c.kind]
                    out[c.id] = fn(r, ctx)
                if c.kind in ("style", "interface"):  # what a part mounts to and touches; a clearance adds what it measured
                    marked = moving.differs_nearby(ctx, c.parts, interface=brief.requirement(c.id) if c.kind == "interface" else None)
                    if marked:
                        out[c.id]["differs_nearby"] = marked
            except JigError as e:
                out[c.id] = {"id": c.id, "kind": c.kind, "stage": "fit", "parts": c.parts, "status": "unknown", "measured": {}, "limit": {},
                             "message": f"{c.id}: could not check: {e.message}", "error": e.code}
            out[c.id]["time_s"] = time.perf_counter() - tc
        return out

    def _physics_stage(self, brief, plans, shapes, build_results=None) -> dict:
        from jig.pipeline.partcheck import effective_orientation
        from jig.pipeline.physics_map import run_load

        builds = dict(build_results or {})
        lock = threading.Lock()

        def build_of(part):
            """The part file's build (feature sizes for load_calc); rebuilt when the shape was reused."""
            with lock:
                if part.id not in builds:
                    path = self.parts_dir / part.filename
                    br = None
                    if path.suffix.lower() in (".yaml", ".yml"):
                        from jig.part import Cache, build

                        try:
                            br = build(path, {k: str(v) for k, v in part.params.items()} or None, cache=Cache())
                        except JigError:
                            br = None
                    builds[part.id] = br
                return builds[part.id]

        def one(c):
            r = brief.requirement(c.id)
            part = brief.part(r.part)
            orient, _ = effective_orientation(part, (build_results or {}).get(r.part))
            try:
                br = build_of(part) if r.kind == "load_calc" else None
                return c.id, run_load(r, part, brief, shapes[r.part], orientation=orient, build=br)
            except JigError as e:
                return c.id, {"id": c.id, "kind": c.kind, "stage": "physics", "parts": c.parts, "status": "unknown", "measured": {},
                              "message": f"{c.id}: could not compute: {e.message}", "to_reviewer": True}

        with ThreadPoolExecutor(self.workers) as ex:
            return dict(ex.map(one, plans))


def run(brief_path, parts_dir, *, run_dir, snapshot=None, stages=STAGE_ORDER, tokens_used: int = 0,
        token_budget: int | None = None, stop_on_fail: bool = True, workers: int = 4, part: str | None = None,
        audit_deadline_s: float | None = None) -> dict:
    """Run (or rerun) the pipeline for a frozen brief. Returns the summary (also in summary.json, or
    summary.<part>.json for a one-part call). audit_deadline_s: the fit stage's audit deadline, per
    clearance requirement (None: the audit's default)."""
    return Runner(brief_path, parts_dir, run_dir=run_dir, snapshot=snapshot, workers=workers,
                  audit_deadline_s=audit_deadline_s).run(
        stages=stages, tokens_used=tokens_used, token_budget=token_budget, stop_on_fail=stop_on_fail, part=part)


def summary_file(run_dir, part: str | None = None) -> Path:
    return Path(run_dir) / ("summary.json" if part is None else f"summary.{_safe(part)}.json")


@contextlib.contextmanager
def _dir_lock(path: Path):
    """An exclusive lock on a file, held for the block: calls on one run folder take turns."""
    with open(path, "a+b") as f:
        try:
            import fcntl
        except ImportError:  # Windows
            import msvcrt

            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    time.sleep(0.2)
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
