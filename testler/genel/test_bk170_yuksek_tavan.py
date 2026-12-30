"""Yüksek tavanlı çelik ev (BK-170). Beş yeni anahtar: kalkandaki üst pencere (`cati.kalkanlar[].pencereler`), yüksek tavanın metrajı
(`yuksek_tavanlar`), siparişte yazılı çelik toplamı (`celik_toplam_kg`), tek tek çıkan kalemler (`kapsam.haric_kalemler`) ve paftada
olup motorun saymadığı parçalar (`ek_kalemler`).

Anahtarı yazmayan tanımın çıktısı bayt bayt aynıdır (altın testler ve `dogrula.py` izleri bunu sınar; burada yeni davranış ve anahtarsız
kalkanın aynı kaldığı). Girdi havuzdaki KT-05: cumbasının alnında üçgen pencere var, tanımında yoktu ("tanımda yok" notu)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest
from shapely.geometry import Polygon

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from beyin import tanim_germe  # noqa: E402
from motor.genel import cati_genel, girdi_genel, ifc_genel, yapi  # noqa: E402
from motor.genel import ciz_genel, kural, sablon_pafta, yukleme  # noqa: E402
from motor.genel import sahne as sahne_m  # noqa: E402

KT05 = json.loads((KOK / "modeller" / "havuz" / "KT05.json").read_text(encoding="utf-8"))
YAMUK = {"ad": "PÜ", "bas": 530.0, "en": 238.0, "alt": 275.0, "yan": 41.0, "tepe": 79.0, "etiket": "238/79"}


def _tanim(*pencere) -> dict:
    t = json.loads(json.dumps(KT05))
    if pencere:
        next(k for k in t["cati"]["kalkanlar"] if k["ad"] == "cumba kalkanı")["pencereler"] = list(pencere)
    return t


def _cumba(t: dict) -> dict:
    return next(k for k in cati_genel.cati_kur(t["cati"])["kalkanlar"] if k["ad"] == "cumba kalkanı")


def test_yamuk_pencere_kalkandan_dusulur():
    bos, dolu = _cumba(_tanim()), _cumba(_tanim(YAMUK))
    assert "pencereler" not in bos
    assert dolu["kose"] == bos["kose"]
    p = dolu["pencereler"][0]
    assert p["kose"] == [(530.0, 275.0), (768.0, 275.0), (768.0, 316.0), (649.0, 354.0), (530.0, 316.0)]
    assert p["alan_m2"] == pytest.approx(238 * (41 + 79) / 2 / 1e4)
    assert bos["alan_m2"] - dolu["alan_m2"] == pytest.approx(p["alan_m2"])


def test_ucgen_pencere():
    p = _cumba(_tanim({"ad": "Ü", "bas": 549.0, "en": 200.0, "alt": 285.0, "yan": 0, "tepe": 60.0}))["pencereler"][0]
    assert p["kose"] == [(549.0, 285.0), (749.0, 285.0), (649.0, 345.0)]
    assert p["etiket"] == "200/60"


@pytest.mark.parametrize("degis, soz", [
    ({"alt": 330.0}, "dışına taşıyor"), ({"bas": 380.0}, "dışına taşıyor"),
    ({"yan": 90.0}, "tutarsız"), ({"en": 0}, "tutarsız")])
def test_sigmayan_pencere_durur(degis, soz):
    with pytest.raises(ValueError, match=soz):
        _cumba(_tanim({**YAMUK, **degis}))


def test_ust_uste_iki_pencere_durur():
    kucuk = {**YAMUK, "en": 100.0, "yan": 20.0, "tepe": 30.0}
    sol, sag = kucuk, {**kucuk, "ad": "PÜ2", "bas": 660.0}
    a, b = _cumba(_tanim(sol, sag)), _cumba(_tanim())
    assert b["alan_m2"] - a["alan_m2"] == pytest.approx(2 * 100 * (20 + 30) / 2 / 1e4)
    with pytest.raises(ValueError, match="üst üste"):
        _cumba(_tanim(sol, {**sag, "bas": 600.0}))


def test_pafta_ozellik_satiri_ust_pencereyi_sayar():
    def satir(t):
        y = yapi.kur(t)
        return sablon_pafta.ozellikler(t, y, cati_genel.cati_kur(t["cati"]), kural.oku(), {})["Pencereler"]
    a, b = satir(_tanim()), satir(_tanim(YAMUK))
    n = int(a.split()[0])
    assert b == a.replace(f"{n} adet", f"{n + 1} adet")[:-1] + ", 238/79 üst)"


def test_gorunuste_yalniz_on_cephede():
    y = yapi.kur(_tanim(YAMUK))
    S = sahne_m.sahne_kur(y, cati_genel.cati_kur(y["tanim"]["cati"]))
    ust = [s for s in S if s.get("ust_pencere")]
    assert [(s["tur"], s["ad"], s["en"]) for s in ust] == [("pencere", "PÜ", 238.0)]
    assert sahne_m.normal(ust[0]["kose"])[1] < 0                     # cumba güneye bakar
    taban = yapi.kur(_tanim())
    S0 = sahne_m.sahne_kur(taban, cati_genel.cati_kur(taban["tanim"]["cati"]))
    assert [s for s in S if not s.get("ust_pencere")] == S0           # öteki yüzeyler aynı


def _hacim(e) -> float:
    import ifcopenshell.geom
    from ifcopenshell.util import shape
    return shape.get_volume(ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), e).geometry)


def test_ifc_kalkani_bosluklu_ve_pencereli(tmp_path):
    import ifcopenshell
    delikli = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)], [[(4, 4), (6, 4), (6, 6), (4, 6)]])
    assert sum(Polygon(q).area for q in ifc_genel.deliksiz(delikli)) == pytest.approx(96)
    hacim, pencere = [], []
    for i, t in enumerate((_tanim(), _tanim(YAMUK))):
        yol = tmp_path / f"{i}.ifc"
        ifc_genel.Uretici(t, kural.oku(), "deneme").calistir(yol)
        assert ifc_genel.dogrula(yol)["sema_hatasi"] == 0
        m = ifcopenshell.open(str(yol))
        hacim.append(_hacim(next(e for e in m.by_type("IfcPlate") if e.Name == "KALKAN_cumba kalkanı")))
        pencere.append({e.Name for e in m.by_type("IfcWindow")})
    assert pencere[1] - pencere[0] == {"PENCERE_238/79_PÜ"}
    assert hacim[0] - hacim[1] == pytest.approx(238 * (41 + 79) / 2 / 1e4 * 0.03, rel=0.01)      # kalkan kaplaması 3 cm


def _girdi(t: dict) -> dict:
    kur = kural.oku()
    y = yapi.kur(t)
    c = cati_genel.cati_kur(y["tanim"]["cati"], kur)
    return girdi_genel.girdi(y, c, girdi_genel.metraj(y, c, kur), kur, "deneme")


def _liste(t: dict) -> dict:
    return {(s["kalem"], s["boyut"]): s for s in yukleme.hesapla(_girdi(t), kural.oku())["satirlar"]}


def test_liste_pencere_kapsamdaysa_yazar():
    def satirlar(t):
        return [r for r in _girdi(t)["kapi_pencere"] if "üst pencere" in r["kalem"]]
    assert satirlar(_tanim(YAMUK)) == []                                # KT-05'te pencere alıcıya ait
    t = _tanim(YAMUK); t["kapsam"]["pencere"] = True
    assert [(r["boyut"], r["adet"]) for r in satirlar(t)] == [("238/79", 1)]


def test_germe_kalkan_degismezse_surer_degisirse_durur():
    t2, _ = tanim_germe.oda_degistir(_tanim(YAMUK), "Yatak Odası 1", "K", 25, True)          # kuzeye uzar; cumba kalkanı aynı kalır
    assert next(k for k in t2["cati"]["kalkanlar"] if k.get("pencereler"))["pencereler"] == [YAMUK]
    t, f = _tanim(YAMUK), tanim_germe._Donusum("x", 1, 25, True, 790.0)                       # cumbanın içinden geçen kesit: kalkan uzar
    with pytest.raises(tanim_germe.GermeHatasi, match="cumba kalkanı üst pencereli"):
        tanim_germe._donustur(t, f, yapi.kur(_tanim(YAMUK)))


@pytest.mark.parametrize("anahtar", ["yuksek_tavanlar", "celik_toplam_kg", "ek_kalemler"])
def test_germe_olcuye_bagli_anahtarda_durur(anahtar):
    t = _tanim()
    t[anahtar] = [{"x": 1}]
    with pytest.raises(tanim_germe.GermeHatasi, match=anahtar):
        tanim_germe._donustur(t, tanim_germe._Donusum("y", 1, 25, True, 500.0), yapi.kur(_tanim()))


def test_yuksek_tavan_alin_ucgenlerini_ve_egimli_yuzu_ekler():
    kutu = [657.0, 11.0, 889.0, 235.0]                                          # sırt güney–kuzey: en 232, boy 224
    t = _tanim()
    t["yuksek_tavanlar"] = [{"mahal": "Salon - Mutfak", "kutu": kutu, "sirt": "y", "egim": 0.33}]
    a, b = _girdi(_tanim()), _girdi(t)
    o0, o1 = (next(o for o in g["odalar"] if o["ad"] == "Salon - Mutfak") for g in (a, b))
    assert o1["duvar_brut_m2"] - o0["duvar_brut_m2"] == pytest.approx(2 * 2.32 * (1.16 * 0.33) / 2, abs=0.002)
    assert o1["alan_m2"] == o0["alan_m2"]
    assert b["uyarilar"] == a["uyarilar"]                                         # makas adedi paftadan; karkas kuralı isteyen tanımda uyarır:
    assert girdi_genel.YT_UYARISI in _girdi({**{k: v for k, v in t.items() if k != "celik_modeli"}, "karkas": "kural"})["uyarilar"]
    assert b["tavan_m2"]["beyaz"] - a["tavan_m2"]["beyaz"] == pytest.approx(2.32 * 2.24 * ((1 + 0.33 ** 2) ** 0.5 - 1), abs=0.011)
    om = ("Tavan omegası (60'lık)", "L 3750")                                   # çatı paneline alçıpan doğrudan vidalanır: omega yok
    assert _liste(_tanim())[om]["olcu"] - _liste(t)[om]["olcu"] == pytest.approx(2.32 * 2.24 / 0.6, abs=0.05)
    kucuk = {**YAMUK, "bas": 589.0, "en": 120.0, "yan": 12.0, "tepe": 30.0}     # alının üst penceresi duvarın boşluğu olur
    k2 = [500.0, 11.0, 800.0, 235.0]
    p, q = _tanim(kucuk), _tanim()
    for x in (p, q):
        x["yuksek_tavanlar"] = [{**t["yuksek_tavanlar"][0], "kutu": k2}]
    o2, o3 = (next(o for o in _girdi(x)["odalar"] if o["ad"] == "Salon - Mutfak") for x in (p, q))
    assert o2["bosluk_m2"] == o3["bosluk_m2"] + [pytest.approx(120 * (12 + 30) / 2 / 1e4)]
    p["yuksek_tavanlar"][0]["kutu"] = [709.0, 11.0, 889.0, 235.0]               # pencere kutunun dışında: düşmez
    q["yuksek_tavanlar"][0]["kutu"] = [709.0, 11.0, 889.0, 235.0]
    o4, o5 = (next(o for o in _girdi(x)["odalar"] if o["ad"] == "Salon - Mutfak") for x in (p, q))
    assert o4["bosluk_m2"] == o5["bosluk_m2"]


@pytest.mark.parametrize("pencere, kutu, soz", [
    (YAMUK, [500.0, 11.0, 800.0, 235.0], "alnına sığmıyor"),                    # tepesi (354) eğimli tavanın (319,5) üstünde
    ({**YAMUK, "bas": 589.0, "en": 120.0, "yan": 12.0, "tepe": 30.0}, [650.0, 11.0, 889.0, 235.0], "alnına sığmıyor")])      # yarısı kutunun dışında
def test_alnina_sigmayan_ust_pencere_durur(pencere, kutu, soz):
    t = _tanim(pencere)
    t["yuksek_tavanlar"] = [{"mahal": "Salon - Mutfak", "kutu": kutu, "sirt": "y", "egim": 0.33}]
    with pytest.raises(SystemExit, match=soz):
        _girdi(t)


@pytest.mark.parametrize("degis, soz", [
    ({"mahal": "Salon"}, "uyuşmuyor"), ({"kutu": [657.0, -60.0, 889.0, 164.0]}, "uyuşmuyor"), ({"egim": 0}, "uyuşmuyor"),
    ({"sirt": "Y"}, "sırtı"), ({"egim": 33}, "çatının üstüne çıkıyor"), (None, "üst üste")])
def test_yuksek_tavan_yanlis_tanimda_durur(degis, soz):
    yt = {"mahal": "Salon - Mutfak", "kutu": [657.0, 11.0, 889.0, 235.0], "sirt": "y", "egim": 0.33}
    t = _tanim()
    t["yuksek_tavanlar"] = [yt, dict(yt)] if degis is None else [{**yt, **degis}]
    with pytest.raises(SystemExit, match=soz):
        _girdi(t)


def test_yuksek_tavan_panelli_yontemde_durur():
    t = _tanim()
    t["cati"]["yontem"] = "panel"
    t["yuksek_tavanlar"] = [{"mahal": "Salon - Mutfak", "kutu": [657.0, 11.0, 889.0, 235.0], "sirt": "y", "egim": 0.33}]
    with pytest.raises(SystemExit, match="çatı panelli yöntem"):
        _girdi(t)


def test_celik_toplami_siparisteki_agirliga_gelir():
    t = _tanim()
    t["celik_toplam_kg"] = {"kg": 2100, "kaynak": "sipariş"}
    a, b = _liste(_tanim()), _liste(t)
    top = ("Toplam (adedi ve kg'ı bilinenler)", "")
    cs = [k for k, s in b.items() if s["grup"] == "Çelik panel" and k != top]
    assert b[top]["kg"] == 2100 and round(sum(b[k]["kg"] for k in cs), 2) == 2100
    for k in cs:
        assert b[k]["adet"] == a[k]["adet"]
        assert b[k]["kg"] == pytest.approx(a[k]["kg"] * 2100 / a[top]["kg"], abs=0.05)
        assert b[k]["formul"].endswith("sipariş toplamına oranlandı")
    assert {k: s for k, s in a.items() if s["grup"] != "Çelik panel"} == {k: s for k, s in b.items() if s["grup"] != "Çelik panel"}


def test_haric_kalem_yalniz_kendi_satirini_cikarir():
    t = _tanim()
    t["kapsam"]["haric_kalemler"] = ["Tekli priz", "Ampul"]
    a, b = _liste(_tanim()), _liste(t)
    assert set(a) - set(b) == {("Tekli priz", "adet"), ("Ampul", "adet")}
    assert all(b[k] == a[k] for k in b)
    t["kapsam"]["haric_kalemler"] = ["Priz"]
    with pytest.raises(SystemExit, match="Hariç kalem listede yok"):
        _liste(t)
    t["kapsam"]["haric_kalemler"] = ["Boy C profil"]
    with pytest.raises(SystemExit, match="çelik grubundan"):
        _liste(t)


def test_ek_kalem_kaynagiyla_yazilir():
    t = _tanim()
    t["ek_kalemler"] = [{"grup": "Metal aksam", "kalem": "Kutu profil (kiriş) 100 × 100", "boyut": "L 5580", "adet": 2, "kaynak": "makas paftası"}]
    a, b = _liste(_tanim()), _liste(t)
    assert set(b) - set(a) == {("Kutu profil (kiriş) 100 × 100", "L 5580")}
    assert (b[("Kutu profil (kiriş) 100 × 100", "L 5580")]["adet"], b[("Kutu profil (kiriş) 100 × 100", "L 5580")]["durum"]) == (2, "liste")
    assert all(b[k] == a[k] for k in a)
    for grup in ("Çelik panel", "Sıhhi tesisat", "Yok"):                       # sessizce düşen ya da çelik toplamını bozan ek kalem olmaz
        t["ek_kalemler"][0]["grup"] = grup
        t["kapsam"]["sihhi_tesisat"] = False
        with pytest.raises(SystemExit, match="Ek kalem yazılamadı"):
            _liste(t)


def test_kat_planinda_ust_pencere_alttakinin_yazisina_eklenir():
    """Plan kesiti alttaki pencereden geçer; üstteki duvardaki yerinde kesik çizgidir, ölçüsü alttakinin yazısında durur."""
    assert ciz_genel.ust_pencereler(yapi.kur(_tanim())) == []
    y = yapi.kur(_tanim(YAMUK))
    u, = ciz_genel.ust_pencereler(y)
    alt = next(a for a in y["acikliklar"] if a["ad"] == u["alti"])
    d = y["adli"][alt["duvar"]]
    assert (alt["en"], alt["yuk"], u["kenar"]) == (180, 180, "alt")                         # cumbanın ön penceresi
    assert u["kutu"] == (530.0, d["kutu"][1] - ciz_genel.UST_PAY, 768.0, d["kutu"][3] + ciz_genel.UST_PAY)
    assert ciz_genel.pencere_etiketi(alt, [u]) == "180/180 + ÜST 238/79"
    assert all("ÜST" not in ciz_genel.pencere_etiketi(a, [u]) for a in y["acikliklar"] if a["ad"] != alt["ad"])
    t = _tanim(YAMUK)                                                                        # altında pencere yoksa kendi yazısı
    t["acikliklar"] = [a for a in t["acikliklar"] if a["ad"] != alt["ad"]]
    assert ciz_genel.ust_pencereler(yapi.kur(t))[0]["alti"] is None


@pytest.mark.parametrize("altsiz", [False, True])
def test_uc_plan_ciziminde_kesik_cizgi_ve_yazi(altsiz, tmp_path, monkeypatch):
    """Bayi planı, Örnek Şablon paftası ve DXF aynı yazıyı basar, DXF'te kutu kesik çizgidir; üst pencerenin yazısı hiçbir sayfada başka yazıya binmez."""
    import ezdxf
    import matplotlib.figure
    from matplotlib.backends.backend_pdf import PdfPages
    from motor.genel import uret, yazi_cakisma
    t = _tanim(YAMUK)
    if altsiz:
        t["acikliklar"] = [a for a in t["acikliklar"] if (a["en"], a["yuk"]) != (180, 180)]
    beklenen = "ÜST 238/79" if altsiz else "180/180 + ÜST 238/79"
    yazili, cakisan = set(), []

    def bak(fig, ad):
        cakisan.extend((ad, c) for c in yazi_cakisma.denetle(fig, ad)["cakisan"] if any("ÜST" in str(x) for x in c))
        if any(beklenen == x.get_text() for x in fig.findobj(matplotlib.text.Text)):
            yazili.add(ad)
    asil_fig, asil_pdf = matplotlib.figure.Figure.savefig, PdfPages.savefig
    monkeypatch.setattr(matplotlib.figure.Figure, "savefig", lambda f, yol, *a, **k: (bak(f, Path(str(yol)).name), asil_fig(f, yol, *a, **k))[1])
    monkeypatch.setattr(PdfPages, "savefig", lambda pdf, figure=None, **k: (bak(figure, "pafta"), asil_pdf(pdf, figure, **k))[1])
    girdi = tmp_path / "KT05.json"
    girdi.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
    m = uret.uret(girdi, tmp_path / "c", revizyon=1, perspektif=False, bayi=True, bilgi={"bayi_adi": "Deneme Bayi"})
    assert m["passed"], m.get("warnings")
    assert cakisan == []
    assert "pafta" in yazili and any(a.endswith("plan_bayi.png") for a in yazili), yazili
    dxf = next((tmp_path / "c").glob("*.dxf"))
    ms = ezdxf.readfile(dxf).modelspace()
    assert beklenen in [e.dxf.text for e in ms if e.dxftype() == "TEXT"]
    u, = ciz_genel.ust_pencereler(yapi.kur(t))
    kutu = {(round(a, 1), round(b, 1)) for a in (u["kutu"][0], u["kutu"][2]) for b in (u["kutu"][1], u["kutu"][3])}
    kesik = [{(round(q[0], 1), round(q[1], 1)) for q in e.get_points("xy")} for e in ms if e.dxftype() == "LWPOLYLINE" and e.dxf.linetype == "DASHED"]
    assert kutu in kesik


def _bacali(kutu) -> dict:
    t = _tanim()
    t["duvar_siniflari"]["baca"] = {"ad": "baca", "profil": "80x45x0,8", "yalitim": False, "yuz": {"ic": "ic"}}
    t["duvarlar"].append({"ad": "BACA", "sinif": "baca", "kutu": kutu, "yukseklik": 270, "ust_kot": 480})
    return t


def test_yuksek_tavanin_icindeki_baca():
    """Kutunun içindeki baca tavandan ve omegasız alandan düşülür; yüzü eğimli tavana kadar uzar."""
    yt = [{"mahal": "Salon - Mutfak", "kutu": [657.0, 11.0, 889.0, 235.0], "sirt": "y", "egim": 0.33}]
    baca = [853.0, 100.0, 889.0, 136.0]                                                       # 36 × 36, kutunun doğu kenarına dayalı
    def oda(t):
        return next(o for o in _girdi(t)["odalar"] if o["ad"] == "Salon - Mutfak"), _girdi(t)
    (o0, g0), (o1, g1) = oda(_bacali(baca)), oda({**_bacali(baca), "yuksek_tavanlar": yt})
    alin = 2 * 2.32 * (1.16 * 0.33) / 2
    yuz = 4 * 0.36 * 0.18 * 0.33                                                              # bacanın ortası sırttan 98 cm: tavan orada 18 cm × eğim
    assert o1["duvar_brut_m2"] - o0["duvar_brut_m2"] == pytest.approx(alin + yuz, abs=0.002)
    assert g1["tavan_m2"]["beyaz"] - g0["tavan_m2"]["beyaz"] == pytest.approx((2.32 * 2.24 - 0.36 ** 2) * ((1 + 0.33 ** 2) ** 0.5 - 1), abs=0.011)


def test_dis_duvar_osb_ve_genis_sacak_omegasi():
    """Eren Aykut standardı: dış malzemede "osb" yazarsa Boardex'in altındaki OSB kalınlığıyla satır olur; 140'lık duvarın saçak omegası adıyla."""
    t = _tanim()
    t["yuz_kaplamalari"]["dis"]["malzeme"] = ["boardex", "osb"]
    t["cati"]["sacak_omegasi"] = "Geniş saçak omegası (180 × 2500)"
    a, b = _liste(_tanim()), _liste(t)
    yeni, giden = {k[0] for k in set(b) - set(a)}, {k[0] for k in set(a) - set(b)}
    assert "Dış duvar OSB 11 mm" in yeni and not any("Dış duvar OSB" in k[0] for k in a)
    assert "Geniş saçak omegası (180 × 2500)" in yeni and "Saçak omegası" in giden
    boardex = next(s for k, s in b.items() if "oardex" in k[0] and s["grup"] == next(v["grup"] for q, v in b.items() if q[0] == "Dış duvar OSB 11 mm"))
    osb = next(s for k, s in b.items() if k[0] == "Dış duvar OSB 11 mm")
    assert osb["olcu"] == pytest.approx(boardex["olcu"], rel=0.05), (osb, boardex)


INEN = {"ad": "PÜ", "bas": 559.0, "en": 180.0, "alt": 225.0, "yan": 58.0, "tepe": 86.0, "etiket": "180/86"}      # duvar üstü 270: 45 cm'si duvarda
KUTU = {"mahal": "Salon - Mutfak", "kutu": [500.0, 11.0, 800.0, 235.0], "sirt": "y", "egim": 0.33}


def _inen(**degis) -> dict:
    t = _tanim({**INEN, **degis})
    t["yuksek_tavanlar"] = [KUTU]
    return t


def test_duvara_inen_ust_pencere_iki_yuzden_de_dusulur():
    """Çelikte alın ile duvar paneli arasında ayrım yok: üst pencere duvar üstünün altından başlarsa o parçası duvarın boşluğudur."""
    bos, inen = _cumba(_tanim()), _cumba(_tanim(INEN))
    p = inen["pencereler"][0]
    assert cati_genel.cati_kur(_tanim()["cati"])["kalkanlar"] and _tanim()["cati"]["duvar_ustu"] == 270
    assert p["duvar_alan_m2"] == pytest.approx(1.80 * 0.45)
    assert bos["alan_m2"] - inen["alan_m2"] == pytest.approx(p["alan_m2"] - p["duvar_alan_m2"])
    assert "duvar_alan_m2" not in _cumba(_tanim(YAMUK))["pencereler"][0]
    kur, y = kural.oku(), yapi.kur(_inen())
    c = cati_genel.cati_kur(y["tanim"]["cati"], kur)
    (d, q, a0, a1), = cati_genel.duvara_inen_pencereler(y, c)
    alt = next(a for a in y["acikliklar"] if (a["en"], a["yuk"]) == (180, 180) and a["duvar"] == d["ad"])
    assert (q["ad"], a0, a1) == ("PÜ", 559.0, 739.0) and alt["z1"] <= INEN["alt"]
    t0 = _inen()
    t0["cati"]["kalkanlar"] = _tanim()["cati"]["kalkanlar"]                                   # aynı ev, üst penceresiz
    y0 = yapi.kur(t0)
    m0, m1 = girdi_genel.metraj(y0, cati_genel.cati_kur(t0["cati"], kur), kur), girdi_genel.metraj(y, c, kur)
    n0, n1 = (sum(f["net_m2"] for f in m["dis_yuzler"] if f["duvar"] == d["ad"]) for m in (m0, m1))
    assert n0 - n1 == pytest.approx(1.80 * 0.45, abs=2e-4)
    assert m1["yalitim"]["bosluk_m2"] - m0["yalitim"]["bosluk_m2"] == pytest.approx(1.80 * 0.45)
    ek = [b for b in m1["dis_bosluklar"] if b not in m0["dis_bosluklar"]]
    assert [(b["ad"], round(b["en"] * b["boy"], 3)) for b in ek] == [("üst pencere 180/86 (duvardaki parçası)", round(1.80 * 0.45, 3))]
    o0, o1 = (next(o for o in m["odalar"] if o["ad"] == "Salon - Mutfak") for m in (m0, m1))
    assert o1["bosluk_m2"] == o0["bosluk_m2"] + [pytest.approx(p["alan_m2"], abs=1e-4)]       # içeride tek boşluk: pencerenin tamamı


def test_icteki_nem_bariyeri_butun_ic_yuzleri_kaplar():
    """Lokman, 30 Aralık 2026 12:38:47 UTC: "Nem Bariyeri içte de var"; kart 12:41:46: "Bütün iç yüzler (OSB'li her yer)"."""
    t = _inen()
    t["yuz_kaplamalari"]["ic"]["malzeme"] = [*t["yuz_kaplamalari"]["ic"].get("malzeme", []), "nem_bariyeri"]
    a, b = _liste(_inen()), _liste(t)
    (ad, satir), = [(k, s) for k, s in b.items() if k not in a]
    alcipan = sum(s["olcu"] for k, s in b.items() if k[0].startswith("Duvar alçıpan"))
    assert ad[0] == "Nem bariyeri (iç yüzler)" and satir["birim"] == "m²" and satir["olcu"] == pytest.approx(alcipan, abs=0.02)
    assert satir["adet"] == math.ceil(satir["olcu"] * 1.08) and {k: s for k, s in b.items() if k != ad} == a


@pytest.mark.parametrize("degis, soz", [
    ({"alt": 190.0, "yan": 93.0, "tepe": 121.0}, "altındaki açıklığa değiyor"),
    ({"alt": 150.0, "yan": 20.0, "tepe": 60.0}, "dışına taşıyor")])                          # bütünü duvarda: kalkan penceresi değil
def test_duvara_inen_pencere_yanlis_yerde_durur(degis, soz):
    with pytest.raises(ValueError, match=soz):
        _girdi(_inen(**degis))


def test_duvara_inen_pencere_duz_tavanin_onunde_durur():
    with pytest.raises(SystemExit, match="arkasında yüksek tavan yok"):
        _girdi(_tanim(INEN))


def test_duvara_inen_pencerede_duvar_ile_alin_arasinda_cizgi_yok():
    def sira(t):
        y = yapi.kur(t)
        return [(s["tur"], s["ad"]) for s in sahne_m.sahne_kur(y, cati_genel.cati_kur(y["tanim"]["cati"]))], y
    (a, _), (b, y) = sira(_tanim(YAMUK)), sira(_tanim(INEN))
    d = cati_genel.duvara_inen_pencereler(y, cati_genel.cati_kur(y["tanim"]["cati"]))[0][0]["ad"]
    i = b.index(("kalkan", "cumba kalkanı"))
    assert b[i - 1] == ("duvar", d) and ("duvar", d) not in b[i:]                              # duvarın yüzünün hemen arkasından: tek yüz
    assert sorted(a) == sorted(b)


def _kutu(e) -> list[float]:
    """Ürünün sınırları (cm): x0, y0, z0, x1, y1, z1."""
    import ifcopenshell.geom
    a = ifcopenshell.geom.settings(); a.set("use-world-coords", True)
    v = ifcopenshell.geom.create_shape(a, e).geometry.verts
    return [round(f(v[i::3]) * 100, 1) for f in (min, max) for i in range(3)]


def test_ifc_duvara_inen_pencere_duvari_da_deler_ve_yerinde_durur(tmp_path):
    """Boşluk, doğrama ve görünüşteki pencere aynı yerde; doğrama duvardaki boşluğa bağlı, alttaki pencereyle aynı düzlemde; tavan pencereyi kesmez."""
    import ifcopenshell
    from ifcopenshell.util import element
    t0 = _inen()
    t0["cati"]["kalkanlar"] = _tanim()["cati"]["kalkanlar"]
    m = []
    for i, t in enumerate((t0, _inen())):
        yol = tmp_path / f"{i}.ifc"
        ifc_genel.Uretici(t, kural.oku(), "deneme").calistir(yol)
        assert ifc_genel.dogrula(yol)["sema_hatasi"] == 0
        m.append(ifcopenshell.open(str(yol)))
    assert not [e for e in m[0].by_type("IfcOpeningElement") if e.Name == "BOSLUK_PÜ"]
    o, = [e for e in m[1].by_type("IfcOpeningElement") if e.Name == "BOSLUK_PÜ"]
    w, = [e for e in m[1].by_type("IfcWindow") if e.Name == "PENCERE_180/86_PÜ"]
    duvar = o.VoidsElements[0].RelatingBuildingElement.Name
    assert [f.RelatedBuildingElement.Name for f in o.HasFillings] == [w.Name]
    y = yapi.kur(_inen())
    alt = next(a for a in y["acikliklar"] if (a["en"], a["yuk"]) == (180, 180) and a["duvar"] == duvar)
    ka = _kutu(next(e for e in m[1].by_type("IfcWindow") if e.Name.endswith("_" + alt["ad"])))
    kw, ko = _kutu(w), _kutu(o)
    assert (kw[0], kw[2], kw[3], kw[5]) == (ko[0], ko[2], ko[3], ko[5]) == (559.0, 225.0, 739.0, 311.0)
    assert (kw[1], kw[4]) == (ka[1], ka[4])
    v0, v1 = (_hacim(next(e for e in x.by_type("IfcWall") if e.Name == duvar)) for x in m)
    kalin = _kutu(next(e for e in m[0].by_type("IfcWall") if e.Name == duvar))
    assert v0 - v1 == pytest.approx(1.80 * 0.45 * (kalin[4] - kalin[1]) / 100, rel=0.01)
    n0, n1 = (element.get_psets(next(e for e in x.by_type("IfcWall") if e.Name == duvar))["Qto_WallBaseQuantities"]["NetSideArea"] for x in m)
    assert n0 - n1 == pytest.approx(1.80 * 0.45, abs=2e-4)
    tv = next(e for e in m[1].by_type("IfcCovering") if e.Name == "TAVAN_Salon - Mutfak")                       # tavan: kutuda eğimli, sırtı 319,5
    oda = next(o_ for o_ in _girdi(_inen())["odalar"] if o_["ad"] == "Salon - Mutfak")
    assert element.get_psets(tv)["Qto_CoveringBaseQuantities"]["NetArea"] == pytest.approx(oda["tavan_m2"], abs=0.35)     # net çizgi ile kutu arasında pay
    assert _kutu(tv)[5] == pytest.approx(270 + 150 * 0.33, abs=0.1)


def test_gorunuste_ve_planda_pencere_tanimdaki_yerinde():
    for p in (YAMUK, INEN):
        y = yapi.kur(_tanim(p))
        s, = [s for s in sahne_m.sahne_kur(y, cati_genel.cati_kur(y["tanim"]["cati"])) if s.get("ust_pencere")]
        xs, zs = [q[0] for q in s["kose"]], [q[2] for q in s["kose"]]
        assert (min(xs), min(zs), max(xs), max(zs)) == (p["bas"], p["alt"], p["bas"] + p["en"], p["alt"] + p["tepe"])
        u, = ciz_genel.ust_pencereler(y)
        assert (u["kutu"][0], u["kutu"][2]) == (p["bas"], p["bas"] + p["en"])


def test_etiketsiz_pencere_ayni_yaziyi_alir():
    p = {a: v for a, v in YAMUK.items() if a != "etiket"}
    assert _cumba(_tanim(p))["pencereler"][0]["etiket"] == "238/79" and ciz_genel.ust_pencereler(yapi.kur(_tanim(p)))[0]["etiket"] == "ÜST 238/79"


def test_ust_pencere_vidada_ve_mastikte_bir_kez_sayilir():
    def say(t):
        t["kapsam"]["pencere"] = True
        return next(s["olcu"] for k, s in _liste(t).items() if k[0].startswith("Pencere vidası"))
    assert (say(_tanim(YAMUK)) - say(_tanim()), say(_inen()) - say(_tanim())) == (1, 1)


def test_panel_notu_yalniz_panel_satirinin_adini_degistirir():
    t = _tanim()
    t["cati"]["panel_notu"] = "sacı kalın"
    a, b = (list(_liste(x).values()) for x in (_tanim(), t))
    fark = [(x["kalem"], y["kalem"]) for x, y in zip(a, b, strict=True) if x != y]                     # vida ve kapama satırları aynı
    assert set(fark) in ({("Sandviç panel", "Sandviç panel (sacı kalın)")}, {("Tek kat panel", "Tek kat panel (sacı kalın)")})
    assert all({**x, "kalem": "", "liste_adi": ""} == {**y, "kalem": "", "liste_adi": ""} for x, y in zip(a, b, strict=True))
    adlar = [(x["liste_adi"], y["liste_adi"]) for x, y in zip(a, b, strict=True) if x["kalem"] != y["kalem"]]   # Excel'in bastığı renkli ad
    assert adlar and all(y == f"{x} (sacı kalın)" for x, y in adlar)
    t["cati"]["kaplama"] = "osb_kiremit"
    with pytest.raises(SystemExit, match="yalnız panel kaplamalı"):
        _liste(t)


def test_iki_duvarda_ayni_adli_ust_pencere_iki_bosluktur(monkeypatch):
    """Ön ve arka kalkanın üst pencereleri aynı adı taşıyabilir: boşluk listesinde ikisi de durur, alanları duvarlardan ayrı düşülür."""
    kur, y = kural.oku(), yapi.kur(_inen())
    c = cati_genel.cati_kur(y["tanim"]["cati"], kur)
    (d, q, a0, a1), = cati_genel.duvara_inen_pencereler(y, c)
    d2 = next(w for w in y["duvarlar"] if w["sinif"] == "dis" and w["ad"] != d["ad"])
    monkeypatch.setattr(cati_genel, "duvara_inen_pencereler", lambda *_: [(d, q, a0, a1), (d2, q, a0, a1)])
    ust = [b for b in girdi_genel.metraj(y, c, kur)["dis_bosluklar"] if b.get("ust_pencere")]
    assert len(ust) == 2 and sum(b["en"] * b["boy"] for b in ust) == pytest.approx(2 * q["duvar_alan_m2"], abs=1e-3)
