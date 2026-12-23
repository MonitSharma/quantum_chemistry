"""CPU-only matched CSF selection using archived Helios and selected-CI data."""
import argparse
import json
import shutil
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.linalg import eigh

REPO = Path("/home/hclau/quantum_chemistry_main")
CAMPAIGN = Path("/home/hclau/swarm_runs/fe4s4")
SOURCE = CAMPAIGN / "helios_frag4_12_34_m3000_polish_v2"
CLASSICAL = CAMPAIGN / "coo_pt2_v1/state_p2b_split_no_K512.npz"
sys.path.insert(0, str(REPO / "scripts/server"))
from fe4s4_dmrg_worker import load_rotated, make_driver, sha256

POOL, KEEP = 8, 4
SEED = 20261202
TOL = 1e-8


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def csf(alpha, beta, order):
    # Maximal intermediate spin in the saved dimer orbital order, then couple to S=0.
    left = (alpha ^ beta).bit_count() // 2
    row = []
    for p in order:
        n = ((alpha >> p) & 1) + ((beta >> p) & 1)
        if n == 1 and left:
            row.append("+")
            left -= 1
        else:
            row.append("-" if n == 1 else str(n))
    return "".join(row)


def candidate_pools(shots, order):
    rng = np.random.default_rng(SEED)
    with np.load(shots) as z:
        patterns = [csf(int(a), int(b), order) if int(a).bit_count() == int(b).bit_count() == 27 else None
                    for a, b in zip(z["alphas"], z["betas"])]
        indices = np.repeat(np.arange(len(patterns)), z["counts"])
    assert len(indices) == 500
    pools, accepted = {}, {}
    for label, half in zip(("hardware_A", "hardware_B"), np.array_split(rng.permutation(indices), 2)):
        counts = Counter(patterns[i] for i in half if patterns[i] is not None)
        accepted[label] = sum(counts.values())
        # Reproducible random tie break among equally frequent occupations.
        ranked = rng.permutation(sorted(counts)).tolist()
        pools[label] = sorted(ranked, key=counts.get, reverse=True)[:POOL]
    assert sum(accepted.values()) == 394

    with np.load(CLASSICAL) as z:
        a, b = z["A"], z["B"]
        weight = np.abs(z["civ"].reshape(len(a), len(b))) ** 2
        assert weight.shape == (512, 512) and abs(weight.sum() - 1) < 1e-8
        # Combine weights for equal spatial occupations before proposing singlets.
        weights = defaultdict(float)
        for i, ai in enumerate(map(int, a)):
            for j, bj in enumerate(map(int, b)):
                weights[(ai & bj, ai ^ bj)] += float(weight[i, j])
        top = sorted(weights, key=lambda k: (-weights[k], k))[:POOL]
        pools["classical"] = [csf(double | single, double, order) for double, single in top]
    for candidates in pools.values():
        assert len(set(candidates)) == POOL
        assert all(s.count("+") == s.count("-") and 2*s.count("2")+s.count("+")+s.count("-")==54
                   for s in candidates)
    return pools, accepted


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--stack-gib", type=int, default=8)
    args = parser.parse_args()
    run = Path(__file__).resolve().parent
    shots = run / "track_a1_fe4s4_72q_helios1_500shots_dedup.npz"
    progress = json.loads((SOURCE / "progress.json").read_text())
    replay = json.loads((SOURCE / "replay_M3000.json").read_text())
    order = progress["order"]
    rot = SOURCE / "fe4s4_localized.fcidump"
    hashes = dict(shots=sha256(str(shots)), classical=sha256(str(CLASSICAL)), rotated=sha256(str(rot)))
    assert hashes["shots"] == "2f4f5e8fe2997855745d018e149b01cf310b5e5f56d8bfa9312093d0a344a097"
    assert hashes["classical"] == "3d6d38f61d3c7dd1ed4fd67ea62a9925eed5774aa9d843610f4e41d6fd9808a2"
    assert hashes["rotated"] == replay["rotated_sha256"] == "ba2838015618fd2fc097f40c84046a7b309e49cd501ee4943334ca75e3e39d6f"
    assert sorted(order)==list(range(36)) and abs(replay["norm"]-1)<1e-12
    start = time.monotonic()
    pools, accepted = candidate_pools(shots, order)
    protocol = dict(pools=pools, accepted=accepted, seed=SEED, proposal_count=POOL, retained_count=KEEP,
                    shots_job="5f665668-d0e7-480c-a24c-b08e01b357c8", new_hqc=0,
                    selection="absolute exact shifted-H coupling within each proposed pool",
                    classical_proposals="largest spatial weights of existing P2b K512 classical selected-CI state",
                    repeat="same classical comparator against each disjoint half of the archived shots",
                    reference_eh=replay["replay_energy"], hashes=hashes, order=order,
                    numerical_tolerance_eh=TOL, threads=args.threads, stack_gib=args.stack_gib)
    frozen = run / "protocol.json"
    if frozen.exists():
        assert json.loads(frozen.read_text()) == protocol
    else:
        write_json(frozen, protocol)
    print("Frozen pools. Accepted hardware counts:", accepted, flush=True)
    scratch = run / "scratch"
    scratch.mkdir(exist_ok=True)
    for pattern in ("KET-mps_info.bin", "F.MPS.KET.*", "F.MPS.INFO.KET.*"):
        for path in (SOURCE / "scratch").glob(pattern):
            shutil.copy2(path, scratch / path.name)
    driver = make_driver(str(run), args.threads, args.stack_gib)
    ket = driver.load_mps(tag="KET")
    assert ket.info.bond_dim == 3000
    energy = replay["replay_energy"]
    norm = np.sqrt(replay["norm"])
    h, g, ecore = load_rotated(str(rot))
    shifted = driver.get_qc_mpo(h1e=h[np.ix_(order,order)], g2e=g[np.ix_(order,order,order,order)],
                                ecore=ecore-energy, iprint=0)
    eye = driver.get_identity_mpo()
    candidates = sorted(set().union(*pools.values()))
    states = {s: driver.get_mps_from_csf_coefficients([s], np.ones(1), tag=f"C{i:02}", dot=1, iprint=0)
              for i,s in enumerate(candidates)}
    def ex(bra, operator, right):
        return float(driver.expectation(bra, operator, right, iprint=0))
    scores_path = run / "scores.json"
    scores = json.loads(scores_path.read_text()) if scores_path.exists() else {}
    for s in candidates:
        if s in scores:
            continue
        tick = time.monotonic()
        u = states[s]
        assert abs(ex(u,eye,u)-1)<1e-10
        scores[s] = dict(overlap=ex(u,eye,ket)/norm, coupling=ex(u,shifted,ket)/norm,
                         wall_s=time.monotonic()-tick)
        assert np.isfinite(list(scores[s].values())).all()
        write_json(scores_path,scores)
        print(f"Scored {len(scores)}/{len(candidates)}",flush=True)
    results = {}
    for label, pool in pools.items():
        chosen = sorted(pool, key=lambda s: -abs(scores[s]["coupling"]))[:KEEP]
        metric, matrix = np.eye(KEEP+1), np.zeros((KEEP+1,KEEP+1))
        for i,s in enumerate(chosen,1):
            metric[0,i] = metric[i,0] = scores[s]["overlap"]
            matrix[0,i] = matrix[i,0] = scores[s]["coupling"]
            reverse = ex(ket,shifted,states[s])/norm
            assert abs(reverse-matrix[0,i]) < 1e-9
            for j,t in enumerate(chosen[:i],1):
                assert abs(ex(states[s],eye,states[t])-float(i==j))<1e-9
                matrix[i,j] = matrix[j,i] = ex(states[s],shifted,states[t])
        assert np.min(np.linalg.eigvalsh(metric))>1e-7
        eig, vec = eigh(matrix,metric)
        residual = np.linalg.norm(matrix@vec[:,0]-eig[0]*(metric@vec[:,0]))
        assert eig[0] <= 1e-12 and residual<1e-9
        results[label] = dict(selected=chosen, lowering_eh=float(-eig[0]), energy_eh=float(energy+eig[0]),
                              overlap_matrix=metric.tolist(), shifted_h=matrix.tolist(),
                              coefficients=vec[:,0].tolist(), projected_residual_eh=float(residual))
        write_json(run/"arms.json",results)
        print(label,results[label]["lowering_eh"],flush=True)
    advantages = {k:results[k]["lowering_eh"]-results["classical"]["lowering_eh"]
                  for k in ("hardware_A","hardware_B")}
    write_json(run/"result.json",dict(reference_eh=energy,arms=results,hardware_gain_over_classical_eh=advantages,
               both_halves_above_tolerance=all(v>TOL for v in advantages.values()),
               wall_s=time.monotonic()-start,new_hqc=0))
    print("Complete",advantages,flush=True)

if __name__ == "__main__":
    main()
