"""İE-50 · talep formu, canlıda yarım kalan hâller (WhatsApp Web, 27 Aralık 2026 03:20): "Kaç oda istiyorsunuz?" üç kez cevapsız kaldıktan sonra
eksiksiz doldurulan form "Talebi netleştiremedim" cevabı aldı; hiç ev gelmedi. Gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM ve Motor yok.

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_ie50_form.py -q
"""
from __future__ import annotations

from conftest import NUMARA_A, tek

from test_prefabrik_formu_akisi import STD, bayiye, form_cevabi, isle_hepsi, kabul, parametreler, pf_ayar, prefabrik_formu

HAVUZ = ("PA01", "PA03", "PA06", "PA07", "PA38", "PA39")


def acik(tmp_path) -> dict:
    s = pf_ayar(tmp_path)                                       # altı adımlı akış Standartlar formu yayındayken açılır (`adim.acik`)
    return {**s, "talep_formu": {**s["talep_formu"], "standart_flow_id": "4444444444"}, "standart_adimi": {"acik": True}, "kayan_kart": {"acik": True}}


def form_yolla(depo, wa, tmp_path, s, **alanlar) -> dict:
    satir, dis = prefabrik_formu(depo, wa, s)
    form_cevabi(depo, tmp_path, parametreler(satir)["flow_token"], {**STD, **alanlar}, dis)
    [r] = isle_hepsi(depo, s)
    return r


def test_soru_hakki_bitmisken_form_evleri_getirir(depo, wa, tmp_path):
    kabul(depo, HAVUZ)
    s = acik(tmp_path)
    satir, dis = prefabrik_formu(depo, wa, s)
    with depo.baglan() as c:                                    # canlıdaki gibi: form geldiğinde soru hakkı dolu
        c.execute("UPDATE konusmalar SET durum = durum || '{\"soru_sayisi\": 3}'::jsonb WHERE gonderen = %s", (NUMARA_A,))
    form_cevabi(depo, tmp_path, parametreler(satir)["flow_token"], {**STD, "alan": "95", "oda": "3+1", "oncelik": "yok", "kaplama": "kiremit"}, dis)
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "secenek", (r, [x["satir"].get("body") for x in bayiye(depo)])
    assert not any("netleştiremedim" in str(x["satir"].get("body")) for x in bayiye(depo))
    assert tek(depo, "SELECT durum FROM konusmalar WHERE gonderen = %s", NUMARA_A)["durum"]["soru_sayisi"] == 0


def test_tam_uyan_ev_yoksa_en_yakin_evler_gelir(depo, wa, tmp_path):
    kabul(depo, HAVUZ)
    r = form_yolla(depo, wa, tmp_path, acik(tmp_path), alan="45", en="5", oda="1+1")
    assert r["eylem"] == "secenek", (r, [x["satir"].get("body") for x in bayiye(depo)])
