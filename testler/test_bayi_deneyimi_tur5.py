"""WhatsApp bayi deneyimi tur 5 (BK-94, D-188): prefabrik talepte yazılan çatı kaplaması bayiye söylenir.

Canlı deneme 29 Kasım 2026 (v2026.11.29b, S14): "4+1 120 m2 prefabrik kiremit çatı" → plan geldi, kiremit sözü cevapta yoktu. Lokman kartı
30 Kasım 2026 20:41:10 UTC "Çelikteki üç cümle": plan modelin kendi çatı kaplamasıyla çizilir, söz talebe yazılır, bayiye D-106'nın üç
cümlesi gider. Soru, olumsuz cümle ve modelin kendi kaplaması söylenmez. LLM yok, Postgres yok.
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
UC_CUMLE = ("Mesajınızda çatı kaplaması yazdınız. Planı modelin kendi çatı kaplamasıyla çizdim. "
            "Yazdığınız kaplamayı talebe yazdım. ")


@pytest.fixture
def s(tmp_path) -> Sohbet:
    return Sohbet(tmp_path, kabul=KABUL)


def _plan(s, metin, **llm):
    s.yaz(metin, niyet="yeni_talep", oda_programi="2+1", alan_m2=80, yapi_tipi="prefabrik", **llm)
    s.yaz("fark etmez", niyet="soru")
    return s.yaz("PA-04", niyet="yeni_talep", katalog_kodu="PA04")


def test_metin_karttaki_uc_cumle():
    assert K.YAZILAN_KAPLAMA_NOTU == UC_CUMLE


def test_s14_kiremit_llm_bos_okudu(s):
    k = _plan(s, "2+1 80 m2 prefabrik kiremit çatı")
    assert k.eylem == "is_emri"
    assert k.mesaj == f"PA-04 seçildi. {UC_CUMLE}{HAZIR}"
    assert "2+1 80 m2 prefabrik kiremit çatı" in k.is_emri["ozel_istekler"]          # "talebe yazdım" doğru
    assert k.is_emri["talep"]["metin"] == "PA-04 seçildi"                            # PDF başlığı aynı


def test_llm_ozellik_satirina_yazdi_kopya_yok(s):
    k = _plan(s, "2+1 80 m2 prefabrik, çatı kiremit olsun", bina_ozellikleri={"Çatı Kaplaması": "kiremit"})
    assert k.mesaj == f"PA-04 seçildi. {UC_CUMLE}{HAZIR}"
    assert not any("kiremit" in str(x) for x in k.is_emri["ozel_istekler"])        # söz özellik satırında zaten var
    assert k.is_emri["bina_ozellikleri"].get("Çatı Kaplaması") == "kiremit"


def test_musteri_adiyla_birlikte(s):
    k = _plan(s, "Ali Veli için 2+1 80 m2 prefabrik shingle çatı", musteri={"ad": "Ali Veli"})
    assert k.mesaj == f"PA-04 seçildi (müşteri: Ali Veli). {UC_CUMLE}{HAZIR}"


@pytest.mark.parametrize("metin", [
    "2+1 80 m2 prefabrik trapez sac çatı",          # modelin kendi kaplaması (D-74 standardı)
    "2+1 80 m2 prefabrik. Kiremit çatı olur mu?",   # soru
    "2+1 80 m2 prefabrik, kiremit olmasın",         # olumsuz
    "2+1 80 m2 prefabrik",                          # kaplama yok
    "2+1 80 m2 prefabrik, dış cephe trapez sac",    # çatı değil
])
def test_not_yok(s, metin):
    k = _plan(s, metin)
    assert k.mesaj == f"PA-04 seçildi. {HAZIR}"


def test_revizyonda_not_tekrarlanmaz(s):
    _plan(s, "2+1 80 m2 prefabrik kiremit çatı")
    k = s.yaz("mutfak penceresi 120x120 olsun", niyet="revizyon", pencereler=[{"mahal": "mutfak", "olcu": "120x120", "islem": "degistir"}])
    assert k.eylem == "is_emri" and k.revizyon == 2
    assert "Mesajınızda çatı kaplaması" not in k.mesaj


def test_kaplama_anahtari():
    assert K._kaplama_anahtari("") == "trapez_sac"
    assert K._kaplama_anahtari("Trapez Saç") == "trapez_sac"
    assert K._kaplama_anahtari("OSB + Nem Bariyeri + Trapez Saç") == "osb_trapez"
    assert K._kaplama_anahtari("Kiremit Desen Sac + OSB + Nem Bariyeri") == "osb_kiremit"
    assert K._kaplama_anahtari("Tek Kat Panel") == "tek_kat_panel"
    assert K._kaplama_anahtari("Sandviç Panel") == "sandvic_panel"
    assert K._kaplama_anahtari("Shingle + OSB + Membran") == "osb_shingle"
