"""D-290 · Eren Aykut 90 m² tek kat çelik ev, yüksek tavan (TK-29 r15): kaba paket, dış duvar 140, sacı kalın sandviç panel, 2.220 kg çelik,
iç yüzlerde de nem bariyeri, 625.000 TL (hedef örnek; D-28 madde 2 ve 3, D-183 madde 4). BK-170'in anahtarlarını taşıyan ilk onaylı ev.

Lokman, 30 Aralık 2026 12:44:21 UTC, kart "Eren Aykut 90 m² evin 625.000 TL'lik formunu onaylıyor musunuz?" → "Onaylıyorum" (r14, 5 sayfa).
12:45:44 UTC: "malzeme listesini vermeyelim … ilk 3 sayfayı verelim Tek Kat Çelik Yapılarda" (D-291): r15 onaylı formun ilk 3 sayfasıdır.
Zincir TK-26'nın testiyle aynıdır: Yapı Tanımı → Motor (liste, görünüş) → fiyat → form. Hedef yalnız Lokman'ın onayıyla yeniden dondurulur (D-02).
"Kaba" paket kural değildir (Lokman, 30 Aralık 2026 10:54:49 UTC: "belki kural haline getiririz"); kural satırı ve mühür eklenmedi."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pymupdf
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK), str(KOK / "testler")]
from araclar import fiyatla, teklif, teklif_metraj  # noqa: E402
from motor.genel import cati_genel, uret, yapi  # noqa: E402
from test_teklif_formu_tk26_r04 import BAYRAK, oku, piksel  # noqa: E402

HEDEF = json.loads((KOK / "testler" / "teklif_formu" / "TK29_r15" / "TK29_r15_beklenen.json").read_text(encoding="utf-8"))
G, B = HEDEF["girdi"], HEDEF["beklenen"]


@pytest.fixture(scope="module")
def C(tmp_path_factory):
    """Onaylı klasörün düzeni geçici klasörde kurulur; görünüş ve liste Motor'dan, form komuttan çıkar."""
    d = tmp_path_factory.mktemp("tk29_r15")
    (d / "teklif").mkdir()
    tanim = Path(shutil.copy(KOK / G["tanim"], d))
    girdi = Path(shutil.copy(KOK / G["form_girdisi"], d / "teklif"))
    m = uret.uret(tanim, d / "motor", revizyon=15, perspektif=False, bayi=False)
    assert m["passed"], m
    assert teklif_metraj.main([str(girdi), str(d / "form"), "--tarih", G["tarih"]]) == 0
    return {"form": oku(G["form_girdisi"]), "pdf": next((d / "form").glob("*.pdf")),
            "liste": json.loads((d / "motor" / "TK29_yukleme.json").read_text(encoding="utf-8"))}


def test_hedef_onayli():
    assert HEDEF["karar"] == "D-290" and (KOK / "KARARLAR" / "D-290.md").exists()
    assert HEDEF["onay"]["zaman"] == "2026-12-30T12:44:21Z" and HEDEF["onay"]["soz"] == "Onaylıyorum"


def test_girdiler_onayli_setle_ayni():
    for yol, iz in HEDEF["set"]["izler"].items():
        assert hashlib.sha256((KOK / yol).read_bytes()).hexdigest() == iz, yol


def test_ust_pencere_onaylanan_yerinde():
    """Üst pencere 240 × 90, alttakiyle ve saçak altıyla arası 30 cm, yanı saçağa paralel (Lokman, 30 Aralık 2026 11:39:09–11:59:33 UTC)."""
    y = yapi.kur(oku(G["tanim"]))
    c = cati_genel.cati_kur(y["tanim"]["cati"])
    k, p = next((k, p) for k in c["kalkanlar"] for p in k.get("pencereler", []))
    (x0, z0), (x1, _), (_, z1), (_, tepe) = p["kose"][:4]
    alt = next(a for a in y["acikliklar"] if a["tur"] == "pencere" and (a["a0"], a["a1"]) == (x0, x1))
    assert (x1 - x0, alt["yuk"], tepe - z0) == (240, 180, 90) and z0 - alt["z1"] == 30
    assert (tepe - z1) / ((x1 - x0) / 2) == pytest.approx(y["tanim"]["yuksek_tavanlar"][0]["egim"], abs=1e-3)


def test_formdaki_liste_motorun_listesi(C):
    """Girdinin listesi Motor'un yükleme listesidir (toplam satırı yok; form onu basmaz, D-291); çelik siparişteki toplam; panel satırları "sacı kalın" yazar."""
    s_ = C["liste"]["satirlar"]
    motor = [(s["kalem"], s["adet"]) for s in s_ if not s["kalem"].startswith("Toplam")]
    assert [(s["kalem"], s["adet"]) for s in C["form"]["liste"]] == motor and len(motor) == B["satir"]
    assert next(s["kg"] for s in s_ if s["kalem"].startswith("Toplam")) == B["celik_kg"]
    assert all(s["kalem"] == "Sandviç panel (sacı kalın)" for s in s_ if s["kalem"].startswith("Sandviç panel") and "kapa" not in s["kalem"])


def test_maliyet(C):
    """30 Aralık 2026 CRM görüntüsüyle maliyet (kâr ve KDV yok); bütün satırlar fiyatlı."""
    L, D = teklif.proje_fiyat_uygula(C["liste"], fiyatla.istisnali_defter_sec(str(KOK / G["crm"]), str(KOK / G["istisna"])),
                                     teklif.proje_fiyat_oku(KOK / G["proje_fiyat"]), "celik")
    o = fiyatla.fiyatla(L, D, "celik", True)["ozet"]
    assert (o["toplam"], o["fiyatli"], o["satir"]) == (B["maliyet"], B["satir"], B["satir"])
    assert not o["fiyatsiz"] and o["gruplar"] == B["gruplar"]
    assert C["form"]["fiyat"] == {"tutar": B["tutar"], "kdv_orani": 0}


def test_uc_sayfa_hedefle_ayni(C):
    """Form, kat planı, dört görünüş; malzeme listesi yok: her sayfanın metni ve iki çizimin pikselleri onaylı PDF ile aynı."""
    with pymupdf.open(C["pdf"]) as d:
        assert d.page_count == B["sayfa"] == 3
        metin = [" ".join(p.get_text(flags=BAYRAK).split()) for p in d]
        plan, gorunus = (piksel(d.extract_image(d[i].get_images()[0][0])["image"]) for i in (1, 2))
    for i, (bugun, hedef) in enumerate(zip(metin, B["sayfa_metni"], strict=True), 1):
        assert bugun == hedef, f"{i}. sayfanın metni değişti"
    assert plan == B["plan"], "kat planı sayfası değişti"
    assert gorunus == B["gorunus"], "görünüş sayfası değişti"
