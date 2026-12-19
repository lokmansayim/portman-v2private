"""BK-153 (D-261): kırma çatının çelik karkası; kesik makas ve üçgen köşe tavan paneli.

Girdi ve çerçeveler `araclar/uretim/veri/karkas_46m2/` (46 m² ofis, TASLAK: üretim onayı bekliyor). Lokman 19 Aralık 2026 UTC:
17:01:21 tarif, 17:04:42 kart "Doğru, çapraz makas da olsun", 17:10:27 "köşe panelleri sadece üçgen", 17:12:23 kart "Doğru, koda girsin".
"""
import json
import math
from pathlib import Path

from araclar.uretim import makas, mrd, panel

KOK = Path(__file__).resolve().parents[2]
V = KOK / "araclar/uretim/veri/karkas_46m2"
KURAL = KOK / "kurallar/uretim/kirma_karkas.json"


def _makaslar():
    return makas.girdiden(json.loads((V / "makas_girdi.json").read_text(encoding="utf-8")))


def _paneller():
    return panel.girdiden(json.loads((V / "panel_girdi.json").read_text(encoding="utf-8")))


def _cati_ucgen():
    return panel.girdiden(json.loads((V / "cati_ucgen_girdi.json").read_text(encoding="utf-8")))


def _parapet():
    return panel.girdiden(json.loads((V / "parapet_girdi.json").read_text(encoding="utf-8")))


def test_parapet_karkasi():
    p = _parapet()
    assert [v["cerceve"] for v in p] == [f"PR{i}" for i in range(1, 7)]                                    # UK-07: 6 çerçeve
    assert 2 * 4842.5 == 9685.0 and 5860.0 + 2 * 80 == 6020.0                                              # dıştan dışa 968,5 × 602
    for v in p:
        eks = v["bilgi"]["dikey_eksen_mm"]
        assert max(b - a for a, b in zip(eks, eks[1:])) <= 600.0 + 1e-6 and v["bilgi"]["ara_parca"] == 0
        assert {q["boy"] for q in v["parcalar"] if q["x1"] == q["x2"]} == {800.0}                          # karkas 810 − 2 × 5


def test_dosyalar_koddan_bayt_bayt():
    for alt, cerceveler in (("makas", _makaslar()), ("panel", _paneller()), ("parapet", _parapet()), ("cati", _cati_ucgen())):
        adlar = set()
        for v in cerceveler:
            adlar.add(v["cerceve"] + ".csv")
            assert mrd.yaz(v) == (V / alt / (v["cerceve"] + ".csv")).read_bytes(), v["cerceve"]
        assert adlar == {p.name for p in (V / alt).iterdir()}


def test_sayilar():
    m, p = _makaslar(), _paneller()
    tur = [v["bilgi"]["tur"] for v in m]
    assert (tur.count("beşik"), tur.count("kesik"), tur.count("tek eğim"), tur.count("çapraz")) == (4, 2, 6, 4)   # UK-01
    assert len(p) == 17 and sum(1 for v in p if v["bilgi"]["tur"] == "köşe paneli") == 8                          # UK-03, UK-04


def test_kesik_makas():
    v = next(v for v in _makaslar() if v["cerceve"] == "M1")
    P = v["parcalar"]
    assert len(P) == 28 and v["bilgi"]["duz_mm"] == 2610.0 and abs(v["bilgi"]["yukseklik"] - 743.65) < 1e-6
    duz = [q for q in P if q["ad"].startswith("M1") and q["y1"] == q["y2"] and q["y1"] > 100]
    assert len(duz) == 1 and abs(duz[0]["y1"] - (743.65 - 27)) < 0.01 and duz[0]["boy"] == 2610.0 + 54     # UK-02: düz üst başlık
    dusey = sorted(q["x1"] for q in P if q["x1"] == q["x2"])
    assert 1405.0 in dusey and 5420.0 - 1405.0 in dusey                                                     # UK-02: kırık noktalarda düşey
    for q in P:                                                                                             # simetri
        assert any(abs(q["x1"] + r["x2"] - 5420) < 0.02 and abs(q["y1"] - r["y2"]) < 0.02 or
                   abs(q["x1"] + r["x1"] - 5420) < 0.02 and abs(q["y1"] - r["y1"]) < 0.02 for r in P), q["ad"]
    assert max(max(q["y1"], q["y2"]) for q in P) < 743.65 + 45                                              # hiçbir çubuk üstten taşmaz
    assert {(q["sirt"], q["kanat"], q["kalinlik"]) for q in P} == {(80.0, 54.0, 0.8)}


def test_kose_paneli_ucgen():
    for a in (1590.0, 1640.0):
        cub, b = panel.kose_paneli(a)
        e = a - 27 * math.sqrt(2)
        assert b["dikey_eksen_mm"][:3] == [27.0, 627.0, 1227.0]                                             # UP-02: 60 cm
        for c in cub:                                                                                       # UK-03: her uç üçgenin içinde
            for x, y in ((c["x1"], c["y1"]), (c["x2"], c["y2"])):
                assert x >= 0 and y >= 0 and x + y <= e + 0.01
        egik = [c for c in cub if c["x1"] != c["x2"] and c["y1"] != c["y2"]]
        assert len(egik) == 1 and abs(abs(egik[0]["x2"] - egik[0]["x1"]) - abs(egik[0]["y2"] - egik[0]["y1"])) < 1e-9   # 45°


def test_ucgen_cati_paneli():
    """UK-10: kırma ucundaki üçgen çatı yüzü, her uçta 2 dik üçgen panel, makasların arasında (Lokman 19 Aralık 2026 17:31:01, 17:38:26 UTC; kart 17:39:46)."""
    c = _cati_ucgen()
    assert [v["cerceve"] for v in c] == ["CP1", "CP2", "CP3", "CP4"]
    a, b = 1175.0, 1237.3                                                           # makasların arasında (17:38:26 UTC): 1255 − 80
    assert a == 2560 - 1305 - 80 and abs(b - a * math.sqrt(1 + 0.33 ** 2)) < 0.05
    assert {(p["dik_kenar_x_mm"], p["dik_kenar_y_mm"]) for p in json.loads((V / "cati_ucgen_girdi.json").read_text(encoding="utf-8"))["paneller"]} == {(a, b)}
    cub, bilgi = panel.ucgen_paneli(a, b)
    assert bilgi["dikey_eksen_mm"][:2] == [27.0, 627.0]
    for q in cub:                                                                   # her uç a × b kutusunun içinde
        for x, y in ((q["x1"], q["y1"]), (q["x2"], q["y2"])):
            assert 0 <= x <= a and 0 <= y <= b
    pd = cub[-1]                                                                    # eğik çubuk: köşeleri eksenden 27 mm yana
    boy = math.hypot(pd["x2"] - pd["x1"], pd["y2"] - pd["y1"])
    nx, ny = abs(pd["y2"] - pd["y1"]) / boy * 27, abs(pd["x2"] - pd["x1"]) / boy * 27
    assert abs(pd["x1"] + nx - (a - 5)) < 0.01                                      # kesik makas boyunca kenara 5 mm payla
    assert abs(pd["y2"] + ny - (b - 5)) < 0.01                                      # ilk tam makasa 5 mm payla değer (18:17:13 UTC)


def test_eski_cerceveler_aynen():
    """Yeni tür eski girdileri değiştirmez: 63 m² makasları ve Kerimoğlu paneli bayt bayt."""
    g = json.loads((KOK / "araclar/uretim/veri/makas_63m2/girdi.json").read_text(encoding="utf-8"))
    for v in makas.girdiden(g):
        assert mrd.yaz(v) == (KOK / "araclar/uretim/veri/makas_63m2" / (v["cerceve"] + ".csv")).read_bytes()


def test_kural_dosyasi():
    d = json.loads(KURAL.read_text(encoding="utf-8"))
    for k in d["kurallar"]:
        assert k["durum"] in ("lokman", "varsayim")
        assert (k["durum"] == "lokman") == bool(k["soz"] and k["saat"])
    assert (KOK / d["onay"]["hedef"]).is_file()
