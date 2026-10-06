import importlib.util, json, os, shutil, sys, time
from pathlib import Path
repo = Path("/home/hclau/quantum_chemistry")
script = repo / "scripts/analysis/oracle_core_ceiling.py"
spec = importlib.util.spec_from_file_location("oracle_ceiling", script)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
mod.ROOT = repo
prod = repo / "results/2fe2s_core_oracle/core12"
scratch = repo / "results/2fe2s_core_oracle/core12_precompute"
scratch.mkdir(parents=True, exist_ok=True)
shutil.copy2(prod / "core.fcidump", scratch / "core.fcidump")
manifest = json.loads((prod / "core_manifest.json").read_text())
if mod.sha(scratch / "core.fcidump") != manifest["core_fcidump_sha256"]:
    raise RuntimeError("core12 FCIDUMP hash mismatch")
h, eri, ecore, norb, nelec = mod.read_parent()
summary, records, state, astr, bstr = mod.core_fci(scratch, manifest, h, eri, ecore)
if summary.get("status") != "COMPLETE" or not summary.get("fresh_hamiltonian_action_replay_passed"):
    raise RuntimeError("core12 exact-FCI verification failed")
# Avoid racing the main pipeline if it has entered its core12 FCI stage.
state_path = repo / "results/2fe2s_core_oracle/state.json"
try:
    active = json.loads(state_path.read_text()).get("state", "")
except Exception:
    active = "UNKNOWN"
if active.startswith("CORE12"):
    print(json.dumps({"status":"SCRATCH_COMPLETE_NOT_INSTALLED","active_pipeline_state":active,"summary":summary}), flush=True)
    raise SystemExit(0)
summary["vector_path"] = "results/2fe2s_core_oracle/core12/core_fci_vector.npy"
summary["ranked_manifest_path"] = "results/2fe2s_core_oracle/core12/ranked_core_configurations.jsonl.gz"
# Publish data files first and summary last so the main script only sees a complete cache.
for name in ("core_fci_vector.npy", "ranked_core_configurations.jsonl.gz"):
    tmp = prod / (name + ".precompute.tmp")
    shutil.copy2(scratch / name, tmp)
    os.replace(tmp, prod / name)
summary_tmp = prod / "core_fci_summary.json.precompute.tmp"
summary_tmp.write_text(json.dumps(summary, indent=2) + "\n")
os.replace(summary_tmp, prod / "core_fci_summary.json")
print(json.dumps({"status":"COMPLETE_AND_CACHED","dimension":summary["dimension"],"energy_eh":summary["energy_eh"],"residual_norm":summary["residual_norm"],"wall_time_s":summary["wall_time_s"],"vector_sha256":summary["vector_sha256"],"ranked_configuration_count":summary["ranked_configuration_count"]}), flush=True)
