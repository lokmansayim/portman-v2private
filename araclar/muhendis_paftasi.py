"""BK-130 (D-228) · Montaj paftası mühendis paftası düzeninde: montaj planı, tavan omega, makas ve dere, aşık, çatı kaplaması (DXF + PDF + PNG).

Lokman, 8 Aralık 2026 10:06:38 UTC "ben sana 63'ün DWG sini vereyim sen ona benzet bu şekilde olmaz", 10:07:29 UTC "sen buradan çalış
DXF olarak aynısını istiyoruz" (mühendisin 63 m² paftası "SARAY 7 TEK EV - R10"); kart 10:15:34 UTC "Evet, öteki sayfalar da böyle"
(aşık sayfası); kart 10:20:31 UTC "Onaylıyorum, kayda al" (soru: "63 m² montaj paftasının 5 sayfası bu düzende kayda girsin mi?").

Düzen mühendis paftasınındır: dış çerçeve; sağda üç kutulu sütun (başlığı kutunun alt kenarında); altta ortada pafta adı, sağda antet.
- Montaj planı: onaylı kat planının saha montaj planı (`motor.dxf_out`, rol MONTAJ; D-225 ile aynı çizim) + pano kodu + pano listesi.
- Tavan omega, makas ve dere: altlık aynı montaj planı (gri, yazısız); üstte rehberin parçaları eksen çizgisiyle ve gerçek boyuyla.
- Aşık, çatı kaplaması: çatı yukarıdan çizilmez. Her çatı yüzü ayrı ve açılmış çizilir: aşık doğrultusu plandaki gibi, eğim yönünde
  gerçek boy. Yüzler rehberin OSB levhalarından (normal + düzlem) kurulur; parça kendi doğrultusuna uyan en yakın yüze düşer.
Parçalar montaj rehberinin IFC'sinden (`araclar/paket/rehber/ifc.py`, D-221; `python -m araclar.paket <KOD> … --glb`). Rehberle
kat planı duvar panolarının kutusundan, merkezden oturur. Sayı kod üretir; yazılar kural dosyası yerine çizimin kendisinden okunur.

    python -m araclar.muhendis_paftasi <İş Emri> <rehber IFC> <çıktı klasörü> [--ad <gövde>]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import ezdxf
import numpy as np
from ezdxf import bbox as ebbox
from ezdxf.enums import TextEntityAlignment as TA

from araclar import montaj_paftasi as MP
from motor import geometry as G
from motor.dxf_out import Cizici
from motor.katalog import Katalog

SUT, ANT = 720.0, 170.0                       # sağ sütun genişliği, antet şeridi yüksekliği (cm; mühendis paftasının oranı)
ACILMA = 1.3                                  # açılmış çatı yüzleri evin merkezinden bu katla açılır
SAYFALAR = ("musteri_onay", "montaj_plani", "elektrik", "tavan_omega", "makas_ve_dere", "asik", "cati_kaplamasi")   # D-230: 1. sayfa antetli kağıtta
BASLIK = {"musteri_onay": "MÜŞTERİ ONAY PAFTASI", "elektrik": "ELEKTRİK YERLEŞİM PLANI", "montaj_plani": "MONTAJ PLANI", "tavan_omega": "TAVAN OMEGA YERLEŞİM PLANI", "makas_ve_dere": "MAKAS VE DERE YERLEŞİM PLANI",
          "asik": "AŞIK YERLEŞİM PLANI", "cati_kaplamasi": "ÇATI KAPLAMASI YERLEŞİM PLANI"}
LEVHA = (("L 4770", 400, 6), ("L 2430", 200, 4), ("L 1690", 130, 3))   # trapez sac: ad, en kısa gerçek boy (cm), renk


# --- rehber parçaları -------------------------------------------------------------------------------------------------------------
def parcalar(ifc_yolu: Path) -> list[dict]:
    """Rehber IFC'si → [{kod, ad, adim, V (köşeler, cm)}]; temel plak adım −1."""
    import ifcopenshell
    import ifcopenshell.geom
    f = ifcopenshell.open(str(ifc_yolu))
    ayar = ifcopenshell.geom.settings()
    ayar.set("use-world-coords", True)
    P = []
    for e in f.by_type("IfcBuildingElementProxy"):
        ps = {}
        for r in e.IsDefinedBy:
            if r.is_a("IfcRelDefinesByProperties"):
                for p in getattr(r.RelatingPropertyDefinition, "HasProperties", []) or []:
                    ps[p.Name] = p.NominalValue.wrappedValue if p.NominalValue else None
        v = np.array(ifcopenshell.geom.create_shape(ayar, e).geometry.verts, float).reshape(-1, 3) * 100.0
        P.append({"kod": ps.get("Kod") or "", "ad": ps.get("Ad") or e.Name or "", "adim": int(ps.get("Adim", -1)), "V": v})
    return P


def _eksen(v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    m = v.mean(0)
    w, V = np.linalg.eigh(np.cov((v - m).T))
    return m, V


def yuzler(P: list[dict]) -> list[dict]:
    """Çatı yüzleri OSB levhalarından: aynı normal (> 0,995) ve aynı düzlem (6 cm) bir yüzdür. d aşık doğrultusu (yatay), s eğim (yukarı)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    Y = []
    for p in (p for p in P if p["adim"] >= 0 and p["ad"].startswith("OSB")):
        m, V = _eksen(p["V"])
        n = V[:, 0] if V[2, 0] >= 0 else -V[:, 0]
        c = float(n @ m)
        for y in Y:
            if float(y["n"] @ n) > 0.995 and abs(y["c"] - c) < 6:
                y["p"].append(p); break
        else:
            Y.append({"n": n, "c": c, "p": [p]})
    for y in Y:
        n = y["n"]
        d = np.cross([0.0, 0.0, 1.0], [n[0], n[1], 0.0]) if np.hypot(n[0], n[1]) > 1e-6 else np.array([1.0, 0, 0])
        d = d / np.linalg.norm(d)
        s = np.cross(n, d)
        y["d"], y["s"] = d, (s if s[2] >= 0 else -s)
        poli = unary_union([Polygon(_uw(y, p["V"])).convex_hull.buffer(0.5) for p in y["p"]]).buffer(4).buffer(-4.5)
        y["poli"] = poli if poli.geom_type == "Polygon" else poli.convex_hull
        y["alan"] = sum(Polygon(_uw(y, p["V"])).convex_hull.area for p in y["p"]) / 1e4
    Y.sort(key=lambda y: (-round(y["alan"], 1), round(float(y["n"][0]), 2), round(float(y["n"][1]), 2)))
    return Y


def _uw(y: dict, v: np.ndarray) -> np.ndarray:
    return np.c_[v @ y["d"], v @ y["s"]]


def _yuz_dogrultu(Y, p, en_cok=25.0):
    """Doğrusal parça (aşık): doğrultusu yüzün d'sine uyan, içinde kalan en yakın düzlem."""
    from shapely.geometry import Point
    m, V = _eksen(p["V"])
    uz = V[:, 2]
    en = None
    for i, y in enumerate(Y):
        dz = abs(float(y["n"] @ m) - y["c"])
        if dz > en_cok or abs(float(uz @ y["d"])) < 0.9:
            continue
        if y["poli"].buffer(6).contains(Point(_uw(y, m[None])[0])) and (en is None or dz < en[0]):
            en = (dz, i)
    return None if en is None else en[1]


def _yuz_levha(Y, p):
    """Levha (sac, shingle): normali uyan en yakın düzlem."""
    m, V = _eksen(p["V"])
    n = V[:, 0] if V[2, 0] >= 0 else -V[:, 0]
    return min(range(len(Y)), key=lambda i: abs(float(Y[i]["n"] @ m) - Y[i]["c"]) + (0 if float(Y[i]["n"] @ n) > 0.98 else 1e3))


# --- çizim yardımcıları ----------------------------------------------------------------------------------------------------------
def _cm(x: float) -> str:
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def _aci(t) -> float:
    a = float(np.degrees(np.arctan2(t[1], t[0])))
    return (a + 90) % 180 - 90


class Sayfa:
    def __init__(self, doc):
        self.doc, self.msp = doc, doc.modelspace()
        for ad, r in (("PAFTA", 1), ("PAFTA_YAZI", 7), ("PARCA", 6), ("PARCA_YAZI", 6), ("OLCU", 7), ("CATI_YUZU", 7),
                      ("MAKAS", 4), ("DERE", 4), ("INIS", 4), ("PANO_KODU", 5)):
            if ad not in doc.layers:
                doc.layers.add(ad, color=r)
        doc.styles.get("Standard").dxf.font = "DejaVuSans.ttf"

    def yaz(self, t, p, h, al=TA.MIDDLE_CENTER, rot=0.0, L="PAFTA_YAZI", renk=None):
        e = self.msp.add_text(t, height=h, dxfattribs={"layer": L, "rotation": rot})
        e.set_placement(tuple(float(x) for x in p), align=al)
        if renk is not None:
            e.dxf.color = renk
        return e

    def ok(self, a, b, L="PARCA"):
        self.msp.add_line(tuple(a), tuple(b), dxfattribs={"layer": L})
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([-t[1], t[0]])
        for uc, yon in ((a, t), (b, -t)):
            self.msp.add_solid([tuple(uc), tuple(uc + yon * 8 + n * 2), tuple(uc + yon * 8 - n * 2)], dxfattribs={"layer": L})
        return t, n

    def cerceve(self, baslik: str, alt: str, sag: list[tuple[str, list[str]]]) -> list[float]:
        msp, L = self.msp, {"layer": "PAFTA"}
        bb = ebbox.extents(e for e in msp if e.dxftype() not in ("TEXT", "MTEXT"))      # yazı tipinden bağımsız
        cx0, cy0, cx1, cy1 = bb.extmin.x, bb.extmin.y, bb.extmax.x, bb.extmax.y
        w = max(cx1 - cx0 + 400, 2400.0); H = max(cy1 - cy0 + 520, 1900.0)
        x0 = cx0 - (w - (cx1 - cx0)) / 2; y0 = cy0 - (H - ANT - (cy1 - cy0)) / 2 - ANT
        x1, y1 = x0 + w + SUT, y0 + H
        sx = x1 - SUT

        def kutu(a, b, c, d):
            msp.add_lwpolyline([(a, b), (c, b), (c, d), (a, d)], close=True, dxfattribs=L)
        kutu(x0, y0, x1, y1); kutu(sx, y0 + ANT, x1, y1)
        kutu(sx - 130, y0, x1, y0 + ANT)
        msp.add_line((sx - 130, y0 + ANT / 2), (x1 - 360, y0 + ANT / 2), dxfattribs=L)
        msp.add_line((x1 - 360, y0), (x1 - 360, y0 + ANT), dxfattribs=L)
        self.yaz("ÇİZEN", (sx - 115, y0 + ANT / 4), 20, al=TA.MIDDLE_LEFT)
        self.yaz("Portman (Motor + montaj rehberi)", (sx + 60, y0 + ANT / 4), 16, al=TA.MIDDLE_LEFT)
        self.yaz("Üretim ve statik projesi değildir", (sx - 115, y0 + ANT * 3 / 4), 16, al=TA.MIDDLE_LEFT)
        self.yaz("PortatifEv", (x1 - 180, y0 + ANT / 2), 44)
        tx0 = (x0 + sx) / 2 - 400
        kutu(tx0, y0, tx0 + 800, y0 + 110)
        self.yaz(baslik, (tx0 + 400, y0 + 72), 30); self.yaz(alt, (tx0 + 400, y0 + 30), 18)
        top = y1
        for (ad, satirlar), h in zip(sag, (0.2, 0.45, 0.35)):
            bot = top - (y1 - y0 - ANT) * h
            msp.add_line((sx, bot), (x1, bot), dxfattribs=L)
            kutu(sx + SUT / 2 - 160, bot, sx + SUT / 2 + 160, bot + 55)
            self.yaz(ad, (sx + SUT / 2, bot + 27), 22)
            ty = top - 45
            for s in satirlar:
                self.yaz(s, (sx + 30, ty), 15, al=TA.MIDDLE_LEFT); ty -= 27
            top = bot
        return [x0, y0, x1, y1]


CATI_ADI = {"besik": "Beşik", "kirma": "Kırma", "tek_egim": "Tek eğim", "sundurma": "Tek eğim"}


def _cati_adi(ie: dict) -> str:
    c = ie.get("cati") or {}
    ad = CATI_ADI.get(c.get("tip", ""), c.get("tip", ""))
    ek = [t for t, k in (("cumba", "cumbalar"), ("çapraz cumba", "capraz_cumbalar")) if c.get(k)]
    return ad + (" + " + ", ".join(ek) if ek else "")


def _alt_baslik(ie: dict) -> str:
    t = ie.get("talep") or {}
    no, rev = ie.get("is_emri_no", ""), int(ie.get("revizyon", 1))
    return " · ".join(s for s in (t.get("musteri_adi", ""), f"{no} r{rev:02d}") if s)


def _montaj_altligi(ie: dict, gri: bool):
    plan = G.kur(ie)
    kat = Katalog()
    c = Cizici(plan, kat)
    c.ciz_plan(0.0, 0.0, "MONTAJ", "", "")
    if gri:
        for L in list(c.doc.layers):
            if L.dxf.name not in ("0", "Defpoints"):
                L.color = 8
        for e in list(c.msp):
            if e.dxf.layer in ("MONTAJ_OZEL_OLCU", "MONTAJ_YAZI") or (e.dxftype() in ("TEXT", "MTEXT") and e.dxf.layer.startswith("MONTAJ")):
                c.msp.delete_entity(e)
    return plan, kat, c.doc


def _plan_oteleme(plan, P) -> np.ndarray:
    """Rehber (cm) → kat planı: duvar panolarının (D-, I- kartlı; kubbe hariç) kutusu Motor'un pano kutusuna merkezden oturur."""
    mx0, my0, mx1, my1 = MP._duvar_kutusu(plan)
    W = np.vstack([p["V"] for p in P if re.match(r"^[DI]-", p["kod"]) and "Kubbe" not in p["ad"]])
    return np.array([(mx0 + mx1 - W[:, 0].min() - W[:, 0].max()) / 2, (my0 + my1 - W[:, 1].min() - W[:, 1].max()) / 2])


def _plan_ekseni(p, ot):
    v = p["V"][:, :2] + ot
    m = v.mean(0)
    w, V = np.linalg.eigh(np.cov((v - m).T))
    d = V[:, 1]
    q = (v - m) @ d
    return m + d * q.min(), m + d * q.max(), float(q.max() - q.min()), m


# --- sayfalar ----------------------------------------------------------------------------------------------------------------------
def musteri_onay(ie: dict, P: list[dict]):
    """Müşteri onay paftası antetli kağıtta (Örnek Şablon düzeni, `motor/genel/sablon_pafta.py`; bayi paftasının kağıdı): ortada ön onay
    çiziminin kat planı (Motor, M-02), sağda BİNA ÖZELLİKLERİ ve ÖZEL İSTEKLER, altta antet. Şablonun pt ölçüleri plana göre ölçeklenir."""
    import time
    from motor import sunum
    from motor.genel import sablon_pafta as SP
    plan = G.kur(ie)
    c = Cizici(plan, Katalog())
    c.ciz_plan(0.0, 0.0, "ANA", "", "")
    S = Sayfa(c.doc)
    msp = S.msp
    bb = ebbox.extents(e for e in msp if e.dxftype() not in ("TEXT", "MTEXT"))
    pw, ph = bb.extmax.x - bb.extmin.x, bb.extmax.y - bb.extmin.y
    a0, b0, a1, b1 = SP.ANA
    k = max(pw / ((a1 - a0) * 0.86), ph / ((b1 - b0) * 0.86))          # cm / pt
    ox = (bb.extmin.x + bb.extmax.x) / 2 - (a0 + a1) / 2 * k
    oy = (bb.extmin.y + bb.extmax.y) / 2 + (b0 + b1) / 2 * k
    q = lambda x, yd: (ox + x * k, oy - yd * k)
    L = {"layer": "PAFTA"}

    def kutu(r, lw=None):
        x0, y0, x1, y1 = r
        msp.add_lwpolyline([q(x0, y0), q(x1, y0), q(x1, y1), q(x0, y1)], close=True, dxfattribs=L)

    def cizgi(x0, y0, x1, y1):
        msp.add_line(q(x0, y0), q(x1, y1), dxfattribs=L)

    def yaz(x, yd, t, pt, renk=None, al=TA.MIDDLE_LEFT):
        S.yaz(t, q(x, yd), pt * k * 0.72, al=al, renk=renk)

    oz, diger = sunum.ozellikler(ie, sunum.sayimlar(plan))
    oz["Çatı Şekli"] = _cati_adi(ie)
    say = sunum.sayimlar(plan)
    kutu(SP.DIS); kutu(SP.ANA); kutu(SP.OZELLIK)
    yaz((SP.OZELLIK[0] + SP.OZELLIK[2]) / 2, 23.0, "BİNA ÖZELLİKLERİ", 10.9, renk=1, al=TA.MIDDLE_CENTER)
    adim = (SP.OZELLIK[3] - SP.OZELLIK_BASLIK_ALT) / len(SP.OZELLIK_SIRASI)
    for i, ad in enumerate(SP.OZELLIK_SIRASI):
        yt = SP.OZELLIK_BASLIK_ALT + i * adim
        cizgi(SP.OZELLIK[0], yt, SP.OZELLIK[2], yt)
        yaz(695.0, yt + adim / 2, ad, 6.4)
        v = str(oz.get(ad, "..."))
        if len(v) <= 15:
            yaz(765.0, yt + adim / 2, v, 7.0)
        else:                                                        # uzun değer iki satıra bölünür, küçülmez
            sp = [i for i, ch in enumerate(v) if ch == " "]
            i = min(sp, key=lambda j: abs(j - len(v) / 2)) if sp else len(v) // 2
            for j, parca in enumerate((v[:i].strip(), v[i:].strip())):
                yaz(765.0, yt + adim / 2 + (j - 0.5) * 7.0, parca, 5.6 if max(i, len(v) - i) <= 21 else 4.8)
    cizgi(SP.OZELLIK_BOLME, SP.OZELLIK_BASLIK_ALT, SP.OZELLIK_BOLME, SP.OZELLIK[3])
    kutu(SP.ISTEK)
    yaz(696.0, 272.0, "ÖZEL İSTEKLER;", 7.6, renk=1)
    istek = list(ie.get("ozel_istekler") or []) + diger
    yy = 284.0
    for i, m in enumerate(istek, 1):
        yaz(699.0, yy, f"{i}. {m}", 7.0, renk=1); yy += 10.5
    kutu(SP.ANTET_SOL)
    yaz(30.0, 545.0, "MÜŞTERİ ONAY PAFTASI", 12.5)
    yaz(30.0, 568.0, "Müşteri imzası: ..............................", 7.3)
    kutu(SP.ANTET_ORTA)
    for ys in SP.ANTET_ORTA_SATIR:
        cizgi(SP.ANTET_ORTA[0], ys, SP.ANTET_ORTA[2], ys)
    cizgi(SP.ANTET_ORTA_BOLME, SP.ANTET_ORTA[1], SP.ANTET_ORTA_BOLME, SP.ANTET_ORTA[3])
    t = ie.get("talep") or {}
    no, rev = ie.get("is_emri_no", ""), int(ie.get("revizyon", 1))
    bayi = (t.get("bayi") or {}).get("ad") or "..."
    proje = " · ".join(x for x in (t.get("musteri_adi"), f"{say['oturum_m2']:.0f} M² · {say['oda_programi']} PREFABRİK KONUT") if x)
    sat = [SP.ANTET_ORTA[1], *SP.ANTET_ORTA_SATIR, SP.ANTET_ORTA[3]]
    for (ad, v), ya, yb in zip([("PROJE KODU", f"{no} r{rev:02d}"), ("İLGİLİ KİŞİ", bayi), ("SEVK ADRESİ", t.get("sevk_adresi") or "..."),
                                ("PROJE ADI & M²", proje)], sat, sat[1:]):
        yaz(287.0, (ya + yb) / 2, ad, 7.3); yaz(431.0, (ya + yb) / 2, v, 7.3)
    kutu(SP.ANTET_SAG)
    for ys in SP.ANTET_SAG_SATIR:
        cizgi(SP.ANTET_SAG[0], ys, SP.ANTET_SAG[2], ys)
    cizgi(SP.ANTET_SAG_BOLME, SP.ANTET_SAG[1], SP.ANTET_SAG_BOLME, SP.ANTET_SAG[3])
    sat = [SP.ANTET_SAG[1], *SP.ANTET_SAG_SATIR, SP.ANTET_SAG[3]]
    tarih = (ie.get("cikti") or {}).get("tarih") or "..."
    for (ad, v), ya, yb in zip([("TARİH", tarih), ("ÇİZEN", "Portman"), ("KONTROL", "Portman"), ("ONAY", "...")], sat, sat[1:]):
        yaz(698.0, (ya + yb) / 2, ad, 7.3); yaz(765.0, (ya + yb) / 2, v, 7.3)
    cer = [round(v, 2) for v in (*q(SP.DIS[0], SP.DIS[3]), *q(SP.DIS[2], SP.DIS[1]))]
    return c.doc, S, None, {"ozellik": oz, "ozel_istekler": istek, "cerceve": cer}


def elektrik(ie: dict, P: list[dict]):
    """Elektrik yerleşim planı (D-226'nın içeriği): kart modelinin 6. sayfası onaylı montaj planının gri altlığına; lejant sağ sütunda."""
    import tempfile
    from motor import kart_model
    with tempfile.TemporaryDirectory() as t:
        kart_model.uret(ie, Path(t), "kart", dxf=True)
        plan, doc, msp, say, katman, _, (mx0, my0, dkx, dky), fark = MP._kart_katmanlari(ie, Path(t), "kart", 6, BASLIK["elektrik"])
    S = Sayfa(doc)
    lej = [[k["kod"], k["ad"], f"{k['metre']:.0f} m" if "metre" in k else str(k["adet"])]
           for k in say["kartlar"] if k["kod"].startswith("EL") and k["adet"]]
    sag = [("ÇATI ŞEKLİ", [f"Çatı: {_cati_adi(ie)}"]),
           ("ELEKTRİK GRUBU", [f"{k}  {a}: {v}" for k, a, v in lej]),
           ("NOTLAR", ["Altlık: onaylı kat planının montaj planı (gri).", "Sayılar elektrik kuralından: oda ve verandada",
                       "her 15 m² için bir takım; mutfak ve banyo kitaptan.", "Kablo: otomat × en uzak nokta + nokta başına 2 m."])]
    return doc, S, sag, {"lejant": lej, "katman": dict(sorted(katman.items())), "oteleme_cm": [round(mx0 - dkx, 2), round(my0 - dky, 2)],
                         "duvar_farki_cm": round(fark, 3)}


def montaj_plani(ie: dict, P: list[dict]):
    plan, kat, doc = _montaj_altligi(ie, gri=False)
    S = Sayfa(doc)
    say, kutu = MP.sayim(S.msp)
    for kod in sorted(kutu, key=MP._sira):
        if kod[0] not in "DI":
            continue
        for x0, y0, x1, y1 in kutu[kod]:
            S.yaz(kod, ((x0 + x1) / 2, (y0 + y1) / 2), 7.0, rot=90.0 if (y1 - y0) > (x1 - x0) else 0.0, L="PANO_KODU")
    duvar = sum(v for k, v in say.items() if k[0] in "DI")
    sag = [("YAPI", [f"Dış ölçü {_cm(plan.W)} × {_cm(plan.H)} cm", f"Duvar panosu {duvar} adet"]),
           ("PANO VE BAĞLANTI LİSTESİ", [f"{k}  {kat.malzemeler.get(k, {}).get('label', '')[:34]}: {say[k]}" for k in sorted(say, key=MP._sira)]),
           ("NOTLAR", ["Altlık: onaylı kat planının saha montaj planı.", "Gri: standart 125,5 cm pano; mor: özel ölçü.",
                       "Mavi yazı: panonun katalog kodu."])]
    ozet = {"sayim": {k: say[k] for k in sorted(say, key=MP._sira)}, "duvar_panosu": duvar}
    return doc, S, sag, ozet


def tavan_omega(ie: dict, P: list[dict]):
    plan, kat, doc = _montaj_altligi(ie, gri=True)
    S = Sayfa(doc)
    ot = _plan_oteleme(plan, P)
    T = [p for p in P if (p["adim"] >= 0 and p["kod"] == "OM-01" and "tavan omegası" in p["ad"]) or "iç duvar üstü" in p["ad"]]
    say, top = Counter(), 0.0
    for p in T:
        a, b, boy, m = _plan_ekseni(p, ot)
        t, n = S.ok(a, b)
        S.yaz(_cm(boy), m + n * 6, 9, rot=_aci(t), L="PARCA_YAZI", renk=6)
        say[round(boy, 2)] += 1; top += boy
    sag = [("MONTAJ DETAYLARI", ["Tavan omegası 60'lık; iç duvar üstündeki omega dahil.", f"Toplam {len(T)} parça, {_cm(top / 100)} m."]),
           ("OMEGA LİSTESİ", [f"{n} adet × {_cm(b)} cm" for b, n in sorted(say.items(), reverse=True)]),
           ("NOTLAR", ["Altlık: onaylı kat planının montaj planı (gri).", "Omegalar montaj rehberinden.", "Sayı: omeganın gerçek boyu (cm)."])]
    return doc, S, sag, {"parca": len(T), "toplam_m": round(top / 100, 2), "boylar": {_cm(b): n for b, n in sorted(say.items(), reverse=True)}}


def makas_ve_dere(ie: dict, P: list[dict]):
    plan, kat, doc = _montaj_altligi(ie, gri=True)
    S = Sayfa(doc)
    ot = _plan_oteleme(plan, P)
    mx0, my0, mx1, my1 = MP._duvar_kutusu(plan)
    ana = sorted((_plan_ekseni(p, ot) + (p,) for p in P if p["adim"] >= 0 and re.match(r"^(Makas|Cumba makası|Kısa makas|Çapraz makas|Kubbe makası)", p["ad"])),
                 key=lambda r: (round(r[3][0] / 20), -r[3][1]))
    say = Counter()
    for k, (a, b, boy, m, p) in enumerate(ana, 1):
        S.msp.add_line(tuple(a), tuple(b), dxfattribs={"layer": "MAKAS"})
        t = (b - a) / np.linalg.norm(b - a)
        S.yaz(f"MK{k:02d}", m + np.array([-t[1], t[0]]) * 14, 11, rot=_aci(t), L="PARCA_YAZI", renk=6)
        say[re.sub(r" · .*", "", p["ad"])] += 1
    xs = sorted({round(float(r[3][0]), 2) for r in ana if abs((r[1] - r[0])[0]) < 5})
    yt = my1 + 60
    for u, v in zip(xs, xs[1:]):
        S.msp.add_line((u, yt), (v, yt), dxfattribs={"layer": "OLCU"})
        S.yaz(_cm(v - u), ((u + v) / 2, yt + 9), 10, L="OLCU")
    for x in xs:
        S.msp.add_line((x, yt - 6), (x, yt + 6), dxfattribs={"layer": "OLCU"})
    D = [p for p in P if p["kod"] == "DR-01"]
    I = [p for p in P if p["kod"] == "DR-02"]
    dt = 0.0
    for p in D:
        a, b, boy, m = _plan_ekseni(p, ot)
        S.msp.add_line(tuple(a), tuple(b), dxfattribs={"layer": "DERE", "lineweight": 50})
        t = (b - a) / np.linalg.norm(b - a)
        S.yaz(f"dere {_cm(boy)}", m + np.array([-t[1], t[0]]) * 14, 9, rot=_aci(t), L="PARCA_YAZI", renk=4)
        dt += boy
    for p in I:
        v = p["V"]
        m = v[v[:, 2] > v[:, 2].max() - 5][:, :2].mean(0) + ot
        S.msp.add_circle(tuple(m), 9, dxfattribs={"layer": "INIS"}); S.msp.add_circle(tuple(m), 4, dxfattribs={"layer": "INIS"})
    araliklar = [round(v - u, 2) for u, v in zip(xs, xs[1:])]
    sag = [("ÇATI ŞEKLİ", [f"Çatı: {_cati_adi(ie)}"]),
           ("MAKAS LİSTESİ", [f"{a}: {n} adet" for a, n in say.most_common()] + ["", f"Metal dere: {len(D)} parça, {_cm(dt / 100)} m",
                                                                                f"İniş borusu: {len(I)} adet (daire)"]),
           ("NOTLAR", ["Altlık: onaylı kat planının montaj planı (gri).", "Makas, dere, iniş montaj rehberinden.", "Üstte makas aralıkları (cm)."])]
    return doc, S, sag, {"makas": dict(say.most_common()), "makas_araliklari": araliklar, "dere": len(D), "dere_m": round(dt / 100, 2), "inis": len(I)}


def _acilmis(P):
    """Açılmış çatı yüzlerinin sayfa dönüşümü: (Y, sayfa(i, q))."""
    Y = yuzler(P)
    merk = []
    for y in Y:
        c2 = np.array(y["poli"].centroid.coords[0])
        merk.append((c2[0] * y["d"] + c2[1] * y["s"] + y["c"] * y["n"])[:2])
    ev = np.mean([m for m, y in zip(merk, Y) if y["alan"] > 10], axis=0)

    def yer(y, q):
        sx = y["s"][:2] / np.linalg.norm(y["s"][:2])
        return np.outer(q[:, 0], y["d"][:2]) + np.outer(q[:, 1], sx)
    kay = [(m - ev) * ACILMA - yer(y, np.array(y["poli"].centroid.coords))[0] for y, m in zip(Y, merk)]

    def sayfa(i, q):
        return yer(Y[i], np.atleast_2d(np.asarray(q, float))) + kay[i]
    return Y, sayfa


def _yuz_cizgileri(S: Sayfa, Y, sayfa):
    for i, y in enumerate(Y):
        S.msp.add_lwpolyline([tuple(p) for p in sayfa(i, np.array(y["poli"].exterior.coords))], close=True, dxfattribs={"layer": "CATI_YUZU"})


def _yuz_olculeri(S: Sayfa, Y, sayfa):
    for i, y in enumerate(Y):
        if y["alan"] < 3:
            continue
        x0, w0, x1, w1 = y["poli"].bounds
        sol = sayfa(i, [[x0, (w0 + w1) / 2]])[0][0] < sayfa(i, [[x1, (w0 + w1) / 2]])[0][0]
        ua = x0 if sol == (y["alan"] > 20) else x1
        mc = sayfa(i, np.array(y["poli"].centroid.coords))[0]
        for p0, p1 in (([x0, w0], [x1, w0]), ([ua, w0], [ua, w1])):
            a, b = sayfa(i, [p0, p1])
            t = (b - a) / np.linalg.norm(b - a); nn = np.array([-t[1], t[0]])
            if np.dot((a + b) / 2 - mc, nn) < 0:
                nn = -nn
            off = nn * 40
            S.msp.add_line(tuple(a + off), tuple(b + off), dxfattribs={"layer": "OLCU"})
            for e in (a, b):
                S.msp.add_line(tuple(e + off - nn * 8), tuple(e + off + nn * 8), dxfattribs={"layer": "OLCU"})
            S.yaz(_cm(np.linalg.norm(b - a)), (a + b) / 2 + off + nn * 14, 13, rot=_aci(t), L="OLCU")


def asik(ie: dict, P: list[dict]):
    doc = ezdxf.new("R2018", setup=True); doc.units = ezdxf.units.CM
    S = Sayfa(doc)
    Y, sayfa = _acilmis(P)
    _yuz_cizgileri(S, Y, sayfa)
    A = [p for p in P if p["adim"] >= 0 and p["ad"].startswith("Aşık")]
    say, top, atanamayan = Counter(), 0.0, 0
    for p in A:
        i = _yuz_dogrultu(Y, p)
        if i is None:
            atanamayan += 1; continue
        q = _uw(Y[i], p["V"]); u0, u1 = q[:, 0].min(), q[:, 0].max(); w = float(np.median(q[:, 1]))
        a, b = sayfa(i, [[u0, w], [u1, w]])
        t, n = S.ok(a, b)
        S.yaz(_cm(u1 - u0), (a + b) / 2 + n * 7, 11, rot=_aci(t), L="PARCA_YAZI", renk=6)
        say[round(u1 - u0, 1)] += 1; top += u1 - u0
    if atanamayan:
        raise ValueError(f"AŞIK: {atanamayan} aşık hiçbir çatı yüzüne oturmadı; sayfa çizilmedi")
    _yuz_olculeri(S, Y, sayfa)
    kucuk = sum(1 for y in Y if y["alan"] < 3)
    sag = [("ÇATI ŞEKLİ", [f"Çatı: {_cati_adi(ie)}", f"{len(Y) - kucuk} çatı yüzü + {kucuk} küçük yüz (kubbe).",
                           "Yüzler açılmış, eğim yönünde gerçek boy."]),
           ("AŞIK LİSTESİ", [f"{n} adet × {_cm(b)} cm" for b, n in sorted(say.items(), reverse=True)] + [f"Toplam {len(A)} parça, {_cm(top / 100)} m"]),
           ("NOTLAR", ["Aşıklar montaj rehberinden.", "Sayılar aşığın gerçek boyu (cm)."])]
    return doc, S, sag, {"yuz": len(Y), "parca": len(A), "toplam_m": round(top / 100, 2), "boylar": {_cm(b): n for b, n in sorted(say.items(), reverse=True)}}


def cati_kaplamasi(ie: dict, P: list[dict]):
    doc = ezdxf.new("R2018", setup=True); doc.units = ezdxf.units.CM
    S = Sayfa(doc)
    for ad, r in (("SAC_4770", 6), ("SAC_2430", 4), ("SAC_1690", 3), ("SAC_KESIM", 8), ("SHINGLE", 30)):
        doc.layers.add(ad, color=r)
    Y, sayfa = _acilmis(P)
    _yuz_cizgileri(S, Y, sayfa)
    kes, tur_say = Counter(), Counter()
    for p in P:
        if p["adim"] < 0 or not (p["ad"].startswith("Trapez sac L") or p["ad"].startswith("Trapez sac ·") or "shingle" in p["ad"]):
            continue
        i = _yuz_levha(Y, p)
        if "shingle" in p["ad"]:
            h = S.msp.add_hatch(color=30, dxfattribs={"layer": "SHINGLE"})
            h.paths.add_polyline_path([tuple(x) for x in sayfa(i, np.array(Y[i]["poli"].exterior.coords))], is_closed=True)
            continue
        q = _uw(Y[i], p["V"]); (u0, w0), (u1, w1) = q.min(0), q.max(0)
        boy = w1 - w0
        tur, renk = "kesim parçası", 8
        if u1 - u0 > 80:
            for ad, alt, r in LEVHA:
                if boy >= alt:
                    tur, renk = ad, r; break
        L = {"L 4770": "SAC_4770", "L 2430": "SAC_2430", "L 1690": "SAC_1690"}.get(tur, "SAC_KESIM")
        k = sayfa(i, [[u0, w0], [u1, w0], [u1, w1], [u0, w1]])
        S.msp.add_lwpolyline([tuple(x) for x in k], close=True, dxfattribs={"layer": L})
        kes[(tur, round(boy))] += 1; tur_say[tur] += 1
        if boy > 60 and u1 - u0 > 20:
            S.yaz(_cm(boy), k.mean(0), 12, rot=_aci(k[3] - k[0]), L=L, renk=renk)
    _yuz_olculeri(S, Y, sayfa)
    sag = [("ÇATI ŞEKLİ", [f"Çatı: {_cati_adi(ie)}", "Yüzler açılmış, gerçek boy. Sac 100 cm kapatır."]),
           ("KAPLAMA MALZEMESİ", [f"Trapez sac {ad}: {tur_say[ad]} adet" for ad, _, _ in LEVHA]
            + [f"Kesim parçası: {tur_say['kesim parçası']} adet (levhadan kesilir)", "", "Levha boyları (rehberde, cm):"]
            + [f"  {t} · {b}: {n}" for (t, b), n in sorted(kes.items(), key=lambda x: -x[0][1])]),
           ("NOTLAR", ["Levhalar montaj rehberinden.", "Renk: mor L 4770, mavi L 2430, yeşil L 1690,", "gri kesim parçası, turuncu shingle."])]
    return doc, S, sag, {"levha": dict(tur_say), "boylar": {f"{t} · {b}": n for (t, b), n in sorted(kes.items(), key=lambda x: -x[0][1])}}


CIZ = {"musteri_onay": musteri_onay, "elektrik": elektrik, "montaj_plani": montaj_plani, "tavan_omega": tavan_omega, "makas_ve_dere": makas_ve_dere, "asik": asik, "cati_kaplamasi": cati_kaplamasi}


def uret(ie: dict, ifc: Path, klasor: Path, ad: str | None = None, gorsel_yaz: bool = True, sayfalar=SAYFALAR) -> dict:
    """Beş sayfa: `<ad>_<sayfa>.dxf` (+ `.pdf`, `.png`); DXF yeniden açılır ve denetlenir, görsel yeniden açılan DXF'ten."""
    klasor = Path(klasor); klasor.mkdir(parents=True, exist_ok=True)
    ad = ad or f"{ie.get('is_emri_no', 'IS')}_r{int(ie.get('revizyon', 1)):02d}"
    P = parcalar(Path(ifc))
    sonuc = {}
    for s in sayfalar:
        doc, S, sag, ozet = CIZ[s](ie, P)
        if sag is not None:                                          # müşteri onay sayfası kendi antetli kağıdında
            ozet["cerceve"] = S.cerceve(BASLIK[s], _alt_baslik(ie), sag)
        sonuc[s] = MP._yaz_ve_denetle(doc, ozet, klasor, f"{ad}_{s}", gorsel_yaz)
    return sonuc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("is_emri", type=Path)
    ap.add_argument("ifc", type=Path, help="montaj rehberinin IFC'si (<KOD>_rehber_modeli.ifc)")
    ap.add_argument("klasor", type=Path)
    ap.add_argument("--ad")
    a = ap.parse_args(argv)
    ie = json.loads(a.is_emri.read_text(encoding="utf-8"))
    for s, oz in uret(ie, a.ifc, a.klasor, a.ad).items():
        print(f"{BASLIK[s]}: {oz['dxf']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
