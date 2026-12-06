"""Hakem: rehberli evlerde saçak sacı, dere ve köşe birleşimi (İş 1, D-183'ün ilk işi; Lokman 29-30 Kasım 2026).

Kod düzeltmesi yok: bu modül yalnız ölçer ve bulgu yazar. Test `test_hakem_sacak_dere.py` bulguları bilinen açıklarla kıyaslar.

Lokman'ın sözleri (UTC):
- 29 Kasım 22:32:11 kart: "veranda paneli" = "Verandanın saçak sacı ve deresi" (ayrı veranda kuralı yok).
- 30 Kasım 07:03:41: "1- mesela kubbede saçak sacı var ama dere yok, ama ana çatıda nerede saçak sacı varsa orada dere var
  2- ben şimdilik rehberlere bakacağım onlar görsel olduğu için daha doğru mühendis inişlerde hata yapmış olabilir ...
  4- saçak omega, saçak sacı ve dereleri aynı boy alabilirsin 5- ... 2 derenin 90 derecelik açı ile birleşmesi doğru yapılmış
  sadece içlerinde parça kalmış usta sahada 45 derecelik açı ile kesip 2 derenin tam birleşim yerini bir birine oturtuyor ..."

Ölçüler (eşik 1 cm, Lokman'a 29 Kasım önerildi, 30 Kasım cevabıyla):
- K1 eşleşme: ana çatıda ve verandada saçak sacı olan her kenarda dere, dere olan her kenarda saçak sacı. Kubbede sac var, dere yok.
- K2 boy: saçak sacı ile dere aynı boy; iki uçta fark en çok 1 cm. Ucu dik bir dereye dayanıyorsa uç K3'e gider.
- K3 köşe: dik birleşen iki dere 45° kesilir, biri ötekinin içine girmez (veride dış köşede `gonye`, iç köşede `gonye_ic`; BK-114, D-208).
- K1 panel: verandanın panelinin deresinde (`adim: sundurma`) derenin sacı panelin ön kenarındaki özel büküm saçak sacıdır; boyu
  dereyle K2'deki gibi kıyaslanır (Lokman, karar kartı 2 Aralık 2026 20:14:19 UTC, soru "Veranda deresinin üstündeki sac için hakem
  hangi kuralı uygulasın?": "Panelin saçak sacı yeter").
- K5 iniş: listeyle kıyas hakem değil (söz 2); rehberdeki sayı bilgi olarak yazılır.
"""
from __future__ import annotations

import copy
import json
import re
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))

LISTE = KOK / "testler" / "paket" / "hakem" / "rehberli_evler.json"
ESIK = 1.0          # cm
DERE_EN = 16.0      # cm: dik derenin dış yüzüne dayanan uç (dere 15 cm + sac)
SACAK_PAYI = 5.0    # cm: dere kenarı ile saçak sacının yüzü + saçak arasındaki eşleşme payı


def evler() -> list[dict]:
    return json.loads(LISTE.read_text(encoding="utf-8"))["evler"]


def veri(ev: dict) -> tuple[dict, list[dict] | None]:
    """Rehberin verisi (sahne.js'in okuduğu) ve yükleme listesinin satırları; main'deki koddan."""
    if ev.get("veri"):
        return json.loads((KOK / ev["veri"]).read_text(encoding="utf-8")), None
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import veri as V
    ie = json.loads((KOK / ev["is_emri"]).read_text(encoding="utf-8"))
    tavan = ev.get("tavan")
    L = uret.listeler(copy.deepcopy(ie), [tavan] if tavan else None)
    if "neden" in L:
        raise RuntimeError(f"{ev['ad']}: liste kurulmadı: {L['neden']}")
    S = L[tavan if tavan else next(iter(L))]["satirlar"]
    with tempfile.TemporaryDirectory() as t:
        km = uret.kart_modeli(copy.deepcopy(ie), Path(t), "X")
        if "neden" in km:
            raise RuntimeError(f"{ev['ad']}: kart modeli kurulmadı: {km['neden']}")
        try:
            d = V.kur(copy.deepcopy(ie), Path(t) / "kart", "X", copy.deepcopy(S), ev["ad"])
        finally:
            G.lento_ayarla({})
    return d, S


def _f(x: float) -> str:
    return f"{x:.1f}".replace(".", ",").replace(",0", "")


def _kutu(e: dict) -> tuple[float, float, float, float] | None:
    v = (e.get("mesh") or {}).get("v")
    if not v:
        return None
    xs, ys = v[0::3], v[1::3]
    return min(xs), max(xs), min(ys), max(ys)


def bulgular(ev: dict, d: dict, satirlar: list[dict] | None) -> list[dict]:
    """[{kural, ev, yer, beklenen, cikan}] — yalnız farklar; K5 bilgi satırı `bilgi: True`."""
    ad = ev["ad"]
    out: list[dict] = []
    hatlar = d.get("dere", {}).get("hatlar", [])
    sacak = d.get("sacak", [])

    def sac_araligi(s):
        return (s.get("f0", s["a0"]), s.get("f1", s["a1"]))

    def esle(h):
        o = "h" if h["yon"] == "x" else "v"
        aday = [s for s in sacak if s["o"] == o and s["out"] == h["out"]
                and abs(h["kenar"] - (s["face"] + s["out"] * 30.2)) < SACAK_PAYI
                and min(h["a1"], sac_araligi(s)[1]) > max(h["a0"], sac_araligi(s)[0])]
        return aday

    VADI_UZAMA = 10.0   # cm (BK-117, D-212; Lokman, 6 Aralık 2026 05:46:32 UTC: "dereyi 10 cm kubbeye doğru sola doğru uzak")
    vadi_uclari = [p for y in (d.get("yuz") or {}).values() for p in (y.get("dere") or [])]

    def vadi_ucu(h, a_d, a_s):
        """Derenin bu ucu bir vadinin ucundaysa dere sacdan 10 cm öteye uzar (ters mahyanın suyu dereye dökülür): beklenen sac ucu ± 10."""
        if not d.get("d212"):                                   # şimdilik yalnız `rehber.surum: "D-212"` yazan evde (63 m²); öteki evlerde dere sac ucunda biter
            return False
        i = 0 if h["yon"] == "x" else 1
        if not any(abs(p[1 - i] - h["kenar"]) <= 2 and abs(p[i] - a_s) <= 2 for p in vadi_uclari):
            return False
        return abs(abs(a_d - a_s) - VADI_UZAMA) <= ESIK and (min(h["a0"], h["a1"]) < a_s < max(h["a0"], h["a1"]))

    def dik_dere_ucu(h, a):
        """Hattın `a` ucu dik bir derenin çizgisine dayanıyor mu: o dere."""
        for k in hatlar:
            if k is h or k["yon"] == h["yon"]:
                continue
            if abs(a - k["kenar"]) <= DERE_EN and k["a0"] - DERE_EN <= h["kenar"] <= k["a1"] + DERE_EN:
                return k
        return None

    # K1 ve K2: her dere hattı
    eslesen = set()
    for h in hatlar:
        if h.get("adim") == "sundurma":                 # K1 panel: derenin sacı panelin özel büküm saçak sacı
            su = next((q for q in d.get("sundurma", []) if q["out"] == h["out"] and abs(h["kenar"] - q["yo"]) < SACAK_PAYI
                       and q.get("sacak")), None)
            if su is None:
                out.append(dict(kural="K1 saçak sacı ↔ dere", ev=ad, yer=f"{h['ad']} deresi",
                                beklenen="derenin üstünde panelin saçak sacı", cikan="saçak sacı yok"))
                continue
            f0, f1 = su["x0"] + min(a for a, _ in su["sacak"]), su["x0"] + max(b for _, b in su["sacak"])
            for uc, a_d, a_s in (("başta", h["a0"], f0), ("sonda", h["a1"], f1)):
                if abs(a_d - a_s) > ESIK and not vadi_ucu(h, a_d, a_s):
                    out.append(dict(kural="K2 boy", ev=ad, yer=f"{h['ad']} ({uc})",
                                    beklenen=f"dere ucu sac ucuyla aynı (en çok {_f(ESIK)} cm)",
                                    cikan=f"dere {_f(a_d)}, sac {_f(a_s)}: fark {_f(abs(a_d - a_s))} cm"))
            continue
        aday = esle(h)
        if not aday:
            out.append(dict(kural="K1 saçak sacı ↔ dere", ev=ad, yer=f"{h['ad']} deresi",
                            beklenen="derenin üstünde saçak sacı", cikan="saçak sacı yok"))
            continue
        for s in aday:
            eslesen.add(s["ad"])
        f0 = min(sac_araligi(s)[0] for s in aday)
        f1 = max(sac_araligi(s)[1] for s in aday)
        for uc, a_d, a_s in (("başta", h["a0"], f0), ("sonda", h["a1"], f1)):
            fark = abs(a_d - a_s)
            if fark <= ESIK:
                continue
            k = dik_dere_ucu(h, a_d)
            if k is not None:
                continue   # köşe birleşimi: K3
            if vadi_ucu(h, a_d, a_s):
                continue   # vadi ucu: dere 10 cm uzar (kural tablosu `vadi_ucu`)
            out.append(dict(kural="K2 boy", ev=ad, yer=f"{h['ad']} ({uc})",
                            beklenen=f"dere ucu sac ucuyla aynı (en çok {_f(ESIK)} cm)",
                            cikan=f"dere {_f(a_d)}, sac {_f(a_s)}: fark {_f(fark)} cm"))
    for s in sacak:
        if s["ad"] not in eslesen:
            out.append(dict(kural="K1 saçak sacı ↔ dere", ev=ad, yer=s["ad"],
                            beklenen="saçak sacının altında dere", cikan="dere yok"))

    # Ek parçalar (kart modelinden gelen dere ve saçak sacı; ör. 63 m² verandası ve kubbe)
    ek = d.get("ek", [])
    ek_dere = [e for e in ek if e.get("ad") == "Metal dere"]
    ek_sac = [e for e in ek if re.search(r"(?i)saçak sacı", e.get("ad", ""))]
    for e in ek_dere:
        b = _kutu(e)
        ust = [s for s in ek_sac if (bb := _kutu(s)) and bb[0] <= b[1] + SACAK_PAYI and bb[1] >= b[0] - SACAK_PAYI
               and bb[2] <= b[3] and bb[3] >= b[2] and "ubbe" not in s["ad"]]
        boy = max(b[1] - b[0], b[3] - b[2])
        if not ust:
            out.append(dict(kural="K1 saçak sacı ↔ dere", ev=ad, yer=f"verandanın deresi ({_f(boy)} cm, ek parça)",
                            beklenen="derenin üstünde saçak sacı (ana çatıyla aynı, 30 cm)", cikan="saçak sacı yok"))
        out.append(dict(kural="K2 boy", ev=ad, yer=f"verandanın deresi (ek parça)",
                        beklenen="standart dere (ana çatının deresi)", cikan="kutu dere, standart kesit değil"))
    kubbe_dere = [e for e in ek_dere if "ubbe" in e.get("ad", "")]
    for e in kubbe_dere:
        out.append(dict(kural="K1 kubbe", ev=ad, yer="kubbe", beklenen="kubbede dere yok", cikan="dere var"))

    # K3: dik birleşen dereler
    goruldu = set()
    for h in hatlar:
        for uc, a in (("başta", h["a0"]), ("sonda", h["a1"])):
            k = dik_dere_ucu(h, a)
            if k is None:
                continue
            cift = tuple(sorted((h["ad"], k["ad"])))
            if cift in goruldu:
                continue
            goruldu.add(cift)
            if (h.get("gonye") and k.get("gonye")) or (h.get("gonye_ic") and k.get("gonye_ic")):
                continue
            out.append(dict(kural="K3 köşe", ev=ad, yer=f"{h['ad']} ile {k['ad']} köşesi",
                            beklenen="iki dere 45° kesilir, 90° birleşir; biri ötekinin içine girmez",
                            cikan="uçlar düz, dere parçası ötekinin içinde kalır"))

    # K5 iniş: bilgi
    inis_r = len(d.get("dere", {}).get("inisler", [])) + sum(1 for e in ek if e.get("ad") == "Metal dere inişi")
    inis_l = None
    if satirlar:
        inis_l = sum(int(s.get("adet") or 0) for s in satirlar if (s.get("kalem") or "").startswith("Metal dere inişi aparatı"))
    elif d.get("dere", {}).get("liste"):
        m = re.search(r"iniş takımı (\d+)", d["dere"]["liste"])
        inis_l = int(m.group(1)) if m else None
    out.append(dict(kural="K5 iniş (bilgi)", ev=ad, yer="bütün çatı", beklenen="hakem yok (liste hakem değil)",
                    cikan=f"rehber {inis_r}, liste {inis_l if inis_l is not None else '—'}", bilgi=True))
    return out


def dudak() -> dict:
    """Saçak omegasının dudağı, tek kod (sahne.js); bütün evlerde aynı."""
    js = (KOK / "araclar" / "paket" / "rehber" / "sahne.js").read_text(encoding="utf-8")
    m = re.search(r"lc\(uD \+ SAC / 2, H - 3, uD \+ ([\d.]+), H - ([\d.]+),", js)
    sac = float(re.search(r"SAC = ([\d.]+);", js).group(1))
    dx, dy = float(m.group(1)) - sac / 2, 3 - float(m.group(2))
    import math
    return {"boy": math.hypot(dx, dy), "aci": math.degrees(math.atan2(dx, dy))}


def tablo() -> list[dict]:
    rows = []
    for ev in evler():
        try:
            d, S = veri(ev)
        except Exception as e:  # noqa: BLE001
            rows.append(dict(kural="kurulum", ev=ev["ad"], yer="rehber", beklenen="rehber kurulur", cikan=str(e)[:160]))
            continue
        rows += bulgular(ev, d, S)
    return rows


if __name__ == "__main__":
    r = tablo()
    print(json.dumps({"dudak": dudak(), "bulgular": r}, ensure_ascii=False, indent=1))
