"""İE-50 · "Planlarım"dan açılan eski plandan devam (canlı, 27 Aralık 2026 01:28–01:33: bayi eski planı açtı, "bu 55 lik olan üzerinden gidelim,
salon penceresini büyütelim" yazdı; bot öteki planı değiştirdi). Gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM ve gerçek Motor yok.

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_ie50_eski_plandan_devam.py -q
"""
from __future__ import annotations

import pytest
from conftest import NUMARA_A, mesaj, sorgu, talep, tek

from test_cati_onaydan_sonra import _pf_kabul
from test_celik_akisi import buton, isle_hepsi
from test_standart_adimi import ACIK, KAPALI, bayi, dugmeler, durum, rev, yaz

MENULU = {**ACIK, "menu": {"acik": True}}
PA04 = talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik")
PA19 = talep(ozet="PA-19", katalog_kodu="PA-19", yapi_turu="prefabrik")
PENCERE = talep("revizyon", "pencere", pencereler=[{"mahal": "mutfak", "olcu": "120x100", "islem": "degistir"}])


def ac(depo, no: str, r: int, s: dict = MENULU) -> list[dict]:
    g = buton(f"p:{no}:{r}")
    assert depo.mesaj_kaydet(g)
    [cevap] = isle_hepsi(depo, s)
    assert cevap["eylem"] == "cevapla", cevap
    return bayi(depo, g)


@pytest.fixture
def iki_plan(depo, wa, hizli_motor):
    """PA-04 r01, ardından PA-19 r01: konuşmanın planı PA-19."""
    _pf_kabul(depo, ("PA04", "PA19"))
    r1, _ = yaz(depo, "PA-04 olsun", PA04, MENULU); eski = rev(depo)
    r2, _ = yaz(depo, "PA-19 olsun", PA19, MENULU); yeni = rev(depo)
    assert (r1["eylem"], r2["eylem"]) == ("is_emri", "is_emri") and eski["is_emri_no"] != yeni["is_emri_no"], (r1, r2)
    return eski, yeni


def test_eski_plan_acilinca_istek_o_plana_islenir(depo, iki_plan):
    eski, yeni = iki_plan
    ilk = ac(depo, eski["is_emri_no"], 1)[0]
    assert ilk["body"] == ("*Adım 3 / 6 · Planı kontrol edin*\nPA-04 r01\nPlan doğruysa \"Onayla\"ya basın.\n\n"
                           "Öteki planınız (PA-19 r01) \"Planlarım\" listesinde duruyor.")
    assert dugmeler(ilk) == {"Onayla": f"o:{eski['is_emri_no']}:1", "Revize et": f"r:{eski['is_emri_no']}:1"}
    d = durum(depo)
    assert d["son_is_emri"]["is_emri_no"] == eski["is_emri_no"] and d["proje_id"] == eski["proje_id"] and d["asama"] == "onay_bekliyor"
    r, _ = yaz(depo, "mutfak penceresi 120x100 olsun", PENCERE, MENULU)
    assert r["eylem"] == "is_emri", r
    r02 = rev(depo)
    assert (r02["is_emri_no"], r02["rev"], r02["proje_id"]) == (eski["is_emri_no"], 2, eski["proje_id"])
    assert r02["is_emri"]["talep"]["kaynak"] == eski["is_emri"]["talep"]["kaynak"]
    assert tek(depo, "SELECT max(rev) AS n FROM revizyonlar WHERE is_emri_no = %s", yeni["is_emri_no"])["n"] == 1


def test_24_saatte_kapanan_plan_yeniden_onay_bekler(depo, iki_plan):
    eski, _ = iki_plan
    with depo.baglan() as c:
        c.execute("UPDATE revizyonlar SET durum = 'zaman_asimi' WHERE is_emri_no = %s", (eski["is_emri_no"],))
    assert dugmeler(ac(depo, eski["is_emri_no"], 1)[0])
    assert tek(depo, "SELECT durum FROM revizyonlar WHERE is_emri_no = %s", eski["is_emri_no"])["durum"] == "onay_bekliyor"


@pytest.mark.parametrize("neden", ["ayar kapalı", "taslağı kayıtlı değil", "onaylanmış", "eski sürüm", "çatı sorusu açık"])
def test_yalniz_goruntulenir(depo, iki_plan, neden):
    """Bu planlar bugünkü gibi yalnız görüntülenir; konuşma öteki planda kalır, düğme gitmez."""
    eski, yeni = iki_plan
    no, s, sql = eski["is_emri_no"], MENULU, None
    if neden == "ayar kapalı":
        s = {**KAPALI, "menu": {"acik": True}}
    elif neden == "taslağı kayıtlı değil":
        sql = "UPDATE revizyonlar SET konusma = NULL WHERE is_emri_no = %s"
    elif neden == "onaylanmış":
        sql = "UPDATE revizyonlar SET durum = 'onaylandi' WHERE is_emri_no = %s"
    elif neden == "eski sürüm":
        sql = ("INSERT INTO revizyonlar (proje_id, rev, is_emri_no, gonderen, bayi_kod, kaynak_mesaj_id, is_emri, pdf_yolu, dogrulandi, durum) SELECT proje_id, 2, "
               "is_emri_no, gonderen, bayi_kod, kaynak_mesaj_id, is_emri, pdf_yolu, true, 'onay_bekliyor' FROM revizyonlar WHERE is_emri_no = %s")
    else:
        d = durum(depo)
        with depo.baglan() as c:
            c.execute("UPDATE konusmalar SET durum = durum || '{\"cati_adimi\": {\"kod\": \"PA19\"}}'::jsonb WHERE gonderen = %s", (NUMARA_A,))
        assert d["son_is_emri"]["is_emri_no"] == yeni["is_emri_no"]
    if sql:
        with depo.baglan() as c:
            c.execute(sql, (no,))
    ilk = ac(depo, no, 1, s)[0]
    assert ilk["body"].startswith(f"Planınız: {no} r01" if neden == "ayar kapalı" else "PA-04 r01, ") and not dugmeler(ilk)
    assert durum(depo)["son_is_emri"]["is_emri_no"] == yeni["is_emri_no"]
