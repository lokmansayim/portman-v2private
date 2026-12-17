"""BK-143 (D-250) · Teklif formunun 04 bölümü yalnız standart satırları basar; çatı tek satırdır.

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
    assert "Alıcıya ait" not in d["Pencereler"] and "Alıcıya ait" not in d["Boya"]   # "Alıcıya ait" değeri satıra eklenmez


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
