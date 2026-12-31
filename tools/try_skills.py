"""Keep the checkout command identical to the installed Saki workshop."""

from pathlib import Path
from runpy import run_path

workshop = run_path(
    str(Path(__file__).resolve().parents[1] / "skills/saki/scripts/try_skills.py")
)
ENTRIES = workshop["ENTRIES"]

if __name__ == "__main__":
    workshop["main"]()
