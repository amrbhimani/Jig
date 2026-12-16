"""The parts library: published dimensions by part number (data/library.json).

An entry merges its family's dimensions with its own (its own win). A part number that matches a
family pattern but is not listed itself gets only the family's dimensions, and ``listed`` is
False: the vendor source was not read for that exact part.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources

from jig.core import JigError
from jig.snapshot.partnumbers import parse_part_number

DEFAULT_TOLERANCES = {"length_mm": 0.5, "mass_fraction": 0.15, "pitch_mm": 0.3}


@dataclass
class Entry:
    part_number: str
    vendor: str
    name: str
    kind: str | None
    listed: bool  # True: the part number itself is in a vendor source; False: family only
    family: str | None
    dims: dict = field(default_factory=dict)  # key -> {"value", "source", "note"?}
    envelope: list = field(default_factory=list)  # [{"dim", "axes"}]
    holes: dict | None = None

    def value(self, key: str):
        d = self.dims.get(key)
        return None if d is None else d["value"]

    def as_dict(self, sources: dict) -> dict:
        dims = {}
        for k, d in self.dims.items():
            src = sources.get(d["source"], {})
            dims[k] = {"value": d["value"], "source": src.get("title"), "url": src.get("url"),
                       "ref": src.get("ref"), **({"note": d["note"]} if d.get("note") else {})}
        return {"part_number": self.part_number, "vendor": self.vendor, "name": self.name,
                "kind": self.kind, "listed": self.listed, "family": self.family, "dims": dims,
                "envelope": [e["dim"] for e in self.envelope]}


@lru_cache(maxsize=1)
def load_library() -> dict:
    text = resources.files("jig.parts").joinpath("data", "library.json").read_text(encoding="utf-8")
    lib = json.loads(text)
    lib["_by_pn"] = {p["part_number"].upper(): p for p in lib["parts"]}
    lib["_patterns"] = [(fid, re.compile(f["match"], re.IGNORECASE)) for fid, f in lib["families"].items()]
    return lib


def normalise(text: str) -> str | None:
    """A part number from text: a bare SKU or a component name that contains one."""
    if not text or not text.strip():
        return None
    pn = parse_part_number(text.strip())
    return pn.sku.upper() if pn else None


def _family_for(lib: dict, pn: str) -> str | None:
    for fid, pat in lib["_patterns"]:
        if pat.match(pn):
            return fid
    return None


def lookup(text: str) -> Entry | None:
    """The library entry for a part number (or a name containing one), or None if unknown."""
    lib = load_library()
    pn = normalise(text)
    if pn is None:
        return None
    raw = lib["_by_pn"].get(pn)
    if raw is None and pn.startswith("REV-"):  # a pack suffix such as REV-41-1600-PK4
        base = "-".join(pn.split("-")[:3])
        raw = lib["_by_pn"].get(base)
        pn = base if raw else pn
    fid = (raw or {}).get("family") or _family_for(lib, pn)
    fam = lib["families"].get(fid) if fid else None
    if raw is None and fam is None:
        return None
    dims = {**((fam or {}).get("dims") or {}), **((raw or {}).get("dims") or {})}
    envelope = (raw or {}).get("envelope")
    if envelope is None:
        envelope = (fam or {}).get("envelope") or []
    return Entry(
        part_number=raw["part_number"] if raw else pn,
        vendor=(raw or {}).get("vendor") or fam["vendor"],
        name=(raw or {}).get("name") or fam["name"],
        kind=(raw or {}).get("kind") or (fam or {}).get("kind"),
        listed=raw is not None,
        family=fid,
        dims=dims,
        envelope=list(envelope),
        holes=(fam or {}).get("holes"),
    )


def lookup_dict(text: str) -> dict:
    entry = lookup(text)
    if entry is None:
        pn = normalise(text)
        if pn is None:
            raise JigError("no_part_number", f"no goBILDA or REV part number in {text!r}",
                           fix="give a part number such as 1120-0015-0384 or REV-41-1300")
        raise JigError("part_not_in_library", f"{pn} is not in the parts library",
                       part_number=pn, fix="measure the vendor's STEP model, or add the part with "
                       "its source to the ftc-parts skill and the library")
    return entry.as_dict(load_library()["sources"])
