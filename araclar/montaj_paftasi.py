"""BK-130 · Montaj paftası onaylı kat planının Motor'undan, mühendis paftası düzeninde: MONTAJ PLANI (D-225), ELEKTRİK YERLEŞİM PLANI (D-226), TAVAN OMEGA YERLEŞİM PLANI (D-227).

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

Elektrik sayfası (D-226; Lokman kart 8 Aralık 2026 08:27:13 UTC): altlık aynı Motor çizimi, gri, ölçüsüz, yazısız; semboller, kablo ve oda
yazıları kart modelinin elektrik sayfasından (`motor.kart_model`, `S6_` katmanları), duvar kutusu çakıştırılarak. Hedef
`testler/montaj_paftasi/TK18_r15/elektrik_hedef.json`. Pano yerleşimi sayfası bu sayfadan etkilenmez (test).
Tavan sayfası (D-227; Lokman kart 8 Aralık 2026 09:51:18 UTC) aynı yoldan, kart modelinin tavan sayfası (`S1_`); hedef
`testler/montaj_paftasi/TK18_r15/tavan_hedef.json`.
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


def _yazici(doc, msp):
    for ad, renk in (("PANO_KODU", 5), ("PAFTA_CERCEVE", 7), ("PAFTA_YAZI", 7)):
        if ad not in doc.layers:
            doc.layers.add(ad, color=renk)
    stil = "PORTMAN" if "PORTMAN" in doc.styles else "Standard"

    def yaz(s, p, h, lay="PAFTA_YAZI", al=TA.MIDDLE_LEFT, rot=0.0):
        return msp.add_text(s, dxfattribs={"height": h, "layer": lay, "style": stil, "rotation": rot}).set_placement(p, align=al)
    return yaz


def _cerceve(msp) -> tuple[float, float, float, float, float]:
    """Çizimin çevresine mühendis paftası çerçevesi; sağda liste, not ve antet sütunu. (fx0, fy0, fx1, fy1, sütunun solu)"""
    bb = ebbox.extents(msp)
    fx0, fy0 = bb.extmin.x - PAY, bb.extmin.y - PAY - ALT
    fx1, fy1 = bb.extmax.x + PAY + SUTUN, bb.extmax.y + PAY
    sx = fx1 - SUTUN
    msp.add_lwpolyline([(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)], close=True, dxfattribs={"layer": "PAFTA_CERCEVE", "lineweight": 50})
    msp.add_line((sx, fy0), (sx, fy1), dxfattribs={"layer": "PAFTA_CERCEVE"})
    return fx0, fy0, fx1, fy1, sx


def _antet(msp, yaz, ie: dict, plan, baslik: str, kutu: tuple) -> None:
    fx0, fy0, fx1, fy1, sx = kutu
    ay = fy0 + 150
    msp.add_line((sx, ay), (fx1, ay), dxfattribs={"layer": "PAFTA_CERCEVE"})
    talep = ie.get("talep") or {}
    bayi = (talep.get("bayi") or {}).get("ad", "")
    no, rev = ie.get("is_emri_no", ""), int(ie.get("revizyon", 1))
    satirlar = [(baslik, 14), (" · ".join(s for s in (talep.get("musteri_adi", ""), bayi) if s), 8),
                (f"İş Emri {no} r{rev:02d} · {_sayi(plan.W)} × {_sayi(plan.H)} cm", 7),
                ("Üretim ve statik projesi değildir", 7), ("PortatifEv · Portman", 7)]
    for i, (s, h) in enumerate(satirlar):
        yaz(s, (sx + 15, ay - 22 - i * 22), h)
    msp.add_line((fx0, fy0 + 40), (sx, fy0 + 40), dxfattribs={"layer": "PAFTA_CERCEVE"})
    yaz(baslik, ((fx0 + sx) / 2, fy0 + 20), 12, al=TA.MIDDLE_CENTER)


def _notlar(yaz, sx: float, ty: float, notlar: list[str]) -> float:
    yaz("NOTLAR", (sx + 15, ty), 9); ty -= 12
    for s in notlar:
        yaz(s, (sx + 15, ty), 6.5); ty -= 12
    return ty


def ciz(ie: dict) -> tuple[ezdxf.document.Drawing, dict]:
    """İş Emri → montaj planı sayfasının DXF belgesi ve özeti (sayım, katalog adları, pafta çerçevesi)."""
    plan = G.kur(ie)
    kat = Katalog()
    c = Cizici(plan, kat)
    c.ciz_plan(0.0, 0.0, "MONTAJ", "", "")
    doc, msp = c.doc, c.msp
    say, kutu = sayim(msp)
    yaz = _yazici(doc, msp)

    pano_kodlari = []
    for kod in sorted(kutu, key=_sira):
        if kod[0] not in "DI":
            continue
        for x0, y0, x1, y1 in kutu[kod]:
            dik = (y1 - y0) > (x1 - x0)
            p = ((x0 + x1) / 2, (y0 + y1) / 2)
            yaz(kod, p, 7.0, "PANO_KODU", TA.MIDDLE_CENTER, 90.0 if dik else 0.0)
            pano_kodlari.append([kod, round(p[0], 2), round(p[1], 2), "dik" if dik else "yatay"])

    fx0, fy0, fx1, fy1, sx = cer = _cerceve(msp)
    L = "PAFTA_CERCEVE"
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
    _notlar(yaz, sx, ty, notlar)
    _antet(msp, yaz, ie, plan, "MONTAJ PLANI", cer)

    no, rev = ie.get("is_emri_no", ""), int(ie.get("revizyon", 1))
    ozet = {"is_emri": f"{no} r{rev:02d}", "dis_olcu_cm": [round(plan.W, 2), round(plan.H, 2)], "cati": cati,
            "sayim": {k: say[k] for k in sorted(say, key=_sira)}, "adlar": adlar,
            "duvar_panosu": sum(v for k, v in say.items() if k[0] in "DI"),
            "pano_kodlari": pano_kodlari, "cerceve": [round(v, 2) for v in (fx0, fy0, fx1, fy1)]}
    return doc, ozet


def _duvar_kutusu(plan, kubbe: bool = False) -> tuple[float, float, float, float]:
    """Motor planındaki bütün panoların dış kutusu (pencere simgesi taşmaz; kart modelinin duvarları bu panolardır). `kubbe`: kubbenin dış
    çizgisi de kutuya girer (kart modelinin duvar katmanı kubbe panolarını içerir; 63 m²'de dış ölçü 763 + 58,61)."""
    rs = [p.rect() for d in plan.duvarlar for p in d.panolar]
    if kubbe:
        rs += [(x, y, x, y) for kb in plan.kubbeler for x, y in kb["dis"]]
    return min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)


def _hex_int(r: str) -> int:
    from ezdxf import colors
    return colors.rgb2int(tuple(int(r[i:i + 2], 16) for i in (1, 3, 5)))


def _kart_katmanlari(ie: dict, kart_klasoru: Path, kod: str, n: int, baslik: str):
    """Kart modelinin n. sayfasının `S<n>_` katmanları (duvar ve pafta yazısı hariç) Motor'un montaj planı altlığına (gri, ölçüsüz,
    yazısız) ötelenir. Duvar kutuları 0,5 cm'den çok ayrılırsa hata (kubbe kutuya girer; kart modelinin duvar katmanı kubbeyi içerir)."""
    from ezdxf.addons import Importer
    from ezdxf.math import Matrix44

    plan = G.kur(ie)
    c = Cizici(plan, Katalog())
    c.ciz_plan(0.0, 0.0, "MONTAJ", "", "")
    doc, msp = c.doc, c.msp
    for L in ("MONTAJ_STANDART", "MONTAJ_OZEL_PANO"):
        if L in doc.layers:
            doc.layers.get(L).color = 8
    for e in list(msp):
        if e.dxf.layer in ("MONTAJ_OZEL_OLCU", "MONTAJ_YAZI"):
            msp.delete_entity(e)

    kart_dxf = Path(kart_klasoru) / f"{kod}_yerlesim_planlari.dxf"
    say = json.loads((Path(kart_klasoru) / f"{kod}_kart_sayim.json").read_text(encoding="utf-8"))
    src = ezdxf.readfile(kart_dxf)
    sm = src.modelspace()
    on = f"S{n}_"
    dk = ebbox.extents(sm.query(f'*[layer=="{on}DUVAR"]'))
    mx0, my0, mx1, my1 = _duvar_kutusu(plan, kubbe=True)
    fark = max(abs((dk.extmax.x - dk.extmin.x) - (mx1 - mx0)), abs((dk.extmax.y - dk.extmin.y) - (my1 - my0)))
    if fark > 0.5:
        raise ValueError(f"{baslik}: kart sayfasının duvarları Motor'un panolarıyla örtüşmüyor (fark {fark:.2f} cm)")
    alinan = [e for e in sm if e.dxf.layer.startswith(on) and e.dxf.layer not in (f"{on}DUVAR", f"{on}PAFTA")]
    once = {e.dxf.handle for e in msp}
    imp = Importer(src, doc)
    imp.import_entities(alinan, msp)
    imp.finalize()
    T = Matrix44.translate(mx0 - dk.extmin.x, my0 - dk.extmin.y, 0)
    katman, dolgu = {}, {}
    for e in msp:
        if e.dxf.handle not in once:
            e.transform(T)
            katman[e.dxf.layer] = katman.get(e.dxf.layer, 0) + 1
            if e.dxftype() == "HATCH":
                dolgu[e.dxf.layer] = dolgu.get(e.dxf.layer, 0) + 1

    return plan, doc, msp, say, katman, dolgu, (mx0, my0, dk.extmin.x, dk.extmin.y), fark


def _kart_sayfasi(ie: dict, kart_klasoru: Path, kod: str, n: int, baslik: str, lejant_basligi: str, satirlar, notlar: list[str]):
    """Kart modelinin montaj paftasının n. sayfası onaylı pano yerleşiminin altlığına (gri, ölçüsüz, yazısız) biner: `S<n>_` katmanları
    (duvar ve pafta yazısı hariç) Motor'un pano kutusuna ötelenir. İki çizimin duvarları aynı duvarlardır; kutuların boyu 0,5 cm'den çok
    ayrılırsa sayfa çizilmez (yanlış yere parça konmaz). `satirlar(say, katman)` lejant satırlarını verir: (renk, kod, ad, değer)."""
    plan, doc, msp, say, katman, dolgu, (mx0, my0, dkx, dky), fark = _kart_katmanlari(ie, kart_klasoru, kod, n, baslik)
    yaz = _yazici(doc, msp)
    fx0, fy0, fx1, fy1, sx = cer = _cerceve(msp)
    L = "PAFTA_CERCEVE"
    ty = fy1 - 30
    yaz(lejant_basligi, (sx + 15, ty), 11); ty -= 22
    yaz("Kod", (sx + 15, ty), 7.5); yaz("Tanım", (sx + 70, ty), 7.5); yaz("Adet", (fx1 - 15, ty), 7.5, al=TA.MIDDLE_RIGHT); ty -= 6
    msp.add_line((sx, ty), (fx1, ty), dxfattribs={"layer": L}); ty -= 12
    lejant = []
    for renk, k, ad, deger in satirlar(say, dolgu):
        if renk:
            msp.add_solid([(sx + 15, ty - 4), (sx + 23, ty - 4), (sx + 15, ty + 4), (sx + 23, ty + 4)],
                          dxfattribs={"layer": "PAFTA_YAZI", "true_color": _hex_int(renk)})
        yaz(k, (sx + 30, ty), 6.5); yaz(ad, (sx + 70, ty), 6.5); yaz(deger, (fx1 - 15, ty), 6.5, al=TA.MIDDLE_RIGHT)
        lejant.append([k, ad, deger])
        ty -= 13
    ty -= 10
    _notlar(yaz, sx, ty, notlar)
    _antet(msp, yaz, ie, plan, baslik, cer)
    ozet = {"lejant": lejant, "katman": dict(sorted(katman.items())),
            "oteleme_cm": [round(mx0 - dkx, 2), round(my0 - dky, 2)], "duvar_farki_cm": round(fark, 3),
            "cerceve": [round(v, 2) for v in (fx0, fy0, fx1, fy1)]}
    return doc, ozet, say


def ciz_elektrik(ie: dict, kart_klasoru: Path, kod: str) -> tuple[ezdxf.document.Drawing, dict]:
    """Elektrik yerleşim planı (D-226): kart modelinin 6. sayfası (semboller, kablo hatları, oda yazıları; sayılar elektrik kuralından)."""
    from motor.yerlesim.cizim import ELEKTRIK_RENK

    def satirlar(say, _):
        for k in say["kartlar"]:
            if k["kod"].startswith("EL") and k["adet"]:
                yield (ELEKTRIK_RENK.get(k["kod"], "#000000"), k["kod"], k["ad"],
                       f"{k['metre']:.0f} m" if "metre" in k else str(k["adet"]))

    doc, ozet, say = _kart_sayfasi(ie, kart_klasoru, kod, 6, "ELEKTRİK YERLEŞİM PLANI", "ELEKTRİK LEJANTI", satirlar,
                                   ["1) Altlık: onaylı pano yerleşimi (montaj planı),",
                                    "   gri ve ölçüsüz; pano sayfası değişmedi.",
                                    "2) Sayılar kuraldan: oda ve verandada her 15 m²",
                                    "   için bir takım; mutfak ve banyo kitaptan.",
                                    "3) Kablo: W otomat × en uzak nokta + nokta başına",
                                    "   2 m (giriş kapısından en uzak köşe)."])
    ozet = {"lejant": ozet["lejant"], "toplam": say.get("elektrik", {}).get("toplam", {}), **{k: v for k, v in ozet.items() if k != "lejant"}}
    return doc, ozet


def ciz_tavan(ie: dict, kart_klasoru: Path, kod: str) -> tuple[ezdxf.document.Drawing, dict]:
    """Tavan omega yerleşim planı: kart modelinin 1. sayfası (tavan omegası, tavan H'ı, alçıpan gözleri; kesim kart modelinden)."""
    from motor.yerlesim.cizim import OMEGA_YER, RENK

    def satirlar(say, dolgu):
        kart = {k["kod"]: k for k in say["kartlar"]}
        kes = say.get("kesim_plani", {})
        for kk in ("OM-01", "OM-02"):
            if kart.get(kk, {}).get("adet"):
                yield (None, kk, kart[kk]["ad"], f"{kart[kk]['adet']} parça · {kes[kk]['stok']} boy")
        for yer, ad in OMEGA_YER.items():
            n = dolgu.get(f"S1_OMEGA_{yer.upper()}", 0)
            if n:
                yield (RENK["omega"][yer], "", f"omega {ad}", f"{n} parça")
        if kart.get("H-11", {}).get("adet"):
            yield (RENK["tavan_h"], "H-11", kart["H-11"]["ad"], f"{kart['H-11']['adet']} parça")
        for kk in ("AL-01", "AL-02"):
            if kart.get(kk, {}).get("adet"):
                yield (RENK["goz"][kk], kk, kart[kk]["ad"], f"{kart[kk]['adet']} göz · {kes[kk]['stok']} levha")

    sayim_ = json.loads((Path(kart_klasoru) / f"{kod}_kart_sayim.json").read_text(encoding="utf-8"))
    tavan = sayim_.get("yerlesim", {}).get("tavan", "asma")
    yazili = any("Tavan" in str(k) for k in (ie.get("ozellikler") or {}))
    notlar = ["1) Altlık: onaylı pano yerleşimi (montaj planı),",
              "   gri ve ölçüsüz; pano sayfası değişmedi.",
              f"2) Tavan: {'asma dizme' if tavan == 'asma' else tavan}"
              + ("." if yazili else "; İş Emri'nde yazılı değil,"),
              *([] if yazili else ["   standart sayıldı (liste üreteciyle aynı)."]),
              "3) Kesim: en uzun parça önce; yedek yok (karar D).",
              "4) Omega yeri renkle: arada, iç duvar ekseninde,",
              "   duvar yüzünde, açık mahale bakan dış duvarda."]
    doc, ozet, say = _kart_sayfasi(ie, kart_klasoru, kod, 1, "TAVAN OMEGA YERLEŞİM PLANI", "TAVAN LEJANTI", satirlar, notlar)
    ozet["tavan"] = tavan
    return doc, ozet


def _konum(e) -> list:
    """Varlığın yazı tipinden bağımsız konumu: yazı, blok ve ölçüde yerleştirme noktası ve boyu (kutuları yazı tipinin ölçüsüne bağlı;
    konteyner ile CI'ın yazı tipleri ayrı), öteki varlıklarda kutu."""
    r = lambda v: round(float(v), 1)
    t = e.dxftype()
    if t == "TEXT":
        return [r(e.dxf.insert.x), r(e.dxf.insert.y), r(e.dxf.height), r(e.dxf.get("rotation", 0.0))]
    if t == "MTEXT":
        return [r(e.dxf.insert.x), r(e.dxf.insert.y), r(e.dxf.char_height), r(e.dxf.get("rotation", 0.0))]
    if t == "INSERT":
        return [r(e.dxf.insert.x), r(e.dxf.insert.y), r(e.dxf.get("xscale", 1.0)), r(e.dxf.get("yscale", 1.0)), r(e.dxf.get("rotation", 0.0))]
    if t == "DIMENSION":
        return [r(v) for a in ("defpoint", "defpoint2", "defpoint3") if e.dxf.hasattr(a) for v in tuple(e.dxf.get(a))[:2]]
    b = ebbox.extents([e])
    return [r(v) for v in (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)] if b.has_data else []


def iz(doc) -> dict:
    """Belirlenimci içerik izi: katman başına varlık sayısı ve varlıkların (tür, katman, konum, yazı) sıralı listesinin sha'sı. Konum yazı
    tipinden bağımsızdır (`_konum`): aynı DXF konteynerde ve CI'da aynı izi verir."""
    msp = doc.modelspace()
    satirlar, katman = [], Counter()
    for e in msp:
        katman[e.dxf.layer] += 1
        t = e.dxf.text if e.dxftype() == "TEXT" else (e.text if e.dxftype() == "MTEXT" else (e.dxf.name if e.dxftype() == "INSERT" else ""))
        satirlar.append(json.dumps([e.dxftype(), e.dxf.layer, _konum(e), t], ensure_ascii=False))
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


def _yaz_ve_denetle(doc, ozet: dict, klasor: Path, ad: str, gorsel_yaz: bool) -> dict:
    dxf = klasor / f"{ad}.dxf"
    doc.saveas(dxf)
    d2 = ezdxf.readfile(dxf)
    denetim = d2.audit()
    if denetim.has_errors:
        hatali = dxf.with_suffix(".HATALI.dxf"); dxf.replace(hatali)
        raise RuntimeError(f"{ad} DXF denetimi geçmedi: {len(denetim.errors)} hata ({hatali.name})")
    ozet["iz"] = iz(d2)
    ozet["dxf"] = dxf.name
    if gorsel_yaz:
        gorsel(dxf, ozet["cerceve"], klasor / f"{ad}.pdf", klasor / f"{ad}.png")
        ozet["pdf"], ozet["png"] = f"{ad}.pdf", f"{ad}.png"
    return ozet


def uret(ie: dict, klasor: Path, ad: str | None = None, gorsel_yaz: bool = True) -> dict:
    """Montaj planı sayfası (BK-130, D-225): `<ad>.dxf`, `.pdf`, `.png`."""
    klasor = Path(klasor); klasor.mkdir(parents=True, exist_ok=True)
    ad = ad or f"{ie.get('is_emri_no', 'IS')}_r{int(ie.get('revizyon', 1)):02d}_montaj_plani"
    doc, ozet = ciz(ie)
    return _yaz_ve_denetle(doc, ozet, klasor, ad, gorsel_yaz)


def uret_elektrik(ie: dict, klasor: Path, ad: str | None = None, gorsel_yaz: bool = True, kart_klasoru: Path | None = None) -> dict:
    """Elektrik yerleşim planı sayfası (BK-130, D-226). Kart modeli verilmezse `klasor/_kart_modeli/`'nde kurulur (`motor.kart_model`)."""
    from motor import kart_model
    klasor = Path(klasor); klasor.mkdir(parents=True, exist_ok=True)
    kod = "kart"
    if kart_klasoru is None:
        kart_klasoru = klasor / "_kart_modeli"; kart_klasoru.mkdir(exist_ok=True)
        kart_model.uret(ie, kart_klasoru, kod, dxf=True)
    ad = ad or f"{ie.get('is_emri_no', 'IS')}_r{int(ie.get('revizyon', 1)):02d}_elektrik_plani"
    doc, ozet = ciz_elektrik(ie, kart_klasoru, kod)
    return _yaz_ve_denetle(doc, ozet, klasor, ad, gorsel_yaz)


def uret_tavan(ie: dict, klasor: Path, ad: str | None = None, gorsel_yaz: bool = True, kart_klasoru: Path | None = None) -> dict:
    """Tavan omega yerleşim planı sayfası (BK-130). Kart modeli verilmezse `klasor/_kart_modeli/`'nde kurulur."""
    from motor import kart_model
    klasor = Path(klasor); klasor.mkdir(parents=True, exist_ok=True)
    kod = "kart"
    if kart_klasoru is None:
        kart_klasoru = klasor / "_kart_modeli"
        if not (kart_klasoru / f"{kod}_yerlesim_planlari.dxf").exists():
            kart_klasoru.mkdir(exist_ok=True)
            kart_model.uret(ie, kart_klasoru, kod, dxf=True)
    ad = ad or f"{ie.get('is_emri_no', 'IS')}_r{int(ie.get('revizyon', 1)):02d}_tavan_plani"
    doc, ozet = ciz_tavan(ie, kart_klasoru, kod)
    return _yaz_ve_denetle(doc, ozet, klasor, ad, gorsel_yaz)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("is_emri", type=Path)
    ap.add_argument("klasor", type=Path)
    ap.add_argument("--ad", help="çıktı adlarının gövdesi (varsayılan: <İş Emri no>_rNN_montaj_plani)")
    a = ap.parse_args(argv)
    ie = json.loads(a.is_emri.read_text(encoding="utf-8"))
    ozet = uret(ie, a.klasor, a.ad)
    print(f"montaj planı: {ozet['dxf']} · duvar panosu {ozet['duvar_panosu']} · "
          + ", ".join(f"{k} {v}" for k, v in ozet["sayim"].items()))
    el = uret_elektrik(ie, a.klasor, f"{a.ad}_elektrik" if a.ad else None)
    print(f"elektrik planı: {el['dxf']} · " + ", ".join(f"{k} {v}" for k, _, v in el["lejant"]))
    tv = uret_tavan(ie, a.klasor, f"{a.ad}_tavan" if a.ad else None)
    print(f"tavan omega planı: {tv['dxf']} · " + ", ".join(f"{k or a_} {v}" for k, a_, v in tv["lejant"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
