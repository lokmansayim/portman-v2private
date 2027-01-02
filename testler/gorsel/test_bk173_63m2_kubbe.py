"""BK-173 (D-299): 63 m² evin el çiziminden plan gelir, kubbe çizimden okunur. LLM yok; okuma kayıtlı (28 Kasım 2026 okuması, kubbe alanı
yeni şemayla eklendi). Onaylı plan: katalogdaki PA-20 (`is_emri/adaylar/PA20.json`); yalnız okunur."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from beyin import gorsel_okuma as g
from motor import geometry as G

VERI = Path(__file__).parent / "veri"
KOK = Path(__file__).resolve().parents[2]


def _okuma(**ek) -> dict:
    return json.loads((VERI / "BK173_63m2_okuma.json").read_text(encoding="utf-8")) | ek


@pytest.fixture(scope="module")
def den() -> dict:
    return g.denetle(_okuma())


@pytest.fixture(scope="module")
def onayli() -> dict:
    d = json.loads((KOK / "is_emri" / "adaylar" / "PA20.json").read_text(encoding="utf-8"))
    return d.get("is_emri", d)


def _plan(ie: dict):
    return G.kur(copy.deepcopy(ie))


def _mahaller(plan) -> dict:
    return plan.mahaller if isinstance(plan.mahaller, dict) else {m.ad: m for m in plan.mahaller}


def _yerler(plan) -> dict:
    return {(k["mahal"] or k["arasi"], k["olcu"], k["normal"]): c for k, c, _ in g._aciklik_merkezleri(plan)}


def test_63m2_cizimden_plan_gelir(den, onayli):
    """Önce: ana makas x seçiliyor, son panoda 5,25 cm kalıyor, Motor doğrulamadan geçirmiyordu. Şimdi makas onaylı plandaki gibi y."""
    assert den["sorular"] == [] and den["cizilemez"] == []
    ie = den["cevrim"]["is_emri"]
    assert ie["yapi"]["kisa_kenar"] == onayli["yapi"]["kisa_kenar"] == "y"
    assert ie["yapi"]["dis_olcu_cm"] == onayli["yapi"]["dis_olcu_cm"] == {"x": 763, "y": 835.75}
    plan, hedef = _plan(ie), _plan(onayli)
    assert min(p.boy for d in plan.duvarlar for p in d.panolar) >= g.KISA_PANO_CM
    assert G.makas_aksi_denetimi(plan, "y") == []
    a, b = _mahaller(plan), _mahaller(hedef)
    assert set(a) == set(b)
    for ad in a:
        assert a[ad].poly.area / 1e4 == pytest.approx(b[ad].poly.area / 1e4, abs=0.15), ad
    assert plan.dikmeler == hedef.dikmeler == [(753.0, 825.75, 763.0, 835.75)]         # verandanın köşe kolonu (D-38)


def test_63m2_giris_ve_veranda_penceresi_yerinde(den, onayli):
    """Verandanın duvarı onaylı plandaki gibi yarım panoyla bölünür: pencere panosu, 62,75, kapı panosu."""
    yer, hedef = _yerler(_plan(den["cevrim"]["is_emri"])), _yerler(_plan(onayli))
    for anahtar in ((("VERANDA", "YAŞAMA ALANI"), "90", None), ("YAŞAMA ALANI", "120x180", "+x"), ("YAŞAMA ALANI", "120x180", "-y")):
        assert abs(yer[anahtar] - hedef[anahtar]) <= 6.0, anahtar
    assert any("arasına yarım pano koydum" in n for n in den["notlar"])
    assert not any("dayadım" in n for n in den["notlar"])


def test_63m2_sacak_duvarinda_pencere_cizimdeki_yerinde(den, onayli):
    """Odanın ortası iki yarım aksın arasında: yatak odasında 130,5 ve 193,25, salonun arkasında 444,25 ve 507. Bayinin çizdiği yer
    (130 ve 506) hangisine yakınsa o; onaylı plandaki yerler. Banyonun penceresi makasa dik duvarda, tam ortada kalır (D-121)."""
    yer, hedef = _yerler(_plan(den["cevrim"]["is_emri"])), _yerler(_plan(onayli))
    for anahtar, cm in ((("YATAK ODASI 1", "120x120", "+y"), 130.5), (("YATAK ODASI 2", "120x120", "-y"), 130.5),
                        (("YAŞAMA ALANI", "120x120", "+y"), 507.0)):
        assert yer[anahtar] == pytest.approx(cm) == pytest.approx(hedef[anahtar]), anahtar
    assert yer[("BANYO", "60x40", "-x")] == pytest.approx(835.75 - (326.75 + 571.75) / 2, abs=0.5)
    o = _okuma()
    o["pencereler"][0]["konum_cm"] = 200.0                                      # bayi sağa yakın çizseydi
    assert _yerler(_plan(g.denetle(o)["cevrim"]["is_emri"]))[("YATAK ODASI 1", "120x120", "+y")] == pytest.approx(193.25)


def test_63m2_motor_dogrulamasindan_gecer(den, tmp_path):
    from motor import dxf_out
    ie = {**copy.deepcopy(den["cevrim"]["is_emri"]), "is_emri_no": "PM-TEST-BK173", "revizyon": 1}
    m = dxf_out.uret(ie, tmp_path, ad_govde="cizim")
    assert m["validation_passed"] is True and m["pdf"]


def test_kubbe_onayli_plandaki_yerinde(den, onayli):
    """Kubbe odanın o duvardaki parçasının ortasında; onaylı planda 72,61, çizimden 72,75 cm."""
    k, h = den["cevrim"]["is_emri"]["kubbeler"], onayli["kubbeler"]
    assert [(x["cephe"], x["mahal"]) for x in k] == [(x["cephe"], x["mahal"]) for x in h]
    assert k[0]["bas_cm"] == pytest.approx(h[0]["bas_cm"], abs=0.2)
    okunan, notlar = g._ozet(_okuma(), den)
    assert "Kubbe: Yaşama Alanı, sağda." in okunan
    assert any("Kubbeyi standart ölçüyle çizdim: eni 2,51 m, dışarı 0,59 m" in n for n in notlar)


def test_kubbenin_camlari_ikinci_kez_cizilmez(den):
    """28 Kasım okuması kubbenin üç camını ayrı pencere yazmıştı; kubbe okununca o üçü duvara konmaz. Veranda penceresi kalır."""
    o = _okuma()
    o["pencereler"] += [{"oda": "YAŞAMA ALANI", "kenar": "sag", "olcu": olcu, "adet": 1, "konum_cm": y}
                        for olcu, y in (("59x170", 541), ("105x170", 638), ("59x170", 735))]
    d = g.denetle(o)
    assert d["sorular"] == [] and d["cevrim"]["is_emri"]["acikliklar"] == den["cevrim"]["is_emri"]["acikliklar"]
    assert g.okuma_imzasi(o) == g.okuma_imzasi(_okuma())


def test_okunan_kubbe_ayrica_sorulmaz():
    """Kubbe kalıba yazıldıysa "cumba taşıyor, doğru mu" sorusu bayiye gitmez (28 Kasım okumasında vardı); kubbe okunmadıysa sorulur."""
    soru = "Sağ cephedeki 3 pencereli cumba duvardan 58.61 cm dışarı taşıyor (y 512–763 cm). Doğru mu?"
    assert g.denetle(_okuma(emin_olunamayanlar=[soru]))["sorular"] == []
    assert g.denetle(_okuma(emin_olunamayanlar=[soru], kubbeler=[]))["sorular"] == [soru]
    yer = "Kubbe hangi duvarda, emin olamadım"
    assert g.denetle(_okuma(emin_olunamayanlar=[yer]))["sorular"] == [yer]


def test_kubbesiz_okuma_bugunku_gibi():
    """Kubbe okunmadıysa İş Emri'ne ve kanonik okumaya anahtar girmez; imza aynı uzunlukta."""
    o = _okuma()
    del o["kubbeler"]
    d = g.denetle(o)
    assert d["sorular"] == [] and "kubbeler" not in d["cevrim"]["is_emri"] and "kubbeler" not in d["kanonik"]
    assert len(g.okuma_imzasi(o)) == 7 and g.okuma_imzasi(o) != g.okuma_imzasi(_okuma())
    assert g.degisenler(o, _okuma()) == ["kubbe eklendi"]


def _kubbe_yeri(konum: float | None, b1: float = 825.75) -> tuple:
    """Salonun sağ duvarı (Motor çerçevesi, y arkadan): 10'dan b1'e; b1 825,75 dış köşe."""
    mahal = [{"ad": "SALON", "konum_cm": [[319, 10.0, 758.0, b1]]}]
    kenar = {"sol": ("x", 5.0), "sag": ("x", 758.0), "arka": ("y", 10.0), "on": ("y", 825.75)}
    k = {"cephe": "sag"} | ({"konum": konum} if konum is not None else {})
    return g._kubbe_yeri(k, "SALON", mahal, kenar, 763.0, 835.75)


def test_kubbenin_yeri():
    orta = (10 + 825.75) / 2 - 125.5
    assert _kubbe_yeri(None) == (round(835.75 - orta - 251, 3), None)
    assert _kubbe_yeri(417.875 + 31.0) == _kubbe_yeri(None)                     # ortaya çeyrek panodan yakın: ortada
    assert _kubbe_yeri(600.0) == (round(835.75 - 600 - 125.5, 3), None)         # uzak: çizimdeki yerinde
    assert _kubbe_yeri(820.0)[0] == pytest.approx(10 + g.KUBBE_YAN_CM)          # köşede en az 26,375 cm duvar
    bas, soru = _kubbe_yeri(None, 300.0)
    assert bas is None and "Kubbenin eni 2,51 m" in soru and "sığmıyor" in soru


@pytest.mark.parametrize("ek,parca", [({"duvar_yuksekligi_cm": 280}, "2,80 m duvarda kubbe"), ({"yapi_turu": "celik"}, "kubbe (çelikte")])
def test_kubbe_cizilemiyorsa_soylenir(ek, parca):
    """Kubbe sessizce düşmez: 2,80 m duvarda (D-54) ve çelikte çizilemez yazılır."""
    d = g.denetle(_okuma(**ek))
    assert d["cevrim"] is None and any(parca in c for c in d["cizilemez"]), (d["sorular"], d["cizilemez"])


def test_okunan_yerlesim_gorseli(den, tmp_path):
    """Veranda penceresi verandanın duvarında, kubbenin üstünde değil; pencere dış kenardaysa bugünkü yerinde."""
    kan = den["kanonik"]
    salon = next(x for x in kan["odalar"] if x["ad"] == "YAŞAMA ALANI")
    sag = next(p for p in kan["pencereler"] if p["cephe"] == "sag")
    on = next(p for p in kan["pencereler"] if p["cephe"] == "on" and p["oda"] == "YAŞAMA ALANI")
    (x0, y0), (x1, y1) = g._ic_cephe_parcasi(salon["rects"], sag, kan["W"], kan["H"])
    assert x0 == x1 == 633 and (y0 + y1) / 2 == 190
    assert g._ic_cephe_parcasi(salon["rects"], on, kan["W"], kan["H"]) is None
    assert g.yerlesim_gorseli(_okuma(), den, tmp_path / "okunan.png").stat().st_size > 10_000
