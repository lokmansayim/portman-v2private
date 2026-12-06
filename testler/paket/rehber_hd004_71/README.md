# Montaj rehberinin hedef örneği: 71 m² 2+1 (68,56 m² brüt), 6 Aralık 2026 onayı (D-210; D-28 madde 2)

| | |
|---|---|
| Örnek | 71 m² 2+1 evin (disk arşivi HD-004) montaj rehberi: 20 adım ve bitmiş bina, 508 parça. Mahyası y yönünde ana çatı (7 makas), önde paralel cumba (1 cumba makası), gömme verandada tek eğimli panel (üstü duvar üstünün 20 cm altında, tek kolon, ön ve yan kiriş panelin altında) |
| Onay | Lokman, 6 Aralık 2026 05:37:19 UTC, düz yazı: "onaylıyorum" (yedinci taslağa; 05:26 UTC'de gönderildi). Önceki sözler ve kartlar `KARARLAR/D-210.md`'de |
| Onaylanan dosya | Proje dosyaları `Montaj_Rehberleri/2026-12-05_71m2_2+1_TASLAK_r2/71m2_2+1_montaj_rehberi_TASLAK_r7.html` (sha256 `5711b37c4082c11680e9f9acee38f2da5d2c1860050dbdcf962b4dd0060b18b5`; dalın `7a6b855` kodundan, komutta kod `HD-05`). Hedef sayfa aynı girdiyle, güncel `main` dala alındıktan sonra, kod `HD-04` ile üretildi (sha256 `596cb733a56949f08af52a042ef1aca71de214dd6bac77902aa1299a8292dc41`). İki sayfanın izi kıyaslandı: 508 parçanın hepsi aynı; tek fark genel bakış yazısındaki kod (`HD-05` → `HD-04`) |
| Yenileme (D-211, D-02) | Lokman, 6 Aralık 2026 08:11:13 UTC, önce ve sonra resminin "sonra" hâline: "doğrusu bu"; kart 08:11:22 UTC, soru "Seçin: verandanın kirişleri üstündeki saçak omegası hangi kesitle çizilsin?": "Sonra: ayaklı ve dudaklı kesit". Kirişlerin üstündeki 2 saçak omegası (ön kiriş, yan kiriş) duvardaki saçak omegasının kesitiyle çizilir. İz yeniden alındı (6 Aralık 2026 08:15 UTC): 508 parçanın 506'sı önceki izle aynı; 2 parçada yalnız biçim izi değişti. Yeni hedef sayfa sha256 `a7f4e5abe54bfc7d234be6fecaf5b4e5446ca9695d7c5365db8f9509d7664f41` (önceki hedef sayfa `596cb733a56949f08af52a042ef1aca71de214dd6bac77902aa1299a8292dc41`) |
| Girdi | `araclar/paket/girdi/HD004_r01_rehber.json` |
| Komut | `python -m araclar.paket HD-04 <çıktı> --is-emri araclar/paket/girdi/HD004_r01_rehber.json` |
| Beklenen çıktı | `iz.json`: hedef sayfanın izi (`python -m araclar.paket.rehber.iz <rehber.html> <iz.json>`, 6 Aralık 2026 05:40 UTC) |
| Kıyas | `testler/paket/test_rehber_hd004_onayli.py::test_rehberin_butunu_onayli_ornek`: komut → sayfa → iz = `iz.json`. Eşik: fark 0 |
| İzin kapsamadığı | Evin altındaki ön onay sayfası; paketin öteki dosyaları (liste, çizim, montaj paftası); rehber sitesindeki sayfa |
| Bilinen açıklar (Lokman'a 6 Aralık 05:15 ve 05:26 UTC'de söylendi) | Yükleme listesi verandanın trapez sacını ve Z damlalığını saymıyor (rehberde "listede satırı yok"). Kiriş üstündeki saçak omegasının sade kesiti D-211 ile kapandı. Rehberin başlığı komuttaki kodu yazar; evin adı site kaydında verilir |
| Değişme yolu | Yalnız Lokman'ın onayı ve gerekçeli kararla (D-02); testi geçirmek için iz yeniden alınmaz |
