"""Write teacher manifests for the retained 2Fe-2S states (WP0.1).

Run on the server from the repository root. Every 2Fe-2S teacher here is ``oracle`` lane: the
full-space vector is the exact answer, and the Stage A product-space vectors use strings ranked by
its exact marginals. Recorded diagnostics are copied from the producing run's replay records.

  python scripts/phase0/make_2fe2s_teachers.py --out results/phase0_teachers
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from chemistry.teacher.package import write_manifest  # noqa: E402

FCIDUMP = os.path.join(ROOT, "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump")
FCIDUMP_SHA = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
E_PHASE_B = -116.60560912042881
REPLAY = os.path.join(ROOT, "results/2fe2s_vector_replay_20261103T201812Z_{run}/stage_A")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results/phase0_teachers"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    phys = REPLAY.format(run="physical")
    written = []
    path = os.path.join(a.out, "fe2s2_phaseB_full_natural.json")
    write_manifest(path, name="fe2s2_phaseB_full_natural", lane="oracle", source_format="full_ci_npy",
                   source=os.path.join(phys, "ci_no.npy"), basis=os.path.join(phys, "no_basis.npz"),
                   fcidump=FCIDUMP, fcidump_sha256=FCIDUMP_SHA, norb=20, nelec=(15, 15),
                   recorded=dict(energy_eh=E_PHASE_B, s2=6e-11, s2_is_upper_bound=True,
                                 full_space_residual_eh=9.9e-8),
                   notes="Phase-B full-space Davidson vector rotated exactly into its natural orbitals "
                         "(pyscf.fci.addons.transform_ci) by fe2s_exact_truncation.py.")
    written.append(path)
    for run in ("physical", "penalized"):
        d = REPLAY.format(run=run)
        for n in (7000, 10000):
            src = os.path.join(d, f"natural_{n}.npz")
            rp = os.path.join(d, f"natural_{n}.replay.json")
            if not (os.path.exists(src) and os.path.exists(rp)):
                continue
            r = json.load(open(rp))
            name = f"fe2s2_stageA_natural_{n}_{run}"
            path = os.path.join(a.out, name + ".json")
            write_manifest(path, name=name, lane="oracle", source_format="psci_npz", source=src,
                           fcidump=FCIDUMP, fcidump_sha256=FCIDUMP_SHA, norb=20, nelec=(15, 15),
                           recorded=dict(energy_eh=r["replay_energy_eh"], s2=r["s2"],
                                         physical_residual_eh=r["physical_residual"],
                                         replay_record=os.path.abspath(rp)),
                           notes=f"Stage A top-{n} natural-orbital strings, product space S x S, "
                                 f"spin penalty {'0.05' if run == 'penalized' else 'none'}.")
            written.append(path)
    print("\n".join(written))


if __name__ == "__main__":
    main()
