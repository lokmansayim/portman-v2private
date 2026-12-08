"""BK-128 (D-223) · Montaj paftası rehberden: rehberin IFC'sinden (`ifc.py`, BK-126) her montaj adımına bir A3 yatay sayfa.

Lokman, 8 Aralık 2026 07:08:22 UTC, kart "Evet, bu biçimde" (soru: "Montaj paftası rehberden bu biçimde, her adıma bir sayfa olarak mı
üretilsin?"; eskiz proje dosyaları `Mihenk_63/2026-12-08_montaj_paftasi_rehberden_ESKIZ/`).
Sayfa: solda üstten görünüş (bu adımın parçaları renkli: kartlı kırmızı, kartsız turuncu; önceki adımlar gri; sonraki adımlar yok),
sağda kart, parça, adet tablosu ve adımın parça sayısı. Sayfa sırası rehberin adım sırası.
Hakem: her sayfanın tablosu rehberin izindeki o adımın (kod, ad) sayımıyla aynı (`testler/paket/test_bk128_pafta_rehberden.py`).
Çıktı belirlenimli: PDF'in oluşturma zamanı yazılmaz.

    python -m araclar.paket.rehber.pafta <rehber_modeli.ifc> <çıktı.pdf> [--baslik "63 m²"]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

PSET = "PortatifEv_Rehber"
GRI, ZEMIN = (0.86, 0.86, 0.86, 1.0), (0.93, 0.93, 0.93, 1.0)
KARTLI, KARTSIZ = (0.85, 0.25, 0.2, 1.0), (0.95, 0.6, 0.1, 1.0)
SATIR = 34                                              # bir sütundaki tablo satırı; fazlası ikinci sütuna


def oku(ifc: Path) -> list[dict]:
    """IFC'nin parçaları: adım, kod, ad, adım adı, üçgenler (dünya koordinatı, m). Temel plak adım −1."""
    import ifcopenshell
    import ifcopenshell.geom
    import ifcopenshell.util.element as UE
    f = ifcopenshell.open(str(ifc))
    ay = ifcopenshell.geom.settings()
    ay.set("use-world-coords", True)
    out = []
    for e in f.by_type("IfcBuildingElementProxy"):
        g = ifcopenshell.geom.create_shape(ay, e).geometry
        v = np.array(g.verts).reshape(-1, 3)
        p = UE.get_psets(e).get(PSET) or {}
        out.append({"adim": int(p.get("Adim", -1)), "kod": p.get("Kod") or "", "ad": p.get("Ad") or "", "adim_adi": p.get("AdimAdi") or "",
                    "T": v[np.array(g.faces).reshape(-1, 3)]})
    return out


def tablo(P: list[dict], adim: int) -> list[tuple[str, str, int]]:
    """Bir adımın (kart, parça, adet) satırları; kart sırasıyla, kartsızlar sonda."""
    c = Counter((p["kod"], p["ad"]) for p in P if p["adim"] == adim)
    return [(k, a, n) for (k, a), n in sorted(c.items(), key=lambda t: (t[0][0] == "", t[0][0], t[0][1]))]


def yaz(ifc: Path, cikti: Path, baslik: str = "") -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.collections import PolyCollection
    plt.rcParams["pdf.fonttype"] = 42
    P = oku(ifc)
    adimlar = sorted({p["adim"] for p in P if p["adim"] >= 0})
    xy = np.vstack([p["T"].reshape(-1, 3) for p in P])[:, :2]
    (x0, y0), (x1, y1) = xy.min(0) - 0.3, xy.max(0) + 0.3
    ozet = []
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(str(cikti), metadata={"CreationDate": None, "Creator": "Portman", "Producer": None}) as pdf:
        for st in adimlar:
            fig = plt.figure(figsize=(16.54, 11.69))                    # A3 yatay
            ax = fig.add_axes([0.03, 0.07, 0.6, 0.84])
            ax.set_aspect("equal")
            ax.axis("off")
            pol, renk, z = [], [], []
            for p in P:
                if p["adim"] > st:
                    continue
                c = ZEMIN if p["adim"] < 0 else GRI if p["adim"] < st else KARTLI if p["kod"] else KARTSIZ
                for t in p["T"]:
                    if abs((t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[1, 1] - t[0, 1]) * (t[2, 0] - t[0, 0])) < 1e-9:
                        continue                                        # üstten bakışta çizgi olan yüz
                    pol.append(t[:, :2])
                    renk.append(c)
                    z.append(t[:, 2].max() + (100.0 if p["adim"] == st else 0.0))   # bu adımın parçası üstte görünür
            o = np.argsort(np.array(z), kind="stable")
            ax.add_collection(PolyCollection([pol[i] for i in o], facecolors=[renk[i] for i in o],
                                             edgecolors=[(0, 0, 0, 0.18) if renk[i] in (KARTLI, KARTSIZ) else (0, 0, 0, 0.05) for i in o], linewidths=0.2))
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
            aa = next(p["adim_adi"] for p in P if p["adim"] == st)
            fig.text(0.03, 0.95, f"{baslik} · MONTAJ PAFTASI · Adım {st} / {adimlar[-1]}: {aa}".strip(" ·"), fontsize=18, weight="bold")
            fig.text(0.03, 0.03, "Üstten görünüş. Kırmızı: bu adımın kartlı parçası · turuncu: kartsız parça · gri: önceki adımlar. "
                     "Kaynak: montaj rehberinin parçaları (rehber_modeli.ifc).", fontsize=10)
            T = tablo(P, st)
            for k, (s0, s1) in enumerate(((0, SATIR), (SATIR, 2 * SATIR))):
                parca = T[s0:s1]
                if not parca:
                    break
                bx = 0.655 + k * 0.17 if len(T) > SATIR else 0.655
                gen = 0.165 if len(T) > SATIR else 0.32
                y = 0.90
                for x, t, ha in ((bx, "Kart", "left"), (bx + 0.055, "Parça", "left"), (bx + gen, "Adet", "right")):
                    fig.text(x, y, t, fontsize=12, weight="bold", ha=ha)
                for kod, ad, n in parca:
                    y -= 0.023
                    fig.text(bx, y, kod or "kart yok", fontsize=9.5)
                    fig.text(bx + 0.055, y, ad if len(T) <= SATIR else ad[:30], fontsize=9.5)
                    fig.text(bx + gen, y, str(n), fontsize=9.5, ha="right")
            n = sum(t[2] for t in T)
            fig.text(0.655, 0.90 - 0.023 * (min(len(T), SATIR) + 2), f"Bu adımda {n} parça", fontsize=12, weight="bold")
            pdf.savefig(fig)
            plt.close(fig)
            ozet.append({"adim": st, "ad": aa, "parca": n, "satir": [list(t) for t in T]})
    return {"sayfa": len(adimlar), "parca": sum(x["parca"] for x in ozet), "adimlar": ozet}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ifc", type=Path)
    ap.add_argument("cikti", type=Path)
    ap.add_argument("--baslik", default="")
    a = ap.parse_args(argv)
    r = yaz(a.ifc, a.cikti, a.baslik)
    print(json.dumps({"sayfa": r["sayfa"], "parca": r["parca"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
