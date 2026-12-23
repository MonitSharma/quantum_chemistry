"""Decode exact-length shot records and compare frozen predictions to measurements."""
import argparse
import gzip
import json
import math
from pathlib import Path

import numpy as np

from harvest_bundle_a_helios1 import analyze_20q_shots, decode_n2_energy_from_shots
from harvest_track_a_helios1 import _LINE_RE

OUT = Path(__file__).resolve().parents[2] / "results/helios1_pathways_n2_followup"


def read_shots(path, width, count):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        raw = f.read()
    chunks = []
    for chunk in raw.split("HEADER\tschema_id\tlabeled"):
        matches = _LINE_RE.findall(chunk)
        if not matches:
            continue
        if len(matches)%width:
            raise ValueError("Incomplete shot in "+str(path))
        rows=[]
        for start in range(0,len(matches),width):
            block=sorted(matches[start:start+width],key=lambda x:int(x[2]))
            if [int(x[2]) for x in block] != list(range(width)) or len({x[1] for x in block})!=1:
                raise ValueError("Invalid readout register in "+str(path))
            rows.append([int(x[0]) for x in block])
        chunks.append(rows)
    raw_count=sum(map(len,chunks))
    if raw_count!=count:
        # A duplicated first record at each chunk boundary is a known QIRResult
        # format artifact. Remove it only if the external shot count requires it.
        if raw_count-count!=len(chunks)-1 or any(c[0]!=chunks[0][0] for c in chunks[1:]):
            raise ValueError(f"Cannot reconcile {raw_count} shots with request for {count}")
        chunks=[chunks[0]]+[c[1:] for c in chunks[1:]]
    arr=np.array([row for chunk in chunks for row in chunk],dtype=np.uint8)
    assert arr.shape==(count,width)
    return arr


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("molecule",choices=["n2","fe"])
    cli.add_argument("stage",choices=["emu","hw"])
    args=cli.parse_args()
    design=json.loads((OUT/(args.molecule+"_design.json")).read_text())
    jobs=design["jobs"]
    arrays={key:read_shots(OUT/(key+"_"+args.stage+".tsv.gz"),j["stats"]["n_qubits"],
                           20 if args.stage=="emu" else j["shots"]) for key,j in jobs.items()}
    result={}
    if args.molecule=="fe":
        result={key:analyze_20q_shots(a) for key,a in arrays.items()}
        for key,rec in result.items():
            if rec["postselected_sz0"]["n"]<2:
                raise ValueError("Too few accepted shots in "+key)
        c=result["fe_control"]["postselected_sz0"]
        p=result["fe_path"]["postselected_sz0"]
        result["fe3_control_minus_path"]=c["fe_sz"][2]-p["fe_sz"][2]
        result["contrast_se"]=math.hypot(c["fe_sz_se"][2],p["fe_sz_se"][2])
        print("Fe3 path/control, delta, SE:",p["fe_sz"][2],c["fe_sz"][2],result["fe3_control_minus_path"],result["contrast_se"])
    else:
        for arm in ["physical","encoded","shallow"]:
            z,x,y=[arrays["n2_"+arm+"_"+b] for b in "ZXY"]
            dec=decode_n2_energy_from_shots(design["pauli_terms"],z,x,y,arm=="encoded")
            if min(dec["kept_shots"].values())<2:
                raise ValueError("Too few accepted shots in "+arm)
            result[arm]=dec
            dec["error_meh"]=1000*(dec["energy_eh"]-design["e_exact"])
            if "energy_direct_y_eh" in dec:
                dec["direct_error_meh"]=1000*(dec["energy_direct_y_eh"]-design["e_exact"])
            print(arm,dec)
        result["encoded_minus_physical_meh"]=1000*(result["encoded"]["energy_eh"]-result["physical"]["energy_eh"])
        result["contrast_se_meh"]=1000*math.hypot(result["encoded"]["energy_se_eh"],result["physical"]["energy_se_eh"])
    (OUT/(args.molecule+"_"+args.stage+"_analysis.json")).write_text(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
