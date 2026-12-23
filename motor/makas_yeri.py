"""BK-163 (D-273): beşik çatının makası pano ekine oturur; yalnız İş Emri'nde `cati.makas_yeri: "pano_eki"` yazan (yeni) evde.

Kural satırı ve sayılar `kurallar/prefabrik/makas_yeri.json`. Makasların yeri burada bir kez hesaplanır (D-28 madde 1): 3B model
(`ifc_uret`, `cati_capraz`) yeri, yükleme listesi (`prefabrik_liste`) sayıyı buradan okur. Anahtarı yazmayan ev bu dosyadan geçmez.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import geometry as G

_KOK = Path(__file__).resolve().parents[1]
KURAL = json.loads((_KOK / "kurallar" / "prefabrik" / "makas_yeri.json").read_text(encoding="utf-8"))
DEGER = {ad: v["deger"] for ad, v in KURAL["deger"].items() if "deger" in v}
ADIM_CM = float(json.loads((_KOK / "kurallar" / "liste" / "prefabrik.json").read_text(encoding="utf-8"))["kurallar"]["makas_aralik_cm"]["deger"])
PANO_EKI = "pano_eki"


def anahtar(ie: dict) -> bool:
    """İş Emri makası pano ekine oturtuyor mu; tanınmayan değer sessizce yok sayılmaz (K21)."""
    d = (ie.get("cati") or {}).get("makas_yeri")
    if d is None:
        return False
    if d != PANO_EKI:
        raise G.IsEmriHatasi(f"cati.makas_yeri yalnız \"{PANO_EKI}\" olur: {d!r}")
    return True


def diz(bas: float, son: float, ekler: list[float], ortak: list[float], sondan: bool) -> list[float]:
    """İki baş makas (`bas`, `son`) arasındaki makas yerleri, küçükten büyüğe. `ekler`: iki saçak duvarındaki bütün ekler; `ortak`: ikisinde de
    olanlar; `sondan`: dizilim büyük uçtan başlar."""
    s, y = (son, -1.0) if sondan else (bas, 1.0)
    boy = son - bas
    uc, pay, oturma = ADIM_CM + DEGER["uc_payi_cm"], DEGER["hassasiyet_cm"], DEGER["eke_oturma_payi_cm"]
    en_az = 2 * DEGER["uc_payi_cm"]                                   # baş makasın dibine (kendi duvarının üstüne) orta makas konmaz
    en_kisa = ADIM_CM / 2 - oturma                                    # yarım panodan kısa köşe panosunun eki için makas eklenmez
    icte = lambda v: sorted(u for u in ((e - s) * y for e in v) if en_az < u < boy - en_az)   # noqa: E731
    E, O = icte(ekler), icte(ortak)
    yer = [0.0]
    while boy - yer[-1] > uc + pay:
        c = yer[-1]
        erisim = (uc if c == 0.0 else ADIM_CM) + pay
        o = [e for e in O if c + en_kisa <= e <= c + erisim]
        if o:
            n = max(o)
        else:
            n = c + ADIM_CM
            yakin = [e for e in E if abs(e - n) <= oturma + pay]
            if yakin:
                n = min(yakin, key=lambda e: abs(e - n))
        yer.append(n)
    if boy - yer[-1] <= en_az + pay:                                  # son orta makas baş makasın dibinde: son iki aralığı böler
        c = yer[-2]
        orta = (c + boy) / 2
        yer[-1] = min((e for e in O if c + en_az < e < boy - en_az), key=lambda e: abs(e - orta), default=orta)
    return sorted(s + y * u for u in [*yer, boy])


def ana_yerleri(plan: G.Plan, ie: dict) -> list[float]:
    """Ana çatının makas yerleri, mahya boyunca (planın ekseni). Baş makaslar kalkan duvarlarının ekseninde; ekler makasın iki ucunun oturduğu
    dış duvar çizgilerinden."""
    return _yerler(plan, ie)[0]


def _yerler(plan: G.Plan, ie: dict) -> tuple[list[float], list[float] | None]:
    """(makas yerleri, iki saçak duvarındaki ekler; saçak duvarı yoksa None ve eşit aralık)."""
    a0, a1, b0, b1 = ana_dikdortgeni(plan, ie)
    mx = (ie.get("cati") or {}).get("makas_ekseni", "x") == "x"        # makas x'i geçer, mahya y boyunca
    yon = "y" if mx else "x"
    h = next(d.h for d in plan.duvarlar if d.tur == "dis")
    bas, son = a0 + h, a1 - h
    sacak = [d for d in plan.duvarlar if d.tur == "dis" and d.yon == yon and b0 - 0.5 <= d.c - d.h and d.c + d.h <= b1 + 0.5
             and any(p.a1 > bas and p.a0 < son for p in d.panolar)]
    if not sacak:
        n = max(1, math.ceil((son - bas) / ADIM_CM - 1e-6))
        return [bas + i * (son - bas) / n for i in range(n + 1)], None
    yuzler = []
    for c in (min(d.c for d in sacak), max(d.c for d in sacak)):       # makasın iki ucunun oturduğu iki çizgi
        yuzler.append(sorted({round(p.a1, 4) for d in sacak if abs(d.c - c) < 0.5 for p in d.panolar[:-1]}))   # iki panonun eki; duvarın ucu değil
    ortak = [e for e in yuzler[0] if any(abs(e - f) <= DEGER["ortak_ek_payi_cm"] for f in yuzler[1])]
    baslangic = str(((ie.get("yapi") or {}).get("dizilim") or {}).get("baslangic") or "on-sol")
    ekler = sorted({*yuzler[0], *yuzler[1]})
    return diz(bas, son, ekler, ortak, ("arka" if mx else "sag") in baslangic), ekler


def ek_disi(plan: G.Plan, ie: dict) -> list[float] | None:
    """Hiçbir saçak duvarının ekine gelmeyen orta makasların yeri; saçak duvarı yoksa None (hepsi eşit aralıkta)."""
    yer, ekler = _yerler(plan, ie)
    if ekler is None:
        return None
    return [v for v in yer[1:-1] if not any(abs(v - e) <= DEGER["ortak_ek_payi_cm"] for e in ekler)]


def uyarilar(plan: G.Plan, ie: dict) -> list[str]:
    """3B modelin uyarısı (K16): eke oturmayan orta makaslar."""
    disi = ek_disi(plan, ie)
    if disi is None:
        return ["makas yeri: çatının altında saçak duvarı yok; makaslar eşit aralıkta (D-273)"]
    return [f"makas yeri: {len(disi)} orta makas pano ekinde değil ({', '.join(f'{round(v, 2):g}' for v in disi)}); orada ortak ek yok (D-273)"] if disi else []


def ozet(plan: G.Plan, ie: dict) -> str:
    """Yükleme listesindeki makas satırının açıklaması: kaç orta makas ekte, kaçı değil, iki makas arası en çok kaç mm."""
    yer, disi = ana_catisi(plan, ie), ek_disi(plan, ie)
    ara = max(b - a for a, b in zip(yer, yer[1:]))
    nerede = "saçak duvarı yok, eşit aralıkta" if disi is None else "pano eklerinde" + (f"; {len(disi)} orta makas ek dışında, orada iki duvarın ortak eki yok" if disi else "")
    return f"makas planı: {nerede}; iki makas arası en çok {round(ara * 10)} (D-273)"


def ana_dikdortgeni(plan: G.Plan, ie: dict) -> tuple[float, float, float, float]:
    """Ana çatının altındaki gövdenin dikdörtgeni (a0, a1, b0, b1): a mahya, b makas boyunca. Çıkıntılı cumbada çıkıntının dışı. Makası cumba
    makasından başlayan evde (`ana_makas`, D-53) çatı geri çekilir ama saçak duvarı gövdenin kenarındadır; dikdörtgen gövdenindir."""
    from . import cati_prefabrik as CP
    kutu = tuple(float(v) for v in G.govde_kutusu(plan))
    c = ie.get("cati") or {}
    if c.get("tip") == "besik_cumba" and CP.ana_geri_cm(c, plan) is None:
        kutu = tuple(CP.cumba_dikdortgenleri(c, kutu, plan)[0])
    x0, y0, x1, y1 = kutu
    return (y0, y1, x0, x1) if c.get("makas_ekseni", "x") == "x" else (x0, x1, y0, y1)


def devamli(plan: G.Plan, ie: dict, yerler: list[float], a0: float, a1: float) -> list[float]:
    """D-270: ana çatının devamı olan verandada dış kirişin ekseninde baş makas, arada en çok `ADIM_CM` aralıkla orta makas. Evin makasları
    yerinde kalır."""
    from . import veranda as VR
    d0, d1 = (sum(float(v["derinlik"]) for v in plan.dis_verandalar if v["cephe"] in uc and VR.ana_catinin_devami(plan, ie, v))
              for uc in (("on", "sol"), ("arka", "sag")))
    yarim = VR.KIRIS_CM / 2
    out = list(yerler)
    for d, uc, isaret in ((d0, a0 - d0 + yarim, -1), (d1, a1 + d1 - yarim, 1)):
        if d:
            b = abs(uc - (out[0] if isaret < 0 else out[-1]))
            n = math.ceil(b / ADIM_CM - 1e-6)
            ek = [(out[0] if isaret < 0 else out[-1]) + isaret * b * i / n for i in range(1, n + 1)]
            out = sorted(out + ek)
    return out


def ana_catisi(plan: G.Plan, ie: dict) -> list[float]:
    """Ana çatının bütün makasları: ev ve varsa çatının devamı olan veranda. Yükleme listesinin sayısı ve 3B modelin yeri."""
    a0, a1, _b0, _b1 = ana_dikdortgeni(plan, ie)
    return devamli(plan, ie, ana_yerleri(plan, ie), a0, a1)
