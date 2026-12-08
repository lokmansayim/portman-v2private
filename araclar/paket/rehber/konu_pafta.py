"""BK-128 (D-223) eki · Konu konu montaj paftası: rehberin IFC'sinden mühendis paftası düzeninde konu sayfaları.

Lokman, 8 Aralık 2026 07:25:22 UTC, kart "Konu konu, adım sayfaları da kalsın" (soru: "Montaj paftası mühendis paftası gibi
konu konu mu olsun?"); örnek mühendisin "Saray7TekEvMontaj Paftalari.pdf"i (pano montajı, tavan omegası, makas ve dere, aşık,
çatı kaplaması). Makas ve dere sayfasının eskizine 07:27:26 UTC "Evet Uygundur bu eskiz" (proje dosyaları
`Mihenk_63/2026-12-08_montaj_paftasi_konu_konu_ESKIZ/`).

Sayfa: solda üstten düz çizim (konunun parçaları renkli, duvarlar gri, saçak sınırı mor kesik çizgi), her parçanın üstünde
boyu (makaslarda MK numarası, panoda ve doğramada kart kodu); sağda "kart, parça, boy, adet" tablosu. Makas sayfasında makas
aralıkları ölçü zinciriyle ve makas listesi. Boy: parçanın kendi ana ekseni boyunca en uzun ölçüsü (eğimli sacta eğim boyunca).
Hakem: rehberin her parçası tek bir konu sayfasında; her sayfanın (kart, parça) sayımı rehberin izindeki o adımlarla aynı
(`testler/paket/test_bk128_pafta_rehberden.py`). Adım sayfaları (`pafta.py`) aynen durur.

    python -m araclar.paket.rehber.konu_pafta <rehber_modeli.ifc> <çıktı.pdf|çıktı.dxf> [--baslik "63 m²"]

DXF (Lokman, 8 Aralık 2026 07:54:45 UTC: "mühendise yardımcı olması için yine DXF olarak aynı mühendisinki gibi montaj paftası üret
montaj rehberi ve montaj paftasını kıyaslarız"): aynı sayfalar AutoCAD'de düzenlenebilir; her parça ayrı kapalı çizgi, konu başına katman.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from araclar.paket.rehber.pafta import oku

# (başlık, montaj adımları, ek süzgeç). Her adım tam olarak bir sayfaya düşer.
SAYFALAR = [
    ("PANO MONTAJ PLANI", (1, 2, 3, 4, 5, 6)),
    ("DUVAR VE SAÇAK OMEGASI YERLEŞİM PLANI", (7,)),
    ("MAKAS VE DERE YERLEŞİM PLANI", (8, 16)),
    ("TAVAN OMEGASI YERLEŞİM PLANI", (10,)),
    ("TAVAN ALÇIPANI VE ÇATI İZOLASYONU", (11, 12)),
    ("AŞIK YERLEŞİM PLANI", (13,)),
    ("OSB VE NEM BARİYERİ", (14,)),
    ("BAŞ MAKAS, SAÇAK VE ALIN SACLARI", (9, 15, 17, 19)),
    ("ÇATI KAPLAMASI YERLEŞİM PLANI", (18,)),
    ("KAPI VE PENCERE YERLEŞİM PLANI", (20,)),
]
RENKLER = [(0.0, 0.72, 0.83), (0.85, 0.3, 0.75), (0.95, 0.55, 0.1), (0.3, 0.5, 0.95), (0.2, 0.65, 0.3),
           (0.85, 0.25, 0.2), (0.55, 0.4, 0.8), (0.6, 0.5, 0.25), (0.15, 0.55, 0.55), (0.45, 0.45, 0.45)]
DUVAR, SACAK = (0.9, 0.9, 0.9), (0.75, 0.3, 0.75)
SATIR = 52
ETIKET_KOD = {"PANO MONTAJ PLANI", "KAPI VE PENCERE YERLEŞİM PLANI"}


def _zarf(pts: np.ndarray) -> np.ndarray:
    """2B noktaların dış zarfı (Andrew'un monoton zinciri)."""
    pts = np.unique(np.round(pts, 2), axis=0)
    if len(pts) < 3:
        return pts
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    alt, ust = [], []
    for q in pts:
        while len(alt) >= 2 and cr(alt[-2], alt[-1], q) <= 0:
            alt.pop()
        alt.append(q)
    for q in pts[::-1]:
        while len(ust) >= 2 and cr(ust[-2], ust[-1], q) <= 0:
            ust.pop()
        ust.append(q)
    return np.array(alt[:-1] + ust[:-1])


def olc(p: dict) -> dict:
    """Parçanın cm cinsinden ölçüleri: boy (ana eksen), ana eksen yönü (planda), üstten zarf, orta nokta."""
    v = p["T"].reshape(-1, 3) * 100.0
    m = v.mean(0)
    w, V = np.linalg.eigh(np.cov((v - m).T))
    q = (v - m) @ V
    d = q.max(0) - q.min(0)
    eks = V[:, int(np.argmax(d))]
    o = sorted(d, reverse=True)
    return {"boy": round(float(o[0]) * 2) / 2, "ince": o[0] > 4 * max(o[1], 1e-6), "yon": eks[:2], "zarf": _zarf(v[:, :2]),
            "orta": v[:, :2].mean(0), "z": float(v[:, 2].max()), "min": v.min(0), "max": v.max(0)}


def _cm(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _makaslar(S: list[dict]) -> list[dict]:
    """Makas sayfasının numara sırası: paralel makaslar soldan sağa, kısa makaslar önden arkaya, çapraz, kubbe."""
    m = [s for s in S if s["p"]["adim"] == 8]
    grup = lambda s: 0 if s["p"]["ad"].startswith(("Makas", "Cumba")) else 1 if s["p"]["ad"].startswith("Kısa") \
        else 2 if s["p"]["ad"].startswith("Çapraz") else 3
    return sorted(m, key=lambda s: (grup(s), s["orta"][0] if grup(s) == 0 else s["orta"][1], s["orta"][0]))


def sayfa_satirlari(S: list[dict]) -> list[tuple[str, str, float, int]]:
    c = Counter((s["p"]["kod"], s["p"]["ad"], s["boy"]) for s in S)
    return [(k, a, b, n) for (k, a, b), n in sorted(c.items(), key=lambda t: (t[0][0] == "", t[0][0], t[0][1], -t[0][2]))]


def _hazirla(P: list[dict]):
    """Parçaların ölçüleri, duvar panoları, saçak sınırı ve dış ölçü (dolu panolardan; pencere kasası taşmaz)."""
    hepsi = [dict(olc(p), p=p) for p in P]
    duvar = [s for s in hepsi if 2 <= s["p"]["adim"] <= 5]
    dv = np.vstack([np.vstack([s["min"][:2], s["max"][:2]]) for s in duvar if s["p"]["kod"] in ("D-01", "I-01")])
    sac = np.vstack([s["zarf"] for s in hepsi if s["p"]["adim"] >= 0])
    return hepsi, duvar, (*sac.min(0), *sac.max(0)), (*dv.min(0), *dv.max(0))


def _etiket(s: dict, ad: str, mk: dict) -> str:
    """Parçanın üstündeki yazı: makasta MK numarası, panoda ve doğramada kart kodu, öteki parçada boyu (cm)."""
    if id(s) in mk:
        yazi = mk[id(s)]
    elif ad in ETIKET_KOD:
        yazi = s["p"]["kod"]
    elif s["ince"] or s["boy"] >= 100:
        yazi = _cm(s["boy"])
    else:
        yazi = ""
    return yazi if yazi and s["boy"] >= 15 else ""


def _aci(s: dict) -> float:
    a = float(np.degrees(np.arctan2(s["yon"][1], s["yon"][0]))) if np.hypot(*s["yon"]) > 0.3 else 0.0
    return (a + 90) % 180 - 90


def dxf(ifc: Path, cikti: Path, baslik: str = "") -> dict:
    """Konu sayfalarının düzenlenebilir DXF'i (AutoCAD; birim cm): sayfalar model alanında yan yana, her parça ayrı kapalı çoklu çizgi.
    Katmanlar: `<NN>_<konu>` parçalar, `<NN>_YAZI` boy ve MK yazıları, `DUVAR` gri pano zemini, `SACAK` saçak sınırı, `OLCU` ölçüler,
    `TABLO` kart, parça, boy, adet tablosu, `BASLIK`. Çıktı belirlenimli (zaman damgası, GUID ve CLASSES sırası sabit)."""
    import ezdxf
    eski = ezdxf.options.write_fixed_meta_data_for_testing
    ezdxf.options.write_fixed_meta_data_for_testing = True          # belge kurulmadan önce: oluşturma damgası da sabit
    try:
        return _dxf(ifc, cikti, baslik)
    finally:
        ezdxf.options.write_fixed_meta_data_for_testing = eski


def _dxf(ifc: Path, cikti: Path, baslik: str) -> dict:
    import ezdxf
    hepsi, duvar, (x0, y0, x1, y1), (dx0, dy0, dx1, dy1) = _hazirla(oku(ifc))
    doc = ezdxf.new("R2018", setup=True)
    doc.units = 5                                                   # cm
    doc.header["$INSUNITS"] = 5
    doc.header["$MEASUREMENT"] = 1
    for ad_, renk in (("DUVAR", 8), ("SACAK", 6), ("OLCU", 7), ("TABLO", 7), ("BASLIK", 7)):
        doc.layers.add(ad_, color=renk)
    doc.layers.get("SACAK").dxf.linetype = "DASHED"
    ds = doc.dimstyles.new("PORTMAN_CM")                            # cm çiziminde okunur ölçü: yazı 8 cm, ok 5 cm, virgül, gereksiz sıfır yok
    for k, v in dict(dimtxt=8, dimasz=5, dimexo=2, dimexe=3, dimgap=2, dimdec=2, dimdsep=ord(","), dimzin=8, dimtad=1, dimtih=0, dimtoh=0).items():
        ds.dxf.set(k, v)
    msp = doc.modelspace()
    gen = (x1 - x0) + 900                                           # bir sayfanın kapladığı genişlik (çizim + tablo)
    ozet = []
    for no, (ad, adimlar) in enumerate(SAYFALAR, 1):
        ox = (no - 1) * gen - x0
        oy = -y0
        T = lambda p: (float(p[0] + ox), float(p[1] + oy))
        S = [s for s in hepsi if s["p"]["adim"] in adimlar]
        kat = f"{no:02d}_" + re.sub(r"[^A-Z0-9]+", "_", ad.translate(str.maketrans("ÇĞİÖŞÜ", "CGIOSU"))).strip("_")
        doc.layers.add(kat, color=no % 7 + 1)
        doc.layers.add(f"{no:02d}_YAZI", color=7)
        if ad != "PANO MONTAJ PLANI":
            for s in duvar:
                msp.add_lwpolyline([T(q) for q in s["zarf"]], close=True, dxfattribs={"layer": "DUVAR"})
        msp.add_lwpolyline([T(q) for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], close=True, dxfattribs={"layer": "SACAK"})
        mk = {id(s): f"MK{i:02d}" for i, s in enumerate(_makaslar(S), 1)}
        for s in S:
            msp.add_lwpolyline([T(q) for q in s["zarf"]], close=True, dxfattribs={"layer": kat})
            y = _etiket(s, ad, mk)
            if y:
                msp.add_text(y, height=8 if id(s) in mk else 5, rotation=_aci(s),
                             dxfattribs={"layer": f"{no:02d}_YAZI"}).set_placement(T(s["orta"]), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
        # dış ölçü
        msp.add_linear_dim(base=T((dx0, y0 - 70)), p1=T((dx0, dy0)), p2=T((dx1, dy0)), dxfattribs={"layer": "OLCU"}, dimstyle="PORTMAN_CM").render()
        msp.add_linear_dim(base=T((x1 + 85, dy0)), p1=T((dx1, dy0)), p2=T((dx1, dy1)), angle=90, dxfattribs={"layer": "OLCU"}, dimstyle="PORTMAN_CM").render()
        if ad.startswith("MAKAS"):
            M = _makaslar(S)
            par = [s for s in M if s["p"]["ad"].startswith(("Makas", "Cumba"))]
            xs = [x0] + [float(s["orta"][0]) for s in par] + [x1]
            for u, w in zip(xs, xs[1:]):
                if w - u >= 1:
                    msp.add_linear_dim(base=T((u, y0 - 30)), p1=T((u, y0)), p2=T((w, y0)), dxfattribs={"layer": "OLCU"}, dimstyle="PORTMAN_CM").render()
            kisa = [s for s in M if s["p"]["ad"].startswith("Kısa")]
            if kisa:
                ys = [float(par[-1]["min"][1]) if par else y0] + [float(s["orta"][1]) for s in kisa] + [y1]
                for u, w in zip(ys, ys[1:]):
                    if w - u >= 1:
                        msp.add_linear_dim(base=T((x1 + 35, u)), p1=T((x1, u)), p2=T((x1, w)), angle=90, dxfattribs={"layer": "OLCU"}, dimstyle="PORTMAN_CM").render()
        # başlık ve tablo
        msp.add_text(f"{baslik} · MONTAJ PAFTASI {no} / {len(SAYFALAR)} · {ad}".strip(" ·"), height=22,
                     dxfattribs={"layer": "BASLIK"}).set_placement(T((x0, y1 + 60)))
        tx, ty = x1 + 160, y1
        satir = sayfa_satirlari(S)
        if ad.startswith("MAKAS"):
            for s in _makaslar(S):
                msp.add_text(f"{mk[id(s)]}   {s['p']['kod'] or '—'}   {re.sub(r' · K-MKS-' + r'[0-9]+', '', s['p']['ad'])}   {_cm(s['boy'])} cm",
                             height=8, dxfattribs={"layer": "TABLO"}).set_placement(T((tx, ty)))
                ty -= 14
            ty -= 14
        msp.add_text("KART   PARÇA   BOY (cm)   ADET", height=9, dxfattribs={"layer": "TABLO"}).set_placement(T((tx, ty)))
        for k, a, b, n in satir:
            ty -= 13
            msp.add_text(f"{k or 'kart yok'}   {a}   {_cm(b)}   {n}", height=7, dxfattribs={"layer": "TABLO"}).set_placement(T((tx, ty)))
        ty -= 20
        msp.add_text(f"Bu sayfada {len(S)} parça", height=10, dxfattribs={"layer": "TABLO"}).set_placement(T((tx, ty)))
        ozet.append({"sayfa": no, "ad": ad, "katman": kat, "parca": len(S)})
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    sinif = sorted(doc.classes.classes.items(), key=lambda t: str(t[0]))   # CLASSES sırası küme sırasına bağlı kalmasın
    doc.classes.classes.clear()
    doc.classes.classes.update(sinif)
    doc.saveas(str(cikti))
    return {"sayfa": len(SAYFALAR), "parca": sum(x["parca"] for x in ozet), "sayfalar": ozet}


def yaz(ifc: Path, cikti: Path, baslik: str = "") -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Polygon
    plt.rcParams["pdf.fonttype"] = 42
    hepsi, duvar, (x0, y0, x1, y1), (dx0, dy0, dx1, dy1) = _hazirla(oku(ifc))
    ozet = []
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(str(cikti), metadata={"CreationDate": None, "Creator": "Portman", "Producer": None}) as pdf:
        for no, (ad, adimlar) in enumerate(SAYFALAR, 1):
            S = [s for s in hepsi if s["p"]["adim"] in adimlar]
            fig = plt.figure(figsize=(16.54, 11.69))                    # A3 yatay
            ax = fig.add_axes([0.03, 0.08, 0.6, 0.84])
            ax.set_aspect("equal")
            ax.axis("off")
            if ad != "PANO MONTAJ PLANI":
                for s in duvar:
                    ax.add_patch(Polygon(s["zarf"], closed=True, fc=DUVAR, ec=(0.7, 0.7, 0.7), lw=0.3))
            ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], "--", color=SACAK, lw=0.6)
            kodlar = sorted({(s["p"]["kod"], s["p"]["ad"]) for s in S})
            renk = {k: RENKLER[i % len(RENKLER)] for i, k in enumerate(kodlar)}
            mk = {id(s): f"MK{i:02d}" for i, s in enumerate(_makaslar(S), 1)}
            for s in sorted(S, key=lambda s: s["z"]):
                ax.add_patch(Polygon(s["zarf"], closed=True, fc=renk[(s["p"]["kod"], s["p"]["ad"])], ec=(0, 0, 0, 0.6), lw=0.3, alpha=0.9))
            for s in S:
                yazi = _etiket(s, ad, mk)
                if not yazi:
                    continue
                aci = _aci(s)
                if id(s) in mk:                                         # makas numarası makasın yanında, okunur boyda
                    ax.text(s["orta"][0] - 5, s["orta"][1] + 6, yazi, rotation=aci, ha="right" if abs(aci) > 45 else "center",
                            va="center" if abs(aci) > 45 else "bottom", fontsize=8, color=(0.55, 0, 0.55), clip_on=True)
                else:
                    ax.text(*s["orta"], yazi, rotation=aci, rotation_mode="anchor", ha="center", va="center", fontsize=5.5, clip_on=True)
            if ad.startswith("MAKAS"):
                _makas_olcusu(ax, _makaslar(S), x0, y0, x1, y1)
            ax.annotate("", (dx0, y0 - 70), (dx1, y0 - 70), arrowprops=dict(arrowstyle="<->", lw=0.5))
            ax.text((dx0 + dx1) / 2, y0 - 74, _cm(dx1 - dx0), ha="center", va="top", fontsize=8)
            ax.annotate("", (x1 + 85, dy0), (x1 + 85, dy1), arrowprops=dict(arrowstyle="<->", lw=0.5))
            ax.text(x1 + 89, (dy0 + dy1) / 2, _cm(dy1 - dy0), rotation=90, ha="left", va="center", fontsize=8)
            ax.set_xlim(x0 - 60, x1 + 110)
            ax.set_ylim(y0 - 100, y1 + 30)
            fig.text(0.03, 0.95, f"{baslik} · MONTAJ PAFTASI {no} / {len(SAYFALAR)} · {ad}".strip(" ·"), fontsize=17, weight="bold")
            fig.text(0.03, 0.035, "Ölçüler cm. Parçanın üstündeki sayı boyudur (eğimli parçada eğim boyunca). Mor kesik çizgi saçak "
                     "sınırı, gri duvar panoları. Montaj adımları: " + ", ".join(map(str, adimlar)) + ". Kaynak: montaj rehberi (rehber_modeli.ifc).",
                     fontsize=9)
            T = sayfa_satirlari(S)
            _tablo(fig, T, [(mk[id(s)], s["p"]["kod"], s["p"]["ad"], s["boy"]) for s in _makaslar(S)] if ad.startswith("MAKAS") else None)
            pdf.savefig(fig)
            plt.close(fig)
            ozet.append({"sayfa": no, "ad": ad, "adimlar": list(adimlar), "parca": len(S),
                         "satir": [[k, a, b, n] for k, a, b, n in T]})
    return {"sayfa": len(SAYFALAR), "parca": sum(x["parca"] for x in ozet), "sayfalar": ozet}


def _makas_olcusu(ax, M: list[dict], x0, y0, x1, y1) -> None:
    """Makas aralıkları: paralel makasların ortaları altta, kısa makasların ortaları sağda."""
    def zincir(ns, sabit, yatay):
        for u, w in zip(ns, ns[1:]):
            if w - u < 1:
                continue
            if yatay:
                ax.annotate("", (u, sabit), (w, sabit), arrowprops=dict(arrowstyle="<->", lw=0.5, shrinkA=0, shrinkB=0))
                ax.text((u + w) / 2, sabit - 4, _cm(w - u), ha="center", va="top", fontsize=7)
            else:
                ax.annotate("", (sabit, u), (sabit, w), arrowprops=dict(arrowstyle="<->", lw=0.5, shrinkA=0, shrinkB=0))
                ax.text(sabit + 4, (u + w) / 2, _cm(w - u), ha="left", va="center", rotation=90, fontsize=7)
    par = [s for s in M if s["p"]["ad"].startswith(("Makas", "Cumba"))]
    kisa = [s for s in M if s["p"]["ad"].startswith("Kısa")]
    zincir([x0] + [float(s["orta"][0]) for s in par] + [x1], y0 - 30, True)
    if kisa:
        zincir([float(par[-1]["min"][1]) if par else y0] + [float(s["orta"][1]) for s in kisa] + [y1], x1 + 35, False)


def _tablo(fig, T, makas) -> None:
    x, y = 0.655, 0.905
    if makas:
        fig.text(x, y, "Makas listesi", fontsize=12, weight="bold")
        y -= 0.025
        for no, kod, ad, boy in makas:
            fig.text(x, y, no, fontsize=8.5, color=(0.55, 0, 0.55))
            fig.text(x + 0.04, y, kod or "—", fontsize=8.5)
            fig.text(x + 0.085, y, re.sub(r" · K-MKS-\d+", "", ad)[:40], fontsize=8.5)
            fig.text(x + 0.33, y, _cm(boy), fontsize=8.5, ha="right")
            y -= 0.0155
        y -= 0.02
    fig.text(x, y, "Kart", fontsize=11, weight="bold")
    fig.text(x + 0.05, y, "Parça", fontsize=11, weight="bold")
    fig.text(x + 0.29, y, "Boy (cm)", fontsize=11, weight="bold", ha="right")
    fig.text(x + 0.33, y, "Adet", fontsize=11, weight="bold", ha="right")
    satir = T if len(T) <= SATIR else T[:SATIR - 1]
    for kod, ad, boy, n in satir:
        y -= 0.0155
        fig.text(x, y, kod or "kart yok", fontsize=8.5)
        fig.text(x + 0.05, y, ad[:50], fontsize=8.5)
        fig.text(x + 0.29, y, _cm(boy), fontsize=8.5, ha="right")
        fig.text(x + 0.33, y, str(n), fontsize=8.5, ha="right")
    if len(T) > len(satir):
        y -= 0.0185
        kalan = T[len(satir):]
        fig.text(x, y, f"… {len(kalan)} satır daha ({sum(t[3] for t in kalan)} parça)", fontsize=8.5, style="italic")
    y -= 0.03
    fig.text(x, y, f"Bu sayfada {sum(t[3] for t in T)} parça", fontsize=12, weight="bold")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ifc", type=Path)
    ap.add_argument("cikti", type=Path)
    ap.add_argument("--baslik", default="")
    a = ap.parse_args(argv)
    r = dxf(a.ifc, a.cikti, a.baslik) if a.cikti.suffix.lower() == ".dxf" else yaz(a.ifc, a.cikti, a.baslik)
    print(json.dumps({"sayfa": r["sayfa"], "parca": r["parca"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
