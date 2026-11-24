import numpy as np, json
from scipy.stats import hypergeom, chisquare
d={"2Fe500k_a":({"0":34,"1":453,"2":2264,"3":4996,"4":4835,"5":1572},20,15),
   "2Fe500k_b":({"0":6,"1":135,"2":874,"3":2625,"4":2995,"5":1031},20,15),
   "2Fe100k_a":({"0":3,"1":86,"2":461,"3":1089,"4":959,"5":314},20,15),
   "2Fe100k_b":({"0":1,"1":21,"2":156,"3":527,"4":577,"5":223},20,15),
   "4Fe_a":({"2":5,"3":26,"4":303,"5":1355,"6":2977,"7":3523,"8":2019,"9":431},36,27),
   "4Fe_b":({"2":16,"3":173,"4":1201,"5":4477,"6":8928,"7":9095,"8":4572,"9":916},36,27)}
out={}
for k,(h,n,ne) in d.items():
    nv=n-ne; ks=np.arange(0,min(ne,nv)+1)
    # rank k = number of electrons moved from occupied (ne) to virtual (nv): hypergeom of picking k virtuals among ne draws
    p=hypergeom(n,nv,ne).pmf(ks)
    obs=np.array([h.get(str(x),0) for x in ks]); N=obs.sum()
    mean=(ks*obs).sum()/N; mean0=(ks*p).sum()
    m=p*N>5
    exp=p*N; chi=((obs-exp)**2/np.where(exp>0,exp,1))[m].sum()
    # top-rank enrichment: observed/expected for rank<=2
    enr=obs[ks<=2].sum()/exp[ks<=2].sum()
    out[k]=dict(N=int(N),mean_rank=round(mean,3),null_mean=round(mean0,3),chi2=round(chi,1),dof=int(m.sum()-1),low_rank_enrichment=round(enr,2),
                obs=obs.tolist(),exp=np.round(exp,1).tolist())
    print(k,out[k])
json.dump(out,open('rank_null_test.json','w'),indent=1)
