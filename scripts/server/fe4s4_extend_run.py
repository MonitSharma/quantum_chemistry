"""Prepare a copy of a finished 4Fe-4S DMRG run so its ladder can continue to larger M.

The source run (its MPS, rotated FCIDUMP, replay and 1-RDM) is never written. The copy keeps
the source ladder; the source polish, 1-RDM and replay move to ``previous_final`` so the worker
polishes, stores a new 1-RDM and is replayed again at the new final bond dimension.

Usage: python fe4s4_extend_run.py --source-run RUN --run-dir NEW
       then: fe4s4_dmrg_worker.py --run-dir NEW --ladder 500:6,1000:6,2000:6,3000:6 ...
"""
import argparse, json, os, shutil, time

from fe4s4_dmrg_worker import sha256


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-run", required=True)
    ap.add_argument("--run-dir", required=True)
    a = ap.parse_args()
    src, run = os.path.abspath(a.source_run), os.path.abspath(a.run_dir)
    if os.path.exists(os.path.join(run, "progress.json")):
        print("extension already prepared:", run, flush=True)
        return
    S = json.load(open(os.path.join(src, "progress.json")))
    assert S.get("status") == "replayed", S.get("status")
    os.makedirs(run, exist_ok=True)
    shutil.copytree(os.path.join(src, "scratch"), os.path.join(run, "scratch"))
    ham = dict(S["stages"]["hamiltonian"])
    rot = os.path.join(run, os.path.basename(ham["rotated_fcidump"]))
    shutil.copy2(ham["rotated_fcidump"], rot)
    assert sha256(rot) == ham["rotated_sha256"]
    ham["rotated_fcidump"] = rot
    replay = json.load(open(os.path.join(src, "replay.json")))
    P = {k: v for k, v in S.items() if k not in ("stages", "status")}
    P["stages"] = {"hamiltonian": ham}
    P["previous_final"] = {"polish": S["stages"].get("polish"), "rdm": S["stages"].get("rdm"), "replay": replay}
    P["extended_from"] = src
    P["extended_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    P["status"] = "extension_prepared"
    json.dump(P, open(os.path.join(run, "progress.json"), "w"), indent=1)
    print(f"copied {src} -> {run}; ladder so far {[s['M'] for s in P['ladder']]}", flush=True)


if __name__ == "__main__":
    main()
