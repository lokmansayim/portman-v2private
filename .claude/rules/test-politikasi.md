# Test politikası (her oturumda geçerli)

- Testler davranışın değişmediğini söyler, planın doğru olduğunu değil. "Çalışıyor" ancak tarihli kanıtla yazılır (komut + sonuç).
- Üç katman: Beyin harness (22 vaka, LLM çağrısı yok) · referans gerilemesi (`testler/referans/dogrula.py`; sonuç AYNI/FARKLI) · pytest (`testler/`; Postgres yoksa kalıcı akış atlanır).
- `motor/` (genel motor `motor/genel/` dahil), `beyin/`, `kanal/` ya da `kurallar/` değiştiyse kapanışta tam doğrulama (`bash araclar/ortam_kur.sh --dogrula`); yalnız belge/ayar değiştiyse `dogrula.py --hizli` yeter.
- Referans girdiler (`is_emri/`, `ref_katalog/`, `ref_yan/`, `beyin/veri/`; 23 dosya; İE-08'den beri `modeller/*.json` ve `kurallar/` setleri, çizim seti, seçenekler, bayi örneği) ve 22 harness vakası değişmez; yeni vaka yalnız sona eklenir (aynı göndericinin vakaları durumu paylaşır).
- Akışa özgü test ayrıntıları (genel motor altın testleri, çelik revizyonu, D-11 düzenlenebilir çıktılar, çelik bayi akışı, BK-09, model atölyesi) `.claude/rules/test-ayrintilari.md`'dedir; Claude `motor/`, `beyin/`, `kanal/`, `testler/`, `modeller/`, `kurallar/`, `araclar/` ya da `denetim/` altında çalışırken kendiliğinden yükler, öteki ajanlar elle okur.
- Harness'i kanıt için `harness.main(durum_dir=<geçici>, rapor_yaz=False)` ile koş: `python -m beyin.harness` izlenen `beyin/testler/` dosyalarını yazar.
- Referans yeniden dondurma (`dogrula.py --dondur --gerekce … --karar …`) `KARARLAR/` altında var olan bir karara dayanır; yalnız testi geçirmek için yapılmaz (D-02).
- `denetim/kos.py` depo kökünde doğrudan koşulmaz; `dogrula.py` üzerinden koşulur (`deneme/` ve `testler/` olmadan geçici kopyada).
- Bilinen fark yok (İE-08, 12.10.2026'dan beri): sır taramasının `vps/kapi_d_dogrula.sh:25` yanlış pozitifi `kos.py`'de beklenen bulgudur, telefon deseni ondalıkları numara sanmaz (`testler/test_sir_taramasi.py`). `dogrula.py` "fark yok" demeli; herhangi bir FARKLI varsa iş kapanmaz.
- Testi geçirmek için test gevşetilmez; bir vaka değişecekse gerekçesi iş emri belgesine yazılır ve incelemede ayrıca gösterilir.

## Bayi sohbeti: akış önce, kelime avı yok (D-286; Lokman, 27 Aralık 2026)

Lokman, 05:29:33 UTC: "yine 7,8 tur döngüye girmiştin günlerce sürmüştü biz her kelimenin varyasyonunu bulamayız". 05:28:46: "biz bayi ne isteyebilirden ziyade biz bayiye nasıl kullanacağını göstermemiz lazım".

- Bir bayi cümlesi okunamadı diye yeni kelime kuralı (regex, söz listesi) yazılmaz ve tur açılmaz. Bot okuyamadığını söyler, bulunulan adımın düğmesini, formunu ya da kartını gösterir.
- Canlı WhatsApp denemesi akışın adımlarını sınar (form, kart, düğme, resim; adım başına bir geçiş), cümle çeşitlerini değil. Sonuç adım tablosuyla yazılır, mesaj sayısıyla değil.
- Kelime kuralı yalnız iki yerde düzeltilir: yanlış onay ya da iptal sayılan söz, yanlış çizdiren söz. İkisinde de önce Lokman'a tek satırla yazılır.
- Aynı konuda 2. tur ilerleme getirmediyse durulur (D-183 madde 3): akış daraltılır, yeni söz eklenmez.
