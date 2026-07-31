import os
import sys
import numpy as np
from qiskit_ibm_runtime import QiskitRuntimeService, EstimatorV2, EstimatorOptions
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit.quantum_info import SparsePauliOp



sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "sqd")))
from run_n2_56q import build_lucj

def get_sparse_pauli_from_pyscf(norb, nelec, h1e, eri):
    # Quick hack to build SparsePauliOp without PySCF overhead on 16q
    # We actually don't want to reinvent Jordan-Wigner here. Let's just use qiskit-nature.
    from qiskit_nature.second_q.drivers import PySCFDriver
    from qiskit_nature.second_q.mappers import JordanWignerMapper
    from pyscf import gto, scf
    
    from qiskit_nature.second_q.transformers import ActiveSpaceTransformer
    transformer = ActiveSpaceTransformer(num_electrons=10, num_spatial_orbitals=8)
    driver = PySCFDriver(atom="N 0 0 0; N 0 0 1.0977", basis="sto-3g")
    problem = driver.run()
    problem = transformer.transform(problem)
    
    hamiltonian = problem.hamiltonian.second_q_op()
    mapper = JordanWignerMapper()
    qubit_op = mapper.map(hamiltonian)
    return qubit_op, problem.reference_energy

def main():
    print("Connecting to IBM Quantum...")
    service = QiskitRuntimeService(channel="ibm_cloud")
    backend = service.backend("ibm_marrakesh")
    print(f"Backend: {backend.name}")

    print("Building N2 16q Operator via Qiskit Nature...")
    qubit_op, ref_energy = get_sparse_pauli_from_pyscf(None, None, None, None)
    
    # Cast to SparsePauliOp
    if not isinstance(qubit_op, SparsePauliOp):
        # qiskit_nature usually returns PauliSumOp or SparsePauliOp
        qubit_op = qubit_op.primitive
        
    print(f"Hamiltonian terms: {len(qubit_op)}")
    
    from qiskit.circuit.library import RealAmplitudes
    ansatz = RealAmplitudes(16, entanglement='linear', reps=2)
    # Assign random parameters for the sake of the ZNE demonstration on the Hamiltonian
    np.random.seed(42)
    ansatz = ansatz.assign_parameters(np.random.uniform(-0.1, 0.1, ansatz.num_parameters))
    
    print(f"Original Ansatz Depth: {ansatz.depth()}")
    
    pm = generate_preset_pass_manager(target=backend.target, optimization_level=3)
    isa_circuit = pm.run(ansatz)
    isa_observable = qubit_op.apply_layout(isa_circuit.layout)
    
    print(f"ISA Transpiled Depth: {isa_circuit.depth()}")
    print("Submitting ZNE EstimatorV2 Job...")
    
    options = EstimatorOptions(default_shots=4000)
    options.resilience_level = 2  # ZNE
    options.resilience.zne_mitigation = True
    options.resilience.zne.extrapolator = "linear"
    options.resilience.zne.noise_factors = [1, 3, 5]
    
    estimator = EstimatorV2(mode=backend, options=options)
    job = estimator.run([(isa_circuit, isa_observable)])
    print(f"ZNE Job ID: {job.job_id()}")
    
    print("Waiting for results...")
    result = job.result()
    
    pub_result = result[0]
    e_zne = pub_result.data.evs
    std = pub_result.data.stds
    
    print("\n" + "="*50)
    print(f"Reference Energy: {ref_energy:.6f} Ha")
    print(f"ZNE Mitigated Energy: {e_zne:.6f} Ha +/- {std:.6f}")
    
    with open("IBM_HARDWARE_RESULTS.md", "a") as f:
        f.write("\n## Zero-Noise Extrapolation (ZNE) Trial\n")
        f.write(f"- **Molecule**: N2 (16-qubit Active Space)\n")
        f.write(f"- **Backend**: {backend.name}\n")
        f.write(f"- **Error Mitigation**: ZNE (resilience_level=2, Linear Extrapolation, Noise Factors [1,3,5])\n")
        f.write(f"- **Reference Energy**: {ref_energy:.6f} Ha\n")
        f.write(f"- **ZNE Energy**: {e_zne:.6f} Ha\n")
        f.write(f"- **Error**: {abs(e_zne - ref_energy)*1000:.3f} mHa\n")

if __name__ == "__main__":
    main()
