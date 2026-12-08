"""BK-128 (D-223) · Montaj paftası rehberin parçalarından: her montaj adımına bir A3 sayfa.

Lokman, 8 Aralık 2026 07:08:22 UTC, kart "Evet, bu biçimde" (soru: "Montaj paftası rehberden bu biçimde, her adıma bir sayfa olarak mı
üretilsin?").

Hakem:
- Neyle: mihenk taşı 63 m² evin onaylı rehber izi `rehber_tk11_63_onayli/iz.json` (508 parça; M-22).
- Hangi ölçüyle: sayfa sayısı rehberin adım sayısı (20); her sayfanın tablosundaki (kart, parça, adet) satırları izdeki o adımın (kod, ad)
  sayımıyla aynı; sayfanın yazısında adım numarası ve "Bu adımda N parça". Eşik: fark 0. Aynı IFC'den iki koşu bayt bayt aynı PDF.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
HEDEF = Path(__file__).with_name("rehber_tk11_63_onayli") / "iz.json"

pytest.importorskip("ifcopenshell")


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_63m2_pafta_rehberle_adim_adim(tmp_path):
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import pafta as RP
    try:
        assert uret.main(["TK-11", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--tavan", "ters", "--glb",
                          "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})
    klasor = tmp_path / "Modeller" / "prefabrik" / "TK-11"
    pdf = klasor / "TK-11_rehber_paftasi.pdf"
    assert pdf.is_file(), (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")
    a = json.loads(HEDEF.read_text(encoding="utf-8"))
    beklenen = {s: Counter((p.get("kod") or "", p["ad"]) for p in a["parts"] if p["s"] == s) for s in {p["s"] for p in a["parts"]}}
    assert sorted(beklenen) == list(range(1, a["N"] + 1))
    # sayfanın verisi (üreten kodun özeti) izle aynı
    oz = RP.yaz(klasor / "TK-11_rehber_modeli.ifc", tmp_path / "ikinci.pdf", "TK-11")
    assert oz["sayfa"] == a["N"] == 20 and oz["parca"] == 508
    for x in oz["adimlar"]:
        assert Counter({(k, ad): n for k, ad, n in x["satir"]}) == beklenen[x["adim"]], x["adim"]
    # PDF'in kendisi: 20 sayfa, her sayfada adım numarası, parça sayısı ve tablodaki her satır
    import fitz
    with fitz.open(pdf) as d:
        assert d.page_count == 20
        for i, s in enumerate(d, 1):
            t = s.get_text()
            assert f"Adım {i} / 20" in t and f"Bu adımda {sum(beklenen[i].values())} parça" in t, i
            for (kod, ad), n in beklenen[i].items():
                assert (kod or "kart yok") in t, (i, kod)
            assert round(s.rect.width / 72 * 25.4) == 420 and round(s.rect.height / 72 * 25.4) == 297      # A3 yatay
    # belirlenimli: aynı IFC'den aynı başlıkla aynı bayt
    RP.yaz(klasor / "TK-11_rehber_modeli.ifc", tmp_path / "ucuncu.pdf", "TK-11")
    assert (tmp_path / "ikinci.pdf").read_bytes() == (tmp_path / "ucuncu.pdf").read_bytes()
    assert "Rehber paftası (BK-128, D-223): 20 sayfa, 508 parça" in (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")
