"""D-296 (İE-54, ikinci adım; Lokman, 2 Ocak 2027). 08:46:09 UTC: "her tezgah arasına pencere koyulur diye bir kural yok bu durum opsiyonel".
08:47:18 UTC, eskizde tezgâhın sağındaki 121 cm için: "bu boşluk niye var buraya ne koyabilir"; kart 08:50:22 UTC: "Tezgâh uzasın, iki makine".
08:56:31 UTC: "pencereyi kaldır kör cephelerde genelde pencere olmaz".

İş Emri `cikti.tefris`'e "mutfak" ve `cikti.mutfak: {mahal, duvar, buzdolabi}` yazarsa akslı kat planına (A4) ve bayi plan görseline buzdolabı,
tezgâh, ocak, evye, bulaşık ve çamaşır makinesi çizilir. Motor pencere eklemez; mutfağın duvarı penceresizdir (kör cephe).
Kural `kurallar/prefabrik/tefris.json › deger.mutfak`, hedef `testler/motor/veri/D296_mutfak_beklenen.json`.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import ezdxf
import pytest
from shapely.geometry import box

from motor import bayi_gorseli as BG, dxf_out, geometry as G, tefris as TF
from testler.motor.test_d295_tefris import DEGER, KOK, _aynala, _cevir, _ciz, _esyalar, _ie, _tum_varliklar, _yonler

EV = "testler/motor/veri/D296_P6001_mutfak.json"
BEKLENEN = KOK / "testler" / "motor" / "veri" / "D296_mutfak_beklenen.json"
M = DEGER["mutfak"]
ODA = "YASAM ALANI"
PENCERE = {"tur": "pencere", "olcu": "120x100", "mahal": ODA, "duvar": "arka", "pano": 1}
MUTFAK_ADLARI = [TF.ADLAR[t] for t in TF.ODA_ESYASI["mutfak"]]
# seçilen eskizdeki yerler (cm; `60m2_mutfak_bosluk_secenekleri.png`, 1 numara): x0, x1. Makineler eskizde 60,65, kuralda 60 cm.
ESKIZ = {"BUZDOLABI": (326.7, 396.7), "TEZGAH": (401.7, 763.0), "OCAK": (416.7, 476.7), "EVYE": (501.7, 601.7),
         "BULASIK_MAKINESI": (641.7, 702.4), "CAMASIR_MAKINESI": (702.4, 763.0)}


@pytest.fixture(scope="module")
def cizim(tmp_path_factory):
    k = tmp_path_factory.mktemp("d296")
    yalin = _ie(EV); yalin["cikti"]["tefris"] = ["banyo"]; del yalin["cikti"]["mutfak"]
    return {"mutfakli": _ciz(_ie(EV), k / "a"), "yalin": _ciz(yalin, k / "b"), "klasor": k}


def _mutfak(doc) -> dict:
    return {ad: k for ad, k in _esyalar(doc).items() if ad in MUTFAK_ADLARI}


def test_girdi_yalniz_mutfakla_ayrilir():
    """Mutfak girdisi, onaylı banyo girdisinin aynısıdır; fark yalnız iki mutfak anahtarı. Pencere sayısı aynı."""
    a, b = _ie(EV), _ie()
    assert a["cikti"].pop("mutfak") == {"mahal": ODA, "duvar": "arka", "buzdolabi": "sol"}
    assert a["cikti"]["tefris"] == ["banyo", "mutfak"]
    a["cikti"]["tefris"] = ["banyo"]
    assert a == b


def test_hedefle_ayni(cizim):
    """Dosyadan ölçülen altı eşyanın yeri ve yönü hedefle aynı; fark 0. Banyo da onaylı hedefiyle aynı."""
    beklenen = json.loads(BEKLENEN.read_text(encoding="utf-8"))[EV]
    banyo = json.loads((KOK / "testler/motor/veri/D295_tefris_beklenen.json").read_text(encoding="utf-8"))["testler/motor/veri/D295_P6001_tefris.json"]
    e, y = _esyalar(cizim["mutfakli"]), _mutfak_yonleri(cizim["mutfakli"])
    assert {"esyalar": _mutfak(cizim["mutfakli"]), "yonler": y} == beklenen
    assert {ad: k for ad, k in e.items() if ad not in MUTFAK_ADLARI} == banyo["esyalar"]


def _mutfak_yonleri(doc) -> dict:
    """Sırtın ve önün ortası, blokta u < 0 yanındaki sırt köşesi (buzdolabı tarafı; evyede gözün köşesi)."""
    out = {}
    for e in doc.modelspace().query(f'INSERT[layer=="{DEGER["katman"]}"]'):
        ad = e.dxf.name.removeprefix("TEFRIS_")
        if ad in MUTFAK_ADLARI:
            t = {v: k for k, v in TF.ADLAR.items()}[ad]; b = TF.blok(t, M["tezgah_en_cok_cm"]); W = e.matrix44()
            out[ad] = {k: [round(c, 2) + 0.0 for c in tuple(W.transform((u, v, 0)))[:2]]
                       for k, (u, v) in {"sirt": (0, 0), "on": (0, b["derinlik_cm"]), "dolap_yani": (-b["en_cm"] / 2, 0)}.items()}
    return out


def test_secilen_eskizle_ayni_yer(cizim):
    e = _mutfak(cizim["mutfakli"])
    for ad, (x0, x1) in ESKIZ.items():
        pay = 1.4 if "MAKINESI" in ad else 0.1
        assert abs(e[ad][0] - x0) <= pay and abs(e[ad][2] - x1) <= pay, (ad, e[ad])
        assert 687.9 <= e[ad][1] and e[ad][3] <= 753.05, ad                     # sırtları arka duvarda
    y = _mutfak_yonleri(cizim["mutfakli"])
    assert y["EVYE"]["dolap_yani"][0] < y["EVYE"]["sirt"][0]                    # evyenin gözü ocağın yanında, damlalığı makinelerin yanında


def test_pencere_eklenmez(cizim):
    """Lokman, 08:46:09 "opsiyonel", 08:56:31 "pencereyi kaldır kör cephelerde genelde pencere olmaz": malzeme sayımı mutfaksız çizimle aynı,
    arka cephede pencere yok."""
    bom = lambda k: json.loads((cizim["klasor"] / k / "bom.json").read_text("utf-8"))
    assert bom("a") == bom("b")
    plan = G.kur(_ie(EV))
    assert not [a for p in plan.panolar for a in p.aciklar if a.tur == "pencere" and a.disari_normal == "+y"]


def test_duvar_kapi_pencere_yazi_ayni(cizim):
    """Mutfak yalnız eklenir: katmanı dışındaki bütün varlıklar (oda yazıları dahil) mutfaksız çizimle aynı."""
    assert _tum_varliklar(cizim["mutfakli"]) == _tum_varliklar(cizim["yalin"])


def test_makine_adlari_ve_oda_yazisi(cizim):
    """A4'te makinelerin kısa adı kendi kutusunda; oda yazısı eşyaya binmiyor ve iki satır (tek satır yalnız banyoda)."""
    doc = cizim["mutfakli"]; K = {ad: box(*k) for ad, k in _mutfak(doc).items()}
    for t in ("bulasik", "camasir"):
        (y,) = [e for e in doc.modelspace().query(f'TEXT[layer=="{DEGER["katman"]}"]') if e.dxf.text == M["yazi"][t][0]]
        kutu = box(*dxf_out.Cizici._yazi_kutusu(y.dxf.text, y.dxf.align_point, y.dxf.height, 0.0))
        assert K[TF.ADLAR[t]].contains(kutu) and y.dxf.height >= 14
    oda = G.kur(_ie(EV)).mahaller[ODA].poly
    yazilar = [t for t in doc.modelspace().query('TEXT[layer=="ODA_ADLARI"]') if box(t.dxf.align_point.x - .1, t.dxf.align_point.y - .1,
               t.dxf.align_point.x + .1, t.dxf.align_point.y + .1).within(oda)]
    assert sorted(t.dxf.text for t in yazilar) == ["21,61 m²", ODA] and yazilar[0].dxf.align_point.y != yazilar[1].dxf.align_point.y
    for t in yazilar:
        k = box(*dxf_out.Cizici._yazi_kutusu(t.dxf.text, t.dxf.align_point, t.dxf.height, 0.0))
        assert all(k.intersection(e).area < 1e-6 for e in K.values())


def test_bayi_gorseli(tmp_path, monkeypatch):
    """Plan görselinde altı eşya A4 ile aynı kaynaktan; makinelerin açık adı kendi kutusunda; hiçbir yazı mutfağa binmiyor."""
    import matplotlib.pyplot as plt
    ie, tut = _ie(EV), {}
    monkeypatch.setattr(BG.plt, "close", lambda f: tut.setdefault("fig", f))
    BG.plan_gorseli(ie, tmp_path / "p.png")
    fig = tut["fig"]; ax = fig.axes[0]; rnd = fig.canvas.get_renderer(); ters = ax.transData.inverted()

    def kutu(t):
        b = t.get_window_extent(rnd)
        (x0, y0), (x1, y1) = ters.transform([(b.x0, b.y0), (b.x1, b.y1)])
        return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
    E = TF.yerlestir(G.kur(ie)); K = {e["tur"]: box(*e["kutu"]) for e in E}
    assert [e["tur"] for e in E] == list(TF.ODA_ESYASI["banyo"] + TF.ODA_ESYASI["mutfak"])
    acik = {M["yazi"][t][1]: t for t in ("bulasik", "camasir")}
    gorulen = []
    for t in ax.texts:
        if t.get_text() in acik:
            gorulen.append(t.get_text())
            assert K[acik[t.get_text()]].contains(kutu(t)) and t.get_fontsize() >= BG.YAZI_EN_KUCUK_PT
        else:
            assert all(kutu(t).intersection(k).area < 1e-6 for k in K.values()), t.get_text()
    assert sorted(gorulen) == sorted(acik)
    cizgi = [l for l in ax.lines if l.get_color() == DEGER["gorsel_rengi"]]
    assert len(cizgi) == sum(len(TF.cizgiler(e)) for e in E)
    monkeypatch.undo(); plt.close(fig)


def test_buzdolabi_oteki_ucta_aynali():
    """`buzdolabi: sag`: sıra duvarın öteki ucundan başlar, yerler aynalanır (ölçüler aynı)."""
    ie = _ie(EV); ie["cikti"]["mutfak"]["buzdolabi"] = "sag"
    a = {e["tur"]: e["kutu"] for e in TF.yerlestir(G.kur(_ie(EV)))}; b = {e["tur"]: e["kutu"] for e in TF.yerlestir(G.kur(ie))}
    for t in TF.ODA_ESYASI["mutfak"]:
        assert [round(326.75 + 763.0 - v, 6) for v in (a[t][2], a[t][0])] == [round(v, 6) for v in (b[t][0], b[t][2])], t


def test_kapi_onu_bos():
    """Kapının önündeki kare (boşluğun eni kadar) iki menteşe yönünü de kapsar; mutfak ona değmez."""
    plan = G.kur(_ie(EV)); E = {e["tur"]: box(*e["kutu"]) for e in TF.yerlestir(plan)}
    onler = TF.kapi_onleri(plan, ODA)
    assert len(onler) == 1 and onler[0].bounds == (344.0, 161.0, 434.0, 351.0)
    assert all(k.intersection(o).area == 0 for k in E.values() for o in onler if k.centroid.y > 400)


def _tasi(dx, dy=0.0):
    return lambda e: e.translate(dx, dy, 0)


@pytest.mark.parametrize("ad, islem, hata", [
    ("BUZDOLABI", _tasi(3), "BUZDOLABI duvarın yazılan ucunda değil"),
    ("BUZDOLABI", _cevir, "BUZDOLABI sırtı arka duvarda değil"),
    ("TEZGAH", _tasi(-4), "TEZGAH buzdolabından öteki duvara kadar değil"),
    ("TEZGAH", _tasi(0, -6), "TEZGAH sırtı arka duvarda değil"),
    ("OCAK", _tasi(40), "sırayla değil ya da birbirine giriyor"),
    ("EVYE", _aynala, "EVYE aynalı: gözü ocağın yanında değil"),
    ("OCAK", _aynala, "OCAK aynalı"),
    ("BUZDOLABI", _aynala, "BUZDOLABI aynalı"),
    ("OCAK", _tasi(10), "OCAK tezgâhın ucundan 15 cm'de değil (10.00 cm kaçık)"),
    ("EVYE", _tasi(-20), "EVYE tezgâhın ucundan 100 cm'de değil (20.00 cm kaçık)"),
    ("EVYE", _tasi(60), "sırayla değil ya da birbirine giriyor"),
    ("CAMASIR_MAKINESI", _tasi(5), "odanın dışına taşıyor"),
    ("BULASIK_MAKINESI", _tasi(-5), "makineler tezgâhın ucunda yan yana değil"),
    ("BULASIK_MAKINESI", lambda e: setattr(e.dxf, "xscale", 0.5), "BULASIK_MAKINESI kendi boyunda değil"),
    ("OCAK", lambda e: e.doc.modelspace().delete_entity(e), "mutfak eşyası"),
])
def test_denetim_bozuk_mutfagi_yakalar(cizim, ad, islem, hata):
    """Motor'un kaydedilmiş DXF denetimi (K23) yeri, yönü, boyu, sırayı ve adedi dosyadan ölçer."""
    plan = G.kur(_ie(EV)); limit = plan.W + 150.0
    assert TF.denetle(cizim["mutfakli"], plan, limit) == []
    doc = ezdxf.readfile(cizim["klasor"] / "a" / "cizim.dxf")
    (e,) = [e for e in doc.modelspace().query("INSERT") if e.dxf.name == "TEFRIS_" + ad]
    islem(e)
    assert hata in " ".join(TF.denetle(doc, plan, limit))


def test_denetim_plani_da_okur(cizim):
    """Dosya aynı, plan farklıysa denetim susmaz: yan duvarda tezgâhın önüne gelen pencere ve arka duvarda pencere."""
    for ek, hata in (({"duvar": "sag", "pano": 3, "olcu": "120x120"}, "yan duvardaki pencerenin önünü"), ({}, "arka duvarda pencere var")):
        ie = _ie(EV); ie["acikliklar"].append({**PENCERE, **ek}); plan = G.kur(ie)
        assert hata in " ".join(TF.denetle(cizim["mutfakli"], plan, plan.W + 150.0))


def test_denetim_taninmayan_esyayi_bildirir(cizim):
    doc = ezdxf.readfile(cizim["klasor"] / "a" / "cizim.dxf"); plan = G.kur(_ie(EV))
    doc.blocks.new("TEFRIS_MASA").add_line((0, 0), (50, 50))
    doc.modelspace().add_blockref("TEFRIS_MASA", (500, 500), dxfattribs={"layer": DEGER["katman"]})
    assert "tanınmayan eşya TEFRIS_MASA" in " ".join(TF.denetle(doc, plan, plan.W + 150.0))


def test_denetim_makine_adini_arar(cizim):
    doc = ezdxf.readfile(cizim["klasor"] / "a" / "cizim.dxf"); plan = G.kur(_ie(EV))
    (y,) = [e for e in doc.modelspace().query("TEXT") if e.dxf.layer == DEGER["katman"] and e.dxf.text == "BM"]
    y.translate(60, 0, 0)
    assert "BULASIK_MAKINESI adı (BM)" in " ".join(TF.denetle(doc, plan, plan.W + 150.0))


@pytest.mark.parametrize("deger", [None, {}, {"mahal": ODA, "duvar": "arka"}, {"mahal": ODA, "duvar": "kuzey", "buzdolabi": "sol"},
                                   {"mahal": ODA, "duvar": "arka", "buzdolabi": "on"}, {"mahal": ODA, "duvar": "arka", "buzdolabi": "sol", "renk": "gri"},
                                   {"mahal": [ODA], "duvar": ["arka"], "buzdolabi": "sol"}])
def test_yanlis_yazim_acik_hata(deger):
    """K21: mutfağın odasını ve duvarını İş Emri söyler; eksik ya da yanlış yazım sessizce yutulmaz."""
    ie = _ie(EV)
    if deger is None:
        del ie["cikti"]["mutfak"]
    else:
        ie["cikti"]["mutfak"] = deger
    with pytest.raises(G.IsEmriHatasi, match="mutfak"):
        G.kur(ie)


def test_mutfak_anahtari_tek_basina_acik_hata():
    """`cikti.mutfak` yazılıp `cikti.tefris` yazılmazsa ya da listede mutfak yoksa sessizce düşmez (geometri hakemi, 2 Ocak 2027)."""
    ie = _ie(EV); ie["cikti"]["tefris"] = ["banyo"]
    with pytest.raises(G.IsEmriHatasi, match="birlikte yazılır"):
        G.kur(ie)
    del ie["cikti"]["tefris"]
    with pytest.raises(G.IsEmriHatasi, match="cikti.mutfak yalnız"):
        G.kur(ie)


@pytest.mark.parametrize("boz, hata", [
    (lambda ie: ie["cikti"]["mutfak"].update(mahal="MUTFAK"), "adında kapalı mahal yok"),
    (lambda ie: ie["cikti"]["mutfak"].update(mahal="VERANDA"), "adında kapalı mahal yok"),
    (lambda ie: ie["cikti"]["mutfak"].update(duvar="on"), "düz bir şerit değil|boydan boya duvar değil"),               # giriş kapısı o duvarda
    (lambda ie: ie["cikti"]["mutfak"].update(duvar="sol", buzdolabi="arka"), "düz bir şerit değil|boydan boya duvar değil"),   # hole açık kenar
    (lambda ie: ie["cikti"]["mutfak"].update(duvar="sag", buzdolabi="arka"), "en çok 361.25 cm"),                       # duvar onaylı örnekten uzun
    (lambda ie: ie["cikti"]["mutfak"].update(mahal="YATAK ODASI 1"), "sığmıyor"),                                       # duvar kısa
    (lambda ie: ie["acikliklar"].append(dict(PENCERE)), "arka duvarda pencere var"),                                    # kör cephe değil
    (lambda ie: ie["acikliklar"].append({**PENCERE, "duvar": "sag", "pano": 3, "olcu": "120x120"}), "TEZGAH yan duvardaki pencerenin önüne geliyor"),
])
def test_kurali_olmayan_mutfak_acik_hata(tmp_path, boz, hata):
    """K21: onaylı örneğe uymayan duvar ya da pencerede Motor yer uydurmaz; dosya yazmadan durur (K23)."""
    ie = copy.deepcopy(_ie(EV)); boz(ie)
    with pytest.raises(G.IsEmriHatasi, match=hata):
        dxf_out.uret(ie, tmp_path, ad_govde="cizim")
    assert not list(tmp_path.glob("*.pdf")) and not list(tmp_path.glob("*.dxf"))


def test_kapinin_onune_gelen_mutfak_acik_hata(monkeypatch):
    """Onaylı evde kapı uzaktadır; kapı önü karesi tezgâha uzatılırsa Motor durur, denetim de söyler."""
    plan = G.kur(_ie(EV))
    monkeypatch.setattr(TF, "kapi_onleri", lambda plan, ad: [box(600, 600, 700, 700)])
    with pytest.raises(G.IsEmriHatasi, match="TEZGAH kapının önüne geliyor"):
        TF.yerlestir(plan)


@pytest.mark.parametrize("eksen, yer", [("x", {"mahal": ODA, "duvar": "arka", "buzdolabi": "sag"}), ("y", {"mahal": ODA, "duvar": "on", "buzdolabi": "sol"})])
def test_simetride_mutfak_da_doner(eksen, yer):
    """Simetri varyantı mutfağın duvarını ve buzdolabının ucunu çevirir; x aynasında altı eşya planla birlikte aynalanır (geometri hakemi)."""
    from beyin import varyant
    ie = json.loads((KOK / "is_emri" / "P6001_2plus1_6x6.json").read_text(encoding="utf-8"))
    ie["cikti"] = {**(ie.get("cikti") or {}), "plan_olcusu": "en_boy", "tefris": ["mutfak"], "mutfak": {"mahal": ODA, "duvar": "arka", "buzdolabi": "sol"}}
    a = varyant.ayna(ie, eksen)
    assert a["cikti"]["mutfak"] == yer and ie["cikti"]["mutfak"]["buzdolabi"] == "sol"
    if eksen == "x":
        p0, p1 = G.kur(ie), G.kur(a)
        o = {e["tur"]: e["kutu"] for e in TF.yerlestir(p0)}; y = {e["tur"]: e["kutu"] for e in TF.yerlestir(p1)}
        for t in TF.ODA_ESYASI["mutfak"]:
            assert [round(p0.W - v, 3) for v in (o[t][2], o[t][0])] == [round(v, 3) for v in (y[t][0], y[t][2])], t
