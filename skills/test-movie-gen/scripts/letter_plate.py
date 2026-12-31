"""Composite camera-projected lettering below an optional animated holdout."""

from __future__ import annotations

import math

import numpy as np
from lettering import compose, project
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


def homography(corners):
    """Require a convex screen plane, in TL, TR, BL, BR order."""
    points = np.array([corners[i] for i in (0, 1, 3, 2)], dtype=float)
    u = np.roll(points, -1, axis=0) - points
    v = np.roll(u, -1, axis=0)
    if np.min(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) < 1e-7:
        raise ValueError("Title plane is tiny, folded, reversed or degenerate")
    left = []
    right = []
    for (u, v), (x, y) in zip(
        [(-1, -0.5), (1, -0.5), (-1, 0.5), (1, 0.5)], corners, strict=True
    ):
        left.extend(
            [[u, v, 1, 0, 0, 0, -x * u, -x * v], [0, 0, 0, u, v, 1, -y * u, -y * v]]
        )
        right.extend((x, y))
    if np.linalg.cond(left) > 1e7:
        raise ValueError("Unstable title projection")
    return np.linalg.solve(left, right)


def project_through(text, size, tracking, stretch, corners, height):
    """Project the type into an animated quadrilateral measured from a 3D camera."""
    a, b, c, d, e, f, g, h = homography(corners)
    for kind, path in project(text, (0, 0), height, tracking=tracking, stretch=stretch):
        if any(1 + g * u + h * v < 0.08 for u, v in path):
            raise ValueError(
                "Title crosses the camera. Reduce intro.height or adjust the plane."
            )
        points = [
            (
                size[0] * (a * u + b * v + c) / (1 + g * u + h * v),
                size[1] * (d * u + e * v + f) / (1 + g * u + h * v),
            )
            for u, v in path
        ]
        yield kind, points


def sign(
    text,
    size,
    *,
    x,
    y,
    width,
    yaw=0,
    roll=0,
    tracking=117,
    stretch=1.0,
    height_limit=0.52,
    plane=None,
    magnification=1.0,
):
    """Generate a supersampled coverage pass. Flat fills are composed last."""
    w, h = size
    first = compose(text, tracking)[0] * stretch / 1000.0
    height = min(width * w / first, h * height_limit)
    paths = (
        list(project_through(text, size, tracking, stretch, plane, magnification))
        if plane is not None
        else list(project(text, (w * x, h * y), height, yaw, roll, tracking, stretch))
    )
    all_xy = [pt for _, p in paths for pt in p]
    xs, ys = zip(*all_xy, strict=True)
    if plane is None:
        # Fit the *projected* outline, keeping the requested anchor.
        cx, cy = w * x, h * y
        s = min(
            1.0,
            (cx - 0.026 * w) / max(0.1, cx - min(xs)),
            (w * 0.974 - cx) / max(0.1, max(xs) - cx),
            (cy - 0.03 * h) / max(0.1, cy - min(ys)),
            (h * 0.97 - cy) / max(0.1, max(ys) - cy),
        )
        if s <= 0:
            raise ValueError("Place title within the image safe area")
        if s < 1.0:
            paths = [
                (k, [(cx + (a - cx) * s, cy + (b - cy) * s) for a, b in p])
                for k, p in paths
            ]
            xs, ys = zip(*(pt for _, p in paths for pt in p), strict=True)
    # A tracked word may run off the frame. Only allocate the visible coverage.
    x0 = max(0, math.floor(min(xs)) - 5)
    x1 = min(w, math.ceil(max(xs)) + 5)
    y0 = max(0, math.floor(min(ys)) - 5)
    y1 = min(h, math.ceil(max(ys)) + 5)
    if x0 >= x1 or y0 >= y1:
        return (0, 0), Image.new("L", (1, 1))
    k = min(4 if w < 2000 else 3, math.isqrt(100_000_000 // ((x1 - x0) * (y1 - y0))))
    if not k:
        raise ValueError("The title mask exceeds 100 megapixels. Use a smaller frame.")
    mask = Image.new("L", ((x1 - x0) * k, (y1 - y0) * k))
    draw = ImageDraw.Draw(mask)
    for kind, path in paths:
        pts = [(round((px - x0) * k), round((py - y0) * k)) for px, py in path]
        draw.polygon(pts, fill=255 * kind)
    small = mask.resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
    return (x0, y0), small


def etch(
    image,
    text,
    *,
    alpha=1,
    matte=None,
    color=(255, 252, 243),
    softness=0.00045,
    glow=0.055,
    **layout,
):
    origin, ink = sign(text, image.size, **layout)
    x, y = origin
    box = x, y, x + ink.width, y + ink.height
    if softness > 0:
        ink = ink.filter(ImageFilter.GaussianBlur(softness * image.height))
    if alpha < 1:
        ink = ink.point(lambda p: p * max(0, alpha))
    if glow:
        soft = ink.filter(ImageFilter.GaussianBlur(image.height * 0.008))
        ink = ImageChops.add(ink, soft.point(lambda p: p * glow))
    if matte is not None:
        ink = ImageChops.multiply(ink, ImageOps.invert(matte.crop(box)))
    image.paste(color, box, ink)
    return box
