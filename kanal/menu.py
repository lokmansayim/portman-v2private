"""İE-53 · Sohbet açılışı, kısa menü ("/evler") ve "Planlarım".

Meta açılış sorusunu ve "/" komutunu düz yazı olarak gönderir (`text.body`); metinleri `menu.json`'dadır, numaraya `vps/menu_kur.py` yazar.
Bayi aynı işi kendi sözüyle de ister ("planlarım", "yetkiliyle görüşmek istiyorum"). `coz` yalnız bütünüyle tanıdığı mesajı alır (K18): başka söz
taşıyan mesaj ("/form 2+1 70 m²" dahil) bugünkü yoldan gider. LLM çağrılmaz; açık talep ve bekleyen soru değişmez. Tek istisna: "yeni ev planı
istiyorum" planı çizilmemiş taslağı kapatır (bugünkü yolda da öyle).

Ayar `menu.acik` (kapalı başlar): kapalıyken bu mesajlar bugünkü yoldan gider. Kayıtsız gönderen ve mühendis bu yola girmez."""
from __future__ import annotations

import json
import re
from pathlib import Path

import album
import ayarlar as AY
import worker as W

AYAR = json.loads((Path(__file__).resolve().parent / "menu.json").read_text(encoding="utf-8"))
KOMUTLAR = tuple(k["command_name"] for k in AYAR["commands"])
PLAN_KIMLIGI = re.compile(r"^p:([^:\s]{1,80}):([0-9]{1,3})$")      # "Planlarım" listesinin satırı: p:<İş Emri no>:<rev>
MENU_KIMLIGI = re.compile(r"^m:([a-z]{1,20})$")                       # komut listesinin satırı: m:<komut>
PLAN_EN_COK = 10                                                          # Meta: listede en çok 10 satır
_ISTEK = r"(?: (?:goster|gosterin|gosterir misin|gosterir misiniz|gormek istiyorum|gorebilir miyim|gorebilir miyiz|goreyim))?"
_KIMLE = (r"(?:(?:bir |bi )?(?:yetkili|insan|temsilci|musteri temsilcisi|muhendis|canli destek)(?:yle|la|le)?(?: (?:biriyle|birisiyle|biri ile|kisiyle|ile))?|"
          r"biriyle|birisiyle|sizinle|lokman bey(?: ?le| ile)) (?:telefonda |telefonla )?")
_SOZ = {
    "menu": r"menu(?:yu)?(?: goster| ac)?|komutlar",
    "evler": rf"(?:hazir )?evler(?:i|iniz|inizi)?{_ISTEK}|hazir (?:ev )?planlar(?:i|iniz|inizi)?{_ISTEK}|(?:hazir )?ev modelleri{_ISTEK}|album"
             # "katalog atar mısın", "broşür var mı elinizde" (yerel deneme, 27 Aralık 2026): fiyat cümlesi geliyordu
             r"|(?:(?:abi|hocam|bana|sizde|elinizde|urun|ev|bi|bir) ){0,3}(?:katalog\w*|brosur\w*)(?: (?:var|varmi|mi|at|atar|atin|atabilir|gonder|gonderir|gonderin|gonderebilir|yolla|yollar|goster|misin|misiniz|elinizde|elinde|sizde|pdf|bana|lutfen|alabilir|miyim|miyiz|istiyorum)){0,4}",
    "yeni": r"(?:yeni )?(?:bir )?ev plani istiyorum",
    "form": r"(?:talep )?formu?(?: gonder| gonderin| gonderir misin| gonderir misiniz| doldurmak istiyorum)?",
    # "deminki plandan bahsediyorum" (canlı, 27 Aralık 2026 03:12: yanlışlıkla kapanan plana yazıyla dönülemiyordu): liste gelir, plan seçilir
    "planlarim": rf"(?:eski |onceki |son )?planlarim(?:i)?{_ISTEK}|(?:(?:yok|hayir|ya|abi|hocam) ){{0,3}}(?:ben )?(?:deminki|az onceki|biraz onceki|kapanan) plan\w* (?:bahsed|di|don|ac|devam|isti|soyl)\w*(?: \w+)?",
    # İE-50 (canlı, 27 Aralık 2026 01:34): "yetkili biriyle görüşebilir miyim" anlaşılmıyordu
    "yetkili": r"yetkili|beni (?:bir |bi )?ara(?:yin|yabilir misiniz|r misiniz|yabilir misin|r misin)|(?:telefonla |telefonda |" + _KIMLE
               + r")(?:gorus|konus)(?:mek (?:istiyorum|istiyoruz|isterim|mumkun mu)|ebilir miyim|ebilir miyiz|abilir miyim|abilir miyiz|sem|sek|elim|alim)"
               + r"(?: olur mu| mumkun mu)?(?: lutfen)?",
    "cizim": r"elimde (?:bir )?(?:cizim|cizimim|plan|planim|kroki|krokim) var|cizimim var|krokim var",
}
_SOZ["yetkili"] += (r"|(?!.*\bmusteri)(?:\w+ ){0,5}?(?:beni|bizi) (?:\w+ ){0,3}?ara(?:sin|sinlar|sa|yin|yabilir|yacak|r mi|r misin|r misiniz|yabilir misin|yabilir misiniz|manizi|mani)(?: \w+){0,4}")   # "Lokman bey öğleden sonra beni arasa iyi olur"
_SOZ_RX = {ad: re.compile(rf"(?:{d})") for ad, d in _SOZ.items()}

FORM_DAVETI = "Yeni ev planı için talep formunu doldurun. İsterseniz talebinizi yazın."
FORMSUZ = "Yeni ev planı için oda sayısını, metrekareyi ve yapı türünü yazın. Örnek: {ornek}."
CIZIM_IST = "Çiziminizin fotoğrafını ya da PDF'ini buraya gönderin. Okuyup ön onay planını hazırlarım."
CIZIM_KAPALI = "Çiziminizi buraya gönderin, Lokman Bey'e iletirim. Oda sayısını ve metrekareyi yazarsanız ön onay planını hazırlarım."
YETKILI = "Lokman Bey'e haber verdim. Size dönüş yapacak."
YETKILI_PATRONA = "Portman: {kim} sizinle görüşmek istiyor. Panelden yazabilirsiniz."
MENU = "Ne yapmak istersiniz? Listeden seçin."
MENU_SATIRLARI = (("evler", "Hazır evler", "Resimli ev albümü"), ("form", "Talep formu", "Yeni ev planı için"),
                  ("planlarim", "Planlarım", "Son planlarınız"), ("yetkili", "Yetkili", "Lokman Bey'e haber verin"),
                  ("nasil", "Nasıl çalışır?", "Kullanım kılavuzu"))
DEVAM = "{no} r{rev:02d} planından devam ediyoruz. Değişikliğinizi yazın ya da planı onaylayın."
OTEKI_DURUYOR = " Öteki planınız ({no} r{rev:02d}) \"Planlarım\" listesinde duruyor."
PLANLAR = "Son planlarınız. Açmak istediğinizi seçin."
PLAN_YOK = "Henüz planınız yok. Yeni plan için oda sayısını ve metrekareyi yazın."
PLAN_BULUNAMADI = "Bu planı bulamadım. \"Planlarım\" yazarsanız güncel listeyi gönderirim."
DURUM = {"onay_bekliyor": "onay bekliyor", "onaylandi": "onaylandı", "yerini_aldi": "yeni sürümü var", "zaman_asimi": "onaylanmadı"}


def coz(gelen: dict, settings: dict) -> str | None:
    """Mesaj menünün işi mi: menu ("/" ya da "menü") | evler | yeni | form | planlarim | yetkili | nasil | cizim | plan ("Planlarım" listesinden
    seçim); değilse None."""
    if not AY.acik_mi(settings, "menu") or not settings.get("mesaj_katmani") or not gelen.get("bayi") or gelen.get("role") == "muhendis":
        return None
    if gelen.get("reply_id"):
        if PLAN_KIMLIGI.match(str(gelen["reply_id"])):
            return "plan"
        m = MENU_KIMLIGI.match(str(gelen["reply_id"]))
        return m.group(1) if m and m.group(1) in KOMUTLAR else None
    if gelen.get("type") != "text":
        return None
    if re.fullmatch(r"\s*/\s*", str(gelen.get("text") or "")):              # bayi komut seçmeden yalnız "/" gönderdi
        return "menu"
    komut = re.fullmatch(r"\s*/([A-Za-z]+)[\s.!?]*", str(gelen.get("text") or ""))
    if komut:
        ad = komut.group(1).lower()
        if ad in KOMUTLAR:
            return ad
        # "/menu", "/hazirevler": listede olmayan ama tanınan söz (canlı, 27 Aralık 2026 03:54: "Anlayamadım. … P6001" geliyordu)
        return next((a for a, rx in _SOZ_RX.items() if rx.fullmatch(W.sade_soz(ad))), None)
    s = W.sade_soz(gelen.get("text"))
    return next((ad for ad, rx in _SOZ_RX.items() if rx.fullmatch(s)), None)


# ───────────────────────── planlarım ─────────────────────────
def _plan_ozeti(ie: dict, katalog) -> str:
    """"2+1 · 60 m²": brüt alan Motor'dan (ön onay antediyle aynı sayı), oda programı evin kaydından. Çelikte ikisi de kayıttan. Okunamayan
    bilgi yazılmaz."""
    y = ie.get("yapi") or {}
    ev = (getattr(katalog, "adaylar", None) or {}).get(str(y.get("kod") or (ie.get("talep") or {}).get("kaynak") or "")) or {}
    oda, m2 = ev.get("oda_programi"), None
    if y.get("sistem") == "celik":
        boyu_degisen = any(d.get("op") in ("oda_buyut", "oda_kucult") for d in y.get("degisiklikler") or [])      # İE-23: evin alanı da değişir
        m2 = None if boyu_degisen else ev.get("katalog_m2")
    else:
        try:
            from motor import geometry as G, prefabrik_liste as PL
            m2 = PL.bina_brut_cm2(G.kur(G.vadili_veranda(ie))) / 1e4
        except Exception:
            pass
        if len(ie.get("mahaller") or []) != len((ev.get("ozet") or {}).get("odalar") or {}):
            oda = None                              # odası eklenmiş ya da kaldırılmış plan: kaydın oda programı geçerli değil
    return " · ".join(x for x in (oda, f"{round(float(m2))} m²" if m2 else None) if x)


def _durum(p: dict, k) -> str:
    """Planın durumu. Yalnız konuşmanın açık planı onay bekler: yeni talebin ya da 24 saatin (D-19) kapattığı plan "onaylanmadı" görünür."""
    return "zaman_asimi" if p["durum"] == "onay_bekliyor" and not _acik_plan(p, k) else p["durum"]


def _acik_plan(p: dict, k) -> bool:
    ie = k.d.get("son_is_emri") or {}
    return ie.get("is_emri_no") == p["is_emri_no"] and int(ie.get("revizyon") or 1) == int(p["rev"])


def _satir(p: dict, katalog, k) -> dict:
    ie, no = p["is_emri"] or {}, str(p["is_emri_no"])
    from beyin import numara
    musteri = numara.maskele(" ".join(str((ie.get("talep") or {}).get("musteri_adi") or "").split()))[:28]
    kisa = no if len(no) <= 24 else no.removeprefix("PM-")
    if getattr(k, "adimli", False):                    # D-297: satırın adı evin adıdır ("PA-06 r02" / "onay bekliyor · Ayşe Kaya · 2+1 · 87 m²")
        import adim as AD
        return {"id": f"p:{no}:{p['rev']}", "baslik": AD.plan_adi(ie, katalog)[:24],
                "aciklama": " · ".join(x for x in (DURUM.get(_durum(p, k)), musteri, _plan_ozeti(ie, katalog)) if x)}
    return {"id": f"p:{no}:{p['rev']}", "baslik": kisa if len(kisa) <= 24 else "…" + kisa[-23:],
            "aciklama": " · ".join(x for x in (musteri, _plan_ozeti(ie, katalog), f"r{int(p['rev']):02d}", DURUM.get(_durum(p, k))) if x)}


def _planlar(depo, gelen: dict, settings: dict, k) -> dict:
    planlar = [p for p in depo.son_planlar(gelen["sender"], PLAN_EN_COK) if Path(p["pdf_yolu"]).is_file()]
    if not planlar:
        return W.giden_metin(gelen, PLAN_YOK, 1)
    katalog = W.katalog_nesnesi(settings, kabul_edilmis=depo.kabul_edilmis_adaylar())
    satirlar = [_satir(p, katalog, k) for p in planlar]
    return W.giden_etkilesim(gelen, PLANLAR, 1, liste={"dugme": "Önceki planlarım", "bolumler": [{"baslik": "Planlarınız", "satirlar": satirlar}]})


def _plan(depo, gelen: dict, k, settings: dict) -> list[dict]:
    """Seçilen planın görseli ve PDF'i. Düğmeler yalnız konuşmanın onay bekleyen planında gelir; başka bayinin planı bulunamaz."""
    no, rev = PLAN_KIMLIGI.match(gelen["reply_id"]).groups()
    p = depo.planin_kaydi(gelen["sender"], no, int(rev))
    if p is None:
        return []
    durum = _durum(p, k)
    if getattr(k, "adimli", False) and (p["is_emri"].get("yapi") or {}).get("sistem") != "celik":
        return _plan_adimiyla(depo, gelen, k, settings, p, durum)
    metin = f"Planınız: {no} r{int(rev):02d}" + (f", {DURUM[durum]}." if durum in DURUM else ".")
    acik = _acik_plan(p, k)
    if not acik and _devam_edilir(p, durum, k):
        metin, acik = _devam(p, k), True
    return W.plan_dosya_satirlari(gelen, p["is_emri"], Path(p["pdf_yolu"]), metin, W.plan_dugmeleri(k) if acik else [],
                                  taslak=acik and W.onay_dugmesi_gerekir(k))


def _plan_adimiyla(depo, gelen: dict, k, settings: dict, p: dict, durum: str) -> list[dict]:
    """D-297 (onaylı akış r04, "Plan kaybolmaz"): seçilen plan kaldığı adımdan sürer. Plan onay bekliyorsa Adım 3, özet bekliyorsa Adım 5 gelir;
    öteki adımda planın ardından o adımın düğmeleri ya da formu. Kapanmış plan yalnız görüntülenir."""
    import adim as AD
    import standart_adimi as SA
    katalog = W.katalog_nesnesi(settings, kabul_edilmis=depo.kabul_edilmis_adaylar())
    ad, acik, oteki = AD.plan_adi(p["is_emri"], katalog), _acik_plan(p, k), None
    if not acik and _devam_edilir(p, durum, k):
        eski = k.d.get("son_is_emri") or {}
        oteki = AD.plan_adi(eski, katalog) if k.d.get("asama") == "onay_bekliyor" and eski.get("is_emri_no") else None
        _devam(p, k)
        acik = True
    metin, du = f"{ad}, {DURUM[durum]}." if durum in DURUM else f"{ad}.", AD.durak(k, katalog) if acik else None
    adim = AD.adim_no(k.d) if acik else ""
    if adim == "plan":
        metin, du = f"{AD.baslik(3)}\n{ad}\n{AD.PLAN_SONU}", None
    elif adim == "ozet":
        metin, du = SA.ozet_metni(k.d, katalog), None
    elif du and not du.get("butonlar") and not du.get("form"):
        metin, du = f"{metin}\n{du['metin']}", None
    if oteki:
        metin += f"\n\nÖteki planınız ({oteki}) \"Planlarım\" listesinde duruyor."
    satirlar = W.plan_dosya_satirlari(gelen, p["is_emri"], Path(p["pdf_yolu"]), metin, W.plan_dugmeleri(k) if acik else [],
                                      taslak=acik and W.onay_dugmesi_gerekir(k), ad=AD.pdf_adi(p["is_emri"], katalog))
    return satirlar + ([W.adim_satiri(gelen, k, du["metin"], du.get("form"), du.get("butonlar"), gelen.get("bayi"), settings)] if satirlar and du else [])


def _form_plani_no(k) -> list | None:
    ie = k.d.get("son_is_emri") or {}
    return [ie["is_emri_no"], int(ie.get("revizyon") or 1)] if ie.get("is_emri_no") else None


def _devam_edilir(p: dict, durum: str, k) -> bool:
    """İE-50: eski plan konuşmanın planı olabilir mi? Onaylanmamış son sürüm, taslağı kayıtlı; onaylanmış plan çatı ya da özellik adımında
    beklerken yalnız görüntülenir (o iş yarıda kalmaz)."""
    import standart_adimi as SA
    return bool(k.istek_notu and p.get("konusma") and p.get("son_surum") and durum == "zaman_asimi" and not k.d.get("cati_adimi") and not SA.aktif(k.d))


def _devam(p: dict, k) -> str:
    """Konuşma eski planın çizildiği andaki taslağına döner; bayinin sonraki sözü o planı değiştirir."""
    eski, gecmis = k.d.get("son_is_emri") or {}, k.d.get("gecmis") or []
    acikti = k.d.get("asama") == "onay_bekliyor" and eski.get("is_emri_no")
    no, rev = p["is_emri_no"], int(p["rev"])
    k.sifirla()
    k.d.update({**p["konusma"], "son_is_emri": p["is_emri"], "proje_id": p["proje_id"], "asama": "onay_bekliyor", "bekleyen_onay": no, "gecmis": gecmis})
    k.not_dus("kural", f"Planlarım: {no} r{rev:02d} planından devam")
    k.kaydet()
    return DEVAM.format(no=no, rev=rev) + (OTEKI_DURUYOR.format(no=eski["is_emri_no"], rev=int(eski.get("revizyon") or 1)) if acikti else "")


# ───────────────────────── iş ─────────────────────────
def isle(depo, gelen: dict, k, settings: dict, komut: str) -> dict:
    """Menü isteğinin cevabı ({"satirlar", "sonuc"}). Konuşmanın durumunu yalnız "yeni" değiştirir (açık taslak kapanır)."""
    import adim as AD                                 # D-297: altı adımlı akış açıksa metinler onun
    import standart_adimi as SA
    from beyin.karar import ORNEK_METNI
    adimli = AD.acik(settings)
    if komut == "nasil":
        return W.isle({**gelen, "type": "text", "text": "Nasıl çalışır?", "reply_id": None}, settings, k=k)
    kim = f"{(gelen.get('bayi') or {}).get('ad') or gelen.get('name') or ''} ({W.maske(gelen['sender'])})"
    sonuc, yeniden = {"eylem": "cevapla", "gerekce": f"menü: {komut}"}, None
    k.istek_notu, k.adimli = SA.acik(settings), adimli
    if komut == "menu":
        satirlar = [W.giden_etkilesim(gelen, MENU, 1, liste={"dugme": "Menüyü aç", "bolumler": [{"baslik": "Menü", "satirlar": [
            {"id": f"m:{ad}", "baslik": baslik, "aciklama": aciklama} for ad, baslik, aciklama in MENU_SATIRLARI]}]})]
    elif komut == "evler":
        if W.form_kimligi(settings, "album"):
            import talep_formu as TF
            satirlar = [W.giden_form(gelen, AD.ALBUM_MESAJI if adimli else album.DAVET, 1, "album", settings, TF.album_tokeni(W.satir_id(gelen["id"], 0)[4:16]), {})]
        else:
            satirlar = [W.giden_metin(gelen, album.ALBUMSUZ, 1)]
    elif komut == "form" and not gelen.get("reply_id") and not gelen["text"].lstrip().startswith("/") and (SA.aktif(k.d) or {}).get("durum") == "form" \
            and SA.acik(settings) and W.form_kimligi(settings, "standart"):
        satirlar = [W.standartlar_satiri(gelen, k, SA.YENIDEN_METNI, settings)]          # İE-50: beklenen form talep formu değil, Standartlar formu
    elif komut in ("yeni", "form"):
        if komut == "yeni" and k.d.get("asama") == "topluyor":
            k.sifirla(); k.not_dus("kural", "menü: yeni ev planı istendi, açık taslak kapandı")
        taslak = (k.d.get("taslak") if k.d.get("asama") == "topluyor" else None) or None
        fs = W.talep_formu_sunusu(gelen, gelen.get("bayi"), taslak, settings)
        satirlar = [W.form_satiri(gelen, AD.ILK_MESAJ if adimli else FORM_DAVETI, fs, settings) if fs is not None else W.giden_metin(gelen, FORMSUZ.format(ornek=ORNEK_METNI), 1)]
    elif komut == "cizim":
        satirlar = [W.giden_metin(gelen, CIZIM_IST if W.gorsel_acik(settings) else CIZIM_KAPALI, 1)]
    elif komut == "planlarim":
        satirlar = [_planlar(depo, gelen, settings, k)]
    elif komut == "plan":
        onceki = _form_plani_no(k)
        satirlar = _plan(depo, gelen, k, settings) or [W.giden_metin(gelen, PLAN_BULUNAMADI, 1)]
        sonuc["buton"] = gelen["reply_id"]
        yeniden = _form_plani_no(k) if _form_plani_no(k) != onceki else None
    else:
        satirlar = [W.giden_metin(gelen, YETKILI, 1)]
        if gelen.get("role") != "patron":
            import sablonlar as S
            satirlar += [W.giden_metin(gelen, YETKILI_PATRONA.format(kim=kim), 2, "PATRON", "bildirim"),
                         S.patron_bildirim_satiri(gelen, 3, gelen.get("bayi"), None, (k.d.get("son_is_emri") or {}).get("is_emri_no"))]
    for i, s in enumerate(satirlar, 1):
        s["seq"], s["id"] = i, W.satir_id(gelen["id"], i)
    return {"satirlar": satirlar, "sonuc": sonuc, **({"yeniden_acilan": yeniden} if yeniden else {})}
