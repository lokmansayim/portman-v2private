"""Resimli standart formunun seçenek resimlerini çizer: çatı kaplaması (İE-51, D-279; `kanal/formlar/kaplama/<tür>.jpg`) ve öteki
seçenekler (İE-52, D-280; `kanal/formlar/secenek/<alan>_<seçenek>.jpg`). Resimli talep formlarının kat, oda programı ve çelik duvar resimleri
de buradadır (İE-53; `kanal/formlar/secenek/kat_*.jpg`, `oda_*.jpg`, `celik_*.jpg`).

Resimler kendi çizimimizdir; üretici ya da rakip fotoğrafı yoktur. Lokman'ın onayladığı resimler depodadır; bu araç yenisini verilen
klasöre çizer, depodakine dokunmaz (değişim Lokman'ın onayıyla).

    THREE_DIR=<three@0.160.0 paketi> python -m araclar.kaplama_resmi <klasör>      # Node ve Playwright gerekir
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

BURASI = Path(__file__).resolve().parent
TURLER = ("trapez", "kiremit", "tek_kat", "shingle", "sandvic")
BOY, PAY = (600, 450), 20
ZEMIN, YAZI, GRI = (243, 245, 246), (20, 30, 28), (60, 72, 80)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
KALINLIK = {"dis_duvar_100": "100 mm", "dis_duvar_160": "160 mm", "ic_duvar_60": "60 mm", "ic_duvar_100": "100 mm"}   # resmin altındaki yazı
YUKSEKLIK = (250, 280, 300)                                                          # pano yüksekliği, cm (D-12, D-14)
CELIK_YAZI = {"celik_dis_80": "80 mm", "celik_dis_140": "140 mm", "celik_ic_alcipan": None, "celik_ic_osb": None}     # İE-53; ölçek 140'lık duvarınki
ODALAR = ("1+0", "5+1")                         # onaylı tek kat evi olmayan programlar; ötekilerin resmi albümdeki evin kat planı (İE-53)
SECENEKLER = (*KALINLIK, "ek_alcipan", "ek_lata", "ek_cift_yun", "tavan_asma", "tavan_ters")


def _tarayici(sayfa: str, klasor: str, turler) -> None:
    subprocess.run(["node", str(BURASI / "ciz.js"), sayfa, klasor, *turler], check=True, env=os.environ)


def _numune(im):
    """Numuneyi zemininden kırpar (zemin: sol üst köşenin rengi)."""
    from PIL import Image, ImageChops
    zemin = im.getpixel((2, 2))
    fark = ImageChops.difference(im, Image.new("RGB", im.size, zemin)).convert("L").point(lambda v: 255 if v > 12 else 0)
    return im.crop(fark.getbbox())


def _ortala(im):
    """Kaplama numunesini iki yanda 20 px payla 600 × 450 zemine ortalar (beş resimde numune aynı ende görünür)."""
    from PIL import Image
    zemin, k = im.getpixel((2, 2)), _numune(im)
    en = BOY[0] - 2 * PAY
    k = k.resize((en, round(k.height * en / k.width)), Image.LANCZOS)
    out = Image.new("RGB", BOY, zemin)
    out.paste(k, (PAY, (BOY[1] - k.height) // 2))
    return out


def _yerlestir(im, yazi: str | None, olcek: float | None):
    """Seçenek numunesini 600 × 450 zemine koyar → (resim, kullanılan ölçek). Yazı alttadır; ölçek verilirse o kullanılır
    (100 ve 160 mm duvar aynı ölçekte: kalınlık farkı görünür)."""
    from PIL import Image, ImageDraw, ImageFont
    k = _numune(im)
    boy = 370 if yazi else 420
    olcek = olcek or min((BOY[0] - 2 * PAY) / k.width, boy / k.height)
    k = k.resize((round(k.width * olcek), round(k.height * olcek)), Image.LANCZOS)
    out = Image.new("RGB", BOY, ZEMIN)
    out.paste(k, ((BOY[0] - k.width) // 2, (boy + 14 - k.height) // 2 + 4))
    if yazi:
        d, f = ImageDraw.Draw(out), ImageFont.truetype(FONT, 44)
        d.text(((BOY[0] - d.textlength(yazi, font=f)) / 2, 392), yazi, fill=YAZI, font=f)
    return out, olcek


def _yukseklik(cm: int):
    """Üç pano, 175 cm insan ve ölçü çizgisi (2B; üç yükseklik aynı ölçekte)."""
    from PIL import Image, ImageDraw, ImageFont
    s = 2
    im = Image.new("RGB", (BOY[0] * s, BOY[1] * s), ZEMIN)
    d, y0, p, x = ImageDraw.Draw(im), 425 * s, 1.33 * s, 150 * s
    ust = y0 - cm * p
    for i in range(3):
        d.rectangle([x + i * 84 * s, ust, x + (i + 1) * 84 * s - 3 * s, y0], fill=(201, 204, 202), outline=(150, 156, 154), width=s)
    c, bas = x + 126 * s, y0 - 175 * p
    d.ellipse([c - 15 * s, bas, c + 15 * s, bas + 30 * s], fill=GRI)
    d.rounded_rectangle([c - 24 * s, bas + 34 * s, c + 24 * s, y0 - 88 * s], 14 * s, fill=GRI)
    for a, b in ((-20, -2), (2, 20)):
        d.rounded_rectangle([c + a * s, y0 - 110 * s, c + b * s, y0], 8 * s, fill=GRI)
    d.line([40 * s, y0, 560 * s, y0], fill=(90, 100, 98), width=3 * s)
    ox = 470 * s
    d.line([ox, ust, ox, y0], fill=YAZI, width=3 * s)
    for q in (ust, y0):
        d.line([ox - 12 * s, q, ox + 12 * s, q], fill=YAZI, width=3 * s)
    d.text((ox + 16 * s, (ust + y0) / 2 - 24 * s), str(cm), fill=YAZI, font=ImageFont.truetype(FONT, 40 * s))
    return im.resize(BOY, Image.LANCZOS)


def ciz(cikti: Path) -> list[Path]:
    """Çatı kaplamasının beş resmi."""
    from PIL import Image
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    out = []
    with tempfile.TemporaryDirectory(prefix="pm_kaplama_") as d:
        _tarayici("ciz.html", d, TURLER)
        for tur in TURLER:
            with Image.open(Path(d) / f"{tur}.jpg") as im:
                _ortala(im.convert("RGB")).save(cikti / f"{tur}.jpg", "JPEG", quality=85)
            out.append(cikti / f"{tur}.jpg")
    return out


def secenek_ciz(cikti: Path) -> list[Path]:
    """Öteki seçeneklerin on iki resmi: pano yüksekliği, dış duvar, iç duvar, tavan ve ek istekler."""
    from PIL import Image
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    resimler = {f"yukseklik_{cm}": _yukseklik(cm) for cm in YUKSEKLIK}
    with tempfile.TemporaryDirectory(prefix="pm_secenek_") as d:
        _tarayici("secenek.html", d, SECENEKLER)
        olcek: dict[str, float] = {}
        for ad in sorted(SECENEKLER, key=lambda a: a != "dis_duvar_160" and a != "ic_duvar_100"):      # kalın duvar önce: ölçeği o verir
            with Image.open(Path(d) / f"{ad}.jpg") as im:
                im = im.convert("RGB")
                if ad.startswith("tavan_"):
                    resimler[ad] = im.resize(BOY, Image.LANCZOS)
                else:
                    alan = ad.rsplit("_", 1)[0]
                    resimler[ad], o = _yerlestir(im, KALINLIK.get(ad), olcek.get(alan) if ad in KALINLIK else None)
                    olcek.setdefault(alan, o)
    for ad, im in resimler.items():
        im.save(cikti / f"{ad}.jpg", "JPEG", quality=85)
    return [cikti / f"{ad}.jpg" for ad in resimler]


# ── İE-53 · resimli talep formları ──
GECE, YER, DUVAR_R, CATI_R, CAM_R, KAPI_R = (226, 236, 241), (190, 208, 176), (247, 243, 234), (74, 81, 88), (150, 193, 214), (120, 128, 132)
KOYU, SALON, YATAK_ODASI, CARSAF, AHSAP, KOLTUK = (38, 44, 42), (243, 229, 208), (217, 230, 242), (255, 255, 255), (181, 138, 85), (150, 160, 152)


def _tuval(renk):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (BOY[0] * 2, BOY[1] * 2), renk)
    return im, ImageDraw.Draw(im)


def _kucult(im):
    from PIL import Image
    return im.resize(BOY, Image.LANCZOS)


def _kat(n: int):
    """Tek ya da iki katlı evin önden görünüşü (iki resimde ev aynı ende ve aynı kat yüksekliğinde)."""
    im, d = _tuval(GECE)
    yer, h, x0, x1 = 800, 250, 260, 940
    d.rectangle([0, yer, 1200, 900], fill=YER)
    ust = yer - n * h
    d.rectangle([x0, ust, x1, yer], fill=DUVAR_R, outline=KOYU, width=5)
    for k in range(n):
        y = yer - (k + 1) * h
        if k:
            d.line([x0, y + h, x1, y + h], fill=KOYU, width=5)
        for x in (330, 740):
            d.rectangle([x, y + 62, x + 130, y + 172], fill=CAM_R, outline=CARSAF, width=9)
            d.line([x + 65, y + 62, x + 65, y + 172], fill=CARSAF, width=7)
    d.rectangle([552, yer - 190, 648, yer], fill=KAPI_R)
    d.polygon([(x0 - 60, ust + 4), (600, ust - 170), (x1 + 60, ust + 4)], fill=CATI_R)
    return _kucult(im)


def _oda(program: str):
    """Sade kat planı: üstte yatak odaları (yatak), altta salon (koltuk ve masa). 1+0 tek odadır."""
    im, d = _tuval(ZEMIN)
    n, (x0, y0, x1, y1), k = int(program[0]) if program != "1+0" else 0, (90, 60, 1110, 840), 14
    orta = 430 if n else y0
    d.rectangle([x0, y0, x1, y1], fill=SALON)

    def yatak(cx, ust, en, boy):
        d.rounded_rectangle([cx - en / 2, ust, cx + en / 2, ust + boy], 14, fill=CARSAF, outline=AHSAP, width=8)
        d.rounded_rectangle([cx - en * .36, ust + 22, cx + en * .36, ust + 22 + boy * .2], 10, fill=YATAK_ODASI, outline=(170, 184, 196), width=4)
        d.line([cx - en / 2, ust + boy * .42, cx + en / 2, ust + boy * .42], fill=(170, 184, 196), width=5)

    if n:
        gen = (x1 - x0) / n
        d.rectangle([x0, y0, x1, orta], fill=YATAK_ODASI)
        for i in range(n):
            yatak(x0 + gen * (i + .5), y0 + 50, min(210, gen - 70), 240)
            if i:
                d.line([x0 + gen * i, y0, x0 + gen * i, orta], fill=KOYU, width=k)
        d.line([x0, orta, x1, orta], fill=KOYU, width=k)
    else:
        yatak(270, y0 + 70, 230, 300)
    y = 700
    d.rounded_rectangle([420, y - 10, 780, y + 100], 26, fill=KOLTUK)                         # koltuk
    d.rounded_rectangle([452, y - 40, 748, y + 40], 20, fill=(172, 181, 174))
    d.rounded_rectangle([500, y - 170, 700, y - 90], 12, fill=AHSAP)                          # sehpa
    d.rectangle([x0, y0, x1, y1], outline=KOYU, width=20)
    return _kucult(im)


def talep_ciz(cikti: Path) -> list[Path]:
    """Resimli talep formlarının sekiz resmi: iki kat, iki oda programı, dört çelik duvar."""
    from PIL import Image
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    resimler = {**{f"kat_{n}": _kat(n) for n in (1, 2)}, **{"oda_" + p.replace("+", "_"): _oda(p) for p in ODALAR}}
    with tempfile.TemporaryDirectory(prefix="pm_talep_") as d:
        _tarayici("secenek.html", d, CELIK_YAZI)
        olcek = None
        for ad in sorted(CELIK_YAZI, key=lambda a: a != "celik_dis_140"):
            with Image.open(Path(d) / f"{ad}.jpg") as im:
                resimler[ad], o = _yerlestir(im.convert("RGB"), CELIK_YAZI[ad], olcek if CELIK_YAZI[ad] else None)
                olcek = olcek or o
    for ad, im in resimler.items():
        im.save(cikti / f"{ad}.jpg", "JPEG", quality=85)
    return [cikti / f"{ad}.jpg" for ad in resimler]
