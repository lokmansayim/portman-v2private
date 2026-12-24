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

BK-109, D-200 (Lokman, 2, 3, 4 ve 5 Aralık 2026 UTC; rehberin bütününe onay 4 Aralık 2026 14:02:48 UTC "onaylıyorum" (on birinci
taslak) ve 5 Aralık 2026 09:20:15 UTC "hepsini onaylıyorum mühürle" (on dördüncü taslak, 468 parça)). Kubbenin parçaları sözleriyle ve sac
malzeme dosyasındaki kesitlerle değişti; bu dosyada 10 vaka yeni hâli bekler, 5 Aralık sabahı 2 vaka daha değişti (pencere kanadı,
kapama kuralı) (gerekçe `docs/is_emirleri/BK-109.md` › "Değişen test vakaları" ve "5 Aralık 2026 sabah"; ölçülerin hakemi
`test_bk109_sac_parcalari.py`, sayılar `kurallar/rehber/sac_parcalari.json`):
- 2 Aralık 17:27:48 "kubbenin üstünede damlalık geliyor"; 21:11:34 "bu doğru": kubbe çatısının düz duvara değdiği iki kenarda Z damlalık
  ve mastik (kaplama adımında, en sonda); kubbe 38 → 42 parça.
- 3 Aralık 05:08:17 "kubbenin üstüne yaprak shingle döşemelisin yani kubbenin üstünde OSB + Membran + Yaprak Shingle olmalı".
- 3 Aralık 05:09:50 "kubbenin pencereleri binanın pencerelerinden farklı gibi aynı pencereleri kullanacaksın": dıştan binili kasa.
- 3 Aralık 07:12:45 "kubbe panolarında iç kapama ve dış kapamalar var … açılı köye direğini içten ve dıştan kapatıyor"; 08:40:20 "kapama
  doğru ama açılı köyenin içi boş şöyle düşün 2 tane çektirme U'sunu açılı bir çekilde arkaya küçük 2 lama koyarak birbirine kaynatıyoruz".
- 3 Aralık 07:15:12 "H'lar mühendis çizimleri PDF'deki gibi değil"; 08:42:38: H'nın gövdesi ve tek kat kanadının ezmesi.
- 3 Aralık 21:31:07 "kubbe saçak omegasına ezme eklensin …"; 4 Aralık 12:08:56 "omega ezmesi 5 mm".
- 4 Aralık 05:09:45 "geriye kalan tümünü mühendis çizimine uy": kubbe saçak sacı dosyadaki kesitle (16 / 125 / 65 / 15 mm); aşık 96 × 35 mm,
  üst yüzünde 2 oluk; saçak omegasının dudağı 2 cm.
- 4 Aralık 14:43:07 ve 14:44:47 (onaydan sonra): 3'lü H standart H ve çektirme U'su; saçak omegasının yanındaki 2 tavan omegası çizilmez
  (469 → 467 parça).
- 4 Aralık 21:47:54 "1. Adım alt çerçeve kubbenin altınada geliyor"; 21:52:06 "ana makasın önüne gelen cumba makasının olduğu yerde
  betopan kaplama yapmıyoruz"; 21:57:18 "son adımda kubbenin öndeki pencere hareket etmiyor …": kubbenin altında 3 parça alt çerçeve,
  kalkanda 2 betopan parçası eksik, kubbe penceresinin kanadı açılır (467 → 468 parça).
- 4 Aralık 22:00:15 "kubbeli kapama doğru … sen yine orjinal halini rehbere sok sadece 150 olan kısmı 170 yapacaksın"; 22:03:07 "bu
  kıvrımın olduğu yere OSB biniyor"; 22:04:10 "kubbeli kapama önce her zamanki gibi aşığın üstüne geliyor onun üstünede OSB geliyor sonra
  ziftli membran sonra yaprak desen shingle"; eskize 5 Aralık 08:24:01 "onaylıyorum": kubbenin saçağında kubbe saçak sacı çizilmez,
  yerine kubbeli kapama gelir (aşık adımında); OSB kapamanın üstündedir.
- 5 Aralık 08:26:03 "kubbenin sağdaki ve soldaki pencereleri sabit ortadaki pencere açılıp kapanıyor": yan pencereler sabit cam.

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
from araclar.paket.rehber import sac_sozleri as SS  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"          # evin rehber girdisi: onaylı girdi + `rehber` anahtarı
IE_ONCEKI = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_cati.json"      # 27 Kasım'da onaylanan rehberin girdisi (D-160); değişmez
URETIM = KOK / "araclar" / "uretim" / "veri" / "kubbe.json"
ODA_SIRASI = ["YATAK ODASI 1", "BANYO", "YATAK ODASI 2", "YAŞAMA ALANI", "HOL"]   # evin odaları, 28 Kasım'daki adım sırasıyla (hol sonda)
ODA_ADIMLARI, ADIMSIZ_ODA = ODA_SIRASI[:-1], ODA_SIRASI[-1:]                    # BK-97: holün adımı yok (Lokman, 29 Kasım 2026 09:48:27 UTC)
PANO = "Karkaslı özel pencere panosu"
UST, DIREK, H, OMEGA, ALCIPAN = ("Kubbe özel pano 100 × 2500 × 500 · karkaslı", "Özel açılı köşe direği + kapaması", "Kubbe üstü H 100 × 100 × 500",
                                 "Saçak omegası · kubbe", "Kubbe tavanı alçıpanı")
ASIK, OSB, MEMBRAN = "Aşık (omega) · kubbe", "OSB 11 mm · kubbe", "Bitüm izolasyon · kubbe"   # BK-118 (D-213; Lokman, 6 Aralık 2026 19:22:09 UTC): membranın yerine siyah bitüm izolasyon, fırçayla sürülür
KAPAMA = "Kubbeli kapama"                           # kubbe saçak sacının yerine (Lokman, 4 Aralık 2026 22:00:15 UTC; eskize 5 Aralık 08:24:01 "onaylıyorum")
KAPAMA_LISTE = "Kubbe saçak sacı (antrasit)"        # yükleme listesi mühürlü: satırın adı değişmedi; kart ve adım yazısı bunu söyler
SHINGLE = "Yaprak shingle (antrasit) · kubbe"       # Lokman, 3 Aralık 2026 05:08:17 UTC (4 Aralık'a kadar "Shingle (antrasit) · kubbe")
DAMLA, MASTIK = "Z damlalık", "Silikonize mastik"   # kubbe çatısının düz duvara değdiği iki kenar (Lokman, 2 Aralık 2026 17:27:48 UTC)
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
            for ad in (PANO, UST, DIREK, H, OMEGA, ALCIPAN, "PVC pencere", ASIK, OSB, MEMBRAN, KAPAMA, SHINGLE, DAMLA, MASTIK)}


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
    assert set(rehber) == {"oda_sirasi", "adimsiz_oda", "kubbe", "makas", "mahal_sacagi", "cati_birlesimi", "adim", "surum", "bas_makas_omegasi", "sacak_saci", "ic_bas_makas_omegasi", "osb_kalkan_ucu", "alin_ucu", "kartsiz_parca", "ic_kapi", "kubbe_on_penceresi", "alin_kosesi", "ek_inis"}   # BK-164 (D-274): 5. ve 6. dere inişi; BK-157 (D-267): veranda köşesinde alın sacı
    assert rehber["kartsiz_parca"] == "var_olan_kart"   # BK-127 (D-222): Lokman 8 Aralık 2026 04:51:04 UTC kart "Evet, bağla"
    assert (rehber["sacak_saci"], rehber["ic_bas_makas_omegasi"], rehber["osb_kalkan_ucu"], rehber["alin_ucu"]) == ("omega_altinda", "yok", "tam", "catiya_gore")   # BK-125 (D-220): Lokman 7 Aralık 2026 19:24:59, 19:36:03 ve 20:34:28 UTC
    assert rehber["bas_makas_omegasi"] == "kulak_kesik"   # BK-123 (D-218): saçağa çıkan baş makas omegasında iç kulak kesik (Lokman kart 7 Aralık 2026 17:01:54 UTC)
    assert rehber["surum"] == "D-212"   # BK-117 (D-212): Lokman'ın 6 Aralık 2026 düzeltmeleri şimdilik yalnız bu evde; kart modeli de bu anahtarı okur (kulaksız H, veranda tavan omegası)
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
    fibercement. Açılı panolar 59/170, karşıdaki 105/170. Aralarında listeden 4 özel açılı köşe direği ve 2 kubbe üstü H.
    Açılı panoların penceresi sabit camdır (Lokman, 5 Aralık 2026 08:26:03 UTC: "kubbenin sağdaki ve soldaki pencereleri sabit ortadaki
    pencere açılıp kapanıyor"); 5 Aralık'a kadar kart "tek kanat" yazardı."""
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
    assert [dict(e["satir"])["Açıklık"] for e in ek[PANO]] == ["pencere 59/170 · sabit cam · alt kenar 13 cm", "pencere 105/170 · alt kenar 13 cm",
                                                              "pencere 59/170 · sabit cam · alt kenar 13 cm"]
    # kaplama pano gövdesinin boyunca (direkten direğe: karşıdaki pano 125,5 cm), 10 cm duvarın iki yüzünde 0,8 cm, 203 cm yüksek
    assert _kutu(ek[PANO][1]["kap"]) == [811.61, 135.36, 0, 821.61, 260.86, 203.0]
    assert sorted({round(v, 2) for v in ek[PANO][1]["kap"]["v"][0::3]}) == [811.61, 812.41, 820.81, 821.61]
    assert [_kutu(e["kap"])[:2] + _kutu(e["kap"])[3:5] for e in ek[PANO][::2]] == [[755.93, 72.61, 818.86, 135.54], [755.93, 260.68, 818.86, 323.61]]
    # köşe direği iki panonun arasında (kart modelinin çokgenleri motorun kubbesinden); iç ve dış kapama iki panonun yüzüne biner (Lokman,
    # 3 Aralık 2026 07:12:45, 08:40:20 UTC; kural tablosu `kubbe_kose_kapamasi`): direğin kutusu panonun ucundan `binis_cm` öteye, panonun
    # yüzünden iki sac kalınlığı dışarıya uzanır. 4 Aralık'a kadar kutu panonun bittiği yerde başlardı (ör. [811,61; 128,47; 821,61; 135,36]).
    KK = SS.parcalar()["kubbe_kose_kapamasi"]["deger"]
    dk = sorted([round(c, 2) for c in _kutu(e["mesh"])[:2] + _kutu(e["mesh"])[3:5]] for e in ek[DIREK])
    assert dk == [[752.6, 70.11, 765.05, 81.73], [752.6, 314.49, 765.05, 326.11], [809.56, 126.42, 822.01, 137.86], [809.56, 258.36, 822.01, 269.8]]
    assert (KK["binis_cm"], KK["sac_cm"]) == (2.5, 0.2)
    assert dk[2][3] == pytest.approx(135.36 + KK["binis_cm"], abs=0.011) and dk[3][1] == pytest.approx(260.86 - KK["binis_cm"], abs=0.011)   # karşıdaki panoya biniş
    assert dk[2][2] == pytest.approx(821.61 + 2 * KK["sac_cm"], abs=0.011) and dk[0][0] == pytest.approx(753.0 - 2 * KK["sac_cm"], abs=0.011)   # panonun dış ve iç yüzünden dışarıda
    assert dk[0][1] == pytest.approx(72.61 - KK["binis_cm"], abs=0.011) and dk[1][3] == pytest.approx(323.61 + KK["binis_cm"], abs=0.011)   # düz duvara biniş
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
    kenarında. İkisinin de listede satırı yok: parça kartı bunu yazar (liste mühürlü; dokunulmadı).
    BK-109: ayak 2 cm, dudak 2 cm (sac malzeme dosyası; Lokman, 4 Aralık 2026 05:09:45 UTC); ayağın ucunda 5 mm, dudağın ucunda 4 mm ezme
    (3 Aralık 2026 21:31:07 UTC "kubbe saçak omegasına ezme eklensin …"; 4 Aralık 12:08:56 UTC "omega ezmesi 5 mm"). Sayılar kural
    tablosundan (`omega_uclari`, `duvar_omegasi_100`)."""
    S = d["S"]
    assert [(e["adim"], e["mat"]) for e in ek[OMEGA]] == [(S["omega"], "frame")] * 3
    assert [dict(e["satir"])["Bu parça"] for e in ek[OMEGA]] == [f"kubbede {y} panonun üstünde; kubbe saçağı buna oturur"
                                                                for y in ("soldaki açılı", "karşıdaki", "sağdaki açılı")]
    assert {dict(e["satir"])["Kesit"] for e in ek[OMEGA]} == {"üst 10 cm, iki yanda 3 cm kanat, içte 2 cm ayak; dış kanadın ucunda yukarı ve dışa eğik 2 cm dudak; "
                                                           "ayağın ucunda 5 mm ezme, dudağın ucunda 4 mm ezme; sac 1 mm"}
    for e in ek[OMEGA]:
        k = _kutu(e["mesh"])
        assert (k[2], k[5]) == (199.9, 203.1) and k[0] >= 763.0 - 0.1          # iç ayak 200'de, üst 203'te; düz duvarın dış yüzünde biter
        assert dict(e["satir"])["Liste"] == "listede satırı yok"
    # dış kanat duvarın dış yüzünde (821,61–821,71); dudak kanadın ucundan (duvar üstünün 3 cm altı) 2 cm yükselir: 4,65 mm dışa, 19,45 mm
    # yukarı (kural tablosu `omega_uclari`; 4 Aralık'a kadar 1,3 cm dışa, 0,6 cm alta). Ucunda ezme: sac 4 mm içe katlanır. İçteki ayağın
    # (2 cm) ucunda 5 mm ezme, ayağın üstünde.
    from araclar.paket.rehber import ek as EKM
    (d0, h0), (d1, h1) = EKM.OMEGA_DUDAK
    U_ = SS.parcalar()["omega_uclari"]["deger"]
    assert ((d0, h0), (d1, h1)) == ((0.05, -3.0), (round(0.05 + U_["sacak_dudagi_disa_mm"] / 10, 3), round(-3.0 + U_["sacak_dudagi_yukari_mm"] / 10, 3)))
    assert (EKM.OMEGA_AYAK, EKM.OMEGA_DUDAK_BOY, EKM.OMEGA_AYAK_EZME, EKM.OMEGA_DUDAK_EZME) == (2.0, 2.0, 0.5, 0.4)
    boy = math.hypot(d1 - d0, h1 - h0)
    assert boy == pytest.approx(EKM.OMEGA_DUDAK_BOY, abs=0.001)
    ux, uz = (d1 - d0) / boy, (h1 - h0) / boy                                   # dudağın yönü; (uz, −ux) dışa bakan normali
    assert max(_kutu(e["mesh"])[3] for e in ek[OMEGA]) == pytest.approx(821.61 + d1 + 0.05 * uz, abs=0.011)
    on = ek[OMEGA][1]["mesh"]["v"]                                              # karşıdaki panonun omegası: dudağın ve ayak ezmesinin kesiti (dışa, duvar üstünden)
    dudak = sorted({(round(x - 821.61, 2), round(z - 203.0, 2)) for x, z in zip(on[0::3], on[2::3]) if round(z, 2) not in (199.9, 200.0, 203.0, 203.1)})
    ic = (d1 - 0.05 * uz, h1 + 0.05 * ux)                                       # dudağın ucu, sacın iç yüzü
    ez = EKM.OMEGA_DUDAK_EZME
    beklenen = [(d0 - 0.05 * uz, h0 + 0.05 * ux), (d0 + 0.05 * uz, h0 - 0.05 * ux), ic, (d1 + 0.05 * uz, h1 - 0.05 * ux),          # 1 mm sac: kök ve uç
                (ic[0] - 0.1 * uz, ic[1] + 0.1 * ux), (ic[0] - ez * ux, ic[1] - ez * uz), (ic[0] - 0.1 * uz - ez * ux, ic[1] + 0.1 * ux - ez * uz),   # dudağın ezmesi: içe ikinci kat, 4 mm
                (-10.0 - EKM.OMEGA_AYAK, -2.9), (-10.0 - EKM.OMEGA_AYAK + EKM.OMEGA_AYAK_EZME, -2.9)]                              # ayağın ezmesi: ayağın üstünde, uçtan 5 mm
    assert len(dudak) == len(beklenen) == 9
    for b in beklenen:
        assert min(math.dist(b, q) for q in dudak) < 0.011, b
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
    modeli 30 cm çizer). Pencere karkasın boşluğunda: 13–183 cm; kaplamadaki boşluk aynı yerde.
    BK-109 (Lokman, 3 Aralık 2026 05:09:50 UTC: "kubbenin pencereleri binanın pencerelerinden farklı gibi aynı pencereleri kullanacaksın"):
    binanın penceresindeki dıştan binili kasa kubbede de var; kasanın kanadı boşluğun çevresine 2,5 cm biner (`PENCERE_KASA`). Pencerenin
    kutusu boşluktan `binme` kadar taşar: 10,5–185,5 cm. Kart ve boşluk yine 13 cm yazar."""
    from araclar.paket.rehber import ek as EKM
    fr = {f["cerceve"]: f for f in json.loads(URETIM.read_text(encoding="utf-8"))}
    bosluk = [EKM._pencere_boslugu(fr[a]) for a in ("KUBBE-DUVAR1", "KUBBE-DUVAR2", "KUBBE-DUVAR3")]
    assert bosluk == [pytest.approx(b, abs=0.001) for b in ((10.8, 70.0, 13.0, 183.0), (10.897, 116.097, 13.0, 183.0), (10.8, 70.0, 13.0, 183.0))]
    assert [round(b[1] - b[0], 1) for b in bosluk] == [59.2, 105.2, 59.2]      # 59/170 ve 105/170 pencerenin boşluğu
    dis = [EKM._cerceve_dis_olcusu(fr[a]) for a in ("KUBBE-DUVAR1", "KUBBE-DUVAR2", "KUBBE-DUVAR4")]   # karkasın gerçek dış ölçüsü
    assert dis == [pytest.approx(b, abs=0.001) for b in ((0.0, 80.8, 0.0, 203.0), (0.0, 126.993, 0.0, 203.0), (0.0, 250.0, 0.0, 50.0))]
    pen = ek["PVC pencere"]
    BN = EKM.PENCERE_KASA["binme"]
    assert EKM.PENCERE_KASA == {"binme": 2.5, "ic": 2.5, "kanat": 0.6, "yanak": 0.2}
    assert len(pen) == 3 and all(_kutu(e["mesh"])[2::3] == [13.0 - BN, 183.0 + BN] for e in pen if "mesh" in e)
    bp = [e["bina_penceresi"]["aciklik"] for e in pen if "bina_penceresi" in e]    # BK-149, D-256: ön pencere binanın pencere kodundan; veri boşluğu taşır
    assert [(a["s"], a["top"], round(a["a1"] - a["a0"], 1)) for a in bp] == [(13.0, 183.0, 105.2)]   # kasa sahnede biner (`test_rehber_pencere_duzeni.py`)
    assert all(dict(e["satir"])["Bu parça"].endswith(" · alt kenar 13 cm") for e in pen)
    for e in ek[PANO]:                                                          # kaplamada boşluğun altı 13, üstü 183
        assert {13.0, 183.0} <= {round(z, 2) for z in e["kap"]["v"][2::3]}


def test_kubbe_pencereleri_son_adimda(d, ek):
    """Lokman 10:42:51 ("pencereleride kaplamışsın …"), 14:09:43 ("pencereler aynen diğer pencereler ile birlikte takılır"); kart 16:13:12.
    Kubbenin üç penceresi öteki pencereler gibi çerçeve ve camla çizilir; "Kapı ve pencereler" adımında, o adımın parçalarından sonra,
    panoların sırasıyla gelir (sağdaki açılı, karşıdaki, soldaki açılı). Salonun adımında pencere yok: karkasın boşluğu açık durur.
    BK-109 (Lokman, 3 Aralık 2026 05:09:50, 05:11:06 UTC): kasa binanın penceresindeki gibi dıştan binili. Kasanın kanadı panonun dış
    yüzünde durur (yanak 0,2 + kanat 0,6 cm dışarıda) ve boşluğun iki yanına 2,5 cm biner."""
    from araclar.paket.rehber import ek as EKM
    KS = EKM.PENCERE_KASA
    tasma = KS["yanak"] + KS["kanat"]
    pen = ek["PVC pencere"]
    salon = next(r for r in d["rooms"] if r["ad"] == "Yaşama alanı")["step"]
    assert [(e["ad"], e["adim"], e["sirali"]) for e in pen] == [(ad, d["S"]["dograma"], "sonda") for ad in KUBBE_PENCERELERI]
    assert not [e for e in d["ek"] if e["adim"] == salon and "pencere" in e["ad"].lower() and not e["ad"].startswith(PANO)]
    assert [dict(e["satir"])["Yer"] for e in pen] == [f"kubbede, dışarıdan bakınca {y} panonun boşluğunda" for y in ("sağdaki açılı", "karşıdaki", "soldaki açılı")]
    ym = lambda e: sum(e["mesh"]["v"][1::3]) / len(e["mesh"]["v"][1::3]) if "mesh" in e else (e["bina_penceresi"]["aciklik"]["a0"] + e["bina_penceresi"]["aciklik"]["a1"]) / 2   # noqa: E731
    assert ym(pen[0]) > ym(pen[1]) > ym(pen[2])                                  # panoların sırası (sağdaki açılı pano planda y'si büyük olan)
    for e, pano in zip(pen, sorted(ek[PANO], key=lambda e: e["sira"])):
        if "bina_penceresi" in e:                                               # BK-149, D-256: ön pencereyi sahne binanın pencere koduyla kurar; veride gövde yok
            continue
        k, c, kp = _kutu(e["mesh"]), _kutu(e["cam"]), _kutu(pano["kap"])
        assert e["mat"] == "pvc" and e["cam"]["f"] and _hacim(e["mesh"]) > 0 and _hacim(e["cam"]) > 0
        assert all(k[i] <= c[i] for i in range(3)) and all(c[i] <= k[i] for i in range(3, 6))            # cam çerçevenin içinde
        assert all(kp[i] - 0.01 <= k[i] for i in range(2)) and all(k[i] <= kp[i] + tasma + 0.01 for i in range(3, 5))   # çerçeve panonun içinde; dışa yalnız kasanın kanadı taşar
    # karşıdaki pencere (105/170): kasa boşluğun eninde (105,2 cm) ve iki yanda 2,5 cm binili; kör kasa 7 cm derin, duvarın ortasında; iki göz
    # (orta kayıt), cam 3 parça. Derinlik: panonun dış yüzünden 0,8 cm dışarıdan, açılır kanadın iç yüzüne (5 + 0,6 + 3,25 = 8,85 cm).
    # BK-149, D-256 (Lokman, 19 Aralık 2026 06:03:36 UTC: "farklı bir koddan üretme aynı koddan üretilsin"): bu ölçüler artık sahnede, binanın
    # pencere kodunun kurduğu gövdede ölçülür (`test_rehber_pencere_duzeni.py::test_63m2_kubbe_on_penceresi_sahnede`); veri panoyu ve boşluğu taşır.
    b, kp = pen[1]["bina_penceresi"], _kutu(sorted(ek[PANO], key=lambda e: e["sira"])[1]["kap"])
    assert (round(b["aciklik"]["a1"] - b["aciklik"]["a0"], 1), round(105.2 + 2 * KS["binme"], 1), round(8.85 + tasma, 2)) == (105.2, 110.2, 9.65)
    assert b["pano"]["rect"][2] == pytest.approx(kp[3], abs=0.011) and b["pano"]["out"] == 1   # panonun dış yüzü kaplamanın dış yüzü
    assert "mesh" not in pen[1] and len(pen[0]["cam"]["v"]) // 24 == 1 and len(pen[2]["cam"]["v"]) // 24 == 1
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
    assert ["kanat" in e for e in pen] == [False, False, False] and ["bina_penceresi" in e for e in pen] == [False, True, False]
    # BK-149, D-256: 63 m² evde ön pencerenin kanadını sahne binanın pencere koduyla kurar ve döndürür (`pencereKur`; kanadın içe döndüğünü
    # `test_rehber_pencere_duzeni.py::test_63m2_kubbe_on_penceresi_sahnede` sahnede ölçer). Hazır gövdeli kanat (`e.kanat`) anahtarsız evde durur.
    assert dict(pen[1]["satir"])["Kanat"] == "bir yanı açılır kanat, öteki yanı sabit cam"
    ic = (kb["taban"][0] - 100, (kb["taban"][1] + kb["taban"][3]) / 2)          # binanın içinde bir nokta (`ek.py`: kb_ic)
    for e in pen:
        if "bina_penceresi" in e:
            continue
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
    parçalar (kubbenin saçak omegası ve tavan alçıpanı) sıralı oynatmada değil; kart modelinin deresi BK-99'da çıktı.
    BK-109 (Lokman, 2 Aralık 2026 17:27:48 UTC: "kubbenin üstünede damlalık geliyor"): kubbenin 2 Z damlalığı ve 2 mastiği de kaplama
    adımında, `sirali: "sonda"`. Kubbeli kapama (3 parça) aşık adımında, aşıklardan sonra, `sirali: "sonda"` (5 Aralık 2026'ya kadar
    kubbe saçak sacı saçak sacı adımındaydı)."""
    salon = next(r for r in d["rooms"] if r["ad"] == "Yaşama alanı")["step"]
    dizi = [e for v in (ek[PANO], ek[UST], ek[DIREK], ek[H]) for e in v]
    assert len(dizi) == 10 and all(e["adim"] == salon and e["sirali"] is True for e in dizi)
    sonda = [e for ad in (ASIK, OSB, MEMBRAN, KAPAMA, SHINGLE, "PVC pencere", DAMLA, MASTIK) for e in ek[ad]]
    assert len(sonda) == 6 + 3 + 3 + 3 + 3 + 3 + 2 + 2 and all(e["sirali"] == "sonda" for e in sonda)
    assert [(e["ad"], e["adim"]) for e in ek[DAMLA] + ek[MASTIK]] == [(DAMLA, d["S"]["kaplama"])] * 2 + [(MASTIK, d["S"]["kaplama"])] * 2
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
    tepesinde (238,17; D-54 ve motor 238). Yan yüzlerin levhası düz duvardaki makasın üstünü de örter (düz duvarın dış yüzüne kadar).
    BK-109: kaplama yaprak shingle (Lokman, 3 Aralık 2026 05:08:17 UTC: "kubbenin üstüne yaprak shingle döşemelisin yani kubbenin üstünde
    OSB + Membran + Yaprak Shingle olmalı"): membranın üstünde zemin levhası (kalınlığın yarısı), onun üstünde altıgen yapraklar. Aşık
    sac malzeme dosyasındaki kesitle (96 × 35 mm, üst yüzünde 2 oluk; 4 Aralık 2026 05:09:45, 12:15:00 UTC): kesit 26 noktalı, yarı eni
    4,8 cm (önce 4,35), yüksekliği 3,5 cm (önce 3); üstündeki katmanlar 5 mm yukarıda.
    Kubbeli kapama (Lokman, 4 Aralık 2026 22:04:10 UTC: "kubbeli kapama önce her zamanki gibi aşığın üstüne geliyor onun üstünede OSB
    geliyor sonra ziftli membran sonra yaprak desen shingle"): sıra aşık, kubbeli kapama, OSB, membran, yaprak shingle. OSB kapamanın üst
    şeridinin üstündedir (aşığın üstünden 1 mm yukarıda); membranın ve shingle'ın kotu aynı kaldı. Membran OSB'nin üstüne serilir."""
    from araclar.paket.rehber import ek as EKM
    S = d["S"]
    assert not [e for e in d["ek"] if e["ad"].startswith("Kubbe çatısı")]
    assert Counter((e["ad"].split(" · K-MKS")[0], e["adim"]) for e in d["ek"] if e["ad"].startswith("Kubbe makası")) == {("Kubbe makası", S["makas"]): 3}
    assert [(ad, len(ek[ad]), {e["adim"] for e in ek[ad]}, {e["mat"] for e in ek[ad]}) for ad in (ASIK, OSB, MEMBRAN, SHINGLE)] == [
        (ASIK, 6, {S["asik"]}, {"asik"}), (OSB, 3, {S["osb"]}, {"osb"}), (MEMBRAN, 3, {S["kaplama"]}, {"bitum"}), (SHINGLE, 3, {S["kaplama"]}, {"shingle"})]
    assert {e["zemin_mat"] for e in ek[SHINGLE]} == {"golge"}
    assert {dict(e["satir"])["Desen"] for e in ek[SHINGLE]} == {"altıgen yaprak; her sıra yarım yaprak kaydırılır (Lokman, 3.12.2026). Yaprak ölçüsü gösterimdir (varsayım)"}
    assert S["asik"] < S["osb"] < S["kaplama"]                                  # sıra: aşık ve kubbeli kapama, OSB, membran ve shingle
    assert {e["adim"] for e in ek[KAPAMA]} == {S["asik"]} and max(e["sira"] for e in ek[ASIK]) <= min(e["sira"] for e in ek[KAPAMA])
    adlar = ["soldaki", "karşıdaki", "sağdaki"]                                # motorun yüz sırası (pano sırası)
    assert [dict(e["satir"])["Bu parça"] for e in ek[ASIK]] == [f"kubbe, {y} yüz, {n}. sıra" for y in adlar for n in (1, 2)]
    assert [dict(e["satir"])["Sıra yeri"] for e in ek[ASIK]] == ["saçakta; dış kulağı makasın ucuyla sıfır", "saçaktan eğim boyunca 60 cm yukarıda"] * 3
    for ad, liste in ((ASIK, "Aşık L 4200 · 41 adet"), (OSB, "Kubbe OSB 11 mm 1220 × 2440 · 1 adet"), (MEMBRAN, "Kubbe üstü membran · 1 adet"),
                      (SHINGLE, "Kubbe antrasit shingle · 1 adet")):
        assert all(dict(e["satir"])["Liste"].startswith(liste) for e in ek[ad]), ad
    assert {dict(e["satir"])["Bu parça"].split(" · ")[1] for e in ek[MEMBRAN]} == {"OSB'nin üstüne fırçayla sürülür, siyah"}   # BK-118 (D-213)
    assert {dict(e["satir"])["Oturma"] for e in ek[OSB]} == {"kubbe aşıklarının ve kubbeli kapamanın üstüne vidalanır"}
    # çatının ucu: duvarın dış yüzü + 17 (motorun saçağı 18,5); kotlar üretim makasından (motorun kubbesi 213 ve 238 yazar)
    assert (kb["sacak_kotu"], kb["tepe_kotu"], kb["duvar_cm"]) == (213.0, 238.0, 203.0)
    x_duvar, x_sacak = kb["dis"][1][0], kb["sacak"][1][0]
    assert (x_duvar, round(x_sacak - x_duvar, 2)) == (821.61, 18.5)
    uc, ze, za, tepe = x_duvar + 17.0, 211.25, 238.17, (kb["tepe"][0] + EKM.DER, kb["tepe"][1])   # tepe: düz duvardaki makasın dış yüzünde (771)
    yatay = uc - tepe[0]
    egik = math.hypot(yatay, za - ze)
    cos = yatay / egik
    K = EKM.KUBBE_KATMAN
    assert K == {"asik": SS.parcalar()["asik"]["deger"]["yukseklik_mm"] / 10, "osb": 1.1, "membran": 0.05, "shingle": 0.4} and K["asik"] == 3.5
    alt = {OSB: K["asik"] + EKM.SAC, MEMBRAN: K["asik"] + EKM.SAC + K["osb"], SHINGLE: K["asik"] + EKM.SAC + K["osb"] + K["membran"]}   # OSB kapamanın üst şeridinin üstünde; membran OSB'nin üstünde
    kal = {OSB: K["osb"], MEMBRAN: K["membran"], SHINGLE: K["shingle"] / 2}     # yaprak shingle'da levha zemindir: kalınlığın yarısı
    # BK-117 (D-212): ikinci sıra aşık makasın sırtının 1 cm üstünde (yüzeyden 2,2 cm; Lokman 6 Aralık 2026 11:10:01 UTC, 03d resmi; 11:17:11
    # "aşıklar tamam"). Aşığın üstündeki katmanlar (kart 10:37:00 UTC "OSB aşığın üstüne otursun") saçakta kapamanın üstünde kalır, tepede
    # `ortu` kadar yükselir. Örtü ve damlalık tepeye, makasa kadar çıkar; baş makas omegasının çıkıntısına geldiği yer kertilir (11:16:33
    # "burayı makasa kadar çıkarman gerekiyor"; 11:18:12 "tam makasa geldiği yeri kert spirel ile kesiliyormuş gibi düşün").
    assert EKM.KUBBE_ASIK_PAYI == 2.2
    ortu = (EKM.KUBBE_ASIK_PAYI + 0.05) / (60.0 / 103.6 - 2.0 / egik)             # aşık aralığı 60 cm, en uzun eğik boy 103,6, en kısa `egik`
    assert ortu == pytest.approx(4.08, abs=0.02)
    zk = za + ortu
    kert = {"p": [763.0, kb["tepe"][1]], "o": [1.0, 0.0], "d": 1.65, "z": 250.0 - 3.1 - 0.1}   # duvarın dış yüzünden 1,65 cm (omeganın çıkıntısı 1,6), omeganın altından yukarısı
    kertli = [e for e in d["ek"] if "kert" in e]
    assert sorted(e["ad"] for e in kertli) == sorted([OSB] * 3 + [MEMBRAN] * 3 + [SHINGLE] * 3 + ["Z damlalık"] * 2 + ["Silikonize mastik"] * 2)
    for e in kertli:
        assert e["kert"]["o"] == kert["o"] and (e["kert"]["d"], e["kert"]["z"]) == (kert["d"], kert["z"])
        assert e["kert"]["p"] == pytest.approx(kert["p"], abs=0.011)
    for ad in (OSB, MEMBRAN, SHINGLE):
        for k, e in enumerate(ek[ad]):
            levha = e["zemin"] if ad == SHINGLE else e["mesh"]
            v = levha["v"]
            P = [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3)]
            assert len(P) == (6 if k == 1 else 12) and _hacim(levha) > 0         # yan yüzde düz duvardaki makasın üstündeki dar üçgen de var
            assert max(q[0] for q in P) == pytest.approx(uc, abs=0.011)                                                              # uçta 17 cm
            assert min(q[0] for q in P) == pytest.approx(tepe[0] if k == 1 else 763.0, abs=0.011)                                    # karşıdaki yüz tepede, yan yüz düz duvarın dış yüzünde biter
            assert sorted({(q[0], q[1]) for q in P if (q[0], q[1]) == pytest.approx(tepe, abs=0.011)}) != []                          # üçgenin ucu tepede
            if k == 1:                                                          # karşıdaki yüz: eğim 26,92 / 67,61
                zs = sorted({q[2] for q in P})
                assert zs == pytest.approx([ze + alt[ad] / cos, ze + (alt[ad] + kal[ad]) / cos, zk + alt[ad] / cos, zk + (alt[ad] + kal[ad]) / cos], abs=0.02)
    # yapraklar zeminin üstünde, yüzün içinde: karşıdaki yüzde tepeden saçak ucuna; en üst nokta tepede, kalınlığın tamamında
    yp = ek[SHINGLE][1]["mesh"]["v"]
    assert _hacim(ek[SHINGLE][1]["mesh"]) > 0 and min(yp[0::3]) >= tepe[0] - 0.011 and max(yp[0::3]) <= uc + 0.011
    assert max(yp[2::3]) == pytest.approx(zk + (alt[SHINGLE] + K["shingle"]) / cos, abs=0.02)
    assert min(yp[2::3]) >= ze + (alt[SHINGLE] + K["shingle"] / 2) / cos - 0.011
    # aşık: saçaktaki sıranın dış kulağı çatının ucunda (makasın ucuyla sıfır); ikinci sıra eğim boyunca 60 cm yukarıda; sıranın uçları yüzün kenarlarında
    on1, on2 = ek[ASIK][2], ek[ASIK][3]
    assert _kutu(on1["mesh"])[3] == pytest.approx(uc + 0.1 * (za - ze) / egik, abs=0.011)   # dış kulağın dış kenarı çatının ucunda (1 mm sac, eğime dik)
    assert min(z for z in on1["mesh"]["v"][2::3]) == pytest.approx(ze, abs=0.011)           # aşık makasın üstüne oturur
    eksen2 = (_kutu(on2["mesh"])[0] + _kutu(on2["mesh"])[3]) / 2                # iki kulağın dış kenarlarının ortası
    # BK-117 (D-212) hata 3: ikinci sıra bütün yüzlerde aynı kotta: en uzun yüzde (yan yüz, eğik boy 103,6 cm) saçaktan 60 cm yukarıda;
    # karşıdaki yüzde aynı oranda (60 / 103,6). Uçlar kubbe makasının eksenine 4 cm kayar (köşe doğrusuna dik, yan yüze doğru).
    taban = (kb["dis"][2][1] - kb["dis"][1][1]) + 2 * 17.0 * math.tan(math.radians(22.5))
    EG = 103.6                                                                  # yan yüzün eğik boyu (cm)
    kay_x = 4.0 * (taban / 2) / math.hypot(yatay, taban / 2)
    assert uc - eksen2 == pytest.approx(60.0 * yatay / EG + kay_x, abs=0.1)
    boy1, boy2 = (_kutu(e["mesh"])[4] - _kutu(e["mesh"])[1] for e in (on1, on2))
    yari_en = -EKM.ASIK_KESIT[0][0]                                              # kesitin yarı eni (taban 96 mm: 4,8 cm)
    assert (len(EKM.ASIK_KESIT), yari_en, EKM.ASIK_YAZI) == (26, 4.8, "96 × 35 mm, üst 35, sac 0,8 mm")
    assert boy1 == pytest.approx(taban, abs=0.05) and boy2 == pytest.approx(taban * (1 - 60.0 / EG + yari_en / egik) + 2 * 4.0 * yatay / math.hypot(yatay, taban / 2), abs=0.6)
    assert all(_hacim(e["mesh"]) > 0 and len(e["mesh"]["v"]) == (len(EKM.ASIK_KESIT) - 1) * 8 * 3 for e in ek[ASIK])   # kesitin 25 kolu (2 oluk dahil), her biri sac kalınlığında
    # adım yazıları ve satırları
    AD = {a["ad"]: a for a in d["adimlar"] if "ad" in a}
    assert AD["Aşıklar"]["p"].endswith(" Kubbenin makaslarının üstüne de aşık vidalayın: 3 yüzde 6 sıra. Her yüzde ilk sıra saçakta, sonraki sıra 60 cm yukarıda."
                                       " Sonra kubbenin saçağına kubbeli kapama takın: 3 yüzde 3 parça. Kapama saçaktaki aşığın üstüne oturur. "
                                       "Saçak altı 17 cm'dir. Yükleme listesinde bu parçanın adı kubbe saçak sacıdır.")
    assert AD["Aşıklar"]["rows"][-3:] == [[None, "Aşık · kubbe", "6 sıra", "model"], [None, "Kubbeli kapama", "3 parça", "model"],
                                          [None, "Kubbe saçak sacı (antrasit) 170 × 1500", "3 adet", "liste"]]
    assert AD["OSB ve nem bariyeri"]["p"].endswith(" Kubbede OSB'yi aşıkların ve kubbeli kapamanın üstüne vidalayın. Kubbenin bitüm izolasyonu kaplama adımında sürülür.")   # BK-118 (D-213)
    assert AD["OSB ve nem bariyeri"]["rows"][-1] == [None, "Kubbe OSB 11 mm 1220 × 2440", "1 adet", "liste"]
    assert not [r for r in AD["OSB ve nem bariyeri"]["rows"] if "membran" in str(r[1]).lower()]
    kap = next(a for a in d["adimlar"] if a.get("ad", "").endswith(" ve mahya"))
    assert kap["p"].endswith(" Kubbede önce OSB'nin üstüne fırçayla siyah bitüm izolasyon sürün. Sonra kubbeyi yaprak shingle ile kaplayın.")
    assert kap["rows"][-2:] == [[None, "Kubbe üstü membran", "1 adet", "liste"], [None, "Kubbe antrasit shingle", "1 adet", "liste"]]


def test_kubbeli_kapama(d, ek, kb):
    """Kubbenin saçağında kubbeli kapama (Lokman, 4 Aralık 2026 22:00:15 UTC, sac malzeme dosyasındaki Kubbeli Kapama çizimine: "kubbeli
    kapama doğru zaman içinde üretim bu parçayı saçak sacına çevirmiş sen yine orjinal halini rehbere sok sadece 150 olan kısmı 170
    yapacaksın"; 22:03:07, 15 mm'lik kıvrıma: "bu kıvrımın olduğu yere OSB biniyor"; 22:04:10: "kubbeli kapama önce her zamanki gibi aşığın
    üstüne geliyor onun üstünede OSB geliyor …"; eskize 5 Aralık 2026 08:24:01 UTC "onaylıyorum"; kural tablosu `kubbeli_kapama`). Kesit
    dosyadan: tırnak 2, saçak altı kubbenin saçağı kadar (17; dosyada 15), alın, üst 6, kıvrım 1,5 (yüzeyden 18° aşağı), uç 3,5 cm. Yer:
    tırnak aşağı, saçak omegasının dış kanadının dış yüzünde (28 Kasım 2026 15:38:25 çizimi, kart 16:05:32); alın çatının ucunda (duvardan
    17 cm; 28 Kasım 14:09:43 "… kubbede 17 cm"), saçak altından aşığın üstüne çıkar: karşıdaki yüzde 12,0 cm, yan yüzlerde 11,9 cm
    (dosyadaki 12,5'ten fark `alin_payi` içinde); üst şerit saçaktaki aşığın üstünde, OSB'nin altında; OSB üst şeridin ve kıvrımın
    üstüne biner. Saçak payı listedeki satırdan (170 × 1500); liste mühürlü, satırın adı "Kubbe saçak sacı (antrasit)" kaldı.
    5 Aralık 2026'ya kadar bu testin yerinde `test_kubbe_sacak_saci` vardı: kubbe saçak sacı (28 Kasım: ana çatınınki, 3 / 13 / 10;
    4 Aralık: dosyadaki kesit, 1,6 / 12,5 / 6,5 / 1,5; kıvrım OSB'nin üstünde, alın 13,2). Ölçülerin ayrıntılı hakemi
    `test_bk109_sac_parcalari.py › test_kubbeli_kapama_63_m2`."""
    from araclar.paket.rehber import ek as EKM
    SC = EKM._kapama_kurali()
    KS = SS.parcalar()["kubbeli_kapama"]["deger"]
    assert SC == {"tirnak": KS["tirnak_mm"] / 10, "alin": KS["alin_mm"] / 10, "alin_payi": KS["alin_payi_mm"] / 10, "ust": KS["ust_mm"] / 10,
                  "kivrim": KS["kivrim_mm"] / 10, "aci": KS["kivrim_derece"], "uc": KS["uc_mm"] / 10, "sac": KS["sac_mm"]}
    assert SC == {"tirnak": 2.0, "alin": 12.5, "alin_payi": 1.0, "ust": 6.0, "kivrim": 1.5, "aci": 18, "uc": 3.5, "sac": 0.5}
    assert not hasattr(EKM, "_sacak_kurali") and "kubbe_sacak_saci" not in SS.parcalar()
    assert EKM.kubbe_sacak_payi("170 × 1500") == 17.0
    for kotu in (None, "", "170", "170x1500", "L 1500"):
        with pytest.raises(ValueError, match="kubbe saçak sacının liste ölçüsü okunamadı"):
            EKM.kubbe_sacak_payi(kotu)
    assert not [e for e in d["ek"] if e["ad"].startswith("Kubbe saçak sacı")]   # kubbe saçak sacı çizilmez
    ss = ek[KAPAMA]
    assert [(e["adim"], e["mat"], e["sirali"]) for e in ss] == [(d["S"]["asik"], "trim", "sonda")] * 3
    assert [dict(e["satir"])["Bu parça"] for e in ss] == [f"kubbe, {y} yüz" for y in ("soldaki", "karşıdaki", "sağdaki")]
    assert {dict(e["satir"])["Profil"] for e in ss} == {"tırnak 2 → saçak altı 17 → alın → aşığın üstünde 6 → kıvrım 1,5 → uç 3,5 (cm; kesit sac malzeme "
                                                            "dosyasından, saçak altı kubbenin saçağı kadar)"}
    assert {dict(e["satir"])["Sac"] for e in ss} == {"0,5 mm"}
    assert {dict(e["satir"])["Tırnak"] for e in ss} == {"aşağı kıvrılır; saçak omegasının dış kanadının dış yüzünde, dudağın içinde"}
    assert [dict(e["satir"])["Alın"] for e in ss] == [f"saçak altından aşığın üstüne çıkar; bu yüzde {a} cm (dosyadaki kesitte 12,5 cm)" for a in ("12,0", "12,0", "12,0")]   # BK-117 (D-212) hata 4: alın bütün yüzlerde aynı kotta
    assert {dict(e["satir"])["Üst"] for e in ss} == {"saçaktaki aşığın üstüne oturur; OSB bu şeridin ve ucundaki kıvrımın üstüne biner"}
    assert {dict(e["satir"])["Sıra"] for e in ss} == {"aşıktan sonra, OSB'den önce takılır"}
    assert {dict(e["satir"])["Liste"] for e in ss} == {f"{KAPAMA_LISTE} 170 × 1500 · 3 adet"}
    assert {dict(e["satir"])["Not"] for e in ss} == {"yükleme listesinde bu parçanın adı kubbe saçak sacıdır"}
    on = ss[1]["mesh"]                                                          # karşıdaki yüz: kesit x–z düzleminde
    v = on["v"]
    assert len(v) == 6 * 24
    kutular = [[(v[i], v[i + 2]) for i in range(b * 24, b * 24 + 24, 3)] for b in range(6)]   # tırnak, saçak altı, alın, üst, kıvrım, uç
    aralik = lambda P: [round(c, 2) for c in (min(x for x, _ in P), max(x for x, _ in P), min(z for _, z in P), max(z for _, z in P))]   # noqa: E731
    x0, uc, hs = kb["dis"][1][0], kb["dis"][1][0] + 17.0, kb["duvar_cm"] + EKM.MAKAS_TABANI - 0.05
    ze, za, K = 211.25, 238.17, EKM.KUBBE_KATMAN
    yatay = uc - (kb["tepe"][0] + EKM.DER)
    egik = math.hypot(yatay, za - ze)
    cos, egim = yatay / egik, (za - ze) / yatay
    h_kap = K["asik"] + EKM.SAC                                                 # üst şeridin üst yüzü: aşığın üstünde, yüzeye dik
    zt = ze + h_kap / cos                                                       # alnın üstü: üst şeridin üst yüzü, çatının ucunda
    assert aralik(kutular[0]) == [round(x0 + 0.1, 2), round(x0 + 0.2, 2), round(hs - SC["tirnak"], 2), round(hs, 2)]   # tırnak: omeganın dış kanadının (0–0,1) dışında, 2 cm aşağı
    assert aralik(kutular[1]) == [round(x0 + 0.1, 2), round(uc + 0.1, 2), round(hs - 0.1, 2), round(hs, 2)]        # saçak altı: tırnaktan alına
    assert aralik(kutular[2]) == [round(uc, 2), round(uc + 0.1, 2), round(hs - 0.1, 2), round(zt, 2)]              # alın: çatının ucunda, yukarı
    assert round(zt - (hs - 0.1), 2) == 12.02                                   # alın 12,0 cm (eskizde 11,9: alnın üstü aşığın üstünde; rehberde üst şerit 1 mm sac)
    assert hs - 0.1 < ze < zt                                                   # alın aşığın altından (211,25) aşığın üstüne çıkar
    us = aralik(kutular[3])                                                     # üst şerit: çatının ucundan eğim boyunca 6 cm, tepeye doğru
    assert us[1] == round(uc, 2) and uc - us[0] == pytest.approx(SC["ust"] * yatay / egik, abs=0.011)
    assert us[2] == pytest.approx(ze + K["asik"] / cos, abs=0.011)              # altı saçaktaki aşığın üstünde (değer)
    assert us[3] == pytest.approx(zt + SC["ust"] * (za - ze) / egik, abs=0.011)
    assert min(z for z in ek[ASIK][2]["mesh"]["v"][2::3]) == pytest.approx(ze, abs=0.011)   # saçaktaki aşık makasın üstünde, kapamanın altında
    vo = ek[OSB][1]["mesh"]["v"]
    assert min(z for x, z in zip(vo[0::3], vo[2::3]) if x > uc - 0.02) == pytest.approx(zt, abs=0.011)   # OSB'nin altı, çatının ucunda: üst şeridin üstünde (değer)

    def nh(x, z):                                                               # eğim boyunca yer (çatının ucundan) ve yüzeye dik yükseklik
        l_ = (uc - x) / yatay
        h = (z - ze - l_ * (za - ze)) * cos
        return l_ * egik + h * egim, h

    dip = SC["kivrim"] * math.sin(math.radians(SC["aci"]))                      # kıvrımın ucu yüzeyden bu kadar aşağıda (4,6 mm)
    n1 = SC["ust"] + h_kap * egim
    n2 = n1 + SC["kivrim"] * math.cos(math.radians(SC["aci"]))
    n3 = n2 + math.sqrt(SC["uc"] ** 2 - dip ** 2)
    for kutu, uclar in ((kutular[4], ((n1, h_kap), (n2, h_kap - dip))),         # kıvrım: 1,5 cm, yüzeyden 18° aşağı
                        (kutular[5], ((n2, h_kap - dip), (n3, h_kap)))):        # uç: 3,5 cm, OSB'nin altına geri çıkar
        ust_kat = sorted(nh(x, z) for x, z in kutu[4:])                         # gövdenin üst katı: iki uçta ikişer nokta
        for cikan, beklenen in zip((ust_kat[0], ust_kat[-1]), uclar):
            assert cikan == pytest.approx(beklenen, abs=0.011)
    assert math.hypot(n2 - n1, dip) == pytest.approx(SC["kivrim"]) and math.hypot(n3 - n2, dip) == pytest.approx(SC["uc"])
    alinlar = [max(e["mesh"]["v"][2 * 24 + 2:3 * 24:3]) - (hs - 0.1) for e in ss]
    assert alinlar == pytest.approx([12.02, 12.02, 12.02], abs=0.011)           # BK-117 (D-212) hata 4: alın bütün yüzlerde aynı kotta (önce yan yüzlerde 11,88)
    assert all(abs(a - SC["alin"]) <= EKM.KUBBE_ALIN_PAYI for a in alinlar)     # dosyadaki alından (12,5) fark en çok 1 cm
    assert _hacim(on) > 0 and all(_hacim(e["mesh"]) > 0 for e in ss)
    # dudağın içinde: tırnağın dış yüzü (duvardan 0,2 cm) omeganın dudağının kökünden içeride; tırnak dudağın ucunun altına inmez
    assert x0 + 0.2 < x0 + EKM.OMEGA_DUDAK[1][0]
    AD = {a["ad"]: a for a in d["adimlar"] if "ad" in a}
    assert AD["Aşıklar"]["p"].endswith(" Sonra kubbenin saçağına kubbeli kapama takın: 3 yüzde 3 parça. Kapama saçaktaki aşığın üstüne oturur. "
                                       "Saçak altı 17 cm'dir. Yükleme listesinde bu parçanın adı kubbe saçak sacıdır.")
    assert "ubbe" not in AD["Saçak sacı"]["p"] and not [r for r in AD["Saçak sacı"]["rows"] if "ubbe" in str(r[1])]   # saçak sacı adımında kubbe parçası kalmadı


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
    assert "const hs = TB - 0.05 - (D.soa ? 0.3 : 0);" in js                                       # saçak altının üst yüzü (kubbede de makas tabanının 0,05 cm altı)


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
    (125,5 × 203 cm − 105,2 × 170 cm boşluk) × 0,8 cm; alçıpan iç çokgenin alanı × 1,25 cm. Kubbe üstü H (BK-109; Lokman, 3 Aralık 2026
    07:15:12, 08:42:38 UTC; kural tablosu `h_direk`): duvarın iki yüzünde kanat (bir yanı 2 mm sırt, öteki yanı tek kat 1 mm ve ucunda
    8 mm ezme), arada 1 mm gövde. 4 Aralık'a kadar yalnız iki kanat levhasıydı (5 × 0,2 × 50)."""
    aglar = [e["kap"] for e in ek[PANO] + ek[UST]] + [e["mesh"] for e in ek[H] + ek[OMEGA] + ek[ALCIPAN] + ek[DIREK]]
    assert len(aglar) == 3 + 1 + 2 + 3 + 1 + 4 and all(_hacim(m) > 0 for m in aglar)
    assert _hacim(ek[PANO][1]["kap"]) == pytest.approx(2 * 0.8 * (125.5 * 203 - 105.2 * 170), rel=1e-3)
    from araclar.paket.rehber import ek as EKM
    assert (EKM.H_SIRT, EKM.H_KANAT, EKM.H_GOVDE, EKM.H_EZME) == (2.5, 0.2, 0.1, 0.8)
    kanat = EKM.H_SIRT * EKM.H_KANAT + EKM.H_SIRT * EKM.H_KANAT / 2 + EKM.H_EZME * EKM.H_KANAT / 2   # bir yüzde: sırt, tek kat kanat, ezme (cm²)
    assert [_hacim(e["mesh"]) for e in ek[H]] == [pytest.approx((2 * kanat + 10.0 * EKM.H_GOVDE) * 50, rel=1e-6)] * 2   # 133 cm³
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
    - Kubbenin OSB'si "OSB ve nem bariyeri" adımında gelir. Ana çatısında OSB olmayan evde (trapez sac) çatı kaplaması adımında gelir
      (BK-116, D-229: Yakup Toyran 101 m² onaylı rehber); İş Emri OSB'siz, liste OSB'li derse rehber kurulmaz.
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
    with pytest.raises(veri.Desteklenmiyor, match="çatıda OSB: İş Emri ile liste ayrışıyor"):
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
    # BK-117 (D-212; Lokman, 6 Aralık 2026 05:43:32 UTC "ortadaki aşık aynı line üzerinde olmalı"): sıranın yeri bütün yüzlerde en uzun
    # eğik boyun (103,6 cm) oranıyladır; aralık 100 cm olsa 2. sıra tepeyi geçer. 6 Aralık'a kadar her yüz kendi eğik boyuyla ölçülüyordu
    # (aralık 70 cm, karşıdaki yüz 72,8 cm).
    ortak = LU._ortak
    with monkeypatch.context() as mp:
        mp.setattr(LU, "_ortak", lambda k, *a: 1.00 if a == ("asik", "aralik_m") else ortak(k, *a))
        with pytest.raises(ValueError, match="kubbe aşığının 2. sırası tepeyi geçiyor: soldaki yüzün eğik boyu 103.6 cm, sıra 100 cm'de"):
            EKM._kubbe_catisi(HZ["kubbeler"][0], ls, CO)
    assert len(EKM._kubbe_catisi(HZ["kubbeler"][0], ls, CO)) == 6 + 3 + 3 + 3 + 3   # kuralın aralığıyla (60 cm) kurulur

    ifc, kubbede = kurulum["kart"] / "TK-11_model.ifc", EKM._kubbede
    with monkeypatch.context() as mp:                                           # kart modelinde karşıdaki panonun penceresi yoksa
        mp.setattr(EKM, "_kubbede", lambda yol, ad, kb_: kubbede(yol, ad, kb_) and "105" not in ad)
        with pytest.raises(ValueError, match=r"3 boşluk, kart modelinde 2 kubbe penceresi \(eşleşen panolar: \[0, 2\]\)"):
            EKM.kubbe(HZ, ifc, ls, karkasli=True, sacak_saci_olcusu="170 × 1500")
    assert len(EKM.kubbe(HZ, ifc, ls, karkasli=True, sacak_saci_olcusu="170 × 1500")[0]) == 42   # değişmemiş girdiyle kurulur (38 + 2 Z damlalık + 2 mastik)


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
    ardışık): aşık; OSB; saçak sacı; kaplama adımında önce membran, sonra shingle (eskiz r10).
    BK-109 (D-200): 467 parça. Ters mahya adımı 2 → 3 (ters mahya tek parça, 2 metal tahta); kaplama adımı 48 → 54 (kubbenin 2 Z damlalığı
    ve 2 mastiği, son levhadan çıkan 2 parça, kesim parçası 5 → 6, trapez sac mahyası 10 → 9); kubbenin kaplaması yaprak shingle. Tavan
    omegası adımı 47 → 45: saçak omegasının yanındaki 2 hat çizilmez (Lokman, 4 Aralık 2026 14:44:47 UTC). Kaplama adımının sonu: 3 membran,
    3 yaprak shingle, sonra kubbenin damlalığı ve mastiği (soldaki yüz, sağdaki yüz).
    On dördüncü taslak (Lokman, 5 Aralık 2026 09:20:15 UTC "hepsini onaylıyorum mühürle"): 468 parça. Alt çerçeve adımı 17 → 20 (kubbenin
    altında 3 parça; 4 Aralık 21:47:54); kalkan adımı 31 → 29 (cumba makasının önünde betopan yok; 21:52:06); aşık adımı 60 → 63 (3 kubbeli
    kapama, aşıklardan sonra); saçak sacı adımı 13 → 10 (kubbe saçak sacı çizilmez). Kubbenin liste satırı ("Kubbe saçak sacı (antrasit)")
    aşık adımının listesindedir."""
    from araclar.paket.rehber import sayfa
    z = iz.al(sayfa.yaz(d, tmp_path / "rehber.html"), tmp_path / "iz.json")
    assert z["hatalar"] == [] and (z["N"], z["parca"], len(z["adimlar"])) == (20, 510, 21)   # BK-164 (D-274): 508 → 510, 5. ve 6. dere inişi; BK-125 (D-220): 510 → 508; BK-118 (D-213): 464 → 510; BK-117 (D-212): 468 → 464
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
    assert Counter(p["s"] for p in z["parts"]) == {1: 20, 2: 30, 3: 13, 4: 21, 5: 44, 6: 5, 7: 29, 8: 17, 9: 28, 10: 39, 11: 35, 12: 7, 13: 63, 14: 57,
                                                   15: 10, 16: 9, 17: 3, 18: 55, 19: 12, 20: 13}   # BK-164 (D-274): adım 16 (+2 dere inişi); BK-125 (D-220): adım 7 (−2 içteki baş makas omegası); BK-117 (D-212): adım 7, 9, 10, 11, 18 (dökümü BK-117.md); BK-118 (D-213): adım 6 (+2 kiriş), 10 (−2 tavan omegası), 14 (42 OSB levhası + 12 nem şeridi; dökümü BK-118.md)
    # kubbenin çatısı ve pencereleri: adımın öteki parçalarından sonra, ardışık sırayla
    for adim, adlar in ((S["asik"], [ASIK] * 6 + [KAPAMA] * 3), (S["kaplama"], [MEMBRAN] * 3 + [SHINGLE] * 3 + [DAMLA, MASTIK] * 2),
                        (S["dograma"], KUBBE_PENCERELERI)):
        ps = sorted((p for p in z["parts"] if p["s"] == adim), key=lambda p: p["o"])
        son = ps[-len(adlar):]
        assert [ad(p) for p in son] == adlar, adim
        assert [p["o"] for p in son] == [ps[-len(adlar) - 1]["o"] + 1 + i for i in range(len(adlar))], adim
    osb = sorted((p for p in z["parts"] if p["s"] == S["osb"] and "kubbe" in ad(p)), key=lambda p: p["o"])
    # BK-118 (D-213; Lokman, 6 Aralık 2026 18:57:28 UTC): ana çatının OSB levhaları ve nem şeritleri artık sırayla gelir; kubbenin OSB'si
    # onların ardından, ardışık sırada (önce: şablonun OSB'si sıralı oynatmada değildi, kubbenin OSB'si 0, 1, 2 idi). Membran bu adımda yok.
    o0 = max(p["o"] for p in z["parts"] if p["s"] == S["osb"] and "kubbe" not in ad(p)) + 1
    assert [(ad(p), p["o"]) for p in osb] == [(OSB, o0), (OSB, o0 + 1), (OSB, o0 + 2)]
    assert not [p for p in z["parts"] if ad(p).startswith("Kubbe saçak sacı")] and "ubbe" not in z["adimlar"][S["sacak"]]["satirlar"]
    for adim, satir in ((S["asik"], "Aşık · kubbe"), (S["asik"], KAPAMA), (S["asik"], KAPAMA_LISTE), (S["osb"], "Kubbe OSB 11 mm"),
                        (S["kaplama"], "Kubbe üstü membran"), (S["kaplama"], "Kubbe antrasit shingle")):
        assert satir in z["adimlar"][adim]["satirlar"], adim
    assert "Kubbe üstü membran" not in z["adimlar"][S["osb"]]["satirlar"]
    assert z["adimlar"][S["makas"]]["p"].startswith("DİKKAT: Kubbe makasının saçak hizasını geçen ucunu spiralle açılı kesin. ")
    mk = {e["ad"]: e for e in d["ek"] if e["ad"].startswith("Kubbe makası")}   # kesilmeyen çubuk kutu (24 köşe), kesilen çubuk ağ
    assert {ad(p): p["n"] for p in z["parts"] if p["s"] == S["makas"] and ad(p) in mk} == {a: len(e["mesh"]["f"]) + 24 * len(e["cubuk"]) for a, e in mk.items()}
