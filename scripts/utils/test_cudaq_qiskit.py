import qiskit
import cudaq

qc = qiskit.QuantumCircuit(2)
qc.h(0)
qc.cx(0, 1)
qc.measure_all()

print(dir(cudaq))
