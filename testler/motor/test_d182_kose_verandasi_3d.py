"""BK-98 (D-182): köşe verandasının cumbası 3D'de (IFC), makaslar 62 m² montaj rehberindeki gibi. Lokman: kart 29 Kasım 2026 10:45:51 UTC
"Eskizdeki gibi"; 10:46:32 ve 10:50:12 (62 m² rehberi); kart 10:55:51 "Eskiz r02 gibi". Hakem (kart 11:02:41 "Önerdiğin gibi"): dört kıyas,
eşikler kural dosyasında (`kurallar/yerlesim/prefabrik.json › kose_verandasi_cumba_makasi › hakem`). Hedef örnek
`testler/motor/veri/D182_kose_verandasi_3d_beklenen.json`."""
from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path

import numpy as np
import pytest

from motor import cati_prefabrik as CP
from motor import geometry as G
from motor import ifc_uret
from motor import prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
VERI = Path(__file__).resolve().parent / "veri"
HEDEF = json.loads((VERI / "D182_kose_verandasi_3d_beklenen.json").read_text(encoding="utf-8"))
HAKEM = json.loads((KOK / "kurallar/yerlesim/prefabrik.json").read_text(encoding="utf-8"))["kurallar"]["kose_verandasi_cumba_makasi"]["hakem"]
EVLER = sorted(HEDEF["evler"])


def _ie(ev: str) -> dict:
    return json.loads((VERI / f"{ev}.json").read_text(encoding="utf-8"))


_KOSU: dict = {}


def _kos(ev: str, tmp_path_factory) -> dict:
    """Evin 3D modeli bir kez kurulur: özet, IFC dosyası, çizimdeki çatı, liste parçaları."""
    if ev not in _KOSU:
        yol = tmp_path_factory.mktemp(ev) / "m.ifc"
        ie = _ie(ev)
        with contextlib.redirect_stdout(io.StringIO()):
            oz = ifc_uret.uret(copy.deepcopy(ie), yol)
            plan = G.kur(copy.deepcopy(ie))
            cati = CP.cati(plan, ie)
        _KOSU[ev] = {"oz": oz, "ifc": yol, "cati": cati}
    return _KOSU[ev]


@pytest.mark.parametrize("ev", EVLER)
def test_hakem_1_cati_bicimi(ev, tmp_path_factory):
    """Çatının biçimi ön onay çizimindeki çatıyla: düzlemler aynı; her düzlemin köşesi 3D levhanın alt yüzünde ≤ eşik (mahya kotu ve
    saçak hattı bu köşelerdir)."""
    import ifcopenshell
    import ifcopenshell.geom as geom
    import ifcopenshell.util.element as ue
    k = _kos(ev, tmp_path_factory)
    f = ifcopenshell.open(str(k["ifc"]))
    s = geom.settings()
    s.set(s.USE_WORLD_COORDS, True)
    levha = {ue.get_psets(e)["PortatifEv_Kapsam"]["Duzlem"]: np.array(geom.create_shape(s, e).geometry.verts).reshape(-1, 3) * 100
             for e in f.by_type("IfcSlab") if "Duzlem" in ue.get_psets(e).get("PortatifEv_Kapsam", {})}
    assert sorted(levha) == sorted(d["ad"] for d in k["cati"]["duzlemler"])
    esik = HAKEM["cati_bicimi"]["esik_cm"]
    for d in k["cati"]["duzlemler"]:
        ox, oy = d["sacak"].get("x", 0.0), d["sacak"].get("y", 0.0)
        ux, uy = d["yukari"]
        z = lambda x, y: d["sacak_kotu"] + 10 + d["egim"] * ((x - ox) * ux + (y - oy) * uy)   # noqa: E731 (levhanın altı, `_cati_serit`)
        v = levha[d["ad"]]
        for x, y in d["plan"]:
            fark = np.sqrt((v[:, 0] - x) ** 2 + (v[:, 1] - y) ** 2 + (v[:, 2] - z(x, y)) ** 2).min()
            assert fark <= esik, f"{ev} {d['ad']} köşe ({x:g}, {y:g}): 3D levhadan {fark:.2f} cm"


@pytest.mark.parametrize("ev", EVLER)
def test_hakem_2_makas_sayisi_listeyle(ev, tmp_path_factory):
    """D-28: her çatı parçasında 3D makas adedi yükleme listesinin satırlarındakiyle tam eşit (havuz denetiminin sayımı)."""
    from araclar import havuz_denetimi as HD
    k = _kos(ev, tmp_path_factory)
    uc: dict = {}
    for m in k["oz"]["cati"]["makaslar"]:
        uc[m["parca"]] = uc.get(m["parca"], 0) + 1
    with contextlib.redirect_stdout(io.StringIO()):
        liste = HD.parca_makaslari(PL.is_emrinden(_ie(ev))["satirlar"])
    assert sorted(uc) == sorted(liste)
    assert all(abs(uc[p] - n) <= HAKEM["makas_sayisi"]["esik_adet"] for p, n in liste.items()), (uc, liste)


@pytest.mark.parametrize("ev", EVLER)
def test_hakem_3_makas_yeri(ev, tmp_path_factory):
    """Makasların parçası, rolü ve yeri onaylı eskiz r02'deki gibi (hedef örnek); yer farkı ≤ eşik; uyarı aynı."""
    c = _kos(ev, tmp_path_factory)["oz"]["cati"]
    h = HEDEF["evler"][ev]
    assert [(m["parca"], m["rol"]) for m in c["makaslar"]] == [(m["parca"], m["rol"]) for m in h["makaslar"]]
    assert all(abs(m["konum_cm"] - b["konum_cm"]) <= HAKEM["makas_yeri"]["esik_cm"] for m, b in zip(c["makaslar"], h["makaslar"]))
    assert c.get("uyari") == h["uyari"]


@pytest.mark.parametrize("ev", EVLER)
def test_hakem_4_havuz_kapisi(ev):
    """Havuz denetiminde hata yok (HD-05 kalktı); uyarı kabul."""
    from araclar import havuz_denetimi as HD
    r = HD.denetle_prefabrik(_ie(ev))
    hata = [b for b in r["bulgular"] if b["sinif"] == "hata"]
    assert len(hata) <= HAKEM["havuz_kapisi"]["esik_adet"], hata


def test_yer_kural_dosyasindan():
    """Yerler kural dosyasından (`kose_verandasi_yerleri`), 62 m² rehberindeki MKS10–12."""
    assert ifc_uret.kose_verandasi_yerleri() == [-34.0, 91.0, 191.0]


def test_sayi_tutmazsa_makas_yok(monkeypatch):
    """Liste kuralın yerlerinden çok makas yazarsa 3D cumbaya makas koymaz, uyarı verir (K16; yanlış makas kurulmaz)."""
    gercek = PL._capraz_cumba_catilari

    def bozuk(plan, ie):
        c, t = gercek(plan, ie)
        c[1] = {**c[1], "makas_adet": c[1]["makas_adet"] + 1}
        return c, t
    monkeypatch.setattr(PL, "_capraz_cumba_catilari", bozuk)
    ie = _ie("BK40_52m2")
    with contextlib.redirect_stdout(io.StringIO()):
        t = ifc_uret._cikintili_cumba_tanimi(G.kur(copy.deepcopy(ie)), ie)
    assert [p["ad"] for p in t["parcalar"]] == ["ana çatı"]
    assert any("listede 5 makas" in u for u in t["uyarilar"])
