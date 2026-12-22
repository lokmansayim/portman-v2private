"""D-270 (BK-160; Lokman 22 Aralık 2026 12:09:07 UTC, kart "Verandalı çatının makas, aşık ve alın sacını da tek çatı sayalım mı?": "Evet, tek çatı
say"): verandanın üstüne uzayan beşik çatının bütün satırları tek çatıdan sayılır. Hakem: onaylı 97 m² 2+1 evin tek beşikli kaydı (PA-55-B,
D-180) ve aynı evin gerçek yükleme listesi (disk arşivi HD-217). Kural satırı `kurallar/prefabrik/ana_cati_devami.json`."""
import copy
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar import havuz_denetimi as HD  # noqa: E402
from motor import ifc_uret  # noqa: E402
from motor import prefabrik_liste as PL  # noqa: E402
from motor import veranda as VR  # noqa: E402

EV67, EV77, EV97 = "is_emri/adaylar/PA51.json", "testler/motor/veri/D269_77m2.json", "is_emri/adaylar/PA55.json"
MAKAS, YAVRU = "Makas", "Yavru makas"                # makas satırı: baş + orta + verandanın yavru makası
# satır: (67 m² önce, sonra), (77 m² önce, sonra), (97 m² önce, sonra), 97 m² gerçek liste. Lokman'ın gördüğü tablo.
TABLO = {
    MAKAS: ((10, 9), (10, 9), (13, 12), 12),
    "Aşık": ((42, 41), (44, 43), (59, 57), 56),
    "Alın sacı": ((11, 8), (12, 8), (11, 8), 6),
    "Baş makas omegası": ((10, 7), (10, 7), (10, 7), 7),
    "Baş makas Z'si": ((12, 8), (12, 8), (12, 8), 6),
    "Baş makas betopanı": ((9, 6), (9, 6), (9, 6), 4),
    "100'lük duvar omegası": ((0, 3), (1, 4), (0, 3), 3),
    "Dere kapağı": ((6, 4), (6, 4), (6, 4), 4),
    "Metal dere inişi aparatı": ((6, 6), (6, 6), (8, 6), 6),
    "70 mm PVC dere iniş borusu": ((12, 12), (12, 12), (16, 12), 12),
    "Açık dirsek": ((12, 12), (12, 12), (16, 12), 12),
    "Kapalı dirsek": ((6, 6), (6, 6), (8, 6), 6),
    "PVC iniş kelepçesi": ((12, 12), (12, 12), (16, 12), 12),
}
KAPLAMA = {"Trapez sac · ana çatı", "Trapez sac · veranda çatısı", "Trapez sac mahyası", "Trapez vida 5,5 × 60 (trapez sac)"}     # D-269
GERCEK_FARK = {"Aşık": 1, "Alın sacı": 2, "Baş makas Z'si": 2, "Baş makas betopanı": 2}     # bizde fazla; tek beşikli kayıtta da aynı


def _liste(yol):
    return PL.is_emrinden(json.loads((KOK / yol).read_text(encoding="utf-8")))["satirlar"]


def _adet(satirlar, ad):
    return sum(s["adet"] for s in satirlar if s["kalem"].startswith((MAKAS, YAVRU) if ad == MAKAS else ad))


@pytest.mark.parametrize("i, yol", list(enumerate((EV67, EV77, EV97))))
def test_once_ve_sonra(i, yol, monkeypatch):
    sonra = _liste(yol)
    monkeypatch.setattr(VR, "ana_catinin_devami", lambda *_a: False)
    once = _liste(yol)
    assert {ad: (_adet(once, ad), _adet(sonra, ad)) for ad in TABLO} == {ad: t[i] for ad, t in TABLO.items()}
    # tabloda olmayan satırlar: yalnız kaplama (D-269) değişir
    ad = lambda s: (s["kalem"], s["olcu"], s["adet"])   # noqa: E731
    degisen = {k for k, *_ in {ad(s) for s in once} ^ {ad(s) for s in sonra}}
    assert all(k.startswith((*TABLO, YAVRU)) or k in KAPLAMA for k in degisen), degisen
    assert not any(s["kalem"].startswith(YAVRU) for s in sonra)


def test_hakem_tek_besikli_kayit():
    """Onaylı 97 m² evin verandalı kaydı ve tek beşikli kaydı aynı listeyi yazar. İki fark çatının değil: veranda kirişinin bölünmesi ve
    kaplama vidası (D-269 okuma 3: yazılan 30 sac → 700; tek beşikli kayıt 29 → 600; gerçek liste 750)."""
    haric = ("Kutu profil (kiriş)", "Trapez vida 5,5 × 60")
    a, b = ([(s["grup"], s["kalem"], s["olcu"], s["adet"]) for s in _liste(f"is_emri/adaylar/{k}.json") if not s["kalem"].startswith(haric)] for k in ("PA55", "PA55B"))
    assert sorted(a) == sorted(b)


def test_hakem_gercek_liste():
    s = _liste(EV97)
    assert {ad: _adet(s, ad) - t[3] for ad, t in TABLO.items() if _adet(s, ad) != t[3]} == GERCEK_FARK


def test_dar_veranda_ayri_cati_kalir():
    """Veranda gövdeden dar: çatısı ana çatının devamı değil, çatı listesi iki parça."""
    ie = json.loads((KOK / EV77).read_text(encoding="utf-8"))
    ie["verandalar"][0]["bas_cm"] = 125.5
    N = PL.model_motor(copy.deepcopy(ie))
    assert [c["ad"] for c in N["cati"]][0] == "ana çatı" and len(N["cati"]) == 2 and "devam" not in N["cati"][0]


def test_kose_boslugu_duvari_bir_kez():
    """Köşe boşluğundan taşan tam enli veranda (PA-69'dan türetildi): boşluğun duvarları bir kez sayılır, boşluğun ağzında duvar yoktur."""
    ie = json.loads((KOK / "is_emri/adaylar/PA69.json").read_text(encoding="utf-8"))
    assert not PL.model_motor(copy.deepcopy(ie))["cati"][0].get("devam")
    ie["verandalar"][0].update(bas_cm=0, cati={"tip": "besik", "egim_yuzde": 32.9, "sacak_cm": 30})
    N = PL.model_motor(copy.deepcopy(ie))
    assert N["cati"][0]["devam"] == ["veranda çatısı"]
    assert round(N["ic_kalan_dis_duvar_m"], 2) == 8.36                # 11,55 değil: ağız 3,19 m


@pytest.mark.parametrize("yol, yer", [
    (EV67, [-235.0, -115.0, 5.0, 120.04, 235.08, 350.12, 465.17, 580.21, 695.25]),
    (EV77, [-232.0, -113.5, 5.0, 132.17, 259.33, 386.5, 513.67, 640.83, 768.0]),
    (EV97, [-345.0, -228.33, -111.67, 5.0, 130.5, 256.0, 381.5, 507.0, 632.5, 758.0, 883.5, 1009.0])])
def test_3d_makaslari_listeyle_ayni(yol, yer, tmp_path, monkeypatch):
    """3D modelin makas sayısı listeninki (D-28 madde 1); evin makasları yerinde, veranda makasları önünde. Baş makas iki uçta, kalkan dolgusu
    evle veranda arasındaki duvarda yok."""
    import ifcopenshell
    import ifcopenshell.util.element as ue
    ie = json.loads((KOK / yol).read_text(encoding="utf-8"))
    o = ifc_uret.uret(copy.deepcopy(ie), tmp_path / "ev.ifc")
    c = o["cati"]
    konum = c.get("makas_x_cm") or c["makas_y_cm"]
    assert o["sema_hatasi"] == 0 and konum == yer and c["makas"] == len(yer) == _adet(_liste(yol), MAKAS)
    assert all(b - a < 125.5 + 5 for a, b in zip(yer, yer[1:]))
    f = ifcopenshell.open(str(tmp_path / "ev.ifc"))
    kalem = [ue.get_psets(e)["PortatifEv_Kapsam"]["BOMKalem"] for e in f.by_type("IfcElementAssembly") if e.Name.startswith("MAKAS_")]
    assert kalem.count("Çatı makası (baş)") == 2 and "(baş)" in kalem[0] and "(baş)" in kalem[-1]
    assert sorted(e.Name for e in f.by_type("IfcPlate") if "ALIN" in e.Name) == ["ALIN_ARKA" if "makas_y_cm" in c else "ALIN_SAG", "VERANDA_ALIN_1"]
    monkeypatch.setattr(VR, "ana_catinin_devami", lambda *_a: False)       # evin kendi makasları: önceki 3D'nin yerleri
    e = ifc_uret.uret(copy.deepcopy(ie), tmp_path / "once.ifc")["cati"]
    assert (e.get("makas_x_cm") or e["makas_y_cm"]) == [x for x in yer if x > 0]


@pytest.mark.parametrize("yol", [EV67, EV77, EV97])
def test_havuz_kapisi(yol):
    """D-112: bu çatıyı taşıyan ev havuz kapısından geçer; 3D ile liste arasında makas farkı (HD-08) ve eksik parça (HD-09) yok."""
    r = HD.denetle_prefabrik(json.loads((KOK / yol).read_text(encoding="utf-8")))
    dur, uyari = HD.kayit_kapisi(r)
    assert dur == [] and not [u for u in uyari if u.startswith("HD-09")]
    assert r["makas_3d"] == r["makas"]


def test_3d_sayi_tutmazsa_esit_aralik():
    """Evin ve verandanın aralıkları listeden fazla makas verirse tek çatının boyunda eşit aralık, uyarıyla (K16)."""
    u = object.__new__(ifc_uret.IfcUretici)
    u.G, uyari = {"cati_devami": [130.0, 130.0]}, []
    yer = u._devam_makaslari([5.0, 130.5, 256.0], 261.0, 10.0, uyari)     # 3 + 2 + 2 = 7; liste ⌈(521 − 20) ÷ 125,5⌉ + 1 = 5
    assert yer == [-125.0, 2.75, 130.5, 258.25, 386.0] and "eşit aralıklı 5 makas" in uyari[0]
    u.G = {}
    assert u._devam_makaslari([5.0, 256.0], 261.0, 10.0, uyari) == [5.0, 256.0] and len(uyari) == 1


def test_bas_makas_dis_kirisin_ekseninde():
    """Dış duvar 16 cm olsa da verandanın baş makası 10 cm'lik dış kirişin eksenindedir; öteki uçta baş makas uç duvarın ekseninde."""
    u = object.__new__(ifc_uret.IfcUretici)
    u.G, uyari = {"cati_devami": [225.0, 0.0]}, []
    yer = u._devam_makaslari([8.0, 133.5, 259.0], 267.0, 16.0, uyari)
    assert yer == [-220.0, -106.0, 8.0, 133.5, 259.0] and uyari == []


@pytest.mark.parametrize("yol, orta", [(EV67, 7), (EV97, 10)])
def test_kart_modelinde_kalkan_parcalari(yol, orta, tmp_path):
    """Kart modelinde (3B) makas, baş makas betopanı, alın sacı, Z ve C kapama tek beşikli kayıttaki gibi: ev ile veranda arasındaki duvarda
    kalkan parçası yok, yavru makas yok; izolasyon şeritleri 1. aralıktan başlar."""
    import ifcopenshell
    import ifcopenshell.util.element as ue
    from motor import kart_model as KM
    ie = json.loads((KOK / yol).read_text(encoding="utf-8"))
    ifc_uret.uret(copy.deepcopy(ie), tmp_path / "ev.ifc")
    say = KM.kart_modeli(tmp_path / "ev.ifc", tmp_path / "kart.ifc", ie["cati"]["tip"], is_emri=ie, plan=ifc_uret.hazirla(ie), elektrik=True, kenar=True)
    adet = {k["kod"]: k["adet"] for k in say["kartlar"]}
    assert {k: adet[k] for k in ("MA-01", "MA-02", "MA-03", "BT-01", "CK-03", "CK-04", "CK-05")} == {
        "MA-01": 2, "MA-02": orta, "MA-03": 0, "BT-01": 6, "CK-03": 4, "CK-04": 4, "CK-05": 4}
    assert adet["BT-01"] == _adet(_liste(yol), "Baş makas betopanı")
    f = ifcopenshell.open(str(tmp_path / "kart.ifc"))
    def bilgi(e, ad):
        return next((s[ad] for s in ue.get_psets(e).values() if ad in s), None)
    son = f"MAKAS_{orta + 2:02d}"
    assert {bilgi(e, "Makas") for e in f.by_type("IfcElement") if (e.Name or "").startswith(("BETOPAN_", "BAS_MAKAS_Z_", "ALIN_SACI_"))} == {son}
    assert min(bilgi(e, "Aralik") for e in f.by_type("IfcElement") if (e.Name or "").startswith("IZOLASYON_")) == 1


@pytest.mark.parametrize("makaslar", [[-155.0, -34.29, 86.43, 207.14, 327.86, 448.57, 569.29, 690.0], [-155.0, -75.0, 5.0, 130.5, 256.0, 381.5, 507.0, 690.0]])
def test_izolasyon_evin_tamamini_orter(makaslar):
    """Verandanın makasları evin duvarına denk gelmese de (eşit aralık yedeği) şeritler evin iç yüzünden iç yüzüne kesintisiz, verandada yok."""
    from types import SimpleNamespace

    from motor.yerlesim import tavan_katmani
    g = {"makaslar": [{"konum": k} for k in makaslar], "W": 600.0, "H": 700.0, "duvar_h": 250.0, "cati": {"makas_ekseni": "x"},
         "duvarlar": [SimpleNamespace(tur="dis", h=5.0)]}
    serit = tavan_katmani.izolasyon(g, {"kalinlik": 10.0})
    y = [(q["geo"]["kutu"][1], q["geo"]["kutu"][4]) for q in serit]
    assert y[0][0] == 10.0 and y[-1][1] == 690.0 and all(a[1] == b[0] for a, b in zip(y, y[1:]))
    assert [q["bilgi"]["Aralik"] for q in serit] == list(range(1, len(serit) + 1))
