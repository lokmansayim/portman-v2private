"""İE-52 (D-280) · Arsanın konumu: onaydan sonra WhatsApp'ın kendi "Konum gönder" düğmesiyle istenir, gelen konum evin kaydına yazılır.

İstek (`istek_kancasi`) `konum_isteme.acik` ayarına bağlıdır ve ev başına bir kez gider (konumu gelmiş evde gitmez); bayi göndermezse iş durmaz. Gelen konum ayardan
bağımsız işlenir (`worker.isle`): bayi konumu kendiliğinden de gönderebilir. LLM yok; konum yalnız kaydedilir, plana ya da fiyata girmez.
Meta: `interactive.type = location_request_message`, `action.name = send_location`; cevap `type = location` ve isteğin `context.id`'si."""
from __future__ import annotations

import math

import ayarlar as AY

ISTEK = "Arsanın yerini haritadan gönderin. Sevkiyat ve montaj için kullanırız. Zorunlu değildir."
KAYDEDILDI = "Konumu kaydettim."
PATRONA = "Portman: {kim} arsanın konumunu gönderdi. Panelden haritada açabilirsiniz."


def coz(m: dict) -> dict | None:
    """Webhook'un `location` mesajı → {"enlem", "boylam", "ad", "adres"}; koordinat sayı değilse ya da sınır dışındaysa None."""
    v = m.get("location") if str(m.get("type") or "") == "location" else None
    try:
        enlem, boylam = float(v["latitude"]), float(v["longitude"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (math.isfinite(enlem) and math.isfinite(boylam) and abs(enlem) <= 90 and abs(boylam) <= 180):
        return None
    return {"enlem": enlem, "boylam": boylam, "ad": str(v.get("name") or "")[:200], "adres": str(v.get("address") or "")[:300]}


def harita_adresi(konum: dict | None) -> str | None:
    """Panelin "haritada aç" bağlantısı; adres yalnız sayılardan kurulur."""
    try:
        return f"https://www.google.com/maps/search/?api=1&query={float(konum['enlem']):.6f},{float(konum['boylam']):.6f}"
    except (KeyError, TypeError, ValueError):
        return None


def evin_nosu(gelen: dict, d: dict | None, giden_bul=None) -> str | None:
    """Konum hangi evin: cevap verilen mesajın İş Emri no'su, yoksa konuşmanın son planı. İkisi de yoksa None (konum yine konuşmada durur)."""
    satir = giden_bul(gelen.get("context_id")) if giden_bul and gelen.get("context_id") else None
    return str((satir or {}).get("is_emri_no") or ((d or {}).get("son_is_emri") or {}).get("is_emri_no") or "") or None


def tamamla(d: dict, no: str) -> None:
    """Bu evin konumu istendi ya da geldi: bir daha istenmez (konuşmada son 20 ev durur)."""
    d["konum_tamam"] = [x for x in d.get("konum_tamam") or [] if x != no][-19:] + [no]


def istek_kancasi(gelen: dict, k, cikti: dict, settings: dict) -> None:
    """kalici.bir_is: planın onayı kaydedildiyse (onay denetimi kabul) bayiye konum isteği satırı (yerinde), öteki satırlardan sonra.
    İE-50 (D-277) adımı açıksa onaydan sonra önce Standartlar formu ve özet gider; konum "Teklif iste"den sonra istenir (bir seferde tek soru)."""
    import worker as W
    sonuc = cikti.get("sonuc") or {}
    onay = sonuc.get("onay") or {}
    if sonuc.get("standart_adimi"):
        if sonuc["standart_adimi"] != "teklif":
            return                                                      # form ya da özet cevap bekliyor
        if not onay and k.d.get("onaylanan"):                           # plan önceden onaylı: "Teklif iste" yeni onay yazmaz
            onay = {"kabul": True, "is_emri_no": k.d["onaylanan"][0], "rev": k.d["onaylanan"][1]}
    no = str(onay.get("is_emri_no") or "")
    if not AY.acik_mi(settings, "konum_isteme") or settings.get("mesaj_katmani") is False or not onay.get("kabul") or not no \
            or no in (k.d.get("konum_tamam") or []):
        return
    sira = max((int(s.get("seq") or 0) for s in cikti["satirlar"]), default=0) + 1
    s = W.giden_metin(gelen, ISTEK, sira)
    s.update(kind="interactive", is_emri_no=no, revizyon=int(onay.get("rev") or 1),
             interactive={"type": "location_request_message", "body": {"text": ISTEK}, "action": {"name": "send_location"}})
    cikti["satirlar"].append(s)
    tamamla(k.d, no)
    cikti["sonuc"]["konum_istendi"] = no
