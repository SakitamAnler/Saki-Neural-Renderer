"""Build a moving three-plate display in a fresh Blender process. No source scene is edited."""

from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view as project
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lettering import compose, supported
from motion import choreography, measure
from render_blender import activate_gpu


def key(s, prop, val, f):
    setattr(s, prop, val)
    s.keyframe_insert(prop, frame=f)


def obj(name, data=None, parent=None):
    item = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(item)
    item.parent = parent
    return item


def shader(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    return mat, tree, output


def emitter(name, rgb, energy=1):
    mat, tree, output = shader(name)
    e = tree.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (*rgb, 1)
    e.inputs[1].default_value = energy
    tree.links.new(e.outputs[0], output.inputs[0])
    return mat


def surface(name, base, metal, rough, glow):
    mat, tree, output = shader(name)
    node = tree.nodes.new("ShaderNodeBsdfPrincipled")
    node.inputs["Base Color"].default_value = (*base, 1.0)
    node.inputs["Metallic"].default_value = metal
    node.inputs["Roughness"].default_value = rough
    node.inputs["Emission Color"].default_value = (*glow, 1.0)
    node.inputs["Emission Strength"].default_value = 1.0
    tree.links.new(node.outputs[0], output.inputs[0])
    return mat


def ink(name, path):
    mat, tree, output = shader(name)
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(path), check_existing=True)
    tex.extension = "CLIP"
    mix = tree.nodes.new("ShaderNodeMixShader")
    light = tree.nodes.new("ShaderNodeEmission")
    gap = tree.nodes.new("ShaderNodeBsdfTransparent")
    link = tree.links.new
    link(tex.outputs["Color"], light.inputs["Color"])
    link(tex.outputs["Alpha"], mix.inputs[0])
    link(gap.outputs[0], mix.inputs[1])
    link(light.outputs[0], mix.inputs[2])
    link(mix.outputs[0], output.inputs[0])
    return mat


def quad(name, w, h, pos, mat, parent=None, uv=(1.0, 1.0)):
    mesh = bpy.data.meshes.new(name)
    x, y = w / 2, h / 2
    mesh.from_pydata(
        [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [], [(0, 1, 2, 3)]
    )
    mapping = mesh.uv_layers.new()
    for i, (u, v) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)]):
        mapping.data[i].uv = ((1 + u * uv[0]) / 2, (1 + v * uv[1]) / 2)
    panel = obj(name, mesh, parent)
    panel.location = pos
    mesh.materials.append(mat)
    return panel


def slab(name, w, h, depth, z, radius, mat, parent):
    x, y = w / 2, h / 2
    points = []
    for centerx, centery, angle in (
        (x - radius, y - radius, 0),
        (-x + radius, y - radius, 90),
        (-x + radius, -y + radius, 180),
        (x - radius, -y + radius, 270),
    ):
        for step in range(9):
            t = math.radians(angle + 90 * step / 8)
            points.append(
                (centerx + radius * math.cos(t), centery + radius * math.sin(t))
            )
    n = len(points)
    verts = [(x, y, z) for x, y in points] + [(x, y, z - depth) for x, y in points]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((j, i, n + i, n + j))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    ob = obj(name, mesh, parent)
    edge = ob.modifiers.new("Polished edges", "BEVEL")
    edge.width = min(depth * 0.32, 0.006)
    edge.segments = 3
    mesh.materials.append(mat)
    return ob


def type_line(parent, phrase, face, pos, height, material, spacing=1):
    curve = bpy.data.curves.new(phrase, "FONT")
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.fill_mode = "FRONT"
    curve.body = phrase
    if face:
        curve.font = face
    curve.size = height
    curve.space_character = spacing
    curve.materials.append(material)
    line = obj(phrase, curve, parent)
    line.location = pos
    return line


def headline(plate, word, material, y, h, span, font):
    if not supported(word):
        line = type_line(plate, word, font, (0, y, 0.014), h, material, 1.14)
        bpy.context.view_layer.update()
        if line.dimensions.x > span:
            line.scale *= span / line.dimensions.x
        return
    width, runs = compose(word, 129)
    factor = min(span / width, h / 1000)
    # Intersecting strokes must not become counters. A separate plane per stroke
    # makes the same cuts as the projected display capitals, including the R.
    for index, (off, solids, holes) in enumerate(runs):
        for j, solid in enumerate(solids):
            curve = bpy.data.curves.new(word, "CURVE")
            curve.dimensions = "2D"
            curve.fill_mode = "BOTH"
            curve.materials.append(material)
            for k, ring in enumerate((solid, *(holes if len(solid) > 7 else ()))):
                pts = [
                    ((x + off - width / 2) * factor, (500 - z) * factor, 0, 1)
                    for x, z in ring
                ]
                area = sum(
                    p[0] * q[1] - p[1] * q[0]
                    for p, q in zip(pts, pts[1:] + pts[:1], strict=True)
                )
                if (area > 0) != (k == 0):
                    pts.reverse()
                seg = curve.splines.new("POLY")
                seg.points.add(len(pts) - 1)
                seg.points.foreach_set("co", [v for pt in pts for v in pt])
                seg.use_cyclic_u = True
            line = obj(f"{word}.{index + 1}.{j + 1}", curve, plate)
            line.location = (0, y, 0.014 + 0.00008 * j)


def lamp(name, pos, target, rgb, energy, size, h):
    light = bpy.data.lights.new(name, "AREA")
    light.shape = "RECTANGLE"
    light.size = size
    light.size_y = h
    light.energy = energy
    light.color = rgb
    l = obj(name, light)
    l.location = pos
    l.rotation_euler = (Vector(target) - l.location).to_track_quat("-Z", "Y").to_euler()
    return l


def animate(s, job, root):
    plates = []
    amber = emitter("Engraved gold", (0.94, 0.625, 0.283))
    paper = emitter("Ivory", (0.90, 0.894, 0.797))
    border = surface(
        "Champagne metal", (0.40, 0.27, 0.15), 0.94, 0.185, (0.187, 0.13, 0.071)
    )
    deep = surface(
        "Ink glass", (0.012, 0.023, 0.049), 0.37, 0.32, (0.009, 0.017, 0.034)
    )
    wall = surface(
        "Indigo velvet", (0.009, 0.020, 0.041), 0.05, 0.72, (0.003, 0.006, 0.016)
    )
    quad("Backdrop", 34, 19, (0, 0, -3.1), wall)
    lamp("Sky reflection", (-4, 4.2, 3.8), (-0.6, 0, 0), (0.47, 0.71, 1.0), 390, 3.2, 3)
    lamp("Hair light", (4, 2, 2.8), (1, 0, -0.5), (1, 0.68, 0.40), 275, 0.58, 4.6)
    lamp("Cold rim", (-2, -3.5, 1.35), (-1, 0, 0), (0.19, 0.45, 1.0), 105, 5.5, 0.32)
    lamp("Halo", (0.75, 1, -0.85), (0, 0, -3.1), (0.14, 0.53, 0.79), 135, 1.6, 1.1)
    font = bpy.data.fonts.load(job["font"]) if job.get("font") else None

    cam = bpy.data.cameras.new("Display lens")
    cam.lens = 60
    cam.sensor_width = 36
    cam.sensor_fit = "HORIZONTAL"
    cam.clip_start = 0.02
    eye = obj("Floating camera", cam)
    s.camera = eye
    aspect = s.render.resolution_x / s.render.resolution_y
    for j, card in enumerate(job["plates"]):
        plate = obj(f"Plate {j + 1}")
        plates.append(plate)
        slab("Outer rail", 1.716, 2.087, 0.037, -0.012, 0.083, border, plate)
        slab("Inner glass", 1.692, 2.065, 0.019, 0, 0.078, deep, plate)
        face = ink(card["title"], root / card["image"])
        scale = card.get("view", 1.0)
        sx, sy = bpy.data.images.load(
            str(root / card["image"]), check_existing=True
        ).size
        if not (sx and sy):
            raise ValueError("Plate could not be loaded")
        quad(
            "Pass", 1.62, 1.62, (0, 0.174, 0.007), face, plate, (scale * sy / sx, scale)
        )
        quad("Footer stroke", 1.24, 0.00195, (0, -0.657, 0.014), border, plate)
        dot = quad("Star", 0.023, 0.023, (0, -0.657, 0.015), amber, plate)
        dot.rotation_euler.z = math.pi / 4
        if job.get("labels", True):
            headline(plate, card["title"], paper, -0.829, 0.207, 1.4, font)
    cx, cy, mag = job.get("registration", [0.5, 0.5, 1.0])
    start = 1.62 / job["plates"][0].get("view", 1.0) / mag
    finish = 1.62 / job["plates"][2].get("view", 1.0) / mag
    n = job["frames"]
    path = choreography(n, job["fps"], job.get("motion"))
    reach = max(2.83, 6.39 / aspect)
    direction = job.get("motion", {}).get("arc", 6.0)
    for f, (travel, reveal, hold, turn) in enumerate(path, 1):
        t = (f - 1) / (n - 1)
        # Smooth in projected space. A linear change of distance would rush the close-up.
        near = start if t < 0.5 else finish
        height = near * (reach / near) ** reveal
        distance = height * aspect * cam.lens / cam.sensor_width + 0.347 * (1 - reveal)
        target = Vector(
            (
                (0.5 - cx) * aspect * height * (1 - travel),
                (0.174 + (cy - 0.5) * height) * (1 - travel),
                0,
            )
        )
        angle = math.radians(reveal * direction * (hold * 2 - 1))
        normal = Vector((math.sin(angle), 0.04 * reveal, math.cos(angle))).normalized()
        key(eye, "location", target + normal * distance, f)
        right = Vector((0, 1, 0)).cross(normal).normalized()
        top = normal.cross(right)
        key(
            eye,
            "rotation_euler",
            Matrix((right, top, normal)).transposed().to_euler(),
            f,
        )
        for j, plate in enumerate(plates):
            k = j - 1
            y = (0.031 * math.cos(t * math.pi * 2 + k * 2) - 0.015) * travel
            z = (
                k * ((0.68 + 0.16 * math.sin(math.pi * reveal)) * (hold - 0.5))
                + 0.04 * (1 - abs(k)) * travel
            )
            # Resolve depth first and allow yaw only after the neighbours have cleared.
            x = k * 1.922 * travel * height / reach
            key(plate, "location", (x, y, z), f)
            rot = math.radians(17 - 24 * hold - k * 6)
            key(
                plate, "rotation_euler", (0.021 * turn, rot * turn, 0.014 * k * turn), f
            )
    s.frame_start = 1
    s.frame_end = n
    s.frame_set((n + 1) // 2)
    return path


def slab_bounds(p):
    m = p.matrix_world
    t = m.to_3x3().col
    return [
        (m @ Vector((i * 0.862, j * 1.048, z)))
        for i in [-1, 1]
        for j in [-1, 1]
        for z in [-0.055, 0.015]
    ], list(t)


def clearance(p, q):
    x, a = p
    y, c = q
    dirs = (
        a
        + c
        + [d.cross(e).normalized() for d in a for e in c if d.cross(e).length > 0.00001]
    )
    return max(
        max(
            min(v.dot(d) for v in x) - max(v.dot(d) for v in y),
            min(v.dot(d) for v in y) - max(v.dot(d) for v in x),
        )
        for d in dirs
    )


def audit(s, job):
    """Separating-axis test using a conservative oriented box for each physical plate."""
    plates = [bpy.data.objects[f"Plate {j}"] for j in (1, 2, 3)]
    minimum = 1000
    gaps = []
    clip = []
    low = 10
    paths = [[], [], []]
    for f in range(4 * s.frame_start, 4 * s.frame_end + 1):
        s.frame_set(f // 4, subframe=(f % 4) / 4)
        if f % 4 == 0:
            for plate, points in zip(plates, paths, strict=True):
                p = project(s, s.camera, plate.matrix_world @ Vector((0, 0.174, 0.007)))
                if p.z <= 0:
                    raise ValueError("Camera passed through a layer")
                points.append((p.x, 1.0 - p.y))
        ob = list(map(slab_bounds, plates))
        c = min(clearance(p, q) for p, q in itertools.combinations(ob, 2))
        if c < 0:
            gaps.append(f / 4)
        minimum = min(c, minimum)
        if f / 4 <= s.frame_end * 0.375 or f / 4 >= s.frame_end * 0.667:
            continue
        for p in ob:
            xy = [project(s, s.camera, v) for v in p[0]]
            gap = min(min(v.x, 1 - v.x, v.y, 1 - v.y) for v in xy)
            low = min(gap, low)
            if gap < 0:
                clip.append(f / 4)

    s.frame_set((s.frame_start + s.frame_end) // 2)
    if gaps or clip:
        raise ValueError(
            f"Plate clearance failed at {gaps[:4]} or cropped hold at {clip[:4]}"
        )
    anchor = job.get("registration", [0.5, 0.5, 1.0])
    pixels = job["size"]

    def delta(a, b):
        return [(x - y) * n for x, y, n in zip(a, b, pixels, strict=True)]

    error = max(
        math.hypot(*delta(point, anchor[:2])) for point in [paths[0][0], paths[2][-1]]
    )
    if error > 1.0:
        raise ValueError(
            f"Layer anchor moved {error:.2f} px. Check view and registration."
        )
    motion = []
    for path in paths:
        v = [delta(a, b) for a, b in zip(path[1:], path[:-1], strict=True)]
        motion.append(
            {
                "peak_px_frame": [
                    max(abs(q) for q in axis) for axis in zip(*v, strict=True)
                ],
                "peak_acceleration": [
                    max(abs(b - a) for a, b in itertools.pairwise(axis))
                    for axis in zip(*v, strict=True)
                ],
            }
        )
    return {
        "anchor_error_px": error,
        "screen_motion": motion,
        # Keep the observed camera projections, not just the provisional controller curve.
        "anchor_tracks": {
            "names": [plate["title"] for plate in job["plates"]],
            "target": [
                round(x * scale, 5) for x, scale in zip(anchor[:2], pixels, strict=True)
            ],
            "xy": [
                [[round(x * pixels[0], 5), round(y * pixels[1], 5)] for x, y in path]
                for path in paths
            ],
        },
        "samples": 4 * (s.frame_end - s.frame_start) + 1,
        "min_gap": minimum,
        "hold_margin": low,
        "intersections": len(gaps),
        "clipped": len(clip),
    }


def main():
    if (
        not bpy.app.background
        or "--factory-startup" not in sys.argv
        or bpy.data.filepath
    ):
        raise ValueError("Use a fresh background process")
    root = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    job = json.loads((root / "job.json").read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    device = job.get("device", "cpu")
    activate_gpu(device)
    s.cycles.device = "CPU" if device == "cpu" else "GPU"
    s.cycles.samples = job["samples"]
    s.cycles.max_bounces = 1
    s.cycles.transparent_max_bounces = 7
    s.cycles.use_denoising = True
    s.cycles.use_adaptive_sampling = False
    s.cycles.seed = 17
    s.frame_start = 1
    s.view_settings.view_transform = "Standard"
    s.render.resolution_percentage = 100
    s.render.resolution_x, s.render.resolution_y = job["size"]
    s.render.fps = job["fps"]
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.use_persistent_data = True
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 0.225
    path = animate(s, job, root)
    report = audit(s, job)
    report["device"] = device
    report["motion"] = measure(path, job["fps"])
    (root / "curves.json").write_text(json.dumps(path), encoding="utf-8")
    print(json.dumps(report), flush=True)
    (root / "clearance.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if job.get("save") and not (root / "Stack.blend").exists():
        bpy.ops.wm.save_as_mainfile(filepath=str(root / "Stack.blend"), copy=True)
    for number in job.get("frames_to_render", range(1, job["frames"] + 1)):
        dest = root / f"F{number:04d}.png"
        if job.get("resume") and dest.is_file() and dest.read_bytes()[-8:-4] == b"IEND":
            continue
        s.frame_set(number)
        s.render.filepath = str(dest.with_suffix(".writing.png"))
        bpy.ops.render.render(write_still=True)
        Path(s.render.filepath).replace(dest)
        print(f"Plate {number} saved", flush=True)


if __name__ == "__main__":
    main()
