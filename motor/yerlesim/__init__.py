"""İE-15 · K2 · Çatı ve tavan katmanları: tavan omegası, aşık, çatı kaplaması, baş makas betopanı, dere ve iniş.

Kurallar `kurallar/yerlesim/prefabrik.json`'dadır; oradaki değerlerin çoğu başka dosyadan okunur (`okunan`): liste kuralları
(`kurallar/liste/prefabrik.json`) ve onların sabitlediği kural kitabı seti (`kitap_seti`). Burada sayı yazılmaz.

K3'ün elektrik katmanı `elektrik.py`'dedir (kural `elektrik_yerlesimi`; kart modeli yalnız istenince kurar). K3b'nin alt çerçeve ve çatı
kenarları katmanı `kenar.py`'dedir (montaj rehberinin kartsız yedi parçası; kuralları `kenar.KENAR` ve `kenar_gosterim`; o da istenince).
K5b'nin taşan veranda çatısı `veranda.py`'dedir (kural `veranda_catisi`): yavru makas ve ana çatının katmanları verandanın çerçevesiyle.
K5b-2'nin tavan katmanı `tavan_katmani.py`'dedir (kurallar `dizme_tavan` ve `cati_izolasyonu`): asma dizme tavanın H'ı ve alçıpan gözleri,
çatı izolasyonunun şeritleri; açık mahale bakan dış duvarın 100'lük duvar omegası `tavan.dis_duvar_hatlari`'nda.

`katmanlar(ie, plan, makaslar, yerlesim, liste)` parçaları döner: {kural, parca, boy_cm?, geo, bilgi, aciklama}. Parçanın kartı kart
modelinde bulunur (`motor/kart_model.py`; kartın `yerlesim` alanı). Kuralı uygulanamayan katman (çatı tipi, kaplama, iniş kuralı, tek sıra
betopanın örtmediği üçgen) parça üretmez, "kural yok" yazar; varsayılan okumalar ve kurulamayan yerler `uyarilar`'dadır. Kesim planı `kesim.py`'de, IFC'ye yazım `yaz.py`'de, planların çizimi `cizim.py`'de.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import cati, girdi, serit, tavan, tavan_katmani, veranda

KOK = Path(__file__).resolve().parents[2]
LISTE_DOSYASI = "kurallar/liste/prefabrik.json"
KURALLAR = ("tavan_omegasi_yerlesimi", "asik_sirasi", "cati_kaplamasi", "bas_makas_betopani_yerlesimi", "dere_hatti", "veranda_catisi", "dizme_tavan",
            "cati_izolasyonu", "kesim_plani", "gosterim")
PARCA_ADI = {"omega": "OMEGA", "asik": "ASIK", "panel": "KAPLAMA", "levha": "BETOPAN", "dere": "DERE", "inis": "INIS",    # modelde parçanın adı
             "tavan_armaturu": "DUY", "glop": "GLOP", "anahtar_tekli": "ANAHTAR", "anahtar_cift": "ANAHTAR_CIFT", "priz_tekli": "PRIZ",
             "priz_cift": "PRIZ_CIFT", "uydu_prizi": "UYDU", "zil": "ZIL", "sigorta_kutusu": "SIGORTA", "kablo_priz": "KABLO_PRIZ",
             "kablo_aydinlatma": "KABLO_AYDINLATMA",
             "alt_cerceve": "ALT_CERCEVE", "sacak_omegasi": "SACAK_OMEGASI", "sacak_saci": "SACAK_SACI", "alin_saci": "ALIN_SACI",
             "bas_makas_z": "BAS_MAKAS_Z", "c_kapama": "C_KAPAMA", "mahya": "MAHYA", "trapez_mahya": "TRAPEZ_MAHYA", "damlalik": "DAMLALIK", "yavru_makas": "YAVRU_MAKAS",
             "tavan_h": "TAVAN_H", "goz": "ALCIPAN", "serit": "IZOLASYON"}
DIS_DUVAR = "DIS_DUVAR_"                                            # K5b-2: açık mahale bakan dış duvarın omegası (rehber tavan omegalarını adıyla okur)
ELEKTRIK = "elektrik_yerlesimi"                                     # K3 (`elektrik.py`); K2'nin katmanlarından ayrı, istenince kurulur
CATI_KATMANLARI = (("asik_sirasi", "aşık", "IfcMember"), ("cati_kaplamasi", "çatı kaplaması", "IfcCovering"),
                   ("bas_makas_betopani_yerlesimi", "baş makas betopanı", "IfcPlate"), ("dere_hatti", "dere ve iniş", "IfcPipeSegment"),
                   ("cati_izolasyonu", "çatı izolasyonu", "IfcCovering"))


def kitap_oku(liste: dict) -> dict:
    """Liste kurallarının sabitlediği kural kitabı seti (`kurallar/liste/<kitap_seti>`)."""
    return json.loads((KOK / "kurallar" / "liste" / liste["kitap_seti"]).read_text(encoding="utf-8"))


def oku(ref: str, liste: dict, kitap: dict):
    """`okunan` yolu: `kurallar/liste/prefabrik.json › kurallar.<ad>[.<alt>]` ya da `kitap › <ad>[.<alt>]`. Yol boyunca `deger` açılır
    (liste üretecindeki `_ortak` gibi)."""
    kaynak, yol = ref.split(" › ")
    if kaynak == LISTE_DOSYASI:
        v = liste
    elif kaynak == "kitap":
        v = kitap
    else:
        raise ValueError(f"okunan yolunun kaynağı tanınmıyor: {ref}")
    for a in yol.split("."):
        if not isinstance(v, dict) or a not in v:
            raise KeyError(f"okunan yol bulunamadı: {ref}")
        v = v[a]
        if isinstance(v, dict) and "deger" in v:
            v = v["deger"]
    return v


def degerler(yerlesim: dict, liste: dict, kitap: dict | None = None) -> dict[str, dict]:
    """Her kuralın değerleri: `okunan` (İş Emri'nden okunanlar hariç) çözülmüş, `deger` açılmış."""
    kitap = kitap if kitap is not None else kitap_oku(liste)
    out = {}
    for ad, k in yerlesim["kurallar"].items():
        d = {}
        for alt, v in k.items():
            if isinstance(v, dict) and "okunan" in v and not v["okunan"].startswith("İş Emri"):
                d[alt] = oku(v["okunan"], liste, kitap)
            elif isinstance(v, dict) and "deger" in v:
                d[alt] = v["deger"]
        out[ad] = d
    return out


def _cm(m: float) -> float:
    return round(m * 100, 6)


def kaplama_turu(g: dict, C: dict, uyarilar: list | None = None) -> tuple[str | None, str | None]:
    """Liste üretecinin okuması (`motor/prefabrik_liste.py` › 1006 Çatı): "Çatı Kaplaması"nda sandviç geçiyorsa sandviç, trapez geçiyorsa
    trapez sac (İE-15 K6); kiremit geçiyorsa kartı yok ("kural yok" nedeni döner); değilse tek kat panel (uyarıyla). Yazılı değilse
    prefabriğin standardı trapez sac (D-74; Lokman, 10 Kasım 2026 04:58), uyarıyla: liste üreteci de satırın kaynağına yazar."""
    from motor.prefabrik_liste import cati_kaplamasi_yazisi
    yazili, standart = cati_kaplamasi_yazisi(g["ozellikler"])
    vars_ = C["varsayilan"]
    tur = next((t for t in C["kaplamalar"] if t != vars_ and t in yazili), None)
    if tur:
        if standart and uyarilar is not None:
            uyarilar.append({"katman": "çatı kaplaması", "metin": f"İş Emri'nin çatı kaplaması \"yazılı değil\"; prefabrik standardı "
                                                                  f"{C['kaplamalar'][tur]} sayıldı (D-74; liste üreteciyle aynı okuma)"})
        return tur, None
    yok = next((ad for t, ad in C["kurulmayan"].items() if t in yazili), None)
    if yok:
        return None, (f"İş Emri'nin çatı kaplaması \"{yazili}\" ({yok}); model yalnız {', '.join(C['kaplamalar'].values())} kaplamasını kurar "
                      f"(kartı yok)")
    if uyarilar is not None and vars_ not in yazili:
        uyarilar.append({"katman": "çatı kaplaması", "metin": f"İş Emri'nin çatı kaplaması \"{yazili or 'yazılı değil'}\"; "
                                                              f"{C['kaplamalar'][vars_]} sayıldı (liste üreteciyle aynı okuma)"})
    return vars_, None


def kaplama_yazisi(g: dict) -> str:
    """İş Emri'nin "Çatı Kaplaması" özelliği, küçük harfle; yazılı değilse prefabriğin standardı (trapez sac; D-74, liste üretecinin
    `cati_kaplamasi_yazisi`'ndan: aynı okuma, D-28 madde 1)."""
    from motor.prefabrik_liste import cati_kaplamasi_yazisi
    return cati_kaplamasi_yazisi(g["ozellikler"])[0]


def trapez_kapatma_m(g: dict, C: dict) -> float:
    """İE-15 K6: trapez sacın kapatması liste üretecinin işlevinden (D-50, M-11; `prefabrik_liste.trapez_kapatma_ie`, D-28 madde 1): İş Emri'nin
    çatı kaplaması kapatmayı yazıyorsa ("Trapez Sac (80 cm kapatır)") o, yazmıyorsa liste kuralı (`kapatma_trapez` → `trapez_kapatma_m`, 1,0)."""
    from motor.prefabrik_liste import trapez_kapatma_ie
    m = trapez_kapatma_ie(kaplama_yazisi(g))
    return m if m is not None else C["kapatma_trapez"]


def _profil(C: dict, tur: str) -> dict:
    """Kaplamanın gösterim profili: `profil`'de yoksa eşinin (`profil_esi`; trapez sac tek kat panelin 27/200 profiliyle, İE-15 K6)."""
    return C["profil"][tur if tur in C["profil"] else C.get("profil_esi", {})[tur]]


def kaplama_kalinlasma(C: dict, tur: str | None) -> float:
    """Kaplamanın tek kat panele (varsayılan kaplama) göre kalınlaşması, cm (D-40; Lokman, 1 Kasım 2026 10:23): profilin (yalıtım + hadve)
    farkı (`cati_kaplamasi.profil`), sandviç panelde 4,8. Kart modelinde kaplama ve alın sacının alnı bu kadar artar; başka parça değişmez.
    Kaplama kurulmuyorsa (`tur` yok) 0."""
    if tur is None:
        return 0.0
    P, V = _profil(C, tur), C["profil"][C["varsayilan"]]
    return round((P["yalitim"] + P["hadve"]) - (V["yalitim"] + V["hadve"]), 6)


def kaplama_degerleri(C: dict, tur: str, kesit: dict, g: dict | None = None) -> dict:
    """Kaplamanın dizilim değerleri. Trapez sacın kapatması İş Emri'nden (`g`; `trapez_kapatma_m`), İş Emri verilmezse liste kuralı."""
    kapatma = (C["kapatma_tek_kat"] if tur == "tek kat" else (trapez_kapatma_m(g, C) if g else C["kapatma_trapez"]) if tur == "trapez"
               else C["kapatma"])
    return {"kesit_asik": kesit["asik"], "kalinlik_kaplama": kesit["kaplama"] + kaplama_kalinlasma(C, tur), "tasma_m": C["tasma"],
            "yuvarlama_mm": C["yuvarlama_mm"], "kapatma_cm": _cm(kapatma)}


def _verandalar(g: dict, D: dict, K: dict, kesit: dict, kural_yok: list, uyarilar: list) -> list[dict]:
    """K5b: gövdeden taşan verandaların çatısı (`veranda.py`). Ana çatı beşik değilse kurulmaz ("kural yok"); kaplama ana çatınınkiyle aynı
    okunur ("kural yok"sa veranda kaplaması da kurulmaz, ana çatıda yazılı)."""
    if not g["dis_verandalar"]:
        return []
    izin = K[veranda.KURAL]["cati_tipleri"]
    if g["cati_tipi"] not in izin:
        for v in g["dis_verandalar"]:
            kural_yok.append({**veranda._yok(v["ad"], girdi.cati_disi(g["cati_tipi"], veranda.KURAL, izin)), "cati": g["cati_tipi"]})
        return []
    cerceveler, yok = veranda.cerceveler(g)
    kural_yok += yok
    A, B, R, Vd = D["asik_sirasi"], D["bas_makas_betopani_yerlesimi"], D["dere_hatti"], D[veranda.KURAL]
    tur, neden = kaplama_turu(g, D["cati_kaplamasi"])
    inis = int(R["ek_cati_basina"])
    out = []
    for F in cerceveler:
        tek_cati = (g.get("cati_devami") or (0.0, 0.0))[F["v_bas"] == "max"]       # D-270: makasları bugünkü IFC'de, ana çatının makasları
        p = [] if tek_cati else veranda.yavru_makaslar(g, F, Vd)
        p += cati.asik(g, {"kesit_asik": kesit["asik"], "aralik": _cm(A["aralik"]), "tam": _cm(A["parca_boyu"] - A["pay"]),
                           "en_kisa": A["en_kisa_cm"], "sacak_esigi": _cm(A["sacak_esigi"])}, F)
        if not neden:
            for q in cati.kaplama(g, kaplama_degerleri(D["cati_kaplamasi"], tur, kesit, g), F, iki_yuz=True):
                q["bilgi"]["Kaplama"] = tur
                p.append(q)
        levhalar, neden_b = cati.betopan(g, cati.betopan_degerleri(B, kesit), F, kalkanlar=[veranda.kalkan(F, kesit["betopan"])])
        if neden_b:
            kural_yok.append({"parca": f"baş makas betopanı ({F['ad']})", "sinif": "IfcPlate", "neden": f"bas_makas_betopani_yerlesimi: {neden_b}"})
        p += levhalar
        dere = cati.dere(g, {"kesit_dere": kesit["dere"], "kesit_inis": kesit["inis"], "orta_esik_cm": _cm(R["orta_esik"]),
                             "kose_basina": R["kose_basina"]}, F, dis_uc=inis // 2)
        if inis % 2:
            kural_yok.append({"parca": f"iniş ({F['ad']})", "sinif": "IfcPipeFitting",
                              "neden": f"liste kuralı ek_cati_parcasi_basina {inis}: iki hatta eşit bölünmüyor"})
            dere = [q for q in dere if q["parca"] != "inis"]
        p += dere
        out += veranda.isaretle(p, F)
    return out


def _serit_katmani(ad: str, adi: str, sinif: str, g: dict, D: dict, kitap: dict, kesit: dict, kural_yok: list, uyarilar: list) -> list[dict]:
    """İE-24: girintili gövdenin çatı katmanı (`serit.py`): liste üretecinin saydığı çatıdan (kitabın çok düzlemli çatısı). İE-15 K6: çıkıntısız
    çapraz cumbada (`cati_serit["capraz"]`) aynı katmanlar; kaplama ve izolasyon liste gibi parça parça (gövde dikdörtgen)."""
    from motor.genel import cati_genel
    ck = cati_genel.cati_kur(g["cati_serit"], kitap)
    if ad == "asik_sirasi":
        A = D[ad]
        return serit.asik(g, ck, {"kesit_asik": kesit["asik"], "tam": _cm(A["parca_boyu"] - A["pay"]), "en_kisa": A["en_kisa_cm"]})
    if ad == "cati_kaplamasi":
        tur, neden = kaplama_turu(g, D[ad], uyarilar)
        if g["cati_serit"].get("capraz") and not neden:              # İE-15 K6: çapraz cumba; liste gibi parça parça (O9; `serit.kaplama_capraz`)
            out = serit.kaplama_capraz(g, kaplama_degerleri(D[ad], tur, kesit, g))
            for p in out:
                p["bilgi"]["Kaplama"] = tur
            return out
        if neden or tur != "sandvi":
            kural_yok.append({"parca": adi, "sinif": sinif, "neden": neden or "girintili gövdede tek kat panelin çok düzlemli dizilimi yok "
                                                                               "(liste üreteci de parça parça sayar; İE-24)"})
            return []
        out = serit.kaplama(g, ck, kitap, kaplama_degerleri(D[ad], tur, kesit, g), "sandvic_panel")
        for p in out:
            p["bilgi"]["Kaplama"] = tur
        return out
    if ad == "bas_makas_betopani_yerlesimi":
        B = D[ad]
        levhalar, nedenler = serit.betopan(g, cati.betopan_degerleri(B, kesit), kesit["betopan"])     # kenar katmanı aynı levhalarda keser
        kural_yok += [{"parca": adi, "sinif": sinif, "neden": f"{ad}: {n}"} for n in nedenler]
        return levhalar
    if ad == "cati_izolasyonu" and g["cati_serit"].get("capraz"):    # İE-15 K6: gövde dikdörtgen; şeritler ana çatının makas aralıklarında
        return tavan_katmani.izolasyon(serit.ana_makaslari(g), {"kalinlik": kesit["izolasyon"]})
    if ad == "cati_izolasyonu":                 # K5b-2'nin şeritleri dış ölçü kutusundan ve tek makas dizisinden; girintili gövdede yok (beyan)
        kural_yok.append({"parca": adi, "sinif": sinif, "neden": f"{ad}: girintili gövdede (ana çatı + cumba) makas aralığı şeritleri henüz "
                                                                 "kurulmuyor; şeritler dış ölçü kutusundan çıkar, girinti gözlerine taşar (İE-24)"})
        return []
    if ad != "dere_hatti":
        raise ValueError(f"girintili gövdede çatı katmanı {ad} tanınmıyor (İE-24)")
    R = D[ad]
    return serit.dere(g, ck, {"kesit_dere": kesit["dere"], "kesit_inis": kesit["inis"], "orta_esik_cm": _cm(R["orta_esik"]),
                              "kose_basina": R["kose_basina"]})


def katmanlar(ie: dict, plan: dict, makaslar: list[dict], yerlesim: dict, liste: dict) -> dict:
    """K2'nin parçaları. `plan`: `motor.ifc_uret.hazirla(ie)`; `makaslar`: kart modelindeki makasların yeri ({ad, rol, konum})."""
    kitap = kitap_oku(liste)
    D = degerler(yerlesim, liste, kitap)
    K = yerlesim["kurallar"]
    g = girdi.kur(ie, plan, makaslar)
    kesit = D["gosterim"]["kesit_cm"]
    parcalar, kural_yok = [], []

    # tavan omegası (karar B)
    T = D["tavan_omegasi_yerlesimi"]
    tam = _cm(T["parca_boyu"] - T["pay"])
    uyarilar = list(g["uyarilar"])
    # Taşan verandanın tavanı (Lokman, 31 Ekim 2026 19:23: "verandayı yeşil alçıpan ile ters tavan yap"): çatısı kurulan verandada (K5b) tavan
    # omegası yavru makasların altında, kolon ve kirişlerin arasında (montaj rehberi alçıpanı bu omegalara vidalar)
    tv = {F["ad"] for F in veranda.cerceveler(g)[0]} if g["dis_verandalar"] and g["cati_tipi"] in K[veranda.KURAL]["cati_tipleri"] else set()
    hatlar = tavan.hatlar(g, {"aralik_asma": _cm(T["aralik_asma"]), "aralik_ters": _cm(T["aralik_ters"]), "en_kisa": T["en_kisa_cm"],
                              "sirt_100": T.get("sirt_100")}, uyarilar,
                          [{"ad": v["ad"], "poligon": [(v["rect"][0], v["rect"][1]), (v["rect"][2], v["rect"][1]), (v["rect"][2], v["rect"][3]),
                                                       (v["rect"][0], v["rect"][3])]} for v in g["dis_verandalar"] if v["ad"] in tv])
    hatlar += tavan.dis_duvar_hatlari(g, {"en_kisa": T["en_kisa_cm"], "sirt_100": T["sirt_100"]})       # K5b-2 (D-32)
    ow, oh = kesit["omega"]
    for i, h in enumerate(hatlar, 1):
        h["no"] = i
        sondan = g["baslangic"]["y" if h["eksen"] == "x" else "x"] == "max"            # hattın koştuğu eksende dizilimin başladığı uç
        # 100'lük iç duvarın üstü (sırtı yazılı hat) 100'lük duvar omegası: tam parçası duvar omegasının boyu (Lokman, 30 Ekim 07:04; D-32 ek)
        tam_h = _cm(T["parca_boyu_100"] - T["pay_100"]) if "sirt" in h else tam
        h["parcalar"], h["bosluk_cm"] = tavan.parcala(h["r0"], h["r1"], tam_h, T["en_kisa_cm"], sondan)
        for a, b in h["parcalar"]:
            s = h["s"]
            kutu = ([s - ow / 2, a, g["duvar_h"] - oh, s + ow / 2, b, g["duvar_h"]] if h["eksen"] == "x"
                    else [a, s - ow / 2, g["duvar_h"] - oh, b, s + ow / 2, g["duvar_h"]])
            parcalar.append({"kural": "tavan_omegasi_yerlesimi", "parca": "omega", "boy_cm": round(b - a, 4),
                             "geo": {"tip": "kutu", "kutu": kutu},
                             "bilgi": {"Tavan": g["tavan"], "Yer": h["yer"], "Hat": i, "Mahal": h["mahal"], **({"Sirt_cm": h["sirt"]} if "sirt" in h else {}),
                                       **({"Duvar": "dis"} if h.get("dis") else {})},
                             "aciklama": f"{h['eksen']} = {s:g}, {a:g}–{b:g}" + (f" ({h['not']})" if h.get("dis") else f" ({h['mahal']})" if h["mahal"]
                                                                                 else f" ({h['not']})"),
                             **({"onek": DIS_DUVAR} if h.get("dis") else {})})

    # tavan katmanı (K5b-2): asma dizme tavanın H'ı ve alçıpan gözleri
    Z = D["dizme_tavan"]
    parcalar += tavan_katmani.gozler(g, hatlar, {"aralik": _cm(Z["aralik"]), "son_en_kisa": Z["son_en_kisa_cm"], "en_kisa": T["en_kisa_cm"],
                                                 "sirt_60": Z["sirt_60"], "islak": Z["islak"], "kesit_h": kesit["tavan_h"],
                                                 "kalinlik": kesit["alcipan"], "omega_h": oh})

    # çatı: yalnız kuralın çatı tiplerinde
    for ad, adi, sinif in CATI_KATMANLARI:
        izin = K[ad].get("cati_tipleri")
        if izin and g["cati_tipi"] not in izin:
            kural_yok.append({"parca": adi, "sinif": sinif, "neden": girdi.cati_disi(g["cati_tipi"], ad, izin), "cati": g["cati_tipi"]})
            continue
        if g.get("cati_serit"):                                     # İE-24: girintili gövde (ana çatı + paralel cumba; `serit.py`)
            parcalar += _serit_katmani(ad, adi, sinif, g, D, kitap, kesit, kural_yok, uyarilar)
            continue
        if ad == "asik_sirasi":
            A = D[ad]
            parcalar += cati.asik(g, {"kesit_asik": kesit["asik"], "aralik": _cm(A["aralik"]), "tam": _cm(A["parca_boyu"] - A["pay"]),
                                      "en_kisa": A["en_kisa_cm"], "sacak_esigi": _cm(A["sacak_esigi"])})
        elif ad == "cati_kaplamasi":
            tur, neden = kaplama_turu(g, D[ad], uyarilar)
            if neden:
                kural_yok.append({"parca": adi, "sinif": sinif, "neden": neden})
                continue
            for p in cati.kaplama(g, kaplama_degerleri(D[ad], tur, kesit, g)):
                p["bilgi"]["Kaplama"] = tur
                parcalar.append(p)
        elif ad == "cati_izolasyonu":
            parcalar += tavan_katmani.izolasyon(g, {"kalinlik": kesit["izolasyon"]})
        elif ad == "bas_makas_betopani_yerlesimi":
            B = D[ad]
            levhalar, neden = cati.betopan(g, cati.betopan_degerleri(B, kesit))
            if neden:
                kural_yok.append({"parca": adi, "sinif": sinif, "neden": f"{ad}: {neden}"})
            parcalar += levhalar
        else:
            R = D[ad]
            dere = cati.dere(g, {"kesit_dere": kesit["dere"], "kesit_inis": kesit["inis"], "orta_esik_cm": _cm(R["orta_esik"]),
                                 "kose_basina": R["kose_basina"]})
            if R["orta_kurali"] != K[ad]["orta_kurali"]["beklenen"]:
                kural_yok.append({"parca": "iniş", "sinif": "IfcPipeFitting",
                                  "neden": f"liste kuralı inis_orta \"{R['orta_kurali']}\"; dere hattının inişi yalnız \"esik\" kuralıyla kurulur"})
                dere = [p for p in dere if p["parca"] != "inis"]
            parcalar += dere

    parcalar += _verandalar(g, D, K, kesit, kural_yok, uyarilar)
    return {"parcalar": parcalar, "kural_yok": kural_yok, "uyarilar": uyarilar, "hatlar": hatlar, "girdi": g, "cerceve": cati.cerceve(g),
            "degerler": D}
