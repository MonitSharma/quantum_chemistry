"""Summarize B8 parent productivity concentration and associations."""
from __future__ import annotations
import csv,json
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr
ROOT=Path(__file__).resolve().parents[2]
def main():
 rows=list(csv.DictReader((ROOT/'results/qat_phase_b8_2fe2s/B8_PRODUCTIVE_PARENTS.csv').open(encoding='utf-8'))); out={}
 for source in ('G128','C5','C4'):
  r=[x for x in rows if x['source']==source]; vals=np.array([float(x['sum_PT2_like_external']) for x in r]); ranks=np.array([int(x['rank']) for x in r]); mixed=np.array([x['mixed_spin']=='True' for x in r]); total=float(vals.sum())
  nonhf=np.array([v for v,x in zip(vals,r) if int(x['source_index'])!=0]); nonhf_total=float(nonhf.sum())
  top_shares={str(n):float(np.sort(vals)[::-1][:n].sum()/total) for n in (10,25,50,100)}
  nonhf_top_shares={str(n):float(np.sort(nonhf)[::-1][:n].sum()/nonhf_total) for n in (10,25,50,100)}
  rank_means={str(k):float(vals[ranks==k].mean()) for k in sorted(set(ranks))}
  mixed_means={'mixed':float(vals[mixed].mean()),'non_mixed':float(vals[~mixed].mean())}
  nonhf_rows=[x for x in r if int(x['source_index'])!=0]; nonhf_ranks=np.array([int(x['rank']) for x in nonhf_rows]); nonhf_mix=np.array([x['mixed_spin']=='True' for x in nonhf_rows])
  out[source]={'parent_count':len(r),'metric':'sum_PT2_like_external','total':total,'top_n_share':top_shares,'non_hf_total':nonhf_total,'non_hf_top_n_share':nonhf_top_shares,'max':float(vals.max()),'spearman_rank_vs_productivity':{'rho':float(spearmanr(ranks,vals).statistic),'pvalue':float(spearmanr(ranks,vals).pvalue)},'non_hf_spearman_rank_vs_productivity':{'rho':float(spearmanr(nonhf_ranks,nonhf).statistic),'pvalue':float(spearmanr(nonhf_ranks,nonhf).pvalue)},'rank_mean_productivity':rank_means,'mixed_spin_mean_productivity':mixed_means,'mixed_spin_fraction':float(mixed.mean()),'non_hf_mixed_spin_mean_productivity':{'mixed':float(nonhf[nonhf_mix].mean()) if nonhf_mix.any() else 0.0,'non_mixed':float(nonhf[~nonhf_mix].mean()) if (~nonhf_mix).any() else 0.0}}
 payload={'schema_version':1,'status':'B8_PRODUCTIVITY_SUMMARY_READY','sources':out,'interpretation':'Top-parent concentration and rank/mixed-spin associations are descriptive mechanism evidence, not a new recovery optimization.','provider_calls':0,'emulator_hqc':0,'physical_hqc':0}
 p=ROOT/'results/qat_phase_b8_2fe2s/B8_PRODUCTIVITY_SUMMARY.json'; p.write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n',encoding='utf-8'); print(json.dumps(payload,indent=2,sort_keys=True))
if __name__=='__main__': main()
