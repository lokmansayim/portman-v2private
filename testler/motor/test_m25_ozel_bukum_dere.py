"""M-25 (D-260; Lokman, 19 Aralık 2026 18:17:13 UTC: "özel büküm dere sacını şimdi mühürle"): parapetli çatının gizli deresinin kesiti.
Kesit sözleri: 18:11:30 (1. parça toplam 100 cm, 2. parça toplam 50 cm, sac 100 × 200), 18:13:51 "burayı 15 yap" (makas üstü),
18:14:00 "burayı 43 olsun" (parapet yüzü), 18:14:51 "süpersin aynen bu" (eskiz r04); 18:34:45 "önce aşık geliyor sonra özel büküm
dere geliyor yani yükseklik 1 tık daha artacak", kart 18:36:36 "A: 11 + 24 + 22 + 43" (eskiz r05), kart 18:41:13 "Evet, yeni kesitle mühürle".
Sac kalınlığı: 20 Aralık 2026 06:08:46 UTC "Özel büküm dere yi 1,5mm kalınlığa çıkar", kart 06:09:52 UTC "Evet, 1,5 mm ile mühürle".

1. parça 100 cm: aşıkların üstünde eğimde 11 + makas ucunda yukarı 24 + taban 22 + parapet yüzünde 43.
2. parça 50 cm: parapet yüzünde 45 (3 bindirme + 42) + parapetin üstünde 5. Sac 1,5 mm galvaniz, 100 × 200 cm.
Mühürde olmayanlar: parça boyu, uç uca bindirme, adet, iniş, köşe birleşimi, fiyat; makas, panel ve parapet satırları.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from motor import prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "parapet.json").read_text(encoding="utf-8"))
DERE = KURAL["ozel_bukum_dere"]
GIRDI = KOK / "testler" / "motor" / "veri" / "D260_parapet_ofis.json"


def test_kesit():
    d = DERE["deger"]
    assert d["parca_1_acinim_cm"] == [11.0, 24.0, 22.0, 43.0] and sum(d["parca_1_acinim_cm"]) == 100.0
    assert d["parca_2_acinim_cm"] == [45.0, 5.0] and sum(d["parca_2_acinim_cm"]) == 50.0
    assert (d["sac_mm"], d["sac_cm"], d["parcalar_arasi_bindirme_cm"], d["parapet_yuzu_cm"]) == (1.5, [100.0, 200.0], 3.0, 82.0)
    assert d["parca_1_acinim_cm"][2] == KURAL["deger"]["dere_boslugu_cm"]            # taban = gizli dere boşluğu (22)
    assert d["parca_1_acinim_cm"][3] + d["parca_2_acinim_cm"][0] >= d["parapet_yuzu_cm"] + d["parcalar_arasi_bindirme_cm"]


def test_soz_ve_muhur():
    soz = " ".join(DERE["soz"])
    assert DERE["muhur"] == "M-25" and "özel büküm dere sacını şimdi mühürle" in soz and "Evet, yeni kesitle mühürle" in soz
    assert "Evet, 1,5 mm ile mühürle" in soz


def test_listede_kesit():
    """Parçayı taşıyan ev (46 m² ofis): iki satır, açınım 1000 ve 500 mm, 1,5 mm galvaniz."""
    satir = [r for r in PL.is_emrinden(copy.deepcopy(json.loads(GIRDI.read_text(encoding="utf-8"))))["satirlar"]
             if r["kalem"].startswith("Özel büküm dere")]
    assert [(r["kalem"], r["olcu"].split(" × ")[0]) for r in satir] == [
        ("Özel büküm dere · 1. parça (1,5 mm galvaniz)", "açınım 1000"), ("Özel büküm dere · 2. parça (1,5 mm galvaniz)", "açınım 500")]
