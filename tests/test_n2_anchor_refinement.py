"""Restart cloning must preserve source bytes and reject broken copies."""
import json
from pathlib import Path

import pytest

from scripts.runners.n2_anchor_refinement import clone, digest


def source(tmp_path):
    scratch = tmp_path / "original_scratch"
    scratch.mkdir()
    (scratch / "tensor").write_bytes(b"immutable source tensor")
    meta = {"scratch": str(scratch), "n_threads": 18, "run_id": "original",
            "instance": "fixture", "mps_tag": "KET", "warnings": [],
            "analysis_files": {}, "persisted_checkpoint_energy": -1.0,
            "forward_stages": [{"phase": "forward", "energy": -1.0}]}
    path = tmp_path / "source.json"
    path.write_text(json.dumps(meta))
    return path, scratch


def test_clone_preserves_source_and_records_runtime_change(tmp_path):
    path, scratch = source(tmp_path)
    original = path.read_bytes()
    dest = tmp_path / "derived"
    clone(path, dest, 36)
    assert path.read_bytes() == original
    assert (dest / "source_result.json").read_bytes() == original
    assert digest(scratch / "tensor") == digest(dest / "scratch/tensor")
    (dest / "scratch/tensor").write_bytes(b"new optimized tensor")
    assert (scratch / "tensor").read_bytes() == b"immutable source tensor"
    derived = json.loads((dest / "result.json").read_text())
    assert derived["n_threads"] == 36
    assert derived["status"] == "prepared"
    assert derived["forward_stages"] == json.loads(original)["forward_stages"]
    manifest = json.loads((dest / "CLONE_MANIFEST.json").read_text())
    assert manifest["source_threads"] == 18
    assert manifest["restart_threads"] == 36


def test_existing_destination_is_never_overwritten(tmp_path):
    path, scratch = source(tmp_path)
    dest = tmp_path / "derived"
    dest.mkdir()
    with pytest.raises(FileExistsError):
        clone(path, dest, 18)
