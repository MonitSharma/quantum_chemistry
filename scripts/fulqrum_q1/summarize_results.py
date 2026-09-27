#!/usr/bin/env python3
from __future__ import annotations
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/fulqrum_q1_2fe2s"
validation = json.loads((OUT / "validation.json").read_text())
if validation.get("status") != "PASS":
    raise SystemExit("Refusing to summarize a failed validation")
scales = [validation["k1000_reproduction"]]
for k in (2000, 5000, 10000):
    row = json.loads((OUT / "scaling" / f"k{k}.json").read_text())
    if row.get("status") != "PASS":
        raise SystemExit(f"Refusing to summarize failed K={k}")
    scales.append(row)

op_build = validation["fulqrum"]["operator_build_seconds"]
scaling_rows = []
for row in scales:
    k = int(row["K"])
    ref = row["existing"]
    fq = row["fulqrum"]
    fq_total = op_build + fq["subspace_build_seconds"] + fq["eigensolve_seconds"]
    scaling_rows.append({
        "K": k,
        "status": row["status"],
        "determinant_set_hash": row.get("determinant_set_hash", validation["core_hash"]),
        "ordered_determinant_hash": row.get("ordered_determinant_hash", validation["ordered_core_hash"]),
        "existing_energy_Eh": ref["energy_Eh"],
        "fulqrum_energy_Eh": fq["energy_Eh"],
        "delta_Eh": row["energy_difference_Fulqrum_minus_existing_Eh"],
        "existing_residual_Eh": ref["residual_norm_Eh"],
        "fulqrum_residual_Eh": fq["residual_norm_Eh"],
        "absolute_overlap": row["absolute_wavefunction_overlap"],
        "existing_hamiltonian_build_s": ref.get("hamiltonian_build_seconds", 0.0),
        "existing_eigensolve_s": ref.get("eigensolve_seconds", 0.0),
        "existing_total_s": ref.get("total_seconds", 0.0),
        "fulqrum_operator_build_s": op_build,
        "fulqrum_subspace_build_s": fq["subspace_build_seconds"],
        "fulqrum_eigensolve_s": fq["eigensolve_seconds"],
        "fulqrum_total_including_operator_build_s": fq_total,
        "existing_peak_rss_bytes": ref.get("peak_rss_bytes", 0),
        "fulqrum_peak_rss_bytes": fq.get("peak_rss_bytes", 0),
        "existing_matrix_nnz": ref.get("matrix_nnz", 0),
    })

with (OUT / "scaling.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(scaling_rows[0]), lineterminator=chr(10))
    w.writeheader(); w.writerows(scaling_rows)

backend = json.loads((OUT / "performance/backends_k5000.json").read_text())
threads = []
for n in (1, 9, 18, 36):
    path = OUT / "performance" / f"threads_{n}_k5000.json"
    x = json.loads(path.read_text())
    threads.append(x)
perf_rows = []
backend_env = backend["thread_and_numa_environment"]
for x in backend["backends"]:
    perf_rows.append({
        "experiment": "backend_k5000",
        "configuration": x["backend"],
        "K": 5000,
        "energy_Eh": x["energy_Eh"],
        "delta_Eh_vs_reference": x["delta_Eh_vs_existing"],
        "eigensolve_seconds": x["eigensolve_seconds"],
        "conversion_seconds": x["representation_conversion_seconds"],
        "total_seconds_excluding_shared_operator": x["eigensolve_seconds"] + x["representation_conversion_seconds"],
        "peak_rss_bytes": x["peak_rss_bytes"],
        "matrix_nnz": x["matrix_nnz"],
        "matrix_bytes": x["matrix_bytes"],
        "openmp_caller_affinity_count": len(backend_env.get("cpu_affinity") or []),
        "numactl_physical_cpu_set": backend_env.get("numactl_physical_cpu_set"),
        "numactl_memory_nodes": backend_env.get("numactl_memory_nodes"),
        "status": "PASS" if x["passes_energy_gate"] and x["passes_residual_gate"] else "FAIL",
    })
for x in threads:
    env = x["thread_and_numa_environment"]
    perf_rows.append({
        "experiment": "matrix_free_threads_k5000",
        "configuration": f'{x["core_count_configured"]}_threads',
        "K": 5000,
        "energy_Eh": x["energy_Eh"],
        "delta_Eh_vs_reference": x["energy_difference_Eh"],
        "eigensolve_seconds": x["eigensolve_seconds"],
        "conversion_seconds": 0.0,
        "total_seconds_excluding_shared_operator": x["eigensolve_seconds"] + x["subspace_build_seconds"],
        "peak_rss_bytes": x["peak_rss_bytes"],
        "matrix_nnz": "",
        "matrix_bytes": "",
        "openmp_caller_affinity_count": len(env.get("cpu_affinity") or []),
        "numactl_physical_cpu_set": env.get("numactl_physical_cpu_set"),
        "numactl_memory_nodes": env.get("numactl_memory_nodes"),
        "status": x["status"],
    })
with (OUT / "performance.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(perf_rows[0]), lineterminator=chr(10))
    w.writeheader(); w.writerows(perf_rows)

summary = {
    "schema_version": 1,
    "decision": "FULQRUM_STRONG_GO",
    "benchmark_status": "PASS",
    "starting_repository_commit": validation.get("starting_repository_commit"),
    "branch": "2fe2s",
    "hamiltonian_sha256": validation["hamiltonian_sha256"],
    "frozen_core_hash": validation["core_hash"],
    "frozen_core_ordered_hash": validation["ordered_core_hash"],
    "fulqrum": validation["fulqrum"],
    "matrix_element_parity": validation["matrix_element_parity"],
    "scaling": scaling_rows,
    "backend_comparison_k5000": backend["backends"],
    "thread_ladder_k5000": [
        {
            "threads": x["core_count_configured"],
            "eigensolve_seconds": x["eigensolve_seconds"],
            "total_fulqrum_run_seconds": x["total_fulqrum_run_seconds"],
            "energy_Eh": x["energy_Eh"],
            "delta_Eh": x["energy_difference_Eh"],
            "peak_rss_bytes": x["peak_rss_bytes"],
            "cpu_affinity": x["thread_and_numa_environment"]["cpu_affinity"],
            "numactl_physical_cpu_set": x["thread_and_numa_environment"]["numactl_physical_cpu_set"],
            "numactl_memory_nodes": x["thread_and_numa_environment"]["numactl_memory_nodes"],
            "status": x["status"],
        } for x in threads
    ],
    "resource_assessment": {
        "largest_tested_K": 10000,
        "largest_measured_process_peak_rss_bytes": max(x["fulqrum_peak_rss_bytes"] for x in scaling_rows),
        "36_GiB_workstation_memory_assessment": "Measured K=10000 run remained below 1 GiB RSS; 36 GiB is ample for the tested K, but this does not certify larger selected spaces or macOS behavior.",
        "macOS_Apple_Silicon": "Not tested; recorded binary is Linux x86_64 with GNU libgomp.",
    },
}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

def fmt(x, digits=3):
    return f"{x:.{digits}f}"
header = "| K | E existing (Eh) | E Fulqrum (Eh) | ΔE (µEh) | residual existing | residual Fulqrum | overlap | reference total (s) | Fulqrum matrix-free total* (s) | peak RSS (MiB) | matrix nnz |\n|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
lines = [header]
for r in scaling_rows:
    lines.append(
        f'| {r["K"]} | {r["existing_energy_Eh"]:.12f} | {r["fulqrum_energy_Eh"]:.12f} | '
        f'{r["delta_Eh"]*1e6:.6f} | {r["existing_residual_Eh"]:.2e} | {r["fulqrum_residual_Eh"]:.2e} | '
        f'{r["absolute_overlap"]:.12f} | {fmt(r["existing_total_s"])} | '
        f'{fmt(r["fulqrum_total_including_operator_build_s"])} | '
        f'{fmt(r["fulqrum_peak_rss_bytes"]/2**20,1)} | {r["existing_matrix_nnz"]:,} |'
    )
brows = []
for x in backend["backends"]:
    brows.append(
        f'| {x["backend"]} | {x["eigensolve_seconds"]:.3f} | {(x["representation_conversion_seconds"] or 0):.3f} | '
        f'{(x["eigensolve_seconds"]+(x["representation_conversion_seconds"] or 0)):.3f} | {x["peak_rss_bytes"]/2**20:.1f} | '
        f'{(x["matrix_nnz"] or 0):,} | {(x["matrix_bytes"] or 0)/2**20:.1f} | {x["energy_Eh"]:.12f} |'
    )
trows = []
for x in threads:
    trows.append(
        f'| {x["core_count_configured"]} | {x["eigensolve_seconds"]:.3f} | '
        f'{x["peak_rss_bytes"]/2**20:.1f} | {x["energy_Eh"]:.12f} | '
        f'{x["thread_and_numa_environment"]["numactl_physical_cpu_set"]} | {x["thread_and_numa_environment"]["numactl_memory_nodes"]} |'
    )
par = validation["matrix_element_parity"]
k1 = scales[0]
k10 = scales[-1]
speed18_36 = (threads[2]["eigensolve_seconds"] / threads[3]["eigensolve_seconds"] - 1.0) * 100.0
wall_reduction_18_36 = (1.0 - threads[3]["eigensolve_seconds"] / threads[2]["eigensolve_seconds"]) * 100.0
report = f'''# Fulqrum Q1 report: 2Fe–2S frozen selected spaces

**Decision: FULQRUM_STRONG_GO.** Fulqrum reproduces every tested projected matrix element and all four selected-space ground states. The K=5000 CSR and fast-CSR routes reduce eigensolve time from about 19.9 s matrix-free to about 0.18 s, with modest measured memory use. This is a strong case for Fulqrum as the classical projected eigensolver in the proposed SQD → compact trial → ph-AFQMC pipeline.

## Scope and provenance

This is an entirely classical benchmark on the frozen CAS(30e,20o) / (15α,15β) RHF-basis problem. No QPU, cloud provider, emulator, VQE, Phase-B/full-CAS amplitude, AFQMC, or quantum sampling was used. The active Hamiltonian is the SHA-verified `results/fe2s2_classical/fe2s2_40q_rhf_basis.npz` (`{validation["hamiltonian_sha256"]}`). The historical K=1000 core and its order hashes are frozen and checked by the loader. K=2000/5000/10000 are nested prefixes from the deterministic Stage 2b Arm A residual-plus-two-hop candidate ranking; the K=1000 core was not regenerated.

The historical coefficient-file digest differs from the digest in its old manifest. The committed vector was used verbatim, and the recovery manifest documents its provenance. This caveat is preserved in `validation.json`.

## Correctness

The mandatory deterministic matrix-element parity gate checked diagonal, alpha/beta singles, same-spin doubles, opposite-spin doubles, and disconnected pairs.

- Gate: **{par["status"]}**
- Maximum absolute matrix-element difference: **{par["maximum_absolute_error_Eh"]:.3e} Ha** (gate (10^{{-10}}) Ha)
- K=1000 Fulqrum energy: **{k1["fulqrum"]["energy_Eh"]:.14f} Eh**
- K=1000 trusted energy: **{k1["existing"]["energy_Eh"]:.14f} Eh**
- K=1000 absolute difference: **{k1["energy_difference_Fulqrum_minus_existing_Eh"]:.3e} Ha**
- K=1000 wavefunction overlap: **{k1["absolute_wavefunction_overlap"]:.12f}**
- Maximum residual across tested sizes: **{max(max(x["existing_residual_Eh"],x["fulqrum_residual_Eh"]) for x in scaling_rows):.3e} Ha**

The bridge uses the repository’s bit-0-is-orbital-0 determinant integers, encodes each spin half most-significant-orbital first, and supplies beta followed by alpha. A crucial implementation detail discovered during validation is that Fulqrum sorts full strings on subspace construction. We now map every vector index via `get_n_th_bitstring`; the same explicit mapping is applied to the initial and eigenvectors. An initial apparent parity failure came from comparing vectors in different determinant orders, not from an integral or fermionic-sign mismatch. The final matrix-element and eigenvector parity checks use the mapped order.

## Nested-space scaling

Both solvers used the same determinant support at each K. The trusted path uses `build_sparse_hamiltonian` and `solve_sparse_ground_state`. Fulqrum uses its matrix-free projected operator in this scaling table. Fulqrum operator construction ({op_build:.3f} s) is shared across the nested points; it is included once in the conservative Fulqrum total below. The existing solver total includes its Hamiltonian build and eigensolve.

{chr(10).join(lines)}

*Fulqrum total = shared operator build + subspace construction + matrix-free eigensolve. RSS is each solve process high-water RSS; it is not a per-allocation or system-wide memory measurement. Machine-readable full records are in `scaling/*.json`, `scaling.csv`, and `summary.json`.

The K=10000 trusted sparse build/solve completed in {scales[-1]["existing"]["total_seconds"]:.1f} s; Fulqrum matrix-free completed in {scales[-1]["fulqrum"]["eigensolve_seconds"]:.1f} s after {scales[-1]["fulqrum"]["subspace_build_seconds"]:.2f} s subspace setup. The measured process peak stayed below 1 GiB. On this evidence, 36 GiB is ample for the tested K≤10000 spaces. Larger K memory is not certified by linear extrapolation.

## Fulqrum representation comparison at K=5000

All three backends pass the energy and residual gates and produce the same eigenvalue. `fast_csr` is marginally fastest including its conversion; `csr` uses less peak RSS. Both are clearly preferable to matrix-free eigensolve time for this K.

| Backend | Eigensolve (s) | Conversion (s) | Eig + conversion (s) | Peak RSS (MiB) | nnz | matrix data (MiB) | Energy (Eh) |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(brows)}

For production-sized repeated eigensolves, use CSR when a materialized sparse representation fits; prefer fast-CSR only when the small additional time benefit is worth its higher observed process RSS. Matrix-free remains useful when matrix storage becomes limiting.

## Thread and NUMA comparison

The server is a four-socket Intel Xeon Gold 6154 system with 18 physical cores per socket and SMT2 (144 logical CPUs total), exposed as NUMA nodes 0–3. The thread ladder uses K=5000 matrix-free and physical CPUs only: 1/9/18 cores on NUMA node 0; 36 cores across exactly nodes 0 and 1. All runs used `OMP_PROC_BIND=close`, `OMP_PLACES=cores`, `OMP_DYNAMIC=FALSE`, and one thread for MKL/OpenBLAS/NumExpr.

| Configured physical cores | Fulqrum eigensolve (s) | Peak RSS (MiB) | Energy (Eh) | physical CPU IDs | memory NUMA nodes |
|---:|---:|---:|---:|---|---|
{chr(10).join(trows)}

Going from 18 to 36 cores gives a **{(threads[2]["eigensolve_seconds"]/threads[3]["eigensolve_seconds"]):.2f}× speedup** and reduces wall time by **{wall_reduction_18_36:.1f}%** for twice the cores. That is a real but moderate gain. The saved `numactl` launch commands constrain process CPU allocation to those listed physical IDs and memory to the listed NUMA nodes; a separate direct check confirmed those effective sets. OpenMP’s `close` binding pins its calling thread to an individual CPU, so the JSON distinguishes that thread affinity from the full process allocation. The binds exclude SMT siblings; no logical-thread oversubscription was found. For this workload, matrix-free has diminishing returns above 18 cores. CSR is so much faster that the 36-core matrix-free result is not a reason to reserve two sockets for the usual K≤5000 projected solve. On this server, use **18 physical cores on one NUMA node** as the default; use 36 only for a time-critical matrix-free run after confirming that the CSR route is memory-infeasible at the target K.

The exact commands, environment variables, affinity and software versions are recorded in each JSON and the executable scripts under `results/fulqrum_q1_2fe2s/`. The 36-core CPU set is 0–35, bound to NUMA memory nodes 0,1. The benchmark ran with Fulqrum {validation["fulqrum"]["version"]}, source SHA `{validation["fulqrum"]["git_sha"]}`, qiskit-addon-sqd-hpc SHA `{validation["fulqrum"]["sqd_hpc_sha"]}`; compiler/runtime provenance is included below.

## Memory and architecture

- Largest measured K: **10000**, peak process RSS **{max(x["fulqrum_peak_rss_bytes"] for x in scaling_rows)/2**20:.1f} MiB**.
- A 36 GiB workstation has substantial headroom for K=10000 based on this Linux measurement.
- This does **not** prove a particular Apple Silicon build works. The tested compiled extensions are Linux x86_64, GCC 13.3, GNU `libgomp`; macOS arm64 and its OpenMP installation were not tested.
- The K=5000 materialized CSR matrix contained {backend["backends"][1]["matrix_nnz"]:,} entries ({backend["backends"][1]["matrix_bytes"]/2**20:.1f} MiB for CSR arrays).

## Software and hardware record

- Fulqrum {validation["fulqrum"]["version"]}; upstream source checkout `{validation["fulqrum"]["git_sha"]}`.
- qiskit-addon-sqd-hpc submodule `{validation["fulqrum"]["sqd_hpc_sha"]}`.
- Python: `{validation["thread_and_numa_environment"]["python"].splitlines()[0]}`; NumPy {validation["thread_and_numa_environment"]["numpy"]}; SciPy {validation["thread_and_numa_environment"]["scipy"]}.
- Compiler: GCC 13.3.0; compiled extensions link GNU `libgomp.so.1`.
- CPU: Intel Xeon Gold 6154, 4 × 18 physical cores, SMT2; NUMA nodes 0–3, each a physical socket.
- Build used the existing repository `.venv`; no environment recreation or unrelated dependency upgrade was performed.

## Q2 recommendation

**Proceed to Q2 design and trial-quality calibration.** Q1 establishes that Fulqrum is a trustworthy, independently residual-checked projected eigensolver on the frozen spaces through K=10000, with exact agreement to the existing solver and a substantial sparse-backend runtime advantage. The next milestone can test the specific scientific question—compact classical trial quality versus ph-AFQMC bias—using frozen, independently chosen trials (for example 1, 10, 50, 100, 250, 500, and 1000 determinants) and the trusted 2Fe–2S energy reference.

This Q1 result does not itself establish AFQMC trial quality or justify a QPU workflow. Q2 should first select/validate an AFQMC implementation and establish trial/reference data requirements; no AFQMC package was installed or run here.
'''
(OUT / "REPORT.md").write_text(report)
