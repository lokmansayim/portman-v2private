"""Kat planında tefriş (İE-54, D-295; Lokman, 2 Ocak 2027 07:54:35 UTC: "bayi iç planda tefrişatta istiyor … vasistas penceresi Klozetin
üstüne koyuluyor"; kart 08:11:42 UTC: "Evet, önce yalnız banyo"). Mutfak (İE-54, D-296): kart 08:50:22 UTC "Tezgâh uzasın, iki makine";
08:46:09 UTC: "her tezgah arasına pencere koyulur diye bir kural yok bu durum opsiyonel"; 08:56:31 UTC: "pencereyi kaldır kör cephelerde
genelde pencere olmaz" (Motor pencere eklemez; mutfak penceresiz duvara gelir). Taşınabilir eşya (İE-54, D-297): 07:54:35 UTC
"koltuklarda öyle pencerelerin açılış yönüne göre koyuluyor"; 09:19:10 UTC "bu iş göreceli … bayinin müşterisi kendisi istediği gibi
dizebilir"; kart 09:25:24 UTC "Çizilsin, 'örnektir' yazılsın": dizilişi İş Emri söyler (`cikti.mobilya`), Motor yalnız denetler.

Yalnız İş Emri `cikti.tefris` ya da `cikti.mobilya` yazarsa çalışır. Kural `kurallar/prefabrik/tefris.json`, eşyanın biçimi katalogdan (`tefris_bloklari.json`).
Plan okunur, değiştirilmez: duvar, kapı, pencere, liste aynı. Onaylı örneği olmayan odada yer uydurulmaz, açık hata verilir (K21).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

from . import geometry as G

_KURALLAR = Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik"
KURAL = json.loads((_KURALLAR / "tefris.json").read_text(encoding="utf-8"))["deger"]
BLOKLAR = json.loads((_KURALLAR / "tefris_bloklari.json").read_text(encoding="utf-8"))["bloklar"]
MUTFAK, MOBILYA = KURAL["mutfak"], KURAL["mobilya"]
ADLAR = {"klozet": "KLOZET", "dus": "DUS_TEKNESI", "lavabo": "LAVABO",       # DXF blok adının sonu (ASCII)
         "buzdolabi": "BUZDOLABI", "tezgah": "TEZGAH", "ocak": "OCAK", "evye": "EVYE", "bulasik": "BULASIK_MAKINESI", "camasir": "CAMASIR_MAKINESI",
         "masa": "YEMEK_MASASI", "televizyon": "TV_UNITESI", "koltuk": "KOLTUK", "sehpa": "SEHPA", "cift_yatak": "CIFT_YATAK",
         "tek_yatak": "TEK_YATAK", "komodin": "KOMODIN", "gardirop": "GARDIROP"}
ODA_ESYASI = {"banyo": ("klozet", "dus", "lavabo"), "mutfak": ("buzdolabi", "tezgah", "ocak", "evye", "bulasik", "camasir")}
TASINIR = ("masa", "televizyon", "koltuk", "sehpa", "cift_yatak", "tek_yatak", "komodin", "gardirop")       # taşınabilir eşya (D-297)
_DUVAR_IC = {"on": "+y", "arka": "-y", "sol": "+x", "sag": "-x"}             # mutfak duvarı → oda içine bakan yön
_DUVAR_UCLARI = {"on": ("sol", "sag"), "arka": ("sol", "sag"), "sol": ("on", "arka"), "sag": ("on", "arka")}     # duvarın küçük ve büyük koordinatlı ucu
_YUKSEK = ("televizyon", "gardirop")                                        # pencereyi kapatan eşya
_BAKAR = {"on": "-y", "arka": "+y", "sol": "-x", "sag": "+x"}                 # eşyanın önünün baktığı yan → yön
_ROT = {"+y": 0.0, "-x": 90.0, "-y": 180.0, "+x": 270.0}                     # oda içine bakan yön → blok dönüşü (blok: sırt v = 0, içeri +v)
_TERS = {"+x": "-x", "-x": "+x", "+y": "-y", "-y": "+y"}
_KURAL_YOK = "kural yok (kurallar/prefabrik/tefris.json)"


def var_mi(is_emri: dict) -> bool:
    """İş Emri tefriş anahtarlarından birini yazıyor mu (yazmayan İş Emri'nin çizimi aynen kalır)."""
    return any((is_emri.get("cikti") or {}).get(k) is not None for k in ("tefris", "mutfak", "mobilya"))


def mobilya(is_emri: dict) -> list:
    """`cikti.mobilya`: [{tur, mahal, yer_cm: [x, y] (eşyanın sol alt köşesi, plan cm), bakar: on | arka | sol | sag}]; yazılmamışsa boş."""
    L = (is_emri.get("cikti") or {}).get("mobilya")
    if L is None:
        return []
    sayi = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    if not isinstance(L, list) or not L:
        raise G.IsEmriHatasi(f"cikti.mobilya eşyaların listesi olur: {L}")
    for e in L:
        if (not isinstance(e, dict) or set(e) != {"tur", "mahal", "yer_cm", "bakar"} or e["tur"] not in TASINIR or not isinstance(e["mahal"], str)
                or not isinstance(e["yer_cm"], list) or len(e["yer_cm"]) != 2 or not all(map(sayi, e["yer_cm"])) or e["bakar"] not in list(_BAKAR)):
            raise G.IsEmriHatasi(f"cikti.mobilya eşyası {{tur: {' | '.join(TASINIR)}, mahal, yer_cm: [x, y] (sol alt köşe), bakar: on | arka | sol | sag}} olur: {e}")
    if (is_emri.get("cikti") or {}).get("plan_olcusu") != KURAL["plan_olcusu"]:
        raise G.IsEmriHatasi(f"cikti.mobilya yalnız cikti.plan_olcusu: {KURAL['plan_olcusu']} ile onaylı (kurallar/prefabrik/tefris.json)")
    return L


def istenen(is_emri: dict) -> list:
    """`cikti.tefris` listesi; yazılmamışsa boş. Yanlış yazım açık hata (K21)."""
    t, mutfak = ((is_emri.get("cikti") or {}).get(k) for k in ("tefris", "mutfak"))
    if t is None and mutfak is None:
        return []
    if t is None:
        raise G.IsEmriHatasi("cikti.mutfak yalnız cikti.tefris listesinde mutfak varken yazılır")
    if not isinstance(t, list) or not t or len(set(map(str, t))) != len(t) or any(o not in KURAL["odalar"] for o in t):
        raise G.IsEmriHatasi(f"cikti.tefris {' | '.join(KURAL['odalar'])} adlarının listesi olur: {t}")
    if (is_emri.get("cikti") or {}).get("plan_olcusu") != KURAL["plan_olcusu"]:
        raise G.IsEmriHatasi(f"cikti.tefris yalnız cikti.plan_olcusu: {KURAL['plan_olcusu']} ile onaylı (kurallar/prefabrik/tefris.json)")
    if ("mutfak" in t) != (mutfak is not None):
        raise G.IsEmriHatasi("cikti.tefris'te mutfak ile cikti.mutfak birlikte yazılır (mutfağın odasını ve duvarını İş Emri söyler)")
    if mutfak is not None:
        if (not isinstance(mutfak, dict) or set(mutfak) != {"mahal", "duvar", "buzdolabi"} or not all(isinstance(v, str) for v in mutfak.values())
                or mutfak["duvar"] not in _DUVAR_IC
                or mutfak["buzdolabi"] not in _DUVAR_UCLARI[mutfak["duvar"]]):
            raise G.IsEmriHatasi("cikti.mutfak {mahal, duvar: on | arka | sol | sag, buzdolabi: duvarın bir ucu (on ve arka duvarda sol | sag, "
                                 f"yan duvarda on | arka)}} olur: {mutfak}")
    return t


def banyolar(esyalar: list) -> set:
    """Yazısı tek satır olan odalar (D-295 madde 7); mutfağın odasında yazı iki satır kalır."""
    return {e["mahal"] for e in esyalar if e["tur"] in ODA_ESYASI["banyo"]}


def blok(tur: str, en: float | None = None) -> dict:
    """Eşyanın biçimi: katalogdan; tezgâh ve makineler dikdörtgendir (ölçüleri kural satırından; tezgâhın eni duvardan)."""
    if tur in BLOKLAR:
        return BLOKLAR[tur]
    en, der = (en, MUTFAK["tezgah_derinlik_cm"]) if tur == "tezgah" else (MUTFAK["makine_cm"], MUTFAK["makine_cm"])
    return {"en_cm": en, "derinlik_cm": der, "cizgiler": [[[-en / 2, 0.0], [en / 2, 0.0], [en / 2, der], [-en / 2, der], [-en / 2, 0.0]]]}


def dunya(esya: dict, u: float, v: float) -> tuple:
    """Blok çerçevesindeki nokta → plan (cm). Ayna: u'nun işareti döner."""
    a = math.radians(esya["rot"])
    u = -u if esya["ayna"] else u
    return (esya["yer"][0] + u * round(math.cos(a)) - v * round(math.sin(a)), esya["yer"][1] + u * round(math.sin(a)) + v * round(math.cos(a)))


def cizgiler(esya: dict) -> list:
    return [[dunya(esya, u, v) for u, v in q] for q in blok(esya["tur"], esya.get("en_cm"))["cizgiler"]]


def _esya(tur: str, mahal: str, ic: str, duvar: float, orta: float, ayna: bool = False, en: float | None = None) -> dict:
    """Sırtı `duvar` çizgisinde (ic yönüne dik koordinat), ortası duvar boyunca `orta`'da olan eşya."""
    b = blok(tur, en)
    e = {"tur": tur, "mahal": mahal, "yer": [duvar, orta] if ic[1] == "x" else [orta, duvar], "rot": _ROT[ic], "ayna": ayna}
    if en is not None:
        e["en_cm"] = en
    v = b.get("duvardan_cm", 0.0)
    p, q = dunya(e, -b["en_cm"] / 2, v), dunya(e, b["en_cm"] / 2, v + b["derinlik_cm"])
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


def _mutfak_duvari(plan, ad: str, duvar: str) -> tuple:
    """Mutfağın duvarı: (ic, duvar yüzü, s0, s1). Tezgâhın arkası boydan boya duvar; iki ucu da duvara dayanır (onaylı örnekte böyle)."""
    hata = lambda s: G.IsEmriHatasi(f"cikti.mutfak: {ad}: {s}; bu durum için {_KURAL_YOK}")
    m = plan.mahaller.get(ad)
    if m is None or m.acik:
        raise G.IsEmriHatasi(f"cikti.mutfak: planda {ad} adında kapalı mahal yok")
    ic = _DUVAR_IC[duvar]
    dikey = ic[1] == "x"
    x0, y0, x1, y1 = m.poly.bounds
    yuz = {"+x": x0, "-x": x1, "+y": y0, "-y": y1}[ic]
    der = max(blok(t, 1.0)["derinlik_cm"] + blok(t, 1.0).get("duvardan_cm", 0.0) for t in ODA_ESYASI["mutfak"])
    d0, d1 = sorted((yuz, yuz + (der if ic[0] == "+" else -der)))
    serit = m.poly.intersection(box(d0, y0, d1, y1) if dikey else box(x0, d0, x1, d1))      # duvarın önünde en derin eşya kadar şerit
    a0, b0, a1, b1 = serit.bounds
    if serit.geom_type != "Polygon" or abs(box(a0, b0, a1, b1).area - serit.area) > 1e-6:
        raise hata(f"{duvar} duvarın önü düz bir şerit değil")
    s0, s1 = (b0, b1) if dikey else (a0, a1)
    duvarlar = unary_union([box(*d) for d in _duvarlar(plan)])
    dis = yuz - 1.0 if ic[0] == "+" else yuz + 1.0                            # duvarın 1 cm içi
    arka = box(min(yuz, dis), s0, max(yuz, dis), s1) if dikey else box(s0, min(yuz, dis), s1, max(yuz, dis))
    yanlar = [box(d0, s0 - 1, d1, s0), box(d0, s1, d1, s1 + 1)] if dikey else [box(s0 - 1, d0, s0, d1), box(s1, d0, s1 + 1, d1)]
    if any(k.difference(duvarlar).area > 1e-6 for k in [arka] + yanlar):
        raise hata(f"{duvar} duvar boydan boya duvar değil ya da bir ucu duvara dayanmıyor")
    return ic, yuz, s0, s1


def _duvarlar(plan) -> list:
    """Duvarın plandaki dolu alanı ve pencere boşlukları; kapı ve geçiş boşluğu dolu sayılmaz."""
    return ([r for p in plan.panolar for r in p.rects()] + [p.bosluk_dortgeni(a) for p in plan.panolar for a in p.aciklar if a.tur == "pencere"]
            + [k.rect for k in plan.koseler])


def _onu(p, a) -> Polygon:
    """Açıklığın önünde, boşluğun eni kadar derin kare (duvarın iki yanında)."""
    b0, b1 = p.bosluk(a); d = p.duvar; r = b1 - b0
    return box(b0, d.c - d.h - r, b1, d.c + d.h + r) if d.yon == "x" else box(d.c - d.h - r, b0, d.c + d.h + r, b1)


def yazi_engelleri(plan, ad: str) -> list:
    """Odanın yazısının değmediği kapı yerleri (D-297): iç kapının yayı; dış kapıda kapının önündeki kare (menteşesi iki çizimde ayrı okunabilir)."""
    return kapi_supurmeleri(plan, ad) + [_onu(p, a) for p, a in oda_kapilari(plan, ad) if a.tur == "dis_kapi"]


def kapi_onleri(plan, ad: str) -> list:
    """Odanın her kapı ve geçişinin önünde, boşluğun eni kadar derin kare (duvarın iki yanında): kanat hangi uçtan açılırsa açılsın bu
    karenin içindedir. Dış kapının menteşesi iki çizimde ayrı okunabildiği için mutfakta kanadın kendisi değil bu kare boş kalır."""
    return [_onu(p, a) for p, a in oda_kapilari(plan, ad)]


def yan_pencere_onleri(plan, ad: str, ic: str) -> list:
    """Odanın öteki duvarlarındaki pencereler (1 cm payla): buzdolabı ve tezgâh yan duvardaki pencereyi kapatmaz."""
    return [box(*p.bosluk_dortgeni(a)).buffer(1.0) for p in plan.panolar for a in p.aciklar
            if a.tur == "pencere" and a.mahal == ad and a.disari_normal != _TERS[ic]]


def _tezgah_penceresi(plan, ad: str, ic: str) -> list:
    """Mutfak duvarındaki pencereler. Onaylı örnekte o duvar kör cephedir (Lokman, 2 Ocak 2027 08:56:31 UTC)."""
    return [a for p in plan.panolar for a in p.aciklar if a.tur == "pencere" and a.mahal == ad and a.disari_normal == _TERS[ic]]


def _mutfak(plan) -> list:
    """Buzdolabı duvarın yazılan ucunda, tezgâh öteki uca kadar; ocak ve evye katalogdaki yerinde, tezgâhın ucunda çamaşır, yanında bulaşık
    makinesi. Duvarda pencere yoktur (kör cephe); varsa kural yok."""
    istek = plan.is_emri["cikti"]["mutfak"]
    ad, hata = istek["mahal"], lambda s: G.IsEmriHatasi(f"cikti.mutfak: {istek['mahal']}: {s}; bu durum için {_KURAL_YOK}")
    ic, yuz, s0, s1 = _mutfak_duvari(plan, ad, istek["duvar"])
    dikey = ic[1] == "x"
    bastan = istek["buzdolabi"] == _DUVAR_UCLARI[istek["duvar"]][0]            # buzdolabı duvarın küçük koordinatlı ucunda mı
    bas, son, yon = (s0, s1, 1.0) if bastan else (s1, s0, -1.0)
    yer = lambda u: bas + yon * u                                              # buzdolabının ucundan uzaklık → plan koordinatı
    toplam = abs(son - bas)
    dolap, makine = BLOKLAR["buzdolabi"]["en_cm"], MUTFAK["makine_cm"]
    t0 = dolap + MUTFAK["buzdolabi_tezgah_arasi_cm"]
    boy = toplam - t0
    if boy > MUTFAK["tezgah_en_cok_cm"] + 1e-6:
        raise hata(f"tezgâh {boy:g} cm olur, onaylı örnekte en çok {MUTFAK['tezgah_en_cok_cm']:g} cm")
    ocak = t0 + MUTFAK["ocak_basi_cm"] + BLOKLAR["ocak"]["en_cm"] / 2
    evye = t0 + MUTFAK["evye_basi_cm"] + BLOKLAR["evye"]["en_cm"] / 2
    if _tezgah_penceresi(plan, ad, ic):
        raise hata(f"{istek['duvar']} duvarda pencere var, onaylı örnekte mutfak penceresiz duvarda")
    bulasik, camasir = toplam - 1.5 * makine, toplam - makine / 2
    if evye - BLOKLAR["evye"]["en_cm"] / 2 < ocak + BLOKLAR["ocak"]["en_cm"] / 2 - 1e-6 or evye + BLOKLAR["evye"]["en_cm"] / 2 > bulasik - makine / 2 + 1e-6:
        raise hata("ocak, evye ve iki makine tezgâha sığmıyor")
    out = [_esya("buzdolabi", ad, ic, yuz, yer(dolap / 2)), _esya("tezgah", ad, ic, yuz, yer(t0 + boy / 2), en=boy), _esya("ocak", ad, ic, yuz, yer(ocak)),
           _esya("evye", ad, ic, yuz, yer(evye)), _esya("bulasik", ad, ic, yuz, yer(bulasik)), _esya("camasir", ad, ic, yuz, yer(camasir))]
    for e in out[:4]:
        e["ayna"] = not _yani_uca_bakar(e, -1, bas, dikey)                     # blokta u < 0 yanı buzdolabının yanındadır (evyenin gözü ocağa yakın)
    engel = [("kapının önüne", k) for k in kapi_onleri(plan, ad)] + [
        ("yan duvardaki pencerenin önüne", k) for k in yan_pencere_onleri(plan, ad, ic)]
    for e in out[:2]:
        for ne, k in engel:
            if k.intersection(box(*e["kutu"])).area > 1e-6:
                raise hata(f"{ADLAR[e['tur']]} {ne} geliyor")
    return out


def dilimler(alan, en: float) -> list:
    """Alanın `en` cm'lik düşey dilimlerinin kutuları: eğri kenarlı alanın (kapı yayı) kutularla yaklaşığı."""
    x0, y0, x1, y1 = alan.bounds
    L = [alan.intersection(box(x0 + i * en, y0, min(x0 + (i + 1) * en, x1), y1)) for i in range(math.ceil((x1 - x0) / en - 1e-9))]
    return [d.bounds for d in L if d.area > 1e-6]


def pencere_kanatlari(pano, ac) -> list:
    """Pencerenin odaya açılan kanatlarının süpürdüğü dikdörtgenler (cm; kanadın eni kadar derin), ön onay çiziminin görünüşündeki açılışla
    aynı (`dxf_out._on_pencere`): bölmesiz pencerede dışarıdan bakınca sol yarı; bölmeli pencerede kanat bölmeleri; sürgülüde ve vasistasta yok."""
    bolmeler = ac.bolmeler or (None if ac.acilis else G.PENCERE_BOLMELERI.get(ac.olcu))
    vasistas = {k["olcu"] for k in G.PENCERE_VT["modeller"] if k.get("tur") == "vasistas"}
    d = pano.duvar
    b0, b1 = pano.bosluk(ac)
    if bolmeler:
        araliklar, x = [], 0.0
        for b in bolmeler:
            x += float(b["en_cm"])
            araliklar += [(x - float(b["en_cm"]), x)] if b["tur"] == "kanat" else []
    else:
        araliklar = [] if ac.acilis or ac.olcu in vasistas else [(0.0, (b1 - b0) / 2)]
    out = []
    for p, q in araliklar:
        a0, a1 = (b0 + p, b0 + q) if ac.disari_normal in ("-y", "+x") else (b1 - q, b1 - p)        # dışarıdan bakanın solu: duvar ekseninin küçük ya da büyük ucu
        c0, c1 = sorted((d.c, d.c + (d.h + q - p) * (1 if _TERS[ac.disari_normal][0] == "+" else -1)))
        out.append(box(a0, c0, a1, c1) if d.yon == "x" else box(c0, a0, c1, a1))
    return out


def _mobilya_engelleri(plan, ad: str) -> list:
    """Odada taşınabilir eşyanın gelemeyeceği yerler: [(eşya türleri, neden, alan)]. Kapı önü ve açılan kanat bütün eşyaya kapalıdır; yerden
    `masa_pencere_esigi_cm` ve yukarıda başlayan pencerenin kanadı masanın üstünden geçer. Televizyon ve gardırop pencerenin ve kubbenin
    önündeki kareye (`_onu`) gelmez; kubbe kapı değildir, önünde alçak eşya durabilir."""
    A = oda_kapilari(plan, ad)
    out = [(TASINIR, "kapının önüne", _onu(p, a)) for p, a in A if a.tur != "kubbe"] + [(_YUKSEK, "kubbenin önüne", _onu(p, a)) for p, a in A if a.tur == "kubbe"]
    istek = (plan.is_emri["cikti"].get("mutfak") or {}) if "mutfak" in istenen(plan.is_emri) else {}
    if istek.get("mahal") == ad:                                               # tezgâhın önündeki geçiş
        ic, yuz, s0, s1 = _mutfak_duvari(plan, ad, istek["duvar"])
        d0, d1 = sorted((yuz, yuz + (MUTFAK["tezgah_derinlik_cm"] + MOBILYA["tezgah_onu_cm"]) * (1 if ic[0] == "+" else -1)))
        out.append((TASINIR, f"tezgâhın önündeki {MOBILYA['tezgah_onu_cm']:g} cm geçişe", box(d0, s0, d1, s1) if ic[1] == "x" else box(s0, d0, s1, d1)))
    for p in plan.panolar:
        for a in p.aciklar:
            if a.tur == "pencere" and a.mahal == ad:
                yuksekte = G.pencere_kurali(a.olcu).esik >= MOBILYA["masa_pencere_esigi_cm"]
                out += [(tuple(t for t in TASINIR if not (yuksekte and t == "masa")), "pencerenin açılan kanadının önüne", k) for k in pencere_kanatlari(p, a)]
                out.append((_YUKSEK, "pencerenin önüne", _onu(p, a)))
    return out


def _alan(e: dict):
    """Yerleşimdeki eşyanın plandaki dolu yeri."""
    return _dolu([[dunya(e, u, v) for u, v in q] for q in BLOKLAR[e["tur"]]["cizgiler"]])


def _dolu(cizgiler_: list):
    """Çizgilerin çevrelediği alan (çift yatağın ayak ucunun iki yanı ve sandalyelerin arası boştur)."""
    L = [LineString(q) for q in cizgiler_]
    dolu = unary_union([*polygonize(unary_union(L)), *(q.convex_hull for q in L)])
    parca = list(dolu.geoms) if dolu.geom_type != "Polygon" else [dolu]
    return unary_union([Polygon(g.exterior) for g in parca if g.geom_type == "Polygon"])


def _mobilya_hatalari(plan, tasinir: list, sabit: list) -> list:
    """Taşınabilir eşyanın (tür, mahal, dolu yer) bulguları: odasında, birbirine ve sabit eşyaya girmiyor, kapalı yerlere gelmiyor."""
    out = []
    for i, (t, ad, k) in enumerate(tasinir):
        if k.difference(plan.mahaller[ad].poly.buffer(1e-3)).area > 1e-6:
            out.append(f"{ad}: {ADLAR[t]} odanın dışına taşıyor")
        out += [f"{ad}: {ADLAR[t]} ile {ADLAR[t2]} çakışıyor" for t2, k2 in [(t2, k2) for t2, _, k2 in tasinir[i + 1:]] + sabit if k.intersection(k2).area > 1e-6]
        out += [f"{ad}: {ADLAR[t]} {ne} geliyor" for turler, ne, alan in _mobilya_engelleri(plan, ad) if t in turler and k.intersection(alan).area > 1e-6]
    return out


def mobilya_kutusu(e: dict) -> tuple:
    """İş Emri'ndeki eşyanın plandaki kutusu: sol alt köşe ve katalogdaki boy; yana bakan eşyada en ile derinlik yer değiştirir."""
    b = BLOKLAR[e["tur"]]
    w, h = (b["derinlik_cm"], b["en_cm"]) if _BAKAR[e["bakar"]][1] == "x" else (b["en_cm"], b["derinlik_cm"])
    x, y = map(float, e["yer_cm"])
    return x, y, x + w, y + h


def _mobilya_esyasi(e: dict) -> dict:
    x0, y0, x1, y1 = mobilya_kutusu(e)
    ic = _BAKAR[e["bakar"]]
    return _esya(e["tur"], e["mahal"], ic, {"+x": x0, "-x": x1, "+y": y0, "-y": y1}[ic], (y0 + y1) / 2 if ic[1] == "x" else (x0 + x1) / 2)


def _mobilya(plan, sabit: list) -> list:
    """`cikti.mobilya`'daki eşyalar yazıldıkları yerde. Diziliş örnektir, Motor yer seçmez ve düzeltmez; yanlış yer açık hatadır (K21)."""
    out = []
    for e in mobilya(plan.is_emri):
        m = plan.mahaller.get(e["mahal"])
        if m is None or m.acik:
            raise G.IsEmriHatasi(f"cikti.mobilya: planda {e['mahal']} adında kapalı mahal yok")
        out.append(_mobilya_esyasi(e))
    hatalar = _mobilya_hatalari(plan, [(e["tur"], e["mahal"], _alan(e)) for e in out], [(e["tur"], box(*e["kutu"])) for e in sabit])
    if hatalar:
        raise G.IsEmriHatasi("cikti.mobilya: " + "; ".join(hatalar))
    return out


def makine_yazilari(esyalar: list) -> list:
    """Makinelerin adı: [(eşya, kısa yazı, açık yazı, orta nokta)]. Ön onay çiziminde kısa (A4'te 60 cm'lik kutuya açık ad sığmaz), plan
    görselinde açık yazılır (onaylı eskizdeki gibi)."""
    return [(e, *MUTFAK["yazi"][e["tur"]], ((e["kutu"][0] + e["kutu"][2]) / 2, (e["kutu"][1] + e["kutu"][3]) / 2)) for e in esyalar if e["tur"] in MUTFAK["yazi"]]


def _yani_uca_bakar(e: dict, u_isaret: int, uc: float, dikey: bool) -> bool:
    """Eşyanın (aynasız) u > 0 ya da u < 0 yanı, duvarın `uc` ucuna öteki yanından yakın mı."""
    yer = lambda u: dunya({**e, "ayna": False}, u, 0.0)[1 if dikey else 0]
    return abs(yer(u_isaret) - uc) < abs(yer(-u_isaret) - uc)


def yerlestir(plan) -> list:
    """`cikti.tefris`'teki odaların ve `cikti.mobilya`'nın eşyaları: [{"tur", "mahal", "yer": [x, y] (sırtın ortası), "rot", "ayna", "kutu": [x0, y0, x1, y1]}] (cm)."""
    out = []
    isten = istenen(plan.is_emri)
    for oda in isten:
        if oda == "mutfak":
            continue
        odalar = [(ad, m) for ad, m in plan.mahaller.items() if m.tur == oda]
        if not odalar:
            raise G.IsEmriHatasi(f"cikti.tefris: planda {oda} yok")
        for ad, m in odalar:
            out += _banyo(plan, ad, m)
    mutfak = _mutfak(plan) if "mutfak" in isten else []
    return out + mutfak + _mobilya(plan, out + mutfak)


def denetle(doc, plan, limit: float) -> list:
    """Kaydedilmiş DXF'ten mobilya denetimi (K23). Banyo: her odada üç eşya, katalog boyunda; oda içinde; birbirine ve kapı kanadına değmiyor;
    klozet ve duşun sırtı vasistasın duvarında, lavabonun sırtı duşun yaslandığı yan duvarda; klozetin ortası vasistasın ortasında; duşun
    süzgeci odanın köşesinde. Kutu dosyadaki çizgilerden, sırt ve yön dosyadaki bloğun dönüşümünden ölçülür; yerleşim hesabı okunmaz.
    Mutfak: `_mutfak_denetle`. Taşınabilir eşya: `_mobilya_denetle`."""
    from ezdxf import bbox as ebbox
    hatalar, dosyada, tasinir = [], [], []
    isten = istenen(plan.is_emri)
    banyo_adlari = sorted(ADLAR[t] for t in ODA_ESYASI["banyo"])
    ters = {v: k for k, v in ADLAR.items()}
    pay = KURAL["duvara_dayanma_cm"]
    for e in doc.modelspace().query(f'INSERT[layer=="{KURAL["katman"]}"]'):
        b = ebbox.extents(e.virtual_entities())
        if b.extmin.x <= limit:
            t = e.dxf.name.removeprefix("TEFRIS_")
            if t not in ters:
                hatalar.append(f"Tefriş: tanınmayan eşya {e.dxf.name}")
                continue
            dosyada.append((t, box(b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y), e.matrix44()))
            if ters[t] in TASINIR:
                tasinir.append((ters[t], dosyada[-1][1], e.matrix44(), [[tuple(p) for p in q.get_points("xy")] for q in doc.blocks[e.dxf.name].query("LWPOLYLINE")]))
    mutfakta = [(ters[t], k, M) for t, k, M in dosyada if ters[t] in ODA_ESYASI["mutfak"]]
    if "mutfak" in isten:
        hatalar += _mutfak_denetle(doc, plan, mutfakta, limit)
    elif mutfakta:
        hatalar.append(f"Tefriş: istenmeyen {len(mutfakta)} mutfak eşyası çizilmiş")
    hatalar += _mobilya_denetle(doc, plan, tasinir, [(ters[t], k) for t, k, _ in dosyada if ters[t] not in TASINIR], limit)
    dosyada = [(t, k, M) for t, k, M in dosyada if t in banyo_adlari]
    odalar = [(ad, m) for ad, m in plan.mahaller.items() if "banyo" in isten and m.tur == "banyo"]
    if len(dosyada) != len(banyo_adlari) * len(odalar):
        hatalar.append(f"Tefriş adedi dosyada {len(dosyada)} / beklenen {len(banyo_adlari) * len(odalar)}")
    for ad, m in odalar:
        odada = [(t, k, M) for t, k, M in dosyada if k.centroid.within(m.poly)]
        if sorted(t for t, _, _ in odada) != banyo_adlari:
            hatalar.append(f"Tefriş {ad}: odadaki eşya {sorted(t for t, _, _ in odada)} / beklenen {banyo_adlari}")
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


def _mutfak_denetle(doc, plan, odada: list, limit: float) -> list:
    """Dosyadaki mutfak: altı eşya birer tane ve kendi boyunda; buzdolabı duvarın yazılan ucunda, tezgâh 5 cm arayla öteki uca kadar; sırtları
    duvarda; ocak, evye ve makineler tezgâhın üstünde, sırayla ve birbirine girmeden; çamaşır makinesi uçta, bulaşık yanında; evyenin gözü
    ocağın yanında; duvarda pencere yok; kapı önü ve yan duvardaki pencerenin önü boş; makine adları kendi kutusunda. Ölçü dosyadan: u = buzdolabının ucundan
    duvar boyunca uzaklık, v = duvardan uzaklık."""
    istek = plan.is_emri["cikti"]["mutfak"]
    ad, pay, hatalar = istek["mahal"], KURAL["duvara_dayanma_cm"], []
    yaz = lambda s: hatalar.append(f"Tefriş {ad}: {s}")
    if sorted(t for t, _, _ in odada) != sorted(ODA_ESYASI["mutfak"]):
        yaz(f"mutfak eşyası {sorted(ADLAR[t] for t, _, _ in odada)} / beklenen {sorted(ADLAR[t] for t in ODA_ESYASI['mutfak'])}")
        return hatalar
    ic, yuz, s0, s1 = _mutfak_duvari(plan, ad, istek["duvar"])
    dikey = ic[1] == "x"
    bas, son = (s0, s1) if istek["buzdolabi"] == _DUVAR_UCLARI[istek["duvar"]][0] else (s1, s0)
    toplam, yon, iceri = abs(son - bas), (1.0 if son > bas else -1.0), (1.0 if ic[0] == "+" else -1.0)
    uv = lambda q: (((q[1] if dikey else q[0]) - bas) * yon, ((q[0] if dikey else q[1]) - yuz) * iceri)
    K = {t: k for t, k, _ in odada}
    U, V = {}, {}
    for t, k, M in odada:
        (ua, va), (ub, vb) = uv(k.bounds[:2]), uv(k.bounds[2:])
        U[t], V[t] = sorted((ua, ub)), sorted((va, vb))
        b = blok(t, toplam - BLOKLAR["buzdolabi"]["en_cm"] - MUTFAK["buzdolabi_tezgah_arasi_cm"])
        v0 = b.get("duvardan_cm", 0.0)
        if abs(U[t][1] - U[t][0] - b["en_cm"]) > 0.1 or abs(V[t][1] - V[t][0] - b["derinlik_cm"]) > 0.15:
            yaz(f"{ADLAR[t]} kendi boyunda değil")
        on = uv(tuple(M.transform((0.0, b["derinlik_cm"], 0.0)))[:2])[1] - uv(tuple(M.transform((0.0, 0.0, 0.0)))[:2])[1]
        if abs(V[t][0] - v0) > pay or on < 0:
            yaz(f"{ADLAR[t]} sırtı {istek['duvar']} duvarda değil")
        if k.difference(plan.mahaller[ad].poly.buffer(1e-3)).area > 1e-6:
            yaz(f"{ADLAR[t]} odanın dışına taşıyor")
    if abs(U["buzdolabi"][0]) > pay:
        yaz("BUZDOLABI duvarın yazılan ucunda değil")
    if abs(U["tezgah"][0] - U["buzdolabi"][1] - MUTFAK["buzdolabi_tezgah_arasi_cm"]) > pay or abs(U["tezgah"][1] - toplam) > pay:
        yaz("TEZGAH buzdolabından öteki duvara kadar değil")
    for t in ("ocak", "evye"):                                                 # katalogdaki yeri: tezgâhın buzdolabı ucundan
        fark = abs(U[t][0] - U["tezgah"][0] - MUTFAK[t + "_basi_cm"])
        if fark > pay:
            yaz(f"{ADLAR[t]} tezgâhın ucundan {MUTFAK[t + '_basi_cm']:g} cm'de değil ({fark:.2f} cm kaçık)")
    sira = ["ocak", "evye", "bulasik", "camasir"]
    if U["ocak"][0] < U["tezgah"][0] - pay or any(U[b][0] < U[a][1] - pay for a, b in zip(sira, sira[1:])):
        yaz("tezgâhın üstünde ocak, evye, bulaşık ve çamaşır makinesi sırayla değil ya da birbirine giriyor")
    if abs(U["camasir"][1] - toplam) > pay or abs(U["bulasik"][1] - U["camasir"][0]) > pay:
        yaz("makineler tezgâhın ucunda yan yana değil")
    M = {t: m for t, _, m in odada}
    for t in ("buzdolabi", "ocak", "evye"):                                    # blokta u < 0 yanı buzdolabının ucuna bakar (evyenin gözü ocağa yakın)
        if abs(uv(tuple(M[t].transform((-BLOKLAR[t]["en_cm"] / 2, 0.0, 0.0)))[:2])[0] - U[t][0]) > pay:
            yaz(f"{ADLAR[t]} aynalı" + (": gözü ocağın yanında değil" if t == "evye" else ""))
    if _tezgah_penceresi(plan, ad, ic):
        yaz(f"{istek['duvar']} duvarda pencere var, onaylı örnekte mutfak penceresiz duvarda")
    if any(k.intersection(K[t]).area > 1e-6 for k in kapi_onleri(plan, ad) for t in ("buzdolabi", "tezgah")):
        yaz("mutfak kapının önünü kapatıyor")
    if any(k.intersection(K[t]).area > 1e-6 for k in yan_pencere_onleri(plan, ad, ic) for t in ("buzdolabi", "tezgah")):
        yaz("mutfak yan duvardaki pencerenin önünü kapatıyor")
    for t, (kisa, _) in MUTFAK["yazi"].items():
        yazilar = [e for e in doc.modelspace().query(f'TEXT[layer=="{KURAL["katman"]}"]') if e.dxf.text == kisa and e.dxf.align_point.x <= limit]
        if len(yazilar) != 1 or not K[t].contains(box(*(c + d for c, d in zip((yazilar[0].dxf.align_point.x, yazilar[0].dxf.align_point.y) * 2, (-5, -5, 5, 5))))):
            yaz(f"{ADLAR[t]} adı ({kisa}) kendi kutusunda bir kez yazılı değil")
    return hatalar


def _ayni_cizgiler(a: list, b: list) -> bool:
    return len(a) == len(b) and all(len(p) == len(q) and all(math.dist(m, n) < 0.02 for m, n in zip(p, q)) for p, q in zip(a, b))


def _mobilya_denetle(doc, plan, dosyada: list, sabit: list, limit: float) -> list:
    """Dosyadaki taşınabilir eşya (D-297): İş Emri'ndeki her eşya yazılan yerde, katalogdaki biçimde ve boyda, yazılan yana bakıyor; fazlası yok;
    odasında, birbirine, sabit eşyaya, kapı önüne ve açılan pencere kanadına girmiyor (dolu yer dosyadaki çizgilerden); `not` yazısı planın
    altında bir kez ve hiçbir ölçüye binmiyor. `dosyada`: [(tür, kutu, dönüşüm, bloğun çizgileri)]."""
    from ezdxf import bbox as ebbox
    istek, kalan, hatalar, yerinde = mobilya(plan.is_emri), list(dosyada), [], []
    for e in istek:
        kutu, (dx, dy) = mobilya_kutusu(e), {"+x": (1, 0), "-x": (-1, 0), "+y": (0, 1), "-y": (0, -1)}[_BAKAR[e["bakar"]]]
        der = BLOKLAR[e["tur"]]["derinlik_cm"]
        for d in kalan:
            (sx, sy), (ox, oy) = (tuple(d[2].transform((0.0, v, 0.0)))[:2] for v in (0.0, der))
            if d[0] == e["tur"] and d[2].determinant() > 0 and _ayni_cizgiler(d[3], BLOKLAR[e["tur"]]["cizgiler"]) and all(abs(a - b) <= KURAL["duvara_dayanma_cm"] for a, b in zip(d[1].bounds, kutu)) and \
                    abs(ox - sx - dx * der) < 0.1 and abs(oy - sy - dy * der) < 0.1:
                kalan.remove(d)
                yerinde.append((e["tur"], e["mahal"], _dolu([[tuple(d[2].transform((*p, 0.0)))[:2] for p in q] for q in d[3]])))
                break
        else:
            hatalar.append(f"Tefriş {e['mahal']}: {ADLAR[e['tur']]} dosyada İş Emri'ndeki yerinde, yönünde ve katalogdaki biçiminde değil")
    if kalan:
        hatalar.append(f"Tefriş: İş Emri'nde olmayan {len(kalan)} taşınabilir eşya çizilmiş: {sorted(ADLAR[d[0]] for d in kalan)}")
    hatalar += [f"Tefriş {h}" for h in _mobilya_hatalari(plan, yerinde, sabit)]
    notlar = [t for t in doc.modelspace().query(f'TEXT[layer=="{KURAL["katman"]}"]') if t.dxf.text == MOBILYA["not"] and t.dxf.align_point.x <= limit]
    if len(notlar) != (1 if istek else 0) or any(t.dxf.align_point.y >= 0 for t in notlar):
        hatalar.append(f"Tefriş: \"{MOBILYA['not']}\" yazısı planın altında {len(notlar)} kez, beklenen {1 if istek else 0}")
    for t in notlar:                                                           # ölçü çizgileri ve yazıları, dosyadaki ölçü bloklarından
        x, y, h = t.dxf.align_point.x, t.dxf.align_point.y, t.dxf.height
        w = ebbox.extents([t]).size.x / 2
        if any((b := ebbox.extents([g])).has_data and box(b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y).intersects(box(x - w, y - h / 2, x + w, y + h / 2))
               for o in doc.modelspace().query("DIMENSION") for g in o.get_geometry_block() or ()):
            hatalar.append(f"Tefriş: \"{MOBILYA['not']}\" yazısı bir ölçünün üstünde")
    return hatalar
