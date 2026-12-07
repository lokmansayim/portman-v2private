# rehber.portatifev.com · 63 m² 2+1 rehberin 510 parçalı hâle yenilenmesi (7 Aralık 2026)

**DURUM (7 Aralık 2026 09:45 UTC): PAKET HAZIR, KURULMADI.**

Kaynak: `main` ef91722 (PR #383; 63 m² mühürlü 510 parçalı hâl PR #381, M-22, D-212, D-213).
Komut: `python -m araclar.paket.site <çıktı> --npm <three 0.160.0, fontsource 5.1.0 ×3> --esbuild <esbuild 0.24.0> --onceki <2026-12-06_53m2_site/rehber_kur.sh>` (7 Aralık 2026 09:40 UTC).
Paket: 244 dosya; paket sha256 `25df7d32102aefc6369eb08584f07ece5a6f4ee93a242660318fdd6f270499d2`.
`rehber_kur.sh` sha256 `c4db014f9d21083b5dc656281daae833b76755f72a1772f833dbb7a7ebc2c727`.
`SHA256SUMS` sha256 `9f7d01be4f79224e7f29ca862be8533fd1890496d2ada6cbf2831cf02524dbae` (244 satır). `onceki_SHA256SUMS` canlıdaki paketin listesidir (244 satır; sürüm 20261206120758).

Dayanak: Lokman, 7 Aralık 2026 05:19:51 UTC "canlıdakini 63 m² 510 parçalı ile değiştirebilir miyiz"; 05:20:59 UTC "Mühürlü, kurallı, kodlu en son onayladığım halini canlıya alacağız yanlış olmasın"; kart 05:20:46 UTC "Hayır, yalnız 63 m2 değişsin" (71 m² bekler).

## Canlıdaki siteden farkı (sürüm 20261206120758)

| | Sayı | Açıklama |
|---|---|---|
| Aynı kalan dosya | 242 | 8 rehber ve oyun canlıdaki paketten bayt bayt alındı; 63 m² evin öteki dosyaları aynı |
| Değişen dosya | 2 | `63m2/index.html` (510 parça, 20 adım) ve `63m2/gorsel/kapak.jpg` |
| Yeni dosya | 0 | |
| Silinen dosya | 0 | |

- Kıyas: 63 m² sayfası mühür kaydıyla aynı (hedef testi ve kubbe testi 6 geçti). Tarayıcı denemesi masaüstü ve telefon: bulgu yok, 510 parça (`tarayici_denemesi.txt`, `ekran/`).
- Bilinmiyor: gerçek telefondaki görüntü (deneme başsız tarayıcıda yapıldı).

## Kurulum (Lokman'ın Mac'i; bu klasörde, Terminal'de)

DİKKAT: 2. adım canlı değişikliktir. Yalnız BİR KEZ koşulur. Eski sürüm silinmez.

1. Kuru koşu. Beklenen son satır: `== sonuç: kuru koşu bitti, hiçbir şey değişmedi`.
   `ssh portman-vps 'timeout 300 bash -s -- --dene' < rehber_kur.sh > rehber_dene_63m2_510.txt 2>&1`
2. Uygula. Beklenen son satır: `== sonuç: yayında https://rehber.portatifev.com/ · sürüm <zaman>`.
   `ssh portman-vps 'timeout 300 bash -s -- --uygula' < rehber_kur.sh > rehber_uygula_63m2_510.txt 2>&1`
3. Canlı denetim. Beklenen son satır: `SONUÇ: site paketle aynı`.
   `bash canli_denetim.sh SHA256SUMS > rehber_canli_denetim_63m2_510.txt 2>&1`
4. Yalnız sorun varsa geri al (468 parçalı 63 m²'li sürüme, 20261206120758'e döner):
   `ssh portman-vps 'timeout 300 bash -s -- --geri' < rehber_kur.sh > rehber_geri_63m2_510.txt 2>&1`

## Sonraki ekleme

`--onceki` bu klasörün `rehber_kur.sh`'si olur; `rehberler.json › sabit_paket` kurulan sürüm ve `25df7d32…99d2` ile güncellenir, `63m2` satırı yeniden `"sabit": true` olur.
