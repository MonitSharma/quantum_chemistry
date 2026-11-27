"""Milestone 4 Full 4-Way Evaluation: 56q Helios-2E Spin-Adapted QRE + VGSQD + D2h-COO + Fresh Replay.

Evaluates on N2 cc-pVDZ CAS(14e,28o) [56q] in strictly deployable D2h-NO / D2h-COO bases
(rotated directly from pinned QAT tracker FCIDUMPs, `classical-provenance/1`, ZERO oracle leakage):
  - Arm 1 (Baseline): Single-geometry 1-layer LUCJ (arXiv:2607.21337) from Helios-2E shots
  - Arm 2 (Single-Geom QRE): Single-geometry Spin-Adapted QRE (arXiv:2611.12672 + 2611.18071)
  - Arm 3 (VGSQD Pooled QRE): Cross-geometry pooled Helios-2E Spin-Adapted QRE (arXiv:2610.38701),
                              both raw quantum support AND EN-PT2 spin-complete K-ladder + zero-shot
                              transfer to held-out geometries (0.80, 0.90, 1.00, 1.20, 2.50 A)
  - Arm 4 (Matched Classical Control): Zero quantum shots, identical deployable basis, identical
                                       EN-PT2 half-string expansion, identical spin-complete K x K solver
  - Bonus Noisy Check: QSystemErrorModel chi=64 vs noiseless chi=128 at 2.00 A

Supports `--mode run` and `--mode replay` (independent fresh-process Gates 1-7 verifier).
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

from chemistry.teacher.basis import basis_identity, npz_provenance, provenance as basis_provenance, verified_lane  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from chemistry.teacher.package import sha256_file  # noqa: E402
from n2_coo_orbitals import (  # noqa: E402
    compute_spin_summed_rdm12_from_product_ci,
    optimize_orbitals_for_fixed_rdms,
    rotate_integrals,
)
from n2_product_vgsqd import (  # noqa: E402
    active_valence_strings,
    expand_half_strings_qre,
    solve_product_singlet,
    spin_complete_core_mask,
)
from n2_vgsqd_qre_engine import (  # noqa: E402
    QAT_REFS,
    UNIVERSAL_ORBSYM,
    build_deployable_d2h_no_basis,
    peak_rss_gib,
)

ALL_9_TAGS = ["0-80", "0-90", "1-00", "1-10", "1-20", "1-50", "2-00", "2-50", "3-00"]
ANCHOR_TAGS = ["1-10", "1-50", "2-00", "3-00"]


def pyscf_d2h_orbsym(R: float) -> list[int]:
    from pyscf import gto, scf, symm

    mol = gto.M(atom=f"N 0 0 0; N 0 0 {R}", basis="cc-pvdz", symmetry="d2h", verbose=0)
    mf = scf.RHF(mol).run(conv_tol=1e-12)
    return [int(x) for x in symm.label_orb_symm(mol, mol.irrep_id, mol.symm_orb, mf.mo_coeff)]


def load_half_strings(npz_path: Path) -> set[int]:
    with np.load(npz_path) as Z:
        a = Z["alpha"].tolist()
        b = Z["beta"].tolist()
    return {int(x) for x in a} | {int(x) for x in b}


def load_or_build_deployable_basis(
    tag: str,
    qat_dir: Path,
    u_cert_dir: Path,
    basis_dir: Path,
    *,
    dmrg_m: int = 250,
    coo_cycles: int = 4,
    coo_core_k: int = 40,
    threads: int = 6,
) -> tuple[dict, float]:
    """Load cached deployable D2h-NO (+ optional D2h-COO) basis or build it from pinned QAT FCIDUMP."""
    R = float(tag.replace("-", "."))
    qat_path = qat_dir / f"n2_{tag}_14e_28o.fcidump"
    H = load_fcidump(str(qat_path))
    basis_dir.mkdir(parents=True, exist_ok=True)
    no_npz = basis_dir / f"n2_{tag}_dep_no_M{dmrg_m}.npz"
    coo_npz = basis_dir / f"n2_{tag}_dep_coo_M{dmrg_m}_c{coo_cycles}.npz"

    prep_wall = 0.0
    if no_npz.exists():
        with np.load(no_npz) as Z:
            U_no = np.asarray(Z["U"], dtype=np.float64)
            occ = np.asarray(Z["occupations"], dtype=np.float64).tolist()
            prov_no = npz_provenance(Z)
            e_prep = float(Z["prep_dmrg_energy_eh"]) if "prep_dmrg_energy_eh" in Z.files else None
            prep_wall += float(Z["prep_wall_s"]) if "prep_wall_s" in Z.files else 0.0
    else:
        u_npz = u_cert_dir / "u_matrices" / f"n2_{tag}_u_transforms.npz"
        U_qat_to_pyscf = np.asarray(np.load(u_npz)["U_qat_to_pyscf_d2h"], dtype=np.float64)
        osym_py = pyscf_d2h_orbsym(R)
        dep = build_deployable_d2h_no_basis(
            str(qat_path), U_qat_to_pyscf, osym_py, dmrg_M=dmrg_m, threads=threads, seed=2026
        )
        U_no = dep["U"]
        occ = dep["occupations"]
        prov_no = dep["provenance"]
        e_prep = dep["prep_dmrg_energy_eh"]
        prep_wall += float(dep["prep_wall_s"])
        np.savez(
            no_npz,
            U=U_no,
            orbsym=np.array(UNIVERSAL_ORBSYM, dtype=np.int64),
            occupations=np.array(occ, dtype=np.float64),
            fcidump_sha256=H["sha256"],
            prep_dmrg_energy_eh=np.float64(e_prep),
            prep_wall_s=np.float64(dep["prep_wall_s"]),
            basis_identity_json=json.dumps(dep["basis_identity"], sort_keys=True),
            provenance_json=json.dumps(prov_no, sort_keys=True),
        )

    h1_no, g2_no = rotate(H, U_no)
    coo_info = {"enabled": coo_cycles > 0, "cycles": []}
    U_final = U_no
    final_npz = no_npz

    if coo_cycles > 0:
        if coo_npz.exists():
            with np.load(coo_npz) as Z:
                U_final = np.asarray(Z["U"], dtype=np.float64)
                coo_info = json.loads(str(Z["coo_info_json"]))
                prep_wall += float(coo_info.get("coo_wall_s", 0.0))
                final_npz = coo_npz
        else:
            t_coo = time.time()
            U_cur = U_no.copy()
            h1_c, g2_c = h1_no.copy(), g2_no.copy()
            occ_orbs = [0, 1, 2, 15, 16, 22, 25]
            S_core = np.array(active_valence_strings(occ_orbs), dtype=np.int64)
            C_core, d_core = solve_product_singlet(S_core, h1_c, g2_c, H["ecore"], tol=1e-8)
            S_core = expand_half_strings_qre(S_core, C_core, h1_c, g2_c, coo_core_k)
            C_core, d_core = solve_product_singlet(S_core, h1_c, g2_c, H["ecore"], tol=1e-8)
            e_start = float(d_core["energy_eh"])
            cyc_logs = []
            for cyc in range(coo_cycles):
                rdm1, rdm2 = compute_spin_summed_rdm12_from_product_ci(S_core, C_core, 28)
                U_step, _, info = optimize_orbitals_for_fixed_rdms(
                    h1_c, g2_c, H["ecore"], rdm1, rdm2, UNIVERSAL_ORBSYM, freeze_core=(0, 15), maxiter=20, max_step=0.18
                )
                if not info["accepted"] or abs(info.get("delta_eh", 0.0)) < 1e-7:
                    cyc_logs.append({"cycle": cyc + 1, **info, "stopped": True})
                    break
                U_cur = U_cur @ U_step
                u_s, _, vt_s = np.linalg.svd(U_cur)
                U_cur = u_s @ vt_s
                h1_c, g2_c = rotate(H, U_cur)
                C_core, d_core = solve_product_singlet(S_core, h1_c, g2_c, H["ecore"], prev_S=S_core, prev_C=C_core, tol=1e-8)
                cyc_logs.append({
                    "cycle": cyc + 1,
                    "core_dim": int(d_core["dimension"]),
                    "core_energy_eh": float(d_core["energy_eh"]),
                    "s2": float(d_core["s2"]),
                    "opt_delta_eh": float(info["delta_eh"]),
                    "max_theta": float(info["max_theta"]),
                })
            coo_wall = round(time.time() - t_coo, 3)
            prep_wall += coo_wall
            e_end = float(d_core["energy_eh"])
            coo_info = {
                "enabled": True,
                "core_K": int(len(S_core)),
                "core_dim": int(d_core["dimension"]),
                "core_e_before_eh": e_start,
                "core_e_after_eh": e_end,
                "core_gain_meh": round((e_start - e_end) * 1e3, 4),
                "coo_wall_s": coo_wall,
                "cycles": cyc_logs,
            }
            U_final = U_cur if e_end < e_start else U_no
            prov_coo = basis_provenance("su2-dmrg-core", H["sha256"], seed=2026)
            b_id_coo = basis_identity(H["sha256"], U_final, 28, (7, 7))
            np.savez(
                coo_npz,
                U=U_final,
                orbsym=np.array(UNIVERSAL_ORBSYM, dtype=np.int64),
                occupations=np.array(occ, dtype=np.float64),
                fcidump_sha256=H["sha256"],
                prep_dmrg_energy_eh=np.float64(e_prep if e_prep is not None else 0.0),
                prep_wall_s=np.float64(prep_wall),
                basis_identity_json=json.dumps(b_id_coo, sort_keys=True),
                provenance_json=json.dumps(prov_coo, sort_keys=True),
                coo_info_json=json.dumps(coo_info, sort_keys=True),
            )
            final_npz = coo_npz

    h1_f, g2_f = rotate(H, U_final)
    b_id = basis_identity(H["sha256"], U_final, 28, (7, 7))
    prov = basis_provenance("su2-dmrg-core" if coo_cycles > 0 else "su2-dmrg-natural-orbitals", H["sha256"], seed=2026)
    assert verified_lane(prov, H["sha256"]) == "deployable"
    return {
        "H": H,
        "U": U_final,
        "h1": h1_f,
        "g2": g2_f,
        "ecore": H["ecore"],
        "basis_npz": str(final_npz),
        "basis_sha256": sha256_file(final_npz),
        "basis_identity": b_id,
        "provenance": prov,
        "prep_dmrg_M": dmrg_m,
        "prep_dmrg_energy_eh": e_prep,
        "coo_info": coo_info,
    }, round(prep_wall, 3)


def evaluate_arm(
    arm_name: str,
    seed_strings: set[int],
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    refs: dict,
    k_ladder: list[int],
    *,
    save_state_path: Path | None = None,
    U: np.ndarray | None = None,
    fcidump_sha256: str = "",
    basis_id: dict | None = None,
    prov: dict | None = None,
) -> dict:
    """Evaluate raw seed support + EN-PT2 spin-complete K-ladder for one experimental arm."""
    occ_orbs = [0, 1, 2, 15, 16, 22, 25]
    # Always guarantee HF + 20-string CAS(6e,6o) spin closure in expanded runs; record raw quantum support separately!
    S_raw = np.array(sorted(seed_strings), dtype=np.int64)
    raw_rec = None
    if len(S_raw) >= 1:
        t_r = time.time()
        C_raw, d_raw = solve_product_singlet(S_raw, h1, g2, ecore, tol=1e-8)
        raw_rec = {
            "K_raw": int(len(S_raw)),
            "dimension": int(d_raw["dimension"]),
            "energy_eh": float(d_raw["energy_eh"]),
            "vs_hivqe_ueh": round((d_raw["energy_eh"] - refs["hivqe"]) * 1e6, 2),
            "vs_hci_ueh": round((d_raw["energy_eh"] - refs["hci"]) * 1e6, 2),
            "s2": float(d_raw["s2"]),
            "physical_residual_eh": float(d_raw["physical_residual_eh"]),
            "passed_gates_4_5": bool(d_raw["passed_gates_4_5"]),
            "wall_s": round(time.time() - t_r, 3),
        }

    S = np.array(sorted(seed_strings | set(active_valence_strings(occ_orbs))), dtype=np.int64)
    C, d0 = solve_product_singlet(S, h1, g2, ecore, tol=1e-8)
    steps = []
    for K in k_ladder:
        t_s = time.time()
        S_next = expand_half_strings_qre(S, C, h1, g2, K)
        C_next, diag = solve_product_singlet(S_next, h1, g2, ecore, prev_S=S, prev_C=C, tol=1e-8)
        S, C = S_next, C_next
        rec = {
            "K": int(len(S)),
            "dimension": int(diag["dimension"]),
            "grid_dim": int(diag.get("spin_complete_stats", {}).get("grid_dim", len(S) ** 2)),
            "kept_fraction": diag.get("spin_complete_stats", {}).get("kept_fraction"),
            "energy_eh": float(diag["energy_eh"]),
            "vs_hivqe_ueh": round((diag["energy_eh"] - refs["hivqe"]) * 1e6, 2),
            "vs_hci_ueh": round((diag["energy_eh"] - refs["hci"]) * 1e6, 2),
            "s2": float(diag["s2"]),
            "physical_residual_eh": float(diag["physical_residual_eh"]),
            "passed_gates_4_5": bool(diag["passed_gates_4_5"]),
            "wall_s": round(time.time() - t_s, 3),
        }
        steps.append(rec)
        print(
            f"  [{arm_name:18s} K={rec['K']:4d} D={rec['dimension']:9,d}] E={rec['energy_eh']:.9f} "
            f"vs_HIVQE={rec['vs_hivqe_ueh']:+8.1f}uEh S2={rec['s2']:.2e} res={rec['physical_residual_eh']:.2e} "
            f"pass={rec['passed_gates_4_5']} ({rec['wall_s']}s)",
            flush=True,
        )

    state_meta = None
    if save_state_path is not None and steps:
        save_state_path.parent.mkdir(parents=True, exist_ok=True)
        mask, _ = spin_complete_core_mask(S)
        np.savez_compressed(
            save_state_path,
            U=U,
            S=S,
            c=C,
            mask=mask,
            norb=np.int64(28),
            nelec=np.asarray([7, 7], dtype=np.int64),
            fcidump_sha256=fcidump_sha256,
            basis_identity_json=json.dumps(basis_id, sort_keys=True),
            provenance_json=json.dumps(prov, sort_keys=True),
            energy_eh=np.float64(steps[-1]["energy_eh"]),
            s2=np.float64(steps[-1]["s2"]),
            physical_residual_eh=np.float64(steps[-1]["physical_residual_eh"]),
        )
        state_meta = {
            "state_npz": str(save_state_path.resolve()),
            "state_sha256": sha256_file(save_state_path),
            "dimension": int(steps[-1]["dimension"]),
        }

    return {"arm": arm_name, "n_seed_half_strings": len(seed_strings), "raw_seed_eval": raw_rec, "steps": steps, "persisted_state": state_meta}


def run_fresh_replay(state_dir: Path, qat_dir: Path, out_json: Path) -> int:
    """Independent fresh-process Gates 1-5 & 7 verifier for every persisted M4 state .npz."""
    from n2_product_sci import ProductSpaceN2

    t0 = time.time()
    results = []
    all_pass = True
    for npz_path in sorted(state_dir.glob("*.npz")):
        t_s = time.time()
        with np.load(npz_path) as Z:
            U = np.asarray(Z["U"], dtype=np.float64)
            S = np.asarray(Z["S"], dtype=np.int64)
            C = np.asarray(Z["c"], dtype=np.float64)
            mask = np.asarray(Z["mask"], dtype=np.bool_)
            f_sha = str(Z["fcidump_sha256"])
            e_saved = float(Z["energy_eh"])
            s2_saved = float(Z["s2"])
            prov = npz_provenance(Z)
            b_id_saved = json.loads(str(Z["basis_identity_json"]))

        # Parse tag from filename `n2_<tag>_...`
        parts = npz_path.stem.split("_")
        tag = parts[1]
        qat_path = qat_dir / f"n2_{tag}_14e_28o.fcidump"
        H = load_fcidump(str(qat_path))
        assert H["sha256"] == f_sha, f"FCIDUMP SHA mismatch on {npz_path.name}"
        orth_err = float(np.max(np.abs(U.T @ U - np.eye(28))))
        lane = verified_lane(prov, H["sha256"])
        b_id_now = basis_identity(H["sha256"], U, 28, (7, 7))
        assert b_id_now["id"] == b_id_saved["id"], "basis_identity mismatch!"

        h1, g2 = rotate(H, U)
        P = ProductSpaceN2(h1, g2, 28, (7, 7), S, S, ecore=H["ecore"], mask=mask)
        # Re-verify spin-complete mask & raw unit norm
        C_masked = np.where(mask, C, 0.0)
        raw_norm = float(np.linalg.norm(C))
        masked_norm = float(np.linalg.norm(C_masked))
        hc = P.apply_H(C_masked)
        e_replay = float(np.sum(C_masked * hc) / (masked_norm ** 2))
        phys_res = float(np.linalg.norm(hc - e_replay * C_masked) / masked_norm)
        s2_c = P.apply_S2(C_masked)
        s2_replay = float(np.sum(C_masked * s2_c) / (masked_norm ** 2))
        dE = abs(e_replay - e_saved)
        dS2 = abs(s2_replay - s2_saved)

        ok = bool(
            orth_err < 1e-12
            and lane == "deployable"
            and abs(raw_norm - 1.0) < 1e-9
            and abs(masked_norm - 1.0) < 1e-9
            and dE < 1e-8
            and abs(s2_replay) < 1e-5
            and phys_res < 1e-7
        )
        all_pass = all_pass and ok
        rec = {
            "state_file": npz_path.name,
            "state_sha256": sha256_file(npz_path),
            "tag": tag,
            "fcidump_sha256": H["sha256"],
            "verified_lane": lane,
            "orthogonality_err": orth_err,
            "dimension": int(mask.sum()),
            "raw_norm": raw_norm,
            "saved_energy_eh": e_saved,
            "replay_energy_eh": e_replay,
            "delta_e_eh": dE,
            "replay_s2": s2_replay,
            "delta_s2": dS2,
            "physical_residual_eh": phys_res,
            "wall_s": round(time.time() - t_s, 3),
            "passed": ok,
        }
        results.append(rec)
        print(
            f"[REPLAY {npz_path.name}] D={rec['dimension']:,} E={e_replay:.9f} dE={dE:.2e} "
            f"S2={s2_replay:.2e} res={phys_res:.2e} lane={lane} PASS={ok}",
            flush=True,
        )

    out = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "n_states": len(results),
        "all_passed": all_pass,
        "total_wall_s": round(time.time() - t0, 3),
        "peak_rss_gib": round(peak_rss_gib(), 3),
        "states": results,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0 if all_pass else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["run", "replay"], required=True)
    ap.add_argument("--qat-dir", required=True)
    ap.add_argument("--u-cert-dir", help="Dir with u_matrices/n2_<tag>_u_transforms.npz")
    ap.add_argument("--samples-dir", help="Dir with Helios-2E anchors/ and chi_ladder/ *_samples.npz")
    ap.add_argument("--basis-dir", help="Cache dir for deployable M=250 NO/COO bases")
    ap.add_argument("--state-dir", required=True, help="Dir to write/read persisted .npz states")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--geometries", default="1-10,1-50,2-00,3-00")
    ap.add_argument("--k-ladder", default="500,1500,3000")
    ap.add_argument("--dmrg-m", type=int, default=250)
    ap.add_argument("--coo-cycles", type=int, default=4)
    ap.add_argument("--threads", type=int, default=6)
    args = ap.parse_args()

    if args.mode == "replay":
        return run_fresh_replay(Path(args.state_dir), Path(args.qat_dir), Path(args.out_json))

    t_global = time.time()
    tags = [t.strip() for t in args.geometries.split(",") if t.strip()]
    k_ladder = [int(x) for x in args.k_ladder.split(",") if x.strip()]
    samples_dir = Path(args.samples_dir)
    anchors_dir = samples_dir / "anchors"
    chi_dir = samples_dir / "chi_ladder"

    # Load all Helios-2E anchor shot pools
    qre_by_tag: dict[str, set[int]] = {}
    lucj_by_tag: dict[str, set[int]] = {}
    vgsqd_pool: set[int] = set()
    for t in ANCHOR_TAGS:
        qp = anchors_dir / f"n2_qre_r0_{t}_samples.npz"
        lp = anchors_dir / f"n2_lucj_r0_{t}_samples.npz"
        if qp.exists():
            qre_by_tag[t] = load_half_strings(qp)
            vgsqd_pool |= qre_by_tag[t]
        if lp.exists():
            lucj_by_tag[t] = load_half_strings(lp)

    print(f"Loaded Helios-2E VGSQD pooled QRE half-strings: {len(vgsqd_pool)} across {sorted(qre_by_tag.keys())}", flush=True)

    geoms_out = {}
    prep_ledger = {}
    for tag in tags:
        R = float(tag.replace("-", "."))
        geom_key = f"{R:.2f}A"
        print(f"\n=== Evaluating N2 R={geom_key} (COO cycles={args.coo_cycles}, M={args.dmrg_m}) ===", flush=True)
        binfo, prep_wall = load_or_build_deployable_basis(
            tag,
            Path(args.qat_dir),
            Path(args.u_cert_dir),
            Path(args.basis_dir),
            dmrg_m=args.dmrg_m,
            coo_cycles=args.coo_cycles,
            threads=args.threads,
        )
        prep_ledger[geom_key] = {
            "prep_wall_s": prep_wall,
            "prep_dmrg_M": args.dmrg_m,
            "prep_dmrg_energy_eh": binfo["prep_dmrg_energy_eh"],
            "coo_core_gain_meh": binfo["coo_info"].get("core_gain_meh", 0.0),
        }
        refs = QAT_REFS[tag]
        h1, g2, ecore = binfo["h1"], binfo["g2"], binfo["ecore"]
        arms = {}

        # Arm 1: Single-geometry 1-layer LUCJ baseline (if anchor)
        if tag in lucj_by_tag:
            arms["lucj_single"] = evaluate_arm("lucj_single", lucj_by_tag[tag], h1, g2, ecore, refs, k_ladder)
        # Arm 2: Single-geometry Spin-Adapted QRE (if anchor)
        if tag in qre_by_tag:
            arms["qre_single"] = evaluate_arm("qre_single", qre_by_tag[tag], h1, g2, ecore, refs, k_ladder)
        # Arm 3: VGSQD Cross-Geometry Pooled Spin-Adapted QRE (persisted for fresh replay!)
        arms["vgsqd_pooled_qre"] = evaluate_arm(
            "vgsqd_pooled_qre",
            vgsqd_pool,
            h1,
            g2,
            ecore,
            refs,
            k_ladder,
            save_state_path=Path(args.state_dir) / f"n2_{tag}_vgsqd_pooled_qre_K{k_ladder[-1]}.npz",
            U=binfo["U"],
            fcidump_sha256=binfo["H"]["sha256"],
            basis_id=binfo["basis_identity"],
            prov=binfo["provenance"],
        )
        # Arm 4: Strictly matched classical deployable control (zero quantum shots, persisted for fresh replay!)
        hf_bit = sum(1 << p for p in (0, 1, 2, 15, 16, 22, 25))
        arms["classical_control"] = evaluate_arm(
            "classical_control",
            {hf_bit},
            h1,
            g2,
            ecore,
            refs,
            k_ladder,
            save_state_path=Path(args.state_dir) / f"n2_{tag}_classical_control_K{k_ladder[-1]}.npz",
            U=binfo["U"],
            fcidump_sha256=binfo["H"]["sha256"],
            basis_id=binfo["basis_identity"],
            prov=binfo["provenance"],
        )

        # Bonus noisy vs noiseless chi=128 check at 2.00A
        if tag == "2-00":
            noisy_p = chi_dir / "n2_2-00_qre_chi64_noisy_samples.npz"
            ideal_p = chi_dir / "n2_2-00_qre_chi128_noiseless_samples.npz"
            if noisy_p.exists():
                arms["qre_noisy_chi64"] = evaluate_arm("qre_noisy_chi64", load_half_strings(noisy_p), h1, g2, ecore, refs, k_ladder[:2])
            if ideal_p.exists():
                arms["qre_ideal_chi128"] = evaluate_arm("qre_ideal_chi128", load_half_strings(ideal_p), h1, g2, ecore, refs, k_ladder[:2])

        geoms_out[geom_key] = {
            "geometry_angstrom": R,
            "tag": tag,
            "is_anchor": tag in ANCHOR_TAGS,
            "qat_fcidump_sha256": binfo["H"]["sha256"],
            "basis_npz": binfo["basis_npz"],
            "basis_sha256": binfo["basis_sha256"],
            "basis_identity": binfo["basis_identity"],
            "verified_lane": verified_lane(binfo["provenance"], binfo["H"]["sha256"]),
            "coo_info": binfo["coo_info"],
            "qat_refs": refs,
            "arms": arms,
        }

    out = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "real_qpu_submissions": 0,
        "system_name": "Helios-2E",
        "k_ladder": k_ladder,
        "vgsqd_pool_size": len(vgsqd_pool),
        "resource_ledger": {
            "total_wall_s": round(time.time() - t_global, 3),
            "peak_rss_gib": round(peak_rss_gib(), 3),
            "threads": args.threads,
            "classical_prep": prep_ledger,
            "real_qpu_submissions": 0,
        },
        "geometries": geoms_out,
    }
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {args.out_json} (total wall={out['resource_ledger']['total_wall_s']}s, peak RSS={out['resource_ledger']['peak_rss_gib']} GiB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
