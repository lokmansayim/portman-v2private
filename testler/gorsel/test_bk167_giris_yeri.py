"""BK-167 (D-283): çizim okumada giriş, çizimdeki yerine en yakın panoya oturur; uzakta kalırsa bayiye yazılır. LLM yok, kayıtlı okumalarla:
4 × 5 m kroki (iki okunuşu) ve 54 m² el çizimi, Opus 5.6 denemesi 25 Aralık 2026; 76 m² okuması BK-72."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from beyin import gorsel_okuma as g
from motor import geometry as G

VERI = Path(__file__).parent / "veri"


def _okuma(ad: str) -> dict:
    return json.loads((VERI / f"{ad}_okuma.json").read_text(encoding="utf-8"))


def _is_emri(okuma: dict) -> tuple[dict, list[str]]:
    den = g.denetle({**okuma, "emin_olunamayanlar": []})
    assert den["cevrim"] is not None, den["sorular"]
    return den["cevrim"]["is_emri"], den["notlar"]


def _yerler(ie: dict) -> dict:
    return {(k["tur"], k["olcu"], k["mahal"] or k["arasi"]): round(c, 2) for k, c, _ in g._aciklik_merkezleri(G.kur(copy.deepcopy(ie)))}


def _giris(ie: dict) -> float:
    return next(c for (tur, olcu, _), c in _yerler(ie).items() if tur == "dis_kapi" or olcu.endswith("x200"))


def _kroki(genislik: float | None, konum: float | None) -> dict:
    o = _okuma("DONGU2_kroki_4x5")
    for k in o["kapilar"]:
        if k["arasinda"][0] == "DIŞ":
            k["genislik_cm"], k["konum_cm"] = genislik, konum
    return o


def test_kroki_girisi_ortada():
    """Lokman'a gösterilen eskiz (26 Aralık 2026): krokide girişin ortası 250; önce 193,25, şimdi 256. Ekler yarım aksta (D-121)."""
    ie, notlar = _is_emri(_okuma("DONGU2_kroki_4x5"))
    plan = G.kur(copy.deepcopy(ie))
    on = next(d for d in plan.duvarlar if any(p.acilim and p.acilim.olcu == "300x200" for p in d.panolar))
    assert [round(p.boy, 2) for p in on.panolar] == [62.75, 376.5, 50.75]
    assert _giris(ie) == 256.0
    assert G.makas_aksi_denetimi(plan, ie["cati"]["makas_ekseni"]) == []
    assert not any("girişi çizimdeki yerinden" in n for n in notlar)
    assert not any(k.startswith("_") for a in ie["acikliklar"] for k in a)


def test_kanat_ayri_kapi_okunursa_giris_yine_tek_dograma():
    """Aynı krokinin öteki okunuşu: 300/200 pencere (250) ve onun sürgülü kanadı kapı diye (370). İki okumadan aynı plan çıkar; ikinci
    kapı çizilmez, "ayrıca kapı olacak mı" sorusu gitmez."""
    den = g.denetle(_okuma("BK167_kroki_4x5_kanat"))
    assert den["sorular"] == []
    ie = den["cevrim"]["is_emri"]
    assert not any(a["tur"] == "dis_kapi" for a in ie["acikliklar"]) and _giris(ie) == 256.0
    oteki, _ = _is_emri(_okuma("DONGU2_kroki_4x5"))
    ayir = lambda x: next({k: v for k, v in a.items() if k != "mahal"} for a in x["acikliklar"] if a["olcu"] == "300x200")
    assert ayir(ie) == ayir(oteki) and ie["yapi"] == oteki["yapi"]


@pytest.mark.parametrize("degisiklik", [{"konum_cm": 460.0}, {"kenar": "sag"}, {"genislik_cm": 90.0}])
def test_pencerenin_disindaki_kapi_ayri_kalir(degisiklik):
    o = g.CizimOkumasi.model_validate(_okuma("BK167_kroki_4x5_kanat"))
    k, p = next(k for k in o.kapilar if k.arasinda[0] == "DIŞ"), next(p for p in o.pencereler if p.olcu == "300x200")
    assert g._girisin_dogramasi(k, p, o)
    assert not g._girisin_dogramasi(k.model_copy(update=degisiklik), p, o)
    assert not g._girisin_dogramasi(k, p.model_copy(update={"olcu": "300x120"}), o)      # yere inmeyen pencere giriş olmaz


def test_54m2_veranda_kapisi_onayli_plandaki_panoda():
    """Onaylı r12: ayakkabılığın veranda duvarı 62,75 + 125,5, kapı dış köşenin yanındaki 125,5'likte (duvarın ucundan 62,75). Okunan yer 98,5."""
    ie, notlar = _is_emri(_okuma("BK167_54m2"))
    assert ie["yapi"]["dizilim"]["dis_pano_dayanagi"] == [{"y": 763.0, "aralik_cm": [700.25, 888.5], "duvar_cm": 193.25}]
    assert _giris(ie) == 72.75
    assert not any("girişi çizimdeki yerinden" in n for n in notlar)
    onayli = json.loads((Path(__file__).resolve().parents[2] / "araclar/paket/girdi/TK14_r12_rehber.json").read_text(encoding="utf-8"))
    d = onayli["yapi"]["dizilim"]["dis_pano_dayanagi"][0]
    assert d["x"] - d["aralik_cm"][0] == 62.75 == 763.0 - 700.25


def test_76m2_kapinin_okunan_yeri_veranda_kadar_kaymaz():
    """BK-72'nin 76 m² okuması: gövde veranda kadar (2 m) büyüyünce yandaki açıklıkların okunan yeri 2 m kayıyordu (63; gerçek 263). Kapı
    onaylı yerinde kalır (r05 253,5), bayiye not gitmez."""
    ilk, ikinci = (json.loads((VERI / "BK72_TK08_uc_okuma.json").read_text(encoding="utf-8"))[k] for k in ("ilk", "ikinci"))
    kan = g.kanonik(ikinci)
    kapi = next(k for k in kan["kapilar"] if k["dis"])
    assert round(kan["H"] - kapi["konum"], 1) == 263.1
    ie, notlar = _is_emri(ikinci)
    assert _giris(ie) == 252.25 and not any("girişi çizimdeki yerinden" in n for n in notlar)


def test_arka_veranda_okunan_yeri_kaydirir():
    """Aynı okuma önü arkasına çevrilmiş: veranda arkada, köken veranda kadar kayar; açıklıkların yeri de kayar."""
    o = json.loads((VERI / "BK72_TK08_uc_okuma.json").read_text(encoding="utf-8"))["ikinci"]
    H, ters = o["dis_olcu"]["dusey_cm"], {"ust": "alt", "alt": "ust"}
    for x in o["odalar"]:
        x["dikdortgenler"] = [[a, H - d, c, H - b] for a, b, c, d in x["dikdortgenler"]]
    for x in o["kapilar"] + o["pencereler"]:
        if x.get("konum_cm") is not None and x["kenar"] in ("sol", "sag"):
            x["konum_cm"] = H - x["konum_cm"]
    for x in o["kapilar"] + o["pencereler"] + o["verandalar"]:
        x["kenar"] = ters.get(x["kenar"], x["kenar"])
    o["zincirler"] = []
    duz = g.kanonik(json.loads((VERI / "BK72_TK08_uc_okuma.json").read_text(encoding="utf-8"))["ikinci"])
    kan = g.kanonik({**o, "giris_kenari": "alt"})
    assert round(kan["H"], 2) == round(duz["H"], 2) == 950.06
    yer = lambda k_: next(k["konum"] for k in k_["kapilar"] if k["dis"])
    assert round(yer(kan), 1) == round(duz["H"] - yer(duz), 1)


@pytest.mark.parametrize("genislik, okunan, cizilen", [(300, 190, 193.25), (300, 230, 256.0), (200, 110, 130.5), (200, 300, 318.75),
                                                       (None, 60, 67.75), (None, 250, 256.0), (None, 400, 381.5), (None, 450, 438.25)])
def test_giris_en_yakin_panoda(genislik, okunan, cizilen):
    ie, notlar = _is_emri(_kroki(genislik, okunan))
    assert _giris(ie) == cizilen and abs(cizilen - okunan) <= g.GIRIS_YERI_CM
    assert not any("girişi çizimdeki yerinden" in n for n in notlar)


def test_yeri_okunmayan_giris_bugunku_gibi():
    ie, _ = _is_emri(_kroki(300, None))
    assert _giris(ie) == 193.25 and "dis_pano_dayanagi" not in ie["yapi"]["dizilim"]
    assert ie == _is_emri(_kroki(300, 190))[0]                    # esiğin içindeki okunan yer de planı değiştirmez


def test_uzakta_kalan_giris_bayiye_yazilir():
    ie, notlar = _is_emri(_kroki(300, 350))
    assert _giris(ie) == 256.0
    assert "girişi çizimdeki yerinden 94 cm sola koydum; daha yakınında boş pano yok" in notlar
    assert "Girişi çizimdeki yerinden 94 cm sola çizdim. Daha yakınında boş pano yok." in g.bayi_notlari(notlar)


@pytest.mark.parametrize("okunan, pencere, kapi, uzakta", [
    (60, None, 67.75, False), (130, None, 193.25, True), (250, None, 193.25, True), (330, None, 438.25, True), (440, None, 438.25, False),
    (330, 420, 193.25, True), (330, 230, 438.25, True)])
def test_oteki_pencere_yerinden_oynamaz(okunan, pencere, kapi, uzakta):
    """Girişin duvarında bir pencere var (318,75). Duvarın panoları yarım aksa dayansa pencere de kayardı; giriş yalnız boş panolara gider.
    Pencerenin yeri okunduysa giriş onun öteki yanına geçmez (çizimde kapı solda, pencere sağdaysa planda da öyle)."""
    ie, _ = _is_emri(_kroki(None, 190))
    ie["acikliklar"].append({"tur": "pencere", "olcu": "120x120", "mahal": "SALON+MUTFAK", "duvar": "on", "pano": 2}
                            | ({g.KONUM: float(pencere)} if pencere else {}))
    giris = next(a for a in ie["acikliklar"] if a["tur"] == "dis_kapi")
    giris[g.KONUM], giris[g.GIRIS] = float(okunan), "on"
    notlar = g._girisi_yerlestir(ie, G)
    y = _yerler(g._gecicisiz(ie))
    assert y[("pencere", "120x120", "SALON+MUTFAK")] == 318.75 and "dis_pano_dayanagi" not in ie["yapi"]["dizilim"]
    assert next(c for (t, _, _), c in y.items() if t == "dis_kapi") == kapi and bool(notlar) == uzakta
