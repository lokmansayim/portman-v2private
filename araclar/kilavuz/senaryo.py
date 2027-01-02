"""BK-92 (D-169), D-288 · Kılavuzdaki Portman mesajlarını main'deki akış koduyla üretir (D-28).

Kılavuzun dört yolu (Talep formu, çizim, hazır ev, değiştirmek) `kanal/worker.isle` ve `kanal/menu.isle` ile yürür: canlıdaki gibi aynı kod,
aynı Motor; LLM yok, Postgres yok, WhatsApp yok. Bayinin düz sözü elle kurulmuş `Talep`tir, çizimin okuması kayıtlıdır. Katalog canlının kabul
kümesinden seçilmiş evlerle kurulur. Dönen: {anahtar: {"bas", "metin", "butonlar", "kartlar", "liste", "cta", "pdf"}}; `gorseller=<klasör>`
verilirse Motor'un çizdiği resimler ve kart resimleri de oraya yazılır.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

DEPO = Path(__file__).resolve().parents[2]
for _y in (DEPO, DEPO / "kanal"):
    if str(_y) not in sys.path:
        sys.path.insert(0, str(_y))

from beyin.katalog import Katalog  # noqa: E402
from beyin.konusma import Konusma  # noqa: E402

BAYI = {"kod": "B01", "ad": "Örnek Bayi", "rol": "bayi", "numara": "900000000101"}       # gerçek olmayan numara (kuru koşu kartı gibi)
KABUL = {"PA01", "PA02", "PA03", "PA04", "PA05", "PA06", "PA07", "PA08", "PA06K", "PA06C", "PA54"}
OKUMA = DEPO / "testler" / "gorsel" / "veri" / "TK01_okuma.json"                        # 2. yol: örnek çizimin kayıtlı okuması
CIZIM = Path(__file__).with_name("girdi") / "ornek_cizim.jpeg"                         # aynı çizimin resmi (bayinin göndereceği gibi)
_BASLIK = re.compile(r"^\*([^*\n]+)\*\n(.*)$", re.S)
STANDART = {"kaplama": "trapez", "cati_rengi": "antrasit", "yukseklik": "250", "dis_duvar": "100", "ic_duvar": "60", "tavan": "asma", "pencere_rengi": "beyaz"}


class KilavuzHatasi(RuntimeError):
    """Sohbet kılavuzun beklediği yoldan gitmedi: kod değişmiş, kılavuz metni yeniden bakılmalı."""


def ayar(okuma: Path) -> dict:
    """Kılavuzun anlattığı akış: altı adım, son kontrol, formlar, kayan kartlar, menü, konum (`kanal/ayarlar.py`'nin anahtarları)."""
    return {"backend": "manuel", "mesaj_katmani": True, "patron_teknik_not": False, "standart_adimi": {"acik": True, "onay_kapisi": True},
            "talep_formu": {"acik": True, "taslak": False, "talep_flow_id": "1", "revizyon_flow_id": "2", "prefabrik_flow_id": "3", "standart_flow_id": "4",
                            "album_flow_id": "5"},
            "kayan_kart": {"acik": True, "taban_url": "https://portman.ornek.invalid/kart"}, "menu": {"acik": True}, "konum_isteme": {"acik": True},
            "gorsel_okuma": {"acik": True, "backend": "manuel", "hazir_dosya": str(okuma), "bekle_sn": 0}}


def mesaj_ozeti(s: dict) -> dict:
    """Giden satırın bayinin gördüğü hâli."""
    i = s.get("interactive") or {}
    a = i.get("action") or {}
    b = _BASLIK.match(s.get("body") or "")
    d = {"bas": b[1] if b else "", "metin": b[2] if b else s.get("body") or "", "butonlar": []}
    if i.get("type") == "button":
        d["butonlar"] = [{"id": x["reply"]["id"], "baslik": x["reply"]["title"]} for x in a["buttons"]]
    elif i.get("type") == "flow":
        d["cta"] = a["parameters"]["flow_cta"]
    elif i.get("type") == "cta_url":
        d["cta"] = a["parameters"]["display_text"]
    elif i.get("type") == "location_request_message":
        d["cta"] = "Konum gönder"                       # düğmeyi WhatsApp çizer; adı telefonun dilindedir
    elif i.get("type") == "list":
        d["liste"] = [{"id": r["id"], "baslik": r["title"], "aciklama": r.get("description") or ""} for x in a["sections"] for r in x["rows"]]
    elif i.get("type") == "carousel":
        d["kartlar"] = []
        for k in a["cards"]:
            [q] = [x["quick_reply"] for x in k["action"]["buttons"]]
            d["kartlar"].append({"metin": k["body"]["text"], "resim": k["header"]["image"]["link"].rsplit("/", 1)[1]})
            d["butonlar"].append({"id": q["id"], "baslik": q["title"]})
    if s.get("kind") == "document":
        d["pdf"] = s["filename"]
    return d


class Sohbet:
    """Bir bayinin sohbeti; her çağrı bir mesajdır ve Portman'ın bayiye giden satırlarını döner."""

    def __init__(self, kok: Path, ayarlar: dict, ad: str):
        self.k, self.ayar, self.kok, self.ad, self.n = Konusma(BAYI["numara"], kok=kok / ad), ayarlar, kok / "projeler", ad, 0
        self.kat, self.satirlar, self.sonuc = Katalog(kabul_edilmis=KABUL), [], {}

    def _isle(self, tur: str, metin: str, cikarim: dict | None = None, **ek) -> list[dict]:
        import kalici
        import konum as KO
        import menu as MN
        import worker as W
        self.n += 1
        g = {"id": f"wamid.{self.ad}{self.n:02d}", "sender": BAYI["numara"], "role": "bayi", "bayi": BAYI, "type": tur, "text": metin, "name": "",
             "timestamp": int(time.time()), **ek}
        eski, self.satirlar = self.satirlar, []
        if g.get("form"):
            cikarim = {**(cikarim or {}), "form": W.form_cikarimi(g, self.k.d, None)}
        komut = MN.coz(g, self.ayar)
        if komut:
            c = MN.isle(None, g, self.k, self.ayar, komut)
        else:
            c = W.isle(g, self.ayar, k=self.k, cikarim=cikarim, proje_koku=self.kok, katalog=self.kat,
                       giden_bul=(lambda _: next((s for s in reversed(eski) if s.get("interactive")), None)) if g.get("reply_id") else None)
            if c["sonuc"].get("standart_adimi") == "teklif":      # kalıcı akış: onay yazıldı, konum istenir (kalici.bir_is)
                KO.istek_kancasi(g, self.k, c, self.ayar)
        if c["sonuc"].get("eylem") == "hata":
            raise KilavuzHatasi(f"{self.ad}: {c['sonuc']}")
        self.satirlar, self.sonuc = [s for s in c["satirlar"] if s.get("to") == BAYI["numara"]], c["sonuc"]
        assert kalici                                     # yol eki: worker'ın geç içe aktarmaları aynı klasörden
        return self.satirlar

    def yaz(self, metin: str, **alan) -> list[dict]:
        t = {"niyet": "diger", "guven": "yuksek", "ozet": metin[:80], **alan}
        return self._isle("text", metin, {"talep": t, "meta": {"backend": "kilavuz"}})

    def bas(self, baslik: str) -> list[dict]:
        """Son mesajlardaki düğme, kart ya da liste satırı; başlığıyla."""
        for s in reversed(self.satirlar):
            o = mesaj_ozeti(s)
            for x in o["butonlar"] + o.get("liste", []):
                if x["baslik"] == baslik:
                    return self._isle("interactive", baslik, None, reply_id=x["id"], context_id=s["id"])
        raise KilavuzHatasi(f"{self.ad}: düğme yok: {baslik} ({[mesaj_ozeti(s)['butonlar'] for s in self.satirlar]})")

    def form(self, **alan) -> list[dict]:
        import talep_formu as TF
        s = next((s for s in reversed(self.satirlar) if (s.get("interactive") or {}).get("type") == "flow"), None)
        if s is None:
            raise KilavuzHatasi(f"{self.ad}: form yok: {[x.get('body') for x in self.satirlar]}")
        oz = TF.cevap_ozeti(json.dumps({"flow_token": TF.satir_tokeni(s), **alan}, ensure_ascii=False))
        return self._isle("interactive", TF.metin(oz), None, form=oz)


class _Planlar:
    """"Planlarım" listesinin kaydı (Postgres yok): bayinin üç planı."""

    def __init__(self, planlar: list[dict]):
        self.planlar = planlar

    def son_planlar(self, gonderen: str, en_cok: int) -> list[dict]:
        return self.planlar[:en_cok]

    def kabul_edilmis_adaylar(self) -> set[str]:
        return KABUL


def _tek(m: dict, anahtar: str, satirlar: list[dict], ne: str) -> dict:
    """Satırlardan istenen mesaj: 'dugme' | 'form' | 'kart' | 'liste' | 'metin' | 'konum'; plan mesajının PDF'i de yazılır."""
    sec = {"dugme": lambda o: o["butonlar"] and "kartlar" not in o, "form": lambda o: o.get("cta") and o["cta"] != "Konum gönder", "kart": lambda o: o.get("kartlar"),
           "liste": lambda o: o.get("liste"), "konum": lambda o: o.get("cta") == "Konum gönder", "metin": lambda o: not o.get("cta") and not o["butonlar"]}[ne]
    oz = [(mesaj_ozeti(s), s) for s in satirlar]
    uyan = [x for x in oz if sec(x[0])]
    if not uyan:
        raise KilavuzHatasi(f"{anahtar}: {ne} beklenirdi: {[x[0] for x in oz]}")
    m[anahtar] = uyan[0][0]
    if (pdf := next((x[0]["pdf"] for x in oz if x[0].get("pdf")), None)) and ne == "dugme":
        m[anahtar]["pdf"] = pdf
    return uyan[0][1]


def _form_yolu(s: Sohbet, m: dict, resim, kartlar) -> None:
    """1 · Talep formuyla: form → kartlar → plan → çatı → özet → teklif → sonuç."""
    import onay_kapisi as OK
    _tek(m, "form.ilk", s.yaz("Yeni ev planı istiyorum"), "form")
    _tek(m, "form.evler", s.form(kat="1", oda="2+1", alan="85", **{**STANDART, "ic_duvar": "100"}), "kart")
    kartlar("form.evler", "k")
    resim(_tek(m, "form.plan", s.bas("Seç: PA-06"), "dugme"), "plan")
    _tek(m, "form.cati", s.bas("Onayla"), "kart")
    kartlar("form.cati", "c")
    resim(_tek(m, "form.ozet", s.bas("Seç: PA-06-K"), "dugme"), "ozet")
    x = s.bas("Teklif iste")
    _tek(m, "form.teklif", x, "metin")
    _tek(m, "form.konum", x, "konum")
    m["form.sonuc"] = mesaj_ozeti({"body": OK.sonuc_metni(s.k.d, s.kat, False)})


def _cizim_yolu(s: Sohbet, m: dict, resim, kartlar) -> None:
    """2 · Çizimle: Standartlar formu okumadan önce gider → okuma → plan."""
    import worker as W
    dosya = {"yol": str(CIZIM), "mime": "image/jpeg", "boyut": CIZIM.stat().st_size}
    g = {"id": "wamid.CIZIM01", "sender": BAYI["numara"], "role": "bayi", "bayi": BAYI, "type": "image", "text": ""}
    form = W.erken_standart_formu(g, None, s.ayar, dosya, 99)
    _tek(m, "cizim.form", [form], "form")
    resim(_tek(m, "cizim.okuma", s._isle("image", "", {"erken_form": True, "gorsel": W.gorsel_oku(g, s.ayar, dosya)}), "dugme"), "yerlesim")
    okuma, s.satirlar = s.satirlar, [form]
    _tek(m, "cizim.form_cevabi", s.form(**STANDART), "dugme")
    s.satirlar = okuma
    resim(_tek(m, "cizim.plan", s.bas("Doğru"), "dugme"), "plan3")


def _album_yolu(s: Sohbet, m: dict, resim, kartlar) -> None:
    """3 · Hazır evden: albüm → plan → çatı → özellikler formu → özet."""
    _tek(m, "album.ilk", s.yaz("Hazır evleri görmek istiyorum"), "form")
    _tek(m, "album.plan", s.form(kod="PA06"), "dugme")
    _tek(m, "album.cati", s.bas("Onayla"), "kart")
    kartlar("album.cati", "c")
    _tek(m, "album.ozellik", s.bas("Seç: PA-06"), "form")
    _tek(m, "album.ozet", s.form(**STANDART), "dugme")


def _revize_yolu(s: Sohbet, m: dict, resim, kartlar) -> None:
    """4 · Değiştirmek: "Revize et" → pencere → ölçü → r02 → listede olmayan istek → Planlarım."""
    s.yaz("Hazır evleri görmek istiyorum")
    s.form(kod="PA06")
    _tek(m, "revize.liste", s.bas("Revize et"), "liste")
    _tek(m, "revize.pencere", s.bas("Pencere ölçüsü"), "liste")
    _tek(m, "revize.olcu", s.bas("Mutfak · sol duvar"), "dugme")
    resim(_tek(m, "revize.r02", s.bas("120x120"), "dugme"), "r02")
    _tek(m, "revize.anlasilmadi", s.yaz("şu girişi biraz ferahlatsak mı", niyet="revizyon", ozel_istekler=["girişi ferahlatmak"]), "dugme")
    m["planlarim"] = _planlarim(s)


YOLLAR = {"FORM": _form_yolu, "CIZIM": _cizim_yolu, "ALBUM": _album_yolu, "REVIZE": _revize_yolu}


def yol_uret(ad: str, gorseller: str | None = None) -> dict:
    """Bir yolun mesajları; kendi sürecinde koşar (`worker.KANAL` kart resimlerinin klasörü için geçici klasöre alınır)."""
    import worker as W
    m: dict[str, dict] = {}

    def resim(satir: dict, adi: str) -> None:
        if gorseller and satir.get("file"):
            shutil.copyfile(satir["file"], Path(gorseller) / f"{adi}.png")

    def kartlar(anahtar: str, onek: str) -> None:
        for x, b in zip(m[anahtar]["kartlar"], m[anahtar]["butonlar"]):
            adi = f"{onek}_{b['id'].rsplit(':', 1)[1]}"
            if gorseller:
                shutil.copyfile(W.KANAL / "yayin" / "kart" / x["resim"], Path(gorseller) / f"{adi}.png")
            x["resim"] = adi
    with tempfile.TemporaryDirectory(prefix="kilavuz_") as d:
        kok = Path(d)
        (kok / "kanal" / "yayin" / "kart").mkdir(parents=True)
        okuma = kok / "okuma.json"
        okuma.write_text(json.dumps({"okuma": json.loads(OKUMA.read_text(encoding="utf-8")), "duzeltme": None}, ensure_ascii=False), encoding="utf-8")
        onceki, W.KANAL = W.KANAL, kok / "kanal"
        try:
            YOLLAR[ad](Sohbet(kok, ayar(okuma), ad), m, resim, kartlar)
        finally:
            W.KANAL = onceki
    return m


def uret(gorseller: Path | None = None) -> dict:
    """Dört yol aynı anda, her biri kendi sürecinde."""
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing
    with ProcessPoolExecutor(max_workers=len(YOLLAR), mp_context=multiprocessing.get_context("spawn")) as havuz:
        isler = [havuz.submit(yol_uret, ad, str(gorseller) if gorseller else None) for ad in YOLLAR]
        return {a: x for i in isler for a, x in i.result().items()}


def _planlarim(s: Sohbet) -> dict:
    """"Planlarım" listesi üç kayıtla: bu sohbetin planı, bayinin çizdirdiği plan, onaylanmamış eski plan."""
    import menu as MN
    from beyin import gorsel_okuma as GO

    def plan(no: int, kaynak: str, ie: dict) -> dict:
        return {**ie, "is_emri_no": f"PM-B01-20270102-{no:05d}", "revizyon": 1, "talep": {"kaynak": kaynak}}
    okuma = GO.CizimOkumasi.model_validate(json.loads(OKUMA.read_text(encoding="utf-8")))
    cizim = GO.is_emri_prefabrik(GO.denetle(okuma)["kanonik"], okuma)[0]
    hazir = json.loads(s.kat.sablon_yolu("PA54").read_text(encoding="utf-8"))
    kayit = [{"is_emri_no": x["is_emri_no"], "rev": int(x.get("revizyon") or 1), "durum": du, "is_emri": x, "pdf_yolu": __file__}
             for x, du in ((s.k.d["son_is_emri"], "onay_bekliyor"), (plan(2, GO.KAYNAK, cizim), "onaylandi"), (plan(1, "PA54", hazir), "zaman_asimi"))]
    g = {"id": "wamid.PLANLAR", "sender": BAYI["numara"], "role": "bayi", "bayi": BAYI, "type": "text", "text": "/planlarim", "name": ""}
    return mesaj_ozeti(MN.isle(_Planlar(kayit), g, s.k, s.ayar, "planlarim")["satirlar"][0])
