# AutoSQD patch notes

This branch adds a fixed replay evaluator and an editable novelty-aware policy
for sequential circuit allocation. CUDA-Q shot pools are cached once per
circuit and seed, then replayed by equal, novelty, and experiment policies.

The Fe2S2 runner now has CLI-controlled shot count, checkpoint chunk size, MPS
bond dimension, cutoffs, output directory, and resume behavior. The reduced
sampler now passes exact-target seeds to CUDA-Q and uses a deterministic
post-hoc permutation for nested prefixes.
