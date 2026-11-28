"""Export standardized WP0.1 teacher packages from replayed N2 SU(2) DMRG MPS states (Milestone 3).

Matches the exact `teacher-package/1` (`source_format="sparse_npz"`) schema in
`chemistry/teacher/package.py` and `chemistry/teacher/sparse.py`.

For a finished, replayed N2 D2h-NO SU(2) DMRG run:
  1. Verifies pinned QAT tracker FCIDUMP SHA-256 and exact orthogonal transform U.
  2. Copies the retained MPS scratch (source checkpoint is never mutated) and extracts
     dominant CSF spatial patterns via `driver.get_csf_coefficients`.
  3. Ranks spatial patterns by summed CSF weight, takes the top patterns up to `--target-dim`
     spin-completed determinants, and applies exact spin completion (`complete`).
  4. Solves the exact singlet ground state (`solve_sparse`) on the *exact* rotated pinned
     QAT Hamiltonian (`U^T H_qat U`) to get exact PySCF-convention signed amplitudes `x`,
     exact `<S^2> < 1e-12`, and exact physical projected residual `< 1e-8 Eh`.
  5. Writes the sparse wavefunction `.npz` (to `--state-dir`, e.g. on SMU `/home/hclau/swarm_runs/n2/m3_teachers/`)
     and the compact WP0.1 JSON manifest (to `--manifest-dir`, committed in `results/n2_swarm/teachers/`).
  6. Supports `--validate-only <manifest.json>` for independent fresh-process WP0.1 gate
     verification (reloads via `load_teacher`, rebuilds `SparseHamiltonian` from pinned QAT
     FCIDUMP + `U`, checks `|Delta E| < 1e-8 Eh`, `|<S^2>| < 1e-5`, residual `< 1e-7 Eh`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "chemistry").exists():
    ROOT = Path(os.environ.get("QC_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(ROOT))

from chemistry.spinsafe.sparse import SparseHamiltonian, complete, solve_sparse  # noqa: E402
from chemistry.teacher.basis import basis_identity  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from chemistry.teacher.package import SCHEMA, load_teacher, sha256_file  # noqa: E402


E_TOL = 1e-8
S2_TOL = 1e-5
RES_TOL = 1e-7


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def patterns_from_csfs(confs: np.ndarray, weights: np.ndarray, order: list[int], norb: int):
    """Map block2 CSF occupations (0=empty, 1/2=singly, 3=doubly) to orbital-order (d, o, w)."""
    confs = np.asarray(confs, dtype=np.int64)
    bits = np.int64(1) << np.asarray(order, dtype=np.int64)
    dbl = ((confs == 3) * bits).sum(axis=1)
    opn = (((confs == 1) | (confs == 2)) * bits).sum(axis=1)
    key = (dbl << 32) | opn
    uniq, inv = np.unique(key, return_inverse=True)
    w = np.bincount(inv, weights=weights)
    return uniq >> 32, uniq & np.int64(0xFFFFFFFF), w


def representatives_from_patterns(dbl: np.ndarray, opn: np.ndarray, norb: int):
    """Return one Ms=0 determinant representative (alpha, beta) per spatial pattern."""
    alpha = np.empty(len(dbl), dtype=np.int64)
    beta = np.empty(len(dbl), dtype=np.int64)
    for idx, (d, o) in enumerate(zip(dbl.tolist(), opn.tolist())):
        opens = [p for p in range(norb) if (o >> p) & 1]
        half = len(opens) // 2
        a_open = sum(1 << p for p in opens[:half])
        b_open = sum(1 << p for p in opens[half:])
        alpha[idx] = d | a_open
        beta[idx] = d | b_open
    return alpha, beta


def write_sparse_teacher_package(
    *,
    name: str,
    lane: str,
    fcidump_path: str,
    fcidump_sha256: str,
    U: np.ndarray,
    pairs: np.ndarray,
    x: np.ndarray,
    solution: dict,
    state_npz_path: Path,
    manifest_json_path: Path,
    extra_recorded: dict | None = None,
    notes: str = "",
) -> dict:
    """Persist sparse teacher .npz and WP0.1 teacher-package/1 JSON manifest."""
    norb = int(U.shape[0])
    nelec = (7, 7)
    bid = basis_identity(fcidump_sha256, U, norb, nelec)
    state_npz_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_json_path.parent.mkdir(parents=True, exist_ok=True)

    np.savez_compressed(
        state_npz_path,
        alpha=np.asarray(pairs[:, 0], dtype=np.int64),
        beta=np.asarray(pairs[:, 1], dtype=np.int64),
        x=np.asarray(x, dtype=np.float64),
        U=np.asarray(U, dtype=np.float64),
        norb=np.int64(norb),
        nelec=np.asarray(nelec, dtype=np.int64),
        fcidump_sha256=str(fcidump_sha256),
        energy_eh=np.float64(solution["energy_eh"]),
        s2=np.float64(solution["s2"]),
        physical_residual_eh=np.float64(solution["physical_residual_eh"]),
        basis_identity_json=json.dumps(bid, sort_keys=True),
    )

    recorded = {
        "energy_eh": float(solution["energy_eh"]),
        "s2": float(solution["s2"]),
        "physical_residual_eh": float(solution["physical_residual_eh"]),
        "dimension": int(solution["dimension"]),
        "spin_closed": bool(solution["spin_closed"]),
        "nnz": int(solution["nnz"]),
        **(extra_recorded or {}),
    }

    manifest = {
        "schema": SCHEMA,
        "name": name,
        "lane": lane,
        "source_format": "sparse_npz",
        "source": str(state_npz_path.resolve()),
        "source_sha256": sha256_file(state_npz_path),
        "basis": None,
        "basis_sha256": None,
        "basis_identity": bid,
        "fcidump": os.path.abspath(fcidump_path),
        "fcidump_sha256": str(fcidump_sha256),
        "norb": norb,
        "nelec": list(nelec),
        "encoding": {
            "string_bit": "bit p set = spatial orbital p occupied",
            "qubit_order": "alpha p -> qubit p; beta p -> qubit norb+p",
            "grid": "sparse paired occupations (alpha[k], beta[k]) with signed amplitude x[k]",
            "sign_convention": "PySCF: alpha creators left of beta, ascending orbital order",
            "orbitals": "fcidump rotated by U: h' = U^T h U",
        },
        "recorded": recorded,
        "notes": notes,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    manifest_json_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def validate_sparse_teacher_fresh(manifest_path: Path, out_json: Path | None = None, max_csr_gib: float = 16.0) -> dict:
    """WP0.1 fresh-process validation for 28-orbital sparse N2 teachers (never allocates full grid)."""
    t0 = time.time()
    T = load_teacher(str(manifest_path), verify_hash=True)
    H = load_fcidump(T.fcidump, T.fcidump_sha256)
    h1_rot, g2_rot = rotate(H, T.U)
    pairs = np.column_stack((T.alpha, T.beta))

    # Verify exact spin completion
    closed = complete(T.alpha, T.beta, T.norb, T.nelec, max_determinants=len(pairs) + 1024)
    spin_closed = bool(len(closed) == len(pairs) and np.array_equal(closed, pairs))

    op = SparseHamiltonian(h1_rot, g2_rot, T.norb, T.nelec, pairs, H["ecore"], max_bytes=int(max_csr_gib * 2**30))
    diag = op.diagnostics(T.coefficients)

    r = T.recorded
    with np.load(T.manifest["source"]) as Z_raw:
        raw_norm = float(np.linalg.norm(np.asarray(Z_raw["x"], dtype=np.float64)))
    checks = {
        "hash_and_schema": True,
        "orthogonality": bool(float(np.abs(T.U.T @ T.U - np.eye(T.norb)).max()) < 1e-12),
        "unit_norm": bool(abs(raw_norm - 1.0) < 1e-8 and abs(float(np.linalg.norm(T.coefficients)) - 1.0) < 1e-8),
        "energy_match": bool(abs(diag["energy_eh"] - r["energy_eh"]) < E_TOL),
        "singlet_s2": bool(abs(diag["s2"]) < S2_TOL),
        "physical_residual": bool(diag["physical_residual_eh"] < RES_TOL),
        "spin_closed": spin_closed,
    }
    rec = {
        "schema_version": 1,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "manifest": str(manifest_path.resolve()),
        "manifest_sha256": sha256_file(manifest_path),
        "name": T.name,
        "lane": T.lane,
        "norb": T.norb,
        "nelec": list(T.nelec),
        "fcidump_sha256": T.fcidump_sha256,
        "support_dimension": int(len(pairs)),
        "support_spin_closed": spin_closed,
        "replay_energy_eh": float(diag["energy_eh"]),
        "recorded_energy_eh": float(r["energy_eh"]),
        "delta_energy_eh": float(diag["energy_eh"] - r["energy_eh"]),
        "replay_s2": float(diag["s2"]),
        "replay_physical_residual_eh": float(diag["physical_residual_eh"]),
        "checks": checks,
        "passed": bool(all(checks.values())),
        "tolerances": {"energy_eh": E_TOL, "s2": S2_TOL, "residual_eh": RES_TOL},
        "wall_s": round(time.time() - t0, 3),
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    return rec


def export_from_dmrg_run(args) -> int:
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    t0 = time.time()
    src_dir = Path(args.source_run).resolve()
    P = json.loads((src_dir / "progress.json").read_text(encoding="utf-8"))
    assert P.get("status") == "replayed", f"Source DMRG run not replayed: {P.get('status')}"

    R = float(P["geometry_angstrom"])
    tag = f"{R:.2f}".replace(".", "-")
    H = load_fcidump(args.qat_fcidump)
    U = np.asarray(np.load(args.u_npz)[args.u_key], dtype=np.float64)
    assert float(np.abs(U.T @ U - np.eye(28)).max()) < 1e-12, "U is not orthogonal"

    # Extract CSF configurations from a temporary copy of the retained MPS scratch
    tmp_scratch = Path(tempfile.mkdtemp(prefix=f"n2_teacher_{tag}_", dir=args.tmp_dir))
    try:
        t_cp = time.time()
        shutil.copytree(src_dir / "scratch", tmp_scratch / "scratch")
        nos = [int(x) for x in np.load(src_dir / "no_rotation.npz")["orbsym"]]
        order = [int(i) for i in P["order"]]
        drv = DMRGDriver(
            scratch=str(tmp_scratch / "scratch"),
            symm_type=SymmetryTypes.SU2,
            clean_scratch=False,
            n_threads=args.threads,
            stack_mem=int(args.stack_gib * (1024 ** 3)),
        )
        drv.initialize_system(n_sites=28, n_elec=14, spin=0, orb_sym=[nos[i] for i in order])
        ket = drv.load_mps(tag="KET")
        confs, coefs = drv.get_csf_coefficients(ket, cutoff=args.cutoff, max_print=args.max_csf, iprint=0)
        coefs = np.asarray(coefs, dtype=np.float64)
        t_csf = time.time() - t_cp
    finally:
        shutil.rmtree(tmp_scratch, ignore_errors=True)

    dbl, opn, w = patterns_from_csfs(confs, coefs ** 2, order, 28)
    # Verify electron count = 14
    nel = np.array([2 * int(d).bit_count() + int(o).bit_count() for d, o in zip(dbl.tolist(), opn.tolist())])
    if np.any(nel != 14):
        raise RuntimeError("CSF decoding produced incorrect electron count != 14")

    rank = np.argsort(-w, kind="stable")
    k_open = np.array([int(o).bit_count() for o in opn[rank].tolist()], dtype=np.int64)
    sizes = np.array([comb(int(k), int(k) // 2) for k in k_open], dtype=np.int64)
    cum = np.cumsum(sizes)
    n_keep = max(1, int(np.searchsorted(cum, args.target_dim, side="right")))
    keep = rank[:n_keep]
    alpha_rep, beta_rep = representatives_from_patterns(dbl[keep], opn[keep], 28)
    pairs = complete(alpha_rep, beta_rep, 28, (7, 7), max_determinants=int(cum[n_keep - 1]) + 1024)

    # Solve exact spin-completed selected-CI state on exact rotated pinned QAT Hamiltonian
    h1_rot, g2_rot = rotate(H, U)
    x, op, sol = solve_sparse(
        h1_rot,
        g2_rot,
        28,
        (7, 7),
        pairs,
        H["ecore"],
        penalty=0.05,
        max_bytes=int(args.max_csr_gib * (1024 ** 3)),
        tol=1e-8,
        maxsub=30,
        keep=8,
    )
    if not sol["gate"]["passed"]:
        raise RuntimeError(f"Sparse teacher physical gate failed: {sol['gate']}")

    last_dmrg = P["stages"].get("polish") or P["ladder"][-1]
    name = f"n2_{tag}_d2h_no_dmrg_M{last_dmrg['M']}_teacher"
    state_npz = Path(args.state_dir) / f"{name}.npz"
    manifest_json = Path(args.manifest_dir) / f"{name}.json"

    extra = {
        "geometry_angstrom": R,
        "dmrg_source_run": str(src_dir),
        "dmrg_bond_dim": int(last_dmrg["M"]),
        "dmrg_replayed_energy_eh": float(last_dmrg["energy"]),
        "csf_cutoff": float(args.cutoff),
        "n_csf_extracted": int(len(coefs)),
        "csf_extracted_weight": float(np.sum(coefs ** 2)),
        "n_patterns_found": int(len(w)),
        "n_patterns_kept": int(len(keep)),
        "kept_csf_weight": float(w[keep].sum()),
        "delta_from_dmrg_eh": float(sol["energy_eh"] - float(last_dmrg["energy"])),
        "export_wall_s": round(time.time() - t0, 3),
        "csf_extract_wall_s": round(t_csf, 3),
        "peak_rss_gib": round(peak_rss_gib(), 3),
    }

    manifest = write_sparse_teacher_package(
        name=name,
        lane="oracle",
        fcidump_path=args.qat_fcidump,
        fcidump_sha256=H["sha256"],
        U=U,
        pairs=pairs,
        x=x,
        solution=sol,
        state_npz_path=state_npz,
        manifest_json_path=manifest_json,
        extra_recorded=extra,
        notes=(
            f"N2 R={R:.2f}A WP0.1 oracle teacher extracted from replayed SU(2) DMRG M={last_dmrg['M']} "
            f"MPS via CSF spatial patterns, spin-completed to {len(pairs)} determinants, and solved "
            f"exactly on the pinned QAT FCIDUMP rotated by certified orthogonal U ({args.u_key})."
        ),
    )
    print(
        f"[N2 {R:.2f}A teacher] D={len(pairs)} E_sci={sol['energy_eh']:.10f} "
        f"E_dmrg={last_dmrg['energy']:.10f} dE={(sol['energy_eh']-last_dmrg['energy'])*1e6:+.1f}uEh "
        f"S2={sol['s2']:.2e} res={sol['physical_residual_eh']:.2e} -> {manifest_json}",
        flush=True,
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--validate-only", help="Validate an existing WP0.1 teacher manifest in a fresh process")
    ap.add_argument("--val-out", help="Output JSON path for --validate-only")
    ap.add_argument("--source-run", help="Finished replayed N2 DMRG run directory")
    ap.add_argument("--qat-fcidump", help="Pinned QAT tracker FCIDUMP path")
    ap.add_argument("--u-npz", help="Path to certified U transforms .npz")
    ap.add_argument("--u-key", default="U_qat_to_d2h_no", help="Key in --u-npz")
    ap.add_argument("--state-dir", help="Directory for large sparse .npz state files (on SMU)")
    ap.add_argument("--manifest-dir", help="Directory for compact WP0.1 JSON manifests")
    ap.add_argument("--target-dim", type=int, default=60000, help="Target spin-completed determinant dimension")
    ap.add_argument("--cutoff", type=float, default=1e-4, help="CSF amplitude cutoff for get_csf_coefficients")
    ap.add_argument("--max-csf", type=int, default=2000000)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--stack-gib", type=float, default=16.0)
    ap.add_argument("--max-csr-gib", type=float, default=12.0)
    ap.add_argument("--tmp-dir", default="/tmp")
    args = ap.parse_args()

    if args.validate_only:
        out_p = Path(args.val_out) if args.val_out else Path(args.validate_only).with_suffix(".validation.json")
        rec = validate_sparse_teacher_fresh(Path(args.validate_only), out_p, max_csr_gib=args.max_csr_gib)
        print(json.dumps(rec, indent=2), flush=True)
        return 0 if rec["passed"] else 1

    return export_from_dmrg_run(args)


if __name__ == "__main__":
    raise SystemExit(main())
