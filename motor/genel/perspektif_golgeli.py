#!/usr/bin/env python3
"""Gölgeli perspektif: evin IFC'sindeki geometriyi güneş ve gök ışığıyla, beyaz sayfada çizer (çelik teklif formunun 3. sayfası, D-293).

`perspektif.py` ile aynı geometri (`ucgenle`), ayrı çizici: yalnız numpy; ekran kartı, OpenGL ve VTK istemez, her makinede aynı sonucu verir.
Işık: güneş (yumuşak gölge) + gök kubbesi (saçak altı ve köşe koyulukları); her ışık yönü için gölge haritası çıkarılır.
Çatı kaplamasının hadveleri, mahya ve kırma sacı ile vadi çizgisi `cati_genel.cati_kur`'un düzlem ve kenarlarından gelir; geometriye parça
eklemez. Pencere rengi tanımın `teknik_ozellikler › Pencere rengi`'nden, tonu `kurallar/rehber/dis_renkler.json › pencere`'den okunur.
"""
from __future__ import annotations
from .toplam import sum  # noqa: A001 — 3.11 toplama sırası her Python sürümünde (İE-08 GM2; toplam.py)

import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parents[2]
IC = ("IfcSpace", "IfcOpeningElement")
G = json.loads((KOK / "kurallar" / "teklif" / "form_celik.json").read_text(encoding="utf-8"))["perspektif_sayfasi"]["gosterim"]      # D-293; yalnız resim
GUNES_YONU = tuple(G["gunes_yonu"])            # güneşe doğru: ön cephe ve çatının ön yüzleri aydınlık
HADVE = {ad: tuple(h[k] / 100 for k in ("aralik", "yukseklik", "tepe", "taban")) for ad, h in G["hadve"].items() if h}               # m
MAHYA_KANAT, VADI_KANAT = G["mahya_kanadi"] / 100, G["vadi_kanadi"] / 100                                                            # mahya/kırma sacının ve vadinin yarı eni (m)


def _lin(renk):
    return np.asarray(renk, dtype=np.float32) ** 2.2


def _hex(h: str):
    return tuple(int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))


def kaplama(t: dict) -> str:
    """Çatının kaplaması; tanım yazmıyorsa kitabın standardı (`baz_paket_cati_kaplamasi`)."""
    from . import kural
    return (t.get("cati") or {}).get("kaplama") or kural.oku()["baz_paket_cati_kaplamasi"]["deger"]


def pencere_rengi(t: dict):
    """Tanımın pencere renginin tonu; yazmıyorsa ya da kayıtta yoksa None (IFC'nin beyazı kalır)."""
    ad = str((t.get("teknik_ozellikler") or {}).get("Pencere rengi") or "").replace("İ", "i").lower().strip()
    kayit = json.loads((KOK / "kurallar" / "rehber" / "dis_renkler.json").read_text(encoding="utf-8")).get("pencere") or {}
    return next((_hex(r["hex"]) for r in kayit.get("renkler", []) if ad and r["ad"].replace("İ", "i").lower() == ad and r.get("hex")), None)


def ucgenler(sekiller, t: dict) -> dict:
    """Dıştan görünen üçgenler: köşeler (m), renk (doğrusal), tür (0 mat · 1 çatı · 2 cam · 3 zemin betonu), normal."""
    cerceve = pencere_rengi(t)
    P, R, T = [], [], []
    for s in sekiller:
        ad, sinif = s["ad"], s["sinif"]
        if sinif in IC or s["tip"] == "PARTITIONING" or ad.startswith("KAPI_IC") or (sinif == "IfcCovering" and "Veranda" not in ad):
            continue
        for f, m in zip(s["f"], s["mid"]):
            r = s["renk"][m] if 0 <= m < len(s["renk"]) else (0.7, 0.7, 0.7)
            tur = 1 if ad.startswith("CATI_") else 3 if sinif == "IfcSlab" else 0
            if sinif == "IfcWindow":
                if r[2] > r[0] + 0.1:
                    tur, r = 2, (0.20, 0.27, 0.33)
                elif cerceve:
                    r = cerceve
            P.append(s["v"][f]); R.append(_lin(r)); T.append(tur)
    P = np.asarray(P, dtype=np.float64)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    b = np.linalg.norm(n, axis=1)
    iyi = b > 1e-10
    return {"p": P[iyi], "renk": np.asarray(R, np.float32)[iyi], "tur": np.asarray(T)[iyi], "n": (n[iyi] / b[iyi, None]).astype(np.float32)}


def _tara(X, Y, Z, w: int, h: int, idli: bool):
    """Üçgenleri derinlik tamponuna basar (Z büyük = yakın; ekranda doğrusal). `idli` ile en yakın üçgenin numarası da döner."""
    zt = np.zeros((h, w), dtype=np.float32) if idli else np.full((h, w), -np.inf, dtype=np.float32)
    it = np.full((h, w), -1, dtype=np.int32) if idli else None
    for i in range(len(X)):
        x, y, z = X[i], Y[i], Z[i]
        x0, x1 = max(0, math.ceil(x.min() - 0.5)), min(w - 1, math.floor(x.max() - 0.5))
        y0, y1 = max(0, math.ceil(y.min() - 0.5)), min(h - 1, math.floor(y.max() - 0.5))
        if x1 < x0 or y1 < y0:
            continue
        d = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        if abs(d) < 1e-9:
            continue
        gx = np.arange(x0, x1 + 1, dtype=np.float64) + 0.5 - x[0]
        gy = (np.arange(y0, y1 + 1, dtype=np.float64) + 0.5 - y[0])[:, None]
        a = (gx * (y[2] - y[0]) - gy * (x[2] - x[0])) / d
        b = (gy * (x[1] - x[0]) - gx * (y[1] - y[0])) / d
        zz = z[0] + a * (z[1] - z[0]) + b * (z[2] - z[0])
        k = zt[y0:y1 + 1, x0:x1 + 1]
        m = (a >= -1e-4) & (b >= -1e-4) & (a + b <= 1 + 1e-4) & (zz > k)
        k[m] = zz[m]
        if idli:
            it[y0:y1 + 1, x0:x1 + 1][m] = i
    return zt, it


def _eksen(yon):
    """`yon`a dik iki eksen (sağ, yukarı)."""
    yon = np.asarray(yon, float) / np.linalg.norm(yon)
    sag = np.cross((0, 0, 1.0) if abs(yon[2]) < 0.99 else (0, 1.0, 0), yon); sag /= np.linalg.norm(sag)
    return yon, sag, np.cross(yon, sag)


def _kure(n: int, z0: float = 0.04):
    """Yukarı yarım kürede `n` yön (altın açı sarmalı; kosinüs ağırlıksız, eşit alan)."""
    k = np.arange(n) + 0.5
    z = z0 + (1 - z0) * k / n
    a = k * math.pi * (3 - math.sqrt(5))
    r = np.sqrt(1 - z * z)
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1)


def ciz(sekiller, t: dict, c: dict, yol: Path, az: float = G["bakis"]["yer"], el: float = G["bakis"]["yukseklik"], en: int = 1700, oran: float = 1.62, kat: int = 2, gok: int = 90,
        gunes: int = 16, bakis_acisi: float = G["bakis"]["mercek"]) -> Path:
    """`az`: kameranın yeri (0° doğu, 90° kuzey, 270° güney; ön cephe güneyde), `el`: yukarıdan bakış açısı, `kat`: kenar yumuşatma katı."""
    from PIL import Image
    U = ucgenler(sekiller, t)
    P, N, TUR = U["p"], U["n"], U["tur"]
    w, h = en * kat, int(en / oran) * kat
    zemin = float(P[:, :, 2].min())
    # ── kamera: evi kadraja sığdır ──
    a, e = math.radians(az), math.radians(el)
    geri, sag, ust = _eksen((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    K = P.reshape(-1, 3)
    orta = (K.min(0) + K.max(0)) / 2
    uzak = np.linalg.norm(K.max(0) - K.min(0)) / 2 / math.tan(math.radians(bakis_acisi) / 2) * 1.1
    goz = orta + geri * uzak
    def izdusum(Q):
        d = Q - goz
        z = -(d @ geri)
        return (d @ sag) / z, (d @ ust) / z, z
    x, y, _ = izdusum(K)
    x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
    olcek = min(w * 0.93 / (x1 - x0), h * 0.90 / (y1 - y0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    x, y, z = izdusum(P)
    X, Y = (x - cx) * olcek + w / 2, h / 2 - (y - cy) * olcek
    zt, it = _tara(X, Y, 1.0 / z, w, h, True)
    # ── her pikselin dünya noktası ──
    px = ((np.arange(w, dtype=np.float32) + 0.5 - w / 2) / olcek + cx)[None, :]
    py = ((h / 2 - np.arange(h, dtype=np.float32) - 0.5) / olcek + cy)[:, None]
    isin = (px[..., None] * sag + py[..., None] * ust - geri).astype(np.float32)               # derinliği 1 olan ışın
    ev = it >= 0
    with np.errstate(divide="ignore", invalid="ignore"):
        derin = np.where(ev, 1.0 / zt, (zemin - goz[2]) / isin[..., 2]).astype(np.float32)
    nokta = goz.astype(np.float32) + isin * derin[..., None]
    it = _benek_sil(it, nokta, N, P)
    nrm = np.where(ev[..., None], N[np.where(ev, it, 0)], np.float32([0, 0, 1]))
    nrm = np.where((np.einsum("ijk,ijk->ij", nrm, isin) > 0)[..., None], -nrm, nrm)
    tur = np.where(ev, TUR[np.where(ev, it, 0)], 4)
    renk = np.where(ev[..., None], U["renk"][np.where(ev, it, 0)], np.float32([1, 1, 1]))
    renk, nrm_i, koyu = _cati_yuzu(nokta, nrm, renk, tur == 1, c, t)
    # ── ışık: gölge haritaları ──
    kutu = 1.6                                                                                 # evin çevresinde gölge alan pay (yarıçapın katı)
    yar = np.linalg.norm(K.max(0) - K.min(0)) / 2
    ilgi = np.linalg.norm(nokta[..., :2] - orta[:2].astype(np.float32), axis=-1) < yar * kutu * 1.25
    Q, NQ, NI = nokta[ilgi], nrm[ilgi], nrm_i[ilgi]
    golgeci = P[(TUR != 2) & (TUR != 3)]
    n_h = 1100
    def gorunur(yon):
        yon, s_, u_ = _eksen(yon)
        m = n_h / (2 * yar * 1.08)
        gx, gy, gz = ((golgeci - orta) @ s_) * m + n_h / 2, ((golgeci - orta) @ u_) * m + n_h / 2, (golgeci - orta) @ yon
        zz, _ = _tara(gx, gy, gz, n_h, n_h, False)
        d = (Q + NQ * np.float32(0.04) - orta.astype(np.float32))
        ix = (d @ s_.astype(np.float32) * m + n_h / 2).astype(np.int32)
        iy = (d @ u_.astype(np.float32) * m + n_h / 2).astype(np.int32)
        ic = (ix >= 0) & (ix < n_h) & (iy >= 0) & (iy < n_h)
        return ~ic | (zz[iy.clip(0, n_h - 1), ix.clip(0, n_h - 1)] <= d @ yon.astype(np.float32) + 0.012)
    g0, gs, gu = _eksen(GUNES_YONU)
    gunesler = [g0 + gs * r_ * math.cos(a_) + gu * r_ * math.sin(a_)
                for i in range(gunes) for r_, a_ in [(0.035 * math.sqrt((i + 0.5) / gunes), i * math.pi * (3 - math.sqrt(5)))]]
    kubbe = list(_kure(gok))
    gun = np.zeros(len(Q), np.float32)
    havuz = ThreadPoolExecutor(min(4, os.cpu_count() or 1))                                        # yönler sırayla toplanır: sonuç işlemci sayısına bağlı değil
    for v in havuz.map(gorunur, gunesler):
        gun += v
    gun *= np.clip(NI @ g0.astype(np.float32), 0, None) / gunes
    S, top = np.zeros(len(Q), np.float32), 0.0
    for yon, v in zip(kubbe, havuz.map(gorunur, kubbe)):
        agirlik = 0.55 + 0.45 * yon[2]
        S += v * np.clip(NI @ yon.astype(np.float32), 0, None) * agirlik
        top += yon[2] * agirlik
    havuz.shutdown()
    S /= top
    yansi = 0.5 * (1 - NQ[:, 2]) * 0.30                                                          # yerden yansıyan ışık (düşey yüzler ve saçak altı)
    isik = np.ones(tur.shape + (3,), np.float32)
    isik[ilgi] = gun[:, None] * np.float32([1.00, 0.95, 0.86]) * 0.92 + (S[:, None] * 0.70 + yansi[:, None] * (0.4 + 0.6 * S[:, None])) * np.float32([0.94, 0.98, 1.06])
    goruntu = renk * isik * koyu[..., None]
    # cam: gök yansıması (yukarıya doğru açılır) + hafif parlama
    cam = tur == 2
    if cam.any():
        yans = isin / np.linalg.norm(isin, axis=-1, keepdims=True)
        yans = yans - 2 * np.einsum("ijk,ijk->ij", yans, nrm)[..., None] * nrm
        gokk = np.clip(yans[..., 2] * 0.9 + 0.45 + 0.10 * np.sin(nokta[..., 2] * 2.2 + nokta[..., 0] * 1.3 + nokta[..., 1] * 1.3), 0, 1)[..., None]
        ayna = _lin((0.42, 0.51, 0.60)) * (1 - gokk) + _lin((0.80, 0.89, 0.96)) * gokk
        goruntu = np.where(cam[..., None], (0.35 * goruntu + 0.65 * ayna) * (0.45 + 0.55 * np.clip(isik.mean(-1, keepdims=True), 0, 1)), goruntu)
    # yer: sayfa beyazı, yalnız gölge; uzakta beyaza döner
    yer = ~ev
    if yer.any():
        k = np.clip(isik.mean(-1) / (0.92 * g0[2] * 0.9367 + 0.70 * 0.9933), 0, 1)
        uz = np.linalg.norm(nokta[..., :2] - orta[:2].astype(np.float32), axis=-1) / yar
        solma = np.clip((uz - 1.15) / 0.75, 0, 1)
        kx, ky = np.minimum(np.arange(w) + 0.5, w - np.arange(w) - 0.5) / (0.07 * w), np.minimum(np.arange(h) + 0.5, h - np.arange(h) - 0.5) / (0.07 * h)
        k = 1 - (1 - k) * 0.80 * (1 - solma) * np.clip(kx, 0, 1)[None, :].astype(np.float32) * np.clip(ky, 0, 1)[:, None].astype(np.float32)     # gölge resmin kenarında kesilmez
        goruntu = np.where(yer[..., None], k[..., None] * (1 - (1 - np.float32([0.965, 0.975, 1.0])) * np.clip((1 - k) * 2, 0, 1)[..., None]), goruntu)
    resim = np.clip(goruntu, 0, None)
    resim = np.where(yer[..., None], resim, resim * (1 + resim / 2.6) / (1 + resim * 0.85) * 1.13)       # parlaklık eğrisi (yalnız ev)
    resim = np.clip(resim, 0, 1) ** (1 / 2.2)
    resim *= 1 - _kenar(it, nokta, nrm, tur, kat)[..., None] * 0.55
    im = Image.fromarray((np.clip(resim, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((en, int(en / oran)), Image.LANCZOS)
    yol = Path(yol); yol.parent.mkdir(parents=True, exist_ok=True)
    im.save(yol)
    return yol


def _cati_yuzu(nokta, nrm, renk, cati, c: dict, t: dict):
    """Çatı piksellerine kaplama hadvesi, mahya/kırma sacı ve vadi çizgisi: (renk, ışık normali, koyuluk çarpanı)."""
    nrm_i, koyu = nrm.copy(), np.ones(nrm.shape[:2], np.float32)
    kap = kaplama(t)
    if kap not in G["hadve"]:
        raise ValueError(f"perspektif: {kap!r} çatı kaplamasının hadvesi `perspektif_sayfasi.gosterim.hadve`'de yazılı değil")
    ara, yuk, tepe, taban = HADVE.get(kap, (None,) * 4)
    ust = cati & (nrm[..., 2] > 0.3)
    g0 = _eksen(GUNES_YONU)[0].astype(np.float32)
    XY = nokta[..., :2]
    kapali = np.zeros(cati.shape, bool)
    for e in c["kenarlar"]:                                                                   # mahya, kırma: düz sac; vadi: koyu oluk
        if e["tur"] not in ("mahya", "kirma", "vadi"):
            continue
        p, q = np.float32(e["p"]) / 100, np.float32(e["q"]) / 100
        b = float(np.linalg.norm(q - p))
        u = (q - p) / b
        d = XY - p
        boy, yan = d @ u, np.abs(d @ np.float32([-u[1], u[0]]))
        kanat = VADI_KANAT if e["tur"] == "vadi" else MAHYA_KANAT
        m = ust & (yan < kanat) & (boy > -kanat) & (boy < b + kanat)
        kapali |= m
        if e["tur"] == "vadi":
            koyu[m] *= 0.62 + 0.30 * (yan[m] / kanat)
        else:
            koyu[m] *= np.where(yan[m] > kanat - 0.016, 0.62, 1.22)
    if ara:
        for dz in c["duzlemler"]:
            ux, uy = dz["yukari"]
            n = np.float32([-ux * dz["egim"], -uy * dz["egim"], 1]); n /= np.linalg.norm(n)
            m = ust & ~kapali & (nrm @ n > 0.9999)
            if not m.any():
                continue
            dik = np.float32([-uy, ux, 0])
            s = nokta[m] @ dik
            s0 = min(-uy * k[0] / 100 + ux * k[1] / 100 for k in dz["plan"])
            f = (s - s0) % ara - ara / 2                                                         # hadvenin ekseninden uzaklık
            yanak = (taban - tepe) / 2
            ab = np.abs(f)
            flank = (ab > tepe / 2) & (ab < taban / 2)
            ni = np.broadcast_to(n, f.shape + (3,)).copy()
            eg = np.sign(f[flank])[:, None] * dik * (yuk / yanak) * 0.55 + n
            ni[flank] = eg / np.linalg.norm(eg, axis=1, keepdims=True)
            nrm_i[m] = ni
            gl = float(g0 @ dik) / max(float(g0 @ n), 0.05)                                      # hadvenin kendi gölgesi: güneşin ters yanında
            gol = yuk * abs(gl)
            golgeli = (f * np.sign(gl) < -taban / 2) & (f * np.sign(gl) > -taban / 2 - gol) if gol > 0.002 else np.zeros(f.shape, bool)
            k = np.ones(f.shape, np.float32); k[golgeli] = 0.72
            koyu[m] *= k
    return renk, nrm_i, koyu


def _benek_sil(it, nokta, N, P):
    """İki duvarın birleştiği çizgide, yüzle aynı düzleme değen iç uç yüzünden sızan tek pikseller: iki yanındaki yüz aynıysa o yüz sayılır."""
    d = np.einsum("ij,ij->i", N, P[:, 0].astype(np.float32))
    for ek in (0, 1):
        a, b, o = ((slice(None, -2),), (slice(2, None),), (slice(1, -1),)) if ek == 0 else ((slice(None), slice(None, -2)), (slice(None), slice(2, None)), (slice(None), slice(1, -1)))
        ia, ib, io = it[a], it[b], it[o]
        k = np.nonzero((ia >= 0) & (ib >= 0) & (io >= 0) & (io != ia) & (io != ib))
        na, nb, no = N[ia[k]], N[ib[k]], N[io[k]]
        uz = np.abs(np.einsum("ij,ij->i", nokta[o][k], na) - d[ia[k]])
        m = (np.einsum("ij,ij->i", na, nb) > 0.999) & (np.einsum("ij,ij->i", na, no) < 0.9) & (uz < 0.012)
        yeni = io.copy(); yeni[tuple(q[m] for q in k)] = ia[k][m]
        it = it.copy(); it[o] = yeni
    return it


def _kenar(it, nokta, nrm, tur, kat: int):
    """Biçimi okutan ince kenar çizgisi: yüzeyin düzlemi ya da yönü değişen yerler (aynı düzlemde, bakış ne kadar yatık olursa olsun, çizgi yok)."""
    k = np.zeros(it.shape, bool)
    for ek in (0, 1):
        onceki, sonraki = (slice(None, -1), slice(None)) if ek == 0 else (slice(None), slice(None, -1)), (slice(1, None), slice(None)) if ek == 0 else (slice(None), slice(1, None))
        ikisi_yer = (it[onceki] < 0) & (it[sonraki] < 0)
        fark = np.abs(np.einsum("ijk,ijk->ij", nokta[sonraki] - nokta[onceki], nrm[onceki])) > 0.03
        yon = np.einsum("ijk,ijk->ij", nrm[onceki], nrm[sonraki]) < 0.90
        degis = (fark | yon | (tur[onceki] != tur[sonraki])) & ~ikisi_yer
        k[onceki] |= degis
        if kat > 1:
            k[sonraki] |= degis
    return k.astype(np.float32)


def sayfa(t: dict, yol: Path, baslik: str | None = None, dpi: int = 200, **bakis) -> Path:
    """Teklif formunun 3. sayfası (yatay A4): üstte gölgeli perspektif ve çatı planı, altta dört görünüş. Üçü de aynı tanımdan:
    perspektif tanımın o anda yazılan IFC'sinden (koşu klasöründeki eski olabilir), çatı planı ve görünüşler `ciz_genel`'in kendi
    çizicilerinden; ölçü ve parça eklenmez."""
    import tempfile

    import matplotlib.pyplot as plt
    from PIL import Image

    from . import cati_genel, ciz_genel, ifc_genel, kural, sahne, yapi
    from .perspektif import ucgenle
    y, c = yapi.kur(t), cati_genel.cati_kur(t["cati"], kural.oku())
    S = sahne.sahne_kur(y, c)
    fig = plt.figure(figsize=(16.0, 11.08), dpi=dpi)
    with tempfile.TemporaryDirectory() as g:
        ifc = Path(g) / "ev.ifc"
        ifc_genel.Uretici(t, kural.oku(), t["kod"]).calistir(ifc)
        resim = Image.open(ciz(ucgenle(ifc)[1], t, c, Path(g) / "p.png", **bakis)).convert("RGB")
        resim.load()
    ax = fig.add_axes([0.0, 0.335, 0.645, 0.60])
    ax.imshow(resim); ax.axis("off"); ax.set_title("PERSPEKTİF", fontsize=9.5, weight="bold")
    ciz_genel.cati_plani_eksen(fig.add_axes([0.652, 0.375, 0.345, 0.56]), y, c, None, baslik="ÇATI PLANI", yazi_ayir=True)
    for i, taraf in enumerate(("on", "arka", "sol", "sag")):
        ciz_genel.gorunus_eksen(fig.add_axes([0.005 + 0.2475 * i, 0.03, 0.2425, 0.27]), S, taraf, t["kat_yuksekligi"])
    fig.suptitle(baslik or f"{t['kod']} · {t['ad']} · perspektif, çatı planı ve görünüşler", fontsize=12, weight="bold", x=0.02, y=0.985, ha="left")
    yol = Path(yol); yol.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(yol, facecolor="white")
    plt.close(fig)
    return yol
