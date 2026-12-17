# Montaj rehberinin hedef örneği: 37 m² 1+1 (Eren Aykut; 35,14 m² brüt), 16 Aralık 2026 onayı (D-239; D-28 madde 2)

| | |
|---|---|
| Örnek | 37 m² 1+1 evin (Eren Aykut showroom ikinci model, TK-20) montaj rehberi: 19 adım ve bitmiş bina, 354 parça. Beşik ana çatı (7 makas) + ön çapraz cumba (1 cumba makası, 1 yavru makas), ana makaslar cumba makasının arkasından, veranda kirişi 37,5 cm içeride (D-237), asma tavan, trapez sac |
| Onay | Lokman, 16 Aralık 2026 20:03:41 UTC, düz yazı: "onaylıyorum" (altıncı taslağa; 20:01 UTC'de gönderildi). Önceki sözler `KARARLAR/D-239.md`'de |
| Onaylanan dosya | Proje dosyaları `Montaj_Rehberleri/2026-12-16_37m2_Eren_Aykut_TASLAK_r06/01_37m2_montaj_rehberi_TASLAK_r06.html` (sha256 `c30473d06d345cd53cce144b805b18f2cf1f7c24bcf7b9d3235691481a840754`). Hedef sayfa güncel `main` (58f810c) dala alındıktan sonra aynı girdiyle üretildi (sha256 `28df550b8b124f812033f80da0b49301e258a2c2bedb429a2a271d977e98466c`). İki sayfanın izi kıyaslandı: 354 parçanın 352'si ve bütün adımlar aynı; 2 ters mahyanın yalnız biçim izi farklı: mahya hattındaki uzatma dış köşede yapılmaz, kanat 22 cm kalır (hakem `ters_mahya`; fark 0,6 mm, gözle görünmez). Lokman'a 16 Aralık 2026 20:35 UTC'de söylendi |
| Girdi | `araclar/paket/girdi/TK20_r04_rehber.json` = mühürlü teklifin İş Emri (r04) + `rehber` bloğu (63 m² 508 parçanın anahtarları + bu evin dört anahtarı) |
| Komut | `python -m araclar.paket TK-20 <çıktı> --is-emri araclar/paket/girdi/TK20_r04_rehber.json` |
| Beklenen çıktı | `iz.json`: hedef sayfanın izi (`python -m araclar.paket.rehber.iz <rehber.html> <iz.json>`, 16 Aralık 2026 20:10 UTC) |
| Kıyas | `testler/paket/test_rehber_tk20_onayli.py::test_rehberin_butunu_onayli_ornek`: komut → sayfa → iz = `iz.json`. Eşik: fark 0 |
| İzin kapsamadığı | Evin altındaki ön onay sayfası; paketin öteki dosyaları (liste, çizim, montaj paftası); rehber sitesindeki sayfa |
| Bilinen noktalar (Lokman'a 16 Aralık 19:15 ve 19:40 UTC'de söylendi) | Ana çatı sol kalkanının baş makas Z'si cumba makasına 4 noktada 1 mm'den az giriyor (M-17: veranda ve cumba köşesi açık konu). Trapez mahyanın hadveleri sacın hadvelerine geçer (onaylı mahya modeli, D-200). Rehberin başlığı komuttaki kodu yazar |
| Değişme yolu | Yalnız Lokman'ın onayı ve gerekçeli kararla (D-02); testi geçirmek için iz yeniden alınmaz |
