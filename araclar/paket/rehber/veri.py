"""İE-18 · Montaj rehberinin verisi (D-28): motorun planı, kart modeli ve yükleme listesi → tek şablonun (`sahne.js`) verisi.

    python -m araclar.paket.rehber.veri <İş Emri.json> <kart klasörü> <kart kodu> <liste.json> <çıktı.json> [--kod TK-01]

Şablon 62 m² rehberidir (hedef örnek, `testler/paket/rehber62/`); yapım ayrıntıları (pano katmanları, H, köşe direği, omegalar,
makas, betopan, Z, C kapama, saçak ve alın sacı, dere, iniş, doğrama) şablonda yazılı. Burada yalnız evin yerleri, ölçüleri, adetleri ve
yazıları kurulur; şema 62'nin verisiyle aynı (`testler/paket/rehber62/donustur.py`). Kaynaklar:

- **Plan** (`motor.geometry.kur`, `motor.ifc_uret.hazirla`): pano, açıklık, köşe direği, H (pano ekleri), oda poligonları, veranda
  kolon ve kirişleri, veranda çatıları. Pafta çerçevesi: x sol dış yüzden sağa, y ön dış yüzden arkaya (cm).
- **Kart modeli** (`python -m motor.kart_model`): kartlar ve katalog kodları, H türleri (kulaklı / kulaksız), makas, aşık (taşan verandanın
  çatısında da) ve iniş yerleri, saçak omegası parçaları (`<kod>_model.ifc`), tavan omegası parçaları, Z'nin parça boyu ve kenar başına Z parçaları
  (`<kod>_kart_sayim.json`). Saçak omegası duvar boyunca, saçağa uzamaz (D-41), betopanda kesik, sayısı saçak boyundan; aşıkta saçağa 30 cm'den
  az kalan sıra konmaz (D-39).
- **Yükleme listesi**: adetler ve listedeki satırlar (adım satırları, kimlik kartlarındaki "Liste" satırı).
- **Kural** (motorun modelinde olmayanlar): yavru makasın yeri (derinlik boyunca eşit aralık), asma tavanın H'ı ve gözü (`tavan_h_aralik_m`), kalkan betopanının dizilimi (125 cm'ye sığan
  kalkanda 62 m²'deki gibi mahyadan iki yana 250'lik yatay levhalar, yüksek kalkanda 125'lik dik şeritler). Kartlarında kaynağı yazar.
- **Kartlar**: pano, H, köşe direği, makas, kapı, pencere, veranda kolon ve kirişi kart modelinden; aşık, omegalar, saçak ve alın sacı,
  Z, C kapama, mahya, dere, iniş, betopan ve sandviç panel `kart_bag` ile kartına bağlanır (62 m²'nin verisinde yok, orada "kart yok").
- **İç duvar kalınlığı** (İE-18 R1 ek 4): 60'lık ya da 100'lük (BK-18), liste üretecinden (`ic_duvar_kalinligi_mm`, `kalinlik_adi`); iç
  pano, alt çerçeve ve çektirme U'su yazıları onunla (`metin.ic_kal`; 62 m²'nin verisinde yok, şablon 60'lık alır). İç H'ların ve alt
  çerçevenin kartı kart modelinden; iç köşe direğinin yazısı planın bloğundan (`_IC_KOSE_`).

Verandalar: gövdeden taşan (önde ya da arkada, ana çatıya paralel küçük beşik; TK-01) ve gövdenin içindeki (ana çatının altında, kolon
ve kiriş; AP-19; kolonsuzsa giriş nişi: önü açık, kirişi iki yandaki duvarı bağlar; TK-01 r06). Rehberin kuramadığı ev `Desteklenmiyor` atar; paket üreteci bunu "Yok: neden" diye yazar: beşik dışı çatı, mahyası
x yönünde (makaslar y'ye paralel), dizilimi arka-sol dışında, yan cephede ya da ana çatıya dik veranda çatısı.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[3]


class Desteklenmiyor(Exception):
    """Rehber üreteci bu evi kuramıyor; neden mesajda."""


def fmt(n, d=0) -> str:
    """Türkçe sayı: binlik nokta, ondalık virgül."""
    return f"{n:,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def fmtc(n) -> str:
    """Şablonun `fmtc`'si: iki haneye yuvarlar, gereksiz sıfır yazmaz (125,5; 100)."""
    v = round(n * 100) / 100
    s = repr(v)
    return (s[:-2] if s.endswith(".0") else s).replace(".", ",")


def kucuk(s: str) -> str:
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def oda_adi(ad: str, birlesen: list[str]) -> str:
    """Paftadaki mahal adından rehberdeki ad: "YATAK ODASI 1" → "Yatak odası 1", "E. BANYO" → "Ebeveyn banyosu"."""
    if ad == "E. BANYO":
        return "Ebeveyn banyosu"
    t = kucuk(ad)
    t = {"i": "İ", "ı": "I"}.get(t[:1], t[:1].upper()) + t[1:]
    if birlesen:
        t += " ve " + " ve ".join(kucuk(b) for b in birlesen)
    return t


def oda_kimligi(ad: str) -> str:
    tr = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return re.sub(r"[^a-z0-9]", "", ad.translate(tr).lower()) or "oda"


def icinde(pt, poly) -> bool:
    x, y = pt
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


REHBER_ANAHTARLARI = {"oda_sirasi": None, "kubbe": ("karkasli_pano",),      # İş Emri › `rehber`: yalnız montaj rehberi okur (BK-89, D-164)
                      "adimsiz_oda": None, "makas": ("sirayla",), "adim": None, "mahal_sacagi": ("standart",),      # BK-97, D-181; `mahal_sacagi` BK-99, D-187
                      "cati_birlesimi": ("standart", "kalkan_damlaligi"), "kose_inisi": ("kose_diregi",),
                      "panel_ustu_inis": ("ic_kose",), "panel_deresi": ("standart",), "panel_damlaligi": ("sacaga_kadar", "kisa_kol_duvarda"), "panel_kaplamasi": ("sandvic",), "panel_yan_damlaligi": ("duvar_yani",), "panel_sacagi": ("bina_hizasi",),
                      "panel_iskeleti": ("makas_adimi",), "panel_cerceveleri": None, "cumba_ic_ucu": ("tek_c",), "kiris_omegasi": ("sacak",), "panel_kenar_saci": ("sundurma_saclari",), "kose_deresi": ("alin_onunde",),
                      "surum": ("D-212",), "kubbe_on_penceresi": ("bina_kodu",), "bas_makas_omegasi": ("kulak_kesik", "kulak_kesik_verandada"), "sacak_saci": ("omega_altinda",), "ic_bas_makas_omegasi": ("yok",), "osb_kalkan_ucu": ("tam",), "alin_ucu": ("catiya_gore",), "kartsiz_parca": ("var_olan_kart",), "cumba_izolasyonu": ("on_duvardan",), "yavru_makas_ucu": ("dereye_kadar",), "vadi_tepesi": ("mahya_altinda",), "ic_kapi": ("lambali",), "alin_kosesi": ("surekli",), "ek_inis": ("mahal_ucu_ve_on_orta",)}   # BK-117 (D-212): Lokman'ın 6 Aralık 2026 düzeltmeleri şimdilik yalnız bu anahtarı yazan evde (63 m²)                              # BK-100, D-189; `kose_inisi` BK-108
ADIM_ARALIGI = (0.1, 2.0)   # sn: `rehber.adim.<adım>.aralik` (parçalar tek tek gelir) bu aralıkta


def rehber_anahtarlari(ie: dict, sira: list[str], kubbe_var: bool) -> dict:
    """İş Emri'nin `rehber` anahtarı (BK-89, D-164; Lokman, 28 Kasım 2026): evin montaj rehberine özgü seçimler. Motor, yükleme listesi
    ve teklif bu anahtarı okumaz; anahtarsız İş Emri'nin rehberi aynen kalır.

    - `oda_sirasi`: oda adımlarının sırası, evin kapalı odalarının ana adlarıyla, her biri bir kez (yazılmazsa `oda_sirasi()`).
    - `surum: "D-212"` (BK-117; Lokman, 6 Aralık 2026 11:51:57 UTC: "şuan sadece 63 m² nini … aç diğerlerine daha sonra bakarız"): Lokman'ın
      6 Aralık 2026 düzeltmeleri (D-212) yalnız bu anahtarı yazan evde açılır. Kart modeli de bu anahtarı okur (kulaksız H, veranda tavan
      omegasının yönü; `motor/kart_model.py`, `motor/yerlesim/girdi.py`); yükleme listesi ve teklif okumaz.
    - `kubbe: "karkasli_pano"`: kubbenin parçaları karkaslı pano, odanın diziliminde art arda (`ek._kubbe_karkasli`).
    - `kubbe_on_penceresi: "bina_kodu"` (BK-149, D-256; Lokman, 19 Aralık 2026 06:03:36 UTC: "farklı bir koddan üretme aynı koddan
      üretilsin"): karkaslı kubbenin karşıdaki penceresini şablon binanın pencere koduyla kurar (`ek._bina_penceresi`, `sahne.js › pencereKur`).
      Ölçü, ad, adım, sıra ve kart yazısı aynı kalır. Anahtarsız evde pencere hazır gövdeyle gelir.
    - `adimsiz_oda` (BK-97, D-181): kendi adımı olmayan odalar (duvarları önceki odalarla kurulan hol). `oda_sirasi` ile birlikte evin
      odalarını birer kez yazar; bu odaya düşen pano, H ya da direk varsa rehber kurulmaz.
    - `makas: "sirayla"`: üretim çizimlerinden gelen makaslar (kubbe makasları dahil) öteki rehberlerdeki gibi sırayla düşer.
    - `adim`: adım anahtarı (`veranda`, `kalkan`, `dere` …) → `{"kamera": {"t", "az", "el", "d"}, "aralik": sn}`; adımın bakış açısı ve
      parçaların arasındaki süre (`rehber_adimlari`).
    - `mahal_sacagi: "standart"` (BK-99, D-187): köşe kırmasının (veranda çatısı) saçağı ana çatınınki gibi: saçak sacı ve standart dere, komşu saçakla
      köşede birleşir; kart modelinin kutu deresi ve inişi çizilmez.
    - `cati_birlesimi: "standart"` (BK-100, D-189): köşe kırmasının ana çatı ve cumbayla birleştiği üç yerin parçaları çizilir: kırma hattında
      kulaklı düz mahya, ana çatının kalkan duvarı boyunca Z damlalık, vadi hattında ters mahya (`girinti._birlesimler`).

    - `alin_kosesi: "surekli"` (63 m²; BK-157, D-267; Lokman, 20 Aralık 2026 05:47:35 UTC: "aynı binanın sol taraftaki sacak ve alın
      sacının birleştiği yer doğru tam göz önündeki bu bölge niye sıkıntı çıkardı"; 06:36:40 UTC: "alın sacı burada kırılıyor"): kalkanın
      ucunda dere hattı kalkanın devamında sürüyorsa (63 m²: sağ cumbanın sağ kalkanı ile veranda çatısının saçağı) alın sacı 101 m²'deki
      gibi (BK-116) alttan uzun kalır, saçak sacının alnını örter, üstü kalkanın eğimiyle iner ve derenin üstünde biter; saçak altı uçta
      makasın yüzünde aşağı bükülür; dere alın sacının önüne asılır (`sahne.js › hizaliSacak`). Vadi bandında alın sacı damlalık gibi
      basamak yapmaz, sacla birlikte eğimle iner (`vadiBindir`). Anahtarsız evde alın köşede düz biter, derenin ucu açık kalır (Lokman,
      10.11.2026 21:26 UTC); vadi bandının sonunda basamak yapar.

    - `ek_inis: "mahal_ucu_ve_on_orta"` (63 m²; BK-164, D-274; Lokman, 23 Aralık 2026 21:35:12 UTC: "Listemizdeki gibi olsun"; 21:50:59 UTC:
      "6. inişte 1 ve 2 nin tam ortasındaki en yakın H'tan aşağıya insin"): listedeki 6 inişin rehberde eksik ikisi: veranda deresinin açık
      ucunda köşe direğinin hizasında, ön derenin ortasında pencereye denk gelmeyen H profilinin önünde (`ek_inis.ekle`). Yükleme listesi okumaz.

    - `kose_inisi: "kose_diregi"` (BK-108): çapraz cumbalı evde duvarın ucundaki iniş borusu köşe direğinin üstünde, evin köşesinde iner
      (`capraz._cati`; Lokman, 2 Aralık 2026 16:53:53 UTC: "dereyi köşe direğine koy").

    - `cumba_izolasyonu: "on_duvardan"` (37 m²; Lokman, 16 Aralık 2026 18:52:33 UTC: "cam yünleri izocamlar veranda dan başlamıyor"): ana
      makasları cumba makasının arkasına çekilen evde cumbanın duvarı ile ana çatının öndeki hattı arasındaki tavan da cam yünüyle örtülür
      (`capraz._cati`). Anahtarsız evde şeritler ana çatının hattından başlar.
      Ayrı şerit yok (Lokman, 19:44:04 UTC: "cumba makasının tam arkasından başlayabilirsin sonradan serdiğin yarım ruloya gerek yok"):
      ana çatının cumba hizasındaki şeritleri cumbanın baş makasının arkasından başlar, rulo yavru makasın altından geçer.

    - `yavru_makas_ucu: "dereye_kadar"` (37 m²; Lokman, 16 Aralık 2026 19:08:46 UTC: "yavru makasın ucu hatalı … koy ama düzelt"): ana çatının
      üstündeki cumba yavru makasının uçları iki ana makasın dışında havada bitmez; 62 m² rehberindeki ara makas gibi dereye iner (`capraz._cati`).

    - `vadi_tepesi: "mahya_altinda"` (37 m²; Lokman, 16 Aralık 2026 19:07:26 UTC: "tam bu noktada bir sorun var galiba metal tahtalar dışarı
      çıkmış"): vadisi kendi mahyasında biten yüzde (cumba yüzü) metal tahta, ters mahyanın kenar kıvrımı ve sacın tahtaya çıkışı mahyanın
      kanadından 1 cm önce biter; mahyanın altında sac düzdür, tahta mahyadan dışarı çıkmaz (`sahne.js › vadiKenari`). Kart yazısındaki boy aynı.
      Ters mahyanın o yüzdeki kanadı mahya hattında karşı kanada kadar uzar: iki kanadın arasından cam yünü görünmez.
      Alın sacının altında sacın yükselmediği şeritte de tahta çizilmez (vadinin saçağa kalkanın dibinde indiği köşe).

    - `panel_ustu_inis: "ic_kose"` (BK-108): gömme verandanın panelinin üstüne inen inişlerden yalnız iç köşedeki kalır (Lokman,
      2 Aralık 2026 17:00:39 UTC, iç köşeye: "dere inişi sadece burada olsun").
    - `panel_deresi: "standart"` (BK-108): verandanın panelinin ön kenarına standart dere asılır, inişi veranda kolonunda (Lokman,
      2 Aralık 2026 17:00:51 UTC, panelin ön kenarına: "sundurmaya dere koy"). Yükleme listesi bu dereyi saymaz.

    - `panel_damlaligi: "sacaga_kadar"` (BK-108): panelin Z damlalığında 125 mm kol sacın üstüne biner, duvardaki kol saçağa kadar çıkar
      (Lokman, 2 Aralık 2026 17:04:35 ve 17:08:23 UTC). Öteki evlerde onaylı kesit (20 Kasım 2026) aynen kalır.

    - `panel_kaplamasi: "sandvic"` (BK-108): verandanın panelinin üstü trapez sac yerine ana çatının sandviç paneliyle kapanır (Lokman,
      2 Aralık 2026 17:09:03 UTC: "trapez sacıda sandviç panel yap"). Yükleme listesi bu paneli saymaz.

    - `panel_yan_damlaligi: "duvar_yani"` (BK-108): panelin duvara dayanan yanına aynı kesitte damlalık, panelin eğiminde (Lokman,
      2 Aralık 2026 17:16:28 UTC: "verandanın solunada aynı aynı şekilde damlalık").
      İç köşede arka damlalıkla 45° gönyeli birleşir (17:17:17 UTC: "damlalığı tam köşede 45 derecelik açı ile birleştir").

    - `panel_iskeleti: "makas_adimi"` (BK-113): verandanın paneli çelik iskelet (8 cm C profil) olarak çizilir ve makas adımında takılır
      (Lokman, 5 Aralık 2026 22:03:06 UTC: "9 adımda makasları koyduğun gibi aynı şekilde veranda çelik iskelet panelinide koyman
      gerekiyor"); kaplaması, damlalığı ve deresi panel adımında kalır.
    - `cumba_ic_ucu: "tek_c"` (BK-113): cumbanın iç ucuna, ana çatının baş makasının önüne cumba makasının hizasında tek C profil konur;
      cumbanın aşıkları ona biner, C'nin önde durduğu yerde baş makas betopanı yoktur (Lokman, 6 Aralık 2026 05:10:46 UTC: "tam buraya
      aşıklar binsin diye bir tane C koyulur cumba yani küçük makasın tam hizasında ve yine 63 m² olduğu gibi betopan kaplama yapılmaz").
    - `kiris_omegasi: "sacak"` (BK-113): panelli verandanın ön ve yan kirişinin üstüne 100'lük saçak omegası konur, omega adımında (Lokman,
      6 Aralık 2026 05:22:35 UTC: "8.adımdaki omegalardan 7. adımdaki veranda profillerinede saçak omegası koyacaksın").
    - `panel_sacagi: "bina_hizasi"` (BK-108): gömme verandanın paneli saçak kadar taşmaz; açık yanda ve önde bina hizasında biter (Lokman,
      2 Aralık 2026 17:18:15 UTC: "veranda panelini içe çek yani binanın genişliğinde olsun saçak kadar dışarı çıkmasın"; 17:18:46 UTC:
      "ön taraftanda veranda panelini bina seviyesinde bitir yani alın sacı kadar dışarı çıkmasın"). Yalnız rehberde; çizim ve liste aynı.

    Bilinmeyen anahtar ya da değer, eksik ya da fazla oda, kubbesiz evde `kubbe` rehberi kurdurmaz (`Desteklenmiyor`; K21)."""
    r = ie.get("rehber")
    if r is None:
        return {}
    if not isinstance(r, dict) or not r:
        raise Desteklenmiyor("İş Emri'nde `rehber` boş ya da sözlük değil")
    yabanci = sorted(set(r) - set(REHBER_ANAHTARLARI))
    if yabanci:
        raise Desteklenmiyor(f"İş Emri'nde `rehber` altında bilinmeyen anahtar: {', '.join(yabanci)}")
    az = r.get("adimsiz_oda", [])
    if not isinstance(az, list) or not all(isinstance(a, str) for a in az) or ("adimsiz_oda" in r and not az):
        raise Desteklenmiyor(f"`rehber.adimsiz_oda` oda adlarının listesi olmalı; yazılan: {az}")
    if az and "oda_sirasi" not in r:
        raise Desteklenmiyor("`rehber.adimsiz_oda` yalnız `rehber.oda_sirasi` ile birlikte yazılır")
    if "oda_sirasi" in r:
        o = r["oda_sirasi"]
        if not isinstance(o, list) or not o or not all(isinstance(a, str) for a in o) or sorted(o + az) != sorted(sira):
            raise Desteklenmiyor(f"`rehber.oda_sirasi`{' ve `rehber.adimsiz_oda`' if az else ''} evin odalarını birer kez yazmalı "
                                 f"({', '.join(sira)}); yazılan: {o}{' + ' + str(az) if az else ''}")
    if "kubbe" in r:
        if r["kubbe"] not in REHBER_ANAHTARLARI["kubbe"]:
            raise Desteklenmiyor(f"`rehber.kubbe` {r['kubbe']!r}; bilinen değer: {', '.join(REHBER_ANAHTARLARI['kubbe'])}")
        if not kubbe_var:
            raise Desteklenmiyor("`rehber.kubbe` yazılı ama evde kubbe yok")
    for k in ("makas", "mahal_sacagi", "cati_birlesimi", "kose_inisi", "panel_ustu_inis", "panel_deresi", "panel_damlaligi", "panel_kaplamasi", "panel_yan_damlaligi", "panel_sacagi", "panel_iskeleti", "cumba_ic_ucu", "kiris_omegasi", "surum", "bas_makas_omegasi", "sacak_saci", "ic_bas_makas_omegasi", "osb_kalkan_ucu", "alin_ucu", "kartsiz_parca", "cumba_izolasyonu", "yavru_makas_ucu", "vadi_tepesi", "ic_kapi", "ek_inis"):
        if k in r and r[k] not in REHBER_ANAHTARLARI[k]:
            raise Desteklenmiyor(f"`rehber.{k}` {r[k]!r}; bilinen değer: {', '.join(REHBER_ANAHTARLARI[k])}")
    return r


def rehber_adimlari(r: dict, S: dict) -> dict:
    """`rehber.adim` (BK-97, D-181): adım anahtarı → adımın bakış açısı (`kamera`: `t` hedef [x, yükseklik, z] m, `az`, `el` radyan, `d`
    uzaklık) ve parçaların arasındaki süre (`aralik`, sn: her parça öncekinden bu kadar sonra düşer). Dönen: adım numarası → seçimler.
    Bilinmeyen adım, alan ya da sayı olmayan değer rehberi kurdurmaz."""
    a = r.get("adim")
    if a is None:
        return {}
    if not isinstance(a, dict) or not a:
        raise Desteklenmiyor("`rehber.adim` boş ya da sözlük değil")
    sayi = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)                 # noqa: E731
    out = {}
    for k, v in a.items():
        if k not in S:
            raise Desteklenmiyor(f"`rehber.adim` altında bilinmeyen adım: {k}; bu evin adımları: {', '.join(S)}")
        if not isinstance(v, dict) or not v or set(v) - {"kamera", "aralik"}:
            raise Desteklenmiyor(f"`rehber.adim.{k}` yalnız `kamera` ve `aralik` yazar; yazılan: {v}")
        if "kamera" in v:
            c = v["kamera"]
            if (not isinstance(c, dict) or set(c) != {"t", "az", "el", "d"} or not isinstance(c["t"], list) or len(c["t"]) != 3
                    or not all(sayi(x) for x in c["t"]) or not all(sayi(c[x]) for x in ("az", "el", "d")) or c["d"] <= 0):
                raise Desteklenmiyor(f"`rehber.adim.{k}.kamera` `t` [x, yükseklik, z], `az`, `el`, `d` yazar; yazılan: {c}")
        if "aralik" in v and not (sayi(v["aralik"]) and ADIM_ARALIGI[0] <= v["aralik"] <= ADIM_ARALIGI[1]):
            raise Desteklenmiyor(f"`rehber.adim.{k}.aralik` {ADIM_ARALIGI[0]}–{ADIM_ARALIGI[1]} sn olmalı; yazılan: {v['aralik']}")
        out[S[k]] = v
    return out


def kubbe_dizilimi(lst: list[tuple], KE: dict[str, list[dict]], kose: tuple[float, float]) -> list[tuple]:
    """Karkaslı kubbenin parçalarını odanın sıralı dizilimine (`lst`: [(merkez, tür, kayıt)]) art arda yerleştirir (BK-89, D-164).

    Lokman, 28 Kasım 2026 05:45:38 UTC: "salonun duvar panolarını nereden dizmeye başlıyorsan o taraftan doğru dizmeye başlayacaksın …
    sonra sırayla sağdaki kubbe panosunu karşıdaki panoyu soldaki panoyu en son üstteki 50 cm lik parça geliyor …". Kubbe, dizilimin
    geldiği yandaki açılı panodan başlar (odanın başlangıç köşesine yakın olan); o panonun sırası geldiği yerde bütün kubbe gelir:
    düz duvarın ucundaki direk, açılı pano, köşe direği, karşıdaki pano, köşe direği, öteki açılı pano, öteki uçtaki direk, kubbe üstü
    H, üstteki 50 cm'lik pano, öteki H. Pano 0'ın yanı: direk 3, direk 1, h0; pano 2'nin yanı: direk 4, direk 2, h2 (kart modelinin
    adları; `ifc_uret`). Pencereler dizilime girmez: öteki pencerelerle, "Kapı ve pencereler" adımında (BK-95, D-176; Lokman, 28 Kasım
    2026 14:09:43 UTC: "pencereler aynen diğer pencereler ile birlikte takılır")."""
    uz = lambda m: math.hypot(m[0] - kose[0], m[1] - kose[1])                  # noqa: E731
    sira = ["direk3", "pano0", "direk1", "pano1", "direk2", "pano2", "direk4", "h0", "bant", "h2"]
    eksik = [k for k in sira if not KE.get(k)]
    if eksik:
        raise Desteklenmiyor(f"kubbenin parçası eksik: {', '.join(eksik)}")
    ilk0 = uz(KE["pano0"][0]["merkez"]) < uz(KE["pano2"][0]["merkez"])
    if not ilk0:
        sira = ["direk4", "pano2", "direk2", "pano1", "direk1", "pano0", "direk3", "h2", "bant", "h0"]
    d0 = round(uz(KE["pano0" if ilk0 else "pano2"][0]["merkez"]), 1)
    yer = sum(1 for t in lst if round(uz(t[0]), 1) <= d0)                       # ilk açılı panonun dizilimdeki yeri
    blok = [(e["merkez"], 1, e) for k in sira for e in sorted(KE[k], key=lambda e: uz(e["merkez"]))]
    return lst[:yer] + blok + lst[yer:]


def oda_sirasi(odalar: list[dict], baslangic: dict) -> tuple[list[str], dict[str, str]]:
    """Kapalı odaların dizilim sırası (arka-sol köşeden) ve birleşen mahaller (ANTRE → HOL). Dönen: (sıralı ana adlar, {birleşen: ana}).

    Önce arka duvara değen odalar soldan sağa, sonra sağ duvara değenler arkadan öne, ön duvara değenler sağdan sola, sol duvara değenler
    önden arkaya, en son hiçbir dış kenara değmeyenler. Bir oda bir yana değer: o yanda, kenarına dik izdüşümü örtüşen başka oda yoksa."""
    if baslangic not in ({"x": "min", "y": "max"}, {"x": "min", "y": "min"}):
        raise Desteklenmiyor(f"dizilim başlangıcı {baslangic}; rehber yalnız arka-sol ve ön-sol köşeden dizer")
    if baslangic["y"] == "min":                 # ön-sol (Motor'un varsayılanı): planın y'si aynalanır, sıra aynı kuralla (ön duvar soldan sağa, sağ
        ayna = [dict(o, poligon=[[q[0], -q[1]] for q in o["poligon"]]) for o in odalar]   # duvar önden arkaya, arka sağdan sola, sol arkadan öne)
        return oda_sirasi(ayna, {"x": "min", "y": "max"})
    kapali = [o for o in odalar if not o.get("acik")]
    adlar = {o["ad"] for o in kapali}
    birles = {"ANTRE": "HOL"} if {"ANTRE", "HOL"} <= adlar else {}
    ana = [o["ad"] for o in kapali if o["ad"] not in birles]

    def kutu(ad):
        ps = [q for o in kapali if o["ad"] in [ad] + [b for b, h in birles.items() if h == ad] for q in o["poligon"]]
        return min(q[0] for q in ps), max(q[0] for q in ps), min(q[1] for q in ps), max(q[1] for q in ps)

    K = {a: kutu(a) for a in ana}
    ortus = lambda a0, a1, b0, b1: min(a1, b1) - max(a0, b0) > 1

    def deger(a, yan):
        x0, x1, y0, y1 = K[a]
        for b, (u0, u1, v0, v1) in K.items():
            if b == a:
                continue
            if yan == "arka" and v0 >= y1 - 1 and ortus(x0, x1, u0, u1):
                return False
            if yan == "on" and v1 <= y0 + 1 and ortus(x0, x1, u0, u1):
                return False
            if yan == "sag" and u0 >= x1 - 1 and ortus(y0, y1, v0, v1):
                return False
            if yan == "sol" and u1 <= x0 + 1 and ortus(y0, y1, v0, v1):
                return False
        return True

    sira = []
    for yan, anahtar in (("arka", lambda a: K[a][0]), ("sag", lambda a: -K[a][3]), ("on", lambda a: -K[a][1]), ("sol", lambda a: K[a][2])):
        sira += sorted((a for a in ana if a not in sira and deger(a, yan)), key=anahtar)
    sira += sorted((a for a in ana if a not in sira), key=lambda a: math.hypot(K[a][0], K[a][3]))
    return sira, birles


def dikdortgenler(pol: list) -> list[list[float]]:
    """Dik açılı poligon → x dilimlerine bölünmüş dikdörtgenler [x0, y0, x1, y1]."""
    xs = sorted(set(q[0] for q in pol))
    kenar = [(a, b) for a, b in zip(pol, pol[1:] + pol[:1]) if a[1] == b[1]]
    out = []
    for xa, xb in zip(xs, xs[1:]):
        xm = (xa + xb) / 2
        kes = sorted(a[1] for a, b in kenar if min(a[0], b[0]) <= xm <= max(a[0], b[0]))
        for ya, yb in zip(kes[::2], kes[1::2]):
            out.append([xa, ya, xb, yb])
    return out


def birlestir(araliklar: list[list[float]], tol: float = 0.6) -> list[list[float]]:
    out = []
    for a0, a1 in sorted(araliklar):
        if out and a0 <= out[-1][1] + tol:
            out[-1][1] = max(out[-1][1], a1)
        else:
            out.append([a0, a1])
    return out


def cikar(araliklar: list[list[float]], kes: list[list[float]]) -> list[list[float]]:
    out = [list(a) for a in araliklar]
    for k0, k1 in kes:
        yeni = []
        for a0, a1 in out:
            if k1 <= a0 or k0 >= a1:
                yeni.append([a0, a1])
                continue
            if k0 > a0:
                yeni.append([a0, k0])
            if k1 < a1:
                yeni.append([k1, a1])
        out = yeni
    return [a for a in out if a[1] - a[0] > 1]


def _r(v, n=2):
    v = round(float(v), n)
    return int(v) if v == int(v) else v


def _mahyada_hizala(yuz: dict, kap_cm: float, RF: dict) -> tuple[list[str], list[str]]:
    """Mahyada buluşan yüzlerin levhaları aynı çizgileri izler; hadveleri mahyada karşılaşır (BK-109; Lokman, 3 Aralık 2026 05:03:45 UTC:
    "bu seferde mahya doğru çatı sacları bir birlerini karşılamıyor"; 05:04:22 UTC: "çatı saclarının hadveleri birbirlerini karşılamıyor";
    05:19:28 UTC: "montajcı bir taraftan başlar en sona geldiğinde sac uzun kalırsa keser … sen trapez sacları aynı taraftan başlayıp
    özellikle ön cepheden başlaman gerekiyor arkaya doğru dizmelisin").

    Kitabın çok düzlemli dizilimi her yüzü kendi saçağına bakanın solundan başlatır: mahyanın iki yanındaki yüz ters uçlardan başlar ve
    çatının boyu levhanın kapattığının katı değilse hadveler kaçık kalır. Kural: aynı eksende dizilen ve eksene paralel bir kenarı (mahya)
    paylaşan yüzler tek dizilimdir. Dizilim, grubun en uzun mahyasının kalkandaki ucundan başlar (iki ucu da kalkandaysa ya da hiçbiri
    değilse küçük uçtan; tek parça beşikteki gibi). O uçtan başlayan yüzün dizilimi aynen kalır; grubun öteki yüzleri onun levha çizgilerini
    izler: yüzün kendi ucu çizgideyse oradan başlar, değilse `serit.faz` çizgilerin geçtiği noktadır ve ilk levha enine kesilir.
    Yönü ve çizgileri zaten aynı olan yüze dokunulmaz.

    Mahya, iki yüzün aynı yükseklikte buluştuğu kenardır. Planda üst üste gelen ama yüksekliği farklı iki kenar mahya değildir: 90 m² evde
    ön veranda çatısının mahyası planda ana çatının mahyasının hizasındadır ve ana çatının kalkan saçağının altına 29 cm girer; iki çatı
    ayrıdır, veranda çatısı kendi ön ucundan tam levhayla başlar (`RF`: çatıların eğimi; yükseklik yüzün `E`, `d` ve eğiminden).

    Önden arkaya dizilen yüz (dizilim ekseni y) ön uçtan başlar, arkaya doğru dizilir (aynı söz: "özellikle ön cepheden başlaman
    gerekiyor arkaya doğru dizmelisin"; ön = planın küçük y ucu): mahya paylaşmayan yüz (veranda çatısının tek yüzü) kendi ön ucundan,
    mahyalı grup (arka verandanın beşiği) mahyanın ön ucundan. Kesilen son levha arkadaki kalkanda kalır.
    Kural trapez sac içindir (Lokman'ın sözü "trapez çatı sac kaplamaları"); çağıran yalnız trapez sacta çağırır.
    Dönen: (mahyada hizalanan yüzlerin adları, önden başlatılan yüzlerin adları); rehberin yazısı için."""
    ek = lambda Y: 0 if Y["eksen"] == "x" else 1                                # noqa: E731  dizilim ekseninin poly'deki sırası
    uc = lambda Y: (min(q[ek(Y)] for q in Y["poly"]), max(q[ek(Y)] for q in Y["poly"]))   # noqa: E731

    def kenarlar(Y):                                                            # eksene paralel kenarlar: (sabit koordinat, baş, son)
        e, P = ek(Y), Y["poly"]
        return [(a[1 - e], min(a[e], b[e]), max(a[e], b[e])) for a, b in zip(P, P[1:] + P[:1])
                if abs(a[1 - e] - b[1 - e]) < 0.05 and abs(a[e] - b[e]) > 1]

    def yuk(Y, c, v):                                                           # yüzün (sabit koordinat c, eksende v) noktasındaki yüksekliği
        q = (v, c) if ek(Y) == 0 else (c, v)
        return ((q[0] - Y["E"][0]) * Y["d"][0] + (q[1] - Y["E"][1]) * Y["d"][1]) * RF[Y["R"]]["tan"]

    ks, mahya = list(yuz), []
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            if yuz[a]["eksen"] != yuz[b]["eksen"]:
                continue
            for c1, l1, h1 in kenarlar(yuz[a]):
                for c2, l2, h2 in kenarlar(yuz[b]):
                    orta = (max(l1, l2) + min(h1, h2)) / 2
                    if abs(c1 - c2) < 0.5 and min(h1, h2) - max(l1, l2) > 1 and abs(yuk(yuz[a], c1, orta) - yuk(yuz[b], c2, orta)) < 1:
                        mahya.append((min(h1, h2) - max(l1, l2), max(l1, l2), min(h1, h2), a, b))
    grup = {k: k for k in ks}

    def kok(k):
        while grup[k] != k:
            k = grup[k]
        return k
    for _b, _l, _h, a, b in mahya:
        grup[kok(b)] = kok(a)
    degisen, onden = [], []
    for g in dict.fromkeys(kok(k) for k in ks):
        ms = [m for m in mahya if kok(m[3]) == g]
        if not ms:
            continue
        _boy, lo, hi, a, b = max(ms, key=lambda m: (round(m[0], 1), -m[1]))
        kalkanda = lambda v, j: all(abs(uc(yuz[k])[j] - v) < 1.5 for k in (a, b))   # noqa: E731  mahyanın ucu iki yüzün de ucunda
        ony = yuz[a]["eksen"] == "y"                                            # önden arkaya dizilen grup her zaman ön uçtan başlar
        yon0 = 1 if ony or kalkanda(lo, 0) or not kalkanda(hi, 1) else -1
        sa, sb = yuz[a]["serit"], yuz[b]["serit"]
        ref = a if (sa["yon"] == sb["yon"] and not ony) or sa["yon"] == yon0 else b   # ikisi aynı yöndeyse dizilim zaten ortak: yön aynen
        if ony and yuz[ref]["serit"]["yon"] != 1:
            # grubun yüzleri arkadan başlıyor (ör. arka verandanın beşiği dış kalkandan): dizilim mahyanın ön ucundan başlar, arkaya gider;
            # kesilen son levha arkadaki kalkanda, alın sacının altında kalır
            ref = min((a, b), key=lambda k: abs(uc(yuz[k])[0] - lo))
            S, (u0, u1) = yuz[ref]["serit"], uc(yuz[ref])
            yuz[ref]["serit"] = {"ad": S["ad"], "bas": _r(u0), "son": _r(u1), "yon": 1, **({} if abs(u0 - lo) <= 0.5 else {"faz": _r(lo)})}
            onden.append(yuz[ref]["ad"])
        R = yuz[ref]["serit"]
        faz, yon = R.get("faz", R["bas"]), R["yon"]
        for k in ks:
            if kok(k) != g or k == ref:
                continue
            S = yuz[k]["serit"]
            kay = (S.get("faz", S["bas"]) - faz) / kap_cm
            if S["yon"] == yon and abs(kay - round(kay)) * kap_cm < 0.05:
                continue
            bas, son = uc(yuz[k]) if yon > 0 else uc(yuz[k])[::-1]
            cizgi = faz + round((bas - faz) / kap_cm) * kap_cm                  # yüzün ucuna en yakın levha çizgisi
            yuz[k]["serit"] = ({"ad": S["ad"], "bas": _r(cizgi), "son": _r(son), "yon": yon} if abs(bas - cizgi) <= 0.5 else
                               {"ad": S["ad"], "bas": _r(bas), "son": _r(son), "yon": yon, "faz": _r(faz)})
            (onden if ony and S["yon"] != yon else degisen).append(yuz[k]["ad"])
    for k in ks:
        S = yuz[k]["serit"]
        if yuz[k]["eksen"] == "y" and S["yon"] < 0 and not any(k in m[3:] for m in mahya):
            yuz[k]["serit"] = {"ad": S["ad"], "bas": S["son"], "son": S["bas"], "yon": 1}
            onden.append(yuz[k]["ad"])
    return degisen, onden


def ifc_kutulari(ifc_yolu: Path, desen: str) -> dict[str, tuple]:
    """Kart modelinde adı desene uyan parçaların kutusu (cm): {ad: (x0, y0, z0, x1, y1, z1)}."""
    import ifcopenshell
    import ifcopenshell.geom
    import numpy as np

    f = ifcopenshell.open(str(ifc_yolu))
    st = ifcopenshell.geom.settings()
    st.set(st.USE_WORLD_COORDS, True)
    out = {}
    for p in f.by_type("IfcProduct"):
        n = p.Name or ""
        if not re.match(desen, n):
            continue
        try:
            s = ifcopenshell.geom.create_shape(st, p)
        except Exception:                                     # montaj grubu (makas): üyeleri ayrı
            continue
        v = np.array(s.geometry.verts).reshape(-1, 3) * 100
        if len(v):
            lo, hi = v.min(0), v.max(0)
            out[n] = tuple(round(float(t), 2) for t in (*lo, *hi))
    return out


def ifc_parcalar(ifc_yolu: Path, desen: str) -> dict[str, dict]:
    """Kart modelinde adı desene uyan ve kartı olan parçaların parça seti (`PortatifEv_Parca`: KartKodu, alt çerçevede Duvar ve Cerceve):
    {ad: set}."""
    import ifcopenshell
    import ifcopenshell.util.element as ue
    from motor.kart_model import PARCA_SETI

    f = ifcopenshell.open(str(ifc_yolu))
    return {p.Name: ps for p in f.by_type("IfcProduct") if re.match(desen, p.Name or "") and (ps := ue.get_psets(p).get(PARCA_SETI, {})).get("KartKodu")}


PI = 3.141592654     # dönüş açısı veride dokuz ondalıkla: 15 haneli π numara maskesine (`beyin/numara.py`) takılır; fark 4e-10 rad


def baslik_alani(plan) -> str:
    """Rehberin başlığındaki alan (D-95; Lokman, 14 Kasım 2026 21:01 UTC: "biz verandayıda net alana alır sayarız", "biz çatı ile
    kapattığımız her yeri bürütten sayarız"): ön onay antedinin yazısı (`dxf_out.alan_yazisi`, tek kaynak, D-28 madde 1). Brüt çatının
    örttüğü oturum (yükleme listesinin `bina_m2`'si, D-49); net bütün mahaller, veranda, giriş nişi ve balkon dahil. Sahnenin genel bakış
    etiketi (rozet) brütü yazar ("her zaman brüt m² ile hesaplarız", 21:07:29)."""
    from motor import dxf_out
    return dxf_out.alan_yazisi(plan)


def kur(ie: dict, kart: Path, kart_kodu: str, L: list[dict], kod: str) -> dict:
    """Rehberin verisi. `kart`: kart modeli klasörü (`<kart_kodu>_model.ifc`, `<kart_kodu>_kart_sayim.json`); `L`: liste satırları;
    `kod`: rehberde görünen kod (TK-01, AP-19)."""
    from motor import geometry as G
    from motor import ifc_uret
    from motor import prefabrik_liste as LU
    from motor.prefabrik_liste import _pr, kurallari_oku

    from . import capraz, girinti
    from . import ek_inis as EKI            # BK-164 (D-274): listedeki 5. ve 6. dere inişi
    from . import sac_sozleri as SS         # BK-109: sac parçalarının yazıları tek yerde

    from . import parapet as PRP           # BK-156 (D-266): parapetli kırma çatı; duvarlar vekil beşik çatıyla bu işlevden, çatı ek parça
    if PRP.gerekli(ie):
        return PRP.kur(kur(PRP.vekil(ie), kart, kart_kodu, L, kod), ie, Desteklenmiyor, L)
    kart = Path(kart)
    SAYIM = json.loads((kart / f"{kart_kodu}_kart_sayim.json").read_text(encoding="utf-8"))
    KARTLAR = {k["kod"]: k for k in json.loads((KOK / "kurallar" / "urun" / "kartlar.json").read_text(encoding="utf-8"))["kartlar"]}
    ie = G.vadili_veranda(ie)                      # BK-140 (D-244): saçak duvarındaki veranda beşiği ana çatının cumbası
    cati = ie.get("cati") or {}
    TIP = cati.get("tip", "besik")
    if TIP not in ("besik", "besik_cumba"):
        raise Desteklenmiyor(f"çatı {TIP}; rehber beşik ve beşik + çapraz cumba çatıyı kurar")
    plan = G.kur(ie)
    GIR = plan.girintili                        # İE-24: girintili gövde (TK-03'ün Z'si); çatısı çizimdeki çatıdan (`girinti.py`)
    HZ = ifc_uret.hazirla(ie)
    CAP = bool((HZ.get("cati_serit") or {}).get("capraz"))    # İE-15 K6: beşik + çıkıntısız çapraz cumba (TK-04); çatısı `capraz.py`
    CZG = any(q_.get("rol") == "capraz" for q_ in (HZ.get("cati_serit") or {}).get("parcalar", []))   # BK-116: girintili gövdenin çapraz
    if TIP == "besik_cumba" and not CAP:                                                               # cumbası (`cati.capraz_cumbalar`); `girinti.py`
        raise Desteklenmiyor("beşik + cumba çatı çapraz cumba olarak kurulmadı (`motor/cati_capraz.py`)")
    TPV = [v for v in HZ.get("dis_verandalar") or [] if (v.get("cati") or {}).get("tip") == "teras_paneli"]   # sundurma paneli (D-52, D-133)
    from motor import cati_serit as CS
    MAH = CS.mahal_catilari_var(ie)
    # BK-106 (D-198): beşik + çapraz cumbalı çatıda gömme verandanın tek eğimli paneli. Panel, sac, damlalık ve kapamalar sundurma panelinin
    # onaylı parçalarıyla çizilir (D-133); kot ve kirişler Motor'un çatı tanımından
    VPN = ([m for m in HZ["cati_serit"].get("mahal_catilari", []) if m.get("tip") == "tek_yon"]
           if (HZ.get("cati_serit") or {}).get("tip") == "besik_cumba" else [])
    # BK-112: dikdörtgen gövde, mahya y yönünde (makaslar x'e paralel), çatı tanımı ana çatı + paralel cumba (71 m² 2+1: salonun
    # önünde cumba, verandada tek eğimli panel). Çatı girintili gövdenin koduyla x ↔ y aynasında kurulur (`girinti.py`, `eksen.py`)
    PCU = (TIP == "besik" and cati.get("makas_ekseni", "x") == "x" and not GIR and not CAP
           and any(q.get("rol") != "ana" for q in (HZ.get("cati_serit") or {}).get("parcalar", [])))
    if PCU:
        VPN = [m for m in HZ["cati_serit"].get("mahal_catilari", []) if m.get("tip") == "tek_yon"]
        HZ["govde"] = HZ.get("govde") or [[0, 0], [HZ["bina"]["W"], 0], [HZ["bina"]["W"], HZ["bina"]["H"]], [0, HZ["bina"]["H"]]]
        GIR = True
    # BK-116 (D-209): köşeyi dönen veranda paneli (`mahal_catilari` tip `kose_paneli`; girintili gövdenin beşiği). İki kol, köşede çapraz
    # birleşim; her kol 53 m² evin onaylı paneliyle çizilir (D-198)
    VPK = [m for m in (HZ.get("cati_serit") or {}).get("mahal_catilari", []) if m.get("tip") == "tek_yon" and m.get("kose")] if not VPN else []
    MAHAL_AD = {m["ad"] for m in (HZ.get("cati_serit") or {}).get("mahal_catilari", [])}
    OSB_VAR = "osb" in kucuk(((ie.get("ozellikler") or {}).get("Çatı Kaplaması") or ""))    # OSB + nem bariyeri + trapez sac (D-74 opsiyonu)             # İE-17 PR-2 köşe kırması (AP-24, 63 m²): mahalin kendi çatısı; ana çatı yine tek şerit
    DUZ = (TIP == "besik" and cati.get("makas_ekseni", "x") == "y" and not (GIR or CAP) and (not HZ.get("cati_serit") or MAH)
           and len(TPV) == len(HZ.get("dis_verandalar") or []))
    if DUZ:                                     # dikdörtgen gövde, mahya x yönünde (80 m², PA-48): çatısı girintili gövdeninki gibi tek şeritli
        from motor import cati_serit as CS      # çatı tanımından (`cati_serit.tanim`; çizim, liste ve kart modeli aynı makas yerleri). Sundurma
        ie_ = {k: v for k, v in ie.items() if k != "verandalar"}   # paneli ana çatının parçası değil: tanım verandasız plandan, panel ayrıca
        HZ["cati_serit"] = dict(CS.tanim(G.kur(ie_), ie_), duz_govde=True)
        HZ["govde"] = HZ.get("govde") or [[0, 0], [HZ["bina"]["W"], 0], [HZ["bina"]["W"], HZ["bina"]["H"]], [0, HZ["bina"]["H"]]]
        GIR = True
    if cati.get("makas_ekseni", "x") != "x" and not (GIR or CAP):
        raise Desteklenmiyor("mahya x yönünde (makaslar y'ye paralel); rehber şimdilik mahyası y yönündeki beşiği kurar")
    GV = HZ.get("veranda")                      # gömme veranda: gövdenin içinde, ana çatının altında (AP-19)
    if GV and GV.get("tip") != "bina_ici":
        raise Desteklenmiyor(f"veranda {GV.get('tip')}; rehber gövdenin içindeki ve gövdeden taşan verandayı kurar")
    W, DY, H = HZ["bina"]["W"], HZ["bina"]["H"], HZ["bina"]["duvar_h"]
    from shapely.geometry import LineString, Point, Polygon, box
    if GIR:
        SINIR = Polygon(HZ["govde"]).exterior
    TAN, SC = float(cati.get("egim_yuzde", 33)) / 100, float(cati.get("sacak_cm", 30))
    EGIM_D = math.degrees(math.atan(TAN))
    COS = 1 / math.sqrt(1 + TAN * TAN)
    OZ = {kucuk(k): v for k, v in (ie.get("ozellikler") or {}).items()}
    ASMA = "ters" not in kucuk(OZ.get("tavan", OZ.get("tavan şekli", "asma")))      # liste üretecinin okuyuşu: ters değilse asma dizme
    VER = [v for v in HZ.get("dis_verandalar") or [] if v not in TPV]
    for v in TPV:
        if v["cephe"] not in ("on", "arka"):
            raise Desteklenmiyor(f"{v['ad']}: sundurma paneli {v['cephe']} cephede; rehber ön ve arka cephedekini kurar")
    for v in VER:
        c = v["cati"]
        if v["cephe"] not in ("on", "arka") or c.get("tip") != "besik" or c["mahya"][0][0] != c["mahya"][1][0]:
            raise Desteklenmiyor(f"{v['ad']}: cephe {v['cephe']}, çatı {c.get('tip')}; rehber ön ve arka cephede ana çatıya paralel beşiği kurar")
    # kart modelinin IFC'sinden okunan parçalar: makas alt başlıkları, aşıklar, inişler; taşan verandanın aşıkları (K5b); saçak omegası (CK-01; D-39)
    DESEN = {"IFC": r"MAKAS_\d+_ALT_BASLIK|ASIK_\d+|INIS_\d+", "VASIK": r"VERANDA_ASIK_\d+", "SOM": r"(?:VERANDA_)?SACAK_OMEGASI_\d+",
             "Z": r"(?:VERANDA_)?BAS_MAKAS_Z_\d+"}
    IFC_ = ifc_kutulari(kart / f"{kart_kodu}_model.ifc", "^(?:" + "|".join(DESEN.values()) + ")$")
    IFC, VASIK, SOM, ZB = ({n: k for n, k in IFC_.items() if re.fullmatch(DESEN[a], n)} for a in ("IFC", "VASIK", "SOM", "Z"))
    PARCA = ifc_parcalar(kart / f"{kart_kodu}_model.ifc", r"^(H_PANO_EKI_IC_\d+|BAGLANTI_B\d+_\d+|ALT_CERCEVE_\d+)$")
    KART_IFC = {ad: ps["KartKodu"] for ad, ps in PARCA.items()}                         # iç H'ların kartı modelden
    ALT_KART = defaultdict(set)                                                         # alt çerçevenin kartı modelden (duvar → kart)
    for ad, ps in PARCA.items():
        if ad.startswith("ALT_CERCEVE_"):
            ALT_KART[ps.get("Duvar")].add(ps["KartKodu"])
    if any(len(v) > 1 for v in ALT_KART.values()):
        raise Desteklenmiyor(f"alt çerçeve bir duvar türünde birden çok kartta ({dict(ALT_KART)}); rehber duvar türü başına tek kart bağlar")
    ALT_KART = {d: next(iter(v)) for d, v in ALT_KART.items()}

    # ---------- liste ----------
    METAL_TAHTA = "Metal tahta"                              # BK-111, D-204: ters mahyanın kenarına gelen parçanın listedeki adı

    def satirlar(on, olcu=None):
        return [s for s in L if s["kalem"].startswith(on) and (olcu is None or s["olcu"] == olcu)]

    def adet(on, olcu=None):
        return sum(s["adet"] or 0 for s in satirlar(on, olcu))

    def ls(on, olcu=None, ad=None):
        """Kimlik kartındaki "Liste" satırı: kalem ölçü · adet."""
        ss = satirlar(on, olcu)
        if not ss:
            return "listede satırı yok"
        b = ss[0]["birim"]
        olc = ss[0]["olcu"] if len({s["olcu"] for s in ss}) == 1 and ss[0]["olcu"] not in ("adet", "metre", "paket", "kova") else ""
        return f"{ad or ss[0]['kalem']}{' ' + olc if olc else ''} · {fmt(sum(s['adet'] or 0 for s in ss))} {'m' if b == 'metre' else 'adet'}"

    def R(k, ad, v, src):
        return [k, ad, v, src]

    def I(ad, v):
        return ["-", ad, v]

    def LR(on, olcu=None, ad=None):
        ss = satirlar(on, olcu)
        if not ss:
            return None
        b = ss[0]["birim"]
        olc = ss[0]["olcu"] if len({s["olcu"] for s in ss}) == 1 and ss[0]["olcu"] not in ("adet", "metre", "paket", "kova") else ""
        return R(None, ad or f"{ss[0]['kalem']}{' ' + olc if olc else ''}", f"{fmt(sum(s['adet'] or 0 for s in ss))} {'m' if b == 'metre' else 'adet'}", "liste")

    # ---------- kartlar ----------
    KK = {kat: k["kod"] for k in SAYIM["kartlar"] for kat in (k.get("katalog_kodlari") or {})}
    HT = {h["parca"]: h for h in SAYIM["h_turu"]}
    GOR = {g["parca"]: g["asil"] for g in SAYIM["gorunum"]}
    cards = {k: {"ad": v["ad"], "olcu": v.get("olcu"), "ifc": v.get("ifc"), "birim": v.get("birim")} for k, v in KARTLAR.items()}

    # ---------- odalar ----------
    odalar = [dict(o, acik=False) for o in HZ["odalar"]]
    SIRA, BIRLES = oda_sirasi(odalar, SAYIM["yerlesim"]["baslangic"])
    RH = rehber_anahtarlari(ie, SIRA, bool(HZ.get("kubbeler")))                 # evin rehbere özgü seçimleri (BK-89, D-164)
    # D-232: `panel_kenar_saci` anahtarlı evde listede panel kenar sacları rehberdeki adlarla (Lokman kart 8 Aralık 2026 22:13:00 UTC)
    SSA, SKA = (("Panel sıfır saçak sacı", "Sundurma yan kapama") if RH.get("panel_kenar_saci") == "sundurma_saclari"
                else ("Özel büküm saçak sacı", "Sundurma kapama"))
    D212 = RH.get("surum") == "D-212"                                           # BK-117 (D-212): yalnız bu evde açık düzeltmeler
    BMK = RH.get("bas_makas_omegasi") in ("kulak_kesik", "kulak_kesik_verandada")   # saçağa çıkan baş makas omegasında iç kulak kesik
    BMK_V = RH.get("bas_makas_omegasi") == "kulak_kesik_verandada"             # gömme verandanın üstü de gövde dışı (71 m², 8.12.2026)
    ICB = RH.get("ic_bas_makas_omegasi") == "yok"                               # D-220: gövdenin içinde, altında destek olmayan baş makas omegası yok
    OKT = RH.get("osb_kalkan_ucu") == "tam"                                     # D-220: cumba mahyasının ötesinde ana çatı yüzünün OSB'si kalkana kadar
    AUC = RH.get("alin_ucu") == "catiya_gore"                                   # D-220 (Karar 5): ucu cumba mahyasına dayanan kalkanda alın sacı çatıya göre kesilir, 5 cm uzar
    LMB = RH.get("ic_kapi") == "lambali"                                        # D-255 (BK-148): iç kapı kanadı lambalı (yalnız bu anahtarı yazan ev; 63 m²)
    KBV = RH.get("kartsiz_parca") == "var_olan_kart"                            # D-222 (BK-127): kartsız 84 parçaya var olan kart (yalnız bu anahtarı yazan ev; 63 m²)
    SOA = RH.get("sacak_saci") == "omega_altinda"                               # D-220: saçak altı saçak omegasının 1 mm altında, alın o kadar uzun
    ADIMSIZ = list(RH.get("adimsiz_oda", []))  # kendi adımı olmayan odalar (BK-97, D-181): duvarları önceki odalarla kurulur
    if "oda_sirasi" in RH:
        SIRA = list(RH["oda_sirasi"])
    KARKASLI_KUBBE = RH.get("kubbe") == "karkasli_pano"
    POLY = {o["ad"]: o for o in odalar}
    ODA = []                                   # (ana ad, kimlik, rehberdeki ad, adım); adımsız odanın adımı None, sonda
    for i, ad in enumerate(SIRA):
        ODA.append((ad, oda_kimligi(ad), oda_adi(ad, [b for b, h in BIRLES.items() if h == ad]), 2 + i))
    N_ODA = len(ODA)                           # oda adımlarının sayısı
    for ad in ADIMSIZ:
        ODA.append((ad, oda_kimligi(ad), oda_adi(ad, [b for b, h in BIRLES.items() if h == ad]), None))
    ADIM_ODA = {ad: s for ad, _, _, s in ODA}
    KIM = {ad: k for ad, k, _, _ in ODA}

    def oda_bul(pt):
        for ad, o in POLY.items():
            if icinde(pt, o["poligon"]):
                return BIRLES.get(ad, ad)
        return None

    def oda_sec(probes):
        bul = [o for o in (oda_bul(q) for q in probes) if o]
        adimli = [o for o in bul if ADIM_ODA[o] is not None]
        if bul and not adimli:                 # parça yalnız adımsız odaya değiyor: o odanın kendi işi var, adımsız yazılamaz
            raise Desteklenmiyor(f"`rehber.adimsiz_oda`: {bul[0]} odasına düşen pano, H ya da direk var; odanın kendi adımı olmalı")
        return min(adimli, key=lambda o: ADIM_ODA[o]) if adimli else SIRA[-1]

    # ---------- adımlar ----------
    BIRLESIM = RH.get("cati_birlesimi") == "standart"        # köşe kırmasının birleşim parçaları (BK-100, D-189; `girinti._birlesimler`)
    BIRLESIM_K = RH.get("cati_birlesimi") == "kalkan_damlaligi"   # yalnız kalkan duvarının Z damlalığı (71 m², Lokman 8.12.2026 07:51:46 UTC)
    S = {"alt": 1}
    sira = ((["veranda"] if VER or GV or TPV else []) + ["omega", "makas", "kalkan", "tomega", "alcipan", "izo", "asik"] +
            (["osb"] if OSB_VAR else []) + ["sacak", "dere"] +
            (["tersmahya"] if CAP or BIRLESIM or CZG else []) + ["kaplama", "alin"] + (["sundurma"] if TPV or VPN or VPK else []) + ["dograma"])     # çapraz cumbada dere hatlarına ters mahya (62 m²'deki gibi); BK-100: vadi hattına
    for i, k in enumerate(sira):
        S[k] = 2 + N_ODA + i
    N = S["dograma"]

    # ---------- ek parçalar: köşe kırmasının mahal çatısı (kart modelinden) ve kubbe (orijinal üretim çizimleri; `ek.py`) ----------
    from . import ek as EKM
    UM = EKM.uretim_esleme(ie)                # çatı makasları orijinal üretim çizimlerinden (evin kaydı varsa; Lokman, 26 Kasım 2026)
    MKAY = {}                                 # köşe kırmasının çatısı üretim makaslarıyla birlikte kayar (Soru 14 ve Soru 16; `ek.mahal_kaymalari`)
    # köşe kırmasının makasları (çatı tanımında `makaslar`) üretim makaslarıyla kurulur (63 m²); 71 m²'nin verandası makassız tek eğimli panel
    UMK = bool(UM) and any("makaslar" in mc for mc in (HZ.get("cati_serit") or {}).get("mahal_catilari", []))
    if UMK and MAHAL_AD:
        from . import girinti as _gir
        _T = HZ["cati_serit"]
        MKAY = EKM.mahal_kaymalari(UM, _T, {mc["ad"]: [m_ for m_ in ifc_uret._kirma_mahal_makaslari(mc, _T) if m_["rol"] == "kisa"]
                                            for mc in _T.get("mahal_catilari", [])}, _gir.BAS, Desteklenmiyor)
    EK, EK_ATLA = EKM.mahal(kart / f"{kart_kodu}_model.ifc", MAHAL_AD, ls, makassiz=UMK, dz=EKM.MAHAL_DZ if UMK else 0.0, yuzsuz=UMK,
                            dx=MKAY)
    MAHAL_SACAK = RH.get("mahal_sacagi") == "standart"       # köşe kırmasının saçağı ana çatınınki gibi (BK-99, D-187; `girinti._mahal_sacaklari`)
    if MAHAL_SACAK:
        if not (MAHAL_AD and UM and GIR and not CAP):
            raise Desteklenmiyor("`rehber.mahal_sacagi` yalnız çatısı üretim makaslarıyla kurulan köşe kırmalı evde yazılır")
        EK = [e for e in EK if e["adim"] != "dere"]          # kart modelinin kutu deresi ve inişi çizilmez; standart dere şablondan
    if BIRLESIM and not MAHAL_SACAK:
        raise Desteklenmiyor("`rehber.cati_birlesimi` yalnız `rehber.mahal_sacagi: \"standart\"` yazan köşe kırmalı evde yazılır")
    _kss = sorted({s_["olcu"] for s_ in satirlar("Kubbe saçak sacı")})          # kubbenin saçak payı listedeki satırın ölçüsünden (`ek.kubbe_sacak_payi`)
    if KARKASLI_KUBBE and len(_kss) != 1:
        raise Desteklenmiyor(f"karkaslı kubbenin saçak payı yükleme listesindeki kubbe saçak sacı satırından okunur; listede {len(_kss)} ölçü var"
                             + (f": {', '.join(_kss)}" if _kss else ""))
    _ek_k, _ = EKM.kubbe(HZ, kart / f"{kart_kodu}_model.ifc", ls, karkasli=KARKASLI_KUBBE, sacak_saci_olcusu=_kss[0] if _kss else None,
                         on_penceresi_bina_kodu=RH.get("kubbe_on_penceresi") == "bina_kodu")
    if KARKASLI_KUBBE and not OSB_VAR:                                         # BK-116: ana çatısında OSB olmayan evde (trapez sac) "OSB ve nem bariyeri"
        for e_ in _ek_k:                                                       # adımı yok; kubbenin OSB'si ve membranı çatı kaplaması adımında gelir
            if e_["adim"] == "osb":
                e_["adim"] = "kaplama"
    EK += _ek_k
    if HZ.get("kubbeler"):                    # kubbenin duvarları kubbenin mahalinin (oda) adımında
        kb_ = HZ["kubbeler"][0]
        kx, ky = (kb_["taban"][0] - 30, (kb_["taban"][1] + kb_["taban"][3]) / 2)
        kubbe_adim = ADIM_ODA[oda_bul((kx, ky)) or SIRA[-1]]
        if kubbe_adim is None:
            raise Desteklenmiyor("`rehber.adimsiz_oda`: kubbenin odası adımsız yazılamaz; kubbenin duvarları o odanın adımında kurulur")
    for e in EK:
        e["adim"] = kubbe_adim if e["adim"] == "kubbe_duvar" else S[e["adim"]]

    # ---------- panolar, H'lar, köşe direkleri ----------
    PL = [(d, p) for d in plan.duvarlar for p in d.panolar
          if not (p.acilim is not None and p.acilim.tur == "kubbe")]    # BK-46: kubbenin tabanı düz duvarda boşluk; kubbe ayrıca (`kubbe_verisi`)
    assert len(PL) == len(HZ["panolar"])
    oge = defaultdict(list)                    # oda → [(merkez, tür, kayıt)]
    panels = []
    for pr, (d, pp) in zip(HZ["panolar"], PL):
        x0, y0, x1, y1 = pr["rect"]
        o = "h" if pr["yon"] == "x" else "v"
        op, ops = None, []
        for a, ac_ in zip(pr["acikliklar"], pp.aciklar):        # D-46: karkaslı panoda birden çok açıklık (IFC'deki sırayla)
            A = HZ["acikliklar"][a["aciklik"]]
            if A["tur"] == "pencere":
                op = {"kind": "win", "size": A["olcu"].replace("x", "/"), "a0": A["a0"], "a1": A["a1"], "s": A["z0"], "top": A["z1"]}
                bol_ = ac_.bolmeler or (None if ac_.acilis else G.PENCERE_BOLMELERI.get(A["olcu"]))   # açıklığın kendi bölmeleri (İE-29), yoksa pencere kaydındaki (180/180: Lokman, 4 Aralık 2026 05:15:40 "bu kural nerede varsa değiştir")
                if bol_:                                         # rehber de ön onay çizimindeki gibi çizer
                    op["bolmeler"] = [dict(b_) for b_ in bol_]   # (Lokman, 2 Aralık 2026 08:04:57: "planda 3 kanat çizmiştik ama rehberde 2 kanat")
            elif A["alt_tur"] == "dis_kapi":
                op = {"kind": "door_ext", "a0": A["a0"], "a1": A["a1"], "s": 0, "top": A["z1"],
                      "mentese": "sol" if G.mentese_ucu(ac_) == 0 else "sag"}
            else:
                op = {"kind": "door", "a0": A["a0"], "a1": A["a1"], "s": 0, "top": A["z1"]}
            ops.append(op)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        probes = [(cx, y0 - 25), (cx, y1 + 25)] if o == "h" else [(x0 - 25, cy), (x1 + 25, cy)]
        if not any(oda_bul(q) for q in probes):                  # BK-116 (Lokman, 6 Aralık 2026 10:26:06 UTC: "aradaki 1 tane duvarı atlıyor"):
            ceyrek = [(x0 + (x1 - x0) * f_, cy_) for f_ in (0.25, 0.75) for cy_ in (y0 - 25, y1 + 25)] if o == "h" else \
                     [(cx_, y0 + (y1 - y0) * f_) for f_ in (0.25, 0.75) for cx_ in (x0 - 25, x1 + 25)]
            probes = ceyrek                                      # panonun ortasına iç duvar T ile giriyorsa orta nokta duvarın içine düşer; çeyrek noktalara bakılır
        oda = oda_sec(probes)
        k = {"id": f"P{pr['id']}", "rect": [_r(v) for v in pr["rect"]], "o": o, "t": _r(pr["kalinlik"]), "duvar": pr["tur"],
             "tur": "STD" if abs(pr["boy"] - 125.5) < 0.01 else "OZEL", "boy": _r(pr["boy"]), "card": KK.get(pr["kod"]),
             "ad": None if KK.get(pr["kod"]) else pr["kalem"], "op": op, "room": KIM[oda], "step": ADIM_ODA[oda]}
        if pp.karkasli:                                          # D-46: karkaslı kaplama duvar panosu (sahnede çelik karkaslı duvar gibi)
            k.update({"op": ops[0] if ops else None, "ops": ops, "karkas": True})
        panels.append(k)
        oge[oda].append(((cx, cy), 1, k))

    ic_panolar = [p for p in HZ["panolar"] if p["tur"] == "ic"]
    # İç duvar kalınlığı ve satır adındaki yazısı liste üretecinden (kaynak; D-28 madde 1): BK-18'den beri 100'lük de olabilir
    IC_MM = LU.ic_duvar_kalinligi_mm(LU.model_motor(copy.deepcopy(ie)), kurallari_oku())
    IC_KAL = LU.kalinlik_adi(IC_MM)

    def stub_bul(o, a, perp, t):
        # üçüncü duvar: önce iç duvar panoları; yoksa dış duvar panosu (giriş nişinin arka duvarı iki yan duvara T ile girer; 90 m² iç duvarı 100'lük ev)
        for p in ic_panolar + [q for q in HZ["panolar"] if q["tur"] != "ic"]:
            px0, py0, px1, py1 = p["rect"]
            if o == "h" and p["yon"] == "y" and abs((px0 + px1) / 2 - a) < 0.6:
                if abs(py0 - (perp + t / 2)) < 0.6:
                    return [0, 1], _r(px1 - px0)
                if abs(py1 - (perp - t / 2)) < 0.6:
                    return [0, -1], _r(px1 - px0)
            if o == "v" and p["yon"] == "x" and abs((py0 + py1) / 2 - a) < 0.6:
                if abs(px0 - (perp + t / 2)) < 0.6:
                    return [1, 0], _r(py1 - py0)
                if abs(px1 - (perp - t / 2)) < 0.6:
                    return [-1, 0], _r(py1 - py0)
        return None, None

    def kartsiz_dis_uclu_h() -> tuple[str, str]:
        """Kart modelinin kart vermediği dış duvar T'sinin (üçlü H) adı ve "Liste" satırı listeden (D-28 madde 1; kartsız panonun adı da
        listeden). Bugün 160'lık dış duvarda: D-60 listeye "3'lü H 160 × 160 × <iç>" satırını koydu, kimlik kartı yok (H-04/05/08/09
        100'lük dış duvarın); kart modeli parçayı "kural yok" bırakır. Ad boş kalırsa sayfa açılmaz (TK-05 r07, 9 Kasım 2026)."""
        adlar = sorted({s["kalem"] for s in L if re.fullmatch(r"3'lü H .+ \(dış duvar T'si\)", s["kalem"]) and (s["adet"] or 0) > 0})
        if len(adlar) != 1:
            raise Desteklenmiyor(f"kartsız dış duvar T'si: listede {len(adlar)} satır {adlar}; rehber adı tek satırdan alır")
        return adlar[0], ls(adlar[0])

    hs = []
    for i, e in enumerate(HZ.get("pano_ekleri") or []):
        x0, y0, x1, y1 = e["rect"]
        o = "h" if (y1 - y0) > (x1 - x0) else "v"
        t = _r((y1 - y0 if o == "h" else x1 - x0) - 2 * ifc_uret.H_PROFIL_TASMA_CM)
        a, perp = ((x0 + x1) / 2, (y0 + y1) / 2) if o == "h" else ((y0 + y1) / 2, (x0 + x1) / 2)
        dis, uclu = e["duvar"] == "dis", e["cins"] == "uclu"
        ad_ifc = f"H_{'UCLU' if uclu else 'PANO_EKI'}_{'DIS' if dis else 'IC'}_{i:03d}"
        h = HT.get(GOR.get(ad_ifc, ad_ifc))
        ad = liste = None
        if dis and h:
            card, tur = h["kart"], ("uclu_" if uclu else "") + h["tur"]
        elif dis and uclu:                                  # kartsız dış duvar T'si: iç H değil; dübelli (her dış H gibi), makasa denkliği kartsız okunmaz
            card, tur = None, "uclu_dubelli"
            ad, liste = kartsiz_dis_uclu_h()
        elif dis:
            raise Desteklenmiyor(f"{ad_ifc}: dış pano ekinin H'ı kart modelinde kartsız; rehber H türünü (kulaklı / dübelli) karttan okur")
        else:                                               # iç H: kartı modelden (60'lıkta H-03 / H-06, 100'lükte H-07 / H-10)
            card, tur = KART_IFC.get(GOR.get(ad_ifc, ad_ifc)), "uclu_standart" if uclu else "standart"
        stub, stub_t = stub_bul(o, a, perp, t) if uclu else (None, None)
        xy = [_r(a), _r(perp)] if o == "h" else [_r(perp), _r(a)]
        k = {"xy": xy, "o": o, "t": t, "tur": tur, "card": card, "ad": ad, "stub": stub, "stub_t": stub_t, **({"liste": liste} if liste else {})}
        probes = [(xy[0] + u, xy[1] + w) for u in (-t / 2 - 15, t / 2 + 15) for w in (-t / 2 - 15, t / 2 + 15)]
        oda = oda_sec(probes)
        k.update(room=KIM[oda], step=ADIM_ODA[oda])
        hs.append(k)
        oge[oda].append(((xy[0], xy[1]), 2, k))

    def devam(yon, kutu, uc, isaret):
        """Köşe kutusunun `uc` kenarından `yon` ekseninde (isaret yönünde) pano devam ediyor mu."""
        x0, y0, x1, y1 = kutu
        for p in HZ["panolar"]:
            px0, py0, px1, py1 = p["rect"]
            if p["yon"] != yon:
                continue
            if yon == "y" and min(px1, x1) - max(px0, x0) > 0.5 and abs((py0 if isaret > 0 else py1) - uc) < 0.6:
                return p
            if yon == "x" and min(py1, y1) - max(py0, y0) > 0.5 and abs((px0 if isaret > 0 else px1) - uc) < 0.6:
                return p
        return None

    posts = []
    for b in HZ["baglantilar"]:
        if b["kod"] not in ("B01", "B02"):                  # B03 / B05 üçlü H: H olarak (pano ekleri) çizilir
            continue
        x0, y0, x1, y1 = b["rect"]
        dx, dy = x1 - x0, y1 - y0
        if dy < dx:                                         # içeri giren duvar y boyunca, köşe kutusuna e kadar girer
            g = devam("y", b["rect"], y1, 1)
            dt = [0, 1] if g else [0, -1]
            g = g or devam("y", b["rect"], y0, -1)
            bt = devam("x", b["rect"], x1, 1)
            db = [1, 0] if bt else [-1, 0]
            bt = bt or devam("x", b["rect"], x0, -1)
            e = dy
            O = [x0 if db[0] > 0 else x1, y0 if dt[1] > 0 else y1]
            w, dep = g["kalinlik"], bt["kalinlik"]
            rect = [min(O[0], O[0] + db[0] * w), min(O[1], O[1] + dt[1] * dep), max(O[0], O[0] + db[0] * w), max(O[1], O[1] + dt[1] * dep)]
        else:                                               # içeri giren duvar x boyunca
            g = devam("x", b["rect"], x1, 1)
            dt = [1, 0] if g else [-1, 0]
            g = g or devam("x", b["rect"], x0, -1)
            bt = devam("y", b["rect"], y1, 1)
            db = [0, 1] if bt else [0, -1]
            bt = bt or devam("y", b["rect"], y0, -1)
            e = dx
            O = [x0 if dt[0] > 0 else x1, y0 if db[1] > 0 else y1]
            w, dep = g["kalinlik"], bt["kalinlik"]
            rect = [min(O[0], O[0] + dt[0] * dep), min(O[1], O[1] + db[1] * w), max(O[0], O[0] + dt[0] * dep), max(O[1], O[1] + db[1] * w)]
        k = {"rect": [_r(v) for v in rect], "O": [_r(v) for v in O], "db": db, "dt": dt, "e": _r(e), **({"ic": True} if b["kod"] == "B01" else {"ic_yer": True} if "_IC_KOSE_" in b["blok"] else {}),
             "card": KK.get(b["kod"]), "id": f"K{len(posts) + 1}"}
        cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
        oda = oda_sec([(cx + u, cy + v) for u in (-20, 20) for v in (-20, 20)])
        k.update(room=KIM[oda], step=ADIM_ODA[oda])
        posts.append(k)
        oge[oda].append(((cx, cy), 0, k))

    # Her pano, H ve köşe direği kartıyla ya da listedeki adıyla gelir: adsız parça sayfayı açılmaz yapar (sahnenin liste sıralaması
    # adı okur); üretimde durur, bayiye boş sayfa gitmez
    adsiz = [x.get("id") or f"H {x['xy']}" for x in panels + hs + posts if not (x.get("card") or x.get("ad"))]
    if adsiz:
        raise Desteklenmiyor(f"kartı ve adı olmayan parça: {', '.join(map(str, adsiz))}")

    # Oda içinde sıra: dizilimin başladığı köşeden (odanın arka-sol köşesi) uzaklık; köşe direği aynı yerdeki panodan önce
    KUBBE_EK = defaultdict(list)
    for e in EK:
        if "kubbe_anahtar" in e:
            KUBBE_EK[e.pop("kubbe_anahtar")].append(e)
    for ad, lst in oge.items():
        pol = [q for a in [ad] + [b for b, h in BIRLES.items() if h == ad] for q in POLY[a]["poligon"]]
        bx = min(q[0] for q in pol)
        by = min(q[1] for q in pol) if SAYIM["yerlesim"]["baslangic"].get("y") == "min" else max(q[1] for q in pol)
        lst.sort(key=lambda t: (round(math.hypot(t[0][0] - bx, t[0][1] - by), 1), t[1]))
        if KUBBE_EK and ADIM_ODA[ad] == kubbe_adim:                             # karkaslı kubbe odanın diziliminde art arda (BK-89, D-164)
            lst = kubbe_dizilimi(lst, KUBBE_EK, (bx, by))
        for j, (_, tur, k) in enumerate(lst):
            k["order"] = j + 0.4 if tur == 0 else j
    KUBBE_OLCU = {}
    if any("order" not in e for es in KUBBE_EK.values() for e in es):
        raise Desteklenmiyor("karkaslı kubbe hiçbir odanın dizilimine girmedi (kubbenin odasında pano, direk ya da H yok)")
    for e in (e for es in KUBBE_EK.values() for e in es):                       # ek parçanın sırası `sira`; yardımcı anahtarlar veriye girmez
        e["sira"] = e.pop("order")
        e["sirali"] = True                                                      # oynatmada adımın başında değil, dizilimdeki sırası gelince düşer (BK-95, D-176)
        del e["merkez"]
        KUBBE_OLCU.update(e.pop("kubbe_olcu", {}))
    _kpen = [i for i, e in enumerate(EK) if "kubbe_pano" in e]                  # kubbe pencereleri panolarının dizilim sırasıyla (BK-95)
    for i, e in zip(_kpen, sorted((EK[i] for i in _kpen), key=lambda e: KUBBE_EK[f"pano{e['kubbe_pano']}"][0]["sira"])):
        EK[i] = e
    for i in _kpen:
        del EK[i]["kubbe_pano"]

    # Çektirme U'su: yeri ve sayısı yükleme listesinin kaynağından (`LU.birlesim_uclari`; D-28 madde 1). İç duvarın bir duvara panonun
    # ortasında T ile girdiği yer, dış köşeye geldiği yer (100'lük köşede 60'lığa geçiş, D-104) ve kapısız serbest biten bölmenin ucu
    # (İE-27; Lokman, 3 Kasım 2026 09:52, madde 13). U panonun ucunda: sırtı uçta, kanatları iç duvarın iki yüzünde 3 cm.
    ceku, CEKU_BU = [], {"t_orta": "iç duvar bu duvara panonun ortasında T ile girer",
                         "dis_kose": "iç duvar köşe direğinde biter; dış duvardan incedir",
                         "serbest": "kapısız bölmenin serbest ucu"}
    for u in LU.birlesim_uclari(plan)[1]:
        d = u["duvar"]
        a, yon = (d.p0, 1) if u["uc"] == 0 else (d.p1, -1)
        uc, yon = ([a, d.c], [yon, 0]) if d.yon == "x" else ([d.c, a], [0, yon])
        oda = oda_sec([(uc[0] + yon[0] * 25 + yon[1] * 25, uc[1] + yon[1] * 25 + yon[0] * 25),
                       (uc[0] + yon[0] * 25 - yon[1] * 25, uc[1] + yon[1] * 25 - yon[0] * 25)])
        ceku.append({"xy": [_r(uc[0]), _r(uc[1])], "yon": yon, "t": _r(2 * d.h), "step": ADIM_ODA[oda], "order": 99, "room": KIM[oda],
                     "id": f"U{len(ceku) + 1}",
                     "bu": CEKU_BU[u["tur"]] if u.get("ince", True) else "iç duvar köşe direğinde biter"})   # D-105 madde 2: aynı kalınlık

    # ---------- alt çerçeve: duvar hatları, kapı boşluklarında kesik ----------
    hat = defaultdict(list)
    for pr, (d, pp) in zip(HZ["panolar"], PL):
        x0, y0, x1, y1 = pr["rect"]
        hat[(pr["yon"], d.c, pr["kalinlik"], pr["tur"])].append([x0, x1] if pr["yon"] == "x" else [y0, y1])
    alt, alt_m = [], {"dis": 0.0, "ic": 0.0}
    for (yon, c, t, tur), ar in sorted(hat.items(), key=lambda kv: (kv[0][3] != "dis", kv[0][0], kv[0][1])):
        kes = [[A["a0"], A["a1"]] for A in HZ["acikliklar"] if A["tur"] == "kapi" and A["yon"] == yon and abs(A["c"] - c) < 0.6]
        for a0, a1 in cikar(birlestir(ar), kes):
            alt.append({"o": "h" if yon == "x" else "v", "perp": _r(c), "t": _r(t), "a0": _r(a0), "a1": _r(a1), "duvar": tur})
            alt_m[tur] += (a1 - a0) / 100
    for kb_a in HZ.get("kubbeler") or []:                    # kubbenin duvarlarının altı (kural tablosu `kubbe_alt_cercevesi`; Lokman, 4.12.2026 21:47:54 UTC)
        ka_ = EKM.kubbe_alt_cercevesi(kb_a)
        i_ = next((i for i, s_ in enumerate(alt) if s_["duvar"] != "dis"), len(alt))      # dış duvarın parçalarının ardına
        alt[i_:i_] = ka_
        alt_m["dis"] += sum(s_["a1"] - s_["a0"] for s_ in ka_) / 100
    alt_m = {k: round(v, 2) for k, v in alt_m.items()}

    # ---------- verandalar ----------
    BAG = HZ["baglantilar"]

    def icinde_kutu(r, k):
        return r[0] >= k[0] - 0.5 and r[2] <= k[2] + 0.5 and r[1] >= k[1] - 0.5 and r[3] <= k[3] + 0.5

    # Kirişin kesim boyu listeden (D-28 madde 1: aynı parçanın boyunu iki kod ayrı üretmez): kart listede çizimdeki boyun satırını, yoksa kural
    # kitabının "açık kenar dış ölçüsü − 10" satırını (`veranda_kirisi_eksik_cm`, PK-01'de tuttu) okur; nişin kirişi aks arası. Patron 28 Ekim
    # (karar kartı A): taşan verandanın dış kirişi kolonların dış yüzünden dış yüzüne (TK-01 386, 261); çizim ve liste (İE-13 PR-2,
    # `tasan_veranda_dis_kirisi_eksik_cm` = 0) böyle. Listede çizimdeki boy yoksa kart listedeki boyu ve çizimle farkını gösterir (AP-19).
    EKSIK = _pr(kurallari_oku()["prefabrik"], "veranda_kirisi_eksik_cm")

    def kiris_boyu(acik, cizim, uc_kolon=1):
        """(kartta yazan boy, Liste satırı, ek not). `acik`: açık kenarın dış ölçüsü (None: nişin kirişi, aks arası); `cizim`: çizimdeki boy (cm);
        `uc_kolon`: kirişin iki ucundan kaçında kolon var. Önce çizimdeki boyun satırı, yoksa açık kenar − kitabın eksiği; iki ucunda kolon
        varsa kiriş iki kolonun yüzünden yüzüne, eksik iki kez (D-61 madde 3; Lokman, kart 5 Kasım 2026 22:49; liste üreteci aynı kuralla)."""
        iki = uc_kolon > 1
        for L_ in [cizim] + ([] if acik is None else [acik - EKSIK * (2 if iki else 1)]):
            olcu = f"L {LU.mm(L_)}"                      # listenin yazımı (yarım milimetre: L 3137,5)
            if satirlar("Kutu profil (kiriş)", olcu):
                ek = f"2 × {fmtc(EKSIK)} cm, iki kolonun yüzünden yüzüne" if iki else f"{fmtc(EKSIK)} cm"
                fark = "" if abs(L_ - cizim) < 0.6 else f"; boy listeden (kural kitabı: açık kenar dış ölçüsü − {ek}), çizimde {fmtc(cizim)} cm"
                return L_, ls("Kutu profil (kiriş)", olcu), fark
        return cizim, f"listede kiriş L {LU.mm(cizim)} satırı yok", ""

    def uc_kolon_sayisi(r, kolonlar):
        """Kirişin (`r`) iki ucundan kaçında kolon var: kolon kirişin çizgisinde, boydaki yüzü kirişin ucunda (± 1 cm; liste üreteci gibi)."""
        yat = r[2] - r[0] > r[3] - r[1]
        a0, a1, b0, b1 = (0, 2, 1, 3) if yat else (1, 3, 0, 2)
        return len({u for k in kolonlar if k[b0] <= r[b1] + 1.0 and k[b1] >= r[b0] - 1.0
                    for u, var in ((0, abs(k[a0] - r[a0]) < 1.0), (1, abs(k[a1] - r[a1]) < 1.0)) if var})

    verandalar, VR, GVK = [], [], None          # VR: çatı ve yerleşim için taşan veranda kaydı; GVK: gömme veranda
    VR_Z = []                                   # sundurmalı verandanın kutusu (zemin)
    for vi, v in enumerate(VER):
        vk = v["rect"]
        kol = [b for b in BAG if b["tur"] == "dikme" and icinde_kutu(b["rect"], vk)]
        if len(kol) > 2:                        # D-109 (PC-45): ara kolonlu dış kiriş listede parça parça; rehber tek dış kirişi kurar
            raise Desteklenmiyor(f"{v['ad']}: {len(kol) - 2} ara kolonlu veranda (kolon arası en çok 565 cm, D-109); rehber iki kolonlu "
                                 f"verandayı kurar")
        kir = [b for b in BAG if b["tur"] == "veranda_profil" and icinde_kutu(b["rect"], vk)]
        on = v["cephe"] == "on"
        dis_y = vk[1] if on else vk[3]          # verandanın dış kenarı (kiriş dış yüzü)
        bas_k = [b for b in kir if (b["rect"][2] - b["rect"][0]) > (b["rect"][3] - b["rect"][1])]
        yan_k = [b for b in kir if b not in bas_k]
        ad = oda_adi(v["ad"], [])
        kc = v["cati"]["kutu"]
        rk = f"V{vi + 1}"
        kirisler = []
        for b in bas_k:
            r = b["rect"]
            Lk, lst, fark = kiris_boyu(r[2] - r[0], r[2] - r[0])
            kirisler.append({"rect": [_r(t) for t in r], "bu": f"{kucuk(ad)} · dış kiriş · L {fmtc(Lk)} cm (kolonların üstünde){fark}", "liste": lst})
        for b in sorted(yan_k, key=lambda b: b["rect"][0]):
            r = list(b["rect"])
            acik = r[3] - r[1]
            for q in bas_k:                      # yan kiriş dış kirişin iç yüzünde başlar (kesişmesin)
                if on:
                    r[1] = max(r[1], q["rect"][3])
                else:
                    r[3] = min(r[3], q["rect"][1])
            yer = "sol" if r[0] < (vk[0] + vk[2]) / 2 else "sağ"
            Lk, lst, fark = kiris_boyu(acik, r[3] - r[1])
            kirisler.append({"rect": [_r(t) for t in r], "bu": f"{kucuk(ad)} · {yer} yan kiriş · L {fmtc(Lk)} cm: dış kirişi gövdeye bağlar{fark}", "liste": lst})
        verandalar.append({
            "kolon": [{"rect": [_r(t) for t in b["rect"]], "order": len(verandalar) * 10 + i,
                       "bu": f"{kucuk(ad)} · {'sol' if b['rect'][0] < (vk[0] + vk[2]) / 2 else 'sağ'} kolon · 100 × 100 × {fmt(H * 10)}",
                       "liste": ls("Özel kutu profil (kolon)")} for i, b in enumerate(sorted(kol, key=lambda b: b["rect"][0]))],
            "kiris": [dict(k, order=len(verandalar) * 10 + len(kol) + i) for i, k in enumerate(kirisler)],
        })
        VR.append({"ad": ad, "on": on, "rect": vk, "dis_y": dis_y, "kutu": kc, "M": v["cati"]["mahya"][0][0], "R": rk,
                   "kolon": [b["rect"] for b in kol], "bas_k": [b["rect"] for b in bas_k], "yan_k": [r for r in (k["rect"] for k in kirisler[len(bas_k):])],
                   "egim": v["cati"]["egim"]})

    # Sundurma paneli (teras panelli veranda; D-52, D-133): kolon ve dış kiriş Motor'un planından ve kotlarından, panel çatı tanımından
    # (duvarda üstü `mahya_kotu`, dış uçta `sacak_kotu`, kalınlık, eğim); sac, damlalık, saçak sacı ve kapama adet ve boyu listeden.
    def veranda_paneli(m, ad, egik):
        """BK-106: gömme verandanın tek eğimli paneli, sundurma panelinin kaydıyla (`sahne.js` › D.sundurma). Motor'un düzlemi panelin
        üstüdür; kirişler ve kolon panelin kalınlığı kadar aşağıda (`cati_serit` › panel_kalinligi)."""
        pl, KAL = m["duzlem"]["plan"], m.get("panel_kalinligi", 0.0)
        UST = m["ust_kot"]
        if not KAL:                                                   # BK-113: `duvar_alti_cm` yazmayan evde kirişler duvar üstü kotunda (Motor'un
            KAL = CS.PANEL_KALINLIGI_CM                               # düzlemi kirişlerin üstü; Lokman, kart 5 Aralık 2026 21:38:02 UTC: "Taşmasın,
            UST = m["ust_kot"] + KAL                                  # 63 m2 evdeki gibi"); panel kirişlerin üstüne oturur
        x0, x1 = min(q[0] for q in pl), max(q[0] for q in pl)
        y0, y1 = min(q[1] for q in pl), max(q[1] for q in pl)
        duvar_yani = [abs(x0 - m["kutu"][0]) < 0.6 and m["kutu"][0] > 0.6,      # BK-113: binanın dış kenarındaki yan açıktır, orada duvar yok
                      abs(x1 - m["kutu"][2]) < 0.6 and m["kutu"][2] < W - 0.6]   # saçaksız yan duvara dayanır: kapama duvar panosunun H
        x0, x1 = x0 + (0.5 if duvar_yani[0] else 0), x1 - (0.5 if duvar_yani[1] else 0)   # kanadının dışında
        on = m["yuksek_yan"] == "arka"                                # yüksek yan arkada: panel öne iner
        yw, yo = (y1, y0) if on else (y0, y1)
        alt_kot = m["alt_kot"] + UST - m["ust_kot"]
        if RH.get("panel_sacagi") == "bina_hizasi":                   # BK-108: panel saçak kadar taşmaz, yanda ve önde bina hizasında biter
            kx0, ky0, kx1, ky1 = m["kutu"]                            # (Lokman, 2 Aralık 2026 17:18:15 ve 17:18:46 UTC); yalnız rehberde
            x0, x1 = (x0 if duvar_yani[0] else max(x0, kx0)), (x1 if duvar_yani[1] else min(x1, kx1))
            yo = max(yo, ky0) if on else min(yo, ky1)
            alt_kot = UST - m["egim"] * abs(yw - yo)
        D_ = abs(yw - yo)
        yan = []
        for i, b in enumerate(sorted(egik, key=lambda b: b["rect"][0])):
            r_ = b["rect"]
            L_ = abs(r_[3] - r_[1]) - 10.0                             # duvardan dış kirişin iç yüzüne
            yan.append({"x0": _r(r_[0]), "x1": _r(r_[2]), "L": _r(L_), "ust_duvar": _r(UST - KAL), "ust_dis": _r(UST - KAL - m["egim"] * L_),
                        "bu": f"{ad} · {'sol' if (r_[0] + r_[2]) / 2 < (x0 + x1) / 2 else 'sağ'} yan kiriş · L {LU.mm(L_)}: duvardan ön kirişin iç yüzüne, "
                              f"panelin altında eğimli; üstü duvarda {fmtc(m['ust_kot'] - KAL)} cm, ön kirişte {fmtc(m['ust_kot'] - KAL - m['egim'] * L_)} cm",
                        "liste": ls("Kutu profil (kiriş)", f"L {LU.mm(abs(r_[3] - r_[1]) - 10.0)}")})

        def dizi(kalem, boy_, uz):                                    # parça boyuyla kenar boyunca dizilim (bindirme 20 cm); listede yoksa kuralın boyuyla
            ss = satirlar(kalem)
            pb = float(re.sub(r"[^0-9.]", "", ss[0]["olcu"])) / 10 if ss else boy_
            out, a = [], 0.0
            while a < uz - 0.5:
                out.append([_r(a), _r(min(uz, a + pb))])
                a += pb - 20
            return out, (ls(kalem) if ss else "listede satırı yok")
        sac = satirlar("Trapez sac · " + kucuk(m["ad"]))
        n_sac = math.ceil((x1 - x0 - 0.5) / 100.0)
        damla, damla_ls = dizi("Damlalık", 280, (x1 if duvar_yani[1] else m["kutu"][2]) - x0)   # damlalık duvar boyunca; saçakta duvar yok
        sacak_, sacak_ls = dizi("Özel büküm saçak sacı", 250, x1 - x0)
        kr = m["kirisler"][0]
        return {"ad": ad, "x0": _r(x0), "x1": _r(x1), "yw": _r(yw), "yo": _r(yo), "out": -1 if on else 1, "ust": _r(UST),
                "alt_uc": _r(alt_kot), "egim": m["egim"], "kal": KAL,
                "sac": [[_r(x0 + i * 100.0), _r(min(x1, x0 + (i + 1) * 100.0))] for i in range(n_sac)], "sac_L": _r((D_ + 5) * math.sqrt(1 + m["egim"] ** 2)),
                "damla": damla, "sacak": sacak_,
                "liste": {"panel": ls(f"Çatı paneli (hafif çelik) · {m['ad']}"), "sac": ls(sac[0]["kalem"]) if sac else "listede satırı yok",
                          "damla": damla_ls, "sacak": sacak_ls, "kapama": ls("Sundurma kapama"), "mastik": ls("Silikonize mastik")},
                "kolon": len(m["kolonlar"]), "kiris": len(m["kirisler"]), "k0": _r(kr[4]), "k1": _r(kr[5]), "yan": yan, "gomme": True, "duvar_yani": duvar_yani, "damla_x1": _r(x0 + damla[-1][1])}

    def kose_paneli(kollar, ad, egik):
        """BK-116: köşeyi dönen veranda paneli (D-209), 53 m² evin onaylı paneliyle (`veranda_paneli`, D-198). Birinci kol öne iner; gövdenin
        öne çıkan duvarının önünde kısa parçasıyla sürer (`devam`). İkinci kol sağa iner: parçaları x boyunca kurulur, `sahne.js` düşey
        eksende döndürür (`don`). Köşede iki kol çapraz hatta birleşir (`kes`). Panel bina hizasında biter (`rehber.panel_sacagi`)."""
        m1, m2 = kollar
        KAL = m1.get("panel_kalinligi", 0.0)
        if not KAL or RH.get("panel_sacagi") != "bina_hizasi":
            raise Desteklenmiyor("köşe paneli: rehber duvar üstünün altına alınmış (`duvar_alti_cm`), bina hizasında biten "
                                 "(`rehber.panel_sacagi`) paneli kurar")
        hat = [list(q) for q in m1["kose"]["hat"]]
        (xk, yk), (xu, yu) = sorted(hat, key=lambda q: q[0])          # iç köşe (duvarların köşesi), dış köşe (saçakların köşesi)
        kx0, ky0, kx1, ky1 = m1["kutu"]
        ys = sorted({_r(q[1]) for q in m1["duzlem"]["plan"] if abs(q[0] - kx0) < 0.6})
        yc = ys[-1]                                                   # kısa parçanın duvarı (gövdenin öne çıkan duvarı)
        xc = min(q[0] for q in m1["duzlem"]["plan"] if abs(q[1] - yk) < 0.6)   # öne çıkan duvarın yan yüzü
        if not (ky0 < yc < yk and kx0 < xc < xk) or abs(yu - ky0) > 0.6 or abs(xu - kx1) > 0.6:
            raise Desteklenmiyor("köşe paneli: birinci kolun planı tanınmadı")

        def dizi(kalem, boy_, a0, a1):                                # parça boyuyla kenar boyunca dizilim (bindirme 20 cm), `veranda_paneli` gibi
            ss = satirlar(kalem)
            pb = float(re.sub(r"[^0-9.]", "", ss[0]["olcu"])) / 10 if ss else boy_
            out, a = [], a0
            while a < a1 - 0.5:
                out.append([_r(a), _r(min(a1, a + pb))])
                a += pb - 20
            return out, (ls(kalem) if ss else "listede satırı yok")

        def kol(m, x0, x1, yw, yo, ust, sac, damla, sacak, **ek):
            D_ = abs(yw - yo)
            sc = satirlar("Trapez sac · " + m["ad"]) or satirlar("Trapez sac · " + kucuk(m["ad"]))
            dm, dm_ls = dizi("Damlalık" if satirlar("Damlalık") else "Özel mahya (geniş)", 280, *damla)   # listede çatının duvara dayandığı kenarın sacı
            sk, sk_ls = dizi(SSA, 250, *sacak)
            kr = m["kirisler"][0]
            return {"ad": ad, "x0": _r(x0), "x1": _r(x1), "yw": _r(yw), "yo": _r(yo), "out": -1, "ust": _r(ust), "alt_uc": _r(ust - m["egim"] * D_),
                    "egim": m["egim"], "kal": KAL, "sac": sac, "sac_L": _r((D_ + 5) * math.sqrt(1 + m["egim"] ** 2)), "damla": dm, "sacak": sk,
                    "liste": {"panel": ls(f"Çatı paneli (hafif çelik) · {m['ad']}"), "sac": ls(sc[0]["kalem"]) if sc else "listede satırı yok",
                              "damla": dm_ls, "sacak": sk_ls, "kapama": ls(SKA), "mastik": ls("Silikonize mastik")},
                    "kolon": len(vpn["kolonlar"]), "kiris": len(vpn["kirisler"]), "k0": _r(kr[4]), "k1": _r(kr[5]), "yan": [], "gomme": True,
                    "damla_x1": _r(x0 + dm[-1][1]), "kol": m["ad"], **ek}

        def levha(a0, a1, g0):                                        # 100 cm kapatan levhalar g0 ızgarasından; a0…a1 aralığına düşen parçalar
            n0 = int(math.floor((a0 - g0) / 100.0 + 1e-6))
            return [[_r(max(a0, g0 + i * 100.0)), _r(min(a1, g0 + (i + 1) * 100.0))] for i in range(n0, int(math.ceil((a1 - g0) / 100.0 - 1e-6)))]
        TAS = 20.0                                                    # köşede damlalık çapraz hattı geçer; `kes` orada keser
        x1a = xc + 0.5
        a = kol(m1, x1a, kx1, yk, ky0, m1["ust_kot"], levha(x1a, kx1, kx0), (0, xk + TAS - x1a), (0, kx1 - x1a),
                duvar_yani=[True, False], kapama=[False, False], duvar_ucu_=_r(yc), kes={"ad": "k1", "hat": hat, "ic": [_r((x1a + xk) / 2), _r((ky0 + yk) / 2)]})
        b = kol(m1, kx0, x1a, yc, ky0, m1["ust_kot"] - m1["egim"] * (yk - yc), levha(kx0, x1a, kx0), (0, x1a - kx0), (0, x1a - kx0),
                duvar_yani=[False, False], kapama=[True, False], devam=True)
        a.update(kutu=[_r(x1a), _r(ky0), _r(kx1), _r(yk)], ic_kose=(_r(xc), _r(yk)))
        b.update(kutu=[_r(kx0), _r(ky0), _r(x1a), _r(yc)])
        a["sac_no"] = len(b["sac"]) - (1 if (x1a - kx0) % 100.0 > 0.6 else 0)   # çentikli levha iki parçada çizilir, numarası aynı
        for i, r in enumerate(sorted(egik, key=lambda q: q["rect"][0])):
            r_ = r["rect"]
            L_ = abs(r_[3] - r_[1]) - 10.0
            b["yan"].append({"x0": _r(r_[0]), "x1": _r(r_[2]), "L": _r(L_), "ust_duvar": _r(b["ust"] - KAL), "ust_dis": _r(b["ust"] - KAL - m1["egim"] * L_),
                             "bu": f"{ad} · sol yan kiriş · L {LU.mm(L_)}: duvardan ön kirişin iç yüzüne, panelin altında eğimli; üstü duvarda "
                                   f"{fmtc(b['ust'] - KAL)} cm, ön kirişte {fmtc(b['ust'] - KAL - m1['egim'] * L_)} cm",
                             "liste": ls("Kutu profil (kiriş)", f"L {LU.mm(L_)}")})
        # ikinci kol: duvar x = xk, sağa iner; sanal eksende duvar y = YW, kol boyu gerçek y (0…ky1)
        k2x0, k2y0, k2x1, k2y1 = m2["kutu"]
        YW, D2 = 300.0, k2x1 - xk
        x1c = k2y1 - 0.5                                              # arka ucu gövde duvarına dayanır
        c = kol(m2, 0.0, x1c, YW, YW - D2, m2["ust_kot"], levha(0.0, x1c, 0.0), (yk - TAS, x1c), (0, x1c),
                duvar_yani=[False, True], kapama=[False, True], duvar_ucu_=_r(YW - D2), don={"xw": _r(xk), "yw": YW, "yc": 0.0},
                kes={"ad": "k2", "hat": hat, "ic": [_r((xk + k2x1) / 2), _r((yk + k2y1) / 2)]})
        c.update(kutu=[_r(xk), _r(k2y0), _r(k2x1), _r(x1c)], ic_kose=(_r(xk), _r(k2y1)))
        return [a, b, c]

    sundurma = []
    for v in TPV:
        vk, c = v["rect"], v["cati"]
        ad = oda_adi(v["ad"], [])
        on = v["cephe"] == "on"
        kol = sorted((b for b in BAG if b["tur"] == "dikme" and icinde_kutu(b["rect"], vk)), key=lambda b: b["rect"][0])
        boyuna = (lambda r: r[2] - r[0] > r[3] - r[1]) if v["cephe"] in ("on", "arka") else (lambda r: r[3] - r[1] > r[2] - r[0])
        kir = [b for b in BAG if b["tur"] == "veranda_profil" and icinde_kutu(b["rect"], vk) and boyuna(b["rect"])]   # dış kiriş (cephe boyunca)
        if len(kol) < 2 or len(kir) != 1:
            raise Desteklenmiyor(f"{v['ad']}: sundurmanın planında {len(kol)} kolon, {len(kir)} dış kiriş")
        k0, k1 = c["kolon_ustu"], c["dis_kiris_ustu"]
        r = kir[0]["rect"]
        kes = [r[0]] + [(b["rect"][0] + b["rect"][2]) / 2 for b in kol[1:-1]] + [r[2]]     # D-109: ara kolonun ortasında bölünür
        kirisler = []
        for i, (a, b) in enumerate(zip(kes, kes[1:])):
            olcu = f"L {LU.mm(b - a)}"
            kirisler.append({"rect": [_r(a), _r(r[1]), _r(b), _r(r[3])], "h0": _r(k0), "h1": _r(k1),
                             "bu": f"{kucuk(ad)} · dış kiriş {i + 1}/{len(kes) - 1} · {olcu}: {'köşe kolonunun dış yüzünden ara kolonun ortasına' if len(kes) > 2 else 'kolonların üstünde'}"
                                   f"; üstü {fmtc(k1)} cm", "liste": ls("Kutu profil (kiriş)", olcu)})
        verandalar.append({
            "kolon": [{"rect": [_r(t) for t in b["rect"]], "h1": _r(k0), "order": len(verandalar) * 10 + i,
                       "bu": f"{kucuk(ad)} · {'ara' if 0 < i < len(kol) - 1 else 'sol' if i == 0 else 'sağ'} kolon · 100 × 100 × {fmt(k0 * 10)} (dış kirişin altına kadar)",
                       "liste": ls("Özel kutu profil (kolon)")} for i, b in enumerate(kol)],
            "kiris": [dict(k, order=len(verandalar) * 10 + len(kol) + i) for i, k in enumerate(kirisler)],
        })
        dz = c["duzlemler"][0]
        yw, yo = (vk[3], vk[1]) if on else (vk[1], vk[3])           # duvar yüzü ve dış uç (y)
        if v["cephe"] not in ("on", "arka"):
            raise Desteklenmiyor(f"{v['ad']}: sundurma yalnız ön ya da arka cephede")
        yan = []                                                     # D-133 ek (BK-61; kart 20 Kasım 2026 20:19:34 "Eğimli, panelin altında"):
        for i, yk in enumerate(sorted(c.get("yan_kirisler") or [], key=lambda q: q["rect"][0])):   # Motor'un planından, eğimli
            r_ = yk["rect"]
            L_ = abs(r_[3] - r_[1])
            yan.append({"x0": _r(r_[0]), "x1": _r(r_[2]), "L": _r(L_), "ust_duvar": _r(yk["ust_duvar"]), "ust_dis": _r(yk["ust_dis"]),
                        "bu": f"{kucuk(ad)} · {'sol' if i == 0 else 'sağ'} yan kiriş · L {LU.mm(L_)}: duvardan dış kirişin iç yüzüne, panelin altında eğimli; "
                              f"üstü duvarda {fmtc(yk['ust_duvar'])} cm, dış kirişte {fmtc(yk['ust_dis'])} cm",
                        "liste": ls("Kutu profil (kiriş)", f"L {LU.mm(L_)}")})
        sac = satirlar("Trapez sac · " + kucuk(v["ad"]) + " çatısı") or satirlar("Trapez sac · veranda çatısı")
        n_sac = sum(q["adet"] or 0 for q in sac)
        L_sac = float(re.sub(r"[^0-9.]", "", sac[0]["olcu"])) / 10 if sac else abs(yw - yo) / COS
        GEN = KP_SAC = 100.0                                         # trapez sac 100 cm kapatır (D-50, M-11)
        x0, x1 = vk[0], vk[2]
        seritler_ = [[_r(x0 + i * GEN), _r(min(x1, x0 + (i + 1) * GEN))] for i in range(n_sac) if x0 + i * GEN < x1 - 0.5]
        if len(seritler_) != n_sac:
            raise Desteklenmiyor(f"{v['ad']}: listede {n_sac} trapez sac, sundurmanın genişliğine {len(seritler_)} sığar")
        def parcalar(on_, boy_, uz):                                  # listedeki parça boyuyla kenar boyunca dizilim (bindirme 20 cm)
            ss = satirlar(on_)
            if not ss:
                return [], "listede satırı yok"
            pb = float(re.sub(r"[^0-9.]", "", ss[0]["olcu"])) / 10
            n = sum(q["adet"] or 0 for q in ss)
            adim_ = pb - (20 if n * pb > uz + 1 else 0)
            out, a = [], 0.0
            while a < uz - 0.5 and len(out) < n:
                out.append([_r(a), _r(min(uz, a + pb))])
                a += adim_
            return out, ls(on_)
        damla, damla_ls = parcalar("Damlalık", 280, x1 - x0)
        sacak_, sacak_ls = parcalar("Özel büküm saçak sacı", 250, x1 - x0)
        kapama_ls = ls("Sundurma kapama")
        sundurma.append({"ad": ad, "x0": _r(x0), "x1": _r(x1), "yw": _r(yw), "yo": _r(yo), "out": -1 if on else 1, "ust": _r(c["mahya_kotu"]),
                         "alt_uc": _r(c["sacak_kotu"]), "egim": c["egim"], "kal": _r(c.get("kalinlik", 8.0)), "sac": seritler_, "sac_L": _r(L_sac),
                         "damla": damla, "sacak": sacak_, "liste": {"panel": ls("Teras paneli"), "sac": ls(sac[0]["kalem"]) if sac else "listede satırı yok",
                                                                     "damla": damla_ls, "sacak": sacak_ls, "kapama": kapama_ls, "mastik": ls("Silikonize mastik")},
                         "kolon": len(kol), "kiris": len(kirisler), "k0": _r(k0), "k1": _r(k1), "yan": yan})
        VR_Z.append(vk)
    if len(sundurma) > 1:
        raise Desteklenmiyor(f"{len(sundurma)} sundurma paneli; rehber birini kurar")
    su = sundurma[0] if sundurma else None

    if GV:                                      # gömme veranda: kolon dış köşede, kirişler açık kenarlarda; çatısı ana çatı
        vk = [min(q[0] for q in GV["poligon"]), min(q[1] for q in GV["poligon"]), max(q[0] for q in GV["poligon"]), max(q[1] for q in GV["poligon"])]
        kol = [b for b in BAG if b["tur"] == "dikme" and icinde_kutu(b["rect"], vk)]
        kir = [b for b in BAG if b["tur"] == "veranda_profil" and icinde_kutu(b["rect"], vk)]
        vpn = next((m for m in VPN if m["mahal"] == GV.get("ad")), None)
        if VPN and (vpn is None or len(VPN) > 1 or su):
            raise Desteklenmiyor("veranda paneli: rehber gömme verandanın tek panelini kurar")
        vpk = [m for m in VPK if m["mahal"] == GV.get("ad")]
        if VPK and (len(vpk) != 2 or len(VPK) != 2 or su or [m["yuksek_yan"] for m in vpk] != ["arka", "sol"]):
            raise Desteklenmiyor("köşe paneli: rehber önde ve sağda iki kollu köşe panelini kurar")
        if vpk:                                 # kolon ve kiriş kotları iki kolun çatı tanımından; sol yan kiriş birinci kolun altında eğimli
            vpn = {"kirisler": [q for m in vpk for q in m["kirisler"]], "kolonlar": [q for m in vpk for q in m["kolonlar"]]}
            _eg = [list(e) for m in vpk for e in m.get("egik_kirisler", [])]
            _eg_kir = [b for b in kir if b["rect"][3] - b["rect"][1] > b["rect"][2] - b["rect"][0]
                       and any(abs(b["rect"][0] - e[0]) < 0.6 and abs(b["rect"][2] - e[2]) < 0.6 and b["rect"][1] - 0.6 <= e[1] and e[3] <= b["rect"][3] + 0.6 for e in _eg)]
            kir = [b for b in kir if b not in _eg_kir]
            _bol = []                           # ön kiriş ara kolonda bölünür (liste: parçalar kolonların yüzünden yüzüne)
            for b in kir:
                r = b["rect"]
                ara = [k["rect"] for k in kol if r[2] - r[0] > r[3] - r[1] and r[0] + 0.6 < k["rect"][0] and k["rect"][2] < r[2] - 0.6
                       and abs(k["rect"][1] - r[1]) < 0.6]
                if len(ara) == 1:
                    xm = (ara[0][0] + ara[0][2]) / 2
                    _bol += [dict(b, rect=[r[0], r[1], xm, r[3]], _L=ara[0][0] - r[0] - 10.0, _kt=r),
                             dict(b, rect=[xm, r[1], r[2], r[3]], _L=r[2] - ara[0][2] - 10.0, _kt=r)]
                else:
                    _bol.append(b)
            kir = _bol
        elif vpn:                                 # eğik yan kiriş panelin altında, sundurmanın yan kirişi gibi çizilir (`sundurma[].yan`)
            if vpn["yuksek_yan"] not in ("on", "arka"):
                raise Desteklenmiyor(f"veranda paneli: yüksek yan {vpn['yuksek_yan']}; rehber ön ve arkadakini kurar")
            _eg = [list(e) for e in vpn.get("egik_kirisler", [])]
            _eg_kir = [b for b in kir if any(max(abs(b["rect"][i] - e[i]) for i in range(4)) < 0.6 for e in _eg)]
            kir = [b for b in kir if b not in _eg_kir]
        if not kir:
            raise Desteklenmiyor("gömme verandanın kirişi planda yok")
        # Kolonsuz gömme veranda giriş nişidir (TK-01 r06): iki yanı ve arkası gövde duvarı, açık kenarındaki kiriş iki yandaki duvarı bağlar.
        # İki yanı açık köşede kolon var: Motor koyar (D-38; Lokman, 31 Ekim 15:08: kirişler askıda kalmaz). Adı İş Emri'nden (TK-03: balkon)
        iki_yan = len({(b["rect"][2] - b["rect"][0]) > (b["rect"][3] - b["rect"][1]) for b in kir}) == 2
        nis = not kol
        if nis and iki_yan:
            raise Desteklenmiyor("iki yanı açık gömme verandanın köşesinde kolon yok (Motor koyar, D-38)")
        gad = "giriş nişi" if nis else kucuk(GV.get("ad") or "veranda")
        Gad = gad[:1].upper() + gad[1:]
        gad_e = "nişe" if nis else gad + ("y" if gad[-1] in "aeıioöuü" else "") + ("a" if [c for c in gad if c in "aeıioöuü"][-1] in "aıou" else "e")
        if nis:                                 # nişin ağzındaki kiriş aks arası (liste üreteci, BK-14 ek: duvarsız açıklığa kiriş, aks arası)
            uz = []
            for b in kir:
                r = list(b["rect"])
                yat = r[2] - r[0] > r[3] - r[1]
                for (yon, c, t, tur) in hat:            # kirişin ucuna yüzüyle değen duvarın aksına kadar
                    if tur == "dis" and yon == ("y" if yat else "x"):
                        i0, i1 = (0, 2) if yat else (1, 3)
                        if abs(c + t / 2 - r[i0]) < 0.6:
                            r[i0] = c
                        elif abs(c - t / 2 - r[i1]) < 0.6:
                            r[i1] = c
                uz.append(dict(b, rect=r))
            kir = uz

        def kenar(r):
            if r[2] - r[0] > r[3] - r[1]:
                return "ön kiriş" if r[1] < DY / 2 else "arka kiriş"
            return "sol yan kiriş" if r[0] < W / 2 else "sağ yan kiriş"

        def kose(r):
            return f"{'ön' if r[1] < DY / 2 else 'arka'} {'sol' if r[0] < W / 2 else 'sağ'} köşe"
        o0 = len(verandalar) * 10

        def kolon_adi(r):
            if not vpk:
                return f"{kose(r)} kolonu"
            on = sorted(k["rect"][0] for k in kol if k["rect"][1] < vk[1] + 0.6)   # köşe paneli: ön kenardaki kolonlar soldan sağa
            if r[1] > vk[1] + 0.6:
                return "sağ kenarın arka kolonu"
            return "ön sol köşe kolonu" if abs(r[0] - on[0]) < 0.6 else "ön sağ köşe kolonu" if abs(r[0] - on[-1]) < 0.6 else "ön ara kolon"

        def gv_kiris(i, b):
            r = b["rect"]
            Lc = max(r[2] - r[0], r[3] - r[1])
            n_uc = 2 if "_L" in b else uc_kolon_sayisi(r, [b["rect"] for b in kol])
            Lk, lst, fark = kiris_boyu(None if not kol else Lc, b.get("_L", Lc), n_uc)
            bag = "iki yandaki duvarı bağlar" if nis else ("iki kolonun arasında" if n_uc > 1 else "kolonu gövdeye bağlar")
            if vpn:
                _tol = 10.6 if vpk else 0.6       # köşe panelinde yan kirişin planı arka kolonun üstünü de örter (kolon 10 cm)
                kt = next((q for q in vpn["kirisler"] if max(abs(q[j] - b.get("_kt", r)[j]) for j in range(4)) < _tol), None)
                if kt is None:
                    raise Desteklenmiyor(f"veranda paneli: {kenar(r)} çatı tanımında yok")
                return {"rect": [_r(t) for t in r], "order": o0 + len(kol) + i, "liste": lst, "h0": _r(kt[4]), "h1": _r(kt[5]),
                        "bu": f"{gad} · {kenar(r)} · L {fmtc(Lk)} cm: {bag}; üstü {fmtc(kt[5])} cm, üstüne veranda paneli oturur{fark}"}
            return {"rect": [_r(t) for t in r], "order": o0 + len(kol) + i, "liste": lst,
                    "bu": f"{gad} · {kenar(r)} · L {fmtc(Lk)} cm: {bag}, duvar üstü kotunda; "
                          f"üstüne omega ve {'çatının' if GIR else 'ana çatının'} makasları gelir{fark}"}
        def kolon_ustu(r):
            if not vpn:
                return H
            q = next((q for q in vpn["kolonlar"] if max(abs(q[j] - r[j]) for j in range(4)) < 0.6), None)
            if q is None:
                raise Desteklenmiyor("veranda paneli: kolon çatı tanımında yok")
            return q[4]
        verandalar.append({
            "kolon": [{"rect": [_r(t) for t in b["rect"]], "order": o0 + i, **({"h1": _r(kolon_ustu(b["rect"]))} if vpn else {}),
                       "bu": f"{gad} · {kolon_adi(b['rect'])} · 100 × 100 × {fmt(kolon_ustu(b['rect']) * 10)}" + (" (kirişin altına kadar)" if vpk else " (ön kirişin altına kadar)" if vpn else ""),
                       "liste": ls("Özel kutu profil (kolon)")} for i, b in enumerate(sorted(kol, key=lambda b: (b["rect"][1], b["rect"][0])))],
            "kiris": [gv_kiris(i, b) for i, b in enumerate(sorted(kir, key=lambda b: (b["rect"][1], b["rect"][0])))],
        })
        GVK = {"vk": vk, "kol": len(kol), "kir": [kenar(b["rect"]) for b in kir], "m2": GV.get("net_m2"), "nis": nis, "iki_yan": iki_yan, "ad": gad, "Ad": Gad, "e": gad_e,
               "poligon": GV["poligon"], "engel": [b["rect"] for b in kol + kir], "panel": bool(vpn)}
        if vpk:
            sundurma.extend(kose_paneli(vpk, gad, _eg_kir))
            su = sundurma[0]
        elif vpn:
            su = veranda_paneli(vpn, gad, _eg_kir)
            sundurma.append(su)

    # ---------- çatılar ----------
    if GIR and not CAP:                           # İE-24: girintili gövde; çatı çizimdeki çatıdan (ana çatı + cumbalar, `girinti.py`); çapraz
        if VR:                                    # cumbanın L gövdesi (İE-15 K6, TK-04 r07) aşağıda `capraz.py`'de
            raise Desteklenmiyor("girintili gövdede gövdeden taşan veranda; rehber ikisini birlikte kurmuyor")
        _hz, _ifc, _bas = HZ, IFC, SAYIM["yerlesim"]["baslangic"]
        _n_ = lambda q: q                          # noqa: E731 — gömme verandanın köşeleri çatının ekseninde
        if PCU:
            from . import eksen
            _hz, _pl, _ifc, _bas = eksen.cevir_girdi(HZ, plan, IFC, _bas)
            _n_ = eksen._n
        GC = girinti.cati(_hz, kurallari_oku()["ortak"], _ifc, ifc_parcalar(kart / f"{kart_kodu}_model.ifc", r"^(ASIK|INIS)_\d+$"), H, SC, TAN, COS,
                          _bas, ls, PI, Desteklenmiyor, _r, fmt, fmtc, kucuk, ASMA, frozenset(EK_ATLA), mahal_yuz=UMK,
                          mahal_kay=MKAY, mahal_sacak=MAHAL_SACAK, birlesim=("kalkan" if BIRLESIM_K else BIRLESIM),
                          destek=None if PCU else [q_["rect"] for q_ in HZ["panolar"]] + [b_["rect"] for b_ in HZ["baglantilar"]] +
                          [k_["rect"] for v_ in verandalar for k_ in v_["kiris"] if isinstance(k_, dict) and "rect" in k_],
                          veranda_p=([_n_(q) for q in GVK["poligon"]] if (BMK_V and GVK and GVK.get("poligon")) else None))
        if PCU:
            GC = eksen.cevir_cikti(GC, PI, HZ["cati_serit"]["parcalar"], girinti=True)
        RF, makas, omega_duvar, tepe = GC["RF"], GC["makas"], GC["omega_duvar"], GC["tepe"]
        n_ma04 = sum(k["adet"] for k in SAYIM["kartlar"] if k["kod"] == "MA-04")      # cumba makasının kartı (MA-04) kart modelinden
        _n_cu = sum(m["aile"] in ("cumba", "ara") for m in makas)          # çapraz cumbanın yavru makası (aile "ara") da MA-04 (BK-116)
        if n_ma04 != _n_cu:
            raise Desteklenmiyor(f"kart modelinde {n_ma04} cumba makası (MA-04), çatı tanımında {_n_cu}")
        konum = alt_bas = [m["konum"] for m in makas if m["aile"] == "ana"]
        if UM:                                    # üretim makasları Motor'un yerinde (`ek.uretim_makaslari`); şablon makası çizilmez
            T_ = HZ["cati_serit"]
            _ek_m = EKM.uretim_makaslari(UM, makas, [mk for mc in T_.get("mahal_catilari", []) if "makaslar" in mc
                                                     for mk in ifc_uret._kirma_mahal_makaslari(mc, T_)],
                                         _r(H + 0.25), ls, Desteklenmiyor, kaymalar=MKAY)
            EKM.cati_anahtarlari(UM, ie, Desteklenmiyor)         # onaylı yerleşim: çatı anahtarsız İş Emri'nde (r02) rehber kurulmaz
            for e in _ek_m:
                e["adim"] = S[e["adim"]]
            EK += _ek_m
    elif CAP:                                     # İE-15 K6: beşik + çapraz cumba; çatı çatı tanımından (ana çatı + cumba, `capraz.py`)
        if VR:
            raise Desteklenmiyor("çapraz cumbada gövdeden taşan veranda; rehber ikisini birlikte kurmuyor")
        GC = capraz.cati(HZ, plan, kurallari_oku()["ortak"], IFC, ifc_parcalar(kart / f"{kart_kodu}_model.ifc", r"^(ASIK|INIS)_\d+$"), SC, TAN, COS,
                         SAYIM["yerlesim"]["baslangic"], ls, PI, Desteklenmiyor, _r, fmt, fmtc, kucuk, ASMA, W, DY,
                         kose_inisi=True, cumba_izo=RH.get("cumba_izolasyonu") == "on_duvardan", yavru_dereye=RH.get("yavru_makas_ucu") == "dereye_kadar")             # BK-109: köşeye yakın iniş her evde köşe direğinin hizasında (Lokman, 2 Aralık 2026
        #                                               17:29:22 UTC: "bu kuraldır bir daha bozulmasın"); `rehber.kose_inisi` anahtarı artık şart değil
        RF, makas, omega_duvar, tepe = GC["RF"], GC["makas"], GC["omega_duvar"], GC["tepe"]
        n_ma05 = sum(k["adet"] for k in SAYIM["kartlar"] if k["kod"] == "MA-05")      # yavru makasın kartı (MA-05) kart modelinden
        if n_ma05 != sum(m["aile"] in ("cumba", "ara") for m in makas):
            raise Desteklenmiyor(f"kart modelinde {n_ma05} yavru makas (MA-05), çatı tanımında {sum(m['aile'] in ('cumba', 'ara') for m in makas)}")
        konum = alt_bas = [m["konum"] for m in makas if m["aile"] == "ana"]
    else:
        RF = {"AN": {"L": -SC, "R": W + SC, "M": W / 2, "tan": TAN}}
        for v in VR:
            RF[v["R"]] = {"L": v["kutu"][0], "R": v["kutu"][2], "M": v["M"], "tan": v["egim"]}
        # Arka/ön verandanın çatısı ana çatının saçağıyla aynı hizadaysa o yüz ana yüzün devamıdır (aynı düzlem): ana kalkanın o ucu kapalı
        for v in VR:
            v["sol_devam"] = abs(v["kutu"][0] - (-SC)) < 0.5 and abs(v["egim"] - TAN) < 1e-6
            v["sag_devam"] = abs(v["kutu"][2] - (W + SC)) < 0.5 and abs(v["egim"] - TAN) < 1e-6
        tepe = (W / 2 + SC) * TAN
        CATI_AN = f"ana beşik · eğim %{fmt(TAN * 100)} ({fmt(EGIM_D, 1)}°) · açıklık {fmtc(W + 2 * SC)} cm"

        # ---------- makaslar ----------
        alt_bas = sorted((k[1] + k[4]) / 2 for n, k in IFC.items() if n.startswith("MAKAS"))
        if len(alt_bas) < 2:
            raise Desteklenmiyor("kart modelinde makas yok")
        konum = [3.7] + [_r(y) for y in alt_bas[1:-1]] + [_r(DY - 3.7)]   # baş makas: dış yüzü omeganın dış kanadıyla aynı hizada (şablon)

        def nb(span):
            return max(2, round((span - 77.8) / 64))

        makas = [{"ad": f"MKS{i + 1:02d}", "aile": "ana", "rol": "bas" if i in (0, len(konum) - 1) else "orta", "konum": k, "bas": -SC, "son": W + SC,
                  "R": "AN", "yon": "x", "wl": [2.7, _r(W - 2.7)], "NB": nb(W + 2 * SC), "T0": 38.9, "cati": CATI_AN} for i, k in enumerate(konum)]
        for v in VR:
            n = adet(f"Yavru makas · {kucuk(v['ad'])} çatısı")
            if not n:
                raise Desteklenmiyor(f"listede \"Yavru makas · {kucuk(v['ad'])} çatısı\" satırı yok")
            y_dis = v["dis_y"] + (3.7 if v["on"] else -3.7)
            y_duv = -4.2 if v["on"] else DY + 4.2
            ks = sorted(y_dis + (y_duv - y_dis) * j / (n - 1) for j in range(n)) if n > 1 else [y_dis]
            kx0, kx1 = v["kutu"][0], v["kutu"][2]
            for j, y in enumerate(ks):
                makas.append({"ad": f"MKS{len(makas) + 1:02d}", "aile": "veranda", "rol": "bas" if abs(y - y_dis) < 0.01 else "orta", "konum": _r(y),
                              "bas": _r(kx0), "son": _r(kx1), "R": v["R"], "yon": "x", "wl": [_r(v["rect"][0] + 2.7), _r(v["rect"][2] - 2.7)],
                              "NB": nb(kx1 - kx0), "T0": 38.9, "kod": None, "kart_ad": "Yavru makas (veranda)",
                              "cati": f"{kucuk(v['ad'])} beşiği · eğim %{fmt(v['egim'] * 100)} · açıklık {fmtc(kx1 - kx0)} cm",
                              "kaynak": f"adet ve boy listeden ({ls('Yavru makas · ' + kucuk(v['ad']) + ' çatısı')}); yer: derinlik boyunca eşit aralık (varsayım, motorun modelinde yok)"})

        # ---------- duvar üstü omegaları (saçak omegası kart modelinden, aşağıda) ----------
        omega_duvar = []
        # baş makas omegası baş makasın boyunca, saçak ucundan saçak ucuna; verandanın baş makası dış kirişe oturur, omegası veranda saçağına kadar
        # (Lokman, 29 Ekim 13:12; D-32; listede de "Baş makas omegası")
        for v in VR:
            for r in v["bas_k"]:
                omega_duvar.append({"tur": "bas", "o": "h", "perp": _r((r[1] + r[3]) / 2), "a0": _r(v["kutu"][0]), "a1": _r(v["kutu"][2]),
                                    "out": -1 if v["on"] else 1, "yer": f"{kucuk(v['ad'])} dış kirişi (veranda baş makasının altı)"})
        omega_duvar += [{"tur": "bas", "o": "h", "perp": 5, "a0": _r(-SC), "a1": _r(W + SC), "out": -1, "yer": "ön duvar (ön baş makasın altı)"},
                        {"tur": "bas", "o": "h", "perp": _r(DY - 5), "a0": _r(-SC), "a1": _r(W + SC), "out": 1, "yer": "arka duvar (arka baş makasın altı)"}]
    # saçak omegası kart modelinden: duvar ya da kiriş boyunca, saçağa uzamaz (Lokman, 1 Kasım 2026 15:19; D-41); baş makas betopanı levhasında
    # ve aynı hatta devam eden veranda omegasında kesik. Sayı saçak hattının boyundan, liste ve gerçek listeler gibi (Lokman, 31 Ekim; D-39).
    govde_p = Polygon(HZ["govde"]) if GIR else box(0, 0, W, DY)
    KP_SOM = [p for p in ((SAYIM.get("kenar") or {}).get("parcalar") or []) if p["kart"] == "CK-01"]
    hat_k = lambda p: (p["bilgi"].get("Cati"), p["bilgi"].get("Hat", p["parca"]))
    hat_n, hat_dik = defaultdict(int), {}
    for p in KP_SOM:
        if p["parca"] not in SOM:
            raise Desteklenmiyor(f"kart modelinin IFC'sinde {p['parca']} yok")
        hat_n[hat_k(p)] += 1
        x0, y0, _z0, x1, y1, _z1 = SOM[p["parca"]]
        ex, ey = abs(x1 - x0 - p["boy_cm"]) < 0.5, abs(y1 - y0 - p["boy_cm"]) < 0.5    # parçanın boyu kutunun hangi kenarı
        if ex != ey:
            if hat_dik.setdefault(hat_k(p), ey) != ey:
                raise Desteklenmiyor(f"kart modelinin saçak omegası hattı {hat_k(p)} iki yönde")
    oms = []
    for p in KP_SOM:
        x0, y0, _z0, x1, y1, _z1 = SOM[p["parca"]]
        if hat_k(p) not in hat_dik:                                      # boyu kesitin eniyle aynı, hattında da yönü belli parça yok
            raise Desteklenmiyor(f"kart modelinin saçak omegası {p['parca']}: yönü kutusundan okunamıyor")
        b, dik = p["bilgi"], hat_dik[hat_k(p)]                          # dik: hat y boyunca (plan çerçevesinde dikey)
        yuz = "sol" if b["Yuz"] == "sol" else "sağ"
        perp, a0, a1 = ((x0 + x1) / 2, y0, y1) if dik else ((y0 + y1) / 2, x0, x1)
        orta = Point(perp, (a0 + a1) / 2) if dik else Point((a0 + a1) / 2, perp)
        if p["parca"].startswith("VERANDA_"):                            # taşan verandanın yan kirişi (K5b)
            v = next((v for v in VR if kucuk(v["ad"]) == kucuk(b.get("Cati", ""))), None)
            if v is None:
                raise Desteklenmiyor(f"kart modelinin saçak omegası {p['parca']}: çatısı ({b.get('Cati')}) taşan verandalarda yok")
            yer = (f"{kucuk(v['ad'])} {yuz} yan kirişi" if any(box(*r).buffer(0.5).contains(orta) for r in v["yan_k"])
                   else f"{kucuk(v['ad'])} {yuz} saçağı, kalkan saçağı")
        elif b.get("Cati") in MAHAL_AD:                                  # köşe kırması (İE-17 PR-2): mahalin çatısının saçağı, kirişin üstünde
            yer = f"{kucuk(b['Cati'])} saçağının altındaki kiriş"
        elif GIR or CAP:                                                 # girintili gövde, çapraz cumba: saçak hattının adı çatı tanımından
            h = next((h for h in GC["sacak_hatlari"] if h.get("dik", False) == dik and abs(h["perp"] - perp) < 0.6 and h["a0"] - 0.5 <= a0 and a1 <= h["a1"] + 0.5), None)
            if h is None:
                raise Desteklenmiyor(f"kart modelinin saçak omegası {p['parca']} çatının hiçbir saçak hattında değil")
            yer = f"{h['ad']} saçağının altındaki duvar" if govde_p.contains(orta) else f"{h['ad']} saçağı, kalkan saçağı"
        else:
            yer = f"{yuz} duvar" if govde_p.contains(orta) else f"{yuz} saçak, {'ön' if a1 < DY / 2 else 'arka'} kalkan saçağı"
        if not p["parca"].startswith("VERANDA_") and b.get("Cati") not in MAHAL_AD and not any(
                box(*r_).buffer(1.0).intersects(orta) for r_ in [q_["rect"] for q_ in HZ["panolar"]] +
                [k_["rect"] for v_ in verandalar for k_ in v_["kiris"] if isinstance(k_, dict) and "rect" in k_]):
            # Saçak omegası duvar ya da kiriş boyuncadır, saçağa uzamaz (M-01, D-41; Lokman, 7 Aralık 2026 11:58:28 UTC: "bu kuralı belki sana
            # 2 ay önce ilk evlerde verdim ... standart beşik çatı gibi düşün"): altında duvar panosu ya da veranda kirişi olmayan parça
            # (kart modelinin, kalkanın ötesindeki saçağa koyduğu parça; BK-116'da görüldü) çizilmez. Mühürlü 63 m² evde böyle parça yok.
            continue
        n_ = hat_n[hat_k(p)]
        hat_ = (f"{fmtc(p['boy_cm'])} cm, {'kiriş' if p['parca'].startswith('VERANDA_') else 'duvar'} boyunca, saçağa uzamaz (D-41)" +
                (f"; hattında {n_} parça, baş makas betopanında ya da aynı hatta devam eden veranda omegasında kesik" if n_ > 1 else "") +
                f"; sayı saçak hattının boyundan, {fmtc(b.get('HatBoyu_cm', p['boy_cm']))} cm (kart modeli ve liste, gerçek listeler gibi; D-39)")
        oms.append({"tur": "sacak", "o": "v" if dik else "h", "perp": _r(perp), "a0": _r(a0), "a1": _r(a1), "out": -1 if b["Yuz"] == "sol" else 1,
                    "yer": yer, "hat": hat_})
    if bool(oms) != bool(satirlar("100'lük saçak omegası")):
        raise Desteklenmiyor("saçak omegası " + ("kart modelinde var, listede yok" if oms else "listede var, kart modelinde yok"))
    omega_duvar = oms + omega_duvar
    if GVK:                                       # gömme veranda: verandaya bakan gövde duvarları 100'lük duvar omegası (kapı üstünden geçer)
        vx, vy = (GVK["vk"][0] + GVK["vk"][2]) / 2, (GVK["vk"][1] + GVK["vk"][3]) / 2
        _kirma_gv = any(m.get("tip") == "kirma" for m in (HZ.get("cati_serit") or {}).get("mahal_catilari", []))
        for (yon, c, t, tur), ar in sorted(hat.items(), key=lambda kv: (kv[0][0], kv[0][1])):
            if tur != "dis" or (yon == "y" and min(abs(c - 5), abs(c - (W - 5))) < 1) or (yon == "x" and min(abs(c - 5), abs(c - (DY - 5))) < 1):
                continue
            if GIR and any(SINIR.intersection(LineString([(c + k * t / 2, a0), (c + k * t / 2, a1)] if yon == "y" else
                                                         [(a0, c + k * t / 2), (a1, c + k * t / 2)])).length > 0.5 * (a1 - a0)
                           for k in (-1, 1) for a0, a1 in birlestir(ar, tol=12)):
                continue                        # girintili gövde: gövdenin dış çizgisindeki duvar (saçak ya da baş makas omegası alır)
            for a0, a1 in birlestir(ar, tol=12):
                # D-212 anahtarlı evde duvarın üstünde saçak omegası ya da baş makas omegası varsa ikinci omega konmaz, yalnız açıkta
                # kalan boy (63 m² evdeki gibi tek omega). Köşe kırmalı gömme verandada (63 m²) baş makas omegası duvar omegasına göre
                # kısalır; orada yalnız saçak omegasına bakılır.
                dolu_ = sorted((max(a0, q_["a0"]), min(a1, q_["a1"])) for q_ in omega_duvar
                               if D212 and q_["tur"] in (("sacak",) if _kirma_gv else ("sacak", "bas"))
                               and q_["o"] == ("h" if yon == "x" else "v") and abs(q_["perp"] - c) < 6
                               and min(a1, q_["a1"]) - max(a0, q_["a0"]) > 1)
                bos_, k_ = [], a0
                for d0_, d1_ in dolu_:
                    if d0_ - k_ > 12:
                        bos_.append((k_, d0_))
                    k_ = max(k_, d1_)
                if a1 - k_ > 12:
                    bos_.append((k_, a1))
                for b0_, b1_ in (bos_ if dolu_ else [(a0, a1)]):
                    omega_duvar.append({"tur": "duvar", "o": "h" if yon == "x" else "v", "perp": _r(c), "a0": _r(b0_), "a1": _r(b1_),
                                        "out": (1 if vy > c else -1) if yon == "x" else (1 if vx > c else -1),
                                        "yer": f"{GVK['e']} bakan gövde duvarı"})
        # dış hattın bir kısmı kiriş: omega kirişin üstünden geçer
        for o in omega_duvar:
            for r in (k["rect"] for k in verandalar[-1]["kiris"]):
                yat = r[2] - r[0] > r[3] - r[1]
                k0, k1 = (r[0], r[2]) if yat else (r[1], r[3])
                if ((o["o"] == "h") == yat and abs(o["perp"] - ((r[1] + r[3]) / 2 if yat else (r[0] + r[2]) / 2)) < 0.6
                        and min(o["a1"], k1) - max(o["a0"], k0) > 1):        # omega parçası kirişin üstünden geçiyor (saçak omegası hat hat parçalı)
                    if " duvar" in o["yer"]:
                        o["yer"] = o["yer"].replace(" duvar", f" duvar ve {'veranda' if GVK['nis'] else GVK['ad']} kirişi", 1)
                    elif GIR or CAP:                            # girintili gövdenin, çapraz cumbanın kalkan hattı (baş makas omegası)
                        o["yer"] += f", {GVK['ad']} kirişinin üstünde"
    if PCU and GV and VPN:                         # BK-113: ana çatının saçak hattı panelli verandanın üstünde de sürer; orada duvar yok, kiriş panelin
        _vk = [min(q[0] for q in GV["poligon"]), min(q[1] for q in GV["poligon"]), max(q[0] for q in GV["poligon"]), max(q[1] for q in GV["poligon"])]
        omega_duvar = [o for o in omega_duvar     # altında: duvar üstü kotunda omega parçası askıda kalır, çizilmez
                       if not (o["tur"] == "sacak" and o["o"] == "v" and _vk[0] - 0.6 < o["perp"] < _vk[2] + 0.6
                               and o["a0"] > _vk[1] - SC - 1 and o["a1"] < _vk[3] + 0.01)]
    if D212 and GVK and any(m.get("tip") == "kirma" for m in (HZ.get("cati_serit") or {}).get("mahal_catilari", [])):   # köşe kırmalı gömme veranda (Lokman 6 Aralık 07:03): verandaya bakan gövde duvarında baş makas omegası yok, yalnız 100'lük duvar omegası
        for d_ in [o for o in omega_duvar if o["tur"] == "duvar"]:
            for b_ in [o for o in omega_duvar if o["tur"] == "bas" and o["o"] == d_["o"] and abs(o["perp"] - d_["perp"]) < 8]:
                if min(b_["a1"], d_["a1"]) - max(b_["a0"], d_["a0"]) > 1:
                    if d_["a0"] > b_["a0"] + 1:
                        b_["a1"] = min(b_["a1"], d_["a0"])
                    else:
                        b_["a0"] = max(b_["a0"], d_["a1"])
    def _veranda_disi(ic_, ln, yat):
        """Köşe panelli evde (BK-116) gövde çizgisi gömme verandayı da kapsar: hattın verandanın içinde kalan boyu gövdenin dışı (saçak) sayılır."""
        if not (VPK and GV):
            return ic_
        vkes_ = Polygon(GV["poligon"]).buffer(-0.5).intersection(ln)
        vr_ = [sorted([round(min(q[0 if yat else 1] for q in g.coords), 2), round(max(q[0 if yat else 1] for q in g.coords), 2)])
               for g in getattr(vkes_, "geoms", [vkes_]) if not g.is_empty and g.length > 0.5]
        return [list(t_) for t_ in cikar(ic_, [[v0_ - 0.5, v1_ + 0.5] for v0_, v1_ in birlestir(vr_)])]

    if ICB:     # D-220. Lokman, 7 Aralık 2026 19:33:17 UTC: "iç tarafta kalan baş makas omegasını kaldır" (adım 7, MKS07 altı); 15:00:31 UTC:
        # "63 m² de içte kalan tüm baş makas omegalarını kaldır"; 15:07:52 UTC çizimi: ortadaki saçak ucu "hiç olmayacak".
        # Gövdenin içinde, altında aynı yönde duvar ya da kiriş olmayan baş makas omegası kalkar; içteki ucuna bağlı saçak parçası da kalkar.
        kir_ = [k["rect"] for v in verandalar for k in v["kiris"]]
        yeni_ = []
        for o in omega_duvar:
            if o["tur"] != "bas":
                yeni_.append(o)
                continue
            yat = o["o"] == "h"
            des = [list(a) for (yon, c, _t, _tur), ar in hat.items() if (yon == "x") == yat and abs(c - o["perp"]) < 8 for a in ar]
            des += [[r[0], r[2]] if yat else [r[1], r[3]] for r in kir_ if ((r[2] - r[0]) > (r[3] - r[1])) == yat
                    and abs(((r[1] + r[3]) / 2 if yat else (r[0] + r[2]) / 2) - o["perp"]) < 8]
            des = birlestir([[max(a0, o["a0"]), min(a1, o["a1"])] for a0, a1 in des if min(a1, o["a1"]) > max(a0, o["a0"])], tol=12)
            ln = LineString([(o["a0"], o["perp"]), (o["a1"], o["perp"])] if yat else [(o["perp"], o["a0"]), (o["perp"], o["a1"])])
            kes = govde_p.intersection(ln)
            ic_ = birlestir(sorted([round(min(q[0 if yat else 1] for q in g.coords), 2), round(max(q[0 if yat else 1] for q in g.coords), 2)]
                                   for g in getattr(kes, "geoms", [kes]) if not g.is_empty and g.length > 0.5))
            ic_ = _veranda_disi(ic_, ln, yat)
            def _icte(m):                                                   # hattın iki yanı da gövdenin içinde (dış duvar ve kalkan hattı değil)
                return all(govde_p.contains(Point((m, o["perp"] + k)) if yat else Point((o["perp"] + k, m))) for k in (-8, 8))
            bos = [b for b in cikar(ic_, des) if b[1] - b[0] > 20 and _icte((b[0] + b[1]) / 2)]   # gövdenin içinde, altında destek olmayan aralık
            if not bos:
                yeni_.append(o)
                continue
            ic_kal = cikar(ic_, bos)
            for t0, t1 in cikar([[o["a0"], o["a1"]]], bos):
                if any(min(t1, i1) - max(t0, i0) > 1 for i0, i1 in ic_kal):   # içteki ucu kalkan saçak parçası da kalkar
                    yeni_.append(dict(o, a0=_r(t0), a1=_r(t1)))
        omega_duvar = yeni_
    if BMK:     # Lokman, 7 Aralık 2026 15:36:14 UTC: "kırmızı ile gösterdiğim yerden baş makas omegasının kulağını kes" (adım 7, saçağa çıkan uç).
        # 15:02:27 UTC: "dıştaki değilde içteki omega kulağı kesilecek … montajcı sahada düz olan dışarda kalan kulağı kesiyor".
        # Baş makas omegasının gövde dışındaki (saçaktaki) aralıkları `kulaksiz`: rehber iç kulağı orada çizmez. Başka hiçbir şey değişmez.
        # Lokman, 8 Aralık 2026 07:20:51 UTC (71 m², cumbanın verandaya bakan saçağı): "içteki baş makas omegası kulağını kesmemişsin":
        # gömme verandanın üstü de gövdenin dışıdır; orada saçağa çıkan uç da kulaksız. Veranda poligonu gövde dikdörtgeninden çıkarılır
        # Yalnız `rehber.bas_makas_omegasi: "kulak_kesik_verandada"` yazan evde (71 m²); 63 m² `kulak_kesik` ile aynen kalır
        # (Lokman, 7 Aralık 2026 11:13:04 UTC: "63 m² kesinlikle üzerine birşey yazma"; test `test_rehber_tk11_onayli`).
        kapali_p = govde_p.difference(Polygon(GVK["poligon"])) if (BMK_V and GVK and GVK.get("poligon")) else govde_p
        yeni_ = []
        for o in omega_duvar:
            if o["tur"] != "bas":
                yeni_.append(o)
                continue
            yat = o["o"] == "h"
            ln = LineString([(o["a0"], o["perp"]), (o["a1"], o["perp"])] if yat else [(o["perp"], o["a0"]), (o["perp"], o["a1"])])
            kes = kapali_p.intersection(ln)
            ic_ = birlestir(sorted([round(min(q[0 if yat else 1] for q in g.coords), 2), round(max(q[0 if yat else 1] for q in g.coords), 2)]
                                   for g in getattr(kes, "geoms", [kes]) if not g.is_empty and g.length > 0.5))
            ic_ = _veranda_disi(ic_, ln, yat)
            kul = [[a0, a1] for a0, a1 in cikar([[o["a0"], o["a1"]]], ic_) if a1 - a0 > 0.5]
            yeni_.append(dict(o, **({"kulaksiz": [[_r(a), _r(b)] for a, b in kul]} if kul else {})))
        omega_duvar = yeni_
    OMP = []                                       # kart modelinin tavan omegası parçaları
    for p in SAYIM["yerlesim"]["parcalar"]:
        if not p["parca"].startswith("OMEGA"):
            continue
        m = re.match(r"^(x|y) = (-?[\d.]+), (-?[\d.]+)–(-?[\d.]+)", p["aciklama"])      # taşan verandada y < 0
        OMP.append({"eksen": m.group(1), "s": float(m.group(2)), "a0": float(m.group(3)), "a1": float(m.group(4)), "yer": p["bilgi"]["Yer"],
                    "mahal": p["bilgi"].get("Mahal") or "", "boy": p["boy_cm"], "tavan": p["bilgi"].get("Tavan"), "kart": p.get("kart"),
                    "sirt": p["bilgi"].get("Sirt_cm")})

    def kart_ls(kod):
        """Kartın listedeki satırı (kartın ilk bulunan satır adı)."""
        on = next((a for a in (KARTLAR.get(kod) or {}).get("liste", {}).get("satirlar", []) if satirlar(a)), None)
        return ls(on) if on else "listede satırı yok"
    for q in OMP:
        if q["yer"] == "duvar_ekseni":                # kart ve sırt modelden: 100'lük iç duvarın üstü OM-02 (100'lük duvar omegası), sırt 10,5 (D-32 ve ek)
            omega_duvar.append({"tur": "ic", "o": "h" if q["eksen"] == "y" else "v", "perp": _r(q["s"]), "a0": _r(q["a0"]), "a1": _r(q["a1"]), "out": 1,
                                "yer": f"iç duvar ({q['eksen']} = {fmtc(q['s'])})", "kart": q["kart"], "liste": kart_ls(q["kart"]),
                                **({"sirt": q["sirt"]} if q["sirt"] else {})})
    SIRT = next((q["sirt"] for q in OMP if q["yer"] == "duvar_ekseni" and q["sirt"]), None)   # 100'lük iç duvarın üstündeki 100'lük duvar omegasının sırtı
    omega = [{"yon": "y" if q["eksen"] == "x" else "x", "konum": _r(q["s"]), "bas": _r(q["a0"]), "son": _r(q["a1"]),
              "oda": KIM.get(BIRLES.get(q["mahal"], q["mahal"]), "veranda"), "boy": _r(q["boy"])} for q in OMP if q["yer"] != "duvar_ekseni"]

    # ---------- tavan ----------
    if ASMA:
        TH = _pr(kurallari_oku()["prefabrik"], "tavan_h_aralik_m") * 100
        # oda içi omegalar mahyaya paralel: mahya y yönündeyse x = s hatları (y boyunca), x yönündeyse (TK-04) y = s hatları; H'lar onlara dik
        EKS = {q["eksen"] for q in OMP if q["yer"] != "duvar_ekseni"}
        if len(EKS) > 1:
            raise Desteklenmiyor("asma tavanın oda içi omegaları iki yönde; rehber tek yöndekileri dizer")
        EKS = EKS.pop() if EKS else "x"
        xhat = [(q["s"], q["a0"], q["a1"]) for q in OMP if q["eksen"] == EKS]
        th, goz = [], []
        for ad, kim, _, _ in ODA:
            yesil = any(w in ad for w in ("BANYO", "WC"))
            for a in [ad] + [b for b, h in BIRLES.items() if h == ad]:
                for x0, y0, x1, y1 in dikdortgenler(POLY[a]["poligon"]):
                    if EKS == "y":                    # omegalar x boyunca: gözler y'de omegalarla, x'te soldan kuralın aralığıyla bölünür
                        cut = sorted({y0, y1} | {s for s, r0, r1 in xhat if y0 + 1 < s < y1 - 1 and r0 < (x0 + x1) / 2 < r1})
                        xc = [x0]
                        while xc[-1] + TH < x1 - 5:
                            xc.append(xc[-1] + TH)
                        xc.append(x1)
                        for ya, yb in zip(cut, cut[1:]):
                            ga, gb = ya + (0 if ya == y0 else 3.25), yb - (0 if yb == y1 else 3.25)
                            for xa, xb in zip(xc, xc[1:]):
                                goz.append([_r(xa), _r(ga), _r(xb), _r(gb), yesil, kim])
                            for xh in xc[1:-1]:
                                th.append({"o": "v", "perp": _r(xh), "a0": _r(ga), "a1": _r(gb), "oda": kim})
                        continue
                    cut = sorted({x0, x1} | {s for s, r0, r1 in xhat if x0 + 1 < s < x1 - 1 and r0 < (y0 + y1) / 2 < r1})
                    yc = [y1]
                    while yc[-1] - TH > y0 + 5:
                        yc.append(yc[-1] - TH)
                    yc.append(y0)
                    for xa, xb in zip(cut, cut[1:]):
                        ga, gb = xa + (0 if xa == x0 else 3.25), xb - (0 if xb == x1 else 3.25)
                        for ya, yb in zip(yc[1:], yc):
                            goz.append([_r(ga), _r(ya), _r(gb), _r(yb), yesil, kim])
                        for yh in yc[1:-1]:
                            th.append({"o": "h", "perp": _r(yh), "a0": _r(ga), "a1": _r(gb), "oda": kim})
        tavan = {"tip": "asma", "h": th, "goz": goz, "h_aralik": f"{fmtc(TH)} cm (kural: tavan_h_aralik_m); omega hatlarına dik"}
    else:
        tavan = {"tip": "ters", "boardex": []}
    # Açık mahalin tavanı (Lokman, 31 Ekim 2026 19:23: "verandayı yeşil alçıpan ile ters tavan yap"): ana çatının altındaki açık mahalde (gömme
    # veranda, balkon, niş) kart modelinin tavan omegalarının altına yeşil alçıpan, kolon ve kirişlerin arasında; odaların tavanı asma da olsa
    # burada ters tavan (açık mahalde H ve göz yok, `tavan_katmani.py`). Liste bu alanı "Tavan yeşil alçıpan" satırında veranda tavanı olarak sayar
    # (kitap `veranda_tavani.prefabrik`). Taşan verandada da (BK-14): kart modeli tavan omegasını yavru makasların altına, kolon ve kirişlerin
    # arasına koyar (`motor/yerlesim/tavan.py`); alçıpan onların altına. Omegası olmayan taşan verandanın tavanı gösterilmez, metin söyler.
    from shapely.geometry import Point as _Nk, Polygon as _Pg, box as _kutu
    from shapely.ops import unary_union

    def acik_tavan(ad, Ad, poligon, engel, zorunlu):
        """Açık mahalin tavanı: alan (mahal − kolon ve kiriş izleri) ve omega yönü kart modelinin o alandaki tavan omegalarından."""
        alan = _Pg(poligon).difference(unary_union([_kutu(*r) for r in engel]))
        icte = alan.buffer(1)
        yon = {o["yon"] for o in omega if o["oda"] == "veranda"
               and icte.contains(_Nk(((o["bas"] + o["son"]) / 2, o["konum"]) if o["yon"] == "x" else (o["konum"], (o["bas"] + o["son"]) / 2)))}
        if not yon and not zorunlu:
            return None
        if len(yon) != 1:
            raise Desteklenmiyor(f"{ad}: kart modelinde tavan omegası {'yok' if not yon else 'iki yönde'}; ters tavanın alçıpanı omegalara vidalanır")
        parca = [g for g in getattr(alan, "geoms", [alan]) if g.area > 1]
        if any(g.interiors for g in parca):
            raise Desteklenmiyor(f"{ad}: kolon ya da kiriş mahalin içinde; tavan alanı delikli")
        return {"ad": Ad, "yon": yon.pop(), "rects": [[_r(t) for t in q] for g in parca for q in dikdortgenler([list(c) for c in g.exterior.coords[:-1]])]}
    if GVK and GVK["panel"]:                    # panelli verandada tavan gösterilmez: kart modelinin veranda tavan omegaları duvar üstü kotunda,
        _vp = _Pg(GVK["poligon"]).buffer(1)     # panelin üstünde kalır; panelin altında tavan kuralı yok (BK-106 › Bilinen açıklar)
        omega = [o for o in omega if not (o["oda"] == "veranda" and _vp.contains(
            _Nk(((o["bas"] + o["son"]) / 2, o["konum"]) if o["yon"] == "x" else (o["konum"], (o["bas"] + o["son"]) / 2))))]
    if GVK and not GVK["panel"]:                # panelli verandanın tavanı gösterilmez (panelin altında tavan kuralı yok; BK-106 › Bilinen açıklar)
        tavan["acik"] = [acik_tavan(GVK["ad"], GVK["Ad"], GVK["poligon"], GVK["engel"], True)]
    VR_TAVAN = []                                 # tavanı kurulan taşan verandaların adı

    def sirala(adlar):
        return adlar[0] if len(adlar) == 1 else ", ".join(adlar[:-1]) + " ve " + adlar[-1]
    for v in VR:
        x0_, y0_, x1_, y1_ = v["rect"]
        a_ = acik_tavan(v["ad"], v["ad"][:1].upper() + v["ad"][1:], [(x0_, y0_), (x1_, y0_), (x1_, y1_), (x0_, y1_)], v["kolon"] + v["bas_k"] + v["yan_k"],
                        False)
        if a_:
            tavan.setdefault("acik", []).append(a_)
            VR_TAVAN.append(v["ad"])

    # Saçak omegasının geldiği yere 60'lık tavan omegası gelmez (kural tablosu `tavan_omegasi_sacakta`; Lokman, 4 Aralık 2026 14:44:47 UTC:
    # "100'lük sacak sacının geldiği yere 60'lık omega gelmez zaten 100'lük saçak sacının iç tarafında kulak var"). Kart modeli ters tavanın ilk
    # hattını duvarın yüzüne koyar (`tavan_omegasi_yerlesimi`); saçak duvarında hat saçak omegasının izine düşer. Rehber hattın o kısmını çizmez:
    # tavanın kenarı saçak omegasının iç kulağına gelir (`sac_sozleri.tavan_omegasi_sacakta`; 62 m² ev aynı işlevi kullanır).
    omega, SOM_CIKAN = SS.tavan_omegasi_sacakta(omega, omega_duvar, _r)
    # BK-118 (D-213; şimdilik yalnız 63 m², `rehber.surum`): (1) 100'lük duvar omegasının geldiği yere de 60'lık tavan omegası gelmez (Lokman,
    # 6 Aralık 2026 18:19:56 UTC: "100'lük dış duvar omegasının üstünü tekrardan 60'lık omega geliyor ... iç içe geçmiş bir omega"); kural saçak
    # omegasındakiyle aynı işlevden. (2) İçerideki kirişler rehberde de görünür (Lokman, 18:20:55 UTC: "yaşam alanın tam ortasında profil var
    # onuda göstermemiz lazım"): tavan kirişi (D-107, `tavan_kirisi.bul`) ve duvarsız sınırın kirişi (`ic_kiris_hatlari`); liste ve ön onay
    # planı aynı işlevlerden okur (D-28 madde 1). Rehber kirişi yüzden yüze çizer; tavan omegası kirişin yüzünde biter.
    IC_KIRIS = []
    if D212:
        omega, _n = SS.tavan_omegasi_sacakta(omega, omega_duvar, _r, turler=("duvar",))
        SOM_CIKAN += _n
        from motor import tavan_kirisi as _TKR
        for k_ in _TKR.bul(plan, ie)["kirisler"]:
            c_, (a_, b_) = k_["eksen_cm"], k_["uclar_cm"]
            r_ = [a_, c_ - 5.0, b_, c_ + 5.0] if k_["yon"] == "x" else [c_ - 5.0, a_, c_ + 5.0, b_]
            IC_KIRIS.append({"rect": [_r(t) for t in r_], "L": k_["liste_boyu_cm"], "tur": "tavan",
                             "bu": f"{kucuk(oda_adi(k_['oda'], []))} · tavan kirişi · L {fmtc(k_['liste_boyu_cm'])} cm: odanın ortasında, duvardan duvara "
                                   f"(yüzden yüze {fmtc(k_['yuzden_yuze_cm'])} cm, iki ucu duvarın içine 10 cm girer); makaslar üstüne oturur"})
        _hat = LU.ic_kiris_hatlari(plan)
        _as = [s_.get("arasi", []) if isinstance(s_, dict) else s_ for s_ in (ie.get("acik_sinirlar") or [])
               if not (isinstance(s_, dict) and s_.get("kiris") is False)]   # D-298: kirişsiz sınır atlanır; yeni biçim {"arasi": [...], "parca_cm": ...} (71 m²)
        for i_, (x0_, y0_, x1_, y1_) in enumerate(_hat):
            _yer = " ile ".join(kucuk(oda_adi(a_, [])) for a_ in _as[i_]) + " arası" if len(_as) == len(_hat) else "iki oda arası"
            L_ = (x1_ - x0_) + (y1_ - y0_)
            r_ = [x0_ - 5.0, y0_, x1_ + 5.0, y1_] if abs(x1_ - x0_) < 1e-6 else [x0_, y0_ - 5.0, x1_, y1_ + 5.0]
            _dik = abs(x1_ - x0_) < 1e-6
            # Sınır kirişi devam ettiği duvarın sıfırındadır (Lokman, 6 Aralık 2026 18:40:34 UTC: "bu profili duvarın sıfırına al"): sınır
            # çizgisi duvarın bir yüzündeyse kirişin o yüzü duvarın yüzüyle hizalanır, kiriş duvarın üstüne doğru durur
            _c, _j = (x0_, 0) if _dik else (y0_, 1)
            for d_ in plan.duvarlar:
                if (d_.yon == "y") == _dik and d_.h < 5.0 and abs(abs(_c - d_.c) - d_.h) < 0.1 and (
                        abs(d_.a0 - (y1_ if _dik else x1_)) < 2 * d_.h + 0.1 or abs(d_.a1 - (y0_ if _dik else x0_)) < 2 * d_.h + 0.1):
                    r_[_j], r_[_j + 2] = (_c - 10.0, _c) if _c > d_.c else (_c, _c + 10.0)
                    break
            # ucu bir duvarın eksenindeyse o duvarın yüzünde biter
            for j_ in ((1, 3) if _dik else (0, 2)):
                for d_ in plan.duvarlar:
                    if (d_.yon == "x") == _dik and abs(d_.c - r_[j_]) < 0.1 and d_.a0 - d_.h - 0.1 <= (x0_ if _dik else y0_) <= d_.a1 + d_.h + 0.1:
                        r_[j_] += d_.h if j_ < 2 else -d_.h
                        break
            for q_ in IC_KIRIS:                                     # tavan kirişiyle buluştuğu uçta onun yüzünde biter (kesişmesin, boşluk kalmasın)
                t_ = q_["rect"]
                if (r_[0] < t_[2] and t_[0] < r_[2] and r_[1] < t_[3] + 1.5 and t_[1] - 1.5 < r_[3]) if _dik else (
                        r_[0] < t_[2] + 1.5 and t_[0] - 1.5 < r_[2] and r_[1] < t_[3] and t_[1] < r_[3]):
                    if abs(x1_ - x0_) < 1e-6:
                        r_[1], r_[3] = (t_[3], r_[3]) if (t_[1] + t_[3]) / 2 < (r_[1] + r_[3]) / 2 else (r_[1], t_[1])
                    else:
                        r_[0], r_[2] = (t_[2], r_[2]) if (t_[0] + t_[2]) / 2 < (r_[0] + r_[2]) / 2 else (r_[0], t_[0])
            IC_KIRIS.append({"rect": [_r(t) for t in r_], "L": L_, "tur": "sinir",
                             "bu": f"{_yer} · duvarsız sınırın kirişi · L {fmtc(L_)} cm: iki oda arasında duvar yok, kiriş duvarın sıfırında, sınır "
                                   f"boyunca gider"})
        for i_, q_ in enumerate(IC_KIRIS):
            olcu_ = f"L {LU.mm(q_.pop('L'))}"
            q_["liste"] = ls("Kutu profil (kiriş)", olcu_) if satirlar("Kutu profil (kiriş)", olcu_) else f"listede kiriş {olcu_} satırı yok"
            q_["order"] = 1 + max([k_["order"] for v_ in verandalar for k_ in v_["kolon"] + v_["kiris"]], default=-1) + i_   # veranda kirişlerinin ardından
        _om = []
        for o in omega:                                             # tavan omegası kirişin yüzünde biter
            par = [(o["bas"], o["son"])]
            for q_ in IC_KIRIS:
                t_ = q_["rect"]
                (p0, p1), (u0, u1) = ((t_[1], t_[3]), (t_[0], t_[2])) if o["yon"] == "x" else ((t_[0], t_[2]), (t_[1], t_[3]))
                if not (p0 - 5.5 < o["konum"] < p1 + 5.5):
                    continue
                par = [z for a, b in par for z in ((a, min(b, u0)), (max(a, u1), b)) if z[1] - z[0] > 0.5]
            if par == [(o["bas"], o["son"])]:
                _om.append(o)
            else:
                _om += [{**o, "bas": _r(a), "son": _r(b), "boy": _r(b - a)} for a, b in par]
        omega = _om

    # ---------- saçak sacı, kalkan, çatı yüzleri ----------
    ASIK_C = []                                   # BK-113 (`rehber.cumba_ic_ucu`): cumbanın iç ucundaki tek C
    if GIR or CAP:                                # saçak hatları, kalkanlar ve yüzler çatının kendi kenar ve yüzlerinden (`girinti.py`, `capraz.py`)
        sacak, kalkan, yuz, dere_hat, hadve_ar = GC["sacak"], GC["kalkan"], GC["yuz"], GC["dere_hat"], GC["hadve_ar"]
        # Cumbanın iç ucundaki makas son ana makasın önünde durur (D-154). Makasın önde durduğu yerde baş makas betopanı yoktur (kural tablosu
        # `betopan_cumba_makasi`; Lokman, 4 Aralık 2026 21:52:06 UTC: "ana makasın önüne gelen cumba makasının olduğu yerde betopan kaplama
        # yapmıyoruz"). Kalkan `onde`: makasın kalkan boyunca iki ucu ve çatısı; betopanın alt kenarı orada makasın üst başlığının dış çizgisidir.
        for mk_ in makas:
            if not mk_.get("ic_uc"):
                continue
            kk = [k_ for k_ in kalkan if abs(k_["r"] - math.pi / 2) < 1e-3 and k_["p"] == 1 and mk_["yon"] == "y"
                  and abs(k_["O"][0] + girinti.IC_UC - mk_["konum"]) < 0.05]
            if len(kk) != 1:
                raise Desteklenmiyor(f"cumbanın iç ucundaki makas {mk_['ad']}: önünde durduğu kalkan bulunamadı (konum {mk_['konum']:g}); "
                                     "betopan kesimi yalnız sağ kalkanda kuruldu")
            kk[0].setdefault("onde", []).append({"s": [_r(mk_["bas"] - kk[0]["O"][1]), _r(mk_["son"] - kk[0]["O"][1])], "R": mk_["R"], "ad": mk_["ad"]})
        if RH.get("cumba_ic_ucu") == "tek_c":      # BK-113: iç uçta makas yerine tek C; betopan kesimi iç uç makasınınkiyle aynı (`onde`)
            for mk_ in [m_ for m_ in makas if m_["aile"] == "cumba" and m_["rol"] == "bas" and m_["yon"] == "x"]:
                kk = [k_ for k_ in kalkan if k_["R"] == "AN" and abs(k_["r"]) < 1e-3 and k_["p"] == 1 and abs(k_["O"][0]) < 1e-6
                      and k_["O"][1] > mk_["konum"]]
                if len(kk) != 1:
                    raise Desteklenmiyor(f"`rehber.cumba_ic_ucu`: {mk_['ad']} cumbasının arkasındaki ana çatı kalkanı bulunamadı; yalnız öndeki cumbada kuruldu")
                ASIK_C.append({"ad": "Cumba aşık C'si", "konum": _r(kk[0]["O"][1] - girinti.IC_UC), "bas": mk_["bas"], "son": mk_["son"], "R": mk_["R"],
                               "yon": "x", "bu": f"{kk[0]['ad']} önünde · {mk_['ad']} hizasında, L {fmtc(mk_['son'] - mk_['bas'])} cm"})
                kk[0].setdefault("onde_c", []).append({"s": [mk_["bas"], mk_["son"]], "R": mk_["R"], "ad": "Cumba aşık C'si"})
            if not ASIK_C:
                raise Desteklenmiyor("`rehber.cumba_ic_ucu: \"tek_c\"` yalnız önde paralel cumbası olan evde yazılır")
        if GIR and UM:
            # Soru 14 (Lokman, 26 Kasım 2026 23:33:13 UTC kartı "B: Son ana makasa, paftadaki gibi"): veranda makasları kalkan betopanından
            # geçer; betopan o yerlerde kesilir. Yarık makasın çubuklarının plandaki izinden (`ek.kalkan_yariklari`), alttan açık.
            for yr in EKM.kalkan_yariklari(_ek_m, 0.0, 0.8):
                kk = [k_ for k_ in kalkan if abs(k_["r"] - math.pi / 2) < 1e-3 and k_["p"] == 1 and abs(k_["O"][0] + 0.3 - yr["x"]) < 0.05]
                if len(kk) != 1:
                    raise Desteklenmiyor(f"veranda makası {yr['uretim']}: geçtiği kalkan bulunamadı (yüz {yr['x']:g}); betopan yarığı yalnız sağ kalkanda kuruldu")
                kk[0].setdefault("yarik", []).append([_r(yr["s"][0] - kk[0]["O"][1]), _r(yr["s"][1] - kk[0]["O"][1]), yr["z"], yr["uretim"]])
            for k_ in kalkan:                     # arada makasın eninden dar şerit kalacaksa tek kesim (`ek.YARIK_ARASI`; 63 m²: 5,9 cm)
                bir = []
                for y_ in sorted(k_.get("yarik", [])):
                    if bir and y_[0] - bir[-1][1] < EKM.YARIK_ARASI:
                        bir[-1] = [bir[-1][0], max(bir[-1][1], y_[1]), max(bir[-1][2], y_[2]), bir[-1][3] + " + " + y_[3]]
                    else:
                        bir.append(list(y_))
                if bir:
                    k_["yarik"] = bir
            if MAHAL_SACAK:                       # BK-99, D-187: veranda makasının saçak hizasını geçen ucu kesik çizilir (yarıklardan sonra:
                EKM.sacak_hizasinda_kes(_ek_m, GC["mahal_sacak_duzlemleri"])     # yarık makasın bütün çubuklarından ölçülür)
    else:
        E0, E1 = -SC - 0.2, DY + SC + 0.2              # ana çatının kalkan kenarları (alın sacı yüzü)
        sacak = [{"ad": "sol saçak", "o": "v", "face": 0, "out": -1, "a0": E0, "a1": E1, "f0": E0, "f1": E1, "t0": -1.1, "t1": _r(DY + 1.1), "R": "AN"},
                 {"ad": "sağ saçak", "o": "v", "face": W, "out": 1, "a0": E0, "a1": E1, "f0": E0, "f1": E1, "t0": -1.1, "t1": _r(DY + 1.1), "R": "AN"}]
        kalkan = [{"ad": "ön kalkan (MKS01)", "r": 0, "O": [0, 0], "R": "AN", "p": 1, "uc": {"A": -SC, "B": W + SC}, "sm": W / 2, "duvar": {"A": 0, "B": W},
                   "altUc": {"A": True, "B": True}},
                  {"ad": f"arka kalkan (MKS{len(konum):02d})", "r": PI, "O": [0, DY], "R": "AN", "p": -1, "uc": {"A": SC, "B": -(W + SC)}, "sm": -W / 2,
                   "duvar": {"A": 0, "B": -W}, "altUc": {"A": True, "B": True}}]
        yuz = {
            "ML": {"ad": "ana çatı sol yüz", "E": [-SC, 0], "d": [1, 0], "R": "AN", "poly": [[-SC - 1.3, E0], [W / 2, E0], [W / 2, E1], [-SC - 1.3, E1]],
                   "eksen": "y", "hadve": "HA", "_alin": [E0, E1]},
            "MR": {"ad": "ana çatı sağ yüz", "E": [W + SC, 0], "d": [-1, 0], "R": "AN", "poly": [[W / 2, E0], [W + SC + 1.3, E0], [W + SC + 1.3, E1], [W / 2, E1]],
                   "eksen": "y", "hadve": "HA", "_alin": [E0, E1]},
        }
        dere_hat = [{"ad": "sol", "yon": "y", "a0": E0, "a1": E1, "kenar": -SC - 0.2, "out": -1}, {"ad": "sağ", "yon": "y", "a0": E0, "a1": E1, "kenar": W + SC + 0.2, "out": 1}]
        hadve_ar = {"HA": (E0, E1)}
        for v in VR:
            kx0, ky0, kx1, ky1 = v["kutu"]
            M_ = v["M"]
            on = v["on"]
            # verandanın çatısı gövdeye ana kalkanın dış yüzünde biter; ana yüzün devamı olan yüz ana saçağın bittiği yerden başlar
            if on:
                y_ic, y_dis = -1.2, ky0 - 0.2
                y_ic_dev = E0
            else:
                y_ic, y_dis = DY + 1.2, ky1 + 0.2
                y_ic_dev = E1
            vk = v["rect"]
            vad = kucuk(v["ad"])
            for sol in (True, False):
                dev = v["sol_devam"] if sol else v["sag_devam"]
                face_x = vk[0] if sol else vk[2]
                # saçak: devam eden yüzde ana saçağın ucundan, öbüründe gövdenin dış yüzünden
                s0, s1 = sorted((y_dis, y_ic_dev if dev else y_ic))
                tdis = v["dis_y"] + (-1.1 if on else 1.1)
                t0, t1 = sorted((tdis, (y_ic_dev if dev else y_ic)))
                sacak.append({"ad": f"{vad} {'sol' if sol else 'sağ'} saçağı", "o": "v", "face": _r(face_x), "out": -1 if sol else 1, "a0": _r(s0), "a1": _r(s1),
                              "f0": _r(s0), "f1": _r(s1), "t0": _r(t0), "t1": _r(t1), "R": v["R"]})
                dere_hat.append({"ad": f"{vad} {'sol' if sol else 'sağ'}", "yon": "y", "a0": _r(s0), "a1": _r(s1),
                                 "kenar": _r((kx0 - 0.2) if sol else (kx1 + 0.2)), "out": -1 if sol else 1, "veranda": v["ad"]})
            kalkan.append({"ad": f"{vad} kalkanı", "r": 0 if on else PI, "O": [0, _r(v["dis_y"])], "R": v["R"], "p": 1 if on else -1,
                           "uc": {"A": kx0 if on else -kx0, "B": kx1 if on else -kx1}, "sm": M_ if on else -M_,
                           "duvar": {"A": vk[0] if on else -vk[0], "B": vk[2] if on else -vk[2]}, "altUc": {"A": True, "B": True}})
            # yüz: ana yüzün devamıysa ana saçağın kenarına kadar, değilse ana kalkanın altından gövdeye (ana saçağın altında kalır)
            for yan, dev, x0_, x1_, E_, d_ in (("L", v["sol_devam"], kx0 - 1.3, M_, kx0, 1), ("R", v["sag_devam"], M_, kx1 + 1.3, kx1, -1)):
                lo, hi = sorted((y_dis, y_ic_dev if dev else y_ic))
                hk = f"H{v['R']}{yan}"
                hadve_ar[hk] = (lo, hi)
                yuz[f"{v['R']}{yan}"] = {"ad": f"{vad} çatısı {'sol' if yan == 'L' else 'sağ'} yüz", "E": [E_, 0], "d": [d_, 0], "R": v["R"],
                                         "poly": [[x0_, lo], [x1_, lo], [x1_, hi], [x0_, hi]], "eksen": "y", "hadve": hk,
                                         "_alin": [y_dis]}                      # verandanın dış kalkanı (alın sacı)
                if dev:                           # ana yüz veranda yüzüyle sürer: o uçta kalkan boyunca alın sacı yok, çıkan parça da yok
                    yuz[f"M{yan}"]["_alin"] = [x for x in yuz[f"M{yan}"]["_alin"] if abs(x - y_ic_dev) > 0.01]
            # ana kalkanın bu verandanın yanındaki ucu: veranda çatısı ana yüzün devamıysa alın ve Z veranda mahyasından başlar
            KA = kalkan[0] if on else kalkan[1]
            for sol, uc in ((True, "A"), (False, "B")):
                if v["sol_devam" if sol else "sag_devam"]:
                    KA["uc"][uc] = (M_ if on else -M_)
                    KA.setdefault("ucKapali", {})[uc] = True
                    KA["altUc"][uc] = False
    # betopan (125 × 250): kalkan 125 cm'ye sığıyorsa 62 m²'deki gibi yatay levhalar, mahyadan iki yana 250'lik; sığmıyorsa 125'lik dik
    # şeritler. Levhanın yarısından kısa kalan uç "makas ucu" dolgusu (artandan), uzunu kesilmiş levha.
    KA_dik = []
    # Z'nin parça boyu kart modelinin kuralından (`bas_makas_z_yerlesimi`, kenar başına ⌈eğik ÷ parça boyu⌉; liste de böyle sayar), kenarın
    # parça sayısı kart modelinin o kenardaki Z'sinden (aşağıda): 3B'de her eğik kenar o boyda parçalar (62 m²'nin verisinde yok, orada kenar
    # başına tek parça)
    ZP = ((SAYIM.get("kenar") or {}).get("degerler") or {}).get("bas_makas_z_yerlesimi", {}).get("parca_boyu")
    ZM = ((f" Z {fmt(ZP, 1)} m’lik parçalardır: her eğik kenara ⌈eğik boy ÷ {fmt(ZP, 1)}⌉ parça (sayı kart modelinin o kenardaki Z’sinden; "
           "liste de böyle sayar)" + (", verandanın kirişli kalkanında da." if VR else ".")) if ZP else "")
    for KA in kalkan:
        a, b, sm = KA["duvar"]["A"], KA["duvar"]["B"], KA["sm"]
        tan_k = RF[KA["R"]]["tan"]
        _g = KA.get("govde") or KA["duvar"]          # kalkanın yüksekliği gövdenin ucundan (kalkan cumba makasına uzasa da mahya aynı yerde)
        KA_yuk = max(abs(sm - _g["A"]), abs(sm - _g["B"])) * tan_k + 13
        en = 250 if KA_yuk <= 125 else 125
        KA_dik.append(en == 125)
        parca, dolgu = [], []
        for u, w in ((a, sm), (b, sm)):
            yon = 1 if u > w else -1
            s = w
            while abs(u - s) > en + 0.01:
                parca.append([_r(s), _r(s + yon * en)])
                s += yon * en
            if abs(u - s) > en / 2:
                parca.append([_r(s), _r(u)])
            elif abs(u - s) > 0.5:
                dolgu.append([_r(s), _r(u)])
        KA["parca"], KA["dolgu"] = parca, dolgu
        KA["uc"] = {k: _r(t) for k, t in KA["uc"].items()}
        KA["sm"] = _r(sm)
    if ZP:                                        # Z kart modelinden (D-28 madde 1): kalkan ucunun eğik kenarı, kart modelinin o kenardaki Z'si
        P, ZK, eslesen = ZP * 100, [p for p in ((SAYIM.get("kenar") or {}).get("parcalar") or []) if re.fullmatch(DESEN["Z"], p["parca"])], set()
        for p in ZK:
            if p["parca"] not in ZB:
                raise Desteklenmiyor(f"kart modelinin IFC'sinde {p['parca']} yok")
        for KA in kalkan:
            ex = abs(math.cos(KA["r"])) > 0.5                          # kalkan x boyunca (r 0 ya da π), değilse y boyunca (±π/2)
            sg = round(math.cos(KA["r"]) if ex else math.sin(KA["r"]))  # yerel eksen → plan
            duz, mah = (KA["O"][1] if ex else KA["O"][0]), KA["sm"] * sg  # kalkanın düzlemi ve mahyası (plan)
            cos_k = 1 / math.hypot(1, RF[KA["R"]]["tan"])
            KA["z_parca"], KA["z_n"], KA["z_kart"] = _r(P), {}, {}
            for u in ("A", "B"):                                         # A: planda küçük uç (sol ya da ön), B: büyük uç
                es = []
                for p in ZK:
                    x0, y0, _z0, x1, y1, _z1 = ZB[p["parca"]]
                    d_, b_ = ((y0 + y1) / 2, (x0 + x1) / 2) if ex else ((x0 + x1) / 2, (y0 + y1) / 2)
                    if abs(d_ - duz) < 30 and (b_ < mah) == (u == "A"):
                        es.append(p)
                yan = "ön/sol" if u == "A" else "arka/sağ"
                if len(es) != 1:
                    raise Desteklenmiyor(f"{KA['ad']} {yan} eğik kenarı: kart modelinde {len(es)} Z kenarı")
                n, Ls = math.ceil(es[0]["boy_cm"] / P - 1e-6), abs(KA["sm"] - KA["uc"][u]) / cos_k
                if not (n - 1) * P < Ls - 1 or Ls > n * P + 1:          # rehberin kenarı kart modelinin parçalarını taşımıyor
                    raise Desteklenmiyor(f"{KA['ad']} {yan} eğik kenarı {fmtc(Ls)} cm, kart modelinde {fmtc(es[0]['boy_cm'])} cm ({n} Z parçası)")
                eslesen.add(es[0]["parca"])
                KA["z_n"][u], KA["z_kart"][u] = n, _r(es[0]["boy_cm"])
        if eslesen != {p["parca"] for p in ZK}:
            raise Desteklenmiyor(f"kart modelinin Z'si rehberin kalkanlarında yok: {sorted({p['parca'] for p in ZK} - eslesen)}")

    # ---------- aşıklar ----------
    if GIR or CAP:                                # kart modelinin aşıkları, yüz ve sıra bilgisiyle (`girinti.py`, `capraz.py`)
        asik, AL = GC["asik"], []
    else:
        def sira_ana(sol):
            """Kart modelinin aşık sıraları (yüz, saçaktan eğim boyunca) ve sıra başına parça boyları (arka uçtan)."""
            rows = defaultdict(list)
            for n, k in IFC.items():
                if not n.startswith("ASIK"):
                    continue
                xc = (k[0] + k[3]) / 2
                if (xc < W / 2) != sol:
                    continue
                rows[round(xc, 2)].append((k[1], k[4]))
            out = []
            for xc in sorted(rows, reverse=not sol):
                s = ((xc + SC) if sol else (W + SC - xc)) / COS
                ps = sorted(rows[xc], key=lambda p: -p[1])     # arka uçtan öne
                out.append((round(s, 2), [round(p[1] - p[0], 2) for p in ps]))
            return out

        def sira_veranda(v, yan):
            """Taşan verandanın bir yüzünün aşık sıraları kart modelinden (K5b; `cati.asik`, liste üretecinin sayısıyla tek kaynak
            `prefabrik_liste.asik_mesafeleri`: mahyadan 60 cm, saçağa 30 cm'den az kalan sıra konmaz; D-39): yüzün saçağından eğim boyunca."""
            kx0, ky0, kx1, ky1 = v["kutu"]
            cos_v = 1 / math.sqrt(1 + v["egim"] * v["egim"])
            xs = {round((k[0] + k[3]) / 2, 2) for k in VASIK.values()
                  if kx0 - 0.5 <= (k[0] + k[3]) / 2 <= kx1 + 0.5 and ky0 - 0.5 <= (k[1] + k[4]) / 2 <= ky1 + 0.5}
            xs = {x for x in xs if (x < v["M"]) == (yan == "L")}
            if not xs:
                raise Desteklenmiyor(f"{v['ad']}: kart modelinde {'sol' if yan == 'L' else 'sağ'} yüzün aşığı yok")
            return sorted(round(((x - kx0) if yan == "L" else (kx1 - x)) / cos_v, 2) for x in xs)

        AL, AR = sira_ana(True), sira_ana(False)
        # pafta: sıradaki parça boyları baştan; şablon son parçayı sıranın kalanıyla keser
        asik = {"ML": {"sira": [s for s, _ in sorted(AL)], "pafta": [p for _, p in sorted(AL)], "bas": "min"},
                "MR": {"sira": [s for s, _ in sorted(AR)], "pafta": [p for _, p in sorted(AR)], "bas": "max"}}
        for v in VR:
            for yan in ("L", "R"):
                sr = sira_veranda(v, yan)
                lo_, hi_ = hadve_ar[f"H{v['R']}{yan}"]
                asik[f"{v['R']}{yan}"] = {"sira": sr, "pafta": [[410] * math.ceil((hi_ - lo_) / 410)] * len(sr), "bas": "min" if (yan == "L") == v["on"] else "max"}

    # ---------- kaplama ----------
    TP = satirlar("Tek kat çatı paneli")
    SP = satirlar("Sandviç panel")
    # İE-15 K6: trapez sac (TK-04 r05; Lokman 4 Kasım 2026 20:47); "Trapez sac mahyası" satırı kaplama değil
    # OSB + nem bariyeri + trapez sac (İş Emri'nin opsiyonu, D-74): OSB aşıkların üstüne, nem bariyeri OSB'nin üstüne, sac onun üstüne
    OSB = [s for s in satirlar("OSB 11 mm (çatı)")]
    if bool(OSB) != ("osb" in kucuk(OZ.get("çatı kaplaması", "") or "")):
        raise Desteklenmiyor("çatıda OSB: İş Emri ile liste ayrışıyor")
    if OSB and not satirlar("Nem bariyeri"):
        raise Desteklenmiyor("listede OSB var, nem bariyeri yok")
    TR_ = [s for s in satirlar("Trapez sac") if s["kalem"] == "Trapez sac" or s["kalem"].startswith("Trapez sac ·")] if not TP and not SP else []
    KAPS = TP or SP or TR_
    kap_cm = 100
    if TP:
        kap_ad = "Tek kat panel"
        boy = {kucuk(s["kalem"].split(" · ")[1]): s["olcu"] for s in TP}
    elif SP:
        kap_ad = "Sandviç panel"
        boy = {"ana çatı": SP[0]["olcu"]}
    elif TR_:
        if len({s.get("kapatma_m") for s in TR_}) != 1 or TR_[0].get("kapatma_m") is None:
            raise Desteklenmiyor("listede trapez sacın kapatması yazılı değil (D-50, M-11)")
        kap_ad, kap_cm = "Trapez sac", round(TR_[0]["kapatma_m"] * 100, 2)
        boy = {(kucuk(s["kalem"].split(" · ")[1]) if " · " in s["kalem"] else "ana çatı"): s["olcu"] for s in TR_}
    else:
        raise Desteklenmiyor("listede çatı kaplaması (tek kat panel, sandviç panel ya da trapez sac) satırı yok")
    MAH = "Trapez sac mahyası" if TR_ else "Metal kiremit mahyası"       # trapez sacta mahya sacın kapattığı kadar kapatır (D-50, M-11)
    mahya_soz = (f"trapez sac mahyasıyla ({ls(MAH)}; sacın kapattığı kadar kapatır, bindirme yok)" if TR_ else "metal kiremit mahyasıyla")
    # Saçakta sac derenin içine girer (BK-109; Lokman, 3 Aralık 2026 06:24:13 UTC: "saçın saçakta bittiği noktada sac 3-5 cm derenin içine
    # girmeli"). Aralık kural dosyasından (`kurallar/rehber/sac_parcalari.json` › kaplama_sacak); çizimdeki ölçü `sahne.js › SACAK_TAS`.
    SACAK_SOZ = SS.sacak(bool(TR_), bool(dere_hat))        # BK-109: saçakta trapez sac derenin içine girer
    if GIR or CAP:                                # girintili gövdede, çapraz cumbada panel boyu çatı parçası başına (liste: "· ana çatı", "· cumba")
        boy = {kucuk(s["kalem"].split(" · ")[1]): s["olcu"] for s in KAPS if " · " in s["kalem"]}
    # kaplamanın kesiti kart modelinin kuralından (`cati_kaplamasi.profil`; D-40): türü kart modelinin kaplama parçalarından, liste satırıyla aynı
    KAP = (SAYIM.get("yerlesim") or {}).get("degerler", {}).get("cati_kaplamasi", {})
    # (kart modeli kaplamayı kurmadıysa, ör. girintili gövdede tek kat panel, tür listeden; ayrışırsa rehber kurulmaz)
    kap_tur = {p["bilgi"]["Kaplama"] for p in (SAYIM.get("yerlesim") or {}).get("parcalar", []) if "Kaplama" in p.get("bilgi", {})}
    beklenen_tur = "tek kat" if TP else "sandvi" if SP else "trapez"
    kap_tur = kap_tur or {beklenen_tur}
    if kap_tur != {beklenen_tur} or "profil" not in KAP:
        raise Desteklenmiyor(f"kart modelinin kaplaması {sorted(kap_tur) or 'yok'}, listede {kap_ad.lower()}" +
                             ("" if "profil" in KAP else "; kart modelinin kuralında kaplama profili yok"))
    KPR = KAP["profil"][next(iter(kap_tur))] if next(iter(kap_tur)) in KAP["profil"] else KAP["profil"][KAP["profil_esi"][next(iter(kap_tur))]]
    renk = kucuk(OZ.get("çatı kaplama rengi", "") or "")
    if GIR or CAP:                                # levhalar kitabın çok düzlemli diziliminin ilk şeridinden (liste ve kart modeli aynı)
        for Y in yuz.values():
            Y["serit"] = {"ad": " · ".join(f"{boy.get(p_, '')} ({p_})" for p_ in Y.pop("_parcalar")), "bas": _r(Y.pop("_bas")),
                          "son": _r(Y.pop("_son")), "yon": 0}
            Y["serit"]["yon"] = 1 if Y["serit"]["son"] > Y["serit"]["bas"] else -1
        mahya = GC["mahya"]
    else:
        for k, Y in yuz.items():
            lo_, hi_ = hadve_ar[Y["hadve"]]
            yer = "ana çatı" if k in ("ML", "MR") else next(f"{kucuk(v['ad'])} çatısı" for v in VR if k.startswith(v["R"]))
            bas_on = k in ("ML", "MR") or next(v["on"] for v in VR if k.startswith(v["R"]))
            # levhalar kalkan kenarından dizilir: ana çatıda ön kalkandan, verandada dış kalkanından
            if k in ("ML", "MR"):
                Y["serit"] = {"ad": f"{boy.get(yer, '')} ({yer})", "bas": lo_, "son": hi_, "yon": 1}
            else:
                Y["serit"] = {"ad": f"{boy.get(yer, '')} ({yer})", "bas": lo_ if bas_on else hi_, "son": hi_ if bas_on else lo_, "yon": 1 if bas_on else -1}
        mahya = [{"R": "AN", "topR": "AN", "r": 0, "O": [0, 0], "s0": W / 2, "z": [_r(-E1), _r(-E0)], "ad": "ana mahya"}]
        for v in VR:
            # mahya ana yüzün devamı olan yüzle biter (ötesi ana çatının yüzü); devam yoksa gövdeye kadar
            lo_, hi_ = hadve_ar[f"H{v['R']}{'R' if v['sag_devam'] and not v['sol_devam'] else 'L'}"]
            mahya.append({"R": v["R"], "topR": v["R"], "r": 0, "O": [0, 0], "s0": v["M"], "z": [_r(-hi_), _r(-lo_)], "ad": f"{kucuk(v['ad'])} mahyası"})
    # BK-109, trapez sacın dizilimi (Lokman, 3 Aralık 2026 05:03:45–05:32:35 UTC); her çatı yolunda aynı kod:
    #  - mahyada buluşan yüzler tek dizilimdir, hadveler mahyada karşılaşır; önden arkaya dizilen yüz ön uçtan başlar (`_mahyada_hizala`);
    #  - son levhadan çıkan parça ("en sona geldiğinde sac uzun kalırsa keser hadvenin nereye denk geldiği önemli değil çıkan parçanın
    #    hadvesini en sondaki Alın sacanın altına koyar ki düz çıksın alın sacı … çıkan parçayı en sonda diğer parçanın üstüne koyup alın
    #    sacını üzerine kapatıyor ve üstten alın saclarını vidalıyor"): dizilim alın sacı takılan bir kalkanda bitiyorsa o kenarda da kenar
    #    hadvesi vardır (`serit.uc_hadve`: hadvenin ekseni; baştaki kenar hadvesinin aynası). Kalkan kenarları yüzün `_alin` listesinde.
    # Sandviç panelde ve tek kat panelde dizilim bugünkü gibi kalır (söz trapez sac için).
    HIZALANAN, ONDEN = _mahyada_hizala(yuz, kap_cm, RF) if TR_ else ([], [])
    for Y in yuz.values():
        al, sr_ = Y.pop("_alin", []), Y["serit"]
        if al and Y.get("dere"):
            Y["alin"] = al          # vadili yüzde alın sacı takılan kalkan kenarları: şablon sacı alın sacının altında yükseltmez (`kaplama_vadi`)
        uc_ = next((x for x in al if abs(x - sr_["son"]) <= 0.5), None)
        if TR_ and uc_ is not None:
            sr_["uc_hadve"] = _r(uc_ - sr_["yon"] * KPR["kenar"], 3)
    DIZI_SOZ = SS.dizilim(bool(TR_), bool(mahya), ONDEN, any("uc_hadve" in Y.get("serit", {}) for Y in yuz.values()))   # adım yazısı
    # hadve aralığı kuraldan: tek kat panelde ve trapez sacta 20 cm (27/200), sandviç panelde 25 cm (5 hadvenin biri bindirme hadvesi; Lokman 1.11.2026 10:46).
    # Hadveler levhalarla birlikte dizilir: ilk levhanın başladığı kalkan kenarından `kenar` içeride ilk hadve, sonra tam aralıkla; son levha
    # kesilir, aralık değişmez (Lokman, 10.11.2026 17:01: "Trapez sacında Hadveleri ölçülü değil"). Aynı listeyi paylaşan yüzler aynı
    # başlangıçtan dizilir; mahyanın iki yanındaki hadveler üst üste gelir.
    # Tek kat panelde ve sandviç panelde (M-06) hadveler bugünkü gibi iki uç arasında eşit aralıkla.
    hadve, HA = {}, KPR["hadve_araligi"]
    for k, (lo_, hi_) in hadve_ar.items():
        if not TR_:
            n = max(1, round((hi_ - lo_ - 2 * KPR["kenar"]) / HA))
            hadve[k] = [_r(lo_ + KPR["kenar"] + i * (hi_ - lo_ - 2 * KPR["kenar"]) / n, 3) for i in range(n + 1)]
            continue
        Yk = next((Y for Y in yuz.values() if Y["hadve"] == k), None)
        bas, yon = (Yk["serit"].get("faz", Yk["serit"]["bas"]), Yk["serit"]["yon"]) if Yk else (lo_, 1)
        ilk, son_ = bas + yon * KPR["kenar"], (hi_ if yon > 0 else lo_)
        yer = [ilk + yon * HA * i for i in range(int(abs(son_ - ilk) // HA) + 1)]
        hadve[k] = sorted(_r(v, 3) for v in yer if lo_ + KPR["taban"] / 2 - 0.01 <= v <= hi_ - KPR["taban"] / 2 + 0.01)
        # çıkan parçanın hadvesi; tabanı ona değen dizilim hadvesi çizilmez (parça onun üstüne oturur). Çıkan parça yüzün kendisinindir: aynı
        # listeyi paylaşan yüzlerin biri kalkanda bitiyor, öteki bitmiyorsa (90 m²: ana çatının sağ yüzü kalkanda biter, sol yüzü veranda
        # çatısıyla sürer) ve listeleri o yüzün boyunda ayrışıyorsa yüz kendi listesini alır (`<liste>_<yüz>`); yoksa liste ortak kalır
        duz = hadve[k]
        ucla = lambda uh: duz if uh is None else sorted([v for v in duz if abs(v - uh) >= KPR["taban"]] + [uh])
        hadve[k] = ucla(Yk["serit"].get("uc_hadve") if Yk else None)
        for ad_, Y in yuz.items():
            if Y["hadve"] != k or Y is Yk:
                continue
            a_, b_ = sorted((Y["serit"]["bas"], Y["serit"]["son"]))
            kendi, boyda = ucla(Y["serit"].get("uc_hadve")), lambda L: [v for v in L if a_ - 0.01 <= v <= b_ + 0.01]
            if boyda(kendi) == boyda(hadve[k]):
                continue
            es = next((kk for kk, L in hadve.items() if kk.startswith(k + "_") and L == kendi), None)
            if es is None:
                es = f"{k}_{ad_}"
                hadve[es] = kendi
            Y["hadve"] = es
    # mahyanın kanadı (her yanda, cm) kart modelinin gösterim kesitinden: trapez sac mahyası 35 (CK-07; Lokman, 10.11.2026: "Trapez mahya
    # L:100 ve 35x35"; D-74), metal kiremit mahyası 26 (`kenar_gosterim.kesit_cm`)
    KG = (((SAYIM.get("kenar") or {}).get("degerler") or {}).get("kenar_gosterim") or {}).get("kesit_cm") or {}
    mahya_kanat = (KG.get("trapez_mahya" if TR_ else "mahya") or {}).get("kanat")
    if mahya_kanat is None:
        raise Desteklenmiyor("kart modelinin gösterim kesitinde mahyanın kanadı yok (`kenar_gosterim.kesit_cm`)")
    kaplama = {
        "profil": {"hadve": KPR["hadve"], "tepe": KPR["tepe"], "taban": KPR["taban"], "kenar": KPR["kenar"], "kapatir": kap_cm,
                   **({"yalitim": KPR["yalitim"]} if KPR["yalitim"] else {})},
        "hadve": hadve, "mahya": mahya, "mahya_kanat": mahya_kanat, "mahya_hadveli": bool(TR_),
        "metin": {"ad": f"{kap_ad} {{ad}}", "kesim": f"{kap_ad} · kesim parçası", "say_onek": kap_ad,
                  **({"cikan": f"{kap_ad} · son levhadan çıkan parça",
                      "cikan_montaj": SS.CIKAN_MONTAJ} if any("uc_hadve" in Y.get("serit", {}) for Y in yuz.values()) else {}),
                  "profil": (f"100 cm kapatır, {KPR['hadve_sayisi']} hadveli (Lokman, 1.11.2026); hadve {fmtc(KPR['hadve'] * 10)} mm (üretici tablosu); "
                             f"yalıtım {fmtc(KPR['yalitim'] * 10)} mm (satıcının stok standardı, varsayım); hadveler {fmtc(KPR['hadve_araligi'])} cm arayla, "
                             f"biri yandaki panele binen bindirme hadvesi, çatının 1 metresinde {fmtc(100 / KPR['hadve_araligi'])} hadve (üreticilerin ölçüsü); "
                             "hadvenin tepe ve taban genişliği tek kat paneldeki gibi (varsayım); hadvelerin içi poliüretan dolu, panelin altı düz; "
                             "sandviç panel tek kat panelden "
                             f"{fmtc(KPR['yalitim'] + KPR['hadve'] - KAP['profil'][KAP['varsayilan']]['yalitim'] - KAP['profil'][KAP['varsayilan']]['hadve'])} cm "
                             "kalın, alın sacının alnı o kadar geniş (D-40)" if KPR["yalitim"] else
                             f"{fmt(kap_cm)} cm kapatır" + (" (D-50, M-11)" if TR_ else "") +
                             "; kesit kartta yazılı değil, çizimde 62 m²’deki 27/200 trapez profili gösterildi (varsayım)"),
                  "dizilim": f"kalkan kenarından başlayarak, her levha {fmt(kap_cm)} cm kapatır; boy eğim boyunca (liste kuralı)",
                  "renk": renk or "—",
                  "liste": "; ".join(f"{s['kalem']} {s['olcu']} · {s['adet']} adet" for s in KAPS),
                  "mahya_ad": MAH, "mahya_liste": f"{ls(MAH)}; {ls('Mahya bandı')}",
                  **({"mahya_bicim": SS.mahya_bicimi(fmtc(mahya_kanat), fmt(kap_cm))} if TR_ else {})},
    }

    # ---------- izolasyon ----------
    if GIR or CAP:
        izo = GC["izo"]
    else:
        izo = {"ana": {"yon": "x", "bas": 10, "L": _r(W - 20), "ad": "Çatı izolasyonu · 10 cm rulo cam yünü",
                       "serme": f"çatı kapanmadan önce, aşıkların arasından; rulo sol duvardan sağ duvara açılır, {'asma ' if ASMA else 'ters '}tavanın üstüne serilir"}}

    # ---------- dere ve iniş ----------
    for h in dere_hat:
        h["a0"], h["a1"], h["pafta"] = _r(h["a0"]), _r(h["a1"]), _r(h["a1"] - h["a0"])
    for _Y in (yuz.values() if D212 else ()):     # BK-117 (D-212): vadinin saçağa vardığı uçta dere 10 cm uzar (ters mahyanın suyu dereye dökülsün)
        for _p in (_Y.get("dere") or []):
            for h in dere_hat:
                _i = 0 if h["yon"] == "x" else 1
                if abs(_p[1 - _i] - h["kenar"]) > 2:
                    continue
                for _u, _v, _sg in (("a0", "a1", -1), ("a1", "a0", 1)):
                    if abs(_p[_i] - h[_u]) > 2:
                        continue
                    # uç iç köşede dik bir dereyle buluşuyorsa uzamaz: orada iki dere 45° birleşir (BK-114, D-208), su köşeye dökülür
                    if any(k is not h and k["yon"] != h["yon"] and abs(h[_u] - k["kenar"]) < 0.5
                           and min(abs(k["a0"] - h["kenar"]), abs(k["a1"] - h["kenar"])) < 0.5 for k in dere_hat):
                        break
                    h[_u] = _r(h[_u] + _sg * 10)
                    h.setdefault("vadi_uzama", {})[_u] = _sg * 10          # kalkanın köşe çözümü (`sahne.js › hizaliDere`) uzamamış ucu kıyaslar
                    break
    if GIR or CAP:                                # kart modelinin inişleri, saçağın altındaki duvarın ucunda (`girinti.py`, `capraz.py`)
        inisler = GC["inisler"]
        _gs = next((q for q in sundurma if q.get("gomme")), None)
        if any(RH.get(k_) for k_ in ("panel_ustu_inis", "panel_deresi", "panel_damlaligi", "panel_kaplamasi", "panel_yan_damlaligi", "panel_iskeleti", "kiris_omegasi")):
            if not _gs:
                raise Desteklenmiyor("`rehber.panel_…` anahtarları yalnız gömme verandası panelli evde yazılır")
        if RH.get("panel_damlaligi") in ("sacaga_kadar", "kisa_kol_duvarda"):
            for q in sundurma:
                if q.get("gomme"):
                    q["damla_bicim"] = "sacaga_kadar"
                    if RH["panel_damlaligi"] == "kisa_kol_duvarda":      # BK-116 (Lokman, 6 Aralık 2026 06:38:38 UTC: "damlalığın kısa kenarı duvara
                        q["damla_duvar"] = 4.0                           # gelsin uzun kenarı saca gelsin"): duvardaki kol 40 mm, sacdaki kol 125 mm
        if RH.get("panel_yan_damlaligi") == "duvar_yani":
            if RH.get("panel_damlaligi") not in ("sacaga_kadar", "kisa_kol_duvarda"):
                raise Desteklenmiyor("`rehber.panel_yan_damlaligi` yalnız `rehber.panel_damlaligi: \"sacaga_kadar\"` ile yazılır")
            for q in sundurma:
                if q.get("gomme"):
                    q["yan_damla"] = True                             # yan duvar evin ön (arka) yüzünde biter; panel saçak kadar taşar
                    q["duvar_ucu"] = q.pop("duvar_ucu_") if "duvar_ucu_" in q else 0.0 if q["out"] < 0 else _r(DY)
        if RH.get("kiris_omegasi") == "sacak":             # BK-113: verandanın ön ve yan kirişinin üstüne 100'lük saçak omegası, omega adımında
            (sundurma[1] if VPK else _gs)["kiris_omega"] = True     # köşe panelinde (BK-116) kirişler bir kez çizilir: yan kirişi taşıyan parçada
        if RH.get("panel_iskeleti") == "makas_adimi":      # BK-113: panelin çelik iskeleti makaslarla birlikte gelir ve takılır
            for q in sundurma:
                if q.get("gomme"):
                    q["iskelet"] = True
        if RH.get("panel_cerceveleri"):                    # BK-116 PROTOTİP (Lokman, 6 Aralık 2026 08:07:21 UTC: "doğrusu bu sen buna göre
            _pc = RH["panel_cerceveleri"]                  # uydur"): köşe panelinin iskeleti orijinal üretim çerçevesinin çubuklarıyla çizilir.
            if not VPK or RH.get("panel_iskeleti") != "makas_adimi":      # Çerçevenin dış kenarı kirişin dış kenarında, dış köşe ön köşede.
                raise Desteklenmiyor("`rehber.panel_cerceveleri` yalnız köşe panelinde, `rehber.panel_iskeleti: \"makas_adimi\"` ile yazılır")
            for _q, _k, _O, _u, _v in ((sundurma[0], "on", lambda q: [sundurma[1]["x0"], q["yo"]], [1, 0], [0, 1]),
                                       (sundurma[2], "sag", lambda q: [q["kutu"][2], q["kutu"][1]], [0, 1], [-1, 0])):
                _c = json.loads((KOK / "araclar" / "paket" / "girdi" / _pc[_k]).read_text(encoding="utf-8"))
                _D = abs(_q["yw"] - _q["yo"]) if _k == "on" else _q["kutu"][2] - _q["kutu"][0]
                _f = 1 / math.sqrt(1 + _q["egim"] ** 2)
                _kay = _pc.get("disari_cm", 0.0)                 # iki çerçeve birlikte öne kayar: ön çerçevenin üst kenarı duvarın dış yüzünde
                _o = _O(_q); _o = [_o[0], _o[1] - _kay]
                _z0 = _q["ust"] - _q["egim"] * _D - (_q["egim"] * _kay if _k == "on" else 0)
                if _k == "on":      # ön çerçevenin dış köşedeki alt ucu (çapraz çubuğun kesim başı): sağ çerçevenin başlangıcı tam buraya gelir
                    _tx, _ty = max(((c["kesim_basi"] if c["kesim_basi"][0] > c["kesim_sonu"][0] else c["kesim_sonu"]) for c in _c["cubuklar"]),
                                   key=lambda p_: (p_[0], -p_[1]))
                    _tip = ([_o[0] + _tx / 10, _o[1] + _ty / 10 * _f], _z0 + _ty / 10 * _f * _q["egim"])
                else:               # Lokman, 6 Aralık 2026 08:22:11 UTC: "alt uçları birbirlerine tam değerler"
                    _o, _z0 = _tip
                _q["cerceve"] = {"ad": _c["ad"], "O": _o, "u": _u, "v": _v, "z0": _r(_z0), "egim": _q["egim"],
                                 "en": _r(_c["kutu"]["en"] / 10), "boy": _r(_c["kutu"]["boy"] / 10),
                                 "cubuklar": [{"no": c["no"], "L": _r(c["boy"] / 10, 1), "k": [[_r(x / 10), _r(y / 10)] for x, y in c["koseler"]]}
                                              for c in _c["cubuklar"]]}
            sundurma[1]["cerceve_yok"] = True                # kısa devam parçası ön çerçevenin içinde
        if RH.get("panel_kaplamasi") == "sandvic":
            if not SP:
                raise Desteklenmiyor("`rehber.panel_kaplamasi: \"sandvic\"` yalnız ana çatısı sandviç panel olan evde yazılır")
            _gs["kaplama"] = "sandvic"
        if RH.get("panel_ustu_inis") == "ic_kose" and VPK:      # BK-116: köşe panelinde her iç köşede bir iniş kalır (53 m² evin kuralı, kol başına)
            _hat = {h["ad"]: h for h in dere_hat}
            _yer = lambda i: ((i.get("boru", i["s"]), i["yuz"]) if _hat[i["hat"]]["yon"] == "x" else (i["yuz"], i.get("agiz", i["s"])))   # noqa: E731
            _ust = [i for i in inisler if any(q["kutu"][0] - 1 <= _yer(i)[0] <= q["kutu"][2] + 1 and q["kutu"][1] - 1 <= _yer(i)[1] <= q["kutu"][3] + 1
                                              for q in sundurma)]
            _kalan = []
            for _kose in [q["ic_kose"] for q in sundurma if q.get("ic_kose")]:
                _uz = lambda i: (_hat[i["hat"]]["yon"] != "x", math.dist(_yer(i), _kose))   # noqa: E731
                _kal = min(_ust, key=_uz, default=None)
                if _kal is None or _uz(_kal)[1] > 60:
                    raise Desteklenmiyor("`rehber.panel_ustu_inis`: iç köşede iniş yok")
                _kalan.append(_kal)
            inisler = [i for i in inisler if any(i is q for q in _kalan) or not any(i is q for q in _ust)]
        elif RH.get("panel_ustu_inis") == "ic_kose":
            _hat = {h["ad"]: h for h in dere_hat}
            _lo, _hi = sorted((_gs["yw"], _gs["yo"]))

            def _ustunde(i):                      # `sahne.js` › iniş çizimindeki `SU` sınamasıyla aynı
                h = _hat[i["hat"]]
                sw = i.get("boru", i.get("sw", i["s"]))
                if h["yon"] == "x":
                    return abs(i["yuz"] - _gs["yw"]) < 1 and _gs["x0"] - 20 <= sw <= _gs["x1"] + 20
                return _gs["x0"] - 1 <= i["yuz"] <= _gs["x1"] + 1 and _lo <= i.get("agiz", sw) <= _hi
            _ust = [i for i in inisler if _ustunde(i)]
            _kose = (_gs["x0"] if _gs["duvar_yani"][0] else _gs["x1"], _gs["yw"])
            _yer = lambda i: (i["s"], i["yuz"]) if _hat[i["hat"]]["yon"] == "x" else (i["yuz"], i["s"])   # noqa: E731
            _uz = lambda i: (_hat[i["hat"]]["yon"] != "x", math.dist(_yer(i), _kose))                   # noqa: E731
            if not _ust:
                raise Desteklenmiyor("`rehber.panel_ustu_inis`: panelin üstüne inen iniş yok")
            _kal = min(_ust, key=_uz)
            if _uz(_kal)[1] > 60:
                raise Desteklenmiyor("`rehber.panel_ustu_inis`: iç köşede iniş yok")
            inisler = [i for i in inisler if i is _kal or not any(i is q for q in _ust)]
        if RH.get("panel_deresi") == "standart" and VPK:        # BK-116: iki kolun saçağında dere; iniş kolun uzak ucundaki kolonda
            _k1, _kd, _k2 = sundurma
            _kl = [k_["rect"] for v_ in verandalar for k_ in v_["kolon"]]
            _r1 = min((r_ for r_ in _kl if r_[1] < _k1["kutu"][1] + 0.6), key=lambda r_: r_[0])      # ön sol köşe kolonu
            _r2 = max((r_ for r_ in _kl if r_[2] > _k2["kutu"][2] - 0.6), key=lambda r_: r_[1])      # sağ kenarın arka kolonu
            _ko = 2.6 if RH.get("panel_kenar_saci") else 0.3      # dere, sundurma sıfır saçağın alnının (panelin alnından 0,9 cm dışarıda) dışında
            _alt = _r(_k1["alt_uc"] - 0.5 - 11.4)
            dere_hat.append({"ad": f"{_k1['ad']} ön paneli", "yon": "x", "a0": _kd["kutu"][0], "a1": _r(_k2["kutu"][2] + _ko), "pafta": _r(_k1["kutu"][2] - _kd["kutu"][0]),
                             "kenar": _r(_k1["kutu"][1] - _ko), "out": -1, "alt": _alt, "adim": "sundurma", "gonye": ["a1"]})
            dere_hat.append({"ad": f"{_k1['ad']} sağ paneli", "yon": "y", "a0": _r(_k1["kutu"][1] - _ko), "a1": _k2["kutu"][3], "pafta": _r(_k2["kutu"][3] - _k2["kutu"][1]),
                             "kenar": _r(_k2["kutu"][2] + _ko), "out": 1, "alt": _alt, "adim": "sundurma", "gonye": ["a0"]})
            inisler.append({"hat": f"{_k1['ad']} ön paneli", "s": _r((_r1[0] + _r1[2]) / 2), "yuz": _r(_r1[1]), "duvar": "veranda kolonu", "sw": _r((_r1[0] + _r1[2]) / 2)})
            inisler.append({"hat": f"{_k1['ad']} sağ paneli", "s": _r((_r2[1] + _r2[3]) / 2), "yuz": _r(_r2[2]), "duvar": "veranda kolonu", "sw": _r((_r2[1] + _r2[3]) / 2)})
            # Lokman, 6 Aralık 2026 10:30:04 UTC: "verandanın tam köşeye de 1 tane iniş indir": dış köşe kolonunda üçüncü iniş (ön derenin ucunda)
            _r3 = max((r_ for r_ in _kl if r_[1] < _k1["kutu"][1] + 0.6), key=lambda r_: r_[0])      # ön sağ (dış) köşe kolonu
            inisler.append({"hat": f"{_k1['ad']} ön paneli", "s": _r((_r3[0] + _r3[2]) / 2), "yuz": _r(_r3[1]), "duvar": "veranda kolonu", "sw": _r((_r3[0] + _r3[2]) / 2)})
        if VPK:
            # Köşe panelinin çaprazında düz mahya (Lokman, 6 Aralık 2026 09:04:25 UTC: "mahyayı 63 m² den al açılı çatılarda hep aynı kapama
            # mahyayı kullanıyoruz"): kesit kırma mahyasının kural kaydından (`kose_kirmasi_birlesimi.kirma_mahyasi_kulak`, BK-109).
            from motor import yerlesim as _YRm
            _km = _YRm.degerler(json.loads((KOK / "kurallar" / "yerlesim" / "prefabrik.json").read_text(encoding="utf-8")),
                                json.loads((KOK / _YRm.LISTE_DOSYASI).read_text(encoding="utf-8")))["kose_kirmasi_birlesimi"]["kirma_mahyasi_kulak"]
            _m1, _, _m2 = sundurma
            (_px, _py), (_qx, _qy) = _m1["kes"]["hat"]
            _ts = _r(_m1["sac_L"] / (1 + _m1["egim"] ** 2) ** 0.5 - abs(_m1["yw"] - _m1["yo"]))     # sacın saçaktan taşması (yatay)
            _dk = 13.0                                              # üst uç: duvar damlalığının 125 mm'lik kolunun bittiği yer
            _m1["mahya"] = {"ad": "Düz mahya (kırma hattı)", "kanat": _km["kanat_cm"], "kulak": [_km["asagi_cm"], _km["disa_cm"]], "ezme": _km["ezme_cm"],
                            "p": [_px, _py], "q": [_qx, _qy], "hp": _m1["ust"], "hq": _m1["alt_uc"], "d": [[0, 1], [-1, 0]], "egim": [_m1["egim"], _m2["egim"]],
                            "ust": [[[_px - 50, _py - _dk], [_qx, _py - _dk]], [[_px + _dk, _py + 50], [_px + _dk, _qy]]],
                            "alt": [[[_px, _qy - _ts], [_qx + 50, _qy - _ts]], [[_qx + _ts, _qy - 50], [_qx + _ts, _py]]],   # sacın saçak ucu
                            "kesit": (f"iki kanat, her biri {fmtc(_km['kanat_cm'] * 10)} mm; kanadın ucunda kulak: {fmtc(_km['asagi_cm'] * 10)} mm aşağı, "
                                      f"{fmtc(_km['disa_cm'] * 10)} mm dışarı, ucunda {fmtc(_km['ezme_cm'] * 10)} mm ezme (63 m² evdeki kırma mahyası)"),
                            "liste": ls("Düz mahya (kırma hattı)")}
        elif RH.get("panel_deresi") == "standart":
            _kl = [k_ for v_ in verandalar for k_ in v_["kolon"]]
            if len(_kl) != 1:
                raise Desteklenmiyor(f"`rehber.panel_deresi`: inişi tek veranda kolonuna kurulur; bu evde {len(_kl)} kolon var")
            _r4 = _kl[0]["rect"]
            _o = _gs["out"]
            _had = f"{_gs['ad']} paneli"
            dere_hat.append({"ad": _had, "yon": "x", "a0": _r(_gs["x0"]), "a1": _r(_gs["x1"]), "pafta": _r(_gs["x1"] - _gs["x0"]),
                             "kenar": _r(_gs["yo"] + _o * 0.3), "out": _o, "alt": _r(_gs["alt_uc"] - 0.5 - 11.4), "adim": "sundurma"})
            inisler.append({"hat": _had, "s": _r((_r4[0] + _r4[2]) / 2), "yuz": _r(_r4[1] if _o < 0 else _r4[3]), "duvar": "veranda kolonu",
                            "sw": _r((_r4[0] + _r4[2]) / 2)})
    else:
        inisler = []
        for n, k in sorted(IFC.items()):
            if not n.startswith("INIS"):
                continue
            xc, yc = (k[0] + k[3]) / 2, (k[1] + k[4]) / 2
            sol = xc < W / 2
            inisler.append({"hat": "sol" if sol else "sağ", "s": _r(yc), "yuz": 0 if sol else W, "duvar": "sol duvar" if sol else "sağ duvar", "dis": 1})
            # Köşeye yakın iniş köşe direğinin hizasında iner (BK-109; Lokman, 2 Aralık 2026 17:29:22 UTC: "köşeye yakın dereleri her zaman
            # köşe direği hizasında indir bu kuraldır bir daha bozulmasın"): boru evin köşesinde, ağzı borunun hizasında (`girinti.py` ile aynı)
            yar = min(k[3] - k[0], k[4] - k[1]) / 2
            kose_ = yar if yc <= SS.kose_yakin() else DY - yar if yc >= DY - SS.kose_yakin() else None
            if kose_ is not None:
                inisler[-1].update({"s": _r(kose_), "boru": _r(kose_), "agiz": _r(kose_), "direk": True,
                                    "duvar": f"evin köşesi ({'sol' if sol else 'sağ'} duvarın ucu)"})
        for v in VR:
            for sol in (True, False):
                kol = min(v["kolon"], key=lambda r: r[0] if sol else -r[2])
                yc = (kol[1] + kol[3]) / 2
                hat_ad = f"{kucuk(v['ad'])} {'sol' if sol else 'sağ'}"
                h = next(x for x in dere_hat if x["ad"] == hat_ad)
                inisler.append({"hat": hat_ad, "s": h["a0"] if v["on"] else h["a1"], "yuz": _r(kol[0] if sol else kol[2]), "duvar": "veranda kolonu", "sw": _r(yc)})
    if RH.get("ek_inis"):                         # BK-164 (D-274): listedeki 5. ve 6. iniş; dört inişin yeri ve sırası aynı kalır
        if not MAHAL_SACAK:
            raise Desteklenmiyor("`rehber.ek_inis` yalnız `rehber.mahal_sacagi: \"standart\"` yazan köşe kırmalı evde yazılır")
        inisler = EKI.ekle(inisler, dere_hat, GC["mahal_hatlari"], hs, panels, posts, Desteklenmiyor, _r)
    # İç köşe gönyesi (Lokman, 5 Aralık 2026 21:30:54 UTC, 53 m² rehberde cumbanın iç köşesine: "dereleri 63 m² de dış da birleştirdiğin gibi
    # içtede birleştirmen gerekiyor 45 lik açı ile"): dik iki dere iç köşede uç uca buluşuyorsa iki uç 45° kesilir, kapak takılmaz.
    for h in dere_hat:
        for u, v in (("a0", "a1"), ("a1", "a0")):
            for k in dere_hat:
                if k is h or k["yon"] == h["yon"] or "alt" in h or "alt" in k or u in h.get("gonye", []):
                    continue
                for ku, kv in (("a0", "a1"), ("a1", "a0")):
                    if abs(h[u] - k["kenar"]) < 0.5 and abs(k[ku] - h["kenar"]) < 0.5 and (k[kv] - h["kenar"]) * h["out"] > 0 \
                            and (h[v] - k["kenar"]) * k["out"] > 0:
                        h["gonye_ic"] = sorted(set(h.get("gonye_ic", [])) | {u})
    for h in dere_hat:
        h.pop("veranda", None)

    # ---------- iç kapılar ----------
    doors = []
    for pr, (d, pp) in zip(HZ["panolar"], PL):
        ac = pp.acilim
        if ac is None or ac.tur != "ic_kapi":
            continue
        A = HZ["acikliklar"][pr["acikliklar"][0]["aciklik"]]
        u = G.mentese_ucu(ac)
        n = {"+x": [1, 0], "-x": [-1, 0], "+y": [0, 1], "-y": [0, -1]}[ac.icine_normal]
        a_h, a_o = (A["a0"], A["a1"]) if u == 0 else (A["a1"], A["a0"])
        hinge = [d.c, a_h] if d.yon == "y" else [a_h, d.c]
        kapali = [0, 1 if a_o > a_h else -1] if d.yon == "y" else [1 if a_o > a_h else -1, 0]
        mid = [hinge[0] + kapali[0] * 41 + n[0] * 30, hinge[1] + kapali[1] * 41 + n[1] * 30]
        oda = oda_bul(mid) or SIRA[-1]
        doors.append({"room": KIM[oda], "hinge": [_r(t) for t in hinge], "closed": kapali, "open": n})

    # ---------- pencere ve kapı ----------
    pencere = {}
    for A in HZ["acikliklar"]:
        if A["tur"] != "pencere" or A["olcu"].replace("x", "/") in pencere:
            continue
        en, by = (int(float(t)) for t in A["olcu"].split("x"))
        key = f"{en}/{by}"
        kod_ = KK.get(A["kod"])
        vas = en <= 60 and by <= 60
        karkas = bool(satirlar(f"Pencere kör kasası ({en}×{by})"))   # D-122: önce "Özel pencere karkası"
        pencere[key] = {"kod": kod_, "ad": None if kod_ else f"PVC {'vasistas' if vas else 'pencere'} {key}",
                        "liste": ls("PVC vasistas" if vas else "PVC pencere", key, ad=f"PVC {'vasistas' if vas else 'pencere'}"),
                        "tip": "vasistas" if vas else "acilir", "karkas": karkas}
    pr_renk = kucuk(OZ.get("pencere rengi", "") or "")
    pvc_beyaz = not pr_renk or "beyaz" in pr_renk or "alıcı" in pr_renk
    # dış kapı alıcıya aitse liste satırı 0 adetle yazılır: rehber kapıyı "alıcıya ait" gösterir
    dk = [] if "alıcı" in kucuk(OZ.get("dış kapı", "")) else [s for s in satirlar("Prefabrik çelik kapı") if s.get("adet")]
    dk_m = re.search(r"\((SAĞ|SOL)\)", dk[0]["kalem"]) if dk else None
    dk_yon = dk_m.group(1).lower() if dk_m else "yönü planda"

    # ---------- yazılar ----------
    SAYI = {"n_ic": adet("Amerikan kapı"), "n_pen": adet("PVC pencere"), "n_vas": adet("PVC vasistas")}
    yatak = sum(1 for ad, _, _, _ in ODA if ad.startswith("YATAK ODASI"))
    m2 = round(sum(o["net_m2"] for o in odalar), 2)
    kaplama_txt = f"{kucuk(kap_ad)}{' (' + renk + ')' if renk else ''}"
    ver_ozet = ", ".join([f"{'önde' if v['on'] else 'arkada'} {fmtc(v['rect'][2] - v['rect'][0])} × {fmtc(v['rect'][3] - v['rect'][1])} cm" for v in VR] +
                         ([f"gövdenin içinde {fmtc(GVK['vk'][2] - GVK['vk'][0])} × {fmtc(GVK['vk'][3] - GVK['vk'][1])} cm ({'çatısı veranda paneli' if GVK['panel'] else 'ana çatının altında'})"]
                          if GVK and not GVK["nis"] and GVK["ad"] == "veranda" else []) +
                         [f"{'önde' if q['out'] < 0 else 'arkada'} {fmtc(q['x1'] - q['x0'])} × {fmtc(abs(q['yw'] - q['yo']))} cm (sundurma panelli)" for q in sundurma if not q.get("gomme")])
    nis_ozet = (f"; gövdenin içinde {fmtc(GVK['vk'][2] - GVK['vk'][0])} × {fmtc(GVK['vk'][3] - GVK['vk'][1])} cm giriş nişi (ana çatının altında)"
                if GVK and GVK["nis"] else
                f"; gövdenin {'köşesinde' if GVK['iki_yan'] else 'içinde'} {fmtc(GVK['vk'][2] - GVK['vk'][0])} × {fmtc(GVK['vk'][3] - GVK['vk'][1])} cm "
                f"{GVK['ad']} ({'iki yanı açık, ' if GVK['iki_yan'] else ''}çatının altında)" if GVK and GVK["ad"] != "veranda" else "")
    oda_listesi = ", ".join(kucuk(t) for _, _, t, _ in ODA)
    h_oda = defaultdict(lambda: defaultdict(int))
    for p in panels:
        h_oda[p["room"]]["pdis" if p["duvar"] == "dis" else "pic"] += 1
        for op in p.get("ops") or ([p["op"]] if p["op"] else []):
            if op["kind"] == "win":
                h_oda[p["room"]]["pen"] += 1
            if op["kind"] in ("door", "door_ext"):
                h_oda[p["room"]]["kap"] += 1
    for h in hs:
        h_oda[h["room"]]["h"] += 1
        if h["stub"]:
            h_oda[h["room"]]["t"] += 1
    for p in posts:
        h_oda[p["room"]]["kose"] += 1

    def oda_metni(kim, ilk, son):
        c = h_oda[kim]
        t = []
        if c["pdis"]:
            t.append(f"{c['pdis']} dış pano (100'lük{', ' + str(c['pen']) + ' pencereli' if c['pen'] else ''})")
        if c["pic"]:
            t.append(f"{c['pic']} iç pano ({IC_KAL})")
        s = (f"Dizilim bu odanın {'ön' if SAYIM['yerlesim']['baslangic'].get('y') == 'min' else 'arka'} sol köşesinden başlar. " if ilk else "") + \
            ("Bu odayla " + ", ".join(t) + " kurulur" if t else "Bu odanın duvarları önceki odalarla kuruldu")
        if c["kap"]:
            s += f"; {c['kap']} pano kapılı"
        if c["h"]:
            s += f". Aralarına {c['h']} H girer" + (f" ({c['t']} tanesi T birleşiminde 3’lü H)" if c["t"] else "")
        if c["kose"]:
            s += f", köşelerde {c['kose']} köşe direği"
        s += ". Panolar sırayla alt çerçeveye oturtulur ve H’lara geçirilir; önceki odalarla ortak duvarlar o odalarla kuruldu."
        if son:
            s += " Dizilim bu odada kapanır."
        return s

    rooms = []
    for i, (ad, kim, tad, st) in enumerate(ODA):
        adlar = [ad] + [b for b, h in BIRLES.items() if h == ad]
        r = {"id": kim, "ad": tad, "m2": round(sum(POLY[a]["net_m2"] for a in adlar), 2),
             "rects": [[_r(t) for t in q] for a in adlar for q in dikdortgenler(POLY[a]["poligon"])], "step": st,
             "metin": oda_metni(kim, i == 0, i == N_ODA - 1)}
        if st is None:                          # adımsız oda (BK-97, D-181): adı, alanı ve tavanı kalır; adımı ve dizilim yazısı yok
            del r["step"], r["metin"]
        if KUBBE_EK and st == kubbe_adim:                                       # karkaslı kubbe (BK-89, D-164): uyarı adımın başında (D-70 madde 13)
            n_pano, n_direk, n_h = (sum(len(v) for k, v in KUBBE_EK.items() if k.startswith(on)) for on in ("pano", "direk", "h"))
            pano_cm, kesim, ust = (fmtc(KUBBE_OLCU[k]) for k in ("pano", "kesim", "ust"))
            r["metin"] = (f"DİKKAT: Kubbenin üstündeki {pano_cm} cm'lik panonun iki alt köşesini sahada açılı kesin. Pano {kesim} cm aşağı oturur; "
                          f"üstü {ust} cm'de kalır. Açılı köşe direklerini ve açılı panoları kesmeyin. " + r["metin"] +
                          f" Kubbeyi bu odanın diziliminde, sırası gelince kurun. Kubbenin parçaları: {n_pano} karkaslı pano, {n_direk} özel açılı "
                          f"köşe direği, üstteki {pano_cm} cm'lik pano ve {n_h} kubbe üstü H.")
        r["kamera"] = round(min(12.5, max(8, 5 + 1.6 * math.sqrt(r["m2"]))), 1)
        if any(w in ad for w in ("BANYO", "WC")):
            r["yesil"] = True
        rooms.append(r)

    n_ana = len(konum)
    aralik = sorted({round(b - a, 1) for a, b in zip(alt_bas, alt_bas[1:])})
    vmetin = []
    for v in VR:
        vmetin.append(f"{kucuk(v['ad'])} ({fmtc(v['rect'][2] - v['rect'][0])} × {fmtc(v['rect'][3] - v['rect'][1])} cm): "
                      f"{len(v['kolon'])} kolon, dış kiriş ve iki yan kiriş")
    yavru = ", ".join(f"{kucuk(v['ad'])} {adet('Yavru makas · ' + kucuk(v['ad']) + ' çatısı')}" for v in VR)
    alcipan = {"yesil": ls("Tavan yeşil alçıpan"), "beyaz": ls("Tavan beyaz alçıpan")}
    metin = {
        "ic_kal": IC_KAL,
        **({"osb_liste": ls("OSB 11 mm (çatı)"), "nem_liste": ls("Nem bariyeri")} if OSB_VAR else {}),
        "alt_liste": {"dis": ls("100'lük alt çerçeve"), "ic": ls(f"{IC_KAL} alt çerçeve")},
        "dis_kapi": f"çelik kapı 90 × 200 ({dk_yon})" if dk else "dış kapı",
        "ic_kapi_boslugu": "Kapı boşluğu 82 × 200 (kasalı)",
        "dvr_kaynak": "—",
        "ozel_h_liste": "—",
        "dubel_ad": "Çelik dübel", "dubel_liste": f"{ls('Çelik dübel')} (dübelli H adedi kadar)" + (f" + {ls('Şase pul', ad='şase pul')}" if satirlar("Şase pul") else ""),   # D-122: şase pul listede yok
        "ceku_liste": ls(f"Çektirme U'su {IC_MM} (iç duvar)") if satirlar(f"Çektirme U'su {IC_MM} (iç duvar)") else ls(f"Çektirme U'su {IC_MM}"),
        "omega_liste": {"sacak": ls("100'lük saçak omegası"), "duvar": ls("100'lük duvar omegası"), "bas": ls("Baş makas omegası"),
                        "ic": ls("60'lık duvar omegası") if satirlar("60'lık duvar omegası") else ls("60'lık tavan omegası")},
        "sacak_liste": ls("Saçak sacı"),
        "ara_ad": "Ara makas", "ara_gorev": "—",
        "makas_profil": "kesit kartta yazılı değil (MA-01, MA-02); iç çubuklar 62 m² rehberindeki düzende (Warren) gösterildi",
        "makas_kaynak": "motorun kart modeli (yer, açıklık); kesit 62 m² rehberinden",
        "betopan": {"dolgu": "duvar ucunda kalan üçgen (levhaların artanından)",
                    "levha": "125 × 250 × 8 mm" + (", yüksek kalkanda dik şerit, alçak kalkanda yatay" if any(KA_dik) and not all(KA_dik) else
                                                   ", dik şerit" if any(KA_dik) else ", yatay"),
                    "pafta": ("dizilim: 125 cm'ye sığan kalkanda 62 m²'deki gibi mahyadan iki yana 250'lik yatay levhalar"
                              + (f"; daha yüksek kalkanda (ana kalkan {fmt(tepe + 13)} cm) 125'lik dik şeritler (paftası yok, varsayım)" if any(KA_dik) else "")
                              + f"; {ls('Baş makas betopanı')}")},
        "z_liste": ls("Baş makas Z'si"),
        "tomega": {"ad": "60'lık tavan omegası (asma dizme tavan)" if ASMA else "60'lık tavan omegası (ters tavan)",
                   "pafta": f"motorun kart modeli: {len(OMP)} parça, {fmt(sum(q['boy'] for q in OMP) / 100, 1)} m (iç duvar üstleriyle)",
                   "liste": ls("60'lık duvar omegası") if satirlar("60'lık duvar omegası") else ls("60'lık tavan omegası")},
        "alcipan_liste": alcipan,
        "boardex_liste": "—",
        "tavan_h_liste": ls("Tavan H'ı"),
        "asik_liste": ls("Aşık"),
        "izo_liste": ls("Çatı şiltesi"),
        "tersmahya": {"ad": "—", "gorev": "—", "liste": "—"},
        "alin": {"ad": "Alın sacı",
                 **SS.alin_metni(),   # alın, kaynak, profil: kural tablosu `alin_saci` (Lokman, 4.12.2026)
                 "uc": "saçak altı kolu makasın topuğuna dayanır, orada kesilir; alın yüzü derenin ucunu örter, ucu derenin biçiminde kesilir (Lokman, 26.10.2026; 9.11.2026)",
                 "proje": ("alın ~{h} cm: sandviç panelin kalınlaşması kadar 62 m² rehberindekinden geniş (Lokman, 1.11.2026; D-40); kesin ölçü teyit bekler"
                           if KPR["yalitim"] else
                           "alın ~{h} cm: 62 m² rehberindeki gibi; kesin ölçü teyit bekler"),
                 "liste": ls("Alın sacı")},
        "dere": {"ad": "Metal dere", "kesit": "K profil, 15 × 11,4 cm (38’lik açınım), çatı renginde",
                 "pafta": f"motorun kart modeli: ana çatıda 2 hat; verandalarda {2 * len(VR)} hat (kural)",
                 "liste": f"{ls('Metal dere')}; {ls('Dere kapağı', ad='dere kapağı')}, {ls('Dere kelepçesi', ad='dere kelepçesi')}"},
        "inis": {"ad": "İniş borusu (70 mm PVC)", "agiz_kolon": "kolonun hizasında; kaz boynu kolona dik döner",
                 "agiz_kose": "derenin köşe ucunda, borunun hizasında; kaz boynu duvara dik döner, boru köşe direğinin yanından iner (Lokman’ın fotoğrafları)",
                 "agiz_direk": SS.AGIZ_DIREK,
                 "agiz": "borunun hizasında; kaz boynu duvara dik döner", "kesit": "70 mm PVC boru; bina ile birlikte iner",
                 "takim": "iniş aparatı · 2 açık dirsek (kaz boynu) · boru L 2000 + L 500 · 2 kelepçe · kapalı dirsek",
                 "pafta": f"{len(inisler)} iniş (ana çatıda motorun kart modelinden, verandada kolonlarda)",
                 "liste": f"{ls('Metal dere inişi aparatı')}; {ls('70 mm PVC dere iniş borusu', 'L 2000', ad='iniş borusu')}"},
        "ic_kapi": {"kod": "K-01", "not": f"{ls('Amerikan kapı')}; yer ve açılış yönü motorun planından"},
        "pvc_renk": "beyaz, iç ve dış" if pvc_beyaz else pr_renk, "pvc_renk_kisa": "beyaz" if pvc_beyaz else pr_renk,
        "dis_kapi_kanat": {"kod": "K-02", "kanat": f"kanat 90 × 200, {dk_yon}" if dk else "alıcıya ait", "liste": ls("Prefabrik çelik kapı")},
        "bolum_cati": "Veranda ve çatı" if VR or GVK else "Çatı",
    }

    def K(t, az, el, dd, plan_=False):
        return {"t": t, "az": az, "el": el, "d": dd, **({"plan": True} if plan_ else {})}

    birlesim = None                               # BK-100, D-189: köşe kırmasının birleşim parçaları (aşağıda, girintili gövdenin yazılarında)

    pen_ozet = ", ".join(f"{adet('PVC pencere', o)} × {o}" for o in sorted({s["olcu"] for s in satirlar("PVC pencere")}))
    vas = adet("PVC vasistas")
    ic_say = adet("Amerikan kapı")
    th_n = len(tavan.get("h", []))
    adim = [
        {"ad": "Genel bakış", "t": "Bitmiş bina ve malzeme listesi",
         "p": f"__PROJE__: gövde {fmtc(W)} × {fmtc(DY)} cm, {oda_listesi}" + (f"; {ver_ozet} veranda" if ver_ozet else "") + nis_ozet +
              f". Beşik çatı %{fmt(TAN * 100)}, {kaplama_txt}; {'asma dizme tavan' if ASMA else 'ters tavan'}. Model motorun planından ve kimlik kartlı "
              "modelinden kuruldu; her parça kimlik kartına bağlı (kartı olmayanlarda yükleme listesindeki adı yazar). Bir parçaya dokunun, kartı açılır. "
              "Oynat’a basınca montaj oda oda, {N} adımda gösterilir.",
         "head": "Kimlik kartına göre adetler", "kamera": K([0, 1.4, 0.3], 0.62, 0.36, 19.5)},
        {"ad": "Alt çerçeve", "t": "Alt çerçeve",
         "p": ("Zemin hazır olduktan sonra 100’lük alt çerçeve dış ve iç duvar hatlarına" if ALT_KART.get("iç") == ALT_KART.get("dış") else
               "Zemin hazır olduktan sonra 100’lük alt çerçeve dış duvar hattına, 60’lık alt çerçeve iç duvar hattına") +
              " serilip sabitlenir. Kapı boşluklarında çerçeve kesilir. Panolar bu çerçeveye oturur.",
         "kamera": K([0, 0, 0.3], 0.45, 1.05, 15.5),
         "rows": [x for x in (LR("100'lük alt çerçeve"), LR("60'lık alt çerçeve"), I("Dış duvar hattı", "{alt_dis} m"), I("İç duvar hattı", "{alt_ic} m")) if x]},
        *({"oda": r["id"]} for r in rooms if "step" in r),
    ]
    gv_olcu = f"{fmtc(GVK['vk'][2] - GVK['vk'][0])} × {fmtc(GVK['vk'][3] - GVK['vk'][1])} cm" if GVK else ""
    nis_metin = (f"Giriş nişi gövdenin içinde ({gv_olcu}), önü açık; iki yanı ve arkası gövde duvarı, dış kapı arkadaki duvarda. Açık kenarına "
                 f"{len(GVK['kir'])} kiriş ({', '.join(GVK['kir'])}) duvar üstü kotunda iki yandaki duvarı bağlar ve duvarın yerini tutar: üstüne baş makas "
                 "omegası, sonra ana çatının makasları gelir.") if GVK and GVK["nis"] else ""
    if GVK and not GVK["nis"] and GVK["ad"] != "veranda" and GVK["iki_yan"]:   # İE-24: köşedeki açık mahal (TK-03 balkonu; kolon D-38)
        nis_metin = (f"{GVK['Ad']} gövdenin köşesinde ({gv_olcu}), iki yanı açık; öteki iki yanı gövde duvarı. Dış köşeye {GVK['kol']} kolon (100 × 100) "
                     f"dikilir: kirişler hiçbir zaman askıda kalmaz. Açık kenarlarına {len(GVK['kir'])} kiriş ({', '.join(GVK['kir'])}) duvar üstü kotunda "
                     f"kolonu gövdeye bağlar ve duvarın yerini tutar. Üstlerine omega, sonra {'çatının' if GIR else 'ana çatının'} makasları gelir.")
    if GVK and VR and not GVK["nis"]:
        raise Desteklenmiyor("hem gövdeden taşan hem gövdenin içinde kolonlu veranda; rehber ikisini bir adımda kurmuyor")
    if GVK and not VR:
        adim.append({"ad": "Giriş nişi" if GVK["nis"] else GVK["Ad"],
                     "t": "Giriş nişinin kirişi" if GVK["nis"] else f"{GVK['Ad']} kolon ve kirişleri",
                     "p": nis_metin or (
                          f"{GVK['Ad']} gövdenin içindedir ({gv_olcu}); çatısı veranda panelidir. Kolonu (100 × 100) dış köşeye dikin. Kolon boyu "
                          f"{fmtc(su['k0'])} cm'dir, ön kirişin altına kadar. Ön kirişi kolonun üstüne takın; ön kiriş kolonu gövdeye bağlar, üstü "
                          f"{fmtc(su['k1'])} cm'dir. " +
                          (f"Yan kirişi (100 × 100, L {fmtc(su['yan'][0]['L'])} cm) duvardan ön kirişin iç yüzüne eğimli takın. Yan kirişin üstü duvarda "
                           f"{fmtc(su['yan'][0]['ust_duvar'])} cm, ön kirişte {fmtc(su['yan'][0]['ust_dis'])} cm'dir. " if su["yan"] else "") +
                          "Panel bu kirişlere oturur. Panel ana çatıdan sonra takılır." if GVK["panel"] else
                          f"{GVK['Ad']} gövdenin içinde ({gv_olcu}), ana çatının altında: "
                          f"{GVK['kol']} kolon ve {len(GVK['kir'])} kiriş ({', '.join(GVK['kir'])}). Kolon (100 × 100) dış köşeye dikilir; kirişler duvar "
                          "üstü kotunda kolonu gövdeye bağlar ve duvarın yerini tutar: üstlerine saçak ve baş makas omegası, sonra ana çatının makasları gelir.") +
                          ((f" İçeride {len(IC_KIRIS)} kiriş daha var (100 × 100, duvar üstü kotunda): " +
                            " ve ".join(({"tavan": "odanın ortasındaki tavan kirişi", "sinir": "iki oda arasındaki duvarsız sınırın kirişi"}[t_] if n_ == 1 else
                                         {"tavan": f"{n_} tavan kirişi", "sinir": f"{n_} duvarsız sınırın kirişi ("
                                          + ", ".join(q_["bu"].split(" · ")[0] for q_ in IC_KIRIS if q_["tur"] == "sinir") + ")"}[t_])
                                        for t_, n_ in ((t_, sum(q_["tur"] == t_ for q_ in IC_KIRIS)) for t_ in dict.fromkeys(q_["tur"] for q_ in IC_KIRIS)))
                            + ". Kirişleri bu adımda yerine koyun.") if IC_KIRIS else ""),
                     "kamera": K([(GVK["vk"][0] + GVK["vk"][2]) / 2, 1.5, (GVK["vk"][1] + GVK["vk"][3]) / 2], -2.3, 0.5, 11, True) if GIR else
                     K([0, 1.2, 0], 0.9, 0.45, 15)})
    if TPV and not VR:
        adim.append({"ad": "Veranda", "t": "Veranda kolon ve kirişleri",
                     "p": f"Veranda gövdeden taşar ({fmtc(su['x1'] - su['x0'])} × {fmtc(abs(su['yw'] - su['yo']))} cm); çatısı sundurma panelidir. "
                          f"{su['kolon']} kolon (100 × 100) dış kenara dikilir: iki köşede ve ortada. Kolon boyu {fmtc(su['k0'])} cm, dış kirişin altına kadar. "
                          f"Dış kiriş {su['kiris']} parçadır, ara kolonun ortasında birleşir; üstü {fmtc(su['k1'])} cm. "
                          + (f"{len(su['yan'])} yan kiriş (100 × 100, L {fmtc(su['yan'][0]['L'])} cm) duvardan dış kirişin iç yüzüne eğimli gider: üstü duvarda "
                             f"{fmtc(su['yan'][0]['ust_duvar'])} cm, dış kirişte {fmtc(su['yan'][0]['ust_dis'])} cm. Panel duvara, dış kirişe ve yan kirişlere oturur. "
                             if su["yan"] else "Yan kiriş yok: panel duvara ve dış kirişe oturur. ")
                          + "Sundurma paneli ana çatıdan sonra takılır.",
                     "kamera": K([(su["x0"] + su["x1"]) / 2, 1.2, (su["yw"] + su["yo"]) / 2], 0.35, 0.3, 12, True)})
    if VR:
        adim.append({"ad": "Verandalar" if len(VR) > 1 else "Veranda", "t": "Veranda kolon ve kirişleri",
                     "p": "Verandalar gövdeden taşar: " + "; ".join(vmetin) + f". Kolonlar (100 × 100) dış köşelere dikilir; üstlerine duvar üstü kotunda "
                          "dış kiriş bağlanır, yan kirişler dış kirişi gövdeye bağlar. Yavru makaslar bu kirişlere oturur." + (" " + nis_metin if nis_metin else ""),
                     "kamera": K([0, 1.2, 0], 0.9, 0.45, 18)})
    adim += [
        {"ad": "Saçak, duvar ve baş makas omegası", "t": "Saçak, duvar ve baş makas omegası",
         "p": "Makasların oturacağı hatlara omega geçirilir. 100’lük omegalar 10,5 cm’dir (100 mm pano + iki yanda 2 mm H kanadı): dış kanat dışarıda tam yaslanır, "
              "içte kalan aralıklara silikonize mastik sıkılır. Sol ve sağ duvarın (saçak duvarları)" + (" ve veranda yan kirişlerinin" if VR or (GVK and not GVK["nis"] and not GVK["panel"]) else "") +
              " üstüne 100’lük saçak omegası, duvar boyunca (saçağa uzamaz; baş makas betopanında kesilir; sayısı gerçek listelerdeki "
              "gibi saçak boyundan); "
              "ön ve arka duvarın üstüne baş makas omegası, baş makasın boyunca saçak ucundan saçak ucuna (fabrikada hazırlanır: dışta baş makas "
              f"betopanının gireceği U yanak; U dıştan {fmt(SS.parcalar()['omega_uclari']['deger']['bas_makas_u_mm'])} mm)" +
              ("; verandaların dış kirişlerine de baş makas omegası, veranda saçağının ucundan ucuna" if VR else "") +
              (f"; {GVK['e']} bakan gövde duvarlarına 100’lük duvar omegası" if GVK and any(
                  q_["tur"] == "duvar" and q_.get("yer", "").endswith("bakan gövde duvarı") for q_ in omega_duvar) else "") +
              (f". 100’lük iç duvarların üstüne de 100’lük duvar omegası geçirilir (sırtı {fmt(SIRT)} cm, öteki ölçüleri 60’lık omeganın); kapı üstlerinden kesintisiz geçer." if SIRT else
               ". İç duvarların üstüne 60’lık omega geçirilir; kapı üstlerinden kesintisiz geçer.") +
              (" Kubbenin panolarının üstüne de saçak omegası geçirin. Kubbe saçağı bu omegaya oturur." if KUBBE_EK else ""),
         "kamera": K([0, 2.3, 0.3], 0.62, 0.55, 15.5),
         "rows": [x for x in (LR("100'lük saçak omegası"), LR("100'lük duvar omegası"), LR("Baş makas omegası"),
                              R(None, "100’lük duvar omegası (iç duvar üstü)" if SIRT else "60’lık omega (iç duvar üstü)",
                                "{omega_ic_n} parça · {omega_ic_m} m", "model"),
                              R(None, "Saçak omegası · kubbe", f"{sum(1 for e in EK if e['ad'] == 'Saçak omegası · kubbe')} parça", "model") if KUBBE_EK else None,
                              I("Sac", "1 mm")) if x]},
        {"ad": "Ana çatı" + (" ve veranda makasları" if VR else " makasları"), "t": "Ana çatı" + (" ve veranda makasları" if VR else " makasları"),
         "p": f"Ana çatı: {n_ana} makas (MKS01–{n_ana:02d}) {fmtc(SAYIM['makas_aralik_cm'])} cm aralıkla; iki uçta baş makas, arada {n_ana - 2} orta makas. "
              f"Açıklık {fmtc(W + 2 * SC)} cm (iki yanda {fmtc(SC)} cm saçak), eğim %{fmt(TAN * 100)} ({fmt(EGIM_D, 1)}°), tepe yaklaşık {fmt(tepe)} cm. "
              "Makaslar sol ve sağ duvardaki kulaklı H’ların hizasına oturur; 10 cm topuk, duvar hizasında dikme, Warren zikzak." +
              (f" Verandaların çatısı ana çatıyla aynı yönde küçük birer beşiktir; yavru makaslar ({yavru}) dış kirişe ve yan kirişlere oturur. "
               "Yavru makaslar motorun modelinde yok: adet ve boy listeden, yerleri derinlik boyunca eşit aralıkla gösterildi." if VR else ""),
         "kamera": K([0, 2.6, 0], 0.95, 0.5, 18),
         "extra": [I("Ana çatı", f"açıklık {fmtc(W + 2 * SC)} cm · %{fmt(TAN * 100)} · tepe ≈ {fmt(tepe)} cm"),
                   I("Makas aralığı", " · ".join(fmtc(a) for a in aralik) + " cm")] +
                  [x for x in (LR("Makas (baş)"), LR("Makas (orta)"), *(LR(f"Yavru makas · {kucuk(v['ad'])} çatısı") for v in VR)) if x]},
        {"ad": "Baş makas betopanı ve Z", "t": "Baş makas betopanı ve Z",
         "p": f"{'Dört' if len(VR) == 2 else 'Üç' if len(VR) == 1 else 'İki'} kalkan var: ana çatının önü ve arkası" + (" ve verandaların dış kalkanları" if VR else "") +
              ". Kalkanın dış yüzü betopanla kapatılır: betopan (8 mm) makasa dayanır, alt ucu baş makas omegasının dış U yanağına girer; aralıklara silikon mastik "
              "sıkılır. " + ("Ana kalkan 125 cm’lik levhadan yüksek olduğu için levhaları mahyadan iki yana dik şerit olarak gösterildi (paftası yok, varsayım); "
                             "125’e sığan kalkanda levhalar 62 m²’deki gibi yatay. " if any(KA_dik) else
                             "Levhalar 62 m²’deki gibi mahyadan iki yana yatay dizilir; uçta artandan makas ucu dolgusu. ") +
              "Üstüne baş makas Z’si gelir; alın sacının tırnağı buna girer." +
              ZM +
              "".join(f" {kucuk(v['ad']).capitalize()} çatısının {'sol' if v['sol_devam'] else 'sağ'} yüzü ana çatının {'sol' if v['sol_devam'] else 'sağ'} "
                      "yüzünün devamıdır; ana kalkanın o ucu veranda mahyasından başlar." for v in VR if v["sol_devam"] or v["sag_devam"]),
         "kamera": K([W / 2, 3.0, 0], 0.4, 0.2, 15, True),
         "rows": [x for x in (LR("Baş makas betopanı"), LR("Baş makas Z'si")) if x]},
        {"ad": "Tavan omegaları ve H’lar" if ASMA else "Tavan omegaları", "t": "Asma tavan omegaları ve tavan H’ları" if ASMA else "Tavan omegaları",
         "p": ((f"Asma dizme tavan: odalarda 60’lık omegalar mahyaya paralel uzanır (iç duvarların üstündekiler bir önceki adımda). Omegaların arasına "
               f"{fmtc(_pr(kurallari_oku()['prefabrik'], 'tavan_h_aralik_m') * 100)} cm’de bir tavan H’ı takılır; alçıpan levhalar bu gözlere dizilecek. "
               "Omegalar motorun kart modelinden; H’lar kuralın aralığıyla yerleştirildi.") if ASMA else "Tavan omegaları motorun kart modelinden.") +
              (f" {sirala([kucuk(a_) for a_ in VR_TAVAN]).capitalize()} tavanı ters tavan: tavan omegaları yavru makasların altında, kolon ve kirişlerin "
               "arasında, kitabın aralığıyla (kart modelinden)." if VR_TAVAN else "") +
              (" " + SS.TAVAN_OMEGASI_SACAKTA if SOM_CIKAN else ""),
         "kamera": K([0, 2.3, 0.3], 0.55, 1.28, 15),
         "rows": [x for x in (R("OM-01", "Tavan omegası (oda içi)", f"{len(omega)} parça", "model"), LR("60'lık duvar omegası"), LR("60'lık tavan omegası"),
                              LR("Tavan H'ı"), I("Modelde H", f"{th_n} parça") if ASMA else None, LR("PVC omega kapak")) if x]},
        {"ad": "Asma tavan alçıpanı" if ASMA else "Ters tavan alçıpanı", "t": "Asma tavan alçıpanı" if ASMA else "Ters tavan alçıpanı",
         "p": "12,5 mm alçıpan levhalar (120 × 250) kesilip omega ve H gözlerine dizilir; banyolarda yeşil (ıslak hacim) alçıpan. Omegaların altı PVC omega kapakla kapatılır." +
              (f" {sirala([a_['ad'] if i_ == 0 else kucuk(a_['ad']) for i_, a_ in enumerate(tavan['acik'])])} tavanı ters tavan: tavan omegalarının altına yeşil alçıpan, kolon ve kirişlerin "
               "arasında (listede yeşil alçıpan satırında, veranda tavanı)." if tavan.get("acik") else "") +
              (" Taşan verandaların tavanı da yeşil alçıpan (listede sayılı); tavan omegaları kart modelinde yok, modelde gösterilmedi."
               if any(v["ad"] not in VR_TAVAN for v in VR) else "") +
              (" Kubbenin tavanına alttan alçıpan takın. İçeriden bakınca çatı görünmez." if KUBBE_EK else ""),
         "kamera": K([0, 2.3, 0.3], 0.55, 1.28, 15),
         "extra": [x for x in (LR("Tavan beyaz alçıpan"), LR("Tavan yeşil alçıpan"), LR("Alçıpan vidası"), I("Modelde göz", f"{len(tavan.get('goz', []))} adet") if ASMA else None) if x]},
        {"ad": "Çatı izolasyonu", "t": "Çatı izolasyonu (10 cm rulo cam yünü)",
         "p": "Aşıklardan önce tavanın üstüne 10 cm rulo cam yünü serilir. Her makas aralığına bir şerit gelir: rulo sol duvarın üstünden başlar, açılarak sağ duvara kadar serilir." +
              (" Taşan verandaların çatısının altına izolasyon serilmez (liste şilteyi gövdenin brüt alanıyla sayar); izolasyon yalnız gövdede." if VR else ""),
         "kamera": K([W / 2, 2.6, DY / 2], 2.5, 0.95, 15, True),
         "extra": [x for x in (LR("Çatı şiltesi"), I("Modelde", "{izo_n} şerit · ≈ {izo_m2} m²")) if x]},
        {"ad": "Aşıklar", "t": "Omega aşıklar",
         "p": f"Aşıklar mahyadan 60 cm arayla makasların üst başlıklarına vidalanır; saçakta bir sıra (son sıradan saçağa "
              f"{fmtc(_pr(kurallari_oku()['prefabrik'], 'asik_sacak_esigi_m') * 100)} cm’den az kalıyorsa o sıra konmaz, saçak sırası onun yerini alır). "
              f"Ana çatının her yüzünde {len(AL)} sıra "
              f"({' + '.join(fmtc(p) for p in (AL[0][1] if AL else []))} + kalan); arka kalkandan başlar. "
              + ("Veranda çatılarında da sıralar kart modelinden, aynı kuralla. " if VR else "") +
              "Kalkan saçaklarında aşık uçları C kapamayla kapatılır.",
         "kamera": K([0, 3.2, 0], 0.95, 0.6, 17.5),
         "rows": [x for x in (LR("Aşık"), R("AS-01", "Aşık (ana çatı, kart modeli)", f"{sum(1 for n in IFC if n.startswith('ASIK'))} parça", "model"),
                              I("Kesit", SS.asik_kesiti(ust=False)), R(None, "C kapama", f"{2 * len(kalkan)} kalkan kenarı", "model")) if x]},
        *([{"ad": "OSB ve nem bariyeri", "t": "OSB ve nem bariyeri",
            "p": "Aşıkların üstüne 11 mm OSB levhalar (122 × 244 cm) serilip aşıklara vidalanır; levha ekleri aşığın üstüne gelir. "
                 "OSB'nin üstüne nem bariyeri serilir: rulo saçaktan mahyaya doğru açılır, alt kat üst katın altında kalır. "
                 "Trapez sac bu katmanların üstüne gelir; alın sacının alnı OSB'nin kalınlığı kadar yukarıda biter.",
            "kamera": K([0, 3.2, 0], 0.95, 0.6, 17.5),
            "rows": [x for x in (LR("OSB 11 mm (çatı)"), LR("Nem bariyeri"), I("Modelde", "OSB levhaları 122 × 244 cm, sırayla gelir; nem bariyeri 150 cm şeritlerle saçaktan mahyaya serilir" if D212 else "her çatı yüzünde tek levha olarak gösterildi")) if x]}]
          if OSB_VAR else []),
        {"ad": "Saçak sacı", "t": "Saçak sacı",
         "p": "Aşıklardan sonra takılır. " + SS.sacak_saci_metni(SC)["adim"] +
              "Saçaklar: ana çatının sol ve sağı" + (" ve verandaların iki yanı" if VR else "") + ". Saçak altı baş makasın hizasında kesilir; alın ve kıvrım köşeye, alın sacına kadar devam eder.",
         "kamera": K([W, 2.5, 0], 0.7, 0.18, 7, True),
         "rows": [x for x in (LR("Saçak sacı"), I("Profil", SS.sacak_saci_metni(SC)["profil"]), I("Sac", SS.sacak_saci_metni(SC)["sac"])) if x]},
        {"ad": "Dere ve inişler", "t": "Dere ve inişler",
         "p": f"Her saçağa metal dere asılır: sırtı saçak sacının alnına. {len(inisler)} iniş: ana çatıda köşelerde ve ortada (motorun kart modeli), "
              "verandalarda kolonun hizasında. Ağız borunun hizasında, kaz boynu duvara (verandada kolona) dik döner; boru köşe direği kaplamasının yanından kelepçeyle iner.",
         "kamera": K([0, 2.0, 0.3], -0.62, 0.28, 17),
         "rows": [x for x in (LR("Metal dere", "L 4000"), I("Dere hattı", f"{len(dere_hat)} hat · {fmt(sum(h['pafta'] for h in dere_hat) / 100, 1)} m"),
                              LR("Metal dere inişi aparatı"), LR("Dere kapağı")) if x]},
        {"ad": f"{kap_ad} ve mahya", "t": f"{kap_ad} ve mahya",
         "p": f"{kap_ad} ({renk or 'çatı rengi'}) " + ("nem bariyerinin üstüne serilip aşıklara vidalanır. " if OSB_VAR else "doğrudan aşıkların üstüne serilip vidalanır (OSB ve nem bariyeri yok). ") + f"Levhalar kalkan kenarından başlayarak dizilir, her levha "
              f"{fmt(kap_cm)} cm kapatır; boy eğim boyunca: " + ", ".join(f"{y} {b}" for y, b in boy.items()) + f". Mahya {mahya_soz}, altı mahya bandıyla kapatılır. "
              + SACAK_SOZ + "Levhalar motorun modelinde yok; liste kuralının boyuyla dizildi." + DIZI_SOZ,
         "kamera": K([0, 2.8, 0.3], 0.62, 0.5, 19),
         "rows": [x for x in ([LR(s["kalem"], s["olcu"]) for s in KAPS] + [I("Modelde", f"{{kaplama_n}} levha · {fmt(kap_cm)} cm kapatır"), LR(MAH), LR("Mahya bandı")]) if x]},
        {"ad": "Alın sacları", "t": "Alın sacları",
         "p": "Alın sacı kalkanların eğik kenarlarına, kaplamadan sonra takılır: tırnağı baş makas Z’sine girer, saçak altı kolu aşıkların altını kapatır ve makasın "
              "topuğunda kesilir; " + SS.alin_saci_ustu() + ". Alın yüzü dereyi de içine alacak kadar geniştir: köşede saçak sacının alnıyla birleşir ve derenin ucunu kapatır.",
         "kamera": K([0, 2.8, 0.3], -0.62, 0.34, 18),
         "rows": [x for x in (LR("Alın sacı"),) if x]},
        *([{"ad": "Sundurma paneli", "t": "Sundurma paneli, sac ve damlalık",
            "p": f"Sundurma ana çatıdan sonra takılır. Panel (8 cm C profil) duvara ve dış kirişe oturur: üstü duvarda {fmtc(su['ust'])} cm "
                 f"(duvar üstünün {fmtc(H - su['ust'])} cm altı), dışarı %{fmt(su['egim'] * 100)} iner, dış uçta {fmtc(su['alt_uc'])} cm. Panelin üstüne "
                 f"trapez sac serilir ({len(su['sac'])} levha, L {fmtc(su['sac_L'])} cm). Z damlalık duvara vidalanır; alt kolu sacın üstüne biner, "
                 "duvardan süzülen su sacın üstüne akar. Duvarla damlalık arasına silikonize mastik sıkılır. Dış uca özel büküm saçak sacı, iki yana "
                 "sundurma kapama takılır.",
            "kamera": K([(su["x0"] + su["x1"]) / 2, 2.0, (su["yw"] + su["yo"]) / 2], 0.45, 0.42, 11, True),
            "rows": [x for x in (LR("Teras paneli"), LR("Trapez sac · veranda çatısı"), LR("Damlalık"), LR("Özel büküm saçak sacı"),
                                  LR("Sundurma kapama"), I("Silikonize mastik", "duvarla damlalık arasına (listedeki mastikten)")) if x]}] if TPV else
           [{"ad": "Veranda paneli", "t": "Veranda paneli, sac ve damlalık",
            "p": ("Veranda panelinin çelik iskeletini makaslarla birlikte taktınız. " if su.get("iskelet") else "Veranda panelini ana çatıdan sonra takın. Paneli (8 cm C profil) duvara, ön kirişe ve yan kirişe oturtun. ") + f"Panelin üstü duvarda "
                 f"{fmtc(su['ust'])} cm'dir; bu, duvar üstünün {fmtc(abs(H - su['ust']))} cm {'altıdır' if su['ust'] <= H else 'üstüdür'}. Panel öne %{fmt(su['egim'] * 100)} iner; saçak ucunda üstü "
                 f"{fmtc(su['alt_uc'])} cm'dir. Panelin üstüne {len(su['sac'])} {'sandviç panel' if su.get('kaplama') == 'sandvic' else 'trapez sac'} serin (L {fmtc(su['sac_L'])} cm). Z damlalığı duvara vidalayın. "
                 + ("Damlalığın 125 mm kolunu panelin üstüne bindirin. Duvardaki kolu saçağa kadar çıkarın. " if su.get("damla_bicim") else "Damlalığın alt kolunu sacın üstüne bindirin. ")
                 + ("Panelin ön kenarına dereyi asın; inişi veranda kolonundan indirin. " if RH.get("panel_deresi") else "") +
                 "Duvarla damlalığın arasına silikonize mastik sıkın. Ön uca özel büküm saçak sacı takın. "
                 "İki yana sundurma kapama takın.",
            "kamera": K([(su["x0"] + su["x1"]) / 2, 2.0, (su["yw"] + su["yo"]) / 2], 0.45, 0.42, 11, True),
            "rows": [x for x in (None if su.get("iskelet") else LR("Çatı paneli (hafif çelik)"), I("Sandviç panel (veranda)" if su.get("kaplama") == "sandvic" else "Trapez sac", su["liste"]["sac"]), I("Z damlalık", su["liste"]["damla"]),
                                  LR("Özel büküm saçak sacı"), LR("Sundurma kapama"),
                                  I("Silikonize mastik", "duvarla damlalık arasına (listedeki mastikten)")) if x]}] if su else []),
        {"ad": "Kapı ve pencereler", "t": "Kapı ve pencereler",
         "p": f"{'Beyaz' if pvc_beyaz else pr_renk.capitalize()} PVC pencereler ({pen_ozet}{', ' + str(vas) + ' × 60/40 vasistas' if vas else ''}) ve "
              f"{'prefabrik çelik dış kapı (90 × 200, ' + dk_yon + ')' if dk else 'dış kapı'} yerine konur. İç kapılar ({ic_say}) Amerikan kapı; yer ve açılış yönü motorun planından. "
              "Bu adımda çatı, tavan ve izolasyon gizlenir; düğmeyle geri açılır. Kanatlar ve kapılar sırayla açılıp kapanır.",
         "kamera": K([0, 0.8, 0.3], 0.5, 1.0, 15.5),
         "extra": [x for x in (LR("Pencere kör kasası"), LR("Prefabrik pencere vidası")) if x]},
    ]
    if GIR and not CAP:                           # İE-24: girintili gövdenin yazıları (ana çatı + cumbalar; saçaklar önde ve arkada)
        AD_ = {x["ad"]: x for x in adim if "ad" in x}
        cumbalar = [q for q in GC["parcalar"] if q["rol"] != "ana"]
        ana_q = next(q for q in GC["parcalar"] if q["rol"] == "ana")
        AA = ana_q["b"][1] - ana_q["b"][0] + 2 * SC
        mk_ad = GC["MAD"]

        def aralik_(ad_):
            return f"{mk_ad[ad_][0]}–{mk_ad[ad_][-1]}"
        g0 = AD_["Genel bakış"]
        if DUZ:
            g0["p"] = g0["p"].replace("Beşik çatı %", "Beşik çatı, mahyası uzun kenar boyunca, %")
        elif PCU:                                 # BK-112: gövde dikdörtgen; cumba ana çatının önünde, aynı yönde
            g0["p"] = g0["p"].replace("Beşik çatı %", f"Beşik çatı (ana çatı ve {len(cumbalar)} cumba) %")
        else:
            g0["p"] = g0["p"].replace(f"gövde {fmtc(W)} × {fmtc(DY)} cm", f"girintili gövde (dış ölçü {fmtc(W)} × {fmtc(DY)} cm)").replace(
                "Beşik çatı %", f"Beşik çatı (ana çatı ve {len(cumbalar)} cumba) %")
        om = AD_["Saçak, duvar ve baş makas omegası"]
        om["p"] = om["p"].replace("Sol ve sağ duvarın (saçak duvarları)", "Saçak duvarlarının (" + ", ".join(GC["hatlar"]) + ")").replace(
            "ön ve arka duvarın üstüne baş makas omegası", "her baş makasın altına (" + ", ".join(k_["ad"] for k_ in kalkan) +
            ") baş makas omegası" + ("" if DUZ else "; ana çatının kalkan hattı cumbanın altında iç duvarın üstünden geçer" if PCU else
                                    "; ana çatının kalkan hattı girintide dış duvarın, cumbanın altında iç duvarın üstünden geçer"))
        mk = AD_["Ana çatı makasları"]
        mk["ad"] = mk["t"] = "Ana çatı makasları" if DUZ else "Ana çatı ve cumba makasları"
        mk["p"] = (f"Ana çatı: {len(mk_ad[ana_q['ad']])} makas ({aralik_(ana_q['ad'])}); iki uçta baş makas, arada orta makas. Açıklık {fmtc(AA)} cm "
                   f"(iki yanda {fmtc(SC)} cm saçak), eğim %{fmt(TAN * 100)} ({fmt(EGIM_D, 1)}°), tepe yaklaşık {fmt(tepe)} cm. " + ("Makaslar saçak duvarlarındaki "
                   "kulaklı H’ların hizasına oturur; 10 cm topuk, duvar hizasında dikme, Warren zikzak. Yerler çatı tanımından (çizim, liste ve 3B modelle aynı)."
                   if DUZ else "Cumbalar ana çatıyla aynı yönde "
                   "küçük birer beşiktir: " + "; ".join(f"{kucuk(q['ad'])} {len(mk_ad[q['ad']])} cumba makası ({aralik_(q['ad'])}), açıklık "
                                                         f"{fmtc(q['b'][1] - q['b'][0] + 2 * SC)} cm" for q in cumbalar) +
                   ". Cumbanın dış ucunda baş makas var; iç ucu ana çatının kalkan duvarında biter, orada makas yok. Makaslar saçak duvarlarındaki kulaklı "
                   "H’ların hizasına oturur; 10 cm topuk, duvar hizasında dikme, Warren zikzak. Yerler çatı tanımından (çizim, liste ve 3B modelle aynı); "
                   "cumba makasının kimlik kartı MA-04."))
        mk["extra"] = [I("Ana çatı", f"açıklık {fmtc(AA)} cm · %{fmt(TAN * 100)} · tepe ≈ {fmt(tepe)} cm"),
                       I("Makas aralığı", " · ".join(fmtc(a_) for a_ in GC["aralik"]) + " cm")] + \
                      [x for x in (LR("Makas (baş)"), LR("Makas (orta)"), *(LR(f"Cumba makası · {q['ad']}") for q in cumbalar)) if x]
        if su and su.get("kiris_omega"):          # BK-113 (`rehber.kiris_omegasi`)
            om["p"] += " Verandanın ön kirişinin ve yan kirişinin üstüne de 100’lük saçak omegası geçirin."
        if ASIK_C:                                # BK-113 (`rehber.cumba_ic_ucu`)
            mk["p"] += (" Cumbanın iç ucuna, ana çatının baş makasının önüne tek C profil takın; cumbanın aşıkları bu C'ye biner. "
                        "C'nin önde durduğu yerde baş makas betopanı yoktur.")
        if su and su.get("iskelet"):              # BK-113 (`rehber.panel_iskeleti`): panelin çelik iskeleti makaslarla birlikte takılır
            mk["ad"] = mk["t"] = "Çatı makasları ve veranda paneli iskeleti"
            mk["p"] += (" Veranda panelinin çelik iskeleti (8 cm C profil) makaslarla birlikte gelir. İskeleti makaslardan sonra takın: duvara, "
                        "ön kirişe ve yan kirişe oturtun.")
            mk["extra"] += [x for x in (LR("Çatı paneli (hafif çelik)"),) if x]
        if UM:                                    # üretim makasları (`ek.uretim_makaslari`): yazı çerçeveleri, iç uç makasını ve köşe kırmasını da sayar
            uad = sorted(e["uretim"] for e in _ek_m)
            cumba_soz = []
            for q in cumbalar:
                qm = [m for m in makas if m["R"] == GC["anahtar"][q["ad"]]]
                cumba_soz.append(f"{kucuk(q['ad']).capitalize()}: {len(qm)} cumba makası, açıklık {fmtc(q['b'][1] - q['b'][0] + 2 * SC)} cm. Dış uçta baş makas var." +
                                 (" İç uçtaki makas son ana makasın önündedir." if any(m.get("ic_uc") for m in qm) else ""))
            kirma_soz = [f"{kucuk(mc['ad']).capitalize()}: {sum(1 for x in mc['makaslar'] if x['rol'] == 'kisa')} kısa makas ve kırma hattında "
                         f"{sum(1 for x in mc['makaslar'] if x['rol'] != 'kisa')} çapraz makas. Kısa makas duvardan saçak ucuna uzanır."
                         for mc in HZ["cati_serit"].get("mahal_catilari", []) if "makaslar" in mc]
            _isk = " Veranda panelinin çelik iskeleti" in mk["p"]          # 71 m²: veranda paneli iskeleti makaslarla birlikte gelir
            mk["ad"] = mk["t"] = "Çatı makasları ve veranda paneli iskeleti" if _isk else "Çatı makasları"
            mk["p"] = (f"Çatıda {len(_ek_m)} makas var. Makaslar çelik üretim dosyasındaki çerçevelerdir ({uad[0]}–{uad[-1]}); makasın adı kimlik kartında yazar. "
                       f"Ana çatı: {len(mk_ad[ana_q['ad']])} makas; iki uçta baş makas, arada orta makas. Açıklık {fmtc(AA)} cm (iki yanda {fmtc(SC)} cm saçak), "
                       f"eğim %{fmt(TAN * 100)} ({fmt(EGIM_D, 1)}°), tepe yaklaşık {fmt(tepe)} cm. " + " ".join(cumba_soz + kirma_soz) +
                       " Makasın alt başlığı duvarın üstündeki omegaya oturur. Yer ve sayı çatı tanımından (çizim, liste ve 3B modelle aynı)." +
                       (" Cumbanın iç ucuna, ana çatının baş makasının önüne tek C profil takın; cumbanın aşıkları bu C'ye biner. "
                        "C'nin önde durduğu yerde baş makas betopanı yoktur." if ASIK_C else "") +   # BK-113 sözü üretim makaslı yolda da (D-224)
                       (" Veranda panelinin çelik iskeleti (8 cm C profil) makaslarla birlikte gelir. İskeleti makaslardan sonra takın: duvara, "
                        "ön kirişe ve yan kirişe oturtun." if _isk else ""))
            mk["extra"] += [x for x in (LR("Kısa makas"), LR("Çapraz makas (kırma)")) if x] + [I("Üretim dosyası", f"{len(uad)} çerçeve: " + ", ".join(uad))]
        ka = AD_["Baş makas betopanı ve Z"]
        _YON = ("ön", "arka", "sol", "sağ") if PCU else ("sol", "sağ", "ön", "arka")   # BK-112: aynalı çatıda kalkanlar önde ve arkada
        ka["p"] = (f"{len(kalkan)} kalkan var: " + ", ".join(k_["ad"] for k_ in kalkan) + ". " + ka["p"].split(". ", 1)[1].split(" Üstüne baş makas")[0] +
                   " Üstüne baş makas Z’si gelir; alın sacının tırnağı buna girer." + ZM +
                   "".join(f" {kucuk(q['ad']).capitalize()} {_YON[0] if sol_ else _YON[1]} kalkanının {_YON[3] if 'B' in kp else _YON[2]} ucu cumbanın çatısıyla aynı "
                           "düzleme iner: alın ve Z orada cumbanın mahyasından başlar." for q, sol_, kp in GC["ucu"]) +
                   "".join(f" {k_['ad'].split(' (')[0].capitalize()}nın önünde cumbanın {'aşık C’si' if ASIK_C else 'iç uçtaki makası'} durur. {'C’nin' if ASIK_C else 'Makasın'} önde durduğu yere betopan takmayın. "
                           "Betopanı cumba çatısının üstünde kalan yere takın." for k_ in kalkan if k_.get("onde") or k_.get("onde_c")))
        if not PCU:
            ka["kamera"] = K([ana_q["a"][0], 3.0, DY / 2], -0.9, 0.3, 16, True)
        iz_ = AD_["Çatı izolasyonu"]
        iz_["p"] = iz_["p"].replace("rulo sol duvarın üstünden başlar, açılarak sağ duvara kadar serilir", "rulo sol duvarın üstünden başlar, açılarak sağ duvara "
                                    "kadar serilir; cumbalarda da makas aralıklarına (iç uçta ana çatının duvarına kadar)") if PCU else iz_["p"].replace("rulo sol duvarın üstünden başlar, açılarak sağ duvara kadar serilir", "rulo ön duvarın üstünden başlar, açılarak arka duvara "
                                    "kadar serilir" + ("" if DUZ else "; cumbalarda da makas aralıklarına (iç uçta ana çatının duvarına kadar)"))
        n_sira = sum(len(a_["sira"]) for a_ in asik.values())
        ak = AD_["Aşıklar"]
        # D-158: İş Emri `cati.asik_siralari: "mahyadan"` yazıyorsa sıralar her yüzün üst kenarından sayılır (çatı tanımı taşır)
        asik_bas = ("her yüzde ilk sıra yüzün üst kenarında (mahya), sonra 60 cm arayla aşağı, saçakta bir sıra" if HZ["cati_serit"].get("asik_siralari")
                    else "her yüzde saçaktan 60 cm arayla")
        ak["p"] = (f"Aşıklar kitabın çok düzlemli çatı kuralıyla makasların üst başlıklarına vidalanır: {asik_bas}, {len(asik)} yüzde "
                   f"{n_sira} sıra; sıranın boyu yüzün o yükseklikteki genişliği." + ("" if DUZ else " Aynı düzlemdeki ana çatı ve cumba yüzünde sıra tek parça devam eder;") + " Parçalar "
                   f"{(_YON[1] if SAYIM['yerlesim']['baslangic'].get('y') == 'max' else _YON[0]) if PCU else 'sağ' if SAYIM['yerlesim']['baslangic'].get('x') == 'max' else 'sol'} uçtan tam boy (motorun kart modeli). "
                   "Kalkan saçaklarında aşık uçları C kapamayla kapatılır.")
        ak["rows"] = [x for x in (LR("Aşık"), R("AS-01", "Aşık (kart modeli)", f"{sum(1 for n in IFC if n.startswith('ASIK'))} parça", "model"),
                                  I("Kesit", SS.asik_kesiti(ust=False)), R(None, "C kapama", f"{2 * len(kalkan)} kalkan kenarı", "model")) if x]
        sa = AD_["Saçak sacı"]
        sa["p"] = sa["p"].replace("Saçaklar: ana çatının sol ve sağı", "Saçaklar: " + ", ".join(GC["hatlar"] + GC.get("mahal_hatlari", [])))
        de = AD_["Dere ve inişler"]
        de["p"] = de["p"].replace("ana çatıda köşelerde ve ortada (motorun kart modeli), verandalarda kolonun hizasında",
                                  "her saçak hattının uçlarında (motorun kart modeli); boru saçağın altındaki duvarın ucunda")
        if GC.get("mahal_hatlari"):               # BK-99, D-187: verandanın deresi standart dere, komşu dereyle köşede birleşir
            de["p"] += (f" {', '.join(GC['mahal_hatlari']).capitalize()} deresi ana çatının deresiyle köşede birleşir; dere kesintisiz döner. "
                        "Köşedeki iniş köşe kolonundan iner.")
        kp_ = AD_[f"{kap_ad} ve mahya"]
        kp_["p"] = kp_["p"].replace("Levhalar motorun modelinde yok; liste kuralının boyuyla dizildi.",
                                    "Levhaların boyu kitabın çok düzlemli dizilimindendir (liste ve kart modeli aynı)." if HIZALANAN or ONDEN else
                                    "Levhalar kitabın çok düzlemli dizilimiyle (liste ve kart modeli aynı) her yüzde saçağın ucundan dizildi.")
        metin["dere"]["pafta"] = f"motorun kart modeli: {len(dere_hat)} saçak hattı"
        metin["inis"]["pafta"] = f"{len(inisler)} iniş (motorun kart modelinden; saçak hattının uçlarında)"
        if BIRLESIM or BIRLESIM_K:
            # BK-100, D-189 (Lokman, 1 Aralık 2026 10:08:16, 10:09:20, 11:43–11:44 UTC): köşe kırmasının ana çatı ve cumbayla birleştiği üç yer.
            # Yerler çatı tanımından (`girinti._birlesimler`); ölçüler kural kaydından (`kurallar/yerlesim/prefabrik.json › kose_kirmasi_birlesimi`).
            from motor import yerlesim as _YR
            _bk = _YR.degerler(json.loads((KOK / "kurallar" / "yerlesim" / "prefabrik.json").read_text(encoding="utf-8")),
                               json.loads((KOK / _YR.LISTE_DOSYASI).read_text(encoding="utf-8")))["kose_kirmasi_birlesimi"]
            _kn = (KG.get("mahya") or {}).get("kanat")
            if _kn is None:
                raise Desteklenmiyor("kart modelinin gösterim kesitinde düz mahyanın kanadı yok (`kenar_gosterim.kesit_cm.mahya`)")
            BR, _kl, _dm = GC["birlesim"], _bk["kirma_mahyasi_kulak"], _bk["duvar_damlaligi"]
            _ozel = satirlar("Özel mahya")
            birlesim = dict(BR, kulak=[_kl["asagi_cm"], _kl["disa_cm"]], kanat=_kl["kanat_cm"], ezme=_kl["ezme_cm"],
                            damla={"parca": _r(_bk["duvar_damlaligi_parca_boyu"] * 100), "bindirme": _dm["bindirme_cm"], "bosluk": _dm["ust_bosluk_cm"],
                                   "kisa": _dm["en_kisa_kol_cm"]},
                            metin={"mahya_ad": "Düz mahya (kırma hattı)",
                                   "mahya_kesit": (f"iki kanat, her biri {fmtc(_kl['kanat_cm'] * 10)} mm; kanadın ucunda kulak: {fmtc(_kl['asagi_cm'] * 10)} mm aşağı, "
                                                   f"{fmtc(_kl['disa_cm'] * 10)} mm dışarı, ucunda {fmtc(_kl['ezme_cm'] * 10)} mm ezme (sac açılım dosyası; Lokman, 2.12.2026)"),
                                   "mahya_montaj": "kaplamadan sonra takılır; üst ucu ana çatının alın sacına dayanır, alt ucu saçak hizasında açıyla kesilir",
                                   "mahya_gorev": "iki yüzün birleştiği dış köşeyi (kırma hattı) örter",
                                   "mahya_liste": ls("Kırma mahyası"),
                                   "damla_liste": "listede satırı yok" + (f"; bu kenar listede {ls('Özel mahya')} satırında" if _ozel else ""),
                                   "damla_kesim": "ana çatının saçağı alçaldığı yerde 125 mm'lik kol sahada açıyla kesilir",
                                   "mastik_liste": ls("Silikonize mastik")})
            if BIRLESIM and len(BR["vadi"]) != 1:              # adım sırası (`sira`, `drop`) "Ters mahya" adımını sayar: vadi tek değilse adımlar kayardı
                raise Desteklenmiyor(f"çatı birleşimi: {len(BR['vadi'])} vadi hattı; rehberin \"Ters mahya\" adımı tek vadi için")
            if BIRLESIM:                         # ters mahya adımı ve vadi kenarı yalnız köşe kırmasının birleşiminde
                _vy = [yuz[k_]["ad"] for k_ in BR["vadi"][0]["yuz"]]
                tm = {"ad": "Ters mahya", "t": "Ters mahya",
                      "p": (f"Vadi hattı, {_vy[0]} ile {_vy[1]}nün birleştiği iç köşedir. Kaplamadan önce vadi hattına ters mahya döşeyin. "
                            f"Ters mahya {'nem bariyerinin' if OSB_VAR else 'aşıkların'} üstünde, kaplamanın altında kalır; "
                            + SS.ters_mahya_kapatir() + SS.ters_mahya(OSB_VAR)),
                      "kamera": K([_r((BR["duvar"][0]["x"] if BR["duvar"] else W) + 75), 2.9, _r((yuz[BR["vadi"][0]["yuz"][1]]["dere"][0][1]
                                                                                              + yuz[BR["vadi"][0]["yuz"][1]]["dere"][1][1]) / 2)],
                                  2.08, 0.76, 6.2, True),
                      "rows": [x for x in (LR("Ters mahya (dere içi)"),
                                           LR(METAL_TAHTA)) if x]}
                adim.insert(next(i_ for i_, x in enumerate(adim) if x.get("ad") == "Dere ve inişler") + 1, tm)
                metin["tersmahya"] = {"ad": "Ters mahya (dere içi)",
                                      "gorev": "iki yüzün birleştiği iç köşede (vadi) suyu saçağa indirir; kaplama bunun üstünde açıyla kesilir",
                                      "liste": ls("Ters mahya (dere içi)"), **SS.tahta_metni(ls(METAL_TAHTA), OSB_VAR, kap_ad)}
                kp_["p"] += SS.vadi_kenari(kap_ad)
            if BR["kirma"]:
                kp_["p"] += (f" Kırma hattına düz mahya takın: {'; '.join(k_['ad'] for k_ in BR['kirma'])}. Düz mahyanın her kanadının ucunda kulak vardır: "
                             f"{fmtc(_kl['asagi_cm'] * 10)} mm aşağı, {fmtc(_kl['disa_cm'] * 10)} mm dışarı.")
                kp_["rows"] += [x for x in (LR("Kırma mahyası"),) if x]
            if BR["duvar"]:
                _dy = sorted({yuz[d_["yuz"]]["ad"] for d_ in BR["duvar"]})
                kp_["p"] += (f" {BR['duvar'][0]['ad'][:1].upper() + BR['duvar'][0]['ad'][1:]}nın duvarı boyunca Z damlalık takın ({' ve '.join(_dy)}). "
                             "Üst kolu duvara yaslayın, alt kolu sacın üstüne bindirin. Duvarla damlalığın arasına silikonize mastik sıkın. "
                             "Ana çatının saçağı alçaldığı yerde damlalığın 125 mm'lik kolunu açıyla kesin.")
                kp_["rows"] += [I("Z damlalık", birlesim["metin"]["damla_liste"]), I("Silikonize mastik", "duvarla damlalık arasına (listedeki mastikten)")]
    if CZG and GC.get("kalkan_duvar"):         # BK-116: cumba çatısının ana çatının kalkan duvarına değdiği yerde Z damlalık (Lokman, 8.12.2026 08:17:12 UTC)
        from motor import yerlesim as _YR2
        _bk2 = _YR2.degerler(json.loads((KOK / "kurallar" / "yerlesim" / "prefabrik.json").read_text(encoding="utf-8")),
                             json.loads((KOK / _YR2.LISTE_DOSYASI).read_text(encoding="utf-8")))["kose_kirmasi_birlesimi"]
        _dm2, _oz2 = _bk2["duvar_damlaligi"], satirlar("Özel mahya")
        birlesim = {"kirma": [], "vadi": [], "duvar": GC["kalkan_duvar"],
                    "damla": {"parca": _r(_bk2["duvar_damlaligi_parca_boyu"] * 100), "bindirme": _dm2["bindirme_cm"], "bosluk": _dm2["ust_bosluk_cm"],
                              "kisa": _dm2["en_kisa_kol_cm"]},
                    "metin": {"damla_liste": "listede satırı yok" + (f"; bu kenar listede {ls('Özel mahya')} satırında" if _oz2 else ""),
                              "damla_kesim": "ana çatının saçağı alçaldığı yerde 125 mm'lik kol sahada açıyla kesilir",
                              "mastik_liste": ls("Silikonize mastik")}}
    if VPK:                                   # BK-116: köşeyi dönen veranda paneli; iki kolun yazısı (kollar `kose_paneli`)
        _k1, _kd, _k2 = sundurma
        AD_ = {x["ad"]: x for x in adim if "ad" in x}
        _yk = _k1["yan"] or _kd["yan"]
        _vx, _vy = _k2["don"]["xw"], _k1["yw"]
        _ve = AD_[GVK["Ad"]]
        _ve["p"] = (f"{GVK['Ad']} gövdenin köşesini döner; çatısı iki veranda panelidir. {_k1['kolon']} kolonu (100 × 100) dikin: ön kenara "
                    f"{len(vpk[0]['kolonlar'])}, sağ kenarın arka ucuna {len(vpk[1]['kolonlar'])}. Kolon boyu {fmtc(_k1['k0'])} cm'dir, kirişin altına "
                    f"kadar. Ön kirişi ve sağ kirişi kolonların üstüne takın. Kirişlerin üstü {fmtc(_k1['k1'])} cm'dir. "
                    + (f"Sol yan kirişi (100 × 100, L {fmtc(_yk[0]['L'])} cm) duvardan ön kirişin iç yüzüne eğimli takın. " if _yk else "") +
                    "Paneller bu kirişlere oturur. Paneller ana çatıdan sonra takılır.")
        _ve["kamera"] = K([_vx - 150, 1.5, _vy - 60], 0.75, 0.5, 15, True)
        _pa = AD_["Veranda paneli"]
        _pa["p"] = ("Veranda panellerini ana çatıdan sonra takın. Önce ön paneli, sonra sağ paneli takın. Panelleri (8 cm C profil) duvara ve "
                    f"kirişlere oturtun. Panellerin üstü duvarda {fmtc(_k1['ust'])} cm'dir; bu, duvar üstünün {fmtc(H - _k1['ust'])} cm altıdır. "
                    f"Ön panel öne %{fmt(_k1['egim'] * 100)} iner. Sağ panel sağa %{fmt(_k2['egim'] * 100, 1)} iner. İki panelin saçak ucu aynı "
                    f"kottadır: {fmtc(_k1['alt_uc'])} cm. İki panel köşede çapraz hatta birleşir. Ön panele {_k1.get('sac_no', 0) + len(_k1['sac'])}, "
                    f"sağ panele {len(_k2['sac'])} trapez sac serin (L {fmtc(_k1['sac_L'])} cm ve {fmtc(_k2['sac_L'])} cm). Köşede sacları çapraz "
                    "hatta kesin. Z damlalığı duvara vidalayın. "
                    + ("Damlalığın 125 mm kolunu panelin üstüne bindirin. 40 mm kolunu duvara yaslayın. " if _k1.get("damla_duvar") else
                       "Damlalığın 125 mm kolunu panelin üstüne bindirin. Duvardaki kolu saçağa kadar çıkarın. " if _k1.get("damla_bicim") else
                       "Damlalığın alt kolunu sacın üstüne bindirin. ") +
                    "Duvarla damlalığın arasına silikonize mastik sıkın. "
                    + ("Sacın bittiği, derenin geldiği kenara panel sıfır saçak sacını takın. Tırnağını saçak omegasının dış kulağının içine indirin. Hadvenin geldiği açık yanlara sundurma yan kapama takın."
                       if RH.get("panel_kenar_saci") else "Saçak uçlarına özel büküm saçak sacı takın. Açık yanlara sundurma kapama takın.")
                    + (" Panellerin saçak ucuna dereyi asın. İnişleri ön sol köşe kolonundan ve sağ kenarın arka kolonundan indirin."
                       if RH.get("panel_deresi") else ""))
        _pa["kamera"] = K([_vx - 150, 2.0, _vy - 60], 0.75, 0.5, 15, True)
        _pa["rows"] = [x for x in ([LR(f"Çatı paneli (hafif çelik) · {m['ad']}") for m in vpk] + [LR(f"Trapez sac · {m['ad']}") for m in vpk] +
                                   [I("Z damlalık", _k1["liste"]["damla"]), LR(SSA), LR(SKA), LR("Düz mahya (kırma hattı)"),
                                    I("Silikonize mastik", "duvarla damlalık arasına (listedeki mastikten)")]) if x]
    if CAP:                                       # İE-15 K6: beşik + çapraz cumbanın yazıları (62 m²'nin cumbası gibi; yerler çatı tanımından)
        AD_ = {x["ad"]: x for x in adim if "ad" in x}
        ana_q, cu_q = GC["ana"], GC["cumba"]
        AA, CA = ana_q["b"][1] - ana_q["b"][0] + 2 * SC, cu_q["b"][1] - cu_q["b"][0] + 2 * SC
        cephe = {"on": "ön", "arka": "arka", "sol": "sol", "sag": "sağ"}[cu_q["cephe"]]
        CIK = not (ana_q["b"][0] - 1 <= cu_q["dis_uc"] <= ana_q["b"][1] + 1)      # çıkıntılı cumba (BK-106): dış ucu ana çatının gövdesinin dışında
        cik_soz = "çıkıntılı" if CIK else "çıkıntısız"
        orta_cu = [m["ad"] for m in makas if m["aile"] == "cumba" and m["rol"] == "orta"]
        mk_an, mk_cu = GC["MAD"][ana_q["ad"]], GC["MAD"][cu_q["ad"]]
        bas_cu = next(m["ad"] for m in makas if m["aile"] == "cumba")
        ara_cu = [m["ad"] for m in makas if m["aile"] == "ara"]
        g0 = AD_["Genel bakış"]
        g0["p"] = g0["p"].replace("Beşik çatı %", f"Beşik çatı, {cephe} cephede {cik_soz} çapraz cumbayla, %")
        om = AD_["Saçak, duvar ve baş makas omegası"]
        om["p"] = om["p"].replace("Sol ve sağ duvarın (saçak duvarları)" + (" ve veranda yan kirişlerinin" if GVK and not GVK["nis"] and not GVK["panel"] else ""),
                                  "Saçak duvarlarının (" + ", ".join(GC["hatlar"]) + ")").replace(
            "ön ve arka duvarın üstüne baş makas omegası", "her baş makasın altına (" + ", ".join(k_["ad"] for k_ in kalkan) + ") baş makas omegası")
        if GVK and not GVK["nis"] and not GVK["panel"]:
            om["p"] = om["p"].replace("baş makas omegası, baş makasın boyunca", f"baş makas omegası ({GVK['ad']} kirişlerinin de üstünden), baş makasın boyunca", 1)
        mk = AD_["Ana çatı makasları"]
        mk["ad"] = mk["t"] = "Ana çatı ve cumba makasları"
        mk["p"] = (f"Ana çatı: {len(mk_an)} makas ({mk_an[0]}–{mk_an[-1]}) {fmtc(SAYIM['makas_aralik_cm'])} cm aralıkla; iki uçta baş makas, arada "
                   f"{len(mk_an) - 2} orta makas. Açıklık {fmtc(AA)} cm (iki yanda {fmtc(SC)} cm saçak), eğim %{fmt(TAN * 100)} ({fmt(EGIM_D, 1)}°), tepe yaklaşık "
                   f"{fmt(tepe)} cm. Makaslar ön ve arka duvardaki kulaklı H’ların hizasına oturur; 10 cm topuk, duvar hizasında dikme, Warren zikzak. "
                   f"Cumba {cephe} cephede ana çatıya dik, {cik_soz} ikinci beşiktir: açıklık {fmtc(CA)} cm, tepe yaklaşık {fmt(GC['tepe_cu'])} cm (ana "
                   f"mahyadan alçak). {bas_cu} dış uçtaki kalkan duvarının üstünde cumbanın baş makası; " +
                   (f"{', '.join(orta_cu)} cumbanın yan duvarlarının üstüne oturan cumba makas{'lar' if len(orta_cu) > 1 else ''}ı; " if orta_cu else "") +
                   (f"{' ve '.join(ara_cu)} ana makasların üst başlıklarına oturan yavru makas{'lar' if len(ara_cu) > 1 else ''}, iki yüzün kesiştiği "
                    "dere (vadi) hatlarına doğru kısalır. " if ara_cu else "") +
                   "Yerler çatı tanımından (çizim, liste ve 3B modelle aynı); cumbanın makaslarının kimlik kartı MA-05 (listede “Yavru makas · cumba”).")
        mk["extra"] = [I("Ana çatı", f"açıklık {fmtc(AA)} cm · %{fmt(TAN * 100)} · tepe ≈ {fmt(tepe)} cm"),
                       I("Makas aralığı", " · ".join(fmtc(a_) for a_ in GC["aralik"]) + " cm"),
                       I("Cumba", f"açıklık {fmtc(CA)} cm · %{fmt(TAN * 100)} · tepe ≈ {fmt(GC['tepe_cu'])} cm")] + \
                      [x for x in (LR("Makas (baş)"), LR("Makas (orta)"), LR(f"Yavru makas · {cu_q['ad']}")) if x]
        ka = AD_["Baş makas betopanı ve Z"]
        ka["p"] = (f"{len(kalkan)} kalkan var: " + ", ".join(k_["ad"] for k_ in kalkan) + ". " + ka["p"].split(". ", 1)[1].split(" Üstüne baş makas")[0] +
                   " Üstüne baş makas Z’si gelir; alın sacının tırnağı buna girer." + ZM)
        iz_ = AD_["Çatı izolasyonu"]
        iz_["p"] = iz_["p"].replace("Her makas aralığına bir şerit gelir: rulo sol duvarın üstünden başlar, açılarak sağ duvara kadar serilir.",
                                    "Ana çatının her makas aralığına bir şerit gelir: rulo " + ("sol duvarın üstünden başlar, açılarak sağ duvara" if GC.get("aynali") else
                                    "ön duvarın üstünden başlar, açılarak arka duvara") + " kadar serilir. " +
                                    ("Cumbanın çıkıntısında şeritler cumba makaslarının arasına serilir." if CIK else "Cumba ana çatının üstünde olduğu için altı da bu şeritlerle örtülür."))
        n_sira = sum(len(a_["sira"]) for a_ in asik.values())
        ak = AD_["Aşıklar"]
        # D-141 (BK-67): ana çatının aşıkları cumbanın altında kesilmez (D-135); cumbanın aşıkları dere hattında onların üstüne biner (Lokman,
        # 20 Kasım 2026 11:22 UTC; kart 12:20:39 "Resimdeki gibi")
        n_yuz = len(asik) - (1 if {"MFL", "MFR"} <= set(asik) else 0)
        ak["p"] = (f"Aşıklar kitabın çok düzlemli çatı kuralıyla makasların üst başlıklarına vidalanır: her yüzde saçaktan 60 cm arayla, {n_yuz} yüzde "
                   f"{n_sira} sıra. Ana çatının aşıkları cumbanın altında kesilmez, kalkandan kalkana sürer. Cumbanın aşıkları dere hattında ana "
                   f"çatının aşıklarının üstüne biner. Parçalar dizilimin başladığı uçtan tam boy (motorun kart modeli). Kalkan saçaklarında aşık "
                   f"uçları C kapamayla kapatılır.")
        ak["rows"] = [x for x in (LR("Aşık"), R("AS-01", "Aşık (kart modeli)", f"{sum(1 for n in IFC if n.startswith('ASIK'))} parça", "model"),
                                  I("Kesit", SS.asik_kesiti(ust=False)), R(None, "C kapama", f"{2 * len(kalkan)} kalkan kenarı", "model")) if x]
        sa = AD_["Saçak sacı"]
        sa["p"] = sa["p"].replace("Saçaklar: ana çatının sol ve sağı", "Saçaklar: " + ", ".join(GC["hatlar"]) +
                                  ("; cumbanın yüzleri ana çatının üstünde derelerle ana çatıya iner" if CIK else
                                   "; cumbanın saçağı yok, yüzleri derelerle ana çatıya iner"))
        de = AD_["Dere ve inişler"]
        de["p"] = de["p"].replace("ana çatıda köşelerde ve ortada (motorun kart modeli), verandalarda kolonun hizasında",
                                  "saçak hatlarının uçlarında (motorun kart modeli); boru saçağın altındaki duvarın ucunda" +
                                  (f", {GVK['ad']} köşesinde kolonun hizasında" if any("sw" in i_ for i_ in inisler) else ""))
        if su and su.get("gomme"):                # BK-106: panelin üstündeki saçakların inişi sacın üstünde biter (sundurmadaki kural, 20.11.2026)
            de["p"] += f" {GVK['Ad']} panelinin üstündeki saçaklarda boru dereden düz iner ve panelin sacının üstünde biter."
        kp_ = AD_[f"{kap_ad} ve mahya"]
        kp_["p"] = ("Ters mahyadan sonra: " + kp_["p"][:1].lower() + kp_["p"][1:]).replace(
            "Levhalar motorun modelinde yok; liste kuralının boyuyla dizildi.",
            "Levhalar kart modelinin diziliminden (liste gibi parça parça): ana çatıda dizilimin başladığı kalkan kenarından, cumbada dış uçtaki "
            "kalkandan; dere hattında açıyla kesilir.").replace(f"Mahya {mahya_soz}", f"Ana çatının ve cumbanın mahyası {mahya_soz}")
        # BK-109, D-200 (Lokman, 2 Aralık 2026 20:33:19 UTC: "ters mahya kenar kutusu bundan sonra metal tahta olacak onuda ters mahyaya
        # geçiriyoruz"): ters mahyanın her kenarında metal tahta; yazılar girintili gövdedekiyle aynı yerden (`sac_sozleri.py`)
        kp_["p"] += SS.vadi_kenari(kap_ad)
        tm = {"ad": "Ters mahya", "t": "Ters mahya",
              "p": ("Kaplamadan önce iki vadi hattına, cumbanın ana çatıyla birleştiği yere ters mahya döşeyin. İki yüzün suyu ters mahyadan saçağa "
                    f"iner. Ters mahya {'nem bariyerinin' if OSB_VAR else 'aşıkların'} üstünde, kaplamanın altında kalır; "
                    + SS.ters_mahya_kapatir() + SS.ters_mahya(OSB_VAR) + " Vadi hatları çatı tanımından (liste ve kart modeliyle aynı)."),
              "kamera": K([GC["tepe_nokta"][0], 3.4, max(0.0, GC["tepe_nokta"][1] / 2)], 0.55, 0.75, 11, True),
              "rows": [x for x in (LR("Ters mahya (dere içi)"),
                                   LR(METAL_TAHTA)) if x]}
        adim.insert(next(i_ for i_, x in enumerate(adim) if x.get("ad") == "Dere ve inişler") + 1, tm)
        metin["tersmahya"] = {"ad": "Ters mahya (dere içi)",
                              "gorev": "iki yüzün kesiştiği iç köşede (dere hattı) suyu saçağa indirir; kaplama bunun üstünde açıyla kesilir",
                              "liste": ls("Ters mahya (dere içi)"),
                              **SS.tahta_metni(ls(METAL_TAHTA), OSB_VAR, kap_ad)}
        metin["ara_ad"] = "Yavru makas (çapraz cumba)"
        metin["ara_gorev"] = ("cumbanın ana çatının üstündeki kısmını taşır: alt başlığı ana makasların üst başlıklarında, üst başlıkları cumba eğiminde, "
                              "iki dere (vadi) hattı arasında (D-47)")
        metin["makas_profil"] = "kesit kartta yazılı değil (MA-01, MA-02, MA-05); iç çubuklar 62 m² rehberindeki düzende (Warren) gösterildi"
        metin["dere"]["pafta"] = f"motorun kart modeli: {len(dere_hat)} saçak hattı"
        metin["inis"]["pafta"] = f"{len(inisler)} iniş (motorun kart modelinden; saçak hattının uçlarında)"
    if CZG and not CAP:                           # BK-116: girintili gövdenin çapraz cumbası; iki vadi hattına ters mahya (yazı çapraz cumbadaki gibi)
        if BIRLESIM:
            raise Desteklenmiyor("çapraz cumba ve `rehber.cati_birlesimi` birlikte; rehberin \"Ters mahya\" adımı birini kurar")
        _cz = next(iter(GC["capraz"].values()))
        _AD2 = {x["ad"]: x for x in adim if "ad" in x}
        _kp = _AD2[f"{kap_ad} ve mahya"]
        _kp["p"] = "Ters mahyadan sonra: " + _kp["p"][:1].lower() + _kp["p"][1:] + SS.vadi_kenari(kap_ad)
        if birlesim and birlesim["duvar"]:        # BK-116: kalkan duvarı damlalığının yazısı (BK-100'deki cümleler)
            _dv2 = birlesim["duvar"]
            _kp["p"] += (f" {_dv2[0]['ad'][:1].upper() + _dv2[0]['ad'][1:]}nın duvarı boyunca Z damlalık takın ({' ve '.join(sorted({yuz[d_['yuz']]['ad'] for d_ in _dv2}))}). "
                         "Üst kolu duvara yaslayın, alt kolu sacın üstüne bindirin. Duvarla damlalığın arasına silikonize mastik sıkın.")
            _kp["rows"] += [I("Z damlalık", birlesim["metin"]["damla_liste"]), I("Silikonize mastik", "duvarla damlalık arasına (listedeki mastikten)")]
        tm = {"ad": "Ters mahya", "t": "Ters mahya",
              "p": ("Kaplamadan önce iki vadi hattına, çapraz cumbanın ana çatıyla birleştiği yere ters mahya döşeyin. İki yüzün suyu ters mahyadan "
                    f"saçağa iner. Ters mahya {'nem bariyerinin' if OSB_VAR else 'aşıkların'} üstünde, kaplamanın altında kalır; "
                    + SS.ters_mahya_kapatir() + SS.ters_mahya(OSB_VAR) + " Vadi hatları çatı tanımından (liste ve kart modeliyle aynı)."),
              "kamera": K([_r(_cz["M"]), 3.4, _r(max(0.0, _cz["bir"] / 2))], 0.55, 0.75, 11, True),
              "rows": [x for x in (LR("Ters mahya (dere içi)"), LR(METAL_TAHTA)) if x]}
        adim.insert(next(i_ for i_, x in enumerate(adim) if x.get("ad") == "Dere ve inişler") + 1, tm)
        metin["tersmahya"] = {"ad": "Ters mahya (dere içi)",
                              "gorev": "iki yüzün kesiştiği iç köşede (vadi hattı) suyu saçağa indirir; kaplama bunun üstünde açıyla kesilir",
                              "liste": ls("Ters mahya (dere içi)"), **SS.tahta_metni(ls(METAL_TAHTA), OSB_VAR, kap_ad)}
    if any(i_.get("direk") for i_ in inisler):       # BK-109: köşeye yakın iniş köşe direğinin hizasında (Lokman, 2 Aralık 2026 17:29:22 UTC); her yolda
        _de = next(x for x in adim if x.get("ad") == "Dere ve inişler")
        _de["p"] = _de["p"].replace(SS.INIS_ESKI, SS.INIS_YENI)
    if RH.get("ek_inis"):
        _de = next(x for x in adim if x.get("ad") == "Dere ve inişler")
        _de["p"] = EKI.adim_metni(_de["p"], inisler, Desteklenmiyor)
        metin["inis"]["pafta"] = EKI.pafta_metni(inisler)
    drop = ([0, 0.3] + [1.4] * N_ODA + ([1.2] if VR or GVK or TPV else []) + [0.6, 1.4, 0.8, 0.5, -0.5, 0, 0.7] + ([0.6] if OSB_VAR else []) + [0.6, 0.6] + ([0.9] if CAP or BIRLESIM or CZG else []) +
            [0.9, 0.6] + ([0.6] if TPV or VPN or VPK else []) + [0])
    for x, dr in zip(adim, drop):
        x["drop"] = dr
    assert len(adim) == N + 1 == len(drop), (len(adim), N, len(drop))
    for st_, sec_ in rehber_adimlari(RH, S).items():             # evin adım seçimleri (BK-97, D-181): bakış açısı ve parçaların arası
        if "kamera" in sec_:
            c_ = sec_["kamera"]
            adim[st_]["kamera"] = K(list(c_["t"]), c_["az"], c_["el"], c_["d"])
        if "aralik" in sec_:
            adim[st_]["aralik"] = sec_["aralik"]
    if RH.get("makas") == "sirayla":            # üretim makasları öteki rehberlerdeki gibi sırayla düşer (BK-97, D-181; Lokman, 29 Kasım 2026
        mk_ = sorted((e for e in EK if e["adim"] == S["makas"]), key=lambda e: e["sira"])   # 09:49:27 UTC); sıra `ek.uretim_makaslari`'ndan:
        if not mk_ or any("sirali" in e for e in mk_):                                     # ana çatı, cumba, kısa ve çapraz, kubbe
            raise Desteklenmiyor("`rehber.makas: \"sirayla\"` yalnız makasları üretim çizimlerinden gelen evde yazılır")
        n_s = sum(1 for m_ in makas if not m_.get("uretim"))   # BK-116 (Lokman, 6 Aralık 2026 10:11:34 UTC: "makasları aynı 63 m² mühürlü
        for i_, e in enumerate(mk_):                            # montaj rehberindeki gibi sırayla getir"): şablon makasları önce, üretim makasları ardından
            e["sira"], e["sirali"] = n_s + i_, True
    genel = [
        {"grp": "Duvar panoları"}, {"pre": ["D-", "I-"], "adlar": []},
        {"grp": "Ekler, köşeler ve veranda"}, {"pre": ["H-", "B-", "V-"], "adlar": ["Çektirme"]},
        {"grp": "Çatı"}, {"pre": ["MA-"], "adlar": ["Yavru makas"]},
        *[x for x in (LR("100'lük saçak omegası"), LR("100'lük duvar omegası"), LR("Baş makas omegası"), LR("Saçak sacı"), LR("Baş makas betopanı"),
                      LR("Baş makas Z'si"), LR("60'lık duvar omegası"), LR("60'lık tavan omegası"), LR("Tavan H'ı"), LR("Tavan beyaz alçıpan"),
                      LR("Tavan yeşil alçıpan"), LR("Aşık"), LR("Çatı şiltesi")) if x],
        *[LR(s["kalem"], s["olcu"]) for s in KAPS],
        *[x for x in (LR(MAH), *((LR("Ters mahya (dere içi)"), LR(METAL_TAHTA)) if CAP or BIRLESIM else ()),
                      *((LR("Kırma mahyası"),) if BIRLESIM else ()), LR("Alın sacı"),
                      LR("Metal dere", "L 4000"), LR("Metal dere inişi aparatı"), LR("Çelik dübel")) if x],
        {"grp": "Kapı ve pencere"}, {"pre": ["K-", "P-"], "adlar": ["PVC"]},
    ]
    # kartı olan ama modelde tek tek yerleşmeyen parçalar (şablon rolü → kart; 62 m²'nin verisinde yok, orada "kart yok")
    kart_bag = {"alt_dis": ALT_KART.get("dış"), "alt_ic": ALT_KART.get("iç"), "omega_sacak": "CK-01", "sacak": "CK-02", "betopan": "BT-01",
                "z": "CK-04", "tomega": "OM-01", "asik": "AS-01", "ckapama": "CK-05", "mahya": "CK-07" if TR_ else "CK-06", "alin": "CK-03", "dere": "DR-01",
                "inis": "DR-02", **({"kaplama": "KP-01"} if SP else {})}
    if KBV:                                       # D-222: trapez sac, ters tavan alçıpanı, cam yünü, betopan artanı, Z damlalık, 100'lük duvar omegası
        kart_bag.update({"alcipan": "AL-01", "alcipan_y": "AL-02", "izo": "IZ-01", "betopan_dolgu": "BT-01", "betopan_uc": "BT-01", "zdamla": "CK-08",
                         "omega_duvar": "OM-02", **({} if SP else {"kaplama": "KP-03"})})
        for e in EK:                              # kubbe çatısının düz duvar kenarındaki Z damlalık (`ek.py`); adı kartın adına dönmez (sahne.js › D.ek)
            if e.get("ad") == "Z damlalık" and not e.get("kod"):
                e["kod"], e["ad_kalir"] = "CK-08", True
    kabuk = {
        "proje": f"{kod} prefabrik", "kisa": kod, "chip": baslik_alani(plan),
        "spec": [f"{fmtc(W)} × {fmtc(DY)} cm", "tek kat prefabrik", f"duvar {fmtc(H)} cm", f"beşik %{fmt(TAN * 100)} · {fmt(EGIM_D, 1)}°", kaplama_txt,
                 (f"{len(VR)} veranda" if VR else "veranda · veranda paneli" if GVK and GVK["panel"] else "gömme veranda" if GVK and not GVK["nis"] and GVK["ad"] == "veranda" else
                  f"{'köşede' if GVK['iki_yan'] else 'gövdede'} {GVK['ad']}" if GVK and not GVK["nis"] else "verandasız") +
                 (" · giriş nişi" if GVK and GVK["nis"] else "")],
        "note": (f"Kaynak: İş Emri {ie.get('is_emri_no')} r{int(ie.get('revizyon', 1)):02d} → motorun planı (pano, açıklık, köşe direği, H, oda, veranda kolon ve "
                 "kirişleri) ve kimlik kartlı modeli (kartlar, H türleri, makas, aşık, iniş ve tavan omegası yerleri); adetler yükleme listesinden. "
                 "Yapım ayrıntıları (pano katmanları, köşe direği, omegalar, saçak ve alın sacı, Z, C kapama, dere, iniş) 62 m² rehberindeki Lokman çizimlerinden; "
                 "bu projede aynı sistem varsayıldı. Motorun modelinde olmayanlar kuraldan yerleştirildi ve kartlarında yazar: yavru makasların yeri, " + ("asma tavanın H’ı ve gözleri, " if ASMA else "") + "kalkan betopanının dizilimi, çatı kaplamasının levhaları."),
    }
    if GIR and not (DUZ or PCU):
        kabuk["spec"][0] = f"girintili, dış ölçü {fmtc(W)} × {fmtc(DY)} cm"
    if TPV:
        kabuk["spec"][5] = "veranda · sundurma paneli"
    if GIR and not CAP:
        kabuk["spec"][3] = (f"beşik %{fmt(TAN * 100)} · {fmt(EGIM_D, 1)}°" if DUZ else f"beşik (ana + {len(cumbalar)} cumba) %{fmt(TAN * 100)} · {fmt(EGIM_D, 1)}°")
        kabuk["note"] = kabuk["note"].replace("kirişleri) ve kimlik kartlı modeli (kartlar, H türleri, makas, aşık, iniş ve tavan omegası yerleri)",
                                              "kirişleri), çatı tanımı (ana çatı ve cumbalar, makas yerleri) ve kimlik kartlı modeli (kartlar, H türleri, aşık, iniş "
                                              "ve tavan omegası yerleri)").replace(
            "yavru makasların yeri, ", "").replace("kalkan betopanının dizilimi, çatı kaplamasının levhaları.",
                                                                                 "kalkan betopanının dizilimi.")
    if CAP:
        kabuk["spec"][3] = f"beşik + çapraz cumba %{fmt(TAN * 100)} · {fmt(EGIM_D, 1)}°"
        kabuk["note"] = kabuk["note"].replace("kirişleri) ve kimlik kartlı modeli (kartlar, H türleri, makas, aşık, iniş ve tavan omegası yerleri)",
                                              "kirişleri), çatı tanımı (ana çatı ve çapraz cumba, makas yerleri, dere hatları) ve kimlik kartlı modeli (kartlar, "
                                              "H türleri, aşık, kaplama, iniş ve tavan omegası yerleri)").replace("yavru makasların yeri, ", "").replace(
            "kalkan betopanının dizilimi, çatı kaplamasının levhaları.",
            "kalkan betopanının dizilimi; yavru makasın uçları derenin 10 cm üstünde biter (gösterim, 62 m² rehberindeki ara makas gibi).")
    # Karkaslı kubbenin çatısı katman katman, kendi adımlarında (BK-95, D-176; `ek._kubbe_catisi`): adım yazıları ve satırları
    _ka, _ks, _km = ([e.pop(k_) for e in EK if k_ in e] for k_ in ("kubbe_asik", "kubbeli_kapama", "kubbe_makas"))
    if any(m_["kesilen_cubuk"] for m_ in _km):                                 # Lokman, 28 Kasım 2026 20:58:49 UTC: makas düz uçlu çıkar, montajcı sahada açılı keser
        _mk = next((x for x in adim if x.get("ad", "").endswith("makasları")), None) or next(x for x in adim if "makasları" in x.get("ad", ""))
        _mk["p"] = "DİKKAT: Kubbe makasının saçak hizasını geçen ucunu spiralle açılı kesin. " + _mk["p"]   # uyarı adımın başında (D-70 madde 13; salonun adımındaki saha kesimi gibi)
    if [e.pop("sacak_kesimi") for e in EK if "sacak_kesimi" in e]:              # BK-99, D-187 (Lokman, 30 Kasım 2026 20:30:49 UTC): veranda makası da
        _mk = next((x for x in adim if x.get("ad", "").endswith("makasları")), None) or next(x for x in adim if "makasları" in x.get("ad", ""))    # "kubbe makaslarındaki gibi" sahada kesilir; uyarı adımın başında
        _kd = "DİKKAT: Kubbe makasının saçak hizasını geçen ucunu spiralle açılı kesin. "
        _mk["p"] = (_kd + "Veranda makasının saçak hizasını geçen ucunu da açıyla düzeltin; sığmazsa kesin. " + _mk["p"][len(_kd):]
                    if _mk["p"].startswith(_kd) else
                    "DİKKAT: Veranda makasının saçak hizasını geçen ucunu açıyla düzeltin; sığmazsa spiralle kesin. " + _mk["p"])
    if _ka:
        _AD = {x["ad"]: x for x in adim if "ad" in x}
        _yuz = len({a["yuz"] for a in _ka})
        # Sıra sayısı yükleme listesinin saydığıyla aynı olmalı (D-28 madde 1). Liste kubbe aşığını Motor'un yüzlerinden sayar
        # (`prefabrik_liste.kubbe_asigi_cm`: saçaktan aralıkla, tepe hariç); rehberin yüzü çatının ucuna kadardır.
        _ls = [math.floor((y_["egik_cm"] - 1e-6) / _ka[0]["aralik_cm"]) + 1 for c_ in LU._kubbe_catilari(plan, ie) for y_ in c_["yuzler"]]
        _rs = [sum(1 for a in _ka if a["yuz"] == k_) for k_ in range(len(_ls))]
        if _rs != _ls or len(_ka) != sum(_ls):
            raise Desteklenmiyor(f"kubbede aşık sırası yüz yüz: rehber {_rs}, yükleme listesi {_ls}")
        _AD["Aşıklar"]["p"] += (f" Kubbenin makaslarının üstüne de aşık vidalayın: {_yuz} yüzde {len(_ka)} sıra. Her yüzde ilk sıra saçakta, "
                                f"sonraki sıra {fmtc(_ka[0]['aralik_cm'])} cm yukarıda.")
        _AD["Aşıklar"]["rows"].append(R(None, "Aşık · kubbe", f"{len(_ka)} sıra", "model"))
        # Sıra (Lokman, 4 Aralık 2026 22:04:10 UTC: "kubbeli kapama önce her zamanki gibi aşığın üstüne geliyor onun üstünede OSB geliyor
        # sonra ziftli membran sonra yaprak desen shingle"): aşık, kubbeli kapama, OSB, membran, shingle. Kapama aşık adımında, aşıklardan
        # sonra takılır; kubbenin membranı ve shingle'ı kaplama adımındadır. 5 Aralık 2026'ya kadar OSB'den sonra kubbe saçak sacı vardı.
        if _ks:
            _AD["Aşıklar"]["p"] += (f" Sonra kubbenin saçağına kubbeli kapama takın: {len(_ks)} yüzde {len(_ks)} parça. "
                                    f"Kapama saçaktaki aşığın üstüne oturur. Saçak altı {fmtc(_ks[0]['sacak_payi_cm'])} cm'dir. "
                                    "Yükleme listesinde bu parçanın adı kubbe saçak sacıdır.")
            _AD["Aşıklar"]["rows"] += [x for x in (R(None, "Kubbeli kapama", f"{len(_ks)} parça", "model"), LR("Kubbe saçak sacı (antrasit)")) if x]
        if OSB_VAR:
            _AD["OSB ve nem bariyeri"]["p"] += (" Kubbede OSB'yi aşıkların ve kubbeli kapamanın üstüne vidalayın. Kubbenin bitüm izolasyonu kaplama adımında sürülür."
                                                if _ks else " Kubbenin aşıklarının üstüne de OSB vidalayın. Kubbenin bitüm izolasyonu kaplama adımında sürülür.")
            _AD["OSB ve nem bariyeri"]["rows"] += [x for x in (LR("Kubbe OSB 11 mm"),) if x]
        _kp = next(x for x in adim if x.get("ad", "").endswith(" ve mahya"))
        if not OSB_VAR:                             # BK-116: trapez sac çatılı evde kubbenin OSB'si de bu adımda
            _kp["p"] += (" Kubbede önce OSB'yi aşıkların ve kubbeli kapamanın üstüne vidalayın." if _ks else " Kubbede önce aşıkların üstüne OSB vidalayın.")
            _kp["rows"] += [x for x in (LR("Kubbe OSB 11 mm"),) if x]
            _kp["p"] += " Sonra OSB'nin üstüne fırçayla siyah bitüm izolasyon sürün. Sonra kubbeyi yaprak shingle ile kaplayın."
        else:
            _kp["p"] += " Kubbede önce OSB'nin üstüne fırçayla siyah bitüm izolasyon sürün. Sonra kubbeyi yaprak shingle ile kaplayın."
        _kp["rows"] += [x for x in (LR("Kubbe üstü membran"), LR("Kubbe antrasit shingle")) if x]
    if RH.get("panel_kenar_saci") == "sundurma_saclari":   # BK-116 (Lokman, 8 Aralık 2026 09:48:37 kart, 09:50:25 ve 09:50:43 UTC): veranda panelinde sacın bittiği,
        # derenin konduğu kenara sundurma sıfır saçak; hadvenin geldiği yan kenara sundurma yan kapama. Kesit Lokman'ın yüklediği boyalı sac malzeme çiziminden (cm).
        for su_ in sundurma:
            # Ön kenardaki sac "Panel sıfır saçak sacı" (Lokman, 8 Aralık 2026 10:32:33 UTC: "panel için sıfır saçık sacı diye yeni bir isimle şekillendir"):
            # üst kanat 70, içe basamak 20, tırnak 20 mm; alnın boyu panelden ve omegadan çıkar. Yan kapamada alt basamak çizilmez (yan kirişe denk gelir).
            su_["kenar"] = {"basamak": False, "sifir": [7.0, 2.0, 2.0], "sifir_ad": "Panel sıfır saçak sacı",
                            "yan": [11.0, 17.0, 2.0, 2.0, 2.1], "yan_ad": "Sundurma yan kapama",
                            "yan_kesit": "üst kanat 110 mm (ucunda 30 mm eğik kıvrım ve 10 mm dudak) · alın 170 mm · altta 20 mm basamak ve 20 mm damlalık ucu"}
    return {
        **({"d212": True} if D212 else {}),
        **({"ic_kapi_lamba": True} if LMB else {}),
        **({"vadi_tepesi": RH["vadi_tepesi"]} if RH.get("vadi_tepesi") else {}),
        **({"bmk": True} if BMK else {}),
        **({"soa": True} if SOA else {}),
        **({"okt": True} if OKT else {}), **({"auc": True} if AUC else {}),
        **({"ic_kirisler": IC_KIRIS} if IC_KIRIS else {}),
        "kod": kod, "dis": [W, DY], "h": H, "N": N, "S": S, "zemin": [-12, W + 12, min([0] + [v["rect"][1] for v in VR] + [r[1] for r in VR_Z]) - 12, max([DY] + [v["rect"][3] for v in VR] + [r[3] for r in VR_Z]) + 12],
        "renk": {"pvc": 0xF1F1EE} if pvc_beyaz else {}, "R": RF, "sacak": sacak, "kalkan": kalkan, "yuz": yuz, "asik": {"yuzler": asik}, "kaplama": dict(kaplama, **({"osb": {"kal": 1.1, "nem": 0.05}} if OSB_VAR else {})), "ek": EK,
        "izo": izo, "tavan": tavan, "verandalar": verandalar, "rooms": rooms, "panels": panels, "posts": posts, "ceku": ceku, "hs": hs, "alt": alt, "alt_m": alt_m,
        "omega_duvar": omega_duvar, "makas": makas, "omega": omega, "dere": {"hatlar": dere_hat, "inisler": inisler}, **({"dere_alin_onu": True} if RH.get("kose_deresi") == "alin_onunde" else {}), **({"alin_surekli": True} if RH.get("alin_kosesi") == "surekli" else {}), "doors": doors, "cards": cards,
        "pencere": pencere, "metin": metin, "adimlar": adim, "kart_bag": kart_bag, "genel": genel, "cati_adim": list(range(S["makas"], S["alin"] + 1)) + ([S["sundurma"]] if TPV or VPN or VPK else []),
        "sundurma": sundurma, **({"asik_c": ASIK_C} if ASIK_C else {}), **({"birlesim": birlesim} if birlesim else {}),
        "rozet": f"{fmtc(W)} × {fmtc(DY)} · {baslik_alani(plan).split(' · ')[0]}", "kabuk": kabuk,   # D-95: brüt
    }


def kiyas(kart: Path, kart_kodu: str, L: list[dict]) -> list[dict]:
    """Kart başına adet: kimlik kartlı model ve yükleme listesi. Kartın listedeki adı `liste.satirlar`'ın ilkidir (listedeki ek yazı,
    ör. "(SAĞ)" ya da " · ana çatı", eşlemeyi bozmaz; pencereli panonun üst paneli gibi ikinci satırlar sayılmaz). Aynı liste satırına
    giden kartlar (H türleri, pencere ölçüleri) birlikte kıyaslanır: listedeki adet grubun ilk kartında, notta grup yazar. Yalnız
    yerleşen adetle sayılan kartlarda fark işaretlenir; boyla, alanla ya da türevle alınanlarda listedeki adet stok ya da paket sayısıdır."""
    SAYIM = json.loads((kart / f"{kart_kodu}_kart_sayim.json").read_text(encoding="utf-8"))
    KT = {k["kod"]: k for k in json.loads((KOK / "kurallar" / "urun" / "kartlar.json").read_text(encoding="utf-8"))["kartlar"]}

    def tutar(x, ad):
        return x["kalem"] == ad or x["kalem"].startswith(ad + " (") or x["kalem"].startswith(ad + " ·")

    def satir_adi(kod):
        """BK-163 (D-273): dış H'yi iki satır yazan listede kartın kendi satırı (`ayri_satir`); öteki listede `satirlar`'ın ilki."""
        kl = KT.get(kod, {}).get("liste") or {}
        return kl["ayri_satir"] if any(x["kalem"] == kl.get("ayri_satir") for x in L) else (kl.get("satirlar") or [None])[0] or kod
    grup = defaultdict(list)
    for k in SAYIM["kartlar"]:
        grup[satir_adi(k["kod"])].append(k)
    out = []
    for ad, g in grup.items():
        satir = [x for x in L if tutar(x, ad)]
        liste = sum(x["adet"] or 0 for x in satir) if satir else None
        model = sum(k.get("sabit", k["adet"]) for k in g)
        for i, k in enumerate(g):
            yol = KT.get(k["kod"], {}).get("sayim")
            m = k.get("sabit", k["adet"])
            if not satir:
                notu = "listede satırı yok"
            elif yol in ("boy_kesim", "metre"):
                notu = f"boyla alınır: modelde {m} parça" + (f", {fmt(k['metre'], 2)} m" if k.get("metre") else "") + "; listede stok boyu adedi"
            elif yol == "alan" and ((SAYIM.get("kesim_plani") or {}).get(k["kod"]) or {}).get("stok") is not None:
                kp = SAYIM["kesim_plani"][k["kod"]]          # İE-15 K5b: alan kartının kesim stoğu (levha); kartın adedi göz ya da şerit sayısı
                notu = (f"alanla alınır: kesim planında {kp['stok']} levha" + (f", {kp['paket']} paket" if kp.get("paket") else "") +
                        f" (modelde {m} parça); listede levha adedi")
                m = kp["stok"]
            elif yol == "alan":
                notu = "alanla alınır (levha modelde yerleşmez); listede levha adedi"
            elif yol == "turev":
                notu = "başka kartın adedinden; listede metre"
            elif len(g) > 1:
                notu = f"{' + '.join(x['kod'] for x in g)} birlikte: modelde {model}, listede {liste}" if i == 0 else f"listedeki adet {g[0]['kod']} satırında"
            else:
                notu = ""
            out.append({"kod": k["kod"], "ad": k["ad"], "model": m, "liste": liste if i == 0 else None, "not": notu,
                        "fark": i == 0 and liste is not None and yol in ("yerlesen_adet", "sabit_paket") and liste != model})
    return sorted(out, key=lambda r: r["kod"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("is_emri", type=Path)
    ap.add_argument("kart", type=Path)
    ap.add_argument("kart_kodu")
    ap.add_argument("liste", type=Path)
    ap.add_argument("cikti", type=Path)
    ap.add_argument("--kod", default=None, help="rehberde görünen kod (varsayılan: kart kodu)")
    a = ap.parse_args(argv)
    d = kur(json.loads(a.is_emri.read_text(encoding="utf-8")), a.kart, a.kart_kodu,
            json.loads(a.liste.read_text(encoding="utf-8"))["satirlar"], a.kod or a.kart_kodu)
    a.cikti.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(a.cikti, "adım", d["N"], "oda", len(d["rooms"]), "pano", len(d["panels"]), "H", len(d["hs"]), "makas", len(d["makas"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
