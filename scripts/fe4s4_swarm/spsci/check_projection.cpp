// Independent check of the projected energy <psi|H P|psi>/<psi|P|psi>, P = projector onto S=0. Shares no code with spsci_core.cpp.
//   pairs    : direct comparison of all configuration pairs (no hashing, no excitation generation)
//   elements : H = sum h_pq p+q + 1/2 sum (pq|rs) p+ r+ s q, operators applied one at a time to interleaved modes 2p+spin
//   projector: overlap table passed in, from quadrature over spin rotations
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <vector>
#include <omp.h>
typedef uint64_t W; typedef int64_t L;
#define POP __builtin_popcountll
struct Det { W s[2]; };
static inline bool op(Det &d, int p, int t, bool create, int &sign) {
  W bit = 1ULL << p;
  if (((d.s[t] & bit) != 0) == create) return false;
  int before = POP(d.s[0] & (bit - 1)) + POP(d.s[1] & (bit - 1)) + ((t && (d.s[0] & bit)) ? 1 : 0);
  if (before & 1) sign = -sign;
  d.s[t] ^= bit;
  return true;
}
// configurations sorted by (occ, dbl); determinants ptr[K]..ptr[K+1] with alpha words al, beta words be, coefficients c (interleaved phase)
// ov[k*20+f]: projector element for k open shells and f exchanged pairs. out = {w, HP, H, connected pairs, <psi|S^2|psi>}
extern "C" void check_s2(int n, L nc, const W *occ, const W *dbl, const L *ptr, const W *al, const double *c, const double *ov, double *out) {
  (void)n;
  double w = 0, s2 = 0;
  #pragma omp parallel for schedule(dynamic, 256) reduction(+ : w, s2)
  for (L K = 0; K < nc; K++) {
    int n_open = POP(occ[K] & ~dbl[K]);
    const double *O = ov + 20 * n_open;
    for (L i = ptr[K]; i < ptr[K + 1]; i++) {
      s2 += c[i] * c[i] * (0.5 * n_open);
      for (L j = ptr[K]; j < ptr[K + 1]; j++) {
        int f = POP(al[i] ^ al[j]) / 2;
        w += c[i] * c[j] * O[f];
        if (f == 1) s2 += c[i] * c[j];
      }
    }
  }
  out[0] = w; out[1] = s2;
}
extern "C" void check(int n, const double *h, const double *g, L nc, const W *occ, const W *dbl, const L *ptr, const W *al, const W *be,
                      const double *c, const double *ov, int verbose, double *out) {
  std::vector<L> gp;
  for (L k = 0; k < nc; k++) if (!k || occ[k] != occ[k - 1]) gp.push_back(k);
  L ng = gp.size(); gp.push_back(nc);
  auto G = [&](int p, int q, int r, int s) { return g[((p * n + q) * n + r) * n + s]; };
  double w = 0, ep = 0, eu = 0, s2 = 0; L np = 0, done = 0; double t0 = omp_get_wtime();
  auto pair = [&](L K, L M, double &hp, double &hu) {  // bra K, ket M
    if (ptr[K + 1] - ptr[K] > ptr[M + 1] - ptr[M]) std::swap(K, M);
    W open = occ[M] & ~dbl[M]; const double *O = ov + 20 * POP(open);
    int cr[4], an[4], ncr = 0, nan = 0;
    for (W x = (occ[K] ^ occ[M]) | (dbl[K] ^ dbl[M]); x; x &= x - 1) {
      int p = __builtin_ctzll(x);
      int d = int(occ[K] >> p & 1) + int(dbl[K] >> p & 1) - int(occ[M] >> p & 1) - int(dbl[M] >> p & 1);
      for (; d > 0; d--) cr[ncr++] = p;
      for (; d < 0; d++) an[nan++] = p;
    }
    for (L i = ptr[K]; i < ptr[K + 1]; i++) {
      double vp = 0, vu = 0;
      auto add = [&](const Det &m, double v) {  // m lies in configuration M
        W a = m.s[0] & open; double x = 0;
        for (L j = ptr[M]; j < ptr[M + 1]; j++) { int f = POP((al[j] & open) ^ a) / 2; x += O[f] * c[j]; if (!f) vu += v * c[j]; }
        vp += v * x;
      };
      Det d0 = {{al[i], be[i]}};
      auto two = [&](int p, int q, int r, int s, double f) {
        double v = f * G(p, q, r, s); if (v == 0) return;
        for (int t = 0; t < 2; t++) for (int u = 0; u < 2; u++) {
          Det d = d0; int sg = 1;
          if (op(d, p, t, false, sg) && op(d, r, u, false, sg) && op(d, s, u, true, sg) && op(d, q, t, true, sg)) add(d, v * sg);
        }
      };
      auto quad = [&](int a, int b, int x, int y) {  // all distinct orderings of creators {a,b} and annihilators {x,y}
        if (a == b && x == y) two(a, x, b, y, .5);
        else { two(a, x, b, y, 1.); if (a != b && x != y) two(a, y, b, x, 1.); }
      };
      auto one = [&](int p, int q) {
        for (int t = 0; t < 2; t++) { Det d = d0; int sg = 1; if (op(d, p, t, false, sg) && op(d, q, t, true, sg)) add(d, h[p * n + q] * sg); }
      };
      if (ncr == 2) quad(cr[0], cr[1], an[0], an[1]);
      else if (ncr == 1) { one(cr[0], an[0]); for (int t = 0; t < n; t++) quad(cr[0], t, an[0], t); }
      else for (int t = 0; t < n; t++) { one(t, t); for (int u = t; u < n; u++) quad(t, u, t, u); }
      hp += c[i] * vp; hu += c[i] * vu;
    }
  };
  #pragma omp parallel for schedule(dynamic, 256) reduction(+ : w, ep, eu, s2, np)
  for (L K = 0; K < nc; K++) {
    int n_open = POP(occ[K] & ~dbl[K]);
    const double *O = ov + 20 * n_open;
    for (L i = ptr[K]; i < ptr[K + 1]; i++) {
      s2 += c[i] * c[i] * (0.5 * n_open);
      for (L j = ptr[K]; j < ptr[K + 1]; j++) {
        int f = POP(al[i] ^ al[j]) / 2;
        w += c[i] * c[j] * O[f];
        if (f == 1) s2 += c[i] * c[j];
      }
    }
    double p = 0, u = 0; pair(K, K, p, u);
    double p2 = 0, u2 = 0; W d = dbl[K];
    L gk = std::upper_bound(gp.begin(), gp.end(), K) - gp.begin() - 1;
    for (L q = gk; q < ng; q++) {
      int left = 4 - POP(occ[K] ^ occ[gp[q]]); if (left < 0) continue;
      L hi = gp[q + 1];
      for (L M = std::max(gp[q], K + 1); M < hi; M++) if (POP(d ^ dbl[M]) <= left) { pair(K, M, p2, u2); np++; }
    }
    ep += p + 2 * p2; eu += u + 2 * u2;
    if (verbose) { L z;
      #pragma omp atomic capture
      z = ++done;
      if (z % (nc / 20 + 1) == 0) { printf("  %lld/%lld configurations, %.0f s\n", (long long)z, (long long)nc, omp_get_wtime() - t0); fflush(stdout); } }
  }
  out[0] = w; out[1] = ep; out[2] = eu; out[3] = double(np); out[4] = s2;
}
