// 描画エンジン（自作）。光線と三角形の交差だけ Embree に任せ、光・質感・レンズ・現像はすべてここで計算する。
//   1) 動かない物どうしの光のやりとり（空の光・日ざし・照り返し）は、先に「光の地図」へ焼き込む
//   2) 本番は 1画素あたり 16本以上の光線を飛ばし、動く物の影・映り込み・ピンぼけ・動きのぶれを足す
#include <embree4/rtcore.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <thread>
#include <vector>
#include <cstdlib>
using std::vector;
typedef uint32_t u32;
typedef uint8_t u8;

struct V3 { float x, y, z; };
static inline V3 v3(float a) { return {a, a, a}; }
static inline V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline V3 operator*(V3 a, V3 b) { return {a.x * b.x, a.y * b.y, a.z * b.z}; }
static inline V3 operator*(V3 a, float s) { return {a.x * s, a.y * s, a.z * s}; }
static inline V3 operator*(float s, V3 a) { return a * s; }
static inline void operator+=(V3 &a, V3 b) { a.x += b.x; a.y += b.y; a.z += b.z; }
static inline float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static inline V3 norm(V3 a) { float l = dot(a, a); return l > 1e-20f ? a * (1.f / std::sqrt(l)) : V3{0, 0, 1}; }
static inline V3 lerp(V3 a, V3 b, float t) { return a + (b - a) * t; }
static inline float lum(V3 a) { return a.x * .2126f + a.y * .7152f + a.z * .0722f; }
static inline float clamp01(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static inline float sstep(float a, float b, float x) { float t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); }
static const float PI = 3.14159265358979f;
static inline void onb(V3 n, V3 &t, V3 &b) {
  float s = std::copysign(1.f, n.z), a = -1.f / (s + n.z), c = n.x * n.y * a;
  t = {1 + s * n.x * n.x * a, s * c, -s * n.x}; b = {c, s + n.y * n.y * a, -n.y};
}
static inline V3 cosDir(V3 n, float u, float v) {
  V3 t, b; onb(n, t, b); float r = std::sqrt(u), p = 2 * PI * v;
  return norm(t * (r * std::cos(p)) + b * (r * std::sin(p)) + n * std::sqrt(std::max(0.f, 1 - u)));
}
static inline u32 hash32(u32 x) { x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; x ^= x >> 16; return x; }
static inline float fr(float x) { return x - std::floor(x); }
static inline u32 rev(u32 x) { x = (x << 16) | (x >> 16); x = ((x & 0x00ff00ffu) << 8) | ((x & 0xff00ff00u) >> 8); x = ((x & 0x0f0f0f0fu) << 4) | ((x & 0xf0f0f0f0u) >> 4); x = ((x & 0x33333333u) << 2) | ((x & 0xccccccccu) >> 2); return ((x & 0x55555555u) << 1) | ((x & 0xaaaaaaaau) >> 1); }
static inline u32 sobol2(u32 i) { u32 r = 0; for (u32 v = 1u << 31; i; i >>= 1, v ^= v >> 1) if (i & 1) r ^= v; return r; }

struct Tex { int w = 0, h = 0; float su = 1, sv = 1; vector<vector<u8>> mip; vector<int> mw, mh; };   // RGBA8, su/sv = 1cm あたりの繰り返し数
struct Mat {
  V3 base; int tex; float rough, f0; int metal; int nrm; float bump; float emis; int refl; float sheen; int flag; float rs1, rs2, rs3;
};
struct Mesh {
  vector<V3> V, N; vector<float> T, L; vector<u32> F; vector<u32> M; int nf = 0; bool stat = false; RTCScene sc = nullptr; V3 gain{1, 1, 1}; V3 emi{0, 0, 0};
};
struct Inst { int mesh; float a[12], b[12]; V3 tint, emi; int mat; float dis; };       // 列優先 3x4
struct Ball { V3 a, b; float r; float qa[4], qb[4]; V3 tint, emi; int kind; };
struct FrameMesh { Mesh m; };

struct Env { V3 up, mid, down; V3 kd, ke1, ke2; float ka, kb; V3 kL; V3 fd; V3 fL; float fcos; V3 floorL; };
struct Sun { V3 d, e1, e2, L; float ang; int gobo; float gs, gu, gv, sway1, sway2; };
struct Proj { V3 p, r, u, f; float tw, th; V3 L; int tex; float v0, vspan; V3 amb; };

struct GSeg { V3 p, e, L; float r; }; struct GBlk { V3 c; float r; int a, b; bool cont; };     // 光る線（映り込みを計算で求めるため、区切りごとに球で囲む）
struct Ctx {
  RTCDevice dev; RTCScene ss = nullptr, ds = nullptr; int nth = 4;
  vector<Mesh> mesh; vector<int> stat; vector<Mat> mat; vector<Tex> tex; float lin[256];
  int lw = 0, lh = 0; vector<float> lm;      // lm: 12 floats/texel = key, amb, sunInd, sunDir
  vector<int> pn; vector<float> px, py, pz, pr;  // 光の標本点 (SH9×RGB×3層)
  Env env; Sun sun; Proj proj; vector<u8> bn; int bnN = 0;
  vector<Inst> inst; vector<Ball> balls; vector<float> cv; vector<u32> ci; vector<V3> cc, ce; vector<FrameMesh> fm; vector<int> fmGeo;
  int gBall = -1, gCurve = -1, gFM = -1; vector<GSeg> gs; vector<GBlk> gb;
  const u8 *mask = nullptr;                  // 足し描きのとき、描く画素だけ1
};
static void par(Ctx *c, int n, int grain, std::function<void(int, int, int)> f) {
  std::atomic<int> nx(0); vector<std::thread> th;
  for (int k = 0; k < c->nth; k++) th.emplace_back([&, k] { for (;;) { int a = nx.fetch_add(grain); if (a >= n) break; f(a, std::min(n, a + grain), k); } });
  for (auto &t : th) t.join();
}

// ---- 質感の画像 ----
static inline V3 tap(const Ctx *c, const Tex &t, int m, float u, float v, float *al = nullptr) {   // u,v = 繰り返し単位
  m = std::clamp(m, 0, (int)t.mip.size() - 1); int w = t.mw[m], h = t.mh[m]; float x = (u - std::floor(u)) * w - .5f, y = (v - std::floor(v)) * h - .5f;
  int x0 = (int)std::floor(x), y0 = (int)std::floor(y); float fx = x - x0, fy = y - y0; int x1 = x0 + 1, y1 = y0 + 1;
  if (x0 < 0) x0 += w; if (y0 < 0) y0 += h; if (x1 >= w) x1 -= w; if (y1 >= h) y1 -= h;
  const u8 *d = t.mip[m].data(); const u8 *a = d + 4 * (y0 * w + x0), *b = d + 4 * (y0 * w + x1), *e = d + 4 * (y1 * w + x0), *g = d + 4 * (y1 * w + x1);
  float wa = (1 - fx) * (1 - fy), wb = fx * (1 - fy), we = (1 - fx) * fy, wg = fx * fy; const float *L = c->lin;
  if (al) *al = (a[3] * wa + b[3] * wb + e[3] * we + g[3] * wg) * (1 / 255.f);
  return {L[a[0]] * wa + L[b[0]] * wb + L[e[0]] * we + L[g[0]] * wg, L[a[1]] * wa + L[b[1]] * wb + L[e[1]] * we + L[g[1]] * wg, L[a[2]] * wa + L[b[2]] * wb + L[e[2]] * we + L[g[2]] * wg};
}
static inline void tapN(const Tex &t, int m, float u, float v, float &nx, float &ny) {
  m = std::clamp(m, 0, (int)t.mip.size() - 1); int w = t.mw[m], h = t.mh[m]; float x = (u - std::floor(u)) * w - .5f, y = (v - std::floor(v)) * h - .5f;
  int x0 = (int)std::floor(x), y0 = (int)std::floor(y); float fx = x - x0, fy = y - y0; int x1 = x0 + 1, y1 = y0 + 1;
  if (x0 < 0) x0 += w; if (y0 < 0) y0 += h; if (x1 >= w) x1 -= w; if (y1 >= h) y1 -= h;
  const u8 *d = t.mip[m].data(); const u8 *a = d + 4 * (y0 * w + x0), *b = d + 4 * (y0 * w + x1), *e = d + 4 * (y1 * w + x0), *g = d + 4 * (y1 * w + x1);
  float wa = (1 - fx) * (1 - fy), wb = fx * (1 - fy), we = (1 - fx) * fy, wg = fx * fy;
  nx = (a[0] * wa + b[0] * wb + e[0] * we + g[0] * wg) * (2 / 255.f) - 1; ny = (a[1] * wa + b[1] * wb + e[1] * we + g[1] * wg) * (2 / 255.f) - 1;
}
static inline float gray(const Tex &t, int m, float u, float v, int ch = 0) {       // 端は繰り返さない
  if (u < 0 || v < 0 || u >= 1 || v >= 1) return 0; m = std::clamp(m, 0, (int)t.mip.size() - 1); int w = t.mw[m], h = t.mh[m];
  float x = u * w - .5f, y = v * h - .5f; int x0 = std::max(0, (int)std::floor(x)), y0 = std::max(0, (int)std::floor(y)); float fx = clamp01(x - x0), fy = clamp01(y - y0); int x1 = std::min(w - 1, x0 + 1), y1 = std::min(h - 1, y0 + 1);
  const u8 *d = t.mip[m].data(); auto P = [&](int X, int Y) { return (float)d[4 * (Y * w + X) + ch]; };
  return ((P(x0, y0) * (1 - fx) + P(x1, y0) * fx) * (1 - fy) + (P(x0, y1) * (1 - fx) + P(x1, y1) * fx) * fy) * (1 / 255.f);
}

// ---- 光源 ----
static inline float keyMask(float x, float y) {          // 窓の形（桟つき）
  float e = .035f, m = sstep(1 + e, 1 - e, std::fabs(x)) * sstep(1 + e, 1 - e, std::fabs(y));
  if (m <= 0) return 0; float bx = std::fabs(x) , by = std::fabs(y - .12f);
  return m * (.06f + .94f * sstep(.035f, .075f, bx) * sstep(.045f, .095f, by));
}
static inline V3 envBase(const Env &e, V3 d) {
  float t = d.z; V3 c = t > 0 ? lerp(e.mid, e.up, std::pow(t, .7f)) : lerp(e.mid, e.down, std::pow(-t, .6f));
  float f = dot(d, e.fd); if (f > e.fcos) c += e.fL * sstep(e.fcos, e.fcos + (1 - e.fcos) * .45f, f); return c;
}
static inline V3 envRefl(const Env &e, V3 d) {       // 映り込み用の部屋: 上は明るく、手前と下は暗い（金属や塗装が締まって見える）
  float k = .20f + .95f * sstep(-.10f, .80f, d.z) + .35f * sstep(.25f, .9f, d.x); return envBase(e, d) * k;
}
static inline V3 envKey(const Env &e, V3 d, float blur) {
  float z = dot(d, e.kd); if (z <= .05f) return v3(0); float x = dot(d, e.ke1) / z / e.ka, y = dot(d, e.ke2) / z / e.kb;
  if (blur < .02f) return e.kL * keyMask(x, y);
  float bx = blur / e.ka, by = blur / e.kb;                 // ざらついた面にはぼけて映る
  auto box = [](float q, float b) { return clamp01((1 + b - std::fabs(q)) / (2 * b)); };
  auto S = [](float q) { return q * q * (3 - 2 * q); };
  return e.kL * (.86f * S(box(x, bx)) * S(box(y, by)) * std::min(1.f, 1 / bx) * std::min(1.f, 1 / by));
}
static inline V3 keySample(const Env &e, float u, float v, V3 &d) {      // 返り値 = 放射輝度 × 立体角の重み
  float x = 2 * u - 1, y = 2 * v - 1; V3 q = e.kd + e.ke1 * (x * e.ka) + e.ke2 * (y * e.kb); float l2 = dot(q, q), l = std::sqrt(l2); d = q * (1 / l);
  return e.kL * (keyMask(x, y) * 4 * e.ka * e.kb / (l2 * l));
}
static inline float goboAt(const Ctx *c, V3 p, float lod) {
  const Sun &s = c->sun; if (s.gobo < 0) return 1; const Tex &t = c->tex[s.gobo]; float u = dot(p, s.e1) * s.gs + s.gu, v = dot(p, s.e2) * s.gs + s.gv;
  float w = gray(t, 0, u, v, 0), l = gray(t, 0, u + s.sway1, v + s.sway2, 1), l2 = gray(t, 0, u - s.sway2 * .7f, v + s.sway1 * .8f, 2); return w * l * l2;
}
static inline V3 sunDirJ(const Sun &s, float u, float v) { float r = std::sqrt(u) * s.ang, p = 2 * PI * v; return norm(s.d + s.e1 * (r * std::cos(p)) + s.e2 * (r * std::sin(p))); }

// ---- 光の地図・標本点 ----
struct LM { V3 key, amb, si, sd; };
static inline LM lmFetch(const Ctx *c, float u, float v) {
  float x = u - .5f, y = v - .5f; int x0 = std::clamp((int)std::floor(x), 0, c->lw - 2), y0 = std::clamp((int)std::floor(y), 0, c->lh - 2); float fx = clamp01(x - x0), fy = clamp01(y - y0);
  const float *a = &c->lm[12 * ((size_t)y0 * c->lw + x0)], *b = a + 12, *e = a + 12 * (size_t)c->lw, *g = e + 12; float o[12];
  float wa = (1 - fx) * (1 - fy), wb = fx * (1 - fy), we = (1 - fx) * fy, wg = fx * fy; for (int i = 0; i < 12; i++) o[i] = a[i] * wa + b[i] * wb + e[i] * we + g[i] * wg;
  return {{o[0], o[1], o[2]}, {o[3], o[4], o[5]}, {o[6], o[7], o[8]}, {o[9], o[10], o[11]}};
}
static inline void shBasis(V3 d, float *b) {
  b[0] = .282095f; b[1] = .488603f * d.y; b[2] = .488603f * d.z; b[3] = .488603f * d.x; b[4] = 1.092548f * d.x * d.y; b[5] = 1.092548f * d.y * d.z;
  b[6] = .315392f * (3 * d.z * d.z - 1); b[7] = 1.092548f * d.x * d.z; b[8] = .546274f * (d.x * d.x - d.y * d.y);
}
static inline int cell(const vector<float> &g, float v, float &f) { int n = (int)g.size(); int i = (int)(std::upper_bound(g.begin(), g.end(), v) - g.begin()) - 1; i = std::clamp(i, 0, n - 2); f = clamp01((v - g[i]) / (g[i + 1] - g[i])); return i; }
struct PR { V3 key, amb, sun; };       // 法線 n の面が受ける光（key=窓, amb=その他の空と照り返し, sun=日ざしの照り返し）
static PR probe(const Ctx *c, V3 p, V3 n) {
  PR o{v3(0), v3(0), v3(0)}; if (c->pr.empty()) return o; float fx, fy, fz; int ix = cell(c->px, p.x, fx), iy = cell(c->py, p.y, fy), iz = cell(c->pz, p.z, fz); int nx = c->px.size(), ny = c->py.size();
  float b[9]; shBasis(n, b); static const float A[9] = {PI, 2 * PI / 3, 2 * PI / 3, 2 * PI / 3, PI / 4, PI / 4, PI / 4, PI / 4, PI / 4}; for (int i = 0; i < 9; i++) b[i] *= A[i];
  float s[9] = {0};
  for (int k = 0; k < 8; k++) {
    int X = ix + (k & 1), Y = iy + (k >> 1 & 1), Z = iz + (k >> 2); float w = ((k & 1) ? fx : 1 - fx) * ((k & 2) ? fy : 1 - fy) * ((k & 4) ? fz : 1 - fz); if (w < 1e-4f) continue;
    const float *q = &c->pr[81 * (size_t)((Z * ny + Y) * nx + X)]; for (int ch = 0; ch < 9; ch++) { float t = 0; for (int i = 0; i < 9; i++) t += q[ch * 9 + i] * b[i]; s[ch] += t * w; }
  }
  o.key = {std::max(0.f, s[0]), std::max(0.f, s[1]), std::max(0.f, s[2])}; o.amb = {std::max(0.f, s[3]), std::max(0.f, s[4]), std::max(0.f, s[5])}; o.sun = {std::max(0.f, s[6]), std::max(0.f, s[7]), std::max(0.f, s[8])}; return o;
}

// ---- 交差した点の情報 ----
struct Surf { V3 P, N, Ng; V3 alb; V3 emi; const Mat *m; LM lm; bool stat; float rough; float spec; int obj; };
static inline V3 xfmP(const float *m, V3 p) { return {m[0] * p.x + m[3] * p.y + m[6] * p.z + m[9], m[1] * p.x + m[4] * p.y + m[7] * p.z + m[10], m[2] * p.x + m[5] * p.y + m[8] * p.z + m[11]}; }
static inline V3 xfmN(const float *m, V3 n) {     // 逆転置
  V3 a{m[0], m[1], m[2]}, b{m[3], m[4], m[5]}, c{m[6], m[7], m[8]}; V3 r0 = cross(b, c), r1 = cross(c, a), r2 = cross(a, b); float s = dot(a, r0) < 0 ? -1.f : 1.f; return norm((r0 * n.x + r1 * n.y + r2 * n.z) * s);
}
static void qrotInv(const float *q, V3 v, V3 &o) { V3 u{-q[1], -q[2], -q[3]}; float w = q[0]; V3 t = cross(u, v) * 2; o = v + t * w + cross(u, t); }

static inline void meshSurf(const Ctx *c, const Mesh &me, u32 prim, float u, float v, float cone, Surf &s, int ovMat) {
  const u32 *f = &me.F[3 * prim]; float w = 1 - u - v; V3 n = me.N[f[0]] * w + me.N[f[1]] * u + me.N[f[2]] * v; s.N = norm(n);
  s.m = &c->mat[ovMat >= 0 ? ovMat : me.M[prim]]; const Mat &m = *s.m; s.alb = m.base * me.gain; s.emi = me.emi + m.base * m.emis; s.rough = m.rough; s.spec = 1;
  if (m.tex >= 0 || m.nrm >= 0) {
    const float *T = me.T.data(); float tu = T[2 * f[0]] * w + T[2 * f[1]] * u + T[2 * f[2]] * v, tv = T[2 * f[0] + 1] * w + T[2 * f[1] + 1] * u + T[2 * f[2] + 1] * v;
    if (m.tex >= 0) { const Tex &t = c->tex[m.tex]; float px = cone * t.w * t.su; int lod = px <= 1.f ? 0 : (int)(std::log2(px) + .3f); float al; V3 k = tap(c, t, lod, tu * t.su, tv * t.sv, &al); s.alb = s.alb * k; s.spec = al; }
    if (m.nrm >= 0) {
      const Tex &t = c->tex[m.nrm]; float px = cone * t.w * t.su; int lod = px <= 1.f ? 0 : (int)(std::log2(px) + .3f); float nx, ny; tapN(t, lod, tu * t.su, tv * t.sv, nx, ny);
      V3 e1 = me.V[f[1]] - me.V[f[0]], e2 = me.V[f[2]] - me.V[f[0]]; float a = T[2 * f[1]] - T[2 * f[0]], b = T[2 * f[1] + 1] - T[2 * f[0] + 1], d = T[2 * f[2]] - T[2 * f[0]], e = T[2 * f[2] + 1] - T[2 * f[0] + 1];
      float det = a * e - b * d; if (std::fabs(det) > 1e-9f) { V3 tg = norm((e1 * e - e2 * b) * (1 / det)), bt = norm((e2 * a - e1 * d) * (1 / det)); s.N = norm(s.N + (tg * nx + bt * ny) * m.bump); }
    }
  }
}
#include "ballskin.h"
struct HitR { bool hit, dyn; float t; u32 geom, prim, inst; float u, v; V3 ng; };
static bool getSurf(const Ctx *c, V3 o, V3 d, float time, const HitR &h, float cone, Surf &s) {
  s.P = o + d * h.t; s.Ng = norm(h.ng); if (dot(s.Ng, d) > 0) s.Ng = s.Ng * -1.f; s.stat = !h.dyn; cone *= h.t;
  if (!h.dyn) {
    int mi = c->stat[h.geom]; const Mesh &me = c->mesh[mi]; meshSurf(c, me, h.prim, h.u, h.v, cone, s, -1); s.obj = mi;
    const u32 *f = &me.F[3 * h.prim]; const float *L = me.L.data(); float w = 1 - h.u - h.v; s.lm = lmFetch(c, L[2 * f[0]] * w + L[2 * f[1]] * h.u + L[2 * f[2]] * h.v, L[2 * f[0] + 1] * w + L[2 * f[1] + 1] * h.u + L[2 * f[2] + 1] * h.v);
  } else if (h.inst != RTC_INVALID_GEOMETRY_ID) {
    const Inst &I = c->inst[h.inst]; const Mesh &me = c->mesh[I.mesh]; meshSurf(c, me, h.prim, h.u, h.v, cone, s, I.mat); float m[12]; for (int i = 0; i < 12; i++) m[i] = I.a[i] + (I.b[i] - I.a[i]) * time;
    s.N = xfmN(m, s.N); s.Ng = xfmN(m, s.Ng); if (dot(s.Ng, d) > 0) s.Ng = s.Ng * -1.f; s.alb = s.alb * I.tint; s.emi += I.emi; s.obj = 100000 + h.inst;
  } else if ((int)h.geom == c->gBall) {
    const Ball &b = c->balls[h.prim]; V3 ce = lerp(b.a, b.b, time); s.N = norm(s.P - ce); s.Ng = s.N; float q[4], l = 0, sg = b.qa[0] * b.qb[0] + b.qa[1] * b.qb[1] + b.qa[2] * b.qb[2] + b.qa[3] * b.qb[3] < 0 ? -1 : 1;
    for (int i = 0; i < 4; i++) { q[i] = b.qa[i] + (sg * b.qb[i] - b.qa[i]) * time; l += q[i] * q[i]; } l = 1 / std::sqrt(l); for (float &z : q) z *= l;
    V3 ld; qrotInv(q, s.N, ld); s.m = &c->mat[b.kind]; s.alb = b.tint * (s.m->flag == 1 ? ballSkin(ld, cone / b.r) : s.m->base); s.emi = b.emi; s.rough = s.m->rough; s.spec = 1; s.obj = 200000 + h.prim;
  } else if ((int)h.geom == c->gCurve) {
    u32 k = h.prim; s.N = s.Ng; s.m = &c->mat[0]; s.alb = c->cc[k]; { float q = dot(norm(s.N), d); q *= q; s.emi = c->ce[k] * (1.35f * q * q); }      // 光る線は、中心が熱く、ふちへ向かって暗くなる
    s.rough = .5f; s.spec = 1; s.obj = 300000;
  } else {
    int k = (int)h.geom - c->gFM; const Mesh &me = c->fm[k].m; meshSurf(c, me, h.prim, h.u, h.v, cone, s, -1); s.obj = 400000 + k;
  }
  if (dot(s.N, d) > 0) { s.N = norm(s.N - d * (dot(s.N, d) * 1.02f)); }
  return true;
}
static inline HitR trace1(const Ctx *c, V3 o, V3 d, float tn, float tf, float time, bool dyn) {
  RTCRayHit r; r.ray = {o.x, o.y, o.z, tn, d.x, d.y, d.z, time, tf, 0xffffffffu, 0, 0}; r.hit.geomID = RTC_INVALID_GEOMETRY_ID; r.hit.instID[0] = RTC_INVALID_GEOMETRY_ID; rtcIntersect1(c->ss, &r); HitR h{false, false, tf, 0, 0, RTC_INVALID_GEOMETRY_ID, 0, 0, {0, 0, 1}};
  if (r.hit.geomID != RTC_INVALID_GEOMETRY_ID) h = {true, false, r.ray.tfar, r.hit.geomID, r.hit.primID, RTC_INVALID_GEOMETRY_ID, r.hit.u, r.hit.v, {r.hit.Ng_x, r.hit.Ng_y, r.hit.Ng_z}};
  if (dyn && c->ds) {
    r.hit.geomID = RTC_INVALID_GEOMETRY_ID; r.hit.instID[0] = RTC_INVALID_GEOMETRY_ID; rtcIntersect1(c->ds, &r);
    if (r.hit.geomID != RTC_INVALID_GEOMETRY_ID) h = {true, true, r.ray.tfar, r.hit.geomID, r.hit.primID, r.hit.instID[0], r.hit.u, r.hit.v, {r.hit.Ng_x, r.hit.Ng_y, r.hit.Ng_z}};
  }
  return h;
}

struct FrameP { float sky, sun, proj, exposure; int w, h, spp; u32 seed; float bloom, vig, grain, clip; V3 cp0, cr0, cu0, cf0, cp1, cr1, cu1, cf1; float tanw0, tanw1, foc0, foc1, lens0, lens1; int y0, y1; V3 fade; float fadeA; float amb2; };
static inline V3 lmTotal(const LM &l, const FrameP &f) { return (l.key + l.amb) * f.sky + (l.si + l.sd) * f.sun; }
static V3 projLight(const Ctx *c, V3 P, V3 N, V3 &dir, float &dist) {
  const Proj &p = c->proj; V3 d = p.p - P; float d2 = dot(d, d); dist = std::sqrt(d2); dir = d * (1 / dist); float cs = dot(N, dir); if (cs <= 0) return v3(0);
  V3 q = P - p.p; float z = dot(q, p.f); if (z <= 0) return v3(0); float u = dot(q, p.r) / z / p.tw * .5f + .5f, v = .5f - dot(q, p.u) / z / p.th * .5f; if (u < 0 || u > 1 || v < 0 || v > 1) return v3(0);
  const Tex &t = c->tex[p.tex]; float vv = p.v0 + v * p.vspan; float edge = sstep(0, .03f, u) * sstep(1, .97f, u) * sstep(0, .03f, v) * sstep(1, .97f, v);
  V3 k = tap(c, t, 1, u, vv); return p.L * k * (cs * edge);
}
// 細い光る線の映り込み。光線1本ずつの当たり外れでは点々になるので、「この光線が受けもつ広がりの中で線が占める割合」を式で出す
static V3 glowAt(const Ctx *c, V3 o, V3 d, float tmax, float spread) {
  V3 sum = v3(0), pv = v3(0); float p1 = 0, p2 = 0; auto flush = [&](float v, V3 L) { if (p1 > 0 && p1 >= p2 && p1 > v) sum += pv * p1; p2 = p1; p1 = v; pv = L; };
  for (const GBlk &B : c->gb) {
    if (!B.cont) { flush(0, v3(0)); flush(0, v3(0)); } V3 v = B.c - o; float t = dot(v, d), ds = std::sqrt(std::max(0.f, dot(v, v) - (t > 0 ? t * t : 0.f))), best = 0; V3 bl = v3(0);
    if (ds - B.r < 3.2f * (.12f + spread * std::max(0.f, t + B.r)) && t > -B.r && t - B.r < tmax + .6f) for (int i = B.a; i < B.b; i++) {
      const GSeg &g = c->gs[i]; V3 w = o - g.p; float b = dot(d, g.e), cc = dot(g.e, g.e), dd = dot(d, w), ee = dot(g.e, w), den = cc - b * b, q = den > 1e-7f ? clamp01((ee - b * dd) / den) : 0.f, tt = std::max(0.f, q * b - dd); if (tt > tmax + .6f) continue;
      V3 x = w + d * tt - g.e * q; float sg = g.r * .6f + tt * spread, a = std::min(1.f, .798f * g.r / sg) * std::exp(-dot(x, x) / (2 * sg * sg)); if (a > best) { best = a; bl = g.L; }
    }
    flush(best, bl);
  }
  flush(0, v3(0)); return sum;
}
static V3 secondary(const Ctx *c, V3 o, V3 d, float time, const FrameP &f, float cone, float blur, float spread) {   // 映り込みの先に見える色
  HitR h = trace1(c, o, d, .003f, 1e5f, time, true); const V3 gl = c->gb.empty() ? v3(0) : glowAt(c, o, d, h.hit ? h.t : 1e5f, spread); if (!h.hit) return (envRefl(c->env, d) + envKey(c->env, d, blur)) * f.sky + gl;
  Surf s; getSurf(c, o, d, time, h, cone, s); if (s.obj == 300000 && !c->gb.empty()) return gl; V3 E;
  if (s.stat) E = lmTotal(s.lm, f); else { PR p = probe(c, s.P, s.N); E = (p.key + p.amb) * f.sky + p.sun * f.sun; float nl = dot(s.N, c->sun.d); if (nl > 0 && f.sun > 0) E += c->sun.L * (nl * goboAt(c, s.P, 0) * f.sun); }
  V3 col = s.alb * E * (1 / PI) + s.emi;
  if (f.proj > 0) { V3 pd; float ds; col += s.alb * projLight(c, s.P, s.N, pd, ds) * (f.proj / PI); }
  if (s.m->metal) { V3 r = d - s.N * (2 * dot(d, s.N)); V3 e = (envRefl(c->env, r) + envKey(c->env, r, .25f)) * f.sky; col = s.alb * (e * .55f + E * (.45f / PI)); if (f.proj > 0) { V3 pd; float ds; col += s.alb * projLight(c, s.P, s.N, pd, ds) * (f.proj * .6f / PI); } }
  return col + gl;
}

#define AL alignas(64)
struct Pk { AL RTCRay16 r; AL int valid[16]; int n = 0; };
static inline void setRay(RTCRay16 &r, int i, V3 o, V3 d, float tn, float tf, float tm) { r.org_x[i] = o.x; r.org_y[i] = o.y; r.org_z[i] = o.z; r.dir_x[i] = d.x; r.dir_y[i] = d.y; r.dir_z[i] = d.z; r.tnear[i] = tn; r.tfar[i] = tf; r.time[i] = tm; r.mask[i] = 0xffffffffu; r.id[i] = i; r.flags[i] = 0; }

static std::atomic<uint64_t> gT[8]; static inline uint64_t tsc() { return __builtin_ia32_rdtsc(); }
// 標本点の表: 円盤(渦巻き)・正方形(格子ずらし)。画素ごとに回転/ずらして使う
struct STab { float dx[128], dy[128], su[128], sv[128], tt[128], px[128], py[128]; int n = 0; };
static STab mkTab(int n) {
  STab t; t.n = n; auto tent = [](float q) { q *= 2; return q < 1 ? std::sqrt(q) - 1 : 1 - std::sqrt(2 - q); };
  for (int i = 0; i < n; i++) { float r = std::sqrt((i + .5f) / n), a = i * 2.39996323f; t.dx[i] = r * std::cos(a); t.dy[i] = r * std::sin(a); t.su[i] = rev(i) * 2.3283064e-10f; t.sv[i] = sobol2(i) * 2.3283064e-10f; t.tt[i] = ((i * 7) % n + .5f) / n; float u = (i + .5f) / n, v = fr(i * .61803399f + .5f / n); t.px[i] = tent(fr(u)) * .85f; t.py[i] = tent(v) * .85f; }
  return t;
}
extern "C" {
Ctx *om_new(int nth) {
  Ctx *c = new Ctx; c->nth = nth; c->dev = rtcNewDevice("threads=4"); for (int i = 0; i < 256; i++) { float s = i / 255.f; c->lin[i] = s <= .04045f ? s / 12.92f : std::pow((s + .055f) / 1.055f, 2.4f); } return c;
}
int om_tex(Ctx *c, int w, int h, const u8 *d, float su, float sv) {
  Tex t; t.w = w; t.h = h; t.su = su; t.sv = sv; t.mip.emplace_back(d, d + 4 * (size_t)w * h); t.mw.push_back(w); t.mh.push_back(h);
  while (w > 4 && h > 4) { int W = w / 2, H = h / 2; vector<u8> n(4 * (size_t)W * H); const vector<u8> &p = t.mip.back(); for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) for (int k = 0; k < 4; k++) n[4 * ((size_t)y * W + x) + k] = (p[4 * ((size_t)2 * y * w + 2 * x) + k] + p[4 * ((size_t)2 * y * w + 2 * x + 1) + k] + p[4 * ((size_t)(2 * y + 1) * w + 2 * x) + k] + p[4 * ((size_t)(2 * y + 1) * w + 2 * x + 1) + k] + 2) / 4; t.mip.push_back(n); w = W; h = H; t.mw.push_back(w); t.mh.push_back(h); }
  c->tex.push_back(std::move(t)); return c->tex.size() - 1;
}
int om_mat(Ctx *c, const float *p) { Mat m; m.base = {p[0], p[1], p[2]}; m.tex = (int)p[3]; m.rough = p[4]; m.f0 = p[5]; m.metal = (int)p[6]; m.nrm = (int)p[7]; m.bump = p[8]; m.emis = p[9]; m.refl = (int)p[10]; m.sheen = p[11]; m.flag = (int)p[12]; c->mat.push_back(m); return c->mat.size() - 1; }
void om_mat_set(Ctx *c, int i, const float *p) { Mat &m = c->mat[i]; m.base = {p[0], p[1], p[2]}; m.tex = (int)p[3]; m.rough = p[4]; m.f0 = p[5]; m.metal = (int)p[6]; m.nrm = (int)p[7]; m.bump = p[8]; m.emis = p[9]; m.refl = (int)p[10]; m.sheen = p[11]; m.flag = (int)p[12]; }
static RTCGeometry mkTri(Ctx *c, Mesh &m) {
  RTCGeometry g = rtcNewGeometry(c->dev, RTC_GEOMETRY_TYPE_TRIANGLE); float *v = (float *)rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_VERTEX, 0, RTC_FORMAT_FLOAT3, 12, m.V.size()); memcpy(v, m.V.data(), 12 * m.V.size());
  u32 *i = (u32 *)rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_INDEX, 0, RTC_FORMAT_UINT3, 12, m.nf); memcpy(i, m.F.data(), 12 * (size_t)m.nf); rtcCommitGeometry(g); return g;
}
static void fill(Mesh &m, int nv, const float *V, const float *N, const float *T, const float *L, int nf, const u32 *F, const u32 *M) {
  m.V.assign((V3 *)V, (V3 *)V + nv); m.N.assign((V3 *)N, (V3 *)N + nv); m.T.assign(T, T + 2 * nv); if (L) m.L.assign(L, L + 2 * nv); m.F.assign(F, F + 3 * nf); m.M.assign(M, M + nf); m.nf = nf;
}
int om_mesh(Ctx *c, int nv, const float *V, const float *N, const float *T, const float *L, int nf, const u32 *F, const u32 *M, int stat) {
  c->mesh.emplace_back(); Mesh &m = c->mesh.back(); fill(m, nv, V, N, T, L, nf, F, M); m.stat = stat; int id = c->mesh.size() - 1;
  if (stat) c->stat.push_back(id); else { m.sc = rtcNewScene(c->dev); RTCGeometry g = mkTri(c, m); rtcAttachGeometry(m.sc, g); rtcReleaseGeometry(g); rtcCommitScene(m.sc); }
  return id;
}
void om_static(Ctx *c, int lw, int lh) {
  c->ss = rtcNewScene(c->dev); rtcSetSceneBuildQuality(c->ss, RTC_BUILD_QUALITY_HIGH); size_t nt = 0; for (int id : c->stat) { RTCGeometry g = mkTri(c, c->mesh[id]); rtcAttachGeometry(c->ss, g); rtcReleaseGeometry(g); nt += c->mesh[id].nf; }
  rtcCommitScene(c->ss); c->lw = lw; c->lh = lh; c->lm.assign(12 * (size_t)lw * lh, 0.f); printf("static: %zu meshes %zu tris, lightmap %dx%d\n", c->stat.size(), nt, lw, lh); fflush(stdout);
}
void om_gain(Ctx *c, int mesh, float r, float g, float b, float er, float eg, float eb) { c->mesh[mesh].gain = {r, g, b}; c->mesh[mesh].emi = {er, eg, eb}; }
void om_env(Ctx *c, const float *p) {
  Env &e = c->env; auto g = [&](int i) { return V3{p[i], p[i + 1], p[i + 2]}; }; e.up = g(0); e.mid = g(3); e.down = g(6); e.kd = norm(g(9)); e.ka = p[12]; e.kb = p[13]; e.kL = g(14); e.fd = norm(g(17)); e.fcos = p[20]; e.fL = g(21);
  e.ke1 = norm(cross(V3{0, 0, 1}, e.kd)); e.ke2 = cross(e.kd, e.ke1);
}
void om_sun(Ctx *c, const float *p) { Sun &s = c->sun; s.d = norm({p[0], p[1], p[2]}); s.L = {p[3], p[4], p[5]}; s.ang = p[6]; s.gobo = (int)p[7]; s.gs = p[8]; s.gu = p[9]; s.gv = p[10]; s.sway1 = p[11]; s.sway2 = p[12]; s.e1 = norm(cross(V3{0, 0, 1}, s.d)); s.e2 = cross(s.d, s.e1); }
void om_proj(Ctx *c, const float *p) { Proj &q = c->proj; auto g = [&](int i) { return V3{p[i], p[i + 1], p[i + 2]}; }; q.p = g(0); q.r = g(3); q.u = g(6); q.f = g(9); q.tw = p[12]; q.th = p[13]; q.L = g(14); q.tex = (int)p[17]; q.v0 = p[18]; q.vspan = p[19]; }
void om_blue(Ctx *c, int n, const u8 *d) { c->bnN = n; c->bn.assign(d, d + (size_t)n * n); }
void om_lm_set(Ctx *c, const float *d) { memcpy(c->lm.data(), d, 4 * c->lm.size()); }
void om_lm_get(Ctx *c, float *d) { memcpy(d, c->lm.data(), 4 * c->lm.size()); }

// 光の地図を焼く
void om_bake(Ctx *c, int nKey, int nAmb, int bounces, float *validOut) {
  int W = c->lw, H = c->lh; size_t NT = (size_t)W * H; struct TX { V3 P, N, Ng; float w; }; vector<TX> tx(NT, TX{{0, 0, 0}, {0, 0, 1}, {0, 0, 1}, -1.f});
  for (int id : c->stat) {                       // 三角形を地図の上に塗って、各マスの位置と向きを求める
    const Mesh &m = c->mesh[id];
    for (int f = 0; f < m.nf; f++) {
      const u32 *q = &m.F[3 * f]; float ax = m.L[2 * q[0]], ay = m.L[2 * q[0] + 1], bx = m.L[2 * q[1]], by = m.L[2 * q[1] + 1], ex = m.L[2 * q[2]], ey = m.L[2 * q[2] + 1]; float det = (bx - ax) * (ey - ay) - (ex - ax) * (by - ay); if (std::fabs(det) < 1e-9f) continue;
      int x0 = std::max(0, (int)std::floor(std::min({ax, bx, ex}) - 1)), x1 = std::min(W - 1, (int)std::ceil(std::max({ax, bx, ex}) + 1)), y0 = std::max(0, (int)std::floor(std::min({ay, by, ey}) - 1)), y1 = std::min(H - 1, (int)std::ceil(std::max({ay, by, ey}) + 1)); V3 Ng = norm(cross(m.V[q[1]] - m.V[q[0]], m.V[q[2]] - m.V[q[0]]));
      for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
        float px = x + .5f, py = y + .5f, u = ((px - ax) * (ey - ay) - (ex - ax) * (py - ay)) / det, v = ((bx - ax) * (py - ay) - (px - ax) * (by - ay)) / det, w = 1 - u - v; float mn = std::min({u, v, w}); TX &t = tx[(size_t)y * W + x];
        float d = mn >= 0 ? 1.f : 0.f; if (mn < 0) {        // 外側のマスは一番近い点で代用（半径1.1マスまで）
          float uu = std::max(0.f, u), vv = std::max(0.f, v), ww = std::max(0.f, w), s = uu + vv + ww; uu /= s; vv /= s; ww /= s; float qx = ax * ww + bx * uu + ex * vv - px, qy = ay * ww + by * uu + ey * vv - py; float dd = std::sqrt(qx * qx + qy * qy); if (dd > 1.15f) continue; d = .9f - dd * .5f; u = uu; v = vv; w = ww; }
        if (d <= t.w) continue; V3 N = norm(m.N[q[0]] * w + m.N[q[1]] * u + m.N[q[2]] * v), P = m.V[q[0]] * w + m.V[q[1]] * u + m.V[q[2]] * v; if (dot(Ng, N) < 0) Ng = Ng * -1.f; t = {P, N, Ng, d};
      }
    }
  }
  vector<u32> live; for (size_t i = 0; i < NT; i++) if (tx[i].w > 0) live.push_back(i); printf("texels %zu\n", live.size()); fflush(stdout); int NL = live.size();
  vector<float> bad(NT, 0.f);
  auto cp = [](u32 i, u32 h1, u32 h2, float &u, float &v) { u = (rev(i) ^ h1) * 2.3283064e-10f; v = (sobol2(i) ^ h2) * 2.3283064e-10f; };
  par(c, NL, 256, [&](int a, int b, int) {             // 窓の光と日ざし（直接）
    for (int q = a; q < b; q++) {
      u32 i = live[q]; const TX &t = tx[i]; V3 o = t.P + t.Ng * .012f; V3 k = v3(0), s = v3(0); u32 h1 = hash32(i * 2 + 1), h2 = hash32(i * 2 + 77); AL RTCRay16 r; AL int va[16]; V3 dd[16]; V3 ww[16];
      for (int j = 0; j < nKey; j += 16) { for (int m = 0; m < 16; m++) { float u, v; cp(j + m, h1, h2, u, v); V3 d; V3 L = keySample(c->env, u, v, d); float cs = dot(t.N, d); va[m] = cs > 0 && dot(t.Ng, d) > 0 ? -1 : 0; dd[m] = d; ww[m] = L * std::max(0.f, cs); setRay(r, m, o, d, 0.f, 1e5f, 0); } rtcOccluded16(va, c->ss, &r, nullptr); for (int m = 0; m < 16; m++) if (va[m] && r.tfar[m] > 0) k += ww[m]; }
      for (int j = 0; j < 32; j += 16) { for (int m = 0; m < 16; m++) { float u, v; cp(j + m, h2, h1, u, v); V3 d = sunDirJ(c->sun, u, v); float cs = dot(t.N, d); va[m] = cs > 0 && dot(t.Ng, d) > 0 ? -1 : 0; ww[m] = c->sun.L * std::max(0.f, cs); setRay(r, m, o, d, 0.f, 1e5f, 0); } rtcOccluded16(va, c->ss, &r, nullptr); for (int m = 0; m < 16; m++) if (va[m] && r.tfar[m] > 0) s += ww[m]; }
      float *l = &c->lm[12 * (size_t)i]; k = k * (1.f / nKey); s = s * (goboAt(c, t.P, 0) / 32); l[0] = k.x; l[1] = k.y; l[2] = k.z; l[9] = s.x; l[10] = s.y; l[11] = s.z;
    }
  });
  auto dilate = [&]() {                                   // 使えないマスを、まわりの値で埋める
    vector<float> &L = c->lm; vector<u8> ok(NT); for (size_t i = 0; i < NT; i++) ok[i] = tx[i].w > 0 && bad[i] < .28f;
    for (int it = 0; it < 6; it++) { vector<u8> n = ok; par(c, H, 16, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int x = 0; x < W; x++) { size_t i = (size_t)y * W + x; if (ok[i]) continue; float s[12] = {0}; int k = 0; for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { int X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= W || Y >= H) continue; size_t j = (size_t)Y * W + X; if (!ok[j]) continue; k++; for (int q = 0; q < 12; q++) s[q] += L[12 * j + q]; } if (k) { for (int q = 0; q < 12; q++) L[12 * i + q] = s[q] / k; n[i] = 1; } } }); ok = n; }
  };
  for (int bo = 0; bo < bounces; bo++) {
    vector<float> nx(6 * (size_t)NL); par(c, NL, 128, [&](int a, int b, int) {
      for (int q = a; q < b; q++) {
        u32 i = live[q]; const TX &t = tx[i]; V3 o = t.P + t.Ng * .012f, A = v3(0), S = v3(0); u32 h1 = hash32(i * 3 + 5 + bo * 7919), h2 = hash32(i * 3 + 99 + bo * 104729); int back = 0;
        for (int j = 0; j < nAmb; j += 16) {
          AL RTCRayHit16 r; AL int va[16]; V3 dd[16]; for (int m = 0; m < 16; m++) { float u, v; cp(j + m, h1, h2, u, v); V3 d = cosDir(t.N, u, v); dd[m] = d; va[m] = dot(t.Ng, d) > 0 ? -1 : 0; setRay(r.ray, m, o, d, 0.f, 1e5f, 0); r.hit.geomID[m] = RTC_INVALID_GEOMETRY_ID; r.hit.instID[0][m] = RTC_INVALID_GEOMETRY_ID; }
          rtcIntersect16(va, c->ss, &r, nullptr);
          for (int m = 0; m < 16; m++) { if (!va[m]) continue; u32 g = r.hit.geomID[m]; if (g == RTC_INVALID_GEOMETRY_ID) { A += envBase(c->env, dd[m]); continue; }
            V3 ng{r.hit.Ng_x[m], r.hit.Ng_y[m], r.hit.Ng_z[m]}; if (dot(ng, dd[m]) > 0) { back++; continue; } const Mesh &me = c->mesh[c->stat[g]]; const u32 *f = &me.F[3 * r.hit.primID[m]]; float u = r.hit.u[m], v = r.hit.v[m], w = 1 - u - v; const float *L = me.L.data();
            LM l = lmFetch(c, L[2 * f[0]] * w + L[2 * f[1]] * u + L[2 * f[2]] * v, L[2 * f[0] + 1] * w + L[2 * f[1] + 1] * u + L[2 * f[2] + 1] * v); const Mat &mt = c->mat[me.M[r.hit.primID[m]]]; V3 al = mt.base; if (mt.tex >= 0) { const Tex &tt = c->tex[mt.tex]; int lv = tt.mip.size() - 1; const u8 *z = tt.mip[lv].data(); int k = tt.mw[lv] * tt.mh[lv]; V3 av = v3(0); for (int e = 0; e < k; e++) av += V3{c->lin[z[4 * e]], c->lin[z[4 * e + 1]], c->lin[z[4 * e + 2]]}; al = al * av * (1.f / k); }
            if (mt.metal) al = al * .75f; A += al * (l.key + l.amb) * (1 / PI); S += al * (l.sd + l.si) * (1 / PI); }
        }
        bad[i] = back / (float)nAmb; float s = PI / nAmb; nx[6 * (size_t)q] = A.x * s; nx[6 * (size_t)q + 1] = A.y * s; nx[6 * (size_t)q + 2] = A.z * s; nx[6 * (size_t)q + 3] = S.x * s; nx[6 * (size_t)q + 4] = S.y * s; nx[6 * (size_t)q + 5] = S.z * s;
      }
    });
    for (int q = 0; q < NL; q++) for (int k = 0; k < 6; k++) c->lm[12 * (size_t)live[q] + 3 + k] = nx[6 * (size_t)q + k];
    dilate(); printf("bounce %d done\n", bo + 1); fflush(stdout);
  }
  {                                                        // ごく軽いならし（同じ面の中だけ）
    vector<float> cp2 = c->lm; par(c, H, 16, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int x = 0; x < W; x++) { size_t i = (size_t)y * W + x; if (tx[i].w <= 0 || bad[i] >= .28f) continue; float s[9] = {0}, ws = 0; for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { int X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= W || Y >= H) continue; size_t j = (size_t)Y * W + X; if (tx[j].w <= 0 || bad[j] >= .28f) continue; V3 dp = tx[j].P - tx[i].P; if (dot(tx[i].N, tx[j].N) < .9f || dot(dp, dp) > .6f) continue; float w = (dx ? .6f : 1) * (dy ? .6f : 1); ws += w; for (int q = 0; q < 6; q++) s[q] += cp2[12 * j + 3 + q] * w; } for (int q = 0; q < 6; q++) c->lm[12 * i + 3 + q] = s[q] / ws; } }); dilate();
  }
  if (validOut) for (size_t i = 0; i < NT; i++) validOut[i] = tx[i].w > 0 ? bad[i] : -1;
}
void om_probes(Ctx *c, int nx, const float *px, int ny, const float *py, int nz, const float *pz, int nr) {
  c->px.assign(px, px + nx); c->py.assign(py, py + ny); c->pz.assign(pz, pz + nz); int N = nx * ny * nz; c->pr.assign(81 * (size_t)N, 0.f); vector<float> bad(N);
  par(c, N, 16, [&](int a, int b, int) { for (int q = a; q < b; q++) {
    V3 o{px[q % nx], py[q / nx % ny], pz[q / nx / ny]}; float *R = &c->pr[81 * (size_t)q]; int back = 0;
    for (int i = 0; i < nr; i++) { float u = rev(i) * 2.3283064e-10f, v = sobol2(i) * 2.3283064e-10f, z = 1 - 2 * u, r = std::sqrt(std::max(0.f, 1 - z * z)), p = 2 * PI * v; V3 d{r * std::cos(p), r * std::sin(p), z}; HitR h = trace1(c, o, d, 0, 1e5f, 0, false); V3 K = v3(0), A = v3(0), S = v3(0);
      if (!h.hit) { A = envBase(c->env, d); K = envKey(c->env, d, 0); } else { if (dot(h.ng, d) > 0) { back++; continue; } Surf s; getSurf(c, o, d, 0, h, .01f, s); A = s.alb * (s.lm.key + s.lm.amb) * (1 / PI); S = s.alb * (s.lm.si + s.lm.sd) * (1 / PI); }
      float bs[9]; shBasis(d, bs); float w = 4 * PI / nr; for (int k = 0; k < 9; k++) { float e = bs[k] * w; R[k] += K.x * e; R[9 + k] += K.y * e; R[18 + k] += K.z * e; R[27 + k] += A.x * e; R[36 + k] += A.y * e; R[45 + k] += A.z * e; R[54 + k] += S.x * e; R[63 + k] += S.y * e; R[72 + k] += S.z * e; } }
    bad[q] = back / (float)nr; } });
  for (int it = 0; it < 4; it++) { vector<float> b2 = bad; for (int q = 0; q < N; q++) if (bad[q] > .2f) { int X = q % nx, Y = q / nx % ny, Z = q / nx / ny, k = 0; vector<float> s(81, 0.f); for (int d = 0; d < 6; d++) { int A = X + (d == 0) - (d == 1), B = Y + (d == 2) - (d == 3), C = Z + (d == 4) - (d == 5); if (A < 0 || B < 0 || C < 0 || A >= nx || B >= ny || C >= nz) continue; int j = (C * ny + B) * nx + A; if (bad[j] > .2f) continue; k++; for (int e = 0; e < 81; e++) s[e] += c->pr[81 * (size_t)j + e]; } if (k) { for (int e = 0; e < 81; e++) c->pr[81 * (size_t)q + e] = s[e] / k; b2[q] = 0; } } bad = b2; }
}
void om_probe_get(Ctx *c, float *d) { memcpy(d, c->pr.data(), 4 * c->pr.size()); }
void om_probe_set(Ctx *c, int nx, const float *px, int ny, const float *py, int nz, const float *pz, const float *d) { c->px.assign(px, px + nx); c->py.assign(py, py + ny); c->pz.assign(pz, pz + nz); c->pr.assign(d, d + 81 * (size_t)nx * ny * nz); }

// ---- 1コマ分の動く物 ----
void om_frame(Ctx *c, int ni, const int *im, const float *ix, const float *ic, int nb, const float *bd, int ncv, const float *cv, int nci, const u32 *ci, const float *ccol) {
  if (c->ds) rtcReleaseScene(c->ds); c->ds = rtcNewScene(c->dev); c->inst.clear(); c->balls.clear();
  for (int i = 0; i < ni; i++) {
    Inst I; I.mesh = im[2 * i]; I.mat = im[2 * i + 1]; memcpy(I.a, ix + 24 * i, 48); memcpy(I.b, ix + 24 * i + 12, 48); const float *q = ic + 6 * i; I.tint = {q[0], q[1], q[2]}; I.emi = {q[3], q[4], q[5]}; c->inst.push_back(I);
    RTCGeometry g = rtcNewGeometry(c->dev, RTC_GEOMETRY_TYPE_INSTANCE); rtcSetGeometryInstancedScene(g, c->mesh[I.mesh].sc); bool mv = memcmp(I.a, I.b, 48) != 0; rtcSetGeometryTimeStepCount(g, mv ? 2 : 1); rtcSetGeometryTransform(g, 0, RTC_FORMAT_FLOAT3X4_COLUMN_MAJOR, I.a); if (mv) rtcSetGeometryTransform(g, 1, RTC_FORMAT_FLOAT3X4_COLUMN_MAJOR, I.b); rtcCommitGeometry(g); rtcAttachGeometryByID(c->ds, g, i); rtcReleaseGeometry(g);
  }
  int id = ni; c->gBall = id++; c->gCurve = id++; c->gFM = id;
  if (nb) {
    RTCGeometry g = rtcNewGeometry(c->dev, RTC_GEOMETRY_TYPE_SPHERE_POINT); rtcSetGeometryTimeStepCount(g, 2); float *v0 = (float *)rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_VERTEX, 0, RTC_FORMAT_FLOAT4, 16, nb), *v1 = (float *)rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_VERTEX, 1, RTC_FORMAT_FLOAT4, 16, nb);
    for (int i = 0; i < nb; i++) { const float *q = bd + 22 * i; Ball b; b.a = {q[0], q[1], q[2]}; b.b = {q[3], q[4], q[5]}; b.r = q[6]; memcpy(b.qa, q + 7, 16); memcpy(b.qb, q + 11, 16); b.tint = {q[15], q[16], q[17]}; b.emi = {q[18], q[19], q[20]}; b.kind = (int)q[21]; c->balls.push_back(b); for (int k = 0; k < 3; k++) { v0[4 * i + k] = q[k]; v1[4 * i + k] = q[3 + k]; } v0[4 * i + 3] = v1[4 * i + 3] = b.r; }
    rtcCommitGeometry(g); rtcAttachGeometryByID(c->ds, g, c->gBall); rtcReleaseGeometry(g);
  }
  c->cc.clear(); c->ce.clear(); if (nci) {
    RTCGeometry g = rtcNewGeometry(c->dev, RTC_GEOMETRY_TYPE_ROUND_LINEAR_CURVE); float *v = (float *)rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_VERTEX, 0, RTC_FORMAT_FLOAT4, 16, ncv); memcpy(v, cv, 16 * (size_t)ncv); u32 *x = (u32 *)rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_INDEX, 0, RTC_FORMAT_UINT, 4, nci); memcpy(x, ci, 4 * (size_t)nci);
    for (int i = 0; i < nci; i++) { const float *q = ccol + 6 * i; c->cc.push_back({q[0], q[1], q[2]}); c->ce.push_back({q[3], q[4], q[5]}); } rtcCommitGeometry(g); rtcAttachGeometryByID(c->ds, g, c->gCurve); rtcReleaseGeometry(g);
  }
  c->gs.clear(); c->gb.clear(); for (int i = 0; i < nci; i++) if (lum(c->ce[i]) > .25f) { const float *q = cv + 4 * (size_t)ci[i]; V3 a{q[0], q[1], q[2]}, b{q[4], q[5], q[6]}; bool ct = !c->gs.empty() && i > 0 && ci[i] == ci[i - 1] + 1; if (!ct || c->gs.size() - c->gb.back().a >= 8) c->gb.push_back({v3(0), 0, (int)c->gs.size(), 0, ct}); c->gs.push_back({a, b - a, c->ce[i], q[3]}); c->gb.back().b = (int)c->gs.size(); }
  for (GBlk &B : c->gb) { V3 m = v3(0); for (int i = B.a; i < B.b; i++) m += c->gs[i].p + c->gs[i].e * .5f; B.c = m * (1.f / (B.b - B.a)); for (int i = B.a; i < B.b; i++) for (int k = 0; k < 2; k++) { V3 x = c->gs[i].p + c->gs[i].e * (float)k - B.c; B.r = std::max(B.r, std::sqrt(dot(x, x))); } }
  for (size_t k = 0; k < c->fm.size(); k++) { RTCGeometry g = mkTri(c, c->fm[k].m); rtcAttachGeometryByID(c->ds, g, c->gFM + k); rtcReleaseGeometry(g); }
  rtcCommitScene(c->ds);
}
void om_fm_clear(Ctx *c) { c->fm.clear(); }
void om_fm_add(Ctx *c, int nv, const float *V, const float *N, const float *T, int nf, const u32 *F, const u32 *M) { c->fm.emplace_back(); fill(c->fm.back().m, nv, V, N, T, nullptr, nf, F, M); }

void om_mask(Ctx *c, const u8 *m) { c->mask = m; }
// 足し描きの積み上げ。st = [回数, 明るさの和, その2乗の和, 1回目のやわらかい光3]
void om_add(Ctx *c, const float *x, int W, int H, float *acc, float *st) {
  par(c, H, 8, [&](int a, int b, int) { for (size_t i = (size_t)a * W; i < (size_t)b * W; i++) { if (c->mask && !c->mask[i]) continue; const float *q = x + 15 * i; float *o = acc + 15 * i, *s = st + 6 * i; if (s[0] == 0) for (int k = 0; k < 3; k++) s[3 + k] = q[3 + k];
    float l = lum(V3{q[0] * s[3] + q[6], q[1] * s[4] + q[7], q[2] * s[5] + q[8]}); s[0] += 1; s[1] += l; s[2] += l * l; for (int k = 0; k < 15; k++) o[k] += q[k]; } });
}
// 本番の描画。aux = [質感3, やわらかい光3, その他3, 法線3, 距離, 距離のばらつき, ざらつきの大きさ]
void om_render(Ctx *c, const float *fp, const int *ip, float *aux) {
  FrameP f; f.sky = fp[0]; f.sun = fp[1]; f.proj = fp[2]; f.w = ip[0]; f.h = ip[1]; f.spp = ip[2]; f.seed = ip[3]; const float *q = fp + 8; auto g = [&](int i) { return V3{q[i], q[i + 1], q[i + 2]}; };
  f.cp0 = g(0); f.cr0 = g(3); f.cu0 = g(6); f.cf0 = g(9); f.cp1 = g(12); f.cr1 = g(15); f.cu1 = g(18); f.cf1 = g(21); f.tanw0 = q[24]; f.tanw1 = q[25]; f.foc0 = q[26]; f.foc1 = q[27]; f.lens0 = q[28]; f.lens1 = q[29]; f.y0 = ip[4]; f.y1 = ip[5]; f.amb2 = fp[3];
  const bool fx = ip[6] != 0; const V3 darkAmb{.55f, .7f, 1.f}; const int W = f.w, H = f.h, NB = std::min(8, (f.spp + 15) / 16), nS = NB * 16; const float asp = (float)H / W; const int BN = c->bnN; const u8 *bn = c->bn.data(); const STab T = mkTab(nS), T2 = mkTab(48), T3 = mkTab(64);
  const int nR = c->mask ? 1 : nS <= 16 ? 4 : nS <= 32 ? 2 : 1; const bool more = nS <= 32 && !c->mask;      // ちらつきやすい所だけ標本を足す: 金属の映り込みは1画素64本、日ざしの影のふちは4倍
  RTCIntersectArguments ia; rtcInitIntersectArguments(&ia); ia.flags = RTC_RAY_QUERY_FLAG_COHERENT; RTCOccludedArguments oc; rtcInitOccludedArguments(&oc); oc.flags = RTC_RAY_QUERY_FLAG_COHERENT; RTCOccludedArguments oi; rtcInitOccludedArguments(&oi);
  const float cone = 2 * f.tanw0 / W; const bool hasSun = f.sun > 1e-4f, hasProj = f.proj > 1e-4f, hasSky = f.sky > 1e-4f; const Sun &sn = c->sun; const Env &en = c->env;
  struct CamT { V3 P, R, U, F; float tw, fo, le; }; vector<CamT> cam(nS);           // 露光中のカメラの動き（時刻は標本ごとに固定、画素ごとに順番だけ変える）
  for (int i = 0; i < nS; i++) { float t = T.tt[i]; CamT &k = cam[i]; k.P = lerp(f.cp0, f.cp1, t); k.R = lerp(f.cr0, f.cr1, t); k.U = lerp(f.cu0, f.cu1, t); k.F = lerp(f.cf0, f.cf1, t); k.tw = f.tanw0 + (f.tanw1 - f.tanw0) * t; k.fo = f.foc0 + (f.foc1 - f.foc0) * t; k.le = f.lens0 + (f.lens1 - f.lens0) * t; }
  u32 bh[16]; for (int k = 0; k < 16; k++) bh[k] = hash32(k * 131 + f.seed * 7907); for (auto &z : gT) z = 0;
  const int TS = 16; int tx = (W + TS - 1) / TS, ty = (f.y1 - f.y0 + TS - 1) / TS;
  par(c, tx * ty, 1, [&](int a, int b, int) { uint64_t tm_[8] = {0}; for (int ti = a; ti < b; ti++) { int X0 = ti % tx * TS, Y0 = f.y0 + ti / tx * TS;
    for (int y = Y0; y < std::min(f.y1, Y0 + TS); y++) for (int x = X0; x < std::min(W, X0 + TS); x++) {
      if (c->mask && !c->mask[(size_t)y * W + x]) continue;
      uint64_t c0 = tsc(); float o1[12]; for (int k = 0; k < 12; k++) { int X = (x + (bh[k] & 0xffff)) % BN, Y = (y + (bh[k] >> 16)) % BN; o1[k] = (bn[(size_t)Y * BN + X] + .5f) / 256.f; }
      u32 ph = hash32(x * 1973 + y * 9277 + f.seed * 26699); const u32 mk = nS - 1; const bool p2 = (nS & mk) == 0; const u32 pf = fx ? 0x2d4c9f1bu : ph;      // fx: ぶれ・ぼけの標本の並びを全画素でそろえる（ふちがざらつかない）
      auto ix = [&](int i, int d) { u32 q = d == 4 || d == 0 ? pf : ph; return p2 ? (int)(((u32)i ^ (q >> (d * 5))) & mk) : (i + (int)((q >> (d * 5)) & 31)) % nS; };
      float rc[6], rs_[6]; for (int k = 0; k < 6; k++) { float an = 2 * PI * (fx && k == 0 ? .37f : o1[k]); rc[k] = std::cos(an); rs_[k] = std::sin(an); }        // 円盤の回転: 0レンズ 1日ざし 2周囲 3つや
      auto disk = [&](int i, int d, float &u, float &v) { int k = ix(i, d); float X = T.dx[k], Y = T.dy[k]; u = X * rc[d] - Y * rs_[d]; v = X * rs_[d] + Y * rc[d]; };
      V3 sA = v3(0), sE = v3(0), sR = v3(0), sN = v3(0); float sW = 0, z0 = -1, sZ = 0, sZ2 = 0, sV = 0, sVm = 0; V3 sC = v3(0);
      for (int nb = 0; nb < NB; nb++) {
        AL RTCRayHit16 r; AL int va[16]; V3 O[16], D[16]; float tm[16];
        for (int i = 0; i < 16; i++) {
          int gi = nb * 16 + i, ti_ = ix(gi, 4); const CamT &k = cam[ti_]; tm[i] = T.tt[ti_]; float sx = x + .5f + T.px[gi], sy = y + .5f + T.py[gi]; V3 d = k.F + k.R * ((2 * sx / W - 1) * k.tw) + k.U * ((1 - 2 * sy / H) * k.tw * asp), P = k.P;
          if (k.le > 0) { float lu, lv; disk(gi, 0, lu, lv); V3 off = k.R * (lu * k.le) + k.U * (lv * k.le); P += off; d = d * k.fo - off; } d = norm(d); O[i] = P; D[i] = d; va[i] = -1; setRay(r.ray, i, P, d, .01f, 1e5f, tm[i]); r.hit.geomID[i] = RTC_INVALID_GEOMETRY_ID; r.hit.instID[0][i] = RTC_INVALID_GEOMETRY_ID;
        }
        uint64_t c1 = tsc(); tm_[0] += c1 - c0;
        rtcIntersect16(va, c->ss, &r, &ia); HitR hh[16]; for (int i = 0; i < 16; i++) { bool ht = r.hit.geomID[i] != RTC_INVALID_GEOMETRY_ID; hh[i] = {ht, false, r.ray.tfar[i], r.hit.geomID[i], r.hit.primID[i], RTC_INVALID_GEOMETRY_ID, r.hit.u[i], r.hit.v[i], {r.hit.Ng_x[i], r.hit.Ng_y[i], r.hit.Ng_z[i]}}; r.hit.geomID[i] = RTC_INVALID_GEOMETRY_ID; r.hit.instID[0][i] = RTC_INVALID_GEOMETRY_ID; }
        if (c->ds) { rtcIntersect16(va, c->ds, &r, &ia); for (int i = 0; i < 16; i++) if (r.hit.geomID[i] != RTC_INVALID_GEOMETRY_ID) hh[i] = {true, true, r.ray.tfar[i], r.hit.geomID[i], r.hit.primID[i], r.hit.instID[0][i], r.hit.u[i], r.hit.v[i], {r.hit.Ng_x[i], r.hit.Ng_y[i], r.hit.Ng_z[i]}}; }
        uint64_t c2 = tsc(); tm_[1] += c2 - c1;
        Surf S[16]; V3 Ex[16]; AL RTCRay16 rs; AL int vs[16]; V3 ws[16]; AL RTCRay16 rk; AL int vk[16], vkS[16]; V3 wk[16]; AL RTCRay16 rm; AL int vm[16]; AL RTCRay16 rp; AL int vp[16]; V3 wp[16]; bool anyS = false, anyK = false, anyM = false, anyP = false, anyKS = false; float spS[16]; float gbCache = -1; V3 gbP{1e9f, 0, 0};
        bool homo = hh[0].hit && !hh[0].dyn; if (homo) { V3 n0 = norm(hh[0].ng); for (int i = 1; i < 16 && homo; i++) homo = hh[i].hit && !hh[i].dyn && hh[i].geom == hh[0].geom && dot(norm(hh[i].ng), n0) > .995f && std::fabs(hh[i].t - hh[0].t) < .02f * hh[0].t; }   // 全部が同じ面なら、質感は1つおきに調べて使い回す
        for (int i = 0; i < 16; i++) {
          vs[i] = vk[i] = vkS[i] = vm[i] = vp[i] = 0; spS[i] = 0; if (!hh[i].hit) { S[i].m = nullptr; Ex[i] = envBase(en, D[i]) * f.sky; continue; }
          bool sh = homo && (i & 3); if (sh) { V3 q = O[i] + D[i] * hh[i].t, e = q - S[i & ~3].P; float w = 2 * cone * hh[i].t; if (dot(e, e) < w * w) { S[i] = S[i & ~3]; S[i].P = q; } else sh = false; }      // ぶれ・ぼけで2画素より離れた所を見ているときは、質感も1つずつ調べる
          if (!sh) getSurf(c, O[i], D[i], tm[i], hh[i], cone, S[i]); Surf &s = S[i]; int gi = nb * 16 + i; V3 o = s.P + s.Ng * (.004f + hh[i].t * 2e-5f);
          if (hasSun) { float u, v; disk(gi, 1, u, v); V3 d = norm(sn.d + sn.e1 * (u * sn.ang) + sn.e2 * (v * sn.ang)); float nl = dot(s.N, d);
            if (nl > 0 && dot(s.Ng, d) > 0) { V3 dp = s.P - gbP; float gb; if (gbCache >= 0 && dot(dp, dp) < .012f) gb = gbCache; else { gb = gbCache = goboAt(c, s.P, 0); gbP = s.P; }
              if (gb > .004f) { ws[i] = sn.L * (gb * f.sun * nl); vs[i] = -1; anyS = true; setRay(rs, i, o, d, 0, 1e4f, tm[i]);
                if (!s.m->metal && s.m->f0 > 0) { V3 hv = norm(d - D[i]); float nh = std::max(0.f, dot(s.N, hv)), a2 = s.rough * s.rough; a2 *= a2; float dn = nh * nh * (a2 - 1) + 1, Dg = a2 / (PI * dn * dn), vh = std::max(0.f, dot(hv, d)), om = 1 - vh, o2 = om * om, F = s.m->f0 + (1 - s.m->f0) * o2 * o2 * om; spS[i] = std::min(30.f, Dg * F * .25f / std::max(.08f, vh * vh)) * s.spec; } } } }
          if (hasSky) {
            if (!s.stat || (c->ds && (i & 3) == (homo ? 0 : (i & 2)))) { int k = ix(gi, 5); V3 d; V3 L = keySample(en, fr(T.su[k] + o1[6]), fr(T.sv[k] + o1[7]), d); float nl = dot(s.N, d);
              if (nl > 0 && dot(s.Ng, d) > 0) { if (s.stat) { if (lum(s.lm.key) > 1e-3f) { vk[i] = -1; anyK = true; setRay(rk, i, o, d, 0, 60.f, tm[i]); } } else { wk[i] = L * nl; vk[i] = vkS[i] = -1; anyK = anyKS = true; setRay(rk, i, o, d, 0, 1e4f, tm[i]); } } }
            if (c->ds && (!s.stat || (homo ? (i & 3) == 2 : (i & 1)))) { float u, v; disk(gi, 2, u, v); V3 t, bb; onb(s.N, t, bb); V3 dd = t * u + bb * v + s.N * std::sqrt(std::max(0.f, 1 - u * u - v * v)); if (dot(dd, s.Ng) > 0) { vm[i] = -1; anyM = true; setRay(rm, i, o, dd, 0, 45.f, tm[i]); } }
          }
          if (hasProj) { V3 d; float ds; V3 L = projLight(c, s.P, s.N, d, ds); if (L.x + L.y + L.z > 1e-5f && dot(s.Ng, d) > 0) { wp[i] = L * f.proj; vp[i] = -1; anyP = true; setRay(rp, i, o, d, 0, ds, tm[i]); } }
        }
        uint64_t c3 = tsc(); tm_[2] += c3 - c2;
        auto occ2 = [&](int *v, RTCRay16 &q, RTCOccludedArguments *ar) { rtcOccluded16(v, c->ss, &q, ar); if (c->ds) { AL int w[16]; bool any = false; for (int i = 0; i < 16; i++) { w[i] = v[i] && q.tfar[i] > 0 ? -1 : 0; any |= w[i] != 0; } if (any) rtcOccluded16(w, c->ds, &q, ar); } };
        float vf[16]; if (anyS) occ2(vs, rs, &oc); int cS = 0, cL = 0; for (int i = 0; i < 16; i++) { bool l = vs[i] && rs.tfar[i] > 0; vf[i] = l; cS += vs[i] != 0; cL += l; }
        if (more && cL > 0 && cL < cS) { for (int e = 0; e < 3; e++) { AL RTCRay16 rx; AL int vx[16]; for (int i = 0; i < 16; i++) { vx[i] = vs[i]; if (!vs[i]) continue; const Surf &s = S[i]; int k = (e * 16 + i + (int)((ph >> 7) & 31) + nb * 11) % 48; float X = T2.dx[k], Y = T2.dy[k], u = X * rc[1] - Y * rs_[1], v = X * rs_[1] + Y * rc[1]; V3 d = norm(sn.d + sn.e1 * (u * sn.ang) + sn.e2 * (v * sn.ang)); setRay(rx, i, s.P + s.Ng * (.004f + hh[i].t * 2e-5f), d, 0, 1e4f, tm[i]); }
            occ2(vx, rx, &oc); for (int i = 0; i < 16; i++) if (vs[i] && rx.tfar[i] > 0) vf[i] += 1; } for (int i = 0; i < 16; i++) vf[i] *= .25f; }
        if (anyP) occ2(vp, rp, &oc); uint64_t c4 = tsc(); tm_[3] += c4 - c3;
        if (anyKS) rtcOccluded16(vkS, c->ss, &rk, &oi); if (anyK && c->ds) { AL int w[16]; for (int i = 0; i < 16; i++) w[i] = vk[i] && rk.tfar[i] > 0 ? -1 : 0; rtcOccluded16(w, c->ds, &rk, &oi); } if (anyM) rtcOccluded16(vm, c->ds, &rm, &oi);
        uint64_t c5 = tsc(); tm_[4] += c5 - c4;
        for (int i = 0; i < 16; i++) {
          Surf &s = S[i]; if (!s.m) { sR += Ex[i]; sC += Ex[i]; continue; } int gi = nb * 16 + i; V3 E = v3(0); float ao = vm[i] && rm.tfar[i] < 0 ? 0.f : 1.f; float kv = vk[i] && rk.tfar[i] < 0 ? 0.f : 1.f; float so;
          if (s.stat) { V3 am = s.lm.amb * f.sky + s.lm.si * f.sun; { const float q = homo ? 4.f : 2.f; E = s.lm.key * (f.sky * (1 - q * (1 - kv))) + am * (1 - .78f * q * (1 - ao)); } so = clamp01(lum(s.lm.key + s.lm.amb) * .38f); }
          else { PR p = probe(c, s.P, s.N); if (vk[i] && kv > 0) E += wk[i] * f.sky; V3 am = p.amb * f.sky + p.sun * f.sun; E += am * (.2f + .8f * ao); so = clamp01(lum(p.key + p.amb) * .4f) * (.4f + .6f * ao); }
          if (f.amb2 > 0) E += darkAmb * (f.amb2 * (s.stat ? .35f + .65f * clamp01(lum(s.lm.amb) * .5f) : .7f) * (.3f + .7f * ao));
          V3 sunC = v3(0), Ed = v3(0); if (vf[i] > 0) { sunC = ws[i] * vf[i]; Ed += sunC; } if (vp[i] && rp.tfar[i] > 0) Ed += wp[i];
          const Mat &m = *s.m; float cs = clamp01(-dot(s.N, D[i])); V3 R = D[i] + s.N * (2 * cs); if (dot(R, s.Ng) < .01f) R = norm(R + s.Ng * (.02f - dot(R, s.Ng))); float om = 1 - cs, fw = om * om; fw = fw * fw * om;
          auto gloss = [&](float ro, int e = 0, int ne = 1) { float u, v; if (ne > 1) { int k = ((u32)(gi * ne + e) ^ (ph >> 15)) & 63; float X = T3.dx[k], Y = T3.dy[k]; u = X * rc[3] - Y * rs_[3]; v = X * rs_[3] + Y * rc[3]; } else disk(gi, 3, u, v); float r2 = std::min(.98f, u * u + v * v), k = ro * ro * 2 / std::sqrt(1 - r2 * .98f); V3 t, bb; onb(R, t, bb); V3 rd = norm(R + t * (u * k) + bb * (v * k)); return dot(rd, s.Ng) < 0 ? R : rd; };
          V3 alb = s.alb, rad = s.emi;
          if (m.metal) {
            V3 F = s.alb + (v3(1) - s.alb) * fw; V3 L = v3(0); for (int e = 0; e < nR; e++) L += secondary(c, s.P + s.Ng * .006f, gloss(s.rough, e, nR), tm[i], f, cone + s.rough * .3f, s.rough * .6f, .16f + s.rough * .35f); rad += F * L * (1.f / nR); if (vf[i] > 0) { V3 hv = norm(sn.d - D[i]); float nh = std::max(0.f, dot(s.N, hv)), a2 = std::max(.0025f, s.rough * s.rough * s.rough * s.rough), dn = nh * nh * (a2 - 1) + 1; rad += F * sunC * std::min(12.f, a2 / (PI * dn * dn) * .25f); }
            if (vp[i] && rp.tfar[i] > 0) rad += s.alb * wp[i] * (.7f / PI); alb = v3(0); rad += s.alb * (E + Ed) * (.10f / PI);
          } else if (m.f0 > 0) {
            float F = (m.f0 + (std::max(1 - s.rough, m.f0) - m.f0) * fw) * s.spec; V3 L; if (m.refl) L = secondary(c, s.P + s.Ng * .006f, s.rough > .04f ? gloss(s.rough) : R, tm[i], f, cone + s.rough * .3f, s.rough * .5f, .02f + s.rough * .4f); else L = (envRefl(en, R) + envKey(en, R, s.rough * 1.3f)) * (f.sky * so);
            rad += L * F; if (vf[i] > 0) rad += sunC * spS[i]; alb = alb * (1 - F);
          }
          if (m.sheen > 0) alb = alb * (1 + m.sheen * om * om * om);
          rad += alb * Ed * (1 / PI); E = E * (1 / PI); { float le = lum(E); sV += le * le; sVm += le; } sA += alb; sC += alb * E; sE += E; sR += rad; sC += rad; { if (z0 < 0) z0 = hh[i].t; const float wa = lum(alb) + .01f, dz = hh[i].t - z0; sW += wa; sN += s.N * wa; sZ += dz * wa; sZ2 += dz * dz * wa; }      // 手がかり（向き・奥行き）は、やわらかい光をよく返す面ほど重く数える
        }
        c0 = tsc(); tm_[5] += c0 - c5;
      }
      float k = 1.f / nS; float *o = aux + 15 * ((size_t)(y - f.y0) * W + x); V3 C = (sC - sR) * k, A = sA * k; o[0] = A.x; o[1] = A.y; o[2] = A.z; o[3] = A.x > 1e-4f ? C.x / A.x : sE.x * k; o[4] = A.y > 1e-4f ? C.y / A.y : sE.y * k; o[5] = A.z > 1e-4f ? C.z / A.z : sE.z * k; o[6] = sR.x * k; o[7] = sR.y * k; o[8] = sR.z * k; { const float iw = sW > 0 ? 1 / sW : 0, mz = sZ * iw; const V3 gn = dot(sN, sN) > 1e-12f ? norm(sN) : v3(0); o[9] = gn.x; o[10] = gn.y; o[11] = gn.z; o[12] = std::max(0.f, z0) + mz; o[13] = std::sqrt(std::max(0.f, sZ2 * iw - mz * mz)); }      // 最後の1つは、1画素の中の奥行きのばらつき（ふちの画素を見分ける）
      { float mv = sVm * k; o[14] = std::max(0.f, sV * k - mv * mv) * k; }
    } } for (int k = 0; k < 6; k++) gT[k] += tm_[k]; });
  if (getenv("OM_PROF")) { double t = 0; for (int k = 0; k < 6; k++) t += gT[k]; const char *n[6] = {"rays", "trace", "surf+setup", "sun occ", "soft occ", "shade"}; for (int k = 0; k < 6; k++) printf("%s %.0f%% (%.0f cyc/spl)  ", n[k], 100 * gT[k] / t, gT[k] / ((double)W * (f.y1 - f.y0) * nS)); printf("\n"); fflush(stdout); }
}
}
#include "develop.h"
