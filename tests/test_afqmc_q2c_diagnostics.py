import numpy as np
from types import SimpleNamespace
from scripts.afqmc_q2c.run_walker_diagnostic import WalkerDiagnosticsEstimator

def walkers():
    return SimpleNamespace(
        weight=np.array([1.0, 2.0]), ovlp=np.array([1+0j, .5+0j]),
        Ga=np.array([np.diag([1., 0.]), np.diag([.5, .5])], dtype=complex),
        Gb=np.array([np.diag([1., 0.]), np.diag([.5, .5])], dtype=complex),
        phia=np.ones((2,2,1), dtype=complex), phib=np.ones((2,2,1), dtype=complex),
    )

def test_diagnostic_sums_and_read_only_state():
    w=walkers(); e=WalkerDiagnosticsEstimator(2)
    before={k:getattr(w,k).copy() for k in ("weight","ovlp","Ga","Gb","phia","phib")}
    e.compute_estimator(walkers=w)
    assert e["weight_sum"] == 3
    assert e["weight_square_sum"] == 5
    assert e["walker_count"] == 2
    assert np.isclose(e["log_overlap_sum"], np.log(.5))
    assert np.allclose([e[f"occ_a_num_{i:02d}"] for i in range(2)], [2,1])
    assert all(np.array_equal(getattr(w,k),v) for k,v in before.items())

def test_near_zero_overlap_is_counted_with_finite_log():
    w=walkers(); w.ovlp[1]=0
    e=WalkerDiagnosticsEstimator(2); e.compute_estimator(walkers=w)
    assert e["near_zero_overlap_count"] == 1
    assert np.isfinite(e["log_overlap_sum"].real)

def test_q2c_analysis_is_reference_blind():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    for path in (root/"scripts/afqmc_q2c").glob("*.py"):
        text=path.read_text()
        assert "-116.60560912042881" not in text
        assert "STATUS.md" not in text
        assert "reference_energy" not in text
