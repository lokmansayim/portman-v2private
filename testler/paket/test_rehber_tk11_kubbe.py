"""63 m² tek evin (TK-11) montaj rehberinde oda sırası ve kubbe (BK-89, D-164; BK-95, D-176; 28 Kasım 2026).

Lokman, 28 Kasım 2026 (UTC), 27 Kasım'da onayladığı rehber için:
- 05:16:18 "3. adımdaki salon diziliminde kubbe deki parçalar önce açılı pencere olan parça sonra karşıya gelen 133,78 lik parça sonra
  solundaki açılı parça sonra üstündeki 50 cm lik 251 duvar gelir ve bunların hepsi kaplı gelir yani çıplak çelik bırakılmaz bunlara
  karkaslı pano denir kubbenin yamuk olan panoları tek kanat penceredir"
- 05:16:56 "yani aynı duvarlar gibi gelir montaj paftasını aç kubbede duvar duvardır"
- 05:18:03 "ayrıca sıralama hatalı önce köşedeki küçük bir bölmeden başlarsın bu proje için önce yatak odası 1 koydun sonra banyo sonra
  yatak odası 2 sonra salon gelir"
- 05:18:47 "çelik karkasları aynı duvar mantığındaki gibi 8 mm iç dış fibercement ile kaplıyoruz"
- 05:45:38 "… sonra sırayla sağdaki kubbe panosunu karşıdaki panoyu soldaki panoyu en son üstteki 50 cm lik parça geliyor bu arada unutma
  yükleme listesindeki KUBBE ÜSTÜ H 100*100*500 2 / ÖZEL AÇILI KÖŞE DİREĞİ + KAPAMASI 100*100*2330 aynı H'lar gibi kullanılıyor"
- 05:48:38–05:53:37 saha kesimi: direkler ve kubbe panoları 203 cm, üstteki pano 50 cm; usta üstteki panonun köşelerini açılı keser, pano
  3 cm iner, toplam 250; açılı köşe direği ve açılı panolar kesilmez; alttan alçıpan
- 06:08:55 "burada saçak omegası var kubbe saçaklarını koymak için mecburen saçak omegasıda koyuyoruz gerisini doğru yapmışsın"
- 06:11:13 kart "Soru 21": "13 cm" (kubbe penceresinin alt kenarı üretim dosyasındaki gibi)
- 06:23:20 kart "Soru 22: r03 eskizi doğru mu? …": "Onaylıyorum" (yalnız eskiz; yeni rehber ayrıca onaya gider)

BK-95, D-176 (Lokman, 28 Kasım 2026 UTC; #327'nin rehberini onaylamadı, düzeltmeleri):
- 10:42:51 "pencereleride kaplamışsın yav karkaslı panolar ile pencere boşluğu bırakılmış panolar arasında dışardan bakan bir göz olarak
  söylüyorum hiç bir fark yok"
- 10:43:23 "kubbeyide aynı cumbalı çatı gibi yine makasların üzerine aşık ve osb + shingle gelecek"
- 10:44:41 "kubbenin 4 panosunuda aynı panel duvarlarını koyduğun gibi sıra sıra koyacaksın"
- 11:14:50 "Kubbe çatısı. Bugün makaslar ve tek parça çatı var; aşık yok. Düzeltme: makasların üstüne aşık, sonra OSB, sonra shingle. Her
  biri kendi adımında gelecek. ana binada kullandığımız gibi saçak sacı var onuda unutma"
- 13:59:19 "ana çatıda kulandığın saçak sacını kullanacaksın böyle bir sac yok"
- 14:09:43 "listedeki açınım değil saçak sacının saçak payı yani ana makaslarda saçak 30 kubbede 17 cm, pencereler aynen diğer pencereler
  ile birlikte takılır, saçak sacı ana çatının saçak sacı ile birbir aynı sadece 17 cm 13 cm kısa"
- 15:38:25 elle çizim: saçak sacının tırnağı aşağı, saçak omegasının dudağının içine
- 16:05:32 kart "Saçak kesiti (eskiz r07) kurala girsin mi; kubbede çatının ucu nerede bitsin?": "Doğru; uç alınla aynı hizada"
- 16:13:12 kart "63 m2 kubbe eskizinin (r06) öteki 3 bölümü de koda girsin mi?": "Onaylıyorum, 3 bölüm girsin"
- 20:42:12 "cumba makası sağa ve sola kaç cm çıkıyor çaprazlarda tam ölçü oturmayabilir"
- 20:42:58 "aşığın kulağı dışarda olamaz tam makasa sıfır oturur"
- 20:43:15 "doğru bu ama böyle bir boşluk olmaz"
- 20:58:49 "saçak 17 cm olduğu kesin montajcı roll form makinalarından çıkan makas standart bir formda çıktığı için sahada kendisi el
  işçiliği ile spirel ile açılı kesiyor"
- 20:59:35 "tamam kubbe saçak sacının alnı OSB yide içine almalı"
- 21:13:46 eskiz r10'un "SONRA resmi doğru mu?" sorusuna: "evet böyle olsun"
Bu işte değişen vakalar (gerekçe `docs/is_emirleri/BK-95.md`): kubbe pencereleri salonun diziliminden çıktı, "Kapı ve pencereler"
adımına girdi; kubbenin tek parça çatısı yerine aşık, OSB, saçak sacı, membran ve shingle; kubbe makasları saçak hizasında kesik
(kesilmeyen çubuk çubuk olarak, kesilen çubuk ağ olarak gelir; toplamı üretim çizimindeki sayı); saçak omegası dudaklı; parça sayısı
439 → 454.

BK-97, D-181 (Lokman, 29 Kasım 2026 UTC; `main`'den üretilen rehber için: 09:47:59 "kubbeyi onaylıyorum ama rehberde eksikler var kubbeyi
mühürle"). Kubbe M-21 ile mühürlendi (kilit testi `test_m21_tk11_kubbe.py`). Rehberin eksiklerinden ikisi bu dosyada beş vakayı
değiştirdi (gerekçe `docs/is_emirleri/BK-97.md` › "Değişen test vakaları"; yeni vakalar `test_rehber_tk11_eksikler.py`'de):
- 09:48:27 "5. adımda hol diyor ama bir işlem yapmıyor": holün adımı kalktı (`rehber.adimsiz_oda`); rehber 20 → 19 adım, dizilim salonda
  kapanır; holün adım yazısı yok.
- 09:49:27 "9. adımda makasları koyarken … sırayla değil bir anda koyuyor önceki montaj rehberlerinde sırayla koyuyordu": 17 makas
  (kubbenin 3 makası dahil) `sirali`.

BK-99, D-187 (Lokman, 29 Kasım 2026 09:53:09, 09:56:21, 09:57:51 UTC; 30 Kasım 2026 07:21:25 UTC "artık veranda deresini bitir ve
rehberi yayımlayalım"): verandanın saçağına saçak sacı ve standart dere girdi (`rehber.mahal_sacagi`). Bu dosyada üç vaka değişti
(gerekçe `docs/is_emirleri/BK-99.md` › "Değişen test vakaları"): saçak sacı adımında 11 → 13, dere adımında 9 → 7 parça; toplam yine 454.

Girdi `araclar/paket/girdi/TK11_r02_rehber.json`: 27 Kasım'da onaylanan rehberin girdisi (`TK11_r02_cati.json`) ve `rehber` anahtarı.
Anahtarı yalnız montaj rehberi okur; Motor, yükleme listesi ve teklif okumaz. Eski girdi eski rehberi aynen verir: onun hedef örneği
(D-160, `rehber_tk11_63/iz.json`) `test_rehber_tk11_63.py`'de durur ve bu işte değişmedi. Yeni girdinin rehberi Lokman'ın onayından
sonra hedef örnek olur (D-28 madde 2; ayrı PR).
"""
from __future__ import annotations

import copy
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"          # evin rehber girdisi: onaylı girdi + `rehber` anahtarı
IE_ONCEKI = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_cati.json"      # 27 Kasım'da onaylanan rehberin girdisi (D-160); değişmez
URETIM = KOK / "araclar" / "uretim" / "veri" / "kubbe.json"
ODA_SIRASI = ["YATAK ODASI 1", "BANYO", "YATAK ODASI 2", "YAŞAMA ALANI", "HOL"]   # evin odaları, 28 Kasım'daki adım sırasıyla (hol sonda)
ODA_ADIMLARI, ADIMSIZ_ODA = ODA_SIRASI[:-1], ODA_SIRASI[-1:]                    # BK-97: holün adımı yok (Lokman, 29 Kasım 2026 09:48:27 UTC)
PANO = "Karkaslı özel pencere panosu"
UST, DIREK, H, OMEGA, ALCIPAN = ("Kubbe özel pano 100 × 2500 × 500 · karkaslı", "Özel açılı köşe direği + kapaması", "Kubbe üstü H 100 × 100 × 500",
                                 "Saçak omegası · kubbe", "Kubbe tavanı alçıpanı")
ASIK, OSB, MEMBRAN, SACAK, SHINGLE = "Aşık (omega) · kubbe", "OSB 11 mm · kubbe", "Membran · kubbe", "Kubbe saçak sacı (antrasit)", "Shingle (antrasit) · kubbe"
# salon diziliminde kubbe, art arda (Lokman 05:45:38; eskiz r03): dışarıdan bakışla sağdaki açılı pano, karşıdaki, soldaki, üstteki pano.
# Pencereler bu dizilimde değil (Lokman 14:09:43): öteki pencerelerle, son adımda, panoların sırasıyla.
KUBBE_DIZISI = [DIREK, f"{PANO} (59/170) · kubbe, sağdaki açılı", DIREK, f"{PANO} (105/170) · kubbe, karşıdaki", DIREK,
                f"{PANO} (59/170) · kubbe, soldaki açılı", DIREK, H, UST, H]
KUBBE_PENCERELERI = ["PVC pencere 59/170 (kubbe)", "PVC pencere 105/170 (kubbe)", "PVC pencere 59/170 (kubbe)"]
SAHNE = KOK / "araclar" / "paket" / "rehber" / "sahne.js"


@pytest.fixture(scope="module")
def kurulum(tmp_path_factory):
    """Evin yükleme listesi ve kart modeli, bir kez (kart modeli ~20 sn). `kur(ie, satirlar)` rehber verisini aynı kart klasöründen
    kurar: hata vakaları İş Emri'ni ya da liste satırlarını değiştirip yeniden çağırır."""
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import veri
    ie = json.loads(IE.read_text(encoding="utf-8"))
    tmp = tmp_path_factory.mktemp("tk11_kubbe")
    satirlar = uret.listeler(copy.deepcopy(ie), ["ters"])["ters"]["satirlar"]
    uret.kart_modeli(copy.deepcopy(ie), tmp, "TK-11")

    def kur(ie_=None, satirlar_=None):
        try:
            return veri.kur(copy.deepcopy(ie_ or ie), tmp / "kart", "TK-11", copy.deepcopy(satirlar_ or satirlar), "TK-11")
        finally:
            G.lento_ayarla({})                           # lento modül durumudur (BK-23): öteki testlere sızmaz
    return {"ie": ie, "satirlar": satirlar, "kart": tmp / "kart", "kur": kur}


@pytest.fixture(scope="module")
def d(kurulum):
    return kurulum["kur"]()


@pytest.fixture(scope="module")
def ek(d):
    return {ad: [e for e in d["ek"] if e["ad"] == ad or e["ad"].startswith(ad + " ")]
            for ad in (PANO, UST, DIREK, H, OMEGA, ALCIPAN, "PVC pencere", ASIK, OSB, MEMBRAN, SACAK, SHINGLE)}


@pytest.fixture(scope="module")
def kb():
    """Motorun kubbesi (duvarın dış yüzü, saçak, tepe, kotlar): çatının beklenen yeri bundan hesaplanır."""
    from motor import geometry as G
    from motor import ifc_uret
    try:
        return ifc_uret.hazirla(json.loads(IE.read_text(encoding="utf-8")))["kubbeler"][0]
    finally:
        G.lento_ayarla({})


def _kutu(m):
    v = m["v"]
    return [min(v[0::3]), min(v[1::3]), min(v[2::3]), max(v[0::3]), max(v[1::3]), max(v[2::3])]


def test_girdi_onayli_girdi_ve_rehber_anahtari():
    """Yeni girdi, 27 Kasım'da onaylanan rehberin girdisi ve `rehber` anahtarıdır; başka fark yok. Anahtarı Motor ve liste okumaz:
    motorun planı ve yükleme listesi satır satır aynı (liste ve teklif mühürlü; dokunulmadı). BK-97: `rehber` altına üç seçim daha
    girdi (`adimsiz_oda`, `makas`, `adim`); BK-99: `mahal_sacagi`; BK-100: `cati_birlesimi` (değerleri `test_rehber_tk11_eksikler.py`'de);
    oda sırası ve kubbe aynı."""
    from motor import geometry as G
    from motor import ifc_uret
    from araclar.paket import uret
    yeni, onceki = (json.loads(y.read_text(encoding="utf-8")) for y in (IE, IE_ONCEKI))
    rehber = yeni.pop("rehber")
    assert set(rehber) == {"oda_sirasi", "adimsiz_oda", "kubbe", "makas", "mahal_sacagi", "cati_birlesimi", "adim"}
    assert (rehber["oda_sirasi"], rehber["adimsiz_oda"], rehber["kubbe"]) == (ODA_ADIMLARI, ADIMSIZ_ODA, "karkasli_pano")
    assert yeni == onceki
    yeni = json.loads(IE.read_text(encoding="utf-8"))
    try:
        a, b = (ifc_uret.hazirla(copy.deepcopy(ie)) for ie in (yeni, onceki))
    finally:
        G.lento_ayarla({})
    assert json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)
    ozet = lambda ie: [(r["grup"], r["kalem"], r["olcu"], r["adet"], r["birim"]) for r in uret.listeler(ie, ["ters"])["ters"]["satirlar"]]   # noqa: E731
    assert ozet(yeni) == ozet(onceki) and len(ozet(yeni)) == 136


def test_oda_sirasi_is_emrinden(d):
    """Oda adımları İş Emri'nin yazdığı sırada (Lokman 05:18:03): yatak odası 1, banyo, yatak odası 2, salon. Holün duvarları önceki
    odalarla kurulur; adımı yok (Lokman, 29 Kasım 2026 09:48:27 UTC: "5. adımda hol diyor ama bir işlem yapmıyor"; `adimsiz_oda`), odası
    veride adıyla ve alanıyla durur. Dizilim son oda adımında (salon) kapanır. Kuralın kendi sırası (`oda_sirasi`: salon ikinci, banyo
    dördüncü) anahtarsız girdide kalır."""
    from motor import geometry as G
    from motor import ifc_uret
    from araclar.paket.rehber import veri
    assert [(r["ad"], r.get("step")) for r in d["rooms"]] == [("Yatak odası 1", 2), ("Banyo", 3), ("Yatak odası 2", 4), ("Yaşama alanı", 5), ("Hol", None)]
    assert [a.get("oda") for a in d["adimlar"][2:7]] == [r["id"] for r in d["rooms"][:4]] + [None]
    assert d["rooms"][0]["metin"].startswith("Dizilim bu odanın arka sol köşesinden başlar.")
    assert " Dizilim bu odada kapanır. " in d["rooms"][3]["metin"] and "metin" not in d["rooms"][4]
    try:
        odalar = [dict(o, acik=False) for o in ifc_uret.hazirla(json.loads(IE.read_text(encoding="utf-8")))["odalar"]]
    finally:
        G.lento_ayarla({})
    kural = veri.oda_sirasi(odalar, {"x": "min", "y": "max"})[0]
    assert kural == ["YATAK ODASI 1", "YAŞAMA ALANI", "YATAK ODASI 2", "BANYO", "HOL"] and sorted(kural) == sorted(ODA_SIRASI)


def test_kubbe_karkasli_pano(d, ek):
    """Kubbenin dört parçası karkaslı pano (Lokman 05:16:18, 05:18:47): üretim karkası (çubuk sayısı dosyadaki) ve iki yüzünde 8 mm
    fibercement. Açılı panolar tek kanat 59/170, karşıdaki 105/170. Aralarında listeden 4 özel açılı köşe direği ve 2 kubbe üstü H."""
    fr = {f["cerceve"]: f for f in json.loads(URETIM.read_text(encoding="utf-8"))}
    assert Counter(e["ad"] for e in ek[PANO]) == {f"{PANO} (59/170) · kubbe, soldaki açılı": 1, f"{PANO} (105/170) · kubbe, karşıdaki": 1,
                                                  f"{PANO} (59/170) · kubbe, sağdaki açılı": 1}
    assert [len(e["cubuk"]) for e in ek[PANO]] == [len(fr[a]["parcalar"]) for a in ("KUBBE-DUVAR1", "KUBBE-DUVAR2", "KUBBE-DUVAR3")]
    assert len(ek[UST]) == 1 and len(ek[UST][0]["cubuk"]) == len(fr["KUBBE-DUVAR4"]["parcalar"])
    for e in ek[PANO] + ek[UST]:
        s = dict(e["satir"])
        assert e["kap"]["f"] and s["Yapı"] == "çelik karkas, iki yüzünde 8 mm fibercement" and "listede satırı yok" not in s["Liste"]
    assert [dict(e["satir"])["Bu parça"] for e in ek[PANO] + ek[UST]] == [
        "karkaslı pano · KUBBE-DUVAR-1 · karkas 808 × 2030 mm", "karkaslı pano · KUBBE-DUVAR-2 · karkas 1270 × 2030 mm",
        "karkaslı pano · KUBBE-DUVAR-3 · karkas 808 × 2030 mm", "karkaslı pano · KUBBE-DUVAR-4 · karkas 2500 × 500 mm"]
    assert [dict(e["satir"])["Açıklık"] for e in ek[PANO]] == ["pencere 59/170 · tek kanat · alt kenar 13 cm", "pencere 105/170 · alt kenar 13 cm",
                                                              "pencere 59/170 · tek kanat · alt kenar 13 cm"]
    # kaplama pano gövdesinin boyunca (direkten direğe: karşıdaki pano 125,5 cm), 10 cm duvarın iki yüzünde 0,8 cm, 203 cm yüksek
    assert _kutu(ek[PANO][1]["kap"]) == [811.61, 135.36, 0, 821.61, 260.86, 203.0]
    assert sorted({round(v, 2) for v in ek[PANO][1]["kap"]["v"][0::3]}) == [811.61, 812.41, 820.81, 821.61]
    assert [_kutu(e["kap"])[:2] + _kutu(e["kap"])[3:5] for e in ek[PANO][::2]] == [[755.93, 72.61, 818.86, 135.54], [755.93, 260.68, 818.86, 323.61]]
    # köşe direği panoya değer: direğin kutusu panonun bittiği yerde başlar (kart modelinin çokgenleri motorun kubbesinden)
    assert sorted(_kutu(e["mesh"])[:2] + _kutu(e["mesh"])[3:5] for e in ek[DIREK]) == [[753.0, 72.61, 763.0, 79.68], [753.0, 316.54, 763.0, 323.61],
                                                                                    [811.61, 128.47, 821.61, 135.36], [811.61, 260.86, 821.61, 267.75]]
    assert len(ek[DIREK]) == 4 and all(e["mat"] == "post" and _kutu(e["mesh"])[2::3] == [0.0, 203.0] for e in ek[DIREK])
    assert [dict(e["satir"])["Liste"] for e in ek[DIREK]] == ["Özel açılı köşe direği + kapaması 100 × 100 × 2330 · 4 adet"] * 4
    assert len(ek[H]) == 2 and [dict(e["satir"])["Liste"] for e in ek[H]] == ["Kubbe üstü H 100 × 100 × 500 · 2 adet"] * 2
    assert [_kutu(e["mesh"]) for e in ek[H]] == [[752.8, 70.11, 200.0, 763.2, 75.11, 250.0], [752.8, 321.11, 200.0, 763.2, 326.11, 250.0]]
    # çıplak çelik kalmaz: eski adlarla (kaplamasız duvar ve bant) parça yok
    assert not [e for e in d["ek"] if e["ad"].startswith(("Kubbe duvarı", "Kubbe üst bandı"))]
    assert not [e for e in d["ek"] for k in ("kubbe_anahtar", "merkez", "kubbe_olcu", "order", "kubbe_pano", "kubbe_asik", "kubbe_sacak_saci", "kubbe_makas") if k in e]   # yardımcı anahtar veriye girmez
    # kubbe makasları üretim çizimindeki çubuklarla; saçak hizasını geçen çubuklar kesik gelir (`test_kubbe_makaslari_sacak_hizasinda_kesilir`)
    assert [(e["ad"], len(e["cubuk"]), "mesh" in e) for e in d["ek"] if e["ad"].startswith("Kubbe makası")] == [
        ("Kubbe makası · K-MKS-14", 14, True), ("Kubbe makası · K-MKS-15", 4, True), ("Kubbe makası · K-MKS-16", 4, True)]
    assert [len(fr[a]["parcalar"]) for a in ("KMK14", "KMK15", "KMK16")] == [14 + 3, 4 + 4, 4 + 4]


def test_kubbe_salon_diziliminde_art_arda(d, ek):
    """Kubbenin parçaları salonun adımında, dizilimde art arda (Lokman 05:16:18, 05:45:38): 62,89'luk panodan sonra, dizilimin geldiği
    yandaki açılı panodan başlar; direk, pano, direk, karşıdaki pano, direk, öteki açılı pano, direk; kubbe üstü H, üstteki 50 cm'lik
    pano, öteki H. Kubbeden sonra dizilim ön duvarla sürer. Pencereler bu adımda yok (Lokman 14:09:43; `test_kubbe_pencereleri_son_adimda`)."""
    salon = next(r for r in d["rooms"] if r["ad"] == "Yaşama alanı")
    kubbe = sorted((e for v in ek.values() for e in v if e["adim"] == salon["step"]), key=lambda e: e["sira"])
    assert [e["ad"] for e in kubbe] == KUBBE_DIZISI
    sira = [e["sira"] for e in kubbe]
    assert sira == list(range(sira[0], sira[0] + len(kubbe)))                  # arada başka parça yok
    oda = [p for p in d["panels"] + d["hs"] if p["step"] == salon["step"]]
    onceki = next(p for p in oda if p["order"] == sira[0] - 1)
    assert onceki["boy"] == 62.89 and not [p for p in oda if sira[0] <= p["order"] <= sira[-1]]
    assert len([p for p in oda if p["order"] > sira[-1]]) > 0 and max(p["order"] for p in oda) > sira[-1]
    # sağdaki açılı pano dizilimin geldiği yanda (veranda yanı, arka): planda y'si büyük olan
    ym = lambda e: sum(e["kap"]["v"][1::3]) / len(e["kap"]["v"][1::3])         # noqa: E731
    assert ym(kubbe[1]) > ym(kubbe[3]) > ym(kubbe[5])


def test_ustteki_pano_sahada_kesilir(d, ek):
    """Saha kesimi (Lokman 05:48:38, 05:49:31, 05:49:44, 05:53:37): kubbe panoları ve açılı köşe direkleri 203 cm, üstteki pano 50 cm.
    Usta yalnız üstteki panonun iki alt köşesini açılı keser; pano 3 cm iner (200–250), üstü duvar üstünde kalır. Kesim planda açılı
    panonun iç yüzü boyunca: iç yüzde 4,14 cm, dış yüzde 14,14 cm. Direk ve açılı pano kesilmez (203 cm tam). Uyarı adımın başında."""
    ust = ek[UST][0]
    v = ust["kap"]["v"]
    P = [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3)]
    assert _kutu(ust["kap"]) == [753.0, 72.61, 200.0, 763.0, 323.61, 250.0]
    alt = sorted({(x, y) for x, y, z in P if z == 200.0})                      # alt kenar (200 cm): uçlar kesik
    assert alt == [(753.0, 76.75), (753.0, 319.47), (753.8, 77.55), (753.8, 318.67), (762.2, 85.95), (762.2, 310.27), (763.0, 86.75), (763.0, 309.47)]
    assert {y for x, y, z in P if z == 250.0} == {72.61, 323.61}                # üst kenar tam boy
    assert {z for x, y, z in P} == {200.0, 203.0, 250.0}
    s = dict(ust["satir"])
    assert s["Yer"] == "düz duvarda kubbenin üstü; alt kenar 200 cm, üst kenar 250 cm"
    assert s["Saha kesimi"].startswith("iki alt köşe açılı kesilir: 3 cm yüksek") and s["Saha kesimi"].endswith("Açılı köşe direği ve açılı pano kesilmez")
    assert all(_kutu(e["kap"])[2::3] == [0.0, 203.0] for e in ek[PANO])
    assert all(dict(e["satir"])["Boy"] == "203 cm; sahada kesilmez" for e in ek[DIREK])
    m = next(r for r in d["rooms"] if r["ad"] == "Yaşama alanı")["metin"]
    assert m.startswith("DİKKAT: Kubbenin üstündeki 50 cm'lik panonun iki alt köşesini sahada açılı kesin. Pano 3 cm aşağı oturur; üstü 250 cm'de "
                        "kalır. Açılı köşe direklerini ve açılı panoları kesmeyin. Bu odayla ")
    assert m.endswith(" Kubbeyi bu odanın diziliminde, sırası gelince kurun. Kubbenin parçaları: 3 karkaslı pano, 4 özel açılı köşe direği, "
                      "üstteki 50 cm'lik pano ve 2 kubbe üstü H.")
    assert not [r for r in d["rooms"] if r["ad"] != "Yaşama alanı" and "DİKKAT" in r.get("metin", "")]   # holün adım yazısı yok (BK-97)


def test_kubbe_sacak_omegasi_ve_tavan_alcipani(d, ek):
    """Kubbe panolarının üstünde saçak omegası (Lokman 06:08:55): 3 parça, saçak omegası adımında, kubbe duvarının üstünde (203 cm);
    kesit evin saçak omegasının ölçüleriyle (eskiz r03); dış kanadın ucunda yukarı ve dışa eğik dudak (Lokman'ın 15:38:25 çizimi, kart
    16:05:32; dudağın ölçüsü şablonun saçak omegasınınki). Kubbe tavanına alttan alçıpan (05:48:38), alçıpan adımında, üstteki panonun alt
    kenarında. İkisinin de listede satırı yok: parça kartı bunu yazar (liste mühürlü; dokunulmadı)."""
    S = d["S"]
    assert [(e["adim"], e["mat"]) for e in ek[OMEGA]] == [(S["omega"], "frame")] * 3
    assert [dict(e["satir"])["Bu parça"] for e in ek[OMEGA]] == [f"kubbede {y} panonun üstünde; kubbe saçağı buna oturur"
                                                                for y in ("soldaki açılı", "karşıdaki", "sağdaki açılı")]
    assert {dict(e["satir"])["Kesit"] for e in ek[OMEGA]} == {"üst 10 cm, iki yanda 3 cm kanat, içte 3 cm ayak; dış kanadın ucunda yukarı ve dışa eğik dudak; sac 1 mm"}
    for e in ek[OMEGA]:
        k = _kutu(e["mesh"])
        assert (k[2], k[5]) == (199.9, 203.1) and k[0] >= 763.0 - 0.1          # iç ayak 200'de, üst 203'te; düz duvarın dış yüzünde biter
        assert dict(e["satir"])["Liste"] == "listede satırı yok"
    # dış kanat duvarın dış yüzünde (821,61–821,71); dudak kanadın ucundan (duvar üstünün 3 cm altı) 1,3 cm dışa, 0,6 cm alta yükselir
    from araclar.paket.rehber import ek as EKM
    (d0, h0), (d1, h1) = EKM.OMEGA_DUDAK
    assert max(_kutu(e["mesh"])[3] for e in ek[OMEGA]) == pytest.approx(821.61 + d1 + 0.05 * (h1 - h0) / math.hypot(d1 - d0, h1 - h0), abs=0.011)
    on = ek[OMEGA][1]["mesh"]["v"]                                              # karşıdaki panonun omegası: dudağın kesiti (dışa, duvar üstünden)
    dudak = sorted({(round(x - 821.61, 2), round(z - 203.0, 2)) for x, z in zip(on[0::3], on[2::3]) if round(z, 2) not in (199.9, 200.0, 203.0, 203.1)})
    assert dudak == [(0.01, -2.98), (0.09, -3.02), (1.26, -0.58), (1.34, -0.62)]   # 1 mm sac; ekseni (0,05; −3) → (1,3; −0,6)
    a = ek[ALCIPAN]
    assert len(a) == 1 and (a[0]["adim"], a[0]["mat"]) == (S["alcipan"], "alcipan")
    assert _kutu(a[0]["mesh"]) == [753.0, 76.75, 198.65, 811.61, 319.47, 199.9]
    assert dict(a[0]["satir"])["Liste"] == "listede satırı yok"
    om, al = (next(x for x in d["adimlar"] if x.get("ad") == ad) for ad in ("Saçak, duvar ve baş makas omegası", "Ters tavan alçıpanı"))
    assert om["p"].endswith(" Kubbenin panolarının üstüne de saçak omegası geçirin. Kubbe saçağı bu omegaya oturur.")
    assert [None, "Saçak omegası · kubbe", "3 parça", "model"] in om["rows"]
    assert al["p"].endswith(" Kubbenin tavanına alttan alçıpan takın. İçeriden bakınca çatı görünmez.")


def test_kubbe_penceresi_karkasin_boslugunda(ek):
    """Soru 21 (Lokman, 28 Kasım 2026 06:11:13 UTC, kart "13 cm"): kubbe penceresinin alt kenarı üretim dosyasındaki gibi 13 cm (kart
    modeli 30 cm çizer). Pencere karkasın boşluğunda: 13–183 cm; kaplamadaki boşluk aynı yerde."""
    from araclar.paket.rehber import ek as EKM
    fr = {f["cerceve"]: f for f in json.loads(URETIM.read_text(encoding="utf-8"))}
    bosluk = [EKM._pencere_boslugu(fr[a]) for a in ("KUBBE-DUVAR1", "KUBBE-DUVAR2", "KUBBE-DUVAR3")]
    assert bosluk == [pytest.approx(b, abs=0.001) for b in ((10.8, 70.0, 13.0, 183.0), (10.897, 116.097, 13.0, 183.0), (10.8, 70.0, 13.0, 183.0))]
    assert [round(b[1] - b[0], 1) for b in bosluk] == [59.2, 105.2, 59.2]      # 59/170 ve 105/170 pencerenin boşluğu
    dis = [EKM._cerceve_dis_olcusu(fr[a]) for a in ("KUBBE-DUVAR1", "KUBBE-DUVAR2", "KUBBE-DUVAR4")]   # karkasın gerçek dış ölçüsü
    assert dis == [pytest.approx(b, abs=0.001) for b in ((0.0, 80.8, 0.0, 203.0), (0.0, 126.993, 0.0, 203.0), (0.0, 250.0, 0.0, 50.0))]
    pen = ek["PVC pencere"]
    assert len(pen) == 3 and all(_kutu(e["mesh"])[2::3] == [13.0, 183.0] for e in pen)
    assert all(dict(e["satir"])["Bu parça"].endswith(" · alt kenar 13 cm") for e in pen)
    for e in ek[PANO]:                                                          # kaplamada boşluğun altı 13, üstü 183
        assert {13.0, 183.0} <= {round(z, 2) for z in e["kap"]["v"][2::3]}


def test_kubbe_pencereleri_son_adimda(d, ek):
    """Lokman 10:42:51 ("pencereleride kaplamışsın …"), 14:09:43 ("pencereler aynen diğer pencereler ile birlikte takılır"); kart 16:13:12.
    Kubbenin üç penceresi öteki pencereler gibi çerçeve ve camla çizilir; "Kapı ve pencereler" adımında, o adımın parçalarından sonra,
    panoların sırasıyla gelir (sağdaki açılı, karşıdaki, soldaki açılı). Salonun adımında pencere yok: karkasın boşluğu açık durur."""
    pen = ek["PVC pencere"]
    salon = next(r for r in d["rooms"] if r["ad"] == "Yaşama alanı")["step"]
    assert [(e["ad"], e["adim"], e["sirali"]) for e in pen] == [(ad, d["S"]["dograma"], "sonda") for ad in KUBBE_PENCERELERI]
    assert not [e for e in d["ek"] if e["adim"] == salon and "pencere" in e["ad"].lower() and not e["ad"].startswith(PANO)]
    assert [dict(e["satir"])["Yer"] for e in pen] == [f"kubbede, dışarıdan bakınca {y} panonun boşluğunda" for y in ("sağdaki açılı", "karşıdaki", "soldaki açılı")]
    ym = lambda m: sum(m["v"][1::3]) / len(m["v"][1::3])                       # noqa: E731
    assert ym(pen[0]["mesh"]) > ym(pen[1]["mesh"]) > ym(pen[2]["mesh"])          # panoların sırası (sağdaki açılı pano planda y'si büyük olan)
    for e, pano in zip(pen, sorted(ek[PANO], key=lambda e: e["sira"])):
        k, c, kp = _kutu(e["mesh"]), _kutu(e["cam"]), _kutu(pano["kap"])
        assert e["mat"] == "pvc" and e["cam"]["f"] and _hacim(e["mesh"]) > 0 and _hacim(e["cam"]) > 0
        assert all(k[i] <= c[i] for i in range(3)) and all(c[i] <= k[i] for i in range(3, 6))            # cam çerçevenin içinde
        assert all(kp[i] - 0.01 <= k[i] for i in range(2)) and all(k[i] <= kp[i] + 0.01 for i in range(3, 5))   # çerçeve panonun kalınlığı içinde
    # karşıdaki pencere (105/170): kasa boşluğun tam eninde (105,2 cm), 7 cm derin, duvarın ortasında; iki göz (orta kayıt), cam 3 parça
    k = _kutu(pen[1]["mesh"])
    assert (round(k[4] - k[1], 1), round(k[3] - k[0], 2)) == (105.2, 7.35)        # derinlik: kasa 7 cm + açılır kanadın 0,35 cm taşması
    assert len(pen[1]["cam"]["v"]) // 24 == 2 and len(pen[0]["cam"]["v"]) // 24 == 1 and len(pen[2]["cam"]["v"]) // 24 == 1
    assert "if (e.cam) { const c = ekMesh(e.cam, mat('glass', e.adim));" in SAHNE.read_text(encoding="utf-8")


def test_kubbe_penceresinin_kanadi_acilir(ek, kb):
    """Kural tablosu `kubbe_penceresi` (Lokman, 4 Aralık 2026 21:57:18 UTC: "son adımda kubbenin öndeki pencere hareket etmiyor yani diğer
    pencereler gibi açılıp kapanmıyor"; 5 Aralık 2026 08:26:03 UTC: "kubbenin sağdaki ve soldaki pencereleri sabit ortadaki pencere açılıp
    kapanıyor"). Karşıdaki pencerede (105/170) açılır kanat ayrı tanımlıdır: çerçevenin 4 gövdesi ve camın 1 gövdesi; öteki cam sabittir.
    Menteşe kanadın bir kenarındadır; kanat içe döner (serbest ucu binanın içine yaklaşır). Sahne kanadı menteşede döndürür ve parçaya
    öteki pencerelerin `ackapa` hareketini verir. Sağdaki ve soldaki pencereler (59/170) sabit camdır: kanat yok, kanat çerçevesi yok
    (çerçeve 12 gövde: kör kasa 4, kasanın kanadı 4, kasanın gövdesi 4), tek cam kör kasanın içini doldurur, hareket yok.
    5 Aralık 2026'ya kadar bu test üç pencerede de açılır kanat bekliyordu (`docs/is_emirleri/BK-109.md`)."""
    import math
    pen = ek["PVC pencere"]
    assert [e["ad"] for e in pen] == ["PVC pencere 59/170 (kubbe)", "PVC pencere 105/170 (kubbe)", "PVC pencere 59/170 (kubbe)"]
    assert ["kanat" in e for e in pen] == [False, True, False]
    ic = (kb["taban"][0] - 100, (kb["taban"][1] + kb["taban"][3]) / 2)          # binanın içinde bir nokta (`ek.py`: kb_ic)
    for e in pen:
        if "kanat" not in e:                                                    # sabit cam
            assert len(e["mesh"]["v"]) // 24 == 12 and len(e["cam"]["v"]) // 24 == 1 and dict(e["satir"])["Kanat"] == "sabit cam; açılmaz"
            zs, zc = e["mesh"]["v"][2::3], e["cam"]["v"][2::3]
            assert (round(min(zc) - min(zs), 2), round(max(zs) - max(zc), 2)) == (7.5, 7.5)   # cam kör kasanın içinde: kasanın binmesi 2,5 + kör kasa 5
            continue
        kn = e["kanat"]
        assert dict(e["satir"])["Kanat"] == "bir yanı açılır kanat, öteki yanı sabit cam"
        assert kn["mesh"][1] - kn["mesh"][0] == 4 and kn["cam"] == [0, 1] and kn["yon"] in (1, -1), kn
        assert kn["mesh"][1] == len(e["mesh"]["v"]) // 24 and len(e["mesh"]["f"]) == 36 * (len(e["mesh"]["v"]) // 24)
        assert len(e["cam"]["v"]) // 24 == 2                                    # geniş pencerede ikinci cam sabit
        v = e["mesh"]["v"][kn["mesh"][0] * 24:kn["mesh"][1] * 24]
        xs, ys = v[0::3], v[1::3]
        mx, my = kn["mentese"]
        uzak = max(zip(xs, ys), key=lambda p: math.hypot(p[0] - mx, p[1] - my))   # kanadın serbest ucu
        en = math.hypot(uzak[0] - mx, uzak[1] - my)
        assert min(math.hypot(x - mx, y - my) for x, y in zip(xs, ys)) < 5 and en > 40, (kn, en)   # menteşe kanadın kenarında
        # sahnede Z = −y: `rotation.y = a` plan vektörünü (x, y) → (x·cos a − y·sin a, x·sin a + y·cos a)'ya çevirir
        a = 0.3 * kn["yon"]
        dx, dy = uzak[0] - mx, uzak[1] - my
        yeni = (mx + dx * math.cos(a) - dy * math.sin(a), my + dx * math.sin(a) + dy * math.cos(a))
        assert math.hypot(yeni[0] - ic[0], yeni[1] - ic[1]) < math.hypot(uzak[0] - ic[0], uzak[1] - ic[1]) - 5, f"{e['ad']}: kanat içe dönmüyor"
    sahne = SAHNE.read_text(encoding="utf-8")
    assert "anim = { ackapa: [{ el: v, tip: 'don', max: 1.2 * e.kanat.yon }] };" in sahne and "}, anim);" in sahne
    assert "if (e.kanat) {" in sahne                                           # kanadı olmayan (sabit) pencereye hareket verilmez


def test_kubbe_parcalari_sirayla_gelir(d, ek):
    """Lokman 10:44:41: "kubbenin 4 panosunuda aynı panel duvarlarını koyduğun gibi sıra sıra koyacaksın". Salonun dizilimindeki kubbe
    parçaları `sirali`: şablon onları adımın sıralı oynatmasına katar (sırası gelince düşer; eskiden adımın başında görünürdü). Çatı
    parçaları ve pencereler `sirali: "sonda"`: kendi adımının parçalarından sonra, sırayla. BK-97 (Lokman, 29 Kasım 2026 09:49:27 UTC:
    "makasları koyarken … sırayla değil bir anda koyuyor"): makas adımının 17 makası da `sirali` (kubbenin 3 makası en sonda). Öteki ek
    parçalar (kubbenin saçak omegası ve tavan alçıpanı) sıralı oynatmada değil; kart modelinin deresi BK-99'da çıktı."""
    salon = next(r for r in d["rooms"] if r["ad"] == "Yaşama alanı")["step"]
    dizi = [e for v in (ek[PANO], ek[UST], ek[DIREK], ek[H]) for e in v]
    assert len(dizi) == 10 and all(e["adim"] == salon and e["sirali"] is True for e in dizi)
    sonda = [e for ad in (ASIK, OSB, MEMBRAN, SACAK, SHINGLE, "PVC pencere") for e in ek[ad]]
    assert len(sonda) == 6 + 3 + 3 + 3 + 3 + 3 and all(e["sirali"] == "sonda" for e in sonda)
    makas = sorted((e for e in d["ek"] if e["adim"] == d["S"]["makas"]), key=lambda e: e["sira"])
    assert [e["sira"] for e in makas] == list(range(17)) and all(e["sirali"] is True for e in makas)
    assert [e["ad"] for e in makas[-3:]] == [f"Kubbe makası · K-MKS-{n}" for n in (14, 15, 16)]
    kalan = [e for e in d["ek"] if e not in dizi and e not in sonda and e not in makas]
    assert sorted(e["ad"] for e in kalan) == [ALCIPAN] + [OMEGA] * 3 and all("sirali" not in e for e in kalan)
    js = SAHNE.read_text(encoding="utf-8")
    assert "const sira = e.sirali === 'sonda' ? byStep[e.adim].reduce((a, p) => Math.max(a, p.order), -1) + 1 : e.sira;" in js
    assert "if (e.sirali) { byStep[e.adim].push(parts[parts.length - 1]); timing[e.adim] = zamanla(byStep[e.adim], e.adim); }" in js


def test_kubbe_makaslari_sacak_hizasinda_kesilir(d, kb):
    """Lokman, 28 Kasım 2026 (UTC): 20:42:12 "cumba makası sağa ve sola kaç cm çıkıyor çaprazlarda tam ölçü oturmayabilir"; 20:43:15
    "doğru bu ama böyle bir boşluk olmaz"; 20:58:49 "saçak 17 cm olduğu kesin montajcı roll form makinalarından çıkan makas standart
    bir formda çıktığı için sahada kendisi el işçiliği ile spirel ile açılı kesiyor"; eskiz r10'a 21:13:46 "evet böyle olsun".
    - Düz duvardaki makas (alt başlık 285,0 cm) düz duvarın dış yüzünün önünde, kubbenin ortasında: kubbenin tabanından (251,0 cm) iki
      yanda 17,0 cm taşar. Köşe makasları saçağın ön köşesinden düz duvardaki makasın dış yüzüne gelir.
    - Makasın hiçbir noktası saçak hizasını geçmez; geçen uç sahada kesilir: düz duvardaki makasta 0,7 cm'lik, köşe makasında 2,8 cm'lik
      köşe (eskiz r10). Köşe makasının üst köşesi düz duvardaki makasın yüzünde kesilir (3,1 cm).
    - Çubukların sayısı üretim çizimindeki: kesilmeyen çubuk çubuk olarak, kesilen çubuğun kalan parçası ağ olarak gelir.
    - Çatının ucu makasın ucunun üstünde (203,25 + 8,0 = 211,25), tepesi düz duvardaki makasın tepesinde (238,17; D-54: 238).
    Makas adımının yazısı kesim uyarısıyla başlar. Makasların plandaki yeri rehberin okumasıdır; parça kartı bunu yazar."""
    from araclar.paket.rehber import ek as EKM
    FR = {f["cerceve"]: f for f in json.loads(URETIM.read_text(encoding="utf-8"))}
    CO = EKM._kubbe_cati_olcusu(kb, FR, 17.0)
    assert (CO["z_m"], CO["ze"], CO["za"], CO["boy14"], CO["sacak_payi"]) == (203.25, 211.25, 238.17, 285.0, 17.0)
    assert CO["tepe"] == pytest.approx((771.0, 198.11), abs=0.011) and CO["duvar_tepe"] == pytest.approx((763.0, 198.11), abs=0.011)
    U = CO["uc"]
    assert [tuple(round(c, 2) for c in q) for q in U] == [(763.0, 48.57), (838.61, 124.18), (838.61, 272.04), (763.0, 347.65)]
    taban = math.dist(kb["dis"][0], kb["dis"][-1])
    assert (round(taban, 1), round((CO["boy14"] - taban) / 2, 2)) == (251.0, 17.0)
    assert [EKM._ust_baslik(FR[a]) == pytest.approx(b, abs=0.0005) for a, b in (("KMK14", (0.18894, 8.0)), ("KMK15", (0.28486, 8.0)), ("KMK16", (0.28486, 8.0)))] == [True] * 3
    mk = EKM._kubbe_makaslari(FR, CO, lambda ad: ad)
    assert [(e["ad"], e["adim"], e["sira"], e["mat"]) for e in mk] == [(f"Kubbe makası · K-MKS-{n}", "makas", 200 + i, "truss") for i, n in enumerate((14, 15, 16))]
    assert [e["kubbe_makas"] for e in mk] == [{"cubuk": 17, "kesilen_cubuk": 3, "kesim_cm": 0.68}, {"cubuk": 8, "kesilen_cubuk": 4, "kesim_cm": 3.11},
                                             {"cubuk": 8, "kesilen_cubuk": 4, "kesim_cm": 3.11}]
    assert [len(e["cubuk"]) + e["kubbe_makas"]["kesilen_cubuk"] for e in mk] == [len(FR[a]["parcalar"]) for a in ("KMK14", "KMK15", "KMK16")]

    def gecen(p):                                                               # noktanın saçak hizasını geçtiği pay (cm); içerideyse eksi
        t = 0.0
        for (ax, ay), (bx, by) in zip(U, U[1:]):
            L = math.hypot(bx - ax, by - ay)
            a, b = (by - ay) / L, -(bx - ax) / L
            g = a * (p[0] - ax) + b * (p[1] - ay)
            t = max(t, -g if a * (CO["tepe"][0] - ax) + b * (CO["tepe"][1] - ay) > 0 else g)
        return t

    def noktalar(e):
        v = e["mesh"]["v"]
        return [k for c in e["cubuk"] for k in EKM._cubuk_koseleri(c)] + [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3)]

    for e in mk:
        P = noktalar(e)
        assert max(gecen(p) for p in P) <= EKM.KESIM_PAYI + 0.011 and _hacim(e["mesh"]) > 0, e["ad"]
        assert min(p[2] for p in P) >= CO["z_m"] - 0.15 and max(p[2] for p in P) <= CO["za"] + 0.05, e["ad"]   # tabanı makas tabanında (çaprazın köşesi 1 mm iner), üstü tepeyi geçmez
    P14 = noktalar(mk[0])                                                       # düz duvarın dış yüzünün önünde (763–771), kubbenin ortasında; uçları kesik
    assert [round(f(p[i] for p in P14), 2) for i in (0, 1) for f in (min, max)] == [763.0, 771.0, 55.61, 340.61]
    assert (55.61 + 340.61) / 2 == pytest.approx(CO["duvar_tepe"][1], abs=0.011)
    ham14 = [k for c in EKM._cerceve_cubuklari(FR["KMK14"], (767.0, 198.11 - 142.5), (767.0, 198.11 + 142.5), CO["z_m"], [1, 0, 0], merkez=False)
             for k in EKM._cubuk_koseleri(c)]
    assert max(gecen(p) for p in ham14) == pytest.approx(0.68, abs=0.011)       # kesilmeden önce: 0,7 cm'lik köşe saçak hizasının dışında
    for e in mk[1:]:                                                            # köşe makası: saçağın ön köşesinden düz duvardaki makasın dış yüzüne
        P = noktalar(e)
        assert (round(min(p[0] for p in P), 2), round(max(p[0] for p in P), 2)) == (771.0, 838.61), e["ad"]
    assert [round(f(p[1] for p in noktalar(e)), 2) for e in mk[1:] for f in (min, max)] == [121.34, 193.46, 202.76, 274.88]
    s = [dict(e["satir"]) for e in mk]
    assert [x["Bu parça"] for x in s] == ["K-MKS-14 · 2904 × 370.1 mm · 17 çubuk", "K-MKS-15 · 1004 × 379.8 mm · 8 çubuk", "K-MKS-16 · 1004 × 379.8 mm · 8 çubuk"]
    assert s[0]["Yer"] == "düz duvarın dış yüzünün önünde, kubbenin ortasında; iki yanda 17 cm taşar" and s[1]["Yer"] == s[2]["Yer"] == "saçağın ön köşesinden düz duvardaki makasa"
    assert s[0]["Saha kesimi"] == "saçak hizasını geçen uç sahada spiralle açılı kesilir"
    assert s[1]["Saha kesimi"] == s[2]["Saha kesimi"] == "saçak hizasını geçen uç sahada spiralle açılı kesilir; üst köşe düz duvardaki makasın yüzünde kesilir"
    assert {x["Kaynak"] for x in s} == {"orijinal üretim çizimi (FrameBuilder); yer ve saha kesimi rehberin okuması"}
    # rehber verisinde aynı parçalar; adımın yazısında kesim notu
    assert [(e["ad"], len(e["cubuk"]), e["mesh"]) for e in d["ek"] if e["ad"].startswith("Kubbe makası")] == [(e["ad"], len(e["cubuk"]), e["mesh"]) for e in mk]
    ad = next(a for a in d["adimlar"] if a.get("ad", "").endswith("makasları"))
    assert ad["p"].startswith("DİKKAT: Kubbe makasının saçak hizasını geçen ucunu spiralle açılı kesin. ") and ad["p"].count("spiralle") == 1   # uyarı adımın başında (D-70 madde 13)


def test_makas_ucu_duzlemle_kesilir():
    """`_sahada_kes`: düşey düzlemin kalan yanındaki çubuk çubuk olarak döner; düzlemi geçen çubuğun kalan parçası kapalı ağ olur (yüzler
    dışa bakar, hacim kalan parçanın hacmi); bütünü dışarıda kalan çubuk açık hatadır (makasın yeri saçak hizasına uymuyor)."""
    from araclar.paket.rehber import ek as EKM
    c = [0.0, 0.0, 0.0, 10.0, 0.0, 0.0, 2.0, 2.0, 0.0, 1.0, 0.0]               # x boyunca 10 cm; kesit 2 × 2 cm
    K = EKM._cubuk_koseleri(c)
    assert [round(f(k[i] for k in K), 6) for i in range(3) for f in (min, max)] == [0.0, 10.0, -1.0, 1.0, -1.0, 1.0]
    assert EKM._sahada_kes([c], [(1.0, 0.0, 12.0)]) == ([c], None, 0.0)         # düzlem çubuğun ötesinde: kesim yok
    assert EKM._sahada_kes([c], [(1.0, 0.0, 10.0 - EKM.KESIM_PAYI / 2)])[:2] == ([c], None)   # paydan az geçen uç kesilmiş sayılmaz
    kalan, M, pay = EKM._sahada_kes([c], [(1.0, 0.0, 6.0)])
    assert kalan == [] and pay == pytest.approx(4.0) and _hacim(M) == pytest.approx(6 * 2 * 2) and _kutu(M) == [0.0, -1.0, -1.0, 6.0, 1.0, 1.0]
    kalan, M, pay = EKM._sahada_kes([c, c], [(1.0, 0.0, 6.0), (0.0, 1.0, 0.0)])   # iki düzlem, iki çubuk
    assert kalan == [] and pay == pytest.approx(4.0) and _hacim(M) == pytest.approx(2 * 6 * 1 * 2) and _kutu(M) == [0.0, -1.0, -1.0, 6.0, 0.0, 1.0]
    r = math.sqrt(0.5)
    _, M, pay = EKM._sahada_kes([c], [(r, r, 9.0 * r)])                         # açılı kesim: x + y ≤ 9 → köşeden 2 × 2 cm'lik üçgen prizma gider
    assert pay == pytest.approx(2.0 * r) and _hacim(M) == pytest.approx(10 * 2 * 2 - 2 * 2 / 2 * 2)
    with pytest.raises(ValueError, match="makas çubuğunun bütünü kesim düzleminin dışında kalıyor"):
        EKM._sahada_kes([c], [(1.0, 0.0, -1.0)])


def test_kubbe_makaslari_oturmuyorsa_cati_cizilmez(kb):
    """Kubbenin çatısı üretim makaslarının ölçüsünden çizilir; ölçüler birbirini tutmazsa çatı uydurulmaz, rehber açık hatayla durur
    (K21): saçak payı düz duvardaki makasın taşmasına uymuyorsa; makasların ucundaki yükseklik aynı değilse; köşe makası düz duvardaki
    makasın tepesine gelmiyorsa."""
    from araclar.paket.rehber import ek as EKM
    FR = {f["cerceve"]: f for f in json.loads(URETIM.read_text(encoding="utf-8"))}
    with pytest.raises(ValueError, match=r"düz duvardaki kubbe makası kubbenin tabanından iki yanda 17\.00 cm taşıyor; saçak payı 18\.5 cm"):
        EKM._kubbe_cati_olcusu(kb, FR, 18.5)

    def oynat(ad, dy1, dy2):                                                    # makasın üst başlığının iki ucunu yükselt (mm)
        F = copy.deepcopy(FR)
        p = max((q for q in F[ad]["parcalar"] if q["x2"] > q["x1"] and q["y2"] - q["y1"] > 100), key=lambda q: q["boy"])
        p["y1"], p["y2"] = p["y1"] + dy1, p["y2"] + dy2
        return F

    with pytest.raises(ValueError, match=r"kubbe makaslarının ucundaki yükseklik aynı değil: 8\.00, 9\.00, 8\.00 cm"):
        EKM._kubbe_cati_olcusu(kb, oynat("KMK15", 10, 10), 17.0)
    with pytest.raises(ValueError, match=r"köşe makası KMK16 düz duvardaki makasın dış yüzünde 36\.99 cm yüksekte, o makasın tepesi 34\.92 cm; makaslar bu kubbeye oturmuyor"):
        EKM._kubbe_cati_olcusu(kb, oynat("KMK16", 0, 20), 17.0)


def test_kubbe_catisi_katman_katman(d, ek, kb):
    """Lokman 10:43:23, 11:14:50 ("… makasların üstüne aşık, sonra OSB, sonra shingle. Her biri kendi adımında gelecek …"); D-54; kart
    16:13:12; 20:42:58 ("aşığın kulağı dışarda olamaz tam makasa sıfır oturur"); eskiz r10'a 21:13:46 "evet böyle olsun". Kubbenin tek
    parça çatısı yok: makaslar makas adımında, aşıklar aşık adımında, OSB OSB adımında, membran ve shingle kaplama adımında (membran
    saçak sacından sonra serilir); her yüzde birer levha. Aşık: her yüzde saçakta bir sıra (dış kulağı makasın ucuyla sıfır) ve 60 cm
    yukarıda bir sıra (liste kuralı), tepe hariç. Çatı makasın üstünü izler: ucu duvarın dış yüzünden 17 cm dışarıda (Lokman 14:09:43,
    20:58:49; motorun saçağı 18,5), kotu makasın ucunun üstü (211,25; motorda 213); tepe düz duvardaki makasın dış yüzünde, makasın
    tepesinde (238,17; D-54 ve motor 238). Yan yüzlerin levhası düz duvardaki makasın üstünü de örter (düz duvarın dış yüzüne kadar)."""
    from araclar.paket.rehber import ek as EKM
    S = d["S"]
    assert not [e for e in d["ek"] if e["ad"].startswith("Kubbe çatısı")]
    assert Counter((e["ad"].split(" · K-MKS")[0], e["adim"]) for e in d["ek"] if e["ad"].startswith("Kubbe makası")) == {("Kubbe makası", S["makas"]): 3}
    assert [(ad, len(ek[ad]), {e["adim"] for e in ek[ad]}, {e["mat"] for e in ek[ad]}) for ad in (ASIK, OSB, MEMBRAN, SHINGLE)] == [
        (ASIK, 6, {S["asik"]}, {"asik"}), (OSB, 3, {S["osb"]}, {"osb"}), (MEMBRAN, 3, {S["kaplama"]}, {"nem"}), (SHINGLE, 3, {S["kaplama"]}, {"roof"})]
    assert S["asik"] < S["osb"] < S["sacak"] < S["kaplama"]                     # sıra: aşık, OSB, saçak sacı, membran ve shingle (eskiz r10)
    adlar = ["soldaki", "karşıdaki", "sağdaki"]                                # motorun yüz sırası (pano sırası)
    assert [dict(e["satir"])["Bu parça"] for e in ek[ASIK]] == [f"kubbe, {y} yüz, {n}. sıra" for y in adlar for n in (1, 2)]
    assert [dict(e["satir"])["Sıra yeri"] for e in ek[ASIK]] == ["saçakta; dış kulağı makasın ucuyla sıfır", "saçaktan eğim boyunca 60 cm yukarıda"] * 3
    for ad, liste in ((ASIK, "Aşık L 4200 · 41 adet"), (OSB, "Kubbe OSB 11 mm 1220 × 2440 · 1 adet"), (MEMBRAN, "Kubbe üstü membran · 1 adet"),
                      (SHINGLE, "Kubbe antrasit shingle · 1 adet")):
        assert all(dict(e["satir"])["Liste"].startswith(liste) for e in ek[ad]), ad
    assert {dict(e["satir"])["Bu parça"].split(" · ")[1] for e in ek[MEMBRAN]} == {"OSB'nin ve saçak sacının kıvrımının üstünde"}
    # çatının ucu: duvarın dış yüzü + 17 (motorun saçağı 18,5); kotlar üretim makasından (motorun kubbesi 213 ve 238 yazar)
    assert (kb["sacak_kotu"], kb["tepe_kotu"], kb["duvar_cm"]) == (213.0, 238.0, 203.0)
    x_duvar, x_sacak = kb["dis"][1][0], kb["sacak"][1][0]
    assert (x_duvar, round(x_sacak - x_duvar, 2)) == (821.61, 18.5)
    uc, ze, za, tepe = x_duvar + 17.0, 211.25, 238.17, (kb["tepe"][0] + EKM.DER, kb["tepe"][1])   # tepe: düz duvardaki makasın dış yüzünde (771)
    yatay = uc - tepe[0]
    egik = math.hypot(yatay, za - ze)
    cos = yatay / egik
    K = EKM.KUBBE_KATMAN
    alt = {OSB: K["asik"], MEMBRAN: K["asik"] + K["osb"] + EKM.SAC, SHINGLE: K["asik"] + K["osb"] + EKM.SAC + K["membran"]}   # OSB aşığın üstünde; membran kıvrımın üstünde
    kal = {OSB: K["osb"], MEMBRAN: K["membran"], SHINGLE: K["shingle"]}
    for ad in (OSB, MEMBRAN, SHINGLE):
        for k, e in enumerate(ek[ad]):
            v = e["mesh"]["v"]
            P = [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3)]
            assert len(P) == (6 if k == 1 else 12) and _hacim(e["mesh"]) > 0     # yan yüzde düz duvardaki makasın üstündeki dar üçgen de var
            assert max(q[0] for q in P) == pytest.approx(uc, abs=0.011)                                                              # uçta 17 cm
            assert min(q[0] for q in P) == pytest.approx(tepe[0] if k == 1 else 763.0, abs=0.011)                                    # karşıdaki yüz tepede, yan yüz düz duvarın dış yüzünde biter
            assert sorted({(q[0], q[1]) for q in P if (q[0], q[1]) == pytest.approx(tepe, abs=0.011)}) != []                          # üçgenin ucu tepede
            if k == 1:                                                          # karşıdaki yüz: eğim 26,92 / 67,61
                zs = sorted({q[2] for q in P})
                assert zs == pytest.approx([ze + alt[ad] / cos, ze + (alt[ad] + kal[ad]) / cos, za + alt[ad] / cos, za + (alt[ad] + kal[ad]) / cos], abs=0.011)
    # aşık: saçaktaki sıranın dış kulağı çatının ucunda (makasın ucuyla sıfır); ikinci sıra eğim boyunca 60 cm yukarıda; sıranın uçları yüzün kenarlarında
    on1, on2 = ek[ASIK][2], ek[ASIK][3]
    assert _kutu(on1["mesh"])[3] == pytest.approx(uc + 0.1 * (za - ze) / egik, abs=0.011)   # dış kulağın dış kenarı çatının ucunda (1 mm sac, eğime dik)
    assert min(z for z in on1["mesh"]["v"][2::3]) == pytest.approx(ze, abs=0.011)           # aşık makasın üstüne oturur
    eksen2 = (_kutu(on2["mesh"])[0] + _kutu(on2["mesh"])[3]) / 2                # iki kulağın dış kenarlarının ortası
    assert uc - eksen2 == pytest.approx(60.0 * yatay / egik, abs=0.05)          # sıranın ekseni saçaktan eğim boyunca 60 cm yukarıda
    boy1, boy2 = (_kutu(e["mesh"])[4] - _kutu(e["mesh"])[1] for e in (on1, on2))
    taban = (kb["dis"][2][1] - kb["dis"][1][1]) + 2 * 17.0 * math.tan(math.radians(22.5))
    assert boy1 == pytest.approx(taban, abs=0.05) and boy2 == pytest.approx(taban * (1 - (60.0 - 4.35) / egik), abs=0.6)
    assert all(_hacim(e["mesh"]) > 0 and len(e["mesh"]["v"]) == 5 * 8 * 3 for e in ek[ASIK])   # kesitin beş kolu, her biri 1 mm sac
    # adım yazıları ve satırları
    AD = {a["ad"]: a for a in d["adimlar"] if "ad" in a}
    assert AD["Aşıklar"]["p"].endswith(" Kubbenin makaslarının üstüne de aşık vidalayın: 3 yüzde 6 sıra. Her yüzde ilk sıra saçakta, sonraki sıra 60 cm yukarıda.")
    assert AD["Aşıklar"]["rows"][-1] == [None, "Aşık · kubbe", "6 sıra", "model"]
    assert AD["OSB ve nem bariyeri"]["p"].endswith(" Kubbenin aşıklarının üstüne de OSB vidalayın. Kubbenin membranı saçak sacından sonra serilir.")
    assert AD["OSB ve nem bariyeri"]["rows"][-1] == [None, "Kubbe OSB 11 mm 1220 × 2440", "1 adet", "liste"]
    assert not [r for r in AD["OSB ve nem bariyeri"]["rows"] if "membran" in str(r[1]).lower()]
    kap = next(a for a in d["adimlar"] if a.get("ad", "").endswith(" ve mahya"))
    assert kap["p"].endswith(" Kubbede önce OSB'nin ve saçak sacının üstüne membran serin. Sonra kubbeyi shingle ile kaplayın.")
    assert kap["rows"][-2:] == [[None, "Kubbe üstü membran", "1 adet", "liste"], [None, "Kubbe antrasit shingle", "1 adet", "liste"]]


def test_kubbe_sacak_saci_ana_catininki(d, ek, kb):
    """Lokman 11:14:50 ("ana binada kullandığımız gibi saçak sacı var onuda unutma"), 13:59:19 ("ana çatıda kulandığın saçak sacını
    kullanacaksın böyle bir sac yok"), 14:09:43 ("… ana makaslarda saçak 30 kubbede 17 cm … birbir aynı sadece 17 cm"), 15:38:25 çizimi
    (tırnak aşağı, omeganın dudağına), kart 16:05:32 ("Doğru; uç alınla aynı hizada"), 20:59:35 ("tamam kubbe saçak sacının alnı OSB
    yide içine almalı"), eskiz r10'a 21:13:46 "evet böyle olsun". Kubbenin saçak sacı ana çatınınki: kesit kural kaydından (tırnak 3,
    alın 13, kıvrım 10); tırnak aşağı, saçak omegasının dış kanadının dış yüzünde; saçak altı tırnaktan alına; alın çatının ucunda
    (duvardan 17 cm), aşığı ve OSB'yi içine alır; kıvrım OSB'nin üstünde, membranın altında. Alın kubbede 12,7 cm (yan yüzlerde 12,5):
    saçak altından OSB'nin üstüne; kuralın alnı 13. Saçak payı listedeki satırdan (170 × 1500)."""
    from araclar.paket.rehber import ek as EKM
    SC = EKM._sacak_kurali()
    assert (SC["tirnak"], SC["alin"], SC["kivrim"]) == (3, 13, 10)
    assert EKM.kubbe_sacak_payi("170 × 1500") == 17.0
    for kotu in (None, "", "170", "170x1500", "L 1500"):
        with pytest.raises(ValueError, match="kubbe saçak sacının liste ölçüsü okunamadı"):
            EKM.kubbe_sacak_payi(kotu)
    ss = ek[SACAK]
    assert [(e["adim"], e["mat"]) for e in ss] == [(d["S"]["sacak"], "trim")] * 3
    assert {dict(e["satir"])["Profil"] for e in ss} == {"ana çatının saçak sacı: tırnak 3 → saçak altı 17 → alın 13 → tepeye doğru kıvrım 10"}
    assert {dict(e["satir"])["Tırnak"] for e in ss} == {"aşağı kıvrılır; saçak omegasının dış kanadının dış yüzünde, dudağın içinde"}
    assert [dict(e["satir"])["Alın"] for e in ss] == [f"aşığı ve OSB'yi içine alır; bu yüzde {a} cm (sacın alnı 13 cm)" for a in ("12,5", "12,7", "12,5")]
    assert {dict(e["satir"])["Kıvrım"] for e in ss} == {"OSB'nin üstüne yatar; membran ve shingle kıvrımı örter"}
    assert {dict(e["satir"])["Sıra"] for e in ss} == {"OSB'den sonra, membrandan önce takılır"}
    assert {dict(e["satir"])["Liste"] for e in ss} == {"Kubbe saçak sacı (antrasit) 170 × 1500 · 3 adet"}
    on = ss[1]["mesh"]                                                          # karşıdaki yüz: kesit x–z düzleminde
    v = on["v"]
    kutular = [[(v[i], v[i + 2]) for i in range(b * 24, b * 24 + 24, 3)] for b in range(4)]   # tırnak, saçak altı, alın, kıvrım
    aralik = lambda P: [round(c, 2) for c in (min(x for x, _ in P), max(x for x, _ in P), min(z for _, z in P), max(z for _, z in P))]   # noqa: E731
    x0, uc, hs = kb["dis"][1][0], kb["dis"][1][0] + 17.0, kb["duvar_cm"] + EKM.MAKAS_TABANI - 0.05
    ze, za, K = 211.25, 238.17, EKM.KUBBE_KATMAN
    yatay = uc - (kb["tepe"][0] + EKM.DER)
    egik = math.hypot(yatay, za - ze)
    osb_ustu = ze + (K["asik"] + K["osb"]) * egik / yatay                       # OSB'nin üst yüzü, çatının ucunda
    zt = osb_ustu + EKM.SAC * egik / yatay                                      # alnın üstü: OSB'nin üstündeki kıvrımın üst yüzü
    assert aralik(kutular[0]) == [round(x0 + 0.1, 2), round(x0 + 0.2, 2), round(hs - 3, 2), round(hs, 2)]          # tırnak: omeganın dış kanadının (0–0,1) dışında, 3 cm aşağı
    assert aralik(kutular[1]) == [round(x0 + 0.1, 2), round(uc + 0.1, 2), round(hs - 0.1, 2), round(hs, 2)]        # saçak altı: tırnaktan alına
    assert aralik(kutular[2]) == [round(uc, 2), round(uc + 0.1, 2), round(hs - 0.1, 2), round(zt, 2)]              # alın: çatının ucunda, yukarı
    assert round(zt - (hs - 0.1), 2) == 12.67                                   # alın 12,7 cm (eskiz r10; ana çatının sacı 13)
    assert hs - 0.1 < ze and osb_ustu < zt                                      # alın aşığı (211,25'ten) ve OSB'yi içine alır
    vo = ek[OSB][1]["mesh"]["v"]
    assert max(z for x, z in zip(vo[0::3], vo[2::3]) if x > uc - 0.02) == pytest.approx(osb_ustu, abs=0.011)   # OSB'nin üstü, çatının ucunda
    kv = aralik(kutular[3])
    assert kv[1] == round(uc, 2) and uc - kv[0] == pytest.approx(10.0 * yatay / egik, abs=0.011)                    # kıvrım: eğim boyunca 10 cm, tepeye doğru
    assert kv[2] == pytest.approx(osb_ustu, abs=0.011) and kv[3] == pytest.approx(zt + 10.0 * (za - ze) / egik, abs=0.011)   # kıvrımın altı OSB'nin üstünde (değer)
    alinlar = [max(e["mesh"]["v"][2 * 24 + 2:3 * 24:3]) - (hs - 0.1) for e in ss]
    assert alinlar == pytest.approx([12.5, 12.67, 12.5], abs=0.011)             # yan yüzlerin eğimi az: alın 12,5
    assert all(abs(a - SC["alin"]) <= EKM.KUBBE_ALIN_PAYI for a in alinlar)     # kuralın alnından (13) fark en çok 0,5
    assert _hacim(on) > 0 and all(_hacim(e["mesh"]) > 0 for e in ss)
    # dudağın içinde: tırnağın dış yüzü (duvardan 0,2 cm) omeganın dudağının ucundan (duvardan 1,3 cm) içeride
    assert x0 + 0.2 < x0 + EKM.OMEGA_DUDAK[1][0]
    sa = next(a for a in d["adimlar"] if a.get("ad") == "Saçak sacı")
    assert sa["p"].endswith(" Kubbenin saçağına da saçak sacı takın: 3 yüzde 3 parça. Biçimi ana çatının saçak sacıyla aynıdır; saçak altı 17 cm'dir. "
                            "Kubbede alın aşığı ve OSB'yi içine alır. Kıvrım OSB'nin üstüne yatar.")
    assert sa["rows"][-1] == [None, "Kubbe saçak sacı (antrasit) 170 × 1500", "3 adet", "liste"]


def test_kapama_kurali_baska_yon_yazarsa_kubbe_cizilmez(tmp_path, monkeypatch):
    """Kubbeli kapamanın kesiti kural tablosundan okunur (`kurallar/rehber/sac_parcalari.json › kubbeli_kapama`; Lokman, 4 Aralık 2026
    22:00:15 UTC: "kubbeli kapama doğru zaman içinde üretim bu parçayı saçak sacına çevirmiş sen yine orjinal halini rehbere sok sadece 150
    olan kısmı 170 yapacaksın"; eskize 5 Aralık 2026 08:24:01 UTC "onaylıyorum"). Tırnağının yönü yerleşim kuralından
    (`sacak_saci_yerlesimi › tirnak`: aşağı). Kayıtta tırnak yoksa ya da yönü başkaysa kubbe çizilmez: açık hata (K21; kendi yerleşimini
    uydurmaz). 5 Aralık 2026'ya kadar bu test kubbe saçak sacının kesitini sınıyordu (`test_sacak_kurali_baska_yon_yazarsa_kubbe_cizilmez`,
    `_sacak_kurali`; `docs/is_emirleri/BK-109.md`)."""
    from araclar.paket.rehber import ek as EKM
    from araclar.paket.rehber import sac_sozleri
    ks = sac_sozleri.parcalar()["kubbeli_kapama"]["deger"]
    asil = json.loads(EKM.YERLESIM.read_text(encoding="utf-8"))
    yol = tmp_path / "prefabrik.json"
    monkeypatch.setattr(EKM, "YERLESIM", yol)

    def yaz(tirnak):
        K = copy.deepcopy(asil)
        K["kurallar"]["sacak_saci_yerlesimi"].pop("tirnak", None)
        if tirnak is not None:
            K["kurallar"]["sacak_saci_yerlesimi"]["tirnak"] = {"deger": tirnak, "durum": "lokman"}
        yol.write_text(json.dumps(K, ensure_ascii=False), encoding="utf-8")

    yaz({"yon": "asagi", "yer": "saçak omegasının dış kanadının dış yüzü, dudağın içi"})
    assert EKM._kapama_kurali() == {"tirnak": ks["tirnak_mm"] / 10, "alin": ks["alin_mm"] / 10, "alin_payi": ks["alin_payi_mm"] / 10,
                                    "ust": ks["ust_mm"] / 10, "kivrim": ks["kivrim_mm"] / 10, "aci": ks["kivrim_derece"], "uc": ks["uc_mm"] / 10,
                                    "sac": ks["sac_mm"]}
    for tirnak in (None, {"yon": "yatay"}, {"yer": "saçak omegasının dış kanadının dış yüzü, dudağın içi"}):
        yaz(tirnak)
        with pytest.raises(ValueError, match="kubbeli kapama aşağı tırnakla çizilir"):
            EKM._kapama_kurali()


def test_sablonun_olculeri_ek_parcada_ayni():
    """Kubbenin çatısı şablonun (`sahne.js`) ölçülerini kullanır: aşığın kesiti, saçak omegasının dudağı, makasın tabanı, sac kalınlığı.
    Aynı sayı iki yerde durur (şablon JavaScript, ek parça Python); biri değişirse bu test kırılır."""
    from araclar.paket.rehber import ek as EKM
    js = SAHNE.read_text(encoding="utf-8")
    # Aşığın kesiti iki yerde de kural tablosundan (`asik.kesit_mm`) aynı hesapla okunur (4 Aralık 2026'ya kadar iki yerde yazılı sayıydı).
    from araclar.paket.rehber import sac_sozleri as SSM
    assert "const ASIK_EKSEN = ASIK.kesit_mm.map(([x, y]) => [x / 10, SAC / 2 + y / 10 * (1 - SAC / ASIK_YUK)]);" in js
    assert "const OMEGA_UP = thick(ASIK_EKSEN, SAC);" in js and "const ASIK = D.sac.asik, ASIK_YUK = ASIK.yukseklik_mm / 10" in js
    assert EKM.ASIK_KESIT == SSM.asik_ekseni() and EKM.ASIK_KESIT[0][0] == -EKM.ASIK_KESIT[-1][0]
    m = re.search(r"const HEEL = 10, CH = 4\.5, TB = H \+ ([\d.]+), SAC = ([\d.]+);", js)
    assert m and (float(m[1]), float(m[2])) == (EKM.MAKAS_TABANI, EKM.SAC) and EKM.OMEGA_SAC == EKM.SAC
    m = re.search(r"const sl = lc\(uD \+ SAC / 2, H - ([\d.]+), uD \+ ([\d.]+), H - ([\d.]+), m, SAC,", js)
    assert m and ((EKM.SAC / 2, -float(m[1])), (float(m[2]), -float(m[3]))) == EKM.OMEGA_DUDAK
    assert "const hs = TB - 0.05;" in js                                        # saçak altının üst yüzü (kubbede de makas tabanının 0,05 cm altı)


def _hacim(m):
    """Üçgen ağın işaretli hacmi (cm³): yüzler dışa bakıyorsa artı."""
    v, f = m["v"], m["f"]
    P = [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3)]
    t = 0.0
    for i in range(0, len(f), 3):
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = P[f[i]], P[f[i + 1]], P[f[i + 2]]
        t += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return t / 6


def test_yeni_parcalarin_yuzleri_disa_bakar(ek):
    """Sahne tek yüzlü malzeme kullanır; içe bakan yüz çizilmez. Kodun kurduğu her yeni ağın (kaplama, kubbe üstü H, saçak omegası,
    alçıpan) işaretli hacmi artıdır; kart modelinden gelen direklerinki gibi. Hacimler ölçüden: karşıdaki panonun kaplaması iki levha
    (125,5 × 203 cm − 105,2 × 170 cm boşluk) × 0,8 cm; H iki kanat levhası 5 × 0,2 × 50; alçıpan iç çokgenin alanı × 1,25 cm."""
    aglar = [e["kap"] for e in ek[PANO] + ek[UST]] + [e["mesh"] for e in ek[H] + ek[OMEGA] + ek[ALCIPAN] + ek[DIREK]]
    assert len(aglar) == 3 + 1 + 2 + 3 + 1 + 4 and all(_hacim(m) > 0 for m in aglar)
    assert _hacim(ek[PANO][1]["kap"]) == pytest.approx(2 * 0.8 * (125.5 * 203 - 105.2 * 170), rel=1e-3)
    assert [_hacim(e["mesh"]) for e in ek[H]] == [pytest.approx(2 * 5 * 0.2 * 50, rel=1e-6)] * 2
    ic_alan = (811.61 - 753.0) * ((319.47 - 76.75) + (260.86 - 135.36)) / 2    # iç çokgen yamuk: düz duvarda 242,72, karşıda 125,5, derinlik 58,61
    assert _hacim(ek[ALCIPAN][0]["mesh"]) == pytest.approx(ic_alan * 1.25, rel=1e-3)


def test_karkasli_kubbe_bilmedigi_evi_kurmaz():
    """Karkaslı kubbe yalnız sağ dış duvardaki kubbe için kurulur (63 m²): üstteki panonun kesimi ve omeganın uçları o duvara göre.
    Başka cephede, ya da İş Emri'ndeki kubbe penceresi üretim karkasının boşluğuna uymuyorsa rehber açık hatayla durur (K21)."""
    from motor import geometry as G
    from motor import ifc_uret
    from araclar.paket.rehber import ek as EKM
    try:
        HZ = ifc_uret.hazirla(json.loads(IE.read_text(encoding="utf-8")))
    finally:
        G.lento_ayarla({})
    FR = {f["cerceve"]: f for f in json.loads(URETIM.read_text(encoding="utf-8"))}
    kb = HZ["kubbeler"][0]
    ls = lambda ad: ad                                                          # noqa: E731
    assert len(EKM._kubbe_karkasli(HZ, copy.deepcopy(kb), FR, ls)[0]) == 3 + 1 + 2 + 3 + 1
    with pytest.raises(ValueError, match="yalnız sağ dış duvardaki kubbe için kurulur; bu evde kubbenin cephesi: sol"):
        EKM._kubbe_karkasli(HZ, dict(copy.deepcopy(kb), cephe="sol"), FR, ls)
    dar = copy.deepcopy(kb)
    dar["panolar"][0]["pencere"] = "40x120"
    with pytest.raises(ValueError, match=r"karkasın pencere boşluğu 592 × 1700 mm, İş Emri'ndeki kubbe penceresi 40x120 cm"):
        EKM._kubbe_karkasli(HZ, dar, FR, ls)


def test_kubbe_catisi_celisen_girdiyle_kurulmaz(kurulum, monkeypatch):
    """Kubbenin çatısı eksik ya da çelişen girdide sessizce yanlış çizmez; rehber açık hatayla durur (K21; BK-95 inceleme bulguları).
    - Saçak payı listedeki kubbe saçak sacı satırından okunur: satır yoksa ya da iki ölçü varsa okunamaz.
    - Kubbenin OSB'si "OSB ve nem bariyeri" adımında gelir: ana çatıda OSB yoksa o adım yoktur.
    - Aşık sırası yükleme listesinin saydığı kadardır (D-28 madde 1): iki sayı ayrılırsa rehber kurulmaz.
    - Tepeyi geçen aşık sırası çizilemez.
    - Karkasın her pencere boşluğuna kart modelinden bir pencere gelir: eksik pencereyle boşluk açık kalmaz."""
    from motor import geometry as G
    from motor import ifc_uret
    from motor import prefabrik_liste as LU
    from araclar.paket.rehber import ek as EKM
    from araclar.paket.rehber import veri
    kur, ie, S = kurulum["kur"], kurulum["ie"], kurulum["satirlar"]
    ks = [s for s in S if s["kalem"].startswith("Kubbe saçak sacı")]
    assert [(s["olcu"], s["adet"]) for s in ks] == [("170 × 1500", 3)]
    with pytest.raises(veri.Desteklenmiyor, match="kubbe saçak sacı satırından okunur; listede 0 ölçü var"):
        kur(satirlar_=[s for s in S if s not in ks])
    with pytest.raises(veri.Desteklenmiyor, match="listede 2 ölçü var: 170 × 1000, 170 × 1500"):
        kur(satirlar_=S + [dict(ks[0], olcu="170 × 1000")])
    osbsiz = copy.deepcopy(ie)
    osbsiz["ozellikler"]["Çatı Kaplaması"] = "Trapez Saç"
    with pytest.raises(veri.Desteklenmiyor, match="bu evin ana çatısında OSB yok, adım kurulmuyor"):
        kur(ie_=osbsiz)

    asil = LU._kubbe_catilari                                                   # liste yüzleri 60 cm uzun saysa: her yüzde 3 sıra
    with monkeypatch.context() as mp:
        mp.setattr(LU, "_kubbe_catilari", lambda plan, ie_: [dict(c, yuzler=[dict(y, egik_cm=y["egik_cm"] + 60) for y in c["yuzler"]])
                                                             for c in asil(plan, ie_)])
        with pytest.raises(veri.Desteklenmiyor, match=r"kubbede aşık sırası yüz yüz: rehber \[2, 2, 2\], yükleme listesi \[3, 3, 3\]"):
            kur()

    try:
        HZ = ifc_uret.hazirla(copy.deepcopy(ie))
    finally:
        G.lento_ayarla({})
    ls = lambda ad: ad                                                          # noqa: E731
    FR = {f["cerceve"]: f for f in json.loads(URETIM.read_text(encoding="utf-8"))}
    CO = EKM._kubbe_cati_olcusu(HZ["kubbeler"][0], FR, 17.0)
    ortak = LU._ortak                                                           # aralık 70 cm olsa: karşıdaki yüzde (eğik boy 72,8) 2. sıra tepeyi geçer
    with monkeypatch.context() as mp:
        mp.setattr(LU, "_ortak", lambda k, *a: 0.70 if a == ("asik", "aralik_m") else ortak(k, *a))
        with pytest.raises(ValueError, match="kubbe aşığının 2. sırası tepeyi geçiyor: karşıdaki yüzün eğik boyu 72.8 cm, sıra 70 cm'de"):
            EKM._kubbe_catisi(HZ["kubbeler"][0], ls, CO)
    assert len(EKM._kubbe_catisi(HZ["kubbeler"][0], ls, CO)) == 6 + 3 + 3 + 3 + 3   # kuralın aralığıyla (60 cm) kurulur

    ifc, kubbede = kurulum["kart"] / "TK-11_model.ifc", EKM._kubbede
    with monkeypatch.context() as mp:                                           # kart modelinde karşıdaki panonun penceresi yoksa
        mp.setattr(EKM, "_kubbede", lambda yol, ad, kb_: kubbede(yol, ad, kb_) and "105" not in ad)
        with pytest.raises(ValueError, match=r"3 boşluk, kart modelinde 2 kubbe penceresi \(eşleşen panolar: \[0, 2\]\)"):
            EKM.kubbe(HZ, ifc, ls, karkasli=True, sacak_saci_olcusu="170 × 1500")
    assert len(EKM.kubbe(HZ, ifc, ls, karkasli=True, sacak_saci_olcusu="170 × 1500")[0]) == 38   # değişmemiş girdiyle kurulur


@pytest.mark.parametrize("rehber, hata", [
    ({}, "boş ya da sözlük değil"),
    ([], "boş ya da sözlük değil"),
    ({"oda_sira": ODA_SIRASI}, "bilinmeyen anahtar: oda_sira"),
    ({"oda_sirasi": ODA_SIRASI[:-1]}, "evin odalarını birer kez yazmalı"),
    ({"oda_sirasi": ODA_SIRASI + ["HOL"]}, "evin odalarını birer kez yazmalı"),
    ({"oda_sirasi": ODA_SIRASI[:-1] + ["MUTFAK"]}, "evin odalarını birer kez yazmalı"),
    ({"oda_sirasi": "HOL"}, "evin odalarını birer kez yazmalı"),
    ({"kubbe": "kapli"}, "`rehber.kubbe` 'kapli'; bilinen değer: karkasli_pano"),
])
def test_rehber_anahtari_denetlenir(rehber, hata):
    """Bilinmeyen anahtar ya da değer, eksik, fazla ya da yabancı oda rehberi kurdurmaz (K21): yanlış yazılan anahtar sessizce
    düşmez. Kubbesiz evde `kubbe` da öyle. Anahtarsız İş Emri'nde hiçbir seçim yok (eski yol)."""
    from araclar.paket.rehber import veri
    with pytest.raises(veri.Desteklenmiyor, match=hata):
        veri.rehber_anahtarlari({"rehber": rehber}, sorted(ODA_SIRASI), True)
    with pytest.raises(veri.Desteklenmiyor, match="evde kubbe yok"):
        veri.rehber_anahtarlari({"rehber": {"kubbe": "karkasli_pano"}}, ODA_SIRASI, False)
    assert veri.rehber_anahtarlari({}, ODA_SIRASI, True) == {}
    tam = {"oda_sirasi": ODA_SIRASI, "kubbe": "karkasli_pano"}
    assert veri.rehber_anahtarlari({"rehber": tam}, sorted(ODA_SIRASI), True) == tam


def test_kubbe_dizilimin_geldigi_yandan_baslar():
    """Lokman 05:45:38: "salonun duvar panolarını nereden dizmeye başlıyorsan o taraftan doğru dizmeye başlayacaksın". Kubbe, odanın
    başlangıç köşesine yakın açılı panodan başlar; köşe öteki yandaysa sıra tersine döner. Kubbe, ilk açılı panonun dizilimdeki
    yerine bütün olarak girer; eksik parça rehberi kurdurmaz. Pencere dizilime girmez (Lokman 14:09:43: öteki pencerelerle takılır)."""
    from araclar.paket.rehber import veri
    KE = {k: [{"ad": k, "merkez": m}] for k, m in {"pano0": [30, 10], "pano1": [50, 50], "pano2": [30, 90], "direk1": [45, 25], "direk2": [45, 75],
                                                  "direk3": [5, 2], "direk4": [5, 98], "h0": [0, 0], "h2": [0, 100], "bant": [0, 50]}.items()}
    KE["pencere"] = [{"ad": "p0", "merkez": [30, 10]}]                           # dizilim bu anahtarı okumaz
    lst = [((0, y), 1, {"ad": f"duvar{y}"}) for y in (150, 120, 60, -20)]
    ad = lambda kose: [t[2]["ad"] for t in veri.kubbe_dizilimi(sorted(lst, key=lambda t: abs(t[0][1] - kose[1])), KE, kose)]   # noqa: E731
    assert ad((0, 150)) == ["duvar150", "duvar120", "direk4", "pano2", "direk2", "pano1", "direk1", "pano0", "direk3", "h2", "bant", "h0",
                            "duvar60", "duvar-20"]
    assert ad((0, -20)) == ["duvar-20", "direk3", "pano0", "direk1", "pano1", "direk2", "pano2", "direk4", "h0", "bant", "h2",
                            "duvar60", "duvar120", "duvar150"]
    with pytest.raises(veri.Desteklenmiyor, match="kubbenin parçası eksik: h2"):
        veri.kubbe_dizilimi(lst, {k: v for k, v in KE.items() if k != "h2"}, (0, 150))


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber denetimi: {iz.hazir()}")
def test_sahnede_kubbe(d, ek, tmp_path):
    """Sahnede (sayfanın izi): sayfa hatasız; 19 adım (BK-97: holün adımı kalktı) ve bitmiş bina, 454 parça: 27 Kasım'daki 429 + 4 direk +
    2 H + 3 saçak omegası + 1 alçıpan (BK-89: 439), kubbenin tek parça çatısı (3 yüz) yerine 6 aşık + 3 OSB + 3 saçak sacı + 3 membran +
    3 shingle (BK-95: 454). BK-97'de parça girmedi, çıkmadı; holden sonraki adımların numarası bir küçüldü. BK-99'da sayı aynı kaldı:
    verandanın saçağına 2 saçak sacı ve 1 standart dere girdi; kart modelinin kutu deresi ve 2 kısa inişi çıktı (saçak sacı adımı
    11 → 13, dere adımı 9 → 7). BK-100 (D-189): 20 adım, 462 parça. "Dere ve inişler"den sonra "Ters mahya" adımı girdi (17. adım,
    2 şerit); kaplama adımına (17 → 18) kırma hattının düz mahyası, 3 Z damlalık ve 2 mastik girdi (42 → 48); alın sacı ve doğrama
    adımlarının numarası bir büyüdü. Kubbenin membranı ve shingle'ı kaplama adımında yine en sonda, ardışık sırada.
    Karkaslı panoda kaplama çizilir (çubuklar ve kaplamanın üçgenleri). Kubbe makasında kesilmeyen çubuklar ve kesilen çubukların ağı
    birlikte çizilir. Salonun adımında kubbe art arda, penceresiz; adım yazısı uyarıyla başlar; saçak omegası adımının listesinde
    kubbe satırı. Kubbenin çatısı ve pencereleri kendi adımlarında, o adımın öteki parçalarından sonra, birer birer (sıra numaraları
    ardışık): aşık; OSB; saçak sacı; kaplama adımında önce membran, sonra shingle (eskiz r10)."""
    from araclar.paket.rehber import sayfa
    z = iz.al(sayfa.yaz(d, tmp_path / "rehber.html"), tmp_path / "iz.json")
    assert z["hatalar"] == [] and (z["N"], z["parca"], len(z["adimlar"])) == (20, 462, 21)
    S = d["S"]
    salon = next(r for r in d["rooms"] if r["ad"] == "Yaşama alanı")["step"]
    ad = lambda p: p["ad"]                                                      # noqa: E731
    kubbe = sorted((p for p in z["parts"] if p["s"] == salon and (ad(p) in (UST, DIREK, H) or ad(p).startswith((PANO, "PVC pencere")))), key=lambda p: p["o"])
    assert [ad(p) for p in kubbe] == KUBBE_DIZISI
    for p, e in zip([p for p in kubbe if ad(p).startswith(PANO) or ad(p) == UST], sorted(ek[PANO] + ek[UST], key=lambda e: e["sira"])):
        assert p["ad"] == e["ad"] and p["n"] == len(e["kap"]["f"]) + 24 * len(e["cubuk"])
    assert Counter(ad(p) for p in z["parts"] if p["s"] == S["omega"])[OMEGA] == 3
    assert Counter(ad(p) for p in z["parts"] if p["s"] == S["alcipan"])[ALCIPAN] == 1
    assert z["adimlar"][salon]["p"].startswith("DİKKAT: Kubbenin üstündeki 50 cm'lik panonun iki alt köşesini sahada açılı kesin.")
    assert "Saçak omegası · kubbe" in z["adimlar"][S["omega"]]["satirlar"] and "3 parça" in z["adimlar"][S["omega"]]["satirlar"]
    assert "if (e.kap) g.add(ekMesh(e.kap, mat('pdis', e.adim)));" in SAHNE.read_text(encoding="utf-8")
    assert Counter(p["s"] for p in z["parts"]) == {1: 17, 2: 30, 3: 13, 4: 21, 5: 44, 6: 3, 7: 33, 8: 17, 9: 31, 10: 47, 11: 33, 12: 7, 13: 60, 14: 11,
                                                   15: 13, 16: 7, 17: 2, 18: 48, 19: 12, 20: 13}
    # kubbenin çatısı ve pencereleri: adımın öteki parçalarından sonra, ardışık sırayla
    for adim, adlar in ((S["asik"], [ASIK] * 6), (S["sacak"], [SACAK] * 3), (S["kaplama"], [MEMBRAN] * 3 + [SHINGLE] * 3),
                        (S["dograma"], KUBBE_PENCERELERI)):
        ps = sorted((p for p in z["parts"] if p["s"] == adim), key=lambda p: p["o"])
        son = ps[-len(adlar):]
        assert [ad(p) for p in son] == adlar, adim
        assert [p["o"] for p in son] == [ps[-len(adlar) - 1]["o"] + 1 + i for i in range(len(adlar))], adim
    osb = sorted((p for p in z["parts"] if p["s"] == S["osb"] and "kubbe" in ad(p)), key=lambda p: p["o"])
    assert [(ad(p), p["o"]) for p in osb] == [(OSB, 0), (OSB, 1), (OSB, 2)]   # şablonun OSB'si sıralı oynatmada değil; membran bu adımda yok
    for adim, satir in ((S["asik"], "Aşık · kubbe"), (S["osb"], "Kubbe OSB 11 mm"), (S["sacak"], "Kubbe saçak sacı (antrasit)"),
                        (S["kaplama"], "Kubbe üstü membran"), (S["kaplama"], "Kubbe antrasit shingle")):
        assert satir in z["adimlar"][adim]["satirlar"], adim
    assert "Kubbe üstü membran" not in z["adimlar"][S["osb"]]["satirlar"]
    assert z["adimlar"][S["makas"]]["p"].startswith("DİKKAT: Kubbe makasının saçak hizasını geçen ucunu spiralle açılı kesin. ")
    mk = {e["ad"]: e for e in d["ek"] if e["ad"].startswith("Kubbe makası")}   # kesilmeyen çubuk kutu (24 köşe), kesilen çubuk ağ
    assert {ad(p): p["n"] for p in z["parts"] if p["s"] == S["makas"] and ad(p) in mk} == {a: len(e["mesh"]["f"]) + 24 * len(e["cubuk"]) for a, e in mk.items()}
