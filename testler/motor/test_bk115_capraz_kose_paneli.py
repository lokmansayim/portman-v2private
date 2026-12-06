"""BK-115 (D-209): girintili gövdenin beşiğinde çapraz cumba ve köşeyi dönen veranda paneli.

Hakem (Lokman, kart 5 Aralık 2026 21:55:41 UTC "Evet, bu hakemle yaz"): Yakup Toyran 101 m² (2020) onaylı kat planı
(kart 21:36:35 "Evet, kat planı doğru"), onaylı çatı eskizi (kart 21:53:23 "Evet, eskiz doğru") ve 2020 yükleme listesi:
ana makas 10, sağ cumba 2, çapraz cumba 2, kubbe 3, veranda paneli 2 (köşede çapraz birleşim), kolon 4.
Anahtarsız İş Emri aynen eski yoldan gider (referans zinciri ve mihenk taşı 63 m²).
"""
import copy
import json
import re
from pathlib import Path

import pytest

from motor import ifc_uret
from motor import prefabrik_liste as L
from motor.cati_prefabrik import PrefabrikCatiHatasi

IE = json.loads((Path(__file__).parent / "veri" / "YT101_bk115_is_emri.json").read_text(encoding="utf-8"))


def _satirlar(ie):
    return L.liste(L.model_motor(ie))["satirlar"]


def _adet(satirlar, desen):
    return sum(s["adet"] for s in satirlar if re.search(desen, s.get("kalem", "")))


def test_hakem_adetleri():
    s = _satirlar(IE)
    assert _adet(s, r"^Makas \(baş\) · ana çatı") == 2
    assert _adet(s, r"^Makas \(orta\) · ana çatı") == 8
    assert _adet(s, r"^Cumba makası · sağ cumba") == 2
    # 2 cumba makası + 1 yavru makas (Lokman, kart 6 Aralık 2026 07:42:46 UTC "Evet, yavru makas ekle"; 07:43:13 UTC "aynı kerimoğlu
    # 53 m² deki gibi yap"; 07:43:17 UTC "aynı makası koysanda olur"): 53 m² evdeki gibi liste üçünü aynı boyla yazar. 2020 listesi 2.
    assert _adet(s, r"^Yavru makas · ön çapraz cumba") == 3
    assert _adet(s, r"^Kubbe makası") == 3
    assert _adet(s, r"^Çatı paneli \(hafif çelik\) · VERANDA") == 2
    # Lokman, kart 6 Aralık 2026 05:12:54 UTC "4 kolon, saçak 30 cm": ön ortada ve sağ cumba köşesinde İş Emri `dikmeler`
    assert _adet(s, r"^Özel kutu profil \(kolon\)") == 4


def test_kose_paneli_geometrisi():
    cs = ifc_uret.hazirla(copy.deepcopy(IE))["cati_serit"]
    assert [p["rol"] for p in cs["parcalar"]] == ["ana", "cumba", "capraz"]
    m1, m2 = cs["mahal_catilari"]
    assert m1["kutu"] == pytest.approx((441.25, 0, 1202.25, 217.5))
    assert m2["kutu"] == pytest.approx((1076.75, 0, 1202.25, 468.5))
    assert m1["egim"] == pytest.approx(0.10)
    assert m1["alt_kot"] == pytest.approx(m2["alt_kot"])                 # iki kolun alt kenarı aynı kotta
    assert m1["kose"]["oteki"] == m2["ad"] and m2["kose"]["oteki"] == m1["ad"]


def test_anahtarsiz_ayni():
    ie = copy.deepcopy(IE)
    for k in ("capraz_cumbalar", "mahal_catilari", "cumba_ic_makasi"):
        ie["cati"].pop(k, None)
    s = _satirlar(ie)
    assert _adet(s, r"^Yavru makas") == 0 and _adet(s, r"^Çatı paneli \(hafif çelik\)") == 0


def test_kollar_yalniz_kose_panelinde():
    ie = copy.deepcopy(IE)
    ie["cati"]["mahal_catilari"][0]["tip"] = "tek_yon"
    with pytest.raises(PrefabrikCatiHatasi, match="kollar"):
        ifc_uret.hazirla(ie)


def test_capraz_kalkan_yuzunde_hata():
    ie = copy.deepcopy(IE)
    ie["cati"]["capraz_cumbalar"][0]["cephe"] = "sol"
    with pytest.raises(PrefabrikCatiHatasi):
        ifc_uret.hazirla(ie)
