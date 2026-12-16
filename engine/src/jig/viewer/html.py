"""Write the viewer page: one self-contained HTML file (inline script, styles and data)."""

from __future__ import annotations

import time
from importlib import resources
from pathlib import Path

from jig.viewer.data import VERSION, encode


def _asset(name: str) -> str:
    return resources.files("jig.viewer").joinpath("assets", name).read_text(encoding="utf-8")


def page(meta: dict, raw: bytes) -> str:
    from xml.sax.saxutils import escape

    meta_json, data_b64 = encode(meta, raw)
    meta_json = meta_json.replace("</", "<\\/")  # never closes the script block
    html = _asset("viewer.html")
    for key, val in (("{{CSS}}", _asset("viewer.css")), ("{{JS}}", _asset("viewer.js")),
                     ("{{TITLE}}", escape(f"{meta.get('title', 'Jig')} - Jig viewer")),
                     ("{{VERSION}}", str(VERSION)), ("{{META}}", meta_json),
                     ("{{DATA}}", data_b64)):
        html = html.replace(key, val, 1)
    return html


def write(meta: dict, raw: bytes, out_path) -> dict:
    t0 = time.perf_counter()
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = page(meta, raw)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size, "data_bytes_raw": len(raw),
            "instances": len(meta["instances"]), "meshes": len(meta["meshes"]),
            "triangles": sum(m["triangles"] for m in meta["meshes"]),
            "write_s": time.perf_counter() - t0}
