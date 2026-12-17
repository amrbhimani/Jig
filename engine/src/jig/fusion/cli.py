"""`jig fusion-script`, `jig fusion-params`, `jig fusion-compare` (parts) and the robot import:
`jig fusion-import-script`, `jig fusion-import-changes`, `jig fusion-candidates-script`; placing parts in a
robot copy: `jig fusion-copy-script`, `jig fusion-place-script`, `jig fusion-place-compare`, `jig fusion-place-verify`;
the export suite: `jig fusion-suite-scripts`, `jig fusion-suite-score`."""

from __future__ import annotations

from pathlib import Path


def _script(args) -> dict:
    from jig.fusion.writer import write_script
    from jig.part.cli import parse_sets

    return write_script(args.part, args.output, overrides=parse_sets(args.set), folder=args.folder,
                        local_config=args.local_config, team_config=args.team_config, doc_name=args.doc_name)


def _params(args) -> dict:
    from jig.fusion.writer import write_params_script
    from jig.part.cli import parse_sets

    return write_params_script(args.part, args.output, parse_sets(args.set), doc_name=args.doc_name,
                               folder=args.folder, local_config=args.local_config, team_config=args.team_config)


def _compare(args) -> dict:
    from jig.fusion.writer import compare, parse_output
    from jig.part import build
    from jig.part.cli import parse_sets

    report = parse_output(Path(args.report).read_text(encoding="utf-8"))
    return compare(build(args.part, parse_sets(args.set)), report)


def _robots_dir(local_config: str | None) -> Path:
    """The git-ignored robots/ folder next to jig-local.json: real-robot imports go only there."""
    from jig.fusion.writer import find_local_config

    cfg = Path(local_config) if local_config else find_local_config(Path.cwd())
    return cfg.resolve().parent / "robots"


def _import_script(args) -> dict:
    import re

    from jig.fusion.importer import write_import_script

    out = args.out
    if out is None:
        out = _robots_dir(args.local_config) / (re.sub(r"[^A-Za-z0-9._-]+", "-", args.doc_name).strip("-") or "robot")
    return write_import_script(args.output, out, args.doc_name, project=args.project, folder=args.folder,
                               previous=args.previous,
                               budget_s=args.budget_s, read_properties=args.read_properties, hidden_pass=args.hidden_pass,
                               hidden_parts=args.hidden_parts, mesh_deviation_mm=args.mesh_deviation_mm)


def _import_changes(args) -> dict:
    from jig.fusion.importer import changes

    return changes(args.previous, args.current)


def _candidates_script(args) -> dict:
    from jig.fusion.importer import write_candidates_script
    from jig.fusion.writer import find_local_config

    cfg = Path(args.local_config) if args.local_config else find_local_config(Path.cwd())
    out = args.out or (_robots_dir(str(cfg)) / "candidates.json")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    return write_candidates_script(args.output, out, local_config=cfg, budget_s=args.budget_s)


def _kv(items) -> dict:
    from jig.core import JigError

    out = {}
    for it in items or []:
        k, sep, v = it.partition("=")
        if not sep:
            raise JigError("bad_option", f"expected ID=DOCUMENT, got {it!r}")
        out[k.strip()] = v.strip()
    return out


def _copy_script(args) -> dict:
    from jig.fusion.place import write_copy_script

    return write_copy_script(args.output, source_name=args.source, copy_name=args.copy_name,
                             local_config=args.local_config, team_config=args.team_config)


def _place_script(args) -> dict:
    from jig.fusion.place import write_place_script

    parts = [p.strip() for p in args.parts.split(",")] if args.parts else None
    return write_place_script(args.brief, args.snapshot, args.output, copy_name=args.copy_name,
                              parts_folder=args.parts_folder, parts=parts,
                              documents=_kv(args.doc), mode=args.mode, source_up=args.source_up,
                              neighbour_mm=args.neighbour_mm, motion_step=args.motion_step, audit=not args.no_audit,
                              local_config=args.local_config, team_config=args.team_config)


def _place_compare(args) -> dict:
    import json

    from jig.fusion.place import compare, parse_output

    expect = json.loads(Path(args.expect).read_text(encoding="utf-8"))
    return compare(expect, parse_output(Path(args.report).read_text(encoding="utf-8")))


def _suite_scripts(args) -> dict:
    from jig.fusion.suite import write_suite

    return write_suite(args.out, sets=args.set, only=args.part, tag=args.tag, folder=args.folder,
                       local_config=args.local_config, team_config=args.team_config)


def _suite_score(args) -> dict:
    from jig.fusion.suite import markdown, score

    r = score(args.suite)
    if args.markdown:
        Path(args.markdown).write_text(markdown(r) + "\n", encoding="utf-8")
        r["markdown"] = args.markdown
    return r


def _place_verify(args) -> dict:
    import json

    from jig.fusion.place import verify_import

    return verify_import(json.loads(Path(args.expect).read_text(encoding="utf-8")), args.snapshot)


def register(sub) -> None:
    p = sub.add_parser("fusion-script", help="write a Fusion script that makes the part with a real timeline")
    p.add_argument("part", help="part .yaml file")
    p.add_argument("-o", "--output", required=True, help="where to write the script (.py)")
    p.add_argument("--set", action="append", metavar="NAME=VALUE", help="override a parameter")
    p.add_argument("--folder", help="work subfolder to save the new document in (from jig-team.json; in the "
                   "sandbox one of its folders; default export-checks in the sandbox, else the first subfolder)")
    p.add_argument("--doc-name", help="name of the new Fusion document")
    p.add_argument("--team-config", help="path to jig-team.json (default: found in a parent folder)")
    p.add_argument("--local-config", help="path to jig-local.json, which pins writes to the sandbox (default: found in a parent folder)")
    p.set_defaults(func=_script)

    p = sub.add_parser("fusion-params", help="write a Fusion script that changes user parameters in a made part")
    p.add_argument("part", help="part .yaml file the document was made from")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--set", action="append", required=True, metavar="NAME=VALUE")
    p.add_argument("--doc-name", required=True, help="the document the export made")
    p.add_argument("--folder", help="the work subfolder it is in")
    p.add_argument("--team-config")
    p.add_argument("--local-config")
    p.set_defaults(func=_params)

    p = sub.add_parser("fusion-compare", help="compare a Fusion self-check with the native build")
    p.add_argument("part", help="part .yaml file")
    p.add_argument("report", help="file holding the Fusion script's output")
    p.add_argument("--set", action="append", metavar="NAME=VALUE")
    p.set_defaults(func=_compare)

    p = sub.add_parser("fusion-import-script", help="write the Fusion script that imports the active robot document")
    p.add_argument("-o", "--output", required=True, help="where to write the script (.py)")
    p.add_argument("--doc-name", required=True, help="the robot document's name; the script refuses any other active document")
    p.add_argument("--out", help="import folder (default: robots/<doc name> next to jig-local.json, ignored by git)")
    p.add_argument("--project", help="also require the document to be in this project")
    p.add_argument("--folder", help="also require the document to be in this folder of its project, e.g. robot/assemblies "
                   "(documents in different folders can share a name)")
    p.add_argument("--previous", help="an earlier import of the same robot: unchanged parts are copied, not exported")
    p.add_argument("--budget-s", type=float, default=40.0, help="seconds of STEP export per run (default 40)")
    p.add_argument("--read-properties", action="store_true", help="also read part numbers and descriptions (about 1 s per part)")
    p.add_argument("--hidden-parts", choices=["mesh", "skip"], default="mesh",
                   help="hidden parts, which Fusion's STEP export leaves out: as triangle meshes (default, read-only) or left out")
    p.add_argument("--mesh-deviation-mm", type=float, default=0.02, help="how far a hidden part's mesh may lie from its surface")
    p.add_argument("--hidden-pass", action="store_true",
                   help="SANDBOX OR COPIES ONLY, never a team's own document: hidden parts exactly, by temporary copies; "
                        "not read-only, ends in a deliberate rollback error, never saves, leaves the document marked modified")
    p.add_argument("--local-config")
    p.set_defaults(func=_import_script)

    p = sub.add_parser("fusion-import-changes", help="what changed between two imports of the same robot")
    p.add_argument("previous")
    p.add_argument("current")
    p.set_defaults(func=_import_changes)

    p = sub.add_parser("fusion-candidates-script", help="write the read-only script that lists the team project's documents")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--out", help="JSON to write (default: robots/candidates.json next to jig-local.json)")
    p.add_argument("--budget-s", type=float, default=38.0, help="seconds per run (default 38; one MCP call times out at about 60)")
    p.add_argument("--local-config")
    p.set_defaults(func=_candidates_script)

    p = sub.add_parser("fusion-copy-script",
                       help="write the Fusion script that copies the robot into a named copy (sandbox only)")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--source", required=True, help="the robot document to copy (in the sandbox robot folder)")
    p.add_argument("--copy-name", required=True, help="name of the copy; must contain 'Jig copy'")
    p.add_argument("--team-config")
    p.add_argument("--local-config")
    p.set_defaults(func=_copy_script)

    p = sub.add_parser("fusion-place-script",
                       help="write the Fusion script that places a brief's parts in a robot copy, with its self-check")
    p.add_argument("brief", help="brief.json; its parts/ folder holds the part files")
    p.add_argument("--snapshot", required=True, help="snapshot of the robot copy (from `jig fusion-import-script`)")
    p.add_argument("-o", "--output", required=True, help="script to write; the expectation goes beside it (.expect.json)")
    p.add_argument("--copy-name", help="the robot copy document; the script refuses any other (sandbox: required, "
                   "must contain 'Jig copy'; team: default and only allowed value is jig-team.json's fusion.robot_copy)")
    p.add_argument("--parts-folder", default="parts", help="work subfolder holding the exported parts (default parts)")
    p.add_argument("--parts", help="comma-separated part ids (default: every placed part)")
    p.add_argument("--doc", action="append", metavar="ID=DOCUMENT",
                   help="the Fusion document a part was exported to (default: the name `jig fusion-script` gives it)")
    p.add_argument("--mode", default="place", choices=["place", "check"],
                   help="check: only the self-check on an already placed copy (rolled back, nothing saved)")
    p.add_argument("--source-up", help="Fusion's up axis when the snapshot does not record it (+y for the Jig test robot)")
    p.add_argument("--neighbour-mm", type=float, default=5.0, help="interference neighbours: within this distance (default 5)")
    p.add_argument("--motion-step", type=float, help="how far to move each mount's joint (default 90 deg or 10 mm)")
    p.add_argument("--no-audit", action="store_true", help="skip the jig.audit run on the same overlay")
    p.add_argument("--team-config")
    p.add_argument("--local-config")
    p.set_defaults(func=_place_script)

    p = sub.add_parser("fusion-place-compare", help="compare a placement run's output with its expectation")
    p.add_argument("expect", help="the .expect.json written beside the script")
    p.add_argument("report", help="file holding the Fusion script's output")
    p.set_defaults(func=_place_compare)

    p = sub.add_parser("fusion-place-verify", help="check a fresh import of the copy holds the placed parts where the brief put them")
    p.add_argument("expect")
    p.add_argument("--snapshot", required=True)
    p.set_defaults(func=_place_verify)

    p = sub.add_parser("fusion-suite-scripts",
                       help="write the export suite: every example, format-trial and brief part, with native expectations")
    p.add_argument("out", help="suite folder (scripts/, results/, suite.json)")
    p.add_argument("--set", action="append", choices=["examples", "format-trial", "briefs"], help="part sets (default all)")
    p.add_argument("--part", action="append", help="only these parts (id or file stem)")
    p.add_argument("--tag", help="ends every document name (default today's date), so runs do not collide")
    p.add_argument("--folder", help="subfolder for the documents (default the target's default)")
    p.add_argument("--team-config")
    p.add_argument("--local-config")
    p.set_defaults(func=_suite_scripts)

    p = sub.add_parser("fusion-suite-score", help="score an export suite's Fusion results against the native builds")
    p.add_argument("suite", help="the suite folder")
    p.add_argument("--markdown", help="also write the table here")
    p.set_defaults(func=_suite_score)
