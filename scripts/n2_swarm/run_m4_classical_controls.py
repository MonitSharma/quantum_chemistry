"""Run matched-dimension strictly-deployable classical controls (Arm A / Heat-Bath PT2) up to D=500k on N2.

Uses the exact same deployable D2h-NO bases (`m4_vgsqd_prep/deployable_bases/`) and exact pinned
QAT FCIDUMPs (`< 1e-14 Eh` Gate 1) as our 56-qubit `Helios-2E` Spin-Adapted QRE + VGSQD jobs,
solving exact spin-complete singlets via matrix-free masked `ProductSpaceN2.from_pairs`
(`|<S^2>| < 1e-12`, physical residual `< 1e-7 Eh`).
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

from chemistry.spinsafe.sparse import complete  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from n2_fast_qre_expand import (  # noqa: E402
    build_heatbath_tables,
    hb_expand_spin_complete,
    solve_masked_product_singlet,
)
from n2_vgsqd_qre_engine import QAT_REFS, peak_rss_gib  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--specs-json", required=True)
    ap.add_argument("--basis-dir", required=True)
    ap.add_argument("--qat-dir", required=True)
    ap.add_argument("--geometries", default="1-10,1-50,2-00,3-00")
    ap.add_argument("--targets", default="50000,200000,500000", help="Spin-completed target dimensions")
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    specs = json.loads(Path(args.specs_json).read_text(encoding="utf-8"))
    tags = [t.strip() for t in args.geometries.split(",") if t.strip()]
    target_dims = [int(x) for x in args.targets.split(",") if x.strip()]

    out: dict = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "method": "classical_heatbath_spin_complete_arm_a",
        "target_dims": target_dims,
        "geometries": {},
    }

    for tag in tags:
        R = float(tag.replace("-", "."))
        geom_key = f"{R:.2f}A"
        g_spec = specs["geometries"][geom_key]
        qat_path = Path(args.qat_dir) / f"n2_{tag}_14e_28o.fcidump"
        H = load_fcidump(str(qat_path))
        dep_npz = Path(args.basis_dir) / Path(g_spec["deployable_basis_npz"]).name
        U = np.asarray(np.load(dep_npz)["U"], dtype=np.float64)
        h1, g2 = rotate(H, U)
        ecore = H["ecore"]
        refs = QAT_REFS[tag]

        t_tbl = time.time()
        opp_tbl, same_tbl = build_heatbath_tables(g2, 28, thresh=1e-5)
        print(f"[{geom_key}] built HB tables in {time.time() - t_tbl:.2f}s", flush=True)

        # Start strictly from closed-shell HF determinant
        occ_bits = sum(1 << p for p in g_spec["round0_spec"]["occ_orbs"])
        pairs = complete(np.array([occ_bits], np.int64), np.array([occ_bits], np.int64), 28, (7, 7))
        x = np.array([1.0], dtype=np.float64)

        steps = []
        # Warm-up ramp to populate initial doubles before jumping to 50k -> 200k -> 500k
        ramp = [5000] + target_dims
        for tdim in ramp:
            t_s = time.time()
            eps = 5e-5 if tdim <= 50000 else (1e-5 if tdim <= 200000 else 3e-6)
            new_pairs = hb_expand_spin_complete(
                pairs, x, h1, opp_tbl, same_tbl,
                norb=28, eps_hb=eps, max_refs=min(4000, len(x)), target_dets=tdim,
            )
            new_x, diag = solve_masked_product_singlet(
                new_pairs, h1, g2, ecore, tol=1e-8, maxit=140, s2shift=0.05,
                prev_pairs=pairs, prev_x=x,
            )
            pairs, x = new_pairs, new_x
            if tdim in target_dims:
                rec = {
                    "target_dim": tdim,
                    "dimension": int(diag["dimension"]),
                    "grid_shape": diag["grid_shape"],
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
                    f"[{geom_key} ArmA D={rec['dimension']}] grid={rec['grid_shape']} E={rec['energy_eh']:.9f} "
                    f"vs_HIVQE={rec['vs_hivqe_ueh']:+.1f}uEh vs_HCI={rec['vs_hci_ueh']:+.1f}uEh "
                    f"S2={rec['s2']:.2e} res={rec['physical_residual_eh']:.2e} pass={rec['passed_gates_4_5']} ({rec['wall_s']}s)",
                    flush=True,
                )

        out["geometries"][geom_key] = {
            "geometry_angstrom": R,
            "qat_fcidump_sha256": H["sha256"],
            "qat_refs": refs,
            "steps": steps,
        }

    out["peak_rss_gib"] = round(peak_rss_gib(), 3)
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {args.out_json} (peak RSS {out['peak_rss_gib']} GiB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
