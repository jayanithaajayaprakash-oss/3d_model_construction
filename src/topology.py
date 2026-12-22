"""TOP-01..03. Indexed, closed, oriented solids in metres. Z is up."""

import math

import mapbox_earcut
import networkx as nx
import numpy as np
import trimesh
from shapely.geometry import LinearRing, Polygon

from units import number, xyz
from vertices import positive, rings
from workflows import require


def audit(vertices, faces, holes):
    v = np.asarray(vertices, float)
    t = np.asarray(faces)
    require(
        v.ndim == 2
        and v.shape[1] == 3
        and np.isfinite(v).all()
        and len(np.unique(v, axis=0)) == len(v),
        "Invalid or duplicate positions",
    )
    require(
        t.ndim == 2
        and t.shape[1] == 3
        and t.dtype.kind in "iu"
        and len(t) > 0
        and t.min() >= 0
        and t.max() < len(v)
        and len(np.unique(t)) == len(v),
        "Invalid indices",
    )
    m = trimesh.Trimesh(v, t, process=False)
    graph = nx.Graph()
    graph.add_nodes_from(range(len(v)))
    graph.add_edges_from(m.edges_unique.tolist())
    require(
        m.is_watertight
        and m.is_winding_consistent
        and m.is_volume
        and nx.is_connected(graph)
        and m.euler_number == 2 - 2 * holes
        and np.all(m.area_faces > 0)
        and np.all(m.unique_faces()),
        "Open, inverted, disconnected or degenerate solid",
    )
    return dict(
        vertices=len(v),
        triangles=len(t),
        triangle_edges=len(m.edges_unique),
        bounds_m=m.bounds.tolist(),
        volume_m3=float(m.volume),
        area_m2=float(m.area),
        watertight=True,
        outward=True,
        through_holes=holes,
    )


def finish(v, surfaces, holes):
    faces = [tri for group in surfaces for tri in group]
    edges = set()
    for group in surfaces:
        boundary = set()
        for a, b, c in group:
            for pair in ((a, b), (b, c), (c, a)):
                boundary.symmetric_difference_update([tuple(sorted(pair))])
        edges.update(boundary)
    stats = audit(v, faces, holes)
    stats.update(feature_edges=len(edges), surfaces=len(surfaces))
    return dict(
        vertices_m=v,
        triangles=faces,
        edges=[list(pair) for pair in sorted(edges)],
        surface_triangles=[len(group) for group in surfaces],
        stats=stats,
    )


def loft(sections):
    """Parallel XY sections, common vertex correspondence, positive axis scales.
    Affine scaling and translation keep all intermediate sections simple.
    """
    require(len(sections) >= 2, "Two sections required")
    v = []
    previous = None
    ends = None
    for section in sections:
        z = number(section["z"])
        require(previous is None or z > previous, "Sections must increase in Z")
        previous = z
        loops = rings(
            dict(
                shape="polygon",
                outer_m=section["outer_m"],
                holes_m=section.get("holes_m", []),
            )
        )
        xy = np.array([p for ring in loops for p in ring], dtype=np.float64)
        splits = np.cumsum([len(r) for r in loops], dtype=np.uint32)
        if ends is None:
            ends = splits
            first = xy
            n = len(xy)
            base = loops
        else:
            require(np.array_equal(ends, splits), "Ring correspondence mismatch")
            scale = np.ptp(xy, axis=0) / np.ptp(first, axis=0)
            require(
                np.all(scale > 0)
                and np.allclose(
                    xy - xy[0], (first - first[0]) * scale, rtol=1e-12, atol=1e-12
                ),
                "Twisted or unsupported profile change",
            )
        v.extend([[float(x), float(y), z] for x, y in xy])
    groups = []
    for k in (0, len(sections) - 1):
        pts = np.array([p[:2] for p in v[k * n : k * n + n]], dtype=np.float64)
        tris = mapbox_earcut.triangulate_float64(pts, ends).reshape(-1, 3).astype(int)
        a, b, c = pts[tris].transpose(1, 0, 2)
        ab, ac = b - a, c - a
        areas = (ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]) / 2
        section = sections[k]
        expected = Polygon(section["outer_m"], section.get("holes_m", [])).area
        require(
            np.all(areas > 0)
            and math.isclose(float(areas.sum()), expected, rel_tol=1e-10),
            "Triangulated cap area or winding mismatch",
        )
        groups.append(((tris if k else tris[:, ::-1]) + k * n).tolist())
    for k in range(len(sections) - 1):
        start = k * n
        for j, loop in enumerate(base):
            order = list(range(start, start + len(loop)))
            if LinearRing(loop).is_ccw != (j == 0):
                order.reverse()
            for a, b in zip(order, order[1:] + order[:1], strict=False):
                groups.append([[a, b, b + n], [a, b + n, a + n]])
            start += len(loop)
    return finish(v, groups, len(base) - 1)


def sweep(profile, path):
    """Translate a fixed XY profile along ordered, Z-monotone stations."""
    sections = []
    for point in path:
        x, y, z = xyz(point)

        def shift(loop, x=x, y=y):
            return [[a + x, b + y] for a, b in loop]

        sections.append(
            dict(
                z=z,
                outer_m=shift(profile["outer_m"]),
                holes_m=[shift(r) for r in profile.get("holes_m", [])],
            )
        )
    return loft(sections)


def cylinder(radius, length, error, inner=0):
    positive(radius)
    positive(length)
    require(
        0 <= number(inner) < radius and 0 < positive(error) < radius,
        "Invalid cylinder dimensions",
    )
    angle = 2 * math.asin(math.sqrt(error / (2 * radius)))
    require(angle > 0, "Resolution outside precision")
    n = max(3, math.ceil(math.pi / angle))
    loops = rings(
        dict(
            shape="cylinder",
            diameter_m=2 * radius,
            inner_diameter_m=2 * inner,
            segments=n,
        )
    )
    solid = sweep(
        dict(outer_m=loops[0], holes_m=loops[1:]), [[0, 0, 0], [0, 0, length]]
    )
    solid["stats"].update(
        segments=n, sagitta_m=2 * radius * math.sin(math.pi / (2 * n)) ** 2
    )
    return solid


def box(element):
    """Index the verified project vertices directly, ignoring centre and anchor points."""
    require(element["inputs"]["shape_data"]["shape"] == "box", "Expected box")
    pts = [p for p in element["points"] if p["kind"] == "vertex"]
    require(
        [p["id"] for p in pts] == [f"Z{k}.R0.V{i}" for k in range(2) for i in range(4)],
        "Box point order",
    )
    quads = [[3, 2, 1, 0], [4, 5, 6, 7]] + [
        [i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4] for i in range(4)
    ]
    s = finish(
        [p["project_m"] for p in pts],
        [[[a, b, c], [a, c, d]] for a, b, c, d in quads],
        0,
    )
    s["point_ids"] = [p["id"] for p in pts]
    return s
