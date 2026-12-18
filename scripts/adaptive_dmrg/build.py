"""Normalize archived N2 observations. No solver imports or remote calls."""
import csv
import gzip
import hashlib
import json
import re
import numpy as np
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "results"
OUT = R / "adaptive_dmrg"
OCT = R / "server_campaigns_20261006"
HIGH = R / "n2_swarm/high_m"
PHASE = R / "n2_phase2"
LOG = R / "reviews/20261006/server_logs/production"
GIB = 2**30


def read(p):
    return json.loads(p.read_bytes())


def rel(p):
    return p.relative_to(ROOT).as_posix()


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(name, rows):
    fields = dict.fromkeys(key for row in rows for key in row)
    with (OUT / (name + ".csv")).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: json.dumps(v, separators=(",", ":"), allow_nan=False)
                        if isinstance(v, (dict, list)) else v for k, v in row.items()})


def dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def elapsed(a, b):
    return (dt(b) - dt(a)).total_seconds()


def windows(snapshot):
    """Use lane boundaries for Oct, wrapper timestamps for Nov. Preserve gaps."""
    times = {}
    for path, lines in snapshot["logs"].items():
        if "/lane_numa" not in path:
            continue
        marks = re.findall(r"=== (\S+Z) (?:geometry ([\d.]+)|lane finished)", "\n".join(lines))
        for (a, g), (b, _) in zip(marks, marks[1:]):
            times["no", float(g)] = (elapsed(a, b), None, path)
    start = read(next(OCT.glob("n2_ref*/LAUNCH*.json")))["started_utc"]
    log = next(p for p in snapshot["logs"] if p.endswith("/refined.log"))
    times["refined", 1.5] = (elapsed(start, snapshot["logs"][log][-1].split()[1]), None, log)
    for path, lines in snapshot["logs"].items():
        for line in lines:
            g = re.search(r"R=([\d.]+)A", line)
            if g and "START" in line:
                geom = float(g[1])
                start = re.search(r"\d{4}-\S+Z", line)[0]
                copy = None
            if "copied source" in line:
                copy = float(line.split()[-1][:-1])
                times["high", geom] = (None, copy, path)
            if g and "DONE" in line:
                times["high", geom] = (elapsed(start, re.search(r"\d{4}-\S+Z", line)[0]), copy, path)
    return times


def extract():
    snapshot = read(OUT / "server.json")
    proof = read(R/"n2_swarm/u_equivalence/N2_U_EQUIVALENCE_CERTIFICATE.json")["geometries"]
    times = windows(snapshot)
    ledger = read(R / "project_state/CANONICAL_STATUS.json")["systems"]["n2"]["geometries"]
    runs, stages, sweeps, replays, orbitals = [], [], [], [], []
    ids, archives = {}, {}
    logs = []
    for p in sorted([*LOG.glob("*/*.gz"), *R.glob("n2_*/*.log")]):
        content = gzip.open(p).read() if p.suffix == ".gz" else p.read_bytes()
        pattern = (rb"Sweep =\s*(\d+) \| Direction =\s*(\w+) \| Bond dimension =\s*(\d+) \| Noise =\s*(\S+) "
                   rb"\| Dav threshold =\s*(\S+)\s+Time elapsed =\s*(\S+) \| E =\s*(\S+) \| (?:DE =\s*\S+ \| )?DW =\s*(\S+)")
        for i, match in enumerate(re.findall(pattern, content), 1):
            idx, direction, m, noise, dav, sec, e, dw = [x.decode() for x in match]
            if int(m) >= 250:
                duration = float(sec) - (logs[-1]["elapsed_s"] if int(idx) else 0)
                logs.append(dict(duration_s=duration,log=rel(p), line_pair=i, direction=direction, M=int(m),
                                 noise=float(noise), davidson=float(dav), elapsed_s=float(sec),
                                 energy_eh=float(e), dw=float(dw), matched=False))

    def run(key, g, path, **kw):
        r = dict(run=key, R_A=g, electrons=14, orbitals=28, source=rel(path), **kw)
        runs.append(r)
        return r

    def stage(r, phase, m, e, n, **kw):
        st = dict(run=r["run"], R_A=r["R_A"], stage=1+sum(x["run"] == r["run"] for x in stages),
                  phase=phase, M=m, stage_energy_eh=e, sweeps_reported=n, **kw)
        stages.append(st)
        return st

    def sweep(st, i, e, dw, **kw):
        row = {k: st[k] for k in ("run", "R_A", "stage", "phase", "M")}
        prev = sweeps[-1] if sweeps and sweeps[-1]["run"] == st["run"] and sweeps[-1]["stage"] == st["stage"] else None
        row.update(sweep=i, energy_eh=e, improvement_ueh=(prev["energy_eh"]-e)*1e6 if prev else None,
                   dw=dw, variance_eh2=None, entropy_mean=None, entropy_max=None, **kw)
        sweeps.append(row)
        return row

    def replay(key, g, p, energy, source=None, **kw):
        replays.append(dict(run=key, R_A=g, source=rel(p), replay_eh=energy, recorded_eh=source,
                            delta_ueh=(energy-source)*1e6 if source is not None and energy is not None else None, **kw))

    # October's 1.50 refined ladder starts again. Only the November receipt copies stages.
    for path in sorted(OCT.glob("n2*/R*/progress.json")) + sorted(HIGH.glob("R*/progress.json")):
        d = read(path)
        short = path.parent.name
        f = path.with_name("replay.json")
        v = read(f)
        g = d["geometry_angstrom"]
        mode = "high" if HIGH in path.parents else "refined" if "refined" in rel(path) else "no"
        key = mode + "/" + short
        nat = d["stages"]["natural"]
        u = v.get("u_equivalence_fresh_check") or {}
        qat = u.get("qat_fcidump_sha256") or d["stages"]["equivalence"]["qat"]["sha256"]
        qfile = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz" / ("n2_"+short[1:]+"_14e_28o.fcidump")
        remote = str(Path(nat["fcidump"]).parent).replace("\\", "/")
        parent = None
        if mode == "high":
            parent = archives[d["source_run"]]
            src = read(ROOT / parent["source"])
            inherited = [{k: val for k, val in s.items() if k != "inherited"} for s in d["ladder"] if s["inherited"]]
            assert src["ladder"] == inherited and src["order"] == d["order"]
            assert abs(parent["endpoint_eh"] - d["source_replay_energy_eh"]) < 1e-11
        elif mode == "refined":
            parent = next(x for x in runs if x["run"] == "no/R1-50")
        sec, copy, timing = times[mode, g]
        if sec is None:
            # R1-00 lacks DONE. Use sum of recorded work instead of charging idle time.
            sec = sum(s["wall_s"] for s in d["ladder"] if not s["inherited"]) + d["stages"]["polish"]["wall_s"] + v["wall_s"] + copy
            method = "component_sum"
        else:
            method = "wrapper_interval"
        chk = remote + "/scratch"
        energy = v.get("replay_energy_eh", v.get("replay_energy"))
        assert nat["fcidump_sha256"] == v["fcidump_sha256"] == snapshot["files"][nat["fcidump"]]
        assert sorted(d["order"]) == list(range(28))
        checks = [hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() ==
                  snapshot["files"][remote+"/"+p.name] for p in (path, f)]
        if mode == "high":
            assert abs(ledger[f"{g:.2f}A"]["our_best_variational"]["energy_eh"] - energy) < 1e-10
            assert v["passed"] and abs(v["norm"]-1)<1e-8 and abs(v["s2"])<1e-5 and abs(v["n_elec_rdm1_trace"]-14)<1e-8
            assert nat["u_from_qat_sha256"] == snapshot["files"][nat["u_from_qat_npz"]]
        assert abs(d["stages"]["polish"]["energy"]-energy)<1e-8
        r = run(key, g, path, parent=parent["run"] if parent else None, mode=d.get("mode", mode),
                threads=d["threads"], status=d["status"], wall_s=sec, wall_method=method, clock_source=timing,
                copy_s=copy, canonical_s=d["stages"]["canonical"]["wall_s"] if mode=="no" else None,
                refine_s=d.get("refine_wall_s"), rss_gib=d["peak_rss_gib"], endpoint_eh=energy,
                scratch=chk, snapshot_bytes=snapshot["scratch"][chk]["logical_bytes"],
                fcidump=nat["fcidump"], sha256=v["fcidump_sha256"], qat_sha256=qat,
                qat_LF_match=hashlib.sha256(qfile.read_bytes().replace(b"\r\n",b"\n")).hexdigest()==qat,
                receipt_LF_match=all(checks), order=d["order"], rotation=nat["rotation"],
                u_npz=nat.get("u_from_qat_npz"), u_sha256=nat.get("u_from_qat_sha256"),
                live_sha256=ledger[f"{g:.2f}A"]["fcidump_sha256"])
        if mode=="high":
            audit_file = R/"audits"/f"n2_m2_{short}_independent_verify.json"
            audit = read(audit_file)
            a = audit["gate_2_3_4"]
            assert audit["all_passed"] and audit["gate_1"]["run_fcidump_sha256"] == r["sha256"]
            assert abs(a["replay_energy_eh"]-energy)<1e-10
            r.update(audit_s=audit["total_wall_s"], tensor_pass=audit["gate_1"]["passed"])
            replay(key,g,audit_file,a["replay_energy_eh"],energy,scope="audit_vs_worker",
                   M=a["bond_dim"],norm_squared=a["norm"],s2=a["s2"],number=a["n_elec_rdm1_trace"],
                   wall_s=audit["total_wall_s"],rss_gib=audit["peak_rss_gib"],sha256=r["sha256"],
                   archived_pass=audit["all_passed"],identity_pass=a["gate3_passed"],u_check=audit["gate_1"])
        else:
            rep = "refined_no" if mode=="refined" else "d2h_no"
            item = proof[f"{g:.2f}A"]
            assert item[rep+"_fcidump"]["sha256"]==r["sha256"]
            r["tensor_pass"] = item["qat_to_"+rep]["passed"]
            r["dg2"] = item["qat_to_"+rep]["max_dg2"]
        assert all(checks) and r["qat_LF_match"]
        assert r["live_sha256"] == snapshot["files"]["/home/hclau/quantum_chem/weekend_budget_sqd/inputs/hamiltonians/n2_ccpvdz/"+qfile.name]
        archives[remote] = r
        orbitals.append(dict(run=key, role="basis_input", source=rel(path), occupations=nat["occupations"], orbsym=nat["orbsym"]))
        if mode == "no":
            for m, n in [(250,10),(500,6)]:
                stage(r, "canonical", m, d["stages"]["canonical"]["e_m"+str(m)], n,
                      noise_schedule=([1e-4]*4 if m==250 else [])+[1e-5]*4+[0,0])
        for s in d["ladder"]+[d["stages"]["polish"]]:
            if s.get("inherited"):
                continue
            polish = s is d["stages"]["polish"]
            es = s.get("energies", [])
            n = s.get("sweeps", len(es))
            noise = ([0.0]*n if polish else [1e-3]*2+[1e-4]*4+[1e-5]*4+[0,0] if s["M"]==250
                     else [1e-5]*(n-3)+[1e-6,0,0])
            st = stage(r, "polish" if polish else "ladder", s["M"], s["energy"], n,
                       wall_s=s["wall_s"], rss_gib=s.get("peak_rss_gib"), noise_schedule=noise)
            if es:
                assert len(es)==len(s["discarded_weights"])==len(s["bond_dims"])==n
            for i,e in enumerate(es):
                alg = "one_site" if mode=="high" or (polish and i>0) else "two_site"
                sweep(st, i+1, e, s["discarded_weights"][i], actual_M=s["bond_dims"][i],
                      algorithm=alg, noise=noise[i], settings="driver", davidson=1e-9 if polish or i==n-1 else 1e-8)
        replay(key, g, f, energy, v.get("source_energy_eh", v.get("source_energy")), M=v["source_M"],
               norm_squared=v["norm"], s2=v.get("s2"), number=v.get("n_elec_rdm1_trace"),
               wall_s=v["wall_s"], rss_gib=v.get("peak_rss_gib"), sha256=v["fcidump_sha256"],
               scope="worker_vs_polish", identity_pass=abs(v["delta_eh"])<1e-8, archived_pass=v.get("passed"), u_check=u or None)
        if "natural_occupations" in v:
            orbitals.append(dict(run=key, role="replay_output", source=rel(f), occupations=v["natural_occupations"]))

    # Historical runs can carry a complete copy of a parent's stages.
    roots = [*R.glob("n2_*"), *R.glob("thread_calibration_*"), R / "production_fresh/n2_curve"]
    files = sorted(p for root in roots for p in root.rglob("result.json"))
    for p in files:
        d = read(p)
        if d.get("n_sites") != 28 or not d.get("instance","").startswith("n2_R_"):
            continue
        key = d["run_id"]
        assert key not in ids
        g = float(d["instance"].split("_")[-1])
        earlier = p.with_name("source_result.json")
        base = read(earlier) if earlier.exists() else {}
        n = len(base.get("forward_stages", []))
        assert d["forward_stages"][:n] == base.get("forward_stages", [])
        r = run(key, g, p, parent=base.get("run_id"), mode=d["ordering_method"], order=d["ordering_indices"],
                status=d["status"], threads=d["n_threads"], wall_s=d["wall_time_s"], wall_method="result",
                cpu_s=d["cpu_time_s"], scratch=d["scratch"], peak_disk_bytes=d.get("peak_scratch_bytes"),
                rss_gib=d["peak_rss_bytes"]/GIB if d.get("peak_rss_bytes") is not None else None,
                fcidump=d["fcidump_path"], sha256=d["fcidump_sha256"], seed=d["seed"],
                config=d["config_hash"], software=d.get("software"), checkpoint=d.get("persisted_checkpoint_path"),
                retained_eh=d.get("persisted_checkpoint_energy"), failure=d.get("failure_reason"))
        ent = p.parent / "result_analysis/bipartite_entanglement.npy"
        if d["status"]=="prepared" or (base and d["wall_time_s"]==base["wall_time_s"] and d["cpu_time_s"]==base["cpu_time_s"]):
            r.update(wall_s=None,cpu_s=None,peak_disk_bytes=None,rss_gib=None,wall_method="parent_only")
        if ent.exists():
            cuts = np.load(ent, allow_pickle=False)
            assert cuts.shape == (27,)
            r.update(entropy_max=float(cuts.max()),entropy_mean=float(cuts.mean()),entropy_file=rel(ent))
        ids[key] = r
        for s in d["forward_stages"][n:] + (d.get("reverse_stages") or []):
            st = stage(r, s["phase"], s["requested_bond_dimension"], s["energy"], s["n_sweeps_completed"],
                       wall_s=s.get("wall_time_s"), cpu_s=s.get("cpu_time_s"), peak_disk_bytes=s.get("peak_scratch_bytes"),
                       rss_gib=s["peak_rss_bytes"]/GIB if s.get("peak_rss_bytes") is not None else None,
                       final_dw=s.get("discarded_weight"))
            for j, a in enumerate(s["sweep_history"], 1):
                sweep(st, j, a["energy"], a["discarded_weight"], actual_M=a["actual_bond_dimension"],
                      raw_index=a["sweep_index"], retained_eh=a.get("retained_energy"), settings="receipt",
                      noise=a.get("requested_noise"), davidson=a.get("requested_davidson_threshold"))
        if r["failure"]=="runtime_guard_interrupted_M2500":
            path = p.parent / "interrupted_checkpoint_audit/AUDIT_REPORT.json"
            a = read(path)
            summary = read(p.with_name("FINAL_SUMMARY.json"))
            r["tree_peak_gib"] = summary["peak_process_tree_rss_gib"]
            st = stage(r,"interrupted",2500,None,summary["completed_sweeps_at_M2500"])
            for row in logs:
                if row["log"].endswith("refinement_20261001/3p00.log.gz"):
                    sweep(st,row["line_pair"],row["energy_eh"],row["dw"],noise=row["noise"],settings="log",
                          davidson=row["davidson"],log=row["log"],direction=row["direction"],block2_elapsed_s=row["elapsed_s"], solver_s=row["duration_s"])
                    row["matched"] = True
            for x in a["evaluations"]:
                replay(key,g,path,x["normalized_energy_eh"],M=x["stored_bond_dimension"],norm_squared=x["norm_squared"],
                       wall_s=x["seconds"],sha256=x["fcidump_sha256"],tag=x["mps_tag"],scope=x["scope"])
    for p in sorted(PHASE.rglob("SWEEP_001.json")):
        meta = read(p.with_name("METADATA.json"))
        if meta["n_sites"] != 28:
            continue
        folder = p.parent
        key = folder.name
        g = float(meta["instance"].split("_")[-1])
        job = read(folder/"JOB.json") if (folder/"JOB.json").exists() else {}
        info = read(folder/"FINAL_SUMMARY.json") if job else read(folder/"POLISH.json")
        r = run(key,g,p,parent=meta["run_id"],mode=meta["ordering_method"],order=meta["ordering_indices"],
                threads=job.get("threads",meta["n_threads"]),sha256=meta["fcidump_sha256"],
                wall_s=info.get("optimization_wall_seconds"),wall_method="optimization",scratch=job.get("directory"),
                retained_eh=info.get("energy_eh",info.get("best_energy_eh")),stability_pass=info.get("retained_stability_gate_pass"))
        status = read(folder.parent/(key+"_STATUS.json"))
        r.update(sampled_peak_gib=status["peak_sampled_rss_gib"], elapsed_s=status["elapsed_seconds"],
                 checkpoint=rel(folder/"SOURCE_MANIFEST.json"))
        if key=="one_site_M2500":
            r["parent"]="3p00_M2500_continuation"
        seq = sorted(folder.glob("SWEEP_[0-9]*.json"))
        st = stage(r,"followup" if job else "polish",read(p)["bond_dimension"],None,len(seq))
        for sp in seq:
            a = read(sp)
            kept = a.get("retained",{})
            dot = a.get("dot",a.get("direction_before",{}).get("dot"))
            sweep(st,a["sweep"],a["optimizer_ritz_energy_eh"],a["discarded_weight"],
                  noise=a["noise"],davidson=a.get("davidson_threshold",a.get("davidson_squared_residual_threshold")),
                  algorithm={1:"one_site",2:"two_site"}.get(dot),settings="receipt",receipt=rel(sp),
                  retained_eh=a.get("retained_energy_eh",kept.get("energy_eh")),
                  norm_squared=a.get("norm_squared",kept.get("norm_squared")),dmrg_s=a.get("dmrg_seconds"),
                  wall_s=a.get("total_sweep_seconds",a.get("seconds")),
                  working_bytes=sum(x["bytes"] for x in a["working_checkpoint"]) if a.get("working_checkpoint") else None)
    for p in sorted(PHASE.rglob("REPLAY_REPORT.json")):
        d = read(p)
        key = d["source_run_id"]
        if key in ids:
            replay(key, ids[key]["R_A"], p, d["replayed_checkpoint_energy"],d["recorded_energy"],
                   identity_pass=d["energy_match"],sha256=d["fcidump_sha256"],tag=d["mps_tag"],
                   scope=p.parent.name)
    for p in sorted(PHASE.rglob("REPLAY.json")):
        d = read(p)
        if d["n_sites"]==28:
            key = p.parent.parent.name
            replay(key,0.9 if key.startswith("0p90") else 3.,p,d["energy_eh"],M=d["stored_bond_dimension"],
                   sha256=d["fcidump_sha256"],tag=d["mps_tag"],norm_squared=d["norm_squared"],wall_s=d["seconds"])
    for p in sorted(PHASE.rglob("RETAINED_MPS_AUDIT.json")):
        d = read(p)
        replay(d["source_run_id"],d["geometry_angstrom"],p,d["replayed_checkpoint_energy_eh"],d["recorded_energy_eh"],
               identity_pass=d["energy_match"]=="PASS",sha256=d["fcidump_sha256"],number=d["one_rdm_trace"])
    for root in sorted(roots):
        for p in sorted(root.rglob("natural_occupations.json")):
            info = (read(p.with_name("ANALYSIS_SUMMARY.json")) if p.with_name("ANALYSIS_SUMMARY.json").exists()
                    else {"source_run_id": read(p.parent.parent/"result.json")["run_id"]})
            orbitals.append(dict(run=info["source_run_id"],source=rel(p),role="historical_analysis",
                                 occupations=read(p)["natural_occupations"]))
    for p in sorted(R.glob("n2_d2h_no_feasibility*/*.txt")):
        body = p.read_text()
        key = "feasibility/"+p.stem
        r = run(key,3.,p,mode="PySCF_rebuild",threads=4,status="OOM" if "killed" in body else "stage_only")
        for phase,m,n,e,t in re.findall(r"(\w+) R=3\.0 M=(\d+)(?: sweeps=(\d+))? E=([-\d.]+) t=(\d+)s",body):
            count = int(n or 8)
            stage(r,phase,int(m),float(e),count,wall_s=int(t),noise_schedule=[1e-4]*2+[1e-5]*(count-4)+[0,0])
        if r["status"]=="OOM":
            stage(r,"oom",3000,None,None)
        occ = re.search(r"NO occ \[([^\]]+)\]",body)
        if occ:
            orbitals.append(dict(run=key,role="rounded_input",source=rel(p),occupations=list(map(float,occ[1].split()))))
    curve = R/"n2_dissociation_curve.json"
    for geom, data in read(curve).items():
        r = run("summary/"+geom,float(geom),curve,mode="summary_only")
        for m,e in data["energies_per_M"].items():
            stage(r,"summary_only",int(m),e,None,final_dw=data["discarded_weights"].get(m))

    # Match full sequences within the right campaign, not rounded energies in isolation.
    grouped = defaultdict(list)
    for row in logs:
        if not row["matched"]:
            grouped[row["log"]].append(row)
    for r in runs:
        src = r["source"]
        label = next((v for v in ["corrective_campaign_20260929","refinement_20261001",
                     "followup_20261002","directional_20261005"] if v in src),src.split("/")[1])
        rows = [s for s in sweeps if s["run"]==r["run"] and s["phase"]!="interrupted"]
        while rows:
            options = []
            for log, obs in grouped.items():
                if label not in log or ("followup" in label and r["run"]+".log.gz" not in log):
                    continue
                for start, first in enumerate(obs):
                    if first["matched"] or first["M"]!=rows[0]["M"] or abs(first["energy_eh"]-rows[0]["energy_eh"])>6e-11:
                        continue
                    seq = obs[start:start+len(rows)]
                    if all(x["M"]==y["M"] and abs(x["energy_eh"]-y["energy_eh"])<6e-11
                           and not y["matched"] for x,y in zip(rows,seq)):
                        options.append(seq)
            if len(options)!=1:
                break
            seq = options[0]
            for s, row in zip(rows,seq):
                s.update(log=row["log"],direction=row["direction"],block2_elapsed_s=row["elapsed_s"], solver_s=row["duration_s"])
                row["matched"] = True
            rows = rows[len(seq):]
    for s in sweeps:
        if "algorithm" not in s:
            s["algorithm"] = "two_site_inferred"
        s["dw_fit_candidate"] = (s.get("algorithm")=="two_site" and s.get("noise")==0 and
                                 s["phase"]=="ladder" and s["dw"] is not None and s["dw"]>1e-12)
    return dict(runs=runs, stages=stages, sweeps=sweeps, replays=replays, occupations=orbitals, log_pairs=logs)


def inventory():
    paths = [R/"project_state/CANONICAL_STATUS.json",ROOT/"chemistry/validate/dmrg.py",
             R/"audits/verify_n2_m2_r200.py",*ROOT.glob("scripts/product_space_sci/n2*.py"),OUT/"server.json",*R.glob("audits/n2_m2*"),
             *ROOT.glob("scripts/server/n2*.py"), ROOT/"scripts/n2_swarm/n2_high_m_campaign.py"]
    for root in [*R.glob("n2_*"),*R.glob("thread_calibration_*"),R/"production_fresh/n2_curve",
                 R/"reviews/20261006",*OCT.glob("n2*"),ROOT/"benchmarks/hamiltonians/qat_n2_ccpvdz"]:
        paths += [root] if root.is_file() else list(root.rglob("*"))
    return [dict(source=rel(p),bytes=p.stat().st_size,sha256=digest(p)) for p in sorted(set(paths),key=rel)
            if p.is_file() and "__pycache__" not in p.parts and not (p.suffix==".log" and (OCT in p.parents or "corrective_campaign_20260929" in p.parts))]


if __name__ == "__main__":
    data = extract()
    data["inventory"] = inventory()
    for name, rows in data.items():
        write(name, rows)
        print(name, len(rows))
    print("unmatched logs",Counter(x["log"] for x in data["log_pairs"] if not x["matched"]))
