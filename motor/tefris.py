"""Kat planında tefriş (İE-54, D-295; Lokman, 2 Ocak 2027 07:54:35 UTC: "bayi iç planda tefrişatta istiyor … vasistas penceresi Klozetin
üstüne koyuluyor"; kart 08:11:42 UTC: "Evet, önce yalnız banyo"). Mutfak (İE-54, D-296): kart 08:50:22 UTC "Tezgâh uzasın, iki makine";
08:46:09 UTC: "her tezgah arasına pencere koyulur diye bir kural yok bu durum opsiyonel"; 08:56:31 UTC: "pencereyi kaldır kör cephelerde
genelde pencere olmaz" (Motor pencere eklemez; mutfak penceresiz duvara gelir). Salon (İE-54, D-297): 07:54:35 UTC "koltuklarda öyle
pencerelerin açılış yönüne göre koyuluyor"; kart 09:11:13 UTC "2. resim: kanadın önü boş".

Yalnız İş Emri `cikti.tefris` yazarsa çalışır. Kural `kurallar/prefabrik/tefris.json`, eşyanın biçimi katalogdan (`tefris_bloklari.json`).
Plan okunur, değiştirilmez: duvar, kapı, pencere, liste aynı. Onaylı örneği olmayan odada yer uydurulmaz, açık hata verilir (K21).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from . import geometry as G

_KURALLAR = Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik"
KURAL = json.loads((_KURALLAR / "tefris.json").read_text(encoding="utf-8"))["deger"]
BLOKLAR = json.loads((_KURALLAR / "tefris_bloklari.json").read_text(encoding="utf-8"))["bloklar"]
MUTFAK, SALON = KURAL["mutfak"], KURAL["salon"]
ADLAR = {"klozet": "KLOZET", "dus": "DUS_TEKNESI", "lavabo": "LAVABO",       # DXF blok adının sonu (ASCII)
         "buzdolabi": "BUZDOLABI", "tezgah": "TEZGAH", "ocak": "OCAK", "evye": "EVYE", "bulasik": "BULASIK_MAKINESI", "camasir": "CAMASIR_MAKINESI",
         "masa": "YEMEK_MASASI", "televizyon": "TV_UNITESI", "koltuk_tv": "KOLTUK_TV", "koltuk_pencere": "KOLTUK_PENCERE", "sehpa": "SEHPA"}
ODA_ESYASI = {"banyo": ("klozet", "dus", "lavabo"), "mutfak": ("buzdolabi", "tezgah", "ocak", "evye", "bulasik", "camasir"),
              "salon": ("masa", "televizyon", "koltuk_tv", "koltuk_pencere", "sehpa")}
SALON_ADLARI = frozenset(ADLAR[t] for t in ODA_ESYASI["salon"])
_BICIM = {"koltuk_tv": "koltuk", "koltuk_pencere": "koltuk"}                  # iki koltuk katalogda aynı biçim
_DUVAR_IC = {"on": "+y", "arka": "-y", "sol": "+x", "sag": "-x"}             # mutfak duvarı → oda içine bakan yön
_DUVAR_UCLARI = {"on": ("sol", "sag"), "arka": ("sol", "sag"), "sol": ("on", "arka"), "sag": ("on", "arka")}     # duvarın küçük ve büyük koordinatlı ucu
_ROT = {"+y": 0.0, "-x": 90.0, "-y": 180.0, "+x": 270.0}                     # oda içine bakan yön → blok dönüşü (blok: sırt v = 0, içeri +v)
_TERS = {"+x": "-x", "-x": "+x", "+y": "-y", "-y": "+y"}
_KURAL_YOK = "kural yok (kurallar/prefabrik/tefris.json)"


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
    if "salon" in t and "mutfak" not in t:
        raise G.IsEmriHatasi("cikti.tefris'te salon yalnız mutfakla birlikte yazılır: onaylı örnekte ikisi aynı odada (kurallar/prefabrik/tefris.json)")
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
    if _BICIM.get(tur, tur) in BLOKLAR:
        return BLOKLAR[_BICIM.get(tur, tur)]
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


def _mutfak_duvari(plan, ad: str, duvar: str, oda: str = "mutfak") -> tuple:
    """Mutfağın duvarı: (ic, duvar yüzü, s0, s1). Tezgâhın arkası boydan boya duvar; iki ucu da duvara dayanır (onaylı örnekte böyle).
    `oda: salon`: masanın ve televizyonun duvarı için aynı ölçü (D-297)."""
    hata = lambda s: G.IsEmriHatasi(f"{'cikti.mutfak' if oda == 'mutfak' else 'cikti.tefris salon'}: {ad}: {s}; bu durum için {_KURAL_YOK}")
    m = plan.mahaller.get(ad)
    if m is None or m.acik:
        raise G.IsEmriHatasi(f"cikti.mutfak: planda {ad} adında kapalı mahal yok")
    ic = _DUVAR_IC[duvar]
    dikey = ic[1] == "x"
    x0, y0, x1, y1 = m.poly.bounds
    yuz = {"+x": x0, "-x": x1, "+y": y0, "-y": y1}[ic]
    der = max(blok(t, 1.0)["derinlik_cm"] + blok(t, 1.0).get("duvardan_cm", 0.0) for t in (ODA_ESYASI["mutfak"] if oda == "mutfak" else ("masa", "televizyon")))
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


def kapi_onleri(plan, ad: str) -> list:
    """Odanın her kapı ve geçişinin önünde, boşluğun eni kadar derin kare (duvarın iki yanında): kanat hangi uçtan açılırsa açılsın bu
    karenin içindedir. Dış kapının menteşesi iki çizimde ayrı okunabildiği için mutfakta kanadın kendisi değil bu kare boş kalır."""
    out = []
    for p, a in oda_kapilari(plan, ad):
        b0, b1 = p.bosluk(a); d = p.duvar; r = b1 - b0
        out.append(box(b0, d.c - d.h - r, b1, d.c + d.h + r) if d.yon == "x" else box(d.c - d.h - r, b0, d.c + d.h + r, b1))
    return out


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


class _SalonCercevesi:
    """Salonun ölçü çerçevesi (D-297): u = buzdolabının ucundan tezgâh boyunca, v = mutfak duvarından oda içine. Masa ve televizyon tezgâhın
    bittiği yan duvarda (`yan`, u = en), pencere önündeki koltuk mutfağın karşısındaki duvarda (v = boy)."""

    def __init__(self, plan):
        istek = plan.is_emri["cikti"]["mutfak"]
        self.ad, duvar = istek["mahal"], istek["duvar"]
        self.ic, self.yuz, s0, s1 = _mutfak_duvari(plan, self.ad, duvar)
        uclar = _DUVAR_UCLARI[duvar]
        self.yan = uclar[1] if istek["buzdolabi"] == uclar[0] else uclar[0]
        self.bas, self.son = (s0, s1) if istek["buzdolabi"] == uclar[0] else (s1, s0)
        self.karsi = {v: k for k, v in _DUVAR_IC.items()}[_TERS[self.ic]]
        self.yan_ic, _, k0, k1 = _mutfak_duvari(plan, self.ad, self.yan, "salon")
        self.dikey = self.ic[1] == "x"
        self.en, self.boy = s1 - s0, k1 - k0
        self.yon, self.iceri = (1.0 if self.son > self.bas else -1.0), (1.0 if self.ic[0] == "+" else -1.0)

    def uv(self, q) -> tuple:
        s, d = (q[1], q[0]) if self.dikey else (q[0], q[1])
        return (s - self.bas) * self.yon, (d - self.yuz) * self.iceri

    def u(self, u: float) -> float:
        """Tezgâh boyunca uzaklık → plan koordinatı."""
        return self.bas + self.yon * u

    def v(self, v: float) -> float:
        return self.yuz + self.iceri * v

    def kutu(self, u0: float, v0: float, u1: float, v1: float) -> Polygon:
        a, b, c, d = self.u(u0), self.v(v0), self.u(u1), self.v(v1)
        return box(min(b, d), min(a, c), max(b, d), max(a, c)) if self.dikey else box(min(a, c), min(b, d), max(a, c), max(b, d))


def pencere_kanadi(pano, ac):
    """Salonun penceresinin odaya açılan kanadının süpürdüğü dikdörtgen (cm; kanadın eni kadar derin). Onaylı örnekte pencere iki bölmelidir
    (`SALON["pencere"]`) ve dışarıdan bakınca sol yarısı açılır (ön onay çiziminin görünüş bloğu). Başka pencerede None: kural yok."""
    if ac.olcu != SALON["pencere"] or ac.acilis or ac.bolmeler or G.PENCERE_BOLMELERI.get(ac.olcu):
        return None
    d = pano.duvar
    b0, b1 = pano.bosluk(ac)
    kanat = (b1 - b0) / 2
    solda_kucuk = ac.disari_normal in ("-y", "+x")                             # dışarıdan bakanın solu duvar ekseninin küçük ucu mu
    a0, a1 = (b0, b0 + kanat) if solda_kucuk else (b1 - kanat, b1)
    c0, c1 = sorted((d.c, d.c + (d.h + kanat) * (1 if _TERS[ac.disari_normal][0] == "+" else -1)))
    return box(a0, c0, a1, c1) if d.yon == "x" else box(c0, a0, c1, a1)


def _salon_penceresi(plan, c: _SalonCercevesi, hata):
    """Mutfağın karşısındaki duvarın tek penceresinin kanat alanı: (u0, v0, u1, v1, kutu)."""
    P = [(p, a) for p in plan.panolar for a in p.aciklar if a.tur == "pencere" and a.mahal == c.ad and a.disari_normal == c.ic]
    if len(P) != 1:
        raise hata(f"{c.karsi} duvarda {len(P)} pencere var, onaylı örnekte bir pencere")
    k = pencere_kanadi(*P[0])
    if k is None:
        raise hata(f"{c.karsi} duvarın penceresi {P[0][1].olcu}, onaylı örnekte iki bölmeli {SALON['pencere']}")
    (ua, va), (ub, vb) = c.uv(k.bounds[:2]), c.uv(k.bounds[2:])
    return min(ua, ub), max(min(va, vb), 0.0), max(ua, ub), c.boy, k


def _salon_engelleri(plan, c: _SalonCercevesi, kanat) -> list:
    """Salonda boş kalan yerler: [(eşyalar, neden, alan)]. Masa, yerden `masa_pencere_esigi_cm` ve yukarıda başlayan pencerenin önünde durur."""
    hepsi = ODA_ESYASI["salon"]
    out = [(hepsi, "kapının önüne", k) for k in kapi_onleri(plan, c.ad)] + [(hepsi, "pencerenin açılan kanadının önüne", kanat)]
    for p in plan.panolar:
        for a in p.aciklar:
            if a.tur == "pencere" and a.mahal == c.ad and a.disari_normal == _TERS[c.yan_ic]:
                k = box(*p.bosluk_dortgeni(a)).buffer(1.0)
                out.append((("televizyon",) if G.pencere_kurali(a.olcu).esik >= SALON["masa_pencere_esigi_cm"] else ("masa", "televizyon"), "pencerenin önüne", k))
    return out


def _salon(plan, mutfak: list) -> list:
    """Masa ve televizyon tezgâhın bittiği yan duvarda; bir koltuk pencerenin yanında, açılan kanadın önü boş; öteki koltuk televizyonun
    karşısında; sehpa ikisinin önünde. Aralıklar kural satırından; sığmazsa yer uydurulmaz."""
    hata = lambda s: G.IsEmriHatasi(f"cikti.tefris salon: {plan.is_emri['cikti']['mutfak']['mahal']}: {s}; bu durum için {_KURAL_YOK}")
    c = _SalonCercevesi(plan)
    ku0, kv0, ku1, _, kanat = _salon_penceresi(plan, c, hata)
    masa, tv, koltuk, sehpa = (BLOKLAR[t] for t in ("masa", "televizyon", "koltuk", "sehpa"))
    masa_v = MUTFAK["tezgah_derinlik_cm"] + SALON["tezgah_onu_cm"] + masa["en_cm"] / 2
    tv_v = masa_v + masa["en_cm"] / 2 + SALON["masa_televizyon_arasi_cm"] + tv["en_cm"] / 2
    sirt_u = c.en - tv["derinlik_cm"] - SALON["koltuk_televizyon_arasi_cm"] - koltuk["derinlik_cm"]           # televizyonun karşısındaki koltuğun sırtı
    on_v = c.boy - SALON["koltuk_duvar_arasi_cm"] - koltuk["derinlik_cm"]                                      # pencere yanındaki koltuğun önü
    yan, karsi = c.yan_ic, _TERS[c.yan_ic]
    out = [_esya("masa", c.ad, yan, c.son, c.v(masa_v)), _esya("televizyon", c.ad, yan, c.son, c.v(tv_v)),
           _esya("koltuk_tv", c.ad, karsi, c.u(sirt_u), c.v(kv0 - SALON["kanat_payi_cm"] - koltuk["en_cm"] / 2)),
           _esya("koltuk_pencere", c.ad, _TERS[c.ic], c.v(c.boy - SALON["koltuk_duvar_arasi_cm"]), c.u(ku1 + SALON["kanat_payi_cm"] + koltuk["en_cm"] / 2)),
           _esya("sehpa", c.ad, karsi, c.u(sirt_u + koltuk["derinlik_cm"] + SALON["sehpa_koltuk_tv_arasi_cm"]),
                 c.v(on_v - SALON["sehpa_koltuk_pencere_arasi_cm"] - sehpa["en_cm"] / 2))]
    out[4]["ayna"] = not _yani_uca_bakar(out[4], +1, c.yuz, not c.dikey)       # sehpanın üstündeki kitaplar katalogdaki gibi tezgâh yanında
    oda, K = plan.mahaller[c.ad].poly.buffer(1e-3), {e["tur"]: box(*e["kutu"]) for e in out}
    for t, k in K.items():
        if k.difference(oda).area > 1e-6:
            raise hata(f"{ADLAR[t]} odaya sığmıyor")
        if any(k.intersection(k2).area > 1e-6 for k2 in [box(*e["kutu"]) for e in mutfak] + [K[t2] for t2 in K if t2 != t]):
            raise hata(f"{ADLAR[t]} başka bir eşyanın üstüne geliyor")
        for esyalar, ne, alan in _salon_engelleri(plan, c, kanat):
            if t in esyalar and k.intersection(alan).area > 1e-6:
                raise hata(f"{ADLAR[t]} {ne} geliyor")
    if _gecis_kapali(plan, c, K["koltuk_tv"]):
        raise hata(f"koltuğun arkasında {SALON['gecis_cm']:g} cm geçiş kalmıyor")
    if _koltuk_arkasi_acik(plan, c, K["koltuk_pencere"]):
        raise hata(f"koltuğun arkası {c.karsi} duvara ya da pencereye gelmiyor")
    return out


def _gecis_kapali(plan, c: _SalonCercevesi, koltuk) -> bool:
    """Televizyonun karşısındaki koltuğun arkasında, giriş kapısından mutfağa giden yol: koltuk boyunca `gecis_cm` oda içinde mi."""
    U, V = zip(c.uv(koltuk.bounds[:2]), c.uv(koltuk.bounds[2:]))
    return c.kutu(min(U) - SALON["gecis_cm"], min(V), min(U), max(V)).difference(plan.mahaller[c.ad].poly.buffer(1e-3)).area > 1e-6


def _koltuk_arkasi_acik(plan, c: _SalonCercevesi, koltuk) -> bool:
    """Pencere yanındaki koltuğun arkası boydan boya duvar ya da pencere mi (kapı ve geçiş boşluğu değil)."""
    U, _ = zip(c.uv(koltuk.bounds[:2]), c.uv(koltuk.bounds[2:]))
    return c.kutu(min(U), c.boy, max(U), c.boy + 1.0).difference(unary_union([box(*d) for d in _duvarlar(plan)])).area > 1e-6


def makine_yazilari(esyalar: list) -> list:
    """Makinelerin adı: [(eşya, kısa yazı, açık yazı, orta nokta)]. Ön onay çiziminde kısa (A4'te 60 cm'lik kutuya açık ad sığmaz), plan
    görselinde açık yazılır (onaylı eskizdeki gibi)."""
    return [(e, *MUTFAK["yazi"][e["tur"]], ((e["kutu"][0] + e["kutu"][2]) / 2, (e["kutu"][1] + e["kutu"][3]) / 2)) for e in esyalar if e["tur"] in MUTFAK["yazi"]]


def _yani_uca_bakar(e: dict, u_isaret: int, uc: float, dikey: bool) -> bool:
    """Eşyanın (aynasız) u > 0 ya da u < 0 yanı, duvarın `uc` ucuna öteki yanından yakın mı."""
    yer = lambda u: dunya({**e, "ayna": False}, u, 0.0)[1 if dikey else 0]
    return abs(yer(u_isaret) - uc) < abs(yer(-u_isaret) - uc)


def yerlestir(plan) -> list:
    """`cikti.tefris`'teki odaların eşyaları: [{"tur", "mahal", "yer": [x, y] (sırtın ortası), "rot", "ayna", "kutu": [x0, y0, x1, y1]}] (cm)."""
    out = []
    isten = istenen(plan.is_emri)
    for oda in isten:
        if oda in ("mutfak", "salon"):
            continue
        odalar = [(ad, m) for ad, m in plan.mahaller.items() if m.tur == oda]
        if not odalar:
            raise G.IsEmriHatasi(f"cikti.tefris: planda {oda} yok")
        for ad, m in odalar:
            out += _banyo(plan, ad, m)
    mutfak = _mutfak(plan) if "mutfak" in isten else []
    return out + mutfak + (_salon(plan, mutfak) if "salon" in isten else [])


def denetle(doc, plan, limit: float) -> list:
    """Kaydedilmiş DXF'ten mobilya denetimi (K23). Banyo: her odada üç eşya, katalog boyunda; oda içinde; birbirine ve kapı kanadına değmiyor;
    klozet ve duşun sırtı vasistasın duvarında, lavabonun sırtı duşun yaslandığı yan duvarda; klozetin ortası vasistasın ortasında; duşun
    süzgeci odanın köşesinde. Kutu dosyadaki çizgilerden, sırt ve yön dosyadaki bloğun dönüşümünden ölçülür; yerleşim hesabı okunmaz.
    Mutfak: `_mutfak_denetle`. Salon: `_salon_denetle`."""
    from ezdxf import bbox as ebbox
    hatalar, dosyada = [], []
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
    mutfakta = [(ters[t], k, M) for t, k, M in dosyada if ters[t] in ODA_ESYASI["mutfak"]]
    if "mutfak" in isten:
        hatalar += _mutfak_denetle(doc, plan, mutfakta, limit)
    elif mutfakta:
        hatalar.append(f"Tefriş: istenmeyen {len(mutfakta)} mutfak eşyası çizilmiş")
    salonda = [(ters[t], k, M) for t, k, M in dosyada if ters[t] in ODA_ESYASI["salon"]]
    if "salon" in isten:
        hatalar += _salon_denetle(plan, salonda, [(ters[t], k) for t, k, _ in dosyada if ters[t] not in ODA_ESYASI["salon"]])
    elif salonda:
        hatalar.append(f"Tefriş: istenmeyen {len(salonda)} salon eşyası çizilmiş")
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


def _salon_denetle(plan, odada: list, otekiler: list) -> list:
    """Dosyadaki salon (D-297): beş eşya birer tane, katalog boyunda, oda içinde, birbirine ve mutfağa girmiyor; masanın ve televizyonun sırtı yan
    duvarda; koltukların yönü; aralıklar kural satırındaki gibi; açılan kanadın, kapının ve televizyonun arkasındaki pencerenin önü boş;
    koltuğun arkasında geçiş. Ölçü dosyadan, `_SalonCercevesi`'nde."""
    c = _SalonCercevesi(plan)
    pay, hatalar = KURAL["duvara_dayanma_cm"], []
    yaz = lambda s: hatalar.append(f"Tefriş {c.ad}: {s}")
    if sorted(t for t, _, _ in odada) != sorted(ODA_ESYASI["salon"]):
        yaz(f"salon eşyası {sorted(ADLAR[t] for t, _, _ in odada)} / beklenen {sorted(ADLAR[t] for t in ODA_ESYASI['salon'])}")
        return hatalar
    try:
        ku0, kv0, ku1, _, kanat = _salon_penceresi(plan, c, lambda s: G.IsEmriHatasi(s))
    except G.IsEmriHatasi as e:
        yaz(str(e))
        return hatalar
    K, U, V = {t: k for t, k, _ in odada}, {}, {}
    onler = {"masa": (-1, 0), "televizyon": (-1, 0), "koltuk_tv": (1, 0), "sehpa": (1, 0), "koltuk_pencere": (0, -1)}     # eşyanın önü hangi yana (u, v)
    for t, k, M in odada:
        (ua, va), (ub, vb) = c.uv(k.bounds[:2]), c.uv(k.bounds[2:])
        U[t], V[t] = sorted((ua, ub)), sorted((va, vb))
        b = blok(t)
        (su, sv), (ou, ov) = (c.uv(tuple(M.transform((0.0, v, 0.0)))[:2]) for v in (0.0, b["derinlik_cm"]))
        yon = tuple(round(d / b["derinlik_cm"], 3) + 0.0 for d in (ou - su, ov - sv))
        boylar = (b["derinlik_cm"], b["en_cm"]) if onler[t][0] else (b["en_cm"], b["derinlik_cm"])
        if any(abs(x[1] - x[0] - y) > 0.1 for x, y in zip((U[t], V[t]), boylar)):
            yaz(f"{ADLAR[t]} katalog boyunda değil")
        if yon != onler[t]:
            yaz(f"{ADLAR[t]} yönü yanlış")
        if k.difference(plan.mahaller[c.ad].poly.buffer(1e-3)).area > 1e-6:
            yaz(f"{ADLAR[t]} odanın dışına taşıyor")
        hatalar += [f"Tefriş {c.ad}: {ADLAR[t]} ile {ADLAR[t2]} çakışıyor" for t2, k2 in otekiler + [(t2, k2) for t2, k2, _ in odada if t2 > t]
                    if k.intersection(k2).area > 1e-6]
        hatalar += [f"Tefriş {c.ad}: {ADLAR[t]} {ne} geliyor" for esyalar, ne, alan in _salon_engelleri(plan, c, kanat) if t in esyalar and k.intersection(alan).area > 1e-6]
    for ne, olculen, beklenen in (
            ("YEMEK_MASASI ile yan duvar arası", c.en - U["masa"][1], 0.0), ("TV_UNITESI ile yan duvar arası", c.en - U["televizyon"][1], 0.0),
            ("tezgâhın önündeki geçiş", V["masa"][0] - MUTFAK["tezgah_derinlik_cm"], SALON["tezgah_onu_cm"]),
            ("YEMEK_MASASI ile TV_UNITESI arası", V["televizyon"][0] - V["masa"][1], SALON["masa_televizyon_arasi_cm"]),
            ("KOLTUK_TV ile TV_UNITESI arası", U["televizyon"][0] - U["koltuk_tv"][1], SALON["koltuk_televizyon_arasi_cm"]),
            ("KOLTUK_TV ile pencere kanadı arası", kv0 - V["koltuk_tv"][1], SALON["kanat_payi_cm"]),
            ("KOLTUK_PENCERE ile pencere kanadı arası", U["koltuk_pencere"][0] - ku1, SALON["kanat_payi_cm"]),
            ("KOLTUK_PENCERE ile duvar arası", c.boy - V["koltuk_pencere"][1], SALON["koltuk_duvar_arasi_cm"]),
            ("SEHPA ile KOLTUK_TV arası", U["sehpa"][0] - U["koltuk_tv"][1], SALON["sehpa_koltuk_tv_arasi_cm"]),
            ("SEHPA ile KOLTUK_PENCERE arası", V["koltuk_pencere"][0] - V["sehpa"][1], SALON["sehpa_koltuk_pencere_arasi_cm"])):
        if abs(olculen - beklenen) > pay:
            yaz(f"{ne} {olculen:.2f} cm / beklenen {beklenen:g} cm")
    if _gecis_kapali(plan, c, K["koltuk_tv"]):
        yaz(f"koltuğun arkasında {SALON['gecis_cm']:g} cm geçiş kalmıyor")
    if _koltuk_arkasi_acik(plan, c, K["koltuk_pencere"]):
        yaz("KOLTUK_PENCERE arkası duvara ya da pencereye gelmiyor")
    return hatalar
