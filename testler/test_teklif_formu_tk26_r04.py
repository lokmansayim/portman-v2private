"""D-287 · Hüma Çelik 117 m² tek kat çelik ev (TK-26 r04) iki teklif formu: sandviç panel 825.000 TL, metal kiremit 840.000 TL (hedef örnek;
D-28 madde 2 ve 3, D-183 madde 4). Çelik teklif formunun ilk onaylı örneği.

Lokman, 29 Aralık 2026 09:06:01 UTC, kart "Hüma 117 m² için iki teklif formunu onaylıyor musunuz?" → "Onaylıyorum".
Zincirin tamamı depodaki kodla koşar: Yapı Tanımı → Motor (liste, görünüş) → fiyat → form. Girdiler onaylı setin bayt bayt kopyasıdır.
Kod, kural kitabı, eşleme ya da Motor bu teklifi değiştirirse test kırmızıdır; hedef yalnız Lokman'ın onayıyla yeniden dondurulur (D-02).
Kural satırı ve mühür (M-NN) eklenmedi: Lokman "mühürle" ve "kurala girsin" demedi."""
from __future__ import annotations

import datetime
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from araclar import fiyatla, teklif, teklif_metraj  # noqa: E402
from motor.genel import uret  # noqa: E402

HEDEF = json.loads((KOK / "testler" / "teklif_formu" / "TK26_r04" / "TK26_r04_beklenen.json").read_text(encoding="utf-8"))
BAYRAK = pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES
oku = lambda yol: json.loads((KOK / yol).read_text(encoding="utf-8"))      # noqa: E731


def piksel(ham: bytes) -> dict:
    """Resmin pikselleri (PNG sıkıştırması ortama göre değişir, pikseller değişmez)."""
    with Image.open(io.BytesIO(ham)) as r:
        r = r.convert("RGB")
        return {"boyut": list(r.size), "piksel_sha256": hashlib.sha256(r.tobytes()).hexdigest()}


def formun_defteri(g: dict) -> dict:
    """CRM görüntüsü + ayın istisnası, formun kendi tarihinde. Tarih verilmezse bugün sayılır; istisna ay bitince durur (D-120, D-194)
    ve kapanmış formun maliyeti yeni yılda hesaplanamaz."""
    gun = datetime.datetime.strptime(g["tarih"], "%d.%m.%Y").date()
    return fiyatla.istisnali_defter_sec(str(KOK / g["crm"]), str(KOK / g["istisna"]), gun)


@pytest.fixture(scope="module", params=("sandvic", "kiremit"))
def C(request, tmp_path_factory):
    """Onaylı klasörün düzeni geçici klasörde kurulur; görünüş ve liste Motor'dan, form komuttan çıkar."""
    ad, d = request.param, tmp_path_factory.mktemp(f"tk26_{request.param}")
    g = HEDEF["girdi"][ad]
    (d / "teklif").mkdir()
    tanim = Path(shutil.copy(KOK / g["tanim"], d))
    girdi = Path(shutil.copy(KOK / g["form_girdisi"], d / "teklif"))
    m = uret.uret(tanim, d / ad, revizyon=4, perspektif=False, bayi=False)
    assert m["passed"], m
    assert teklif_metraj.main([str(girdi), str(d / "form"), "--tarih", HEDEF["girdi"]["tarih"]]) == 0
    return {"g": g, "B": HEDEF["beklenen"][ad], "form": oku(g["form_girdisi"]), "pdf": next((d / "form").glob("*.pdf")),
            "liste": json.loads((d / ad / "TK26_yukleme.json").read_text(encoding="utf-8"))}


def test_hedef_onayli():
    assert HEDEF["karar"] == "D-287" and (KOK / "KARARLAR" / "D-287.md").exists()
    assert HEDEF["onay"]["zaman"] == "2026-12-29T09:06:01Z" and HEDEF["onay"]["soz"] == "Onaylıyorum"


def test_girdiler_onayli_setle_ayni():
    for yol, iz in HEDEF["set"]["izler"].items():
        assert hashlib.sha256((KOK / yol).read_bytes()).hexdigest() == iz, yol


def test_formdaki_liste_motorun_listesi(C):
    """Formun Ek-1'i Motor'un yükleme listesidir: aynı satırlar, aynı sıra, aynı adet (toplam satırı yazılmaz)."""
    motor = [(s["kalem"], s["adet"]) for s in C["liste"]["satirlar"] if not s["kalem"].startswith("Toplam")]
    assert [(s["kalem"], s["adet"]) for s in C["form"]["liste"]] == motor and len(motor) == C["B"]["satir"]


def test_maliyet(C):
    """29 Aralık 2026 CRM görüntüsüyle maliyet (kâr ve KDV yok); bütün satırlar fiyatlı."""
    G = HEDEF["girdi"]
    L, D = teklif.proje_fiyat_uygula(C["liste"], formun_defteri(G), teklif.proje_fiyat_oku(KOK / C["g"]["proje_fiyat"]), "celik")
    o = fiyatla.fiyatla(L, D, "celik", True)["ozet"]
    assert (o["toplam"], o["fiyatli"], o["satir"]) == (C["B"]["maliyet"], C["B"]["satir"], C["B"]["satir"])
    assert not o["fiyatsiz"] and o["gruplar"] == C["B"]["gruplar"]
    assert C["form"]["fiyat"] == {"tutar": C["B"]["tutar"], "kdv_orani": 0}


def test_bes_sayfa_hedefle_ayni(C):
    """Form, kat planı, dört görünüş, Ek-1 (2 sayfa): her sayfanın metni ve görünüşlerin pikselleri onaylı PDF ile aynı.
    Kat planının çizimi de aynı; yazı tipi Motor'un kat planı resmininki (onaylı PDF'te ortamın yazı tipiydi, D-287)."""
    with pymupdf.open(C["pdf"]) as d:
        assert d.page_count == C["B"]["sayfa"] == 5
        metin = [" ".join(p.get_text(flags=BAYRAK).split()) for p in d]
        plan, gorunus = (piksel(d.extract_image(d[i].get_images()[0][0])["image"]) for i in (1, 2))
    for i, (bugun, hedef) in enumerate(zip(metin, C["B"]["sayfa_metni"]), 1):
        assert bugun == hedef, f"{i}. sayfanın metni değişti"
    assert plan == C["B"]["plan"], "kat planı sayfası değişti"
    assert gorunus == C["B"]["gorunus"], "görünüş sayfası değişti"
    assert "Statik rapor ücretlidir." in metin[0] and "TL" not in metin[3] + metin[4]
