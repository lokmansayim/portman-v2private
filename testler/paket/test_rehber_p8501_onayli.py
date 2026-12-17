"""85 m² 2+1 katalog evinin (P8501 r07) montaj rehberinin bütünü onaylı hedef örnektir (BK-141, D-247; D-28 madde 2 ve 3, D-183 madde 4).

Lokman, 17 Aralık 2026 19:36:11 UTC: "onaylıyorum". Rehber 21 adım ve bitmiş bina, 578 parçadır.

Hakem:
- Neyle: hedef sayfanın izi `rehber_p8501_85/iz.json` (kayıt aynı klasörde `README.md`).
- Hangi ölçüyle: komutun çıkardığı sayfanın izi hedef sayfanın iziyle aynıdır. Eşik: fark 0.

Girdi `araclar/paket/girdi/P8501_r07_rehber.json`. İz yalnız Lokman'ın onayıyla yeniden alınır (D-02).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "P8501_r07_rehber.json"
HEDEF = Path(__file__).with_name("rehber_p8501_85")


def test_kayit():
    """Hedef örneğin kaydı (D-28 madde 2): girdi, komut, onayın sözü ve saati; sayfa hatası yok."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    assert (a["N"], a["parca"], len(a["parts"]), len(a["adimlar"]), a["hatalar"]) == (21, 578, 578, 22, [])
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ("17 Aralık 2026 19:36:11 UTC", "onaylıyorum", "araclar/paket/girdi/P8501_r07_rehber.json", "D-247",
              "ff39d4aae49fcfef1b27da927ea4893ed902973870ee1173c4d2777dc89cbb4c"):
        assert s in oku, s
    ie = json.loads(IE.read_text(encoding="utf-8"))
    r = ie["rehber"]
    assert (r["surum"], r["bas_makas_omegasi"], r["sacak_saci"], r["ic_bas_makas_omegasi"], r["osb_kalkan_ucu"], r["alin_ucu"], r["kartsiz_parca"],
            r["kose_inisi"]) == ("D-212", "kulak_kesik", "omega_altinda", "yok", "tam", "catiya_gore", "var_olan_kart", "kose_diregi")   # 63 m² 508 parça
    assert (r["cumba_izolasyonu"], r["yavru_makas_ucu"], r["vadi_tepesi"]) == ("on_duvardan", "dereye_kadar", "mahya_altinda")   # 37 m² (D-239)
    assert "YAŞAMA ALANI" in {m["ad"] for m in ie["mahaller"]}
    p180 = [a for a in ie["acikliklar"] if a.get("olcu") == "180x180"]
    assert len(p180) == 2 and all("bolmeler" not in a for a in p180)   # D-238: standart üç bölme


def test_onayli_parcalar_hedefte():
    """Lokman'ın sözleri (D-238, D-241): çelik kapı, 180/180 pencereler, 63 m² düzeltmeleri; parça sayıları hedefteki gibi."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    ad = Counter(p["ad"] for p in a["parts"])
    assert (ad["Prefabrik çelik kapı"], ad["PVC pencere 180/180"], ad["PVC pencere 120/120"]) == (1, 2, 3)
    assert (ad["Makas (baş)"], ad["Makas (orta)"], ad["Yavru makas (çapraz cumba)"]) == (2, 6, 2)
    assert (ad["Metal tahta"], ad["Ters mahya (dere içi)"], ad["Saçak sacı"]) == (4, 2, 8)
    assert ad["60'lık tavan omegası (asma dizme tavan)"] == 20   # D-212


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehberin_butunu_onayli_ornek(tmp_path):
    """Komut (`python -m araclar.paket KP-85 <çıktı> --is-emri araclar/paket/girdi/P8501_r07_rehber.json`) sayfayı yazar; sayfanın izi
    Lokman'ın onayladığı sayfanın iziyle aynıdır (D-247)."""
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["KP-85", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "KP-85"
    html = klasor / "KP-85_montaj_rehberi.html"
    assert html.is_file(), (klasor / "KP-85_bilgi.md").read_text(encoding="utf-8")
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    b = iz.al(html, tmp_path / "iz.json")
    assert a["hatalar"] == [] and b["hatalar"] == []
    for k in ("N", "liste", "ilerleme", "parca"):
        assert a[k] == b[k], k
    fark = [(i, {k: (x[k], y.get(k)) for k in x if x[k] != y.get(k)}) for i, (x, y) in enumerate(zip(a["parts"], b["parts"])) if x != y]
    assert not fark, f"{len(fark)} parça farklı; ilk: {fark[:3]}"
    fark = [(x["i"], k) for x, y in zip(a["adimlar"], b["adimlar"]) for k in x if x[k] != y.get(k)]
    assert not fark, f"adımlarda fark: {fark[:10]}"
    assert a == b                                        # izin bütünü
