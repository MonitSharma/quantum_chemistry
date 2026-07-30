def qiskit_to_cudaq(qc):
    """
    Translates a Qiskit QuantumCircuit into a CUDA-Q Kernel via AST mapping.
    This bypasses the deprecated cudaq.from_qasm() loader and dynamically 
    maps supported transpiled basis gates to the kernel API.
    """
    import cudaq
    kernel = cudaq.make_kernel()
    q = kernel.qalloc(qc.num_qubits)
    
    for inst in qc.data:
        name = inst.operation.name
        if name in ['barrier', 'delay']: continue
        
        qargs = [qc.find_bit(qbit).index for qbit in inst.qubits]
        params = inst.operation.params
        
        if name == 'rx': kernel.rx(params[0], q[qargs[0]])
        elif name == 'ry': kernel.ry(params[0], q[qargs[0]])
        elif name == 'rz': kernel.rz(params[0], q[qargs[0]])
        elif name == 'cx': kernel.cx(q[qargs[0]], q[qargs[1]])
        elif name == 'h': kernel.h(q[qargs[0]])
        elif name == 'x': kernel.x(q[qargs[0]])
        elif name == 'y': kernel.y(q[qargs[0]])
        elif name == 'z': kernel.z(q[qargs[0]])
        elif name == 's': kernel.s(q[qargs[0]])
        elif name == 'sdg': kernel.sdg(q[qargs[0]])
        elif name == 't': kernel.t(q[qargs[0]])
        elif name == 'tdg': kernel.tdg(q[qargs[0]])
        elif name == 'measure': kernel.mz(q[qargs[0]])
        else: raise NotImplementedError(f"Gate {name} not supported by converter")
        
    return kernel
