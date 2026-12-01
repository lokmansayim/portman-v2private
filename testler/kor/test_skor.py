"""Skor sayısı (BK-101, D-190): düşmez kuralı ve kural satırı. Kaynak liste gerekmez.

Lokman, karar kartı 1 Aralık 2026 12:25:14 UTC: "Tutan satır, düşmez kuralı". Skor = tutan satır ÷ gerçek listenin dolu satırı;
hiçbir evde tutan satır tabanın (`kurallar/liste/skor.json › skor.taban`) altına inmez. Tutan satırların bugünkü Motor'da da tuttuğunu
`test_kor_kiyas.py::test_gerileme_kapisi` denetler; bu test kaydın tabanın altına yazılmasını durdurur.
"""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar import skor as S  # noqa: E402


def test_kural_satiri_tam():
    k = S.kural_oku()
    assert k["durum"] == "karar" and "Tutan satır, düşmez kuralı" in k["kaynak"] and "12:25:14" in k["kaynak"]
    assert k["hedef_sayi"] is None, "hedef sayı Lokman'ın kararıyla girer"
    for alan in ("tanim", "neyle", "esik", "kod", "test"):
        assert k[alan]
    assert (KOK / k["kod"]).is_file() and (KOK / k["test"]).is_file()


def test_her_evin_tabani_var_ve_skor_dusmedi():
    k, evler = S.kural_oku(), S.kayitli()
    skorda = {x["kod"] for x in evler if x["skorda"]}
    assert set(k["taban"]) == skorda, "taban listesi skora giren evlerle aynı olmalı"
    assert S.dusenler(evler, k) == [], "bir evde tutan satır tabanın altında: iş durur, fark tabloyla Lokman'a (D-183 madde 7)"


def test_skora_girmeyen_ev_bilgi_satiridir():
    k, evler = S.kural_oku(), S.kayitli()
    disarida = [x["kod"] for x in evler if not x["skorda"]]
    assert disarida == ["PK-01"] and "PK-01" in k["skora_girmeyen"] and "PK-01" not in k["taban"]
    t, n = S.toplam(evler)
    assert t == sum(x["tutan"] for x in evler if x["kod"] != "PK-01") and n > 0 and t >= sum(k["taban"].values())


def test_dusen_ev_tabloya_cikar():
    k, evler = S.kural_oku(), [dict(x) for x in S.kayitli()]
    ev = next(x for x in evler if x["skorda"])
    ev["tutan"] -= 1
    assert S.dusenler(evler, k) == [{"kural": "Skor düşmez", "girdi": ev["kod"], "beklenen": k["taban"][ev["kod"]], "cikan": ev["tutan"]}]
    assert "| **Toplam** |" in S.tablo_md(evler, k)
