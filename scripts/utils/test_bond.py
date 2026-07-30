import cudaq
cudaq.set_target("tensornet-mps", max_bond_dimension=256)
print("Worked with max_bond_dimension=256")
