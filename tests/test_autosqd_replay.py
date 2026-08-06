from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chemistry" / "auto_sqd"))
import replay


def _system() -> dict:
    return {
        "h1e": np.zeros((2, 2)),
        "eri": np.zeros((2, 2, 2, 2)),
        "norb": 2,
        "nelec": (1, 1),
        "ecore": 0.0,
        "e_fci": -1.0,
        "_system_sha256": "system-test",
    }


def _pools() -> dict[str, np.ndarray]:
    valid = np.asarray([[1, 0, 1, 0], [0, 1, 0, 1]], dtype=np.int8)
    return {"A": valid[:1], "B": np.concatenate([valid, valid], axis=0)}


def _policy_that_must_not_control_baselines():
    def fail(*args, **kwargs):
        raise AssertionError("editable policy leaked into baseline")

    return types.SimpleNamespace(
        should_stop=fail,
        choose_chunk_size=fail,
        recovery_configuration=fail,
        choose_candidate=fail,
    )


def test_baseline_isolated_and_exhausted_arm_removed(tmp_path: Path, monkeypatch):
    calls = []

    def score_recovery(shots, *args, **kwargs):
        calls.append(len(shots))
        return -1.0, [-1.0], len(shots)

    monkeypatch.setitem(sys.modules, "sqd_recovery", types.SimpleNamespace(score_recovery=score_recovery))
    metadata = {key: {"two_qubit_gates": 1} for key in _pools()}
    summary = replay.run_replay(
        system=_system(), pools=_pools(), candidate_metadata=metadata,
        policy_module=_policy_that_must_not_control_baselines(), policy_kind="equal",
        shot_budget=4, default_chunk=1, noise_probability=0.0,
        recovery_seed=7, output_dir=tmp_path,
    )
    assert summary["shots_consumed"] == 4
    assert summary["endpoint_absolute_error_mha"] == [0.0] * 5
    events = [json.loads(line) for line in (tmp_path / "events.jsonl").read_text().splitlines()]
    assert [event["candidate_id"] for event in events] == ["A", "B"]
    assert all(event["total_shots"] <= 4 for event in events)
    assert len(calls) == len(events) + 5


def test_replay_resume_skips_completed_run(tmp_path: Path, monkeypatch):
    calls = []

    def score_recovery(shots, *args, **kwargs):
        calls.append(len(shots))
        return -1.0, [-1.0], len(shots)

    monkeypatch.setitem(sys.modules, "sqd_recovery", types.SimpleNamespace(score_recovery=score_recovery))
    metadata = {key: {"two_qubit_gates": 1} for key in _pools()}
    kwargs = dict(
        system=_system(), pools=_pools(), candidate_metadata=metadata,
        policy_module=_policy_that_must_not_control_baselines(), policy_kind="equal",
        shot_budget=2, default_chunk=1, noise_probability=0.0,
        recovery_seed=7, output_dir=tmp_path,
    )
    first = replay.run_replay(**kwargs)
    call_count = len(calls)
    second = replay.run_replay(**kwargs)
    assert second == first
    assert len(calls) == call_count
