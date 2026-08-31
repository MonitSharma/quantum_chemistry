import numpy as np
data = np.load("results/historical/root_legacy/analysis_56q/n2_56q_real.npz", allow_pickle=True)
p = data["spanning_pairs"].tolist()
print(type(p), len(p), type(p[0]))
if len(p) > 0: print(p[0])
