"""BK-149 · D-256: 63 m² montaj rehberinde "Pencere düzeni" sekmesi; kubbe ön penceresi binanın pencere kodundan.

Lokman, 19 Aralık 2026 UTC: 05:37:10 "pencerede de seçenek sunalım"; kart 05:48:15 "Evet, rehberde sekme olarak"; 06:03:36 "kubbe ön
penceresini aynı diğer pencereler gibi 120/180 gibi yap farklı bir koddan üretme aynı koddan üretilsin"; 06:28:25 "süper onaylıyorum".

Hakem:
- Neyle: `kurallar/rehber/pencere_duzeni.json` (onaylanan dördüncü taslağın düzenleri, yazıları ve kamera ölçüleri) ve komutun çıkardığı sayfa.
- Hangi ölçüyle: (1) sekme yalnız `evler` listesindeki evde vardır, öteki evin sayfa verisi değişmez; (2) düzeni seçilebilen pencere
  6'dır: 120 cm enindeki 5 pencere ve kubbenin ön penceresi; (3) seçilen düzen yalnız seçili pencerededir; (4) "Evin kendi düzenine
  dön" her pencereyi ilk düzenine getirir; (5) pencereye dokununca kamera kural dosyasındaki uzaklığa gider ve kimlik kartı açılmaz;
  (6) kubbenin ön penceresi sayfa verisinde hazır gövdeyle değil, yer ve ölçüyle gelir; (7) parça sayısı 510 (D-274), rehberin izi
  onaylı izle aynı (`test_rehber_tk11_onayli.py`). Eşik: fark 0.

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
from araclar.paket.rehber import ek, iz, sayfa, veri  # noqa: E402

TABLO = json.loads((KOK / "kurallar" / "rehber" / "pencere_duzeni.json").read_text(encoding="utf-8"))
SAHNE = (KOK / "araclar" / "paket" / "rehber" / "sahne.js").read_text(encoding="utf-8")
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
R62 = Path(__file__).with_name("rehber62") / "veri.json"
PENCERELER = [["Yatak odası 1", "120/120", "Arka"], ["Yaşama alanı", "120/120", "Arka"], ["Yatak odası 2", "120/120", "Ön"],
              ["Yaşama alanı", "120/180", "Ön"], ["Yaşama alanı", "120/180", "Sağ"], ["Kubbe ön penceresi", "105/170", "Sağ"]]


def _veri(s: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="pafta">(.*?)</script>', s, re.S).group(1).replace("<\\/", "</"))


def test_kural_kaydi():
    """Kural dosyası Lokman'ın sözlerini saatiyle taşır; üç düzen onaylanan taslaktaki adlarıyladır; her düzenin sahnede kurucusu vardır."""
    assert TABLO["durum"] == "lokman" and TABLO["karar"] == "D-256" and TABLO["is_emri"] == "BK-149"
    for s in ("05:37:10", "pencerede de seçenek sunalım", "05:48:15", "Evet, rehberde sekme olarak", "06:03:36", "aynı koddan üretilsin",
              "06:03:57", "105/170 kalsın, kod aynı olsun", "06:28:25", "süper onaylıyorum"):
        assert s in TABLO["kaynak"], s
    assert [d["anahtar"] for d in TABLO["duzenler"]] == ["tek_kanat", "iki_kanat_ortadan", "surgulu"]
    assert [d["ad"] for d in TABLO["duzenler"]] == ["Tek kanat açılır", "İki kanat ortadan iki yana açılır", "Sürgülü"]
    for d in TABLO["duzenler"]:
        assert re.search(rf"^        {d['anahtar']}: \(\) => yap\(", SAHNE, re.M), d["anahtar"]
        assert re.search(rf"\b{d['anahtar']}: `<svg ", SAHNE), d["anahtar"]
    assert (TABLO["secilebilir"]["en_alt_cm"], TABLO["secilebilir"]["en_ust_cm"]) == (100, 126)
    assert {k: TABLO["kamera"][k] for k in ("uzaklik_m", "yan_m", "yukari_m", "sure_sn")} == {"uzaklik_m": 6.2, "yan_m": 1.6, "yukari_m": 1.1, "sure_sn": 1.1}
    assert "Yükleme listesi ve teklif bu seçimle değişmez." in TABLO["metin"]["dikkat"]


def test_yalniz_listedeki_evde():
    """Sekmenin verisi yalnız `evler` listesindeki evin sayfasına girer (şimdilik 63 m²); öteki evin sayfa verisinde `pencere_duzeni` yoktur."""
    assert TABLO["evler"] == ["TK-11"]
    d = sayfa.pencere_duzeni_tablosu("TK-11")["pencere_duzeni"]
    assert d["duzenler"] == TABLO["duzenler"] and d["sekme"] == "Pencere düzeni" and d["en"] == [100, 126] and d["on_cephe"] == "Ön"
    assert d["cepheler"] == {"h+": "Arka", "h-": "Ön", "v+": "Sağ", "v-": "Sol"}
    assert sayfa.pencere_duzeni_tablosu("P8501") == {} and sayfa.pencere_duzeni_tablosu(None) == {}
    v62 = json.loads(R62.read_text(encoding="utf-8"))
    assert "pencere_duzeni" not in _veri(sayfa.metin(v62))
    assert "pencere_duzeni" in _veri(sayfa.metin({**v62, "kod": "TK-11"}))


def test_kubbe_on_penceresi_anahtari():
    """`rehber.kubbe_on_penceresi: "bina_kodu"` yalnız 63 m² rehber girdisindedir; anahtarın tek değeri budur. Karşıdaki panonun boşluğu
    bir duvar panosu ve bir pencere açıklığı olarak verilir: pano plan eksenine paraleldir, açıklık boşluğun eni ve kotlarıdır."""
    assert veri.REHBER_ANAHTARLARI["kubbe_on_penceresi"] == ("bina_kodu",)
    yazan = sorted(p.name for p in (KOK / "araclar" / "paket" / "girdi").glob("*.json") if "kubbe_on_penceresi" in p.read_text(encoding="utf-8"))
    assert yazan == ["TK11_r02_rehber.json"]
    assert json.loads(IE.read_text(encoding="utf-8"))["rehber"]["kubbe_on_penceresi"] == "bina_kodu"
    g = {"bas": (821.0, 145.0), "u": (0.0, 1.0), "d": (1.0, 0.0), "T": 10.0, "en": 105.0, "z0": 13.0, "z1": 183.0}
    b = ek._bina_penceresi(g, "105/170")
    assert b == {"pano": {"rect": [811.0, 145.0, 821.0, 250.0], "o": "v", "t": 10.0, "out": 1},
                 "aciklik": {"kind": "win", "size": "105/170", "a0": 145.0, "a1": 250.0, "s": 13.0, "top": 183.0}}
    b = ek._bina_penceresi({**g, "bas": (300.0, -5.0), "u": (-1.0, 0.0), "d": (0.0, -1.0)}, "105/170")
    assert b["pano"] == {"rect": [195.0, -5.0, 300.0, 5.0], "o": "h", "t": 10.0, "out": -1}
    with pytest.raises(ValueError, match="plan eksenine paralel değil"):
        ek._bina_penceresi({**g, "u": (0.7071, 0.7071)}, "105/170")
    assert "if (e.bina_penceresi) {" in SAHNE and "pencereKur(B.pano," in SAHNE


@pytest.fixture(scope="module")
def sayfa_izi(tmp_path_factory):
    neden = iz.hazir()
    if neden:
        pytest.skip(f"rehber izi: {neden}")
    k = tmp_path_factory.mktemp("penduzen")
    r = subprocess.run([sys.executable, "-m", "araclar.paket", "TK-11", str(k / "c"), "--is-emri", str(IE), "--tavan", "ters"],
                       cwd=KOK, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    html = next((k / "c").rglob("*_montaj_rehberi.html"))
    r = subprocess.run(["node", str(KOK / "araclar/paket/rehber/pencere_duzeni.js"), str(html), str(k / "iz.json")],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads((k / "iz.json").read_text(encoding="utf-8")), _veri(html.read_text(encoding="utf-8"))


def test_63m2_kubbe_on_penceresi_veride_yer_ve_olcu(sayfa_izi):
    """63 m² sayfa verisinde kubbenin ön penceresi hazır gövde taşımaz; yeri ve ölçüsü vardır (karkasın boşluğu 105,2 cm, 13–183 cm). Adı, adımı ve
    kart yazısı aynıdır. Kubbenin iki yan penceresi (59/170, sabit cam) eskisi gibi hazır gövdeyle gelir."""
    _, d = sayfa_izi
    k = [e for e in d["ek"] if e["ad"] == "PVC pencere 105/170 (kubbe)"]
    assert len(k) == 1 and not {"mesh", "cam", "kanat"} & set(k[0]) and k[0]["adim"] == d["S"]["dograma"] and k[0]["sirali"] == "sonda"
    b = k[0]["bina_penceresi"]
    assert (b["aciklik"]["size"], b["aciklik"]["s"], b["aciklik"]["top"], round(b["aciklik"]["a1"] - b["aciklik"]["a0"], 1)) == ("105/170", 13, 183, 105.2)
    assert b["pano"]["o"] == "v" and b["pano"]["out"] == 1
    assert ["Kanat", "bir yanı açılır kanat, öteki yanı sabit cam"] in k[0]["satir"]
    yan = [e for e in d["ek"] if e["ad"] == "PVC pencere 59/170 (kubbe)"]
    assert len(yan) == 2 and all("mesh" in e and "cam" in e and "bina_penceresi" not in e and "kanat" not in e for e in yan)


def test_63m2_sekme_ve_secilebilen_pencereler(sayfa_izi):
    """63 m² rehberde sekme vardır; düzeni seçilebilen 6 pencere odası, ölçüsü ve cephesiyle listelenir. "Ön pencereler" ön cephedeki
    2 pencereyi, "Bütün pencereler" 6 pencereyi seçer. Parça sayısı 510, sayfa hatası yok."""
    s, _ = sayfa_izi
    assert s["hatalar"] == [] and s["sekme"] and s["parca"] == 510
    assert s["pencereler"] == PENCERELER
    assert s["dugmeler"] == [f"{i + 1} · {d['ad']}" for i, d in enumerate(TABLO["duzenler"])]
    assert s["dikkat"] == "DİKKAT: " + TABLO["metin"]["dikkat"]
    assert s["bos"] == [TABLO["metin"]["secilmedi"], TABLO["metin"]["dokun"]]
    assert s["on"] == ["Ön pencereler · 2 pencere", "Yatak odası 2 120/120 · Yaşama alanı 120/180"]
    assert s["hepsi"][0] == "Bütün pencereler · 6 pencere"


def test_63m2_duzen_yalniz_secili_pencerede(sayfa_izi):
    """Seçilen düzen yalnız seçili pencereye takılır: tek kanat (1 dönen kanat), iki kanat ortadan (2 dönen kanat), sürgülü (1 kayan kanat).
    Sahnede her pencerenin tek düzeni durur. Öteki pencereler evin kendi düzeninde kalır. "Evin kendi düzenine dön" hepsini ilk düzene getirir."""
    s, _ = sayfa_izi
    assert s["duzen"] == [[1, 1, 1, "don"], [2, 1, 2, "don,don"], [3, 1, 1, "kay"]]
    assert s["baska_pencere"] == [[0, 1, 1, "don"]] * 5
    assert s["hepsi_iki"] == [[2, 1, 2, "don,don"]] * 6
    assert s["kendi"] == [[0, 1, 1, "don"]] * 6


def test_63m2_dokununca_kamera_yaklasir_kart_acilmaz(sayfa_izi):
    """Sekme açıkken pencereye dokunmak o pencereyi seçer; kamera pencerenin merkezine bakar ve kural dosyasındaki uzaklıkta durur
    (dışarı 6,2 m, yana 1,6 m, yukarı 1,1 m). Kimlik kartı açılmaz. "Evin tamamı" bitmiş binanın bakışına döner. "Montaj adımları"
    sekmesinde dokunuş yine kimlik kartını açar."""
    s, _ = sayfa_izi
    u, km = s["uzaktan"], TABLO["kamera"]
    assert u["ad"] == "Kubbe ön penceresi · 105/170" and u["kamera"] != u["kamera_once"]
    yakin = lambda a, b: all(abs(x - y) <= 0.03 for x, y in zip(a, b))         # noqa: E731  m; kamera süzülerek durur
    assert yakin(u["kamera"][3:], u["hedef"])
    assert yakin([u["kamera"][i] - u["hedef"][i] for i in range(3)], [km["uzaklik_m"], km["yukari_m"], km["yan_m"]])   # kubbe sağ cephede: dışarı +x, yana +z
    assert [q["ad"] for q in s["dokunus"]] == [f"{o} · {ol}" for o, ol, _ in PENCERELER]
    assert [q["alt"] for q in s["dokunus"]] == [f"{c} cephe" for _, _, c in PENCERELER]
    assert not any(q["kart"] for q in s["dokunus"])
    assert yakin(s["tamami"], s["bitmis"]) and not yakin(s["tamami"], u["kamera"])
    assert s["adim_gorunur"] and s["adim_karti"] == "PVC pencere 120/120"


def test_63m2_kubbe_on_penceresi_sahnede(sayfa_izi):
    """Kubbenin ön penceresi sahnede binanın pencere koduyla kurulur ve önceki ölçülerini korur (BK-109; Lokman, 3 Aralık 2026 05:09:50 UTC:
    "aynı pencereleri kullanacaksın"): kasa boşluğun (105,2 cm) iki yanına 2,5 cm biner (en 110,2 cm); alt kenar 13 cm, kasa 10,5–185,5 cm;
    derinlik 9,65 cm (kasanın kanadı panonun dış yüzünden 0,8 cm dışarıda, açılır kanadın iç yüzüne kadar). Kanat içe açılır: açıkken
    pencerenin kutusu binanın içine doğru 30 cm'den çok büyür, dışarı büyümez."""
    s, _ = sayfa_izi
    k, a = s["kubbe_kapali"], s["kubbe_acik"]
    assert (k[1], k[4]) == (10.5, 185.5)
    assert round(k[5] - k[2], 1) == 110.2 and round(k[3] - k[0], 2) == 9.65
    assert a[3] == k[3] and k[0] - a[0] > 30 and a[1:3] == k[1:3] and a[4:] == k[4:]
