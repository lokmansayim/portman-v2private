"""Kerimoğlu 54 m² evin (TK-14) montaj rehberinin bütünü onaylı hedef örnektir (BK-108, D-199; D-28 madde 2 ve 3, D-183 madde 4).

Lokman, 2 Aralık 2026 05:03:53 UTC: "seni takdir ettim gittikçe daha iyi iş çıkartıyorsun hemen yayımlayalım"; kart 05:07:36 UTC
"Onaylıyorum, adı 53 m2 2+1". Rehber 21 adım ve bitmiş bina, 384 parçadır.

Hakem:
- Neyle: onaylanan sayfanın izi `rehber_tk14_54/iz.json` (kayıt aynı klasörde `README.md`).
- Hangi ölçüyle: komutun çıkardığı sayfanın izi onaylanan sayfanın iziyle aynıdır. Eşik: fark 0.

Girdi `araclar/paket/girdi/TK14_r12_rehber.json`. İz yalnız Lokman'ın onayıyla yeniden alınır (D-02).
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

IE = KOK / "araclar" / "paket" / "girdi" / "TK14_r12_rehber.json"
HEDEF = Path(__file__).with_name("rehber_tk14_54")


def test_kayit():
    """Hedef örneğin kaydı (D-28 madde 2): girdi, komut, onayın sözü ve saati, onaylanan dosyanın özeti; sayfa hatası yok."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    assert (a["N"], a["parca"], len(a["parts"]), len(a["adimlar"]), a["hatalar"]) == (21, 384, 384, 22, [])
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ("2 Aralık 2026 05:03:53 UTC", "hemen yayımlayalım", "Onaylıyorum, adı 53 m2 2+1", "araclar/paket/girdi/TK14_r12_rehber.json",
              "03e59180", "0bc89b11898b3be8a461f04b4c9d150711a256a5d4e0b60b48f4589c5c7df5ca", "D-199"):
        assert s in oku, s
    ie = json.loads(IE.read_text(encoding="utf-8"))
    assert ie["cati"]["veranda_panelleri"][0]["duvar_alti_cm"] == 20 and ie["cati"]["cumbalar"][0]["makas_yerleri_cm"] == [5, 130.5, 256, 346.5, 428.5]


def test_duzeltmeler_hedefte():
    """Lokman'ın 2 Aralık 2026 düzeltmeleri (08:04:19, 08:04:57, 16:53:53 UTC; onay 16:59:21 UTC "onaylıyorum") hedefte: iniş pencerenin
    önünden inmez (pervazın 3 cm dışında); duvarın ucundaki iniş evin köşesinde, köşe direğinin üstünde; 180/180 pencere İş Emri'ndeki üç bölmesiyle."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ("16:59:21 UTC", "dereyi köşe direğine koy", "dere pencere hizasından inmez", "planda 3 kanat çizmiştik",
              "a72ecf5a46ca59bb50f81da3dcb8f7691e88c718b82e28b91f904fd044900290"):
        assert s in oku, s
    bu = [dict(map(tuple, (r[:2] for r in p["satir"]))) for p in a["parts"]]
    inis = [s["Bu parça"] for p, s in zip(a["parts"], bu) if p["ad"].startswith("İniş borusu")]
    assert len(inis) == 8 and sum("evin köşesi" in t for t in inis) == 3 and sum("ucundaki duvar köşesi" in t for t in inis) == 0
    pen = [s for p, s in zip(a["parts"], bu) if p["ad"] == "PVC pencere 180/180"]
    assert len(pen) == 1 and pen[0]["Bölme"] == "3 bölme: 1 açılır kanat, 2 sabit cam"
    ie = json.loads(IE.read_text(encoding="utf-8"))
    assert ie["rehber"] == {"kose_inisi": "kose_diregi"}
    assert [b["tur"] for b in next(x for x in ie["acikliklar"] if x.get("olcu") == "180x180")["bolmeler"]] == ["sabit", "kanat", "sabit"]


def test_onayli_parcalar_hedefte():
    """Onaylanan sayfada veranda paneli sundurma panelinin (D-133) onaylı parçalarıyla, son çatı adımında (20. adım); makaslar 6 ana
    (2 baş + 4 orta) ve 5 cumba (4 tam + 1 yavru: listede hepsi "yavru makas")."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    ad = Counter(p["ad"] for p in a["parts"])
    assert (ad["Sundurma paneli (8 cm C)"], ad["Trapez sac (sundurma)"], ad["Z damlalık"], ad["Silikonize mastik"],
            ad["Özel büküm saçak sacı (sundurma)"], ad["Sundurma kapama"]) == (1, 5, 2, 1, 2, 2)
    assert {p["s"] for p in a["parts"] if "sundurma" in p["ad"].lower() or p["ad"] in ("Z damlalık", "Silikonize mastik")} == {20}
    assert (ad["Makas (baş)"], ad["Makas (orta)"], ad["Yavru makas (çapraz cumba)"]) == (2, 4, 5)
    assert "<span>Veranda paneli</span>" in a["liste"]


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehberin_butunu_onayli_ornek(tmp_path):
    """Komut (`python -m araclar.paket TK-14 <çıktı> --is-emri araclar/paket/girdi/TK14_r12_rehber.json`) sayfayı yazar; sayfanın izi
    Lokman'ın onayladığı sayfanın iziyle aynıdır (D-199)."""
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["TK-14", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "TK-14"
    html = klasor / "TK-14_montaj_rehberi.html"
    assert html.is_file(), (klasor / "TK-14_bilgi.md").read_text(encoding="utf-8")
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
