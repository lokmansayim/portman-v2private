"""WhatsApp bayi deneyimi tur 2 (28 Kasım 2026; canlı v2026.11.28, 15 muhtemel bayi talebi; PF WhatsApp_Bayi_Deneyimi/). D-172, BK-93.

Lokman, kart 28 Kasım 2026 21:12:17 UTC "Görseldeki altı yeni bayi metni olsun mu?" → "Altısı da olsun":
1. m² yazılı, ±%10 içinde plan yok (S04 35 m² 1+1, S14 120 m² 4+1): dış ölçü sorulmaz; aynı oda programının en yakın planları, yoksa iletilir.
2. Selamla başlayan talebe selam (S01).
3. "Bu planı müşteriye gönderebilir miyim?" cevaplanır (S09).
4. Konteyner isteğine Portman'ın çizdiği yapılar söylenir (S11).
5. Yapı tipi yazılmamış iki katlı talep ilk cevapta iletilir (S12).
6. Seçenek mesajında puan, "katalog", "Kurallardan geçen" ve "hedef 3" yok (S01, S03, S06; pano 205).
LLM yok, Postgres yok: `karar_ver` elle kurulmuş `Talep`lerle sürülür.
"""
from __future__ import annotations
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "kanal"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from beyin import karar as K, secenek as SC  # noqa: E402
from test_celik_revizyon_karar import Sohbet  # noqa: E402
from test_bk29_revizyon_reddi import KABUL  # noqa: E402
from test_bk29_pencere_sorulari import _plan  # noqa: E402

HAVUZ = KABUL | {"PA13", "PA27", "PA29", "PA39"}
ILET = "Talebinizi PortatifEv'e iletiyorum; size dönüş yapılacak."


@pytest.fixture
def s(tmp_path) -> Sohbet:
    return Sohbet(tmp_path, kabul=KABUL)


@pytest.fixture
def h(tmp_path) -> Sohbet:
    return Sohbet(tmp_path / "h", kabul=HAVUZ)


# ── 1. m² yazılı, tam uyan plan yok ───────────────────────────────────────────────────────────────────────────────────────

def test_m2_en_yakin_tek_plan(h):
    k = h.yaz("4+1 120 m2 prefabrik kiremit çatı", yapi_turu="prefabrik", oda_programi="4+1", alan_m2=120)
    assert k.eylem == "secenek" and k.soru_alani == "secenek"
    assert k.mesaj.startswith("120 m² civarı 4+1 için tam uyan plan yok. En yakın 4+1 plan aşağıda.\n\n1. PA-13 · 143 m² (")
    assert [b["baslik"] for b in k.butonlar] == ["1. PA-13"] and "Dış ölçü" not in k.mesaj


def test_m2_en_yakin_uc_plan_oncelik_sorulmaz(h):
    k = h.yaz("1+1 30 metrekare küçük bir ev", oda_programi="1+1", alan_m2=30)
    assert k.eylem == "secenek"
    assert k.mesaj.startswith("30 m² civarı 1+1 için tam uyan plan yok. En yakın 1+1 planlar aşağıda.")
    assert [a["kod"] for a in h.k.d["secenek_seti"]["adaylar"]] == ["PA39", "PA29", "PA27"]
    k = h.dugme(k.butonlar[0]["id"])
    assert k.eylem == "is_emri"


def test_m2_aday_yoksa_iletilir_dis_olcu_sorulmaz(s):
    k = s.yaz("1+1 35 metrekare küçük bir ev", oda_programi="1+1", alan_m2=35)
    assert k.eylem == "yonlendir" and k.mesaj == "35 m² 1+1 için hazır planımız yok. " + ILET


def test_m2_yuzde_elliden_uzak_plan_sunulmaz(h):
    k = h.yaz("4+1 60 m2 prefabrik", yapi_turu="prefabrik", oda_programi="4+1", alan_m2=60)
    assert k.eylem == "yonlendir" and "hazır planımız yok" in k.mesaj


def test_tam_uyan_plan_varken_bugunku_set(s):
    k = s.yaz("2+1 85 m2 prefabrik", yapi_turu="prefabrik", oda_programi="2+1", alan_m2=85)
    assert (k.eylem, k.soru_alani) == ("sor", "oncelik")


# ── 2. selam ──────────────────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("metin, on", [("Selamün aleyküm hocam müşterim 2+1 prefabrik istiyor 70 metre civarı", "Aleyküm selam. "),
                                       ("Merhaba 2+1 prefabrik 70 m2", "Merhaba. "),
                                       ("Selam abi 2+1 prefabrik 70 m2", "Merhaba. ")])
def test_selamla_baslayan_talep(s, metin, on):
    k = s.yaz(metin, yapi_turu="prefabrik", oda_programi="2+1", alan_m2=70)
    assert k.mesaj.startswith(on + "Sıralamada ne öne çıksın")


def test_selam_yalniz_ilk_mesajda(s):
    _plan(s, "PA04")
    k = s.yaz("Merhaba hocam teşekkürler", niyet="diger")
    assert not k.mesaj.startswith("Merhaba. ")
    k = s.yaz("Merhaba hocam teklif ne zaman gelir", niyet="soru")
    assert k.mesaj.startswith("Planınız (")


def test_selamsiz_talep_bugunku_gibi(s):
    k = s.yaz("2+1 prefabrik 70 m2", yapi_turu="prefabrik", oda_programi="2+1", alan_m2=70)
    assert k.mesaj.startswith("Sıralamada ne öne çıksın")


# ── 3. müşteriye gönderme ─────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("metin", ["bu planı müşteriye gönderebilir miyim", "Müşteriye atayım mı?", "müşterimle paylaşabilir miyiz",
                                   "planı müşteriye iletebilir miyim?"])
def test_musteriye_gonderme_sorusu(s, metin):
    _plan(s, "PA04")
    no = s.plan["is_emri_no"]
    k = s.yaz(metin, niyet="soru")
    assert k.eylem == "cevapla" and k.mesaj == ("Evet, plan görselini ve PDF'i müşterinize gönderebilirsiniz. PDF'te \"TASLAK\" yazar. "
                                                f"Planınız ({no} r01) onayınızı bekliyor.")
    assert s.k.d["asama"] == "onay_bekliyor"


@pytest.mark.parametrize("metin", ["müşteriye gönderdim", "müşteri gönderin dedi", "müşteri onayladı"])
def test_bildirim_soru_degil(metin):
    assert not K._musteriye_gonderme_sorusu(metin)


# ── 4. konteyner ──────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_konteyner(s):
    k = s.yaz("konteyner ev istiyorum")
    assert k.mesaj == ("Konteyner ev planı çizmiyorum. Tek katlı prefabrik ya da çelik ev planı çizebilirim. "
                       "Kaç oda istiyorsunuz? (örn. 2+1, 3+1, tek oda)")


# ── 5. iki katlı, yapı tipi yok ───────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("metin, alan", [("iki katlı 3+1 villa", {}), ("dubleks 3+1 villa", {}), ("iki katlı ev", {"kat_sayisi": 2})])
def test_iki_kat_tipsiz_iletilir(s, metin, alan):
    k = s.yaz(metin, oda_programi="3+1", **alan)
    assert k.eylem == "yonlendir" and k.mesaj == "İki katlı ev planını henüz çizemiyorum. " + ILET


def test_iki_kat_celik_bugunku_gibi(s):
    k = s.yaz("İki katlı çelik, 4+1, 150 m²", yapi_turu="celik", kat_sayisi=2, oda_programi="4+1", alan_m2=150)
    assert k.eylem == "sor" and "çelik çift kat" in k.mesaj


# ── 6. seçenek mesajı ─────────────────────────────────────────────────────────────────────────────────────────────────────

def test_secenek_metni_sade(s):
    s.yaz("2+1 70 m2 prefabrik", yapi_turu="prefabrik", oda_programi="2+1", alan_m2=70)
    k = s.dugme("q:oncelik:yasam")
    assert k.eylem == "secenek"
    assert k.mesaj.startswith("70 m² civarı 2+1 için ") and " plan var. Öncelik: yaşam alanı." in k.mesaj
    assert "1. PA-03 · 70 m² (kapalı 60,6 m², veranda 9,3 m²)" in k.mesaj
    assert k.mesaj.endswith('Planın düğmesine basın ya da kodunu yazın (örn. "PA-03").')
    assert not any(x in k.mesaj for x in ("puan", "katalog", "Kurallardan", "hedef", "aday"))
    assert all(a.get("puan") is not None for a in s.k.d["secenek_seti"]["adaylar"])      # sıra ve puan kayıtta aynı


def test_tek_aday_celik_metni():
    a = SC.puanla([{"kod": "KT08", "gosterim": "KT-08", "katalog_m2": 90, "kapali_m2": 73.28, "veranda_m2": 16.6, "yapi_turu": "celik"}],
                  {"alan_m2": 100, "oda_programi": "3+1"})
    m = SC.mesaj_metni(a, {"alan_m2": 100, "oda_programi": "3+1", "yapi_turu": "celik"})
    assert m == ("100 m² civarı 3+1 çelik için 1 plan var.\n\n1. KT-08 · 90 m² (kapalı 73,3 m², veranda 16,6 m²)\n\n"
                 'Planın düğmesine basın ya da kodunu yazın (örn. "KT-08").')


def test_liste_aciklamasinda_puan_yok():
    assert "puan" not in SC.aciklama({"oda_programi": "2+1", "kapali_m2": 60.6, "veranda_m2": 9.32, "puan": 100})
