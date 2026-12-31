"""Linked, matched clay views in a disposable process. Geometry review only."""

import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def selected_names(scene, names):
    result = set()
    for name in names:
        ob = scene.objects.get(name)
        group = bpy.data.collections.get(name)
        if group and ob:
            raise ValueError("Ambiguous object/collection: " + name)
        if not (ob or group):
            raise ValueError("Missing object or collection: " + name)
        result.update([ob] if ob else group.all_objects)
    return result


def run():
    if not bpy.app.background:
        raise RuntimeError("Run isolated from the working session.")
    output = Path(sys.argv[-1])
    opts = json.loads((output / "views-request.json").read_text(encoding="utf-8"))
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    ignored = selected_names(scene, opts["omit"])
    peel = selected_names(scene, opts["peel"])
    target = selected_names(scene, opts["only"])
    models = [ob for ob in bpy.context.view_layer.objects if ob.type in {"MESH", "SURFACE", "FONT", "CURVES", "CURVE"}
              and ob not in ignored and (not target or ob in target) and ob.visible_get() and not ob.hide_render]
    if not models or (peel and (not peel.intersection(models) or not set(models) - peel)):
        raise ValueError("No visible geometry on one side. Use exact names from the active view layer.")
    points = []
    for ob in models:
        eo = ob.evaluated_get(graph)
        points.extend(eo.matrix_world @ Vector(p) for p in eo.bound_box)
    lo, hi = [Vector([ext(v[i] for v in points) for i in range(3)]) for ext in (min, max)]
    center, scale = (lo+hi)/2, (hi-lo).length
    if not math.isfinite(scale) or scale <= 1e-6:
        raise ValueError("Empty or invalid bounds.")
    for ob in scene.objects:
        if ob not in models:
            ob.hide_render = True
    cam = bpy.data.objects.new("Saki inspection", bpy.data.cameras.new("Saki orthographic"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.clip_start, cam.data.clip_end = .0005*scale, scale*9
    cfg = scene.render
    cfg.engine = "BLENDER_WORKBENCH"
    cfg.use_compositing = cfg.use_sequencer = cfg.use_multiview = cfg.use_border = False
    cfg.film_transparent = False
    cfg.resolution_x = cfg.resolution_y = opts["size"]
    cfg.resolution_percentage = 100
    cfg.pixel_aspect_x = cfg.pixel_aspect_y = 1
    cfg.image_settings.file_format = "PNG"
    cfg.image_settings.color_depth = "8"
    cfg.image_settings.color_mode = "RGB"
    cfg.use_stamp = cfg.use_stamp_filename = False
    shade = scene.display.shading
    shade.light, shade.color_type = "STUDIO", "SINGLE"
    shade.single_color = (.68,.72,.73)
    shade.studio_light = "paint.sl"
    shade.show_cavity, shade.cavity_type = True, "BOTH"
    shade.curvature_ridge_factor, shade.curvature_valley_factor = .8, .9
    shade.show_object_outline = False
    shade.show_specular_highlight = True
    scene.display.render_aa = "8"
    scene.world = bpy.data.worlds.new("Saki neutral")
    scene.world.color = (.065,.086,.12)
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure, scene.view_settings.gamma = 0, 1
    angles = {"front":(0,-1,0), "quarter":(.72,-1,.1), "side":(1,0,0),
              "back":(0,1,0), "top":(0,-.56,1), "low":(-.7,-1,-.48)}
    # Bound the projected geometry of the whole asset, even after removing a layer.
    radius = max(max(abs(v) for v in (Vector(axis).to_track_quat('Z','Y').inverted() @ (p-center))[:2])
                 for axis in angles.values() for p in points)
    cam.data.ortho_scale = radius * 2.12
    for prefix in (["full", "under"] if peel else ["full"]):
        if prefix == "under":
            for ob in peel.intersection(models):
                ob.hide_render = True
        for label, axis in angles.items():
            cam.location = center + Vector(axis).normalized() * scale * 2
            cam.rotation_euler = Vector(axis).to_track_quat('Z','Y').to_euler()
            cfg.filepath = str(output / f"{prefix}-{label}.png")
            if "FINISHED" not in bpy.ops.render.render(write_still=True):
                raise RuntimeError("View failed: " + label)
    data = {"schema":"saki.views/1", "directions":angles, "orthoScale":cam.data.ortho_scale,
            "center":list(center), "frame":scene.frame_current, "models":len(models),
            "peeled":sorted(o.name for o in peel.intersection(models))}
    (output / "views.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run()
