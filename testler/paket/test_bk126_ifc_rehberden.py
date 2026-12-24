"""BK-126 (D-221) · IFC montaj rehberinin parçalarından üretilir.

Lokman, 8 Aralık 2026 04:51:01 UTC, kart "Evet, rehberden üretilsin" (soru: "IFC ve montaj paftası bundan sonra 508 parçalı rehberden mi
üretilsin?"). Bu iş IFC'yi kurar; montaj paftası ayrı iştir.

Hakem:
- Neyle: mihenk taşı 63 m² evin onaylı rehber izi `rehber_tk11_63_onayli/iz.json` (510 parça; M-22, D-274).
- Hangi ölçüyle: IFC'deki parçaların (kod, ad, adım) çoklu kümesi izdeki parçaların (kod, ad, adım) çoklu kümesine eşittir; temel plak
  ayrıca bir öğedir. Eşik: fark 0. Aynı GLB'den iki koşu bayt bayt aynı IFC'yi verir.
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


def _iz_kumesi() -> Counter:
    a = json.loads(HEDEF.read_text(encoding="utf-8"))
    return Counter((p.get("kod") or "", p["ad"], int(p["s"])) for p in a["parts"])


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_63m2_ifc_rehberle_bire_bir(tmp_path):
    """Komut (`python -m araclar.paket TK-11 <çıktı> --is-emri araclar/paket/girdi/TK11_r02_rehber.json --tavan ters --glb`) rehberin
    IFC'sini yazar: 510 parça (D-274) + temel plak; her parçanın kodu, adı ve adımı onaylı rehberin iziyle aynı."""
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import ifc as RI
    try:
        assert uret.main(["TK-11", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--tavan", "ters", "--glb",
                          "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})
    klasor = tmp_path / "Modeller" / "prefabrik" / "TK-11"
    yol = klasor / "TK-11_rehber_modeli.ifc"
    assert yol.is_file(), (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")
    ifc_k = Counter(RI.kume(yol))
    iz_k = _iz_kumesi()
    assert sum(ifc_k.values()) == sum(iz_k.values()) == 510
    assert ifc_k == iz_k, {"yalnız IFC'de": dict(ifc_k - iz_k), "yalnız rehberde": dict(iz_k - ifc_k)}
    import ifcopenshell
    f = ifcopenshell.open(str(yol))
    assert len(f.by_type("IfcBuildingElementProxy")) == 511                    # 510 parça + temel plak
    assert len({e.GlobalId for e in f.by_type("IfcRoot")}) == len(f.by_type("IfcRoot"))
    import ifcopenshell.util.unit as UU
    assert UU.calculate_unit_scale(f) == 1.0                                  # birim metre
    import ifcopenshell.geom
    ayar = ifcopenshell.geom.settings()
    ayar.set("use-world-coords", True)
    temel = next(e for e in f.by_type("IfcBuildingElementProxy") if e.Name == "Temel plak")
    v = ifcopenshell.geom.create_shape(ayar, temel).geometry.verts
    xs, ys = v[0::3], v[1::3]
    assert 7.0 < max(xs) - min(xs) < 9.5 and 7.0 < max(ys) - min(ys) < 9.5     # temel plak metre ölçüsünde (ev 763 × 835,75 cm)
    # belirlenimli: aynı GLB'den ikinci IFC bayt bayt aynı
    ikinci = tmp_path / "ikinci.ifc"
    RI.yaz(klasor / "TK-11_model.glb", ikinci)
    assert ikinci.read_bytes() == yol.read_bytes()
    assert "Rehber IFC'si (BK-126, D-221): 510 parça" in (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")
