"""D-289 (BK-169): iki uçlu kırma çatıda kısa kenardaki 251 cm'lik pencere panosunun ortasında kısa makas; yalnız iki Romanya evinde
(`cati.genis_pencere_makasi: "ortada"`).

Dayanak: Lokman kartı 30 Aralık 2026 10:02:03 UTC "Evet, yalnız bu iki evde" (onaylı eskiz `testler/motor/veri/D289_beklenen.json › kaynak`).
Makasın yeri onaylı iki evden: 77 m² 2+1 ev (montaj paftası AP-27) ve 46 m² ofis (D-260).
"""
import copy
import json
from pathlib import Path

import ifcopenshell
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
def test_3b_makaslar_listenin_yerinde(ad):
    """3B modelin her makasının iki ucu listenin planındadır: ana makas gövdeyi mahyaya dik geçer, kısa makas kendi uç duvarından o uçtaki
    ilk ana makasa, çapraz makas köşeden ilk ana makasa. Yeni makas onaylı pencerenin duvarında."""
    ie, h = _oku(VERI / ad), H["evler"][ad]
    plan = G.kur(copy.deepcopy(ie))
    r = I._kirma_girdisi(plan, ie)
    assert r["uyari"] == []
    k = G.govde_kutusu(plan)
    i = 1 if "ön" in h["kisa_y_cm"] else 0                     # mahyanın ekseni: 134 m² x, 100 m² y
    (m0, m1), (n0, n1) = (k[i], k[i + 2]), (k[1 - i], k[3 - i])
    P = (lambda m, n: (n, m)) if i else (lambda m, n: (m, n))
    ax = h["ana_x_cm"]
    bek = [("ana", P(x, n0), P(x, n1)) for x in ax]
    for (kenar, ilk), y in zip(((m0, ax[0]), (m1, ax[-1])), h["kisa_y_cm"].values()):
        bek += [("kisa", P(kenar, v), P(ilk, v)) for v in y]
        bek += [("capraz", P(kenar, n0), P(ilk, y[0])), ("capraz", P(kenar, n1), P(ilk, y[-1]))]
    yuv = lambda p: tuple(round(float(v), 2) for v in p)  # noqa: E731
    cikan = [(m["rol"], yuv(m["alt"][0]), yuv(m["alt"][1])) for m in r["makaslar"]]
    assert sorted(cikan) == sorted((t, yuv(a), yuv(b)) for t, a, b in bek)
    assert ("kisa", *map(tuple, h["yeni_makas_3b_cm"])) in cikan


def test_100m2_3b_dosyasinda_21_makas(tmp_path):
    """100 m² evin IFC'si (mahya y boyunca): listedeki 21 makas, uyarı yok."""
    yol = tmp_path / "ev.ifc"
    oz = I.uret(_oku(VERI / "D289_TK28_100m2_is_emri.json"), yol)
    assert oz["cati"]["makas"] == 21 and "uyari" not in oz["cati"]
    f = ifcopenshell.open(str(yol))
    assert len([a for a in f.by_type("IfcElementAssembly") if a.PredefinedType == "TRUSS"]) == 21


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


def test_genis_kapiya_makas_eklenmez():
    """Panodan geniş kapı kapsam dışı: eskiz yalnız pencere için onaylı."""
    ie = _oku(VERI / EVLER[0])
    plan = G.kur(copy.deepcopy(ie))
    for d in plan.duvarlar:
        for p in d.panolar:
            if p.acilim is not None and p.acilim.olcu == "180x180":
                p.acilim.tur = "dis_kapi"
    with pytest.raises(PL.ListeYazilmaz, match="1,5 panodan geniş"):
        PL._iki_uclu_kirma_catilari(plan, ie)


@pytest.mark.parametrize("ad", EVLER)
def test_anahtar_etkisiz_kalmaz(ad):
    """180/180 çıkarılıp anahtar bırakılırsa liste durur; sessizce yok sayılmaz (K21)."""
    ie = _oku(VERI / ad)
    for a in ie["acikliklar"]:
        if a["olcu"] == "180x180":
            a["olcu"] = "120x180"
    with pytest.raises(PL.ListeYazilmaz, match="251 cm'lik pencere panosu yok"):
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
