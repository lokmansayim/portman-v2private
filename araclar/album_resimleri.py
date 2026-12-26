"""İE-53 · hazır evler albümünün resimleri: havuzdaki her tek kat prefabrik evin kat planı (`kanal/formlar/album/<kod>.jpg`, 600 × 450).

Çizim Motor'un plan görselidir; kart resmiyle aynı koddan çıkar (`kanal/kartlar.plan_resmi`). Burada yalnız başlık ve alt not kırpılır, plan
4:3 beyaz zemine ortalanır. Yeni ev havuza girince ya da evin planı değişince resmi bu komut yazar, `testler/test_album.py` kıyaslar:

    python -m araclar.album_resimleri              # eksik resimleri yazar
    python -m araclar.album_resimleri PA58 PA64    # adı verilen evleri yeniden çizer
    python -m araclar.album_resimleri --hepsi      # bütün evleri yeniden çizer
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
for _p in (KOK, KOK / "kanal"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

EN, BOY, KALITE = 600, 450, 82
KENAR_PX = 12
KOYU, BOSLUK_PX = 215, 20                       # başlık, plan ve alt not arasındaki boş bant `plan_resmi`nin ölçeğinde en az 38 piksel


def yazisiz(im):
    """Plan görselinin başlık ve alt not satırları olmadan hâli (plan ve dış ölçüleri)."""
    import numpy as np
    dolu = np.asarray(im.convert("L")) < KOYU
    satir = np.where(dolu.any(axis=1))[0]
    bantlar = np.split(satir, np.where(np.diff(satir) > BOSLUK_PX)[0] + 1)
    if not 3 <= len(bantlar) <= 4:                # başlık · plan · (alttaki dış ölçünün yazısı ayrı bant olabilir) · alt not
        raise ValueError(f"görselde başlık, plan ve alt not bekleniyordu; {len(bantlar)} bant var")
    y0, y1 = int(bantlar[1][0]), int(bantlar[-2][-1]) + 1
    sutun = np.where(dolu[y0:y1].any(axis=0))[0]
    return im.crop((int(sutun[0]), y0, int(sutun[-1]) + 1, y1))


def ev_resmi(ev: dict):
    """Havuz kaydı → albüm resmi (PIL)."""
    import kartlar
    from PIL import Image
    ie = json.loads((KOK / "is_emri" / ev["sablon"]).read_text(encoding="utf-8"))
    im = yazisiz(kartlar.plan_resmi(ie, (ev.get("ozet") or {}).get("odalar")))
    olcek = min((EN - 2 * KENAR_PX) / im.width, (BOY - 2 * KENAR_PX) / im.height)
    im = im.resize((round(im.width * olcek), round(im.height * olcek)), Image.LANCZOS)
    zemin = Image.new("RGB", (EN, BOY), "white")
    zemin.paste(im, ((EN - im.width) // 2, (BOY - im.height) // 2))
    return zemin


def ciz(kodlar: list[str] | None = None, hepsi: bool = False, klasor: Path | None = None) -> list[Path]:
    import album
    klasor = Path(klasor or album.RESIMLER)
    klasor.mkdir(parents=True, exist_ok=True)
    out = []
    for kod, ev in album.evler().items():
        yol = klasor / f"{kod}.jpg"
        if (kod in kodlar) if kodlar else (hepsi or not yol.is_file()):
            ev_resmi(ev).save(yol, "JPEG", quality=KALITE)
            out.append(yol)
    return out


if __name__ == "__main__":
    secilen = [x for x in sys.argv[1:] if x != "--hepsi"]
    print("\n".join(str(p) for p in ciz(secilen, "--hepsi" in sys.argv)) or "yazılacak resim yok")
