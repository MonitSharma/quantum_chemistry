import qiskit
from qiskit import QuantumCircuit
import qiskit.qasm3

qc = QuantumCircuit(2)
qc.h(0)
qc.cx(0, 1)
qc.measure_all()

qasm_str = qiskit.qasm3.dumps(qc)
print(qasm_str)
