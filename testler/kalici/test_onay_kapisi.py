"""İE-50 (D-277, D-285, D-297) · sondaki onay kapısı, kalıcı akış (gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM yok).

Lokman, 26 Aralık 2026 20:34:42 UTC: "bayi yine en sona kadar gitsin … en son bana veya mühendise gider"; 2 Ocak 2027 08:14:04 UTC kartı "Evet,
taslaktaki gibi" (Adım 6: Doğru, Düzelt, Mühendise gönder). Denenen: kararların yolu ve bayiye ne zaman ne gittiği.

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_onay_kapisi.py -q
"""
from __future__ import annotations

import json
import time

import pytest
from conftest import mesaj, sahte_uret, sorgu, talep, tek

import kalici
import onay_kapisi as OK
from test_adimli_akis import AKIS, Gorusme, goru
from test_cati_onaydan_sonra import _pf_kabul
from test_celik_akisi import hizli_genel, isle_hepsi  # noqa: F401  (hizli_genel: fixture)
from test_muhendis import satirlar
from test_standart_adimi import DIGER, PA06, bayi, dugmeler, durum, rev, revler

PATRON, MUHENDIS = "900000000900", "900000000901"
KAPI = {**AKIS, "standart_adimi": {"acik": True, "onay_kapisi": True}}
SALON = talep("revizyon", "salon penceresi 200x210", varyantlar=[{"tur": "pencere_degistir", "aciklama": "salon ön penceresi 200x210 olsun",
                                                                  "parametreler": {"mahal": "salon", "yeni": "200x210"}}])


class Kontrol(Gorusme):
    """Bayi teklif isteyene kadar yürüyen görüşme ve Lokman'ın, mühendisin mesajları."""

    def __init__(self, depo, wa):
        super().__init__(depo, wa, KAPI)
        depo.bayi_yaz(PATRON, ad="Patron", rol="patron", hitap="Bey")
        depo.bayi_yaz(MUHENDIS, ad="Mühendis", rol="muhendis")
        cati = self.bas(self.yaz("PA-06 olsun", PA06)[0], "Onayla")[0]
        ozet = self.form(self.bas(cati, "2. PA-06-K")[-1], ic_duvar="100", musteri="Ayşe Kaya")[0]
        self.cipa_ozet = self.g
        self.teklif = self.bas(ozet, "Teklif iste")
        self.cipa = self.g

    def ust(self, kim: str, metin: str, t: dict | None = None, **ek) -> list[dict]:
        time.sleep(1.1)
        g = {**mesaj(metin, t, numara=kim, bayi=self.depo.gelen_bayisi(kim)), "role": "patron" if kim == PATRON else "muhendis", **ek}
        assert self.depo.mesaj_kaydet(g)
        [self.r] = isle_hepsi(self.depo, KAPI)
        kalici.gonder(self.depo, self.wa)
        self.g = g
        return satirlar(self.depo, g["id"])

    def karar(self, satir: dict, baslik: str, kim: str = PATRON) -> list[dict]:
        return self.ust(kim, baslik, reply_id=dugmeler(satir)[baslik], type="interactive")

    def bayiye(self) -> list[str]:
        """Bayinin teklif isteğinden sonra okuduğu metinler (kararlar da o mesaja yazılır)."""
        return [s["body"] for s in bayi(self.depo, self.cipa) if s["kind"] not in ("document", "template")]


@pytest.fixture
def k(depo, wa, hizli_motor):
    return Kontrol(depo, wa)


@pytest.fixture
def dosyali(monkeypatch):
    """Hızlı Motor, gerçek Motor gibi manifest ve plan görseli de yazar: bayiye giden görsel ve PDF denenir."""
    from motor import dxf_out
    from PIL import Image

    def uret(ie, hedef, *a, **ek):
        m = sahte_uret(ie, hedef)
        (hedef / "manifest.json").write_text(json.dumps({"pdf": m["pdf"]}), encoding="utf-8")
        Image.new("RGB", (40, 60), "white").save(hedef / "plan_bayi.png")
        return m
    monkeypatch.setattr(dxf_out, "uret", uret)


def kontrol_mesaji(ss: list[dict], dugme: str = "Doğru") -> dict:
    [x] = [s for s in ss if dugme in dugmeler(s)]
    return x


def test_dogru(depo, k):
    """Bayi "kontrol ediliyor" okur, Lokman özeti ve üç düğmeyi alır; "Doğru"dan sonra bayi sonucu okur. İkinci "Doğru" işlem yapmaz."""
    assert k.teklif[0]["body"].startswith("*Adım 6 / 6 · Kontrol ve teklif*\nTeklif isteğinizi aldım. Planınız PortatifEv'de kontrol ediliyor.")
    m = kontrol_mesaji(satirlar(depo, k.cipa["id"]))
    assert m["_alici"] == "PATRON" and list(dugmeler(m)) == ["Doğru", "Düzelt", "Mühendise gönder"]
    assert m["body"] == ("TSTA kodlu bayi teklif istiyor.\nEv: PA-06, 2+1, 87 m²\nÇatı: kırma\nStandart dışı: iç duvar 100 mm\n\nPlan doğru mu?")
    once = k.bayiye()
    assert "Sonucu bu sohbete yazacağım." in k.yaz("teklif ne zaman gelir", talep("soru", "teklif"))[-1]["body"] and k.bayiye() == once
    [cevap] = k.karar(m, "Doğru")
    assert cevap["_alici"] == "PATRON" and cevap["body"].endswith("doğru. Bayiye yazdım. Teklif sizde.")
    assert k.bayiye()[len(once):] == ["*Planınız kontrol edildi*\nPA-06, çatı kırma, iç duvar 100 mm.\nTeklifiniz hazırlanıyor. PDF olarak bu sohbete gelir."]
    assert tek(depo, "SELECT durum FROM onay_kapisi")["durum"] == "onaylandi" and "kontrolde" not in durum(depo)["standart_adimi"]
    assert k.karar(m, "Doğru")[0]["body"].endswith("için kararınız kayıtlı: doğru.") and len(k.bayiye()) == len(once) + 1


def test_duzelt(depo, k):
    """"Düzelt": Lokman'ın yazısı bayinin konuşmasının kopyasında yürür; yeni plan bayiye değil Lokman'a gelir. "Doğru" deyince bayi düzeltildiğini
    okur. Vazgeçme planı değiştirmez."""
    m, once = kontrol_mesaji(satirlar(depo, k.cipa["id"])), k.bayiye()
    son = rev(depo)["rev"]
    assert k.karar(m, "Düzelt")[0]["body"] == OK.DUZELT_SORUSU
    [x] = k.ust(PATRON, "vazgeç", DIGER)
    assert x["body"] == f"{OK.VAZGECTI}\n\n{OK.SORU_SONU}" and dugmeler(x) == dugmeler(m) and rev(depo)["rev"] == son
    k.karar(m, "Düzelt")
    ss = k.ust(PATRON, "salon ön penceresi 200x210 olsun", SALON)
    yeni = kontrol_mesaji(ss)
    assert {s["_alici"] for s in ss} == {"PATRON"} and k.bayiye() == once
    assert "Plan değişikliği: salon penceresi (ön) 200x210" in yeni["body"] and rev(depo)["rev"] == son + 1, yeni["body"]
    assert "düzeltildi; son çizimin düğmelerini kullanın." in k.karar(m, "Doğru")[0]["body"]             # eski çizimin düğmesi
    k.karar(yeni, "Doğru")
    assert k.bayiye()[len(once)] == ("*Planınız kontrol edildi*\nPA-06, çatı kırma, iç duvar 100 mm.\nPortatifEv planınızı düzeltti. Son çizim ektedir. "
                                     "Uymayan yer varsa yazın.\nTeklifiniz hazırlanıyor. PDF olarak bu sohbete gelir.")
    assert (rev(depo)["rev"], rev(depo)["durum"]) == (son + 1, "onaylandi")


def test_duzeltilen_plan_dogrudan_sonra_gider(depo, wa, dosyali):
    """Lokman'ın düzelttiği plan "Doğru"ya kadar bayiye görünmez: konuşması ve "Planlarım" kendi planındadır. Sonra yeni görsel ve PDF gider."""
    k = Kontrol(depo, wa)
    m, son = kontrol_mesaji(satirlar(depo, k.cipa["id"])), rev(depo)["rev"]
    assert m["kind"] == "interactive" and m["file"].endswith("plan_bayi.png")
    k.karar(m, "Düzelt")
    yeni = kontrol_mesaji(k.ust(PATRON, "salon ön penceresi 200x210 olsun", SALON))
    d = durum(depo)
    assert d["son_is_emri"]["revizyon"] == d["standart_adimi"]["rev"] == son and rev(depo)["rev"] == son + 1
    assert goru(k.yaz("planlarım"))[-1][1] == [f"PA-06-K r{son:02d}"]
    once = len(bayi(depo, k.cipa))
    k.karar(yeni, "Doğru")
    [metin, sablon, gorsel, pdf] = bayi(depo, k.cipa)[once:]
    assert "Son çizim ektedir." in metin["body"] and sablon["kind"] == "template" and gorsel["kind"] == "image"
    assert pdf["filename"] == f"PA-06-K r{son + 1:02d}.pdf" and pdf["file"].endswith(f"_r{son + 1:02d}.pdf")
    d = durum(depo)
    assert d["son_is_emri"]["revizyon"] == d["standart_adimi"]["rev"] == son + 1 and "kontrolde" not in d["standart_adimi"]
    assert goru(k.yaz("planlarım"))[-1][1] == [f"PA-06-K r{son + 1:02d}"]


def test_bayi_baska_eve_gecince_ilk_teklif_surer(depo, k):
    """Bayi ilk evin kontrolü sürerken ikinci eve başladı: ilk evin düzeltmesi ve "Doğru"su işler, bayi sonucunu okur; konuşması ikinci evde
    kalır. İkinci evde "iptal" ilk teklifi kapatmaz."""
    m, son = kontrol_mesaji(satirlar(depo, k.cipa["id"])), rev(depo)["rev"]
    _pf_kabul(depo, ("PA04",))
    k.yaz("yeni talep: PA-04 olsun", talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik"))
    ikinci = durum(depo)["son_is_emri"]["is_emri_no"]
    assert ikinci != tek(depo, "SELECT is_emri_no FROM onay_kapisi")["is_emri_no"]
    k.karar(m, "Düzelt")
    yeni = kontrol_mesaji(k.ust(PATRON, "salon ön penceresi 200x210 olsun", SALON))
    assert durum(depo)["son_is_emri"]["is_emri_no"] == ikinci
    k.yaz("iptal", talep("red", "iptal"))
    once = k.bayiye()
    k.karar(yeni, "Doğru")
    assert k.bayiye()[len(once)].startswith("*Planınız kontrol edildi*\nPA-06, çatı kırma, iç duvar 100 mm.\nPortatifEv planınızı düzeltti.")
    assert sorgu(depo, "SELECT rev, durum FROM onay_kapisi ORDER BY rev") == [{"rev": son, "durum": "duzeltildi"}, {"rev": son + 1, "durum": "onaylandi"}]
    assert tek(depo, "SELECT durum FROM revizyonlar WHERE rev = %s AND is_emri_no <> %s", son + 1, ikinci)["durum"] == "onaylandi"
    assert not durum(depo).get("son_is_emri")


def test_iptal_kontrolu_kapatir(depo, k):
    """Bayi talebini kapattı: kontrol kapanır, "Doğru" bayiye gitmez."""
    m = kontrol_mesaji(satirlar(depo, k.cipa["id"]))
    k.yaz("iptal", talep("red", "iptal"))
    once = k.bayiye()
    assert tek(depo, "SELECT durum FROM onay_kapisi")["durum"] == "degisti"
    assert k.karar(m, "Doğru")[0]["body"].startswith("Bayi bu arada planı değiştirdi ya da talebi kapattı") and k.bayiye() == once


def test_tekliften_sonra_yazilan_not_lokmana_gider(depo, k):
    """Bayi teklif istedikten sonra "Lokman Bey'e not" yazdı: not düğmeleriyle Lokman'a gelir, içindeki numara maskelidir."""
    liste = k.bas(next(s for s in bayi(depo, k.cipa_ozet) if "Değiştir" in dugmeler(s)), "Değiştir")[0]
    k.bas(liste, "Lokman Bey'e not")
    k.yaz("müşteriyi 0532 000 00 11 numaradan arayın")
    x = kontrol_mesaji(satirlar(depo, k.g["id"]))
    assert x["_alici"] == "PATRON" and "TSTA kodlu bayi teklif isteğinden sonra not yazdı" in x["body"] and "532 000" not in x["body"]
    kapi = tek(depo, "SELECT satir_id, ozet, durum FROM onay_kapisi")
    assert kapi["satir_id"] == x["id"] and "numaradan arayın" in kapi["ozet"] and kapi["durum"] == "lokmanda"
    k.karar(x, "Doğru")
    assert k.bayiye()[-1].startswith("*Planınız kontrol edildi*")


def test_muhendise_gonder(depo, k):
    """Mühendis aynı özeti ve PDF'i alır; notu Lokman'a döner, kararı yine Lokman verir. Bayiye bu arada bir şey gitmez."""
    m, once = kontrol_mesaji(satirlar(depo, k.cipa["id"])), k.bayiye()
    ss = k.karar(m, "Mühendise gönder")
    mm = kontrol_mesaji(ss, "Uygun")
    assert mm["_alici"] == "MUHENDIS" and list(dugmeler(mm)) == ["Uygun", "Not yaz"] and "Ayşe" not in mm["body"]
    k.karar(mm, "Not yaz", MUHENDIS)
    geri = kontrol_mesaji(k.ust(MUHENDIS, "salon aksı 3'e kayabilir"))
    assert geri["_alici"] == "PATRON" and "salon aksı 3'e kayabilir" in geri["body"] and k.bayiye() == once
    k.karar(geri, "Doğru")
    assert k.bayiye()[len(once)].startswith("*Planınız kontrol edildi*")


def test_bayi_plani_degistirirse_karar_dusmez(depo, k):
    """Kontrol sürerken bayi planı değiştirdi: eski planın "Doğru"su bayiye gitmez, Lokman nedenini okur."""
    m = kontrol_mesaji(satirlar(depo, k.cipa["id"]))
    k.yaz("salon ön penceresi 200x210 olsun", SALON)
    once = k.bayiye()
    [x] = k.karar(m, "Doğru")
    assert x["body"].startswith("Bayi bu arada planı değiştirdi ya da talebi kapattı") and k.bayiye() == once
    assert tek(depo, "SELECT durum FROM onay_kapisi")["durum"] == "degisti" and revler(depo)[-1][1] != "onaylandi"


def test_pencere_kapaliyken_gitmeyen_mesaj_lokman_yazinca_gider(depo, k):
    """Lokman 24 saattir yazmadıysa düğmeli mesaj gitmez (yerine şablon); Lokman'ın ilk mesajıyla aynı mesaj düğmeleriyle yeniden gelir."""
    m = kontrol_mesaji(satirlar(depo, k.cipa["id"]))
    with depo.baglan() as c:
        c.execute("UPDATE giden SET durum = 'gonderilmedi', hata = 'reply_window_closed', dis_id = NULL WHERE id = %s", (m["id"],))
    assert len(depo.gitmeyen_kapilar()) == 1, sorgu(depo, "SELECT id, durum FROM giden")
    yeni = kontrol_mesaji(k.ust(PATRON, "günaydın", DIGER))
    assert yeni["body"] == m["body"] and dugmeler(yeni) == dugmeler(m) and depo.gitmeyen_kapilar() == []
    with depo.baglan() as c:                            # pencere yine kapandı; Lokman şablondan sonra doğrudan eski mesajın düğmesine bastı
        c.execute("UPDATE giden SET durum = 'gonderilmedi', hata = 'reply_window_closed', dis_id = NULL WHERE id = %s", (yeni["id"],))
    k.karar(m, "Doğru")
    assert k.r["durum"] == "bitti" and tek(depo, "SELECT durum FROM onay_kapisi")["durum"] == "onaylandi"
