// 玉の模様: だいだい色の地に、白い丸と「5.6」。d は玉に固定した座標での向き。
static vector<u8> gSkin; static int gSkinN = 0; static V3 gSkinCol[3] = {{.80f, .235f, .10f}, {.93f, .90f, .84f}, {.10f, .09f, .10f}};
static V3 ballSkin(V3 d, float px) {
  const V3 A = gSkinCol[0], W = gSkinCol[1], K = gSkinCol[2]; float e = std::max(.012f, px * 1.2f); float r = std::sqrt(d.x * d.x + d.y * d.y); const float R0 = .60f;
  float band = 1 - sstep(.030f, .030f + e, std::fabs(d.z)); V3 c = lerp(A, W, band * .92f);
  if (r < R0 + e) {
    float t = 1 - sstep(R0 - e, R0, r); V3 w = W; if (gSkinN) { float u = (d.z > 0 ? d.x : -d.x) / R0 * .5f + .5f, v = .5f - d.y / R0 * .5f; float x = u * gSkinN - .5f, y = v * gSkinN - .5f; int x0 = std::clamp((int)x, 0, gSkinN - 2), y0 = std::clamp((int)y, 0, gSkinN - 2); float fx = clamp01(x - x0), fy = clamp01(y - y0); auto P = [&](int X, int Y) { return gSkin[Y * gSkinN + X] / 255.f; }; float a = (P(x0, y0) * (1 - fx) + P(x0 + 1, y0) * fx) * (1 - fy) + (P(x0, y0 + 1) * (1 - fx) + P(x0 + 1, y0 + 1) * fx) * fy; w = lerp(W, K, a); }
    c = lerp(c, w, t);
  }
  return c;
}
