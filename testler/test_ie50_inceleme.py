"""İE-50 · kod incelemesinin (2 Ocak 2027) bulguları: küçük kuralların gerilemesi. LLM, Postgres ve çizim yok.

Lokman, 2 Ocak 2027 08:14:04 UTC kartı "Evet, taslaktaki gibi" akışının kenar durumları; kalıcı akıştakiler `testler/kalici/test_onay_kapisi.py`
ve `test_standart_adimi_kaynak.py`'dedir.
"""
from __future__ import annotations
import copy
import time

import pytest

from test_ie50_sohbet_kaydi import cikti, sohbet      # kanal/ ve depo kökü bu modülle yola girer
import adim as AD
import onay_kapisi as OK
import standart_adimi as SA
from beyin import soru_cevap as SCV
from beyin.katalog import Katalog

AYAR = {"mesaj_katmani": True, "standart_adimi": {"acik": True}, "talep_formu": {"acik": True, "standart_flow_id": "4444444444"}}


def _degisiklik(oda: str) -> dict:
    return {"tur": "pencere_degistir", "aciklama": f"{oda} penceresi değişsin", "parametreler": {"mahal": oda}}


def test_iki_odanin_penceresi_sirayla_sorulur(tmp_path):
    """"Mutfak ve banyo pencereleri değişsin": mutfağın ölçüsü yazılınca banyonun isteği düşmez, ölçüsü sorulur."""
    s = sohbet(tmp_path)
    s.yaz("PA-06 olsun", niyet="yeni_talep", ozet="PA-06", katalog_kodu="PA-06", yapi_turu="prefabrik")
    x = cikti(s, s.yaz("mutfak ve banyo pencereleri değişsin", niyet="revizyon", ozet="pencere", varyantlar=[_degisiklik("mutfak"), _degisiklik("banyo")]))
    assert x["soru"] == "pencere_olcu" and x["mesaj"].startswith("MUTFAK odasında")
    x = cikti(s, s.yaz("120x120 olsun", niyet="diger", ozet=""))
    assert x["soru"] == "pencere_olcu" and x["mesaj"].startswith("BANYO penceresi şimdi 60x40."), x
    s.yaz("60x60 olsun", niyet="diger", ozet="")
    assert {(p["mahal"], p["olcu"]) for p in s.k.d["taslak"]["pencereler"]} == {("MUTFAK", "120x120"), ("BANYO", "60x60")}


@pytest.mark.parametrize("soz, gecikme", [("planda mutfak nerede", False), ("planda giriş nerede", False), ("planım nerede kaldı", True),
                                          ("teklif ne durumda", True), ("teklif nerede kaldı mutfak nerede", True)])
def test_odanin_yeri_gecikme_sayilmaz(soz, gecikme):
    assert ("gecikme" in SCV.konular(soz)) is gecikme


def test_standartlar_formu_yayinda_degilse_akis_acilmaz():
    """Adım 5'in formu gidemeyecekse altı adımlı akış da açılmaz (`worker.isle › standart_adimi_acik` ile aynı koşul)."""
    assert AD.acik(AYAR)
    for a, v in (("talep_formu", {"acik": True}), ("talep_formu", {"acik": False, "standart_flow_id": "4444444444"}), ("mesaj_katmani", False),
                 ("standart_adimi", {"acik": False})):
        assert not AD.acik({**AYAR, a: v}), (a, v)


def test_beklenen_not_bir_saat_sonra_beklenmez():
    """"Notunuzu yazın"dan bir saat sonra yazılan mesaj not değil, yeni istektir."""
    d = {"son_is_emri": {"is_emri_no": "PM-X-1", "revizyon": 2}, "adim_bekler": {"ne": "not", "no": "PM-X-1", "rev": 2, "zaman": int(time.time())}}
    gelen = {"type": "text", "text": "3+1 ev bakıyorum"}
    assert AD.bekleyen(d)["ne"] == "not" and AD.llmsiz(gelen, d, AYAR) is not None
    eski = copy.deepcopy(d)
    eski["adim_bekler"]["zaman"] -= AD.BEKLEME_SN + 60
    assert AD.bekleyen(eski) is None and AD.llmsiz(gelen, eski, AYAR) is None


@pytest.mark.parametrize("soz, bayi, lokman", [("vazgeç", True, True), ("Gerek yok.", True, True), ("boşver", True, True), ("iptal", True, True),
                                               ("gerek yok mutfaktaki pencereye, kapatın", False, False),
                                               ("kalsın ama mutfak penceresi 120x120 olsun", False, False)])
def test_vazgecme_yalniz_tek_basina(soz, bayi, lokman):
    """Söz bir isteğin başındaysa istektir: not ya da düzeltme olarak işlenir."""
    assert AD._vazgecti(soz) is bayi and OK.vazgecti({"text": soz}) is lokman


def test_not_maskeli_ve_bildirimde(tmp_path):
    """Bayiye "not yazdım" denen istek Lokman'a gider: kapı kapalıyken bildirimde, açıkken kontrol mesajında; numara maskeli."""
    s = sohbet(tmp_path)
    s.yaz("PA-06 olsun", niyet="yeni_talep", ozet="PA-06", katalog_kodu="PA-06", yapi_turu="prefabrik")
    AD.not_yaz(s.k, "müşteriyi 0532 000 00 11 numaradan arayın")
    for metin in (SA.teklif_bildirimi(s.k.d, Katalog(), "TSTA"), OK.plan_bilgisi(s.k.d, Katalog())):
        assert "Botun yapamadığı istek: müşteriyi" in metin and "numaradan arayın" in metin and "532 000" not in metin, metin
