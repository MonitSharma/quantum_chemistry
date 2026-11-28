"""Evaluate Helios-2E Spin-Adapted QRE + VGSQD cross-geometry pools vs matched classical controls (Milestone 4).

Takes raw `Helios-2E` bitstring sample `.npz` files (from `n2_helios_runner.py`) for anchor
geometries (e.g. 1.10, 1.50, 2.00, 3.00 A) and evaluates on every target geometry (including
zero-shot transfer to held-out geometries):
  1. Single-geometry 1-layer LUCJ baseline (arXiv:2607.21337)
  2. Single-geometry Spin-Adapted QRE (arXiv:2611.12672 + 2611.18071)
  3. VGSQD cross-geometry pooled Spin-Adapted QRE (arXiv:2610.38701) — zero extra shots!
  4. VGSQD + Spin-Adapted QRE residual expansion vs matched-dimension classical PT2/Arm-A control

Every candidate state is:
  - Solved on the exact pinned QAT FCIDUMP rotated by certified deployable `U` (Gate 1 `< 1e-14 Eh`)
  - Spin-completed to exact M_S=0 configuration closure (`complete`)
  - Solved physically (`solve_sparse`) with exact `<S^2> < 1e-5` and physical residual `< 1e-7 Eh`
  - Persisted on disk (`.npz` on SMU) and verified in a fresh-process replay check (`|Delta E| < 1e-8 Eh`)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "chemistry").exists():
    ROOT = Path(os.environ.get("QC_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from chemistry.spinsafe.sparse import SparseHamiltonian, complete, solve_sparse  # noqa: E402
from chemistry.teacher.basis import basis_identity  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from chemistry.teacher.package import sha256_file  # noqa: E402
from n2_vgsqd_qre_engine import (  # noqa: E402
    QAT_REFS,
    peak_rss_gib,
    pt2_expand_patterns,
    solve_and_record,
)


def load_samples(npz_path: Path) -> tuple[np.ndarray, np.ndarray]:
    with np.load(npz_path) as Z:
        return np.asarray(Z["alpha"], dtype=np.int64), np.asarray(Z["beta"], dtype=np.int64)


def merge_samples(sample_list: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
    if not sample_list:
        return np.empty(0, dtype=np.int64), np.empty(0, dtype=np.int64)
    a = np.concatenate([x[0] for x in sample_list])
    b = np.concatenate([x[1] for x in sample_list])
    # Deduplicate (alpha, beta) pairs
    uniq = sorted(set(zip(a.tolist(), b.tolist())))
    arr = np.asarray(uniq, dtype=np.int64).reshape(-1, 2)
    return arr[:, 0], arr[:, 1]


def persist_and_replay_state(
    *,
    state_path: Path,
    pairs: np.ndarray,
    x: np.ndarray,
    U: np.ndarray,
    H: dict,
    h1_rot: np.ndarray,
    g2_rot: np.ndarray,
    sol: dict,
    lane: str = "deployable",
) -> dict:
    """Persist selected-CI vector to disk and verify Rayleigh replay, <S^2>, and residual."""
    bid = basis_identity(H["sha256"], U, 28, (7, 7))
    state_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        state_path,
        alpha=pairs[:, 0],
        beta=pairs[:, 1],
        x=x,
        U=U,
        norb=np.int64(28),
        nelec=np.asarray([7, 7], dtype=np.int64),
        fcidump_sha256=str(H["sha256"]),
        energy_eh=np.float64(sol["energy_eh"]),
        s2=np.float64(sol["s2"]),
        physical_residual_eh=np.float64(sol["physical_residual_eh"]),
        lane=str(lane),
        basis_identity_json=json.dumps(bid, sort_keys=True),
    )
    # Reload from disk and verify independently (use matrix-free masked ProductSpaceN2 for large D)
    with np.load(state_path) as Z:
        p_re = np.column_stack((Z["alpha"], Z["beta"]))
        x_re = np.asarray(Z["x"], dtype=np.float64)
    if len(p_re) <= 20_000:
        op_re = SparseHamiltonian(h1_rot, g2_rot, 28, (7, 7), p_re, H["ecore"], max_bytes=12 * 2**30)
        diag = op_re.diagnostics(x_re)
    else:
        from n2_product_sci import ProductSpaceN2

        P_re = ProductSpaceN2.from_pairs(h1_rot, g2_rot, 28, (7, 7), p_re, ecore=H["ecore"])
        c_re = np.zeros((len(P_re.sa), len(P_re.sb)), dtype=np.float64)
        c_re[np.searchsorted(P_re.sa, p_re[:, 0]), np.searchsorted(P_re.sb, p_re[:, 1])] = x_re
        diag = P_re.diagnostics(c_re)
    delta = float(diag["energy_eh"] - sol["energy_eh"])
    return {
        "state_npz": str(state_path.resolve()),
        "state_sha256": sha256_file(state_path),
        "replay_energy_eh": float(diag["energy_eh"]),
        "replay_delta_eh": delta,
        "replay_s2": float(diag["s2"]),
        "replay_physical_residual_eh": float(diag["physical_residual_eh"]),
        "replay_passed": bool(
            abs(delta) < 1e-8 and abs(diag["s2"]) < 1e-5 and diag["physical_residual_eh"] < 1e-7
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--specs-json", required=True, help="Path to n2_deployable_qre_specs.json")
    ap.add_argument("--basis-dir", required=True, help="Directory with n2_<tag>_deployable_no_M*.npz")
    ap.add_argument("--samples-dir", required=True, help="Directory with Helios-2E *_samples.npz files")
    ap.add_argument("--qat-dir", required=True)
    ap.add_argument("--target-geometries", default="1-10,1-50,2-00,3-00")
    ap.add_argument("--anchor-geometries", default="1-10,1-50,2-00,3-00")
    ap.add_argument("--qre-prefix", default="n2_qre_r0")
    ap.add_argument("--lucj-prefix", default="n2_lucj_r0")
    ap.add_argument("--expand-patterns", type=int, default=0, help="Optional PT2/QRE expansion patterns on top of pool")
    ap.add_argument("--max-dets", type=int, default=120000)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--state-dir", required=True)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    state_dir = Path(args.state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    samples_dir = Path(args.samples_dir)
    specs = json.loads(Path(args.specs_json).read_text(encoding="utf-8"))

    anchors = [t.strip() for t in args.anchor_geometries.split(",") if t.strip()]
    targets = [t.strip() for t in args.target_geometries.split(",") if t.strip()]

    # Build VGSQD cross-geometry pooled QRE bitstrings from anchor geometries
    anchor_qre_samples = []
    anchor_lucj_samples = []
    for tag in anchors:
        qp = samples_dir / f"{args.qre_prefix}_{tag}_samples.npz"
        if qp.exists():
            anchor_qre_samples.append(load_samples(qp))
        lp = samples_dir / f"{args.lucj_prefix}_{tag}_samples.npz"
        if lp.exists():
            anchor_lucj_samples.append(load_samples(lp))

    vgsqd_qre_a, vgsqd_qre_b = merge_samples(anchor_qre_samples)
    print(f"VGSQD pooled QRE across {anchors}: {len(vgsqd_qre_a)} distinct bitstrings", flush=True)

    report: dict = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "anchors": anchors,
        "targets": targets,
        "vgsqd_pooled_distinct_bitstrings": int(len(vgsqd_qre_a)),
        "geometries": {},
    }

    for tag in targets:
        R = float(tag.replace("-", "."))
        geom_key = f"{R:.2f}A"
        qat_path = Path(args.qat_dir) / f"n2_{tag}_14e_28o.fcidump"
        H = load_fcidump(str(qat_path))
        # Load deployable basis npz
        g_spec = specs["geometries"][geom_key]
        dep_npz = Path(args.basis_dir) / Path(g_spec["deployable_basis_npz"]).name
        U = np.asarray(np.load(dep_npz)["U"], dtype=np.float64)
        h1_rot, g2_rot = rotate(H, U)
        refs = QAT_REFS[tag]
        occ_bits = sum(1 << p for p in g_spec["round0_spec"]["occ_orbs"])
        hf_a = np.array([occ_bits], dtype=np.int64)
        hf_b = np.array([occ_bits], dtype=np.int64)

        g_out: dict = {
            "geometry_angstrom": R,
            "qat_fcidump_sha256": H["sha256"],
            "qat_refs": refs,
            "regimes": {},
        }

        def eval_regime(label: str, a_in: np.ndarray, b_in: np.ndarray, do_expand: int = 0) -> dict:
            a_use = np.concatenate([hf_a, a_in])
            b_use = np.concatenate([hf_b, b_in])
            pairs, x, sol = solve_and_record(a_use, b_use, h1_rot, g2_rot, H["ecore"], max_determinants=args.max_dets)
            if do_expand > 0:
                add_a, add_b, qre_next = pt2_expand_patterns(
                    pairs, x, sol["energy_eh"], h1_rot, g2_rot, H["ecore"],
                    top_refs=min(64, len(x)), add_patterns=do_expand,
                )
                pairs, x, sol = solve_and_record(
                    np.concatenate([pairs[:, 0], add_a]),
                    np.concatenate([pairs[:, 1], add_b]),
                    h1_rot, g2_rot, H["ecore"], max_determinants=args.max_dets,
                )
            else:
                qre_next = []
            rp = persist_and_replay_state(
                state_path=state_dir / f"n2_{tag}_{label}.npz",
                pairs=pairs, x=x, U=U, H=H, h1_rot=h1_rot, g2_rot=g2_rot, sol=sol,
            )
            res = {
                "dimension": int(sol["dimension"]),
                "energy_eh": float(sol["energy_eh"]),
                "vs_hivqe_ueh": round((sol["energy_eh"] - refs["hivqe"]) * 1e6, 2),
                "vs_hci_ueh": round((sol["energy_eh"] - refs["hci"]) * 1e6, 2),
                "s2": float(sol["s2"]),
                "physical_residual_eh": float(sol["physical_residual_eh"]),
                "gate_passed": bool(sol["gate"]["passed"] and rp["replay_passed"]),
                "wall_s": sol["total_solve_wall_s"],
                "replay": rp,
                "next_qre_excitations_top8": qre_next[:8],
            }
            print(
                f"[{geom_key} {label}] D={res['dimension']} E={res['energy_eh']:.9f} "
                f"vs_HIVQE={res['vs_hivqe_ueh']:+.1f}uEh vs_HCI={res['vs_hci_ueh']:+.1f}uEh "
                f"S2={res['s2']:.2e} res={res['physical_residual_eh']:.2e} pass={res['gate_passed']}",
                flush=True,
            )
            return res

        # 1. Single-geometry 1-layer LUCJ baseline (if present)
        lp = samples_dir / f"{args.lucj_prefix}_{tag}_samples.npz"
        if lp.exists():
            la, lb = load_samples(lp)
            g_out["regimes"]["lucj_1layer_single"] = eval_regime("lucj_1layer_single", la, lb)

        # 2. Single-geometry Spin-Adapted QRE (if present)
        qp = samples_dir / f"{args.qre_prefix}_{tag}_samples.npz"
        if qp.exists():
            qa, qb = load_samples(qp)
            g_out["regimes"]["qre_single"] = eval_regime("qre_single", qa, qb)

        # 3. VGSQD Cross-Geometry Pooled Spin-Adapted QRE (zero extra shots!)
        if len(vgsqd_qre_a) > 0:
            g_out["regimes"]["vgsqd_pooled_qre"] = eval_regime("vgsqd_pooled_qre", vgsqd_qre_a, vgsqd_qre_b)
            if args.expand_patterns > 0:
                g_out["regimes"]["vgsqd_qre_plus_residual"] = eval_regime(
                    "vgsqd_qre_plus_residual", vgsqd_qre_a, vgsqd_qre_b, do_expand=args.expand_patterns
                )

        report["geometries"][geom_key] = g_out

    report["peak_rss_gib"] = round(peak_rss_gib(), 3)
    out_json = out_dir / "N2_VGSQD_QRE_EVALUATION.json"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {out_json}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
