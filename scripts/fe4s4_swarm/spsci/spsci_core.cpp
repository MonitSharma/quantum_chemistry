// Spin-projected selected CI core (CPU/OpenMP). C ABI, driven by spsci.py.
//
// Method after PrOSCI (arXiv:2612.29406); this is an independent implementation and shares no code with it.
//   hbuild/matvec : H in a list of selected (alpha,beta) determinants
//   rdm           : energy tensors t_pq, T_pqrs with E = sum t h + sum T (pq|rs)
//   select        : Epstein-Nesbet ranking of external determinants, optionally restricted to string pools
//   project       : exact <psi|H P_S0|psi> / <psi|P_S0|psi> for Ms = 0 (Loewdin projection onto S = 0)
// Determinants: alpha and beta occupation words, alpha creators left of beta, ascending orbitals.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
#include <omp.h>
#ifdef __AVX512F__
#include <immintrin.h>
#endif
typedef uint64_t u64; typedef int64_t i64;
static inline int pc(u64 x){return __builtin_popcountll(x);}
static inline int tz(u64 x){return __builtin_ctzll(x);}
static inline u64 mix(u64 a,u64 b){u64 x=a*0x9E3779B97F4A7C15ULL ^ (b+0x7F4A7C159E3779B9ULL)*0xC2B2AE3D27D4EB4FULL;x^=x>>31;x*=0xBF58476D1CE4E5B9ULL;x^=x>>29;return x;}

struct Exc{float v;int16_t a,b;};
struct Ham{
  int n; std::vector<double> h,g,Jt,Kt,Jpp,Kpp;      // Jt[a,i,k]=(ai|kk), Kt[a,i,k]=(ak|ki)
  std::vector<Exc> os,ss; std::vector<i64> osp,ssp;   // heat-bath lists per occupied pair
  double G(int p,int q,int r,int s)const{return g[((size_t)(p*n+q)*n+r)*n+s];}
};
static Ham H;
extern "C" void set_ham(int n,const double*h,const double*g){
  H=Ham();H.n=n;H.h.assign(h,h+n*n);H.g.assign(g,g+(size_t)n*n*n*n);
  H.Jt.resize(n*n*n);H.Kt.resize(n*n*n);H.Jpp.resize(n*n);H.Kpp.resize(n*n);
  for(int a=0;a<n;a++)for(int i=0;i<n;i++)for(int k=0;k<n;k++){H.Jt[(a*n+i)*n+k]=H.G(a,i,k,k);H.Kt[(a*n+i)*n+k]=H.G(a,k,k,i);}
  for(int p=0;p<n;p++)for(int q=0;q<n;q++){H.Jpp[p*n+q]=H.G(p,p,q,q);H.Kpp[p*n+q]=H.G(p,q,q,p);}
  std::vector<std::vector<Exc>> O(n*n),S(n*n);
  #pragma omp parallel for collapse(2) schedule(dynamic)
  for(int i=0;i<n;i++)for(int j=0;j<n;j++){
    auto&o=O[i*n+j];auto&s=S[i*n+j];
    for(int a=0;a<n;a++)for(int b=0;b<n;b++){
      if(a!=i&&b!=j)o.push_back({(float)H.G(a,i,b,j),(int16_t)a,(int16_t)b});
      if(i<j&&a<b&&a!=i&&a!=j&&b!=i&&b!=j)s.push_back({(float)(H.G(a,i,b,j)-H.G(a,j,b,i)),(int16_t)a,(int16_t)b});}
    auto c=[](const Exc&x,const Exc&y){return std::fabs(x.v)>std::fabs(y.v);};
    std::sort(o.begin(),o.end(),c);std::sort(s.begin(),s.end(),c);}
  H.osp.assign(1,0);H.ssp.assign(1,0);
  for(auto&x:O){H.os.insert(H.os.end(),x.begin(),x.end());H.osp.push_back(H.os.size());}
  for(auto&x:S){H.ss.insert(H.ss.end(),x.begin(),x.end());H.ssp.push_back(H.ss.size());}
}
static inline double sg(u64 s,int i,int a){int lo=i<a?i:a,hi=i<a?a:i;u64 m=((1ULL<<hi)-1)&~((2ULL<<lo)-1);return (pc(s&m)&1)?-1.:1.;}
static double diag(u64 A,u64 B){
  const int n=H.n;double e=0;
  for(u64 x=A;x;x&=x-1){int p=tz(x);const double*J=&H.Jpp[p*n],*K=&H.Kpp[p*n];e+=H.h[p*n+p];
    for(u64 y=x&(x-1);y;y&=y-1){int q=tz(y);e+=J[q]-K[q];}
    for(u64 y=B;y;y&=y-1)e+=J[tz(y)];}
  for(u64 x=B;x;x&=x-1){int p=tz(x);const double*J=&H.Jpp[p*n],*K=&H.Kpp[p*n];e+=H.h[p*n+p];
    for(u64 y=x&(x-1);y;y&=y-1){int q=tz(y);e+=J[q]-K[q];}}
  return e;}
// single i->a in string S (other-spin string O)
static inline double el1(u64 S,u64 O,int i,int a){
  const int n=H.n;const double*J=&H.Jt[(a*n+i)*n],*K=&H.Kt[(a*n+i)*n];double v=H.h[a*n+i];
  for(u64 x=S;x;x&=x-1){int k=tz(x);v+=J[k]-K[k];}
  for(u64 x=O;x;x&=x-1)v+=J[tz(x)];
  return v*sg(S,i,a);}
static inline double el2s(u64 S,u64 T){ // same spin double S->T
  u64 r=S&~T,c=T&~S;int i=tz(r),j=tz(r&(r-1)),a=tz(c),b=tz(c&(c-1));
  double s=sg(S,i,a);u64 S1=(S^(1ULL<<i))|(1ULL<<a);s*=sg(S1,j,b);
  return s*(H.G(a,i,b,j)-H.G(a,j,b,i));}
static inline double el2o(u64 A,u64 B,u64 A2,u64 B2){
  int i=tz(A&~A2),a=tz(A2&~A),j=tz(B&~B2),b=tz(B2&~B);
  return sg(A,i,a)*sg(B,j,b)*H.G(a,i,b,j);}
static double elem(u64 A,u64 B,u64 A2,u64 B2){
  int da=pc(A^A2),db=pc(B^B2);
  if(da+db==0)return diag(A,B);
  if(da==2&&db==0)return el1(A,B,tz(A&~A2),tz(A2&~A));
  if(da==0&&db==2)return el1(B,A,tz(B&~B2),tz(B2&~B));
  if(da==4&&db==0)return el2s(A,A2);
  if(da==0&&db==4)return el2s(B,B2);
  if(da==2&&db==2)return el2o(A,B,A2,B2);
  return 0;}
extern "C" void diagonal(i64 D,const u64*A,const u64*B,double*out){
  #pragma omp parallel for schedule(static)
  for(i64 i=0;i<D;i++)out[i]=diag(A[i],B[i]);}

// ---------------------------------------------------------------- selected-space matrix
struct Space{ // determinants must be sorted by (A,B)
  i64 D=0;const u64*A,*B;std::vector<u64>ua,ub;std::vector<i64>ap,bp;std::vector<int32_t>bord,aid,bid;std::vector<u64>ba;
  std::vector<std::vector<int32_t>> sa;};
static Space V;
static const int BLK=512;
struct Block{std::vector<int32_t>idx;std::vector<float>val;std::vector<i64>ptr;};
static std::vector<Block> M;static std::vector<double> Hd;
template<class F> static inline void scan2(const u64*L,i64 lo,i64 hi,u64 b,F f){
  i64 k=lo;
#ifdef __AVX512F__
  __m512i vb=_mm512_set1_epi64(b),one=_mm512_set1_epi64(1);
  for(;k+8<=hi;k+=8){__m512i x=_mm512_xor_si512(_mm512_loadu_si512(L+k),vb);
    __m512i y=_mm512_and_si512(x,_mm512_sub_epi64(x,one));
    __mmask8 m1=_mm512_test_epi64_mask(y,y);
    if(!m1)continue;
    __m512i z=_mm512_and_si512(y,_mm512_sub_epi64(y,one));
    unsigned m=m1&(unsigned)_mm512_testn_epi64_mask(z,z);
    while(m){int t=__builtin_ctz(m);m&=m-1;f(k+t);}}
#endif
  for(;k<hi;k++)if(pc(L[k]^b)==2)f(k);}
extern "C" void space_set(i64 D,const u64*A,const u64*B){
  V=Space();V.D=D;V.A=A;V.B=B;M.clear();
  for(i64 i=0;i<D;i++)if(!i||A[i]!=A[i-1]){V.ua.push_back(A[i]);V.ap.push_back(i);}
  V.ap.push_back(D);
  V.bord.resize(D);for(i64 i=0;i<D;i++)V.bord[i]=i;
  std::vector<int32_t>&o=V.bord;
  // sort by (B,A): stable counting via std::sort is adequate up to 1e8
  std::sort(o.begin(),o.end(),[&](int32_t x,int32_t y){return B[x]!=B[y]?B[x]<B[y]:x<y;});
  V.ba.resize(D);V.bid.resize(D);V.aid.resize(D);
  for(i64 k=0;k<D;k++){if(!k||B[o[k]]!=B[o[k-1]]){V.ub.push_back(B[o[k]]);V.bp.push_back(k);}V.ba[k]=A[o[k]];V.bid[o[k]]=V.ub.size()-1;}
  V.bp.push_back(D);
  i64 na=V.ua.size();V.sa.resize(na);
  #pragma omp parallel for schedule(dynamic,64)
  for(i64 k=0;k<na;k++){for(i64 i=V.ap[k];i<V.ap[k+1];i++)V.aid[i]=k;
    auto&l=V.sa[k];scan2(V.ua.data(),0,na,V.ua[k],[&](i64 m){l.push_back(m);});}
}
// all connected j != i of determinant i
template<class F> static inline void conn(i64 i,F f){
  u64 a=V.A[i],b=V.B[i];int ka=V.aid[i],kb=V.bid[i];
  for(i64 j=V.ap[ka];j<V.ap[ka+1];j++)if(j!=i&&pc(b^V.B[j])<=4)f(j);
  for(i64 k=V.bp[kb];k<V.bp[kb+1];k++){i64 j=V.bord[k];if(j!=i&&pc(a^V.ba[k])<=4)f(j);}
  for(int m:V.sa[ka])scan2(V.B,V.ap[m],V.ap[m+1],b,f);}
extern "C" i64 hbuild(){
  i64 D=V.D,nb=(D+BLK-1)/BLK;M.clear();M.resize(nb);Hd.resize(D);i64 nnz=0;
  #pragma omp parallel for schedule(dynamic,4) reduction(+:nnz)
  for(i64 q=0;q<nb;q++){std::vector<int32_t>ix;std::vector<float>va;auto&K=M[q];K.ptr.push_back(0);
    for(i64 i=q*BLK;i<std::min(D,(q+1)*BLK);i++){u64 a=V.A[i],b=V.B[i];Hd[i]=diag(a,b);
      conn(i,[&](i64 j){double v=elem(a,b,V.A[j],V.B[j]);if(std::fabs(v)>1e-10){ix.push_back(j);va.push_back(v);}});
      K.ptr.push_back(ix.size());}
    K.idx.assign(ix.begin(),ix.end());K.val.assign(va.begin(),va.end());nnz+=ix.size();}
  return nnz;}
extern "C" void matvec(const double*x,double*y){
  i64 nb=M.size();
  #pragma omp parallel for schedule(dynamic,8)
  for(i64 q=0;q<nb;q++){auto&K=M[q];i64 i0=q*BLK;
    for(size_t r=0;r+1<K.ptr.size();r++){double s=Hd[i0+r]*x[i0+r];
      for(i64 k=K.ptr[r];k<K.ptr[r+1];k++)s+=(double)K.val[k]*x[K.idx[k]];
      y[i0+r]=s;}}}
extern "C" void getdiag(double*d){std::memcpy(d,Hd.data(),Hd.size()*8);}
extern "C" void diag_init(){
  i64 D=V.D;Hd.resize(D);
  #pragma omp parallel for schedule(static)
  for(i64 i=0;i<D;i++)Hd[i]=diag(V.A[i],V.B[i]);
}
// Symmetric matrix-free matvec: visits each pair (i < j) ONCE with hoisted opposite-spin indices/integrals.
static std::vector<std::vector<double>> mf_ybuf;
extern "C" void matvec_mf(const double*x,double*y){
  const i64 D=V.D;const int n=H.n;const int nt=omp_get_max_threads();
  if((int)mf_ybuf.size()!=nt)mf_ybuf.resize(nt);
  for(int t=0;t<nt;t++)if((i64)mf_ybuf[t].size()!=D)mf_ybuf[t].assign(D,0.);
  #pragma omp parallel
  {
    const int tid=omp_get_thread_num();
    double*ly=mf_ybuf[tid].data();
    std::memset(ly,0,sizeof(double)*(size_t)D);
    #pragma omp for schedule(dynamic,128)
    for(i64 i=0;i<D;i++){
      const u64 a=V.A[i],b=V.B[i];const int ka=V.aid[i],kb=V.bid[i];
      const double xi=x[i];double si=Hd[i]*xi;
      // Branch 1: same alpha (j > i)
      const i64 ahi=V.ap[ka+1];
      for(i64 j=i+1;j<ahi;j++){
        const u64 b2=V.B[j];const int db=pc(b^b2);
        if(db<=4){
          const double v=(db==2)?el1(b,a,tz(b&~b2),tz(b2&~b)):el2s(b,b2);
          if(std::fabs(v)>1e-10){si+=v*x[j];ly[j]+=v*xi;}
        }
      }
      // Branch 2: same beta (j > i)
      const i64 blo=V.bp[kb],bhi=V.bp[kb+1];
      for(i64 k=blo;k<bhi;k++){
        const i64 j=V.bord[k];
        if(j>i){
          const u64 a2=V.ba[k];const int da=pc(a^a2);
          if(da<=4){
            const double v=(da==2)?el1(a,b,tz(a&~a2),tz(a2&~a)):el2s(a,a2);
            if(std::fabs(v)>1e-10){si+=v*x[j];ly[j]+=v*xi;}
          }
        }
      }
      // Branch 3: opposite spin (m > ka guarantees j > i), hoist alpha index/sign & integral slice
      for(int m:V.sa[ka]){
        if(m<=ka)continue;
        const u64 a2=V.ua[m];
        const int ii=tz(a&~a2),aa=tz(a2&~a);
        const double sa_x=sg(a,ii,aa);
        const double*Gp=&H.g[((size_t)(aa*n+ii)*n)*n];
        scan2(V.B,V.ap[m],V.ap[m+1],b,[&](i64 j){
          const u64 b2=V.B[j];
          const int jj=tz(b&~b2),bb=tz(b2&~b);
          const double v=sa_x*sg(b,jj,bb)*Gp[bb*n+jj];
          if(std::fabs(v)>1e-10){si+=v*x[j];ly[j]+=v*xi;}
        });
      }
      ly[i]+=si;
    }
  }
  #pragma omp parallel for schedule(static)
  for(i64 i=0;i<D;i++){
    double s=0.;
    for(int t=0;t<nt;t++)s+=mf_ybuf[t][i];
    y[i]=s;
  }
}
extern "C" void matvec_mf_free(){std::vector<std::vector<double>>().swap(mf_ybuf);}
// double-precision Rayleigh quotient without the stored matrix
extern "C" double rayleigh(const double*c){
  double e=0;
  #pragma omp parallel for schedule(dynamic,256) reduction(+:e)
  for(i64 i=0;i<V.D;i++){u64 a=V.A[i],b=V.B[i];double s=diag(a,b)*c[i];
    conn(i,[&](i64 j){s+=elem(a,b,V.A[j],V.B[j])*c[j];});e+=s*c[i];}
  return e;}
// E = sum t_pq h_pq + sum T_pqrs (pq|rs)
extern "C" void rdm(const double*c,double*t,double*T){
  const int n=H.n;size_t n4=(size_t)n*n*n*n;std::memset(t,0,8*n*n);std::memset(T,0,8*n4);
  #pragma omp parallel
  {std::vector<double>lt(n*n,0.),lT(n4,0.);
   auto X=[&](int p,int q,int r,int s)->double&{return lT[((size_t)(p*n+q)*n+r)*n+s];};
   auto one=[&](u64 S,u64 O,u64 S2,double w){int i=tz(S&~S2),a=tz(S2&~S);w*=sg(S,i,a);lt[a*n+i]+=w;
     for(u64 x=S;x;x&=x-1){int k=tz(x);X(a,i,k,k)+=w;X(a,k,k,i)-=w;}
     for(u64 x=O;x;x&=x-1){int k=tz(x);X(a,i,k,k)+=w;}};
   auto two=[&](u64 S,u64 S2,double w){u64 r=S&~S2,cc=S2&~S;int i=tz(r),j=tz(r&(r-1)),a=tz(cc),b=tz(cc&(cc-1));
     double s=sg(S,i,a);u64 S1=(S^(1ULL<<i))|(1ULL<<a);w*=s*sg(S1,j,b);X(a,i,b,j)+=w;X(a,j,b,i)-=w;};
   #pragma omp for schedule(dynamic,256)
   for(i64 i=0;i<V.D;i++){u64 a=V.A[i],b=V.B[i];double w=c[i]*c[i];
     for(int sp=0;sp<2;sp++){u64 S=sp?b:a,O=sp?a:b;
       for(u64 x=S;x;x&=x-1){int p=tz(x);lt[p*n+p]+=w;
         for(u64 y=S;y;y&=y-1){int q=tz(y);if(q!=p){X(p,p,q,q)+=.5*w;X(p,q,q,p)-=.5*w;}}
         for(u64 y=O;y;y&=y-1)X(p,p,tz(y),tz(y))+=.5*w;}}
     conn(i,[&](i64 j){if(j<i)return;double ww=2*c[i]*c[j];u64 a2=V.A[j],b2=V.B[j];int da=pc(a^a2),db=pc(b^b2);
       if(da==2&&db==0)one(a,b,a2,ww);else if(da==0&&db==2)one(b,a,b2,ww);
       else if(da==4)two(a,a2,ww);else if(db==4)two(b,b2,ww);
       else{int ii=tz(a&~a2),aa=tz(a2&~a),jj=tz(b&~b2),bb=tz(b2&~b);X(aa,ii,bb,jj)+=ww*sg(a,ii,aa)*sg(b,jj,bb);}});}
   #pragma omp critical
   {for(int k=0;k<n*n;k++)t[k]+=lt[k];for(size_t k=0;k<n4;k++)T[k]+=lT[k];}}}

// ---------------------------------------------------------------- hash sets
struct DetSet{std::vector<i64>s;u64 m=0;const u64*A,*B;
  void build(i64 D,const u64*A_,const u64*B_){A=A_;B=B_;u64 c=16;while(c<(u64)D*2)c<<=1;m=c-1;s.assign(c,-1);
    for(i64 i=0;i<D;i++){u64 h=mix(A[i],B[i])&m;while(s[h]>=0)h=(h+1)&m;s[h]=i;}}
  i64 find(u64 a,u64 b)const{u64 h=mix(a,b)&m;while(s[h]>=0){i64 i=s[h];if(A[i]==a&&B[i]==b)return i;h=(h+1)&m;}return -1;}};
struct StrSet{std::vector<u64>s;u64 m=0;bool on=false;
  void build(i64 k,const u64*x){on=k>0;if(!on)return;u64 c=16;while(c<(u64)k*3)c<<=1;m=c-1;s.assign(c,~0ULL);
    for(i64 i=0;i<k;i++){u64 h=mix(x[i],1)&m;while(s[h]!=~0ULL&&s[h]!=x[i])h=(h+1)&m;s[h]=x[i];}}
  bool has(u64 x)const{u64 h=mix(x,1)&m;while(s[h]!=~0ULL){if(s[h]==x)return true;h=(h+1)&m;}return false;}};
// enumerate connections a of (A,B) with |H c| >= eps ; f(a,b,H*c)
// pre(a,b) is tested before the matrix element is computed
template<class P,class F> static inline void gen(u64 A,u64 B,double c,double eps,P pre,F f){
  const int n=H.n;u64 full=(n==64)?~0ULL:((1ULL<<n)-1);double ac=std::fabs(c);
  if(eps<=0){ // unscreened: loop over empty orbitals directly instead of the sorted lists
    for(int sp=0;sp<2;sp++){u64 S=sp?B:A,O=sp?A:B,W=full&~S;
      for(u64 x=S;x;x&=x-1){int i=tz(x);u64 Si=S^(1ULL<<i);
        for(u64 y=W;y;y&=y-1){int a=tz(y);u64 S2=Si|(1ULL<<a);if(sp?pre(A,S2):pre(S2,B)){double v=el1(S,O,i,a)*c;if(sp)f(A,S2,v);else f(S2,B,v);}}
        for(u64 z=x&(x-1);z;z&=z-1){u64 S0=Si^(z&-z);
          for(u64 y=W;y;y&=y-1)for(u64 q=y&(y-1);q;q&=q-1){u64 S2=S0|(y&-y)|(q&-q);
            if(sp?pre(A,S2):pre(S2,B)){double v=el2s(S,S2)*c;if(sp)f(A,S2,v);else f(S2,B,v);}}}}}
    for(u64 x=A;x;x&=x-1)for(u64 p=full&~A;p;p&=p-1){u64 A2=A^(x&-x)^(p&-p);int i=tz(x),a=tz(p);double sa=sg(A,i,a)*c;
      for(u64 y=B;y;y&=y-1)for(u64 q=full&~B;q;q&=q-1){u64 B2=B^(y&-y)^(q&-q);
        if(pre(A2,B2)){int j=tz(y),b=tz(q);f(A2,B2,sa*sg(B,j,b)*H.G(a,i,b,j));}}}
    return;}
  for(int sp=0;sp<2;sp++){u64 S=sp?B:A,O=sp?A:B;
    for(u64 x=S;x;x&=x-1){int i=tz(x);
      for(u64 y=full&~S;y;y&=y-1){int a=tz(y);u64 S2=S^(1ULL<<i)^(1ULL<<a);if(!(sp?pre(A,S2):pre(S2,B)))continue;
        double v=el1(S,O,i,a)*c;if(std::fabs(v)<eps||v==0)continue;if(sp)f(A,S2,v);else f(S2,B,v);}
      for(u64 z=x&(x-1);z;z&=z-1){int j=tz(z);u64 S0=S^(1ULL<<i)^(1ULL<<j);
        for(i64 k=H.ssp[i*n+j];k<H.ssp[i*n+j+1];k++){const Exc&e=H.ss[k];if(std::fabs(e.v)*ac<eps||e.v==0)break;
          u64 ab=(1ULL<<e.a)|(1ULL<<e.b);if(S&ab)continue;u64 S2=S0|ab;if(!(sp?pre(A,S2):pre(S2,B)))continue;double v=el2s(S,S2)*c;
          if(sp)f(A,S2,v);else f(S2,B,v);}}}}
  for(u64 x=A;x;x&=x-1){int i=tz(x);for(u64 y=B;y;y&=y-1){int j=tz(y);
    for(i64 k=H.osp[i*n+j];k<H.osp[i*n+j+1];k++){const Exc&e=H.os[k];if(std::fabs(e.v)*ac<eps||e.v==0)break;
      if((A>>e.a&1)||(B>>e.b&1))continue;
      u64 A2=A^(1ULL<<i)^(1ULL<<e.a),B2=B^(1ULL<<j)^(1ULL<<e.b);if(!pre(A2,B2))continue;
      f(A2,B2,sg(A,i,e.a)*sg(B,j,e.b)*H.G(e.a,i,e.b,j)*c);}}}}
struct Rec{u64 a,b;double v;};struct Cand{u64 a,b;float e;};
// Select up to nadd external determinants by |r^2/(E-Haa)|. Pools (na,nb>0) restrict candidates when restrict!=0;
// otherwise they only define the pool share of E2. out2 = {E2 all generated, E2 in pool, n external, n generated}
extern "C" i64 select_ext(i64 D,const u64*A,const u64*B,const double*c,double E,double eps,int npass,
    i64 na,const u64*pa,i64 nb,const u64*pb,int restrict_,i64 nadd,u64*oa,u64*ob,double*out2){
  DetSet S;S.build(D,A,B);StrSet PA,PB;PA.build(na,pa);PB.build(nb,pb);bool pool=PA.on&&PB.on;
  const int Q=1024;int nt=omp_get_max_threads();std::vector<Cand>best;double e2=0,e2p=0;i64 next=0,ngen=0;
  for(int ps=0;ps<npass;ps++){
    std::vector<std::vector<std::vector<Rec>>> buf(nt,std::vector<std::vector<Rec>>(Q));
    #pragma omp parallel
    {auto&bf=buf[omp_get_thread_num()];
     #pragma omp for schedule(dynamic,64)
     for(i64 i=0;i<D;i++)gen(A[i],B[i],c[i],eps,[&](u64 a,u64 b){
       if(npass>1&&(int)((mix(a,b)>>44)%npass)!=ps)return false;
       return !(restrict_&&pool)||(PA.has(a)&&PB.has(b));},[&](u64 a,u64 b,double v){u64 h=mix(a,b);
       bf[h>>54].push_back({a,b,v});});}
    #pragma omp parallel for schedule(dynamic) reduction(+:e2,e2p,next,ngen)
    for(int q=0;q<Q;q++){std::vector<Rec>w;size_t s=0;for(auto&x:buf)s+=x[q].size();w.reserve(s);
      for(auto&x:buf){w.insert(w.end(),x[q].begin(),x[q].end());std::vector<Rec>().swap(x[q]);}
      ngen+=s;std::sort(w.begin(),w.end(),[](const Rec&x,const Rec&y){return x.a!=y.a?x.a<y.a:x.b<y.b;});
      std::vector<Cand>loc;
      for(size_t k=0;k<w.size();){u64 a=w[k].a,b=w[k].b;double r=0;for(;k<w.size()&&w[k].a==a&&w[k].b==b;k++)r+=w[k].v;
        if(S.find(a,b)>=0)continue;double e=r*r/(E-diag(a,b));next++;e2+=e;
        if(pool&&PA.has(a)&&PB.has(b))e2p+=e;
        loc.push_back({a,b,(float)std::fabs(e)});}
      if(nadd>0){if((i64)loc.size()>nadd){std::nth_element(loc.begin(),loc.begin()+nadd,loc.end(),[](const Cand&x,const Cand&y){return x.e>y.e;});loc.resize(nadd);}
        #pragma omp critical
        best.insert(best.end(),loc.begin(),loc.end());}}
    if((i64)best.size()>nadd){std::nth_element(best.begin(),best.begin()+nadd,best.end(),[](const Cand&x,const Cand&y){return x.e!=y.e?x.e>y.e:(x.a!=y.a?x.a<y.a:x.b<y.b);});best.resize(nadd);}}
  for(size_t k=0;k<best.size();k++){oa[k]=best[k].a;ob[k]=best[k].b;}
  out2[0]=e2;out2[1]=e2p;out2[2]=next;out2[3]=ngen;return best.size();}

// ---------------------------------------------------------------- Loewdin projection onto S=0 (Ms=0)
static inline int site_par(u64 a,u64 b){int s=0;for(u64 x=a;x;x&=x-1)s+=pc(b&((x&-x)-1));return s&1;}
// out = {w, <psi|H P|psi>, n configurations, members-weighted hits}. eps screens |H_ab c_b| (0 = exact)
extern "C" void project(i64 D,const u64*A,const u64*B,const double*c,double eps,double*out){
  std::vector<int32_t>o(D);for(i64 i=0;i<D;i++)o[i]=i;
  auto key=[&](i64 i){return std::pair<u64,u64>(A[i]&B[i],A[i]^B[i]);};
  std::sort(o.begin(),o.end(),[&](int32_t x,int32_t y){return key(x)<key(y);});
  std::vector<u64>kd,ko;std::vector<i64>kp;std::vector<u64>al(D);std::vector<double>cs(D);
  for(i64 k=0;k<D;k++){i64 i=o[k];auto K=key(i);if(!k||K!=key(o[k-1])){kd.push_back(K.first);ko.push_back(K.second);kp.push_back(k);}
    al[k]=A[i]&K.second;cs[k]=c[i]*(site_par(A[i],B[i])?-1.:1.);}
  kp.push_back(D);DetSet KS;KS.build(kd.size(),kd.data(),ko.data());
  u64 fm=(1ULL<<33)-1;while((fm>>1)>(u64)kd.size()*64&&fm>1023)fm>>=1;      // one-hash bit filter
  std::vector<u64>bf((fm+1)/64,0);for(size_t k=0;k<kd.size();k++){u64 h=mix(kd[k],ko[k])>>7&fm;bf[h>>6]|=1ULL<<(h&63);}
  double P[33][33];for(int m=0;m<=32;m++){double b=1;for(int k=0;k<=m;k++){P[m][k]=((k&1)?-1.:1.)/((m+1)*b);b=b*(m-k)/(k+1);}} // open=2m, k flips
  auto pp=[&](i64 K,u64 alpha){const double*q=P[pc(ko[K])/2];double s=0;for(i64 k=kp[K];k<kp[K+1];k++)s+=q[pc(al[k]^alpha)/2]*cs[k];return s;};
  double w=0,e=0;i64 hits=0;
  #pragma omp parallel for schedule(dynamic,64) reduction(+:w,e,hits)
  for(i64 i=0;i<D;i++){i64 K=KS.find(A[i]&B[i],A[i]^B[i]);double x=pp(K,A[i]&ko[K])*(site_par(A[i],B[i])?-1.:1.);
    w+=c[i]*x;e+=c[i]*diag(A[i],B[i])*x;
    gen(A[i],B[i],c[i],eps,[&](u64 a,u64 b){u64 h=mix(a&b,a^b)>>7&fm;return (bool)(bf[h>>6]>>(h&63)&1);},[&](u64 a,u64 b,double v){u64 d=a&b,s=a^b;
      i64 L=KS.find(d,s);if(L<0)return;hits+=kp[L+1]-kp[L];e+=v*pp(L,a&s)*(site_par(a,b)?-1.:1.);});}
  out[0]=w;out[1]=e;out[2]=kd.size();out[3]=hits;}
