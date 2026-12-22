"""PILOT-01. Binary glTF 2.0 writer and independent trimesh import checks."""

import io
import json
import struct

import numpy as np
import trimesh

from topology import audit
from workflows import require


def encode(objects):
    require(
        objects and len({x["id"] for x in objects}) == len(objects),
        "Duplicate or missing nodes",
    )
    g = dict(
        asset=dict(version="2.0", generator="Flyover synthetic pilot"),
        scene=0,
        scenes=[dict(name="Demo only", nodes=list(range(len(objects))))],
        nodes=[],
        meshes=[],
        materials=[],
        accessors=[],
        bufferViews=[],
    )
    binary = bytearray()

    def add(data, target, component, kind):
        idx = len(g["accessors"])
        g["bufferViews"].append(
            dict(
                buffer=0, byteOffset=len(binary), byteLength=data.nbytes, target=target
            )
        )
        binary.extend(data.tobytes())
        g["accessors"].append(
            dict(
                bufferView=idx,
                componentType=component,
                count=len(data),
                type=kind,
                min=data.min(axis=0).tolist(),
                max=data.max(axis=0).tolist(),
            )
        )
        return idx

    for idx, x in enumerate(objects):
        m = x["mesh"]
        name = x["id"]
        require(
            name and len(x["color"]) == 4 and all(0 <= c <= 1 for c in x["color"]),
            "Invalid display material",
        )
        v = np.asarray(m["vertices_m"], dtype="<f4")
        f = np.asarray(m["triangles"], dtype="<u4")
        audit(v, f, m["stats"]["through_holes"])
        # Proper rotation (x,y,z) -> (x,z,-y). No second transform on the node.
        pos = add(np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]), 34962, 5126, "VEC3")
        indices = add(f.reshape(-1, 1), 34963, 5125, "SCALAR")
        g["materials"].append(
            dict(
                name=x["kind"],
                pbrMetallicRoughness=dict(
                    baseColorFactor=x["color"], metallicFactor=0.0, roughnessFactor=0.86
                ),
            )
        )
        g["meshes"].append(
            dict(
                name=name,
                primitives=[
                    dict(
                        attributes=dict(POSITION=pos),
                        indices=indices,
                        material=idx,
                        mode=4,
                    )
                ],
            )
        )
        g["nodes"].append(
            dict(
                name=name,
                mesh=idx,
                extras=dict(component=x["kind"], unit="m", synthetic=True),
            )
        )
    g["buffers"] = [dict(byteLength=len(binary))]
    header = json.dumps(g, separators=(",", ":"), allow_nan=False).encode()
    header += b" " * (-len(header) % 4)
    return (
        struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(binary))
        + struct.pack("<I4s", len(header), b"JSON")
        + header
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


def verify(raw, objects):
    require(
        struct.unpack("<4sII", raw[:12]) == (b"glTF", 2, len(raw)),
        "Malformed GLB header",
    )
    scene = trimesh.load_scene(io.BytesIO(raw), file_type="glb", process=False)
    require(
        set(scene.graph.nodes_geometry) == {x["id"] for x in objects}
        and len(scene.geometry) == len(objects),
        "Node mismatch",
    )
    reports = {}
    for x in objects:
        matrix, key = scene.graph[x["id"]]
        mesh = scene.geometry[key]
        material = mesh.visual.material
        require(
            material.name == x["kind"]
            and np.allclose(
                material.baseColorFactor, np.array(x["color"]) * 255, atol=1
            ),
            "Material mismatch",
        )
        v = trimesh.transform_points(mesh.vertices, matrix)
        zup = np.column_stack([v[:, 0], -v[:, 2], v[:, 1]])
        source = x["mesh"]
        require(
            np.allclose(zup, source["vertices_m"], atol=1e-6, rtol=0)
            and np.array_equal(mesh.faces, source["triangles"]),
            "Geometry changed during export",
        )
        reports[x["id"]] = dict(
            material=material.name,
            **audit(zup, mesh.faces, source["stats"]["through_holes"]),
        )
    return reports
