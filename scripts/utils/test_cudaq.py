import cudaq

try:
    print(f"CUDA-Q loaded successfully!")
except AttributeError:
    print("CUDA-Q loaded.")

# Basic 2-qubit GHZ state
kernel = cudaq.make_kernel()
q = kernel.qalloc(2)
kernel.h(q[0])
kernel.cx(q[0], q[1])
kernel.mz(q)

print("\nExecuting on default backend...")
result = cudaq.sample(kernel, shots_count=1000)
result.dump()

print("\nChecking available targets...")
targets = cudaq.get_targets()
for t in targets:
    print(t.name)

try:
    cudaq.set_target("nvidia")
    print("\nExecuting on NVIDIA GPU backend...")
    result_gpu = cudaq.sample(kernel, shots_count=1000)
    result_gpu.dump()
    print("\nGPU test successful!")
except Exception as e:
    print(f"\nGPU execution failed. WSL2 CUDA pass-through or drivers might need configuration.")
    print(f"Error: {e}")
