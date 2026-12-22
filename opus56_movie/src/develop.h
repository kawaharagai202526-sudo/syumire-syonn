// 現像: 光のざらつき取り（質感はさわらない）→ にじみ → 明るさの曲線 → 8bit
static void gaussBlur(vector<float> &im, int w, int h, float sig, Ctx *c) {      // 3回の箱ぼかし
  int r = std::max(1, (int)std::lround(std::sqrt(sig * sig * 12 / 3 + 1) / 2 - .5f)); vector<float> t(im.size());
  for (int it = 0; it < 3; it++) {
    par(c, h, 16, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int k = 0; k < 3; k++) { float s = 0; auto P = [&](int x) { return im[3 * ((size_t)y * w + std::clamp(x, 0, w - 1)) + k]; }; for (int x = -r; x <= r; x++) s += P(x); for (int x = 0; x < w; x++) { t[3 * ((size_t)y * w + x) + k] = s / (2 * r + 1); s += P(x + r + 1) - P(x - r); } } });
    par(c, h, 16, [&](int a, int b, int) { vector<float> s(3 * w); for (int y = a; y < b; y++) { if (y == a) { std::fill(s.begin(), s.end(), 0.f); for (int j = -r; j <= r; j++) { const float *q = &t[3 * (size_t)std::clamp(y + j, 0, h - 1) * w]; for (int i = 0; i < 3 * w; i++) s[i] += q[i]; } } float *o = &im[3 * (size_t)y * w]; for (int i = 0; i < 3 * w; i++) o[i] = s[i] / (2 * r + 1); const float *p = &t[3 * (size_t)std::clamp(y + r + 1, 0, h - 1) * w], *m = &t[3 * (size_t)std::clamp(y - r, 0, h - 1) * w]; for (int i = 0; i < 3 * w; i++) s[i] += p[i] - m[i]; } });
  }
}
static inline float curve(float x, float clip) {      // 肩のなめらかな曲線（中間はほぼ素直、明るい所だけ寝かせる）
  const float s = .70f; if (x < s) return x; float t = (x - s) / (1 - s); (void)clip; return s + (1 - s) * (1 - std::exp(-t * 1.02f));
}
extern "C" {
void om_skin(int n, const u8 *d, const float *col) { gSkinN = n; gSkin.assign(d, d + (size_t)n * n); for (int i = 0; i < 3; i++) gSkinCol[i] = {col[3 * i], col[3 * i + 1], col[3 * i + 2]}; }
// p: [exposure, bloom, vignette, grain, saturation, contrast, fadeR,fadeG,fadeB, fadeA, seed, denoise, tintR, tintG, tintB]
void om_develop(Ctx *c, const float *aux, int W, int H, const float *p, u8 *out, float *lin) {
  size_t N = (size_t)W * H; vector<float> E(4 * N), T(4 * N);                 // rgb + 分散
  par(c, H, 16, [&](int a, int b, int) { for (size_t i = (size_t)a * W; i < (size_t)b * W; i++) { const float *q = aux + 15 * i; E[4 * i] = q[3]; E[4 * i + 1] = q[4]; E[4 * i + 2] = q[5]; E[4 * i + 3] = q[14]; } });
  if (p[11] > 0) {
    static const float k1[3] = {.375f, .25f, .0625f};
    vector<float> gz(N); par(c, H, 16, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int x = 0; x < W; x++) { size_t i = (size_t)y * W + x; float g = 0; if (x > 0 && x < W - 1 && y > 0 && y < H - 1) { auto z = [&](size_t j) { return aux[15 * j + 12]; }; auto sl = [&](float l, float m, float r) { float p = std::fabs(r - m), q = std::fabs(m - l); return std::min(p, q); }; g = std::max(sl(z(i - 1), z(i), z(i + 1)), sl(z(i - W), z(i), z(i + W))); } gz[i] = g; } });      // 面の傾き（段差にまどわされないよう、左右・上下の小さいほうを取る）
    // 混ぜてよい相手か: 向きと奥行きが同じ面。1つの面だけが見えている画素は、2つの面にまたがる画素を相手にしない。またがる画素は、自分がまたいでいる幅まで許す
    auto geo = [&](const float *q, const float *o, float iz) { float n = o[9] * q[9] + o[10] * q[10] + o[11] * q[11]; if (n < .5f) return 0.f; n *= n; n *= n; n *= n; n *= n; return n * std::exp(-(std::fabs(o[12] - q[12]) + .8f * std::max(0.f, o[13] - 1.5f * q[13] - .03f)) * iz); };
    auto tol = [&](size_t i, float st) { const float *q = aux + 15 * i; return 1.f / (gz[i] * st * 2.5f + .0004f * q[12] + .02f + 1.2f * std::min(2.f, std::max(0.f, q[13] - gz[i]))); };
    { vector<float> v(N); par(c, H, 16, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int x = 0; x < W; x++) { size_t i = (size_t)y * W + x; const float *q = aux + 15 * i, iz = tol(i, 1); float s = 0, w = 0; for (int dy = -2; dy <= 2; dy++) for (int dx = -2; dx <= 2; dx++) { int X = std::clamp(x + dx, 0, W - 1), Y = std::clamp(y + dy, 0, H - 1); size_t j = (size_t)Y * W + X; float g = k1[std::abs(dx)] * k1[std::abs(dy)] * geo(q, aux + 15 * j, iz); s += g * E[4 * j + 3]; w += g; } v[i] = w > 0 ? s / w : E[4 * i + 3]; } }); for (size_t i = 0; i < N; i++) E[4 * i + 3] = v[i]; }
    for (int it = 0; it < 4; it++) {
      int st = 1 << it; par(c, H, 8, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int x = 0; x < W; x++) {
        size_t i = (size_t)y * W + x; const float *q = aux + 15 * i, *e = &E[4 * i]; float *t = &T[4 * i]; if (e[3] < 1e-9f) { memcpy(t, e, 16); continue; }
        float le = e[0] * .3f + e[1] * .6f + e[2] * .1f, sg = 1.f / (p[11] * 3.f * std::sqrt(e[3]) + 1e-4f); float ws = 0, r = 0, g = 0, bl = 0, vv = 0; float iz = tol(i, st);
        for (int dy = -2; dy <= 2; dy++) { int Y = y + dy * st; if (Y < 0 || Y >= H) continue; for (int dx = -2; dx <= 2; dx++) { int X = x + dx * st; if (X < 0 || X >= W) continue; size_t j = (size_t)Y * W + X; const float *o = aux + 15 * j, *f = &E[4 * j]; float gw = geo(q, o, iz); if (gw < 1e-5f) continue; float lf = f[0] * .3f + f[1] * .6f + f[2] * .1f; float w = k1[std::abs(dx)] * k1[std::abs(dy)] * gw * std::exp(-std::fabs(lf - le) * sg); ws += w; r += w * f[0]; g += w * f[1]; bl += w * f[2]; vv += w * w * f[3]; } }
        if (ws < 1e-6f) { memcpy(t, e, 16); continue; } t[0] = r / ws; t[1] = g / ws; t[2] = bl / ws; t[3] = vv / (ws * ws); } }); std::swap(E, T);
    }
  }
  vector<float> C(3 * N); par(c, H, 16, [&](int a, int b, int) { for (size_t i = (size_t)a * W; i < (size_t)b * W; i++) { const float *q = aux + 15 * i; for (int k = 0; k < 3; k++) C[3 * i + k] = (q[k] * E[4 * i + k] + q[6 + k]) * p[0] * p[12 + k]; } });
  if (lin) memcpy(lin, C.data(), 12 * N);
  if (p[1] > 0) {                                    // にじみ
    int w = W / 4, h = H / 4; vector<float> d(3 * (size_t)w * h); par(c, h, 8, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int x = 0; x < w; x++) for (int k = 0; k < 3; k++) { float s = 0; for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) s += std::min(12.f, C[3 * ((size_t)(4 * y + j) * W + 4 * x + i) + k]); d[3 * ((size_t)y * w + x) + k] = s / 16; } });
    vector<float> s1 = d; float sc = W / 1080.f; gaussBlur(s1, w, h, 2.2f * sc, c); vector<float> s2 = s1; gaussBlur(s2, w, h, 8.f * sc, c); vector<float> s3 = s2; gaussBlur(s3, w, h, 24.f * sc, c); for (size_t i = 0; i < d.size(); i++) d[i] = (s1[i] * .45f + s2[i] * .33f + s3[i] * .22f);
    par(c, H, 8, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int x = 0; x < W; x++) { float fx = std::clamp((x + .5f) / 4 - .5f, 0.f, w - 1.001f), fy = std::clamp((y + .5f) / 4 - .5f, 0.f, h - 1.001f); int x0 = (int)fx, y0 = (int)fy; fx -= x0; fy -= y0; const float *q = &d[3 * ((size_t)y0 * w + x0)], *r = q + 3 * w; for (int k = 0; k < 3; k++) { float v = (q[k] * (1 - fx) + q[k + 3] * fx) * (1 - fy) + (r[k] * (1 - fx) + r[k + 3] * fx) * fy; float &o = C[3 * ((size_t)y * W + x) + k]; o = o * (1 - p[1]) + v * p[1]; } } });
  }
  u32 sd = hash32((u32)p[10] * 7717 + 3); par(c, H, 8, [&](int a, int b, int) { for (int y = a; y < b; y++) for (int x = 0; x < W; x++) {
    float *q = &C[3 * ((size_t)y * W + x)]; float dx = (x + .5f) / W - .5f, dy = ((y + .5f) / H - .5f); float r2 = dx * dx * 1.1f + dy * dy * 1.3f; float vg = 1 - p[2] * r2 * 1.7f; V3 k{q[0] * vg, q[1] * vg, q[2] * vg}; float pk = std::max({k.x, k.y, k.z}); if (pk > .7f) { float np = curve(pk, 1); float sc = np / pk; V3 m = k * sc; float ds = clamp01((pk - 1.f) * .22f); m = lerp(m, v3(np), ds); k = m; }
    float l = lum(k); k = v3(l) + (k - v3(l)) * p[4]; u32 h = hash32(x * 1597 + y * 51749 + sd); float g1 = ((h & 0xffff) / 65535.f + (h >> 16) / 65535.f - 1.f); u8 *o = out + 3 * ((size_t)y * W + x); float v[3] = {k.x, k.y, k.z};
    for (int i = 0; i < 3; i++) { float s = std::max(0.f, v[i]); s = s <= .0031308f ? 12.92f * s : 1.055f * std::pow(s, 1 / 2.4f) - .055f; float ct = p[5]; s = s + ct * (s - .5f) * s * (1 - s) * 2.f; s = s * (1 - p[9]) + p[6 + i] * p[9]; s += g1 * (p[3] * (1 - .6f * std::fabs(2 * s - 1)) + .5f / 255); o[i] = (u8)std::lround(clamp01(s) * 255); }
  } });
}
}
