"""BK-106 (D-198): tek eğimli veranda paneli duvar üstünün `duvar_alti_cm` kadar altında.

Lokman 1 Aralık 2026 20:50:00 UTC: "daha aşağıda olacak yaklaşık 15-20 cm aşağıda olacak 250 cm lik duvarın çünkü trapez sacın üstüne ve
ana duvara geliyor"; kart 20:51:12 "20 cm". Girdi Kerimoğlu 54 m² (BK-102'nin İş Emri) + anahtar. Yazmayan İş Emri aynen (BK-102 hedefi).
"""
import copy
import json
from pathlib import Path

import pytest

from motor import cati_prefabrik as CP
from motor import geometry as G
from motor.cati_prefabrik import PrefabrikCatiHatasi

IE = json.loads((Path(__file__).parent / "veri" / "TK14_model2_is_emri.json").read_text(encoding="utf-8"))


def _panel(da=None, **ek):
    ie = copy.deepcopy(IE)
    if da is not None:
        ie["cati"]["veranda_panelleri"][0]["duvar_alti_cm"] = da
    ie["cati"]["veranda_panelleri"][0].update(ek)
    plan = G.kur(ie)
    (m,), _ = CP.veranda_panelleri(plan, ie)
    CP.cati(plan, ie)
    return m


def test_yirmi_cm_asagida():
    a, b = _panel(), _panel(20)
    assert a["ust_kot"] == 250.0 and "duvar_alti" not in a                 # yazmayan İş Emri: duvar üstünde
    assert b["ust_kot"] == 230.0 and b["duvar_alti"] == 20.0
    assert b["alt_kot"] == pytest.approx(a["alt_kot"] - 20)
    assert b["duzlem"]["sacak_kotu"] == pytest.approx(a["duzlem"]["sacak_kotu"] - 20)
    # Lokman, kart 1 Aralık 2026 22:42:06 UTC "191,2 cm": panel 8 cm; kiriş ve kolon panelin altında (20 + 8 = 28 cm aşağıda)
    assert b["panel_kalinligi"] == 8.0 and a.get("panel_kalinligi", 0) == 0
    assert [k[4:] for k in b["kirisler"]] == [pytest.approx((k[4] - 28, k[5] - 28)) for k in a["kirisler"]]
    assert b["kutu"] == a["kutu"] and b["duzlem"]["plan"] == a["duzlem"]["plan"] and b["egim"] == a["egim"]


@pytest.mark.parametrize("da", [0, -5, 50.1, True, "20"])
def test_yanlis_deger_hata(da):
    with pytest.raises(PrefabrikCatiHatasi, match="duvar_alti_cm"):
        _panel(da)


YERLER = [5, 130.5, 256, 346.5, 428.5]      # Lokman'ın notu (1 Aralık 2026 20:44:57) ve kartı 20:46:46 "Okuma A: kalksın"


def _cumba(yerler):
    from motor import ifc_uret
    ie = copy.deepcopy(IE)
    ie["cati"]["veranda_panelleri"][0]["duvar_alti_cm"] = 20
    if yerler is not None:
        ie["cati"]["cumbalar"][0]["makas_yerleri_cm"] = yerler
    return ifc_uret.hazirla(ie)["cati_serit"]["parcalar"][1]


def test_cumba_makas_yerleri():
    """Cumbanın 4 tam makası yan duvarlarda (sonuncusu ana makasların bittiği hatta, x = 542), yavru makas ana çatının üstünde (x = 460)."""
    assert [m["konum"] for m in _cumba(None)["makaslar"]] == [883.5, 758.0, 632.5, 507.0, 381.5]      # yazmayan İş Emri: D-47 aynen
    c = _cumba(YERLER)
    assert [m["konum"] for m in c["makaslar"]] == [883.5, 758.0, 632.5, 542.0, 460.0]
    assert [bool(m.get("ana_ustunde")) for m in c["makaslar"]] == [False, False, False, False, True]
    assert "makas_yerleri_cm" in c["makas_yeri"]


@pytest.mark.parametrize("yerler", [[], [5, 130.5], [10, 130.5, 256, 346.5, 428.5], [5, 256, 130.5, 346.5, 428.5], [5, 130.5, 256, 346.5, 900],
                                    [5, 130.5, 256, 346.5, "428"]])
def test_cumba_makas_yerleri_hata(yerler):
    with pytest.raises(PrefabrikCatiHatasi, match="makas_yerleri_cm"):
        _cumba(yerler)


def test_makas_yeri_okunmayan_catida_hata():
    """Geometri hakemi (BK-106): `makas_yerleri_cm` yalnız çıkıntılı cumbanın yolunda okunur; başka çatıda sessizce yok sayılmaz (K21)."""
    from motor import ifc_uret
    ie = json.loads((Path(__file__).parents[2] / "is_emri" / "adaylar" / "PA04.json").read_text(encoding="utf-8"))
    ifc_uret.hazirla(copy.deepcopy(ie))
    ie["cati"]["cumbalar"][0]["makas_yerleri_cm"] = [5, 130.5]
    with pytest.raises(PrefabrikCatiHatasi, match="makas_yerleri_cm'si bu çatıda okunmuyor"):
        ifc_uret.hazirla(ie)


def test_3d_panel_kirisin_ustunde(tmp_path):
    """Geometri hakemi (BK-106): 3D'de panel çizimdeki panel: üstü duvarda 230, kalınlık 8 cm (düşeyde), altı kirişin üstünde (boşluk yok)."""
    import ifcopenshell
    import ifcopenshell.geom as geom
    import numpy as np
    from motor import ifc_uret
    ie = copy.deepcopy(IE)
    ie["cati"]["veranda_panelleri"][0]["duvar_alti_cm"] = 20
    yol = tmp_path / "m.ifc"
    ifc_uret.uret(ie, yol)
    f = ifcopenshell.open(str(yol))
    s = geom.settings()
    s.set(s.USE_WORLD_COORDS, True)
    z = lambda e: np.array(geom.create_shape(s, e).geometry.verts).reshape(-1, 3)[:, 2] * 100
    panel = z(next(e for e in f.by_type("IfcSlab") if e.Name.startswith("MAHAL_CATI")))
    assert panel.max() == pytest.approx(230.0, abs=0.6)
    profiller = [z(e) for e in f.by_type("IfcBeam") if e.Name.startswith("VERANDA_PROFIL")]
    assert profiller and max(p.max() for p in profiller) <= 230.0 - 8.0 + 0.6       # hiçbir kiriş panelin içine girmez
    dikme = [z(e) for e in f.by_type("IfcColumn") if e.Name.startswith("DIKME")]
    assert min(d.max() for d in dikme) == pytest.approx(191.15, abs=0.1)             # Lokman'ın kartı: kolon 191,2 cm
