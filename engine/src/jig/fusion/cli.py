"""`jig fusion-script`, `jig fusion-params`, `jig fusion-compare` (parts) and the robot import:
`jig fusion-import-script`, `jig fusion-import-changes`, `jig fusion-candidates-script`."""

from __future__ import annotations

from pathlib import Path


def _script(args) -> dict:
    from jig.fusion.writer import write_script
    from jig.part.cli import parse_sets

    return write_script(args.part, args.output, overrides=parse_sets(args.set), folder=args.folder,
                        local_config=args.local_config, doc_name=args.doc_name)


def _params(args) -> dict:
    from jig.fusion.writer import write_params_script
    from jig.part.cli import parse_sets

    return write_params_script(args.part, args.output, parse_sets(args.set), doc_name=args.doc_name,
                               folder=args.folder, local_config=args.local_config)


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


def register(sub) -> None:
    p = sub.add_parser("fusion-script", help="write a Fusion script that makes the part with a real timeline")
    p.add_argument("part", help="part .yaml file")
    p.add_argument("-o", "--output", required=True, help="where to write the script (.py)")
    p.add_argument("--set", action="append", metavar="NAME=VALUE", help="override a parameter")
    p.add_argument("--folder", default="export-checks", choices=["parts", "export-checks"],
                   help="sandbox folder to save the new document in")
    p.add_argument("--doc-name", help="name of the new Fusion document")
    p.add_argument("--local-config", help="path to jig-local.json (default: found in a parent folder)")
    p.set_defaults(func=_script)

    p = sub.add_parser("fusion-params", help="write a Fusion script that changes user parameters in a made part")
    p.add_argument("part", help="part .yaml file the document was made from")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--set", action="append", required=True, metavar="NAME=VALUE")
    p.add_argument("--doc-name", required=True, help="the document the export made")
    p.add_argument("--folder", default="export-checks", choices=["parts", "export-checks"])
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
