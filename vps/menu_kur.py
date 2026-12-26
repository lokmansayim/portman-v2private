#!/usr/bin/env python3
"""PORTMAN · sohbet açılış sorularını ve "/" komutlarını Meta'da numaraya yazar (İE-53; root; yalnız standart kitaplık).

Meta (belge: developers.facebook.com › WhatsApp › Business phone numbers › Conversational components):
  GET  /<numara kimliği>?fields=conversational_automation     bugünkü ayar
  POST /<numara kimliği>/conversational_automation            {"prompts": [...], "commands": [{"command_name", "command_description"}]}
Metinler sürümdeki `kanal/menu.json`'dandır. Verilen seçenek yoksa yalnız bakar: bugünkü ayarı ve farkı yazar, bir şey değiştirmez.
  --uygula   metinleri yazar, geri okur, aynı değilse çıkış 1 (Lokman'ın onayıyla)
  --kaldir   soruları ve komutları boş listeyle siler (geri dönüş)
Mesaj göndermez, sunucudaki ayara ve dosyalara yazmaz, belirteci yazdırmaz. Botun bu metinlere cevabı ayrı anahtardır (`menu.acik`):
önce o açılır, sonra bu betik `--uygula` ile koşar.

Koşum (Mac'ten): ssh -n portman-vps 'timeout 120 python3 /opt/portman/guncel/vps/menu_kur.py' > menu_kur.txt 2>&1
Test için: PM_ETC, PM_GRAPH_BASE (ağa çıkılmaz)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_taslak as FT                                # noqa: E402  (Graph isteği, belirteç maskesi)

KOK = Path(__file__).resolve().parent.parent
SINIR = {"prompts": 4, "commands": 30}                  # Meta: en çok
SORU_EN_COK, KOMUT_EN_COK, ACIKLAMA_EN_COK = 80, 32, 256


def metinler() -> dict:
    a = json.loads((KOK / "kanal" / "menu.json").read_text(encoding="utf-8"))
    return {"prompts": list(a["prompts"]), "commands": [dict(k) for k in a["commands"]]}


def sorunlar(a: dict) -> list[str]:
    """Metinlerin Meta sınırlarına uymayan yerleri."""
    out = [f"{ad}: en çok {n}" for ad, n in SINIR.items() if len(a[ad]) > n]
    out += [f"soru çok uzun: {s}" for s in a["prompts"] if not 0 < len(s) <= SORU_EN_COK]
    out += [f"komut geçersiz: {k['command_name']}" for k in a["commands"]
            if not 0 < len(k["command_name"]) <= KOMUT_EN_COK or not k["command_name"].isascii() or not 0 < len(k["command_description"]) <= ACIKLAMA_EN_COK]
    return out


def bugunku(pnid: str) -> tuple[dict | None, str]:
    kod, g, h = FT.istek("GET", pnid, sorgu={"fields": "conversational_automation"})
    if kod != 200 or g is None:
        return None, f"okunamadı (GET /<numara>: HTTP {kod} {h})".strip()
    a = g.get("conversational_automation") or {}
    return {"prompts": [str(s) for s in a.get("prompts") or []],
            "commands": [{x: str(k.get(x) or "") for x in ("command_name", "command_description")} for k in a.get("commands") or []]}, ""


def yazdir(baslik: str, a: dict) -> None:
    print(f"   {baslik}: {len(a['prompts'])} soru, {len(a['commands'])} komut")
    for s in a["prompts"]:
        print(f"     · {s}")
    for k in a["commands"]:
        print(f"     /{k['command_name']} · {k['command_description']}")


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="menu_kur.py", description="Sohbet açılış soruları ve kısa menü; seçeneksiz yalnız bakar.")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--uygula", action="store_true")
    g.add_argument("--kaldir", action="store_true")
    a = p.parse_args(argv)
    print(f"== PORTMAN · sohbet açılışı ve kısa menü ({time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC)"
          f"{'' if a.uygula or a.kaldir else ' · yalnız bakış'}")
    ortam = os.path.join(FT.ETC, "whatsapp.env")
    FT.BELIRTEC = FT.degisken(ortam, "WA_ACCESS_TOKEN") or ""
    pnid = FT.degisken(ortam, "WA_PHONE_NUMBER_ID") or ""
    if not FT.BELIRTEC or not FT.KIMLIK.match(pnid):
        print(f"DUR: {ortam} içinde WA_ACCESS_TOKEN ya da WA_PHONE_NUMBER_ID yok")
        return 1
    hedef = {"prompts": [], "commands": []} if a.kaldir else metinler()
    if sorunlar(hedef):
        print("DUR: metinler Meta sınırına uymuyor: " + "; ".join(sorunlar(hedef)))
        return 1
    var, h = bugunku(pnid)
    if var is None:
        print(f"DUR: bugünkü ayar {h}")
        return 1
    yazdir("bugün", var)
    if var == hedef:
        print("== sonuç: istenen metinler zaten yazılı")
        return 0
    yazdir("istenen", hedef)
    if not (a.uygula or a.kaldir):
        print("== sonuç: fark var; yazmak için --uygula")
        return 0
    kod, _, h = FT.istek("POST", f"{pnid}/conversational_automation", govde=hedef)
    if kod != 200:
        print(f"DUR: yazılamadı (HTTP {kod} {h})".strip())
        return 1
    son, h = bugunku(pnid)
    if son != hedef:
        print(f"DUR: yazıldı ama geri okunan ayar aynı değil {h}".strip())
        return 1
    print("== sonuç: yazıldı ve geri okundu")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
