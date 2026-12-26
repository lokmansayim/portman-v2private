"""İE-51 (D-279) · kayan resim kartlarının hedef örneği (D-28 madde 2–3): `testler/kayan_kart/ornek.py`'nin bugünkü çıktısı ↔ `hedef.json`.

Kıyaslanan: plan ve çatı setinin Meta'ya giden yükü (ana metin, kart metinleri, düğmeler), altı kart resminin içerik izi, düğmeyle seçilen
planın ve çatının sonucu. Akışın kendisi (M-08) `testler/cati_secimi`'dedir ve ayar kapalıyken aynen geçer. Hedef yalnız Lokman'ın
onayıyla ve gerekçeli kararla yeniden donar (D-02). LLM, WhatsApp, ağ ve Postgres yok."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
for _p in (KOK, KOK / "kanal"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import kartlar as KR                                   # noqa: E402
from testler.kayan_kart import ornek                   # noqa: E402

HEDEF = json.loads(Path(__file__).with_name("hedef.json").read_text(encoding="utf-8"))
PNG = b"\x89PNG kart"


def _adaylar() -> list[dict]:
    """Seçeneğin karttaki alanları (`secenek_seti.adaylar` biçimi)."""
    a = {"katalog_m2": 87.0, "kapali_m2": 72.63, "veranda_m2": 14.4, "oda_programi": "2+1"}
    return [{**a, "kod": "PA06", "gosterim": "PA-06", "sira": 1}, {**a, "kod": "PA05", "gosterim": "PA-05", "sira": 2, "veranda_m2": 0}]


ALAN = ("85 m² civarı 2+1 için 2 plan var.\n\n1. PA-06 · 87 m² (kapalı 72,6 m²)\n2. PA-05 · 87 m² (kapalı 72,6 m²)\n\n"
        "Planın düğmesine basın ya da kodunu yazın (örn. \"PA-06\").")


# ───────────────────────── hedef ─────────────────────────
def test_hedef_kaydi_onayli():
    onay = HEDEF["onay"]
    assert onay["kim"] == "Lokman" and onay["tarih"] == "2026-12-25T07:39:51Z" and "Üçü de eskizdeki gibi olsun" in onay["dayanak"]
    assert "D-279" in onay["karar"] and onay["komut"].startswith("python -m testler.kayan_kart.ornek")


def test_kartlar_hedefle_ayni(tmp_path):
    o = ornek.uret(tmp_path)
    simdi = {a: b for a, b in o.items() if not a.startswith("_")}
    farklar = [a for a in sorted(set(simdi) | set(HEDEF["ozet"])) if simdi.get(a) != HEDEF["ozet"].get(a)]
    assert not farklar, {a: {"simdi": simdi.get(a), "hedef": HEDEF["ozet"].get(a)} for a in farklar}
    for p in o["_yayin"].iterdir():                    # Meta'nın görsel sınırı 5 MB; ad ve izin nginx'in sunduğu gibi
        assert KR.ANAHTAR.fullmatch(p.stem) and p.suffix == ".png" and p.stat().st_mode & 0o777 == 0o644 and p.stat().st_size < 300_000
    kopya = sorted(x.read_bytes() for x in (tmp_path / "projeler").rglob("kart_*.png"))
    assert kopya == sorted(x.read_bytes() for x in o["_yayin"].iterdir()) and len(kopya) == 6      # iş kaydındaki kopya aynı


# ───────────────────────── metin ─────────────────────────
def test_metindeki_not_kaybolmaz():
    metin = "Formunuzu aldım. " + ALAN + " Veranda isterseniz yazın.\n\nFormdaki notunuz yazıldı."
    govde, satirlar = KR.ana_metin(metin, _adaylar(), "alan")
    assert govde.startswith("Formunuzu aldım. 85 m² civarı 2+1 için 2 plan var. Resimleri yana kaydırın. Beğendiğiniz planın")
    assert govde.endswith('(örn. "PA-06"). Veranda isterseniz yazın.\n\nFormdaki notunuz yazıldı.') and len(satirlar) == 2


def test_dort_planda_ilk_uc_sozu_kalkar():
    adaylar = [{**_adaylar()[0], "kod": f"PA0{n}", "gosterim": f"PA-0{n}", "sira": i} for i, n in enumerate((6, 5, 4, 3), 1)]
    metin = ("85 m² civarı 2+1 için 4 plan var. İlk 3 plan:\n\n1. PA-06 · 87 m²\n2. PA-05 · 87 m²\n3. PA-04 · 87 m²\n\n"
             "Planın düğmesine basın ya da kodunu yazın (örn. \"PA-06\").")
    govde, _ = KR.ana_metin(metin, adaylar, "alan")
    assert govde.startswith("85 m² civarı 2+1 için 4 plan var. Resimleri yana kaydırın.")


def test_ondan_cok_planda_kacinin_geldigi_yazilir():
    """Set en çok 10 plan taşır (`secenek.EN_COK_SUNUM`); mesaj bulunan bütün planları sayar."""
    adaylar = [{**_adaylar()[0], "kod": f"PA{n}", "gosterim": f"PA-{n}", "sira": n - 9} for n in range(10, 20)]
    metin = ("70 m² civarı 2+1 için 14 plan var. Öncelik: geniş salon. İlk 3 plan:\n\n1. PA-10 · 87 m²\n2. PA-11 · 87 m²\n3. PA-12 · 87 m²\n\n"
             "Planın düğmesine basın ya da kodunu yazın (örn. \"PA-10\").")
    govde, _ = KR.ana_metin(metin, adaylar, "alan")
    assert govde.startswith("70 m² civarı 2+1 için 14 plan var. Öncelik: geniş salon. İlk 10 plan aşağıda. Resimleri yana kaydırın.")


def test_yeniden_sunulan_sette_numara_sozu_kalmaz():
    """Kartlarda sıra numarası yok; çelik setin "numara ya da düğme" notu (beyin/karar.py) kartlarda kodu söyler."""
    from beyin import karar
    eski, yeni = KR.LISTE_NOTU
    assert Path(karar.__file__).read_text(encoding="utf-8").count(f'"{eski}"') == 1                 # not değişirse burası da değişir
    govde, _ = KR.ana_metin(ALAN + " " + eski, _adaylar(), "alan")
    assert govde.endswith(yeni) and "numara" not in govde


@pytest.mark.parametrize("metin, tur", [(ALAN, "yeni_plan"), ("Plan yok.", "alan"), (ALAN.replace("Planın düğmesine", "Birinin düğmesine"), "alan"),
                                        ("x" * 900 + " " + ALAN, "alan"), (ALAN, "cati_varyanti")])
def test_taninmayan_ya_da_sigmayan_metinde_kart_yok(metin, tur):
    with pytest.raises(KR.KartYok):
        KR.ana_metin(metin, _adaylar(), tur)


def test_kart_metni_veranda_yoksa_satir_yok_ve_sinir():
    assert KR.kart_metni(_adaylar()[1], "alan") == "*PA-05 · 87 m² · 2+1*\nKapalı 72,6 m²"
    assert KR.kart_metni({"kod": "Ç8801L", "gosterim": "Ç8801-L"}, "cati_varyanti", "çatı L (L beşik (beşik + cumba))") == "*Ç8801-L · çatı L*\nL beşik (beşik + cumba)"
    with pytest.raises(KR.KartYok):
        KR.kart_metni({"kod": "X"}, "cati_varyanti", "çatı X (" + "a" * 160 + ")")
    with pytest.raises(KR.KartYok):
        KR.dugme({"kod": "X" * 20})


# ───────────────────────── resim ─────────────────────────
def test_butun_cati_gorselleri_iki_parcaya_ayrilir():
    """Alt alta ön ve sol görünüş taşıyan her çatı görselinde ayrım bulunur; iki parça aynı boydadır (kartta yan yana gelir)."""
    from PIL import Image
    from beyin.katalog import SABLON_DIR
    n = 0
    for f in sorted((KOK / "beyin" / "veri" / "cati_varyantlari").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for g in [d["cati_gorsel"], *(v["gorsel"] for v in d["varyantlar"])]:
            with Image.open(SABLON_DIR / g) as im:
                iki = KR.ikiye_bol(im.convert("RGB"))
            assert iki, g
            boy = [KR._kirp(x).height for x in iki]
            assert 0.7 < boy[0] / boy[1] < 1.6, (g, boy)
            n += 1
    assert n >= 40, n


@pytest.mark.parametrize("oran", [1.0, 1.7, 1.91])
def test_resim_yatay_ve_hicbir_yeri_kesilmez(oran):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (400, 700), "white"); ImageDraw.Draw(im).rectangle((40, 30, 360, 660), outline="black", width=6)
    r = KR.kart_resmi(im, oran)
    assert r.size == (KR.GENISLIK_PX, round(KR.GENISLIK_PX / oran))
    k = KR._kirp(r)
    assert k.width < r.width and k.height < r.height and abs(k.width / k.height - 321 / 631) < 0.02           # bütün ve aynı oranda


def test_dar_evin_basligi_ve_alt_notu_kesilmez():
    """PA36 (5 pano): başlık çizimden geniştir; sayfa genişletilmezse iki yandan kesiliyordu."""
    from beyin.katalog import Katalog, SABLON_DIR
    ie = json.loads((SABLON_DIR / Katalog(kabul_edilmis={"PA36"}).aday("PA36")["sablon"]).read_text(encoding="utf-8"))
    im = KR.plan_resmi(ie, None)
    k = KR._kirp(im)
    assert k.width < im.width - 4                      # iki yanda boşluk kaldı: yazı sayfa kenarına değmiyor


# ───────────────────────── yayın ve ayar ─────────────────────────
def test_yayin_adi_resimden_ayni_resim_bir_kez(tmp_path):
    a = {"taban_url": "https://portman.ornek.invalid/kart/"}
    u = KR.yayinla(PNG, a, tmp_path)
    assert u == KR.yayinla(PNG, a, tmp_path) and re.fullmatch(r"https://portman\.ornek\.invalid/kart/[A-Za-z0-9_-]{22}\.png", u)
    assert [p.read_bytes() for p in tmp_path.iterdir()] == [PNG] and KR.yayinla(PNG + b"2", a, tmp_path) != u


@pytest.mark.parametrize("ayar", [None, {}, {"taban_url": None}, {"taban_url": "http://portman.ornek.invalid/kart"}])
def test_adres_yoksa_yayin_yok(tmp_path, ayar):
    with pytest.raises(KR.KartYok):
        KR.yayinla(PNG, ayar, tmp_path)
    with pytest.raises(KR.KartYok):
        KR.yayinla(PNG, {"taban_url": "https://portman.ornek.invalid/kart"}, tmp_path / "yok")
    assert not list(tmp_path.iterdir())


def test_oran_ayari():
    assert [KR.oran_oku(x) for x in (None, {}, {"oran": 1.0}, {"oran": 9}, {"oran": True}, {"oran": "1"})] == [KR.ORAN, KR.ORAN, 1.0, KR.ORAN, KR.ORAN, KR.ORAN]


def test_ad_deseni_nginx_ile_ayni():
    conf = (KOK / "vps" / "nginx" / "portman.conf").read_text(encoding="utf-8")
    konum = re.search(r'location ~ "\^/kart/(.+?)\\\.png\$"', conf)
    assert konum and konum.group(1) == KR.ANAHTAR.pattern
