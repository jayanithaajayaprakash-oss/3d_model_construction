"""Compare two numerical runs using stable component and vertex IDs."""

import csv
import json


def compare(previous, out, current):
    if previous.parent != out.parent or not previous.is_dir():
        raise ValueError("Select a completed demo run ID from outputs/demo")

    def rows(folder):
        with (folder / "vertices_3D.csv").open(encoding="utf-8-sig") as handle:
            return {
                (r["element"], r["vertex"]): tuple(
                    float(r[k]) for k in ["X_m", "Y_m", "Z_m"]
                )
                for r in csv.DictReader(handle)
            }

    prior = json.loads((previous / "summary.json").read_text())
    if prior["result"] != "DEMO":
        raise ValueError("Prior demo incomplete")
    reasons = []
    if prior["sha256"] != current["sha256"]:
        reasons.append("Source bytes changed")
    for name in ["assumptions", "normalized"]:
        if (previous / (name + ".json")).read_bytes() != (
            out / (name + ".json")
        ).read_bytes():
            reasons.append(name + " changed")
    a, b = rows(previous), rows(out)
    with (out / "changes.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "element",
                "vertex",
                "status",
                "delta_x",
                "delta_y",
                "delta_z",
                "possible_causes",
            ]
        )
        for key in sorted(a.keys() | b.keys()):
            if a.get(key) == b.get(key):
                continue
            status = (
                "added" if key not in a else "removed" if key not in b else "changed"
            )
            delta = (
                [y - x for x, y in zip(a[key], b[key], strict=False)]
                if status == "changed"
                else [""] * 3
            )
            writer.writerow([*key, status, *delta, ", ".join(reasons) or "unexplained"])
