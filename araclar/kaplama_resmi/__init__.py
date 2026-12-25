"""İE-51 (D-279) · çatı kaplaması resimlerini çizer (resimli standart formunun beş seçeneği, `kanal/formlar/kaplama/<tür>.jpg`).

Resimler kendi 3B çizimimizdir; üretici ya da rakip fotoğrafı yoktur. Lokman'ın 25 Aralık 2026 07:39:51 UTC'de onayladığı eskizdeki
resimler depodadır; bu araç yenisini verilen klasöre çizer, depodakine dokunmaz (değişim Lokman'ın onayıyla).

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


def _ortala(im):
    """Numuneyi zemininden kırpar, iki yanda 20 px payla 600 × 450 zemine ortalar (beş resimde numune aynı ende görünür)."""
    from PIL import Image, ImageChops
    zemin = im.getpixel((2, 2))
    fark = ImageChops.difference(im, Image.new("RGB", im.size, zemin)).convert("L").point(lambda v: 255 if v > 12 else 0)
    k = im.crop(fark.getbbox())
    en = BOY[0] - 2 * PAY
    k = k.resize((en, round(k.height * en / k.width)), Image.LANCZOS)
    out = Image.new("RGB", BOY, zemin)
    out.paste(k, (PAY, (BOY[1] - k.height) // 2))
    return out


def ciz(cikti: Path) -> list[Path]:
    from PIL import Image
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    out = []
    with tempfile.TemporaryDirectory(prefix="pm_kaplama_") as d:
        subprocess.run(["node", str(BURASI / "ciz.js"), d, *TURLER], check=True, env=os.environ)
        for tur in TURLER:
            with Image.open(Path(d) / f"{tur}.jpg") as im:
                _ortala(im.convert("RGB")).save(cikti / f"{tur}.jpg", "JPEG", quality=85)
            out.append(cikti / f"{tur}.jpg")
    return out
