"""Parapetli kırma çatı (46 m² ofis; BK-156, D-266): montaj rehberinde çatının çelik karkası, aşıkları ve özel büküm deresi.

Rehberin şablonu (`sahne.js`) beşik çatıyı kurar. Parapetli kırma çatı onun dışındadır; parçaları rehbere "ek parça" olarak gelir
(`ek.py` biçimi). Duvarlar var olan onaylı kodla kurulur: aynı İş Emri vekil bir beşik çatıyla `veri.kur`'dan geçer, sonra beşik çatının
bütün parçaları atılır ve yerlerine bu dosyanın parçaları konur. Rehber kendi geometrisini uydurmaz (D-28 madde 1):

- **Çelik karkas** (makas, tavan paneli, üçgen çatı paneli, parapet çerçevesi) orijinal üretim dosyasından (`araclar/uretim/`; Lokman,
  24 Kasım 2026 07:35:17 UTC: "Montaj Rehberlerinde bundan sonra orjinal üretim çizimleri dursun"). Her çerçevenin binadaki yeri
  `parapet_karkas.json`'da bir satırdır. Çerçeve adı ya da sayısı tutmazsa rehber kurulmaz.
- **Adım sırası, aşık ve dere** kural dosyasından (`kurallar/rehber/parapet_cati.json`): Lokman'ın 19 Aralık 2026 sözleri.
- **Aşık sıraları** liste ve kart modelinin kuralından (`motor.prefabrik_liste.asik_mesafeleri`).

- **Tavan omegası yok** (Lokman, 20 Aralık 2026 05:49:27 UTC: "10 adım tavan omegaları hiç gelmesin"). **Çatı izolasyonu** şimdilik yok
  (05:49:59 UTC; yeri kartla soruldu): kodu (`_yalitim`) durur, adım sırasına girerse çizilir.
- **Son adım katmanlı 3B görünüştür** (Lokman, 20 Aralık 2026 06:22:17 UTC: "15. adım son 16. ve diğer adımları sil ama senden şunu istiyorum
  bana verdiğin 3B layerli yapalım …"; 06:23:50 UTC: "16. adım makasları renklendir aynı bana verdiğin gibi layer koy … aşık layeride ekler
  misin?"). Katmanlar ve renkleri kural dosyasının `katman_adimi` satırından; şablon `D.katman`'ı okur. Çatı örtüsü (OSB + bitüm + yaprak
  shingle, 19 Aralık 21:24:13 UTC) o sözle adım sırasından çıktı; kodu (`_ortu`) durur.

Bilinmeyen parça çizilmez: parapet kaplaması, tavan alçıpanı.
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

from . import ek as EK
from . import sac_sozleri as SS

KOK = Path(__file__).resolve().parents[3]
KAYIT = Path(__file__).with_name("parapet_karkas.json")
KURAL = KOK / "kurallar" / "rehber" / "parapet_cati.json"

# Vekil çatı: duvarları var olan kodla kurmak için. Değerleri duvarı etkilemez; çatı parçalarının hepsi atılır.
VEKIL_CATI = {"tip": "besik", "egim_yuzde": 33, "sacak_cm": 40, "topuk_cm": 10, "makas_yonu": "kisa_kenar", "makas_ekseni": "y"}

GRUP = {   # grup → (adım, ad, sıra tabanı)
    "tam": ("makas", "Makas (tam)"), "kesik": ("makas", "Makas (kesik)"),
    "kisa": ("kisa", "Kısa makas"), "capraz": ("kisa", "Çapraz makas"),
    "tavan": ("tavanp", "Tavan paneli"), "kose": ("tavanp", "Tavan paneli (üçgen köşe)"),
    "cati": ("catip", "Çatı paneli (üçgen)"), "parapet": ("parapet", "Parapet çerçevesi"),
}
YER = {"tam": "ana makas, binanın enine", "kesik": "uçtaki ana makas; üstü düz kesik", "kisa": "kesik makastan kısa cepheye, dik",
       "capraz": "köşeden kesik makasa, 45°", "tavan": "makasların arasında, parapetin dış yüzüne kadar", "kose": "köşede, çapraz makasın yanında",
       "cati": "kesik makas ile ilk tam makasın arasında; üst yüzü makasla sıfır", "parapet": "tavan panelinin üstünde, dış kenarda"}


def gerekli(ie: dict) -> bool:
    c = ie.get("cati") or {}
    return c.get("tip") == "kirma" and bool(c.get("parapet"))


def kural() -> dict:
    return json.loads(KURAL.read_text(encoding="utf-8"))["kurallar"]


def kayit(ie: dict, Hata=ValueError) -> dict:
    K = json.loads(KAYIT.read_text(encoding="utf-8"))["evler"].get(ie.get("is_emri_no"))
    if K is None:
        raise Hata(f"parapetli kırma çatı: {ie.get('is_emri_no')} için çelik karkas yerleşimi kayıtlı değil (parapet_karkas.json)")
    return K


def vekil(ie: dict) -> dict:
    """Duvarların İş Emri: aynı ev, vekil beşik çatı. Yalnız rehberin duvar adımları için; listesi ve modeli teslim edilmez."""
    v = copy.deepcopy(ie)
    v["cati"] = dict(VEKIL_CATI)
    return v


def _cerceveler(K: dict, Hata=ValueError) -> dict[str, dict]:
    from araclar.uretim import makas as UM, panel as UP
    kok = KOK / K["uretim"]
    FR = {}
    for tur, ad in K["girdiler"].items():
        g = json.loads((kok / ad).read_text(encoding="utf-8"))
        for fr in (UM if tur == "makas" else UP).girdiden(g):
            if fr["cerceve"] in FR:
                raise Hata(f"üretim dosyasında {fr['cerceve']} iki kez")
            FR[fr["cerceve"]] = fr
    adlar = [r["cerceve"] for r in K["yerlesim"]]
    if sorted(adlar) != sorted(FR):
        raise Hata(f"çelik karkas: yerleşimde {len(adlar)} çerçeve, üretim dosyasında {len(FR)}; adlar tutmuyor "
                   f"({sorted(set(adlar) ^ set(FR))[:6]})")
    say = {g: sum(r["grup"] == g for r in K["yerlesim"]) for g in GRUP}
    if say != K["adet"]:
        raise Hata(f"çelik karkas: yerleşimdeki adetler {say}, kayıttaki {K['adet']}")
    return FR


def _capraz(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _cubuklar(fr: dict, r: dict, zb: float, KS: dict) -> list[list[float]]:
    """Çerçeveyi yerleşim satırıyla binaya oturtur: (x, y) mm → o + u·x + v·y (mm), sonra cm; `zb` duvar üstünün kotu (cm).
    Çubuk `ek._makas_cubuklari` biçiminde: gerçek dudaklı C kesit, sırt çerçeve düzlemine dik."""
    o, u, v = r["o"], r["u"], r["v"]
    if abs(sum(a * b for a, b in zip(u, v))) > 1e-6 or any(abs(math.hypot(*w) - 1) > 1e-6 for w in (u, v)):
        raise ValueError(f"{r['cerceve']}: yerleşim eksenleri dik ve birim değil")
    n = _capraz(v, u)
    out = []
    for p in fr["parcalar"]:
        k = EK._gercek_kesit(KS, p)
        P = [(o[i] + u[i] * p["x1"] + v[i] * p["y1"]) / 10 for i in range(3)]
        Q = [(o[i] + u[i] * p["x2"] + v[i] * p["y2"]) / 10 for i in range(3)]
        P[2] += zb
        Q[2] += zb
        out.append([round(x, 2) for x in (*P, *Q, k["kanat_mm"] / 10, p["sirt"] / 10)] + [round(x, 6) for x in n] +
                   [-1 if p["yon"] == "LABEL_NRM" else 1, p["kalinlik"] / 10, p["kanat"] / 20, k["dudak_mm"] / 10])
    return out


def _boy(fr: dict) -> float:
    return sum(math.hypot(p["x2"] - p["x1"], p["y2"] - p["y1"]) for p in fr["parcalar"]) / 1000


# --- Halka süpürme: kesit (d, z) noktalarıyla verilir; d dikdörtgenin kenarından içeri uzaklık. Köşede iki cephenin parçası
# köşegen üstünde kendiliğinden açılı kesilir ve uç uca değer (kırma çizgisi dikdörtgenin köşegenidir).
CEPHE = ("ön", "sağ", "arka", "sol")


def _nokta(rect, cephe: int, d: float, uc: int):
    x0, y0, x1, y1 = rect
    if cephe == 0:
        return (x0 + d if uc == 0 else x1 - d, y0 + d)
    if cephe == 2:
        return (x0 + d if uc == 0 else x1 - d, y1 - d)
    if cephe == 3:
        return (x0 + d, y0 + d if uc == 0 else y1 - d)
    return (x1 - d, y0 + d if uc == 0 else y1 - d)


def _kalinlastir(hat, t: float):
    """Orta çizgi `hat` ((a, b) noktaları) → her doğru parçası için t kalınlığında dörtgen (dört köşe)."""
    out = []
    for (a0, b0), (a1, b1) in zip(hat, hat[1:]):
        L = math.hypot(a1 - a0, b1 - b0)
        if L < 1e-9:
            continue
        na, nb = -(b1 - b0) / L * t / 2, (a1 - a0) / L * t / 2
        out.append([(a0 + na, b0 + nb), (a1 + na, b1 + nb), (a1 - na, b1 - nb), (a0 - na, b0 - nb)])
    return out


def _supur(M: dict, rect, cephe: int, dortgenler) -> None:
    """Her dörtgeni ((d, z) köşeleri) cephenin boyunca prizma yapar; iki sarımla (tek yüzlü malzeme)."""
    for q in dortgenler:
        i0 = len(M["v"]) // 3
        for uc in (0, 1):
            for d, z in q:
                x, y = _nokta(rect, cephe, d, uc)
                M["v"] += [round(x, 2), round(y, 2), round(z, 2)]
        for a, b, c, e in EK.KUTU_YUZLERI:
            M["f"] += [i0 + a, i0 + b, i0 + c, i0 + a, i0 + c, i0 + e, i0 + c, i0 + b, i0 + a, i0 + e, i0 + c, i0 + a]


def _cephe_boyu(rect, cephe: int, d: float) -> float:
    (ax, ay), (bx, by) = _nokta(rect, cephe, d, 0), _nokta(rect, cephe, d, 1)
    return math.hypot(bx - ax, by - ay)


def _asiklar(W: float, D: float, zb: float, C: dict, KR: dict) -> list[dict]:
    """Aşık sıraları kırmanın dört yüzünde. Sıra aralığı liste ve kart modelinin kuralından (`asik_mesafeleri`). Saçaktaki aşığın alt
    kulağı makasın ucuyla sıfır; köşede iki yüzün aşıkları çapraz makasın üstünde açılı kesilir ve uç uca değer (Lokman, 19 Aralık 2026
    18:39:59 UTC). Mahya sırası yalnız iki uzun yüzde."""
    from motor import prefabrik_liste as PL
    LK = json.loads((KOK / "kurallar" / "liste" / "kurallar.json").read_text(encoding="utf-8"))
    LP = json.loads((KOK / "kurallar" / "liste" / "prefabrik.json").read_text(encoding="utf-8"))
    aralik = LK["asik"]["aralik_m"]["deger"] * 100
    esik = LP["kurallar"]["asik_sacak_esigi_m"]["deger"] * 100
    tan = C["egim_yuzde"] / 100
    k = math.hypot(1, tan)
    co, si = 1 / k, tan / k
    uc = C["sacak_cm"]                                   # makas ucu duvar dış yüzünden bu kadar dışarıda
    rect = (-uc, -uc, W + uc, D + uc)
    yari = (D + 2 * uc) / 2
    egik = yari * k
    kesit = SS.asik_ekseni()
    yarim = max(a for a, _ in kesit)                     # aşığın yarı tabanı (4,8 cm)
    sac = SS.parcalar()["asik"]["deger"].get("sac_mm", 0.8) / 10
    mahyadan = PL.asik_mesafeleri(egik, aralik, esik)
    # eğim boyunca makas ucundan: mahya sırası üst kulağı mahyada, saçak sırası alt kulağı makas ucunda
    sira = sorted({round(min(max(egik - m, yarim), egik - yarim), 3) for m in mahyadan})
    z_uc = zb + C["topuk_cm"]
    out = []
    for i, s in enumerate(sira):
        mahya = i == len(sira) - 1
        dort = []
        for q in _kalinlastir(kesit, sac):
            dort.append([((s + a) * co - b * si, z_uc + (s + a) * si + b * co) for a, b in q])
        for cephe in ((0, 2) if mahya else (0, 1, 2, 3)):
            M = {"v": [], "f": []}
            _supur(M, rect, cephe, dort)
            L = _cephe_boyu(rect, cephe, s * co)
            out.append({"adim": "asik", "sira": i * 4 + cephe, "sirali": True, "ad": "Aşık (omega)", "kod": None, "mat": "asik", "mesh": M,
                        "satir": [["Bu parça", f"{CEPHE[cephe]} yüz, {i + 1}. sıra · {_cm(L)} cm (eksende)"],
                                  ["Sıra", "saçakta; alt kulağı makasın ucuyla sıfır" if i == 0 else
                                   "mahyada" if mahya else f"mahyadan {_cm(egik - s)} cm (eğim boyunca)"],
                                  ["Köşe", "ucu çapraz makasın üstünde açılı kesilir; yandaki yüzün aşığına uç uca değer" if not mahya else
                                   "iki ucu kırma çizgisinde biter"],
                                  ["Kesit", EK.ASIK_YAZI], ["Kural", KR["asik"]["soz"]]]})
    return out


def _dere(W: float, D: float, zb: float, KR: dict) -> list[dict]:
    """Özel büküm dere, iki parça (kesit r05-A; Lokman kartı 19 Aralık 2026 18:36:36 UTC). Kesit kural dosyasından: noktalar parapetin
    dış yüzünden içeri (d) ve duvar üstünden yukarı (z), cm. Her cephede bir hat; köşede açılı birleşir (gösterim)."""
    DK = KR["ozel_bukum_dere"]["deger"]
    cik = DK["parapet_dis_yuzu_cm"]
    rect = (-cik, -cik, W + cik, D + cik)
    out = []
    for j, (anahtar, adim) in enumerate((("parca_1", "dere"), ("parca_2", "dere2"))):
        P = DK[anahtar]
        hat = [(d, zb + z) for d, z in P["kesit_cm"]]
        acinim = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(hat, hat[1:]))
        if abs(acinim - P["acinim_cm"]) > 0.6:
            raise ValueError(f"özel büküm dere {j + 1}. parça: kesitin açınımı {acinim:.1f} cm, kural {P['acinim_cm']} cm")
        dort = _kalinlastir(hat, DK["sac_mm"] / 10)
        for cephe in range(4):
            M = {"v": [], "f": []}
            _supur(M, rect, cephe, dort)
            out.append({"adim": adim, "sira": cephe, "sirali": True, "ad": f"Özel büküm dere · {j + 1}. parça", "kod": None, "mat": "gutter", "mesh": M,
                        "satir": [["Bu parça", f"{CEPHE[cephe]} cephe · hat {_cm(_cephe_boyu(rect, cephe, P['kesit_cm'][0][0]))} cm"],
                                  ["Kesit", P["yazi"]], ["Sac", DK["sac_yazi"]], ["Parça", DK["parca_yazi"]],
                                  ["Sıra", P["sira_yazi"]], ["Kural", KR["ozel_bukum_dere"]["soz"]]]})
    return out


def _yuzler(W: float, D: float, zb: float, C: dict):
    """Kırmanın dört yüzü kendi düzleminde: u saçak boyunca, s eğim boyunca makas ucundan (cm). `p3(c, u, s, h)` binadaki nokta; h makasın üst
    düzleminden yüzeye dik yükseklik. Kot düşey kaydırmayla bulunur (z + h / cos): komşu yüzlerin katmanları kırma çizgisinde ve mahyada tam
    buluşur (kubbedeki yol, `ek._kubbe_catisi`)."""
    from shapely.geometry import Polygon
    tan = C["egim_yuzde"] / 100
    k = math.hypot(1, tan)
    co, si = 1 / k, tan / k
    uc = C["sacak_cm"]
    x0, y0, x1, y1 = -uc, -uc, W + uc, D + uc
    yari = (D + 2 * uc) / 2
    egik = yari * k
    z_uc = zb + C["topuk_cm"]

    def p3(c: int, u: float, s: float, h: float):
        d, z = s * co, z_uc + s * si + h / co
        return ((x0 + u, y0 + d, z), (x1 - d, y0 + u, z), (x0 + u, y1 - d, z), (x0 + d, y0 + u, z))[c]

    yuz = []
    for c in range(4):
        Lc = (x1 - x0) if c in (0, 2) else (y1 - y0)
        q = [(0.0, 0.0), (Lc, 0.0), (Lc - yari, egik), (yari, egik)]
        yuz.append(Polygon(q[:3] if abs(Lc - 2 * yari) < 1e-6 else q))
    return yuz, p3, egik


def _dere_kenari(C: dict, KR: dict) -> float:
    """Derenin 1. parçasının aşıkların üstündeki 11 cm'lik kenarı: üst yüzünün makasın üst düzleminden yüzeye dik yüksekliği (cm). OSB bu
    kenarın üstüne biner (kubbede kapamanın üst şeridinin üstüne bindiği gibi)."""
    DK = KR["ozel_bukum_dere"]["deger"]
    tan = C["egim_yuzde"] / 100
    co = 1 / math.hypot(1, tan)
    kay = DK["parapet_dis_yuzu_cm"] - C["sacak_cm"]          # kesitin d'si parapetin dış yüzünden; makasın ucu bundan bu kadar içeride
    return max((z - (C["topuk_cm"] + (d - kay) * tan)) * co for d, z in DK["parca_1"]["kesit_cm"][-2:]) + DK["sac_mm"] / 20


def _ortu(W: float, D: float, zb: float, C: dict, KR: dict) -> list[dict]:
    """Çatı örtüsü: OSB + bitüm izolasyon + yaprak shingle (Lokman, 19 Aralık 2026 21:24:13 UTC: "çatı kaplamasını 63 m² nin Kubbesindeki gibi
    OSB + Ziftli Membran + Shingle yap"). Katmanlar ve ölçüler 63 m²'nin kubbesinden (`ek.KUBBE_KATMAN`, `ek.KUBBE_YAPRAK`, kural tablosu
    `kubbe_kaplamasi`, `kubbe_bitum`); OSB levhaları ana çatının dizilim kuralıyla (`osb_dizilimi`: 122 × 244 cm, uzun kenar eğim boyunca,
    komşu sütun yarım levha şaşırtmalı). Mahyada ve kırma çizgisinde kapak yoktur: kubbede de yok."""
    from shapely.geometry import Polygon, box
    K, Y_ = EK.KUBBE_KATMAN, EK.KUBBE_YAPRAK
    OD = SS.parcalar()["osb_dizilimi"]["deger"]
    EN, BOY, ALAN = OD["levha_en_cm"], OD["levha_boy_cm"], OD["en_kucuk_parca_cm2"]
    yuz, p3, egik = _yuzler(W, D, zb, C)
    h_osb = max(K["asik"] + EK.SAC, _dere_kenari(C, KR))
    h_kiv = h_osb + K["osb"]
    h_mem = h_kiv + K["membran"]
    hz, hy = h_mem + K["shingle"] / 2, h_mem + K["shingle"]
    soz = KR["cati_kaplamasi"]["soz"]

    def govde(M, P, c, ha, hb):
        r = list(P.exterior.coords)[:-1]
        EK._govde(M, [p3(c, u, s, ha) for u, s in r], [p3(c, u, s, hb) for u, s in r])

    osb, bit, shi = [], [], []
    for c, P in enumerate(yuz):
        u0, s0, u1, s1 = P.bounds
        n, sut, a0 = 0, 0, u0
        while a0 < u1 - 0.01:
            sira, b0 = 0, s0 - (BOY / 2 if sut % 2 else 0)
            while b0 < s1 - 0.01:
                Q = P.intersection(box(a0, b0, a0 + EN, b0 + BOY))
                Q = [g for g in getattr(Q, "geoms", [Q]) if g.geom_type == "Polygon" and g.area > ALAN]
                if Q:
                    sira += 1
                    M = {"v": [], "f": []}
                    for g in Q:
                        govde(M, g, c, h_osb, h_kiv)
                    tam = len(Q) == 1 and abs(Q[0].area - EN * BOY) < 1
                    osb.append({"adim": "osb", "sira": c * 100 + n, "sirali": True, "ad": "OSB 11 mm", "kod": None, "mat": "osb", "mesh": M,
                                "satir": [["Bu parça", f"{CEPHE[c]} yüz · {sut + 1}. sütun {sira}. levha · " +
                                           (f"tam levha {_cm(EN)} × {_cm(BOY)} cm" if tam else f"{_cm(EN)} × {_cm(BOY)} cm levhadan kesilir")],
                                          ["Oturma", "uzun kenarı aşıklara dik; aşıkların üstüne vidalanır"],
                                          ["Alt kenar", "saçakta derenin 11 cm'lik kenarının üstüne biner"], ["Kural", soz]]})
                    n += 1
                b0 += BOY
            a0 += EN
            sut += 1
        M = {"v": [], "f": []}
        govde(M, P, c, h_kiv, h_mem)
        bit.append({"adim": "kaplama", "sira": c, "sirali": True, "ad": "Bitüm izolasyon", "kod": None, "mat": "bitum", "surme": True, "mesh": M,
                    "satir": [["Bu parça", f"{CEPHE[c]} yüz · OSB'nin üstüne fırçayla sürülür, siyah"], ["Sıra", "OSB'den sonra, yaprak shingle'dan önce"],
                              ["Kural", soz]]})
        # Yaprak shingle: kubbedeki desen (`ek._kubbe_catisi`): altıgen yapraklar sıra sıra, her sıra yarım yaprak kaydırılır; zemin koyu
        YP, Z = {"v": [], "f": []}, {"v": [], "f": []}
        govde(Z, P, c, h_mem, hz)
        p_, e_, bo = Y_["adim"], Y_["sira"], Y_["bosluk"]
        for r in range(int(s1 // e_) + 2):
            k0 = math.floor((u0 - (p_ / 2 if r % 2 else 0)) / p_) - 1
            for k in range(k0, int((u1 - u0) // p_) + k0 + 4):
                um, sb = k * p_ + (p_ / 2 if r % 2 else 0), r * e_ - e_ * Y_["sarkma"]
                alti = Polygon([(um - p_ / 6, sb), (um + p_ / 6, sb), (um + p_ / 3, sb + e_), (um + p_ / 6, sb + 2 * e_), (um - p_ / 6, sb + 2 * e_),
                                (um - p_ / 3, sb + e_)]).buffer(-bo / 2, join_style=2)
                gor = alti.intersection(box(u0 - 1, sb, u1 + 1, sb + 2 * e_ * (1 - Y_["golge"]))).intersection(P)
                for g in getattr(gor, "geoms", [gor]):
                    if g.geom_type == "Polygon" and g.area > 1.0:
                        govde(YP, g, c, hz, hy)
        shi.append({"adim": "kaplama", "sira": 10 + c, "sirali": True, "ad": "Yaprak shingle (antrasit)", "kod": None, "mat": "shingle", "mesh": YP,
                    "zemin": Z, "zemin_mat": "golge",
                    "satir": [["Bu parça", f"{CEPHE[c]} yüz · bitüm izolasyonun üstünde"],
                              ["Desen", "altıgen yaprak; her sıra yarım yaprak kaydırılır. Yaprak ölçüsü gösterimdir (kubbedeki gibi)"],
                              ["Mahya ve kırma", "kapak çizilmedi (kubbede de yok)"], ["Kural", soz]]})
    return osb + bit + shi


def _yalitim(W: float, D: float, zb: float, K: dict, FR: dict, ic: tuple[float, float], KR: dict) -> list[dict]:
    """Çatı izolasyonu: 10 cm rulo cam yünü, makasların arasındaki gözlere (63 m² kuralı: `sahne.js` › çatı izolasyonu; şerit makas tabanından
    0,1 cm yukarıda, 10 cm kalın; makasın yan yüzünden 0,2 cm boşluk; tavan omegası yok, yün tavan panelinin gözünde). Gözler makasların planından çıkar: iç duvar
    yüzlerinin içi, ana, kısa ve çapraz makasların dışı. Köşe gözünü çapraz makas iki üçgene böler. Göz sayısı tavan paneli sayısını tutmazsa
    rehber kurulmaz."""
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    T, H0 = 10.0, 0.1
    a, b = ic                                                   # iç yüz: duvarın dış yüzünden a, boy b (vekil ev, `izo.ana`)
    hat = []
    for r in K["yerlesim"]:
        if r["grup"] not in ("tam", "kesik", "kisa", "capraz"):
            continue
        fr = FR[r["cerceve"]]
        xs = [x for p in fr["parcalar"] for x in (p["x1"], p["x2"])]
        o, u = r["o"], r["u"]
        uclar = [((o[0] + u[0] * x) / 10, (o[1] + u[1] * x) / 10) for x in (min(xs), max(xs))]
        sirt = max(p["sirt"] for p in fr["parcalar"]) / 10
        hat.append(LineString(uclar).buffer(sirt / 2 + 0.2, cap_style=2))
    G = box(a, a, W - a, a + b).difference(unary_union(hat))
    G = sorted((g for g in getattr(G, "geoms", [G]) if g.area > 100), key=lambda g: (round(g.bounds[0]), round(g.bounds[1])))
    n_panel = K["adet"]["tavan"] + K["adet"]["kose"]
    if len(G) != n_panel:
        raise ValueError(f"çatı izolasyonu: makasların arasında {len(G)} göz, tavan paneli {n_panel}")
    out = []
    for i, g in enumerate(G):
        r_ = list(g.simplify(0.01).exterior.coords)[:-1]
        M = {"v": [], "f": []}
        EK._govde(M, [(x, y, zb + H0) for x, y in r_], [(x, y, zb + H0 + T) for x, y in r_])
        x0_, y0_, x1_, y1_ = g.bounds
        tur = ("köşede, çapraz makasın yanında; yün üçgen kesilir" if len(r_) == 3 else
               "iki ana makasın arasında" if y1_ - y0_ > b - 1 else "uçta, iki kısa makasın arasında")
        out.append({"adim": "yalitim", "sira": i, "sirali": True, "ad": "Çatı izolasyonu · 10 cm rulo cam yünü", "kod": None, "mat": "izocam",
                    "mesh": M, "alan_m2": round(g.area / 1e4, 2),
                    "satir": [["Bu parça", f"{i + 1}. göz · {tur} · {_cm(round(g.area / 1e4, 2))} m²"],
                              ["Serme", "tavan panelinin gözüne serilir"],
                              ["Kural", KR["yalitim"]["soz"]]]})
    return out


def _inisler(W: float, D: float, zb: float, KR: dict) -> list[dict]:
    """Dört köşede iniş (Lokman kartı 19 Aralık 2026 21:03:01 UTC): boru dere tabanından çıkar, tavan panelinin çıkmasını geçer, köşe
    direğinin hizasında duvarın dışından iner. Boru kare kesitli çubukla gösterilir (gösterim ölçüleri kural dosyasında)."""
    G, DK = KR["inis"]["deger"]["gosterim"], KR["ozel_bukum_dere"]["deger"]
    cik = DK["parapet_dis_yuzu_cm"]
    taban = DK["parca_1"]["kesit_cm"]
    orta = cik - (taban[1][0] + taban[2][0]) / 2          # dere tabanının ortası, duvarın dış yüzünden dışarı
    zt = zb + taban[1][1]
    b = G["boru_cm"]
    out = []
    for i, (x, yon, yduvar) in enumerate(((G["kose_diregi_ekseni_cm"], -1, 0.0), (W - G["kose_diregi_ekseni_cm"], -1, 0.0),
                                          (W - G["kose_diregi_ekseni_cm"], 1, D), (G["kose_diregi_ekseni_cm"], 1, D))):
        y0, y1 = yduvar + yon * orta, yduvar + yon * G["duvardan_cm"]
        noktalar = [(x, y0, zt), (x, y0, zb - G["dirsek_ust_cm"]), (x, y1, zb - G["dirsek_alt_cm"]), (x, y1, G["alt_kot_cm"])]
        out.append({"adim": "dere", "sira": 100 + i, "sirali": True, "ad": "İniş borusu (70 mm PVC)", "kod": None, "mat": "gutter",
                    "cubuk": [[round(v, 2) for v in (*p_, *q_)] + [b, b, 1, 0, 0] for p_, q_ in zip(noktalar, noktalar[1:])],
                    "satir": [["Bu parça", f"{('sol ön', 'sağ ön', 'sağ arka', 'sol arka')[i]} köşe"],
                              ["Yer", "ağız dere tabanında; boru tavan panelinin çıkmasını geçer, köşe direğinin hizasında duvarın dışından iner"],
                              ["Gösterim", "boru ve dirsek düz çubukla çizildi"], ["Kural", KR["inis"]["soz"]]]})
    return out


def _cm(x: float) -> str:
    return f"{x:.1f}".replace(".", ",").removesuffix(",0")


def kur(d: dict, ie: dict, Hata=ValueError, L: list[dict] | None = None) -> dict:
    """Vekil beşik çatıyla kurulmuş rehber verisini (`veri.kur`) parapetli kırma çatıya çevirir. Duvar adımlarına dokunmaz."""
    K, KR = kayit(ie, Hata), kural()
    C = ie["cati"]
    FR = _cerceveler(K, Hata)
    KS = json.loads(EK.MAKAS_KAYDI.read_text(encoding="utf-8"))["kesit"]
    W, D = d["dis"][0], d["dis"][1]
    zb = d["h"] + 0.25                                    # makasın oturduğu kot: duvar üstü + omega sacı (`veri.py`: H + 0,25)
    n_oda = sum(1 for a in d["adimlar"] if "oda" in a)
    sira = [x["anahtar"] for x in KR["adim_sirasi"]["deger"]]
    S = {"alt": 1, "omega": 2 + n_oda}
    for i, a in enumerate(sira):
        S[a] = 3 + n_oda + i
    # Son adım katman adımıdır (Lokman, 20 Aralık 2026 06:22:17 UTC: "15. adım son 16. ve diğer adımları sil … bana verdiğin 3B layerli yapalım …
    # ekler misin 16. adıma"). Kapı ve pencere adımı yoktur; şablon kapıyı ve pencereyi bu adıma kurar, katmanlardan biri olur (oturumun okuması).
    S["katman"] = S["dograma"] = 3 + n_oda + len(sira)
    # Şablon bu adımların malzemesini parça olmasa da kurar (`sahne.js`: tavan); adım numarası olmalı. Parçası yoktur: tavan omegası
    # yok (Lokman, 20 Aralık 2026 05:49:27 UTC: "10 adım tavan omegaları hiç gelmesin"; liste kartı 19 Aralık 21:40:47 UTC "Düşsün, tavan panelin altı").
    S["tomega"] = S["alcipan"] = S["omega"]
    eski = d["S"]
    iz = d["izo"]["ana"]                                  # vekil evin iç yüzleri: çatı izolasyonunun gözleri bunun içinde

    # --- ek parçalar
    ek, say, boy = [], {}, {}
    for r in K["yerlesim"]:
        g = r["grup"]
        adim, ad = GRUP[g]
        fr = FR[r["cerceve"]]
        say[g] = say.get(g, 0) + 1
        boy[g] = boy.get(g, 0) + _boy(fr)
        ek.append({"adim": adim, "sira": sum(1 for e in ek if e["adim"] == adim), "sirali": True, "ad": ad, "kod": None, "mat": "truss",
                   "uretim": r["cerceve"], "cubuk": _cubuklar(fr, r, zb, KS),
                   "satir": [["Bu parça", f"{r['cerceve']} · {len(fr['parcalar'])} çubuk · {_cm(_boy(fr))} m profil"], ["Yer", YER[g]],
                             ["Profil", "C kesit: sırt 80 mm, kanat 45 mm, dudak 10 mm, sac 0,8 mm"],
                             ["Kaynak", "orijinal üretim çizimi (çelik üretim dosyası)"]]})
    ek += _asiklar(W, D, zb, C, KR)
    ek += _dere(W, D, zb, KR)
    ek += _inisler(W, D, zb, KR)
    if "yalitim" in sira:                                 # çatı izolasyonu yalnız kural dosyasının adım sırasında varsa (yeri Lokman'a soruldu, 20.12.2026)
        ek += _yalitim(W, D, zb, K, FR, (iz["bas"], iz["L"]), KR)
    if "osb" in sira:                                     # çatı örtüsü yalnız adım sırasında varsa (20.12.2026 06:22:17 UTC'den beri yok)
        ek += _ortu(W, D, zb, C, KR)
    for e in ek:
        e["adim"] = S[e["adim"]]
    n_asik = sum(1 for e in ek if e["ad"].startswith("Aşık"))
    n_izo = sum(1 for e in ek if e["adim"] == S.get("yalitim"))
    n_osb = sum(1 for e in ek if e["adim"] == S.get("osb"))

    # --- beşik çatının parçaları atılır
    d["S"], d["N"] = S, S["katman"]
    d["ek"] = ek
    d["makas"], d["kalkan"], d["sacak"], d["omega"], d["sundurma"] = [], [], [], [], []
    d["yuz"] = {}
    d["asik"] = {"yuzler": {}}
    d["dere"] = {"hatlar": [], "inisler": []}
    d["kaplama"] = {**d["kaplama"], "hadve": {}, "mahya": []}
    d["tavan"] = {"tip": "asma", "h": [], "goz": [], "acik": []}
    d["izo"] = {"ana": None, "ek": []}
    d["cati_adim"] = [S[a] for a in sira]
    # dış duvarların üstünde omega dört cephede; iç duvar omegaları aynen
    ic = [o for o in d["omega_duvar"] if o["tur"] == "ic"]
    dis = [{"tur": "sacak", "o": "h", "perp": 5, "a0": 0, "a1": W, "out": -1, "yer": "ön duvar"},
           {"tur": "sacak", "o": "h", "perp": D - 5, "a0": 0, "a1": W, "out": 1, "yer": "arka duvar"},
           {"tur": "sacak", "o": "v", "perp": 5, "a0": 10.5, "a1": D - 10.5, "out": -1, "yer": "sol duvar"},
           {"tur": "sacak", "o": "v", "perp": W - 5, "a0": 10.5, "a1": D - 10.5, "out": 1, "yer": "sağ duvar"}]
    d["omega_duvar"] = dis + ic

    # --- adımlar
    A = d["adimlar"]
    duvar = A[:2 + n_oda]
    om = copy.deepcopy(A[eski["omega"]])
    om.update(ad="Duvar omegası", t="Duvar omegası",
              p="Dört dış duvarın üstüne 100’lük omega geçirin. İç duvarların üstüne 100’lük duvar omegası geçirin. "
                "Makaslar ve tavan panelleri bu omegaların üstüne oturur.",
              rows=[["-", "Dış duvar üstü", f"4 hat · {_cm((2 * W + 2 * (D - 21)) / 100)} m"],
                    [None, "100’lük duvar omegası (iç duvar üstü)", "{omega_ic_n} parça · {omega_ic_m} m", "model"], ["-", "Sac", "1 mm"]])
    kam = copy.deepcopy(A[eski["makas"]]["kamera"])
    ust = {"t": [W / 2, 3.0, D / 2], "az": 0.62, "el": 0.95, "d": 17, "plan": True}
    yazi = {x["anahtar"]: x for x in KR["adim_sirasi"]["deger"]}
    rows = {
        "makas": [["-", "Makas (tam)", f"{say['tam']} adet · açıklık 542 cm"], ["-", "Makas (kesik)", f"{say['kesik']} adet"],
                  ["-", "Makas aralığı", "125,5 cm"], ["-", "Eğim", f"%{C['egim_yuzde']} · topuk {C['topuk_cm']} cm"]],
        "kisa": [["-", "Kısa makas", f"{say['kisa']} adet"], ["-", "Çapraz makas", f"{say['capraz']} adet"]],
        "tavanp": [["-", "Tavan paneli", f"{say['tavan']} adet"], ["-", "Tavan paneli (üçgen köşe)", f"{say['kose']} adet"],
                   ["-", "Kalınlık", "8 cm"], ["-", "Çıkma", "duvarın dış yüzünden 40 cm"]],
        "catip": [["-", "Çatı paneli (üçgen)", f"{say['cati']} adet"]],
        "parapet": [["-", "Parapet çerçevesi", f"{say['parapet']} adet"], ["-", "Karkas yüksekliği", "81 cm"],
                    ["-", "Dıştan toplam yükseklik", "90 cm"]],
        "asik": [["-", "Aşık (omega)", f"{n_asik} hat"], ["-", "Kesit", EK.ASIK_YAZI], ["-", "Sıra aralığı", "mahyadan 60 cm"]],
        "dere": [["-", "Özel büküm dere · 1. parça", KR["ozel_bukum_dere"]["deger"]["parca_1"]["adet_yazi"]], ["-", "İniş", "4 köşede"],
                 ["-", "Kesit", KR["ozel_bukum_dere"]["deger"]["parca_1"]["yazi"]], ["-", "Sac", KR["ozel_bukum_dere"]["deger"]["sac_yazi"]]],
        "yalitim": [["-", "Çatı izolasyonu", f"{n_izo} göz · {_cm(round(sum(e['alan_m2'] for e in ek if e['adim'] == S.get('yalitim')), 1))} m²"],
                    ["-", "Malzeme", "10 cm rulo cam yünü"]],
        "osb": [["-", "OSB 11 mm", f"{n_osb} levha · {_cm(SS.parcalar()['osb_dizilimi']['deger']['levha_en_cm'])} × "
                 f"{_cm(SS.parcalar()['osb_dizilimi']['deger']['levha_boy_cm'])} cm levhadan"]],
        "kaplama": [["-", "Bitüm izolasyon", "4 yüz · fırçayla sürülür"], ["-", "Yaprak shingle (antrasit)", "4 yüz"]],
        "dere2": [["-", "Özel büküm dere · 2. parça", KR["ozel_bukum_dere"]["deger"]["parca_2"]["adet_yazi"]],
                  ["-", "Kesit", KR["ozel_bukum_dere"]["deger"]["parca_2"]["yazi"]], ["-", "Sac", KR["ozel_bukum_dere"]["deger"]["sac_yazi"]]],
    }
    # Yükleme listesi (D-260): çatı satırları adımlara bağlanır. Listenin adedi üretim dosyasının adediyle tutmazsa rehber kurulmaz
    # (aynı sayıyı iki kaynak verir: D-28 madde 1).
    LS = {"makas": ("Makas (ana",), "kisa": ("Makas (kısa", "Makas (çapraz"), "tavanp": ("Tavan paneli",), "catip": ("Çatı paneli",),
          "parapet": ("Parapet çerçevesi",), "asik": ("Aşık",), "yalitim": ("Çatı şiltesi",), "dere": ("Özel büküm dere · 1.", "Metal dere inişi", "70 mm PVC dere iniş", "Açık dirsek", "Kapalı dirsek", "PVC iniş kelepçesi"), "dere2": ("Özel büküm dere · 2.",)}
    UR = {"makas": say["tam"] + say["kesik"], "kisa": say["kisa"] + say["capraz"], "tavanp": say["tavan"] + say["kose"], "catip": say["cati"],
          "parapet": say["parapet"]}
    liste_bagli = False
    for a_, onek in LS.items():
        sat = [r_ for r_ in (L or []) if r_.get("kalem", "").startswith(onek) and r_.get("adet")]
        if not sat:
            continue
        liste_bagli = True
        if a_ in UR and sum(r_["adet"] for r_ in sat) != UR[a_]:
            raise Hata(f"parapetli kırma çatı, {yazi[a_]['ad']}: yükleme listesinde {sum(r_['adet'] for r_ in sat)} adet, üretim dosyasında {UR[a_]}")
        adlar = {x.split(" · ")[0] if a_ not in ("dere", "dere2") else x for x in
                 ("Makas (tam)", "Makas (kesik)", "Kısa makas", "Çapraz makas", "Tavan paneli", "Tavan paneli (üçgen köşe)", "Çatı paneli (üçgen)",
                  "Parapet çerçevesi", "Aşık (omega)", "Özel büküm dere · 1. parça", "Özel büküm dere · 2. parça")}
        rows[a_] = [[None, f"{r_['kalem'].split(' · ana çatı')[0]} {r_['olcu']}", f"{r_['adet']} {r_.get('birim') or 'adet'}", "liste"] for r_ in sat] + \
                   [x for x in rows[a_] if x[1] not in adlar]
    d["liste_bagli"] = liste_bagli
    kamera = {"yalitim": A[eski["izo"]]["kamera"]}
    cati = [{"ad": yazi[a]["ad"], "t": yazi[a]["ad"], "p": yazi[a]["metin"],
             "kamera": copy.deepcopy(kamera.get(a) or (ust if a in ("tavanp", "catip") else kam)),
             "rows": rows[a], "drop": {"yalitim": 0.6}.get(a, 1.4)} for a in sira]
    KT = KR["katman_adimi"]["deger"]
    ka = {"ad": KT["ad"], "t": KT["ad"], "p": KT["metin"], "head": KT["baslik"], "kamera": copy.deepcopy(KT["kamera"]), "rows": [], "drop": 0}
    d["adimlar"] = duvar + [om] + cati + [ka]
    adim_no = {**S, "oda": list(range(2, 2 + n_oda))}
    d["katman"] = {"adim": S["katman"], "bolum": KT["bolum"],
                   "katmanlar": [{"ad": k["ad"], "renk": k.get("renk"), "parca": k.get("parca"),
                                  "adim": [n for a in k["adimlar"] for n in (adim_no[a] if isinstance(adim_no[a], list) else [adim_no[a]])]}
                                 for k in KT["katmanlar"]]}
    A0 = d["adimlar"][0]
    A0["p"] = (f"__PROJE__: gövde {_cm(W)} × {_cm(D)} cm, " + ", ".join(a["oda"] for a in duvar if "oda" in a) +
               f". Parapetli kırma çatı, %{C['egim_yuzde']}; çatının çelik karkası orijinal üretim dosyasından. Parapetin içinde gizli dere var. "
               "Bir parçaya dokunun, kartı açılır. Oynat’a basınca montaj {N} adımda gösterilir.")

    # --- genel bakış: çatı grubu
    g, yeni, catida = d["genel"], [], False
    for x in g:
        if isinstance(x, dict) and "grp" in x:
            catida = x["grp"] == d["metin"].get("bolum_cati", "Çatı")
            yeni.append(x)
            if catida:
                yeni += [r_ for a in sira for r_ in rows[a] if r_[0] is None or r_[1].split(" · ")[0] in
                         {"Makas (tam)", "Makas (kesik)", "Kısa makas", "Çapraz makas", "Tavan paneli", "Tavan paneli (üçgen köşe)",
                          "Çatı paneli (üçgen)", "Parapet çerçevesi", "Aşık (omega)", "Özel büküm dere", "OSB 11 mm",
                          "Bitüm izolasyon", "Yaprak shingle (antrasit)"}]
            continue
        if catida and not (isinstance(x, list) and "dübel" in x[1]):
            continue
        yeni.append(x)
    d["genel"] = yeni

    # --- kabuk
    kb = d["kabuk"]
    kb["spec"][3] = f"parapetli kırma %{C['egim_yuzde']}"
    kb["spec"][4] = "özel büküm gizli dere" if "osb" not in sira else "OSB + bitüm + yaprak shingle · gizli dere"
    kb["note"] = (f"Kaynak: İş Emri {ie.get('is_emri_no')} r{int(ie.get('revizyon', 1)):02d} → motorun planı (pano, açıklık, köşe direği, H, oda) ve kimlik "
                  "kartlı modeli (duvar kartları). Çatının çelik karkası orijinal üretim dosyasından: "
                  f"{sum(say[g_] for g_ in ('tam', 'kesik', 'kisa', 'capraz'))} makas, {say['tavan'] + say['kose']} tavan paneli, {say['cati']} üçgen çatı paneli, "
                  f"{say['parapet']} parapet çerçevesi. Adım sırası, aşık ve özel büküm dere kesiti Lokman'ın 19 Aralık 2026 onaylarından. "
                  f"Son adım ({S['katman']}) katmanlı 3B görünüştür: katmanlar açılıp kapanır, karkas çatı karkası önizlemesinin renklerindedir. "
                  "Bu rehberde çizilmeyenler: çatı örtüsü (OSB, bitüm, shingle), çatı izolasyonu, parapet kaplaması, tavan alçıpanı.")
    d["parapet"] = {"cerceve": sum(say.values()), "cubuk": sum(len(e["cubuk"]) for e in ek if "uretim" in e),
                    "profil_m": round(sum(boy.values()), 1), "adet": say, "asik_hat": n_asik}
    return d
