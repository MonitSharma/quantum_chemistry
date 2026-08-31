"""Write the frozen C0-C4 comparison table from existing evidence."""
from __future__ import annotations
import argparse, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--output",type=Path,required=True); args=ap.parse_args()
    rows=[
      {"control":"C0_G128","source_type":"Dice-guided sampled support","source_K":500,"source_energy_Eh":-116.2202399202337,"K10_energy_Eh":-116.44030825255558},
      {"control":"C1_G8_D32","source_type":"canonical sparse Givens","source_K":500,"K10_energy_Eh":-116.41278547061066},
      {"control":"C2_RANK_SPIN_MATCHED_RANDOM","source_type":"rank/spin matched random","source_K":500,"K10_energy_Eh":-116.412616868162729},
      {"control":"C3_HAMILTONIAN_PERTURBATIVE","source_type":"Hamiltonian perturbative","source_K":500,"K10_energy_Eh":-116.41308544710203},
      {"control":"C4_ASCI_CIPSI","source_type":"deterministic ASCI/CIPSI","source_K":500,"source_energy_Eh":-116.36873118051315,"source_residual":9.279040536547766e-14,"K10_energy_Eh":-116.41294421006539,"K10_residual":1.6350522398130882e-13}
    ]
    for row in rows:
        row["gap_to_G128_K10_mHa"]=1000*(row["K10_energy_Eh"]+116.44030825255558)
    payload={"schema_version":1,"status":"B7_C0_C4_COMPARISON_FROZEN","matched_by":"downstream selected-space budget, not total classical compute","controls":rows,"resource_ledger":{"provider_calls":0,"emulator_hqc":0,"physical_hqc":0}}
    out=(args.output if args.output.is_absolute() else ROOT/args.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n")
if __name__=="__main__": main()
