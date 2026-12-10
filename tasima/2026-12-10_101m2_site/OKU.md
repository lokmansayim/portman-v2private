# rehber.portatifev.com · 101 m² 3+1 rehberin siteye eklenmesi (10 Aralık 2026)

**DURUM (10 Aralık 2026 21:00 UTC): PAKET HAZIR, KURULMADI.**

Kaynak: `main` 1c4bfa7c (PR #403; BK-116, D-229, D-231, D-232; 603 parça, 23 adım).
Komut: `python -m araclar.paket.site <çıktı> --npm <three 0.160.0, fontsource 5.1.0 ×3> --esbuild <esbuild 0.24.0> --onceki <2026-12-08_71m2_site/rehber_kur.sh>`.
Paket: 292 dosya; paket sha256 `d562b2c85ca17f0cd921ff6c1927d42a2aba6821d38018c38edae5724007894e`.
`rehber_kur.sh` sha256 `2223289a8db41c94b78b147a90aafaf3099ab813525640f7aa52388d945a46d5`.
`SHA256SUMS` sha256 `268aabce6c6eaf6af130359ef64b85383537e0dbeec30a000129f67ee89b47fe`. `onceki_SHA256SUMS` canlıdaki paketin listesidir (sürüm 20261208153056).

Dayanak: Lokman, kart 8 Aralık 2026 11:32:49 UTC "Onaylıyorum" (rehber, D-229); kart 22:44:27 UTC "Evet, canlıya kur (öneri)" (soru: "101 m2 3+1 rehberi canlı siteye kurulsun mu?").

## Canlıdaki siteden farkı (sürüm 20261208153056)

| | Sayı | Açıklama |
|---|---|---|
| Aynı kalan dosya | 267 | 10 rehber ve oyun canlıdaki paketten bayt bayt alındı |
| Değişen dosya | 1 | `index.html` (ana sayfaya 101 m² kartı) |
| Yeni dosya | 24 | `101m2/` (603 parça, 23 adım) |
| Silinen dosya | 0 | |

- Tarayıcı denemesi masaüstü ve telefon: bulgu yok, 603 parça, 603 kartlı (`tarayici_denemesi.txt`, `ekran/`).
- Dal önizlemesinden (9 Aralık) tek fark `101m2/gorsel/kapak.jpg` (kapak görüntüsü yeniden çekildi).
- Bilinmiyor: gerçek telefondaki görüntü. Ana sayfa önbellekte eski görünebilirse gizli sekme ya da adresin sonuna `?v=2`.

## Kurulum (Lokman'ın Mac'i; bu klasörde, Terminal'de)

DİKKAT: 2. adım canlı değişikliktir. Yalnız BİR KEZ koşulur. Eski sürüm silinmez.

1. Kuru koşu. Beklenen son satır: `== sonuç: kuru koşu bitti, hiçbir şey değişmedi`.
   `ssh portman-vps 'timeout 300 bash -s -- --dene' < rehber_kur.sh > rehber_dene_101m2.txt 2>&1`
2. Uygula. Beklenen son satır: `== sonuç: yayında https://rehber.portatifev.com/ · sürüm <zaman>`.
   `ssh portman-vps 'timeout 300 bash -s -- --uygula' < rehber_kur.sh > rehber_uygula_101m2.txt 2>&1`
3. Canlı denetim. Beklenen son satır: `SONUÇ: site paketle aynı`.
   `bash canli_denetim.sh SHA256SUMS > rehber_canli_denetim_101m2.txt 2>&1`
4. Yalnız sorun varsa geri al (20261208153056'ya döner):
   `ssh portman-vps 'timeout 300 bash -s -- --geri' < rehber_kur.sh > rehber_geri_101m2.txt 2>&1`

## Sonraki ekleme

`--onceki` bu klasörün `rehber_kur.sh`'si olur; `rehberler.json › sabit_paket` kurulan sürüm ve `d562b2c8…894e` ile güncellenir, `101m2` satırı `"sabit": true` olur.
