#!/usr/bin/env python3
"""Validate all frozen K=1000 results and write separate panel summaries/plots."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.k1000_science_analysis import write_analysis

if __name__=='__main__':
    result=write_analysis(ROOT/'results/residual_hsqd/k1000_v1/science')
    print('Validated and summarized',len(result['analysis']['rows']),'rows.')
