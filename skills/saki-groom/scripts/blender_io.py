"""Blender 5.3 background bridge. Build in an empty process or read one mesh without saving."""

import struct
import sys
from pathlib import Path

import bpy
import numpy as np


def export_lock(name, group, output):
    ob = bpy.data.objects.get(name)
    if not ob or ob.type != "MESH" or group not in ob.vertex_groups:
        raise ValueError("需要指定原始网格与从根到尖递增的顶点组")
    mesh = ob.data
    mesh.calc_loop_triangles()
    vg = ob.vertex_groups[group]
    if not mesh.uv_layers.active:
        raise ValueError("指定一个活动 UV 层。它只会用来采样发根 UV。")
    uv = mesh.uv_layers.active.data
    # Split UV seams here. The section builder joins geometry at coincident edges.
    mm = 1000.0 * bpy.context.scene.unit_settings.scale_length
    pts, coords, field, indices = [], [], [], []
    for tri in mesh.loop_triangles:
        face = []
        for corner in tri.loops:
            v = mesh.vertices[mesh.loops[corner].vertex_index]
            w = next((g.weight for g in v.groups if g.group == vg.index), 0.0)
            face.append(len(pts))
            pts.append(tuple((ob.matrix_world @ v.co) * mm))
            coords.append(tuple(uv[corner].uv))
            field.append(w)
        indices.append(face)
    if not field or max(field) - min(field) < 1.0e-6:
        raise ValueError("没有根尖权重变化")
    with Path(output).open("xb") as f:
        np.savez_compressed(
            f,
            p_mm=np.asarray(pts),
            uv=np.asarray(coords),
            flow=np.asarray(field),
            f=np.asarray(indices, dtype=np.int32),
        )
    print("SAKI_LOCK_OK", len(indices), "triangles", min(field), max(field))


def read_payload(file):
    magic, blocks = struct.unpack("<ii", file.read(8))
    if magic != 20261229 or not 2 <= blocks <= 16 or blocks % 2:
        raise ValueError("Invalid paired groom file")
    for i in range(blocks):
        group, guide, n, k = struct.unpack("<4i", file.read(16))
        if (group, guide) != divmod(i, 2) or not (
            n > 0 and 3 <= k <= 255 and n * k <= 10000000
        ):
            raise ValueError("Invalid group")

        def read(*shape):
            a = np.fromfile(file, dtype="<f4", count=int(np.prod(shape))).reshape(shape)
            if not np.isfinite(a).all():
                raise ValueError("Invalid values")
            return a

        yield (
            group,
            guide,
            n,
            k,
            read(n * k, 3),
            read(n * k),
            read(n, 2),
            read(n * k, 3),
        )
    if file.read(1):
        raise ValueError("Unexpected data after curves")


def build(work):
    if bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise ValueError("Use --factory-startup in a fresh Blender process")
    out = work / "Groom.blend"
    if out.exists():
        raise FileExistsError(out)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    collections = []
    for name in ("01 | Fibres", "02 | Guides"):
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        collections.append(c)
    palette = [
        (0.89, 0.23, 0.15),
        (0.11, 0.65, 0.95),
        (0.19, 0.9, 0.45),
        (0.95, 0.75, 0.08),
    ]
    expected = {}
    with (work / "groom.payload").open("rb") as f:
        for g, guide, n, k, pos, width, uv, rgb in read_payload(f):
            name = f"{g:02d} | " + ("Guides" if guide else "Hair")
            cr = bpy.data.hair_curves.new(name)
            ob = bpy.data.objects.new(name, cr)
            collections[guide].objects.link(ob)
            cr.add_curves([k] * n)
            cr.attributes["position"].data.foreach_set("vector", pos.ravel())

            def add(key, t, domain, prop, v, cr=cr):
                a = cr.attributes.new(key, t, domain)
                a.data.foreach_set(
                    prop,
                    np.ascontiguousarray(v, dtype="i4" if t == "INT" else "f4").ravel(),
                )

            add("radius", "FLOAT", "POINT", "value", width * 0.5)
            add(
                "groom_color",
                "FLOAT_COLOR",
                "POINT",
                "color",
                np.c_[rgb, np.ones(len(rgb))],
            )
            add("groom_root_uv", "FLOAT2", "CURVE", "vector", uv)
            add("groom_group_id", "INT", "CURVE", "value", np.full(n, g))
            add("groom_guide", "INT", "CURVE", "value", np.full(n, guide))
            ob.color = (*palette[g % 4], 1.0) if guide else (*rgb.mean(axis=0), 1.0)
            ob.hide_render = bool(guide)
            material = bpy.data.materials.new(name)
            material.diffuse_color = ob.color
            cr.materials.append(material)
            expected[name] = (n, k, float(width[0]))
    scene.view_layers[0].layer_collection.children[collections[1].name].exclude = True
    scene["saki_info"] = (
        "Curve inspection only. One scene unit = 1 cm. Enable 02 | Guides to inspect."
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(out), load_ui=False, use_scripts=False)
    if len(bpy.data.hair_curves) != len(expected):
        raise RuntimeError("Curve object count changed")
    for name, (n, k, w) in expected.items():
        obj = bpy.data.objects[name].data
        counts = [
            len(obj.attributes[a].data)
            for a in (
                "position",
                "radius",
                "groom_color",
                "groom_root_uv",
                "groom_group_id",
                "groom_guide",
            )
        ]
        if counts != [n * k, n * k, n * k, n, n, n] or not np.isclose(
            obj.attributes["radius"].data[0].value * 2, w
        ):
            raise RuntimeError(f"Curve data changed in {name}")
    print("SAKI_CURVES_OK", len(expected))


if not bpy.app.background:
    raise RuntimeError("Run the bridge in background mode only")
args = sys.argv[sys.argv.index("--") + 1 :]
if args[0] == "export" and len(args) == 4:
    export_lock(*args[1:])
elif args[0] == "build" and len(args) == 2:
    build(Path(args[1]))
else:
    raise ValueError(
        "Use -- export OBJECT GROUP OUTPUT.npz or -- build OUTPUT_DIRECTORY"
    )
