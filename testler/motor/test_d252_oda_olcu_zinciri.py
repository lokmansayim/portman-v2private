"""D-252 (BK-145; Lokman, 17 Aralık 2026 22:38:01 UTC): "gerçek mimari çizimlerdeki gibi oda ölçülerini dıştan verebilirsin"; 22:40:42 UTC:
"tam buradan koy ölçü yazıları ölçü çizgilerinin ortasında kalsın"; eskiz onayı 18 Aralık 2026 05:10:52 UTC: "onaylıyorum".

İş Emri cepheyi `cikti.oda_olcu_zinciri`'ne yazarsa akslı kat planının o kenarında oda ölçü zinciri çizilir: dış yüzden cepheye ulaşan
duvarların eksenine, oradan öteki dış yüze. Kural satırı `kurallar/prefabrik/oda_olcu_zinciri.json`; uzaklıklar oradan okunur. Hedef
`testler/motor/veri/D252_oda_olcu_zinciri_beklenen.json` onaylı eskizin çiziminden donduruldu. Anahtarı yazmayan İş Emri'nin çizimi aynen
kalır (M-02). Akslar 125,5 ızgarada kalır (Lokman, 17 Aralık 2026 22:34:13 UTC: "dış aksları bozma yani her zaman 125,5 ızgara kalsın").
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import ezdxf
import pytest

from motor import dxf_out, geometry as G

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "oda_olcu_zinciri.json").read_text(encoding="utf-8"))
DEGER = KURAL["deger"]
GIRDI = sorted(KURAL["tasiyan_evler"])
BEKLENEN = KOK / "testler" / "motor" / "veri" / "D252_oda_olcu_zinciri_beklenen.json"
TARANAN = ("is_emri/*.json", "is_emri/adaylar/*.json", "araclar/paket/girdi/*.json", "testler/motor/veri/*.json",
           "testler/havuz/is_emirleri/*.json")


def _ie(yol: str) -> dict:
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def _ciz(ie: dict, klasor: Path):
    r = dxf_out.uret(copy.deepcopy(ie), klasor, ad_govde="cizim")
    assert r["validation_passed"], r
    return ezdxf.readfile(klasor / "cizim.dxf")


def _olcu(e) -> list:
    """Ölçünün [ölçülen iki nokta, ölçü çizgisinin yeri, değer]; 0,01 cm."""
    p2, p3, b = e.dxf.defpoint2, e.dxf.defpoint3, e.dxf.defpoint
    return [round(v, 2) for v in (p2.x, p2.y, p3.x, p3.y, b.x, b.y, e.get_measurement())]


def _ozet(doc) -> dict:
    msp = doc.modelspace()
    zincir = sorted(_olcu(e) for e in msp if e.dxf.layer == "ODA_OLCU")
    aks = sorted(e.dxf.text for e in msp if e.dxftype() == "TEXT" and e.dxf.layer == "AKS_YAZI")
    return {"zincir": zincir, "aks_adlari": aks}


def _toplam(doc, deger: float):
    """Akslı kat planının (çizimin başındaki plan) genel ölçüsü: ölçülen ilk nokta planın sol alt köşesinde."""
    return next(e for e in doc.modelspace() if e.dxftype() == "DIMENSION" and e.dxf.layer == "OLCULER"
                and abs(e.get_measurement() - deger) < 1e-6 and abs(e.dxf.defpoint2.x) < 1e-6 and abs(e.dxf.defpoint2.y) < 1e-6)


@pytest.fixture(scope="module")
def cizim(tmp_path_factory):
    return {yol: _ciz(_ie(yol), tmp_path_factory.mktemp("d252")) for yol in GIRDI}


def test_kural_satiri_kodla_ayni():
    assert G.ODA_OLCU_ZINCIRI == DEGER
    for c in DEGER["cepheler"]:
        k = DEGER[c]
        assert 0 < k["olcu_noktasi_cm"] < k["zincir_cm"] < k["toplam_cm"]


def test_hedefle_ayni(cizim):
    """Onaylı eskizden dondurulan hedef: zincir parçalarının sayısı, ölçüsü ve yeri; fark 0."""
    beklenen = json.loads(BEKLENEN.read_text(encoding="utf-8"))
    assert {yol: _ozet(doc) for yol, doc in cizim.items()} == beklenen


@pytest.mark.parametrize("yol", GIRDI)
def test_parcalarin_toplami_genel_olcu(yol):
    """Her kenarda zincir dış yüzden dış yüze: parçaların toplamı genel ölçüye eşit; noktalar duvar ekseninde."""
    ie = _ie(yol)
    plan = G.kur(copy.deepcopy(ie))
    for cephe in ie["cikti"]["oda_olcu_zinciri"]:
        ns = G.oda_zinciri_noktalari(plan, cephe)
        boy = plan.W if cephe == "on" else plan.H
        assert ns[0] == 0.0 and abs(ns[-1] - boy) < 1e-6 and ns == sorted(ns) and len(ns) >= 3
        assert abs(sum(b - a for a, b in zip(ns, ns[1:])) - boy) < 1e-6
        yon = "y" if cephe == "on" else "x"
        eksenler = {round(d.c, 4) for d in plan.duvarlar if d.yon == yon}
        assert all(round(v, 4) in eksenler for v in ns[1:-1])


def test_bahadir_gardasim_60m2(cizim):
    """Onaylı eskizin sayıları: önde 323,75 + 449,25 = 773; solda 256 + 188,25 + 318,75 = 763."""
    z = _ozet(cizim[GIRDI[0]])["zincir"]
    yatay = sorted(o[6] for o in z if o[1] == o[3]); dusey = [o[6] for o in sorted(z, key=lambda o: o[1]) if o[0] == o[2]]
    assert yatay == [323.75, 449.25] and dusey == [256.0, 188.25, 318.75]


def test_yazi_cizginin_ortasinda_ve_yer(cizim):
    """Lokman: "ölçü yazıları ölçü çizgilerinin ortasında kalsın". Yazının orta noktası ölçü çizgisinin üstünde; zincir aks adı ile toplam
    ölçünün arasında; önde toplam ölçü kural satırındaki yerde."""
    doc = cizim[GIRDI[0]]
    msp = doc.modelspace()
    n = 0
    for e in msp:
        if e.dxf.layer != "ODA_OLCU":
            continue
        n += 1
        yatay = abs(e.dxf.get("angle", 0.0)) < 1e-6
        k = DEGER["on" if yatay else "sol"]
        cizgi = e.dxf.defpoint.y if yatay else e.dxf.defpoint.x
        assert abs(cizgi + k["zincir_cm"]) < 1e-6
        yazi = [g for g in e.get_geometry_block() if g.dxftype() == "MTEXT"]
        assert len(yazi) == 1
        orta = yazi[0].dxf.insert.y if yatay else yazi[0].dxf.insert.x
        assert abs(orta - cizgi) < 1.0, (orta, cizgi)                # yazı çizginin ortasında (dimtad 0), üstünde değil
    assert n == 5
    assert abs(_toplam(doc, 773.0).dxf.defpoint.y + DEGER["on"]["toplam_cm"]) < 1e-6
    assert abs(_toplam(doc, 763.0).dxf.defpoint.x + DEGER["sol"]["toplam_cm"]) < 1e-6


def test_akslar_125_5_izgarada(cizim):
    """Aks adlarında üssülü ad yok; ana akslar 125,5 arayla (pano dayanakları `ek_akslar_cm.x_yardimci` altında, çizime çıkmaz)."""
    for yol, doc in cizim.items():
        adlar = _ozet(doc)["aks_adlari"]
        assert not any("′" in a for a in adlar), adlar
        G.kur(copy.deepcopy(_ie(yol)))
        for yon in ("x", "y"):
            v = G.ana_akslar(yon)
            assert all(abs((b - a) - G.MOD) < 1e-6 for a, b in zip(v[:-2], v[1:-1])), v


def test_anahtarsiz_cizim_aynen(tmp_path):
    """Anahtarı yazmayan İş Emri'nde zincir ve ODA_OLCU katmanı yok; toplam ölçüler eski yerinde (85 ve 115). Öteki her şey aynı."""
    ie = _ie(GIRDI[0])
    (tmp_path / "a").mkdir(); (tmp_path / "b").mkdir()
    d1 = _ciz(ie, tmp_path / "a")
    del ie["cikti"]["oda_olcu_zinciri"]
    d0 = _ciz(ie, tmp_path / "b")
    assert "ODA_OLCU" not in d0.layers and not [e for e in d0.modelspace() if e.dxf.layer == "ODA_OLCU"]
    assert abs(_toplam(d0, 773.0).dxf.defpoint.y + 85) < 1e-6 and abs(_toplam(d0, 763.0).dxf.defpoint.x + 115) < 1e-6

    def imza(d):
        return sorted((e.dxftype(), e.dxf.layer) for e in d.modelspace() if e.dxf.layer != "ODA_OLCU")
    assert imza(d0) == imza(d1)


def test_depoda_baska_ev_tasimiyor():
    """Yeni kural yalnız bu eve anahtarla girer (Lokman, 6 Aralık 2026 11:51:57 UTC): depodaki öteki İş Emri'lerinde anahtar yok."""
    tasiyan = []
    for desen in TARANAN:
        for yol in sorted(KOK.glob(desen)):
            try:
                ie = json.loads(yol.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(ie, dict) and isinstance(ie.get("cikti"), dict) and "oda_olcu_zinciri" in ie["cikti"]:
                tasiyan.append(str(yol.relative_to(KOK)))
    assert tasiyan == GIRDI


def test_yanlis_yazim_acik_hata(tmp_path):
    """K21: onaysız cephe, liste olmayan değer ve iç pano ölçüleri açık plan sessizce yutulmaz."""
    ie = _ie(GIRDI[0])
    for boz in (lambda d: d["cikti"].__setitem__("oda_olcu_zinciri", ["arka"]),
                lambda d: d["cikti"].__setitem__("oda_olcu_zinciri", "on"),
                lambda d: d["cikti"].__setitem__("oda_olcu_zinciri", ["on", "on"]),
                lambda d: d["cikti"].__setitem__("oda_olcu_zinciri", []),
                lambda d: d["cikti"].pop("plan_olcusu")):
        d = copy.deepcopy(ie); boz(d)
        with pytest.raises(G.IsEmriHatasi):
            G.kur(d)


def test_kurali_olmayan_ev_acik_hata(tmp_path):
    """K21: taşan verandalı (ya da girintili) evde ve kenara ulaşan iç duvarı olmayan evde kural yok; Motor çizmeden önce durur, dosya
    yazmaz (K23)."""
    ie = _ie("testler/motor/veri/TK01_r08.json")
    plan = G.kur(copy.deepcopy(ie))
    assert plan.girintili or plan.dis_verandalar
    ie.setdefault("cikti", {}).update(plan_olcusu="en_boy", oda_olcu_zinciri=["on", "sol"])
    with pytest.raises(G.IsEmriHatasi):
        dxf_out.uret(ie, tmp_path, ad_govde="cizim")
    assert not list(tmp_path.glob("*.pdf")) and not list(tmp_path.glob("*.dxf"))
