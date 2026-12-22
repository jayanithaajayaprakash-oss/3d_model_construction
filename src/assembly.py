"""Generate one ordered route in a local metric frame."""

import math

import numpy as np
from shapely.geometry import Polygon

import topology
from workflows import require


def assemble(model, cfg, log):
    supports = {s["id"]: s for s in model["supports"]}
    ids = list(supports)
    spans = model["spans"]
    section = model["sections"][0]
    en = np.array([[supports[k]["x_m"], supports[k]["y_m"]] for k in ids], float)
    xy = en - en[0]
    delta = np.diff(xy, axis=0)
    lengths = np.linalg.norm(delta, axis=1)
    require(np.all(lengths > 2 * cfg["dummy_cap_longitudinal_m"]), "Invalid span")
    directions = delta / lengths[:, None]
    tangents = np.vstack(
        (directions[0], directions[:-1] + directions[1:], directions[-1])
    )
    require(np.all(np.linalg.norm(tangents, axis=1) > 1e-6), "Reversing alignment")
    tangents /= np.linalg.norm(tangents, axis=1)[:, None]
    left = np.column_stack((-tangents[:, 1], tangents[:, 0]))
    distances = np.r_[0, np.cumsum(lengths)]

    width, road, slab, wear, barrier, depth = [
        section[k]
        for k in (
            "deck_width_m",
            "road_width_m",
            "slab_m",
            "wear_m",
            "barrier_m",
            "girder_depth_m",
        )
    ]
    slope = cfg["dummy_slope_sign"] * section["crossfall_pct"] / 100
    require(
        road + 2 * barrier <= width + 1e-8 and depth > 0.91,
        "Check roadway, barrier and girder dimensions",
    )
    seats = cfg["dummy_girder_centres_m"]
    count = section["girder_count"]
    limit = min(
        width / 2 - 1, min(r["cap_width_m"] for r in supports.values()) / 2 - 0.7
    )
    if count != len(seats) or max(map(abs, seats)) > limit:
        seats = np.linspace(-limit, limit, count).tolist() if count > 1 else [0]
        log("WARN", "girder_layout", f"Generated offsets {seats}")
    require(
        all(
            b - a >= cfg["dummy_flange_width_m"]
            for a, b in zip(seats, seats[1:], strict=False)
        ),
        "Overlapping girders",
    )
    top = cfg["dummy_local_cap_top_m"]
    levels = np.array(
        [
            r["cap_top_z_m"] if r["cap_top_z_m"] is not None else top
            for r in supports.values()
        ]
    )
    shifts = levels - levels[0]
    datum = levels[0] - top
    bearing = cfg["dummy_bearing_height_m"]
    base = top + supports[ids[1]]["pedestal_height_m"] + bearing
    if len(set(r["pedestal_height_m"] for r in supports.values())) > 1:
        log(
            "WARN",
            "pedestal_reference",
            "Uniform reference height from second support with transverse adjustments",
        )
    deck = base + depth
    asphalt = deck + slab + wear
    objects = []

    def frame(i, along=0):
        return xy[i] + along * tangents[i], left[i], shifts[i]

    def between(i, f):
        return (
            xy[i] + delta[i] * f,
            left[i] * (1 - f) + left[i + 1] * f,
            shifts[i] * (1 - f) + shifts[i + 1] * f,
        )

    def add(name, kind, color, mesh, expected):
        mesh["reference"] = mesh["vertices_m"]
        mesh["expected"] = expected
        mesh["vertices_m"] = np.asarray(mesh["vertices_m"], dtype=np.float32).tolist()
        objects.append(dict(id=name, kind=kind, color=[*color, 1.0], mesh=mesh))

    def profile(name, kind, color, start, end, outline):
        # Section axes are transverse and vertical. Loft along increasing station.
        solid = topology.sweep(dict(outer_m=outline), [[0, 0, 0], [0, 0, 1]])
        for v in solid["vertices_m"]:
            lateral, z, index = v
            centre, normal, dz = (start, end)[int(index)]
            v[:] = [*list(centre + normal * lateral), z + dz]
        polygon = Polygon(outline)
        chord = end[0] - start[0] + polygon.centroid.x * (end[1] - start[1])
        normal = (start[1] + end[1]) / 2
        expected = polygon.area * (chord[0] * normal[1] - chord[1] * normal[0])
        add(name, kind, color, solid, expected)

    def strip(name, kind, color, start, end, y0, y1, z0, z1, grade=0):
        require(y1 > y0 and z1 > z0, "Invalid strip " + name)
        profile(
            name,
            kind,
            color,
            start,
            end,
            [(y, z + y * grade) for y, z in [(y0, z0), (y1, z0), (y1, z1), (y0, z1)]],
        )

    concrete = [0.55, 0.59, 0.61]
    dark = [0.28, 0.34, 0.39]
    light = [0.73, 0.75, 0.74]
    for i, key in enumerate(ids):
        r = supports[key]
        w, footing_length = r["footing_length_m"], r["footing_width_m"]
        cap, centre, tip, arm, shaft, thickness = [
            r[k]
            for k in (
                "cap_width_m",
                "center_depth_m",
                "tip_depth_m",
                "cantilever_m",
                "shaft_width_m",
                "shaft_thickness_m",
            )
        ]
        bottom = -cfg["dummy_pile_cap_depth_m"]
        for j, (along, y) in enumerate(
            (a, y)
            for a in (-footing_length * 0.26, footing_length * 0.26)
            for y in (-w * 0.33, 0, w * 0.33)
        ):
            radius = cfg["dummy_pile_diameter_m"] / 2
            require(
                abs(y) + radius <= w / 2
                and abs(along) + radius <= footing_length / 2
                and w * 0.33 >= 2 * radius
                and footing_length * 0.52 >= 2 * radius,
                "Pile grid does not fit " + key,
            )
            pile = topology.cylinder(radius, cfg["dummy_pile_length_m"], 0.004)
            pile["vertices_m"] = (
                np.array(pile["vertices_m"])
                + np.r_[
                    frame(i, along)[0] + y * left[i],
                    shifts[i] + bottom - cfg["dummy_pile_length_m"],
                ]
            ).tolist()
            add(
                f"{key}_Pile_{j + 1}",
                "Pile",
                dark,
                pile,
                math.pi * radius**2 * cfg["dummy_pile_length_m"],
            )
        strip(
            key + "_PileCap",
            "PileCap",
            dark,
            frame(i, -footing_length / 2),
            frame(i, footing_length / 2),
            -w / 2,
            w / 2,
            bottom,
            0,
        )
        half = cfg["dummy_cap_longitudinal_m"] / 2
        if r["role"] == "abutment":
            profile(
                key + "_Abutment",
                "Abutment",
                concrete,
                frame(i, -half),
                frame(i, half),
                [
                    (-w / 2, 0),
                    (w / 2, 0),
                    (w / 2, top - 3),
                    (width / 2, top - 1),
                    (width / 2, top),
                    (-width / 2, top),
                    (-width / 2, top - 1),
                    (-w / 2, top - 3),
                ],
            )
        else:
            strip(
                key + "_Pier",
                "Pier",
                concrete,
                frame(i, -thickness / 2),
                frame(i, thickness / 2),
                -shaft / 2,
                shaft / 2,
                0,
                top - centre,
            )
            h = cap / 2
            profile(
                key + "_PierCap",
                "PierCap",
                light,
                frame(i, -half),
                frame(i, half),
                [
                    (-h, top - tip),
                    (-h + arm, top - centre),
                    (h - arm, top - centre),
                    (h, top - tip),
                    (h, top),
                    (-h, top),
                ],
            )

    def girder(y):
        a = cfg["dummy_flange_width_m"] / 2
        b = cfg["dummy_web_width_m"] / 2
        side = [
            (a * 0.72, 0),
            (a * 0.72, 0.25),
            (b, 0.48),
            (b, depth - 0.42),
            (a, depth - 0.18),
            (a, depth),
        ]
        return [
            (y + u, base + v + slope * (y + (u if v == depth else 0)))
            for u, v in side + [(-u, v) for u, v in reversed(side)]
        ]

    for i, r in enumerate(spans):
        key = r["id"]
        a, b = frame(i), frame(i + 1)
        inset = cfg["dummy_girder_end_inset_m"]
        for j, y in enumerate(seats, 1):
            gid = f"{key}_G{j}"
            profile(
                gid,
                "I-Girder",
                [0.41, 0.49, 0.54],
                frame(i, inset),
                frame(i + 1, -inset),
                girder(y),
            )
            for k, sign in [(i, 1), (i + 1, -1)]:
                offset = sign * r["bearing_offset_m"]
                size = cfg["dummy_pedestal_side_m"]
                require(
                    size / 2 <= abs(offset) <= half - size / 2
                    and abs(offset) - cfg["dummy_bearing_side_m"] / 2 >= inset,
                    "Seat outside cap or girder",
                )
                z = base + slope * y
                for kind, size, z0, z1, color in [
                    (
                        "Pedestal",
                        cfg["dummy_pedestal_side_m"],
                        top,
                        z - bearing,
                        concrete,
                    ),
                    (
                        "Bearing",
                        cfg["dummy_bearing_side_m"],
                        z - bearing,
                        z,
                        [0.035, 0.055, 0.068],
                    ),
                ]:
                    strip(
                        gid + "_" + ids[k] + "_" + kind,
                        kind,
                        color,
                        frame(k, offset - size / 2),
                        frame(k, offset + size / 2),
                        y - size / 2,
                        y + size / 2,
                        z0,
                        z1,
                    )
        strip(
            key + "_Deck",
            "Deck",
            light,
            a,
            b,
            -width / 2,
            width / 2,
            deck,
            deck + slab,
            slope,
        )
        strip(
            key + "_Pavement",
            "Pavement",
            [0.071, 0.085, 0.103],
            a,
            b,
            -road / 2,
            road / 2,
            deck + slab,
            asphalt,
            slope,
        )
        for sign in [-1, 1]:
            y = sign * width / 2
            h = cfg["dummy_barrier_height_m"]
            coords = [
                (0, 0),
                (barrier, 0),
                (barrier, 0.25),
                (0.27, 0.55),
                (0.20, h),
                (0, h),
            ]
            if sign > 0:
                coords.reverse()
            profile(
                f"{key}_Barrier_{sign}",
                "Barrier",
                light,
                a,
                b,
                [
                    (y - sign * u, deck + slab + slope * (y - sign * u) + v)
                    for u, v in coords
                ],
            )
            edge = sign * (road / 2 - 0.25)
            strip(
                f"{key}_Edge_{sign}",
                "EdgeLine",
                [0.97, 0.69, 0.08],
                a,
                b,
                edge - 0.075,
                edge + 0.075,
                asphalt,
                asphalt + 0.006,
                slope,
            )
        lanes = cfg["dummy_lane_count"]
        for lane in range(1, lanes):
            y = road * (lane / lanes - 0.5)
            for d in range(5):
                strip(
                    f"{key}_Mark_{lane}_{d}",
                    "LaneLine",
                    [0.98, 0.98, 0.97],
                    between(i, (d + 0.25) / 5),
                    between(i, (d + 0.75) / 5),
                    y - 0.075,
                    y + 0.075,
                    asphalt,
                    asphalt + 0.006,
                    slope,
                )

    return objects, dict(
        ids=ids,
        en=en,
        xy=xy,
        top=top,
        asphalt=asphalt,
        distances=distances,
        lengths=lengths,
        tangents=tangents,
        shifts=shifts,
        datum=datum,
    )
