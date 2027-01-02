"""İE-50 (D-277) · Standartlar adımı planın geldiği yola göre, kalıcı akış (gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM yok).

Bayi özellikleri daha önce seçtiyse (prefabrik talep formu; çizimle giden standart formu, D-148) onaydan sonra form yeniden gitmez, özet
gider. Seçmediyse form gider. Çatı seçeneği olmayan evde "Değiştir" listesinde Çatı satırı yoktur. Kendi ölçüsü standart dışı olan ev (PA-13: 280 cm,
100 mm iç duvar) "standart kalsın" sözüyle de kendi ölçüsüyle çizilir ve bu özette yazar.

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_standart_adimi_kaynak.py -q
"""
from __future__ import annotations

import time

from conftest import mesaj, talep

import kalici
from test_celik_akisi import BAYI_KART
from test_celik_akisi import buton as dugme
from test_cati_onaydan_sonra import _pf_kabul
from test_prefabrik_formu_akisi import kabul as havuz_kabul
from test_prefabrik_formu_akisi import pf_ayar, sec, set_al
from test_standart_adimi import ACIK, HEDEF, altbilgi, bas, bayi, dugmeler, durum, form_token, formu_gonder, patron, rev, secimler, yaz
from test_standart_formu import cizim_ve_form, standart_gonder
from test_standart_formu import ayar as cizim_ayar
from test_gorsel_akisi import isle_hepsi

ACMA = {"standart_adimi": {"acik": True}}


def onayla(depo, wa, s: dict) -> dict:
    """Son planı düğmeyle onaylar. Dönen: gelen mesaj (cevap satırları için)."""
    kalici.gonder(depo, wa)
    son = rev(depo)
    r, g = bas(depo, f"o:{son['is_emri_no']}:{son['rev']}", s)
    assert r["gerekce"] == "plan onaylandı", r
    return g


def test_talep_formunda_secen_bayiye_form_gitmez(depo, wa, tmp_path, hizli_motor):
    """Prefabrik talep formunun ikinci ekranında sandviç panel seçildi: onaydan sonra doğrudan özet; "Teklif iste" onaylı r01'e aittir."""
    havuz_kabul(depo)
    s = {**pf_ayar(tmp_path), **ACMA}
    s["talep_formu"] = {**s["talep_formu"], "standart_flow_id": "4444444444"}
    x, dis, _ = set_al(depo, wa, tmp_path, s, alan="70", en="7", kaplama="sandvic")
    sec(depo, wa, s, x, dis, "PA03")
    g = onayla(depo, wa, s)
    [ozet] = bayi(depo, g)
    no = rev(depo)["is_emri_no"]
    assert ozet["body"].startswith("*Adım 5 / 6 · Özet*\nEv: PA-03, 2+1, 70 m²\n") and "Standart dışı: çatı kaplaması sandviç panel\n" in ozet["body"]
    assert altbilgi(ozet) == f"{no} r01" and list(dugmeler(ozet)) == HEDEF["ozet_dugmeleri"]
    assert len(patron(depo, g)) == 1                                      # "onayladı" bildirimi; teklif istenince ikincisi
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(ozet)["Teklif iste"], s)
    assert r["gerekce"] == "teklif istendi", r                            # plan zaten onaylıydı: yeni onay kaydı yok
    assert "teklif istiyor" in patron(depo, g)[0]["body"] and len(patron(depo, g)) == 2
    assert rev(depo)["durum"] == "onaylandi"


def test_cizimle_giden_form_cevaplandiysa_ozet(depo, wa, tmp_path, hizli_motor):
    s = {**cizim_ayar(tmp_path), **ACMA}
    token, iz = cizim_ve_form(depo, tmp_path, s)
    standart_gonder(depo, token, kaplama="sandvic")
    isle_hepsi(depo, s)
    assert depo.mesaj_kaydet(dugme(f"c:{iz}:d"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "is_emri", r
    g = onayla(depo, wa, s)
    [ozet] = bayi(depo, g)
    assert ozet["body"].startswith("*Adım 5 / 6 · Özet*\nEv: ") and "Standart dışı: çatı kaplaması sandviç panel" in ozet["body"], ozet["body"]
    assert "None" not in ozet["body"] and "Çatı: " in ozet["body"]


def test_cizimden_gelen_eski_plandan_devam(depo, wa, tmp_path, hizli_motor):
    """"Planlarım"dan açılan plan bayinin çizimindense çizimin kaydı da döner: özellikler yeniden sorulmaz."""
    s = {**cizim_ayar(tmp_path), **ACMA, "menu": {"acik": True}}
    token, iz = cizim_ve_form(depo, tmp_path, s)
    standart_gonder(depo, token, kaplama="sandvic")
    isle_hepsi(depo, s)
    assert depo.mesaj_kaydet(dugme(f"c:{iz}:d"))
    isle_hepsi(depo, s)
    no = rev(depo)["is_emri_no"]
    _pf_kabul(depo, ("PA04",))
    yaz(depo, "yeni talep: PA-04 olsun", talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik"), s)
    assert rev(depo)["is_emri_no"] != no and not (durum(depo).get("cizim_okuma") or {}).get("standart")
    bas(depo, f"p:{no}:1", s)
    assert durum(depo)["son_is_emri"]["is_emri_no"] == no and durum(depo)["cizim_okuma"]["durum"] == "cizildi"
    kalici.gonder(depo, wa)
    r, g = bas(depo, f"o:{no}:1", s)
    assert r["gerekce"] == "plan onaylandı" and "Standart dışı: çatı kaplaması sandviç panel" in bayi(depo, g)[0]["body"], r


def test_cizimle_giden_form_cevaplanmadiysa_yeniden_gider(depo, wa, tmp_path, hizli_motor):
    """Bayi çizimle gelen formu doldurmadan planı onayladı: form onaydan sonra yeniden gelir; ilk giden formun cevabı da geçer."""
    s = {**cizim_ayar(tmp_path), **ACMA}
    eski, iz = cizim_ve_form(depo, tmp_path, s)
    assert depo.mesaj_kaydet(dugme(f"c:{iz}:d"))
    isle_hepsi(depo, s)
    g = onayla(depo, wa, s)
    [form] = bayi(depo, g)
    assert form["body"] == HEDEF["form"] and form_token(form) != eski
    son = rev(depo)
    kalici.gonder(depo, wa)
    r, g = formu_gonder(depo, eski, s, ic_duvar="100")
    assert r["eylem"] == "is_emri", r
    yeni = rev(depo)
    assert yeni["rev"] == son["rev"] + 1 and yeni["is_emri"]["yapi"]["duvar_kalinligi_cm"]["ic"] == 10
    assert yeni["is_emri"]["mahaller"] == son["is_emri"]["mahaller"]
    assert "Standart dışı: iç duvar 100 mm" in bayi(depo, g)[0]["body"]


def test_cati_secenegi_olmayan_ev(depo, wa, hizli_motor):
    """PA-04: çatı seti yok; "Onayla" doğrudan onaydır ve form ardından gelir. "Değiştir" listesinde Çatı yok."""
    _pf_kabul(depo, ("PA04",))
    r, _ = yaz(depo, "PA-04 olsun", talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik"))
    assert r["eylem"] == "is_emri", r
    g = onayla(depo, wa, ACIK)
    assert form_token(bayi(depo, g)[0])
    kalici.gonder(depo, wa)
    r, g = yaz(depo, "standart kalsın", talep("onay", ""))
    ozet = bayi(depo, g)[0]
    assert ozet["body"].startswith("*Adım 5 / 6 · Özet*\nEv: PA-04, 2+1, 78 m²\nÇatı: ") and "Özellikler: standart" in ozet["body"], ozet["body"]
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(ozet)["Değiştir"])
    assert list(secimler(bayi(depo, g)[0])) == [x for x in HEDEF["degistir_listesi"] if x != "Çatı"], r


def test_kendi_olcusu_standart_disi_ev(depo, wa, hizli_motor):
    """PA-13 280 cm pano ve 100 mm iç duvarla çizilir: "standart kalsın" planı bozmaz, ölçüler özette yazar."""
    _pf_kabul(depo, ("PA13",))
    r, _ = yaz(depo, "PA-13 olsun", talep(ozet="PA-13", katalog_kodu="PA-13", yapi_turu="prefabrik"))
    assert r["eylem"] == "is_emri", r
    onayla(depo, wa, ACIK)
    kalici.gonder(depo, wa)
    r, g = yaz(depo, "standart kalsın", talep("onay", ""))
    y = rev(depo)["is_emri"]["yapi"]
    assert y["duvar_yuksekligi_cm"] == 280 and y["duvar_kalinligi_cm"]["ic"] == 10
    govde = bayi(depo, g)[0]["body"]
    assert "iç duvar 100 mm" in govde and "280 cm" in govde, govde
    assert "Bu ev 280 cm pano yüksekliğiyle çizilir.\nBu ev 100 mm iç duvarla çizilir." in govde, govde
    kalici.gonder(depo, wa)
    iz = durum(depo)["standart_adimi"]["iz"]
    r, g = formu_gonder(depo, f"sf:{iz}", yukseklik="300")            # açıkça seçilen standart dışı ölçü plana işlenir
    govde = bayi(depo, g)[0]["body"]
    assert "pano yüksekliği 300 cm" in govde and rev(depo)["is_emri"]["yapi"]["duvar_yuksekligi_cm"] == 300, (r, govde)


def test_baska_projenin_formu_gecmez(depo, wa, hizli_motor):
    """Bayi iptal edip yeni ev seçti: eski evin formu yeni plana işlenmez."""
    _pf_kabul(depo, ("PA04", "PA03"))
    yaz(depo, "PA-04 olsun", talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik"))
    g = onayla(depo, wa, ACIK)
    eski = form_token(bayi(depo, g)[0])
    kalici.gonder(depo, wa)
    yaz(depo, "iptal", talep("red", "iptal"))
    yaz(depo, "PA-03 olsun", talep(ozet="PA-03", katalog_kodu="PA-03", yapi_turu="prefabrik"))
    kalici.gonder(depo, wa)
    onceki = rev(depo)
    assert onceki["is_emri"]["talep"]["kaynak"] == "PA03", onceki["is_emri"]["talep"]
    r, g = formu_gonder(depo, eski, kaplama="sandvic")
    assert rev(depo)["id"] == onceki["id"] and "sandviç" not in bayi(depo, g)[0]["body"], (r, bayi(depo, g)[0]["body"])


def test_yeni_ev_eski_secimi_tasimaz(depo, wa, hizli_motor):
    """Teklif istendikten sonra başka ev: adım ve özellik seçimi (sandviç panel) yeni eve geçmez, form yeniden gelir."""
    _pf_kabul(depo, ("PA04", "PA03"))
    yaz(depo, "PA-04 olsun", talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik"))
    g = onayla(depo, wa, ACIK)
    kalici.gonder(depo, wa)
    _, g = formu_gonder(depo, form_token(bayi(depo, g)[0]), kaplama="sandvic")
    kalici.gonder(depo, wa)
    bas(depo, dugmeler(bayi(depo, g)[0])["Teklif iste"])
    kalici.gonder(depo, wa)
    r, _ = yaz(depo, "PA-03 olsun", talep(ozet="PA-03", katalog_kodu="PA-03", yapi_turu="prefabrik"))
    assert r["eylem"] == "is_emri" and not rev(depo)["is_emri"].get("bina_ozellikleri"), r
    g = onayla(depo, wa, ACIK)
    assert form_token(bayi(depo, g)[0]) and len(patron(depo, g)) == 1


def test_motor_gecmezse_ozet_gitmez(depo, wa, hizli_motor, monkeypatch):
    """Seçim plana işlenirken çizim geçmezse bayiye özet ve düğme gitmez; Patron'a haber gider, bayi formu yeniden gönderebilir."""
    from motor import dxf_out
    _pf_kabul(depo, ("PA04",))
    yaz(depo, "PA-04 olsun", talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik"))
    g = onayla(depo, wa, ACIK)
    token = form_token(bayi(depo, g)[0])
    kalici.gonder(depo, wa)
    iyi = dxf_out.uret

    def bozuk(ie, hedef, *a, **k):
        out = iyi(ie, hedef, *a, **k)
        (hedef / "validation.json").write_text('{"passed": false, "errors": ["deneme"]}', encoding="utf-8")
        return out
    monkeypatch.setattr(dxf_out, "uret", bozuk)
    r, g = formu_gonder(depo, token, kaplama="sandvic")
    ss = bayi(depo, g)
    assert ss and all("Özet" not in s["body"] and not dugmeler(s) for s in ss), [s["body"] for s in ss]
    assert patron(depo, g) and durum(depo)["standart_adimi"]["durum"] == "form", r
    time.sleep(1.1)
