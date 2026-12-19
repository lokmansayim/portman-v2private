"""BK-147 (D-254): tek panoya sığmayan her pencere üç bölmeli (sabit + açılır orta kanat + sabit); 240 cm ve üstü dört bölmeli.

Lokman, 19 Aralık 2026 05:31:20 UTC, 50 m² evin çatı görselinde 240/180 ön pencereye iğneli yorum: "belki 4-5 kere ön pencerelerin
3 kanat olacağını söyledim ama yinede 2 kanat çiziyorsun bunu acil olarak kalıcı olarak çözelim". 05:36:22 UTC, kartta seçim:
"240 ve üstü dört bölme olsun".

Kök neden: üç bölme yalnız 180/180 ölçüsünün kaydındaydı (D-203); kayıtta bölmesi olmayan her geniş pencere 2 kanatlı kaynak pencere
bloğuyla çiziliyordu. Kural artık ölçüye değil ene bağlı (`kurallar/pencere/pencereler.json › kural.genis_pencere`); test parçayı
taşıyan bütün evlerde koşar (D-183 madde 4)."""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

import pytest

from motor import geometry as G

KOK = Path(__file__).resolve().parents[2]
VT = json.loads((KOK / "kurallar" / "pencere" / "pencereler.json").read_text(encoding="utf-8"))
KAYITTA_BOLMELI = {m["olcu"] for m in VT["modeller"] if m.get("bolmeler")}


def _genis(olcu: str) -> bool:
    return float(olcu.split("x")[0]) + G.PENCERE_PANO_PAYI_CM > G.MOD


def _kuralla_cizilen(ie: dict) -> list[str]:
    """İş Emri'nde genel kuralla bölünen pencerelerin ölçüleri: geniş, kendi bölmesi yok, sürgülü değil, kayıtta bölmesi yok."""
    return [a["olcu"] for a in ie.get("acikliklar", [])
            if a.get("tur") == "pencere" and not a.get("bolmeler") and not a.get("acilis")
            and a["olcu"] not in KAYITTA_BOLMELI and _genis(a["olcu"])]


def _on_dograma(ie: dict) -> list[str]:
    import ezdxf
    from motor import dxf_out
    with tempfile.TemporaryDirectory() as t:
        dxf_out.uret(copy.deepcopy(ie), Path(t), pdf_hatada=False)
        doc = ezdxf.readfile(next(Path(t).glob("*.dxf")))
    return sorted(e.dxf.name for e in doc.modelspace().query("INSERT") if e.dxf.layer == "ON_DOGRAMA")


def test_kural_satiri():
    k = VT["kural"]["genis_pencere"]
    assert [b["tur"] for b in k["deger"]["uc_bolme"]] == ["sabit", "kanat", "sabit"]
    assert [b["tur"] for b in k["deger"]["dort_bolme"]] == ["sabit", "kanat", "kanat", "sabit"] and k["deger"]["dort_bolme_en_cm"] == 240
    assert "05:31:20" in k["kaynak"] and "3 kanat" in k["kaynak"] and "05:36:22" in k["kaynak"] and "240 ve üstü dört bölme olsun" in k["kaynak"]


@pytest.mark.parametrize("olcu", sorted(m["olcu"] for m in VT["modeller"] if m.get("tur") != "vasistas"))
def test_kayittaki_her_pencere(olcu):
    """Kayıttaki her pencere: geniş olan üç eşit bölmeli (ya da kendi kayıtlı bölmesiyle), dar olan bölmesiz."""
    bol = G.PENCERE_BOLMELERI.get(olcu)
    en = G.pencere_kurali(olcu).en
    if not _genis(olcu):
        assert bol is None and olcu not in G.PENCERE_BOLMELERI
        return
    assert bol and olcu in G.PENCERE_BOLMELERI and G.PENCERE_BOLMELERI[olcu] == bol
    assert G.bolmeler_dogrula(copy.deepcopy(bol), en)
    if olcu in KAYITTA_BOLMELI:
        return
    n = 4 if en >= 240 else 3
    assert [b["tur"] for b in bol] == (["sabit", "kanat", "kanat", "sabit"] if n == 4 else ["sabit", "kanat", "sabit"])
    assert all(abs(b["en_cm"] - en / n) < 1e-9 for b in bol)


def test_ornek_olculer():
    assert G.PENCERE_BOLMELERI["240x180"] == [{"tur": "sabit", "en_cm": 60}, {"tur": "kanat", "mentese": "sol", "en_cm": 60},
                                              {"tur": "kanat", "mentese": "sag", "en_cm": 60}, {"tur": "sabit", "en_cm": 60}]   # 50 m² evin ön penceresi (kayıtta olmayan ölçü de)
    assert [b["en_cm"] for b in G.PENCERE_BOLMELERI["200x200"]] == [200 / 3] * 3     # 240'tan dar: üç bölme
    assert [b["en_cm"] for b in G.PENCERE_BOLMELERI["150x190"]] == [50, 50, 50]
    assert G.PENCERE_BOLMELERI["180x180"] == [{"tur": "sabit", "en_cm": 60}, {"tur": "kanat", "mentese": "sol", "en_cm": 60},
                                              {"tur": "sabit", "en_cm": 60}]         # D-203 aynen
    assert G.PENCERE_BOLMELERI.get("120x120") is None and G.PENCERE_BOLMELERI.get("60x40") is None
    assert G.PENCERE_BOLMELERI.get("100x60") is None                                 # vasistas


HAVUZ = sorted(p for p in (KOK / "is_emri" / "adaylar").glob("*.json")
               if _kuralla_cizilen(json.loads(p.read_text(encoding="utf-8"))))


def test_havuzda_genis_pencereli_ev_var():
    assert len(HAVUZ) >= 8


@pytest.mark.parametrize("yol", HAVUZ, ids=lambda p: p.stem)
def test_havuz_evinde_genis_pencere_uc_bolmeli(yol):
    """Parçayı taşıyan her havuz evinde: genel kuralla çizilen her pencere görünüşte kendi ölçüsünün üç bölmeli bloğuyla."""
    ie = json.loads(yol.read_text(encoding="utf-8"))
    adlar = _on_dograma(ie)
    for olcu in set(_kuralla_cizilen(ie)):
        assert adlar.count(f"on-pencere-{olcu}") == _kuralla_cizilen(ie).count(olcu), (yol.name, olcu, adlar)


def test_surgulu_aynen_kendi_bolmesi_gecerli():
    """`acilis: surgulu` sürgülü kalır (showroom evi: bir 240/200 dört bölmeli, bir 240/200 sürgülü); İş Emri'nin kendi bölmesi
    geçerlidir (85 m² katalog evi r06: 46 + 88 + 46)."""
    ie = json.loads((KOK / "testler" / "motor" / "veri" / "BK124_TK18_r12_secenek3_is_emri.json").read_text(encoding="utf-8"))
    assert sum(a["olcu"] == "240x200" for a in ie["acikliklar"]) == 2
    assert sum(a.startswith("on-pencere-240x200") for a in _on_dograma(ie)) == 1        # sürgülü olan bölmeli blokla çizilmez
    ie = json.loads((KOK / "is_emri" / "P8501_r06.json").read_text(encoding="utf-8"))
    assert _on_dograma(ie).count("on-pencere-180x180-k46sa-s88-k46so") == 2


def test_rehber_ayni_sozlukten_okur():
    kaynak = (KOK / "araclar" / "paket" / "rehber" / "veri.py").read_text(encoding="utf-8")
    assert 'G.PENCERE_BOLMELERI.get(A["olcu"])' in kaynak
