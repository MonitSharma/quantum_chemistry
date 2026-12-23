"""Build and price molecular dynamics pilot circuits on Helios-1SC only."""
import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT / "scripts/hardware"))
from quote_tracks_bc_helios1sc import (
    build_quench_trotter_circuit, pytket_to_clean_qir_bitcode, verify_heisenberg_3zz_identity,
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def cubane():
    ref = read(ROOT / "results/track_b_spin_dynamics/exact_20q_quench_reference.json")
    design = read(ROOT / "results/helios1_pathways_n2_followup/fe_design.json")
    verify_heisenberg_3zz_identity()
    for name, previous in design["jobs"].items():
        group = next(g for g in design["groups"] if g["fe_pair"] == previous["pair"])
        edges = ref["compressed_24_edges"] + group["extra"]
        replay = build_quench_trotter_circuit(ref["quench_init_bits"], edges, 4, 4)
        assert pytket_to_clean_qir_bitcode(replay, name)[2]["qir_sha256"] == previous["stats"]["qir_sha256"]
        circ = build_quench_trotter_circuit(ref["quench_init_bits"], edges, 2.5, 3)
        yield name + "_t25", circ, 550, {"time": 2.5, "steps": 3, "pair": group["fe_pair"],
                                        "predicted_Fe3": group["heldout_t2p5_fe_sz"][2]}


def nitrogen(align_equilibrium=False):
    import numpy as np
    from pytket import Circuit
    from scipy.linalg import expm
    from scipy.optimize import minimize_scalar
    from n2_core_logical_422_qpe import build_n2_4q_core, read_fcidump_numpy
    from quote_tracks_bc_helios1sc import add_pauli_exp

    # Prepare two real, number-conserving bonding/antibonding pair rotations.
    def prepare(theta):
        circ = Circuit(4)
        for bond, anti in [(0, 1), (2, 3)]:
            circ.Ry(2 * theta / math.pi, anti).X(bond).CX(anti, bond)
        return circ

    mask = np.array([((s >> 2) & 1) + (s & 1) for s in range(16)], dtype=float)
    for geom in (["1-10"] if align_equilibrium else ["1-10", "2-00"]):
        path = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{geom}_14e_28o.fcidump"
        order = [5, 7, 6, 8]
        if align_equilibrium:
            _, _, _, _, eri, _ = read_fcidump_numpy(path)
            if eri[5,8,5,8] + eri[6,7,6,7] > eri[5,7,5,7] + eri[6,8,6,8]:
                order = [5, 8, 6, 7]
        core = build_n2_4q_core(order, 0b1010, path)
        h = core["H4"]
        def energy(theta):
            psi = prepare(theta).get_statevector()
            return np.vdot(psi, h @ psi).real
        theta = float(minimize_scalar(energy, bounds=(-math.pi/2, 0), method="bounded").x)
        for t, steps in [(0.75, 2), (1.5, 4)]:
            for sign in [1, -1]:
                circ = prepare(theta)
                for bond in (0, 2):
                    circ.Rz(sign * 0.25, bond)
                exact = expm(-1j * t * h) @ circ.get_statevector()
                # Keep each XX+YY exchange adjacent so every finished exchange conserves pairs.
                terms = sorted(((p,c) for p,c in core["pauli_terms"].items() if p != "IIII"),
                               key=lambda term: (int("Z" not in term[0]), term[0].replace("Y","X")))
                # Symmetric product formula for the entire four-orbital Hamiltonian.
                for _ in range(steps):
                    for p, c in terms + terms[::-1]:
                        add_pauli_exp(circ, p, c * t / (2 * steps))
                prob = abs(circ.get_statevector()) ** 2
                assert sum(p for s,p in enumerate(prob) if s.bit_count() != 2) < 1e-10
                avg = float(prob @ mask)
                ideal = float(abs(exact) ** 2 @ mask)
                circ.measure_all()
                spec = dict(geometry=geom, orbital_order=order, phase_radians=sign*math.pi/4,
                            time_au=t, steps=steps, theta=theta, fcidump_sha256=core["fcidump_sha256"],
                            exact_antibonding_pairs=ideal, compiled_antibonding_pairs=avg,
                            ideal_shot_se=float(np.sqrt((prob @ mask**2 - avg**2)/1000)))
                prefix = "n2_pair" if align_equilibrium else "n2"
                yield f"{prefix}_{geom.replace('-','p')}_{steps}_{'pos' if sign>0 else 'neg'}", circ, 1000, spec


def diiron():
    import numpy as np
    from pytket.qasm import circuit_from_qasm_str
    from run_track_a_helios1 import (
        append_zero_ancilla_pair_interference_quadrature, verify_unitary_identity_both_quadratures,
    )

    verify_unitary_identity_both_quadratures()
    path = ROOT / "results/fe2s2_swarm/m2_calib_40q_spinfree/circuit_40q_rzz.qasm"
    base = circuit_from_qasm_str(path.read_text(), maxwidth=128)
    active = [*range(10,20), *range(30,40)]
    state = np.zeros(1 << 20, dtype=complex)
    state[0] = 1
    for cmd in base.get_commands():
        if cmd.op.type.name == "Measure":
            continue
        qs = [q.index[0] for q in cmd.qubits]
        if any(q not in active for q in qs):
            assert len(qs) == 1 and cmd.op.type.name == "X"
            continue
        unitary = cmd.op.get_unitary()
        axes = [active.index(q) for q in qs]
        view = np.moveaxis(state.reshape([2]*20), axes, range(len(axes)))
        if len(qs) == 1:
            zero, one = view[0].copy(), view[1].copy()
            view[0] = unitary[0,0]*zero + unitary[0,1]*one
            view[1] = unitary[1,0]*zero + unitary[1,1]*one
        else:
            assert len(qs) == 2 and cmd.op.type.name == "ZZPhase"
            view *= np.diag(unitary).reshape(2,2,*([1]*18))
    hf = int("11111000001111100000", 2)
    rows = []
    for i in range(10,15):
        for a in range(15,20):
            det = hf
            for q in (i, i+20, a, a+20):
                det ^= 1 << (19 - active.index(q))
            z = 2 * np.conj(state[hf]) * state[det]
            rows.append((i, a, float(z.real), float(z.imag)))
    anchor = next(row for row in rows if row[:2] == (14,15))
    assert abs(anchor[3] - 0.16278) < 1e-4
    choices = [max(rows, key=lambda r:r[3]), min(rows, key=lambda r:r[3]),
               min(rows, key=lambda r:abs(complex(r[2],r[3])))]
    assert len({r[:2] for r in choices}) == 3
    for i,a,re,im in choices:
        for quad, value in [("re",re),("im",im)]:
            circ, _ = append_zero_ancilla_pair_interference_quadrature(base,i,i,a,a,quad)
            yield f"fe2_{i}_{a}_{quad}", circ, 500, dict(occupied=i, virtual=a, quadrature=quad,
                                                        ideal_cross_term=value)


def quote(group, circuits):
    import qnexus as qnx
    from qnexus.exceptions import ZeroMatches
    project = qnx.projects.get(name="qchem-bundle-a-helios1")
    config = qnx.models.HeliosConfig(system_name="Helios-1SC")
    path = OUT / (group + "_sc.json")
    ledger = read(path) if path.exists() else {}
    for name, circuit, shots, spec in circuits:
        bc, _, stats = pytket_to_clean_qir_bitcode(circuit, name)
        assert stats["qir_sha256"] == hashlib.sha256(bc).hexdigest()
        tag = f"md_sc_{name}_{shots}_{stats['qir_sha256'][:12]}"
        entry = ledger.setdefault(name, dict(system="Helios-1SC", shots=shots, stats=stats, design=spec))
        assert entry["stats"] == stats and entry["shots"] == shots and entry["design"] == spec
        if "job_id" in entry:
            continue
        try:
            job = qnx.jobs.get(name=tag, project=project)
        except ZeroMatches:
            try:
                program = qnx.qir.get(name=tag, project=project)
            except ZeroMatches:
                program = qnx.qir.upload(qir=bc, name=tag, project=project)
            job = qnx.start_execute_job(programs=[program], n_shots=[shots], n_qubits=[stats["n_qubits"]],
                    backend_config=config, name=tag, project=project, target_region="us")
        entry["job_id"] = str(job.id)
        write(path, ledger)
        print(name, job.id, flush=True)
    while True:
        for name, entry in ledger.items():
            if entry.get("quoted_hardware_hqc") is not None:
                continue
            job = qnx.jobs.get(id=entry["job_id"])
            status = qnx.jobs.status(job).status.name
            entry["status"] = status
            if status == "COMPLETED":
                cost = float(qnx.jobs.cost(job))
                assert math.isfinite(cost) and cost > 0
                entry["quoted_hardware_hqc"] = cost
                print(name, cost, flush=True)
            write(path, ledger)
            if status in {"ERROR", "FAILED", "CANCELLED"}:
                raise RuntimeError(f"{name}: {status}")
        if all("quoted_hardware_hqc" in entry for entry in ledger.values()):
            break
        time.sleep(8)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    options = {"cubane": cubane, "n2": nitrogen, "n2_equilibrium": lambda: nitrogen(True),
               "diiron": diiron}
    parser.add_argument("group", choices=options)
    group = parser.parse_args().group
    quote(group, options[group]())
