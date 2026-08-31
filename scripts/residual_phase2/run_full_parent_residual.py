"""Run full-parent residual ranking from the certified 2Fe OrbOpt state."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from scripts.residual_phase2.streaming_residual_engine import accumulate_residual, deterministic_order, unpack_determinant


def git_head() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    ap.add_argument("--batch-size", type=int, default=2500)
    args = ap.parse_args()
    source = args.source_dir.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    started_utc = datetime.now(timezone.utc).isoformat()
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy")
    eri = np.load(source / "final_eri.npy")
    wf = np.load(source / "determinants.npz")
    coefficients = np.asarray(np.load(source / "coefficients.npy"), dtype=float)
    parents = [Determinant(int(np.asarray(a).reshape(-1)[0]), int(np.asarray(b).reshape(-1)[0])) for a, b in zip(wf["alpha_bits"], wf["beta_bits"])]
    if len(parents) != 53158 or len(coefficients) != len(parents):
        raise ValueError("full-parent input is not the certified 53,158-determinant OrbOpt state")
    for determinant in parents:
        determinant.validate(h1.shape[0], (15, 15))
    source_result = json.loads((source / "result.json").read_text())
    energy_value = source_result.get("energy", source_result.get("reported_energy_eh"))
    if energy_value is None:
        energy_value = source_result.get("energies", {}).get("var")
    if energy_value is None:
        raise ValueError("source result does not contain a variational energy")
    energy = float(energy_value)
    result = accumulate_residual(parents, coefficients, energy, h1.shape[0], h1, eri, float(inp.get("ECORE", 0.0)))
    order = deterministic_order(result, "multireference_en_pt2")
    selected_indices = order[:args.batch_size]
    selected = [unpack_determinant(int(result.candidate_keys[i]), h1.shape[0]) for i in selected_indices]
    np.savez_compressed(
        output / "TOP_RESIDUAL_SELECTION.npz",
        alpha=np.asarray([d.alpha for d in selected], dtype=np.uint64),
        beta=np.asarray([d.beta for d in selected], dtype=np.uint64),
        g_a=result.couplings[selected_indices],
        h_aa=result.diagonal[selected_indices],
        en_pt2=result.en_pt2[selected_indices],
        hci_score=result.max_hci_couplings[selected_indices],
        source_basis_size=np.asarray(len(parents), dtype=np.int64),
        batch_size=np.asarray(len(selected), dtype=np.int64),
    )
    summary = {
        "status": "PASS",
        "execution_sha": git_head(),
        "started_utc": started_utc,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "source_basis_size": len(parents),
        "selected_batch_size": len(selected),
        "energy_eh": energy,
        "candidate_count": int(len(result.candidate_keys)),
        "raw_connected": result.raw_connected,
        "streaming_wall_seconds": result.wall_seconds,
        "streaming_cpu_seconds": result.cpu_seconds,
        "total_wall_seconds": time.perf_counter() - started,
        "peak_rss_kb": result.peak_rss_kb,
        "batch_size": args.batch_size,
        "selection_artifact": str((output / "TOP_RESIDUAL_SELECTION.npz").resolve()),
        "selection_sha256": sha256(output / "TOP_RESIDUAL_SELECTION.npz"),
        "fcidump_sha256": sha256(source / "input.fcidump"),
        "orbital_epoch": "ORBITAL_EPOCH_1_ORBOPT",
        "platform": platform.platform(),
        "provider_calls": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
    }
    (output / "FULL_PARENT_RESIDUAL.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
