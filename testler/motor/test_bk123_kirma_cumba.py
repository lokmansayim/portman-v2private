"""BK-123 (D-218): kırma ana çatı + geri çekilen çıkıntısız çapraz cumba (TK-18 Eren Aykut 48 m², Seçenek 3).

Lokman, 7 Aralık 2026 15:34:50 UTC: "seçenek 3 'ü sağdan ve soldan kır cumba kalsın ona dokunma"; çatı biçimi kartı 17:00:29 UTC
"Doğru, eskizdeki gibi". Hedef `testler/motor/veri/BK123_beklenen.json`.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path

import pytest

from motor import cati_prefabrik as CP
from motor import geometry as G
from motor.genel import cati_genel
from motor.genel import cati_uretici as CU

KOK = Path(__file__).resolve().parents[2]
H = json.loads((KOK / "testler" / "motor" / "veri" / "BK123_beklenen.json").read_text(encoding="utf-8"))


def _ie() -> dict:
    return json.loads((KOK / H["girdi"]["is_emri"]).read_text(encoding="utf-8"))


def _besik(ie: dict) -> dict:
    """Aynı ev, yanları kalkan (Seçenek 3'ün kendisi)."""
    ie = copy.deepcopy(ie)
    ie["cati"]["tip"] = "besik_cumba"
    return ie


@pytest.fixture(scope="module")
def ev():
    ie = _ie()
    plan = G.kur(ie)
    return ie, plan, CP.cati(plan, ie)


def test_onay_kaydi():
    assert H["onay"]["cati"]["soz"] == "Doğru, eskizdeki gibi" and H["onay"]["cati"]["saat"] == "2026-12-07T17:00:29Z"


def test_cati_eskizdeki_gibi(ev):
    _ie_, _plan, t = ev
    assert t["tip_adi"] == H["cati"]["tip_adi"]
    assert {d["ad"]: d["plan"] for d in t["duzlemler"]} == H["cati"]["duzlemler"]
    assert [k["ad"] for k in t["kalkanlar"]] == H["cati"]["kalkanlar"]
    ck = cati_genel.cati_kur(t)
    assert sorted([e["tur"], round(e["boy"], 1)] for e in ck["kenarlar"]) == H["cati"]["kenarlar"]


def test_cumba_ve_plan_secenek_3_ile_ayni(ev):
    """Cumbanın batı yüzü, alnı ve kat planı yanları kalkanlı Seçenek 3'le aynı; cumbanın doğu yüzü sağ kırmanın içinde."""
    ie, plan, t = ev
    ie0 = _besik(ie)
    plan0 = G.kur(ie0)
    t0 = CP.cati(plan0, ie0)
    assert repr(plan.duvarlar) == repr(plan0.duvarlar) and repr(plan.mahaller) == repr(plan0.mahaller)
    d = {x["ad"]: x for x in t["duzlemler"]}
    d0 = {x["ad"]: x for x in t0["duzlemler"]}
    from shapely.geometry import Polygon
    assert Polygon(d["cumba batı"]["plan"]).symmetric_difference(Polygon(d0["cumba batı"]["plan"])).area < 1e-6
    assert Polygon(d0["cumba doğu"]["plan"]).difference(Polygon(d["ana doğu kırması"]["plan"])).area < 1.0
    k0 = next(k for k in t0["kalkanlar"] if k["ad"].startswith("cumba"))
    k = t["kalkanlar"][0]
    assert (k["konum"], k["aralik"]) == (k0["konum"], k0["aralik"])


def test_denetim_temiz(ev):
    ie, plan, t = ev
    kutu = tuple(float(v) for v in G.govde_kutusu(plan))
    ana, cumba = CP._cumba(ie["cati"], kutu, plan)
    assert CU.denetle(t, [ana, cumba]) == []


def test_on_onay_cizimi(tmp_path):
    from motor import dxf_out
    with contextlib.redirect_stdout(io.StringIO()):
        r = dxf_out.uret(_ie(), tmp_path)
    assert r["validation_passed"] and r["pdf_generated_from_reopened_dxf"] and r["pdf_skipped_reason"] is None


def test_gorunuste_cati(ev):
    from motor import cephe_gorunus as CG
    ie, plan, _ = ev
    for cephe in ("on", "arka", "sol", "sag"):
        assert CG.cati_cizgileri(plan, ie, cephe)


@pytest.mark.parametrize("bozma", [
    lambda ie: ie["cati"]["cumbalar"][0].pop("ana_makas"),                    # geri çekilmeyen cumba: Lokman görmedi
    lambda ie: ie["cati"]["cumbalar"][0].update(cikinti_cm=62.75),
    lambda ie: ie["cati"].update(kalkan_ucu="sol"),
    lambda ie: ie["cati"].update(kirma_egimleri={"sol": 33, "sag": 33}),
    lambda ie: ie["cati"]["cumbalar"].append({"cephe": "arka", "veranda": "VERANDA"}),
])
def test_yanlis_tanim_hata(bozma):
    ie = _ie()
    bozma(ie)
    with pytest.raises(CP.PrefabrikCatiHatasi):
        CP.cati(G.kur(ie), ie)


def _liste(ie: dict) -> list[dict]:
    from motor import prefabrik_liste as PL
    with contextlib.redirect_stdout(io.StringIO()):
        return PL.is_emrinden(ie)["satirlar"]


def test_liste_makas_plani_eskizdeki_gibi():
    """Makas planı kartı 17:05:09 UTC: ana çatının makas satırları hedefteki gibi; cumbanın makasları Seçenek 3'le aynı."""
    ie = _ie()
    s = _liste(ie)
    assert len(s) == H["liste"]["satir"]
    ana = [[x["kalem"], x["olcu"], x["adet"]] for x in s if x["grup"] == "1005" and x["kalem"].endswith("· ana çatı")]
    assert ana == H["liste"]["makas_satirlari"]
    cumba = [(x["kalem"], x["olcu"], x["adet"]) for x in s if x["grup"] == "1005" and x["kalem"].endswith("· cumba")]
    cumba0 = [(x["kalem"], x["olcu"], x["adet"]) for x in _liste(_besik(ie)) if x["grup"] == "1005" and x["kalem"].endswith("· cumba")]
    assert cumba and cumba == cumba0
