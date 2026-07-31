import json
import numpy as np

with open("chemistry/reduced/n2_16q.json") as f:
    system = json.load(f)

t1 = np.array(system["t1"])
t2 = np.array(system["t2"])
print("t1.shape:", t1.shape)
print("t2.shape:", t2.shape)
print("norb:", system["norb"])
