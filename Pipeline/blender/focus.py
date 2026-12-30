"""Two real camera moves for the R/01 exercise. All positions below are in mm."""

from math import radians

import bpy
from mathutils import Vector


def mm(x, y, z):
    return Vector((x, y, z)) * .001


def ramp(t):
    t = min(1.0, max(0.0, t))
    return t*t*t*(10 + t*(-15 + 6*t))


def shot(scene, name, start, end, lens, stop, track):
    """Move on a continuous path and focus along the optical axis, including during the pull."""
    lens_data = bpy.data.cameras.new(name)
    camera = bpy.data.objects.new(name, lens_data)
    scene.camera.users_collection[0].objects.link(camera)
    lens_data.lens, lens_data.sensor_width = lens, 36
    lens_data.clip_start, lens_data.clip_end = .001, 10
    dof = lens_data.dof
    dof.use_dof = True
    dof.aperture_blades, dof.aperture_rotation = 9, radians(14)
    dof.aperture_fstop = stop
    scene.timeline_markers.new(name, frame=start).camera = camera
    # A handle beyond each end keeps the simulated exposure from stopping on the cut.
    for f in range(start - 1, end + 2):
        t = (f - start) / (end - start)
        eye, center, near, far, weight = track(t)
        view = (center - eye).normalized()
        camera.location = eye
        camera.rotation_euler = view.to_track_quat("-Z", "Y").to_euler()
        camera.keyframe_insert("location", frame=f)
        camera.keyframe_insert("rotation_euler", frame=f)
        a, b = (near - eye).dot(view), (far - eye).dot(view)
        if min(a, b) < lens * .001:
            raise ValueError("Focus target is inside the focal length")
        dof.focus_distance = 1 / ((1 - weight) / a + weight / b)
        lens_data.keyframe_insert("dof.focus_distance", frame=f)
    return camera


def detail(t):
    # The finder's blue glass and the engraving are on different planes.
    eye = mm(61 - 42*t, -197 - 10*t, 93 - 15*t)
    center = mm(23 - 12*t, -36, 64 - 7*t)
    return eye, center, mm(4, -53.55, 58.6), mm(43, -22.51, 70.15), 1 - ramp((t-.16)/.66)


def reveal(t):
    u = .39*t + .61*ramp(t)
    eye = mm(56 + 189*u, -501 - 53*u, 107 + 93*u)
    center = mm(-12*u, -12, 42)
    return eye, center, mm(4, -53, 37), mm(37, -22, 66), .47


def prepare(scene):
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Only the unsaved, generated sample can be used here.")
    scene.frame_start, scene.frame_end = 1, 96
    scene.render.fps, scene.render.fps_base = 24, 1
    scene.render.resolution_x, scene.render.resolution_y = 2048, 896
    scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, .44
    scene.render.filepath = "//dailies/R01-"
    scene.name = "R01 · Focus"
    scene.camera.name = "Still · 76 mm"
    scene.camera = shot(scene, "01 · Glass to engraving", 1, 48, 68, 6.3, detail)
    shot(scene, "02 · Arc", 49, 96, 73, 15, reveal)
    floor = bpy.data.materials["Cyclorama"].node_tree.nodes.get("Principled BSDF")
    floor.inputs["Base Color"].default_value = (.012, .023, .043, 1)
    floor.inputs["Roughness"].default_value = .31
    # Moving the reflected strip, not the exposure, takes the eye along the chamfer.
    strip = bpy.data.objects["Strip"]
    for frame, y in ((0, -3), (49, -79), (97, -139)):
        strip.location.y = .001*y
        strip.rotation_euler = (mm(4, -25, 36)-strip.location).to_track_quat("-Z", "Y").to_euler()
        strip.keyframe_insert("location", frame=frame)
        strip.keyframe_insert("rotation_euler", frame=frame)
    scene.frame_set(1)
