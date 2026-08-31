import os
import sys
import numpy as np

# Adjust imports for the project structure
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "sqd")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "reduced")))

from lucj import build_lucj
from lucj_to_guppy import lucj_qiskit_circuit

import qiskit
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2 as Sampler
from qiskit.circuit.library import Measure

def main():
    print("Loading 56-qubit N2 parameters from NPZ...")
    data_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "results", "historical", "root_legacy", "analysis_56q", "n2_56q_real.npz"))
    data = np.load(data_path)
    
    norb = int(data["norb"])
    nelec = tuple(data["nelec"])
    pairs_aa = [tuple(p) for p in data["spanning_pairs"].tolist()]
    pairs_ab = [(i, i) for i in range(norb)] + pairs_aa
    interaction_pairs = (pairs_aa, pairs_ab)
    
    # 56q uses n_reps=1 for the spanning tree
    op, _ = build_lucj(
        t1=data["t1"],
        t2=data["t2"],
        norb=norb,
        n_reps=1,
        variant="Spanning-Ansatz",
        interaction_pairs=interaction_pairs
    )
    
    print(f"Building 56-qubit Qiskit circuit for {norb} orbitals, {nelec} electrons...")
    qc = lucj_qiskit_circuit(op, norb, nelec)
    qc.measure_all()
    print(f"Circuit generated. Depth (pre-transpilation): {qc.depth()}")
    
    print("\nAuthenticating with IBM Cloud Qiskit Runtime...")
    service = QiskitRuntimeService(
        channel="ibm_cloud",
        token=os.getenv("QISKIT_IBM_TOKEN"),
        instance="crn:v1:bluemix:public:quantum-computing:us-east:a/f4cf81910e9d4122ab951c68d02cdecc:0d27a1c1-971d-4120-9179-7e62a70f15c6::"
    )
    
    print("Fetching least busy backend with >= 56 qubits...")
    backend = service.least_busy(operational=True, simulator=False, min_num_qubits=56)
    print(f"Selected Backend: {backend.name} (Qubits: {backend.num_qubits})")
    
    print("\nTranspiling circuit for heavy-hex connectivity (Optimization Level 3)...")
    # Use PassManager for SamplerV2
    pm = generate_preset_pass_manager(target=backend.target, optimization_level=3)
    isa_circuit = pm.run(qc)
    
    print(f"Transpiled Depth: {isa_circuit.depth()}")
    print("Submitting job to IBM QPU...")
    
    sampler = Sampler(mode=backend)
    
    # Run 1000 shots
    shots = 1000
    job = sampler.run([isa_circuit], shots=shots)
    print(f"Job submitted! Job ID: {job.job_id()}")
    
    print("\nWaiting for job to complete (this may take a while depending on the queue)...")
    result = job.result()
    
    print("Job finished! Extracting raw shots...")
    pub_result = result[0]
    
    # SamplerV2 returns BitArray. Get dictionary of bitstring counts
    counts = pub_result.data.meas.get_counts()
    
    arr = []
    for bitstring, count in counts.items():
        # Reverse bitstring because Qiskit is little-endian
        bits = [int(b) for b in reversed(bitstring)]
        for _ in range(count):
            arr.append(bits)
            
    np.random.seed(42)
    np.random.shuffle(arr)
    shots_arr = np.asarray(arr, dtype=np.int8)
    
    out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "analysis", "ibm_results"))
    os.makedirs(out_dir, exist_ok=True)
    np.save(os.path.join(out_dir, "raw_shots.npy"), shots_arr)
    print(f"\nSuccessfully saved {len(shots_arr)} raw shots to {out_dir}/raw_shots.npy")

if __name__ == "__main__":
    main()
