"""Replay completed emulator shots and evaluate the held-out molecular contrasts."""
import gzip
import hashlib
import math

import numpy as np

from quote import OUT, read, write
from analyze_pathways_n2_followup import read_shots
from run_track_a_helios1 import extract_40q_interference


def estimate(data):
    if len(data) < 2:
        raise ValueError("Insufficient shots")
    return dict(mean=float(np.mean(data)), se=float(np.std(data, ddof=1)/math.sqrt(len(data))),
                kept=len(data))


def contrast(a,b):
    delta = a["mean"] - b["mean"]
    se = math.hypot(a["se"], b["se"])
    return dict(mean=delta, se=se, ci95=[delta-1.96*se, delta+1.96*se])


def analyze():
    archive = OUT / "helios2e"
    receipts = read(archive / "receipts.json")
    arms, effects = {}, {}
    for item in read(OUT / "pilot_quote.json")["circuits"]:
        name = item["circuit"]
        rec = receipts.get(name, {})
        if not rec.get("raw_sha256"):
            continue
        path = archive / (name + ".tsv.gz")
        assert hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest() == rec["raw_sha256"]
        assert rec["config"]["system_name"] == "Helios-2E" and rec["sha256"] == item["qir_sha256"]
        design = read(OUT / item["receipt"])[name]["design"]
        shots = read_shots(path, rec["width"], item["shots"])
        if name.startswith("fe2_"):
            i,a = design["occupied"],design["virtual"]
            r = extract_40q_interference(shots,i,i,a,a)
            arms[name] = dict(mean=r["cross_est"], se=r["cross_se"], counts=[r["n_plus"],r["n_minus"]],
                              kept=len(shots), predicted=design["ideal_cross_term"])
        else:
            if name.startswith("n2"):
                values = shots[:,[1,3]].sum(axis=1)
                sector = shots.sum(axis=1) == 2
                pred = design["compiled_antibonding_pairs"]
            else:
                values = shots[:,10:15].sum(axis=1).astype(float) - 2.5
                sector = shots.sum(axis=1) == 10
                pred = design["predicted_Fe3"]
            arms[name] = dict(raw=estimate(values), selected=estimate(values[sector]), predicted=pred)
    def compare(key,first,second,primary):
        if first not in arms or second not in arms:
            return
        a,b = arms[first],arms[second]
        effects[key] = dict(primary=primary, predicted=a["predicted"]-b["predicted"],
                            raw=contrast(a["raw"],b["raw"]), selected=contrast(a["selected"],b["selected"]))
    compare("cubane","fe_control_t25","fe_path_t25","selected")
    for steps in [2,4]:
        keys = []
        for stem in ["n2_pair_1p10","n2_2p00"]:
            key = f"{stem}_{steps}"
            compare(key,key+"_neg",key+"_pos","raw")
            keys.append(key)
        if all(k in effects for k in keys):
            eq,stretch = (effects[k] for k in keys)
            effects[f"stretch_minus_equilibrium_{steps}"] = dict(primary="raw",
                predicted=stretch["predicted"]-eq["predicted"], raw=contrast(stretch["raw"],eq["raw"]),
                selected=contrast(stretch["selected"],eq["selected"]))
    result = dict(completed=len(arms), shots=sum(receipts[k]["shots"] for k in arms),
                  emulator_hqc=sum(receipts[k]["emulator_hqc"] for k in arms), hardware_hqc=0,
                  arms=arms, contrasts=effects)
    write(archive/"analysis.json",result)
    print(result["completed"], "circuits,", result["shots"], "shots,", result["emulator_hqc"], "emulator HQC")
    for name,r in effects.items():
        print(name, r[r["primary"]], "ideal", r["predicted"])
    for name,r in arms.items():
        if name.startswith("fe2_"):
            print(name, r)


if __name__ == "__main__":
    analyze()
