"""İE-52 (D-280) · Bayinin bir mesaja koyduğu işaret (WhatsApp tepkisi: 👍, ❤️ …) kaydedilir ve panelde görünür (LLM yok).

İşaret onay değildir (çalışma kuralı 11: onay açık sözdür). Onay bekleyen planın mesajına 👍 konunca bayiye bir kez, o mesajı alıntılayarak
yazılır; başka işarete ve başka mesaja cevap yoktur. İşaret mesaj sayılmaz: iş açmaz, 24 saatleri (cevap penceresi, D-19) başlatmaz.
Meta: `type = reaction`, `reaction = {message_id, emoji}`; işaret kaldırılınca `emoji` gelmez."""
from __future__ import annotations

import re

import meta_api as M

TUR = "reaction"
CEVAP = "👍 işaretinizi gördüm. Planı onaylamak için bu mesajdaki Onayla düğmesine basın."
KALDIRILDI = "(işaret kaldırıldı)"
_TEN = re.compile("[\U0001F3FB-\U0001F3FF\uFE0F]")          # ten rengi ve görünüm eki: 👍🏽 de 👍'dir


def coz(m: dict) -> dict | None:
    """Webhook'un `reaction` mesajı → {"hedef": wamid, "isaret": emoji ya da ""}; hedefi okunamayan None."""
    v = m.get("reaction") if str(m.get("type") or "") == TUR and isinstance(m.get("reaction"), dict) else {}
    hedef = str(v.get("message_id") or "")
    return {"hedef": hedef, "isaret": str(v.get("emoji") or "")[:16]} if M.wamid_gecerli(hedef) else None


def begeni_mi(isaret: str | None) -> bool:
    return _TEN.sub("", str(isaret or "")) == "👍"


def onay_dugmesi(satir: dict | None) -> tuple[str, int] | None:
    """Mesajda [Onayla] düğmesi (`o:<no>:<rev>`) varsa (İş Emri no, revizyon)."""
    i = (satir or {}).get("interactive")
    for b in (((i or {}).get("action") or {}).get("buttons") or []) if isinstance(i, dict) else []:
        p = str(((b or {}).get("reply") or {}).get("id") or "").split(":")
        if len(p) == 3 and p[0] == "o" and p[2].isdigit():
            return p[1], int(p[2])
    return None
