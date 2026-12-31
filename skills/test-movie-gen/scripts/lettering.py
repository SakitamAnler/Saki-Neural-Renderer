"""Original display capitals for the title sequence, drawn on a 1000-unit em.

Each outline is projected from one moving plane. Closed counters knock out
the same letter only. There is no dependency on a commercial title font.
"""

from __future__ import annotations

import math
from functools import lru_cache

# The left stem is 104 units. Horizontal strokes and hairlines are optically
# heavier at small sizes so they survive a second resampling in a README.
STEM = 104
THIN = 25


def _box(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _path(start, *pieces):
    pts = [start]
    for p in pieces:
        if len(p) == 2:
            pts.append(p)
            continue
        x, y = pts[-1]
        a, b, c, d, e, f = p
        for i in range(1, 29):
            t = i / 28
            v = 1 - t
            pts.append(
                (
                    v**3 * x + 3 * v * v * t * a + 3 * v * t * t * c + t**3 * e,
                    v**3 * y + 3 * v * v * t * b + 3 * v * t * t * d + t**3 * f,
                )
            )
    return tuple(pts)


def _oval(x, y, a, b):
    return tuple(
        (x + a * math.cos(i * math.pi / 64), y + b * math.sin(i * math.pi / 64))
        for i in range(128)
    )


def _band(x1, y1, x2, y2, w):
    dx = x2 - x1
    dy = y2 - y1
    m = w / 2 / math.hypot(dx, dy)
    a, b = -dy * m, dx * m
    return ((x1 + a, y1 + b), (x2 + a, y2 + b), (x2 - a, y2 - b), (x1 - a, y1 - b))


@lru_cache(maxsize=64)
def glyph(c):
    """Advance, solid shapes, counters. Coordinates run from cap to baseline."""
    stem = _box(0, 0, STEM, 1000)
    t = THIN
    if c == "A":
        return (
            545,
            (
                (
                    (0, 1000),
                    (245, -18),
                    (275, -18),
                    (548, 1000),
                    (437, 1000),
                    (224, 191),
                    (27, 1000),
                ),
                _box(124, 535, 403, 561),
            ),
            (),
        )
    if c == "B":
        return (
            402,
            (
                stem,
                _path(
                    (72, 0),
                    (302, -10, 340, 279, 141, 380),
                    (477, 389, 530, 1018, 68, 1000),
                ),
            ),
            (
                _path((104, 29), (251, 57, 283, 278, 104, 373)),
                _path((104, 405), (465, 416, 464, 959, 104, 973)),
            ),
        )
    if c in "CG":
        outer = _path(
            (321, -15),
            (121, 39, 0, 247, 0, 498),
            (0, 772, 135, 954, 321, 1015),
            (321, 986),
            (218, 944, 149, 853, 119, 776),
            (119, 227),
            (151, 149, 213, 64, 321, 15),
        )
        return 329, (outer, *((_box(298, 681, 323, 1001),) if c == "G" else ())), ()
    if c == "D":
        return (
            367,
            (_path((0, 0), (493, -1, 485, 1001, 0, 1000)),),
            (_path((104, 45), (415, 177, 410, 824, 104, 956)),),
        )
    if c in "EFL":
        pieces = [stem]
        if c != "L":
            pieces.extend([_box(0, 0, 320, 30), _box(0, 343, 281, 370)])
        if c != "F":
            pieces.append(_box(0, 970, 334, 1000))
        return (320 if c == "F" else 334), tuple(pieces), ()
    if c == "H":
        return 453, (stem, _box(428, 0, 453, 1000), _box(52, 329, 443, 356)), ()
    if c == "I":
        return 104, (stem,), ()
    if c == "J":
        return (
            310,
            (
                _path(
                    (206, 0),
                    (310, 0),
                    (310, 721),
                    (310, 953, 190, 1076, 0, 967),
                    (8, 941),
                    (153, 1017, 206, 918, 206, 731),
                ),
            ),
            (),
        )
    if c == "K":
        return (
            493,
            (
                stem,
                _band(80, 444, 438, 7, 27),
                ((99, 431), (169, 350), (492, 1000), (374, 1000)),
            ),
            (),
        )
    if c == "M":
        return (
            621,
            (
                (
                    (0, 1000),
                    (0, 0),
                    (28, 0),
                    (319, 787),
                    (540, 0),
                    (566, 0),
                    (315, 920),
                    (286, 920),
                    (26, 213),
                    (26, 1000),
                ),
                _box(517, 0, 621, 1000),
            ),
            (),
        )
    if c == "N":
        return (
            478,
            (
                _box(0, 0, t, 1000),
                _box(453, 0, 478, 1000),
                ((0, 0), (92, 0), (477, 783), (477, 1000), (448, 1000), (0, 108)),
            ),
            (),
        )
    if c in "OQ":
        ring = [_oval(317, 500, 317, 516)]
        if c == "Q":
            ring.append(
                _path(
                    (385, 917),
                    (466, 947, 534, 1014, 664, 1041),
                    (664, 1072),
                    (548, 1056, 421, 1032, 365, 967),
                )
            )
        return (
            634,
            tuple(ring),
            (
                _path(
                    (317, 11),
                    (501, 11, 608, 270, 608, 500),
                    (608, 747, 494, 989, 317, 989),
                    (229, 989, 153, 915, 107, 815),
                    (107, 185),
                    (151, 88, 229, 11, 317, 11),
                ),
            ),
        )
    if c in "PR":
        pieces = [stem, _path((75, 0), (309, 0, 317, 292, 99, 359))]
        if c == "R":
            pieces.append(((87, 349), (121, 328), (468, 1000), (437, 1000)))
        return (
            468 if c == "R" else 280,
            tuple(pieces),
            (_path((104, 33), (248, 66, 251, 252, 104, 328)),),
        )
    if c == "S":
        return (
            416,
            (
                _path(
                    (353, 53),
                    (294, 0, 241, -17, 193, -17),
                    (84, -17, 13, 72, 13, 194),
                    (13, 315, 81, 406, 174, 518),
                    (284, 652, 373, 741, 361, 846),
                    (353, 931, 292, 987, 199, 987),
                    (118, 987, 48, 927, 23, 873),
                    (0, 891),
                    (31, 954, 106, 1016, 198, 1016),
                    (326, 1016, 411, 919, 411, 783),
                    (411, 655, 349, 560, 233, 420),
                    (115, 277, 57, 210, 65, 125),
                    (71, 51, 119, 11, 195, 11),
                    (240, 11, 287, 32, 336, 74),
                ),
            ),
            (),
        )
    if c == "T":
        return 382, (_box(0, 0, 382, 30), _box(139, 0, 243, 1000)), ()
    if c == "U":
        return (
            444,
            (
                _path(
                    (0, 0),
                    (104, 0),
                    (104, 755),
                    (104, 916, 155, 989, 234, 989),
                    (344, 989, 418, 826, 418, 683),
                    (418, 0),
                    (444, 0),
                    (444, 682),
                    (444, 855, 364, 1016, 233, 1016),
                    (89, 1016, 0, 892, 0, 688),
                ),
            ),
            (),
        )
    if c == "V":
        return (
            540,
            (
                (
                    (0, 0),
                    (112, 0),
                    (316, 807),
                    (514, 0),
                    (541, 0),
                    (294, 1019),
                    (266, 1019),
                ),
            ),
            (),
        )
    if c == "W":
        return (
            804,
            (
                (
                    (0, 0),
                    (107, 0),
                    (274, 802),
                    (386, 223),
                    (340, 0),
                    (450, 0),
                    (617, 802),
                    (775, 0),
                    (802, 0),
                    (603, 1016),
                    (574, 1016),
                    (399, 293),
                    (254, 1016),
                    (226, 1016),
                ),
            ),
            (),
        )
    if c == "X":
        return (
            515,
            (((0, 0), (114, 0), (513, 1000), (400, 1000)), _band(492, 5, 15, 995, 27)),
            (),
        )
    if c == "Y":
        return (
            498,
            (
                (
                    (0, 0),
                    (113, 0),
                    (278, 429),
                    (467, 0),
                    (497, 0),
                    (300, 451),
                    (300, 1000),
                    (196, 1000),
                    (196, 486),
                ),
            ),
            (),
        )
    if c == "Z":
        return (
            502,
            (
                (
                    (32, 0),
                    (500, 0),
                    (500, 27),
                    (115, 971),
                    (489, 971),
                    (489, 1000),
                    (0, 1000),
                    (0, 974),
                    (383, 29),
                    (32, 29),
                ),
            ),
            (),
        )
    if c == " ":
        return 173, (), ()
    raise ValueError(f"Unsupported display letter {c!r}")


def supported(text):
    return bool(text.strip()) and all("A" <= c <= "Z" or c == " " for c in text)


@lru_cache(maxsize=128)
def compose(text, tracking=117):
    cursor = 0.0
    runs = []
    for i, c in enumerate(text):
        if i and text[i - 1 : i + 1] == "LR":
            cursor += 103
        if i and text[i - 1 : i + 1] == "LA":
            cursor -= min(25, tracking * 0.25)
        adv, solids, holes = glyph(c)
        runs.append((cursor, solids, holes))
        cursor += adv + tracking
    return cursor - tracking, runs


def project(
    text, center, height, yaw=0, roll=0, tracking=117, stretch=1.0, distance=3.8
):
    """Yield projected ink paths and holes in screen coordinates."""
    width, runs = compose(text, tracking)
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    # Keep the entire line in front of the lens, including very long titles.
    distance = max(distance, abs(sa) * (0.0005 * width * stretch + 0.2) * 4)
    for off, solid, holes in runs:
        for kind, paths in ((1, solid), (0, holes)):
            for path in paths:
                shape = []
                for u, v in path:
                    a = (u + off - width / 2) * 0.001 * stretch
                    b = (v - 500) * 0.001
                    z = height * distance / (distance + sa * a)
                    shape.append(
                        (
                            center[0] + z * (cr * ca * a - sr * b),
                            center[1] + z * (sr * ca * a + cr * b),
                        )
                    )
                yield kind, shape
