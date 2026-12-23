"""Compile and verify a lower-overhead encoding of the previous m=3 N2 experiment."""
import itertools
import json
import math
from pathlib import Path

import numpy as np
from pytket import Circuit

from quote_tracks_bc_helios1sc import (
    add_422_encode_block, add_pauli_exp, build_422_code, build_n2_4q_core,
    build_track_c_circuits, min_weight_422_rep, pytket_to_clean_qir_bitcode,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/helios1_pathways_n2_followup"


def parity_rotation(c, label, theta):
    """Accumulate parity onto two sites, then rotate with a native ZZPhase."""
    active = [i for i,p in enumerate(label) if p != "I"]
    if len(active) < 3:
        add_pauli_exp(c,label,theta)
        return
    for i in active:
        if label[i]=="X":
            c.H(i)
        if label[i]=="Y":
            c.Sdg(i).H(i)
    gates = list(zip(active[:-2], active[1:-1]))
    for i,j in gates:
        c.CX(i,j)
    c.ZZPhase(2*theta/math.pi,active[-2],active[-1])
    for i,j in reversed(gates):
        c.CX(i,j)
    for i in active:
        if label[i]=="X":
            c.H(i)
        if label[i]=="Y":
            c.H(i).S(i)


def optimized(core, V, params):
    c = Circuit(8,8)
    add_422_encode_block(c,0,1,0)
    add_422_encode_block(c,4,1,0)
    reps = {}
    def mapped(label):
        for pair in (label[:2],label[2:]):
            if pair not in reps:
                reps[pair] = min_weight_422_rep(V,pair)
        a,b = reps[label[:2]],reps[label[2:]]
        return a[0]+b[0], a[1]*b[1]
    a,b = params
    ops = [("YXII",a),("IIYX",a),("IYXI",b),("YIIX",-b)]
    layer = [(p,.35*v) for p,v in core["pauli_terms"].items() if p!="IIII" and abs(v)>.05]
    ops += layer*3
    for is_z, block in itertools.groupby(ops, key=lambda p: set(p[0]) <= {"I","Z"}):
        group=list(block)
        if is_z and sum(p[:2]!="II" and p[2:]!="II" for p,_ in group)>=2:
            # On the code, Z(first logical)=Z0 Z2, Z(second)=Z0 Z1.
            # Compute all four Z parities once for a commuting diagonal run.
            gates = [(0,2),(0,1),(4,6),(4,5)]
            for i,j in gates:
                c.CX(i,j)
            for p,ang in group:
                label=["I"]*8
                for i,q in enumerate([2,1,6,5]):
                    label[q]=p[i]
                add_pauli_exp(c,"".join(label),ang)
            for i,j in reversed(gates):
                c.CX(i,j)
        else:
            for p,ang in group:
                label,sign=mapped(p)
                parity_rotation(c,label,ang*sign)
    return c


def before_measurement(c):
    unitary = Circuit(c.n_qubits)
    for cmd in c.get_commands():
        if cmd.op.type.name != "Measure":
            unitary.add_gate(cmd.op,cmd.args)
    return unitary.get_statevector()


def main():
    OUT.mkdir(exist_ok=True)
    prior=json.loads((ROOT/"results/hardware_bundle_a_helios1/bundle_a_submitted_jobs.json").read_text())
    core=build_n2_4q_core([5,7,6,8],0b1010)
    assert core["fcidump_sha256"]==prior["track_c_n2_core"]["fcidump_sha256"]
    V,*_=build_422_code()
    params=prior["track_c_n2_core"]["ansatz_params"]
    encoded=optimized(core,V,params)
    jobs={}
    for basis in ("Z","X","Y"):
        physical,old,meta=build_track_c_circuits(core,V,params,3,basis=basis)
        new=encoded.copy()
        for q in range(8):
            if basis=="Y":
                new.Sdg(q)
            if basis!="Z":
                new.H(q)
        new.measure_all()
        fidelity=abs(np.vdot(before_measurement(old),before_measurement(new)))**2
        assert abs(1-fidelity)<1e-10
        shallow,_,shallow_meta=build_track_c_circuits(core,V,params,0,basis=basis)
        for arm,c,info,shots in [("physical",physical,meta,2400),("encoded",new,meta,2400),
                                  ("shallow",shallow,shallow_meta,4000)]:
            name="n2_"+arm+"_"+basis
            bc,_,stats=pytket_to_clean_qir_bitcode(c,name=name)
            if arm=="encoded":
                assert stats["n_2qb_gates"]<100
            (OUT/(name+".bc")).write_bytes(bc)
            jobs[name]=dict(shots=shots,stats=stats,ideal_energy_eh=info["ideal_energy_eh"],
                            basis=basis,arm=arm)
    forecast=math.hypot(8.831,9.789)*math.sqrt(500/2400)
    result=dict(fcidump_sha256=core["fcidump_sha256"],model="four frontier orbitals, seniority zero, two pairs",
                e_exact=core["e_fci_eh"],pauli_terms=core["pauli_terms"],m3_contrast_se_forecast_meh=forecast,
                shallow_direct_se_forecast_meh=6.295*math.sqrt(500/4000),
                matched_estimator="archived X/Y cross-term symmetry estimator; physical direct-Y also reported",
                jobs=jobs)
    (OUT/"n2_design.json").write_text(json.dumps(result,indent=2))
    print([(k,v["stats"]["n_2qb_gates"],v["shots"]) for k,v in jobs.items()],forecast)

if __name__=="__main__":
    main()
