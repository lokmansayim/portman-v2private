#!/usr/bin/env python3
"""Yapı Tanımı 0.5'ten yükleme listesi girdisi (metraj).

`../2026-10-03_yukleme/girdi_uret.py`'nin genel hali: dikdörtgen olmayan plan, farklı yükseklikte duvarlar (ek yapı, korkuluk),
çok düzlemli çatı. Geometriden gelenler: dış kaplama yüzleri, oda iç yüzleri ve boşlukları, tavan alanları, köşeler, duvar boyları,
çatı kenarları (saçak, mahya, kırma, vadi, alın, duvar dibi), kalkanlar, dere hatları, aşık sıraları, tavan omegası dizilimi, kaplama
dizilimi. Tanımdan gelenler: odaların işlevi, kapsam (alıcıya ait olanlar), çatı yöntemi ve kaplaması, renk (`renk`; teknik özelliklerden),
karkas modelindeki profil boyları ve et kalınlığından profil (`celik_modeli`; model verilmişse çelik ağırlığı oradan; `skp_profil.py`).
Hesap `../2026-10-03_yukleme/yukleme.py`'dedir.

Kullanım:
    python girdi_genel.py tanim.json --cikti klasor        # klasor/<kod>_girdi.json
    python girdi_genel.py tanim.json --dosya girdi.json
Aynı adlı, içeriği farklı bir dosya varsa üstüne yazılmaz (`--uzerine-yaz` ile yazılır): dondurulan girdi yanlışlıkla ezilmesin.
"""
from __future__ import annotations
from .toplam import sum  # noqa: A001 — 3.11 toplama sırası her Python sürümünde (İE-08 GM2; toplam.py)

import argparse
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from . import cati_genel, tavan_genel, yapi
from . import kural as kurallar_oku

BURADA = Path(__file__).resolve().parent
KAPLAMA_ADI = {"sandvic_panel": "sandviç panel", "tek_kat_panel": "tek kat panel", "osb_kiremit": "OSB + nem bariyeri + kiremit desen sac",
               "osb_trapez": "OSB + nem bariyeri + trapez sac", "trapez_sac": "trapez sac", "osb_shingle": "OSB + membran + shingle"}



def baslik_adi(t: dict, oturum_m2: float) -> str:
    """Başlıktaki "kod · ad" (çizim seti ve yükleme listesi). Müşteri projesinde (KT-xx) addaki m² koddan hesaplanan brüt oturumla
    yazılır, bayi paftasıyla aynı sayı (BK-09 M7; Görev 2: KT-02/03 başlığında 90 / 80 m², bayi PDF'inde 92 / 94). Model dosyası
    değişmez (D-07); katalog adları aynen. Müşteri projesinde sahibinin adı yazılıysa tarif yerine "kod · sahibinin adı · m²" yazılır,
    bayi paftasının başlığıyla aynı (D-33); adı yazılı olmayan modelin başlığı değişmez."""
    import re
    from .bayi_gorseli import musteri_projesi, sahip_adi
    ad = t["ad"]
    if musteri_projesi(t):
        if sahip := sahip_adi(t):
            return f"{t['kod']} · {sahip} · {oturum_m2:.0f} m²"
        ad = re.sub(r"\d+(?:[.,]\d+)?\s*m²", f"{oturum_m2:.0f} m²", ad, count=1)
    return f"{t['kod']} · {ad}"

def tr(v: float, n: int = 1) -> str:
    return f"{v:.{n}f}".replace(".", ",")


def sade(v: float) -> str:
    return tr(v).replace(",0", "")


def _acik_parcalar(k: dict) -> list[tuple[float, float, str | None]]:
    """Kirişin açık (duvarın içinde kalmayan) parçaları ve her parçanın bölgesi. `acik_bolgeler` verilmişse parça parça (bir kiriş hem
    verandada hem bir mahalin içinde olabilir: KT-02'de veranda kenarından mahale geçen kiriş), verilmemişse kirişin `bolge`si (eski tanımlar)."""
    bolgeler = k.get("acik_bolgeler") or [k.get("bolge")] * len(k["acik"])
    if len(bolgeler) != len(k["acik"]):
        raise SystemExit(f"Kirişin açık parçalarıyla bölgeleri uyuşmuyor: {k['ad']}")
    return [(lo, hi, b) for (lo, hi), b in zip(k["acik"], bolgeler)]


def cati_yontemi(ct: dict, kur: dict) -> str:
    """Çatı yöntemi: tanımda yazıyorsa o; yazmıyorsa çelik standardı kuralda yazıyorsa o (Lokman, 7 Ekim 2026 07:45: çelikte her zaman çatı ve
    tavan paneli), kural yoksa eski varsayılan (B: tavan omegası ve aşık)."""
    return ct.get("yontem") or (kur.get("celik_cati_yontemi") or {}).get("deger") or "omega_asik"


def _dizilim(c: dict, kur: dict, kaplama: str, uzat: bool = True) -> dict:
    """Kurallardaki ayarlarla kaplama dizilimi. Panel boyu uzatma kuralı (Lokman, 4 Ekim 2026 16:18): bir boy 1'er cm uzatılınca
    (en çok 3 cm) adet düşüyorsa ve kesim payı 1 cm olsa da aynı kalıyorsa uzun boy alınır; en uzun boydan başlanır."""
    kd = kur["kirma_cati_dizilim"]["deger"]
    anahtar = {"sandvic_panel": "sandvic_panel_kapatma_m", "tek_kat_panel": "tek_kat_panel_kapatma_m", "osb_kiremit": "kiremit_kapatma_m",
               "osb_trapez": "trapez_sac_kapatma_m", "trapez_sac": "trapez_sac_kapatma_m"}[kaplama]
    kapatma = kur[anahtar]["deger"] * 100
    tasma = kur["cati_kaplama_tasma_m"]["deger"] * 100
    pay = kd["kesim_payi_m"] * 100
    paylas = kaplama not in kd["artan_parca_kullanilmayan_kaplamalar"]
    # çatı paneli üstüne sandviç panel de aynı dizilime girer; düzlemlerin hepsi
    dz, kn = c["duzlemler"], c["kenarlar"]

    birlestirme = kur["cok_duzlemli_cati"]["deger"]["boy_birlestirme_m"] * 100

    def kos(boylar=None, p=pay):
        return cati_genel.dizilim(dz, kn, kapatma, tasma, p, paylas, boylar, boy_birlestirme=birlestirme)

    d = kos()
    yv_mm = (kur.get("panel_boyu_yuvarlama_mm") or {}).get("deger")
    if yv_mm and yv_mm > 1:     # Lokman, 7 Ekim 2026 07:45: panel boyu yukarı yuvarlanır (kuraldaki adıma; 10 mm). Kural yoksa mm'ye yukarı.
        adim = yv_mm / 10
        yuvarlanmamis = d["adet"]
        d = kos(sorted({round(math.ceil(b / adim - 1e-6) * adim, 4) for b in d["boylar_cm"]}))
        if d["adet"] > yuvarlanmamis:     # boy uzayınca adet artmamalı; artıyorsa dizilim gözden geçirilmeli (sessizce fazla panel yazılmasın)
            raise SystemExit(f"Panel boyları {yv_mm} mm'ye yukarı yuvarlanınca adet arttı ({yuvarlanmamis} → {d['adet']}); dizilim gözden geçirilmeli.")
    taban = dict(boylar=list(d["boylar_cm"]), adet=d["adet"], boy_adet=dict(d["boy_adet"]))
    uzatma = []
    uz = (kur.get("panel_boyu_uzatma") or {}).get("deger") or {}
    if uzat and uz.get("uygula"):
        boylar = list(d["boylar_cm"])
        sp = uz["saglamlik_kesim_payi_m"] * 100
        # Pay koşulu taban boylar için de aranır (kuralda `taban_icin_de`; 7 Ekim 2026): bu boylarla adet, kesim payı 1 cm'ye çıkınca artıyorsa
        # (pay ince) adedi artırmadan o artışı azaltan boy da adaydır. Anahtar kuralda yoksa eski davranış: yalnız adet düşüyorsa uzatılır.
        taban_icin_de = bool(uz.get("taban_icin_de"))
        for i in sorted(range(len(boylar)), key=lambda j: -boylar[j]):
            simdi_sp = kos(boylar, sp)["adet"] if taban_icin_de else d["adet"]
            ince = simdi_sp > d["adet"]        # yalnız `taban_icin_de` açıkken doğru olabilir
            adaylar = []
            for s in range(1, round(uz["en_cok_m"] / uz["adim_m"]) + 1):
                b2 = list(boylar)
                b2[i] = round(boylar[i] + s * uz["adim_m"] * 100, 4)
                n = kos(b2)["adet"]
                n_sp = kos(b2, sp)["adet"]
                if (n < d["adet"] and n_sp == n) or (ince and n == d["adet"] and n_sp < simdi_sp):
                    adaylar.append((n, n_sp, b2[i]))
            if adaylar:
                n, n_sp, yeni = min(adaylar)
                uzatma.append({"taban_boy_cm": boylar[i], "boy_cm": yeni, "taban_adet": d["adet"], "adet": n,
                               **({"neden": "adet" if n < d["adet"] else "pay", **({"taban_saglamlik_adet": simdi_sp, "saglamlik_adet": n_sp} if n == d["adet"] else {})}
                                  if taban_icin_de else {})})
                boylar[i] = yeni
                d = kos(boylar)
    d["taban"] = taban
    d["uzatma"] = uzatma
    d["kaplama"] = kaplama
    return d


def _renk(renk, kur: dict) -> dict:
    """Tanımdaki renkler (`renk`: {cati, sacak_alin, kaynak}); bilinmeyen anahtar hesabı durdurur (sessizce renksiz liste çıkmasın)."""
    beklenen = set(kur["renkli_kalemler"]["deger"])
    if not isinstance(renk, dict) or set(renk) - beklenen - {"kaynak"}:
        raise SystemExit(f"Tanımdaki `renk` alanı {{{', '.join(sorted(beklenen))}, kaynak}} anahtarlı bir sözlük olmalı.")
    return {a: v for a, v in renk.items() if a != "kaynak"}


YT_PAY = 5.0          # cm; yüksek tavan kutusunun mahalin net çizgisinden taşabileceği (kaplama payı)
YT_DUVAR = 25.0       # cm; alının iç yüzü ile kalkan çizgisi arasında en çok bir dış duvar
YT_UYARISI = ("yüksek tavan: o kısımda makas yerine çatı paneli gelir; karkas kuralı onu bölmez, çelik adedi makas satırında sayılır "
              "(kesin adet imalat paftasından)")


def yuksek_tavan_uygula(odalar: list[dict], tavanlar: list[dict], y: dict, c: dict, yontem: str) -> None:
    """Yüksek tavan (BK-170; tanımda `yuksek_tavanlar`): mahalin `kutu` kadar kısmında tavan düz değil, sırtı ortada iki yüzlü beşiktir
    (makas yerine çatı paneli). `sirt`: "x" ya da "y", sırtın uzandığı eksen; `egim`: yüzlerin eğimi. Düz tavana göre artan: iki alın
    üçgeni duvara, eğimli yüzün farkı tavana. Alının arkasındaki kalkanın üst penceresi o duvarın boşluğudur. Alçıpan çatı panelinin altına
    vidalanır: tavan omegası o kısma gitmez (`omegasiz_m2`); yöntem A'nın tavan paneline bu düşüm yoktur, durur. Kutunun içindeki baca
    kutudan düşülür, yüzü eğimli tavana kadar uzar. Odaları yerinde değiştirir."""
    if any(yt["sirt"] not in ("x", "y") for yt in tavanlar):
        raise SystemExit("Yüksek tavanın sırtı \"x\" ya da \"y\" olur (sırtın uzandığı eksen).")
    if tavanlar and yontem != "omega_asik":
        raise SystemExit("Yüksek tavan yalnız tavan omegası ve aşıklı çatıda hesaplanır; çatı panelli yöntemde tavan paneli düşülmüyor.")
    kutular = [box(*yt["kutu"]) for yt in tavanlar]
    if any(a.intersection(b).area > 1.0 for i, a in enumerate(kutular) for b in kutular[i + 1:]):
        raise SystemExit("Yüksek tavan kutuları üst üste geliyor; alan iki kez sayılırdı.")
    gorunen: list[int] = []                                                  # yüksek tavanın alnında kalan üst pencereler
    for yt, kutu in zip(tavanlar, kutular):
        x0, y0, x1, y1 = yt["kutu"]
        en, boy = ((x1 - x0), (y1 - y0)) if yt["sirt"] == "y" else ((y1 - y0), (x1 - x0))
        o = next((o for o in odalar if o["ad"] == yt["mahal"]), None)
        net = next((b["net"] for b in y["bolgeler"].values() if b["ad"] == yt["mahal"]), None)
        bacalar = [b["geo"] for b in y["duvarlar"] if b["sinif"] == "baca" and kutu.buffer(YT_PAY).contains(b["geo"])]
        acik = kutu.difference(unary_union(bacalar)) if bacalar else kutu
        if o is None or min(en, boy) <= 0 or yt["egim"] <= 0 or not net.buffer(YT_PAY).contains(acik):
            raise SystemExit(f"Yüksek tavan tanımla uyuşmuyor: {yt.get('mahal')!r} mahali yok ya da kutusu mahalin dışına taşıyor.")
        orta = (x0 + x1) / 2 if yt["sirt"] == "y" else (y0 + y1) / 2
        h = y["tanim"]["kat_yuksekligi"]
        tepe = h + en / 2 * yt["egim"]
        for i in range(5):                                                   # tavanın sırtı çatının altında kalır (yanlış eğim sessizce alan büyütmesin)
            s = (y0 + (y1 - y0) * (i + 0.5) / 5) if yt["sirt"] == "y" else (x0 + (x1 - x0) * (i + 0.5) / 5)
            q = (orta, s) if yt["sirt"] == "y" else (s, orta)
            ust = [dz["kot"](q) for dz in c["duzlemler"] if dz["cokgen"].buffer(0.5).contains(Point(q))]
            if not ust or tepe > min(ust) + YT_PAY:
                raise SystemExit(f"Yüksek tavan çatının üstüne çıkıyor: {yt['mahal']!r}, sırt kotu {tepe:.0f} cm; eğimi ya da kutusu yanlış.")
        alin = 2 * en * (en / 2 * yt["egim"]) / 2 / 1e4
        for g in bacalar:                                                    # bacanın düz tavanın üstünde kalan yüzü, ortasındaki tavan yüksekliğiyle
            alin += g.length * max(0.0, en / 2 - abs((g.centroid.x if yt["sirt"] == "y" else g.centroid.y) - orta)) * yt["egim"] / 1e4
        o["duvar_brut_m2"] = round(o["duvar_brut_m2"] + alin, 3)
        o["tavan_m2"] = round(o.get("tavan_m2", o["alan_m2"]) + acik.area / 1e4 * (math.hypot(1, yt["egim"]) - 1), 3)
        o["omegasiz_m2"] = round(o.get("omegasiz_m2", 0.0) + acik.area / 1e4, 3)
        (a0, a1), uclar = ((x0, x1), (y0, y1)) if yt["sirt"] == "y" else ((y0, y1), (x0, x1))
        for k in c["kalkanlar"]:
            if k["eksen"] == yt["sirt"] and min(abs(k["konum"] - u) for u in uclar) <= YT_DUVAR:
                kesit = Polygon([(a0, 0), (a1, 0), (a1, h), (orta, tepe), (a0, h)]).buffer(YT_PAY, join_style=2)
                icte = [p for p in k.get("pencereler", []) if min(p["kose"][1][0], a1) - max(p["kose"][0][0], a0) > YT_PAY]
                if tasan := [p["ad"] for p in icte if not kesit.contains(Polygon(p["kose"]))]:
                    raise SystemExit(f"Üst pencere yüksek tavanın alnına sığmıyor: {', '.join(tasan)}; yanı ya da tepesi tavandan taşıyor.")
                o["bosluk_m2"] += [round(p["alan_m2"], 4) for p in icte]
                gorunen += [id(p) for p in icte]
    if any("duvar_alan_m2" in p and id(p) not in gorunen for k in c["kalkanlar"] for p in k.get("pencereler", [])):
        raise SystemExit("Üst pencere duvar üstünün altına iniyor ama arkasında yüksek tavan yok: düz tavan pencereyi ortadan keserdi.")


def metraj(y: dict, c: dict, kur: dict) -> dict:
    celik_a = bool(kur.get("celik_cati_yontemi"))      # yöntem A'nın genel modeldeki düzeltmeleri bu kuralla birlikte gelir (bkz. `girdi`)
    t = y["tanim"]
    F = y["yuzler"]
    sinif = t["duvar_siniflari"]
    kat_h = t["kat_yuksekligi"] / 100
    ct = t["cati"]
    vk = kur["veranda_cercevesi"]["deger"]
    m: dict = {}
    # dış çizgi ve oturum
    hat = y["bolgeler"]["(dış)"]["net"].interiors
    cevre = unary_union([Polygon(h.coords) for h in hat])
    x0, y0, x1, y1 = cevre.bounds
    m["dis_olcu_cm"] = [x1 - x0, y1 - y0]
    m["oturum_m2"] = cevre.area / 1e4                    # bina alanı: kapalı kısım + veranda + açık sundurma (Lokman, 9 Ekim 2026 22:22: "evet girsin")
    kapali = [d for d in y["duvarlar"] if d["sinif"] in ("dis", "ic", "ek")]
    kd = t["yuz_kaplamalari"]["dis"]["kalinlik"]
    kx0, ky0 = min(d["kutu"][0] for d in kapali) - kd, min(d["kutu"][1] for d in kapali) - kd
    kx1, ky1 = max(d["kutu"][2] for d in kapali) + kd, max(d["kutu"][3] for d in kapali) + kd
    m["kapali_olcu_cm"] = [kx1 - kx0, ky1 - ky0]
    # dış kaplama yüzleri (Boardex): dikme hariç (dikme ve kiriş kaplaması kuraldaki çevreyle)
    dis_yuz = [f for f in F if f["kaplama"].startswith("dis") and f["sinif"] != "kolon"]
    inen = cati_genel.duvara_inen_pencereler(y, c)       # duvar üstünün altından başlayan üst pencere (BK-170): o parçası duvarın boşluğu
    for d_, p_, _, _ in inen:
        i_ = max((i for i, f in enumerate(dis_yuz) if f["duvar"] == d_["ad"] and f["uzun"]), key=lambda i: dis_yuz[i]["brut_m2"])
        dis_yuz[i_] = dict(dis_yuz[i_], net_m2=dis_yuz[i_]["net_m2"] - p_["duvar_alan_m2"])
    m["dis_yuzler"] = [{"duvar": f["duvar"], "sinif": f["sinif"], "bolge": f["bolge"], "boy_m": round(f["boy"] / 100, 4), "brut_m2": round(f["brut_m2"], 4),
                        "net_m2": round(f["net_m2"], 4), "bosluklar": [b["ad"] for b in f["bosluklar"]]} for f in dis_yuz]
    m["dis_brut_m2"] = sum(f["brut_m2"] for f in dis_yuz)
    m["dis_net_m2"] = sum(f["net_m2"] for f in dis_yuz)
    # dış boşluklar: yüz başına bir kez (iki yüzü de dışa bakan duvardaki geçit iki kez)
    bos: dict[str, dict] = {}
    for f in dis_yuz:
        for b in f["bosluklar"]:
            ac = next(a for a in y["acikliklar"] if a["ad"] == b["ad"])
            ad = {"pencere": ac.get("etiket") or f"{ac['en']}/{ac['yuk']}", "dis_kapi": "dış kapı", "ic_kapi": "iç kapı", "gecit": "geçit (kapısız)"}[ac["tur"]]
            e = bos.setdefault(ad + f"|{ac['en']}x{ac['yuk']}", {"ad": ad, "adet": 0, "en": ac["en"] / 100, "boy": ac["yuk"] / 100, "tur": ac["tur"]})
            e["adet"] += 1
    for d_, p_, a0_, a1_ in inen:                       # anahtar duvarla: iki kalkanın aynı adlı penceresi iki boşluktur
        bos[f"üst|{d_['ad']}|{p_['ad']}"] = {"ad": f"üst pencere {p_['etiket']} (duvardaki parçası)", "adet": 1, "en": (a1_ - a0_) / 100,
                                  "boy": round(p_["duvar_alan_m2"] / (a1_ - a0_) * 100, 4), "tur": "pencere", "ust_pencere": True}
    m["dis_bosluklar"] = list(bos.values())
    # bina dış duvarının çevresi: dışa (dış, veranda, ek) bakan yüzlerinin toplamı
    m["bina_cevre_m"] = sum(f["boy"] for f in dis_yuz if f["sinif"] == "dis") / 100
    # dikme ve kiriş kaplaması (kuraldaki çevrelerle), kalkanlar, bacanın çatı üstü
    dikmeler = [d for d in y["duvarlar"] if d["sinif"] == "kolon"]
    kiris_v = [k for k in t.get("kirisler", []) if any(b == "veranda" for _, _, b in _acik_parcalar(k))]
    m["kolon_kiris"] = []
    if dikmeler:
        m["kolon_kiris"].append({"ad": "veranda dikmesi", "adet": len(dikmeler), "cevre_m": vk["dikme_kaplama_cevresi_m"], "boy_m": dikmeler[0]["yukseklik"] / 100})
    if kiris_v:
        m["kolon_kiris"].append({"ad": "veranda kirişi", "adet": 1, "cevre_m": vk["kiris_kaplama_cevresi_m"],
                                 "boy_m": round(sum(hi - lo for k in kiris_v for lo, hi, b in _acik_parcalar(k) if b == "veranda") / 100, 3)})
    m["kalkanlar"] = [{"ad": k["ad"], "alan_m2": round(k["alan_m2"], 3)} for k in c["kalkanlar"]]
    baca = []
    for d in y["duvarlar"]:
        if d["sinif"] == "baca" and d.get("ust_kot"):
            bx0, by0, bx1, by1 = d["kutu"]
            orta = ((bx0 + bx1) / 2, (by0 + by1) / 2)
            dz = next((p for p in c["duzlemler"] if p["cokgen"].contains(Point(orta))), None)
            cati_kotu = dz["kot"](orta) if dz else t["kat_yuksekligi"]
            cev = 2 * ((bx1 - bx0) + (by1 - by0)) / 100
            kapak = (bx1 - bx0) * (by1 - by0) / 1e4 if kur["ek_yapi_ve_korkuluk"]["deger"].get("baca_ust_kapak") else 0.0      # üst yüz de kaplanır (gerçek liste)
            baca.append({"ad": d["ad"], "cevre_m": cev, "ust_kot_cm": d["ust_kot"], "cati_kotu_cm": round(cati_kotu, 1), "cati_ustu_m": round((d["ust_kot"] - cati_kotu) / 100, 3),
                         "alan_m2": round(cev * (d["ust_kot"] - cati_kotu) / 100 + kapak, 3), "ust_kapak_m2": round(kapak, 4), "boy_m": d["ust_kot"] / 100,
                         "catiyi_deler": bool(dz and dz.get("ust_yapi") != "cati_paneli")})
    m["baca"] = baca
    # veranda korkuluğunun üstü (kural `korkuluk_kaplamasi`, 0.17'den; önceki setlerde yok): alçak korkuluğun boyu × üst genişlik, dış cephe Boardex'ine eklenir.
    # İç ve dış yüzleri zaten dış cephe yüzlerinin içinde (kendi ölçüleriyle).
    kk = (kur.get("korkuluk_kaplamasi") or {}).get("deger")
    m["korkuluk_ustu"] = None
    if kk:
        if kk.get("malzeme") != "boardex":
            raise SystemExit(f"Kural `korkuluk_kaplamasi`: korkuluk kaplaması yalnız Boardex olarak hesaplanıyor; kuraldaki malzeme: {kk.get('malzeme')}")
        alcak = [d for d in y["duvarlar"] if d["sinif"] == "korkuluk" and yapi._yukseklik(d) < kk["alcak_korkuluk_en_cok_cm"]]
        if alcak and kk.get("ust_m"):
            kboy = sum(d["boy"] for d in alcak) / 100
            m["korkuluk_ustu"] = {"boy_m": round(kboy, 3), "en_m": kk["ust_m"], "alan_m2": round(kboy * kk["ust_m"], 4)}
    # mahaller
    odalar = []
    for b in y["bolgeler"].values():
        if b["sinif"] not in ("ic", "ek"):
            continue
        yz = [f for f in F if f["bolge"] == b["ad"] and f["kaplama"] == "ic"]
        kiris_m2 = sum((hi - lo) / 100 * vk["kiris_kaplama_cevresi_m"] for k in t.get("kirisler", []) for lo, hi, kb in _acik_parcalar(k) if kb == b["ad"])
        bosluk = []
        for f in yz:
            for bb in f["bosluklar"]:
                bosluk.append(round(bb["alan_m2"], 4))
        odalar.append({"ad": b["ad"], "sinif": b["sinif"], "tur": "yesil" if b.get("islak") else "beyaz", "cevre_m": round(b["cevre_m"], 3), "alan_m2": round(b["alan_m2"], 3),
                       "duvar_brut_m2": round(sum(f["brut_m2"] for f in yz) + kiris_m2, 3), "kiris_kaplamasi_m2": round(kiris_m2, 3), "bosluk_m2": bosluk,
                       "ic_kose": b["ic_kose"], "dis_kose": b["dis_kose"], "islev": b.get("islev", []),
                       "cati_paneli_altinda": any(dz.get("ust_yapi") == "cati_paneli" and dz["cokgen"].contains(b["net"].representative_point()) for dz in c["duzlemler"])})
    yuksek_tavan_uygula(odalar, t.get("yuksek_tavanlar", []), y, c, cati_yontemi(ct, kur))
    m["odalar"] = odalar
    veranda = [b for b in y["bolgeler"].values() if b["sinif"] == "veranda"]
    m["veranda_m2"] = sum(b["alan_m2"] for b in veranda)
    m["veranda_cevre_m"] = sum(b["cevre_m"] for b in veranda)
    # verandanın brüt ölçüsü (0.4'teki gibi dış ölçüyle): dış çizginin içinde, bina duvarlarının kaplanmış yüzlerine kadar;
    # verandayı çevreleyen korkuluk ve dikmeler brüt alanın içindedir
    m["veranda_brut_m2"], m["veranda_brut_cevre_m"], m["veranda_brut_geo"] = 0.0, 0.0, {}
    if veranda:
        diger_kutle = unary_union([g for d in y["duvarlar"] if d["sinif"] not in ("korkuluk", "kolon") for g in [d["geo"]] + d.get("_serit", [])])
    for b in veranda:
        if b.get("poligon"):
            brut = Polygon(b["poligon"])
        else:
            diger_mahal = unary_union([o["ham"] for o in y["bolgeler"].values() if o["sinif"] != "dis" and o is not b] or [Polygon()])
            kalan = cevre.difference(diger_kutle).difference(diger_mahal)
            nokta = b["net"].representative_point()
            brut = next(p for p in (kalan.geoms if kalan.geom_type == "MultiPolygon" else [kalan]) if p.contains(nokta))
        m["veranda_brut_m2"] += brut.area / 1e4
        m["veranda_brut_cevre_m"] += brut.length / 100
        m["veranda_brut_geo"][b["ad"]] = brut
    # çatısız veranda (tanımda `ortu: pergola | acik`; Ç8801, 10 Ekim 2026: görsellerde verandanın üstünde çatı yok, ahşap pergola var): tavanı
    # yoktur. Brüt ölçüsü ayrıca tutulur; tavan, tavan paneli, köşebent, tavan omegası ve çatı çeliğinin oturumu onu saymaz (`girdi`).
    # Bina alanına (oturum) girer: katalogdaki 88 m² verandayı içerir. Tanımda alan yoksa sözlük boş: eski hesap.
    m["catisiz_veranda"] = {ad: geo for ad, geo in m["veranda_brut_geo"].items() if yapi.catisiz(y["bolgeler"][ad])}
    # duvar boyları (karkas) ve panel adetleri
    grup = {}
    for d in y["duvarlar"]:
        g = grup.setdefault(d["sinif"], {"adet": 0, "boy_m": 0.0, "alan_m2": 0.0, "adlar": []})
        g["adet"] += 1
        g["boy_m"] += d["boy"] / 100
        g["alan_m2"] += d["boy"] / 100 * yapi._yukseklik(d) / 100
        g["adlar"].append(d["ad"])
    m["duvar_gruplari"] = {k: {"adet": v["adet"], "boy_m": round(v["boy_m"], 3), "ortalama_yukseklik_m": round(v["alan_m2"] / v["boy_m"], 3), "adlar": v["adlar"]} for k, v in grup.items()}
    # ek yapının (müştemilat) oturumu: kendi duvarlarının dış ölçüsüyle, binanın dış yüzüne kadar
    ek_d = [d for d in y["duvarlar"] if d["sinif"] == "ek"]
    bina_d = [d for d in y["duvarlar"] if d["sinif"] == "dis"]
    m["ek_oturum_m2"] = 0.0
    if ek_d:
        from shapely.geometry import box as _box
        ek_kutu = _box(min(d["kutu"][0] for d in ek_d) - kd, min(d["kutu"][1] for d in ek_d) - kd, max(d["kutu"][2] for d in ek_d) + kd, max(d["kutu"][3] for d in ek_d) + kd)
        bina_kutu = _box(min(d["kutu"][0] for d in bina_d) - kd, min(d["kutu"][1] for d in bina_d) - kd, max(d["kutu"][2] for d in bina_d) + kd, max(d["kutu"][3] for d in bina_d) + kd)
        m["ek_oturum_m2"] = ek_kutu.difference(bina_kutu).area / 1e4
    ek_yuz = [f for f in dis_yuz if f["sinif"] == "ek"]
    m["ek_cevre_m"] = sum(f["boy"] for f in ek_yuz) / 100
    m["ek_ortalama_yukseklik_m"] = (sum(f["brut_m2"] for f in ek_yuz) / m["ek_cevre_m"]) if ek_yuz else 0.0
    # iç duvar boyu: 0.4'teki ölçüyle (kaplanmış iç duvar kütlesinin alanı ÷ kaplanmış kalınlık; birleşimler bir kez, öteki duvarların
    # kaplanmış yüzleri arasında). Karkas boylarının toplamından kaplama kalınlıkları kadar kısadır.
    ic_duvar = [d for d in y["duvarlar"] if d["sinif"] == "ic"]
    m["ic_boy_m"] = 0.0
    if ic_duvar:
        ic_kutle = unary_union([g for d in ic_duvar for g in [d["geo"]] + d.get("_serit", [])])
        t_ic = t["yuz_kaplamalari"][sinif["ic"]["yuz"]["ic"]]["kalinlik"]
        # öteki duvarlar, iç kaplamalarıyla (iç duvarın ucu dış duvarın kaplanmış yüzünde biter)
        oteki = unary_union([d["geo"].buffer(t["yuz_kaplamalari"][sinif[d["sinif"]]["yuz"].get("ic", sinif["ic"]["yuz"]["ic"])]["kalinlik"], join_style=2)
                             for d in y["duvarlar"] if d["sinif"] != "ic"])
        ti = ic_duvar[0]["kalinlik"] + 2 * t_ic
        m["ic_boy_m"] = ic_kutle.difference(oteki).area / ti / 100
        m["ic_karkas_boyu_m"] = sum(d["boy"] for d in ic_duvar) / 100
    # dış cephe nem bariyeri: yalnız duvarlar (bina dış duvarının ve ek yapı duvarlarının dışa bakan net yüzleri); gerçek listedeki gibi ayrı ayrı
    m["nem_bariyeri"] = [{"ad": ad, "alan_m2": round(sum(f["net_m2"] for f in dis_yuz if f["sinif"] == snf), 3)}
                         for snf, ad in (("dis", "bina"), ("ek", "ek yapı")) if any(f["sinif"] == snf for f in dis_yuz)]
    # yalıtım: yalıtımlı sınıfların duvarları (bina dış duvarı ve iç duvar)
    yal_dis = [f for f in dis_yuz if sinif[f["sinif"]].get("yalitim")]
    yal_bos = sum(a["alan_m2"] for a in y["acikliklar"] if sinif[y["adli"][a["duvar"]]["sinif"]].get("yalitim"))
    yal_bos += sum(p_["duvar_alan_m2"] for d_, p_, _, _ in inen if sinif[d_["sinif"]].get("yalitim"))
    m["yalitim"] = {"dis_brut_m2": sum(f["brut_m2"] for f in yal_dis), "ic_brut_m2": m["ic_boy_m"] * kat_h, "bosluk_m2": yal_bos}
    # OSB takviyesi (dolap ve TV ünitesi gelen duvarlar; tanımda yazılıysa): her duvarın o odaya bakan yüzünün tamamı
    ot = t.get("osb_takviye")
    m["osb_takviye"] = None
    if ot:
        satir = []
        for dv in ot["duvarlar"]:
            yz = [f for f in F if f["bolge"] == dv["mahal"] and f["duvar"] == dv["duvar"] and f["uzun"] and f["kaplama"] == "ic"]
            if not yz:
                raise SystemExit(f"OSB takviyesi: {dv['mahal']} mahalinin {dv['duvar']} duvarına bakan yüzü yok.")
            # duvar yüzünün tamamı: aynı doğrultuda ve bitişik, başka bir duvarın ucuna ait yüz parçaları da (L birleşimde köşe) sayılır
            for f in list(yz):
                d0 = y["adli"][f["duvar"]]
                c0 = yapi._kenar(d0["kutu"], f["kenar"])[1]
                for o in F:
                    if o["bolge"] != dv["mahal"] or o is f or o in yz or o["eksen"] != f["eksen"] or o["kenar"] != f["kenar"] or o["kaplama"] != "ic":
                        continue
                    c1 = yapi._kenar(y["adli"][o["duvar"]]["kutu"], o["kenar"])[1]
                    bitisik = any(abs(a1 - b0) < 0.01 or abs(b1 - a0) < 0.01 for a0, a1 in f["araliklar"] for b0, b1 in o["araliklar"])
                    if abs(c0 - c1) < 0.01 and bitisik:
                        yz.append(o)
            satir.append({"mahal": dv["mahal"], "duvar": dv["duvar"], "duvar_adi": dv.get("duvar_adi", dv["duvar"]), "neden": dv.get("neden"),
                          "boy_m": round(sum(f["boy"] for f in yz) / 100, 4), "brut_m2": sum(f["brut_m2"] for f in yz),
                          "bosluk_m2": round(sum(b["alan_m2"] for f in yz for b in f["bosluklar"]), 4)})
        m["osb_takviye"] = {"duvarlar": satir, "brut_m2": sum(x["brut_m2"] for x in satir), "bosluk_m2": sum(x["bosluk_m2"] for x in satir)}
        m["osb_takviye"]["net_m2"] = m["osb_takviye"]["brut_m2"] - m["osb_takviye"]["bosluk_m2"]
    # çatı
    top = c["kenar_toplam_cm"]
    sacaklar = [e for e in c["kenarlar"] if e["tur"] == "sacak"]
    asik_dz = [dz for dz in c["duzlemler"] if dz.get("ust_yapi") != "cati_paneli"]           # çatı paneli olan düzlemde aşık yok
    asik = {dz["ad"]: c["asik"][dz["ad"]] for dz in asik_dz} if "asik" in c else {}
    makasli = unary_union([dz["cokgen"] for dz in asik_dz]) if asik_dz else None
    panelli = [dz for dz in c["duzlemler"] if dz.get("ust_yapi") == "cati_paneli"]
    from . import ciz_genel
    inis, inis_sayim = ciz_genel.inis_kurali(c, kur, ct.get("sacak", 30))
    dusen = inis_sayim.get("alcak", 0)          # 0.18: alçak bir çatının üstüne düşen köşe; 0.19: yalnız küçük (tek inişli) alçak çatının üstündeki
    # çatı panelli çatının (ek yapı) kenarları: dere, saçak sacı, saçak omegası ve alın sacı yok; saçağı ve alınları Boardex ile kaplanır (gerçek liste)
    ep = kur["ek_yapi_ve_korkuluk"]["deger"]["cati_panelli_cati"]
    # 0.18 (`panel_cati_kenarlari`; Lokman, 10 Ekim 2026: veranda, sundurma ve müştemilat "o 5 görseldeki gibi"): saçakta dere (`cati_genel.dere_hatlari`)
    # ve özel büküm saçak sacı, yanlarda sundurma kapama; kenarda Boardex şeridi yok. Ek yapının (kapalı) saçağının ve yanlarının altı Boardex kalır.
    pk = (kur.get("panel_cati_kenarlari") or {}).get("deger")
    ek_var = any(o["sinif"] == "ek" for o in m["odalar"])
    adli_dz = {dz["ad"]: dz for dz in c["duzlemler"]}

    def panelli_mi(e):
        return adli_dz[e["duzlemler"][0]].get("ust_yapi") == "cati_paneli"

    alinlar = [e for e in c["kenarlar"] if e["tur"] == "alin"]
    sacak_sacli = [e for e in sacaklar if ep["sacak_saci"] or not panelli_mi(e)]
    omegali = [e for e in sacaklar if ep["sacak_omegasi"] or not panelli_mi(e)]
    alin_sacli = [e for e in alinlar if ep["alin_saci"] or not panelli_mi(e)]
    panelli_kenar = [e for e in sacaklar + alinlar if panelli_mi(e)]
    sk = ep["sacak_kaplamasi"]
    if pk:
        kb = pk["ek_yapi" if ek_var else "acik_alan"]["kenar_boardex"]
        kaplama_eni = [sk["alt_m"]] if kb == "yalniz_alt" else ([sk["yuz_m"], sk["alt_m"]] if kb else [])
    dere = c["dere"]
    dibi: dict[str, float] = {}
    for e in c["kenarlar"]:
        if e["tur"] == "duvar_dibi":
            yapi_ad = "ek yapı" if panelli_mi(e) else "bina"
            dibi[yapi_ad] = dibi.get(yapi_ad, 0.0) + e["boy"] / 100
    m["cati"] = {
        "yuzey_m2": c["yuzey_m2"], "plan_m2": c["plan_m2"], "makasli_plan_m2": makasli.area / 1e4 if makasli is not None else 0.0,
        "duzlemler": [{"ad": dz["ad"], "egim": dz["egim"], "plan_m2": round(dz["plan_m2"], 3), "yuzey_m2": round(dz["yuzey_m2"], 3),
                       "egimli_boy_m": round(dz["acilim"].bounds[3] / 100, 4), "ust_yapi": dz.get("ust_yapi", "makas")} for dz in c["duzlemler"]],
        "sacak_kenarlari_m": [round(e["boy"] / 100, 4) for e in sacaklar], "sacak_m": top.get("sacak", 0) / 100,
        # iniş kuralındaki cephe boyu: dere hattından, çatının dış köşesinde biten uçlardaki saçak payı düşülür (dikdörtgen kırma çatıda cephenin kendisi)
        "cephe_kenarlari_m": [round(h["cephe"] / 100, 4) for h in dere["hatlar"]],
        "dere": {"boy_m": round(dere["boy"] / 100, 4), "hatlar_m": [round(h["boy"] / 100, 4) for h in dere["hatlar"]], "uc": dere["uc"], "serbest_uc": dere["serbest_uc"]},
        "sacak_saci_kenarlari_m": [round(e["boy"] / 100, 4) for e in sacak_sacli],
        "sacak_omegasi_cephe_m": [round(cati_genel.sacak_cephesi(e, c["kenarlar"], ct.get("sacak", 30)) / 100, 4) for e in omegali],
        "alin_sacli_m": sum(e["boy"] for e in alin_sacli) / 100, "alin_sacli_kenarlar_m": [round(e["boy"] / 100, 4) for e in alin_sacli],
        "ek_cati": ({"sacak_m": round(sum(e["boy"] for e in panelli_kenar if e["tur"] == "sacak") / 100, 4),
                     "alin_m": round(sum(e["boy"] for e in panelli_kenar if e["tur"] == "alin") / 100, 4),
                     "kaplama_m2": round(sum(e["boy"] for e in panelli_kenar) / 100 * (sum(kaplama_eni) if pk else sk["yuz_m"] + sk["alt_m"]), 4),
                     "kaplama_eni_m": kaplama_eni if pk else [sk["yuz_m"], sk["alt_m"]]} if panelli_kenar and not ep["sacak_saci"] else None),
        # 0.18: tek eğimli çatı panelli çatının saçağı (özel büküm saçak sacı) ve yanları (sundurma kapama)
        **({"panel_kenari": {"sacak_m": round(sum(e["boy"] for e in panelli_kenar if e["tur"] == "sacak") / 100, 4),
                             "yan_m": round(sum(e["boy"] for e in panelli_kenar if e["tur"] == "alin") / 100, 4),
                             "yapi": "ek_yapi" if ek_var else "acik_alan"}} if pk and panelli_kenar else {}),
        "duvar_dibi": [{"yapi": ad, "boy_m": round(boy, 4)} for ad, boy in dibi.items()],
        "baca_cevresi_m": round(sum(b["cevre_m"] for b in baca if b["catiyi_deler"]), 4),
        # saçak yüzü (yöntem A): saçak kenarı × (topuk + çatı panelinin eğimdeki düşey ölçüsü)
        "sacak_yuzu_m2": sum(e["boy"] / 100 * (ct.get("topuk", 10) + ct.get("panel_kalinligi", 8) * next(d for d in c["duzlemler"] if d["ad"] == e["duzlemler"][0])["kok"]) / 100
                             for e in sacaklar if not (celik_a and panelli_mi(e))),      # çatı panelli ek yapının saçağı ek yapının satırındadır
        "mahya_m": top.get("mahya", 0) / 100, "kirma_m": top.get("kirma", 0) / 100, "vadi_m": top.get("vadi", 0) / 100,
        "alin_m": top.get("alin", 0) / 100, "duvar_dibi_m": top.get("duvar_dibi", 0) / 100, "ust_kenar_m": top.get("ust", 0) / 100,
        "kenarlar": [{"tur": e["tur"], "duzlemler": e["duzlemler"], "boy_m": round(e["boy"] / 100, 4)} for e in c["kenarlar"]],
        "asik_siralari": {ad: [{"t_cm": round(s["t"], 1), "boy_m": round(s["boy"] / 100, 3), "tur": s["tur"]} for s in sr] for ad, sr in asik.items()},
        "asik_boyu_m": sum(s["boy"] for sr in asik.values() for s in sr) / 100,
        "inis_noktalari": [[round(p[0], 1), round(p[1], 1), p[2]] for p in inis],
        "kose_adedi": sum(1 for p in inis if p[2] == "kose"),
        # 0.18: alçak bir çatının üstüne düşen, iniş konmayan köşe sayısı (paftanın notunda yazar)
        **({"inis_dusen": dusen} if dusen else {}),
        # 0.19: kısa derede tek iniş (Lokman, 10 Ekim 2026 11:39); kuralla düşen uç sayısı
        **({"inis_kisa_dere": inis_sayim["kisa_dere"]} if inis_sayim.get("kisa_dere") else {}),
        "dere_ucu_acik": None,
        "panelli_oturum_m2": sum(sum(b["alan_m2"] for b in y["bolgeler"].values() if b["sinif"] != "dis" and dz["cokgen"].contains(b["net"].representative_point())) for dz in panelli),
        "panelli_plan_m2": sum(dz["plan_m2"] for dz in panelli),
    }
    # çatı panelli çatının örttüğü açık alanlar (veranda, sundurma), dış ölçüyle. KT-03 (9 Ekim 2026; proje notu 7: "Veranda ve sundurma
    # çatıları tek eğimli panel olacak"): ek yapı yokken bu alanlar çatı panelinin satırına yazılır, kenar kaplaması bina Boardex'ine girer (`girdi`).
    m["panelli_veranda"] = [{"ad": ad, "alan_m2": round(geo.area / 1e4, 4)} for ad, geo in m["veranda_brut_geo"].items()
                            if any(dz["cokgen"].contains(geo.representative_point()) for dz in panelli)]
    # çatının bağlı olduğu ölçüler (şilte kuralı): makaslı çatının boyu ve binanın eni
    if makasli is not None:
        mx0, my0, mx1, my1 = makasli.bounds
        ana = max(asik_dz, key=lambda dz: dz["plan_m2"])
        mahya_y = abs(ana["yukari"][0]) > 0.5                 # ana düzlem x yönünde yükseliyorsa mahya y boyunca
        m["cati"]["cati_boyu_m"] = ((my1 - my0) if mahya_y else (mx1 - mx0)) / 100
        bina = [d for d in y["duvarlar"] if d["sinif"] == "dis"]
        bx0, by0 = min(d["kutu"][0] for d in bina) - kd, min(d["kutu"][1] for d in bina) - kd
        bx1, by1 = max(d["kutu"][2] for d in bina) + kd, max(d["kutu"][3] for d in bina) + kd
        m["cati"]["bina_eni_m"] = ((bx1 - bx0) if mahya_y else (by1 - by0)) / 100
        m["bina_olcu_cm"] = [bx1 - bx0, by1 - by0]
        # şilte formülünün (çatı boyu × bina eni) dikdörtgeninde kalan çatısız veranda (Ç8801): orada tavan yok, şilte de yok
        if m["catisiz_veranda"]:
            from shapely.geometry import box as _box
            m["cati"]["silte_dusulen_m2"] = sum(geo.intersection(_box(bx0, by0, bx1, by1)).area for geo in m["catisiz_veranda"].values()) / 1e4
    kaplama = ct.get("kaplama", kur["baz_paket_cati_kaplamasi"]["deger"])
    # OSB'li kaplamalar (D-98, BK-33): kural kitabının `genel_osbli_kaplama` anahtarında yazılı olanlar. Anahtar yoksa (eski kural setleri) eski davranış.
    # Kodu yazılmamış bir kaplamayı kitaba eklemek planı geçirmez (liste sessizce eksik çıkmasın): küme `yukleme.GENEL_OSBLI_KODDA`.
    from .yukleme import GENEL_OSBLI_KODDA, GENEL_DIZILIMSIZ
    osbli = [x for x in ((kur.get("genel_osbli_kaplama") or {}).get("deger") or {}) if x in GENEL_OSBLI_KODDA]
    if kaplama not in ("sandvic_panel", "tek_kat_panel") and kaplama not in osbli:
        adlar = ["sandviç panel", "tek kat panel"] + [KAPLAMA_ADI.get(x, x) for x in osbli]
        raise SystemExit(f"Genel model şimdilik yalnız {', '.join(adlar[:-1])} ve {adlar[-1]} kaplamasını hesaplar (tanımda: {KAPLAMA_ADI.get(kaplama, kaplama)}). "
                         "Öteki kaplamalar yalnız dikdörtgen kırma çatılı 0.4 hattında hesaplanır.")
    # levha olmayan kaplama (shingle, D-100) çatı açılımında dizilmez; liste yüzeyden sayar
    m["dizilim"] = None if kaplama in GENEL_DIZILIMSIZ else _dizilim(c, kur, kaplama)
    # tavan omegası dizilimi (yöntem B): tavan gözlerinde makaslara dik hatlar
    m["tavan_omegasi"], m["tavan_omegasi_uyarisi"] = None, None
    if cati_yontemi(ct, kur) == "omega_asik" and not t.get("yuksek_tavanlar"):      # dizilim yüksek tavanı bilmez (BK-170): alan kuralı
        try:
            m["tavan_omegasi"] = tavan_genel.omega_dizilimi(y, c, kur, {ad: geo for ad, geo in m["veranda_brut_geo"].items() if ad not in m["catisiz_veranda"]})
        except ValueError as e:      # dizilim yalnız `--sablon 2026` ile kullanılır; kurulamaması varsayılan hesabı (alan kuralı) engellemez
            m["tavan_omegasi_uyarisi"] = f"Tavan omegası dizilimi kurulamadı ({e}); alan kuralı kullanılır."
    # karkas modelindeki profil boyları (model verilmişse): grup grup toplam
    cm = t.get("celik_modeli")
    m["celik_modeli"] = ({ad: {"adet": len(v["paneller"]), "profil_boyu_m": round(sum(v["paneller"].values()), 3), "profil": v.get("profil")}
                          for ad, v in cm["gruplar"].items()} if cm else None)
    # karkas kuralı (İE-16 PR-3a; yalnız tanım isterse: `karkas: kural`): duvar panelleri, kolon ve kiriş kuraldan bölünür ve kurulur; profil
    # boyları `celik_modeli` biçiminde. Kuralın kapsamadığı gruplar (makas, çatı paneli, baca) motorun ortalamasıyla kalır.
    m["karkas"] = None
    if t["cati"].get("ara_paneli") is not None and t.get("karkas") != "kural":
        raise SystemExit("`cati.ara_paneli` karkas kuralı ister (tanımda `karkas: kural`).")
    if t.get("karkas") is not None:
        if t["karkas"] != "kural":
            raise SystemExit(f"Tanımdaki `karkas` yalnız \"kural\" olabilir; tanımda: {t['karkas']!r}.")
        if cm:
            raise SystemExit("Tanımda hem karkas modeli (`celik_modeli`) hem karkas kuralı (`karkas: kural`) var; biri seçilir.")
        from . import karkas
        kk_kural = karkas.oku()
        m["karkas"] = karkas.kur(y, t, kk_kural, cati_yontemi(t["cati"], kur))
        m["celik_modeli"] = karkas.gruplar(m["karkas"], y, t, kk_kural, kur["celik"]["profil_kg_m"]["deger"])
    # sigorta kutusundan kapalı kısmın en uzak köşesine kuş uçuşu mesafe: kutu, tanımda yeri yazmıyorsa binanın dış kapısında sayılır
    kutu_yeri = (t.get("elektrik") or {}).get("sigorta_kutusu")
    if kutu_yeri is None:
        giris = next((a for a in y["acikliklar"] if a["tur"] == "dis_kapi" and y["adli"][a["duvar"]]["sinif"] == "dis"), None)
        if giris:
            gd = y["adli"][giris["duvar"]]
            orta = (giris["a0"] + giris["a1"]) / 2
            kutu_yeri = (orta, (gd["kutu"][1] + gd["kutu"][3]) / 2) if gd["yon"] == "x" else ((gd["kutu"][0] + gd["kutu"][2]) / 2, orta)
    m["en_uzak_mesafe_m"] = None
    if kutu_yeri:
        koseler = [(d["kutu"][i], d["kutu"][j]) for d in kapali for i in (0, 2) for j in (1, 3)]
        m["en_uzak_mesafe_m"] = max(math.hypot(px - kutu_yeri[0], py - kutu_yeri[1]) for px, py in koseler) / 100
    return m


def bilgi_satirlari(y: dict, c: dict, m: dict, kur: dict) -> tuple[list[str], list[str]]:
    t = y["tanim"]
    ct = t["cati"]
    kap = t["yuz_kaplamalari"]
    ic_d = [d for d in y["duvarlar"] if d["sinif"] == "ic"]
    dis_d = [d for d in y["duvarlar"] if d["sinif"] == "dis"]
    pencere = [a for a in y["acikliklar"] if a["tur"] == "pencere"]
    ik = [a for a in y["acikliklar"] if a["tur"] == "ic_kapi"]
    dk = [a for a in y["acikliklar"] if a["tur"] == "dis_kapi"]
    kapali_net = sum(o["alan_m2"] for o in m["odalar"])
    levha = kur["levha_m2"]["boardex"]["deger"]
    ek = sum(x["adet"] * x["cevre_m"] * x["boy_m"] for x in m["kolon_kiris"]) + sum(k["alan_m2"] for k in m["kalkanlar"]) + sum(b["alan_m2"] for b in m["baca"])
    ek_cati = (m["cati"].get("ek_cati") or {}).get("kaplama_m2", 0.0)        # çatı panelli çatının saçak ve alın kaplaması (listede Boardex satırında)
    # kural seti 0.18'den beri (Lokman, 10 Ekim 2026: beş fotoğraftaki gibi) ek yapıda yalnız saçağın ve alınların altı Boardex; yüzü kapamayla
    ek_cati_adi = ("saçak ve alın altı" if ((kur.get("panel_cati_kenarlari") or {}).get("deger") or {}).get("ek_yapi", {}).get("kenar_boardex") == "yalniz_alt"
                   else "saçağı ve alnı")
    ku = (m.get("korkuluk_ustu") or {}).get("alan_m2", 0.0)                   # korkuluğun üstü (kural `korkuluk_kaplamasi`)
    sol = [
        f"Dış ölçü: {sade(m['dis_olcu_cm'][0])} × {sade(m['dis_olcu_cm'][1])} cm · oturum {tr(m['oturum_m2'], 2)} m² (veranda"
        + (" ve müştemilat" if any(o["sinif"] == "ek" for o in m["odalar"]) else "") + " dahil)",
        "Mahaller (kaplanmış yüzler arası): " + " · ".join(f"{o['ad']} {tr(o['alan_m2'])}" for o in m["odalar"]) + f" · veranda {tr(m['veranda_m2'])} m²"
        + (" (çatısız: " + ", ".join(sorted({yapi.ORTU_ADI[y["bolgeler"][ad]["ortu"]] for ad in m["catisiz_veranda"]})) + ")" if m["catisiz_veranda"] else "")
        + f" · kapalı net {tr(kapali_net)} m²",
        f"Duvar: karkas {sade(dis_d[0]['kalinlik'] * 10)} mm · dışta {sade(kap['dis']['kalinlik'])} cm, içte {tr(kap['ic']['kalinlik'], 2)} cm kaplama · yükseklik {t['kat_yuksekligi']} cm"
        + (" · " + ", ".join(f"{sinif_ad}: {v['adet']} panel" for sinif_ad, v in (("dış", (m["celik_modeli"] if m.get("karkas") else m["duvar_gruplari"]).get("dis")),
                                                                                ("iç", (m["celik_modeli"] if m.get("karkas") else m["duvar_gruplari"]).get("ic"))) if v)),
        (f"Pencereler: üst kot {sade(max(a['z1'] for a in pencere))} cm" if pencere else "Pencere yok")
        + (" · iç kapı boşlukları " + ", ".join(sorted({f"{a['en']} × {a['yuk']}" for a in ik})) if ik else "")
        + (" · dış kapı boşluğu " + ", ".join(sorted({f"{a['en']} × {a['yuk']}" for a in dk})) if dk else ""),
        f"Dış kaplama (Boardex): duvar yüzleri {tr(m['dis_brut_m2'])} − boşluk {tr(m['dis_brut_m2'] - m['dis_net_m2'])} + dikme, kiriş, kalkan ve baca {tr(ek)}"
        + (f" + korkuluk üstü {tr(ku)}" if ku else "")
        + (f" + çatı panelinin {ek_cati_adi} {tr(ek_cati)}" if ek_cati else "") + " = "
        f"{tr(m['dis_net_m2'] + ek + ek_cati + ku)} m² (fire hariç {math.ceil((m['dis_net_m2'] + ek + ek_cati + ku) / levha - 1e-9)} levha)",
    ]
    mc = m["cati"]
    egimler = " · ".join(f"{d['ad']} %{tr(d['egim'] * 100)}" for d in mc["duzlemler"])
    dz = m["dizilim"]
    sag = [
        f"Çatı: {ct.get('tip_adi') or ct['tip'].replace('besik_cumba', 'beşik + cumba').replace('kirma', 'kırma (dört omuz)')} · {len(mc['duzlemler'])} düzlem ({egimler})",
        f"Yöntem: {'B · tavan omegası ve aşık' if cati_yontemi(ct, kur) == 'omega_asik' else 'A · çatı ve tavan paneli'} · kaplama: {KAPLAMA_ADI.get(ct.get('kaplama', kur['baz_paket_cati_kaplamasi']['deger']), '—') + ('' if 'kaplama' in ct else ' (baz paket)')} · saçak {ct.get('sacak', 30)} cm · topuk {ct.get('topuk', 10)} cm",
        f"Çatı yüzeyi {tr(mc['yuzey_m2'])} m² (plan {tr(mc['plan_m2'])} m²) · mahya kotu {tr(max(k[2] for d in c['duzlemler'] for k in d['ucboyut']), 0)} cm (makas üstü)",
        f"Saçak {tr(mc['sacak_m'], 2)} m · mahya {tr(mc['mahya_m'], 2)} m · kırma {tr(mc['kirma_m'], 2)} m · vadi {tr(mc['vadi_m'], 2)} m · alın (kalkan kenarı) {tr(mc['alin_m'], 2)} m · duvar dibi {tr(mc['duvar_dibi_m'], 2)} m",
        ("Kaplama dizilimi: " + " · ".join(f"L {round(b * 10)}: {n}" for b, n in dz["boy_adet"].items()) + f" = {dz['adet']} {'panel' if ct.get('kaplama', kur['baz_paket_cati_kaplamasi']['deger']) in ('sandvic_panel', 'tek_kat_panel') else 'levha'}"
         f" ({sade(dz['kapatma_cm'])} cm kapatır)") if dz else
        f"Kaplama dizilimi yok: {KAPLAMA_ADI.get(ct.get('kaplama'), ct.get('kaplama'))} levha değil, çatı yüzeyinden sayılır ({tr(mc['yuzey_m2'])} m²)",
        "Kalkanlar: " + " · ".join(f"{k['ad']} {tr(k['alan_m2'], 2)} m²" for k in m["kalkanlar"]) if m["kalkanlar"] else "Kalkan yok",
        f"Dere inişi {len(mc['inis_noktalari'])} adet (dere hatlarının uçları; "
        + (f"boyu {sade(kur['inis']['deger']['orta_inis_esigi_m'])} m'yi geçen dere hattının ortası" if kur["inis"]["deger"].get("olcu") == "dere" else
           f"{sade(kur['inis']['deger']['orta_inis_esigi_m'])} m ve daha uzun cephenin ortası")
        + (f"; boyu {sade(kur['inis']['deger']['kisa_dere_tek_inis_m'])} m'yi geçmeyen derede tek iniş ({mc['inis_kisa_dere']} uç hariç)" if mc.get("inis_kisa_dere") else "")
        + ((f"; tek inişli küçük bir alçak çatının üstüne düşen {mc['inis_dusen']} köşe hariç" if kur["inis"]["deger"].get("alcak_cati_ustundeki_kose") == "kucuk_catida_yok"
            else f"; alçak bir çatının üstüne düşen {mc['inis_dusen']} köşe hariç") if mc.get("inis_dusen") else "") + ") · subasman ve merdiven çizilmedi · ölçüler cm",
    ]
    return sol, sag


def girdi(y: dict, c: dict, m: dict, kur: dict, kaynak: str) -> dict:
    t = y["tanim"]
    ct = t["cati"]
    sinif = t["duvar_siniflari"]
    kapsam = t.get("kapsam", {})
    kat_h = t["kat_yuksekligi"] / 100
    mc = m["cati"]
    dz = m["dizilim"]
    dk = kur["kapi_boslugu_m"]["dis"]["deger"]
    ik = kur["kapi_boslugu_m"]["ic"]["deger"]
    ev = kur["celik"]["et_kalinligi_varsayilan"]["deger"]
    yontem = cati_yontemi(ct, kur)
    # Yöntem A'nın genel modeldeki hesabı (çatı panelli ek yapı tavan ve çatı paneline, saçak yüzüne girmez) çelik standardı kuralıyla birlikte gelir
    # (`celik_cati_yontemi`; 7 Ekim 2026). Kural yoksa önceki hesap: eski kural setiyle eski çıktı.
    celik_a = bool(kur.get("celik_cati_yontemi"))
    kaplama = ct.get("kaplama", kur["baz_paket_cati_kaplamasi"]["deger"])
    gr = m["duvar_gruplari"]
    kural_k = bool(m.get("karkas"))                    # karkas kuralı: duvar paneli adetleri tanımdaki duvar sayısı değil, kuralın bölmesi
    if kural_k:
        gr = {s: (dict(v, adet=sum(x["adet"] for g_, x in m["celik_modeli"].items() if g_ in (("korkuluk", "giris_cercevesi") if s == "korkuluk" else (s,))))
                  if s in ("dis", "ic", "ek", "korkuluk") else v) for s, v in gr.items()}
    tahmin = t.get("duvar_panelleri") == "tahmin"          # duvarlar üretim paneli değil (katalog modeli): panel adedi kuraldan tahmin edilir
    en_cok = kur["celik"]["panel_boyu_en_cok_m"]["deger"]
    panel_tahmini = lambda snf: sum(math.ceil(d["boy"] / 100 / en_cok - 1e-9) for d in y["duvarlar"] if d["sinif"] == snf)
    et_notu = "panel adedi tahmin; gerçek adet karkas yerleşiminden gelir"
    # ek yapının (müştemilat) mahalleri `yapi` ile işaretlenir: listede kalemleri ayrı satırdır (gerçek listedeki gibi)
    odalar = [{**{k: o[k] for k in ("ad", "tur", "cevre_m", "alan_m2", "duvar_brut_m2", "bosluk_m2", "ic_kose", "dis_kose", "islev")},
               **({"kiris_kaplamasi_m2": o["kiris_kaplamasi_m2"]} if o["kiris_kaplamasi_m2"] else {}),
               **({"tavan_m2": o["tavan_m2"]} if "tavan_m2" in o else {}),          # yüksek tavan (BK-170): eğimli yüzün alanı
               **({"yapi": o["ad"]} if o["sinif"] == "ek" else {})} for o in m["odalar"]]
    veranda = [b for b in y["bolgeler"].values() if b["sinif"] == "veranda"]
    elektrik_odalar = [{"ad": o["ad"], "islev": o["islev"]} for o in odalar] + [{"ad": b["ad"], "islev": list(b.get("islev", ["veranda"]))} for b in veranda]
    ic_kapi = [a for a in y["acikliklar"] if a["tur"] == "ic_kapi"]
    dis_kapi = [a for a in y["acikliklar"] if a["tur"] == "dis_kapi"]
    uyari = []
    for a in ic_kapi:
        if [a["en"] / 100, a["yuk"] / 100] != ik:
            uyari.append(f"{a['ad']}: iç kapı boşluğu {a['en']} × {a['yuk']}; kural {round(ik[0] * 100)} × {round(ik[1] * 100)} (modeldeki ölçü kullanıldı)")
    for a in dis_kapi:
        if [a["en"] / 100, a["yuk"] / 100] != dk:
            uyari.append(f"{a['ad']}: dış kapı boşluğu {a['en']} × {a['yuk']}; kural {round(dk[0] * 100)} × {round(dk[1] * 100)} (modeldeki ölçü kullanıldı)")
    # kapı ve pencere kalemleri (kapsama göre). İç kapılar alıcıya aitse (`kapsam.ic_kapi`; KT-03, 9 Ekim 2026: teknik özellikler ve
    # açıklama 5) Melamin kapı satırı yazılmaz; boşluklar geometride kalır.
    kp = []
    for en, yuk, kanat in (sorted({(a["en"], a["yuk"], tuple(a.get("kanat", [a["en"] - 10, 200]))) for a in ic_kapi}, reverse=True)
                           if kapsam.get("ic_kapi", True) else []):
        n = sum(1 for a in ic_kapi if (a["en"], a["yuk"]) == (en, yuk))
        kp.append({"kalem": f"Melamin kapı ({kanat[0]}'lik kanat)", "boyut": f"{en} × {yuk}", "adet": n, "durum": "model",
                   "formul": "iç kapı sayısı; boşluk modeldeki çerçeveden" + ("" if [en / 100, yuk / 100] == ik else f" (kural {round(ik[0] * 100)} × {round(ik[1] * 100)} der)")})
    if kapsam.get("dis_kapi", True) and dis_kapi:
        kp.append({"kalem": "Kompozit çelik kapı", "boyut": "90 × 210", "adet": len(dis_kapi), "durum": "model", "formul": "dış kapı sayısı; ölçü gerçek listelerden"})
    if kapsam.get("pencere", True):
        say: dict[str, int] = {}
        for a in y["acikliklar"]:
            if a["tur"] == "pencere":
                say[a.get("etiket") or f"{a['en']}/{a['yuk']}"] = say.get(a.get("etiket") or f"{a['en']}/{a['yuk']}", 0) + 1
        kp += [{"kalem": ("PVC vasistas" if ad == "60/40" else "PVC pencere"), "boyut": ad, "adet": n, "durum": "model"} for ad, n in say.items()]
        kp += [{"kalem": "PVC üst pencere (kalkanda)", "boyut": p["etiket"], "adet": 1, "durum": "model"} for k in c["kalkanlar"] for p in k.get("pencereler", [])]   # BK-170
    # çelik. Karkas modeli verilmişse (`celik_modeli`) her grubun profil boyu ve profili (modelde okunan et kalınlığıyla) yazılır; ağırlık oradan
    # (kurallar: `celik.profil_kg_m`). Model varken tanımdaki her çelik grubu modelde olmalı, modeldeki her grup da kullanılmalı: eksik ya da
    # fazla grup hesabı durdurur (sessizce motorun ortalamasına dönülmez).
    cm = m.get("celik_modeli") or {}
    dis_birim = kur["celik"]["duvar_kg_m"]["deger"]["dis"]
    kg_m = kur["celik"]["profil_kg_m"]["deger"]
    kullanilan: set[str] = set()

    def model(grup: str, adet: int | None, tanim_profili: str | None, varsayilan: str | None = None) -> tuple[str, dict, str]:
        """Grubun profili, modeldeki profil boyu ve satır notuna eklenecek açıklama.
        Profilin önceliği: modelde okunan et → tanımda yazan → kuraldaki varsayılan. Tanım bir profil yazıyorsa modeldekiyle aynı olmalı."""
        if not cm or (kural_k and grup not in cm):      # karkas kuralının kapsamadığı grup: motorun ortalaması
            return tanim_profili or varsayilan, {}, ""
        if grup not in cm:
            raise SystemExit(f"Karkas modelinde '{grup}' grubu yok; tanımda bu grubun panelleri var (`celik_modeli.gruplar`).")
        kullanilan.add(grup)
        if adet is not None and cm[grup]["adet"] != adet:
            raise SystemExit(f"Karkas modeli ile tanım uyuşmuyor: {grup} grubunda modelde {cm[grup]['adet']}, tanımda {adet} panel var.")
        mp = cm[grup].get("profil")
        if tanim_profili and mp and tanim_profili != mp:
            raise SystemExit(f"Karkas modeli ile tanım uyuşmuyor: {grup} grubunun profili modelde {mp}, tanımda {tanim_profili}.")
        profil = mp or tanim_profili or varsayilan
        if kural_k:
            birim = {"birim_kg_m": cm[grup]["birim_kg_m"]} if "birim_kg_m" in cm[grup] else {}
            ek_not = ("; ağırlık karkas kuralının profil boyundan" + ("; birim ağırlık karkas kuralında türetilmiş" if birim else "") if profil in kg_m or birim
                      else f"; karkas kuralında profil boyu var ama {profil.replace('x', ' × ')} profilin birim ağırlığı kuralda yok: motorun ortalaması kullanıldı")
            return profil, {"profil_boyu_m": cm[grup]["profil_boyu_m"], **birim}, ek_not
        ek_not = ("; ağırlık modeldeki profil boyundan" if profil in kg_m else
                  f"; modelde profil boyu var ama {profil.replace('x', ' × ')} profilin birim ağırlığı kuralda yok: motorun ortalaması kullanıldı")
        return profil, {"profil_boyu_m": cm[grup]["profil_boyu_m"]}, ek_not

    ek_duvarlar = []
    if gr.get("ek"):
        prof, pbx, mn = model("ek", gr["ek"]["adet"], sinif["ek"]["profil"])
        ek_duvarlar.append({"ad": "Müştemilat duvar panelleri", "profil": prof, "birim_taraf": "dis" if prof in dis_birim else "ic",
                            "boy_m": round(m["ek_cevre_m"], 2), "yukseklik_m": round(m["ek_ortalama_yukseklik_m"], 3), "panel_adedi": gr["ek"]["adet"],
                            "not": ("boy: dışa bakan yüzlerin toplamı; panel adedi " + ("karkas kuralının bölmesinden" if kural_k else "modelden") + mn) if cm else
                                   "dış 80 × 45 × 0,8 için motorda birim ağırlık yok; iç duvarın 80 × 45 × 0,8 değeri kullanıldı (varsayım). Boy: dışa bakan yüzlerin toplamı; yükseklik ortalama",
                            **pbx})
    if gr.get("korkuluk"):
        # korkuluk sınıfındaki duvarlar profillerine göre ayrılır: alçak korkuluk (0,8) ve tam boy giriş çerçevesi (1,2) ayrı satır (gerçek listedeki gibi)
        kork = [d for d in y["duvarlar"] if d["sinif"] == "korkuluk"]
        profiller = sorted({d.get("profil") or sinif["korkuluk"]["profil"] for d in kork}, reverse=True)
        for tprof in profiller:
            dl = [d for d in kork if (d.get("profil") or sinif["korkuluk"]["profil"]) == tprof]
            boy = sum(d["boy"] for d in dl) / 100
            alan = sum(d["boy"] * yapi._yukseklik(d) for d in dl) / 1e4
            tam_boy = all(yapi._yukseklik(d) >= 200 for d in dl)
            ad = "Veranda korkuluğu ve giriş çerçevesi" if len(profiller) == 1 else ("Veranda duvarı (giriş çerçevesi)" if tam_boy else "Veranda korkuluğu")
            grup = "korkuluk" if len(profiller) == 1 or not tam_boy else "giris_cercevesi"
            n_k = cm[grup]["adet"] if kural_k else len(dl)
            prof, pbx, mn = model(grup, n_k, tprof)
            ek_duvarlar.append({"ad": ad, "profil": prof, "birim_taraf": "dis" if prof in dis_birim else "ic", "boy_m": round(boy, 2),
                                "yukseklik_m": round(alan / boy, 3), "panel_adedi": n_k,
                                "not": ("" if cm else "kural yok: duvarın birim ağırlığı yüksekliğe oranlandı (varsayım). ")
                                       + ", ".join(f"{d['ad']} {sade(d['boy'])} × {sade(yapi._yukseklik(d))}" for d in dl) + mn,
                                **pbx})
    if m["baca"] and cm and not (kural_k and "baca" not in cm):      # model: bacaların bütün panelleri tek grupta; tek satır
        nb = len(m["baca"])
        prof, pbx, mn = model("baca", 4 * nb, sinif["baca"]["profil"])
        cevre = sum(b["cevre_m"] for b in m["baca"])
        ek_duvarlar.append({"ad": "Baca karkası", "profil": prof, "birim_taraf": "dis" if prof in dis_birim else "ic", "boy_m": round(cevre, 2),
                            "yukseklik_m": round(sum(b["cevre_m"] * b["boy_m"] for b in m["baca"]) / cevre, 3), "panel_adedi": 4 * nb,
                            "not": ("dört dar panel" if nb == 1 else f"{nb} baca, dörder dar panel") + mn, **pbx})
    elif len(m["baca"]) > 1:   # modelsiz, birden çok baca (KT-03, 9 Ekim 2026): tek satır, modelli hesaptaki gibi
        nb = len(m["baca"])
        prof = sinif["baca"]["profil"]
        cevre = sum(b["cevre_m"] for b in m["baca"])
        ek_duvarlar.append({"ad": "Baca karkası", "profil": prof, "birim_taraf": "dis" if prof in dis_birim else "ic", "boy_m": round(cevre, 2),
                            "yukseklik_m": round(sum(b["cevre_m"] * b["boy_m"] for b in m["baca"]) / cevre, 3), "panel_adedi": 4 * nb,
                            "not": f"kural yok: duvarın birim ağırlığı bacaların çevresi ve boyuyla (varsayım); {nb} baca, dörder dar panel"})
    else:
        for b in m["baca"]:
            prof = sinif["baca"]["profil"]
            ek_duvarlar.append({"ad": "Baca karkası", "profil": prof, "birim_taraf": "dis" if prof in dis_birim else "ic", "boy_m": round(b["cevre_m"], 2), "yukseklik_m": round(b["boy_m"], 3),
                                "panel_adedi": 4, "not": "kural yok: duvarın birim ağırlığı bacanın çevresi ve boyuyla (varsayım); dört dar panel"})
    dikmeler = [d for d in y["duvarlar"] if d["sinif"] == "kolon"]
    # Kiriş satırı modeldeki "kiris" grubudur. Başka bir gruba yazılan kiriş (`celik_grubu`; ör. farklı et kalınlığındaki kiriş) o grubun
    # satırındadır (`celik_modeli.ek_satirlar`; KT-02, 9 Ekim 2026). Eski tanımlarda bütün kirişler "kiris" grubundadır.
    kirisler = [k for k in t.get("kirisler", []) if k.get("celik_grubu", "kiris") == "kiris"]
    makas = ct.get("makaslar") or {}
    # çatı karkas kuralında makas adedi yalnız kuraldan (İE-16 PR-3b): tanımdaki `cati.makaslar` (paftadan okunmuş) okunmaz; kural makas
    # kurmadıysa adet yok, çatı çeliği motorun ortalamasıyla ve uyarıyla. Çatı kuralı olmayan kural kopyasında (PR-3a) tanımdan.
    cati_k = m["karkas"]["cati"] if kural_k else None
    if cati_k is not None:
        makas_adedi = cm["makas"]["adet"] if "makas" in cm else None
        if makas_adedi is None:
            uyari.append("karkas kuralı: makas kurulmadı; çatı çeliği motorun ortalamasıyla (tanımdaki makas yerleri kuralda okunmaz)")
        elif t.get("yuksek_tavanlar"):
            uyari.append(YT_UYARISI)
    else:
        makas_adedi = sum(v.get("adet", 0) for v in makas.values()) or None
    dis_prof, dis_pb, dis_mn = model("dis", None if tahmin else gr["dis"]["adet"], sinif["dis"]["profil"])
    ic_prof, ic_pb, ic_mn = model("ic", None if tahmin else gr["ic"]["adet"], sinif["ic"]["profil"]) if gr.get("ic") else (None, {}, "")
    # dikme, kiriş, makas ve çatı panelinin profili tanımda yazmaz: model varsa modeldeki, yoksa kuraldaki varsayılan et kalınlığı
    dikme_prof, dikme_pb, _ = model("kolon", len(dikmeler), None, f"80x45x{ev['dikme']}") if dikmeler else (None, {}, "")
    kiris_prof, kiris_pb, _ = model("kiris", len(kirisler), None, f"80x45x{ev['kiris']}") if kirisler else (None, {}, "")
    makas_prof, makas_pb, _ = model("makas", makas_adedi, None, f"80x45x{ev['cati']}")
    # çatı panelli çatı: panel adedi düzlem düzlem (`cati_paneli_adedi`; yazmıyorsa düzlem başına 1). Ek yapı yokken (KT-03, 9 Ekim 2026) çatı paneli
    # açık alanları (veranda, sundurma) örter: satırın alanı onların dış ölçüyle alanı, kenar kaplaması bina Boardex'inde, tavan omegası onlarda yok
    # (KT-01'deki çatı panelli ek yapı gibi). Ek yapı varken hesap öncekiyle aynı.
    ek_adi = next((o["ad"] for o in m["odalar"] if o["sinif"] == "ek"), None)
    cp_adet = sum(dz.get("cati_paneli_adedi", 1) for dz in ct["duzlemler"] if dz.get("ust_yapi") == "cati_paneli")
    pv = [] if ek_adi else m["panelli_veranda"]
    pv_adi = " ve ".join(v["ad"].lower() for v in pv)
    pv_m2 = sum(v["alan_m2"] for v in pv)
    # veranda tavanı (Boardex ya da yeşil alçıpan): 0.18'de çatı panelli veranda ve sundurmanın tavanı çatının planıyla, saçağıyla (Lokman, 10 Ekim 2026)
    pk_ = (kur.get("panel_cati_kenarlari") or {}).get("deger")
    veranda_tavani = (m["veranda_brut_m2"] - pv_m2 + mc["panelli_plan_m2"]) if pk_ and pv and pk_["acik_alan"]["tavan"] == "cati_plani" else m["veranda_brut_m2"]
    # çatısız veranda (Ç8801): tavanı yok; tavan, tavan paneli, köşebent, tavan omegası ve çatı çeliğinin oturumundan düşülür (eski tanımlarda 0)
    cv = m["catisiz_veranda"]
    cv_m2 = sum(geo.area for geo in cv.values()) / 1e4
    cv_cevre = sum(geo.length for geo in cv.values()) / 100
    if cv:
        veranda_tavani -= cv_m2
    if kural_k and "cati_paneli" in cm and cm["cati_paneli"]["adet"] != cp_adet:   # kuralın bölmesi düzlemin biçimiyle bir parça fazla ya da eksik
        if all("cati_paneli_adedi" in dz for dz in ct["duzlemler"] if dz.get("ust_yapi") == "cati_paneli"):
            uyari.append(f"karkas kuralı: çatı paneli tanımda {cp_adet}, kuralın bölmesinde {cm['cati_paneli']['adet']} (düzlemin biçimi); kuralınki yazıldı")
        else:                                              # adet tanımda yazmıyor (kör proje): kuralın boy sınırından (İE-16 PR-3c)
            uyari.append(f"karkas kuralı: çatı paneli adedi tanımda yazmıyor (düzlem başına 1 sayılırdı); kuralın bölmesinde "
                         f"{cm['cati_paneli']['adet']}, kuralınki yazıldı")
        cp_adet = cm["cati_paneli"]["adet"]
    cp_prof, cp_pb, cp_mn = model("cati_paneli", cp_adet, None, f"80x45x{ev['cati']}") if mc["panelli_plan_m2"] else (None, {}, "")
    # karkas kuralının makas, yöntem A paneli kayıtları (İE-16 PR-3b): adet ve profil boyu kuraldan
    makas_notu = ""
    if kural_k and "makas" in cm:
        say = {}
        kalin_et = cm["makas_kalin"]["profil"].rsplit("x", 1)[-1] if "makas_kalin" in cm else None   # kalın makaslar ayrı satırda, notta sayılmaz
        for x in m["karkas"]["cati"]["makaslar"]:
            if kalin_et is None or x.get("et") != kalin_et:
                say[x["tur"]] = say.get(x["tur"], 0) + 1
        makas_notu = ", ".join(f"{n} {ad}" for tur, ad in (("makas", "tam"), ("kisa", "kısa"), ("capraz", "kırma çaprazı")) if (n := say.get(tur)))
    a_panelleri = {}
    if kural_k and yontem == "panel":
        for grup in ("ust_paneli", "tavan_paneli"):
            if grup in cm:
                prof, pbx, mn = model(grup, None, None, f"80x45x{ev['cati']}")
                a_panelleri[grup] = {"adet": cm[grup]["adet"], "profil": prof, "not": "adet ve profil boyu karkas kuralından" + mn, **pbx}
            elif cati_k is not None:                       # kural bu paneli kuramadı: satır kitabın oranıyla, sessiz değil
                uyari.append(f"karkas kuralı: {'çatı üstü' if grup == 'ust_paneli' else 'tavan'} paneli kurulmadı; satır kitabın oranıyla "
                             "(100 m² için kg, oturum alanına)")
    # modeldeki öteki gruplar (`celik_modeli.ek_satirlar`: {grup, ad, not}): her biri ayrı satır, profil ve boy modelden (KT-02, 9 Ekim 2026:
    # kırma uçlarının çatı panelleri, veranda destekleri, 1,5 mm kiriş). Bir kiriş bu gruplardan birine yazılmışsa grubun panel adedi o kirişlerin sayısıdır.
    ek_satirlar = []
    for es in (t.get("celik_modeli") or {}).get("ek_satirlar", []):
        kg_kiris = [k for k in t.get("kirisler", []) if k.get("celik_grubu") == es["grup"]]
        prof, pbx, mn = model(es["grup"], len(kg_kiris) or None, None)
        ek_satirlar.append({"ad": es["ad"], "profil": prof, "panel_adedi": cm[es["grup"]]["adet"],
                            "not": (es.get("not") or "panel adedi ve profil boyu modelden") + (" (" + ", ".join(k["ad"] for k in kg_kiris) + ")" if kg_kiris else "") + mn,
                            **pbx})
    if kural_k and "makas_kalin" in cm:              # tek açıklığı 8 m'yi aşan makaslar (karkas kuralı `makas_eti`, İE-16 PR-3c): ayrı satır
        prof, pbx, mn = model("makas_kalin", None, None)
        ek_satirlar.append({"ad": f"Çatı makas panelleri ({prof.split('x')[-1]} mm)", "profil": prof, "panel_adedi": cm["makas_kalin"]["adet"],
                            "not": "tek açıklığı 8 m'yi aşan makaslar (Lokman, 27 Ekim 2026); adet ve profil boyu karkas kuralından" + mn, **pbx})
    if kural_k and "ara_paneli" in cm:               # kırma ucunun ara panelleri (karkas kuralı `ara_paneli`, İE-16 PR-6b): ayrı satır
        prof, pbx, mn = model("ara_paneli", None, None)
        ek_satirlar.append({"ad": "Ara paneller (kırma ucu)", "profil": prof, "panel_adedi": cm["ara_paneli"]["adet"],
                            "not": ("kırma yüzünde iki ana makasın arası, prefabrikteki gibi (D-66); " if t["cati"].get("ara_paneli") else
                                    "kırma ucunda makasların arası (Lokman, 27 Ekim 2026: \"özel çatıların makas aralarında … ara panel\"); ") +
                                   "adet ve profil boyu karkas kuralından" + mn, **pbx})
    kayip = sorted({k.get("celik_grubu") for k in t.get("kirisler", []) if k.get("celik_grubu", "kiris") != "kiris"}
                   - {es["grup"] for es in (t.get("celik_modeli") or {}).get("ek_satirlar", [])})
    if kayip:
        raise SystemExit("Kirişin çelik grubu `celik_modeli.ek_satirlar`da yok: " + ", ".join(kayip))
    celik = {
        "dis": {"profil": dis_prof, "boy_m": round(m["bina_cevre_m"], 2), "panel_adedi": panel_tahmini("dis") if tahmin else gr["dis"]["adet"],
                "not": et_notu if tahmin else ("panel adedi karkas kuralının bölmesinden" if kural_k else "panel adedi modelden (duvar panelleri)") + dis_mn, **dis_pb},
        "ic": ({"profil": ic_prof, "boy_m": round(m["ic_boy_m"], 2), "panel_adedi": panel_tahmini("ic") if tahmin else gr["ic"]["adet"],
                "not": et_notu if tahmin else "boy: kaplanmış yüzler arasında (karkas boyu " + tr(m["ic_karkas_boyu_m"], 2) + " m); panel adedi " + ("karkas kuralının bölmesinden" if kural_k else "modelden") + ic_mn,
                **ic_pb} if gr.get("ic") else None),
        "ek_duvarlar": ek_duvarlar,
        "dikme": ({"profil": dikme_prof, "adet": len(dikmeler), "boy_m": dikmeler[0]["yukseklik"] / 100,
                   "not": t.get("dikme_notu", "adet ve yükseklik tanımdan; profil boyu karkas kuralından" if kural_k else "modelden"), **dikme_pb} if dikmeler else None),
        "kiris": ({"profil": kiris_prof, "boy_m": round(sum(max(k["kutu"][2] - k["kutu"][0], k["kutu"][3] - k["kutu"][1]) for k in kirisler) / 100, 2),
                   **({} if tahmin else {"adet": len(kirisler), "not": "kiriş boyu ve adedi " + ("tanımdan" if kural_k else "modelden") + " (" + ", ".join(k["ad"] for k in kirisler) + ")"
                                                                   + ("; profil boyu karkas kuralından" if kural_k else "")}),
                   **kiris_pb} if kirisler else None),
        "cati": {"tip": ct["tip"], "profil": makas_prof, "plan_m2": round(mc["makasli_plan_m2"], 2),
                 "oturum_m2": round(m["oturum_m2"] - ((pv_m2 if pv else m["ek_oturum_m2"]) if celik_a and yontem == "panel" and mc["panelli_plan_m2"] else 0.0)
                                    - (cv_m2 if cv else 0.0), 2),
                 **({"panel_adedi": makas_adedi, "not": (f"makas kuralından: {makas_notu}" if kural_k and "makas" in cm else
                                                         f"plan: makaslı çatının saçak dahil planı; adet modelden ({makas_adedi} makas)")} if makas_adedi else {}),
                 **makas_pb},
        "tavan_paneli_m2": (round(sum(o["alan_m2"] for o in m["odalar"] if not (celik_a and o["cati_paneli_altinda"])) + m["veranda_brut_m2"]
                                  - (pv_m2 if celik_a else 0.0) - (cv_m2 if cv else 0.0), 2) if yontem == "panel" else None),
        "cati_paneli_m2": (round(sum(dz["yuzey_m2"] for dz in mc["duzlemler"] if dz["ust_yapi"] != "cati_paneli") if celik_a else mc["yuzey_m2"], 2)
                           if yontem == "panel" else None),
        "ek_cati_paneli": (({"ad": f"Çatı paneli ({pv_adi} çatıları)", "oturum_m2": round(pv_m2, 2), "plan_m2": round(mc["panelli_plan_m2"], 2), "adet": cp_adet,
                             "profil": cp_prof,
                             "not": (f"{pv_adi} çatıları tek eğimli, çatı paneliyle (proje notu); adet modelden" + cp_mn) if cm else
                                    (f"{pv_adi} çatıları tek eğimli, çatı paneliyle (proje notu); 100 m² için verilen ağırlık örttükleri alana (dış ölçüyle) "
                                     f"oranlandı; adet tanımdaki çatı paneli yerleşiminden"),
                             **cp_pb} if pv else
                            {"oturum_m2": round(m["ek_oturum_m2"], 2), "plan_m2": round(mc["panelli_plan_m2"], 2), "adet": cp_adet, "profil": cp_prof,
                             "not": ("ek yapının çatısı çatı paneliyle kapatılır (proje notu); adet modelden" + cp_mn) if cm else
                                    "ek yapının çatısı çatı paneliyle kapatılır (proje notu); 100 m² için verilen ağırlık ek yapının oturum alanına oranlandı; adet modelden",
                             **cp_pb}) if mc["panelli_plan_m2"] else None),
        **({"ek_satirlar": ek_satirlar} if ek_satirlar else {}),
        **({"a_panelleri": a_panelleri} if a_panelleri else {}),
        # karkas kuralı (İE-16 PR-3a): kuralın kaydı ve paneller (yerleşim paftası ve kıyas için); yalnız tanım isterse
        **({"karkas": {"kural": m["karkas"]["kural"], "paneller": [{k_: p_[k_] for k_ in ("ad", "sinif", "boy_cm", "yukseklik_cm", "profil_boyu_m")}
                                                                   for p_ in m["karkas"]["paneller"]],
                       "uyarilar": m["karkas"]["uyarilar"]}} if kural_k else {}),
    }
    if cm and set(cm) - kullanilan:
        raise SystemExit("Karkas modelinde tanımda karşılığı olmayan grup var: " + ", ".join(sorted(set(cm) - kullanilan)) + " (`celik_modeli.gruplar`).")
    panel_toplam = (gr["dis"]["adet"] + (gr.get("ic") or {}).get("adet", 0) + sum(x["panel_adedi"] for x in ek_duvarlar) + len(dikmeler) + len(kirisler)
                    + (makas_adedi or 0) + (cp_adet if mc["panelli_plan_m2"] else 0) + sum(x["panel_adedi"] for x in ek_satirlar))
    duvar_paneli = sum(gr[s]["adet"] for s in ("dis", "ic", "ek", "korkuluk") if gr.get(s))
    g = {
        "sema": "portman.yukleme_girdisi/0.5-taslak",
        "ad": baslik_adi(t, m["oturum_m2"]),
        "kaynak": kaynak,
        "bina_m2": round(m["oturum_m2"]),
        "oturum_m2": round(m["oturum_m2"], 2),
        "dis_olcu_m": [round(v / 100, 3) for v in m["dis_olcu_cm"]],
        "kapali_olcu_m": [round(v / 100, 3) for v in m["kapali_olcu_cm"]],
        "kat_adedi": 1,
        "oda_sayisi": len(odalar),
        "kat_yuksekligi_m": kat_h,
        "celik": celik,
        **({} if tahmin else {"celik_panel_adedi": panel_toplam, "duvar_paneli_adedi": duvar_paneli}),
        "dis": {
            "cevre_m": round(m["bina_cevre_m"], 3), "duvar_m2": round(m["dis_brut_m2"], 3), "duvar_kalinligi_m": None, "karkas_mm": int(round(next(d for d in y["duvarlar"] if d["sinif"] == "dis")["kalinlik"] * 10)),
            "kolon_kiris": m["kolon_kiris"], "kolon_kiris_varsayim": False,
            "alin_m2": [k["alan_m2"] for k in m["kalkanlar"]],
            "ek_m2": [{"ad": f"baca (çatının üstünde kalan {tr(b['cati_ustu_m'], 2)} m" + (" ve üst kapağı" if b["ust_kapak_m2"] else "") + ")", "alan_m2": b["alan_m2"]} for b in m["baca"]]
                     + ([{"ad": f"korkuluk üstü ({tr(m['korkuluk_ustu']['boy_m'], 2)} m × {sade(m['korkuluk_ustu']['en_m'] * 100)} cm)",
                          "alan_m2": m["korkuluk_ustu"]["alan_m2"]}] if m.get("korkuluk_ustu") else [])
                     # ek yapı yokken çatı panelli çatının (veranda, sundurma) saçak ve alın kaplaması bina Boardex'ine girer (KT-03, 9 Ekim 2026)
                     + ([{"ad": f"çatı panelinin saçak ve alın kaplaması ({tr(mc['ek_cati']['sacak_m'] + mc['ek_cati']['alin_m'], 2)} m × "
                                f"({tr(mc['ek_cati']['kaplama_eni_m'][0], 2)} + {tr(mc['ek_cati']['kaplama_eni_m'][1], 2)}) m)",
                          "alan_m2": mc["ek_cati"]["kaplama_m2"]}] if mc["ek_cati"] and not ek_adi and len(mc["ek_cati"]["kaplama_eni_m"]) == 2 else []),
            # ek yapının (müştemilat) dış kaplaması ayrı satır: duvarlarının dışa bakan net yüzleri + çatı panelinin saçak ve alın kaplaması
            **({"ek_yapi": {"ad": ek_adi, "net_m2": round(sum(f["net_m2"] for f in m["dis_yuzler"] if f["sinif"] == "ek"), 3),
                            "brut_m2": round(sum(f["brut_m2"] for f in m["dis_yuzler"] if f["sinif"] == "ek"), 3),
                            "ek_m2": ([{"ad": (f"çatı panelinin saçak ve alın kaplaması ({tr(mc['ek_cati']['sacak_m'] + mc['ek_cati']['alin_m'], 2)} m × "
                                                f"({tr(mc['ek_cati']['kaplama_eni_m'][0], 2)} + {tr(mc['ek_cati']['kaplama_eni_m'][1], 2)}) m)"
                                                if len(mc["ek_cati"]["kaplama_eni_m"]) == 2 else
                                                f"çatı panelinin saçak ve alın altı ({tr(mc['ek_cati']['sacak_m'] + mc['ek_cati']['alin_m'], 2)} m × "
                                                f"{tr(mc['ek_cati']['kaplama_eni_m'][0], 2)} m; yüzü kapamayla)"),
                                        "alan_m2": mc["ek_cati"]["kaplama_m2"]}] if mc["ek_cati"] and mc["ek_cati"]["kaplama_eni_m"] else [])}} if ek_adi else {}),
            "bosluklar": [{k: v for k, v in b.items() if k != "tur"} for b in m["dis_bosluklar"]],
            "dis_osb": "osb" in t["yuz_kaplamalari"]["dis"].get("malzeme", []),      # Boardex'in altında OSB (BK-170; Eren Aykut standardı)
            **({"dis_osb_kalinlik_mm": kur["levha_kalinligi_mm"]["deger"]["osb"]} if "osb" in t["yuz_kaplamalari"]["dis"].get("malzeme", []) else {}),
            "nem_bariyeri": "nem_bariyeri" in t["yuz_kaplamalari"]["dis"].get("malzeme", []),
            **({"nem_bariyeri_m2": [{"ad": (ek_adi.lower() if x["ad"] == "ek yapı" and ek_adi else x["ad"]), "alan_m2": x["alan_m2"]} for x in m["nem_bariyeri"]]}
               if "nem_bariyeri" in t["yuz_kaplamalari"]["dis"].get("malzeme", []) else {}),
            "yuzler": m["dis_yuzler"],
        },
        **({"ic_nem_bariyeri": True} if "nem_bariyeri" in t["yuz_kaplamalari"].get("ic", {}).get("malzeme", []) else {}),      # BK-170
        "odalar": odalar,
        "ic_kapi_adedi": len(ic_kapi),
        # sıhhi tesisat ıslak hacim (WC, banyo) başınadır; yeşil alçıpanlı her mahal ıslak hacim değildir (ör. ıslak zeminli müştemilat)
        "islak_hacim_sayisi": (sum(1 for o in odalar if "banyo" in o["islev"]) if all(o["islev"] for o in odalar)
                               else sum(1 for o in odalar if o["tur"] == "yesil" and "yapi" not in o)),
        "ic_duvar_boyu_m": round(m["ic_boy_m"], 2),
        "ic_osb_tum_duvarlar": "osb" in t["yuz_kaplamalari"]["ic"].get("malzeme", []),
        **({"ic_osb_kalinlik_mm": kur["levha_kalinligi_mm"]["deger"]["osb"]} if "osb" in t["yuz_kaplamalari"]["ic"].get("malzeme", []) else {}),
        **({"osb_takviye": {"duvarlar": [{k_: x[k_] for k_ in ("mahal", "duvar", "duvar_adi", "neden", "boy_m", "bosluk_m2")} for x in m["osb_takviye"]["duvarlar"]],
                            "brut_m2": round(m["osb_takviye"]["brut_m2"], 2), "bosluk_m2": round(m["osb_takviye"]["bosluk_m2"], 3), "net_m2": round(m["osb_takviye"]["net_m2"], 2)},
            "osb_takviye_teyit": t["osb_takviye"].get("teyit")} if m.get("osb_takviye") else {}),
        "yalitim": {k: round(v, 3) for k, v in m["yalitim"].items()},
        "veranda_tavan_cevresi_m": ((round(m["veranda_brut_cevre_m"] - cv_cevre, 2) if m["veranda_brut_cevre_m"] - cv_cevre > 1e-6 else None) if cv else
                                    round(m["veranda_brut_cevre_m"], 2)) if veranda else None,
        "elektrik_odalar": elektrik_odalar if all(o["islev"] for o in elektrik_odalar) else None,
        "tavan_m2": {"beyaz": round(sum(o.get("tavan_m2", o["alan_m2"]) for o in odalar if o["tur"] == "beyaz" and "yapi" not in o), 2),
                     "yesil": round(sum(o.get("tavan_m2", o["alan_m2"]) for o in odalar if o["tur"] == "yesil" and "yapi" not in o) + veranda_tavani, 2)},
        **({"tavan_m2_ek": [{"yapi": o["yapi"], "tur": o["tur"], "alan_m2": o.get("tavan_m2", o["alan_m2"])} for o in odalar if "yapi" in o]} if any("yapi" in o for o in odalar) else {}),
        **({"veranda_m2": {"brut": round(veranda_tavani, 2), "net": round(m["veranda_m2"], 2),
                           "not": ("tavan ve köşebent hesabında brüt (dış ölçüyle) alınır; 0.4'teki gibi" if veranda_tavani == m["veranda_brut_m2"] else
                                   f"tavan: çatı panelli {pv_adi} çatının planıyla, saçağıyla ({tr(mc['panelli_plan_m2'], 2)} m²; Lokman, 10 Ekim 2026); öteki veranda "
                                   f"alanları dış ölçüyle. Dış ölçüyle {tr(m['veranda_brut_m2'], 2)} m²")}} if veranda and not cv else {}),
        # çatısız veranda (Ç8801): tavanı yok; bina alanına girer
        **({"veranda_m2": {"brut": round(veranda_tavani, 2) if abs(veranda_tavani) > 1e-9 else 0.0, "net": round(m["veranda_m2"], 2), "catisiz": sorted(cv),
                           "not": (" ve ".join(sorted(cv)) + f" çatısız ({', '.join(sorted({yapi.ORTU_ADI[y['bolgeler'][ad]['ortu']] for ad in cv}))}): tavanı yok; "
                                   f"tavan, köşebent, tavan paneli ve tavan omegası hesabına girmez, çatı çeliğinin oturumundan düşülür "
                                   f"(dış ölçüyle {tr(cv_m2, 2)} m²); bina alanına girer")
                                  + (f". Çatının altındaki veranda tavanı dış ölçüyle {tr(veranda_tavani, 2)} m²" if abs(veranda_tavani) > 1e-9 else "")}}
           if veranda and cv else {}),
        # tavan omegasının alanı: makasların altındaki bütün mahaller (ek yapı dahil) + veranda; çatı paneli altındaki mahal hariç.
        # `tavan_m2` ek yapıyı içermediği için, ek yapı ya da çatı panelli mahal varsa ayrıca yazılır.
        # Çatı panelli veranda ve sundurma da (ek yapı yokken; KT-03) tavan omegasının alanına girmez.
        **({"tavan_omegasi_m2": round(sum(o["alan_m2"] - o.get("omegasiz_m2", 0.0) for o in m["odalar"] if not o["cati_paneli_altinda"]) + m["veranda_brut_m2"] - pv_m2
                                      - (cv_m2 if cv else 0.0), 2)}
           if any(o["cati_paneli_altinda"] or o["sinif"] == "ek" or "omegasiz_m2" in o for o in m["odalar"]) or pv else {}),
        **({"tavan_omegasi_haric": f"çatı panelli {pv_adi}"} if pv else {"tavan_omegasi_haric": "yüksek tavan"} if t.get("yuksek_tavanlar") else {}),
        # tavan omegası dizilimi (yöntem B; Eylül 2026 projesinin paftasındaki gibi, her gözde ilk hat duvar yüzünde): hatların toplam boyu.
        # Varsayılan hesap alan kuralıdır; dizilim yalnız `yukleme.py --sablon 2026` ile kullanılır (kurallar: `tavan_omegasi_dizilim`, `sablon_2026`)
        **({"tavan_omegasi": {"boy_m": round(m["tavan_omegasi"]["boy_cm"] / 100, 2), "hat": m["tavan_omegasi"]["hat"], "aralik_m": m["tavan_omegasi"]["aralik_cm"] / 100,
                              "gozler": [{"mahal": gz["mahal"], "yon": gz["yon"], "hat": gz["hat"], "boy_m": round(gz["boy_cm"] / 100, 2)} for gz in m["tavan_omegasi"]["gozler"]]}}
           if m.get("tavan_omegasi") else {}),
        **({"elektrik_en_uzak_m": round(m["en_uzak_mesafe_m"], 2)} if m.get("en_uzak_mesafe_m") else {}),
        "cati": {
            "tip": ct["tip"], "yontem": yontem, "kaplama": kaplama, **({"panel_notu": ct["panel_notu"]} if ct.get("panel_notu") else {}), "egim": max(d["egim"] for d in mc["duzlemler"]),
            "yuzey_m2": round(mc["yuzey_m2"], 2),
            "sacak_kenarlari_m": mc["sacak_kenarlari_m"], "sacak_boyu_toplam_m": round(mc["sacak_m"], 2),
            "cephe_kenarlari_m": mc["cephe_kenarlari_m"], "kose_adedi": mc["kose_adedi"],
            "kose_kaynak": "dere hatlarının (saçakların) uçları; iki saçağın buluştuğu köşe tek sayılır",
            "mahya_hatti_m": round(mc["mahya_m"] + mc["kirma_m"], 2), "mahya_dokumu_m": {"mahya": round(mc["mahya_m"], 2), "kirma": round(mc["kirma_m"], 2)},
            "ters_mahya_m": round(mc["vadi_m"], 2) or None,
            # alın sacı, saçak sacı, saçak omegası ve dere: çatı panelli ek yapının kenarları hariç (kurallar: `ek_yapi_ve_korkuluk`)
            "alin_saci_m": round(mc["alin_sacli_m"], 2) or None,
            # alın kenarları tek tek (baş makas Z'si her kenarda ayrı ayrı yukarı yuvarlanır; kurallar: `bas_makas_z`)
            **({"alin_saci_kenarlari_m": mc["alin_sacli_kenarlar_m"]} if mc["alin_sacli_kenarlar_m"] and yontem == "omega_asik" else {}),
            "sacak_saci_kenarlari_m": mc["sacak_saci_kenarlari_m"], "sacak_omegasi_cephe_m": mc["sacak_omegasi_cephe_m"],
            "dere": mc["dere"],
            "ek_cati": mc["ek_cati"],
            **({"panel_kenari": mc["panel_kenari"]} if mc.get("panel_kenari") else {}),
            **({"panelli_cati_adi": pv_adi} if pv else {}),       # ek yapı yokken çatı panelli çatının örttüğü alanlar (satır notlarında ad)
            # çatının bir duvara dayandığı kenarlar, yapı yapı (kural seti 0.14'ten beri özel mahya satırına yazılır; öncesinde `soru` satırı;
            # Eylül 2026 listesinde damlalık)
            "duvar_dibi": [{"yapi": (ek_adi.lower() if x["yapi"] == "ek yapı" and ek_adi else (pv_adi if x["yapi"] == "ek yapı" and pv_adi else x["yapi"])),
                            "boy_m": x["boy_m"]} for x in mc["duvar_dibi"]] or None,
            "baca_cevresi_m": mc["baca_cevresi_m"] or None,
            "asik": ({"boy_m": round(mc["asik_boyu_m"], 2), "sira": {ad: len(sr) for ad, sr in mc["asik_siralari"].items()},
                      "aralik_m": kur["asik"]["aralik_m"]["deger"], "ust_sira_esigi_m": kur["cok_duzlemli_cati"]["deger"]["ust_sira_esigi_m"],
                      "not": ", ".join(f"{ad} {len(sr)} sıra" for ad, sr in mc["asik_siralari"].items())} if yontem == "omega_asik" else None),
            "dizilim": ({"satirlar": [{"boy_m": round(b / 100, 4), "adet": n} for b, n in dz["boy_adet"].items()], "adet": dz["adet"], "kapatma_m": dz["kapatma_cm"] / 100,
                         "tasma_cm": dz["tasma_cm"], "kesim_payi_mm": dz["kesim_payi_cm"] * 10, "tam_boy": dz["tam_boy"], "cift": dz["cift"], "tek": dz["tek"], "karma": dz["karma"],
                         "panel_m2": round(dz["panel_m2"], 2), "uzatma": dz["uzatma"], "taban": dz["taban"]} if dz else
                        # levha olmayan kaplama (shingle, D-100): dizilim yok; alan genel modelden geldiğini söyler (yükleme listesi bu alana bakar)
                        {"satirlar": [], "adet": 0, "kapatma_m": None, "not": f"{KAPLAMA_ADI.get(kaplama, kaplama)} levha değil: dizilim yok"}),
            "cati_boyu_m": round(mc.get("cati_boyu_m", 0), 3) or None, "bina_eni_m": round(mc.get("bina_eni_m", 0), 3) or None,
            **({"silte_dusulen_m2": round(mc["silte_dusulen_m2"], 2)} if mc.get("silte_dusulen_m2") else {}),      # çatısız veranda (Ç8801)
            "sacak_alti": "sac" if yontem == "omega_asik" else ct.get("sacak_alti", "boardex"),
            **({"sacak_alti_eni_m": ct.get("sacak", 30) / 100} if yontem == "panel" else {"sacak_omegasi": ct.get("sacak_omegasi", "Saçak omegası")}),   # 140'lık duvarda geniş omega (BK-170)
            **({"sacak_yuzu_m2": round(mc["sacak_yuzu_m2"], 2)} if yontem == "panel" and ct.get("sacak_yuzu", "boardex") == "boardex" else {}),
        },
        "kapi_pencere": kp,
        **({"ust_pencere_adet": n_ust} if (n_ust := sum(len(k.get("pencereler", [])) for k in c["kalkanlar"])) else {}),      # BK-170: vidası, mastiği sayılır
        "pencere_dahil": kapsam.get("pencere", True),
        "boya_dahil": kapsam.get("boya", True),
        # boya kalemleri ayrı ayrı yazılmışsa (teknik özelliklerde yalnız dış ve iç cephe boyası alıcıya aitse tavan boyası ve astar listede kalır)
        **({"kapsam_boya": {x: bool(kapsam.get(x, True)) for x in ("dis_cephe_boyasi", "ic_cephe_boyasi", "tavan_boyasi", "astar")}}
           if any(x in kapsam for x in ("dis_cephe_boyasi", "ic_cephe_boyasi", "tavan_boyasi", "astar")) else {}),
        "vitrifiye_dahil": kapsam.get("vitrifiye", True),
        # renk: tanımda yazıyorsa (projenin teknik özelliklerinden) listede renkli yazılan kalemlere eklenir (kurallar: `renkli_kalemler`)
        **({"renk": _renk(t["renk"], kur)} if t.get("renk") else {}),
        "bayi": {"gruplar": {"Sıhhi tesisat": bool(kapsam.get("sihhi_tesisat", True)), "Elektrik": bool(kapsam.get("elektrik", True))},
                 "not": "kapsam: projenin teknik özellikleri ve açıklama notları (alıcıya ait olanlar listeye girmez)"},
        **({"haric_kalemler": list(kapsam["haric_kalemler"])} if kapsam.get("haric_kalemler") else {}),      # BK-170: grubun yalnız bir kısmı alıcıya ait
        **({"ek_kalemler": t["ek_kalemler"]} if t.get("ek_kalemler") else {}),                               # BK-170: paftada olup motorun saymadığı parça
        **({"celik_toplam_kg": t["celik_toplam_kg"]} if t.get("celik_toplam_kg") else {}),                   # BK-170: toplam ağırlığı siparişte yazılı
        "uyarilar": uyari + ([m["tavan_omegasi_uyarisi"]] if m.get("tavan_omegasi_uyarisi") else [])
                    + ([f"karkas kuralı: {u}" for u in m["karkas"]["uyarilar"] + ((m["karkas"]["cati"] or {}).get("uyarilar") or [])]
                       if kural_k else []),
    }
    return g


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tanim", type=Path)
    hedef_grubu = ap.add_mutually_exclusive_group(required=True)
    hedef_grubu.add_argument("--cikti", type=Path, help="çıktı klasörü (dosya adı: <kod>_girdi.json)")
    hedef_grubu.add_argument("--dosya", type=Path, help="çıktı dosyası (adıyla)")
    ap.add_argument("--kaynak", default=None)
    ap.add_argument("--uzerine-yaz", action="store_true", help="aynı adlı, içeriği farklı bir girdi varsa üstüne yaz")
    ap.add_argument("--yontem", choices=("panel", "omega_asik"), help="tanımdaki çatı yöntemi yerine: panel (A; çelik standardı) ya da omega_asik (B; prefabrik yöntemi)")
    a = ap.parse_args()
    t = json.loads(a.tanim.read_text(encoding="utf-8"))
    if a.yontem:
        t["cati"]["yontem"] = a.yontem
    kur = kurallar_oku.oku()
    y = yapi.kur(t)
    c = cati_genel.cati_kur(t["cati"], kur)
    m = metraj(y, c, kur)
    g = girdi(y, c, m, kur, a.kaynak or f"Yapı Tanımı 0.5 ({a.tanim.name})")
    kod = t["kod"].replace("Ç", "C").replace("-", "")
    hedef, metin = a.dosya or a.cikti / f"{kod}_girdi.json", json.dumps(g, ensure_ascii=False, indent=1) + "\n"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if hedef.exists() and hedef.read_text(encoding="utf-8") != metin and not a.uzerine_yaz:
        raise SystemExit(f"{hedef} zaten var ve içeriği farklı (ör. dondurulan girdi). Başka bir klasör verin ya da --uzerine-yaz kullanın.")
    hedef.write_text(metin, encoding="utf-8")
    print("yazıldı:", hedef.name)
    for u in g["uyarilar"]:
        print("  UYARI:", u)
    for o in g["odalar"]:
        print(f"  {o['ad']:16s} {o['tur']:6s} çevre {o['cevre_m']:6.2f} m  alan {o['alan_m2']:6.2f} m²  duvar brüt {o['duvar_brut_m2']:6.2f}  boşluk {sum(o['bosluk_m2']):5.2f} m² ({len(o['bosluk_m2'])})")
    print(f"  dış yüzler brüt {m['dis_brut_m2']:.2f} net {m['dis_net_m2']:.2f} m² · bina çevresi {m['bina_cevre_m']:.2f} m · oturum {m['oturum_m2']:.2f} m²")
    return 0


if __name__ == "__main__":
    sys.exit(main())
