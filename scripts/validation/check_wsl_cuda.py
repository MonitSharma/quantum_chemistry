"""Record WSL/CUDA visibility and run a small non-scientific GPU smoke test."""
from __future__ import annotations
import json, platform, sys
from pathlib import Path

def main():
    out={"python":sys.executable,"platform":platform.platform(),"cuda_visible":False,"device_count":0,"smoke":"not_run"}
    try:
        import cupy as cp
        out["cupy_version"]=cp.__version__; out["device_count"]=int(cp.cuda.runtime.getDeviceCount())
        if out["device_count"]:
            with cp.cuda.Device(0):
                x=cp.arange(1024,dtype=cp.float64); y=cp.sum(x*x); out["cuda_visible"]=True; out["smoke"]="pass"; out["sum_squares"] = float(y.get())
                out["device_name"]=cp.cuda.runtime.getDeviceProperties(0)["name"].decode(errors="replace")
    except Exception as exc:
        out["error"]=f"{type(exc).__name__}: {exc}"
    path=Path("results/budget_sqd_2fe2s/cuda_environment.json"); path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
    if not out["cuda_visible"]: raise SystemExit(2)
if __name__=="__main__": main()
