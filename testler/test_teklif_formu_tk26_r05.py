"""D-288 · Hüma Çelik 117 m² tek kat çelik ev (TK-26 r05): bacanın yeri değişti, iki teklif formu yenilendi (hedef örnek; D-28 madde 2 ve 3,
D-183 madde 4). Bayiye giden geçerli formlar bunlardır; r04 (D-287) eski revizyondur, hedefi kodun gerilemesi için durur.

Lokman, 29 Aralık 2026 13:15:52 UTC, eskizde ikinci seçeneğin bacasına: "doğrusu bu". 13:19:46 UTC, kart "Bacanın yeni yerini ve yenilenen iki
teklif formunu onaylıyor musunuz?" → "Onaylıyorum".
Zincir r04'ün testiyle aynıdır: Yapı Tanımı → Motor (liste, görünüş) → fiyat → form. Hedef yalnız Lokman'ın onayıyla yeniden dondurulur (D-02)."""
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
from motor.genel import cati_genel, karkas, makas, uret, yapi  # noqa: E402
from test_teklif_formu_tk26_r04 import BAYRAK, oku, piksel  # noqa: E402

HEDEF = json.loads((KOK / "testler" / "teklif_formu" / "TK26_r05" / "TK26_r05_beklenen.json").read_text(encoding="utf-8"))
AD = ("sandvic", "kiremit")


@pytest.fixture(scope="module", params=AD)
def C(request, tmp_path_factory):
    """Onaylı klasörün düzeni geçici klasörde kurulur; görünüş ve liste Motor'dan, form komuttan çıkar."""
    ad, d = request.param, tmp_path_factory.mktemp(f"tk26_r05_{request.param}")
    g = HEDEF["girdi"][ad]
    (d / "teklif").mkdir()
    tanim = Path(shutil.copy(KOK / g["tanim"], d))
    girdi = Path(shutil.copy(KOK / g["form_girdisi"], d / "teklif"))
    m = uret.uret(tanim, d / ad, revizyon=5, perspektif=False, bayi=False)
    assert m["passed"], m
    assert teklif_metraj.main([str(girdi), str(d / "form"), "--tarih", HEDEF["girdi"]["tarih"]]) == 0
    return {"g": g, "B": HEDEF["beklenen"][ad], "form": oku(g["form_girdisi"]), "pdf": next((d / "form").glob("*.pdf")),
            "liste": json.loads((d / ad / "TK26_yukleme.json").read_text(encoding="utf-8"))}


def test_hedef_onayli():
    assert HEDEF["karar"] == "D-288" and (KOK / "KARARLAR" / "D-288.md").exists()
    assert HEDEF["onay"]["zaman"] == "2026-12-29T13:19:46Z" and HEDEF["onay"]["soz"] == "Onaylıyorum"


def test_girdiler_onayli_setle_ayni():
    for yol, iz in HEDEF["set"]["izler"].items():
        assert hashlib.sha256((KOK / yol).read_bytes()).hexdigest() == iz, yol


baca = lambda t: next(w for w in t["duvarlar"] if w["sinif"] == "baca")       # noqa: E731


@pytest.mark.parametrize("ad", AD)
def test_r04ten_yalniz_bacanin_yeri_farkli(ad):
    """Tanımda bacanın kutusu ve notu dışında fark yok; listede fark kayıtlı satırlardadır; satış tutarı aynı."""
    eski, yeni = (oku(f"testler/teklif_formu/TK26_r0{n}/TK26_{ad}.json") for n in (4, 5))
    assert [baca(eski)["kutu"], baca(yeni)["kutu"]] == HEDEF["r04_farki"]["baca_kutusu"]
    for t in (eski, yeni):
        baca(t).pop("kutu"), baca(t).pop("not")
    assert eski == yeni
    a, b = (oku(f"testler/teklif_formu/TK26_r0{n}/teklif/girdi_{ad}.json") for n in (4, 5))
    fark = [[x["kalem"], x["olcu"], y["olcu"], x["adet"], y["adet"]] for x, y in zip(a["liste"], b["liste"], strict=True) if x != y]
    assert fark == HEDEF["r04_farki"]["liste"] and a["fiyat"] == b["fiyat"]


def test_baca_makaslarin_arasinda():
    """Hiçbir makas bacaya değmez ("bacaya denk gelen makası kaldırma"); baca sağ dış duvarın iç yüzüne dayalıdır."""
    t = oku(HEDEF["girdi"]["sandvic"]["tanim"])
    k = karkas.oku(karkas.KURAL)
    x0, y0, x1, y1 = baca(t)["kutu"]
    m = makas.makaslar(t, cati_genel.cati_kur(t["cati"]), yapi.kur(t), k)["makaslar"]
    yari = k["makas"]["deger"]["kalinlik_cm"] / 2
    degen = [x for x in m if x["eksen"] and (lambda a, b, c, d: a - yari < x["konum"] < b + yari and x["s"][0] < d and x["s"][1] > c)(
        *((y0, y1, x0, x1) if x["eksen"] == "x" else (x0, x1, y0, y1)))]
    assert len(m) == 18 and degen == []
    assert any(w["sinif"] == "dis" and w["kutu"][0] == x1 and w["kutu"][1] <= y0 and w["kutu"][3] >= y1 for w in yapi.kur(t)["duvarlar"])


def test_formdaki_liste_motorun_listesi(C):
    """Formun Ek-1'i Motor'un yükleme listesidir: aynı satırlar, aynı sıra, aynı adet (toplam satırı yazılmaz)."""
    motor = [(s["kalem"], s["adet"]) for s in C["liste"]["satirlar"] if not s["kalem"].startswith("Toplam")]
    assert [(s["kalem"], s["adet"]) for s in C["form"]["liste"]] == motor and len(motor) == C["B"]["satir"]


def test_maliyet(C):
    """29 Aralık 2026 CRM görüntüsüyle maliyet (kâr ve KDV yok); bütün satırlar fiyatlı."""
    G = HEDEF["girdi"]
    L, D = teklif.proje_fiyat_uygula(C["liste"], fiyatla.istisnali_defter_sec(str(KOK / G["crm"]), str(KOK / G["istisna"])),
                                     teklif.proje_fiyat_oku(KOK / C["g"]["proje_fiyat"]), "celik")
    o = fiyatla.fiyatla(L, D, "celik", True)["ozet"]
    assert (o["toplam"], o["fiyatli"], o["satir"]) == (C["B"]["maliyet"], C["B"]["satir"], C["B"]["satir"])
    assert not o["fiyatsiz"] and o["gruplar"] == C["B"]["gruplar"]
    assert C["form"]["fiyat"] == {"tutar": C["B"]["tutar"], "kdv_orani": 0}


def test_bes_sayfa_hedefle_ayni(C):
    """Form, kat planı, dört görünüş, Ek-1 (2 sayfa): her sayfanın metni ve iki çizimin pikselleri onaylı PDF ile aynı."""
    with pymupdf.open(C["pdf"]) as d:
        assert d.page_count == C["B"]["sayfa"] == 5
        metin = [" ".join(p.get_text(flags=BAYRAK).split()) for p in d]
        plan, gorunus = (piksel(d.extract_image(d[i].get_images()[0][0])["image"]) for i in (1, 2))
    for i, (bugun, hedef) in enumerate(zip(metin, C["B"]["sayfa_metni"], strict=True), 1):
        assert bugun == hedef, f"{i}. sayfanın metni değişti"
    assert plan == C["B"]["plan"], "kat planı sayfası değişti"
    assert gorunus == C["B"]["gorunus"], "görünüş sayfası değişti"
