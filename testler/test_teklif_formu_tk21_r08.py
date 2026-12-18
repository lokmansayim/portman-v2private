"""D-253 · Bahadır Gardaşım 60 m² 2+1 (TK-21) bayi teklifi r08: 385.663,88 TL (hedef örnek; D-28 madde 2 ve 3, D-183 madde 4).

Lokman, 18 Aralık 2026 21:07:05 UTC, kart "Onaylayın: dış oda ölçülü son set mühürlensin mi?" → "Onaylıyorum, mühürle".
Girdi depoda ve mühürlü setin bayt bayt kopyası: İş Emri r08 (ön cephe fugası, Fransız karolaj, dış oda ölçü zinciri), 17 Aralık 06:18
CRM anlık görüntüsü, Aralık istisnası, bu eve özel tek fiyat (PVC pencere 120/100), form girdisi (tutar yazmaz; kâr %25).
Kod, eşleme, kural ya da Motor bu teklifi değiştirirse test kırmızıdır; hedef yalnız Lokman'ın onayıyla yeniden dondurulur (D-02).
Kural satırı ve mühür (M-NN) eklenmedi: Lokman "kurala girsin" demedi (7 Aralık 2026 11:13:05 UTC)."""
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

HEDEF = KOK / "testler" / "teklif_formu" / "TK21_r08" / "TK21_r08_beklenen.json"
BAYRAK = pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES
ALAN = ("kalem", "olcu", "birim", "adet", "birim_fiyat", "tutar", "durum", "kaynak", "kdv_orani")


@pytest.fixture(scope="module")
def H():
    return json.loads(HEDEF.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def IE(H):
    return json.loads((KOK / H["girdi"]["is_emri"]).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def C(H, tmp_path_factory):
    g = H["girdi"]
    d = tmp_path_factory.mktemp("tk21_r08") / "c"
    arg = [str(KOK / g["is_emri"]), str(d), "--tavan", g["tavan"], "--crm", str(KOK / g["crm"]), "--istisna", str(KOK / g["istisna"]),
           "--proje-fiyat", str(KOK / g["proje_fiyat"]), "--bayi", str(KOK / g["bayi"]), "--tarih", g["tarih"]]
    assert TK.main(arg + (["--oneri"] if g["oneri"] else [])) == 0
    return d


@pytest.fixture(scope="module")
def T(C):
    return json.loads(next(C.glob("*_teklif.json")).read_text(encoding="utf-8"))


def test_hedef_onayli(H):
    assert H["karar"] == "D-253" and (KOK / "KARARLAR" / "D-253.md").exists()
    assert H["onay"]["zaman"] == "2026-12-18T21:07:05Z" and H["onay"]["soz"] == "Onaylıyorum, mühürle"


def test_girdiler_muhurlu_setle_ayni(H):
    """Depodaki girdiler mühürlü setteki dosyaların bayt bayt kopyasıdır (izler mühür kaydından)."""
    for ad in ("is_emri", "bayi", "proje_fiyat", "crm"):
        assert hashlib.sha256((KOK / H["girdi"][ad]).read_bytes()).hexdigest() == H["muhur"]["izler"][ad], ad


def test_plan_hedefle_ayni(H, IE):
    plan = geometry.kur(IE)
    assert dxf_out.alan_yazisi(plan) == H["beklenen"]["alan_yazisi"] == "58,98 m² brüt · 54,98 m² net"
    assert len(plan.panolar) == H["beklenen"]["pano"] == 43


def test_sayilar(H, T):
    """Malzeme 308.531,10 TL, 120/120 satır fiyatlı; form 385.663,88 TL = malzeme × 1,25, girdide tutar yazmaz; KDV %0."""
    o, b, B = T["secenekler"][0]["fiyat"]["ozet"], T["bayi_formu"], H["beklenen"]
    assert (o["toplam"], o["fiyatli"], o["satir"]) == (B["taban"], B["fiyatli_satir"], B["satir"]) == (308531.10, 120, 120)
    assert not o["fiyatsiz"] and o["gruplar"] == B["gruplar"]
    assert (b["birim"], b["toplam"], b["kdv_orani"]) == (B["birim"], B["toplam"], 0)
    assert b["birim"] == round(o["toplam"] * (1 + B["kar_orani"]), 2) == 385663.88


def test_satirlar_hedefle_ayni(H, T):
    bugun = [{k: s.get(k) for k in ALAN} for s in T["secenekler"][0]["fiyat"]["satirlar"]]
    hedef = H["beklenen"]["satirlar"]
    eksik = [f"{s['kalem']} | {s['olcu']}" for s in hedef if s not in bugun]
    fazla = [f"{s['kalem']} | {s['olcu']}" for s in bugun if s not in hedef]
    assert not eksik and not fazla, f"hedefte olup değişen: {eksik}; yeni ya da değişen: {fazla}"
    assert bugun == hedef, "satırların sırası değişti"


def test_bes_sayfa_hedefle_ayni(H, C, IE):
    """Form 5 sayfa; her sayfanın metni mühürlü formla aynı; 2. sayfa Motor'un ön onay paftası (fuga, karolaj, dış oda ölçüleri)."""
    B = H["beklenen"]
    with pymupdf.open(next(C.glob("*_teklif_formu.pdf"))) as d:
        assert d.page_count == B["sayfa"] == 5
        metin = [" ".join(p.get_text(flags=BAYRAK).split()) for p in d]
        ciz2 = len(d[1].get_drawings())
    for i, (bugun, hedef) in enumerate(zip(metin, B["sayfa_metni"]), 1):
        assert bugun == hedef, f"{i}. sayfanın metni değişti"
    assert "385.663,88 TL" in metin[0] and "Beşik Çatı - Tek Kat Panel - Antrasit Gri" in metin[0] and "Ön Cephe Sık Fugalı" in metin[0]
    with tempfile.TemporaryDirectory() as t:
        with pymupdf.open(Path(t) / dxf_out.uret(IE, t)["pdf"]) as m:
            pafta = len(m[0].get_drawings())
    assert pafta > 1000 and ciz2 == pafta == B["sayfa2_cizim"]
