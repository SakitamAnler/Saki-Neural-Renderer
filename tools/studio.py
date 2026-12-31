"""The same Blender tools run from an isolated skill and from the project CLI."""

from pathlib import Path

from skills.saki.scripts.studio import (
    SCRIPTS,
    _process,
    check_log,
    check_outputs,
    fingerprint,
    locate,
    main,
    review_render,
)
from skills.saki.scripts.studio import run as _run

ROOT = Path(__file__).resolve().parents[1]
__all__ = [
    "ROOT",
    "SCRIPTS",
    "_process",
    "check_log",
    "check_outputs",
    "fingerprint",
    "locate",
    "main",
    "review_render",
    "run",
]


def run(args):
    return _run(args, base=ROOT)
