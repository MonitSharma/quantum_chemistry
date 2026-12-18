import sys
from dataclasses import replace
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts/adaptive_dmrg"))
from build import extract
from forecast import CAPS, FEATURES, MODELS, examples, evaluate, prefix, quantiles, summarize, tree
from controller import State, decide, score_screens


class PrefixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=extract()
        cls.x,cls.y=examples(cls.data)
        cls.pred,cls.prob=evaluate(cls.x,cls.y)

    def test_no_future_in_prefix(self):
        self.assertEqual(len(self.x),36)
        self.assertEqual(set(self.x[0]),{"R_A","prefix_M",*FEATURES})
        for cap in CAPS:
            stages=[x for x in self.data["stages"] if x["run"]=="no/R2-00"]
            rows=[x for x in self.data["sweeps"] if x["run"]=="no/R2-00"]
            expected=prefix(stages,rows,cap)
            past=lambda seq: [r for r in seq if r["phase"]=="ladder" and r["M"]<=cap]
            self.assertEqual(prefix(past(stages),past(rows),cap),expected)
            with self.assertRaises(ValueError):
                prefix(past(stages),past(rows)[:-1],cap)

    def test_leave_one_geometry_out(self):
        y=[{**a,"replay_gap_ueh":1e7} if a["R_A"]==1.5 else a for a in self.y]
        pred,_=evaluate(self.x,y)
        for a,b in zip(self.pred,pred):
            if a["R_A"]==1.5:
                for k in MODELS:
                    self.assertEqual(a[k],b[k])
        self.assertEqual(len(pred),180)
        self.assertTrue(all(np.isfinite(r[k]) and r[k]>0 for r in pred for k in MODELS))

    def test_regression_examples(self):
        x=np.arange(8,dtype=float)
        np.testing.assert_allclose(quantiles(x,2*x+3,4.5),[12]*3,atol=1e-9)
        y=np.array([0.]*4+[1.]*4)
        self.assertEqual(tree(x[:,None],y,[1],1),0.)
        self.assertEqual(tree(x[:,None],y,[7],1),1.)

    def test_outcomes(self):
        self.assertTrue(all(0<=x["gp_probability"]<=1 for x in self.prob))
        self.assertEqual(len(self.prob),216)
        self.assertEqual({y["first_cap"] for y in self.y},{4000,5000,6000})
        self.assertEqual({y["first_cap"] for y in self.y if y["R_A"]==1.5},{5000})
        err,cal=summarize(self.pred,self.prob)
        self.assertEqual((len(err),len(cal)),(20,24))
        rows,scores=score_screens(self.data,self.prob)
        self.assertTrue(all(not x["gp_screen"] for x in rows if x["R_A"]<=1.))
        self.assertTrue(all(x["early"]==0 for x in scores if x["tol_ueh"] in (5,10)))
        self.assertTrue(all(x["misses"]==1 for x in scores if x["tol_ueh"]==50))
        self.assertTrue(all(r["omitted_h"]>=0 for r in rows))

    def test_decision_gate(self):
        good=State(integrity_pass=True,sector_pass=True,resources_ok=True,noise_free=True,
                   tail_changes_ueh=(.02,.01),two_site_dw=1e-8,next_cap_available=True,
                   representation_checked=True,calibrated_upper_ueh=2.,calibrated_for_domain=True,
                   polished=True,replay_pass=True)
        self.assertEqual(decide(good,5),"stop")
        for change,action in [
                (dict(replay_pass=None),"validate"),(dict(polished=False),"polish"),
                (dict(replay_pass=False),"diagnose"),(dict(sector_pass=None),"diagnose"),
                (dict(resources_ok=False),"hold"),(dict(noise_free=False),"continue"),
                (dict(tail_changes_ueh=(3.,.02)),"extra_sweeps"),(dict(two_site_dw=1e-5),"increase_M"),
                (dict(representation_checked=False),"diagnose"),(dict(two_site_dw=None),"diagnose"),
                (dict(calibrated_for_domain=False),"conventional_fallback"),
                (dict(calibrated_upper_ueh=np.nan),"conventional_fallback")]:
            self.assertEqual(decide(replace(good,**change),5),action)
        with self.assertRaises(ValueError):
            decide(good,-1)


if __name__=="__main__":
    unittest.main()
