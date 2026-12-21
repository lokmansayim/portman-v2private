"""D-264 (BK-155; Lokman 19 Aralık 2026 18:00:29 UTC, kart "Tablodaki gibi düşsün"): İş Emri çatı kaplamasını alıcıya ait yazarsa trapez sac
trapez sac mahyası, mahya bandı ve trapez vida 5,5 × 60 satırları adet 0 (vida ve bant: Lokman 21:20:07 UTC, kart "Vida ve mahya bandı
düşsün"); ters mahya ve metal tahta gider (gerçek örnek Nehir Prefabrik 82 m²). Tavan alçıpanını yazarsa tavan beyaz ve yeşil alçıpan adet 0, alçıpan vidası kalan levhalardan. Kalemsiz İş Emri'nin listesi aynı.
Kural satırı `kurallar/prefabrik/alici_ait_liste.json`. Kural parçayı taşıyan her evde koşar (D-183 madde 4): 63 m² mihenk evi, Huma Çelik 45 m²
evi (M-20), 82 m² çapraz cumbalı ev ve parapetli kırma çatılı 46 m² ofis (D-260)."""
import copy
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from motor import prefabrik_liste as PL  # noqa: E402

KURAL = json.loads((KOK / "kurallar/prefabrik/alici_ait_liste.json").read_text(encoding="utf-8"))
D = KURAL["deger"]
EVLER = ["is_emri/TK09_r04.json", "testler/teklif_formu/TK11_r02/is_emri.json", "testler/kor/projeler/AP22/is_emri.json",
         "testler/motor/veri/D260_parapet_ofis.json"]   # 46 m² ofis: parapetli kırma çatı (D-260), kırma mahyası da "Trapez sac mahyası"


def _liste(yol, kalemler):
    d = json.loads((KOK / yol).read_text(encoding="utf-8"))
    d["alici_ait"] = {"kalemler": list(kalemler), "kaynak": "test"}
    return PL.is_emrinden(copy.deepcopy(d))


@pytest.fixture(scope="module", params=EVLER)
def ev(request):
    return request.param, _liste(request.param, [])


def _fark(once, sonra):
    assert [(x["grup"], x["kalem"], x["olcu"]) for x in sonra["satirlar"]] == [(x["grup"], x["kalem"], x["olcu"]) for x in once["satirlar"]]
    return {a["kalem"] for a, b in zip(once["satirlar"], sonra["satirlar"]) if (a["adet"], a["formul"]) != (b["adet"], b["formul"])}


def test_kural_satiri():
    assert KURAL["kural"] == "D-264" and KURAL["durum"] == "onaylı" and "Tablodaki gibi düşsün" in KURAL["soz"][0]
    assert (KOK / KURAL["test"]).name == Path(__file__).name
    assert PL.ALICI_AIT_LISTE == D


@pytest.mark.parametrize("kalem", ["Çatı kaplaması", "ÇATI KAPLAMASI VE RENGİ", "trapez saç ve mahya"])
def test_cati_kaplamasi_alici(ev, kalem):
    yol, once = ev
    if not any(x["kalem"].startswith("Trapez sac") for x in once["satirlar"]):   # trapez sac çatılı olmayan ev (Huma Çelik 45 m²): kural yok
        with pytest.raises(PL.ListeYazilmaz, match="D-264"):
            _liste(yol, [kalem])
        return
    sonra = _liste(yol, [kalem])
    fark = _fark(once, sonra)
    sac = [x for x in sonra["satirlar"] if x["grup"] == "1006" and x["kalem"].startswith("Trapez sac")]
    assert len(sac) >= 2 and any(x["kalem"] == "Trapez sac mahyası" for x in sac)
    bag = [x for x in sonra["satirlar"] if x["kalem"] in D["cati_kaplamasi"]["sifirlanan_baglanti"]]   # sacın vidası ve mahya bandı (Lokman 21:20:07)
    assert {x["kalem"] for x in bag} == set(D["cati_kaplamasi"]["sifirlanan_baglanti"])
    if "kaplama" not in PL._kucuk(kalem):                       # "trapez saç ve mahya": yalnız sac ve mahya; vida ve bant gider (Nehir Prefabrik 82 m²)
        assert all(x["adet"] > 0 for x in bag)
        bag = []
    sifir = sac + bag
    assert all(x["adet"] == 0 and x["formul"] == "alıcıya ait" and x["dayanak"] == "İş Emri" for x in sifir)
    assert fark == {x["kalem"] for x in sifir}                  # yalnız trapez sac, mahyası, vidası ve mahya bandı değişir
    ad = {x["kalem"]: x["adet"] for x in sonra["satirlar"]}
    for g in D["cati_kaplamasi"]["giden_satirlar"]:
        if g in ad:
            assert ad[g] > 0, g                                  # gider
    assert ad["8'lik trapez uç"] > 0


def test_tavan_alcipani_alici(ev):
    yol, once = ev
    sonra = _liste(yol, ["Tavan alçıpanı"])
    fark = _fark(once, sonra)
    ad = {x["kalem"]: x for x in sonra["satirlar"]}
    for k in D["tavan_alcipani"]["sifirlanan_satirlar"]:
        assert ad[k]["adet"] == 0 and ad[k]["formul"] == "alıcıya ait" and ad[k]["dayanak"] == "İş Emri"
    assert fark <= {"Tavan beyaz alçıpan", "Tavan yeşil alçıpan", "Alçıpan vidası"} and "Tavan beyaz alçıpan" in fark
    once_ad = {x["kalem"]: x["adet"] for x in once["satirlar"]}
    for k, s in ad.items():                                      # tavan omegası ve asma tavan profilleri gider
        if "tavan" in k.lower() and "alçıpan" not in k:
            assert s["adet"] == once_ad[k], k
    duvar = sum(x["adet"] or 0 for x in sonra["satirlar"] if x["kalem"].startswith("Duvar alçıpanı"))
    bx = sum(x["adet"] or 0 for x in sonra["satirlar"] if "Boardex" in x["kalem"])
    if duvar and not bx:                                         # vida yalnız kalan levhalardan: levha × 40, 250'ye yukarı
        assert ad["Alçıpan vidası"]["adet"] == -(-duvar * 40 // 250) * 250


@pytest.mark.parametrize("kalemler", [["boya", "vitrifiye", "Pencere detayı", "Su tesisatı"], ["Çatı arası izocam"], ["Duvar alçıpanı"], ["mastik"]])
def test_baska_kalem_degistirmez(ev, kalemler):
    """Kuralın tanımadığı kalem çatı kaplamasını ve tavan alçıpanını değiştirmez."""
    yol, once = ev
    sonra = _liste(yol, kalemler)
    ad, once_ad = ({x["kalem"]: (x["adet"], x["formul"]) for x in L["satirlar"]} for L in (sonra, once))
    for k in once_ad:
        if k.startswith(("Trapez sac", "Tavan beyaz", "Tavan yeşil", "Mahya bandı")):
            assert ad[k] == once_ad[k], k


def test_ofis_tablosu():
    """Lokman'ın onayladığı tablo: tavan alçıpanı düşünce alçıpan vidası yalnız duvar levhalarından; ikisi birlikte de yazılır."""
    yol = EVLER[1]
    once, sonra = _liste(yol, []), _liste(yol, ["Çatı kaplaması", "Tavan alçıpanı"])
    assert _fark(once, sonra) >= {"Trapez sac mahyası", "Tavan beyaz alçıpan"}


def test_trapez_disi_kaplamada_liste_yazilmaz():
    d = json.loads((KOK / "testler/teklif/TK01_is_emri_r05.json").read_text(encoding="utf-8"))   # tek kat panelli ev
    d["alici_ait"] = {"kalemler": ["Çatı kaplaması"], "kaynak": "test"}
    with pytest.raises(PL.ListeYazilmaz, match="D-264"):
        PL.is_emrinden(d)


def test_alici_kalemi():
    assert PL.alici_kalemi(["çatı kaplaması ve rengi"], "cati_kaplamasi") and PL.alici_kalemi(["trapez saç ve mahya"], "cati_kaplamasi")
    assert not PL.alici_kalemi(["çatı arası izocam", "boya", "trapez vida"], "cati_kaplamasi")
    assert PL.alici_kalemi(["tavan alçıpanı"], "tavan_alcipani") and not PL.alici_kalemi(["duvar alçıpanı", "tavan boyası"], "tavan_alcipani")
