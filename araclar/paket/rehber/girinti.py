"""İE-24 · Girintili gövdenin (TK-03'ün Z gövdesi) rehber çatısı: ana çatı + paralel cumbalar (`motor/cati_serit.py`).

Şablonun (`sahne.js`, 62 m²) mahyası x yönündeki çatısı aynen kullanılır: makaslar y boyunca, saçaklar önde ve arkada, kalkanlar solda ve
sağda. Burada yalnız evin çatı verisi kurulur; kaynaklar motorunkiler, rehber kendi çatısını kurmaz (D-28):

- **Parçalar, makas yerleri, kalkanlar** çatı tanımından (`cati_serit.tanim`; çizim, liste, 3B model ve kart modeli aynı tanımı okur).
  Baş makas, 62 m²'deki gibi dış yüzü omeganın dış kanadıyla aynı hizada (duvarın dış yüzünden 3,7 cm). Cumbanın iç ucunda makas yok.
- **Yüzler, kenarlar, dere hatları** `cati_genel.cati_kur`'dan (liste üreteci ve kart modeliyle aynı). Aynı düzlemdeki ana çatı ve cumba yüzü
  tek yüzdür (içbükey çokgen: şablon şeridi yüzle kırpar). Başka bir çatının altında kalan kenar görünmez (`motor/yerlesim/serit._ortulu`):
  ana çatının kalkanı cumbanın çatısıyla aynı düzleme indiği yerde biter (62 m²'nin veranda devamı gibi, `ucKapali`).
- **Aşık ve iniş yerleri** kart modelinden (`<kod>_model.ifc`: `ASIK_n` yüz ve sıra bilgisiyle, `INIS_n`). İniş borusu saçağın altındaki
  duvarın ucunda (köşe direğinin yanında) iner.
- **Kaplama şeritleri** kitabın çok düzlemli diziliminden (`girdi_genel._dizilim`; liste ve kart modeli aynı): her yüzde ilk şeridin başı.

Mahyası y yönündeki girintili gövde henüz yok: `Desteklenmiyor`.
"""
from __future__ import annotations

import math
from collections import defaultdict

from shapely.geometry import LineString, Point, Polygon

from motor.cati_capraz import yavru_acikligi

from . import sac_sozleri as SS
from .capraz import ARA_PAY, ARA_YUZ

BAS = 3.7                   # baş makasın konumu: duvarın dış yüzünden (şablon: dış yüzü omeganın dış kanadıyla aynı hizada)
IC_UC = 0.3 + 0.8 + 4.0     # cumbanın iç ucundaki makasın (D-154) konumu, ana çatının kalkan duvarının dış yüzünden: betopanın duvardan
                            # payı + betopan 8 mm + makasın yarı sırtı (C 80). Motor'un ekseni duvar yüzü + 5; fark 1 mm, çakışma olmasın diye
ESIK = 1e-6


def _cizgi_kesisimi(p1, d1, p2, d2):
    """İki doğrunun (nokta + yön) kesişimi; paralelse ilk noktası."""
    det = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(det) < ESIK:
        return p1
    t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / det
    return (p1[0] + t * d1[0], p1[1] + t * d1[1])


def _ote(P: list, pay: list[float]) -> list:
    """Çokgenin her kenarını dışarı `pay[i]` kadar kaydır (saçak 1,3, görünen alın 0,2; şablonun yüz çokgeni gibi)."""
    n = len(P)
    alan = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n)) / 2
    ks = []
    for i in range(n):
        (ax, ay), (bx, by) = P[i], P[(i + 1) % n]
        L = math.hypot(bx - ax, by - ay)
        dx, dy = (bx - ax) / L, (by - ay) / L
        nx, ny = (dy, -dx) if alan > 0 else (-dy, dx)
        ks.append(((ax + nx * pay[i], ay + ny * pay[i]), (dx, dy)))
    return [_cizgi_kesisimi(*ks[i - 1], *ks[i]) for i in range(n)]


def _disbukey(P: list) -> bool:
    pg = Polygon(P)
    return abs(pg.convex_hull.area - pg.area) < 1.0


KALKAN_PAY = 0.3 + 0.8      # ana çatının kalkan betopanının dış yüzü, duvarın dış yüzünden (şablon: BAS_DIS + betopan 8 mm)


def _mahal_yuzleri(T: dict, masik: dict, RF: dict, yuz: dict, hadve_ar: dict, asik: dict, Desteklenmiyor, _r, kucuk, kay: dict,
                   hizada: bool = False) -> None:
    """Köşe kırmasının (mahalin tek eğimli çatısı; İE-17 PR-2, 63 m²) yüzü şablonun yüzü olarak: çatı `V<n>` (yalnız eğim ve eğik boy), yüz
    `M<n>`. Yüzün çokgeni çatı tanımındaki düzlemden (dere ve kırma hattında kırpılmış); saçakta 1,3 cm taşar, yüksek kenarı ana çatının
    kalkan betopanının dış yüzünde biter. Aşık sıraları kart modelinden (`masik`: sıra ve parça boyları), levhalar kırma köşesinden dizilir.
    Yüzün saçak kotu ana çatınınkiyle aynı olmalı (şablonun yüzü saçakta duvar üstü + 0,25 + topukta başlar). `kay`: mahal adı → x boyunca
    kayma (`ek.mahal_kaymalari`): yüz üretim makaslarıyla birlikte saçağa doğru kayar (aşık makasın üst başlığına oturur); yüksek kenarı
    yine kalkan betopanının dış yüzünde biter, aşık sıralarının saçaktan uzaklığı değişmez.

    `hizada` (BK-99, D-187; `_mahal_sacaklari`): saçak hizası esas. Yüzün düzlemi makaslarla birlikte kayık kalır (aşık üst başlığa
    oturur), saçak kenarı ise Motor'un saçak çizgisinden 1,3 cm taşar (ana çatıdaki gibi) ve saçaktaki ilk aşık sırası o çizgiye göre
    yerinde durur: sıra, kayık çizgiden `hiza` (kayma / cos) kadar yukarıdadır. `yuz[k]["hiza"]` bu paydır (aşık kartının yazısı için)."""
    for j, m in enumerate(T.get("mahal_catilari", []), 1):
        dz = next(d for d in T["duzlemler"] if d["ad"] == m["ad"])
        (ux, uy), xs = dz["yukari"], dz["sacak"].get("x")
        if uy != 0 or xs is None:
            raise Desteklenmiyor(f"{m['ad']}: rehber köşe kırmasını yalnız x boyunca eğimli (saçağı sağda ya da solda) kurar")
        if abs(dz["sacak_kotu"] - (T["duvar_ustu"] + T["topuk"])) > 0.01:
            raise Desteklenmiyor(f"{m['ad']}: saçak kotu {dz['sacak_kotu']}, ana çatınınki {T['duvar_ustu'] + T['topuk']}")
        kx = float(kay.get(m["ad"], 0.0))                               # işaretli; saçağa doğru (yukarı yönünün tersi)
        if kx * ux > 1e-9:
            raise Desteklenmiyor(f"{m['ad']}: çatının kayması ({kx}) saçağa doğru değil")
        xs0, xs = xs, xs + kx
        P = [(p[0] + kx, p[1]) for p in dz["plan"]]
        x_yuk = min(p[0] for p in P) if ux < 0 else max(p[0] for p in P)
        pay, tasma = [], 1.3 - (abs(kx) if hizada else 0.0)             # saçakta taşma: `hizada` ise Motor'un saçak çizgisinden 1,3 cm
        for a, b in zip(P, P[1:] + P[:1]):
            pay.append(tasma if abs(a[0] - xs) < ESIK and abs(b[0] - xs) < ESIK else
                       abs(kx) - KALKAN_PAY if abs(a[0] - x_yuk) < ESIK and abs(b[0] - x_yuk) < ESIK else 0.0)
        Q = _ote(P, pay)
        k, rk, ad = f"M{j}", f"V{j}", kucuk(m["ad"])
        M_ = abs(xs - x_yuk) + max(0.0, abs(kx) - KALKAN_PAY)           # saçak çizgisinden yüzün yüksek kenarına
        RF[rk] = {"L": 0, "R": _r(2 * M_), "M": _r(M_), "tan": dz["egim"]}
        lo, hi = min(p[1] for p in Q), max(p[1] for p in Q)
        hadve_ar[f"H{k}"] = (lo, hi)
        p_lo, p_hi = min(p[1] for p in P), max(p[1] for p in P)          # levhalar yüzün kendi köşesinden (taşma payı dizilime girmez)
        kirma = [h for h in T.get("hatlar", []) if h["tur"] == "kirma" and m["ad"] in h["duzlemler"]]
        bastan = bool(kirma) and max(kirma[0]["p"][1], kirma[0]["q"][1]) < (lo + hi) / 2      # kırma köşesi küçük y'de
        yuz[k] = {"ad": f"{ad} yüzü", "E": [_r(xs), 0], "d": [ux, 0], "R": rk, "poly": [[_r(x), _r(y)] for x, y in Q], "eksen": "y",
                  "hadve": f"H{k}", "_bas": p_lo if bastan else p_hi, "_son": hi if bastan else lo, "_parcalar": [ad]}
        rows = defaultdict(list)
        for _n, kt, ps in masik.get(m["ad"], []):
            rows[int(ps["Sira"])].append(kt)
        if not rows:
            raise Desteklenmiyor(f"{m['ad']}: kart modelinde bu çatının aşığı yok")
        cos = 1 / math.hypot(1, dz["egim"])
        sr, pf, uzun_sonda = [], [], []
        for _s, kts in sorted(rows.items()):
            kts = sorted(kts, key=lambda b: b[1])
            sr.append(round(abs(xs0 - (kts[0][0] + kts[0][3]) / 2) / cos, 2))       # kart modeli Motor'un saçak çizgisinden sayar
            pf.append([round(b[4] - b[1], 2) for b in kts])
            uzun_sonda.append(pf[-1][-1] > pf[-1][0] + 0.01)
        sondan = any(uzun_sonda)                                        # ilk (tam) parça büyük y ucundan başlar
        if hizada and kx:                                               # saçaktaki sıra Motor'un saçak çizgisine göre yerinde durur
            hiza = round(abs(kx) / cos, 2)
            ilk = min(range(len(sr)), key=sr.__getitem__)
            sr[ilk] = round(sr[ilk] + hiza, 2)
            yuz[k]["hiza"] = hiza
        asik[k] = {"sira": sr, "pafta": [list(reversed(q)) if sondan else q for q in pf], "bas": "max" if sondan else "min"}


SAC_BOYU = 250.0   # saçak sacının parça boyu (cm); `sahne.js` saçak sacını bu boyla böler


def _sac_parcalari(e: dict) -> list[float]:
    """Saçak hattının sac parçalarının boyları: parçalar `a0`'dan başlar, `SAC_BOYU`'yla bölünür; sonuncusu kalandır (`sahne.js` gibi)."""
    L = e["a1"] - e["a0"]
    n = math.ceil(L / SAC_BOYU - 1e-6)
    return [SAC_BOYU] * (n - 1) + [L - (n - 1) * SAC_BOYU]


def _mahal_sacaklari(T: dict, HZ: dict, hatlar: list, sacak: list, dere_hat: list, inisler: list, SC: float, kay: dict, Desteklenmiyor, _r,
                     kucuk) -> tuple[list[str], list[tuple[float, float, float]]]:
    """Köşe kırmasının (mahalin çatısı) saçağı ana çatının saçağı gibi (BK-99, D-187; Lokman, 29 Kasım 2026 09:53:09 UTC: "dere koyduğun
    her yere saçak sacı koyman gerekiyor … birebir ana çatı sacak sacı ile aynı 30 cm"; 09:56:21: "dere sürekli olmalı", "tam köşeyede iniş
    koymalısın"; 09:57:51: "bizim dere standartımız belli"). Mahalin saçağı `sacak`'a ve `dere_hat`'a kendi hattıyla girer: saçak sacı ve
    standart dere şablondan çizilir. Saçağın ucu ana çatının bir saçak hattıyla köşede buluşuyorsa iki hat köşeye kadar uzar; saçak
    sacları ve dereler köşede gönyeli birleşir (`gonye`: uç 45° kesilir, iki parça 90° birleşir; Lokman, 30 Kasım 2026 07:03 UTC) ve o
    hattın köşedeki inişi köşe kolonuna alınır (`sw`). Öteki uçta dere kapakla biter.

    Saçak hizası esas (Lokman, 30 Kasım 2026 20:20:13 UTC, kesit eskizinde tırnağın dudağın içinde olduğu yere: "bu doğru"): çatı üretim
    makaslarıyla saçağa doğru kayık olsa da (`kay`) sac ve dere ana çatıdaki yerindedir: alın Motor'un saçak çizgisinden 0,2 cm dışarıda,
    tırnak omeganın dudağının içinde. Sacın kıvrımı kayık yüzün aşığına oturur (`kay`: `sahne.js` kıvrımın kotunu ondan alır). Makasların
    saçak çizgisini geçen ucu rehberde o çizgide biter: dönen düşey düzlemler (a, b, c; a·x + b·y ≤ c kalan yan) mahalin kendi saçak
    çizgisi ve köşede buluştuğu hatların saçak çizgileridir (`ek.sacak_hizasinda_kes`). Saçak sacı 250 cm'lik parçalarla çizilir
    (`sahne.js`); komşu hattın köşeye uzaması yeni bir sac parçası doğuruyorsa ya da köşedeki sac parçası 45° kesime yetmeyecek kadar
    kısaysa rehber açık hatayla durur: santimlik ayrı parça ve ters dönen kesim çizilmez. Dönen: (mahal saçaklarının adları, düzlemler)."""
    kolonlar = [b["rect"] for b in HZ.get("baglantilar", []) if b["tur"] == "dikme"]
    adlar, duzlemler = [], []
    for j, m in enumerate(T.get("mahal_catilari", []), 1):
        dz = next(d for d in T["duzlemler"] if d["ad"] == m["ad"])
        ux, xs0 = dz["yukari"][0], dz["sacak"]["x"]                     # `_mahal_yuzleri` yalnız x boyunca eğimli mahali kurar
        kx = float(kay.get(m["ad"], 0.0))
        out = 1 if ux < 0 else -1
        duzlemler.append((float(out), 0.0, out * xs0))
        ys_ = sorted(p[1] for p in dz["plan"] if abs(p[0] - xs0) < ESIK)
        if len(ys_) < 2:
            raise Desteklenmiyor(f"{m['ad']}: çatı tanımında saçak kenarı yok")
        ad = kucuk(m["ad"])
        uc, gonye, gonyeli = {}, [], []
        for k, y in (("a0", ys_[0]), ("a1", ys_[-1])):
            h = next((h for h in hatlar if abs(h["ys"] - y) < 0.6 and min(abs(h[r] - xs0) for r in ("a0", "a1")) < 1.0), None)
            if h is None:                                               # başka çatının kenarında biter: dere kapaklı
                uc[k] = y
                continue
            hk = min(("a0", "a1"), key=lambda r: abs(h[r] - xs0))       # komşu hattın köşedeki ucu
            kose_x, kose_y = xs0 + out * 0.2, h["ys"] - h["ic"] * 0.2   # iki alnın düzlemleri
            duzlemler.append((0.0, float(-h["ic"]), -h["ic"] * h["ys"]))
            uc[k] = kose_y
            gonye.append(k)
            ks = [e for e in sacak if e["ad"] == f"{h['ad']} saçağı"]
            ds = [e for e in dere_hat if e["ad"] == h["ad"]]
            if len(ks) != 1 or len(ds) != 1:                            # saçak sacı ve dere köşeye birlikte uzar
                raise Desteklenmiyor(f"{m['ad']}: köşede buluşan {h['ad']} hattının saçağı ya da deresi bulunamadı")
            e, dh = ks[0], ds[0]
            n0, boy0 = len(_sac_parcalari(e)), e["a1"] - e["a0"]
            for r in (hk, "f0" if hk == "a0" else "f1", "t0" if hk == "a0" else "t1"):   # alın, kıvrım, saçak altı ve tırnak köşeye uzar
                e[r] = _r(kose_x)
            if len(_sac_parcalari(e)) != n0:
                raise Desteklenmiyor(f"{m['ad']}: {h['ad']} hattının saçak sacı köşeye {_r(e['a1'] - e['a0'] - boy0)} cm uzayınca ayrı bir "
                                     f"sac parçası doğuyor (hat {_r(boy0)} cm, parça {SAC_BOYU:g} cm); bu kadar kısa parça çizilmez")
            gonyeli.append((e, hk))
            e["gonye"] = sorted(set(e.get("gonye", [])) | {hk})
            dh[hk] = _r(kose_x)
            dh["gonye"] = sorted(set(dh.get("gonye", [])) | {hk})
            kol = next((r for r in kolonlar if abs((r[3] if h["ic"] < 0 else r[1]) - h["yd"]) < 0.6
                        and abs((r[2] if out > 0 else r[0]) - (xs0 - out * SC)) < 0.6), None)
            if kol is None:
                raise Desteklenmiyor(f"{m['ad']}: saçakların buluştuğu köşede kolon yok; köşedeki iniş kolona alınamıyor")
            w_uc = (min if hk == "a0" else max)(w[0 if hk == "a0" else 1] for w in h["duvar"])   # hattın altındaki duvarın köşedeki ucu
            for eski in [i for i in inisler if i["hat"] == h["ad"] and abs(i["s"] - w_uc) < 17.5]:  # yalnız o uçtaki iniş kolona alınır
                inisler.remove(eski)
            inisler.append({"hat": h["ad"], "s": _r(kose_x), "yuz": _r(h["yd"]), "duvar": "veranda kolonu (köşede)", "sw": _r((kol[0] + kol[2]) / 2)})
        if not gonye:                                                   # iniş köşe kolonundadır; köşesiz saçağın deresi inişsiz kalırdı
            raise Desteklenmiyor(f"{m['ad']}: saçağı ana çatının hiçbir saçak hattıyla köşede buluşmuyor; deresine iniş verilemiyor")
        sacak.append({"ad": f"{ad} saçağı", "o": "v", "face": _r(xs0 - out * SC), "out": out, "a0": _r(uc["a0"]), "a1": _r(uc["a1"]),
                      "f0": _r(uc["a0"]), "f1": _r(uc["a1"]), "t0": _r(uc["a0"]), "t1": _r(uc["a1"]), "R": f"V{j}",
                      **({"kay": _r(abs(kx))} if kx else {}), **({"gonye": gonye} if gonye else {})})
        dere_hat.append({"ad": ad, "yon": "y", "a0": _r(uc["a0"]), "a1": _r(uc["a1"]), "kenar": _r(xs0 + out * 0.2), "out": out,
                         **({"gonye": gonye} if gonye else {})})
        for e, k in gonyeli + [(sacak[-1], k) for k in gonye]:          # gönye saçak altını saçak derinliği kadar keser: uç parça ondan uzun olmalı
            boy = _sac_parcalari(e)[0 if k == "a0" else -1]
            if boy < SC + 5:
                raise Desteklenmiyor(f"{m['ad']}: {e['ad']} köşedeki sac parçası {_r(boy)} cm; 45° kesim için en az {_r(SC + 5)} cm gerekir")
        adlar.append(ad)
    return adlar, duzlemler


def _kalkan_duvarlari(T: dict, yuz: dict, yk, anahtar: dict, Desteklenmiyor, _r) -> list:
    """Kalkan duvarının dibinde biten yüzler (`T["kalkanlar"]`'ın `alt` yazan parçaları): Z damlalığın yeri (`_birlesimler` › `duvar`)."""
    duvar = []
    for kl in T.get("kalkanlar", []):
        if not kl.get("alt"):
            continue
        if kl.get("eksen") != "x":
            raise Desteklenmiyor(f"çatı birleşimi: {kl['ad']} y boyunca değil; rehber kalkan duvarı damlalığını yalnız x = sabit duvarda kurar")
        out = 1 if kl["ic"] == "bati" else -1
        ust = {anahtar[q_["ad"]] for q_ in T["parcalar"] for u in kl["ust"] if u.startswith(q_["ad"] + " ")}
        if len(ust) != 1:
            raise Desteklenmiyor(f"çatı birleşimi: {kl['ad']} tek bir çatının kalkanı değil ({sorted(ust)})")
        for ad in kl["alt"]:
            k = yk(ad)
            P = yuz[k]["poly"]
            ke = [(a, b) for a, b in zip(P, P[1:] + P[:1]) if abs(a[0] - kl["konum"]) < KALKAN_PAY + 0.5 and abs(b[0] - kl["konum"]) < KALKAN_PAY + 0.5
                  and abs(a[1] - b[1]) > 1]
            if len(ke) != 1:
                raise Desteklenmiyor(f"çatı birleşimi: {yuz[k]['ad']} çokgeninde {kl['ad']} duvarındaki kenar bulunamadı")
            y0, y1 = sorted((ke[0][0][1], ke[0][1][1]))
            y0, y1 = max(y0, kl["aralik"][0] - 1), min(y1, kl["aralik"][1] + 1)
            duvar.append({"ad": kl["ad"].split(" (")[0], "yuz": k, "x": _r(kl["konum"] + out * KALKAN_PAY), "out": out, "a": [_r(y0), _r(y1)],
                          "ust": next(iter(ust))})
    return duvar


def _birlesimler(T: dict, ck: dict, yuz: dict, YK: dict, anahtar: dict, Desteklenmiyor, _r, yalniz_duvar: bool = False) -> dict:
    """BK-100, D-189 (Lokman, 1 Aralık 2026 10:08:16, 10:09:20 ve 11:43–11:44 UTC): köşe kırmasının (mahalin çatısı) ana çatı ve cumbayla
    birleştiği üç yerin parçaları. Yerler çatı tanımından: `ck` çatının kırpılmamış kenarları (`cati_genel.cati_kur`: `kirma`, `vadi`),
    kalkan duvarı `T["kalkanlar"]`'ın `alt` yazan parçaları (duvarın dibinde başka bir yüz biter). Rehber kendi hattını kurmaz (D-28).

    - `kirma` (mahalin yüzü × ana çatının yüzü): kulaklı düz mahya. Hattın rehberdeki yeri iki yüzün çokgenindeki kenar; görünen boy iki
      kenarın ortak kısmı (`p` üst uç, `q` saçak ucu; plan). Uçlar komşu kenarlarda biter: üstte ana çatının kalkan saçağı (`ust`),
      altta iki saçak (`alt`); şablon mahyayı bu hatlarda düşey keser.
    - `duvar` (ana çatının kalkan duvarı): Z damlalık. `x` kalkan betopanının dış yüzü, `a` yüzün duvardaki kenarı (y), `ust` kalkanın
      çatısı (damlalık onun baş makas Z'sinin altında biter), `out` duvardan dışarı yön.
    - `vadi` (mahalin yüzü × cumbanın yüzü): iki yüze `dere` yazılır; şablon ters mahyayı çapraz cumbadaki (62 m²) koduyla çizer.
      `vadi_komsu` öteki yüzün anahtarı, `vadi_duvar` hattın bittiği kalkan duvarı ([x, dışarı yön]): şablon ters mahyayı ve kaplamayı
      vadi hattından geçen düşey düzlemde keser, iki yüzün katmanları birbirine girmez (`sahne.js › vadiKirp`).

    `yalniz_duvar` (`rehber.cati_birlesimi: "kalkan_damlaligi"`; 71 m², Lokman 8.12.2026 07:51:46 UTC: "cumba çatısı ile ana çatının
    birleştiği yerede damlalık gelmesi gerekiyor"): yalnız kalkan duvarının Z damlalığı; kırma ve vadi hatlarına dokunulmaz (evin kendi
    deresi ve vadisi olduğu gibi kalır)."""
    MK = {m["ad"]: f"M{j}" for j, m in enumerate(T.get("mahal_catilari", []), 1)}

    def yk(ad: str) -> str:
        k = YK.get(ad, MK.get(ad))
        if k not in yuz:
            raise Desteklenmiyor(f"çatı birleşimi: {ad} düzleminin rehberde yüzü yok")
        return k

    def kenar(k: str, p, q, tol: float = 2.5) -> tuple[int, list, list]:
        """Yüzün çokgeninde p → q hattına paralel ve hattan en çok `tol` cm uzaktaki kenar: (sıra, baş, son), uçlar p → q yönünde."""
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        P, en = yuz[k]["poly"], None
        for i, (a, b) in enumerate(zip(P, P[1:] + P[:1])):
            ex, ey = b[0] - a[0], b[1] - a[1]
            el = math.hypot(ex, ey)
            if el < 1 or abs(ex * uy - ey * ux) / el > 0.02:
                continue
            uzak = abs((a[0] - p[0]) * uy - (a[1] - p[1]) * ux)
            ta, tb = (a[0] - p[0]) * ux + (a[1] - p[1]) * uy, (b[0] - p[0]) * ux + (b[1] - p[1]) * uy
            if uzak > tol or min(ta, tb) > L - 1 or max(ta, tb) < 1:
                continue
            if en is None or uzak < en[0]:
                en = (uzak, i, list(a if ta <= tb else b), list(b if ta <= tb else a))
        if en is None:
            raise Desteklenmiyor(f"çatı birleşimi: {yuz[k]['ad']} çokgeninde {p} – {q} hattı yok")
        return en[1], en[2], en[3]

    def komsu(k: str, i: int, uc) -> list:
        """Çokgenin `i`. kenarının `uc` ucundaki komşu kenar (iki nokta)."""
        P = yuz[k]["poly"]
        n = len(P)
        j = i - 1 if math.hypot(P[i][0] - uc[0], P[i][1] - uc[1]) < 0.01 else i + 1
        return [list(P[j % n]), list(P[(j + 1) % n])]

    def kot(k: str, pt) -> float:
        Y = yuz[k]
        return ((pt[0] - Y["E"][0]) * Y["d"][0] + (pt[1] - Y["E"][1]) * Y["d"][1])

    MAHAL = set(MK)
    kirma, vadi = [], []
    for e in ([] if yalniz_duvar else ck["kenarlar"]):
        if e["tur"] not in ("kirma", "vadi") or len(e["duzlemler"]) != 2 or len(MAHAL & set(e["duzlemler"])) != 1:
            continue
        m_ad = next(d for d in e["duzlemler"] if d in MAHAL)
        km, ko = yk(m_ad), yk(next(d for d in e["duzlemler"] if d not in MAHAL))
        p, q = (e["p"], e["q"]) if kot(km, e["p"]) > kot(km, e["q"]) else (e["q"], e["p"])       # p üst uç
        im, m0, m1 = kenar(km, p, q)
        io, o0, o1 = kenar(ko, p, q)
        if e["tur"] == "vadi":
            for k, (a, b), oteki in ((km, (m0, m1), ko), (ko, (o0, o1), km)):
                if "dere" in yuz[k]:
                    raise Desteklenmiyor(f"çatı birleşimi: {yuz[k]['ad']} iki vadi hattına değiyor; şablon yüz başına bir ters mahya çizer")
                yuz[k]["dere"], yuz[k]["dere_yan"], yuz[k]["vadi_komsu"] = [a, b], yuz[oteki]["ad"], oteki
                yuz[k]["dere_yazi"] = f"{yuz[k]['ad']} · {yuz[oteki]['ad']} ile birleştiği vadi hattı · {{L}} cm"
            vadi.append({"yuz": [ko, km]})
            continue
        # kırma: hattın rehberdeki yeri mahalin yüzünün kenarı (yüz üretim makaslarıyla kayık; iki düzlem orada kesişir)
        L = math.hypot(m1[0] - m0[0], m1[1] - m0[1])
        ux, uy = (m1[0] - m0[0]) / L, (m1[1] - m0[1]) / L
        t = sorted((pt[0] - m0[0]) * ux + (pt[1] - m0[1]) * uy for pt in (o0, o1))
        t0, t1 = max(0.0, t[0]), min(L, t[1])
        if t1 - t0 < 10:
            raise Desteklenmiyor(f"çatı birleşimi: {yuz[km]['ad']} ile {yuz[ko]['ad']} kırma hattında ortak kenar {t1 - t0:.1f} cm")
        kirma.append({"ad": f"{yuz[ko]['ad']} ile {yuz[km]['ad']} arasındaki kırma hattı", "yuz": [ko, km],
                      "p": [_r(m0[0] + ux * t0), _r(m0[1] + uy * t0)], "q": [_r(m0[0] + ux * t1), _r(m0[1] + uy * t1)],
                      "ust": [komsu(ko, io, o0)], "alt": [komsu(ko, io, o1), komsu(km, im, m1)]})
    duvar = _kalkan_duvarlari(T, yuz, yk, anahtar, Desteklenmiyor, _r)
    duvar.sort(key=lambda d_: d_["a"][0])
    for d_ in duvar:                                # vadi hattı kalkan duvarında biter: ters mahya duvarın dış yüzünde kesilir
        if "vadi_komsu" in yuz[d_["yuz"]]:
            yuz[d_["yuz"]]["vadi_duvar"] = [d_["x"], d_["out"]]
    if not (kirma or duvar or vadi):
        raise Desteklenmiyor("`rehber.cati_birlesimi`: çatı tanımında kırma hattı, vadi hattı ya da dibinde yüz biten kalkan duvarı yok")
    return {"kirma": kirma, "duvar": duvar, "vadi": vadi}


def cati(HZ: dict, kitap: dict, IFC: dict, ASIK: dict, H: float, SC: float, TAN: float, COS: float, baslangic: dict, ls, PI: float,
         Desteklenmiyor, _r, fmt, fmtc, kucuk, ASMA: bool, atla: frozenset = frozenset(), mahal_yuz: bool = False,
         mahal_kay: dict | None = None, mahal_sacak: bool = False, birlesim: bool | str = False, destek: list | None = None,
         veranda_p: list | None = None) -> dict:
    """Rehberin çatı verisi (şablonun anahtarları: `R`, `makas`, `sacak`, `kalkan`, `yuz`, `asik`, kaplama şeridi ve mahya, `izo`, dere ve
    iniş) ve adım yazılarının sayıları. `IFC`: kart modelinin kutuları (makas alt başlığı, aşık, iniş); `ASIK`: aşıkların yüz ve sıra bilgisi.
    `mahal_yuz`: köşe kırmasının (mahalin çatısı) yüzü de şablonun yüzü olur (`_mahal_yuzleri`): aşığı, OSB'si ve kaplaması şablondan.
    `birlesim` (BK-100, D-189): köşe kırmasının ana çatı ve cumbayla birleştiği yerlerin parçaları (`_birlesimler`)."""
    from motor.genel import cati_genel
    from motor.genel.girdi_genel import _dizilim
    from motor.yerlesim.serit import _nokta, _ortulu

    T = HZ["cati_serit"]
    DUZ = bool(T.get("duz_govde"))                                     # dikdörtgen gövde, mahya x yönünde (veri.py)
    if abs(float(T["sacak"]) - SC) > 0.01:
        raise Desteklenmiyor(f"çatı tanımının saçağı {T['sacak']}, İş Emri'nin {SC}")
    for q in T["parcalar"]:
        if q["rol"] != "capraz" and abs(q["mahya"][0][1] - q["mahya"][1][1]) > ESIK:
            raise Desteklenmiyor("girintili gövdede mahya y yönünde; rehber şimdilik mahyası x yönündeki ana çatı + cumba çatısını kurar")
    # BK-116: girintili gövdenin çapraz cumbası (`cati.capraz_cumbalar`, BK-115, D-209): makasları x boyunca, mahyası y yönünde; şablonun
    # çapraz cumba parçalarıyla (`capraz.py`: makas `yon: x`, yüz `eksen: y`, vadi hattında ters mahya) çizilir
    CAPZ = {}
    for q in (q for q in T["parcalar"] if q["rol"] == "capraz"):
        if q.get("cephe") not in ("on", "arka") or abs(q["mahya"][0][0] - q["mahya"][1][0]) > ESIK:
            raise Desteklenmiyor(f"{q['ad']}: rehber çapraz cumbayı ön ya da arka cephede, mahyası y yönünde kurar")
        on_ = q["cephe"] == "on"
        dis_ = q["a"][0] if on_ else q["a"][1]
        CAPZ[q["ad"]] = {"on": on_, "ic": 1.0 if on_ else -1.0, "dis": dis_, "M": (q["b"][0] + q["b"][1]) / 2,
                         "bir": max((q["mahya"][0][1], q["mahya"][1][1]), key=lambda y: abs(y - dis_))}
    if len(CAPZ) > 1:
        raise Desteklenmiyor(f"{len(CAPZ)} çapraz cumba; rehber birini kurar")
    govde = Polygon(HZ["govde"])
    # `veranda_p` (Lokman, 8 Aralık 2026 07:37:39 UTC, 71 m²: "saçak sacının alt tarafını baş makas omegasının arka tarafında bırakacaksın"):
    # gömme verandanın üstü saçağın altında duvar sayılmaz; saçağın verandaya çıkan ucu kalkan ucu gibi (saçak altı omeganın arkasında biter)
    govde_s = govde.difference(Polygon(veranda_p)) if veranda_p else govde
    ck = ck0 = cati_genel.cati_kur(T, kitap)
    # İE-17 PR-2 köşe kırması (AP-24, 63 m²): mahalin kendi çatısı ana çatının yüzlerinden ayrı kurulur (`mahal`); ana çatının o çatıyla
    # kesiştiği kenar (dere, kırma) ana çatı için kesik kenardır
    MAHAL = {m["ad"] for m in T.get("mahal_catilari", [])}
    if MAHAL:
        ck = dict(ck, duzlemler=[dz for dz in ck["duzlemler"] if dz["ad"] not in MAHAL],
                  kenarlar=[e for e in ck["kenarlar"] if not set(e["duzlemler"]) <= MAHAL])
    adli = {dz["ad"]: dz for dz in ck["duzlemler"]}

    # ---------- parçalar ve çerçeveler (şablonun R'si: makas boyunca s = y) ----------
    anahtar, ci = {}, 0
    for q in T["parcalar"]:
        if q["rol"] == "ana":
            anahtar[q["ad"]] = "AN"
        else:
            ci += 1
            anahtar[q["ad"]] = f"C{ci}"
    PAR = {q["ad"]: q for q in T["parcalar"]}
    RF = {anahtar[q["ad"]]: {"L": _r(q["b"][0] - SC), "R": _r(q["b"][1] + SC), "M": _r((q["b"][0] + q["b"][1]) / 2), "tan": TAN}
          for q in T["parcalar"]}
    EGIM_D = math.degrees(math.atan(TAN))

    def parca_of(dz_ad: str) -> dict:
        return next(q for q in T["parcalar"] if dz_ad.startswith(q["ad"] + " "))

    def cati_yazi(q):
        (b0, b1) = q["b"]
        return f"{kucuk(q['ad'])} beşiği · eğim %{fmt(TAN * 100)} ({fmt(EGIM_D, 1)}°) · açıklık {fmtc(b1 - b0 + 2 * SC)} cm"

    # ---------- makaslar: soldan sağa ----------
    yer, ic_uclar = [], set()
    for q in T["parcalar"]:
        a0, a1 = q["a"]
        for m in q["makaslar"]:
            k = m["konum"]
            if m["rol"] == "bas":
                k = a0 + BAS if abs(k - a0) < abs(k - a1) else a1 - BAS
            elif m.get("ic_uc"):                                        # D-154: cumbanın iç ucundaki makas ana çatının kalkan betopanına dayanır
                k = a0 + IC_UC if abs(k - a0) < abs(k - a1) else a1 - IC_UC
                ic_uclar.add((_r(k), q["ad"]))
            yer.append((k, q, m["rol"], bool(m.get("ana_ustunde"))))
    yer.sort(key=lambda t: (t[1]["rol"] == "capraz", t[0]))             # çapraz cumbanın makasları (y boyunca dizili) sonda
    n_ifc = sum(1 for n in IFC if n.startswith("MAKAS"))
    n_mahal = sum(len(m.get("makaslar", [])) for m in T.get("mahal_catilari", []))
    if n_ifc != len(yer) + n_mahal:
        raise Desteklenmiyor(f"kart modelinde {n_ifc} makas, çatı tanımında {len(yer)} + mahal çatısında {n_mahal}")

    def nb(span):
        return max(2, round((span - 77.8) / 64))

    makas, MAD = [], defaultdict(list)            # MAD: parça → makas adları
    for i, (k, q, rol, ustte) in enumerate(yer):
        (b0, b1), ad = q["b"], f"MKS{i + 1:02d}"
        MAD[q["ad"]].append(ad)
        if ustte:                                   # çapraz cumbanın yavru makası (BK-116; Lokman, 6 Aralık 2026 07:43:13 UTC: "aynı kerimoğlu
            u0, u1 = yavru_acikligi(T, q, k)        # 53 m² deki gibi yap"): ana makasların üstünde, `capraz.py`'nin ara makası gibi kurulur
            d = ARA_PAY / TAN - ARA_YUZ
            if u1 - u0 < 2 * d + 20:
                raise Desteklenmiyor(f"cumbanın yavru makası ({k:g}): dereler arası {fmtc(u1 - u0)} cm, rehberin ara makası kurulamaz")
            ic = 1.0 if abs(k - q["a"][1]) < abs(k - q["a"][0]) else -1.0          # cumbanın dış ucundan içeri
            b_, s_ = u0 + d, u1 - d
            makas.append({"ad": ad, "aile": "ara", "rol": "ara", "konum": _r(k), "bas": _r(b_), "son": _r(s_), "yuz": _r(k - ic * ARA_YUZ),
                          "R": anahtar[q["ad"]], "zR": "AN", "yon": "x", "nps": 1 if s_ - b_ < 200 else 2, "cati": cati_yazi(q), "kod": "MA-04",
                          "kart_ad": None, "dereler_arasi": [_r(u0), _r(u1)],
                          "kaynak": f"yer çatı tanımından: ana çatının saçak duvarının dış yüzünden {fmtc(abs(k - q['a'][1 if ic > 0 else 0]))} cm içeride, "
                                    f"ana makasların üstünde; dereler arası {fmtc(u1 - u0)} cm; uçları derenin 10 cm üstünde biter (gösterim); "
                                    f"{ls('Cumba makası · ' + q['ad'])}"})
            continue
        mk = {"ad": ad, "aile": "ana" if q["rol"] == "ana" else "cumba", "rol": rol, "konum": _r(k), "bas": _r(b0 - SC), "son": _r(b1 + SC),
              "R": anahtar[q["ad"]], "yon": "x" if q["rol"] == "capraz" else "y", "wl": [_r(b0 + 2.7), _r(b1 - 2.7)], "NB": nb(b1 - b0 + 2 * SC),
              "T0": 38.9, "cati": cati_yazi(q)}
        if (mk["konum"], q["ad"]) in ic_uclar:
            mk["ic_uc"] = True
        if q["rol"] != "ana":
            mk.update(kod="MA-04",                     # kartı kart modelinden (İE-24; sayısı `veri.py`'de kart modeliyle denetlenir)
                      kaynak=f"yer ve açıklık çatı tanımından (çizim, liste ve 3B modelle aynı); {ls('Cumba makası · ' + q['ad'])}")
        makas.append(mk)

    def mks(q, x):
        """Parçanın x'e en yakın makasının adı."""
        return min((m for m in makas if m["R"] == anahtar[q["ad"]] and m["aile"] != "ara"), key=lambda m: abs(m["konum"] - x))["ad"]

    # ---------- saçak hatları (her saçak kenarı: saçak sacı, dere, saçak omegası) ----------
    hatlar = []
    for e in (e for e in ck["kenarlar"] if e["tur"] == "sacak"):
        dz = adli[e["duzlemler"][0]]
        dik = abs(e["p"][1] - e["q"][1]) > ESIK                         # kenar y boyunca: çapraz cumbanın saçağı (BK-116)
        if dik and (abs(e["p"][0] - e["q"][0]) > ESIK or parca_of(dz["ad"])["rol"] != "capraz"):
            raise Desteklenmiyor(f"{dz['ad']}: saçak kenarı x yönünde değil")
        ax = 1 if dik else 0                                            # hattın koştuğu eksen
        ic = 1 if dz["yukari"][1 - ax] > 0 else -1                      # içeri yön (y; dik hatta x): ön yüzde +1
        ys = e["p"][1 - ax]                                             # saçak çizgisi
        yd = ys + ic * SC                                               # duvarın dış yüzü
        r0, r1 = sorted((e["p"][ax], e["q"][ax]))
        kes = govde_s.intersection(LineString([(yd + ic * 0.5, r0), (yd + ic * 0.5, r1)] if dik else [(r0, yd + ic * 0.5), (r1, yd + ic * 0.5)]))
        duvar = sorted([round(min(p[ax] for p in s.coords), 2), round(max(p[ax] for p in s.coords), 2)]
                       for s in getattr(kes, "geoms", [kes]) if not s.is_empty and s.length > 1.0)
        if not duvar:
            raise Desteklenmiyor(f"{dz['ad']} saçağının altında duvar yok")
        w0, w1 = duvar[0][0], duvar[-1][1]
        if destek:
            # Gövde çizgisi gömme verandayı da kapsar; saçak altı (saçak sacı, tırnak) gerçek duvar panosunun ya da veranda kirişinin
            # boyuncadır, kalkanın ötesindeki saçağa uzamaz (63 m² evdeki gibi; Lokman, 7 Aralık 2026 12:18:15 ve 12:56:44 UTC).
            c_ = yd + ic * 5.0
            ar_ = [(r_[1], r_[3]) if dik else (r_[0], r_[2]) for r_ in destek
                   if ((r_[0] - 1 <= c_ <= r_[2] + 1) if dik else (r_[1] - 1 <= c_ <= r_[3] + 1))
                   and min(w1, r_[3] if dik else r_[2]) - max(w0, r_[1] if dik else r_[0]) > 1.0]
            if ar_:
                w0, w1 = max(w0, round(min(a_ for a_, _ in ar_), 2)), min(w1, round(max(b_ for _, b_ in ar_), 2))
        bos0, bos1 = r0 < w0 - 1, r1 > w1 + 1                           # saçaklı uç (duvarın dışında); öbürü başka çatının duvarında biter
        q = parca_of(dz["ad"])
        bir = [b for b in (dz.get("birlesen") or []) if not b.startswith(q["ad"] + " ")]
        ad = f"{q['ad']}{' ve ' + ', '.join(b.rsplit(' ', 1)[0] for b in bir) if bir else ''} {dz['ad'].rsplit(' ', 1)[1]}"
        hatlar.append({"ad": ad, "dz": dz["ad"], "q": q, "ic": ic, "ys": ys, "yd": yd, "duvar": duvar, "dik": dik,
                       "a0": r0 - 0.2 if bos0 else r0, "a1": r1 + 0.2 if bos1 else r1,
                       "t0": w0 - 1.1 if bos0 else r0, "t1": w1 + 1.1 if bos1 else r1})
    hatlar.sort(key=lambda h: (h["dik"], h["ic"] < 0, h["ys"]))

    sacak = [{"ad": f"{h['ad']} saçağı", "o": "v" if h["dik"] else "h", "face": _r(h["yd"]), "out": -h["ic"], "a0": _r(h["a0"]), "a1": _r(h["a1"]), "f0": _r(h["a0"]),
              "f1": _r(h["a1"]), "t0": _r(h["t0"]), "t1": _r(h["t1"]), "R": anahtar[h["q"]["ad"]]} for h in hatlar]
    dere_hat = [{"ad": h["ad"], "yon": "y" if h["dik"] else "x", "a0": h["a0"], "a1": h["a1"], "kenar": _r(h["ys"] - h["ic"] * 0.2), "out": -h["ic"]} for h in hatlar]

    # ---------- duvar üstü omegaları: baş makas omegası baş makasın boyunca saçaktan saçağa (D-32); saçak omegası kart modelinden (`veri.py`, D-39) ----------
    omega_duvar = []
    kalkan, ucu = [], []
    for k, q, rol, _ in yer:
        if rol != "bas":
            continue
        if q["rol"] == "capraz":                                        # çapraz cumbanın kalkanı dış uçtaki duvarın üstünde (`capraz.py` gibi)
            cz, (c0, c1) = CAPZ[q["ad"]], q["b"]
            p = 1 if cz["on"] else -1
            omega_duvar.append({"tur": "bas", "o": "h", "perp": _r(cz["dis"] + cz["ic"] * 5), "a0": _r(c0 - SC), "a1": _r(c1 + SC),
                                "out": -1 if cz["on"] else 1, "yer": f"{kucuk(q['ad'])} kalkan hattı ({mks(q, k)} altı)"})
            kalkan.append({"ad": f"{kucuk(q['ad'])} kalkanı ({mks(q, k)})", "r": 0 if cz["on"] else PI, "O": [0, _r(cz["dis"])],
                           "R": anahtar[q["ad"]], "p": p, "uc": {"A": _r(p * (c0 - SC)), "B": _r(p * (c1 + SC))}, "sm": _r(p * cz["M"]),
                           "duvar": {"A": _r(p * c0), "B": _r(p * c1)}, "altUc": {"A": True, "B": True}})
            continue
        a0, a1 = q["a"]
        sol = abs(k - a0) < abs(k - a1)
        w = a0 if sol else a1
        (b0, b1), M = q["b"], (q["b"][0] + q["b"][1]) / 2
        omega_duvar.append({"tur": "bas", "o": "v", "perp": _r(w + (5 if sol else -5)), "a0": _r(b0 - SC), "a1": _r(b1 + SC), "out": -1 if sol else 1,
                            "yer": f"{kucuk(q['ad'])} {'sol' if sol else 'sağ'} kalkan hattı ({mks(q, k)} altı)"})
        # kalkanın görünen alın kenarları (alın hattı saçak kadar dışarıda): görünmeyen uç başka çatının yüzüyle aynı düzlemde biter
        xa = w - SC if sol else w + SC
        gor = [e for e in ck["kenarlar"] if e["tur"] == "alin" and abs(e["p"][0] - xa) < 0.5 and abs(e["q"][0] - xa) < 0.5 and not _ortulu(ck, e)]
        uc = {"A": b0 - SC, "B": b1 + SC}
        kapali = {}
        for u, yan in (("A", lambda y: y < M - 0.5), ("B", lambda y: y > M + 0.5)):
            ys = [y for e in gor for y in (e["p"][1], e["q"][1]) if yan(y)]
            if not ys:
                raise Desteklenmiyor(f"{q['ad']} {'sol' if sol else 'sağ'} kalkanının {'ön' if u == 'A' else 'arka'} alın kenarı görünmüyor")
            uc_y = min(ys) if u == "A" else max(ys)
            if abs(uc_y - uc[u]) > 0.5:
                uc[u] = uc_y
                kapali[u] = True
        # BK-116 (sol ön köşe): kalkanın ucu çapraz cumbanın iç makasının üstüne geliyorsa kalkanın sacları (Z, C kapama, alın sacı) o makasın
        # arka yüzünde biter; makasın 8 cm'lik ucunun içinden geçmez. Uç köşe sayılmaz (`altUc` yok: dere biçimli kesim yapılmaz).
        dv, uc_makas = {"A": b0, "B": b1}, {}
        for u in ("A", "B"):
            for m_ in makas:
                if m_.get("yon") == "x" and m_.get("aile") == "cumba" and m_["bas"] - 0.5 <= xa <= m_["son"] + 0.5 \
                        and abs(m_["konum"] - uc[u]) <= 8.0 / 2 + 1.0:     # makasın sırtı 8 cm
                    uc[u] = m_["konum"] + (1 if u == "A" else -1) * (8.0 / 2 + 0.3)
                    kapali.pop(u, None)
                    uc_makas[u] = m_["konum"]
                    # cumbanın kalkanla aynı düzlemde süren saçağının sacı alın sacının aşağı bükülen kapağında başlar (makasın ucunu da örter)
                    _kp = m_["konum"] + (1 if u == "A" else -1) * (8.0 / 2 + 0.05)
                    for s_ in sacak:
                        if s_["o"] == "v" and abs(s_["face"] - w) < 0.5:
                            for k_ in ("0", "1"):
                                if abs(s_["f" + k_] - uc[u]) < 8.0:
                                    s_["a" + k_] = s_["f" + k_] = s_["t" + k_] = _r(_kp)
                    # kalkan cumba makasına kadar sürer; altındaki duvar cumbanın duvarıyla aynı düzlemde devam eder: baş makas betopanı
                    # gövdenin ucunda (saçak payı kadar geride) değil, kalkanın ucunda biter
                    if (uc[u] < b0) if u == "A" else (uc[u] > b1):
                        dv[u] = m_["konum"] - (1 if u == "A" else -1) * 8.0 / 2      # makasın öteki yüzü: betopan makasın ucunu da örter
        p = -1 if sol else 1
        KA = {"ad": f"{kucuk(q['ad'])} {'sol' if sol else 'sağ'} kalkanı ({mks(q, k)})", "r": -PI / 2 if sol else PI / 2, "O": [_r(w), 0],
              "R": anahtar[q["ad"]], "p": p, "uc": {u: _r(p * y) for u, y in uc.items()}, "sm": _r(p * M), "duvar": {"A": _r(p * dv["A"]), "B": _r(p * dv["B"])},
              **({"govde": {"A": _r(p * b0), "B": _r(p * b1)}} if (dv["A"], dv["B"]) != (b0, b1) else {}),
              "altUc": {"A": "A" not in kapali, "B": "B" not in kapali}}
        if uc_makas:      # uç cumbanın iç makasında: alın sacının saçak altı makasın arka yüzünde aşağı bükülür (85 m² ön sol köşesindeki kapak)
            KA["ucMakas"] = {u: _r(p * k_) for u, k_ in uc_makas.items()}
        if kapali:
            KA["ucKapali"] = kapali
            ucu.append((q, sol, kapali))
        kalkan.append(KA)

    # ---------- yüzler (kaplama ve aşık) ----------
    kenar_tur = []
    for e in ck["kenarlar"]:
        kenar_tur.append((e, e["tur"] == "alin" and not _ortulu(ck, e)))

    def pay(a, b):
        for e, gorunur in kenar_tur:
            if {tuple(round(v, 2) for v in e["p"]), tuple(round(v, 2) for v in e["q"])} == {tuple(round(v, 2) for v in a), tuple(round(v, 2) for v in b)}:
                return 1.3 if e["tur"] == "sacak" else 0.2 if gorunur else 0.0
        return 0.0
    ilk = {}                                                            # yüz → dizilimin ilk şeridinin başı (x)
    d = _dizilim(ck, kitap, "sandvic_panel")
    for pn in d["paneller"]:
        for dd in pn["dikdortgenler"]:
            for pc in dd["parcalar"]:
                ilk.setdefault(pc.yuz, _nokta(adli[pc.yuz], pc.u0, 0)[0])
    yuz, hadve_ar, YK = {}, {}, {}
    YKS = {}                                                            # BK-116: düzlem → [(yüz, x aralığı)]; bölünen ve çapraz yüzlerin aşıkları

    def vadi_hatti(dz_ad: str, cz: dict) -> list:
        """Düzlemin çapraz cumbayla birleştiği vadi hattı: [saçak ucu, derelerin birleştiği yer] (`capraz.py` › `dere_`)."""
        vs = [e for e in ck["kenarlar"] if e["tur"] == "vadi" and dz_ad in e["duzlemler"]]
        if len(vs) != 1:
            raise Desteklenmiyor(f"{dz_ad}: çapraz cumbayla {len(vs)} vadi hattı; bir beklenir")
        return [list(p_) for p_ in sorted((vs[0]["p"], vs[0]["q"]), key=lambda t: abs(t[1] - cz["bir"]), reverse=True)]

    for i, dz in enumerate(ck["duzlemler"]):
        P = [tuple(p) for p in dz["plan"]]
        q = parca_of(dz["ad"])
        k = f"Y{i + 1}"
        YK[dz["ad"]] = k
        if q["rol"] == "capraz":                                        # çapraz cumbanın yüzü: şeritler y boyunca, dış uçtaki kalkandan
            cz, (c0, c1), sol_ = CAPZ[q["ad"]], q["b"], dz["yukari"][0] > 0
            Q = _ote(P, [pay(P[j], P[(j + 1) % len(P)]) for j in range(len(P))])
            hadve_ar[f"H{k}"] = (min(p[1] for p in Q), max(p[1] for p in Q))
            yan_ = "sol" if sol_ else "sağ"
            yuz[k] = {"ad": f"{q['ad']} {yan_} yüzü", "E": [_r(c0 - SC if sol_ else c1 + SC), 0], "d": [1 if sol_ else -1, 0], "R": anahtar[q["ad"]],
                      "poly": [[_r(x), _r(y)] for x, y in Q], "eksen": "y", "hadve": f"H{k}", "_bas": cz["dis"] - cz["ic"] * (SC + 0.2),
                      "_son": cz["bir"], "_parcalar": [q["ad"]],
                      "_alin": sorted({round(Q[j][1], 2) for j in range(len(P)) if abs(P[j][1] - P[(j + 1) % len(P)][1]) < 0.01
                                       and pay(P[j], P[(j + 1) % len(P)]) == 0.2}),
                      "dere": vadi_hatti(dz["ad"], cz), "dere_yan": yan_}
            YKS[dz["ad"]] = [(k, None)]
            continue
        vq = [c for c in T["parcalar"] if c["rol"] == "capraz" and any(e["tur"] == "vadi" and dz["ad"] in e["duzlemler"] and
                                                                         any(d_.startswith(c["ad"] + " ") for d_ in e["duzlemler"]) for e in ck["kenarlar"])]
        if vq:                                                          # çapraz cumbanın oturduğu yüz: vadilerin birleştiği yerden ikiye
            cz, pg = CAPZ[vq[0]["ad"]], Polygon(P)                      # (her parça dışbükey, tek vadi hattı; `capraz.py` › MFL, MFR)
            bx = pg.bounds
            vs = [e for e in ck["kenarlar"] if e["tur"] == "vadi" and dz["ad"] in e["duzlemler"]]
            if len(vs) != 2:
                raise Desteklenmiyor(f"{dz['ad']}: çapraz cumbayla {len(vs)} vadi hattı; iki beklenir")
            h = next(h for h in hatlar if h["dz"] == dz["ad"])
            Qd = _ote(P, [pay(P[j], P[(j + 1) % len(P)]) for j in range(len(P))])
            bas_x = ilk.get(dz["ad"], bx[0])                            # dizilim yüzün hangi ucundan: o uçtaki kalkan kenarından (iki parçada
            bas_x = (min if abs(bas_x - bx[0]) < abs(bas_x - bx[2]) else max)(p_[0] for p_ in Qd)   # aynı çizgiler; `capraz.py` gibi)
            YKS[dz["ad"]] = []
            for ek_, yan_, kutu_, xs in (("a", "solu", (bx[0] - 1, bx[1] - 1, cz["M"], bx[3] + 1), (-1e9, cz["M"])),
                                         ("b", "sağı", (cz["M"], bx[1] - 1, bx[2] + 1, bx[3] + 1), (cz["M"], 1e9))):
                from shapely.geometry import box
                pp = pg.intersection(box(*kutu_))
                Q0 = [tuple(round(v, 4) for v in c) for c in pp.exterior.coords[:-1]]
                Q0 = [t for i_, t in enumerate(Q0) if math.hypot(t[0] - Q0[i_ - 1][0], t[1] - Q0[i_ - 1][1]) > 0.01]
                Q = _ote(Q0, [pay(Q0[j], Q0[(j + 1) % len(Q0)]) for j in range(len(Q0))])
                kk = k + ek_
                lo, hi = min(p[0] for p in Q), max(p[0] for p in Q)
                hadve_ar[f"H{kk}"] = (lo, hi)
                ve = next(e for e in vs if (min(e["p"][0], e["q"][0]) < cz["M"] - 0.5) == (ek_ == "a"))
                yuz[kk] = {"ad": f"{h['ad']} yüzü ({vq[0]['ad']} {yan_})", "E": [0, _r(h["ys"])], "d": [0, h["ic"]], "R": anahtar[q["ad"]],
                           "poly": [[_r(x), _r(y)] for x, y in Q], "eksen": "x", "hadve": f"H{kk}", "_bas": bas_x,
                           "_son": hi if abs(bas_x - bx[0]) < abs(bas_x - bx[2]) else lo, "_parcalar": [q["ad"]],
                           "_alin": sorted({round(Q0[j][0], 2) for j in range(len(Q0)) if abs(Q0[j][0] - Q0[(j + 1) % len(Q0)][0]) < 0.01
                                            and pay(Q0[j], Q0[(j + 1) % len(Q0)]) == 0.2}),
                           "dere": [list(p_) for p_ in sorted((ve["p"], ve["q"]), key=lambda t: abs(t[1] - cz["bir"]), reverse=True)],
                           "dere_yan": "sol" if ek_ == "a" else "sağ"}
                YKS[dz["ad"]].append((kk, xs))
            YK[dz["ad"]] = k + "a"
            continue
        Q = _ote(P, [pay(P[j], P[(j + 1) % len(P)]) for j in range(len(P))])
        lo, hi = min(p[0] for p in Q), max(p[0] for p in Q)
        hadve_ar[f"H{k}"] = (lo, hi)
        h = next((h for h in hatlar if h["dz"] == dz["ad"]), None)
        if h is None:                                                   # köşe kırması: yüzün alt kenarı mahalin çatısıyla derede biter
            ic = 1 if dz["yukari"][1] > 0 else -1                       # (saçağı yok); yerel çerçeve beşiğin saçak çizgisinden
            h = {"ad": f"{q['ad']} {dz['ad'].rsplit(' ', 1)[1]}", "ic": ic, "ys": q["b"][0] - SC if ic > 0 else q["b"][1] + SC}
        bas_x = ilk.get(dz["ad"], lo)
        son_x = hi if abs(bas_x - lo) < abs(bas_x - hi) else lo
        yuz[k] = {"ad": f"{h['ad']} yüzü", "E": [0, _r(h["ys"])], "d": [0, h["ic"]], "R": anahtar[q["ad"]], "poly": [[_r(x), _r(y)] for x, y in Q],
                  "eksen": "x", "hadve": f"H{k}", "_bas": bas_x, "_son": son_x, "_parcalar": [q["ad"]] + [b.rsplit(" ", 1)[0] for b in (dz.get("birlesen") or [])
                                                                                                  if not b.startswith(q["ad"] + " ")],
                  # yüzün alın sacı takılan kalkan kenarları (x; dizilim eksenine dik, görünen alın): son levhadan çıkan parça için (BK-109)
                  "_alin": sorted({round(P[j][0], 2) for j in range(len(P)) if abs(P[j][0] - P[(j + 1) % len(P)][0]) < 0.01
                                   and pay(P[j], P[(j + 1) % len(P)]) == 0.2})}
        if not _disbukey(Q):
            yuz[k]["icbukey"] = True

    # ---------- aşıklar (kart modelinden: yüz ve sıra) ----------
    sira, masik = defaultdict(list), defaultdict(list)
    sira_c = defaultdict(lambda: defaultdict(list))                     # BK-116: yüz → sıra → [(a, b, merkez, gerçek boy, bölünen uç)]
    for n, kt in IFC.items():
        if n.startswith("ASIK"):
            ps = ASIK.get(n) or {}
            if ps.get("Cati") is None and DUZ:                          # dikdörtgen gövdenin beşiği: kart modeli aşığa çatı adı yazmaz;
                orta = Point((kt[0] + kt[3]) / 2, (kt[1] + kt[4]) / 2)   # yüz aşığın planda içinde durduğu yüz, sıra saçaktan uzaklığı
                yk = [k for k, Y in yuz.items() if Polygon(Y["poly"]).contains(orta)]
                if len(yk) != 1:
                    raise Desteklenmiyor(f"kart modelinin aşığı {n} çatının yüzlerinden birinde değil")
                sira[(yk[0], round(abs((kt[1] + kt[4]) / 2 - yuz[yk[0]]["E"][1]), 1))].append(kt)
                continue
            if ps.get("Cati") in MAHAL:                                 # mahalin çatısının aşıkları (`mahal`)
                masik[ps["Cati"]].append((n, kt, ps))
                continue
            if ps.get("Cati") not in YK:
                raise Desteklenmiyor(f"kart modelinin aşığı {n} çatının yüzlerinden birinde değil ({ps.get('Cati')})")
            if ps["Cati"] in YKS:                                       # BK-116: çapraz cumbanın yüzü (sıra y boyunca) ve bölünen yüz
                x0_, y0_, _z0, x1_, y1_, _z1 = kt                       # (parça bölme çizgisinde kırpılır; `capraz.py` gibi)
                for kk, xs in YKS[ps["Cati"]]:
                    if xs is None:
                        sira_c[kk][int(ps["Sira"])].append((y0_, y1_, (x0_ + x1_) / 2, y1_ - y0_, None))
                        continue
                    a_, b_ = max(x0_, xs[0]), min(x1_, xs[1])
                    if b_ - a_ > 0.5:
                        uc_ = "min" if a_ > x0_ + 0.5 else "max" if b_ < x1_ - 0.5 else None
                        sira_c[kk][int(ps["Sira"])].append((a_, b_, (y0_ + y1_) / 2, x1_ - x0_, uc_))
                continue
            sira[(YK[ps["Cati"]], int(ps["Sira"]))].append(kt)
    sondan = baslangic.get("x") == "max"
    asik = {}
    for k, Y in yuz.items():
        rows = sorted((s, kts) for (kk, s), kts in sira.items() if kk == k)
        sr, pf = [], []
        for _s, kts in rows:
            yc = (kts[0][1] + kts[0][4]) / 2
            sr.append(round(abs(yc - Y["E"][1]) / COS, 2))
            ps = sorted(kts, key=lambda b: b[0], reverse=sondan)
            pf.append([round(b[3] - b[0], 2) for b in ps])
        artan = (Y["d"][1] > 0) != sondan                               # yerel t x ile artıyor (ön yüz) ve dizilim küçük x'ten
        asik[k] = {"sira": sr, "pafta": pf, "bas": "min" if artan else "max"}
    for k, rows_ in sira_c.items():                                     # BK-116 (`capraz.py` › aşıklar ile aynı kural)
        Y = yuz[k]
        dx_, dy_ = Y["d"]
        ax = 1 if Y["eksen"] == "y" else 0                              # sıranın koştuğu eksen
        bolunen = {t[4] for ps_ in rows_.values() for t in ps_} - {None}
        if len(bolunen) > 1:
            raise Desteklenmiyor(f"{Y['ad']}: aşık sırası bölme çizgisinde iki uçtan kesik")
        sondan_ = (bolunen.pop() == "min") if bolunen else baslangic.get("y" if ax else "x", "min") == "max"
        artan = (dy_ if ax == 0 else -dx_) > 0
        sr, pf = [], []
        for _s, ps_ in sorted(rows_.items()):
            sr.append(round(abs(ps_[0][2] - Y["E"][1 - ax]) / COS, 2))
            pf.append([round(L_, 2) for _a, _b, _c, L_, _u in sorted(ps_, key=lambda t: t[0], reverse=sondan_)])
        asik[k] = {"sira": sr, "pafta": pf, "bas": ("max" if sondan_ else "min") if artan else ("min" if sondan_ else "max")}

    if mahal_yuz:
        _mahal_yuzleri(T, masik, RF, yuz, hadve_ar, asik, Desteklenmiyor, _r, kucuk, mahal_kay or {}, hizada=mahal_sacak)

    # ---------- mahya ----------
    mahya = []
    for e in (e for e in ck["kenarlar"] if e["tur"] == "mahya"):
        if abs(e["p"][0] - e["q"][0]) < ESIK and CAPZ:                  # çapraz cumbanın mahyası (y boyunca); aşağıda
            continue
        y = e["p"][1]
        x0, x1 = sorted((e["p"][0], e["q"][0]))
        q = next(q for q in T["parcalar"] if abs(q["mahya"][0][1] - y) < 0.5 and min(x1, q["a"][1] + SC) - max(x0, q["a"][0] - SC) > 1)
        mahya.append({"R": anahtar[q["ad"]], "topR": anahtar[q["ad"]], "r": PI / 2, "O": [0, 0], "s0": _r(y), "z": [_r(x0 - 0.2), _r(x1 + 0.2)],
                      "ad": f"{kucuk(q['ad'])} mahyası"})
    mahya.sort(key=lambda m: m["z"][0])
    for ad_, cz in CAPZ.items():
        z_ = sorted((cz["dis"] - cz["ic"] * (SC + 0.2), cz["bir"]))
        mahya.append({"R": anahtar[ad_], "topR": anahtar[ad_], "r": PI, "O": [_r(cz["M"]), 0], "s0": 0, "z": [_r(z_[0]), _r(z_[1])],
                      "ad": f"{kucuk(ad_)} mahyası"})

    # ---------- izolasyon: her makas aralığına bir şerit, ön duvardan arka duvara ----------
    ana = next(q for q in T["parcalar"] if q["rol"] == "ana")
    serme = f"çatı kapanmadan önce, aşıkların arasından; rulo ön duvardan arka duvara açılır, {'asma ' if ASMA else 'ters '}tavanın üstüne serilir"
    izo = {"ana": {"yon": "y", "bas": _r(ana["b"][0] + 10), "L": _r(ana["b"][1] - ana["b"][0] - 20), "ad": "Çatı izolasyonu · 10 cm rulo cam yünü",
                   "serme": serme}, "ek": []}
    for q in (q for q in T["parcalar"] if q["rol"] == "capraz"):       # çapraz cumbanın çıkıntısının tavanı: cumba makaslarının arasında
        cz, (c0, c1) = CAPZ[q["ad"]], q["b"]                             # (`capraz.py` › çıkıntılı cumba, BK-106)
        ic_d = ana["b"][0] if cz["on"] else ana["b"][1]                 # ana çatının cumba tarafındaki duvarı
        cm = sorted((m["konum"], m["ad"]) for m in makas if m["R"] == anahtar[q["ad"]] and m["aile"] != "ara" and (m["konum"] - ic_d) * cz["ic"] < 0)
        uclar = sorted(cm + [(ic_d, None)])
        for (u, ua), (v, va) in zip(uclar, uclar[1:]):
            y0_, y1_ = (u + 4.2 if ua else u + 1), (v - 4.2 if va else v - 1)
            if y1_ - y0_ < 1:
                continue
            arasi = f"{ua}–{va} arası" if ua and va else f"{ua or va} ile ana çatının duvarı arası"
            izo["ek"].append({"yon": "x", "x": _r(c0 + 10), "y0": _r(y0_), "y1": _r(y1_), "L": _r(c1 - c0 - 20),
                              "ad": f"Çatı izolasyonu · 10 cm rulo cam yünü ({kucuk(q['ad'])})", "bu": f"{kucuk(q['ad'])} · {arasi} · {{w}} × {{L}} cm",
                              "serme": serme.replace("ön duvardan arka duvara", "sol duvardan sağ duvara")})
    for q in (q for q in T["parcalar"] if q["rol"] not in ("ana", "capraz")):
        a0, a1 = q["a"]
        ic_uc = a1 if a1 < ana["a"][0] + 0.5 else a0                   # cumbanın iç ucu ana çatıya (ya da iç komşu cumbaya) bakan uç
        ks = sorted((m["konum"], m["ad"]) for m in makas if m["R"] == anahtar[q["ad"]])
        uclar = sorted(ks + [(ic_uc, None)])
        for (u, ua), (v, va) in zip(uclar, uclar[1:]):
            x0, x1 = (u + 4.2 if ua else u + 1), (v - 4.2 if va else v - 1)
            if x1 - x0 < 1:                                             # iç uç makası (D-154) kalkan duvarına dayalı: arada şerit yok
                continue
            arasi = f"{ua}–{va} arası" if ua and va else f"{ua or va} ile ana çatının duvarı arası"
            izo["ek"].append({"yon": "y", "y": _r(q["b"][0] + 10), "x0": _r(x0), "x1": _r(x1), "L": _r(q["b"][1] - q["b"][0] - 20),
                              "ad": f"Çatı izolasyonu · 10 cm rulo cam yünü ({kucuk(q['ad'])})", "bu": f"{kucuk(q['ad'])} · {arasi} · {{w}} × {{L}} cm",
                              "serme": serme})

    # ---------- inişler (kart modelinden): saçağın altındaki duvarın ucunda iner ----------
    inisler = []
    for n, kt in sorted(IFC.items()):
        if not n.startswith("INIS") or n in atla:                       # atla: mahalin çatısının inişleri (`ek.mahal`)
            continue
        xc, yc = (kt[0] + kt[3]) / 2, (kt[1] + kt[4]) / 2
        if CAPZ:                                                        # BK-116: dik hat da var; inişin hattı kart modelinin yazdığı düzlemin hattı
            aday = [h for h in hatlar if h["dz"] == (ASIK.get(n) or {}).get("Cati")] or hatlar
            h = min(aday, key=lambda h: abs((xc if h["dik"] else yc) - h["ys"]) +
                    (0 if h["a0"] - 10 <= (yc if h["dik"] else xc) <= h["a1"] + 10 else 1e4))
            xc = yc if h["dik"] else xc                                 # inişin hat boyunca yeri
        else:
            h = min(hatlar, key=lambda h: abs(yc - h["ys"]) + (0 if h["a0"] - 10 <= xc <= h["a1"] + 10 else 1e4))
        w0, w1 = min(h["duvar"], key=lambda w: 0 if w[0] <= xc <= w[1] else min(abs(xc - w[0]), abs(xc - w[1])))
        s = min(max(xc, w0 + 17), w1 - 17)
        inisler.append({"hat": h["ad"], "s": _r(s), "yuz": _r(h["yd"]), "duvar": f"{h['ad']} saçağının altındaki duvar", "dis": 1 if h["dik"] else 0,
                        "kose": bool(abs(s - xc) > 0.5 or s < w0 + 17.5 or s > w1 - 17.5)})
        # Köşeye yakın iniş köşe direğinin hizasında iner (BK-109; Lokman, 2 Aralık 2026 17:29:22 UTC: "köşeye yakın dereleri her zaman
        # köşe direği hizasında indir bu kuraldır bir daha bozulmasın"): boru evin köşesinde, ağzı borunun hizasında (53 m² evin onaylı yeri)
        yar = min(kt[3] - kt[0], kt[4] - kt[1]) / 2
        kose_ = w0 + yar if s - w0 <= SS.kose_yakin() else w1 - yar if w1 - s <= SS.kose_yakin() else None
        if kose_ is not None:
            inisler[-1].update({"s": _r(kose_), "boru": _r(kose_), "agiz": _r(kose_), "direk": True,
                                "duvar": f"evin köşesi ({h['ad']} saçağının altındaki duvarın ucu)"})

    if CAPZ:
        # BK-116 (Lokman, 6 Aralık 2026 10:28:29 UTC: "binanın solunda cumba da gereksiz bir iniş var"): çapraz cumbanın kısa yan saçağında
        # tek iniş kalır: evin köşesindeki (ana çatının saçaklarından en uzak olan); ana çatıya dayanan uçtaki iniş çizilmez.
        _orta = sum(h_["ys"] for h_ in hatlar if not h_["dik"]) / max(1, sum(1 for h_ in hatlar if not h_["dik"]))
        for h_ in [h_ for h_ in hatlar if h_["dik"]]:
            _ih = [i_ for i_ in inisler if i_["hat"] == h_["ad"]]
            if len(_ih) > 1:
                _kal = max(_ih, key=lambda i_: abs(i_["s"] - _orta))
                inisler = [i_ for i_ in inisler if i_["hat"] != h_["ad"] or i_ is _kal]
    if birlesim is True and not mahal_yuz:
        raise Desteklenmiyor("`rehber.cati_birlesimi` yalnız köşe kırmasının yüzü şablondan kurulan evde yazılır")
    bir = _birlesimler(T, ck0, yuz, YK, anahtar, Desteklenmiyor, _r, yalniz_duvar=birlesim == "kalkan") if birlesim else None
    # BK-116 (Lokman, 8.12.2026 08:17:12 UTC: "cumba çatısını ana çatının birleştiği yere yine damlalık koyman gerekiyor"): çapraz cumbalı
    # girintili gövdede de kalkan duvarının dibinde biten yüz Z damlalık alır (yer çatı tanımından; kırma ve vadi parçası yok)
    kd = [] if bir or not CAPZ else _kalkan_duvarlari(T, yuz, lambda ad: YK[ad], anahtar, Desteklenmiyor, _r)
    mahal_hat, mahal_duz = (_mahal_sacaklari(T, HZ, hatlar, sacak, dere_hat, inisler, SC, mahal_kay or {}, Desteklenmiyor, _r, kucuk)
                            if mahal_sacak else ([], []))

    # ---------- adım yazıları için ----------
    tepe = (ana["b"][1] - ana["b"][0]) / 2 * TAN + SC * TAN
    aralik = sorted({round(b["konum"] - a["konum"], 1) for a, b in zip(makas, makas[1:]) if a["R"] == b["R"]})
    return {"RF": RF, "makas": makas, "MAD": dict(MAD), "omega_duvar": omega_duvar, "sacak": sacak, "kalkan": kalkan, "yuz": yuz,
            "hadve_ar": hadve_ar, "asik": asik, "mahya": mahya, "izo": izo, "dere_hat": dere_hat, "inisler": inisler, "tepe": tepe,
            "aralik": aralik, "ucu": ucu, "hatlar": [h["ad"] for h in hatlar], "parcalar": T["parcalar"], "anahtar": anahtar,
            "mahal_hatlari": mahal_hat, "mahal_sacak_duzlemleri": mahal_duz, **({"birlesim": bir} if bir else {}),
            "sacak_hatlari": [{"ad": h["ad"], "perp": _r(h["yd"] + h["ic"] * 5), "a0": _r(h["a0"]), "a1": _r(h["a1"]),
                               **({"dik": True} if h["dik"] else {})} for h in hatlar],
            **({"capraz": CAPZ} if CAPZ else {}), **({"kalkan_duvar": kd} if kd else {})}
