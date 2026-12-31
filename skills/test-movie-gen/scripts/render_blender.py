"""Render a single pass in an isolated Blender process. Read-only on the source file."""

from __future__ import annotations

import json
import math
import runpy
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def activate_gpu(device):
    if device == "cpu":
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = device.upper()
    prefs.refresh_devices()
    for target in prefs.devices:
        target.use = target.type == device.upper()
    if not any(d.use for d in prefs.devices):
        raise ValueError(
            f"No {device} device found. Use --device cpu with a fresh output."
        )
    print("Cycles", device, [d.name for d in prefs.devices if d.use], flush=True)


def lights(scene, camera):
    """Replace lights only in the working copy. Use the lens field at the subject."""
    for item in scene.objects:
        if item.type == "LIGHT":
            item.hide_render = True
    world = bpy.data.worlds.new("Studio grey")
    world.use_nodes = True
    bg = next(node for node in world.node_tree.nodes if node.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.05, 0.09, 0.167, 1.0)
    bg.inputs[1].default_value = 0.65
    scene.world = world
    cam = camera.data
    dof = cam.dof
    if dof.focus_object:
        distance = (
            dof.focus_object.matrix_world.translation - camera.matrix_world.translation
        ).length
    elif dof.use_dof and dof.focus_distance > 0:
        distance = dof.focus_distance
    else:
        # Prefer an actual object near the optical axis to the default focus distance.
        inverse = camera.matrix_world.inverted()
        offsets = []
        for ob in scene.objects:
            if (
                ob.type not in {"MESH", "CURVES", "CURVE", "SURFACE"}
                or ob.hide_render
                or not ob.visible_get()
            ):
                continue
            center = ob.matrix_world @ (
                sum((Vector(p) for p in ob.bound_box), Vector()) / 8.0
            )
            v = inverse @ center
            if v.z < -cam.clip_start:
                offsets.append((math.hypot(v.x, v.y) / -v.z, -v.z))
        if not offsets:
            raise ValueError("No object in front of the active camera")
        distance = min(offsets)[1]
    span = (
        cam.ortho_scale
        if cam.type == "ORTHO"
        else distance * cam.sensor_width / cam.lens
    )
    span = max(span, 0.001)
    for name, x, y, z, power, rgb, width, height in [
        ("Key", -0.42, 0.42, 0.55, 29, (1.0, 0.825, 0.69), 0.54, 0.7),
        ("Softbox", 0.57, 0.1, 0.4, 15, (0.5, 0.76, 1.0), 0.45, 0.72),
        ("Edge", 0.38, 0.38, -0.28, 26, (1.0, 0.72, 0.41), 0.14, 0.88),
        ("Blue", -0.53, 0.23, -0.26, 23, (0.31, 0.61, 1.0), 0.12, 0.65),
        ("Bounce", 0, -0.36, 0.35, 4, (1.0, 0.72, 0.6), 0.45, 0.28),
    ]:
        bulb = bpy.data.lights.new(name, "AREA")
        bulb.shape = "RECTANGLE"
        bulb.color = rgb
        bulb.energy = 0.67 * power * span**2
        bulb.size = span * width
        bulb.size_y = span * height
        light = bpy.data.objects.new(name, bulb)
        scene.collection.objects.link(light)
        light.parent = camera
        offset = Vector((x, y, z)) * span
        light.location = Vector((0, 0, -distance)) + offset
        light.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()


def surface(wire):
    mat = bpy.data.materials.new("Geometry analysis")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    add = tree.nodes.new
    link = tree.links.new
    out = add("ShaderNodeOutputMaterial")
    if wire:
        line = add("ShaderNodeWireframe")
        line.use_pixel_size = True
        line.inputs["Size"].default_value = 0.93
        ink = add("ShaderNodeEmission")
        ramp = add("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.009, 0.022, 0.051, 1.0)
        ramp.color_ramp.elements[1].color = (0.24, 0.79, 1.5, 1.0)
        link(line.outputs[0], ramp.inputs[0])
        link(ramp.outputs[0], ink.inputs[0])
        link(ink.outputs[0], out.inputs[0])
    else:
        bsdf = add("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.63, 0.67, 0.72, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.55
        link(bsdf.outputs[0], out.inputs[0])
    return mat


def isolate(scene, spec, names):
    available = {c.name: c for c in scene.collection.children_recursive}
    wanted = set(spec.get("show", []))
    for name in names:
        if name not in available:
            raise ValueError(f"Collection {name!r} not found in this scene")
        available[name].hide_render = name not in wanted
    for name in wanted:
        col = available[name]
        if not col.all_objects:
            raise ValueError(f"Empty collection {name!r}")
        for parent in available.values():
            if parent.hide_render and col in list(parent.children_recursive):
                raise ValueError(
                    f"Collection {name!r} hidden by parent {parent.name!r}"
                )
    excluded = set()

    def walk(node, hidden):
        if hidden or node.exclude:
            excluded.add(node.collection.name)
        for child in node.children:
            walk(child, hidden or node.exclude)

    walk(bpy.context.view_layer.layer_collection, False)
    if wanted & excluded:
        raise ValueError("Include the requested collection in the view layer first")


def matte(scene):
    # Draw a real occlusion matte from the same camera instead of keying the beauty pass.
    bpy.data.collections["Snowlight"].hide_render = True
    layer = bpy.context.view_layer
    mask = bpy.data.materials.new("Holdout")
    mask.use_nodes = True
    tree = mask.node_tree
    tree.nodes.clear()
    node = tree.nodes.new("ShaderNodeEmission")
    node.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(node.outputs[0], out.inputs[0])
    layer.material_override = mask
    world = bpy.data.worlds.new("Black")
    world.color = (0, 0, 0)
    scene.world = world
    scene.cycles.max_bounces = 0
    scene.cycles.use_denoising = False
    scene.render.image_settings.color_mode = "BW"
    scene.render.dither_intensity = 0
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"


def configure(scene, job):
    spec = job["pass"]
    isolate(scene, spec, job["sets"])
    name = spec.get("camera")
    if name:
        obj = scene.objects.get(name)
        if not obj or obj.type != "CAMERA":
            raise ValueError(f"Missing camera {name!r}")
        for marker in list(scene.timeline_markers):
            if marker.camera:
                scene.timeline_markers.remove(marker)
        scene.camera = obj
    scene.frame_set(spec["frames"][0])
    if not scene.camera:
        raise ValueError("Set a camera in the source scene or use --camera NAME")
    scene.render.engine = "CYCLES"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = job["size"]
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.use_border = False
    scene.render.use_sequencer = False
    scene.render.use_multiview = False
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.fps = job["fps"]
    scene.render.fps_base = 1
    # A blend can contain File Output nodes. Never run those against a user's folders.
    if hasattr(scene.render, "use_compositing"):
        scene.render.use_compositing = False
    elif hasattr(scene, "compositing_node_group"):
        scene.compositing_node_group = None
    scene.render.use_persistent_data = True
    scene.cycles.device = "CPU" if job["device"] == "cpu" else "GPU"
    scene.cycles.samples = job["samples"]
    scene.cycles.seed = 23
    scene.cycles.use_animated_seed = False
    scene.cycles.use_denoising = not job["wire"]
    scene.cycles.use_adaptive_sampling = job["samples"] >= 48
    if scene.cycles.use_adaptive_sampling:
        scene.cycles.adaptive_threshold = 0.018
        scene.cycles.adaptive_min_samples = 16
    kind = spec.get("look", "scene")
    if job.get("holdout"):
        matte(scene)
    if kind in {"studio", "clay"} or job["wire"]:
        lights(scene, scene.camera)
    if kind == "clay" or job["wire"]:
        bpy.context.view_layer.material_override = surface(job["wire"])
    if job["wire"]:
        scene.cycles.max_bounces = 0
        scene.render.use_motion_blur = False
    if (
        not bpy.context.view_layer.use
        or len([layer for layer in scene.view_layers if layer.use]) != 1
    ):
        raise ValueError(
            "Use a copy with one render-enabled view layer for this turntable"
        )


def main():
    if not bpy.app.background or not bpy.data.filepath:
        raise ValueError("Run via reveal.py with an isolated .blend file")
    task = Path(sys.argv[sys.argv.index("--") + 1])
    job = json.loads(task.read_text(encoding="utf-8"))
    spec = job["pass"]
    target = task.parent
    scene = bpy.context.scene
    activate_gpu(job["device"])
    configure(scene, job)
    first, last = spec["frames"]
    print("Source", scene.name, scene.camera.name, spec["id"], flush=True)
    for f in range(first, last + 1):
        final = target / f"F{f:06d}.png"
        meta = final.with_suffix(".json")
        if (
            job["resume"]
            and meta.is_file()
            and final.is_file()
            and final.read_bytes()[-8:-4] == b"IEND"
        ):
            continue
        scene.frame_set(f)
        camera = scene.camera
        if camera is None:
            raise ValueError(f"Missing camera at frame {f}")
        if "dof" in spec:
            camera.data.dof.use_dof = spec["dof"]
        for name in job["sets"]:
            if bpy.data.collections[name].hide_render != (name not in spec["show"]):
                raise ValueError(
                    f"Source animation changed visibility of {name!r} at frame {f}"
                )
        if spec["id"] == "study-guides":
            layer = bpy.context.view_layer
            layer.update()
            probe = runpy.run_path(str(Path(__file__).with_name("inspect_source.py")))
            probe["check_guide"](
                layer.layer_collection,
                spec["show"][0],
                bpy.context.evaluated_depsgraph_get(),
                f,
            )
        scene.render.filepath = str(final.with_suffix(".writing.png"))
        bpy.ops.render.render(write_still=True, layer=bpy.context.view_layer.name)
        Path(scene.render.filepath).replace(final)
        record = {
            "frame": f,
            "camera": camera.name,
            "world": [list(r) for r in camera.matrix_world],
            "projection": [
                list(r)
                for r in camera.calc_matrix_camera(
                    bpy.context.evaluated_depsgraph_get(),
                    x=job["size"][0],
                    y=job["size"][1],
                )
            ],
            "lens": camera.data.lens,
            "focus": camera.data.dof.focus_distance,
            "f_stop": camera.data.dof.aperture_fstop,
            "dof": camera.data.dof.use_dof,
            "cycles_samples": scene.cycles.samples,
            "type": camera.data.type,
        }
        meta.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        print(f"Frame {f} saved", flush=True)


if __name__ == "__main__":
    main()
