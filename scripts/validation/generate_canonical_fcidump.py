"""Materialize the canonical FCIDUMP from the frozen integral NPZ."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from pyscf.tools import fcidump

def main():
    p=argparse.ArgumentParser(); p.add_argument("--system",default="results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"); p.add_argument("--output",default="results/budget_sqd_2fe2s/canonical_2fe2s.fcidump"); a=p.parse_args()
    with np.load(a.system,allow_pickle=True) as d:
        h1=np.asarray(d["h1e"]); eri=np.asarray(d["eri"]); norb=int(d.get("norb",h1.shape[0])); nelec=tuple(int(x) for x in d["nelec"]); ecore=float(d["ecore"])
    # FCIDUMP stores total electron count and Ms; preserve the frozen spatial basis.
    fcidump.from_integrals(a.output,h1,eri,norb,sum(nelec),nuc=ecore,ms=nelec[0]-nelec[1])
    raw=Path(a.output).read_bytes(); result={"path":str(Path(a.output).as_posix()),"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"norb":norb,"nelec":list(nelec),"ecore":ecore,"source":"generated deterministically from canonical NPZ arrays","source_npz_sha256":hashlib.sha256(Path(a.system).read_bytes()).hexdigest()}
    Path(a.output).with_suffix(".json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__": main()
