"""İE-54 (D-295, D-296, D-297): tefriş bloklarını katalog planından okur → `kurallar/prefabrik/tefris_bloklari.json`.

Kaynak `ref_katalog/TEK_KAT_PREFABRIK_PLANLARI.dxf`'in mobilyalı 60 m² planı (Lokman'ın onayladığı eskizin mobilyası). Mobilya orada
patlatılmış çizgidir; her blok kendi kutusundan (`KUTULAR`, katalog koordinatı, cm) alınır. Blok çerçevesi: sırt duvarda (v = 0),
ortası u = 0, oda içi +v. Duvara değmeyen eşyada (evye, ocak tezgâhın üstündedir) v = 0 yine duvarın yüzüdür; `duvardan_cm` aradaki pay.
Kaynak dosya değişmez, yalnız okunur.

Kullanım: python -m araclar.tefris_bloklari          (dosyayı yazar)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
KAYNAK = "ref_katalog/TEK_KAT_PREFABRIK_PLANLARI.dxf"
CIKTI = KOK / "kurallar" / "prefabrik" / "tefris_bloklari.json"
# blok → (kutu x0, y0, x1, y1; oda içine bakan yön katalog planında)
KUTULAR = {
    "klozet": ((4668.0, 4447.0, 4743.0, 4497.0), "-x"),
    "dus": ((4659.0, 4511.0, 4743.0, 4595.0), "-x"),
    "lavabo": ((4589.0, 4409.0, 4653.0, 4463.0), "+y"),
    "buzdolabi": ((4353.0, 4836.0, 4425.0, 4903.0), "-y"),
    "ocak": ((4273.0, 4838.0, 4335.0, 4902.3), "-y"),
    "evye": ((4148.0, 4846.0, 4250.0, 4898.5), "-y"),
    "masa": ((3987.0, 4673.5, 4114.0, 4804.5), "+x"),        # dört sandalyesiyle
    "televizyon": ((3987.0, 4483.5, 4019.0, 4636.0), "+x"),
    "koltuk": ((4039.0, 4420.5, 4189.0, 4497.5), "+y"),
    "sehpa": ((4099.0, 4547.0, 4171.5, 4619.5), "-x"),
    "cift_yatak": ((4454.5, 4698.5, 4717.0, 4903.5), "-y"),  # başlığı ve iki komodiniyle
    "tek_yatak": ((4650.5, 4203.5, 4742.5, 4405.5), "-y"),
    "komodin": ((4602.0, 4361.5, 4645.0, 4405.5), "-y"),
    "gardirop": ((4590.0, 4597.5, 4742.5, 4650.0), "+y"),
}
# taşınabilir eşya (D-297): İş Emri'nin planı katalog planının x aynasıdır; biçim de o aynadaki gibi alınır
AYNADA = ("masa", "televizyon", "koltuk", "sehpa", "cift_yatak", "tek_yatak", "komodin", "gardirop")
DUVAR_Y = 4902.51                                            # "-y" eşyanın dayandığı arka duvarın iç yüzü (buzdolabının ve tezgâhın sırtı)


def _cizgiler(doc) -> list:
    """Tefriş katmanlarının çizgileri (bloklar açılarak), WCS cm. Yazı ve ölçü eşya değildir: bloğun içinden çıkanı da alınmaz
    (yazının çerçevesi makinedeki yazı tipine göre değişir)."""
    from ezdxf import disassemble
    YAZI = ("MTEXT", "TEXT", "ATTRIB", "ATTDEF", "DIMENSION")

    def tefris(e):
        return e.dxf.layer.lower().startswith("tefri")
    x0 = min(k[0][0] for k in KUTULAR.values()) - 500; x1 = max(k[0][2] for k in KUTULAR.values()) + 500
    out = []
    ents = [e for e in doc.modelspace() if tefris(e) and e.dxftype() not in YAZI]
    bloktaki = [g for e in doc.modelspace().query("INSERT") if not tefris(e) for g in disassemble.recursive_decompose([e])
                if tefris(g)]       # sehpa başka katmandaki bloğun içinde (D-297)
    parcalar = [g for g in [*disassemble.recursive_decompose(ents), *bloktaki] if g.dxftype() not in YAZI]
    for p in disassemble.to_primitives(parcalar, max_flattening_distance=0.05):
        v = [(a.x, a.y) for a in p.vertices()]
        if len(v) > 1 and x0 < v[0][0] < x1:
            out.append(v)
    return out


def _sade(P: list) -> list:
    """Yuvarlanmış noktalar; art arda aynı nokta bir kez."""
    out = []
    for u, v in P:
        q = [round(u, 2) + 0.0, round(v, 2) + 0.0]
        if not out or out[-1] != q:
            out.append(q)
    return out


def bloklar(doc) -> dict:
    C = _cizgiler(doc)
    out = {}
    for ad, ((x0, y0, x1, y1), ic) in KUTULAR.items():
        S = [v for v in C if all(x0 <= a <= x1 and y0 <= b <= y1 for a, b in v)]
        xs = [a for v in S for a, _ in v]; ys = [b for v in S for _, b in v]
        if ic == "-x":                                       # sırt sağ duvarda: v sola, u aşağıdan yukarı
            sirt, orta = max(xs), (min(ys) + max(ys)) / 2
            donustur = lambda a, b: (b - orta, sirt - a)
        elif ic == "-y":                                     # sırt üst duvarda: v aşağı, u sağdan sola
            sirt, orta = max(ys) if ad in AYNADA else DUVAR_Y, (min(xs) + max(xs)) / 2
            donustur = lambda a, b: (orta - a, sirt - b)
        elif ic == "+x":                                     # sırt sol duvarda: v sağa, u yukarıdan aşağı
            sirt, orta = min(xs), (min(ys) + max(ys)) / 2
            donustur = lambda a, b: (orta - b, a - sirt)
        else:                                                # "+y": sırt alt duvarda
            sirt, orta = min(ys), (min(xs) + max(xs)) / 2
            donustur = lambda a, b: (a - orta, b - sirt)
        if ad in AYNADA:
            duz = donustur
            donustur = lambda a, b, duz=duz: (-duz(a, b)[0], duz(a, b)[1])
        L = [q for q in (_sade([donustur(a, b) for a, b in v]) for v in S) if len(q) > 1]
        us = [u for q in L for u, _ in q]; vs = [v for q in L for _, v in q]
        out[ad] = {"en_cm": round(max(us) - min(us), 1), "derinlik_cm": round(max(vs) - min(vs), 1)}
        if ic == "-y" and ad not in AYNADA:
            out[ad]["duvardan_cm"] = round(min(vs), 1) + 0.0
        out[ad]["cizgiler"] = sorted(L)
    return out


def veri() -> dict:
    import ezdxf
    return {"sema": "portman.prefabrik_tefris_bloklari/1", "kural": "D-295, D-296, D-297", "kaynak": KAYNAK + " › mobilyalı 60 m² plan",
            "cerceve": "cm; sırt duvarda (v = 0), ortası u = 0, oda içi +v. Yazan: python -m araclar.tefris_bloklari (elle değiştirilmez).",
            "bloklar": bloklar(ezdxf.readfile(KOK / KAYNAK))}


def main() -> int:
    d = veri()
    bas = {k: v for k, v in d.items() if k != "bloklar"}
    s = json.dumps(bas, ensure_ascii=False, indent=1)[:-2] + ',\n "bloklar": {\n'
    s += ",\n".join(f'  "{ad}": {{"en_cm": {b["en_cm"]}, "derinlik_cm": {b["derinlik_cm"]}, '
                    + (f'"duvardan_cm": {b["duvardan_cm"]}, ' if "duvardan_cm" in b else "") + '"cizgiler": [\n   '
                    + ",\n   ".join(json.dumps(q) for q in b["cizgiler"]) + "]}" for ad, b in d["bloklar"].items())
    CIKTI.write_text(s + "\n }\n}\n", encoding="utf-8")
    assert json.loads(CIKTI.read_text(encoding="utf-8")) == json.loads(json.dumps(d))
    for ad, b in d["bloklar"].items():
        print(ad, b["en_cm"], "×", b["derinlik_cm"], len(b["cizgiler"]), "çizgi")
    return 0


if __name__ == "__main__":
    sys.exit(main())
