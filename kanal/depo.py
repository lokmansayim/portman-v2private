"""İE-02 · Postgres deposu: mesaj, iş, konuşma, soru, proje, revizyon ve giden kayıtları.

Kurallar (docs/is_emirleri/IE-02.md):
  - Mesaj ve iş aynı ifadede yazılır; WhatsApp kimliği benzersiz (tekrar/eşzamanlı mesaj ikinci iş doğurmaz).
  - İş kiralanarak alınır; bir göndericinin en eski bitmemiş işi, o göndericinin başka işi işlenmiyorsa alınır.
  - Konuşma, soru kaydı, revizyon, giden satırlar ve işin bitişi tek işlemde yazılır; konuşma okunduğu sürümle yazılır.
  - Kirası dolan iş en çok EN_COK_DENEME kez yeniden alınır (D-03); sonra başarısız sayılır, bayiye ve Patron'a bildirim yazılır.
  - Giden satır 'gonderiliyor' iken süreç düşerse ya da sonuç belirsizse 'belirsiz' olur; otomatik yeniden gönderilmez.
Bu modül WhatsApp'a ya da LLM'e bağlanmaz. Sır tutmaz: bağlantı adresi PORTMAN_PG_DSN ortam değişkeninden gelir.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

GOC_DIR = Path(__file__).resolve().parent / "goc"
KIRA_SN = 600                 # worker.STALE_S ile aynı: bu süre ilerlemeyen iş sahipsiz sayılır
EN_COK_DENEME = 3             # D-03: kirası dolan iş en çok bu kadar kez alınır
GONDERIM_ZAMAN_ASIMI_SN = 600 # 'gonderiliyor' bu süreden eskiyse 'belirsiz' (feature.php PM_KANAL_STALE ile aynı yaklaşım)
# Planı üreten konuşmanın planla birlikte saklanan alanları (İE-50, göç 014): bayi eski planı açınca konuşma buradan sürer.
KONUSMA_ALANLARI = ("taslak", "plan_taslagi", "plan_kaynagi", "revizyon", "uretilen_plan", "uretilen_planlar", "cati_secilen", "yapilamayan", "talebe_yazilan",
                    "musteri_karti", "cizim_okuma")
ESKI_TASLAK_SORUSU = "yeni_mi_degisiklik"   # beyin/karar.py ile aynı ad
ESKI_SORU_SN = 24 * 3600                    # beyin/karar.py ile aynı süre
HATA_BAYIYE = "Mesajınızı şu an işleyemedim; Lokman Bey'e iletiyorum, en kısa sürede dönüş yapılacak."


# Eksik bilgi sorusu → cevabın düşeceği taslak alanları (beyin/karar.py::_soru çağrıları)
SORU_ALANLARI = {"oda_programi": ("oda_programi",), "katalog_kodu": ("katalog_kodu",), "dis_olcu": ("dis_olcu", "alan_m2", "pano"),
                 "model_veya_olcu": ("katalog_kodu", "dis_olcu", "pano"), "pencere_olcu": ("pencereler",), "pencere_mahal": ("pencereler",),
                 "secenek": ("katalog_kodu",)}          # İE-04: seçenek setinden seçim (buton ya da metin) katalog_kodu'nu doldurur


def _cevap_mi(alan: str, d_eski: dict, d_yeni: dict, sonuc: dict, ozet: dict) -> bool:
    """Kapanan soru bu mesajla mı cevaplandı (değilse düştü)? D-01 ve B1 soruları kural katmanının notundan; eksik bilgi
    soruları, sorulan alanın bu mesajla dolup dolmadığından okunur. İptal cevap sayılmaz."""
    if alan == ESKI_TASLAK_SORUSU:
        return bool(ozet.get("d01_cevap"))
    if alan == "pencere_islem":
        return bool(ozet.get("pencere_cevap"))
    if alan in ("okuma", "okuma_olcu"):
        return bool(ozet.get("okuma_cevap"))       # İE-08 PR-2b: "1 / 2 / Hiçbiri" ya da ölçü cevabı kural notundan
    if sonuc.get("gerekce") == "iptal":
        return False
    te, ty = (d_eski or {}).get("taslak") or {}, (d_yeni or {}).get("taslak") or {}
    alanlar = SORU_ALANLARI.get(alan)
    if alanlar is None:                       # ör. revizyon_ne: taslak bu mesajla değiştiyse cevap
        return ty != te
    return any(ty.get(f) not in (None, [], {}, "") and ty.get(f) != te.get(f) for f in alanlar)


def soru_ayrintisi(d: dict, alan: str) -> tuple:
    """(bekletilen_talep, bekletilen_metin, pencere_satiri, deneme) — sorular tablosu için."""
    d01 = alan == ESKI_TASLAK_SORUSU
    return (Jsonb(d["bekleyen_talep"]) if d01 and d.get("bekleyen_talep") else None,
            d.get("bekleyen_metin") if d01 else None,
            Jsonb(d["pencere_islem_satiri"]) if alan == "pencere_islem" and d.get("pencere_islem_satiri") is not None else None,
            int(d.get("eski_taslak_soru") or 1) if d01 else 1)


def metin_satiri(gelen: dict, metin: str, sira: int, alici: str, tur: str) -> dict:
    """kanal/worker.py::giden_metin ile aynı biçim (testle denetlenir): depo, worker'ı yüklemeden hata satırı yazabilsin."""
    simdi = int(time.time())
    return {"id": satir_id(gelen["id"], sira), "kind": "text", "to": alici, "body": metin[:4000], "tur": tur, "inbound_id": gelen["id"],
            "seq": sira, "state": "pending", "wamid": None, "media_id": None, "attempts": 0, "error": None, "delivery_state": None,
            "created_at": simdi, "updated_at": simdi}


def kod_turet(numara, rol: str = "bayi") -> str:
    """Kodu boş kartın türetilen kodu: patron → 'PATRON', değilse 'B' + son 4 hane (feature.php pm_kanal_bayi ile aynı; İE-22 kayıt da kullanır)."""
    return "PATRON" if rol == "patron" else "B" + str(numara or "")[-4:]


class Cakisma(Exception):
    """Konuşma okunduktan sonra başka bir yazma oldu; sonuç yazılmadı (iş yeniden sıraya girer)."""


class KiraKaybi(Exception):
    """İşin kirası dolmuş ve iş başka bir işleyiciye geçmiş; bu işleyicinin sonucu atılır."""


def satir_id(gelen_id: str, sira: int) -> str:
    """kanal/worker.py::satir_id ile aynı (testle denetlenir); depo worker'ı yüklemeden hata satırı yazabilsin diye burada da var."""
    return "out_" + hashlib.sha256(f"{gelen_id}|{sira}".encode()).hexdigest()[:24]


def kimlik_izi(mesaj_id: str | None) -> str:
    """WhatsApp mesaj kimliğinin (wamid) kısa özeti. wamid karşı tarafın numarasını base64 olarak içerdiği için kimlik
    günlüğe ve kanıt çıktısına yazılmaz; yerine bu yazılır (SQL karşılığı: left(md5(id), 10))."""
    return hashlib.md5(str(mesaj_id).encode()).hexdigest()[:10] if mesaj_id else "-"


def _nulsuz(x):
    """Postgres metin ve jsonb alanları NUL (U+0000) karakteri kabul etmez; PHP satırı olduğu gibi geçirir. Mesajın
    yazılamayıp kuyruğu tıkamaması için NUL karakterleri atılır (metnin geri kalanı aynı kalır)."""
    if isinstance(x, str):
        return x.replace("\x00", "")
    if isinstance(x, dict):
        return {_nulsuz(k): _nulsuz(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_nulsuz(v) for v in x]
    return x


def maske(numara: str) -> str:
    n = str(numara or "")
    return (n[:3] + "…" + n[-2:]) if len(n) > 6 else "…"


def _zaman(saniye) -> float:
    try:
        return float(saniye)
    except (TypeError, ValueError):
        return time.time()


class Depo:
    def __init__(self, dsn: str | None = None):
        self.dsn = dsn or os.environ.get("PORTMAN_PG_DSN") or ""
        if not self.dsn:
            raise ValueError("PORTMAN_PG_DSN tanımlı değil")

    def baglan(self) -> psycopg.Connection:
        return psycopg.connect(self.dsn, row_factory=dict_row)

    # ───────────────────────── göç ─────────────────────────
    def goc_uygula(self) -> list[int]:
        """kanal/goc/NNN_*.sql dosyalarını sırayla, her birini tek işlemde uygular. Aynı anda iki çalıştırıcı olursa
        danışma kilidi birini bekletir. Uygulanan sürümler sema_surumu tablosunda."""
        uygulanan = []
        with self.baglan() as c:
            c.execute("SELECT pg_advisory_lock(7401001)")
            try:
                c.execute("CREATE TABLE IF NOT EXISTS sema_surumu (surum int PRIMARY KEY, ad text NOT NULL, "
                          "uygulandi timestamptz NOT NULL DEFAULT now())")
                c.commit()
                var = {r["surum"] for r in c.execute("SELECT surum FROM sema_surumu")}
                for p in sorted(GOC_DIR.glob("[0-9][0-9][0-9]_*.sql")):
                    n = int(p.name[:3])
                    if n in var:
                        continue
                    with c.transaction():
                        c.execute(p.read_text(encoding="utf-8"))
                        c.execute("INSERT INTO sema_surumu (surum, ad) VALUES (%s, %s)", (n, p.name))
                    uygulanan.append(n)
            finally:
                c.execute("SELECT pg_advisory_unlock(7401001)")
                c.commit()
        return uygulanan

    def eksik_goc(self) -> list[int]:
        """Pakette olup veritabanına uygulanmamış göçler (ajan bunlar varken çalışmaz; göç ayrı ve onaylı bir adımdır)."""
        paket = sorted(int(p.name[:3]) for p in GOC_DIR.glob("[0-9][0-9][0-9]_*.sql"))
        with self.baglan() as c:
            var = c.execute("SELECT to_regclass('sema_surumu') IS NOT NULL AS v").fetchone()["v"]
            uygulanan = {r["surum"] for r in c.execute("SELECT surum FROM sema_surumu")} if var else set()
        return [n for n in paket if n not in uygulanan]

    def olu_kiralari_birak(self, makine: str, ben: str) -> int:
        """Ajan yeniden başlarken: bu makinedeki başka (artık yaşamayan) süreçlerin kiraları hemen düşer, iş kira süresini
        beklemeden yeniden alınır (D-03). Makinede tek ajan süreci çalışır (systemd); başka makinenin kiralarına dokunulmaz."""
        with self.baglan() as c, c.transaction():
            return c.execute("UPDATE isler SET kira_bitis = now() WHERE durum = 'isleniyor' AND split_part(sahip, ':', 1) = %s "
                             "AND sahip <> %s", (makine, ben)).rowcount

    def saglik(self) -> None:
        """Postgres'e bağlanılabiliyor mu? Bağlanılamıyorsa hata yükselir (ajan o turda hosting'ten iş almaz)."""
        with self.baglan() as c:
            c.execute("SELECT 1")

    def acik_is_sayisi(self) -> int:
        with self.baglan() as c:
            return c.execute("SELECT count(*) AS n FROM isler WHERE durum IN ('sirada', 'isleniyor')").fetchone()["n"]

    def mesaj_durumu(self, mesaj_id: str) -> dict | None:
        """Bir gelen mesajın işi, hosting'e devredilmemiş giden satır sayısı ve hosting'e hiç verilemeden 'gonderilmedi'
        sayılmış satır sayısı (tekrar gelen kanal mesajı için)."""
        with self.baglan() as c:
            return c.execute("SELECT j.id AS is_id, j.durum AS is_durum, "
                             "(SELECT count(*) FROM giden g WHERE g.is_id = j.id AND g.durum = 'bekliyor') AS bekleyen_giden, "
                             "(SELECT count(*) FROM giden g WHERE g.is_id = j.id AND g.durum = 'gonderilmedi' "
                             " AND g.hostinge_verildi IS NULL) AS verilemeyen_giden "
                             "FROM isler j WHERE j.mesaj_id = %s", (mesaj_id,)).fetchone()

    # ───────────────────────── gelen ─────────────────────────
    def mesaj_kaydet(self, gelen: dict, kaynak: str = "vps") -> bool:
        """Kuyruk satırını (webhook'un ürettiği, feature.php biçimi) mesaj ve iş olarak yazar. Yeni ise True; aynı kimlik daha
        önce geldiyse hiçbir şey değişmez ve False döner. Satırdaki bayi bilgisi bayiler tablosundan türetilmiştir; burada
        yalnız kod/ad/rol tazelenir (kimlik kartının öteki alanlarına dokunulmaz)."""
        gelen = _nulsuz(gelen)
        mid = str(gelen.get("id") or "")
        if not mid or len(mid) > 300:
            raise ValueError("mesaj kimliği yok ya da çok uzun")
        bayi = gelen.get("bayi") or None
        with self.baglan() as c, c.transaction():
            if isinstance(bayi, dict):          # kimlik numaradır; kod yalnız etiket (benzersiz değil, bkz. goc/001)
                # İE-06: kimlik kartının kaynağı bayiler tablosudur (panel). Satır yoksa açılır (eski testler ve içe aktarma);
                # varsa kod/ad/rol'e DOKUNULMAZ (mesajdaki bayi alanı zaten tablodan türetilir; muhendis → bayi ezilmesin).
                c.execute("INSERT INTO bayiler (numara, kod, ad, rol) VALUES (%s, %s, %s, %s) ON CONFLICT (numara) DO NOTHING",
                          (str(gelen["sender"]), bayi.get("kod"), bayi.get("ad") or "",
                           "patron" if (gelen.get("role") or bayi.get("rol")) == "patron" else "bayi"))
            r = c.execute(
                "INSERT INTO mesajlar (id, gonderen, bayi_kod, tur, metin, alinti_id, wa_zamani, ham, kaynak, sahiplenildi) "
                "VALUES (%s, %s, %s, %s, %s, %s, to_timestamp(%s), %s, %s, true) ON CONFLICT (id) DO NOTHING RETURNING id",
                (mid, str(gelen["sender"]), (bayi or {}).get("kod") if isinstance(bayi, dict) else None, gelen.get("type") or "text",
                 gelen.get("text") or "", gelen.get("context_id"), _zaman(gelen.get("timestamp")), Jsonb(gelen), kaynak)).fetchone()
            if r is None:
                return False
            c.execute("INSERT INTO isler (mesaj_id, gonderen) VALUES (%s, %s)", (mid, str(gelen["sender"])))
            return True

    def kayitsiz_mesaj_kaydet(self, gelen: dict, cevap_metni: str | None, sinir_sn: int = 86400, kaynak: str = "vps", kayit=None) -> dict:
        """İE-06: sahiplenilmeyen mesaj (kayıtsız gönderen ya da modun işlemediği kayıtlı gönderen). Mesaj panelde görünsün diye
        yazılır; iş açılmaz (isler satırı 'bitti', eylem 'kayitsiz'); varsa sabit cevap satırı yazılır, gönderen başına sinir_sn'de bir.
        İE-22: kayit verilirse (kanal/kayit.py::Adim; ayar bayi_kaydi açık) ve numaranın hiç kartı yoksa mesaj kayıt akışına girer: talep,
        cevap ve Patron satırları aynı işlemde yazılır (eylem 'kayit'). Dönen: {"yeni": bool, "cevap": bool}; kayıt akışında ayrıca "kayit":
        talebin durumu."""
        gelen = _nulsuz(gelen)
        mid = str(gelen.get("id") or "")
        if not mid or len(mid) > 300:
            raise ValueError("mesaj kimliği yok ya da çok uzun")
        gonderen = str(gelen["sender"]); cevap = False
        with self.baglan() as c, c.transaction():
            r = c.execute(
                "INSERT INTO mesajlar (id, gonderen, bayi_kod, tur, metin, alinti_id, wa_zamani, ham, kaynak, sahiplenildi) "
                "VALUES (%s, %s, NULL, %s, %s, %s, to_timestamp(%s), %s, %s, false) ON CONFLICT (id) DO NOTHING RETURNING id",
                (mid, gonderen, gelen.get("type") or "text", gelen.get("text") or "", gelen.get("context_id"),
                 _zaman(gelen.get("timestamp")), Jsonb(gelen), kaynak)).fetchone()
            if r is None:
                return {"yeni": False, "cevap": False}
            sonuc = {"eylem": "kayitsiz", "gerekce": "sahiplenilmedi: " + str(gelen.get("neden") or "kayıtsız gönderen")}
            j = c.execute("INSERT INTO isler (mesaj_id, gonderen, durum, sonuc, basladi, bitti) VALUES (%s, %s, 'bitti', %s, now(), now()) RETURNING id",
                          (mid, gonderen, Jsonb(sonuc))).fetchone()
            if kayit is not None:
                k = self._kayit_adimi(c, gelen, j["id"], kayit)
                if k is not None:
                    return {"yeni": True, "cevap": k["cevap"], "kayit": k["durum"]}
            if cevap_metni and str(cevap_metni).strip():
                son = c.execute("SELECT son FROM kayitsiz_cevaplar WHERE gonderen = %s FOR UPDATE", (gonderen,)).fetchone()
                yeni_cevap = son is None or c.execute("SELECT %s < now() - make_interval(secs => %s) AS g", (son["son"], sinir_sn)).fetchone()["g"]
                if yeni_cevap:
                    govde = str(cevap_metni)[:4000]
                    c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, satir) VALUES (%s, %s, %s, 1, %s, 'cevap', 'text', %s, %s) "
                              "ON CONFLICT (id) DO NOTHING", (satir_id(mid, 1), j["id"], mid, gonderen, govde, Jsonb(metin_satiri(gelen, govde, 1, gonderen, "cevap"))))
                    c.execute("INSERT INTO kayitsiz_cevaplar (gonderen, son) VALUES (%s, now()) ON CONFLICT (gonderen) DO UPDATE SET son = now(), sayi = kayitsiz_cevaplar.sayi + 1",
                              (gonderen,))
                    cevap = True
            return {"yeni": True, "cevap": cevap}

    def isaret_kaydet(self, gelen: dict) -> dict:
        """İE-52: bayinin bir mesaja koyduğu işaret (kanal/isaret.py). Mesaj olarak yazılır, iş açılmaz (isler 'bitti', eylem 'isaret').
        Bu bayiye giden ve onay bekleyen planın mesajına 👍 konduysa cevap satırı da yazılır; aynı plan mesajına bir kez.
        Dönen: {"yeni": bool, "cevap": bool}."""
        import etkilesim as ET
        import isaret as IS
        gelen = _nulsuz(gelen); mid = str(gelen["id"]); gonderen = str(gelen["sender"]); hedef = gelen["isaret"]["hedef"]
        with self.baglan() as c, c.transaction():
            r = c.execute(
                "INSERT INTO mesajlar (id, gonderen, bayi_kod, tur, metin, alinti_id, wa_zamani, ham, kaynak, sahiplenildi) "
                "VALUES (%s, %s, %s, %s, %s, %s, to_timestamp(%s), %s, 'vps', false) ON CONFLICT (id) DO NOTHING RETURNING id",
                (mid, gonderen, (gelen.get("bayi") or {}).get("kod"), IS.TUR, gelen.get("text") or "", hedef, _zaman(gelen.get("timestamp")),
                 Jsonb(gelen))).fetchone()
            if r is None:
                return {"yeni": False, "cevap": False}
            j = c.execute("INSERT INTO isler (mesaj_id, gonderen, durum, sonuc, basladi, bitti) VALUES (%s, %s, 'bitti', %s, now(), now()) RETURNING id",
                          (mid, gonderen, Jsonb({"eylem": "isaret", "gerekce": "mesaja işaret"}))).fetchone()
            g = c.execute("SELECT satir FROM giden WHERE dis_id = %s AND alici = %s FOR UPDATE", (hedef, gonderen)).fetchone() \
                if IS.begeni_mi(gelen["isaret"]["isaret"]) else None
            plan = IS.onay_dugmesi((g or {}).get("satir"))
            k = c.execute("SELECT durum FROM konusmalar WHERE gonderen = %s", (gonderen,)).fetchone() if plan else None
            # Hatırlatma yalnız düğme bugün çalışıyorsa gider (düğmeye basılmış gibi sınanır); çatı adımında Onayla'ya zaten basılmıştır
            if k is None or "cati_adimi" in k["durum"] or not (ET.coz({"reply_id": "o:%s:%d" % plan}, k["durum"]) or {}).get("gecerli") or c.execute(
                    "SELECT 1 FROM giden x JOIN mesajlar m ON m.id = x.mesaj_id WHERE m.tur = %s AND m.alinti_id = %s", (IS.TUR, hedef)).fetchone():
                return {"yeni": True, "cevap": False}
            c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, satir) VALUES (%s, %s, %s, 1, %s, 'cevap', 'text', %s, %s)",
                      (satir_id(mid, 1), j["id"], mid, gonderen, IS.CEVAP, Jsonb(metin_satiri(gelen, IS.CEVAP, 1, gonderen, "cevap"))))
            return {"yeni": True, "cevap": True}

    # ───────────────────────── iş alma ─────────────────────────
    def is_al(self, sahip: str, kira_sn: int = KIRA_SN, en_cok: int = EN_COK_DENEME) -> dict | None:
        """Sıradaki işi kiralar: {"is": iş satırı, "gelen": kuyruk satırı}. Kirası dolmuş ve deneme hakkı bitmiş işler
        önce başarısız sayılır (bayiye ve Patron'a bildirim satırı yazılır)."""
        with self.baglan() as c:
            while True:
                with c.transaction():
                    j = c.execute(
                        """SELECT j.* FROM isler j
                           WHERE (j.durum = 'sirada' OR (j.durum = 'isleniyor' AND j.kira_bitis < now()))
                             AND NOT EXISTS (SELECT 1 FROM isler e WHERE e.gonderen = j.gonderen AND e.id < j.id
                                             AND e.durum IN ('sirada', 'isleniyor'))
                           ORDER BY j.id LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
                    if j is None:
                        return None
                    m = c.execute("SELECT ham FROM mesajlar WHERE id = %s", (j["mesaj_id"],)).fetchone()
                    if j["durum"] == "isleniyor" and j["deneme"] >= en_cok:
                        self._basarisiz_yaz(c, j, m["ham"], f"{j['deneme']} denemede bitmedi (kira doldu); otomatik tekrar yok")
                        continue
                    j = c.execute(
                        "UPDATE isler SET durum = 'isleniyor', sahip = %s, kira_bitis = now() + make_interval(secs => %s), "
                        "deneme = deneme + 1, basladi = now() WHERE id = %s RETURNING *", (sahip, kira_sn, j["id"])).fetchone()
                    return {"is": j, "gelen": m["ham"]}

    def _basarisiz_yaz(self, c, j: dict, gelen: dict, neden: str) -> None:
        c.execute("UPDATE isler SET durum = 'basarisiz', hata = %s, bitti = now(), sahip = NULL, kira_bitis = NULL WHERE id = %s",
                  (neden, j["id"]))
        satirlar = [(1, gelen["sender"], "cevap", HATA_BAYIYE)]
        patrona = (gelen.get("role") or "bayi") != "patron"
        if patrona:
            satirlar.append((2, "PATRON", "bildirim",
                             f"Portman: {maske(gelen['sender'])} mesajı işlenemedi ({neden}). Panelden bakabilirsiniz."))
        for sira, alici, tur, govde in satirlar:
            c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, satir) "
                      "VALUES (%s, %s, %s, %s, %s, %s, 'text', %s, %s) ON CONFLICT (id) DO NOTHING",
                      (satir_id(gelen["id"], sira), j["id"], gelen["id"], sira, alici, tur, govde,
                       Jsonb(metin_satiri(gelen, govde, sira, alici, tur))))
        if patrona:                                  # İE-07 P4: Patron'un penceresi kapalıysa şablonla ulaşır (talep kimliği T-<iz>)
            import sablonlar as S
            s = S.patron_bildirim_satiri(gelen, 3, gelen.get("bayi") if isinstance(gelen.get("bayi"), dict) else None, None, None)
            c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, satir) "
                      "VALUES (%s, %s, %s, %s, %s, %s, 'template', %s, %s) ON CONFLICT (id) DO NOTHING",
                      (s["id"], j["id"], gelen["id"], 3, "PATRON", "bildirim", s["body"], Jsonb(s)))

    KILAVUZ_SIRA = 98               # D-301: ilk kez yazan bayiye kılavuz düğmesi; cevaptan önce gider
    ERKEN_SIRA = 99                 # iş sürerken yazılan satır ("hazırlıyorum"); ajan satırları 1..n ile, hata yolunun 1–3'üyle çakışmaz

    def ara_satir_yaz(self, is_id: int, sahip: str, mesaj_id: str, s: dict) -> bool:
        """İş sürerken bir satır (İE-14: yeni plan üretiminden önce "hazırlıyorum"; inceleme C7; İE-50: çizim okunurken Standartlar formu). Sırası `ERKEN_SIRA`: yeniden
        denenen iş başka karar verse de ajan satırlarıyla çakışmaz (kayıt döngüsü yok). Kira bu işleyicideyse ayrı işlemde yazılır ve
        gönderici hemen alır (olusturuldu sırasıyla önce gider); yeniden denemede aynı kimlik (ON CONFLICT: bir kez). Dönen: kayıtta mı."""
        assert s["seq"] in (self.ERKEN_SIRA, self.KILAVUZ_SIRA), "erken satır ayrılmış sırayla yazılır"
        with self.baglan() as c, c.transaction():
            j = c.execute("SELECT id FROM isler WHERE id = %s AND sahip = %s AND durum = 'isleniyor' FOR UPDATE", (is_id, sahip)).fetchone()
            if j is None:
                return False
            c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, satir, kaynak) "
                      "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'ajan') ON CONFLICT (id) DO NOTHING",
                      (s["id"], is_id, mesaj_id, s["seq"], s["to"], s.get("tur") or "cevap", s.get("kind") or "text", s.get("body") or "", Jsonb(s)))
            return True

    def cikarim_kaydet(self, is_id: int, sahip: str, cikarim: dict) -> bool:
        with self.baglan() as c, c.transaction():
            r = c.execute("UPDATE isler SET cikarim = %s WHERE id = %s AND sahip = %s AND durum = 'isleniyor' RETURNING id",
                          (Jsonb(cikarim), is_id, sahip)).fetchone()
            return r is not None

    def is_geri_birak(self, is_id: int, sahip: str, neden: str) -> None:
        """Çakışmada iş sıraya geri döner; çakışma bir çöküş olmadığı için deneme hakkından düşülmez. Sahibi değilse dokunulmaz."""
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE isler SET durum = 'sirada', sahip = NULL, kira_bitis = NULL, hata = %s, deneme = greatest(deneme - 1, 0) "
                      "WHERE id = %s AND sahip = %s AND durum = 'isleniyor'", (neden, is_id, sahip))

    # ───────────────────────── konuşma ─────────────────────────
    def konusma_oku(self, gonderen: str) -> tuple[dict | None, int]:
        """(durum, sürüm); konuşma yoksa (None, 0)."""
        with self.baglan() as c:
            r = c.execute("SELECT durum, surum FROM konusmalar WHERE gonderen = %s", (gonderen,)).fetchone()
        return (r["durum"], r["surum"]) if r else (None, 0)

    def konusma_yaz(self, c, gonderen: str, bayi_kod, d: dict, surum: int) -> None:
        """Okunan sürümle yazar; arada başka bir yazma olduysa Cakisma."""
        if surum == 0:
            r = c.execute("INSERT INTO konusmalar (gonderen, bayi_kod, durum) VALUES (%s, %s, %s) ON CONFLICT (gonderen) DO NOTHING "
                          "RETURNING surum", (gonderen, bayi_kod, Jsonb(d))).fetchone()
        else:
            r = c.execute("UPDATE konusmalar SET durum = %s, surum = surum + 1, guncellendi = now(), bayi_kod = coalesce(%s, bayi_kod) "
                          "WHERE gonderen = %s AND surum = %s RETURNING surum", (Jsonb(d), bayi_kod, gonderen, surum)).fetchone()
        if r is None:
            raise Cakisma(f"konuşma {maske(gonderen)}: okunan sürüm {surum} artık güncel değil")

    # ───────────────────────── işin bitişi (tek işlem) ─────────────────────────
    def isi_bitir(self, is_kaydi: dict, sahip: str, gelen: dict, surum: int, d_eski: dict | None, d_yeni: dict, cikti: dict,
                  karar_ozeti: dict | None = None) -> dict:
        """Konuşma, proje/revizyon, soru kaydı, giden satırlar ve işin bitişi tek işlemde. Kira kaybedildiyse KiraKaybi,
        konuşma arada değiştiyse Cakisma; ikisinde de hiçbir şey yazılmaz. Dönen: {"proje_id", "revizyon_id"}."""
        karar_ozeti = karar_ozeti or {}
        sonuc = cikti.get("sonuc") or {}
        bayi_kod = (gelen.get("bayi") or {}).get("kod") if isinstance(gelen.get("bayi"), dict) else None
        try:
            return self._isi_bitir(is_kaydi, sahip, gelen, surum, d_eski, d_yeni, cikti, karar_ozeti, sonuc, bayi_kod)
        except psycopg.errors.UniqueViolation as e:
            # ör. iki işleyici aynı saniyede aynı bayi koduyla aynı İş Emri numarasını üretti: sonuç yazılmaz, iş yeniden sıraya girer
            raise Cakisma(f"benzersizlik: {str(e).splitlines()[0][:160]}") from e

    def _isi_bitir(self, is_kaydi, sahip, gelen, surum, d_eski, d_yeni, cikti, karar_ozeti, sonuc, bayi_kod) -> dict:
        with self.baglan() as c, c.transaction():
            j = c.execute("SELECT * FROM isler WHERE id = %s FOR UPDATE", (is_kaydi["id"],)).fetchone()
            if j is None or j["durum"] != "isleniyor" or j["sahip"] != sahip:
                raise KiraKaybi(f"iş {is_kaydi['id']}: artık bu işleyicide değil ({j['durum'] if j else 'yok'})")
            ak = cikti.get("acik_is_kapanisi")         # BK-10 / D-19 (b): bayinin son mesajından 24 saat sonra açık iş kapanır; kayıt silinmez
            if ak:
                c.execute("UPDATE sorular SET durum = 'dustu', cevap_mesaj_id = %s, kapandi = now() WHERE gonderen = %s AND durum = 'acik'",
                          (gelen["id"], gelen["sender"]))
                c.execute("UPDATE secenek_setleri SET durum = 'dustu', kapandi = now() WHERE gonderen = %s AND durum = 'acik'", (gelen["sender"],))
                if ak.get("proje_id"):
                    c.execute("UPDATE revizyonlar SET durum = 'zaman_asimi' WHERE proje_id = %s AND durum = 'onay_bekliyor'", (ak["proje_id"],))
            # proje ve revizyon; Lokman'ın son kontrolde düzelttiği plan (İE-50) bayinin konuşmasına yazılmaz, kaydı kendi konuşmasındandır
            plan = cikti.get("plan_konusmasi") or d_yeni
            proje_id = plan.get("proje_id")            # konusma sıfırlandıysa (yeni talep) yok: yeni proje açılır
            revizyon_id = None
            if sonuc.get("eylem") == "is_emri" and sonuc.get("is_emri_no"):
                ie = plan.get("son_is_emri") or {}
                rev = int(sonuc.get("revizyon") or ie.get("revizyon") or 1)
                if rev == 1 or not proje_id:
                    proje_id = c.execute("INSERT INTO projeler (gonderen, bayi_kod, ilk_is_emri_no) VALUES (%s, %s, %s) RETURNING id",
                                         (gelen["sender"], bayi_kod, sonuc["is_emri_no"])).fetchone()["id"]
                cizim = sonuc.get("cizim") or {}
                gecti = bool(cizim.get("passed"))
                c.execute("UPDATE revizyonlar SET durum = 'yerini_aldi' WHERE proje_id = %s AND durum = 'onay_bekliyor'", (proje_id,))
                ekler = {k: v for k, v in (cizim.get("ekler") or {}).items()}          # İE-04: aynı İş Emri'nden görsel, IFC, 3D (yol + özet)
                konusma = {a: plan[a] for a in KONUSMA_ALANLARI if plan.get(a) is not None}       # İE-50: "Planlarım"dan devam
                revizyon_id = c.execute(
                    "INSERT INTO revizyonlar (proje_id, rev, is_emri_no, gonderen, bayi_kod, kaynak_mesaj_id, is_emri, pdf_yolu, pdf_sha256, "
                    "dxf_sha256, dogrulandi, durum, ekler, konusma) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                    (proje_id, rev, sonuc["is_emri_no"], gelen["sender"], bayi_kod, gelen["id"], Jsonb(ie), cizim.get("pdf"),
                     cizim.get("pdf_sha256"), cizim.get("dxf_sha256"), gecti, "onay_bekliyor" if gecti else "dogrulanmadi", Jsonb(ekler), Jsonb(konusma))).fetchone()["id"]
            if cikti.get("yeniden_acilan"):             # İE-50: bayi eski planı açtı, o plandan devam ediyor (menu._plan)
                c.execute("UPDATE revizyonlar SET durum = 'onay_bekliyor' WHERE gonderen = %s AND is_emri_no = %s AND rev = %s AND durum = 'zaman_asimi'",
                          (gelen["sender"], *cikti["yeniden_acilan"]))
            if karar_ozeti.get("onaylanan_is_emri_no"):
                c.execute("UPDATE revizyonlar SET durum = 'onaylandi', onay_mesaj_id = %s, onaylandi = now() "
                          "WHERE is_emri_no = %s AND rev = %s AND gonderen = %s AND durum = 'onay_bekliyor'",
                          (gelen["id"], karar_ozeti["onaylanan_is_emri_no"], karar_ozeti.get("onaylanan_rev"), gelen["sender"]))
            if plan is not d_yeni:
                pass                                    # bayinin konuşması kendi projesinde kalır
            elif d_yeni.get("son_is_emri") or proje_id:
                d_yeni["proje_id"] = proje_id
            else:
                d_yeni.pop("proje_id", None)
            self.konusma_yaz(c, gelen["sender"], bayi_kod, d_yeni, surum)
            self._soru_kaydi(c, gelen, d_eski or {}, d_yeni, sonuc, karar_ozeti)
            self._set_kaydi(c, gelen, d_eski or {}, d_yeni, d_yeni.get("proje_id") if plan is not d_yeni else proje_id)
            for s in cikti.get("satirlar") or []:
                if s.get("erken"):                       # iş sürerken yazıldı (`ara_satir_yaz`); yinelenmez
                    continue
                # Revizyona bağlı satırlar: PDF ve aynı İş Emri'nin görsel/etkileşim satırları (onay butonu → revizyon; alıntı → revizyon)
                bagli = revizyon_id if (s.get("kind") == "document" or (s.get("is_emri_no") and s.get("is_emri_no") == sonuc.get("is_emri_no"))) else None
                c.execute(
                    "INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, dosya, sha256, revizyon_id, satir, kaynak) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (s["id"], j["id"], gelen["id"], s["seq"], s["to"], s.get("tur") or "cevap", s.get("kind") or "text", s.get("body") or "",
                     s.get("file"), s.get("sha256"), bagli, Jsonb(s), str(s.get("kaynak") or "ajan")))
            # İE-08 8b: bayinin çelik onayı → mühendis kontrol kaydı; mühendisin işi → kontrol güncellemesi ve bayinin onay mesajına
            # bağlı satırlar (Patron'a, bayiye "kontrol sürüyor"); hepsi bu işle aynı işlemde (kanal/muhendis.py)
            ko = cikti.get("konum")                     # İE-52 (göç 013): arsanın konumu evin kaydına; yeniden gönderilirse son konum
            if ko and ko.get("is_emri_no"):
                c.execute("UPDATE projeler SET konum = %s WHERE id IN (SELECT proje_id FROM revizyonlar WHERE gonderen = %s AND is_emri_no = %s)",
                          (Jsonb({a: v for a, v in ko.items() if a != "is_emri_no"}), gelen["sender"], ko["is_emri_no"]))
            if cikti.get("muhendis_kontrolu"):
                self._kontrol_ac(c, gelen, bayi_kod, cikti["muhendis_kontrolu"])
            # İE-14 (göç 007): yeni plan üretiminin kaydı; seçilen yeni planın r01'i üretime bağlanır
            pu = cikti.get("plan_uretimi")
            if pu:
                c.execute("INSERT INTO plan_uretimleri (mesaj_id, gonderen, bayi_kod, durum, plan_kodu, talep, denemeler, cagri, girdi_token, "
                          "cikti_token, model, hata, yol, puan, sure_ms, program, adaylar, degisen) "
                          "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (mesaj_id) DO NOTHING",
                          (gelen["id"], gelen["sender"], bayi_kod, pu["durum"], pu.get("plan_kodu"), Jsonb(pu.get("talep") or {}),
                           Jsonb(pu.get("denemeler") or []), int(pu.get("cagri") or 0), int(pu.get("girdi_token") or 0),
                           int(pu.get("cikti_token") or 0), pu.get("model"), pu.get("hata"), pu.get("yol"), pu.get("puan"),
                           pu.get("sure_ms"), Jsonb(pu.get("program")), Jsonb(pu.get("adaylar") or []), Jsonb(pu.get("degisen") or [])))
            # İE-14 r3 (göç 008): gölge okuma kıyası (kural ↔ LLM); mesaj metni yazılmaz
            ok_ = cikti.get("okuma_kiyasi")
            if ok_:
                c.execute("INSERT INTO okuma_kiyaslari (mesaj_id, gonderen, is_emri_no, rev, model, kural, llm, sinif, cagri, girdi_token, "
                          "cikti_token) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (mesaj_id) DO NOTHING",
                          (gelen["id"], gelen["sender"], ok_.get("is_emri_no"), ok_.get("rev"), ok_.get("model"),
                           Jsonb(ok_.get("kural") or {}), Jsonb(ok_.get("llm") or {}), ok_["sinif"], int(ok_.get("cagri") or 0),
                           int(ok_.get("girdi_token") or 0), int(ok_.get("cikti_token") or 0)))
            yeni_kod = ((d_yeni.get("son_is_emri") or {}).get("yapi") or {}).get("kod")
            if revizyon_id and str(yeni_kod or "").startswith("YENI-"):
                c.execute("UPDATE plan_uretimleri SET is_emri_no = %s, plan_kodu = %s WHERE is_emri_no IS NULL AND "
                          "(plan_kodu = %s OR adaylar @> jsonb_build_array(jsonb_build_object('kod', %s::text)))",
                          (sonuc["is_emri_no"], yeni_kod, yeni_kod, yeni_kod))      # seçilen yeni plan (iki aday varsa ikincisi de)
            for kid, alanlar in cikti.get("kontrol_guncelle") or []:
                self._kontrol_guncelle(c, kid, alanlar)
            kk = cikti.get("kayit_karari")              # İE-22: Patron'un kayıt kararı (kanal/kayit.py); kart, talep ve karşılama bu işle aynı işlemde
            if kk:
                r = self._kayit_karari(c, int(kk["id"]), kk["islem"], "whatsapp", gelen["id"])
                if r["sonuc"] in ("zaten", "yok") or r["kart_var"] != bool(kk.get("kart_var")) or r["kart_acildi"] != (kk["islem"] == "onay" and not kk.get("kart_var")):
                    raise Cakisma(f"kayıt talebi {kk['id']}: karar yazılırken durum değişti ({r['sonuc']})")
            for kid, alanlar, beklenen in cikti.get("kapi_guncelle") or []:     # İE-50 (göç 014): sondaki onay kapısı (kanal/onay_kapisi.py)
                self._kapi_guncelle(c, kid, alanlar, beklenen)
            if cikti.get("onay_kapisi"):
                self._kapi_ac(c, cikti["onay_kapisi"])
            for cs in cikti.get("cipa_satirlari") or []:
                self._cipa_satir_yaz(c, cs["mesaj_id"], cs["satirlar"])
            c.execute("UPDATE isler SET durum = %s, sonuc = %s, hata = %s, bitti = now(), sahip = NULL, kira_bitis = NULL WHERE id = %s",
                      ("basarisiz" if cikti.get("hata") else "bitti", Jsonb(sonuc), cikti.get("hata"), j["id"]))
        return {"proje_id": proje_id, "revizyon_id": revizyon_id}

    def _soru_kaydi(self, c, gelen: dict, d_eski: dict, d_yeni: dict, sonuc: dict, karar_ozeti: dict) -> None:
        """Konuşmadaki askıdaki soruyu sorular tablosuna işler (aynı işlemde). Kural katmanının okuduğu kaynak konuşma
        kaydıdır; bu tablo hangi mesajın soruyu doğurduğunu, hangisinin kapattığını ve nasıl kapandığını tutar."""
        acik = c.execute("SELECT * FROM sorular WHERE gonderen = %s AND durum = 'acik' FOR UPDATE", (gelen["sender"],)).fetchone()
        alan = d_yeni.get("son_soru_alani")
        eylem = sonuc.get("eylem")
        simdi = time.time()
        ayni = (acik is not None and not karar_ozeti.get("sifirlandi") and alan == acik["alan"]
                and (alan != ESKI_TASLAK_SORUSU or (d_yeni.get("bekleyen_metin") or "") == (acik["bekletilen_metin"] or "")))
        if acik is not None and not ayni:
            # Sorulan bilgi bu mesajla geldiyse cevaplandi. Talep insana devredildiyse devredildi (devirde taslak boşaldığı
            # için cevabın gelip gelmediği okunamaz). Konuşma sıfırlandıysa (yeni talep, iptal, başka model) ya da soru
            # başka yoldan kalktıysa dustu.
            if _cevap_mi(acik["alan"], d_eski, d_yeni, sonuc, karar_ozeti):
                kapanis = "cevaplandi"
            elif eylem == "yonlendir" and not karar_ozeti.get("sifirlandi"):
                kapanis = "devredildi"
            else:
                kapanis = "dustu"
            c.execute("UPDATE sorular SET durum = %s, cevap_mesaj_id = %s, kapandi = now() WHERE id = %s", (kapanis, gelen["id"], acik["id"]))
            acik = None
        if alan is None:
            return
        if acik is not None:
            if eylem == "sor":      # aynı soru bu işte yeniden soruldu
                deneme = int(d_yeni.get("eski_taslak_soru") or 0) if alan == ESKI_TASLAK_SORUSU else acik["deneme"] + 1
                c.execute("UPDATE sorular SET deneme = %s, son_soruldu = now(), gecerlilik_sonu = %s WHERE id = %s",
                          (max(deneme, acik["deneme"]), self._gecerlilik(d_yeni, alan), acik["id"]))
            return
        if eylem != "sor":
            return                  # bu işte sorulmadı (ör. kaydı olmayan eski soru): bu mesaj onun kaynağı değil
        c.execute(
            "INSERT INTO sorular (gonderen, proje_id, alan, kaynak_mesaj_id, bekletilen_talep, bekletilen_metin, pencere_satiri, deneme, "
            "soruldu, son_soruldu, gecerlilik_sonu) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, to_timestamp(%s), to_timestamp(%s), %s)",
            (gelen["sender"], d_yeni.get("proje_id"), alan, gelen["id"], *soru_ayrintisi(d_yeni, alan), simdi, simdi,
             self._gecerlilik(d_yeni, alan)))

    def _set_kaydi(self, c, gelen: dict, d_eski: dict, d_yeni: dict, proje_id) -> None:
        """İE-04: konuşmadaki seçenek setini secenek_setleri tablosuna işler (aynı işlemde). Bir göndericinin tek açık seti olur;
        yeni set açılınca eskisi 'eskidi', seçimle 'secildi', sıfırlanma ve devirle 'dustu'."""
        acik = c.execute("SELECT * FROM secenek_setleri WHERE gonderen = %s AND durum = 'acik' FOR UPDATE", (gelen["sender"],)).fetchone()
        yeni = d_yeni.get("secenek_seti") or None
        if acik is not None and (yeni is None or yeni.get("id") != acik["id"] or yeni.get("durum") != "acik"):
            kapanan = yeni
            if yeni is not None and yeni.get("id") == acik["id"] and yeni.get("durum") in ("secildi", "dustu", "eskidi"):
                kapanis = yeni["durum"]
            elif yeni is not None and yeni.get("id") != acik["id"] and yeni.get("durum") == "acik":
                # İE-25: setten seçim aynı işte yeni bir set açtıysa (alan setinden Ç8801 seçildi → çatı seti) eski set konuşmanın `eski_setler`inde
                # "secildi" durur; kayıtta da seçilen kodla kapanır ("eskidi" değil)
                kapanan = next((s for s in d_yeni.get("eski_setler") or [] if s.get("id") == acik["id"] and s.get("durum") == "secildi"), None)
                kapanis = "secildi" if kapanan else "eskidi"
            else:
                kapanis = "dustu"
            c.execute("UPDATE secenek_setleri SET durum = %s, secilen_kod = %s, secim_mesaj_id = %s, kapandi = now() WHERE id = %s",
                      (kapanis, (kapanan or {}).get("secilen_kod") if kapanis == "secildi" else None, gelen["id"] if kapanis == "secildi" else None, acik["id"]))
            acik = None
        if yeni is not None and yeni.get("durum") == "acik" and acik is None:
            c.execute("INSERT INTO secenek_setleri (id, gonderen, proje_id, kaynak_mesaj_id, adaylar, agirliklar) VALUES (%s, %s, %s, %s, %s, %s) "
                      "ON CONFLICT (id) DO UPDATE SET durum = 'acik', adaylar = EXCLUDED.adaylar, kapandi = NULL",
                      (yeni["id"], gelen["sender"], proje_id, gelen["id"], Jsonb(yeni.get("adaylar") or []), Jsonb(yeni.get("agirliklar"))))

    def giden_satiri(self, dis_id: str | None) -> dict | None:
        """WhatsApp kimliği (wamid) verilen giden satırın hosting biçimi (satir). Buton cevabının hangi mesaja verildiğini doğrulamak için."""
        if not dis_id:
            return None
        with self.baglan() as c:
            r = c.execute("SELECT satir FROM giden WHERE dis_id = %s ORDER BY olusturuldu DESC LIMIT 1", (dis_id,)).fetchone()
        return r["satir"] if r else None

    def baglanti_gitti(self, alici: str, dugme: str) -> bool:
        """Bu numaraya bu düğmeli bağlantı satırı daha önce yazıldı mı (D-301: kılavuz ilk yazışta bir kez gider)."""
        with self.baglan() as c:
            return c.execute("SELECT 1 FROM giden WHERE alici = %s AND kind = 'interactive' AND durum <> 'gonderilmedi' "
                             "AND satir->'interactive'->'action'->'parameters'->>'display_text' = %s LIMIT 1", (alici, dugme)).fetchone() is not None

    def kabul_edilmis_adaylar(self) -> set[str]:
        """K-A10: mühendis kabulü kayıtlı 'gecerli' adaylar; yalnız bunlar bayiye sunulur (test adayları ayarla, kalıcı modda yok)."""
        with self.baglan() as c:
            return {r["kod"] for r in c.execute("SELECT kod FROM adaylar WHERE durum = 'gecerli' AND muhendis_kabulu IS NOT NULL")}

    def aday_yaz(self, kod: str, durum: str, referans_model: str | None = None, kaynak: dict | None = None, ozet: dict | None = None,
                 denetim: dict | None = None, muhendis_kabulu: dict | None = None, not_: str | None = None) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("INSERT INTO adaylar (kod, durum, referans_model, kaynak, ozet, denetim, muhendis_kabulu, not_) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                      "ON CONFLICT (kod) DO UPDATE SET durum = EXCLUDED.durum, referans_model = EXCLUDED.referans_model, kaynak = EXCLUDED.kaynak, "
                      "ozet = EXCLUDED.ozet, denetim = EXCLUDED.denetim, muhendis_kabulu = EXCLUDED.muhendis_kabulu, not_ = EXCLUDED.not_, guncellendi = now()",
                      (kod, durum, referans_model, Jsonb(kaynak) if kaynak is not None else None, Jsonb(ozet) if ozet is not None else None,
                       Jsonb(denetim) if denetim is not None else None, Jsonb(muhendis_kabulu) if muhendis_kabulu is not None else None, not_))

    @staticmethod
    def _gecerlilik(d: dict, alan: str):
        if alan == ESKI_TASLAK_SORUSU and d.get("bekleyen_zamani"):
            import datetime
            return datetime.datetime.fromtimestamp(int(d["bekleyen_zamani"]) + ESKI_SORU_SN, tz=datetime.timezone.utc)
        return None

    # ───────────────────────── revizyon onayı için ─────────────────────────
    def revizyon_iletimi(self, gonderen: str, is_emri_no: str, rev: int) -> dict | None:
        """Revizyonun PDF satırı: {"id", "rev", "durum", "pdf_durum", "pdf_wamid", "kabul", "gonderildi", "teslim_durumu", "teslim"}.
        kabul: hosting'in WhatsApp API kabulünü kaydettiği an (hosting saati); gonderildi: Meta'nın ilk 'sent' bildirimi; teslim:
        Meta bildirimindeki ilk 'delivered'/'read' anı (ikisi Meta saati). Kayıt yoksa None."""
        with self.baglan() as c:
            return c.execute(
                "SELECT r.id, r.rev, r.durum, g.durum AS pdf_durum, g.dis_id AS pdf_wamid, extract(epoch FROM g.kabul_zamani) AS kabul, "
                "extract(epoch FROM g.gonderildi_zamani) AS gonderildi, g.teslim_durumu, extract(epoch FROM g.teslim_zamani) AS teslim "
                "FROM revizyonlar r LEFT JOIN giden g ON g.revizyon_id = r.id AND g.kind = 'document' "
                "WHERE r.gonderen = %s AND r.is_emri_no = %s AND r.rev = %s ORDER BY g.olusturuldu DESC NULLS LAST LIMIT 1",
                (gonderen, is_emri_no, rev)).fetchone()

    def alintinin_revizyonu(self, gonderen: str, dis_id: str) -> dict | None:
        """Bayinin alıntıladığı giden mesaj bir revizyona aitse o revizyon (yalnız bu göndericinin kayıtları)."""
        with self.baglan() as c:
            return c.execute(       # PDF satırı revizyona bağlı; aynı işin metin satırı da o revizyona sayılır
                "SELECT r.id, r.rev, r.is_emri_no FROM giden g JOIN revizyonlar r "
                "ON r.id = g.revizyon_id OR (g.revizyon_id IS NULL AND r.kaynak_mesaj_id = g.mesaj_id) "
                "WHERE g.dis_id = %s AND r.gonderen = %s ORDER BY r.id DESC LIMIT 1", (dis_id, gonderen)).fetchone()

    # ───────────────────────── bayi kapsamlı okuma ─────────────────────────
    # Kapsam anahtarı bayinin WhatsApp numarasıdır (Meta imzalı webhook'un doğruladığı gönderen); bayi kodu benzersiz değildir.
    # Bugün bu işlevleri akışın kendisi çağırmıyor (akış zaten gönderen numarasına bağlı); panel ya da yeniden gönderim için.
    def projeler(self, gonderen: str) -> list[dict]:
        with self.baglan() as c:
            return c.execute("SELECT id, ilk_is_emri_no, olusturuldu FROM projeler WHERE gonderen = %s ORDER BY id", (gonderen,)).fetchall()

    def revizyon(self, gonderen: str, is_emri_no: str, rev: int | None = None) -> dict | None:
        """Başka bayinin revizyonu için None (numara bilinse bile). rev verilmezse o numaranın son revizyonu."""
        with self.baglan() as c:
            return c.execute("SELECT id, proje_id, rev, is_emri_no, durum, pdf_yolu, pdf_sha256 FROM revizyonlar "
                             "WHERE gonderen = %s AND is_emri_no = %s AND (%s::int IS NULL OR rev = %s) ORDER BY rev DESC LIMIT 1",
                             (gonderen, is_emri_no, rev, rev)).fetchone()

    # İE-50: Lokman'ın son kontrolde düzelttiği plan "Doğru"ya kadar bayiye görünmez (r: revizyonlar)
    GORUNUR = ("NOT EXISTS (SELECT 1 FROM onay_kapisi o WHERE o.is_emri_no = {r}.is_emri_no AND o.rev = {r}.rev AND o.duzeltme AND o.durum <> 'onaylandi')")

    def son_planlar(self, gonderen: str, en_cok: int) -> list[dict]:
        """İE-53 ("Planlarım"): bayinin projelerinin son sürümü (doğrulanmış, dosyalı), yeniden eskiye."""
        with self.baglan() as c:
            return c.execute("SELECT * FROM (SELECT DISTINCT ON (proje_id) id, proje_id, rev, is_emri_no, durum, is_emri, pdf_yolu, uretildi FROM revizyonlar r "
                             f"WHERE gonderen = %s AND dogrulandi AND pdf_yolu IS NOT NULL AND {self.GORUNUR.format(r='r')} ORDER BY proje_id, rev DESC, id DESC) x "
                             "ORDER BY uretildi DESC, id DESC LIMIT %s", (gonderen, en_cok)).fetchall()

    def planin_kaydi(self, gonderen: str, is_emri_no: str, rev: int) -> dict | None:
        """Bayinin kendi planı (İş Emri'yle); başka bayinin planı için None."""
        with self.baglan() as c:
            return c.execute("SELECT proje_id, rev, is_emri_no, durum, is_emri, pdf_yolu, konusma, rev = (SELECT max(s.rev) FROM revizyonlar s "
                             f"WHERE s.proje_id = r.proje_id AND {self.GORUNUR.format(r='s')}) AS son_surum FROM revizyonlar r "
                             f"WHERE gonderen = %s AND is_emri_no = %s AND rev = %s AND {self.GORUNUR.format(r='r')} "
                             "AND dogrulandi AND pdf_yolu IS NOT NULL ORDER BY id DESC LIMIT 1", (gonderen, is_emri_no, rev)).fetchone()

    def cikti_yolu(self, gonderen: str, is_emri_no: str, rev: int | None = None) -> str | None:
        r = self.revizyon(gonderen, is_emri_no, rev)
        return r["pdf_yolu"] if r else None

    # ───────────────────────── gönderim ─────────────────────────
    def yarim_gonderimleri_belirsiz_say(self, esik_sn: int = GONDERIM_ZAMAN_ASIMI_SN) -> int:
        with self.baglan() as c, c.transaction():
            return c.execute("UPDATE giden SET durum = 'belirsiz', hata = 'Gönderim teyit edilmeden kaldı; otomatik tekrar yok.' "
                             "WHERE durum = 'gonderiliyor' AND gonderim_basladi < now() - make_interval(secs => %s)", (esik_sn,)).rowcount

    def gonderime_al(self) -> dict | None:
        """Sıradaki 'bekliyor' satırı 'gonderiliyor' yapar (ayrı işlem: dış çağrıdan önce kalıcı)."""
        with self.baglan() as c, c.transaction():
            r = c.execute("SELECT g.*, m.ham AS gelen FROM giden g JOIN mesajlar m ON m.id = g.mesaj_id WHERE g.durum = 'bekliyor' "
                          "ORDER BY g.olusturuldu, g.mesaj_id, g.sira LIMIT 1 FOR UPDATE OF g SKIP LOCKED").fetchone()
            if r is None:
                return None
            r.update(c.execute("UPDATE giden SET durum = 'gonderiliyor', deneme = deneme + 1, gonderim_basladi = now() WHERE id = %s "
                               "RETURNING durum, deneme, gonderim_basladi", (r["id"],)).fetchone())
            return r

    def gonderim_sonucu(self, satir_id_: str, durum: str, dis_id: str | None = None, hata: str | None = None,
                        kabul_zamani: float | None = None) -> None:
        """'kabul_edildi' = WhatsApp API gönderimi kabul etti; bayinin telefonuna teslim DEĞİLDİR (teslim: teslim_bildir).
        Belirsiz sayıldıktan sonra gelen kabul teyidi de yazılır (bilgi kaybolmaz; yeniden gönderim değildir). Öteki sonuçlar
        yalnız gönderimi süren ('gonderiliyor', 'hostingte') satıra yazılır."""
        assert durum in ("kabul_edildi", "belirsiz", "gonderilmedi")
        with self.baglan() as c, c.transaction():
            if durum == "kabul_edildi":
                c.execute("UPDATE giden SET durum = 'kabul_edildi', dis_id = %s, kabul_zamani = coalesce(to_timestamp(%s::float8), now()), "
                          "hata = CASE WHEN durum = 'belirsiz' THEN 'Belirsiz sayıldıktan sonra kabul teyidi geldi.' END "
                          "WHERE id = %s AND durum IN ('gonderiliyor', 'hostingte', 'belirsiz')", (dis_id, kabul_zamani, satir_id_))
            else:
                c.execute("UPDATE giden SET durum = %s, hata = %s WHERE id = %s AND durum IN ('gonderiliyor', 'hostingte')",
                          (durum, hata, satir_id_))

    _TESLIM_SIRASI = {"sent": 1, "failed": 2, "delivered": 3, "read": 4}      # feature.php::pm_kanal_status ile aynı sıra

    def teslim_bildir(self, satir_id_: str, teslim_durumu: str | None, teslim_zamani: float | None = None,
                      gonderildi_zamani: float | None = None) -> None:
        """Meta'nın imzalı durum bildirimi (hosting'ten okunur): sent / delivered / read / failed. Durum yalnız ileri gider;
        teslim_zamani ilk 'delivered' ya da 'read' anı, gonderildi_zamani ilk 'sent' (ya da sonraki) anıdır."""
        sira = self._TESLIM_SIRASI
        if gonderildi_zamani is not None:
            with self.baglan() as c, c.transaction():
                c.execute("UPDATE giden SET gonderildi_zamani = least(coalesce(gonderildi_zamani, to_timestamp(%s::float8)), "
                          "to_timestamp(%s::float8)) WHERE id = %s", (gonderildi_zamani, gonderildi_zamani, satir_id_))
        if teslim_durumu not in sira:
            return
        with self.baglan() as c, c.transaction():
            r = c.execute("SELECT teslim_durumu FROM giden WHERE id = %s FOR UPDATE", (satir_id_,)).fetchone()
            if r is None:
                return
            yeni = teslim_durumu if sira[teslim_durumu] >= sira.get(r["teslim_durumu"], 0) else r["teslim_durumu"]
            zaman = teslim_zamani if teslim_durumu in ("delivered", "read") else None
            c.execute("UPDATE giden SET teslim_durumu = %s, teslim_zamani = CASE WHEN %s::float8 IS NULL THEN teslim_zamani "
                      "ELSE least(coalesce(teslim_zamani, to_timestamp(%s::float8)), to_timestamp(%s::float8)) END WHERE id = %s",
                      (yeni, zaman, zaman, zaman, satir_id_))

    # ───────────────────────── hosting'e devir (VPS ajanı, kalıcı mod) ─────────────────────────
    def teslim_bekleyen_isler(self, en_fazla: int = 100, haric: list[int] | tuple = (), risk_sn: float = 480) -> list[dict]:
        """Bitmiş (ya da başarısız) ve satırları henüz hosting'e devredilmemiş işler, eskiden yeniye: {"is_id", "aldi"}.
        aldi: ajanın mesajı hosting'ten son aldığı an (epoch, VPS saati; ham._ajan_aldi, yoksa Postgres'e yazıldığı an).
        haric: şimdilik denenmeyecek işler (ajanın aralıklı yeniden denemesi); sıradaki işleri bekletmesinler. Mesaj alınalı
        'risk_sn' saniye olduysa haric'te olsa da döner (hosting'in süpürmesinden önce son deneme)."""
        aldi = "coalesce((m.ham->>'_ajan_aldi')::float8, extract(epoch FROM m.alindi)::float8)"
        with self.baglan() as c:
            return c.execute(
                f"SELECT j.id AS is_id, {aldi} AS aldi FROM isler j JOIN mesajlar m ON m.id = j.mesaj_id "
                "WHERE j.durum IN ('bitti', 'basarisiz') AND EXISTS (SELECT 1 FROM giden g WHERE g.is_id = j.id AND g.durum = 'bekliyor') "
                f"AND NOT (j.id = ANY(%s) AND {aldi} > extract(epoch FROM now()) - %s) ORDER BY j.id LIMIT %s",
                (list(haric), risk_sn, en_fazla)).fetchall()

    def teslim_paketi(self, is_id: int) -> dict:
        """Hosting'in result çağrısının beklediği biçim: {"inbound_id", "gonderen", "cikti": {"satirlar", "sonuc", "hata"},
        "durum", "dosyalar": [(satir_id, yol, sha256)]}. Konuşma durumu hosting'teki durum/ aynası içindir (kaynak Postgres)."""
        with self.baglan() as c:
            j = c.execute("SELECT * FROM isler WHERE id = %s", (is_id,)).fetchone()
            satirlar = c.execute("SELECT * FROM giden WHERE is_id = %s AND durum = 'bekliyor' ORDER BY sira", (is_id,)).fetchall()
            k = c.execute("SELECT durum FROM konusmalar WHERE gonderen = %s", (j["gonderen"],)).fetchone()
        durum = {kk: v for kk, v in k["durum"].items() if kk != "proje_id"} if k else None
        return {"inbound_id": j["mesaj_id"], "gonderen": j["gonderen"],
                "cikti": {"satirlar": [dict(s["satir"]) for s in satirlar], "sonuc": j["sonuc"] or {}, "hata": j["hata"]},
                "durum": durum, "dosyalar": [(s["id"], s["dosya"], s["sha256"]) for s in satirlar if s["kind"] == "document"]}

    def hostinge_verildi(self, satir_idleri: list[str]) -> int:
        with self.baglan() as c, c.transaction():
            return c.execute("UPDATE giden SET durum = 'hostingte', hostinge_verildi = now() WHERE id = ANY(%s) AND durum = 'bekliyor'",
                             (list(satir_idleri),)).rowcount

    def hostinge_verilemedi(self, satir_idleri: list[str], neden: str) -> int:
        """Hosting satırları kesin olarak reddetti (ör. gelen mesaj orada artık işlenmekte değil): gönderilmedi."""
        with self.baglan() as c, c.transaction():
            return c.execute("UPDATE giden SET durum = 'gonderilmedi', hata = %s WHERE id = ANY(%s) AND durum = 'bekliyor'",
                             (neden[:300], list(satir_idleri))).rowcount

    def alinma_anini_yenile(self, mesaj_id: str, an: float) -> None:
        """Aynı kanal mesajı hosting'ten yeniden alındı: hosting'teki satırın 600 sn'lik süresi bu andan yeniden başlar."""
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE mesajlar SET ham = jsonb_set(ham, '{_ajan_aldi}', to_jsonb(%s::float8)) WHERE id = %s", (an, mesaj_id))

    def hostinge_yeniden_dene(self, is_id: int) -> int:
        """Aynı kanal mesajı hosting kuyruğuna yeniden konup yeniden alındı: ilk işin hosting'e hiç verilemeyen (hosting
        reddetti ya da gelen satırı orada artık işlenmekte değildi) satırları yeniden 'bekliyor' olur ve bu yeni alımla
        hosting'e verilir. Hosting'e bir kez verilmiş satırlara dokunulmaz (gönderim tekrarı değildir)."""
        with self.baglan() as c, c.transaction():
            return c.execute("UPDATE giden SET durum = 'bekliyor', hata = NULL WHERE is_id = %s AND durum = 'gonderilmedi' "
                             "AND hostinge_verildi IS NULL", (is_id,)).rowcount

    def gonderilemeyen_sayisi(self, saat: int = 24, devir_sn: int = 300) -> dict:
        """Sağlık uyarısı için, son 'saat' saatte: gönderilmediği kesin (gonderilmedi), sonucu belirsiz (belirsiz), Meta'nın
        iletemedim dediği (teslim 'failed') satırlar; ve (süre sınırı olmadan) işi 'devir_sn' saniyeden uzun süre önce bittiği
        hâlde hâlâ hosting'e verilemeyen (bekliyor) satırlar."""
        with self.baglan() as c:
            r = c.execute("WITH s AS (SELECT now() - make_interval(hours => %s) AS t) "
                          "SELECT count(*) FILTER (WHERE g.durum = 'gonderilmedi' AND g.olusturuldu > s.t) AS gonderilmedi, "
                          "count(*) FILTER (WHERE g.durum = 'belirsiz' AND g.olusturuldu > s.t) AS belirsiz, "
                          "count(*) FILTER (WHERE g.teslim_durumu = 'failed' AND g.olusturuldu > s.t) AS meta_iletemedi, "
                          "count(*) FILTER (WHERE g.durum = 'bekliyor' AND j.durum IN ('bitti', 'basarisiz') "
                          "                 AND j.bitti < now() - make_interval(secs => %s)) AS devir_bekliyor "
                          "FROM giden g JOIN isler j ON j.id = g.is_id CROSS JOIN s", (saat, devir_sn)).fetchone()
        return dict(r)

    def esitlenecek_satirlar(self, en_fazla: int = 200, gun: int = 3) -> list[str]:
        """Hosting'e devredilmiş ve sonucu hosting'te değişebilecek satırlar, yeniden eskiye (son 'gun' gün; en çok 'en_fazla'):
        gönderimi süren (hostingte), sonucu belirsiz (Meta'nın imzalı durum bildirimi sonradan kabulü gösterebilir) ve kabul
        edilip teslim ya da hata bildirimi henüz gelmemiş satırlar (PDF: onay denetimi; metin: Meta 'failed' derse uyarı)."""
        with self.baglan() as c:
            return [r["id"] for r in c.execute(
                "SELECT id FROM giden WHERE hostinge_verildi IS NOT NULL AND (durum IN ('hostingte', 'belirsiz') OR (durum = 'kabul_edildi' "
                "AND teslim_zamani IS NULL AND coalesce(teslim_durumu, '') <> 'failed')) "
                "AND olusturuldu > now() - make_interval(days => %s) ORDER BY olusturuldu DESC LIMIT %s", (gun, en_fazla))]

    def hosting_durumu_isle(self, satir_id_: str, st: dict) -> None:
        """api.php giden_durum'un bir satırı → Postgres. Hosting durumları (feature.php): pending/uploading/sending → sürüyor;
        accepted/sent/delivered/read/failed (wamid'li) → API kabul etti (+ Meta'nın 'sent' anı ve teslim durumu); uncertain →
        belirsiz; held (hosting sonradan da göndermez) ya da yeniden denenmeyecek upload_failed (PDF'te 2. deneme, metinde
        ilki; feature.php::pm_kanal_tick) → gönderilmedi."""
        durum = st.get("state")
        if durum in ("accepted", "sent", "delivered", "read", "failed") and st.get("wamid"):
            self.gonderim_sonucu(satir_id_, "kabul_edildi", dis_id=st["wamid"], kabul_zamani=st.get("request_accepted_at"))
            if st.get("delivery_state") or st.get("sent_at"):
                self.teslim_bildir(satir_id_, st.get("delivery_state"), st.get("delivered_at"), st.get("sent_at"))
        elif durum == "uncertain":
            self.gonderim_sonucu(satir_id_, "belirsiz", hata=str(st.get("error") or "hosting: gönderim sonucu belirsiz")[:300])
        elif durum == "held" or (durum == "upload_failed" and (self._tur(satir_id_) != "document" or int(st.get("attempts") or 0) >= 2)):
            self.gonderim_sonucu(satir_id_, "gonderilmedi", hata=str(st.get("error") or f"hosting: {durum}")[:300])

    def _tur(self, satir_id_: str) -> str | None:
        with self.baglan() as c:
            r = c.execute("SELECT kind FROM giden WHERE id = %s", (satir_id_,)).fetchone()
        return r["kind"] if r else None

    # ───────────────────────── İE-06: bayi kimlik kartı (kaynak bu tablodur) ─────────────────────────
    ROLLER = ("bayi", "patron", "muhendis", "test")     # test: kuru koşunun sahte kartı (İE-07; göç 005)
    _BAYI_SUTUNLAR = "numara, kod, ad, hitap, firma, bolge, rol, aktif, kaynak, olusturuldu, guncellendi"

    def bayi_oku(self, numara) -> dict | None:
        with self.baglan() as c:
            return c.execute(f"SELECT {self._BAYI_SUTUNLAR} FROM bayiler WHERE numara = %s", (str(numara or ""),)).fetchone()

    def bayi_listesi(self) -> list[dict]:
        with self.baglan() as c:
            return c.execute(f"SELECT {self._BAYI_SUTUNLAR} FROM bayiler ORDER BY aktif DESC, (rol = 'patron') DESC, ad, numara").fetchall()

    def bayi_yaz(self, numara, *, ad: str = "", kod: str | None = None, hitap: str = "", firma: str = "", bolge: str = "", rol: str = "bayi",
                 aktif: bool = True, kaynak: str = "panel") -> dict:
        """Kimlik kartını yazar (yeni ya da güncelleme; numara değişmez). kod boşsa türetilir: patron → 'PATRON', değilse 'B' + son 4 hane
        (feature.php pm_kanal_bayi ile aynı). Değer denetimi: numara 8–15 hane, rol bilinen, metinler kırpılır."""
        numara = str(numara or "").strip()
        if not re.fullmatch(r"[1-9][0-9]{7,14}", numara):
            raise ValueError("numara geçersiz: yalnız rakam, ülke koduyla 8–15 hane")
        if rol not in self.ROLLER:
            raise ValueError(f"rol geçersiz: {rol!r}")
        kod = (str(kod or "").strip() or kod_turet(numara, rol))[:40]
        alanlar = (numara, kod, str(ad or "").strip()[:120], str(hitap or "").strip()[:40], str(firma or "").strip()[:120], str(bolge or "").strip()[:80],
                   rol, bool(aktif), kaynak)
        with self.baglan() as c, c.transaction():
            return c.execute(
                "INSERT INTO bayiler (numara, kod, ad, hitap, firma, bolge, rol, aktif, kaynak) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (numara) DO UPDATE SET kod = EXCLUDED.kod, ad = EXCLUDED.ad, hitap = EXCLUDED.hitap, firma = EXCLUDED.firma, "
                "bolge = EXCLUDED.bolge, rol = EXCLUDED.rol, aktif = EXCLUDED.aktif, kaynak = EXCLUDED.kaynak, guncellendi = now() "
                f"RETURNING {self._BAYI_SUTUNLAR}", alanlar).fetchone()

    # formun seçenekleri (`talep_formu`; testte karşılaştırılır) ve göç 009'un CHECK'leri; depo `talep_formu`'nu içe aktarmaz (Kapı M
    # paketi gibi yalnız depo.py'li kurulumlar)
    VARSAYILAN_ALANLARI = {"yapi_turu": ("prefabrik", "celik"), "kat_sayisi": (1, 2), "cati": ("besik", "tek_egimli", "kirma", "teras"),
                           "veranda": ("on", "yan", "arka", "kose")}

    @staticmethod
    def _varsayilanlar(c, numara) -> dict:
        r = c.execute("SELECT yapi_turu, kat_sayisi, cati, veranda FROM bayi_varsayilanlari WHERE numara = %s", (str(numara or ""),)).fetchone()
        return {a: v for a, v in (r or {}).items() if v is not None}

    def bayi_varsayilanlari(self, numara) -> dict:
        """İE-20 PR-2 (göç 009): kartın talep formu varsayılanları; yoksa {}. Boş alan dönmez."""
        with self.baglan() as c:
            return self._varsayilanlar(c, numara)

    @classmethod
    def varsayilan_denetle(cls, degerler: dict) -> dict:
        """Kartın form varsayılanları: yalnız bilinen alan ve değer (boş = varsayılan yok); geçersizse ValueError. Panel kartı yazmadan önce
        de çağırır (yarım kayıt olmasın)."""
        v = {}
        for a, izinli in cls.VARSAYILAN_ALANLARI.items():
            x = degerler.get(a)
            x = int(x) if a == "kat_sayisi" and str(x or "").isdigit() else (x or None)
            if x is not None and x not in izinli:
                raise ValueError(f"{a} geçersiz: {x!r}")
            v[a] = x
        return v

    def bayi_varsayilanlari_yaz(self, numara, **degerler) -> dict:
        """Kartın form varsayılanlarını yazar (`varsayilan_denetle`). Kart önce yazılmış olmalı."""
        v = self.varsayilan_denetle(degerler)
        with self.baglan() as c, c.transaction():
            c.execute("INSERT INTO bayi_varsayilanlari (numara, yapi_turu, kat_sayisi, cati, veranda) VALUES (%s, %s, %s, %s, %s) "
                      "ON CONFLICT (numara) DO UPDATE SET yapi_turu = EXCLUDED.yapi_turu, kat_sayisi = EXCLUDED.kat_sayisi, cati = EXCLUDED.cati, "
                      "veranda = EXCLUDED.veranda, guncellendi = now()",
                      (str(numara), v["yapi_turu"], v["kat_sayisi"], v["cati"], v["veranda"]))
        return {a: x for a, x in v.items() if x is not None}

    def test_kartlari(self) -> list[str]:
        """BK-07: rol='test' kartlarının numaraları (aktif ya da pasif; gönderici bunlardan doğan ya da bunlara giden satırı tutar)."""
        with self.baglan() as c:
            return [r["numara"] for r in c.execute("SELECT numara FROM bayiler WHERE rol = 'test'").fetchall()]

    def patron_numarasi(self) -> str | None:
        with self.baglan() as c:
            r = c.execute("SELECT numara FROM bayiler WHERE rol = 'patron' AND aktif ORDER BY olusturuldu, numara LIMIT 1").fetchone()
        return r["numara"] if r else None

    def gelen_bayisi(self, numara) -> dict | None:
        """Gelen satırın 'bayi' alanı (feature.php pm_kanal_bayi biçimi: kod, ad, firma, rol; İE-08: numara = bayi kartının anahtarı,
        D-09 antet numarası yalnız buradan okunur); kayıtlı ve aktif değilse None."""
        with self.baglan() as c:
            b = c.execute(f"SELECT {self._BAYI_SUTUNLAR} FROM bayiler WHERE numara = %s", (str(numara or ""),)).fetchone()
            if not b or not b["aktif"]:
                return None
            v = self._varsayilanlar(c, numara)      # İE-20 PR-2: talep formunun seçili değerleri (yalnız tanımlıysa); aynı bağlantı
        kart = {"kod": b["kod"] or kod_turet(numara, b["rol"]), "ad": b["ad"] or str(numara),
                "firma": b["firma"] or "", "rol": b["rol"], "numara": str(b["numara"]), "hitap": b["hitap"] or ""}     # İE-08 8b M5: hitap (D-06)
        return {**kart, "varsayilanlar": v} if v else kart

    # ───────────────────────── İE-22: WhatsApp'tan bayi kaydı (göç 010; akış kanal/kayit.py) ─────────────────────────
    _KAYIT_SEC = ("SELECT t.*, extract(epoch FROM now() - t.guncellendi)::float8 AS yas_sn, extract(epoch FROM now() - t.karar_zamani)::float8 AS karar_yas_sn, "
                  "extract(epoch FROM now() - t.hatirlatildi)::float8 AS hatirlatma_yas_sn, "
                  "extract(epoch FROM t.olusturuldu)::float8 AS t_olusturuldu, extract(epoch FROM t.karar_zamani)::float8 AS t_karar FROM kayit_talepleri t ")
    _KAYIT_YENI_24S = "SELECT count(*) AS n FROM kayit_talepleri WHERE olusturuldu > now() - interval '24 hours'"

    def _kayit_adimi(self, c, gelen: dict, is_id: int, kayit) -> dict | None:
        """kayitsiz_mesaj_kaydet'in işlemi içinde: numaranın hiç kartı yoksa kayıt adımı (kayit.karar → talep → kayit.satirlar). None: mesaj
        bugünkü sabit cevap yolundan geçer (kart var, pasif dahil; ret beklemesi; günlük tavan). Aynı numaranın eşzamanlı mesajları sıraya
        girer; yeni talep açılırken günlük tavan ortak kilitle yeniden sayılır (farklı numaralar aynı anda yazsa da tavan aşılmaz)."""
        numara = str(gelen["sender"]); mid = str(gelen["id"])
        c.execute("SELECT pg_advisory_xact_lock(7401002, hashtext(%s))", (numara,))
        if c.execute("SELECT 1 FROM bayiler WHERE numara = %s", (numara,)).fetchone():
            return None
        t = c.execute(self._KAYIT_SEC + "WHERE t.numara = %s ORDER BY t.id DESC LIMIT 1 FOR UPDATE OF t", (numara,)).fetchone()
        cevap_24s = c.execute("SELECT count(*) AS n FROM giden WHERE alici = %s AND tur = 'kayit' AND olusturuldu > now() - interval '24 hours'",
                              (numara,)).fetchone()["n"]
        k = kayit.karar({"talep": t, "cevap_24s": cevap_24s, "yeni_24s": c.execute(self._KAYIT_YENI_24S).fetchone()["n"],
                         "gunluk_en_cok": kayit.gunluk_en_cok}, gelen)
        if k["islem"] == "sabit":
            return None
        if k["islem"] == "sus":                          # cevap sınırı: talep olduğu gibi kalır, cevap yok
            c.execute("UPDATE isler SET sonuc = %s WHERE id = %s", (Jsonb({"eylem": "kayit", "gerekce": f"kayıt talebi: {t['durum']} (cevap sınırı)",
                                                                           "kayit": {"id": t["id"], "durum": t["durum"]}}), is_id))
            return {"durum": t["durum"], "talep_id": t["id"], "cevap": False}
        if k["islem"] == "yeni":
            c.execute("SELECT pg_advisory_xact_lock(7401003, 0)")          # günlük tavan: numara kilidinden sonra, hep aynı sırayla
            if c.execute(self._KAYIT_YENI_24S).fetchone()["n"] >= kayit.gunluk_en_cok:
                return None
            if k.get("kapat"):
                c.execute("UPDATE kayit_talepleri SET durum = 'zaman_asimi', guncellendi = now() WHERE id = %s", (int(k["kapat"]),))
            t = c.execute("INSERT INTO kayit_talepleri (numara, durum, ilk_mesaj_id, son_mesaj_id) VALUES (%s, 'ad', %s, %s) RETURNING *",
                          (numara, mid, mid)).fetchone()
        else:                                            # "onay bekliyor" hatırlatması talebin kendi zamanıyla (sabit cevabın sayacı ayrı)
            t = c.execute("UPDATE kayit_talepleri SET durum = %s, ad = coalesce(%s, ad), firma = coalesce(%s, firma), son_mesaj_id = %s, "
                          "guncellendi = now(), hatirlatildi = CASE WHEN %s THEN now() ELSE hatirlatildi END WHERE id = %s RETURNING *",
                          (k["durum"], k.get("ad"), k.get("firma"), mid, k["islem"] == "bekliyor" and bool(k.get("cevap")), t["id"])).fetchone()
        satirlar = kayit.satirlar(gelen, t, k)
        for s in satirlar:
            c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, satir) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                      (s["id"], is_id, mid, int(s["seq"]), s["to"], s.get("tur") or "cevap", s.get("kind") or "text", s.get("body") or "", Jsonb(s)))
        c.execute("UPDATE isler SET sonuc = %s WHERE id = %s",
                  (Jsonb({"eylem": "kayit", "gerekce": f"kayıt talebi: {t['durum']}", "kayit": {"id": t["id"], "durum": t["durum"]}}), is_id))
        return {"durum": t["durum"], "talep_id": t["id"], "cevap": any(s["to"] == numara for s in satirlar)}

    def kayit_talebi(self, talep_id: int) -> dict | None:
        with self.baglan() as c:
            return c.execute(self._KAYIT_SEC + "WHERE t.id = %s", (int(talep_id),)).fetchone()

    def son_kayit_talebi(self, numara) -> dict | None:
        """Panel: numaranın en son kayıt talebi (yoksa None)."""
        with self.baglan() as c:
            return c.execute(self._KAYIT_SEC + "WHERE t.numara = %s ORDER BY t.id DESC LIMIT 1", (str(numara or ""),)).fetchone()

    def kayit_bekleyen_sayisi(self) -> int:
        with self.baglan() as c:
            return c.execute("SELECT count(*) AS n FROM kayit_talepleri WHERE durum = 'onay_bekliyor'").fetchone()["n"]

    def _kayit_karari(self, c, talep_id: int, islem: str, kaynak: str, karar_mesaj_id: str | None = None) -> dict:
        """Onay: kart yoksa açılır (aktif, rol bayi, kaynak whatsapp; kod depo.bayi_yaz gibi türetilir) ve talep 'onaylandi'; red: 'reddedildi'.
        Kart karardan önce (elle) açıldıysa ezilmez, talep yine kapanır. Talep onay beklemiyorsa hiçbir şey yazılmaz. Dönen: {"sonuc":
        onaylandi | reddedildi | zaten | yok, "kart_var": karardan önce kart vardı, "kart_acildi", "talep"}."""
        if islem not in ("onay", "red"):
            raise ValueError(f"kayıt işlemi: {islem!r}")
        t = c.execute("SELECT * FROM kayit_talepleri WHERE id = %s FOR UPDATE", (int(talep_id),)).fetchone()
        if t is None or t["durum"] != "onay_bekliyor":
            return {"sonuc": "yok" if t is None else "zaten", "kart_var": False, "kart_acildi": False, "talep": t}
        kart_var = c.execute("SELECT 1 FROM bayiler WHERE numara = %s", (t["numara"],)).fetchone() is not None
        kart_acildi = False
        if islem == "onay" and not kart_var:
            kart_acildi = c.execute(
                "INSERT INTO bayiler (numara, kod, ad, firma, rol, aktif, kaynak) VALUES (%s, %s, %s, %s, 'bayi', true, 'whatsapp') "
                "ON CONFLICT (numara) DO NOTHING RETURNING numara", (t["numara"], kod_turet(t["numara"])[:40], t["ad"][:120], t["firma"][:120])).fetchone() is not None
        t = c.execute("UPDATE kayit_talepleri SET durum = %s, karar_kaynagi = %s, karar_mesaj_id = %s, karar_zamani = now(), guncellendi = now() "
                      "WHERE id = %s RETURNING *", ("onaylandi" if islem == "onay" else "reddedildi", kaynak, karar_mesaj_id, int(talep_id))).fetchone()
        return {"sonuc": t["durum"], "kart_var": kart_var, "kart_acildi": kart_acildi, "talep": t}

    def kayit_karari_yaz(self, talep_id: int, islem: str, satir_uret=None) -> dict:
        """Panel (yedek): Patron'un kararı tek işlemde; satir_uret(talep, islem, kart_var) → bayinin son mesajına bağlanacak satırlar
        (kanal/kayit.py::karar_satirlari: karşılama ya da red metni)."""
        with self.baglan() as c, c.transaction():
            r = self._kayit_karari(c, talep_id, islem, "panel")
            if r["sonuc"] in ("onaylandi", "reddedildi") and satir_uret is not None:
                satirlar = satir_uret(r["talep"], islem, r["kart_var"])
                if satirlar:
                    self._cipa_satir_yaz(c, r["talep"]["son_mesaj_id"], satirlar)
            return r

    def kayit_reddi_geri_al(self, talep_id: int) -> dict | None:
        """Panel: reddedilen talep yeniden onay bekler (CIO, 29.10: ret kalıcı engel değildir). Numaranın açık talebi ya da kartı varsa None."""
        try:
            with self.baglan() as c, c.transaction():
                return c.execute(
                    "UPDATE kayit_talepleri t SET durum = 'onay_bekliyor', karar_kaynagi = NULL, karar_mesaj_id = NULL, karar_zamani = NULL, "
                    "guncellendi = now() WHERE t.id = %s AND t.durum = 'reddedildi' AND NOT EXISTS (SELECT 1 FROM bayiler b WHERE b.numara = t.numara) "
                    "RETURNING t.*", (int(talep_id),)).fetchone()
        except psycopg.errors.UniqueViolation:                    # numaranın açık bir talebi var (kayit_talepleri_acik)
            return None

    # ───────────────────────── İE-06: webhook olayları, durum bildirimi, gönderim yardımcıları ─────────────────────────
    def olay_kaydet(self, anahtar: str, tur: str) -> bool:
        """Olay ilk kez görülüyorsa True (yazılır); Meta aynı olayı yeniden gönderdiyse False."""
        with self.baglan() as c, c.transaction():
            return c.execute("INSERT INTO webhook_olaylar (anahtar, tur) VALUES (%s, %s) ON CONFLICT (anahtar) DO NOTHING RETURNING anahtar",
                             (str(anahtar)[:200], tur)).fetchone() is not None

    def olay_var(self, anahtar: str) -> bool:
        with self.baglan() as c:
            return c.execute("SELECT 1 FROM webhook_olaylar WHERE anahtar = %s", (str(anahtar)[:200],)).fetchone() is not None

    def teslim_hatasi_yaz(self, satir_id_: str, hata: str) -> None:
        """Meta 'failed' bildirimi: hata metni yazılır, durum değişmez (feature.php pm_kanal_status ile aynı)."""
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE giden SET hata = %s WHERE id = %s", (hata[:300], satir_id_))

    YEDEK_SIRA = 1000               # yedek satırın sırası: 1000 + 10 × asıl satırın sırası + n (ajan satırlarıyla ve ERKEN_SIRA ile çakışmaz)

    def yedek_sirala(self, satir_id_: str) -> int:
        """İE-53: Meta'nın kabul etmediği ya da telefona ulaştıramadığı satırın yedeğini (`satir.yedek`: {"set", "satirlar"}) sıraya
        koyar; gönderici öteki satırlar gibi gönderir. Bir kez yazılır (aynı kimlik). Yedeğin seti artık açık değilse (bayi seçti, vazgeçti,
        yeni talep yazdı) yazılmaz. Dönen: yazılan satır sayısı."""
        with self.baglan() as c, c.transaction():
            r = c.execute("SELECT id, is_id, mesaj_id, sira, alici, kaynak, satir FROM giden WHERE id = %s FOR UPDATE", (satir_id_,)).fetchone()
            yedek = ((r or {}).get("satir") or {}).get("yedek") or {}
            satirlar = yedek.get("satirlar") or []
            if not satirlar or c.execute("SELECT 1 FROM secenek_setleri WHERE id = %s AND durum = 'acik'", (yedek.get("set"),)).fetchone() is None:
                return 0
            n = 0
            for i, s in enumerate(satirlar[:9], 1):
                sira = self.YEDEK_SIRA + 10 * int(r["sira"]) + i
                s = {**s, "id": satir_id(r["mesaj_id"], sira), "seq": sira, "to": r["alici"], "yedegi": r["id"]}
                n += c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, dosya, sha256, satir, kaynak) "
                               "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING",
                               (s["id"], r["is_id"], r["mesaj_id"], sira, r["alici"], s.get("tur") or "cevap", s.get("kind") or "text",
                                s.get("body") or "", s.get("file"), s.get("sha256"), Jsonb(s), r["kaynak"])).rowcount
            return n

    def son_gelen_zamani(self, numara) -> float | None:
        """Numaradan gelen son mesajın WhatsApp zamanı (epoch): Patron bildirimlerinde 24 saat penceresi için."""
        with self.baglan() as c:
            r = c.execute("SELECT extract(epoch FROM max(wa_zamani))::float8 AS t FROM mesajlar WHERE gonderen = %s AND wa_zamani <= now() "
                          "AND tur <> ALL(%s)", (str(numara), list(self.PENCERE_ACMAYAN))).fetchone()     # 8b: panelin başlangıç kaydı; İE-52: işaret
        return float(r["t"]) if r and r["t"] is not None else None

    def giden_durum_satiri(self, wamid: str, opaque: str | None) -> dict | None:
        """Meta durum bildiriminin satırı: wamid ile; yoksa biz_opaque_callback_data (= satır id) ile, yalnız wamid'i yazılamamış ve en az
        bir kez denenmiş satırda (feature.php pm_kanal_status ile aynı)."""
        with self.baglan() as c:
            r = c.execute("SELECT id, durum, dis_id, deneme, alici_cozuldu, teslim_durumu FROM giden WHERE dis_id = %s ORDER BY olusturuldu DESC LIMIT 1",
                          (wamid,)).fetchone()
            if r is None and opaque:
                r = c.execute("SELECT id, durum, dis_id, deneme, alici_cozuldu, teslim_durumu FROM giden WHERE id = %s AND dis_id IS NULL AND deneme >= 1",
                              (str(opaque)[:64],)).fetchone()
        return r

    def medya_id_kaydet(self, satir_id_: str, medya_id: str) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE giden SET medya_id = %s WHERE id = %s", (medya_id, satir_id_))

    def alici_cozuldu_kaydet(self, satir_id_: str, alici: str) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE giden SET alici_cozuldu = %s WHERE id = %s", (alici, satir_id_))

    def gonderim_geri_birak(self, satir_id_: str, hata: str) -> None:
        """Dış çağrı yapılmadan vazgeçildi ve bir kez daha denenecek (ör. medya yüklenemedi): satır yeniden 'bekliyor'."""
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE giden SET durum = 'bekliyor', hata = %s WHERE id = %s AND durum = 'gonderiliyor'", (hata[:300], satir_id_))

    def dry_run_tut(self) -> int:
        """dry_run: bekleyen satırlar gönderilmez, sonradan da gönderilmez (feature.php 'held')."""
        with self.baglan() as c, c.transaction():
            return c.execute("UPDATE giden SET durum = 'gonderilmedi', hata = 'dry_run: gönderilmedi (sonradan da gönderilmez)' "
                             "WHERE durum = 'bekliyor'").rowcount

    # ───────────────────────── İE-49: okundu / yazıyor ve alıntılı cevap ─────────────────────────
    OKUNDU_TAZE_SN = 600            # bundan eski mesaja bildirim gitmez (gönderici ya da ayar kapalıyken birikenler)
    YAZIYOR_YENILE_SN = 20          # Meta "yazıyor"u 25 saniye sonra kaldırır; iş sürerse önce yenilenir (başarısız deneme de bu arayla)
    YAZIYOR_EN_COK = 9              # mesaj başına en çok bildirim (~3 dakika)
    ARKA_ARKAYA_SN = 900            # cevapsız önceki mesaj bundan eskiyse "arka arkaya" sayılmaz

    def okundu_adaylari(self, phone_number_id: str, en_fazla: int = 5) -> list[dict]:
        """Okundu bildirilecek mesajlar: {id, suruyor}. Sahiplenilmiş (cevap verilecek) taze mesaj hiç bildirilmediyse; ya da işi sürüyorsa
        ve son bildirim eskidiyse (aynı bayinin yalnız son açık mesajı yenilenir). Test kartı (kuru koşu) ve başka numaradan gelen girmez."""
        acik = "('sirada', 'isleniyor')"
        with self.baglan() as c:
            return c.execute(
                f"SELECT m.id, j.durum IN {acik} AS suruyor FROM mesajlar m JOIN isler j ON j.mesaj_id = m.id "
                "WHERE m.sahiplenildi AND m.alindi > now() - make_interval(secs => %s) AND m.yaziyor_sayisi < %s "
                "AND (m.yaziyor_bildirildi IS NULL OR m.yaziyor_bildirildi < now() - make_interval(secs => %s)) "
                "AND m.id LIKE 'wamid.%%' AND m.ham->>'source' = 'Meta imzalı webhook' AND m.ham->>'phone_number_id' = %s "
                "AND NOT EXISTS (SELECT 1 FROM bayiler b WHERE b.numara = m.gonderen AND b.rol = 'test') "
                f"AND (m.okundu_bildirildi IS NULL OR (j.durum IN {acik} AND NOT EXISTS (SELECT 1 FROM mesajlar s JOIN isler sj ON sj.mesaj_id = s.id "
                f"     WHERE s.gonderen = m.gonderen AND s.sahiplenildi AND sj.durum IN {acik} AND (s.wa_zamani, s.alindi) > (m.wa_zamani, m.alindi)))) "
                "ORDER BY m.alindi LIMIT %s",
                (self.OKUNDU_TAZE_SN, self.YAZIYOR_EN_COK, self.YAZIYOR_YENILE_SN, str(phone_number_id), en_fazla)).fetchall()

    def okundu_denendi(self, mesaj_id: str) -> None:
        """Dış çağrıdan önce: deneme sayılır. Meta hata verirse aynı mesaj her turda değil, YAZIYOR_YENILE_SN arayla yeniden denenir."""
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE mesajlar SET yaziyor_bildirildi = now(), yaziyor_sayisi = yaziyor_sayisi + 1 WHERE id = %s", (mesaj_id,))

    def okundu_kaydet(self, mesaj_id: str) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE mesajlar SET okundu_bildirildi = coalesce(okundu_bildirildi, now()) WHERE id = %s", (mesaj_id,))

    def alinti_gerekir(self, satir_id_: str, mesaj_id: str) -> bool:
        """Bu satır bayinin mesajını alıntılasın mı: bayi arka arkaya yazdıysa evet, tek mesajda hayır. Arka arkaya: bu mesajdan sonra bir mesajı
        daha var, ya da bu mesaj geldiğinde önceki mesajının cevabı bitmemişti (işi sürüyordu ya da satırlarının hepsi gitmemişti; "hazırlıyorum"
        cevap sayılmaz). Cevabın yalnız ilk giden satırı alıntılar."""
        with self.baglan() as c:
            return c.execute(
                "SELECT 1 FROM mesajlar m WHERE m.id = %(m)s AND m.sahiplenildi "
                "AND NOT EXISTS (SELECT 1 FROM giden g WHERE g.mesaj_id = m.id AND g.alinti_id IS NOT NULL AND g.id <> %(g)s) "
                "AND EXISTS (SELECT 1 FROM mesajlar d WHERE d.gonderen = m.gonderen AND d.sahiplenildi AND d.id <> m.id AND ("
                "    (d.wa_zamani, d.alindi) > (m.wa_zamani, m.alindi) "
                "    OR (d.alindi > m.alindi - make_interval(secs => %(sn)s) AND ("
                "        EXISTS (SELECT 1 FROM isler j WHERE j.mesaj_id = d.id AND (j.bitti IS NULL OR j.bitti > m.alindi)) "
                "        OR EXISTS (SELECT 1 FROM giden g WHERE g.mesaj_id = d.id AND g.alici = d.gonderen AND g.kaynak = 'ajan' "
                "            AND g.durum NOT IN ('gonderilmedi', 'belirsiz') AND (g.kabul_zamani IS NULL OR g.kabul_zamani > m.alindi))))))",
                {"m": mesaj_id, "g": satir_id_, "sn": self.ARKA_ARKAYA_SN}).fetchone() is not None

    def alinti_yaz(self, satir_id_: str, mesaj_id: str) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE giden SET alinti_id = %s WHERE id = %s", (mesaj_id, satir_id_))

    # ───────────────────────── İE-06: gelen medya ─────────────────────────
    def gelen_dosya_ekle(self, mesaj_id: str, medya_id: str, dosya_adi: str | None, mime: str | None) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("INSERT INTO gelen_dosyalar (mesaj_id, medya_id, dosya_adi, mime) VALUES (%s, %s, %s, %s) ON CONFLICT (mesaj_id, medya_id) DO NOTHING",
                      (mesaj_id, str(medya_id)[:64], (dosya_adi or None) and str(dosya_adi)[:200], (mime or None) and str(mime)[:100]))

    def gelen_dosya_sayisi(self, gonderen, saat: int = 24) -> int:
        """Gönderenin son 'saat' saatte kaydedilen gelen dosyası (kayıtsız gönderen için indirme tavanı; webhook)."""
        with self.baglan() as c:
            return c.execute("SELECT count(*) AS n FROM gelen_dosyalar d JOIN mesajlar m ON m.id = d.mesaj_id WHERE m.gonderen = %s "
                             "AND d.olusturuldu > now() - make_interval(hours => %s)", (str(gonderen), saat)).fetchone()["n"]

    def bekleyen_gelen_dosyalar(self, en_fazla: int = 20) -> list[dict]:
        with self.baglan() as c:
            return c.execute("SELECT d.id, d.mesaj_id, d.medya_id, d.dosya_adi, d.mime, d.deneme, m.gonderen FROM gelen_dosyalar d "
                             "JOIN mesajlar m ON m.id = d.mesaj_id WHERE d.yol IS NULL AND d.deneme < 3 ORDER BY d.olusturuldu LIMIT %s", (en_fazla,)).fetchall()

    def gelen_dosya_indirildi(self, id_: int, yol: str, mime: str, boyut: int, sha256: str) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE gelen_dosyalar SET yol = %s, mime = %s, boyut = %s, sha256 = %s, indirildi = now(), hata = NULL WHERE id = %s",
                      (yol, mime, boyut, sha256, id_))

    def gelen_dosya_hatasi(self, id_: int, hata: str) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("UPDATE gelen_dosyalar SET deneme = deneme + 1, hata = %s WHERE id = %s", (hata[:300], id_))

    def gelen_dosya(self, id_: int) -> dict | None:
        with self.baglan() as c:
            return c.execute("SELECT d.*, m.gonderen FROM gelen_dosyalar d JOIN mesajlar m ON m.id = d.mesaj_id WHERE d.id = %s", (id_,)).fetchone()

    # ───────────────────────── İE-06: panel sorguları ─────────────────────────
    def konusma_listesi(self, en_fazla: int = 200) -> list[dict]:
        """Gelen kutusu: gönderen başına son mesaj, sayı ve (varsa) bayi kartı; yeniden eskiye."""
        with self.baglan() as c:
            return c.execute(
                "SELECT g.gonderen, g.n, extract(epoch FROM g.son)::float8 AS son, s.metin AS son_metin, s.tur AS son_tur, s.sahiplenildi, "
                "b.ad, b.kod, b.rol, b.firma, b.aktif FROM (SELECT gonderen, count(*) AS n, max(wa_zamani) AS son FROM mesajlar WHERE tur <> ALL(%s) "
                "GROUP BY gonderen) g LEFT JOIN LATERAL (SELECT metin, tur, sahiplenildi FROM mesajlar WHERE gonderen = g.gonderen AND tur <> ALL(%s) "
                "ORDER BY wa_zamani DESC, alindi DESC LIMIT 1) s ON true "
                "LEFT JOIN bayiler b ON b.numara = g.gonderen ORDER BY g.son DESC LIMIT %s", (*[list(self.PENCERE_ACMAYAN)] * 2, en_fazla)).fetchall()

    def konusma_mesajlari(self, numara: str, en_fazla: int = 300) -> list[dict]:
        """Bir numaranın gelen ve giden mesajları, zaman sırasıyla (giden: durum, teslim durumu, kaynak (ajan | panel), hata ve İE-51
        kayan resim kartları ile)."""
        with self.baglan() as c:
            return c.execute(
                "SELECT * FROM ("
                " SELECT 'gelen' AS yon, id, tur AS kind, metin AS govde, extract(epoch FROM wa_zamani)::float8 AS zaman, NULL::text AS durum, "
                "        NULL::text AS teslim, sahiplenildi, ham->>'reply_id' AS reply_id, NULL::text AS dosya_adi, NULL::text AS kaynak, NULL::text AS hata, "
                "        NULL::jsonb AS kartlar, ham->'konum' AS konum, ham->'kisi' AS kisi "
                "        FROM mesajlar WHERE gonderen = %s AND tur <> 'panel_ilk_temas' "
                " UNION ALL "
                " SELECT 'giden', id, kind, govde, extract(epoch FROM olusturuldu)::float8, durum, teslim_durumu, true, NULL, (satir->>'filename'), kaynak, hata, "
                "        satir#>'{interactive,action,cards}', NULL::jsonb, NULL::jsonb "
                "        FROM giden WHERE alici = %s OR alici_cozuldu = %s"
                ") x ORDER BY zaman DESC, id LIMIT %s", (numara, numara, numara, en_fazla)).fetchall()[::-1]

    def ev_konumlari(self, numara: str) -> list[dict]:
        """İE-52: bayinin evlerinin arsa konumları (yeniden eskiye): {is_emri_no, konum}."""
        with self.baglan() as c:
            return c.execute("SELECT ilk_is_emri_no AS is_emri_no, konum FROM projeler WHERE gonderen = %s AND konum IS NOT NULL ORDER BY id DESC LIMIT 20",
                             (str(numara),)).fetchall()

    # ───────────────────────── İE-07: panelden gönderim ─────────────────────────
    PANEL_SIRA_BASI = 101           # ajan satırları 1..n; panel satırları 101'den (açık işin isi_bitir'iyle UNIQUE çakışmasın)

    def son_gelen_mesaj(self, numara: str) -> dict | None:
        """Numaranın son gelen mesajı (ham) ve iş kimliği: panel satırının ebeveyni. Hiç mesaj yoksa None."""
        with self.baglan() as c:
            return c.execute("SELECT m.id, m.ham, j.id AS is_id, extract(epoch FROM m.wa_zamani)::float8 AS zaman FROM mesajlar m "
                             "JOIN isler j ON j.mesaj_id = m.id WHERE m.gonderen = %s AND m.tur <> ALL(%s) ORDER BY m.wa_zamani DESC, j.id DESC LIMIT 1",
                             (str(numara), list(self.PENCERE_ACMAYAN))).fetchone()

    def panel_giden_ekle(self, numara: str, satir_uret) -> str:
        """Panelden yazılan satırı (metin, PDF, şablon) bayinin SON gelen mesajına ve onun işine bağlı olarak yazar; giden.kaynak = 'panel'.
        satir_uret(gelen_ham, sira) → worker.giden_metin biçiminde satır. Gönderici kuralları aynen uygulanır; penceresi bayinin son
        mesajından ölçülür (kanal/gonderici.py). Hiç mesaj yoksa ValueError('gelen_yok')."""
        with self.baglan() as c, c.transaction():
            r = c.execute("SELECT m.id, m.ham, j.id AS is_id FROM mesajlar m JOIN isler j ON j.mesaj_id = m.id WHERE m.gonderen = %s "
                          "AND m.tur <> ALL(%s) ORDER BY m.wa_zamani DESC, j.id DESC LIMIT 1 FOR UPDATE OF m",
                          (str(numara), list(self.PENCERE_ACMAYAN))).fetchone()
            if r is None:
                raise ValueError("gelen_yok")
            n = c.execute("SELECT greatest(coalesce(max(sira), 0) + 1, %s) AS n FROM giden WHERE mesaj_id = %s", (self.PANEL_SIRA_BASI, r["id"])).fetchone()["n"]
            s = dict(satir_uret(r["ham"], int(n))); s["kaynak"] = "panel"; s["id"] = satir_id(r["id"], int(n)); s["seq"] = int(n)
            c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, dosya, sha256, satir, kaynak) "
                      "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'panel')",
                      (s["id"], r["is_id"], r["id"], int(n), str(numara), s.get("tur") or "cevap", s.get("kind") or "text", s.get("body") or "",
                       s.get("file"), s.get("sha256"), Jsonb(s)))
            return s["id"]

    ILK_TEMAS_TURU = "panel_ilk_temas"         # İE-08 8b M4: panelin hiç yazmamış karta açtığı başlangıç kaydı (gerçek gelen mesaj değil)
    ILK_TEMAS_KAYNAGI = "panel ilk temas"      # kanal/gonderici.py ILK_TEMAS_KAYNAGI ile aynı (testle denetlenir)
    PENCERE_ACMAYAN = (ILK_TEMAS_TURU, "reaction")      # bayinin mesajı sayılmayan kayıtlar (İE-52: kanal/isaret.py TUR)

    def ilk_temas_ekle(self, numara: str, satir_uret) -> str:
        """İE-08 8b M4 (İE-07 bulgusu b): kartın gelen mesajı yokken panelden şablon (karşılama, bilgi hazır). Satır gerçek bir gelen
        mesaja bağlanamadığı için bir başlangıç kaydı açılır: mesajlar.tur 'panel_ilk_temas', kaynak 'panel', iş 'bitti'. Bu kayıt pencere
        açmaz (son_gelen_zamani saymaz), panelin metin/PDF çapası olmaz; gönderici ona bağlı yalnız panel şablonunu gönderir."""
        import uuid
        numara = str(numara); mid = "panel.ilk." + uuid.uuid4().hex[:20]
        ham = {"id": mid, "sender": numara, "type": self.ILK_TEMAS_TURU, "text": "", "timestamp": int(time.time()), "source": self.ILK_TEMAS_KAYNAGI,
               "role": "bayi"}
        with self.baglan() as c, c.transaction():
            c.execute("INSERT INTO mesajlar (id, gonderen, tur, metin, wa_zamani, ham, kaynak, sahiplenildi) VALUES (%s, %s, %s, '', now(), %s, 'panel', true)",
                      (mid, numara, self.ILK_TEMAS_TURU, Jsonb(ham)))
            j = c.execute("INSERT INTO isler (mesaj_id, gonderen, durum, sonuc, basladi, bitti) VALUES (%s, %s, 'bitti', %s, now(), now()) RETURNING id",
                          (mid, numara, Jsonb({"eylem": "ilk_temas", "gerekce": "panelden şablon"}))).fetchone()
            n = self.PANEL_SIRA_BASI
            s = dict(satir_uret(ham, n)); s.update(kaynak="panel", id=satir_id(mid, n), seq=n, inbound_id=mid)
            c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, satir, kaynak) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'panel')",
                      (s["id"], j["id"], mid, n, numara, s.get("tur") or "bildirim", s.get("kind") or "template", s.get("body") or "", Jsonb(s)))
            return s["id"]

    def son_is_emri_no(self, numara: str) -> str | None:
        """Bayinin son DOĞRULANMIŞ revizyonunun İş Emri numarası; 'dosyalarınız hazır' şablonunun {{2}} değişkeni. Yoksa None."""
        with self.baglan() as c:
            r = c.execute("SELECT is_emri_no FROM revizyonlar WHERE gonderen = %s AND dogrulandi ORDER BY id DESC LIMIT 1", (str(numara),)).fetchone()
        return str(r["is_emri_no"]) if r and r.get("is_emri_no") else None

    def kardes_metin_durumu(self, mesaj_id: str, alici: str, sira: int, dugmeli: bool = False) -> str | None:
        """Şablon satırına eşlik eden metin satırının durumu (aynı mesaj ve alıcı, daha küçük sıra, en yakını). Yoksa None. dugmeli: şablon
        satırı düğmeli mesaja eşlik ediyor (İE-22 kayıt talebi; satırda kardes_dugmeli); yalnız o zaman düğmeli satır da sayılır."""
        turler = ["text", "interactive"] if dugmeli else ["text"]
        with self.baglan() as c:
            r = c.execute("SELECT durum FROM giden WHERE mesaj_id = %s AND alici = %s AND kind = ANY(%s) AND sira < %s "
                          "ORDER BY sira DESC LIMIT 1", (mesaj_id, alici, turler, sira)).fetchone()
        return r["durum"] if r else None

    def gelen_dosyalari(self, numara: str) -> list[dict]:
        with self.baglan() as c:
            return c.execute("SELECT d.id, d.mesaj_id, d.dosya_adi, d.mime, d.boyut, d.yol IS NOT NULL AS indirildi, d.hata, "
                             "extract(epoch FROM d.olusturuldu)::float8 AS zaman FROM gelen_dosyalar d JOIN mesajlar m ON m.id = d.mesaj_id "
                             "WHERE m.gonderen = %s ORDER BY d.olusturuldu DESC", (numara,)).fetchall()

    def panel_giris_kaydet(self, sonuc: str, ip_ozeti: str | None) -> None:
        with self.baglan() as c, c.transaction():
            c.execute("INSERT INTO panel_girisler (sonuc, ip_ozeti) VALUES (%s, %s)", (sonuc, ip_ozeti))

    def panel_basarisiz_sayisi(self, dakika: int = 15, ip_ozeti: str | None = None) -> int:
        """Son 'dakika' dakikadaki başarısız girişler (ip_ozeti verilirse yalnız o IP'den)."""
        with self.baglan() as c:
            return c.execute("SELECT count(*) AS n FROM panel_girisler WHERE sonuc = 'basarisiz' AND zaman > now() - make_interval(mins => %s) "
                             "AND (%s::text IS NULL OR ip_ozeti = %s)", (dakika, ip_ozeti, ip_ozeti)).fetchone()["n"]

    def sayimlar(self) -> dict:
        """/saglik ve durum.sh için sayılar (numara ve metin yok)."""
        with self.baglan() as c:
            return c.execute(
                "SELECT (SELECT count(*) FROM isler WHERE durum IN ('sirada', 'isleniyor')) AS acik_is, "
                "(SELECT count(*) FROM giden WHERE durum = 'bekliyor') AS bekleyen_giden, "
                "(SELECT count(*) FROM giden WHERE durum = 'belirsiz' AND olusturuldu > now() - interval '24 hours') AS belirsiz_24s, "
                "(SELECT count(*) FROM giden WHERE durum = 'gonderilmedi' AND olusturuldu > now() - interval '24 hours') AS gonderilmedi_24s, "
                "(SELECT count(*) FROM mesajlar WHERE alindi > now() - interval '24 hours' AND tur <> ALL(%s)) AS gelen_24s, "
                "(SELECT count(*) FROM gelen_dosyalar WHERE yol IS NULL AND deneme < 3) AS bekleyen_medya, "
                "(SELECT count(*) FROM bayiler WHERE aktif) AS aktif_bayi", (list(self.PENCERE_ACMAYAN),)).fetchone()

    # ───────────────────────── İE-08 8b: mühendis teknik kontrolü (göç 006) ─────────────────────────
    CIPA_SIRA_BASI = 201            # bayinin onay mesajına sonradan bağlanan satırlar (mühendis kararı, hatırlatma); panel 101'den
    _KONTROL_SEC = ("SELECT k.*, extract(epoch FROM k.olusturuldu)::float8 AS t_olusturuldu, extract(epoch FROM k.sure_baslangici)::float8 AS t_baslangic, "
                    "extract(epoch FROM k.dosya_gonderildi)::float8 AS t_dosya, extract(epoch FROM k.karar_zamani)::float8 AS t_karar, "
                    "extract(epoch FROM k.son_hatirlatma)::float8 AS t_son_hatirlatma, extract(epoch FROM k.gecikme_bildirildi)::float8 AS t_gecikme, "
                    "extract(epoch FROM k.patron_son_hatirlatma)::float8 AS t_patron_son, "
                    "extract(epoch FROM k.zaman_asimi)::float8 AS t_zaman_asimi, extract(epoch FROM k.yeniden_acildi)::float8 AS t_yeniden, "
                    "extract(epoch FROM k.plan_degisti)::float8 AS t_plan_degisti FROM muhendis_kontrolleri k ")
    _KONTROL_ALANLARI = {"durum", "dosya_gonderildi", "karar_zamani", "son_hatirlatma", "hatirlatma_sayisi", "gecikme_bildirildi", "bekleyen",
                         "not_", "listeler", "patron_durum", "patron_hatirlatma_sayisi", "patron_son_hatirlatma",
                         "zaman_asimi", "yeniden_acildi", "plan_degisti", "sure_baslangici"}      # BK-10 (göç 011)
    SIMDI = "__simdi__"            # güncellemede zaman alanı için: veritabanının now()'u
    _KONTROL_ZAMANLARI = {"dosya_gonderildi", "karar_zamani", "son_hatirlatma", "gecikme_bildirildi", "patron_son_hatirlatma",
                          "zaman_asimi", "yeniden_acildi", "plan_degisti", "sure_baslangici"}

    def muhendis_numarasi(self) -> str | None:
        """Aktif mühendis kartı (rol = muhendis; birden çoksa ilk girilen). Yoksa None: bildirim gitmez, Patron'a söylenir."""
        with self.baglan() as c:
            r = c.execute("SELECT numara FROM bayiler WHERE rol = 'muhendis' AND aktif ORDER BY olusturuldu, numara LIMIT 1").fetchone()
        return r["numara"] if r else None

    def _kontrol_ac(self, c, gelen: dict, bayi_kod, k: dict) -> None:
        c.execute("INSERT INTO muhendis_kontrolleri (is_emri_no, rev, bayi, bayi_kod, onay_mesaj_id, muhendis, durum, sure_baslangici) "
                  "VALUES (%s, %s, %s, %s, %s, %s, %s, to_timestamp(%s)) ON CONFLICT (is_emri_no, rev) DO NOTHING",
                  (k["is_emri_no"], int(k["rev"]), gelen["sender"], bayi_kod, gelen["id"], k.get("muhendis"), k.get("durum") or "bekliyor",
                   float(k.get("sure_baslangici") or time.time())))

    def _kontrol_guncelle(self, c, kid: int, alanlar: dict) -> None:
        parca, deger = [], []
        for a, v in alanlar.items():
            if a not in self._KONTROL_ALANLARI:
                raise ValueError(f"kontrol alanı: {a!r}")
            if v == self.SIMDI:
                parca.append(f"{a} = now()")
            elif a in self._KONTROL_ZAMANLARI and isinstance(v, (int, float)):
                parca.append(f"{a} = to_timestamp(%s)"); deger.append(float(v))      # hatırlatma turu kendi saatini yazar (belirlenimci)
            else:
                parca.append(f"{a} = %s"); deger.append(Jsonb(v) if a == "listeler" else v)
        if parca:
            c.execute(f"UPDATE muhendis_kontrolleri SET {', '.join(parca)} WHERE id = %s", (*deger, int(kid)))

    def _cipa_satir_yaz(self, c, mesaj_id: str, satirlar: list[dict]) -> list[str]:
        """Satırları var olan bir gelen mesaja (çapa: bayinin onay mesajı) ve onun işine bağlar; sıra CIPA_SIRA_BASI'ndan. Gönderici
        Patron ve MUHENDIS satırlarının penceresini alıcının son mesajından ölçer; 'sistem' kaynaklı bayi satırında da öyle."""
        r = c.execute("SELECT m.id, j.id AS is_id FROM mesajlar m JOIN isler j ON j.mesaj_id = m.id WHERE m.id = %s FOR UPDATE OF m",
                      (mesaj_id,)).fetchone()
        if r is None:
            raise ValueError("çapa mesajı yok")
        n = c.execute("SELECT greatest(coalesce(max(sira), 0) + 1, %s) AS n FROM giden WHERE mesaj_id = %s", (self.CIPA_SIRA_BASI, mesaj_id)).fetchone()["n"]
        idler = []
        for s in satirlar:
            s = dict(s); s.update(id=satir_id(mesaj_id, int(n)), seq=int(n), inbound_id=mesaj_id); s.setdefault("kaynak", "sistem")
            c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, dosya, sha256, satir, kaynak) "
                      "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                      (s["id"], r["is_id"], mesaj_id, int(n), s["to"], s.get("tur") or "cevap", s.get("kind") or "text", s.get("body") or "",
                       s.get("file"), s.get("sha256"), Jsonb(s), s["kaynak"]))
            idler.append(s["id"]); n += 1
        return idler

    def kontrol_satir_ekle(self, kid: int, mesaj_id: str, satirlar: list[dict], guncelle: dict | None = None,
                           beklenen: dict | None = None) -> list[str]:
        """Hatırlatma turu: satırlar ve kontrol güncellemesi tek işlemde (yarım kalırsa ikisi de yazılmaz). beklenen verilirse kontrol
        kilitlenir ve alanları hâlâ o değerdeyse yazılır (arada Fiyat verildi ya da mühendisin kararı: ücretli hatırlatma gitmez)."""
        with self.baglan() as c, c.transaction():
            if beklenen:
                r = c.execute("SELECT durum, patron_durum FROM muhendis_kontrolleri WHERE id = %s FOR UPDATE", (int(kid),)).fetchone()
                if r is None or any(r[a] != v for a, v in beklenen.items()):
                    return []
            idler = self._cipa_satir_yaz(c, mesaj_id, satirlar) if satirlar else []
            if guncelle:
                self._kontrol_guncelle(c, kid, guncelle)
            return idler

    def muhendis_kontrolu(self, is_emri_no: str, rev: int) -> dict | None:
        with self.baglan() as c:
            return c.execute(self._KONTROL_SEC + "WHERE k.is_emri_no = %s AND k.rev = %s", (str(is_emri_no), int(rev))).fetchone()

    def muhendisin_acik_kontrolu(self, numara: str, bekleyen: str | None = None) -> dict | None:
        """Mühendisin karar bekleyen en son kontrolü (dosyayı en son istediği; yoksa en yeni). bekleyen verilirse yalnız o durumda olan."""
        with self.baglan() as c:
            return c.execute(self._KONTROL_SEC + "WHERE k.muhendis = %s AND k.durum IN ('bekliyor', 'duzeltme') "
                             "AND (%s::text IS NULL OR k.bekleyen = %s) ORDER BY coalesce(k.dosya_gonderildi, k.olusturuldu) DESC, k.id DESC LIMIT 1",
                             (str(numara), bekleyen, bekleyen)).fetchone()

    def onceki_mesajdan_gecen(self, gonderen: str, mesaj_id: str) -> float | None:
        """D-19 (b): bu mesajla göndericinin bir önceki mesajı arasındaki süre (sn; WhatsApp gönderim anları); önceki mesaj yoksa None."""
        with self.baglan() as c:
            r = c.execute("SELECT extract(epoch FROM m.wa_zamani - max(o.wa_zamani))::float8 AS sn FROM mesajlar m "
                          "JOIN mesajlar o ON o.gonderen = m.gonderen AND o.id <> m.id AND o.wa_zamani <= m.wa_zamani AND o.tur <> 'reaction' "
                          "WHERE m.id = %s AND m.gonderen = %s GROUP BY m.wa_zamani", (mesaj_id, gonderen)).fetchone()
        return float(r["sn"]) if r and r["sn"] is not None else None

    def muhendisin_son_karari(self, numara: str, en_cok_sn: float) -> dict | None:
        """BK-10: mühendisin "Patron'a gönder" dediği en son kontrol (karar en_cok_sn içinde verildiyse; plan değişmediyse). Karardan sonra
        gelen Excel buna bağlanır."""
        with self.baglan() as c:
            return c.execute(self._KONTROL_SEC + "WHERE k.muhendis = %s AND k.durum = 'patrona_gonderildi' AND k.plan_degisti IS NULL "
                             "AND k.karar_zamani > now() - make_interval(secs => %s) ORDER BY k.karar_zamani DESC, k.id DESC LIMIT 1",
                             (str(numara), float(en_cok_sn))).fetchone()

    def projenin_kontrolleri(self, proje_id: int, rev: int) -> list[dict]:
        """BK-10 (rehber §4: plan değişirse önceki onaylar düşer): projenin rev'den önceki revizyonlarına açılmış, plan değişikliği henüz
        işlenmemiş kontroller."""
        with self.baglan() as c:
            return c.execute(self._KONTROL_SEC + "WHERE k.plan_degisti IS NULL AND k.rev < %s AND EXISTS (SELECT 1 FROM revizyonlar r "
                             "WHERE r.proje_id = %s AND r.is_emri_no = k.is_emri_no AND r.rev = k.rev) ORDER BY k.id",
                             (int(rev), int(proje_id))).fetchall()

    def kontrol(self, kid: int) -> dict | None:
        with self.baglan() as c:
            return c.execute(self._KONTROL_SEC + "WHERE k.id = %s", (int(kid),)).fetchone()

    def kontrol_yeniden_ac(self, kid: int, satir_uret) -> bool:
        """BK-10 (D-19): Patron zaman aşımına düşen kontrolü panelden yeniden açar. Kontrol 'bekliyor'a döner, hatırlatma sayaçları sıfırlanır,
        24 saat ve cevap süresi bu andan sayılır; mühendise bildirim şablonu bayinin onay mesajına bağlanır (satir_uret(kontrol) → satırlar).
        Hepsi tek işlemde; kontrol zaman aşımında değilse (ya da plan değiştiyse) hiçbir şey yazılmaz."""
        with self.baglan() as c, c.transaction():
            k = c.execute(self._KONTROL_SEC + "WHERE k.id = %s FOR UPDATE", (int(kid),)).fetchone()
            if k is None or k["durum"] != "zaman_asimi" or k["plan_degisti"] is not None or not k["muhendis"]:
                return False
            self._kontrol_guncelle(c, kid, {"durum": "bekliyor", "yeniden_acildi": self.SIMDI, "sure_baslangici": self.SIMDI,
                                            "hatirlatma_sayisi": 0, "son_hatirlatma": None, "gecikme_bildirildi": None})
            self._cipa_satir_yaz(c, k["onay_mesaj_id"], satir_uret(k))
            return True

    def hatirlatma_adaylari(self) -> list[dict]:
        with self.baglan() as c:
            return c.execute(self._KONTROL_SEC + "WHERE (k.durum = 'bekliyor' AND k.muhendis IS NOT NULL) OR k.patron_durum = 'bekliyor' "
                             "ORDER BY k.id").fetchall()

    def kontroller(self, bayi: str | None = None, limit: int = 50) -> list[dict]:
        """Panel: mühendis kontrolleri (en yeni önce); bayi verilirse o kartın."""
        with self.baglan() as c:
            return c.execute(self._KONTROL_SEC + "WHERE (%s::text IS NULL OR k.bayi = %s) ORDER BY k.id DESC LIMIT %s",
                             (bayi, bayi, int(limit))).fetchall()

    def fiyat_verildi(self, kid: int) -> bool:
        """Panel 'Fiyat verildi': Patron hatırlatmaları durur."""
        with self.baglan() as c, c.transaction():
            return c.execute("UPDATE muhendis_kontrolleri SET patron_durum = 'fiyat_verildi' WHERE id = %s AND patron_durum = 'bekliyor' RETURNING id",
                             (int(kid),)).fetchone() is not None

    def patron_hatirlatma_durdur(self, bayi: str) -> int:
        """Panelden bayiye gönderim (metin, PDF, şablon): o bayinin fiyat bekleyen kontrollerinde Patron hatırlatması durur."""
        with self.baglan() as c, c.transaction():
            return len(c.execute("UPDATE muhendis_kontrolleri SET patron_durum = 'durdu' WHERE bayi = %s AND patron_durum = 'bekliyor' RETURNING id",
                                 (str(bayi),)).fetchall())

    # ───────────────────────── İE-50: sondaki onay kapısı (göç 014; kanal/onay_kapisi.py) ─────────────────────────
    _KAPI_ALANLARI = {"durum", "satir_id", "bekleyen", "bekleyen_zamani", "konusma", "muhendis", "muhendis_cevabi", "karar_zamani", "ozet", "plan_durumu"}

    def _kapi_ac(self, c, k: dict) -> None:
        """Lokman'ın kararını bekleyen kayıt. Aynı planın önceki açık kayıtları kapanır (bayinin öteki evinin kontrolü sürer); aynı
        revizyon için yeniden teklif istendiyse kayıt yeniden açılır."""
        c.execute("UPDATE onay_kapisi SET durum = 'degisti', karar_zamani = now(), bekleyen = NULL, konusma = NULL "
                  "WHERE bayi = %s AND durum IN ('lokmanda', 'muhendiste') AND is_emri_no = %s AND rev <> %s", (k["bayi"], k["is_emri_no"], int(k["rev"])))
        c.execute("INSERT INTO onay_kapisi (is_emri_no, rev, bayi, bayi_kod, bayi_rev, duzeltme, cipa_mesaj_id, plan_durumu, ozet, satir_id) "
                  "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                  "ON CONFLICT (is_emri_no, rev) DO UPDATE SET durum = 'lokmanda', cipa_mesaj_id = EXCLUDED.cipa_mesaj_id, bayi_rev = EXCLUDED.bayi_rev, "
                  "duzeltme = EXCLUDED.duzeltme, plan_durumu = EXCLUDED.plan_durumu, "
                  "ozet = EXCLUDED.ozet, satir_id = EXCLUDED.satir_id, bekleyen = NULL, konusma = NULL, muhendis_cevabi = NULL, karar_zamani = NULL",
                  (k["is_emri_no"], int(k["rev"]), k["bayi"], k.get("bayi_kod"), int(k["bayi_rev"]), bool(k.get("duzeltme")), k["cipa_mesaj_id"],
                   Jsonb(k["plan_durumu"]), k["ozet"], k["satir_id"]))

    def _kapi_guncelle(self, c, kid: int, alanlar: dict, beklenen) -> None:
        r = c.execute("SELECT durum FROM onay_kapisi WHERE id = %s FOR UPDATE", (int(kid),)).fetchone()
        if r is None or r["durum"] not in beklenen:
            raise Cakisma(f"onay kapısı {kid}: kayıt bu arada değişti ({(r or {}).get('durum')})")
        parca, deger = [], []
        for a, v in alanlar.items():
            if a not in self._KAPI_ALANLARI:
                raise ValueError(f"onay kapısı alanı: {a!r}")
            if v == self.SIMDI:
                parca.append(f"{a} = now()")
            else:
                parca.append(f"{a} = %s"); deger.append(Jsonb(v) if a in ("konusma", "plan_durumu") and v is not None else v)
        c.execute(f"UPDATE onay_kapisi SET {', '.join(parca)} WHERE id = %s", (*deger, int(kid)))
        if alanlar.get("bekleyen") == "patron_notu":    # Lokman'ın sıradaki yazısı tek planın düzeltmesidir: en son "Düzelt" dediği
            c.execute("UPDATE onay_kapisi SET bekleyen = NULL, konusma = NULL WHERE bekleyen = 'patron_notu' AND id <> %s", (int(kid),))

    def kapi(self, is_emri_no: str, rev: int) -> dict | None:
        with self.baglan() as c:
            return c.execute("SELECT * FROM onay_kapisi WHERE is_emri_no = %s AND rev = %s", (str(is_emri_no), int(rev))).fetchone()

    def acik_kapilar(self, bayi: str) -> list[dict]:
        """Bayinin son kontrolde bekleyen planları."""
        with self.baglan() as c:
            return c.execute("SELECT * FROM onay_kapisi WHERE bayi = %s AND durum IN ('lokmanda', 'muhendiste') ORDER BY id", (bayi,)).fetchall()

    def kapi_bekleyen(self, bekleyen: str, en_cok_sn: float, muhendis: str | None = None) -> dict | None:
        """Not beklenen en son kayıt ('patron_notu' | 'muhendis_notu'); süresi geçen sayılmaz."""
        with self.baglan() as c:
            return c.execute("SELECT * FROM onay_kapisi WHERE bekleyen = %s AND durum IN ('lokmanda', 'muhendiste') "
                             "AND bekleyen_zamani > now() - make_interval(secs => %s) AND (%s::text IS NULL OR muhendis = %s) "
                             "ORDER BY bekleyen_zamani DESC, id DESC LIMIT 1", (bekleyen, float(en_cok_sn), muhendis, muhendis)).fetchone()

    def gitmeyen_kapilar(self) -> list[dict]:
        """Lokman'ın kararını bekleyen ama düğmeli mesajı 24 saat penceresi kapalı olduğu için gitmeyen kayıtlar (satırıyla)."""
        with self.baglan() as c:
            return c.execute("SELECT k.id, g.satir FROM onay_kapisi k JOIN giden g ON g.id = k.satir_id WHERE k.durum = 'lokmanda' "
                             "AND g.durum = 'gonderilmedi' AND g.hata LIKE '%%reply_window_closed%%' ORDER BY k.id").fetchall()

    def giden_kaydi(self, satir_id: str | None) -> dict | None:
        """Giden satırın hosting biçimi, kendi kimliğiyle (`giden.id`)."""
        with self.baglan() as c:
            r = c.execute("SELECT satir FROM giden WHERE id = %s", (str(satir_id or ""),)).fetchone()
        return r["satir"] if r else None

    def revizyon_kaydi(self, is_emri_no: str, rev: int) -> dict | None:
        with self.baglan() as c:
            return c.execute("SELECT * FROM revizyonlar WHERE is_emri_no = %s AND rev = %s ORDER BY id DESC LIMIT 1", (str(is_emri_no), int(rev))).fetchone()

    def mesajin_dosyasi(self, mesaj_id: str) -> dict | None:
        """Gelen mesajın (mühendisin gönderdiği Excel) indirilen dosyası; indirilmediyse yol NULL."""
        with self.baglan() as c:
            return c.execute("SELECT * FROM gelen_dosyalar WHERE mesaj_id = %s ORDER BY id LIMIT 1", (str(mesaj_id),)).fetchone()
