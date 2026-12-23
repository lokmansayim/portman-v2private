"""BK-163 (D-273): yeni evde makas pano ekine oturur, yükleme listesi dübelli & kulaklı ve dübelli H'yi iki satır yazar.

Hakem (D-183; Lokman kartı 23 Aralık 2026 06:09:40 UTC "Evet, yeni evler için yazın"):
- Neyle: 24 gerçek yükleme listesinin dış H satırları (`veri/D273_h_sayilari.json`).
- Hangi ölçüyle: kulaklı H satırı en az 19 evde tam; tutan ev bozulmaz; anahtarı yazmayan evin listesi ve 63 m² ev aynı.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import ifcopenshell
import pytest

from araclar import crm_fiyat, fiyatla
from motor import geometry as G
from motor import ifc_uret, kart_model, makas_yeri
from motor import prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
VERI = json.loads((KOK / "testler" / "motor" / "veri" / "D273_h_sayilari.json").read_text(encoding="utf-8"))
GERCEK = {k: tuple(v) for k, v in VERI["gercek"].items()}

# 23 Aralık 2026 ölçümü: kulaklı H satırı bu 19 evde gerçek listeyle aynı; biri düşerse kural bozulmuştur. Yalnız tutan satırlar yazılı:
# K = kulaklı, K3 = 3'lü kulaklı, D = dübelli, D3 = 3'lü dübelli.
TUTAN = {"AP01": "K D D3", "AP02": "K K3 D D3", "AP03": "K K3 D D3", "AP04": "K K3 D D3", "AP05": "K K3 D3", "AP06": "K K3 D D3",
         "AP09": "K K3 D3", "AP11": "K K3 D D3", "AP13": "K K3 D D3", "AP15": "K K3 D3", "AP16": "K K3 D3", "AP17": "K K3 D D3",
         "AP18": "K D", "AP22": "K K3 D D3", "AP24": "K K3 D D3", "AP25": "K K3 D D3", "AP26": "K K3 D D3", "AP27": "K K3 D D3",
         "PK02": "K K3 D3"}
SATIR = ("K", "K3", "D", "D3")


def _ev(kod: str) -> dict:
    return json.loads((KOK / "testler" / "kor" / "projeler" / kod / "is_emri.json").read_text(encoding="utf-8"))


def _anahtarli(ie: dict) -> dict:
    ie = copy.deepcopy(ie)
    ie["cati"]["makas_yeri"] = "pano_eki"
    return ie


def _h(L: dict) -> tuple[int, ...]:
    """(kulaklı, 3'lü kulaklı, dübelli, 3'lü dübelli) adedi, liste satırlarından."""
    say = dict.fromkeys(SATIR, 0)
    for s in L["satirlar"]:
        m = re.fullmatch(r"(3'lü )?H 100 .*?dübelli( & kulaklı)? \(dış .*\)", s["kalem"])
        if m:
            say[("K" if m.group(2) else "D") + ("3" if m.group(1) else "")] += s["adet"]
    return tuple(say[k] for k in SATIR)


@pytest.mark.parametrize("kod", sorted(GERCEK))
def test_gercek_liste(kod):
    """Hakem: her evin iki tür H'si iki satırda; tutan satırlar gerçek listedeki sayıda. Tek satırlı listenin aday sayısı gerçek listeyi
    tutuyorsa yeni kural da tutar. Toplam H sayısı ve öteki satırlar tek satırlı listedeki gibi (AP-17'nin makası dışında: 8 → 9, gerçek
    listede 9)."""
    ie = _ev(kod)
    once, sonra = PL.is_emrinden(copy.deepcopy(ie)), PL.is_emrinden(_anahtarli(ie))
    h = _h(sonra)
    for ad, bizim, gercek in zip(SATIR, h, GERCEK[kod]):
        if ad in TUTAN.get(kod, "").split():
            assert bizim == gercek, (kod, ad)
    dis_h = lambda s: re.match(r"(3'lü )?H 100 .*\(dış (pano eki|duvar T'si)\)", s["kalem"])      # noqa: E731
    assert sum(s["adet"] for s in once["satirlar"] if dis_h(s)) == sum(h)
    aday = next(int(re.match(r"kulaklı (\d+)", s["aday"]).group(1)) for s in once["satirlar"] if dis_h(s) and s["kalem"].startswith("H 100"))
    assert aday != GERCEK[kod][0] or h[0] == GERCEK[kod][0]                   # tutan ev bozulmaz
    oteki = lambda L: [(s["grup"], s["kalem"], s["olcu"], s["adet"]) for s in L["satirlar"] if not dis_h(s)]   # noqa: E731
    fark = [(a, b) for a, b in zip(oteki(once), oteki(sonra)) if a != b]
    assert len(oteki(once)) == len(oteki(sonra))
    if kod == "AP17":
        assert [(a[1], a[3], b[3]) for a, b in fark] == [("Makas (orta) · ana çatı", 6, 7)]
    else:
        assert fark == []


def test_hakem_en_az_19_ev():
    """Onaylanan ölçü: kulaklı H satırı 24 evin en az 19'unda tam."""
    assert len(GERCEK) == 24 and sum("K" in v.split() for v in TUTAN.values()) >= 19
    assert makas_yeri.KURAL["durum"] == "onaylı" and set(makas_yeri.KURAL["tutmayan_evler"]) == set(GERCEK) - set(TUTAN)


def test_taninmayan_deger_hata():
    """Tanınmayan değer sessizce yok sayılmaz (K21)."""
    ie = _ev("PK02")
    ie["cati"]["makas_yeri"] = "ek"
    with pytest.raises(G.IsEmriHatasi, match="makas_yeri"):
        G.kur(ie)


@pytest.mark.parametrize("bas, son, ekler, ortak, sondan, beklenen", [
    (5, 768, [135.5, 261, 386.5, 512, 637.5], [135.5, 261, 386.5, 512, 637.5], False, [5, 135.5, 261, 386.5, 512, 637.5, 768]),      # ilk açıklık 130,5
    (5, 506.5, [130.5, 193.25, 318.75], [193.25], False, [5, 130.5, 193.25, 318.75, 444.25, 506.5]),   # ortak ek ilk adımın erişiminde değil
    (5, 506.5, [67.75, 193.25], [67.75, 193.25], False, [5, 67.75, 193.25, 318.75, 444.25, 506.5]),                                # ortak ek 125,5'ten yakın
    (5, 381.5, [127.0], [], False, [5, 127.0, 252.5, 381.5]),                                  # ortak değil, 5 cm içinde: eke oturur
    (5, 443, [67.0], [67.0], True, [5, 67.0, 192, 317.5, 443]),                                # dizilim sondan başlar
    (5, 1395, [], [], False, [5, *(5 + 125.5 * i for i in range(1, 10)), 1264.75, 1395]),      # son 9,5 cm: makas konmaz, aralık paylaşılır
])
def test_dizilim(bas, son, ekler, ortak, sondan, beklenen):
    assert makas_yeri.diz(bas, son, ekler, ortak, sondan) == pytest.approx(beklenen)


def _aralik(yerler):
    return [b - a for a, b in zip(yerler, yerler[1:])]


HAVUZ = sorted((KOK / "is_emri" / "adaylar").glob("*.json"))


def test_havuzda_makas_araligi():
    """Onaylı havuz evlerinde anahtar açılınca: iki makasın arası en çok 130,8 cm (uç payı), en az 50 cm; baş makaslar kalkan duvarlarında."""
    sayi = 0
    for yol in HAVUZ:
        ie = G.vadili_veranda(json.loads(yol.read_text(encoding="utf-8")))
        if (ie.get("cati") or {}).get("tip") not in ("besik", "besik_cumba"):
            continue
        plan = G.kur(ie)
        if plan.girintili and ie["cati"]["tip"] == "besik":
            continue                                                           # girintili gövde kendi makas yerinde (`cati_serit`)
        yer = makas_yeri.ana_yerleri(plan, _anahtarli(ie))
        a0, a1 = makas_yeri.ana_dikdortgeni(plan, ie)[:2]
        h = next(d.h for d in plan.duvarlar if d.tur == "dis")
        assert (yer[0], yer[-1]) == pytest.approx((a0 + h, a1 - h)), yol.stem
        assert 50 <= min(_aralik(yer)) and max(_aralik(yer)) <= 130.8 + 1e-6, (yol.stem, _aralik(yer))
        sayi += 1
    assert sayi >= 60


@pytest.mark.parametrize("kod", ["PA08B", "PA25C", "PA51"])
def test_liste_3b_ve_kart_modeli_ayni(kod, tmp_path):
    """Yükleme listesi, 3B model ve kart modeli aynı makası ve aynı H'yi sayar (düz beşik, çapraz cumba, çatının devamı olan veranda)."""
    ie = _anahtarli(json.loads((KOK / "is_emri" / "adaylar" / f"{kod}.json").read_text(encoding="utf-8")))
    L = PL.is_emrinden(copy.deepcopy(ie))
    yer = makas_yeri.ana_catisi(G.kur(G.vadili_veranda(ie)), ie)
    assert sum(s["adet"] for s in L["satirlar"] if re.match(r"Makas \((baş|orta)\) · ana çatı", s["kalem"])) == len(yer)
    ifc = tmp_path / "m.ifc"
    ifc_uret.uret(copy.deepcopy(ie), ifc)
    ana = 1 if ie["cati"].get("makas_ekseni", "x") == "y" else 0
    ucboyutlu = sorted(m["konum"] for m in kart_model.makaslar(ifcopenshell.open(str(ifc)), kart_model._Kutular()) if m["eksen"] == ana)
    assert ucboyutlu == pytest.approx(yer, abs=0.05)
    r = kart_model.kart_modeli(ifc, tmp_path / "k.ifc", ie["cati"]["tip"], is_emri=ie, plan=ifc_uret.hazirla(copy.deepcopy(ie)))
    kart = {k["kod"]: k["adet"] for k in r["kartlar"]}
    assert _h(L) == (kart["H-01"], kart["H-04"] + kart["H-08"], kart["H-02"], kart["H-05"] + kart["H-09"])


def test_anahtarsiz_ev_kuraldan_gecmez(monkeypatch):
    """63 m² mihenk evi ve öteki eski evler: anahtar yoksa ne makas yeri ne H türü bu koddan okunur."""
    def patla(*a, **k):
        raise AssertionError("anahtarsız ev D-273 koduna girdi")
    for ad in ("ana_yerleri", "ana_catisi", "diz"):
        monkeypatch.setattr(makas_yeri, ad, patla)
    monkeypatch.setattr(kart_model, "dis_h_sayilari", patla)
    for ie in (_ev("AP24"), _ev("AP17"), _ev("AP05")):
        L = PL.is_emrinden(ie)
        assert not [s for s in L["satirlar"] if "dübelli" in s["kalem"] and "(dış" in s["kalem"]]
        ifc_uret.hazirla(G.vadili_veranda(ie))


def test_beyin_yeni_eve_anahtari_yazar():
    """Çizimden okunan yeni ev bu kuralla yazılır; kayıtlı evin (havuz, katalog) İş Emri'ne dokunulmaz."""
    from beyin import gorsel_okuma
    assert gorsel_okuma.MAKAS_YERI == makas_yeri.PANO_EKI
    for yol in HAVUZ:
        assert "makas_yeri" not in (json.loads(yol.read_text(encoding="utf-8")).get("cati") or {}), yol.stem


def test_iki_satirin_fiyati_crmden():
    """İki tür H'nin fiyatı CRM'den; teklifte fiyatsız H satırı kalmaz (D-72)."""
    defter = crm_fiyat.defter_uret(crm_fiyat.anlik_oku(KOK / "testler" / "mihenk" / "crm_20261120-120347.json"))
    ie = json.loads((KOK / "is_emri" / "adaylar" / "PA25C.json").read_text(encoding="utf-8"))
    R = fiyatla.fiyatla(PL.is_emrinden(_anahtarli(ie)), defter, "prefabrik")
    fiyat = {s["kalem"]: s["birim_fiyat"] for s in R["satirlar"] if "(dış" in s["kalem"] and "H 100" in s["kalem"]}
    assert fiyat == {"H 100 dübelli & kulaklı (dış pano eki)": 321.0, "H 100 dübelli (dış pano eki)": 310.0,
                     "3'lü H 100 × 100 × 60 dübelli & kulaklı (dış duvar T'si)": 460.0, "3'lü H 100 × 100 × 60 dübelli (dış duvar T'si)": 448.0}
