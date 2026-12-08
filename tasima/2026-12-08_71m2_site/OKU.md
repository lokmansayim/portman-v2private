# rehber.portatifev.com · 71 m² 2+1 rehberin siteye eklenmesi (8 Aralık 2026)

**DURUM (8 Aralık 2026 11:50 UTC): PAKET HAZIR, KURULMADI.**

Kaynak: `main` d7089094 (PR #401; rehber PR #399, BK-129, D-224; 508 parça).
Komut: `python -m araclar.paket.site <çıktı> --npm <three 0.160.0, fontsource 5.1.0 ×3> --esbuild <esbuild 0.24.0> --onceki <2026-12-08_63m2_508_site/rehber_kur.sh>` (8 Aralık 2026 11:40 UTC).
Paket: 268 dosya; paket sha256 `972273a459483c31f0ed9049eefc6e963271e2c5acd04ba6795e1b24e0dc85dc` (dal önizlemesiyle aynı).
`rehber_kur.sh` sha256 `c026bfa82ad1f09ebf76bc8658254a60a1d15f84650ceb3483cc8587ca40c71f`.
`SHA256SUMS` sha256 `e50e5be17cf00de708efb790fec0ed271840e567fa2b76a8007111dae1465d6b` (268 satır). `onceki_SHA256SUMS` canlıdaki paketin listesidir (244 satır; sürüm 20261208075507).

Dayanak: Lokman, kart 8 Aralık 2026 08:06:11 UTC "Onaylıyorum, böyle üretilsin" (rehber); kart 09:53:12 UTC "Evet, canlıya kur" (soru: "71 m2 2+1 rehberi (508 parça) canlı siteye kurulsun mu?").

## Canlıdaki siteden farkı (sürüm 20261208075507)

| | Sayı | Açıklama |
|---|---|---|
| Aynı kalan dosya | 243 | 9 rehber ve oyun canlıdaki paketten bayt bayt alındı |
| Değişen dosya | 1 | `index.html` (ana sayfaya 71 m² kartı) |
| Yeni dosya | 24 | `71m2/` (508 parça, 20 adım) |
| Silinen dosya | 0 | |

- Tarayıcı denemesi masaüstü ve telefon: bulgu yok, 508 parça, 508 kartlı (`tarayici_denemesi.txt`, `ekran/`).
- Bilinmiyor: gerçek telefondaki görüntü. Ana sayfa önbellekte eski görünebilirse gizli sekme ya da adresin sonuna `?v=2`.

## Kurulum (Lokman'ın Mac'i; bu klasörde, Terminal'de)

DİKKAT: 2. adım canlı değişikliktir. Yalnız BİR KEZ koşulur. Eski sürüm silinmez.

1. Kuru koşu. Beklenen son satır: `== sonuç: kuru koşu bitti, hiçbir şey değişmedi`.
   `ssh portman-vps 'timeout 300 bash -s -- --dene' < rehber_kur.sh > rehber_dene_71m2.txt 2>&1`
2. Uygula. Beklenen son satır: `== sonuç: yayında https://rehber.portatifev.com/ · sürüm <zaman>`.
   `ssh portman-vps 'timeout 300 bash -s -- --uygula' < rehber_kur.sh > rehber_uygula_71m2.txt 2>&1`
3. Canlı denetim. Beklenen son satır: `SONUÇ: site paketle aynı`.
   `bash canli_denetim.sh SHA256SUMS > rehber_canli_denetim_71m2.txt 2>&1`
4. Yalnız sorun varsa geri al (20261208075507'ye döner):
   `ssh portman-vps 'timeout 300 bash -s -- --geri' < rehber_kur.sh > rehber_geri_71m2.txt 2>&1`

## Sonraki ekleme

`--onceki` bu klasörün `rehber_kur.sh`'si olur; `rehberler.json › sabit_paket` kurulan sürüm ve `972273a4…85dc` ile güncellenir, `71m2` satırı `"sabit": true` olur.
