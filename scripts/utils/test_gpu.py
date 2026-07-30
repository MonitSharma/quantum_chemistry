from qiskit_aer import AerSimulator
try:
    backend = AerSimulator(method="statevector", device="GPU")
    print("GPU Simulator initialized successfully!")
    print(backend.configuration().to_dict())
except Exception as e:
    print("Failed to initialize GPU Simulator:", e)
