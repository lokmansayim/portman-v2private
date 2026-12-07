"""BK-120 (D-215) · Geri çekilen çıkıntısız çapraz cumba + karşı yüzde verandanın cumbası (giriş sundurması; TK-17 Seçenek 6).

Lokman, kart 7 Aralık 2026 11:16:21 UTC "Doğru, böyle olsun" (soru: "Giriş sundurması bu eskizdeki gibi mi olsun?"): kolonlar D ve E
akslarında, kapı panosunun iki H'ının ortasında; dıştan dışa 135,5 × 125. Sundurma 45 m² evin sundurmasının kuralıyla (PC-38, BK-45);
gövdenin cumbası ve ana çatı tek cumbalı çatının aynısı (İE-15 K6, D-47, D-61). Öteki evler bu yoldan geçmez: iki cumbada `ana_makas`
eskiden hataydı.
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
from motor import ifc_uret as IU
from motor import prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
H = json.loads((KOK / "testler" / "motor" / "veri" / "BK120_beklenen.json").read_text(encoding="utf-8"))


def _ie() -> dict:
    return json.loads((KOK / H["girdi"]["is_emri"]).read_text(encoding="utf-8"))


def _tek_cumba(ie: dict) -> dict:
    """Aynı ev sundurmasız (Seçenek 6'nın kendisi)."""
    ie = copy.deepcopy(ie)
    ie["cati"]["cumbalar"] = [u for u in ie["cati"]["cumbalar"] if "veranda" not in u]
    ie.pop("verandalar")
    return ie


@pytest.fixture(scope="module")
def ev():
    ie = _ie()
    plan = G.kur(ie)
    return ie, plan, CP.cati(plan, ie)


def test_onay_kaydi():
    assert H["onay"]["soz"] == "Doğru, böyle olsun" and H["onay"]["saat"] == "2026-12-07T11:16:21Z"


def test_cati_eskizdeki_gibi(ev):
    ie, plan, t = ev
    kutu = tuple(float(v) for v in G.govde_kutusu(plan))
    ana, rs = CP.cumba_dikdortgenleri(ie["cati"], kutu, plan)
    assert ana == H["cati"]["ana_cati"] and rs == [H["cati"]["cumba"], H["cati"]["sundurma"]]
    v = next(v for v in plan.dis_verandalar if v["ad"] == "SUNDURMA")
    assert [list(k) for k in v["kolonlar"]] == H["cati"]["sundurma_kolonlari"]
    assert [(k[0] + k[2]) / 2 for k in v["kolonlar"]] == H["cati"]["kolon_ortalari_x"]
    assert v["rect"][2] - v["rect"][0] == 135.5 and v["rect"][3] - v["rect"][1] == 125.0
    assert [d["ad"] for d in t["duzlemler"]] == H["cati"]["duzlemler"]


def test_on_onay_cizimi(tmp_path):
    from motor import dxf_out
    with contextlib.redirect_stdout(io.StringIO()):
        r = dxf_out.uret(_ie(), tmp_path)
    assert r["validation_passed"] and r["pdf_generated_from_reopened_dxf"] and r["pdf_skipped_reason"] is None


def test_gorunuste_sundurma_kolonlari(ev):
    from motor import cephe_gorunus as CG
    ie, plan, _ = ev
    assert CG.cati_cizgileri(plan, ie, "arka")                         # arka görünüşte çatı (sundurmanın cumbası dahil) çizilir


def test_liste_sundurma_45m2_kuraliyla(ev):
    ie, plan, _ = ev
    with contextlib.redirect_stdout(io.StringIO()):
        S = PL.is_emrinden(ie)["satirlar"]
        S0 = PL.is_emrinden(_tek_cumba(ie))["satirlar"]
    say = lambda L, k, o: sum(r["adet"] for r in L if r["kalem"] == k and r["olcu"] == o)    # noqa: E731
    for h in H["liste_sundurma"]:
        if "artis" in h:
            assert say(S, h["kalem"], h["olcu"]) - say(S0, h["kalem"], h["olcu"]) == h["artis"], h
        else:
            assert say(S, h["kalem"], h["olcu"]) == h["adet"], h


def test_govde_cumbasi_tek_cumbali_catiyla_ayni(ev):
    """Gövdenin cumbasının liste parçası (makas, kısa makas, köşe inişi) sundurmasız evinkiyle aynı; yalnız ana çatının kenarları değişir."""
    ie, plan, _ = ev
    p2, _t = PL._capraz_cumba_catilari(plan, ie)
    ie0 = _tek_cumba(ie)
    p1, _t = PL._capraz_cumba_catilari(G.kur(ie0), ie0)
    assert [p["ad"] for p in p2] == ["ana çatı", "cumba", "sundurma çatısı"]
    assert p2[1] == p1[1]
    assert {k: p2[0][k] for k in ("aciklik_cm", "boy_cm", "makas_kosu_cm")} == {k: p1[0][k] for k in ("aciklik_cm", "boy_cm", "makas_kosu_cm")}


def test_uc_boyut_makaslari():
    ie = _ie()
    cs = IU.hazirla(ie)["cati_serit"]
    m = {p["ad"]: [k["konum"] for k in p["makaslar"]] for p in cs["parcalar"]}
    assert m == {"ana çatı": H["uc_boyut"]["ana_cati_makaslari"], "cumba": H["uc_boyut"]["cumba_makaslari"],
                 "sundurma çatısı": H["uc_boyut"]["sundurma_makaslari"]}


@pytest.mark.parametrize("bozma", [
    lambda ie: ie["cati"]["cumbalar"][0].pop("ana_makas"),                      # çıkıntısız, geri çekilmeyen gövde cumbası: Lokman görmedi
    lambda ie: ie["cati"]["cumbalar"][1].update(veranda="YOK"),
    lambda ie: ie["cati"]["cumbalar"][1].update(cephe="on"),
])
def test_yanlis_tanim_hata(bozma):
    ie = _ie()
    bozma(ie)
    with pytest.raises(G.IsEmriHatasi):
        plan = G.kur(ie)
        CP.cati(plan, ie)
