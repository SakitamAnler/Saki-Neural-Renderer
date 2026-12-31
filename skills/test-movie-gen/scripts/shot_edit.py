"""Read the actual passes, edit once and verify the two decoded movies."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from letter_plate import project_through
from PIL import Image
from shot_plan import bounds, intro_span, read, source, span, sr_tag, timeline
from shot_titles import Titles, through_focus, title_plane


def save_json(path, data):
    temp = path.with_suffix(".tmp.json")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temp.replace(path)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fit_width(width, size):
    width = min(width, size[0])
    return width, max(2, 2 * round(width * size[1] / size[0] / 2))


def pattern(root, spec, frame, field):
    return root / spec[field].format(frame=frame)


def check_png(path, size, *, flexible=False):
    if not path.is_file():
        raise ValueError(f"Missing frame {path}")
    with Image.open(path) as img:
        if img.format != "PNG" or getattr(img, "is_animated", False):
            raise ValueError(f"Expected one PNG frame at {path}")
        if flexible:
            if abs(img.height - img.width * size[1] / size[0]) > 1:
                raise ValueError(f"Unexpected matte aspect at {path}")
        elif tuple(size) != img.size:
            raise ValueError(
                f"Expected {size[0]} x {size[1]} at {path}, got {img.size}"
            )
        img.verify()


def check_material(root, plan, cache, *, skip_blender=False):
    for spec in plan["passes"] + ([plan["intro"]] if "intro" in plan else []):
        a, b = spec["frames"]
        if "blend" in spec and not (root / spec["blend"]).is_file():
            raise ValueError(f"Missing Blender source {spec['blend']}")
        for f in intro_span(spec) if spec is plan.get("intro") else range(a, b + 1):
            if "images" in spec or not skip_blender:
                check_png(source(root, cache, spec, f), plan["size"])
            if "matte" in spec:
                check_png(pattern(root, spec, f, "matte"), plan["size"], flexible=True)
    intro = plan.get("intro", {})
    if "projection" in intro:
        data = read(root / intro["projection"])
        if not isinstance(data, dict):
            raise ValueError("Title projection must be keyed by frame")
        for frame in intro_span(intro):
            corners = title_plane(data.get(str(frame)))
            list(
                project_through(
                    plan["opening"],
                    plan["size"],
                    intro.get("tracking", 115),
                    intro.get("stretch", 0.86),
                    corners,
                    intro.get("height", 1.0),
                )
            )
    for item in plan.get("spread", {}).get("plates", []):
        file = root / item["image"]
        with Image.open(file) as img:
            if img.format != "PNG" or getattr(img, "is_animated", False):
                raise ValueError(f"Plate expects one PNG at {file}")
            img.verify()


def load_pic(path, size, mode="RGB"):
    with Image.open(path) as img:
        if (
            mode == "L"
            and img.mode in ("LA", "RGBA")
            and img.getextrema()[-1] != (255, 255)
        ):
            image = img.getchannel("A")
        else:
            image = img.convert(mode)
        if image.size != tuple(size):
            image = image.resize(size, Image.Resampling.LANCZOS)
        return image


class Edit:
    def __init__(
        self,
        plan,
        root,
        cache,
        spread_dir=None,
        *,
        width=None,
        labels=True,
        lang="en",
        font=None,
    ):
        self.plan, self.root, self.cache = plan, root, cache
        self._landings = {}
        self.labels = labels
        self.check_inputs = None
        self.source_blend_sha256 = None
        self.spread = spread_dir
        self.size = fit_width(width or plan["size"][0], plan["size"])
        self.reports = []
        self.sr = []
        for spec in plan["passes"]:
            verified = False
            if "sr_report" in spec:
                report = root / spec["sr_report"]
                first, last = spec["frames"]
                images = {
                    f: source(root, cache, spec, f) for f in range(first, last + 1)
                }
                verified = sr_tag(report, plan["size"], images)
                self.reports.append(
                    {
                        "pass": spec["id"],
                        "eligible": verified,
                        "sha256": digest(report) if report.is_file() else None,
                    }
                )
                if not verified:
                    print(
                        f"{spec['id']} has no matching SR evidence. Omitting the badge."
                    )
            self.sr.append(verified)
        self.titles = Titles(
            dict(plan, size=self.size), self.sr, lang, font, labels=labels
        )
        intro = plan.get("intro", {})
        self.planes = read(root / intro["projection"]) if "projection" in intro else {}
        self.items = list(timeline(plan))

    def pic(self, i, frame):
        return load_pic(
            source(self.root, self.cache, self.plan["passes"][i], frame), self.size
        )

    def matte(self, i, frame):
        return load_pic(
            pattern(self.root, self.plan["passes"][i], frame, "matte"), self.size, "L"
        )

    def landing(self, i):
        if i not in self._landings:
            self._landings[i] = self._landing(i)
        return self._landings[i]

    def _landing(self, i):
        f = self.plan["spread"]["frame"]
        if i == 0:
            return self.titles.draw(f, self.pic, False, self.matte)
        part = self.plan["passes"][1]
        dst = self.pic(1, f)
        if part.get("studio_backdrop"):
            from shot_titles import cyclorama

            dst = Image.composite(dst, cyclorama(dst.size), self.matte(1, f))
        return dst

    def frame(self, kind, f):
        if kind == "main":
            pic = self.titles.draw(f, self.pic, self.labels, self.matte)
            intro = self.plan.get("intro", {})
            join = intro.get("join", 0)
            since = f - span(self.plan).start
            if since < join:
                start = intro["frames"][1] + 1 - join
                return through_focus(
                    self.frame("intro", start + since),
                    pic,
                    since / (join - 1),
                    (join - 1) / self.plan["fps"],
                    self.titles.response,
                )
            closing = self.plan.get("close_frames", 0)
            if closing:
                frames_left = span(self.plan).stop - f
                if frames_left <= closing:
                    # The outgoing shot still moves; the first frame comes back through defocus.
                    first = self.titles.draw(
                        span(self.plan).start, self.pic, self.labels, self.matte
                    )
                    return through_focus(
                        pic,
                        first,
                        (closing - frames_left + 1) / (closing + 1),
                        (closing + 1) / self.plan["fps"],
                        self.titles.response,
                    )
            loop = intro.get("loop")
            if loop:
                remaining = span(self.plan).stop - 1 - f
                if remaining < loop["overlap"]:
                    j = loop["overlap"] - remaining - 1
                    return through_focus(
                        pic,
                        self.frame("return", loop["first"] + j),
                        j / (loop["overlap"] - 1),
                        (loop["overlap"] - 1) / self.plan["fps"],
                        self.titles.response,
                    )
            return pic
        if kind in {"intro", "return"}:
            spec = self.plan["intro"]
            bg = load_pic(pattern(self.root, spec, f, "images"), self.size)
            matte = (
                load_pic(pattern(self.root, spec, f, "matte"), self.size, "L")
                if "matte" in spec
                else None
            )
            return self.titles.prologue(
                f, bg, matte, self.planes.get(str(f)), self.labels
            )
        if kind == "spread":
            if self.spread is None:
                raise ValueError("Render the plate motion first")
            motion = load_pic(self.spread / f"F{f:04d}.png", self.size)
            return self.titles.spread(f, motion, self.landing(0), self.landing(1))
        raise ValueError(f"Unknown shot {kind}")

    def chapters(self):
        keyframes = {key: i for i, key in enumerate(self.items)}
        cues = []
        if "intro" in self.plan:
            cues.append((0, self.plan["opening"]))
        if "spread" in self.plan:
            cues.append((keyframes["spread", 1], "LAYERS"))
        for j, p in enumerate(self.plan["passes"]):
            t = keyframes["main", bounds(self.plan, j)[0]]
            cues.append((t, "DLSS SR" if self.sr[j] else p["caption"]))
        if "loop" in self.plan.get("intro", {}):
            loop = self.plan["intro"]["loop"]
            cues.append(
                (
                    len(self.items)
                    - (self.plan["intro"]["frames"][0] - loop["first"])
                    + loop["overlap"] // 2,
                    "RETURN",
                )
            )
        cues.sort()
        return [
            {
                "start": t,
                "label": label,
                "show": (
                    t + (cues[i + 1][0] if i + 1 < len(cues) else len(self.items)) - 1
                )
                // 2,
            }
            for i, (t, label) in enumerate(cues)
        ]


def _durations(n, fps):
    return [round((i + 1) * 1000 / fps) - round(i * 1000 / fps) for i in range(n)]


def _trace(images):
    """Rank visual changes on decoded frames. Intentional cuts also score highly."""
    changes = []
    previous = first = None
    for i, luma in enumerate(images):
        if first is None:
            first = luma.astype(np.int16)
        if previous is not None:
            diff = luma.astype(np.int16) - previous
            changes.append((float(np.abs(diff).mean()), float(diff.mean()), i))
        previous = luma
    if not changes:
        raise ValueError("No motion frames decoded")
    return {
        "decoded": len(changes) + 1,
        "loop_mean_delta": round(float(np.abs(first - previous).mean()), 3),
        "largest_changes": [
            {"index": n, "delta": round(d, 3), "signed": round(sd, 3)}
            for d, sd, n in sorted(changes, reverse=True)[:8]
        ],
        "exact_repeats_at_probe_size": sum(d == 0 for d, _, _ in changes),
    }


def verify_mp4(ffmpeg, file, size, count, fps):
    cmd = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "info",
        "-xerror",
        "-threads",
        "3",
        "-i",
        str(file),
        "-map",
        "0:v:0",
        "-vf",
        "scale=128:54:flags=area,format=gray",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]
    result = subprocess.run(cmd, capture_output=True, check=False)
    log = result.stderr.decode("utf-8", "replace")
    stream = log.split("Stream mapping:")[0]
    if (
        result.returncode
        or "Audio:" in stream
        or "Video: h264" not in stream
        or f"{size[0]}x{size[1]}" not in stream
        or not re.search(rf"(?<![.\d]){fps}(?:\.0+)? fps\b", stream)
    ):
        raise ValueError(
            f"Movie did not decode as silent H.264 at the requested size and fps\n{log[-1200:]}"
        )
    if len(result.stdout) != count * 128 * 54:
        raise ValueError(
            f"Expected {count} decoded frames, got {len(result.stdout) / (128 * 54)}"
        )
    check = _trace(np.frombuffer(result.stdout, dtype=np.uint8).reshape(-1, 54, 128))
    check.update({"silent": True, "bytes": file.stat().st_size, "sha256": digest(file)})
    return check


def verify_webp(file, size, count, fps):
    with Image.open(file) as clip:
        if (
            clip.format != "WEBP"
            or clip.size != size
            or not clip.is_animated
            or clip.info.get("loop") != 0
        ):
            raise ValueError(
                "Expected an animated infinite WebP loop at the requested size"
            )
        duration = 0
        for i in range(clip.n_frames):
            clip.seek(i)
            clip.load()
            duration += clip.info["duration"]
        if duration != round(1000 * count / fps):
            raise ValueError("WebP duration differs from the master")
        return {
            "size": size,
            "decoded": clip.n_frames,
            "ms": duration,
            "loop": 0,
            "bytes": file.stat().st_size,
            "sha256": digest(file),
        }


def review(destination, summary):
    template = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
    payload = (
        json.dumps(summary, ensure_ascii=True, allow_nan=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    if template.count("__SAKI_MOVIE__") != 1:
        raise ValueError("Incomplete review template")
    destination.write_text(
        template.replace("__SAKI_MOVIE__", payload), encoding="utf-8"
    )


class PreviewSequence:
    """A seekable RGB frame sequence for Pillow. Only a single replay frame stays in RAM."""

    def __init__(self, stream, size, count):
        self.stream = stream
        self.length = size[0] * size[1] * 3
        self.size = size
        self.n_frames = count
        self.frame = None

    def seek(self, index):
        if not 0 <= index < self.n_frames:
            raise EOFError("Invalid preview frame")
        self.stream.seek(self.length * index)
        self.frame = Image.frombytes("RGB", self.size, self.stream.read(self.length))

    def __getattr__(self, key):
        return getattr(self.frame, key)


def export(edit, out, ffmpeg, web_width, quality):
    stage = out / "work" / "encoded"
    stage.mkdir(parents=True, exist_ok=True)
    with tempfile.SpooledTemporaryFile(max_size=32 * 1024 * 1024, dir=stage) as stream:
        return encode(edit, out, ffmpeg, web_width, quality, stage, stream)


def encode(edit, out, ffmpeg, web_width, quality, stage, buffer):
    """Stage, fully decode and then promote. No user scene is overwritten."""
    fps = edit.plan["fps"]
    count = len(edit.items)
    size = edit.size
    thumb = fit_width(web_width, size)
    movie = stage / "portrait.mp4"
    web = stage / "portrait.webp"
    poster = stage / "portrait-still.webp"
    first = None
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-s",
        f"{size[0]}x{size[1]}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-crf",
        "15",
        "-movflags",
        "+faststart",
        str(movie),
    ]
    print(f"Encoding {count} frames at {fps} fps", flush=True)
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        try:
            for ix, key in enumerate(edit.items):
                picture = edit.frame(*key)
                encoder.stdin.write(picture.tobytes())
                if key == ("main", edit.plan["poster"]):
                    edit.titles.draw(key[1], edit.pic, False, edit.matte).save(
                        poster, quality=95, method=5
                    )
                small = (
                    picture.resize(thumb, Image.Resampling.LANCZOS)
                    if size != thumb
                    else picture
                )
                if ix == 0:
                    first = small
                else:
                    buffer.write(small.tobytes())
                if (ix + 1) % 48 == 0:
                    print(f"Edited {ix + 1}/{count}", flush=True)
        finally:
            encoder.stdin.close()
    if encoder.returncode:
        raise ValueError(f"FFmpeg failed with code {encoder.returncode}")
    preview = PreviewSequence(buffer, thumb, count - 1)
    first.save(
        web,
        save_all=True,
        append_images=[preview],
        quality=quality,
        method=4,
        loop=0,
        duration=_durations(count, fps),
    )
    buffer.truncate(0)
    del preview, first
    stream = verify_mp4(ffmpeg, movie, size, count, fps)
    animation = verify_webp(web, thumb, count, fps)
    with Image.open(poster) as still:
        still.load()
        if still.size != size:
            raise ValueError("Unexpected poster dimensions")
    summary = {
        "schema": "saki.review/1",
        "size": size,
        "fps": fps,
        "frames": count,
        "chapters": edit.chapters(),
        "mp4": stream,
        "webp": animation,
        "title": edit.plan.get("opening", ""),
        "motion": {
            "response": edit.titles.response,
            "damping": 1.0,
            "intro_join": edit.plan.get("intro", {}).get("join", 0),
            "close_frames": edit.plan.get("close_frames", 0),
            "last_overlap": edit.plan.get("intro", {})
            .get("loop", {})
            .get("overlap", 0),
        },
        "labels": edit.labels,
        "sr_evidence": edit.reports,
        "sources": [p["id"] for p in edit.plan["passes"]],
    }
    if edit.source_blend_sha256:
        summary["source_blend_sha256"] = edit.source_blend_sha256
    if edit.spread:
        summary["spread"] = read(edit.spread / "clearance.json")
        tracks = summary["spread"].get("anchor_tracks")
        if tracks:
            tracks["first_output"] = edit.items.index(("spread", 1)) + 1
        cfg = edit.plan["spread"]
        if "guide" in cfg:
            summary["guide_plate"] = {"frame": cfg["frame"], "type": "blender-curves"}
    review(stage / "index.html", summary)
    save_json(stage / "timeline.json", edit.items)
    summary["companions"] = {
        p.name: digest(p)
        for p in [stage / "index.html", stage / "timeline.json", poster]
    }
    save_json(stage / "verification.json", summary)
    if edit.check_inputs:
        edit.check_inputs()
    for item in [
        movie,
        web,
        poster,
        stage / "verification.json",
        stage / "timeline.json",
        stage / "index.html",
    ]:
        os.replace(item, out / item.name)
    return summary
