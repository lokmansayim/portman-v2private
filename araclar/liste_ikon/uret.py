"""İE-48 · Liste ikon kütüphanesini montaj rehberi modelinden üretir (D-28: ikon elle çizilmez).

    THREE_DIR=<three@0.160.0> python -m araclar.liste_ikon.uret <rehber.html> [--cikti kurallar/liste/ikonlar]

`rehber.html` mihenk taşı evin (63 m² 2+1) rehberidir: `python -m araclar.paket TK-11 <çıktı> --is-emri
araclar/paket/girdi/TK11_r02_rehber.json --tavan ters`. Kural dosyasındaki (`kurallar/liste/ikonlar.json`) her ikon için `kesit.js`
modelden kesiti ya da görünüşü alır; bu dosya PNG'yi çizer ve `kesitler.json`'u (kesit çizgileri, cm; testin hedefi) yazar.
Kural dosyasındaki bir parça rehberde yoksa durur (çıkış 1); eksik ikonla kütüphane yazılmaz.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from motor import liste_ikon  # noqa: E402

CIZGI = (25, 35, 60, 255)      # kesit çizgisinin rengi
KAT = 4                        # kesit önce bu kat büyük çizilir, sonra küçültülür (kenar yumuşatma)


def ham(html: Path, kural: dict, yalniz_kesit: bool = False) -> dict:
    """`kesit.js`'i koşar; döner: {ad: {e, seg | png}}. Hata varsa RuntimeError. `yalniz_kesit`: görünüşler çizilmez (ekran kartı
    istemez; test kesitleri böyle yeniden ölçer)."""
    if not os.environ.get("THREE_DIR"):
        raise RuntimeError("THREE_DIR yok (three@0.160.0 klasörü)")
    with tempfile.TemporaryDirectory() as t:
        istek, out = Path(t) / "istek.json", Path(t) / "ham.json"
        istek.write_text(json.dumps({"yer": kural["olcu"]["kesit_yeri"], "px": 4 * kural["olcu"]["ikon_px"], "ikonlar": {ad: v for ad, v in kural["ikonlar"].items() if v["tur"] == "kesit" or not yalniz_kesit}}), encoding="utf-8")
        r = subprocess.run(["node", str(Path(__file__).with_name("kesit.js")), str(html.resolve()), str(out), str(istek)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"kesit.js: {r.stderr[-2000:]}")
        H = json.loads(out.read_text(encoding="utf-8"))
    if H["hatalar"]:
        raise RuntimeError("rehber modeli kural dosyasını karşılamıyor:\n  " + "\n  ".join(H["hatalar"]))
    return H["ikonlar"]


def duzle(seg: list, genis_yatay: bool) -> list:
    """`genis_yatay`: kesit eninden yüksekse 90° çevrilir (H her duvar yönünde aynı dursun)."""
    xs = [v for s in seg for v in (s[0], s[2])]; ys = [v for s in seg for v in (s[1], s[3])]
    if genis_yatay and max(ys) - min(ys) > max(xs) - min(xs):
        return [[-s[1], s[0], -s[3], s[2]] for s in seg]
    return seg


def kesit_png(seg: list, px: int):
    from PIL import Image, ImageDraw
    xs = [v for s in seg for v in (s[0], s[2])]; ys = [v for s in seg for v in (s[1], s[3])]
    K = KAT * px; w = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6); olcek = 0.8 * K / w
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    im = Image.new("RGBA", (K, K), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for s in seg:
        d.line([K / 2 + (s[0] - cx) * olcek, K / 2 - (s[1] - cy) * olcek, K / 2 + (s[2] - cx) * olcek, K / 2 - (s[3] - cy) * olcek], fill=CIZGI, width=round(K * 0.03))
    return im.resize((px, px), Image.LANCZOS)


def gorunus_png(b64: str, px: int):
    from PIL import Image
    im = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")
    kutu = im.getbbox()
    if kutu:
        im = im.crop(kutu); k = round(max(im.size) * 1.1)
        c = Image.new("RGBA", (k, k), (0, 0, 0, 0)); c.paste(im, ((k - im.size[0]) // 2, (k - im.size[1]) // 2)); im = c
    return im.resize((px, px), Image.LANCZOS)


def uret(html: Path, cikti: Path) -> dict:
    kural = liste_ikon.kural()
    px = kural["olcu"]["ikon_px"]
    H = ham(html, kural)
    cikti.mkdir(parents=True, exist_ok=True)
    kesitler = {}
    for ad, t in kural["ikonlar"].items():
        h = H[ad]
        if t["tur"] == "kesit":
            seg = duzle(h["seg"], bool(t.get("genis_yatay")))
            kesitler[ad] = {"parca": t["parca"], "e_cm": h["e"], "seg_cm": seg}
            im = kesit_png(seg, px)
        else:
            im = gorunus_png(h["png"], px)
        im.save(cikti / f"{ad}.png", optimize=True)
    kayit = {"sema": "portman.liste_ikon_kesitleri/1", "kaynak_sha256": hashlib.sha256(html.read_bytes()).hexdigest(),
             "kesit_yeri": kural["olcu"]["kesit_yeri"], "kesitler": kesitler}
    (cikti / "kesitler.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"ikon": len(kural["ikonlar"]), "kesit": len(kesitler)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rehber", type=Path); ap.add_argument("--cikti", type=Path, default=liste_ikon.KLASOR)
    a = ap.parse_args(argv)
    try:
        o = uret(a.rehber, a.cikti)
    except RuntimeError as e:
        print(f"liste ikonları: {e}", file=sys.stderr)
        return 1
    print(json.dumps(o, ensure_ascii=False), "→", a.cikti)
    return 0


if __name__ == "__main__":
    sys.exit(main())
