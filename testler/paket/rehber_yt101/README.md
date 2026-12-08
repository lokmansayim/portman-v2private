# Montaj rehberinin hedef örneği: Yakup Toyran 101 m² (100,36 m² brüt), 8 Aralık 2026 onayı (D-229; D-28 madde 2)

| | |
|---|---|
| Örnek | Yakup Toyran 101 m² evin montaj rehberi: 23 adım ve bitmiş bina, 603 parça. Çapraz cumba şerit çatı, ön cephede kubbe, köşeyi dönen veranda paneli (D-209); veranda panelinde panel sıfır saçak sacı ve sundurma yan kapama |
| Onay | Lokman, kart 8 Aralık 2026 11:32:49 UTC, soru "Yakup Toyran 101 m2 montaj rehberinin tamamını onaylıyor musunuz?": "Onaylıyorum". Panel sıfır saçak sacı ayrıca 11:32:09 UTC "onaylıyorum". Sözler `KARARLAR/D-229.md`'de, önceki günlerinkiler `docs/is_emirleri/BK-116.md`'de |
| Onaylanan dosya | Proje dosyaları `Montaj_Rehberleri/2026-12-07_101m2_Yakup_Toyran_TASLAK_r4/YT-01_montaj_rehberi_TASLAK_r4.html` (sha256 `344465758f2ab7afeb9c5aa51dcc8d9f365f44e424b8dad9e1ed8dfc6ef0c15c`; dalın `db61559e` kodundan). Hedef sayfa güncel `main` dala alındıktan sonra repo girdisiyle üretildi: bayt bayt aynı (aynı sha256) |
| Yenileme (D-231, D-02) | Lokman, kart 8 Aralık 2026 16:38:57 UTC, soru "Sol ön köşede dere ile alın sacı nasıl buluşsun?": "Dere 5 mm dışarı (öneri)". Girdiye `rehber.kose_deresi: "alin_onunde"` yazıldı. Ön çapraz cumba sol hattının deresi ve inişi 5 mm dışarı; öteki 601 parça aynı. Yeni hedef sayfa sha256 `720d6f0f59588765d6adde97f5043d05fdd541eaedad456c117fe982d7c8c6da` (gösterilen taslakla bayt bayt aynı). Çakışma denetiminde dere bulgusu kalktı; ters mahyanın ucu alın sacına 0,2 mm değiyor |
| Yenileme (D-232, D-02) | Lokman, kart 8 Aralık 2026 22:13:00 UTC, soru "Veranda sacları yükleme listesine tablodaki gibi yazılsın mı?": "Üçü de tablodaki gibi (öneri)". Listede panel sıfır saçak sacı 6, sundurma yan kapama 2, düz mahya (kırma hattı) L 2800 · 1; rehberde parçalar aynı, kimlik kartlarının "Liste" satırları yeni adlarla. Yeni hedef sayfa sha256 `6ac29db688c8cf1f514f7dc174d208d8e41cbf8995ac818b25dc1f133539b541` |
| Girdi | `araclar/paket/girdi/YT101_r01_rehber.json` |
| Komut | `python -m araclar.paket YT-01 <çıktı> --is-emri araclar/paket/girdi/YT101_r01_rehber.json --tavan ters` |
| Beklenen çıktı | `iz.json`: hedef sayfanın izi (`python -m araclar.paket.rehber.iz <rehber.html> <iz.json>`, 8 Aralık 2026) |
| Kıyas | `testler/paket/test_rehber_yt101_onayli.py::test_rehberin_butunu_onayli_ornek`: komut → sayfa → iz = `iz.json`. Eşik: fark 0 |
| İzin kapsamadığı | Evin altındaki ön onay sayfası; paketin öteki dosyaları (liste, çizim, montaj paftası); rehber sitesindeki sayfa |
| Bilinen açıklar | Çakışma denetimi (`cakisma.js`) 37 parçadan 1 bulgu verir: sol ön köşede dere içi ters mahyanın ucu alın sacına 0,2 mm değiyor (dere bulgusu D-231 ile kalktı). Kural dosyasına satır yok (Lokman "kurala girsin" demedi, D-216) |
| Değişme yolu | Yalnız Lokman'ın onayı ve gerekçeli kararla (D-02); testi geçirmek için iz yeniden alınmaz |
