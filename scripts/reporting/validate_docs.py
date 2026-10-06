"""Validate the current repository documentation and promoted evidence layer."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "results/project_state/CANONICAL_STATUS.json"
SCHEMA = ROOT / "results/project_state/CANONICAL_STATUS.schema.json"
PROGRAMMES = ("2fe2s", "n2", "4fe4s")
FIGURES = ("overview.png", "energy_comparison.png", "convergence.png", "resource_scaling.png")
EXTRA_FIGURES = {
    "2fe2s": ("energy_ladder.png", "convergence_to_final_energy.png", "dmrg_discarded_weight.png", "representation_size_vs_error.png", "sampler_closeout.png", "resources_vs_error.png"),
    "n2": ("n2_dissociation_curve.png", "n2_error_vs_bond_length.png", "n2_bond_dimension.png", "n2_discarded_weight.png"),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def origin_hash_matches(path: Path, expected: str) -> bool:
    raw = path.read_bytes()
    candidates = [raw]
    # Historical text manifests were frozen on Windows. Git checks out those
    # files with LF on Linux; preserve the recorded digest and only accept
    # newline-equivalent text, never a changed scientific value or binary file.
    if path.suffix.lower() in {'.json', '.csv', '.md', '.txt', '.py', '.sh'}:
        try:
            raw.decode('utf-8')
        except UnicodeDecodeError:
            pass
        else:
            lf = raw.replace(b'\r\n', b'\n')
            candidates.extend([lf, lf.replace(b'\n', b'\r\n')])
    return any(hashlib.sha256(data).hexdigest() == expected for data in candidates)


def fail(message: str) -> None:
    raise AssertionError(message)


def validate_schema(data: dict) -> None:
    try:
        import jsonschema
        from jsonschema import ValidationError
    except ImportError as exc:  # pragma: no cover - CI installs jsonschema
        fail(f"jsonschema is required: {exc}")
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(data, schema)
    except ValidationError as exc:
        fail(f"canonical status does not match schema: {exc.message}")


def validate_figures() -> None:
    for name in PROGRAMMES:
        base = ROOT / "research" / name / "figures"
        expected = FIGURES + EXTRA_FIGURES.get(name, ())
        for figure in expected:
            path = base / figure
            if not path.is_file() or path.stat().st_size == 0:
                fail(f"missing or empty figure: research/{name}/figures/{figure}")


def validate_promoted_hashes() -> None:
    for parent in (ROOT / "results" / "certified", ROOT / "results" / "promoted"):
        for manifest_path in parent.glob("*/PROMOTION_MANIFEST.json"):
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not manifest.get("system"):
                fail(f"promotion manifest lacks system: {manifest_path.relative_to(ROOT)}")
            for artifact in manifest.get("artifacts", []):
                promoted = manifest_path.parent / artifact["path"]
                origin = ROOT / artifact["origin_path"]
                if not promoted.is_file() or not origin.is_file():
                    fail(f"promotion artifact path missing: {manifest_path.relative_to(ROOT)}")
                if not origin_hash_matches(origin, artifact["origin_sha256"]):
                    fail(f"promotion origin hash mismatch: {origin.relative_to(ROOT)}")


def validate_active_status_sources() -> None:
    expected = {"STATUS.md", *(f"research/{name}/STATUS.md" for name in PROGRAMMES)}
    tracked = subprocess.run(
        ["git", "ls-files", "--", "*STATUS.md"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.splitlines()
    actual = {
        path.replace("\\", "/")
        for path in tracked
        if not path.startswith("docs/archive/") and Path(path).name == "STATUS.md"
    }
    unexpected = actual - expected
    missing = expected - actual
    if missing or unexpected:
        fail(f"active status sources must be root plus one per programme; missing={missing}, unexpected={unexpected}")


def validate_generated_outputs(data: dict) -> None:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.reporting.build_portfolio_tables import portfolio, system_page
    from scripts.certification.generate_readme import generated_block, README

    if (ROOT / "generated/portfolio_summary.md").read_text(encoding="utf-8") != portfolio(data):
        fail("generated portfolio summary is stale")
    for name in PROGRAMMES:
        path = ROOT / "generated" / f"{name}_results.md"
        if path.read_text(encoding="utf-8") != system_page(name, data["systems"][name]):
            fail(f"generated {name} page is stale")
    text = README.read_text(encoding="utf-8")
    if generated_block(data) not in text:
        fail("README generated headline block is stale")


def main() -> int:
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
        validate_schema(data)
        validate_active_status_sources()
        validate_figures()
        validate_promoted_hashes()
        validate_generated_outputs(data)
    except (AssertionError, json.JSONDecodeError, OSError, KeyError, ValueError) as exc:
        print(f"documentation validation failed: {exc}", file=sys.stderr)
        return 1
    print("validated canonical schema, active status sources, figures, promoted hashes, and generated pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
