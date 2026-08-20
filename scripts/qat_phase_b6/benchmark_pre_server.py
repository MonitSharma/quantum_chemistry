"""Bounded provider-free Stage-A benchmark and manifest generator."""
from __future__ import annotations
import json, platform, sys, time, subprocess
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import connected_determinants, generate_candidate_partials
from chemistry.budget_sqd.pre_server import CorrelatedCandidateSpec, compress_generators, lucj_three_rotation_audit

def main():
    rng = np.random.default_rng(20260820); norb = 4
    h1e = rng.normal(size=(norb,norb)); h1e = (h1e+h1e.T)/2
    eri = rng.normal(size=(norb,norb,norb,norb)); hf = get_hf_determinant(2,2)
    ds = [hf] + list(connected_determinants(hf,norb))[:7]
    sources = [(i,d,1.0/(i+1)) for i,d in enumerate(ds)]
    timings=[]; reference=None
    for workers in (1,2,4,8):
        started=time.perf_counter(); result, stats=generate_candidate_partials(sources,norb,h1e,eri,0.17,workers=workers,current={hf}); elapsed=time.perf_counter()-started
        if reference is None: reference=result
        else:
            assert result == reference
        timings.append({"workers":workers,"wall_time_s":elapsed,**stats,"deterministic_match":result==reference})
    edges=tuple((i % 20, 20 + ((i + 1) % 20)) for i in range(128)); spec=CorrelatedCandidateSpec("dice_path_G128_L2_A0.2","2fe_2s_30e_20o","canonical",(31,31),"dice_guided_correlated_givens",edges,tuple((i % 2,(i+1) % 2) for i in range(128)),tuple(range(128)),tuple(0.2/(i+1) for i in range(128)),tuple(i//64 for i in range(128)),"transition_coefficient_mass","47bba897d1b8d217f1d4a2e459cea804d6e0e90df8cc54461dfE552690a97f12",20260820,"training/heldout split retained")
    compressed=[x.manifest() for x in compress_generators(spec,(96,64,48,32),tuple(1.0/(i+1) for i in range(128)))]
    payload={"schema_version":1,"status":"PRE_SERVER_BOUNDED_BENCHMARK","source_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"system":"2fe_2s_30e_20o","environment":{"python":sys.version,"platform":platform.platform(),"numpy":np.__version__},"seed":20260820,"candidate_generation":timings,"compression":compressed,"lucj_audit":lucj_three_rotation_audit(),"provider_calls":0,"emulator_hqc":0,"physical_hqc":0}
    out=ROOT/"results/qat_phase_b6_2fe2s/pre_server/benchmark_summary.json"; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n",encoding="utf-8"); print(json.dumps(payload,indent=2))
if __name__ == "__main__": main()
