// kino — 地形・街・艦船・煙を描くためのCPUレイトレーサ（ISPC + Embree 4）
#include <embree4/rtcore.isph>
#define PI 3.14159265f
typedef float<2> float2; typedef float<3> float3; typedef float<4> float4;
#define INL static inline
INL float dot(float3 a, float3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
INL uniform float dot(uniform float3 a, uniform float3 b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
INL float3 cross(float3 a, float3 b) { float3 r = {a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x}; return r; }
INL float len(float3 a) { return sqrt(dot(a, a)); }
INL float3 norm(float3 a) { return a * rsqrt(max(dot(a, a), 1e-20f)); }
INL uniform float3 norm(uniform float3 a) { return a * (1.f / sqrt(max(dot(a, a), 1e-20f))); }
INL float3 v3(float a, float b, float c) { float3 r = {a, b, c}; return r; }
INL uniform float3 uv3(uniform float a, uniform float b, uniform float c) { uniform float3 r = {a, b, c}; return r; }
INL float3 splat(float a) { float3 r = {a, a, a}; return r; }
INL float sat(float x) { return clamp(x, 0.f, 1.f); }
INL uniform float sat(uniform float x) { return clamp(x, 0.f, 1.f); }
INL float sstep(float a, float b, float x) { float t = sat((x - a) / (b - a)); return t * t * (3.f - 2.f * t); }
INL float lerp(float a, float b, float t) { return a + (b - a) * t; }
INL uniform float lerp(uniform float a, uniform float b, uniform float t) { return a + (b - a) * t; }
INL float3 lerp(float3 a, float3 b, float t) { return a + (b - a) * t; }
INL float3 vexp(float3 a) { return v3(exp(a.x), exp(a.y), exp(a.z)); }
INL uniform float3 vexp(uniform float3 a) { return uv3(exp(a.x), exp(a.y), exp(a.z)); }
INL float log2(float x) { return log(x) * 1.442695041f; }
INL uniform float log2(uniform float x) { return log(x) * 1.442695041f; }
INL float frac(float x) { return x - floor(x); }
INL float lum(float3 c) { return dot(c, v3(.2126f, .7152f, .0722f)); }
INL unsigned int32 ihash(unsigned int32 x) { x ^= x >> 16; x *= 0x7feb352dU; x ^= x >> 15; x *= 0x846ca68bU; x ^= x >> 16; return x; }
INL float u2f(unsigned int32 h) { return (float)(int)(h >> 8) * (1.f / 16777216.f); }
INL float hash2(int x, int y) { return u2f(ihash((unsigned int32)x * 0x9E3779B1U ^ ((unsigned int32)y * 0x85EBCA77U + 0x1234567U))); }
INL float hash3(int x, int y, int z) { return u2f(ihash((unsigned int32)x * 0x9E3779B1U ^ (unsigned int32)y * 0x85EBCA77U ^ (unsigned int32)z * 0xC2B2AE3DU)); }
INL float vnoise(float x, float y) {
    float fx = floor(x), fy = floor(y); int i = (int)fx, j = (int)fy; float u = x - fx, v = y - fy; u = u*u*(3-2*u); v = v*v*(3-2*v);
    return lerp(lerp(hash2(i, j), hash2(i+1, j), u), lerp(hash2(i, j+1), hash2(i+1, j+1), u), v); }
INL float vnoise3(float x, float y, float z) {
    float fx = floor(x), fy = floor(y), fz = floor(z); int i = (int)fx, j = (int)fy, k = (int)fz; float u = x-fx, v = y-fy, w = z-fz; u = u*u*(3-2*u); v = v*v*(3-2*v); w = w*w*(3-2*w);
    return lerp(lerp(lerp(hash3(i,j,k), hash3(i+1,j,k), u), lerp(hash3(i,j+1,k), hash3(i+1,j+1,k), u), v),
                lerp(lerp(hash3(i,j,k+1), hash3(i+1,j,k+1), u), lerp(hash3(i,j+1,k+1), hash3(i+1,j+1,k+1), u), v), w); }
INL float fbm(float x, float y, uniform int o) { float a = .5f, s = 0; for (uniform int i = 0; i < o; i++) { s += a * vnoise(x, y); float t = x*1.6f - y*1.2f + 17.3f; y = x*1.2f + y*1.6f - 9.1f; x = t; a *= .5f; } return s; }

// ---------------------------------------------------------------- 共有データ
struct Tex { uniform int w, h, nlev, wrap; uniform int ofs[14]; uniform unsigned int32 * uniform px; };
struct Patch { uniform float x0, z0, dx, inv, ax0, az0, ainv, xinv; uniform int nx, nz, hasAux, pad; uniform float * uniform h; uniform Tex alb, nao, aux; };
struct Mat { uniform float rough, metal, spec, pat, pscale, bump, emis, alpha; };
struct Inst { uniform float m[12]; uniform float inv[12]; uniform int model; uniform unsigned int32 tint; uniform float emis, seed; uniform int flags; uniform float snow, burn, pad; };
struct Vol { uniform float g[12]; uniform float sigma, r, gg, b, emis, phase, det, fade; uniform int nx, ny, nz, id; uniform float bx0, by0, bz0, bx1, by1, bz1, dist, seed, ftop, drift, topf, fh, warp, flick; uniform unsigned int32 * uniform vox; };
struct Light { uniform float x, y, z, rad, r, g, b, pad; };
struct Seg { uniform float ax, az, bx, bz, s0, s1; uniform int stroke; uniform float pad; };
struct Stroke { uniform float r, g, b, a, w, len, head, headw, rev0, rev1, soft, style, glow, taper, pad0, pad1; };
struct World {
    uniform RTCScene sS, sD; uniform int nPatch; uniform Patch * uniform patch;
    uniform Inst * uniform instS; uniform Inst * uniform instD;
    uniform int * uniform idx; uniform unsigned int32 * uniform nrm; uniform unsigned int32 * uniform col; uniform float * uniform pos;
    uniform int * uniform triOfs; uniform int * uniform solid; uniform Mat * uniform mat; // solid: 透ける円盤（プロペラ）より前にある三角形の数
    uniform Tex wave, noiseT, detail[6]; uniform unsigned int8 * uniform n3; uniform int n3s; uniform unsigned int16 * uniform bn; uniform int p0, p1; // 使う地形の範囲
    uniform float * uniform seaG; uniform float * uniform seaT[2]; uniform int seaN[2]; uniform int seaLv[2]; uniform int seaO[24]; uniform float seaL[2]; // 海面: 格子の原点、傾きと白波の表（縮小列つき）
};
struct Atmo { // 大気の表
    uniform float haze, hazeH, fog, fogH, fogY, fogG, sunI, groundAlb, rayl; uniform int direct; uniform float fogC[3]; uniform float fogNoise, fogScale, fogT;
    uniform float * uniform T; uniform float * uniform MS; uniform float * uniform sky; uniform int skyW, skyH;
    uniform float * uniform fro; uniform int fw, fh, fd; uniform float froMax; uniform float sh[12];
};
struct Frame {
    uniform int w, h, spp, aoN, frame, nLight, nDecSeg, dgn; 
    uniform float cp0[3], cr0[3], cu0[3], cf0[3], cp1[3], cr1[3], cu1[3], cf1[3]; // 位置・右・上・前（シャッター開始と終了）
    uniform float tanY, aspect, lens, focus, sun[3], sunC[3], sunR, aoDist, exposure, time, snow, wet, ice, waveAmp, waveScale, windx, windz, night;
    uniform float waterC[3], cloudShadow, cloudCov, cloudH0, cloudH1, cloudScale, cloudTx, cloudTz, cloudDen, cloudDet;
    uniform float smx[3], smy[3], smc[6], smS[2]; uniform int smN; uniform float * uniform smTau; uniform float * uniform smDep; // 煙の影の地図
    uniform float dgx, dgz, dgs; uniform int * uniform dgo; uniform int * uniform dgi; uniform Seg * uniform seg; uniform Stroke * uniform stroke; // 矢印・前線
    uniform float terrA, tr1, tg1, tb1, tr2, tg2, tb2, terX, terZ, terInv; uniform int terN; uniform float * uniform terr; // 支配地域
    uniform Light * uniform light; uniform float shell[8]; uniform float season, relief, desat, tilt, wb[3]; uniform float clearW, wattex, seaHs, oilA, globe, pad2; uniform float floorY; uniform float floorC[3];
    uniform Atmo at;
};
struct Buf { uniform float * uniform dir; uniform float * uniform amb; uniform float * uniform ao; uniform float * uniform dep; uniform float * uniform nrm; uniform float * uniform refl; uniform float * uniform vol; uniform float * uniform tmp; };

// ---------------------------------------------------------------- テクスチャ
INL float4 unpk(unsigned int32 p) { float4 r = {(float)(int)(p & 255), (float)(int)((p >> 8) & 255), (float)(int)((p >> 16) & 255), (float)(int)(p >> 24)}; return r * (1.f / 255.f); }
INL float4 texS(uniform const Tex &t, float u, float v, float lod) { // u,v = レベル0のテクセル座標
    int L = clamp((int)(lod + .5f), 0, t.nlev - 1); float s = 1.f / (float)(1 << L);
    int w = max(t.w >> L, 1), h = max(t.h >> L, 1); u = u * s - .5f; v = v * s - .5f;
    float fu = floor(u), fv = floor(v); int i = (int)fu, j = (int)fv; float a = u - fu, b = v - fv; int i1 = i + 1, j1 = j + 1;
    if (t.wrap) { i = i % w; i = i < 0 ? i + w : i; i1 = i1 % w; i1 = i1 < 0 ? i1 + w : i1; j = j % h; j = j < 0 ? j + h : j; j1 = j1 % h; j1 = j1 < 0 ? j1 + h : j1; }
    else { i = clamp(i, 0, w-1); i1 = clamp(i1, 0, w-1); j = clamp(j, 0, h-1); j1 = clamp(j1, 0, h-1); }
    #pragma ignore warning(perf)
    int o = t.ofs[L];
    #pragma ignore warning(perf)
    float4 p = unpk(t.px[o + j*w + i]);
    #pragma ignore warning(perf)
    float4 q = unpk(t.px[o + j*w + i1]);
    #pragma ignore warning(perf)
    float4 r = unpk(t.px[o + j1*w + i]);
    #pragma ignore warning(perf)
    float4 z = unpk(t.px[o + j1*w + i1]);
    return (p * (1-a) + q * a) * (1-b) + (r * (1-a) + z * a) * b;
}
INL float n3s(uniform const World * uniform W, float x, float y, float z) { // 3次元ノイズ（タイル）
    uniform int n = W->n3s; uniform int m = n - 1; float fx = floor(x), fy = floor(y), fz = floor(z); int i = (int)fx & m, j = (int)fy & m, k = (int)fz & m; float a = x-fx, b = y-fy, c = z-fz; int i1 = (i+1)&m, j1 = (j+1)&m, k1 = (k+1)&m;
    #pragma ignore warning(perf)
    #define NF(I,J,K) (float)((int)W->n3[((K)*n+(J))*n+(I)])
    float r = lerp(lerp(lerp(NF(i,j,k), NF(i1,j,k), a), lerp(NF(i,j1,k), NF(i1,j1,k), a), b), lerp(lerp(NF(i,j,k1), NF(i1,j,k1), a), lerp(NF(i,j1,k1), NF(i1,j1,k1), a), b), c);
    return r * (1.f/255.f); }

// ---------------------------------------------------------------- 大気（Hillaire 2020 に準じた単散乱＋多重散乱の近似）
#define RP 6371000.f
#define RT 6471000.f
static const uniform float3 bR = {5.802e-6f, 13.558e-6f, 33.1e-6f};
static const uniform float3 bO = {0.650e-6f, 1.881e-6f, 0.085e-6f};
INL void medium(uniform const Atmo &A, float h, float3 &scaR, float &scaM, float &scaF, float3 &ext) {
    float dR = exp(-h * (1.f/8000.f)), dM = exp(-h / A.hazeH), dO = max(0.f, 1.f - abs(h - 25000.f) * (1.f/15000.f));
    scaR = bR * (dR * A.rayl); scaM = 3.996e-6f * A.haze * dM; scaF = A.fog > 0 ? A.fog * exp(-max(h - A.fogY, 0.f) / A.fogH) : 0.f;
    ext = scaR + splat(scaM * 1.11f + scaF) + bO * (dO * A.rayl); }
INL float raySph(float r, float mu, uniform float R) { float d = r*r*(mu*mu - 1.f) + R*R; return d < 0 ? -1.f : -r*mu + sqrt(d); } // 外側へ抜ける距離
INL float raySphIn(float r, float mu, uniform float R) { float d = r*r*(mu*mu - 1.f) + R*R; return d < 0 ? -1.f : -r*mu - sqrt(d); }
INL float3 lutT(uniform const Atmo &A, float h, float mu) {
    float u = sqrt(sat(h * (1.f/100000.f))) * 63.f, m = sat((mu + .25f) / 1.25f); float v = sqrt(m) * 255.f; int i = min((int)u, 62), j = min((int)v, 254); float a = u - i, b = v - j;
    float3 r; for (uniform int c = 0; c < 3; c++) { 
        #pragma ignore warning(perf)
        r[c] = lerp(lerp(A.T[(i*256+j)*3+c], A.T[(i*256+j+1)*3+c], b), lerp(A.T[((i+1)*256+j)*3+c], A.T[((i+1)*256+j+1)*3+c], b), a); } return r; }
INL float3 lutMS(uniform const Atmo &A, float h, float mu) {
    float u = sat(h * (1.f/100000.f)) * 31.f, v = sat(mu * .5f + .5f) * 31.f; int i = min((int)u, 30), j = min((int)v, 30); float a = u - i, b = v - j; float3 r;
    for (uniform int c = 0; c < 3; c++) { 
        #pragma ignore warning(perf)
        r[c] = lerp(lerp(A.MS[(i*32+j)*3+c], A.MS[(i*32+j+1)*3+c], b), lerp(A.MS[((i+1)*32+j)*3+c], A.MS[((i+1)*32+j+1)*3+c], b), a); } return r; }
INL float phM(float c, uniform float g) { uniform float k = 3.f/(8.f*PI)*(1-g*g)/(2+g*g); float d = 1 + g*g - 2*g*c; return k * (1 + c*c) / (d * sqrt(d)); }
INL float phHG(float c, float g) { float d = 1 + g*g - 2*g*c; return (1-g*g) / (4*PI*d*sqrt(d)); }
export void kAtmoT(uniform Atmo * uniform A) { // 透過率の表
    foreach (i = 0 ... 64, j = 0 ... 256) { float h = (i/63.f)*(i/63.f)*100000.f, m = (j/255.f)*(j/255.f); float mu = m*1.25f - .25f, r = RP + h; float L = raySph(r, mu, RT); float3 od = splat(0.f);
        for (uniform int k = 0; k < 40; k++) { float t = L*(k+.5f)/40.f; float hh = sqrt(r*r + t*t + 2*r*mu*t) - RP; float3 sR, e; float sM, sF; medium(*A, max(hh, 0.f), sR, sM, sF, e); sF = A->fog > 0 ? A->fog*exp(-max(max(hh,0.f)-A->fogY,0.f)/A->fogH)*.85f : 0.f; od = od + (e - splat(sF)) * (L/40.f); }
        for (uniform int c = 0; c < 3; c++) A->T[(i*256+j)*3+c] = exp(-od[c]); } }
export void kAtmoMS(uniform Atmo * uniform A) { // 多重散乱の表
    foreach (i = 0 ... 32, j = 0 ... 32) { float h = i/31.f*100000.f + 10.f, muS = j/31.f*2 - 1; float r0 = RP + h; float3 L2 = splat(0.f), F = splat(0.f); float3 sd = v3(sqrt(max(0.f, 1-muS*muS)), muS, 0);
        for (uniform int a = 0; a < 8; a++) for (uniform int b = 0; b < 8; b++) { uniform float ct = 1 - 2*(a+.5f)/8; uniform float st = sqrt(1-ct*ct), ph = 2*PI*(b+.5f)/8; uniform float3 d = {st*cos(ph), ct, st*sin(ph)};
            float gr = raySphIn(r0, ct, RP), tp = raySph(r0, ct, RT); bool hit = gr > 0; float L = hit ? gr : tp; float3 T = splat(1.f);
            for (uniform int k = 0; k < 20; k++) { float t = L*(k+.5f)/20.f; float3 p = v3(d.x*t, r0 + d.y*t, d.z*t); float r = len(p); float hh = r - RP; float3 sR, e; float sM, sF; medium(*A, max(hh,0.f), sR, sM, sF, e); e = e - splat(sF); float mu = dot(p, sd)/r; 
                float3 sT = vexp(e * (-L/20.f)); float vis = raySphIn(r, mu, RP) > 0 ? 0.f : 1.f; float3 sc = sR + splat(sM); float3 S = lutT(*A, max(hh,0.f), mu) * sc * (vis/(4*PI)); float3 q = v3((1-sT.x)/max(e.x,1e-12f), (1-sT.y)/max(e.y,1e-12f), (1-sT.z)/max(e.z,1e-12f)); L2 = L2 + T * S * q; F = F + T * sc * q * (1.f/(4*PI)); T = T * sT; }
            if (hit) { float3 p = v3(d.x*L, r0 + d.y*L, d.z*L); float mu = dot(p, sd)/len(p); if (mu > 0) L2 = L2 + T * lutT(*A, 0.f, mu) * (mu * A->groundAlb / PI); } }
        L2 = L2 * (1.f/64.f); F = F * (4*PI/64.f); for (uniform int c = 0; c < 3; c++) A->MS[(i*32+j)*3+c] = L2[c] / max(1e-4f, 1 - F[c]) / (1.f); } }
INL float froT(uniform const Atmo &A, float k, float t0, float t1) { float x = k; return t0 + (t1 - t0) * x*x*x; }
INL void rayRange(uniform const Atmo &A, float3 o, float3 d, float &t0, float &t1) { // 奥行きの区切りは画素によらず同じ長さにする（地平線の継ぎ目を防ぐ）
    float3 p = v3(o.x, o.y + RP, o.z); float r = len(p); float mu = dot(p, d)/r; t0 = 0; if (r > RT) { float q = raySphIn(r, mu, RT); t0 = q > 0 && mu < 0 ? q : -r*mu; t0 = max(t0, 0.f); } t1 = t0 + 900000.f; }
// 1方向の散乱を積分し、区切りごとに保存
INL float3 sunShadowSmoke(uniform const Frame * uniform F, float3 P);
INL void atmMarch(uniform const World * uniform W, uniform const Frame * uniform F, uniform const Atmo &A, float3 o, float3 d, uniform int N, uniform bool store, int base, float3 &Lo, float3 &To) {
    float t0, t1; rayRange(A, o, d, t0, t1); uniform float3 S = {F->sun[0], F->sun[1], F->sun[2]}; float c = dot(d, S); float pR = 3.f/(16*PI)*(1+c*c), pM = phM(c, .8f), pF = lerp(phHG(c, A.fogG), .25f/PI, .5f); float3 L = splat(0.f), T = splat(1.f); float tp = t0;
    for (uniform int k = 1; k <= N; k++) { float tn = froT(A, (float)k/N, t0, t1); float dt = tn - tp; float t = tp + dt*.45f; float3 q = o + d*t; float3 p = v3(q.x, q.y + RP, q.z); float r = len(p); float h = max(r - RP, 0.f), mu = dot(p, S)/r; float3 sR, e; float sM, sF; medium(A, h, sR, sM, sF, e);
        if (A.fog > 0 && A.fogNoise > 0 && store) { float n = n3s(W, (q.x + A.fogT)*A.fogScale, q.y*A.fogScale*2.5f, q.z*A.fogScale) * .65f + n3s(W, (q.x + A.fogT*1.7f)*A.fogScale*2.7f + 31, q.y*A.fogScale*5.f, q.z*A.fogScale*2.7f) * .35f; float m = lerp(1.f, sat((n - .38f) * 4.f) * 1.7f, A.fogNoise * (t < 60000.f ? 1.f : 0.f)); e = e + splat(sF*(m - 1)); sF = sF * m; }
        float vis = raySphIn(r, mu, RP) > 0 ? 0.f : 1.f; float3 Ts = lutT(A, h, mu) * vis; if (r < RP - 400.f || r > RT) { e = splat(0.f); sR = splat(0.f); sM = 0; sF = 0; } if (store && t < 60000.f) Ts = Ts * sunShadowSmoke(F, q); float3 ms = lutMS(A, h, mu); uniform float3 fc = {A.fogC[0], A.fogC[1], A.fogC[2]};
        float3 src = Ts * (sR*pR + splat(sM*pM) + fc*(sF*pF)) + ms * (sR + splat(sM) + fc*(sF*.9f)); float3 sT = vexp(e * (-dt)); float3 I = v3((1-sT.x)/max(e.x,1e-12f), (1-sT.y)/max(e.y,1e-12f), (1-sT.z)/max(e.z,1e-12f)); L = L + T * src * I * A.sunI; T = T * sT; tp = tn;
        if (store) { int b = base + (k-1)*6; for (uniform int z = 0; z < 3; z++) { 
            #pragma ignore warning(perf)
            A.fro[b+z] = L[z];
            #pragma ignore warning(perf)
            A.fro[b+3+z] = T[z]; } } }
    Lo = L; To = T; }
INL float3 camDir(uniform const Frame * uniform F, float px, float py, float tm) { float sx = (2*px/F->w - 1)*F->tanY*F->aspect, sy = (1 - 2*py/F->h)*F->tanY; float3 a, b, c; for (uniform int i = 0; i < 3; i++) { a[i] = lerp(F->cr0[i], F->cr1[i], tm); b[i] = lerp(F->cu0[i], F->cu1[i], tm); c[i] = lerp(F->cf0[i], F->cf1[i], tm); } return c + a*sx + b*sy; }
export void kFroxel(uniform const World * uniform W, uniform const Frame * uniform F, uniform int y0, uniform int y1) { uniform const Atmo &A = F->at;
    foreach (j = y0 ... y1, i = 0 ... A.fw) { float3 d = norm(camDir(F, (i)*(float)F->w/(A.fw-1), (j)*(float)F->h/(A.fh-1), .5f)); float3 o = v3(lerp(F->cp0[0],F->cp1[0],.5f), lerp(F->cp0[1],F->cp1[1],.5f), lerp(F->cp0[2],F->cp1[2],.5f)); float3 L, T; atmMarch(W, F, A, o, d, A.fd, true, (j*A.fw+i)*A.fd*6, L, T); } }
export void kSky(uniform const World * uniform W, uniform const Frame * uniform F, uniform float cy) { uniform const Atmo &A = F->at; // 緯度経度の空（反射・環境光用）
    foreach (j = 0 ... A.skyH, i = 0 ... A.skyW) { float v = (j+.5f)/A.skyH; float el = (v*2-1); el = el*abs(el)*PI*.5f; float az = (i+.5f)/A.skyW*2*PI - PI; float3 d = v3(cos(el)*sin(az), sin(el), cos(el)*cos(az)); float3 L, T; float3 o = v3(0, max(cy, 5.f), 0); atmMarch(W, F, A, o, d, 32, false, 0, L, T); 
        #pragma ignore warning(perf)
        for (uniform int c = 0; c < 3; c++) A.sky[(j*A.skyW+i)*3+c] = L[c]; } }
INL float3 skyL(uniform const Atmo &A, float3 d) { float el = asin(clamp(d.y, -1.f, 1.f)) * (2/PI); el = (el >= 0 ? sqrt(el) : -sqrt(-el)) * .5f + .5f; float az = (atan2(d.x, d.z) + PI) / (2*PI); float u = az*A.skyW - .5f, v = clamp(el*A.skyH - .5f, 0.f, A.skyH - 1.001f); float fu = floor(u); int i = (int)fu, j = (int)v; float a = u - fu, b = v - j; i = i < 0 ? i + A.skyW : i; int i1 = i + 1 >= A.skyW ? 0 : i + 1; i = min(i, A.skyW-1); float3 r;
    for (uniform int c = 0; c < 3; c++) { 
        #pragma ignore warning(perf)
        r[c] = lerp(lerp(A.sky[(j*A.skyW+i)*3+c], A.sky[(j*A.skyW+i1)*3+c], a), lerp(A.sky[((j+1)*A.skyW+i)*3+c], A.sky[((j+1)*A.skyW+i1)*3+c], a), b); } return r; }
// 高いところから見下ろすとき: 地面までの道のりを画素ごとに直接積分する（区切りの表では輪のような縞が出るため）
INL void aerDirect(uniform const Frame * uniform F, float3 o, float3 d, float t, float3 &L, float3 &T) { uniform const Atmo &A = F->at; uniform float3 S = {F->sun[0], F->sun[1], F->sun[2]}; L = splat(0.f); T = splat(1.f); float3 p0 = v3(o.x, o.y + RP, o.z); float r0 = len(p0); float mu0 = dot(p0, d)/r0; float a = 0; if (r0 > RT) a = raySphIn(r0, mu0, RT); if (a < 0 || (r0 > RT && mu0 > 0)) return; float b = min(t, raySph(r0, mu0, RT)); if (b <= a) return;
    float c = dot(d, S); float pR = 3.f/(16*PI)*(1+c*c), pM = phM(c, .8f); uniform int N = 28; float dt = (b-a)/N;
    for (uniform int k = 0; k < N; k++) { float q = a + (k+.5f)*dt; float3 p = p0 + d*q; float r = len(p); float h = max(r - RP, 0.f), mu = dot(p, S)/r; float3 sR, e; float sM, sF; medium(A, h, sR, sM, sF, e); e = e - splat(sF); float vis = sat((mu + sqrt(max(0.f, 1 - (RP/r)*(RP/r))))*60.f + .5f); float3 Ts = lutT(A, h, mu)*vis; float3 ms = lutMS(A, h, mu); float3 src = Ts*(sR*pR + splat(sM*pM)) + ms*(sR + splat(sM)); float3 sT = vexp(e*(-dt)); float3 I = v3((1-sT.x)/max(e.x,1e-12f), (1-sT.y)/max(e.y,1e-12f), (1-sT.z)/max(e.z,1e-12f)); L = L + T*src*I*A.sunI; T = T*sT; } }
INL void aerial(uniform const Frame * uniform F, float3 o, float3 d, float px, float py, float t, float3 &L, float3 &T) { uniform const Atmo &A = F->at; if (A.direct) { aerDirect(F, o, d, t, L, T); return; } float t0, t1; rayRange(A, o, d, t0, t1);
    float k = pow(sat((t - t0) / (t1 - t0)), 1.f/3.f) * A.fd; float x = clamp(px*(A.fw-1)/F->w, 0.f, A.fw-1.001f), y = clamp(py*(A.fh-1)/F->h, 0.f, A.fh-1.001f); int i = (int)x, j = (int)y; float a = x-i, b = y-j; k = clamp(k, 0.f, A.fd - .001f); int s = (int)k; float c = k - s; float w0 = s == 0 ? 0.f : 1.f; int s0 = max(s-1, 0);
    for (uniform int q = 0; q < 6; q++) { float acc0 = 0, acc1 = 0; for (uniform int jj = 0; jj < 2; jj++) for (uniform int ii = 0; ii < 2; ii++) { int bs = ((j+jj)*A.fw+i+ii)*A.fd*6; float w = (ii ? a : 1-a)*(jj ? b : 1-b); 
            #pragma ignore warning(perf)
            acc0 += w*A.fro[bs + s0*6 + q];
            #pragma ignore warning(perf)
            acc1 += w*A.fro[bs + s*6 + q]; }
        if (s == 0) acc0 = q < 3 ? 0.f : 1.f; float r = lerp(acc0, acc1, c); if (q < 3) L[q] = r; else T[q-3] = r; } }
export void kAerialTest() {}
export uniform float kSH(uniform Atmo * uniform A) { // 空の明るさを4係数にまとめる（地面からの照り返しを含む）
    uniform float s[12]; for (uniform int i = 0; i < 12; i++) s[i] = 0; uniform float tot = 0;
    for (uniform int j = 0; j < A->skyH; j++) { uniform float v = (j+.5f)/A->skyH; uniform float e = v*2-1; uniform float el = e*abs(e)*PI*.5f; uniform float dw = cos(el)*abs(e)*PI/A->skyH*2*2*PI/A->skyW; 
        for (uniform int i = 0; i < A->skyW; i++) { uniform float az = (i+.5f)/A->skyW*2*PI-PI; uniform float d[4] = {1, cos(el)*sin(az), sin(el), cos(el)*cos(az)}; if (el < 0) continue; for (uniform int c = 0; c < 3; c++) { uniform float L = A->sky[(j*A->skyW+i)*3+c]; for (uniform int k = 0; k < 4; k++) s[k*3+c] += L*d[k]*dw; } tot += dw; } }
    for (uniform int i = 0; i < 12; i++) A->sh[i] = s[i]; return tot; }
INL float3 ambient(uniform const Frame * uniform F, float3 N) { uniform const Atmo &A = F->at; float3 r; for (uniform int c = 0; c < 3; c++) { float e = A.sh[c]*.25f + .5f*(A.sh[3+c]*N.x + A.sh[6+c]*N.y + A.sh[9+c]*N.z); float g = (A.sh[c]*.5f + F->sunC[c]*max(F->sun[1], 0.f)) * .16f * (.5f - .5f*N.y); r[c] = max(e, 0.02f*A.sh[c]) + g; } return r; }

// ---------------------------------------------------------------- 影
INL float cloudShade(uniform const World * uniform W, uniform const Frame * uniform F, float3 P) { if (F->cloudShadow <= 0) return 1; float t = (F->cloudH0 - P.y) / max(F->sun[1], .08f); float x = P.x + F->sun[0]*t + F->cloudTx, z = P.z + F->sun[2]*t + F->cloudTz; float4 n = texS(W->noiseT, x*F->cloudScale, z*F->cloudScale, 1.f); return 1 - F->cloudShadow * sstep(1-F->cloudCov, 1-F->cloudCov+.22f, n.x); }
INL float smTauAt(uniform const Frame * uniform F, float3 P, uniform int c, float &e) { float3 q = v3(P.x-F->smc[c*3], P.y-F->smc[c*3+1], P.z-F->smc[c*3+2]); uniform float S = F->smS[c]; float u = (q.x*F->smx[0]+q.y*F->smx[1]+q.z*F->smx[2])*S + F->smN*.5f, v = (q.x*F->smy[0]+q.y*F->smy[1]+q.z*F->smy[2])*S + F->smN*.5f; float dp = q.x*F->sun[0]+q.y*F->sun[1]+q.z*F->sun[2]; uniform int n = F->smN; e = sat((min(min(u, v), n-max(u, v)) - 3)*(1/36.f)); float r = 0; if (e > 0) { int o = c*n*n + ((int)v)*n + (int)u; float a = u-(int)u, b = v-(int)v; 
        #pragma ignore warning(perf)
        r = lerp(lerp(F->smTau[o], F->smTau[o+1], a), lerp(F->smTau[o+n], F->smTau[o+n+1], a), b);
        #pragma ignore warning(perf)
        float z = max(max(F->smDep[o], F->smDep[o+1]), max(F->smDep[o+n], F->smDep[o+n+1])); r *= sstep(150.f, -50.f, dp - z); } return r; }
INL float3 sunShadowSmoke(uniform const Frame * uniform F, float3 P) { if (F->smN == 0) return splat(1.f); float e1, e0 = 0; float t = smTauAt(F, P, 1, e1); if (e1 < 1) t = lerp(smTauAt(F, P, 0, e0), t, e1); return v3(exp(-t), exp(-t*1.03f), exp(-t*1.08f)); }
INL bool occl(uniform const World * uniform W, float3 o, float3 d, float tf, float tm, bool act) { bool r = false; if (act) { RTCRay ray; ray.org_x = o.x; ray.org_y = o.y; ray.org_z = o.z; ray.tnear = 0; ray.dir_x = d.x; ray.dir_y = d.y; ray.dir_z = d.z; ray.time = tm; ray.tfar = tf; ray.mask = 1; ray.id = 0; ray.flags = 0; uniform RTCOccludedArguments a; rtcInitOccludedArguments(&a); rtcOccludedV(W->sS, &ray, &a); if (ray.tfar >= 0) rtcOccludedV(W->sD, &ray, &a); r = ray.tfar < 0; } return r; }
struct Hit { float t; int kind, patch, inst, prim; float u, v; float3 Ng; }; // kind 0=空 1=地形 2=静的 3=動的
INL void trace(uniform const World * uniform W, float3 o, float3 d, float tn, float tm, uniform bool coh, unsigned int mask, Hit &H) {
    RTCRayHit r; r.ray.org_x = o.x; r.ray.org_y = o.y; r.ray.org_z = o.z; r.ray.tnear = tn; r.ray.dir_x = d.x; r.ray.dir_y = d.y; r.ray.dir_z = d.z; r.ray.time = tm; r.ray.tfar = 1e8f; r.ray.mask = mask; r.ray.id = 0; r.ray.flags = 0; r.hit.geomID = -1; r.hit.instID[0] = -1; r.hit.primID = -1;
    uniform RTCIntersectArguments a; rtcInitIntersectArguments(&a); a.flags = coh ? RTC_RAY_QUERY_FLAG_COHERENT : RTC_RAY_QUERY_FLAG_INCOHERENT; rtcIntersectV(W->sS, &r, &a); H.kind = 0; H.t = 1e8f;
    if (r.hit.geomID != -1) { H.t = r.ray.tfar; H.kind = r.hit.instID[0] == 0 ? 1 : 2; H.patch = r.hit.geomID; H.inst = r.hit.instID[0]; H.prim = r.hit.primID; H.u = r.hit.u; H.v = r.hit.v; H.Ng = v3(r.hit.Ng_x, r.hit.Ng_y, r.hit.Ng_z); }
    r.hit.geomID = -1; r.hit.instID[0] = -1; rtcIntersectV(W->sD, &r, &a);
    if (r.hit.geomID != -1) { H.t = r.ray.tfar; H.kind = r.hit.instID[0] == -1 ? 4 : 3; H.patch = r.hit.geomID; H.inst = r.hit.instID[0]; H.prim = r.hit.primID; H.u = r.hit.u; H.v = r.hit.v; H.Ng = v3(r.hit.Ng_x, r.hit.Ng_y, r.hit.Ng_z); } }

// ---------------------------------------------------------------- 表面の質感
struct Surf { float3 N, alb, emit, wc; float rough, spec, metal, sky, water, alpha, ice, foam, slx, slz, oil, hgt; };
INL void bump(uniform const World * uniform W, float x, float z, float scale, float amp, float fp, float3 &N, float &val) { // ノイズの傾きを法線に足す
    float w = sat(1.5f - fp / scale); if (w > 0) { float e = .12f; float a = fbm(x/scale, z/scale, 3), b = fbm(x/scale + e, z/scale, 3), c = fbm(x/scale, z/scale + e, 3); N = norm(N + v3((a-b)/e*amp*w, 0, (a-c)/e*amp*w)); val = lerp(.5f, a*1.14f, w); } else val = .5f; }
struct VStroke { float r, g, b, a, w, len, head, headw, rev0, rev1, soft, style, glow, taper; };
struct VSeg { float ax, az, bx, bz, s0, s1; };
struct VMat { float rough, metal, spec, pat, pscale, emis, alpha; };
INL void loadStroke(uniform const Frame * uniform F, int c, VStroke &S) { float a[14]; uniform const float * uniform p = (uniform const float * uniform)F->stroke; for (uniform int z = 0; z < 14; z++) { 
        #pragma ignore warning(perf)
        a[z] = p[c*16+z]; } S.r = a[0]; S.g = a[1]; S.b = a[2]; S.a = a[3]; S.w = a[4]; S.len = a[5]; S.head = a[6]; S.headw = a[7]; S.rev0 = a[8]; S.rev1 = a[9]; S.soft = a[10]; S.style = a[11]; S.glow = a[12]; S.taper = a[13]; }
struct WSurf { float foam, slx, slz, oil, aer; }; // 水面だけの効果
INL void wakeFx(uniform const Frame * uniform F, const VStroke &S, float3 P, float bd, float dtip, float dst, float ex, float ez, float tx, float tz, WSurf &ws) {
    float n1 = fbm(P.x*.23f, P.z*.23f, 4)*1.07f, n2 = fbm(P.x*.045f + 11, P.z*.045f - 7, 3)*1.14f; float n3 = 1 - 2*abs(fbm(P.x*.62f + 3.1f + n1*1.6f, P.z*.62f + 8.7f, 3)*1.14f - .5f); float A = S.a;
    if (S.style < 3.5f) { float db = dtip, L = S.head, w = S.w; if (db > 0 && dst > 0) { float beh = db - L; float at = sat(dst/(L*.4f + 1)); float ir = rsqrt(ex*ex + ez*ez + 1e-4f); float nx = ex*ir, nz = ez*ir; // 船の航跡: 船首から db、船尾から beh
            float hw = w*sqrt(sat(db/(L*.42f)))*(db > L*.8f ? lerp(1.f, .72f, sat((db-L*.8f)/(L*.2f))) : 1.f); float f = 0;
            if (beh < 0) f = exp(-max(bd - hw, 0.f)/(1.0f + .028f*db)) * (.55f + .45f*exp(-db/(L*.25f))) * S.glow;
            else { float ww = w*.92f + pow(beh, .72f)*.16f; float core = sat((ww - bd)/(ww*.45f) + .1f); float k1 = exp(-beh/(L*.07f + 2.f)); float k2 = exp(-beh/max(S.taper, 1.f)); float br = sat((n2 - .36f)*3.4f); f = core*(k1*.92f + (1-k1)*k2*(.16f + .50f*br)); ws.aer = max(ws.aer, core*(.25f + .75f*k2)*exp(-beh/(S.taper*2.2f + 1.f))*(.58f + .55f*n2)*A*at*.80f); /* 泡をふくんで明るく見える水 */ float edge = exp(-(bd-ww)*(bd-ww)/(2 + .02f*beh))*exp(-beh/(S.taper*1.5f)); f = max(f, edge*(.30f + .42f*n1)); }
            float q = bd - w*.55f - .315f*db; float wd = 1.0f + .026f*db; float arm = exp(-q*q/(wd*wd))*exp(-db/(L*.85f))*sat(db/(L*.05f)); f = max(f, arm*.72f*S.glow); f = f*A*at; float old = sat(beh/(L*.9f + S.taper*.35f)); ws.foam = max(ws.foam, sat((f*1.62f - (1-n1)*.62f - (1-n3)*(.30f + .75f*old))*1.7f)*sat(f*3)*(.93f - .26f*old));
            float lam = max(S.w*1.15f, 5.f); float amp = .20f*S.glow*A*at*exp(-db/(L*3.4f))*sat(db/(L*.1f)); float en = exp(-abs(q)/(lam*1.6f)); float wv = amp*sin(q*6.2832f/lam)*en; ws.slx += (nx*.95f - tx*.30f)*wv; ws.slz += (nz*.95f - tz*.30f)*wv;
            if (bd < w + .34f*db) { float tv = .075f*S.glow*A*at*sin(beh*6.2832f/(lam*2.1f))*exp(-abs(beh)/(L*2.2f))*(beh > 0 ? 1.f : 0.f); ws.slx += tx*tv; ws.slz += tz*tv; } } }
    else if (S.style < 4.5f) { if (dtip > 0 && dst > 0) { float age = dtip/max(S.taper, 1.f); float w = S.w*(.6f + 1.2f*sat(age)); float f = sat((w - bd)/(w*.85f))*exp(-age*1.4f)*A; ws.foam = max(ws.foam, sat((f*1.45f - (1-n1)*.45f - (1-n3)*.55f)*1.5f)*.80f); } } // 魚雷の泡の筋
    else if (S.style < 5.5f) { float w = S.w*(.70f + .62f*n2); float k = sat((w - bd)/(S.soft + .02f*S.w)*.5f + .5f)*A*(dtip > -S.w && dst > -S.w ? 1.f : 0.f); ws.oil = max(ws.oil, k*(.55f + .45f*sat(n1*1.8f - .2f))); } // 油の広がり
    else { float w = S.w*(.80f + .40f*n2); float ring = exp(-(bd - w*.86f)*(bd - w*.86f)/(w*w*.022f + 1)); float k = sat((w - bd)/(w*.25f)); ws.foam = max(ws.foam, sat((max(ring, k*S.glow)*A*1.7f - (1-n1)*.55f - (1-n3)*.55f)*1.7f)*.92f); } } // 着弾・着水の輪
INL void decals(uniform const Frame * uniform F, float3 P, float3 &alb, float3 &emit, uniform bool land, WSurf &ws) { ws.foam = 0; ws.slx = 0; ws.slz = 0; ws.oil = 0; ws.aer = 0;
    if (land && F->terrA > 0) { float u = (P.x - F->terX)*F->terInv, v = (P.z - F->terZ)*F->terInv; uniform int n = F->terN; if (u > 0 && v > 0 && u < n-1.01f && v < n-1.01f) { int i = (int)u, j = (int)v; float a = u-i, b = v-j; 
            #pragma ignore warning(perf)
            float s = lerp(lerp(F->terr[j*n+i], F->terr[j*n+i+1], a), lerp(F->terr[(j+1)*n+i], F->terr[(j+1)*n+i+1], a), b); // 符号つき距離（単位: セル）
            float edge = exp(-abs(s)*.09f); float in1 = sat(s + .5f); float3 c1 = v3(F->tr1, F->tg1, F->tb1), c2 = v3(F->tr2, F->tg2, F->tb2); float3 c = lerp(c2, c1, in1); float k = F->terrA * (.36f + .50f*edge) * sat(min(min(u, v), min(n-1-u, n-1-v))*.035f); alb = lerp(alb, c*(lum(alb)*2.8f + .18f), k); } }
    if (F->nDecSeg > 0) { float u = (P.x - F->dgx)*F->dgs, v = (P.z - F->dgz)*F->dgs; uniform int n = F->dgn; if (u >= 0 && v >= 0 && u < n && v < n) { int c = (int)v*n + (int)u; 
        #pragma ignore warning(perf)
        int a0 = F->dgo[c], a1 = F->dgo[c+1]; int cur = -1; float bd = 1e9f, bs = 0, bex = 0, bez = 0, btx = 1, btz = 0; 
        for (int k = a0; k <= a1; k++) { int si = -1; int st = -2; 
            if (k < a1) { 
                #pragma ignore warning(perf)
                si = F->dgi[k];
                #pragma ignore warning(perf)
                st = F->seg[si].stroke; }
            if (st != cur) { if (cur >= 0) { 
                    VStroke S; loadStroke(F, cur, S); float s = bs; float dtip = S.rev1*S.len - s, dst = s - S.rev0*S.len; if (S.style > 2.5f) { if (!land) wakeFx(F, S, P, bd, dtip, dst, bex, bez, btx, btz, ws); } else { float w = S.w * (S.taper > 0 ? lerp(1-S.taper, 1.f, sat(s/max(S.len, 1.f))) : 1.f); float al;
                    if (S.head > 0) { float hw = S.headw * sat(dtip / S.head); w = dtip < S.head ? hw : w; }
                    float e = max(S.soft, .02f*S.w); al = sat((w - bd)/e + .5f) * (dtip > 0 ? 1.f : 0.f) * sat(dst/e + .5f);
                    if (S.style > .5f && S.style < 1.5f) al *= sat((abs(frac(s/(S.w*9)) - .5f) - .18f)*S.w*9/e + .5f); // 破線
                    float shade = 1; if (S.style > 1.5f && S.style < 2.5f) { float f = frac((s + bd*.9f)/(S.w*5) - F->time*.5f); shade = .82f + .36f*sstep(.35f,.5f,f)*(1-sstep(.85f,1.f,f)); } // 流れる模様
                    float rim = sat((bd - (w - e*2.2f - S.w*.10f))/e); float3 col = v3(S.r, S.g, S.b); 
                    float ds = sat((w*1.12f - bd)/(S.w*.5f + e)) * (dtip > -S.w*.5f ? 1.f : 0.f); alb = alb * (1 - .45f*ds*S.a*(1-al)); // 縁の影
                    if (S.glow > 0) { float gd = max(bd - S.w, 0.f); if (dtip < 0) gd = sqrt(bd*bd + dtip*dtip); if (S.head > 0) { float hl = S.head, hq = S.headw; float il = rsqrt(hl*hl + hq*hq); float dl = max((bd*hl - dtip*hq)*il, 0.f); float dc = sqrt(max(bd-hq, 0.f)*max(bd-hq, 0.f) + max(dtip-hl, 0.f)*max(dtip-hl, 0.f)); float dh = dtip < 0 ? gd : (dtip < hl ? min(dl, max(dc, bd < hq ? 0.f : dc)) : dc); if (dtip >= 0 && dtip < hl) dh = dl; float ds2 = sqrt(max(bd-S.w, 0.f)*max(bd-S.w, 0.f) + max(hl-dtip, 0.f)*max(hl-dtip, 0.f)); gd = dtip < 0 ? gd : min(dh, ds2); } emit = emit + col * (S.glow * S.a * exp(-gd/(S.w*1.3f)) * sat(dst/(S.w*.9f) + 1.f)); } // 光のにじみ: 矢印の外形からの距離で、なめらかに弱める
                    float A = al*S.a; alb = lerp(alb, col*(shade*(rim > 0 ? lerp(1.f, 1.5f, rim) : 1.f)), A); emit = lerp(emit, emit + col*(.10f*shade), A); } }
                cur = st; bd = 1e9f; }
            if (si >= 0) { 
                float ga[6]; uniform const float * uniform gp = (uniform const float * uniform)F->seg; for (uniform int z = 0; z < 6; z++) { 
                    #pragma ignore warning(perf)
                    ga[z] = gp[si*8+z]; } VSeg g; g.ax = ga[0]; g.az = ga[1]; g.bx = ga[2]; g.bz = ga[3]; g.s0 = ga[4]; g.s1 = ga[5]; float dx = g.bx-g.ax, dz = g.bz-g.az; float l2 = max(dx*dx+dz*dz, 1e-6f); float t = sat(((P.x-g.ax)*dx + (P.z-g.az)*dz)/l2); float ex = P.x-g.ax-dx*t, ez = P.z-g.az-dz*t; float dd = sqrt(ex*ex+ez*ez); if (dd < bd) { bd = dd; bs = lerp(g.s0, g.s1, t); bex = ex; bez = ez; float il = rsqrt(l2); btx = dx*il; btz = dz*il; } } } } } }
INL float shellC(uniform const World * uniform W, uniform const Frame * uniform F, float x, float z) { // 高空から見た雲の濃さ
    if (F->globe > 0) { float rr = sqrt(x*x+z*z); float q = min(rr*(1.f/RP), .99999f); if (rr > .982f*RP) return 0; float sc = rr > 1000.f ? RP*asin(q)/rr : 1.f; x *= sc; z *= sc; } uniform float k = 1.f/F->shell[1]; float a = (fbm(x*k*.35f+3, z*k*.35f+7, 3)-.44f)*2.6f, b = (fbm(x*k*.35f+19, z*k*.35f-5, 3)-.44f)*2.6f; float u = x*k + a, v = z*k*1.25f + b; float n = fbm(u, v, 6)*1.05f, m = fbm(u*5.3f+9, v*5.3f, 4)*1.07f; float dx = x-F->shell[2], dz = z-F->shell[3]; float r = sqrt(dx*dx+dz*dz); float ms = sstep(F->shell[4], F->shell[5], r); return sat((n*.78f + m*.24f - (1.02f - F->shell[0]*.5f - ms*.17f))*4.2f)*sat(ms*1.2f + F->shell[6]); }
INL void shadeTerrain(uniform const World * uniform W, uniform const Frame * uniform F, uniform int pi, float3 P, float3 V, float fp, Surf &S) {
    uniform const Patch &p = W->patch[pi]; float4 a = texS(p.alb, (P.x-p.ax0)*p.ainv, (P.z-p.az0)*p.ainv, log2(max(fp*p.ainv, 1.f))); float3 alb = v3(a.x*a.x, a.y*a.y, a.z*a.z);
    float4 n = texS(p.nao, (P.x-p.x0)*p.inv+.5f, (P.z-p.z0)*p.inv+.5f, log2(max(fp*p.inv, 1.f))); float nx = n.x*2-1.00392f, nz = n.y*2-1.00392f; float3 N = v3(nx, sqrt(max(.02f, 1-nx*nx-nz*nz)), nz); if (F->relief != 1) N = norm(v3(N.x*F->relief, N.y, N.z*F->relief)); if (F->globe > 0) N = norm(v3(N.x + P.x*(1.f/RP), max(N.y*(P.y + RP)*(1.f/RP), .02f), N.z + P.z*(1.f/RP))); float water = n.w; float urban = a.w; float4 ax = {0,0,0,0}; if (p.hasAux) ax = texS(p.aux, (P.x-p.ax0)*p.ainv, (P.z-p.az0)*p.ainv, log2(max(fp*p.ainv, 1.f))); // 焼け・道・砲弾孔・踏み荒らし
    S.foam = 0; S.slx = 0; S.slz = 0; S.oil = 0; S.hgt = 0; float3 wcol = F->wattex > 0 ? alb : v3(F->waterC[0], F->waterC[1], F->waterC[2]); S.wc = wcol; S.sky = n.z; S.emit = splat(0.f); S.rough = .9f; S.spec = .03f; S.metal = 0; S.alpha = 1; S.water = 0; S.ice = 0;
    float shore = water + (vnoise(P.x*.05f, P.z*.05f)-.5f)*.35f*sat(1.f - fp*.03f)*(water > .05f && water < .95f ? 1.f : 0.f);
    if (shore > .5f && F->ice < .999f) { S.water = 1; }
    float3 N0 = N; float v1 = .5f, v2 = .5f; if (fp < 60.f) { bump(W, P.x, P.z, 23.f, .16f, fp, N, v1); bump(W, P.x+77, P.z-31, 2.7f, .22f, fp, N, v2); }
    alb = alb * (.72f + .36f*v1 + .20f*v2); if (fp < 1.5f) { float v3a, v4a; bump(W, P.x-13, P.z+57, .61f, .20f, fp, N, v3a); bump(W, P.x+5, P.z+9, .13f, .14f, fp, N, v4a); alb = alb * (.70f + .34f*v3a + .26f*v4a); }
    if (ax.z > .02f && fp < 12.f) { // 砲弾孔: 大きさの違う3段、密度にむら、縁は不ぞろい
        float cl = fbm(P.x*.012f + 41, P.z*.012f - 17, 3)*1.14f; float pz = ax.z*sat((cl-.30f)*2.6f);
        for (uniform int o = 0; o < 3; o++) { uniform float cs = o == 0 ? 41.f : o == 1 ? 19.f : 8.5f; uniform float pk = o == 0 ? .34f : o == 1 ? .42f : .46f; float cx = floor(P.x/cs), cz = floor(P.z/cs); if (fp < cs*.5f) for (uniform int j = -1; j <= 1; j++) for (uniform int i = -1; i <= 1; i++) { int ix = (int)cx+i, iz = (int)cz+j; float h = hash2(ix*3+o*977, iz*7); if (h < pz*pk) { float qx = (ix+.2f+.6f*hash2(ix, iz+99))*cs, qz = (iz+.2f+.6f*hash2(ix+55, iz))*cs, R = cs*(.13f+.17f*hash2(ix+7, iz+3)); float dx = P.x-qx, dz = P.z-qz; float r = sqrt(dx*dx+dz*dz)/R*(.84f + .34f*vnoise(P.x*(3.2f/R)+h*50, P.z*(3.2f/R))); if (r < 2.6f) { float sl = r < 1 ? -r*1.05f : .50f*exp(-(r-1)*3.6f); N = norm(N - v3(dx/R/max(r,.01f)*sl*.8f, 0, dz/R/max(r,.01f)*sl*.8f)); float ej = sat(1.25f - r*.48f)*(.55f + .6f*vnoise(P.x*1.7f, P.z*1.7f)); alb = lerp(alb, r < 1 ? v3(.078f,.066f,.054f) : v3(.150f,.126f,.098f), sat(ej)*.85f); S.sky *= r < 1 ? lerp(.42f, 1.f, r*r) : 1.f; } } } } }
    if (ax.x > .03f && fp < 6.f) { float g = fbm(P.x*.9f, P.z*.9f, 3)*1.14f, g2 = hash2((int)floor(P.x*2.2f), (int)floor(P.z*2.2f)); alb = alb*(1 - .35f*ax.x*(g-.3f)) + splat(.045f*ax.x*(g2 > .93f ? 1.f : 0.f)); } // 焼け跡の細かいごみ
    if (ax.y > .08f && fp < 5.f) { float g = fbm(P.x*.55f+7, P.z*.55f, 4)*1.07f; alb = alb*(.86f + .28f*g); } // 通りのむら
    if (F->snow > 0) { float nn = fbm(P.x*.013f, P.z*.013f, 4)*1.07f; float drift = fbm(P.x*.11f+9, P.z*.05f, 3)*1.14f; float cov = sat((F->snow*1.35f - (1-N0.y)*3.2f - (nn-.5f)*.55f*(1.3f-F->snow) - ax.w*.55f - ax.x*.32f - ax.y*.42f) * 3.f); N = norm(lerp(N, N0, .72f*cov)); float dirty = sat(ax.w*.8f + ax.x*.35f); float3 sc = lerp(v3(.86f,.88f,.91f), v3(.52f,.50f,.47f), dirty*.8f) * (.94f + .07f*drift); alb = lerp(alb, sc * lerp(1.f, .72f + .45f*lum(alb)/.16f*.6f, .25f), cov); S.rough = lerp(S.rough, .75f, cov); S.water = shore > .5f && F->ice < .999f ? 1.f : 0.f; }
    if (shore > .5f && F->ice > 0) { float ic = fbm(P.x*.006f+3, P.z*.006f, 5)*1.03f; float k = sat((F->ice*1.25f - ic)*9.f); float qx = P.x*.83f + P.z*.56f, qz = P.z*.83f - P.x*.56f; float dr = fbm(qx*.011f+7, qz*.034f, 5)*1.03f, dr2 = fbm(qx*.10f, qz*.35f+3, 4)*1.07f; float bare = sat((dr*.72f + dr2*.28f - .545f)*7.f); float n1 = abs(fbm(P.x*.0105f+31, P.z*.0105f+5, 5)*1.03f-.5f), n2 = abs(fbm(P.x*.041f, P.z*.041f+9, 4)*1.07f-.5f); float ridge = sat(1 - n1*max(1.f/max(fp*.045f, .035f), 6.f)), crk = sat(1 - n2*max(1.f/max(fp*.10f, .022f), 6.f))*bare; float rk = vnoise(P.x*.55f, P.z*.55f)*.6f + vnoise(P.x*1.7f+3, P.z*1.7f)*.4f; ridge *= sat(rk*2.6f - .55f)*sat(1.3f-fp*.05f);
        float3 snw = v3(.83f,.86f,.90f)*(.93f + .10f*dr2), iceC = lerp(v3(.36f,.46f,.53f), v3(.50f,.58f,.64f), dr2); alb = lerp(snw, iceC, bare*.80f); alb = lerp(alb, v3(.20f,.28f,.34f), crk*.7f); alb = lerp(alb, v3(.80f,.85f,.89f), ridge*.6f); N = v3(0,1,0); float bv; if (fp < 30.f) { bump(W, qx*.34f+11, qz+3, 5.3f, .105f*(1-bare*.7f), fp, N, bv); bump(W, qx*.4f, qz, 1.3f, .085f*(1-bare*.7f), fp, N, bv); } if (fp < 8.f) { bump(W, P.x*1.3f, P.z*1.3f, 1.9f, .8f*ridge, fp, N, bv); } S.rough = lerp(.78f, .26f, bare*.8f); S.spec = .04f; S.water = k > hash2((int)(P.x*3), (int)(P.z*3)) ? 0.f : 1.f; S.ice = 1; }
    WSurf ws; if (S.water == 0) decals(F, P, alb, S.emit, true, ws); else { float3 al2 = splat(.10f); float3 e2 = splat(0.f); decals(F, P, al2, e2, false, ws); S.emit = e2; S.foam = ws.foam; S.wc = lerp(S.wc, v3(.15f, .33f, .34f) + S.wc, sat(ws.aer)); S.slx = ws.slx; S.slz = ws.slz; S.oil = ws.oil; if (F->wattex > 0 && urban > .02f) { float sw = fbm(P.x*.021f + F->time*.10f, P.z*.021f - F->time*.07f, 5)*1.03f; float s2 = fp < 30.f ? fbm(P.x*.13f - F->time*.23f, P.z*.13f + F->time*.16f, 4)*1.07f : .5f; S.foam = max(S.foam, sat((urban*1.45f - (1 - sw*.6f - s2*.4f)*1.15f)*3.2f)); } float k = sat(abs(al2.x-.10f)*12 + abs(al2.y-.10f)*12 + abs(al2.z-.10f)*12); S.alpha = 1 - .75f*k; alb = al2; }
    S.N = N; S.alb = alb; }
INL float3 groundAlb(uniform const World * uniform W, float x, float z, float fp) { float3 r = v3(.13f,.11f,.075f); bool todo = true; for (uniform int i = W->p1-1; i >= W->p0; i--) { uniform const Patch &p = W->patch[i]; bool ins = x > p.x0 + p.dx && z > p.z0 + p.dx && x < p.x0 + p.dx*(p.nx-2) && z < p.z0 + p.dx*(p.nz-2); if (todo && ins) { float4 a = texS(p.alb, (x-p.ax0)*p.ainv, (z-p.az0)*p.ainv, log2(max(fp*p.ainv, 1.f))); r = v3(a.x*a.x, a.y*a.y, a.z*a.z); todo = false; } if (none(todo)) break; } return r; }
INL float3 octDec(unsigned int32 p) { float x = (float)((int)(p & 65535)) * (2.f/65535.f) - 1, y = (float)((int)(p >> 16)) * (2.f/65535.f) - 1; float z = 1 - abs(x) - abs(y); if (z < 0) { float ox = x; x = (1-abs(y))*(ox >= 0 ? 1.f : -1.f); y = (1-abs(ox))*(y >= 0 ? 1.f : -1.f); } return norm(v3(x, y, z)); }
INL void shadeInst(uniform const World * uniform W, uniform const Frame * uniform F, uniform const Inst * uniform IA, const Hit &H, float3 P, float3 V, float fp, Surf &S) {
    #pragma ignore warning(perf)
    int md = IA[H.inst].model;
    #pragma ignore warning(perf)
    int tr = W->triOfs[md] + H.prim; if (H.patch == 1) {
        #pragma ignore warning(perf)
        tr += W->solid[md]; }
    #pragma ignore warning(perf)
    int i0 = W->idx[tr*4], i1 = W->idx[tr*4+1], i2 = W->idx[tr*4+2], mt = W->idx[tr*4+3]; float b0 = 1-H.u-H.v; float M[12], Q[12]; for (uniform int k = 0; k < 12; k++) { 
        #pragma ignore warning(perf)
        M[k] = IA[H.inst].m[k];
        #pragma ignore warning(perf)
        Q[k] = IA[H.inst].inv[k]; }
    #pragma ignore warning(perf)
    float3 n = octDec(W->nrm[i0])*b0 + octDec(W->nrm[i1])*H.u + octDec(W->nrm[i2])*H.v;
    #pragma ignore warning(perf)
    float4 c = unpk(W->col[i0])*b0 + unpk(W->col[i1])*H.u + unpk(W->col[i2])*H.v;
    float3 on = norm(n); float3 N = norm(v3(M[0]*on.x+M[1]*on.y+M[2]*on.z, M[4]*on.x+M[5]*on.y+M[6]*on.z, M[8]*on.x+M[9]*on.y+M[10]*on.z)); float3 Ng = norm(v3(M[0]*H.Ng.x+M[1]*H.Ng.y+M[2]*H.Ng.z, M[4]*H.Ng.x+M[5]*H.Ng.y+M[6]*H.Ng.z, M[8]*H.Ng.x+M[9]*H.Ng.y+M[10]*H.Ng.z)); if (dot(Ng, V) < 0) Ng = -Ng; if (dot(N, Ng) < 0) N = -N; if (dot(N, V) < 0.02f) N = norm(N + V*(0.03f - dot(N, V)));
    float3 q = v3(Q[0]*P.x+Q[1]*P.y+Q[2]*P.z+Q[3], Q[4]*P.x+Q[5]*P.y+Q[6]*P.z+Q[7], Q[8]*P.x+Q[9]*P.y+Q[10]*P.z+Q[11]);
    #pragma ignore warning(perf)
    unsigned int32 ti = IA[H.inst].tint;
    #pragma ignore warning(perf)
    float emi = IA[H.inst].emis;
    #pragma ignore warning(perf)
    float sd = IA[H.inst].seed;
    #pragma ignore warning(perf)
    float isn = IA[H.inst].snow;
    #pragma ignore warning(perf)
    float brn = IA[H.inst].burn; float4 tc = unpk(ti); float3 alb = v3(c.x*c.x, c.y*c.y, c.z*c.z) * v3(tc.x*tc.x, tc.y*tc.y, tc.z*tc.z) * (4.f); 
    VMat m; { float ma[8]; uniform const float * uniform mp = (uniform const float * uniform)W->mat; for (uniform int z = 0; z < 8; z++) { 
        #pragma ignore warning(perf)
        ma[z] = mp[mt*8+z]; } m.rough = ma[0]; m.metal = ma[1]; m.spec = ma[2]; m.pat = ma[3]; m.pscale = ma[4]; m.emis = ma[6]; m.alpha = ma[7]; } S.rough = m.rough; S.spec = m.spec; S.metal = m.metal; S.emit = alb*(m.emis*emi); S.sky = F->aoN > 0 ? .45f + .55f*c.w : c.w; S.water = 0; S.alpha = m.alpha; S.ice = 0; S.foam = 0; S.slx = 0; S.slz = 0; S.oil = 0; S.hgt = 0; S.wc = splat(0.f);
    float s = m.pscale; int pt = (int)m.pat; float vis = sat(1.6f - fp/max(s, .01f)*1.2f);
    if (pt > 0) { float3 an = v3(abs(on.x), abs(on.y), abs(on.z)); float hu, hv; if (an.y > an.x && an.y > an.z) { hu = q.x; hv = q.z; } else if (an.x > an.z) { hu = q.z; hv = q.y; } else { hu = q.x; hv = q.y; }
        float gr = fbm(hu*.35f/s*.5f + sd*31, hv*.35f/s*.5f + sd*17, 3)*1.14f; // 汚れ
        if (pt == 1) { float r = hv/s*2.f; float rw = floor(r); float cu = hu/s + .5f*(rw - 2*floor(rw*.5f)); float fx = frac(cu), fy = frac(r); float mor = 1 - sat(min(min(fx, 1-fx)*s, min(fy, 1-fy)*s*.5f)*160.f); float id = hash2((int)floor(cu), (int)rw); alb = alb * lerp(1.f, lerp(.82f + .36f*id, 1.25f, mor), vis); alb = alb * (.62f + .72f*gr); } // れんが
        else if (pt == 2) { float st = fbm(hu*1.2f/s, hv*.12f/s + sd*9, 3)*1.14f; alb = alb * (.66f + .42f*gr + .26f*st); } // しっくい・コンクリート
        else if (pt == 3) { float fx = frac(hu/s), fy = frac(hv/(s*.62f)); float ln = sat(1 - min(min(fx,1-fx)*s, min(fy,1-fy)*s*.62f)/max(.012f*s, fp*.5f)); float id = hash2((int)floor(hu/s), (int)floor(hv/(s*.62f))); alb = alb * (1 - .28f*ln*vis) * (.93f + .14f*id*vis) * (.86f + .28f*gr); S.rough = sat(S.rough*(.85f + .4f*gr)); } // 外板
        else if (pt == 4) { float fx = frac(hu/s); float id = hash2((int)floor(hu/s), (int)floor(hv/(s*18)+hash2((int)floor(hu/s), 5)*7)); float ln = sat(1 - min(fx,1-fx)*s/max(.05f*s, fp*.5f)); alb = alb * lerp(1.f, .78f + .44f*id, vis) * (1 - .45f*ln*vis) * (.8f + .4f*gr); } // 板張り
        else if (pt == 5) { float w = sin(hu/s*2*PI); N = norm(N + v3(M[0]*w, M[4]*w, M[8]*w)*(.22f*vis*(an.y > .3f ? 1.f : .4f))); alb = alb * (.6f + .8f*gr); } // 波板
        else if (pt == 6) { alb = alb * (.72f + .56f*gr); } // むら
        else if (pt == 9) { float g2 = fbm(q.x*1.9f + sd*5, q.z*1.9f + q.y*2.3f, 4)*1.07f; float ds = sat((1.25f - q.y)*.62f + (g2 - .5f)*1.3f + (an.y > .75f && on.y > 0 ? .16f : 0.f)); alb = alb * (.80f + .40f*gr) * (.90f + .20f*g2); alb = lerp(alb, v3(.205f, .172f, .125f), ds*.72f*(1 - .6f*sat(F->snow*2))); alb = alb * (1 - .30f*sat((g2 - .62f)*6.f)*vis); S.rough = lerp(S.rough, .92f, ds); } // 車両の塗装: 下ほど土ぼこり、ところどころ汚れ
        else if (pt == 10) { float3 ob = norm(q - v3(0, 1.6f + .30f*q.y, 0)); float3 w = norm(v3(M[0]*ob.x+M[1]*ob.y+M[2]*ob.z, M[4]*ob.x+M[5]*ob.y+M[6]*ob.z, M[8]*ob.x+M[9]*ob.y+M[10]*ob.z)); N = norm(N*.45f + w*.8f + v3(0,.15f,0)); alb = alb*(.86f + .28f*gr); } // 葉: 丸い茂みとして照らす
        else if (pt == 8) { float3 g = groundAlb(W, P.x, P.z, 4.f); float gl = max(lum(g), .02f); float al = lum(alb); alb = lerp(g, splat(gl)*(alb*(1.f/max(al, .01f))), .22f) * clamp(al*(1.f/.205f), .35f, 1.7f) * 1.02f; N = norm(N*.35f + v3(0, 1, 0)); S.sky = .55f + .45f*c.w; } // 草: 地面の色になじませ、上向きの面として照らす
        else if (pt == 7) { int a = (int)floor(hu/s + q.y*.7f), b = (int)floor(hv/s*1.7f + q.y*.9f); float i1 = hash2(a, b), i2 = hash2(a+71, b-13), i3 = hash2(a-37, b+59); alb = alb * lerp(1.f, .45f + 1.05f*i1*i1 + .25f*i2, vis) * (.72f + .5f*gr); float3 rb = v3(1.22f, .93f, .80f); alb = lerp(alb, alb*rb, sat(i2*2-1)*vis); N = norm(N + v3(i1-.5f, (i3-.5f)*.5f, i2-.5f)*(1.1f*vis)); } } // むら
    if (brn > 0) { float g = fbm(q.x*.16f + sd*11, q.y*.22f + q.z*.16f, 4)*1.07f; float k = sat((brn*1.5f - g)*2.4f); alb = lerp(alb, v3(.022f,.020f,.019f), k*.86f); }
    float sn = F->snow*isn; if (sn > 0) { float g = fbm(P.x*.7f, P.z*.7f, 3)*1.14f; float k = sat((sn*1.4f*(N.y*1.6f - .75f) - g*.35f)*4.f); alb = lerp(alb, v3(.80f,.83f,.88f), k); S.rough = lerp(S.rough, .8f, k); S.metal *= 1-k; }
    S.N = N; S.alb = alb; }

// ---------------------------------------------------------------- 光
INL float ggx(float nh, float a) { float a2 = a*a; float d = nh*nh*(a2-1)+1; return a2/(PI*d*d); }
INL float3 sunSpec(uniform const Frame * uniform F, float3 N, float3 V, float3 L, float a, float3 f0) { float3 h = norm(V+L); float nh = max(dot(N,h),0.f), nv = max(dot(N,V),.03f), nl = max(dot(N,L),0.f), vh = max(dot(V,h),0.f); float k = a*.5f; float g = 1.f/((nv*(1-k)+k)*(nl*(1-k)+k)*4); float fr = pow(1-vh, 5.f); return (f0 + (splat(1.f)-f0)*fr) * (ggx(nh, a)*g*nl); }
INL float3 lightsAt(uniform const World * uniform W, uniform const Frame * uniform F, float3 P, float3 N, float rnd, float tm, bool act) { float3 r = splat(0.f); if (act && F->nLight > 0) { float sum = 0, best = -1; float3 bl = splat(0.f), bc = splat(0.f); float bw = 0; for (uniform int i = 0; i < F->nLight; i++) { uniform const Light &q = F->light[i]; float3 l = v3(q.x-P.x, q.y-P.y, q.z-P.z); float d2 = dot(l,l)+q.rad*q.rad*.25f; float nl = max(dot(N, l)*rsqrt(d2), 0.f)*.9f+.1f*sat(l.y*rsqrt(d2)); float w = (q.r+q.g+q.b)*nl/d2; if (w > 1e-7f) { sum += w; if (rnd*sum <= w || bw == 0) { bl = l; bc = v3(q.r,q.g,q.b)*(nl/d2); bw = w; } rnd = frac(rnd*sum/w*7.13f + .37f); } }
        if (sum > 1e-7f && bw > 0) { float dd = len(bl); bool o = occl(W, P + N*(.05f+dd*1e-4f), bl*(1/dd), dd*.93f, tm, sum > 1e-5f); if (!o) r = bc*(sum/bw); } } return r; }
INL float3 waterN(uniform const World * uniform W, uniform const Frame * uniform F, float3 P, float fp, float &rough) { uniform float t = F->time; float3 n = v3(0,1,0); float var = 0; uniform float sc[4] = {1.f, .29f, .083f, .021f}; uniform float am[4] = {.55f, .8f, .9f, .7f}; for (uniform int i = 0; i < 4; i++) { uniform float L = 7.f*F->waveScale/sc[i]; uniform float sp = sqrt(1.56f*L)*.35f; float u = (P.x*(i&1 ? .8f : 1.f) + P.z*(i&1 ? .6f : 0.f) - F->windx*sp*t)/L*W->wave.w, v = (P.z*(i&1 ? .8f : 1.f) - P.x*(i&1 ? .6f : 0.f) - F->windz*sp*t)/L*W->wave.h; float lod = log2(max(fp/L*W->wave.w, 1.f)); float4 q = texS(W->wave, u, v, lod); uniform float A = am[i]*F->waveAmp; n.x += (q.x*2-1.0039f)*A; n.z += (q.y*2-1.0039f)*A; var += (q.z*q.z)*A*A; } rough = clamp(sqrt(sqrt(2*var)), .06f, .75f); return norm(n); }
INL float4 seaS(uniform const World * uniform W, uniform int q, float x, float z, float fp) { uniform int n = W->seaN[q]; uniform float s = n/W->seaL[q]; float lod = clamp(log2(max(fp*s, 1.f)), 0.f, W->seaLv[q]-1.01f); int L0 = (int)lod; float fl = lod - L0; float4 o = {0,0,0,0}; uniform const float * uniform T = W->seaT[q];
    for (uniform int e = 0; e < 2; e++) { int L = L0 + e; int m = n >> L; float sc = s/(float)(1 << L); float u = x*sc - .5f, v = z*sc - .5f; float fu = floor(u), fv = floor(v); int i = (int)fu, j = (int)fv; float a = u - fu, b = v - fv; int msk = m - 1; int i0 = i & msk, i1 = (i+1) & msk, j0 = j & msk, j1 = (j+1) & msk;
        #pragma ignore warning(perf)
        int of = W->seaO[q*12 + L]; float w = e == 0 ? 1 - fl : fl;
        for (uniform int c = 0; c < 4; c++) { 
            #pragma ignore warning(perf)
            float p00 = T[(of + j0*m + i0)*4 + c];
            #pragma ignore warning(perf)
            float p10 = T[(of + j0*m + i1)*4 + c];
            #pragma ignore warning(perf)
            float p01 = T[(of + j1*m + i0)*4 + c];
            #pragma ignore warning(perf)
            float p11 = T[(of + j1*m + i1)*4 + c]; o[c] += w*lerp(lerp(p00, p10, a), lerp(p01, p11, a), b); } } return o; }
INL void shadeSea(uniform const World * uniform W, uniform const Frame * uniform F, const Hit &H, float3 P, float fp, Surf &S) {
    int g = H.prim*4;
    #pragma ignore warning(perf)
    float gx = W->seaG[g];
    #pragma ignore warning(perf)
    float gz = W->seaG[g+1];
    #pragma ignore warning(perf)
    float gs = W->seaG[g+2]; float qx = gx + H.u*8*gs, qz = gz + H.v*8*gs; float4 a = seaS(W, 0, qx, qz, fp), b = seaS(W, 1, qx, qz, fp); float sx = a.x + b.x, sz = a.y + b.y; float var = max(a.w - a.x*a.x - a.y*a.y, 0.f) + max(b.w - b.x*b.x - b.y*b.y, 0.f);
    { float4 c = seaS(W, 1, qx*5.3f + qz*2.1f, qz*5.3f - qx*2.1f, fp*5.7f); uniform float k = .55f; sx += c.x*k; sz += c.y*k; var += max(c.w - c.x*c.x - c.y*c.y, 0.f)*k*k + .0009f; }
    S.water = 1; S.alpha = 1; S.ice = 0; S.metal = 0; S.spec = .02f; S.sky = 1; S.emit = splat(0.f); S.alb = splat(.1f); S.wc = v3(F->waterC[0], F->waterC[1], F->waterC[2]); if (F->wattex > 0 && W->p1 > W->p0) S.wc = groundAlb(W, P.x, P.z, fp); S.hgt = P.y + (P.x*P.x + P.z*P.z)*(.5f/RP) - (W->p1 > W->p0 ? F->seaHs*.9f : 0.f);
    float fo = a.z*.9f + b.z*.25f; if (fo > .01f) { float n1 = fbm(qx*.55f, qz*.55f, 5)*1.03f, n2 = fp < 1.f ? fbm(qx*3.1f + 7, qz*3.1f, 4)*1.07f : .5f; float n = n1*.62f + n2*.38f; fo = sat((fo*1.55f - (1 - n)*1.02f)*2.6f); }
    WSurf ws; float3 al2 = splat(.1f), e2 = splat(0.f); decals(F, P, al2, e2, false, ws); sx -= ws.slx; sz -= ws.slz; S.slx = 0; S.slz = 0; S.oil = ws.oil; S.wc = lerp(S.wc, v3(.15f, .33f, .34f) + S.wc, sat(ws.aer)); S.foam = max(fo, ws.foam); S.N = norm(v3(-sx, 1, -sz)); S.rough = clamp(sqrt(sqrt(2*var)), .05f, .75f); }
INL float3 shadeSimple(uniform const World * uniform W, uniform const Frame * uniform F, float3 o, float3 d, const Hit &H, float fp0) { // 反射先の簡易な色
    float3 r = splat(0.f); if (H.kind == 0) r = skyL(F->at, d); else { float3 P = o + d*H.t; Surf S; S.alb = splat(.1f); S.N = v3(0,1,0); S.sky = 1; S.emit = splat(0.f); S.water = 0; S.foam = 0; float fp = fp0*H.t; if (H.kind == 1) { foreach_unique (pi in H.patch) shadeTerrain(W, F, pi, P, -d, fp, S); } else if (H.kind == 2) shadeInst(W, F, W->instS, H, P, -d, fp, S); else if (H.kind == 3) shadeInst(W, F, W->instD, H, P, -d, fp, S); else S.water = 1;
        float3 L = v3(F->sun[0],F->sun[1],F->sun[2]); float nl = max(dot(S.N, L), 0.f); float3 sc = v3(F->sunC[0],F->sunC[1],F->sunC[2]); r = S.alb*(1/PI)*(sc*(nl*.85f) + ambient(F, S.N)*S.sky*.8f) + S.emit; if (S.water > 0) r = skyL(F->at, v3(d.x, abs(d.y)+.02f, d.z))*.6f; float ex = exp(-H.t/60000.f); r = lerp(skyL(F->at, norm(v3(d.x, .02f, d.z))), r, ex); } return r; }

// 間接光を1本ぶん集める: 空なら空の色、物や地面に当たればそこに届いた光の色
INL float3 gather(uniform const World * uniform W, uniform const Frame * uniform F, float3 P, float3 d, uniform float far, float tm) {
    Hit H; trace(W, P, d, 0.f, tm, false, 3, H); float3 r; if (H.kind == 4) { r = v3(F->waterC[0], F->waterC[1], F->waterC[2])*(1/PI)*(v3(F->sunC[0],F->sunC[1],F->sunC[2])*max(F->sun[1], 0.f) + ambient(F, v3(0,1,0))) + skyL(F->at, v3(d.x, max(-d.y, .05f), d.z))*.10f; } else if (H.kind == 0 || H.t > far) { r = skyL(F->at, v3(d.x, max(d.y, .01f), d.z)); r = lerp(r, splat(lum(r)), .30f); } else { float3 q = P + d*H.t; float3 a = splat(.16f), N; float3 em = splat(0.f);
        if (H.kind == 1) { N = v3(0,1,0); foreach_unique (pi in H.patch) { uniform const Patch &p = W->patch[pi]; float4 c = texS(p.alb, (q.x-p.ax0)*p.ainv, (q.z-p.az0)*p.ainv, 0.f); a = v3(c.x*c.x, c.y*c.y, c.z*c.z); float4 n = texS(p.nao, (q.x-p.x0)*p.inv+.5f, (q.z-p.z0)*p.inv+.5f, 0.f); if (n.w > .5f && F->ice < .5f) a = splat(.05f); } a = lerp(a, v3(.74f,.77f,.82f), sat(F->snow*1.15f)); }
        else { uniform const Inst * uniform IA = NULL; float M[12]; int md; unsigned int32 ti; float sn;
            if (H.kind == 2) { IA = W->instS; 
                #pragma ignore warning(perf)
                md = IA[H.inst].model;
                #pragma ignore warning(perf)
                ti = IA[H.inst].tint;
                #pragma ignore warning(perf)
                sn = IA[H.inst].snow; for (uniform int k = 0; k < 12; k++) { 
                    #pragma ignore warning(perf)
                    M[k] = IA[H.inst].m[k]; } }
            else { IA = W->instD; 
                #pragma ignore warning(perf)
                md = IA[H.inst].model;
                #pragma ignore warning(perf)
                ti = IA[H.inst].tint;
                #pragma ignore warning(perf)
                sn = IA[H.inst].snow; for (uniform int k = 0; k < 12; k++) { 
                    #pragma ignore warning(perf)
                    M[k] = IA[H.inst].m[k]; } }
            N = norm(v3(M[0]*H.Ng.x+M[1]*H.Ng.y+M[2]*H.Ng.z, M[4]*H.Ng.x+M[5]*H.Ng.y+M[6]*H.Ng.z, M[8]*H.Ng.x+M[9]*H.Ng.y+M[10]*H.Ng.z)); if (dot(N, d) > 0) N = -N;
            #pragma ignore warning(perf)
            int tr = W->triOfs[md] + H.prim; if (H.patch == 1) {
        #pragma ignore warning(perf)
        tr += W->solid[md]; }
            #pragma ignore warning(perf)
            int i0 = W->idx[tr*4];
            #pragma ignore warning(perf)
            float4 c = unpk(W->col[i0]); float4 tc = unpk(ti); a = v3(c.x*c.x*tc.x*tc.x, c.y*c.y*tc.y*tc.y, c.z*c.z*tc.z*tc.z)*3.2f; a = lerp(a, v3(.74f,.77f,.82f), sat(F->snow*sn*(N.y*2.4f-1.1f))); }
        uniform float3 S = {F->sun[0],F->sun[1],F->sun[2]}, sc = {F->sunC[0],F->sunC[1],F->sunC[2]}; float nl = dot(N, S); bool need = nl > 0 && S.y > -.02f; bool sh = occl(W, q + N*(.02f + H.t*1e-3f), S, 1e6f, tm, need); r = a*(1/PI)*(sc*(need && !sh ? nl : 0.f)*sunShadowSmoke(F, q) + ambient(F, N)*.55f); }
    return r; }

// ---------------------------------------------------------------- 主描画
INL uniform float rad(uniform int b, uniform int i) { uniform float f = 1, r = 0; while (i > 0) { f /= b; r += f*(i%b); i /= b; } return r; }
export void kRender(uniform const World * uniform W, uniform const Frame * uniform F, uniform Buf * uniform B, uniform int x0, uniform int y0, uniform int x1, uniform int y1) {
    uniform int N = F->spp; uniform float inv = 1.f/N; uniform float pix = 2*F->tanY/F->h; uniform float3 sund = {F->sun[0],F->sun[1],F->sun[2]}, sunc = {F->sunC[0],F->sunC[1],F->sunC[2]};
    uniform float3 st = norm(uv3(sund.z + .001f, 0, -sund.x)); uniform float3 sb = {sund.y*st.z - sund.z*st.y, sund.z*st.x - sund.x*st.z, sund.x*st.y - sund.y*st.x};
    foreach_tiled (y = y0 ... y1, x = x0 ... x1) {
        float3 dirS = splat(0.f), ambS = splat(0.f), nS = splat(0.f), rfS = splat(0.f); float3 aoS = splat(0.f); float aoW = 0, dS = 0, rw = 0, dmin = 1e8f; float3 aL = splat(0.f), aT = splat(1.f); float aD = -1e9f; int bi = ((y & 127)*128 + (x & 127))*2; float r0 = frac(W->bn[bi]*(1.f/65536) + F->frame*.61803f), r1 = frac(W->bn[bi+1]*(1.f/65536) + F->frame*.7548777f);
        for (uniform int s = 0; s < N; s++) {
            uniform float h2 = rad(2, s+1), h3 = rad(3, s+1), h5 = rad(5, s+1), h7 = rad(7, s+1), hb = rad(11, s+1); float jx = frac(h2 + r0), jy = frac(h3 + r1); // 画素内の位置
            // 三角形フィルタ
            float fx = jx < .5f ? sqrt(2*jx)-1 : 1-sqrt(2-2*jx), fy = jy < .5f ? sqrt(2*jy)-1 : 1-sqrt(2-2*jy); float px = x + .5f + fx*.75f, py = y + .5f + fy*.75f; float tm = frac((s + r0)*inv);
            float3 o = v3(lerp(F->cp0[0],F->cp1[0],tm), lerp(F->cp0[1],F->cp1[1],tm), lerp(F->cp0[2],F->cp1[2],tm)); float3 d = camDir(F, px, py, tm);
            if (F->lens > 0) { float a = 2*PI*frac(h5 + r1), rr = sqrt(frac(h7 + r0))*F->lens; float lx = rr*cos(a), ly = rr*sin(a); float3 r, u; for (uniform int i = 0; i < 3; i++) { r[i] = lerp(F->cr0[i],F->cr1[i],tm); u[i] = lerp(F->cu0[i],F->cu1[i],tm); } float3 f = o + d*F->focus; o = o + r*lx + u*ly; d = f - o; }
            d = norm(d); Hit H; trace(W, o, d, 0.f, tm, true, 7, H); Surf S; bool act = true; float tn = 0; float vT = 1; float3 vC = splat(0.f); // 回るプロペラは、ざらつかないように重ねて足す
            for (uniform int k = 0; k < 7; k++) { bool again = false; if (act) { if (H.kind > 0) { float3 P = o + d*H.t; float fp = pix*H.t; if (H.kind == 1) { float cs = max(abs(dot(norm(H.Ng), d)), .12f); fp = fp/sqrt(cs); foreach_unique (pi in H.patch) shadeTerrain(W, F, pi, P, -d, fp, S); } else if (H.kind == 2) shadeInst(W, F, W->instS, H, P, -d, fp, S); else if (H.kind == 3) shadeInst(W, F, W->instD, H, P, -d, fp, S); else { float cs = max(abs(d.y), .06f); shadeSea(W, F, H, P, fp/sqrt(cs), S); }
                        if (S.alpha < .5f && S.water == 0 && k < 6) { float a = S.alpha*.62f; vC = vC + S.alb*((1/PI)*vT*a)*(sunc*(.2f + .5f*abs(dot(S.N, sund))) + ambient(F, v3(0,1,0))); vT *= 1 - a; again = true; } else if (k < 2 && S.alpha < 1 && S.water == 0 && frac(((s*5 + 3 + k*3) % N + r1)*inv) > S.alpha) again = true; if (k < 6 && H.kind == 1 && S.water > 0 && F->seaHs > 0 && F->clearW <= 0) again = true; } } act = act && again; if (none(act)) break; if (act) { tn = H.t*1.00001f + .01f; trace(W, o, d, tn, tm, false, 7, H); } }
            float3 col = splat(0.f), am = splat(0.f); float dist = H.t; float3 nn = v3(0,0,0); 
            if (H.kind == 0) { dist = 1e8f; float c = dot(d, sund); if (o.y > 60000.f || true) { float3 TT, LL; float tg = -1; if (F->at.direct) { float3 pp = v3(o.x, o.y+RP, o.z); float rr = len(pp); tg = raySphIn(rr, dot(pp, d)/rr, RP); } aerial(F, o, d, px, py, tg > 0 ? tg : 1e8f, LL, TT); if (tg > 0) { float3 gp = v3(o.x, o.y+RP, o.z) + d*tg; float nl = max(dot(gp, sund)*(1/RP), 0.f); TT = TT*v3(.075f,.080f,.055f)*(nl*F->at.sunI/PI); LL = LL + TT; TT = splat(0.f); } float sd = sstep(cos(F->sunR*1.25f), cos(F->sunR*.85f), c); col = LL + TT*(sd*900.f*F->at.sunI); if (F->night > 0) { float ax = atan2(d.x, d.z)*160, ay = d.y*160; int sx = (int)floor(ax), sy = (int)floor(ay); float h = hash2(sx, sy); if (h > .955f) { float dx = ax - sx - .2f - .6f*hash2(sx+9, sy), dy = ay - sy - .2f - .6f*hash2(sx, sy+5); uniform float iw = 1.f/(160*pix*.85f); float m = (h-.955f)*22.f; col = col + v3(1.f, .97f, .92f)*(F->night*TT.y*.35f*(m*m*m*m + .05f)*exp(-(dx*dx + dy*dy)*iw*iw)); } } } }
            else { float3 P = o + d*H.t; float eps = .004f + H.t*3e-5f; float3 V = -d; float fp = pix*H.t; nn = S.N;
                float3 Ld = norm(sund + st*(F->sunR*1.2f*sqrt(frac(h7+r1))*cos(2*PI*frac(h5+r0))) + sb*(F->sunR*1.2f*sqrt(frac(h7+r1))*sin(2*PI*frac(h5+r0)))); float3 Ng = H.kind == 1 ? v3(0,1,0) : S.N;
                if (S.water > 0) { float rg; float cs = max(abs(d.y), .03f); float3 wn; if (H.kind == 4) { wn = S.N; rg = S.rough; } else { wn = waterN(W, F, P, fp/sqrt(cs), rg); wn = norm(v3(wn.x - S.slx, wn.y, wn.z - S.slz)); if (F->globe > 0) { wn = norm(v3(wn.x*.4f + P.x*(1.f/RP), max((P.y + RP)*(1.f/RP), .02f), wn.z*.4f + P.z*(1.f/RP))); rg = max(rg, .52f); } } float wup = F->globe > 0 ? max(dot(wn, sund), 0.f) : max(sund.y, 0.f); if (S.oil > 0) { wn = norm(lerp(wn, v3(0,1,0), S.oil*.75f)); rg = lerp(rg, .10f, S.oil*.8f); } float3 R = d - wn*(2*dot(d, wn)); if (R.y < .01f) { R.y = .01f + abs(R.y)*.3f; R = norm(R); } float nv = max(dot(V, wn), .02f); float sgw = rg*rg*.707f; float fr = .02f + .98f*pow(1-nv, 5.f*exp(-2.69f*sgw))/(1 + 22.7f*sgw*sqrt(sgw)); fr = min(fr, .9f); Hit Hr; trace(W, P + v3(0,eps+.05f,0), R, 0.f, tm, false, 3, Hr); float3 rc = shadeSimple(W, F, P, R, Hr, pix*1.5f + rg*.15f); { float mm = max(rc.x, max(rc.y, rc.z))*F->exposure; if (mm > 4.f) rc = rc*(4.f/mm); }
                    bool sh = occl(W, P + v3(0,eps+.05f,0), Ld, 1e6f, tm, F->sun[1] > 0); float3 svis = sunShadowSmoke(F, P) * ((sh ? 0.f : 1.f)*cloudShade(W, F, P)); float3 sp = sunSpec(F, wn, V, Ld, rg*rg+.0008f, splat(.02f)) * sunc * svis; if (F->globe > 0) sp = sp*.45f; sp = v3(min(sp.x, 60.f), min(sp.y, 60.f), min(sp.z, 60.f));
                    float3 wc = lerp(S.wc, v3(.016f, .013f, .009f), S.oil*.9f); float3 lit = sunc*svis*wup*.9f + ambient(F, v3(0,1,0)); float3 body = wc*(1/PI)*lit; float a = S.alpha;
                    if (H.kind == 4 && F->seaHs > 0) { float hh = sat(S.hgt/F->seaHs*.9f + .30f); float bk = sat(.35f + .65f*(d.x*sund.x + d.z*sund.z)*rsqrt(max((d.x*d.x+d.z*d.z)*(sund.x*sund.x+sund.z*sund.z), 1e-6f))); float tilt = sat(1 - nv*1.4f)*.6f + .4f; body = body + v3(.6f,3.2f,2.7f)*(lum(wc)*hh*hh*tilt)*(1/PI)*(sunc*svis*(.30f + 1.1f*bk*bk)*.55f + ambient(F, v3(0,1,0))*.45f); }
                    if (F->clearW > 0 && H.kind == 1) { float3 ext = v3(.42f, .15f, .13f)*F->clearW; float c1 = dot(V, wn); float et = 1/1.333f; float kk = max(1 - et*et*(1 - c1*c1), 0.f); float3 Rd = norm(d*et + wn*(et*c1 - sqrt(kk))); Rd.y = min(Rd.y, -.05f); Hit Hb; trace(W, P + v3(0, -.06f, 0) + Rd*.02f, Rd, 0.f, tm, false, 3, Hb); float tf = (F->floorY - P.y)/Rd.y; bool ob = Hb.kind == 3 && Hb.t < tf; float tb = ob ? Hb.t : tf; float3 Q = P + Rd*tb; Surf B2; B2.alb = v3(F->floorC[0], F->floorC[1], F->floorC[2])*(.6f + .8f*fbm(Q.x*.13f, Q.z*.13f, 4)); B2.N = v3(0,1,0); B2.sky = 1; if (ob) shadeInst(W, F, W->instD, Hb, Q, -Rd, max(fp, .02f), B2);
                        float dep = max(P.y - Q.y, 0.f); float cu = Q.x*.31f + F->time*.10f, cv = Q.z*.31f - F->time*.07f; float cz = abs(vnoise(cu + 1.7f*vnoise(cv*1.3f, cu*1.1f + F->time*.3f), cv + 1.3f*vnoise(cu*1.2f + 5, cv - F->time*.25f)) - .5f); float ca = lerp(1.f, .45f + 1.9f*exp(-cz*13.f), sat(dep*.35f)*exp(-dep*.10f)); float3 down = vexp(ext*(-dep/max(sund.y, .35f))); float3 Lb = B2.alb*(1/PI)*(sunc*svis*max(dot(B2.N, sund), .15f)*ca + ambient(F, B2.N)*B2.sky)*down; float3 up = vexp(ext*(-tb)); body = Lb*up + body*v3(1-up.x, 1-up.y, 1-up.z); }
                    col = rc*fr + sp + body*(1-fr); if (S.foam > .003f) { float3 fc = v3(.74f,.77f,.78f)*(1/PI)*(sunc*svis*max(dot(wn, sund), 0.f) + ambient(F, wn)*.9f); float fo = sat(S.foam); col = lerp(col, fc, fo*.92f); fr = fr*(1 - fo); } if (a < 1) { float3 pl = S.alb*(1/PI)*(sunc*svis*wup + ambient(F, v3(0,1,0))); col = lerp(pl, col, a); } col = col + S.emit; col = col + wc*2.f*lightsAt(W, F, P, wn, frac(r0+hb), tm, F->nLight > 0); rfS = rfS + rc*(fr*inv*vT); rw += fr*inv*vT; nn = v3(0,1,0); aoS = aoS + splat(1.f); aoW += 1; }
                else { float nl = dot(S.N, Ld); bool need = nl > 0 && sund.y > -.02f; bool sh = occl(W, P + Ng*eps + S.N*eps, Ld, 1e6f, tm, need); float3 sv = need && !sh ? sunShadowSmoke(F, P)*cloudShade(W, F, P) : splat(0.f);
                    float3 f0 = lerp(splat(S.spec), S.alb, S.metal); float3 kd = S.alb*(1-S.metal); float3 dl = sunc*sv*max(nl, 0.f); col = kd*(1/PI)*dl + sunSpec(F, S.N, V, Ld, S.rough*S.rough, f0)*sunc*sv; am = kd*(1/PI)*ambient(F, S.N)*S.sky;
                    if (any(S.rough < .6f)) { if (S.rough < .6f) { float3 R = d - S.N*(2*dot(d,S.N)); float nv = max(dot(V,S.N),0.f); float3 fr = f0 + (splat(1-S.rough)*.9f)*pow(1-nv, 5.f); float g = 1 - S.rough; am = am + fr*lerp(ambient(F, R)*(1/PI), skyL(F->at, v3(R.x, max(R.y, .02f), R.z)), g*g)*S.sky; } }
                    if (F->nLight > 0) col = col + kd*(1/PI)*lightsAt(W, F, P + S.N*eps, S.N, frac(r0+hb), tm, true); col = col + S.emit;
                    if (s < F->aoN) { float a1 = 2*PI*frac(rad(2, s+7) + r1), a2 = frac(rad(3, s+7) + r0 + .31f*r1); float3 t = norm(cross(S.N, abs(S.N.y) < .9f ? v3(0,1,0) : v3(1,0,0))); float3 b = cross(S.N, t); float rr = sqrt(a2); float3 ad = t*(rr*cos(a1)) + b*(rr*sin(a1)) + S.N*sqrt(max(0.f,1-a2)); float3 g = gather(W, F, P + S.N*(eps*2+.01f), norm(ad), F->aoDist, tm); float3 ea = ambient(F, S.N); aoS = aoS + v3(min(g.x*PI/max(ea.x,1e-6f), 6.f), min(g.y*PI/max(ea.y,1e-6f), 6.f), min(g.z*PI/max(ea.z,1e-6f), 6.f)); aoW += 1; } }
                if (F->shell[0] > 0) { float h1 = 9000.f/max(-d.y, .12f); float3 q = P - d*h1; float c = shellC(W, F, q.x, q.z); uniform float sk = 7000.f/max(F->sun[1], .25f); float cs2 = shellC(W, F, P.x+sund.x*sk, P.z+sund.z*sk); float c3 = shellC(W, F, q.x+sund.x*9000.f, q.z+sund.z*9000.f); col = col*(1-.62f*cs2*(1-c)); am = am*(1-.25f*cs2); float sy = F->globe > 0 ? sat((P.x*sund.x + (P.y + RP)*sund.y + P.z*sund.z)*(1.f/RP)*1.6f + .06f) : max(sund.y, 0.f); float3 cl = (sunc*((F->globe > 0 ? sy : .25f+.75f*sy)*(1.05f-.40f*sat(c3-c*.35f))) + ambient(F, v3(0,1,0))*.8f)*(1.05f/PI); col = lerp(col, cl, c); am = am*(1-c); }
                float3 LL, TT; if (abs(H.t - aD) > .04f*aD) { aerial(F, o, d, px, py, H.t, aL, aT); aD = H.t; } col = col*aT + aL; am = am*aT; if (S.water > 0) { } }
            if (vT < 1) { col = vC + col*vT; am = am*vT; } float m = max(col.x, max(col.y, col.z)); if (m*F->exposure > 24.f) col = col*(24.f/(m*F->exposure)); // 突出した輝点をおさえる
            if (isnan(col.x) || isnan(col.y) || isnan(col.z)) col = splat(0.f); dirS = dirS + col; ambS = ambS + am; nS = nS + nn; dS += 1.f/dist; dmin = min(dmin, dist); }
        int i = y*F->w + x; 
        #pragma ignore warning(perf)
        for (uniform int c = 0; c < 3; c++) { B->dir[i*3+c] = dirS[c]*inv; B->amb[i*3+c] = ambS[c]*inv; B->nrm[i*3+c] = nS[c]*inv; B->refl[i*4+c] = rfS[c]; }
        #pragma ignore warning(perf)
        B->refl[i*4+3] = rw;
        #pragma ignore warning(perf)
        for (uniform int c = 0; c < 3; c++) B->ao[i*3+c] = aoW > 0 ? aoS[c]/aoW : 1.f;
        #pragma ignore warning(perf)
        B->dep[i] = 1.f/max(dS*inv, 1e-8f); } }

// 遮蔽のざらつきを、奥行きと向きを見ながらならす
export void kAO(uniform const Frame * uniform F, uniform Buf * uniform B, uniform float * uniform src, uniform float * uniform dst, uniform int step, uniform int y0, uniform int y1) { uniform int w = F->w, h = F->h; uniform float k[3] = {.375f, .25f, .0625f};
    foreach (y = y0 ... y1, x = 0 ... w) { int i = y*w+x; 
        #pragma ignore warning(perf)
        float d = B->dep[i]; float3 n; for (uniform int c = 0; c < 3; c++) { 
            #pragma ignore warning(perf)
            n[c] = B->nrm[i*3+c]; } float3 s = splat(0.f); float W = 0; for (uniform int j = -2; j <= 2; j++) for (uniform int q = -2; q <= 2; q++) { int xx = clamp(x+q*step, 0, w-1), yy = clamp(y+j*step, 0, h-1); int z = yy*w+xx; 
            #pragma ignore warning(perf)
            float dd = B->dep[z]; float3 m; for (uniform int c = 0; c < 3; c++) { 
                #pragma ignore warning(perf)
                m[c] = B->nrm[z*3+c]; } float wt = k[abs(q)]*k[abs(j)] * exp(-abs(dd-d)/(d*.012f*step+.02f)) * pow(max(dot(n,m), 0.f), 12.f); wt = q == 0 && j == 0 ? k[0]*k[0] : wt; 
            #pragma ignore warning(perf)
            for (uniform int c = 0; c < 3; c++) s[c] += wt*src[z*3+c]; W += wt; } 
        #pragma ignore warning(perf)
        for (uniform int c = 0; c < 3; c++) dst[i*3+c] = s[c]/max(W, 1e-6f); } }

// ---------------------------------------------------------------- 煙・雲（半分の解像度で積分）
INL float4 voxS(uniform const Vol &v, float3 g) { float x = g.x-.5f, y = g.y-.5f, z = g.z-.5f; float fx = floor(x), fy = floor(y), fz = floor(z); int i = (int)fx, j = (int)fy, k = (int)fz; float a = x-fx, b = y-fy, c = z-fz; float4 r = {0,0,0,0}; if (i >= 0 && j >= 0 && k >= 0 && i < v.nx-1 && j < v.ny-1 && k < v.nz-1) { int o = (k*v.ny+j)*v.nx+i; uniform int sy = v.nx, sz = v.nx*v.ny; 
        #pragma ignore warning(perf)
        #define VF(q) unpk(v.vox[o+(q)])
        r = ((VF(0)*(1-a)+VF(1)*a)*(1-b) + (VF(sy)*(1-a)+VF(sy+1)*a)*b)*(1-c) + ((VF(sz)*(1-a)+VF(sz+1)*a)*(1-b) + (VF(sz+sy)*(1-a)+VF(sz+sy+1)*a)*b)*c; } return r; }
INL float3 fireC(float t) { float x = sat(t); float r = sat(x*2.6f); return v3(r, max(sat(x*1.75f-.34f)*.72f, .24f*r), max(sat(x*1.55f-.90f)*.46f, .035f*r))*(x*x*3.2f); }
INL void marchVols(uniform const World * uniform W, uniform const Frame * uniform F, uniform const Vol * uniform V, uniform const int * uniform list, uniform int n, float3 o, float3 d, float tmax, float jit, uniform int maxS, uniform float detK, float px, float py, uniform bool air, float3 &L, float &T) {
    uniform float3 sund = {F->sun[0],F->sun[1],F->sun[2]}, sunc = {F->sunC[0],F->sunC[1],F->sunC[2]}; float cs = dot(d, sund);
    for (uniform int q = 0; q < n; q++) { uniform const Vol &v = V[list[q]]; float3 go = v3(v.g[0]*o.x+v.g[1]*o.y+v.g[2]*o.z+v.g[3], v.g[4]*o.x+v.g[5]*o.y+v.g[6]*o.z+v.g[7], v.g[8]*o.x+v.g[9]*o.y+v.g[10]*o.z+v.g[11]); float3 gd = v3(v.g[0]*d.x+v.g[1]*d.y+v.g[2]*d.z, v.g[4]*d.x+v.g[5]*d.y+v.g[6]*d.z, v.g[8]*d.x+v.g[9]*d.y+v.g[10]*d.z);
        float t0 = 0, t1 = tmax; uniform float nn[3] = {(uniform float)v.nx, (uniform float)v.ny, (uniform float)v.nz}; for (uniform int c = 0; c < 3; c++) { float iv = 1/(abs(gd[c]) < 1e-9f ? 1e-9f : gd[c]); float a = (.5f-go[c])*iv, b = (nn[c]-.5f-go[c])*iv; t0 = max(t0, min(a,b)); t1 = min(t1, max(a,b)); }
        if (t1 > t0 && T > .01f) { float gl = len(gd); int N = clamp((int)((t1-t0)*gl*.75f), 2, maxS); float dt = (t1-t0)/N; float3 l = splat(0.f); float tr = 1, tw = 0, ts = 0; float phk = pow(lerp(phHG(cs, v.phase), .0796f, .45f)*(1/.0796f), .75f); float3 alb = v3(v.r,v.gg,v.b); float3 amb = ambient(F, v3(0,.6f,0)); float3 sunv = sunc; float3 mid = o + d*((t0+t1)*.5f); sunv = sunv*cloudShade(W, F, mid);
            for (int s = 0; s < N; s++) { float t = t0 + (s+jit)*dt; float3 g = go + gd*t; if (v.warp > 0) { uniform float fq = 2.4f/v.nx; float hx = g.x*fq + v.seed*1.7f; float hy = g.y*fq + v.seed*2.3f; float hz = g.z*fq + v.seed*.9f; float w1 = n3s(W, hx, hy, hz)-.5f; float w2 = n3s(W, hx+21, hy+7, hz+3)-.5f; float w3 = n3s(W, hx+5, hy+33, hz+17)-.5f; g.x += w1*v.warp*v.nx; g.y += w2*v.warp*v.nx*.7f*min(1.f, g.y*4/v.ny); g.z += w3*v.warp*v.nx; } float4 x = voxS(v, g); float den = x.x*x.x; { float ex = min(min((v.nx-g.x)/(v.nx*.16f), g.x/(v.nx*.03f)), min(min(g.z, v.nz-g.z)/(v.nz*.09f), (v.ny-g.y)/(v.ny*v.topf))); ex = sat(ex); float gu = sat((g.x/v.nx-.30f)*1.45f); float gh = sat((g.y/v.ny-.30f)*1.45f); den = den*ex*ex*(3-2*ex)*(1 - .62f*v.drift*gu*gu*(3-2*gu))*(1 - v.fh*gh*gh*(3-2*gh)); } if (den > .0008f) { if (detK > 0 && v.det > 0) { float nz = n3s(W, g.x*.55f+v.seed*13, g.y*.55f-F->time*v.det*3+v.seed*7, g.z*.55f)*.62f + n3s(W, g.x*1.3f+v.seed*5, g.y*1.3f-F->time*v.det*5, g.z*1.3f+9)*.38f; den = max(0.f, den - (1-den)*.0f) * sat(.25f + (nz-.32f)*3.0f); } float sg = den*v.sigma*v.fade; float tr1 = exp(-sg*dt); float sl = x.y*x.y, sk = x.z; 
                    float3 src = alb*(sunv*(phk*(.30f*sl + .11f*sqrt(sl))) + amb*((1/PI)*(sk*1.05f + .10f))); if (v.emis > 0) { float ft = v.ftop*(.45f + 1.05f*n3s(W, g.x*.19f + v.seed*3, F->time*.55f + v.seed, g.z*.19f)); float hot = x.w; if (v.flick > 0) { uniform float q0 = v.flick; float a = n3s(W, g.x*q0 + v.seed*2.1f, g.y*q0*.55f - F->time*1.15f + v.seed, g.z*q0 + v.seed*3.7f); float b = n3s(W, g.x*q0*2.3f + 7, g.y*q0*1.5f - F->time*2.6f, g.z*q0*2.3f + 3); hot = hot*(.30f + 1.15f*sat((a*.62f + b*.38f - .30f)*2.4f)); } src = src + fireC(hot)*(v.emis*sat((ft - g.y)/(v.ftop*.55f))); } float w = tr*(1-tr1); l = l + src*w; ts += t*w; tw += w; tr *= tr1; if (tr < .01f) break; } }
            if (tw > 0) { if (air) { float3 aL, aT; aerial(F, o, d, px, py, ts/tw, aL, aT); l = l*aT + aL*(1-tr); } L = L + l*T; T *= tr; } } } }
INL float cloudD(uniform const World * uniform W, uniform const Frame * uniform F, float3 p, uniform bool fine) { float h = (p.y - F->cloudH0)/(F->cloudH1 - F->cloudH0); float r = 0; if (h > 0 && h < 1) { float x = (p.x+F->cloudTx), z = (p.z+F->cloudTz); uniform float th = F->cloudH1-F->cloudH0; uniform float s0 = F->cloudDet;
    // 遠くの空は、模様のくり返しが列になって見えないように、ゆっくり曲げて、目の大きさのちがう模様も重ねる
    uniform float tile = W->noiseT.w/F->cloudScale; float dx = p.x-F->cp0[0], dz = p.z-F->cp0[2]; float fk = sstep(tile*.6f, tile*1.6f, sqrt(dx*dx+dz*dz)); float ad = 0; if (fk > 0) { uniform float q = F->cloudScale*.171f; float4 g = texS(W->noiseT, (x*.8f+z*.6f)*q+137, (z*.8f-x*.6f)*q+311, 0.f); x += (g.w-.5f)*tile*.9f*fk; z += (g.x-.5f)*tile*.45f*fk; ad = (g.y-.5f)*.30f*fk; }
    float wa = n3s(W, x*s0*.83f+11, p.y*s0*1.25f, z*s0*.83f)-.5f; float wb = n3s(W, x*s0*.83f, p.y*s0*1.25f+17, z*s0*.83f+5)-.5f; x += wa*th*.95f; z += wb*th*.95f; float4 c = texS(W->noiseT, x*F->cloudScale, z*F->cloudScale, 0.f); float top = .25f + .75f*c.y; float cov = sstep(1-F->cloudCov, 1-F->cloudCov+.3f, c.x+ad); float prof = sstep(0.f,.12f,h)*(1-sstep(top*.55f, top, h)); float b = cov*prof; if (b > .02f) { uniform float s = F->cloudDet; float n = n3s(W, x*s, p.y*s, z*s); if (fk > 0) { float nb = n3s(W, (x*.76f+z*.65f)*s*.63f+19, p.y*s*.63f+7, (z*.76f-x*.65f)*s*.63f); n = lerp(n, sat(.5f+(n+nb-1)*.72f), fk); } r = b - (1-n)*.62f; if (fine && r > -.1f) { float n2 = n3s(W, x*s*3.7f+3, p.y*s*3.7f, z*s*3.7f)*.58f + n3s(W, x*s*8.9f, p.y*s*8.9f+5, z*s*8.9f)*.30f + n3s(W, x*s*21.f+9, p.y*s*21.f, z*s*21.f)*.12f; r -= (1-n2)*.40f*(1-h*.3f); } r = sat(r*2.6f); } } return r; }
INL void marchClouds(uniform const World * uniform W, uniform const Frame * uniform F, float3 o, float3 d, float tmax, float jit, uniform int NS, float px, float py, uniform bool air, float3 &L, float &T) { if (F->cloudDen <= 0) return; uniform float3 sund = {F->sun[0],F->sun[1],F->sun[2]}, sunc = {F->sunC[0],F->sunC[1],F->sunC[2]};
    float R0 = RP + F->cloudH0, R1 = RP + F->cloudH1; float3 p = v3(o.x, o.y+RP, o.z); float r = len(p); float mu = dot(p,d)/r; float t0, t1; float a0 = raySph(r, mu, RP+F->cloudH0), a1 = raySph(r, mu, RP+F->cloudH1), i0 = raySphIn(r, mu, RP+F->cloudH0), i1 = raySphIn(r, mu, RP+F->cloudH1);
    if (r < R0) { t0 = a0; t1 = a1; } else if (r > R1) { t0 = i1; t1 = i0 > 0 ? i0 : a1; if (i1 < 0) t1 = -1; } else { t0 = 0; t1 = i0 > 0 ? i0 : a1; } t1 = min(t1, min(tmax, 160000.f)); float cs = dot(d, sund);
    if (t1 > t0 && t0 >= 0) { float dt = (t1-t0)/NS; dt = min(dt, (F->cloudH1-F->cloudH0)*.35f); float t = t0 + dt*jit; float3 l = splat(0.f); float tr = 1, ts = 0, tw = 0, od = 0, tl = -1e9f; float ph = lerp(phHG(cs, .72f), phHG(cs, -.18f), .32f); float3 amb = ambient(F, v3(0,1,0)); uniform float sl0 = .2126f*sunc.x + .7152f*sunc.y + .0722f*sunc.z; uniform float ds = .35f*clamp((F->sun[1]-.06f)/.14f, .25f, 1.f); sunc.x += (sl0-sunc.x)*ds; sunc.y += (sl0-sunc.y)*ds; sunc.z += (sl0-sunc.z)*ds;
        for (uniform int s = 0; s < NS*2; s++) { if (t < t1 && tr > .012f) { float3 q = o + d*t; float3 qq = v3(q.x, len(v3(q.x,q.y+RP,q.z))-RP, q.z); float den = cloudD(W, F, qq, true); if (den > .001f) { if (t - tl > dt*1.4f) { tl = t; od = 0; uniform float ls = (F->cloudH1-F->cloudH0)*.09f*clamp(.33f/max(F->sun[1], .02f), 1.f, 4.f); for (uniform int k = 0; k < 5; k++) { uniform float tt = ls*(k+.5f)*(1+k*.6f); od += cloudD(W, F, qq + sund*tt, false)*ls*(1+k*1.2f); } } uniform float sg = F->cloudDen; float h = sat((qq.y-F->cloudH0)/(F->cloudH1-F->cloudH0)); float be = exp(-od*sg)+ .32f*exp(-od*sg*.22f)+.12f*exp(-od*sg*.05f); float pw = 1 - .55f*exp(-den*7); float3 src = sunc*(ph*be*pw*3.1f) + amb*((.46f+.54f*h)*.64f); float tr1 = exp(-den*sg*dt); float w = tr*(1-tr1); l = l + src*w; ts += t*w; tw += w; tr *= tr1; t += dt*.8f; } else t += dt*1.25f; } }
        if (tw > .0005f) { if (air) { float3 aL, aT; aerial(F, o, d, px, py, ts/tw, aL, aT); l = l*aT + aL*(1-tr); } L = L + l*T; T *= tr; } } }
export void kVolume(uniform const World * uniform W, uniform const Frame * uniform F, uniform Buf * uniform B, uniform const Vol * uniform V, uniform const int * uniform list, uniform int n, uniform int x0, uniform int y0, uniform int x1, uniform int y1, uniform int div, uniform int maxS, uniform int cloudS) { // div分の1の解像度。vol: L(3),T, 反射L(3),反射T
    uniform int hw = (F->w+div-1)/div; uniform bool cfirst = lerp(F->cp0[1],F->cp1[1],.5f) > F->cloudH0;
    foreach (y = y0 ... y1, x = x0 ... x1) { float r0 = frac(52.9829189f*frac(.06711056f*x + .00583715f*y) + F->frame*.61803f); float px = (x+.5f)*div, py = (y+.5f)*div; int ix = min((int)px, F->w-1), iy = min((int)py, F->h-1); int i = iy*F->w+ix; 
        #pragma ignore warning(perf)
        float dep = B->dep[i]; float3 o = v3(lerp(F->cp0[0],F->cp1[0],.5f), lerp(F->cp0[1],F->cp1[1],.5f), lerp(F->cp0[2],F->cp1[2],.5f)); float3 d = norm(camDir(F, px, py, .5f)); float3 L = splat(0.f); float T = 1; if (cfirst) marchClouds(W, F, o, d, dep, r0, cloudS, px, py, true, L, T); marchVols(W, F, V, list, n, o, d, dep, r0, maxS, 1, px, py, true, L, T); if (!cfirst) marchClouds(W, F, o, d, dep, r0, cloudS, px, py, true, L, T);
        int k = (y*hw+x)*8; 
        #pragma ignore warning(perf)
        for (uniform int c = 0; c < 3; c++) B->vol[k+c] = L[c];
        #pragma ignore warning(perf)
        B->vol[k+3] = T; } }
export void kVolRefl(uniform const World * uniform W, uniform const Frame * uniform F, uniform Buf * uniform B, uniform const Vol * uniform V, uniform const int * uniform list, uniform int n, uniform int x0, uniform int y0, uniform int x1, uniform int y1, uniform int div, uniform int maxS, uniform int rays) { uniform int hw = (F->w+div-1)/div; // 水面に映る煙と火。見えないほど細かい波で光が上下に散るので、1画素に何本も飛ばして平均する
    foreach (y = y0 ... y1, x = x0 ... x1) { float r0 = frac(52.9829189f*frac(.06711056f*x + .00583715f*y) + F->frame*.61803f); float3 L = splat(0.f); float T = 0; float cnt = 0; float h1 = hash3(x, y, F->frame*4+1), h2 = hash3(x+517, y, F->frame*4+2);
        for (uniform int s = 0; s < rays; s++) { float px = (x+frac(h1 + s*.7548777f))*div, py = (y+frac(h2 + s*.5698403f))*div; int ix = min((int)px, F->w-1), iy = min((int)py, F->h-1); int i = iy*F->w+ix; 
        #pragma ignore warning(perf)
        float rw = B->refl[i*4+3];
        #pragma ignore warning(perf)
        float dep = B->dep[i]; if (rw > .004f && dep < 1e6f) { cnt += 1; if (n > 0) { float3 l = splat(0.f); float t1 = 1; float3 o = v3(F->cp0[0], F->cp0[1], F->cp0[2]); float3 d = norm(camDir(F, px, py, .5f)); float3 P = o + d*dep; float rg; float3 wn = waterN(W, F, P, dep*2*F->tanY/F->h*2, rg); float sg = rg*rg*.7071f; float a = sqrt(-2*log(1 - .995f*frac(h2*7.31f + (s+.5f)/rays))), b = 6.2831853f*frac(h1*5.17f + s*.6180340f); wn = norm(v3((wn.x + a*cos(b)*sg)*.6f, 1, (wn.z + a*sin(b)*sg)*.6f)); float3 R = d - wn*(2*dot(d,wn)); R.y = max(R.y, .01f); R = norm(R); marchVols(W, F, V, list, n, P, R, 1e6f, frac(r0 + s*.6180340f), maxS, 0, px, py, false, l, t1); L = L + l; T += t1; } else T += 1; } }
        if (cnt > 0) { L = L*(1/cnt); T = T/cnt; } else T = 1; int k = (y*hw+x)*8+4; 
        #pragma ignore warning(perf)
        for (uniform int c = 0; c < 3; c++) B->vol[k+c] = L[c];
        #pragma ignore warning(perf)
        B->vol[k+3] = T; } }
// 煙の粒の表に、太陽と空からの光の届き方を書き込む
export void kVolLight(uniform const unsigned int8 * uniform den, uniform const unsigned int8 * uniform tem, uniform unsigned int32 * uniform out, uniform float * uniform tmp, uniform int nx, uniform int ny, uniform int nz, uniform float sx, uniform float sy, uniform float sz, uniform float sigma, uniform float vs, uniform float skyK) {
    // 太陽方向へ、最大成分の軸に沿って1層ずつ伝える
    uniform float ax = abs(sx), ay = abs(sy), az = abs(sz); uniform int A = ay >= ax && ay >= az ? 1 : (ax >= az ? 0 : 2); uniform float m = max(ax, max(ay, az)); uniform int n[3] = {nx,ny,nz}; uniform int st[3] = {1, nx, nx*ny}; uniform float s[3] = {sx/m, sy/m, sz/m}; uniform int U = (A+1)%3, Vv = (A+2)%3; uniform float ds = vs/m; uniform int dirp = s[A] > 0 ? 1 : -1; uniform float * uniform sun = tmp; uniform float * uniform sky = tmp + nx*ny*nz;
    for (uniform int k = 0; k < n[A]; k++) { uniform int a = dirp > 0 ? n[A]-1-k : k; uniform int prev = a + dirp; foreach (j = 0 ... n[Vv], i = 0 ... n[U]) { int id = a*st[A] + j*st[Vv] + i*st[U]; float T = 1; if (prev >= 0 && prev < n[A]) { float u = i + s[U], v = j + s[Vv]; float fu = floor(u), fv = floor(v); int iu = (int)fu, iv = (int)fv; float p = u-fu, q = v-fv; float acc = 0; for (uniform int jj = 0; jj < 2; jj++) for (uniform int ii = 0; ii < 2; ii++) { int xx = iu+ii, yy = iv+jj; float t = 1; if (xx >= 0 && yy >= 0 && xx < n[U] && yy < n[Vv]) { int z = prev*st[A]+yy*st[Vv]+xx*st[U]; 
                    #pragma ignore warning(perf)
                    float dd = (float)((int)den[z])*(1/255.f);
                    #pragma ignore warning(perf)
                    t = sun[z]*exp(-dd*dd*sigma*ds); } acc += t*(ii ? p : 1-p)*(jj ? q : 1-q); } T = acc; } 
            #pragma ignore warning(perf)
            sun[id] = T; } }
    for (uniform int y = ny-1; y >= 0; y--) foreach (z = 0 ... nz, x = 0 ... nx) { int id = (z*ny+y)*nx+x; float T = 1; if (y < ny-1) { float acc = 0; uniform int ox[5] = {0,1,-1,0,0}, oz[5] = {0,0,0,1,-1}; for (uniform int q = 0; q < 5; q++) { int xx = clamp(x+ox[q], 0, nx-1), zz = clamp(z+oz[q], 0, nz-1); int i2 = (zz*ny+y+1)*nx+xx; 
                #pragma ignore warning(perf)
                float dd = (float)((int)den[i2])*(1/255.f);
                #pragma ignore warning(perf)
                acc += sky[i2]*exp(-dd*dd*sigma*vs*skyK); } T = acc*.2f; T = T + (1-T)*.012f; } 
        #pragma ignore warning(perf)
        sky[id] = T; 
        #pragma ignore warning(perf)
        unsigned int32 e = tem ? (unsigned int32)tem[id] : 0;
        #pragma ignore warning(perf)
        unsigned int32 dn = (unsigned int32)den[id];
        #pragma ignore warning(perf)
        out[id] = dn | ((unsigned int32)(int)(sqrt(sun[id])*255) << 8) | ((unsigned int32)(int)(sat(T)*255) << 16) | (e << 24); } }
export void kSmoke2D(uniform const Frame * uniform F, uniform const Vol * uniform V, uniform float * uniform tau, uniform float * uniform dep, uniform int cc) { uniform const float sS = F->smS[cc]; uniform const float * uniform sc = &F->smc[cc*3]; // 太陽から見た煙の濃さを、影の地図へ足す
    uniform const Vol &v = *V; uniform float u0 = 1e9f, u1 = -1e9f, w0 = 1e9f, w1 = -1e9f, dc = 0; uniform float S[3] = {F->sun[0],F->sun[1],F->sun[2]}; for (uniform int k = 0; k < 8; k++) { uniform float p[3] = {(k&1) ? v.bx1 : v.bx0, (k&2) ? v.by1 : v.by0, (k&4) ? v.bz1 : v.bz0}; uniform float a = 0, b = 0, d = 0; for (uniform int c = 0; c < 3; c++) { p[c] -= sc[c]; a += p[c]*F->smx[c]; b += p[c]*F->smy[c]; d += p[c]*S[c]; } u0 = min(u0,a); u1 = max(u1,a); w0 = min(w0,b); w1 = max(w1,b); dc += d*.125f; } uniform float cx = ((v.bx0+v.bx1)*.5f), cy = ((v.by0+v.by1)*.5f), cz = ((v.bz0+v.bz1)*.5f); uniform float rr = sqrt((v.bx1-v.bx0)*(v.bx1-v.bx0)+(v.by1-v.by0)*(v.by1-v.by0)+(v.bz1-v.bz0)*(v.bz1-v.bz0))*.5f;
    uniform int i0 = max(0, (uniform int)(u0*sS+F->smN*.5f)), i1 = min(F->smN, (uniform int)(u1*sS+F->smN*.5f)+2), j0 = max(0, (uniform int)(w0*sS+F->smN*.5f)), j1 = min(F->smN, (uniform int)(w1*sS+F->smN*.5f)+2);
    foreach (j = j0 ... j1, i = i0 ... i1) { float a = (i-F->smN*.5f)/sS, b = (j-F->smN*.5f)/sS; float3 o; for (uniform int c = 0; c < 3; c++) o[c] = sc[c] + F->smx[c]*a + F->smy[c]*b + S[c]*(dc-rr); float3 d = v3(S[0],S[1],S[2]); float3 go = v3(v.g[0]*o.x+v.g[1]*o.y+v.g[2]*o.z+v.g[3], v.g[4]*o.x+v.g[5]*o.y+v.g[6]*o.z+v.g[7], v.g[8]*o.x+v.g[9]*o.y+v.g[10]*o.z+v.g[11]); float3 gd = v3(v.g[0]*d.x+v.g[1]*d.y+v.g[2]*d.z, v.g[4]*d.x+v.g[5]*d.y+v.g[6]*d.z, v.g[8]*d.x+v.g[9]*d.y+v.g[10]*d.z); float od = 0; uniform float dt = 2*rr/28; for (uniform int s = 0; s < 28; s++) { float4 x = voxS(v, go + gd*((s+.5f)*dt)); od += x.x*x.x*dt; } od *= v.sigma*v.fade; if (od > .003f) { int k = j*F->smN+i; 
            #pragma ignore warning(perf)
            tau[k] += od;
            #pragma ignore warning(perf)
            dep[k] = max(dep[k], dc); } } }

export void kVolBlur(uniform const Frame * uniform F, uniform const Buf * uniform B, uniform float * uniform dst, uniform int div, uniform int y0, uniform int y1) { // 煙と雲の細かい網目を、奥行きの近い画素どうしでならす
    uniform int hw = (F->w+div-1)/div, hh = (F->h+div-1)/div, w = F->w, h = F->h; uniform float k[2] = {.40f, .30f};
    foreach (y = y0 ... y1, x = 0 ... hw) { int c = min((int)((y+.5f)*div), h-1)*w + min((int)((x+.5f)*div), w-1);
        #pragma ignore warning(perf)
        float dc = max(B->dep[c], .01f); float s[8]; for (uniform int q = 0; q < 8; q++) s[q] = 0; float W = 0;
        for (uniform int j = -1; j <= 1; j++) for (uniform int i = -1; i <= 1; i++) { int xx = clamp(x+i, 0, hw-1), yy = clamp(y+j, 0, hh-1); int e = min((int)((yy+.5f)*div), h-1)*w + min((int)((xx+.5f)*div), w-1);
            #pragma ignore warning(perf)
            float dd = max(B->dep[e], .01f); float wt = k[abs(i)]*k[abs(j)]*exp(-8.f*abs(log(dd/dc))); int z = (yy*hw+xx)*8;
            #pragma ignore warning(perf)
            for (uniform int q = 0; q < 8; q++) s[q] += wt*B->vol[z+q]; W += wt; }
        int z = (y*hw+x)*8; W = 1/W;
        #pragma ignore warning(perf)
        for (uniform int q = 0; q < 8; q++) dst[z+q] = s[q]*W; } }
// ---------------------------------------------------------------- 仕上げ
INL float3 agx(float3 c) { // AgX に近い階調（Benjamin Wrensch の近似式）
    float3 v = v3(.842479062253094f*c.x+.0784335999999992f*c.y+.0792237451477643f*c.z, .0423282422610123f*c.x+.878468636469772f*c.y+.0791661274605434f*c.z, .0423756549057051f*c.x+.0784336f*c.y+.879142973793104f*c.z);
    float3 r; for (uniform int i = 0; i < 3; i++) { float x = clamp(log2(max(v[i], 1e-10f)), -12.47393f, 4.026069f); x = (x+12.47393f)/16.499999f; float x2 = x*x; float x4 = x2*x2; r[i] = 15.5f*x4*x2 - 40.14f*x4*x + 31.96f*x4 - 6.868f*x2*x + .4298f*x2 + .1191f*x - .00232f; } return r; }
export void kCompose(uniform const Frame * uniform F, uniform Buf * uniform B, uniform const float * uniform ao, uniform float * uniform out, uniform int div, uniform int hasVol, uniform int y0, uniform int y1) { uniform int w = F->w; uniform int hw = (w+div-1)/div, hh = (F->h+div-1)/div;
    foreach (y = y0 ... y1, x = 0 ... w) { int i = y*w+x; float3 c; 
        #pragma ignore warning(perf)
        for (uniform int k = 0; k < 3; k++) { 
            #pragma ignore warning(perf)
            c[k] = B->dir[i*3+k] + B->amb[i*3+k]*ao[i*3+k]; }
        if (hasVol) { 
            #pragma ignore warning(perf)
            float dep = B->dep[i]; float u = (x+.5f)/div-.5f, v = (y+.5f)/div-.5f; float fu = floor(u), fv = floor(v); float p = u-fu, q = v-fv; float s[8]; for (uniform int k = 0; k < 8; k++) s[k] = 0; float W = 0; for (uniform int jj = 0; jj < 2; jj++) for (uniform int ii = 0; ii < 2; ii++) { int xx = clamp((int)fu+ii, 0, hw-1), yy = clamp((int)fv+jj, 0, hh-1); int di = min((int)((yy+.5f)*div), F->h-1)*w + min((int)((xx+.5f)*div), w-1); 
                    #pragma ignore warning(perf)
                    float dd = B->dep[di]; float wt = (ii ? p : 1-p)*(jj ? q : 1-q)*(1.f/(1e-3f + abs(log(max(dd,.01f)/max(dep,.01f))))) + 1e-6f; int z = (yy*hw+xx)*8; for (uniform int k = 0; k < 8; k++) { 
                        #pragma ignore warning(perf)
                        s[k] += wt*B->vol[z+k]; } W += wt; } W = 1/W; 
            #pragma ignore warning(perf)
            float rw = B->refl[i*4+3]; if (rw > .004f) for (uniform int k = 0; k < 3; k++) { 
                #pragma ignore warning(perf)
                c[k] += (s[4+k]*W*rw + (s[7]*W-1)*B->refl[i*4+k])*exp(-dep/40000.f); } float T = s[3]*W; for (uniform int k = 0; k < 3; k++) c[k] = max(c[k],0.f)*T + s[k]*W; }
        #pragma ignore warning(perf)
        for (uniform int k = 0; k < 3; k++) out[i*3+k] = c[k]*F->exposure*F->wb[k]; } }
export void kFinish(uniform const Frame * uniform F, uniform const float * uniform hdr, uniform const float * uniform bloom, uniform int bw, uniform int bh, uniform unsigned int8 * uniform rgb, uniform const float * uniform grade, uniform int y0, uniform int y1) { // grade: 彩度, コントラスト, 暗部RGB, 明部RGB, ブルーム, 周辺減光, 粒子, フェード, ガンマ
    uniform int w = F->w, h = F->h; foreach (y = y0 ... y1, x = 0 ... w) { int i = y*w+x; float u = (x+.5f)*bw/w-.5f, v = (y+.5f)*bh/h-.5f; float fu = floor(u), fv = floor(v); float p = u-fu, q = v-fv; int i0 = clamp((int)fu,0,bw-1), i1 = clamp((int)fu+1,0,bw-1), j0 = clamp((int)fv,0,bh-1), j1 = clamp((int)fv+1,0,bh-1); float3 c; for (uniform int k = 0; k < 3; k++) { 
            #pragma ignore warning(perf)
            float b = lerp(lerp(bloom[(j0*bw+i0)*3+k], bloom[(j0*bw+i1)*3+k], p), lerp(bloom[(j1*bw+i0)*3+k], bloom[(j1*bw+i1)*3+k], p), q);
            #pragma ignore warning(perf)
            c[k] = lerp(hdr[i*3+k], b, grade[8]); }
        float dx = (x+.5f)/w*2-1, dy = (y+.5f)/h*2-1; float vg = 1 - grade[9]*(dx*dx*.55f+dy*dy*.45f); c = c*vg; float3 t = agx(c); float g = lum(t); t = lerp(splat(g), t, grade[0]); 
        for (uniform int k = 0; k < 3; k++) { float z = sat(t[k]); z = lerp(z, z*z*(3-2*z), grade[1]); z = z*(grade[5+k]) + grade[2+k]*(1-z)*(1-z); z = pow(sat(z), grade[12]); float n = (hash3(x, y, F->frame*4+k)+hash3(x+911, y, F->frame*4+k)-1); z = z*grade[11] + n*(grade[10]*(.4f+.6f*(1-z)) + .0028f); 
            #pragma ignore warning(perf)
            rgb[i*3+k] = (unsigned int8)(int)(sat(z)*255 + .5f); } } }
