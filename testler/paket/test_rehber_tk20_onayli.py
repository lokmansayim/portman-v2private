"""37 m² 1+1 evin (Eren Aykut, TK-20) montaj rehberinin bütünü onaylı hedef örnektir (BK-136, D-239; D-28 madde 2 ve 3, D-183 madde 4).

Lokman, 16 Aralık 2026 20:03:41 UTC: "onaylıyorum". Rehber 19 adım ve bitmiş bina, 354 parçadır.

Hakem:
- Neyle: hedef sayfanın izi `rehber_tk20_37/iz.json` (kayıt aynı klasörde `README.md`).
- Hangi ölçüyle: komutun çıkardığı sayfanın izi hedef sayfanın iziyle aynıdır. Eşik: fark 0.

Girdi `araclar/paket/girdi/TK20_r04_rehber.json`. İz yalnız Lokman'ın onayıyla yeniden alınır (D-02).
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

IE = KOK / "araclar" / "paket" / "girdi" / "TK20_r04_rehber.json"
HEDEF = Path(__file__).with_name("rehber_tk20_37")
IZO = "Çatı izolasyonu · 10 cm rulo cam yünü"


def test_kayit():
    """Hedef örneğin kaydı (D-28 madde 2): girdi, komut, onayın sözü ve saati; sayfa hatası yok."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    assert (a["N"], a["parca"], len(a["parts"]), len(a["adimlar"]), a["hatalar"]) == (19, 354, 354, 20, [])
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ("16 Aralık 2026 20:03:41 UTC", "onaylıyorum", "araclar/paket/girdi/TK20_r04_rehber.json", "D-239",
              "c30473d06d345cd53cce144b805b18f2cf1f7c24bcf7b9d3235691481a840754",
              "28df550b8b124f812033f80da0b49301e258a2c2bedb429a2a271d977e98466c"):
        assert s in oku, s
    r = json.loads(IE.read_text(encoding="utf-8"))["rehber"]
    assert (r["surum"], r["bas_makas_omegasi"], r["sacak_saci"], r["ic_bas_makas_omegasi"], r["osb_kalkan_ucu"], r["alin_ucu"], r["kartsiz_parca"],
            r["kose_inisi"]) == ("D-212", "kulak_kesik", "omega_altinda", "yok", "tam", "catiya_gore", "var_olan_kart", "kose_diregi")   # 63 m² 508 parça
    assert (r["cumba_izolasyonu"], r["yavru_makas_ucu"], r["vadi_tepesi"], r["adim"]["veranda"]["aralik"]) == ("on_duvardan", "dereye_kadar",
                                                                                                             "mahya_altinda", 0.8)
    assert "makas" not in r                          # üretim makas çizimi yok


def test_onayli_parcalar_hedefte():
    """Lokman'ın 16 Aralık 2026 sözleri (D-239): veranda profilleri tek tek iner; cam yünü cumba makasının arkasından, ayrı şerit yok; yavru
    makas durur, uçları dereye iner; metal tahta 4 parça."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    ad = Counter(p["ad"] for p in a["parts"])
    assert (ad["Makas (baş)"], ad["Makas (orta)"], ad["Yavru makas (çapraz cumba)"]) == (2, 5, 2)
    assert (ad[IZO], ad[IZO + " (cumba)"], ad["Metal tahta"], ad["Ters mahya (dere içi)"]) == (6, 0, 4, 2)
    bu = [dict(map(tuple, (r[:2] for r in p["satir"]))) for p in a["parts"]]
    boy = sorted(float(s["Bu parça"].split(" × ")[1].split(" cm")[0].replace(",", ".")) for p, s in zip(a["parts"], bu) if p["ad"] == IZO)
    assert len(set(boy)) == 2 and boy[0] == boy[2] and boy[3] == boy[5] and boy[5] - boy[0] > 25   # cumba hizasındaki 3 şerit daha uzun
    yavru = [s["Bu parça"] for p, s in zip(a["parts"], bu) if p["ad"] == "Yavru makas (çapraz cumba)" and "MKS09" in s["Bu parça"]]
    assert len(yavru) == 1 and "232,46" in yavru[0], yavru


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehberin_butunu_onayli_ornek(tmp_path):
    """Komut (`python -m araclar.paket TK-20 <çıktı> --is-emri araclar/paket/girdi/TK20_r04_rehber.json`) sayfayı yazar; sayfanın izi
    Lokman'ın onayladığı sayfanın iziyle aynıdır (D-239)."""
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["TK-20", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "TK-20"
    html = klasor / "TK-20_montaj_rehberi.html"
    assert html.is_file(), (klasor / "TK-20_bilgi.md").read_text(encoding="utf-8")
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
