"""Controlled Helios-1E diagnostic ablations for [[74,72,2]] (Iceberg) X-check loss.

Hard-refuses real hardware (Helios-1 / Helios-2). Reuses strict QIRResult parser from nexus_encoded.py.
Supports:
  - Stage ablations: 0 gates (prep+readout only), partial gate count (--n-gates), full gates
  - Global phase tomography: --phase-rad <phi> inserts Rz(phi) on data qubit 0 before X-check readout
  - Mid-circuit dynamical decoupling flag: --x-echo-layers (echo X^{\otimes n} before & after logic)
  - Full-circuit echo flag: --no-echo
  - Error-channel toggles via HeliosCustomErrorModel / HeliosErrorParams (JSON --error-params)
  - --ideal uses NoErrorModel
  - Optional --tag for unique Nexus job naming and manifests
"""
import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pytket import Circuit, OpType

from encoded_circuit import build, decode, native
from nexus_encoded import parse, to_qir

ALLOWED = ("Helios-1E", "Helios-1SC", "Helios-2SC", "SelenePlus")  # HARD SAFETY LOCK: NEVER add Helios-1 or Helios-2


def build_diag_circuit(
    design_path: Path,
    ncat: int = 8,
    echo: bool = True,
    n_gates: int | None = None,
    phase_rad: float = 0.0,
    x_before_cat: bool = False,
    mid_dd: bool = False,
) -> tuple[Circuit, dict]:
    """Build native [[74,72,2]] diagnostic circuit without optimizing away check structure."""
    inf = json.loads(design_path.read_text())["info"]
    occ = [q for q in range(36) if inf["ref_alpha"] >> q & 1] + [q + 36 for q in range(36) if inf["ref_beta"] >> q & 1]
    gates_a = [(int(i), int(x), float(t)) for i, x, t in inf["gates_alpha"]]
    gates_b = [(int(i) + 36, int(x) + 36, float(t)) for i, x, t in inf["gates_beta"]]
    if n_gates is None:
        G = gates_a + gates_b
    elif n_gates == 0:
        G = []
    else:
        # Interleave alpha and beta symmetrically up to n_gates total Givens rotations
        inter = []
        for idx in range(max(len(gates_a), len(gates_b))):
            if idx < len(gates_a):
                inter.append(gates_a[idx])
            if idx < len(gates_b):
                inter.append(gates_b[idx])
        G = inter[:n_gates]
    assert all(i in occ and x not in occ for i, x, _ in G)

    k = 72
    n = k + 2
    if not (phase_rad or x_before_cat or mid_dd):
        c = build(occ, G, k, ncat, measure=True, echo=echo)
    else:
        # Mirror encoded_circuit.build exactly, with optional phase Rz on qubit 0 or X-echo before cat readout
        c = Circuit(n + ncat + 2)
        p, cat, pc = n, list(range(n + 1, n + 1 + ncat)), n + 1 + ncat
        assert len(occ) % 2 == 0
        mid, x = n // 2, [0] * n
        for q in occ:
            x[q + 1] = 1

        def fan(u, v):
            if echo and x[u] != x[v]:
                c.X(v)
            c.CX(u, v)

        def flip_all():
            for q in range(n):
                c.X(q)

        c.H(mid)
        fan(mid, mid - 1)
        for j in range(1, n):
            if mid + j < n:
                fan(mid + j - 1, mid + j)
            if mid - 1 - j >= 0:
                fan(mid - j, mid - 1 - j)
            if mid_dd and j == n // 2:
                flip_all()
                flip_all()
        c.CX(0, p)
        c.CX(n - 1, p)
        if not echo:
            for q in occ:
                c.X(q + 1)
        if echo:
            flip_all()
        for i, a, th in G:
            c.XXPhase(th / np.pi, i + 1, a + 1)
            c.YYPhase(th / np.pi, i + 1, a + 1)
        if echo:
            flip_all()
        if x_before_cat:
            flip_all()
        if phase_rad != 0.0:
            c.Rz(phase_rad / np.pi, 0)
        c.H(cat[0])
        for u, v in zip(cat, cat[1:]):
            c.CX(u, v)
        c.CX(cat[0], pc)
        c.CX(cat[-1], pc)
        for q in range(n):
            c.CX(cat[q % ncat], q)
        for q in cat:
            c.H(q)
        if x_before_cat:
            flip_all()
        for name, qs in (("d", range(n // 2)), ("e", range(n // 2, n)), ("c", [p] + cat + [pc])):
            r = c.add_c_register(name, len(qs))
            for j, q in enumerate(qs):
                c.Measure(q, r[j])

    cn = native(c)
    info = dict(
        k=k,
        ncat=ncat,
        echo=echo,
        n_gates=len(G),
        phase_rad=phase_rad,
        x_before_cat=x_before_cat,
        mid_dd=mid_dd,
        n_qubits=cn.n_qubits,
        zz_gates=cn.n_2qb_gates(),
        x_gates=cn.n_gates_of_type(OpType.X),
        depth_2q=cn.depth_2q(),
        bare_sha256=inf["sha256"],
        ref_alpha=inf["ref_alpha"],
        ref_beta=inf["ref_beta"],
        sha256=hashlib.sha256(json.dumps(cn.to_dict(), sort_keys=True).encode()).hexdigest(),
    )
    return cn, info


def summarize_raw(text: str, info: dict) -> dict:
    D, C, parsed = parse(text, info["k"] + 2, info["ncat"] + 2)
    w, ch = decode(D, C, info["k"])
    num = (w[:, :36].sum(1) == 27) & (w[:, 36:].sum(1) == 27)
    ok = ch.all(1)
    m_z = ch[:, 3]
    m_gcz = ch[:, 0] & ch[:, 1] & ch[:, 3]
    m_gczn = m_gcz & num
    pw = 1 << np.arange(36, dtype=np.int64)
    al, be = w[:, :36] @ pw, w[:, 36:] @ pw
    da = np.bitwise_count(al ^ info["ref_alpha"])
    db = np.bitwise_count(be ^ info["ref_beta"])
    dist = da + db
    b0 = D[:, -1] == 0
    b1 = D[:, -1] == 1
    out = dict(
        parsed=parsed,
        total=int(len(w)),
        passed_ghz=int(ch[:, 0].sum()),
        passed_cat=int(ch[:, 1].sum()),
        passed_X=int(ch[:, 2].sum()),
        passed_Z=int(ch[:, 3].sum()),
        right_number=int(num.sum()),
        accepted=int(ok.sum()),
        accepted_right_number=int((ok & num).sum()),
        p_X=float(ch[:, 2].mean()),
        p_Z=float(ch[:, 3].mean()),
        p_ghz=float(ch[:, 0].mean()),
        p_cat=float(ch[:, 1].mean()),
        p_X_given_Z=float(ch[m_z, 2].mean()) if m_z.any() else None,
        n_Z=int(m_z.sum()),
        p_X_given_gcz=float(ch[m_gcz, 2].mean()) if m_gcz.any() else None,
        n_gcz=int(m_gcz.sum()),
        p_X_given_gczn=float(ch[m_gczn, 2].mean()) if m_gczn.any() else None,
        n_gczn=int(m_gczn.sum()),
        p_X_given_num=float(ch[num, 2].mean()) if num.any() else None,
        p_X_given_branch0=float(ch[b0, 2].mean()) if b0.any() else None,
        p_X_given_branch1=float(ch[b1, 2].mean()) if b1.any() else None,
        p_X_given_num_err=float(ch[~num, 2].mean()) if (~num).any() else None,
        median_dist_num=float(np.median(dist[num])) if num.any() else None,
        median_dist_X1=float(np.median(dist[ch[:, 2]])) if ch[:, 2].any() else None,
        median_dist_X0=float(np.median(dist[~ch[:, 2]])) if (~ch[:, 2]).any() else None,
        mean_cat_bits=[round(float(x), 4) for x in C[:, 1:-1].mean(0)],
        raw_sha256=hashlib.sha256(text.encode()).hexdigest(),
    )
    return out


def make_error_model(ec, ideal: bool, error_params_json: str | None, qsystem_name: str | None):
    if ideal:
        return ec.NoErrorModel(), "NoErrorModel"
    if error_params_json is not None:
        params = json.loads(error_params_json)
        return ec.HeliosCustomErrorModel(error_params=ec.HeliosErrorParams(**params)), f"HeliosCustomErrorModel({params})"
    return ec.QSystemErrorModel(name=qsystem_name or "alpha"), f"QSystemErrorModel(name={qsystem_name or 'alpha'})"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--design", type=Path, required=True, help="Bare circuit design JSON (e.g. circuit_er12_G47_b2.json)")
    p.add_argument("--device", required=True, choices=ALLOWED)
    p.add_argument("--shots", type=int, required=True)
    p.add_argument("--max-cost", type=float, required=True)
    p.add_argument("--chi", type=int, default=128)
    p.add_argument("--ncat", type=int, default=8)
    p.add_argument("--no-echo", action="store_true")
    p.add_argument("--n-gates", type=int, default=None)
    p.add_argument("--phase-rad", type=float, default=0.0)
    p.add_argument("--x-before-cat", action="store_true")
    p.add_argument("--mid-dd", action="store_true")
    p.add_argument("--ideal", action="store_true")
    p.add_argument("--error-params", type=str, default=None, help="JSON dict for HeliosErrorParams")
    p.add_argument("--qsystem-name", type=str, default=None)
    p.add_argument("--tag", type=str, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--timeout", type=int, default=20000)
    p.add_argument("--submit-only", action="store_true")
    p.add_argument("--harvest", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    # Non-negotiable safety lock
    assert a.device in ALLOWED, f"Refusing forbidden device {a.device}; allowed={ALLOWED}"

    cn, info = build_diag_circuit(
        a.design,
        ncat=a.ncat,
        echo=not a.no_echo,
        n_gates=a.n_gates,
        phase_rad=a.phase_rad,
        x_before_cat=a.x_before_cat,
        mid_dd=a.mid_dd,
    )
    if a.dry_run:
        print(json.dumps({"tag": a.tag, "info": info, "error_params": a.error_params, "ideal": a.ideal}, indent=1))
        return

    import qnexus as qnx
    from quantinuum_schemas.models import emulator_config as ec

    project = qnx.projects.get_or_create(name="qat-fe4s4-spsci-preflight")
    if a.harvest:
        r = json.loads(a.out.read_text())
        assert r["device"] == a.device and r["shots"] == a.shots
        job = qnx.jobs.get(id=r["job_id"])
        info = r["circuit_info"]
    else:
        assert not a.out.exists(), f"{a.out} exists; use --harvest"
        code = to_qir(cn)
        if a.device == "Helios-1SC":
            cfg = qnx.models.HeliosConfig(system_name=a.device)
            em_label = "syntax_checker"
            backend_config_type = "HeliosConfig"
            extra_kw = dict(target_region="us", max_cost=[a.max_cost])
        elif a.device == "SelenePlus":
            em_obj, em_label = make_error_model(ec, a.ideal, a.error_params, a.qsystem_name)
            cfg = qnx.models.SelenePlusConfig(
                n_qubits=info["n_qubits"],
                simulator=ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=a.chi),
                error_model=em_obj,
                runtime=ec.HeliosRuntime(),
            )
            backend_config_type = "SelenePlusConfig"
            extra_kw = {}
        else:
            em_obj, em_label = make_error_model(ec, a.ideal, a.error_params, a.qsystem_name)
            cfg = qnx.models.HeliosConfig(
                system_name=a.device,
                emulator_config=qnx.models.HeliosEmulatorConfig(
                    simulator=ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=a.chi),
                    error_model=em_obj,
                    runtime=qnx.models.HeliosRuntime(),
                ),
            )
            backend_config_type = "HeliosConfig"
            extra_kw = dict(target_region="us", max_cost=[a.max_cost])
        name = f"fe4s4_diag_{a.tag}_{int(time.time())}"
        ref = qnx.qir.upload(qir=code, name=name, project=project)
        job = qnx.start_execute_job(
            programs=[ref],
            n_shots=[a.shots],
            n_qubits=[info["n_qubits"]],
            backend_config=cfg,
            name=name,
            project=project,
            **extra_kw,
        )
        r = dict(
            utc=datetime.now(timezone.utc).isoformat(),
            tag=a.tag,
            backend_config_type=backend_config_type,
            device=a.device,
            real_hardware=False,
            emulator_label=(
                f"SelenePlus (HeliosRuntime, 0 HQC, {'NoErrorModel' if a.ideal else em_label})"
                if a.device == "SelenePlus"
                else f"{a.device} ({'noisy emulator' if not a.ideal and a.device == 'Helios-1E' else em_label})"
            ),
            error_model=em_label,
            error_params=json.loads(a.error_params) if a.error_params else None,
            shots=a.shots,
            max_cost=a.max_cost if a.device != "SelenePlus" else None,
            chi=a.chi if a.device in ("Helios-1E", "SelenePlus") else None,
            job_id=str(job.id),
            circuit_info=info,
            circuit_sha256=info["sha256"],
            qir_sha256=hashlib.sha256(code).hexdigest(),
        )
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(r, indent=1))
        print(f"SUBMITTED {a.tag} job={job.id} n2q={info['zz_gates']} d2q={info['depth_2q']}", flush=True)
        if a.submit_only:
            return

    qnx.jobs.wait_for(job, timeout=a.timeout)
    r["status"] = str(qnx.jobs.status(job).status)
    r["cost_hqc"] = float(qnx.jobs.cost(job))
    r["completed_utc"] = datetime.now(timezone.utc).isoformat()
    a.out.write_text(json.dumps(r, indent=1))
    if a.device in ("Helios-1E", "SelenePlus"):
        text = qnx.jobs.results(job)[0].download_result().results
        raw_path = a.out.with_suffix(".raw.txt")
        raw_path.write_text(text)
        r.update(summarize_raw(text, info))
        a.out.write_text(json.dumps(r, indent=1))
    print(json.dumps({k: v for k, v in r.items() if k != "circuit_info"}), flush=True)


if __name__ == "__main__":
    main()
