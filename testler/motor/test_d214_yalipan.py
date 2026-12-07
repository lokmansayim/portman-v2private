"""D-214 (BK-119; Lokman, kart 7 Aralık 2026 10:36:31 UTC "Net duvar ÷ 0,40, kalkan hariç"): İş Emri'nin dış cephe kaplaması
Yalıpan ise yükleme listesi Yalıpan sayar: (dış duvar × yükseklik − dış açıklıklar) ÷ 0,40, yukarı. Kalkan, zayiat ve lata yok.
Hakem: aynı dış ölçülü 91 m² evin (2020) gerçek listesi, 200 adet (`veri/D214_yalipan_beklenen.json`)."""
import copy
import json
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
VERI = Path(__file__).resolve().parent / "veri"
B = json.loads((VERI / "D214_yalipan_beklenen.json").read_text(encoding="utf-8"))
IE = json.loads((KOK / B["beklenen"]["girdi"]).read_text(encoding="utf-8"))


def _liste(ie):
    from motor import prefabrik_liste as PL
    return PL.is_emrinden(copy.deepcopy(ie))["satirlar"]


def _yalipan(satirlar):
    return [s for s in satirlar if "alıpan (" in s["kalem"]]


def test_yalipan_satiri_hedefle_ayni():
    b = B["beklenen"]
    y = _yalipan(_liste(IE))
    assert [(s["kalem"], s["olcu"], s["adet"], s["grup"]) for s in y] == [(b["kalem"], b["olcu"], b["adet"], "1004")]
    assert f"= {b['net_yazi']}" in y[0]["formul"]


def test_gercek_listeye_yakin():
    gercek = B["hakem"]["satirlar"]["YALIPAN 20 × 200 × 2500"]
    assert abs(B["beklenen"]["adet"] - gercek) <= 0.05 * gercek


def test_lata_yazilmaz():
    """Lokman, 7 Aralık 2026 10:08 UTC: "Pencere ve köşe latalari hariç"."""
    assert not [s for s in _liste(IE) if "latası" in s["kalem"]]


def test_yalipan_yazmayan_is_emri_aynen():
    ie = copy.deepcopy(IE)
    ie["ozellikler"].pop("Dış Cephe Kaplaması")
    eski, yeni = _liste(ie), _liste(IE)
    assert not _yalipan(eski)
    assert [s for s in yeni if not _yalipan([s])] == eski


def test_kalkan_ya_da_lata_kurali_hata_verir(monkeypatch):
    from motor import prefabrik_liste as PL
    k = PL.kurallari_oku()
    k["prefabrik"]["kurallar"]["yalipan_dis_cephe"]["deger"]["kalkan"] = True
    monkeypatch.setattr(PL, "kurallari_oku", lambda *a, **kw: k)
    with pytest.raises(ValueError, match="D-214"):
        PL.is_emrinden(copy.deepcopy(IE))
