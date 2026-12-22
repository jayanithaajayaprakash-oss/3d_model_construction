"""COORD-04. Preserve ring sequence and holes. No topology or tessellated solids."""

from math import cos, sin, tau

from shapely.geometry import Polygon

from units import number
from workflows import require


def positive(v):
    require(number(v) > 0, "Nonpositive dimension")
    return v


def rings(s):
    kind = s["shape"]
    if kind in ("box", "rectangle", "rectangular_prism", "plate"):
        a, b = positive(s["length_m"]) / 2, positive(s["width_m"]) / 2
        return [[[-a, -b], [a, -b], [a, b], [-a, b]]]
    if kind in ("cylinder", "circle", "circular_section"):
        n = s["segments"]
        require(type(n) is int and 3 <= n <= 100000, "Invalid ring resolution")
        r = positive(s["diameter_m"]) / 2
        if "radius_m" in s:
            require(positive(s["radius_m"]) == r, "Radius conflict")
        radii = [r]
        if s.get("inner_diameter_m", 0) != 0:
            radii.append(positive(s["inner_diameter_m"]) / 2)
            require(radii[1] < r, "Invalid bore")
        return [
            [[radius * cos(tau * i / n), radius * sin(tau * i / n)] for i in range(n)]
            for radius in radii
        ]
    require(kind in ("polygon", "prism", "polygonal_profile"), "Unsupported shape")
    if kind == "prism":
        require(s["plane"] == "XY", "Only explicit XY profiles supported")
        s = s["profile"]
    loops = [s["outer_m"], *s.get("holes_m", [])]
    for loop in loops:
        require(
            len(loop) >= 3
            and all(len(p) == 2 and all(number(x) == x for x in p) for p in loop)
            and len(set(map(tuple, loop))) == len(loop),
            "Invalid open ring sequence",
        )
    poly = Polygon(loops[0], loops[1:])
    require(poly.is_valid and poly.area > 0, "Invalid polygon")
    return loops


def build(s):
    loops = rings(s)
    h = height(s)
    levels = [0, h] if h else [0]
    return {
        f"Z{k}.R{j}.V{i}": [x, y, z]
        for k, z in enumerate(levels)
        for j, ring in enumerate(loops)
        for i, (x, y) in enumerate(ring)
    }


def height(s):
    field = {
        "box": "height_m",
        "rectangular_prism": "height_m",
        "cylinder": "length_m",
        "plate": "thickness_m",
        "prism": "depth_m",
    }.get(s["shape"])
    if s["shape"] == "plate" and field not in s:
        return 0
    return positive(s[field]) if field else 0
