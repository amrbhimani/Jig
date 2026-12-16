"""`jig mcp`: run the MCP server on stdio."""

from __future__ import annotations


def _mcp(args) -> None:
    from jig.mcp.server import serve

    serve(warm_up=not args.no_warm_up, max_features=args.max_features,
          max_snapshots=args.max_snapshots)


def register(sub) -> None:
    p = sub.add_parser("mcp", help="run the MCP server on stdio: every jig command as a tool, "
                       "with the geometry kernel and build cache kept loaded")
    p.add_argument("--no-warm-up", action="store_true",
                   help="do not load the geometry kernel at start-up (first call pays about 3 s)")
    p.add_argument("--max-features", type=int, default=None, metavar="N",
                   help="feature results kept in the build cache (default 256)")
    p.add_argument("--max-snapshots", type=int, default=None, metavar="N",
                   help="robot snapshots kept loaded (default 2)")
    p.set_defaults(func=_mcp)
