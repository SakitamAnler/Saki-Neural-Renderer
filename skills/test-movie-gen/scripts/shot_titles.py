"""Animated editorial titles and transitions for registered passes."""

from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from letter_plate import etch, homography
from lettering import supported
from motion import cue, glide
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
from shot_plan import bounds, source_indices


def smooth(x):
    t = max(0.0, min(1.0, x))
    return t * t * (3 - 2 * t)


def pick(candidates):
    roots = [
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        Path("/System/Library/Fonts/Supplemental"),
        Path("/System/Library/Fonts"),
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts/opentype/noto"),
    ]
    return next(
        (str(root / f) for f in candidates for root in roots if (root / f).is_file()),
        None,
    )


@lru_cache(maxsize=48)
def font(path, height):
    return (
        ImageFont.truetype(path, height)
        if path
        else ImageFont.load_default(size=height)
    )


def tracked(draw, xy, text, face, gap, color):
    x, y = xy
    for c in text:
        draw.text((round(x), y), c, font=face, fill=color, anchor="ls")
        x += face.getlength(c) + gap


@lru_cache(maxsize=2)
def cyclorama(size):
    """A studio background for opaque isolated subjects, never a replacement matte."""
    xx, yy = np.mgrid[0:108, 0:256]
    x = yy / 256
    y = xx / 108

    def halo(a, b, c, d, rgb):
        a = np.exp(-(((x - a) / c) ** 2 + ((y - b) / d) ** 2))
        return a[..., None] * np.array(rgb)

    stage = (
        (12, 21, 37)
        + halo(0.28, 0.76, 0.465, 0.75, (35, 64, 82))
        + halo(0.815, 0.33, 0.25, 0.81, (70, 47, 37))
        + halo(0.48, 0.4, 0.31, 0.75, (17, 17, 18))
    )
    return Image.fromarray(stage.clip(0, 255).astype(np.uint8)).resize(
        size, Image.Resampling.BICUBIC
    )


def title_plane(points):
    if (
        not isinstance(points, list)
        or len(points) != 4
        or not all(
            isinstance(p, list)
            and len(p) == 2
            and all(
                type(n) in (float, int) and math.isfinite(n) and -0.7 <= n <= 1.7
                for n in p
            )
            for p in points
        )
    ):
        raise ValueError("Expected four normalized plane corners per opening frame")
    homography(points)
    return points


def same_view(a, b, mix, seconds=0.7, response=0.4):
    """Cross the light gradually and transfer fine lines only near the midpoint.

    Requires a registered image pair of the same pose and time. It never warps geometry.
    """
    if mix <= 0:
        return a
    if mix >= 1:
        return b
    light = cue(mix, seconds, response)
    detail = glide(mix, 0.13, 0.87)
    radius = max(1.0, a.height * 0.006)
    blur = ImageFilter.GaussianBlur(radius)
    low_b = np.asarray(b.filter(blur), dtype=np.float32)
    low_a = np.asarray(a.filter(blur), dtype=np.float32)
    out = (
        np.asarray(a, dtype=np.float32) * (1 - detail)
        + np.asarray(b, dtype=np.float32) * detail
    )
    out += (light - detail) * (low_b - low_a)
    return Image.fromarray((out + 0.5).clip(0.0, 255.0).astype("uint8"))


def through_focus(a, b, t, seconds=0.55, response=0.4):
    """Bridge two different lenses without dragging a sharp second face across the first."""
    if t <= 0:
        return a
    if t >= 1:
        return b

    def soften(image, r):
        radius = r * image.height * 0.048
        if radius < 0.28:
            return image
        return image.filter(ImageFilter.GaussianBlur(radius))

    # The outgoing image leaves focus before the incoming silhouette appears.
    blur_a = cue((t - 0.025) / 0.71, seconds * 0.71, response)
    blur_b = cue((0.975 - t) / 0.71, seconds * 0.71, response)
    return Image.blend(
        soften(a, blur_a),
        soften(b, blur_b),
        cue((t - 0.065) / 0.87, seconds * 0.87, response),
    )


class Titles:
    def __init__(self, plan, sr, language="en", font_path=None, *, labels=True):
        self.plan = plan
        self.sr = sr
        self.response = plan.get("motion", {}).get("response", 0.4)
        self.fps = plan["fps"]
        self.w, self.h = plan["size"]
        zh = font_path or pick(
            [
                "NotoSerifSC-VF.ttf",
                "NotoSerifCJK-Regular.ttc",
                "STSONG.TTF",
                "Songti.ttc",
                "simsun.ttc",
                "msyh.ttc",
                "PingFang.ttc",
                "NotoSansCJK-Regular.ttc",
            ]
        )
        self.chinese = language == "zh"
        needs_cjk = self.chinese or any(
            "\u3400" <= c <= "\u9fff" for c in plan.get("opening", "")
        )
        if labels and not zh and needs_cjk:
            raise ValueError("Please provide a Chinese font with --font")
        if labels and font_path:
            font(font_path, 16)
        self.sans = pick(
            ["seguisb.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"]
        )
        self.serif = (
            zh
            if needs_cjk
            else font_path
            or pick(["georgia.ttf", "Georgia.ttf", "DejaVuSerif.ttf", "times.ttf"])
        )
        self.mix_x = (
            np.linspace(0, 1, self.w, dtype="f4")[None, :]
            + np.linspace(-0.056, 0.056, self.h, dtype="f4")[:, None]
        )

    def move(self, elapsed, frames):
        return cue(elapsed / max(1, frames), max(1, frames) / self.fps, self.response)

    def merge(self, a, b, mix, mode, frames):
        t = self.move(mix * frames, frames)
        if t <= 0:
            return a
        if t >= 1:
            return b
        if mode == "match":
            return same_view(a, b, mix, max(1, frames) / self.fps, self.response)
        if mode == "cut":
            return b if t >= 0.5 else a
        if mode == "blend":
            return Image.blend(a, b, t)
        light = mode == "light"
        u = (1 - self.mix_x) if light else self.mix_x
        width = 0.20 if light else 0.023
        edge = 0.06 + width
        distance = (t * (1 + edge * 2) - edge) - u
        f = np.clip(0.5 + distance / (width * 2), 0, 1)
        alpha = Image.fromarray((255 * f * f * (3 - 2 * f)).astype("uint8"))
        result = Image.composite(b, a, alpha)
        if not light:
            weight = (
                np.exp(-np.square(distance / 0.00135)) * 0.59
                + np.exp(-np.square(distance / 0.022)) * 0.084
            )
            result.paste(
                (255, 229, 188),
                (0, 0, self.w, self.h),
                Image.fromarray((255 * weight).astype("uint8")),
            )
        return result

    def simple(self, image, phrase, x, y, width, opacity, matte, small=False):
        h = self.h
        path = self.sans if small else self.serif
        px = max(9, int(h * (0.034 if small else 0.117)))
        gap = h * (0.005 if small else 0.001)
        while px >= 7:
            face = font(path, px)
            w = sum(face.getlength(c) for c in phrase) + gap * (len(phrase) - 1)
            if w <= self.w * width:
                break
            px -= 1
        mask = Image.new("L", image.size)
        tracked(
            ImageDraw.Draw(mask),
            (x * self.w - w * 0.5, y * self.h + px * 0.35),
            phrase,
            face,
            gap,
            round(255 * opacity),
        )
        if matte:
            mask = ImageChops.multiply(mask, ImageOps.invert(matte))
        image.paste(
            (255, 246, 224) if small else (255, 251, 241), (0, 0, *image.size), mask
        )

    def prologue(self, frame, image, matte=None, plane=None, labels=True):
        intro = self.plan["intro"]
        first, last = intro["frames"]
        t = self.move(frame - first, last - first)
        join = intro.get("join", 0)
        opacity = self.move(last - frame - join, max(2.0, (last - first - join) * 0.24))
        entering = 1.0
        if frame < first:
            window = intro["loop"]["title"]
            opacity = self.move(frame - first + window, window)
            entering = self.move(
                frame - intro["loop"]["first"], first - intro["loop"]["first"]
            )
        if "exposure" in intro:
            image = image.point(
                lambda x: x * (1.0 + (intro["exposure"] - 1.0) * entering)
            )
        else:
            image = image.copy()
        if labels and opacity and not supported(self.plan["opening"]):
            self.simple(
                image,
                self.plan["opening"],
                0.52 - 0.04 * t,
                0.504,
                0.77,
                opacity,
                matte,
            )
        elif labels and opacity:
            etch(
                image,
                self.plan["opening"],
                matte=matte,
                alpha=opacity,
                glow=0.1,
                x=0.52 - 0.04 * t,
                y=0.508,
                width=0.75,
                yaw=-8 + 14 * t,
                roll=-0.62 + 1.1 * t,
                plane=title_plane(plane) if plane is not None else None,
                magnification=intro.get("height", 1.0),
                tracking=intro.get("tracking", 115),
                stretch=intro.get("stretch", 0.86),
            )
        return image

    def corner(self, out, phrase, opacity, t):
        # Keep generic footage readable without guessing which side contains a face.
        tall = self.h > self.w
        width = 0.48 if tall else 0.315
        band = 0.105 if tall else 0.18
        y = 1 - band * 0.54
        h = max(2, round(self.h * band * 1.76))
        ramp = Image.new("L", (1, h))
        ramp.putdata([round(176 * opacity * smooth(row / (h - 1))) for row in range(h)])
        out.paste(
            (10, 15, 25), (0, self.h - h, self.w, self.h), ramp.resize((self.w, h))
        )
        px = max(8, round(self.h * band * 0.44))
        while True:
            face = font(self.serif, px)
            gap = px * 0.065
            span = sum(face.getlength(c) for c in phrase) + gap * (len(phrase) - 1)
            if span <= self.w * width or px <= 7:
                break
            px -= 1
        box = Image.new("L", (max(1, math.ceil(span + px * 0.34)), max(1, 2 * px)))
        tracked(
            ImageDraw.Draw(box),
            (px * 0.10, px * 1.22),
            phrase,
            face,
            gap,
            round(255 * opacity),
        )
        if box.width > self.w * 0.85:
            box = box.resize((int(self.w * 0.85), box.height), Image.Resampling.LANCZOS)
        x = round(self.w * (0.052 + 0.011 * t))
        out.paste(
            (255, 251, 241),
            (
                x,
                round(y * self.h - px * 0.88),
                x + box.width,
                round(y * self.h - px * 0.88) + box.height,
            ),
            box,
        )

    def display(self, out, i, frame, matte):
        part = self.plan["passes"][i]
        last = i == len(self.plan["passes"]) - 1
        lo, hi = bounds(self.plan, i)
        if i == 0 and self.plan.get("intro"):
            lo += self.plan["intro"].get("join", 0)
        if self.sr[i] and i and i + 1 < len(self.plan["passes"]):
            # Keep the capture credit on the actual comparison, clear of other renderer labels.
            lo = max(lo, self.plan["passes"][i - 1]["frames"][1] - 4)
            hi = min(hi, self.plan["passes"][i + 1]["frames"][0] + 5)
        if last and i and self.sr[i - 1]:
            lo = max(lo, self.plan["passes"][i - 1]["frames"][1] - 4)
        if last:
            hi -= self.plan.get("intro", {}).get("loop", {}).get("overlap", 0)
            hi -= self.plan.get("close_frames", 0)
        fade = hi - (
            min(int(self.plan["fps"] * 0.48), int((hi - lo) * 0.29)) if last else 0
        )
        if frame < lo or frame > fade:
            return
        span = max(1, fade - lo)
        edge = max(1, min(self.fps * 0.36, span * 0.274))
        entered = self.move(frame - lo, edge) if i or self.plan.get("intro") else 1.0
        opacity = entered * self.move(fade - frame, edge)
        if opacity < 0.001:
            return
        t = self.move(frame - lo, span)
        right = part.get("side") == "right"
        first_title = i == 0 and self.plan.get("opening") and "intro" not in self.plan
        phrase = (
            "DLSS SR"
            if self.sr[i]
            else (part["label"] if self.chinese else part["caption"].upper())
        )
        if first_title:
            phrase = self.plan["opening"].upper()
        if self.plan.get("caption_layout") == "corner":
            self.corner(out, phrase, opacity, t)
            return
        side = -1 if right else 1
        drift = (0.014 if right else 0.025) * min(1.0, span / self.fps)
        if first_title:
            width = 0.351
            drift = 0.022
        elif right:
            width = 0.204 if last or self.sr[i] else 0.211
        else:
            width = 0.328 if i == 0 else 0.305
        center = (
            0.844 if right else (0.043 if first_title else 0.0585) + width * 0.5
        ) + drift * (0.5 - t) * side
        y = 0.485 + 0.007 * (1 - t)
        if supported(phrase):
            etch(
                out,
                phrase,
                matte=matte,
                alpha=opacity,
                x=center,
                y=y,
                width=width,
                yaw=side * (-8 + t * 14),
                roll=side * (-0.64 + t * 1.12),
                tracking=123 if first_title else 114,
                stretch=0.722 if first_title else (0.92 if len(phrase) > 4 else 1.0),
                height_limit=0.425 if not right else 0.28,
            )
        else:
            self.simple(out, phrase, center, y, width, opacity, matte)
        if self.sr[i] or (part["caption"].upper() == "CYCLES" and last):
            self.simple(
                out,
                "UNREAL ENGINE" if self.sr[i] else "BLENDER",
                center,
                0.626,
                width * 0.855,
                opacity,
                matte,
                small=True,
            )

    def draw(self, frame, get, labels=True, holdout=None):
        items = self.plan["passes"]
        indices = source_indices(self.plan, frame)

        def take(i):
            pic = get(i, frame)
            m = (
                holdout(i, frame)
                if holdout is not None and "matte" in items[i]
                else None
            )
            if items[i].get("studio_backdrop"):
                if m is None:
                    raise ValueError("Missing studio matte")
                pic = Image.composite(pic, cyclorama(pic.size), m)
            return pic, m

        i = indices[0]
        out, matte = take(i)
        if len(indices) == 2:
            j = indices[1]
            first = items[j]["frames"][0]
            last = items[i]["frames"][1]
            t = self.move(frame - first, last - first) if last > first else 1
            next_image, next_mask = take(j)
            out = self.merge(
                out, next_image, t, items[j].get("transition", "sweep"), last - first
            )
            if t >= 0.5:
                i = j
                matte = next_mask
        if labels:
            out = out.copy()
            self.display(out, i, frame, matte)
        return out

    def spread(self, step, display, first, last):
        final = self.plan["spread"]["frames"]
        fade = max(2, min(final * 0.110, self.plan["fps"] * 0.46))
        mix = self.move(min(step - 1, final - step), fade)
        if mix >= 1:
            return display
        return Image.blend(first if step < final / 2 else last, display, mix)
