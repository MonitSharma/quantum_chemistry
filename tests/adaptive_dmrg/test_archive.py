import sys
import unittest
from pathlib import Path
from collections import Counter
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts/adaptive_dmrg"))
from build import R, extract
from analyze import compare, exploratory, features, TOL


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=extract()
        cls.points,cls.cases,cls.summary=compare(cls.data)

    def test_primary_keys_and_scope(self):
        runs=self.data["runs"]
        self.assertEqual(len({r["run"] for r in runs}),79)
        self.assertTrue(all(r["electrons"]==14 and r["orbitals"]==28 for r in runs))
        self.assertEqual(len({(s["run"],s["stage"],s["sweep"]) for s in self.data["sweeps"]}),2499)
        self.assertEqual(len(self.data["stages"]),282)
        self.assertTrue(all(len(x["occupations"])==28 for x in self.data["occupations"]))
        self.assertEqual(sum(s.get("entropy_mean") is not None for s in runs),2)

    def test_missing_and_inherited(self):
        rows=self.data["sweeps"]
        self.assertTrue(all(s["variance_eh2"] is None for s in rows))
        self.assertTrue(all(s["improvement_ueh"] is None for s in rows if s["sweep"]==1))
        self.assertEqual(sum(s["run"].startswith("high/") for s in rows),131)
        self.assertEqual({s["M"] for s in rows if s["run"]=="high/R1-50"},{6000})
        self.assertEqual(sum(x["phase"]=="interrupted" for x in rows),21)
        self.assertTrue(all(x.get("cpu_s") is None for x in self.data["runs"] if x.get("wall_method")=="parent_only"))
        self.assertEqual(len(self.data["log_pairs"]),559)
        self.assertTrue(all(x["matched"] and x["duration_s"]>0 for x in self.data["log_pairs"]))

    def test_replays_and_failure_evidence(self):
        replays=self.data["replays"]
        self.assertEqual(Counter(r.get("identity_pass") for r in replays),{True:36,False:10,None:10})
        checks=[x for x in replays if x.get("scope")=="audit_vs_worker"]
        self.assertEqual(len(checks),9)
        self.assertLess(max(abs(x["delta_ueh"]) for x in checks),3e-8)
        self.assertAlmostEqual(sum(x["wall_s"] for x in checks),5694.4,places=1)
        self.assertFalse(next(r for r in self.data["runs"] if r["run"]=="one_site_M2500")["stability_pass"])

    def test_orbital_transforms(self):
        paths=list((R/"n2_swarm/u_equivalence/u_matrices").glob("*.npz"))
        self.assertEqual(len(paths),9)
        for p in paths:
            with np.load(p,allow_pickle=False) as z:
                for k in ("U_qat_to_d2h_no","U_qat_to_refined_no"):
                    if k in z:
                        self.assertLess(np.max(abs(z[k].T@z[k]-np.eye(28))),1e-12)

    def test_sign_and_dw(self):
        p=next(x for x in self.points if x["R_A"]==2)
        self.assertAlmostEqual(p["delta_ueh"],14.598865,places=5)
        self.assertAlmostEqual(p["shift"],4.125235,places=5)
        self.assertTrue(all(not s["dw_fit_candidate"] for s in self.data["sweeps"] if s["algorithm"]=="one_site"))
        self.assertIsNone(features([],0))

    def test_oracle_and_abstention(self):
        self.assertEqual(len(self.cases),len(TOL)*7*9)
        oracle=[x for x in self.summary if x["policy"]=="B7"]
        self.assertEqual([x["early"] for x in oracle],[0,4,5,6,6,6])
        self.assertTrue(all(x["misses"]==0 for x in oracle))
        self.assertAlmostEqual(oracle[1]["omitted_pct"],29.0221,places=3)
        self.assertTrue(all(not x["early"] for x in self.cases if x["R_A"]<=1 and x["policy"]!="B7_relaxed"))
        self.assertTrue(all(x["omitted_h"]==0 for x in self.cases if x["policy"]=="B0"))
        self.assertEqual(next(x for x in self.cases if x["R_A"]==1.5 and x["policy"]=="B7" and x["tol_ueh"]==5)["selected"],"refined/R1-50")

    def test_held_out_label_does_not_affect_prediction(self):
        orig=exploratory(self.points)
        altered=exploratory([{**p,"delta_ueh":99} if p["R_A"]==1.5 else p for p in self.points])
        self.assertEqual([x["prediction_ueh"] for x in orig if x["R_A"]==1.5],
                         [x["prediction_ueh"] for x in altered if x["R_A"]==1.5])
        self.assertEqual(len(orig),36)


if __name__=="__main__":
    unittest.main()
