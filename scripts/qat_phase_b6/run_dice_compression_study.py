"""Provider-free bounded compression screen using the corrected Dice path.

This intentionally avoids the optional PySCF analysis layer.  It measures the
proposal support and held-out transfer of real G32/G48/G64/G96 descendants at
the frozen G128/L2/A0.2 setting.
"""
from __future__ import annotations
import argparse, hashlib, json, platform, subprocess, sys, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from scripts.qat_phase_b5.run_dice_guided_training_path_screen import load_support
from scripts.qat_phase_b5.run_training_path_excitation_screen import build_schedule, heldout_hits, sample

def sha256(path: Path) -> str: return hashlib.sha256(path.read_bytes()).hexdigest()

def support_metrics(rows: np.ndarray) -> dict:
    dets=[Determinant.from_sqd_convention(row) for row in rows]; unique=set(dets)
    hf=Determinant((1<<15)-1,(1<<15)-1)
    ranks=[d.excitation_rank(hf) for d in unique]
    mixed=[d for d in unique if d.alpha != hf.alpha and d.beta != hf.beta]
    return {"shots":len(rows),"unique_valid_determinants":len(unique),"mixed_spin_count":len(mixed),"mixed_spin_fraction":len(mixed)/len(unique) if unique else 0.0,"rank_ge_3_count":sum(r>=3 for r in ranks),"rank_ge_3_fraction":sum(r>=3 for r in ranks)/len(ranks) if ranks else 0.0}

def main() -> int:
    ap=argparse.ArgumentParser(); ap.add_argument("--support",type=Path,default=ROOT/"results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv"); ap.add_argument("--generator-counts",nargs="+",type=int,default=[32,48,64,96,128]); ap.add_argument("--shots",type=int,default=5000); ap.add_argument("--max-states",type=int,default=2000000); ap.add_argument("--output",type=Path,default=ROOT/"results/qat_phase_b6_2fe2s/pre_server/dice_compression_screen.json"); args=ap.parse_args()
    support=args.support if args.support.is_absolute() else ROOT/args.support; rows=load_support(support); training=rows[0::2]; heldout=rows[1::2]
    results=[]; arrays={}; started_all=time.perf_counter()
    for ordinal,count in enumerate(args.generator_counts):
        schedule,meta=build_schedule(training,count); started=time.perf_counter(); cid=f"dice_path_G{count}_L2_A0.2"; row={"candidate_id":cid,"generator_count":count,"layers":2,"angle_scale":0.2,"schedule":meta}
        try:
            sample_rows,state=sample(schedule,0.2,2,args.shots,20260820+ordinal,args.max_states); arrays[cid]=sample_rows
            row.update({"status":"COMPLETED","state_metrics":state,"support_metrics":support_metrics(sample_rows),"heldout_validation":heldout_hits(sample_rows,heldout)})
        except Exception as exc: row.update({"status":"RUNTIME_OR_STATE_LIMIT","error":f"{type(exc).__name__}: {exc}"})
        row["wall_time_s"]=time.perf_counter()-started; results.append(row)
    args.output = args.output if args.output.is_absolute() else ROOT / args.output
    args.output.parent.mkdir(parents=True,exist_ok=True); archive=args.output.with_suffix('.npz'); np.savez_compressed(archive,**{k:v.astype(np.uint8) for k,v in arrays.items()})
    payload={"schema_version":1,"status":"LOCAL_ZERO_HQC_DICE_COMPRESSION_SCREEN","source_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"system":"2fe_2s_30e_20o","support_source":str(support.relative_to(ROOT)),"support_sha256":sha256(support),"split":{"training_rows":len(training),"heldout_rows":len(heldout),"policy":"alternating corrected Dice ranking; held-out rows never enter schedule"},"setting":{"layers":2,"angle_scale":0.2,"shots":args.shots,"max_states":args.max_states},"results":results,"raw_sample_archive":str(archive.relative_to(ROOT)),"provider_calls":0,"emulator_hqc":0,"physical_hqc":0,"command":" ".join(sys.argv),"environment":{"python":sys.version,"platform":platform.platform(),"numpy":np.__version__},"wall_time_s":time.perf_counter()-started_all}
    args.output.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n",encoding='utf-8'); print(json.dumps({"status":payload["status"],"results":[{"candidate":r["candidate_id"],"status":r["status"],"unique":r.get("support_metrics",{}).get("unique_valid_determinants"),"heldout":r.get("heldout_validation"),"wall_time_s":r["wall_time_s"]} for r in results]},indent=2)); return 0
if __name__=='__main__': raise SystemExit(main())
