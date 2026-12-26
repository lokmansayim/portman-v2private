"""İE-50 (D-277) · Plan onayından sonraki adım: Standart özellikler formu → özet → teklif isteği (LLM yok; tek kat prefabrik).

Lokman, 25 Aralık 2026 07:17:41 UTC kartı "Çatı seçiminden sonra, fiyattan önce"; 07:17:43 "tamam bu akışı oluştur".
Bayi planı (çatı seçenekli evde çatıyı, M-08) onaylayınca `karar.PLAN_ONAYI` bugünkü gibi kaydedilir; bu modül ondan sonra başlar:
  1. `baslat`: Standartlar formu gider. Bayi seçimini daha önce yaptıysa (prefabrik talep formu, çizimin standart formu D-148, bu projede
     cevaplanmış form) form yeniden gitmez, özet gider.
  2. Form cevabı ya da "standart kalsın": seçimler İş Emri'ne işlenir (`beyin/form_ozellik`, Motor aynı yoldan çizer). İş Emri değişirse
     aynı plan yeni revizyon olur; değişmezse plan aynı kalır. İkisinde de özet gider: [Teklif iste] [Değiştir].
  3. "Teklif iste": özetteki revizyonun onayıdır (yeniden çizildiyse `PLAN_ONAYI` o revizyona yazılır); Patron'a "teklif istiyor".
     "Değiştir": Plan (bugünkü "Neyi değiştirelim?"), Çatı (bugünkü çatı seti), Özellikler (form yeniden).
Durum konuşmada `standart_adimi` = {no, rev, iz, durum: form | ozet | teklif, bo, mus}; plan değişince (`rev` ayrılır) adım uyur, yeni plan
onaylanınca seçimler durduğu için doğrudan özet gider. Ayar `standart_adimi.acik` yalnız `baslat`'ı açar; kapalıyken durum hiç yazılmaz ve
davranış bugünküyle aynıdır. Kurallar bayinin kendi sözünü okur (K18); "tamam", "ok teşekkürler" teklif isteği sayılmaz (Ö-11).
"""
from __future__ import annotations

import copy
import json
import re

import talep_formu as TF

TEKLIF_ISTENDI = "teklif istendi"                                    # zaten onaylı revizyonda "Teklif iste" (yeni onay kaydı yok)
FORM_METNI = ("Fiyattan önce özellikleri kontrol edin. Standartlar formda seçili:\n\nDış duvar: 100 mm\nİç duvar: 60 mm\n"
              "Çatı: trapez sac, antrasit\nPano yüksekliği: 2,50 m\nTavan: asma\nPencere: beyaz\n\n"
              "Değişiklik varsa formda seçin. Yoksa \"standart kalsın\" yazın.")     # `TF.STANDART` ile aynı (test denetler)
YENIDEN_METNI = "Özellikleri formda seçin. Form standartlarla açılır."
FORMDA_METNI = "Bu seçim Standart özellikler formunda. Formu açın, seçin ve gönderin."
KALSIN_SORUSU = "Özellikler standart kalsın mı? Değişiklik varsa formu açın."
OZET_SONU = "Özet doğruysa \"Teklif iste\" düğmesine basın."
TEKLIF_HAZIRLANIR = "PortatifEv fiyatı hazırlar ve size gönderir."
KONTROLDE = "Planınız PortatifEv'de kontrol ediliyor. Sonucu bu sohbete yazacağız."
DUGMEYE_BASIN = "Teklif için \"Teklif iste\" düğmesine basın. Değişiklik varsa \"Değiştir\" düğmesine basın."
NEYI_SORUSU = "Neyi değiştirelim?"
DIS_160 = "Dış duvar 160 mm çizimde gösterilmez; çizim 100 mm duvarla hazırlanır."
CATI_TIPI = {"besik": "beşik", "besik_cumba": "beşik + cumba", "kirma": "kırma", "tek_egim": "tek eğimli"}
STANDART_BO = {anahtar: izinli[TF.STANDART[ad]] for ad, (izinli, anahtar) in TF.OZELLIKLER.items()}


# ───────────────────────── durum ─────────────────────────
def acik(settings: dict) -> bool:
    return (settings.get("standart_adimi") or {}).get("acik") is True


def _plan(d: dict | None) -> tuple[str, int]:
    ie = (d or {}).get("son_is_emri") or {}
    return str(ie.get("is_emri_no") or ""), int(ie.get("revizyon") or 1)


def prefabrik_mi(d: dict | None) -> bool:
    ie = (d or {}).get("son_is_emri") or {}
    return bool(ie) and (ie.get("yapi") or {}).get("sistem", "prefabrik") == "prefabrik"


def aktif(d: dict | None) -> dict | None:
    """Adım açık planda sürüyor mu? Plan değiştiyse (yeni revizyon onay bekliyor) ya da onaydan sonraki çatı seti açıksa None."""
    st = (d or {}).get("standart_adimi")
    if not isinstance(st, dict) or (st.get("no"), st.get("rev")) != _plan(d) or d.get("cati_adimi"):
        return None
    return st if d.get("asama") in ("onaylandi", "onay_bekliyor", "revizyon") else None


def musteri_yaz(d: dict, ad: str) -> str | None:
    """İE-53'ün kişi kartı bu adımda gelirse müşterinin adı bu planındır: özete ve planın sonraki sürümüne yazılır. Dönen: form | ozet;
    adım kapalıysa ya da teklif istendiyse None (bugünkü yol)."""
    st = aktif(d)
    if st is None or st.get("durum") not in ("form", "ozet"):
        return None
    st["mus"] = {**(st.get("mus") or {}), "ad": ad}
    for a in ("taslak", "plan_taslagi"):
        if d.get(a):
            d[a]["musteri"] = {**(d[a].get("musteri") or {}), "ad": ad}
    co = d.get("cizim_okuma") or {}
    if co.get("durum") == "cizildi":
        co["standart_musteri"] = {**(co.get("standart_musteri") or {}), "ad": ad}
    return st["durum"]


def etiket(d: dict) -> str:
    no, rev = _plan(d)
    return f"{no} r{rev:02d}"


def ozet_dugmeleri(d: dict) -> list[dict]:
    no, rev = _plan(d)
    return [{"id": f"t:{no}:{rev}", "baslik": "Teklif iste"}, {"id": f"d:{no}:{rev}", "baslik": "Değiştir"}]


def _adim_dugmesi(d: dict, adim: str, baslik: str) -> dict:
    no, rev = _plan(d)
    return {"id": f"g:{no}-r{rev:02d}:{adim}", "baslik": baslik}


def durum_cevabi(d: dict) -> str:
    """Fiyat, süre ya da teklif sorusunun cevabı bu adımda (`karar._plan_durumu_cevabi`); adım açık değilse boş."""
    st = aktif(d)
    if st and st.get("durum") == "form":
        return (f"Planınız ({etiket(d)}) onaylandı. Önce özellikleri seçin: formu açın ya da \"standart kalsın\" yazın. "
                "Fiyat ve teslim süresi teklifte yazar.")
    if st and st.get("durum") == "ozet":
        return f"Özetiniz ({etiket(d)}) hazır. {OZET_SONU} Fiyat ve teslim süresi teklifte yazar."
    if st and st.get("kontrolde"):
        return f"Teklif isteğiniz kayıtlı ({etiket(d)}). {KONTROLDE} Fiyat ve teslim süresi teklifte yazar."
    return ""


# ───────────────────────── bayinin kısa sözleri (K18: mesajın kendisi) ─────────────────────────
_NEZAKET = {"hocam", "hoca", "abi", "abim", "abla", "usta", "bey", "hanim", "efendim", "lutfen", "ltf", "tamam", "tamamdir", "tmm", "ok",
            "okey", "olur", "evet", "peki", "tesekkurler", "tesekkur", "ederim", "ederiz", "sagolun", "sagol", "o", "zaman", "de", "da", "biz",
            "bize", "bizim", "icin", "bu", "sekilde", "simdilik"}
_STANDART = re.compile(r"standart(?:lar|lari|larin|i|ta|larla)?$|standard\w*$")
_KALSIN = {"kalsin", "kalabilir", "olsun", "olabilir", "aynen", "ayni", "hepsi", "tumu", "tum", "ozellikler", "ozellikleri", "ozellik", "devam",
           "edelim", "edin", "uygun", "yeterli", "iyi", "istiyorum", "istiyoruz", "ile", "haliyle", "haliyla", "gibi"}
_AYNEN = re.compile(r"\b(?:aynen|boyle|ayni|oldugu gibi)\b.*\b(?:kalsin|kalabilir|olsun|devam)\b"
                    r"|\bdegisiklik(?:ler)? (?:yok|istemiyorum|istemiyoruz|olmayacak|yapmayalim)\b|^degisiklik yok$")
_AYNEN_SOZ = {"aynen", "boyle", "ayni", "oldugu", "gibi", "kalsin", "kalabilir", "olsun", "devam", "edelim", "edin", "degisiklik",
              "degisiklikler", "yok", "istemiyorum", "istemiyoruz", "olmayacak", "yapmayalim", "ozellikler", "hepsi", "bir", "herhangi"}
_TEKLIF = re.compile(r"teklif(?:i|imi|imizi|inizi|iniz)?$")
_TEKLIF_ISTEK = {"iste", "istiyorum", "istiyoruz", "isterim", "isteriz", "gonder", "gonderin", "gonderir", "gonderirmisiniz", "hazirla", "hazirlayin",
                 "hazirlar", "alabilir", "alayim", "alalim", "bekliyorum", "bekliyoruz", "verin", "verir", "rica", "atin", "atar", "yollayin",
                 "yollar", "cikarin", "cikar", "lazim"}
_TEKLIF_YAN = {"misiniz", "misin", "miyim", "miyiz", "mi", "fiyat", "fiyati", "ozet", "dogru", "hemen", "bir", "simdi", "artik", "plan", "plana"}
_OZELLIK = re.compile(r"\bsandvi[cç]\w*|\bshingle\w*|\bkiremit\w*|\btrapez\w*|\btek kat panel\w*|\bters tavan\w*|\basma tavan\w*|\balcipan\w*"
                      r"|\b(?:ic|dis)(?:ler|lar| duvar\w*)?(?: \w+)? (?:60|80|100|120|160)\b|\bpano yuksekli\w+|\b(?:2 80|280|3 00|300) (?:cm|m|metre|yukseklik|pano)\b"
                      r"|\b(?:cati|pencere)\w* (?:rengi|antrasit|kirmizi|beyaz)\w*|\bcift kat (?:mineral )?yun\w*|\byali baski\w*")


def _sozler(metin: str | None) -> list[str]:
    from beyin import karar as KR
    return KR._sade_sozler(metin)


def standart_sozu(metin: str | None) -> bool:
    """Mesaj yalnız "standart kalsın", "standartlar aynen", "hepsi standart olsun" mu? Olumsuz söz ("standart olmasın") değildir."""
    ws = _sozler(metin)
    return 0 < len(ws) <= 8 and any(_STANDART.match(w) for w in ws) and all(_STANDART.match(w) or w in _KALSIN or w in _NEZAKET for w in ws)


def aynen_sozu(metin: str | None) -> bool:
    """"aynen kalsın", "böyle kalsın", "değişiklik yok": form beklerken standart demektir; özette plan ve seçimler aynı demektir."""
    ws = _sozler(metin)
    return 0 < len(ws) <= 8 and bool(_AYNEN.search(" ".join(ws))) and all(w in _AYNEN_SOZ or w in _NEZAKET for w in ws)


def teklif_sozu(metin: str | None) -> bool:
    """"teklif istiyorum", "teklifi gönderin", "teklif alabilir miyim": açık teklif isteği. "teklif ne zaman gelir" soru, istek değil."""
    ws = _sozler(metin)
    return 0 < len(ws) <= 9 and any(_TEKLIF.match(w) for w in ws) and any(w in _TEKLIF_ISTEK for w in ws) \
        and all(_TEKLIF.match(w) or w in _TEKLIF_ISTEK or w in _TEKLIF_YAN or w in _NEZAKET for w in ws)


def zayif_soz(metin: str | None) -> bool:
    """Yalnız kabul, nezaket ya da beğeni ("tamam", "ok teşekkürler", "evet", "çok güzel"): teklif isteği ve seçim sayılmaz, sorulur.
    Yalnız teşekkür ("teşekkürler") buraya girmez; ona bugünkü nezaket cevabı planın durumunu söyler."""
    from beyin import karar as KR
    ws = _sozler(metin)
    kabul = KR._ZAYIF_ONAY_SOZU | {"evet", "dogru", "kalsin", "aynen"}
    return 0 < len(ws) <= 8 and not KR._yalniz_tesekkur(metin) and all(w in kabul or w in KR._TESEKKUR_SOZU for w in ws) \
        and any(w in kabul for w in ws)


def ozellik_sozu(metin: str | None) -> bool:
    return bool(_OZELLIK.search(" ".join(_sozler(metin))))


# ───────────────────────── seçimler ve özet ─────────────────────────
def bilinen_secim(d: dict) -> tuple[dict, dict] | None:
    """Bayinin bu projede yaptığı özellik seçimi (bina_ozellikleri, müşteri); hiç seçmediyse None → form gider."""
    st = d.get("standart_adimi") or {}
    if st.get("bo"):
        return dict(st["bo"]), dict(st.get("mus") or {})
    co = d.get("cizim_okuma") or {}
    if co.get("durum") == "cizildi" and co.get("standart"):              # D-148: çizimle giden standart formu cevaplandı
        return dict(co["standart"]), dict(co.get("standart_musteri") or {})
    ts = d.get("plan_taslagi") or d.get("taslak") or {}
    bo = ts.get("bina_ozellikleri") or {}
    if ts.get("form") == "prefabrik" and all(a in bo for a in STANDART_BO):   # prefabrik talep formunun ikinci ekranı
        return {a: v for a, v in bo.items() if a in STANDART_BO or a == TF.EK_OZELLIK}, dict(ts.get("musteri") or {})
    return None


def standart_yazisi() -> str:
    """Prefabrik evin standart özellikleri tek cümlede ("neler dahil" sorusu); kaynak formun seçili gelen değerleri (`TF.STANDART`)."""
    return "Standart özellikler: " + ", ".join(("" if ad == "tavan" else f"{TF.OZELLIK_ADI[ad]} ") + izinli[TF.STANDART[ad]]
                                               for ad, (izinli, _) in TF.OZELLIKLER.items()) + "."


def standart_disi(ie: dict, bo: dict) -> list[str]:
    """Özetin "Standart dışı" satırı. Pano yüksekliği ve iç duvar çizilen plandan okunur (hazır plan 280 cm ya da 100 mm olabilir)."""
    yapi = ie.get("yapi") or {}
    h = float(yapi.get("duvar_yuksekligi_cm") or 250)
    ic = float((yapi.get("duvar_kalinligi_cm") or {}).get("ic") or 6) * 10
    gercek = {"yukseklik": f"{h:g} cm", "ic_duvar": f"{ic:g} mm"}
    out = []
    for ad, (izinli, anahtar) in TF.OZELLIKLER.items():
        deger = gercek.get(ad) or bo.get(anahtar)
        if deger and deger != izinli[TF.STANDART[ad]]:
            out.append(f"{TF.OZELLIK_ADI[ad]} {deger}")
    return out + [x for x in str(bo.get(TF.EK_OZELLIK) or "").split("; ") if x]


def _islenmeyen(ie: dict, bo: dict) -> list[str]:
    """Bayinin seçip planın taşımadığı ölçüler: bayiye açıkça yazılır (sessiz düşmez)."""
    yapi = ie.get("yapi") or {}
    out = []
    h, ic = float(yapi.get("duvar_yuksekligi_cm") or 250), float((yapi.get("duvar_kalinligi_cm") or {}).get("ic") or 6) * 10
    for anahtar, gercek, soz in (("Pano Yüksekliği", f"{h:g} cm", "pano yüksekliğiyle"), ("İç Duvar", f"{ic:g} mm", "iç duvarla")):
        if bo.get(anahtar) and bo[anahtar] != gercek:         # standart seçim: evin kendi ölçüsü "Standart dışı" satırında, nedeni burada
            out.append(f"Bu ev {gercek} {soz} çizilir" + ("." if bo[anahtar] == STANDART_BO[anahtar] else f"; formdaki {bo[anahtar]} işlenmedi."))
    if bo.get("Dış Duvar") == "160 mm":
        out.append(DIS_160)
    return out


def _ev_ve_cati(d: dict, katalog) -> tuple[str, str]:
    from beyin import gorsel_okuma as GO, karar as KR, secenek as SC
    ie = d.get("son_is_emri") or {}
    kaynak = str((ie.get("talep") or {}).get("kaynak") or "")
    a = katalog.aday(kaynak) if kaynak and kaynak != GO.KAYNAK else None
    cati = SC._kucuk(KR._cati_adi(a)) or CATI_TIPI.get(str((ie.get("cati") or {}).get("tip") or ""), "")
    ts = d.get("plan_taslagi") or d.get("taslak") or {}
    if a is not None:
        ev = katalog.aday(katalog.taban_kod(a["kod"])) or a
        p = [SC.gosterim(ev), SC.oda_adi(a.get("oda_programi"))]
        if a.get("katalog_m2") is not None and not ts.get("yarim_pano"):      # yarım pano uzatılan evde hazır planın m²'si geçmez
            p.append(f"{SC._m2_yazi(a['katalog_m2'])} m²")
        return ", ".join(x for x in p if x), cati
    if kaynak == GO.KAYNAK:
        ozet = str(ts.get("ozet") or "Çiziminizdeki plan").rstrip(".")
        return ozet[:1].lower() + ozet[1:], cati
    return ", ".join(x for x in (kaynak, SC.oda_adi(ts.get("oda_programi"))) if x), cati


def _plan_degisikligi(ie: dict) -> str:
    """Planda yapılan değişiklikler (pencere, yarım pano): talebin koddan metninden; özellikler ayrı satırda yazıldığı için çıkar."""
    metin = str((ie.get("talep") or {}).get("metin") or "")
    if not (ie.get("talep") or {}).get("metin_koddan") or "Değişiklik: " not in metin:
        return ""
    parca = metin.split("Değişiklik: ", 1)[1].split(" · ")[0]
    return ", ".join(x for x in parca.split(", ") if x and not x.startswith(("iç duvar ", "pano yüksekliği ", "bu hazır plan ")))


def ozet_metni(d: dict, katalog) -> str:
    from beyin import karar as KR
    st = d["standart_adimi"]
    ie, bo, mus = d.get("son_is_emri") or {}, st.get("bo") or {}, st.get("mus") or {}
    ev, cati = _ev_ve_cati(d, katalog)
    sd = standart_disi(ie, bo)
    satirlar = ["*Özet*", f"Ev: {ev}"] + ([f"Çatı: {cati}"] if cati else [])
    if _plan_degisikligi(ie):
        satirlar.append(f"Plan değişikliği: {_plan_degisikligi(ie)}")
    satirlar += [f"Standart dışı: {', '.join(sd)}", "Öteki özellikler standart."] if sd else ["Özellikler: standart"]
    ad, adres = mus.get("ad") or KR._musteri_adi(ie), mus.get("sevk_adresi") or (ie.get("kunye") or {}).get("sevk_adresi")
    satirlar += ([f"Müşteri: {ad}"] if ad else []) + ([f"Teslim yeri: {adres}"] if adres else [])       # formdan, karttan ya da planın kaydından
    return "\n".join(satirlar + _islenmeyen(ie, bo)) + f"\n\n{OZET_SONU}"


def teklif_bildirimi(d: dict, katalog, bayi_kodu: str) -> str:
    """Patron'a "teklif istiyor" bildirimi (sade: kod, revizyon, ev, çatı, standart dışı)."""
    ev, cati = _ev_ve_cati(d, katalog)
    sd = standart_disi(d.get("son_is_emri") or {}, (d.get("standart_adimi") or {}).get("bo") or {})
    ozellik = "Standart dışı: " + ", ".join(x.removeprefix("çatı kaplaması ") for x in sd) + "." if sd else "Özellikler standart."
    return (f"Portman: {bayi_kodu} kodlu bayi teklif istiyor ({etiket(d)}). Ev {ev.split(',')[0]}"
            + (f", çatı {cati.split(',')[0]}" if cati else "") + f". {ozellik} Teklif sizde.")


def onay_bildirimi(d: dict, bayi_kodu: str) -> str:
    return (f"Portman: {bayi_kodu} kodlu bayi {etiket(d)} prefabrik planını onayladı. Standart özellikleri seçiyor; "
            "teklif isteyince ayrıca bildirilir.")


# ───────────────────────── adımlar ─────────────────────────
def _cevap(k, metin: str, gerekce: str, butonlar: list[dict] | None = None):
    from beyin import karar as KR
    return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce=gerekce, mesaj=metin, butonlar=butonlar))


def baslat(k, katalog, iz: str) -> dict:
    """Plan onayı kaydedildi (`karar.PLAN_ONAYI`): durum yazılır. Dönen: {"sunum": "form"} ya da {"sunum": "ozet", "metin": …}, ilk onaysa
    `ilk: True` (Patron'a onay bildirimi)."""
    onceki = k.d.get("standart_adimi") or {}
    secim = bilinen_secim(k.d)
    no, rev = _plan(k.d)
    st = {"no": no, "rev": rev, "iz": onceki.get("iz") or iz, "durum": "ozet" if secim else "form"}
    if secim:
        st["bo"], st["mus"] = secim
    k.d["standart_adimi"] = st
    k.not_dus("kural", f"plan onaylandı ({no} r{rev:02d}): " + ("özet (özellikler seçilmiş)" if secim else "Standartlar formu") + " (D-277)")
    k.kaydet()
    ek = {"sunum": st["durum"], "ilk": not onceki}
    return {**ek, "metin": ozet_metni(k.d, katalog)} if secim else ek


def _oz(ie: dict) -> str:
    """Plan ve standart dışı seçimler (standart değer yazılı olsa da olmasa da aynı): eşitse yeni revizyon gerekmez."""
    from beyin import karar as KR
    c = copy.deepcopy(ie)
    bo = c.pop("bina_ozellikleri", None) or {}
    c["_secim"] = {a: v for a, v in bo.items() if v and STANDART_BO.get(a) != v}
    return KR._plan_ozu(c)


def _secimi_yaz(ts: dict, bo: dict, mus: dict) -> dict:
    """Taslağa seçim: sonraki revizyonlar da bu özelliklerle çizilir (`karar._is_emri_uret`, `form == "prefabrik"`)."""
    ts = copy.deepcopy(ts or {})
    eski = {a: v for a, v in (ts.get("bina_ozellikleri") or {}).items() if a not in STANDART_BO and a != TF.EK_OZELLIK}
    ts.update(form="prefabrik", bina_ozellikleri={**eski, **bo})
    if mus:
        ts["musteri"] = {**(ts.get("musteri") or {}), **mus}
    return ts


def _yeniden_ciz(k, katalog, bayi, bo: dict, mus: dict, cizim_plani):
    """Aynı plan yeni seçimlerle: evin şablonundan ve planı üreten taslaktan (bugünkü revizyon yolu). Çizimden kurulan ev `cizim_plani` ile
    (D-148'in yolu). Şablonu bulunmayan plan (ör. eski kayıt) son İş Emri'nin üstüne işlenir."""
    from beyin import gorsel_okuma as GO, karar as KR
    son = k.d["son_is_emri"]
    kaynak = str((son.get("talep") or {}).get("kaynak") or "")
    ts = _secimi_yaz(k.d.get("plan_taslagi") or k.d.get("taslak"), bo, mus)
    k.rev0 = int(k.d.get("revizyon") or 0)
    if kaynak == GO.KAYNAK and (k.d.get("cizim_okuma") or {}).get("durum") == "cizildi":
        k.d["cizim_okuma"].update(standart=bo, standart_musteri={**(k.d["cizim_okuma"].get("standart_musteri") or {}), **mus}, revizyon=True)
        return cizim_plani()
    yol = katalog.sablon_yolu(kaynak)
    if yol is not None:
        sablon = json.loads(yol.read_text(encoding="utf-8"))
    else:
        sablon, ts = copy.deepcopy(son), {**ts, "varyantlar": [], "pencereler": []}
        ts.pop("yarim_pano", None)
    k.d["taslak"] = ts
    return KR._is_emri_uret(k, bayi, katalog, sablon, kaynak, ts), {}


def secimi_isle(k, katalog, bayi, bo: dict, mus: dict, cizim_plani) -> tuple:
    """Form cevabı ya da "standart kalsın". Dönen (karar, ek): İş Emri değiştiyse yeni revizyon + özet, değişmediyse aynı planla özet."""
    from beyin import karar as KR
    if k.d.get("cati_adimi"):                                 # "Değiştir › Çatı" açıkken form geldi: çatı seti kapanır, çatı aynı kalır
        KR._cati_adimini_kapat(k, k.d.get("secenek_seti") or {}, "özellik seçimi geldi")
        k.d.pop("cati_onayi_dustu", None)
    st, son = k.d["standart_adimi"], copy.deepcopy(k.d["son_is_emri"])
    mus = {**(st.get("mus") or {}), **mus}                    # formda yazılmayan ad ve adres önceki seçimden ya da kişi kartından
    no, rev = _plan(k.d)
    onayli = k.d.get("onaylanan") == [no, rev]
    d1 = copy.deepcopy(k.d)
    karar, ek = _yeniden_ciz(k, katalog, bayi, bo, mus, cizim_plani)
    if karar.eylem == "is_emri" and _oz(karar.is_emri) != _oz(son):
        k.d["standart_adimi"] = {**st, "no": karar.is_emri["is_emri_no"], "rev": int(karar.is_emri["revizyon"]), "durum": "ozet", "bo": bo, "mus": mus}
        karar.mesaj = ozet_metni(k.d, katalog)
        karar.butonlar = ozet_dugmeleri(k.d)
        k.not_dus("kural", f"özellik seçimi plana işlendi: {etiket(k.d)} (D-277)")
        k.kaydet()
        return karar, {**ek, "sunum": "ozet"}
    if karar.eylem != "is_emri" and karar.gerekce != KR.PLAN_DEGISMEDI:
        return karar, ek                                      # çizilemedi (yönlendirme ya da okuma sorusu): kendi cevabı gider
    k.d = d1
    k.d["standart_adimi"] = {**st, "no": no, "rev": rev, "durum": "ozet", "bo": bo, "mus": mus}
    for a in ("taslak", "plan_taslagi"):
        if k.d.get(a):
            k.d[a] = _secimi_yaz(k.d[a], bo, mus)
    if (k.d.get("cizim_okuma") or {}).get("durum") == "cizildi":
        k.d["cizim_okuma"].update(standart=bo, standart_musteri=mus)
    k.d["asama"] = "onaylandi" if onayli else "onay_bekliyor"
    k.d["son_soru_alani"] = None
    return _cevap(k, ozet_metni(k.d, katalog), "standart formu: özet", ozet_dugmeleri(k.d)), {"sunum": "ozet"}


def _teklif_iste(k, katalog) -> tuple:
    from beyin import karar as KR
    st, e = k.d["standart_adimi"], etiket(k.d)
    if st["durum"] == "teklif":
        return _cevap(k, f"Teklif isteğiniz kayıtlı ({e}). " + (KONTROLDE if st.get("kontrolde") else TEKLIF_HAZIRLANIR), "teklif isteği zaten var"), {}
    no, rev = _plan(k.d)
    yeni_onay = k.d.get("onaylanan") != [no, rev]             # özet yeni revizyonla geldiyse bu düğme o revizyonun onayıdır
    st["durum"] = "teklif"
    k.d.update(asama="onaylandi", son_soru_alani=None, onaylanan=[no, rev])
    k.not_dus("kural", f"bayi teklif istedi: {e}" + ("; özetteki revizyon onaylandı" if yeni_onay else ""))
    if getattr(k, "onay_kapisi_acik", False):                 # sondaki onay kapısı: plan önce Lokman'a gider (kanal/onay_kapisi.py)
        st["kontrolde"] = True
    karar = _cevap(k, f"Teklif isteğinizi aldım ({e}). " + (KONTROLDE if st.get("kontrolde") else TEKLIF_HAZIRLANIR),
                   KR.PLAN_ONAYI if yeni_onay else TEKLIF_ISTENDI)
    karar.revizyon = rev
    return karar, {"teklif": True}


def _cati_secenekleri(k, katalog) -> list[dict]:
    kaynak = str(((k.d.get("son_is_emri") or {}).get("talep") or {}).get("kaynak") or "")
    a = katalog.aday(kaynak) if kaynak else None
    taban = katalog.aday(katalog.taban_kod(a["kod"])) if a else None
    uygun = [taban] + [v for v in (katalog.aday(x) for x in taban.get("varyantlar") or []) if v is not None] if taban else []
    return uygun if len(uygun) >= 2 else []


def _degistir(k, katalog) -> tuple:
    b = [_adim_dugmesi(k.d, "plan", "Plan")] + ([_adim_dugmesi(k.d, "cati", "Çatı")] if _cati_secenekleri(k, katalog) else []) \
        + [_adim_dugmesi(k.d, "ozellik", "Özellikler")]
    return _cevap(k, NEYI_SORUSU, "özet: neyi değiştirelim", b), {}


def _form_yeniden(k, metin: str = YENIDEN_METNI) -> tuple:
    st = k.d["standart_adimi"]
    sd = standart_disi(k.d["son_is_emri"], st["bo"]) if st.get("bo") else []
    return _cevap(k, metin + (f" Önceki seçimlerinizi de yeniden seçin: {', '.join(sd)}." if sd else ""), "standart formu yeniden"), {"sunum": "form"}


def _cati_yeniden(k, katalog) -> tuple:
    """Bugünkü çatı seti (M-08; `karar._cati_adimi` okur). Planın kendi çatısı seçilirse plan aynen kalır, başka çatı yeni revizyondur."""
    from beyin import karar as KR, secenek as SC
    uygun = _cati_secenekleri(k, katalog)
    no, rev = _plan(k.d)
    kaynak = str((k.d["son_is_emri"].get("talep") or {}).get("kaynak"))
    sunulan = [{**a, "sunum": {**(a.get("sunum") or {}), "cati_adi": a.get("cati_adi")}, "gorsel": a.get("cati_gorsel") or a.get("gorsel")}
               for a in uygun]
    eski = k.d.get("secenek_seti")
    if eski and eski.get("durum") == "secildi":
        k.d["eski_setler"] = ((k.d.get("eski_setler") or []) + [eski])[-5:]
    k.d.update(asama="onay_bekliyor", soru_sayisi=0, cati_adimi={"is_emri_no": no, "rev": rev, "kod": uygun[0]["kod"], "plan_kod": kaynak})
    k.not_dus("kural", f"özetten çatı değişikliği: {uygun[0]['kod']} çatı seti yeniden (D-277)")
    bas = f"Çatıyı yeniden seçin. Bu eve {len(uygun)} çatı uygulanır. Plan aynı kalır; yalnız çatı değişir."
    return KR._secenekler(k, katalog, k.d.get("taslak") or {}, uygun=SC.cati_seti(sunulan), tur="cati_varyanti", referans=sunulan[0], bas=bas,
                          gerekce_on="özetten çatı seti; "), {}


def karar(gelen: dict, k, talep, etk: dict | None, metin: str | None, katalog, bayi, cizim_plani) -> tuple | None:
    """Bu mesaj onaydan sonraki adıma mı ait? (karar, ek) ya da None: bugünkü yol. Plan değişikliği, yeni talep, iptal ve soru bugünkü
    yoldadır; sorunun cevabı adımı bilir (`durum_cevabi`)."""
    from beyin import karar as KR
    form = gelen.get("form") if isinstance(gelen.get("form"), dict) else None
    adim = k.d.get("standart_adimi")
    if not isinstance(adim, dict) or not prefabrik_mi(k.d):
        return None
    if form is not None:
        m = TF.TOKEN.match(form.get("token") or "") if form.get("tur") == "standart" else None
        if m is None or m.group(2) not in (adim.get("iz"), (k.d.get("cizim_okuma") or {}).get("standart_iz")) or adim.get("no") != _plan(k.d)[0]:
            return None                                        # başka form ya da başka projenin formu: bugünkü yol
        k.not_dus("gelen", "standart formu", {"niyet": "form", "guven": "yuksek"})
        bo, mus = TF.standart_ozellikleri(form)
        return secimi_isle(k, katalog, bayi, {**STANDART_BO, **bo}, mus, cizim_plani)
    st = aktif(k.d)
    if st is None:
        return None
    if etk is not None:
        k.not_dus("gelen", etk["not"], {"niyet": "buton", "guven": "yuksek"})
        tur, secim = etk.get("tur"), etk.get("secim")
        if tur == "teklif" or (tur == "onay" and st["durum"] != "form"):
            return _teklif_iste(k, katalog)
        if tur == "degistir":
            return _degistir(k, katalog)
        if tur == "adim" and secim == "standart":
            return secimi_isle(k, katalog, bayi, dict(STANDART_BO), {}, cizim_plani)
        if tur == "adim" and secim == "ozellik":
            return _form_yeniden(k)
        if tur == "adim" and secim == "cati" and _cati_secenekleri(k, katalog):
            return _cati_yeniden(k, katalog)
        if tur == "adim":                                     # plan: bugünkü "Neyi değiştirelim?" sorusu ve revizyon formu
            k.d["asama"] = "revizyon"
            return KR._bitir(k, KR.Karar(eylem="sor", soru_alani="revizyon_ne", gerekce="plan reddedildi",
                                         mesaj="Anladım. " + KR._neyi_degistirelim(k, katalog))), {}
        return None
    if not (metin or "").strip() or KR._iptal_sozu(metin):
        return None
    k_not = {"niyet": talep.niyet, "guven": talep.guven}
    degisiklik = bool(talep.pencereler or talep.varyantlar or talep.katalog_kodu)
    if standart_sozu(metin) or (st["durum"] == "form" and aynen_sozu(metin)):
        k.not_dus("gelen", talep.ozet, k_not)
        return secimi_isle(k, katalog, bayi, dict(STANDART_BO), {}, cizim_plani)
    if k.d.get("asama") == "revizyon":                        # "Neyi değiştirelim?" cevap bekliyor: mesaj değişikliktir (bugünkü yol)
        return _teklif_iste(k, katalog) if teklif_sozu(metin) and st["durum"] != "form" else None
    if st["durum"] == "teklif":
        if teklif_sozu(metin):
            return _teklif_iste(k, katalog)
        if zayif_soz(metin) or (talep.niyet == "onay" and not degisiklik):
            k.not_dus("gelen", talep.ozet, k_not)
            return _cevap(k, KR._plan_durumu_cevabi(k), "teklif bekleniyor"), {}
    zayif = zayif_soz(metin) or aynen_sozu(metin)
    if st["durum"] == "form" and (zayif or teklif_sozu(metin) or (talep.niyet == "onay" and not degisiklik)):
        k.not_dus("gelen", talep.ozet, k_not)
        return _cevap(k, KALSIN_SORUSU, "standart formu: kalsın mı", [_adim_dugmesi(k.d, "standart", "Standart kalsın"),
                                                                       _adim_dugmesi(k.d, "ozellik", "Formu aç")]), {}
    if st["durum"] == "ozet" and zayif:
        k.not_dus("gelen", talep.ozet, k_not)
        return _cevap(k, DUGMEYE_BASIN, "özet: teklif düğmesi", ozet_dugmeleri(k.d)), {}
    if st["durum"] == "ozet" and (teklif_sozu(metin) or (talep.niyet == "onay" and not degisiklik)):
        k.not_dus("gelen", talep.ozet, k_not)
        return _teklif_iste(k, katalog)
    if ozellik_sozu(metin) and not degisiklik and talep.niyet not in ("soru", "selam") and talep.alan_m2 is None and not talep.oda_programi:
        k.not_dus("gelen", talep.ozet, k_not)
        return _form_yeniden(k, FORMDA_METNI)
    if talep.niyet == "red":                                  # "hayır", "yanlış": onaylı plan iptal sayılmaz, neyin değişeceği sorulur
        k.not_dus("gelen", talep.ozet, k_not)
        return _degistir(k, katalog)
    return None
