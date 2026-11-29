"""D-180 (İE-43 PR-9): 97 m² 2+1'in (PA-55) ikinci çatısı PA-55-B, paftadaki tek beşik sol yan verandayı da örter. `ana_cati_verandasi`
sol cephede D-177'nin dönüşümünü (`izgara_x: sagdan`) uygular; plan D-177'nin örnek İş Emri'sinden kurulanla aynı (kimlik hariç), liste
tek beşik 12 makas (pafta 12).

Lokman, 28 Kasım 2026 21:17:35 kartı "İkisi de girsin" (D-173); Motor bakımı D-177 (kart 21:24:15).
"""
import copy
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK)); sys.path.insert(0, str(KOK / "araclar" / "hdd_turev"))
from araclar.cati_varyanti_kaydet import cati_uygula  # noqa: E402
from motor import prefabrik_liste as PL  # noqa: E402
import plan_geometri as PG  # noqa: E402

CATI = {"cati": {"tip": "besik", "egim_yuzde": 32.9, "sacak_cm": 30, "topuk_cm": 10, "makas_yonu": "kisa_kenar", "makas_ekseni": "y"},
        "ana_cati_verandasi": {"ad": "VERANDA", "ara_kolon_merkez_cm": [355]}}


def _oku(yol: str) -> dict:
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def _plan(ie: dict) -> dict:
    """Kimlik, çatı ve okuyucu notları dışındaki her şey."""
    p = {k: v for k, v in ie.items() if not k.startswith("_") and k not in ("is_emri_no", "talep", "cati", "varsayimlar")}
    p["yapi"] = {k: v for k, v in ie["yapi"].items() if k != "referans_model"}
    p["acikliklar"] = [{k: v for k, v in a.items() if not k.startswith("_")} for a in ie.get("acikliklar") or []]
    return p


def _d177() -> dict:
    return PG.verandayi_govdeye_al(_oku("testler/motor/veri/BK96_HD217_97m2.json"), _oku("testler/motor/veri/BK96_HD217_geo.json"),
                                   "VERANDA")


def test_donusum_d177_ile_ayni():
    ie = _oku("is_emri/adaylar/PA55.json")
    cati_uygula(ie, copy.deepcopy(CATI))
    assert ie["yapi"]["dizilim"]["izgara_x"] == "sagdan" and ie["dikmeler"] == [[0.0, 350.0]]
    assert _plan(ie) == _plan(_d177())


def test_kayit_ve_liste():
    k = _oku("beyin/veri/cati_varyantlari/PA55.json")
    assert (k["taban"], k["karar"]) == ("PA55", "D-180") and [v["kod"] for v in k["varyantlar"]] == ["PA55B"]
    v = k["varyantlar"][0]
    assert (v["gosterim"], v["durum"], v["kaynak"]["havuz_denetimi"]["sonuc"]) == ("PA-55-B", "gecerli", "geçti")
    sab = _oku("is_emri/" + v["sablon"])
    assert _plan(sab) == _plan(_d177()) and sab["cati"] == CATI["cati"]
    makas = {r["kalem"]: r["adet"] for r in PL.liste(PL.model_motor(copy.deepcopy(sab)))["satirlar"] if r["kalem"].startswith("Makas")}
    assert sum(makas.values()) == 12 and len(makas) == 2                     # tek beşik: 2 baş + 10 orta
    assert "PA-55-B" in (KOK / "KARARLAR" / "D-180.md").read_text(encoding="utf-8")
