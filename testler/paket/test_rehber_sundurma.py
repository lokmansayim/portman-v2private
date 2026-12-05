"""80 m² (PA-48, HD-420) montaj rehberi: dikdörtgen gövdede mahya uzun kenar boyunca (makas ekseni y) ve sundurma paneli (teras panelli
veranda; D-52, D-133). Lokman, 20 Kasım 2026 14:50:44 kart "Evin tam 3B montaj rehberi". Ana çatı girintili gövdenin yolundan, tek şeritli
çatı tanımıyla (`cati_serit.tanim`; çizim, liste ve kart modeliyle aynı makas yerleri); sundurmanın kolon, kiriş ve kotları Motor'un planından,
sac, damlalık, saçak sacı ve kapama adetleri listeden. Öteki evlerin rehberi değişmez (`test_rehber.py`, `test_ie24_rehber.py`, ...)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
IE = KOK / "testler" / "havuz" / "is_emirleri" / "HD420.json"


@pytest.fixture(scope="module")
def pa48(tmp_path_factory):
    from motor import kart_model, prefabrik_liste as PL
    from araclar.paket.rehber import veri
    ie = json.loads(IE.read_text(encoding="utf-8"))
    kart = tmp_path_factory.mktemp("pa48_rehber")
    kart_model.uret(copy.deepcopy(ie), kart, "PA48")
    L = PL.is_emrinden(copy.deepcopy(ie))["satirlar"]
    return veri.kur(copy.deepcopy(ie), kart, "PA48", L, "PA-48"), L


def _adet(L, on):
    return sum(s["adet"] or 0 for s in L if s["kalem"].startswith(on))


def test_adimlar(pa48):
    d, _ = pa48
    ad = [a.get("ad") for a in d["adimlar"]]
    assert d["N"] == 20 and len(ad) == 21
    assert ad[ad.index("Alın sacları") + 1] == "Sundurma paneli" and ad[-1] == "Kapı ve pencereler"
    assert "Veranda" in ad and "Ana çatı makasları" in ad
    assert d["kabuk"]["spec"][0] == "1014 × 647,5 cm" and d["kabuk"]["spec"][3].startswith("beşik %33") and d["kabuk"]["spec"][5] == "veranda · sundurma paneli"
    assert d["S"]["sundurma"] in d["cati_adim"]
    metin = " ".join(a.get("p", "") for a in d["adimlar"])
    assert "girintili" not in metin and "cumba" not in metin


def test_ana_cati_makaslari(pa48):
    """9 makas (2 baş, 7 orta), mahya uzun kenar boyunca: makaslar x hatlarında, açıklık kısa kenar + 2 saçak."""
    d, L = pa48
    m = d["makas"]
    assert len(m) == 9 == _adet(L, "Makas (")
    assert sum(x["rol"] == "bas" for x in m) == 2 and all(x["aile"] == "ana" for x in m)
    assert d["R"]["AN"]["R"] - d["R"]["AN"]["L"] == pytest.approx(647.5 + 60, abs=0.6)


def test_sundurma_motorun_kotlarinda(pa48):
    d, L = pa48
    (su,) = d["sundurma"]
    assert (su["x0"], su["x1"], su["yw"], su["yo"], su["out"]) == (0, 641, 0, -224, -1)
    assert (su["ust"], su["alt_uc"], su["kal"], su["egim"]) == (230, 218.8, 8, 0.05)
    v = d["verandalar"][-1]
    assert len(v["kolon"]) == 3 == _adet(L, "Özel kutu profil (kolon)") and all(k["h1"] == 200.8 for k in v["kolon"])
    assert len(v["kiris"]) + len(su["yan"]) == 4 == _adet(L, "Kutu profil (kiriş)")
    # D-133 ek (kart 20.11.2026 20:19:34 "Eğimli, panelin altında"): iki yan kiriş Motor'un planından, panelin altında eğimli
    assert [(y["x0"], y["x1"], y["L"], y["ust_duvar"], y["ust_dis"]) for y in su["yan"]] == [(0, 10, 214, 222, 211.3), (631, 641, 214, 222, 211.3)]
    assert all("L 2140" in y["liste"] for y in su["yan"])
    assert [k["rect"][2] - k["rect"][0] for k in v["kiris"]] == [320.5, 320.5] and all((k["h0"], k["h1"]) == (200.8, 210.8) for k in v["kiris"])


def test_sundurma_adetleri_listeden(pa48):
    d, L = pa48
    (su,) = d["sundurma"]
    assert len(su["sac"]) == _adet(L, "Trapez sac · veranda çatısı") == 7 and su["sac"][-1] == [600, 641]
    assert len(su["damla"]) == _adet(L, "Damlalık") == 3 and su["damla"][-1][1] == 641
    assert len(su["sacak"]) == _adet(L, "Özel büküm saçak sacı") == 3 and su["sacak"][-1][1] == 641
    assert "Silikonize mastik" in su["liste"]["mastik"]


@pytest.mark.skipif(__import__("araclar.paket.rehber.iz", fromlist=["iz"]).hazir() is not None, reason="rehber denetimi: node/three yok")
def test_sundurma_cakismasiz(pa48, tmp_path):
    """Lokman, 20.11.2026 22:59: "hiç bir zaman kesişme olmasın". Sundurmanın parçaları duvar panosunun H'larına, saçak omegasının dudağına,
    inişe ve birbirine girmez (`araclar/paket/rehber/cakisma_sundurma.js`)."""
    import subprocess
    from araclar.paket.rehber import sayfa
    d, _ = pa48
    html = sayfa.yaz(d, tmp_path / "pa48.html")
    js = KOK / "araclar" / "paket" / "rehber" / "cakisma_sundurma.js"
    r = subprocess.run(["node", str(js), str(html.resolve()), str(tmp_path / "c.json")], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    s = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    assert s["hatalar"] == []
    assert s["parcalar"].get("Z damlalık") == 3 and s["parcalar"].get("Silikonize mastik") == 1 and s["parcalar"].get("Yan kiriş") == 2
    assert s["cakisma"] == [], s["cakisma"][:3]


@pytest.mark.skipif(__import__("araclar.paket.rehber.iz", fromlist=["iz"]).hazir() is not None, reason="rehber denetimi: node/three yok")
def test_onayli_damlalik_ayni(pa48, tmp_path):
    """Onaylı parça hedef olur (D-183 madde 4). Lokman, 20 Kasım 2026 23:16 "damlalığı onaylıyorum", 23:24 mastik "bu şekilde onaylıyorum"
    (`docs/durum/2026-11-21_0730_REHBER-80m2-sundurma.md`). BK-100'de damlalığın kesiti ortak işleve çıktı (`sahne.js › zDamlaKesit`;
    63 m² rehberde kalkan duvarının damlalığı aynı işlevle çizilir): bu evde üç Z damlalığın ve mastiğin izi (ağın köşeleri, 0,1 mm
    yuvarlamayla) `main`'deki (`1d89e4c5`) izle aynı; sayfanın bütünü 513 parça (D-200, Lokman'ın 5 Aralık 2026 10:31:22 UTC kartı "Evet,
    yeni kurallarla dondur": son levhadan çıkan parça 2; önce 511)."""
    from araclar.paket.rehber import iz, sayfa
    d, _ = pa48
    z = iz.al(sayfa.yaz(d, tmp_path / "pa48.html"), tmp_path / "iz.json")
    assert z["hatalar"] == [] and (z["N"], z["parca"]) == (20, 513)
    onayli = sorted((p for p in z["parts"] if p["ad"] in ("Z damlalık", "Silikonize mastik")), key=lambda p: p["o"])
    assert [(p["ad"], p["s"], p["geo"], p["n"]) for p in onayli] == [
        ("Z damlalık", 19, "7a56fae9", 108), ("Z damlalık", 19, "1f12ddfd", 108), ("Z damlalık", 19, "1e6268d1", 108),
        ("Silikonize mastik", 19, "832c10d2", 36)]
    kart = [dict(p["satir"]) for p in onayli]
    assert all(k["Kesit"] == "10 / 40 / 125 / 25 mm; açılar 130°, 90°, 135° (Lokman, 20.11.2026)" for k in kart[:3])
