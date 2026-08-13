"""Independently replay the public natural-basis top-512 projected energy."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, required=True)
    parser.add_argument("--support", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    from chemistry.budget_sqd.determinants import Determinant
    from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

    fcidump_path = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    support_path = args.support if args.support.is_absolute() else ROOT / args.support
    output = args.output if args.output.is_absolute() else ROOT / args.output
    parsed = fcidump.read(str(fcidump_path))
    h1e = np.asarray(parsed.get("H1", parsed.get("h1e")), dtype=float)
    eri_raw = np.asarray(parsed.get("H2", parsed.get("h2e")), dtype=float)
    eri = np.asarray(ao2mo.restore(1, eri_raw, 20), dtype=float)
    ecore = float(parsed.get("ecore", parsed.get("ECORE", 0.0)))
    determinants = []
    with support_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            alpha = sum(1 << i for i, value in enumerate(str(row["alpha"])) if value == "1")
            beta = sum(1 << i for i, value in enumerate(str(row["beta"])) if value == "1")
            determinants.append(Determinant(alpha, beta))
    result = solve_exact_joint_subspace(determinants, h1e, eri, ecore, (15, 15))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_PUBLIC_NATURAL_SUPPORT_ENERGY_REPLAY",
        "system": "2fe_2s_30e_20o",
        "basis": "public Davidson natural-orbital representation",
        "fcidump_source": str(fcidump_path.relative_to(ROOT)),
        "fcidump_sha256": sha256(fcidump_path),
        "support_source": str(support_path.relative_to(ROOT)),
        "support_sha256": sha256(support_path),
        "support_size": len(determinants),
        "energy_Eh": float(result.variational_energy),
        "residual_norm": float(result.residual_norm),
        "converged": bool(result.converged),
        "public_reported_energy_Eh": -116.48626027879892,
        "public_reported_energy_difference_Eh": float(result.variational_energy + 116.48626027879892),
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
