from __future__ import annotations
import numpy as np
import hashlib
from dataclasses import dataclass
from typing import Tuple
from pathlib import Path
import json
import yaml

@dataclass
class CanonicalSystem:
    path: Path
    norb: int
    nelec: Tuple[int, int]
    h1e: np.ndarray
    eri: np.ndarray
    ecore: float
    sha256: str
    metadata: dict

    @classmethod
    def load(cls, npz_path: str | Path, protocol: str | Path = None) -> CanonicalSystem:
        path = Path(npz_path)
        if not path.is_file():
            raise FileNotFoundError(f"Cannot find canonical system file: {path}")
            
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        sha256 = digest.hexdigest()
        
        with np.load(path, allow_pickle=True) as data:
            h1e = data["h1e"]
            eri = data["eri"]
            ecore = float(data["ecore"])
            norb = int(data.get("norb", h1e.shape[0]))
            
            # Extract nelec
            if "nelec" in data:
                nelec_raw = data["nelec"]
                if isinstance(nelec_raw, np.ndarray):
                    nelec = tuple(nelec_raw.tolist())
                else:
                    nelec = tuple(nelec_raw)
            else:
                raise ValueError("Canonical system is missing nelec")
                
            metadata = {}
            for k in data.files:
                if k not in ["h1e", "eri", "ecore", "norb", "nelec"]:
                    metadata[k] = data[k]
                    
        system = cls(
            path=path,
            norb=norb,
            nelec=nelec, # type: ignore
            h1e=h1e,
            eri=eri,
            ecore=ecore,
            sha256=sha256,
            metadata=metadata
        )
        
        if protocol:
            protocol_path = Path(protocol)
            if protocol_path.exists():
                with protocol_path.open("r") as f:
                    proto_data = yaml.safe_load(f)
                sys_proto = proto_data.get("system", {})
                if "file_sha256" in sys_proto:
                    system.verify_hashes(sys_proto["file_sha256"])
                if "nelec" in sys_proto:
                    system.verify_particle_numbers(tuple(sys_proto["nelec"]))
                    
        return system

    def verify_hashes(self, expected_hash: str):
        if self.sha256 != expected_hash:
            raise ValueError(f"Hash mismatch! Expected {expected_hash}, got {self.sha256}")

    def verify_integral_symmetries(self):
        # h1e symmetric
        if not np.allclose(self.h1e, self.h1e.T):
            raise ValueError("h1e is not symmetric")
        # eri 8-fold symmetry
        if not np.allclose(self.eri, np.transpose(self.eri, (1, 0, 3, 2))):
            raise ValueError("eri fails (1,0,3,2) symmetry")
        if not np.allclose(self.eri, np.transpose(self.eri, (2, 3, 0, 1))):
            raise ValueError("eri fails (2,3,0,1) symmetry")

    def verify_particle_numbers(self, expected_nelec: Tuple[int, int]):
        if self.nelec != expected_nelec:
            raise ValueError(f"Particle number mismatch! Expected {expected_nelec}, got {self.nelec}")

    def verify_reference_energy(self, expected_energy: float, tolerance: float = 1e-6):
        from .determinants import get_hf_determinant
        from .slater_condon import build_hamiltonian_matrix
        hf = get_hf_determinant(*self.nelec)
        actual = float(build_hamiltonian_matrix([hf], self.norb, self.h1e, self.eri, self.ecore)[0, 0])
        if not np.isclose(actual, expected_energy, atol=tolerance, rtol=0):
            raise ValueError(f"reference energy mismatch: expected {expected_energy}, got {actual}")
        return actual

    def array_hashes(self) -> dict:
        """Hashes the scientific arrays independently using canonical C-order bytes."""
        return {name: hashlib.sha256(np.ascontiguousarray(getattr(self, name)).tobytes()).hexdigest()
                for name in ("h1e", "eri")}
