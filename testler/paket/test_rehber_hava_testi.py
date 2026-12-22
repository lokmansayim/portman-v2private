"""BK-158 · D-268: 63 m² montaj rehberinde "Hava testi" sekmesi (yağmur).

Lokman, 22 Aralık 2026 UTC: kart 08:38:17 "Yağmur, hemen şimdi"; kart 08:39:31 "Onaylıyorum" (ölçü: "Su hesabı farkı en çok %2, içeri
giren su 0 L, yere düşen en çok %2, telefonda saniyede en az 30 kare, 508 parça aynen."); 08:39:49 "63 m² yi güncelledik tekrar bak en son
halini al".

Hakem:
- Neyle: `kurallar/rehber/hava_testi.json` › `olcu` (Lokman'ın onayladığı ölçü) ve komutun çıkardığı sayfa.
- Hangi ölçüyle: (1) sekme yalnız `evler` listesindeki evde vardır, öteki evin sayfası değişmez; (2) sekme açılıp kapanınca 508 parçanın
  yeri ve görünürlüğü, ışık, sis, zemin ve ön onay sayfası eskisi gibidir; (3) başlangıç ayarıyla 36 saniyelik yağmurda su hesabı farkı en
  çok %2, içeri giren su 0 L, yere düşen su en çok %2; (4) çatıya deneme deliği açılınca ya da bir çatı sacı kaldırılınca içeri su girer
  (ölçü körse bu test kırılır); (5) inişe giren litrenin tamamı ağızdan çıkar ve serbest düşüşün gösterdiği yere iner (fark en çok %2).
- Telefonda saniyede 30 kare burada ölçülmez (CI'da ekran kartı yoktur); Lokman telefonunda sayfadaki "Akıcılık" satırından okur.

36 saniyelik koşu ikinci çözücüyledir (`hava_testi_cozucu.c`, işlemcide). Önce sağanakta (akan suda) sayfanın çözücüsüyle hücre hücre kıyaslanır.
Tarayıcı testleri Node, Playwright ve three.js 0.160.0 (`THREE_DIR`) ister; uzun koşu ayrıca gcc ister; yoksa atlanır.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz, sayfa  # noqa: E402

TABLO = json.loads((KOK / "kurallar" / "rehber" / "hava_testi.json").read_text(encoding="utf-8"))
OLCU = TABLO["olcu"]
REHBER = KOK / "araclar" / "paket" / "rehber"
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
R62 = Path(__file__).with_name("rehber62") / "veri.json"
YER, CATI, INIS = 0, 1, 2
UZUN_SN = 36
LITRE = 0.01 * 0.01 * 1000          # 1 m su yüksekliğinin 1 cm'lik hücredeki litresi


def _veri(s: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="pafta">(.*?)</script>', s, re.S).group(1).replace("<\\/", "</"))


def test_kural_kaydi():
    """Kural dosyası Lokman'ın sözlerini saatiyle ve onayladığı ölçüyü sayıyla taşır. Derenin alın sacına bitişik sayılması onaysız kabuldür."""
    assert TABLO["durum"] == "lokman" and TABLO["karar"] == "D-268" and TABLO["is_emri"] == "BK-158"
    for s in ("08:38:17", "Yağmur, hemen şimdi", "08:39:31", "Onaylıyorum", "08:39:49", "63 m² yi güncelledik tekrar bak en son halini al"):
        assert s in TABLO["kaynak"], s
    assert {k: v for k, v in OLCU.items() if k not in ("durum", "aciklama")} == {
        "su_hesabi_farki_en_cok": 0.02, "iceri_giren_L": 0, "yere_dusen_en_cok": 0.02, "telefon_kare_sn_en_az": 30, "parca": 508}
    assert TABLO["kare_hedefi"] == OLCU["telefon_kare_sn_en_az"]
    assert [TABLO["yagmur"][k]["ilk"] for k in ("siddet", "ruzgar", "yon")] == [60, 15, 225]
    assert TABLO["dere_alin_bitisik"]["durum"] == "lokman" and TABLO["dere_alin_bitisik"]["deger"] is True and "10:11:05" in TABLO["dere_alin_bitisik"]["kaynak"]
    assert TABLO["inis_suyu"]["durum"] == "lokman" and "10:11:57" in TABLO["inis_suyu"]["kaynak"] and TABLO["inis_suyu"]["hesap"]["durum"] == "varsayim"
    assert TABLO["olcu_tanimi"]["durum"] == "varsayim" and "Kubbenin deresi yoktur" in TABLO["olcu_tanimi"]["yere_dusen"]
    for y in ("laboratuvar su testi değildir", "1 cm'den dar açıklığı ve sac bindirmesinin altını görmez", "duvarı, pencereyi ve kapıyı denemez", "5 mm aralığı kapalı sayar"):
        assert y in TABLO["metin"]["dikkat"], y


def test_yalniz_listedeki_evde():
    """Sekmenin verisi ve kodu yalnız `evler` listesindeki evin sayfasına girer (63 m²). Öteki evin sayfasında yer işareti de kalmaz."""
    assert TABLO["evler"] == ["TK-11"]
    assert sayfa.hava_testi_tablosu("P8501") == {} and sayfa.hava_testi_tablosu(None) == {}
    v62 = json.loads(R62.read_text(encoding="utf-8"))
    oteki, bizim = sayfa.metin(v62), sayfa.metin({**v62, "kod": "TK-11"})
    sahne = (REHBER / "sahne.js").read_text(encoding="utf-8")
    assert sahne.count(sayfa.HAVA_YERI) == 1
    assert "hava_testi" not in _veri(oteki) and "__hava" not in oteki and sayfa.HAVA_YERI not in oteki
    once, sonra = sahne.split(sayfa.HAVA_YERI)
    assert once[-3000:] + sonra.split("__GORSELLER__")[0] in oteki          # işaretin yerinde öteki evde hiçbir şey yoktur
    assert _veri(bizim)["hava_testi"]["sekme"] == "Hava testi" and (REHBER / "hava_testi.js").read_text(encoding="utf-8") in bizim


@pytest.fixture(scope="module")
def olcum(tmp_path_factory):
    neden = iz.hazir()
    if neden:
        pytest.skip(f"rehber izi: {neden}")
    k = tmp_path_factory.mktemp("hava")
    r = subprocess.run([sys.executable, "-m", "araclar.paket", "TK-11", str(k / "c"), "--is-emri", str(IE), "--tavan", "ters"],
                       cwd=KOK, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    html = next((k / "c").rglob("*_montaj_rehberi.html"))
    r = subprocess.run(["node", str(REHBER / "hava_testi_iz.js"), str(html), str(k / "iz")], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    s = json.loads((k / "iz" / "iz.json").read_text(encoding="utf-8"))
    s["harita"] = np.fromfile(k / "iz" / "harita.bin", np.float32).reshape(s["H"], s["W"], 4)
    s["durum"] = np.fromfile(k / "iz" / "durum.bin", np.float32).reshape(s["H"], s["W"], 4)
    s["oda"] = np.fromfile(k / "iz" / "ic.bin", np.uint8).reshape(s["H"], s["W"]) == 1
    s["klasor"], s["veri"] = k, _veri(html.read_text(encoding="utf-8"))
    return s


@pytest.fixture(scope="module")
def cozucu(olcum):
    """İkinci çözücü: (süre sn, mm/saat) → (su derinliği m, biriken su m), hücre başına."""
    if not shutil.which("gcc"):
        pytest.skip("gcc yok")
    k, s = olcum["klasor"], olcum
    r = subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-fopenmp", str(Path(__file__).with_name("hava_testi_cozucu.c")), "-o", str(k / "cozucu"), "-lm"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]

    def kos(sn: float, mm: float) -> np.ndarray:
        subprocess.run([str(k / "cozucu"), str(k / "iz" / "harita.bin"), str(s["W"]), str(s["H"]), str(mm), str(sn), str(s["DT"]), str(k / "c.bin")],
                       check=True, timeout=1200)
        return np.fromfile(k / "c.bin", np.float32).reshape(2, s["H"], s["W"])
    return kos


def test_63m2_sekme_acilir_kapanir_sahne_aynen_doner(olcum):
    """Sekme açılınca hava değişir; kapanınca ışık, sis, zemin, ön onay sayfası, kamera sınırı ve 508 parçanın yeri ile görünürlüğü eskisi gibidir."""
    s = olcum
    assert s["hatalar"] == [] and s["sekme"]
    assert s["once"]["parca"] == OLCU["parca"] == 508
    assert s["acikken"]["hava"] and s["acikken"]["pano"] == "block" and s["acikken"]["isik"] != s["once"]["isik"] and s["acikken"]["sayfa"] == [False]
    assert s["acikken"]["parcalar"] == s["once"]["parcalar"]
    assert s["sonra"] == s["once"]


def test_63m2_harita_rehberin_parcalarindan(olcum):
    """Harita 63 m²'nin çatısını taşır: 4 iniş ağzı ve kubbe bulunur. Yağış alanı, derelerin veri dosyasındaki yerinden hesaplanan çatı
    dikdörtgeniyle %3 içinde aynıdır. Kapalı sayılan dere aralığı yalnız veranda köşesindeki 10 hücredir (10 cm); örtüde başka açıklık
    2 hücredir (kırma mahyasının üst ucu, evin dışında). Yeni bir açıklık sessizce geçemez."""
    s, T = olcum, olcum["harita"]
    assert s["ayar"] == [60, 15, 225] and len(s["inis"]) == 4 and min(s["inis"]) >= 25 and s["kubbe"]
    h = {q["ad"]: q for q in s["veri"]["dere"]["hatlar"]}
    on, arka, yan = h["ana çatı ve sağ cumba ön"], h["ana çatı arka"], h["veranda çatısı"]
    dere = 16.5                                                                              # cm, derenin eni
    m2 = ((yan["kenar"] - on["a0"]) * (arka["kenar"] - on["kenar"]) + 2 * on["pafta"] * dere + yan["pafta"] * dere) / 1e4
    assert s["alan"] == pytest.approx(m2, rel=0.03)
    assert s["aralik"] == TABLO["dere_alin_bitisik"]["en_cok_hucre"] == 10
    assert s["acik"] == 2 and s["cizgi"] <= 4
    assert s["alan60"][1] > s["alan60"][0] > s["alan"]                                       # rüzgâr sürgüsü ucuna kadar etkilidir
    acik = (np.rint(T[..., 1]) == YER) & (T[..., 3] > 0)
    assert int(acik.sum()) == 2 and not (acik & s["oda"]).any()
    assert not (s["oda"] & (np.rint(T[..., 1]) == YER)).any()                                # odaların üstünde çatının örtmediği hücre yok


def test_63m2_sayfanin_su_hesabi(olcum):
    """Sayfanın kendi çözücüsünde su kaybolmaz ve çoğalmaz. Sonuç yazısı "İçeri giren su yok: 0 L" der."""
    a = olcum["say"]
    for q in (a, olcum["sel"], olcum["delik"], olcum["sacsiz"], olcum["canli"]):
        assert q["fark"] <= OLCU["su_hesabi_farki_en_cok"]
    assert a["ic"] == olcum["sel"]["ic"] == OLCU["iceri_giren_L"]
    assert a["beklenen"] == pytest.approx(olcum["alan"] * 60 / 3600 * a["t"], rel=1e-3)      # m² × mm/saat ÷ 3600 = L/sn
    assert olcum["yazi"][0] == TABLO["metin"]["hesap"]["iceri_yok"]


def test_63m2_acik_catidan_iceri_su_girer(olcum):
    """Ölçü kör değildir. Çatıya 30 × 30 cm deneme deliği açılınca içeri su girer ve sayfa odanın adını yazar. Bir çatı sacı kaldırılınca su
    sacın altındaki nem bariyerinde dursa da içeri girmiş sayılır."""
    d, k = olcum["delik"], olcum["sacsiz"]
    assert d["ic"] >= 0.09 * 60 / 3600 * d["t"] * 0.98          # en az deliğe doğrudan yağan su (0,09 m²)
    assert olcum["delikYazi"][0].startswith("İçeri giren su: ") and olcum["delikYazi"][1].startswith("Yaşama alanı. ")
    assert k["acik"] > 5000 and k["ic"] > d["ic"] and olcum["sacsizYazi"][0].startswith("İçeri giren su: ")


def test_63m2_su_gorunur_ve_sayfanin_dongusu_isler(olcum):
    """Su yüzeyi ekrana çizilir (vadi bakışında görünen piksellerin en az %5'i suyla değişir). Sayfanın kendi döngüsünde su ilerler. Sürgüde ok
    tuşu yalnız değeri değiştirir; sekme açık kalır."""
    a, b = (np.asarray(Image.open(olcum["klasor"] / "iz" / ad).convert("RGB"), np.int16) for ad in ("su_var.png", "su_yok.png"))
    assert a.shape == b.shape and float((np.abs(a - b).max(axis=2) > 12).mean()) >= 0.05
    assert olcum["canli"]["t"] > 0
    assert olcum["surgu"] == {"yagmur": 60 + TABLO["yagmur"]["siddet"]["adim"], "acik": True}


def test_63m2_inis_suyu_kendi_akisinda(olcum):
    """İniş ağzından çıkan su havada ve yerde fizikle akar (Lokman, 22 Aralık 2026 10:11:57 UTC: "dere inişlerinden gelen su çatıdan akan su
    gibi kendi fiziksel akışında gelmiyor"). Beklenen değerler burada ayrıca hesaplanır: borudaki süre Wyly ve Eaton'ın son hızından, ağızdaki
    hız Manning'den, düştüğü yer serbest düşüşten. Boruya giren litrenin tamamı yere iner; evin altına su girmez."""
    q, g, yer_y = 0.25e-3, 9.81, -0.1                                                        # m³/sn, m/sn², zeminin kotu (m)
    assert len(olcum["agiz"]) == 4
    for a in olcum["agiz"]:
        cap = 2 * a["en"] * a["kalin"] / (a["en"] + a["kalin"])
        boru = (a["ust"][1] - a["cikis"][1]) / (0.3048 * 3 * (q * 15850.3 / (cap / 0.0254)) ** 0.4)
        egim = -a["eksen"][1]
        derin = (q * 0.012 / (a["en"] * egim ** 0.5)) ** 0.6
        hiz = q / (a["en"] * derin)
        ileri = sum(a["eksen"][k] * a["yon"][k] for k in (0, 2))                             # eğik ağzın eksen yönü: ileri ve aşağı
        taban = a["kalin"] / 2 - derin / 2                                                   # su borunun alt yüzünde akar, eksende değil
        dus = a["cikis"][1] - taban * ileri - yer_y
        sure = (-hiz * egim + ((hiz * egim) ** 2 + 2 * g * dus) ** 0.5) / g
        yatay = ileri * hiz * sure - taban * egim
        git = sum((a["vurus"][k] - a["cikis"][k]) * a["yon"][k] for k in (0, 2))
        print("İNİŞ AĞZI: borudaki süre", round(boru, 2), "ağızda hız", round(hiz, 2), "ilk su", round(a["ilk"], 2), "beklenen", round(boru + sure, 2),
              "düştüğü yer cm", round(git * 100, 1), "beklenen", round(yatay * 100, 1), "yerde L", round(a["yerde"], 4))
        assert a["ilk"] == pytest.approx(boru + sure, abs=0.15)
        assert max(abs(a["bas"][k] - a["cikis"][k]) for k in range(3)) <= 0.04               # akış borunun ağzından başlar, havada asılı durmaz
        assert git == pytest.approx(yatay, abs=0.02) and a["vurus"][1] == pytest.approx(yer_y, abs=0.005)
        assert a["bitti"] and a["yerde"] == pytest.approx(0.5, rel=OLCU["su_hesabi_farki_en_cok"])
        assert a["evde"] == 0 and a["uzak"] > git                                            # yerdeki su duvardan dışa yayılır


def test_63m2_iki_cozucu_ayni(olcum, cozucu):
    """İkinci çözücü sayfanın çözücüsüyle aynı suyu verir. Kıyas 1 saniyelik sağanaktadır (10.000 mm/saat): su akar, derelere ve inişlere ulaşır.
    Çatı hücrelerinin %99,9'unda derinlik farkı 0,05 mm'yi geçmez; toplam derinlik ile biriken su binde 1 içinde aynıdır."""
    h, bir = cozucu(olcum["sel"]["t"], 10000)
    tur, g = np.rint(olcum["harita"][..., 1]), olcum["durum"]
    fark = np.abs(g[..., 0] - h)[tur == CATI]
    print("İKİ ÇÖZÜCÜ: derinlik farkı mm %99,9", float(np.quantile(fark, 0.999)) * 1e3, "en çok", float(fark.max()) * 1e3)
    assert float(np.quantile(fark, 0.999)) <= 5e-5
    assert float(h[tur == CATI].sum()) == pytest.approx(float(g[..., 0][tur == CATI].sum()), rel=1e-3)
    for t in (YER, INIS):
        assert float(bir[tur == t].sum()) == pytest.approx(float(g[..., 3][tur == t].sum()), rel=1e-3) and float(bir[tur == t].sum()) > 0


def test_63m2_onaylanan_olcu_36_saniye(olcum, cozucu):
    """Başlangıç ayarıyla 36 saniye yağmur: su hesabı farkı en çok %2, içeri giren su 0 L, yere düşen su en çok %2; dört iniş de su indirir.
    Kubbeden damlayan su ayrı yazılır (kubbenin deresi yoktur; `olcu_tanimi`)."""
    T, tur = olcum["harita"], np.rint(olcum["harita"][..., 1])
    h, bir = cozucu(UZUN_SN, olcum["ayar"][0])
    yer, kubbe = tur == YER, (tur == YER) & (np.rint(T[..., 2]) == 1)
    L = lambda m, a=bir: float(a[m].astype(np.float64).sum()) * LITRE          # noqa: E731
    sonuc = {"duran": L(tur == CATI, h), "inis": [L((tur == INIS) & (T[..., 3] == k)) for k in range(4)], "kubbe": L(kubbe & ~olcum["oda"]),
             "iceri": L(yer & olcum["oda"]), "yere": L(yer & ~kubbe & ~olcum["oda"])}
    toplam = sonuc["duran"] + sum(sonuc["inis"]) + sonuc["kubbe"] + sonuc["iceri"] + sonuc["yere"]
    beklenen = olcum["alan"] * 60 / 3600 * UZUN_SN
    print("HAVA TESTİ", UZUN_SN, "sn:", json.dumps({**sonuc, "toplam": toplam, "beklenen": beklenen}, ensure_ascii=False))
    assert abs(toplam - beklenen) / beklenen <= OLCU["su_hesabi_farki_en_cok"]
    assert sonuc["iceri"] == OLCU["iceri_giren_L"]
    assert sonuc["yere"] / toplam <= OLCU["yere_dusen_en_cok"]
    assert min(sonuc["inis"]) > 1
