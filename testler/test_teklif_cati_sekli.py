"""BK-102 · Teklif formunun 04 bölümünde "Çatı Şekli" satırı çatının tanımından (`kurallar/teklif/form.json › cati_sekli`).

Lokman, 1 Aralık 2026 14:19:48 UTC: "Çatı şekli Çapraz Cumba + Veranda Panelli yaz bu senin kuralın olsun". Öteki evlerde satır aynen.
"""
from __future__ import annotations
import copy
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from araclar import teklif_pdf as TP   # noqa: E402

FORM = json.loads((KOK / "kurallar" / "teklif" / "form.json").read_text(encoding="utf-8"))
IE = json.loads((KOK / "testler" / "motor" / "veri" / "TK14_model2_is_emri.json").read_text(encoding="utf-8"))


def _sekil(ie: dict) -> str:
    return dict(TP.teknik_ve_kapsam(FORM, ie)[0])["Çatı Şekli"]


def test_capraz_cumba_veranda_panelli():
    assert IE["ozellikler"]["Çatı Şekli"] == "Beşik"          # okumadan gelen yazı; kural onun yerine geçer
    assert _sekil(copy.deepcopy(IE)) == "Çapraz Cumba + Veranda Panelli"


def test_oteki_evlerde_satir_aynen():
    panelsiz = copy.deepcopy(IE)
    del panelsiz["cati"]["veranda_panelleri"]
    assert _sekil(panelsiz) == "Beşik"                          # çapraz cumba, panelsiz: İş Emri'nin özelliği
    besik = copy.deepcopy(IE)
    besik["cati"] = {"tip": "besik", "egim_yuzde": 33, "mahal_catilari": IE["cati"]["veranda_panelleri"]}
    assert _sekil(besik) == "Beşik"                             # Seçenek 1 (beşik + panel): aynen
    del besik["ozellikler"]
    assert _sekil(besik) == dict(FORM["teknik"])["Çatı Şekli"]  # özellik yazmayan İş Emri: formun yazısı
    assert TP.cati_sekli_yazisi(FORM, {}) is None
