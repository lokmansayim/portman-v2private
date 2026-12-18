"""BK-130 (D-225): montaj paftasının MONTAJ PLANI sayfası onaylı kat planının Motor'undan.

Hakem: `testler/montaj_paftasi/TK18_r15/hedef.json` (Lokman 8 Aralık 2026 08:18:38 UTC onayı). Ölçü: sayım, pano kodlarının yeri,
katalog adları, çerçeve ve DXF içerik izi hedefle aynı; altlık ön onay DXF'indeki saha montaj planıyla varlık varlık aynı;
duvar panosu sayısı Motor planının pano sayısıyla aynı.
"""
from __future__ import annotations

import json
from pathlib import Path

import ezdxf
import pytest
from ezdxf import bbox as ebbox

from araclar import montaj_paftasi as M
from motor import dxf_out
from motor import geometry as G

KOK = Path(__file__).resolve().parents[1]
GIRDI = KOK / "araclar/paket/girdi/TK18_r15.json"
HEDEF = KOK / "testler/montaj_paftasi/TK18_r15/hedef.json"


@pytest.fixture(scope="module")
def ie():
    return json.loads(GIRDI.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cikti(ie, tmp_path_factory):
    klasor = tmp_path_factory.mktemp("bk130")
    return klasor, M.uret(ie, klasor, gorsel_yaz=False)


def test_hedefle_ayni(cikti):
    _, o = cikti
    h = json.loads(HEDEF.read_text(encoding="utf-8"))
    for k in ("is_emri", "dis_olcu_cm", "cati", "duvar_panosu", "sayim", "adlar", "pano_kodlari", "cerceve", "iz"):
        assert o[k] == h[k], k


def test_dxf_acilir_ve_denetlenir(cikti):
    klasor, o = cikti
    d = ezdxf.readfile(klasor / o["dxf"])
    assert not d.audit().has_errors
    assert {"PANO_KODU", "PAFTA_CERCEVE", "PAFTA_YAZI", "MONTAJ_STANDART", "MONTAJ_OZEL_PANO"} <= {l.dxf.name for l in d.layers}


def _montaj_izi(yol: Path) -> list:
    """MONTAJ katmanlarının varlıkları; konum sol alt köşeye göre (ön onay DXF'inde montaj planı sağa ötelenmiş durur)."""
    satir = []
    for e in ezdxf.readfile(yol).modelspace():
        if not e.dxf.layer.startswith("MONTAJ"):
            continue
        b = ebbox.extents([e])
        t = e.dxf.text if e.dxftype() == "TEXT" else (e.dxf.name if e.dxftype() == "INSERT" else "")
        satir.append((e.dxftype(), e.dxf.layer, t, round(b.extmax.x - b.extmin.x, 1), round(b.extmax.y - b.extmin.y, 1), b.extmin.x, b.extmin.y))
    mx, my = min(s[5] for s in satir), min(s[6] for s in satir)
    return sorted((a, l, t, w, h, round(x - mx, 1), round(y - my, 1)) for a, l, t, w, h, x, y in satir)


def test_altlik_on_onay_dxfindeki_saha_montaj_plani(ie, cikti, tmp_path):
    klasor, o = cikti
    man = dxf_out.uret(ie, tmp_path, ad_govde="onay")
    assert _montaj_izi(klasor / o["dxf"]) == _montaj_izi(tmp_path / man["dxf"])


def test_duvar_panosu_motor_planiyla_ayni(ie, cikti):
    _, o = cikti
    plan = G.kur(ie)
    n = sum(1 for d in plan.duvarlar for p in d.panolar if not (p.acilim is not None and p.acilim.tur == "kubbe"))
    assert o["duvar_panosu"] == n == len(o["pano_kodlari"])


def test_besik_disi_catida_not(cikti, ie):
    klasor, o = cikti
    yazilar = [e.dxf.text for e in ezdxf.readfile(klasor / o["dxf"]).modelspace().query("TEXT") if e.dxf.layer == "PAFTA_YAZI"]
    assert ie["cati"]["tip"] not in M.BESIK_KURALLI
    assert any("makas yerleşimi kuralda yok" in s for s in yazilar)


# --- Elektrik yerleşim planı (D-226; Lokman 8 Aralık 2026 08:27:13 UTC kart "Onaylıyorum, kayda al") ---
EL_HEDEF = KOK / "testler/montaj_paftasi/TK18_r15/elektrik_hedef.json"


@pytest.fixture(scope="module")
def elektrik(ie, tmp_path_factory):
    klasor = tmp_path_factory.mktemp("bk130_el")
    return klasor, M.uret_elektrik(ie, klasor, gorsel_yaz=False)


def test_elektrik_hedefle_ayni(elektrik):
    _, o = elektrik
    h = json.loads(EL_HEDEF.read_text(encoding="utf-8"))
    for k in ("lejant", "toplam", "katman", "oteleme_cm", "duvar_farki_cm", "cerceve", "iz"):
        assert o[k] == h[k], k


def test_elektrik_dxf_acilir_ve_altlik_pano_yerlesimi(elektrik):
    klasor, o = elektrik
    d = ezdxf.readfile(klasor / o["dxf"])
    assert not d.audit().has_errors
    katmanlar = {e.dxf.layer for e in d.modelspace()}
    assert "MONTAJ_OZEL_OLCU" not in katmanlar and "MONTAJ_YAZI" not in katmanlar      # altlık ölçüsüz ve yazısız
    assert "S6_DUVAR" not in katmanlar                                                  # duvar Motor'un panolarından, kart sayfasından değil
    assert o["duvar_farki_cm"] <= 0.5


def test_elektrik_sayilari_kart_sayimiyla_ayni(elektrik):
    klasor, o = elektrik
    say = json.loads((klasor / "_kart_modeli" / "kart_kart_sayim.json").read_text(encoding="utf-8"))
    beklenen = {k["kod"]: (f"{k['metre']:.0f} m" if "metre" in k else str(k["adet"])) for k in say["kartlar"] if k["kod"].startswith("EL") and k["adet"]}
    assert {k: v for k, _, v in o["lejant"]} == beklenen


def test_montaj_plani_elektrikten_sonra_ayni(ie, tmp_path):
    """Elektrik sayfası onaylı pano yerleşimini bozmaz (Lokman 8 Aralık 08:23:47 UTC: "bir önceki pano yerleşimi bozulmasın")."""
    M.uret_elektrik(ie, tmp_path / "el", gorsel_yaz=False)
    o = M.uret(ie, tmp_path / "mp", gorsel_yaz=False)
    assert o["iz"] == json.loads(HEDEF.read_text(encoding="utf-8"))["iz"]


# --- Tavan omega yerleşim planı (D-227; Lokman 8 Aralık 2026 09:51:18 UTC kart "Onaylıyorum, kayda al") ---
TV_HEDEF = KOK / "testler/montaj_paftasi/TK18_r15/tavan_hedef.json"


@pytest.fixture(scope="module")
def tavan(ie, tmp_path_factory):
    klasor = tmp_path_factory.mktemp("bk130_tv")
    return klasor, M.uret_tavan(ie, klasor, gorsel_yaz=False)


def test_tavan_hedefle_ayni(tavan):
    _, o = tavan
    h = json.loads(TV_HEDEF.read_text(encoding="utf-8"))
    for k in ("lejant", "tavan", "katman", "oteleme_cm", "duvar_farki_cm", "cerceve", "iz"):
        assert o[k] == h[k], k


def test_tavan_sayilari_kart_sayimiyla_ayni(tavan):
    klasor, o = tavan
    say = json.loads((klasor / "_kart_modeli" / "kart_kart_sayim.json").read_text(encoding="utf-8"))
    kart = {k["kod"]: k for k in say["kartlar"]}
    lej = {k: v for k, _, v in o["lejant"] if k}
    for kk in ("OM-01", "OM-02", "H-11", "AL-01", "AL-02"):
        if kart.get(kk, {}).get("adet"):
            assert lej[kk].startswith(f"{kart[kk]['adet']} "), kk
    assert not ezdxf.readfile(klasor / o["dxf"]).audit().has_errors and o["duvar_farki_cm"] <= 0.5


def test_onceki_sayfalar_tavandan_sonra_ayni(ie, tmp_path):
    """Tavan sayfası onaylı pano ve elektrik sayfalarını bozmaz."""
    M.uret_tavan(ie, tmp_path / "tv", gorsel_yaz=False)
    assert M.uret(ie, tmp_path / "mp", gorsel_yaz=False)["iz"] == json.loads(HEDEF.read_text(encoding="utf-8"))["iz"]
    assert M.uret_elektrik(ie, tmp_path / "el", gorsel_yaz=False)["iz"] == json.loads(EL_HEDEF.read_text(encoding="utf-8"))["iz"]
