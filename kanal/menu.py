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
_SOZ = {
    "menu": r"menu(?:yu)?(?: goster| ac)?|komutlar",
    "evler": rf"(?:hazir )?evler(?:i|iniz|inizi)?{_ISTEK}|hazir (?:ev )?planlar(?:i|iniz|inizi)?{_ISTEK}|(?:hazir )?ev modelleri{_ISTEK}|album",
    "yeni": r"(?:yeni )?(?:bir )?ev plani istiyorum",
    "form": r"(?:talep )?formu?(?: gonder| gonderin| gonderir misin| gonderir misiniz| doldurmak istiyorum)?",
    "planlarim": rf"(?:eski |onceki |son )?planlarim(?:i)?{_ISTEK}",
    "yetkili": r"(?:bir )?yetkili(?:yle| ile)? (?:gorusmek|konusmak) istiyorum|yetkili|(?:biriyle|birisiyle|lokman beyle|lokman bey ile) "
               r"(?:gorusmek|konusmak) istiyorum|beni aray(?:in|abilir misiniz)",
    "cizim": r"elimde (?:bir )?(?:cizim|cizimim|plan|planim|kroki|krokim) var|cizimim var|krokim var",
}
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
                  ("nasil", "Nasıl çalışır?", "Tek sayfalık anlatım"))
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
        return komut.group(1).lower() if komut.group(1).lower() in KOMUTLAR else None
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
    return {"id": f"p:{no}:{p['rev']}", "baslik": kisa if len(kisa) <= 24 else "…" + kisa[-23:],
            "aciklama": " · ".join(x for x in (musteri, _plan_ozeti(ie, katalog), f"r{int(p['rev']):02d}", DURUM.get(_durum(p, k))) if x)}


def _planlar(depo, gelen: dict, settings: dict, k) -> dict:
    planlar = [p for p in depo.son_planlar(gelen["sender"], PLAN_EN_COK) if Path(p["pdf_yolu"]).is_file()]
    if not planlar:
        return W.giden_metin(gelen, PLAN_YOK, 1)
    katalog = W.katalog_nesnesi(settings, kabul_edilmis=depo.kabul_edilmis_adaylar())
    satirlar = [_satir(p, katalog, k) for p in planlar]
    return W.giden_etkilesim(gelen, PLANLAR, 1, liste={"dugme": "Önceki planlarım", "bolumler": [{"baslik": "Planlarınız", "satirlar": satirlar}]})


def _plan(depo, gelen: dict, k) -> list[dict]:
    """Seçilen planın görseli ve PDF'i. Düğmeler yalnız konuşmanın onay bekleyen planında gelir; başka bayinin planı bulunamaz."""
    no, rev = PLAN_KIMLIGI.match(gelen["reply_id"]).groups()
    p = depo.planin_kaydi(gelen["sender"], no, int(rev))
    if p is None:
        return []
    durum = _durum(p, k)
    metin = f"Planınız: {no} r{int(rev):02d}" + (f", {DURUM[durum]}." if durum in DURUM else ".")
    acik = _acik_plan(p, k)
    return W.plan_dosya_satirlari(gelen, p["is_emri"], Path(p["pdf_yolu"]), metin, W.plan_dugmeleri(k) if acik else [],
                                  taslak=acik and W.onay_dugmesi_gerekir(k))


# ───────────────────────── iş ─────────────────────────
def isle(depo, gelen: dict, k, settings: dict, komut: str) -> dict:
    """Menü isteğinin cevabı ({"satirlar", "sonuc"}). Konuşmanın durumunu yalnız "yeni" değiştirir (açık taslak kapanır)."""
    import standart_adimi as SA
    from beyin.karar import ORNEK_METNI
    if komut == "nasil":
        return W.isle({**gelen, "type": "text", "text": "Nasıl çalışır?", "reply_id": None}, settings, k=k)
    kim = f"{(gelen.get('bayi') or {}).get('ad') or gelen.get('name') or ''} ({W.maske(gelen['sender'])})"
    sonuc = {"eylem": "cevapla", "gerekce": f"menü: {komut}"}
    if komut == "menu":
        satirlar = [W.giden_etkilesim(gelen, MENU, 1, liste={"dugme": "Menüyü aç", "bolumler": [{"baslik": "Menü", "satirlar": [
            {"id": f"m:{ad}", "baslik": baslik, "aciklama": aciklama} for ad, baslik, aciklama in MENU_SATIRLARI]}]})]
    elif komut == "evler":
        if W.form_kimligi(settings, "album"):
            import talep_formu as TF
            satirlar = [W.giden_form(gelen, album.DAVET, 1, "album", settings, TF.album_tokeni(W.satir_id(gelen["id"], 0)[4:16]), {})]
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
        satirlar = [W.form_satiri(gelen, FORM_DAVETI, fs, settings) if fs is not None else W.giden_metin(gelen, FORMSUZ.format(ornek=ORNEK_METNI), 1)]
    elif komut == "cizim":
        satirlar = [W.giden_metin(gelen, CIZIM_IST if W.gorsel_acik(settings) else CIZIM_KAPALI, 1)]
    elif komut == "planlarim":
        satirlar = [_planlar(depo, gelen, settings, k)]
    elif komut == "plan":
        satirlar = _plan(depo, gelen, k) or [W.giden_metin(gelen, PLAN_BULUNAMADI, 1)]
        sonuc["buton"] = gelen["reply_id"]
    else:
        satirlar = [W.giden_metin(gelen, YETKILI, 1)]
        if gelen.get("role") != "patron":
            import sablonlar as S
            satirlar += [W.giden_metin(gelen, YETKILI_PATRONA.format(kim=kim), 2, "PATRON", "bildirim"),
                         S.patron_bildirim_satiri(gelen, 3, gelen.get("bayi"), None, (k.d.get("son_is_emri") or {}).get("is_emri_no"))]
    for i, s in enumerate(satirlar, 1):
        s["seq"], s["id"] = i, W.satir_id(gelen["id"], i)
    return {"satirlar": satirlar, "sonuc": sonuc}
