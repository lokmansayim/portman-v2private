-- İE-52 · 013: arsanın konumu evin (proje) kaydında: {"enlem", "boylam", "ad", "adres", "mesaj_id"}. Bayi yeniden gönderirse son konum durur;
-- öncekiler konuşmadaki mesajlardadır. Ayar `konum_isteme` kapalıyken de bayinin kendiliğinden gönderdiği konum yazılır.
-- YALNIZ EKLER (docs/is_emirleri/IE-06.md › Sürüm kuralı; .claude/rules/kanal-vps.md): önceki sürümün kodu bu şemada çalışır. İfade tekrar
-- koşulabilir. Uygulandıktan sonra bu dosya değiştirilmez; sonraki değişiklik 014_… olur.

ALTER TABLE projeler ADD COLUMN IF NOT EXISTS konum jsonb;
