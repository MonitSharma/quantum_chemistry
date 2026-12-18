"""Read-only decision logic and offline scoring. No file or job operations in decide()."""
from dataclasses import dataclass
from math import isfinite
from collections import defaultdict
from build import extract, write
from analyze import compare
from forecast import examples, evaluate


@dataclass(frozen=True)
class State:
    # None means unavailable. Stability is measured at fixed M and representation.
    integrity_pass: bool | None = None
    sector_pass: bool | None = None
    resources_ok: bool | None = None
    noise_free: bool = False
    tail_changes_ueh: tuple = ()
    two_site_dw: float | None = None
    next_cap_available: bool = False
    representation_checked: bool = False
    calibrated_upper_ueh: float | None = None
    calibrated_for_domain: bool = False
    polished: bool = False
    replay_pass: bool | None = None


def decide(state, tolerance, *, dw_target=1e-7, plateau=0.1):
    """Proposed conservative policy. All thresholds are development settings."""
    if not all(isfinite(v) and v>0 for v in (tolerance,dw_target,plateau)):
        raise ValueError("Thresholds must be positive and finite")
    if state.integrity_pass is not True or state.sector_pass is not True or state.replay_pass is False:
        return "diagnose"
    if state.resources_ok is not True:
        return "hold"
    if not state.noise_free or len(state.tail_changes_ueh)<2:
        return "continue"
    changes=state.tail_changes_ueh[-2:]
    if not all(isfinite(d) for d in changes):
        return "diagnose"
    if max(map(abs,changes))>plateau:
        return "extra_sweeps"
    dw=state.two_site_dw
    if dw is None or not isfinite(dw) or not 0<=dw<=1:
        return "diagnose"
    if dw>dw_target:
        return "increase_M" if state.next_cap_available else "diagnose"
    if not state.representation_checked:
        return "diagnose"
    upper=state.calibrated_upper_ueh
    if not state.calibrated_for_domain or upper is None or not isfinite(upper) or not 0<=upper<=tolerance:
        return "conventional_fallback"
    if not state.polished:
        return "polish"
    if state.replay_pass is None:
        return "validate"
    return "stop" if state.replay_pass is True else "diagnose"


def score_screens(data,probabilities):
    """Hypothetical GP screen. It lacks the calibration required by decide()."""
    points,paired,_ = compare(data)
    original = {p["R_A"]:p for p in points if p["source"].startswith("no/")}
    base = {c["R_A"]:c for c in paired if c["policy"]=="B0"}
    by_arm = defaultdict(list)
    rows = []
    for p in probabilities:
        g=p["R_A"]
        arm=(p["prefix_M"],p["tol_ueh"])
        yes=p["gp_screen"]
        pt=original[g]
        gap=pt["delta_ueh"] if yes else 0.
        # Each prefix is a separate policy, evaluated once per geometry.
        total=base[g]["total_h"]
        cost=pt["through_source_h"]+pt["audit_h"] if yes else total
        row=dict(**p,selected=pt["source"] if yes else pt["reference"],cost_h=cost,
                 omitted_h=total-cost,delta_ueh=gap,miss=abs(gap)>p["tol_ueh"])
        rows.append(row)
        by_arm[arm].append(row)
    summary=[]
    for (cap,t),cases in by_arm.items():
        assert len(cases)==len({x["R_A"] for x in cases})==9
        stops=sum(x["gp_screen"] for x in cases)
        misses=sum(x["miss"] for x in cases)
        omitted=sum(x["omitted_h"] for x in cases)
        diffs=[x["delta_ueh"] for x in cases]
        summary.append(dict(prefix_M=cap,tol_ueh=t,early=stops,misses=misses,
                            miss_rate=misses/9,false_per_stop=misses/stops if stops else None,
                            worst_ueh=max(map(abs,diffs)),npe_ueh=max(diffs)-min(diffs),
                            omitted_h=omitted,omitted_pct=100*omitted/sum(x["total_h"] for x in base.values())))
    return rows,summary


if __name__=="__main__":
    data=extract()
    _,prob=evaluate(*examples(data))
    pairs,summary=score_screens(data,prob)
    write("screen_pairs",pairs)
    write("screen_policies",summary)
    print(len(pairs),"paired cases and",len(summary),"policies")
