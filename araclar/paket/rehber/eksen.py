"""BK-106 (D-198) · Rehberin çapraz cumba çatısında eksen çevirisi.

`capraz.py` çatıyı tek yönde kurar: ana çatının mahyası x yönünde, cumba ön ya da arka cephede. Mahyası y yönünde olan evde (Kerimoğlu
54 m²: cumba sağ cephede) girdiler x ↔ y aynalanır (`cevir_girdi`), aynı kod koşar, çıktı geri aynalanır (`cevir_cikti`). Aynalama
köşegene göre yansımadır: uzunluklar, kotlar ve parça sayıları değişmez; çatı kendi kuralını ikinci kez yazmaz (D-28).

Çıktının yansıması `sahne.js`'in okuduğu biçimde: makas, dere ve yalıtımın `yon`'u, saçak ve omeganın `o`'su çevrilir; kalkan çerçevesi
r → −π/2 − r, p → −p (yerel s'ler eksi olur); yüzün `E`, `d`, `poly`, dere noktaları yer değiştirir, yerel sıra yönü ters döner
(aşığın `bas`'ı min ↔ max); mahya çerçevesi (π/2, [0, 0], s0) ↔ (π, [s0, 0], 0). Adlardaki yön sözleri de çevrilir (sol ↔ ön, sağ ↔ arka).
"""
from __future__ import annotations

import copy
import re

_CEPHE = {"on": "sol", "sol": "on", "arka": "sag", "sag": "arka"}
_SOZ = {"sol": "ön", "sağ": "arka", "ön": "sol", "arka": "sağ", "solu": "önü", "sağı": "arkası", "önü": "solu", "arkası": "sağı",
        "Sol": "Ön", "Sağ": "Arka", "Ön": "Sol", "Arka": "Sağ"}
_SOZ_RE = re.compile(r"(?<![\wçğıöşüÇĞİÖŞÜ])(" + "|".join(sorted(_SOZ, key=len, reverse=True)) + r")(?![\wçğıöşüÇĞİÖŞÜ])")


def soz(s):
    """Yazıdaki yön sözlerini çevirir (aynalanmış çerçevenin adı → evin gerçek yönü)."""
    return _SOZ_RE.sub(lambda m: _SOZ[m.group(1)], s) if isinstance(s, str) else s


def _n(p):
    return [p[1], p[0], *p[2:]]


def _kutu(k):
    """(x0, y0, x1, y1, …) → (y0, x0, y1, x1, …)."""
    return type(k)([k[1], k[0], k[3], k[2], *k[4:]])


def _duzlem(d: dict) -> dict:
    d = dict(d)
    d["plan"] = [_n(p) for p in d["plan"]]
    d["yukari"] = _n(d["yukari"])
    d["sacak"] = {("y" if k == "x" else "x"): v for k, v in d["sacak"].items()}
    if d.get("karkas"):
        d["karkas"] = [_n(p) for p in d["karkas"]]
    return d


def cevir_tanim(T: dict) -> dict:
    """Çatı tanımının (`cati_serit`) x ↔ y aynası. Parçaların `a` (mahya boyunca) ve `b` (makas boyunca) aralıkları eksenden bağımsızdır."""
    T = copy.deepcopy(T)
    T["duzlemler"] = [_duzlem(d) for d in T["duzlemler"]]
    for k in T.get("kalkanlar", []):
        k["eksen"] = "y" if k["eksen"] == "x" else "x"
    for q in T["parcalar"]:
        q["mahya"] = [_n(p) for p in q["mahya"]]
        if "cephe" in q:
            q["cephe"] = _CEPHE[q["cephe"]]
    for m in T.get("mahal_catilari", []):
        m["kutu"] = _kutu(tuple(m["kutu"]))
        m["duzlem"] = _duzlem(m["duzlem"])
        m["yuksek_yan"] = _CEPHE[m["yuksek_yan"]]
        m["kolonlar"] = [_kutu(tuple(k)) for k in m.get("kolonlar", [])]
        m["kirisler"] = [_kutu(tuple(k)) for k in m.get("kirisler", [])]
        m["egik_kirisler"] = [_kutu(tuple(k)) for k in m.get("egik_kirisler", [])]
    return T


class _Duvar:
    def __init__(self, d):
        self.tur, self.yon, self.a0, self.a1, self.h, self.c = d.tur, ("y" if d.yon == "x" else "x"), d.a0, d.a1, d.h, d.c
        self.panolar = d.panolar                      # boşluklar duvar boyunca (a); ayna yalnız yönü değiştirir


class _Plan:
    """`capraz.cati`'nin okuduğu kadarıyla planın aynası (duvarlar; girintili gövde bu yoldan kurulmaz)."""

    def __init__(self, plan):
        self.girintili = False
        self.duvarlar = [_Duvar(d) for d in plan.duvarlar]


def cevir_girdi(HZ: dict, plan, IFC: dict, baslangic: dict):
    HZ2 = dict(HZ, **({"govde": [_n(p) for p in HZ["govde"]]} if HZ.get("govde") else {}), cati_serit=cevir_tanim(HZ["cati_serit"]),
               baglantilar=[dict(b, rect=_kutu(tuple(b["rect"]))) if "rect" in b else b for b in HZ.get("baglantilar", [])])
    IFC2 = {n: (k[1], k[0], k[2], k[4], k[3], k[5]) for n, k in IFC.items()}
    bas2 = {("y" if k == "x" else "x" if k == "y" else k): v for k, v in (baslangic or {}).items()}
    return HZ2, _Plan(plan), IFC2, bas2


def cevir_cikti(GC: dict, PI: float, parcalar: list, girinti: bool = False) -> dict:
    """`capraz.cati`'nin aynalanmış çerçevedeki çıktısı → evin gerçek çerçevesi. `girinti` (BK-112): çıktı `girinti.cati`'nin
    (ana çatı + paralel cumba, mahya y yönünde): çapraz cumbaya özgü anahtarlar yoktur."""
    soz_, ad_ = soz, soz
    if girinti:                                   # parça adı ("ön cumba") ve düzlem adı ("ana çatı sol") evin gerçek yönündedir: çevrilmez;
        adlar = sorted((q["ad"] for q in parcalar), key=len, reverse=True)   # yalnız aynalı çerçevede üretilen yön sözü çevrilir

        def soz_(s):
            if not isinstance(s, str):
                return s
            for i, a in enumerate(adlar):
                s = s.replace(a, f"\x00{i}\x00")
            s = soz(s)
            for i, a in enumerate(adlar):
                s = s.replace(f"\x00{i}\x00", a)
            return s

        def ad_(s):
            return s
    y = {"x": "y", "y": "x"}
    o = {"h": "v", "v": "h"}
    for m in GC["makas"]:
        m["yon"] = y[m["yon"]]
        for k in ("cati", "kaynak"):
            if k in m:
                m[k] = ad_(m[k])
    for s in GC["sacak"]:
        s["o"], s["ad"] = o[s["o"]], ad_(s["ad"])
        if "not" in s:
            s["not"] = soz(s["not"])
    for h in GC["dere_hat"]:
        h["yon"], h["ad"] = y[h["yon"]], ad_(h["ad"])
    for w in GC["omega_duvar"]:
        w["o"], w["yer"] = o[w["o"]], soz_(w["yer"])
    for k in GC["kalkan"]:
        k["r"] = -PI / 2 - k["r"]
        while k["r"] <= -PI + 1e-9:
            k["r"] += 2 * PI
        k["O"] = _n(k["O"])
        k["p"] = -k["p"]
        for a in ("uc", "duvar"):
            k[a] = {u: -v for u, v in k[a].items()}
        k["sm"] = -k["sm"]
        k["ad"] = soz_(k["ad"])
    for Y in GC["yuz"].values():
        Y["E"], Y["d"] = _n(Y["E"]), _n(Y["d"])
        Y["poly"] = [_n(p) for p in Y["poly"]]
        if "poly_asik" in Y:
            Y["poly_asik"] = [_n(p) for p in Y["poly_asik"]]
        if "dere" in Y:
            Y["dere"] = [_n(p) for p in Y["dere"]]
            Y["dere_yan"] = soz(Y["dere_yan"])
        Y["eksen"], Y["ad"] = y[Y["eksen"]], ad_(Y["ad"])
    for a in GC["asik"].values():
        a["bas"] = "max" if a["bas"] == "min" else "min"
    for m in GC["mahya"]:
        if abs(m["r"] - PI / 2) < 1e-9:
            m["r"], m["O"], m["s0"] = PI, [m["s0"], 0], 0
        else:
            m["r"], m["s0"], m["O"] = PI / 2, m["O"][0], [0, 0]
    izo = GC["izo"]
    izo["ana"]["yon"], izo["ana"]["serme"] = y[izo["ana"]["yon"]], soz(izo["ana"]["serme"])
    for i, e in enumerate(izo["ek"]):
        izo["ek"][i] = ({"yon": "y", "y": e["x"], "x0": e["y0"], "x1": e["y1"]} if e["yon"] == "x" else {"yon": "x", "x": e["y"], "y0": e["x0"], "y1": e["x1"]}) | {
            "L": e["L"], "ad": e["ad"], "bu": e["bu"], "serme": soz(e["serme"])}
    for i in GC["inisler"]:
        i["hat"], i["duvar"] = ad_(i["hat"]), ad_(i["duvar"])
        if "dis" in i:
            i["dis"] = 1 - i["dis"]
    GC["hatlar"] = [ad_(h) for h in GC["hatlar"]]
    for h in GC["sacak_hatlari"]:
        h["ad"] = ad_(h["ad"])
        h["dik"] = not h.get("dik", False)
    if girinti and isinstance(GC.get("birlesim"), dict):   # 71 m² (`cati_birlesimi: "kalkan_damlaligi"`): kalkan duvarı aynada y = sabit olur
        B = GC["birlesim"]
        for d_ in B["duvar"]:
            d_["eksen"] = "y"
        for k_ in B["kirma"]:
            k_["p"], k_["q"] = _n(k_["p"]), _n(k_["q"])
            k_["ust"] = [[_n(a), _n(b)] for a, b in k_["ust"]]
            k_["alt"] = [[_n(a), _n(b)] for a, b in k_["alt"]]
    GC["parcalar"] = parcalar
    if not girinti:
        GC["tepe_nokta"] = tuple(_n(list(GC["tepe_nokta"])))
        GC["ana"] = next(q for q in parcalar if q["rol"] == "ana")
        GC["cumba"] = next(q for q in parcalar if q["rol"] == "cumba")
    GC["aynali"] = True
    return GC
