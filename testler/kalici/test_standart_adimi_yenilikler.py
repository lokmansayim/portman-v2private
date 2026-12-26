"""İE-50 (D-277) · Standartlar adımı ile WhatsApp'ın yeni özellikleri birlikte açıkken (İE-51 kayan kart, İE-52 konum isteme, İE-53 menü,
"Planlarım", albüm, kişi kartı). Gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM ve ağ yok.

Kural: bayiye bir seferde tek soru. Konum plan onayında değil, form ve özet bittikten sonra ("Teklif iste") bir kez istenir.
Adım kapalıyken konum bugünkü gibi onaydan hemen sonra istenir (`test_ie52_konum_isaret_video.py`)."""
from __future__ import annotations

import json
import time

import pytest
from conftest import KOK, NUMARA_A, mesaj, talep, tek

import kalici
import standart_adimi as SA
import talep_formu as TF
from test_cati_onaydan_sonra import _pf_kabul
from test_celik_akisi import BAYI_KART, isle_hepsi
from test_prefabrik_formu_akisi import kabul as havuz_kabul
from test_prefabrik_formu_akisi import pf_ayar, sec, set_al
from test_standart_adimi import ACIK, HEDEF, bas, bayi, dugmeler, durum, form_token, forma_kadar, formu_gonder, ozete_kadar, rev, yaz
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


# ───────────────────────── İE-53: menü, "Planlarım", albüm, kişi kartı ─────────────────────────
HEPSI = {**ACIK, "konum_isteme": {"acik": True}, "menu": {"acik": True},
         "talep_formu": {**ACIK["talep_formu"], "album_flow_id": "5555555555", "prefabrik_flow_id": "6666666666", "talep2_flow_id": "7777777777"}}


def kart_gonder(depo, ad: str = "Ayşe Örnek") -> tuple[dict, dict]:
    time.sleep(1.1)
    g = mesaj("", None, bayi=BAYI_KART, tur="contacts")
    g["kisi"] = {"ad": ad, "telefon": "905550001122", "adet": 1}
    assert depo.mesaj_kaydet(g)
    [r] = isle_hepsi(depo, HEPSI)
    return r, g


def soz(depo, metin: str) -> tuple[dict, dict]:
    """Menünün tanıdığı söz: kayıtlı okuma yok; LLM'e gitse iş hataya düşer."""
    g = mesaj(metin, None, bayi=BAYI_KART)
    assert depo.mesaj_kaydet(g)
    [r] = isle_hepsi(depo, HEPSI)
    assert r["eylem"] == "cevapla" and r["gerekce"].startswith("menü: "), r
    return r, g


def test_kisi_karti_form_beklerken_bu_planindir(depo, wa, hizli_motor):
    """Müşterinin kartı form beklerken geldi: ad sonraki eve değil bu plana yazılır; özette ve planın kaydında görünür."""
    _, token, _ = forma_kadar(depo, wa, HEPSI)
    r, g = kart_gonder(depo)
    assert [s["body"] for s in bayi(depo, g)] == ["Müşteri adını kaydettim: Ayşe Örnek. Özetinizde bu ad yazacak."]
    assert "musteri_karti" not in durum(depo) and durum(depo)["standart_adimi"]["durum"] == "form"
    r, g = formu_gonder(depo, token, HEPSI, musteri_sevk="Muğla")
    ozet = bayi(depo, g)[0]["body"]
    assert "\nMüşteri: Ayşe Örnek\n" in ozet, ozet
    assert rev(depo)["is_emri"]["talep"]["musteri_adi"] == "Ayşe Örnek" and "905550001122" not in json.dumps(durum(depo))


def test_kisi_karti_ozet_beklerken(depo, wa, hizli_motor):
    """Özet gittikten sonra gelen kart: özet ve düğmeleri aynen; ad planın sonraki sürümünde yazar (bugünkü cümle)."""
    _, token, _ = forma_kadar(depo, wa, HEPSI)
    _, g = formu_gonder(depo, token, HEPSI, kaplama="sandvic")
    ozet = bayi(depo, g)[0]
    kalici.gonder(depo, wa)
    r, g = kart_gonder(depo)
    assert bayi(depo, g)[0]["body"] == METIN["kisi_plan_var"] and durum(depo)["standart_adimi"]["durum"] == "ozet"
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(ozet)["Teklif iste"], HEPSI)
    assert durum(depo)["standart_adimi"]["durum"] == "teklif" and "musteri_karti" not in durum(depo), r


def test_planlarim_adimin_dugmeleriyle_gelir(depo, wa, hizli_motor):
    """"Planlarım" adımı bozmaz. Form beklerken onaylı plan düğmesiz gelir; özet beklerken [Teklif iste] [Değiştir] ile gelir."""
    r01, token, _ = forma_kadar(depo, wa, HEPSI)
    kalici.gonder(depo, wa)
    soz(depo, "planlarım")
    _, g = bas(depo, f"p:{r01['is_emri_no']}:1", HEPSI)
    ss = bayi(depo, g)
    assert ss[0]["body"] == f"Planınız: {r01['is_emri_no']} r01, onaylandı." and not dugmeler(ss[0]) and "TASLAK" not in ss[1]["body"], ss
    assert durum(depo)["standart_adimi"]["durum"] == "form"
    formu_gonder(depo, token, HEPSI, kaplama="sandvic")
    kalici.gonder(depo, wa)
    _, g = bas(depo, f"p:{r01['is_emri_no']}:2", HEPSI)
    s = bayi(depo, g)[0]
    assert list(dugmeler(s)) == HEDEF["ozet_dugmeleri"] and s["body"].endswith("r02, onay bekliyor."), s
    kalici.gonder(depo, wa)
    r, g = bas(depo, dugmeler(s)["Teklif iste"], HEPSI)
    assert r["gerekce"] == "plan onaylandı", r
    teklif_ve_konum(depo, g)


def test_form_sozu_beklenen_formu_getirir(depo, wa, hizli_motor):
    """Standartlar formu beklerken "formu gönder" o formdur; "/form" komutu talep formunu getirir (menünün işi). Teklif istendikten sonra
    "form" yine talep formudur."""
    _, token, _ = forma_kadar(depo, wa, HEPSI)
    _, g = soz(depo, "formu gönder")
    [s] = bayi(depo, g)
    assert form_token(s) == token and s["body"] == SA.YENIDEN_METNI
    _, g = soz(depo, "/form")
    assert "sf:" not in json.dumps(bayi(depo, g)[0]["interactive"])
    r, g = formu_gonder(depo, token, HEPSI)                                                       # talep formu gelse de adım sürer
    assert bayi(depo, g)[0]["body"] == HEDEF["ozet_standart"], r
    _, g = soz(depo, "formu gönder")
    assert "sf:" not in json.dumps(bayi(depo, g)[0]["interactive"])


def test_albumden_baska_ev_secilince_adim_yeni_eve_gecer(depo, wa, hizli_motor):
    """Özet beklerken albümden başka ev seçildi: yeni plan çizilir, eski evin seçimi taşınmaz; yeni evin onayından sonra form yeniden gelir."""
    _, token, _ = forma_kadar(depo, wa, HEPSI)
    formu_gonder(depo, token, HEPSI, kaplama="sandvic")
    kalici.gonder(depo, wa)
    _pf_kabul(depo, ("PA04",))
    _, g = soz(depo, "hazır evler")
    jeton = bayi(depo, g)[0]["interactive"]["action"]["parameters"]["flow_token"]
    time.sleep(1.1)
    oz = TF.cevap_ozeti(json.dumps({"flow_token": jeton, "kod": "PA04"}))
    g = mesaj(TF.metin(oz), None, bayi=BAYI_KART, tur="interactive")
    g["form"] = oz
    assert depo.mesaj_kaydet(g)
    [r] = isle_hepsi(depo, HEPSI)
    assert (r["eylem"], r["gerekce"]) == ("is_emri", "şablon PA04"), r
    assert (rev(depo)["is_emri"].get("bina_ozellikleri") or {}).get("Çatı Kaplaması") != "sandviç panel"
    g = onayla(depo, wa, HEPSI)
    assert bayi(depo, g)[1]["body"] == HEDEF["form"] and form_token(bayi(depo, g)[1]) == f"sf:{durum(depo)['standart_adimi']['iz']}"


def test_talepteki_musteri_adi_ozette(depo, wa, hizli_motor):
    """Müşterinin adı talepte yazıldıysa (D-185) özet onu planın kaydından okur."""
    _pf_kabul(depo, ("PA04",))
    t = talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik", musteri={"ad": "Ahmet Yılmaz"})
    r, _ = yaz(depo, "Ahmet Yılmaz için PA-04 olsun", t, HEPSI)
    assert r["eylem"] == "is_emri", r
    onayla(depo, wa, HEPSI)
    kalici.gonder(depo, wa)
    r, g = yaz(depo, "standart kalsın", talep("onay", ""), HEPSI)
    assert "\nMüşteri: Ahmet Yılmaz\n" in bayi(depo, g)[0]["body"], bayi(depo, g)[0]["body"]


@pytest.mark.parametrize("adim", ["form", "ozet"])
def test_menu_listesi_ve_yapi_dugmesi_adimi_bozmaz(depo, wa, hizli_motor, adim):
    """D-282 adımla birlikte: "/" ve "menü" listeyi getirir, listedeki "Talep formu" ile eski yapı tipi düğmesi yeni talebin formudur.
    Üçü de planı kapatmaz; form ya da özet beklemeye devam eder."""
    _, token, _ = forma_kadar(depo, wa, HEPSI)
    if adim == "ozet":
        formu_gonder(depo, token, HEPSI, kaplama="sandvic")
    kalici.gonder(depo, wa)
    once = durum(depo)
    for s in ("/", "menü"):
        _, g = soz(depo, s)
        assert [x["id"] for x in bayi(depo, g)[0]["interactive"]["action"]["sections"][0]["rows"]][:2] == ["m:evler", "m:form"]
    kalici.gonder(depo, wa)
    _, g = bas(depo, "m:form", HEPSI)                                                             # yapı tipi sorulur; Standartlar formu gelmez
    tip = dugmeler(bayi(depo, g)[0])
    assert list(tip) == ["Prefabrik", "Çelik"], tip
    kalici.gonder(depo, wa)
    r, g = bas(depo, tip["Prefabrik"], HEPSI)
    [m] = bayi(depo, g)
    assert r["gerekce"] == "açık plan varken talep formu" and m["interactive"]["type"] == "flow" and "sf:" not in json.dumps(m["interactive"]), r
    kalici.gonder(depo, wa)
    d = durum(depo)
    assert all(d.get(a) == once.get(a) for a in ("standart_adimi", "onaylanan", "asama", "son_is_emri")), d
    if adim == "form":
        r, g = formu_gonder(depo, token, HEPSI)
        assert bayi(depo, g)[0]["body"] == HEDEF["ozet_standart"], r


def test_kartlar_reddedilirse_yedek_cati_mesaji_adima_gelir(depo, wa, hizli_motor, kanal_dizini):
    """İE-51'in yedeği adımla birlikte: Meta çatı kartlarını almazsa eski çatı mesajı gider; düğmesi çatıyı seçer, onaydan sonra adım sürer."""
    (kanal_dizini / "yayin" / "kart").mkdir(parents=True)
    s = {**ACIK, "kayan_kart": {"acik": True, "taban_url": "https://portman.ornek.invalid/kart"}}
    _, ozet = ozete_kadar(depo, wa, kaplama="sandvic")
    _, g = bas(depo, dugmeler(ozet)["Değiştir"], s)
    kalici.gonder(depo, wa)
    bas(depo, dugmeler(bayi(depo, g)[0])["Çatı"], s)

    def reddeden(satir):
        if (satir["satir"].get("interactive") or {}).get("type") == "carousel":
            raise kalici.Reddedildi("Meta kabul etmedi")
        return wa(satir)

    assert kalici.gonder(depo, reddeden)["yedek"] == 1
    y = tek(depo, "SELECT satir FROM giden WHERE satir ? 'yedegi'")["satir"]
    dugme = next(v for ad, v in dugmeler(y).items() if v.endswith(":PA06K"))
    r, g = bas(depo, dugme, s)
    assert r["eylem"] == "is_emri" and durum(depo)["asama"] == "onay_bekliyor", r
