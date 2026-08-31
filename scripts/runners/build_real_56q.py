"""Build the REAL N2 56-qubit system NPZ from the tracker FCIDUMP,
generate the spanning-tree ansatz circuit, and cost it on Helios-1SC
for shot counts from 100 to 2000.
"""
import sys
import json
import hashlib
import numpy as np
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parent
sys.path.insert(0, str(WORKSPACE / "chemistry" / "sqd"))
sys.path.insert(0, str(WORKSPACE / "chemistry" / "reduced"))

FCIDUMP_PATH = Path(
    "/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/"
    "qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/"
    "data/variational-problems/hamiltonians/n2_ccpvdz/n2_3-00_14e_28o.fcidump"
)
OUTPUT_NPZ = WORKSPACE / "results" / "historical" / "root_legacy" / "analysis_56q" / "n2_56q_real.npz"
FROZEN_OPERATOR = WORKSPACE / "results" / "historical" / "root_legacy" / "analysis_56q" / "helios_56q_spanning" / "n2_56q_spanning_real_frozen.npz"
GUPPY_SOURCE = WORKSPACE / "results" / "historical" / "root_legacy" / "analysis_56q" / "helios_56q_spanning" / "n2_56q_spanning_real_guppy.py"

# ── Step 1: Read FCIDUMP and run CCSD ──────────────────────────────
print("=" * 60)
print("STEP 1: Reading FCIDUMP and running CCSD")
print("=" * 60)

from pyscf import gto, scf, cc
from pyscf.tools import fcidump as fcidump_mod
from pyscf import ao2mo

# Read the FCIDUMP
data = fcidump_mod.read(str(FCIDUMP_PATH))
norb = int(data["NORB"])
nelec = int(data["NELEC"])
h1e = np.asarray(data["H1"])
eri_flat = np.asarray(data["H2"])
ecore = float(data["ECORE"])

# Restore to 4-index format
eri = ao2mo.restore(1, eri_flat, norb)

print(f"  FCIDUMP: {FCIDUMP_PATH.name}")
print(f"  norb={norb}, nelec={nelec}, ecore={ecore:.6f}")
print(f"  h1e shape: {h1e.shape}, norm: {np.linalg.norm(h1e):.6f}")
print(f"  eri shape: {eri.shape}, norm: {np.linalg.norm(eri):.6f}")

# Verify SHA-256 matches
digest = hashlib.sha256()
with open(FCIDUMP_PATH, "rb") as f:
    for chunk in iter(lambda: f.read(1024*1024), b""):
        digest.update(chunk)
fcidump_sha = digest.hexdigest()
print(f"  FCIDUMP SHA-256: {fcidump_sha}")
assert fcidump_sha == "5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb", \
    "FCIDUMP hash mismatch!"

# Run CCSD in the full active space
# For (14e, 28o), this is a CCSD problem with 7 alpha, 7 beta electrons
import ffsim

# Use ffsim's FCIDUMP reader
mf = fcidump_mod.to_scf(str(FCIDUMP_PATH), molpro_orbsym=False)
mf.run()
print(f"  HF energy from FCIDUMP: {mf.e_tot:.10f} Ha")

md = ffsim.MolecularData.from_scf(mf, active_space=None)
print(f"  ffsim norb={md.norb}, nelec={md.nelec}")

# Run CCSD
print("  Running CCSD (this may take a moment for 28 orbitals)...")
try:
    md.run_ccsd(store_t1=True, store_t2=True)
    t1 = md.ccsd_t1
    t2 = md.ccsd_t2
    ccsd_converged = True
    print(f"  CCSD energy: {md.ccsd_energy:.10f} Ha")
    print(f"  t1 shape: {t1.shape}, norm: {np.linalg.norm(t1):.6f}")
    print(f"  t2 shape: {t2.shape}, norm: {np.linalg.norm(t2):.6f}")
except Exception as e:
    print(f"  CCSD failed/unconverged: {e}")
    print("  Using zero t1/t2 as fallback (HF-seeded ansatz)")
    nocc = nelec // 2  # 7
    nvir = norb - nocc  # 21
    t1 = np.zeros((nocc, nvir))
    t2 = np.zeros((nocc, nocc, nvir, nvir))
    ccsd_converged = False

e_hf = float(mf.e_tot)

# ── Step 2: Save real NPZ ─────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 2: Saving real system NPZ")
print("=" * 60)

from lucj import spanning_pairs
pairs_aa, pairs_ab = spanning_pairs(t1, t2, norb)
print(f"  Spanning tree: {len(pairs_aa)} same-spin pairs, {len(pairs_ab)} opposite-spin pairs")

OUTPUT_NPZ.parent.mkdir(parents=True, exist_ok=True)
np.savez(
    str(OUTPUT_NPZ),
    norb=norb,
    nelec=np.array([nelec // 2, nelec // 2]),
    spanning_pairs=np.array(pairs_aa),
    e_fci=0.0,  # unknown for full space
    e_hf=e_hf,
    ecore=ecore,
    h1e=h1e,
    eri=eri,
    t1=t1,
    t2=t2,
)
print(f"  Saved to: {OUTPUT_NPZ}")

# Verify non-zero
check = np.load(str(OUTPUT_NPZ))
print(f"  Verification - h1e norm: {np.linalg.norm(check['h1e']):.6f}")
print(f"  Verification - eri norm: {np.linalg.norm(check['eri']):.6f}")

# ── Step 3: Build spanning-tree circuit ────────────────────────────
print("\n" + "=" * 60)
print("STEP 3: Building spanning-tree LUCJ circuit")
print("=" * 60)

from lucj import build_lucj
from lucj_to_guppy import _guppy_lines_from_qiskit, lucj_qiskit_circuit

pairs = (pairs_aa, pairs_ab)
operator, _ = build_lucj(
    t1, t2, norb,
    n_reps=2,
    interaction_pairs=pairs,
    optimize=True,
    optimize_options={"maxiter": 100},
)

circuit = lucj_qiskit_circuit(operator, norb, (nelec // 2, nelec // 2))

# Count gates
n_1q = sum(1 for inst in circuit.data if len(inst.qubits) == 1)
n_2q = sum(1 for inst in circuit.data if len(inst.qubits) == 2)
n_total = len(circuit.data)
print(f"  Circuit: {circuit.num_qubits} qubits")
print(f"  Total gates: {n_total}")
print(f"  1-qubit gates: {n_1q}")
print(f"  2-qubit gates: {n_2q}")
print(f"  n_reps: {operator.n_reps}")
print(f"  n_params: {len(operator.to_parameters())}")

# Circuit fingerprint
rows = []
for instruction in circuit.data:
    rows.append((
        instruction.operation.name,
        [circuit.find_bit(q).index for q in instruction.qubits],
        [float(v) for v in instruction.operation.params],
    ))
circuit_sha = hashlib.sha256(
    json.dumps(rows, separators=(",", ":")).encode("utf-8")
).hexdigest()
print(f"  Circuit SHA-256: {circuit_sha}")

# ── Step 4: Generate Guppy source and HUGR ────────────────────────
print("\n" + "=" * 60)
print("STEP 4: Generating Guppy source + HUGR")
print("=" * 60)

source, n_qubits = _guppy_lines_from_qiskit(circuit)
GUPPY_SOURCE.parent.mkdir(parents=True, exist_ok=True)
GUPPY_SOURCE.write_text(source, encoding="utf-8")
print(f"  Guppy source saved to: {GUPPY_SOURCE}")
print(f"  Guppy declares {n_qubits} qubits")

import importlib.util
spec = importlib.util.spec_from_file_location("_n2_56q_real_guppy", str(GUPPY_SOURCE))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
package = module.main.compile()

package_bytes = None
for name in ("to_bytes", "serialize", "to_json"):
    method = getattr(package, name, None)
    if callable(method):
        candidate = method()
        if isinstance(candidate, str):
            candidate = candidate.encode("utf-8")
        if isinstance(candidate, (bytes, bytearray)):
            package_bytes = bytes(candidate)
            break

package_sha = hashlib.sha256(package_bytes).hexdigest() if package_bytes else "unknown"
print(f"  HUGR package SHA-256: {package_sha}")
print(f"  HUGR package size: {len(package_bytes)} bytes" if package_bytes else "  HUGR: failed")

# ── Step 5: Upload to Nexus and cost on Helios-1SC ─────────────────
print("\n" + "=" * 60)
print("STEP 5: Upload to Nexus and cost on Helios-1SC")
print("=" * 60)

import qnexus as qnx

project = qnx.projects.get_or_create(name="mettleq-n2-spanning-helios")
upload_ref = qnx.hugr.upload(
    package,
    name=f"n2-56q-real-spanning-cost",
    project=project,
)
print(f"  Uploaded HUGR to Nexus: {upload_ref}")

# Get Helios-1SC backend config
backend_config = qnx.BackendConfig(
    target="Helios-1SC",
)

# Cost for different shot counts
shot_counts = list(range(100, 2100, 200))  # 100, 300, 500, ..., 1900
shot_counts = [100, 200, 500, 1000, 1500, 2000]  # Key points
print(f"\n  Costing for shot counts: {shot_counts}")
print("-" * 60)

results = []
for shots in shot_counts:
    try:
        job_ref = qnx.start_execute_job(
            programs=[upload_ref],
            n_shots=[shots],
            n_qubits=[2 * norb],
            backend_config=backend_config,
            name=f"n2-56q-real-cost-{shots}shots",
            project=project,
        )
        qnx.jobs.wait_for(job_ref)
        cost_result = qnx.jobs.results(job_ref)
        # Extract HQC from result
        cost_data = cost_result[0].download_result()
        hqc = float(cost_data) if isinstance(cost_data, (int, float)) else "parse-needed"
        results.append({"shots": shots, "hqc": hqc, "status": "ok"})
        print(f"  {shots:5d} shots: {hqc} HQC")
    except Exception as e:
        results.append({"shots": shots, "error": str(e), "status": "error"})
        print(f"  {shots:5d} shots: ERROR - {e}")

print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
print(f"  System: N2 (14e, 28o), R=3.0 Angstrom")
print(f"  Qubits: {2 * norb}")
print(f"  FCIDUMP SHA: {fcidump_sha[:16]}...")
print(f"  Circuit: {n_2q} two-qubit gates, {n_1q} one-qubit gates")
print(f"  CCSD converged: {ccsd_converged}")
print()
for r in results:
    if r["status"] == "ok":
        print(f"  {r['shots']:5d} shots: {r['hqc']} HQC")
    else:
        print(f"  {r['shots']:5d} shots: ERROR")

# Save results
output_json = WORKSPACE / "results" / "historical" / "root_legacy" / "analysis_56q" / "real_56q_cost_results.json"
json.dump({
    "system": {
        "norb": norb,
        "nelec": nelec,
        "qubits": 2 * norb,
        "ecore": ecore,
        "e_hf": e_hf,
        "ccsd_converged": ccsd_converged,
        "fcidump_sha256": fcidump_sha,
    },
    "circuit": {
        "n_1q_gates": n_1q,
        "n_2q_gates": n_2q,
        "n_total_gates": n_total,
        "n_reps": int(operator.n_reps),
        "n_params": int(len(operator.to_parameters())),
        "circuit_sha256": circuit_sha,
    },
    "spanning_tree": {
        "n_same_spin_pairs": len(pairs_aa),
        "n_opposite_spin_pairs": len(pairs_ab),
    },
    "cost_results": results,
}, open(str(output_json), "w"), indent=2)
print(f"\nResults saved to: {output_json}")
