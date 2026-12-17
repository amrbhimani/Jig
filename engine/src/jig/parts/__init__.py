"""Parts library: published dimensions of goBILDA and REV parts by part number (spec 6.1).

The data is ``data/library.json``. Every value names its source, a vendor page or drawing copied
from the ftc-parts skill's reference files (``plugin/skills/ftc-parts/references``). A dimension
with no source is left out. A few values add two sourced values (a motor's body length plus its
shaft); those say "derived" and name both.

Public API:

- ``lookup(text) -> Entry | None``: by part number, or a component name that contains one.
  ``Entry.listed`` is False when only the family matched (the exact part was not in a source).
- ``lookup_dict(text) -> dict``: the same as JSON, raising ``part_not_in_library``.
- ``check_component(component, entry, tol=None, shape_fn=None) -> dict``.
- ``check_snapshot(snapshot, holes=False, tol=None) -> dict``: status pass, mismatch or unknown
  per part-numbered component. A part number not in the library is an unknown, never a pass.
- ``audit_findings(snapshot, holes=False, tol=None) -> (findings, unknowns, checked)``: in the
  audit's finding and unknown shapes, check name "parts"; not yet wired into ``jig.audit``.
- ``DEFAULT_TOLERANCES``: size 0.5 mm, mass 15 %, bore pitch 0.3 mm.

CLI: ``jig parts lookup PART_NUMBER``, ``jig parts check SNAPSHOT [--holes]``.
"""

from jig.parts.check import audit_findings, check_component, check_snapshot, match_envelope
from jig.parts.library import (
    DEFAULT_TOLERANCES,
    Entry,
    load_library,
    lookup,
    lookup_dict,
    normalise,
)

__all__ = [
    "DEFAULT_TOLERANCES",
    "Entry",
    "audit_findings",
    "check_component",
    "check_snapshot",
    "load_library",
    "lookup",
    "lookup_dict",
    "match_envelope",
    "normalise",
]
