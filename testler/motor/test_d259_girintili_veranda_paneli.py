"""D-259 (BK-151): tek eğimli veranda panelinin açık yanı gövdenin girintisine bakabilir (`cati.mahal_catilari › acik_yan_girintide`).

72 m² 2+1 kubbeli evde arka solda küçük oda taşar (çatısı çapraz cumba, D-209); veranda evin dış ölçüsünde değil, gövdenin dış çizgisindedir.
Panelin açık yan kenarı dayandığı duvarın dış yüzüne uzar; köşe dikmesi, alçak kenardaki kiriş ve eğimli yan kiriş aynı yüzdedir. Hedef
onaylı 71 m² evin veranda panelidir (D-210): aynı ölçü iki evde de koşar (D-183 madde 4). Kural satırı
`kurallar/prefabrik/girintili_veranda_paneli.json`. Anahtarı yazmayan İş Emri eski yoldan gider (M-07 kilit testi aynen).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from shapely.geometry import box

from motor import cati_prefabrik as CP, cati_serit as CS, geometry as G, prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "girintili_veranda_paneli.json").read_text(encoding="utf-8"))
D = KURAL["deger"]
TASIYAN = sorted(KURAL["tasiyan_evler"])
HEDEF = sorted(KURAL["hedef_ornekler"])
EV72 = "testler/motor/veri/BK151_HD429_72m2.json"


def _ie(yol: str) -> dict:
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def _panel(ie: dict):
    plan = G.kur(copy.deepcopy(ie))
    (mc,) = [m for m in CS.mahal_catilari(plan, ie) if m["tip"] == "tek_yon"]
    return plan, mc


def _acik_yan(plan, mc) -> str:
    """Eğim boyunca açık yan: eğimli yan kirişin durduğu yan."""
    (ek,) = mc["egik_kirisler"]
    x0, _y0, x1, _y1 = mc["kutu"]
    return "sol" if abs(ek[0] - x0) < 1e-6 else "sag" if abs(ek[2] - x1) < 1e-6 else "?"


@pytest.mark.parametrize("yol", HEDEF + TASIYAN)
def test_panel_kenari_duvarin_ve_dikmenin_dis_yuzunde(yol):
    ie = _ie(yol)
    plan, mc = _panel(ie)
    x0, y0, x1, y1 = mc["kutu"]
    yan = _acik_yan(plan, mc)
    assert yan in ("sol", "sag")
    kenar = x0 if yan == "sol" else x1
    # dayandığı duvar: yüksek yanın (arka) hemen dışındaki kapalı gövdenin o yandaki dış yüzü
    assert mc["yuksek_yan"] == "arka"
    acik = [m.poly for m in plan.mahaller.values() if m.acik and m.poly is not None and not m.poly.is_empty]
    govde = G.govde_cokgeni(plan)
    for a in acik:
        govde = govde.difference(a)
    arka = govde.intersection(box(x0 - 20, y1, x1 + 20, y1 + 1))
    duvar_yuzu = arka.bounds[0] if yan == "sol" else arka.bounds[2]
    assert abs(kenar - duvar_yuzu) <= D["panel_kenari_duvar_dis_yuzunden_cm"] + 1e-6
    # köşe dikmesi aynı yüzde ve kirişin altında
    (kolon,) = mc["kolonlar"]
    assert abs((kolon[0] if yan == "sol" else kolon[2]) - kenar) < 1e-6
    (kiris,) = mc["kirisler"]
    assert D["dikme_kiris_altinda"] and abs(kolon[4] - kiris[4]) < 1e-6
    assert abs((kiris[0] if yan == "sol" else kiris[2]) - kenar) < 1e-6
    # eğimli yan kiriş 1 adet, dikmenin üstünde
    assert len(mc["egik_kirisler"]) == D["egimli_yan_kiris"]
    ek = mc["egik_kirisler"][0]
    assert box(*ek).intersection(box(*kolon[:4])).area > 99.0


def test_72m2_panel_olculeri():
    ie = _ie(EV72)
    plan, mc = _panel(ie)
    assert mc["kutu"] == (130.5, 0.0, 507.0, 313.75)                       # mahal 135,5'ten (aks); panel duvarın dış yüzünden (130,5)
    assert 0 < plan.mahaller["VERANDA"].poly.bounds[0] - mc["kutu"][0] <= D["en_cok_uzama_cm"]
    assert mc["ust_kot"] == 230.0 and mc["alt_kot"] == 198.625             # 71 m² evin ayarı: duvar üstünün 20 cm altı, %10
    assert mc["kolonlar"] == [(130.5, 0.0, 140.5, 10.0, 180.625)]
    assert mc["egik_kirisler"] == [(130.5, 0.0, 140.5, 313.75)]


def test_72m2_cati_ana_cati_on_cumba_ve_kucuk_odanin_capraz_cumbasi():
    ie = _ie(EV72)
    plan = G.kur(copy.deepcopy(ie))
    t = CS.tanim(plan, ie)
    assert [(p["ad"], p["rol"], p["aciklik_cm"], p["boy_cm"], len(p["makaslar"])) for p in t["parcalar"]] == [
        ("ön cumba", "cumba", 328.75, 313.75, 3), ("ana çatı", "ana", 705.25, 637.5, 6), ("sol çapraz cumba", "capraz", 261.0, 130.5, 3)]
    assert t["uyarilar"] == []


def test_72m2_liste_yazilir():
    L = PL.is_emrinden(_ie(EV72))
    assert L["ozet"]["kural_yok"] == 0 and L["ozet"]["satir"] > 100


def test_anahtarsiz_is_emri_eski_hatayi_verir():
    ie = _ie(EV72)
    del ie["cati"]["mahal_catilari"][0]["acik_yan_girintide"]
    with pytest.raises(CP.PrefabrikCatiHatasi, match="kısmen kapalı gövdeye bitişik"):
        CS.mahal_catilari(G.kur(copy.deepcopy(ie)), ie)


@pytest.mark.parametrize("deger", [False, "evet", 1])
def test_anahtar_yalniz_true(deger):
    ie = _ie(EV72)
    ie["cati"]["mahal_catilari"][0]["acik_yan_girintide"] = deger
    with pytest.raises(CP.PrefabrikCatiHatasi, match="acik_yan_girintide yalnız true"):
        CS.mahal_catilari(G.kur(copy.deepcopy(ie)), ie)


def test_anahtar_dis_olcudeki_verandada_bir_sey_degistirmez():
    ie = _ie(HEDEF[0])
    plan = G.kur(copy.deepcopy(ie))
    once = CS.mahal_catilari(plan, ie)
    ie2 = copy.deepcopy(ie)
    ie2["cati"]["mahal_catilari"][0]["acik_yan_girintide"] = True
    assert CS.mahal_catilari(G.kur(copy.deepcopy(ie2)), ie2) == once
