"""İE-48 · Listede malzeme kesit ikonları: kural dosyasını ve ikon kütüphanesini okur, Excel sayfasına ikonu koyar.

Kural `kurallar/liste/ikonlar.json` (liste kalemi → ikon), kütüphane `kurallar/liste/ikonlar/<ikon>.png`. İkonu bu dosya çizmez:
kütüphaneyi `python -m araclar.liste_ikon.uret` mihenk taşı evin (63 m²) montaj rehberi modelinden üretir (D-28). Eşlemesi ya da PNG'si
olmayan kalem ikonsuz kalır; kalem adından tahmin edilmez. Sayfanın hücrelerine dokunulmaz (yalnız kalem hücresinin girintisi ve satır yükseklikleri): ikon kalem hücresinin solunda yüzen resimdir, sütun eklenmez, formüllerin adresi değişmez.

Yalnız `json`, `pathlib` ve (resim eklerken) `openpyxl` + `pillow` ister; pillow yoksa liste ikonsuz yazılır.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
KURAL = KOK / "kurallar" / "liste" / "ikonlar.json"
KLASOR = KOK / "kurallar" / "liste" / "ikonlar"
PX = 18            # sayfadaki ikonun kenarı (piksel); Excel'in varsayılan satırına (20 piksel) sığar
GIRINTI = 3        # kalem hücresinin girintisi (ikonun yeri)
SATIR_PT = 15.0    # Excel'in varsayılan satır yüksekliği (punto; 20 piksel)


@lru_cache(maxsize=None)
def kural(yol: Path = KURAL) -> dict:
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def ikon_adi(kalem: str, olcu: str | None = None, yol: Path = KURAL) -> str | None:
    """Kalemin ikonu (kural dosyasındaki ad) ya da None. Sıra: "kalem | ölçü", kalem, kalemin " · " öncesi."""
    K = kural(yol)["kalemler"]
    for a in (f"{kalem} | {olcu}" if olcu else None, kalem, kalem.split(" · ")[0]):
        if a and a in K:
            return K[a]
    return None


def ikon_yolu(kalem: str, olcu: str | None = None, klasor: Path | None = None) -> Path | None:
    """Kalemin PNG'si; eşleme yoksa ya da kütüphanede dosya yoksa None."""
    ad = ikon_adi(kalem, olcu)
    p = (klasor or KLASOR) / f"{ad}.png" if ad else None
    return p if p and p.is_file() else None


def satir_yuksekligi(ws, r: int) -> float:
    """Satırın yüksekliği (punto): kaydırmalı hücrede yazı sütun genişliğine göre kaç satır tutuyorsa o kadar. Sütuna 0,9 × genişlik
    karakter sığar sayılır (yazı kesilmesin diye bol hesap)."""
    from openpyxl.utils import get_column_letter
    enb = SATIR_PT
    for c in ws[r]:
        if c.value is None:
            continue
        pt = max(SATIR_PT, (c.font.sz or 11) * 1.36)
        n = 1
        if c.alignment.wrap_text and isinstance(c.value, str):
            w = max(1, int((ws.column_dimensions[get_column_letter(c.column)].width or 8.43) * 0.9))
            n = sum(max(1, -(-len(x) // w)) for x in c.value.split("\n"))
        enb = max(enb, pt * n)
    return enb


def sayfaya_ekle(ws, satirlar: list[tuple[int, str, str | None]], sutun: int = 1, klasor: Path | None = None) -> int:
    """`satirlar`: (sayfa satırı, kalem, ölçü). İkonu olan satırda resmi `sutun`daki hücrenin soluna koyar. Döner: konan ikon sayısı.
    Kütüphane boşsa ya da pillow yoksa hiçbir şey değişmez (0)."""
    konacak = [(r, p) for r, k, o in satirlar if (p := ikon_yolu(k, o, klasor))]
    if not konacak:
        return 0
    try:
        from openpyxl.drawing.image import Image
        from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
        from openpyxl.drawing.xdr import XDRPositiveSize2D
        from openpyxl.styles import Alignment
        from openpyxl.utils.units import pixels_to_EMU
        import PIL  # noqa: F401
    except ImportError:
        return 0
    for r, k, o in satirlar:                                # girinti bütün kalem satırlarında aynı: adlar hizalı kalır
        c = ws.cell(r, sutun)
        a = c.alignment
        c.alignment = Alignment(horizontal="left", vertical=a.vertical, wrap_text=a.wrap_text, indent=GIRINTI)
    for r in range(1, ws.max_row + 1):                      # her satırın yüksekliği yazılır: resmin yeri her görüntüleyicide aynı satıra düşer
        if ws.row_dimensions[r].height is None:
            ws.row_dimensions[r].height = satir_yuksekligi(ws, r)
    for r, p in konacak:
        im = Image(str(p)); im.width = im.height = PX
        im.anchor = OneCellAnchor(_from=AnchorMarker(col=sutun - 1, colOff=pixels_to_EMU(2), row=r - 1, rowOff=pixels_to_EMU(1)),
                                  ext=XDRPositiveSize2D(pixels_to_EMU(PX), pixels_to_EMU(PX)))
        ws.add_image(im)
    return len(konacak)
