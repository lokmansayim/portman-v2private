"""İE-53 · hazır evler albümü (`kanal/album.py`, `kanal/formlar/album.json`, `kanal/formlar/album/*.jpg`) ve resimli talep formları.

Ölçü: havuzdaki her tek kat prefabrik ev albümde tam bir kez vardır; yazısı ve resmi evin kaydından ve bugünkü çiziminden gelir; form Meta'nın
yazılı sınırlarındadır; resimli talep formları bugünkü formlardan yalnız görünüşte ayrılır. Ağ, Meta ve WhatsApp yok (yerel sahte Graph)."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
for _y in (KOK, KOK / "kanal", KOK / "testler", KOK / "vps"):
    if str(_y) not in sys.path:
        sys.path.insert(0, str(_y))
import album as AL                                                           # noqa: E402
import menu_kur as MK                                                        # noqa: E402
import talep_formu as TF                                                     # noqa: E402
from test_flow_taslak import SahteGraph, _yazma_istekleri, etc, kos          # noqa: E402, F401  (etc: fixture)


@pytest.fixture(scope="module")
def form() -> dict:
    return TF.tanim("album")


def _listeler(form: dict) -> dict[str, list[dict]]:
    return {e["id"]: [c for c in e["layout"]["children"] if c["type"] == "NavigationList"] for e in form["screens"]}


# ───────────────────────── albüm ─────────────────────────
def test_her_ev_albumde_bir_kez_ve_kaydindaki_yazisiyla(form):
    evler = AL.evler()
    satirlar = [s for ad, ls in _listeler(form).items() if ad.startswith("EVLER_") for n in ls for s in n["list-items"]]
    assert sorted(s["id"] for s in satirlar) == sorted(evler) and len(evler) == 74
    for s in satirlar:
        ev, yuk = evler[s["id"]], s["on-click-action"]["payload"]
        assert s["main-content"]["title"] == f"{ev['gosterim']} · {AL._sayi(ev['katalog_m2'])} m²" and yuk["kod"] == ev["kod"]
        assert yuk["ad"].endswith(ev["oda_programi"]) and yuk["olcu"] == s["main-content"]["metadata"]
        assert base64.b64decode(s["start"]["image"]) == (AL.KARELER / f"{ev['kod']}.jpg").read_bytes()
        assert base64.b64decode(yuk["resim"]) == (AL.RESIMLER / f"{ev['kod']}.jpg").read_bytes()     # son ekranda büyük resim
    assert AL.evler()["PA58"]["ozet"]["dis_olcu_cm"] and AL.alt_satir(evler["PA58"]) == "763 × 710 cm · veranda 11,1 m²"      # eskizdeki satır
    assert {f.stem for f in AL.RESIMLER.glob("*.jpg")} == set(evler)


def test_gruplar_onaylanan_eskizdeki_gibi(form):
    [liste] = _listeler(form)["ALBUM"]
    assert [(s["main-content"]["title"], s["main-content"]["metadata"]) for s in liste["list-items"]] == [
        ("1+1", "6 ev · 37–46 m²"), ("2+1 · küçük", "17 ev · 49–66 m²"), ("2+1 · büyük", "28 ev · 67–102 m²"), ("3+1", "14 ev · 66–91 m²"),
        ("3+1 ve 4+1 · büyük", "9 ev · 92–143 m²")]


def test_meta_sinirlari(form):
    """Meta › Flows › Components › NavigationList ve Image (Flow JSON 6.2+)."""
    from PIL import Image
    kimlikler = [e["id"] for e in form["screens"]]
    assert float(form["version"]) >= 6.2 and len(json.dumps(form, ensure_ascii=False).encode()) < 10 * 1024 * 1024
    for e in form["screens"]:
        cocuk = e["layout"]["children"]; ls = [c for c in cocuk if c["type"] == "NavigationList"]
        assert len(e["title"]) <= 30 and len(ls) <= 2 and (not ls or (len(ls) == len(cocuk) and not e.get("terminal")))
        for n in ls:
            assert 1 <= len(n["list-items"]) <= 20 and len(n.get("label") or "") <= 80 and len({s["id"] for s in n["list-items"]}) == len(n["list-items"])
            for s in n["list-items"]:
                assert len(s["main-content"]["title"]) <= 30 and len(s["main-content"]["metadata"]) <= 80 and "end" not in s and s["start"]["alt-text"]
                assert s["on-click-action"]["next"]["name"] in kimlikler
                veri = base64.b64decode(s["start"]["image"], validate=True)
                assert len(veri) <= 100 * 1024 and Image.open(io.BytesIO(veri)).size == (300, 300)      # kare: Meta kırpmaz
    son = form["screens"][-1]
    assert son["terminal"] and son["layout"]["children"][-1]["on-click-action"] == {"name": "complete", "payload": {"kod": "${data.kod}"}}
    for ls in _listeler(form).values():                                      # son ekrana geçen yük ekranın veri tanımıyla aynı
        for s in (s for n in ls for s in n["list-items"] if s["on-click-action"]["next"]["name"] == "EV"):
            assert set(s["on-click-action"]["payload"]) == set(son["data"])


def test_resimler_bugunku_cizimle_ayni():
    """Havuzdaki evin planı değişirse albümdeki resmi de yeniden çizilmelidir: `python -m araclar.album_resimleri <KOD>`."""
    import numpy as np
    from PIL import Image
    from araclar import album_resimleri as AR
    for kod in ("PA45", "PA54", "PA59", "PA13", "PA58"):                     # talep formundaki dört ev ve eskizdeki ev
        yeni = np.asarray(AR.ev_resmi(AL.evler()[kod]).convert("L"), dtype=np.int16)
        eski = np.asarray(Image.open(AL.RESIMLER / f"{kod}.jpg").convert("L"), dtype=np.int16)
        assert (abs(yeni - eski) > 60).mean() < 0.004, kod


def test_satir_resmi_kare_ve_planin_butunu():
    """Meta satırdaki 4:3 resmi kareye kırptı, planın iki yanı kesildi (taslak önizlemesi, 26 Aralık 2026). Satırın resmi onaylanan resmin
    bütününü gösteren kare hâlidir; dört yanında boş zemin vardır, yani hiçbir çizgi kenara dayanmaz."""
    import numpy as np
    from PIL import Image
    from araclar import album_resimleri as AR
    kaynak = {**{k: AL.RESIMLER / f"{k}.jpg" for k in AL.evler()}, **{ad: TF.FORMLAR / "secenek" / f"{ad}.jpg" for ad in AR.KARE_SECENEK}}
    assert {y.stem for y in AL.KARELER.glob("*.jpg")} == set(kaynak)
    for ad, yol in kaynak.items():
        im = Image.open(AL.KARELER / f"{ad}.jpg")
        eski, yeni = (np.asarray(x.convert("L"), dtype=np.int16) for x in (im, AR.kare(Image.open(yol))))
        assert im.size == (300, 300) and (abs(yeni - eski) > 60).mean() < 0.004, ad
        kenar = np.concatenate([eski[:3].ravel(), eski[-3:].ravel(), eski[:, :3].ravel(), eski[:, -3:].ravel()])
        assert kenar.min() > 200, ad
    kutu = next(c for e in TF.tanim("prefabrik_resimli")["screens"] for c in e["layout"]["children"] if c.get("name") == "oda")
    celik = next(c for e in TF.tanim("celik_resimli")["screens"] for c in e["layout"]["children"] if c.get("name") == "oda")
    assert [o["image"] for o in kutu["data-source"]] == [o["image"] for o in celik["data-source"]]
    assert all(Image.open(io.BytesIO(base64.b64decode(o["image"]))).size == (300, 300) for o in kutu["data-source"])


def test_eksik_resim_ve_grupsuz_ev_albumu_durdurur(tmp_path, monkeypatch):
    monkeypatch.setattr(AL, "RESIMLER", tmp_path)
    with pytest.raises(AL.AlbumHatasi, match="resmi yok"):
        AL.tanim()
    evler = AL.evler()
    monkeypatch.setattr(AL, "evler", lambda: {**evler, "PA99": {**evler["PA58"], "kod": "PA99", "gosterim": "PA-99", "oda_programi": "5+1"}})
    with pytest.raises(AL.AlbumHatasi, match="PA-99"):
        AL.gruplar()


def test_albumun_cevabi():
    oz = TF.cevap_ozeti(json.dumps({"flow_token": "al:abc", "kod": "PA58"}))
    assert oz["tur"] == "album" and oz["alanlar"] == {"kod": "PA58"} and TF.metin(oz) == "PA-58 · 60 m² · 2+1"
    assert TF.cevap_ozeti(json.dumps({"flow_token": "al:abc", "kod": "PA999"}))["alanlar"] == {}


# ───────────────────────── resimli talep formları ─────────────────────────
# Lokman'ın sonuç resminde onayladığı sekiz yeni resim (D-281, 25 Aralık 2026 13:48:12 UTC); sha256, ilk 16 hane
ONAYLI_TALEP = {"celik_dis_80": "086534384a3e54a0", "celik_dis_140": "a45e25e702dfab61", "celik_ic_alcipan": "f2427abc550d7171",
                "celik_ic_osb": "1f8de590888afd79", "kat_1": "a624c8376010f3fa", "kat_2": "9eefd17e138383a1", "oda_1_0": "3b6234496619c19e",
                "oda_5_1": "78d88395843e187c"}


def test_talep_formu_resimleri_onaylanan_resimler():
    yol = TF.FORMLAR / "secenek"
    assert {ad: hashlib.sha256((yol / f"{ad}.jpg").read_bytes()).hexdigest()[:16] for ad in ONAYLI_TALEP} == ONAYLI_TALEP


@pytest.mark.parametrize("resimli,kaynak,degisen", [
    ("prefabrik_resimli", "prefabrik", {"kat", "oda", "kaplama", "cati_rengi", "yukseklik", "dis_duvar", "ic_duvar", "tavan", "pencere_rengi", "ek"}),
    ("celik_resimli", "celik2", {"kat", "oda", "kaplama", "cati_rengi", "pencere_rengi", "dis_duvar", "ic_duvar", "ek"})])
def test_talep_formu_yalniz_gorunuste_degisir(resimli, kaynak, degisen):
    """Resimli form kaynağından yalnız görünüşte ve kalkan "Önceliğiniz" sorusunda ayrılır (D-286; Lokman, 27 Aralık 2026 05:28:46 UTC:
    "bu formu komple kaldıracaktın"). Soru hem ekrandan hem gönderilen cevaptan çıkar."""
    r, s = TF.tanim(resimli), TF.tanim(kaynak)
    ilk = s["screens"][0]["layout"]
    assert [c["name"] for c in ilk["children"] if c.get("name") == "oncelik"] == ["oncelik"] and "oncelik" not in json.dumps(r)
    ilk["children"] = [c for c in ilk["children"] if c.get("name") != "oncelik"]
    gonder = s["screens"][1]["layout"]["children"][-1]["on-click-action"]["payload"]
    assert gonder.pop("oncelik") == "${screen.%s.form.oncelik}" % s["screens"][0]["id"]
    assert r["version"] == s["version"] and [e["id"] for e in r["screens"]] == [e["id"] for e in s["screens"]]
    fark = set()
    for a, b in zip(r["screens"], s["screens"]):
        assert {k: v for k, v in a.items() if k != "layout"} == {k: v for k, v in b.items() if k != "layout"}
        for x, y in zip(a["layout"]["children"], b["layout"]["children"], strict=True):
            if x == y:
                continue
            fark.add(y["name"])
            assert {k: v for k, v in x.items() if k not in ("type", "media-size", "data-source")} == {k: v for k, v in y.items() if k not in ("type", "media-size", "data-source")}
            assert [{k: v for k, v in o.items() if k not in ("image", "alt-text", "color")} for o in x["data-source"]] == y["data-source"]
            assert all(o.get("color") or (o["alt-text"] and len(base64.b64decode(o["image"])) <= TF.RESIM_EN_COK) for o in x["data-source"])
    assert fark == degisen and len(json.dumps(r)) < 10 * 1024 * 1024


def test_oda_programlarinda_onayli_evin_plani():
    """Lokman, 25 Aralık 2026 09:56:16 UTC: "1+1, 2+1, sembolmü koyacaksın yoksa gerçek çizimleri mi?" → havuzda evi olan programda gerçek plan."""
    kutu = next(c for e in TF.tanim("prefabrik_resimli")["screens"] for c in e["layout"]["children"] if c.get("name") == "oda")
    evler = AL.evler()
    for o in kutu["data-source"]:
        ev = next((k for k in evler if (AL.KARELER / f"{k}.jpg").read_bytes() == base64.b64decode(o["image"])), None)
        assert (evler[ev]["oda_programi"] if ev else None) == (o["id"] if any(e["oda_programi"] == o["id"] for e in evler.values()) else None), o["id"]


# ───────────────────────── Meta'ya kurma betikleri (sahte Graph) ─────────────────────────
def test_flow_taslak_albumu_once_bos_kurar_sonra_yukler(etc):  # noqa: F811
    g = SahteGraph()
    try:
        r = kos(etc, g, "--form", "album")
        assert r.returncode == 0, r.stdout + r.stderr
        kur, yukle = _yazma_istekleri(g)
        assert "flow_json" not in json.loads(kur["govde"]) and json.loads(kur["govde"])["name"] == "Portman Hazır Evler" and yukle["yol"].endswith("/assets")
        assert json.loads(yukle["govde"].split(b"application/json\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0]) == TF.tanim("album")
        for tur in ("prefabrik_resimli", "celik_resimli"):
            assert kos(etc, g, "--form", tur).returncode == 0
        assert [f["status"] for f in g.formlar.values()] == ["DRAFT"] * 3
    finally:
        g.kapat()


@pytest.fixture
def numara(monkeypatch):
    """Meta'daki numaranın sohbet ayarı; istekler burada birikir."""
    n = {"ayar": {}, "yazilan": []}

    def istek(yontem, yol, sorgu=None, govde=None, dosya=None):
        if yontem == "GET":
            return 200, {"conversational_automation": n["ayar"], "id": yol}, ""
        n["yazilan"].append((yol, govde)); n["ayar"] = {**govde, "enable_welcome_message": False}
        return 200, {"success": True}, ""
    monkeypatch.setattr(MK.FT, "istek", istek)
    monkeypatch.setattr(MK.FT, "degisken", lambda yol, ad: {"WA_ACCESS_TOKEN": "GIZLI" * 10, "WA_PHONE_NUMBER_ID": "123456"}.get(ad))
    return n


def test_menu_kur_once_bakar_sonra_yazar(numara, capsys):
    assert MK.main([]) == 0 and numara["yazilan"] == [] and "yalnız bakış" in capsys.readouterr().out
    assert MK.main(["--uygula"]) == 0
    [(yol, govde)] = numara["yazilan"]
    assert yol == "123456/conversational_automation" and govde == MK.metinler() and MK.sorunlar(govde) == []
    assert govde["prompts"] == ["Yeni ev planı istiyorum", "Hazır evleri görmek istiyorum", "Elimde çizim var", "Nasıl çalışır?"]
    assert MK.main(["--uygula"]) == 0 and len(numara["yazilan"]) == 1        # aynıysa yeniden yazmaz
    assert MK.main(["--kaldir"]) == 0 and numara["ayar"]["prompts"] == [] and "GIZLI" not in capsys.readouterr().out


def test_menu_kur_meta_sinirini_asan_metni_yazmaz():
    assert MK.sorunlar({"prompts": ["x"] * 5, "commands": []}) and MK.sorunlar({"prompts": ["x" * 81], "commands": []})
    assert MK.sorunlar({"prompts": [], "commands": [{"command_name": "planlarım", "command_description": "x"}]})
