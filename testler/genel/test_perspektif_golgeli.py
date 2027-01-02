"""Gölgeli perspektif (BK-171; `motor/genel/perspektif_golgeli.py`): evin geometrisini çizer, geometriye parça eklemez, her koşuda aynı resmi verir."""
import numpy as np
import pytest

from motor.genel import perspektif_golgeli as pg

KUCUK = dict(en=260, kat=1, gok=10, gunes=2)


def _kutu(ad, sinif, lo, hi, renk, tip=None):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    v = np.array([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], float)
    f = np.array([(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)])
    return {"ad": ad, "sinif": sinif, "tip": tip, "v": v, "f": f, "renk": [renk], "mid": np.zeros(12, int)}


EV = [_kutu("W01", "IfcWall", (0, 0, 0), (8, 5, 2.7), (0.86, 0.84, 0.79), "SOLIDWALL"),
      _kutu("CATI_tek", "IfcSlab", (-0.3, -0.3, 2.7), (8.3, 5.3, 2.8), (0.27, 0.29, 0.33), "ROOF")]
CATI = {"kenarlar": [], "duzlemler": [{"yukari": (0, 1), "egim": 0.0, "plan": [(-30, -30), (830, -30), (830, 530), (-30, 530)]}]}


def _resim(yol, sekiller=EV, t=None, **k):
    from PIL import Image
    return np.asarray(Image.open(pg.ciz(sekiller, t or {"cati": {"kaplama": "sandvic_panel"}}, CATI, yol, **{**KUCUK, **k})).convert("RGB")).astype(int)


def test_ayni_girdi_ayni_resim_ve_beyaz_zemin(tmp_path):
    a, b = _resim(tmp_path / "a.png"), _resim(tmp_path / "b.png")
    assert (a == b).all()
    assert a.shape == (160, 260, 3)
    for kose in (a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]):                    # gölge resmin kenarında kesilmez, sayfaya karışır
        assert kose.min() >= 250


def test_gunes_goren_cephe_aydinlik_ve_catida_hadve(tmp_path):
    a = _resim(tmp_path / "a.png", en=520)
    duvar = a[(a[..., 0] > a[..., 2] + 6) & (a.sum(-1) < 740)].sum(-1)         # duvar tonları
    assert duvar.max() - duvar.min() > 60                                      # ön cephe güneşte, yan cephe gölgede
    duz = _resim(tmp_path / "d.png", en=520, t={"cati": {"kaplama": "osb_kiremit"}})
    fark = np.abs(a - duz).sum(-1) > 12
    cati = (duz[..., 2] > duz[..., 0]) & (duz.sum(-1) < 400)
    assert fark[cati].mean() > 0.10 and not fark[~cati].any()                  # hadve yalnız çatı yüzünde; duvar, zemin ve gölge aynı


def test_ic_parcalar_cizilmez():
    ic = [_kutu("M01", "IfcSpace", (0, 0, 0), (1, 1, 1), (1, 0, 0)), _kutu("BOSLUK_P1", "IfcOpeningElement", (0, 0, 0), (1, 1, 1), (1, 0, 0)),
          _kutu("W05", "IfcWall", (0, 0, 0), (1, 1, 1), (1, 0, 0), "PARTITIONING"), _kutu("KAPI_IC_K2", "IfcDoor", (0, 0, 0), (1, 1, 1), (1, 0, 0)),
          _kutu("TAVAN_Salon", "IfcCovering", (0, 0, 0), (1, 1, 1), (1, 0, 0))]
    assert len(pg.ucgenler(EV + ic, {})["p"]) == len(pg.ucgenler(EV, {})["p"]) == 24


@pytest.mark.parametrize("ad, beklenen", [("altın meşe", True), ("Altın Meşe", True), ("kahverengi", False), (None, False)])
def test_pencere_rengi_kayittan(ad, beklenen):
    r = pg.pencere_rengi({"teknik_ozellikler": {"Pencere rengi": ad} if ad else {}})
    assert (r is not None) is beklenen
    if beklenen:
        assert r == pytest.approx((0xA9 / 255, 0x70 / 255, 0x2F / 255))


def test_yatik_bakista_yuzey_kenar_cizgisine_donmez():
    """Aynı düzlemdeki komşu pikseller, derinlikleri çok farklı olsa da çizgi değildir (yatık bakışta çatının arka yüzü kararıyordu)."""
    nokta = np.zeros((4, 4, 3), np.float32); nokta[..., 1] = np.arange(4)[:, None] * 0.8        # satırdan satıra 80 cm
    nrm = np.broadcast_to(np.float32([0, 0, 1]), (4, 4, 3))
    it, tur = np.zeros((4, 4), int), np.ones((4, 4), int)
    assert pg._kenar(it, nokta, nrm, tur, 2).sum() == 0
    nokta2 = nokta.copy(); nokta2[2:, :, 2] = 0.5                                              # basamak: çizgi var
    assert pg._kenar(it, nokta2, nrm, tur, 2).sum() > 0


def test_kaplamanin_hadvesi_kuraldan(tmp_path):
    """Her kaplamanın satırı var (`perspektif_sayfasi.gosterim.hadve`); yazmayan tanım kitabın standardıdır (tek kat panel, hadveli), bilinmeyen durur."""
    from motor.genel import yukleme
    assert set(pg.G["hadve"]) == set(yukleme.KAPLAMA_ADI)
    assert {k for k, v in pg.G["hadve"].items() if v is None} == {"osb_kiremit", "osb_shingle"}
    assert pg.kaplama({"cati": {}}) == "tek_kat_panel" and pg.HADVE["tek_kat_panel"] == pg.HADVE["trapez_sac"] != pg.HADVE["sandvic_panel"]
    with pytest.raises(ValueError, match="bilinmeyen"):
        _resim(tmp_path / "b.png", t={"cati": {"kaplama": "bilinmeyen"}})
