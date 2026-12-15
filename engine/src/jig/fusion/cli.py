"""`jig fusion-script`, `jig fusion-params` and `jig fusion-compare`."""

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
