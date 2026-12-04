"""63 m² tek evin (TK-11) montaj rehberinde çatı birleşimleri (BK-100, D-189): köşe kırmasının (veranda çatısı) ana çatı ve cumbayla
birleştiği üç yerin parçaları.

Lokman, 1 Aralık 2026 (UTC), `main`'den (`1d89e4c5`) üretilen rehberin "Bitmiş bina" görüntüsü ve 10:24'te gösterilen eskiz için:
- 10:08:16 "ana çatının ve verandanın birleştiği yere düz mahya geliyor açılı olduğu için"
- 10:09:20 "ana çatı ile cumaba ve veranda çatısını olduğu yere daha önce seninle çizdiğimiz hatta montaj rehberinde yayımladığımız
  kırmızı olan damlalık geliyor"
- 11:43:05 (eskizde Z damlalığın kesitine) "bu doğru"
- 11:43:28 (eskizde düz mahyanın kanat ucuna) "düz mahyada kulak var 3 cm aşağıya 3 cm dışlara doğru"; 11:43:37 "daha önceden
  girilmemiş olabilir"
- 11:43:57 "3 numaraya sadece ters mahya koyuyoruz ve metal tahta"; 11:44:18 (eskizde vadi hattına) "burada bizim standartımız olan
  ters mahya koyuyoruz"

Hakem (D-183; kural satırı ve eşikler `kurallar/yerlesim/prefabrik.json › kose_kirmasi_birlesimi.hakem`):
- K1 yer: parçaların yeri çatı tanımındaki hatlarda (`motor/cati_serit.tanim`: kırma ve dere hattı, dibinde yüz biten kalkan duvarı) ve
  Lokman'a gösterilen yerlerde (`rehber_tk11_birlesim/yerler.json`); fark en çok `yer.esik_cm`.
- K2 kesit: Z damlalık Lokman'ın 20 Kasım kesitinde (10 / 40 / 125 / 25 mm; sundurmayla aynı işlev), düz mahyanın kulağı 3 cm aşağı ve
  3 cm dışarı; fark en çok `kesit.esik_cm`. Sundurmalı evdeki (80 m²) onaylı damlalığın izi `test_rehber_sundurma.py`'de.
- K3 çakışma: yeni parçalar başka parçanın içine girmez (`araclar/paket/rehber/cakisma_birlesim.js`).
- K4 gerileme: seçim yazılmazsa rehber aynen (`test_rehber_tk11_eksikler.py`: 19 adım, 454 parça); seçimle rehberin öteki parçaları
  aynı, yalnız vadi hattına değen 4 trapez sacın ucu düşey kesik. Kubbe M-21'de, saçak ve dere D-186'da, 27 Kasım girdisinin izi
  `test_rehber_tk11_63.py`'de aynen.

Bilinmiyor (hedefi olmayan yer): düz mahyanın kanat eni (26 cm, `kenar_gosterim.kesit_cm.mahya.kanat`, `durum: varsayim`) ve metal
tahtanın yeri (3B'de çizilmez). Bütün rehberin hedef örneği Lokman'ın rehber onayından sonra, ayrı PR'da (D-28 madde 2).
"""
from __future__ import annotations

import copy
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
SAHNE = KOK / "araclar" / "paket" / "rehber" / "sahne.js"
KURAL = KOK / "kurallar" / "yerlesim" / "prefabrik.json"
YERLER = Path(__file__).with_name("rehber_tk11_birlesim") / "yerler.json"
MAHYA, DAMLA, MASTIK, TERS = "Düz mahya (kırma hattı)", "Z damlalık", "Silikonize mastik", "Ters mahya (dere içi)"
YENI = [(TERS, "tersmahya")] * 2 + [(MAHYA, "kaplama"), (DAMLA, "kaplama"), (MASTIK, "kaplama"), (DAMLA, "kaplama"), (DAMLA, "kaplama"),
                                    (MASTIK, "kaplama")]
# vadi hattına değen 4 trapez sac (kartın "Bu parça" satırı): seçimle uçları vadi hattından geçen düşey düzlemde kesilir
VADI_SACI = ["sağ cumba arka yüzü · dere ya da mahya hattında açıyla kesilir",
             "sağ cumba arka yüzü · enine kesilmiş (55,5 cm), dere ya da mahya hattında açıyla kesilir",
             "veranda çatısı yüzü · dere ya da mahya hattında açıyla kesilir",
             "veranda çatısı yüzü · enine kesilmiş (38,92 cm), dere ya da mahya hattında açıyla kesilir"]


def _kural() -> dict:
    return json.loads(KURAL.read_text(encoding="utf-8"))["kurallar"]["kose_kirmasi_birlesimi"]


@pytest.fixture(scope="module")
def kurulum(tmp_path_factory):
    """Evin yükleme listesi ve kart modeli, bir kez (kart modeli ~20 sn). `kur(rehber)`: `rehber` anahtarı değiştirilerek; verilmezse
    girdinin kendi seçimleriyle."""
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import veri
    ie = json.loads(IE.read_text(encoding="utf-8"))
    tmp = tmp_path_factory.mktemp("tk11_birlesim")
    satirlar = uret.listeler(copy.deepcopy(ie), ["ters"])["ters"]["satirlar"]
    uret.kart_modeli(copy.deepcopy(ie), tmp, "TK-11")

    def kur(rehber=None):
        ie_ = copy.deepcopy(ie)
        if rehber is not None:
            ie_["rehber"] = rehber
        try:
            return veri.kur(ie_, tmp / "kart", "TK-11", copy.deepcopy(satirlar), "TK-11")
        finally:
            G.lento_ayarla({})                           # lento modül durumudur (BK-23): öteki testlere sızmaz
    return {"ie": ie, "kur": kur, "satirlar": satirlar}


@pytest.fixture(scope="module")
def d(kurulum):
    return kurulum["kur"]()


@pytest.fixture(scope="module")
def secimsiz(kurulum):
    """Aynı ev, `cati_birlesimi` yazılmadan (30 Kasım'ın seçimleri, BK-99). Ters mahya adımı bu seçimle gelir; seçim yokken adım da yoktur,
    girdideki bakışı (BK-109; Lokman, 4 Aralık 2026 21:56:48 UTC) da yazılmaz."""
    r = {k: v for k, v in kurulum["ie"]["rehber"].items() if k != "cati_birlesimi"}
    return kurulum["kur"]({**r, "adim": {k: v for k, v in r["adim"].items() if k != "tersmahya"}})


@pytest.fixture(scope="module")
def tanim(kurulum):
    """Çatı tanımı (rehberden bağımsız; liste ve kart modeliyle aynı kaynak)."""
    from motor import geometry as G
    from motor import ifc_uret
    try:
        return ifc_uret.hazirla(copy.deepcopy(kurulum["ie"]))["cati_serit"]
    finally:
        G.lento_ayarla({})


@pytest.fixture(scope="module")
def sahne(d, secimsiz, tmp_path_factory):
    """Sayfa bir kez yazılır: seçimli rehberin izi ve hakem ölçümü (`cakisma_birlesim.js`), seçimsiz rehberin izi."""
    if iz.hazir() is not None:
        pytest.skip(f"rehber denetimi: {iz.hazir()}")
    from araclar.paket.rehber import sayfa
    tmp = tmp_path_factory.mktemp("tk11_birlesim_sahne")
    html = sayfa.yaz(d, tmp / "rehber.html").resolve()
    r = subprocess.run(["node", str(SAHNE.with_name("cakisma_birlesim.js")), str(html), str(tmp / "hakem.json")], capture_output=True, text=True,
                       timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    return {"hakem": json.loads((tmp / "hakem.json").read_text(encoding="utf-8")), "iz": iz.al(html, tmp / "iz.json"),
            "iz0": iz.al(sayfa.yaz(secimsiz, tmp / "secimsiz.html"), tmp / "iz0.json")}


# ---------------------------------------------------------------- kural satırı ve seçim

def test_kural_satiri():
    """Kural kural dosyasında bir satırdır (D-183 madde 6): Lokman'ın sözü ve saati, durumu, değeri, kodun yeri, testi. Parça boyu listenin
    kuralından okunur; kanat eni varsayım satırıdır, hakem değildir."""
    from motor import yerlesim as Y
    k = _kural()
    for soz in ("ana çatının ve verandanın birleştiği yere düz mahya geliyor açılı olduğu için",
                "daha önce seninle çizdiğimiz hatta montaj rehberinde yayımladığımız kırmızı olan damlalık geliyor"):
        assert soz in k["kaynak"]
    assert "düz mahyada kulak var 3 cm aşağıya 3 cm dışlara doğru" in k["kirma_mahyasi_kulak"]["kaynak"]
    assert "3 numaraya sadece ters mahya koyuyoruz ve metal tahta" in k["vadi"]["kaynak"]
    assert "burada bizim standartımız olan ters mahya koyuyoruz" in k["vadi"]["kaynak"]
    assert (k["durum"], k["kirma_mahyasi_kulak"]["durum"], k["duvar_damlaligi_yeri"]["durum"], k["vadi"]["durum"]) == ("lokman",) * 4
    assert k["duvar_damlaligi"]["durum"] == "varsayim"                      # yalnız 3B gösterim: bindirme, boşluk, en kısa kol
    assert (KOK / k["test"]).resolve() == Path(__file__).resolve() and "girinti.py › _birlesimler" in k["cizen"]
    deger = Y.degerler(json.loads(KURAL.read_text(encoding="utf-8")), json.loads((KOK / Y.LISTE_DOSYASI).read_text(encoding="utf-8")))
    assert deger["kose_kirmasi_birlesimi"] == {"kirma_mahyasi_kulak": {"asagi_cm": 3, "disa_cm": 3},
                                               "duvar_damlaligi": {"bindirme_cm": 20, "ust_bosluk_cm": 1.2, "en_kisa_kol_cm": 2},
                                               "duvar_damlaligi_parca_boyu": 2.8}
    h = k["hakem"]
    assert (h["yer"]["esik_cm"], h["kesit"]["esik_cm"], h["cakisma"]["esik_adet"], h["gerileme"]["esik_adet"]) == (2, 0.1, 0, 0)
    kanat = json.loads(KURAL.read_text(encoding="utf-8"))["kurallar"]["kenar_gosterim"]["kesit_cm"]
    assert kanat["durum"] == "varsayim" and kanat["deger"]["mahya"]["kanat"] == 26


@pytest.mark.parametrize("rehber, hata", [
    ({"cati_birlesimi": "damlalik"}, "`rehber.cati_birlesimi` 'damlalik'; bilinen değer: standart"),
    ({"cati_birlesimi": True}, "`rehber.cati_birlesimi` True; bilinen değer: standart"),
])
def test_secim_denetlenir(rehber, hata):
    """Yanlış yazılan seçim sessizce düşmez (K21): rehber kurulmaz."""
    from araclar.paket.rehber import veri
    with pytest.raises(veri.Desteklenmiyor, match=hata):
        veri.rehber_anahtarlari({"rehber": rehber}, [], False)


def test_secim_yalniz_kose_kirmali_evde(kurulum):
    """Seçim köşe kırmasının saçağı kurulan evde yazılır (`mahal_sacagi`); tek başına yazılırsa rehber kurulmaz."""
    from araclar.paket.rehber import veri
    with pytest.raises(veri.Desteklenmiyor, match="`rehber.cati_birlesimi` yalnız `rehber.mahal_sacagi: \"standart\"` yazan köşe kırmalı evde"):
        kurulum["kur"]({k: v for k, v in kurulum["ie"]["rehber"].items() if k != "mahal_sacagi"})


def test_secim_tek_vadili_evde(kurulum, monkeypatch):
    """Adım sırası "Ters mahya" adımını sayar. Vadi hattı tek değilse rehber kurulmaz: adım numaraları kaymaz (inceleme bulgusu)."""
    from araclar.paket.rehber import girinti, veri
    asil = girinti._birlesimler
    monkeypatch.setattr(girinti, "_birlesimler", lambda *a, **k: {**asil(*a, **k), "vadi": []})
    with pytest.raises(veri.Desteklenmiyor, match="çatı birleşimi: 0 vadi hattı"):
        kurulum["kur"]()


# ---------------------------------------------------------------- K1 yer (veri): hatlar çatı tanımından

def _uzak(p, a, b) -> float:
    """p noktasının a–b doğrusuna uzaklığı."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    return abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / L


def test_yerler_cati_tanimindan(d, tanim):
    """Rehber kendi hattını kurmaz (D-28). Kırma hattı ve vadi hattı çatı tanımının hatlarında; kalkan duvarı tanımdaki kalkanın
    duvarında, damlalığın yüzü betopanın dış yüzünde; duvar kenarları tanımdaki kalkan parçalarının aralığında."""
    from araclar.paket.rehber import girinti
    es, B, Y = _kural()["hakem"]["yer"]["esik_cm"], d["birlesim"], d["yuz"]
    (kr,), (vd,) = B["kirma"], B["vadi"]
    hat = {h["tur"]: h for h in tanim["hatlar"] if any("VERANDA" in a for a in h["duzlemler"])}
    assert set(hat) == {"kirma", "dere"}
    # kırma: iki uç tanımdaki hattın uçlarında (tanımda hat ana çatının kalkan saçağının altında kırpılı)
    ust, alt = sorted((hat["kirma"]["p"], hat["kirma"]["q"]), key=lambda p: p[0])
    assert math.dist(kr["p"], ust) <= es and math.dist(kr["q"], alt) <= es
    assert [Y[k]["ad"] for k in kr["yuz"]] == ["ana çatı arka yüzü", "veranda çatısı yüzü"]
    # vadi: iki yüzün `dere` kenarı tanımdaki dere hattının doğrusunda; saçak ucu aynı; üst uç kalkan duvarına kadar sürer
    assert [Y[k]["ad"] for k in vd["yuz"]] == ["sağ cumba arka yüzü", "veranda çatısı yüzü"]
    for k in vd["yuz"]:
        a, b = sorted(Y[k]["dere"], key=lambda p: p[0])
        ta, tb = sorted((hat["dere"]["p"], hat["dere"]["q"]), key=lambda p: p[0])
        assert _uzak(ta, a, b) <= es and _uzak(tb, a, b) <= es and math.dist(b, tb) <= es
        assert a[0] <= B["duvar"][0]["x"] + 0.01 and Y[k]["vadi_komsu"] == next(q for q in vd["yuz"] if q != k)
    # kalkan duvarı: tanımda dibinde yüz biten kalkan parçaları (cumba, veranda çatısı)
    kl = [k for k in tanim["kalkanlar"] if k.get("alt")]
    assert [k["alt"] for k in kl] == [["sağ cumba arka"], ["VERANDA çatısı"]] and {k["konum"] for k in kl} == {637.5}
    assert [(dv["ad"], Y[dv["yuz"]]["ad"], dv["ust"], dv["out"]) for dv in B["duvar"]] == [
        ("ana çatı sağ kalkanı", "sağ cumba arka yüzü", "AN", 1), ("ana çatı sağ kalkanı", "veranda çatısı yüzü", "AN", 1)]
    for dv, k in zip(B["duvar"], kl):
        assert dv["x"] == pytest.approx(k["konum"] + girinti.KALKAN_PAY, abs=0.01)
        assert k["aralik"][0] - es <= dv["a"][0] < dv["a"][1] <= k["aralik"][1] + es
    assert B["duvar"][0]["a"][1] == pytest.approx(B["duvar"][1]["a"][0], abs=es)       # iki kenar vadi köşesinde buluşur
    # ölçüler kural dosyasından
    assert (B["kulak"], B["kanat"], B["damla"]) == ([3, 3], 26, {"parca": 280, "bindirme": 20, "bosluk": 1.2, "kisa": 2})


def test_adimlar_ve_yazilar(d, secimsiz, kurulum):
    """Yeni adım ve yeni yazılar (çalışma kuralı 13: her biri Lokman'a ayrıca söylendi). "Ters mahya" adımı "Dere ve inişler"den sonra,
    kaplamadan önce; rehber 19 → 20 adım. Kaplama adımının yazısına iki paragraf ve üç satır girdi; öteki adımların yazısı aynı.
    Satırlar yükleme listesindeki satırı olduğu gibi yazar; Z damlalığın listede satırı yoktur (liste konusu ayrı)."""
    S, S0 = d["S"], secimsiz["S"]
    assert (secimsiz["N"], d["N"]) == (19, 20) and "tersmahya" not in S0 and "birlesim" not in secimsiz
    assert S["tersmahya"] == S["dere"] + 1 == S["kaplama"] - 1
    assert {k: v + (v > S0["dere"]) for k, v in S0.items()} == {k: v for k, v in S.items() if k != "tersmahya"}
    tm, kp, kp0 = d["adimlar"][S["tersmahya"]], d["adimlar"][S["kaplama"]], secimsiz["adimlar"][S0["kaplama"]]
    assert (tm["ad"], tm["t"]) == ("Ters mahya", "Ters mahya")
    assert tm["p"] == ("Vadi hattı, sağ cumba arka yüzü ile veranda çatısı yüzünün birleştiği iç köşedir. Kaplamadan önce vadi hattına ters "
                       "mahya döşeyin. Ters mahya nem bariyerinin üstünde, kaplamanın altında kalır; iki yüzde 20 cm kapatır. Ters mahyayla "
                       "birlikte metal tahtayı takın. Metal tahta bu modelde çizili değildir.")
    assert tm["rows"] == [[None, "Ters mahya (dere içi) L 2800", "1 adet", "liste"],
                          [None, "Metal tahta L 21 × 40 × 21 × 2800", "2 adet", "liste"]]
    ek1 = (" Kırma hattına düz mahya takın: ana çatı arka yüzü ile veranda çatısı yüzü arasındaki kırma hattı. Düz mahyanın her kanadının "
           "ucunda kulak vardır: 3 cm aşağı, 3 cm dışarı.")
    ek2 = (" Ana çatı sağ kalkanının duvarı boyunca Z damlalık takın (sağ cumba arka yüzü ve veranda çatısı yüzü). Üst kolu duvara yaslayın, "
           "alt kolu sacın üstüne bindirin. Duvarla damlalığın arasına silikonize mastik sıkın. Ana çatının saçağı alçaldığı yerde "
           "damlalığın 125 mm'lik kolunu açıyla kesin.")
    kubbe = " Kubbede önce OSB'nin ve saçak sacının üstüne membran serin."
    assert kubbe in kp0["p"] and kp["p"] == kp0["p"].replace(kubbe, ek1 + ek2 + kubbe)
    yeni = [[None, "Kırma mahyası (metal kiremit mahyası, çapraz eğim) L 2800", "1 adet", "liste"],
            ["-", "Z damlalık", "listede satırı yok; bu kenar listede Özel mahya (geniş) L 2800 · 2 adet satırında"],
            ["-", "Silikonize mastik", "duvarla damlalık arasına (listedeki mastikten)"]]
    assert [r for r in kp["rows"] if r not in kp0["rows"]] == yeni and [r for r in kp["rows"] if r not in yeni] == kp0["rows"]
    # öteki adımların yazısı ve satırları aynı; genel listeye listenin üç satırı girdi
    eski = [a for i, a in enumerate(d["adimlar"]) if i not in (S["tersmahya"], S["kaplama"])]
    eski0 = [a for i, a in enumerate(secimsiz["adimlar"]) if i != S0["kaplama"]]
    assert [(a.get("ad"), a.get("t"), a.get("p"), a.get("rows"), a.get("kamera")) for a in eski] == [
        (a.get("ad"), a.get("t"), a.get("p"), a.get("rows"), a.get("kamera")) for a in eski0]
    assert [g for g in d["genel"] if g not in secimsiz["genel"]] == [
        [None, "Ters mahya (dere içi) L 2800", "1 adet", "liste"], [None, "Metal tahta L 21 × 40 × 21 × 2800", "2 adet", "liste"],
        [None, "Kırma mahyası (metal kiremit mahyası, çapraz eğim) L 2800", "1 adet", "liste"]]
    assert [g for g in d["genel"] if g in secimsiz["genel"]] == secimsiz["genel"]
    # satırların adedi listeden
    adet = lambda on: sum(s["adet"] or 0 for s in kurulum["satirlar"] if s["kalem"].startswith(on))   # noqa: E731
    assert (adet("Ters mahya (dere içi)"), adet("Ters mahya kenar kutusu"), adet("Kırma mahyası"), adet("Özel mahya (geniş)")) == (1, 2, 1, 2)
    assert not [s for s in kurulum["satirlar"] if "amlalık" in s["kalem"]]


def test_secimsiz_veride_iz_yok(secimsiz):
    """Seçim yazılmazsa veriye birleşimden hiçbir anahtar girmez: yüzlerde `dere`, `vadi_komsu` yok; şablon eski yoldan çizer."""
    assert not any(k in y for y in secimsiz["yuz"].values() for k in ("dere", "dere_yan", "dere_yazi", "vadi_komsu", "vadi_duvar"))
    assert secimsiz["metin"]["tersmahya"] == {"ad": "—", "gorev": "—", "liste": "—"} and "tersmahya" not in secimsiz["S"]


# ---------------------------------------------------------------- sahne: K1 yer, K2 kesit, K3 çakışma, K4 gerileme

def test_k1_parcalar_yerinde(d, sahne):
    """K1. Sayfa hatasız; 8 yeni parça. Düz mahya kırma hattının iki ucu arasında (üstte ana çatının alın sacı, altta saçak köşesi);
    ters mahyanın iki şeridi vadi hattında, kalkan duvarından saçağa; Z damlalık kalkan betopanının dış yüzünde, başı vadi köşesinde,
    parçalar `parca` boyunda ve `bindirme` kadar üst üste. Kartlardaki boy hattın eğimli boyu. Her parçanın kutusu Lokman'a gösterilen
    yerde (`yerler.json`)."""
    es, B, Y, yer = _kural()["hakem"]["yer"]["esik_cm"], d["birlesim"], d["yuz"], sahne["hakem"]["yerler"]
    assert sahne["hakem"]["hatalar"] == [] and [(y["ad"], y["adim"]) for y in yer] == [(a, d["S"][s]) for a, s in YENI]
    bek = json.loads(YERLER.read_text(encoding="utf-8"))["yerler"]
    assert [(y["ad"], y["adim"], y["bu"]) for y in yer] == [(y["ad"], y["adim"], y["bu"]) for y in bek]
    for y, b in zip(yer, bek):
        assert max(abs(u - v) for u, v in zip(y["kutu"], b["kutu"])) <= es, (y["ad"], y["kutu"], b["kutu"])
    boy3 = lambda k, p, q: math.hypot(math.dist(p, q), sum((q[i] - p[i]) * Y[k]["d"][i] for i in (0, 1)) * d["R"][Y[k]["R"]]["tan"])   # noqa: E731
    cm = lambda y: float(y["bu"].split(" · ")[-1].split(" cm")[0].replace(",", "."))                                              # noqa: E731
    # düz mahya
    (kr,), mh = B["kirma"], next(y for y in yer if y["ad"] == MAHYA)
    assert abs(mh["kutu"][0] - kr["p"][0]) <= es and abs(mh["kutu"][1] - kr["q"][0]) <= es and abs(mh["kutu"][3] - kr["alt"][0][0][1]) <= es
    assert abs(cm(mh) - boy3(kr["yuz"][1], kr["p"], kr["q"])) <= es
    # ters mahya: her şeridin kutusu yüzün vadi kenarının iki ucunu içerir; boyu hattın eğimli boyu
    for y, k in zip([y for y in yer if y["ad"] == TERS], B["vadi"][0]["yuz"]):
        x0, x1, y0, y1 = y["kutu"][:4]
        for p in Y[k]["dere"]:
            assert x0 - es <= p[0] <= x1 + es and y0 - es <= p[1] <= y1 + es
        assert x0 >= B["duvar"][0]["x"] - 0.01                                           # kalkan duvarının içine girmez
        assert abs(cm(y) - boy3(k, *Y[k]["dere"])) <= es
    # Z damlalık: duvarın yüzünde; cumba kenarında tek parça vadi köşesinde biter; veranda kenarında vadi köşesinden başlar
    dm, (cu, ve), DP = [y for y in yer if y["ad"] == DAMLA], B["duvar"], B["damla"]
    assert all(dv["x"] - 0.01 <= y["kutu"][0] <= dv["x"] + es for y in dm for dv in B["duvar"])
    assert abs(dm[0]["kutu"][3] - cu["a"][1]) <= es and dm[0]["kutu"][2] >= cu["a"][0]
    assert abs(dm[1]["kutu"][2] - ve["a"][0]) <= es and dm[2]["kutu"][3] <= ve["a"][1]
    assert dm[1]["kutu"][3] - dm[1]["kutu"][2] == pytest.approx(DP["parca"], abs=0.1)
    assert dm[1]["kutu"][3] - dm[2]["kutu"][2] == pytest.approx(DP["bindirme"], abs=0.1)
    assert all(y["kutu"][3] - y["kutu"][2] > DP["bindirme"] for y in dm)                 # bindirmenin içinde kalan artık parça yok
    # mastik damlalığın boyunu geçmez (tam kesitli kısım boyunca)
    ms = [y for y in yer if y["ad"] == MASTIK]
    assert dm[0]["kutu"][2] <= ms[0]["kutu"][2] and ms[0]["kutu"][3] <= dm[0]["kutu"][3] + 0.01
    assert ms[1]["kutu"][2] >= dm[1]["kutu"][2] - 0.01 and ms[1]["kutu"][3] <= dm[2]["kutu"][3]


def test_k2_kesitler(d, sahne):
    """K2. Z damlalık Lokman'ın 20 Kasım 2026 kesitinde: 10 / 40 / 125 / 25 mm; 130°, 90°, 135° (yatay parçanın kutusu: en 25 · cos 45° +
    40 + 10 · cos 50° mm, yükseklik 10 · sin 50° + 125 + 25 · sin 45° mm, 1 mm sacla). Kesiti sundurmadaki işlev çizer (D-183 madde 7:
    onaylı parçanın kodu kullanılır). Düz mahyanın kulağı: kanat ucundan 3 cm aşağı (kanada dik), sonra 3 cm dışarı (kanada paralel);
    kanat kulağıyla 26 cm."""
    es, yer = _kural()["hakem"]["kesit"]["esik_cm"], sahne["hakem"]["yerler"]
    c45, c50, s50 = math.sqrt(0.5), math.cos(math.radians(50)), math.sin(math.radians(50))
    z = [y for y in yer if y["ad"] == DAMLA][1]["kutu"]                                  # veranda kenarı, 1. parça (tam kesit, yatay)
    assert z[1] - z[0] == pytest.approx(2.5 * c45 + 4 + 1 * c50 + 0.1, abs=es)
    assert z[5] - z[4] == pytest.approx(1 * s50 + 12.5 + 2.5 * c45 + 0.1, abs=es)
    js = SAHNE.read_text(encoding="utf-8")
    assert js.count("function zDamlaKesit(") == 1 and js.count("zDamlaKesit(") == 3
    assert "const zKesit = k => zDamlaKesit(DD, T_, hadve, dudak, k);" in js and "const kes = k => zDamlaKesit(0, T_, hadve, () => 0, k)" in js
    # düz mahya: kesit çokgeninin 14 köşesi = orta çizginin 7 noktası (kulak ucu, kulak dibi, kanat ucu, tepe, …), sacın iki yüzünde
    P = next(y for y in yer if y["ad"] == MAHYA)["kesit"]
    assert len(P) == 14
    orta, kalan = [], list(P)
    while kalan:
        a = kalan.pop(0)
        b = min(kalan, key=lambda q: math.dist(a, q))
        assert math.dist(a, b) < 0.15                                                    # sacın iki yüzü (0,5 mm)
        kalan.remove(b)
        orta.append([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])
    tepe = max(orta, key=lambda p: p[1])
    asagi, disa = d["birlesim"]["kulak"]
    for yan in (-1, 1):
        uc_ = [p for p in orta if (p[0] - tepe[0]) * yan > 0.5]
        assert len(uc_) == 3
        kulak_ucu = max(uc_, key=lambda p: abs(p[0] - tepe[0]))
        kanat_ucu = max(uc_, key=lambda p: p[1])
        (dip,) = [p for p in uc_ if p not in (kulak_ucu, kanat_ucu)]
        kanat = [kanat_ucu[0] - tepe[0], kanat_ucu[1] - tepe[1]]
        inis = [dip[0] - kanat_ucu[0], dip[1] - kanat_ucu[1]]
        cikis = [kulak_ucu[0] - dip[0], kulak_ucu[1] - dip[1]]
        assert math.hypot(*inis) == pytest.approx(asagi, abs=es) and math.hypot(*cikis) == pytest.approx(disa, abs=es)
        assert math.hypot(*kanat) + math.hypot(*cikis) == pytest.approx(d["birlesim"]["kanat"], abs=es)
        assert abs(kanat[0] * inis[0] + kanat[1] * inis[1]) / (math.hypot(*kanat) * math.hypot(*inis)) < 0.01      # aşağı: kanada dik
        assert abs(kanat[0] * cikis[1] - kanat[1] * cikis[0]) / (math.hypot(*kanat) * math.hypot(*cikis)) < 0.01   # dışarı: kanada paralel
        assert inis[1] < 0 and (cikis[0] * yan) > 0


def test_k3_cakisma_yok(sahne):
    """K3. Lokman, 20.11.2026 22:59: "hiç bir zaman kesişme olmasın". Düz mahya, Z damlalık (5 ağ: 3 parça, ikisinde kısalan kol ayrı ağ),
    mastik ve ters mahya başka hiçbir parçanın içine girmez; başka parça da onların içine girmez."""
    h = sahne["hakem"]
    assert h["hatalar"] == [] and h["parcalar"] == {TERS: 2, MAHYA: 1, DAMLA: 5, MASTIK: 2}
    assert len(h["cakisma"]) <= _kural()["hakem"]["cakisma"]["esik_adet"], h["cakisma"][:3]


def test_k4_oteki_parcalar_ayni(d, secimsiz, sahne):
    """K4. Seçimli rehber = seçimsiz rehber + 8 yeni parça. Seçimsiz rehberin 454 parçasının hepsi seçimli rehberde: adı, kartı, kart
    satırları ve adımı aynı ("Dere ve inişler"den sonraki adımların numarası bir büyük), adım içindeki sırası aynı. Geometrisi (iz) de
    aynı; yalnız vadi hattına değen 4 trapez sacın ucu vadi hattından geçen düşey düzlemde kesik (ters mahyaya ve karşı yüzün sacına
    girmesin diye). Kubbenin membranı ve shingle'ı kaplama adımında yine en sonda (M-21 kilidi ayrıca `test_m21_tk11_kubbe.py`'de)."""
    z, z0, S, S0 = sahne["iz"], sahne["iz0"], d["S"], secimsiz["S"]
    assert z["hatalar"] == [] == z0["hatalar"] and (z0["N"], z0["parca"], z["N"], z["parca"]) == (19, 454, 20, 462)
    yeni_ad = {a for a, _ in YENI}
    kay = lambda s: s + (s > S0["dere"])                                                  # noqa: E731
    anahtar = lambda p: (p["ad"], p["kod"], json.dumps(p["satir"], ensure_ascii=False), tuple(p["anim"]))   # noqa: E731
    eski = sorted((p for p in z["parts"] if p["ad"] not in yeni_ad), key=lambda p: (p["s"], p["o"]))
    eski0 = sorted(z0["parts"], key=lambda p: (kay(p["s"]), p["o"]))
    assert [(p["s"],) + anahtar(p) for p in eski] == [(kay(p["s"]),) + anahtar(p) for p in eski0]
    assert Counter(p["ad"] for p in z["parts"] if p["ad"] in yeni_ad) == Counter(a for a, _ in YENI)
    degisen = [dict(p["satir"])["Bu parça"] for p, q in zip(eski, eski0) if (p["geo"], p["n"]) != (q["geo"], q["n"])]
    assert degisen == VADI_SACI and _kural()["hakem"]["gerileme"]["esik_adet"] == 0
    # adımların sayfadaki yazısı: yeni adım ve kaplama adımı dışında aynı (adım sayacı 19 → 20)
    say = lambda t: t.replace("/ 20", "/ N").replace("/ 19", "/ N")                      # noqa: E731
    for i0, a0 in enumerate(z0["adimlar"]):
        a = z["adimlar"][kay(i0)]
        assert (a["t"], a["rozet"][1]) == (a0["t"], a0["rozet"][1])
        if i0 not in (0, S0["kaplama"]):                                                  # 0: genel bakış (adım sayısı ve genel liste)
            assert (a["p"], a["satirlar"], a["kamera"]) == (a0["p"], a0["satirlar"], a0["kamera"])
        if i0:
            assert say(a["eyebrow"]).replace(f"Adım {kay(i0)}", "Adım") == say(a0["eyebrow"]).replace(f"Adım {i0}", "Adım")
    assert z["adimlar"][S["tersmahya"]]["t"] == "Ters mahya" and z["adimlar"][S["tersmahya"]]["gorunen"] == z0["adimlar"][S0["dere"]]["gorunen"] + 2
    # kaplama adımında sıra: saclar, beşik mahyaları, düz mahya, damlalık ve mastik, en sonda kubbenin membranı ve shingle'ı
    kp = [p["ad"] for p in sorted((p for p in z["parts"] if p["s"] == S["kaplama"]), key=lambda p: p["o"])]
    assert kp[-12:] == [MAHYA, DAMLA, MASTIK, DAMLA, DAMLA, MASTIK] + ["Membran · kubbe"] * 3 + ["Shingle (antrasit) · kubbe"] * 3
    assert kp.index(MAHYA) > max(i for i, a in enumerate(kp) if a.startswith("Trapez sac"))


def test_kartlar(sahne):
    """Yeni parçaların kimlik kartı (her satır Lokman'a söylendi). Z damlalığın ve mastiğin yazıları sundurmadaki onaylı kartın yazısı;
    "Liste" satırı listedeki satırı olduğu gibi yazar (damlalığın listede satırı yok; liste konusu ayrı)."""
    P = {a: [dict(p["satir"]) for p in sorted(sahne["iz"]["parts"], key=lambda p: (p["s"], p["o"])) if p["ad"] == a] for a in {a for a, _ in YENI}}
    assert P[MAHYA] == [{
        "Bu parça": "ana çatı arka yüzü ile veranda çatısı yüzü arasındaki kırma hattı · 150 cm",
        "Kesit": "iki kanat; her kanadın ucunda kulak: 3 cm aşağı, 3 cm dışarı (Lokman, 1.12.2026); kanat 26 cm gösterim, ölçüsü verilmedi",
        "Montaj": "kaplamadan sonra takılır; üst ucu ana çatının alın sacına dayanır, alt ucu saçak hizasında açıyla kesilir",
        "Görev": "iki yüzün birleştiği dış köşeyi (kırma hattı) örter",
        "Liste": "Kırma mahyası (metal kiremit mahyası, çapraz eğim) L 2800 · 1 adet"}]
    ortak = {"Kesit": "10 / 40 / 125 / 25 mm; açılar 130°, 90°, 135° (Lokman, 20.11.2026)",
             "Montaj": "üst kol duvara yaslanır, damlalık vidayla sıkıştırılır; alt kol sacın üstüne biner",
             "Görev": "duvardan süzülen suyu sacın üstüne akıtır",
             "Liste": "listede satırı yok; bu kenar listede Özel mahya (geniş) L 2800 · 2 adet satırında"}
    kesim = "ana çatının saçağı alçaldığı yerde 125 mm'lik kol sahada açıyla kesilir"
    assert P[DAMLA] == [
        {"Bu parça": "sağ cumba arka yüzü · 1. parça · 111 cm, ana çatı sağ kalkanının duvarı boyunca", **ortak, "Kesim": f"{kesim} (son 14 cm)"},
        {"Bu parça": "veranda çatısı yüzü · 1. parça · 280 cm, ana çatı sağ kalkanının duvarı boyunca", **ortak},
        {"Bu parça": "veranda çatısı yüzü · 2. parça · 125 cm, ana çatı sağ kalkanının duvarı boyunca; öncekinin üstüne 20 cm biner", **ortak,
         "Kesim": f"{kesim} (son 32 cm)"}]
    assert P[MASTIK] == [{"Bu parça": f"duvarla Z damlalık arasına sıkılır ({yuz})", "Liste": "Silikonize mastik · 9 adet (listedeki mastikten; ayrı satır yok)",
                          "Kaynak": "Lokman, 20.11.2026 12:53:18: araya mastik sıkılıyor"} for yuz in ("sağ cumba arka yüzü", "veranda çatısı yüzü")]
    ters = {"Görev": "iki yüzün birleştiği iç köşede (vadi) suyu saçağa indirir; kaplama bunun üstünde açıyla kesilir",
            "Liste": "Ters mahya (dere içi) L 2800 · 1 adet; metal tahta L 21 × 40 × 21 × 2800 · 2 adet"}
    assert P[TERS] == [{"Bu parça": "sağ cumba arka yüzü · veranda çatısı yüzü ile birleştiği vadi hattı · 185 cm", **ters},
                       {"Bu parça": "veranda çatısı yüzü · sağ cumba arka yüzü ile birleştiği vadi hattı · 185 cm", **ters}]
