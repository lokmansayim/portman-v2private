"""46 m² ofisin (Eren Aykut showroom, TK-22) parapetli kırma çatılı montaj rehberinin bütünü onaylı hedef örnektir (BK-156, D-266; D-28 madde 2
ve 3, D-183 madde 4).

Lokman, 20 Aralık 2026 06:51:29 UTC, kart: "Onaylıyorum, hedef olsun". Rehber 15 montaj adımı, 16. adım katmanlı 3B ve bitmiş bina, 208 parçadır.

Hakem:
- Neyle: hedef sayfanın izi `rehber_tk22_46/iz.json` (kayıt aynı klasörde `README.md`).
- Hangi ölçüyle: komutun çıkardığı sayfanın izi hedef sayfanın iziyle aynıdır. Eşik: fark 0.

Girdi `araclar/paket/girdi/TK22_r02_rehber.json`. İz yalnız Lokman'ın onayıyla yeniden alınır (D-02).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK22_r02_rehber.json"
HEDEF = Path(__file__).with_name("rehber_tk22_46")


def test_kayit():
    """Hedef örneğin kaydı (D-28 madde 2): girdi, komut, onayın sözü ve saati; sayfa hatası yok."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    assert (a["N"], a["parca"], len(a["parts"]), len(a["adimlar"]), a["hatalar"]) == (16, 208, 208, 17, [])
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ("20 Aralık 2026 06:51:29 UTC", "Onaylıyorum, hedef olsun", "araclar/paket/girdi/TK22_r02_rehber.json", "D-266",
              "f93761d3d0f5d50950195dc0771caee9d7af9aab87975effea1d7d8f8183b9de"):
        assert s in oku, s
    ie = json.loads(IE.read_text(encoding="utf-8"))
    assert ie["cati"]["tip"] == "kirma" and ie["cati"]["parapet"]


def test_onayli_parcalar_hedefte():
    """Lokman'ın 19 ve 20 Aralık 2026 sözleri (D-266): çatının karkası üretim dosyasından; aşık, iki parça dere, 4 iniş; örtü yok; 16. adım
    katmanlı 3B (16 katman, aşık katmanı var)."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    ad = Counter(p["ad"] for p in a["parts"])
    assert (ad["Makas (tam)"], ad["Makas (kesik)"], ad["Kısa makas"], ad["Çapraz makas"]) == (4, 2, 6, 4)
    assert (ad["Tavan paneli"], ad["Tavan paneli (üçgen köşe)"], ad["Çatı paneli (üçgen)"], ad["Parapet çerçevesi"]) == (9, 8, 4, 6)
    assert (ad["Aşık (omega)"], ad["Özel büküm dere · 1. parça"], ad["Özel büküm dere · 2. parça"], ad["İniş borusu (70 mm PVC)"]) == (22, 4, 4, 4)
    assert not [k for k in ad if k.startswith(("OSB", "Bitüm", "Yaprak shingle", "Trapez", "Tavan omegası", "Çatı izolasyonu"))]
    son = a["adimlar"][16]
    assert son["t"] == "Katmanlar (3B)" and son["head"] == "Katman · adet"
    kat = re.findall(r'aria-label="([^"]+)"', son["satirlar"])
    assert len(kat) == 16 and "Aşık" in kat and "Kesik makas" in kat and 'data-kat="0" checked' in son["satirlar"]


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehberin_butunu_onayli_ornek(tmp_path):
    """Komut (`python -m araclar.paket TK-22 <çıktı> --is-emri araclar/paket/girdi/TK22_r02_rehber.json`) sayfayı yazar; sayfanın izi
    Lokman'ın onayladığı sayfanın iziyle aynıdır (D-266)."""
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["TK-22", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "TK-22"
    html = klasor / "TK-22_montaj_rehberi.html"
    assert html.is_file(), (klasor / "TK-22_bilgi.md").read_text(encoding="utf-8")
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    b = iz.al(html, tmp_path / "iz.json")
    assert a["hatalar"] == [] and b["hatalar"] == []
    for k in ("N", "liste", "ilerleme", "parca"):
        assert a[k] == b[k], k
    fark = [(i, {k: (x[k], y.get(k)) for k in x if x[k] != y.get(k)}) for i, (x, y) in enumerate(zip(a["parts"], b["parts"])) if x != y]
    assert not fark, f"{len(fark)} parça farklı; ilk: {fark[:3]}"
    fark = [(x["i"], k) for x, y in zip(a["adimlar"], b["adimlar"]) for k in x if x[k] != y.get(k)]
    assert not fark, f"adımlarda fark: {fark[:10]}"
    assert a == b                                        # izin bütünü
