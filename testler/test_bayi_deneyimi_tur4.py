"""WhatsApp bayi deneyimi tur 4 (BK-94, D-185): müşteri adı plan mesajında ve PDF başlığında.

Canlı deneme 29 Kasım 2026 (v2026.11.29, S06): "Ahmet Yılmaz için 2+1 80 m2 prefabrik" → öncelik → plan; ad İş Emri'ne ve PDF'in
içine giriyordu, WhatsApp mesajında ve PDF'in altındaki başlıkta yoktu. Lokman kartı 29 Kasım 11:58:36 UTC "Müşteri adı plan
mesajında"; biçim "PA-16 seçildi (müşteri: Ahmet Yılmaz)". Ad yoksa metin bugünkü gibi. LLM yok, Postgres yok.
"""
from __future__ import annotations
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "kanal"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from beyin import karar as K  # noqa: E402
from test_celik_revizyon_karar import Sohbet  # noqa: E402
from test_bk29_revizyon_reddi import KABUL  # noqa: E402

HAZIR = "Ön onay planınız hazır; plan görseli ve PDF ektedir."


@pytest.fixture
def s(tmp_path) -> Sohbet:
    return Sohbet(tmp_path, kabul=KABUL)


def _s06(s, ad="Ahmet Yılmaz"):
    s.yaz(f"{ad} için 2+1 80 m2 prefabrik", niyet="yeni_talep", musteri={"ad": ad}, oda_programi="2+1", alan_m2=80, yapi_tipi="prefabrik")
    s.yaz("fark etmez", niyet="soru")
    return s.yaz("PA-04", niyet="yeni_talep", katalog_kodu="PA04")


def test_s06_ad_plan_mesajinda_ve_pdf_basliginda(s):
    k = _s06(s)
    assert k.eylem == "is_emri"
    assert k.mesaj == f"PA-04 seçildi (müşteri: Ahmet Yılmaz). {HAZIR}"
    assert k.is_emri["talep"]["metin"] == "PA-04 seçildi (müşteri: Ahmet Yılmaz)"       # worker PDF başlığı bu metni yazar
    assert k.is_emri["talep"]["musteri_adi"] == "Ahmet Yılmaz"


def test_revizyonda_ad_kalir(s):
    _s06(s)
    k = s.yaz("mutfak penceresi 120x120 olsun", niyet="revizyon", pencereler=[{"mahal": "mutfak", "olcu": "120x120", "islem": "degistir"}])
    assert k.eylem == "is_emri" and k.revizyon == 2
    assert k.mesaj.startswith("PA-04 r02 (müşteri: Ahmet Yılmaz). Değişiklik: ")


def test_adsiz_talep_metni_ayni(s):
    s.yaz("2+1 80 m2 prefabrik", niyet="yeni_talep", oda_programi="2+1", alan_m2=80, yapi_tipi="prefabrik")
    s.yaz("fark etmez", niyet="soru")
    k = s.yaz("PA-04", niyet="yeni_talep", katalog_kodu="PA04")
    assert k.mesaj == f"PA-04 seçildi. {HAZIR}"
    assert k.is_emri["talep"]["metin"] == "PA-04 seçildi"


def test_ada_karisan_numara_maskeli():
    assert K._musteri_adi({"talep": {"musteri_adi": "Ahmet  Yılmaz 05321234567"}}) == "Ahmet Yılmaz …"
    assert K._musteri_adi({"talep": {"musteri_adi": ""}}) == "" and K._musteri_adi({}) == ""


def test_celik_planda_ad_ve_adsiz(tmp_path):
    s = Sohbet(tmp_path / "a")
    k = s.yaz("Ç8801 Ahmet Yılmaz için", katalog_kodu="Ç8801", yapi_turu="celik", musteri={"ad": "Ahmet Yılmaz"})
    assert k.eylem == "is_emri", k.mesaj
    bas = k.mesaj.split(". ")[0]
    assert bas.endswith("(müşteri: Ahmet Yılmaz)") and k.mesaj.endswith(HAZIR), k.mesaj
    assert "(müşteri: Ahmet Yılmaz)" in k.is_emri["talep"]["metin"]
    s2 = Sohbet(tmp_path / "b")
    k2 = s2.yaz("Ç8801", katalog_kodu="Ç8801", yapi_turu="celik")
    assert "müşteri" not in k2.mesaj and k2.mesaj.replace(" (müşteri: Ahmet Yılmaz)", "") == k2.mesaj
    assert k.mesaj.replace(" (müşteri: Ahmet Yılmaz)", "") == k2.mesaj
