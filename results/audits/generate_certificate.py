"""Fail-closed PASS/FAIL Audit Certificate Generator for the QAT 40q-72q campaign.

Generates paired certificates:
  results/audits/<system>_<milestone>_CERT.json
  results/audits/<system>_<milestone>_CERT.md

Enforces:
  - All 7 Scientific Claim Gates (plus Gate 8 when --quantum-involved is set).
  - Fail-closed verdict: ANY missing or non-PASS required gate => overall FAIL.
  - Historical immutability: refuses to overwrite an existing certificate unless
    explicitly overridden (prefer versioned milestone slugs like `<milestone>_v2`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

AUDIT_DIR = Path(__file__).resolve().parent

GATE_CATALOG = [
    ("gate_1", "Hamiltonian & Orbital Provenance"),
    ("gate_2", "State Retention"),
    ("gate_3", "Independent Fresh-Process Rayleigh Replay"),
    ("gate_4", "Sector & Spin Purity"),
    ("gate_5", "Convergence & Physical Residual"),
    ("gate_6", "Full Resource Ledger & Zero-QPU Compliance"),
    ("gate_7", "Oracle vs Deployable Separation & Matched Controls"),
    ("gate_8", "Helios-2E MPS Audit & Exact Cross-Check"),
]

VALID_GATE_STATUSES = {"PASS", "FAIL", "N/A"}


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", text.strip())
    return cleaned.strip("_") or "unnamed"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_certificate(
    *,
    system: str,
    milestone: str,
    author: str,
    claim_summary: str,
    claim_lane: str,
    scientific_label: str,
    quantum_involved: bool,
    gates: dict[str, dict[str, Any]],
    headline_metrics: dict[str, Any] | None = None,
    reproduction_commands: list[str] | None = None,
    notes: str | None = None,
    scope: str = "full-claim",
) -> dict[str, Any]:
    if scope == "gate1-provenance":
        required_gate_ids = ["gate_1", "gate_6"]
    elif scope == "helios-calibration":
        required_gate_ids = ["gate_6", "gate_7", "gate_8"]
    else:
        required_gate_ids = [g[0] for g in GATE_CATALOG[:7]] + (["gate_8"] if quantum_involved else [])
    evaluated_gates: dict[str, dict[str, Any]] = {}
    failed_gates: list[str] = []
    missing_gates: list[str] = []
    all_defects: list[str] = []

    for gid, title in GATE_CATALOG:
        required = gid in required_gate_ids
        if gid not in gates:
            if required:
                missing_gates.append(gid)
                evaluated_gates[gid] = {
                    "title": title,
                    "required": True,
                    "status": "FAIL",
                    "summary": "Missing required gate evidence",
                    "defects": [f"Required gate {gid} ({title}) not provided"],
                }
                all_defects.append(f"{gid}: missing required gate evidence")
            else:
                evaluated_gates[gid] = {
                    "title": title,
                    "required": False,
                    "status": "N/A",
                    "summary": "Not applicable (non-quantum milestone)",
                    "defects": [],
                }
            continue

        entry = dict(gates[gid])
        status = str(entry.get("status", "FAIL")).upper()
        if status not in VALID_GATE_STATUSES:
            status = "FAIL"
        if required and status != "PASS":
            failed_gates.append(gid)
        gate_defects = list(entry.get("defects", []))
        if required and status != "PASS" and not gate_defects:
            gate_defects.append(f"{gid} returned status={status}")
        all_defects.extend([f"{gid}: {d}" for d in gate_defects])
        evaluated_gates[gid] = {
            "title": title,
            "required": required,
            "status": status,
            "summary": entry.get("summary", ""),
            "evidence_path": entry.get("evidence_path"),
            "evidence_sha256": entry.get("evidence_sha256"),
            "metrics": entry.get("metrics", {}),
            "defects": gate_defects,
        }

    overall_pass = len(failed_gates) == 0 and len(missing_gates) == 0
    verdict = "PASS" if overall_pass else "FAIL"
    effective_label = scientific_label if overall_pass else "INVALID"

    return {
        "schema_version": 1,
        "certificate_id": f"{_slug(system)}_{_slug(milestone)}",
        "issued_by": "auditor",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "system": system,
        "milestone": milestone,
        "author": author,
        "claim_lane": claim_lane,
        "quantum_involved": quantum_involved,
        "claim_summary": claim_summary,
        "verdict": verdict,
        "scientific_label": effective_label,
        "requested_scientific_label": scientific_label,
        "headline_metrics": headline_metrics or {},
        "gates": evaluated_gates,
        "failed_gates": failed_gates,
        "missing_gates": missing_gates,
        "defects": all_defects,
        "reproduction_commands": reproduction_commands or [],
        "notes": notes or "",
    }


def render_markdown(cert: dict[str, Any]) -> str:
    lines = [
        f"# Audit Certificate: `{cert['system']}` — `{cert['milestone']}`",
        "",
        f"- **Verdict:** **{cert['verdict']}**",
        f"- **Scientific Label:** `{cert['scientific_label']}` (requested: `{cert['requested_scientific_label']}`)",
        f"- **Author:** `@{cert['author']}`",
        f"- **Claim Lane:** `{cert['claim_lane']}` | **Quantum Involved:** `{cert['quantum_involved']}`",
        f"- **Issued (UTC):** `{cert['timestamp_utc']}` by `auditor`",
        f"- **Claim Summary:** {cert['claim_summary']}",
        "",
    ]

    if cert.get("headline_metrics"):
        lines.append("## Verified Headline Metrics")
        lines.append("")
        lines.append("| Metric | Value |")
        lines.append("|---|---|")
        for k, v in cert["headline_metrics"].items():
            lines.append(f"| `{k}` | `{v}` |")
        lines.append("")

    lines.append("## Gate Summary")
    lines.append("")
    lines.append("| Gate | Requirement | Required | Status | Summary |")
    lines.append("|---|---|---|---|---|")
    for gid, _ in GATE_CATALOG:
        g = cert["gates"][gid]
        req = "Yes" if g["required"] else "No"
        summary = (g.get("summary") or "").replace("\n", " ")
        lines.append(f"| `{gid}` | {g['title']} | {req} | **{g['status']}** | {summary} |")
    lines.append("")

    if cert["defects"]:
        lines.append("## Defects Blocking Certification")
        lines.append("")
        for d in cert["defects"]:
            lines.append(f"- {d}")
        lines.append("")

    if cert.get("reproduction_commands"):
        lines.append("## Independent Reproduction Commands")
        lines.append("")
        lines.append("```bash")
        for cmd in cert["reproduction_commands"]:
            lines.append(cmd)
        lines.append("```")
        lines.append("")

    if cert.get("notes"):
        lines.append("## Auditor Notes")
        lines.append("")
        lines.append(cert["notes"])
        lines.append("")

    return "\n".join(lines)


def write_certificate(
    cert: dict[str, Any], out_dir: Path = AUDIT_DIR, allow_overwrite: bool = False
) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{cert['certificate_id']}_CERT"
    json_path = out_dir / f"{stem}.json"
    md_path = out_dir / f"{stem}.md"
    if not allow_overwrite and (json_path.exists() or md_path.exists()):
        raise FileExistsError(
            f"Refusing to overwrite immutable audit certificate {stem} "
            "(use a versioned milestone name such as <milestone>_v2)"
        )
    json_path.write_text(json.dumps(cert, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(cert), encoding="utf-8")
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--system", choices=("2fe2s", "n2", "4fe4s"), required=True)
    ap.add_argument("--milestone", required=True)
    ap.add_argument("--author", choices=("fe2s2", "n2", "fe4s4"), required=True)
    ap.add_argument("--claim-summary", required=True)
    ap.add_argument(
        "--claim-lane",
        choices=("deployable", "oracle", "classical-calibration", "emulator-calibration"),
        required=True,
    )
    ap.add_argument(
        "--scientific-label",
        choices=("CERTIFIED", "VALIDATED", "EXPLORATORY", "DIAGNOSTIC", "NEGATIVE"),
        default="VALIDATED",
    )
    ap.add_argument("--quantum-involved", action="store_true")
    ap.add_argument(
        "--scope",
        choices=("full-claim", "gate1-provenance", "helios-calibration"),
        default="full-claim",
    )
    ap.add_argument("--gates-json", type=Path, required=True, help="JSON mapping gate_1..gate_8 -> gate evidence dict")
    ap.add_argument("--metrics-json", type=Path, default=None)
    ap.add_argument("--repro-cmd", action="append", default=[])
    ap.add_argument("--notes", default="")
    ap.add_argument("--out-dir", type=Path, default=AUDIT_DIR)
    ap.add_argument("--allow-overwrite", action="store_true")
    args = ap.parse_args(argv)

    gates = json.loads(args.gates_json.read_text(encoding="utf-8"))
    # Attach file hashes if evidence_path is present
    for entry in gates.values():
        ep = entry.get("evidence_path")
        if ep and Path(ep).is_file() and not entry.get("evidence_sha256"):
            entry["evidence_sha256"] = _sha256_file(Path(ep))

    metrics = json.loads(args.metrics_json.read_text(encoding="utf-8")) if args.metrics_json else {}
    cert = build_certificate(
        system=args.system,
        milestone=args.milestone,
        author=args.author,
        claim_summary=args.claim_summary,
        claim_lane=args.claim_lane,
        scientific_label=args.scientific_label,
        quantum_involved=args.quantum_involved,
        gates=gates,
        headline_metrics=metrics,
        reproduction_commands=args.repro_cmd,
        notes=args.notes,
        scope=args.scope,
    )
    jpath, mpath = write_certificate(cert, out_dir=args.out_dir, allow_overwrite=args.allow_overwrite)
    print(json.dumps({"verdict": cert["verdict"], "json": str(jpath), "md": str(mpath)}, indent=2))
    return 0 if cert["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
