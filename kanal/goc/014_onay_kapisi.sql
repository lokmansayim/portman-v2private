-- İE-50 · 014: sondaki onay kapısı (kanal/onay_kapisi.py; Lokman, 26 Aralık 2026 20:33:26 ve 20:34:42 UTC). Bayi "Teklif iste" deyince plan
-- önce Lokman'a gider: Doğru | Düzelt | Mühendise gönder. Her revizyonun bir satırı vardır; düzeltilen planın yeni revizyonu yeni satırdır.
-- Kontroldeki plan kendi kaydında durur (plan_durumu): bayi bu arada başka eve geçebilir, düzeltilen plan "Doğru"dan önce ona görünmez.
-- YALNIZ EKLER (docs/is_emirleri/IE-06.md › Sürüm kuralı; .claude/rules/kanal-vps.md): önceki sürümün kodu bu şemada çalışır (tabloyu
-- bilmez). İfadeler tekrar koşulabilir. Uygulandıktan sonra bu dosya değiştirilmez; sonraki değişiklik 015_… olur.

CREATE TABLE IF NOT EXISTS onay_kapisi (
    id               bigserial PRIMARY KEY,
    is_emri_no       text NOT NULL,
    rev              int  NOT NULL,
    bayi             text NOT NULL,                               -- bayinin numarası (günlükte ve metinde maskeli ya da kodla)
    bayi_kod         text,
    bayi_rev         int  NOT NULL,                               -- bayinin gördüğü son revizyon
    duzeltme         boolean NOT NULL DEFAULT false,              -- Lokman'ın düzelttiği plan: "Doğru"ya kadar bayiye görünmez
    cipa_mesaj_id    text NOT NULL REFERENCES mesajlar(id),       -- bayinin "Teklif iste" mesajı: bayiye giden satırların çapası
    durum            text NOT NULL DEFAULT 'lokmanda'
                     CHECK (durum IN ('lokmanda', 'muhendiste', 'onaylandi', 'duzeltildi', 'degisti')),
    plan_durumu      jsonb NOT NULL,                              -- planın konuşması: bayinin gönderdiği ya da Lokman'ın düzelttiği hâl
    ozet             text NOT NULL DEFAULT '',                    -- Lokman'a giden metnin ev, çatı ve özellik satırları
    satir_id         text,                                        -- Lokman'a giden düğmeli satır (giden.id); pencere kapalıysa yeniden gider
    bekleyen         text CHECK (bekleyen IN ('patron_notu', 'muhendis_notu')),       -- sıradaki yazı kimin notu
    bekleyen_zamani  timestamptz,
    konusma          jsonb,                                       -- Lokman'ın düzeltmesi soru doğurduysa konuşmanın deneme kopyası
    muhendis         text,                                        -- soru gönderilen mühendis kartının numarası
    muhendis_cevabi  text,                                        -- 'uygun' ya da mühendisin notu
    olusturuldu      timestamptz NOT NULL DEFAULT now(),
    karar_zamani     timestamptz,
    UNIQUE (is_emri_no, rev)
);
CREATE INDEX IF NOT EXISTS onay_kapisi_acik ON onay_kapisi (durum, bekleyen);

-- "Planlarım"dan açılan eski plandan devam edilir (canlı, 27 Aralık 2026 01:28: istek öteki planı değiştiriyordu): planı üreten konuşmanın
-- taslağı planla birlikte durur (menu._plan). Eski satırlarda boş kalır; o planlar yalnız görüntülenir.
ALTER TABLE revizyonlar ADD COLUMN IF NOT EXISTS konusma jsonb;
