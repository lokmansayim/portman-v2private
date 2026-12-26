"""İE-51 + D-282 · Lokman'ın telefon denemesinin zinciri (26 Aralık 2026 20:29–20:30 İstanbul): plan onay beklerken "form" → [Prefabrik] →
talep formu (tek kat, 1+1, 60 m²) → kayan kart → "Seç: PA-28" → PA-28'in planı. Gerçek Postgres, sahte Graph API; ağ, LLM ve gerçek Motor yok.

Adımların her biri kendi dosyasında denenir; burada denenen aralarındaki geçiştir."""
from __future__ import annotations

import json

import talep_formu as TF
from conftest import NUMARA_A, tek
from test_ie52_konum_isaret_video import bayi, gelir, gidenler, gonderici, isle, meta, plan  # noqa: F401
from test_ie53_menu_album_kisi import ALBUM, dugme, llmsiz, yaz  # noqa: F401

AYAR = {**ALBUM, "kayan_kart": {"acik": True, "taban_url": "https://portman.ornek.invalid/kart"}}


def test_formdan_kayan_karta_karttan_plana(depo, bayi, gonderici, meta, hizli_motor, llmsiz, kanal_dizini):  # noqa: F811
    for kod in ("PA27", "PA28", "PA40"):
        depo.aday_yaz(kod, "gecerli", referans_model=kod, muhendis_kabulu={"kim": "test", "tarih": "2026-12-26", "not": ""})
    (kanal_dizini / "yayin" / "kart").mkdir(parents=True)
    eski = plan(depo, gonderici)["satir"]["is_emri_no"]
    yaz(depo, "Form", AYAR); gonderici()
    dugme(depo, "prefabrik", "wamid.ZINCIR1", AYAR); gonderici()
    form = gidenler(depo)[-1]
    alanlar = {"flow_token": TF.satir_tokeni(form["satir"]), "kat": "1", "oda": "1+1", "alan": "60", "oncelik": "yok", **TF.STANDART}
    gelir(depo, "interactive", {"type": "nfm_reply", "nfm_reply": {"name": "flow", "body": "Sent", "response_json": json.dumps(alanlar)}}, "wamid.ZINCIR2",
          context={"id": form["dis_id"], "from": "1"})
    assert isle(depo, AYAR)["eylem"] == "secenek"
    gonderici()
    kart = gidenler(depo)[-1]
    yuk = meta.gidenler()[-1]["interactive"]
    assert yuk["type"] == "carousel"
    dugmeler = [k["action"]["buttons"][0]["quick_reply"] for k in yuk["action"]["cards"]]
    assert sorted(d["title"] for d in dugmeler) == ["Seç: PA-27", "Seç: PA-28", "Seç: PA-40"]
    assert all(set(k["header"]["image"]) == {"id"} for k in yuk["action"]["cards"])          # resim yüklenmiş kimlikle gider
    [pa28] = [d for d in dugmeler if d["title"] == "Seç: PA-28"]
    gelir(depo, "interactive", {"type": "button_reply", "button_reply": pa28}, "wamid.ZINCIR3", context={"id": kart["dis_id"], "from": "1"})
    r = isle(depo, AYAR)
    assert (r["eylem"], r["gerekce"]) == ("is_emri", "şablon PA28"), r
    d = tek(depo, "SELECT durum FROM konusmalar WHERE gonderen = %s", NUMARA_A)["durum"]
    assert d["asama"] == "onay_bekliyor" and d["son_is_emri"]["is_emri_no"] != eski
