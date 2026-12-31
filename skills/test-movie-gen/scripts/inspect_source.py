"""Probe the camera and the two independent render collections in a private Blender process."""

import json
import runpy
import sys
from itertools import combinations
from pathlib import Path


def check_pair(root, names):
    """Inspect render paths, not the eye icon in the viewport."""
    if not names:
        return
    if len(names) not in (2, 3) or len(set(names)) != len(names):
        raise ValueError("Select distinct hair and guide collections")
    groups = {c.name: c for c in root.collection.children_recursive}
    for name in names:
        if name not in groups:
            raise ValueError(f"Camera scene does not contain collection {name!r}")
    for a, b in combinations([groups[name] for name in names], 2):
        common = set(a.all_objects) & set(b.all_objects)
        if common:
            raise ValueError(
                f"Hair collections share object {next(iter(common)).name!r}"
            )
        if a in list(b.children_recursive) or b in list(a.children_recursive):
            raise ValueError("Hair collections must not be nested")
    visible = {key: set() for key in [None, *names]}

    def visit(node, owner):
        col = node.collection
        if node.exclude or (col.hide_render and col.name not in names):
            return
        if col.name in names:
            owner = col.name
        for obj in col.objects:
            if obj.hide_render:
                continue
            if obj.type in {
                "MESH",
                "CURVE",
                "CURVES",
                "SURFACE",
                "FONT",
                "META",
                "POINTCLOUD",
                "VOLUME",
            }:
                visible[owner].add(obj)
            elif obj.instance_type == "COLLECTION" and obj.instance_collection:
                visible[owner].add(obj.instance_collection)
        for child in node.children:
            visit(child, owner)

    visit(root, None)
    for key in names:
        if not visible[key]:
            raise ValueError(f"No renderable geometry in active view layer for {key!r}")
        if (
            len(names) == 3
            and key == names[2]
            and not any(
                getattr(obj, "type", None) in ("CURVE", "CURVES")
                for obj in visible[key]
            )
        ):
            raise ValueError("The guide collection must include visible Blender curves")
        shared = visible[key].intersection(
            set().union(*(items for k, items in visible.items() if k != key))
        )
        if shared:
            raise ValueError(
                f"{next(iter(shared)).name!r} has another visible link outside {key!r}"
            )


def curve_geometry(obj, deps):
    """A collection name or an empty curve object cannot substantiate a guides plate."""
    if obj.type not in {"CURVES", "CURVE"} or obj.hide_render or not obj.visible_camera:
        return False
    data = obj.evaluated_get(deps).data
    if obj.type == "CURVES":
        if not data or len(data.points) < 2:
            return False
        return any(
            len(strand.points) >= 2
            and any(
                tuple(pt.position) != tuple(strand.points[0].position)
                and (pt.radius > 0 or strand.points[0].radius > 0)
                for pt in strand.points
            )
            for strand in data.curves
        )
    if not data or not (data.bevel_depth > 0 or data.bevel_object or data.extrude > 0):
        return False
    return any(
        len(s.points) + len(s.bezier_points) >= 2 and s.calc_length() > 0
        for s in data.splines
    )


def check_guide(root, name, deps, frame):
    def visit(node, inside):
        col = node.collection
        if node.exclude or col.hide_render or node.holdout or node.indirect_only:
            return False
        inside = inside or col.name == name
        if inside and any(curve_geometry(obj, deps) for obj in col.objects):
            return True
        return any(visit(child, inside) for child in node.children)

    if not visit(root, False):
        raise ValueError(
            f"Guide collection {name!r} needs visible non-empty curves at frame {frame}"
        )


def uses_dof(scene, cam, first, count, explicit):
    if cam.data.dof.use_dof:
        return True
    return not explicit and any(
        marker.camera
        and first < marker.frame < first + count
        and marker.camera.data.dof.use_dof
        for marker in scene.timeline_markers
    )


def inspect():
    import bpy

    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Use a trusted Blender project via reveal.py")
    job = Path(sys.argv[sys.argv.index("--") + 1])
    args = json.loads(job.read_text(encoding="utf-8"))
    scene = bpy.context.scene
    first = args["first"] if args.get("first") is not None else scene.frame_start
    count = args.get("frames") or min(120, max(24, scene.frame_end - first + 1))
    scene.frame_set(first)
    explicit = args.get("camera")
    cam = scene.objects.get(explicit) if explicit else scene.camera
    if not cam or cam.type != "CAMERA":
        raise ValueError(
            "Set an active scene camera or supply --camera with its exact object name"
        )
    names = args.get("sets", [])
    layer = bpy.context.view_layer
    check_pair(layer.layer_collection, names[:2])
    r = scene.render
    data = {
        "aspect": (r.resolution_x * r.pixel_aspect_x)
        / (r.resolution_y * r.pixel_aspect_y),
        "fps": r.fps / r.fps_base,
        "first": scene.frame_start,
        "last": scene.frame_end,
        "camera": cam.name,
        "has_focus": uses_dof(scene, cam, first, count, explicit),
    }
    if len(names) == 3:
        timing = runpy.run_path(str(Path(__file__).with_name("shot_plan.py")))
        plan = timing["default_plan"](
            bpy.data.filepath,
            first,
            first + count - 1,
            args.get("fps") or round(data["fps"]),
            [640, 360],
            names[:2],
            has_focus=data["has_focus"],
        )
        f = timing["spread_default"](plan)["frame"]
        scene.frame_set(f)
        check_pair(layer.layer_collection, names)
        for name in names:
            bpy.data.collections[name].hide_render = name != names[2]
        layer.update()
        check_guide(
            layer.layer_collection, names[2], bpy.context.evaluated_depsgraph_get(), f
        )
    job.with_name("camera.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    inspect()
