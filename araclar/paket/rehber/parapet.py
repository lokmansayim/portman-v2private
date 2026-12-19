"""Parapetli kırma çatı (46 m² ofis; BK-156, D-266): montaj rehberinde çatının çelik karkası, aşıkları ve özel büküm deresi.

Rehberin şablonu (`sahne.js`) beşik çatıyı kurar. Parapetli kırma çatı onun dışındadır; parçaları rehbere "ek parça" olarak gelir
(`ek.py` biçimi). Duvarlar var olan onaylı kodla kurulur: aynı İş Emri vekil bir beşik çatıyla `veri.kur`'dan geçer, sonra beşik çatının
bütün parçaları atılır ve yerlerine bu dosyanın parçaları konur. Rehber kendi geometrisini uydurmaz (D-28 madde 1):

- **Çelik karkas** (makas, tavan paneli, üçgen çatı paneli, parapet çerçevesi) orijinal üretim dosyasından (`araclar/uretim/`; Lokman,
  24 Kasım 2026 07:35:17 UTC: "Montaj Rehberlerinde bundan sonra orjinal üretim çizimleri dursun"). Her çerçevenin binadaki yeri
  `parapet_karkas.json`'da bir satırdır. Çerçeve adı ya da sayısı tutmazsa rehber kurulmaz.
- **Adım sırası, aşık ve dere** kural dosyasından (`kurallar/rehber/parapet_cati.json`): Lokman'ın 19 Aralık 2026 sözleri.
- **Aşık sıraları** liste ve kart modelinin kuralından (`motor.prefabrik_liste.asik_mesafeleri`).

Bilinmeyen parça çizilmez: parapet kaplaması, tavan omegası ve tavan, çatı izolasyonu.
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


def _kaplama(W: float, D: float, zb: float, C: dict, KR: dict) -> list[dict]:
    """Çatı kaplaması (Lokman kartı 19 Aralık 2026 21:02:42 UTC: "Olsun, dereden sonra"): her yüzde tek düz levha, aşıkların üstünde; sonra
    mahya ve dört kırma çizgisinde mahya sacı. Hadve ve levha dizilimi çizilmez (gösterim; kural dosyası `cati_kaplamasi`)."""
    G = KR["cati_kaplamasi"]["deger"]["gosterim"]
    tan = C["egim_yuzde"] / 100
    k = math.hypot(1, tan)
    co, si = 1 / k, tan / k
    uc = C["sacak_cm"]
    rect = (-uc, -uc, W + uc, D + uc)
    yari = (D + 2 * uc) / 2
    egik = yari * k
    z_uc = zb + C["topuk_cm"]
    n0 = SS.parcalar()["asik"]["deger"]["yukseklik_mm"] / 10 + G["asik_ustunden_cm"]
    n1 = n0 + G["sac_kalinlik_cm"]
    P = lambda s, n: (s * co - n * si, z_uc + s * si + n * co)
    dort = [[P(0, n0), P(egik, n0), P(egik, n1), P(0, n1)]]
    out = []
    for cephe in range(4):
        M = {"v": [], "f": []}
        _supur(M, rect, cephe, dort)
        out.append({"adim": "kaplama", "sira": cephe, "sirali": True, "ad": "Trapez sac", "kod": None, "mat": "roof", "mesh": M,
                    "satir": [["Bu parça", f"{CEPHE[cephe]} yüz · eğim boyunca {_cm(egik)} cm"], ["Sıra", "derenin 2. parçasından sonra"],
                              ["Alt kenar", "derenin 11 cm'lik kenarının üstüne biner"], ["Gösterim", "yüz tek levha çizildi; hadveler ve levha dizilimi çizilmedi"],
                              ["Kural", KR["cati_kaplamasi"]["soz"]]]})
    zt = z_uc + egik * si + (n1 + G["mahya_kalinlik_cm"] / 2) * co
    zk = z_uc + (n1 + G["mahya_kalinlik_cm"] / 2) * co
    x0, y0, x1, y1 = rect
    hatlar = [("mahya", (x0 + yari, y0 + yari, zt), (x1 - yari, y0 + yari, zt))] + [
        ("kırma çizgisi", (cx, cy, zk), (tx, y0 + yari, zt)) for cx, cy, tx in
        ((x0, y0, x0 + yari), (x1, y0, x1 - yari), (x1, y1, x1 - yari), (x0, y1, x0 + yari))]
    for i, (yer, a, b) in enumerate(hatlar):
        L = math.dist(a, b)
        out.append({"adim": "kaplama", "sira": 10 + i, "sirali": True, "ad": "Trapez sac mahyası", "kod": None, "mat": "ridge",
                    "cubuk": [[round(v, 2) for v in (*a, *b)] + [2 * G["mahya_kanat_cm"], G["mahya_kalinlik_cm"], 0, 0, 1]],
                    "satir": [["Bu parça", f"{yer} · {_cm(L)} cm"], ["Sıra", "trapez sacdan sonra; altına mahya bandı"],
                              ["Gösterim", "mahya düz şerit çizildi"]]})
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
    S["dograma"] = 3 + n_oda + len(sira)
    # Şablon bu adımların malzemesini parça olmasa da kurar (`sahne.js`: tavan); adım numarası olmalı. Parçası yoktur.
    S["tomega"] = S["alcipan"] = S["omega"]
    eski = d["S"]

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
    ek += _kaplama(W, D, zb, C, KR)
    for e in ek:
        e["adim"] = S[e["adim"]]
    n_asik = sum(1 for e in ek if e["ad"].startswith("Aşık"))

    # --- beşik çatının parçaları atılır
    d["S"], d["N"] = S, S["dograma"]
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
        "kaplama": [["-", "Trapez sac", "4 yüz"], ["-", "Trapez sac mahyası", "1 mahya + 4 kırma çizgisi"]],
        "dere2": [["-", "Özel büküm dere · 2. parça", KR["ozel_bukum_dere"]["deger"]["parca_2"]["adet_yazi"]],
                  ["-", "Kesit", KR["ozel_bukum_dere"]["deger"]["parca_2"]["yazi"]], ["-", "Sac", KR["ozel_bukum_dere"]["deger"]["sac_yazi"]]],
    }
    # Yükleme listesi (D-260): çatı satırları adımlara bağlanır. Listenin adedi üretim dosyasının adediyle tutmazsa rehber kurulmaz
    # (aynı sayıyı iki kaynak verir: D-28 madde 1).
    LS = {"makas": ("Makas (ana",), "kisa": ("Makas (kısa", "Makas (çapraz"), "tavanp": ("Tavan paneli",), "catip": ("Çatı paneli",),
          "parapet": ("Parapet çerçevesi",), "asik": ("Aşık",), "kaplama": ("Trapez sac", "Mahya bandı"), "dere": ("Özel büküm dere · 1.", "Metal dere inişi", "70 mm PVC dere iniş", "Açık dirsek", "Kapalı dirsek", "PVC iniş kelepçesi"), "dere2": ("Özel büküm dere · 2.",)}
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
                  "Parapet çerçevesi", "Aşık (omega)", "Özel büküm dere · 1. parça", "Özel büküm dere · 2. parça", "Trapez sac", "Trapez sac mahyası")}
        rows[a_] = [[None, f"{r_['kalem'].split(' · ana çatı')[0]} {r_['olcu']}", f"{r_['adet']} {r_.get('birim') or 'adet'}", "liste"] for r_ in sat] + \
                   [x for x in rows[a_] if x[1] not in adlar]
    d["liste_bagli"] = liste_bagli
    cati = [{"ad": yazi[a]["ad"], "t": yazi[a]["ad"], "p": yazi[a]["metin"], "kamera": copy.deepcopy(ust if a in ("tavanp", "catip") else kam),
             "rows": rows[a], "drop": 1.4} for a in sira]
    dg = copy.deepcopy(A[eski["dograma"]])
    dg["p"] = dg["p"].replace("Bu adımda çatı, tavan ve izolasyon gizlenir", "Bu adımda çatı gizlenir")
    d["adimlar"] = duvar + [om] + cati + [dg]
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
                          "Çatı paneli (üçgen)", "Parapet çerçevesi", "Aşık (omega)", "Özel büküm dere", "Trapez sac", "Trapez sac mahyası"}]
            continue
        if catida and not (isinstance(x, list) and "dübel" in x[1]):
            continue
        yeni.append(x)
    d["genel"] = yeni

    # --- kabuk
    kb = d["kabuk"]
    kb["spec"][3] = f"parapetli kırma %{C['egim_yuzde']}"
    kb["spec"][4] = "gizli dere · özel büküm sac"
    kb["note"] = (f"Kaynak: İş Emri {ie.get('is_emri_no')} r{int(ie.get('revizyon', 1)):02d} → motorun planı (pano, açıklık, köşe direği, H, oda) ve kimlik "
                  "kartlı modeli (duvar kartları). Çatının çelik karkası orijinal üretim dosyasından: "
                  f"{sum(say[g_] for g_ in ('tam', 'kesik', 'kisa', 'capraz'))} makas, {say['tavan'] + say['kose']} tavan paneli, {say['cati']} üçgen çatı paneli, "
                  f"{say['parapet']} parapet çerçevesi. Adım sırası, aşık ve özel büküm dere kesiti Lokman'ın 19 Aralık 2026 onaylarından. "
                  "Bu rehberde çizilmeyenler: parapet kaplaması, tavan ve çatı izolasyonu. Trapez sac her yüzde tek levha çizildi.")
    d["parapet"] = {"cerceve": sum(say.values()), "cubuk": sum(len(e["cubuk"]) for e in ek if "uretim" in e),
                    "profil_m": round(sum(boy.values()), 1), "adet": say, "asik_hat": n_asik}
    return d
