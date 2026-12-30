"""D-289 (BK-169): iki uçlu kırma çatıda kısa kenardaki 251 cm'lik pencere panosunun ortasında kısa makas; yalnız iki Romanya evinde
(`cati.genis_pencere_makasi: "ortada"`).

Dayanak: Lokman kartı 30 Aralık 2026 10:02:03 UTC "Evet, yalnız bu iki evde" (onaylı eskiz `testler/motor/veri/D289_beklenen.json › kaynak`).
Makasın yeri onaylı iki evden: 77 m² 2+1 ev (montaj paftası AP-27) ve 46 m² ofis (D-260).
"""
import copy
import json
from pathlib import Path

import pytest

from motor import cati_prefabrik as CP
from motor import geometry as G
from motor import ifc_uret as I
from motor import prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
VERI = KOK / "testler" / "motor" / "veri"
H = json.loads((VERI / "D289_beklenen.json").read_text(encoding="utf-8"))
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "kisa_makas_genis_pencere.json").read_text(encoding="utf-8"))
EVLER = sorted(H["evler"])
ANAHTAR = "genis_pencere_makasi"


def _oku(yol) -> dict:
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def _kisa(ie: dict) -> dict:
    return PL._iki_uclu_kirma_catilari(G.kur(copy.deepcopy(ie)), ie)[0][0]["kirma_makas"]


def _anahtarsiz(ie: dict) -> dict:
    ie = copy.deepcopy(ie)
    ie["cati"].pop(ANAHTAR)
    return ie


@pytest.mark.parametrize("ad", EVLER)
def test_makas_yerleri_onayli_eskizdeki_gibi(ad):
    ie, h = _oku(VERI / ad), H["evler"][ad]
    km = _kisa(ie)
    assert km["ana_x_cm"] == h["ana_x_cm"]
    assert {u["uc"]: u["kisa_y_cm"] for u in km["uclar"]} == h["kisa_y_cm"]
    assert {u["uc"]: u["pencere_ortasi_cm"] for u in km["uclar"] if u.get("pencere_ortasi_cm")} == h["pencere_ortasi_cm"]
    assert {k: km[k] for k in ("ana", "kisa", "capraz")} == h["makas"]


@pytest.mark.parametrize("ad", EVLER)
def test_makas_180lik_pencerenin_tam_ortasinda(ad):
    ie, h = _oku(VERI / ad), H["evler"][ad]
    (yer,), = h["pencere_ortasi_cm"].values()
    ps = [p for d in G.kur(copy.deepcopy(ie)).duvarlar if d.tur == "dis" for p in d.panolar if p.acilim is not None and p.acilim.olcu == "180x180"
          and abs((p.a0 + p.a1) / 2 + (p.acilim.kayma or 0) - yer) < 1e-6]
    assert ps and all(abs(p.a1 - p.a0 - KURAL["deger"]["pencere_panosu_pano"] * G.MOD) < 1e-6 for p in ps)


@pytest.mark.parametrize("ad", EVLER)
def test_liste_yazilir_ve_makas_satirlari(ad):
    """Liste iki evde de yazılır; makas satırlarının toplamı makas planı kadar, yeni makasın yeri satırın formülünde (K16)."""
    ie, h = _oku(VERI / ad), H["evler"][ad]
    satir = [r for r in PL.liste(PL.model_motor(ie))["satirlar"] if r["grup"] == "1005" and r["kalem"].startswith("Makas (")]
    for tur, n in h["makas"].items():
        bas = {"ana": "Makas (ana", "kisa": "Makas (kısa", "capraz": "Makas (çapraz"}[tur]
        assert sum(r["adet"] for r in satir if r["kalem"].startswith(bas)) == n
    formul = " ".join(str(v) for r in satir for v in r.values())
    assert "251'lik pencere panosunun ortasında" in formul and "D-289" in formul


@pytest.mark.parametrize("ad", EVLER)
def test_3b_makaslar_listeyle_ayni(ad):
    """3B modelin makasları listenin planından; yeni makas uç duvarın saçağından ilk ana makasa."""
    ie, h = _oku(VERI / ad), H["evler"][ad]
    r = I._kirma_girdisi(G.kur(copy.deepcopy(ie)), ie)
    assert {t: sum(1 for m in r["makaslar"] if m["rol"] == t) for t in ("ana", "kisa", "capraz")} == h["makas"]
    (yer,), = h["pencere_ortasi_cm"].values()
    assert [m for m in r["makaslar"] if m["rol"] == "kisa" and yer in (m["alt"][0][0], m["alt"][0][1])]


@pytest.mark.parametrize("ad", EVLER)
def test_anahtarsiz_bugunku_gibi(ad):
    """Anahtar yazılmazsa liste eskisi gibi yazılmaz; kat planı ve çatı iki hâlde aynı."""
    ie = _oku(VERI / ad)
    eski = _anahtarsiz(ie)
    with pytest.raises(PL.ListeYazilmaz, match=H["evler"][ad]["anahtarsiz_hata"]):
        _kisa(eski)
    p, q = G.kur(copy.deepcopy(ie)), G.kur(copy.deepcopy(eski))
    iz = lambda pl: [(d.tur, d.yon, d.c, d.h, [(o.a0, o.a1, o.acilim and o.acilim.olcu) for o in d.panolar]) for d in pl.duvarlar]  # noqa: E731
    assert iz(p) == iz(q)
    assert json.dumps(CP.cati(p, ie), default=str, sort_keys=True) == json.dumps(CP.cati(q, eski), default=str, sort_keys=True)


@pytest.mark.parametrize("yol", sorted(H["onayli_ornekler"]))
def test_onayli_ornekte_makas_pencerenin_ortasinda(yol):
    """D-246: kuralın yeri onaylı evden. 77 m² evin (paftadan) ve 46 m² ofisin kısa makası aynı genişlikteki panonun ortasında."""
    h, ie = H["onayli_ornekler"][yol], _oku(KOK / yol)
    plan = G.kur(copy.deepcopy(ie))
    d = next(d for d in plan.duvarlar if d.tur == "dis" for p in d.panolar
             if p.acilim is not None and p.acilim.olcu == h["olcu"] and [round(p.a0, 2), round(p.a1, 2)] == h["pano_cm"])
    assert (h["pano_cm"][0] + h["pano_cm"][1]) / 2 == h["makas_cm"]
    assert h["pano_cm"][1] - h["pano_cm"][0] == KURAL["deger"]["pencere_panosu_pano"] * G.MOD
    if (ie["cati"].get("parapet")):
        yerler = {v for u in _kisa(ie)["uclar"] for v in u["kisa_y_cm"]}
    else:
        i = 0 if d.yon == "x" else 1
        yerler = {round(m["alt"][0][i], 2) for m in I._kirma_girdisi(plan, ie)["makaslar"] if m["rol"] == "kisa"}
    assert h["makas_cm"] in yerler


def test_baska_genislikteki_panoya_makas_eklenmez(monkeypatch):
    """Eskiz yalnız 251'lik pano için onaylı; kural başka genişliğe yayılmaz, liste yazılmaz (K21)."""
    ie = _oku(VERI / EVLER[0])
    monkeypatch.setitem(CP.GENIS_PENCERE_MAKASI, "pencere_panosu_pano", 3)
    with pytest.raises(PL.ListeYazilmaz, match="1,5 panodan geniş"):
        _kisa(ie)


@pytest.mark.parametrize("cati, ileti", [
    ({ANAHTAR: "kenarda"}, "yalnız \"ortada\" olur"),
    ({ANAHTAR: True}, "yalnız \"ortada\" olur"),
    ({"tip": "besik"}, "yalnız iki uçlu kırma"),
    ({"kalkan_ucu": "sol"}, "kalkan_ucu ile birlikte olmaz"),
    ({"yontem": "kenar"}, "yontem ile birlikte olmaz"),
    ({"parapet": {"yukseklik_cm": 82}}, "parapet ile birlikte olmaz"),
])
def test_yanlis_anahtar_hatadir(cati, ileti):
    ie = _oku(VERI / EVLER[0])
    ie["cati"].update(cati)
    with pytest.raises(G.IsEmriHatasi, match=ileti):
        G.kur(ie)


def test_anahtar_yalniz_iki_evde():
    """Lokman "yalnız bu iki evde" dedi: depoda anahtarı yazan her İş Emri kural satırındaki iki evden biridir."""
    izinli = tuple(f"PM-{k.replace('-', '')}-" for k in KURAL["anahtari_yazabilen_evler"])
    bulunan = []
    for kok in ("is_emri", "beyin/veri", "testler", "araclar", "modeller", "ref_katalog", "ref_yan", "ref_prefabrik"):
        for y in (KOK / kok).rglob("*.json"):
            m = y.read_text(encoding="utf-8", errors="ignore")
            if f'"{ANAHTAR}"' not in m:
                continue
            ie = json.loads(m)
            bulunan.append(y.name)
            assert str(ie.get("is_emri_no", "")).startswith(izinli), f"{y}: D-289 yalnız {', '.join(KURAL['anahtari_yazabilen_evler'])}"
    assert set(EVLER) <= set(bulunan)
