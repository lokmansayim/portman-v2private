"""D-260 (BK-152; Lokman, 19 Aralık 2026 UTC): 09:05:11 "onaylıyorum" (kesit eskizi r08), 09:05:24 "ama çatıyı zarf çatı yap yani kır",
09:05:36 "çünkü 4 taraftan 40 cm çıkma yapacağız", 09:07:02 "evet doğru" (kırma eskizi r09); 16:52:07 "çizim doğru" (Motor çizimi);
kart 16:52:27 "Dıştan toplam 90 cm olsun" (8 cm tavan paneli kenarı + parapet, kaplamalarıyla).

Parapetli kırma çatı (`cati.tip: kirma` + `cati.parapet: {yukseklik_cm}`): ön onay çiziminin dört görünüşünde tavan panelinin kenarı
(8 cm) ve parapet çizilir; ikisi cephenin iki ucundan 40 cm taşar. Çatıdan yalnız parapetin üstünde kalan parça görünür. Sayılar kural
satırından (`kurallar/prefabrik/parapet.json`). Hedef `testler/motor/veri/D260_parapet_beklenen.json` onaylı eskizin (r09) ölçüleriyle
donduruldu. Girdi 46 m² ofisin İş Emri'dir; bu evin kat planı taslaktır, hedef yalnız parapeti ve çatı çizgilerini tutar. Anahtarı
yazmayan İş Emri'nin çizimi aynen kalır (M-02). Yükleme listesi bu testte değil (liste kuralları Lokman'ın cevabını bekliyor).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import ezdxf
import pytest

from motor import cati_prefabrik as CP, dxf_out

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "parapet.json").read_text(encoding="utf-8"))
D = KURAL["deger"]
GIRDI = KOK / "testler" / "motor" / "veri" / "D260_parapet_ofis.json"
BEKLENEN = KOK / "testler" / "motor" / "veri" / "D260_parapet_beklenen.json"


def _ie() -> dict:
    return json.loads(GIRDI.read_text(encoding="utf-8"))


def _ciz(ie: dict, klasor: Path):
    r = dxf_out.uret(copy.deepcopy(ie), klasor, ad_govde="cizim")
    assert r["validation_passed"], r
    return ezdxf.readfile(klasor / "cizim.dxf")


def _kutu(e) -> tuple:
    xs, ys = [p[0] for p in e.get_points()], [p[1] for p in e.get_points()]
    return min(xs), min(ys), max(xs), max(ys)


def _ozet(doc, hy: float) -> dict:
    """Her görünüşte (soldan sağa: ön, arka, sol, sağ) parapetin ve tavan paneli kenarının kutusu, duvarın sol alt köşesine göre (cm)."""
    msp = doc.modelspace()
    duvar = sorted(k for k in (_kutu(e) for e in msp if e.dxf.layer == "ON_GORUNUS" and e.dxftype() == "LWPOLYLINE" and e.closed)
                   if abs((k[3] - k[1]) - hy) < 1e-6 and k[2] - k[0] > 400)
    par = [_kutu(e) for e in msp if e.dxf.layer == "ON_PARAPET"]
    cati = [(p[0], p[1]) for e in msp if e.dxf.layer == "ON_CATI" and e.dxftype() == "LWPOLYLINE" for p in e.get_points()]
    out = []
    for x0, y0, x1, _y1 in duvar:
        kutular = sorted([round(k[0] - x0, 2), round(k[1] - y0, 2), round(k[2] - x0, 2), round(k[3] - y0, 2)] for k in par
                         if x0 - 100 < k[0] < x0)
        z = [round(y - y0, 2) for x, y in cati if x0 - 100 < x < x1 + 100]
        out.append({"duvar_eni": round(x1 - x0, 2), "kutular": kutular, "cati_en_alt": min(z), "cati_tepe": max(z)})
    return {"gorunusler": out, "topuk_cizgisi": sum(1 for e in msp if e.dxf.layer == "ON_TOPUK")}


@pytest.fixture(scope="module")
def cizim(tmp_path_factory):
    return _ciz(_ie(), tmp_path_factory.mktemp("d260"))


def test_kural_satiri_tutarli():
    """Lokman'ın el çizimindeki zincir: 10 cm makas ucu + 22 cm dere boşluğu + 8 cm parapet = 40 cm; topuk 28 = 8 cm panel + 20."""
    assert D["makas_ucu_cm"] + D["dere_boslugu_cm"] + D["kalinlik_cm"] == D["cikma_cm"] == 40
    assert (D["topuk_cm"], D["tavan_paneli_cm"], D["kalinlik_cm"], D["egim_yuzde"]) == (28, 8, 8, 33)
    assert CP.PARAPET == D
    assert (KOK / "KARARLAR" / f"{KURAL['kural']}.md").is_file() and (KOK / KURAL["test"]).is_file()


def test_parapet_olculeri_is_emrinden():
    p = CP.parapet(_ie())
    assert p == {"cikma": 40.0, "kalinlik": 8.0, "tavan_paneli": 8.0, "alt": 8.0, "yukseklik": 82.0, "ust": 90.0}
    ie = _ie(); del ie["cati"]["parapet"]
    assert CP.parapet(ie) is None


def test_hedefle_ayni(cizim):
    """Onaylı eskizin (r09) ölçüleri: parapet dıştan dışa 968,5 ve 602; tavan paneli 0–8, mahya 117,43. Parapet 8–90: dıştan toplam
    90 cm (Lokman, kart 19 Aralık 2026 16:52:27 UTC "Dıştan toplam 90 cm olsun"). Fark 0."""
    assert _ozet(cizim, 280.0) == json.loads(BEKLENEN.read_text(encoding="utf-8"))


def test_gorunuste_parapet_catinin_onunde(cizim):
    oz = _ozet(cizim, 280.0)
    assert len(oz["gorunusler"]) == 4 and oz["topuk_cizgisi"] == 0
    p = CP.parapet(_ie())
    for g in oz["gorunusler"]:
        panel, parapet = g["kutular"]
        assert panel == [-D["cikma_cm"], 280.0, g["duvar_eni"] + D["cikma_cm"], 280.0 + p["alt"]]
        assert parapet == [-D["cikma_cm"], 280.0 + p["alt"], g["duvar_eni"] + D["cikma_cm"], 280.0 + p["ust"]]
        assert g["cati_en_alt"] >= 280.0 + p["ust"] - 0.01          # parapetin ardındaki çatı çizilmez
    assert "ON_PARAPET" in cizim.layers


def test_parapet_mahyayi_asarsa_cati_gorunmez(tmp_path):
    ie = _ie(); ie["cati"]["parapet"]["yukseklik_cm"] = 119
    doc = _ciz(ie, tmp_path)
    kutu = [_kutu(e) for e in doc.modelspace() if e.dxf.layer == "ON_PARAPET"]
    ust = max(k[3] for k in kutu)
    assert not [e for e in doc.modelspace() if e.dxf.layer == "ON_CATI" and e.dxftype() == "LWPOLYLINE"
                and min(p[1] for p in e.get_points()) > ust - 200 and max(p[1] for p in e.get_points()) > ust]


def test_anahtarsiz_cizimde_parapet_yok(tmp_path):
    ie = _ie(); del ie["cati"]["parapet"]
    doc = _ciz(ie, tmp_path)
    assert "ON_PARAPET" not in doc.layers
    assert sum(1 for e in doc.modelspace() if e.dxf.layer == "ON_TOPUK") > 0


@pytest.mark.parametrize("degisiklik", [{"tip": "besik"}, {"sacak_cm": 30}, {"topuk_cm": 10}, {"kalkan_ucu": "sol"}, {"egim_yuzde": 10},
                                         {"parapet": {"yukseklik_cm": 0}}, {"parapet": {"yukseklik_cm": 81, "cikma_cm": 30}}])
def test_kural_disi_parapet_cizilmez(degisiklik):
    """Onaylı eskizin dışında kalan yazım hata verir; Motor ölçü uydurmaz."""
    ie = _ie(); ie["cati"].update(degisiklik)
    with pytest.raises(CP.PrefabrikCatiHatasi):
        CP.parapet(ie)


@pytest.mark.parametrize("alan, deger", [("kubbeler", [{"cephe": "on", "mahal": "OFİS", "bas_cm": 100}]), ("dikmeler", [{"x": 0, "y": 0}]),
                                         ("verandalar", [{"cephe": "on"}]), ("girintiler", [[0, 0, 100, 100]])])
def test_acik_mahal_ve_kubbeyle_parapet_cizilmez(alan, deger):
    ie = _ie(); ie[alan] = deger
    with pytest.raises(CP.PrefabrikCatiHatasi):
        CP.parapet(ie)


def test_parapetli_evde_liste_ve_model_parapetsiz_uretilmez(tmp_path):
    """Geometri hakemi (19 Aralık 2026): parapeti bilmeyen çıktı parapetsiz çatı kurmaz; liste yazılmaz, 3D model ve kart hata verir."""
    from motor import geometry as G, ifc_uret, prefabrik_liste as PL
    ie = _ie()
    with pytest.raises(CP.PrefabrikCatiHatasi):
        CP.cati(G.kur(copy.deepcopy(ie)), ie)
    assert CP.cati(G.kur(copy.deepcopy(ie)), ie, parapetli=True)["tip"] == "kirma"
    with pytest.raises((PL.ListeYazilmaz, G.IsEmriHatasi)):
        PL.is_emrinden(copy.deepcopy(ie))
    with pytest.raises(G.IsEmriHatasi):
        ifc_uret.uret(copy.deepcopy(ie), tmp_path / "ev.ifc")


def test_olcu_yazisi_distan_toplam(cizim):
    """Görünüşte parapetin ölçüsü duvar üstünden parapet üstüne: 90 (Lokman, kart 16:52:27 UTC)."""
    olcu = sorted(round(e.get_measurement(), 2) for e in cizim.modelspace() if e.dxftype() == "DIMENSION" and e.dxf.layer == "ON_OLCU")
    assert olcu.count(90.0) == 2 and 81.0 not in olcu and 82.0 not in olcu
