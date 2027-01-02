"""İE-50 (D-277, D-285, D-297) · sondaki onay kapısı, kalıcı akış (gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM yok).

Lokman, 26 Aralık 2026 20:34:42 UTC: "bayi yine en sona kadar gitsin … en son bana veya mühendise gider"; 2 Ocak 2027 08:14:04 UTC kartı "Evet,
taslaktaki gibi" (Adım 6: Doğru, Düzelt, Mühendise gönder). Denenen: kararların yolu ve bayiye ne zaman ne gittiği.

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_onay_kapisi.py -q
"""
from __future__ import annotations

import time

import pytest
from conftest import mesaj, sorgu, talep, tek

import kalici
import onay_kapisi as OK
from test_adimli_akis import AKIS, Gorusme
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
