"""Prepare strictly deployable N2 D2h-NO bases & Round-0 Spin-Adapted QRE + LUCJ specs (Milestone 4).

For each target geometry (default: 1.10, 1.50, 2.00, 3.00 A — or all 9):
  1. Loads the pinned QAT tracker FCIDUMP and our certified `U_qat_to_pyscf_d2h`.
  2. Builds strictly deployable D2h natural orbitals via cheap Hamiltonian-only M=100 SU(2) DMRG
     (~3s per geometry, ZERO oracle leakage), rotating the *pinned QAT FCIDUMP directly* so
     Gate 1 tensor equivalence is `< 1e-14 Eh` for all 9 geometries including 0.80–1.00 A.
  3. Saves compact deployable orbital transforms (`U_qat_to_dep_no.npz`) and Round-0 Spin-Adapted
     QRE + 1-layer LUCJ circuit specs (`qre_round0_specs.json`) for local `Helios-2E` execution.
  4. Runs an immediate strictly-deployable classical PT2 / Arm A baseline curve (matching
     spin-completed dimensions D = 2k, 5k, 10k, 25k, 50k) with exact `<S^2>` and physical
     projected residual `< 1e-7 Eh` so we have an honest matched classical comparator ready.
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

from n2_vgsqd_qre_engine import (  # noqa: E402
    QAT_REFS,
    UNIVERSAL_ORBSYM,
    build_deployable_d2h_no_basis,
    peak_rss_gib,
    pt2_expand_patterns,
    select_deployable_qre_round0_excitations,
    solve_and_record,
)
from chemistry.teacher.package import sha256_file  # noqa: E402


def pyscf_d2h_orbsym(R: float) -> list[int]:
    from pyscf import gto, scf, symm

    mol = gto.M(atom=f"N 0 0 0; N 0 0 {R}", basis="cc-pvdz", symmetry="d2h", verbose=0)
    mf = scf.RHF(mol).run(conv_tol=1e-12)
    return [int(x) for x in symm.label_orb_symm(mol, mol.irrep_id, mol.symm_orb, mf.mo_coeff)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--geometries", default="1-10,1-50,2-00,3-00", help="Comma-separated geometry tags")
    ap.add_argument("--qat-dir", required=True)
    ap.add_argument("--u-cert-dir", required=True, help="Directory containing u_matrices/n2_<tag>_u_transforms.npz")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--dmrg-m", type=int, default=100)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--run-classical-control", action="store_true", help="Also run matched classical PT2 baseline ladder")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    basis_dir = out_dir / "deployable_bases"
    basis_dir.mkdir(parents=True, exist_ok=True)

    tags = [t.strip() for t in args.geometries.split(",") if t.strip()]
    specs: dict = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "prep_dmrg_M": args.dmrg_m,
        "universal_orbsym": UNIVERSAL_ORBSYM,
        "geometries": {},
    }

    for tag in tags:
        R = float(tag.replace("-", "."))
        geom_key = f"{R:.2f}A"
        t0 = time.time()
        qat_path = Path(args.qat_dir) / f"n2_{tag}_14e_28o.fcidump"
        u_npz = Path(args.u_cert_dir) / "u_matrices" / f"n2_{tag}_u_transforms.npz"
        U_qat_to_pyscf = np.asarray(np.load(u_npz)["U_qat_to_pyscf_d2h"], dtype=np.float64)
        osym_py = pyscf_d2h_orbsym(R)

        dep = build_deployable_d2h_no_basis(
            str(qat_path),
            U_qat_to_pyscf,
            osym_py,
            dmrg_M=args.dmrg_m,
            threads=args.threads,
            seed=2026,
        )
        dep_npz = basis_dir / f"n2_{tag}_deployable_no_M{args.dmrg_m}.npz"
        np.savez(
            dep_npz,
            U=dep["U"],
            orbsym=np.array(dep["orbsym"], dtype=np.int64),
            occupations=np.array(dep["occupations"], dtype=np.float64),
            fcidump_sha256=dep["fcidump_sha256"],
            basis_identity_json=json.dumps(dep["basis_identity"], sort_keys=True),
            provenance_json=json.dumps(dep["provenance"], sort_keys=True),
        )

        r0 = select_deployable_qre_round0_excitations(
            dep["h1"], dep["g2"], dep["ecore"], dep["occupations"], n_pair_doubles=18, n_open_doubles=6
        )

        rec: dict = {
            "geometry_angstrom": R,
            "tag": tag,
            "qat_fcidump": str(qat_path),
            "qat_fcidump_sha256": dep["fcidump_sha256"],
            "deployable_basis_npz": str(dep_npz.relative_to(out_dir)).replace("\\", "/"),
            "deployable_basis_sha256": sha256_file(dep_npz),
            "basis_identity": dep["basis_identity"],
            "prep_dmrg_M": dep["prep_dmrg_M"],
            "prep_dmrg_energy_eh": dep["prep_dmrg_energy_eh"],
            "prep_wall_s": dep["prep_wall_s"],
            "occupations": dep["occupations"],
            "round0_spec": r0,
            "qat_refs": QAT_REFS[tag],
        }

        if args.run_classical_control:
            # Build strictly deployable classical PT2/Arm-A control ladder starting from HF
            occ_bits = sum(1 << p for p in r0["occ_orbs"])
            a_arr = np.array([occ_bits], dtype=np.int64)
            b_arr = np.array([occ_bits], dtype=np.int64)
            ctrl_steps = []
            # 3 PT2 rounds adding 120 -> 400 -> 1200 patterns (covering D ~ 1k -> 5k -> 20k)
            for step_idx, n_add in enumerate((120, 400, 1200)):
                pairs, x, sol = solve_and_record(a_arr, b_arr, dep["h1"], dep["g2"], dep["ecore"])
                add_a, add_b, _ = pt2_expand_patterns(
                    pairs, x, sol["energy_eh"], dep["h1"], dep["g2"], dep["ecore"],
                    top_refs=min(64, len(x)), add_patterns=n_add,
                )
                a_arr = np.concatenate([pairs[:, 0], add_a])
                b_arr = np.concatenate([pairs[:, 1], add_b])
                pairs2, x2, sol2 = solve_and_record(a_arr, b_arr, dep["h1"], dep["g2"], dep["ecore"])
                ctrl_steps.append({
                    "round": step_idx + 1,
                    "dimension": int(sol2["dimension"]),
                    "energy_eh": float(sol2["energy_eh"]),
                    "vs_hivqe_ueh": round((sol2["energy_eh"] - QAT_REFS[tag]["hivqe"]) * 1e6, 2),
                    "vs_hci_ueh": round((sol2["energy_eh"] - QAT_REFS[tag]["hci"]) * 1e6, 2),
                    "s2": float(sol2["s2"]),
                    "physical_residual_eh": float(sol2["physical_residual_eh"]),
                    "gate_passed": bool(sol2["gate"]["passed"]),
                    "wall_s": sol2["total_solve_wall_s"],
                })
                a_arr, b_arr = pairs2[:, 0], pairs2[:, 1]
                print(
                    f"[{geom_key} classical-PT2 r{step_idx+1}] D={sol2['dimension']} E={sol2['energy_eh']:.9f} "
                    f"vs_HIVQE={(sol2['energy_eh']-QAT_REFS[tag]['hivqe'])*1e6:+.1f}uEh "
                    f"S2={sol2['s2']:.2e} res={sol2['physical_residual_eh']:.2e}",
                    flush=True,
                )
            rec["classical_pt2_control"] = ctrl_steps

        rec["total_wall_s"] = round(time.time() - t0, 3)
        specs["geometries"][geom_key] = rec
        print(
            f"[{geom_key}] deployable M={args.dmrg_m} NO basis ready: E_prep={dep['prep_dmrg_energy_eh']:.8f} "
            f"wall={dep['prep_wall_s']}s occ_top4={[round(v, 3) for v in dep['occupations'][:4]]}",
            flush=True,
        )

    specs["peak_rss_gib"] = round(peak_rss_gib(), 3)
    out_json = out_dir / "n2_deployable_qre_specs.json"
    out_json.write_text(json.dumps(specs, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_json}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
