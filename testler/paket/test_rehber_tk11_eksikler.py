"""63 m² tek evin (TK-11) montaj rehberinde 29 Kasım 2026 düzeltmeleri (BK-97, D-181) ve verandanın saçak sacı, deresi ve inişi
(BK-99, D-187).

Lokman, 29 Kasım 2026 (UTC), `main`'den (`07be6e25`) üretilen rehber için:
- 09:47:59 "kubbeyi onaylıyorum ama rehberde eksikler var kubbeyi mühürle"
- 09:48:27 "5. adımda hol diyor ama bir işlem yapmıyor"
- 09:49:27 "9. adımda makasları koyarken daha önceden zaten diğer montaj rehberlerinde olduğu gibi sırayla değil bir anda koyuyor önceki
  montaj rehberlerinde sırayla koyuyordu onlardan örnek al"
- 09:50:42 (kendi ekran görüntüsüyle) "10. adımda binanın arkasından değil bu persfektiften koy baş makas betopanı ve Z sini"
- 09:53:09 "dere koyduğun her yere saçak sacı koyman gerekiyor verandanın ön tarafına saçak sacı koymadın birebir ana çatı sacak sacı ile
  aynı 30 cm"
- 09:54:12 (kendi ekran görüntüsüyle) "dereleride bu açıyla koy ama 1 hata var şimdi onuda gönderiyorum"
- 09:56:21 "verandadaki dere iniş boruları hatalı ve dere köşeli değil yani dere binanın sağından devam edip soluna doğru ilerlemeli tam
  köşeyede iniş koymalısın ve verandanın bittiği yere köşeli dere daha önce koydun ama iç köşe olarak örnek çapraz cumbalı binalarda yani
  dere sürekli olmalı"
- 09:57:51 "verandanın ön tarafına koyduğun dere bizimle alakalı değil nereden buldun onu bizim dere standartımız belli ve kodda kayıtta
  olması gerekiyor"
- 10:01:51 (kendi ekran görüntüsüyle) "TK-11 montaj rehberindeki 7. adımı, daha önce yaptığımız, … 62m2 … 7. adımdaki veranda kolon ve
  kirişler gibi yerleştir"
- 10:08:35 "7. adım çok basit 62 m² deki gibi tek tek yerleştir profilleri ve benim sana verdiğim açıda yerleştir ha sıkıntı olacaksa
  62 m² deki gibi yakın markajdan yerleştir teknik hiç bir şey istemiyorum"
- 10:08:48 "sadece sunum açı ve yerleşim animasyonu"
- 10:45:22 önce/sonra görüntülerine ("Verandanın deresi ve saçak sacı böyle doğru mu?"): "doğru"

Verandanın saçağı ve deresi (09:53:09, 09:56:21, 09:57:51) BK-97'den ayrıldı: Lokman 29 Kasım 11:15:58'de sırayı değiştirdi (önce hakem
tablosu, sonra düzeltme). Hakem tablosu D-186'dır (`testler/paket/test_hakem_sacak_dere.py`). Lokman, 30 Kasım 2026 07:21:25 UTC:
"şundan dolayı söyledim artık veranda deresini bitir ve rehberi yayımlayalım". Düzeltme BK-99'dur (D-187): `rehber.mahal_sacagi`.

Lokman, 30 Kasım 2026 (UTC), sonuç ve soru resmine iğneli üç yorum (D-187):
- 20:20:05 (düzeltilmiş sağ arka köşe resmine) "bu doğru"
- 20:20:13 (kesit eskizinde tırnağın dudağın içinde olduğu yere) "bu doğru"
- 20:30:49 (köşede dışarıda kalan çapraz makas ucuna) "montajcı burayı açıyla düzelterek aşık hizasına alır yani bu şekilde olmaz yada,
  sığmazsa kubbe makaslarındaki gibi spirel ile keser"
Saçak hizası esas: verandada da tırnak dudağın içinde; veranda makaslarının saçak hizasını geçen ucu rehberde kesik çizilir.

Düzeltmelerin hepsi evin rehber girdisindeki (`araclar/paket/girdi/TK11_r02_rehber.json`) `rehber` anahtarına bağlı; anahtarsız İş Emri
eski yoldan gider (`test_secimsiz_girdi_eski_yoldan`; 27 Kasım'ın hedef örneği `test_rehber_tk11_63.py`'de aynen). Kubbe M-21'de
(`test_m21_tk11_kubbe.py`). Bütün rehberin hedef örneği Lokman'ın rehber onayından sonra, ayrı PR'da (D-28 madde 2).

BK-100 (D-189, 1 Aralık 2026): girdiye bir seçim daha girdi, `cati_birlesimi` (kırma hattında düz mahya, kalkan duvarı boyunca Z
damlalık, vadi hattında ters mahya; rehber 20 adım, 462 parça). Bu dosyanın vakaları BK-97 ve BK-99'un seçimleriyle (`REHBER`) kurar ve
aynen durur: o seçimlerle rehber 30 Kasım'daki gibidir (19 adım, 454 parça). Girdinin bugünkü seçimleri `GIRDI_REHBER`'dedir. Birleşimli
rehberin vakaları ve "öteki her şey aynı" kıyası `test_rehber_tk11_birlesim.py`'dedir.

BK-109 (D-200; Lokman, 2, 4 ve 5 Aralık 2026 UTC; rehberin bütününe onay 4 Aralık 2026 14:02:48 UTC "onaylıyorum" ve 5 Aralık 2026
09:20:15 UTC "hepsini onaylıyorum mühürle"). Bu dosyada 3 vaka yeni
hâli bekler (gerekçe `docs/is_emirleri/BK-109.md` › "Değişen test vakaları"; sayılar `kurallar/rehber/sac_parcalari.json`):
- 2 Aralık 17:29:22 "köşeye yakın dereleri her zaman köşe direği hizasında indir bu kuraldır bir daha bozulmasın": köşeye yakın iniş
  duvar ucundan 17 cm'de değil, köşe direğinin hizasında (duvar ucundan 3 cm; `kose_inisi`).
- `REHBER` seçimleriyle rehber 454 → 458 parça (girdinin seçimleriyle 462 → 467): kubbe çatısının düz duvar kenarında 2 Z damlalık ve
  2 mastik (2 Aralık 17:27:48 "kubbenin üstünede damlalık geliyor"; +4); trapez sacın dizilimi (3 Aralık 05:19:28; mahya 10 → 9, kesim
  parçası 5 → 6, son levhadan çıkan parça 0 → 2; +2); saçak omegasının yanındaki 2 tavan omegası çizilmez (4 Aralık 14:44:47; −2).
  On dördüncü taslakta 458 → 459 (girdinin seçimleriyle 467 → 468): kubbenin altında 3 parça alt çerçeve (4 Aralık 21:47:54 "1. Adım
  alt çerçeve kubbenin altınada geliyor"; +3); cumba makasının önde durduğu yerde 2 betopan parçası çizilmez (21:52:06 "ana makasın
  önüne gelen cumba makasının olduğu yerde betopan kaplama yapmıyoruz"; −2); 3 kubbe saçak sacının yerine 3 kubbeli kapama (22:00:15;
  eskize 5 Aralık 08:24:01 "onaylıyorum"; 0).
- 4 Aralık 05:09:45 "geriye kalan tümünü mühendis çizimine uy": aşığın tabanı 96 mm (87 mm idi). Verandanın saçaktaki ve en üstteki aşık
  sırası 0,45 cm içeride yazılır (4,44 → 4,89 cm; 152,88 → 152,43 cm); aşığın dış kenarı aynı yerdedir.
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
ODALAR = ["YATAK ODASI 1", "BANYO", "YATAK ODASI 2", "YAŞAMA ALANI", "HOL"]
# Lokman'ın ekran görüntülerindeki bakış: veranda (10:01:51), baş makas betopanı ve Z (09:50:42), dere (09:54:12); bina sağ arkadan
KAMERA = {"veranda": {"t": [0.2, 0.6, -0.2], "az": 2.15, "el": 0.62, "d": 14.5},
          "kalkan": {"t": [0, 1.8, 0], "az": 2.1, "el": 0.4, "d": 14},
          "dere": {"t": [0, 1.4, 0], "az": 2.1, "el": 0.6, "d": 15.5}}
REHBER = {"surum": "D-212", "oda_sirasi": ODALAR[:-1], "adimsiz_oda": ["HOL"], "kubbe": "karkasli_pano", "makas": "sirayla", "mahal_sacagi": "standart",
          "adim": {"veranda": {"kamera": KAMERA["veranda"], "aralik": 0.8}, "kalkan": {"kamera": KAMERA["kalkan"]},
                   "dere": {"kamera": KAMERA["dere"]}}}
# Lokman, 4 Aralık 2026 21:56:36 UTC (tavan omegaları adımının ekran görüntüsüyle): "omegaları dizerken bu açıdan göster"; 21:56:48 UTC:
# "tüm adımların açılarını bir daha gözden geçir". Tavan omegaları adımı gönderdiği açıda (veranda köşesinden, yukarıdan); öteki yedi adımın
# açısı oturumun gözden geçirmesidir (BK-109).
KOSE = {"t": [0.2, 1.6, -0.2], "az": 2.3, "el": 0.62, "d": 14}
KAMERA_109 = {"omega": KOSE, "makas": KOSE, "tomega": KOSE, "alcipan": KOSE, "izo": KOSE,
              "sacak": {"t": [0.2, 1.6, -0.2], "az": 2.3, "el": 0.42, "d": 13},
              "tersmahya": {"t": [3.2, 2.9, -0.4], "az": 2.0, "el": 0.85, "d": 8},
              "alin": {"t": [0.2, 1.8, -0.2], "az": 2.3, "el": 0.45, "d": 14}}
# girdinin bugünkü seçimleri (BK-100: çatı birleşimi; BK-109: sekiz adımın bakışı; BK-123: baş makas omegasının iç kulağı)
GIRDI_REHBER = {**REHBER, "cati_birlesimi": "standart", "bas_makas_omegasi": "kulak_kesik", "sacak_saci": "omega_altinda", "ic_bas_makas_omegasi": "yok", "osb_kalkan_ucu": "tam", "alin_ucu": "catiya_gore", "kartsiz_parca": "var_olan_kart", "ic_kapi": "lambali", "kubbe_on_penceresi": "bina_kodu", "alin_kosesi": "surekli", "ek_inis": "mahal_ucu_ve_on_orta", "adim": {**REHBER["adim"], **{k: {"kamera": v} for k, v in KAMERA_109.items()}}}
MAKASLAR = ["MK01", "MK02", "MK03", "MK04", "MK05", "MK14", "MK06",       # ana çatı: soldan sağa (iki uçta baş makas)
            "MK13", "MK07",                                               # sağ cumba
            "MK12", "MK11", "MK10", "MK08", "MK09",                       # verandanın kısa makasları, çapraz makas
            "K-MKS-14", "K-MKS-15", "K-MKS-16"]                           # kubbe


@pytest.fixture(scope="module")
def kurulum(tmp_path_factory):
    """Evin yükleme listesi ve kart modeli, bir kez (kart modeli ~20 sn). `kur(rehber)` rehber verisini aynı kart klasöründen, İş
    Emri'nin `rehber` anahtarı değiştirilerek kurar; seçim verilmezse BK-97 ve BK-99'un seçimleriyle (`REHBER`; BK-100'ün
    `cati_birlesimi` seçimi yok)."""
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import veri
    ie = json.loads(IE.read_text(encoding="utf-8"))
    tmp = tmp_path_factory.mktemp("tk11_eksikler")
    satirlar = uret.listeler(copy.deepcopy(ie), ["ters"])["ters"]["satirlar"]
    uret.kart_modeli(copy.deepcopy(ie), tmp, "TK-11")

    def kur(rehber=REHBER):
        ie_ = copy.deepcopy(ie)
        ie_["rehber"] = copy.deepcopy(rehber)
        try:
            return veri.kur(ie_, tmp / "kart", "TK-11", copy.deepcopy(satirlar), "TK-11")
        finally:
            G.lento_ayarla({})                           # lento modül durumudur (BK-23): öteki testlere sızmaz
    return {"ie": ie, "kur": kur}


@pytest.fixture(scope="module")
def d(kurulum):
    return kurulum["kur"]()


@pytest.fixture(scope="module")
def onceki(kurulum):
    """28 Kasım'ın (BK-95) seçimleriyle aynı ev: yalnız oda sırası ve kubbe. Bugünkü dört seçim yok."""
    return kurulum["kur"]({"surum": "D-212", "oda_sirasi": ODALAR, "kubbe": "karkasli_pano"})


def test_girdinin_rehber_secimleri(kurulum):
    """Girdi BK-97 ve BK-99'un seçimlerini aynen taşır; BK-100'de `cati_birlesimi`, BK-109'da sekiz adımın bakışı (`KAMERA_109`) eklendi."""
    assert kurulum["ie"]["rehber"] == GIRDI_REHBER
    assert {k: v for k, v in GIRDI_REHBER.items() if k not in ("cati_birlesimi", "adim", "bas_makas_omegasi", "sacak_saci", "ic_bas_makas_omegasi", "osb_kalkan_ucu", "alin_ucu", "kartsiz_parca", "ic_kapi", "kubbe_on_penceresi", "alin_kosesi", "ek_inis")} == {k: v for k, v in REHBER.items() if k != "adim"}
    assert {k: v for k, v in GIRDI_REHBER["adim"].items() if k not in KAMERA_109} == REHBER["adim"] and not set(KAMERA_109) & set(KAMERA)


# ---------------------------------------------------------------- hol adımı (09:48:27)

def test_holun_adimi_yok(d, onceki):
    """Holün duvarları önceki odalarla kurulur; holde takılacak pano, H ya da direk yok. Adımı kalktı: rehber 20 → 19 adım. Hol veride
    adıyla, alanıyla ve zeminiyle durur (tavanı ve yazıları için); adım numarası ve dizilim yazısı yok."""
    assert (onceki["N"], d["N"]) == (20, 19) and len(d["adimlar"]) == 20
    assert [r["ad"] for r in d["rooms"]] == ["Yatak odası 1", "Banyo", "Yatak odası 2", "Yaşama alanı", "Hol"]
    hol = d["rooms"][-1]
    assert "step" not in hol and "metin" not in hol and hol["m2"] > 0 and hol["rects"]
    assert [a["oda"] for a in d["adimlar"] if "oda" in a] == [r["id"] for r in d["rooms"][:4]]
    assert onceki["rooms"][-1]["step"] == 6 and onceki["rooms"][-1]["metin"].startswith("Bu odanın duvarları önceki odalarla kuruldu")
    # holden sonraki adımların anahtarı bir küçüldü; başlıkları ve sırası aynı
    assert {k: v - 1 for k, v in onceki["S"].items() if v > 6} == {k: v for k, v in d["S"].items() if v > 5}
    assert [a.get("t") for a in d["adimlar"][6:]] == [a.get("t") for a in onceki["adimlar"][7:]]
    # hiçbir parça adımsız kalmadı: pano, direk ve ek parçaların adımı 1–19
    for anahtar in ("panels", "posts", "ek"):
        assert all(isinstance(e.get("step", e.get("adim")), int) and 1 <= e.get("step", e.get("adim")) <= 19 for e in d[anahtar]), anahtar
    js = SAHNE.read_text(encoding="utf-8")
    assert "const ODALAR = D.rooms.filter(r => r.step !== undefined);" in js
    assert "`Adım ${cur} / ${N} · Oda ${roomIdx} / ${ODALAR.length}`" in js


@pytest.mark.parametrize("rehber, hata", [
    ({"adimsiz_oda": ["HOL"]}, "yalnız `rehber.oda_sirasi` ile birlikte yazılır"),
    ({"oda_sirasi": ODALAR[:-1], "adimsiz_oda": "HOL"}, "oda adlarının listesi olmalı"),
    ({"oda_sirasi": ODALAR[:-1], "adimsiz_oda": []}, "oda adlarının listesi olmalı"),
    ({"oda_sirasi": ODALAR, "adimsiz_oda": ["HOL"]}, "`rehber.oda_sirasi` ve `rehber.adimsiz_oda` evin odalarını birer kez yazmalı"),
    ({"oda_sirasi": ODALAR[:-2], "adimsiz_oda": ["HOL"]}, "evin odalarını birer kez yazmalı"),
    ({"oda_sirasi": [], "adimsiz_oda": ODALAR}, "evin odalarını birer kez yazmalı"),
    ({"makas": "birden"}, "`rehber.makas` 'birden'; bilinen değer: sirayla"),
    ({"mahal_sacagi": "kutu"}, "`rehber.mahal_sacagi` 'kutu'; bilinen değer: standart"),
])
def test_secimler_denetlenir(rehber, hata):
    """Yanlış yazılan seçim sessizce düşmez (K21): rehber kurulmaz."""
    from araclar.paket.rehber import veri
    with pytest.raises(veri.Desteklenmiyor, match=hata):
        veri.rehber_anahtarlari({"rehber": rehber}, sorted(ODALAR), True)
    assert veri.rehber_anahtarlari({"rehber": REHBER}, sorted(ODALAR), True) == REHBER


def test_kendi_isi_olan_oda_adimsiz_yazilamaz(kurulum):
    """Banyonun yalnız kendine değen panosu var (dış duvarı): adımsız yazılırsa o pano hiçbir adımda gelmez; rehber kurulmaz."""
    from araclar.paket.rehber import veri
    with pytest.raises(veri.Desteklenmiyor, match="`rehber.adimsiz_oda`: BANYO odasına düşen pano, H ya da direk var"):
        kurulum["kur"]({**REHBER, "oda_sirasi": ["YATAK ODASI 1", "YATAK ODASI 2", "YAŞAMA ALANI"], "adimsiz_oda": ["BANYO", "HOL"]})


# ---------------------------------------------------------------- makaslar sırayla (09:49:27)

def test_makaslar_sirayla(d, onceki):
    """Öteki rehberlerde makas adımın sıralı oynatmasında tek tek düşer. Bu evin makasları üretim çizimlerinden gelen ek parçalardır;
    28 Kasım'da adımın başında birlikte görünüyordu. Şimdi 17 makas sırayla: ana çatı soldan sağa, cumba, verandanın kısa makasları ve
    çapraz makas, en sonda kubbenin 3 makası. Sıra ve parçalar aynı; yalnız oynatma değişti. Verandanın 5 makasının saçak ucu ayrıca
    kesik çizilir (BK-99, D-187; Lokman, 30 Kasım 2026 20:30:49 UTC): o fark `test_veranda_makaslari_sacak_hizasinda_kesik`'tedir."""
    yeni = sorted((e for e in d["ek"] if e["adim"] == d["S"]["makas"]), key=lambda e: e["sira"])
    eski = sorted((e for e in onceki["ek"] if e["adim"] == onceki["S"]["makas"]), key=lambda e: e["sira"])
    ad = lambda e: e.get("uretim") or e["ad"].rsplit(" · ", 1)[1]                    # noqa: E731
    assert [ad(e) for e in yeni] == MAKASLAR == [ad(e) for e in eski]
    assert [e["sira"] for e in yeni] == list(range(17)) and all(e["sirali"] is True for e in yeni)
    assert [e["sira"] for e in eski] == [0, 1, 2, 3, 4, 5, 6, 7, 8, 109, 110, 111, 112, 113, 200, 201, 202] and not any("sirali" in e for e in eski)
    for a, b in zip(yeni, eski):                                                    # parça aynı: çubuklar, ağ, yazı
        if a.get("dayanak"):                                                        # verandanın makası: saçak ucu kesik (ayrı test)
            continue
        assert {k: v for k, v in a.items() if k not in ("adim", "sira", "sirali")} == {k: v for k, v in b.items() if k not in ("adim", "sira")}
    assert [ad(a) for a in yeni if a.get("dayanak")] == MAKASLAR[9:14]
    assert "aralik" not in d["adimlar"][d["S"]["makas"]]                            # aralık öteki rehberlerdeki gibi (şablonun 0,14 sn'si)


# ---------------------------------------------------------------- sekiz adımın bakışı (4 Aralık 2026 21:56:36, 21:56:48 UTC)

def test_sekiz_adimin_bakis_acisi(kurulum):
    """Tavan omegaları adımı Lokman'ın gönderdiği açıdan açılır (veranda köşesinden, yukarıdan: `KOSE`). Gözden geçirmede saçak omegası,
    makas, ters tavan alçıpanı ve çatı izolasyonu adımı aynı açıya; saçak sacı ve alın sacı adımı aynı köşeden daha alçak bakışa; ters mahya
    adımı vadinin üstüne alındı. Öteki adımların bakışı, aralığı ve yazısı aynı. Bakış girdidedir: öteki evlerin açısı değişmez."""
    once = kurulum["kur"]({**GIRDI_REHBER, "adim": REHBER["adim"]})
    g = kurulum["kur"](GIRDI_REHBER)
    S = g["S"]
    assert S == once["S"] and len(g["adimlar"]) == len(once["adimlar"])
    for k, kam in KAMERA_109.items():
        assert g["adimlar"][S[k]]["kamera"] == kam and once["adimlar"][S[k]]["kamera"] != kam, k
        yon = (math.cos(kam["el"]) * math.sin(kam["az"]), math.cos(kam["el"]) * math.cos(kam["az"]))
        assert kam["t"][0] + yon[0] * kam["d"] > 0 and kam["t"][2] + yon[1] * kam["d"] < 0, k        # binanın sağ arkasından (sağ +x, arka −z)
    assert g["adimlar"][S["tomega"]]["kamera"] == KOSE
    degisen = {S[k] for k in KAMERA_109}
    for i, (a, b) in enumerate(zip(g["adimlar"], once["adimlar"])):
        if i in degisen:
            assert {k: v for k, v in a.items() if k != "kamera"} == {k: v for k, v in b.items() if k != "kamera"}, i
        else:
            assert a == b, i


# ---------------------------------------------------------------- bakış açısı ve tek tek gelen profiller (09:50:42, 09:54:12, 10:01:51–10:08:48)

def test_uc_adimin_bakis_acisi(d, onceki):
    """Veranda, baş makas betopanı ve dere adımı Lokman'ın gönderdiği açıdan açılır (bina sağ arkadan). Öteki adımların bakışı aynı.
    Veranda adımında parçaların arası 0,8 sn: kolon ve iki kiriş tek tek gelir. Parça sayısı değişmedi (1 kolon, 2 kiriş)."""
    S = d["S"]
    for k, kam in KAMERA.items():
        assert d["adimlar"][S[k]]["kamera"] == kam, k
        assert onceki["adimlar"][onceki["S"][k]]["kamera"] != kam, k
    assert onceki["adimlar"][onceki["S"]["kalkan"]]["kamera"] == {"t": [0, 3.0, 417.875], "az": -0.9, "el": 0.3, "d": 16, "plan": True}   # arkadan
    assert {i: a["aralik"] for i, a in enumerate(d["adimlar"]) if "aralik" in a} == {S["veranda"]: 0.8}
    degisen = {S[k] for k in KAMERA}
    kalan = lambda v, atla: [a.get("kamera") for i, a in enumerate(v["adimlar"]) if i not in atla]      # noqa: E731
    assert kalan(d, degisen) == kalan(onceki, {onceki["S"][k] for k in KAMERA} | {6})                   # 6: holün (kalkan) adımı
    assert d["verandalar"] == onceki["verandalar"]
    js = SAHNE.read_text(encoding="utf-8")
    assert "const ar = D.adimlar[s] && D.adimlar[s].aralik;" in js and "if (ar) return { stagger: ar, dur: 0.6, total: maxO * ar + 0.6 };" in js


@pytest.mark.parametrize("adim, hata", [
    ([], "`rehber.adim` boş ya da sözlük değil"),
    ({}, "`rehber.adim` boş ya da sözlük değil"),
    ({"hol": {"aralik": 0.5}}, "`rehber.adim` altında bilinmeyen adım: hol"),
    ({"veranda": {}}, "`rehber.adim.veranda` yalnız `kamera` ve `aralik` yazar"),
    ({"veranda": {"hiz": 2}}, "`rehber.adim.veranda` yalnız `kamera` ve `aralik` yazar"),
    ({"veranda": {"kamera": {"t": [0, 1, 2], "az": 2.0, "el": 0.5}}}, r"`rehber.adim.veranda.kamera` `t` \[x, yükseklik, z\], `az`, `el`, `d` yazar"),
    ({"veranda": {"kamera": {"t": [0, 1], "az": 2.0, "el": 0.5, "d": 10}}}, "`rehber.adim.veranda.kamera`"),
    ({"veranda": {"kamera": {"t": [0, 1, "2"], "az": 2.0, "el": 0.5, "d": 10}}}, "`rehber.adim.veranda.kamera`"),
    ({"veranda": {"kamera": {"t": [0, 1, 2], "az": 2.0, "el": 0.5, "d": 0}}}, "`rehber.adim.veranda.kamera`"),
    ({"veranda": {"kamera": {"t": [0, 1, 2], "az": True, "el": 0.5, "d": 10}}}, "`rehber.adim.veranda.kamera`"),
    ({"veranda": {"aralik": 0}}, r"`rehber.adim.veranda.aralik` 0.1–2.0 sn olmalı; yazılan: 0"),
    ({"veranda": {"aralik": 5}}, r"`rehber.adim.veranda.aralik` 0.1–2.0 sn olmalı; yazılan: 5"),
    ({"veranda": {"aralik": "yavaş"}}, "`rehber.adim.veranda.aralik`"),
])
def test_adim_secimleri_denetlenir(adim, hata):
    from araclar.paket.rehber import veri
    S = {"alt": 1, "veranda": 6, "kalkan": 9, "dere": 16}
    with pytest.raises(veri.Desteklenmiyor, match=hata):
        veri.rehber_adimlari({"adim": adim}, S)
    assert veri.rehber_adimlari({}, S) == {}
    assert veri.rehber_adimlari({"adim": REHBER["adim"]}, S) == {6: REHBER["adim"]["veranda"], 9: REHBER["adim"]["kalkan"], 16: REHBER["adim"]["dere"]}


# ---------------------------------------------------------------- verandanın saçağı (09:53:09, 09:56:21, 09:57:51; "doğru" 10:45:22)

def test_verandanin_sacaginda_sacak_saci(d, onceki):
    """Verandanın çatısı köşe kırmasıdır; saçağı binanın sağında, sağ cumbanın kalkanından (y 421,5) sağ arka köşeye kadar. Saçak sacı
    ana çatının sacıyla aynı parça, aynı yerde: aynı şablon, aynı ölçü; alın Motor'un saçak çizgisinin 0,2 cm dışında, tırnak saçak
    omegasının dudağında (Lokman, 30 Kasım 2026 20:20:13 UTC, kesit eskizine: "bu doğru"). Verandanın makasları son ana makasa dayandığı
    için çatı yüzü 1,24 cm dışarıdadır (`kay`): sac yerinden oynamaz, yalnız kıvrımının kotu o yüzden alınır. Sağ arka köşede arka
    saçağın sacıyla gönyeli birleşir: arka sacın alnı ve kıvrımı yerindedir, saçak altı ve tırnağı köşeye gelir (eskiden duvar
    köşesinde, 764,1'de biterdi). İki sacın bütün kesiti (tırnak, saçak altı, alın, kıvrım) köşede 45° kesilir (Lokman, 30 Kasım 2026
    07:03 UTC). Ön saçak aynen. 4 Aralık 2026'dan beri kesitte kıvrımın ucundaki ezme de vardır (kural tablosu `sacak_saci`; sac
    malzeme dosyası); o da köşede 45° kesilir: şablonun satırı üç gövdeyi (alın, kıvrım, ezme) birlikte keser."""
    on, arka, ver = d["sacak"]
    assert [e["ad"] for e in onceki["sacak"]] == [on["ad"], arka["ad"]] and on == onceki["sacak"][0]
    duvar_sag, duvar_arka = d["dis"]                                             # 763 × 835,75: sağ ve arka dış yüz
    kose_x, kose_y = duvar_sag + 30 + 0.2, duvar_arka + 30 + 0.2                 # iki alnın dış yüzü: ana çatıdaki yerinde
    assert ver == {"ad": "veranda çatısı saçağı", "o": "v", "face": duvar_sag, "out": 1, "a0": 421.5, "a1": kose_y, "f0": 421.5, "f1": kose_y,
                   "t0": 421.5, "t1": kose_y, "R": "V1", "kay": 1.24, "gonye": ["a1"]}
    assert arka == {**onceki["sacak"][1], "t1": kose_x, "gonye": ["a1"]}         # alın ve kıvrım uzamaz; saçak altı ve tırnak köşeye gelir
    assert (onceki["sacak"][1]["a1"], onceki["sacak"][1]["t1"]) == (kose_x, duvar_sag + 1.1)
    assert "gonye" not in on and "kay" not in on and "kay" not in arka and not any("pay" in e for e in d["sacak"])
    p = d["adimlar"][d["S"]["sacak"]]["p"]
    assert "Saçaklar: ana çatı ve sağ cumba ön, ana çatı arka, veranda çatısı. " in p
    js = SAHNE.read_text(encoding="utf-8")
    assert "const KAY = e.kay || 0, ht = TB + HEEL + (KAY - 0.2) * e.R.tan + (D212 && OSBK ? AH + OSBK + SAC : AH - SAC / 2) / e.R.cos," in js   # yalnız kıvrımın kotu; BK-117 (D-212): OSB varsa OSB'nin üstünde
    assert "const AL = 30.2, zMax" in js and "PAY" not in js                     # sac kaymaz: tırnak ve alın ana çatıdaki yerinde
    assert "const sa = lb(SACAK_TIRNAK_X, AL, hs - SAC, hs, u0, u1, m);" in js
    assert "GZ.forEach(([zc, yon]) => { gonyele(sa, zc, yon, AL / 100); gonyele(tr, zc, yon, AL / 100); });" in js
    assert "GZ.forEach(([zc, yon]) => { [al, fl, ez].forEach(o => gonyele(o, zc, yon, AL / 100)); });" in js   # alın, kıvrım ve ezme


def test_verandanin_deresi_standart_ve_surekli(d, onceki):
    """28 Kasım'da verandanın deresi kart modelinin kutusuydu (iki ucunda kısa kutu iniş): 3 ek parça. Şimdi standart dere, kendi
    hattıyla: saçak sacının alnına asılır, arka dereyle sağ arka köşede gönyeli birleşir (dere köşeyi döner), ön ucunda kapak. Arka
    hattın sağ ucundaki iniş köşeye, veranda kolonuna alındı. Rehberde 4 iniş (28 Kasım'da 4 + 2 kutu)."""
    S, eS = d["S"], onceki["S"]
    assert [(e["ad"], e["kod"]) for e in onceki["ek"] if e["adim"] == eS["dere"]] == [("Metal dere", "DR-01")] + [("Metal dere inişi", "DR-02")] * 2
    assert not [e for e in d["ek"] if e["adim"] == S["dere"]]
    kalan = lambda v: Counter((e["ad"], e["adim"] - (v["N"] - 19 if e["adim"] > 5 else 0)) for e in v["ek"] if e["adim"] != v["S"]["dere"])   # noqa: E731
    assert kalan(d) == kalan(onceki)                                             # başka ek parça girmedi, çıkmadı
    on, arka, ver = d["dere"]["hatlar"]
    duvar_sag, duvar_arka = d["dis"]
    kose_x, kose_y = duvar_sag + 30 + 0.2, duvar_arka + 30 + 0.2                 # dere alna asılır; alın ana çatıdaki yerinde
    assert ver == {"ad": "veranda çatısı", "yon": "y", "a0": 421.5, "a1": kose_y, "kenar": kose_x, "out": 1, "gonye": ["a1"], "pafta": 444.45}
    eski_on, eski_arka = onceki["dere"]["hatlar"]
    assert on == eski_on and "gonye" not in on
    assert arka == {**eski_arka, "gonye": ["a1"]} and (eski_arka["a1"], eski_arka["kenar"], eski_arka["pafta"]) == (kose_x, kose_y, 823.4)
    # iki dere köşede aynı noktada buluşur: her birinin köşedeki ucu ötekinin asıldığı alnın dış yüzünde
    assert (arka["a1"], arka["kenar"]) == (ver["kenar"], ver["a1"])
    ins, eski = d["dere"]["inisler"], onceki["dere"]["inisler"]
    assert len(ins) == len(eski) == 4 and ins[:3] == eski[:3]
    # köşeye yakın iniş köşe direğinde (Lokman, 2.12.2026 17:29:22): 28 Kasım seçimleriyle de duvar ucundan 3 cm (17 cm idi)
    assert eski[3] == {"hat": "ana çatı arka", "s": 760, "yuz": 835.75, "duvar": "evin köşesi (ana çatı arka saçağının altındaki duvarın ucu)",
                       "dis": 0, "kose": True, "boru": 760, "agiz": 760, "direk": True}
    assert ins[3] == {"hat": "ana çatı arka", "s": kose_x, "yuz": 835.75, "duvar": "veranda kolonu (köşede)", "sw": 758}   # kolon 753–763
    assert [k["rect"] for v in d["verandalar"] for k in v["kolon"]] == [[753, 825.75, 763, 835.75]]
    p = d["adimlar"][S["dere"]]["p"]
    assert p.startswith("Her saçağa metal dere asılır: sırtı saçak sacının alnına. 4 iniş: ")
    assert p.endswith(" Veranda çatısı deresi ana çatının deresiyle köşede birleşir; dere kesintisiz döner. Köşedeki iniş köşe kolonundan iner.")
    assert "kesintisiz" not in onceki["adimlar"][eS["dere"]]["p"]
    js = SAHNE.read_text(encoding="utf-8")
    assert "GZ.forEach(zc => gonyele(k, zc, Math.abs(zc - z1 / 100) < 1e-6 ? 1 : -1, 0));" in js
    assert "[z0 / 100, z1 / 100 - 0.001].filter(zz => !GZ.some(zc => Math.abs(zz - zc) < 0.002)).forEach(zz =>" in js


def test_mahal_sacagi_baska_evde_kurulmaz(kurulum, monkeypatch):
    """Seçim yalnız çatısı üretim makaslarıyla kurulan köşe kırmalı evde yazılır. Köşede kolon yoksa köşe inişi kolona alınamaz."""
    from araclar.paket.rehber import ek as EKM
    from araclar.paket.rehber import girinti, veri
    with monkeypatch.context() as mp:                                            # üretim çizimi eşlemesi olmayan ev
        mp.setattr(EKM, "uretim_esleme", lambda ie: None)
        with pytest.raises(veri.Desteklenmiyor):
            kurulum["kur"]()
    asil = girinti._mahal_sacaklari
    with monkeypatch.context() as mp:                                            # köşede kolon yok
        mp.setattr(girinti, "_mahal_sacaklari", lambda T, HZ, *a, **k: asil(T, {**HZ, "baglantilar": []}, *a, **k))
        with pytest.raises(veri.Desteklenmiyor, match="saçakların buluştuğu köşede kolon yok; köşedeki iniş kolona alınamıyor"):
            kurulum["kur"]()
    with monkeypatch.context() as mp:                                            # saçak hiçbir ana saçak hattıyla köşede buluşmuyor
        mp.setattr(girinti, "_mahal_sacaklari", lambda T, HZ, hatlar, *a, **k: asil(T, HZ, [], *a, **k))
        with pytest.raises(veri.Desteklenmiyor, match="hiçbir saçak hattıyla köşede buluşmuyor; deresine iniş verilemiyor"):
            kurulum["kur"]()


def test_koseye_uzama_ayri_sac_parcasi_dogurmaz(kurulum, monkeypatch):
    """Saçak sacı 250 cm'lik parçalarla çizilir. Bu evde arka hattın alnı köşede zaten yerindedir: hat uzamaz (823,4 cm, 4 parça).
    Komşu hattın alnı köşeye kısa gelseydi (başka evde saçak çizgisi 1 cm'ye kadar ayrı olabilir) ve hat sac boyunun tam katı olsaydı
    uzama santimlik ayrı bir parça doğururdu: rehber o parçayı çizmez, açık hatayla durur (inceleme bulgusu 7). Köşedeki parça 45°
    kesime yetmeyecek kadar kısaysa (saçak 30 + 5 cm'den kısa) rehber yine açık hatayla durur."""
    from araclar.paket.rehber import girinti, veri
    arka = kurulum["kur"]()["sacak"][1]
    assert girinti.SAC_BOYU == 250 and math.ceil((arka["a1"] - arka["a0"]) / 250) == math.ceil(823.4 / 250) == 4
    assert girinti._sac_parcalari(arka) == [250, 250, 250, pytest.approx(73.4)]
    asil = girinti._mahal_sacaklari

    def kisa(T, HZ, hatlar, sacak, *a, **k):                                     # arka hattın alnı köşeye 0,5 cm kısa gelsin
        e = next(e for e in sacak if e["ad"] == "ana çatı arka saçağı")
        e["a1"] = e["f1"] = round(e["a1"] - 0.5, 2)
        return asil(T, HZ, hatlar, sacak, *a, **k)
    with monkeypatch.context() as mp:                                            # kısa hat sac boyunun tam 4 katı
        mp.setattr(girinti, "_mahal_sacaklari", kisa)
        mp.setattr(girinti, "SAC_BOYU", 822.9 / 4)
        with pytest.raises(veri.Desteklenmiyor, match=r"ana çatı arka hattının saçak sacı köşeye 0\.5 cm uzayınca ayrı bir sac parçası doğuyor"):
            kurulum["kur"]()
    with monkeypatch.context() as mp:                                            # köşedeki parça 20 cm: 45° kesim saçak altını ters çevirirdi
        mp.setattr(girinti, "SAC_BOYU", (823.4 - 20) / 3)
        with pytest.raises(veri.Desteklenmiyor, match=r"ana çatı arka saçağı köşedeki sac parçası 20(\.0)? cm; 45° kesim için en az 35(\.0)? cm gerekir"):
            kurulum["kur"]()


def test_kose_inisi_yalniz_kosedeki_inisin_yerine(kurulum, monkeypatch):
    """Köşe kolonuna alınan iniş, arka hattın köşe ucundaki iniştir (köşe direğinin hizasında, duvar ucundan 3 cm; Lokman, 2.12.2026
    17:29:22). O uçta iniş yoksa hattın başka inişi silinmez: kolon inişi eklenir, ötekiler yerinde kalır."""
    from araclar.paket.rehber import girinti
    asil = girinti._mahal_sacaklari

    def kosesiz(T, HZ, hatlar, sacak, dere_hat, inisler, *a, **k):
        n = len(inisler)
        inisler[:] = [i for i in inisler if not (i["hat"] == "ana çatı arka" and i["s"] == 760)]     # kart modeli köşeye iniş vermemiş olsun
        assert len(inisler) == n - 1                                                                 # vaka gerçekten o inişi çıkardı
        return asil(T, HZ, hatlar, sacak, dere_hat, inisler, *a, **k)
    monkeypatch.setattr(girinti, "_mahal_sacaklari", kosesiz)
    ins = kurulum["kur"]()["dere"]["inisler"]
    assert [(i["hat"], i["s"]) for i in ins] == [("ana çatı ve sağ cumba ön", 3), ("ana çatı ve sağ cumba ön", 760), ("ana çatı arka", 3),
                                                 ("ana çatı arka", 793.2)]


# ---------------------------------------------------------------- saçak hizası esas (30 Kasım 20:20:13, 20:30:49)

def test_veranda_yuzu_kayik_sacak_kenari_yerinde(d, onceki):
    """Verandanın makasları son ana makasa dayanır; çatı yüzü ve aşıkları makaslarla birlikte 1,24 cm saçağa kayıktır (aşık makasın üst
    başlığına oturur). Saçak hizası esas olunca yüzün saçak kenarı Motor'un saçak çizgisinden 1,3 cm dışarıda biter (ana çatıdaki
    taşma) ve saçaktaki aşık sırası o çizgiye göre yerinde durur: kayık çizgiden `hiza` (1,24 / cos) kadar yukarıda. Yüzün düzlemi,
    mahya kenarı, öteki sıralar ve aşık boyları aynen. Öteki yüzler, kaplama, yalıtım, kalkan ve ana makaslar aynen."""
    y, e = d["yuz"]["M1"], onceki["yuz"]["M1"]
    sacak_x = d["dis"][0] + 30                                                   # Motor'un saçak çizgisi: 793
    assert sorted({p[0] for p in e["poly"]}) == [638.6, sacak_x + 1.24 + 1.3] and "hiza" not in e
    assert sorted({p[0] for p in y["poly"]}) == [638.6, sacak_x + 1.3] and y["hiza"] == 1.26
    assert y["E"] == e["E"] == [sacak_x + 1.24, 0]                               # düzlem kayık kalır
    assert {k: v for k, v in y.items() if k not in ("poly", "hiza")} == {k: v for k, v in e.items() if k != "poly"}
    a, ea = d["asik"]["yuzler"], onceki["asik"]["yuzler"]
    assert ea["M1"]["sira"][0] == 4.44 and a["M1"] == {**ea["M1"], "sira": [round(4.44 + 1.26, 2)] + ea["M1"]["sira"][1:]}
    assert {k: v for k, v in d["yuz"].items() if k != "M1"} == {k: v for k, v in onceki["yuz"].items() if k != "M1"}
    assert {k: v for k, v in a.items() if k != "M1"} == {k: v for k, v in ea.items() if k != "M1"}
    for k in ("kaplama", "izo", "kalkan", "makas", "omega", "R"):
        assert d[k] == onceki[k], k


def test_veranda_makaslari_sacak_hizasinda_kesik(d, onceki):
    """Lokman, 30 Kasım 2026 20:30:49 UTC, köşede dışarıda kalan çapraz makas ucuna: "montajcı burayı açıyla düzelterek aşık hizasına
    alır yani bu şekilde olmaz yada, sığmazsa kubbe makaslarındaki gibi spirel ile keser". Verandanın 4 kısa makası ve çapraz makası
    rehberde saçak hizasında kesik çizilir: hiçbir köşesi Motor'un saçak çizgilerini (sağda x 793, arkada y 865,75) geçmez. Kesilen
    3 çubuğun kalan parçası ağ olarak gelir; öteki 8 çubuk aynen. Üretim dosyasından gelen ölçü ve sayı değişmez. Kartına "Saha
    kesimi" satırı, makas adımının başına uyarı cümlesi girer (kubbe makasının uyarısından sonra; D-70 madde 13)."""
    sacak_x, sacak_y = d["dis"][0] + 30, d["dis"][1] + 30
    yeni, eski = ([e for e in v["ek"] if e.get("dayanak")] for v in (d, onceki))
    ad = lambda e: dict(e["satir"])["Bu parça"].split(" · ")[0]                                           # noqa: E731
    assert [ad(e) for e in yeni] == [ad(e) for e in eski] == ["MK12", "MK11", "MK10", "MK08", "MK09"]
    pay = []
    for e, o in zip(yeni, eski):
        assert len(o["cubuk"]) == 11 and "mesh" not in o
        assert len(e["cubuk"]) == 8 and all(c in o["cubuk"] for c in e["cubuk"])
        v = e["mesh"]["v"]
        assert max(v[0::3]) == pytest.approx(sacak_x, abs=1e-6) and max(v[1::3]) <= sacak_y + 1e-6
        assert max(max(c[0], c[3]) for c in o["cubuk"]) > sacak_x                # eskiden uç saçak çizgisini geçerdi (eksenden ölçülür)
        assert dict(e["satir"])["Bu parça"] == dict(o["satir"])["Bu parça"] and "sacak_kesimi" not in e
        assert {k: x for k, x in e.items() if k not in ("cubuk", "mesh", "satir", "sirali", "adim", "sira")} == \
               {k: x for k, x in o.items() if k not in ("cubuk", "satir", "adim", "sira")}
        kesim = dict(e["satir"])["Saha kesimi"]
        assert [s[0] for s in e["satir"]][2:4] == ["Dayanak", "Saha kesimi"] and "Saha kesimi" not in dict(o["satir"])
        assert kesim.endswith(" cm geçer. Montajcı ucu açıyla düzeltir, aşık hizasına alır; sığmazsa kubbe makasındaki gibi spiralle keser. "
                              "Üretim dosyası değişmez.")
        pay.append(kesim.split(". ")[0])
    assert max(yeni[4]["mesh"]["v"][1::3]) == pytest.approx(sacak_y, abs=1e-6)    # çapraz makas arka saçak çizgisinde de kesilir
    assert pay == ["makasın ucu saçak hizasını en çok 1,2 cm geçer"] * 4 + ["makasın ucu saçak hizasını en çok 4,2 cm geçer"]
    kubbe = "DİKKAT: Kubbe makasının saçak hizasını geçen ucunu spiralle açılı kesin. "
    p, ep = d["adimlar"][d["S"]["makas"]]["p"], onceki["adimlar"][onceki["S"]["makas"]]["p"]
    assert ep.startswith(kubbe) and p == kubbe + "Veranda makasının saçak hizasını geçen ucunu da açıyla düzeltin; sığmazsa kesin. " + ep[len(kubbe):]


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber denetimi: {iz.hazir()}")
def test_verandada_tirnak_dudagin_icinde(d, onceki, tmp_path):
    """Lokman, 30 Kasım 2026 20:20:13 UTC, kesit eskizinde tırnağın dudağın içinde olduğu yere: "bu doğru". Verandanın saçağında
    saçak omegasının dudağının içinden kirişe doğru bakılır (tırnağın dış yüzü ile dudağın iç yüzünün ortasından, saçak boyunca):
    önce saçak sacının tırnağı görünür, omeganın kanadı değil. Ana çatıdaki kilit testinin (D-171,
    `test_rehber_sacak_tirnagi.py`) verandadaki eşi. Eski yolda verandada saçak sacı yoktur: aynı bakış omegayı görür.
    4 Aralık 2026'ya kadar pencere sabitti (kirişin 1 cm dışı, saçak altının 0,3–1,3 cm altı): 3 cm'lik, 28° açık dudağın içindeydi.
    Dudak şimdi 2 cm ve 13°'dir (kural tablosu `omega_uclari`; sac malzeme dosyası): 1 cm dışarısı dudağın dışında kalır. Pencere
    ana çatıdaki testin hesabından alınır (`_kesit`, kural tablosundan); kural aynıdır. Gerekçe `docs/is_emirleri/BK-109.md`'de."""
    from araclar.paket.rehber import sayfa
    from test_rehber_sacak_tirnagi import _kesit
    js, (W, D), H, K = SAHNE.parent / "bakis.js", d["dis"], d["h"], _kesit()
    alt, ust = K["tirnak_alt"] - 0.05, K["ezme_alt"] + 0.05      # tırnağın alt ucunun 0,5 mm üstünden dudağın ezmesinin 0,5 mm altına
    u = (K["tirnak_dis"] + K["dudak_ic"](alt)) / 2
    assert ust < alt and K["tirnak_dis"] + 0.03 <= u <= K["dudak_ic"](alt) - 0.03, (K["tirnak_dis"], K["dudak_ic"](alt))
    istek = {"bas": [(W + u) / 100 - W / 200, (H - alt) / 100, D / 200 - 440 / 100], "u": [0, 0, -(820 - 440) / 100], "v": [0, (alt - ust) / 100, 0],
             "nu": 40, "nv": 5, "yon": [-1, 0, 0], "dahil": r"^(100’lük saçak omegası · |Saçak sacı · )"}
    (tmp_path / "istek.json").write_text(json.dumps(istek, ensure_ascii=False), encoding="utf-8")
    ilk = {}
    for ad, v in (("yeni", d), ("eski", onceki)):
        html = sayfa.yaz(v, tmp_path / f"{ad}.html").resolve()
        r = subprocess.run(["node", str(js), str(html), str(tmp_path / "istek.json"), str(tmp_path / f"{ad}.json")],
                           capture_output=True, text=True, timeout=900)
        assert r.returncode == 0, r.stderr[-2000:]
        s = json.loads((tmp_path / f"{ad}.json").read_text(encoding="utf-8"))
        assert s["hatalar"] == [] and s["isin"] == 200, s["hatalar"]
        ilk[ad] = Counter()
        for k, n in s["ilk"].items():
            ilk[ad][k.split(" · ")[0] + (" · veranda" if " · veranda çatısı saçağı" in k else "")] += n
    assert ilk["yeni"] == {"Saçak sacı · veranda": 200}, f"dudağın içinde önce tırnak görünmeli: {ilk['yeni']}"
    assert ilk["eski"] == {"100’lük saçak omegası · veranda": 200}, ilk["eski"]


# ---------------------------------------------------------------- eski yol

def test_secimsiz_girdi_eski_yoldan(onceki):
    """Bugünkü dört seçim yazılmazsa rehber 28 Kasım'daki gibi kurulur: 20 adım (hol altıncı), makaslar sırasız, verandada saçak sacı ve
    standart dere yok (kart modelinin deresi), adımların kendi aralığı yok."""
    assert onceki["N"] == 20 and [r.get("step") for r in onceki["rooms"]] == [2, 3, 4, 5, 6]
    assert not any("sirali" in e for e in onceki["ek"] if e["adim"] == onceki["S"]["makas"])
    assert len(onceki["sacak"]) == 2 and len(onceki["dere"]["hatlar"]) == 2
    assert not any("gonye" in e or "pay" in e or "kay" in e for e in onceki["sacak"] + onceki["dere"]["hatlar"])
    assert not any("hiza" in y for y in onceki["yuz"].values())
    assert not any("mesh" in e or "Saha kesimi" in dict(e["satir"]) for e in onceki["ek"] if e.get("dayanak"))
    assert not any("aralik" in a for a in onceki["adimlar"]) and not any("sw" in i for i in onceki["dere"]["inisler"])


# ---------------------------------------------------------------- sahne

@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber denetimi: {iz.hazir()}")
def test_sahnede_duzeltmeler(d, tmp_path):
    """Sayfanın izi: hatasız, 19 adım, 459 parça (BK-109'a kadar 454; başlıktaki döküm). Oda sayacı 4 oda sayar. Üç adımın kamerası
    seçilen açıda (iz en-boy 1,6 ile bakar: uzaklık `d`). Veranda adımında kolon, sağ yan kiriş, arka kiriş sırayla. Makas adımında
    17 makas sırayla; verandanın 5 makasının kartında "Saha kesimi" satırı. Verandanın aşıklarının kartı sıra yerini saçak çizgisinden
    yazar: saçaktaki sıra 4,89 cm (kart modelindeki 4,44 cm; aşığın tabanı 87 mm'den 96 mm'ye çıkınca uç sıralar 0,45 cm içeride);
    üst sıralar makaslarla birlikte kayıktır, çizgiye 1,26 cm daha yakındır (38,58 → 37,32 cm). Saçak sacı adımında
    verandanın 2 sacı (250 + 194,45 cm) ana çatının orta parçalarıyla aynı ağda; kartına ayrı satır girmez. Dere adımında 3 hat ve
    4 iniş: köşede buluşan iki hattın birer kapağı var, ön hattın iki."""
    from araclar.paket.rehber import sayfa
    z = iz.al(sayfa.yaz(d, tmp_path / "rehber.html"), tmp_path / "iz.json")
    S = d["S"]
    assert z["hatalar"] == [] and (z["N"], z["parca"], len(z["adimlar"])) == (19, 501, 20)   # BK-118 (D-213): 455 → 501 (+2 kiriş, −2 tavan omegası, OSB 4 → 42, nem bariyeri 4 → 12; dökümü docs/is_emirleri/BK-118.md); BK-117 (D-212): 459 → 455 (dökümü docs/is_emirleri/BK-117.md)
    assert [a["eyebrow"] for a in z["adimlar"][2:7]] == [f"Adım {i} / 19 · Oda {i - 1} / 4" for i in (2, 3, 4, 5)] + ["Adım 6 / 19"]
    assert "Hol" not in z["liste"] and not [a for a in z["adimlar"] if a["t"].startswith("Hol")]
    for k, kam in KAMERA.items():
        pos, hedef = z["adimlar"][S[k]]["kamera"]
        yon = (math.cos(kam["el"]) * math.sin(kam["az"]), math.sin(kam["el"]), math.cos(kam["el"]) * math.cos(kam["az"]))
        assert hedef == pytest.approx(kam["t"], abs=1e-4), k
        assert pos == pytest.approx([t + u * kam["d"] for t, u in zip(kam["t"], yon)], abs=1e-3), k
        assert pos[0] > 0 and pos[2] < 0                                         # binanın sağ arkasından (sağ +x, arka −z)
    sirali = lambda s: sorted((p for p in z["parts"] if p["s"] == s), key=lambda p: p["o"])              # noqa: E731
    bu = lambda p: dict(p["satir"]).get("Bu parça", "")                                                 # noqa: E731
    ver = sirali(S["veranda"])
    assert [p["o"] for p in ver] == [0, 1, 2, 3, 4]     # BK-118 (D-213; Lokman, 6 Aralık 2026 18:45:19 UTC): iç kirişler veranda kirişlerinin ardından
    assert [bu(p).split(" · ")[1] for p in ver] == ["arka sağ köşe kolonu", "sağ yan kiriş", "arka kiriş", "tavan kirişi", "duvarsız sınırın kirişi"]
    mk = sirali(S["makas"])
    assert [p["o"] for p in mk] == list(range(17)) and [bu(p).split(" · ")[0] for p in mk] == MAKASLAR
    kesim = [dict(p["satir"]).get("Saha kesimi", "").split(". ")[0] for p in mk]
    assert kesim[:9] == [""] * 9 and all(k.startswith("saçak hizasını geçen uç sahada spiralle açılı kesilir") for k in kesim[14:])
    assert kesim[9:14] == ["makasın ucu saçak hizasını en çok 1,2 cm geçer"] * 4 + ["makasın ucu saçak hizasını en çok 4,2 cm geçer"]
    asik = [p for p in z["parts"] if p["ad"] == "Aşık (omega)" and bu(p).startswith("veranda çatısı yüzü, ")]
    assert len(asik) == 8 and sorted({(bu(p).split(", ")[1].split(" · ")[0], dict(p["satir"])["Sıra yeri"]) for p in asik}) == \
        [(f"{r}. sıra", f"saçaktan eğim boyunca {s} cm") for r, s in enumerate(("4,89", "37,32", "97,32", "152,43"), 1)]   # her sıra 2 parça
    sac = [p for p in sirali(S["sacak"]) if p["ad"] == "Saçak sacı"]
    assert [bu(p) for p in sac[-2:]] == ["veranda çatısı saçağı · L 250 cm", "veranda çatısı saçağı · L 194,45 cm"] and len(sac) == 10
    assert not any("Bu çatıda" in dict(p["satir"]) for p in sac)                 # sac ana çatıdaki yerinde: kartına ayrı satır girmez
    assert {p["n"] for p in sac[-2:]} == {sac[1]["n"]}                           # ana çatının orta parçasıyla aynı ağ: saçak altı, tırnak, alın, kıvrım
    dere = [p for p in sirali(S["dere"]) if p["ad"] == "Metal dere"]
    assert [bu(p) for p in dere] == ["ana çatı ve sağ cumba ön hat · 823,4 cm (paftada 823,4) · iki ucunda kapak",
                                     "ana çatı arka hat · 823,4 cm (paftada 823,4) · bir ucu köşede gönyeli (dere köşeyi döner), öteki ucunda kapak",
                                     "veranda çatısı hat · 444,45 cm (paftada 444,45) · bir ucu köşede gönyeli (dere köşeyi döner), öteki ucunda kapak"]
    assert dere[1]["n"] == dere[2]["n"] and dere[0]["n"] > dere[1]["n"]          # gönyeli uçta kapak yok
    inis = [p for p in sirali(S["dere"]) if p["ad"].startswith("İniş borusu")]
    assert len(inis) == 4 and len(sirali(S["dere"])) == 7
    assert bu(inis[-1]).startswith("ana çatı arka hattı · veranda kolonu (köşede) boyunca")
