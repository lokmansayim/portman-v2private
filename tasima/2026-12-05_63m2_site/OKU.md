# rehber.portatifev.com · mühürlü 63 m² 2+1 rehberin eklenmesi (5 Aralık 2026)

**DURUM (5 Aralık 2026 21:20 UTC): PAKET HAZIR, KURULMADI.** Kurulum Lokman'ın açık canlı onayını bekler. Onay gelmeden hiçbir adım koşulmaz.

Kaynak: `main` b86aa33 (PR #368; PR #360 mühürlü 63 m² rehber, M-22).
Komut: `python -m araclar.paket.site <çıktı> --npm <three 0.160.0, fontsource 5.1.0 ×3> --esbuild <esbuild 0.24.0> --onceki <2026-11-21_80m2_sundurma_site/rehber_kur.sh>` (5 Aralık 2026 21:08 UTC).
Paket: 220 dosya; paket sha256 `c5887210650d78d06c140801126d334dc2df6f10240376aa38e9678f7614c93b`.
`rehber_kur.sh` sha256 `1848289e580ac19657dbb463ddac320328767f512e9a6ec973d0f1c4beba416b`.
`SHA256SUMS` sha256 `0aa935c33ff572581c86bf9d291ea103e5b11aa458245a89cf4991f3bd6417d3` (220 satır). `onceki_SHA256SUMS` canlıdaki paketin listesidir (196 satır).
63 m² ham sayfası mühürlü izle aynı: sha256 `dc137a8f6a88efaec64dc6b0369108666622bb30f8849e4c6e00c8c7d4638a36`.

Dayanak: Lokman, 5 Aralık 2026 09:20:15 UTC "hepsini onaylıyorum mühürle" (rehber, D-200); 10:24:50 UTC "sadece mühürlü 63 m²'yi canlıya alalım"; kart 21:07:02 UTC "Yalnız 63 m²". Canlı kurulum onayı ayrıdır.

## Canlıdaki siteden farkı (sürüm 20261121221042)

| | Sayı | Açıklama |
|---|---|---|
| Aynı kalan dosya | 195 | Öteki 7 rehber ve oyun canlıdaki paketten bayt bayt alındı |
| Değişen dosya | 1 | `index.html`: açılışa "63 m² 2+1" kartı gelir |
| Yeni dosya | 24 | `63m2/` klasörü (20 adım, 468 parça, ön onay paftası) |
| Silinen dosya | 0 | |

- 53 m² rehberi bu pakette yok (kayıtta `yayinda`: false).
- Bilinmiyor: gerçek telefondaki görüntü (deneme başsız tarayıcıda yapıldı).
- Bu klasör 2 Aralık klasörünün (`2026-12-02_63m2_site/`) yerini alır; o paket KURULMAZ.

## Kurulum (Lokman'ın Mac'i; bu klasörde, Terminal'de) · yalnız açık onaydan sonra

DİKKAT: 3. adım canlı değişikliktir. Eski sürüm silinmez. Geri dönüş 5. adımdadır.

1. Canlı hâlâ eski paket mi? Beklenen son satır: `SONUÇ: site paketle aynı`.
   `bash canli_denetim.sh onceki_SHA256SUMS > rehber_canli_once_63m2.txt 2>&1`
2. Kuru koşu. Beklenen son satır: `== sonuç: kuru koşu bitti, hiçbir şey değişmedi`.
   `ssh portman-vps 'timeout 300 bash -s -- --dene' < rehber_kur.sh > rehber_dene_63m2.txt 2>&1`
3. Uygula. Beklenen son satır: `== sonuç: yayında https://rehber.portatifev.com/ · sürüm <zaman>`.
   `ssh portman-vps 'timeout 300 bash -s -- --uygula' < rehber_kur.sh > rehber_uygula_63m2.txt 2>&1`
4. Canlı denetim. Beklenen son satır: `SONUÇ: site paketle aynı`.
   `bash canli_denetim.sh SHA256SUMS > rehber_canli_denetim_63m2.txt 2>&1`
5. Yalnız sorun varsa geri al (20261121221042'ye döner):
   `ssh portman-vps 'timeout 300 bash -s -- --geri' < rehber_kur.sh > rehber_geri_63m2.txt 2>&1`

1. adım "FARK VAR" derse dur; 2. adıma geçme. Çıktı dosyaları bu klasörde kalır; sohbet okur.

## Sonraki ekleme

`--onceki` bu klasörün `rehber_kur.sh`'si olur; `rehberler.json › sabit_paket` kurulan sürüm ve `c5887210…c93b` ile güncellenir, `63m2` satırı `"sabit": true` olur.
