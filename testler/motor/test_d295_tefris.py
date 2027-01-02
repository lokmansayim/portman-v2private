"""D-295 (İE-54; Lokman, 2 Ocak 2027 07:54:35 UTC): "asıl mesele burada bayi iç planda tefrişatta istiyor … duş teknesi veya klozet yan yana
gelecek ise vasistas penceresi Klozetin üstüne koyuluyor gibi …"; eskizli kart 08:11:42 UTC: "Evet, önce yalnız banyo".

İş Emri `cikti.tefris: ["banyo"]` yazarsa akslı kat planına (A4) ve bayi plan görseline klozet, duş ve lavabo çizilir. Kural satırı
`kurallar/prefabrik/tefris.json`; biçimler katalogdan (`tefris_bloklari.json`). Hedef `testler/motor/veri/D295_tefris_beklenen.json` onaylı
eskizin yerleriyle donduruldu. Anahtarı yazmayan İş Emri'nin çizimi, listesi ve görseli aynen kalır (M-02).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import ezdxf
import pytest
from ezdxf import bbox as ebbox, disassemble
from shapely.geometry import box

from motor import bayi_gorseli as BG, dxf_out, geometry as G, tefris as TF

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "tefris.json").read_text(encoding="utf-8"))
DEGER = KURAL["deger"]
GIRDI = sorted(KURAL["tasiyan_evler"])
EV = "testler/motor/veri/D295_P6001_tefris.json"
BEKLENEN = KOK / "testler" / "motor" / "veri" / "D295_tefris_beklenen.json"
# onaylı eskizdeki yerler (cm, `60m2_banyo_ilk_adim_ESKIZ.png`); eskiz elle 1 cm'ye yuvarlıdır
ESKIZ = {"KLOZET": (9.9, 296.8, 80.1, 340.7), "DUS_TEKNESI": (9.9, 361.2, 89.9, 441.2), "LAVABO": (112.0, 391.2, 172.0, 441.2)}
TARANAN = ("is_emri/*.json", "is_emri/adaylar/*.json", "araclar/paket/girdi/*.json", "testler/motor/veri/*.json",
           "testler/havuz/is_emirleri/*.json", "beyin/veri/havuz/*.json")


def _ie(yol: str = EV) -> dict:
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def _ciz(ie: dict, klasor: Path):
    klasor.mkdir(exist_ok=True)
    r = dxf_out.uret(copy.deepcopy(ie), klasor, ad_govde="cizim")
    assert r["validation_passed"], r
    return ezdxf.readfile(klasor / "cizim.dxf")


def _esyalar(doc) -> dict:
    out = {}
    for e in doc.modelspace().query(f'INSERT[layer=="{DEGER["katman"]}"]'):
        b = ebbox.extents(e.virtual_entities())
        ad = e.dxf.name.removeprefix("TEFRIS_")
        assert ad not in out, "mobilya yalnız akslı kat planında, bir kez"
        out[ad] = [round(v, 2) for v in (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)]
    return out


def _yonler(doc) -> dict:
    """Eşyanın yönü dosyadaki bloktan: sırtının ortası, önünün ortası ve blokta u > 0 yanındaki sırt köşesi (duşta süzgeç köşesi)."""
    out = {}
    for e in doc.modelspace().query(f'INSERT[layer=="{DEGER["katman"]}"]'):
        ad = e.dxf.name.removeprefix("TEFRIS_"); M = e.matrix44()
        b = TF.BLOKLAR[{v: k for k, v in TF.ADLAR.items()}[ad]]
        out[ad] = {k: [round(c, 2) + 0.0 for c in tuple(M.transform((u, v, 0)))[:2]]
                   for k, (u, v) in {"sirt": (0, 0), "on": (0, b["derinlik_cm"]), "sag_sirt": (b["en_cm"] / 2, 0)}.items()}
    return out


def _tum_varliklar(doc) -> list:
    """Mobilya, tarih damgası ve banyonun yazısı dışındaki her varlık (tür, katman, yer, yazı)."""
    al = lambda e, k: e.dxf.get(k) if e.dxf.is_supported(k) else None
    out = []
    for e in doc.modelspace():
        if e.dxf.layer == DEGER["katman"] or (e.dxftype() == "TEXT" and "Üretim:" in e.dxf.text):
            continue
        yer = next((y for y in (al(e, k) for k in ("align_point", "insert", "start", "defpoint")) if y is not None), None)
        if yer is None and e.dxftype() == "LWPOLYLINE":
            yer = e.get_points("xy")[0]
        out.append((e.dxftype(), e.dxf.layer, al(e, "name") or "", al(e, "text") or "", tuple(round(v, 3) for v in tuple(yer or ())[:2])))
    return sorted(out)


@pytest.fixture(scope="module")
def cizim(tmp_path_factory):
    k = tmp_path_factory.mktemp("d295")
    ie = _ie()
    yalin = copy.deepcopy(ie); del yalin["cikti"]["tefris"]
    return {"tefrisli": _ciz(ie, k / "a"), "yalin": _ciz(yalin, k / "b"), "klasor": k}


def test_kural_satiri():
    """Kuralı olan odalar: banyo (D-295), mutfak (D-296, `test_d296_mutfak_tefrisi.py`). Taşınabilir eşya D-297 (`test_d297_mobilya.py`)."""
    assert GIRDI == [EV, "testler/motor/veri/D296_P6001_mutfak.json", "testler/motor/veri/D297_P6001_mobilya.json"]
    assert TF.KURAL == DEGER and DEGER["odalar"] == ["banyo", "mutfak"]
    assert set(TF.BLOKLAR) == {"klozet", "dus", "lavabo", "buzdolabi", "ocak", "evye", *TF.TASINIR}
    assert set(TF.ADLAR) == set(TF.BLOKLAR) | {"tezgah", "bulasik", "camasir"}


def test_hedefle_ayni(cizim):
    """Dosyadan ölçülen üç eşyanın yeri ve yönü hedefle aynı; fark 0."""
    beklenen = json.loads(BEKLENEN.read_text(encoding="utf-8"))
    assert {EV: {"esyalar": _esyalar(cizim["tefrisli"]), "yonler": _yonler(cizim["tefrisli"])}} == beklenen


def test_onayli_eskizle_ayni_yer(cizim):
    """Hedef onaylı eskizin yerleri: klozet ve duş 0,3 cm, lavabo 1 cm içinde (eskizde lavabo elle 112'ye konmuştu; kural boşluğun ortası)."""
    e = _esyalar(cizim["tefrisli"])
    for ad, k in ESKIZ.items():
        pay = 1.0 if ad == "LAVABO" else 0.35
        assert all(abs(a - b) <= pay for a, b in zip(e[ad], k)), (ad, e[ad], k)


def test_onayli_eskizle_ayni_yon(cizim):
    """Eskizde klozetin ve duşun sırtı vasistasın duvarında, süzgeç sol üst köşede, lavabonun sırtı üst duvarda; klozetin sifon kolu alt
    yanda (duştan uzakta)."""
    y = _yonler(cizim["tefrisli"])
    assert y["KLOZET"]["sirt"][0] == 10.0 < y["KLOZET"]["on"][0] and y["KLOZET"]["sag_sirt"][1] > y["KLOZET"]["sirt"][1]
    assert y["DUS_TEKNESI"]["sag_sirt"] == [10.0, 441.25] and y["DUS_TEKNESI"]["on"][0] == 90.0
    assert y["LAVABO"]["sirt"][1] == 441.25 > y["LAVABO"]["on"][1]
    kol = min(u for q in TF.BLOKLAR["klozet"]["cizgiler"] for u, v in q if v > 18)      # kol, rezervuarın önünde u < 0 yanında
    assert kol == min(u for q in TF.BLOKLAR["klozet"]["cizgiler"] for u, v in q if 18 < v < 25)
    suzgec = TF.BLOKLAR["dus"]["cizgiler"][6]                                           # küçük daire
    assert all(u > 20 and v < 20 for u, v in suzgec)


def test_klozet_vasistasin_ortasinda(cizim):
    plan = G.kur(_ie())
    (p, a), = [(p, a) for p in plan.panolar for a in p.aciklar if a.tur == "pencere" and a.mahal == "BANYO"]
    assert a.olcu == "60x40"
    k = _esyalar(cizim["tefrisli"])["KLOZET"]
    assert abs((k[1] + k[3]) / 2 - sum(p.bosluk(a)) / 2) <= DEGER["klozet_vasistas_kacma_cm"]
    assert abs(k[0] - (p.duvar.c + p.duvar.h)) <= DEGER["duvara_dayanma_cm"]


def test_kapi_kanadi_ve_esyalar_degmiyor(cizim):
    """Banyonun kapısının süpürdüğü çeyrek daire ile eşya arasında alan yok; eşyalar birbirine girmiyor, odanın içinde. Hesaplanan
    kanat, DXF'teki kapı bloğunun kanadıyla aynı yerde (menteşe ve açılış yönü)."""
    plan = G.kur(_ie())
    K = {ad: box(*k) for ad, k in _esyalar(cizim["tefrisli"]).items()}
    supurme = TF.kapi_supurmeleri(plan, "BANYO")
    assert len(supurme) == 1
    (kapi,) = [g for e in cizim["tefrisli"].modelspace().query("INSERT") if e.dxf.insert.x < plan.W + 10 for g in e.virtual_entities()
               if g.dxftype() == "INSERT" and g.dxf.layer == "IC_KAPILAR" and ebbox.extents([g]).extmin.y > 270 and ebbox.extents([g]).extmax.y < 375
               and ebbox.extents([g]).extmin.x < 180]
    k = ebbox.extents([kapi]); x0, y0, x1, y1 = supurme[0].bounds
    assert x0 <= k.extmin.x < x0 + 10 and abs(k.extmin.y - y0) < 5 and abs(k.extmax.y - y1) < 5     # çizilen kanat hesaplananın içinde
    boylar = [ebbox.extents([g]) for g in disassemble.recursive_decompose([kapi])]
    kanat = [b for b in boylar if b.has_data and b.size.x > 60 and b.size.y < 10]                    # açık kanadın uzun çizgileri
    assert kanat and all(y1 - 10 < b.center.y < y1 + 1 for b in kanat)                              # kanat üst uçta: menteşe orada
    for ad, k in K.items():
        assert all(k.intersection(s).area < 1e-6 for s in supurme), ad
        assert k.difference(plan.mahaller["BANYO"].poly.buffer(0.01)).area < 1e-6, ad
        assert all(k.intersection(k2).area < 1e-6 for ad2, k2 in K.items() if ad2 != ad)


def test_duvar_kapi_pencere_liste_ayni(cizim):
    """Mobilya yalnız eklenir: öteki varlıkların tek farkı akslı plandaki banyo yazısının yeri; malzeme sayımı (bom.json) aynı."""
    a, b = _tum_varliklar(cizim["tefrisli"]), _tum_varliklar(cizim["yalin"])
    fark = sorted({(t, k, y) for t, k, _ad, y, _yer in set(a) ^ set(b)})
    assert len(a) == len(b) and fark == [("TEXT", "ODA_ADLARI", "3,38 m²"), ("TEXT", "ODA_ADLARI", "BANYO")]
    k = cizim["klasor"]
    assert json.loads((k / "a" / "bom.json").read_text("utf-8")) == json.loads((k / "b" / "bom.json").read_text("utf-8"))


def test_anahtarsiz_cizimde_iz_yok(cizim):
    d = cizim["yalin"]
    assert DEGER["katman"] not in d.layers and not [b.name for b in d.blocks if b.name.startswith("TEFRIS")]
    assert TF.yerlestir(G.kur(_ie("is_emri/P6001_r03.json"))) == []


def test_oda_yazisi_esyaya_ve_kapiya_binmiyor(cizim):
    """A4 planında banyonun adı ve m²'si tek satırda; eşya kutularına ve kapı kanadının yoluna binmiyor."""
    doc = cizim["tefrisli"]; plan = G.kur(_ie())
    oda = plan.mahaller["BANYO"].poly
    yazilar = [t for t in doc.modelspace().query('TEXT[layer=="ODA_ADLARI"]') if t.dxf.text in ("BANYO", "3,38 m²") and oda.contains(box(
        t.dxf.align_point.x - .1, t.dxf.align_point.y - .1, t.dxf.align_point.x + .1, t.dxf.align_point.y + .1))]
    assert len(yazilar) == 2 and abs(yazilar[0].dxf.align_point.y - yazilar[1].dxf.align_point.y) < 1e-6
    engel = [box(*k) for k in _esyalar(doc).values()] + TF.kapi_supurmeleri(plan, "BANYO")
    for t in yazilar:
        k = box(*dxf_out.Cizici._yazi_kutusu(t.dxf.text, t.dxf.align_point, t.dxf.height, 0.0))
        assert oda.contains(k) and all(k.intersection(e).area < 1e-6 for e in engel), t.dxf.text


def test_bayi_gorseli_ayni_yerden(tmp_path, monkeypatch):
    """WhatsApp plan görselinde mobilya A4 ile aynı kaynaktan; yazı tek satır, eşyaya, duvara ve kapı yoluna binmiyor."""
    import matplotlib.pyplot as plt
    tut = {}
    monkeypatch.setattr(BG.plt, "close", lambda f: tut.setdefault("fig", f))
    BG.plan_gorseli(_ie(), tmp_path / "p.png")
    fig = tut["fig"]; ax = fig.axes[0]; rnd = fig.canvas.get_renderer(); ters = ax.transData.inverted()

    def kutu(t):
        b = t.get_window_extent(rnd)
        (x0, y0), (x1, y1) = ters.transform([(b.x0, b.y0), (b.x1, b.y1)])
        return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
    plan = G.kur(_ie()); E = TF.yerlestir(plan)
    (t,) = [t for t in ax.texts if t.get_text().startswith("BANYO")]
    assert t.get_text() == "BANYO · 3,4 m²" and t.get_fontsize() >= BG.YAZI_EN_KUCUK_PT
    engel = [box(*e["kutu"]) for e in E] + TF.kapi_supurmeleri(plan, "BANYO") + [BG._duvar_ve_pencereler(plan)]
    yazilar = [t] + [w for w in ax.texts if w.get_text() == "60x40"]
    assert len(yazilar) == 2
    assert all(kutu(w).intersection(e).area < 1e-6 for w in yazilar for e in engel)
    cizgi = [l for l in ax.lines if l.get_color() == DEGER["gorsel_rengi"]]
    assert len(cizgi) == sum(len(TF.BLOKLAR[e["tur"]]["cizgiler"]) for e in E)
    monkeypatch.undo(); plt.close(fig)


def test_bloklar_katalogdan(monkeypatch):
    """Eşyanın biçimi elle yazılmadı: dosya, katalog DXF'inden yeniden okunanla aynı.
    Katalogdaki yazı ("90*200") eşya değildir: çerçevesi bloğa girmez, yazı tipi hiç ölçülmez (makineye göre değişir)."""
    from ezdxf import disassemble
    from araclar import tefris_bloklari as B

    def olcme(*a, **k):
        raise AssertionError("tefriş bloğu yazı tipine bağlı")
    monkeypatch.setattr(disassemble.fonts, "make_font", olcme)
    assert json.loads(B.CIKTI.read_text(encoding="utf-8")) == json.loads(json.dumps(B.veri()))
    en = {ad: (b["en_cm"], b["derinlik_cm"]) for ad, b in TF.BLOKLAR.items()}
    assert en == {"klozet": (44.0, 70.4), "dus": (80.0, 80.0), "lavabo": (60.0, 50.0), "buzdolabi": (70.0, 65.0), "ocak": (60.0, 61.5),
                  "evye": (100.0, 50.0), "masa": (130.0, 125.0), "televizyon": (150.0, 30.0), "koltuk": (147.5, 75.0), "sehpa": (70.0, 70.0),
                  "cift_yatak": (260.0, 203.0), "tek_yatak": (90.0, 200.0), "komodin": (40.0, 42.0), "gardirop": (150.0, 50.0)}


def _aynala(e):
    e.dxf.xscale = -e.dxf.xscale


def _cevir(e):
    """Eşyayı kendi kutusunun içinde 180° çevirir: kutu aynı, sırt odaya bakar."""
    b = ebbox.extents(e.virtual_entities()); ox, oy = b.extmin.x + b.extmax.x, b.extmin.y + b.extmax.y
    e.dxf.insert = (ox - e.dxf.insert.x, oy - e.dxf.insert.y); e.dxf.rotation = (e.dxf.rotation + 180) % 360


@pytest.mark.parametrize("ad, islem, hata", [
    ("KLOZET", lambda e: e.translate(0, -5, 0), "ortasından 5.00 cm"),
    ("KLOZET", _cevir, "KLOZET sırtı vasistasın duvarında değil"),
    ("KLOZET", lambda e: e.translate(4, 0, 0), "KLOZET sırtı vasistasın duvarında değil"),
    ("DUS_TEKNESI", _aynala, "süzgeci odanın köşesinde değil"),
    ("DUS_TEKNESI", lambda e: e.translate(8, 0, 0), "DUS_TEKNESI sırtı vasistasın duvarında değil"),
    ("LAVABO", lambda e: e.translate(0, -60, 0), "kapı kanadı LAVABO"),
    ("LAVABO", _cevir, "LAVABO sırtı duşun yaslandığı yan duvarda değil"),
    ("LAVABO", lambda e: e.translate(12, 0, 0), "LAVABO duş ile karşı duvarın ortasında değil"),
    ("LAVABO", lambda e: (setattr(e.dxf, "xscale", 0.5), setattr(e.dxf, "yscale", 0.5)), "LAVABO katalog boyunda değil"),
    ("DUS_TEKNESI", lambda e: e.doc.modelspace().delete_entity(e), "Tefriş adedi"),
])
def test_denetim_bozuk_esyayi_yakalar(cizim, ad, islem, hata):
    """Motor'un kaydedilmiş DXF denetimi yeri, yönü, boyu ve adedi ölçer (geometri hakemi, 2 Ocak 2027: yalnız kutu ölçülüyordu)."""
    plan = G.kur(_ie()); limit = plan.W + 150.0
    assert TF.denetle(cizim["tefrisli"], plan, limit) == []
    doc = ezdxf.readfile(cizim["klasor"] / "a" / "cizim.dxf")
    (e,) = [e for e in doc.modelspace().query("INSERT") if e.dxf.name == "TEFRIS_" + ad]
    islem(e)
    assert hata in " ".join(TF.denetle(doc, plan, limit))


def test_depoda_baska_ev_tasimiyor():
    """Yeni kural yalnız bu eve anahtarla girer (banyo, mutfak ve mobilya girdisi): depodaki öteki İş Emri'lerinde anahtar yok."""
    tasiyan = []
    for desen in TARANAN:
        for yol in sorted(KOK.glob(desen)):
            if '"tefris"' in yol.read_text(encoding="utf-8", errors="ignore"):
                tasiyan.append(str(yol.relative_to(KOK)))
    assert tasiyan == GIRDI


@pytest.mark.parametrize("deger", [["salon"], "banyo", ["banyo", "banyo"], [], ["Banyo"]])
def test_yanlis_yazim_acik_hata(deger):
    """K21: onaysız oda, liste olmayan değer, tekrar ve boş liste sessizce yutulmaz."""
    ie = _ie(); ie["cikti"]["tefris"] = deger
    with pytest.raises(G.IsEmriHatasi):
        G.kur(ie)


def test_pano_olculu_planda_acik_hata():
    ie = _ie(); del ie["cikti"]["plan_olcusu"]
    with pytest.raises(G.IsEmriHatasi):
        G.kur(ie)


def test_kurali_olmayan_banyo_acik_hata(tmp_path):
    """K21: banyonun penceresi yoksa ya da vasistas değilse kural yok; Motor yer uydurmaz, çizmeden durur, dosya yazmaz (K23)."""
    for i, boz in enumerate((lambda a, L: L.remove(a), lambda a, L: a.__setitem__("olcu", "120x120"))):
        ie = _ie()
        (a,) = [a for a in ie["acikliklar"] if a["tur"] == "pencere" and a.get("mahal") == "BANYO"]
        boz(a, ie["acikliklar"])
        k = tmp_path / str(i); k.mkdir()
        with pytest.raises(G.IsEmriHatasi, match="kural yok"):
            dxf_out.uret(ie, k, ad_govde="cizim")
        assert not list(k.glob("*.pdf")) and not list(k.glob("*.dxf"))


def test_disari_acilan_kapida_acik_hata(tmp_path):
    """Banyo kapısı hole açılırsa önünde bırakılacak boşluk için ölçü yok: kural yok, dosya yazılmaz (geometri hakemi, 2 Ocak 2027)."""
    ie = _ie()
    (k,) = [a for a in ie["acikliklar"] if a["tur"] == "ic_kapi" and "BANYO" in a["arasi"]]
    k["arasi"] = k["arasi"][::-1]
    with pytest.raises(G.IsEmriHatasi, match="odaya açılan iç kapı değil.*kural yok"):
        dxf_out.uret(ie, tmp_path, ad_govde="cizim")
    assert not list(tmp_path.glob("*.pdf")) and not list(tmp_path.glob("*.dxf"))
