"""İE-53 · hazır evler albümünden seçim, sohbet açılışı ve kısa menü, "Planlarım", müşterinin kişi kartı. Gerçek Postgres, sahte Graph API; ağ,
LLM ve gerçek Motor yok.

Ölçü (docs/is_emirleri/IE-53.md): metinler hedef örnekle harfi harfine aynı; menü mesajı LLM'e gitmez ve açık işi değiştirmez; "Planlarım" yalnız
bayinin kendi planlarını gösterir; müşterinin telefonu yalnız panelde görünür."""
from __future__ import annotations

import json

import pytest

import album as AL
import ayarlar as AY
import isaret as IS
import kisi as KS
import menu as MN
import talep_formu as TF
import test_celik_akisi as CA
import test_gorsel_akisi as GA
import worker as W
from conftest import NUMARA_A, NUMARA_B, geri_al, mesaj, sorgu, talep, tek
from test_ie52_konum_isaret_video import (BAYI, HEDEF, KATMAN, PA04, bayi, gelir, gidenler, gonderici, isle, meta, onayla,  # noqa: F401
                                          plan)
from test_celik_akisi import hizli_genel  # noqa: F401
from test_panel import DOGRU, Istemci, pn  # noqa: F401

MENU = {**KATMAN, "menu": {"acik": True}}
ALBUM = {**MENU, "talep_formu": {"acik": True, "talep2_flow_id": "111", "prefabrik_flow_id": "222", "celik2_flow_id": "333", "album_flow_id": "444",
                                 "taslak": False}}
KART = [{"name": {"formatted_name": "Ayşe Örnek", "first_name": "Ayşe"}, "phones": [{"phone": "+90 555 000 11 22", "wa_id": "905550001122"}]}]


@pytest.fixture
def llmsiz(monkeypatch):
    """LLM'e giden mesajlar (kayıtlı çıkarımı olan PA-04 talebi dışında) burada birikir; test sonunda boş olmalı."""
    giden, asil = [], W.cikar
    monkeypatch.setattr(W, "cikar", lambda g, *a, **k: asil(g, *a, **k) if g.get("test_cikarim") else giden.append(g["text"]) or 1 / 0)
    yield
    assert giden == []


def durum(depo) -> dict:
    return tek(depo, "SELECT durum FROM konusmalar WHERE gonderen = %s", NUMARA_A)["durum"]


def yaz(depo, metin: str, ayar: dict, **ek) -> dict:
    """Bayinin düz yazısı → işin sonucu."""
    assert depo.mesaj_kaydet(mesaj(metin, None, bayi=BAYI, **ek))
    return isle(depo, ayar)


def sec(depo, satir: dict, kimlik: str, ayar: dict, numara: str = NUMARA_A) -> dict:
    gelir(depo, "interactive", {"type": "list_reply", "list_reply": {"id": kimlik, "title": "x"}}, "wamid.SEC" + kimlik.replace(":", "x").replace("-", "x"), numara,
          context={"id": satir["dis_id"], "from": "1"})
    return isle(depo, ayar)


# ───────────────────────── açılış soruları ve kısa menü ─────────────────────────
@pytest.mark.parametrize("metin,komut", [
    ("Hazır evleri görmek istiyorum", "evler"), ("/evler", "evler"), ("hazır evler", "evler"), ("Yeni ev planı istiyorum", "yeni"), ("/form", "form"), ("/form.", "form"),
    ("Elimde çizim var", "cizim"), ("Nasıl çalışır?", None), ("/nasil", "nasil"), ("/planlarim", "planlarim"), ("Planlarım", "planlarim"),
    ("planlarımı göster", "planlarim"), ("yetkiliyle görüşmek istiyorum", "yetkili"), ("/yetkili", "yetkili"), ("/bilinmeyen", None),
    ("2+1 70 m² ev planı istiyorum", None), ("hazır evlerden 3+1 olanı istiyorum", None), ("yeni talep", None), ("evet", None),
    ("/", "menu"), (" / ", "menu"), ("menü", "menu"), ("Menü.", "menu"), ("menüde ne var", None), ("//", None),
    ("elimde çizim var ama 1 oda eklenecek", None), ("/form 2+1 70 m² ev istiyorum", None), ("/evler 3+1 olsun", None), ("", None)])
def test_taninan_sozler(metin, komut):
    g = {"type": "text", "text": metin, "bayi": BAYI, "role": "bayi"}
    assert MN.coz(g, MENU) == komut
    assert MN.coz(g, KATMAN) is None and MN.coz({**g, "bayi": None}, MENU) is None and MN.coz({**g, "role": "muhendis"}, MENU) is None


def test_menu_json_ve_betik_metinleri():
    a = MN.AYAR
    assert [MN.coz({"type": "text", "text": s, "bayi": BAYI}, MENU) or "nasil" for s in a["prompts"]] == ["yeni", "evler", "cizim", "nasil"]
    assert all(W.nasil_calisir_mesaji({"type": "text", "text": s, "bayi": BAYI}) for s in a["prompts"][3:])                 # dördüncü soru bugünkü yoldan
    assert MN.KOMUTLAR == ("evler", "form", "planlarim", "yetkili", "nasil")


def test_menu_cevaplari_llmsiz_ve_acik_isi_degistirmez(depo, bayi, gonderici, hizli_motor, llmsiz):  # noqa: F811
    plan(depo, gonderici)
    once = tek(depo, "SELECT durum FROM konusmalar WHERE gonderen = %s", NUMARA_A)["durum"]
    for metin, ayar, beklenen in (("Hazır evleri görmek istiyorum", ALBUM, HEDEF["album_daveti"]), ("/evler", MENU, HEDEF["albumsuz"]),
                                  ("Elimde çizim var", {**MENU, "gorsel_okuma": {"acik": True}}, HEDEF["menu_cizim"])):
        r = yaz(depo, metin, ayar)
        assert r["eylem"] == "cevapla" and gidenler(depo)[-1]["govde"] == beklenen
    yaz(depo, "Yeni ev planı istiyorum", ALBUM)
    assert gidenler(depo)[-1]["govde"].startswith(HEDEF["menu_form"])
    yaz(depo, "/nasil", MENU)
    assert any("interactive" not in r["satir"] and str(r["satir"].get("filename") or "").startswith("Portman_Nasil_calisir") for r in gidenler(depo)[-2:])
    assert tek(depo, "SELECT durum FROM konusmalar WHERE gonderen = %s", NUMARA_A)["durum"]["asama"] == once["asama"] == "onay_bekliyor"


def dugme(depo, kimlik_sonu: str, mid: str, ayar: dict) -> dict:
    """Son düğmeli mesajın `…:<kimlik_sonu>` düğmesine basılır → işin sonucu."""
    s = next(r for r in reversed(gidenler(depo)) if ((r["satir"].get("interactive") or {}).get("type")) == "button")
    [kimlik] = [b["reply"]["id"] for b in s["satir"]["interactive"]["action"]["buttons"] if b["reply"]["id"].endswith(":" + kimlik_sonu)]
    gelir(depo, "interactive", {"type": "button_reply", "button_reply": {"id": kimlik, "title": "x"}}, mid, context={"id": s["dis_id"], "from": "1"})
    return isle(depo, ayar)


@pytest.mark.parametrize("asama", ["onay_bekliyor", "revizyon", "cati_adimi"])
@pytest.mark.parametrize("tip,flow,davet", [("prefabrik", "222", "Prefabrik talep formunu doldurun."), ("celik", "333", "Çelik talep formunu doldurun.")])
def test_acik_plan_varken_form_dugmesi(depo, bayi, gonderici, hizli_motor, llmsiz, asama, tip, flow, davet):  # noqa: F811
    """Lokman'ın denemesi, 26 Aralık 2026: plan onay beklerken "form" → [Prefabrik] "Bu düğme eski bir mesaja ait" diye reddediliyordu.
    Seçilen tipin formu gelir; açık plan ve konuşmanın adımı değişmez, planın düğmesi yine geçerlidir."""
    if asama == "cati_adimi":
        for x in ("PA06", "PA06K", "PA06C"):
            depo.aday_yaz(x, "gecerli", referans_model=x, muhendis_kabulu={"kim": "test", "tarih": "2026-12-25", "not": ""})
        assert depo.mesaj_kaydet(mesaj("PA-06 olsun", talep(ozet="PA-06", katalog_kodu="PA-06", yapi_turu="prefabrik"), bayi=BAYI)); isle(depo)
    else:
        plan(depo, gonderici)
    gonderici()
    p = next(r for r in gidenler(depo) if IS.onay_dugmesi(r["satir"]))
    if asama != "onay_bekliyor":
        g = GA.buton(("o" if asama == "cati_adimi" else "r") + ":%s:%d" % IS.onay_dugmesi(p["satir"]), p["dis_id"]); g["timestamp"] += 2
        assert depo.mesaj_kaydet(g); isle(depo, ALBUM); gonderici()
    ayni = ("asama", "taslak", "son_is_emri", "cati_adimi", "secenek_seti", "son_soru_alani", "revizyon")
    once = {a: durum(depo).get(a) for a in ayni}
    assert bool(once["cati_adimi"]) == (asama == "cati_adimi") and once["asama"] == ("revizyon" if asama == "revizyon" else "onay_bekliyor")
    yaz(depo, "/form", ALBUM); gonderici()
    r = dugme(depo, tip, "wamid.TIP1", ALBUM)
    s = gidenler(depo)[-1]
    assert r["eylem"] == "cevapla" and s["govde"].startswith(davet), r
    assert s["satir"]["interactive"]["action"]["parameters"]["flow_id"] == flow
    assert {a: durum(depo).get(a) for a in ayni} == once


def test_acik_plan_varken_gelen_form_yeni_plani_cizer(depo, bayi, gonderici, hizli_motor, llmsiz):  # noqa: F811
    p = plan(depo, gonderici); yaz(depo, "form", ALBUM); gonderici(); dugme(depo, "prefabrik", "wamid.TIP2", ALBUM); gonderici()
    s = gidenler(depo)[-1]
    alanlar = {"flow_token": TF.satir_tokeni(s["satir"]), "kat": "1", "oda": "2+1", "alan": "78"}
    gelir(depo, "interactive", {"type": "nfm_reply", "nfm_reply": {"name": "flow", "body": "Sent", "response_json": json.dumps(alanlar)}},
          "wamid.TIP3", context={"id": s["dis_id"], "from": "1"})
    r = isle(depo, ALBUM)
    assert r["eylem"] in ("is_emri", "secenek"), r
    assert (durum(depo).get("son_is_emri") or {}).get("is_emri_no") != p["satir"]["is_emri_no"]


def test_yalniz_bolu_isareti_komut_listesini_getirir(depo, bayi, gonderici, meta, hizli_motor, llmsiz):  # noqa: F811
    plan(depo, gonderici); once = durum(depo)
    yaz(depo, "/", ALBUM); gonderici()
    s = gidenler(depo)[-1]; i = meta.gidenler()[-1]["interactive"]
    satirlar = i["action"]["sections"][0]["rows"]
    assert {"govde": s["govde"], "dugme": i["action"]["button"], "satirlar": [[x["title"], x["description"]] for x in satirlar]} == HEDEF["menu_listesi"]
    assert i["type"] == "list" and tuple(x["id"].removeprefix("m:") for x in satirlar) == MN.KOMUTLAR
    for x, beklenen in zip(satirlar, (HEDEF["album_daveti"], HEDEF["menu_form"], HEDEF["planlarim"], HEDEF["menu_yetkili"], None)):
        n = len(gidenler(depo))
        assert sec(depo, s, x["id"], ALBUM)["eylem"] == "cevapla"
        yeni = gidenler(depo)[n:]
        assert any((r["govde"] or "").startswith(beklenen) for r in yeni) if beklenen else \
            any(str(r["satir"].get("filename") or "").startswith("Portman_Nasil_calisir") for r in yeni), x
    assert durum(depo)["asama"] == once["asama"] and durum(depo)["son_is_emri"] == once["son_is_emri"]
    assert MN.coz({"reply_id": "m:bilinmeyen", "bayi": BAYI}, MENU) is None


def test_yetkili_lokmana_haber_verir(depo, bayi, llmsiz):  # noqa: F811
    yaz(depo, "yetkiliyle görüşmek istiyorum", MENU)
    assert gidenler(depo)[-1]["govde"] == HEDEF["menu_yetkili"]
    haber = [r["govde"] or "" for r in gidenler(depo, "PATRON")]
    assert any("sizinle görüşmek istiyor" in h for h in haber) and not any(NUMARA_A in h for h in haber)


def test_menu_kapaliyken_mesaj_bugunku_yoldan_gider(depo, bayi, monkeypatch):  # noqa: F811
    cagri = []
    monkeypatch.setattr(W, "cikar", lambda *a, **k: cagri.append(1) or (_ for _ in ()).throw(RuntimeError("llm")))
    yaz(depo, "planlarım", KATMAN)
    assert cagri == [1] and AY.VARSAYILAN["menu"] == {"acik": False}


def test_yeni_ev_plani_acik_taslagi_kapatir_form_kapatmaz(depo, bayi, gonderici, hizli_motor):  # noqa: F811
    t = talep("yeni_talep", "3+1 ev", oda_programi="3+1", yapi_turu="prefabrik", musteri={"ad": "Eski Müşteri"})
    assert depo.mesaj_kaydet(mesaj("Eski Müşteri için 3+1 prefabrik ev", t, bayi=BAYI)) and isle(depo)["eylem"] == "sor"
    for metin, ad in (("/form", "Eski Müşteri"), ("Yeni ev planı istiyorum", None)):
        yaz(depo, metin, ALBUM)
        p = next(r for r in reversed(gidenler(depo)) if r["satir"].get("interactive"))["satir"]["interactive"]
        assert ((durum(depo).get("taslak") or {}).get("musteri") or {}).get("ad") == ad
        assert "Eski Müşteri" not in json.dumps(p, ensure_ascii=False) if ad is None else p["action"]["parameters"]["flow_token"].endswith(":1")


# ───────────────────────── hazır evler albümü ─────────────────────────
def album_cevabi(depo, kod: str, mid: str, ayar=ALBUM) -> dict:
    s = next(r for r in reversed(gidenler(depo)) if ((r["satir"].get("interactive") or {}).get("type")) == "flow")
    token = s["satir"]["interactive"]["action"]["parameters"]["flow_token"]
    gelir(depo, "interactive", {"type": "nfm_reply", "nfm_reply": {"name": "flow", "body": "Sent", "response_json": json.dumps({"flow_token": token, "kod": kod})}},
          mid, context={"id": s["dis_id"], "from": "1"})
    return isle(depo, ayar)


def test_albumden_secilen_evin_plani_gelir(depo, bayi, gonderici, meta, hizli_motor, llmsiz):  # noqa: F811
    yaz(depo, "/evler", ALBUM); gonderici()
    p = meta.gidenler()[-1]["interactive"]["action"]["parameters"]
    assert p["flow_id"] == "444" and p["flow_cta"] == "Hazır evler" and p["flow_token"].startswith("al:") and "data" not in (p.get("flow_action_payload") or {})
    r = album_cevabi(depo, "PA04", "wamid.ALBUM1")
    assert (r["eylem"], r["gerekce"]) == ("is_emri", "şablon PA04"), r
    d = tek(depo, "SELECT durum FROM konusmalar WHERE gonderen = %s", NUMARA_A)["durum"]
    assert d["asama"] == "onay_bekliyor" and d["son_is_emri"]["talep"]["kaynak"] == "PA04"


def test_albumden_taninmayan_ev_plan_cizmez(depo, bayi, gonderici, hizli_motor, llmsiz):  # noqa: F811
    yaz(depo, "/evler", ALBUM); gonderici()
    album_cevabi(depo, "PA999", "wamid.ALBUM2")
    assert not depo.son_planlar(NUMARA_A, 10) and gidenler(depo)[-1]["govde"]


def test_plan_onay_beklerken_albumden_secilen_ev(depo, bayi, gonderici, hizli_motor, llmsiz):  # noqa: F811
    depo.aday_yaz("PA58", "gecerli", referans_model="PA58", muhendis_kabulu={"kim": "test", "tarih": "2026-12-25", "not": ""})
    plan(depo, gonderici); yaz(depo, "/evler", ALBUM); gonderici()
    r = album_cevabi(depo, "PA58", "wamid.ALBUM4")
    assert (r["eylem"], r["gerekce"]) == ("is_emri", "şablon PA58")
    yaz(depo, "planlarım", MENU)
    satirlar = gidenler(depo)[-1]["satir"]["interactive"]["action"]["sections"][0]["rows"]
    assert [x["description"] for x in satirlar] == ["2+1 · 60 m² · r01 · onay bekliyor", "2+1 · 78 m² · r01 · onaylanmadı"]
    gonderici(); n = len(gidenler(depo)); sec(depo, gidenler(depo)[-1], satirlar[1]["id"], MENU)
    assert gidenler(depo)[n]["govde"].endswith("r01, onaylanmadı.") and "interactive" not in gidenler(depo)[n]["satir"]      # kapanan planda düğme yok


@pytest.mark.parametrize("kod,beklenen", [("PA58", ("is_emri", "şablon PA58")), ("PA06", ("sor", None))])
def test_cati_sorulurken_albumden_secilen_ev(depo, bayi, gonderici, hizli_motor, llmsiz, kod, beklenen):  # noqa: F811
    """Başka ev seçilirse çatı adımı kapanır ve o evin planı gelir; aynı evin seçilmesi çatı seçimi ve onay sayılmaz."""
    for x in ("PA06", "PA06K", "PA06C", "PA58"):
        depo.aday_yaz(x, "gecerli", referans_model=x, muhendis_kabulu={"kim": "test", "tarih": "2026-12-25", "not": ""})
    assert depo.mesaj_kaydet(mesaj("PA-06 olsun", talep(ozet="PA-06", katalog_kodu="PA-06", yapi_turu="prefabrik"), bayi=BAYI)); isle(depo); gonderici()
    p = next(r for r in gidenler(depo) if IS.onay_dugmesi(r["satir"]))
    g = GA.buton("o:%s:%d" % IS.onay_dugmesi(p["satir"]), p["dis_id"]); g["timestamp"] += 2
    assert depo.mesaj_kaydet(g) and isle(depo)["eylem"] == "secenek" and durum(depo)["cati_adimi"]
    yaz(depo, "/evler", ALBUM); gonderici()
    r = album_cevabi(depo, kod, "wamid.ALBUM5")
    assert r["eylem"] == beklenen[0] and beklenen[1] in (None, r["gerekce"]), r
    assert bool(durum(depo).get("cati_adimi")) == (kod == "PA06") and not sorgu(depo, "SELECT 1 FROM revizyonlar WHERE durum = 'onaylandi'")


def test_celik_plan_listede_ve_yeniden_gelir(depo, bayi, hizli_genel, monkeypatch):  # noqa: F811
    CA.kabul(depo); CA.r01(depo)
    yaz(depo, "/planlarim", MENU)
    [satir] = gidenler(depo)[-1]["satir"]["interactive"]["action"]["sections"][0]["rows"]
    assert satir["description"] == "2+1 · 88 m² · r01 · onay bekliyor"
    n = len(gidenler(depo)); gelir(depo, "interactive", {"type": "list_reply", "list_reply": {"id": satir["id"], "title": "x"}}, "wamid.CELIK1"); isle(depo, MENU)
    ilk, belge = gidenler(depo)[n:]
    assert ilk["govde"].endswith("r01, onay bekliyor.") and ilk["satir"]["kind"] == "interactive" and belge["satir"]["filename"].startswith("Portman_PM-")


def test_24_saat_sonra_planlarim(depo, bayi, gonderici, hizli_motor, llmsiz):  # noqa: F811
    plan(depo, gonderici); geri_al(depo, NUMARA_A, 25)
    with depo.baglan() as c:
        c.execute("UPDATE mesajlar SET wa_zamani = wa_zamani - interval '25 hours'")
    yaz(depo, "planlarım", MENU)
    s = gidenler(depo)[-1]
    assert s["govde"].startswith("Önceki talebiniz") and s["govde"].endswith(HEDEF["planlarim"])
    assert s["satir"]["interactive"]["action"]["sections"][0]["rows"][0]["description"].endswith("r01 · onaylanmadı")


def test_kabulu_olmayan_ev_icin_plan_yok_cevap_var(depo, bayi, gonderici, hizli_motor, llmsiz):  # noqa: F811
    yaz(depo, "/evler", ALBUM); gonderici()
    album_cevabi(depo, "PA58", "wamid.ALBUM3")
    assert gidenler(depo)[-1]["govde"] == HEDEF["album_ev_acik_degil"] and "PA-58 · 60 m² · 2+1" in gidenler(depo, "PATRON")[0]["govde"]
    assert not depo.son_planlar(NUMARA_A, 10)


# ───────────────────────── Planlarım ─────────────────────────
def test_planlarim_listesi_ve_secilen_plan(depo, bayi, gonderici, meta, hizli_motor, llmsiz):  # noqa: F811
    yaz(depo, "Planlarım", MENU)
    assert gidenler(depo)[-1]["govde"] == HEDEF["planlarim_yok"]
    p = plan(depo, gonderici); no = p["satir"]["is_emri_no"]
    yaz(depo, "Planlarım", MENU); gonderici()
    liste = meta.gidenler()[-1]["interactive"]
    [satir] = liste["action"]["sections"][0]["rows"]
    assert liste["body"]["text"] == HEDEF["planlarim"] and satir["id"] == f"p:{no}:1" and len(satir["title"]) <= 24
    assert satir["description"].endswith("m² · r01 · onay bekliyor") and "2+1" in satir["description"]
    n = len(gidenler(depo))
    sec(depo, gidenler(depo)[-1], satir["id"], MENU)
    yeni = gidenler(depo)[n:]
    assert yeni[0]["govde"] == f"Planınız: {no} r01, onay bekliyor." and [b["reply"]["title"] for b in yeni[0]["satir"]["interactive"]["action"]["buttons"]] == ["Onayla", "Revize et"]
    assert yeni[1]["satir"]["kind"] == "document" and yeni[1]["satir"]["filename"].endswith(".pdf")


def test_onaylanan_planin_dugmesi_yok_ve_baska_bayi_goremez(depo, bayi, gonderici, hizli_motor, llmsiz):  # noqa: F811
    p = plan(depo, gonderici); no = p["satir"]["is_emri_no"]
    onayla(depo, p, MENU); gonderici()
    yaz(depo, "/planlarim", MENU); gonderici()
    s = gidenler(depo)[-1]
    assert s["satir"]["interactive"]["action"]["sections"][0]["rows"][0]["description"].endswith("· onaylandı")
    n = len(gidenler(depo)); sec(depo, s, f"p:{no}:1", MENU)
    yeni = gidenler(depo)[n:]
    assert yeni[0]["govde"] == f"Planınız: {no} r01, onaylandı." and "interactive" not in yeni[0]["satir"] and yeni[-1]["satir"]["kind"] == "document" and yeni[-1]["govde"] == f"{no} r01"
    depo.bayi_yaz(NUMARA_B, ad="Deneme Bayi B", kod="TSTB")
    assert depo.son_planlar(NUMARA_B, 10) == [] and depo.planin_kaydi(NUMARA_B, no, 1) is None
    gelir(depo, "interactive", {"type": "list_reply", "list_reply": {"id": f"p:{no}:1", "title": "x"}}, "wamid.B1", NUMARA_B)
    isle(depo, MENU)
    assert [r["govde"] for r in gidenler(depo, NUMARA_B)] == [MN.PLAN_BULUNAMADI]


# ───────────────────────── kişi kartı ─────────────────────────
def test_kisi_karti_once_gelirse_plana_yazilir_ve_telefon_yalniz_panelde(depo, bayi, gonderici, hizli_motor, pn):  # noqa: F811
    assert gelir(depo, "contacts", KART, "wamid.KISI1") == "sahiplenildi"
    r = isle(depo)
    assert r["kisi"] == "kaydedildi" and gidenler(depo)[-1]["govde"] == HEDEF["kisi_plan_yok"]
    p = plan(depo, gonderici)
    ie = tek(depo, "SELECT is_emri FROM revizyonlar")["is_emri"]
    assert ie["talep"]["musteri_adi"] == "Ayşe Örnek" and "musteri_karti" not in tek(depo, "SELECT durum FROM konusmalar WHERE gonderen = %s", NUMARA_A)["durum"]
    assert "905550001122" not in json.dumps([dict(r, olusturuldu=None) for r in gidenler(depo) + gidenler(depo, "PATRON")], default=str) and "905550001122" not in json.dumps(ie)
    assert any("Ayşe Örnek" in (x["govde"] or "") and "Telefon panelde" in x["govde"] for x in gidenler(depo, "PATRON"))
    c = Istemci(pn); c.giris(DOGRU)
    assert "telefon: 905550001122" in c.git("GET", f"/panel/konusma/{NUMARA_A}")[1].decode()
    gelir(depo, "contacts", [{**KART[0], "name": {"formatted_name": "Ayşe Örnek"}}], "wamid.KISI2"); isle(depo)
    assert gidenler(depo)[-1]["govde"] == HEDEF["kisi_plan_var"] and p
    d = tek(depo, "SELECT durum FROM konusmalar WHERE gonderen = %s", NUMARA_A)["durum"]
    assert d["asama"] == "onay_bekliyor" and d["taslak"]["musteri"]["ad"] == "Ayşe Örnek"


def test_kisi_karti_onayli_plandan_sonra(depo, bayi, gonderici, hizli_motor):  # noqa: F811
    onayla(depo, plan(depo, gonderici), KATMAN)
    gelir(depo, "contacts", KART, "wamid.KISI3"); isle(depo)
    assert gidenler(depo)[-1]["govde"] == HEDEF["kisi_plan_onayli"]


@pytest.mark.parametrize("kart,metin", [([{"name": {}, "phones": []}], "kisi_adsiz"), ([{"name": {"formatted_name": "+90 555 000 11 22"}}], "kisi_adsiz"), ([], "kisi_adsiz"),
                                        (KART * 2, "kisi_cok")])
def test_okunamayan_kisi_karti(depo, bayi, kart, metin):  # noqa: F811
    gelir(depo, "contacts", kart, "wamid.KISI4"); isle(depo)
    assert gidenler(depo)[-1]["govde"] == HEDEF[metin] and not gidenler(depo, "PATRON")


def test_taslakta_gelen_kisi_karti_albumden_secilen_evde_kalir(depo, bayi, gonderici, hizli_motor):  # noqa: F811
    assert depo.mesaj_kaydet(mesaj("2+1 istiyorum", talep("yeni_talep", "2+1", oda_programi="2+1"), bayi=BAYI)) and isle(depo)["eylem"] == "sor"
    gelir(depo, "contacts", KART, "wamid.KISI5"); isle(depo)
    assert gidenler(depo)[-1]["govde"] == HEDEF["kisi_plan_yok"]
    yaz(depo, "/evler", ALBUM); gonderici()
    assert album_cevabi(depo, "PA04", "wamid.ALBUM6")["eylem"] == "is_emri"
    assert tek(depo, "SELECT is_emri FROM revizyonlar")["is_emri"]["talep"]["musteri_adi"] == "Ayşe Örnek" and "musteri_karti" not in durum(depo)


@pytest.mark.parametrize("okuma,ne_zaman", [("BASIT", "once"), ("CELIK", "once"), ("BASIT", "teyitte"), ("CELIK", "teyitte"), ("BASIT", "plandan_sonra")])
def test_kisi_karti_cizimden_gelen_planda(depo, bayi, wa, tmp_path, hizli_motor, hizli_genel, okuma, ne_zaman):  # noqa: F811
    s = {**GA.ayar(tmp_path, getattr(GA, okuma)), "mesaj_katmani": True}

    def kart():
        assert gelir(depo, "contacts", KART, "wamid.KISI6") == "sahiplenildi" and isle(depo, s)["kisi"] == "kaydedildi"
        assert gidenler(depo)[-1]["govde"] == HEDEF["kisi_plan_var" if ne_zaman == "plandan_sonra" else "kisi_plan_yok"]
    if ne_zaman == "once":
        kart()
    GA.cizim_gonder(depo, tmp_path); isle(depo, s)
    if ne_zaman == "teyitte":
        kart()
    assert depo.mesaj_kaydet(GA.buton(f"c:{durum(depo)['cizim_okuma']['iz']}:d"))
    assert isle(depo, s)["eylem"] == "is_emri"
    if ne_zaman == "plandan_sonra":
        kart()
        yeni = json.loads(json.dumps(GA.BASIT))
        next(p for p in yeni["pencereler"] if p["oda"] == "MUTFAK")["olcu"] = "120x180"
        GA.ayar(tmp_path, GA.BASIT, {"niyet": "duzeltme", "degisenler": ["mutfak penceresi"], "okuma": yeni})
        assert depo.mesaj_kaydet(mesaj("mutfak penceresi 120x180 olsun", talep("revizyon", "mutfak penceresi 120x180"), bayi=GA.BAYI_KART)) and isle(depo, s)["eylem"] == "is_emri"
    ie = tek(depo, "SELECT is_emri FROM revizyonlar ORDER BY id DESC LIMIT 1")["is_emri"]
    assert ie["talep"]["musteri_adi"] == "Ayşe Örnek" and "musteri_karti" not in durum(depo)


def test_eski_kisi_karti_yeni_talebe_yazilmaz():
    d = {"musteri_karti": {"ad": "Ayşe Örnek", "zaman": 1000}}
    from beyin.sema import Musteri, Talep
    t = Talep.model_validate({"niyet": "yeni_talep", "ozet": "x", "guven": "yuksek"})
    assert KS.talebe_yaz(t, d, simdi=1000 + KS.GECERLI_SN + 1).musteri is None and d == {}
    d = {"musteri_karti": {"ad": "Ayşe Örnek", "zaman": 1000}}
    assert KS.talebe_yaz(t, d, simdi=1100).musteri.ad == "Ayşe Örnek"
    baska = t.model_copy(update={"musteri": Musteri(ad="Mehmet Deneme")})
    assert KS.talebe_yaz(baska, d, simdi=1100) is baska and d == {}                 # bayi başka ad yazdı: kart düşer
