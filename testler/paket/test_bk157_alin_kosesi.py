"""BK-157 (D-267): 63 m² rehberinde veranda köşesinde alın sacı.

Lokman, 20 Aralık 2026 05:47:35 UTC (4 resimle): sağ cumbanın sağ kalkanında alın sacı veranda saçağıyla aynı hatta biterken
altından OSB, nem bariyeri ve kısa makas görünüyordu. 06:36:40 UTC (iğneli yorum): "alın sacı burada kırılıyor" (vadi bandının
sonunda basamak). Onay 07:23:35 UTC, kart: "Doğru, koda al ve canlıya kur". Örnek 101 m² evin onaylı köşesi (BK-116).

Geometrinin hakemi onaylı rehber izidir (`rehber_tk11_63_onayli/iz.json`, README › Yeniden alınışlar 13;
`test_rehber_tk11_onayli.py`). Bu dosya anahtarı ve izdeki kart yazılarını tarayıcısız denetler.
"""
import json
from pathlib import Path

from araclar.paket.rehber import veri

KOK = Path(__file__).resolve().parents[2]
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
HEDEF = KOK / "testler" / "paket" / "rehber_tk11_63_onayli" / "iz.json"


def test_anahtar_yalniz_63m2_girdisinde():
    """`rehber.alin_kosesi: "surekli"` anahtarın tek değeridir ve yalnız 63 m² rehber girdisinde yazılıdır (öteki evler ayrı işle)."""
    assert veri.REHBER_ANAHTARLARI["alin_kosesi"] == ("surekli",)
    yazan = sorted(p.name for p in (KOK / "araclar" / "paket" / "girdi").glob("*.json") if '"alin_kosesi"' in p.read_text(encoding="utf-8"))
    assert yazan == ["TK11_r02_rehber.json"]
    assert json.loads(IE.read_text(encoding="utf-8"))["rehber"]["alin_kosesi"] == "surekli"


def test_hedefte_kose_kartlari():
    """Onaylı izde sağ cumba sağ kalkanının (MKS09) alın sacı köşede uzun kalır; saçak altı kolunda "Köşede" satırı vardır.
    Alın sacı ve metal dere adedi değişmedi; parça sayısı D-274'ten beri 510 (önce 508)."""
    a = json.loads(HEDEF.read_text(encoding="utf-8"))
    p = a["parts"]
    assert a["parca"] == 510
    mks09 = [x for x in p if x["ad"] == "Alın sacı" and any(r[0] == "Bu parça" and "(MKS09)" in r[1] for r in x["satir"])]
    assert len(mks09) == 4                                                  # iki yüz × (alın ve üst kıvrımlar + L parçası)
    yazi = [dict(map(tuple, x["satir"])) for x in mks09]
    assert any("köşede alttan uzun kalır, saçak sacının alnını örter; üstü ters mahyanın altında düz kesilir, sonra kalkanın eğimiyle iner, derenin üstünde biter" in y["Bu parça"] for y in yazi)
    assert any("Köşede" in y for y in yazi)
    assert not any("derenin ucu açık kalır" in y["Bu parça"] for y in yazi)
