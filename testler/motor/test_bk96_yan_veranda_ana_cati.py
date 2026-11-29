"""BK-96 · sol yan veranda ana çatının altında (`dizilim.izgara_x: sagdan`, `plan_geometri.verandayi_govdeye_al` sol cephe).

Disk arşivi 97 m² (HD-217): paftanın makas planında tek beşik çatı sol yan verandayı da örter (1414 × 760,25 saçaklı, 12 makas:
gövdede 9, verandada 3). Veranda gövdenin açık mahali olunca gövde 350 cm sola uzar; x ızgarası soldan sayılırsa gövdenin aksları 62,75
ızgarasından çıkar (350 ÷ 62,75 tam değil). `izgara_x: sagdan` ile x ızgarası sağ dış duvardan sayılır; kesik parça verandada kalır.

Testler: dönüşümden sonra 43 panonun 43'ü aynı (yalnız 350 cm sağa kaymış); liste 12 makas, tek beşik; anahtarsız ve `soldan` İş Emri
aynen; hatalı girişler (K21).
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK)); sys.path.insert(0, str(KOK / "araclar" / "hdd_turev"))
from motor import geometry as G  # noqa: E402
from motor import prefabrik_liste as PL  # noqa: E402
import plan_geometri as PG  # noqa: E402

VERI = KOK / "testler/motor/veri"
IE = json.loads((VERI / "BK96_HD217_97m2.json").read_text(encoding="utf-8"))
GEO = json.loads((VERI / "BK96_HD217_geo.json").read_text(encoding="utf-8"))
DERIN = 350.0


def _temiz(ie: dict) -> dict:
    t = {k: v for k, v in ie.items() if not k.startswith("_")}
    t["acikliklar"] = [{k: v for k, v in a.items() if not k.startswith("_")} for a in ie.get("acikliklar") or []]
    return t


def _panolar(plan, dx: float = 0.0) -> set:
    out = set()
    for d in plan.duvarlar:
        for q in d.panolar:
            c = d.c + (dx if d.yon == "y" else 0.0)
            a0, a1 = (q.a0 + dx, q.a1 + dx) if d.yon == "x" else (q.a0, q.a1)
            out.add((d.yon, round(c, 2), round(a0, 2), round(a1, 2), q.acilim.tur if q.acilim else None))
    return out


@pytest.fixture(scope="module")
def govdede():
    return _temiz(PG.verandayi_govdeye_al(IE, GEO, "VERANDA"))


def test_donusum(govdede):
    y_ = govdede["yapi"]
    assert y_["dis_olcu_cm"] == {"x": 1364.0, "y": 710.25}
    assert y_["grid"]["x_pano"] == 11.0
    assert y_["dizilim"]["izgara_x"] == "sagdan"
    assert "verandalar" not in govdede
    assert {"ad": "VERANDA", "tur": "veranda", "konum_cm": [[5.0, 10.0, 355.0, 700.25]]} in govdede["mahaller"]
    assert govdede["dikmeler"] == [[0.0, 350.0]]               # orta kolon merkezi 355 (0,25 cm adım)
    kapi = next(a for a in govdede["acikliklar"] if a["tur"] == "dis_kapi")
    assert kapi["arasi"] == ["VERANDA", "SALON"] and "duvar" not in kapi
    assert y_["ek_akslar_cm"]["x"] == [854.0]
    assert govdede["ucu_bos_duvarlar"] == [{"x": 854.0, "y": [261.0, 386.5]}]
    assert not any("çatısı paftanın planında yok" in s for s in govdede["varsayimlar"])


def test_panolar_aynen_kayar(govdede):
    once = G.kur(copy.deepcopy(_temiz(IE)))
    sonra = G.kur(copy.deepcopy(govdede))
    assert (sonra.W, sonra.H) == (1364.0, 710.25)
    assert len(once.panolar) == len(sonra.panolar) == 43
    assert _panolar(once, DERIN) == _panolar(sonra)
    assert not any("Veranda" in u for u in sonra.uyarilar)


def test_akslar_sagdan(govdede):
    G.kur(copy.deepcopy(govdede))
    ana = G.ana_akslar("x")
    assert ana[0] == 5.0 and ana[-1] == 1359.0
    assert [a for a in ana if a >= 355.0] == sorted([355.0 + 125.5 * k for k in range(9)] + [854.0])
    assert [a for a in ana if a < 355.0] == [5.0, 104.0, 229.5]


def test_liste_tek_besik_12_makas(govdede):
    L = PL.liste(PL.model_motor(copy.deepcopy(govdede)))
    oz = L["girdi_ozeti"]
    assert oz["makas"] == 12
    assert [c["tip"] for c in oz["cati"]] == ["besik"]


def test_soldan_ve_anahtarsiz_aynen():
    t = _temiz(IE)
    once = _panolar(G.kur(copy.deepcopy(t)))
    t2 = copy.deepcopy(t); t2["yapi"]["dizilim"]["izgara_x"] = "soldan"
    assert _panolar(G.kur(t2)) == once


@pytest.mark.parametrize("deger,hiza,mesaj", [
    ("sag", "izgara", "izgara_x bilinmiyor"),
    ("sagdan", "kosu", "yalnız hiza: izgara"),
])
def test_hatali_giris(govdede, deger, hiza, mesaj):
    t = copy.deepcopy(govdede)
    t["yapi"]["dizilim"]["izgara_x"] = deger
    t["yapi"]["dizilim"]["hiza"] = hiza
    with pytest.raises(G.IsEmriHatasi, match=mesaj):
        G.kur(t)


def test_donusum_desteksiz_cephe():
    ie = copy.deepcopy(IE)
    ie["verandalar"][0]["cephe"] = "sag"
    with pytest.raises(ValueError, match="ön ya da sol"):
        PG.verandayi_govdeye_al(ie, GEO, "VERANDA")


def test_yarim_pano_komutu_sagdan_evde_durur(govdede):
    from beyin import yarim_pano as YP
    with pytest.raises(YP.KomutDurdu) as e:
        YP.uygula(copy.deepcopy(govdede), "sag", 1)
    assert e.value.kod == "konum"


def test_sagdan_d30_ve_konum_pano_hata(govdede):
    t = copy.deepcopy(govdede)                       # soldaki kesik parça 122 cm ve üzeri: tamamlama bu kipte yok (K21)
    t["yapi"]["dis_olcu_cm"]["x"] = 1364.0 + 23.0    # 99 + 23 = 122
    t["yapi"]["grid"]["x_pano"] = 11.0
    with pytest.raises(G.IsEmriHatasi, match="izgara_x"):
        G.kur(t)
    t = copy.deepcopy(govdede)
    t["mahaller"][0] = {"ad": t["mahaller"][0]["ad"], "tur": t["mahaller"][0]["tur"], "konum_pano": [[0, 0, 2, 2]]}
    with pytest.raises(G.IsEmriHatasi, match="konum_pano"):
        G.kur(t)
