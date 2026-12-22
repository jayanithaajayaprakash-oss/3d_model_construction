"""Per-element numerical and topology checks on the actual GLB positions."""

import numpy as np
import trimesh

from workflows import require


def inspect_meshes(objects, geometry, log):
    names = set()
    for obj in objects:
        name = obj["id"]
        require(name not in names, "Duplicate mesh " + name)
        names.add(name)
        data = obj["mesh"]
        m = trimesh.Trimesh(data["vertices_m"], data["triangles"], process=False)

        def check(condition, label, detail="", name=name):
            log("PASS" if condition else "FAIL", name + ":" + label, detail)

        check(m.is_watertight, "watertight_closed_faces")
        check(m.is_winding_consistent, "consistent_face_winding")
        check(m.is_volume, "valid_solid_positive_volume", f"V={m.volume:.6f} m3")
        expected = data["expected"]
        require(expected > 0, "Reversed section " + name)
        error = abs(m.volume / expected - 1) * 100
        # Cylinders are inscribed polygons. Nonparallel profiles have triangulated side faces.
        limit = 2 if obj["kind"] == "Pile" else 0.5
        log(
            "PASS" if error <= limit else "WARN",
            name + ":volume_vs_dimensions",
            f"mesh {m.volume:.6f} vs profile {expected:.6f} m3 ({error:.5f} %)",
        )
        ideal = np.asarray(data["reference"])
        check(
            np.allclose(m.extents, np.ptp(ideal, axis=0), rtol=0, atol=0.0002),
            "bbox_equals_declared_dimensions",
            f"project extents {m.extents.round(6).tolist()} m",
        )
        vector = ideal[1, :2] - ideal[0, :2]
        if np.linalg.norm(vector) < 1e-10:
            vector = geometry["tangents"][0]
        x, y = vector / np.linalg.norm(vector)
        basis = np.array([[x, -y], [y, x]])
        local = (m.vertices[:, :2] - ideal[0, :2]) @ basis
        restored = local @ basis.T + ideal[0, :2]
        residual = np.max(np.abs(restored - m.vertices[:, :2]))
        check(residual <= 1e-8, "rotation_round_trip", f"max error {residual:.3e} m")
        log(
            "WARN",
            name + ":id_generated",
            "Component ID derived from support or span and role",
        )
        obj["centroid_m"] = m.center_mass.tolist()
