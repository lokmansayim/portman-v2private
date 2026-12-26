"""İE-50 (D-277) · plan ve çatı onayından sonra Standartlar formu → özet → teklif isteği, kalıcı akış (gerçek Postgres, sahte WhatsApp,
kayıtlı okuma; LLM yok, hızlı Motor).

Lokman, 25 Aralık 2026 07:17:41 UTC karar kartı: "Çatı seçiminden sonra, fiyattan önce"; 07:17:43 UTC: "tamam bu akışı oluştur".
Hedef metinler `testler/standart_adimi/hedef.json` (Lokman'a giden eskiz). Ayar `standart_adimi.acik` kapalıyken bugünkü davranış
(`test_cati_onaydan_sonra.py` mühürlü M-08 yoluyla aynı) `test_ayar_kapaliyken_bugunku_cevap`'ta denetlenir.

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_standart_adimi.py -q
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from conftest import AYAR, BAYI_A, NUMARA_A, mesaj, sorgu, talep, tek

import kalici
import standart_adimi as SA
import talep_formu as TF
from test_celik_akisi import BAYI_KART, buton, hizli_genel, isle_hepsi, kabul  # noqa: F401  (hizli_genel: fixture)
from test_cati_onaydan_sonra import _pf_kabul
from test_muhendis import satirlar
from test_standart_formu import FORM_AYARI, STD

HEDEF = json.loads((Path(__file__).resolve().parents[1] / "standart_adimi" / "hedef.json").read_text(encoding="utf-8"))
ACIK = {**AYAR, "mesaj_katmani": True, "talep_formu": FORM_AYARI, "standart_adimi": {"acik": True}}
KAPALI = {**ACIK, "standart_adimi": {"acik": False}}
PA06 = talep(ozet="PA-06", katalog_kodu="PA-06", yapi_turu="prefabrik")
DIGER = talep("diger", "")


# ───────────────────────── yardımcılar ─────────────────────────
def yaz(depo, metin: str, t: dict, s: dict = ACIK) -> tuple[dict, dict]:
    time.sleep(1.1)                                            # İş Emri numarası saniyeye bağlı (bugünkü kural)
    g = mesaj(metin, t, bayi=BAYI_KART)
    assert depo.mesaj_kaydet(g)
    [r] = isle_hepsi(depo, s)
    return r, g


def bas(depo, kimlik: str, s: dict = ACIK) -> tuple[dict, dict]:
    time.sleep(1.1)
    g = buton(kimlik)
    assert depo.mesaj_kaydet(g)
    [r] = isle_hepsi(depo, s)
    return r, g


def formu_gonder(depo, token: str, s: dict = ACIK, **alan) -> tuple[dict, dict]:
    time.sleep(1.1)
    oz = TF.cevap_ozeti(json.dumps({"flow_token": token, **STD, **alan}, ensure_ascii=False))
    g = mesaj(TF.metin(oz), None, bayi=BAYI_KART, tur="interactive")
    g["form"] = oz
    assert depo.mesaj_kaydet(g)
    [r] = isle_hepsi(depo, s)
    return r, g


def bayi(depo, g: dict) -> list[dict]:
    return [s for s in satirlar(depo, g["id"]) if s["_alici"] == NUMARA_A]


def patron(depo, g: dict) -> list[dict]:
    return [s for s in satirlar(depo, g["id"]) if s["_alici"] == "PATRON"]


def dugmeler(satir: dict) -> dict[str, str]:
    """{başlık: kimlik}"""
    return {b["reply"]["title"]: b["reply"]["id"] for b in (satir.get("interactive") or {}).get("action", {}).get("buttons", [])}


def altbilgi(satir: dict) -> str:
    return ((satir.get("interactive") or {}).get("footer") or {}).get("text") or ""


def form_token(satir: dict) -> str:
    i = satir["interactive"]
    assert i["type"] == "flow", i
    p = i["action"]["parameters"]
    assert p["flow_id"] == FORM_AYARI["standart_flow_id"] and p["flow_action_payload"]["screen"] == "STANDART_P"
    assert p["flow_cta"] == HEDEF["form_dugmesi"]
    return p["flow_token"]


def durum(depo) -> dict:
    return depo.konusma_oku(NUMARA_A)[0]


def rev(depo) -> dict:
    return tek(depo, "SELECT * FROM revizyonlar ORDER BY id DESC LIMIT 1")


def revler(depo) -> list[tuple[int, str]]:
    return [(x["rev"], x["durum"]) for x in sorgu(depo, "SELECT rev, durum FROM revizyonlar ORDER BY rev")]


def no_yaz(metin: str, no: str) -> str:
    return metin.replace("PM-NO", no).replace("KOD", BAYI_A["kod"])


def forma_kadar(depo, wa, s: dict = ACIK) -> tuple[dict, str, dict]:
    """PA-06 → r01 → Onayla → çatı seti → evin çatısı → onay + Standartlar formu. Dönen: (r01, form belirteci, son gelen mesaj)."""
    _pf_kabul(depo)
    r, _ = yaz(depo, "PA-06 olsun", PA06, s)
    assert r["eylem"] == "is_emri", r
    kalici.gonder(depo, wa)
    r01 = rev(depo)
    r, _ = bas(depo, f"o:{r01['is_emri_no']}:1", s)
    assert r["eylem"] == "secenek", r
    kalici.gonder(depo, wa)
    st = tek(depo, "SELECT id FROM secenek_setleri WHERE durum = 'acik'")
    r, g = bas(depo, f"s:{st['id']}:PA06", s)
    assert r["gerekce"] == "plan onaylandı", r
    kalici.gonder(depo, wa)
    ss = bayi(depo, g)
    return rev(depo), form_token(ss[1]) if len(ss) > 1 else "", g


def ozete_kadar(depo, wa, **alan) -> tuple[dict, dict]:
    """Form cevabına kadar. Dönen: (güncel revizyon, özet satırı)."""
    _, token, _ = forma_kadar(depo, wa)
    _, g = formu_gonder(depo, token, **alan)
    kalici.gonder(depo, wa)
    return rev(depo), bayi(depo, g)[0]


# ───────────────────────── eskizdeki görüşme (A1–A5) ─────────────────────────
def test_eskizdeki_gorusme(depo, wa, hizli_motor):
    """Çatı seçimi → form → standart dışı iki seçim → özet (r02) → Teklif iste → Patron. Metinler hedefle birebir."""
    r01, token, g = forma_kadar(depo, wa)
    no = r01["is_emri_no"]
    onay, form = bayi(depo, g)
    assert onay["body"] == no_yaz(HEDEF["cati_onayi"], no)
    assert form["body"] == HEDEF["form"] and token == f"sf:{durum(depo)['standart_adimi']['iz']}"
    assert r01["durum"] == "onaylandi"
    assert [p["body"] for p in patron(depo, g)] == [no_yaz(HEDEF["patron_onay"], no)]             # tek bildirim, ücretli şablon yok

    r, g = formu_gonder(depo, token, kaplama="sandvic", ic_duvar="100")
    assert r["eylem"] == "is_emri", r
    r02 = rev(depo)
    no2 = r02["is_emri_no"]
    assert revler(depo) == [(1, "onaylandi"), (2, "onay_bekliyor")] and r02["proje_id"] == r01["proje_id"]
    ie = r02["is_emri"]
    assert ie["yapi"]["duvar_kalinligi_cm"]["ic"] == 10 and ie["bina_ozellikleri"]["Çatı Kaplaması"] == "sandviç panel"
    assert [m["ad"] for m in ie["mahaller"]] == [m["ad"] for m in r01["is_emri"]["mahaller"]]
    ozet, belge = bayi(depo, g)
    assert ozet["body"] == HEDEF["ozet"]
    assert altbilgi(ozet) == no_yaz(HEDEF["ozet_altbilgi"], no2)
    assert dugmeler(ozet) == dict(zip(HEDEF["ozet_dugmeleri"], (f"t:{no2}:2", f"d:{no2}:2")))
    assert belge["kind"] == "document" and belge["body"].startswith(f"{no2} r02 · ÖN ONAYA SUNULAN TASLAK")
    assert not patron(depo, g)
    kalici.gonder(depo, wa)

    r, g = bas(depo, f"t:{no2}:2")
    assert r["gerekce"] == "plan onaylandı", r                                                    # özetteki revizyonun onayıdır
    assert [s["body"] for s in bayi(depo, g)] == [no_yaz(HEDEF["teklif"], no2)]
    assert revler(depo) == [(1, "onaylandi"), (2, "onaylandi")]
    p, sablon = patron(depo, g)
    assert p["body"] == no_yaz(HEDEF["patron_teklif"], no2) and NUMARA_A not in p["body"]
    assert sablon["kind"] == "template" and no2 in json.dumps(sablon, ensure_ascii=False)

    kalici.gonder(depo, wa)
    r, g = bas(depo, f"t:{no2}:2")                                                                # ikinci basış: yeni bildirim yok
    assert bayi(depo, g)[0]["body"].startswith(f"Teklif isteğiniz kayıtlı ({no2} r02).") and not patron(depo, g), r


def test_form_metni_standartlarla_ayni():
    """Mesajdaki standartlar formun kaynağıyla (`talep_formu.STANDART`) aynı kalır: biri değişirse bu test kırılır."""
    o = {ad: TF.OZELLIKLER[ad][0][deger] for ad, deger in TF.STANDART.items() if ad in TF.OZELLIKLER}
    yuk = f"{int(o['yukseklik'].split()[0]) / 100:.2f}".replace(".", ",")
    beklenen = [f"Dış duvar: {o['dis_duvar']}", f"İç duvar: {o['ic_duvar']}", f"Çatı: {o['kaplama']}, {o['cati_rengi'].split()[0]}",
                f"Pano yüksekliği: {yuk} m"]
    assert SA.FORM_METNI == HEDEF["form"]
    for satir in beklenen:
        assert satir in SA.FORM_METNI.split("\n"), satir
    assert "asma" in o["tavan"] and "Tavan: asma" in SA.FORM_METNI and o["pencere_rengi"] == "beyaz"


# ───────────────────────── standart kalsın ─────────────────────────
@pytest.mark.parametrize("soz", ["standart kalsın", "Standartlar aynen kalsın", "hepsi standart olsun", "aynen kalsın", "değişiklik yok"])
def test_standart_kalsin_sozle(depo, wa, hizli_motor, soz):
    """Form açılmadan "standart kalsın": özet gider; LLM'in niyeti ne olursa olsun kural bayinin sözünü okur."""
    forma_kadar(depo, wa)
    r, g = yaz(depo, soz, talep("onay", soz))
    kalici.gonder(depo, wa)
    ozet = bayi(depo, g)[0]
    assert ozet["body"] == HEDEF["ozet_standart"], (r, ozet["body"])
    son = rev(depo)
    assert set(dugmeler(ozet).values()) == {f"t:{son['is_emri_no']}:{son['rev']}", f"d:{son['is_emri_no']}:{son['rev']}"}
    r, g = bas(depo, f"t:{son['is_emri_no']}:{son['rev']}")
    assert bayi(depo, g)[0]["body"].startswith("Teklif isteğinizi aldım"), r
    assert rev(depo)["durum"] == "onaylandi"
    assert "Özellikler standart. Teklif sizde." in patron(depo, g)[0]["body"]


def test_standart_kalsin_formla(depo, wa, hizli_motor):
    son, ozet = ozete_kadar(depo, wa)
    assert ozet["body"] == HEDEF["ozet_standart"] and altbilgi(ozet) == f"{son['is_emri_no']} r{son['rev']:02d}"


def test_ayni_secim_yeni_revizyon_cizmez(depo, wa, hizli_motor):
    """Aynı form ikinci kez gönderilir: plan yeniden çizilmez, özet aynı planın görseliyle gider; "Teklif iste" o plana aittir."""
    son, _ = ozete_kadar(depo, wa, kaplama="sandvic")
    token = f"sf:{durum(depo)['standart_adimi']['iz']}"
    r, g = formu_gonder(depo, token, kaplama="sandvic")
    assert r["eylem"] == "cevapla" and len(revler(depo)) == son["rev"], r
    [ozet] = bayi(depo, g)                                                                         # PDF yeniden gitmez
    assert "sandviç panel" in ozet["body"] and list(dugmeler(ozet)) == HEDEF["ozet_dugmeleri"]


# ───────────────────────── "tamam" ve "teşekkürler" teklif isteği değildir ─────────────────────────
@pytest.mark.parametrize("soz", ["ok teşekkürler", "tamam", "evet", "çok güzel olmuş", "olur hocam"])
def test_zayif_soz_form_beklerken_sorulur(depo, wa, hizli_motor, soz):
    forma_kadar(depo, wa)
    onceki = revler(depo)
    r, g = yaz(depo, soz, talep("onay", soz))
    [c] = bayi(depo, g)
    assert c["body"] == HEDEF["kalsin_mi"] and list(dugmeler(c)) == HEDEF["kalsin_mi_dugmeleri"], r
    assert revler(depo) == onceki and not patron(depo, g)
    kalici.gonder(depo, wa)
    if soz == "tamam":                                                                             # iki düğme de çalışır
        r, g = bas(depo, dugmeler(c)["Formu aç"])
        assert form_token(bayi(depo, g)[0]).startswith("sf:"), r
        kalici.gonder(depo, wa)
        r, g = bas(depo, dugmeler(c)["Standart kalsın"])
        assert bayi(depo, g)[0]["body"] == HEDEF["ozet_standart"], r


@pytest.mark.parametrize("soz", ["ok teşekkürler", "tamam", "evet", "aynen kalsın"])
def test_zayif_soz_ozette_teklif_sayilmaz(depo, wa, hizli_motor, soz):
    son, _ = ozete_kadar(depo, wa, kaplama="sandvic")
    r, g = yaz(depo, soz, talep("onay", soz))
    [c] = bayi(depo, g)
    assert c["body"] == HEDEF["dugmeye_basin"] and list(dugmeler(c)) == HEDEF["ozet_dugmeleri"], r
    assert rev(depo)["durum"] == "onay_bekliyor" and not patron(depo, g)


@pytest.mark.parametrize("soz", ["teklif istiyorum", "teklifi gönderin lütfen", "onaylıyorum"])
def test_acik_sozle_teklif(depo, wa, hizli_motor, soz):
    son, _ = ozete_kadar(depo, wa, kaplama="sandvic")
    r, g = yaz(depo, soz, talep("onay", soz))
    assert [c["body"] for c in bayi(depo, g)] == [no_yaz(HEDEF["teklif"], son["is_emri_no"])], r
    assert rev(depo)["durum"] == "onaylandi" and patron(depo, g)


def test_fiyat_sorusu_adimi_bilir(depo, wa, hizli_motor):
    forma_kadar(depo, wa)
    r, g = yaz(depo, "fiyatı ne kadar", talep("soru", "fiyat soruyor"))
    assert "Önce özellikleri seçin" in bayi(depo, g)[0]["body"], r
    assert durum(depo)["asama"] == "onaylandi" and rev(depo)["durum"] == "onaylandi"


# ───────────────────────── Değiştir ─────────────────────────
def test_degistir_ozellikler(depo, wa, hizli_motor):
    son, ozet = ozete_kadar(depo, wa, kaplama="sandvic", ic_duvar="100")
    r, g = bas(depo, dugmeler(ozet)["Değiştir"])
    [c] = bayi(depo, g)
    assert c["body"] == HEDEF["degistir"] and list(dugmeler(c)) == HEDEF["degistir_dugmeleri"], r
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(c)["Özellikler"])
    [f] = bayi(depo, g)
    token = form_token(f)
    assert "Önceki seçimlerinizi de yeniden seçin: çatı kaplaması sandviç panel, iç duvar 100 mm." in f["body"], r
    kalici.gonder(depo, wa)
    r, g = formu_gonder(depo, token, kaplama="sandvic")                                            # iç duvar standarda döner
    assert r["eylem"] == "is_emri", r
    yeni = rev(depo)
    assert yeni["rev"] == son["rev"] + 1 and yeni["is_emri"]["yapi"]["duvar_kalinligi_cm"]["ic"] == 6
    assert "Standart dışı: çatı kaplaması sandviç panel\n" in bayi(depo, g)[0]["body"]


def test_degistir_cati(depo, wa, hizli_motor):
    """Değiştir › Çatı: bugünkü çatı seti. Başka çatı yeni revizyondur; onu onaylayınca özellikler durduğu için doğrudan özet gelir."""
    son, ozet = ozete_kadar(depo, wa, kaplama="sandvic")
    r, g = bas(depo, dugmeler(ozet)["Değiştir"])
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(bayi(depo, g)[0])["Çatı"])
    assert r["eylem"] == "secenek", r
    st = tek(depo, "SELECT id, adaylar FROM secenek_setleri WHERE durum = 'acik'")
    assert [a["kod"] for a in st["adaylar"]] == ["PA06", "PA06K", "PA06C"]
    assert bayi(depo, g)[0]["body"].startswith("Çatıyı yeniden seçin. Bu eve 3 çatı uygulanır.")
    kalici.gonder(depo, wa)
    r, g = bas(depo, f"s:{st['id']}:PA06C")
    assert r["eylem"] == "is_emri", r
    yeni = rev(depo)
    assert yeni["rev"] == son["rev"] + 1 and yeni["is_emri"]["talep"]["kaynak"] == "PA06C"
    assert yeni["is_emri"]["bina_ozellikleri"]["Çatı Kaplaması"] == "sandviç panel"                # özellik seçimi düşmedi
    kalici.gonder(depo, wa)
    r, g = bas(depo, f"o:{yeni['is_emri_no']}:{yeni['rev']}")
    assert r["gerekce"] == "plan onaylandı", r
    onay, oz = bayi(depo, g)
    assert "Çatı: beşik + salonda cumba" in oz["body"] and "sandviç panel" in oz["body"], oz["body"]
    assert list(dugmeler(oz)) == HEDEF["ozet_dugmeleri"] and not patron(depo, g)                   # onay bildirimi bir kez gider
    kalici.gonder(depo, wa)
    # çatı seti planın bugünkü çatısını (PA06C) bilir: aynı çatı seçilirse plan çizilmez
    r, g = bas(depo, dugmeler(oz)["Değiştir"])
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(bayi(depo, g)[0])["Çatı"])
    kalici.gonder(depo, wa)
    st = tek(depo, "SELECT id FROM secenek_setleri WHERE durum = 'acik'")
    r, g = bas(depo, f"s:{st['id']}:PA06C")
    assert r["gerekce"] == "plan onaylandı" and rev(depo)["rev"] == yeni["rev"], r
    assert "Çatı: beşik + salonda cumba" in bayi(depo, g)[-1]["body"]


def test_degistir_plan_sonra_ozet(depo, wa, hizli_motor):
    """Değiştir › Plan: "Neyi değiştirelim?"; pencere isteği yeni revizyon çizer (seçimler durur); onaydan sonra form değil özet gelir."""
    son, ozet = ozete_kadar(depo, wa, kaplama="sandvic")
    r, g = bas(depo, dugmeler(ozet)["Değiştir"])
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(bayi(depo, g)[0])["Plan"])
    assert "değiştirelim" in bayi(depo, g)[0]["body"], (r, bayi(depo, g)[0]["body"])
    kalici.gonder(depo, wa)
    r, g = yaz(depo, "yatak odası 1 penceresi 120x180 olsun", talep(
        "revizyon", "pencere", pencereler=[{"mahal": "yatak odası 1", "islem": "degistir", "olcu": "120x180"}]))
    assert r["eylem"] == "is_emri", r
    yeni = rev(depo)
    assert yeni["rev"] == son["rev"] + 1 and yeni["is_emri"]["bina_ozellikleri"]["Çatı Kaplaması"] == "sandviç panel"
    assert "Onayla" in dugmeler(bayi(depo, g)[0])                                                  # plan değişti: bugünkü onay düğmesi
    kalici.gonder(depo, wa)
    r, g = bas(depo, f"o:{yeni['is_emri_no']}:{yeni['rev']}")
    kalici.gonder(depo, wa)
    if r["eylem"] == "secenek":                                                                    # çatı seti (M-08): evin çatısı
        st = tek(depo, "SELECT id FROM secenek_setleri WHERE durum = 'acik'")
        r, g = bas(depo, f"s:{st['id']}:PA06")
    assert r["gerekce"] == "plan onaylandı", r
    oz = bayi(depo, g)[-1]
    assert oz["body"].startswith("*Özet*") and "sandviç panel" in oz["body"] and "pencere" in oz["body"].lower(), oz["body"]
    assert (oz.get("interactive") or {}).get("type") == "button"


def test_eski_dugme_gecmez(depo, wa, hizli_motor):
    """Yeni form cevabı r03'ü çizdi: r02'nin "Teklif iste" düğmesi teklif istemez."""
    son, ozet = ozete_kadar(depo, wa, kaplama="sandvic")
    formu_gonder(depo, f"sf:{durum(depo)['standart_adimi']['iz']}", kaplama="shingle")
    kalici.gonder(depo, wa)
    assert rev(depo)["rev"] == son["rev"] + 1
    r, g = bas(depo, dugmeler(ozet)["Teklif iste"])
    assert "eski bir mesaja ait" in bayi(depo, g)[0]["body"] and not patron(depo, g), r
    assert rev(depo)["durum"] == "onay_bekliyor"


def test_yazili_ozellik_forma_yonlendirilir(depo, wa, hizli_motor):
    """Bayi özelliği formda değil yazıyla ister: sessiz düşmez, form yeniden gider."""
    forma_kadar(depo, wa)
    r, g = yaz(depo, "çatı sandviç panel olsun", talep("revizyon", "çatı sandviç panel"))
    [f] = bayi(depo, g)
    assert f["body"].startswith(SA.FORMDA_METNI) and form_token(f).startswith("sf:"), r


def test_iptal_bugunku_gibi(depo, wa, hizli_motor):
    ozete_kadar(depo, wa, kaplama="sandvic")
    r, g = yaz(depo, "iptal", talep("red", "iptal"))
    assert r["durum"] != "basarisiz" and "teklif" not in bayi(depo, g)[0]["body"].lower() and not patron(depo, g), (r, bayi(depo, g)[0]["body"])
    assert SA.aktif(durum(depo)) is None


def test_musteri_ve_teslim_yeri_ozette(depo, wa, hizli_motor):
    son, ozet = ozete_kadar(depo, wa, musteri="Ayşe Kaya", il="Edirne")
    assert "Müşteri: Ayşe Kaya\nTeslim yeri: Edirne" in ozet["body"], ozet["body"]
    assert son["is_emri"]["talep"]["musteri_adi"] == "Ayşe Kaya", son["is_emri"]["talep"]


# ───────────────────────── ayar ve kapsam ─────────────────────────
@pytest.mark.parametrize("s", [KAPALI, {**ACIK, "talep_formu": {a: v for a, v in FORM_AYARI.items() if a != "standart_flow_id"}}],
                         ids=["ayar_kapali", "form_kimligi_yok"])
def test_ayar_kapaliyken_bugunku_cevap(depo, wa, hizli_motor, s):
    r01, _, g = forma_kadar(depo, wa, s)
    [c] = bayi(depo, g)
    assert c["body"] == no_yaz(HEDEF["cati_onayi"], r01["is_emri_no"]) + " Teklif aşamasına geçiliyor."
    p, sablon = patron(depo, g)
    assert "prefabrik planını onayladı" in p["body"] and sablon["kind"] == "template"
    assert "standart_adimi" not in durum(depo)


def test_ayar_kapali_baslar_ve_isleyiciye_ulasir(tmp_path):
    """Varsayılan kapalı; sunucudaki işleyici ayarı worker'a taşır (taşınmazsa açılsa da etkisiz kalırdı)."""
    import ayarlar
    import sys
    vps = str(Path(__file__).resolve().parents[2] / "vps")
    if vps not in sys.path:
        sys.path.insert(0, vps)
    import agent
    assert ayarlar.VARSAYILAN["standart_adimi"] == {"acik": False}
    assert not SA.acik(agent.isleme_ayari(ayarlar.oku(tmp_path)))
    ayarlar.dosya(tmp_path).write_text('{"standart_adimi": {"acik": true}}', encoding="utf-8")
    assert SA.acik(agent.isleme_ayari(ayarlar.oku(tmp_path)))


def test_celik_kapsam_disi(depo, wa, hizli_genel):
    kabul(depo)
    r, _ = yaz(depo, "Ç8801 olsun", talep(ozet="Ç8801 istiyor", katalog_kodu="Ç8801", yapi_turu="celik"))
    kalici.gonder(depo, wa)
    son = rev(depo)
    r, g = bas(depo, f"o:{son['is_emri_no']}:1")
    kalici.gonder(depo, wa)
    st = tek(depo, "SELECT id FROM secenek_setleri WHERE durum = 'acik'")
    r, g = bas(depo, f"s:{st['id']}:Ç8801")
    assert r["gerekce"] == "plan onaylandı", r
    assert bayi(depo, g)[0]["body"].endswith("Plan teknik kontrole gönderildi; sonucu size bildireceğiz.") and len(bayi(depo, g)) == 1
    assert "standart_adimi" not in durum(depo)
