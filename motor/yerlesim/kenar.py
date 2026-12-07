"""İE-15 · K3b · Alt çerçeve ve çatı kenarları: montaj rehberinin kartsız yedi parçası (alt çerçeve, saçak omegası, saçak sacı, alın sacı,
baş makas Z'si, C kapama, mahya).

Yer montaj rehberindendir (Lokman'ın 24 Ekim çizimleri; teyit bekleyen maddeler varsayım: Lokman, 25 Ekim 09:10), sayı liste üretecinin
sayma yolundandır: boy modelden ölçülür, sayı kesim planında listenin yöntemiyle çıkar (kuralın `yontem`'i: hatların toplamı, kenar başına
ya da metre; `kesim.py`). Kurallar `kurallar/yerlesim/prefabrik.json`'da (`KENAR`); sayılar `okunan` ile liste kurallarından ve kitaptan
gelir, burada sayı yazılmaz.

Alt çerçeve liste üretecinin okuduğu plandan (`motor.geometry.kur`): dış hat kapalı kısmın dış sınırının her düz kenarı (köşe dahil;
liste üretecinin `dis_cevre_m`'si), iç hat bir iç duvarın bitişik panoları (liste üretecinin iç duvar boyu). Parça hattın kesilen
boşluklar arasındaki kısmıdır; hattın tamamı `HatBoyu_cm`'de, sayı hatların toplamından (kesilen parça artık).

Çatı kenarları K2'nin çatısıyla aynı çerçevede (`cati.cerceve`) ve yalnız beşik çatıda; başka çatı tipinde "kural yok". Saçak omegası iki
saçak duvarının üstünde duvar boyunca, dışarı uzamaz (Lokman, 25 Ekim 17:47 ve 1 Kasım 15:19; D-41); baş makas betopanında ve aynı hatta
devam eden veranda omegasında kesilir; sayı saçak boyundan, gerçek listeler gibi (Lokman, 31 Ekim "gerçek listeye uy"; duvarın dışında kalan
kısım fire). Saçak sacı saçak kenarında saçak ucundan ucuna, mahya kaplamanın üstünde saçak ucundan ucuna; her baş makasın iki eğik kenarında Z, alın sacı ve C kapama (boyu eğik boy). Parça hat ya da kenar başına birdir; stok boyları kesim
planındadır. Kesitler yalnız gösterimdir (`kenar_gosterim`); sayı, boy ve metre onlardan çıkmaz.

Taşan verandanın çatısında (K5b, `veranda.py`) aynı işlevler verandanın çerçevesiyle: saçak omegası yan kirişlerin üstünde kiriş boyunca,
saçak sacı ve mahya saçak ucundan ucuna, dış kalkanın iki eğik kenarında alın sacı, Z ve C kapama (montaj rehberi C kapamayı dört kalkanda
yazar; model atölyesi doğru kabul etti, 30 Ekim; Z: kalkan betopanlı, kenar detayı ana çatınınki, liste üreteci O7'yi kirişli kalkanda da
sayar, K5b TK-01 kıyası). Parçalar `Cati` bilgisini ve `VERANDA_` önekini taşır.

`katman(ie, g, D, kesit, K)` döner: {parcalar, kural_yok, uyarilar, hatlar}. Parçalar K2'ninkilerle aynı biçimdedir ({kural, parca, boy_cm, geo,
bilgi, aciklama}); kartı kart modelinde bulunur (`motor/kart_model.py`).
"""
from __future__ import annotations

import copy

from shapely.geometry import Point, Polygon

from . import cati, girdi, veranda

ALT_CERCEVE = "alt_cerceve_yerlesimi"
CATI_KENARLARI = (("sacak_omegasi_yerlesimi", "saçak omegası", "IfcMember"), ("sacak_saci_yerlesimi", "saçak sacı", "IfcCovering"),
                  ("alin_saci_yerlesimi", "alın sacı", "IfcCovering"), ("bas_makas_z_yerlesimi", "baş makas Z'si", "IfcMember"),
                  ("c_kapama_yerlesimi", "C kapama", "IfcCovering"), ("mahya_yerlesimi", "mahya", "IfcCovering"))
KENAR = (ALT_CERCEVE,) + tuple(ad for ad, _a, _s in CATI_KENARLARI)
CATI_ADI = {ad: adi for ad, adi, _s in CATI_KENARLARI}         # kural → kural yokta parçanın adı (kart modeli "kurulmadı" kartlarını bulur; K5)
GOSTERIM = "kenar_gosterim"
DAMLALIK = "damlalik_yerlesimi"         # D-143: sundurma panelinin (teras paneli) duvar kenarında; yalnız teras panelli evde parça çıkar
KATMAN = "alt çerçeve ve çatı kenarları"
ESIK = 1e-6
YAPISMA_CM = 0.5            # boşluk ve pano uçları Motor'da tam sayıya oturur; bu kadar yakın sayılır (`girdi.YAPISMA_CM` gibi)


def _r(v: float) -> float:
    return round(float(v), 4)


def _dikdortgen(a0: float, a1: float, b0: float, b1: float) -> list[list[float]]:
    return [[a0, b0], [a1, b0], [a1, b1], [a0, b1]]


def _u(c0: float, c1: float, z0: float, h: float, t: float, ters: bool = False) -> list[list[float]]:
    """U kesiti (kesit düzleminde c0..c1 genişlikte, z0'dan h yükseklikte, sac t); `ters` ise ağzı aşağı (ters U)."""
    if ters:
        return [[c0, z0], [c0 + t, z0], [c0 + t, z0 + h - t], [c1 - t, z0 + h - t], [c1 - t, z0], [c1, z0], [c1, z0 + h], [c0, z0 + h]]
    return [[c0, z0], [c1, z0], [c1, z0 + h], [c1 - t, z0 + h], [c1 - t, z0 + t], [c0 + t, z0 + t], [c0 + t, z0 + h], [c0, z0 + h]]


def _kesikler(a0: float, a1: float, bosluklar: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Hattın (a0, a1) boşluklar dışında kalan kısımları."""
    out, u = [], a0
    for b0, b1 in sorted(bosluklar):
        if b1 <= u + ESIK or b0 >= a1 - ESIK:
            continue
        if b0 > u + ESIK:
            out.append((u, b0))
        u = max(u, b1)
    if a1 > u + ESIK:
        out.append((u, a1))
    return out


# ----------------------------------------------------------------------------- alt çerçeve
def alt_cerceve(ie: dict, D: dict, G_: dict) -> tuple[list[dict], list[dict]]:
    """Alt çerçevenin parçaları ve hatları. `D`: kuralın değerleri; `G_`: `kenar_gosterim` kesitleri."""
    from motor import geometry as G

    P = G.kur(copy.deepcopy(ie))
    turler = set(D["kesilen_bosluklar"])
    pay, kanat, t = G_["alt_cerceve"]["pay"], G_["alt_cerceve"]["kanat"], G_["sac"]
    bosluklar = [(d.yon, p.bosluk_dortgeni(a)) for d in P.duvarlar for p in d.panolar for a in p.aciklar if a.tur in turler]
    T = max(2 * d.h for d in P.duvarlar if d.tur == "dis")
    hatlar = []
    fp = P.footprint()
    for g_ in getattr(fp, "geoms", [fp]):
        halka = Polygon(g_.exterior).simplify(0.0)
        cs = list(halka.exterior.coords)
        for (x0, y0), (x1, y1) in zip(cs, cs[1:]):
            if abs(y1 - y0) < ESIK:
                yon, e, a0, a1 = "x", y0, min(x0, x1), max(x0, x1)
            elif abs(x1 - x0) < ESIK:
                yon, e, a0, a1 = "y", x0, min(y0, y1), max(y0, y1)
            else:
                raise ValueError(f"alt çerçeve: dış sınırın kenarı eksene paralel değil ({x0:g}, {y0:g})–({x1:g}, {y1:g})")
            orta = (a0 + a1) / 2
            n = 1 if halka.contains(Point((orta, e + 1) if yon == "x" else (e + 1, orta))) else -1     # içeri
            kes = []
            for byon, (gx0, gy0, gx1, gy1) in bosluklar:
                b0, b1, c0, c1 = (gx0, gx1, gy0, gy1) if yon == "x" else (gy0, gy1, gx0, gx1)
                if byon == yon and min(abs(c0 - e), abs(c1 - e)) <= YAPISMA_CM:
                    kes.append((b0, b1))
            c_a, c_b = e - n * (pay + t), e + n * (T + pay + t)
            hatlar.append({"duvar": "dış", "cerceve": "100'lük", "yon": yon, "c0": min(c_a, c_b), "c1": max(c_a, c_b), "eksen": e,
                           "a0": a0, "a1": a1, "boy": a1 - a0, "kesikler": kes, "kalinlik_cm": T})
    for d in P.duvarlar:
        if d.tur != "ic" or not d.panolar:
            continue
        ps = sorted(d.panolar, key=lambda p: p.a0)
        kosular, k = [], [ps[0]]
        for p in ps[1:]:
            if p.a0 - k[-1].a1 <= YAPISMA_CM:
                k.append(p)
            else:
                kosular.append(k); k = [p]
        kosular.append(k)
        cerceve = "100'lük" if round(2 * d.h * 10) >= D["ic_100_esigi_mm"] else "60'lık"
        for k in kosular:
            kes = [((g[0], g[2]) if d.yon == "x" else (g[1], g[3])) for g in (p.bosluk_dortgeni(a) for p in k for a in p.aciklar if a.tur in turler)]
            hatlar.append({"duvar": "iç", "cerceve": cerceve, "yon": d.yon, "c0": d.c - d.h - pay - t, "c1": d.c + d.h + pay + t, "eksen": d.c,
                           "a0": k[0].a0, "a1": k[-1].a1, "boy": sum(p.boy for p in k), "kesikler": kes, "kalinlik_cm": 2 * d.h})
    hatlar.sort(key=lambda h: (h["duvar"] != "dış", h["yon"], h["eksen"], h["a0"]))
    parcalar = []
    for i, h in enumerate(hatlar, 1):
        h["no"] = i
        kesit = _u(h["c0"], h["c1"], -t, kanat, t)
        h["parcalar"] = _kesikler(h["a0"], h["a1"], h["kesikler"])
        for j, (s0, s1) in enumerate(h["parcalar"], 1):
            parcalar.append({"kural": ALT_CERCEVE, "parca": "alt_cerceve", "boy_cm": _r(s1 - s0),
                             "geo": {"tip": "prizma", "duzlem": "yz" if h["yon"] == "x" else "xz", "noktalar": kesit, "a0": s0, "a1": s1},
                             "bilgi": {"Cerceve": h["cerceve"], "Duvar": h["duvar"], "Hat": i, "HatBoyu_cm": _r(h["boy"]), "Parca": j},
                             "aciklama": f"{h['duvar']} hat {i} ({'y' if h['yon'] == 'x' else 'x'} = {h['eksen']:g}, {h['a0']:g}–{h['a1']:g}), "
                                         f"{s0:g}–{s1:g}"})
    return parcalar, [{"no": h["no"], "duvar": h["duvar"], "cerceve": h["cerceve"], "yon": h["yon"], "eksen_cm": _r(h["eksen"]),
                       "a0_cm": _r(h["a0"]), "a1_cm": _r(h["a1"]), "boy_cm": _r(h["boy"]),
                       "kesikler_cm": [[_r(a), _r(b)] for a, b in sorted(h["kesikler"])], "parcalar_cm": [_r(b - a) for a, b in h["parcalar"]]}
                      for h in hatlar]


# ----------------------------------------------------------------------------- çatı kenarları
def _coklu(F: dict, kesitler: list[tuple[list, float, float]]) -> dict:
    return {"tip": "coklu", "parcalar": [cati._prizma(F, uz, v0, v1) for uz, v0, v1 in kesitler]}


def _bant(F: dict, u0: float, u1: float, dz0: float, dz1: float) -> list[list[float]]:
    """Makas üst başlığının üst yüzünü izleyen şerit (u–z kesiti): u0'dan u1'e, üst yüzün dz0 ile dz1 üstünde."""
    return [[u0, cati._ust(F, u0) + dz0], [u1, cati._ust(F, u1) + dz0], [u1, cati._ust(F, u1) + dz1], [u0, cati._ust(F, u0) + dz1]]


def kesen_araliklar(engeller: list[dict], geo: dict) -> list[tuple[float, float]]:
    """Kesiti (`u`–`z`) `geo`'nun kesitinin zarfıyla kesişen engellerin (prizma ya da çoklu prizma) `v` aralıkları. Saçak omegası baş makas
    betopanında kesilir, levha geçer (CIO onayı 31 Ekim 2026 16:58, seçenek a; geometri hakemi BK-19: dikey levhanın ucu omeganın kesitine
    iner); ana çatının omegası, aynı hatta devam eden taşan veranda omegasının üstüne binmez (kalkan saçağında iki omega üst üste düşmez)."""
    P = Polygon(geo["noktalar"]).envelope
    out = []
    for p in engeller:
        for q in p["geo"]["parcalar"] if p["geo"]["tip"] == "coklu" else [p["geo"]]:
            if q["tip"] == "prizma" and q["duzlem"] == geo["duzlem"] and Polygon(q["noktalar"]).intersection(P).area > ESIK:
                out.append((q["a0"], q["a1"]))
    return out


def sacak_omegasi(g: dict, G_: dict, F: dict | None = None, engeller: list[dict] | None = None, yuz_: str | None = None,
                  duvar: list[tuple[float, float]] | None = None) -> list[dict]:
    """Saçak duvarlarının üstünde duvar boyunca (ana çatıda `0`..`boy`), taşan verandada (`F`, K5b) yan kirişlerin üstünde kiriş boyunca
    (`w0`..`w1`); saçağa uzamaz, saçaktan saçağa yalnız baş makas omegası gider (Lokman, 25 Ekim 17:47 "duvar boyu" ve 1 Kasım 2026 15:19;
    D-41). Sayı saçak boyundan (`v0`..`v1`), gerçek Portatifev listeleri gibi (Lokman, 31 Ekim 13:40 "gerçek listeye uy"; D-39): her parça
    hattın (`Hat`, `HatBoyu_cm` = saçak boyu) parçasıdır, duvarın dışında kalan kısım fire. Kesitine baş makas betopanı ya da verandanın
    omegası (`engeller`) iniyorsa hat orada kesilir (`kesen_araliklar`). Girintili gövdenin şerit çatısında (`serit.py`, İE-24) `F` saçak
    kenarının çerçevesidir (`v0`..`v1` kenarın uçları), `duvar` kenarın altındaki duvar aralıkları ve `yuz_` o kenarın yüzü (öteki yüz
    kurulmaz)."""
    F = F or cati.cerceve(g)
    w, h = G_["sacak_omegasi"]
    v0, v1 = F["v0"], F["v1"]
    duvar = duvar or [(F.get("w0", 0.0), F.get("w1", F["boy"]))]
    ne = "kirişin" if "kiris" in F else "duvarının"                    # taşan verandanın çerçevesinde dış kiriş var (`veranda.cerceveler`)
    out = []
    for yuz, u0 in (("sol", 0.0), ("sag", F["aciklik"] - w)):
        if yuz_ is not None and yuz != yuz_:
            continue
        uz = _u(u0, u0 + w, g["duvar_h"], h, G_["sac"], ters=True)
        kes = [k for d0, d1 in duvar for k in _kesikler(d0, d1, kesen_araliklar(engeller or [], cati._prizma(F, uz, d0, d1)))]
        for j, (a0, a1) in enumerate(kes, 1):
            bilgi = {"Yuz": yuz, "Hat": yuz, "HatBoyu_cm": _r(v1 - v0), "Parca": j}
            aciklama = f"{yuz} saçak {ne} üstü, {a1 - a0:g} cm ({'kiriş' if 'kiris' in F else 'duvar'} boyunca; sayı saçak boyundan, {v1 - v0:g} cm)"
            if len(kes) > 1:
                aciklama += f", {j}. parça {a0:g}–{a1:g}"
            out.append({"kural": "sacak_omegasi_yerlesimi", "parca": "sacak_omegasi", "boy_cm": _r(a1 - a0),
                        "geo": cati._prizma(F, uz, a0, a1), "bilgi": bilgi, "aciklama": aciklama})
    return out


def sacak_saci(g: dict, G_: dict, F: dict | None = None) -> list[dict]:
    """Tırnak saçak omegasının üstünde, saçak altı omeganın üstü kotunda saçak ucuna, alın saçak ucunda yukarı, kıvrım alnın üstünden dışarı
    (dereye)."""
    F = F or cati.cerceve(g)
    S, t = G_["sacak_saci"], G_["sac"]
    zo = g["duvar_h"] + G_["sacak_omegasi"][1]
    out = []
    for yuz, ue, i in (("sol", -F["s"], 1), ("sag", F["aciklik"] + F["s"], -1)):
        ic = 0.0 if yuz == "sol" else F["aciklik"]
        kesitler = [(_dikdortgen(*sorted((ue, ic + i * S["tirnak"])), zo, zo + t), F["v0"], F["v1"]),
                    (_dikdortgen(*sorted((ue, ue + i * t)), zo, zo + S["alin"]), F["v0"], F["v1"]),
                    (_dikdortgen(*sorted((ue, ue - i * S["kivrim"])), zo + S["alin"] - t, zo + S["alin"]), F["v0"], F["v1"])]
        out.append({"kural": "sacak_saci_yerlesimi", "parca": "sacak_saci", "boy_cm": _r(F["v1"] - F["v0"]), "geo": _coklu(F, kesitler),
                    "bilgi": {"Yuz": yuz}, "aciklama": f"{yuz} saçak kenarı, {F['v1'] - F['v0']:g} cm (saçak ucundan ucuna)"})
    return out


def mahya(g: dict, G_: dict, kesit: dict, F: dict | None = None, trapez_m: float | None = None) -> list[dict]:
    """Mahya kaplamanın üstünde saçak ucundan ucuna. `trapez_m` verilirse (trapez sac kaplama, İE-15 K6) trapez sac mahyası (CK-07): parça
    boyu sacın kapatması (`ParcaBoyu_m`; D-50, M-11), kesiti metal kiremit mahyasınınki gibi, kanatları her yanda 35 cm (`trapez_mahya`;
    Lokman, 10 Kasım 2026 04:45: "Trapez mahya L:100 ve 35x35"; D-74)."""
    F = F or cati.cerceve(g)
    t, w = G_["sac"], G_["trapez_mahya" if trapez_m else "mahya"]["kanat"] * F["kos"]
    dz = kesit["asik"][0] + kesit["kaplama"]
    L, M, R = ([u, cati._ust(F, u) + dz] for u in (F["um"] - w, F["um"], F["um"] + w))
    kesit_ = [L, M, R, [R[0], R[1] + t], [M[0], M[1] + t], [L[0], L[1] + t]]
    if trapez_m:
        return [{"kural": "mahya_yerlesimi", "parca": "trapez_mahya", "boy_cm": _r(F["v1"] - F["v0"]), "geo": cati._prizma(F, kesit_, F["v0"], F["v1"]),
                 "bilgi": {"ParcaBoyu_m": trapez_m}, "aciklama": f"trapez sac mahyası, {F['v1'] - F['v0']:g} cm (saçak ucundan ucuna)"}]
    return [{"kural": "mahya_yerlesimi", "parca": "mahya", "boy_cm": _r(F["v1"] - F["v0"]), "geo": cati._prizma(F, kesit_, F["v0"], F["v1"]),
             "bilgi": {}, "aciklama": f"mahya, {F['v1'] - F['v0']:g} cm (saçak ucundan ucuna)"}]


def damlalik(g: dict, D: dict, t: float, kaplama: float) -> list[dict]:
    """D-143: damlalık (Z) her teras panelinin (`cati.tip: teras_paneli`, D-52) duvar kenarında, duvarın dış yüzünde, panelin eni boyunca
    (Lokman, D-133: "damlalık bu duvar ile trapez sacın üstüne geliyor"). Teras başına bir parça (hattın tamamı); sayı kesim planında,
    terasların enlerinin toplamından (liste üretecinin D-57 yolu). Kesit yalnız gösterim (`kesit`): duvara yaslanan kanat, sacın üstündeki
    kanat, uçtaki iniş sacın üstüne değer; duvar kanadı duvarın üstünü (ana saçağın altı) aşmaz; sacın üstü panelin duvardaki üstü + kaplama
    (D-40'ın kalınlaşması değil: teras panelinin sacı trapez). Parçada panelin plan kutusu (`Panel_cm`; kat planında yer göstermek için)
    ve stok boyu (`ParcaBoyu_cm`)."""
    K = D["kesit"]
    L0 = round(D["parca_boyu"] * 100, 6)
    out = []
    for v in g["dis_verandalar"]:
        c = v["cati"] or {}                                            # cumbalı verandada çatı ana çatının cumbası (`cati` None; 45 m²)
        if c.get("tip") != "teras_paneli":
            continue
        X0, Y0, X1, Y1 = c["kutu"]
        cephe = v["cephe"]
        # duvarın dış yüzü (w) ve dışarı yönü (d); hat panelin eni boyunca (a0..a1). `veranda.teras_paneli`'nin kutusu.
        w, d = {"on": (Y1, -1), "arka": (Y0, 1), "sol": (X1, -1), "sag": (X0, 1)}[cephe]
        a0, a1 = (X0, X1) if cephe in ("on", "arka") else (Y0, Y1)
        zb = c["mahya_kotu"] + kaplama
        zu = zb + K["uc"]                                               # sacın üstündeki kanat; uçtaki iniş sacın üstüne değer
        zt = max(zu + t, min(zb + K["duvar"], g["duvar_h"]))           # duvar kanadı duvarın üstünü (ana saçağın altı) aşmaz
        kesitler = [(_dikdortgen(*sorted((w, w + d * t)), zb, zt), a0, a1),
                    (_dikdortgen(*sorted((w, w + d * K["ust"])), zu, zu + t), a0, a1),
                    (_dikdortgen(*sorted((w + d * (K["ust"] - t), w + d * K["ust"])), zb, zu), a0, a1)]
        duzlem = "yz" if cephe in ("on", "arka") else "xz"          # kesit hatta dik düzlemde, hat boyunca
        geo = {"tip": "coklu", "parcalar": [{"tip": "prizma", "duzlem": duzlem, "noktalar": uz, "a0": b0, "a1": b1} for uz, b0, b1 in kesitler]}
        boy = _r(a1 - a0)
        out.append({"kural": DAMLALIK, "parca": "damlalik", "boy_cm": boy, "geo": geo,
                    "bilgi": {"Cati": v["ad"], "Hat": v["ad"], "HatBoyu_cm": boy, "Duvar": cephe, "ParcaBoyu_cm": L0,
                              "Panel_cm": ";".join(f"{q:g}" for q in (X0, Y0, X1, Y1))},
                    "aciklama": f"{v['ad']}: damlalık, sundurma panelinin duvar kenarı, {boy:g} cm"})
    return out


def ana_kalkanlar(g: dict, F: dict, kesit: dict) -> list[dict]:
    """Ana çatının kalkanları (baş makaslar): adı, dışarı yönü, betopanın dış yüzü ve kalkan saçağının ucu (`v`)."""
    out = []
    for m in sorted((m for m in g["makaslar"] if m["rol"] == "bas"), key=lambda m: m["konum"]):
        on = m["konum"] < F["boy"] / 2
        out.append({"ad": m["ad"], "on": on, "v_dis": -kesit["betopan"] if on else F["boy"] + kesit["betopan"], "v_uc": F["v0"] if on else F["v1"]})
    return out


def kalkan_kenarlari(g: dict, G_: dict, kesit: dict, kurallar: set[str], F: dict | None = None,
                     kalkanlar: list[dict] | None = None, yuzler: list[tuple] | None = None) -> list[dict]:
    """Her baş makasın iki eğik kenarında (saçak ucundan mahyaya) Z, alın sacı ve C kapama. Kalkanın dışı uç duvarın dış yüzündeki
    betopanın dışıdır; kalkan saçağı oradan saçak ucuna (aşık uçlarına). Z makasın üstünden betopanın dışına iner; alın sacının saçak altı
    makas üstünün `makas_ustunden` altında, tırnağı Z'de; C kapama aşık uçlarında aşığın üstünden alın sacının saçak altına; alın sacının
    alnı en önde, kıvrımı kaplamanın kenarını kavrar. `kalkanlar` ({ad, on, v_dis, v_uc}) verilmezse ana çatının baş makasları
    (`ana_kalkanlar`); taşan verandada dış kalkan (`veranda.kalkan`, K5b). `yuzler` ([(yüz, u0, u1)]) verilirse yalnız o eğik kenar parçaları
    (İE-24, girintili gövde: ana çatının cumba üstünde kalan kısa alın kenarı; boyu u aralığının eğik boyu); verilmezse iki eğik kenarın tamamı."""
    F = F or cati.cerceve(g)
    t = G_["sac"]
    Z, A, C = G_["bas_makas_z"], G_["alin_saci"], G_["c_kapama"]
    a = kesit["asik"][0]
    out = []
    for m in (kalkanlar if kalkanlar is not None else ana_kalkanlar(g, F, kesit)):
        s = -1 if m["on"] else 1                                              # kalkanın dışarı yönü (v)
        v_dis, v_uc = m["v_dis"], m["v_uc"]                                   # betopanın dış yüzü, kalkan saçağının ucu (aşık uçları)

        def v(a_, b_):                                                        # dışarı yönde a_..b_ (v_dis'ten ölçü değil, mutlak)
            return min(a_, b_), max(a_, b_)
        for yuz, u0, u1 in (yuzler or (("sol", -F["s"], F["um"]), ("sag", F["um"], F["aciklik"] + F["s"]))):
            bilgi = {"Makas": m["ad"], "Yuz": yuz}
            # çatının kenarından verilen parça (`yuzler`) liste üreteci gibi milimetreye: liste çatı kenarını `round(boy / 100, 3)` m okur
            # (`prefabrik_liste._capraz_cumba_catilari`, İE-24); sayı onun yoluyla (AP-16: 25,30 m ÷ 2,3 = 11; geometri hakemi, İE-15 K6)
            egik = F["egik"] if yuzler is None else round((u1 - u0) / F["kos"], 1)
            ortak = {"boy_cm": _r(egik), "bilgi": bilgi}
            if "bas_makas_z_yerlesimi" in kurallar:
                kes = [(_bant(F, u0, u1, 0.0, t), *v(v_dis, v_dis - s * Z["ust_kanat"])),
                       (_bant(F, u0, u1, -Z["centik"], t), *v(v_dis, v_dis + s * t)),
                       (_bant(F, u0, u1, -Z["centik"], -Z["centik"] + t), *v(v_dis, v_dis + s * Z["dis_kanat"]))]
                out.append({"kural": "bas_makas_z_yerlesimi", "parca": "bas_makas_z", "geo": _coklu(F, kes), **ortak,
                            "aciklama": f"{m['ad']}, {yuz} eğik kenar, {egik:.1f} cm"})
            if "c_kapama_yerlesimi" in kurallar:
                z0 = a - C["govde"]
                kes = [(_bant(F, u0, u1, z0, a), *v(v_uc, v_uc + s * t)),
                       (_bant(F, u0, u1, a - t, a), *v(v_uc + s * t, v_uc - s * C["kanat"])),
                       (_bant(F, u0, u1, z0, z0 + t), *v(v_uc + s * t, v_uc - s * C["kanat"]))]
                out.append({"kural": "c_kapama_yerlesimi", "parca": "c_kapama", "geo": _coklu(F, kes), **ortak,
                            "aciklama": f"{m['ad']}, {yuz} eğik kenar, aşık uçlarında, {egik:.1f} cm"})
            if "alin_saci_yerlesimi" in kurallar:
                z0 = -A["makas_ustunden"]
                on_yuz = v_uc + s * t                                         # C kapamanın önü
                kes = [(_bant(F, u0, u1, z0 - t, z0), *v(v_dis + s * Z["dis_kanat"], on_yuz)),
                       (_bant(F, u0, u1, z0, z0 + A["alin"]), *v(on_yuz, on_yuz + s * t)),
                       (_bant(F, u0, u1, z0 + A["alin"] - t, z0 + A["alin"]), *v(on_yuz + s * t, on_yuz + s * t - s * A["kivrim"]))]
                out.append({"kural": "alin_saci_yerlesimi", "parca": "alin_saci", "geo": _coklu(F, kes), **ortak,
                            "aciklama": f"{m['ad']}, {yuz} eğik kenar, {egik:.1f} cm"})
    return out


def _levhalar(g: dict, D: dict, kesit: dict, K: dict, F: dict | None = None) -> list[dict]:
    """Çatı katmanının kurduğu baş makas betopanı levhaları (ana çatı ya da taşan verandanın dış kalkanı; aynı işlev ve değerler,
    `cati.betopan_degerleri`); kural o çatı tipinde yoksa ya da levha kurulamıyorsa ("kural yok") boş."""
    ad = "bas_makas_betopani_yerlesimi"
    izin = K[ad].get("cati_tipleri")
    if izin and g["cati_tipi"] not in izin:
        return []
    if g.get("cati_serit") and F is None:                           # İE-24: girintili gövdenin her parçasının baş makasları (`serit.betopan`)
        from . import serit
        return serit.betopan(g, cati.betopan_degerleri(D[ad], kesit), kesit["betopan"])[0]
    kalkanlar = [veranda.kalkan(F, kesit["betopan"])] if F else None
    return cati.betopan(g, cati.betopan_degerleri(D[ad], kesit), F, kalkanlar)[0]


def katman(ie: dict, g: dict, D: dict, kesit: dict, K: dict) -> dict:
    """K3b'nin parçaları. `g`: yerleşimin girdisi (`girdi.kur`; makaslar kart modelinden); `D`: bütün kuralların değerleri
    (`motor.yerlesim.degerler`); `kesit`: K2'nin gösterim kesitleri (aşığın yüksekliği, kaplama ve betopan kalınlığı); `K`: yerleşim
    kuralları (`cati_tipleri` kuralın kendisinden okunur, K2'deki gibi: yazılı değilse her çatı)."""
    G_ = D[GOSTERIM]["kesit_cm"]
    from . import kaplama_kalinlasma, kaplama_turu, kaplama_yazisi, trapez_kapatma_m
    kaplama0 = kesit["kaplama"]                 # D-143: damlalık teras panelinin trapez sacında; sandviç kalınlaşması (D-40) ona girmez
    dk = kaplama_kalinlasma(D["cati_kaplamasi"], kaplama_turu(g, D["cati_kaplamasi"])[0])
    # İE-15 K6: trapez sac kaplamada mahya trapez sac mahyasıdır (CK-07), parçası sacın kapatması kadar (D-50, M-11; liste üreteciyle aynı okuma)
    tm = trapez_kapatma_m(g, D["cati_kaplamasi"]) if D["mahya_yerlesimi"]["trapez_yazisi"] in kaplama_yazisi(g) else None
    if dk:                                      # D-40: sandviç panelde kaplama kalınlaşır, alın sacının alnı o kadar genişler; başka parça değişmez
        kesit = {**kesit, "kaplama": kesit["kaplama"] + dk}
        G_ = {**G_, "alin_saci": {**G_["alin_saci"], "alin": G_["alin_saci"]["alin"] + dk}}
    parcalar, kural_yok, uyarilar = [], [], []
    ac, hatlar = alt_cerceve(ie, D[ALT_CERCEVE], G_)
    parcalar += ac
    kurulan = set()
    for ad, adi, sinif in CATI_KENARLARI:
        izin = K[ad].get("cati_tipleri")
        if izin and g["cati_tipi"] not in izin:
            kural_yok.append({"parca": adi, "sinif": sinif, "neden": girdi.cati_disi(g["cati_tipi"], ad, izin), "cati": g["cati_tipi"]})
            continue
        if ad in ("alin_saci_yerlesimi", "bas_makas_z_yerlesimi", "c_kapama_yerlesimi") and not any(m["rol"] == "bas" for m in g["makaslar"]):
            kural_yok.append({"parca": adi, "sinif": sinif, "neden": f"{ad}: bugünkü IFC'de baş makas yok (kalkan kenarı kurulamaz)"})
            continue
        kurulan.add(ad)
    verandalar = veranda.cerceveler(g)[0] if g["dis_verandalar"] and g["cati_tipi"] in K[veranda.KURAL]["cati_tipleri"] else []
    omega = "sacak_omegasi_yerlesimi" in kurulan
    serit_ = g.get("cati_serit")
    # D-39: saçak omegası betopan levhasında ve devam eden veranda omegasında kesilir (`kesen_araliklar`); girintili gövdede de
    levhalar = (_levhalar(g, D, kesit, K) + [q for F in verandalar for q in _levhalar(g, D, kesit, K, F)]) if omega else []
    if serit_:                                                       # İE-24: girintili gövde (ana çatı + paralel cumba; `serit.py`)
        from motor.genel import cati_genel

        from . import serit
        parcalar += serit.kenarlar(g, cati_genel.cati_kur(serit_), G_, kesit, kurulan, levhalar, trapez_m=tm)
    v_omega = [sacak_omegasi(g, G_, F, levhalar) if omega else [] for F in verandalar]
    if not serit_:
        if omega:
            parcalar += sacak_omegasi(g, G_, engeller=levhalar + [q for vo in v_omega for q in vo])
        if "sacak_saci_yerlesimi" in kurulan:
            parcalar += sacak_saci(g, G_)
        parcalar += kalkan_kenarlari(g, G_, kesit, kurulan)
        if "mahya_yerlesimi" in kurulan:
            parcalar += mahya(g, G_, kesit, trapez_m=tm)
    # K5b: taşan verandaların çatı kenarları (çerçeveyi kuramayan verandanın "kural yok"u yerleşimin çatı katmanlarında yazılı)
    for F, vo in zip(verandalar, v_omega):
        vp = list(vo)
        if "sacak_saci_yerlesimi" in kurulan:
            vp += sacak_saci(g, G_, F)
        vp += kalkan_kenarlari(g, G_, kesit, kurulan & {"alin_saci_yerlesimi", "bas_makas_z_yerlesimi", "c_kapama_yerlesimi"}, F,
                               [veranda.kalkan(F, kesit["betopan"])])
        if "mahya_yerlesimi" in kurulan:
            vp += mahya(g, G_, kesit, F, trapez_m=tm)
        parcalar += veranda.isaretle(vp, F)
    parcalar += damlalik(g, D[DAMLALIK], G_["sac"], kaplama0)     # D-143: sundurma panelinin duvar kenarında (teras panelsiz evde yok)
    return {"parcalar": parcalar, "kural_yok": kural_yok, "uyarilar": uyarilar, "hatlar": hatlar}
