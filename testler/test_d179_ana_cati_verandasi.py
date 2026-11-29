"""D-179 (İE-43 PR-9): çatı seçeneği ana çatının taşan verandayı da örttüğü hâli yazabilir (`ana_cati_verandasi`). 67 m² 2+1'in (PA-51)
ikinci çatısı PA-51-K, paftadaki dörtomuz: seçeneğin İş Emri'si D-166'nın hedef örneğiyle aynı (kimlik hariç).

Lokman, 28 Kasım 2026 10:40:38 kartı "İkisi de girsin" (D-165); Motor bakımı D-166 (kart 10:46:26).
"""
import copy
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from araclar.cati_varyanti_kaydet import cati_uygula  # noqa: E402

KIMLIK = ("is_emri_no", "talep")
CATI = {"cati": {"tip": "kirma", "egim_yuzde": 32.9, "sacak_cm": 30, "topuk_cm": 10, "makas_yonu": "kisa_kenar", "makas_ekseni": "x"},
        "ana_cati_verandasi": {"ad": "VERANDA", "ara_kolon_merkez_cm": [355]}}


def _oku(yol: str) -> dict:
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def _kimliksiz(ie: dict) -> dict:
    ie = {k: v for k, v in ie.items() if k not in KIMLIK}
    ie["yapi"] = {k: v for k, v in ie["yapi"].items() if k != "referans_model"}
    return ie


def test_donusum_d166_hedefiyle_ayni():
    ie = _oku("testler/havuz/is_emirleri/HD259.json")
    cati_uygula(ie, copy.deepcopy(CATI))
    assert _kimliksiz(ie) == _kimliksiz(_oku("testler/motor/veri/D166_dortomuz_67m2.json"))


def test_kayit():
    k = _oku("beyin/veri/cati_varyantlari/PA51.json")
    assert (k["taban"], k["karar"]) == ("PA51", "D-179") and [v["kod"] for v in k["varyantlar"]] == ["PA51K"]
    v = k["varyantlar"][0]
    assert (v["gosterim"], v["durum"], v["kaynak"]["havuz_denetimi"]["sonuc"]) == ("PA-51-K", "gecerli", "geçti")
    sab = _oku("is_emri/" + v["sablon"])
    assert _kimliksiz(sab) == _kimliksiz(_oku("testler/motor/veri/D166_dortomuz_67m2.json"))
    assert "PA-51-K" in (KOK / "KARARLAR" / "D-179.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("bozuk", [{"ana_cati_verandasi": {"ad": "VERANDA"}},                       # cati yok
                                   {**CATI, "ana_cati_verandasi": {"ad": "YOK"}},                       # veranda yok
                                   {**CATI, "ana_cati_verandasi": {"ad": "VERANDA", "x": 1}}])         # bilinmeyen anahtar
def test_hatali_giris(bozuk):
    with pytest.raises(SystemExit):
        cati_uygula(_oku("testler/havuz/is_emirleri/HD259.json"), copy.deepcopy(bozuk))
