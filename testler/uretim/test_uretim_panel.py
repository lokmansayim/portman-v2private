"""BK-106 (D-198): tek eğimli veranda çatı panelinin üretim çerçevesi (araclar/uretim/panel.py).

Hedef örnek: Kerimoğlu 54 m² veranda paneli `araclar/uretim/veri/panel_54m2/VP01.csv`. Lokman 1 Aralık 2026 UTC: 20:41:22 (dikey,
eksenden eksene 60 cm), 20:42:50 (yatay 120 cm'de bir), 20:44:03 "tamamdır", 20:55:25 "paneli kabul ediyorum kurabilirsin".
"""
import json
from pathlib import Path

from araclar.uretim import mrd, panel

KOK = Path(__file__).resolve().parents[2]
P54 = KOK / "araclar/uretim/veri/panel_54m2"


def _girdi():
    return json.loads((P54 / "girdi.json").read_text(encoding="utf-8"))


def test_hedef_bayt_bayt():
    (v,) = panel.girdiden(_girdi())
    assert mrd.yaz(v) == (P54 / "VP01.csv").read_bytes()


def test_kural_sayilari():
    (v,) = panel.girdiden(_girdi())
    b, P = v["bilgi"], v["parcalar"]
    assert len(P) == 17 and b["dikey"] == 8 and b["ara_parca"] == 7
    eks = b["dikey_eksen_mm"]
    assert [round(q - p, 2) for p, q in zip(eks, eks[1:])] == [600.0] * 6 + [411.0]      # UP-02: eksenden eksene 60 cm, artan sonda
    assert b["yatay_sira_mm"] == [1196.9]                                                # UP-03: yüksek kenardan 120 cm
    dusey = [p for p in P if p["x1"] == p["x2"]]
    assert len(dusey) == 8 and {p["boy"] for p in dusey} == {2386.9}                     # çubuklar eğim yönünde
    boy = [p for p in P if p["y1"] == p["y2"] and p["boy"] > 4000]
    assert len(boy) == 2 and {p["boy"] for p in boy} == {4065.0}
    ara = sorted(p["boy"] for p in P if p["y1"] == p["y2"] and p["boy"] < 4000)
    assert ara == [455.0] + [644.0] * 6
    assert {(p["sirt"], p["kanat"], p["kalinlik"]) for p in P} == {(80.0, 54.0, 0.8)}    # UP-01: makasla aynı profil


def test_kural_dosyasi():
    d = json.loads(panel.KURAL_YOLU.read_text(encoding="utf-8"))
    for k in d["kurallar"]:
        assert k["durum"] in ("lokman", "varsayim")
        assert (k["durum"] == "lokman") == bool(k["soz"] and k["saat"])
    assert (KOK / d["onay"]["hedef"]).is_file()
