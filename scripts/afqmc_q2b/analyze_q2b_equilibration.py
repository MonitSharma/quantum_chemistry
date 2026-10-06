#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.afqmc_bridge.q2b_analysis import main

if __name__ == "__main__":
    main()
