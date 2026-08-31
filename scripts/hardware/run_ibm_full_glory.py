import os
import sys
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "sqd")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "reduced")))

from lucj import build_lucj
from lucj_to_guppy import lucj_qiskit_circuit

import qiskit
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2 as Sampler
from qiskit.circuit.library import Measure

def prepare_fe2s2_circuit(qpy_path, name):
    print(f"\n[{name}] Loading circuit from QPY...")
    from qiskit import qpy
    with open(qpy_path, "rb") as f:
        qc = qpy.load(f)[0]
    qc.measure_all()
    print(f"[{name}] Loaded circuit with {qc.num_qubits} qubits. Native Depth: {qc.depth()}")
    return qc

def prepare_circuit(npz_path, name, reps=1):
    print(f"\n[{name}] Loading parameters...")
    data = np.load(npz_path)
    norb = int(data["norb"])
    nelec = tuple(data["nelec"])
    
    pairs_aa = [tuple(p) for p in data["spanning_pairs"].tolist()]
    pairs_ab = [(i, i) for i in range(norb)] + pairs_aa
    interaction_pairs = (pairs_aa, pairs_ab)
    
    op, _ = build_lucj(
        t1=data["t1"],
        t2=data["t2"],
        norb=norb,
        n_reps=reps,
        variant="Spanning-Ansatz",
        interaction_pairs=interaction_pairs
    )
    
    print(f"[{name}] Building {2*norb}-qubit Qiskit circuit...")
    qc = lucj_qiskit_circuit(op, norb, nelec)
    qc.measure_all()
    print(f"[{name}] Native Depth: {qc.depth()}")
    return qc

def main():
    print("Authenticating with IBM Cloud Qiskit Runtime...")
    service = QiskitRuntimeService(
        channel="ibm_cloud",
        token=os.getenv("QISKIT_IBM_TOKEN"),
        instance="crn:v1:bluemix:public:quantum-computing:us-east:a/f4cf81910e9d4122ab951c68d02cdecc:0d27a1c1-971d-4120-9179-7e62a70f15c6::"
    )
    
    print("Fetching least busy backend with >= 56 qubits...")
    backend = service.least_busy(operational=True, simulator=False, min_num_qubits=56)
    print(f"Selected Backend: {backend.name} (Qubits: {backend.num_qubits})")
    
    # 1. 2Fe-2S (40q)
    fe2s2_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "results", "historical", "root_legacy", "analysis_fe2s2", "fe2s2_spanning_r1.qpy"))
    qc_fe2s2 = prepare_fe2s2_circuit(fe2s2_path, "2Fe-2S")
    
    # 2. N2 (56q)
    n2_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "results", "historical", "root_legacy", "analysis_56q", "n2_56q_real.npz"))
    qc_n2 = prepare_circuit(n2_path, "N2", reps=1)
    
    print("\nTranspiling circuits for IBM Heavy-Hex (Optimization Level 3)...")
    pm = generate_preset_pass_manager(target=backend.target, optimization_level=3)
    
    isa_fe2s2 = pm.run(qc_fe2s2)
    print(f"[2Fe-2S] Transpiled Depth: {isa_fe2s2.depth()}")
    
    isa_n2 = pm.run(qc_n2)
    print(f"[N2] Transpiled Depth: {isa_n2.depth()}")
    
    sampler = Sampler(mode=backend)
    
    # Enable V2 advanced error mitigation/suppression
    print("\nConfiguring Advanced Error Suppression (Dynamical Decoupling & Pauli Twirling)...")
    sampler.options.dynamical_decoupling.enable = True
    sampler.options.twirling.enable_measure = True
    sampler.options.twirling.enable_gates = True
    
    shots = 4000
    print(f"Submitting batch job with {shots} shots each...")
    
    job = sampler.run([isa_fe2s2, isa_n2], shots=shots)
    print(f"Job submitted! Job ID: {job.job_id()}")
    
    print("\nWaiting for job to complete...")
    result = job.result()
    
    print("Job finished! Extracting raw shots...")
    out_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "analysis", "ibm_results"))
    os.makedirs(out_dir, exist_ok=True)
    
    for i, name in enumerate(["fe2s2_4000_shots", "n2_4000_shots"]):
        pub_result = result[i]
        counts = pub_result.data.meas.get_counts()
        
        arr = []
        for bitstring, count in counts.items():
            bits = [int(b) for b in reversed(bitstring)]
            for _ in range(count):
                arr.append(bits)
                
        np.random.seed(42)
        np.random.shuffle(arr)
        shots_arr = np.asarray(arr, dtype=np.int8)
        
        save_path = os.path.join(out_dir, f"{name}.npy")
        np.save(save_path, shots_arr)
        print(f"Successfully saved {len(shots_arr)} shots to {save_path}")

if __name__ == "__main__":
    main()
