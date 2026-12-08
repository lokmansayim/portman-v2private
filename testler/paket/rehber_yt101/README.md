# Montaj rehberinin hedef örneği: Yakup Toyran 101 m² (100,36 m² brüt), 8 Aralık 2026 onayı (D-229; D-28 madde 2)

| | |
|---|---|
| Örnek | Yakup Toyran 101 m² evin montaj rehberi: 23 adım ve bitmiş bina, 603 parça. Çapraz cumba şerit çatı, ön cephede kubbe, köşeyi dönen veranda paneli (D-209); veranda panelinde panel sıfır saçak sacı ve sundurma yan kapama |
| Onay | Lokman, kart 8 Aralık 2026 11:32:49 UTC, soru "Yakup Toyran 101 m2 montaj rehberinin tamamını onaylıyor musunuz?": "Onaylıyorum". Panel sıfır saçak sacı ayrıca 11:32:09 UTC "onaylıyorum". Sözler `KARARLAR/D-229.md`'de, önceki günlerinkiler `docs/is_emirleri/BK-116.md`'de |
| Onaylanan dosya | Proje dosyaları `Montaj_Rehberleri/2026-12-07_101m2_Yakup_Toyran_TASLAK_r4/YT-01_montaj_rehberi_TASLAK_r4.html` (sha256 `344465758f2ab7afeb9c5aa51dcc8d9f365f44e424b8dad9e1ed8dfc6ef0c15c`; dalın `db61559e` kodundan). Hedef sayfa güncel `main` dala alındıktan sonra repo girdisiyle üretildi: bayt bayt aynı (aynı sha256) |
| Girdi | `araclar/paket/girdi/YT101_r01_rehber.json` |
| Komut | `python -m araclar.paket YT-01 <çıktı> --is-emri araclar/paket/girdi/YT101_r01_rehber.json --tavan ters` |
| Beklenen çıktı | `iz.json`: hedef sayfanın izi (`python -m araclar.paket.rehber.iz <rehber.html> <iz.json>`, 8 Aralık 2026) |
| Kıyas | `testler/paket/test_rehber_yt101_onayli.py::test_rehberin_butunu_onayli_ornek`: komut → sayfa → iz = `iz.json`. Eşik: fark 0 |
| İzin kapsamadığı | Evin altındaki ön onay sayfası; paketin öteki dosyaları (liste, çizim, montaj paftası); rehber sitesindeki sayfa |
| Bilinen açıklar | Yükleme listesi veranda panelinin saclarını saymıyor (rehberde "listede satırı yok"). Çakışma denetimi (`cakisma.js`) 37 parçadan 1 bulgu verir: sol ön köşede ana çatı sol kalkanının alın sacı, çapraz cumbanın sol deresinin ucuna ve dere içi ters mahyasına giriyor (onaylanan sayfada da var). Kural dosyasına satır yok (Lokman "kurala girsin" demedi, D-216) |
| Değişme yolu | Yalnız Lokman'ın onayı ve gerekçeli kararla (D-02); testi geçirmek için iz yeniden alınmaz |
