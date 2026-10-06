"""Regression checks for retained checkpoint selection and top-M eligibility."""
from types import SimpleNamespace

import numpy as np
import pytest

from chemistry.validate.dmrg import (
    _needs_top_continuation,
    _run_stage_with_best_checkpoint,
)


def test_only_completed_unconverged_top_stage_is_eligible():
    result = SimpleNamespace(
        completed_bond_dimensions=[250, 500],
        forward_stages=[SimpleNamespace(requested_bond_dimension=500, converged=False)],
        reverse_stages=[],
    )
    assert _needs_top_continuation(result, [250, 500])
    assert not _needs_top_continuation(result, [250, 500, 1000])
    result.forward_stages[-1].converged = True
    assert not _needs_top_continuation(result, [250, 500])
    result.forward_stages[-1].converged = False
    result.reverse_stages = [object()]
    assert not _needs_top_continuation(result, [250, 500])


def test_empty_stage_history_cannot_continue():
    result = SimpleNamespace(
        completed_bond_dimensions=[250, 500], forward_stages=[], reverse_stages=[]
    )
    assert not _needs_top_continuation(result, [250, 500])


@pytest.mark.parametrize("retained", [float("nan"), float("inf")])
def test_nonfinite_retained_energy_is_fatal(retained):
    class Driver:
        def dmrg(self, *args, **kwargs):
            pass

        def get_dmrg_results(self):
            return [250], [0.0], np.asarray([-1.0])

        def expectation(self, *args, **kwargs):
            return retained

    with pytest.raises(RuntimeError, match="Non-finite retained MPS energy"):
        _run_stage_with_best_checkpoint(
            Driver(), object(), object(), bond_dimension=250,
            noises=[0.0], thresholds=[1e-9], tol=1e-8, iprint=0,
            best_tag="KET_BEST", best_energy=None, copy_warnings=[],
        )


def test_checkpoint_copy_failure_is_fatal():
    class Driver:
        def dmrg(self, *args, **kwargs):
            pass

        def get_dmrg_results(self):
            return [250], [0.0], np.asarray([-1.1])

        def expectation(self, *args, **kwargs):
            return -1.0

        def copy_mps(self, *args, **kwargs):
            raise OSError("checkpoint write failed")

    with pytest.raises(RuntimeError, match="Could not persist best MPS"):
        _run_stage_with_best_checkpoint(
            Driver(), object(), object(), bond_dimension=250,
            noises=[0.0], thresholds=[1e-9], tol=1e-8, iprint=0,
            best_tag="KET_BEST", best_energy=None, copy_warnings=[],
        )
