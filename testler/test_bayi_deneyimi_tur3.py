"""WhatsApp bayi deneyimi tur 3 (28 Kasım 2026 gecesi yerel deneme, PF WhatsApp_Bayi_Deneyimi/2026-11-28_tur3_aday_bulgular.md).

D-178 (BK-94). Lokman, kart 29 Kasım 2026 08:33:27 UTC "Tur 3 için görseldeki dört değişiklik olsun mu?" → "Dördü de olsun":
1. S16 · kodlu fiyat sorusu ("PA-06 fiyatı ne") planı açar, sonunda fiyat cümlesi (S02 gibi).
2. S19, S20 · açık planda "pdf açılmıyor", "planı tekrar gönderir misin": son planın görseli ve PDF'i yeniden gönderilir.
3. S27 · şablonu olmayan dış ölçü ("9x12 3+1"): dış ölçünün m²'siyle planlar, yoksa en yakın planlar.
4. S28 · "1+0" bayiye "tek oda" yazılır.
LLM yok, Postgres yok: `karar_ver` elle kurulmuş `Talep`lerle sürülür.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "kanal"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from beyin import karar as K, secenek as SC  # noqa: E402
import worker as W  # noqa: E402
from test_celik_revizyon_karar import Sohbet  # noqa: E402
from test_bk29_revizyon_reddi import KABUL  # noqa: E402
from test_bk29_pencere_sorulari import _plan  # noqa: E402

HAVUZ = KABUL | {"PA13", "PA27", "PA29", "PA39"}
FIYAT = K.FIYAT_SORUSU_CEVABI


@pytest.fixture
def s(tmp_path) -> Sohbet:
    return Sohbet(tmp_path, kabul=KABUL)


@pytest.fixture
def h(tmp_path) -> Sohbet:
    return Sohbet(tmp_path / "h", kabul=HAVUZ)


# ── 1. S16 kodlu fiyat sorusu ───────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("metin", ["PA-06 fiyatı ne", "PA-06 ne kadar?", "PA06 kaça olur", "Hocam PA-06 modelinin fiyatı nedir"])
def test_kodlu_fiyat_sorusu_plani_acar(s, metin):
    k = s.yaz(metin, niyet="soru")
    assert k.eylem == "is_emri"
    assert k.mesaj.startswith("PA-06 seçildi.") and k.mesaj.endswith(FIYAT)


def test_kodlu_fiyat_llm_kodu_okusa_da_tek_fiyat_cumlesi(s):
    k = s.yaz("PA-06 fiyatı ne", niyet="soru", katalog_kodu="PA06")
    assert k.eylem == "is_emri" and k.mesaj.count(FIYAT) == 1


@pytest.mark.parametrize("metin", ["PA-06 ile PA-04 fiyatı ne", "PA-06 mutfak büyük olursa fiyatı ne", "PA-06 olmasın fiyatı ne"])
def test_kodlu_fiyat_baska_soz_bugunku_yol(s, metin):
    assert K._kodlu_fiyat_sorusu(metin, s.kat) is None


def test_kodsuz_fiyat_sorusu_degismez(s):
    assert K._kodlu_fiyat_sorusu("fiyatlar ne kadar", s.kat) is None


# ── 2. S19, S20 planı yeniden gönder ────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("metin", ["pdf açılmıyor", "planı tekrar gönderir misin", "PA-04 planını yeniden atar mısınız",
                                   "dosya gelmedi", "resim görünmüyor hocam", "bir daha yollar mısınız"])
def test_plan_yeniden_gonderilir(s, metin):
    _plan(s, "PA04")
    no = s.k.d["son_is_emri"]["is_emri_no"]
    once = json.dumps(s.k.d["son_is_emri"], sort_keys=True)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "cevapla" and k.gerekce == K.PLAN_YENIDEN
    assert k.mesaj == f"Planınızı ({no} r01) yeniden gönderiyorum: plan görseli ve PDF aşağıda."
    assert json.dumps(s.k.d["son_is_emri"], sort_keys=True) == once and s.k.d["asama"] == "onay_bekliyor"


@pytest.mark.parametrize("metin", ["tekrar göndermeyin", "mutfak penceresi 120x120 tekrar gönder", "yatak odası 3 m büyüsün tekrar gönderin"])
def test_degisiklik_ya_da_olumsuz_yeniden_degil(metin):
    assert not K._plan_yeniden_istegi(metin)


def test_plansiz_konusmada_yeniden_yok(s):
    k = s.yaz("pdf açılmıyor", niyet="diger")
    assert k.gerekce != K.PLAN_YENIDEN


def test_worker_gerekcesi_karardakiyle_ayni():
    assert W.PLAN_YENIDEN_GEREKCE == K.PLAN_YENIDEN


def _proje(kok: Path, no: str, celik: bool = False) -> Path:
    d = kok / no / "r01"; d.mkdir(parents=True)
    (d / "plan.pdf").write_bytes(b"%PDF-1.4 x"); (d / "plan_bayi.png").write_bytes(b"png")
    m = {"pdf": "plan.pdf"}
    if celik:
        (d / "C8801_bayi_gorsel.png").write_bytes(b"png2"); m["bayi_gorsel"] = "C8801_bayi_gorsel.png"
    (d / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    return d


def test_worker_satirlari_prefabrik_onay_bekliyor(tmp_path):
    _proje(tmp_path, "PM-X")
    k = SimpleNamespace(d={"son_is_emri": {"is_emri_no": "PM-X", "revizyon": 1}, "asama": "onay_bekliyor"})
    r = W.plan_yeniden_satirlari({"id": "g1", "sender": "905"}, k, "Planınızı (PM-X r01) yeniden gönderiyorum.", tmp_path, True)
    assert [x["kind"] for x in r] == ["interactive", "document"]
    assert [b["reply"]["id"] for b in r[0]["interactive"]["action"]["buttons"]] == ["o:PM-X:1", "r:PM-X:1"]
    assert r[0]["interactive"]["header"]["file"].endswith("plan_bayi.png") and r[1]["filename"] == "plan.pdf"


def test_worker_kalici_akista_hazirlik_bos_projects_dolu(tmp_path, monkeypatch):
    """Canlı deneme 29 Kasım 2026 13:13 ("pdf açılmıyor"): kalıcı akış her mesajı yeni bir hazırlık klasörüne yazar; önceki planın
    dosyaları projects/'tedir. Yeniden gönderim orada bulmalı ("bulamadım" gitmemeli)."""
    monkeypatch.setattr(W, "KANAL", tmp_path / "kanal")
    d = _proje(tmp_path / "kanal" / "projects", "PM-Y")
    hazirlik = tmp_path / "hazirlik"; hazirlik.mkdir()
    k = SimpleNamespace(d={"son_is_emri": {"is_emri_no": "PM-Y", "revizyon": 1}, "asama": "onay_bekliyor"})
    r = W.plan_yeniden_satirlari({"id": "g1", "sender": "905"}, k, "Planınızı (PM-Y r01) yeniden gönderiyorum.", hazirlik, True)
    assert [x["kind"] for x in r] == ["interactive", "document"]
    assert r[0]["interactive"]["header"]["file"] == str(d / "plan_bayi.png") and r[1]["file"] == str(d / "plan.pdf")


def test_worker_satirlari_onayli_celik_dugmesiz(tmp_path):
    _proje(tmp_path, "PM-C", celik=True)
    k = SimpleNamespace(d={"son_is_emri": {"is_emri_no": "PM-C", "revizyon": 1, "yapi": {"sistem": "celik"}}, "asama": "onaylandi"})
    r = W.plan_yeniden_satirlari({"id": "g1", "sender": "905"}, k, "x", tmp_path, True)
    assert [x["kind"] for x in r] == ["image", "document"]
    assert r[0]["filename"] == "C8801_bayi_gorsel.png" and r[1]["filename"] == "Portman_PM-C_r01.pdf"


def test_worker_dosya_yoksa_bos(tmp_path):
    k = SimpleNamespace(d={"son_is_emri": {"is_emri_no": "PM-Y", "revizyon": 1}, "asama": "onay_bekliyor"})
    assert W.plan_yeniden_satirlari({"id": "g1", "sender": "905"}, k, "x", tmp_path, True) == []


def test_worker_katman_kapali_metin_ve_pdf(tmp_path):
    _proje(tmp_path, "PM-X")
    k = SimpleNamespace(d={"son_is_emri": {"is_emri_no": "PM-X", "revizyon": 1}, "asama": "onay_bekliyor"})
    r = W.plan_yeniden_satirlari({"id": "g1", "sender": "905"}, k, "Planınızı yeniden gönderiyorum: plan görseli ve PDF aşağıda.", tmp_path, False)
    assert [x["kind"] for x in r] == ["text", "document"] and r[0]["body"].endswith("PDF aşağıda.") and "görseli" not in r[0]["body"]


# ── 3. S27 şablonsuz dış ölçü ───────────────────────────────────────────────────────────────────────────────────────────

def test_sablonsuz_dis_olcu_en_yakin_planlar(h):
    k = h.yaz("9x12 3+1 prefabrik", yapi_turu="prefabrik", oda_programi="3+1", dis_olcu={"en_m": 9, "boy_m": 12})
    assert k.eylem == "secenek"
    assert k.mesaj.startswith("9 x 12 m (108 m²) 3+1 için tam uyan plan yok. En yakın 3+1 planlar aşağıda.")
    assert "şablonu" not in k.mesaj and "pano)" not in k.mesaj


def test_sablonlu_dis_olcu_degismez(s):
    k = s.yaz("7,73x10,14 2+1", oda_programi="2+1", dis_olcu={"en_m": 7.73, "boy_m": 10.14})
    assert k.eylem in ("is_emri", "secenek", "sor") and "tam uyan plan yok" not in k.mesaj


# ── 4. S28 "tek oda" ────────────────────────────────────────────────────────────────────────────────────────────────────

def test_bir_arti_sifir_tek_oda(h):
    k = h.yaz("25 m2 tek oda bahçe evi", oda_programi="1+0", alan_m2=25)
    assert "1+0" not in k.mesaj and "25 m² tek oda" in k.mesaj


@pytest.mark.parametrize("oda,yazi", [("1+0", "tek oda"), ("0+1", "tek oda"), ("2+1", "2+1"), (None, "")])
def test_oda_adi(oda, yazi):
    assert SC.oda_adi(oda) == yazi
