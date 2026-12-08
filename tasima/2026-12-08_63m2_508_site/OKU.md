# rehber.portatifev.com · 63 m² 2+1 rehberin 508 parçalı hâle yenilenmesi (8 Aralık 2026)

**DURUM (8 Aralık 2026 04:55 UTC): PAKET HAZIR, KURULMADI.**

Kaynak: `main` a5d4ff2 (PR #392; 63 m² mühürlü 508 parçalı hâl PR #389, #391; M-22, D-218, D-220).
Komut: `python -m araclar.paket.site <çıktı> --npm <three 0.160.0, fontsource 5.1.0 ×3> --esbuild <esbuild 0.24.0> --onceki <2026-12-07_63m2_510_site/rehber_kur.sh>` (8 Aralık 2026 04:50 UTC).
Paket: 244 dosya; paket sha256 `f5ef50543b3561845cf802ce0368397873b53cbf981d4c7c0e48d635c5111d92`.
`rehber_kur.sh` sha256 `c905b7fc94b4673ebfd439a3a15be409ae0e9686cfbaffff132fb51c88eb4442`.
`SHA256SUMS` sha256 `6c406bb2b469d5d15e2ab7548ba5cdf8746254c2dcbc11343a5b79396e5a342d` (244 satır). `onceki_SHA256SUMS` canlıdaki paketin listesidir (244 satır; sürüm 20261207131054).

Dayanak: Lokman, 7 Aralık 2026 21:50:51 UTC "… ayrıca canlıya alacağız koordinatöre bildir"; kart 21:58:32 UTC "Evet, canlıya kur" (soru: "Onaylayın: 63 m2 rehberin 508 parçalı son hâli canlı siteye kurulsun mu?").

## Canlıdaki siteden farkı (sürüm 20261207131054)

| | Sayı | Açıklama |
|---|---|---|
| Aynı kalan dosya | 241 | 8 rehber ve oyun canlıdaki paketten bayt bayt alındı; 63 m² evin öteki dosyaları aynı |
| Değişen dosya | 3 | `63m2/index.html` (508 parça, 20 adım), `63m2/gorsel/kapak.jpg`, `63m2/gorsel/onay_pafta.jpg` |
| Yeni dosya | 0 | |
| Silinen dosya | 0 | |

- Kıyas: 63 m² sayfası mühür kaydıyla aynı (hedef testi, kubbe testi ve site testleri 25 geçti). Tarayıcı denemesi masaüstü ve telefon: bulgu yok, 508 parça (`tarayici_denemesi.txt`, `ekran/`).
- Bilinmiyor: gerçek telefondaki görüntü. Sunucu resimleri 7 gün önbellekte tutturur: kapak ve ön onay paftası daha önce açılmış telefonda eski görünebilir (gizli sekme ya da adresin sonuna `?v=2`).

## Kurulum (Lokman'ın Mac'i; bu klasörde, Terminal'de)

DİKKAT: 2. adım canlı değişikliktir. Yalnız BİR KEZ koşulur. Eski sürüm silinmez.

1. Kuru koşu. Beklenen son satır: `== sonuç: kuru koşu bitti, hiçbir şey değişmedi`.
   `ssh portman-vps 'timeout 300 bash -s -- --dene' < rehber_kur.sh > rehber_dene_63m2_508.txt 2>&1`
2. Uygula. Beklenen son satır: `== sonuç: yayında https://rehber.portatifev.com/ · sürüm <zaman>`.
   `ssh portman-vps 'timeout 300 bash -s -- --uygula' < rehber_kur.sh > rehber_uygula_63m2_508.txt 2>&1`
3. Canlı denetim. Beklenen son satır: `SONUÇ: site paketle aynı`.
   `bash canli_denetim.sh SHA256SUMS > rehber_canli_denetim_63m2_508.txt 2>&1`
4. Yalnız sorun varsa geri al (510 parçalı sürüme, 20261207131054'e döner):
   `ssh portman-vps 'timeout 300 bash -s -- --geri' < rehber_kur.sh > rehber_geri_63m2_508.txt 2>&1`

## Sonraki ekleme

`--onceki` bu klasörün `rehber_kur.sh`'si olur; `rehberler.json › sabit_paket` kurulan sürüm ve `f5ef5054…1d92` ile güncellenir, `63m2` satırı yeniden `"sabit": true` olur.
