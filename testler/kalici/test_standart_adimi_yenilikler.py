"""İE-50 (D-277) · Standartlar adımı ile WhatsApp'ın yeni özellikleri birlikte açıkken (İE-51 kayan kart, İE-52 konum isteme). Gerçek Postgres,
sahte WhatsApp, kayıtlı okuma; LLM ve ağ yok.

Kural: bayiye bir seferde tek soru. Konum plan onayında değil, form ve özet bittikten sonra ("Teklif iste") bir kez istenir.
Adım kapalıyken konum bugünkü gibi onaydan hemen sonra istenir (`test_ie52_konum_isaret_video.py`)."""
from __future__ import annotations

import json
import time

from conftest import KOK, NUMARA_A, mesaj, tek

import kalici
import standart_adimi as SA
from test_celik_akisi import BAYI_KART, isle_hepsi
from test_prefabrik_formu_akisi import kabul as havuz_kabul
from test_prefabrik_formu_akisi import pf_ayar, sec, set_al
from test_standart_adimi import ACIK, HEDEF, bas, bayi, dugmeler, durum, forma_kadar, formu_gonder, ozete_kadar
from test_standart_adimi_kaynak import onayla

METIN = json.loads((KOK / "testler" / "bayi_metinleri" / "hedef.json").read_text(encoding="utf-8"))
KONUMLU = {**ACIK, "konum_isteme": {"acik": True}}
YER = {"enlem": 37.215, "boylam": 28.363, "ad": "Arsa", "adres": "Muğla"}


def istendi(ss: list[dict]) -> bool:
    return any(s["body"] == METIN["konum_istegi"] for s in ss)


def konum_gonder(depo, s: dict) -> tuple[dict, dict]:
    time.sleep(1.1)
    g = mesaj("", None, bayi=BAYI_KART, tur="location")
    g["konum"] = YER
    assert depo.mesaj_kaydet(g)
    [r] = isle_hepsi(depo, s)
    return r, g


def teklif_ve_konum(depo, g: dict) -> None:
    """"Teklif iste"nin cevabından sonra tek konum isteği; onaylanan plana bağlı ve bir daha istenmez."""
    ss, d = bayi(depo, g), durum(depo)
    assert len(ss) == 2 and ss[0]["body"].startswith("Teklif isteğinizi aldım (") and ss[1]["body"] == METIN["konum_istegi"]
    assert ss[1]["interactive"]["type"] == "location_request_message" and ss[1]["seq"] > ss[0]["seq"]
    assert (ss[1]["is_emri_no"], ss[1]["revizyon"]) == tuple(d["onaylanan"]) and d["konum_tamam"] == [d["onaylanan"][0]]


def test_konum_teklif_isteginden_sonra_bir_kez(depo, wa, hizli_motor):
    """Onayda, formda ve özette konum sorulmaz. "Teklif iste" özetteki yeni revizyonun onayıdır; konum onun cevabından sonra sorulur."""
    _, token, g = forma_kadar(depo, wa, KONUMLU)
    assert not istendi(bayi(depo, g)) and bayi(depo, g)[-1]["body"] == HEDEF["form"]
    r, g = formu_gonder(depo, token, KONUMLU, kaplama="sandvic")
    ozet = bayi(depo, g)[0]
    assert not istendi(bayi(depo, g))
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(ozet)["Teklif iste"], KONUMLU)
    assert r["gerekce"] == "plan onaylandı", r
    teklif_ve_konum(depo, g)
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(ozet)["Teklif iste"], KONUMLU)                                      # ikinci basış: kayıtlı cevabı, konum yok
    assert r["gerekce"] == "teklif isteği zaten var" and not istendi(bayi(depo, g))
    r, g = konum_gonder(depo, KONUMLU)
    assert [s["body"] for s in bayi(depo, g)] == [METIN["konum_kaydedildi"]]
    assert tek(depo, "SELECT konum FROM projeler")["konum"]["enlem"] == 37.215
    assert durum(depo)["standart_adimi"]["durum"] == "teklif"


def test_onceden_onayli_planda_konum(depo, wa, tmp_path, hizli_motor):
    """Bayi özellikleri talep formunda seçti: onaydan sonra özet gider, "Teklif iste" yeni onay yazmaz. Konum yine yalnız ondan sonra."""
    havuz_kabul(depo)
    s = {**pf_ayar(tmp_path), "standart_adimi": {"acik": True}, "konum_isteme": {"acik": True}}
    s["talep_formu"] = {**s["talep_formu"], "standart_flow_id": "4444444444"}
    x, dis, _ = set_al(depo, wa, tmp_path, s, alan="70", en="7", kaplama="sandvic")
    sec(depo, wa, s, x, dis, "PA03")
    g = onayla(depo, wa, s)
    assert not istendi(bayi(depo, g))
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(bayi(depo, g)[-1])["Teklif iste"], s)
    assert r["gerekce"] == SA.TEKLIF_ISTENDI, r
    teklif_ve_konum(depo, g)


def test_form_beklerken_gelen_konum_adimi_bozmaz(depo, wa, hizli_motor):
    """Bayi konumu kendiliğinden formdan önce gönderdi: kaydedilir, adım durur, sonra konum yeniden istenmez."""
    _, token, _ = forma_kadar(depo, wa, KONUMLU)
    r, g = konum_gonder(depo, KONUMLU)
    assert [s["body"] for s in bayi(depo, g)] == [METIN["konum_kaydedildi"]] and durum(depo)["standart_adimi"]["durum"] == "form"
    r, g = formu_gonder(depo, token, KONUMLU)
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(bayi(depo, g)[0])["Teklif iste"], KONUMLU)
    assert durum(depo)["standart_adimi"]["durum"] == "teklif" and not istendi(bayi(depo, g)), r


def test_onayi_baglanamayan_teklifte_konum_istenmez(depo, wa, hizli_motor):
    """Özetteki yeni revizyon bayiye ulaşmadan basılan "Teklif iste" onay sayılmaz (bugünkü onay denetimi); konum da istenmez."""
    _, token, _ = forma_kadar(depo, wa, KONUMLU)
    _, g = formu_gonder(depo, token, KONUMLU, kaplama="sandvic")                                 # özet kuyrukta, gönderilmedi
    r, g = bas(depo, dugmeler(bayi(depo, g)[0])["Teklif iste"], KONUMLU)
    assert not istendi(bayi(depo, g)) and "konum_tamam" not in durum(depo), r
    assert durum(depo)["standart_adimi"]["durum"] == "ozet" and not durum(depo).get("onaylanan"), r


def test_ozetten_cati_degisikligi_kayan_kartla(depo, wa, hizli_motor, kanal_dizini):
    """Kayan kart açıkken "Değiştir › Çatı" da üç kartlı tek mesajdır; kartın düğmesi çatıyı seçer."""
    (kanal_dizini / "yayin" / "kart").mkdir(parents=True)
    s = {**ACIK, "kayan_kart": {"acik": True, "taban_url": "https://portman.ornek.invalid/kart"}}
    _, ozet = ozete_kadar(depo, wa, kaplama="sandvic")
    _, g = bas(depo, dugmeler(ozet)["Değiştir"], s)
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(bayi(depo, g)[0])["Çatı"], s)
    [m] = bayi(depo, g)
    assert m["interactive"]["type"] == "carousel" and len(m["interactive"]["action"]["cards"]) == 3
    assert m["body"].startswith("Çatıyı yeniden seçin. Bu eve 3 çatı uygulanır. Plan aynı kalır; yalnız çatı değişir."), m["body"]
    kalici.gonder(depo, wa)
    dugme = m["interactive"]["action"]["cards"][1]["action"]["buttons"][0]["quick_reply"]["id"]
    assert dugme.endswith(":PA06K")
    r, g = bas(depo, dugme, s)
    assert r["eylem"] == "is_emri", r
    assert tek(depo, "SELECT alici FROM giden WHERE mesaj_id = %s ORDER BY sira LIMIT 1", g["id"])["alici"] == NUMARA_A
