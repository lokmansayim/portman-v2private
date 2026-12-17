# Montaj rehberinin hedef örneği: 85 m² 2+1 katalog evi (82,91 m² brüt), 17 Aralık 2026 onayı (D-246; D-28 madde 2)

| | |
|---|---|
| Örnek | 85 m² 2+1 katalog evinin (P8501 r07) montaj rehberi: 21 adım ve bitmiş bina, 578 parça. Beşik ana çatı + ön çapraz cumba, ana makaslar cumba makasının arkasından, veranda kirişi 37,5 cm içeride (D-237), asma tavan, trapez sac, 180/180 pencereler üç bölmeli (D-238), derinlikli çelik kapı ve 63 m² rehber düzeltmeleri (D-241) |
| Onay | Lokman, 17 Aralık 2026 19:36:11 UTC, düz yazı: "onaylıyorum" (canlı sayfaya, `rehber.portatifev.com/85m2/`; soru 16:50 UTC: "çelik kapıya, yazılara ve pencerelere bakın. Uygunsa \"onaylıyorum\" yazın"). Önceki sözler `KARARLAR/D-238.md` ve `KARARLAR/D-241.md`'de |
| Onaylanan sayfa | Rehber sitesinin 20261217193506 sürümündeki `85m2/index.html` (site paketi sha256 `67c55f3c…3bfc`; `main` ed11e3db'den). Hedef sayfa güncel `main` (eb32ee17) ile aynı girdiden üretildi (sha256 `ff39d4aae49fcfef1b27da927ea4893ed902973870ee1173c4d2777dc89cbb4c`); arada rehber koduna yalnız 63 m² evin Dış Renkler sekmesi girdi (D-242, D-245; bu evde kapalı). Rehber sitesindeki sayfa sabittir, bu izle bayt kıyası yapılmaz |
| Girdi | `araclar/paket/girdi/P8501_r07_rehber.json` = `is_emri/P8501_r07.json` + `rehber` bloğu (63 m² 508 parçanın anahtarları + 37 m² rehberin üç anahtarı) + oda adı YAŞAMA ALANI |
| Komut | `python -m araclar.paket KP-85 <çıktı> --is-emri araclar/paket/girdi/P8501_r07_rehber.json` |
| Beklenen çıktı | `iz.json`: hedef sayfanın izi (`python -m araclar.paket.rehber.iz <rehber.html> <iz.json>`, 17 Aralık 2026 19:45 UTC) |
| Kıyas | `testler/paket/test_rehber_p8501_onayli.py::test_rehberin_butunu_onayli_ornek`: komut → sayfa → iz = `iz.json`. Eşik: fark 0 |
| İzin kapsamadığı | Evin altındaki ön onay sayfası; paketin öteki dosyaları (liste, çizim, montaj paftası); rehber sitesindeki sayfa |
| Bilinen noktalar | Ön onay planında 122,5 cm pano ölçüleri kapı yayıyla üst üste (eski; rehber izinin dışında). "PVC pencere 180/180" kartsız parça. Rehberin başlığı komuttaki kodu yazar |
| Kurala girmez | Lokman "kurala girsin" demedi (7 Aralık 2026 11:13:05 UTC sözü): bu onay `kurallar/` altına satır açmaz; yalnız bu evin hedefi |
| Değişme yolu | Yalnız Lokman'ın onayı ve gerekçeli kararla (D-02); testi geçirmek için iz yeniden alınmaz |
