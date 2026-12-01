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
    assert [k[4:] for k in b["kirisler"]] == [pytest.approx((k[4] - 20, k[5] - 20)) for k in a["kirisler"]]
    assert b["kutu"] == a["kutu"] and b["duzlem"]["plan"] == a["duzlem"]["plan"] and b["egim"] == a["egim"]


@pytest.mark.parametrize("da", [0, -5, 50.1, True, "20"])
def test_yanlis_deger_hata(da):
    with pytest.raises(PrefabrikCatiHatasi, match="duvar_alti_cm"):
        _panel(da)
