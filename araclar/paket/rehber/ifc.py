"""BK-126 (D-221) · Montaj rehberinden IFC: rehberin GLB'si (`glb.js`; her parça bir düğüm, extras: kod, ad, adim, adim_adi) → IFC4.

Lokman, 8 Aralık 2026 04:51:01 UTC kart "Evet, rehberden üretilsin": IFC bundan sonra rehberin parçalarından üretilir (63 m²'de 508 parça).
Her parça bir `IfcBuildingElementProxy`; geometri `IfcTriangulatedFaceSet` (dünya koordinatı, metre, z yukarı); özellik takımı
`PortatifEv_Rehber`: Kod, Ad, Adim, AdimAdi. Temel plak ayrı bir öğe olarak girer (adımı yok, Adim −1).
Hakem: IFC'deki (kod, ad, adım) çoklu kümesi rehberin izindeki (`iz.py` › parts: kod, ad, s) çoklu kümesine eşit (`testler/paket/test_bk126_ifc_rehberden.py`).
Çıktı belirlenimlidir: GlobalId parçanın sırasından ve kimliğinden türetilir, başlığın zamanı sabittir; aynı GLB bayt bayt aynı IFC'yi verir.

    python -m araclar.paket.rehber.ifc <model.glb> <çıktı.ifc> [--ad "63 m² ev"]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
PSET = "PortatifEv_Rehber"
TEMEL = "Temel plak"


def oku(yol: Path) -> tuple[dict, bytes]:
    b = Path(yol).read_bytes()
    if b[:4] != b"glTF":
        raise ValueError(f"GLB değil: {yol}")
    i, J, B = 12, None, b""
    while i < len(b):
        n, t = struct.unpack("<I4s", b[i:i + 8])
        c = b[i + 8:i + 8 + n]
        if t == b"JSON":
            J = json.loads(c)
        elif t == b"BIN\x00":
            B = c
        i += 8 + n
    return J, B


def _erisim(J: dict, B: bytes, k: int) -> np.ndarray:
    a = J["accessors"][k]
    v = J["bufferViews"][a["bufferView"]]
    o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    nc = NC[a["type"]]
    dt = np.dtype(CT[a["componentType"]])
    st = v.get("byteStride")
    if st and st != nc * dt.itemsize:
        return np.array([np.frombuffer(B, dt, nc, o + r * st) for r in range(a["count"])])
    x = np.frombuffer(B, dt, a["count"] * nc, o)
    return x.reshape(a["count"], nc) if nc > 1 else x


def _yerel(n: dict) -> np.ndarray:
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    T = np.eye(4)
    t = n.get("translation", [0, 0, 0])
    x, y, z, w = n.get("rotation", [0, 0, 0, 1])
    s = n.get("scale", [1, 1, 1])
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    T[:3, :3] = R * np.array(s)
    T[:3, 3] = t
    return T


def _ucgenler(J: dict, B: bytes, ni: int, M: np.ndarray, out: list) -> None:
    n = J["nodes"][ni]
    M = M @ _yerel(n)
    if "mesh" in n:
        for p in J["meshes"][n["mesh"]]["primitives"]:
            if p.get("mode", 4) != 4:                       # yalnız üçgen; çizgi ve nokta (kenar çizgileri) IFC'ye girmez
                continue
            P = _erisim(J, B, p["attributes"]["POSITION"]).astype(float)
            I = (_erisim(J, B, p["indices"]).astype(int).reshape(-1, 3) if "indices" in p
                 else np.arange(len(P)).reshape(-1, 3))
            out.append(((np.c_[P, np.ones(len(P))] @ M.T)[:, :3], I))
    for c in n.get("children", []):
        _ucgenler(J, B, c, M, out)


def parcalar(J: dict) -> list[tuple[int, np.ndarray, dict, str]]:
    """Sahnenin parça düğümleri (extras'ında `adim` olan) ve temel plak, GLB'deki sırayla: (düğüm, üst dönüşüm, extras, ad)."""
    out = []

    def gez(ni: int, M: np.ndarray) -> None:
        n = J["nodes"][ni]
        ex = n.get("extras") or {}
        if "adim" in ex or n.get("name") == TEMEL:
            out.append((ni, M, ex, n.get("name") or ""))
            return
        M2 = M @ _yerel(n)
        for c in n.get("children", []):
            gez(c, M2)
    for r in J["scenes"][J.get("scene", 0)]["nodes"]:
        gez(r, np.eye(4))
    return out


def _guid(*anahtar) -> str:
    import ifcopenshell.guid
    h = hashlib.sha1("|".join(map(str, anahtar)).encode("utf-8")).hexdigest()[:32]
    return ifcopenshell.guid.compress(h)


def yaz(glb: Path, cikti: Path, ad: str | None = None) -> dict:
    """GLB'den IFC4 yazar; sonuç: parça sayısı (temel plak hariç), temel plak var mı, üçgen sayısı."""
    import ifcopenshell
    import ifcopenshell.api

    J, B = oku(glb)
    pr_ad = ad or (J["scenes"][J.get("scene", 0)].get("name") or "")
    kok = J["scenes"][J.get("scene", 0)]["nodes"]
    ev = (J["nodes"][kok[0]].get("name") if kok else "") or "ev"
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    pr = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name=f"{ev} · montaj rehberi")
    # birim metre (glTF metredir); API'nin varsayılanı milimetre, geometri 1000 kat küçük okunurdu
    ifcopenshell.api.run("unit.assign_unit", f, units=[ifcopenshell.api.run("unit.add_si_unit", f, unit_type=t)
                                                     for t in ("LENGTHUNIT", "AREAUNIT", "VOLUMEUNIT")])
    ctx = ifcopenshell.api.run("context.add_context", f, context_type="Model")
    body = ifcopenshell.api.run("context.add_context", f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx)
    site = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcSite", name="Arsa")
    bina = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuilding", name=pr_ad or ev)
    kat = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="Zemin kat")
    ifcopenshell.api.run("aggregate.assign_object", f, relating_object=pr, products=[site])
    ifcopenshell.api.run("aggregate.assign_object", f, relating_object=site, products=[bina])
    ifcopenshell.api.run("aggregate.assign_object", f, relating_object=bina, products=[kat])
    urunler, ucgen, temel = [], 0, False
    for sira, (ni, M, ex, dugum) in enumerate(parcalar(J)):
        tri: list = []
        _ucgenler(J, B, ni, M, tri)
        if not tri:
            continue
        P = np.vstack([t[0] for t in tri])
        ofs = np.cumsum([0] + [len(t[0]) for t in tri[:-1]])
        I = np.vstack([t[1] + o for t, o in zip(tri, ofs)])
        P = np.c_[P[:, 0], -P[:, 2], P[:, 1]]               # glTF y yukarı → IFC z yukarı
        pl = f.createIfcCartesianPointList3D([tuple(round(float(v), 5) for v in p) for p in P])
        fs = f.createIfcTriangulatedFaceSet(pl, None, None, [tuple(int(v) + 1 for v in i) for i in I], None)
        rep = f.createIfcShapeRepresentation(body, "Body", "Tessellation", [fs])
        kod, pad = ex.get("kod") or "", ex.get("ad") or dugum
        adim = int(ex["adim"]) if "adim" in ex else -1
        temel = temel or (dugum == TEMEL and "adim" not in ex)
        e = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingElementProxy", name=f"{kod} {pad}".strip())
        e.ObjectType = pad
        e.Representation = f.createIfcProductDefinitionShape(None, None, [rep])
        ps = ifcopenshell.api.run("pset.add_pset", f, product=e, name=PSET)
        ifcopenshell.api.run("pset.edit_pset", f, pset=ps, properties={"Kod": kod, "Ad": pad, "Adim": adim, "AdimAdi": ex.get("adim_adi") or ""})
        urunler.append(e)
        ucgen += len(I)
    ifcopenshell.api.run("spatial.assign_container", f, relating_structure=kat, products=urunler)
    # belirlenimli çıktı: API'nin küme sırası (birim, içerik) kimliğe göre sıralanır; kimlikler sıradan, başlık zamanı sabit
    for ua in f.by_type("IfcUnitAssignment"):
        ua.Units = tuple(sorted(ua.Units, key=lambda x: x.id()))
    for rel in f.by_type("IfcRelContainedInSpatialStructure"):
        rel.RelatedElements = tuple(sorted(rel.RelatedElements, key=lambda x: x.id()))
    for rel in f.by_type("IfcRelAggregates"):
        rel.RelatedObjects = tuple(sorted(rel.RelatedObjects, key=lambda x: x.id()))
    for rel in f.by_type("IfcRelDefinesByProperties"):
        rel.RelatedObjects = tuple(sorted(rel.RelatedObjects, key=lambda x: x.id()))
    for k, ent in enumerate(f.by_type("IfcRoot")):
        ent.GlobalId = _guid(ev, k, ent.is_a(), getattr(ent, "Name", "") or "")
    for oh in f.by_type("IfcOwnerHistory"):
        oh.CreationDate = 0
    f.header.file_name.time_stamp = "2026-12-08T00:00:00"
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    f.write(str(cikti))
    return {"parca": len(urunler) - (1 if temel else 0), "temel_plak": temel, "ucgen": ucgen}


def kume(ifc: Path) -> list[tuple[str, str, int]]:
    """IFC'deki parçaların (kod, ad, adım) listesi, sıralı; temel plak hariç (hakem testi bunu rehberin iziyle kıyaslar)."""
    import ifcopenshell
    import ifcopenshell.util.element as UE
    out, f = [], ifcopenshell.open(str(ifc))                # dosya nesnesi döngü boyunca tutulur (yoksa öğeler düşer)
    for e in f.by_type("IfcBuildingElementProxy"):
        p = UE.get_psets(e).get(PSET) or {}
        if p.get("Adim", -1) < 0:
            continue
        out.append((p.get("Kod") or "", p.get("Ad") or "", int(p["Adim"])))
    return sorted(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("glb", type=Path)
    ap.add_argument("cikti", type=Path)
    ap.add_argument("--ad")
    a = ap.parse_args(argv)
    print(json.dumps(yaz(a.glb, a.cikti, a.ad), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
