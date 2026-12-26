"""BK-130 (D-228): montaj paftası mühendisin düzeninde; 63 m² evin 5 sayfası montaj rehberinden ve onaylı kat planından.

Lokman 8 Aralık 2026 10:20:31 UTC kart "Onaylıyorum, kayda al" (soru: "63 m2 montaj paftasının 5 sayfası bu düzende kayda girsin mi?").
D-230: 1. sayfa müşteri onay paftası antetli kağıtta, elektrik sayfası aynı düzende (Lokman 11:49:51 UTC "Evet bu doğru", 11:50:41 UTC
"sadece ilk sayfada olsun gerek yok diğerlerinde başlık olsun açıklama gerekirse yazarsın 1. sayfa bu olsun").

Hakem:
- Neyle: `testler/muhendis_paftasi/TK11_r02/hedef.json` (her sayfanın özeti, çerçevesi ve DXF içerik izi).
- Hangi ölçüyle: komutun 5 sayfası hedefle aynıdır; DXF yeniden açılır ve denetimden hatasız geçer; montaj planı 41 pano (M-23);
  önceki onaylı sayfalar (Eren Aykut montaj planı, D-225) aynı kalır. Eşik: fark 0.
"""
from __future__ import annotations

import json
from pathlib import Path

import ezdxf
import pytest

from araclar.paket.rehber import iz

KOK = Path(__file__).resolve().parents[1]
GIRDI = KOK / "araclar/paket/girdi/TK11_r02_rehber.json"
HEDEF = KOK / "testler/muhendis_paftasi/TK11_r02/hedef.json"

pytest.importorskip("ifcopenshell")
pytestmark = pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")


@pytest.fixture(scope="module")
def cikti(tmp_path_factory):
    from motor import geometry as G
    from araclar.paket import uret as PU
    from araclar import muhendis_paftasi as MP
    t = tmp_path_factory.mktemp("bk130_mp")
    try:
        assert PU.main(["TK-11", str(t / "Modeller"), "--is-emri", str(GIRDI), "--tavan", "ters", "--glb",
                        "--gecici", str(t / "gecici")]) == 0
    finally:
        G.lento_ayarla({})
    ifc = t / "Modeller" / "prefabrik" / "TK-11" / "TK-11_rehber_modeli.ifc"
    ie = json.loads(GIRDI.read_text(encoding="utf-8"))
    return t / "pafta", MP.uret(ie, ifc, t / "pafta", ad="TK11_r02", gorsel_yaz=False)


def test_kayit():
    h = json.loads(HEDEF.read_text(encoding="utf-8"))
    assert "10:20:31" in h["kaynak"]["onay"] and "D-228" in h["kaynak"]["onay"]
    assert "11:50:41" in h["kaynak"]["onay_d230"] and "D-230" in h["kaynak"]["onay_d230"]
    assert set(h["sayfalar"]) == {"musteri_onay", "montaj_plani", "elektrik", "tavan_omega", "makas_ve_dere", "asik", "cati_kaplamasi"}


def test_hedefle_ayni(cikti):
    _, o = cikti
    h = json.loads(HEDEF.read_text(encoding="utf-8"))["sayfalar"]
    assert set(o) == set(h)
    for s, oz in o.items():
        for k, v in h[s].items():
            assert json.loads(json.dumps(oz[k])) == v, (s, k)


def test_dxf_acilir_ve_denetlenir(cikti):
    klasor, o = cikti
    for oz in o.values():
        assert not ezdxf.readfile(klasor / oz["dxf"]).audit().has_errors, oz["dxf"]


def test_mihenk_sayilari(cikti):
    _, o = cikti
    assert o["montaj_plani"]["duvar_panosu"] == 41                                    # M-23
    assert (o["asik"]["parca"], o["asik"]["toplam_m"]) == (54, 163.27)
    assert o["cati_kaplamasi"]["levha"] == {"L 4770": 14, "L 2430": 2, "L 1690": 5, "kesim parçası": 8}
    assert o["elektrik"]["duvar_farki_cm"] <= 0.5                                     # kubbeli evde de kart sayfası Motor'a oturur
    assert dict((k, v) for k, _, v in o["elektrik"]["lejant"])["EL-01"] == "6"
    assert o["musteri_onay"]["ozellik"]["Bina Yüksekliği"] == "2500 mm" and o["musteri_onay"]["ozellik"]["Çatı Şekli"] == "Beşik"


def test_ilk_sayfa_antetli_kagitta(cikti):
    """D-230: 1. sayfa müşteri onay paftası, antetli kağıtta (bina özellikleri 15 satır, özel istekler, antet); ötekilerde yalnız başlık."""
    from araclar import muhendis_paftasi as MP
    klasor, o = cikti
    assert MP.SAYFALAR[0] == "musteri_onay"
    yazi = [e.dxf.text for e in ezdxf.readfile(klasor / o["musteri_onay"]["dxf"]).modelspace().query("TEXT")]
    for t in ("BİNA ÖZELLİKLERİ", "ÖZEL İSTEKLER;", "MÜŞTERİ ONAY PAFTASI", "PROJE KODU", "Köşe ve Söveler"):
        assert t in yazi, t
    for s in MP.SAYFALAR[1:]:
        yazi = [e.dxf.text for e in ezdxf.readfile(klasor / o[s]["dxf"]).modelspace().query("TEXT")]
        assert "BİNA ÖZELLİKLERİ" not in yazi and MP.BASLIK[s] in yazi, s


def test_onceki_onayli_sayfa_ayni(tmp_path):
    """Yeni düzen Eren Aykut'un onaylı montaj planı sayfasını (D-225) değiştirmez."""
    from araclar import montaj_paftasi as M
    ie = json.loads((KOK / "araclar/paket/girdi/TK18_r15.json").read_text(encoding="utf-8"))
    h = json.loads((KOK / "testler/montaj_paftasi/TK18_r15/hedef.json").read_text(encoding="utf-8"))
    assert M.uret(ie, tmp_path, gorsel_yaz=False)["iz"] == h["iz"]
