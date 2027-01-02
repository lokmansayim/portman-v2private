"""BK-28 (pano 196, 197) · bayiye giden tanıtım metinleri: kılavuzun düğmesi ve selam / anlaşılmadı / yazılı olmayan mesaj cevabı.

Hedef örnek `testler/bayi_metinleri/hedef.json`; değişiklik yalnız Lokman'ın onayıyla (D-02, D-28). LLM'siz, Postgres'siz. Ayrıca:
metinlerdeki örnek talepler canlının kabul kümesiyle seçenek setine gider (eski "7x4 m" örneği yönlendirmeye düşüyordu). "Nasıl çalışır?"
PDF'i (D-84) 2 Ocak 2027'de kalktı (D-297); yerine gelen kılavuzun kıyası `testler/test_kilavuz.py`'de.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
for p in (KOK, KOK / "kanal"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from beyin import karar as K  # noqa: E402
from beyin.katalog import Katalog  # noqa: E402
from beyin.konusma import Konusma  # noqa: E402
from beyin.sema import Talep  # noqa: E402

HEDEF_DIR = KOK / "testler" / "bayi_metinleri"
HEDEF = json.loads((HEDEF_DIR / "hedef.json").read_text(encoding="utf-8"))
BAYI = {"kod": "B01", "ad": "Deneme Bayi", "rol": "bayi", "numara": "900000000101"}


def _katalog() -> Katalog:
    return Katalog(kabul_edilmis=set(HEDEF["canli_kabul"]))


def _karar(tmp_path, ad: str, adimlar: list[tuple[str, dict]], bayi=BAYI):
    k = Konusma(BAYI["numara"], kok=tmp_path / ad); k.plan_uretimi = True
    kat = _katalog(); r = None
    for i, (metin, t) in enumerate(adimlar):
        k.son_mesaj_id = f"wamid.BK28{ad}{i}"
        r = K.karar_ver(Talep.model_validate({"guven": "yuksek", "ozet": metin, **t}), k, bayi, kat, metin)
    return r


def test_kilavuz_dugmesi_hedefle_ayni():
    """"Nasıl çalışır?" diyen bayiye PDF değil, kılavuzun bağlantı düğmesi gider; adres ayarda yoksa düğme yok."""
    import worker as W
    g = {"id": "wamid.BK28KILAVUZ", "sender": BAYI["numara"], "name": "", "role": "bayi", "bayi": BAYI, "type": "text", "text": "Nasıl çalışır?"}
    ayar = {"mesaj_katmani": True, "patron_teknik_not": False}
    url = "https://portman.ornek.invalid/rehber/x/"
    s = W.isle(g, {**ayar, "kilavuz": {"url": url}})
    ilk, form = s["satirlar"]
    p = ilk["interactive"]["action"]["parameters"]
    assert {"govde": ilk["body"], "dugme": p["display_text"]} == HEDEF["kilavuz"] and p["url"] == url and form["body"] == W.NASIL_TALEP
    for u in (None, "", "http://portman.ornek.invalid/rehber/x/"):
        assert [x["body"] for x in W.isle(g, {**ayar, "kilavuz": {"url": u}})["satirlar"]] == [W.NASIL_TALEP]
    assert not (KOK / "kanal" / "belgeler" / "nasil_calisir.html").exists()


def test_selam_ve_anlasilmadi_hedefle_ayni(tmp_path):
    assert _karar(tmp_path, "selam", [("Merhaba", {"niyet": "selam"})]).mesaj == HEDEF["selam_hitapli"]
    hitapsiz = {**BAYI, "ad": ""}
    assert _karar(tmp_path, "selam0", [("Merhaba", {"niyet": "selam"})], bayi=hitapsiz).mesaj == HEDEF["selam_hitapsiz"]
    assert _karar(tmp_path, "diger", [("hmm", {"niyet": "diger"})]).mesaj == HEDEF["anlasilmadi"]


def test_yazili_olmayan_mesaj_hedefle_ayni():
    import worker as W
    g = {"id": "wamid.BK28FOTO", "sender": BAYI["numara"], "name": "", "role": "bayi", "bayi": BAYI, "type": "image", "text": ""}
    s = W.isle(g, {"mesaj_katmani": True, "patron_teknik_not": False})
    bayiye = [x["body"] for x in s["satirlar"] if x["to"] == BAYI["numara"]]
    assert bayiye == [HEDEF["yazili_olmayan"]]


@pytest.mark.parametrize("anahtar, indi, cizim", [("sesli_mesaj", True, True), ("sesli_mesaj_kayit_inmedi", False, True),
                                                  ("sesli_mesaj_cizim_okuma_kapali", True, False)])
def test_sesli_mesaj_hedefle_ayni(anahtar, indi, cizim):
    """İE-49 (D-276): onaylı ses cevabı. "İlettim" yalnız kayıt indiyse, "çizimini gönderin" yalnız çizim okuma açıkken yazılır."""
    import worker as W
    g = {"id": "wamid.IE49SES", "sender": BAYI["numara"], "name": "", "role": "bayi", "bayi": BAYI, "type": "audio", "text": ""}
    s = W.isle(g, {"mesaj_katmani": True, "patron_teknik_not": False, "gorsel_okuma": {"acik": cizim}}, cikarim={"ses": {"indi": indi}})
    assert [x["body"] for x in s["satirlar"] if x["to"] == BAYI["numara"]] == [HEDEF[anahtar]]
    assert s["sonuc"]["gerekce"] == "sesli mesaj"


@pytest.mark.parametrize("ornek", list(HEDEF["ornekler"]))
def test_ornek_talep_secenek_setine_gider(tmp_path, ornek):
    """Metindeki örnek, canlının kabul kümesiyle yönlendirmeye düşmez: prefabrikte sıralama sorusu + set, çelikte doğrudan set."""
    assert ornek in (K.ORNEK_PREFABRIK, K.ORNEK_CELIK) and ornek in HEDEF["selam_hitapli"]
    beklenen = HEDEF["ornekler"][ornek]
    adimlar = [(ornek, {"niyet": "yeni_talep", **beklenen["talep"]})]
    if beklenen["talep"]["yapi_turu"] == "prefabrik":
        adimlar.append(("fark etmez", {"niyet": "yeni_talep"}))
    r = _karar(tmp_path, "ornek", adimlar)
    assert r.eylem == "secenek", (r.eylem, r.gerekce, r.mesaj)
    assert [a["kod"] for a in r.secenek_seti["adaylar"]] == beklenen["set"]


def test_eski_ornek_yonlendirmeye_dusuyordu(tmp_path):
    """Neden değişti: eski selam örneği ("7x4 m, 2+1, ön verandalı") hazır plana gitmez."""
    r = _karar(tmp_path, "eski", [("7x4 m, 2+1, ön verandalı", {"niyet": "yeni_talep", "oda_programi": "2+1",
                                                               "dis_olcu": {"en_m": 4, "boy_m": 7}})])
    assert r.eylem == "yonlendir"
