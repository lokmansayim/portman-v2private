"""BK-105 · D-197: montaj rehberinde parça türü renk tablosu ve soluk önceki adımlar.

Lokman, 1 Aralık 2026 15:36:22 UTC: "kırmızı damlalık rengi gibi canlı renkler kullansak"; 20:14:28 UTC, kart "Rehberin renkleri
resimdeki gibi mi olsun?": "Onaylıyorum, resimdeki gibi".

Hakem:
- Neyle: `kurallar/rehber/renkler.json` (Lokman'ın onayladığı resmin tablosu) ve komutun çıkardığı sayfa.
- Hangi ölçüyle: (1) aynı parça türü her rehberde tablodaki renktedir; (2) her adımda yalnız o adımın parçaları canlıdır, önceki
  adımların parçaları soluktur; (3) Z damlalığın kırmızısı aynıdır ve başka tür kırmızı değildir; (4) parçaların yeri ve sayısı
  değişmez (63 m² rehberin izi `test_rehber_tk11_63.py` ve onaylı hedefte aynen). Eşik: fark 0.

Tarayıcı testleri Node, Playwright ve three.js 0.160.0 (`THREE_DIR`) ister; yoksa atlanır, CI'da "kalan" işinde koşar.
"""
from __future__ import annotations

import colorsys
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz, sayfa  # noqa: E402

TABLO = json.loads((KOK / "kurallar" / "rehber" / "renkler.json").read_text(encoding="utf-8"))
SAHNE = (KOK / "araclar" / "paket" / "rehber" / "sahne.js").read_text(encoding="utf-8")
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
R62 = Path(__file__).with_name("rehber62") / "veri.json"


def _rgb(h: str) -> tuple[float, float, float]:
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _soluk(h: str) -> str:
    """sahne.js'teki karışım: renk beyaza `soluk` oranında yaklaşır (three.js `Color.lerp`, doğrusal renk uzayında)."""
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    srgb = lambda c: c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    k = TABLO["soluk"]["deger"]
    return "#" + "".join(f"{round(srgb(lin(c) + (1 - lin(c)) * k) * 255):02x}" for c in _rgb(h))


def test_tablo_bicimi():
    """Her satır sahnenin bir malzeme anahtarıdır, bir terimi ve bir rengi vardır; renkler birbirinden farklıdır; kayıt Lokman'ın sözünü taşır."""
    anahtarlar = [r["anahtar"] for r in TABLO["renkler"]]
    assert len(set(anahtarlar)) == len(anahtarlar) == 13
    for r in TABLO["renkler"]:
        assert re.search(rf"^  {r['anahtar']}:\s+\{{ color:", SAHNE, re.M), r["anahtar"]
        assert re.fullmatch(r"#[0-9a-f]{6}", r["renk"]) and r["terim"] and r["ad"]
    assert len({r["renk"] for r in TABLO["renkler"]}) == 13
    assert TABLO["durum"] == "lokman" and "Onaylıyorum, resimdeki gibi" in TABLO["kaynak"] and "20:14:28" in TABLO["kaynak"]
    assert 0 < TABLO["soluk"]["deger"] < 1


def test_damlalik_kirmizisi_tek():
    """Z damlalığın rengi Lokman'ın beğendiği kırmızıdır (#c8261e) ve tabloda başka kırmızı yoktur (renk açısı kırmızıdan en az 20°)."""
    r = {x["anahtar"]: x["renk"] for x in TABLO["renkler"]}
    assert r["damla"] == "#c8261e" and "damla:    { color: 0xc8261e" in SAHNE
    for k, h in r.items():
        if k == "damla":
            continue
        ton, _, doy = colorsys.rgb_to_hls(*_rgb(h))
        aci = min(ton * 360, 360 - ton * 360)
        assert aci >= 20 or doy < 0.25, (k, h, aci)


def test_butun_rehberler_ayni_tablo():
    """Tablo sayfayı kuran tek işlevden girer: iki ayrı evin sayfasında (62 m² hedef örnek, başka veri) palet aynıdır; ev kendi paletini yazamaz."""
    v62 = json.loads(R62.read_text(encoding="utf-8"))
    beklenen = {r["anahtar"]: int(r["renk"][1:], 16) for r in TABLO["renkler"]}
    assert sayfa.renk_tablosu() == {"palet": beklenen, "soluk": TABLO["soluk"]["deger"], "palet_metal": TABLO["metal_parlakligi_en_cok"]}
    veri = lambda s: json.loads(re.search(r'<script type="application/json" id="pafta">(.*?)</script>', s, re.S).group(1).replace("<\\/", "</"))
    a, b = veri(sayfa.metin(v62)), veri(sayfa.metin({**v62, "palet": {"truss": 0}, "soluk": 0}))
    assert a["palet"] == b["palet"] == beklenen and a["soluk"] == b["soluk"] == TABLO["soluk"]["deger"]
    assert "palet" not in v62                                # hedef örneğin verisi değişmedi


@pytest.fixture(scope="module")
def renk_izi(tmp_path_factory):
    neden = iz.hazir()
    if neden:
        pytest.skip(f"rehber izi: {neden}")
    k = tmp_path_factory.mktemp("renk")
    r = subprocess.run([sys.executable, "-m", "araclar.paket", "TK-11", str(k / "c"), "--is-emri", str(IE), "--tavan", "ters"],
                       cwd=KOK, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    html = next((k / "c").rglob("*_montaj_rehberi.html"))
    r = subprocess.run(["node", str(KOK / "araclar/paket/rehber/renk.js"), str(html), str(k / "renk.json"), "0;8;13;18;20"],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads((k / "renk.json").read_text(encoding="utf-8"))


KAPLAMA_ADIMI = 18   # 63 m² evde çatı kaplaması adımı: parçaları sonraki adımlarda solmaz (BK-118, D-213)


def test_63m2_adimda_yeni_parca_canli_onceki_soluk(renk_izi):
    """63 m² rehberde 8., 13., 18. ve 20. adım: adımın parçaları tablodaki renkte, önceki adımların tablodaki türleri soluk renkte.
    Çatı kaplaması adımının (18) parçaları 20. adımda da canlıdır (BK-118, D-213).
    Genel bakışta (0) bütün parçalar canlıdır. D-200: kubbeli kapama aşık adımındadır (13. adım, aşıklardan sonra; Lokman, 5 Aralık 2026
    08:24:01 UTC "onaylıyorum"); tabloda olmayan türdür (`trim`), gerçek rengindedir."""
    assert renk_izi["hatalar"] == [] and renk_izi["N"] == 20
    palet = {r["anahtar"]: r["renk"] for r in TABLO["renkler"]}
    gorulen = set()
    for a, adimlar in renk_izi["adimlar"].items():
        for s, renkler in adimlar.items():
            for k, h in renkler.items():
                if k not in palet:
                    continue
                gorulen.add(k)
                canli = int(a) == 0 or int(s) == int(a) or int(s) == KAPLAMA_ADIMI
                assert h == (palet[k] if canli else _soluk(palet[k])), (a, s, k, h)
    assert gorulen == set(palet)                             # 63 m² rehberde tablonun 13 türü de vardır
    assert renk_izi["adimlar"]["8"]["8"] == {"truss": "#f57c00"} and renk_izi["adimlar"]["13"]["13"] == {"asik": "#2e9e3a", "trim": "#474f57"}
    assert renk_izi["adimlar"]["18"]["18"]["damla"] == "#c8261e"


def test_63m2_tabloda_olmayan_tur_de_solar(renk_izi):
    """Tabloda olmayan tür (kubbeli kapama, trapez sac) gerçek rengindedir; önceki adımda kaldığında o da solar (adımda canlı, sonra soluk).
    63 m² evde (`rehber.surum: "D-212"`) çatı kaplaması adımının parçaları (trapez sac, mahya, Z damlalık) sonraki adımlarda solmaz
    (BK-118, D-213; Lokman, karttan 6 Aralık 2026 17:56:09 UTC: "19 ve 20. adımda çatı renkli kalsın"). 6 Aralık 2026'ya kadar 20. adımda
    trapez sac ve damlalık da soluktu; gerekçe `docs/is_emirleri/BK-118.md`."""
    a18, a20 = renk_izi["adimlar"]["18"]["18"], renk_izi["adimlar"]["20"]["18"]
    assert a18["roof"] == "#4b535b" and a20["roof"] == a18["roof"] and a20["damla"] == "#c8261e"
    assert renk_izi["adimlar"]["13"]["13"]["trim"] == "#474f57" and renk_izi["adimlar"]["18"]["13"]["trim"] != "#474f57"   # öteki adımlar solar
