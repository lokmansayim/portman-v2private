# rehber.portatifev.com · 85 m² 2+1 rehberin yenilenmesi (17 Aralık 2026)

**DURUM: KURULMADI. Kurulum Lokman'ın Mac'inden, aşağıdaki 3 komutla.**

Kaynak: `main` 39ef7853 (PR #413; BK-138, D-241; BK-135, D-238). 85 m² rehber: 578 parça, 22 adım.
Komut: `python -m araclar.paket.site <çıktı> --npm <three 0.160.0, fontsource 5.1.0 ×3> --esbuild <esbuild 0.24.0> --onceki <2026-12-17_37m2_site/rehber_kur.sh>`.
Paket: 316 dosya; paket sha256 `1cbb031ed0ed30319b1db4f4f21faca43b4568cb4a3f80d4cdbc338ed4ebf0c5`.
`rehber_kur.sh` sha256 `f39a2dbcbc6e72b5e029f4d1504dcf8c36b7183dd39ccbd56fccf171052bfe70`.
`SHA256SUMS` sha256 `81998182e7e5e24a0a789be99cb30c7027da17388fe9243b7bce7335b31142dd`. `onceki_SHA256SUMS` canlıdaki paketin listesidir (sürüm 20261217084111).

Dayanak: Lokman, 17 Aralık 2026 08:23:22 UTC "85 m² yi canlıda düzeltmemişsin düzeltir misin?"; 08:46:15 UTC "çelik kapı var yazılar var yani bayağı eksiğin var 63 m² neyi mühürlediysek baştan sona uygula bir daha bir daha bana sorma zaman kaybettirme".

## Canlıdaki siteden farkı (sürüm 20261217084111)

| | Sayı | Açıklama |
|---|---|---|
| Aynı kalan dosya | 313 | 11 rehber, oyun ve ana sayfa canlıdaki paketten bayt bayt |
| Değişen dosya | 3 | `85m2/index.html`, kapak resmi, ön onay paftası |
| Yeni / silinen dosya | 0 | |

- 85 m² rehber 576 → 578 parça: 180/180 pencereler sabit 60 + açılır 60 + sabit 60; derinlikli çelik kapı; 63 m² rehber düzeltmeleri; oda adı "Yaşama alanı".
- Tarayıcı denemesi masaüstü ve telefon: bulgu yok, 578 parça, 578 kartlı (`ekran/`).
- Bilinmiyor: gerçek telefondaki görüntü. Sayfa önbellekte eski görünürse gizli sekme ya da adresin sonuna `?v=2`.

## Kurulum (Lokman'ın Mac'i; bu klasörde, Terminal'de)

DİKKAT: 2. adım canlı değişikliktir. Yalnız BİR KEZ koşulur. Eski sürüm silinmez.

1. Kuru koşu. Beklenen son satır: `== sonuç: kuru koşu bitti, hiçbir şey değişmedi`.
   `ssh portman-vps 'timeout 300 bash -s -- --dene' < rehber_kur.sh > rehber_dene_85m2.txt 2>&1`
2. Uygula. Beklenen son satır: `== sonuç: yayında https://rehber.portatifev.com/ · sürüm <zaman>`.
   `ssh portman-vps 'timeout 300 bash -s -- --uygula' < rehber_kur.sh > rehber_uygula_85m2.txt 2>&1`
3. Canlı denetim. Beklenen son satır: `SONUÇ: site paketle aynı`.
   `bash canli_denetim.sh SHA256SUMS > rehber_canli_denetim_85m2.txt 2>&1`
4. Yalnız sorun varsa geri al (20261217084111'e döner):
   `ssh portman-vps 'timeout 300 bash -s -- --geri' < rehber_kur.sh > rehber_geri_85m2.txt 2>&1`

## Sonraki ekleme

`--onceki` bu klasörün `rehber_kur.sh`'si olur; `rehberler.json › sabit_paket` kurulan sürüm ve `1cbb031e…f0c5` ile güncellenir, `85m2` satırı `"sabit": true` olur.
