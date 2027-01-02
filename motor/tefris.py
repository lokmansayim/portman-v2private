"""Kat planında tefriş (İE-54, D-295; Lokman, 2 Ocak 2027 07:54:35 UTC: "bayi iç planda tefrişatta istiyor … vasistas penceresi Klozetin
üstüne koyuluyor"; kart 08:11:42 UTC: "Evet, önce yalnız banyo").

Yalnız İş Emri `cikti.tefris` yazarsa çalışır. Kural `kurallar/prefabrik/tefris.json`, eşyanın biçimi katalogdan (`tefris_bloklari.json`).
Plan okunur, değiştirilmez: duvar, kapı, pencere, liste aynı. Onaylı örneği olmayan banyoda yer uydurulmaz, açık hata verilir (K21).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from shapely.geometry import Polygon, box

from . import geometry as G

_KURALLAR = Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik"
KURAL = json.loads((_KURALLAR / "tefris.json").read_text(encoding="utf-8"))["deger"]
BLOKLAR = json.loads((_KURALLAR / "tefris_bloklari.json").read_text(encoding="utf-8"))["bloklar"]
ADLAR = {"klozet": "KLOZET", "dus": "DUS_TEKNESI", "lavabo": "LAVABO"}       # DXF blok adının sonu (ASCII)
_ROT = {"+y": 0.0, "-x": 90.0, "-y": 180.0, "+x": 270.0}                     # oda içine bakan yön → blok dönüşü (blok: sırt v = 0, içeri +v)
_TERS = {"+x": "-x", "-x": "+x", "+y": "-y", "-y": "+y"}
_KURAL_YOK = "kural yok (kurallar/prefabrik/tefris.json)"


def istenen(is_emri: dict) -> list:
    """`cikti.tefris` listesi; yazılmamışsa boş. Yanlış yazım açık hata (K21)."""
    t = (is_emri.get("cikti") or {}).get("tefris")
    if t is None:
        return []
    if not isinstance(t, list) or not t or len(set(map(str, t))) != len(t) or any(o not in KURAL["odalar"] for o in t):
        raise G.IsEmriHatasi(f"cikti.tefris {' | '.join(KURAL['odalar'])} adlarının listesi olur: {t}")
    if (is_emri.get("cikti") or {}).get("plan_olcusu") != KURAL["plan_olcusu"]:
        raise G.IsEmriHatasi(f"cikti.tefris yalnız cikti.plan_olcusu: {KURAL['plan_olcusu']} ile onaylı (kurallar/prefabrik/tefris.json)")
    return t


def dunya(esya: dict, u: float, v: float) -> tuple:
    """Blok çerçevesindeki nokta → plan (cm). Ayna: u'nun işareti döner."""
    a = math.radians(esya["rot"])
    u = -u if esya["ayna"] else u
    return (esya["yer"][0] + u * round(math.cos(a)) - v * round(math.sin(a)), esya["yer"][1] + u * round(math.sin(a)) + v * round(math.cos(a)))


def cizgiler(esya: dict) -> list:
    return [[dunya(esya, u, v) for u, v in q] for q in BLOKLAR[esya["tur"]]["cizgiler"]]


def _esya(tur: str, mahal: str, ic: str, duvar: float, orta: float, ayna: bool = False) -> dict:
    """Sırtı `duvar` çizgisinde (ic yönüne dik koordinat), ortası duvar boyunca `orta`'da olan eşya."""
    b = BLOKLAR[tur]
    e = {"tur": tur, "mahal": mahal, "yer": [duvar, orta] if ic[1] == "x" else [orta, duvar], "rot": _ROT[ic], "ayna": ayna}
    p, q = dunya(e, -b["en_cm"] / 2, 0.0), dunya(e, b["en_cm"] / 2, b["derinlik_cm"])
    e["kutu"] = [min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])]
    return e


def kanat_alani(pano, ac) -> Polygon:
    """Kapı kanadının açılırken süpürdüğü çeyrek daire (cm): menteşe `G.mentese_ucu` ucunda, duvarın açıldığı yüzünde, boy = boşluk eni."""
    d = pano.duvar
    b0, b1 = pano.bosluk(ac)
    uc = G.mentese_ucu(ac)
    isaret = 1 if ac.icine_normal.startswith("+") else -1
    yuz, mentese, boyunca = d.c + isaret * d.h, (b1 if uc else b0), (-1 if uc else 1)
    r = b1 - b0
    P = [(mentese, yuz)] + [(mentese + boyunca * r * math.cos(t), yuz + isaret * r * math.sin(t)) for t in (i * math.pi / 2 / 48 for i in range(49))]
    return Polygon(P if d.yon == "x" else [(b, a) for a, b in P])


def oda_kapilari(plan, ad: str) -> list:
    """Odanın duvarındaki kapı ve geçişler: [(pano, açıklık)]."""
    return [(p, a) for p in plan.panolar for a in p.aciklar if a.tur != "pencere" and ad in (a.arasi or (a.mahal,))]


def kapi_supurmeleri(plan, ad: str) -> list:
    """Odaya açılan iç kapıların kanat alanları (tefrişli odanın her kapısı böyledir, `_kapilar_uygun`)."""
    return [kanat_alani(p, a) for p, a in oda_kapilari(plan, ad) if a.tur == "ic_kapi" and a.icine_normal]


def _kapilar_uygun(plan, ad: str, m) -> bool:
    """Onaylı örnekte banyonun kapıları iç kapıdır ve odaya açılır. Dışarı açılan kapının, geçişin ve dış kapının önünde bırakılacak boşluk
    için ölçü yok: kural yok (geometri hakemi, 2 Ocak 2027: dışarı açılan kapıda lavabo boşluğun önüne geliyordu)."""
    K = oda_kapilari(plan, ad)
    return bool(K) and all(a.tur == "ic_kapi" and a.icine_normal and m.poly.buffer(1e-3).contains(kanat_alani(p, a)) for p, a in K)


def _banyo(plan, ad: str, m) -> list:
    hata = lambda s: G.IsEmriHatasi(f"cikti.tefris: {ad}: {s}; bu durum için {_KURAL_YOK}")
    x0, y0, x1, y1 = m.poly.bounds
    if abs(box(x0, y0, x1, y1).area - m.poly.area) > 1e-6:
        raise hata("oda dikdörtgen değil")
    pencereler = [(p, a) for p in plan.panolar for a in p.aciklar if a.tur == "pencere" and a.mahal == ad]
    if len(pencereler) != 1:
        raise hata(f"odada {len(pencereler)} pencere var, kural tek vasistas için")
    p, a = pencereler[0]
    if (a.olcu or "").lower() not in {k["olcu"].lower() for k in G.PENCERE_VT["modeller"] if k.get("tur") == "vasistas"}:
        raise hata(f"pencere {a.olcu} vasistas değil")
    ic = _TERS[a.disari_normal]
    b0, b1 = p.bosluk(a)
    orta = (b0 + b1) / 2                                                       # Lokman: "vasistas penceresi Klozetin üstüne"
    dikey = ic[1] == "x"                                                       # vasistasın duvarı düşey mi
    duvar = {"+x": x0, "-x": x1, "+y": y0, "-y": y1}[ic]
    s0, s1 = (y0, y1) if dikey else (x0, x1)                                   # vasistasın duvarı boyunca odanın iki ucu
    if not _kapilar_uygun(plan, ad, m):
        raise hata("kapılardan biri odaya açılan iç kapı değil")
    supurme = kapi_supurmeleri(plan, ad)
    oda = box(x0, y0, x1, y1).buffer(1e-6)

    def uygun(e, konan):
        k = box(*e["kutu"])
        return oda.contains(k) and not any(k.intersection(box(*o["kutu"])).area > 1e-6 for o in konan) and not any(k.intersection(s).area > 1e-6 for s in supurme)
    klozet = _esya("klozet", ad, ic, duvar, orta)
    if not uygun(klozet, []):
        raise hata("klozet vasistasın ortasına sığmıyor")
    en = BLOKLAR["dus"]["en_cm"]
    koseler = []
    for uc in (s0, s1):                                                        # duş klozetin yanında, aynı duvarın köşesinde; süzgeç köşede
        e = _esya("dus", ad, ic, duvar, uc + en / 2 if uc == s0 else uc - en / 2)
        e["ayna"] = not _yani_uca_bakar(e, +1, uc, dikey)                     # süzgeç blokta u > 0 yanında
        if uygun(e, [klozet]):
            koseler.append((uc, e))
    if len(koseler) != 1:
        raise hata("duş klozetin yanındaki köşeye sığmıyor" if not koseler else "duş klozetin iki yanındaki köşeye de sığıyor")
    uc, dus = koseler[0]
    yan_ic = ("+" if uc == s0 else "-") + ("y" if dikey else "x")              # lavabonun duvarı: duşun dayandığı yan duvar
    klozet["ayna"] = _yani_uca_bakar(klozet, -1, uc, dikey)                    # sifon kolu (blokta u < 0) duştan uzak yanda, katalogdaki gibi
    k = dus["kutu"]
    if dikey:
        ara = (k[2], x1) if ic == "+x" else (x0, k[0])
    else:
        ara = (k[3], y1) if ic == "+y" else (y0, k[1])
    lavabo = _esya("lavabo", ad, yan_ic, uc, sum(ara) / 2)
    if not uygun(lavabo, [klozet, dus]):
        raise hata("lavabo duşun yanındaki duvara sığmıyor ya da kapı kanadı çarpıyor")
    return [klozet, dus, lavabo]


def _yani_uca_bakar(e: dict, u_isaret: int, uc: float, dikey: bool) -> bool:
    """Eşyanın (aynasız) u > 0 ya da u < 0 yanı, duvarın `uc` ucuna öteki yanından yakın mı."""
    yer = lambda u: dunya({**e, "ayna": False}, u, 0.0)[1 if dikey else 0]
    return abs(yer(u_isaret) - uc) < abs(yer(-u_isaret) - uc)


def yerlestir(plan) -> list:
    """`cikti.tefris`'teki odaların eşyaları: [{"tur", "mahal", "yer": [x, y] (sırtın ortası), "rot", "ayna", "kutu": [x0, y0, x1, y1]}] (cm)."""
    out = []
    for oda in istenen(plan.is_emri):
        odalar = [(ad, m) for ad, m in plan.mahaller.items() if m.tur == oda]
        if not odalar:
            raise G.IsEmriHatasi(f"cikti.tefris: planda {oda} yok")
        for ad, m in odalar:
            out += _banyo(plan, ad, m)
    return out


def denetle(doc, plan, limit: float) -> list:
    """Kaydedilmiş DXF'ten mobilya denetimi (K23): her odada üç eşya, katalog boyunda; oda içinde; birbirine ve kapı kanadına değmiyor;
    klozet ve duşun sırtı vasistasın duvarında, lavabonun sırtı duşun yaslandığı yan duvarda; klozetin ortası vasistasın ortasında; duşun
    süzgeci odanın köşesinde. Kutu dosyadaki çizgilerden, sırt ve yön dosyadaki bloğun dönüşümünden ölçülür; yerleşim hesabı okunmaz."""
    from ezdxf import bbox as ebbox
    hatalar, dosyada = [], []
    ters = {v: k for k, v in ADLAR.items()}
    pay = KURAL["duvara_dayanma_cm"]
    for e in doc.modelspace().query(f'INSERT[layer=="{KURAL["katman"]}"]'):
        b = ebbox.extents(e.virtual_entities())
        if b.extmin.x <= limit:
            dosyada.append((e.dxf.name.removeprefix("TEFRIS_"), box(b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y), e.matrix44()))
    odalar = [(ad, m) for ad, m in plan.mahaller.items() if m.tur in istenen(plan.is_emri)]
    if len(dosyada) != len(ADLAR) * len(odalar):
        hatalar.append(f"Tefriş adedi dosyada {len(dosyada)} / beklenen {len(ADLAR) * len(odalar)}")
    for ad, m in odalar:
        odada = [(t, k, M) for t, k, M in dosyada if k.centroid.within(m.poly)]
        if sorted(t for t, _, _ in odada) != sorted(ADLAR.values()):
            hatalar.append(f"Tefriş {ad}: odadaki eşya {sorted(t for t, _, _ in odada)} / beklenen {sorted(ADLAR.values())}")
            continue
        if not _kapilar_uygun(plan, ad, m):
            hatalar.append(f"Tefriş {ad}: kapılardan biri odaya açılan iç kapı değil")
        supurme = kapi_supurmeleri(plan, ad)
        for i, (t, k, M) in enumerate(odada):
            if k.difference(m.poly.buffer(1e-3)).area > 1e-6:
                hatalar.append(f"Tefriş {ad}: {t} odanın dışına taşıyor")
            blok = BLOKLAR[ters[t]]
            if any(abs(a - b) > 0.1 for a, b in zip(sorted((k.bounds[2] - k.bounds[0], k.bounds[3] - k.bounds[1])), sorted((blok["en_cm"], blok["derinlik_cm"])))):
                hatalar.append(f"Tefriş {ad}: {t} katalog boyunda değil")
            if any(k.intersection(s).area > 1e-6 for s in supurme):
                hatalar.append(f"Tefriş {ad}: kapı kanadı {t} eşyasına değiyor")
            hatalar += [f"Tefriş {ad}: {t} ile {t2} çakışıyor" for t2, k2, _ in odada[i + 1:] if k.intersection(k2).area > 1e-6]
        (p, a), = [(p, a) for p in plan.panolar for a in p.aciklar if a.tur == "pencere" and a.mahal == ad]
        x0, y0, x1, y1 = m.poly.bounds
        ic = _TERS[a.disari_normal]
        M = {ters[t]: M for t, _, M in odada}
        nokta = lambda tur, u, v: tuple(M[tur].transform((u, v, 0.0)))[:2]
        # odanın çerçevesi: d = vasistasın duvarından uzaklık, s = o duvar boyunca yer; u0…u1 = duvarın odadaki iki ucu
        cerceve = {"+x": lambda q: (q[0] - x0, q[1]), "-x": lambda q: (x1 - q[0], q[1]), "+y": lambda q: (q[1] - y0, q[0]), "-y": lambda q: (y1 - q[1], q[0])}[ic]
        uclar, boy = ((y0, y1), x1 - x0) if ic[1] == "x" else ((x0, x1), y1 - y0)
        en, der = BLOKLAR["dus"]["en_cm"], BLOKLAR["dus"]["derinlik_cm"]
        for tur in ("klozet", "dus"):
            (d0, _), (d1, _) = cerceve(nokta(tur, 0, 0)), cerceve(nokta(tur, 0, BLOKLAR[tur]["derinlik_cm"]))
            if abs(d0) > pay or d1 < d0:
                hatalar.append(f"Tefriş {ad}: {ADLAR[tur]} sırtı vasistasın duvarında değil")
        fark = abs(cerceve(nokta("klozet", 0, 0))[1] - sum(p.bosluk(a)) / 2)
        if fark > KURAL["klozet_vasistas_kacma_cm"]:
            hatalar.append(f"Tefriş {ad}: klozetin ortası vasistasın ortasından {fark:.2f} cm kaçık")
        suzgec = cerceve(nokta("dus", en / 2, 0))                              # süzgeç blokta u > 0 yanında, sırtta
        uc = min(uclar, key=lambda u: abs(u - suzgec[1]))
        if abs(suzgec[0]) > pay or abs(suzgec[1] - uc) > pay:
            hatalar.append(f"Tefriş {ad}: duşun süzgeci odanın köşesinde değil")
        (d0, s0), (_, s1) = cerceve(nokta("lavabo", 0, 0)), cerceve(nokta("lavabo", 0, 1))
        if abs(s0 - uc) > pay or (s1 - s0) * (sum(uclar) / 2 - uc) <= 0:
            hatalar.append(f"Tefriş {ad}: LAVABO sırtı duşun yaslandığı yan duvarda değil")
        if abs(d0 - (der + boy) / 2) > pay:
            hatalar.append(f"Tefriş {ad}: LAVABO duş ile karşı duvarın ortasında değil")
    return hatalar
