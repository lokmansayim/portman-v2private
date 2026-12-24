"""BK-161, BK-162 · D-271, D-272: 63 m² evin montaj rehberinde Fener sekmesi ve Fener deneme sayfası.

Lokman, 22 Aralık 2026 UTC: 16:32:27 "hazırla"; kart 16:37:05 "Onaylıyorum" (ölçü: "508 parça aynen kalır. Işıkta görünen parçanın adı yazılır,
görünmeyen yazılmaz. Işığın dışında ev kapalı kalır. Telefonda en az 30 kare/sn."). 23 Aralık 2026 UTC 05:45:34 "ekle" (Fener 63 m² rehbere sekme olarak girer).

Hakem:
- Neyle: `kurallar/rehber/fener.json` › `olcu` (Lokman'ın onayladığı ölçü) ve 63 m² evin onaylı montaj rehberi (510 parça; D-274'e kadar 508).
- Hangi ölçüyle: (1) sekme rehberde yalnız `evler` listesindeki evde vardır, deneme sayfası yalnız `deneme_evler` listesindeki evde kurulur; öteki
  evlerin rehberi Fener'in verisini de kodunu da taşımaz; rehber montaj adımlarıyla açılır, öteki dört sekme Fener'den sonra eski hâlindedir;
  (2) sekme açılıp kapanınca 510 parçanın adı, yeri ve görünürlüğü ile ışık, sis, zemin ve ön onay sayfası eskisi gibidir; (3) 15 noktada
  ışığın değdiği yerin en az %1'ini kaplayan her parça listededir, listedeki her parça ışıkta görünür; (4) ışığın değmediği yerde görünen
  parça, fener yokken görünen parçadır; (5) renk ve pencere düzeni seçilmişse ışıkta o renk ve o pencere görünür.
- (3) ve (4)'te iki ayrı hesap kıyaslanır: sayfanın listesi ışın atarak (işlemci), kıyas ise ekran kartının çizdiği her pikselin parça numarasıyla.
- Onaylı hedef örnek: `rehber_fener_onayli/hedef.json` (Lokman, 22 Aralık 2026 22:03:17 kartı "Onaylıyorum"; soru: "Fener'in görünüşü bu hâliyle
  kalsın mı?"). Sayfanın ayarları ve 15 noktada yazılan adlar bu örnekle kıyaslanır; hedef yalnız Lokman'ın onayıyla değişir (D-02).
- Telefonda saniyede 30 kare burada ölçülmez (CI'da ekran kartı yoktur); Lokman telefonunda sayfadaki "Akıcılık" satırından okur.

Tarayıcı testleri Node, Playwright ve three.js 0.160.0 (`THREE_DIR`) ister; yoksa atlanır.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz, sayfa  # noqa: E402

TABLO = json.loads((KOK / "kurallar" / "rehber" / "fener.json").read_text(encoding="utf-8"))
OLCU, TANIM = TABLO["olcu"], TABLO["olcu_tanimi"]
REHBER = KOK / "araclar" / "paket" / "rehber"
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
R62 = Path(__file__).with_name("rehber62") / "veri.json"
HEDEF = json.loads((Path(__file__).with_name("rehber_fener_onayli") / "hedef.json").read_text(encoding="utf-8"))
KIRINTI = 0.008                                                   # listenin eşiği %0,4'tür; iki makinede eşiğin iki yanına düşebilen pay
DOKU = {1: "EPS", 2: "OSB", 3: "izolasyon", 4: "betopan"}          # kural dosyasındaki `doku` → listede geçmesi gereken ad
KENAR = 5                                                         # piksel: ışığın tam kenarında iki çizimin yuvarlama payı


def _veri(s: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="pafta">(.*?)</script>', s, re.S).group(1).replace("<\\/", "</"))


def test_kural_kaydi():
    """Kural dosyası Lokman'ın sözlerini saatiyle ve onayladığı ölçüyü sayıyla taşır. Oturumun kendi seçimleri (katman payı, ışık, tur) varsayımdır."""
    assert TABLO["durum"] == "lokman" and TABLO["karar"] == "D-271, D-272" and TABLO["is_emri"] == "BK-161, BK-162"
    for s in ("16:32:27", "hazırla", "16:37:05", "Onaylıyorum", "508 parça aynen kalır. Işıkta görünen parçanın adı yazılır, görünmeyen yazılmaz. Işığın dışında ev kapalı kalır. Telefonda en az 30 kare/sn."):
        assert s in TABLO["kaynak"], s
    assert {k: v for k, v in OLCU.items() if k not in ("durum", "aciklama")} == {
        "parca": 510, "gorunen_yazilir": True, "isik_disi_kapali": True, "telefon_kare_sn_en_az": 30}
    assert "22:03:17" in TABLO["kaynak"] and "Fener'in görünüşü bu hâliyle kalsın mı?" in TABLO["kaynak"]
    assert '05:45:34 "ekle"' in TABLO["kaynak"] and "Fener'i 63 m² rehbere sekme olarak eklememi isterseniz" in TABLO["kaynak"]
    assert '06:37:07 "Onaylıyorum"' in TABLO["kaynak"] and "Fener, 63 m² rehberde bu hâliyle beşinci sekme olsun mu?" in TABLO["kaynak"]
    assert TABLO["kare_hedefi"] == OLCU["telefon_kare_sn_en_az"]
    assert {TABLO[k]["durum"] for k in ("olcu_tanimi", "isik", "katmanlar", "tur")} == {"varsayim"}
    assert (TANIM["gorunen_pay_en_az"], TANIM["liste_payi"]) == (0.01, 0.004)
    assert "Elektrik ve su tesisatı bu modelde yoktur" in TABLO["metin"]["dikkat"] and "deneme sayfasıdır" in TABLO["metin"]["dikkat"]


def test_onayli_ayarlar():
    """Işık, katmanların açılma payı, bakışlar, tur ve sayfanın yazıları Lokman'ın baktığı sayfadaki gibidir."""
    assert HEDEF["onay"]["saat"] == "2026-12-22 22:03:17 UTC" and HEDEF["onay"]["soz"] == "Onaylıyorum"
    for k, v in HEDEF["ayar"].items():
        assert TABLO[k] == v, k


def test_yalniz_63m2_rehberinde(tmp_path):
    """Sekme rehberin kendisinde yalnız 63 m² evdedir; öteki evin rehberi Fener'in verisini de kodunu da taşımaz. Rehberin yazılarında "deneme" sözü
    yoktur ve sayfa Fener'le açılmaz. Deneme sayfası da yalnız 63 m² evin rehberinden kurulur."""
    assert TABLO["evler"] == TABLO["deneme_evler"] == ["TK-11"] and set(TABLO["rehber_metin"]) == {"baslik", "dikkat"} <= set(TABLO["metin"])
    assert sayfa.fener_tablosu("P8501") == sayfa.fener_tablosu("P8501", True) == sayfa.fener_tablosu(None) == sayfa.fener_tablosu(None, True) == {}
    v = json.loads(R62.read_text(encoding="utf-8"))
    kod = (REHBER / "fener.js").read_text(encoding="utf-8")
    oteki, bizim, deneme = sayfa.metin(v), sayfa.metin({**v, "kod": "TK-11"}), sayfa.metin({**v, "kod": "TK-11"}, deneme=True)
    assert "fener" not in _veri(oteki) and "__fener" not in oteki
    f, d = _veri(bizim)["fener"], _veri(deneme)["fener"]
    assert kod in bizim and f["basta"] is False and f["sekme"] == "Fener" and f["baslik"] == "Bitmiş bina"
    assert "Elektrik ve su tesisatı bu modelde yoktur" in f["dikkat"] and "deneme" not in json.dumps(f, ensure_ascii=False).lower()
    assert kod in deneme and d["basta"] is True and "deneme sayfasıdır" in d["dikkat"]
    assert {k for k in d if d[k] != f[k]} == {"baslik", "dikkat", "basta"} and d.keys() == f.keys()
    for x in (f, d):
        assert not re.search(r"d-2\d\d|varsayim|lokman", json.dumps(x, ensure_ascii=False).lower())      # kuralın açıklaması sayfaya girmez
    (tmp_path / "62.html").write_text(oteki, encoding="utf-8")
    with pytest.raises(SystemExit, match="kurulmaz"):
        sayfa.fener_sayfasi(tmp_path / "62.html", tmp_path / "f.html")
    assert not (tmp_path / "f.html").exists()


@pytest.fixture(scope="module")
def olcum(tmp_path_factory):
    neden = iz.hazir()
    if neden:
        pytest.skip(f"rehber izi: {neden}")
    k = tmp_path_factory.mktemp("fener")
    r = subprocess.run([sys.executable, "-m", "araclar.paket", "TK-11", str(k / "c"), "--is-emri", str(IE), "--tavan", "ters"],
                       cwd=KOK, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    rehber = next((k / "c").rglob("*_montaj_rehberi.html"))
    once = rehber.read_bytes()
    r = subprocess.run([sys.executable, "-m", "araclar.paket.rehber.sayfa", "--fener", str(rehber), str(k / "fener.html")], cwd=KOK, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    # ölçü ve sekmeler rehberin kendisinde, fare ve parmak deneme sayfasında koşar (iki sayfanın Fener kodu aynıdır). Her iş ayrı tarayıcıdır ve
    # birbirine bağlı değildir; aynı anda en çok ikisi koşar (en uzunu önce).
    isler = {"kullanim": (k / "fener.html", "kullanim"), "olcu": (rehber, "olcu"), "sekme2": (rehber, "sekmeler", "tabHav"), "sekme1": (rehber, "sekmeler", "tabAdim,tabRenk,tabPen")}

    def kos(ad: str) -> dict:
        sy, tur, *ek = isler[ad]
        r = subprocess.run(["node", str(REHBER / "fener_iz.js"), str(sy), str(k / ad), tur, *ek], capture_output=True, text=True, timeout=900)
        assert r.returncode == 0, (ad, (r.stdout + r.stderr)[-2000:])
        return json.loads((k / ad / f"{tur}.json").read_text(encoding="utf-8"))

    with ThreadPoolExecutor(2) as h:
        s = dict(zip(isler, h.map(kos, isler)))
    s["rehber"], s["rehber_once"], s["deneme"] = rehber.read_bytes(), once, (k / "fener.html").read_text(encoding="utf-8")
    return s


def test_63m2_rehber_ve_deneme_sayfasi(olcum):
    """Deneme sayfası üretilince rehber dosyası bayt bayt aynıdır. İki sayfanın farkı yalnız Fener'in verisi ve sayfanın başlığıdır; kod aynıdır."""
    assert olcum["rehber"] == olcum["rehber_once"]
    taban, deneme = olcum["rehber"].decode("utf-8"), olcum["deneme"]
    v, t = _veri(deneme), _veri(taban)
    fener, f = v.pop("fener"), t.pop("fener")
    assert v == t and fener["bakislar"] == f["bakislar"] == TABLO["bakislar"]
    kod = "\n" + (REHBER / "fener.js").read_text(encoding="utf-8")
    assert deneme.count(kod) == taban.count(kod) == 1
    assert deneme.startswith("<!DOCTYPE html>") and f"<title>{TABLO['sayfa']['baslik']}</title>" in deneme and TABLO["sayfa"]["baslik"] not in taban
    bol = lambda s: s.split("<meta name=\"viewport\"", 1)[1].split('id="pafta">', 1)[0] + s.split('id="pafta">', 1)[1].split("</script>", 1)[1]
    assert bol(deneme) == bol(taban)


def test_63m2_rehber_montaj_adimiyla_acilir(olcum):
    """Rehber montaj adımlarıyla açılır, Fener beşinci sekmedir. Deneme sayfası Fener'le açılır."""
    a, d = olcum["sekme1"]["acilis"], olcum["kullanim"]["acilis"]
    assert a == {"basta": False, "acik": False, "sekme": ["tabAdim"], "sekmeler": ["tabAdim", "tabRenk", "tabPen", "tabHav", "tabFen"]}
    assert d == {**a, "basta": True, "acik": True, "sekme": ["tabFen"]}


def test_63m2_oteki_sekmeler_aynen(olcum):
    """Dört sekmeden Fener'e geçilir, çatı gizlenir, geri dönülür: ışık, sis, zemin, çatı, 510 parça, seçili sekme ve pano eskisi gibidir. Fener
    seçilen dış rengi ve pencere düzenini gösterir. Montajın ortasındaki adımdan geçilince bitmiş bina gelir."""
    g = {**olcum["sekme1"]["gecis"], **olcum["sekme2"]["gecis"]}
    PANO = {"tabAdim": [], "tabRenk": ["renkPane"], "tabPen": ["penPane"], "tabHav": ["havPane"]}
    assert list(g) == list(PANO) and olcum["sekme1"]["hatalar"] == olcum["sekme2"]["hatalar"] == []
    for t, x in g.items():
        o, f = x["once"], x["fener"]
        assert o["sekme"] == [t] and o["panolar"] == PANO[t] and not o["kopya"] and o["cati"] == "false", t
        assert x["catisiz"] == "true" and x["sonra"] == o, (t, [k for k in o if o[k] != x["sonra"][k]])
        assert f["sekme"] == ["tabFen"] and f["panolar"] == ["fenPane"] and f["kopya"] and f["parca"] == 510 and not any(f["gruplar"]), t
        assert (f["kopyaAg"], f["kopyaKose"], f["kopyaRenk"]) == (o["ag"], o["kose"], o["renk"]), t                 # kopya, sekmenin gösterdiği evdir
        assert max(abs(a - b) for a, b in zip(f["kopyaYer"], o["yer"])) < 1, t                                      # bütün köşelerin yer toplamı (194.000 köşe, m)
    a, r, p = (g[t]["once"] for t in ("tabAdim", "tabRenk", "tabPen"))
    assert a["renk"] != r["renk"] and r["renk"] == p["renk"]                                                        # renk seçimi işledi (ölçü kör değil)
    assert set(a["pencere"]) == {0} and set(p["pencere"]) == {2} and a["kose"] != p["kose"] and a["parcalar"] != p["parcalar"]
    o = olcum["sekme1"]["ortadan"]
    assert any(o["once"]) and not all(o["once"]) and o["kopyaAg"] == p["ag"] and o["sekme"] == ["tabFen"]


def test_63m2_510_parca_aynen(olcum):
    """Sekme açılınca 510 parçanın kopyası çizilir; kapanınca kopya silinir ve sahne eski hâline döner (çatı Fener'de gizlenmişse geri gelir)."""
    s = olcum["olcu"]
    assert s["hatalar"] == [] and olcum["kullanim"]["hatalar"] == []
    assert s["once"]["parca"] == s["kopya"] == OLCU["parca"] == 510
    a, o = s["acikken"], s["once"]
    assert a["kopya"] and a["pano"] == "block" and a["zemin"] != o["zemin"] and a["isik"] != o["isik"] and not any(a["gruplar"])
    assert a["parcalar"] == o["parcalar"]
    assert not o["kopya"] and o["pano"] == "none" and all(o["gruplar"])
    assert s["sonra"] == s["once"]


def test_63m2_isikta_gorunen_yazilir(olcum):
    """15 noktada: ışığın değdiği yerin en az %1'ini kaplayan her parça listededir; listedeki her parça ekranda görünür. Katman adları da
    (EPS, OSB, izolasyon, betopan) ekran kartının çizdiği dokuyla tutar."""
    s = olcum["olcu"]
    assert len(s["noktalar"]) == 15
    for n in s["noktalar"]:
        assert n["isikta"] > 5000, n["ad"]
        pay = {int(p): v / n["isikta"] for p, v in n["pay"].items()}
        liste = {q["p"]: q for q in n["liste"]}
        eksik = [(s["adlar"][p], round(v, 4)) for p, v in pay.items() if v >= TANIM["gorunen_pay_en_az"] and p not in liste]
        fazla = [(q["ad"], q["pay"]) for p, q in liste.items() if p not in pay]
        assert not eksik and not fazla, (n["ad"], "listede yok", eksik, "ekranda yok", fazla)
        assert all(q["ad"] == s["adlar"][p] and abs(q["pay"] - pay[p]) < 0.03 for p, q in liste.items()), n["ad"]
        assert set(n["yazi"]) == {q["ad"] for q in n["liste"]} and n["rozet"].startswith(f"{len(liste)} ")
        for k, v in n["katman"].items():
            p, d = map(int, k.split("|"))
            if v / n["isikta"] >= TANIM["gorunen_pay_en_az"]:
                assert any(DOKU[d].lower() in ad.lower() for ad, _ in liste[p]["katman"]), (n["ad"], s["adlar"][p], DOKU[d])
        katmanlar = {ad for q in n["liste"] for ad, _ in q["katman"]}
        assert n["etiket"] and set(n["etiket"]) <= katmanlar


def test_63m2_onayli_hedefle_ayni(olcum):
    """15 noktada yazılan parçalar, katmanları ve payları onaylı hedef örnekteki gibidir."""
    n = {q["ad"]: q for q in olcum["olcu"]["noktalar"]}
    assert list(n) == list(HEDEF["noktalar"])
    for k, h in HEDEF["noktalar"].items():
        cikan, beklenen = {q["p"]: q for q in n[k]["liste"]}, {q["p"]: q for q in h["parcalar"]}
        assert n[k]["cap"] == h["cap"], k
        assert not [(q["ad"], q["pay"]) for p, q in {**cikan, **beklenen}.items() if (p in cikan) != (p in beklenen) and q["pay"] >= KIRINTI], k
        for p in cikan.keys() & beklenen.keys():
            c, b = cikan[p], beklenen[p]
            assert c["ad"] == b["ad"] and abs(c["pay"] - b["pay"]) < 0.01, (k, c["ad"], c["pay"], b["pay"])
            assert not {a for a, v in c["katman"] if v >= KIRINTI} - set(b["katman"]), (k, c["ad"])


def test_63m2_isigin_disinda_ev_kapali(olcum):
    """Işığın değmediği yerde her pikselde aynı parça görünür. Işığın değdiği yerde ev gerçekten açılır (ölçü körse bu test kırılır)."""
    for n in olcum["olcu"]["noktalar"]:
        assert n["dis"] > 300_000 and n["disFark"] <= KENAR, (n["ad"], n["disFark"])
        assert n["kesik"] > 500, n["ad"]


def test_63m2_duvarin_ve_catinin_ici(olcum):
    """Duvarda EPS ve H profili, çatıda nem bariyeri, OSB, aşık, makas ve izolasyon görünür. Açılan trapez sac çatının ortasında listede yoktur."""
    n = {q["ad"]: q for q in olcum["olcu"]["noktalar"]}
    ad = lambda k: {q["ad"] for q in n[k]["liste"]}
    kat = lambda k: {a for q in n[k]["liste"] for a, _ in q["katman"]}
    assert ad("Duvar") == {"100'lük yapıştırma dolu pano", "H 100 dübelli & kulaklı (dış pano eki)"}
    assert {"EPS (strafor) · 84 mm", "İç betopan · 8 mm"} <= kat("Duvar") and "EPS (strafor) · 44 mm" in kat("İç duvar")
    for k in ("Duvar", "Köşe", "Veranda duvarı", "Veranda ön duvarı"):                  # evin dışından bakılınca delikte duran levha iç yüzdür
        pay = {a: v for q in n[k]["liste"] if "dolu pano" in q["ad"] for a, v in q["katman"]}
        assert pay["İç betopan · 8 mm"] > pay.get("Dış betopan · 8 mm", 0), (k, pay)
    assert ad("Çatı") == {"Nem bariyeri", "OSB 11 mm", "Aşık (omega)", "Makas (orta)", "Çatı izolasyonu · 10 cm rulo cam yünü"}
    assert any(a.startswith("Kubbe makası") for a in ad("Kubbe")) and "Kubbe tavanı alçıpanı" in ad("Kubbe")


def test_63m2_fare_dugme_parmak(olcum):
    """Fener fareyi izler, tıklayınca asılır, ev dönerken yerinde kalır. Tek parmak feneri gezdirir, iki parmak evi döndürür. Kalem parmak gibidir. Kimlik kartı tıklanınca kapanmaz."""
    D = olcum["kullanim"]["dokunus"]
    uz = lambda a, b, k="yer": sum((x - y) ** 2 for x, y in zip(D[a][k], D[b][k])) ** 0.5
    assert uz("bakis", "gezdi") > 0.5 and uz("bakis", "gezdi", "kamera") < 1e-3
    assert D["asti"]["asili"] and uz("gezdi", "asiliyken") < 0.05 and uz("asti", "dondu") < 0.05 and uz("asti", "dondu", "kamera") > 1
    assert not D["aldi"]["asili"] and uz("dondu", "aldi") > 0.5
    a, b, c = D["aldi"], D["dugme"], D["dugme2"]
    assert (b["gece"], b["cati"], b["cap"]) == (False, True, a["cap"] + TABLO["isik"]["adim"]) and (c["gece"], c["cati"], c["asili"]) == (True, False, True)
    assert uz("parmak0", "parmak1") > 0.5 and uz("parmak0", "parmak1", "kamera") < 1e-3 and uz("parmak1", "parmak1b") < 0.05
    assert uz("parmak1b", "parmak2") < 0.05 and uz("parmak1b", "parmak2", "kamera") > 1 and uz("parmak2", "parmak3") > 0.5
    assert uz("kalem0", "kalem") > 0.5 and uz("kalem0", "kalem", "kamera") < 1e-3 and olcum["kullanim"]["kart"] == [True, True]
