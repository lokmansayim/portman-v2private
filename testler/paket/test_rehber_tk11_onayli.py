"""63 m² tek evin (TK-11) montaj rehberinin bütünü onaylı hedef örnektir (BK-104, D-196; D-28 madde 2 ve 3, D-183 madde 4).

Lokman, 1 Aralık 2026 15:41:50 UTC: "onaylıyorum". Soru (15:37:12 UTC): `main` `eb6f820f`'ten üretilen rehber; "Doğruysa "onaylıyorum"
yazın." Rehber 20 adım ve bitmiş bina, 462 parçadır: kubbe (M-21), verandanın saçak sacı ve deresi (D-187), çatı birleşimleri (D-189).

Hakem:
- Neyle: onaylanan sayfanın izi `rehber_tk11_63_onayli/iz.json` (kayıt aynı klasörde `README.md`).
- Hangi ölçüyle: komutun çıkardığı sayfanın izi onaylanan sayfanın iziyle aynıdır (adım sayısı, liste, parça sayısı; her parçanın adımı,
  sırası, kartı, yazısı ve köşeleri; adımların metni, satırları ve kamerası). Eşik: fark 0.

Girdi `araclar/paket/girdi/TK11_r02_rehber.json`. 27 Kasım'ın onaylı örneği (D-160; girdi `TK11_r02_cati.json`, 429 parça) ayrı hedeftir
ve aynen durur (`test_rehber_tk11_63.py`). İz yalnız Lokman'ın onayıyla yeniden alınır (D-02).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
HEDEF = Path(__file__).with_name("rehber_tk11_63_onayli")
ESKI_HEDEF = Path(__file__).with_name("rehber_tk11_63") / "iz.json"          # D-160: eski girdinin izi; bu işte değişmez


def test_kayit():
    """Hedef örneğin kaydı (D-28 madde 2): girdi, komut, onayın sözü ve saati, onaylanan dosyanın özeti. Onaylanan sayfa 20 adım ve
    bitmiş bina, 462 parçadır; sayfa hatası yoktur."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    assert (a["N"], a["parca"], len(a["parts"]), len(a["adimlar"]), a["hatalar"]) == (20, 462, 462, 21, [])
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ('1 Aralık 2026 15:41:50 UTC', '"onaylıyorum"', "araclar/paket/girdi/TK11_r02_rehber.json", "--tavan ters", "eb6f820f",
              "ff8e64586a66e6d1cb2e0aa9637b8931f30f06f1f4ccf8dca5c8eb3ce876878f", "D-196"):
        assert s in oku, s
    ie = json.loads(IE.read_text(encoding="utf-8"))
    assert ie["rehber"]["cati_birlesimi"] == "standart"
    eski = json.loads(ESKI_HEDEF.read_text(encoding="utf-8"))                # eski hedef ayrı dosyadır; bu hedef onun yerine geçmez
    assert (eski["N"], eski["parca"]) == (20, 429)


def test_onayli_parcalar_hedefte():
    """Onaylanan sayfada rehberin 28 Kasım–1 Aralık parçaları vardır: yeni adım "Ters mahya" (17. adım), kırma hattında düz mahya,
    kalkan duvarı boyunca Z damlalık ve mastik (D-189)."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    ad = [p["ad"] for p in a["parts"]]
    assert (ad.count("Ters mahya (dere içi)"), ad.count("Düz mahya (kırma hattı)"), ad.count("Z damlalık"), ad.count("Silikonize mastik")) == (2, 1, 3, 2)
    assert {p["s"] for p in a["parts"] if p["ad"] == "Ters mahya (dere içi)"} == {17}
    assert {p["s"] for p in a["parts"] if p["ad"] in ("Düz mahya (kırma hattı)", "Z damlalık", "Silikonize mastik")} == {18}
    assert '<span>Ters mahya</span>' in a["liste"]


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehberin_butunu_onayli_ornek(tmp_path):
    """Komut (`python -m araclar.paket TK-11 <çıktı> --is-emri araclar/paket/girdi/TK11_r02_rehber.json --tavan ters`) sayfayı yazar;
    sayfanın izi Lokman'ın onayladığı sayfanın iziyle aynıdır (1 Aralık 2026 15:41:50 UTC "onaylıyorum"; D-196)."""
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["TK-11", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--tavan", "ters", "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "TK-11"
    html = klasor / "TK-11_montaj_rehberi.html"
    assert html.is_file(), (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")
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
