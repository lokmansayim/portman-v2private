"""İE-15 K6 · Beşik + çıkıntısız çapraz cumbanın rehber çatısı (TK-04; AP-06, AP-13, AP-16 aynı kod yolu): `motor/cati_capraz.py`.

Şablonun (`sahne.js`, 62 m²) beşik + cumba çatısı aynen kullanılır: ana çatının makasları y boyunca (mahya x yönünde), cumbanın makasları
x boyunca; cumbanın ana çatının üstündeki makası 62 m²'deki "ara makas" (alt başlığı ana makasların üst başlığında, üstü cumba eğiminde);
ana çatının ön yüzü derelerde kırpılır (62 m²'nin MFL/MFR yüzleri), dere hatlarına ters mahya. Burada yalnız evin çatı verisi kurulur;
kaynaklar motorunkiler, rehber kendi çatısını kurmaz (D-28):

- **Parçalar, makas yerleri, kalkanlar** çatı tanımından (`cati_capraz.tanim`; liste, 3B model ve kart modeli aynı tanımı okur). Baş
  makas, 62 m²'deki gibi dış yüzü omeganın dış kanadıyla aynı hizada (duvarın dış yüzünden 3,7 cm). Cumbanın ana çatının üstündeki
  makası (yavru makas) çatı tanımının yerinde; uçları derelerde sıfır yüksekliğe indiği için şablonun ara makası gibi derenin 10 cm
  üstünde biter (gösterim, 62 m²'deki gibi).
- **Yüzler, kenarlar, dere hatları** `cati_genel.cati_kur`'dan (liste üreteci ve kart modeliyle aynı); ana çatının cumbalı yüzü derelerin
  birleştiği yerden ikiye bölünür (her parça dışbükey, tek dere hattı: şablonun aşık sırası ve ters mahyası tek aralık okur).
- **Aşık ve iniş yerleri** kart modelinden (`<kod>_model.ifc`: `ASIK_n` yüz ve sıra bilgisiyle, `INIS_n`). İniş borusu saçağın altındaki
  duvarın ucunda ya da veranda kolonunda iner (altında duvar olmayan saçakta en yakın duvarın köşesine döner).
- **Kaplama şeritleri** kart modelinin dizilimiyle (liste gibi parça parça, `serit.kaplama_capraz`): ana çatıda kalkan kenarından
  dizilimin başladığı uçtan, cumbada dış uçtaki kalkandan.

Cumba ön ya da arka cephede (makasları x boyunca) ve ana çatının mahyası x yönünde değilse `Desteklenmiyor`.
"""
from __future__ import annotations

import math
from collections import defaultdict

from shapely.geometry import LineString, Polygon, box

from . import sac_sozleri as SS

BAS = 3.7                   # baş makasın konumu: duvarın dış yüzünden (şablon: dış yüzü omeganın dış kanadıyla aynı hizada)
ARA_PAY = 10.0              # ara makasın ucu: cumbanın üst başlığı ana makasın üst başlığından bu kadar yüksekte (62 m²: ≈ 10 cm)
ARA_YUZ = 4.0               # ara makasın alt başlığı ana yüzün alçak kenarında (62 m²: konumdan 4 cm saçağa doğru)
ESIK = 1e-6
INIS_PERVAZ_PAYI = 3.0      # iniş borusu boşluğun kenarından bu kadar açıkta: dış pervaz boşluğu 3 cm aşar (`sahne.js` › pencere pervazı)


def _ote(P: list, pay: list[float]) -> list:
    from .girinti import _ote as ote
    return ote(P, pay)


def cati(HZ: dict, plan, kitap: dict, IFC: dict, ASIK: dict, SC: float, TAN: float, COS: float, baslangic: dict, ls, PI: float,
         Desteklenmiyor, _r, fmt, fmtc, kucuk, ASMA: bool, W: float, DY: float, kose_inisi: bool = False, cumba_izo: bool = False, yavru_dereye: bool = False) -> dict:
    """Mahyası y yönünde olan ana çatı (cumba sağ ya da sol cephede; BK-106, D-198) x ↔ y aynasında kurulur, sonuç geri aynalanır (`eksen.py`)."""
    ana = next(q for q in HZ["cati_serit"]["parcalar"] if q["rol"] == "ana")
    if abs(ana["mahya"][0][0] - ana["mahya"][1][0]) < ESIK and abs(ana["mahya"][0][1] - ana["mahya"][1][1]) > ESIK:
        from . import eksen
        HZ2, plan2, IFC2, bas2 = eksen.cevir_girdi(HZ, plan, IFC, baslangic)
        GC = _cati(HZ2, plan2, kitap, IFC2, ASIK, SC, TAN, COS, bas2, ls, PI, Desteklenmiyor, _r, fmt, fmtc, kucuk, ASMA, DY, W, kose_inisi, cumba_izo, yavru_dereye)
        return eksen.cevir_cikti(GC, PI, HZ["cati_serit"]["parcalar"])
    return _cati(HZ, plan, kitap, IFC, ASIK, SC, TAN, COS, baslangic, ls, PI, Desteklenmiyor, _r, fmt, fmtc, kucuk, ASMA, W, DY, kose_inisi, cumba_izo, yavru_dereye)


def _cati(HZ: dict, plan, kitap: dict, IFC: dict, ASIK: dict, SC: float, TAN: float, COS: float, baslangic: dict, ls, PI: float,
          Desteklenmiyor, _r, fmt, fmtc, kucuk, ASMA: bool, W: float, DY: float, kose_inisi: bool = False, cumba_izo: bool = False, yavru_dereye: bool = False) -> dict:
    """Rehberin çatı verisi (`girinti.cati` ile aynı anahtarlar: `RF`, `makas`, `omega_duvar`, `sacak`, `kalkan`, `yuz`, `asik`, kaplama
    mahyası, `izo`, dere ve iniş) ve adım yazılarının sayıları. `IFC`: kart modelinin kutuları (makas alt başlığı, aşık, iniş); `ASIK`:
    aşıkların yüz ve sıra bilgisi, inişlerin düzlemi (kart modelinin parça seti)."""
    from motor import geometry as G
    from motor.cati_capraz import yavru_acikligi
    from motor.genel import cati_genel
    from motor.yerlesim.serit import _ortulu

    T = HZ["cati_serit"]
    if abs(float(T["sacak"]) - SC) > 0.01:
        raise Desteklenmiyor(f"çatı tanımının saçağı {T['sacak']}, İş Emri'nin {SC}")
    ana = next(q for q in T["parcalar"] if q["rol"] == "ana")
    cu = next(q for q in T["parcalar"] if q["rol"] == "cumba")
    if abs(ana["mahya"][0][1] - ana["mahya"][1][1]) > ESIK or cu["cephe"] not in ("on", "arka"):
        raise Desteklenmiyor("çapraz cumba: rehber şimdilik mahyası x yönündeki ana çatıyı ve ön ya da arka cephedeki cumbayı kurar")
    ck = cati_genel.cati_kur(T, kitap)
    on = cu["cephe"] == "on"
    ic = 1.0 if on else -1.0                                       # cumbanın dış ucundan içeri (y)
    dis = cu["dis_uc"]
    (a0, a1), (b0, b1) = ana["a"], ana["b"]                         # ana çatı: a mahya boyunca (x), b makas boyunca (y)
    (c0, c1) = cu["b"]                                              # cumba: makas boyunca (x)
    M_an, M_cu = (b0 + b1) / 2, (c0 + c1) / 2
    RF = {"AN": {"L": _r(b0 - SC), "R": _r(b1 + SC), "M": _r(M_an), "tan": TAN},
          "CU": {"L": _r(c0 - SC), "R": _r(c1 + SC), "M": _r(M_cu), "tan": TAN}}
    EGIM_D = math.degrees(math.atan(TAN))
    birlesim = (cu["mahya"][0][1] if abs(cu["mahya"][0][1] - dis) > abs(cu["mahya"][1][1] - dis) else cu["mahya"][1][1])   # derelerin birleştiği y

    def nb(span):
        return max(2, round((span - 77.8) / 64))

    # ---------- makaslar: ana çatı soldan sağa, sonra cumba (dış uçtan içeri) ----------
    makas, MAD = [], defaultdict(list)
    cati_an = f"ana çatı beşiği · eğim %{fmt(TAN * 100)} ({fmt(EGIM_D, 1)}°) · açıklık {fmtc(b1 - b0 + 2 * SC)} cm"
    cati_cu = (f"çapraz cumba · eğim %{fmt(TAN * 100)} · açıklık {fmtc(c1 - c0 + 2 * SC)} cm; mahyası ana çatının yüzüne iner "
               f"(derelerin birleştiği yer, dış yüzden {fmtc(abs(birlesim - dis))} cm)")
    d0, d1 = ana.get("duvar_b") or (b0, b1)                          # duvarlar (İE-15 K6: ana makaslar cumba makasının arkasına geri
    geri = ana.get("geri_cm")                                       # çekilince çatının ayak izi öndeki duvardan geride, `duvar_b`)
    if geri:
        cati_an += (f"; makaslar cumbanın baş makasının arkasından başlar (ön uç duvarın üstünde, 10 cm topuk), arka saçak {fmtc(SC)} cm "
                    "(Lokman, 5 Kasım 2026)")
    for m in ana["makaslar"]:
        k = m["konum"]
        if m["rol"] == "bas":
            k = a0 + BAS if abs(k - a0) < abs(k - a1) else a1 - BAS
        ad = f"MKS{len(makas) + 1:02d}"
        MAD[ana["ad"]].append(ad)
        makas.append({"ad": ad, "aile": "ana", "rol": m["rol"], "konum": _r(k), "bas": _r(b0 - SC), "son": _r(b1 + SC), "R": "AN", "yon": "y",
                      "wl": [_r(w) for w in (d0 + 2.7, d1 - 2.7) if b0 - SC + 5 < w < b1 + SC - 5], "NB": nb(b1 - b0 + 2 * SC), "T0": 38.9,
                      "cati": cati_an})
    kaynak_cu = f"yer çatı tanımından (D-47: dış uçtaki kalkan duvarının ekseninden 125,5 arayla, derelerin birleştiği yere kadar); {ls('Yavru makas · ' + cu['ad'])}"
    for m in cu["makaslar"]:
        ad = f"MKS{len(makas) + 1:02d}"
        MAD[cu["ad"]].append(ad)
        if not m.get("ana_ustunde"):                               # cumbanın baş makası: dış uçtaki kalkan duvarının üstünde; çıkıntılı
            bas_ = m["rol"] == "bas"                                 # cumbada (BK-106) ötekiler yan duvarlara oturan orta makas, kendi yerinde
            makas.append({"ad": ad, "aile": "cumba", "rol": "bas" if bas_ else "orta", "konum": _r(dis + ic * BAS) if bas_ else _r(m["konum"]),
                          "bas": _r(c0 - SC), "son": _r(c1 + SC), "R": "CU",
                          "yon": "x", "wl": [_r(c0 + 2.7), _r(c1 - 2.7)], "NB": nb(c1 - c0 + 2 * SC), "T0": 38.9, "cati": cati_cu, "kod": "MA-05",
                          "kaynak": kaynak_cu})
            continue
        u0, u1 = yavru_acikligi(T, cu, m["konum"])                 # dereler arası
        if m.get("uclar") and not yavru_dereye:                    # AP-06 paftasındaki gibi iki ana makasa oturur (`cumba_yavru_makasi`)
            b_, s_ = m["uclar"]
            yer = (f"; AP-06 paftasındaki gibi baş makasın arkasında, iki ana makasa ({' ve '.join(fmtc(v) for v in m['oturdugu'])}) oturur, "
                   f"boyu {fmtc(s_ - b_)} cm (Lokman, 5 Kasım 2026; kart modeliyle aynı)")
        else:                                                      # D-47: uçları derenin 10 cm üstünde (gösterim, 62 m² rehberindeki ara makas gibi)
            # `rehber.yavru_makas_ucu: "dereye_kadar"` (37 m²; Lokman, 16 Aralık 2026 19:08:46 UTC: "yavru makasın ucu hatalı … koy ama düzelt"):
            # iki ana makasa oturan yavru makas da bu biçimde çizilir; uçları havada kalmaz, dereye iner. Liste ve kart modeli aynı kalır.
            d = ARA_PAY / TAN - ARA_YUZ
            if u1 - u0 < 2 * d + 20:
                raise Desteklenmiyor(f"cumbanın yavru makası ({m['konum']:g}): dereler arası {fmtc(u1 - u0)} cm, rehberin ara makası kurulamaz")
            b_, s_ = u0 + d, u1 - d
            yer = f"; dereler arası {fmtc(u1 - u0)} cm; uçları derenin 10 cm üstünde biter (gösterim, 62 m² rehberindeki ara makas gibi)"
        makas.append({"ad": ad, "aile": "ara", "rol": "ara", "konum": _r(m["konum"]), "bas": _r(b_), "son": _r(s_),
                      "yuz": _r(m["konum"] - ic * ARA_YUZ), "R": "CU", "zR": "AN", "yon": "x", "nps": 1 if s_ - b_ < 200 else 2,
                      "cati": cati_cu, "kod": "MA-05", "kart_ad": None, "dereler_arasi": [_r(u0), _r(u1)], "kaynak": kaynak_cu + yer})
    n_ifc = sum(1 for n in IFC if n.startswith("MAKAS"))
    if n_ifc != len(makas):
        raise Desteklenmiyor(f"kart modelinde {n_ifc} makas, çatı tanımında {len(makas)}")

    def mks(R, x):
        return min((m for m in makas if m["R"] == R and m["aile"] != "ara"), key=lambda m: abs(m["konum"] - x))["ad"]

    # ---------- saçak hatları (ana çatının saçak kenarları: saçak sacı, dere, saçak omegası) ----------
    adli = {dz["ad"]: dz for dz in ck["duzlemler"]}
    alin_uclari = [p for e in ck["kenarlar"] if e["tur"] == "alin" for p in (e["p"], e["q"])]
    sac_uclari = [p for e in ck["kenarlar"] if e["tur"] == "sacak" for p in (e["p"], e["q"])]
    govde = G.govde_cokgeni(plan) if plan.girintili else box(0, 0, W, DY)   # İE-15 K6 (TK-04 r07): veranda ana çatının saçağı kadar içeride
    hatlar = []
    for e in (e for e in ck["kenarlar"] if e["tur"] == "sacak"):
        dz = adli[e["duzlemler"][0]]
        anam = dz["ad"].startswith("ana ")
        dik = abs(e["p"][1] - e["q"][1]) > ESIK                        # kenar y boyunca: ana makaslar geri çekilince cumbanın iki yanı
        if dik and (anam or abs(e["p"][0] - e["q"][0]) > ESIK):         # BK-106: çıkıntılı cumbanın yan saçakları da (yan duvarların üstünde)
            raise Desteklenmiyor(f"{dz['ad']}: saçak kenarı x yönünde değil")
        ax = 1 if dik else 0                                            # hattın koştuğu eksen
        ic_ = 1 if dz["yukari"][1 - ax] > 0 else -1                     # içeri yön (dik eksende): ön yüzde, cumbanın solunda +1
        ys = e["p"][1 - ax]
        yd = ys + ic_ * SC                                              # saçak sacının yüzü (saçak ucundan saçak kadar içeride)
        duvar_ = (d0 if ic_ > 0 else d1) if anam else yd                # saçağın altındaki duvarın dış yüzü (ana makaslar geri çekilince
        r0, r1 = sorted((e["p"][ax], e["q"][ax]))                       # ön saçak duvarın üstünde biter: saçak altı yok)
        kes = govde.intersection(LineString([(r0, duvar_ + ic_ * 0.5), (r1, duvar_ + ic_ * 0.5)] if not dik else
                                            [(duvar_ + ic_ * 0.5, r0), (duvar_ + ic_ * 0.5, r1)]))
        w0, w1 = kes.bounds[ax], kes.bounds[2 + ax]
        bos0, bos1 = r0 < w0 - 1, r1 > w1 + 1                           # saçaklı uç (duvarın dışında); öbürü cumbanın alnında biter
        if dik:
            ad = f"cumba {'sol' if ic_ > 0 else 'sağ'} yanı"
        else:
            yer = "ön" if ic_ > 0 else "arka"
            ad = f"ana çatı {yer}" + (f" (cumbanın {'sağı' if r0 > M_cu else 'solu'})" if (ic_ > 0) == on and (not bos0 or not bos1) else "")
        hatlar.append({"ad": ad, "dz": dz["ad"], "ic": ic_, "ys": ys, "yd": duvar_, "yuz": yd, "dik": dik, "r0": r0, "r1": r1,
                       "a0": r0 - 0.2 if bos0 else r0 + 0.2, "a1": r1 + 0.2 if bos1 else r1 - 0.2,
                       "t0": w0 - 1.1 if bos0 else r0 + 0.2, "t1": w1 + 1.1 if bos1 else r1 - 0.2, "altsiz": abs(duvar_ - yd) > 0.5})
    hatlar.sort(key=lambda h: (h["dik"], h["ic"] < 0, h["ys"]))
    sacak = [{"ad": f"{h['ad']} saçağı", "o": "v" if h["dik"] else "h", "face": _r(h["yuz"]), "out": -h["ic"], "a0": _r(h["a0"]), "a1": _r(h["a1"]),
              "f0": _r(h["a0"]), "f1": _r(h["a1"]), "t0": _r(h["a0"] if h["altsiz"] else h["t0"]), "t1": _r(h["a0"] if h["altsiz"] else h["t1"]),
              "R": "CU" if h["dik"] else "AN",
              **({"not": "saçak altı yok: ana makaslar cumbanın baş makasının arkasından başlar, saçak ucu duvarın üstünde; saçak sacının alnı ve "
                         "kıvrımı saçak ucunda (Lokman, 5 Kasım 2026)"} if h["altsiz"] else {})} for h in hatlar]
    dere_hat = [{"ad": h["ad"], "yon": "y" if h["dik"] else "x", "a0": h["a0"], "a1": h["a1"], "kenar": _r(h["ys"] - h["ic"] * 0.2), "out": -h["ic"]}
                for h in hatlar]

    # ---------- baş makas omegaları (D-32: baş makasın boyunca saçak ucundan saçak ucuna) ve kalkanlar ----------
    def alt_uc(p) -> bool:
        """Alın kenarının alt ucunda dere biter mi (alın sacı köşede dereyi de içine alacak kadar uzar; şablonun `altUc`'u)."""
        return any(math.hypot(p[0] - s[0], p[1] - s[1]) < 0.5 for s in sac_uclari)

    omega_duvar, kalkan = [], []
    for m in (m for m in makas if m["aile"] == "ana" and m["rol"] == "bas"):
        sol = m["konum"] < (a0 + a1) / 2
        w = a0 if sol else a1
        xa = w - SC if sol else w + SC
        omega_duvar.append({"tur": "bas", "o": "v", "perp": _r(w + (5 if sol else -5)), "a0": _r(b0 - SC), "a1": _r(b1 + SC), "out": -1 if sol else 1,
                            "yer": f"{'sol' if sol else 'sağ'} duvar ({m['ad']} altı)"})
        gor = [e for e in ck["kenarlar"] if e["tur"] == "alin" and abs(e["p"][0] - xa) < 0.5 and abs(e["q"][0] - xa) < 0.5 and not _ortulu(ck, e)]
        ys_ = sorted(y for e in gor for y in (e["p"][1], e["q"][1]))
        if not ys_ or abs(ys_[0] - (b0 - SC)) > 0.5 or abs(ys_[-1] - (b1 + SC)) > 0.5:
            raise Desteklenmiyor(f"ana çatının {'sol' if sol else 'sağ'} kalkanı saçaktan saçağa görünmüyor")
        p = -1 if sol else 1
        _gx, g0_, _gx1, g1_ = govde.intersection(LineString([(w + (0.5 if sol else -0.5), b0 - SC), (w + (0.5 if sol else -0.5), b1 + SC)])).bounds
        kalkan.append({"ad": f"ana çatı {'sol' if sol else 'sağ'} kalkanı ({m['ad']})", "r": -PI / 2 if sol else PI / 2, "O": [_r(w), 0], "R": "AN", "p": p,
                       "uc": {"A": _r(p * (b0 - SC)), "B": _r(p * (b1 + SC))}, "sm": _r(p * M_an),
                       "duvar": {"A": _r(p * max(g0_, b0 - SC)), "B": _r(p * min(g1_, b1 + SC))},   # kalkanın altındaki duvar ya da kiriş; makas
                       # duvarın üstünde başlıyorsa uç orada, duvar içeride başlıyorsa (r07'nin sağ kalkanı, köşe kolonu 37,5) önü saçak ucu
                       "altUc": {"A": alt_uc((xa, b0 - SC)), "B": alt_uc((xa, b1 + SC))}})
    mb = next(m for m in makas if m["aile"] == "cumba")
    omega_duvar.append({"tur": "bas", "o": "h", "perp": _r(dis + ic * 5), "a0": _r(c0 - SC), "a1": _r(c1 + SC), "out": -1 if on else 1,
                        "yer": f"{'ön' if on else 'arka'} duvar, cumbanın altı ({mb['ad']} altı)"})
    ya = dis - ic * SC                                               # cumbanın alın hattı (y)
    p = 1 if on else -1
    kalkan.append({"ad": f"cumba kalkanı ({mb['ad']})", "r": 0 if on else PI, "O": [0, _r(dis)], "R": "CU", "p": p,
                   "uc": {"A": _r(p * (c0 - SC)), "B": _r(p * (c1 + SC))}, "sm": _r(p * M_cu), "duvar": {"A": _r(p * c0), "B": _r(p * c1)},
                   "altUc": {"A": alt_uc((c0 - SC, ya)), "B": alt_uc((c1 + SC, ya))}})
    if not any(alin_uclari):
        raise Desteklenmiyor("çatının alın kenarı yok")

    # ---------- yüzler: ana çatının cumbalı yüzü derelerin birleştiği yerden ikiye; cumbanın iki yüzü ----------
    kenar_tur = [(e, e["tur"] == "alin" and not _ortulu(ck, e)) for e in ck["kenarlar"]]

    def pay(a, b):
        for e, gorunur in kenar_tur:
            if {tuple(round(v, 2) for v in e["p"]), tuple(round(v, 2) for v in e["q"])} == {tuple(round(v, 2) for v in a), tuple(round(v, 2) for v in b)}:
                return 1.3 if e["tur"] == "sacak" else 0.2 if gorunur else 0.0
        return 0.0

    def pay_ust(a, b):
        """Kenarın payı, kenar çatının bir kenarıyla aynı doğrudaysa ve onunla örtüşüyorsa: karkasın saçağı cumbanın altından da geçer."""
        for e, gorunur in kenar_tur:
            (px, py), (qx, qy) = e["p"], e["q"]
            L = math.hypot(qx - px, qy - py)
            if L < 1e-6:
                continue
            uzak = [abs((qx - px) * (t[1] - py) - (qy - py) * (t[0] - px)) / L for t in (a, b)]
            ic_ = [((t[0] - px) * (qx - px) + (t[1] - py) * (qy - py)) / L ** 2 for t in (a, b)]
            if max(uzak) < 0.02 and (min(max(ic_), 1) - max(min(ic_), 0)) * L > 1.0:
                return 1.3 if e["tur"] == "sacak" else 0.2 if gorunur else 0.0
        return 0.0

    vadi = [e for e in ck["kenarlar"] if e["tur"] == "vadi"]
    if len(vadi) != 2:
        raise Desteklenmiyor(f"çapraz cumbada {len(vadi)} dere (vadi) kenarı; iki beklenir")
    tepe_ = (M_cu, birlesim)
    vadi_sol = next(e for e in vadi if min(e["p"][0], e["q"][0]) < M_cu - 0.5)
    vadi_sag = next(e for e in vadi if e is not vadi_sol)
    dere_ = {"sol": [list(p_) for p_ in sorted((vadi_sol["p"], vadi_sol["q"]), key=lambda t: abs(t[1] - birlesim), reverse=True)],
             "sağ": [list(p_) for p_ in sorted((vadi_sag["p"], vadi_sag["q"]), key=lambda t: abs(t[1] - birlesim), reverse=True)]}
    dizilim_x = baslangic.get("x", "min")
    dizilim_y = baslangic.get("y", "min")
    yuz, hadve_ar, YK = {}, {}, defaultdict(list)                   # YK: kart modelinin düzlemi → [(anahtar, x sınırı)]
    # D-135 (BK-62; Lokman, 20 Kasım 2026 11:22 UTC: "ana çatıdaki aşıklar iki baş makas arasında başladığı gibi devam edecek ... iki ana çatı
    # makası arasında aşık kesintisi yok"): ana çatının cumbalı yüzünün aşıkları cumbanın altında da sürer. Aşığın yüzü Motor'un karkası
    # (`cati_prefabrik.ana_karkasi`: görünen yüz ∪ dışbükey zarf ∩ cumba; liste, kart modeli ve pafta aynı kaynaktan); kaplama, dere ve
    # kenarlar görünen yüzden aynen.
    from motor.cati_prefabrik import ana_karkasi
    KARKAS = {d_["ad"]: Polygon(d_["karkas"]) for d_ in ana_karkasi([dict(d_) for d_ in ck["duzlemler"]]) if d_.get("karkas")}
    for dz in ck["duzlemler"]:
        P = [tuple(p_) for p_ in dz["plan"]]
        anam = dz["ad"].startswith("ana ")
        on_yuz = dz["yukari"][1] * ic > 0 if anam else None          # ana çatının cumbalı yüzü
        kk = KARKAS.get(dz["ad"])
        if anam and on_yuz:
            pg = Polygon(P)
            bx = pg.bounds
            parcalar = [("MFL", "solu", pg.intersection(box(bx[0] - 1, bx[1] - 1, M_cu, bx[3] + 1)), dere_["sol"], "sol", (-1e9, M_cu)),
                        ("MFR", "sağı", pg.intersection(box(M_cu, bx[1] - 1, bx[2] + 1, bx[3] + 1)), dere_["sağ"], "sağ", (M_cu, 1e9))]
        elif anam:
            parcalar = [("MB" if ic > 0 else "MF", None, Polygon(P), None, None, (-1e9, 1e9))]
        else:
            sol_ = dz["yukari"][0] > 0                               # batı yüzü (yukarı +x)
            parcalar = [("CL" if sol_ else "CR", None, Polygon(P), dere_["sol" if sol_ else "sağ"], "sol" if sol_ else "sağ", None)]
        for k, yan, pg, dere, dyan, xs in parcalar:
            Q0 = [tuple(round(v, 4) for v in c) for c in pg.exterior.coords[:-1]]
            Q0 = [q for i_, q in enumerate(Q0) if math.hypot(q[0] - Q0[i_ - 1][0], q[1] - Q0[i_ - 1][1]) > 0.01]
            Q = _ote(Q0, [pay(Q0[j], Q0[(j + 1) % len(Q0)]) for j in range(len(Q0))])
            if anam:
                yy = dz["sacak"]["y"] if "y" in dz["sacak"] else None
                E, d_, eksen, R = [0, _r(yy)], [0, 1 if dz["yukari"][1] > 0 else -1], "x", "AN"
                lo, hi = min(q[0] for q in Q), max(q[0] for q in Q)
                bas_v = a0 - SC - 0.2 if dizilim_x == "min" else a1 + SC + 0.2
                son_v = hi if dizilim_x == "min" else lo
                ad = (f"ana çatı {'ön' if dz['yukari'][1] > 0 else 'arka'} yüz" + (f" (cumbanın {yan})" if yan else ""))
                parca_ad = [ana["ad"]]
            else:
                xx = c0 - SC if dz["yukari"][0] > 0 else c1 + SC
                E, d_, eksen, R = [_r(xx), 0], [1 if dz["yukari"][0] > 0 else -1, 0], "y", "CU"
                lo, hi = min(q[1] for q in Q), max(q[1] for q in Q)
                bas_v = dis - ic * (SC + 0.2)                        # cumbada şeritler dış uçtaki kalkandan (kart modeli gibi)
                son_v = birlesim
                ad = f"cumba {'sol' if dz['yukari'][0] > 0 else 'sağ'} yüz"
                parca_ad = [cu["ad"]]
            hadve_ar[f"H{k}"] = (lo, hi)
            e_ = 0 if eksen == "x" else 1
            Y = {"ad": ad, "E": E, "d": d_, "R": R, "poly": [[_r(x), _r(y)] for x, y in Q], "eksen": eksen, "hadve": f"H{k}",
                 "_bas": bas_v, "_son": son_v, "_parcalar": parca_ad,
                 # yüzün alın sacı takılan kalkan kenarları (dizilim eksenine dik, görünen alın; alın sacının yüzü): son levhadan çıkan parça (BK-109)
                 "_alin": sorted({round(Q[j][e_], 2) for j in range(len(Q0)) if abs(Q0[j][e_] - Q0[(j + 1) % len(Q0)][e_]) < 0.01
                                  and pay(Q0[j], Q0[(j + 1) % len(Q0)]) == 0.2})}
            if dere:
                Y["dere"], Y["dere_yan"] = dere, dyan
            if kk is not None and xs is not None:                    # aşığın yüzü: karkasın bu parçası (cumbanın altı dahil)
                ka = kk.intersection(box(max(xs[0], kk.bounds[0] - 1), kk.bounds[1] - 1, min(xs[1], kk.bounds[2] + 1), kk.bounds[3] + 1))
                if ka.geom_type == "Polygon" and ka.area - pg.area > 1.0:
                    K0 = [tuple(round(v, 4) for v in c) for c in ka.exterior.coords[:-1]]
                    K0 = [q for i_, q in enumerate(K0) if math.hypot(q[0] - K0[i_ - 1][0], q[1] - K0[i_ - 1][1]) > 0.01]
                    K = _ote(K0, [pay_ust(K0[j], K0[(j + 1) % len(K0)]) for j in range(len(K0))])   # kenar payları görünen yüzdeki gibi
                    Y["poly_asik"] = [[_r(x), _r(y)] for x, y in K]
            yuz[k] = Y
            YK[dz["ad"]].append((k, xs))

    # ---------- aşıklar (kart modelinden: yüz ve sıra; ana çatının bölünen yüzünde parçalar bölme çizgisinde kırpılır) ----------
    # Bölme çizgisini geçen parça (derelerin birleştiği yerin arkasında sıra ana çatının iki ucu arasında kesintisiz) iki yüzde de gerçek boyuyla
    # yazılır ve yüzün sırasının son parçası olur: şablon son parçayı sıranın kalanıyla keser (iki yarısı birlikte paftadaki tek parça)
    sira = defaultdict(lambda: defaultdict(list))                    # anahtar → sıra → [(a, b, merkez, gerçek boy, bölünen uç)]
    for n, kt in IFC.items():
        if not n.startswith("ASIK"):
            continue
        ps = ASIK.get(n) or {}
        if ps.get("Cati") not in YK:
            raise Desteklenmiyor(f"kart modelinin aşığı {n} çatının yüzlerinden birinde değil ({ps.get('Cati')})")
        x0, y0, _z0, x1, y1, _z1 = kt
        for k, xs in YK[ps["Cati"]]:
            if k.startswith("C"):                                    # cumba yüzü: sıra y boyunca
                sira[k][int(ps["Sira"])].append((y0, y1, (x0 + x1) / 2, y1 - y0, None))
                continue
            a, b = max(x0, xs[0]), min(x1, xs[1])
            if b - a > 0.5:
                uc = "min" if a > x0 + 0.5 else "max" if b < x1 - 0.5 else None
                sira[k][int(ps["Sira"])].append((a, b, (y0 + y1) / 2, x1 - x0, uc))
    asik = {}
    for k, Y in yuz.items():
        dx, dy = Y["d"]
        ax = 1 if k.startswith("C") else 0                            # sıranın koştuğu eksen
        bolunen = {t[4] for parcalar in sira[k].values() for t in parcalar} - {None}
        if len(bolunen) > 1:
            raise Desteklenmiyor(f"{Y['ad']}: aşık sırası bölme çizgisinde iki uçtan kesik")
        sondan = (bolunen.pop() == "min") if bolunen else (dizilim_y if ax else dizilim_x) == "max"
        artan = (dy if ax == 0 else -dx) > 0                         # yerel t bu eksende artıyor mu (`sahne.js` › Y.yerel)
        sr_, pf = [], []
        for _s, parcalar in sorted(sira[k].items()):
            c = parcalar[0][2]
            sr_.append(round(abs(c - Y["E"][1 - ax]) / COS, 2))
            pf.append([round(L_, 2) for _a, _b, _c, L_, _u in sorted(parcalar, key=lambda t: t[0], reverse=sondan)])
        asik[k] = {"sira": sr_, "pafta": pf, "bas": ("max" if sondan else "min") if artan else ("min" if sondan else "max")}

    # ---------- mahya ----------
    mahya = [{"R": "AN", "topR": "AN", "r": PI / 2, "O": [0, 0], "s0": _r(M_an), "z": [_r(a0 - SC - 0.2), _r(a1 + SC + 0.2)], "ad": "ana çatı mahyası"}]
    z_ = sorted((dis - ic * (SC + 0.2), birlesim))
    mahya.append({"R": "CU", "topR": "CU", "r": PI, "O": [_r(M_cu), 0], "s0": 0, "z": [_r(z_[0]), _r(z_[1])], "ad": "cumba mahyası"})

    # ---------- izolasyon: ana çatının her makas aralığına bir şerit, ön duvardan arka duvara (cumba ana çatının üstünde) ----------
    serme = f"çatı kapanmadan önce, aşıkların arasından; rulo ön duvardan arka duvara açılır, {'asma ' if ASMA else 'ters '}tavanın üstüne serilir"
    _gx, i0, _gx1, i1 = govde.bounds
    i0, i1 = max(i0, d0), min(i1, d1)                                # çıkıntılı cumbada (BK-106) ana şeritler ana çatının duvarları arasında
    izo = {"ana": {"yon": "y", "bas": _r(i0 + 10), "L": _r(i1 - i0 - 20), "ad": "Çatı izolasyonu · 10 cm rulo cam yünü", "serme": serme}, "ek": []}
    # çıkıntılı cumba: çıkıntının tavanı ana çatının dışında; şeritler cumba makaslarının arasında, cumbanın yan duvarından yan duvarına
    _ic_d = d1 if dis > d1 else d0                                   # ana çatının cumba tarafındaki duvarı
    _cm = sorted((m["konum"], m["ad"]) for m in makas if m["aile"] == "cumba" and (m["konum"] - _ic_d) * ic < 0)
    if _cm and not geri:
        uclar = sorted(_cm + [(_ic_d, None)])
        for (u, ua), (v, va) in zip(uclar, uclar[1:]):
            y0_, y1_ = (u + 4.2 if ua else u + 1), (v - 4.2 if va else v - 1)
            if y1_ - y0_ < 1:
                continue
            arasi = f"{ua}–{va} arası" if ua and va else f"{ua or va} ile ana çatının duvarı arası"
            izo["ek"].append({"yon": "x", "x": _r(c0 + 10), "y0": _r(y0_), "y1": _r(y1_), "L": _r(c1 - c0 - 20),
                              "ad": "Çatı izolasyonu · 10 cm rulo cam yünü (cumba)", "bu": f"cumba · {arasi} · {{w}} × {{L}} cm",
                              "serme": serme.replace("ön duvardan arka duvara", "sol duvardan sağ duvara")})

    # `rehber.cumba_izolasyonu: "on_duvardan"` (37 m²; Lokman, 16 Aralık 2026 18:52:33 UTC: "cam yünleri izocamlar veranda dan başlamıyor"):
    # ana makaslar geri çekilince (`geri_cm`) cumbanın duvarı ile ana çatının öndeki hattı arasında kalan tavan da şeritle örtülür;
    # şerit cumbanın baş makası ile ana makasların ucu arasında, cumbanın yan duvarından yan duvarına serilir. Anahtarsız ev aynen kalır.
    if cumba_izo and geri:
        _bm = [m for m in makas if m["aile"] == "cumba" and m["rol"] == "bas"]
        if len(_bm) != 1:
            raise Desteklenmiyor("`rehber.cumba_izolasyonu`: cumbanın tek baş makası bekleniyor")
        # Lokman, 16 Aralık 2026 19:44:04 UTC: "cumba makasının tam arkasından başlayabilirsin sonradan serdiğin yarım ruloya gerek yok":
        # ayrı şerit yok; ana çatının cumba hizasındaki şeritleri cumbanın baş makasının arkasından başlar (rulo yavru makasın altından geçer)
        # Lokman, 19:52:28 + 19:57:28 UTC ("cumba makasının dışına çıkıyor rulo serilmeye başlayınca"; "çok geri almışsın"): şerit makasın
        # yüzünden başlar (tavan açık kalmaz); yalnız rulo serilmeye makasın içinde başlar (`rulo_icte`: rulonun merkezi yarıçapı kadar içeride)
        _b = _bm[0]["konum"] + ic * 4.2
        _u, _v = sorted((_b, (i1 - 10) if ic > 0 else (i0 + 10)))
        izo["ana"]["cumba"] = {"x0": _r(c0), "x1": _r(c1), "bas": _r(_u), "L": _r(_v - _u), "rulo_icte": True}
    elif cumba_izo:
        raise Desteklenmiyor("`rehber.cumba_izolasyonu` yalnız ana makasları cumba makasının arkasına çekilen evde yazılır")

    # ---------- inişler (kart modelinden): saçağın altındaki duvarın ucunda ya da veranda kolonunda iner ----------
    kolonlar = [b["rect"] for b in HZ.get("baglantilar", []) if b["tur"] == "dikme"]
    inisler = []
    for n, kt in sorted(IFC.items()):
        if not n.startswith("INIS"):
            continue
        xc, yc = (kt[0] + kt[3]) / 2, (kt[1] + kt[4]) / 2
        uc_ = lambda h: (yc, xc) if h["dik"] else (xc, yc)             # noqa: E731 (inişin yeri: hat boyunca, hatta dik)
        aday = [h for h in hatlar if h["dz"] == (ASIK.get(n) or {}).get("Cati")] or hatlar   # kart modelinin yazdığı düzlemin hattı (geometri
        h = min(aday, key=lambda h: abs(uc_(h)[1] - h["ys"]) + (0 if h["r0"] - 10 <= uc_(h)[0] <= h["r1"] + 10 else 1e4))   # hakemi: köşedeki
        # iniş yakın olan öteki hatta düşüyordu)
        ax, rc = (1, yc) if h["dik"] else (0, xc)                       # iniş hattın koştuğu eksende rc'de; duvarlar hatta paralel
        if h["dik"] and geri:   # (çıkıntılı cumbanın yan saçağı kendi duvarının üstünde: aşağıdaki genel kural, BK-106)
            # cumbanın kısa yan saçağı (ana makaslar geri çekilince): boru evin köşesinde, ağzı borunun tam hizasında, kaz boynu
            # duvara dik (Lokman, 5 Kasım 2026 12:51: "ne olursa olsun kesinlikle düzgün insin … cumbanın solundaki kısa dere tam köşeye gelsin";
            # önce boru köşe direği kaplamasının yanında, köşeden 17 cm gerideydi, ağız derenin ucunda kaldığı için kaz boynu duvar boyunca kayıyordu)
            kes_ = govde.intersection(LineString([(h["yd"] + h["ic"] * 0.5, -1e4), (h["yd"] + h["ic"] * 0.5, 1e4)]))
            if kes_.is_empty:
                raise Desteklenmiyor(f"kart modelinin inişi {n}: {h['ad']} saçağının altında duvar yok")
            g0, g1 = kes_.bounds[1], kes_.bounds[3]
            kose_, yon = (g0, 1) if abs(rc - g0) <= abs(rc - g1) else (g1, -1)
            yar = (kt[4 - ax] - kt[1 - ax]) / 2                                 # borunun duvar boyunca yarısı (kart modelinin iniş kesiti)
            s = min(max(kose_ + yon * yar, h["a0"] + yar + 0.5), h["a1"] - yar - 0.5)   # ağız derenin içinde kalır
            inisler.append({"hat": h["ad"], "s": _r(s), "boru": _r(s), "agiz": _r(s), "yuz": _r(h["yd"]), "dis": ax, "kose": True,
                            "duvar": f"evin köşesi ({h['ad']} saçağının altındaki duvarın ucu)"})
            continue
        alti = [d for d in plan.duvarlar if d.tur == "dis" and d.yon == ("y" if h["dik"] else "x")
                and abs((d.c - h["ic"] * d.h) - h["yd"]) < 0.6]
        duvar = sorted((d.a0 - d.h, d.a1 + d.h) for d in alti)
        bosluk = sorted(p_.bosluk(ac) for d in alti for p_ in d.panolar for ac in p_.aciklar)   # saçağın altındaki pencere ve kapılar
        kol = [((r[1] + r[3]) / 2 if h["dik"] else (r[0] + r[2]) / 2, r) for r in kolonlar
               if abs((r[1 - ax] if h["ic"] > 0 else r[3 - ax]) - h["yd"]) < 0.6]
        icinde = next(((w0, w1) for w0, w1 in duvar if w0 <= rc <= w1), None)
        if icinde:
            s = min(max(rc, icinde[0] + 17), icinde[1] - 17)
            # İniş pencerenin ya da kapının önünden inmez; boşluğun yanına, pervazın dışına kayar (panonun ekindeki H'nın üstü). Dereden
            # çıkmaz. (Lokman, 2 Aralık 2026 08:04:19: "dere pencere hizasından inmez derenin az gerisinden H 'i üzerinden de inebilir")
            yar = (kt[3 + ax] - kt[ax]) / 2 + INIS_PERVAZ_PAYI
            kose_mu = bool(abs(s - rc) > 0.5 or s < icinde[0] + 17.5 or s > icinde[1] - 17.5)   # boşluktan kaçış köşe sayılmaz
            on = next(((b0, b1) for b0, b1 in bosluk if b0 - yar < s < b1 + yar), None)
            if on:
                yer = [v for v in (on[0] - yar, on[1] + yar)
                       if icinde[0] + 17 <= v <= icinde[1] - 17 and h["a0"] + yar <= v <= h["a1"] - yar
                       and not any(b0 - yar + 0.01 < v < b1 + yar - 0.01 for b0, b1 in bosluk)]
                if not yer:
                    raise Desteklenmiyor(f"kart modelinin inişi {n}: {h['ad']} saçağının altında pencerenin dışında yer yok")
                s = min(yer, key=lambda v: abs(v - s))
            inisler.append({"hat": h["ad"], "s": _r(s), "yuz": _r(h["yd"]), "duvar": f"{h['ad']} saçağının altındaki duvar", "dis": ax,
                            "kose": kose_mu})
            continue
        uclar = [(abs(rc - w0), w0 + 17, "duvar", (w0, 1)) for w0, _w1 in duvar] + [(abs(rc - w1), w1 - 17, "duvar", (w1, -1)) for _w0, w1 in duvar] + \
                [(abs(rc - kx), kx, "kolon", None) for kx, _r_ in kol]
        if not uclar:
            raise Desteklenmiyor(f"kart modelinin inişi {n}: {h['ad']} saçağının altında duvar ya da kolon yok")
        _d, s, tur, duvar_ucu = min(uclar, key=lambda u: u[:3])
        if tur == "kolon":
            uc_s = h["a0"] if abs(rc - h["a0"]) < abs(rc - h["a1"]) else h["a1"]     # dere hattın inişe yakın ucunda biter (r07'de sol uçta
            inisler.append({"hat": h["ad"], "s": _r(uc_s), "yuz": _r(h["yd"]), "duvar": "veranda kolonu", "sw": _r(s)})   # salon duvarının kolonu:
            # cumba ile verandanın köşesinde tek iniş, köşenin iç tarafında; cumbanın kısa yan saçağının deresi buraya akar, Lokman 12:51)
        else:
            inisler.append({"hat": h["ad"], "s": _r(s), "yuz": _r(h["yd"]), "duvar": f"{h['ad']} saçağının ucundaki duvar köşesi", "dis": ax, "kose": True,
                            "_uc": duvar_ucu})

    if kose_inisi:
        # `rehber.kose_inisi: "kose_diregi"`: duvarın ucundaki iniş köşe direğinin üstünde iner: boru evin köşesinde, ağzı borunun
        # hizasında (cumbanın kısa yan saçağındaki gibi). Lokman, 2 Aralık 2026 16:53:53 UTC, köşedeki inişe: "dereyi köşe direğine koy"
        hat_ = {h["ad"]: h for h in hatlar}
        for i_ in inisler:
            if not i_.get("kose") or "boru" in i_ or "sw" in i_:
                continue
            h = hat_[i_["hat"]]
            c_ = h["yd"] + h["ic"] * 0.5
            kes_ = govde.intersection(LineString([(c_, -1e4), (c_, 1e4)] if h["dik"] else [(-1e4, c_), (1e4, c_)]))
            ax_ = 1 if h["dik"] else 0
            uclar_ = [v for g_ in getattr(kes_, "geoms", [kes_]) if not g_.is_empty for v in ((g_.bounds[ax_], 1), (g_.bounds[ax_ + 2], -1))]
            kt = next(k for n, k in sorted(IFC.items()) if n.startswith("INIS"))
            yar = min(kt[3] - kt[0], kt[4] - kt[1]) / 2
            kose_, yon = min(uclar_, key=lambda u: abs(u[0] - i_["s"]))
            if abs(kose_ - i_["s"]) > SS.kose_yakin():
                if not i_.get("_uc"):
                    continue                                # köşede değil (pencereden kaçan iniş): yerinde kalır
                # Dere duvarın dışında kalır (gömme verandanın üstündeki saçak): iniş duvarın ucuna gider. O uç gövdenin köşesi değildir ama
                # köşe direği oradadır; boru köşe direğinin hizasında iner, ağız derenin ucunda kalır (BK-109; aynı söz: "her zaman")
                b_ = _r(i_["_uc"][0] + i_["_uc"][1] * yar)
                i_.update({"s": b_, "boru": b_, "direk": True, "duvar": f"duvarın ucundaki köşe direği ({h['ad']} saçağının ucu)"})
                continue
            s = _r(min(max(kose_ + yon * yar, h["a0"] + yar + 0.5), h["a1"] - yar - 0.5))
            i_.update({"s": s, "boru": s, "agiz": s, "direk": True, "duvar": f"evin köşesi ({h['ad']} saçağının altındaki duvarın ucu)"})

    for i_ in inisler:
        i_.pop("_uc", None)
    tepe = (b1 - b0) / 2 * TAN + SC * TAN
    aralik = sorted({round(q - p_, 1) for p_, q in zip([m["konum"] for m in ana["makaslar"]], [m["konum"] for m in ana["makaslar"]][1:])})
    return {"RF": RF, "makas": makas, "MAD": dict(MAD), "omega_duvar": omega_duvar, "sacak": sacak, "kalkan": kalkan, "yuz": yuz,
            "hadve_ar": hadve_ar, "asik": asik, "mahya": mahya, "izo": izo, "dere_hat": dere_hat, "inisler": inisler, "tepe": tepe,
            "aralik": aralik, "ucu": [], "hatlar": [h["ad"] for h in hatlar], "parcalar": T["parcalar"], "anahtar": {ana["ad"]: "AN", cu["ad"]: "CU"},
            "sacak_hatlari": [{"ad": h["ad"], "perp": _r(h["yd"] + h["ic"] * 5), "a0": _r(h["a0"] - 0.4), "a1": _r(h["a1"] + 0.4), "dik": h["dik"]} for h in hatlar],
            "birlesim": birlesim, "cumba": cu, "ana": ana, "tepe_cu": (c1 - c0) / 2 * TAN + SC * TAN, "tepe_nokta": tepe_}
