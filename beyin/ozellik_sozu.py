"""İE-50 · Bayinin sohbette yazdığı prefabrik özellik ("iç duvarlar 100 olsun", "çatı sandviç panel", "tavan 2,80"): Standartlar formunun
değerlerine çevrilir. LLM çağrılmaz; bayinin kendi sözü cümle cümle okunur (K18). Yalnız formda olan değer okunur; başka değer ("iç duvar
80"), soru ve olumsuz söz okunmaz (K21): o cümle kalan sözde bırakılır.

Anahtarlar ve değerler formunkilerle birebir aynıdır (`kanal/talep_formu.OZELLIKLER`, `EK`); `testler/test_ie50_sohbet.py` denetler."""
from __future__ import annotations

import re

from . import celik_okuma as CO

EK = "Ek İstekler"
_AYRAC = re.compile(r",(?!\d)|\.(?!\d)|[;\n]|\s+(?:ve|bi\s*de|bir\s+de|ayrıca|artı)\s+", re.I)
_OLUMSUZ = re.compile(r"\b(?:olmasin|istemi\w+|istemez\w*|degil|kaldir\w*|iptal|yapma\w*)\b")
_SORU = re.compile(r"\b(?:mi|mu|mudur|midir|ne|nasil|kac|hangi|neden|niye|fark\w*)\b")
_BASKA_YER = re.compile(r"\b(?:veranda\w*|banyo\w*|mutfa\w*|salon\w*|yatak\w*|kapi\w*|oda\w*|wc)\b")


def _sayi(s: str) -> list[int]:
    """Cümledeki kalınlık ve yükseklik sayıları mm ya da cm olarak: "2 80" (2,80) → 280, "3 metre" → 300, "10 cm" → 10."""
    s = re.sub(r"\b([23]) (\d{2})\b", lambda m: m.group(1) + m.group(2), s)
    s = re.sub(r"\b([23]) 5(?=\s*(?:m\b|metre))", r"\g<1>50", s)
    s = re.sub(r"\b([23])(?=\s*(?:m\b|metre))", r"\g<1>00", s)
    return [int(x) for x in re.findall(r"\d+", s)]


_IC = re.compile(r"\bic (?:duvar\w*|bolme\w*|pano\w*|panel\w*)|\bicler\w*|\bara (?:duvar\w*|bolme\w*)")
_DIS = re.compile(r"\bdis (?:duvar\w*|pano\w*|panel\w*)|\bdislar\w*")


def _cumle(s: str) -> dict:
    """Tek cümlenin okuduğu özellikler; okunmazsa boş."""
    out: dict = {}
    ic, dis = _IC.search(s), _DIS.search(s)
    if ic and dis:                                             # "içler 60 dışlar 100": iki yarı ayrı okunur
        i = max(ic.start(), dis.start())
        a, b = _cumle(s[:i]), _cumle(s[i:])
        return {**a, **b} if a and b else {}
    n = _sayi(s)
    if ic:
        d = {100: "100 mm", 10: "100 mm", 60: "60 mm", 6: "60 mm"}
        deger = [d[x] for x in n if x in d]
        if len(deger) == 1 and len(n) == 1:
            out["İç Duvar"] = deger[0]
    elif dis:
        d = {160: "160 mm", 16: "160 mm", 100: "100 mm", 10: "100 mm"}
        deger = [d[x] for x in n if x in d]
        if len(deger) == 1 and len(n) == 1:
            out["Dış Duvar"] = deger[0]
    if re.search(r"\byuksek\w*|\btavan\w*", s) and not ic and not dis and not _BASKA_YER.search(s):
        deger = [x for x in n if x in (250, 280, 300)]
        if len(deger) == 1 and len(n) == 1:
            out["Pano Yüksekliği"] = f"{deger[0]} cm"
    if "duvar" not in s:
        kap = {"sandviç panel": r"\bsandvi\w+", "shingle + OSB + membran": r"\bshing\w+|\bsingil\w*|\bsingel\w*|\bsingl\w+",
               "kiremit desen sac + OSB + nem bariyeri": r"\bkiremit\w*", "tek kat panel": r"\btek kat(?:li)? panel\w*", "trapez sac": r"\btrapez\w*"}
        bulunan = [ad for ad, rx in kap.items() if re.search(rx, s)]
        if len(bulunan) == 1:
            out["Çatı Kaplaması"] = bulunan[0]
    pencere = re.search(r"\b(?:pencere\w*|dograma\w*|pvc\w*|cerceve\w*|cam\w*)\b", s)
    renk = {"antrasit": bool(re.search(r"\bantrasit\w*|\bgri\w*|\bfume\w*", s)), "beyaz": bool(re.search(r"\bbeyaz\w*", s)), "kirmizi": bool(re.search(r"\bkirmizi\w*|\bbordo\w*", s))}
    if pencere and sum(renk.values()) == 1 and (renk["antrasit"] or renk["beyaz"]):
        out["Pencere Rengi"] = "antrasit gri" if renk["antrasit"] else "beyaz"
    elif re.search(r"\bcati\w*", s) and not pencere and sum(renk.values()) == 1 and (renk["antrasit"] or renk["kirmizi"]):
        out["Çatı Kaplama Rengi"] = "antrasit gri" if renk["antrasit"] else "kırmızı (RAL 3009)"
    if re.search(r"\bters tavan\w*", s):
        out["Tavan"] = "ters tavan"
    elif re.search(r"\basma tavan\w*", s):
        out["Tavan"] = "alçıpan asma tavan"
    ek = []
    if re.search(r"\balcipan\w*", s) and re.search(r"\bic\b|\bduvar\w*|\bicler\w*", s) and "tavan" not in s:
        ek.append("iç duvarlarda alçıpan kaplama")
    if re.search(r"\byali baski\w*|\blata\w*", s):
        ek.append("H profilde lata, köşelerde yalı baskı")
    if re.search(r"\bcift kat\w* (?:mineral )?(?:yun\w*|yalitim\w*|izolasyon\w*)|\bcift yun\w*", s):
        ek.append("çatıda çift kat mineral yün")
    if ek:
        out[EK] = "; ".join(ek)
    return out


ADLAR = {"İç Duvar": "iç duvar", "Dış Duvar": "dış duvar", "Pano Yüksekliği": "pano yüksekliği", "Çatı Kaplaması": "çatı kaplaması",
         "Çatı Kaplama Rengi": "çatı rengi", "Tavan": "", "Pencere Rengi": "pencere rengi", EK: ""}


# formun değerleri (standart ilk sırada)
DEGERLER = {"Pano Yüksekliği": ("250 cm", "280 cm", "300 cm"), "Dış Duvar": ("100 mm", "160 mm"), "İç Duvar": ("60 mm", "100 mm"),
            "Çatı Kaplaması": ("trapez sac", "sandviç panel", "kiremit desen sac + OSB + nem bariyeri", "tek kat panel", "shingle + OSB + membran"),
            "Çatı Kaplama Rengi": ("antrasit gri", "kırmızı (RAL 3009)"), "Tavan": ("alçıpan asma tavan", "ters tavan"),
            "Pencere Rengi": ("beyaz", "antrasit gri")}
EKLER = ("iç duvarlarda alçıpan kaplama", "H profilde lata, köşelerde yalı baskı", "çatıda çift kat mineral yün")


def formda_mi(anahtar: str, deger) -> bool:
    """Satır formun kendi satırı ve değeri mi (LLM'in serbest yazdığı özellik değil)."""
    return deger in DEGERLER.get(anahtar, ()) or (anahtar == EK and all(x in EKLER for x in str(deger or "").split("; ")))


def yazi(bo: dict) -> list[str]:
    """Okunan özelliklerin bayiye yazılışı: ["iç duvar 100 mm", "çatı kaplaması sandviç panel"]."""
    return [f"{ADLAR.get(a, a)} {v}".strip() for a, v in bo.items()]


def oku(metin: str | None) -> tuple[dict, str]:
    """(okunan özellikler, kalan söz). Aynı özellik iki ayrı değerle yazılmışsa hiçbiri okunmaz."""
    bo: dict = {}
    kalan, cakisan = [], set()
    for ham in _AYRAC.split((metin or "").strip()):
        ham = (ham or "").strip()
        if not ham:
            continue
        # "bütün pencereler beyaz değil antrasit olsun", "iç duvar 60 değil 100 olsun" (canlı, 27 Aralık 2026 03:51): "değil"den önceki değer bırakılır
        s = re.sub(r"\b(?:(?:trapez|tek kat|sandvi\w+|kiremit\w*|shing\w+) )?(?:desen )?\w+ degil (?=\w)", "", CO.norm(ham))
        c = {} if "?" in ham or _SORU.search(s) or _OLUMSUZ.search(s) else _cumle(s)
        if not c:
            kalan.append(ham)
            continue
        for a, v in c.items():
            if a == EK and bo.get(a):
                bo[a] = "; ".join(dict.fromkeys(bo[a].split("; ") + v.split("; ")))
            elif a in bo and bo[a] != v:
                cakisan.add(a)
            else:
                bo[a] = v
    for a in cakisan:
        bo.pop(a, None)
    if cakisan:
        return bo, (metin or "").strip()
    return bo, ", ".join(kalan)
