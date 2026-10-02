# 2Fe-2S quantum lane

Current follow-up: [zero-HQC sampling validation and cost-matched recovery](../../../results/2fe2s_zero_hqc_gate_20261002/README.md),
running under nohup on `smu_server`. The 1 October attempt is inconclusive
because occupation, convergence and singlet validation failed. The new
pipeline cannot start energy calculations until conversion and sampler gates
pass. Free Helios-1SC scaffold quotes are saved; no paid HQC has been spent.

This page is the entry point for exploring quantum and hybrid approaches to
the CAS(30e,20o) benchmark. The DMRG ladder is a **classical** MPS reference;
it can help assess determinant support and proposal utility, but it is not a
quantum result or evidence of quantum advantage.

Start with the [quantum exploration guide](EXPLORATION_GUIDE.md) and its pinned Hamiltonian identity caveat, then read the
[Dynamical SCI v1 protocol](../hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md). The
[quantum sentinel plan](../hybrid/QUANTUM_SENTINEL_PLAN.md) is historical for
this mechanism study.
The plan calls for a frozen classical core, a matched classical proposer, and
an immutable sample decoder before any quantum comparison. Existing historical
and external quantum results are indexed in [the 2Fe–2S results page](../RESULTS.md).

No provider, emulator, or physical-QPU execution is authorized by this
reference update. Any such run requires its separate preflight and approval.
