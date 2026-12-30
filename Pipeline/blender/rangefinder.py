"""Construct an original, editable metric camera for reproducible shot tests.

Run only in a factory-startup background process via 'saki.py sample' or 'saki.py film --demo'.
Dimensions in this file are millimetres. Mesh data and transforms use metres.
"""

from math import cos, pi, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def mm(values):
    return Vector(values) * 0.001


def finish(name, hexcode, metallic=0, roughness=0.32, coat=0.0):
    mat = bpy.data.materials.new(name)
    rgb = [int(hexcode[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    rgba = tuple(n / 12.92 if n < 0.04045 else ((n + 0.055) / 1.055) ** 2.4 for n in rgb) + (1,)
    mat.diffuse_color = rgba
    mat.metallic, mat.roughness = metallic, roughness
    if mat.node_tree is None:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    for key, value in [("Base Color", rgba), ("Metallic", metallic), ("Roughness", roughness),
                       ("Coat Weight", coat), ("Coat Roughness", 0.16)]:
        bsdf.inputs[key].default_value = value
    return mat


def collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def shape(name, vertices, faces, center, mat, bevel=0, smooth=False, angle=(0, 0, 0)):
    data = bpy.data.meshes.new(name)
    data.from_pydata([mm(v) for v in vertices], [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    group.objects.link(ob)
    ob.location, ob.rotation_euler = mm(center), angle
    data.materials.append(mat)
    if smooth:
        for face in data.polygons:
            face.use_smooth = True
    if bevel:
        b = ob.modifiers.new("Edge highlight", "BEVEL")
        b.width, b.segments, b.harden_normals = bevel * .001, 4, True
        b.limit_method = "ANGLE"
        b.angle_limit = radians(25)
        w = ob.modifiers.new("Broad planes", "WEIGHTED_NORMAL")
        w.keep_sharp = True
    return ob


def extrusion(name, outline, depth, center, mat, bevel=0, angle=(0, 0, 0)):
    n = len(outline)
    verts = [(x, y, h) for h in (-depth / 2, depth / 2) for x, y in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j+n, i+n))
    return shape(name, verts, faces, center, mat, bevel, angle=angle)


FRONT = (pi/2, 0, 0)
SIDE = (0, pi/2, 0)


def box(name, loc, size, mat, edge=.3, radius=0, angle=(0, 0, 0)):
    x, y, d = size[0]/2, size[1]/2, size[2]
    outline = [(x, y), (-x, y), (-x, -y), (x, -y)]
    if radius:
        outline = [(a*(x-radius) + radius*cos(i*pi/2+j*pi/48),
                    b*(y-radius) + radius*sin(i*pi/2+j*pi/48))
                   for i, (a, b) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]) for j in range(25)]
    ob = extrusion(name, outline, d, loc, mat, edge, angle)
    if radius:
        for face in list(ob.data.polygons)[2:]:
            face.use_smooth = True
    return ob


def lathe(name, loc, profile, mat, angle=(0, 0, 0), count=128, teeth=0):
    # Profile runs from the rear to the front on the exterior and back on the inside.
    verts, faces = [], []
    m = len(profile)
    for i in range(count):
        a = i * 2*pi / count
        for r, h in profile:
            r = r + (teeth if i % 4 in (1, 2) and r > profile[0][0] else 0)
            verts.append((r*cos(a), r*sin(a), h))
    for i in range(count):
        for j in range(m):
            k, p = (i+1) % count, (j+1) % m
            faces.append((i*m+j, k*m+j, k*m+p, i*m+p))
    return shape(name, verts, faces, loc, mat, smooth=not teeth, angle=angle)


def rim(name, loc, r, inner, d, mat, bevel=.12, angle=FRONT, grooves=0):
    b, z = min(bevel, d*.38, (r-inner)*.38), d/2
    profile = [(r-b, -z), (r-.28*b, -z+.28*b), (r, -z+b), (r, z-b),
               (r-.28*b, z-.28*b), (r-b, z), (inner+b, z), (inner, z-b),
               (inner, -z+b), (inner+b, -z)]
    return lathe(name, loc, profile, mat, angle, grooves*4 if grooves else 128, .26 if grooves else 0)


def disc(name, loc, r, depth, mat, angle=FRONT, bevel=.12, n=96):
    outline = [(cos(i*2*pi/n)*r, sin(i*2*pi/n)*r) for i in range(n)]
    ob = extrusion(name, outline, depth, loc, mat, min(depth*.38, bevel), angle)
    for p in list(ob.data.polygons)[2:]:
        p.use_smooth = True
    return ob


def lettering(name, word, loc, size, mat, angle=FRONT, tracking=1.1):
    text = bpy.data.curves.new(name, type="FONT")
    text.body = word
    text.size = size*.001
    text.space_character = tracking
    text.align_x = "CENTER"
    text.align_y = "CENTER"
    text.extrude = .000026
    text.resolution_u = 7
    text.materials.append(mat)
    ob = bpy.data.objects.new(name, text)
    group.objects.link(ob)
    ob.location, ob.rotation_euler = mm(loc), angle
    return ob


def housing():
    global group
    group = collection("01  Housing")
    box("Chassis", (0, 0, 40), (133, 41, 72), black, 1.6, 10)
    box("Enamel wrap", (0, 0, 34), (135, 42, 54), ocean, .9, 10)
    box("Base", (0, 0, 4), (135, 42, 6.8), silver, 1, 10)
    box("Top gasket", (0, 0, 61.45), (134.6, 41.8, 1.2), black, .1, 10)
    box("Top cover", (0, 0, 70.3), (135, 42, 16.8), silver, 1.05, 10)
    box("Lower piping", (0, 0, 7.7), (135, 42, .55), gold, .1, 10)
    for x in (-50, 50):
        box("Foot", (x, 0, .45), (17, 20, .9), black, .24, 4)
        disc("Base screw", (x, 0, 78.7), 1.36, .24, edge, (0, 0, 0))
    for side in (-1, 1):
        disc("Lug", (67.3*side, 0, 57), 3.8, 2.6, edge, SIDE, .42)
        disc("Pin", (69*side, 0, 57), 2.48, 2.25, gold, SIDE)
        box("Strap anchor", (70.2*side, 0, 57), (3, 6.2, 5.2), metal, .85)
        box("Strap slot", (71.65*side, 0, 57), (.24, 3, 2.1), black, .08)
    box("Grip", (-47.6, -18.5, 34.1), (30, 18, 52.5), forest, 2.7, 7.8)
    for i in range(10):
        x = -54.1+i*1.43
        box("Grip flute", (x, -27.5, 34.1), (.54, .62, 44.2), ocean, .245)
    for x in (-24.6, 28.2):
        disc("Shoulder stud", (x, -21, 56.2), 1.05, .54, gold)
    lettering("Wordmark", "SAKI", (-14.5, -21.03, 71), 8.86, black, tracking=1.27)
    lettering("Series", "R   /   01", (49.1, -21.028, 16), 3.6, ivory)
    box("Level", (49, -21.09, 20), (11.4, .45, .38), gold, .11)
    # Rear door and controls remain modelled in the reverse view.
    box("Film door", (0, 20.25, 33.9), (108, 2.4, 49), forest, .48)
    box("Memo slot", (0, 21.4, 34), (41, 1.1, 32), metal, .38)
    box("Memo", (0, 22.03, 34), (37.4, .32, 28.4), ivory, .11)
    lettering("Film", "S  /  400", (0, 22.22, 34), 6, black, (pi/2, 0, pi))
    box("Rear eyepiece", (42, 21.5, 70.4), (20, 13, 5), black, .85, 2.4, FRONT)
    box("Rear optic", (42, 24, 70.4), (14, 8, .8), glass, .26, 1.1, FRONT)
    disc("Tripod mount", (0, 0, .62), 6, .5, metal, (0, 0, 0))
    disc("Recess", (0, 0, .36), 2.7, .1, black, (0, 0, 0))


def controls():
    global group
    group = collection("02  Finder and controls")
    for x, w, h in [(43, 23, 12.9), (19, 11, 10)]:
        box("Finder bezel", (x, -21.12, 70.15), (w, h, 1.3), metal, .3, 2.1, FRONT)
        box("Finder gasket", (x, -21.85, 70.15), (w-1.2, h-1.2, .5), black, .12, 1.7, FRONT)
        box("Finder glass", (x, -22.15, 70.15), (w-3.5, h-3.7, .68), glass, .24, 1.1, FRONT)
        rim("Inner lens", (x, -22.5, 70.15), h*.281, h*.248, .11, tint)
        disc("Finder pupil", (x, -22.51, 70.15), h*.21, .12, optic)
    for i in range(7):
        box("Light meter", (-52.7+1.62*i, -21.04, 70.15), (.72, .45, 6.4), metal, .18)
    disc("Indicator inset", (46, -21.15, 48), 3.05, .68, gold)
    disc("Self timer", (46, -21.5, 48), 2.42, .68, orange, bevel=.28)
    box("Accessory mount", (0, 3, 79.17), (21, 18, 1), black, .35)
    for side in (-1, 1):
        box("Shoe rail", (9*side, 3, 80.6), (2, 17.8, 2.7), metal, .25)
        box("Shoe lip", (7.9*side, 3, 81.98), (4.2, 17.8, .8), edge, .15)
    for x in (-3, 0, 3):
        disc("Flash contact", (x, 3, 79.72), 1.12, .5, gold, (0, 0, 0))
    zup = (0, 0, 0)
    for x, y, r, count in [(-31, 4, 11.2, 12), (43, 1, 13.6, 16)]:
        disc("Dial seat", (x, y, 79), r+.5, .97, black, zup)
        rim("Knurled dial", (x, y, 82.3), r, r-2, 5.8, edge, .48, zup, 68)
        disc("Dial insert", (x, y, 82.9), r-1.1, 4.6, metal, zup)
        rim("Index ring", (x, y, 85.18), r-4.65, r-4.82, .16, gold, .03, zup)
        for i in range(count):
            a = i*2*pi/count
            rad = r-2.94
            t = (0, 0, a)
            box("Dial index", (x-rad*sin(a), y+rad*cos(a), 85.246),
                (.52, 1.68, .1), orange if not i else ivory, .02, angle=t)
        lettering("Dial label", "ISO" if x>0 else "A", (x, y, 85.23), 3.9, ivory, zup)
    disc("Release mount", (-52, -6, 79), 7.8, 2.2, metal, zup, .4)
    rim("Shutter trim", (-52, -6, 80.35), 7, 5.55, 1.35, gold, .2, zup)
    disc("Release", (-52, -6, 81.65), 5.58, 3.7, orange, zup, .92)
    box("Winder", (-44, 12, 80.2), (27, 5, 2.7), edge, .48, 2)
    box("Wind tip", (-56, 12, 80.45), (10, 6, 3.2), black, .9, 2)


def optics():
    global group
    group = collection("03  Lens barrel")
    x, z = 4, 36.6
    def band(name, center, r, inner, depth, mat, b=.18, grooves=0):
        return rim(name, (x, -center, z), r, inner, depth, mat, b, FRONT, grooves)

    disc("Bayonet seat", (x, -22.75, z), 31.45, 4.35, metal, bevel=.58, n=144)
    band("Bayonet", 24.6, 31.48, 27, 1.1, edge)
    band("Seal", 25.6, 28.8, 26.4, 1.4, black)
    band("Barrel", 38.5, 26.62, 16.5, 28, metal, .44)
    band("Iris scale", 29.4, 27.6, 26, 5.95, metal)
    band("Pearl band", 32.6, 27.36, 26, .64, gold, .11)
    for i in range(20):
        a = i*2*pi/20
        lettering("Aperture", ["1.8","2.8","4","5.6","8","11","16","22","A","•"][i % 10],
                  (x+27.61*sin(a), -29.4, z+27.61*cos(a)), 2.95,
                  orange if i % 10==8 else ivory, (0, a, 0))
    band("Focus knurl", 39.6, 29.35, 26.1, 11.3, black, .56, 118)
    band("Focus rim A", 33.8, 29.42, 26, 1.24, metal)
    band("Focus rim B", 45.5, 29.42, 26, 1.22, metal)
    band("Enamel index", 47.6, 28.36, 26, 2.86, ocean)
    band("Barrel shoulder", 50.9, 28.25, 26, 3.55, metal)
    band("Filter thread", 53, 28.34, 25.8, 1.4, edge)
    band("Filter lip", 53.65, 27.94, 25.3, 1.18, black)
    band("Engraved ring", 52.84, 25.8, 18.95, 1.35, metal)
    band("Brass thread", 53.42, 19.55, 19.28, .38, gold, .05)
    for i in range(5):
        band("Internal baffle", 52.37-i*.88, 19.35-i*.48, 18.5-i*.48, 1, black, .1)
    for i in range(3):
        band("Outer concentric", 53.52, 25.28-i*.3, 25.13-i*.3, .12, black, .03)
    # Convex clear coating over layered, tinted optics. The blades remain visible.
    disc("Iris well", (x, -38.8, z), 16.89, 2, black)
    for i in range(9):
        a = i*2*pi/9
        points = [(6.6, -3.85), (14, -8.3), (16.2, 1.3), (8.05, 3.15)]
        extrusion("Blade", points, .12, (x, -40.06, z), iris, .022, (pi/2, -a, 0))
    disc("Aperture depth", (x, -40.45, z), 6.85, .56, pupil)
    band("Coating A", 42, 14.55, 14.3, .18, tint)
    band("Coating B", 43.06, 13.22, 13, .18, edge)
    band("Internal reflection", 43.65, 15.96, 14.9, .9, glass)
    band("Seat", 43.97, 17.4, 15.89, 7.3, black)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=40, location=mm((x,-45.1,z)))
    ob = bpy.context.active_object
    group.objects.link(ob)
    for col in list(ob.users_collection):
        if col != group:
            col.objects.unlink(ob)
    ob.name = "Optical coating"
    for v in ob.data.vertices:
        v.co.x *= .01645
        v.co.y *= .00373
        v.co.z *= .01645
    for face in ob.data.polygons:
        face.use_smooth = True
    ob.data.materials.append(coat)
    for word, flip in [("S A K I    O P T I C S", 1), ("3 5 m m     1 : 1 . 8", -1)]:
        for i, c in enumerate(word):
            a = (i-(len(word)-1)*.5)*.086
            if c.strip():
                lettering("Lens script", c, (x+22*sin(a), -53.55, z+flip*22*cos(a)), 2.63,
                          ivory, (pi/2, flip*a, 0))
    for side in (-1,1):
        disc("Mount index", (x+side*22.46, -53.56, z), .95, .18, orange if side>0 else gold)


def look_at(ob, target):
    ob.rotation_euler = (mm(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def studio():
    global group
    group = collection("04  Studio · not for export")
    s = bpy.context.scene
    curve = [(-600, 0), (110, 0)] + [(110+95*sin(i*pi/48),95-95*cos(i*pi/48))
                                     for i in range(1,25)] + [(205, 600)]
    shape("Sweep", [(x,y,z) for (y,z) in curve for x in (-1000,1000)],
          [(k,k+1,k+3,k+2) for k in range(0,len(curve)*2-2,2)], (0,0,0), floor, smooth=True)
    s.world = bpy.data.worlds.new("Studio ambient")
    if s.world.node_tree is None:
        s.world.use_nodes = True
    bg = s.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (.44, .56, .68, 1)
    bg.inputs[1].default_value = .17
    for title, loc, target, width, height, power, color in [
        ("Softbox", (-168,-154,244), (0,0,42), 193,168, 2.72,(1,.9,.8)),
        ("Strip", (212,-59,117), (15,-4,36), 51,184, .64,(.77,.91,1)),
        ("Rim", (-28,102,196), (0,0,57), 216,61, 1.89,(.81,.94,1)),
        ("Lens line", (-123,-146,72), (4,-47,36), 23,99, .16,(.8,.93,1)),
        ("Coating line", (-115,-200,126), (4,-47,36), 92,16, .075,(.48,.95,1)),
    ]:
        data = bpy.data.lights.new(title, "AREA")
        ob = bpy.data.objects.new(title, data)
        group.objects.link(ob)
        ob.location = mm(loc)
        data.shape, data.size, data.size_y = "RECTANGLE", width/1000, height/1000
        data.energy, data.color = power, color
        look_at(ob, target)
    cam = bpy.data.objects.new("Product · 76mm", bpy.data.cameras.new("Rangefinder shot"))
    group.objects.link(cam)
    cam.data.lens, cam.data.clip_start = 76, .001
    cam.location = mm((196,-372,172))
    look_at(cam, (0,-5,39))
    s.camera = cam
    s.render.engine = 'CYCLES'
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = 'AgX - Medium High Contrast'
    s.render.resolution_x, s.render.resolution_y = 1536, 960
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGB'
    s.cycles.samples = 64
    s.cycles.seed = 7
    s.cycles.max_bounces = 10
    s.cycles.transmission_bounces = 8
    s.cycles.sample_clamp_indirect = 3
    s.cycles.use_adaptive_sampling = False
    s.unit_settings.system = "METRIC"
    s.unit_settings.length_unit = "MILLIMETERS"
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.clip_start = .0008
            area.spaces.active.region_3d.view_distance = .275
            area.spaces.active.region_3d.view_location = mm((0,0,40))
            area.spaces.active.region_3d.view_perspective = 'CAMERA'


if __name__ == "__main__":
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("This sample builds in an empty background process only.")
    out = Path(sys.argv[sys.argv.index("--")+1]).resolve()
    if out.exists() or out.suffix != ".blend":
        raise ValueError("Supply a new .blend path.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ocean = finish("Petrol lacquer", "14605C", .24, .31, .35)
    forest = finish("Grip", "133438", .08, .54)
    silver = finish("Satin aluminium", "E1D5B9", .68, .35)
    gold = finish("Warm brass", "E5AE5A", .82, .25)
    black = finish("Graphite", "181F28", .14, .43)
    metal = finish("Gunmetal", "34404A", .72, .29)
    edge = finish("Edge steel", "9AA4A8", .86, .24)
    ivory = finish("Paint", "FFF0D6", .15, .38)
    orange = finish("Vermilion", "FF5524", .25, .22, .48)
    glass = finish("Blue optic", "195564", .31, .12, .3)
    optic = finish("Midnight", "06102A", .28, .12, .35)
    pupil = finish("Pupil", "050A15", 0, .81)
    pupil.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = .03
    tint = finish("Tungsten ring", "78CDC4", .7, .22)
    iris = finish("Diaphragm", "26354C", .52, .31)
    floor = finish("Cyclorama", "6F8795", .08, .55)
    coat = finish("Optical coat", "BAE6FF", 0, .018, .11)
    shader = coat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Transmission Weight"].default_value = 1
    shader.inputs["IOR"].default_value = 1.43
    shader.inputs["Thin Film Thickness"].default_value = 316
    shader.inputs["Thin Film IOR"].default_value = 1.65
    housing()
    controls()
    optics()
    studio()
    if sys.argv[sys.argv.index("--")+2:] == ["--focus"]:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from focus import prepare
        prepare(bpy.context.scene)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.wm.save_as_mainfile(filepath=str(out), check_existing=True)
    print("SAKI_SAMPLE_SAVED", out)
