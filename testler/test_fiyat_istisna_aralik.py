"""D-194 · Kasım 2026 bayi fiyat listesi Aralık 2026'da da geçer (Lokman 1 Aralık 2026 14:08:44 UTC: "evet geçsin"). Aralık dosyası Kasım
dosyasının (D-120) aynısıdır; yalnız ad, karar, geçerlilik ve dayanak farklıdır. Hiçbir fiyat değişmez; Kasım dosyası Aralık'ta yine durur."""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "testler"))

from araclar import crm_fiyat as C  # noqa: E402
from araclar import fiyatla as F  # noqa: E402
from test_crm_fiyat import sahte_anlik  # noqa: E402

KASIM = KOK / "kurallar" / "fiyat" / "istisna" / "2026-11_bayi_listesi.json"
ARALIK = KOK / "kurallar" / "fiyat" / "istisna" / "2026-12_bayi_listesi.json"
FARKLI = {"ad", "karar", "gecerli", "dayanak"}


def test_aralik_dosyasi_kasimin_aynisi():
    K, A = C.oku(KASIM), C.oku(ARALIK)
    assert set(K) == set(A)
    for alan in set(K) - FARKLI:                                   # kod fiyatları, kalemler, atla, kaynak, kural: fark 0
        assert A[alan] == K[alan], alan
    assert A["karar"] == "D-194" and A["gecerli"] == {"bas": "2026-12-01", "bit": "2026-12-31"}
    assert A["dayanak"].startswith(K["dayanak"]) and '"evet geçsin"' in A["dayanak"]
    assert A["kod_fiyatlari"]["MA11"]["fiyat"] == A["kod_fiyatlari"]["MA12"]["fiyat"] == 2892.25


def test_aralik_dosyasi_aralikta_kabul_edilir():
    for gun in (datetime.date(2026, 12, 1), datetime.date(2026, 12, 31)):
        assert C.istisna_oku(ARALIK, gun)["karar"] == "D-194"
    for gun in (datetime.date(2026, 11, 30), datetime.date(2027, 1, 1)):
        with pytest.raises(C.CrmHatasi, match="yalnız CRM"):
            C.istisna_oku(ARALIK, gun)
    with pytest.raises(C.CrmHatasi, match="yalnız CRM"):           # Kasım dosyası Aralık'ta yine durur (D-120)
        C.istisna_oku(KASIM, datetime.date(2026, 12, 1))


def test_aralik_defterinin_fiyatlari_kasimla_ayni(tmp_path):
    E = C.oku(C.ESLEME)
    A = sahte_anlik(E)
    for x in A["data"]:                                            # bugünkü CRM gibi: kutu profil 0 TL
        if x["urunkodu"] in ("MA11", "MA12"):
            x["fiyat"] = 0
    A = C.denetle(A)
    DK = C.istisnali_defter(A, C.istisna_oku(KASIM, datetime.date(2026, 11, 16)), E)
    DA = C.istisnali_defter(A, C.istisna_oku(ARALIK, datetime.date(2026, 12, 1)), E)
    n = 0
    for hat, H in DK["hatlar"].items():
        assert set(H["kalemler"]) == set(DA["hatlar"][hat]["kalemler"]) and H.get("atla") == DA["hatlar"][hat].get("atla")
        for k, g in H["kalemler"].items():
            a = DA["hatlar"][hat]["kalemler"][k]
            assert (a["fiyat"], a["kaynak"], a.get("kdv")) == (g["fiyat"], g["kaynak"], g.get("kdv")), (hat, k)
            n += a["kaynak"] == "ISTISNA"
    assert n > 0 and DA["istisna"]["kod"] == ["MA11", "MA12"]
    g = DA["hatlar"]["prefabrik"]["kalemler"]["Kutu profil (kiriş) 100 × 100 | L 3760"]   # 2.892,25 × 3/4 (D-119)
    assert (g["fiyat"], g["kaynak"], g["istisna"]) == (2169.0, "ISTISNA", "D-194")
    with pytest.raises(SystemExit, match="--crm"):                 # istisna yine yalnız CRM defterine (M-15)
        F.istisnali_defter_sec(None, ARALIK, datetime.date(2026, 12, 1))
