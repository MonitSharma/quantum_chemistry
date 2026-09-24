#!/usr/bin/env python3
"""Prepare frozen K=1000 supports or solve them after committed authorization."""
from __future__ import annotations
import argparse
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.k1000_science_runner import prepare_science,execute_science

OUT=ROOT/'results/residual_hsqd/k1000_v1/science'

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=('prepare','solve'))
    parser.add_argument('--output',type=Path,default=OUT)
    args=parser.parse_args()
    if args.stage=='prepare':
        result=prepare_science(ROOT,args.output)
        print(f"proposal freeze {result['proposal_freeze_hash']} rows={len(result['frozen_rows'])} shortfalls={result['support_shortfall_count']} energies=0")
    else:
        head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        result=execute_science(ROOT,args.output,head)
        print(f"completed/resumed exact frozen energy rows: {result['row_count']}")

if __name__=='__main__': main()
