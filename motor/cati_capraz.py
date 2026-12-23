"""İE-15 K6 · Beşik + çıkıntısız çapraz cumbanın çatı parçaları ve makas yerleri (TK-04, AP-06, AP-13, AP-16; D-47).

Çatının düzlemleri ve kalkanları çizimdeki çatıdır (`cati_prefabrik.cati`: ön onay çizimi, görünüşler ve liste aynı tanımı okur); bu modül
geometri kurmaz, tanıma girintili gövdenin çatısındaki (`cati_serit.tanim`) gibi `parcalar` ekler. Bugünkü IFC (`ifc_uret._cati_serit`),
kart modelinin çatı katmanları (`motor/yerlesim/serit.py`) ve montaj rehberi (`araclar/paket/rehber/capraz.py`) makasları buradan okur;
liste (`prefabrik_liste._capraz_cumba_catilari`) aynı kuralla kendisi sayar, kart modeli onunla kıyaslanır (`testler/paket/test_k6_rehber.py`):

- **Ana çatı** gövdenin kutusunda beşik; makaslar gövdenin bütün derinliğini geçer, cumbanın altında da (AP-13 M1–M7, AP-16 MKS1–7,
  AP-06 MK01–08). Yerleri dikdörtgen beşiğin kuralıyla (BK-12 PR-R, `ifc_uret.IfcUretici.cati`): baş makaslar iki kalkan duvarının
  ekseninde, orta makaslar boydan boya kesintisiz koşan saçak duvarının pano eklerinde (iki duvar da kesintisizse ortak ekler); ekler
  düzenli değilse (125,5 arayla değil, sayı listeninkinden farklı) eşit aralıkla, listenin sayısında (⌈(boy − 2 × dış duvar) ÷ 125,5⌉ + 1)
  ve uyarıyla. İş Emri'nde cumbanın `ana_makas`'ı "cumba_makasindan" ise (D-53 madde 7, `cumba_altindaki_ana_makas`; Lokman, 5 Kasım
  2026 07:19–10:15) bütün ana makaslar geri çekilir: cumbanın baş makasının iç yüzünden 10 cm topukla başlar, arka saçak aynı; ana
  çatının ayak izi (`b`) öndeki duvardan geride (`cati_prefabrik._cumba`), gerçek duvarlar `duvar_b`'de, geri çekme `geri_cm`'de. Makas
  yerleri yine gövdenin duvarlarından.
- **Cumba** ana çatıya dik küçük beşik; alnı ana çatının saçak duvarında (çıkıntı 0), mahyası dış yüzden derelerin birleştiği yere kadar.
  Makaslar dış uçtaki kalkan duvarının ekseninden 125,5 arayla, derelerin birleştiği yere kadar (D-47; liste aynı sayıyı sayar): ilki
  cumbanın baş makası (kalkan duvarının üstünde), ötekiler ana çatının üstünde (yavru makas; paftada "iki ana makasın arasında kısa").
  Ana çatının üstündeki ilk makasın yeri ve boyu AP-06 paftasından (`kurallar/yerlesim/prefabrik.json › cumba_yavru_makasi`; Lokman,
  5 Kasım 2026 00:45): baş makasın iç yüzünden net 46,75 geride, cumba mahyasının iki yanındaki ana makaslara oturur, uçları onların
  ekseninden 36,3 taşar (`uclar`, `oturdugu`). Kural kurulamazsa (dar cumba, mahyanın altında ana makas) D-47'nin yeri ve uyarı.
  Ötekiler 125,5 aralığında, iki dere arasında. Cumbada `yavru_makaslari_cm` yazılıysa (BK-49, D-116; 37 m² PA-39, 59 m² PA-41) makas
  planı evin paftasından: kalkan makası + listedeki yavrular 125,5 arayla (`boy_cm` paftanın listesindeki boy), AP-06 kuralı yok. Paftanın
  boyu o kesitteki dereler arasından uzunsa (37 m²: 192 ↔ 62,76) 3B ve kart modeli makası yine dereler arasında çizer; tanım bunu uyarı
  olarak yazar (K16).

Çıkıntılı cumba (AP-22: gövde girintili) ve birden çok cumba bu sürümde yok: `PrefabrikCatiHatasi` (yanlış çatı kurulmaz).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from . import geometry as G
from .cati_prefabrik import PrefabrikCatiHatasi

MOD = G.MOD
TOL = 0.01
YERLESIM = Path(__file__).resolve().parents[1] / "kurallar" / "yerlesim" / "prefabrik.json"


def yavru_kurali() -> dict:
    """`kurallar/yerlesim/prefabrik.json › cumba_yavru_makasi`: {'net', 'tasma', 'kalinlik'} (cm)."""
    k = json.loads(YERLESIM.read_text(encoding="utf-8"))["kurallar"]["cumba_yavru_makasi"]
    return {"net": float(k["bas_makastan_net_cm"]["deger"]), "tasma": float(k["tasma_cm"]["deger"]), "kalinlik": float(k["makas_kalinligi_cm"]["deger"])}


def bitis_kurali() -> str:
    """`kurallar/yerlesim/prefabrik.json › cumba_altindaki_ana_makas › bitis`: geri çekilen ana makasın topuklu ucu cumbanın baş makasının
    "eksen"inde ya da "yuz"ünde (iç yüzü; D-53 madde 7)."""
    b = json.loads(YERLESIM.read_text(encoding="utf-8"))["kurallar"]["cumba_altindaki_ana_makas"]["bitis"]["deger"]
    if b not in ("eksen", "yuz"):
        raise PrefabrikCatiHatasi(f"cumba_altindaki_ana_makas: bitis {b!r} (eksen ya da yuz)")
    return b


def _yavru_yeri(t: dict, cumba: dict, m: dict, ana_konum: list[float]) -> tuple[dict | None, str | None]:
    """Ana çatının üstündeki ilk cumba makası (`yavru_kurali`, AP-06 paftası): baş makasın ekseninden kalınlık + net aralık geride; cumba
    mahyasının iki yanındaki komşu ana makaslara oturur, uçları onların ekseninden `tasma` dışarıda. Dönen (yer, None) ya da kuralın
    kurulamadığı evde (None, uyarı): mahyanın iki yanında ana makas yok, bir ana makas mahyanın altında (kural bu durumu söylemiyor) ya
    da uçlar o kesitte derelerin dışında (dar cumba). O zaman makas D-47'nin yerinde kalır, uyarı raporlanır (K16; geometri hakemi)."""
    Y = yavru_kurali()
    konum = m["konum"][0] + m["ic"] * (Y["kalinlik"] + Y["net"])
    um = (cumba["b"][0] + cumba["b"][1]) / 2
    on = "makas yeri (cumba): yavru makas AP-06'nın kuralıyla kurulamadı"
    if any(abs(x - um) <= Y["kalinlik"] for x in ana_konum):
        return None, f"{on} (cumba mahyasının altında ana makas var); D-47'nin yerinde"
    sol = max((x for x in ana_konum if x < um), default=None)
    sag = min((x for x in ana_konum if x > um), default=None)
    if sol is None or sag is None:
        return None, f"{on} (mahyanın iki yanında ana makas yok); D-47'nin yerinde"
    e0, e1 = sol - Y["tasma"], sag + Y["tasma"]
    u0, u1 = yavru_acikligi(t, cumba, konum)
    if not (u0 < e0 and e1 < u1):
        return None, f"{on} (uçlar {e0:g}–{e1:g} o kesitte derelerin {u0:g}–{u1:g} dışında); D-47'nin yerinde"
    return {"konum": round(konum, 2), "uzaklik": round(abs(konum - m["dis"]), 2), "uclar": [round(e0, 2), round(e1, 2)],
            "oturdugu": [round(sol, 2), round(sag, 2)]}, None


def _mahya_kenari(t: dict) -> dict:
    """Cumbanın mahya kenarı (`cati_genel.cati_kur`): iki cumba yüzünün ortak yatay kenarı."""
    from .genel import cati_genel
    ck = cati_genel.cati_kur(t)
    mh = [e for e in ck["kenarlar"] if e["tur"] == "mahya" and all(not d.startswith("ana ") for d in e["duzlemler"])]
    if len(mh) != 1:
        raise PrefabrikCatiHatasi(f"beşik + cumba: cumbanın mahyası {len(mh)} kenar (bir beklenir)")
    return mh[0]


def cumba_makaslari(t: dict, ie: dict, plan: G.Plan) -> dict:
    """Cumbanın makasları (D-47): dış uçtaki kalkan duvarının ekseninden 125,5 arayla derelerin birleştiği yere kadar. Dönen: cephe, dış
    yüz, mahyanın dış yüzden birleşime uzaklığı (`birlesim`), makasların dış yüzden uzaklığı (`uzaklik`) ve dünyadaki yeri (`konum`)."""
    from .cati_prefabrik import _cumba
    c = ie.get("cati") or {}
    cephe = c["cumbalar"][0]["cephe"]
    _ana, (cx0, cy0, cx1, cy1) = _cumba(c, tuple(float(v) for v in G.govde_kutusu(plan)), plan)
    h = next(d.h for d in plan.duvarlar if d.tur == "dis")
    dis = {"on": cy0, "arka": cy1, "sol": cx0, "sag": cx1}[cephe]
    ic = 1.0 if cephe in ("on", "sol") else -1.0                                # dış yüzden içeri yön (dizildiği eksende)
    eks = 1 if cephe in ("on", "arka") else 0
    mh = _mahya_kenari(t)
    birlesim = max(abs(v[eks] - dis) for v in (mh["p"], mh["q"]))
    uzak = [h + i * MOD for i in range(int(math.floor((birlesim - h) / MOD - 1e-9)) + 1)]
    from .cati_prefabrik import pafta_yavrulari
    yavru = pafta_yavrulari(c["cumbalar"][0])                                  # BK-49 (D-116): makas planı evin paftasından
    if yavru is not None:
        uzak = [h + i * MOD for i in range(1 + len(yavru))]
        if uzak[-1] >= birlesim:
            raise PrefabrikCatiHatasi(f"cumbanın paftadaki {len(yavru)} yavru makası derelerin birleştiği yere ({birlesim:g} cm) sığmıyor")
        kalkan = ((cx1 - cx0) if eks == 1 else (cy1 - cy0)) + 2 * float(t["sacak"])  # kalkan makasının boyu: açıklık + 2 × saçak
        if any(v >= kalkan for v in yavru):
            raise PrefabrikCatiHatasi(f"cumbanın yavru_makaslari_cm'si {yavru!r}: yavru makas kalkan makasından ({kalkan:g} cm) kısa olur")
    return {"cephe": cephe, "dis": dis, "ic": ic, "eks": eks, "h": h, "kutu": [cx0, cy0, cx1, cy1], "birlesim": birlesim, "mahya": mh,
            "uzaklik": uzak, "konum": [dis + ic * u for u in uzak], **({"yavru_boylari": yavru} if yavru is not None else {})}


def ana_makaslari(plan: G.Plan, eksen: str, a0: float, a1: float, b0: float, b1: float, h: float,
                  ie: dict | None = None) -> tuple[list[float], list[str]]:
    """Ana çatının makas yerleri (mahya boyunca, `a`), dikdörtgen beşiğin kuralıyla (BK-12 PR-R; `ifc_uret.IfcUretici.cati`'deki kural,
    burada planın duvarlarından okunur). İş Emri `cati.makas_yeri: "pano_eki"` yazıyorsa yerler pano eklerinde (D-273, `makas_yeri`).
    Dönen: (yerler, uyarılar)."""
    from . import makas_yeri
    if ie is not None and makas_yeri.anahtar(ie):
        return makas_yeri.ana_yerleri(plan, ie), makas_yeri.uyarilar(plan, ie)
    td = 2 * h
    L = a1 - a0
    n_liste = math.ceil((L - 2 * td) / MOD - 1e-6) + 1
    yon = "x" if eksen == "y" else "y"                                          # saçak duvarı mahyaya paralel

    def sacak_ekleri(b: float, ic: float):
        ar = sorted((p.a0 - a0, p.a1 - a0) for d in plan.duvarlar if d.tur == "dis" and d.yon == yon and abs(d.c - ic * d.h - b) < TOL
                    for p in d.panolar)
        tam = (bool(ar) and ar[0][0] <= td + 1e-6 and ar[-1][1] >= L - td - 1e-6 and all(abs(p[1] - q[0]) < 1e-6 for p, q in zip(ar, ar[1:])))
        return {round(v, 3) for p in ar for v in p if td + 1e-6 < v < L - td - 1e-6} if tam else None

    ekler = [e for e in (sacak_ekleri(b0, 1.0), sacak_ekleri(b1, -1.0)) if e is not None]
    uyari, ys = [], None
    if not ekler:
        uyari.append(f"makas yeri (ana çatı): boydan boya kesintisiz saçak duvarı yok; eşit aralıklı {n_liste} makas")
    else:
        if len(ekler) == 2 and ekler[0] != ekler[1]:
            uyari.append("makas yeri (ana çatı): iki saçak duvarının pano ekleri farklı; ortak ekler alındı")
        aday = [td / 2] + sorted(set.intersection(*ekler)) + [L - td / 2]
        ara = [q - p for p, q in zip(aday, aday[1:])]
        if (len(aday) == n_liste and all(abs(x - MOD) < 0.01 for x in ara[1:-1]) and all(0 < x < MOD + 0.01 for x in (ara[0], ara[-1]))):
            ys = aday
        else:
            uyari.append(f"makas yeri (ana çatı): saçak duvarının pano ekleri düzensiz ({len(aday)} makas, listede {n_liste}; aralıklar "
                         f"{', '.join(f'{x:g}' for x in (round(v, 2) for v in ara))}); eşit aralıklı {n_liste} makas")
    if ys is None:
        ys = [td / 2 + i * (L - td) / (n_liste - 1) for i in range(n_liste)]
    return [a0 + y for y in ys], uyari


def tanim(plan: G.Plan, ie: dict) -> dict:
    """Çizimdeki çatı (`cati_prefabrik.cati`) + `parcalar` (ana çatı ve cumba: `a` mahya boyunca, `b` makas boyunca dış yüzler, mahya,
    mahya kotu, makaslar) ve `uyarilar`; `capraz` True. Girintili gövdenin tanımıyla (`cati_serit.tanim`) aynı anahtarlar."""
    from . import cati_prefabrik as CP
    from .cati_serit import _eksen
    c = ie.get("cati") or {}
    if c.get("tip") != "besik_cumba":
        raise PrefabrikCatiHatasi(f"çapraz cumba tanımı yalnız beşik + cumba çatıda ({c.get('tip')})")
    cs = c.get("cumbalar") or []
    if CP.tek_veranda_cumbasi(c):                    # D-109: köşe verandasının cumbası çizimde, listede ve IFC'de (D-182, `ifc_uret`); kart modeli
        raise PrefabrikCatiHatasi("beşik + cumba: köşe verandasının cumbasını kart modeli bu sürümde kurmaz (D-109; ön onay çizimi, liste ve "
                                  "IFC kurar, D-182)")
    if len(cs) != 1 or float(cs[0].get("cikinti_cm", 0)) != 0 or (plan.girintili and CP.ana_geri_cm(c, plan) is None):   # geri çekilen
        # ana çatıda (TK-04 r07) gövde L: veranda ana çatının saçağı kadar içeride; birleşimi `cati_prefabrik.cati` denetler
        raise PrefabrikCatiHatasi("beşik + cumba: kart modeli tek, çıkıntısız çapraz cumbayı kurar (çıkıntılı cumba ve çift cumba bu sürümde yok)")
    t = CP.cati(plan, ie)
    s, top, H0 = float(t["sacak"]), float(t["topuk"]), float(t["duvar_ustu"])
    eg = float(c["egim_yuzde"]) / 100.0
    zs = H0 + top
    P, K, eksen = _eksen(ie)
    from . import makas_yeri as MY
    h = next(d.h for d in plan.duvarlar if d.tur == "dis")
    gx0, gy0, gx1, gy1 = (float(v) for v in G.govde_kutusu(plan))
    (a0, b0), (a1, b1) = K(gx0, gy0), K(gx1, gy1)
    a0, a1, b0, b1 = min(a0, a1), max(a0, a1), min(b0, b1), max(b0, b1)
    yer, uyarilar = ana_makaslari(plan, eksen, a0, a1, b0, b1, h, ie)           # makas yerleri gövdenin duvarlarından (saçak duvarının ekleri)
    geri = CP.ana_geri_cm(c, plan)
    duvar_b = None
    if geri is not None:                                                         # İE-15 K6 (D-53 madde 7): ana çatının ayak izi geride
        from shapely.geometry import box
        ayak, serit = CP._cumba(c, (gx0, gy0, gx1, gy1), plan)
        rx0, ry0, rx1, ry1 = ayak
        kb = (K(rx0, ry0)[1], K(rx1, ry1)[1])
        b0, b1 = min(kb), max(kb)
        # ana çatının saçak hatlarının altındaki duvar ya da kiriş: gövdenin cumba şeridi dışındaki sınırı (r06'da ön duvar 0; r07'de veranda
        # ana çatının saçağı kadar içeride, Lokman 5 Kasım 11:00, ön kiriş 37,5'ta)
        govde = G.govde_cokgeni(plan) if plan.girintili else box(gx0, gy0, gx1, gy1)
        gx0_, gy0_, gx1_, gy1_ = govde.difference(box(*serit)).bounds
        duvar_b = sorted(round(K(*v)[1], 2) for v in ((gx0_, gy0_), (gx1_, gy1_)))
    duzenli = not uyarilar
    bm = (b0 + b1) / 2
    ana = {"ad": "ana çatı", "rol": "ana", "a": [a0, a1], "b": [b0, b1], "aciklik_cm": round(b1 - b0, 2), "boy_cm": round(a1 - a0, 2),
           "mahya": [list(P(a0 - s, bm)), list(P(a1 + s, bm))], "mahya_kotu": round(zs + eg * (bm - b0 + s), 2),
           "makas_ust_boy_cm": round((bm - b0 + s) * math.sqrt(1 + eg * eg), 2), "makas_yuksekligi_cm": round(top + eg * (bm - b0 + s), 2),
           "makaslar": [{"konum": round(x, 2), "rol": "bas" if i in (0, len(yer) - 1) else "orta"} for i, x in enumerate(yer)],
           "makas_yeri": MY.ozet(plan, ie) if MY.anahtar(ie) else "pano ekleri" if duzenli else "eşit aralık", "komsu": None,
           **({"geri_cm": round(geri, 2), "duvar_b": duvar_b} if geri is not None else {})}
    m = cumba_makaslari(t, ie, plan)
    cx0, cy0, cx1, cy1 = m["kutu"]
    if m["eks"] == 1:                                                            # ön ya da arka cephe: cumbanın mahyası y boyunca
        ca, cb = sorted((m["dis"], m["dis"] + m["ic"] * m["birlesim"])), [cx0, cx1]
    else:
        ca, cb = sorted((m["dis"], m["dis"] + m["ic"] * m["birlesim"])), [cy0, cy1]
    cbm = (cb[0] + cb[1]) / 2
    mp, mq = m["mahya"]["p"], m["mahya"]["q"]
    cumba = {"ad": "cumba", "rol": "cumba", "capraz": True, "cephe": m["cephe"], "dis_uc": round(m["dis"], 2), "a": [round(v, 2) for v in ca],
             "b": [round(v, 2) for v in cb], "aciklik_cm": round(cb[1] - cb[0], 2), "boy_cm": round(m["birlesim"], 2),
             "mahya": [[round(v, 4) for v in mp], [round(v, 4) for v in mq]],
             "mahya_kotu": round(zs + eg * (cbm - cb[0] + s), 2),
             "makas_ust_boy_cm": round((cbm - cb[0] + s) * math.sqrt(1 + eg * eg), 2), "makas_yuksekligi_cm": round(top + eg * (cbm - cb[0] + s), 2),
             "makaslar": [{"konum": round(x, 2), "rol": "bas" if i == 0 else "orta", "uzaklik": round(u, 2), **({} if i == 0 else {"ana_ustunde": True})}
                          for i, (x, u) in enumerate(zip(m["konum"], m["uzaklik"]))],
             "makas_yeri": (f"kalkan duvarının ekseninden {MOD:g} arayla, derelerin birleştiği yere kadar (D-47); ana çatının üstündeki ilki "
                            "iki ana makasa oturur, AP-06 paftasındaki gibi (`cumba_yavru_makasi`)"), "komsu": "ana çatı"}
    if "yavru_boylari" in m:                                                     # BK-49 (D-116): paftadaki yavru makas, boyu paftadan
        for mk, L_ in zip(cumba["makaslar"][1:], m["yavru_boylari"]):
            mk.update({"boy_cm": L_, "paftadan": True})
            u0, u1 = yavru_acikligi(t, cumba, mk["konum"])
            if L_ > u1 - u0 + TOL:                                               # K16: liste paftanın boyunu yazar, 3B dereler arasını çizer
                uyarilar = uyarilar + [f"makas yeri (cumba): yavru makasın boyu evin paftasından L {round(L_ * 10)} (yeri {mk['konum']:g}); "
                                       f"o kesitte dereler arası {round(u1 - u0, 2):g} cm, 3B makası dereler arasında çizer (D-116)"]
        cumba["makas_yeri"] = (f"evin paftasındaki makas planı (`yavru_makaslari_cm`, D-116): kalkan duvarının ekseninden {MOD:g} arayla "
                               f"{len(cumba['makaslar'])} makas, yavru makasın boyu paftanın listesinden")
    elif len(cumba["makaslar"]) > 1:
        yer_, uyari_ = _yavru_yeri(t, cumba, m, [mk["konum"] for mk in ana["makaslar"]])
        if yer_:
            cumba["makaslar"][1].update(yer_)
        else:
            uyarilar = uyarilar + [uyari_]
    return {**t, "capraz": True, "parcalar": [ana, cumba], "uyarilar": uyarilar}


def yavru_acikligi(t: dict, q: dict, konum: float) -> tuple[float, float]:
    """Ana çatının üstündeki cumba makasının iki ucu (dereler arası, makasın uzandığı eksende): `konum`daki kesitte cumba yüzlerinin planı."""
    cumba_yuz = unary_union([Polygon(d["plan"]) for d in t["duzlemler"] if not d["ad"].startswith("ana ")])
    mahya_y = abs(q["mahya"][0][0] - q["mahya"][1][0]) < TOL                     # cumbanın mahyası y boyunca: makas x boyunca
    big = 1e5
    hat = LineString([(-big, konum), (big, konum)] if mahya_y else [(konum, -big), (konum, big)])
    kes = cumba_yuz.intersection(hat)
    if kes.is_empty:
        raise PrefabrikCatiHatasi(f"cumba makası {konum:g}: cumbanın yüzlerini kesmiyor")
    xs = [c[0 if mahya_y else 1] for g in getattr(kes, "geoms", [kes]) for c in g.coords]
    return min(xs), max(xs)
