"""Coordinate tables and portable mesh payload."""

import csv

import tables


def write(out, model, objects, geometry, cfg):
    spans = model["spans"]
    ids, en, xy, top, asphalt, distances, lengths = [
        geometry[k]
        for k in ("ids", "en", "xy", "top", "asphalt", "distances", "lengths")
    ]

    def csvfile(name, header, rows):
        with (out / name).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header.split())
            writer.writerows(rows)

    # Write the exact float32 positions and triangle indices consumed by the GLB writer.
    shifts = geometry["shifts"]
    points = [
        (obj["id"], obj["kind"], j, *v)
        for obj in objects
        for j, v in enumerate(obj["mesh"]["vertices_m"])
    ]
    csvfile(
        "plan_2D.csv",
        "element type vertex X_m Y_m Easting_m Northing_m",
        ((k, t, j, x, y, x + en[0, 0], y + en[0, 1]) for k, t, j, x, y, z in points),
    )
    csvfile(
        "vertices_3D.csv",
        "element type vertex X_m Y_m Z_m datum_Z_m GLB_X_m GLB_Y_m GLB_Z_m",
        (
            (k, t, j, x, y, z, z + geometry["datum"], x, z, -y)
            for k, t, j, x, y, z in points
        ),
    )
    csvfile(
        "triangles.csv",
        "element face v0 v1 v2",
        (
            (o["id"], i, *f)
            for o in objects
            for i, f in enumerate(o["mesh"]["triangles"])
        ),
    )
    csvfile(
        "support_centres.csv",
        "support Easting_m Northing_m X_m Y_m cap_top_Z_m road_centre_Z_m cumulative_chord_m",
        (
            (key, *en[i], *xy[i], top + shifts[i], asphalt + shifts[i], distances[i])
            for i, key in enumerate(ids)
        ),
    )
    csvfile(
        "spans.csv",
        "span start end nominal_m chord_m",
        (
            (r["id"], r["start"], r["end"], r["nominal_m"], lengths[i])
            for i, r in enumerate(spans)
        ),
    )
    tables.write(out, cfg)


def csv_base(out, model):
    with (out / "source_positions.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.writer(f)
        writer.writerow(["id", "X_m", "Y_m", "cap_top_z_m"])
        for s in model["supports"]:
            writer.writerow([s["id"], s["x_m"], s["y_m"], s["cap_top_z_m"]])


def coordinate_payload(model, geometry, objects, summary):
    """Carry stable point identities and source links into the numerical handoff."""
    import hashlib
    from pathlib import Path

    origin = summary["origin"]
    sections = []
    for item in objects:
        name = item["id"]
        points = []
        for index, (x, y, z) in enumerate(item["mesh"]["vertices_m"]):
            points.append(
                {
                    "id": f"{name}/V{index}",
                    "order": index,
                    "project": [x, y, z],
                    "source_frame": [x + origin[0], y + origin[1], z + origin[2]],
                    "glb": [x, z, -y],
                }
            )
        sections.append(
            {
                "element": name,
                "kind": item["kind"],
                "derived": True,
                "points": points,
                "triangles": item["mesh"]["triangles"],
            }
        )
    return {
        "schema": "flyover-demo-1",
        "run": summary["run"],
        "units": "m",
        "origin": origin,
        "input_sha256": summary["sha256"],
        "route": model["route"],
        "frame": "local east/north/up",
        "datum": "unconfirmed",
        "crs": "unconfirmed",
        "alignment": "support chords",
        "method": "bisector transverse axes and translated section profiles",
        "tangents": geometry["tangents"].tolist(),
        "algorithm_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.glob("*.py"))
        },
        "parameters": "normalized.json",
        "defaults": "assumptions.json",
        "elements": sections,
    }
