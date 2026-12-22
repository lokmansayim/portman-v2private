"""D-269 (BK-159; Lokman 22 Aralık 2026 09:41:11 UTC: "iki parça saymasın düzeltebilirsin sorun yok"): verandanın üstüne uzayan beşik çatı tek
çatıdır; yükleme listesi çatı kaplamasını (sac, mahya, mahya bandı, OSB, nem bariyeri, kaplama vidası) ev ve veranda diye iki parça saymaz.
Hakem: onaylı 97 m² 2+1 evin iki kaydı, veranda ayrı çatıyla (PA-55) ve tek beşikle (PA-55-B, D-180); sac ve mahya satırları aynı olmalı.
Kural satırı `kurallar/prefabrik/ana_cati_devami.json`. Kural parçayı taşıyan her evde koşar (D-183 madde 4)."""
import copy
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from motor import geometry as G  # noqa: E402
from motor import prefabrik_liste as PL  # noqa: E402
from motor import veranda as VR  # noqa: E402

KURAL = json.loads((KOK / "kurallar/prefabrik/ana_cati_devami.json").read_text(encoding="utf-8"))
EV77 = "testler/motor/veri/D269_77m2.json"
# ev: (gövdenin mahyası m, veranda derinliği m, iki parça sayımında sac / mahya / bant / vida, tek çatıda sac / mahya / bant / vida)
TABLO = {
    EV77: (8.33, 2.37, (24, 12, 2, 600), (22, 11, 2, 500)),
    "is_emri/adaylar/PA51.json": (7.6025, 2.40, (22, 11, 2, 500), (22, 11, 2, 500)),
    "is_emri/adaylar/PA55.json": (10.74, 3.50, (30, 15, 2, 700), (30, 15, 2, 700)),
}
# aynı evlerin öteki kayıtları (havuz kaynak kaydı ve test girdileri)
AYNI_EV = {"testler/havuz/is_emirleri/HD259.json", "testler/havuz/is_emirleri/HD217.json", "testler/motor/veri/BK40_67m2.json",
           "testler/motor/veri/BK96_HD217_97m2.json"}
SATIRLAR = ("Trapez sac", "Trapez sac mahyası", "Mahya bandı", "Trapez vida 5,5 × 60 (trapez sac)")


def _ie(yol):
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def _sayim(L):
    s = L["satirlar"]
    return (sum(x["adet"] for x in s if x["kalem"].startswith("Trapez sac · ")), *(next(x["adet"] for x in s if x["kalem"] == k) for k in SATIRLAR[1:]))


def _kaplama_mi(x):
    return x["kalem"].startswith("Trapez sac") or x["kalem"] in SATIRLAR


def _iki_parca(ie, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(VR, "ana_catinin_devami", lambda *_a: False)
        return PL.is_emrinden(copy.deepcopy(ie))


def test_kural_satiri():
    assert KURAL["kural"] == "D-269" and KURAL["durum"] == "onaylı"
    assert any("iki parça saymasın düzeltebilirsin sorun yok" in s for s in KURAL["soz"])
    assert (KOK / KURAL["test"]).name == Path(__file__).name
    assert VR.ANA_CATI_DEVAMI == KURAL["deger"]
    assert set(KURAL["tasiyan_evler"]) == set(TABLO)


@pytest.mark.parametrize("yol", TABLO)
def test_tek_cati_sayimi(yol, monkeypatch):
    govde, derin, once, sonra = TABLO[yol]
    ie = _ie(yol)
    L, E = PL.is_emrinden(copy.deepcopy(ie)), _iki_parca(ie, monkeypatch)
    assert _sayim(E) == once and _sayim(L) == sonra
    sac = [x for x in L["satirlar"] if x["kalem"].startswith("Trapez sac · ")]
    assert [x["kalem"] for x in sac] == ["Trapez sac · ana çatı"] and "tek çatı" in sac[0]["formul"]
    assert sac[0]["adet"] == 2 * PL.TAVAN(govde + derin)            # her yüz ayrı yukarı (O9), tek beşikli evin kuralı
    # kaplamanın dışındaki satırlar ve sacın boyu aynı
    assert [x for x in L["satirlar"] if not _kaplama_mi(x)] == [x for x in E["satirlar"] if not _kaplama_mi(x)]
    assert {x["olcu"] for x in sac} == {x["olcu"] for x in E["satirlar"] if x["kalem"].startswith("Trapez sac · ")}


def test_hakem_97m2_tek_besik():
    """Onaylı 97 m² evin ayrı çatılı kaydı, aynı evin tek beşikli kaydıyla (D-180) aynı kaplamayı yazar."""
    a, b = (PL.is_emrinden(_ie(f"is_emri/adaylar/{k}.json"))["satirlar"] for k in ("PA55", "PA55B"))
    al = lambda s: [(x["kalem"], x["olcu"], x["adet"]) for x in s if x["kalem"].startswith("Trapez sac") or x["kalem"] == "Mahya bandı"]   # noqa: E731
    assert al(a) == al(b) == [("Trapez sac · ana çatı", "L 4110", 30), ("Trapez sac mahyası", "L 1000", 15), ("Mahya bandı", "rulo 10 m", 2)]


def _verandali_evler():
    for d in ("is_emri/adaylar", "testler/havuz/is_emirleri", "testler/motor/veri"):
        for p in sorted((KOK / d).glob("*.json")):
            ie = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(ie, dict) and isinstance(ie.get("verandalar"), list) and ie["verandalar"] and "yapi" in ie:
                yield p.relative_to(KOK).as_posix(), ie


def test_hangi_ev_tek_cati():
    """Depodaki verandalı evlerin yalnız aynı enli olanları tek çatı; dar verandalı ev (90 m², M-02) ayrı çatı kalır."""
    tek, ayri = set(), set()
    for yol, ie in _verandali_evler():
        ie = G.vadili_veranda(ie)
        plan = G.kur(copy.deepcopy(ie))
        (tek if any(VR.ana_catinin_devami(plan, ie, v) for v in plan.dis_verandalar) else ayri).add(yol)
    assert tek == set(TABLO) | AYNI_EV
    assert "testler/motor/veri/TK01_r08.json" in ayri


@pytest.mark.parametrize("ad, degis", [
    ("dar", {"bas_cm": 125.5}), ("egim", {"cati": {"tip": "besik", "egim_yuzde": 25}}), ("sacak", {"cati": {"tip": "besik", "sacak_cm": 20}}),
    ("tek_egim", {"cati": {"tip": "tek_yon"}})])
def test_ayri_cati_iki_parca_kalir(ad, degis, monkeypatch):
    ie = _ie(EV77)
    ie["verandalar"][0].update(degis)
    L, E = PL.is_emrinden(copy.deepcopy(ie)), _iki_parca(ie, monkeypatch)
    assert L["satirlar"] == E["satirlar"] and sum(x["kalem"].startswith("Trapez sac · ") for x in L["satirlar"]) == 2


@pytest.mark.parametrize("kaplama, kalem", [("Tek Kat Panel", "Tek kat çatı paneli · ana çatı"), ("Sandviç Panel", "Sandviç panel (100 cm kapatır) · ana çatı")])
def test_oteki_kaplamalar_da_tek_cati(kaplama, kalem, monkeypatch):
    ie = _ie(EV77)
    ie["ozellikler"] = {**(ie.get("ozellikler") or {}), "Çatı Kaplaması": kaplama}
    adet = lambda L: {x["kalem"]: x["adet"] for x in L["satirlar"] if x["grup"] == "1006" and " · " in x["kalem"]}   # noqa: E731
    tek, iki = adet(PL.is_emrinden(copy.deepcopy(ie))), adet(_iki_parca(ie, monkeypatch))
    assert tek == {kalem: 22} and sum(iki.values()) == 24


def test_osb_alani_tek_cati(monkeypatch):
    ie = _ie(EV77)
    ie["ozellikler"] = {**(ie.get("ozellikler") or {}), "Çatı Kaplaması": "OSB + Nem Bariyeri + Trapez Sac"}
    L, E = PL.is_emrinden(copy.deepcopy(ie)), _iki_parca(ie, monkeypatch)
    f = lambda R: next(x["formul"] for x in R["satirlar"] if x["kalem"].startswith("OSB") and "çatı" in x["kalem"])   # noqa: E731
    egik = (763 / 200 + 0.30) * (1 + 0.33 ** 2) ** 0.5
    assert f"çatı alanı {PL.od(2 * egik * 10.70, 1)} m²" in f(L)
    assert f"çatı alanı {PL.od(2 * egik * 11.00, 1)} m²" in f(E)       # iki parçada ana çatının veranda ucundaki 30 cm saçağı iki kez


def test_iki_ucta_veranda():
    """Ön ve arka verandası da ana çatının devamı olan beşik: iki derinlik eklenir, tek çatı kalır; yan parça yerinde kalır."""
    ana, on, arka, yan = ({"ad": "ana çatı"}, {"ad": "ön veranda çatısı", "boy_cm": 200.0, "ana_devami": True},
                          {"ad": "arka veranda çatısı", "boy_cm": 150.0, "ana_devami": True}, {"ad": "yan çatı", "boy_cm": 300.0})
    C = [(c, {"mahya_boy": m, "yuz": 2}) for c, m in ((ana, 8.33), (on, 2.3), (arka, 1.8), (yan, 3.0))]
    Ck, yazi = PL.kaplama_catilari(C)
    assert [c["ad"] for c, _o in Ck] == ["ana çatı", "yan çatı"] and Ck[0][1]["mahya_boy"] == 11.83 and Ck[0][0] is ana
    assert "ön veranda çatısı" in yazi and "arka veranda çatısı" in yazi
    assert C[0][1]["mahya_boy"] == 8.33                               # öteki satırlar ana çatının kendi ölçüsünü okur
    assert PL.kaplama_catilari([C[0], C[3]]) == ([C[0], C[3]], "")
