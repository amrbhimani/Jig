"""`jig` command line. Each subpackage adds commands through its own `cli.py`.

A subpackage `jig.<name>` that has a module `jig.<name>.cli` with a function
`register(subparsers)` is picked up automatically; this file never needs editing.
Keep the top of every `cli.py` to standard-library imports (import the geometry
kernel inside the handler), so `jig --help` stays fast.

A handler is `func(args) -> dict | None`. The returned dict is printed as compact JSON.
Raise `jig.core.JigError` for expected failures. Anything else a handler raises (a file that
cannot be read, a bug) is still printed as a coded error with a `fix` (jig.errors.as_error); set
JIG_DEBUG=1 to get the original traceback instead.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import pkgutil
import sys

import jig
from jig.core import JigError, emit
from jig.errors import as_error, debug


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jig", description="Jig engine")
    parser.add_argument("--version", action="version", version=jig.__version__)
    sub = parser.add_subparsers(dest="command")
    for mod in sorted(pkgutil.iter_modules(jig.__path__), key=lambda m: m.name):
        if not mod.ispkg:
            continue
        name = f"jig.{mod.name}.cli"
        if importlib.util.find_spec(name) is None:
            continue
        module = importlib.import_module(name)
        register = getattr(module, "register", None)
        if register is not None:
            register(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 2
    try:
        result = func(args)
    except JigError as err:
        emit(as_error(err).to_dict())
        return 1
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as err:
        if debug():
            raise
        emit(as_error(err, command=getattr(args, "command", None)).to_dict())
        return 1
    if result is not None:
        emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
