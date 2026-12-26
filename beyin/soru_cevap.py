"""İE-50 · Bayinin sorusuna planın kendisinden cevap ve "başka ev göster" sözlerinin okunması. LLM çağrılmaz (K05): LLM mesajın soru
olduğunu söyler, burada bayinin kendi sözü okunur (K18) ve cevap plan kaydından yazılır.

Neden (canlı deneme, 26–27 Aralık 2026): "kaç metrekare bu ev", "çatısı nasıl", "fiyata neler dahil", "daha küçüğü yok mu", "iki planın farkı
ne", "3 gündür teklif bekliyorum" aynı fiyat cümlesini alıyordu. Kural: cevabı kayıtta olan soru cevaplanır; olmayan soru uydurulmaz, Lokman'a
iletilir ve bayiye iletildiği yazılır."""
from __future__ import annotations

import copy
import json
import re

from . import celik_okuma as CO
from . import secenek as SC
from .katalog import Katalog

FIYAT = "Fiyat ve teslim süresi teklifte yazar."
ILETTIM = "Bu sorunun cevabı bende yok. Lokman Bey'e ilettim; size dönüş yapacak."
GECIKME = "Beklettiğimiz için özür dileriz. Lokman Bey'e haber verdim; size dönüş yapacak."
ONERI = "Müşterinize kaç odalı ev gerekiyor? Seçin, uygun evleri resimleriyle göstereyim."
ONERI_ODALARI = ("2+1", "3+1", "4+1")

# Konu → bayinin sözü (`CO.norm`: küçük harf, Türkçe harfsiz, noktalamasız). Sıra cevabın sırasıdır.
_KONU = (
    ("gecikme", re.compile(r"\b(teklif\w*|fiyat\w*|siparis\w*|plan\w*|proje\w*|cevap|donus)\b.*\b(bekli\w+|gelmedi\w*|gelmiyor|gecikti\w*|unuttunuz|nerede|nerde|ne durumda|ne oldu|ne alemde|cikmadi)\b"
                           r"|\b(bekliyorum|bekliyoruz|donus (?:yok|olmadi|yapilmadi)|cevap yok|arayan (?:yok|olmadi)|kac gundur|gunlerdir)\b")),
    ("oda", re.compile(r"\b(salon\w*|mutfa\w+|oda\w*|banyo\w*|wc|tuvalet\w*|hol\w*|veranda\w*|antre\w*)\b.*\b(kac (?:m2|metre\w*|m 2|mt2)|buyuklug\w+|olcu\w*|metrekare\w*)\b"
                       r"|\bodalar\w*\b.*\b(kac|ne kadar|nasil|buyuklug\w+|olcu\w*)\b|\boda olculeri\b")),
    ("alan", re.compile(r"\bkac (?:m2|m 2|metrekare|metre kare|mt2)\b|\b(?:metrekaresi|m2si|alani|yuzolcumu|brut\w*|net alan\w*)\b")),
    ("olcu", re.compile(r"\b(?:dis )?(?:olcu(?:su|leri|sunu|lerini)|ebat\w*|boyut\w*)\b|\beni boyu\b|\bkaca kac\b|\ben boy\b|\bcephesi kac\b")),
    ("yukseklik", re.compile(r"\byukseklig\w*|\byuksekligi\b|\btavan (?:kac|yuksek\w*)\b|\bkac metre yuksek\w*")),
    ("cati", re.compile(r"\bcati\w*\b")),
    ("duvar", re.compile(r"\bduvar\w*\b.*\b(kac|kalin\w*|ne|nasil|hangi)\b|\bpanel kalin\w*")),
    ("dahil", re.compile(r"\bdahil\w*\b|\bneler var\b|\bicinde ne(?:ler)? var\b|\bpaket\w*\b.*\bne\w*|\bstandart\w*\b|\bozellik\w*\b")),
    ("pencere", re.compile(r"\bkac (?:tane )?(?:pencere|kapi|cam)\w*|\bpencere\w* kac\b|\bpencere\w* olcu\w*")),
)
# Cevabı kayıtta olmayan konular: Lokman'a gider (uydurma yok)
_BILINMEYEN = re.compile(r"\b(garanti\w*|taksit\w*|vade\w*|kredi\w*|odeme\w*|pesin\w*|kapora\w*|nakliye\w*|kargo\w*|gonderim\w*|sevk\w*|montaj\w*|kurulum\w*|ruhsat\w*|izin\w*|"
                         r"belediye\w*|imar\w*|beton\w*|temel\w*|zemin\w*|elektrik\w*|tesisat\w*|klozet\w*|dolap\w*|yalitim\w*|izolasyon\w*|deprem\w*|kar yuku|yangin\w*|sigorta\w*|"
                         r"fatura\w*|kdv|sertifika\w*|ihracat\w*|yurt disi\w*|indirim\w*|iskonto\w*|kampanya\w*|omru|kac yil|dayanikli\w*|isitma\w*|soba\w*|klima\w*)\b")


def _tr(ad: str) -> str:
    """Planın mahal adı bayi yazısıyla: "SALON VE MUTFAK" → "Salon ve mutfak", "Y.ODASI 2" → "Yatak odası 2"."""
    s = SC._kucuk(ad).replace("y.odası", "yatak odası").replace("y. odası", "yatak odası").replace("e.yatak", "ebeveyn yatak")
    s = {"wc": "WC", "hol": "Hol"}.get(s, s)
    return (("İ" if s[:1] == "i" else s[:1].upper()) + s[1:]) if s else s


def _m(cm: float) -> str:
    return f"{cm / 100:.2f}".replace(".", ",") + " m"


def _m2(v: float) -> str:
    return SC._m2_yazi(v) + " m²"


def konular(metin: str | None) -> list[str]:
    s = CO.norm(metin)
    out = [ad for ad, rx in _KONU if rx.search(s)]
    if "gecikme" in out:
        return ["gecikme"]                                        # "teklif ne durumda": plan sorusu değil
    if "oda" in out:
        out = [x for x in out if x not in ("alan", "olcu")]        # "salon kaç metrekare": evin alanı değil
    return out


def bilinmeyen_konu(metin: str | None) -> bool:
    return bool(_BILINMEYEN.search(CO.norm(metin)))


def kodlar(metin: str | None, katalog) -> list[dict]:
    """Bayinin yazdığı ev kodlarının görünür kayıtları (yazılış sırasıyla, tekrarsız)."""
    out: list[dict] = []
    for m in re.finditer(r"\b(PA|KT|Ç|C|P)\s*[-.]?\s*(\d{1,4})(?:\s*-?\s*([A-ZÇ]))?\b", (metin or "").upper().replace("İ", "I")):
        a = next((x for x in (katalog.aday("".join(filter(None, m.groups()))), katalog.aday(m.group(1) + m.group(2))) if x), None)
        if a is not None and all(a["kod"] != x["kod"] for x in out):
            out.append(a)
    return out


# ───────────────────────── plandan cevap ─────────────────────────
def _plan(ie: dict):
    from motor import geometry as G
    return G.kur(copy.deepcopy(ie))


def _alan(ie: dict, aday: dict | None, plan) -> str:
    if plan is not None:
        from motor import dxf_out
        return f"Evin alanı {dxf_out.alan_yazisi(plan)}."             # ön onay antedinin yazısı (M-18; tek kaynak)
    if aday and aday.get("katalog_m2") is not None:
        ek = [f"kapalı {_m2(aday['kapali_m2'])}"] if aday.get("kapali_m2") is not None else []
        ek += [f"{SC.acik_alan_adi(aday)} {_m2(aday['veranda_m2'])}"] if (SC._f(aday.get("veranda_m2")) or 0) > 0 else []
        return f"Evin alanı {_m2(aday['katalog_m2'])}" + (f" ({', '.join(ek)})" if ek else "") + "."
    return ""


def _olcu(ie: dict, aday: dict | None, plan) -> str:
    d = (ie.get("yapi") or {}).get("dis_olcu_cm") or {}
    if d.get("x") and d.get("y"):
        return f"Evin dış ölçüsü {_m(float(d['x']))} x {_m(float(d['y']))}."
    o = ((aday or {}).get("ozet") or {}).get("dis_olcu_cm")
    return f"Evin dış ölçüsü {_m(float(o[0]))} x {_m(float(o[1]))}." if o else ""


def _yukseklik(ie: dict, aday: dict | None, plan) -> str:
    h = (ie.get("yapi") or {}).get("duvar_yuksekligi_cm")
    return f"Pano yüksekliği {_m(float(h))}." if h else ""


def _cati(ie: dict, aday: dict | None, plan) -> str:
    ad = SC._kucuk((aday or {}).get("cati_adi") or ((aday or {}).get("sunum") or {}).get("cati_adi") or "")
    ad = ad or {"besik": "beşik çatı", "tek_egim": "tek eğimli çatı", "tek_egimli": "tek eğimli çatı", "kirma": "kırma çatı",
                "teras": "teras çatı"}.get(str((ie.get("cati") or {}).get("tip") or ""), "")
    if not ad:
        return ""
    return f"Çatı: {ad}." + (" Planı onaylayınca başka çatı da seçebilirsiniz." if (aday or {}).get("varyantlar") else "")


def _duvar(ie: dict, aday: dict | None, plan) -> str:
    t = (ie.get("yapi") or {}).get("duvar_kalinligi_cm") or {}
    if not (t.get("dis") and t.get("ic")):
        return ""
    return f"Dış duvar {float(t['dis']) * 10:g} mm, iç duvar {float(t['ic']) * 10:g} mm."


def _odalar(ie: dict, aday: dict | None, plan) -> str:
    if plan is not None:
        o = {m.ad: m.alan_m2 for m in plan.mahaller.values()}
    else:
        o = ((aday or {}).get("ozet") or {}).get("odalar") or {}
    return ("Odalar: " + ", ".join(f"{_tr(ad)} {_m2(v)}" for ad, v in o.items()) + ".") if o else ""


def _pencereler(ie: dict, aday: dict | None, plan) -> str:
    p: dict[str, int] = {}
    for a in ie.get("acikliklar") or []:
        if a.get("tur") == "pencere":
            p[str(a.get("olcu"))] = p.get(str(a.get("olcu")), 0) + 1
    if not p:
        return ""
    dis = sum(1 for a in ie.get("acikliklar") or [] if a.get("tur") == "dis_kapi")
    ic = sum(1 for a in ie.get("acikliklar") or [] if a.get("tur") == "ic_kapi")
    return (f"Evde {sum(p.values())} pencere var: " + ", ".join(f"{o} {n} adet" for o, n in sorted(p.items(), key=lambda x: -x[1])) + ". "
            f"Dış kapı {dis}, iç kapı {ic} adet.")


_CEVAP = {"alan": _alan, "olcu": _olcu, "yukseklik": _yukseklik, "cati": _cati, "duvar": _duvar, "oda": _odalar, "pencere": _pencereler}


def karsilastir(a: dict, b: dict) -> str:
    """İki evin farkı, ev kayıtlarından: m², oda programı, kapalı alan, veranda, en büyük salon."""
    def satir(x):
        p = [_m2(x["katalog_m2"]), SC.oda_adi(x.get("oda_programi"))]
        p += [f"kapalı {_m2(x['kapali_m2'])}"] if x.get("kapali_m2") is not None else []
        p += [f"{SC.acik_alan_adi(x)} {_m2(x['veranda_m2'])}" if (SC._f(x.get("veranda_m2")) or 0) > 0 else "verandasız"]
        o = {k: SC._f(v) or 0 for k, v in ((x.get("ozet") or {}).get("odalar") or {}).items()}
        salon = [(k, v) for k, v in o.items() if "SALON" in k.upper() or "OTURMA" in k.upper()]
        if salon:
            ad, v = max(salon, key=lambda s: s[1])
            p.append(f"{'salon ve mutfak' if 'MUTFAK' in ad.upper() else 'salon'} {_m2(v)}")
        return f"{SC.gosterim(x)}: " + ", ".join(q for q in p if q) + "."
    fark = float(b["katalog_m2"]) - float(a["katalog_m2"])
    buyuk = b if fark > 0 else a
    son = f"{SC.gosterim(buyuk)} {_m2(abs(fark))} daha büyük." if abs(fark) >= 0.1 else "İkisinin alanı aynı."
    return "\n".join([satir(a), satir(b), son])


def cevapla(metin: str | None, ie: dict | None, aday: dict | None, standart: str = "", fiyat: bool = False) -> tuple[str, bool] | None:
    """Sorunun cevabı ve Lokman'a haber gerekip gerekmediği. `ie` açık planın ya da yazılan evin İş Emri; yoksa yalnız plandan bağımsız
    konular. None: bu mesajda tanınan soru yok (çağıran karar verir)."""
    ad = konular(metin)
    if ad == ["gecikme"]:
        return GECIKME, True
    parcalar, eksik = [], False
    plan = None
    if ie and (ie.get("yapi") or {}).get("sistem") != "celik" and any(x in ad for x in ("alan", "oda")):
        try:
            plan = _plan(ie)
        except Exception:                                          # plan kurulamazsa ev kaydındaki sayı kullanılır
            plan = None
    for x in ad:
        if x == "dahil":
            parcalar += [standart] if standart else []
            continue
        c = _CEVAP[x](ie or {}, aday, plan) if (ie or aday) else ""
        if c:
            parcalar.append(c)
        elif ie or aday:
            eksik = True
    bilinmeyen = bilinmeyen_konu(metin) and "dahil" not in ad
    if not parcalar and not bilinmeyen and not eksik:
        return None
    if fiyat or "dahil" in ad:
        parcalar.append(FIYAT)
    if bilinmeyen or eksik:
        parcalar.append(ILETTIM if not parcalar else "Sorunuzun öteki kısmını Lokman Bey'e ilettim.")
    return " ".join(parcalar), bilinmeyen or eksik


# ───────────────────────── "daha küçüğü", "başka ev", "ne önerirsiniz" ─────────────────────────
_DOLGU = {"bir", "bi", "tane", "sey", "seyler", "bisey", "biseyler", "biraz", "bunun", "bundan", "bunlardan", "bunlar", "bu", "su", "ev", "evi", "evler", "evleri", "plan", "plani", "planlar",
          "planlari", "planlardan", "model", "modeli", "modeller", "modelleri", "secenek", "secenekler", "secenekleri", "alternatif", "alternatifler", "var", "varmi", "yok", "yokmu", "mu", "mi", "mudur", "midir", "olan", "olani", "olsun", "olur",
          "goster", "gosterin", "gosterir", "gosterebilir", "misin", "misiniz", "gorelim", "goreyim", "bakalim", "bakayim", "bakabilir", "miyiz", "miyim", "istiyorum", "istiyoruz", "isterim",
          "lazim", "gerek", "baska", "farkli", "diger", "digerleri", "digerlerini", "ne", "neler", "daha", "abi", "hocam", "lutfen", "peki", "tamam", "ama", "da", "de", "ya", "ve", "icin", "musterim",
          "musteri", "begenmedi", "begenmedim", "begenmedik", "olmadi", "olmaz", "hic", "acaba", "elinizde", "sizde", "bana", "bize", "geldi", "cok", "fazla", "kadar", "biz", "ben", "o", "onun", "onlar", "simdi", "bide"}
_KUCUK = re.compile(r"kucu(?:k|g|c)\w*|ufa(?:k|g)\w*|ekonomik\w*|ucuz\w*|uygun\w*|hesapli\w*")
_BUYUK = re.compile(r"buyu(?:k|g|c)\w*|genis\w*|ferah\w*")


_SAYI_SOZU = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5}
_ODA_SOZU = re.compile(r"\b(?:([1-5])\s*\+\s*1|([1-5]|bir|iki|uc|dort|bes) oda(?:li\w*|si)?(?: (?:1|bir) salon\w*)?)(?!\w)")


def oda_sozu(metin: str | None) -> tuple[str, str] | None:
    """"2 odalısı yok mu bunun, daha ufak", "bunun 2+1 olanı var mı": (yön, oda programı). Yalnız bu söz ve dolgu; başka söz varsa None
    ("yatak odası 2 daha büyük olsun" plan değişikliğidir)."""
    s = CO.norm(re.sub(r"(\d)\s*\+\s*(\d)", r"\1+\2", metin or "").replace("+", "arti"))
    s = re.sub(r"\b([1-5])arti1(?:l[iı]\w*)?\b", r"\1 oda", s)
    m = _ODA_SOZU.search(s)
    if not m or len(_ODA_SOZU.findall(s)) != 1:
        return None
    n = int(_SAYI_SOZU.get(m.group(2), m.group(2) or 0) or m.group(1))
    kalan = (s[:m.start()] + " " + s[m.end():]).split()
    kalan = [w for w in kalan if w not in ("olani", "olan", "olsa", "olanlar", "tip", "tipi")]
    if not re.search(r"\b(var|varmi|yok|yokmu|goster\w*|bak\w*|gor\w*|olani|olanlar|olsa|olsun|istiyor\w*|lazim)\b", s):
        return None
    if not [w for w in kalan if w not in _DOLGU]:
        return "baska", f"{n}+1"
    yon = goreli(" ".join(kalan))
    return (yon, f"{n}+1") if yon else None


def goreli(metin: str | None) -> str | None:
    """Mesaj yalnız "başka ev göster" sözü mü: "kucuk" ("daha küçüğü yok mu", "bu çok büyük geldi"), "buyuk" ("daha büyük bir ev var mı", "bu
    küçük geldi") ya da "baska" ("başka plan göster", "müşterim beğenmedi, başka bir şeyler bakalım"). Oda, pencere ya da başka bir söz
    taşıyan mesaj değildir: "salon daha büyük olsun" plan değişikliğidir (K21)."""
    ws = CO.norm(metin).split()
    if not ws or len(ws) > 14:
        return None
    k, b, kalan = False, False, []
    for w in ws:
        if _KUCUK.fullmatch(w):
            k = True
        elif _BUYUK.fullmatch(w):
            b = True
        elif w not in _DOLGU:
            kalan.append(w)
    if kalan or (k and b):
        return None
    sikayet = any(w in ("geldi", "cok", "fazla") for w in ws) and "daha" not in ws         # "bu çok büyük geldi" → küçüğü isteniyor
    if k or b:
        if not sikayet and not ({"daha", "baska"} & set(ws)):
            return None                                            # "küçük ev" tek başına yeni talep olabilir
        return ("buyuk" if k else "kucuk") if sikayet else ("kucuk" if k else "buyuk")
    if {"baska", "farkli", "diger", "digerleri", "digerlerini", "alternatif", "alternatifler"} & set(ws):
        return "baska"
    return None


_ARALIK = re.compile(r"(?<![\d.,x])(\d{2,3})\s*(?:-|–|ile|ila|ve|veya|ya da)?\s*(\d{2,3})\s*(?:m2|m²|mt2|metre\s*kare|metrekare|metre|mt|m)?\s*(?:arasi|arası|arasinda|arasında|civari|civarı)", re.I)


def m2_araligi(metin: str | None) -> tuple[float, float] | None:
    """"60 70 metre arası", "80-90 m² arası" → (60, 70). Oda, veranda, arsa sözü olan cümlede okunmaz."""
    from .karar import _alan_disi
    if any(_alan_disi(w) for w in CO.norm(metin).split()):
        return None
    m = _ARALIK.search((metin or "").replace("İ", "i").lower())
    if not m:
        return None
    a, b = float(m.group(1)), float(m.group(2))
    return (a, b) if 15 <= a < b <= 400 and b <= 2 * a else None


_ONERI = re.compile(r"\bne onerir\w*|\bonerin\w* (?:ne|nedir|var)\w*|\btavsiye\w*|\boneri\w*|\bne tavsiye\w*|\bhangisini onerir\w*|\bfikir ver\w*")


def oneri_sozu(metin: str | None) -> bool:
    return bool(_ONERI.search(CO.norm(metin)))


_ARSA = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:m|mt|metre)?\s*(?:['’]?\s*[yd]?[ea]|x|×|\*|-|'?ye|'?ya|'?e|'?a)?\s*(?:['’]\s*)?(?:x|×|\*)?\s*(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:m\b|mt|metre)", re.I)


def arsa_olcusu(metin: str | None) -> tuple[float, float] | None:
    """"arsam 7'ye 12 metre", "arsa 10x20" → (7, 12); kısa kenar önce. "arsa" sözü yoksa None."""
    if not re.search(r"\b(arsa|parsel|tarla|bahce)", CO.norm(metin)):
        return None
    m = _ARSA.search((metin or "").replace("İ", "i").lower())
    if not m:
        return None
    a, b = sorted(float(x.replace(",", ".")) for x in m.groups())
    return (a, b) if 3 <= a <= b <= 200 else None


def arsaya_sigan(katalog, olcu: tuple[float, float], oda: str | None = None) -> list[dict]:
    """Dış ölçüsü arsanın kenarlarına sığan görünür prefabrik evler, büyükten küçüğe. Komşu çekme mesafesi düşülmez (bayiye yazılır)."""
    out = []
    for a in katalog.gorunur_adaylar():
        o = (a.get("ozet") or {}).get("dis_olcu_cm")
        if a.get("yapi_turu", "prefabrik") == "celik" or not o or (oda and a.get("oda_programi") != oda):
            continue
        en, boy = sorted(float(x) / 100 for x in o)
        if en <= olcu[0] and boy <= olcu[1]:
            out.append(a)
    out.sort(key=lambda a: (-(SC._f(a.get("katalog_m2")) or 0), str(a["kod"])))
    return SC.tek_plan(out)
