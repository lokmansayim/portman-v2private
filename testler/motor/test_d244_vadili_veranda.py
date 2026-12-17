"""D-244 (BK-140; Lokman, 17 Aralık 2026 11:00:56 UTC): "cumbalar her zaman ana çatı ile birleşir yani vadi oluşur".

Beşik ana çatının saçak duvarındaki taşan veranda beşiği ana çatının cumbasıdır; 2 vadiyle ana çatıya girer. Ana çatıdan kopuk veranda
çatısı çizilmez (11:01:14 UTC: "böyle bir şey yok bunu kim üretiyorsa sil"). Kural satırı `kurallar/prefabrik/veranda_catisi.json`.
Hedef onaylı 52 m² ve 55 m² evin cumbalı veranda çatısıdır. Test kuralı taşıyan her evde koşar ve depodaki bütün prefabrik İş Emri'lerini
tarar (D-183 madde 4). Kalkan duvarındaki veranda beşiği (90 m² ev, M-02) ve 63 m² mihenk evi değişmez.
"""
from __future__ import annotations

import copy
import json
from collections import Counter
from pathlib import Path

import pytest

from motor import cati_prefabrik as CP, cephe_gorunus as CG, geometry as G, veranda as VR
from motor.genel import cati_genel

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "veranda_catisi.json").read_text(encoding="utf-8"))
VADI = KURAL["deger"]["vadi_sayisi"]
KOPUK = KURAL["deger"]["kopuk_veranda_catisi"]
TASIYAN = sorted(KURAL["tasiyan_evler"])
HEDEF = sorted(KURAL["hedef_ornekler"])
TARANAN = ("is_emri/*.json", "is_emri/adaylar/*.json", "araclar/paket/girdi/*.json", "testler/motor/veri/*.json",
           "testler/havuz/is_emirleri/*.json")
KALKAN_YANI = ("testler/motor/veri/TK01_r07.json", "testler/motor/veri/TK02.json", "is_emri/adaylar/PA07.json", "is_emri/adaylar/PA51.json")
MIHENK = "araclar/paket/girdi/TK11_r02_rehber.json"


def _oku(yol: str) -> dict | None:
    try:
        ie = json.loads((KOK / yol).read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return ie if isinstance(ie, dict) and isinstance(ie.get("yapi"), dict) and isinstance(ie.get("mahaller"), list) else None


def _vadiler(ie: dict) -> int:
    plan = G.kur(copy.deepcopy(ie))
    ck = cati_genel.cati_kur(CP.cati(plan, ie))
    return Counter(k["tur"] for k in ck["kenarlar"])["vadi"]


def _ayri_veranda_catisi(ie: dict) -> int:
    """Görünüşlerde ana çatıdan ayrı çizilen veranda çatısı parçası (eski kopuk kutu)."""
    plan = G.kur(copy.deepcopy(ie))
    es = G.vadili_veranda(ie)
    return sum(1 for taraf in ("on", "arka", "sol", "sag") for p in VR.gorunus_parcalari(plan, es, taraf) if p["tur"] == "cati")


def test_kural_satiri():
    assert KURAL["durum"] == "onaylı" and VADI == 2 and KOPUK == 0
    assert len(KURAL["soz"]) == 4 and all("Lokman" in s and "UTC" in s for s in KURAL["soz"])
    assert (KOK / KURAL["test"]).exists()
    for yol in TASIYAN + HEDEF:
        assert (KOK / yol).exists(), yol


@pytest.mark.parametrize("yol", TASIYAN)
def test_sacak_duvarindaki_veranda_besigi_vadiyle_girer(yol):
    ie = _oku(yol)
    es = G.vadili_veranda(ie)
    assert es is not ie and ie["cati"].get("tip", "besik") == "besik", "girdi değişmez; eşdeğeri kopyadır"
    assert es["cati"]["tip"] == "besik_cumba" and len(es["cati"]["cumbalar"]) == 1
    assert G.vadili_veranda(es) is es, "iki kez uygulamak sonucu değiştirmez"
    assert _vadiler(ie) == VADI
    assert _ayri_veranda_catisi(ie) == KOPUK
    plan = G.kur(copy.deepcopy(ie))
    for taraf in ("on", "arka", "sol", "sag"):                # dört görünüş çatıyı çizer; veranda uyarısı kalmaz
        assert CG.cati_cizgileri(plan, ie, taraf)["cizgiler"]
    assert not VR.uyarilar(plan, es)


@pytest.mark.parametrize("yol", HEDEF)
def test_hedef_ornekler_aynen(yol):
    ie = _oku(yol)
    assert G.vadili_veranda(ie) is ie
    assert _vadiler(ie) == VADI and _ayri_veranda_catisi(ie) == KOPUK


@pytest.mark.parametrize("yol", KALKAN_YANI + (MIHENK,))
def test_kalkan_duvarindaki_veranda_ve_mihenk_evi_degismez(yol):
    ie = _oku(yol)
    assert G.vadili_veranda(ie) is ie


def test_depo_taramasi_yalniz_tasiyan_evler_degisir():
    degisen = []
    for kalip in TARANAN:
        for p in sorted(KOK.glob(kalip)):
            yol = p.relative_to(KOK).as_posix()
            ie = _oku(yol)
            if ie is None or not isinstance(ie.get("verandalar"), list):
                continue
            if G.vadili_veranda(ie) is not ie:
                degisen.append(yol)
    assert sorted(degisen) == TASIYAN, "saçak duvarında veranda beşiği olan yeni ev kural dosyasının `tasiyan_evler`'ine yazılır"


def test_verandanin_farkli_egimi_acik_hata():
    ie = _oku(TASIYAN[0])
    ie["verandalar"][0]["cati"] = {"tip": "besik", "egim_yuzde": 20}
    with pytest.raises(G.IsEmriHatasi, match="ana çatının cumbasıdır"):
        G.vadili_veranda(ie)


def test_tek_egimli_veranda_aynen():
    ie = _oku(TASIYAN[0])
    ie["verandalar"][0]["cati"] = {"tip": "tek_yon", "egim_yuzde": 10}
    assert G.vadili_veranda(ie) is ie


def test_genis_veranda_kopuk_cati_cizmez_acik_hata():
    """Kapsam dışı (50 m² 2+1): mahyası ana mahyayı aşan veranda. Kuralı yok; Motor kopuk çatı çizmez, açık hata verir."""
    ie = _oku(TASIYAN[0])
    ie["verandalar"][0].update({"bas_cm": 100.0, "bit_cm": 850.0, "derinlik_cm": 125.0})
    plan = G.kur(copy.deepcopy(ie))
    with pytest.raises(CP.PrefabrikCatiHatasi, match="mahyası ana mahyayı aşıyor"):
        CP.cati(plan, ie)
