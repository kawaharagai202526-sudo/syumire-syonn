// 玉ひとつと、ちょうつがいで回る部品のための小さな物理エンジン（単位は cm・秒・グラム）。
//   ・空中と板の上 … 剛体球の衝突・摩擦・回転を、力積で解く（固定刻み）
//   ・2本レールの上 … 玉の中心が通る曲線に沿って、転がりの慣性を入れた運動方程式を解く
// Python から ctypes で呼ぶ。
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>
#include <algorithm>
using std::vector;

struct V { double x, y, z; };
static inline V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline V operator*(V a, double s) { return {a.x * s, a.y * s, a.z * s}; }
static inline double dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static inline double len(V a) { return std::sqrt(dot(a, a)); }
static inline V norm(V a) { double l = len(a); return l > 1e-12 ? a * (1 / l) : V{0, 0, 1}; }
static V rotAxis(V v, V k, double th) {
  double c = std::cos(th), s = std::sin(th);
  return v * c + cross(k, v) * s + k * (dot(k, v) * (1 - c));
}
struct Q { double w, x, y, z; };
static void qstep(Q &q, V w, double dt) {
  double a = len(w) * dt;
  if (a < 1e-12) return;
  V k = norm(w);
  double s = std::sin(a / 2), c = std::cos(a / 2);
  Q d{c, k.x * s, k.y * s, k.z * s};
  Q r{d.w * q.w - d.x * q.x - d.y * q.y - d.z * q.z, d.w * q.x + d.x * q.w + d.y * q.z - d.z * q.y,
      d.w * q.y - d.x * q.z + d.y * q.w + d.z * q.x, d.w * q.z + d.x * q.y - d.y * q.x + d.z * q.w};
  double l = std::sqrt(r.w * r.w + r.x * r.x + r.y * r.y + r.z * r.z);
  q = {r.w / l, r.x / l, r.y / l, r.z / l};
}

// 形ひとつ = 24個の double
//  0 type(0:角丸の箱 1:カプセル 2:輪 3:平面)  1 id  2..4 中心p  5..13 回転行列(列=局所軸, 行優先)
//  14..16 半寸法h（カプセル:h.x=半長(局所x軸)、輪:h.x=大半径）  17 丸み/太さ rr  18 はね返り e  19 摩擦 mu
//  20 body(-1:固定, それ以外:ちょうつがい番号)  21 有効になる時刻  22 転がり抵抗  23 予備
struct Prim {
  int type, id, body;
  V p, ax, ay, az, h;
  double rr, e, mu, tOn, crr;
};
// ちょうつがい = 24個の double
//  0..2 支点o 3..5 軸 6 慣性J 7 初期角 8 減衰 9 A1 10 phi1 11 A2 12 phi2 13 ばねk 14 ばね中心 15 lo 16 hi 17 止めのはね返り
//  18 掛け金(1で固定から始まる) 19 掛け金を外す引き金の形 id（玉が触れたら） 20 外れるまでの遅れ秒 21 乾いた摩擦トルク 22 id 23 予備
struct Hinge {
  V o, a;
  double J, th, om, c, A1, p1, A2, p2, k, th0, lo, hi, eL, delay, dry;
  int latched, trig, id;
  double tRelease;
};

static bool closest(const Prim &P, V c, double r, V &n, double &d, V &q) {
  if (P.type == 3) {
    V nn = P.az;
    double dist = dot(c - P.p, nn);
    n = nn; d = r - dist; q = c - nn * dist;
    return d > 0;
  }
  V l = c - P.p;
  V u{dot(l, P.ax), dot(l, P.ay), dot(l, P.az)};
  if (P.type == 2) {  // 輪: 局所z軸が輪の軸
    double rho = std::sqrt(u.x * u.x + u.y * u.y);
    if (rho < 1e-9) return false;
    V cc{u.x / rho * P.h.x, u.y / rho * P.h.x, 0};
    V dd = u - cc;
    double L = len(dd);
    d = r + P.rr - L;
    if (d <= 0) return false;
    V nl = norm(dd);
    n = P.ax * nl.x + P.ay * nl.y + P.az * nl.z;
    q = P.p + P.ax * cc.x + P.ay * cc.y + P.az * cc.z + n * P.rr;
    return true;
  }
  V hh = P.h;
  if (P.type == 1) hh = {P.h.x, 0, 0};
  V k{std::clamp(u.x, -hh.x, hh.x), std::clamp(u.y, -hh.y, hh.y), std::clamp(u.z, -hh.z, hh.z)};
  V dd = u - k;
  double L = len(dd);
  double R = r + P.rr;
  if (L > R) return false;
  V nl;
  if (L > 1e-9) {
    nl = dd * (1 / L);
    d = R - L;
  } else {  // 中に入り込んだ場合は一番近い面へ
    double ex = hh.x - std::fabs(u.x), ey = hh.y - std::fabs(u.y), ez = hh.z - std::fabs(u.z);
    if (ex < ey && ex < ez) { nl = {u.x > 0 ? 1. : -1., 0, 0}; d = R + ex; }
    else if (ey < ez) { nl = {0, u.y > 0 ? 1. : -1., 0}; d = R + ey; }
    else { nl = {0, 0, u.z > 0 ? 1. : -1.}; d = R + ez; }
  }
  n = P.ax * nl.x + P.ay * nl.y + P.az * nl.z;
  q = P.p + P.ax * k.x + P.ay * k.y + P.az * k.z + n * P.rr;
  return true;
}

extern "C" {
// rail: nr 点 × 13 列 (s, cx,cy,cz, tx,ty,tz, kx,ky,kz, nx,ny,nz)  レール複数本は railStart で区切る
// 返り値 = 記録した標本の数。out: [t, px,py,pz, qw,qx,qy,qz, vx,vy,vz, contactId, N, mode, |w|r, wx,wy,wz] + ヒンジ角
int simulate(const double *prims, int np, const double *hinges, int nh, const double *rail, const int *railStart, int nRails,
             const double *railCfg,  // 1本ごとに [reff, crr, 受け付ける距離, 出口で離れるか(1), id, 予備]
             const double *cfg,      // [r, m, dt, tEnd, sampleHz, g, x0,y0,z0, v0x,v0y,v0z, startRail(-1で空中), s0, sdot0, stopOnRest, w0x,w0y,w0z, eCut]
             double *out, int maxOut, double *ev, int maxEv, int *nEvOut) {
  const double r = cfg[0], m = cfg[1], dt = cfg[2], tEnd = cfg[3], hz = cfg[4], g = cfg[5];
  V p{cfg[6], cfg[7], cfg[8]}, v{cfg[9], cfg[10], cfg[11]}, w{cfg[16], cfg[17], cfg[18]};
  const double eCut = cfg[19];
  int mode = (int)cfg[12];
  double s = cfg[13], sd = cfg[14];
  const bool stopRest = cfg[15] > 0;
  const double I = 0.4 * m * r * r;
  Q q{1, 0, 0, 0};
  vector<Prim> P(np);
  for (int i = 0; i < np; i++) {
    const double *a = prims + 24 * i;
    P[i] = {(int)a[0], (int)a[1], (int)a[20], {a[2], a[3], a[4]}, {a[5], a[8], a[11]}, {a[6], a[9], a[12]}, {a[7], a[10], a[13]},
            {a[14], a[15], a[16]}, a[17], a[18], a[19], a[21], a[22]};
  }
  vector<Hinge> H(nh);
  for (int i = 0; i < nh; i++) {
    const double *a = hinges + 24 * i;
    H[i] = {{a[0], a[1], a[2]}, norm({a[3], a[4], a[5]}), a[6], a[7], 0, a[8], a[9], a[10], a[11], a[12], a[13], a[14], a[15], a[16], a[17], a[20], a[21],
            (int)a[18], (int)a[19], (int)a[22], -1};
  }
  vector<double> lastHit(np, -1);
  vector<double> railLeft(nRails, -1);
  int nOut = 0, nEv = 0;
  const int stride = 18 + nh;
  double nextSample = 0;
  int restCount = 0;
  long nStep = (long)(tEnd / dt);
  int curId = -1; double curN = 0;
  auto event = [&](double t, int kind, int id, double J, V pos, double sp) {
    if (nEv < maxEv) {
      double *e = ev + 8 * nEv++;
      e[0] = t; e[1] = kind; e[2] = id; e[3] = J; e[4] = pos.x; e[5] = pos.y; e[6] = pos.z; e[7] = sp;
    }
  };
  int hint = 0;
  for (long it = 0; it <= nStep; it++) {
    double t = it * dt;
    if (t >= nextSample - 1e-12 && nOut < maxOut) {
      double *o = out + (size_t)stride * nOut++;
      o[0] = t; o[1] = p.x; o[2] = p.y; o[3] = p.z; o[4] = q.w; o[5] = q.x; o[6] = q.y; o[7] = q.z;
      o[8] = v.x; o[9] = v.y; o[10] = v.z; o[11] = curId; o[12] = curN; o[13] = mode; o[14] = len(w) * r;
      o[15] = w.x; o[16] = w.y; o[17] = w.z;
      for (int i = 0; i < nh; i++) o[18 + i] = H[i].th;
      nextSample += 1 / hz;
    }
    // ちょうつがい
    for (auto &h : H) {
      if (h.latched) {
        if (h.tRelease >= 0 && t >= h.tRelease) h.latched = 0; else continue;
      }
      double tau = -h.c * h.om + h.A1 * std::sin(h.th + h.p1) + h.A2 * std::sin(2 * h.th + h.p2) + h.k * (h.th0 - h.th);
      h.om += tau / h.J * dt;
      double f = h.dry / h.J * dt;
      if (std::fabs(h.om) <= f) h.om = 0; else h.om -= f * (h.om > 0 ? 1 : -1);
      h.th += h.om * dt;
      if (h.th < h.lo) { if (h.om < -0.8) event(t, 2, h.id, std::fabs(h.om) * h.J, h.o, h.om); h.th = h.lo; h.om = std::fabs(h.om) > 0.8 ? -h.eL * h.om : 0; }
      if (h.th > h.hi) { if (h.om > 0.8) event(t, 2, h.id, std::fabs(h.om) * h.J, h.o, h.om); h.th = h.hi; h.om = std::fabs(h.om) > 0.8 ? -h.eL * h.om : 0; }
    }
    if (mode >= 0) {  // レールの上
      const int a = railStart[mode], b = railStart[mode + 1];
      const double *R = rail + 13 * (size_t)a;
      const int n = b - a;
      const double ds = R[13] - R[0];
      double f = (s - R[0]) / ds;
      int i = std::clamp((int)f, 0, n - 2);
      double u = f - i;
      const double *A = R + 13 * i, *B = A + 13;
      auto L = [&](int k) { return V{A[k] + (B[k] - A[k]) * u, A[k + 1] + (B[k + 1] - A[k + 1]) * u, A[k + 2] + (B[k + 2] - A[k + 2]) * u}; };
      V c = L(1), T = norm(L(4)), K = L(7), N = norm(L(10));
      const double reff = railCfg[6 * mode], crr = railCfg[6 * mode + 1];
      const double beta = 0.4 * (r / reff) * (r / reff);
      V G{0, 0, -g};
      V need = K * (sd * sd) - (G - T * dot(G, T));  // 単位質量あたり、レールが押す力
      double Nn = len(need);
      curN = Nn * m * (dot(need, N) >= 0 ? 1 : -1);
      double acc = (dot(G, T) - crr * Nn * (sd >= 0 ? 1 : -1)) / (1 + beta);
      sd += acc * dt;
      s += sd * dt;
      v = T * sd;
      V side = norm(cross(N, T));
      w = side * (sd / reff);
      p = c;
      curId = (int)railCfg[6 * mode + 4];
      if (s >= R[13 * (n - 1)]) {
        p = {R[13 * (n - 1) + 1], R[13 * (n - 1) + 2], R[13 * (n - 1) + 3]};
        event(t, 3, curId, 0, p, sd);
        railLeft[mode] = t;
        mode = -1;
      }
      qstep(q, w, dt);
      continue;
    }
    // 空中・板の上
    v.z -= g * dt;
    curId = -1; curN = 0;
    for (int pass = 0; pass < 2; pass++) {
      for (int i = 0; i < np; i++) {
        const Prim &pr = P[i];
        if (t < pr.tOn) continue;
        V c = p, o{}, ax{};
        Hinge *h = nullptr;
        if (pr.body >= 0) {
          h = &H[pr.body];
          c = rotAxis(p - h->o, h->a, -h->th) + h->o;
        }
        V n, qq;
        double d;
        if (!closest(pr, c, r, n, d, qq)) continue;
        if (h) { n = rotAxis(n, h->a, h->th); qq = rotAxis(qq - h->o, h->a, h->th) + h->o; }
        V rel = v + cross(w, n * (-r));
        double kh = 0;
        if (h && !h->latched) {
          V sv = cross(h->a * h->om, qq - h->o);
          rel = rel - sv;
          double arm = dot(h->a, cross(qq - h->o, n));
          kh = arm * arm / h->J;
        }
        double vn = dot(rel, n);
        if (vn < 0) {
          double e = -vn > eCut ? pr.e : 0;
          double j = -(1 + e) * vn / (1 / m + kh);
          v = v + n * (j / m);
          if (h && !h->latched) h->om -= j * dot(h->a, cross(qq - h->o, n)) / h->J;
          V ut = rel - n * vn;
          double utl = len(ut);
          if (utl > 1e-9) {
            double jt = std::min(pr.mu * j, utl * m / 3.5);
            V dir = ut * (-1 / utl);
            v = v + dir * (jt / m);
            w = w + cross(n * (-r), dir * jt) * (1 / I);
          }
          double wl = len(w);
          if (wl > 1e-9) {
            double dw = std::min(wl, pr.crr * j * r / I);
            w = w - w * (dw / wl);
          }
          if (pass == 0) { curId = pr.id; curN += j / dt; }
          if (-vn > eCut && t - lastHit[i] > 0.004) event(t, 1, pr.id, j, qq, -vn);
          if (-vn > eCut) lastHit[i] = t;
          if (h && h->latched && h->trig == pr.id && h->tRelease < 0) { h->tRelease = t + h->delay; event(t, 4, h->id, j, qq, -vn); }
          for (auto &hh : H) if (hh.latched && hh.trig == pr.id && hh.tRelease < 0) { hh.tRelease = t + hh.delay; event(t, 4, hh.id, j, qq, -vn); }
        }
        if (pr.body < 0 || true) p = p + n * d;
      }
    }
    p = p + v * dt;
    qstep(q, w, dt);
    // レールに乗る判定（入口の近くで、入口の向きに進んでいるとき）
    for (int k = 0; k < nRails; k++) {
      if (railLeft[k] >= 0 || railCfg[6 * k + 2] <= 0) continue;
      const double *R = rail + 13 * (size_t)railStart[k];
      const int n = railStart[k + 1] - railStart[k];
      const double ds = R[13] - R[0];
      const int span = std::min(n - 1, (int)(railCfg[6 * k + 5] / ds));
      double best = 1e9; int bi = -1;
      for (int i = 0; i <= span; i += 4) {
        V c{R[13 * i + 1], R[13 * i + 2], R[13 * i + 3]};
        double dd = len(p - c);
        if (dd < best) { best = dd; bi = i; }
      }
      if (bi >= 0 && best < railCfg[6 * k + 2]) {
        V T{R[13 * bi + 4], R[13 * bi + 5], R[13 * bi + 6]};
        double vt = dot(v, T);
        double lost = len(v - T * vt);
        event(t, 5, (int)railCfg[6 * k + 4], lost * m, p, lost);
        const double reff = railCfg[6 * k];
        const double beta = 0.4 * (r / reff) * (r / reff);
        V N{R[13 * bi + 10], R[13 * bi + 11], R[13 * bi + 12]};
        V side = norm(cross(N, T));
        double wr = dot(w, side) * reff;
        sd = (vt + beta * wr) / (1 + beta);
        s = R[13 * bi];
        mode = k;
        break;
      }
    }
    if (stopRest) {
      if (len(v) < 0.3 && curId >= 0) restCount++; else restCount = 0;
      if (restCount > (int)(0.15 / dt)) break;
    }
  }
  *nEvOut = nEv;
  return nOut;
}
}
