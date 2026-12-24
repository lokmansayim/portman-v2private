"""BK-112, D-207 · Tek kat prefabriğin mihenk taşı 63 m² evdir (TK-11); referans zinciri bu evin üstündedir.

Lokman, 5 Aralık 2026 10:36:00 UTC: "tüm testler bunun üzerine kurulsun yani artık P6001 i kaldır sadece bu olacak 63 m² her şeyi bunun
üstünü kur bir yazılım gibi düşün"; 21:07:16 UTC kart "A: Hakemden çıkar, katalogda kalsın".

Hakem:
- Neyle: mihenk kaydı `testler/mihenk/TK11_63.json`; evin onaylı hedefleri (teklif r02, montaj rehberi M-22) ve en yeni referans klasörü.
- Hangi ölçüyle: kayıttaki her sayı hedefteki sayıyla ve bugünkü kodun çıktısıyla aynıdır; referans zincirinde 6×8, Yan Verandalı ve
  P6001 adımı yoktur, 63 m² adımı vardır. Eşik: fark 0.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "testler" / "referans"))
from denetim import kos as KOS  # noqa: E402
import dogrula as DG  # noqa: E402

KAYIT = json.loads((KOK / "testler" / "mihenk" / "TK11_63.json").read_text(encoding="utf-8"))
H = KAYIT["hedefler"]


def _oku(yol: str) -> dict:
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def test_kayit_hedeflerle_ayni():
    """Kayıttaki teklif ve rehber sayıları onaylı hedeflerdeki sayılardır; dosyalar yerindedir."""
    for y in (*KAYIT["girdi"].values(), H["teklif"]["hedef"], H["teklif"]["test"], H["montaj_rehberi"]["hedef"], H["montaj_rehberi"]["test"],
              f"KARARLAR/{KAYIT['karar']}.md"):
        assert (KOK / y).is_file(), y
    b = _oku(H["teklif"]["hedef"])["beklenen"]
    assert (b["taban"], b["kar_orani"], b["toplam"], b["sayfa"], b["satir"]) == (363686.37, 0.25, 454607.96, 2, 136)
    assert (H["teklif"]["taban"], H["teklif"]["kar_orani"], H["teklif"]["toplam"], H["teklif"]["sayfa"]) == (b["taban"], b["kar_orani"], b["toplam"], b["sayfa"])
    r = _oku(H["montaj_rehberi"]["hedef"])
    assert (r["N"], r["parca"], r["hatalar"]) == (H["montaj_rehberi"]["adim"], H["montaj_rehberi"]["parca"], []) == (20, 510, [])   # D-274: 508 → 510 (Lokman, 24 Aralık 2026 05:35:09 UTC, karttan "Doğru, 6 inişle mühürle"); D-220: 510 → 508 (Lokman, 7 Aralık 2026 19:37:00 UTC, karttan "Evet, M-23'ü aç ve güncelle"); D-213: 464 → 510 (Lokman, 6 Aralık 2026 19:56:57 UTC, karttan "Evet, M-23'ü aç ve güncelle"); D-212: 468 → 464 (Lokman, 6 Aralık 2026 13:56:05 UTC, karttan "Evet, M-23'ü aç ve güncelle")
    assert H["yukleme_listesi"]["satir"] == b["satir"]


def test_zincir_63_m2_evin_ustunde():
    """Referans zincirinin prefabrik evi 63 m² evdir: adım `mihenk_63`, girdi mühürlü rehberin girdisi. Eski üç evin adımı yoktur;
    dosyaları ve P6001 katalog modeli durur (kart seçeneği A: "Dosya silinmez; bayi P6001 isteyince canlıda yine çizilir")."""
    assert KOS.MIHENK_63 == KAYIT["girdi"]["rehber_ve_zincir"]
    assert list(DG.SAYILAR) == ["mihenk_63"] and DG.HIZLI == {"mihenk_63"}
    assert tuple(KAYIT["zincirden_cikanlar"]) == DG.ESKI_ADIMLAR
    kaynak = (KOK / "denetim" / "kos.py").read_text(encoding="utf-8")
    assert 'adim(sonuc, "mihenk_63", mihenk_63)' in kaynak
    for eski in KAYIT["zincirden_cikanlar"]:
        assert f'adim(sonuc, "{eski}"' not in kaynak, eski
    for y in ("is_emri/P6001_2plus1_6x6.json", "is_emri/P6001_r03.json", "is_emri/ALTIN_2plus1_6x8.json", "is_emri/YAN_VERANDALI_2plus1_6x8p5.json",
              "ref_katalog/P6001.dxf", "ref_yan/BOM_SAYIM_KAYDI.json"):
        assert (KOK / y).is_file(), y                               # silinmedi
    from beyin import katalog
    assert katalog.SABLONLAR["P6001"] == "P6001_2plus1_6x6.json"     # katalog modeli canlıda durur


def test_en_yeni_referans_63_m2_adimini_tasir():
    """En yeni referans klasörü 63 m² adımını taşır, eski adımları taşımaz; sayıları kayıttaki sayılardır."""
    son = DG.referans_klasorleri()[-1]
    adimlar = json.loads((son / "denetim_kosum.json").read_text(encoding="utf-8"))["adimlar"]
    assert "mihenk_63" in adimlar and not set(KAYIT["zincirden_cikanlar"]) & set(adimlar)
    s, p, l = adimlar["mihenk_63"]["sayilar"], H["on_onay_cizimi"], H["yukleme_listesi"]
    assert (s["pano"], s["kose"], s["dis_olcu"], s["dis_olcu_ok"], s["ayak_izi_fark_cm2"]) == (p["pano"], p["kose"], p["dis_olcu_cm"], True, p["ayak_izi_fark_cm2"])
    assert (s["liste_satir"], s["liste_kural_yok"]) == (l["satir"], l["kural_yok"])
    izler = {**DG._izler(son / "dxf_parmak_izleri.txt"), **DG._izler(son / "pdf_parmak_izleri.txt")}
    assert sorted(k for k in izler if "/mihenk_63/" in k) == ["cikti/denetim/mihenk_63/Portman_PM-TK11-63M2_r02.dxf", "cikti/denetim/mihenk_63/Portman_PM-TK11-63M2_r02.pdf"]
    assert not [k for k in izler if k.split("/")[2] in ("altin_6x8", "altin_yan", "p6001")]


@pytest.fixture(scope="module")
def listeler():
    from motor import geometry as G, prefabrik_liste as PL
    try:
        return {ad: PL.is_emrinden(_oku(y)) for ad, y in KAYIT["girdi"].items()}
    finally:
        G.lento_ayarla({})


def test_liste_bugunku_kodla_referanstaki_liste(listeler):
    """Bugünkü kodun 63 m² listesi referanstaki listedir (136 satır, kuralsız satır yok; satırların izi aynı). Teklifin İş Emri'yle
    rehberin girdisi aynı evdir: listeleri kalem, ölçü, birim ve adette aynıdır (tek fark aşık satırının formül yazısı, D-158)."""
    L = listeler["rehber_ve_zincir"]
    assert (L["ozet"]["satir"], L["ozet"]["kural_yok"]) == (136, 0)
    son = DG.referans_klasorleri()[-1]
    s = json.loads((son / "denetim_kosum.json").read_text(encoding="utf-8"))["adimlar"]["mihenk_63"]["sayilar"]
    satirlar = json.dumps(L["satirlar"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(satirlar.encode("utf-8")).hexdigest() == s["liste_izi"]
    oz = lambda S: [(x.get("kalem"), x.get("olcu"), x.get("birim"), x.get("adet")) for x in S]
    assert oz(L["satirlar"]) == oz(listeler["teklif"]["satirlar"])
