from pathlib import Path
import hashlib
import numpy as np
from pyscf.tools import fcidump
from pyscf import ao2mo

def test_generated_fcidump_roundtrip():
    path=Path("results/budget_sqd_2fe2s/canonical_2fe2s.fcidump")
    if not path.is_file(): return
    data=fcidump.read(str(path), verbose=False); h=data["H1"]; eri=ao2mo.restore(1,data["H2"],data["NORB"]); norb=data["NORB"]; nelec=data["NELEC"]; ms=data["MS2"]
    with np.load("results/fe2s2_classical/fe2s2_40q_rhf_basis.npz",allow_pickle=True) as d:
        assert norb == 20 and nelec == 30 and ms == 0
        assert np.allclose(h,d["h1e"],atol=1e-12)
        assert np.allclose(eri,d["eri"],atol=1e-12)
    assert hashlib.sha256(path.read_bytes()).hexdigest()=="0c743f3d5ef692d68483574eee558144c3ca1c776d0d611bacf3aa1731000992"
