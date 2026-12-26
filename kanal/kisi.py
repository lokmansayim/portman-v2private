"""İE-53 · Bayinin gönderdiği kişi kartı: müşterinin adı planın kaydına yazılır.

Kart (Meta: `type = contacts`) yalnız ad ve telefon için okunur. Çizilmiş planı bekleyen bayide ad planın sonraki sürümünde görünür (D-33).
Plan henüz yoksa ad `musteri_karti`'nda bekler: talep yazıyla, formla, albümle ya da çizimle tamamlansın, 24 saat içindeki ilk yeni plana yazılır
ve kart o zaman düşer. Telefon yalnız kayıtta ve panelde durur: çizime, sohbete, günlüğe ve Lokman'ın
bildirimine yazılmaz. LLM yok; ayarı yok."""
from __future__ import annotations

import re
import time

TUR = "contacts"
GECERLI_SN = 24 * 3600
ACIK_ASAMALAR = ("topluyor", "is_emri_hazir", "uretildi", "onay_bekliyor", "revizyon")

KAYDEDILDI = "Müşteri adını kaydettim: {ad}."
PLANDA, YENI_PLANDA = "Planınızda bu ad yazacak.", "Yeni planınızda bu ad yazacak."
SONRAKI_SURUMDE = "Planın sonraki sürümünde bu ad yazacak."
OZETTE = "Özetinizde bu ad yazacak."                  # İE-50: Standartlar formu cevap bekliyor
ADSIZ = "Kişi kartındaki adı okuyamadım. Müşterinizin adını yazın."
COK_KART = "Birden çok kişi kartı aldım. Yalnız müşterinizin kartını gönderin."
PATRONA = "Portman: {kim} müşterisinin kişi kartını gönderdi: {ad}. Telefon panelde."


def coz(m: dict) -> dict | None:
    """Webhook'un kişi kartı mesajı → {"ad", "telefon", "adet"}; başka mesajda None. Ad kartta yoksa boş."""
    if str(m.get("type") or "") != TUR:
        return None
    kartlar = [c for c in m.get("contacts") or [] if isinstance(c, dict)] if isinstance(m.get("contacts"), list) else []
    ilk = kartlar[0] if kartlar else {}
    ad = ilk.get("name") if isinstance(ilk.get("name"), dict) else {}
    tam = ad.get("formatted_name") or " ".join(str(ad.get(x) or "") for x in ("first_name", "last_name"))
    telefonlar = [t for t in ilk.get("phones") or [] if isinstance(t, dict)] if isinstance(ilk.get("phones"), list) else []
    telefon = next((str(t.get("wa_id") or t.get("phone")) for t in telefonlar if t.get("wa_id") or t.get("phone")), "")
    ad_ = " ".join(re.sub(r"[\x00-\x1f]", " ", str(tam)).split())[:80]
    return {"ad": "" if _numara_mi(ad_) else ad_, "telefon": telefon[:30], "adet": len(kartlar)}


def _numara_mi(ad: str) -> bool:
    """Adı kaydedilmemiş kişinin kartında ad yerine numara yazar."""
    return bool(re.fullmatch(r"[\d\s()+.\-]*", ad))


def metin(kisi: dict) -> str:
    """Kuyruk satırının metni (panel). Ada karışan numara maskelenir."""
    from beyin import numara
    return "Kişi kartı: " + (numara.maskele(kisi["ad"]) or "ad yok")


def isle(k, kisi: dict) -> tuple[str, str | None]:
    """Kartı konuşmaya yazar → (bayiye giden metin, kaydedilen ad ya da None)."""
    from beyin import numara
    if int(kisi.get("adet") or 0) > 1:
        return COK_KART, None
    ad = numara.maskele(str(kisi.get("ad") or "")).strip()
    if not ad:
        return ADSIZ, None
    d = k.d
    kayit = KAYDEDILDI.format(ad=ad)
    import standart_adimi as SA
    adim = SA.musteri_yaz(d, ad)                       # İE-50: onaylı planın formu ya da özeti cevap bekliyor; kart bu planındır
    if adim:
        return f"{kayit} {OZETTE if adim == 'form' else SONRAKI_SURUMDE}", ad
    co = d.get("cizim_okuma") or {}
    yeni_cizim = co.get("durum") in ("teyit", "soru", "duzeltme") and not co.get("revizyon")      # kart, planı henüz çizilmemiş çizime ait
    if d.get("asama") in ACIK_ASAMALAR and d.get("taslak") and not yeni_cizim:
        d["taslak"]["musteri"] = {**(d["taslak"].get("musteri") or {}), "ad": ad}
        if d.get("son_is_emri"):
            if co.get("durum") == "cizildi":           # bayinin çiziminden çizilen plan: sürümü bu kayıttan kurulur (`worker._cizim_plani`)
                co["standart_musteri"] = {**(co.get("standart_musteri") or {}), "ad": ad}
            return f"{kayit} {SONRAKI_SURUMDE}", ad
    d["musteri_karti"] = {"ad": ad, "zaman": int(time.time())}
    return f"{kayit} {YENI_PLANDA if d.get('son_is_emri') else PLANDA}", ad


def bekleyen_ad(d: dict, simdi: float | None = None) -> str | None:
    """Plana yazılmayı bekleyen kartın adı; 24 saatten eski kart düşer."""
    kart = d.get("musteri_karti")
    if not kart:
        return None
    if (time.time() if simdi is None else simdi) - int(kart.get("zaman") or 0) > GECERLI_SN:
        d.pop("musteri_karti")
        return None
    return kart["ad"]


def talebe_yaz(talep, d: dict, simdi: float | None = None):
    """Yeni talepte ve açık taslakta müşteri adı yoksa bekleyen kartın adını koyar → Talep. Bayi başka bir ad yazdıysa kart düşer."""
    ad = bekleyen_ad(d, simdi)
    if not ad:
        return talep
    if talep.musteri and talep.musteri.ad:
        if talep.musteri.ad.split() != ad.split():
            d.pop("musteri_karti")
        return talep
    taslakta = d.get("asama") == "topluyor" and ((d.get("taslak") or {}).get("musteri") or {}).get("ad")
    if talep.niyet != "yeni_talep" or taslakta:
        return talep
    from beyin.sema import Musteri
    return talep.model_copy(update={"musteri": (talep.musteri or Musteri()).model_copy(update={"ad": ad})})
