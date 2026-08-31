# N₂ memory benchmark

This directory records measured resource points before any larger bond dimension
is considered. The completed representation tournament adds measured aggregate
run peaks for all six Fiedler/GAOPT M=1000 survivor runs. The retained manifests
do not preserve stage-local RSS, so the reported values are explicitly upper
bounds for the completed stages and are not used to fit a quadratic memory law.

The largest tournament aggregate peak was 28.62 GiB at 3.00 Å with GAOPT. Older
retained-production M=2000 runs measured 48.03 GiB at 2.00 Å and 54.08 GiB at
3.00 Å. A larger run should first collect stage-local RSS and scratch peaks;
these data alone do not justify an M>2000 launch.
