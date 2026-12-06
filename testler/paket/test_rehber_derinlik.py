"""BK-107: montaj rehberinde telefonda çatıdaki leke; kameranın yakın düzlemi uzaklıkla büyür.

Kural ve eşikler oturumun önerisidir (`kurallar/rehber/goruntu.json`, `durum: oneri`); Lokman'ın sözü değildir.

Hakem:
- Neyle: `kurallar/rehber/goruntu.json` ve komutun çıkardığı 63 m² rehber sayfası (telefon ekranı, 390 × 844).
- Hangi ölçüyle: (K3) 24 bit derinlikte ayrım, kameranın gidebildiği her uzaklıkta (2,5 m … 45 m) en çok 0,5 mm; trapez sacın altı
  altındaki katmandan 1,4 mm yukarıdadır. (K4) "Bitmiş bina" görüntüsünde, her adımın kamerasından, nem bariyerinin canlı renginde
  piksel en çok 100. Parçaların yeri, adımı, yazısı ve kamerası `test_rehber_tk11_onayli.py`'de, renkler `test_rehber_renk.py`'de
  aynen (K1, K2).

Tarayıcı testleri Node, Playwright ve three.js 0.160.0 (`THREE_DIR`) ister; yoksa atlanır, CI'da koşar. Ölçüm gerçek çizim ister
(WebGL; yazılım ekran kartı): tarayıcı çizimi açamazsa test atlanmaz, düşer (`derinlik.js` nedenleri yazar).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

KURAL = json.loads((KOK / "kurallar" / "rehber" / "goruntu.json").read_text(encoding="utf-8"))
RENKLER = json.loads((KOK / "kurallar" / "rehber" / "renkler.json").read_text(encoding="utf-8"))
SAHNE = (KOK / "araclar" / "paket" / "rehber" / "sahne.js").read_text(encoding="utf-8")
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
Y, H = KURAL["yakin_duzlem"], KURAL["hakem"]


def _sahne_sayilari() -> dict:
    """Kameranın ve katmanların sayıları sahnenin kodundan okunur (ikinci kez yazılmaz)."""
    kam = re.search(r"new THREE\.PerspectiveCamera\(38, 1, ([\d.]+), ([\d.]+)\)", SAHNE)
    kon = re.search(r"minDistance: ([\d.]+), maxDistance: ([\d.]+)", SAHNE)
    yak = re.search(r"^const YAKIN = \{ en_az: ([\d.]+), oran: ([\d.]+) \};$", SAHNE, re.M)
    kat = re.search(r"TM0 = AH \+ OSBK \+ (?:\(D212 && OSBK \? SAC : 0\) \+ )?([\d.]+), TM1 = TM0 \+ ([\d.]+), TR0 = TM1 \+ ([\d.]+),", SAHNE)
    assert kam and kon and yak and kat
    return {"yakin0": float(kam[1]), "uzak": float(kam[2]), "en_yakin": float(kon[1]), "en_uzak": float(kon[2]),
            "en_az": float(yak[1]), "oran": float(yak[2]), "aralik_mm": round(sum(float(x) for x in kat.groups()) * 10, 3)}


def _yakin(uzaklik: float) -> float:
    return max(Y["en_az_m"], uzaklik * Y["oran"])


def _ayrim_mm(yuzey: float, yakin: float, uzak: float) -> float:
    """Kameradan `yuzey` metre uzaktaki yüzeyde derinlik belleğinin ayırabildiği en küçük aralık (mm)."""
    return yuzey ** 2 * (1 / yakin - 1 / uzak) / 2 ** H["derinlik_biti"] * 1000


def test_kural_kaydi():
    """Kural dosyasının sayıları sahnenin kodundakilerle aynıdır; kayıt öneri olduğunu ve Lokman'ın sözü olmadığını yazar."""
    s = _sahne_sayilari()
    assert (s["en_az"], s["oran"]) == (Y["en_az_m"], Y["oran"])
    assert s["yakin0"] == Y["en_az_m"]                       # kamera eski değerle kurulur; döngü uzaklığa göre büyütür
    assert s["en_yakin"] * Y["oran"] <= Y["en_az_m"]         # en yakın bakışta değer eskisiyle aynı
    assert "if (controls) { controls.update(); yakinDuzlem(); }" in SAHNE
    assert KURAL["durum"] == "oneri" and "Lokman'ın sözü değildir" in KURAL["kaynak"] and KURAL["is_emri"] == "BK-107"
    assert KURAL["test"] == "testler/paket/test_rehber_derinlik.py" and (KOK / KURAL["test"]).exists()
    assert "YAKIN" in KURAL["kod"] and (KOK / KURAL["kod"].split(" › ")[0]).exists()


def test_derinlik_ayrimi_her_uzaklikta():
    """K3 (hesap): kameranın gidebildiği her uzaklıkta, hedeften `yuzey_payi_m` uzaktaki yüzeyde ayrım eşiğin altındadır; eşik trapez
    sacla altındaki katmanın aralığından küçüktür. Eski sabit değerde telefonun uzaklığında ayrım aralıktan büyüktü (lekenin nedeni)."""
    s = _sahne_sayilari()
    assert s["aralik_mm"] == 1.4 and H["derinlik_ayrimi_en_cok_mm"] < s["aralik_mm"]
    d, en_kotu = s["en_yakin"], 0.0
    while d <= s["en_uzak"] + 1e-9:
        for yuzey in (d, d + H["yuzey_payi_m"]):
            en_kotu = max(en_kotu, _ayrim_mm(yuzey, _yakin(d), s["uzak"]))
        d += 0.1
    assert en_kotu <= H["derinlik_ayrimi_en_cok_mm"], en_kotu
    assert _ayrim_mm(43.2, 0.05, s["uzak"]) > s["aralik_mm"]  # eski ayar: 2,22 mm > 1,4 mm


@pytest.fixture(scope="module")
def olcum(tmp_path_factory):
    neden = iz.hazir()
    if neden:
        pytest.skip(f"rehber izi: {neden}")
    k = tmp_path_factory.mktemp("derinlik")
    r = subprocess.run([sys.executable, "-m", "araclar.paket", "TK-11", str(k / "c"), "--is-emri", str(IE), "--tavan", "ters"],
                       cwd=KOK, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    html = next((k / "c").rglob("*_montaj_rehberi.html"))
    en, boy = H["telefon_ekrani"]
    r = subprocess.run(["node", str(KOK / "araclar/paket/rehber/derinlik.js"), str(html), str(k / "derinlik.json"), str(k / "g"),
                        str(en), str(boy), str(H["piksel_orani"])], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-4000:]
    o = json.loads((k / "derinlik.json").read_text(encoding="utf-8"))
    if o["tarayici"]["sira"]:                                # ilk başlatma ayarı çizimi açamadı; hangisinin açtığı koşu kaydında görünsün
        warnings.warn(f"derinlik ölçümü: çizim '{o['tarayici']['ad']}' ayarıyla açıldı; öncekiler: {o['onceki_denemeler']}")
    return k / "g", o


def test_63m2_telefonda_yakin_duzlem(olcum):
    """K3 (sayfa): 63 m² rehberde telefon ekranında her adımın kamerasında yakın düzlem kuraldaki değerdedir, uzak düzlem değişmemiştir,
    ayrım eşiğin altındadır. Açılış kamerası 40 m'den uzaktadır (lekenin çıktığı bakış)."""
    _, o = olcum
    s = _sahne_sayilari()
    assert o["hatalar"] == [] and o["N"] == 20 and len(o["bakislar"]) == 21
    assert o["tarayici"]["derinlik_biti"] == H["derinlik_biti"], o["tarayici"]   # hesabın dayandığı derinlik, ölçen tarayıcıda da aynı
    assert o["kontrol"] == {"en_yakin": s["en_yakin"], "en_uzak": s["en_uzak"]}
    for b in o["bakislar"]:
        assert abs(b["yakin"] - _yakin(b["uzaklik"])) < 1e-3 and b["uzak"] == s["uzak"], b
        assert s["en_yakin"] <= b["uzaklik"]
        for yuzey in (b["uzaklik"], b["uzaklik"] + H["yuzey_payi_m"]):
            assert _ayrim_mm(yuzey, b["yakin"], b["uzak"]) <= H["derinlik_ayrimi_en_cok_mm"], b
    assert o["bakislar"][0]["uzaklik"] > 40
    assert _ayrim_mm(o["bakislar"][0]["uzaklik"], 0.05, s["uzak"]) > s["aralik_mm"]


def _leke_pikseli(yol: Path, renk: str) -> int:
    """Görüntüde `renk`in tonundaki canlı piksellerin sayısı (renk açısı ±8°, doygunluk > 0,55, parlaklık > 0,45)."""
    import colorsys

    import numpy as np
    from PIL import Image

    ton = colorsys.rgb_to_hsv(*(int(renk[i:i + 2], 16) / 255 for i in (1, 3, 5)))[0] * 360
    a = np.asarray(Image.open(yol).convert("RGB")).astype(float) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    enb, enk = a.max(-1), a.min(-1)
    fark = enb - enk
    renkli = fark > 1e-6
    bol = np.where(renkli, fark, 1)
    h = np.where(enb == r, (g - b) / bol, np.where(enb == g, 2 + (b - r) / bol, 4 + (r - g) / bol)) / 6 % 1 * 360
    doygunluk = np.where(enb > 0, fark / np.where(enb > 0, enb, 1), 0)
    return int((renkli & (np.abs(h - ton) < 8) & (doygunluk > 0.55) & (enb > 0.45)).sum())


def test_63m2_telefonda_leke_yok(olcum):
    """K4: "Bitmiş bina" görüntüsünde, her adımın kamerasından, nem bariyerinin canlı renginde piksel eşiğin altındadır. Eski ayarda
    10 bakışta 1.053 ile 6.413 arası piksel vardı (nem bariyeri trapez sacın içinden görünüyordu)."""
    klasor, o = olcum
    nem = next(r["renk"] for r in RENKLER["renkler"] if r["anahtar"] == "nem")
    sayim = {b["adim"]: _leke_pikseli(klasor / b["goruntu"], nem) for b in o["bakislar"]}
    asan = {a: n for a, n in sayim.items() if n > H["leke_pikseli_en_cok"]}
    assert not asan, f"nem bariyeri renginde piksel (bakış: sayı): {asan}; hepsi: {sayim}"
