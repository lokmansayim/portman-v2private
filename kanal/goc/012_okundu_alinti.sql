-- İE-49 · 012: "okundu" ve "yazıyor" bildiriminin kaydı (mesajlar) ve alıntılı cevabın kaydı (giden). İşi gönderici yapar (kanal/gonderici.py ›
-- okundu_bildir, GonderenMeta); WhatsApp anahtarı yalnız ondadır. Ayarlar `okundu_yaziyor` ve `alintili_cevap` kapalıyken bu alanlar boş kalır.
-- YALNIZ EKLER (docs/is_emirleri/IE-06.md › Sürüm kuralı; .claude/rules/kanal-vps.md): önceki sürümün kodu bu şemada çalışır. Her ifade tekrar
-- koşulabilir. Uygulandıktan sonra bu dosya değiştirilmez; sonraki değişiklik 013_… olur.

ALTER TABLE mesajlar ADD COLUMN IF NOT EXISTS okundu_bildirildi  timestamptz;                 -- Meta "okundu"yu kabul etti (bayide mavi tik)
ALTER TABLE mesajlar ADD COLUMN IF NOT EXISTS yaziyor_bildirildi timestamptz;                 -- son bildirim denemesi (başarısız deneme dahil)
ALTER TABLE mesajlar ADD COLUMN IF NOT EXISTS yaziyor_sayisi     int NOT NULL DEFAULT 0;      -- bildirim denemesi sayısı (tavan: Depo.YAZIYOR_EN_COK)
ALTER TABLE giden    ADD COLUMN IF NOT EXISTS alinti_id          text;                        -- cevabın alıntıladığı gelen mesaj (wamid)
