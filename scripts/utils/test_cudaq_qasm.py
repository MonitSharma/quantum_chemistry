import cudaq

qasm_str = """
OPENQASM 2.0;
include "qelib1.inc";
qreg q[2];
creg c[2];
h q[0];
cx q[0], q[1];
measure q[0] -> c[0];
measure q[1] -> c[1];
"""

kernel = cudaq.from_qasm(qasm_str)
cudaq.set_target("nvidia")
result = cudaq.sample(kernel, shots_count=1000)
print(result)
