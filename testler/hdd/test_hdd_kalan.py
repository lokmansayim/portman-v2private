"""İE-43 PR-10 (D-201) · disk arşivi ↔ havuz kıyası: kalan listesi depoda durur ve her zaman günceldir.

Lokman, 3 Aralık 2026 05:33:23 UTC: "kendin bir liste yap ya kural koy her seferinde 2 listeyi karşılaştır"."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar import hdd_kalan as K  # noqa: E402


def test_iki_liste_tutarli():
    assert K.hesapla()["_hatalar"] == []


def test_kalan_listesi_guncel():
    """Havuza disk evi girdi ya da çıktıysa liste yenilenir: python3 araclar/hdd_kalan.py kur"""
    assert K.KALAN.read_text(encoding="utf-8") == K.metin(K.hesapla())


def test_her_proje_tek_durumda():
    s = K.hesapla()
    kalan = [k for kodlar in s["kalan"].values() for k in kodlar]
    hepsi = list(s["havuzda"]) + list(s["partide"]) + list(s["elendi"]) + kalan
    assert len(hepsi) == len(set(hepsi)) == s["sayilar"]["proje"] == len(json.loads(K.DIZIN.read_text(encoding="utf-8"))["projeler"])


def test_havuzdaki_disk_evinin_karti_var():
    kartlar = json.loads((KOK / "testler/havuz/hdd_kartlari.json").read_text(encoding="utf-8"))["evler"]
    assert set(K.havuzdakiler()) == set(kartlar)


def test_ad_yok():
    for yol in (K.SINIF, K.PARTILER, K.KALAN):
        metin = yol.read_text(encoding="utf-8")
        assert not re.search(r"PREFABR[İI]K\s+[A-ZÇĞİÖŞÜ]{3,}", metin) and "Müşteri" not in metin
