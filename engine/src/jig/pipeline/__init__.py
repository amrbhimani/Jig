"""Brief contract and verification pipeline (spec 6.3, 6.4, 6.5). Format reference for planners:
docs/brief-format.md; module notes: docs/modules/pipeline.md.

Public API (import from the submodules; nothing heavy is imported here):
- jig.pipeline.brief: Brief (pydantic model of brief.json), validate_data(raw) / load(path)
  raising JigError("brief_invalid", problems=[{where, problem, fix}]), stage_of(req),
  KIND_STAGE, content_hash(raw), freeze(path, approved_by, approved_on, note) (approval record
  in <brief>.lock.json, copy in versions/), require_frozen(path) (refuses an unapproved or
  changed brief), read_lock(path).
- jig.pipeline.impact: plan_checks(brief) -> [CheckPlan] (one per requirement, per shared
  interface, and style:<part>), diff_briefs(old_raw, new_raw) -> {changes, rerun, reuse,
  dropped, stages, rebuild_parts}, fingerprint(plan, file_hashes, snapshot_id).
- jig.pipeline.runner: run(brief_path, parts_dir, run_dir=, snapshot=, stages=,
  tokens_used=, token_budget=, stop_on_fail=, workers=) -> summary; the run folder holds a JSON
  file per stage; snapshot_id(dir); STAGE_ORDER; MAX_FAILED_LOOPS.
- jig.pipeline.partcheck: stage 1 checks (CHECKS by kind), build_part(part, parts_dir, cache).
- jig.pipeline.fit: stage 2 checks (clearance, keep_out robot, interface, shared interface,
  tool access, style), make_overlay(snap, brief, shapes).
- jig.pipeline.audit_adapter: run_audit(overlay, focus=, poses=, floor_mm=) -- the one place
  jig.audit.run is called (FIT_CHECKS).
- jig.pipeline.style: extract(snap) -> style profile, compare(profile, shape, ...) ->
  {differences, info}, round_holes(shape) (measure.holes without the
  through/blind tests).
- jig.pipeline.physics_map: run_load(req, part, brief, shape, build=) (stage 3), validate_load(req,
  part), hex_engagement(...), root_section(...), feature_size(build, feature, direction).
- jig.pipeline.present: present(run_dir, brief_path, snapshot=) -> picture set + summary
  (presentation.json).
- CLI (jig.pipeline.cli): jig brief validate|freeze|diff, jig check, jig style.
"""
