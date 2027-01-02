"""D-297 (İE-54, üçüncü ve dördüncü adım; Lokman, 2 Ocak 2027): taşınabilir eşya. 07:54:35 UTC: "koltuklarda öyle pencerelerin açılış yönüne
göre koyuluyor"; salon eskizi kartı 09:11:13 UTC: "2. resim: kanadın önü boş"; 09:19:10 UTC: "bu iş göreceli … bayinin müşterisi kendisi
istediği gibi dizebilir"; kart 09:25:24 UTC: "Çizilsin, 'örnektir' yazılsın".

İş Emri `cikti.mobilya` eşyanın yerini ve yönünü yazar; Motor akslı kat planına (A4) ve bayi plan görseline çizer, planın altına "Mobilya
yerleşimi örnektir" yazar. Motor yer seçmez, yalnız denetler. Kural `kurallar/prefabrik/tefris.json › deger.mobilya`, hedef
`testler/motor/veri/D297_mobilya_beklenen.json`.
"""
from __future__ import annotations

import copy
import json

import ezdxf
import pytest
from ezdxf import bbox as ebbox
from shapely.geometry import box

from motor import bayi_gorseli as BG, dxf_out, geometry as G, tefris as TF
from testler.motor.test_d295_tefris import DEGER, KOK, _cevir, _ciz, _ie, _tum_varliklar

EV = "testler/motor/veri/D297_P6001_mobilya.json"
MUTFAKLI = "testler/motor/veri/D296_P6001_mutfak.json"
BEKLENEN = KOK / "testler" / "motor" / "veri" / "D297_mobilya_beklenen.json"
M = DEGER["mobilya"]
ODA, Y1, Y2 = "YASAM ALANI", "YATAK ODASI 1", "YATAK ODASI 2"
ALAN = {ODA: "21,61 m²", Y1: "9,50 m²", Y2: "7,62 m²"}
ADLAR = [TF.ADLAR[t] for t in TF.TASINIR]
# Lokman'ın 09:19:10 UTC'de gördüğü salon çizimindeki yerler (cm)
SALON = [("YEMEK_MASASI", [638.0, 469.0, 763.0, 599.0]), ("TV_UNITESI", [733.0, 314.0, 763.0, 464.0]), ("KOLTUK", [473.0, 326.0, 548.0, 473.5]),
         ("KOLTUK", [579.75, 272.0, 727.25, 347.0]), ("SEHPA", [581.0, 387.0, 651.0, 457.0])]


@pytest.fixture(scope="module")
def cizim(tmp_path_factory):
    k = tmp_path_factory.mktemp("d297")
    return {"mobilyali": _ciz(_ie(EV), k / "a"), "yalin": _ciz(_ie(MUTFAKLI), k / "b"), "klasor": k}


BANYODA = ("BANYO", [337, 762])                              # 85 m² katalog evinin banyosunda boş yer


def _olcu(doc, tasinir: bool = True) -> list:
    """Dosyadaki eşyalar, çiziliş sırasıyla: [ad, kutu, sırtın ortası, önün ortası]."""
    out = []
    for e in doc.modelspace().query(f'INSERT[layer=="{DEGER["katman"]}"]'):
        ad = e.dxf.name.removeprefix("TEFRIS_")
        if (ad in ADLAR) == tasinir:
            b = ebbox.extents(e.virtual_entities()); W = e.matrix44()
            der = TF.BLOKLAR[{v: k for k, v in TF.ADLAR.items()}[ad]]["derinlik_cm"] if tasinir else 10.0
            out.append([ad, [round(v, 2) for v in (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)],
                        *[[round(c, 2) + 0.0 for c in tuple(W.transform((0, v, 0)))[:2]] for v in (0, der)]])
    return out


def _oda_yazilari(doc, plan, oda: str) -> list:
    """Akslı plandaki oda adı, m² ya da ikisi (planın öteki kopyalarındakiler değil): [(yazı, kutu)]."""
    return [(t.dxf.text, box(*dxf_out.Cizici._yazi_kutusu(t.dxf.text, t.dxf.align_point, t.dxf.height, t.dxf.rotation)))
            for t in doc.modelspace().query('TEXT[layer=="ODA_ADLARI"]') if t.dxf.text in (oda, ALAN[oda]) and t.dxf.align_point.x < plan.W]


def test_girdi_yalniz_mobilyayla_ayrilir():
    a, b = _ie(EV), _ie(MUTFAKLI)
    assert len(a["cikti"].pop("mobilya")) == 10 and a == b


def test_hedefle_ayni(cizim):
    """Dosyadan ölçülen on eşyanın yeri ve yönü hedefle aynı; fark 0. Banyo ve mutfak, onaylı mutfaklı çizimle aynı."""
    assert _olcu(cizim["mobilyali"]) == json.loads(BEKLENEN.read_text(encoding="utf-8"))[EV]
    assert _olcu(cizim["mobilyali"], False) == _olcu(cizim["yalin"], False) and _olcu(cizim["yalin"]) == []


def test_salon_lokmanin_gordugu_yerde(cizim):
    assert [(ad, k) for ad, k, _, _ in _olcu(cizim["mobilyali"])[:5]] == SALON


def test_kanat_ve_kapi_onu_bos(cizim):
    """Lokman: "koltuklarda öyle pencerelerin açılış yönüne göre". Hesaplanan kanat, görünüşteki pencere bloğunun açılan (sol) yarısıdır. Hiçbir
    eşya kapının önüne gelmez; kanadın önünde yalnız yerden 90 cm'de başlayan pencerenin altındaki masa vardır."""
    plan = G.kur(_ie(EV))
    kanat = {(a.mahal, a.disari_normal): [tuple(round(v, 2) for v in k.intersection(plan.mahaller[a.mahal].poly).bounds) for k in TF.pencere_kanatlari(p, a)]
             for p in plan.panolar for a in p.aciklar if a.tur == "pencere"}
    assert kanat == {(ODA, "-y"): [(514.75, 261.0, 574.75, 321.0)], (ODA, "+x"): [(703.0, 509.75, 763.0, 569.75)], (Y1, "-x"): [(10.0, 569.75, 70.0, 629.75)],
                     (Y2, "-y"): [(106.88, 10.0, 166.88, 70.0)], ("BANYO", "-x"): []}
    blok = cizim["mobilyali"].blocks["kaynak-on-pencere"]                       # görünüşteki pencere: kırmızı açılım çizgileri sol yarıda
    kirmizi = ebbox.extents([e for e in blok if e.dxf.color == 1]); en = ebbox.extents(list(blok))
    assert kirmizi.has_data and kirmizi.extmax.x < en.center.x
    for e in (e for e in TF.yerlestir(plan) if e["tur"] in TF.TASINIR):
        yer = TF._alan(e)
        assert all(yer.intersection(o).area < 1e-6 for o in TF.kapi_onleri(plan, e["mahal"])), e
        degen = [n for (oda, n), L in kanat.items() for k in L if oda == e["mahal"] and yer.intersection(box(*k)).area > 1e-6]
        assert degen == (["+x"] if e["tur"] == "masa" else []), e


def test_bolmeli_pencerenin_kanadi():
    """Bölmeler dışarıdan bakınca soldan sağa yazılır: yalnız kanat bölmesi açılır; sürgülü pencerede kanat yok."""
    ie = _ie(EV); del ie["cikti"]["mobilya"]
    p = next(a for a in ie["acikliklar"] if a.get("mahal") == ODA and a.get("duvar") == "on" and a["tur"] == "pencere")

    def kanatlar(**k):
        yeni = copy.deepcopy(ie); next(a for a in yeni["acikliklar"] if a == p).update(k)
        plan = G.kur(yeni)
        return [tuple(round(v, 2) for v in q.bounds)[::2] for x in plan.panolar for a in x.aciklar if a.tur == "pencere" and a.mahal == ODA and a.disari_normal == "-y"
                for q in TF.pencere_kanatlari(x, a)]
    assert kanatlar() == [(514.75, 574.75)]
    assert kanatlar(bolmeler=[{"tur": "sabit", "en_cm": 50}, {"tur": "kanat", "mentese": "sag", "en_cm": 70}]) == [(564.75, 634.75)]
    assert kanatlar(acilis="surgulu") == []


def test_duvar_kapi_pencere_liste_ayni(cizim):
    """Mobilya yalnız eklenir: eşya ve not dışındaki tek fark akslı plandaki üç oda yazısının yeri; malzeme sayımı aynı."""
    a, b = _tum_varliklar(cizim["mobilyali"]), _tum_varliklar(cizim["yalin"])
    assert len(a) == len(b) and {(t, k, y) for t, k, _ad, y, _yer in set(a) ^ set(b)} <= {("TEXT", "ODA_ADLARI", y) for o in ALAN for y in (o, ALAN[o])}
    bom = lambda k: json.loads((cizim["klasor"] / k / "bom.json").read_text("utf-8"))
    assert bom("a") == bom("b")


@pytest.mark.parametrize("oda", [ODA, Y1, Y2])
def test_oda_yazisi_esyaya_ve_kapi_yayina_degmez(cizim, oda):
    doc = cizim["mobilyali"]; plan = G.kur(_ie(EV))
    yazilar = _oda_yazilari(doc, plan, oda)
    assert sorted(y for y, _ in yazilar) == sorted((oda, ALAN[oda]))
    for y, k in yazilar:
        assert plan.mahaller[oda].poly.contains(k) and all(k.intersection(s).area == 0 for s in TF.kapi_supurmeleri(plan, oda)), y
        assert all(k.distance(box(*e[1])) >= M["yazi_payi_cm"] - 0.01 for e in _olcu(doc)), y


def _nota_deger_yok(doc, plan) -> None:
    """Not bir kez, planın altında, planın eninden taşmaz; çizimdeki başka hiçbir yazıya, ölçüye ve çizgiye değmez."""
    (t,) = [t for t in doc.modelspace().query("TEXT") if t.dxf.text == M["not"]]
    harf = box(*dxf_out.Cizici._yazi_kutusu(t.dxf.text, t.dxf.align_point, t.dxf.height, 0.0))
    assert harf.bounds[0] > 0 and harf.bounds[2] < plan.W and harf.bounds[3] < 0
    for e in doc.modelspace():
        if e.dxf.handle != t.dxf.handle:
            for g in (e.get_geometry_block() if e.dxftype() == "DIMENSION" else [e]):
                b = ebbox.extents([g])
                assert not b.has_data or not box(b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y).intersects(harf), (e.dxftype(), e.dxf.layer)


def _komodinli(yol: str, mahal: str, yer: list, **cikti) -> dict:
    ie = json.loads((KOK / yol).read_text(encoding="utf-8"))
    ie["cikti"] = {**(ie.get("cikti") or {}), "plan_olcusu": "en_boy", "mobilya": [{"tur": "komodin", "mahal": mahal, "yer_cm": yer, "bakar": "on"}], **cikti}
    return ie


@pytest.mark.parametrize("cikti", [{}, {"oda_olcu_zinciri": ["on", "sol"]}])
def test_not_ikinci_toplam_olcunun_altinda(tmp_path, cikti):
    """Yanında kubbe ya da veranda olan evde altta iki toplam ölçü vardır: not en alttakinin altındadır (geometri hakemi, 2 Ocak 2027)."""
    ie = _komodinli("is_emri/adaylar/PA20.json", "YATAK ODASI 2", [20, 200], **cikti)
    _nota_deger_yok(_ciz(ie, tmp_path), G.kur(ie))


def test_not_yazisi(cizim):
    """ "Mobilya yerleşimi örnektir": A4'te bir kez, planın altında ve ortasında; başka hiçbir yazıya ve çizgiye değmez. Mobilyasız çizimde yok."""
    plan = G.kur(_ie(EV))
    (t,) = [t for t in cizim["mobilyali"].modelspace().query("TEXT") if t.dxf.text == M["not"]]
    assert M["not"] == "Mobilya yerleşimi örnektir" and t.dxf.layer == DEGER["katman"] and t.dxf.align_point.x == plan.W / 2 and t.dxf.align_point.y < -90
    _nota_deger_yok(cizim["mobilyali"], plan)
    assert not [t for t in cizim["yalin"].modelspace().query("TEXT") if t.dxf.text == M["not"]]


@pytest.mark.parametrize("ev, notlar", [(EV, 1), (MUTFAKLI, 0)])
def test_bayi_gorseli(tmp_path, monkeypatch, ev, notlar):
    """Plan görselinde eşyalar A4 ile aynı kaynaktan, not planın altında; hiçbir yazı eşyaya, duvara, kapı yayına ve başka yazıya binmez."""
    import matplotlib.pyplot as plt
    tut = {}
    monkeypatch.setattr(BG.plt, "close", lambda f: tut.setdefault("fig", f))
    BG.plan_gorseli(_ie(ev), tmp_path / "p.png")
    fig = tut["fig"]; ax = fig.axes[0]; rnd = fig.canvas.get_renderer(); ters = ax.transData.inverted()

    def kutu(t):
        b = t.get_window_extent(rnd)
        (x0, y0), (x1, y1) = ters.transform([(b.x0, b.y0), (b.x1, b.y1)])
        return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
    plan = G.kur(_ie(ev)); E = TF.yerlestir(plan); duvar = BG._duvar_ve_pencereler(plan)
    assert [e["tur"] for e in E] == [t for o in ("banyo", "mutfak") for t in TF.ODA_ESYASI[o]] + [e["tur"] for e in _ie(ev)["cikti"].get("mobilya", [])]
    makine = {v[1] for v in DEGER["mutfak"]["yazi"].values()}
    yazi = [(t.get_text(), kutu(t)) for t in ax.texts if t.get_text()]
    for i, (y, k) in enumerate(yazi):
        assert all(k.intersection(k2).area < 1e-6 for _, k2 in yazi[i + 1:]), y
        if y not in makine:
            assert all(k.intersection(box(*e["kutu"])).area < 1e-6 for e in E) and k.intersection(duvar).area < 1e-6, y
    notu = [k for y, k in yazi if y == M["not"]]
    assert len(notu) == notlar and all(k.bounds[3] < 0 for k in notu)
    if notlar:
        for oda in ALAN:
            ad = next(t for t in ax.texts if t.get_text() == oda)
            alan = next(t for t in ax.texts if t.get_text() == f"{plan.mahaller[oda].alan_m2:.1f} m²".replace(".", ","))
            assert ad.get_position()[0] == alan.get_position()[0] and ad.get_position()[1] - alan.get_position()[1] == pytest.approx(30)
            assert all(kutu(t).within(plan.mahaller[oda].poly) and t.get_fontsize() >= BG.YAZI_EN_KUCUK_PT for t in (ad, alan))
            assert all(kutu(t).intersection(s).area < 1e-6 for t in (ad, alan) for s in TF.kapi_supurmeleri(plan, oda)), oda
    cizgi = [l for l in ax.lines if l.get_color() == DEGER["gorsel_rengi"]]
    assert len(cizgi) == sum(len(TF.cizgiler(e)) for e in E)
    monkeypatch.undo(); plt.close(fig)


# geçerli iki diziliş: kapının yayı engel sayılmayınca plan görselinde "YATAK ODASI 2" yazısı yaya 354 ve 171 cm² biniyordu (geometri hakemi, 2 Ocak 2027)
DIZILIS = [[("sehpa", [230, 75], "sag"), ("koltuk", [15, 100], "on")], [("sehpa", [215, 85], "arka"), ("sehpa", [75, 100], "sag")]]


@pytest.mark.parametrize("dizilis", DIZILIS)
def test_gorselde_yazi_kapi_yayina_binmez(tmp_path, monkeypatch, dizilis):
    import matplotlib.pyplot as plt
    ie = _ie(EV); ie["cikti"]["mobilya"] = [{"tur": t, "mahal": Y2, "yer_cm": y, "bakar": b} for t, y, b in dizilis]
    tut = {}
    monkeypatch.setattr(BG.plt, "close", lambda f: tut.setdefault("fig", f))
    BG.plan_gorseli(ie, tmp_path / "p.png")
    fig = tut["fig"]; ax = fig.axes[0]; rnd = fig.canvas.get_renderer(); ters = ax.transData.inverted(); plan = G.kur(ie)
    for y in (Y2, "7,6 m²"):
        b = next(t for t in ax.texts if t.get_text() == y).get_window_extent(rnd)
        (x0, y0), (x1, y1) = ters.transform([(b.x0, b.y0), (b.x1, b.y1)])
        assert all(box(x0, y0, x1, y1).intersection(k).area < 1e-6 for k in TF.yazi_engelleri(plan, Y2)), y
    monkeypatch.undo(); plt.close(fig)


def test_yalniz_banyoda_esya_varsa_da_not_yazilir(tmp_path, monkeypatch):
    import matplotlib.pyplot as plt
    ie = _komodinli("is_emri/P8501_r02.json", *BANYODA, tefris=["banyo"])
    assert {e["mahal"] for e in TF.yerlestir(G.kur(ie)) if e["tur"] in TF.TASINIR} <= TF.banyolar(TF.yerlestir(G.kur(ie)))
    tut = {}
    monkeypatch.setattr(BG.plt, "close", lambda f: tut.setdefault("fig", f))
    BG.plan_gorseli(ie, tmp_path / "p.png")
    assert [t.get_text() for t in tut["fig"].axes[0].texts].count(M["not"]) == 1
    monkeypatch.undo(); plt.close(tut["fig"])


def test_yer_kalmayan_odada_uyari(tmp_path):
    """Oda yazısına boş yer kalmadıysa Motor sessiz kalmaz: çizim raporunda uyarı var (K16)."""
    ie = _ie(EV)
    ie["cikti"]["mobilya"] = [_esya(tur=t, mahal=Y2, yer_cm=y, bakar=b) for t, y, b in (
        ("tek_yatak", [10, 53], "on"), ("komodin", [167, 10], "arka"), ("sehpa", [101, 100], "on"), ("sehpa", [175, 100], "on"),
        ("komodin", [107.5, 211], "on"), ("komodin", [147.5, 171], "on"), ("gardirop", [273.75, 10], "sol"))]
    r = dxf_out.uret(ie, tmp_path, ad_govde="cizim")
    assert r["validation_passed"] and [u for u in r["warnings"] if u.startswith(f"{Y2}: adı ve m²'si için eşyaların arasında boş yer yok")]


def _tasi(dx, dy=0.0):
    return lambda e: e.translate(dx, dy, 0)


def _sil(e):
    e.doc.modelspace().delete_entity(e)


@pytest.mark.parametrize("ad, islem, hata", [
    ("KOLTUK", _tasi(-1), "KOLTUK dosyada İş Emri'ndeki yerinde, yönünde ve katalogdaki biçiminde değil"),
    ("KOLTUK", _tasi(-1), "İş Emri'nde olmayan 1 taşınabilir eşya çizilmiş"),
    ("TV_UNITESI", _cevir, "TV_UNITESI dosyada"),
    ("CIFT_YATAK", _cevir, "CIFT_YATAK dosyada"),
    ("SEHPA", lambda e: setattr(e.dxf, "yscale", 0.5), "SEHPA dosyada"),
    ("KOMODIN", _sil, "KOMODIN dosyada"),
    ("KOLTUK", lambda e: setattr(e.dxf, "xscale", -1.0), "KOLTUK dosyada"),
    ("KOLTUK", lambda e: [e.doc.blocks[e.dxf.name].delete_entity(q) for q in list(e.doc.blocks[e.dxf.name])[:6]], "KOLTUK dosyada"),
    ("GARDIROP", lambda e: e.doc.modelspace().add_entity(e.copy()), "İş Emri'nde olmayan 1 taşınabilir eşya"),
])
def test_denetim_bozuk_cizimi_yakalar(cizim, ad, islem, hata):
    """Motor'un kaydedilmiş DXF denetimi (K23) her eşyanın yerini, yönünü, boyunu ve adedini dosyadan ölçer."""
    plan = G.kur(_ie(EV)); limit = plan.W + 150.0
    assert TF.denetle(cizim["mobilyali"], plan, limit) == []
    doc = ezdxf.readfile(cizim["klasor"] / "a" / "cizim.dxf")
    islem([e for e in doc.modelspace().query("INSERT") if e.dxf.name == "TEFRIS_" + ad][0])
    assert hata in " ".join(TF.denetle(doc, plan, limit))


def test_denetim_notu_arar(cizim):
    plan = G.kur(_ie(EV)); doc = ezdxf.readfile(cizim["klasor"] / "a" / "cizim.dxf")
    (t,) = [t for t in doc.modelspace().query("TEXT") if t.dxf.text == M["not"]]
    _sil(t)
    doc2 = ezdxf.readfile(cizim["klasor"] / "a" / "cizim.dxf")
    (t2,) = [t for t in doc2.modelspace().query("TEXT") if t.dxf.text == M["not"]]
    t2.translate(0, 27, 0)
    assert '"Mobilya yerleşimi örnektir" yazısı bir ölçünün üstünde' in " ".join(TF.denetle(doc2, plan, plan.W + 150.0))
    assert '"Mobilya yerleşimi örnektir" yazısı planın altında 0 kez, beklenen 1' in " ".join(TF.denetle(doc, plan, plan.W + 150.0))


def test_istenmeyen_mobilya_bildirilir(cizim):
    plan = G.kur(_ie(MUTFAKLI))
    h = " ".join(TF.denetle(cizim["mobilyali"], plan, plan.W + 150.0))
    assert "İş Emri'nde olmayan 10 taşınabilir eşya" in h and "yazısı planın altında 1 kez, beklenen 0" in h


def _esya(**k):
    return {"tur": "koltuk", "mahal": ODA, "yer_cm": [473, 326], "bakar": "sag", **k}


@pytest.mark.parametrize("liste", [[], {}, "koltuk", [_esya(tur="piyano")], [_esya(tur=["koltuk"])], [_esya(bakar="+x")], [_esya(bakar=["sag"])], [_esya(yer_cm=[473])], [_esya(yer_cm=["473", 326])],
                                   [_esya(yer_cm=[float("nan"), 326])], [_esya(yer_cm=[True, 326])], [_esya(mahal=1)], [_esya(en_cm=200)],
                                   [{k: v for k, v in _esya().items() if k != "bakar"}]])
def test_yanlis_yazim_acik_hata(liste):
    """K21: listenin biçimi kapalı; yazım hatası sessizce düşmez."""
    ie = _ie(EV); ie["cikti"]["mobilya"] = liste
    with pytest.raises(G.IsEmriHatasi, match="cikti.mobilya"):
        G.kur(ie)


def test_salon_oda_adi_degil_ve_olcu_kipi():
    ie = _ie(EV); ie["cikti"]["tefris"].append("salon")
    with pytest.raises(G.IsEmriHatasi, match="tefris"):
        G.kur(ie)
    ie = _ie(EV); ie["cikti"] = {"mobilya": ie["cikti"]["mobilya"]}
    with pytest.raises(G.IsEmriHatasi, match="cikti.mobilya yalnız cikti.plan_olcusu: en_boy"):
        G.kur(ie)


@pytest.mark.parametrize("sira, yeni, hata", [
    (0, {"mahal": "SALON"}, "planda SALON adında kapalı mahal yok"),
    (0, {"mahal": "VERANDA"}, "planda VERANDA adında kapalı mahal yok"),
    (0, {"yer_cm": [640, 469]}, "YEMEK_MASASI odanın dışına taşıyor"),
    (0, {"yer_cm": [638, 480]}, "YEMEK_MASASI tezgâhın önündeki 90 cm geçişe geliyor"),
    (1, {"yer_cm": [733, 480]}, "TV_UNITESI pencerenin önüne geliyor"),
    (1, {"yer_cm": [574.75, 264], "bakar": "arka"}, "TV_UNITESI pencerenin önüne geliyor"),          # duvara dayalı değil, açılmayan yarının önünde
    (1, {"yer_cm": [733, 330]}, "YEMEK_MASASI ile TV_UNITESI çakışıyor"),
    (3, {"yer_cm": [560, 272]}, "KOLTUK pencerenin açılan kanadının önüne geliyor"),
    (2, {"yer_cm": [400, 326]}, "KOLTUK kapının önüne geliyor"),
    (4, {"yer_cm": [540, 387]}, "KOLTUK ile SEHPA çakışıyor"),
    (5, {"mahal": Y2}, "CIFT_YATAK odanın dışına taşıyor"),
    (6, {"yer_cm": [150, 447.25]}, "GARDIROP kapının önüne geliyor"),
    (7, {"yer_cm": [110, 20]}, "TEK_YATAK pencerenin açılan kanadının önüne geliyor"),
    (9, {"yer_cm": [180, 10]}, "GARDIROP pencerenin önüne geliyor"),
])
def test_yanlis_yer_acik_hata(tmp_path, sira, yeni, hata):
    """Motor eşyayı kaydırmaz ve atlamaz: uymayan yerde dosya yazmadan durur (K21, K23)."""
    ie = _ie(EV); ie["cikti"]["mobilya"][sira].update(yeni)
    with pytest.raises(G.IsEmriHatasi, match=hata):
        dxf_out.uret(ie, tmp_path, ad_govde="cizim")
    assert not list(tmp_path.glob("*.pdf")) and not list(tmp_path.glob("*.dxf"))


def test_masa_alcak_pencerenin_kanadina_gelmez():
    """Masa yalnız yerden 80 cm ve yukarıda başlayan pencerenin kanadı altında durur; 120 × 180 pencere yerden 20 cm'dedir."""
    ie = _ie(EV)
    next(a for a in ie["acikliklar"] if a.get("mahal") == ODA and a.get("duvar") == "sag")["olcu"] = "120x180"
    with pytest.raises(G.IsEmriHatasi, match="YEMEK_MASASI pencerenin açılan kanadının önüne geliyor"):
        TF.yerlestir(G.kur(ie))


def test_kubbenin_onu():
    """Kubbe kapı değildir: önünde sehpa durabilir; televizyon ünitesi kubbenin pencerelerini kapatmaz (geometri hakemi, 2 Ocak 2027)."""
    ie = _komodinli("is_emri/adaylar/PA16.json", "SALON", [620, 180]); e = ie["cikti"]["mobilya"][0]
    e["tur"] = "sehpa"
    assert TF.yerlestir(G.kur(ie))[0]["kutu"] == [620, 180, 690, 250]
    e["tur"] = "televizyon"
    with pytest.raises(G.IsEmriHatasi, match="TV_UNITESI kubbenin önüne geliyor"):
        TF.yerlestir(G.kur(ie))


@pytest.mark.parametrize("eksen", ["x", "y"])
def test_simetri_mobilyayi_da_cevirir(eksen):
    """Bayi simetrik plan isterse mobilya odasıyla birlikte döner; iki kez çevrilen plan ilk hâlidir."""
    from beyin import varyant
    ie = json.loads((KOK / "is_emri" / "P6001_2plus1_6x6.json").read_text(encoding="utf-8"))
    plan = G.kur(ie)
    oda = next(ad for ad, m in plan.mahaller.items() if "YATAK" in ad and not m.acik)
    adaylar = [[x, y] for x in range(0, int(plan.W), 20) for y in range(0, int(plan.H), 20)]
    ie["cikti"] = {**(ie.get("cikti") or {}), "plan_olcusu": "en_boy"}

    def dene(yer, bakar):
        d = copy.deepcopy(ie); d["cikti"]["mobilya"] = [{"tur": "tek_yatak", "mahal": oda, "yer_cm": yer, "bakar": bakar}]
        try:
            return d, TF.yerlestir(G.kur(d))[0], TF.yerlestir(G.kur(varyant.ayna(d, eksen)))[0]
        except G.IsEmriHatasi:
            return None
    d, asil, donen = next(r for yer in adaylar for bakar in ("sag", "on") if (r := dene(yer, bakar)))
    x0, y0, x1, y1 = asil["kutu"]
    beklenen = [plan.W - x1, y0, plan.W - x0, y1] if eksen == "x" else [x0, plan.H - y1, x1, plan.H - y0]
    assert donen["kutu"] == pytest.approx(beklenen, abs=0.02)
    iki = varyant.ayna(varyant.ayna(d, eksen), eksen)["cikti"]["mobilya"][0]
    assert iki["bakar"] == d["cikti"]["mobilya"][0]["bakar"] and iki["yer_cm"] == pytest.approx(d["cikti"]["mobilya"][0]["yer_cm"], abs=0.02)
