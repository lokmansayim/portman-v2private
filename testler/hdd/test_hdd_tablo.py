"""Disk arşivinin proje tablosu (geniş katman). Hakem (Lokman, 17 Aralık 2026 10:59:23 UTC, "Onaylıyorum, bu iki ölçü"):
tablo 628 proje; 26 onaylı evde onaylı kayıtla aynı; okunamayan alan "bilinmiyor" (null), tahminle dolmaz."""
import json
import re
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar import hdd_tablo as T  # noqa: E402

TABLO = json.loads(T.TABLO.read_text(encoding="utf-8"))
ONAYLI = json.loads(T.ONAYLI.read_text(encoding="utf-8"))["evler"]
SATIR = {r["kod"]: r for r in TABLO["projeler"]}


def test_tablo_guncel():
    assert T.tablo_metni(T.tablo()) == T.TABLO.read_text(encoding="utf-8"), "python3 araclar/hdd_tablo.py kur"


def test_628_proje_birer_satir():
    kodlar = [r["kod"] for r in TABLO["projeler"]]
    assert kodlar == [f"HD-{i:03d}" for i in range(1, 629)]
    assert TABLO["sayilar"]["proje"] == 628


def test_onayli_ev_sayisi():
    assert len(ONAYLI) == 33
    assert sum(1 for r in TABLO["projeler"] if r["pafta"]["guven"] == "onayli") == 33


@pytest.mark.parametrize("kod", sorted(ONAYLI))
def test_onayli_evde_tablo_onayli_kayitla_ayni(kod):
    p, e = SATIR[kod]["pafta"], ONAYLI[kod]
    assert p["guven"] == "onayli" and SATIR[kod]["durum"] == "havuzda" and SATIR[kod]["havuz"]
    for a in T.KART_ALANLARI:
        assert p[a] == e.get(a), (kod, a)
    assert SATIR[kod]["kimlik"], f"{kod}: havuz evinin yapı kimliği tabloda yok"


def test_guven_duzeyleri_ve_bilinmiyor():
    for r in TABLO["projeler"]:
        p = r["pafta"]
        assert p["guven"] in ("onayli", "otomatik", "belirsiz", "yok"), r["kod"]
        if p["guven"] in ("belirsiz", "yok"):
            assert p.get("neden"), r["kod"]
            assert not any(a in p for a in T.KART_ALANLARI), f"{r['kod']}: okunamayan alan doldurulmuş"
        if p["guven"] == "otomatik":
            assert p["secim"] in ("ad_eslesti", "tek_plan") and p["kaynak"].startswith(r["kod"] + ";"), r["kod"]
            assert p["dis_olcu_cm"] and all(p["dis_olcu_cm"]), r["kod"]


def test_ad_yok_yalniz_kod():
    """Tabloda ve otomatik kartlarda kaynak dosya adı ya da klasör adı alanı yoktur (D-99)."""
    yasak = {"klasor", "klasor_adi", "dosya_adi", "ad", "musteri", "yol", "baslik", "antet"}

    def gez(x, iz=""):
        if isinstance(x, dict):
            for k, v in x.items():
                assert k not in yasak, f"{iz}/{k}"
                gez(v, f"{iz}/{k}")
        elif isinstance(x, list):
            for v in x:
                gez(v, iz)
    gez(TABLO)
    gez(json.loads(T.KARTLAR.read_text(encoding="utf-8")))
    assert not re.search(r"\b0?5\d{2}[ .-]?\d{3}[ .-]?\d{2}[ .-]?\d{2}\b", T.TABLO.read_text(encoding="utf-8"))


# ── seçim kuralı ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _plan(olcu, eslesir=False, **k):
    return {"kart": {"dis_olcu_cm": olcu, **k}, "klasor_eslesir": eslesir, "mahaller": [], "sablon": "cerceveli"}


def _dosya(sira, planlar, durum="tamam"):
    return {"kod": "HD-999", "sira": str(sira), "tur": "dwg", "durum": durum, "planlar": planlar}


def test_secim_cizim_yok():
    assert T.sec([])["guven"] == "yok"
    assert T.sec([_dosya(1, [], durum="sure")])["guven"] == "yok"


def test_secim_tek_plan():
    k = T.sec([_dosya(3, [_plan([763.0, 835.75], oda_sayisi="2+1")])])
    assert (k["guven"], k["secim"], k["kaynak"], k["oda_sayisi"]) == ("otomatik", "tek_plan", "HD-999;3 · plan 0", "2+1")
    assert k["net_m2"] is None                                       # okunamayan alan bilinmiyor


def test_secim_olcusuz_plan_kart_olmaz():
    assert T.sec([_dosya(1, [_plan([None, 835.75])])])["guven"] == "yok"


def test_secim_adi_eslesen_tek_olcu():
    k = T.sec([_dosya(1, [_plan([500.0, 600.0]), _plan([763.0, 835.75], True)]), _dosya(2, [_plan([763.0, 835.75], True, oda_sayisi="2+1")])])
    assert (k["guven"], k["secim"], k["kaynak"]) == ("otomatik", "ad_eslesti", "HD-999;2 · plan 0")


def test_secim_adi_eslesen_iki_olcu_belirsiz():
    k = T.sec([_dosya(1, [_plan([500.0, 600.0], True), _plan([763.0, 835.75], True)])])
    assert k["guven"] == "belirsiz" and k["aday_olculer"] == [[500.0, 600.0], [763.0, 835.75]] and "dis_olcu_cm" not in k


def test_secim_cok_plan_adsiz_belirsiz():
    k = T.sec([_dosya(1, [_plan([500.0, 600.0]), _plan([763.0, 835.75])])])
    assert k["guven"] == "belirsiz" and k["aday_plan"] == 2


def test_isabet_sayimi():
    i = T.isabet({"HD-1": {"guven": "otomatik", "dis_olcu_cm": [763.4, 835.75], "oda_sayisi": "3+1"}, "HD-2": {"guven": "belirsiz"}},
                 {"HD-1": {"dis_olcu_cm": [763.0, 835.75], "oda_sayisi": "2+1"}, "HD-2": {"dis_olcu_cm": [1, 2]}})
    assert i["ev"] == ["HD-1"] and i["alanlar"]["dis_olcu_cm"] == [1, 1] and i["alanlar"]["oda_sayisi"] == [0, 1]
