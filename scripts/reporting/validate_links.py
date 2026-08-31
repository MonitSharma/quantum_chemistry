"""Validate links in current navigation and generated reporting pages."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = (
    ROOT / "README.md",
    ROOT / "STATUS.md",
    ROOT / "REPRODUCIBILITY.md",
    ROOT / "methods/README.md",
    ROOT / "scripts/README.md",
    ROOT / "results/README.md",
    *(ROOT / "research" / name / "README.md" for name in ("2fe2s", "n2", "4fe4s")),
    ROOT / "research/n2/GEOMETRIES.md",
    ROOT / "research/2fe2s/HISTORY.md",
)


def missing(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    targets = re.findall(r"\]\(([^)#]+)", text)
    return [target for target in targets if not target.startswith(("http://", "https://")) and not (path.parent / target).exists()]


def main() -> int:
    failures = {str(path.relative_to(ROOT)): missing(path) for path in FILES if missing(path)}
    if failures:
        for path, links in failures.items():
            print(f"{path}: missing {', '.join(links)}", file=sys.stderr)
        return 1
    print(f"validated links in {len(FILES)} current navigation pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
