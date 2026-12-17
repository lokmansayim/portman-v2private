"""Havuz evlerinin yapı kimliği (derin katman): `araclar/havuz_kimlik.py`, `beyin/yapi_kimligi.is_emrinden`.

Hakem (Lokman, 17 Aralık 2026 10:59:23 UTC kartı "Onaylıyorum, bu iki ölçü"; D-183):
- havuzdaki her ev kimlik alır (66 evin 66'sı; yeni ev de);
- her odanın alanı havuz kaydındaki alanla 0,1 m² içinde;
- her kapı İş Emri'nde yazdığı iki odayı bağlar; her pencere bir odaya bağlıdır;
- her odaya girişten ulaşılır.
Lokman'ın tabloda görüp kabul ettiği fark `testler/havuz/kimlik_bilinen_acik.json`'dadır (D-183 madde 7); her satır onun sözünü ve
saatini taşır, fark kapanınca satır kalkar. Tablo (`testler/havuz/yapi_kimlikleri.json`) koddan yeniden üretilir ve dosyayla aynıdır."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar import havuz_kimlik as HK  # noqa: E402
from beyin import yapi_kimligi as YK  # noqa: E402

KAYITLAR = {k["kod"]: k for k in HK.kayitlar()}
_ONBELLEK: dict[str, dict] = {}


def _kimlik(kod: str) -> dict:
    if kod not in _ONBELLEK:
        _ONBELLEK[kod] = HK.kimlik(KAYITLAR[kod])
    return _ONBELLEK[kod]


def test_havuzda_ev_var():
    assert len(KAYITLAR) >= 66


@pytest.mark.parametrize("kod", sorted(KAYITLAR))
def test_havuz_evi_kimlik_alir_ve_kayitla_ayni(kod):
    kayit = KAYITLAR[kod]
    k = _kimlik(kod)
    assert k["sema"] == YK.SEMA
    bilinen = HK.bilinen_aciklar()
    fark = [f for f in HK.hakem(kayit, k, HK.girdi(kayit)[1]) if not HK._bilinen_mi(f, bilinen)]
    assert not fark, fark


def test_bilinen_acik_lokmanin_soziyle_ve_hala_acik():
    bilinen = HK.bilinen_aciklar()
    for b in bilinen:
        assert b.get("soz") and b.get("saat") and b.get("kural") and b.get("yer"), b
        kod = b["yer"].split(" · ")[0]
        farklar = HK.hakem(KAYITLAR[kod], _kimlik(kod), HK.girdi(KAYITLAR[kod])[1])
        assert any(f["kural"] == b["kural"] and f["yer"] == b["yer"] for f in farklar), f"kapanmış açık listede duruyor: {b}"


def test_tablo_koddan_ve_guncel():
    assert HK.TABLO.read_text(encoding="utf-8") == HK.tablo_metni(HK.tablo())
    t = json.loads(HK.TABLO.read_text(encoding="utf-8"))
    assert t["ev"] == len(KAYITLAR) and [e["kod"] for e in t["evler"]] == sorted(KAYITLAR)


def test_prefabrik_alan_ve_brut_motordan():
    """63 m² plan (PA-09): oda alanları ve brüt havuz kaydındakiyle aynı sayı (aynı kod üretir, D-28 madde 1)."""
    kayit = KAYITLAR["PA09"]
    k = _kimlik("PA09")
    assert k["kaynak"]["tur"] == "prefabrik_is_emri" and k["kaynak"]["alan_olcusu"] == "motor_net"
    assert {m["ad"]: m["alan_m2"] for m in k["anlamsal"]["mahaller"]} == kayit["ozet"]["odalar"]
    assert k["anlamsal"]["oturum_m2"] == kayit["ozet"]["brut_m2"]
    assert k["anlamsal"]["oda_programi"] == kayit["oda_programi"]
    assert k["topolojik"]["ulasilamayan"] == [] and k["topolojik"]["eslesmeyen_acikliklar"] == []


def test_tasan_veranda_kimlikte():
    """Gövdeden taşan teras (İş Emri'nde `verandalar`) kimlikte veranda sınıfında bir mahaldir ve dışa açıktır."""
    k = _kimlik("PA22")
    ver = {m["ad"] for m in k["anlamsal"]["mahaller"] if m["sinif"] == "veranda"}
    assert {"ÖN TERAS", "ARKA TERAS"} <= ver
    assert all(d["derinlik"] is not None for d in k["topolojik"]["dugumler"])


def test_eski_bicim_is_emri_eski_yoldan():
    """`konum_pano` yazan eski biçim İş Emri `plan_adaptor.prefabrik_oku` ile okunmaya devam eder (yeni yol yalnız `konum_cm`'de)."""
    ie = {"yapi": {"grid": {"x_pano": 2, "y_pano": 1}}, "mahaller": [{"ad": "A", "tur": "salon", "konum_pano": [[0, 0, 2, 1]]}]}
    assert YK.kaynak(ie)["sema"] == "portman.plan/0.1"
    yeni = json.loads((KOK / "is_emri" / "adaylar" / "PA09.json").read_text(encoding="utf-8"))
    assert YK.kaynak(yeni)["sema"] == YK.IS_EMRI_PLANI


def test_komut_gorsel(tmp_path):
    assert HK.main(["tam", str(tmp_path), "PA09"]) == 0
    assert (tmp_path / "PA09_kimlik.png").stat().st_size > 10_000
    assert json.loads((tmp_path / "PA09_kimlik.json").read_text(encoding="utf-8"))["kod"] == "PA-09"
