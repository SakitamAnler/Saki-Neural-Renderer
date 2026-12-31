"""The timeline shared by the Blender renderer, the editor and the review files."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path


def read(path):
    def fields(pairs):
        result = {}
        for name, value in pairs:
            if name in result:
                raise ValueError(f"Duplicate JSON field {name} in {path}")
            result[name] = value
        return result

    def number(token):
        value = float(token)
        if not math.isfinite(value):
            raise ValueError(f"Non-finite value in {path}")
        return value

    return json.loads(
        Path(path).read_text(encoding="utf-8-sig"),
        object_pairs_hook=fields,
        parse_constant=number,
        parse_float=number,
    )


def _integer(value, lo=1, hi=1000000):
    return type(value) is int and lo <= value <= hi


def _line(value):
    return (
        isinstance(value, str) and 0 < len(value.strip()) <= 56 and value.isprintable()
    )


def _keys(data, allowed):
    if not isinstance(data, dict):
        raise ValueError("Expected an object")  # noqa: TRY004 - invalid recipe content
    extra = data.keys() - set(allowed.split())
    if extra:
        raise ValueError("Unknown fields: " + ", ".join(sorted(extra)))


def _sequence(pattern):
    return (
        isinstance(pattern, str)
        and re.fullmatch(
            r"[^{}]*\{frame(?::0?[1-9]d)?\}[^{}]*\.png", pattern, re.IGNORECASE
        )
        and ("{frame" in pattern)
    )


def _decimal(v, a, b):
    return type(v) in (int, float) and math.isfinite(v) and a <= v <= b


def _reserved(text):
    return re.search(r"DLSS|RTX\s*NR|神经渲染", text, re.IGNORECASE)


def _validate_extras(plan):
    if "intro" in plan:
        intro = plan["intro"]
        _keys(
            intro,
            "images matte frames projection height stretch tracking exposure join loop",
        )
        if not _sequence(intro.get("images")) or (
            "matte" in intro and not _sequence(intro["matte"])
        ):
            raise ValueError(
                "Use PNG frame patterns for the opening and its optional matte"
            )
        if not plan.get("opening"):
            raise ValueError("An intro requires a non-empty opening title")
        if "projection" in intro and not re.fullmatch("[A-Z ]{1,32}", plan["opening"]):
            raise ValueError("A tracked plane requires 1 to 32 uppercase Latin letters")
        limits = intro.get("frames")
        if (
            not isinstance(limits, list)
            or len(limits) != 2
            or not all(_integer(n, 0, 1048574) for n in limits)
            or not 6 <= limits[1] - limits[0] <= 120 * plan["fps"]
        ):
            raise ValueError("Select a title sequence of 7 frames to 120 seconds")
        join = intro.get("join", 0)
        head, end = plan["passes"][0]["frames"]
        if (
            not _integer(
                join, 0, min(end - head, limits[1] - limits[0] - 3, plan["fps"] * 2)
            )
            or join == 1
        ):
            raise ValueError("Choose a short join inside both the intro and first pass")
        if "loop" in intro:
            loop = intro["loop"]
            _keys(loop, "first overlap title")
            last = plan["passes"][-1]["frames"]
            if not _integer(loop.get("first"), 0, limits[0] - 3):
                raise ValueError(
                    "Start the return with earlier frames of the opening shot"
                )
            n = limits[0] - loop["first"]
            if loop.get("overlap") == 0:
                if loop["first"] != last[1] + 1:
                    raise ValueError("A continuous return must follow the last frame")
            elif not _integer(loop.get("overlap"), 2, min(n - 1, last[1] - last[0])):
                raise ValueError(
                    "Leave at least one clean opening frame after the return"
                )
            if not _integer(loop.get("title"), 2, n):
                raise ValueError("Choose the title fade in frames")
            if last[1] - loop["overlap"] + 1 <= plan["passes"][-2]["frames"][1]:
                raise ValueError("The loop cannot overlap two passes")
        if "projection" in intro and (
            not isinstance(intro["projection"], str)
            or not intro["projection"].lower().endswith(".json")
        ):
            raise ValueError("Expected a projection JSON file")
        for key, a, b in (
            ("height", 0.05, 1.25),
            ("stretch", 0.4, 1.6),
            ("tracking", 30, 350),
            ("exposure", 0.1, 1.25),
        ):
            if key in intro and not _decimal(intro[key], a, b):
                raise ValueError("Bad title setting " + key)
    if "spread" not in plan:
        return
    spread = plan["spread"]
    _keys(spread, "frame frames registration plates motion guide")
    a, b = plan["passes"][:2]
    if not _integer(spread.get("frame"), b["frames"][0], a["frames"][1]):
        raise ValueError("Use a shared frame of the first two passes for the spread")
    if not _integer(spread.get("frames"), 12, 30 * plan["fps"]):
        raise ValueError("Specify the duration of the spread in frames")
    if "registration" in spread:
        v = spread["registration"]
        if (
            not isinstance(v, list)
            or len(v) != 3
            or not all(_decimal(q, -1.0, 2.0) for q in v[:2])
            or not _decimal(v[2], 0.2, 5.0)
        ):
            raise ValueError(
                "registration expects center x, center y and relative height"
            )
    if "motion" in spread:
        motion = spread["motion"]
        _keys(motion, "response turn_damping arc")
        for k, l, h in [
            ("response", 0.15, 0.8),
            ("turn_damping", 0.75, 1.0),
            ("arc", 0.0, 10.0),
        ]:
            if k in motion and not _decimal(motion[k], l, h):
                raise ValueError("Invalid motion setting " + k)
    if "guide" in spread:
        guide = spread["guide"]
        if (
            "plates" in spread
            or "blend" not in a
            or a["blend"] != b.get("blend")
            or guide not in plan.get("sets", [])
            or any(guide in part.get("show", []) for part in plan["passes"])
        ):
            raise ValueError(
                "Choose a separate Blender guide set for the middle plate only"
            )
    if "plates" in spread:
        items = spread["plates"]
        if not isinstance(items, list) or len(items) != 3:
            raise ValueError("Provide exactly three plate images")
        for plate in items:
            _keys(plate, "title image view")
            if (
                not _line(plate.get("title"))
                or not re.fullmatch("[A-Z ]{1,16}", plate["title"])
                or _reserved(plate["title"])
                or not isinstance(plate.get("image"), str)
                or not plate["image"].lower().endswith(".png")
                or not _decimal(plate.get("view", 1.0), 0.1, 2.0)
            ):
                raise ValueError(
                    "Each plate needs a PNG, uppercase title and optional view scale"
                )


def validate(plan):
    _keys(
        plan,
        "schema size fps opening intro spread poster passes sets motion caption_layout close_frames",
    )
    if plan.get("caption_layout", "stage") not in ("stage", "corner"):
        raise ValueError("caption_layout must be stage or corner")
    if "motion" in plan:
        _keys(plan["motion"], "response")
        if not _decimal(plan["motion"].get("response"), 0.15, 0.8):
            raise ValueError("Use motion.response between 0.15 and 0.8 seconds")
    if plan.get("schema") != "saki.reveal/1" or not _integer(plan.get("fps"), 1, 120):
        raise ValueError("Expected saki.reveal/1 and an integer fps")
    size = plan.get("size")
    if (
        not isinstance(size, list)
        or len(size) != 2
        or not all(_integer(n, 64, 16384) and n % 2 == 0 for n in size)
    ):
        raise ValueError("Use even pixel dimensions in size")
    if "opening" in plan and (not _line(plan["opening"]) or _reserved(plan["opening"])):
        raise ValueError("Choose a short project name for the opening")
    sets = plan.get("sets", [])
    if (
        not isinstance(sets, list)
        or not all(_line(n) for n in sets)
        or len(set(sets)) != len(sets)
    ):
        raise ValueError("Use unique Blender collection names in sets")
    passes = plan.get("passes")
    if not isinstance(passes, list) or not 2 <= len(passes) <= 12:
        raise ValueError("Use 2 to 12 phases")
    used = set()
    for i, part in enumerate(passes):
        _keys(
            part,
            "id label caption frames transition images blend show look camera dof sr_report side matte studio_backdrop",
        )
        key = part.get("id")
        if (
            not isinstance(key, str)
            or key.lower() in {"encoded", "stack", "wire", "demo", "study-guides"}
            or re.match(r"^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])$", key, re.IGNORECASE)
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", key)
            or key.lower() in used
        ):
            raise ValueError(
                "Use distinct phase ids that are valid folder names, e.g. 01-mesh"
            )
        used.add(key.lower())
        if not all(_line(part.get(k)) for k in ("label", "caption")):
            raise ValueError(f"{key}: expected label and caption")
        if _reserved(part["caption"] + " " + part["label"]):
            raise ValueError(
                "Leave DLSS out of display text. Use sr_report for engine captures."
            )
        span = part.get("frames")
        if (
            not isinstance(span, list)
            or len(span) != 2
            or not all(_integer(v, -1048574, 1048574) for v in span)
            or span[1] <= span[0]
        ):
            raise ValueError(f"{key}: expected an inclusive frame range")
        if i:
            a, b = passes[i - 1]["frames"]
            if not (a < span[0] <= b + 1 and b < span[1]) or (
                i >= 2 and span[0] <= passes[i - 2]["frames"][1]
            ):
                raise ValueError(f"{key}: gap, nested range or triple overlap")
        if part.get("transition", "sweep") not in (
            "sweep",
            "light",
            "blend",
            "cut",
            "match",
        ):
            raise ValueError(f"{key}: unknown transition")
        if ("images" in part) == ("blend" in part):
            raise ValueError(f"{key}: specify exactly one of images or blend")
        if part.get("side", "left") not in ("left", "right"):
            raise ValueError("Titles belong on the left or right")
        if "matte" in part and not _sequence(part["matte"]):
            raise ValueError("Use a sequence of white-on-black foreground masks")
        if "studio_backdrop" in part and (
            type(part["studio_backdrop"]) is not bool or "matte" not in part
        ):
            raise ValueError("Use a matching foreground matte for the studio backdrop")
        if "images" in part:
            _keys(
                part,
                "id label caption frames transition images sr_report side matte studio_backdrop",
            )
            if not _sequence(part["images"]):
                raise ValueError(
                    f"{key}: expected a PNG sequence such as raw/F{{frame:04d}}.png"
                )
            if "sr_report" in part and (
                not isinstance(part["sr_report"], str) or not part["sr_report"]
            ):
                raise ValueError(f"{key}: expected sr_report file name")
        else:
            if (
                not isinstance(part["blend"], str)
                or not part["blend"].lower().endswith(".blend")
                or "sr_report" in part
            ):
                raise ValueError(f"{key}: use a .blend file without an SR badge")
            if part.get("look", "scene") not in ("scene", "studio", "clay"):
                raise ValueError(f"{key}: unknown look")
            if "dof" in part and type(part["dof"]) is not bool:
                raise ValueError(f"{key}: dof must be boolean")
            if "camera" in part and not _line(part["camera"]):
                raise ValueError(f"{key}: bad camera name")
            subset = part.get("show", [])
            if (
                not isinstance(subset, list)
                or not all(k in sets for k in subset)
                or len(set(subset)) != len(subset)
            ):
                raise ValueError(f"{key}: show must be a subset of sets")
            if sets and "show" not in part:
                raise ValueError(
                    f"{key}: define show for every Blender phase when using sets"
                )
    if not _integer(
        plan.get("poster"), passes[0]["frames"][0], passes[-1]["frames"][1]
    ):
        raise ValueError("Choose a poster frame inside the shot")
    _validate_extras(plan)
    if "close_frames" in plan:
        n = plan["close_frames"]
        last = passes[-1]["frames"][1]
        first_clean = passes[-2]["frames"][1] + 1
        if "intro" in plan or not _integer(n, 0, last - first_clean) or n == 1:
            raise ValueError(
                "A simple loop needs two or more tail frames and a clean final pose; use 0 to disable"
            )
    if "spread" in plan and plan["spread"]["frame"] < passes[0]["frames"][0] + plan.get(
        "intro", {}
    ).get("join", 0):
        raise ValueError("Finish the opening transition before separating layers")
    if any(bounds(plan, i)[0] > bounds(plan, i)[1] for i in range(len(passes))):
        raise ValueError("Leave at least one dominant frame per pass")
    return plan


def active(plan, frame):
    return [
        i
        for i, item in enumerate(plan["passes"])
        if item["frames"][0] <= frame <= item["frames"][1]
    ]


def span(plan):
    return range(plan["passes"][0]["frames"][0], plan["passes"][-1]["frames"][1] + 1)


def source(root, cache, part, frame):
    if "images" in part:
        return root / part["images"].format(frame=frame)
    return cache / part["id"] / f"F{frame:06d}.png"


def sr_tag(path, size, images=None):
    """A declaration of what a separately checked host run reported, not a pixel test."""
    if not path.is_file():
        return False
    data = read(path)
    if not isinstance(data, dict):
        return False
    count = data.get("accepted_windows")
    match = data.get("sr_size_and_flag_windows")
    if (
        data.get("schema") != "saki.present/1"
        or data.get("input_kind") != "user_log"
        or not _integer(count)
        or not _integer(match, 1, count)
        or match != count
        or data.get("invalid_windows") != 0
    ):
        return False
    proof = data.get("capture")
    if (
        not isinstance(proof, dict)
        or proof.get("schema") != "saki.capture/1"
        or proof.get("method") != "ue_trace_utc_png_sha256"
        or not images
        or not isinstance(proof.get("frames"), dict)
    ):
        return False
    for number, file in images.items():
        if not file.is_file():
            return False
        with file.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != proof["frames"].get(
                str(number)
            ):
                return False
    pairs = data.get("size_pairs")
    if not isinstance(pairs, list) or len(pairs) != 1 or not isinstance(pairs[0], dict):
        return False
    pair = pairs[0]
    origin = pair.get("input")
    return (
        pair.get("output") == list(size)
        and isinstance(origin, list)
        and len(origin) == 2
        and all(_integer(x) and x < y for x, y in zip(origin, size, strict=True))
    )


def default_plan(
    file, first, last, fps, size, pair=None, demo=False, camera=None, has_focus=True
):
    frames = last - first + 1
    if frames < 24:
        raise ValueError("Use at least 24 frames for the automatic edit")
    phases = []
    if demo:
        phases = [
            ("form", "器形", "FORM", "clay", ["Silk mesh"], False),
            ("fibres", "穗丝", "FIBRES", "studio", ["Silk filaments"], False),
            (
                "surface",
                "金与漆",
                "GILDING",
                "studio",
                ["Silk filaments", "Gilding"],
                False,
            ),
            (
                "light",
                "檐下灯火",
                "LIGHT",
                "scene",
                ["Silk filaments", "Gilding", "Snowlight"],
                False,
            ),
            (
                "finish",
                "风雪入镜",
                "CYCLES",
                "scene",
                ["Silk filaments", "Gilding", "Snowlight"],
                True,
            ),
        ]
        sets = ["Silk mesh", "Silk filaments", "Gilding", "Snowlight"]
    else:
        sets = list(pair or [])
        if pair:
            phases.extend(
                [
                    ("source", "原始发片", "MESH", "studio", [pair[0]], False),
                    ("fibres", "发丝分束", "GROOM", "studio", [pair[1]], False),
                ]
            )
        else:
            phases.extend(
                [
                    ("form", "形体", "FORM", "clay", [], False),
                    ("surface", "表面材质", "MATERIAL", "studio", [], False),
                ]
            )
        visible = sets[1:]
        if has_focus:
            phases.append(("light", "场景布光", "LIGHT", "scene", visible, False))
        phases.append(("finish", "镜头成片", "CYCLES", "scene", visible, None))
    passes = []
    overlap = max(1, round(frames / len(phases) * 0.18))
    if not demo:
        # Let the light change read across several frames, even for short shots.
        overlap = max(
            overlap, min(round(fps * 0.32), round(frames / len(phases) * 0.30))
        )
    for i, (pid, label, caption, look, show, dof) in enumerate(phases):
        start = max(first, first + round(i * frames / len(phases)) - overlap)
        end = min(last, first + round((i + 1) * frames / len(phases)) + overlap - 1)
        item = {
            "id": pid,
            "label": label,
            "caption": caption,
            "look": look,
            "blend": str(file),
            "frames": [start, end],
            "show": show,
            "transition": "match",
        }
        if dof is not None:
            item["dof"] = dof
        if camera:
            item["camera"] = camera
        passes.append(item)
    return validate(
        {
            "schema": "saki.reveal/1",
            "size": size,
            "fps": fps,
            "poster": last - max(1, frames // 24),
            "opening": "NEURALRENDERER",
            "passes": passes,
            "sets": sets,
            "caption_layout": "stage" if demo else "corner",
        }
    )


def spread_default(plan):
    a, b = plan["passes"][:2]
    if a["frames"][1] < b["frames"][0]:
        raise ValueError("A spread needs an overlap in the first two passes")
    return {
        "frame": (b["frames"][0] + a["frames"][1]) // 2,
        "frames": max(12, round(plan["fps"] * 4.83)),
    }


def source_indices(plan, frame):
    ids = active(plan, frame)
    spread = plan.get("spread")
    if spread and ids == [0, 1]:
        return [int(frame > spread["frame"])]
    return ids


def bounds(plan, index):
    """Inclusive span where this pass is dominant, before adding the interlude."""
    passes = plan["passes"]
    lo, hi = passes[index]["frames"]
    if index:
        lo = (lo + passes[index - 1]["frames"][1] + 1) // 2
    if index + 1 < len(passes):
        hi = (hi + passes[index + 1]["frames"][0] + 1) // 2 - 1
    if "spread" in plan:
        if index == 0:
            hi = plan["spread"]["frame"]
        if index == 1:
            lo = plan["spread"]["frame"] + 1
    return lo, hi


def timeline(plan):
    """Source frames are never retimed. The moving display is a separate shot."""
    if "intro" in plan:
        lo, hi = plan["intro"]["frames"]
        for frame in range(lo, hi + 1 - plan["intro"].get("join", 0)):
            yield ("intro", frame)
    spread = plan.get("spread")
    for frame in span(plan):
        yield ("main", frame)
        if spread and frame == spread["frame"]:
            for step in range(1, spread["frames"] + 1):
                yield ("spread", step)
    loop = plan.get("intro", {}).get("loop")
    if loop:
        for f in range(loop["first"] + loop["overlap"], plan["intro"]["frames"][0]):
            yield ("return", f)


def intro_span(intro):
    first, last = intro["frames"]
    return range(intro.get("loop", {}).get("first", first), last + 1)
