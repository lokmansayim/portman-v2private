"""D-294 · Lüksban 115 m² tek kat çelik ev (TK-30 r10): dört omuz kırma çatı, dış duvar 140, çift kat alçıpan, sacı kalın sandviç panel, sac saçak,
900.000 TL (hedef örnek; D-28 madde 2 ve 3, D-183 madde 4). 3. sayfası perspektif, çatı planı ve dört görünüş olan ilk onaylı form (D-293).

Lokman, 31 Aralık 2026 13:08:25 UTC, kart "Onaylayın: 115 m2 plan ve 900.000 TL'lik teklif formu bayiye gitsin mi?" → "Onaylıyorum, 900.000 TL".
3. sayfanın biçimi: 12:54:49 UTC "supersin bu formatı kural haline gedir kodlar calude.md github ne varsa yaz". Zincir TK-29'un testiyle aynıdır:
Yapı Tanımı → Motor (liste, görünüş, IFC) → fiyat → form. Perspektif sayfası küçük boyda çizilir (`KUCUK`) ve eşikle kıyaslanır: ışık toplamı
işlemciye göre son bitte ayrışır. Hedef yalnız Lokman'ın onayıyla yeniden dondurulur (D-02): `python testler/test_teklif_formu_tk30_r10.py <png>`."""
from __future__ import annotations

import functools
import hashlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import pymupdf
import pytest
from PIL import Image

KOK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(KOK), str(KOK / "testler")]
from araclar import fiyatla, teklif, teklif_metraj  # noqa: E402
from motor.genel import perspektif_golgeli as pg, uret  # noqa: E402
from test_teklif_formu_tk26_r04 import BAYRAK, oku, piksel  # noqa: E402

KLASOR = KOK / "testler" / "teklif_formu" / "TK30_r10"
HEDEF = json.loads((KLASOR / "TK30_r10_beklenen.json").read_text(encoding="utf-8")) if (KLASOR / "TK30_r10_beklenen.json").exists() else {}
G, B = HEDEF.get("girdi"), HEDEF.get("beklenen")
SAYFA3 = KLASOR / "sayfa3.png"
KUCUK = dict(dpi=70, en=640, gok=20, gunes=4)
ORTALAMA_FARK, FARKLI_PIKSEL = 0.05, 0.0005          # 0–255 basamağında ortalama fark; 40 basamaktan çok ayrılan piksellerin payı


def motor_kos(d: Path) -> dict:
    """Onaylı klasörün düzeni: tanım kökte, Motor koşusu `motor/`'da."""
    m = uret.uret(Path(shutil.copy(KLASOR / "TK30_r10.json", d)), d / "motor", revizyon=10, perspektif=False, bayi=False)
    assert m["passed"], m
    uret.matplotlib_sabitle()
    return json.loads((d / "TK30_r10.json").read_text(encoding="utf-8"))


def fark(a, b) -> tuple[float, float]:
    x, y = (np.asarray(Image.open(p).convert("RGB")).astype(int) for p in (a, b))
    assert x.shape == y.shape
    f = np.abs(x - y)
    return float(f.mean()), float((f.max(-1) > 40).mean())


@pytest.fixture(scope="module")
def C(tmp_path_factory):
    d = tmp_path_factory.mktemp("tk30_r10")
    (d / "teklif").mkdir()
    girdi = Path(shutil.copy(KOK / G["form_girdisi"], d / "teklif"))
    tanim = motor_kos(d)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(pg, "sayfa", functools.partial(pg.sayfa, **KUCUK))
        assert teklif_metraj.main([str(girdi), str(d / "form"), "--tarih", G["tarih"]]) == 0
    return {"form": oku(G["form_girdisi"]), "pdf": next((d / "form").glob("*.pdf")), "tanim": tanim, "ifc": d / "motor" / "TK30.ifc",
            "liste": json.loads((d / "motor" / "TK30_yukleme.json").read_text(encoding="utf-8"))}


def test_hedef_onayli():
    assert HEDEF["karar"] == "D-294" and (KOK / "KARARLAR" / "D-294.md").exists() and (KOK / "KARARLAR" / "D-293.md").exists()
    assert HEDEF["onay"]["zaman"] == "2026-12-31T13:08:25Z" and HEDEF["onay"]["soz"] == "Onaylıyorum, 900.000 TL"


def test_girdiler_onayli_setle_ayni():
    for yol, iz in HEDEF["set"]["izler"].items():
        assert hashlib.sha256((KOK / yol).read_bytes()).hexdigest() == iz, yol


def test_formdaki_liste_motorun_listesi(C):
    s_ = C["liste"]["satirlar"]
    motor = [(s["kalem"], s["adet"]) for s in s_ if not s["kalem"].startswith("Toplam")]
    assert [(s["kalem"], s["adet"]) for s in C["form"]["liste"]] == motor and len(motor) == B["satir"]
    assert next(s["kg"] for s in s_ if s["kalem"].startswith("Toplam")) == B["celik_kg"]
    adet = dict(motor)                                                                              # "Saçaklar: Sac - Antrasit Gri olacak" (12:56:00 UTC)
    assert (adet["Saçak sacı (30'luk)"], adet["Geniş saçak omegası (180 × 2500)"], adet["Saçak omegası"]) == (21, 15, 6) and "Saçaklar için Boardex" not in adet


def test_maliyet(C):
    """30 Aralık 2026 CRM görüntüsüyle maliyet (kâr ve KDV yok); bütün satırlar fiyatlı."""
    L, D = teklif.proje_fiyat_uygula(C["liste"], fiyatla.istisnali_defter_sec(str(KOK / G["crm"]), str(KOK / G["istisna"])),
                                     teklif.proje_fiyat_oku(KOK / G["proje_fiyat"]), "celik")
    o = fiyatla.fiyatla(L, D, "celik", True)["ozet"]
    assert (o["toplam"], o["fiyatli"], o["satir"]) == (B["maliyet"], B["satir"], B["satir"])
    assert not o["fiyatsiz"] and o["gruplar"] == B["gruplar"]
    assert C["form"]["fiyat"] == {"tutar": B["tutar"], "kdv_orani": 0}


def test_uc_sayfa_hedefle_ayni(C):
    """Form, kat planı, perspektifli 3. sayfa: metin ve kat planının pikselleri onaylı PDF ile aynı; 3. sayfa eşikle. Girdi perspektif yazmaz: kuraldan."""
    assert "perspektif" not in C["form"]["cizim"]
    with pymupdf.open(C["pdf"]) as d:
        assert d.page_count == B["sayfa"] == 3
        metin = [" ".join(p.get_text(flags=BAYRAK).split()) for p in d]
        plan, ucuncu = (d.extract_image(d[i].get_images()[0][0])["image"] for i in (1, 2))
    for i, (bugun, hedef) in enumerate(zip(metin, B["sayfa_metni"], strict=True), 1):
        assert bugun == hedef, f"{i}. sayfanın metni değişti"
    assert piksel(plan) == B["plan"], "kat planı sayfası değişti"
    ort, pay = fark(io.BytesIO(ucuncu), SAYFA3)
    assert ort < ORTALAMA_FARK and pay < FARKLI_PIKSEL, f"3. sayfa hedeften ayrıldı: ortalama {ort:.3f}, farklı piksel %{pay * 100:.3f}"


@pytest.mark.parametrize("bozuk", ["aci", "pencere_rengi", "kaplama"])
def test_ucuncu_sayfa_bozulmayi_yakalar(C, tmp_path, bozuk):
    """Eşik gevşek değil: bakış açısı 2° dönse, pencere beyaz olsa ya da hadve silinse test kırmızıdır."""
    t, ek = json.loads(json.dumps(C["tanim"])), {}
    if bozuk == "aci":
        ek = {"az": pg.G["bakis"]["yer"] + 2}
    elif bozuk == "pencere_rengi":
        t["teknik_ozellikler"].pop("Pencere rengi")
    else:
        t["cati"]["kaplama"] = "osb_kiremit"
    ort, pay = fark(pg.sayfa(t, C["ifc"], tmp_path / "s.png", **{**KUCUK, **ek}), SAYFA3)
    assert ort >= ORTALAMA_FARK or pay >= FARKLI_PIKSEL, (ort, pay)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as g:
        print(pg.sayfa(motor_kos(Path(g)), Path(g) / "motor" / "TK30.ifc", Path(sys.argv[1]), **KUCUK))
