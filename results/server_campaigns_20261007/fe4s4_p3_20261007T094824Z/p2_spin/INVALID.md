# P2 spin check: invalid

The P2 run was stopped on request at 17:43 SGT on 7 October 2026, mid-way through its first
M = 3000 sweep, so its stored MPS was left part-updated: site tensors no longer matched the
recorded bond dimensions. The check repaired the canonical form of a copy, but the density
matrices it produced fail every validity test (1-RDM trace 39.43 instead of 54, total S^2 = 8.0,
RDM energy -293.96 Eh against -327.2246 Eh), and the log holds 82,581 MKL DGEMM argument errors.
The spin-coupling numbers in `spin_check.INVALID.json` must not be used. P2's basin was instead
tested by rerunning it in the P3 ground-basin ordering (P2b, 8 October 2026).
