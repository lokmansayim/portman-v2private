"""BK-161 · D-271: 63 m² evin Fener deneme sayfası.

Lokman, 22 Aralık 2026 UTC: 16:32:27 "hazırla"; kart 16:37:05 "Onaylıyorum" (ölçü: "508 parça aynen kalır. Işıkta görünen parçanın adı yazılır,
görünmeyen yazılmaz. Işığın dışında ev kapalı kalır. Telefonda en az 30 kare/sn.").

Hakem:
- Neyle: `kurallar/rehber/fener.json` › `olcu` (Lokman'ın onayladığı ölçü) ve 63 m² evin onaylı montaj rehberi (508 parça).
- Hangi ölçüyle: (1) rehberin kendisinde Fener yoktur, sayfası değişmez; deneme sayfası yalnız `deneme_evler` listesindeki evde kurulur;
  (2) sekme açılıp kapanınca 508 parçanın adı, yeri ve görünürlüğü ile ışık, sis, zemin ve ön onay sayfası eskisi gibidir; (3) 15 noktada
  ışığın değdiği yerin en az %1'ini kaplayan her parça listededir, listedeki her parça ışıkta görünür; (4) ışığın değmediği yerde görünen
  parça, fener yokken görünen parçadır.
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
    assert TABLO["durum"] == "lokman" and TABLO["karar"] == "D-271" and TABLO["is_emri"] == "BK-161"
    for s in ("16:32:27", "hazırla", "16:37:05", "Onaylıyorum", "508 parça aynen kalır. Işıkta görünen parçanın adı yazılır, görünmeyen yazılmaz. Işığın dışında ev kapalı kalır. Telefonda en az 30 kare/sn."):
        assert s in TABLO["kaynak"], s
    assert {k: v for k, v in OLCU.items() if k not in ("durum", "aciklama")} == {
        "parca": 508, "gorunen_yazilir": True, "isik_disi_kapali": True, "telefon_kare_sn_en_az": 30}
    assert "22:03:17" in TABLO["kaynak"] and "Fener'in görünüşü bu hâliyle kalsın mı?" in TABLO["kaynak"]
    assert TABLO["kare_hedefi"] == OLCU["telefon_kare_sn_en_az"]
    assert {TABLO[k]["durum"] for k in ("olcu_tanimi", "isik", "katmanlar", "tur")} == {"varsayim"}
    assert (TANIM["gorunen_pay_en_az"], TANIM["liste_payi"]) == (0.01, 0.004)
    assert "Elektrik ve su tesisatı bu modelde yoktur" in TABLO["metin"]["dikkat"] and "deneme sayfasıdır" in TABLO["metin"]["dikkat"]


def test_onayli_ayarlar():
    """Işık, katmanların açılma payı, bakışlar, tur ve sayfanın yazıları Lokman'ın baktığı sayfadaki gibidir."""
    assert HEDEF["onay"]["saat"] == "2026-12-22 22:03:17 UTC" and HEDEF["onay"]["soz"] == "Onaylıyorum"
    for k, v in HEDEF["ayar"].items():
        assert TABLO[k] == v, k


def test_rehberin_kendisinde_yok(tmp_path):
    """Rehberin sayfası Fener'in verisini de kodunu da taşımaz (63 m² dahil). Deneme sayfası yalnız 63 m² evin rehberinden kurulur."""
    assert TABLO["evler"] == [] and TABLO["deneme_evler"] == ["TK-11"]
    assert sayfa.fener_tablosu("TK-11") == sayfa.fener_tablosu("P8501", True) == sayfa.fener_tablosu(None, True) == {}
    v = json.loads(R62.read_text(encoding="utf-8"))
    kod = (REHBER / "fener.js").read_text(encoding="utf-8")
    bizim, deneme = sayfa.metin({**v, "kod": "TK-11"}), sayfa.metin({**v, "kod": "TK-11"}, deneme=True)
    assert "fener" not in _veri(bizim) and "__fener" not in bizim
    f = _veri(deneme)["fener"]
    assert kod in deneme and f["basta"] is True and f["sekme"] == "Fener"
    assert not re.search(r"d-2\d\d|varsayim|lokman", json.dumps(f, ensure_ascii=False).lower())      # kuralın açıklaması sayfaya girmez
    (tmp_path / "62.html").write_text(sayfa.metin(v), encoding="utf-8")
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
    isler = {ad: subprocess.Popen(["node", str(REHBER / "fener_iz.js"), str(k / "fener.html"), str(k / "iz"), ad], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
             for ad in ("olcu", "kullanim")}
    s = {}
    for ad, i in isler.items():
        yazi, _ = i.communicate(timeout=900)
        assert i.returncode == 0, yazi[-2000:]
        s[ad] = json.loads((k / "iz" / f"{ad}.json").read_text(encoding="utf-8"))
    s["rehber"], s["rehber_once"], s["deneme"] = rehber.read_bytes(), once, (k / "fener.html").read_text(encoding="utf-8")
    return s


def test_63m2_rehber_dosyasi_degismez(olcum):
    """Deneme sayfası üretilince rehber dosyası bayt bayt aynıdır; iki sayfanın farkı yalnız Fener'in verisi, kodu ve sayfanın başlığıdır."""
    assert olcum["rehber"] == olcum["rehber_once"]
    taban, deneme = olcum["rehber"].decode("utf-8"), olcum["deneme"]
    v = _veri(deneme)
    fener = v.pop("fener")
    assert v == _veri(taban) and fener["bakislar"] == TABLO["bakislar"]
    kod = "\n" + (REHBER / "fener.js").read_text(encoding="utf-8")
    assert deneme.count(kod) == 1 and "__fener" not in taban
    assert deneme.startswith("<!DOCTYPE html>") and f"<title>{TABLO['sayfa']['baslik']}</title>" in deneme
    bol = lambda s: s.split("<meta name=\"viewport\"", 1)[1].split('id="pafta">', 1)[0] + s.split('id="pafta">', 1)[1].split("</script>", 1)[1]
    assert bol(deneme).replace(kod, "") == bol(taban)


def test_63m2_508_parca_aynen(olcum):
    """Sekme açılınca 508 parçanın kopyası çizilir; kapanınca kopya silinir ve sahne eski hâline döner (çatı Fener'de gizlenmişse geri gelir)."""
    s = olcum["olcu"]
    assert s["hatalar"] == [] and olcum["kullanim"]["hatalar"] == []
    assert s["once"]["parca"] == s["kopya"] == OLCU["parca"] == 508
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
