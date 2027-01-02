"""D-300 · Eren Aykut 75 m² 2+1 tek kat prefabrik ev (TK-31) bayi teklifi r05: 420.000,00 TL (hedef örnek; D-28 madde 2 ve 3, D-183 madde 4).

Lokman, 2 Ocak 2027 10:54:20 UTC, kart "Eren Aykut'un 75 m² ev teklif formunu (420.000 TL) onaylıyor musunuz?" → "Onaylıyorum, mühürle".
Girdi depoda ve mühürlü setin bayt bayt kopyası: İş Emri r05 (katalogdaki 74 m² ev, veranda 275 cm; kirişsiz geçiş D-298), 2 Ocak 06:16 CRM
anlık görüntüsü, CRM'in fiyat vermediği 10 kalem (Aralık 2026 listesi, yalnız bu teklifte), form girdisi (tutar 420.000 TL).
Kod, eşleme, kural ya da Motor bu teklifi değiştirirse test kırmızıdır; hedef yalnız Lokman'ın onayıyla yeniden dondurulur (D-02).
Kural satırı ve mühür (M-NN) eklenmedi: Lokman "kurala girsin" demedi."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import pymupdf
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from araclar import teklif as TK  # noqa: E402
from motor import dxf_out, geometry  # noqa: E402

H = json.loads((KOK / "testler" / "teklif_formu" / "TK31_r05" / "TK31_r05_beklenen.json").read_text(encoding="utf-8"))
G, B = H["girdi"], H["beklenen"]
IE = json.loads((KOK / G["is_emri"]).read_text(encoding="utf-8"))
BAYRAK = pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES
ALAN = ("kalem", "olcu", "birim", "adet", "birim_fiyat", "tutar", "durum", "kaynak", "kdv_orani")


@pytest.fixture(scope="module")
def C(tmp_path_factory):
    d = tmp_path_factory.mktemp("tk31_r05") / "c"
    arg = [str(KOK / G["is_emri"]), str(d), "--crm", str(KOK / G["crm"]), "--proje-fiyat", str(KOK / G["proje_fiyat"]),
           "--bayi", str(KOK / G["bayi"]), "--tarih", G["tarih"], "--oneri"]
    assert TK.main(arg) == 0
    return d


@pytest.fixture(scope="module")
def T(C):
    return json.loads(next(C.glob("*_teklif.json")).read_text(encoding="utf-8"))


def test_hedef_onayli():
    assert H["karar"] == "D-300" and (KOK / "KARARLAR" / "D-300.md").exists()
    assert H["onay"]["zaman"] == "2027-01-02T10:54:20Z" and H["onay"]["soz"] == "Onaylıyorum, mühürle"


def test_girdiler_muhurlu_setle_ayni():
    """Depodaki girdiler mühürlü setteki dosyaların bayt bayt kopyasıdır (izler mühür kaydından)."""
    for ad in ("is_emri", "bayi", "proje_fiyat", "crm"):
        assert hashlib.sha256((KOK / G[ad]).read_bytes()).hexdigest() == H["muhur"]["izler"][ad], ad


def test_plan_hedefle_ayni():
    plan = geometry.kur(IE)
    assert dxf_out.alan_yazisi(plan) == B["alan_yazisi"] == "75,19 m² brüt · 71,12 m² net"
    assert len(plan.panolar) == B["pano"]


def test_sayilar(T):
    """Malzeme 334.436,95 TL, 124/124 satır fiyatlı; form Lokman'ın sözüyle 420.000 TL; KDV %0."""
    o, b = T["secenekler"][0]["fiyat"]["ozet"], T["bayi_formu"]
    assert (o["toplam"], o["fiyatli"], o["satir"]) == (B["taban"], B["fiyatli_satir"], B["satir"]) == (334436.95, 124, 124)
    assert not o["fiyatsiz"] and o["gruplar"] == B["gruplar"]
    assert (b["birim"], b["toplam"], b["kdv_orani"]) == (B["birim"], B["toplam"], B["kdv_orani"]) == (420000, 420000, 0)


def test_satirlar_hedefle_ayni(T):
    bugun = [{k: s.get(k) for k in ALAN} for s in T["secenekler"][0]["fiyat"]["satirlar"]]
    eksik = [f"{s['kalem']} | {s['olcu']}" for s in B["satirlar"] if s not in bugun]
    fazla = [f"{s['kalem']} | {s['olcu']}" for s in bugun if s not in B["satirlar"]]
    assert not eksik and not fazla, f"hedefte olup değişen: {eksik}; yeni ya da değişen: {fazla}"
    assert bugun == B["satirlar"], "satırların sırası değişti"


def test_iki_sayfa_hedefle_ayni(C):
    """Form 2 sayfa (D-292); her sayfanın metni mühürlü formla aynı; 2. sayfa Motor'un ön onay paftası."""
    with pymupdf.open(next(C.glob("*_teklif_formu.pdf"))) as d:
        assert d.page_count == B["sayfa"] == 2
        metin = [" ".join(p.get_text(flags=BAYRAK).split()) for p in d]
        ciz2 = len(d[1].get_drawings())
    for i, (bugun, hedef) in enumerate(zip(metin, B["sayfa_metni"]), 1):
        assert bugun == hedef, f"{i}. sayfanın metni değişti"
    assert "420.000,00 TL" in metin[0] and "Beşik + Cumba - Trapez (" in metin[0]
    with tempfile.TemporaryDirectory() as t:
        with pymupdf.open(Path(t) / dxf_out.uret(IE, t)["pdf"]) as m:
            assert len(m[0].get_drawings()) == ciz2 == B["sayfa2_cizim"]
