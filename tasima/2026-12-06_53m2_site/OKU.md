# rehber.portatifev.com · 53 m² 2+1 rehberin eklenmesi (6 Aralık 2026)

**DURUM (6 Aralık 2026 07:25 UTC): PAKET HAZIR, KURULMADI.** Kurulum Lokman'ın açık canlı onayını bekler. Onay gelmeden hiçbir adım koşulmaz.

Kaynak: `main` 6cafe53 (PR #376; iç köşede dere 45°, PR #373, BK-114, D-208).
Komut: `python -m araclar.paket.site <çıktı> --npm <three 0.160.0, fontsource 5.1.0 ×3> --esbuild <esbuild 0.24.0> --onceki <2026-12-05_63m2_site/rehber_kur.sh>` (6 Aralık 2026 07:16 UTC).
Paket: 244 dosya; paket sha256 `b5bbc102814fd484f181649dcd1c496a5eca3a9e645a1849df9a3fa47731eb91`.
`rehber_kur.sh` sha256 `0c66350185f8203e4d76b15d410f079767c77b942a5c24b10b3c096ec1bc4cd8`.
`SHA256SUMS` sha256 `a3458670580dc7815af4982179cdf2b7fc29b0545b7c88da408ef29d4a1e2d44` (244 satır). `onceki_SHA256SUMS` canlıdaki paketin listesidir (220 satır; sürüm 20261206004231).

Dayanak: Lokman, kart 6 Aralık 2026 06:33:19 UTC "Evet, siteye girsin" (53 m²); kart 06:41:46 UTC "Hayır, yalnız 53 m² eklensin" (80 ve 85 m² yenilenmez). Canlı kurulum onayı ayrıdır.

## Canlıdaki siteden farkı (sürüm 20261206004231)

| | Sayı | Açıklama |
|---|---|---|
| Aynı kalan dosya | 219 | 8 rehber (63 m² dahil) ve oyun canlıdaki paketten bayt bayt alındı |
| Değişen dosya | 1 | `index.html`: açılışa "53 m² 2+1" kartı gelir |
| Yeni dosya | 24 | `53m2/` klasörü (21 adım, ön onay paftası) |
| Silinen dosya | 0 | |

- Bilinmiyor: gerçek telefondaki görüntü (deneme başsız tarayıcıda yapıldı).

## Kurulum (Lokman'ın Mac'i; bu klasörde, Terminal'de) · yalnız açık onaydan sonra

DİKKAT: 2. adım canlı değişikliktir. Yalnız BİR KEZ koşulur. Eski sürüm silinmez.

1. Kuru koşu. Beklenen son satır: `== sonuç: kuru koşu bitti, hiçbir şey değişmedi`.
   `ssh portman-vps 'timeout 300 bash -s -- --dene' < rehber_kur.sh > rehber_dene_53m2.txt 2>&1`
2. Uygula. Beklenen son satır: `== sonuç: yayında https://rehber.portatifev.com/ · sürüm <zaman>`.
   `ssh portman-vps 'timeout 300 bash -s -- --uygula' < rehber_kur.sh > rehber_uygula_53m2.txt 2>&1`
3. Canlı denetim. Beklenen son satır: `SONUÇ: site paketle aynı`.
   `bash canli_denetim.sh SHA256SUMS > rehber_canli_denetim_53m2.txt 2>&1`
4. Yalnız sorun varsa geri al (63 m²'li sürüme, 20261206004231'e döner):
   `ssh portman-vps 'timeout 300 bash -s -- --geri' < rehber_kur.sh > rehber_geri_53m2.txt 2>&1`

Kurulumdan önceki canlı denetim (`bash canli_denetim.sh onceki_SHA256SUMS`) taşıma sırasında koşulur.

## Sonraki ekleme

`--onceki` bu klasörün `rehber_kur.sh`'si olur; `rehberler.json › sabit_paket` kurulan sürüm ve `b5bbc102…eb91` ile güncellenir, `53m2` satırı `"sabit": true` olur.
