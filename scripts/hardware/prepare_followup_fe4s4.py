"""Choose equal-size exchange-pathway interventions before inspecting hardware shots."""
import itertools
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/track_b"))
from exact_20q_fe4s4_spin_quench import build_ab_initio_20q_heisenberg, enumerate_sector_basis, site_observables
from run_track_b_helios2e import build_quench_trotter_circuit, verify_heisenberg_3zz_identity
from helios2e_runner import pytket_to_clean_qir_bitcode

OUT = ROOT / "results/helios1_pathways_n2_followup"


def main():
    OUT.mkdir(exist_ok=True)
    assert verify_heisenberg_3zz_identity() < 1e-12
    ref = json.loads((ROOT / "results/track_b_spin_dynamics/exact_20q_quench_reference.json").read_text())
    base = ref["compressed_24_edges"]
    base_set = {(i, j) for i, j, _ in base}
    matrix, _, meta = build_ab_initio_20q_heisenberg(ROOT / "results/fe4s4_swarm/p2b_circuit_params.npz")
    states, index = enumerate_sector_basis(20, 10)
    init = index[sum(b << q for q, b in enumerate(ref["quench_init_bits"]))]
    # Cache the paired basis indices for each exchange to avoid repeated searches.
    pairs = {}
    def simulate(edges, t, steps):
        psi = np.zeros(len(states), complex)
        psi[init] = 1
        for _ in range(steps):
            for i, j, w in edges:
                if (i, j) not in pairs:
                    a = np.flatnonzero((((states >> i) & 1) == 1) & (((states >> j) & 1) == 0))
                    pairs[i, j] = (a, np.searchsorted(states, states[a] ^ (1 << i) ^ (1 << j)))
                a, b = pairs[i, j]
                half = w * t / (2 * steps)
                # Drop the global triplet phase. Symmetric pair is fixed.
                delta = .5 * np.expm1(2j * half) * (psi[a] - psi[b])
                psi[a] += delta
                psi[b] -= delta
        assert abs(np.linalg.norm(psi) - 1) < 1e-10
        return site_observables(psi, states)["fe_sz"]
    target = {str(p["t"]): p["full_exact"]["fe_sz"] for p in ref["timeline"]}
    baseline = simulate(base, 4, 4)
    assert abs(baseline[2] - .61721) < 1e-5
    groups = []
    for fa, fb in itertools.combinations(range(4), 2):
        candidates = [(i, j, float(matrix[i, j])) for i in range(fa*5, fa*5+5)
                      for j in range(fb*5, fb*5+5) if (i,j) not in base_set]
        extra = sorted(candidates, key=lambda e: -abs(e[2]))[:4]
        obs = simulate(base + extra, 4, 4)
        groups.append(dict(fe_pair=[fa+1, fb+1], extra=extra, fe_sz=obs))
    treatment = min(groups, key=lambda g: abs(g["fe_sz"][2] - target["4.0"][2]))
    control = min((g for g in groups if g is not treatment), key=lambda g: abs(g["fe_sz"][2]-baseline[2]))
    delta = control["fe_sz"][2] - treatment["fe_sz"][2]
    assert delta > .23, f"Insufficient separation: {delta}"
    jobs = {}
    for name, group in [("fe_path", treatment), ("fe_control", control)]:
        edges = base + group["extra"]
        group["heldout_t2p5_fe_sz"] = simulate(edges, 2.5, 3)
        circ = build_quench_trotter_circuit(ref["quench_init_bits"], edges, 4, 4)
        bc, _, stats = pytket_to_clean_qir_bitcode(circ, name=name)
        (OUT / (name+".bc")).write_bytes(bc)
        jobs[name] = dict(shots=200, stats=stats, pair=group["fe_pair"], ideal_fe_sz=group["fe_sz"])
    assert jobs["fe_path"]["stats"]["n_2qb_gates"] == jobs["fe_control"]["stats"]["n_2qb_gates"]
    result = dict(parameter_hash=meta["params_sha256"], baseline=baseline, full_t4=target["4.0"],
                  full_t2p5=target["2.5"], groups=groups, predicted_control_minus_path=delta, jobs=jobs)
    (OUT / "fe_design.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(jobs,indent=2), "predicted contrast", delta)

if __name__ == "__main__":
    main()
