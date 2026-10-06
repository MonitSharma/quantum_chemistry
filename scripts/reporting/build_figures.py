"""Run the curated figure generators used by the research pages."""
from __future__ import annotations

import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GENERATORS = (
    ROOT / "scripts/analysis/generate_research_figures.py",
    ROOT / "scripts/analysis/generate_n2_geometry_figures.py",
    ROOT / "scripts/reporting/generate_2fe_primary_figures.py",
)


def main() -> None:
    for path in GENERATORS:
        runpy.run_path(str(path), run_name="__main__")


if __name__ == "__main__":
    main()
