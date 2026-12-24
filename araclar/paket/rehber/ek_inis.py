"""BK-164 (D-274) · Kart modelinin vermediği iki dere inişi: `rehber.ek_inis: "mahal_ucu_ve_on_orta"` (şimdilik yalnız 63 m²).

Yükleme listesi 63 m² evde 6 iniş sayar; rehber 4 iniş çiziyordu. Lokman, 23 Aralık 2026 21:35:12 UTC: "Listemizdeki gibi olsun".

5. iniş, köşe kırmasının (veranda çatısı) deresinin açık ucunda: evin o uçtaki köşe direğinin hizasında iner (`kose_inisi`; Lokman,
   2 Aralık 2026 17:29:22 UTC: "köşeye yakın dereleri her zaman köşe direği hizasında indir"). Onaylı örnekler 85 m² katalog evi ve
   37 m² ev; mühendisin montaj paftasında bu yerde iniş işareti var.
6. iniş, ön derenin ortasında: ortaya en yakın, yanında pencere ya da kapı olmayan H profilinin önünde iner (Lokman, 23 Aralık 2026
   21:50:59 UTC: "6. inişte 1 ve 2 nin tam ortasındaki en yakın H'tan aşağıya insin"; 21:50:26 UTC: "ortay en yakın pencereye denk
   gelmeyen H'tan aşağıya insin"). Arka derenin ortasında iniş yok (22:00:03 UTC, kart: "Hayır, toplam 6 iniş").

Yerler evin verisinden çıkar: dere hatları, dış köşe direkleri, H profilleri, panoların açıklıkları. Yer bulunamazsa ya da iki H eşit
uzaklıktaysa rehber açık hatayla durur (K21). Kural satırı `kurallar/rehber/sac_parcalari.json › ek_inis`.
"""
from __future__ import annotations

from . import sac_sozleri as SS

ESIK = 0.6                   # cm: iki düzlemin aynı sayıldığı fark (öteki rehber modülleriyle aynı)
BORU_YARISI = 3.0            # cm: kart modelinin iniş kutusunun yarısı; boru köşe direğinin ucundan bu kadar içeride (`girinti.kur` › `yar`)


def _acik_uc_inisi(h: dict, posts: list[dict], Desteklenmiyor, _r) -> dict:
    """Mahalin deresinin komşu dereyle birleşmeyen ucundaki iniş: o uçtaki dış köşe direğinin hizasında."""
    acik = [u for u in ("a0", "a1") if u not in h.get("gonye", [])]
    if len(acik) != 1:
        raise Desteklenmiyor(f"`rehber.ek_inis`: {h['ad']} deresinin açık ucu {len(acik)}; bir uç beklenir")
    uc, i = h[acik[0]], 0 if h["yon"] == "x" else 1                      # i: hat boyunca eksen (x: 0, y: 1)
    dis, yon = (3 if h["out"] > 0 else 1) - i, 1 if acik[0] == "a0" else -1   # dış yüzün kutudaki sırası; dereden dışarı −yon yönünde
    # Köşe direği derenin altındaki dış yüzdedir (saçak payı kadar içeride); dereye bakan kenarı ucun `kose_yakin` kadar yakınındadır.
    aday = []
    for p in posts:
        if p.get("ic") or not 0 < h["out"] * (h["kenar"] - p["rect"][dis]) <= SS.kose_yakin() + ESIK:
            continue
        kenar = p["rect"][i + 2] if yon > 0 else p["rect"][i]
        if 0 <= yon * (uc - kenar) <= SS.kose_yakin():
            aday.append((p, kenar))
    if len(aday) != 1:
        raise Desteklenmiyor(f"`rehber.ek_inis`: {h['ad']} deresinin açık ucunda {len(aday)} köşe direği var; bir direk beklenir")
    p, kenar = aday[0]
    boru = _r(kenar - yon * BORU_YARISI)
    ad = {("y", 1): "ön", ("y", -1): "arka", ("x", 1): "sol", ("x", -1): "sağ"}[h["yon"], yon]
    return {"hat": h["ad"], "s": boru, "yuz": _r(p["rect"][dis]), "duvar": f"evin köşesi ({h['ad']} deresinin {ad} ucu)",
            "dis": i, "kose": True, "boru": boru, "direk": True}         # ağız: derenin ucundan 6 cm içeride (`sahne.js`)


def _orta_inis(h: dict, yuz: float, hs: list[dict], panels: list[dict], Desteklenmiyor, _r) -> dict:
    """Ön derenin ortasına en yakın, yanında açıklık olmayan H profilinin önündeki iniş."""
    orta = (h["a0"] + h["a1"]) / 2
    duvarda = [p for p in panels if p["o"] == "h" and p["duvar"] == "dis" and abs(p["rect"][1] - yuz) < ESIK]
    acik = [p for p in duvarda if p.get("op") or p.get("ops")]
    aday = sorted((abs(k["xy"][0] - orta), k["xy"][0]) for k in hs
                  if k["o"] == "h" and abs(k["xy"][1] - k["t"] / 2 - yuz) < ESIK
                  and not any(min(abs(p["rect"][0] - k["xy"][0]), abs(p["rect"][2] - k["xy"][0])) < ESIK for p in acik))
    if not aday:
        raise Desteklenmiyor("`rehber.ek_inis`: ön duvarda yanında pencere ya da kapı olmayan H profili yok")
    if len(aday) > 1 and aday[1][0] - aday[0][0] < ESIK:
        raise Desteklenmiyor(f"`rehber.ek_inis`: ön derenin ortasına iki H profili eşit uzaklıkta (x {aday[0][1]:g} ve {aday[1][1]:g} cm)")
    x = _r(aday[0][1])
    return {"hat": h["ad"], "s": x, "yuz": _r(yuz), "duvar": "ön duvarda, derenin ortasına en yakın H profili", "dis": 0, "kose": False,
            "boru": x, "agiz": x}


def ekle(inisler: list[dict], dere_hat: list[dict], mahal_hatlari: list[str], hs: list[dict], panels: list[dict], posts: list[dict],
         Desteklenmiyor, _r) -> list[dict]:
    """Verilen inişlerin ardına 5. ve 6. inişi ekler; var olan inişlerin yeri ve sırası değişmez."""
    mahal = [h for h in dere_hat if h["ad"] in mahal_hatlari]
    on = [h for h in dere_hat if h["yon"] == "x" and h["out"] < 0]
    if len(mahal) != 1 or len(on) != 1:
        raise Desteklenmiyor(f"`rehber.ek_inis` bir köşe kırması deresi ve bir ön dere ister; evde {len(mahal)} ve {len(on)} var")
    on_inis = [i for i in inisler if i["hat"] == on[0]["ad"]]
    if len(on_inis) != 2 or len({i["yuz"] for i in on_inis}) != 1:
        raise Desteklenmiyor(f"`rehber.ek_inis`: ön derenin iki ucunda birer iniş beklenir; {len(on_inis)} iniş var")
    return inisler + [_acik_uc_inisi(mahal[0], posts, Desteklenmiyor, _r),
                      _orta_inis(on[0], on_inis[0]["yuz"], hs, panels, Desteklenmiyor, _r)]


def adim_metni(p: str, inisler: list[dict], Desteklenmiyor) -> str:
    """Dere adımının yazısı (Sade Teknik Türkçe, D-70): inişlerin yeri ve iki yeni cümle. `inisler`: `ekle`'nin döndürdüğü liste."""
    eski = "iniş: her saçak hattının uçlarında (motorun kart modeli); boru saçağın altındaki duvarın ucunda."
    if eski not in p:
        raise Desteklenmiyor("`rehber.ek_inis`: dere adımında inişlerin yerini yazan cümle bulunamadı")
    uc = inisler[-2]["duvar"].split("(")[1].rstrip(")")                   # "veranda çatısı deresinin ön ucu"
    return (p.replace(eski, f"iniş: {len(inisler) - 1} iniş saçak hatlarının uçlarında, 1 iniş ön derenin ortasında. Uçtaki boru saçağın altındaki duvarın ucunda.")
            + f" {uc[:1].upper()}{uc[1:]}ndaki inişi evin köşe direğinin hizasında indirin. "
            "Ön derenin ortasındaki inişi pencereye denk gelmeyen en yakın H profilinin önünde indirin.")


def pafta_metni(inisler: list[dict]) -> str:
    """İniş kartının "Pafta" satırı: hangi iniş nereden geldi."""
    return (f"{len(inisler)} iniş: {len(inisler) - 2} iniş motorun kart modelinden; veranda deresinin ucundaki ve ön derenin ortasındaki iniş "
            "yükleme listesinin adediyle (Lokman, 23.12.2026)")
