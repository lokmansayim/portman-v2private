# Montaj rehberinin hedef örneği: Kerimoğlu 54 m² (53,31 m² brüt), 2 Aralık 2026 onayı (D-199; D-28 madde 2)

| | |
|---|---|
| Örnek | Kerimoğlu 54 m² evin (TK-14) montaj rehberi: 21 adım ve bitmiş bina, 384 parça. Mahyası y yönünde ana çatı, sağ cephede çıkıntılı çapraz cumba (6 ana makas + 4 cumba makası + 1 yavru makas), gömme verandanın tek eğimli paneli (D-193, D-198: panel üstü 230, kolon 191,2 cm; trapez sac, Z damlalık, mastik, saçak sacı, kapama) |
| Onay | Lokman, 2 Aralık 2026 05:03:53 UTC, düz yazı: "seni takdir ettim gittikçe daha iyi iş çıkartıyorsun hemen yayımlayalım". Kart 05:07:36 UTC, soru "Kerimoğlu rehberi sitede hangi adla yayımlansın?", seçim "Onaylıyorum, adı 53 m2 2+1" (seçeneğin açıklaması: "21 adımlı rehber onaylı hedef olur. Başlık brüt alanla yazar: ev 53,31 m² brüt.") |
| Onaylanan dosya | `TK-14_montaj_rehberi.html`, `main` `03e59180`'den aşağıdaki komutla üretildi (sha256 `0bc89b11898b3be8a461f04b4c9d150711a256a5d4e0b60b48f4589c5c7df5ca`). Lokman'ın 1 Aralık 2026 22:44 UTC'de gördüğü taslakla bayt bayt aynı (proje dosyaları `Cizim_Okuma_Kerimoglu/rehber_taslak/`: sayfa ve 21 adımın dört ekran görüntüsü) |
| Girdi | `araclar/paket/girdi/TK14_r12_rehber.json` (teklifin İş Emri r11 + `duvar_alti_cm: 20` + cumbanın `makas_yerleri_cm`'si) |
| Komut | `python -m araclar.paket TK-14 <çıktı> --is-emri araclar/paket/girdi/TK14_r12_rehber.json` |
| Beklenen çıktı | `iz.json`: onaylanan sayfanın izi (`python -m araclar.paket.rehber.iz <rehber.html> <iz.json>`, 2 Aralık 2026 05:05 UTC) |
| Kıyas | `testler/paket/test_rehber_tk14_onayli.py::test_rehberin_butunu_onayli_ornek`: komut → sayfa → iz = `iz.json`. Eşik: fark 0 |
| İzin kapsamadığı | Evin altındaki ön onay sayfası; paketin öteki dosyaları (liste, çizim, montaj paftası); rehber sitesindeki sayfa |
| Bilinen açıklar (Lokman'a 1 Aralık 22:44 ve 2 Aralık 00:58 UTC'de söylendi) | Arka kalkanın cumba köşesinde alın sacı ve Z yavru makasa birkaç cm giriyor. Yükleme listesi verandaya trapez sac ve damlalık satırı yazmıyor (rehberde "listede satırı yok"); kolon L 2500, yavru makas L 4515 × 5 yazıyor |
| Değişme yolu | Yalnız Lokman'ın onayı ve gerekçeli kararla (D-02); testi geçirmek için iz yeniden alınmaz |
| Yeniden alınışlar | Yok |
