try:
    import block2
    print(f"block2 found at: {block2.__file__}")
except ImportError:
    print("block2 not installed")

try:
    import pyscf
    print(f"pyscf found at: {pyscf.__file__}")
except ImportError:
    print("pyscf not installed")
