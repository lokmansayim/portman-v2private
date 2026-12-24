"""BK-139 · D-242: 63 m² montaj rehberinde "Dış Renkler" sekmesi (Polisan dış cephe kartelası).

Lokman, 17 Aralık 2026 UTC: 08:31:41 "Polisan kataloğundaki renkleri dış renkler diye bir sekme oluşturup yapıyı boyayabilir miyiz?";
08:49:01 "içteki panoyu ve baş makas betopanlarınıda aynı renge boya"; 10:58:45 "tamam bu seviye güzel bunuda alalım uygulamaya".

Hakem:
- Neyle: `kurallar/rehber/dis_renkler.json` (Polisan'ın resmî E-Kartela › Dış Cephe bölümünden okunan 80 renk) ve komutun çıkardığı sayfa.
- Hangi ölçüyle: (1) kartela 80 renktir, ad ve kod çifti yinelenmez; (2) sekme yalnız `evler` listesindeki evde vardır, öteki evin
  sayfa verisi değişmez; (3) seçilen renk yalnız boyanan yüzeylerdedir, öteki bütün malzemeler aynı renkte kalır; (4) kutu
  kapatılınca H profili ve köşe direği kendi rengine döner; (5) "Standart renge dön" her şeyi ilk rengine getirir; (6) parça sayısı 510 (D-274),
  rehberin izi aynı (`test_rehber_tk11_onayli.py`). Eşik: fark 0.

Tarayıcı testleri Node, Playwright ve three.js 0.160.0 (`THREE_DIR`) ister; yoksa atlanır.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz, sayfa  # noqa: E402

TABLO = json.loads((KOK / "kurallar" / "rehber" / "dis_renkler.json").read_text(encoding="utf-8"))
SAHNE = (KOK / "araclar" / "paket" / "rehber" / "sahne.js").read_text(encoding="utf-8")
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
R62 = Path(__file__).with_name("rehber62") / "veri.json"
SIRA = 78                                                    # Zeytin Yaprağı (4892 / CD-8165)


def test_kartela_bicimi():
    """80 renk; her rengin kodu, CD kodu, adı ve ölçülen rengi vardır; ad ve kod yinelenmez; kayıt kaynağı ve Lokman'ın sözünü taşır."""
    r = TABLO["renkler"]
    assert len(r) == 80
    for x in r:
        assert re.fullmatch(r"\d{3,4}", x["kod"]) and re.fullmatch(r"CD-8\d{3}", x["cd"]) and x["ad"].strip() == x["ad"] and x["ad"]
        assert re.fullmatch(r"#[0-9A-F]{6}", x["hex"])
    assert len({x["kod"] for x in r}) == len({x["cd"] for x in r}) == len({x["ad"] for x in r}) == 80
    assert (r[0]["kod"], r[0]["ad"]) == ("4961", "Kuru Çiçek") and (r[SIRA]["kod"], r[SIRA]["cd"], r[SIRA]["ad"]) == ("4892", "CD-8165", "Zeytin Yaprağı")
    assert "kansaipolisan.com" in TABLO["kartela"]["kaynak"] and TABLO["kartela"]["hex"]["durum"] == "olcum"
    assert TABLO["durum"] == "lokman" and "10:58:45" in TABLO["kaynak"] and "bu seviye güzel" in TABLO["kaynak"]
    assert "gerçek boyayla aynı görünmez" in TABLO["metin"]["dikkat"]


def test_yuzeyler_sahnenin_malzemesi():
    """Boyanan her yüzey sahnenin bir malzeme anahtarıdır ve sahnede boya malzemesiyle (`matB`) kurulur; metal sayılanlar H profili ve köşe direğidir."""
    y = {x["anahtar"]: x["metal"] for x in TABLO["yuzeyler"]}
    assert y == {"pdis": False, "betopan": False, "steel": True, "post": True}
    for k in y:
        assert re.search(rf"^  {k}:\s+\{{ color:", SAHNE, re.M) and f"matB('{k}'," in SAHNE, k
    assert set(re.findall(r"matB\('(\w+)',", SAHNE)) == set(y)


def test_yalniz_listedeki_evde():
    """Sekmenin verisi yalnız `evler` listesindeki evin sayfasına girer (şimdilik 63 m²); öteki evin sayfa verisinde `dis_renkler` yoktur."""
    assert TABLO["evler"] == ["TK-11"]
    d = sayfa.dis_renk_tablosu("TK-11")["dis_renkler"]
    assert d["renkler"] == TABLO["renkler"] and d["metal_anahtarlar"] == ["steel", "post"] and d["sekme"] == "Dış Renkler"
    assert sayfa.dis_renk_tablosu("P8501") == {} and sayfa.dis_renk_tablosu(None) == {}
    v62 = json.loads(R62.read_text(encoding="utf-8"))
    veri = lambda s: json.loads(re.search(r'<script type="application/json" id="pafta">(.*?)</script>', s, re.S).group(1).replace("<\\/", "</"))
    assert "dis_renkler" not in veri(sayfa.metin(v62))
    assert "dis_renkler" in veri(sayfa.metin({**v62, "kod": "TK-11"}))


@pytest.fixture(scope="module")
def sekme_izi(tmp_path_factory):
    neden = iz.hazir()
    if neden:
        pytest.skip(f"rehber izi: {neden}")
    k = tmp_path_factory.mktemp("disrenk")
    r = subprocess.run([sys.executable, "-m", "araclar.paket", "TK-11", str(k / "c"), "--is-emri", str(IE), "--tavan", "ters"],
                       cwd=KOK, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    html = next((k / "c").rglob("*_montaj_rehberi.html"))
    r = subprocess.run(["node", str(KOK / "araclar/paket/rehber/dis_renk.js"), str(html), str(k / "iz.json"), str(SIRA)],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads((k / "iz.json").read_text(encoding="utf-8"))


def test_63m2_secilen_renk_yalniz_boyanan_yuzeyde(sekme_izi):
    """63 m² rehberde sekme vardır, bitmiş binayı açar, 80 renk gösterir. Seçilen renk (Zeytin Yaprağı) dört yüzey türünün boya
    malzemesindedir; öteki bütün malzemeler seçimden önceki rengindedir. Parça sayısı 510."""
    s = sekme_izi
    assert s["hatalar"] == [] and s["sekme"] and s["parca"] == 510 and s["renk_sayisi"] == 80 and s["rozet"] == "Bitmiş bina"
    assert s["yazi"] == ["Zeytin Yaprağı", "4892 / CD-8165"] and "DİKKAT" in s["dikkat"]
    renk = TABLO["renkler"][SIRA]["hex"].lower()
    boyali = {k for k, v in s["secili"].items() if v["boya"]}
    assert boyali == {"pdis", "betopan", "steel", "post"}
    for k, v in s["secili"].items():
        assert v["oteki"] == s["once"][k]["oteki"], k         # boyanmayan malzeme aynı renkte
        if v["boya"]:
            assert v["boya"] == [renk], (k, v["boya"])
    assert s["adim_gorunur"]                                  # "Montaj adımları" sekmesi adım listesine döner


def test_63m2_metal_kutusu_ve_standart(sekme_izi):
    """Kutu kapalıyken H profili ve köşe direği kendi rengindedir, pano ve baş makas betopanı seçilen renkte kalır. "Standart renge dön"
    bütün malzemeleri seçimden önceki rengine getirir."""
    s, renk = sekme_izi, TABLO["renkler"][SIRA]["hex"].lower()
    for k in ("steel", "post"):
        assert s["metalsiz"][k]["boya"] == s["once"][k]["boya"] != [renk], k
    for k in ("pdis", "betopan"):
        assert s["metalsiz"][k]["boya"] == [renk], k
    assert s["standart"] == s["once"]


def test_pencere_kaydi():
    """D-245: pencere rengi üç renktir (beyaz, antrasit gri, altın meşe; Lokman'ın sözü). Malzeme anahtarı sahnenin pencere doğramasıdır;
    beyaz ve antrasit gri rehberin bugünkü pencere renkleridir. Altın meşenin ekran değeri varsayımdır ve kayıt bunu yazar."""
    pn = TABLO["pencere"]
    assert [r["ad"] for r in pn["renkler"]] == ["Beyaz", "Antrasit gri", "Altın meşe"]
    assert all(re.fullmatch(r"#[0-9A-F]{6}", r["hex"]) for r in pn["renkler"])
    assert pn["durum"] == "lokman" and "16:42:59" in pn["kaynak"] and "altın meşe" in pn["kaynak"] and "16:47:49" in pn["kaynak"]
    assert pn["hex"]["durum"] == "varsayim"
    m = re.search(r"^  pvc:\s+\{ color: 0x([0-9a-f]{6}),", SAHNE, re.M)
    assert pn["anahtar"] == "pvc" and m and "#" + m.group(1).upper() == pn["renkler"][1]["hex"]
    veri = (KOK / "araclar" / "paket" / "rehber" / "veri.py").read_text(encoding="utf-8")
    assert '"renk": {"pvc": 0x%s} if pvc_beyaz' % pn["renkler"][0]["hex"][1:] in veri
    assert "matB('pvc'," not in SAHNE                         # pencere boya yüzeyi değildir; duvar rengi pencereye işlenmez
    d = sayfa.dis_renk_tablosu("TK-11")["dis_renkler"]["pencere"]
    assert d["renkler"] == pn["renkler"] and d["baslik"] == "Pencere rengi"


def test_63m2_pencere_rengi_yalniz_dogramada(sekme_izi):
    """Açılışta pencere evin kendi rengindedir (63 m²: beyaz kutusu basılı). Seçilen pencere rengi yalnız pencere doğramasının
    malzemesindedir; öteki bütün malzemeler aynı kalır. "Standart renge dön" pencereyi de ilk rengine getirir."""
    s, pn = sekme_izi, TABLO["pencere"]
    assert s["hatalar"] == [] and s["pencere_sayisi"] == 3 and s["pencere_once"] == [True, False, False]
    assert s["once"]["pvc"] == {"boya": [], "oteki": [pn["renkler"][0]["hex"].lower()]}
    for k, kayit in enumerate(s["pencere"]):
        assert kayit["basili"] == [j == k for j in range(3)]
        assert kayit["renk"]["pvc"]["oteki"] == [pn["renkler"][k]["hex"].lower()], k
        assert {a: v for a, v in kayit["renk"].items() if a != "pvc"} == {a: v for a, v in s["once"].items() if a != "pvc"}, k
    assert s["pencere_standart"] == s["once"]
