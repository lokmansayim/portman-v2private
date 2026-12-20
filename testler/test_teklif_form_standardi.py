"""BK-144 (D-251) · Teklif formunun 04 bölümü yalnız standart satırları basar; çatı tek satırdır.

Hakem Lokman'ın verdiği gerçek formlardır (Drive "Portman Arşiv" › 01 Hedef örnekler › Teklif örnekleri › Verilen teklifler). 20 Ağustos
2026, 87 m²: "Çatı Şekli: Beşik Çatı, CUMBA - Nem Bariyeri + 11mm OSB + Trapez (paslanmaya karşı yüksek dirençli, üzeri polyester boyalı
galvanizli çelik sac) - Antrasit Gri", "Dereler, Saçaklar: Renkli Metal - ANTRASİT GRİ". 29 Haziran 2026, 91 m²: "Çatı Şekli: Cumbalı
Beşik Çatı - Trapez (…) - ANTRASİT", "Pencereler: … Çift Isıcam. - ANTRASİT". İki formda da 04'te standart satırların dışında satır yok.

Lokman, 17 Aralık 2026 (UTC): 23:03:20 "her zaman bizim daha önce verdiğimiz Standart teklif Formlarına bir bak kıyaslama yap bunun kodu
var mı"; 23:03:47 "Çatı Kaplaması diye bir satırımız yok Çatı Şekli kısmında bu kısımı dolduruyoruz"; 23:05:53 "Çatı Kaplaması satırı
hiç olmayacak"; 23:15:40 "Beşik + Cumba + Kubbe - ... ve Trapez sacın özellikleri olacak teklif formunda vardı"; 23:20:48 "Kaplama
Rengide yazmayacak"; 23:23:12 "bunu kodla çözemezsen seninle bu şekilde çalışamam".

Kural `kurallar/teklif/form.json › ozellik_yeri`, kod `araclar/teklif_pdf.py › standart_satirlara_topla`. Test depodaki her İş Emri'nde
koşar (D-183 madde 4): yeni bir özellik adı kural satırı olmadan forma giremez."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from araclar import teklif_pdf as TP  # noqa: E402

FORM = TP.form_oku()
STANDART = [a for a, _ in FORM["teknik"]]
TRAPEZ = "(paslanmaya karşı yüksek dirençli, üzeri polyester boyalı galvanizli çelik sac)"


def _is_emirleri() -> list[Path]:
    yollar = [*sorted((KOK / "is_emri").rglob("*.json")), *sorted((KOK / "testler" / "teklif_formu").rglob("is_emri.json")),
              *sorted((KOK / "testler" / "kor" / "projeler").rglob("is_emri.json")), *sorted((KOK / "testler" / "teklif").glob("*.json")),
              *sorted((KOK / "araclar" / "paket" / "girdi").glob("*.json"))]
    sonuc = []
    for y in yollar:
        try:
            d = json.loads(y.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(d, dict) and isinstance(d.get("yapi"), dict) and isinstance(d.get("ozellikler"), dict):
            sonuc.append(y)
    return sonuc


IS_EMIRLERI = _is_emirleri()


def _satirlar(ie: dict, ozellikler: dict | None = None, ek: dict | None = None) -> tuple[dict, dict]:
    teknik, kapsam = TP.teknik_ve_kapsam(FORM, ie, ozellikler)
    teknik, kapsam, kalin = TP.teknik_ekleri(teknik, kapsam, TP.standart_disi(FORM, ie, teknik), ek)
    teknik, kalin = TP.standart_satirlara_topla(FORM, teknik, kalin)
    return dict(teknik), kalin


def _oku(yol: str) -> dict:
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def test_standart_15_satir():
    """Standart, Lokman'ın boş formundaki 15 satırdır; kural tablosunun her hedefi bu satırlardan biridir."""
    assert STANDART == ["Kat Yüksekliği", "Yapı Çeliği", "Dış Cephe Panelleri", "İç Cephe Panelleri", "Çatı Şekli",
                        "Çatı Tavan Arası İzolasyonu", "Dış Kapı", "İç Kapı", "Pencereler", "Elektrik Tesisatı ve Donanımları", "Su Tesisatı",
                        "Boya", "Vitrifiye ve Armatür Grubu", "Dereler, Saçaklar", "Tavan"]
    for ad, k in FORM["ozellik_yeri"]["satirlar"].items():
        assert k["bicim"] in ("kaplama", "ek", "deger", "yazilmaz"), ad
        assert k["bicim"] == "yazilmaz" or k["satir"] in STANDART, ad
        assert ad not in STANDART, ad


def test_depoda_is_emri_var():
    assert len(IS_EMIRLERI) > 30


@pytest.mark.parametrize("yol", IS_EMIRLERI, ids=lambda y: str(y.relative_to(KOK)))
def test_her_evde_yalniz_standart_satir(yol):
    """Depodaki her İş Emri'nde 04 yalnız standart satırları basar; "Çatı Kaplaması" ve "Çatı Kaplama Rengi" satırı yok; standart
    satırların sırası formdaki sıradır."""
    d, _ = _satirlar(json.loads(yol.read_text(encoding="utf-8")))
    assert [a for a in d if a not in STANDART] == []
    assert list(d) == [a for a in STANDART if a in d]


def test_63_m2_cati_tek_satir():
    """63 m² ev (Lokman 23:15:40): şekil + kaplama + trapez sacın açıklaması + renk tek satırda; saçak rengi "Dereler, Saçaklar"da."""
    d, _ = _satirlar(_oku("testler/teklif_formu/TK11_r02/is_emri.json"))
    assert d["Çatı Şekli"] == f"Beşik + Cumba + Kubbe - OSB + Nem Bariyeri + Trapez Saç {TRAPEZ} - Antrasit"
    assert d["Dereler, Saçaklar"] == "Renkli Metal - Antrasit"
    assert len(d) == 15


def test_45_m2_cati_tek_satir_kalin():
    """Huma Çelik 45 m² (Lokman 23:15:49 "doğru"): trapez dışı kaplama kalın kalır, açıklama parantezi yok."""
    d, kalin = _satirlar(_oku("is_emri/TK09_r04.json"))
    assert d["Çatı Şekli"] == "Beşik + Cumba - Tek Kat Panel - Antrasit Gri"
    assert kalin["Çatı Şekli"] == ["Tek Kat Panel"]
    assert d["Dereler, Saçaklar"] == "Renkli Metal - Antrasit Gri"
    # D-234: alıcıya ait kalemler ("Pencere detayı", "Boya grubu", "Vitrifiye grubu") 04'te satır olarak yazmaz, yalnız 05'te
    assert "Pencereler" not in d and "Boya" not in d and "Vitrifiye ve Armatür Grubu" not in d and len(d) == 12


def test_ozelliksiz_ev_standart_yazi():
    """Özellik yazmayan İş Emri: formun standart yazısı aynen ("Beşik Çatı - Trapez (…)")."""
    ie = dict(_oku("is_emri/TK09_r04.json"), ozellikler={}, alici_ait={})
    d, kalin = _satirlar(ie)
    assert d["Çatı Şekli"] == dict(FORM["teknik"])["Çatı Şekli"] and "Çatı Şekli" not in kalin


def test_sekil_yazmayan_evde_kaplama_standart_yazinin_yerine():
    """"Çatı Şekli" yazmayan beşik evde kaplama formun "Trapez"inin yerine geçer (TK-21'in dersi: tek kat panelde "Trapez" kalmaz)."""
    ie = dict(_oku("is_emri/TK09_r04.json"), ozellikler={"Çatı Kaplaması": "Tek Kat Panel", "Çatı Kaplama Rengi": "Antrasit Gri"},
              alici_ait={}, cati={"tip": "besik"})
    d, _ = _satirlar(ie)
    assert d["Çatı Şekli"] == "Beşik Çatı - Tek Kat Panel - Antrasit Gri"


def test_sekil_kaplamayi_yaziyorsa_yinelenmez():
    ie = dict(_oku("is_emri/TK09_r04.json"), alici_ait={}, cati={"tip": "besik"},
              ozellikler={"Çatı Şekli": "Beşik Çatı - Tek Kat Panel (Antrasit Gri)", "Çatı Kaplaması": "Tek Kat Panel", "Çatı Kaplama Rengi": "Antrasit Gri"})
    d, _ = _satirlar(ie)
    assert d["Çatı Şekli"] == "Beşik Çatı - Tek Kat Panel (Antrasit Gri)"


def test_girdinin_eki_cati_sekline_tasinir():
    """Bayi formu girdisinin `kalin` ve `ek_yazi` ekleri "Çatı Kaplaması" adını yazabilir; yazı ve kalın kısım "Çatı Şekli"ne geçer."""
    ie = dict(_oku("is_emri/TK09_r04.json"), alici_ait={}, ozellikler={"Çatı Şekli": "Çapraz Cumba", "Çatı Kaplaması": "Sandviç Panel"})
    d, kalin = _satirlar(ie, ek={"ek_yazi": {"Çatı Kaplaması": "Antrasit Gri"}})
    assert d["Çatı Şekli"] == "Çapraz Cumba - Sandviç Panel - Antrasit Gri"
    assert set(kalin["Çatı Şekli"]) == {"Sandviç Panel", "Antrasit Gri"}


def test_yeri_olmayan_ozellik_formu_durdurur():
    """Kural tablosunda yeri olmayan özellik formu durdurur; ek satır sessizce basılmaz."""
    ie = dict(_oku("is_emri/TK09_r04.json"), ozellikler={"Baca Kaplaması": "Taş"})
    with pytest.raises(ValueError, match="standart dışı satır"):
        _satirlar(ie)


@pytest.mark.parametrize("yol", IS_EMIRLERI, ids=lambda y: str(y.relative_to(KOK)))
def test_kapsam_disi_04te_yazilmaz(yol):
    """D-234 (Lokman, 11 Aralık 2026 14:43:56 UTC: "PAKET İÇERİĞİ VE TEKNİK ÖZELLİKLER başlığı altındaki Alıcıya ait yazan satırlarıda
    kardırman gerekiyor yoksa mükerrer işlem yaparız"; 20 Aralık 2026 06:17:06 UTC: "KAPSAM DIŞI İŞLERE KALEMLERİ EKLEDİSYSEK kafa
    karışıklığı olmasın PAKET İÇERİĞİ VE TEKNİK ÖZELLİKLER başlığından bu satırları çıkar"). Depodaki her İş Emri'nde: alıcıya ait kalem
    05'te yazar, 04'te ne satır adı ne yazı olarak yazar; 04'te değeri "Alıcıya ait" olan satır yok; her kalem 05'te bir kez."""
    ie = json.loads(yol.read_text(encoding="utf-8"))
    teknik, kapsam, cikan = TP.teknik_kapsam_cikan(FORM, ie)
    teknik, _ = TP.standart_satirlara_topla(FORM, teknik, {})
    TP.kapsam_disi_denetle(teknik, cikan)
    d = dict(teknik)
    assert not [a for a, v in d.items() if TP.kucuk(v).startswith(TP.ALICIYA_AIT)]
    assert not set(map(TP.kucuk, d)) & set(map(TP.kucuk, cikan))
    assert len(set(map(TP.kucuk, cikan))) == len(cikan)
    for k in (ie.get("alici_ait") or {}).get("kalemler") or []:      # her kalem 05'te: satırın adıyla, yazıldığı gibi ya da sabit maddede
        hedef = TP.alici_satiri(FORM, k)
        assert (TP.kucuk(hedef or k) in map(TP.kucuk, cikan) or TP.kucuk(k) in map(TP.kucuk, cikan)
                or any(TP.kucuk(k).startswith(TP.kucuk(c)) or TP.kucuk(c).startswith(TP.kucuk(k)) for c in cikan)
                or TP.kucuk(k) in TP.kucuk(" ".join(kapsam))), k


def test_kapsam_disi_ofis_tek_yerde():
    """46 m² ofisin (TK-22) r09 girdisi: Lokman 20 Aralık 2026 06:17:06 UTC bu formda 04 ile 05'te aynı kalemleri gördü. Kod aynı girdiyle
    04'ten 4 satırı çıkarır (Pencereler, Su Tesisatı, Boya, Vitrifiye ve Armatür Grubu), Çatı Şekli yalnız şekli yazar, Tavan'daki not
    düşer; 05'te 8 kalem bir kez, standart satırın adıyla ya da yazıldığı gibi. Kalem adları 04 adlarıyla yazılsa da sonuç aynı."""
    oz = {"Panel Türü": "Pres Panel", "Çatı Şekli": "Kırma + Parapet (çatı kaplaması alıcıya ait)", "Dış Kapı": "Çelik Standart",
          "Pencereler": "Alıcıya ait", "Elektrik Tesisatı ve Donanımları": "Yalnız kablo, sigorta kutusu ve sigorta; diğerleri alıcıya ait",
          "Boya": "Alıcıya ait (dış ve iç cephe)", "Vitrifiye ve Armatür Grubu": "Alıcıya ait (su tesisatı dahil)",
          "Tavan": "Ters Tavan (tavan alçıpanı alıcıya ait)", "İç Cephe Kaplaması": "Alçıpan"}
    k09 = ["Pencere detayı", "Çatı kaplaması", "Boya grubu", "Vitrifiye grubu", "Su tesisatı", "Mastik", "Tavan alçıpanı", "İç cephe alçıpanı"]
    k10 = ["Pencereler", "Çatı kaplaması", "Boya", "Vitrifiye ve Armatür Grubu", "Su Tesisatı", "Mastik", "Tavan alçıpanı", "İç cephe alçıpanı"]
    sonuc = []
    for kalemler in (k09, k10):
        ie = dict(_oku("is_emri/TK09_r04.json"), ozellikler=oz, alici_ait={"kalemler": kalemler}, cati={"tip": "kirma"})
        teknik, kapsam, cikan = TP.teknik_kapsam_cikan(FORM, ie)
        teknik, _ = TP.standart_satirlara_topla(FORM, teknik, {})
        TP.kapsam_disi_denetle(teknik, cikan)
        sonuc.append((teknik, cikan))
    assert sonuc[0] == sonuc[1]
    d, cikan = dict(sonuc[0][0]), sonuc[0][1]
    assert [a for a in STANDART if a not in d] == ["Pencereler", "Su Tesisatı", "Boya", "Vitrifiye ve Armatür Grubu"]
    assert d["Çatı Şekli"] == "Kırma + Parapet" and d["Tavan"] == "Ters Tavan"
    assert d["Elektrik Tesisatı ve Donanımları"] == "Yalnız kablo, sigorta kutusu ve sigorta; diğerleri alıcıya ait"   # kısmi satır 04'te (D-234)
    assert cikan == ["Pencereler", "Çatı kaplaması", "Boya", "Vitrifiye ve Armatür Grubu", "Su Tesisatı", "Mastik", "Tavan alçıpanı",
                     "İç cephe alçıpanı"]


def test_kapsam_disi_iki_yerde_form_durur():
    """Kalem 04'te de yazıyorsa form basılmaz: mastik alıcıya ait ama Boya satırı mastiği yazıyor; "Alıcıya ait" satırını kapatan kalem
    yok."""
    ie = dict(_oku("is_emri/TK09_r04.json"), alici_ait={"kalemler": ["Mastik"]}, ozellikler={})
    teknik, _, cikan = TP.teknik_kapsam_cikan(FORM, ie)
    teknik, _ = TP.standart_satirlara_topla(FORM, teknik, {})
    with pytest.raises(ValueError, match="04'te de yazıyor"):
        TP.kapsam_disi_denetle(teknik, cikan)
    ie = dict(_oku("is_emri/TK09_r04.json"), alici_ait={"kalemler": ["Boya"]}, ozellikler={"Dış Kapı": "Alıcıya ait"})
    with pytest.raises(ValueError, match="kapatan alıcıya ait kalem yok"):
        TP.teknik_kapsam_cikan(FORM, ie)
    assert TP.alici_satiri(FORM, "Tavan alçıpanı") is None and TP.alici_satiri(FORM, "İç cephe alçıpanı") is None
    assert TP.alici_satiri(FORM, "trapez saç ve mahya") == "Çatı Şekli"
