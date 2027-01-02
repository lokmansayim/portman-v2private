"""D-297 (İE-54, üçüncü adım; Lokman, 2 Ocak 2027). 07:54:35 UTC: "koltuklarda öyle pencerelerin açılış yönüne göre koyuluyor". Salon eskizi
kartı 09:11:13 UTC: "2. resim: kanadın önü boş".

İş Emri `cikti.tefris`'e "salon" yazarsa (mutfakla birlikte) akslı kat planına (A4) ve bayi plan görseline yemek masası, televizyon ünitesi,
iki koltuk ve sehpa çizilir; ön pencerenin odaya açılan kanadının önü boş kalır. Kural `kurallar/prefabrik/tefris.json › deger.salon`, hedef
`testler/motor/veri/D297_salon_beklenen.json`.
"""
from __future__ import annotations

import copy
import json

import ezdxf
import pytest
from ezdxf import bbox as ebbox
from shapely.geometry import box

from motor import bayi_gorseli as BG, dxf_out, geometry as G, tefris as TF
from testler.motor.test_d295_tefris import DEGER, KOK, _cevir, _ciz, _esyalar, _ie, _tum_varliklar

EV = "testler/motor/veri/D297_P6001_salon.json"
MUTFAKLI = "testler/motor/veri/D296_P6001_mutfak.json"
BEKLENEN = KOK / "testler" / "motor" / "veri" / "D297_salon_beklenen.json"
S = DEGER["salon"]
ODA = "YASAM ALANI"
SALON_ADLARI = [TF.ADLAR[t] for t in TF.ODA_ESYASI["salon"]]
KANAT = (514.75, 261.0, 574.75, 321.0)                       # ön pencerenin odaya açılan sol kanadı (cm)
# seçilen eskizdeki yerler (cm; `60m2_salon_eskiz.png`, 2 numara); koltuk eskizde kanattan 4 cm, kuralda 5 cm uzakta
ESKIZ = {"TV_UNITESI": (733, 315, 763, 465), "YEMEK_MASASI": (638, 470, 763, 599), "KOLTUK_PENCERE": (580, 272, 727, 347),
         "SEHPA": (581, 387, 651, 457), "KOLTUK_TV": (473, 325, 548, 473)}


@pytest.fixture(scope="module")
def cizim(tmp_path_factory):
    k = tmp_path_factory.mktemp("d297")
    return {"salonlu": _ciz(_ie(EV), k / "a"), "yalin": _ciz(_ie(MUTFAKLI), k / "b"), "klasor": k}


def _salon(doc) -> dict:
    return {ad: k for ad, k in _esyalar(doc).items() if ad in SALON_ADLARI}


def _onler(doc) -> dict:
    """Eşyanın sırtının ve önünün ortası, dosyadaki bloktan."""
    out = {}
    for e in doc.modelspace().query(f'INSERT[layer=="{DEGER["katman"]}"]'):
        ad = e.dxf.name.removeprefix("TEFRIS_")
        if ad in SALON_ADLARI:
            b = TF.blok({v: k for k, v in TF.ADLAR.items()}[ad]); W = e.matrix44()
            out[ad] = {k: [round(c, 2) + 0.0 for c in tuple(W.transform((0, v, 0)))[:2]] for k, v in {"sirt": 0, "on": b["derinlik_cm"]}.items()}
    return out


def test_girdi_yalniz_salonla_ayrilir():
    a, b = _ie(EV), _ie(MUTFAKLI)
    assert a["cikti"]["tefris"] == ["banyo", "mutfak", "salon"]
    a["cikti"]["tefris"] = ["banyo", "mutfak"]
    assert a == b


def test_hedefle_ayni(cizim):
    """Dosyadan ölçülen beş eşyanın yeri ve yönü hedefle aynı; fark 0. Banyo ve mutfak, onaylı mutfaklı çizimle aynı."""
    beklenen = json.loads(BEKLENEN.read_text(encoding="utf-8"))[EV]
    assert {"esyalar": _salon(cizim["salonlu"]), "yonler": _onler(cizim["salonlu"])} == beklenen
    assert {ad: k for ad, k in _esyalar(cizim["salonlu"]).items() if ad not in SALON_ADLARI} == _esyalar(cizim["yalin"])


def test_secilen_eskizle_ayni_yer(cizim):
    e = _salon(cizim["salonlu"])
    assert sorted(e) == sorted(ESKIZ)
    for ad, k in ESKIZ.items():
        assert all(abs(a - b) <= 1.1 for a, b in zip(e[ad], k)), (ad, e[ad], k)


def test_kanadin_onu_bos(cizim):
    """Lokman: "koltuklarda öyle pencerelerin açılış yönüne göre". Hesaplanan kanat, ön görünüşteki pencere bloğunun açılan yarısıdır; hiçbir
    eşya kanadın, giriş kapısının önüne gelmez; iki koltuk kanattan 5 cm uzakta."""
    plan = G.kur(_ie(EV))
    (k,) = [TF.pencere_kanadi(p, a) for p in plan.panolar for a in p.aciklar if a.tur == "pencere" and a.mahal == ODA and a.disari_normal == "-y"]
    assert tuple(round(v, 2) for v in k.intersection(plan.mahaller[ODA].poly).bounds) == KANAT
    blok = cizim["salonlu"].blocks["kaynak-on-pencere"]                         # ön görünüşteki pencere: kırmızı açılım çizgileri sol yarıda
    kirmizi = ebbox.extents([e for e in blok if e.dxf.color == 1]); en = ebbox.extents(list(blok))
    assert kirmizi.has_data and kirmizi.extmax.x < en.center.x
    E = {ad: box(*v) for ad, v in _salon(cizim["salonlu"]).items()}
    for ad, e in E.items():
        assert e.intersection(box(*KANAT)).area == 0 and all(e.intersection(o).area == 0 for o in TF.kapi_onleri(plan, ODA)), ad
    assert round(E["KOLTUK_PENCERE"].bounds[0] - KANAT[2], 2) == round(E["KOLTUK_TV"].bounds[1] - KANAT[3], 2) == S["kanat_payi_cm"] == 5


def test_tezgah_onu_ve_gecis(cizim):
    """Tezgâhın önünde 94 cm, koltuğun arkasında en az 90 cm (giriş kapısının boşluğu) geçiş."""
    e = _salon(cizim["salonlu"]); oda = G.kur(_ie(EV)).mahaller[ODA].poly.bounds
    assert round(oda[3] - 60 - e["YEMEK_MASASI"][3], 2) == S["tezgah_onu_cm"] == 94
    assert e["KOLTUK_TV"][0] - oda[0] >= S["gecis_cm"] == 90


def test_duvar_kapi_pencere_liste_ayni(cizim):
    """Salon yalnız eklenir: mobilya dışındaki tek fark akslı plandaki oda yazısının yeri; malzeme sayımı aynı."""
    a, b = _tum_varliklar(cizim["salonlu"]), _tum_varliklar(cizim["yalin"])
    assert len(a) == len(b) and {(t, k, y) for t, k, _ad, y, _yer in set(a) ^ set(b)} <= {("TEXT", "ODA_ADLARI", "21,61 m²"), ("TEXT", "ODA_ADLARI", ODA)}
    bom = lambda k: json.loads((cizim["klasor"] / k / "bom.json").read_text("utf-8"))
    assert bom("a") == bom("b")


def test_oda_yazisi_esyaya_degmez(cizim):
    doc = cizim["salonlu"]; oda = G.kur(_ie(EV)).mahaller[ODA].poly
    yazilar = [t for t in doc.modelspace().query('TEXT[layer=="ODA_ADLARI"]') if t.dxf.text in (ODA, "21,61 m²") and box(t.dxf.align_point.x - .1,
               t.dxf.align_point.y - .1, t.dxf.align_point.x + .1, t.dxf.align_point.y + .1).within(oda)]
    assert len(yazilar) == 2
    for t in yazilar:
        k = box(*dxf_out.Cizici._yazi_kutusu(t.dxf.text, t.dxf.align_point, t.dxf.height, 0.0))
        assert oda.contains(k) and all(k.distance(box(*e)) >= S["yazi_payi_cm"] - 0.01 for e in _salon(doc).values()), t.dxf.text


def test_bayi_gorseli(tmp_path, monkeypatch):
    """Plan görselinde eşyalar A4 ile aynı kaynaktan; oda yazısı iki satır, alt alta; hiçbir yazı eşyaya ve duvara binmez."""
    import matplotlib.pyplot as plt
    tut = {}
    monkeypatch.setattr(BG.plt, "close", lambda f: tut.setdefault("fig", f))
    BG.plan_gorseli(_ie(EV), tmp_path / "p.png")
    fig = tut["fig"]; ax = fig.axes[0]; rnd = fig.canvas.get_renderer(); ters = ax.transData.inverted()

    def kutu(t):
        b = t.get_window_extent(rnd)
        (x0, y0), (x1, y1) = ters.transform([(b.x0, b.y0), (b.x1, b.y1)])
        return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
    plan = G.kur(_ie(EV)); E = TF.yerlestir(plan); duvar = BG._duvar_ve_pencereler(plan)
    assert [e["tur"] for e in E] == [t for o in ("banyo", "mutfak", "salon") for t in TF.ODA_ESYASI[o]]
    makine = {v[1] for v in DEGER["mutfak"]["yazi"].values()}
    for t in ax.texts:
        if t.get_text() not in makine:
            assert all(kutu(t).intersection(box(*e["kutu"])).area < 1e-6 for e in E) and kutu(t).intersection(duvar).area < 1e-6, t.get_text()
    ad, alan = [next(t for t in ax.texts if t.get_text() == y) for y in (ODA, "21,6 m²")]
    assert ad.get_position()[0] == alan.get_position()[0] and ad.get_position()[1] - alan.get_position()[1] == pytest.approx(30)
    assert all(kutu(t).within(plan.mahaller[ODA].poly) and t.get_fontsize() >= BG.YAZI_EN_KUCUK_PT for t in (ad, alan))
    cizgi = [l for l in ax.lines if l.get_color() == DEGER["gorsel_rengi"]]
    assert len(cizgi) == sum(len(TF.cizgiler(e)) for e in E)
    monkeypatch.undo(); plt.close(fig)


def test_buzdolabi_oteki_ucta_acik_hata():
    """Tezgâh öteki yan duvarda biterse o duvar hole açıktır: masa ve televizyon için boydan boya duvar yok, kural yok."""
    ie = _ie(EV); ie["cikti"]["mutfak"]["buzdolabi"] = "sag"
    with pytest.raises(G.IsEmriHatasi, match="salon: YASAM ALANI: sol duvar"):
        TF.yerlestir(G.kur(ie))


def _tasi(dx, dy=0.0):
    return lambda e: e.translate(dx, dy, 0)


@pytest.mark.parametrize("ad, islem, hata", [
    ("YEMEK_MASASI", _tasi(0, 20), "tezgâhın önündeki geçiş 74.00 cm / beklenen 94 cm"),
    ("YEMEK_MASASI", _tasi(-10), "YEMEK_MASASI ile yan duvar arası 10.00 cm"),
    ("TV_UNITESI", _cevir, "TV_UNITESI yönü yanlış"),
    ("TV_UNITESI", _tasi(0, 60), "TV_UNITESI pencerenin önüne geliyor"),
    ("TV_UNITESI", _tasi(0, 20), "YEMEK_MASASI ile TV_UNITESI çakışıyor"),
    ("KOLTUK_PENCERE", _tasi(-20), "KOLTUK_PENCERE pencerenin açılan kanadının önüne geliyor"),
    ("KOLTUK_PENCERE", _tasi(0, -5), "KOLTUK_PENCERE ile duvar arası 6.00 cm / beklenen 11 cm"),
    ("KOLTUK_PENCERE", _cevir, "KOLTUK_PENCERE yönü yanlış"),
    ("KOLTUK_TV", _tasi(-60), "koltuğun arkasında 90 cm geçiş kalmıyor"),
    ("KOLTUK_TV", _tasi(-90), "KOLTUK_TV kapının önüne geliyor"),
    ("KOLTUK_TV", _cevir, "KOLTUK_TV yönü yanlış"),
    ("SEHPA", _tasi(-8), "SEHPA ile KOLTUK_TV arası 25.00 cm / beklenen 33 cm"),
    ("SEHPA", _tasi(0, 300), "SEHPA ile"),
    ("SEHPA", lambda e: setattr(e.dxf, "yscale", 0.5), "SEHPA katalog boyunda değil"),
    ("SEHPA", lambda e: e.doc.modelspace().delete_entity(e), "salon eşyası"),
])
def test_denetim_bozuk_salonu_yakalar(cizim, ad, islem, hata):
    """Motor'un kaydedilmiş DXF denetimi (K23) yeri, yönü, boyu, aralıkları ve adedi dosyadan ölçer."""
    plan = G.kur(_ie(EV)); limit = plan.W + 150.0
    assert TF.denetle(cizim["salonlu"], plan, limit) == []
    doc = ezdxf.readfile(cizim["klasor"] / "a" / "cizim.dxf")
    (e,) = [e for e in doc.modelspace().query("INSERT") if e.dxf.name == "TEFRIS_" + ad]
    islem(e)
    assert hata in " ".join(TF.denetle(doc, plan, limit))


def test_istenmeyen_salon_bildirilir(cizim):
    plan = G.kur(_ie(MUTFAKLI))
    assert "istenmeyen 5 salon eşyası" in " ".join(TF.denetle(cizim["salonlu"], plan, plan.W + 150.0))


@pytest.mark.parametrize("liste", [["salon"], ["banyo", "salon"], ["mutfak", "salon", "salon"]])
def test_yanlis_yazim_acik_hata(liste):
    """K21: salon yalnız mutfakla birlikte; tekrar yok."""
    ie = _ie(EV); ie["cikti"]["tefris"] = liste
    if "mutfak" not in liste:
        del ie["cikti"]["mutfak"]
    with pytest.raises(G.IsEmriHatasi, match="tefris"):
        G.kur(ie)


def _pencere(ie, duvar):
    return next(a for a in ie["acikliklar"] if a.get("mahal") == ODA and a.get("duvar") == duvar)


@pytest.mark.parametrize("boz, hata", [
    (lambda ie: _pencere(ie, "on").update(olcu="120x120"), "penceresi 120x120"),
    (lambda ie: _pencere(ie, "on").update(acilis="surgulu"), "iki bölmeli 120x180"),
    (lambda ie: _pencere(ie, "on").update(bolmeler=[{"tur": "sabit", "en_cm": 60}, {"tur": "kanat", "mentese": "sag", "en_cm": 60}]), "iki bölmeli 120x180"),
    (lambda ie: ie["acikliklar"].remove(_pencere(ie, "on")), "on duvarda 0 pencere"),
    (lambda ie: _pencere(ie, "sag").update(olcu="120x180"), "YEMEK_MASASI pencerenin önüne geliyor"),       # yerden 20 cm: masa önünde duramaz
    (lambda ie: _pencere(ie, "sag").update(pano=1), "TV_UNITESI pencerenin önüne geliyor"),
])
def test_kurali_olmayan_salon_acik_hata(tmp_path, boz, hata):
    """K21: onaylı örneğe uymayan pencerede Motor yer uydurmaz; dosya yazmadan durur (K23)."""
    ie = copy.deepcopy(_ie(EV)); boz(ie)
    with pytest.raises(G.IsEmriHatasi, match=hata):
        dxf_out.uret(ie, tmp_path, ad_govde="cizim")
    assert not list(tmp_path.glob("*.pdf")) and not list(tmp_path.glob("*.dxf"))


@pytest.mark.parametrize("eksen", [None, "x", "y"])
@pytest.mark.parametrize("dolap", ["sol", "sag"])
def test_baska_planda_sessizce_yanlis_cizmez(eksen, dolap):
    """Aynı evin katalogdaki eski planı ve simetrileri onaylı örneğe uymaz (kanat ters yanda ya da salon kısa): Motor yer uydurmaz, durur."""
    from beyin import varyant
    ie = json.loads((KOK / "is_emri" / "P6001_2plus1_6x6.json").read_text(encoding="utf-8"))
    ie["cikti"] = {**(ie.get("cikti") or {}), "plan_olcusu": "en_boy", "tefris": ["mutfak", "salon"],
                   "mutfak": {"mahal": ODA, "duvar": "arka", "buzdolabi": dolap}}
    plan = G.kur(varyant.ayna(ie, eksen) if eksen else ie)
    with pytest.raises(G.IsEmriHatasi, match="kural yok"):
        TF.yerlestir(plan)
