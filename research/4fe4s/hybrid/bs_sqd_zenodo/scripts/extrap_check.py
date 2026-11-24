"""Test the Gaussian-in-log-d extrapolation of arXiv:2611.04496 on 2Fe-2S, where FCI is known.

E(d) = Einf + B * exp(-kappa * (ln d)^2)   (paper writes Einf - A e^{...}; B = -A)
Data: (1) the paper's own reported 2Fe-2S numbers; (2) this project's deployable Arm A ladder
(DMRG M=500 natural orbitals, spin-complete selected spaces, variational, replayed), and
(3) the canonical-orbital Arm A ladder that is trapped in a wrong state.
"""
import json

import numpy as np
from scipy.optimize import curve_fit

FCI = -116.60560912042881          # project full-space vector, residual 9.9e-8 Eh
DMAX = 15504 ** 2                   # full Sz=0 determinant space, 240,374,016

paper = dict(E_deepest=-116.603964, d_deepest=209989081, E_dmax_fit=-116.604150, Einf=-116.606298,
             Einf_sigma=0.73e-3, DMRG_extrap=-116.606205, DMRG_sigma=0.25e-3, DMRG_D2400=-116.605417,
             E_first=-116.600807, d_first=2.5e6)

record = [(252, -116.10844354627588), (504, -116.13650337123649), (896, -116.15170323272353),
          (1972, -116.23188241621158), (3792, -116.29747440447593), (8012, -116.43662442529101),
          (16122, -116.53930300818672), (32202, -116.56522303262888), (64512, -116.57903895177262),
          (129019, -116.58842598072025), (257999, -116.59495142717039), (516085, -116.59951152730069),
          (1032163, -116.60246555951805), (2064221, -116.60414958115004), (2269842, -116.6043449628109),
          (4539617, -116.60507417763984), (7846183, -116.60537170592802)]
canon = [(131062, -116.43583046339165), (205484, -116.44104637124325), (410967, -116.46227908211425),
         (747505, -116.51187496494072), (1494967, -116.52675409139968), (2269833, -116.53142849504651)]


def f(d, einf, b, k):
    return einf + b * np.exp(-k * np.log(d) ** 2)


def fit(points, nboot=4000, seed=0):
    d = np.array([p[0] for p in points], float)
    e = np.array([p[1] for p in points])
    p0 = (e[-1] - 0.002, (e[0] - e[-1]) * 5, 0.01)
    best = None
    for k0 in (0.002, 0.005, 0.01, 0.02, 0.05):
        try:
            p, _ = curve_fit(f, d, e, p0=(p0[0], p0[1], k0), maxfev=200000)
            r = e - f(d, *p)
            if best is None or (r ** 2).sum() < best[1]:
                best = (p, (r ** 2).sum())
        except RuntimeError:
            pass
    p = best[0]
    res = e - f(d, *p)
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(nboot):
        eb = f(d, *p) + rng.choice(res, len(res), replace=True)
        try:
            pb, _ = curve_fit(f, d, eb, p0=p, maxfev=20000)
            boots.append(pb[0])
        except RuntimeError:
            pass
    return dict(n=len(d), d_range=[int(d[0]), int(d[-1])], Einf=float(p[0]), Einf_sigma=float(np.std(boots)),
                kappa=float(p[2]), rms_mEh=float(np.sqrt((res ** 2).mean()) * 1e3),
                E_at_dmax=float(f(DMAX, *p)), Einf_minus_FCI_mEh=float((p[0] - FCI) * 1e3),
                Edmax_minus_FCI_mEh=float((f(DMAX, *p) - FCI) * 1e3),
                last_point_minus_FCI_mEh=float((e[-1] - FCI) * 1e3))


def main():
    out = {"paper_2fe2s": {k: v for k, v in paper.items()}}
    out["paper_2fe2s"].update(
        deepest_minus_FCI_mEh=(paper["E_deepest"] - FCI) * 1e3,
        Edmax_fit_minus_FCI_mEh=(paper["E_dmax_fit"] - FCI) * 1e3,
        Einf_minus_FCI_mEh=(paper["Einf"] - FCI) * 1e3,
        Einf_minus_FCI_in_sigma=(paper["Einf"] - FCI) / paper["Einf_sigma"],
        DMRG_extrap_minus_FCI_mEh=(paper["DMRG_extrap"] - FCI) * 1e3,
        DMRG_extrap_minus_FCI_in_sigma=(paper["DMRG_extrap"] - FCI) / paper["DMRG_sigma"],
        DMRG_D2400_minus_FCI_mEh=(paper["DMRG_D2400"] - FCI) * 1e3)
    tests = {
        "record_5_selected_to_2.27M": [p for p in record if 129019 <= p[0] <= 2269842 and p[0] != 2064221],
        "record_5_largest_to_2.27M": [p for p in record if p[0] <= 2269842][-5:],
        "record_5_largest_to_7.85M": record[-5:],
        "record_all_from_16k": [p for p in record if p[0] >= 16122],
        "record_upto_516k_then_predict": [p for p in record if 16122 <= p[0] <= 516085],
        "canonical_trapped_6_largest": canon,
    }
    for name, pts in tests.items():
        out[name] = fit(pts)
    for k, v in out.items():
        print(k, json.dumps(v, default=float))
    json.dump(out, open("extrapolation_check.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
