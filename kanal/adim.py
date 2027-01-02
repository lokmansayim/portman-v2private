"""İE-50 (D-286, D-297) · Bayiyle görüşmenin altı adımı (LLM yok; tek kat prefabrik).

Lokman, 2 Ocak 2027 08:14:04 UTC kartı "Evet, taslaktaki gibi" (onaylı akış: "Portman Kullanım Kılavuzu", dört yol):
  1 Talep formu · 2 Evi seçin · 3 Planı kontrol edin · 4 Çatıyı seçin · 5 Özet · 6 Kontrol ve teklif
  - Her adımın mesajı "Adım n / 6" başlığıyla gelir. Mühürlü çatı mesajına (M-08) yalnız başlık eklenir.
  - "Revize et" ve "Değiştir" aynı listeyi açar: pencere ölçüsü, başka ev, özellikler, yeni çizim, Lokman Bey'e not (özette çatı da).
  - Okunamayan söz için yeni kelime kuralı yazılmaz (D-286): bot yapamadığını söyler, isteği not eder, bulunulan adımın düğmesini gösterir
    (`durak`). Ses, video, yalnız "tamam" ve eski düğme de aynı cevabı alır; hiçbiri onay sayılmaz.
  - Özellikler bir talepte bir kez sorulur (`standart_adimi.bilinen_secim`).
Açık: `standart_adimi.acik` ve `mesaj_katmani`. Kapalıyken bu modül hiçbir mesajı değiştirmez. Metinlerin hedef örneği
`testler/adim/hedef.json`; akışın öteki metinleri `standart_adimi.py` ve `onay_kapisi.py`'dedir.
"""
from __future__ import annotations

import copy
import json
import re
import time

import standart_adimi as SA
import talep_formu as TF

BASLIKLAR = {1: "Talep formu", 2: "Evi seçin", 3: "Planı kontrol edin", 4: "Çatıyı seçin", 5: "Özet", 6: "Kontrol ve teklif"}
ILK_GOVDE = ("Formu doldurun. Size uyan evleri resimli kartlarla gönderirim.\n\nÇiziminiz varsa fotoğrafını ya da PDF'ini gönderin.")
ALBUM_GOVDE = "Resimli ev albümünü açın. Beğendiğiniz evi işaretleyin ve gönderin."
PLAN_SONU = "Plan doğruysa \"Onayla\"ya basın."
LISTE_SORUSU = "Neyi değiştirelim? Listeden seçin."
LISTE_DUGMESI = "Listeyi aç"
PENCERE_SORUSU = "Hangi pencere?"
BASKA_OLCU = "Ölçüyü santimetreyle yazın. Önce genişlik, sonra yükseklik. Örnek: 140x120."
OLCU_OKUNMADI = "Ölçüyü okuyamadım. Önce genişlik, sonra yükseklik yazın. Örnek: 140x120."
SIGMIYOR = "{olcu} bu pencereye sığmıyor."
CIZIM_ISTE = "Yeni çizimin fotoğrafını ya da PDF'ini gönderin. Okuyup planı hazırlarım."
NOT_ISTE = "Notunuzu tek mesajla yazın. Lokman Bey son kontrolde görür."
NOT_YAZILDI = "Notunuzu yazdım. Lokman Bey son kontrolde görür."
NOT_BIRAKILDI = "Not yazmadım."
BEKLEME_SN = 3600                      # "Notunuzu yazın" ya da "Ölçüyü yazın"dan sonra bu süre içinde yazılan ilk mesaj cevaptır
ANLAMADIM = "Bunu anlayamadım."
ESKI_DUGME = "Bu düğme eski bir mesaja ait."
OZELLIK_AYNI = "Seçimlerinizi kaydettim. Plan değişmedi."
PENCERE_YOK = "Bu planda ölçüsü değişecek pencere yok."
HAK_DOLDU = "Bu planda {n} değişiklik yaptım; daha fazlasını kendim çizemiyorum. İsteğinizi Lokman Bey'e not yazdım; son kontrolde görür."
SECIM = re.compile(r"^(?:pencere|ev|ozellik|cizim|not|cati|s\d{1,2}|w\d{1,2}(?:-(?:baska|\d{2,3}x\d{2,3}))?)$")      # g:<no>-rNN:<seçim>
_OLCU = re.compile(r"(?<![\d.,])(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:cm|m)?\s*[xX×*]\s*(\d{1,3}(?:[.,]\d{1,2})?)(?![\d.,])")
_PLAN_HAZIR = re.compile(r"\s*Ön onay planınız hazır[^.]*\.")
_PLAN_DURUYOR = re.compile(r"\s*Planınız \([^)]*\) (?:değişmedi|duruyor)((?:; [^.]*)?)\.(?: Onaylayabilir ya da başka bir değişiklik yazabilirsiniz\.)?"
                           r"(?: Değişikliği oda ve ölçüyle yazın \(örn\. [^)]*\)\.)?")
_CATI_DEGISTI = re.compile(r"Çatı: (.+?) \([^)]*\)\. Plan aynı")
_DURUYOR = re.compile(r"\s*(?:Açık planınız duruyor|Yukarıdaki evler duruyor|Evler yukarıda duruyor|Onayladığınız plan \([^)]*\) için teklifi PortatifEv hazırlıyor"
                       r"\. Teklif bu sohbete gönderilir)\.")
_KOD_YAZIN = re.compile(r" ya da kodunu yazın \([^)]*\)")
_ONAY_DUSTU = re.compile(r"\s*Bu değişiklik r\d+ onayınızı geçersiz kıldı\. r\d+ için yeniden onay gerekir\.")
_ONAY_CEVABI = re.compile(r"(?:Çatı: [^.]*?\. Plan r\d+ aynen kalır\. )?Onayınız kaydedildi \([^)]*\)\.")
OKUNAMADI = ("anlaşılmadı", "anlaşılmadı: Lokman'a iletildi", "anlaşılmadı: evler açık")
ONCELIK_OLCU = ("120x120", "160x120", "120x160", "160x180", "180x180")


def acik(settings: dict | None) -> bool:
    """Standartlar formu yayında değilse akış açılmaz: Adım 5'in formu gidemezdi (`worker.isle` ile aynı koşul)."""
    import worker as W
    return SA.acik(settings or {}) and W.form_kimligi(settings or {}, "standart") is not None


def baslik(n: int, ad: str | None = None) -> str:
    return f"*Adım {n} / 6 · {ad or BASLIKLAR[n]}*"


ILK_MESAJ = f"{baslik(1)}\n{ILK_GOVDE}"
ALBUM_MESAJI = f"{baslik(1, 'Hazır evler')}\n{ALBUM_GOVDE}"


def basina(satir: dict, bas: str) -> dict:
    """Seçenek satırının başına adımın başlığı (yerinde). Kartların yedek mesajı da aynı başlıkla gider. Çatı mesajının kendisi (M-08)
    değişmez; ev kartlarından yalnız "ya da kodunu yazın" çıkar."""
    import worker as W
    for y in [satir, *((satir.get("yedek") or {}).get("satirlar") or [])[:1]]:
        govde = str(y.get("body") or "")
        yeni = f"{bas}\n{_KOD_YAZIN.sub('', govde) if bas == baslik(2) else govde}".strip()
        y["body"] = yeni[:W.WA_GOVDE] if y.get("kind") == "interactive" else yeni[:4000]
        if y.get("kind") == "interactive":
            y["interactive"]["body"]["text"] = W._govde(yeni, W.WA_GOVDE)
    return satir


# ───────────────────────── planın adı ve metni ─────────────────────────
def _kucuk(s) -> str:
    from beyin import secenek as SC
    return SC._kucuk(s)


def _bas_buyuk(s: str) -> str:
    return ("İ" if s[:1] == "i" else s[:1].upper()) + s[1:]


def _kaynak(ie: dict) -> str:
    return str((ie.get("talep") or {}).get("kaynak") or "")


def plan_adi(ie: dict, katalog, rev: bool = True) -> str:
    """Bayinin gördüğü ad: "PA-06 r02", çizimde "Çiziminiz r01", dış ölçüden kurulan planda "Planınız r01"."""
    from beyin import gorsel_okuma as GO, karar as KR
    k = _kaynak(ie)
    ad = "Çiziminiz" if k == GO.KAYNAK else "Planınız" if not k or k.startswith("GRID-") else KR._gorunen_kod(katalog, k)
    return f"{ad} r{int(ie.get('revizyon') or 1):02d}" if rev else ad


def pdf_adi(ie: dict, katalog) -> str:
    """Bayiye giden plan PDF'inin adı: "PA-06 r01.pdf". Talep numarası mesajın altındaki satırda ve PDF'in içindedir."""
    return f"{plan_adi(ie, katalog)}.pdf"


def degisiklik_yazisi(metin: str) -> str:
    """Değişiklik notu bayinin diliyle: "MUTFAK 120x100 sol penceresi 120x120" → "mutfak penceresi (sol) 120x120"."""
    oda = r"([A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ0-9 .+/]*?)"
    metin = re.sub(oda + r" \d{2,3}x\d{2,3}(?: (sol|sağ|ön|arka))?(?: \(\d+\))? penceresi (\d{2,3}x\d{2,3})",
                   lambda m: f"{_kucuk(m[1])} penceresi" + (f" ({m[2]})" if m[2] else "") + f" {m[3]}", metin)
    return re.sub(oda + r" penceresi (\d{2,3}x\d{2,3})", lambda m: f"{_kucuk(m[1])} penceresi {m[2]}", metin)


def _plan_basi(ie: dict, katalog, ozet: str) -> str:
    """Adım 3'ün ilk satırı: yeni planda "PA-06 · 87 m² · 2+1" ya da "Çiziminizdeki plan, 8,98 × 8,88 m, 3+1"; revizyonda "PA-06 r02"."""
    from beyin import gorsel_okuma as GO, karar as KR, secenek as SC
    k, ad = _kaynak(ie), KR._musteri_adi(ie)
    if int(ie.get("revizyon") or 1) > 1:
        bas = plan_adi(ie, katalog)
    elif k == GO.KAYNAK:
        bas = re.sub(r"^(Çiziminizdeki plan) \((.+)\)$", r"\1, \2", str(ozet or "Çiziminizdeki plan").strip().rstrip("."))
    elif (a := katalog.aday(k)) is not None:
        m2 = a.get("katalog_m2")
        bas = " · ".join(x for x in (SC.gosterim(a), f"{SC._m2_yazi(m2)} m²" if m2 is not None else "", SC.oda_adi(a.get("oda_programi"))) if x)
    else:
        bas = "" if not k or k.startswith("GRID-") else KR._gorunen_kod(katalog, k)
    return f"{bas} (müşteri: {ad})" if bas and ad else bas


def plan_metni(mesaj: str, ie: dict, katalog, ozet: str = "", son: bool = True) -> str:
    """`karar._is_emri_uret`'in plan metni → Adım 3'ün metni. Planın başı ve değişikliği yeniden yazılır; öteki cümleler (not, uyarı,
    yapılamayan istek) aynen kalır, düşmez."""
    kalan = _PLAN_HAZIR.sub("", mesaj or "")
    bas0, ayrac, deg = str((ie.get("talep") or {}).get("metin") or "").partition(" · Değişiklik: ")
    if not ayrac and bas0.startswith("Değişiklik: "):
        bas0, deg = "", bas0[len("Değişiklik: "):]
    bas = _plan_basi(ie, katalog, ozet)
    cati = _CATI_DEGISTI.search(kalan)
    if cati:                                                       # yalnız çatı değişti: "Çatı: kırma. Plan aynı."
        kalan = kalan.replace(cati.group(0), f"Çatı: {_kucuk(cati.group(1))}. Plan aynı")
    else:
        for cumle in (f"{bas0}. " if bas0 else "", f"{bas0}." if bas0 else "", f"Değişiklik: {deg}. " if deg else "", f"Değişiklik: {deg}." if deg else ""):
            if cumle and cumle in kalan:
                kalan = kalan.replace(cumle, "", 1)
    if deg and int(ie.get("revizyon") or 1) == 1:                  # Talep formunun seçimleri özette yazar; yeni planda "değişiklik" değildir
        sd = set(SA.standart_disi(ie, ie.get("bina_ozellikleri") or {}))
        deg = ", ".join(x for x in deg.split(", ") if x not in sd)
    kalan = " ".join(x for x in re.split(r"[ \t]+", kalan.strip()) if x)
    ilk = bas + ((". " if bas else "") + f"Değişiklik: {degisiklik_yazisi(deg)}" if deg and not cati else "")
    if cati and kalan.startswith("Çatı: "):
        ilk, kalan = f"{ilk}. {kalan}", ""
    elif deg and ilk:
        ilk += "."
    return "\n".join(x for x in (ilk, kalan, PLAN_SONU if son else "") if x)


# ───────────────────────── neredeyiz: bulunulan adım ─────────────────────────
def adim_no(d: dict) -> str:
    """Konuşmanın adımı: form (1) | evler (2) | okuma (çizim, 2) | soru | plan (3) | cati (4) | ozellik (5, form) | ozet (5) | teklif (6) | '' (bu akışta değil)."""
    st, sec, co = SA.aktif(d), d.get("secenek_seti") or {}, d.get("cizim_okuma") or {}
    if d.get("son_soru_alani") == "cizim_okuma" and co.get("durum") in ("teyit", "soru", "duzeltme"):
        return "okuma" if co["durum"] == "teyit" else "soru"
    if d.get("cati_adimi") and sec.get("durum") == "acik" and sec.get("tur") == "cati_varyanti":
        return "cati" if SA.prefabrik_mi(d) else ""
    if st is not None:
        return {"form": "ozellik", "ozet": "ozet"}.get(st.get("durum"), "teklif")
    if d.get("son_is_emri") and d.get("asama") in ("onay_bekliyor", "revizyon", "uretildi"):
        return "plan" if SA.prefabrik_mi(d) else ""
    if sec.get("durum") == "acik" and sec.get("adaylar"):
        return "evler" if sec.get("tur") == "alan" and not any(a.get("motor") == "genel" for a in sec["adaylar"]) else ""
    if d.get("asama") in ("onaylandi", "yonlendirildi"):
        return ""
    return "form"


def durak(k, katalog) -> dict | None:
    """Bayinin bulunduğu adım: {"no", "metin", "butonlar"? , "form"? ("talep" | "standart")}. Bu akışta değilse None."""
    from beyin import secenek as SC
    d, a = k.d, adim_no(k.d)
    no, rev = SA._plan(d)
    if a == "form":
        return {"no": 1, "metin": "Adım 1 / 6: Talep formunu doldurun ya da çiziminizi gönderin.", "form": "talep"}
    if a == "evler":
        st = d["secenek_seti"]
        return {"no": 2, "metin": "Adım 2 / 6: evi seçin. Kartlar yukarıda duruyor.",
                "butonlar": [{"id": f"s:{st['id']}:{x['kod']}", "baslik": f"Seç: {SC.gosterim(x)}"[:20]} for x in st["adaylar"][:3]]}
    if a == "okuma":
        iz = d["cizim_okuma"]["iz"]
        return {"no": 2, "metin": "Adım 2 / 6: çiziminizin okuması sizi bekliyor.",
                "butonlar": [{"id": f"c:{iz}:d", "baslik": "Doğru"}, {"id": f"c:{iz}:z", "baslik": "Düzelt"}]}
    if a == "plan":
        return {"no": 3, "metin": f"Adım 3 / 6: {plan_adi(d['son_is_emri'], katalog)} sizi bekliyor.",
                "butonlar": [{"id": f"o:{no}:{rev}", "baslik": "Onayla"}, {"id": f"r:{no}:{rev}", "baslik": "Revize et"}]}
    if a == "cati":
        st = d["secenek_seti"]
        return {"no": 4, "metin": "Adım 4 / 6: çatıyı seçin. Kartlar yukarıda duruyor.",
                "butonlar": [{"id": f"s:{st['id']}:{x['kod']}", "baslik": f"Seç: {SC.gosterim(x)}"[:20]} for x in st["adaylar"][:3]]}
    if a == "ozellik":
        return {"no": 5, "metin": SA.FORM_BEKLIYOR, "form": "standart"}
    if a == "ozet":
        return {"no": 5, "metin": SA.OZET_BEKLIYOR, "butonlar": SA.ozet_dugmeleri(d)}
    if a == "teklif":
        return {"no": 6, "metin": "Adım 6 / 6: " + ("planınız kontrol ediliyor." if d["standart_adimi"].get("kontrolde") else "teklifiniz hazırlanıyor.")
                + " Sonucu bu sohbete yazacağım."}
    return None


def durakla(karar, k, katalog, on: str = ""):
    """Karar metninin sonuna bulunulan adım (yerinde): cümle, düğmeler ya da form. Dönen ek: form gidecekse {"form_gider": …}."""
    du = durak(k, katalog)
    if du is None:
        return {}
    karar.mesaj = "\n\n".join(x for x in (on.strip(), du["metin"]) if x)
    karar.butonlar = du.get("butonlar")
    return {"form_gider": du["form"]} if du.get("form") else {}


def _bitir(k, katalog, on: str, gerekce: str) -> tuple:
    from beyin import karar as KR
    kr = KR.Karar(eylem="cevapla", gerekce=gerekce, mesaj=on)
    ek = durakla(kr, k, katalog, on)
    return KR._bitir(k, kr), ek


# ───────────────────────── "Revize et" ve "Değiştir" listesi ─────────────────────────
def _kimlik(d: dict, secim: str) -> str:
    no, rev = SA._plan(d)
    return f"g:{no}-r{rev:02d}:{secim}"


def liste_satirlari(k, katalog, ozette: bool) -> list[dict]:
    s = [("pencere", "Pencere ölçüsü", "Pencereyi listeden seçin"), ("ev", "Başka ev", "Kartlar yeniden gelir"),
         ("ozellik", "Özellikler", "Standartlar formu"), ("cizim", "Yeni çizim", "Fotoğraf ya da PDF gönderin"),
         ("not", "Lokman Bey'e not", "Listede olmayan istek")]
    if ozette and SA._cati_secenekleri(k, katalog):
        s.insert(1, ("cati", "Çatı", "Çatı kartları yeniden gelir"))
    return [{"id": _kimlik(k.d, a), "baslik": b, "aciklama": c} for a, b, c in s]


def _liste(k, metin: str, satirlar: list[dict], ad: str, gerekce: str, dugme: str = LISTE_DUGMESI) -> tuple:
    from beyin import karar as KR
    return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce=gerekce, mesaj=metin)), \
        {"liste": {"dugme": dugme, "bolumler": [{"baslik": ad, "satirlar": satirlar}]}}


def revize_listesi(k, katalog, ozette: bool) -> tuple:
    return _liste(k, LISTE_SORUSU, liste_satirlari(k, katalog, ozette), "Neyi değiştirelim?", "adım: neyi değiştirelim")


# ───────────────────────── pencere ─────────────────────────
def pencereler(ie: dict) -> list[dict]:
    """Planın pencereleri bayinin ayırt edebildiği gibi (oda, duvar, ölçü): [{"mahal", "oda", "olcu", "duvar", "sira"}], planın oda sırasıyla."""
    from beyin import karar as KR
    odalar = list(dict.fromkeys(a.get("mahal") for a in ie.get("acikliklar") or [] if a.get("tur") == "pencere" and a.get("mahal")))
    return [{"mahal": m, "oda": _bas_buyuk(_kucuk(KR._acik_ad(m))), **g} for m in odalar for g in KR._pencere_gruplari(ie, m)]


def _duvar(p: dict) -> str:
    from beyin import karar as KR
    return KR._DUVAR_ADI.get(p.get("duvar") or "", "")


def _pencere_basligi(p: dict) -> str:
    d = _duvar(p)
    for ad in (f"{p['oda']} · {d} duvar", f"{p['oda']} · {d}") if d else (p["oda"],):
        if len(ad) <= 24:
            return ad
    kisa = p["oda"].replace("yatak odası", "y. odası").replace("Ebeveyn", "Ebv.")
    return (f"{kisa} · {d}" if d else kisa)[:24]


def _pencere_listesi(k, katalog, bas: int = 0) -> tuple:
    ps = pencereler(k.d["son_is_emri"])
    if not ps:
        return _bitir(k, katalog, PENCERE_YOK, "adım: pencere yok")
    son = len(ps) if len(ps) - bas <= 10 else bas + 9
    satirlar = [{"id": _kimlik(k.d, f"w{i}"), "baslik": _pencere_basligi(p), "aciklama": p["olcu"] + (f" · {len(p['sira'])} pencere" if len(p["sira"]) > 1 else "")}
                for i, p in enumerate(ps[bas:son], bas)]
    if son < len(ps):
        satirlar.append({"id": _kimlik(k.d, f"s{son}"), "baslik": "Öteki pencereler", "aciklama": f"{len(ps) - son} pencere daha"})
    return _liste(k, PENCERE_SORUSU, satirlar, "Pencereler", "adım: hangi pencere", "Pencereleri aç")


def _yeni_olculu(ie: dict, p: dict, olcu: str) -> dict | None:
    """Seçilen pencere yeni ölçüyle; Motor kuramıyorsa (pencere panoya sığmıyor) None."""
    from beyin import etiket_komut as EK, varyant
    try:
        yeni = varyant.pencere_degistir(ie, p["mahal"], None, olcu, sira=p["sira"])
        oda = [a for a in yeni["acikliklar"] if a["tur"] == "pencere" and a.get("mahal") == p["mahal"]]
        for i in p["sira"]:
            oda[i].pop("bolmeler", None)
        yeni["varsayimlar"] = list(ie.get("varsayimlar") or [])
        EK._motor_m2(yeni)
        return yeni
    except Exception:
        return None


def _en_yuk(o: str) -> tuple[int, int]:
    en, yuk = o.split("x")
    return int(en), int(yuk)


def olcu_onerileri(ie: dict, p: dict) -> list[str]:
    """Düğmedeki iki ölçü: bu pencereye sığan standart ölçülerden sıradaki iki büyük; yoksa en yakın küçükler."""
    from beyin.plan_sema import PENCERE_OLCULERI
    try:
        alan = lambda o: _en_yuk(o)[0] * _en_yuk(o)[1]
        simdi = alan(p["olcu"])
    except ValueError:
        return []
    dar = lambda o: _en_yuk(o)[1] >= 2 * _en_yuk(o)[0]             # boydan pencere (80x180): yalnız bugünkü pencere de uzunsa önerilir
    uzun = 2 * _en_yuk(p["olcu"])[1] >= 3 * _en_yuk(p["olcu"])[0]
    sira = sorted((o for o in PENCERE_OLCULERI if o != p["olcu"] and (uzun or not dar(o))),
                  key=lambda o: (alan(o) <= simdi, abs(alan(o) - simdi), ONCELIK_OLCU.index(o) if o in ONCELIK_OLCU else 9))
    out = []
    for o in sira:
        if _yeni_olculu(ie, p, o) is not None:
            out.append(o)
        if len(out) == 2:
            break
    return out


def _secilen_pencere(k, i: int) -> dict | None:
    ps = pencereler(k.d["son_is_emri"])
    return ps[i] if 0 <= i < len(ps) else None


def _olcu_sorusu(k, katalog, i: int, on: str = "") -> tuple:
    from beyin import karar as KR
    p = _secilen_pencere(k, i)
    if p is None:
        return _pencere_listesi(k, katalog)
    b = [{"id": _kimlik(k.d, f"w{i}-{o}"), "baslik": o} for o in olcu_onerileri(k.d["son_is_emri"], p)]
    yer = ", ".join(x for x in (_duvar(p), p["olcu"]) if x)
    return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="adım: pencere ölçüsü",
                                 mesaj=f"{on} {p['oda']} penceresi ({yer}) hangi ölçü olsun?".strip(),
                                 butonlar=[*b, {"id": _kimlik(k.d, f"w{i}-baska"), "baslik": "Başka ölçü"}])), {}


def olcu_oku(metin: str | None) -> str | None:
    """"140x120", "1,40 x 1,20", "140 × 120 olsun" → "140x120"; pencere ölçüsü aralığında değilse None."""
    from beyin import karar as KR
    m = _OLCU.findall(metin or "")
    if len(m) != 1:
        return None
    sayi = [float(x.replace(",", ".")) for x in m[0]]
    en, yuk = (round(x * 100) if x < 10 else round(x) for x in sayi)
    o = f"{en}x{yuk}"
    return o if KR._pencere_olcusu_mu(o) else None


def _hak_doldu(k, katalog, istek: str) -> tuple | None:
    from beyin.konusma import MAX_REVIZYON
    if int((k.d.get("son_is_emri") or {}).get("revizyon") or 1) <= MAX_REVIZYON:
        return None
    not_yaz(k, istek)
    return _bitir(k, katalog, HAK_DOLDU.format(n=MAX_REVIZYON), "adım: değişiklik hakkı doldu")


def _ciz(k, fn) -> tuple:
    """Aynı planın yeni revizyonu: konuşma plan kurulamazsa eski hâline döner."""
    d0 = copy.deepcopy(k.d)
    k.rev0 = int(k.d.get("revizyon") or 0)
    k.yapilamayan = list(getattr(k, "yapilamayan", None) or [])
    sonuc = fn()
    kr = sonuc[0]
    if kr.eylem != "is_emri":
        k.d = d0
    return sonuc


def _pencere_ciz(k, katalog, bayi, i: int, olcu: str) -> tuple:
    from beyin import gorsel_okuma as GO, karar as KR
    p, son = _secilen_pencere(k, i), k.d["son_is_emri"]
    if p is None:
        return _pencere_listesi(k, katalog)
    if olcu == p["olcu"]:
        return _bitir(k, katalog, f"Bu pencere zaten {olcu}.", "adım: pencere aynı")
    yeni = _yeni_olculu(son, p, olcu)
    if yeni is None:
        return _olcu_sorusu(k, katalog, i, SIGMIYOR.format(olcu=olcu))
    yer = f"{_kucuk(p['oda'])} penceresi" + (f" ({_duvar(p)})" if _duvar(p) else "")
    if (dolu := _hak_doldu(k, katalog, f"{yer} {olcu}")) is not None:
        return dolu
    kaynak = _kaynak(son)
    ts = copy.deepcopy(k.d.get("plan_taslagi") or k.d.get("taslak") or {})
    yol = katalog.sablon_yolu(kaynak) if kaynak != GO.KAYNAK else None

    def sablondan():
        ts["pencereler"] = [*(ts.get("pencereler") or []), {"mahal": p["mahal"], "olcu": olcu, "adet": None, "duvar": p.get("duvar"), "islem": "degistir",
                                                             "islem_kaynak": "bayi cevabı", "pencere_sira": list(p["sira"])}]
        k.d["taslak"] = ts
        return KR._is_emri_uret(k, bayi, katalog, json.loads(yol.read_text(encoding="utf-8")), kaynak, ts)

    def plandan():                                                 # çizimden ya da dış ölçüden kurulan plan: son İş Emri'nin üstüne
        co = k.d.get("cizim_okuma") or {}
        if kaynak == GO.KAYNAK and co.get("durum") == "cizildi":   # okuma yeniden kurulursa değişiklik kaybolmaz (`etiket_komut.tekrar_uygula`)
            co["etiket_islemleri"] = [*(co.get("etiket_islemleri") or []),
                                      *({"tur": "pencere", "mahal": p["mahal"], "sira": s, "eski": p["olcu"], "olcu": olcu} for s in p["sira"])]
        bos = {**ts, "varyantlar": [], "pencereler": []}
        bos.pop("yarim_pano", None)
        kr = KR._is_emri_uret(k, bayi, katalog, yeni, kaynak, bos)
        if kr.eylem == "is_emri":                                  # not Motor'un okuduğu pencereden: plan metni ve PDF başlığı aynı
            t = kr.is_emri["talep"]
            t["metin"] = f"{t['metin'].split(' · Değişiklik: ')[0]} · Değişiklik: {yer} {olcu}"
            kr.mesaj = _PLAN_HAZIR.sub("", kr.mesaj) + f" Değişiklik: {yer} {olcu}. Ön onay planınız hazır."
        return kr
    k.not_dus("gelen", f"liste: {yer} {olcu}", {"niyet": "buton", "guven": "yuksek"})
    kr, ek = _ciz(k, lambda: ((sablondan if yol is not None else plandan)(), {}))
    if kr.eylem == "is_emri":
        return kr, ek
    not_yaz(k, f"{yer} {olcu}")
    return _bitir(k, katalog, KR.YAPAMIYORUM, "adım: pencere çizilemedi")


# ───────────────────────── başka ev, özellikler, çizim, not ─────────────────────────
def _secimi_tasi(k, secim: tuple | None) -> None:
    """Özellikler bir kez sorulur: bilinen seçim yeni evin taslağına geçer."""
    if secim is not None:
        k.d["taslak"] = SA._secimi_yaz(k.d.get("taslak"), *secim)


def _baska_ev(k, katalog) -> tuple:
    """Son ev kartları yeniden; hiç kart görmeyen bayiye (kodla, albümle ya da çizimle gelen) aynı oda sayısının yakın m²'li evleri."""
    from beyin import karar as KR
    secim, eski = SA.bilinen_secim(k.d), copy.deepcopy(k.d)
    setler = [*(k.d.get("eski_setler") or []), k.d.get("secenek_seti") or {}]
    son = next((s for s in reversed(setler) if s.get("tur") == "alan" and len(s.get("adaylar") or []) >= 2
                and all(katalog.aday(a["kod"]) is not None and a.get("motor") != "genel" for a in s["adaylar"])), None)
    if son is None:
        kr = KR._baska_evler(k, katalog, "baska")
        if kr is None or kr.eylem != "secenek":
            k.d = eski
            return _bitir(k, katalog, kr.mesaj if kr is not None else "Başka ev için Talep formunu doldurun.", "adım: başka ev yok")
    else:
        ts = {a: v for a, v in (k.d.get("taslak") or {}).items() if a in ("musteri", "oda_programi", "ozel_istekler", "yapi_turu", "kat_sayisi")}
        no, rev = SA._plan(k.d)
        k.sifirla()
        k.d.update(eski_setler=(eski.get("eski_setler") or [])[-5:], asama="topluyor", taslak=ts)
        k.not_dus("kural", f"başka ev istendi: {no} r{rev:02d} \"Planlarım\"da duruyor")
        evler = [{**katalog.aday(a["kod"]), "sira": i, "puan": None, "hesap": ""} for i, a in enumerate(son["adaylar"], 1)]
        kr = KR._secenekler(k, katalog, ts, uygun=evler, ilk="Evler yeniden aşağıda.", gerekce_on="başka ev istendi: ")
    _secimi_tasi(k, secim)
    k.kaydet()
    return kr, {}


def _ozellik(k, katalog, iz: str) -> tuple:
    """Plan onay beklerken özellikler: Standartlar formu; cevabı aynı planın yeni revizyonudur (`_ozellik_cevabi`)."""
    from beyin import karar as KR
    no, rev = SA._plan(k.d)
    k.d["adim_formu"] = {"iz": iz, "no": no, "rev": rev}
    secim = SA.bilinen_secim(k.d)
    sd = SA.standart_disi(k.d["son_is_emri"], secim[0]) if secim else []
    return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="adım: özellikler formu", mesaj=SA.YENIDEN_METNI + (
        f" Önceki seçimlerinizi de yeniden seçin: {', '.join(sd)}." if sd else ""))), {"standart_iz": iz}


def _ozellik_cevabi(k, katalog, bayi, form: dict, cizim_plani) -> tuple:
    from beyin import karar as KR
    son = copy.deepcopy(k.d["son_is_emri"])
    bo, mus = TF.standart_ozellikleri(form)
    bo = {**SA.STANDART_BO, **bo}
    k.not_dus("gelen", "standart formu", {"niyet": "form", "guven": "yuksek"})
    d0 = copy.deepcopy(k.d)
    kr, ek = SA._yeniden_ciz(k, katalog, bayi, bo, mus, cizim_plani)
    if kr.eylem == "is_emri" and SA._oz(kr.is_emri) != SA._oz(son):
        k.d.pop("adim_formu", None)
        return kr, ek
    if kr.eylem != "is_emri" and kr.gerekce != KR.PLAN_DEGISMEDI:
        return kr, ek
    k.d = d0
    for a in ("taslak", "plan_taslagi"):
        if k.d.get(a):
            k.d[a] = SA._secimi_yaz(k.d[a], bo, mus)
    if (k.d.get("cizim_okuma") or {}).get("durum") == "cizildi":
        k.d["cizim_okuma"].update(standart=bo, standart_musteri={**(k.d["cizim_okuma"].get("standart_musteri") or {}), **mus})
    return _bitir(k, katalog, OZELLIK_AYNI, "adım: özellikler, plan aynı")


def not_yaz(k, metin: str) -> None:
    """Botun yapamadığı istek konuşmaya: son kontrolde Lokman'a gider (`onay_kapisi.plan_bilgisi`)."""
    metin = " ".join(str(metin or "").split())[:300]
    eski = list(k.d.get("yapilamayan") or [])
    if metin and metin not in [x.get("metin") for x in eski]:
        k.d["yapilamayan"] = eski + [{"metin": metin, "rev": SA._plan(k.d)[1]}]
    k.not_dus("kural", "Lokman'a not yazıldı")


def _sor(k, ne: str, metin: str, **ek) -> tuple:
    from beyin import karar as KR
    no, rev = SA._plan(k.d)
    k.d["adim_bekler"] = {"ne": ne, "no": no, "rev": rev, "zaman": int(time.time()), **ek}
    return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce=f"adım: {ne} bekleniyor", mesaj=metin)), {}


def bekleyen(d: dict | None) -> dict | None:
    """Bayinin yazısı beklenen soru ("not" | "olcu"); plan değiştiyse ya da süre geçtiyse None."""
    b = (d or {}).get("adim_bekler")
    return b if isinstance(b, dict) and (b.get("no"), b.get("rev")) == SA._plan(d) and time.time() - int(b.get("zaman") or 0) <= BEKLEME_SN else None


def yalniz_isaret(metin: str | None) -> bool:
    """Mesaj yalnız 👍 gibi bir işaret mi (harf ve rakam yok)?"""
    return bool((metin or "").strip()) and not re.search(r"[^\W_]", metin or "")


def llmsiz(gelen: dict, d: dict | None, settings: dict) -> dict | None:
    """Bu yazı okunmadan işlenir (LLM çağrılmaz): beklenen not ya da ölçü, yalnız işaret. Dönen: çıkarım kaydı."""
    if not acik(settings) or gelen.get("type") != "text" or gelen.get("reply_id"):
        return None
    if bekleyen(d) is None and not yalniz_isaret(gelen.get("text")):
        return None
    return {"talep": {"niyet": "diger", "guven": "yuksek", "ozet": "adımın cevabı"}, "meta": {"backend": "kural", "kural": "adım"}}


def ilk_temas(depo, gelen: dict, settings: dict) -> bool:
    """Kılavuz bu mesajda gider mi: akış açık, kılavuzun adresi ayarda, gönderen kayıtlı bayi, kılavuz ona hiç gitmedi. "Nasıl çalışır?" diyen
    bayi kılavuzu zaten cevabında alır."""
    import menu as MN
    import sablonlar as S
    import worker as W
    if not acik(settings) or not gelen.get("bayi") or gelen.get("role") == "muhendis" or gelen.get("reply_id") == S.BILGI_NASIL \
            or W.nasil_calisir_mesaji(gelen) or MN.coz(gelen, settings) == "nasil" or W.kilavuz_satiri(gelen, settings) is None:
        return False
    return not depo.baglanti_gitti(gelen["sender"], W.KILAVUZ_DUGMESI)


def _vazgecti(metin: str) -> bool:
    from beyin import karar as KR
    import worker as W
    return KR._iptal_sozu(metin) or bool(re.fullmatch(r"vazgec\w*|gerek yok|bosver\w*", W.sade_soz(metin)))      # "gerek yok mutfak penceresine" nottur


def _yazi(k, katalog, bayi, metin: str, b: dict) -> tuple:
    k.not_dus("gelen", metin, {"niyet": "diger", "guven": "yuksek"})
    k.d.pop("adim_bekler", None)
    if _vazgecti(metin):
        return _bitir(k, katalog, NOT_BIRAKILDI if b["ne"] == "not" else "", "adım: vazgeçildi")
    if b["ne"] == "not":
        not_yaz(k, metin)
        return _bitir(k, katalog, NOT_YAZILDI, "adım: not yazıldı")
    olcu = olcu_oku(metin)
    return _pencere_ciz(k, katalog, bayi, int(b["w"]), olcu) if olcu else _sor(k, "olcu", OLCU_OKUNMADI, w=b["w"])


def karar(gelen: dict, k, etk: dict | None, metin: str | None, katalog, bayi, cizim_plani) -> tuple | None:
    """Bu mesaj adımın düğmesi, listesi ya da beklenen yazısı mı: (Karar, ek); değilse None (`standart_adimi.karar` ve bugünkü yol)."""
    form = gelen.get("form") if isinstance(gelen.get("form"), dict) else None
    b = bekleyen(k.d)
    if form is not None:
        k.d.pop("adim_bekler", None)
        f, m = k.d.get("adim_formu") or {}, TF.TOKEN.match(form.get("token") or "") if form.get("tur") == "standart" else None
        if m and m.group(2) == f.get("iz") and (f.get("no"), f.get("rev")) == SA._plan(k.d) and adim_no(k.d) == "plan":
            return _ozellik_cevabi(k, katalog, bayi, form, cizim_plani)
        return None
    if etk is None:
        if yalniz_isaret(metin) and durak(k, katalog) is not None and b is None:
            k.not_dus("gelen", "işaret", {"niyet": "diger", "guven": "yuksek"})
            return _bitir(k, katalog, "", "adım: işaret, onay sayılmadı")
        return _yazi(k, katalog, bayi, metin or "", b) if b is not None and (metin or "").strip() else None
    k.d.pop("adim_bekler", None)
    tur, secim = etk.get("tur"), str(etk.get("secim") or "")
    if not SA.prefabrik_mi(k.d) or tur not in ("revize", "degistir", "adim") or (tur == "adim" and (
            secim in ("cati", "standart") or (secim == "ozellik" and SA.aktif(k.d) is not None))):
        return None                                                # özetteki çatı ve özellikler: `standart_adimi.karar`
    k.not_dus("gelen", etk["not"], {"niyet": "buton", "guven": "yuksek"})
    if tur in ("revize", "degistir"):
        return revize_listesi(k, katalog, ozette=tur == "degistir")
    if secim == "pencere" or secim.startswith("s") and secim[1:].isdigit():
        return _pencere_listesi(k, katalog, int(secim[1:]) if secim != "pencere" else 0)
    if (m := re.fullmatch(r"w(\d+)(?:-(.+))?", secim)):
        i, olcu = int(m.group(1)), m.group(2)
        return _olcu_sorusu(k, katalog, i) if olcu is None else _sor(k, "olcu", BASKA_OLCU, w=i) if olcu == "baska" \
            else _pencere_ciz(k, katalog, bayi, i, olcu)
    if secim == "ev":
        return _baska_ev(k, katalog)
    if secim == "ozellik":
        import worker as W
        return _ozellik(k, katalog, W.satir_id(gelen["id"], 0)[4:16])
    if secim == "cizim":
        bilinen = SA.bilinen_secim(k.d)
        if bilinen is not None:                                    # özellikler bir kez sorulur: yeni çizim aynı seçimlerle çizilir
            k.d["cizim_on_secim"] = {"standart": bilinen[0], "standart_musteri": bilinen[1]}
        from beyin import karar as KR
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="adım: yeni çizim bekleniyor", mesaj=CIZIM_ISTE)), {}
    return _sor(k, "not", NOT_ISTE) if secim == "not" else None


# ───────────────────────── kararın metni: başlık, plan satırı, bulunulan adım ─────────────────────────
def cati_degisti(k, karar_, son0: dict, catida: bool) -> bool:
    """Onaydan sonraki çatı kartlarından başka çatı seçildi ve planda başka değişiklik yok: yeniden plan onayı istenmez, özet gelir."""
    from beyin import karar as KR
    ie = karar_.is_emri or {}
    return bool(catida and karar_.eylem == "is_emri" and SA.prefabrik_mi(k.d) and ie.get("is_emri_no") == son0.get("is_emri_no")
                and KR._cati_disi_ozu(ie) == KR._cati_disi_ozu(son0))


def cati_sonrasi(k, karar_, katalog, b: dict) -> dict:
    """Çatı seçildi (Adım 4). Özellikler bilinen seçimse planın görseli özetle gider; bilinmiyorsa görsel düğmesiz gider, ardından form."""
    metin = _ONAY_DUSTU.sub("", karar_.mesaj or "")
    if b["sunum"] == "ozet":
        karar_.mesaj, karar_.butonlar = b["metin"], SA.ozet_dugmeleri(k.d)
        return {"sunum": "ozet"}
    karar_.mesaj = plan_metni(metin, karar_.is_emri, katalog, son=False)
    return {"sunum": "form", "ardindan": True, "onaysiz": True}


def onay_eki(mesaj: str) -> str:
    """Onay cevabından yalnız bayinin başka sözüne verilen cevap ("… zaten 120x120"); "onayınız kaydedildi" yazılmaz, sonraki adım hemen gelir."""
    m = _ONAY_CEVABI.search(mesaj or "")
    return " ".join(x for x in ((mesaj or "")[:m.start()].strip(), (mesaj or "")[m.end():].strip()) if x) if m else (mesaj or "").strip()


def yaz(k, karar_, katalog, soz: str | None, hazir: bool, ozette: bool = False, niyet: str = "") -> dict:
    """Bugünkü kararın bayiye giden metnini akışın metnine çevirir (yerinde; konuşmanın kaydı da). Dönen: {"baslik": …, "form_gider": …}.
    `hazir`: metni bu akışın kendisi yazdı (liste, özet, adım cevabı); `ozette`: planla birlikte özet gidiyor;
    `niyet`: LLM'in okuduğu niyet."""
    eski = karar_.mesaj
    ek = _yaz(k, karar_, katalog, soz, hazir, ozette, niyet)
    if karar_.mesaj != eski:
        for n in reversed(k.d.get("gecmis") or []):                # konuşmanın kaydı bayinin okuduğu metindir (LLM bağlamı)
            if n.get("yon") == "giden":
                if n.get("metin") and eski.startswith(n["metin"]):
                    n["metin"] = karar_.mesaj
                break
        k.kaydet()
    return ek


def _yaz(k, karar_, katalog, soz: str | None, hazir: bool, ozette: bool, niyet: str) -> dict:
    from beyin import karar as KR
    g = karar_.gerekce or ""
    if karar_.eylem == "is_emri":
        if ozette or not SA.prefabrik_mi(k.d):
            return {}
        karar_.mesaj = plan_metni(karar_.mesaj, karar_.is_emri, katalog, (k.d.get("taslak") or {}).get("ozet") or "")
        return {"baslik": baslik(3)}
    if karar_.eylem == "secenek" and karar_.secenek_seti:
        a = adim_no(k.d)
        return {"baslik": baslik({"evler": 2, "cati": 4}[a])} if a in ("evler", "cati") else {}
    if g in ("onay soruldu", "teklif bekleniyor"):      # "tamam", "güzel": onay sayılmaz, adımın düğmesi ya da cümlesi gelir
        return durakla(karar_, k, katalog)
    if hazir:
        return {}
    if g == "standart formu: plan öncesi kaydedildi" and adim_no(k.d) == "okuma":      # form okumadan sonra geldi: sıradaki iş okumanın cevabı
        return durakla(karar_, k, katalog, "Seçimlerinizi kaydettim.")
    if g in OKUNAMADI or (niyet == "revizyon" and g == "soru: Lokman'a iletildi"):        # "girişi ferahlatsak mı": soru değil, istek
        k.patrona_soru = None                                      # ayrı haber yok: not son kontrolde Lokman'a gider
        uzun = len(re.findall(r"[^\W\d_]{2,}", soz or "")) >= 3
        if uzun and adim_no(k.d) in ("plan", "cati", "ozellik", "ozet"):
            not_yaz(k, soz)
            return durakla(karar_, k, katalog, KR.YAPAMIYORUM)
        return durakla(karar_, k, katalog, ANLAMADIM)
    if g == "selam":
        du = durak(k, katalog)
        if du is not None and du["no"] > 1:
            return durakla(karar_, k, katalog, "Merhaba.")
        karar_.mesaj = ILK_GOVDE
        return {"baslik": baslik(1)}
    if (m := _PLAN_DURUYOR.search(karar_.mesaj or "")) and adim_no(k.d) == "plan":
        once, sonra = karar_.mesaj[:m.start()].strip(), karar_.mesaj[m.end():].strip()
        zaten = f"Plan değişmedi{m.group(1)}." if m.group(1) else ""
        return durakla(karar_, k, katalog, " ".join(x for x in (once, zaten, sonra) if x))
    if karar_.eylem == "sor" and karar_.soru_alani in ("oda_programi", "dis_olcu", "model_veya_olcu"):
        return {"baslik": baslik(1)}
    if karar_.eylem == "cevapla" and not _ONAY_CEVABI.search(karar_.mesaj or "") and adim_no(k.d) in ("evler", "okuma", "plan", "cati", "ozellik", "ozet", "teklif") and len(karar_.mesaj or "") < 800 \
            and all(str(b.get("id") or "").startswith(("o:", "r:")) for b in karar_.butonlar or []):
        return durakla(karar_, k, katalog, _DURUYOR.sub("", karar_.mesaj or ""))          # her cevap bulunulan adımla biter
    return {}


# ───────────────────────── çizimin okuması (Adım 2) ─────────────────────────
OKUMA_BASI = baslik(2, "Okuma doğru mu?")


def okuma_metni(okuma: dict, den: dict, bas: str = "") -> tuple[str, str | None]:
    """[Doğru] [Düzelt] mesajı: dört satır özet (ölçü, pencere, giriş, veranda) ve okumanın varsaydıkları (K21: hiçbiri düşmez). Dönen
    (gövde, önden giden ek metin ya da None)."""
    import worker as W
    from beyin import gorsel_okuma as GO
    kan, program = den.get("kanonik") or {}, W._oda_programi(okuma)
    s = [f"Gövde: {GO._m(kan['W'])} × {GO._m(kan['H'])} m" + (f", {program}" if program else "")] if kan.get("W") else []
    if (n := sum(int(p.get("adet") or 1) for p in kan.get("pencereler") or [])):
        s.append(f"Pencere: {n} adet")
    giris = next((x for x in kan.get("kapilar") or [] if x.get("dis") and x.get("cephe")), None)
    if giris:
        s.append(f"Giriş: {GO.CEPHE_ADI[giris['cephe']]}" + (", içeride" if giris.get("nis") else ""))
    yerler = list(dict.fromkeys(GO.CEPHE_ADI[v["cephe"]] for v in kan.get("verandalar") or []))
    if yerler:
        s.append("Veranda: " + (", ".join(yerler[:-1]) + " ve " + yerler[-1] if len(yerler) > 1 else yerler[0]))
    varsayim = GO._ozet(okuma, den)[1]
    govde = "\n".join([OKUMA_BASI, *([bas.strip()] if bas.strip() else []), *s])
    if not varsayim:
        return govde, None
    notlar = "Varsaydıklarım:\n" + "\n".join(f"• {x}" for x in varsayim)
    return (f"{govde}\n\n{notlar}", None) if len(govde) + len(notlar) + 2 <= GO.MESAJ_SINIRI else (govde, notlar[:GO.METIN_SINIRI])
