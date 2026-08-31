import numpy as np
import os
os.makedirs("results/historical/root_legacy/analysis_56q", exist_ok=True)
norb = 28
nelec = np.array([7, 7])
spanning_pairs = np.array([[i, i+1] for i in range(27)])

# Add mock arrays to satisfy load_system checks
e_fci = 0.0
e_hf = 0.0
ecore = 0.0
h1e = np.zeros((norb, norb))
eri = np.zeros((norb, norb, norb, norb))
t1 = np.zeros((7, 21))
t2 = np.zeros((7, 7, 21, 21))

np.savez("results/historical/root_legacy/analysis_56q/n2_56q.npz",
         norb=norb, nelec=nelec, spanning_pairs=spanning_pairs,
         e_fci=e_fci, e_hf=e_hf, ecore=ecore, h1e=h1e, eri=eri, t1=t1, t2=t2)
