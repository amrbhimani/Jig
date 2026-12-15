"""Per-feature cache: changing one fillet radius reruns only that fillet and what follows."""

import time
from pathlib import Path

from jig.part import Cache, build

BRACKET = Path(__file__).parents[2] / "examples" / "parts" / "motor-bracket.yaml"


def test_fillet_change_reruns_only_fillet_and_after():
    cache = Cache()
    first = build(BRACKET, cache=cache)
    assert not any(f.cached for f in first.features)
    again = build(BRACKET, cache=cache)
    assert all(f.cached for f in again.features)
    changed = build(BRACKET, {"corner_r": 3}, cache=cache)
    names = [f.name for f in changed.features]
    i = names.index("Corner fillets")
    assert all(f.cached for f in changed.features[:i])
    assert not any(f.cached for f in changed.features[i:])
    assert changed.features[-1].metrics["volume_mm3"] > first.features[-1].metrics["volume_mm3"]


def test_unrelated_parameter_keeps_earlier_features():
    cache = Cache()
    build(BRACKET, cache=cache)
    r = build(BRACKET, {"tab_h": 25}, cache=cache)
    cached = {f.name: f.cached for f in r.features}
    assert cached["Plate"] and cached["Hole grid"] and cached["Slots"]
    assert not cached["Tab"] and not cached["Tab mirror"] and not cached["Corner fillets"]


def test_warm_build_is_fast():
    cache = Cache()
    build(BRACKET, cache=cache)
    t = time.perf_counter()
    build(BRACKET, cache=cache)
    assert time.perf_counter() - t < 0.5
