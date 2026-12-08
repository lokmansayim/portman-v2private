"""BK-130 (D-225) · Montaj paftasının MONTAJ PLANI sayfası: onaylı kat planının Motor'undan, mühendis paftası düzeninde.

    python -m araclar.montaj_paftasi <İş Emri.json> <çıktı klasörü> [--ad <dosya adı gövdesi>]

Plan sıfırdan çizilmez. Altlık, onaylı ön onay DXF'indeki "SAHA MONTAJ PLANI"dır: aynı İş Emri'nden aynı Motor çizimi
(`motor.dxf_out.Cizici.ciz_plan`, rol MONTAJ; standart pano gri, özel ölçülü pano mor ve ölçülü). Üstüne yalnız üç şey biner:

1. Her duvar panosunun katalog kodu panonun ortasında (`PANO_KODU` katmanı; D dış, I iç).
2. Sağ sütunda pano ve bağlantı listesi: kod, katalog adı (`motor/malzeme_katalogu.json`), adet. Adet montaj kopyasındaki
   `AI_BOM` XData'lı parçalardan sayılır (yükleme listesinin sayımı değildir).
3. Mühendis paftası düzeni: çerçeve, notlar, antet (müşteri, bayi, İş Emri, ölçü), alt bantta paftanın adı.

Çatısı makas yerleşim kuralı olmayan evde (beşik ve beşik + cumba dışı) notlar bunu yazar; çatı sayfası uydurulmaz.
DXF yazılır, yeniden açılır ve PDF ile PNG o açılan dosyadan çizilir (K23 gibi). Onaylı ilk örnek TK-18 Eren Aykut r15
(Lokman 8 Aralık 2026 08:18:38 UTC); hedef `testler/montaj_paftasi/TK18_r15/hedef.json`, test `testler/test_bk130_montaj_plani.py`.
LLM yok, ağ yok.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import ezdxf
from ezdxf import bbox as ebbox
from ezdxf.enums import TextEntityAlignment as TA

from motor import geometry as G
from motor.dxf_out import Cizici
from motor.katalog import Katalog

BESIK_KURALLI = {"besik", "besik_cumba"}       # kart modeli (`motor.kart_model`) makas yerleşimini yalnız bu çatılarda kurar
PAY, SUTUN, ALT = 80.0, 420.0, 60.0            # çizim çevresi payı, sağ sütun eni, alt bant (cm, model birimi)
AILE_SIRASI = "DIBV"                            # dış pano, iç pano, bağlantı, veranda


def _sayi(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def sayim(msp) -> tuple[Counter, dict[str, list]]:
    """Montaj kopyasındaki (rol MONTAJ) BOM kodlu parçaların adedi ve kutuları (x0, y0, x1, y1)."""
    say, kutu = Counter(), defaultdict(list)
    for e in msp.query("INSERT"):
        if not e.has_xdata("AI_BOM"):
            continue
        kod, rol = [v for _, v in e.get_xdata("AI_BOM")]
        if rol != "MONTAJ":
            continue
        bb = ebbox.extents([e])
        say[kod] += 1
        kutu[kod].append((bb.extmin.x, bb.extmin.y, bb.extmax.x, bb.extmax.y))
    return say, kutu


def _sira(kod: str) -> tuple:
    return (AILE_SIRASI.index(kod[0]) if kod[0] in AILE_SIRASI else 9, kod)


def ciz(ie: dict) -> tuple[ezdxf.document.Drawing, dict]:
    """İş Emri → montaj planı sayfasının DXF belgesi ve özeti (sayım, katalog adları, pafta çerçevesi)."""
    plan = G.kur(ie)
    kat = Katalog()
    c = Cizici(plan, kat)
    c.ciz_plan(0.0, 0.0, "MONTAJ", "", "")
    doc, msp = c.doc, c.msp
    say, kutu = sayim(msp)

    for ad, renk in (("PANO_KODU", 5), ("PAFTA_CERCEVE", 7), ("PAFTA_YAZI", 7)):
        doc.layers.add(ad, color=renk)
    stil = "PORTMAN" if "PORTMAN" in doc.styles else "Standard"

    def yaz(s, p, h, lay="PAFTA_YAZI", al=TA.MIDDLE_LEFT, rot=0.0):
        msp.add_text(s, dxfattribs={"height": h, "layer": lay, "style": stil, "rotation": rot}).set_placement(p, align=al)

    pano_kodlari = []
    for kod in sorted(kutu, key=_sira):
        if kod[0] not in "DI":
            continue
        for x0, y0, x1, y1 in kutu[kod]:
            dik = (y1 - y0) > (x1 - x0)
            p = ((x0 + x1) / 2, (y0 + y1) / 2)
            yaz(kod, p, 7.0, "PANO_KODU", TA.MIDDLE_CENTER, 90.0 if dik else 0.0)
            pano_kodlari.append([kod, round(p[0], 2), round(p[1], 2), "dik" if dik else "yatay"])

    bb = ebbox.extents(msp)
    fx0, fy0 = bb.extmin.x - PAY, bb.extmin.y - PAY - ALT
    fx1, fy1 = bb.extmax.x + PAY + SUTUN, bb.extmax.y + PAY
    sx = fx1 - SUTUN
    L = "PAFTA_CERCEVE"
    msp.add_lwpolyline([(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)], close=True, dxfattribs={"layer": L, "lineweight": 50})
    msp.add_line((sx, fy0), (sx, fy1), dxfattribs={"layer": L})

    ty = fy1 - 30
    yaz("PANO VE BAĞLANTI LİSTESİ", (sx + 15, ty), 11); ty -= 22
    yaz("Kod", (sx + 15, ty), 7.5); yaz("Tanım", (sx + 60, ty), 7.5); yaz("Adet", (fx1 - 15, ty), 7.5, al=TA.MIDDLE_RIGHT); ty -= 6
    msp.add_line((sx, ty), (fx1, ty), dxfattribs={"layer": L}); ty -= 10
    adlar = {}
    for kod in sorted(say, key=_sira):
        ad = kat.malzemeler.get(kod, {}).get("label", "")
        adlar[kod] = ad
        kisa = ad if len(ad) <= 52 else ad[:50] + "…"
        yaz(kod, (sx + 15, ty), 6.5); yaz(kisa, (sx + 60, ty), 6.0); yaz(str(say[kod]), (fx1 - 15, ty), 6.5, al=TA.MIDDLE_RIGHT)
        ty -= 13
    msp.add_line((sx, ty + 4), (fx1, ty + 4), dxfattribs={"layer": L}); ty -= 14

    cati = (ie.get("cati") or {}).get("tip", "besik")
    notlar = ["1) Altlık: onaylı kat planının saha montaj planı",
              "   (Motor, aynı İş Emri; çizim değişmedi).",
              "2) Gri: standart 125,5 cm pano. Mor: özel ölçü,",
              "   gerçek boy ölçülü.",
              "3) Mavi yazı: panonun katalog kodu (listede)."]
    if cati not in BESIK_KURALLI:
        notlar += [f"4) Çatı sayfaları (makas, aşık, kaplama): {cati}",
                   "   çatıda makas yerleşimi kuralda yok;",
                   "   mühendis çizimi bekleniyor. Uydurulmadı."]
    yaz("NOTLAR", (sx + 15, ty), 9); ty -= 12
    for s in notlar:
        yaz(s, (sx + 15, ty), 6.5); ty -= 12

    ay = fy0 + 150
    msp.add_line((sx, ay), (fx1, ay), dxfattribs={"layer": L})
    talep = ie.get("talep") or {}
    bayi = (talep.get("bayi") or {}).get("ad", "")
    no, rev = ie.get("is_emri_no", ""), int(ie.get("revizyon", 1))
    antet = [("MONTAJ PLANI", 14), (" · ".join(s for s in (talep.get("musteri_adi", ""), bayi) if s), 8),
             (f"İş Emri {no} r{rev:02d} · {_sayi(plan.W)} × {_sayi(plan.H)} cm", 7),
             ("Üretim ve statik projesi değildir", 7), ("PortatifEv · Portman", 7)]
    for i, (s, h) in enumerate(antet):
        yaz(s, (sx + 15, ay - 22 - i * 22), h)
    msp.add_line((fx0, fy0 + 40), (sx, fy0 + 40), dxfattribs={"layer": L})
    yaz("MONTAJ PLANI", ((fx0 + sx) / 2, fy0 + 20), 12, al=TA.MIDDLE_CENTER)

    ozet = {"is_emri": f"{no} r{rev:02d}", "dis_olcu_cm": [round(plan.W, 2), round(plan.H, 2)], "cati": cati,
            "sayim": {k: say[k] for k in sorted(say, key=_sira)}, "adlar": adlar,
            "duvar_panosu": sum(v for k, v in say.items() if k[0] in "DI"),
            "pano_kodlari": pano_kodlari, "cerceve": [round(v, 2) for v in (fx0, fy0, fx1, fy1)]}
    return doc, ozet


def iz(doc) -> dict:
    """Belirlenimci içerik izi: katman başına varlık sayısı ve varlıkların (tür, katman, yuvarlanmış kutu, yazı) sıralı listesinin sha'sı."""
    msp = doc.modelspace()
    satirlar, katman = [], Counter()
    for e in msp:
        katman[e.dxf.layer] += 1
        b = ebbox.extents([e])
        k = [round(v, 1) for v in (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)] if b.has_data else []
        t = e.dxf.text if e.dxftype() == "TEXT" else (e.dxf.name if e.dxftype() == "INSERT" else "")
        satirlar.append(json.dumps([e.dxftype(), e.dxf.layer, k, t], ensure_ascii=False))
    return {"katman": dict(sorted(katman.items())), "sha256": hashlib.sha256("\n".join(sorted(satirlar)).encode()).hexdigest()}


def gorsel(dxf_yolu: Path, cerceve: list, pdf: Path | None, png: Path | None, dpi: int = 200) -> None:
    """Yeniden açılan DXF'ten PDF ve PNG (A3 yatay genişlik; Lokman'da AutoCAD yok)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    d = ezdxf.readfile(dxf_yolu)
    fx0, fy0, fx1, fy1 = cerceve
    fig = plt.figure()
    ax = fig.add_axes([0, 0, 1, 1])
    Frontend(RenderContext(d), MatplotlibBackend(ax),
             config=Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.COLOR)).draw_layout(d.modelspace())
    ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(fx0 - 5, fx1 + 5); ax.set_ylim(fy0 - 5, fy1 + 5)
    fig.set_size_inches(16.54, 16.54 * (fy1 - fy0 + 10) / (fx1 - fx0 + 10))
    if pdf:
        fig.savefig(pdf)
    if png:
        fig.savefig(png, dpi=dpi)
    plt.close(fig)


def uret(ie: dict, klasor: Path, ad: str | None = None, gorsel_yaz: bool = True) -> dict:
    klasor = Path(klasor); klasor.mkdir(parents=True, exist_ok=True)
    ad = ad or f"{ie.get('is_emri_no', 'IS')}_r{int(ie.get('revizyon', 1)):02d}_montaj_plani"
    doc, ozet = ciz(ie)
    dxf = klasor / f"{ad}.dxf"
    doc.saveas(dxf)
    d2 = ezdxf.readfile(dxf)
    denetim = d2.audit()
    if denetim.has_errors:
        hatali = dxf.with_suffix(".HATALI.dxf"); dxf.replace(hatali)
        raise RuntimeError(f"montaj planı DXF denetimi geçmedi: {len(denetim.errors)} hata ({hatali.name})")
    ozet["iz"] = iz(d2)
    ozet["dxf"] = dxf.name
    if gorsel_yaz:
        gorsel(dxf, ozet["cerceve"], klasor / f"{ad}.pdf", klasor / f"{ad}.png")
        ozet["pdf"], ozet["png"] = f"{ad}.pdf", f"{ad}.png"
    return ozet


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("is_emri", type=Path)
    ap.add_argument("klasor", type=Path)
    ap.add_argument("--ad", help="çıktı adlarının gövdesi (varsayılan: <İş Emri no>_rNN_montaj_plani)")
    a = ap.parse_args(argv)
    ozet = uret(json.loads(a.is_emri.read_text(encoding="utf-8")), a.klasor, a.ad)
    print(f"montaj planı: {ozet['dxf']} · duvar panosu {ozet['duvar_panosu']} · "
          + ", ".join(f"{k} {v}" for k, v in ozet["sayim"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
