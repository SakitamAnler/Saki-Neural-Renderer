"""Build a small original wind chime from profiles, curves and instanced details."""

from __future__ import annotations

import json
import random
import sys
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motion import cue


def put(name, data, group, parent=None, at=(0, 0, 0)):
    ob = bpy.data.objects.new(name, data)
    group.objects.link(ob)
    ob.parent = parent
    ob.location = at
    return ob


def metal(name, colour, amount=0, rough=0.36, *, enamel=None, scale=34, glow=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*colour, 1)
    m.use_nodes = True
    graph = m.node_tree
    b = next(n for n in graph.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = amount
    if glow:
        b.inputs["Emission Color"].default_value = (*colour, 1)
        b.inputs["Emission Strength"].default_value = glow
    if enamel:
        add = graph.nodes.new
        link = graph.links.new
        n = add("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 4.0
        ramp = add("ShaderNodeValToRGB")
        a, c = ramp.color_ramp.elements
        a.position = 0.32
        c.position = 0.72
        a.color = (*colour, 1)
        c.color = (*enamel, 1)
        link(n.outputs[0], ramp.inputs[0])
        link(ramp.outputs[0], b.inputs[0])
        bump = add("ShaderNodeBump")
        bump.inputs["Distance"].default_value = 0.00055
        bump.inputs["Strength"].default_value = 0.25
        link(n.outputs[0], bump.inputs["Height"])
        link(bump.outputs[0], b.inputs["Normal"])
        n.location = (-790, -60)
        ramp.location = (-515, 150)
        bump.location = (-515, -215)
    return m


def lathe(group, parent, name, mat, profile, sides=80, at=(0, 0, 0)):
    verts = []
    quads = []
    for i, (z, r) in enumerate(profile):
        for j in range(sides):
            t = j * tau / sides
            verts.append((r * cos(t), r * sin(t), z))
            if i:
                a, b = i * sides + j, i * sides + (j + 1) % sides
                quads.append((a - sides, b - sides, b, a))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], quads)
    mesh.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
    return put(name, mesh, group, parent, at)


def bead(group, parent, name, mat, at, r):
    profile = [(-cos(j * pi / 16), max(0.0001, sin(j * pi / 16))) for j in range(17)]
    b = lathe(group, parent, name, mat, profile, 24, at=at)
    b.scale = r
    return b


def collar(group, parent, mat, r, z, w):
    lathe(
        group,
        parent,
        "Burnished fillet",
        mat,
        [(z + w * sin(j * tau / 12), r + w * cos(j * tau / 12)) for j in range(13)],
    )


def filament(group, parent, name, mat, r, paths):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = r
    data.bevel_resolution = 1
    data.resolution_u = 2
    data.materials.append(mat)
    for path in paths:
        s = data.splines.new("POLY")
        s.points.add(len(path) - 1)
        for p, (x, y, z, taper) in zip(s.points, path, strict=True):
            p.co = (x, y, z, 1)
            p.radius = taper
    return put(name, data, group, parent)


def body(base, orn, root, rod, brass, silk):
    # Continuous inner and outer profiles. The rim stays hollow in the underside shot.
    glaze = metal(
        "Midnight enamel",
        (0.006, 0.023, 0.049),
        0.58,
        0.286,
        enamel=(0.046, 0.204, 0.19),
        scale=11,
    )
    inner = metal("Oxidised bronze", (0.18, 0.05, 0.014), 0.86, 0.28)
    ceramic = metal("Pearl blossom", (0.89, 0.77, 0.53), 0.28, 0.24)
    bowl = [
        (0.065, 0.002),
        (0.058, 0.056),
        (0.043, 0.114),
        (0.011, 0.158),
        (-0.049, 0.178),
        (-0.119, 0.191),
        (-0.153, 0.217),
        (-0.163, 0.239),
        (-0.166, 0.246),
        (-0.158, 0.247),
        (-0.143, 0.233),
        (-0.129, 0.216),
        (-0.105, 0.203),
        (-0.06, 0.195),
        (-0.023, 0.192),
    ]
    bowl.extend(
        [
            (-0.023 + 0.174 * sin(t * pi / 36), 0.019 + 0.173 * cos(t * pi / 36))
            for t in range(1, 19)
        ]
    )
    bowl.append((0.151, 0.001))
    lathe(base, root, "Open bell", glaze, [(0.19 + z, r) for z, r in bowl], 128)
    for z, r, w in [
        (0.029, 0.245, 0.0054),
        (0.038, 0.238, 0.0031),
        (0.074, 0.209, 0.0026),
        (0.081, 0.206, 0.0013),
        (0.172, 0.192, 0.0014),
        (0.292, 0.135, 0.0021),
        (0.314, 0.104, 0.004),
        (0.34, 0.044, 0.008),
    ]:
        collar(orn, root, brass, r, z, w)
    lathe(
        base,
        root,
        "Lotus boss",
        brass,
        [(0.339, 0.043), (0.355, 0.04), (0.362, 0.022), (0.358, 0.001)],
    )
    filament(
        base,
        root,
        "Eyelet",
        brass,
        0.0075,
        [
            [
                (0.037 * cos(j * tau / 48), 0, 0.39 + 0.037 * sin(j * tau / 48), 1.0)
                for j in range(49)
            ]
        ],
    )
    filament(
        base,
        root,
        "Braided cord",
        silk,
        0.0042,
        [
            [
                (
                    0.0042 * sin(j * 0.59 + a),
                    0.0042 * cos(j * 0.59 + a),
                    0.417 + j * 0.006,
                    1.0,
                )
                for j in range(130)
            ]
            for a in (0, pi)
        ],
    )
    garland = []
    for side in (-1, 1):
        garland.append(
            [
                (
                    0.197 * cos(t),
                    0.197 * sin(t),
                    0.126 + side * 0.033 * sin(t * 6),
                    0.87,
                )
                for t in (i * tau / 360 for i in range(361))
            ]
        )
    filament(orn, root, "Incised waves", brass, 0.00165, garland)
    for j in range(12):
        a = j * tau / 12
        for k in range(5):
            t = tau * k / 5 + 0.19 * j
            b = bead(
                orn,
                root,
                "Enamel plum",
                ceramic if not j % 2 else brass,
                (
                    0.195 * cos(a) - 0.014 * sin(t) * sin(a),
                    0.195 * sin(a) + 0.014 * sin(t) * cos(a),
                    0.126 + 0.014 * cos(t),
                ),
                (0.0082, 0.0048, 0.012),
            )
            b.rotation_euler = (0, t, a + pi / 2)
        bead(
            orn,
            root,
            "Stamen",
            brass,
            (0.201 * cos(a), 0.201 * sin(a), 0.126),
            (0.0065,) * 3,
        )
    scales = []
    for j in range(24):
        a = j * tau / 24
        scales.append(
            [
                (
                    (0.020 + 0.173 * cos(t)) * cos(a),
                    (0.020 + 0.173 * cos(t)) * sin(a),
                    0.167 + 0.174 * sin(t),
                    0.25 + 0.75 * sin(pi * t / 1.49),
                )
                for t in (k * 0.047 for k in range(3, 31))
            ]
        )
    filament(orn, root, "Fluting", brass, 0.0016, scales)
    lathe(base, rod, "Clapper pin", inner, [(-0.101, 0.005), (0.035, 0.005)], 16)
    bead(base, rod, "Hammer", brass, (0, 0, -0.092), (0.041, 0.041, 0.024))
    bead(base, rod, "Cinnabar", silk, (0, 0, -0.137), (0.023, 0.023, 0.026))
    lathe(
        base,
        rod,
        "Ferrule",
        brass,
        [
            (-0.186, 0.031),
            (-0.179, 0.033),
            (-0.173, 0.031),
            (-0.151, 0.016),
            (-0.147, 0.009),
        ],
    )
    collar(orn, rod, brass, 0.034, -0.181, 0.0027)


def tassels(groups, rod, silk, rng):
    coarse, fine = groups
    light = metal("Scarlet", (0.72, 0.028, 0.006), 0.06, 0.36)
    dusk = metal("Crimson silk", (0.19, 0.003, 0.009), 0.08, 0.39)
    lathe(
        coarse,
        rod,
        "Block-in",
        silk,
        [
            (-0.51, 0.001),
            (-0.50, 0.047),
            (-0.45, 0.043),
            (-0.31, 0.031),
            (-0.20, 0.027),
            (-0.181, 0.029),
        ],
        20,
    )
    for n, thread in enumerate([silk, dusk, light, silk]):
        locks = []
        for j in range(42):
            a = j * tau / 42 + n * 0.087 + rng.uniform(-0.03, 0.03)
            radius = rng.uniform(0.55, 1.0)
            length = rng.uniform(0.302, 0.35)
            drift = 0.023 * cos(a * 3) + rng.uniform(-0.003, 0.01)
            path = []
            for k in range(17):
                t = k / 16
                b = a - 0.27 * t
                r = radius * (0.026 + 0.015 * t * t) + drift * t * t * 0.54
                path.append(
                    (
                        r * cos(b) + 0.034 * sin(t * 4) * t * t,
                        r * sin(b) - 0.014 * t * t,
                        -0.173 - t * length,
                        1.0 - t**6 * 0.94,
                    )
                )
            locks.append(path)
        filament(fine, rod, "Twisted silk", thread, 0.0025, locks)


def cedar(group, base, scale, leaf, cap, rng):
    """Windward branch fans, with an irregular cap of snow on every second tier."""
    verts, faces, materials = [], [], []
    for tier in range(14):
        z = 1.0 - tier * 0.126
        size = 0.046 + tier * 0.025
        for j in range(10):
            a = (j + rng.random() * 0.46) * tau / 10 + tier * 0.82
            r = size * rng.uniform(0.78, 1.28)
            t = Vector((cos(a), sin(a), 0))
            u = Vector((-sin(a), cos(a), 0))
            point = Vector((0.035 * z * z, 0, z))
            width = r * 0.34
            index = len(verts)
            for v in [
                point + Vector((0, 0, 0.028)),
                point + t * r * 0.6 + u * width + Vector((0, 0, -0.09)),
                point + t * r * 0.6 - u * width + Vector((0, 0, -0.083)),
                point + t * r + Vector((0, 0, -0.104 - 0.13 * rng.random())),
                point + t * r * 0.6 + Vector((0, 0, -0.016)),
            ]:
                verts.append(v * scale)
            for k, x, y in [(0, 1, 4), (0, 4, 2), (1, 3, 4), (2, 4, 3)]:
                faces.append((index + k, index + x, index + y))
                materials.append(int(rng.random() < 0.38))
    mesh = bpy.data.meshes.new("Snow-covered boughs")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(leaf)
    mesh.materials.append(cap)
    for p, m in zip(mesh.polygons, materials, strict=True):
        p.material_index = m
    put("Cedar", mesh, group, at=base)


def stage(group, rng):
    maple = metal("Pillar", (0.092, 0.016, 0.007), 0.25, 0.37)
    indigo = metal("Eaves", (0.014, 0.018, 0.027), 0.13, 0.45)
    amber = metal("Paper lantern", (1.0, 0.347, 0.077), glow=4.5)
    distant = metal(
        "Ice", (0.026, 0.081, 0.153), glow=1.0, enamel=(0.267, 0.454, 0.552), scale=3.0
    )
    for i in range(6):
        x = -1.69 - 0.024 * i
        y = 2.52 + i * 1.66
        lathe(
            group, None, "Vermilion", maple, [(-3.0, 0.15), (2.0, 0.15)], 28, (x, y, 0)
        )
        for z in (0.65, 0.712, -0.9):
            lathe(
                group,
                None,
                "Trim",
                indigo,
                [(z - 0.017, 0.155), (z + 0.017, 0.155)],
                28,
                (x, y, 0),
            )
        point = (x + 0.31, y, 0.436 + 0.085 * i)
        lathe(
            group,
            None,
            "Warmth",
            amber,
            [
                (-0.17, 0.061),
                (-0.14, 0.082),
                (-0.10, 0.094),
                (0.10, 0.094),
                (0.14, 0.082),
                (0.17, 0.061),
            ],
            32,
            point,
        )
        for z in (-0.174, 0.174):
            lathe(
                group,
                None,
                "Casing",
                indigo,
                [(z - 0.015, 0.08), (z + 0.015, 0.08)],
                20,
                point,
            )
        lathe(group, None, "Cord", indigo, [(0.17, 0.004), (2.0, 0.004)], 8, point)
    wall = lathe(group, None, "Blue pass", distant, [(-6, 11), (6, 11)], 96)
    for poly in wall.data.polygons:
        poly.flip()
    pine = metal("Blue spruce", (0.009, 0.027, 0.054), glow=0.87)
    slate = metal("Twilit needles", (0.029, 0.082, 0.14), glow=0.86)
    cap = metal("Sky on snow", (0.132, 0.244, 0.39), glow=0.72)
    for i in range(32):
        x = rng.uniform(-6, 6)
        y = rng.uniform(3.3, 10.0)
        z = rng.uniform(-1.8, 0.35)
        cedar(
            group,
            (x, y, z),
            rng.uniform(0.88, 1.8),
            pine if y < 6.4 else slate,
            cap,
            rng,
        )
    lights = []
    for j in range(65):
        x = rng.choice([1, -1]) * rng.uniform(0.52, 4.3)
        y = rng.uniform(2.1, 7.6)
        z = rng.uniform(-1.37, 1.62)
        scale = rng.uniform(0.008, 0.044)
        lights.append((x, y, z, scale))
    for x, y, z, size in lights:
        bead(group, None, "Distant lamp", amber, (x, y, z), (size,) * 3)
    ice = metal("Flakes", (0.56, 0.79, 1.0), glow=0.5)
    drift = put("Wind", None, group)
    for i in range(187):
        scale = rng.uniform(0.0014, 0.007)
        x = rng.uniform(-2.0, 2.0)
        y = rng.uniform(-1.24, 2.5)
        if y < 0.3 and abs(x) < 0.5:
            y += 2.0
        z = rng.uniform(-1.0, 1.75)
        particle = bead(
            group, drift, "Flurry", ice, (x, y, z), (scale, scale, scale * 0.66)
        )
        particle.rotation_euler = (rng.random() * pi, 0, rng.random() * pi)
    return drift


def area(group, xyz, target, rgb, energy, w, h):
    data = bpy.data.lights.new("Reflection", "AREA")
    data.shape = "RECTANGLE"
    data.size = w
    data.size_y = h
    data.energy = energy
    data.color = rgb
    light = put("Softbox", data, group, at=xyz)
    light.rotation_euler = (
        (Vector(target) - light.location).to_track_quat("-Z", "Y").to_euler()
    )


def key(obj, prop, value, f):
    setattr(obj, prop, value)
    obj.keyframe_insert(prop, frame=f)


def create(scene, job):
    def group(name):
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        return c

    base = group("Chime")
    mesh, fibres, orn, winter = map(
        group, ["Silk mesh", "Silk filaments", "Gilding", "Snowlight"]
    )
    mesh.hide_render = True
    mesh.hide_viewport = True
    rng = random.Random(728)
    brass = metal(
        "Hammered gilt",
        (0.96, 0.513, 0.144),
        0.87,
        0.24,
        enamel=(0.44, 0.156, 0.028),
        scale=64,
    )
    silk = metal("Knotted silk", (0.46, 0.007, 0.009), 0.06, 0.396)
    pivot = put("Eave hook", None, base, at=(0, 0, 0.42))
    root = put("Canopy", None, base, pivot, (0, 0, -0.42))
    pendulum = put("Clapper", None, base, root, (0, 0, 0.092))
    rod = put("Striker", None, base, pendulum, (0, 0, -0.092))
    body(base, orn, root, rod, brass, silk)
    tassels((mesh, fibres), rod, silk, rng)
    drift = stage(winter, rng)
    world = bpy.data.worlds.new("Twilight")
    scene.world = world
    world.color = (0.013, 0.024, 0.065)
    for xyz, rgb, e, w, h in [
        ((-0.75, -0.87, 0.72), (1.0, 0.695, 0.39), 34, 0.52, 0.88),
        ((0.74, -0.65, 0.22), (0.41, 0.65, 1.0), 21, 0.29, 0.85),
        ((-0.47, 0.6, 0.45), (0.51, 0.82, 1.0), 73, 0.16, 1.23),
        ((0.48, 0.29, 0.59), (1.0, 0.54, 0.19), 69, 0.22, 0.57),
        ((0.086, -0.37, -0.73), (1.0, 0.34, 0.11), 6, 0.69, 0.12),
    ]:
        area(base, xyz, (0, 0, 0.09), rgb, e, w, h)
    lens = bpy.data.cameras.new("Portrait")
    lens.lens = 83
    lens.sensor_fit = "HORIZONTAL"
    lens.sensor_width = 36
    lens.dof.use_dof = True
    lens.dof.aperture_blades = 9
    lens.dof.aperture_fstop = 0.30
    lens.dof.focus_object = put("Focus on enamel", None, base, root, (0, -0.194, 0.126))
    scene.camera = eye = put("Bell camera", lens, base)
    scene.frame_start = 1
    scene.frame_end = job["frames"] + job.get("handle", 0)
    scene.render.fps = job["fps"]
    scene.render.engine = "CYCLES"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = job["size"]
    scene.cycles.max_bounces = 3
    scene.cycles.samples = 48
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.35
    # Both pendulums share the suspension point, but the clapper trails the shell.
    for frame in range(1, scene.frame_end + 1):
        t = (frame - 1) / (job["frames"] - 1)
        main = min(t, 1.0)
        u = cue(main, (job["frames"] - 1) / job["fps"])
        into = min(
            1.0, max(0.0, (frame - job["frames"]) / max(1, job.get("handle", 0)))
        )
        drift_in = cue(into, max(1, job.get("handle", 0)) / job["fps"])
        w = t * 3.28 * pi
        key(
            pivot,
            "rotation_euler",
            (0.037 * cos(w * 0.83), 0.105 * sin(w), -0.42 + 0.62 * u),
            frame,
        )
        key(
            pendulum,
            "rotation_euler",
            (0.072 * sin(w), 0.187 * sin(w - 0.82) + 0.038 * sin(2.86 * w), 0.25 * u),
            frame,
        )
        tilt = -0.22 + 0.368 * u + 0.234 * drift_in
        distance = 6.58 - 0.44 * u + 0.47 * drift_in
        at = Vector((distance * sin(tilt), -distance * cos(tilt), 0.36 - 0.534 * u))
        target = Vector((-0.255 + 0.054 * u + 0.249 * drift_in, 0, -0.051 + 0.006 * u))
        key(eye, "location", at, frame)
        key(
            eye,
            "rotation_euler",
            (target - at).to_track_quat("-Z", "Y").to_euler(),
            frame,
        )
        key(drift, "location", (-0.723 * t, 0, -1.2 * t), frame)
    scene.frame_set(job["frames"])


if __name__ == "__main__":
    if (
        not bpy.app.background
        or "--factory-startup" not in sys.argv
        or bpy.data.filepath
    ):
        raise ValueError("Create the example in a fresh Blender process")
    job_file = Path(sys.argv[sys.argv.index("--") + 1])
    job = json.loads(job_file.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    create(bpy.context.scene, job)
    bpy.ops.wm.save_as_mainfile(
        filepath=str(job_file.parent / "windbell.blend"), copy=True
    )
