import sys, numpy as np, json
sys.path.insert(0, "repo2")
from pyscf.fci import addons
from chemistry.spinsafe import completion
ci = np.load("/home/hclau/quantum_chemistry/results/2fe2s_davidson_issue239_reproduction/phase_B/maxspace64/block_003/attempt_001/fci_ritz_vector.npy")
ci /= np.linalg.norm(ci)
ex = np.load("out/teachers/../../repo/results/2fe2s_vector_replay_20261103T201812Z_physical/stage_A/no_basis.npz")
Uex, occ_ex = ex["U"], ex["occ"]
A, B = completion.full_strings(20, (15, 15))
res = {}
for M in (250, 500):
    Z = np.load(f"out/dmrg_no/dmrg_no_M{M}.npz"); U = Z["U"]
    # principal angles between the exact and DMRG NO spans for the 15 most occupied orbitals
    s = np.linalg.svd(Uex[:, :15].T @ U[:, :15], compute_uv=False)
    v = addons.transform_ci(ci, (15, 15), U)  # exact state expressed in the DMRG NO basis
    p = v ** 2 / np.sum(v ** 2)
    core = np.load(f"out/dmrg_no/core_in_no{M}/dmrg_core_M100.npz")
    m = completion.mask_from_determinants(core["alpha"], core["beta"], A, B)
    cm, _ = completion.complete_mask(m, A, B)
    r = dict(occ_dmrg_frontier=np.round(Z["occ"][10:20], 4).tolist(), occ_exact_frontier=np.round(occ_ex[10:20], 4).tolist(),
             min_cos_principal_angle_occ15=float(s.min()), max_det_weight_exact_in_basis=float(p.max()),
             hf_weight_exact_in_basis=float(p.ravel()[np.argmax(p)]), core_dim=int(cm.sum()), exact_weight_in_core=float(p[cm].sum()))
    res[M] = r; print(M, json.dumps(r), flush=True)
json.dump(res, open("out/dmrg_no/no_diagnostic.json", "w"), indent=1)
