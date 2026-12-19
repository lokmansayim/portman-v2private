"""Tek eğimli veranda çatı panelinin üretim çerçevesi (BK-106, D-198; Lokman 1 Aralık 2026).

Kurallar `kurallar/uretim/cati_paneli.json`'dan okunur (UP-01 … UP-05): makasla aynı profil; çubuklar eğim yönünde (duvardan saçağa),
eksenden eksene 60 cm; aralarında yüksek kenardan 120 cm'de bir yatay ara parça. Makine işlemlerini `islem.uret()` verir.

Eksen: çerçeve düzleminde mm. x duvar boyunca, y eğim boyunca; y = 0 alçak kenar (saçak), y = E yüksek kenar (duvar).
Çubuk üretim düzleminde 54 mm enlidir (kanat); panelin kalınlığı 80 mm'dir (sırt).
"""
from __future__ import annotations

import json
from pathlib import Path

from . import makas

KURAL_YOLU = Path(__file__).resolve().parents[2] / "kurallar" / "uretim" / "cati_paneli.json"


def kurallar() -> dict:
    d = json.loads(KURAL_YOLU.read_text(encoding="utf-8"))
    return {k["kod"]: k["deger"] for k in d["kurallar"]}


def cati_paneli(W: float, E: float) -> tuple[list[dict], dict]:
    """W: duvar boyunca boy, E: eğim boyunca boy (mm, eğik ölçü). Döner: (çubuklar, bilgi)."""
    K = kurallar()
    ara, yat = K["UP-02"]["dikey_ara_mm"], K["UP-03"]["yatay_ara_mm"]
    kalan, uc, tasma = K["UP-04"]["en_az_kalan_mm"], K["UP-05"]["dikme_uc_mm"], K["UP-05"]["ara_parca_tasma_mm"]
    Y = makas.YARIM
    xs = [Y]
    while xs[-1] + ara < W - Y - 1:
        xs.append(xs[-1] + ara)
    xs.append(W - Y)
    ys, y = [], E - yat
    while y > kalan:
        ys.append(y)
        y -= yat
    cub = [{"ad": "PU", "yon": "LABEL_NRM", "x1": 0.0, "y1": Y, "x2": W, "y2": Y}]
    for i, x in enumerate(xs):
        cub.append({"ad": "ST", "yon": "LABEL_NRM" if i == len(xs) - 1 else "LABEL_INV", "x1": x, "y1": uc, "x2": x, "y2": E - uc})
    cub.append({"ad": "PD", "yon": "LABEL_INV", "x1": 0.0, "y1": E - Y, "x2": W, "y2": E - Y})
    for y in ys:
        for a, b in zip(xs, xs[1:]):
            cub.append({"ad": "NG", "yon": "LABEL_INV", "x1": a - tasma, "y1": y, "x2": b + tasma, "y2": y})
    return cub, {"tur": "çatı paneli", "dikey": len(xs), "dikey_eksen_mm": [round(x, 2) for x in xs],
                 "yatay_sira_mm": [round(v, 2) for v in ys], "ara_parca": len(ys) * (len(xs) - 1)}


def kose_paneli(a: float) -> tuple[list[dict], dict]:
    """Kırma çatının köşe gözünde çapraz makasın yanındaki yatay tavan paneli: ikizkenar dik üçgen (BK-153, D-261; Lokman
    19 Aralık 2026 17:10:27 UTC "köşe panelleri sadece üçgen"). a: dik kenar, mm. Dik açı (0, 0)'da; kenarlar x ve y boyunca;
    eğik kenar (a, 0)–(0, a). Çubuklar y yönünde, x ekseninden eksene UP-02 arayla; eğik kenar çubuğunun ekseninde biter."""
    K = kurallar()
    ara, uc = K["UP-02"]["dikey_ara_mm"], K["UP-05"]["dikme_uc_mm"]
    Y = makas.YARIM
    e = a - Y * 2 ** 0.5                                      # eğik kenar çubuğunun ekseni: x + y = e
    if e - 2 * Y < ara / 2:
        raise ValueError(f"köşe paneli: dik kenar {a} mm çok kısa")
    cub = [{"ad": "PU", "yon": "LABEL_NRM", "x1": 0.0, "y1": Y, "x2": e - Y, "y2": Y},
           {"ad": "ST", "yon": "LABEL_INV", "x1": Y, "y1": uc, "x2": Y, "y2": e - Y}]
    xs, x = [], Y + ara
    while e - x - Y > ara / 4:
        xs.append(x)
        x += ara
    for x in xs:
        cub.append({"ad": "ST", "yon": "LABEL_INV", "x1": x, "y1": uc, "x2": x, "y2": e - x})
    cub.append({"ad": "PD", "yon": "LABEL_NRM", "x1": e - Y, "y1": Y, "x2": Y, "y2": e - Y})
    return cub, {"tur": "köşe paneli", "dikey": len(xs) + 1, "dikey_eksen_mm": [Y] + [round(v, 2) for v in xs], "yatay_sira_mm": [],
                 "ara_parca": 0, "dik_kenar_mm": a}


def ucgen_paneli(a: float, b: float) -> tuple[list[dict], dict]:
    """Kırma ucundaki üçgen çatı yüzünün paneli: dik üçgen, dik kenarları eşit değil (BK-153, D-261; Lokman 19 Aralık 2026
    17:31:01 UTC "aynı köşelere koyduğun köşeli panelinden koyacaksın iki tarafada"). a: x boyunca dik kenar (kesik makasın
    düz üst başlığı boyunca), b: y boyunca dik kenar (eğim boyunca), mm. Dik açı (0, 0)'da; eğik kenar (a, 0)–(0, b).
    Çubuklar y yönünde, UP-02 arayla; eğik kenar çubuğunun ekseninde biter. Köşe paneli (`kose_paneli`) aynen durur.
    Panel iki makasa da değer (Lokman 18:17:13 UTC "üçgenler tam makasa değmiyordu"): eğik çubuğun ekseni eğik çubuğun iki ucundaki
    köşe a ve b kenarına uc payıyla (UP-05) gelir; çerçeve a × b üçgeninin dik kenarlarını aşmaz."""
    K = kurallar()
    ara, uc = K["UP-02"]["dikey_ara_mm"], K["UP-05"]["dikme_uc_mm"]
    Y = makas.YARIM
    xu, yt = a - Y, b - Y                                     # eğik çubuğun ekseni (xu, Y) – (Y, yt); çubuk uçları a × b'yi
    for _ in range(8):                                        # eğik çubuğun köşesi (eksenden Y yana) kenara uc payıyla gelir
        boy = ((xu - Y) ** 2 + (yt - Y) ** 2) ** 0.5
        xu, yt = a - uc - Y * (yt - Y) / boy, b - uc - Y * (xu - Y) / boy

    def f(x: float) -> float:
        return Y + (yt - Y) * (xu - x) / (xu - Y)

    if xu - Y < ara / 2 or f(Y) - Y < ara / 2:
        raise ValueError(f"üçgen panel: dik kenar {a} × {b} mm çok kısa")
    cub = [{"ad": "PU", "yon": "LABEL_NRM", "x1": 0.0, "y1": Y, "x2": xu, "y2": Y},
           {"ad": "ST", "yon": "LABEL_INV", "x1": Y, "y1": uc, "x2": Y, "y2": f(Y)}]
    xs, x = [], Y + ara
    while f(x) - Y > ara / 4:
        xs.append(x)
        x += ara
    for x in xs:
        cub.append({"ad": "ST", "yon": "LABEL_INV", "x1": x, "y1": uc, "x2": x, "y2": f(x)})
    cub.append({"ad": "PD", "yon": "LABEL_NRM", "x1": xu, "y1": Y, "x2": Y, "y2": f(Y)})
    return cub, {"tur": "üçgen panel", "dikey": len(xs) + 1, "dikey_eksen_mm": [Y] + [round(v, 2) for v in xs], "yatay_sira_mm": [],
                 "ara_parca": 0, "dik_kenar_mm": [a, b]}


def girdiden(girdi: dict) -> list[dict]:
    """Girdi: {"proje", "paneller": [{ad, duvar_boyunca_mm, egim_boyunca_mm} | {ad, tur: "kose", dik_kenar_mm} |
    {ad, tur: "ucgen", dik_kenar_x_mm, dik_kenar_y_mm}]}. Çıktı MRD çerçeveleri."""
    sonuc = []
    for p in girdi["paneller"]:
        if p.get("tur") == "kose":
            cub, bilgi = kose_paneli(p["dik_kenar_mm"])
        elif p.get("tur") == "ucgen":
            cub, bilgi = ucgen_paneli(p["dik_kenar_x_mm"], p["dik_kenar_y_mm"])
        else:
            cub, bilgi = cati_paneli(p["duvar_boyunca_mm"], p["egim_boyunca_mm"])
        v = makas.mrd_cercevesi(p["ad"], cub, girdi.get("proje", "TASLAK"))
        v["bilgi"] = bilgi
        sonuc.append(v)
    return sonuc


def main(argv=None) -> int:
    import argparse

    from . import mrd

    ap = argparse.ArgumentParser(prog="python -m araclar.uretim.panel", description="Panel girdisinden MRD CSV çerçeveleri yazar.")
    ap.add_argument("girdi")
    ap.add_argument("klasor")
    a = ap.parse_args(argv)
    hedef = Path(a.klasor)
    hedef.mkdir(parents=True, exist_ok=True)
    for v in girdiden(json.loads(Path(a.girdi).read_text(encoding="utf-8"))):
        (hedef / f"{v['cerceve']}.csv").write_bytes(mrd.yaz(v))
        o = mrd.ozet(v)
        print(f"{v['cerceve']}: {o['cubuk']} çubuk, {o['toplam_boy_m']} m, dış {o['dis_olcu_mm']} mm, dikey {v['bilgi']['dikey']}, "
              f"ara parça {v['bilgi']['ara_parca']}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
