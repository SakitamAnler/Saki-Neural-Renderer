"""Frame the actual source meshes and two curve populations in an editable Cycles study."""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


def shader(name, color, roughness, metallic=0, hair=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (420, 0)
    if hair:
        node = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
        node.parametrization = "COLOR"
        node.inputs["Color"].default_value = (*color, 1)
        attr = tree.nodes.new("ShaderNodeAttribute")
        attr.location = (-340, 0)
        attr.attribute_name = "groom_color"
        tree.links.new(attr.outputs["Color"], node.inputs["Color"])
    else:
        node = tree.nodes.new("ShaderNodeBsdfPrincipled")
        node.inputs["Base Color"].default_value = (*color, 1)
        node.inputs["Metallic"].default_value = metallic
    node.inputs["Roughness"].default_value = roughness
    tree.links.new(node.outputs[0], output.inputs["Surface"])
    return mat


def make_cards(scene, files):
    group = bpy.data.collections.new("Cards")
    scene.collection.children.link(group)
    group.hide_render = True
    group.hide_viewport = True
    base = shader("Slate", (0.105, 0.19, 0.325), 0.35, 0.19)
    bounds = []
    for number, path in enumerate(files):
        with np.load(path, allow_pickle=False) as data:
            points, faces = data["p_cm"], data["faces"]
        # Exported UV corners can be split. Join only exactly coincident positions.
        points, remap = np.unique(points, axis=0, return_inverse=True)
        mesh = bpy.data.meshes.new(f"Card {number:02d}")
        mesh.from_pydata(points.tolist(), [], remap.reshape(-1)[faces].tolist())
        mesh.update()
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
        obj = bpy.data.objects.new(mesh.name, mesh)
        mesh.materials.append(base)
        group.objects.link(obj)
        bounds.extend((points.min(axis=0), points.max(axis=0)))
    return np.array(bounds)


def curve_layers(size):
    fibres = bpy.data.collections["01 | Fibres"]
    guides = bpy.data.collections["02 | Guides"]
    bpy.context.view_layer.layer_collection.children[guides.name].exclude = False
    fibres.name, guides.name = "Strands", "Guides"
    guides.hide_render = guides.hide_viewport = True
    silk = shader("Silk · point colour", (0.67, 0.69, 0.76), 0.32, hair=True)
    palette = [(0.12, 0.55, 0.93), (1.0, 0.57, 0.21), (0.31, 0.88, 0.75)]
    for obj in fibres.objects:
        obj.data.materials[0] = silk
    for i, obj in enumerate(guides.objects):
        obj.hide_render = False
        data = obj.data
        color = palette[i % len(palette)]
        data.materials[0] = shader("Guide · " + obj.name, color, 0.28, 0.25)
        # Exaggerate guide radius only in the separate presentation copy.
        radius = data.attributes["radius"].data
        a = np.empty(len(radius), dtype="f4")
        radius.foreach_get("value", a)
        np.maximum(a, size * 0.0024, out=a)
        radius.foreach_set("value", a)
        data.update_tag()
        obj["display_only"] = "Guide centre lines, radius enlarged for inspection"
    return [len(o.data.points) for o in (*fibres.objects, *guides.objects)]


def put(scene, name, data, pos, aim=None):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = pos
    if aim is not None:
        obj.rotation_euler = (aim - pos).to_track_quat("-Z", "Y").to_euler()
    return obj


def salon(scene, center, size, closeup):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, 120
    scene.world = bpy.data.worlds.new("Midnight")
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    bg = next(n for n in tree.nodes if n.type == "BACKGROUND")
    coords = tree.nodes.new("ShaderNodeTexCoord")
    coords.location = (-880, 0)
    dot = tree.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0.29, 0, -1.0)
    dot.location = (-640, 0)
    val = tree.nodes.new("ShaderNodeMath")
    val.operation = "MULTIPLY_ADD"
    val.inputs[1].default_value = 2.75
    val.inputs[2].default_value = 0.46
    val.location = (-430, 0)
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-230, 0)
    ramp.color_ramp.interpolation = "EASE"
    ramp.color_ramp.elements[0].color = (0.0025, 0.005, 0.015, 1)
    ramp.color_ramp.elements[1].color = (0.057, 0.095, 0.17, 1)
    tree.links.new(coords.outputs["Normal"], dot.inputs[0])
    tree.links.new(dot.outputs["Value"], val.inputs[0])
    tree.links.new(val.outputs[0], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], bg.inputs[0])
    for name, xyz, rgb, energy, width, height in [
        ("Silk box", (-1.0, -1.15, 0.82), (0.55, 0.75, 1), 17, 0.68, 1.85),
        ("Warm edge", (0.88, 0.13, 0.8), (1, 0.62, 0.37), 35, 0.32, 1.22),
        ("Ribbon", (0.62, -1.35, 0.0), (1, 0.91, 0.84), 9, 1.12, 0.15),
        ("Ice", (-0.53, 0.64, 0.26), (0.36, 0.57, 1), 17, 0.4, 1.35),
    ]:
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.shape = "RECTANGLE"
        lamp.color = rgb
        lamp.energy = energy * size * size
        lamp.size, lamp.size_y = width * size, height * size
        put(scene, name, lamp, center + Vector(xyz) * size, center)
    data = bpy.data.cameras.new("Macro")
    data.lens = 85
    data.clip_start = size * 0.01
    data.clip_end = size * 25
    data.dof.focus_object = put(
        scene, "Focus", None, center + Vector((0, -0.11 * size, 0))
    )
    data.dof.use_dof = True
    data.dof.aperture_fstop = 4.0
    data.dof.aperture_blades = 9
    camera = put(scene, "Macro", data, center)
    scene.camera = camera
    for frame in range(1, 121):
        t = (frame - 1) / 119
        u = t**3 * (10 + t * (-15 + 6 * t))
        angle = math.radians(19 - 35 * u)
        v = max(0, (t - 0.44) / 0.56) if closeup else 0
        macro = v**3 * (10 + v * (-15 + 6 * v))
        radius = (5.95 - 0.62 * u - 2.34 * macro) * size
        aim = center + Vector((0, -0.15, -0.206)) * (size * macro)
        camera.location = aim + radius * Vector(
            (math.sin(angle), -math.cos(angle), 0.077 - 0.115 * u)
        )
        camera.rotation_euler = (
            (aim - camera.location).to_track_quat("-Z", "Y").to_euler()
        )
        data.dof.focus_object.location = aim + Vector(
            (0, -size * (0.11 - 0.06 * macro), 0)
        )
        data.dof.focus_object.keyframe_insert("location", frame=frame)
        camera.keyframe_insert("location", frame=frame)
        camera.keyframe_insert("rotation_euler", frame=frame)
    scene.frame_set(1)
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"


def build(folder, output):
    scene = bpy.context.scene
    if (
        not bpy.app.background
        or Path(bpy.data.filepath).name != "Groom.blend"
        or output.exists()
    ):
        raise ValueError("Run through groom.py --stage against a new output")
    groups = len(bpy.data.collections["01 | Fibres"].objects)
    bounds = make_cards(scene, [folder / f"{i}.npz" for i in range(groups)])
    lower, upper = bounds.min(axis=0), bounds.max(axis=0)
    extent = upper - lower
    size = float(max(extent[2], extent[0] / 1.62, extent[1]))
    if not math.isfinite(size) or size <= 0:
        raise ValueError("Empty study bounds")
    counts = curve_layers(size)
    salon(scene, Vector((lower + upper) / 2), size, (folder / "closeup").exists())
    scene["saki_info"] = (
        "Presentation copy. One unit = 1 cm. Guide radius enlarged only here."
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(output), load_ui=False, use_scripts=False)
    for name in ("Cards", "Guides", "Strands"):
        if len(bpy.data.collections[name].objects) != groups:
            raise ValueError("Missing mesh or curve layer after reopen")
    new = [
        len(o.data.points)
        for key in ("Strands", "Guides")
        for o in bpy.data.collections[key].objects
    ]
    if new != counts or not bpy.context.scene.camera:
        raise ValueError("Study lost data")
    print("SAKI_STUDY_OK", groups, counts)


if __name__ == "__main__":
    build(*(Path(s) for s in sys.argv[sys.argv.index("--") + 1 :]))
