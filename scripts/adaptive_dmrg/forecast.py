"""Offline development experiment. Never import a solver or submit a job."""
from collections import defaultdict
from itertools import combinations
from math import erf, sqrt

import numpy as np

from analyze import TOL, compare
from build import extract, write

CAPS = (500, 1000, 2000, 3000)
FEATURES = ("dw", "gain_ueh", "tail_ueh", "stage_s", "rss_gib")
TARGETS = ("sweep_gap_ueh", "replay_gap_ueh", "remaining_h", "peak_gib", "first_cap")
MODELS = ("median", "ols", "ridge", "gp", "forest", "boost", "q50")


def prefix(stages, sweeps, cap):
    """Whitelist only NO ladder observations that already exist at this point."""
    history = [x for x in stages if x["phase"]=="ladder" and x["M"]<=cap]
    current = [x for x in sweeps if x["phase"]=="ladder" and x["M"]==cap]
    last = history[-1]
    if last["M"] != cap or len(current) != last["sweeps_reported"]:
        raise ValueError("Incomplete prefix")
    if current[-1]["noise"] or current[-1]["algorithm"] != "two_site":
        raise ValueError("Expected a zero-noise two-site observation")
    return dict(dw=current[-1]["dw"], gain_ueh=1e6*(history[-2]["stage_energy_eh"]-last["stage_energy_eh"]),
                tail_ueh=abs(current[-1]["improvement_ueh"]),stage_s=last["wall_s"],rss_gib=last["rss_gib"])


def examples(data):
    endpoints, cases, _ = compare(data)
    runs = {r["run"]:r for r in data["runs"]}
    xrows, labels = [], []
    for point in endpoints:
        name = point["source"]
        if not name.startswith("no/"):
            continue
        g = point["R_A"]
        stages = [s for s in data["stages"] if s["run"]==name]
        sweeps = [s for s in data["sweeps"] if s["run"]==name]
        replay = next(r for r in data["replays"] if r["run"]==name)
        first = next(r for r in cases if r["R_A"]==g and r["policy"]=="B7" and r["tol_ueh"]==5)
        chosen = next(r for r in data["replays"] if r["run"]==first["selected"])
        for cap in CAPS:
            xy = dict(R_A=g,prefix_M=cap)
            xrows.append(dict(**xy,**prefix(stages,sweeps,cap)))
            end = next(s for s in stages if s["phase"]=="ladder" and s["M"]==cap)
            # Use only later timed stages, source replay, and complete subsequent jobs.
            future = sum(s["wall_s"] for s in stages if s["stage"]>end["stage"])
            future += replay["wall_s"] + runs[point["reference"]]["audit_s"]
            if first["selected"] != name:
                if g==1.5:
                    future += runs["refined/R1-50"]["wall_s"]
                if first["selected"]==point["reference"]:
                    future += runs[point["reference"]]["wall_s"]
            labels.append(dict(**xy,sweep_gap_ueh=(end["stage_energy_eh"]-point["reference_eh"])*1e6,
                               replay_gap_ueh=point["delta_ueh"],remaining_h=future/3600,
                               peak_gib=first["peak_after"],first_cap=chosen["M"],
                               selected=first["selected"],tensor_pass=point["tensor_pass"]))
    return xrows, labels


def tree(x,y,z,depth,rng=None):
    """One scalar CART prediction. Random feature subsampling for forest trees."""
    if depth==0 or len(y)<3 or np.ptp(y)==0:
        return y.mean()
    cols = range(x.shape[1]) if rng is None else rng.choice(x.shape[1],2,replace=False)
    best, split = float("inf"), None
    for j in cols:
        order = x[:,j].argsort()
        a, b = x[order,j], y[order]
        # Minimize SSE by maximizing the squared sum divided by size on each side.
        sums = b.cumsum()
        k = np.arange(1,len(b))
        score = -sums[:-1]**2/k - (sums[-1]-sums[:-1])**2/(len(b)-k)
        score[a[:-1]==a[1:]] = np.inf
        i = score.argmin()
        if score[i]<best:
            best, split = score[i], (j,(a[i]+a[i+1])/2)
    if split is None:
        return y.mean()
    j, threshold = split
    mask = (x[:,j]<=threshold)==(z[j]<=threshold)
    return tree(x[mask],y[mask],z,depth-1,rng)


def ensemble(x,y,z,rng):
    samples = [rng.integers(0,len(y),len(y)) for _ in range(64)]
    forest = np.mean([tree(x[i],y[i],z,2,rng) for i in samples])
    pred = np.full(len(y)+1,y.mean())
    for _ in range(12):
        residual = y-pred[:-1]
        pred += .1*np.array([tree(x,residual,row,1) for row in [*x,z]])
    return forest,pred[-1]


def quantiles(x,y,z):
    """Fit an affine quantile regression on a single diagnostic by vertex search."""
    candidates = [(0.,v) for v in y]
    for i,j in combinations(range(len(x)),2):
        if abs(x[i]-x[j])>1e-10:
            slope = (y[i]-y[j])/(x[i]-x[j])
            candidates.append((slope,y[i]-slope*x[i]))
    a,b = np.array(candidates).T
    residual = y[None,:]-a[:,None]*x[None,:]-b[:,None]
    values = []
    for q in (.1,.5,.9):
        loss = np.maximum(q*residual,(q-1)*residual).sum(axis=1)
        opt = np.isclose(loss,loss.min(),atol=1e-10,rtol=0)
        values.append(float(np.median((a*z+b)[opt])))
    return np.array(values)


def predict(x,y,z,axis,seed):
    """One training fold. Inputs and targets must be positive on this archive."""
    if np.any(x<=0) or np.any(z<=0) or np.any(y<=0):
        raise ValueError("Log models require positive observations")
    x,y,z = np.log(x),np.log(y),np.log(z)
    scale = x.std(axis=0)
    scale[scale==0]=1.
    z = (z-x.mean(0))/scale
    x = (x-x.mean(0))/scale
    mean = y.mean()
    ols = mean+z@np.linalg.lstsq(x,y-mean,rcond=None)[0]
    ridge = mean+z@np.linalg.solve(x.T@x+np.eye(x.shape[1]),x.T@(y-mean))
    # RBF kernel, fixed length two in standardized space. Include observation noise.
    kernel = np.exp(-np.square(x[:,None,:]-x[None,:,:]).sum(2)/8)
    cov = kernel+.25*np.eye(len(y))
    k = np.exp(-np.square(x-z).sum(1)/8)
    weights = np.linalg.solve(cov,k)
    gp = mean+weights@(y-mean)
    sigma = max(float(y.std()),1e-9)*sqrt(max(1.25-k@weights,0.))
    rf,gb = ensemble(x,y,z,np.random.default_rng(seed))
    q = quantiles(x[:,axis],y,z[axis])
    values = np.exp([np.median(y),ols,ridge,gp,rf,gb,q[1]])
    return dict(zip(MODELS,map(float,values))),np.exp(q),float(gp),float(sigma)


def evaluate(features,labels):
    answers,probabilities = [],[]
    assert [(r["R_A"],r["prefix_M"]) for r in features]==[(r["R_A"],r["prefix_M"]) for r in labels]
    for cap in CAPS:
        indices = [i for i,f in enumerate(features) if f["prefix_M"]==cap]
        assert len(indices)==len({features[i]["R_A"] for i in indices})==9
        for i in indices:
            g = features[i]["R_A"]
            train = [j for j in indices if features[j]["R_A"]!=g]
            vector = lambda j: [features[j][k] for k in FEATURES]
            x,z = np.array([vector(j) for j in train]),np.array(vector(i))
            for n,target in enumerate(TARGETS):
                y = np.array([labels[j][target] for j in train],float)
                axis = {"remaining_h":3,"peak_gib":4}.get(target,0)
                values,q,mu,sd = predict(x,y,z,axis,20261215+i*10+n)
                actual = labels[i][target]
                answers.append(dict(R_A=g,prefix_M=cap,target=target,actual=actual,**values,
                                    q10=q[0],q90=q[2],crossing=bool(np.any(np.diff(q)<0)),
                                    gp_log_sd=sd,gp_upper95=np.exp(mu+1.644853627*sd)))
                if target=="replay_gap_ueh":
                    for t in TOL:
                        prob = .5*(1+erf((np.log(t)-mu)/(sd*sqrt(2))))
                        probabilities.append(dict(R_A=g,prefix_M=cap,tol_ueh=t,met=actual<=t,
                                                  base_rate=float(np.mean(y<=t)),gp_probability=prob,
                                                  tensor_pass=labels[i]["tensor_pass"],
                                                  gp_screen=prob>=.95 and labels[i]["tensor_pass"]))
    return answers,probabilities


def summarize(answers,probs):
    by_target, by_tolerance = defaultdict(list),defaultdict(list)
    for a in answers:
        by_target[a["prefix_M"],a["target"]].append(a)
    for a in probs:
        by_tolerance[a["prefix_M"],a["tol_ueh"]].append(a)
    errors, calibration = [],[]
    for (cap,target),rows in by_target.items():
        row = dict(prefix_M=cap,target=target)
        for model in MODELS:
            err = [abs(r[model]-r["actual"]) for r in rows]
            row[model+"_mae"]=float(np.mean(err))
            row[model+"_worst"]=max(err)
        errors.append(dict(**row,q_crossings=sum(r["crossing"] for r in rows),
                           q_covered=sum(r["q10"]<=r["actual"]<=r["q90"] and not r["crossing"] for r in rows),
                           gp_upper_misses=sum(int(r["gp_upper95"]<r["actual"]) for r in rows)))
    for (cap,t),rows in by_tolerance.items():
        score = lambda key: float(np.mean([(r["met"]-r[key])**2 for r in rows]))
        screened = [r for r in rows if r["gp_screen"]]
        calibration.append(dict(prefix_M=cap,tol_ueh=t,met=sum(r["met"] for r in rows),
                                base_brier=score("base_rate"),gp_brier=score("gp_probability"),
                                screened=len(screened),false_screen=sum(not r["met"] for r in screened)))
    return errors,calibration


if __name__=="__main__":
    x,y=examples(extract())
    pred,prob=evaluate(x,y)
    err,cal=summarize(pred,prob)
    for name,rows in [("prefix_inputs",x),("prefix_labels",y),("prefix_predictions",pred),
                      ("prefix_probabilities",prob),("prefix_errors",err),("prefix_calibration",cal)]:
        write(name,rows)
        print(name,len(rows))
