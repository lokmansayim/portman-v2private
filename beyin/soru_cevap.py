"""İE-50 · Bayinin sorusuna planın kendisinden cevap ve "başka ev göster" sözlerinin okunması. LLM çağrılmaz (K05): LLM mesajın soru
olduğunu söyler, burada bayinin kendi sözü okunur (K18) ve cevap plan kaydından yazılır.

Neden (canlı deneme, 26–27 Aralık 2026): "kaç metrekare bu ev", "çatısı nasıl", "fiyata neler dahil", "daha küçüğü yok mu", "iki planın farkı
ne", "3 gündür teklif bekliyorum" aynı fiyat cümlesini alıyordu. Kural: cevabı kayıtta olan soru cevaplanır; olmayan soru uydurulmaz, Lokman'a
iletilir ve bayiye iletildiği yazılır."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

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
    ("oda", re.compile(r"\b(salon\w*|mutfa\w+|oda\w*|banyo\w*|wc|tuvalet\w*|hol\w*|veranda\w*|sundurma\w*|teras\w*|antre\w*)\b.*\b(kac (?:m2|metre\w*|m 2|mt2)|kaca kac|ne kadar|buyuklug\w+|olcu\w*|metrekare\w*)\b"
                       r"|\b(wc|tuvalet\w*|banyo\w*|mutfa\w+|hol\w*|ebeveyn\w*)\b.*\b(ayri mi\w*|var mi\w*|kac tane)\b"
                       r"|\b(salon\w*|mutfa\w+|oda\w*|banyo\w*|wc|tuvalet\w*|hol\w*|veranda\w*)\b.*\b(?:kucuk|buyuk|dar|genis|ferah|esit|ayni|ayni boy\w*) (?:mu\w*|mi\w*|degil mi)\b"
                       r"|\bodalar\w*\b.*\b(kac|ne kadar|nasil|buyuklug\w+|olcu\w*)\b|\boda olculeri\b")),
    ("odalar", re.compile(r"\bkac (?:tane )?(?:yatak )?oda\w*(?! (?:olsun|olacak))|\bodalar\w* (?:neler|ne)\b|\bhangi odalar\b")),
    ("alan", re.compile(r"\bkac (?:m2|m 2|metrekare|metre kare|mt2)\b|\b(?:metrekaresi|m2si|alani|yuzolcumu|brut\w*|net alan\w*)\b")),
    ("olcu", re.compile(r"\b(?:dis )?(?:olcu(?:su|leri|sunu|lerini)|ebat\w*|boyut\w*)\b|\beni boyu\b|\bkaca kac\b|\ben boy\b|\bcephesi kac\b")),
    ("yukseklik", re.compile(r"\byukseklig\w*|\byuksekligi\b|\btavan (?:kac|yuksek\w*)\b|\bkac metre yuksek\w*")),
    ("kaplama", re.compile(r"\bcati\w* (?:kapla\w*|malzeme\w*|ortu\w*)\b|\bcati\w*\b.*\b(?:neyden|neden yapil\w*|kiremit mi|sac mi|panel mi|trapez mi)\b")),
    ("cati", re.compile(r"\bcati\w*\b")),
    ("duvar", re.compile(r"\bduvar\w*\b.*\b(kac|kalin\w*|ne|nasil|hangi|\d+ ?(?:luk|lik|cm)\w* m[iu])\b|\bpanel kalin\w*")),
    ("dahil", re.compile(r"\bdahil\w*\b|\bneler var\b|\bicinde ne(?:ler)? var\b|\bpaket\w*\b.*\bne\w*|\bstandart\w*\b|\bozellik\w*\b")),
    ("pencere", re.compile(r"\bkac (?:tane )?(?:pencere|kapi|cam)\w*|\bpencere\w* kac\b|\bpencere\w* olcu\w*")),
)
_ODA_KOKU = r"(?:salon\w*|mutfa\w+|(?:yatak )?oda\w*|banyo\w*|wc|tuvalet\w*|hol\w*|veranda\w*|sundurma\w*|teras\w*|antre\w*)"
# "mutfak nerde bunda göremedim", "bunun kapıları kaç santim", "yatak odası kaça kaç", "çift kişilik yatak sığar mı" (canlı, 27 Aralık 2026 04:36–04:39)
_YER = re.compile(rf"\b{_ODA_KOKU}\b.*\b(?:nerede\w*|nerde\w*|neresinde|neresi|hangi (?:taraf|cephe|yon)\w*|(?:one|arkaya|saga|sola) m[iı]|(?:on|arka|sag|sol) tarafta m[iı]|hangi odanin yaninda|gore(?:me|mi)\w*)\b")
_GIRIS_YERI = re.compile(r"\b(?:giris\w*|dis kapi\w*|evin kapisi)\b.*\b(?:nerede\w*|nerde\w*|neresinde|hangi (?:taraf|cephe|yon)\w*|(?:onden|arkadan|yandan) m[iı])\b|\bkapi\w* (?:onden|arkadan|yandan|onde|arkada|yanda) m[iı]\b|\b(?:onden|arkadan|yandan) mi gir\w*|\bneresinden gir\w*|\bnereden gir\w*"
                         r"|\bkapi\w*\b.*\b(?:(?:ne|hangi) (?:taraf|cephe|yon)\w*|(?:veranda|sundurma|teras|mutfak|salon|hol)\w* m[iı]|nereden aci\w*)\b")
# "salon güneşi nereden alır kaç pencere var orda", "ışık nereden giriyo salona" (canlı, 27 Aralık 2026 06:43: onay cümlesi geliyordu)
_ODA_PENCERE = re.compile(r"\b(?:gunes\w*|isi[kg]\w*|aydinlik\w*|karanlik\w*)\b|\bpencere\w*\b.*\b(?:nere\w*|(?:ne|hangi) (?:taraf|cephe|yon)\w*|kac|var mi)\b|\bkac (?:tane )?(?:pencere|cam)\w*")
_KAPI_OLCU = re.compile(r"\bkapi\w*\b.*\b(?:kac (?:santim\w*|cm|metre)|kaca kac|olcu\w*|genislig\w*|ne kadar genis\w*|kac lik|eni (?:ne|kac))\b")
_ODA_OLCU = re.compile(rf"\b{_ODA_KOKU}\b.*\b(?:kaca kac|eni boyu|en boy|kaca kaclik|sig(?:ar|iyor|di|ip|mi)\w*)\b")


def _aralik(rs: list) -> tuple[float, float, float, float]:
    return min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)


def _istenen_odalar(metin: str | None, ie: dict) -> list[str]:
    """Mesajda anılan odaların plandaki adları ("yatak odası" ikisini de getirir; "yatak odası 2" yalnız onu)."""
    q, adlar = CO.norm(metin), [str(m.get("ad")) for m in ie.get("mahaller") or []]
    tur = [t for t, rx in _ODA_SOZLERI if re.search(rf"\b(?:{rx})\b", q)]
    uyan = [o for o in adlar if any(_tr_buyuk(a) in _tr_buyuk(o) for t in tur for a in _ODA_ADI[t])]
    if not uyan and tur == ["banyo"]:
        uyan = [o for o in adlar if "WC" in o.upper()]
    no = re.search(r"\bodasi ([1-4])\b", q)
    return [o for o in uyan if o.rstrip().endswith(no.group(1))] or uyan if no else uyan


def _oda_yeri(metin: str | None, ie: dict) -> str:
    """"mutfak nerede": odanın evdeki yeri ve komşuları, İş Emri'nin mahal dikdörtgenlerinden. Çizimin altı ön cephedir."""
    kutu = {str(m.get("ad")): m["konum_cm"] for m in ie.get("mahaller") or [] if m.get("konum_cm")}
    odalar = [o for o in _istenen_odalar(metin, ie) if o in kutu]
    if not odalar or len(odalar) > 3:
        return ""
    x0, y0, x1, y1 = _aralik([r for rs in kutu.values() for r in rs])
    out = []
    for o in odalar:
        a = _aralik(kutu[o])
        cx, cy = ((a[0] + a[2]) / 2 - x0) / (x1 - x0), ((a[1] + a[3]) / 2 - y0) / (y1 - y0)
        yatay, dikey = "sol" if cx < 0.4 else "sağ" if cx > 0.6 else "", "arka" if cy < 0.4 else "ön" if cy > 0.6 else ""
        yer = f"evin {' '.join(x for x in (dikey, yatay) if x)} tarafında" if yatay or dikey else "evin ortasında"
        komsu = [k for k, rs in kutu.items() if k != o and any(
            (abs(p[2] - r[0]) < 1 or abs(r[2] - p[0]) < 1) and min(p[3], r[3]) - max(p[1], r[1]) > 50
            or (abs(p[3] - r[1]) < 1 or abs(r[3] - p[1]) < 1) and min(p[2], r[2]) - max(p[0], r[0]) > 50 for p in kutu[o] for r in rs)]
        ad = _kucuk_ad(o)
        out.append(f"{ad[:1].upper() + ad[1:]} {yer}." + (f" Yanında {', '.join(_kucuk_ad(k) for k in komsu)} var." if komsu else ""))
    return " ".join(out)


def _oda_pencereleri(metin: str | None, ie: dict) -> str:
    """Sorulan odaların pencereleri ve cepheleri, açık planın açıklıklarından: "Salonda 2 pencere var: ön cephede 120x180, sol cephede 120x120."."""
    yon, out = {"on": "ön", "arka": "arka", "sol": "sol", "sag": "sağ"}, []
    odalar = _istenen_odalar(metin, ie)
    for o in odalar if len(odalar) <= 3 else []:
        p = [a for a in ie.get("acikliklar") or [] if a.get("tur") == "pencere" and a.get("mahal") == o and a.get("duvar") in yon]
        ad = _kucuk_ad(o)
        ad = ad[:1].upper() + ad[1:]
        out.append(f"{ad}: {len(p)} pencere, " + ", ".join(f"{yon[a['duvar']]} cephede {a.get('olcu')}" for a in sorted(p, key=lambda a: list(yon).index(a["duvar"]))) + "." if p else f"{ad}: pencere yok.")
    return " ".join(out)


_IC_KAPI = re.compile(r"\b(?:salonun|mutfagin|(?:yatak )?odas\w*|odalar\w*|odanin|banyonun|wcnin|wc nin|tuvaletin)\b.*\bkapi\w*\b.*\b(?:nere\w*|(?:ne|hangi) (?:taraf|yon)\w*|m[iı])\b")


def _ic_kapi_yeri(metin: str | None, ie: dict) -> str:
    """"banyonun kapısı nereye açılıyor": odanın iç kapısının karşısındaki mahal, planın açıklıklarından."""
    out = []
    for o in _istenen_odalar(CO.norm(metin).split("kapi")[0], ie):      # "yatak odasının kapısı salona mı açılıyor": sorulan oda kapıdan önceki
        k = [x for a in ie.get("acikliklar") or [] if a.get("tur") == "ic_kapi" and o in (a.get("arasi") or []) for x in a["arasi"] if x != o]
        if k:
            ad = _kucuk_ad(o)
            out.append(f"{ad[:1].upper() + ad[1:]} kapısı {' ve '.join(_kucuk_ad(x) for x in k)} tarafında.")
    return " ".join(out) if len(out) <= 3 else ""


def _giris_yeri(ie: dict) -> str:
    cephe = {"on": "ön", "arka": "arka", "sol": "sol", "sag": "sağ"}.get((ie.get("yapi") or {}).get("giris_cephesi"))
    dis = next((a for a in ie.get("acikliklar") or [] if a.get("tur") == "dis_kapi" and len(a.get("arasi") or []) == 2), None)
    if not cephe:
        return ""
    acik = [str(x) for x in (dis or {}).get("arasi") or [] if any(_tr_buyuk(b) in _tr_buyuk(str(x)) for b in _ODA_ADI["veranda"])]
    ic = [str(x) for x in (dis or {}).get("arasi") or [] if str(x) not in acik and _tr_buyuk(str(x)) not in ("DIŞ", "DIS")]
    return f"Giriş {cephe} cephede" + (f"; {_kucuk_ad(acik[0])}dan {_kucuk_ad(ic[0])} tarafına açılır." if acik and ic and _kucuk_ad(acik[0]).endswith("a") else ".")


def _kapi_olcusu(ie: dict) -> str:
    """Kapı genişlikleri, planın açıklıklarından."""
    ol = {t: sorted({float(a["olcu"]) for a in ie.get("acikliklar") or [] if a.get("tur") == t and SC._f(a.get("olcu"))}) for t in ("dis_kapi", "ic_kapi")}
    yaz = lambda v: " ve ".join(f"{x:g}".replace(".", ",") for x in v)
    p = [f"{ad} {yaz(ol[t])} cm" for t, ad in (("dis_kapi", "dış kapı"), ("ic_kapi", "iç kapılar")) if ol[t]]
    return f"Plandaki kapı genişliği: {', '.join(p)}." if p else ""


def _oda_olculeri(metin: str | None, ie: dict, plan) -> str:
    """Dikdörtgen odanın iç ölçüsü (en x boy), plandaki net alandan; köşeli odada yalnız m²."""
    if plan is None:
        return ""
    out = []
    for o in _istenen_odalar(metin, ie):
        m = next((m for m in plan.mahaller.values() if m.ad == o), None)
        if m is None:
            continue
        b = m.poly.bounds
        en, boy = sorted(((b[2] - b[0]) / 100, (b[3] - b[1]) / 100), reverse=True)
        tam = abs(m.poly.area - m.poly.envelope.area) < 0.02 * m.poly.envelope.area
        out.append(f"{_tr(o)} {en:.2f} x {boy:.2f} m, {_m2(m.alan_m2)}".replace(".", ",") if tam else f"{_tr(o)} {_m2(m.alan_m2)}; dikdörtgen değil")
    return ". ".join(out) + "." if out else ""


# Cevabı kayıtta olmayan konular: Lokman'a gider (uydurma yok)
_BILINMEYEN = re.compile(r"\b(garanti\w*|taksit\w*|vade\w*|kredi\w*|odeme\w*|pesin\w*|kapora\w*|nakliye\w*|kargo\w*|gonderim\w*|sevk\w*|montaj\w*|kurulum\w*|kurulur|kurulu\w*|kurar\w*|kuruyor\w*|ruhsat\w*|izin\w*|"
                         r"belediye\w*|imar\w*|beton\w*|temel\w*|zemin\w*|elektrik\w*|tesisat\w*|klozet\w*|dolap\w*|yalitim\w*|izolasyon\w*|deprem\w*|kar yuku|yangin\w*|sigorta\w*|"
                         r"fatura\w*|kdv|sertifika\w*|ihracat\w*|yurt disi\w*|indirim\w*|iskonto\w*|kampanya\w*|omru|kac yil|dayanikli\w*|isitma\w*|soba\w*|klima\w*)\b")


# "elektrik dahil mi", "nakliye size mi ait" (canlı, 27 Aralık 2026 01:52): cevap Lokman'ın onayladığı bayi teklif formundan (`kurallar/teklif/
# form.json`; M-14, yalnız okunur): 04'te satırı olan pakette var, 05 KAPSAM DIŞI'nda yazan yok. (bayinin sözü, formdaki yer, bayiye yazılan ad)
_FORM = Path(__file__).resolve().parent.parent / "kurallar" / "teklif" / "form.json"
_PAKET = (
    (r"elektrik\w*|priz\w*", "Elektrik Tesisatı ve Donanımları", "elektrik tesisatı, anahtar ve prizler"),
    (r"su tesisat\w*|(?<!elektrik )tesisat\w*", "Su Tesisatı", "su tesisatı"),
    (r"klozet\w*|lavabo\w*|vitrifiye\w*|batarya\w*|musluk\w*|dus(?:u|akabin\w*| teknesi)?", "Vitrifiye ve Armatür Grubu", "klozet, lavabo, duş teknesi ve bataryalar"),
    (r"(?:dis |celik )kapi\w*|kapi\w*(?= kilid)|kapilar\w*", "Dış Kapı", "çelik dış kapı"),
    (r"ic kapi\w*|kapilar\w*", "İç Kapı", "iç kapılar"),
    (r"pencereler\w*|camlar\w*|dograma\w*|pvc", "Pencereler", "PVC pencereler ve çift cam"),
    (r"boya\w*", "Boya", "iç ve dış cephe boyası"),
    (r"yalitim\w*|izolasyon\w*|(?:sicak|soguk|isi) (?:tut\w*|yap\w*|ol\w* mu\w*|gecir\w*)|isinir mi\w*|usur mu\w*|usutur mu\w*", "Çatı Tavan Arası İzolasyonu", "tavan arası yalıtımı"),
    (r"asma tavan\w*|alcipan\w*", "Tavan", "alçıpan asma tavan"),
    (r"nakliye\w*|kargo\w*|gonderim\w*|sevk\w*", "nakliyesi", "nakliye ve araçtan indirme"),
    (r"montaj\w*|kurulum\w*|kuruyor\w*", "Montaj, kurulum", "montaj ve saha işçiliği"),
    (r"beton\w*|temel\w*|hafriyat\w*|toprag\w*|evin alt\w*|altin\w* ne (?:dok|yap|koy|lazim|ol)\w*", "Zemin betonu", "zemin betonu ve hafriyat"),
    (r"parke\w*|fayans\w*|seramik\w*|laminat\w*|zemin kapla\w*|sap\b|yer(?:ler)?(?:e|i|de|den)?(?= (?:ne|neyle|soguk|kapla\w*|dose\w*|ser\w*|hali\w*))|\w+ ne ser\w*", "Şap atılması", "şap, parke, fayans ve seramik"),
    (r"(?:mutfak )?dola[pb]\w*", "Mutfak Dolabı", "mutfak dolabı"),
)
_PAKET_DISI_SORU = re.compile(r"\b(ne kadar\w*|ne tutar\w*|tutari\w*|kac\w*|sure\w*|ne zaman|nasil|fiyati?|ucret\w*|marka\w*|kalinlik\w*)\b")


def paket_cevabi(metin: str | None) -> tuple[str, bool]:
    """Mesajda anılan kalemler pakette mi: ("Pakette var: …. Pakette yok: ….", sorunun başka kısmı da var mı). Kalem yoksa ("", False)."""
    q = CO.norm(metin)
    try:
        form = json.loads(_FORM.read_text(encoding="utf-8"))
    except OSError:                                                # form dosyası yoksa cevap uydurulmaz
        return "", False
    var, yok = [], []
    yer_soguk = re.search(r"\byer(?:ler)?\b.*\bsoguk", q)           # "yerler soğuk olur mu, altına ne seriyorsunuz" (canlı, 27 Aralık 2026 06:38): zemin sorusu
    for rx, yer, ad in _PAKET:
        if re.search(rf"\b(?:{rx})\b", q) and not (yer_soguk and "Tavan" in yer and not re.search(r"\b(?:yalitim|izolasyon)", q)):
            if any(a == yer for a, _ in form["teknik"]):
                var.append(ad)
            elif any(yer in x for x in form["kapsam_disi"]):
                yok.append(ad)
    cumle = " ".join(f"{b}: {'; '.join(x)}." for b, x in (("Pakette var", var), ("Pakette yok", yok)) if x)
    return cumle, bool(cumle and _PAKET_DISI_SORU.search(q))


# Çelik evin kendi paftasındaki teknik özellikler (`modeller/…json › teknik_ozellikler`): (bayinin sözü, paftadaki ad, bayiye yazılan ad)
_CELIK = (
    (r"dis cephe\w*|dis kaplama\w*|disi ne\w*|dis yuz\w*|cephe kapla\w*", ("Dış cephe kaplaması",), "dış cephe"),
    (r"ic cephe\w*|ic kaplama\w*|duvar\w* ici\w*|alcipan\w*|osb", ("İç cephe kaplaması",), "iç cephe"),
    (r"cati\w* (?:kapla\w*|malzeme\w*|ortu\w*)|kiremit\w*|membran\w*", ("Çatı kaplaması",), "çatı kaplaması"),
    (r"dis duvar\w*|duvar\w* kalin\w*|duvar\w* kac\w*|panel kalin\w*", ("Dış duvarlar",), "dış duvar"),
    (r"ic duvar\w*|duvar\w* kalin\w*|duvar\w* kac\w*", ("İç duvarlar",), "iç duvar"),
    (r"tavan\w*", ("Tavan şekli", "Tavan"), "tavan"),
    (r"dis kapi\w*", ("Dış kapı",), "dış kapı"),
    (r"ic kapi\w*", ("İç kapılar", "İç kapı"), "iç kapılar"),
    (r"renk\w*|rengi\w*", ("Çatı kaplama rengi",), "çatı rengi"),
)
_KOK = Path(__file__).resolve().parent.parent


def celik_ozellikleri(metin: str | None, ie: dict | None, aday: dict | None) -> tuple[str, bool]:
    """Çelik evin sorulan özellikleri, evin kendi paftasından: ("Bu evde iç cephe: alçıpan + OSB.", sorunun başka kısmı da var mı).
    "neler dahil", "özellikleri ne" → hepsi. Dış duvarı bu planda 140'lık yapan değişiklik okunur. Kayıt yoksa ("", False)."""
    yol = ((ie or {}).get("yapi") or {}).get("tanim") or (aday or {}).get("tanim")
    try:
        t = dict(json.loads((_KOK / str(yol)).read_text(encoding="utf-8")).get("teknik_ozellikler") or {}) if yol else {}
    except OSError:
        t = {}
    if any(d.get("op") == "dis_karkas_140" for d in ((ie or {}).get("yapi") or {}).get("degisiklikler") or []):
        t["Dış duvarlar"] = "140 mm"
    q = CO.norm(metin)
    hepsi = bool(re.search(r"\bdahil\w*|\bozellik\w*|\bneler var\b|\bstandart\w*", q))
    out, sorulan = [], 0
    for rx, adlar, yazi in _CELIK:
        if hepsi or re.search(rf"\b(?:{rx})\b", q):
            sorulan += 1
            deger = next((str(t[a]) for a in adlar if t.get(a)), None)
            if "Çatı kaplaması" in adlar and (cizilen := _kaplama(ie or {}, aday, None)):       # paftaya çizilen kaplama (standart kaplama işlemi tanımdan sonra uygulanır)
                deger = cizilen.removeprefix("Çatı kaplaması ").rstrip(".")
            if deger:
                out.append(f"{yazi} {SC._kucuk(deger) if deger.isupper() else deger}")
    if not out:
        return "", False
    if len(out) == 1 and not hepsi:                            # "çatı kaplaması ne bunda" → "Çatı kaplaması tek kat panel."
        return f"{out[0][:1].upper() + out[0][1:]}.", bool(sorulan > 1 or _BILINMEYEN.search(q))
    return f"Bu evin özellikleri: {', '.join(out)}.", bool(not hepsi and (sorulan > len(out) or _BILINMEYEN.search(q)))


def celik_dis_duvar(ie: dict | None) -> int | None:
    """Açık çelik planın dış duvar karkası, mm ("140 × 45 × 0,8" → 140); kayıtta yoksa None."""
    y = (ie or {}).get("yapi") or {}
    if any(d.get("op") == "dis_karkas_140" for d in y.get("degisiklikler") or []):
        return 140
    try:
        t = json.loads((_KOK / str(y["tanim"])).read_text(encoding="utf-8")).get("teknik_ozellikler") or {}
    except (OSError, KeyError):
        return None
    m = re.match(r"\s*(\d{2,3})\b", str(t.get("Dış duvarlar") or ""))
    return int(m.group(1)) if m else None


_CELIK_ISLEV = {"salon": "salon", "mutfak": "mutfak", "banyo": "banyo", "wc": "wc", "hol": "hol", "yatak": "yatak_odasi", "veranda": "veranda"}


def _celik_yeri(metin: str | None, ie: dict) -> str:
    """"mutfak nerde bunda göremedim" (canlı, 27 Aralık 2026 05:30), çelik evde: odanın yeri tanımın bölge çokgenlerinden. Mutfak salonla
    birse bu söylenir. Çizimin altı ön cephedir (tanımda y yukarı, kuzey)."""
    q = CO.norm(metin)
    tur = [ad for ad, rx in _ODA_SOZLERI if re.search(rf"\b(?:{rx})\b", q) and ad in _CELIK_ISLEV]
    if len(tur) != 1:
        return ""
    try:
        from . import celik, varyant
        y = varyant._kur(celik.tanim_oku(ie["yapi"]))
        x0, y0, x1, y1 = y["kutle"].bounds
        uyan = [b for b in y["bolgeler"].values() if _CELIK_ISLEV[tur[0]] in (b.get("islev") or [])]
    except Exception:                                              # tanım kurulamazsa cevap yok: soru Lokman'a gider
        return ""
    out = []
    for b in uyan[:3]:
        a = b["ham"].bounds
        cx, cy = ((a[0] + a[2]) / 2 - x0) / (x1 - x0), ((a[1] + a[3]) / 2 - y0) / (y1 - y0)
        yatay, dikey = "sol" if cx < 0.4 else "sağ" if cx > 0.6 else "", "arka" if cy > 0.6 else "ön" if cy < 0.4 else ""
        yer = f"evin {' '.join(x for x in (dikey, yatay) if x)} tarafında" if yatay or dikey else "evin ortasında"
        ad = _kucuk_ad(b["ad"])
        birlikte = tur[0] == "mutfak" and "mutfa" not in CO.norm(ad)
        out.append(f"Mutfak ayrı oda değil; {ad} ile birlikte, {yer}." if birlikte else f"{ad[:1].upper() + ad[1:]} {yer}.")
    return " ".join(out)


def _tr(ad: str) -> str:
    """Planın mahal adı bayi yazısıyla: "SALON VE MUTFAK" → "Salon ve mutfak", "Y.ODASI 2" → "Yatak odası 2"."""
    s = SC._kucuk(ad).replace("y.odası", "yatak odası").replace("y. odası", "yatak odası").replace("e.yatak", "ebeveyn yatak")
    s = {"wc": "WC", "hol": "Hol"}.get(s, s)
    return (("İ" if s[:1] == "i" else s[:1].upper()) + s[1:]) if s else s


def _m(cm: float) -> str:
    return f"{cm / 100:.2f}".replace(".", ",") + " m"


def _m2(v: float) -> str:
    return SC._m2_yazi(v) + " m²"


_PENCERELI = re.compile(r"\b(salon\w*|mutfa\w+|banyo\w*|wc\w*|tuvalet\w*|hol\w*|yatak\w*|antre\w*)\b.*\b(?:pencereli mi\w*|penceresi? (?:var mi\w*|yok mu\w*|kac|ne kadar)|cami? var mi\w*)|\bpencere\w* olan (?:banyo|wc|tuvalet)\w*\b")


def pencereli_oda(metin: str | None) -> bool:
    """"banyo pencereli mi", "mutfakta pencere var mı": tek odanın pencere sorusu."""
    return bool(_PENCERELI.search(CO.norm(metin)))


def konular(metin: str | None) -> list[str]:
    s = CO.norm(metin)
    out = [ad for ad, rx in _KONU if rx.search(s)]
    if "gecikme" in out and (_YER.search(s) or _GIRIS_YERI.search(s)) and not re.search(r"\b(?:teklif|fiyat|siparis|cevap|donus|bekli)", s):
        out.remove("gecikme")                                      # "planda mutfak nerede": odanın yeri, gecikme değil
    if "gecikme" in out:
        return ["gecikme"]                                        # "teklif ne durumda": plan sorusu değil
    if "kaplama" in out:
        out = [x for x in out if x != "cati"]                      # "çatı kaplaması ne": çatının biçimi değil
    if "oda" in out:
        out = [x for x in out if x not in ("alan", "olcu", "odalar")]        # "salon kaç metrekare": evin alanı değil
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
    ad = re.sub(r"\s*\([^)]*$", "", ad)                          # kayıtta yarım kalmış açıklama ("ıkili beşik çatı (beşik olarak")
    ad = re.sub(r"^ıkili\b", "ikili", ad)
    if not ad:
        return ""
    return f"Çatı: {ad}." + (" Planı onaylayınca başka çatı da seçebilirsiniz." if (aday or {}).get("varyantlar") else "")


def _kaplama(ie: dict, aday: dict | None, plan) -> str:
    try:
        if (ie.get("yapi") or {}).get("sistem") == "celik" or (aday or {}).get("motor") == "genel":
            from . import celik, varyant
            y = ie.get("yapi") or {}
            t = celik.tanim_oku(y if y.get("tanim") else aday)
            for d in (y.get("degisiklikler") or []) if y.get("tanim") else varyant.standart_kaplama_islemi(t):
                if d.get("op") in ("cati_kaplamasi", "standart_kaplama"):
                    t = varyant.tanim_uygula(t, d)
            ad = varyant.kaplama_adi(varyant.kaplama_oku(t))
        else:
            from motor import prefabrik_liste as PL
            ad = PL.cati_kaplamasi_yazisi(ie.get("bina_ozellikleri"))[0]
    except Exception:                                              # kayıttan okunamıyorsa cevap yok: soru Lokman'a gider
        return ""
    return f"Çatı kaplaması {ad}." if ad else ""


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


_ODA_SOZLERI = (("salon", r"salon\w*|oturma\w*"), ("mutfak", r"mutfa\w+"), ("banyo", r"banyo\w*"), ("wc", r"wc\w*|tuvalet\w*"), ("hol", r"hol\w*"), ("antre", r"antre\w*|giris\w*"),
                ("veranda", r"veranda\w*|sundurma\w*|teras\w*"), ("yatak", r"yatak\w*|ebeveyn\w*"))
_ODA_ADI = {"veranda": ("VERANDA", "SUNDURMA", "TERAS"), "antre": ("ANTRE", "GİRİŞ", "GIRIS"), "yatak": ("YATAK", "Y.ODASI", "Y. ODASI", "EBEVEYN"), "salon": ("SALON", "OTURMA"), "mutfak": ("MUTFAK",),
            "banyo": ("BANYO",), "wc": ("WC", "TUVALET"), "hol": ("HOL",)}


def _sorulan_oda(metin: str | None, ie: dict, aday: dict | None, plan) -> str:
    """Sorulan odanın alanı ("ilkindeki sundurma ne kadar" → "Sundurma 1,8 m²."); oda evde yoksa ya da adı bulunamazsa bütün odalar."""
    q = CO.norm(metin)
    istenen = [ad for ad, rx in _ODA_SOZLERI if re.search(rf"\b(?:{rx})\b", q)]
    o = {m.ad: m.alan_m2 for m in plan.mahaller.values()} if plan is not None else ((aday or {}).get("ozet") or {}).get("odalar") or {}
    if "banyo" in istenen and "wc" not in istenen and not any("BANYO" in ad.upper() for ad in o):
        istenen[istenen.index("banyo")] = "wc"                       # planda banyo "WC" adıyla yazılı
    bulunan, yok = {}, []
    for x in istenen:
        eslesen = {ad: v for ad, v in o.items() if any(k in ad.upper() for k in _ODA_ADI[x])}
        bulunan.update(eslesen)
        yok += [] if eslesen else [x]
    if o and not bulunan and yok == ["veranda"]:                   # "baştakinin verandası kaç metre", verandasız evde
        return "Bu evde veranda yok."
    if not o or not istenen or not bulunan and yok != ["wc"]:
        return _odalar(ie, aday, plan)
    parca = [", ".join(f"{_tr(ad)} {_m2(v)}" for ad, v in bulunan.items()) + "."] if bulunan else []
    if yok == ["wc"]:                                              # "wc ayrı mı"
        banyo = {ad: v for ad, v in o.items() if "BANYO" in ad.upper()}
        parca.append("Ayrı WC yok" + (f"; banyo {_m2(next(iter(banyo.values())))}." if banyo and "banyo" not in istenen else "."))
    elif yok:
        return _odalar(ie, aday, plan)
    return " ".join(parca)


# ───────────────────────── gösterilen evlerin odaları: "salonu en geniş hangisi", "mutfağı ayrı olan var mı" ─────────────────────────
_EN_ODA = re.compile(r"\ben (?:(kucu[kg]\w*|ufa[kg]\w*|dar\w*)|(?:buyu[kg]\w*|genis\w*|ferah\w*))\b")
_VAR_SORUSU = re.compile(r"\b(?:olani?|olanlar\w*|hangi\w*|var|varmi|yok|yokmu)\b")
_ORTAK = ("SALON", "YAŞAM", "OTURMA")


def _tr_buyuk(ad: str) -> str:
    return ad.replace("i", "İ").replace("ı", "I").upper()


def _kucuk_ad(ad: str) -> str:
    return re.sub(r"\bwc\b", "WC", SC._kucuk(_tr(ad)))


def _ev_odalari(ev: dict) -> dict[str, float]:
    return {_tr_buyuk(str(ad)): float(SC._f(v) or 0) for ad, v in ((ev.get("ozet") or {}).get("odalar") or {}).items()}


def _banyolar(o: dict) -> list[str]:
    return [ad for ad in o if "BANYO" in ad]


# (bayinin sözü, cevaptaki ad, evde aranan oda). Aranan oda evin kendi oda adlarından okunur; adı yazılı olmayan özellik "yok" sayılır.
_ODA_VAR = (
    (r"mutfa\w+\b.*\bayri\w*|\bayri\w* mutfa\w+|kapali mutfa\w+", "mutfağı ayrı", lambda o: [a for a in o if "MUTFAK" in a and not any(x in a for x in _ORTAK)]),
    (r"(?:acik|amerikan) mutfa\w+|mutfa\w+\b.*\bacik\w*|salon mutfak bir\w*", "açık mutfaklı", lambda o: [a for a in o if "MUTFAK" in a and any(x in a for x in _ORTAK)]),
    (r"ebeveyn\w*(?: banyo\w*)?", "ebeveyn banyolu", lambda o: [a for a in o if re.search(r"\b(?:EBV|EBEVEYN|E\.) ?(?:BANYO|WC)", a)]),
    (r"(?:iki|2|cift) (?:tane |adet )?banyo\w*|banyo\w* (?:iki|2|cift)\b", "iki banyolu", lambda o: _banyolar(o) if len(_banyolar(o)) > 1 else []),
    (r"(?:wc|tuvalet)\w*\b.*\bayri\w*|\bayri\w* (?:wc|tuvalet)\w*", "WC'si ayrı", lambda o: [a for a in o if re.match(r"WC\b(?! *[&+])", a)] if _banyolar(o) else []),
    (r"kiler\w*", "kilerli", lambda o: [a for a in o if "KİLER" in a]),
    (r"antre\w*", "antreli", lambda o: [a for a in o if "ANTRE" in a or a.startswith("GİRİŞ")]),
    (r"cocuk oda\w*", "çocuk odalı", lambda o: [a for a in o if "ÇOCUK" in a]),
)


def oda_ozelligi(metin: str | None):
    """"mutfağı ayrı olan var mı", "kilerli ev hangisi" (canlı, 27 Aralık 2026 03:03): (ad, arayan) ya da None."""
    s = CO.norm(metin)
    if not _VAR_SORUSU.search(s):
        return None
    return next(((ad, bul) for rx, ad, bul in _ODA_VAR if re.search(rf"\b(?:{rx})\b", s)), None)


def odali_evler(evler: list[dict], bul) -> list[tuple[dict, str]]:
    cikti = []
    for ev in evler:
        o = _ev_odalari(ev)
        if (adlar := bul(o)):
            cikti.append((ev, ", ".join(f"{_kucuk_ad(a)} {_m2(o[a])}" for a in adlar)))
    return cikti


def oda_siralamasi(metin: str | None, evler: list[dict]) -> str:
    """"salonu en geniş hangisi bunların içinde" (canlı, 27 Aralık 2026 03:04): evler sorulan odanın alanına göre sıralanır; ilk üçü yazılır."""
    s = CO.norm(metin)
    en, istenen = _EN_ODA.search(s), [ad for ad, rx in _ODA_SOZLERI if re.search(rf"\b(?:{rx})\b", s)]
    if not en or len(istenen) != 1 or not _VAR_SORUSU.search(s) or len(evler) < 2:
        return ""
    bulunan = []
    for ev in evler:
        o = {a: v for a, v in _ev_odalari(ev).items() if any(_tr_buyuk(x) in a for x in _ODA_ADI[istenen[0]])}
        if o:
            ad = max(o, key=o.get)
            bulunan.append((sum(o.values()) if istenen[0] == "veranda" else o[ad], ev, _kucuk_ad(ad) if istenen[0] != "veranda" else "veranda"))
    if len(bulunan) < 2:
        return ""
    bulunan.sort(key=lambda x: (x[0] if en.group(1) else -x[0]))
    satir = [f"{SC.gosterim(ev)} {ad} {_m2(v)}" for v, ev, ad in bulunan[:3]]
    return f"{'En küçüğü' if en.group(1) else 'En büyüğü'} {satir[0]}." + (f" Sonra {', '.join(satir[1:])}." if satir[1:] else "")


def _pencereler(ie: dict, aday: dict | None, plan, oda: str | None = None) -> str:
    p: dict[str, int] = {}
    for a in ie.get("acikliklar") or []:
        if a.get("tur") == "pencere":
            p[str(a.get("olcu"))] = p.get(str(a.get("olcu")), 0) + 1
    if not p:
        return ""
    if oda is not None:
        odada = [str(a.get("olcu")) for a in ie.get("acikliklar") or [] if a.get("tur") == "pencere" and a.get("mahal") == oda]
        return f"{_tr(oda)}: " + (f"{len(odada)} pencere var ({', '.join(odada)})." if odada else "pencere yok.")
    dis = sum(1 for a in ie.get("acikliklar") or [] if a.get("tur") == "dis_kapi")
    ic = sum(1 for a in ie.get("acikliklar") or [] if a.get("tur") == "ic_kapi")
    return (f"Evde {sum(p.values())} pencere var: " + ", ".join(f"{o} {n} adet" for o, n in sorted(p.items(), key=lambda x: -x[1])) + ". "
            f"Dış kapı {dis}, iç kapı {ic} adet.")


_CEVAP = {"alan": _alan, "olcu": _olcu, "yukseklik": _yukseklik, "cati": _cati, "kaplama": _kaplama, "duvar": _duvar, "oda": _odalar, "odalar": _odalar, "pencere": _pencereler}


def karsilastir(*evler: dict) -> str:
    """Evlerin farkı, ev kayıtlarından: m², oda programı, kapalı alan, veranda, en büyük salon; son satır en büyüğü."""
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
    sirali = sorted(evler, key=lambda x: float(x["katalog_m2"]))
    fark = float(sirali[-1]["katalog_m2"]) - float(sirali[0]["katalog_m2"])
    if len(evler) == 2:
        son = f"{SC.gosterim(sirali[-1])} {_m2(fark)} daha büyük." if abs(fark) >= 0.1 else "İkisinin alanı aynı."
    else:
        son = f"En büyüğü {SC.gosterim(sirali[-1])}, en küçüğü {SC.gosterim(sirali[0])}."
    return "\n".join([*(satir(x) for x in evler), son])


_ODA_YOK = {"mutfak": "Bu planda ayrı bir mutfak odası yok. Mutfağı ayrı ev isterseniz \"mutfağı ayrı ev\" yazın.", "hol": "Bu planda hol yok.",
            "veranda": "Bu evde veranda yok."}


_ESYA = re.compile(r"\b(?:bulasik|camasir|kurutma) ma[kh]\w*|\bbuzdolab\w*|\b(?:ankastre|firin|ocak|kombi|termosifon|sofben|derin dondurucu)\w*")


def esya_sorusu(metin: str | None, ie: dict | None) -> str | None:
    """"mutfakta bulaşık makinası yeri var mı" (canlı, 27 Aralık 2026 07:12: fiyat cümlesi geldi): plan eşya göstermez; sorulan odanın
    ölçüsü yazılır, soru Lokman'a gider (çağıran). Eşya sorusu değilse None."""
    s = CO.norm(metin)
    if not ie or not _ESYA.search(s) or not re.search(r"\byer\w*|\bnere\w*|\bsig\w*|\bkon\w*|\bkoy\w*|\bolur m[iu]\w*|\bgir\w*|\bgelecek\b|\bgeliyor\w*", s) or re.search(r"\bdahil\b|\bveriyo\w*|\bveriliyo\w*", s):
        return None
    try:
        oda = metin if _istenen_odalar(metin, ie) else "mutfak" if re.search(r"\b(?:bulasik|buzdolab|ankastre|firin|ocak)", s) else ""
        olcu = _oda_olculeri(oda, ie, _plan(ie)) if oda else ""
    except Exception:                                              # plan kurulamazsa ölçü yazılmaz
        olcu = ""
    return " ".join(x for x in ("Planda eşya ve makine yeri çizilmez.", olcu, "Sorunuzu Lokman Bey'e ilettim.") if x)


_ERISIM = re.compile(r"\btekerlekli\w*|\bengelli\w*|\brampa\w*|\bbasamak\w*|\byurutec\w*|\b(?:zeminden|yerden|topraktan) (?:ne kadar )?yuks\w*")


def erisim_sorusu(metin: str | None, ie: dict | None) -> str | None:
    """"tekerlekli sandalye geçer mi kapılardan", "girişe rampa yapıyor musunuz" (canlı, 27 Aralık 2026 07:29, 07:31: fiyat cümlesi geldi):
    kapı genişlikleri plandan yazılır, ötesi Lokman'a gider (çağıran). Başka soruysa None."""
    s = CO.norm(metin)
    if not _ERISIM.search(s) or not re.search(r"\bm[iu]\w*\b|\bkac\b|\bne kadar\b|\bvar m\w*|\bnasil\b", s):
        return None
    kapi = _kapi_olcusu(ie) if ie and re.search(r"\btekerlekli\w*|\bengelli\w*|\bkapi\w*|\byurutec\w*", s) else ""
    return " ".join(x for x in (kapi, "Bu sorunun cevabı bende yok. Lokman Bey'e ilettim; size dönüş yapacak." + (" Açık planınız duruyor." if ie else "") if not kapi else "Sorunuzu Lokman Bey'e ilettim.") if x)


def plandan_yer(metin: str | None, ie: dict) -> str:
    """Odanın yeri, girişin yeri, kapı genişliği ve odanın ölçüsü sorusunun cevabı, açık plandan; soru bunlardan biri değilse ""."""
    s = CO.norm(metin)
    if _ODA_PENCERE.search(s) and (c := _oda_pencereleri(metin, ie)):
        return c
    if _IC_KAPI.search(s) and not _KAPI_OLCU.search(s) and (c := _ic_kapi_yeri(metin, ie)):
        return c
    p = [_giris_yeri(ie) if _GIRIS_YERI.search(s) else _oda_yeri(metin, ie) if _YER.search(s) and "gecikme" not in konular(metin) else ""]
    p += [_kapi_olcusu(ie) if _KAPI_OLCU.search(s) else ""]
    if not any(p) and re.search(r"\b(?:nerede\w*|nerde\w*|yok mu\w*|var mi\w*|gore(?:me|mi)\w*)\b", s) and (ie.get("mahaller") or []) and not _istenen_odalar(metin, ie):
        # "bunun mutfağı yok mu ben göremedim" (canlı, 27 Aralık 2026 06:56): evin planında o adla oda yok
        tur = [t for t, rx in _ODA_SOZLERI if re.search(rf"\b(?:{rx})\b", s)]
        if len(tur) == 1 and tur[0] in _ODA_YOK and not (tur[0] == "veranda" and (ie.get("verandalar") or genis_veranda(metin))):
            return _ODA_YOK[tur[0]]
    if _ODA_OLCU.search(s) and not re.search(r"\bpencere\w*|\bcam\w*", s):
        try:
            p.append(_oda_olculeri(metin, ie, _plan(ie)))
        except Exception:                                          # plan kurulamazsa bugünkü cevap (m²)
            pass
    return " ".join(x for x in p if x)


def cevapla(metin: str | None, ie: dict | None, aday: dict | None, standart: str = "", fiyat: bool = False, yer: bool = False) -> tuple[str, bool] | None:
    """Sorunun cevabı ve Lokman'a haber gerekip gerekmediği. `ie` açık planın ya da yazılan evin İş Emri; yoksa yalnız plandan bağımsız
    konular. None: bu mesajda tanınan soru yok (çağıran karar verir)."""
    ad = konular(metin)
    if ad == ["gecikme"]:
        return GECIKME, True
    parcalar, eksik = [], False
    if "oda" in ad and not re.search(r"\b(?:fiyat\w*|para|lira|tl|ucret\w*|teslim\w*|ne zaman|sure\w*|kaca(?! kac))\b", CO.norm(metin)):
        fiyat = False                                              # "sundurma ne kadar": fiyat değil, alan sorusu
    celik_mi = ((ie or {}).get("yapi") or {}).get("sistem") == "celik" or (aday or {}).get("motor") == "genel"
    if (ie or aday) and re.search(r"\b(?:prefabrik|celik) m[iu]\b", CO.norm(metin)) and not _TUR_SORUSU.search(CO.norm(metin)) and not re.search(r"\bkapi\w*|\bkarkas\w*|\bprofil\w*", CO.norm(metin)):
        parcalar.append(f"Bu ev {'çelik' if celik_mi else 'prefabrik'}.")                                       # "bu prefabrik mi çelik mi"
    if yer and ie and celik_mi and _YER.search(CO.norm(metin)) and (c := _celik_yeri(metin, ie)):
        return c, False
    if yer and ie and (c := plandan_yer(metin, ie)):              # "mutfak nerede", "bunun kapıları kaç santim", "çift kişilik yatak sığar mı"
        return c, False
    if yer and (c := erisim_sorusu(metin, ie)):
        return c, True
    if yer and (c := esya_sorusu(metin, ie)):                     # "çamaşır makinesi nereye konur"
        return c, True
    paket, paket_eksik = celik_ozellikleri(metin, ie, aday) if celik_mi else paket_cevabi(metin)      # form tek kat prefabriğindir
    if celik_mi:                                                   # standart yazısı da prefabriğindir: çelikte "neler dahil" evin paftasından
        standart = ""
        ad = [x for x in ad if x not in ("duvar", "kaplama")] if paket else ad
    if paket:
        parcalar, ad = [paket], [x for x in ad if x not in ("dahil", "pencere")]
    plan = None
    if ie and (ie.get("yapi") or {}).get("sistem") != "celik" and any(x in ad for x in ("alan", "oda", "odalar")):
        try:
            plan = _plan(ie)
        except Exception:                                          # plan kurulamazsa ev kaydındaki sayı kullanılır
            plan = None
    if ie and pencereli_oda(metin):                                # "banyo pencereli mi": o odanın pencereleri, plandan
        q, odalar = CO.norm(metin), [str(m.get("ad")) for m in ie.get("mahaller") or []]
        tur = [t for t, rx in _ODA_SOZLERI if re.search(rf"\b(?:{rx})\b", q)]
        uyan = [o for o in odalar if any(_tr_buyuk(a) in _tr_buyuk(o) for t in tur for a in _ODA_ADI[t])]
        if not uyan and tur == ["banyo"]:
            uyan = [o for o in odalar if "WC" in o.upper()]
        if uyan:
            parcalar += [_pencereler(ie, aday, plan, o) for o in uyan]
            ad = [x for x in ad if x not in ("oda", "pencere")]
    for x in ad:
        if x == "dahil":
            parcalar += [standart] if standart else []
            continue
        c = (_sorulan_oda(metin, ie or {}, aday, plan) if x == "oda" else _CEVAP[x](ie or {}, aday, plan)) if (ie or aday) else ""
        if c:
            parcalar.append(c)
        elif ie or aday:
            eksik = True
    bilinmeyen = paket_eksik or (bilinmeyen_konu(metin) and "dahil" not in ad and not paket)
    if not parcalar and not bilinmeyen and not eksik:
        return None
    if (fiyat and not paket) or "dahil" in ad or (celik_mi and paket and fiyat):
        parcalar.append(FIYAT)
    if bilinmeyen or eksik:
        parcalar.append(ILETTIM if not parcalar else "Sorunuzun öteki kısmını Lokman Bey'e ilettim.")
    return " ".join(parcalar), bilinmeyen or eksik


# ───────────────────────── "daha küçüğü", "başka ev", "ne önerirsiniz" ─────────────────────────
_DOLGU = {"bir", "bi", "tane", "sey", "seyler", "bisey", "biseyler", "biraz", "bunun", "bundan", "bunlardan", "bunlar", "bu", "su", "ev", "evi", "evler", "evleri", "plan", "plani", "planlar",
          "planlari", "planlardan", "model", "modeli", "modeller", "modelleri", "secenek", "secenekler", "secenekleri", "alternatif", "alternatifler", "var", "varmi", "yok", "yokmu", "mu", "mi", "mudur", "midir", "olan", "olani", "olsun", "olur",
          "goster", "gosterin", "gosterir", "gosterebilir", "misin", "misiniz", "gorelim", "goreyim", "bakalim", "bakayim", "bakabilir", "miyiz", "miyim", "istiyorum", "istiyoruz", "isterim",
          "lazim", "gerek", "baska", "farkli", "diger", "digerleri", "digerlerini", "ne", "neler", "daha", "abi", "hocam", "lutfen", "peki", "tamam", "ama", "da", "de", "ya", "ve", "icin", "musterim",
          "musteri", "begenmedi", "begenmedim", "begenmedik", "olmadi", "olmaz", "hic", "acaba", "elinizde", "sizde", "bana", "bize", "geldi", "cok", "fazla", "kadar", "biz", "ben", "o", "onun", "onlar", "simdi", "bide", "birde",
          "evlere", "evlerden", "evlerinizden", "evleriniz", "evlerinizi", "planlara", "modellere", "modellerden", "digerlerine", "elimizde", "elimde", "sizdeki", "baksak", "bakmak", "bakiyor", "bakarmisin",
          "gorsek", "gormek", "gorebilir", "gorebilirmiyim", "gorebilirmiyiz", "bakabilirmiyiz", "bakalimmi", "gosterirmisin", "gostersene", "gonder", "gonderin", "gonderir", "at", "atar", "atsana", "yolla", "sevmedi", "sevmedik", "hosuna", "gitmedi", "degistirmeyelim", "degistirme", "hayir", "bence", "yine", "baskalarini",
          "baskasi", "baskasini", "aynisi", "aynisinin", "aynisini", "aynisindan", "ayni", "kardesim", "usta", "ustam", "selam", "merhaba", "istiyor", "istedi", "bakti", "bakmis", "gosterdim", "gordu"}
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
    if not re.search(r"\b(var|varmi|yok|yokmu|goster\w*|bak\w*|gor\w*|olani|olanlar|olsa|istiyor\w*|lazim)\b", s):
        return None
    if not [w for w in kalan if w not in _DOLGU]:
        return "baska", f"{n}+1"
    yon = goreli(" ".join(kalan))
    return (yon, f"{n}+1") if yon else None


_UC_EV = re.compile(r"\ben (?:(kucuk|kucugu|ufak|ufagi|minik|ekonomik|ucuz|uygun)\w*|(buyuk|buyugu|genis)\w*)\b")
_UC_DISI = re.compile(r"\b(?:oda\w*(?!l)|salon\w*|banyo\w*|mutfak\w*|wc\w*|pencere\w*|kapi\w*|veranda\w*|cati\w*|kisa|erken|yakin|gec|az|cok)\b")


def uc_ev(metin: str | None) -> tuple[str, str | None] | None:
    """"en küçük eviniz hangisi", "en büyük 3+1 eviniz kaç metrekare" (canlı, 27 Aralık 2026 02:44): (yön, oda programı ya da None). Ev, plan ya
    da model anılmıyorsa ("en küçük oda") ya da m² yazılıysa None."""
    s = CO.norm(re.sub(r"(\d)\s*\+\s*(\d)", r"\1arti\2", metin or ""))
    m, oda = _UC_EV.search(s), re.search(r"\b([1-6])arti1\w*", s)
    if not m and oda and re.search(r"\bkac (?:metre\w*|m2\w*|metrekare\w*) ?(?:den|dan)? basl\w*|\bkac (?:metre\w*|m2\w*)? ?basl\w*", s):      # "3+1 kaç metreden başlıyor"
        return "en_kucuk", f"{oda.group(1)}+1"
    kalan = _ODA_SOZU.sub(" ", s)
    if not m or m2_araligi(metin) or re.search(r"\d\s*(?:m2|m²|metre)", metin or "", re.I) or _UC_DISI.search(kalan[m.end():] if not oda else re.sub(r"\b[1-6]arti1\w*", " ", kalan)) \
            or not re.search(r"\b(?:ev\w*|plan\w*|model\w*|yapi\w*|hangisi\w*|olani?)\b", s):
        return None
    if re.search(r"\bodasi?\b|\b(?:salon|mutfa|banyo|wc|tuvalet|veranda|teras|sundurma|hol|pencere|cati)\w* en\b", s):      # "salonu en geniş hangisi"
        return None
    sozle = _ODA_SOZU.search(s)
    n = oda.group(1) if oda else (str(_SAYI_SOZU.get(sozle.group(2), sozle.group(2))) if sozle and sozle.group(2) else None)
    return ("en_kucuk" if m.group(1) else "en_buyuk"), (f"{n}+1" if n else None)


_TUR_ISTE = re.compile(r"\bvazgec\w*|\bistemi\w*|\bolmasin\b|\bist(?:iyor|iyo|edi|er)\w*|\bbak(?:iyo|alim|ar)\w*|\bols(?:un|a)\b|\bolarak\b|\bdon(?:elim|du|us)\w*|\bcevir\w*|\bgec(?:elim|ti|sek)\w*|\byerine\b|"
                       r"\bgoster\w*|\bvar ?mi\b|\blazim\b|\bolur mu\b|\byapalim\b|\bversiyon\w*|\bhali\b|\bcelig(?:i|ini)\b|\bprefabrigi(?:ni)?\b")
_TUR_SORUSU = re.compile(r"\b(?:fark\w*|hangisi\w*|daha (?:iyi|saglam|ucuz|pahali|uygun)|avantaj\w*|kiyas\w*|karsilas\w*|ne demek|nedir)\b")


def tur_degisimi(metin: str | None) -> str | None:
    """"müşteri vazgeçti çelikten, prefabrik bakıyo şimdi" → prefabrik; "bunun çeliği olsa nasıl olur" → celik (canlı, 27 Aralık 2026 03:45).
    Kıyas sorusu ("çelik mi prefabrik mi daha iyi"), çelik kapı ve karkas sözü tür değildir."""
    s = re.sub(r"\bcelik (?:dis )?(?:kapi|karkas|profil|dikme|kasa|konstruksiyon)\w*", " ", CO.norm(metin))
    turler = {("celik" if x.startswith("celi") else "prefabrik") for x in re.findall(r"\b(?:celi[kg]|prefabri[kg]|prefab)\w*", s)}
    if not turler or _TUR_SORUSU.search(s) or not _TUR_ISTE.search(s) or re.search(r"\b(?:deprem\w*|saglam\w*|dayanikli\w*|ruhsat\w*|zemin\w*|garanti\w*)\b", s):
        return None
    birakilan = {("celik" if m.startswith("celi") else "prefabrik")
                 for x in re.findall(r"\b((?:celi|prefab)\w*) (?:yerine|istemi\w*|olmasin|vazgec\w*|degil)|\bvazgec\w* ((?:celi|prefab)\w*)", s) for m in x if m}
    if len(turler) == 1 and turler == birakilan:                  # "müşteri çelik istemiyormuş": öteki tür
        return "prefabrik" if "celik" in turler else "celik"
    turler -= birakilan
    return turler.pop() if len(turler) == 1 else None


_TOPLANTI = re.compile(r"\b([1-5]|bir|iki|uc|dort|bes) (?:adet |tane )?(?:ofis )?oda(?:li|si)?\b(?=.*\b(?:toplanti|bekleme|yemek|dinlenme) (?:oda|salon|alan)\w*|.*\b(?:1|bir|bi) (?:toplanti|bekleme|salon)\w*)")


def oda_sayisi(metin: str | None) -> str | None:
    """"2 oda bi toplantı odası" → "2+1" (canlı, 27 Aralık 2026 02:44: oda sayısı yazılmışken "Kaç oda istiyorsunuz?" soruluyordu)."""
    m = _TOPLANTI.search(CO.norm(metin))
    return f"{_SAYI_SOZU.get(m.group(1), m.group(1))}+1" if m else None


_YALIN_ODA = re.compile(r"(?<![\d+x,.])\b([1-5]|tek|bir|iki|uc|dort|bes) (?:adet |tane |goz |yatak )?oda(?:li|lik|si|yla)?\b(?! ?\d+ ?(?:in|nin|inci|numara\w*|penc\w*|kap\w*)\b| (?:penc|kap|numara))")
_IKI_ODA = re.compile(r"(?<![\d+x,.])\b([1-5]|iki|uc|dort|bes) (?:ya da|veya|yada|ila|-) ([1-5]|iki|uc|dort|bes) (?:adet |tane |yatak )?oda(?:li|lik)?\b")
_ARTILI = re.compile(r"\b([1-5]) ?\+ ?1\b")


def oda_programlari(metin: str | None) -> list[str]:
    """Yeni talepte "+1" yazılmadan söylenen oda sayısı: "2 odalı ucuz bişey" → ["2+1"]; "2 ya da 3 oda olabilir", "2+1 veya 3+1" → ikisi
    (canlı, 27 Aralık 2026 04:23: oda yazılmışken "Kaç oda istiyorsunuz?" iki kez soruldu). Salon sayılmaz; bayiye okunan hâli yazılır."""
    if len(ac := sorted(set(_ARTILI.findall(metin or "")))) == 2:
        return [f"{n}+1" for n in ac]
    s = CO.norm(metin)
    if m := _IKI_ODA.search(s):
        return sorted({f"{_SAYI_SOZU.get(n, n)}+1" for n in m.groups()})
    m = _YALIN_ODA.search(s)
    return [f"{ {'tek': 1, **_SAYI_SOZU}.get(m.group(1), m.group(1)) }+1"] if m else []


_KARARSIZ = re.compile(r"\bsen (?:oner|sec|bak)\w*|\bsiz (?:onerin|secin|ne oner\w*)|\boner(?:in|ir misin\w*|ebilir misin\w*|i(?:niz|n)? (?:ne|var)\w*)\b|\bfark ?etmez\w*|\bfarketmez\w*|\bkararsiz\w*|"
                       r"\bkarar ver(?:eme|me)\w*|\bbilm(?:iyor|iyo|em)\w*|\bemin degil\w*|\bhepsini? (?:goster|at|gonder|gorelim|bakalim)\w*|\bne(?:ler)? var (?:elinizde|sizde)\b|"
                       r"\ben cok (?:satan|satilan|tercih|begenilen|istenen)\w*|\bhepsi olur\b|\bfikrim yok\b")


def kararsiz(metin: str | None) -> bool:
    """Oda sayısı sorusuna sayı içermeyen cevap: "bilmiyorum sen öner", "fark etmez", "en çok satan hangisi" (canlı, 27 Aralık 2026 04:24)."""
    return bool(_KARARSIZ.search(CO.norm(metin))) and not re.search(r"\d", metin or "")


_RESIM_IC = re.compile(r"\bic(?:i|ini|inin|inden|ten|eri\w*)? (?:gorun\w*|resm\w*|resim\w*|foto\w*|gor(?:ebil\w*|elim|eyim|sek)|nasil)\b|\bic mekan\w*")
_RESIM_FOTO = re.compile(r"\bfoto\w*|\bvideo\w*|\bgercek (?:resm\w*|resim\w*|hal\w*)|\byapilmis (?:hal\w*|ornek\w*|ornegi\w*|ev\w*|resm\w*)|\bbitmis (?:hal\w*|resm\w*)|\bmusteri resm\w*")
_RESIM_3B = re.compile(r"\b3 ?(?:d|boyut\w*)\b|\buc boyut\w*|\brender\w*|\banimasyon\w*")
_RESIM_DIS = re.compile(r"\b(?:dis(?:i|ini|inin|indan|tan|ari\w*)?|cephe\w*|on(?:u|unu|den)?|arka(?:si|sini|dan)?|yan(?:i|dan)?) (?:\w+ )?(?:gorun\w*|resm\w*|resim\w*)\b|\bnasil (?:gorun\w*|durur|duruyo\w*)\b"
                        r"|\bevin (?:resm\w*|resim\w*)|\bgorunus\w*(?= (?:at|gonder|goster|var|yok))|\bcephe\w* (?:at|gonder|goster|var|nasil)\w*")


_RESIM_CAD = re.compile(r"\bauto ?cad\w*|\bdwg\w*|\bdxf\w*|\bcad (?:dosya\w*|cizim\w*)|\bskech ?up\w*|\bsketch ?up\w*|\bifc\w*")
_RESIM_BASKI = re.compile(r"\bbaski\w*|\bbastir\w*|\bbas(?:abil\w*|sam|ayim|alim|icam|acagim)\b|\bbuyuk (?:boy )?(?:resm\w*|resim\w*|gorsel\w*|cikti\w*)|\b(?:daha )?net (?:resm\w*|resim\w*|gorsel\w*|hal\w*)|\b(?:a3|a2|a4)\b|\bcikti al\w*|\bcozunurlu\w*")


_RESIM_KUCUK = re.compile(r"\b(?:resim\w*|resm\w*|yazi\w*|gorsel\w*|plan(?:i|lar|lari)?)\b(?: \w+){0,2} (?:kucuk|okunm\w*|okuyam\w*|gorunm\w*|goremi\w*|goremed\w*|secemi\w*)\b")


def resim_sozu(metin: str | None) -> str | None:
    """Evin görünüşünü ya da dosyasını isteyen söz: "cad" (AutoCAD), "baski" (büyük, net resim; canlı, 27 Aralık 2026 06:04–06:07: ikisine de
    "Fiyat ve teslim süresi teklifte yazar" geliyordu), "ic", "foto" (fotoğraf, video, yapılmış örnek), "3b" ya da "dis" (canlı, 27 Aralık 2026 04:14: "bu evin dıştan
    resmi yok mu" cevapsız kalıyordu; "3 boyutlu görebilir miyim" dış ölçü sorusu sanılıyordu). Oda ve pencere değişikliği değildir."""
    s = CO.norm(metin)
    if re.search(r"\b(?:olsun|yapalim|degis\w*|kaldir\w*|ekle\w*)\b", s):
        return None
    return next((ad for ad, r in (("cad", _RESIM_CAD), ("baski", _RESIM_BASKI), ("3b", _RESIM_3B), ("ic", _RESIM_IC), ("foto", _RESIM_FOTO), ("dis", _RESIM_DIS), ("kucuk", _RESIM_KUCUK)) if r.search(s)), None)


RESIM_YOK = {"cad": "Çizimin AutoCAD dosyasını gönderemiyorum.", "3b": "Üç boyutlu resim gönderemiyorum.", "ic": "Evin iç resmini gönderemiyorum.", "foto": "Yapılmış evin fotoğrafını gönderemiyorum."}


_UCUZ_KUCUK = re.compile(r"\b(?:kucu(?:k|c)\w*|ufa(?:k|c)\w*|minik\w*|ekonomik\w*|ucuz\w*|hesapli\w*|uygun fiyat\w*|butce(?:m|miz|si)? (?:az|kisitli|dusuk|dar)\w*)\b")


def kucuk_istek(metin: str | None) -> bool:
    """Oda sayısı yazılmadan küçük ya da ucuz ev isteği: "anneme küçük ev", "hobi bahçesine ufak bişey"."""
    s = CO.norm(metin)
    return bool(_UCUZ_KUCUK.search(s)) and not re.search(r"\b(?:oda|salon|mutfa\w|banyo|wc|pencere|veranda|cati)\w* (?:kucuk|ufak)|\b(?:kucuk|ufak) (?:oda|salon|mutfa\w|banyo|wc|pencere|veranda)\w*", s)


_EV_LISTESI = re.compile(r"\b(?:ne|neler|hangi\w*(?: ev\w*| model\w*| plan\w*)?) var(?:mis)? (?:elinizde|elinde|sizde|sende)\b|\b(?:elinizde|elinde|sizde|sende) (?:ne|neler|hangi\w*)\b|\bhangi (?:ev|model|plan)\w* var\b|"
                         r"\bne(?:ler)?(?: gibi)? (?:ev|model|plan)\w* var\b|\b(?:ev|model|plan|ornek|cesit)(?:ler(?:iniz)?(?:i|in|den)?|iniz(?:i|den)?) (?:\w+ ){0,2}(?:goster\w*|gor(?:elim|eyim|ebil\w*|sek)|at|atin|atar|atsana|gonder\w*|yolla\w*|bak(?:alim|ayim|abil\w*))\b|"
                         r"\ben yakin\w* (?:\w+ )?(?:ne|hangi\w*|ev\w*|model\w*|olan\w*)\b|\b(?:sen|siz|bi|bir) (?:goster|gosterin|gosterir misin)\w*\b|\bne(?:ler)? var ne(?:ler)? yok\b")


def ev_listesi_istegi(metin: str | None) -> bool:
    """Oda, m² ya da kod yazmadan evleri görme isteği: "en yakın ne var elinizde gösterin bari", "küçük evlerin resmini at", "hangi evleriniz var"
    (canlı, 27 Aralık 2026 04:52: üç kez aynı fiyat cümlesi geldi)."""
    return bool(_EV_LISTESI.search(CO.norm(metin)))


_SORACAK = re.compile(r"(?:(?:bi|bir)? ?(?:sey|bisey|birsey|soru|sorum) ?(?:sor(?:cam|acam|acagim|acaktim|abilir mi\w*|ayim|ucam|icam)|var|vardi)|sor(?:um|u) var(?:di)?|soru sora\w* mi\w*)")


def soracak(metin: str | None) -> bool:
    """Yalnız "bişey sorcam", "bir sorum var": sorunun kendisi henüz yazılmadı."""
    return bool(_SORACAK.fullmatch(re.sub(r"\b(?:merhaba|selam\w*|abi|hocam|kolay gelsin|usta|kardes\w*|pardon|size|sana|ben)\b", " ", CO.norm(metin)).strip().replace("  ", " ")))


def goreli(metin: str | None) -> str | None:
    """Mesaj yalnız "başka ev göster" sözü mü: "kucuk" ("daha küçüğü yok mu", "bu çok büyük geldi"), "buyuk" ("daha büyük bir ev var mı", "bu
    küçük geldi") ya da "baska" ("başka plan göster", "müşterim beğenmedi, başka bir şeyler bakalım"). Oda, pencere ya da başka bir söz
    taşıyan mesaj değildir: "salon daha büyük olsun" plan değişikliğidir (K21)."""
    # "değişiklik istemiyorum başka ev görmek istiyorum" (canlı, 27 Aralık 2026 07:01: fiyat cümlesi geliyordu)
    ws = re.sub(r"\b(?:degisiklik\w*|revizyon\w*|revize\w*|degistirmek) (?:istemi\w*|yok|degil|yapma\w*)\b", " ", CO.norm(metin)).split()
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
    if {"baska", "farkli", "diger", "digerleri", "digerlerini", "alternatif", "alternatifler", "digerlerine", "baskasi", "baskasini", "baskalarini"} & set(ws):
        return "baska"
    return None


_VERANDALI = re.compile(r"\bverandali(?:si|sini|lar\w*)?\b(?! m[iu]\b)|\bverandasi olan\w*|\bveranda (?:olan|var)\w*")
_VERANDASIZ = re.compile(r"\bverandasiz\w*|\bveranda(?:si)? (?:olmayan|olmasin|istemi\w*|yok)\w*")


def veranda_sozu(metin: str | None) -> str | None:
    """"bu boyda verandalı ev var mı", "verandasız 2+1 istiyorum" (canlı, 27 Aralık 2026 04:02): ev aranırken veranda sözü. Plana veranda ekleme
    ya da kaldırma isteği ("öne veranda ekle", "verandası olsun") değildir."""
    s = CO.norm(metin)
    if re.search(r"\b(?:ekle\w*|koy\w*|yap\w*|kapat\w*|kaldir\w*|cikar\w*|bunun verandasi|m2|kac)\b", s):
        return None
    return "verandasiz" if _VERANDASIZ.search(s) else "verandali" if _VERANDALI.search(s) else None


_VERANDA_GENIS = re.compile(r"\bveranda\w* (?:cok |biraz |en )?(?:daha )?(?:buyuk|genis|ferah)\w*|\b(?:daha |en )?(?:buyuk|genis|ferah) veranda\w*")


def genis_veranda(metin: str | None) -> bool:
    """"o zaman verandası daha büyük 3+1 göster" (canlı, 27 Aralık 2026 07:11): verandası geniş başka ev aranıyor. Açık planın verandasını
    büyütme isteği ("verandası daha büyük olsun") değildir."""
    s = CO.norm(metin)
    return bool(_VERANDA_GENIS.search(s) and re.search(r"\b(?:ev(?:i|ler\w*)?|model\w*|olan\w*|baska\w*|goster\w*)\b|\b[1-5] 1\b|\b[1-5]\+1\b", s)
                and not re.search(r"\b(?:ekle\w*|koy\w*|yap\w*|olsun|buyut\w*|kapat\w*|kaldir\w*|cikar\w*|m2|kac|hangisi\w*)\b", s))


_ARALIK = re.compile(r"(?<![\d.,x])(\d{2,3})\s*(?:-|–|ile|ila|ve|veya|ya da)?\s*(\d{2,3})\s*(?:(?:m2|m²|mt2|metre\s*kare|metrekare|metre|mt|m)?\s*(?:arasi|arası|arasinda|arasında|civari|civarı)|(?:m2|m²|mt2|metre\s*kare|metrekare))", re.I)


def m2_araligi(metin: str | None) -> tuple[float, float] | None:
    """"60 70 metre arası", "80-90 m² arası", "30 35 metrekare" → (60, 70). Oda, veranda, arsa sözü olan cümlede okunmaz."""
    from .karar import _alan_disi
    if any(_alan_disi(w) for w in CO.norm(metin).split()):
        return None
    m = _ARALIK.search((metin or "").replace("İ", "i").lower())
    if not m:
        return None
    a, b = float(m.group(1)), float(m.group(2))
    return (a, b) if 15 <= a < b <= 400 and b <= 2 * a else None


_M2_SOZU = re.compile(r"(?<![\d.,x+])(\d{2,3})(?:\s*(?:-|–|ile|ila)?\s*(\d{2,3}))?\s*(?:m|mt|metre(?:lik)?)\b(?!\s*(?:x|\*|×|en|boy|genis|geniş|uzun))", re.I)


# "biraz daha büyüğü olsa 110 120 gibi" (canlı, 27 Aralık 2026 03:32): birim yazılmamış iki sayı, büyük ya da küçük ev sözüyle
_M2_CIFT = re.compile(r"(?<![\d.,x+])(\d{2,3})\s*(?:-|–|ile|ila|,)?\s*(\d{2,3})\s*(?:gibi|falan|filan|arası|arasi|civarı|civari)\b", re.I)


def m2_sozu(metin: str | None, soruldu: bool = False) -> tuple[float, float] | None:
    """Evin m²'si "metre" ile yazılmış: "3 oda bi salon çelik ev, müşteri 110-120 metre istiyo", "2+1 70 metre falan" (canlı, 27 Aralık 2026
    02:52: m² ikinci kez soruluyordu). Oda sayısı sözü çıkarılır; başka oda, veranda ya da arsa sözü kalırsa okunmaz. `soruldu`: m² sorusunun
    cevabı yalnız sayı da olabilir ("120", "120 falan")."""
    from .karar import _alan_disi
    s = re.sub(r"\b(?:\d|bir|bi|iki|üç|uc|dört|dort|beş|bes)\s*(?:\+\s*\d|oda(?:lı|li)?|salon(?:lu)?)\b", " ", (metin or "").replace("İ", "i").lower())
    if any(_alan_disi(w) for w in CO.norm(s).split()) or re.search(r"\d\s*[x*×]\s*\d", s):
        return None
    m = _M2_SOZU.search(s) or (_M2_CIFT.search(s) if re.search(r"\b(?:daha )?(?:buyug|buyuk|kucug|kucuk)\w*", CO.norm(s)) else None) or (re.fullmatch(r"\s*(?:abi |hocam )?(\d{2,3})()\s*(?:falan|filan|civarı|civari|olsun|olur|gibi|kadar)?[\s.!]*", s) if soruldu else None)
    if not m or len(_M2_SOZU.findall(s)) > 1:
        return None
    a, b = float(m.group(1)), float(m.group(2) or m.group(1))
    return (a, b) if 25 <= a <= b <= 400 and b <= 2 * a else None


_ONERI = re.compile(r"\bne onerir\w*|\bonerin\w* (?:ne|nedir|var)\w*|\btavsiye\w*|\boneri\w*|\bne tavsiye\w*|\bhangisini onerir\w*|\bfikir ver\w*")


def oneri_sozu(metin: str | None) -> bool:
    return bool(_ONERI.search(CO.norm(metin)))


_ARSA = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:m|mt|metre)?\s*(?:['’]?\s*[yd]?[ea]|x|×|\*|-|'?ye|'?ya|'?e|'?a)?\s*(?:['’]\s*)?(?:x|×|\*)?\s*(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:m\b|mt|metre)", re.I)
_ARSA_BIRIMSIZ = re.compile(r"\b(\d{1,2}(?:[.,]\d{1,2})?)\s*(?:x|×|\*|['’ ]?\s*[yd]?[ea]\b)\s*(\d{1,2}(?:[.,]\d{1,2})?)\b(?!\s*(?:m2|m²|metrekare))")      # "arsam 12 ye 25"


def arsa_olcusu(metin: str | None) -> tuple[float, float] | None:
    """"arsam 7'ye 12 metre", "arsa 10x20" → (7, 12); kısa kenar önce. "arsa" sözü yoksa None."""
    if not re.search(r"\b(arsa|parsel|tarla|bahce)", CO.norm(metin)):
        return None
    yazi = (metin or "").replace("İ", "i").lower()
    if re.search(r"\b\w*kulube\w*|\bbufe\w*", CO.norm(metin)):            # "bahçeye bekçi kulübesi 3e 4": ölçü yapınındır, arsanın değil
        return None
    m = _ARSA.search(yazi) or (_ARSA_BIRIMSIZ.search(yazi) if re.search(r"\b(?:arsa|parsel|tarla)", CO.norm(metin)) else None)
    if not m:
        return None
    a, b = sorted(float(x.replace(",", ".")) for x in m.groups())
    if a >= 40 and re.match(r"[\d.,]+\s+[\d.,]+", m.group(0)):              # "70 80 metre olsun, arsa dar" (canlı, 27 Aralık 2026 06:28): evin m²'si, arsanın kenarı değil
        return None
    return (a, b) if 3 <= a <= b <= 200 else None


_EN = r"(?:en(?:i|inin|ini|den)?|genisli(?:k|gi|gini)|cephe(?:si|sinin|sini)?)"
_SAYI_M = r"(\d{1,2}(?:k\d{1,2})?)\s*(?:m|mt|metre)"          # "7,5" → "7k5": sadeleştirme virgülü siliyor
_EN_SINIRI = (re.compile(rf"\b{_EN}\b(?: \w+){{0,3}} {_SAYI_M}(?:yi|den|yu)? ?(?:gecme\w*|asma\w*|fazla olma\w*|buyuk olma\w*|genis olma\w*|dar\b|kucuk\b|az\b|kadar\b|olabil\w*|olsun\b|i gecme\w*)"),
              re.compile(rf"\ben (?:fazla|cok) {_SAYI_M}\w*(?: \w+){{0,2}} {_EN}\b"),
              re.compile(rf"\b{_SAYI_M}(?:yi|den|yu)? ?(?:gecme\w*|asma\w*|fazla olma\w*|genis olma\w*)(?: \w+){{0,2}} {_EN}\b"),
              re.compile(rf"\b(?:arsa\w*|parsel\w*|{_EN})\b(?: \w+){{0,4}} {_SAYI_M}(?:yi|den|yu)? ?(?:gecme\w*|asma\w*|sigma\w*)"))


def en_siniri(metin: str | None) -> float | None:
    """"arsa dar 7 metreyi geçmesin eni", "eni 7 metreyi geçmeyen hangileri", "en fazla 8 metre genişlik" → evin en büyük eni, metre
    (canlı, 27 Aralık 2026 06:28–06:31: okunmuyordu). Pencere ya da oda sözü olan cümlede okunmaz."""
    s = CO.norm(re.sub(r"(\d)[.,](\d)", r"\1k\2", metin or ""))
    if re.search(r"\b(?:pencere\w*|cam\w*|kapi\w*|oda(?:si|sinin|nin)|salon\w*|mutfa\w*|banyo\w*|veranda\w*)\b", s):
        return None
    m = next((m for r in _EN_SINIRI if (m := r.search(s))), None)
    x = float(m.group(1).replace("k", ".")) if m else 0.0
    return x if 3 <= x <= 20 else None


def dis_en_boy(a: dict) -> tuple[float, float] | None:
    """Evin dış ölçüsü, metre: (kısa kenar, uzun kenar)."""
    o = (a.get("ozet") or {}).get("dis_olcu_cm")
    return tuple(sorted(float(x) / 100 for x in o)) if o else None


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
