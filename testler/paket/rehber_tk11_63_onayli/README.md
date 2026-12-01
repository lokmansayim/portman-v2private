# Montaj rehberinin hedef örneği: Mehmet Kapaklı Tek 63 m², 1 Aralık 2026 onayı (D-196; D-28 madde 2)

| | |
|---|---|
| Örnek | Mehmet Kapaklı Tek 63 m² evin (TK-11) montaj rehberi: 20 adım ve bitmiş bina, 462 parça. Kubbe (M-21, D-181), verandanın saçak sacı ve deresi (D-187), çatı birleşimleri (D-189: kulaklı düz mahya, Z damlalık ve mastik, ters mahya) |
| Onay | Lokman, 1 Aralık 2026 15:41:50 UTC, düz yazı: "onaylıyorum" (mesaj `cmsg_01UAFvcnfVuTR1wfFux5fQPPYPzSnDWZiMhKenSyLJ3m28`). Soru, 15:37:12 UTC (mesaj `cmsg_01UAFvcnfVuTR1wfFux5fQPPUbxtiJnswhiGrok5BwYe1F`): "Rehberi açın: 63 m² montaj rehberi. Doğruysa "onaylıyorum" yazın." Sorunun altında yazanlar: "Rehberi birleşen son koddan ürettim."; "20 adım, 462 parça. Yeni yerler: adım 17 "Ters mahya"; adım 18'de kulaklı düz mahya, kırmızı Z damlalık ve mastik. Üç ekran görüntüsü ekte."; "Metal tahta çizili değil; yalnız yazıda ve listede. Kulak iki bükümlü çizili."; "Onayınızdan sonra siteye kurulum." Onay rehberin içeriği içindir; birleştirme ya da canlı kurulum onayı değildir |
| Önceki onaylar | 27 Kasım 2026 21:42:26 UTC, kart "Soru 18": "A: Onaylıyorum" (D-160; eski girdinin hedefi `testler/paket/rehber_tk11_63/`, 429 parça; aynen durur). Kubbe: 29 Kasım 2026 09:47 (M-21). Çatı birleşimlerinin eskizi: 1 Aralık 2026 11:43–11:44 UTC (D-189, 59–63. söz) |
| Onaylanan dosya | `TK-11_montaj_rehberi.html`, 1 Aralık 2026 15:32 UTC'de `main` `eb6f820f`'ten aşağıdaki komutla üretildi (sha256 `ff8e64586a66e6d1cb2e0aa9637b8931f30f06f1f4ccf8dca5c8eb3ce876878f`). Proje dosyalarında: `Teklif_Calisma/TK-11/rehber_r02_main_eb6f820/`. Lokman'ın gördüğü üç ekran görüntüsü aynı klasörde: `gorsel/` |
| Girdi | `araclar/paket/girdi/TK11_r02_rehber.json` (onaylı teklifin İş Emri r02 + çatı anahtarları + rehber seçimleri), tavan seçeneği `ters` |
| Komut | `python -m araclar.paket TK-11 <çıktı> --is-emri araclar/paket/girdi/TK11_r02_rehber.json --tavan ters` |
| Beklenen çıktı | `iz.json`: onaylanan sayfanın izi (`araclar/paket/rehber/iz.js`: her parçanın adımı, sırası, kartı, yazısı, dünya koordinatındaki köşelerinin izi; adımların metni, satırları, kamerası). `python -m araclar.paket.rehber.iz <rehber.html> <iz.json>` ile onaylanan dosyadan alındı (1 Aralık 2026 15:38 UTC) |
| Kıyas | `testler/paket/test_rehber_tk11_onayli.py::test_rehberin_butunu_onayli_ornek`: komut → sayfa → iz = `iz.json`. Eşik: fark 0. CI'da pytest parçalarında koşar (`.github/workflows/dogrulama.yml`; three.js ya da Playwright yoksa iş kırmızıdır) |
| İzin kapsamadığı | Evin altındaki ön onay sayfası (M-13; kendi hedef örneği `testler/paket/rehber_kagit/`). Paketin öteki dosyaları (liste, çizim, montaj paftası, bilgi dosyası). Rehber sitesindeki sayfa (iç notlar çıkar; `testler/paket/test_rehber_sitesi.py`) |
| Bilinmiyor | Metal tahtanın yeri (çizilmez). Düz mahyanın kanat eni (26 cm; `durum: varsayim`, kartta "gösterim" yazar). Çatı birleşimi hakeminin eşik sayıları (`kose_kirmasi_birlesimi.hakem`, `durum: oneri`): 15:37 sorusunda yazmıyordu |
| Değişme yolu | Yalnız Lokman'ın onayı ve gerekçeli kararla (D-02); testi geçirmek için iz yeniden alınmaz |
| Yeniden alınışlar | Yok |
