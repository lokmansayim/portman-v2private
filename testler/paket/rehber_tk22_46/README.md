# Montaj rehberinin hedef örneği: 46 m² ofis (Eren Aykut showroom, TK-22; 46,38 m² brüt), parapetli kırma çatı, 20 Aralık 2026 onayı (D-266; D-28 madde 2)

| | |
|---|---|
| Örnek | 46 m² ofisin (ofis, mescit, wc, depo, mutfak) montaj rehberi: 15 montaj adımı, 16. adım katmanlı 3B ve bitmiş bina, 208 parça. Parapetli kırma çatı %33: çatının çelik karkası orijinal üretim dosyasından (4 tam + 2 kesik makas, 6 kısa, 4 çapraz makas, 17 tavan paneli, 4 üçgen çatı paneli, 6 parapet çerçevesi), 22 aşık, iki parça özel büküm gizli dere (M-25), 4 iniş. Çatı örtüsü, çatı izolasyonu, parapet kaplaması ve tavan alçıpanı çizilmez |
| Onay | Lokman, 20 Aralık 2026 06:51:29 UTC, kart: "Onaylıyorum, hedef olsun" (soru: "Onaylıyor musunuz: 46 m2 ofis rehberinin bütünü bu hâliyle hedef olsun mu?"; seçeneğin metni: "16 adım ve 208 parçalık hâl hedef örnek olur. Testini yazar, birleştirmeye hazırlarım. İzolasyon, dere dizilimi ve dış duvar omegası sonra ayrı iş olur."). Öncesinde 06:50:48 UTC kart "Kırmızı kalsın, yalnız 16. adımda". Önceki sözler `KARARLAR/D-266.md`'de |
| Onaylanan dosya | Proje dosyaları `Montaj_Rehberleri/2026-12-19_46m2_ofis_parapet_TASLAK/TK22_montaj_rehberi_r06_TASLAK.html` (sha256 `f93761d3d0f5d50950195dc0771caee9d7af9aab87975effea1d7d8f8183b9de`). Hedef sayfa güncel `main` (927fd40) dala alındıktan sonra aynı girdiyle üretildi; sha256 aynı |
| Girdi | `araclar/paket/girdi/TK22_r02_rehber.json` = teklifin taslak İş Emri (r02) + `rehber` bloğu; kurallar `kurallar/rehber/parapet_cati.json` |
| Komut | `python -m araclar.paket TK-22 <çıktı> --is-emri araclar/paket/girdi/TK22_r02_rehber.json` |
| Beklenen çıktı | `iz.json`: hedef sayfanın izi (`python -m araclar.paket.rehber.iz <rehber.html> <iz.json>`, 20 Aralık 2026 07:00 UTC) |
| Kıyas | `testler/paket/test_rehber_tk22_onayli.py::test_rehberin_butunu_onayli_ornek`: komut → sayfa → iz = `iz.json`. Eşik: fark 0 |
| İzin kapsamadığı | Evin altındaki ön onay sayfası; 16. adımdaki boyama ve kutucukların davranışı (tarayıcıda denetlendi: kutucuk parçayı gizler, 15. adıma dönünce renk rehberin rengine döner); paketin öteki dosyaları; rehber sitesindeki sayfa |
| Bilinen noktalar (Lokman'a söylendi) | Kapı ve pencereler 16. adımda bir katmandır (kapı-pencere adımı silindi). Aşık 16. adımda camgöbeğidir (önizlemede aşık yoktu). Derenin parça dizilimi ve köşe birleşimi, dış duvar omegasının türü, çatı izolasyonunun yeri bilinmiyor; sonra ayrı iş. Yükleme listesi çatı örtüsünü trapez sac yazar (liste işi). Ev rehberli evlerin hakem listesine (`testler/paket/hakem/rehberli_evler.json`) girmedi: hakem testleri evin kart modelini kurar, kart modeli kırma çatıyı kurmuyor (İE-15 K5, K6); ayrı iş |
| Değişme yolu | Yalnız Lokman'ın onayı ve gerekçeli kararla (D-02); testi geçirmek için iz yeniden alınmaz |
