"""Verify CUDA-Q import and execute a tiny local GPU kernel in WSL.

This is a non-scientific environment check.  It never contacts Quantinuum and
does not modify any benchmark result.  CUDA-Q target names are versioned, so a
missing NVIDIA target is reported as structured unavailable rather than being
silently replaced by a CPU result.
"""
from __future__ import annotations

import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path


def main() -> int:
    result = {
        "python": sys.executable,
        "platform": platform.platform(),
        "cudaq_import": False,
        "target": None,
        "backend_type": "unavailable",
        "smoke": "not_run",
        "shots": 0,
    }
    try:
        import cudaq
    except Exception as exc:  # pragma: no cover - exercised in unavailable envs
        result["error"] = f"{type(exc).__name__}: {exc}"
        _write(result)
        print(json.dumps(result, indent=2))
        return 2

    result["cudaq_import"] = True
    result["cudaq_version"] = getattr(cudaq, "__version__", "unknown")
    result["package_versions"] = {}
    for distribution in ("cudaq", "cuda-quantum-cu12", "cupy-cuda12x", "qiskit", "pytket", "pytket-quantinuum"):
        try:
            result["package_versions"][distribution] = version(distribution)
        except Exception:
            result["package_versions"][distribution] = None
    result["cudaq_gate_names"] = [
        name for name in dir(cudaq)
        if name.lower() in {"h", "x", "y", "z", "rx", "ry", "rz", "cx", "mz", "measure"}
    ]
    result["cudaq_submodules"] = [name for name in dir(cudaq) if "op" in name.lower() or "gate" in name.lower()]
    try:
        cudaq.set_target("nvidia")
        target = cudaq.get_target()
        result["target"] = getattr(target, "name", "nvidia")
        result["backend_type"] = "nvidia-gpu"
        kernel = cudaq.make_kernel()
        q = kernel.qalloc(1)
        kernel.h(q[0])
        samples = cudaq.sample(kernel, shots_count=32)
        result["shots"] = 32
        result["sample_keys"] = sorted(str(key) for key in samples)
        result["smoke"] = "pass"
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["smoke"] = "unavailable"

    _write(result)
    print(json.dumps(result, indent=2))
    return 0 if result["smoke"] == "pass" else 3


def _write(result: dict) -> None:
    path = Path("results/budget_sqd_2fe2s/cudaq_environment.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
