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
- K2 kesit: Z damlalık Lokman'ın 20 Kasım kesitinde (10 / 40 / 125 / 25 mm; sundurmayla aynı işlev); düz mahyanın kanadı 21 cm, kulağı
  15 mm aşağı ve 20 mm dışarı, ucunda 10 mm ezme (2 Aralık; sac açılım dosyası); fark en çok `kesit.esik_cm`. Sundurmalı evdeki (80 m²)
  onaylı damlalığın izi `test_rehber_sundurma.py`'de.
- K3 çakışma: yeni parçalar başka parçanın içine girmez (`araclar/paket/rehber/cakisma_birlesim.js`).
- K4 gerileme: seçim yazılmazsa rehberde birleşim parçası yok (`test_rehber_tk11_eksikler.py`: 19 adım, 459 parça); seçimle rehberin öteki
  parçaları aynı, yalnız vadi kenarındaki 6 trapez sac parçası değişir: sac metal tahtanın üstüne oturur, tahtadan vadiye 10 cm taşar.
  Kubbe M-21'de, saçak ve dere D-186'da, 27 Kasım girdisinin izi `test_rehber_tk11_63.py`'de (D-200'den sonraki hâlleriyle).

BK-109, D-200 (Lokman, 2 Aralık 2026 UTC; rehberin bütününe onay 4 Aralık 2026 14:02:48 UTC "onaylıyorum"). Bu dosyada 8 vaka yeni hâli
bekler (gerekçe `docs/is_emirleri/BK-109.md` › "Değişen test vakaları"; sayılar `kurallar/rehber/sac_parcalari.json` ve bu kural satırı):
- 20:33:19 "ters mahya kenar kutusu bundan sonra metal tahta olacak onuda ters mahyaya geçiriyoruz"; 21:10:00 "metal tahta da bunun
  üzerine geliyor"; 21:15:01 "evet doğru sadece dışa doğru kaydır çünkü aşıklara vida ile tutturuyor montajcı amaç ince olan ters mahyanın
  kenarlarını güçlendirmek ve mahyanın içine trapez vidası atmamak"; 21:16:25 "10 cm yap bir standardı yok ama güzel dursun": ters mahya
  tek parça (kanat 22 cm, kenarında 13 mm kıvrım; sac açılım dosyası, 21:09:26 "evet doğru"), iki kenarında birer metal tahta; trapez sac
  tahtadan vadiye 10 cm taşar.
- 20:34:44 "Metal kiremit mahyasında PDF'de var": düz mahyanın kanadı 21 cm, kulağı 15 mm aşağı ve 20 mm dışarı, ucunda 10 mm ezme.
- 17:27:48 "kubbenin üstünede damlalık geliyor"; 21:11:34 "bu doğru": kubbe çatısının düz duvara değdiği iki kenarda Z damlalık ve mastik.
  Bu 4 parça seçim yazılmasa da çizilir; hakem (`cakisma_birlesim.js`) adla ölçtüğü için onları da sayar.

Bilinmiyor (bu hakemde hedefi olmayan yer): metal tahtanın çakışması (`cakisma_birlesim.js` metal tahtayı ölçmez; kesiti ve ters mahyanın
kenarındaki yeri `test_bk109_sac_parcalari.py`'de ölçülür). Beşiğin mahyasındaki düz mahyanın kanat eni (26 cm,
`kenar_gosterim.kesit_cm.mahya.kanat`) `durum: varsayim` kalır. Rehberin bütününün hedefi `testler/paket/rehber_tk11_63_onayli/`.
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
MAHYA, DAMLA, MASTIK, TERS, METAL = "Düz mahya (kırma hattı)", "Z damlalık", "Silikonize mastik", "Ters mahya (dere içi)", "Metal tahta"
# birleşimin hakemin ölçtüğü 7 parçası; iki metal tahta ayrıca (`test_k4_oteki_parcalar_ayni`, `test_kartlar`, `test_bk109_sac_parcalari.py`)
YENI = [(TERS, "tersmahya"), (MAHYA, "kaplama"), (DAMLA, "kaplama"), (MASTIK, "kaplama"), (DAMLA, "kaplama"), (DAMLA, "kaplama"),
        (MASTIK, "kaplama")]
# kubbe çatısının düz duvara değdiği iki kenar (Lokman, 2.12.2026 17:27:48): seçim yazılmasa da çizilir; hakem aynı adları ölçer
KUBBE = [(DAMLA, "kaplama"), (MASTIK, "kaplama")] * 2
# vadi kenarındaki 6 trapez sac parçası (kartın "Bu parça" satırı): seçimle sac metal tahtanın üstüne oturur, tahtadan vadiye 10 cm taşar
VADI_SACI = ["sağ cumba arka yüzü · enine kesilmiş (32,5 cm), dere ya da mahya hattında açıyla kesilir",
             "sağ cumba arka yüzü · dere ya da mahya hattında açıyla kesilir",
             "sağ cumba arka yüzü · enine kesilmiş (23,2 cm)",
             "sağ cumba arka yüzü · son levhadan kesilen parçanın hadvesi; kalkan kenarında",
             "veranda çatısı yüzü · dere ya da mahya hattında açıyla kesilir",
             "veranda çatısı yüzü · tam levha"]


# BK-117 (D-212): vadiyle birlikte değişen parçalar. Cumbanın 1. sıra aşığı vadide kesilmez (madde 5); veranda deresi 10 cm uzar (madde 8);
# veranda yüzünün üçüncü sac parçası da tahtanın üstüne çıkar (madde 7); vadinin dereye döküldüğü uçtaki kalkanın alın sacı açılı kesilir (vadi ucu).
VADI_D212 = ["sağ cumba arka yüzü, 1. sıra · paftada L 90,02 cm",
             "veranda çatısı hat · 454,45 cm (paftada 444,45) · bir ucu köşede gönyeli (dere köşeyi döner), öteki ucunda kapak",
             # BK-164 (D-274): 5. inişin ağzı derenin ucundadır; vadide dere 10 cm uzar, ağız da 10 cm kayar (boru aynı yerde, köşe direğinde)
             "veranda çatısı hattı · evin köşesi (veranda çatısı deresinin ön ucu) boyunca"] + VADI_SACI[:4] + [
    "veranda çatısı yüzü · dere ya da mahya hattında açıyla kesilir", "veranda çatısı yüzü · tam levha",
    "veranda çatısı yüzü · dere ya da mahya hattında açıyla kesilir",
    # BK-157 (D-267; Lokman, 20.12.2026 07:23:35 UTC "Doğru, koda al ve canlıya kur"): alın köşede uzar, saçak sacının alnını örter
    "sağ cumba sağ kalkanı (MKS09) · arka/sağ yüz · alın ve üst kıvrımlar; köşede alttan uzun kalır, saçak sacının alnını örter; üstü ters mahyanın altında düz kesilir, sonra kalkanın eğimiyle iner, derenin üstünde biter",
    "sağ cumba sağ kalkanı (MKS09) · arka/sağ yüz · L 238 cm"]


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
    kuralından okunur. Kırma mahyasının kanadı, kulağı ve ezmesi sac açılım dosyasındandır (2 Aralık 2026); 1 Aralık sözü kayıtta durur.
    Beşiğin mahyasındaki kanat eni (26 cm) varsayım satırıdır, hakem değildir."""
    from motor import yerlesim as Y
    k = _kural()
    for soz in ("ana çatının ve verandanın birleştiği yere düz mahya geliyor açılı olduğu için",
                "daha önce seninle çizdiğimiz hatta montaj rehberinde yayımladığımız kırmızı olan damlalık geliyor"):
        assert soz in k["kaynak"]
    for soz in ("Metal kiremit mahyasında PDF'de var", "evet doğru", "düz mahyada kulak var 3 cm aşağıya 3 cm dışlara doğru"):
        assert soz in k["kirma_mahyasi_kulak"]["kaynak"]
    assert k["kirma_mahyasi_kulak"]["onceki"]["deger"] == {"asagi_cm": 3, "disa_cm": 3}
    assert "3 numaraya sadece ters mahya koyuyoruz ve metal tahta" in k["vadi"]["kaynak"]
    assert "burada bizim standartımız olan ters mahya koyuyoruz" in k["vadi"]["kaynak"]
    assert (k["durum"], k["kirma_mahyasi_kulak"]["durum"], k["duvar_damlaligi_yeri"]["durum"], k["vadi"]["durum"]) == ("lokman",) * 4
    assert k["duvar_damlaligi"]["durum"] == "varsayim"                      # yalnız 3B gösterim: bindirme, boşluk, en kısa kol
    assert (KOK / k["test"]).resolve() == Path(__file__).resolve() and "girinti.py › _birlesimler" in k["cizen"]
    deger = Y.degerler(json.loads(KURAL.read_text(encoding="utf-8")), json.loads((KOK / Y.LISTE_DOSYASI).read_text(encoding="utf-8")))
    assert deger["kose_kirmasi_birlesimi"] == {"kirma_mahyasi_kulak": {"asagi_cm": 1.5, "disa_cm": 2.0, "ezme_cm": 1.0, "kanat_cm": 21.0},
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
    assert (B["kulak"], B["kanat"], B["ezme"], B["damla"]) == ([1.5, 2.0], 21.0, 1.0, {"parca": 280, "bindirme": 20, "bosluk": 1.2, "kisa": 2})


def test_adimlar_ve_yazilar(d, secimsiz, kurulum):
    """Yeni adım ve yeni yazılar (çalışma kuralı 13: her biri Lokman'a ayrıca söylendi). "Ters mahya" adımı "Dere ve inişler"den sonra,
    kaplamadan önce; rehber 19 → 20 adım. Kaplama adımının yazısına üç paragraf (vadi kenarı, düz mahya, Z damlalık) ve üç satır girdi; öteki
    adımların yazısı aynı. Ters mahya adımı metal tahtanın montajını yazar (Lokman, 2.12.2026 21:15:01).
    Satırlar yükleme listesindeki satırı olduğu gibi yazar; Z damlalığın listede satırı yoktur (liste konusu ayrı)."""
    S, S0 = d["S"], secimsiz["S"]
    assert (secimsiz["N"], d["N"]) == (19, 20) and "tersmahya" not in S0 and "birlesim" not in secimsiz
    assert S["tersmahya"] == S["dere"] + 1 == S["kaplama"] - 1
    assert {k: v + (v > S0["dere"]) for k, v in S0.items()} == {k: v for k, v in S.items() if k != "tersmahya"}
    tm, kp, kp0 = d["adimlar"][S["tersmahya"]], d["adimlar"][S["kaplama"]], secimsiz["adimlar"][S0["kaplama"]]
    assert (tm["ad"], tm["t"]) == ("Ters mahya", "Ters mahya")
    assert tm["p"] == ("Vadi hattı, sağ cumba arka yüzü ile veranda çatısı yüzünün birleştiği iç köşedir. Kaplamadan önce vadi hattına ters "
                       "mahya döşeyin. Ters mahya nem bariyerinin üstünde, kaplamanın altında kalır; iki yüzde 22 cm kapatır. Ters mahyanın "
                       "iki kenarında 13 mm'lik kıvrım vardır. Her kenara bir metal tahta takın. Metal tahtanın ağzını aşağı çevirin, kenar "
                       "kıvrımını örtün. Metal tahtayı nem bariyerinin üstünden aşıklara vidalayın. DİKKAT: Ters mahyanın içine vida atmayın.")
    assert tm["rows"] == [[None, "Ters mahya (dere içi) L 2800", "1 adet", "liste"],
                          [None, "Metal tahta L 21 × 40 × 21 × 2800", "2 adet", "liste"]]
    ek0 = (" Vadi kenarında trapez sacın ucunu metal tahtanın üstüne oturtun. Kaplama metal tahtadan vadiye 10 cm taşar. Vidayı metal "
           "tahtaya atın; ters mahyanın içine vida atmayın.")
    ek1 = (" Kırma hattına düz mahya takın: ana çatı arka yüzü ile veranda çatısı yüzü arasındaki kırma hattı. Düz mahyanın her kanadının "
           "ucunda kulak vardır: 15 mm aşağı, 20 mm dışarı.")
    ek2 = (" Ana çatı sağ kalkanının duvarı boyunca Z damlalık takın (sağ cumba arka yüzü ve veranda çatısı yüzü). Üst kolu duvara yaslayın, "
           "alt kolu sacın üstüne bindirin. Duvarla damlalığın arasına silikonize mastik sıkın. Ana çatının saçağı alçaldığı yerde "
           "damlalığın 125 mm'lik kolunu açıyla kesin.")
    kubbe = " Kubbede önce OSB'nin üstüne fırçayla siyah bitüm izolasyon sürün."   # BK-118 (D-213; Lokman, 6 Aralık 2026 19:22:09 UTC): önce "membran serin";                   # 5 Aralık 2026'ya kadar "OSB'nin ve saçak sacının üstüne" (kubbeli kapama OSB'nin altında)
    assert kubbe in kp0["p"] and kp["p"] == kp0["p"].replace(kubbe, ek0 + ek1 + ek2 + kubbe)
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
    assert (adet("Ters mahya (dere içi)"), adet("Metal tahta"), adet("Kırma mahyası"), adet("Özel mahya (geniş)")) == (1, 2, 1, 2)
    assert not [s for s in kurulum["satirlar"] if "amlalık" in s["kalem"]]


def test_secimsiz_veride_iz_yok(secimsiz):
    """Seçim yazılmazsa veriye birleşimden hiçbir anahtar girmez: yüzlerde `dere`, `vadi_komsu` yok; şablon eski yoldan çizer."""
    assert not any(k in y for y in secimsiz["yuz"].values() for k in ("dere", "dere_yan", "dere_yazi", "vadi_komsu", "vadi_duvar"))
    assert secimsiz["metin"]["tersmahya"] == {"ad": "—", "gorev": "—", "liste": "—"} and "tersmahya" not in secimsiz["S"]


# ---------------------------------------------------------------- sahne: K1 yer, K2 kesit, K3 çakışma, K4 gerileme

def test_k1_parcalar_yerinde(d, sahne):
    """K1. Sayfa hatasız; hakemin ölçtüğü 11 parça: birleşimin 7 parçası ve kubbe çatısının düz duvar kenarındaki 4 parça (2 Z damlalık,
    2 mastik). Düz mahya kırma hattının iki ucu arasında (üstte ana çatının alın sacı, altta saçak köşesi); ters mahya tek parça, vadi
    hattında, kalkan duvarından saçağa; Z damlalık kalkan betopanının dış yüzünde, başı vadi köşesinde, parçalar `parca` boyunda ve
    `bindirme` kadar üst üste. Kartlardaki boy hattın eğimli boyu. Her parçanın kutusu Lokman'a gösterilen yerde (`yerler.json`)."""
    es, B, Y, yer = _kural()["hakem"]["yer"]["esik_cm"], d["birlesim"], d["yuz"], sahne["hakem"]["yerler"]
    assert sahne["hakem"]["hatalar"] == [] and [(y["ad"], y["adim"]) for y in yer] == [(a, d["S"][s]) for a, s in YENI + KUBBE]
    bek = json.loads(YERLER.read_text(encoding="utf-8"))["yerler"]
    assert [(y["ad"], y["adim"], y["bu"]) for y in yer] == [(y["ad"], y["adim"], y["bu"]) for y in bek]
    for y, b in zip(yer, bek):
        assert max(abs(u - v) for u, v in zip(y["kutu"], b["kutu"])) <= es, (y["ad"], y["kutu"], b["kutu"])
    boy3 = lambda k, p, q: math.hypot(math.dist(p, q), sum((q[i] - p[i]) * Y[k]["d"][i] for i in (0, 1)) * d["R"][Y[k]["R"]]["tan"])   # noqa: E731
    cm = lambda y: float(y["bu"].split(" · ")[-1].split(" cm")[0].replace(",", "."))                                              # noqa: E731
    # düz mahya
    (kr,), mh = B["kirma"], next(y for y in yer if y["ad"] == MAHYA)
    ALT_UC = 5.35   # cm, BK-117 (D-212) madde 10 (Lokman 06:17:17 UTC "onaylıyorum"): alt uç saçak köşesinde değil, trapez sacın dereye giren ucunun hizasında (taşma 4 + 1,35)
    assert abs(mh["kutu"][0] - kr["p"][0]) <= es and abs(mh["kutu"][1] - (kr["q"][0] + ALT_UC)) <= es and abs(mh["kutu"][3] - (kr["alt"][0][0][1] + ALT_UC)) <= es
    assert abs(cm(mh) - boy3(kr["yuz"][1], kr["p"], [kr["q"][0] + ALT_UC, kr["q"][1] + ALT_UC])) <= es   # 45° kırma hattı boyunca uzar: 150 → 156 cm
    # ters mahya tek parça (Lokman, 2.12.2026): kutusu iki yüzün vadi kenarının uçlarını içerir; boyu hattın eğimli boyu
    (tm,) = [y for y in yer if y["ad"] == TERS]
    x0, x1, y0, y1 = tm["kutu"][:4]
    for k in B["vadi"][0]["yuz"]:
        for p in Y[k]["dere"]:
            assert x0 - es <= p[0] <= x1 + es and y0 - es <= p[1] <= y1 + es
        assert abs(cm(tm) - boy3(k, *Y[k]["dere"])) <= es
    assert x0 >= B["duvar"][0]["x"] - 0.01                                               # kalkan duvarının içine girmez
    # Z damlalık: duvarın yüzünde; cumba kenarında tek parça vadi köşesinde biter; veranda kenarında vadi köşesinden başlar
    dm, (cu, ve), DP = [y for y in yer if y["ad"] == DAMLA][:3], B["duvar"], B["damla"]                 # ilk 3: birleşim; son 2: kubbe
    assert all(dv["x"] - 0.01 <= y["kutu"][0] <= dv["x"] + es for y in dm for dv in B["duvar"])
    assert abs(dm[0]["kutu"][3] - cu["a"][1]) <= es and dm[0]["kutu"][2] >= cu["a"][0]
    assert abs(dm[1]["kutu"][2] - ve["a"][0]) <= es and dm[2]["kutu"][3] <= ve["a"][1]
    assert dm[1]["kutu"][3] - dm[1]["kutu"][2] == pytest.approx(DP["parca"], abs=0.1)
    assert dm[1]["kutu"][3] - dm[2]["kutu"][2] == pytest.approx(DP["bindirme"], abs=0.1)
    assert all(y["kutu"][3] - y["kutu"][2] > DP["bindirme"] for y in dm)                 # bindirmenin içinde kalan artık parça yok
    # mastik damlalığın boyunu geçmez (tam kesitli kısım boyunca)
    ms = [y for y in yer if y["ad"] == MASTIK][:2]
    assert dm[0]["kutu"][2] <= ms[0]["kutu"][2] and ms[0]["kutu"][3] <= dm[0]["kutu"][3] + 0.01
    assert ms[1]["kutu"][2] >= dm[1]["kutu"][2] - 0.01 and ms[1]["kutu"][3] <= dm[2]["kutu"][3]


def test_k2_kesitler(d, sahne):
    """K2. Z damlalık Lokman'ın 20 Kasım 2026 kesitinde: 10 / 40 / 125 / 25 mm; 130°, 90°, 135° (yatay parçanın kutusu: en 25 · cos 45° +
    40 + 10 · cos 50° mm, yükseklik 10 · sin 50° + 125 + 25 · sin 45° mm, 1 mm sacla). Kesiti sundurmadaki işlev çizer (D-183 madde 7:
    onaylı parçanın kodu kullanılır). Düz mahya sac açılım dosyasındaki kesitte (Lokman, 2.12.2026 20:34:44): kanat 21 cm; kulak kanat
    ucundan 15 mm aşağı (kanada dik), sonra 20 mm dışarı (kanada paralel); kulağın ucunda sac 10 mm geri katlanır (ezme; katın 3 mm'lik
    aralığı gösterimdir)."""
    es, yer = _kural()["hakem"]["kesit"]["esik_cm"], sahne["hakem"]["yerler"]
    c45, c50, s50 = math.sqrt(0.5), math.cos(math.radians(50)), math.sin(math.radians(50))
    z = [y for y in yer if y["ad"] == DAMLA][1]["kutu"]                                  # veranda kenarı, 1. parça (tam kesit, yatay)
    assert z[1] - z[0] == pytest.approx(2.5 * c45 + 4 + 1 * c50 + 0.1, abs=es)
    assert z[5] - z[4] == pytest.approx(1 * s50 + 12.5 + 2.5 * c45 + 0.1, abs=es)
    js = SAHNE.read_text(encoding="utf-8")
    assert js.count("function zDamlaKesit(") == 1 and js.count("zDamlaKesit(") == 3
    assert "const zKesit = k => zDamlaKesit(DD, T_, hadve, dudak, k);" in js and "const kes = k => zDamlaKesit(0, T_, hadve, () => 0, k)" in js
    # düz mahya: kesit çokgeninin 18 köşesi = orta çizginin 9 noktası (ezme ucu, kulak ucu, kulak dibi, kanat ucu, tepe, …), sacın iki yüzünde
    P = next(y for y in yer if y["ad"] == MAHYA)["kesit"]
    assert len(P) == 18
    orta, kalan = [], list(P)
    while kalan:
        a = kalan.pop(0)
        b = min(kalan, key=lambda q: math.dist(a, q))
        assert math.dist(a, b) < 0.4                                                     # sacın iki yüzü (0,5 mm); kulak ucundaki katta 3,4 mm
        kalan.remove(b)
        orta.append([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])
    tepe = max(orta, key=lambda p: p[1])
    (asagi, disa), ezme = d["birlesim"]["kulak"], d["birlesim"]["ezme"]
    for yan in (-1, 1):
        uc_ = [p for p in orta if (p[0] - tepe[0]) * yan > 0.5]
        assert len(uc_) == 4
        kulak_ucu = max(uc_, key=lambda p: abs(p[0] - tepe[0]))
        kanat_ucu = max(uc_, key=lambda p: p[1])
        dip = min((p for p in uc_ if p not in (kulak_ucu, kanat_ucu)), key=lambda p: math.dist(p, kanat_ucu))
        (ezme_ucu,) = [p for p in uc_ if p not in (kulak_ucu, kanat_ucu, dip)]
        kanat = [kanat_ucu[0] - tepe[0], kanat_ucu[1] - tepe[1]]
        inis = [dip[0] - kanat_ucu[0], dip[1] - kanat_ucu[1]]
        cikis = [kulak_ucu[0] - dip[0], kulak_ucu[1] - dip[1]]
        assert math.hypot(*inis) == pytest.approx(asagi, abs=es) and math.hypot(*cikis) == pytest.approx(disa, abs=es)
        assert math.hypot(*kanat) == pytest.approx(d["birlesim"]["kanat"], abs=es)       # kulağın dışarı dönen 20 mm'si kanadın dışında
        assert abs(kanat[0] * inis[0] + kanat[1] * inis[1]) / (math.hypot(*kanat) * math.hypot(*inis)) < 0.01      # aşağı: kanada dik
        assert abs(kanat[0] * cikis[1] - kanat[1] * cikis[0]) / (math.hypot(*kanat) * math.hypot(*cikis)) < 0.01   # dışarı: kanada paralel
        assert inis[1] < 0 and (cikis[0] * yan) > 0
        geri = [ezme_ucu[0] - kulak_ucu[0], ezme_ucu[1] - kulak_ucu[1]]                  # ezme: kulağın ucundan geri dönen kat
        assert -(geri[0] * cikis[0] + geri[1] * cikis[1]) / math.hypot(*cikis) == pytest.approx(ezme, abs=es)
        assert abs(geri[0] * cikis[1] - geri[1] * cikis[0]) / math.hypot(*cikis) == pytest.approx(0.3, abs=es)


def test_k3_cakisma_yok(sahne):
    """K3. Lokman, 20.11.2026 22:59: "hiç bir zaman kesişme olmasın". Düz mahya, Z damlalık (7 ağ: birleşimde 3 parça 5 ağ, ikisinde kısalan
    kol ayrı ağ; kubbede 2), mastik (birleşimde 2, kubbede 2) ve ters mahya (6 ağ: iki yüzün her birinde kanat ve kenar kıvrımının iki
    katı) başka hiçbir parçanın içine girmez; başka parça da onların içine girmez. Metal tahtayı bu hakem ölçmez: bilinmiyor."""
    h = sahne["hakem"]
    assert h["hatalar"] == [] and h["parcalar"] == {TERS: 6, MAHYA: 1, DAMLA: 7, MASTIK: 4}
    assert len(h["cakisma"]) <= _kural()["hakem"]["cakisma"]["esik_adet"], h["cakisma"][:3]


def test_k4_oteki_parcalar_ayni(d, secimsiz, sahne):
    """K4. Seçimli rehber = seçimsiz rehber + birleşimin 9 parçası (ters mahya, 2 metal tahta, düz mahya, 3 Z damlalık, 2 mastik). Seçimsiz
    rehberin 459 parçasının hepsi seçimli rehberde: adı, kartı, kart satırları ve adımı aynı ("Dere ve inişler"den sonraki adımların
    numarası bir büyük), adım içindeki sırası aynı. Geometrisi (iz) de aynı; yalnız vadi kenarındaki 6 trapez sac parçası değişir: sac
    metal tahtanın üstüne oturur ve tahtadan vadiye 10 cm taşar (Lokman, 2.12.2026 21:16:25). Kubbenin Z damlalığı ve mastiği (4 parça)
    iki rehberde aynı. Kaplama adımında kubbenin membranı, yaprak shingle'ı, Z damlalığı ve mastiği yine en sonda (M-21 kilidi ayrıca
    `test_m21_tk11_kubbe.py`'de). On dördüncü taslak (Lokman, 5 Aralık 2026 09:20:15 UTC "hepsini onaylıyorum mühürle"): iki rehberde de
    bir parça fazla (458 → 459, 467 → 468): kubbenin altında 3 alt çerçeve, kalkanda 2 betopan parçası eksik; 3 kubbe saçak sacının
    yerine 3 kubbeli kapama."""
    z, z0, S, S0 = sahne["iz"], sahne["iz0"], d["S"], secimsiz["S"]
    assert z["hatalar"] == [] == z0["hatalar"] and (z0["N"], z0["parca"], z["N"], z["parca"]) == (19, 501, 20, 510)   # BK-164 (D-274): 499 → 501, 508 → 510, 5. ve 6. dere inişi; BK-125 (D-220): 501 → 499, 510 → 508 (içteki baş makas omegası); BK-118 (D-213): 455 → 501, 464 → 510 (OSB levhaları, nem şeritleri); BK-117 (D-212): 459 → 455, 468 → 464
    yeni_ad = {a for a, _ in YENI} | {METAL}                                              # Z damlalık ve mastik kubbede de var: ayrıca kıyaslanır
    kay = lambda s: s + (s > S0["dere"])                                                  # noqa: E731
    anahtar = lambda p: (p["ad"], p["kod"], json.dumps(p["satir"], ensure_ascii=False), tuple(p["anim"]))   # noqa: E731
    eski = sorted((p for p in z["parts"] if p["ad"] not in yeni_ad), key=lambda p: (p["s"], p["o"]))
    eski0 = sorted((p for p in z0["parts"] if p["ad"] not in yeni_ad), key=lambda p: (kay(p["s"]), p["o"]))
    assert len(eski) == len(eski0) == 497   # BK-164 (D-274): 495 → 497 (5. ve 6. dere inişi); BK-125 (D-220): 497 → 495 (−2 içteki baş makas omegası); BK-118 (D-213): 451 → 497 (+2 kiriş, −2 tavan omegası, OSB 4 → 42, nem bariyeri 4 → 12); BK-117 (D-212): 455 → 451 (tavan omegası −4, alçıpan +2, baş makas omegası −2, betopan −1, trapez mahya +1)
    # BK-117 (D-212): vadinin dereye döküldüğü uçta dere 10 cm uzar (Lokman 05:46:32 UTC); vadi yalnız seçimli rehberde vardır: kart yazısı farklı tek parça veranda deresi
    kart_farki = [(dict(p["satir"])["Bu parça"], dict(q["satir"])["Bu parça"]) for p, q in zip(eski, eski0) if (p["s"],) + anahtar(p) != (kay(q["s"]),) + anahtar(q)]
    assert kart_farki == [("veranda çatısı hat · 454,45 cm (paftada 444,45) · bir ucu köşede gönyeli (dere köşeyi döner), öteki ucunda kapak",
                           "veranda çatısı hat · 444,45 cm (paftada 444,45) · bir ucu köşede gönyeli (dere köşeyi döner), öteki ucunda kapak")]
    assert Counter(p["ad"] for p in z0["parts"] if p["ad"] in yeni_ad) == Counter(a for a, _ in KUBBE)
    assert Counter(p["ad"] for p in z["parts"] if p["ad"] in yeni_ad) == Counter([a for a, _ in YENI + KUBBE] + [METAL] * 2)
    kubbe = lambda zz: sorted((anahtar(p), p["geo"], p["n"]) for p in zz["parts"]         # noqa: E731
                              if p["ad"] in (DAMLA, MASTIK) and "kubbe çatısı" in dict(p["satir"])["Bu parça"])
    assert kubbe(z) == kubbe(z0) and len(kubbe(z0)) == 4
    degisen = [dict(p["satir"])["Bu parça"] for p, q in zip(eski, eski0) if (p["geo"], p["n"]) != (q["geo"], q["n"])]
    assert degisen == VADI_D212 and _kural()["hakem"]["gerileme"]["esik_adet"] == 0
    # adımların sayfadaki yazısı: yeni adım ve kaplama adımı dışında aynı (adım sayacı 19 → 20)
    say = lambda t: t.replace("/ 20", "/ N").replace("/ 19", "/ N")                      # noqa: E731
    for i0, a0 in enumerate(z0["adimlar"]):
        a = z["adimlar"][kay(i0)]
        assert (a["t"], a["rozet"][1]) == (a0["t"], a0["rozet"][1])
        if i0 not in (0, S0["kaplama"]):                                                  # 0: genel bakış (adım sayısı ve genel liste)
            assert (a["p"], a["satirlar"], a["kamera"]) == (a0["p"], a0["satirlar"], a0["kamera"])
        if i0:
            assert say(a["eyebrow"]).replace(f"Adım {kay(i0)}", "Adım") == say(a0["eyebrow"]).replace(f"Adım {i0}", "Adım")
    assert z["adimlar"][S["tersmahya"]]["t"] == "Ters mahya" and z["adimlar"][S["tersmahya"]]["gorunen"] == z0["adimlar"][S0["dere"]]["gorunen"] + 3
    assert [p["ad"] for p in sorted((p for p in z["parts"] if p["s"] == S["tersmahya"]), key=lambda p: p["o"])] == [TERS, METAL, METAL]
    # kaplama adımında sıra: saclar, beşik mahyaları, düz mahya, damlalık ve mastik, en sonda kubbenin membranı, shingle'ı, damlalığı ve mastiği
    kp = [p["ad"] for p in sorted((p for p in z["parts"] if p["s"] == S["kaplama"]), key=lambda p: p["o"])]
    assert kp[-16:] == ([MAHYA, DAMLA, MASTIK, DAMLA, DAMLA, MASTIK] + ["Bitüm izolasyon · kubbe"] * 3 + ["Yaprak shingle (antrasit) · kubbe"] * 3
                        + [DAMLA, MASTIK] * 2)
    assert kp.index(MAHYA) > max(i for i, a in enumerate(kp) if a.startswith("Trapez sac"))


# BK-127 (D-222; Lokman 8 Aralık 2026 04:51:04 UTC "Evet, bağla"): Z damlalık CK-08 kartında; kartın ölçüsü ve IFC satırı eklenir
KART_CK08 = {"Kart ölçüsü": "L 2800 (`kurallar/liste/prefabrik.json › teras_damlaligi`); Z kesit 10 / 40 / 125 / 25 mm, 130°, 90°, 135° (Lokman'ın kesiti, "
                             "D-133); hattın boyu parçada", "IFC": "IfcCoveringType · ROOFING"}


def test_kartlar(sahne):
    """Yeni parçaların kimlik kartı (her satır Lokman'a söylendi). Z damlalığın ve mastiğin yazıları sundurmadaki onaylı kartın yazısı;
    "Liste" satırı listedeki satırı olduğu gibi yazar (damlalığın listede satırı yok; liste konusu ayrı). Kubbe çatısının Z damlalığı ve
    mastiği aynı adı taşır; kartları kubbenin kartıdır (BK-109)."""
    P = {a: [dict(p["satir"]) for p in sorted(sahne["iz"]["parts"], key=lambda p: (p["s"], p["o"])) if p["ad"] == a]
         for a in {a for a, _ in YENI} | {METAL}}
    assert P[MAHYA] == [{
        "Bu parça": "ana çatı arka yüzü ile veranda çatısı yüzü arasındaki kırma hattı · 156 cm",   # BK-117 (D-212) hata 10: dere hizasına kadar
        "Kesit": "iki kanat, her biri 210 mm; kanadın ucunda kulak: 15 mm aşağı, 20 mm dışarı, ucunda 10 mm ezme (sac açılım dosyası; Lokman, "
                 "2.12.2026)",
        "Montaj": "kaplamadan sonra takılır; üst ucu ana çatının alın sacına dayanır, alt ucu saçak hizasında açıyla kesilir",
        "Görev": "iki yüzün birleştiği dış köşeyi (kırma hattı) örter",
        "Liste": "Kırma mahyası (metal kiremit mahyası, çapraz eğim) L 2800 · 1 adet"}]
    ortak = {"Kesit": "10 / 40 / 125 / 25 mm; açılar 130°, 90°, 135° (Lokman, 20.11.2026)",
             "Montaj": "üst kol duvara yaslanır, damlalık vidayla sıkıştırılır; alt kol sacın üstüne biner",
             "Görev": "duvardan süzülen suyu sacın üstüne akıtır",
             "Liste": "listede satırı yok; bu kenar listede Özel mahya (geniş) L 2800 · 2 adet satırında", **KART_CK08}
    kesim = "ana çatının saçağı alçaldığı yerde 125 mm'lik kol sahada açıyla kesilir"
    assert P[DAMLA] == [
        {"Bu parça": "sağ cumba arka yüzü · 1. parça · 111 cm, ana çatı sağ kalkanının duvarı boyunca", **ortak, "Kesim": f"{kesim} (son 14 cm)"},
        {"Bu parça": "veranda çatısı yüzü · 1. parça · 280 cm, ana çatı sağ kalkanının duvarı boyunca", **ortak},
        {"Bu parça": "veranda çatısı yüzü · 2. parça · 123 cm, ana çatı sağ kalkanının duvarı boyunca; öncekinin üstüne 20 cm biner", **ortak,
         "Kesim": f"{kesim} (son 32 cm)"}] + [
        {"Bu parça": f"kubbe çatısı, {yuz} yüz · düz duvar boyunca 153 cm",   # BK-117 (D-212): damlalık tepeye kadar (Lokman 11:18:12 UTC)
         "Kesit": "10 / 40 / 125 / 25 mm; açılar 130°, 90°, 135° (sac açılım dosyası)",
         "Yön": "40 mm'lik kısa kol duvarda, 125 mm'lik uzun kol kubbe çatısının üstünde (Lokman, 2.12.2026)",
         "Montaj": "duvardaki kolun üst dudağı duvara yaslanır, damlalık vidayla sıkıştırılır; çatıdaki kolun dudağı shingle'a iner",
         "Görev": "duvardan süzülen suyu kubbe çatısının üstüne akıtır",
         "Kesim": "saçak hizasında 125 mm'lik kol açıyla kesilir (ilk 14 cm); duvardaki kol tepeye, makasa kadar çıkar ve baş makas omegasının çıkıntısının "
                  "üstüne biner; kolun dudağı çıkıntının yerinde kertilir (son 31 cm)",
         "Liste": "Özel mahya (geniş) L 2800 · 2 adet", **KART_CK08} for yuz in ("soldaki", "sağdaki")]
    assert P[MASTIK] == [{"Bu parça": f"duvarla Z damlalık arasına sıkılır ({yuz})", "Liste": "Silikonize mastik · 9 adet (listedeki mastikten; ayrı satır yok)",
                          "Kaynak": "Lokman, 20.11.2026 12:53:18: araya mastik sıkılıyor"} for yuz in ("sağ cumba arka yüzü", "veranda çatısı yüzü")] + [
        {"Bu parça": f"duvarla Z damlalık arasına sıkılır (kubbe çatısı, {yuz} yüz)"} for yuz in ("soldaki", "sağdaki")]
    assert P[TERS] == [{
        "Bu parça": "sağ cumba arka yüzü · veranda çatısı yüzü ile birleştiği vadi hattı · 185 cm",
        "Kesit": "tek parça, iki kanat; her kanat 220 mm. Her kanadın dış kenarında kıvrım: 13 mm yukarı, 13 mm içe (sac açılım dosyası; Lokman, "
                 "2.12.2026)",
        "Görev": "iki yüzün birleştiği iç köşede (vadi) suyu saçağa indirir; kaplama bunun üstünde açıyla kesilir",
        "Liste": "Ters mahya (dere içi) L 2800 · 1 adet"}]
    tahta = {"Kesit": "U kesit 21 / 40 / 21 mm; ağzı aşağı bakar",
             "Yer": "ters mahyanın kenar kıvrımının üstünde, dışa kayık (Lokman, 2.12.2026)",
             "Montaj": "nem bariyerinin üstünden aşıklara vidalanır. Trapez sacın ucu metal tahtanın üstüne oturur, tahtadan vadiye 10 cm taşar. "
                       "Trapez sacın vidası metal tahtaya atılır",
             "Görev": "ince ters mahyanın kenarını güçlendirir; ters mahyanın içine vida atılmaz",
             "Liste": "Metal tahta L 21 × 40 × 21 × 2800 · 2 adet"}
    assert P[METAL] == [{"Bu parça": "sağ cumba arka yüzü · ters mahyanın kenarı · 184 cm", **tahta},   # BK-117 (D-212) madde 7: tahta vadinin bütün boyunca (Lokman 05:55:22 UTC "Metal tahtayı onaylıyorum")
                        {"Bu parça": "veranda çatısı yüzü · ters mahyanın kenarı · 187 cm", **tahta}]
