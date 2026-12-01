"""D-193 (BK-102) · Çapraz cumbalı çatıda gömme verandanın tek eğimli paneli (Kerimoğlu 54 m², Model 2).

Lokman, 1 Aralık 2026 (el çizimi sohbeti): 13:41:00 "aslında rehberdeki 62 m² ile panelli diğer modelimizden çıkıyor"; 13:42:07 "sadece
panelini alacaksın çatısını değil çatı yine 62 m² olan"; 13:48:11 "62 m² nin çatı şekli olacak seçenek 1 deki panel olacak hiç
bozmayacaksın paneli". Taslak görselin onayı: kart 13:50:58 "Evet, çatı ve panel böyle".

Hedef örnek `veri/TK14_model2_beklenen.json` (girdi `veri/TK14_model2_is_emri.json`): çatının düzlemleri ve kalkanları, panelin tanımı,
dört görünüşün tepe ve saçak uçları, yükleme listesinin makas grubu. Panel Seçenek 1'in (beşik ana çatı, `cati_serit`) panelinin aynısı.
"""
from __future__ import annotations
import copy
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from motor import cati_prefabrik as CP, cati_serit as CS, cephe_gorunus as CG, geometry as G, prefabrik_liste as PL   # noqa: E402

VERI = Path(__file__).parent / "veri"
IE = json.loads((VERI / "TK14_model2_is_emri.json").read_text(encoding="utf-8"))
HEDEF = VERI / "TK14_model2_beklenen.json"


def _yuvarla(v):
    if isinstance(v, float):
        return round(v, 3)
    if isinstance(v, (list, tuple)):
        return [_yuvarla(x) for x in v]
    if isinstance(v, dict):
        return {k: _yuvarla(x) for k, x in v.items()}
    return v


def cikti() -> dict:
    ie = copy.deepcopy(IE)
    plan = G.kur(ie)
    t = CP.cati(plan, ie)
    L = PL.is_emrinden(copy.deepcopy(IE))
    return _yuvarla({
        "duzlemler": [{"ad": d["ad"], "plan": d["plan"], "yukari": d["yukari"], "egim": d["egim"], "sacak_kotu": d["sacak_kotu"]} for d in t["duzlemler"]],
        "kalkanlar": [{k: kk[k] for k in ("ad", "eksen", "konum", "aralik")} for kk in t["kalkanlar"]],
        "panel": t["mahal_catilari"],
        "gorunusler": {y: {k: CG.cati_cizgileri(plan, ie, y)[k] for k in ("tepe", "u0", "u1")} for y in ("on", "arka", "sol", "sag")},
        "liste_satir": len(L["satirlar"]),
        "liste_makas_grubu": [[s["kalem"], s["olcu"], s["adet"]] for s in L["satirlar"] if s["grup"] == "1005"],
    })


def test_hedef_ornek():
    assert cikti() == json.loads(HEDEF.read_text(encoding="utf-8"))


def test_panel_secenek_1_ile_ayni():
    """Panel bozulmaz: beşik ana çatılı Seçenek 1'in (aynı plan, `cati_serit`) paneliyle aynı tanım."""
    s1 = copy.deepcopy(IE)
    s1["cati"] = {k: v for k, v in IE["cati"].items() if k not in ("cumbalar", "veranda_panelleri")} | {
        "tip": "besik", "makas_ekseni": "y", "mahal_catilari": IE["cati"]["veranda_panelleri"]}
    s1["yapi"].pop("kose_kaynagi")
    p1 = CS.tanim(G.kur(s1), s1)["mahal_catilari"]
    ie = copy.deepcopy(IE)
    assert _yuvarla(CP.cati(G.kur(ie), ie)["mahal_catilari"]) == _yuvarla(p1)


def test_liste_paneli_bir_adet():
    L = PL.is_emrinden(copy.deepcopy(IE))
    panel = [s for s in L["satirlar"] if s["kalem"].startswith("Çatı paneli (hafif çelik)")]
    assert [s["adet"] for s in panel] == [1]


@pytest.mark.parametrize("degisiklik, soz", [
    (lambda c: c["veranda_panelleri"][0].update(tip="kirma"), "yalnız tek_yon"),
    (lambda c: c["veranda_panelleri"][0].pop("egim_yuzde"), "eğim paftadan"),
    (lambda c: c.update(veranda_panelleri=[]), "boş yazılmaz"),
    (lambda c: c.update(mahal_catilari=c.pop("veranda_panelleri")), "tanınmayan alan: mahal_catilari"),
    (lambda c: c["cumbalar"][0].update(ana_makas="cumba_makasindan", cikinti_cm=0), "tek gövde cumbasıyla"),
    (lambda c: c["cumbalar"][0].update(cikinti_cm=300.0), "birleşimi değil"),
])
def test_yanlis_girdi_cizilmez(degisiklik, soz):
    ie = copy.deepcopy(IE)
    degisiklik(ie["cati"])
    with pytest.raises(G.IsEmriHatasi, match=soz):
        CP.cati(G.kur(ie), ie)


def test_panelsiz_cumbada_ayak_izi_denetimi_aynen():
    """Panel yazılmazsa gömme veranda gövdenin içindedir; ana çatı ile cumba gövdeyi örtmez, çatı çizilmez (eskisi gibi)."""
    ie = copy.deepcopy(IE)
    del ie["cati"]["veranda_panelleri"]
    with pytest.raises(CP.PrefabrikCatiHatasi, match="birleşimi değil"):
        CP.cati(G.kur(ie), ie)


def test_3d_model_paneli_kurar():
    """BK-106 (D-198; Lokman 1 Aralık 2026 21:13:23 "evet doğru bu şekilde kur rehberi"): 3D model bu birleşimi çıkıntılı cumbanın yolundan
    kurar (BK-102'de hata veriyordu: "3D modeli bu sürümde yok"); panel çizimdeki panelin aynısı, makas sayısı listedeki gibi 6 + 5."""
    from motor import ifc_uret
    ie = copy.deepcopy(IE)
    t = ifc_uret.hazirla(ie)["cati_serit"]
    assert t["capraz"] and [len(p["makaslar"]) for p in t["parcalar"]] == [6, 5]
    assert t["mahal_catilari"] == CP.cati(G.kur(ie), ie)["mahal_catilari"]
