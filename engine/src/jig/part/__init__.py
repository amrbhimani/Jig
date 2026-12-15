"""Part format v0: a YAML feature list, its schema, geometry rules, and the native builder.

Public API:
    load_part(path_or_text) -> PartFile      read and validate a part file (JigError on any problem)
    build(source, overrides=None, cache=None) -> BuildResult   native build, one feature at a time
    Cache()                                   per-feature result cache (keep one per process)
    BuildResult.shape()                       all bodies as one build123d shape
    BuildResult.summary()                     volume, bounding box, faces, bodies, timings as a dict
    BuildResult.features                      per feature: metrics, cache hit, Fusion plan data
"""

from jig.part.builder import BuildResult, Cache, build
from jig.part.schema import PartFile, load_part

__all__ = ["BuildResult", "Cache", "PartFile", "build", "load_part"]
