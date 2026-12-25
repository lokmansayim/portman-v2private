"""İE-51 (D-279) · plan ve çatı seçimi kayan resim kartlarıyla. Gerçek Postgres, sahte Graph API; ağ, LLM ve gerçek Motor yok.

Ölçü (docs/is_emirleri/IE-51.md): ayar açıkken iki set tek "carousel" mesajı olur, düğmeyle ve yazıyla seçim bugünkü gibi çalışır; ayar
kapalıyken ya da kart kurulamazken giden satırlar bugünküdür. Kartların metni ve resmi `testler/kayan_kart/hedef.json`'dadır."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from conftest import AYAR, mesaj, sorgu, talep, tek
from sahte_meta import SahteMeta

import ayarlar as AY
import etkilesim as ET
import gonderici as G
import kalici
import meta_api as M
import worker as W
from test_celik_akisi import BAYI_KART, buton, hizli_genel, kabul  # noqa: F401  (hizli_genel: fixture)
from test_panel import DOGRU, Istemci, pn  # noqa: F401  (pn: fixture)

PNID = "106000000000001"
TABAN = "https://portman.ornek.invalid/kart"
KATMAN = {**AYAR, "mesaj_katmani": True}
KART = {**KATMAN, "kayan_kart": {"acik": True, "taban_url": TABAN}}
PA = ("PA04", "PA05", "PA06", "PA06K", "PA06C")
PA06 = talep(ozet="PA-06", katalog_kodu="PA-06", yapi_turu="prefabrik")


@pytest.fixture
def pf(depo, kanal_dizini):
    for kod in PA:
        depo.aday_yaz(kod, "gecerli", referans_model=kod, muhendis_kabulu={"kim": "test", "tarih": "2026-12-25", "not": ""})
    (kanal_dizini / "yayin" / "kart").mkdir(parents=True)                     # sunucuda vps/nginx_uygula.sh açar


def isle(depo, g: dict, ayar: dict) -> dict:
    assert depo.mesaj_kaydet(g)
    r = kalici.bir_is(depo, ayar, "test-isleyici")
    assert kalici.bir_is(depo, ayar, "test-isleyici") is None
    return r


def giden(depo, g: dict) -> list[dict]:
    return [x["satir"] for x in sorgu(depo, "SELECT satir FROM giden WHERE mesaj_id = %s ORDER BY sira", g["id"])]


def plan_seti(depo, ayar: dict) -> tuple[dict, list[dict]]:
    """"85 m² 2+1 prefabrik" → öncelik sorusu → "fark etmez" → üç planlı set."""
    isle(depo, mesaj("85 m² 2+1 prefabrik", talep(ozet="85 m² 2+1", alan_m2=85, oda_programi="2+1", yapi_turu="prefabrik"), bayi=BAYI_KART), ayar)
    g = mesaj("fark etmez", talep(ozet="fark etmez"), bayi=BAYI_KART)
    r = isle(depo, g, ayar)
    assert r["eylem"] == "secenek", r
    return tek(depo, "SELECT id, adaylar FROM secenek_setleri WHERE durum = 'acik'"), giden(depo, g)


def cati_seti(depo, wa, ayar: dict, metin: str = "PA-06 olsun", t: dict | None = None) -> tuple[dict, list[dict], dict]:
    isle(depo, mesaj(metin, t or PA06, bayi=BAYI_KART), ayar)
    kalici.gonder(depo, wa)
    rev = tek(depo, "SELECT * FROM revizyonlar ORDER BY id DESC LIMIT 1")
    time.sleep(1.1)                                                           # İş Emri numarası saniyeye bağlı
    g = buton(f"o:{rev['is_emri_no']}:1")
    assert isle(depo, g, ayar)["eylem"] == "secenek"
    return tek(depo, "SELECT id, adaylar FROM secenek_setleri WHERE durum = 'acik'"), giden(depo, g), rev


def bugunku(satirlar: list[dict]) -> None:
    assert satirlar[0]["interactive"]["type"] == "button" and satirlar[0]["file"].endswith("secenekler.png"), satirlar[0]


# ───────────────────────── kartlar ─────────────────────────
def test_plan_kartlari_metaya_gider_ve_kart_dugmesi_secer(depo, pf, hizli_motor, kanal_dizini):
    st, [s] = plan_seti(depo, KART)
    assert s["interactive"]["type"] == "carousel" and s["body"] == s["interactive"]["body"]["text"] and not s.get("file")
    assert ET.mesaj_kimlikleri(s) == {f"s:{st['id']}:{k}" for k in ("PA06", "PA05", "PA04")}
    meta = SahteMeta(); istemci = M.GraphIstemci(M.MetaAyar(phone_number_id=PNID, access_token="t" * 40, app_secret="s" * 20, verify_token="v"), http=meta)
    ayar = {**KART, "enabled": True, "dry_run": False}
    G.tur(depo, G.GonderenMeta(depo, istemci, W.KANAL, ayar_oku=lambda: ayar), istemci, W.KANAL, ayar)
    y = meta.gidenler()[-1]
    assert meta.tipler()[-1] == "interactive/carousel" and "media" not in meta.tipler()       # resim yüklenmez, adresinden alınır
    assert set(y["interactive"]) == {"type", "body", "action"} and [k["card_index"] for k in y["interactive"]["action"]["cards"]] == [0, 1, 2]
    for k in y["interactive"]["action"]["cards"]:
        ad = k["header"]["image"]["link"].removeprefix(TABAN + "/")
        assert (kanal_dizini / "yayin" / "kart" / ad).read_bytes().startswith(b"\x89PNG")
    assert len(list((kanal_dizini / "projects" / f"SECENEK-{st['id']}" / "r01").glob("kart_*.png"))) == 3          # iş kaydında kopyası var
    dis = tek(depo, "SELECT dis_id FROM giden WHERE kind = 'interactive' ORDER BY olusturuldu DESC, sira DESC LIMIT 1")["dis_id"]
    r = isle(depo, buton(f"s:{st['id']}:PA05", context_id=dis), KART)                       # kimlik o mesajın kartlarında aranır
    assert r["eylem"] == "is_emri" and tek(depo, "SELECT is_emri FROM revizyonlar")["is_emri"]["talep"]["kaynak"] == "PA05", r


def test_panelde_kart_yazilari_gorunur(depo, pf, pn):
    """Panelde yalnız ana metin değil, bayiye giden her kartın kodu ve m²'si de okunur."""
    plan_seti(depo, KART)
    numara = tek(depo, "SELECT alici FROM giden WHERE kind = 'interactive' ORDER BY olusturuldu DESC LIMIT 1")["alici"]
    c = Istemci(pn); c.giris(DOGRU)
    kod, h, _ = c.git("GET", f"/panel/konusma/{numara}"); h = h.decode()
    assert kod == 200 and "[kart 1] PA-06 · 87 m² · 2+1 · Kapalı 72,6 m² · Veranda 14,4 m²" in h and "[kart 3] PA-04 · " in h
    assert h.count("[kart ") == 3


def test_plan_kartlarindan_yaziyla_secim(depo, pf, hizli_motor):
    plan_seti(depo, KART)
    r = isle(depo, mesaj("PA-04 olsun", talep(ozet="PA-04", katalog_kodu="PA-04"), bayi=BAYI_KART), KART)
    assert r["eylem"] == "is_emri" and tek(depo, "SELECT is_emri FROM revizyonlar")["is_emri"]["talep"]["kaynak"] == "PA04", r


def test_cati_kartlari_ve_secim(depo, wa, pf, hizli_motor):
    st, [s], rev = cati_seti(depo, wa, KART)
    assert s["interactive"]["type"] == "carousel"
    assert s["body"] == ("Planınız onaylandı (r01). Şimdi çatıyı seçin. Bu eve 3 çatı uygulanır. Plan aynı kalır; yalnız çatı değişir. "
                         "Resimleri yana kaydırın.")
    assert tek(depo, "SELECT durum FROM revizyonlar WHERE id = %s", rev["id"])["durum"] == "onay_bekliyor"         # M-08: onay henüz kaydedilmez
    r = isle(depo, buton(f"s:{st['id']}:PA06K"), KART)
    assert r["eylem"] == "is_emri" and tek(depo, "SELECT is_emri FROM revizyonlar ORDER BY rev DESC LIMIT 1")["is_emri"]["cati"]["tip"] == "kirma", r


def test_celik_cati_kartlari(depo, wa, pf, hizli_genel):
    kabul(depo)
    st, [s], _ = cati_seti(depo, wa, KART, "Ç8801 olsun", talep(ozet="Ç8801", katalog_kodu="Ç8801", yapi_turu="celik"))
    assert [k["body"]["text"].split("\n")[0] for k in s["interactive"]["action"]["cards"]] == ["*Ç8801 · katalog çatısı*", "*Ç8801-K · çatı K*", "*Ç8801-L · çatı L*"]


def test_on_not_kartli_mesajin_basina_yazilir(depo, pf):
    _, [s] = plan_seti(depo, KART)
    cikti = {"satirlar": [{**s, "to": "900000000101"}]}
    kalici._on_not(cikti, {"sender": "900000000101", "id": "wamid.X"}, "Önceki işiniz kapandı.")
    [y] = cikti["satirlar"]
    assert y["body"] == y["interactive"]["body"]["text"] and y["body"].startswith("Önceki işiniz kapandı.\n\n85 m² civarı")
    assert M.etkilesim_yuku(y, None)["type"] == "carousel"


# ───────────────────────── ayar kapalı ya da kart kurulamıyor: bugünkü mesaj ─────────────────────────
@pytest.mark.parametrize("ayar", [KATMAN, {**KATMAN, "kayan_kart": {"acik": False, "taban_url": TABAN}}, {**KATMAN, "kayan_kart": True},
                                  {**KATMAN, "kayan_kart": {"acik": True, "taban_url": None}}])
def test_ayar_kapaliyken_ya_da_adres_yokken_bugunku_mesaj(depo, pf, kanal_dizini, ayar):
    _, satirlar = plan_seti(depo, ayar)
    bugunku(satirlar)
    assert satirlar[0]["body"].startswith("85 m² civarı 2+1 için 3 plan var.\n\n1. PA-06 · 87 m²")
    assert not list((kanal_dizini / "yayin" / "kart").iterdir())


def test_yayin_dizini_yoksa_ya_da_cizim_duserse_bugunku_mesaj(depo, pf, kanal_dizini, monkeypatch):
    import kartlar as KR
    def dus(*a, **k):
        raise RuntimeError("çizim düştü")
    monkeypatch.setattr(KR, "kart_resmi", dus)
    _, satirlar = plan_seti(depo, KART)
    bugunku(satirlar)
    monkeypatch.undo()
    monkeypatch.setattr(W, "KANAL", kanal_dizini)
    (kanal_dizini / "yayin" / "kart").rmdir()
    from types import SimpleNamespace as N
    st = tek(depo, "SELECT id, adaylar FROM secenek_setleri WHERE durum = 'acik'")
    assert W.kart_satirlari({"id": "wamid.Y", "sender": "900000000101"}, {**st, "tur": "alan"}, N(), satirlar[0]["body"], None, KART) is None


def test_tek_secenekte_kart_yok(depo, wa, pf, monkeypatch):
    import kartlar as KR
    with pytest.raises(KR.KartYok):
        KR.etkilesim("", {"id": "ss_1", "tur": "alan", "adaylar": [{"kod": "PA06"}]}, None, KART["kayan_kart"], Path("."), Path("."))


# ───────────────────────── Meta'nın sınırları ─────────────────────────
def kart(n: int, **k) -> dict:
    return {"card_index": n, "type": "cta_url", "header": {"type": "image", "image": {"link": k.get("link", f"{TABAN}/{'A' * 22}.png")}},
            "body": {"text": k.get("metin", "*PA-06*")},
            "action": {"buttons": k.get("dugmeler", [{"type": "quick_reply", "quick_reply": {"id": k.get("kimlik", f"s:x:{n}"), "title": k.get("baslik", "Seç")}}])}}


def satir(kartlar: list, govde: str = "Seçin", **k) -> dict:
    return {"id": "o1", "kind": "interactive", "body": govde, "interactive": {"type": "carousel", "body": {"text": govde}, "action": {"cards": kartlar}, **k}}


def test_kart_sinirinda_gider():
    y = M.etkilesim_yuku(satir([kart(9 - n, metin="a" * 157 + "\n\n" + "b", kimlik=f"s:x:{n}", baslik="b" * 20) for n in range(10)], "g" * 1024), None)
    assert [k["card_index"] for k in y["action"]["cards"]] == list(range(10)) and "footer" not in y and "header" not in y


@pytest.mark.parametrize("bozuk", [
    satir([kart(0)]), satir([kart(n) for n in range(11)]), satir([kart(0), kart(1)], "g" * 1025), satir([kart(0), kart(1)], footer={"text": "x"}),
    satir([kart(0), kart(1)], header={"type": "text", "text": "x"}), satir([kart(0), kart(1, link="http://portman.ornek.invalid/a.png")]),
    satir([kart(0), kart(1, metin="")]), satir([kart(0), kart(1, metin="a" * 161)]), satir([kart(0), kart(1, metin="a\nb\nc\nd")]),
    satir([kart(0), kart(1, baslik="b" * 21)]), satir([kart(0), kart(1, kimlik="s:x:0")]), satir([kart(0), kart(1, kimlik="k" * 257)]),
    satir([kart(0), kart(1, dugmeler=[])]), satir([kart(0), {}]), satir([kart(0), None])])
def test_sinir_disi_kart_gonderilmez(bozuk):
    with pytest.raises(M.EtkilesimGecersiz):
        M.etkilesim_yuku(bozuk, None)


@pytest.mark.parametrize("tur", ["button_reply", "quick_reply", "carousel_reply"])
def test_kart_cevabi_bicimi_ne_olursa_okunur(tur):
    """Meta kart düğmesinin cevap biçimini belgelemiyor: alan `type`'ın adını taşıdığı sürece kimlik ve başlık okunur."""
    m = {"type": "interactive", "interactive": {"type": tur, tur: {"id": "s:ss_1:PA06", "title": "Seç: PA-06"}}}
    assert M.cevap_kimligi(m) == ("s:ss_1:PA06", tur) and M.gelen_metin(m) == "Seç: PA-06"


def test_form_cevabi_kimliksiz_kalir():
    m = {"type": "interactive", "interactive": {"type": "nfm_reply", "nfm_reply": {"name": "flow", "body": "Sent", "response_json": "{}"}}}
    assert M.cevap_kimligi(m) == (None, None) and M.gelen_metin(m) == "" and M.form_cevabi(m) == "{}"


# ───────────────────────── ayar ─────────────────────────
def test_ayar_kapali_baslar_ve_ajana_gecer(tmp_path):
    import importlib.util
    from conftest import KOK
    assert AY.VARSAYILAN["kayan_kart"] == {"acik": False, "taban_url": None} == AY.oku(tmp_path)["kayan_kart"]
    assert AY.main(["--veri", str(tmp_path), "yaz", "kayan_kart", "true"]) == 1                                # yalnız {"acik": …} biçimi
    assert AY.main(["--veri", str(tmp_path), "yaz", "kayan_kart", f'{{"acik": true, "taban_url": "{TABAN}"}}']) == 0
    spec = importlib.util.spec_from_file_location("ajan_ie51", KOK / "vps" / "agent.py"); ajan = importlib.util.module_from_spec(spec); spec.loader.exec_module(ajan)
    assert ajan.isleme_ayari(AY.oku(tmp_path))["kayan_kart"] == {"acik": True, "taban_url": TABAN}
