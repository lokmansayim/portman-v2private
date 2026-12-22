/* Hava testinin ikinci çözücüsü (BK-158, D-268). Yalnız testte kullanılır: `test_rehber_hava_testi.py`.
   Rehberdeki çözücü ekran kartında koşar; CI'da ekran kartı yoktur, 36 saniyelik yağmur orada dakikalar sürer. Bu dosya aynı denklemleri
   (yerel atalet yaklaşımı, Bates ve ark. 2010; Manning) işlemcide koşar. Test önce iki çözücüyü kısa sürede hücre hücre kıyaslar, sonra
   onaylanan ölçüyü bu çözücünün uzun koşusunda dener.
   Kullanım: cozucu <harita.bin> <W> <H> <mm/saat> <süre sn> <adım sn> <çıktı.bin>
   Harita hücresi 4 × float32: kot (m), tür (0 yer, 1 çatı, 2 iniş ağzı, 3 zemin), işaret, yağış payı. Çıktı: su derinliği (m), sonra biriken su (m). */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static inline float enb(float a, float b) { return a > b ? a : b; }
static inline float enk(float a, float b) { return a < b ? a : b; }
static float *dizi(long n) { float *p = aligned_alloc(64, (n * 4 + 4096) / 64 * 64); if (!p) exit(2); memset(p, 0, n * 4); return p; }

static const float DX = .01f, G = 9.81f, N2 = .012f * .012f, HMIN = 2e-5f;

int main(int ac, char **av) {
  if (ac < 8) return 2;
  const int W = atoi(av[2]), H = atoi(av[3]);
  const float mm = atof(av[4]), dt = atof(av[6]);
  const long N = (long)W * H, adim = lround(atof(av[5]) / dt);
  float *T = dizi(4 * N);
  FILE *f = fopen(av[1], "rb");
  if (!f || fread(T, 16, N, f) != (size_t)N) return 3;
  fclose(f);
  float *z = dizi(N), *pay = dizi(N), *cati = dizi(N), *h = dizi(N), *hy = dizi(N), *qx = dizi(N), *qy = dizi(N), *nx = dizi(N), *ny = dizi(N), *bir = dizi(N), *K = dizi(N);
  for (long n = 0; n < N; n++) {
    const int tur = (int)(T[4 * n + 1] + .5f);
    z[n] = tur == 3 ? 0 : T[4 * n];          /* iniş suyunun yayıldığı zemin litre hesabına girmez: burada düz yerdir */
    cati[n] = tur == 1;
    pay[n] = tur < 2 ? T[4 * n + 3] : 0;
  }
  const float a1 = G * dt / DX, a2 = G * dt * N2, l1 = DX / dt, l2 = dt / DX, yag = mm / 3.6e6f * dt;
  for (long a = 0; a < adim; a++) {
#pragma omp parallel
    {
#pragma omp for schedule(static)
      for (int j = 0; j < H; j++) {           /* yüzlerdeki debi */
        float *restrict X = nx + (long)j * W, *restrict V = ny + (long)j * W;
        const int ust = j < H - 1;
        const float *zz = z + (long)j * W, *hj = h + (long)j * W, *qq = qx + (long)j * W, *qv = qy + (long)j * W;
        const float *qa = j ? qv - W : qv, *qu = ust ? qv + W : qv, *zu = ust ? zz + W : zz, *hu = ust ? hj + W : hj;
#pragma omp simd
        for (int i = 0; i < W - 1; i++) {
          const float ea = zz[i] + hj[i], eb = zz[i + 1] + hj[i + 1], hf = enb(ea, eb) - enb(zz[i], zz[i + 1]), hs = enb(hf, HMIN);
          const float qs = .8f * qq[i] + .1f * (qq[i ? i - 1 : 0] + qq[i + 1]);
          const float qn = (qs - a1 * hs * (eb - ea)) / (1 + a2 * fabsf(qq[i]) / (hs * hs * cbrtf(hs))), l = (qn > 0 ? hj[i] : hj[i + 1]) * l1;
          X[i] = hf >= HMIN ? enk(enb(qn, -l), l) : 0;
        }
        X[W - 1] = 0;
#pragma omp simd
        for (int i = 0; i < W; i++) {
          const float ea = zz[i] + hj[i], eb = zu[i] + hu[i], hf = enb(ea, eb) - enb(zz[i], zu[i]), hs = enb(hf, HMIN);
          const float qs = .8f * qv[i] + .1f * (qa[i] + qu[i]);
          const float qn = (qs - a1 * hs * (eb - ea)) / (1 + a2 * fabsf(qv[i]) / (hs * hs * cbrtf(hs))), l = (qn > 0 ? hj[i] : hu[i]) * l1;
          V[i] = ust && hf >= HMIN ? enk(enb(qn, -l), l) : 0;
        }
      }
#pragma omp for schedule(static)
      for (int j = 1; j < H - 1; j++)         /* hücreden, içindekinden çok su çıkamaz */
#pragma omp simd
        for (int i = 1; i < W - 1; i++) {
          const long n = (long)j * W + i;
          const float c = enb(nx[n], 0) + enb(-nx[n - 1], 0) + enb(ny[n], 0) + enb(-ny[n - W], 0);
          K[n] = enk(1, h[n] * l1 / enb(c, 1e-20f));
        }
#pragma omp for schedule(static)
      for (int j = 1; j < H - 1; j++)         /* derinlik ve biriken su */
#pragma omp simd
        for (int i = 1; i < W - 1; i++) {
          const long n = (long)j * W + i;
          float e = nx[n], o = ny[n], w = nx[n - 1], s = ny[n - W];
          e *= e > 0 ? K[n] : K[n + 1]; w *= w > 0 ? K[n - 1] : K[n]; o *= o > 0 ? K[n] : K[n + W]; s *= s > 0 ? K[n - W] : K[n];
          const float d = l2 * (w - e + s - o), y = yag * pay[n];
          hy[n] = cati[n] * enb(0, h[n] + d + y);
          bir[n] += (1 - cati[n]) * (enb(d, 0) + y);
        }
    }
    float *t;
    t = h; h = hy; hy = t;
    t = qx; qx = nx; nx = t;
    t = qy; qy = ny; ny = t;
  }
  f = fopen(av[7], "wb");
  if (!f || fwrite(h, 4, N, f) != (size_t)N || fwrite(bir, 4, N, f) != (size_t)N) return 4;
  fclose(f);
  return 0;
}
