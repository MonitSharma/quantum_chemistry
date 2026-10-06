# N₂ memory benchmark

The isolated 3.00 Å GAOPT representative run subsequently provided stage-local
measurements: 2.17 GiB at M=250, 6.76 GiB at M=500, and 29.55 GiB at M=1000;
stage scratch peaks were 3.76 MB, 12.90 MB, and 43.33 MB respectively. These
measurements apply to the selected configuration and do not justify blind
extrapolation to higher M.

This directory records measured resource points before any larger bond dimension
is considered. The completed representation tournament adds measured aggregate
run peaks for all six Fiedler/GAOPT M=1000 survivor runs. The retained manifests
do not preserve stage-local RSS, so the reported values are explicitly upper
bounds for the completed stages and are not used to fit a quadratic memory law.

The largest tournament aggregate peak was 28.62 GiB at 3.00 Å with GAOPT. Older
retained-production M=2000 runs measured 48.03 GiB at 2.00 Å and 54.08 GiB at
3.00 Å. The next decision is whether M=1500/M=2000 is safe under an explicit
margin using the measured configuration; no M>2000 launch is implied.

The explicit gate decision is recorded in
`MEMORY_GATE_DECISION.json`: bounded M=1500/M=2000 work is provisionally
allowed under the 100 GiB ceiling, while M>2000 remains deferred.
