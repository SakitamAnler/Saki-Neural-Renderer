"""Continuous retargeting for a finite, frame-sampled film. All times are in seconds."""

from __future__ import annotations

import itertools
import math
from functools import lru_cache


def glide(t, a=0.0, b=1.0):
    """Monotone envelope with zero first and second derivatives at both ends."""
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return u**3 * (10 + u * (6 * u - 15))


def ramp(t, a=0.0, b=1.0, k=0.27):
    """A soft acceleration, uniform middle and soft braking. Integral of smoothstep."""
    u = max(0.0, min(1.0, (t - a) / (b - a)))

    def lead(t):
        x = t / k
        return k * x * x * x * (1 - 0.5 * x) / (1 - k)

    if u < k:
        return lead(u)
    if u > 1 - k:
        return 1 - lead(1 - u)
    return (u - 0.5 * k) / (1 - k)


def advance(x, v, goal, dt, response=0.4, damping=1.0):
    """Exact damped oscillator solution for a piecewise constant moving target."""
    if not (0 < damping <= 1 and response > 0 and dt >= 0):
        raise ValueError("Invalid spring")
    w = math.tau / response
    d = x - goal
    c = damping * w
    e = math.exp(-c * dt)
    h = w * math.sqrt(1 - damping * damping)
    a = math.cos(h * dt)
    b = math.sin(h * dt) / h if h > 0 else dt
    return goal + e * (d * a + (v + c * d) * b), e * (v * a - (w * w * d + c * v) * b)


def path(frames, fps, goal, *, response=0.4, damping=1.0, end=0.0):
    """Carry both state variables across the entire take, including direction changes."""
    duration = (frames - 1) / fps
    steps = 8
    x, v = goal(0.0), 0.0
    result = [x]
    for i in range(1, frames):
        for j in range(steps):
            t = (i - 1 + (j + 0.5) / steps) / (frames - 1)
            x, v = advance(x, v, goal(t), 1 / (fps * steps), response, damping)
        # After the subject has landed, exhaust the sub-pixel residue at the boundary.
        if end is None:
            result.append(x)
        else:
            tail = min(response * 0.53, duration * 0.087)
            result.append(x + (end - x) * glide(i / fps, duration - tail, duration))
    return result


@lru_cache(maxsize=64)
def _cue_table(seconds, response):
    """Retarget a damped move. Forward/backward averaging keeps an exact cue midpoint."""
    n = 97
    track = path(
        n,
        (n - 1) / seconds,
        lambda t: ramp(t, 0.0, 0.825, k=0.315),
        response=min(response, seconds * 0.456),
        damping=1.0,
        end=1.0,
    )
    return tuple((a + 1 - b) * 0.5 for a, b in zip(track, reversed(track), strict=True))


def cue(t, seconds=0.55, response=0.4):
    """A non-overshooting exposure or position change, sampled on a shared clock."""
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    track = _cue_table(seconds, response)
    pos = t * (len(track) - 1)
    i = min(int(pos), len(track) - 2)
    return track[i] + (pos - i) * (track[i + 1] - track[i])


def choreography(frames, fps, settings=None):
    settings = settings or {}
    duration = (frames - 1) / fps
    response = min(settings.get("response", 0.40), duration * 0.095)
    rotation = settings.get("turn_damping", 0.88)

    def open_close(t, lag=0.0):
        return ramp(t, 0.044 + lag, 0.327 + lag) - ramp(t, 0.635 + lag, 0.896 + lag)

    travel = path(frames, fps, open_close, response=response)
    # Small phase offset between track and dolly. Depth determines which plate leads.
    lift = path(frames, fps, lambda t: open_close(t, -0.009), response=response * 0.89)
    pan = path(frames, fps, lambda t: glide(t, 0.11, 0.85), response=response, end=1.0)
    turn = path(
        frames,
        fps,
        lambda t: (
            open_close(t, -0.009) * (ramp(t, 0.257, 0.407) - ramp(t, 0.538, 0.665))
        ),
        response=response,
        damping=rotation,
    )
    return list(zip(travel, lift, pan, turn, strict=True))


def measure(samples, fps):
    travel, _lift, _pan, turn = zip(*samples, strict=True)
    v = [(b - a) * fps for a, b in itertools.pairwise(travel)]
    changes = [abs(b - a) for a, b in itertools.pairwise(v)]
    return {
        "peak_speed": max(map(abs, v)),
        "max_speed_change": max(changes),
        "start_speed": abs(v[0]),
        "end_speed": abs(v[-1]),
        "peak_roll": max(turn),
        "peak_travel": max(travel),
        "hold_frames": sum(u > 0.99 for u in travel),
    }
