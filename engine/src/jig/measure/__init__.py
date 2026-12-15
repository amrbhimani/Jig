"""Exact measurement of solids; every result is a plain dict with unit-suffixed keys.

Public API:
    load_shape(src, overrides=None)          shape from a shape, .brep, .step or part .yaml
    volume(shape)                            {volume_mm3}
    bounding_box(shape)                      {bbox_mm: {min, max, size}}
    counts(shape)                            {faces, edges, bodies}
    mass_properties(shape, density_g_cm3)    {volume_mm3, mass_g, com_mm, inertia_g_mm2}
    centre_of_mass(shape)                    {com_mm}
    holes(shape)                             round holes H1.. by centre: ends, axis, diameter_mm, depth, through
    min_distance(a, b)                       {distance_mm, point_a_mm, point_b_mm[, overlap]}
    point_inside(shape, point_mm)            {where: inside|outside|on_surface, inside}
    min_wall(shape)                          thinnest wall by inward normal rays (approximate)
    section(shape, origin_mm, normal)        area, centroid and second moments of a planar cut
    summary(shape, density_g_cm3=None)       volume, bbox, counts and mass or centre of mass
"""

from jig.measure.core import (
    bounding_box,
    centre_of_mass,
    counts,
    holes,
    load_shape,
    mass_properties,
    min_distance,
    min_wall,
    point_inside,
    section,
    summary,
    volume,
)

__all__ = [
    "bounding_box", "centre_of_mass", "counts", "holes", "load_shape", "mass_properties", "min_distance",
    "min_wall", "point_inside", "section", "summary", "volume",
]
