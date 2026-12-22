"""D-260 liste (BK-152; Lokman, 19 Aralık 2026 UTC): kart 18:00:33 "Onaylıyorum, böyle girsin" (46 m² ofisin çatı satırları tablosu).
Öncesi: kart 16:50:12 "Çelik karkas + iki yüz kaplama"; kart 16:51:26 "Özel büküm sac dere"; 17:01:21 makas tarifi ("125,5 cm
aralıklarla … baş makasları koymayacaksın"); 17:48:13 dere iki parça; 17:49:38 "5 cm bindirsek yeter"; kart 17:58:33 "Dört köşeden, 4
iniş". Dere kesiti tablodan sonra değişti: 18:11:30 (1. parça 100 cm, 2. parça 50 cm, sac 100 × 200), 18:13:51 "burayı 15 yap", 18:14:00
"burayı 43 olsun", 18:14:51 "süpersin aynen bu" (eskiz r04): 17 + 17 adet × 200 cm.

Parapetli kırma çatının yükleme listesi: makas planı (ana tam, ana kesik, kısa, çapraz), makas arası tavan panelleri, üçgen çatı
panelleri, parapet çerçeveleri, iki parçalı özel büküm dere ve dört iniş. Metal dere, dere kelepçesi, dere kapağı ve alın sacı satırı
yazılmaz. Sayılar kural satırından (`kurallar/prefabrik/parapet.json › liste`). Hedef onaylı tablodur
(`testler/motor/veri/D260_parapet_liste_beklenen.json`). Parapet kaplaması Boardex (kart 20:55:11 UTC); 20 Aralık 2026 06:05–06:07 UTC
sözleriyle tek satır "Parapet Boardex Kaplama", Tavan başlığında, yalnız dış yüz ve 40 cm çıkmanın altı.
Parapet anahtarı olmayan kırma evin listesi aynen kalır.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from motor import prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "parapet.json").read_text(encoding="utf-8"))
GIRDI = KOK / "testler" / "motor" / "veri" / "D260_parapet_ofis.json"
BEKLENEN = json.loads((KOK / "testler" / "motor" / "veri" / "D260_parapet_liste_beklenen.json").read_text(encoding="utf-8"))


def _liste(ie: dict) -> list[dict]:
    return PL.is_emrinden(copy.deepcopy(ie))["satirlar"]


@pytest.fixture(scope="module")
def satirlar() -> list[dict]:
    return _liste(json.loads(GIRDI.read_text(encoding="utf-8")))


def test_kural_satiri():
    L = KURAL["liste"]
    assert KURAL["kural"] == "D-260" and "18:00:33" in " ".join(L["soz"]) and "Onaylıyorum, böyle girsin" in " ".join(L["soz"])
    assert (KOK / L["test"]).is_file() and (KOK / L["hedef"]).is_file()
    d = L["deger"]
    assert (d["inis"], d["dere_parca_boyu_cm"], d["dere_bindirme_cm"], d["makas_kalinligi_cm"], d["capraz_pay_cm"]) == (4, 200.0, 5.0, 8.0, 7.5)


def test_onayli_tabloyla_ayni(satirlar):
    cikan = [[r["kalem"], r["olcu"], r["adet"]] for r in satirlar
             if str(r["grup"]) == "1011" or (str(r["grup"]) == "1005" and "Aşık" not in r["kalem"])]
    assert cikan == BEKLENEN["satirlar"]


def test_tablonun_sayilari(satirlar):
    """Onaylı tablonun toplamları: 16 makas, 17 tavan paneli, 4 üçgen çatı paneli, 6 parapet çerçevesi, 17 + 17 dere parçası, 4 iniş."""
    top = lambda on: sum(r["adet"] for r in satirlar if r["kalem"].startswith(on) and r["adet"] is not None)   # noqa: E731
    assert (top("Makas ("), top("Tavan paneli"), top("Çatı paneli (üçgen"), top("Parapet çerçevesi")) == (16, 17, 4, 6)
    assert (top("Özel büküm dere · 1. parça"), top("Özel büküm dere · 2. parça"), top("Metal dere inişi aparatı")) == (17, 17, 4)


def test_parapet_boardex_tek_satir(satirlar):
    """Lokman 20 Aralık 2026 06:05:46 UTC "parapet kaplamayı Tek satırda 'Parapet Boardex Kaplama' satırı aç sadece altını ve dışa
    bakan yüzünü hesapla iç kaplanmayacak"; 06:07:21 UTC "'Parapet Boardex Kaplama' TAVAN başlığına ekle". Saçak sacı yok
    (kart 19 Aralık 21:30:15 UTC "Düşsün, saçak altı Boardex"). Dış yüz 31,41 × 0,81 + çıkmanın altı 0,40 × 29,81 = 37,37 m² → 15 levha."""
    cikan = [r for r in satirlar if "Boardex" in r["kalem"] or "OUTWEAR" in r["kalem"] or r["kalem"].startswith("Parapet kaplaması")]
    assert [[r["kalem"], r["olcu"], r["adet"]] for r in cikan] == BEKLENEN["ek_satirlar"]
    r = cikan[0]
    assert str(r["grup"]) == "1004"
    assert "31,41 m × 0,81 m" in r["formul"] and "29,81 m" in r["formul"] and "37,37 m²" in r["formul"]
    soz = " ".join(KURAL["liste"]["soz"])
    assert "06:05:46" in soz and "06:07:21" in soz and "Düşsün, saçak altı Boardex" in soz


def test_asma_dizme_tavan_yok(satirlar):
    """Lokman kart 19 Aralık 2026 21:40:47 UTC "Düşsün, tavan panelin altı": tavan alçıpanı tavan panelinin altına vidalanır."""
    adlar = {r["kalem"] for r in satirlar}
    assert not any("asma dizme tavan" in a for a in adlar)
    assert {"Tavan beyaz alçıpan", "Tavan yeşil alçıpan"} <= adlar
    assert "Düşsün, tavan panelin altı" in " ".join(KURAL["liste"]["soz"])


def test_dusen_satirlar(satirlar):
    adlar = {r["kalem"] for r in satirlar}
    assert not adlar & set(BEKLENEN["yok"])


def test_dere_kesiti_yalniz_onayli_yukseklikte():
    """Onaylı kesit 82 cm parapet yüzü içindir; başka yükseklikte dere satırı adet yazmaz ("Kural yok")."""
    ie = json.loads(GIRDI.read_text(encoding="utf-8"))
    ie["cati"]["parapet"]["yukseklik_cm"] = 60
    dere = [r for r in _liste(ie) if r["kalem"].startswith("Özel büküm dere")]
    assert len(dere) == 2 and all(r["adet"] is None and r["dayanak"] == "Kural yok" for r in dere)


@pytest.mark.parametrize("ev", ["PA08", "PA02"])
def test_parapetsiz_kirma_aynen(ev):
    """Parapet anahtarı olmayan kırma evde parapet, tavan paneli ve özel büküm dere satırı yok; metal dere satırı durur."""
    adlar = [r["kalem"] for r in _liste(json.loads((KOK / "is_emri" / "adaylar" / f"{ev}.json").read_text(encoding="utf-8")))]
    assert "Metal dere" in adlar and not [a for a in adlar if a.startswith(("Parapet", "Tavan paneli", "Özel büküm dere"))]
