import sys, numpy as np, hashlib
sys.path.insert(0, "repo2")
from chemistry.spinsafe import completion
ci = np.load("/home/hclau/quantum_chemistry/results/2fe2s_davidson_issue239_reproduction/phase_B/maxspace64/block_003/attempt_001/fci_ritz_vector.npy")
ci = ci / np.linalg.norm(ci)
A, B = completion.full_strings(20, (15, 15))
p = ci ** 2
print("exact canonical: max |c|^2 = %.4f; HF (aufbau 0..14) weight = %.4f" % (p.max(), p[0, 0]))
order = np.argsort(-p.ravel())[:5]
for f in order:
    i, j = divmod(f, len(B)); print("   top det weight %.4f  alpha %s beta %s" % (p.ravel()[f], format(A[i], "020b")[::-1], format(B[j], "020b")[::-1]))
for M in (50, 100, 200):
    Z = np.load(f"out/dmrg_core/dmrg_core_M{M}.npz")
    m = completion.mask_from_determinants(Z["alpha"], Z["beta"], A, B)
    cm, _ = completion.complete_mask(m, A, B)
    print("DMRG M=%d core: dim %d, exact-state weight inside = %.4f" % (M, cm.sum(), p[cm].sum()))
# reference: exact state's own top patterns at the same completed size
m = np.zeros(p.size, bool); m[np.argsort(-p.ravel())[:70000]] = True
cm, _ = completion.complete_mask(m.reshape(p.shape), A, B)
print("exact top-70000 completed (canonical): dim %d weight %.4f" % (cm.sum(), p[cm].sum()))
