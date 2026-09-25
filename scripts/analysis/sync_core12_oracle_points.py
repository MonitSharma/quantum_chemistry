#!/usr/bin/env python3
"""Safely sync completed core12 oracle checkpoints from its isolated worktree.

The main oracle must still be running the core10 candidate. Checkpoint JSON is
copied last, so the main process only sees a result after its NPZ is complete.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = Path("/tmp/2fe2s-core12-oracle-worktree")
EXPECTED_PARENT_SHA = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main_state() -> dict:
    path = ROOT / "results/2fe2s_core_oracle/state.json"
    return json.loads(path.read_text())


def require_main_on_core10() -> dict:
    state = main_state()
    if state.get("state") != "CORE10_ORACLE" or state.get("current_candidate") != "core10":
        raise SystemExit("refusing sync: main oracle is no longer on core10")
    return state


def atomic_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    temp = dst.with_name(dst.name + f".sync-{os.getpid()}")
    try:
        shutil.copy2(src, temp)
        os.replace(temp, dst)
    finally:
        temp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-worktree", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--apply", action="store_true", help="write verified checkpoints; default is a dry run")
    args = parser.parse_args()
    source = args.source_worktree.resolve()
    src_runs = source / "results/2fe2s_core_oracle/core12/runs"
    dst_runs = ROOT / "results/2fe2s_core_oracle/core12/runs"
    manifest = json.loads((source / "results/2fe2s_core_oracle/core12/core_manifest.json").read_text())
    if manifest.get("parent_fcidump_sha256") != EXPECTED_PARENT_SHA:
        raise SystemExit("refusing sync: source core12 manifest has unexpected parent FCIDUMP")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    require_main_on_core10()
    verified: list[dict] = []
    skipped: list[str] = []
    for row_path in sorted(src_runs.glob("core12_*.json")):
        row = json.loads(row_path.read_text())
        label = row_path.stem
        state_path = src_runs / f"{label}.npz"
        if (row.get("label") != label or row.get("status") != "COMPLETE" or
                not all(row.get(k) is True for k in ("replay_passed", "sector_ok", "hamiltonian_hash_ok", "variational_ok")) or
                not state_path.is_file() or sha256(state_path) != row.get("state_sha256")):
            skipped.append(label)
            continue
        target_npz = dst_runs / state_path.name
        target_json = dst_runs / row_path.name
        if target_npz.exists() and sha256(target_npz) != row["state_sha256"]:
            raise SystemExit(f"refusing to overwrite a different checkpoint: {target_npz}")
        if target_json.exists():
            old = json.loads(target_json.read_text())
            if old.get("state_sha256") != row["state_sha256"]:
                raise SystemExit(f"refusing to overwrite a different result row: {target_json}")
            continue
        verified.append({"label": label, "K_total": row["K_total"], "energy_eh": row["energy_eh"], "state_sha256": row["state_sha256"]})
    if args.apply and verified:
        ledger_path = ROOT / "results/2fe2s_core_oracle/core12_parallel_sync.json"
        ledger = json.loads(ledger_path.read_text()) if ledger_path.exists() else {"source_worktree": str(source), "synced_points": []}
        if ledger.get("source_worktree") != str(source):
            raise SystemExit("refusing sync: existing ledger names a different source worktree")
        existing = {item.get("label"): item for item in ledger.get("synced_points", [])}
        for item in verified:
            require_main_on_core10()
            label = item["label"]
            atomic_copy(src_runs / f"{label}.npz", dst_runs / f"{label}.npz")
            atomic_copy(src_runs / f"{label}.json", dst_runs / f"{label}.json")
            if sha256(dst_runs / f"{label}.npz") != item["state_sha256"]:
                raise SystemExit(f"copied checkpoint SHA mismatch: {label}")
            item.update({"synced_unix": time.time(), "source_commit": commit})
            existing[label] = item
        ledger["source_commit"] = commit
        ledger["synced_points"] = sorted(existing.values(), key=lambda item: item["label"])
        tmp = ledger_path.with_name(ledger_path.name + f".tmp-{os.getpid()}")
        tmp.write_text(json.dumps(ledger, indent=2) + "\n")
        os.replace(tmp, ledger_path)
    print(json.dumps({"mode": "apply" if args.apply else "dry_run", "source_worktree": str(source),
                      "source_commit": commit, "ready": verified, "skipped_or_incomplete": skipped}, indent=2))


if __name__ == "__main__":
    main()
