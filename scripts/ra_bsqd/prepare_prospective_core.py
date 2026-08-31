"""Freeze a coefficient-ranked core for a prospective residual campaign."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from chemistry.budget_sqd.determinants import Determinant

def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--result-dir", type=Path, required=True); ap.add_argument("--k", type=int, default=100); ap.add_argument("--output", type=Path, required=True); args = ap.parse_args()
    with np.load(args.result_dir / "wavefunction.npz", allow_pickle=False) as z:
        a=np.asarray(z["alpha_bits"], dtype=np.uint64).reshape(-1); b=np.asarray(z["beta_bits"], dtype=np.uint64).reshape(-1)
    c=np.asarray(np.load(args.result_dir / "strict_coefficients.npy"), dtype=float).reshape(-1)
    order=np.argsort(-c*c, kind="stable")[:args.k]
    dets=[Determinant(int(a[i]), int(b[i])) for i in order]
    payload={"schema_version":1,"status":"FROZEN_PROSPECTIVE_CORE","source_result_dir":str(args.result_dir),"core_k":len(dets),"coefficient_mass":float(np.sum(c[order]**2)),"determinants":[{"alpha":d.alpha,"beta":d.beta} for d in dets],"coefficients":[float(c[i]) for i in order]}
    raw=json.dumps(payload, sort_keys=True).encode(); payload["core_sha256"]=hashlib.sha256(raw).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n",encoding="utf-8"); print(json.dumps(payload,indent=2,sort_keys=True)); return 0
if __name__ == "__main__": raise SystemExit(main())
