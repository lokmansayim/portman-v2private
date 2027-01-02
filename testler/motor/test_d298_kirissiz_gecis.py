"""D-298 (BK-172): duvarsız geçişte kiriş yok; yalnız 75 m² evde (`acik_sinirlar[].kiris: false`).

Dayanak: Lokman, 2 Ocak 2027 10:18:00 UTC, yaşam alanı ile hol arasındaki geçişe iğneli yorum: "buraya profil koymana gerek yok mesafe
kısa". Anahtarsız ev eskisi gibi kirişlidir (D-140; `test_d140_kiris_profilleri.py`).
"""
import contextlib
import copy
import io
import json
from pathlib import Path

import ezdxf
import pytest

from motor import dxf_out, geometry as G, prefabrik_liste as PL, tavan_kirisi as TK

KOK = Path(__file__).resolve().parents[2]
EV = KOK / "testler" / "motor" / "veri" / "D298_TK31_75m2_is_emri.json"
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "kirissiz_gecis.json").read_text(encoding="utf-8"))
SOZ = "buraya profil koymana gerek yok mesafe kısa"


def _ie(kiris=False) -> dict:
    """Evin İş Emri'si; `kiris=None` anahtarı siler, başka değer yazar."""
    ie = json.loads(EV.read_text(encoding="utf-8"))
    ie["acik_sinirlar"][0].pop("kiris")
    if kiris is not None:
        ie["acik_sinirlar"][0]["kiris"] = kiris
    return ie


def _liste(ie: dict) -> dict:
    return {(r["kalem"], str(r["olcu"])): r["adet"] for r in PL.liste(PL.model_motor(ie))["satirlar"]}


def _doc(ie: dict, td: Path):
    with contextlib.redirect_stdout(io.StringIO()):
        m = dxf_out.uret(copy.deepcopy(ie), td)
    assert m["validation_passed"], m
    return ezdxf.readfile(td / m["dxf"])


def test_karar_dayanagi():
    for m in (KOK / "KARARLAR" / "D-298.md", KOK / "kurallar" / "prefabrik" / "kirissiz_gecis.json"):
        assert SOZ in m.read_text(encoding="utf-8")


def test_listede_yalniz_kiris_ve_ustundeki_omega_duser():
    """Kiriş satırı gider; 251 cm'lik omega ve onun vidası da (liste 125 → 124 satır). Öteki 122 satır aynı."""
    once, sonra = _liste(_ie(None)), _liste(_ie())
    fark = {k: (once.get(k), sonra.get(k)) for k in set(once) | set(sonra) if once.get(k) != sonra.get(k)}
    assert fark == {("Kutu profil (kiriş) 100 × 100", "L 2510"): (1, None),
                    ("100'lük duvar omegası", "100 × 2500"): (5, 4),
                    ("Trapez vida 5,5 × 25 (aşık ve omega)", "adet"): (900, 850)}


def test_kiris_hatti_ve_plan():
    """Kirişsiz evde kiriş hattı yok; duvarlar, panolar ve net alanlar aynı."""
    e, y = G.kur(_ie(None)), G.kur(_ie())
    (h,) = PL.ic_kiris_hatlari(e)
    assert abs(h[3] - h[1]) == KURAL["deger"]["gecis_cm"] and e.kirissiz_sinirlar == []
    assert PL.ic_kiris_hatlari(y) == [] and y.kirissiz_sinirlar == y.acik_sinir_cizgileri == e.acik_sinir_cizgileri
    assert [p.rect() for p in y.panolar] == [p.rect() for p in e.panolar]
    assert {a: m.alan_m2 for a, m in y.mahaller.items()} == {a: m.alan_m2 for a, m in e.mahaller.items()}


def test_cizimde_geciste_cizgi_yok(tmp_path):
    """Ön onay çiziminde kiriş çerçevesi ve sınır çizgisi yok; anahtarsız evde ikisi de var."""
    say = {}
    for ad, k in (("kirisli", None), ("kirissiz", False)):
        msp = _doc(_ie(k), tmp_path / ad).modelspace()
        say[ad] = tuple(len(msp.query(f"*[layer=='{l}']")) for l in (dxf_out.Cizici.KIRIS_KATMANI[0], "ACIK_SINIR"))
    assert say["kirissiz"] == (0, 0) and min(say["kirisli"]) > 0


def test_kirissiz_gecis_makasa_destek_sayilmaz():
    """Makas geçişe dik koşsaydı kirişli sınır makasa destek olurdu, kirişsiz sınır olmaz (tavan kirişi açıklığı duvardan duvara ölçer)."""
    assert TK._engeller(G.kur(_ie(None)), "x")[2] is not None
    assert TK._engeller(G.kur(_ie()), "x")[2] is None


def test_parcasiz_sinir_ve_oteki_gecis():
    """Anahtar yazan sınır kirişsizdir, aynı evdeki öteki duvarsız sınır kirişli kalır (55 m² ev, iki sınır)."""
    ie = json.loads((KOK / "testler" / "motor" / "veri" / "BK40_55m2.json").read_text(encoding="utf-8"))
    hepsi = PL.ic_kiris_hatlari(G.kur(copy.deepcopy(ie)))
    ie["acik_sinirlar"][0] = {"arasi": ie["acik_sinirlar"][0], "kiris": False}
    assert len(PL.ic_kiris_hatlari(G.kur(ie))) == len(hepsi) - 1


@pytest.mark.parametrize("deger", [True, None, 0, "yok"])
def test_yalniz_false_gecerli(deger):
    ie = _ie()
    ie["acik_sinirlar"][0]["kiris"] = deger
    with pytest.raises(G.IsEmriHatasi, match="kiris yalnız false"):
        G.kur(ie)


def test_acik_mahalde_hata():
    ie = _ie()
    ie["acik_sinirlar"].append({"arasi": ["YAŞAM ALANI", "VERANDA"], "kiris": False})
    with pytest.raises(G.IsEmriHatasi, match="iki kapalı oda"):
        G.kur(ie)


def test_anahtar_yalniz_bu_evde():
    """Lokman'ın sözü bu evin geçişi için: depoda anahtarı yazan her İş Emri kural satırındaki evdir."""
    izinli = tuple(f"PM-{k.replace('-', '')}-" for k in KURAL["anahtari_yazabilen_evler"])
    bulunan = []
    for kok in ("is_emri", "beyin/veri", "testler", "araclar", "modeller", "ref_katalog", "ref_yan", "ref_prefabrik"):
        for y in (KOK / kok).rglob("*.json"):
            m = y.read_text(encoding="utf-8", errors="ignore")
            if '"acik_sinirlar"' not in m or '"kiris"' not in m:
                continue
            ie = json.loads(m)
            ie = ie if isinstance(ie, dict) else {}
            if any(isinstance(s, dict) and "kiris" in s for s in ie.get("acik_sinirlar") or []):
                bulunan.append(y.name)
                assert str(ie.get("is_emri_no", "")).startswith(izinli), f"{y}: D-298 yalnız {', '.join(KURAL['anahtari_yazabilen_evler'])}"
    assert bulunan == [EV.name]
