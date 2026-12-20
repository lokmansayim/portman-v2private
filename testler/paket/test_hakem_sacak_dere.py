"""Hakem: rehberli evlerin hepsinde saçak sacı, dere ve köşe birleşimi (İş 1, D-183 madde 4 ve 7).

Ölçen kod `testler/paket/hakem_sacak_dere.py` (sözler ve eşikler orada). Ev listesi `testler/paket/hakem/rehberli_evler.json`.
Kod düzeltmesi yok: bulunan fark ya Lokman'ın kabul ettiği bilinen açıktır (`hakem/bilinen_aciklar.json`) ya da test kırmızıdır.
K5 (iniş sayısı) bilgi satırıdır; hakem değildir (Lokman 30 Kasım 07:03:41: "mühendis inişlerde hata yapmış olabilir").
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hakem_sacak_dere as H  # noqa: E402

BILINEN = json.loads((KOK / "testler/paket/hakem/bilinen_aciklar.json").read_text(encoding="utf-8"))["aciklar"]


def _anahtar(r: dict) -> tuple:
    return (r["kural"], r["ev"], r["yer"])


@pytest.mark.parametrize("ev", H.evler(), ids=lambda e: e.get("kod") or e["ad"])
def test_hakem_sacak_dere(ev):
    d, S = H.veri(ev)
    farklar = [r for r in H.bulgular(ev, d, S) if not r.get("bilgi")]
    bilinen = {_anahtar(b) for b in BILINEN}
    yeni = [r for r in farklar if _anahtar(r) not in bilinen]
    assert not yeni, "\n".join(f"{r['kural']} | {r['ev']} | {r['yer']} | beklenen: {r['beklenen']} | çıkan: {r['cikan']}" for r in yeni)


def test_liste_rehber_sitesini_kapsar():
    """Sitede yayında olan her rehber listede (girdi ve tavan aynı). Hakemin ölçemediği rehber listede değil, `hakem_disi`'ndadır:
    nedeni ve Lokman'ın sözü yazılıdır; sonucu "bilinmiyor"dur (D-183), "doğru" sayılmaz."""
    site = json.loads((KOK / "araclar/paket/site/rehberler.json").read_text(encoding="utf-8"))["rehberler"]
    liste = H.evler()
    girdiler = {(e.get("is_emri") or e.get("veri")) for e in liste}
    disi = json.loads(H.LISTE.read_text(encoding="utf-8")).get("hakem_disi", [])
    for e in disi:
        assert e["is_emri"] not in girdiler and e["neden"] and e["soz"].startswith("Lokman"), e
    for r in site:
        if r.get("rehber"):
            continue   # oyun: başka rehberin sayfası
        assert (r.get("is_emri") or r.get("veri")) in girdiler | {e["is_emri"] for e in disi}, r["klasor"]


def test_saçak_omegası_dudagi():
    """Saçak sacının tırnağı saçak omegasının yukarı kıvrık dudağının içine iner (Lokman 30 Kasım 07:03:41, madde 3). Eşik boyda 0,5 cm.
    BK-109, D-200: dudak mühendis çizimindeki gibi 2 cm'dir (Lokman, 4 Aralık 2026 05:09:45 UTC "geriye kalan tümünü mühendis çizimine uy";
    sac malzeme dosyası; 4 Aralık'a kadar 3 cm, 30° çizildi). Boy kural tablosundan okunur (`kurallar/rehber/sac_parcalari.json ›
    omega_uclari.sacak_dudagi_mm`; açısı ve ezmesi `test_bk109_sac_parcalari.py`'de ölçülür)."""
    from araclar.paket.rehber import sac_sozleri as SS
    boy = SS.parcalar()["omega_uclari"]["deger"]["sacak_dudagi_mm"] / 10
    d = H.dudak()
    assert boy == 2.0 and abs(d["boy"] - boy) <= 0.5, d
