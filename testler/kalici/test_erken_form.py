"""İE-50 · Çizim gelince Standartlar formu okumadan önce gider (Lokman, 26 Aralık 2026 20:31:33 UTC: "öyle yap bot çizimi okuyana kadar
özellikler gitsin"), kalıcı akış (gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM yok).

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_erken_form.py -q
"""
from __future__ import annotations

import json

import worker as W
from beyin import gorsel_okuma as GO
from conftest import NUMARA_A, sorgu, talep

from test_celik_akisi import buton
from test_gorsel_akisi import CELIK, TK01, bayiye, cizim_gonder, isle_hepsi, patrona, yaz
from test_standart_formu import BASIT, ayar, form_satiri, standart_gonder

ACMA = {"standart_adimi": {"acik": True}}


def acik(tmp_path, okuma=None, duzeltme=None, standart: bool = True) -> dict:
    s = {**ayar(tmp_path, standart), **ACMA}
    if okuma is not None or duzeltme is not None:
        (tmp_path / "hazir_gorsel.json").write_text(json.dumps({"okuma": okuma or BASIT, "duzeltme": duzeltme}, ensure_ascii=False), encoding="utf-8")
    return s


def token(depo) -> str:
    return form_satiri(depo)["satir"]["interactive"]["action"]["parameters"]["flow_token"]


def test_form_okumadan_once_yazilir(depo, wa, tmp_path, monkeypatch, hizli_motor):
    """Okuma sürerken form gönderici kuyruğundadır; okumanın cevabı ikinci form getirmez ve formun yerini doğru söyler."""
    s = acik(tmp_path, {**BASIT, "duvar_yuksekligi_cm": None})       # yükseklik çizimde yazmıyor: standart alınır, metin formu anar
    asil, goruldu = GO.oku, []

    def oku(*a, **k):
        goruldu.extend(x["kind"] for x in sorgu(depo, "SELECT kind FROM giden WHERE durum = 'bekliyor'"))
        return asil(*a, **k)
    monkeypatch.setattr(GO, "oku", oku)
    cizim_gonder(depo, tmp_path)
    [r] = isle_hepsi(depo, s)
    assert goruldu == ["interactive"] and r["gerekce"] == "çizim okundu: teyit", r
    assert sorgu(depo, "SELECT sonuc FROM isler")[0]["sonuc"]["form_sunuldu"] == "standart"
    satirlar = bayiye(depo)
    formlar = [x for x in satirlar if (x["satir"].get("interactive") or {}).get("type") == "flow"]
    assert len(satirlar) == 2 and len(formlar) == 1 and formlar[0]["govde"] == W.ERKEN_FORM_METNI
    d, _ = depo.konusma_oku(NUMARA_A)
    assert token(depo) == f"sf:{d['cizim_okuma']['standart_iz']}"
    okuma = next(x["govde"] for x in satirlar if x not in formlar)
    assert "Standartlar formda seçili; değişikliği orada yapabilirsiniz." in okuma and "Plan onaylanınca" not in okuma


def test_adim_kapaliyken_bugunku_sira(depo, wa, tmp_path, hizli_motor):
    s = ayar(tmp_path)
    cizim_gonder(depo, tmp_path)
    isle_hepsi(depo, s)
    assert bayiye(depo)[-1]["govde"] == W.STANDART_FORM_METNI and len(bayiye(depo)) == 2


def test_celik_olan_talepte_erken_form_yok(depo, wa, tmp_path, hizli_motor):
    s = acik(tmp_path, CELIK)
    cizim_gonder(depo, tmp_path, metin="çelik ev, bu çizime göre")
    isle_hepsi(depo, s)
    assert form_satiri(depo) is None


def test_okumada_celik_cikarsa_not_gider_ve_form_kullanilmaz(depo, wa, tmp_path, hizli_motor):
    s = acik(tmp_path, CELIK)
    cizim_gonder(depo, tmp_path)
    isle_hepsi(depo, s)
    assert any("Çelik evde formu doldurmayın." in x["govde"] for x in bayiye(depo))
    standart_gonder(depo, token(depo), yukseklik="280")
    [r] = isle_hepsi(depo, s)
    assert r["gerekce"] == "standart formu: çizim çelik" and "seçimleri kullanmadım" in bayiye(depo)[0]["govde"]
    d, _ = depo.konusma_oku(NUMARA_A)
    assert d["cizim_okuma"]["durum"] == "teyit" and not d["cizim_okuma"].get("standart")


def test_plan_olmayan_resimde_secim_sonraki_cizime_kalir(depo, wa, tmp_path, hizli_motor):
    """Resim plan değil: form yine gitti. Seçimler kaydedilir, sonraki çizimin planı onlarla çizilir ve form ikinci kez gitmez."""
    s = acik(tmp_path, {"tur": "fotograf", "ozet": "evin dış fotoğrafı"})
    cizim_gonder(depo, tmp_path)
    isle_hepsi(depo, s)
    standart_gonder(depo, token(depo), yukseklik="280")
    [r] = isle_hepsi(depo, s)
    assert r["gerekce"] == "standart formu: çizim bekleniyor", r
    assert bayiye(depo)[0]["govde"] == ("Standart dışı seçimleriniz: pano yüksekliği 280 cm. Seçimlerinizi kaydettim. "
                                        "Ölçülü çizimi gönderin; planı bu seçimlerle çizerim.")
    s = acik(tmp_path)
    cizim_gonder(depo, tmp_path)
    [r] = isle_hepsi(depo, s)
    assert r["gerekce"] == "çizim okundu: teyit" and form_satiri(depo) is None, r
    d, _ = depo.konusma_oku(NUMARA_A)
    assert depo.mesaj_kaydet(buton(f"c:{d['cizim_okuma']['iz']}:d"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "is_emri", r
    assert sorgu(depo, "SELECT is_emri FROM revizyonlar")[0]["is_emri"]["yapi"]["duvar_yuksekligi_cm"] == 280


def test_cizilemeyen_planda_secim_patrona_gider(depo, wa, tmp_path, monkeypatch):
    monkeypatch.setattr(GO, "bk14_var", lambda: False)
    s = acik(tmp_path, TK01)
    cizim_gonder(depo, tmp_path)
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "yonlendir", r
    standart_gonder(depo, token(depo), kaplama="sandvic")
    [r] = isle_hepsi(depo, s)
    assert r["gerekce"] == "standart formu: çizim Lokman'da", r
    assert "Çiziminize Lokman Bey bakıyor" in bayiye(depo)[0]["govde"]
    assert any("çatı kaplaması sandviç panel" in x["govde"] for x in patrona(depo))


def test_duzeltme_formu_ve_secimleri_dusurmez(depo, wa, tmp_path, hizli_motor):
    """Form dolduruldu, sonra çizim düzeltildi: plan formdaki seçimle çizilir; aynı formun yeni cevabı da geçer."""
    yeni = json.loads(json.dumps(BASIT))
    next(x for x in yeni["odalar"] if x["ad"] == "SALON")["alan_m2"] = 20
    s = acik(tmp_path, BASIT, {"niyet": "duzeltme", "okuma": yeni, "degisenler": ["salon 20 m²"]})
    cizim_gonder(depo, tmp_path)
    isle_hepsi(depo, s)
    tk = token(depo)
    standart_gonder(depo, tk, yukseklik="280", musteri="Ayşe Kaya")
    isle_hepsi(depo, s)
    yaz(depo, "salon 20 m² olacak", talep("diger", "salon 20 m²"))
    [r] = isle_hepsi(depo, s)
    assert r["gerekce"] == "çizim okundu: teyit", r
    d, _ = depo.konusma_oku(NUMARA_A)
    co = d["cizim_okuma"]
    assert f"sf:{co['standart_iz']}" == tk and co["standart"]["Pano Yüksekliği"] == "280 cm" and co["standart_musteri"]["ad"] == "Ayşe Kaya"
    assert depo.mesaj_kaydet(buton(f"c:{co['iz']}:d"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "is_emri" and sorgu(depo, "SELECT is_emri FROM revizyonlar")[0]["is_emri"]["yapi"]["duvar_yuksekligi_cm"] == 280, r


def test_yeniden_alinan_is_formu_bir_kez_yazar(depo, wa, tmp_path, monkeypatch, hizli_motor):
    s = acik(tmp_path)

    class Cokus(BaseException):
        pass
    asil = GO.oku
    monkeypatch.setattr(GO, "oku", lambda *a, **k: (_ for _ in ()).throw(Cokus()))
    cizim_gonder(depo, tmp_path)
    try:
        isle_hepsi(depo, s)
    except Cokus:
        pass
    monkeypatch.setattr(GO, "oku", asil)
    with depo.baglan() as c, c.transaction():
        c.execute("UPDATE isler SET kira_bitis = now() - interval '1 minute' WHERE durum = 'isleniyor'")
    [r] = isle_hepsi(depo, s)
    assert r["gerekce"] == "çizim okundu: teyit" and len(bayiye(depo)) == 2, r
