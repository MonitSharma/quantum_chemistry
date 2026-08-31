"""Generate a deterministic inventory of every tracked repository file."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = (ROOT / "docs/repository/repository_manifest.json", ROOT / "docs/repository/CLEANUP_MANIFEST.json")


def tracked_paths() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True
    )
    return sorted(path.decode("utf-8") for path in result.stdout.split(b"\0") if path)


def category(path: str) -> str:
    value = path.lower()
    if "2fe2s" in value or "2fe-2s" in value or "2fe_2s" in value or "fe2s2" in value:
        return "2fe2s"
    if value.startswith("research/n2") or "/n2" in value or value.startswith("n2"):
        return "n2"
    if "4fe4s" in value or "4fe-4s" in value or "4fe_4s" in value or "fe4s4" in value:
        return "4fe4s"
    if value.startswith("docs/archive") or "/archive/" in value:
        return "historical"
    if value.startswith(".github/") or value.startswith("approvals/"):
        return "operations"
    if value.startswith(("scripts/", "tests/", "chemistry/", "methods/")):
        return "shared"
    if value.startswith(("results/", "docs/", "research/")):
        return "shared"
    return "unknown"


def temporal_status(path: str) -> str:
    value = path.lower()
    return "historical" if any(token in value for token in ("archive", "historical", "superseded", "legacy")) else "current"


def scientific_status(path: str) -> str:
    value = path.lower()
    if any(token in value for token in ("superseded", "deprecated", "obsolete")):
        return "SUPERSEDED"
    if any(token in value for token in ("negative", "closed_negative", "falsified")):
        return "NEGATIVE_RESULT"
    if any(token in value for token in ("runtime", "preflight", "resource", "performance", "audit")):
        return "RUNTIME_DIAGNOSTIC"
    if any(token in value for token in ("certif", "closeout", "certificate")):
        return "CERTIFIED"
    if any(token in value for token in ("promot", "accepted", "baseline")):
        return "PROMOTED"
    if any(token in value for token in ("explor", "pilot", "campaign", "experiment", "proposal")):
        return "EXPLORATORY"
    return "HISTORICAL" if temporal_status(path) == "historical" else "EXPLORATORY"


def system_for(path: str, category_name: str) -> str | None:
    if category_name in {"2fe2s", "n2", "4fe4s"}:
        return category_name
    return None


def build() -> dict:
    entries = []
    for relative in tracked_paths():
        path = ROOT / relative
        payload = path.read_bytes()
        category_name = category(relative)
        entries.append(
            {
                "path": relative,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "size": len(payload),
                "extension": path.suffix.lower() or "[none]",
                "category": category_name,
                "system": system_for(relative, category_name),
                "temporal_state": temporal_status(relative),
                "scientific_status": scientific_status(relative),
            }
        )
    return {
        "schema_version": 1,
        "source": "git ls-files at generation time",
        "source_commit": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout.strip(),
        "tracked_file_count": len(entries),
        "classification_policy": {
            "category": "path-based programme/operations grouping; ambiguous paths remain shared or unknown",
            "temporal_state": "archive, historical, superseded, and legacy paths are historical; all others are current",
            "scientific_status": "conservative path-based triage for cleanup planning; verify before any migration",
        },
        "files": entries,
    }


def main() -> None:
    document = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    for output in OUTPUTS:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(document, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
