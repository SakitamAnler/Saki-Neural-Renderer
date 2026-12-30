"""Read the active Blender scene at its saved frame, without modifying it."""

import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree


def inspect_mesh(ob, graph, scale):
    evaluated = ob.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        faces = mesh.polygons
        usage = [0] * len(mesh.edges)
        for loop in mesh.loops:
            usage[loop.edge_index] += 1
        result = {
            "name": ob.name, "source": ob.type,
            "collections": [c.name for c in ob.users_collection],
            "triangles": len(mesh.loop_triangles),
            "vertices": len(mesh.vertices),
            "boundaryEdges": usage.count(1), "looseEdges": usage.count(0),
            "multiFaceEdges": sum(n > 2 for n in usage),
            "zeroAreaFaces": sum(face.area == 0 for face in faces),
            "uvLayers": [layer.name for layer in mesh.uv_layers],
            "unassignedFaces": sum(p.material_index >= len(mesh.materials) or
                                   mesh.materials[p.material_index] is None for p in faces),
            "negativeDeterminant": evaluated.matrix_world.determinant() < 0,
            "sizeMm": [round(d*scale*1000, 4) for d in evaluated.dimensions],
        }
    finally:
        evaluated.to_mesh_clear()
    # Vertex group indices refer to authored vertices, not modifier-generated topology.
    if ob.type == "MESH":
        result["shapeKeys"] = len(ob.data.shape_keys.key_blocks) if ob.data.shape_keys else 0
        result["skinning"] = []
        for mod in ob.modifiers:
            if mod.type != "ARMATURE":
                continue
            entry = {"modifier": mod.name, "render": mod.show_render,
                     "target": mod.object.name if mod.object else None}
            if mod.object and mod.use_vertex_groups:
                bones = {b.name for b in mod.object.data.bones if b.use_deform}
                groups = {g.index for g in ob.vertex_groups if g.name in bones}
                counts = [sum(g.group in groups and g.weight > 0 for g in v.groups)
                          for v in ob.data.vertices]
                entry["unweightedSourceVertices"] = counts.count(0)
                entry["maxInfluences"] = max(counts, default=0)
            result["skinning"].append(entry)
    return result


def roots(ob):
    # Deliberately inspect the authored guides, not generated children.
    if ob.type == "CURVES":
        for c in ob.data.curves:
            if len(c.points):
                yield ob.matrix_world @ c.points[0].position
    elif ob.type == "CURVE":
        for c in ob.data.splines:
            if c.bezier_points:
                yield ob.matrix_world @ c.bezier_points[0].co
            elif c.points:
                yield ob.matrix_world @ c.points[0].co.xyz
    else:
        raise ValueError("Guides must be a Curve or Curves object.")


def root_gaps(scalp, guides, scale):
    if not scalp or scalp.type != "MESH" or not guides or not scalp.data.polygons:
        raise ValueError("Supply exact names of a mesh surface and guide object.")
    data = scalp.data
    tree = BVHTree.FromPolygons([scalp.matrix_world @ v.co for v in data.vertices],
                               [f.vertices[:] for f in data.polygons])
    values = [(tree.find_nearest(co)[3]*scale*1000, i) for i, co in enumerate(roots(guides))]
    if not values:
        raise ValueError("No authored roots found.")
    values.sort()
    return {"surface": scalp.name, "guides": guides.name, "count": len(values),
            "medianMm": values[(len(values)-1)//2][0], "p95Mm": values[int((len(values)-1)*.95)][0],
            "maxMm": values[-1][0], "farthestNonemptyGuide": values[-1][1],
            "basis": "source data, world transforms, first point, unsigned nearest surface"}


def inspect():
    args = sys.argv[sys.argv.index("--")+1:]
    out = Path(args[0])
    s = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    scale = s.unit_settings.scale_length
    meshes, curves, armatures, skipped = [], [], [], []
    for ob in bpy.context.view_layer.objects:
        if ob.hide_render or ob.hide_viewport or ob.hide_get():
            skipped.append(ob.name)
        elif ob.type in {"MESH", "FONT", "SURFACE"}:
            meshes.append(inspect_mesh(ob, graph, scale))
        elif ob.type in {"CURVES", "CURVE"}:
            curves.append({"name": ob.name, "type": ob.type,
                           "nonemptyCurves": sum(1 for _ in roots(ob))})
        elif ob.type == "ARMATURE":
            armatures.append({"name": ob.name, "bones": len(ob.data.bones)})
    result = {
        "schema": "saki.asset/1", "blender": bpy.app.version_string,
        "scene": s.name, "frame": s.frame_current, "unitScale": scale,
        "unitSystem": s.unit_settings.system, "camera": s.camera.name if s.camera else None,
        "meshObjects": meshes, "curves": curves, "armatures": armatures,
        "hidden": skipped, "triangles": sum(m["triangles"] for m in meshes),
        "basis": "active view layer, visible objects, viewport evaluation. Not a visual approval.",
    }
    if len(args) == 3:
        result["rootGaps"] = root_gaps(s.objects.get(args[1]), s.objects.get(args[2]), scale)
    with out.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
    print("SAKI_ASSET", len(meshes), len(curves), len(armatures))


if __name__ == "__main__":
    inspect()
