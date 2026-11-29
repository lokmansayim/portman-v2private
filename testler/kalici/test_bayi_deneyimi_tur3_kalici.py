"""Bayi deneyimi tur 3 (BK-94) · kalıcı akışta "pdf açılmıyor" (S19). Canlı deneme 29 Kasım 2026 13:13: plan gittikten sonra
"pdf açılmıyor" yazan bayiye "dosyanızı bulamadım" gitti; kalıcı akış her mesajı yeni hazırlık klasörüne yazar, önceki planın
dosyaları projects/'tedir. Gerçek Postgres, kayıtlı LLM çıkarımı, sahte WhatsApp, hızlı Motor.
"""
from __future__ import annotations

import json

import pytest
from conftest import AYAR, mesaj, sahte_uret, sorgu, talep

import kalici


@pytest.fixture
def motor_manifestli(monkeypatch):
    """Hızlı Motor + gerçek Motor gibi manifest.json (dxf_out.uret yazar; yeniden gönderim PDF'i oradan bulur) ve plan_bayi.png."""
    from motor import dxf_out

    def uret(ie, hedef, *a, **k):
        m = sahte_uret(ie, hedef, *a, **k)
        (hedef / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
        return m
    monkeypatch.setattr(dxf_out, "uret", uret)

KATMAN = {**AYAR, "mesaj_katmani": True}


def isle_hepsi(depo, ayar=KATMAN) -> list[dict]:
    out = []
    while (r := kalici.bir_is(depo, ayar, "test-isleyici")) is not None:
        out.append(r)
    return out


def bayiye(depo, mesaj_id: str) -> list[dict]:
    return [x for x in sorgu(depo, "SELECT alici, kind, satir FROM giden WHERE mesaj_id = %s ORDER BY sira", mesaj_id)
            if x["alici"] != "PATRON"]


def test_pdf_acilmiyor_onceki_plan_yeniden_gider(depo, wa, motor_manifestli):
    depo.mesaj_kaydet(mesaj("P6001", talep(ozet="P6001", katalog_kodu="P6001")))
    [r1] = isle_hepsi(depo)
    assert r1["eylem"] == "is_emri"
    kalici.gonder(depo, wa)
    ilk = [x for x in bayiye(depo, r1["mesaj_id"]) if x["kind"] == "document"]
    depo.mesaj_kaydet(mesaj("pdf açılmıyor", talep("diger", "PDF dosyasının açılmadığını söylüyorsunuz.")))
    [r2] = isle_hepsi(depo)
    assert r2["eylem"] == "cevapla" and r2["gerekce"] == "plan yeniden gönderildi", r2
    kalici.gonder(depo, wa)
    satirlar = bayiye(depo, r2["mesaj_id"])
    assert [x["kind"] for x in satirlar][-1] == "document" and len(satirlar) == 2, satirlar
    assert "bulamadım" not in str(satirlar)
    assert satirlar[1]["satir"]["sha256"] == ilk[0]["satir"]["sha256"]
    assert [x["rev"] for x in sorgu(depo, "SELECT rev FROM revizyonlar ORDER BY rev")] == [1]
