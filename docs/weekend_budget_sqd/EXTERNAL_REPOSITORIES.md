# External repository evaluation

| repository | purpose | license/code status | campaign decision |
|---|---|---|---|
| [hao-zhang-quantum/TrimCI](https://github.com/hao-zhang-quantum/TrimCI) | upstream TrimCI and COO implementation | MIT; built at commit `438dafd`; `trimci 0.2.0` installed on HPC | use for bounded pilots; no blind default API calls |
| [Quantum Advantage Tracker](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io) | live submissions and exact Hamiltonian source | public repository; snapshot pinned at `e4a922f` | immutable campaign input |
| [IBM Qiskit sample-based quantum diagonalization tutorial](https://quantum.cloud.ibm.com/docs/en/tutorials/sample-based-quantum-diagonalization) | future SQD interface reference | documentation/API reference; no execution | design only, no provider calls |
| [Active-space model for iron-sulfur clusters](https://github.com/zhendongli2008/Active-space-model-for-Iron-Sulfur-Clusters) | independent Fe-S integral/reference context | public data repository evaluated as external reference | context only; not substituted for live QAT Hamiltonians |

No external repository was copied into the challenge source tree. The only installed external executable is the pinned upstream TrimCI package in the isolated HPC environment, and its commit, license, dependency versions, and input hashes are recorded in the campaign artifacts.
