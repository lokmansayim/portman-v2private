"""BK-113 · Rehber, dikdörtgen gövdede "ana çatı + paralel cumba" çatısını kurar (mahya y yönünde; 71 m² 2+1, disk arşivi HD-004).

Çatı girintili gövdenin koduyla x ↔ y aynasında kurulur (`girinti.py`, `eksen.py`); verandanın tek eğimli paneli 54 m² evin onaylı
parçalarıyla çizilir (BK-106, D-198). Bu test hedef örnek DEĞİLDİR: Lokman rehberi henüz onaylamadı (girdi taslaktır). Yalnız kod yolunun
çalıştığını ve yön sözlerinin evin gerçek yönünde olduğunu denetler. Onaydan sonra hedef örnek ayrı testle dondurulur (D-183 madde 4).
"""
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "HD004_r01_rehber_taslak.json"


def test_paralel_cumbali_cati_kurulur(tmp_path):
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["HD-04", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "HD-04"
    html = klasor / "HD-04_montaj_rehberi.html"
    assert html.is_file(), (klasor / "HD-04_bilgi.md").read_text(encoding="utf-8")
    b = iz.al(html, tmp_path / "iz.json")
    assert b["hatalar"] == []
    assert b["N"] == 20
    metin = html.read_text(encoding="utf-8")
    for s in ("ön cumba ön kalkanı (MKS01)", "ana çatı ön kalkanı (MKS02)", "ana çatı arka kalkanı (MKS08)",
              "Saçaklar: ana çatı ve ön cumba sol, ön cumba sağ, ana çatı sağ", "duvar üstünün 20 cm altıdır", "Yatak odası 1"):
        assert s in metin, s
    for s in ("girintili", "sol cumba ön", "ana çatı sol kalkanı", "ana çatı sağ kalkanı"):
        assert s not in metin, s
    ad = [p["ad"] for p in b["parts"]] if b["parts"] and "ad" in b["parts"][0] else []
    if ad:                                               # 3 kalkan: her eğik kenarda baş makas Z'si ve alın sacı
        assert sum(a == "Alın sacı" for a in ad) >= 6
