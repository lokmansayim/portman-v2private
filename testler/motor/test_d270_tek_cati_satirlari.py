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
    assert all(k.startswith((*TABLO, YAVRU, "Trapez")) for k in degisen), degisen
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
