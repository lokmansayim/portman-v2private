"""D-217 / BK-122 (Lokman, 7 Aralık 2026 13:03:17 UTC, TK-18 ön onay çizimine iğneli yorum): "yazıları her zaman pencereleri
ortalayarak koy". Ölçeklenen pencerede (BK-13; 240/120, 59/170, 105/170 …) ölçü yazısının ortası pencere sembolünün ortasında.
Eskiden 240/120'de yazı pencerenin bir ucuna 47 cm kayıyordu. Bugünkü üç ölçünün (120/120, 120/180, 60/40) yazısı kaynak bloktaki
yerinde kalır (bayt bayt)."""
from __future__ import annotations
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from motor import geometry as G  # noqa: E402

ALTIN = ROOT / "is_emri" / "P6001_2plus1_6x6.json"
TOLERANS_CM = 3.5          # kaynak blokta yazı ortası pencere ortasından 120x120'de 1,8 cm, 60x40'ta 3,4 cm; ölçeklenen pencerede bu fark aynen kalır


def _cizici():
    from motor import dxf_out
    from motor.katalog import Katalog
    return dxf_out.Cizici(G.kur(json.loads(ALTIN.read_text(encoding="utf-8"))), Katalog())


@pytest.mark.parametrize("olcu", ["240x120", "247x120", "59x170", "105x170", "60x60", "100x120", "150x140", "180x180", "45x180"])
def test_yazi_pencerenin_ortasinda(olcu):
    from ezdxf import bbox
    c = _cizici()
    blk = c.doc.blocks.get(c._pencere_blok(olcu)[2])
    sembol = bbox.extents([e for e in blk if e.dxftype() != "TEXT"])
    yazi = c.doc.blocks.get(c._pencere_blok(olcu)[2]).query("TEXT")[0]
    en = c.yazi_eni(yazi.dxf.text, yazi.dxf.height)
    yon = 1.0 if abs(yazi.dxf.rotation - 90.0) < 1e-6 else -1.0
    yazi_orta = yazi.dxf.insert[1] + yon * en / 2.0
    sembol_orta = (sembol.extmin.y + sembol.extmax.y) / 2.0
    assert abs(yazi_orta - sembol_orta) <= TOLERANS_CM, (olcu, yazi_orta, sembol_orta)


def test_bugunku_uc_olcu_yerinde():
    import ezdxf
    from motor import dxf_out
    c = _cizici()
    src = ezdxf.readfile(dxf_out.REF_DXF)
    for olcu, (ad, _, _) in dxf_out.PENCERE_KAYNAK.items():
        c._pencere_blok(olcu)
        a = [tuple(e.dxf.insert) for e in src.blocks.get(ad) if e.dxftype() == "TEXT"]
        b = [tuple(e.dxf.insert) for e in c.doc.blocks.get(ad) if e.dxftype() == "TEXT"]
        assert a == b, olcu
