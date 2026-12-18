"""Retrospective endpoint comparisons. This never starts DMRG."""
from collections import defaultdict
import numpy as np
from build import extract, write

TOL = (1, 5, 10, 50, 100, 1000)


def features(rows, energy):
    """Only information through the October independent replay."""
    tail = [s for s in rows if s["phase"]=="polish"]
    latest = {s["M"]:s for s in rows if s["dw_fit_candidate"] and s["M"]>=1000}
    points = list(latest.values())
    estimates = []
    for count in (2,3,4):
        x = [p["dw"]*1e6 for p in points[-count:]]
        y = [(p["energy_eh"]-energy)*1e6 for p in points[-count:]]
        if len(x)!=count or not all(a>b for a,b in zip(x,x[1:])):
            return None
        slope, intercept = np.polyfit(x,y,1)
        if slope<=0 or intercept>=0:
            return None
        estimates.append(float(-intercept))
    last = points[-1]
    return dict(source_M=last["M"], last_dw=last["dw"], last_change=abs(tail[-1]["improvement_ueh"]),
                shift=(energy-last["energy_eh"])*1e6,
                switch=(tail[1]["energy_eh"]-tail[0]["energy_eh"])*1e6,
                dw2=estimates[0], dw3=estimates[1], dw4=estimates[2],
                fit_range=max(estimates)-min(estimates), fit_upper=max(estimates))


def decide(policy, f, t):
    if policy=="B0" or f is None:
        return False
    if policy=="B1":
        return f["last_dw"]<=1e-7
    if policy=="B2":
        return f["last_change"]<=0.1
    if policy=="B4":
        return f["fit_upper"]<=t
    if policy=="B6":
        return f["fit_upper"]+abs(f["shift"])+2*f["last_change"]<=t
    raise ValueError(policy)


def compare(data):
    runs = {r["run"]:r for r in data["runs"]}
    sw = defaultdict(list)
    for s in data["sweeps"]:
        sw[s["run"]].append(s)
    paths, points, cases, summary = [], [], [], []
    for key, ref in runs.items():
        if not key.startswith("high/"):
            continue
        branch = [ref]
        while branch[0]["parent"]:
            branch.insert(0,runs[branch[0]["parent"]])
        series = []
        final = ref["endpoint_eh"]
        for r in branch[:-1]:
            src = r["run"]
            f = features(sw[src],r["endpoint_eh"])
            if f is None:
                raise ValueError(f"Inspect non-monotone DW or invalid regression for {src}")
            diff = (r["endpoint_eh"]-final)*1e6
            e = {}
            for s in sw[key]:
                if s["phase"]=="ladder":
                    e[s["M"]] = (s["energy_eh"]-final)*1e6
            points.append(dict(R_A=r["R_A"],source=src,tensor_pass=r["tensor_pass"],reference=key,source_eh=r["endpoint_eh"],
                               reference_eh=final,delta_ueh=diff,**f,
                               high_5000_gap=e.get(5000),high_6000_gap=e.get(6000),
                               high_final_M=max(e),high_wall_h=ref["wall_s"]/3600,
                               through_source_h=sum(x["wall_s"] for x in branch[:branch.index(r)+1])/3600,
                               audit_h=ref["audit_s"]/3600,
                               prefix_peak_gib=max(x["rss_gib"] for x in branch[:branch.index(r)+1]),
                               high_peak_gib=ref["rss_gib"],high_scratch_gib=ref["snapshot_bytes"]/2**30))
            occ = next(x["occupations"] for x in data["occupations"]
                       if x["role"]=="replay_output" and x["run"]==key)
            points[-1]["final_occ_index"] = sum(n*(2-n) for n in occ)
            series.append((r,f,diff))
        paths.append((branch,series))
    for t in TOL:
        for policy in ("B0","B1","B2","B4","B6","B7","B7_relaxed"):
            group = []
            for branch,series in paths:
                cut = len(series)
                error = 0.
                for i,(r,f,gap) in enumerate(series):
                    if not r["tensor_pass"] and policy!="B7_relaxed":
                        continue
                    if (abs(gap)<=t if policy.startswith("B7") else decide(policy,f,t)):
                        cut,error = i,gap
                        break
                omit = branch[cut+1:]
                group.append(dict(tol_ueh=t,policy=policy,R_A=branch[0]["R_A"],selected=branch[cut]["run"],
                                  early=bool(omit),delta_ueh=error,miss=abs(error)>t,
                                  total_h=(sum(r["wall_s"] for r in branch)+branch[-1]["audit_s"])/3600,
                                  omitted_h=sum(r["wall_s"] for r in omit)/3600,
                                  omitted_thread_h=sum(r["wall_s"]*r["threads"] for r in omit)/3600,
                                  peak_before=max(r["rss_gib"] for r in branch),
                                  peak_after=max(r["rss_gib"] for r in branch[:cut+1])))
            cases.extend(group)
            errors = [a["delta_ueh"] for a in group]
            n = sum(a["early"] for a in group)
            misses = sum(a["miss"] for a in group)
            total = sum(a["total_h"] for a in group)
            omitted = sum(a["omitted_h"] for a in group)
            leave_one = [(omitted-a["omitted_h"])/(total-a["total_h"])*100 for a in group]
            summary.append(dict(tol_ueh=t,policy=policy,early=n,misses=misses,miss_fraction=misses/len(group),
                                false_per_stop=misses/n if n else None,mae_ueh=float(np.mean(np.abs(errors))),
                                worst_ueh=max(map(abs,errors)),npe_ueh=max(errors)-min(errors),
                                total_h=total,omitted_h=omitted,omitted_pct=100*omitted/total,
                                omit_one_min_pct=min(leave_one),omit_one_max_pct=max(leave_one),
                                omitted_thread_h=sum(a["omitted_thread_h"] for a in group),
                                max_rss_drop_gib=max(a["peak_before"] for a in group)-max(a["peak_after"] for a in group)))
    return points,cases,summary


def exploratory(points):
    """Leave out all records from one geometry. No training on the second 1.50 endpoint."""
    rows = [a for a in points if a["source"].startswith("no/")]
    out = []
    for keys in [(),("last_change",),("last_dw",),("last_dw","last_change","shift")]:
        for test in rows:
            train = [a for a in rows if a["R_A"]!=test["R_A"]]
            y = np.log([a["delta_ueh"] for a in train])
            pred = y.mean()
            if keys:
                def vector(row):
                    return np.log([abs(row[k]) for k in keys])
                x = np.stack([vector(a) for a in train])
                mean, scale = x.mean(0), x.std(0)
                z = (x-mean)/scale
                beta = np.linalg.solve(z.T@z+np.eye(len(keys)),z.T@(y-y.mean()))
                pred += ((vector(test)-mean)/scale) @ beta
            out.append(dict(R_A=test["R_A"],features="+".join(keys) or "constant",
                            actual_ueh=test["delta_ueh"],prediction_ueh=float(np.exp(pred))))
    return out


if __name__=="__main__":
    points,cases,summary = compare(extract())
    write("endpoints",points)
    write("paired",cases)
    write("policies",summary)
    write("logo",exploratory(points))
    for p in points:
        print(p["source"],*(round(p[k],4) for k in ("delta_ueh","shift","switch","dw2","dw3","dw4")))
    for a in summary:
        print(*(round(a[k],3) if isinstance(a[k],float) else a[k] for k in
                ("tol_ueh","policy","early","misses","worst_ueh","npe_ueh","omitted_h","omitted_pct")))
