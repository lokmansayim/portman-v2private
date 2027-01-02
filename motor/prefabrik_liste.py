"""BK-12 PR-2 · Prefabrik pano evinin yükleme listesi (İE-11 M6): İş Emri ya da paftadan okunmuş geometri → liste JSON + Excel.

    python -m motor.prefabrik_liste <İş Emri.json> <çıktı klasörü> [--pafta <pafta_katmani.json>]
    python -m motor.prefabrik_liste --yapi <yapi_pafta.json> <çıktı klasörü> [--pafta <pafta_katmani.json>]

Kör test serisinin üreteci 7.3'ten gelir (13 Ekim 2026; `ie-11-pr2-kor-test` dalında `deneme/2026-10-13_kor_test_seri/yukleme_listesi.py`;
kural harfleri H1…R6 o dosyanın sürüm geçmişindedir ve satırların dayanak notlarında kalır). Kodun içindeki sabitler kural kitabına taşındı:
prefabriğe özgü ya da kitaptan farklı kurallar `kurallar/liste/prefabrik.json`'da (farklar orada `kitapla_farkli`'da beyanlı); kitapla aynı değerler
(parça boyları ve bindirmeler, levha alanları, kalınlıkları ve zayiatlar, aşık, şilte, kaplama, baş makas Z'si, dere kelepçesi, iniş, vida, elektrik,
boya ve tesisat değerleri) kural kitabının `prefabrik.json › kitap_seti`'nde sabitlenmiş setinden (`kurallar/liste/setler/`), iç duvar kalınlığı
`kurallar/model/duvar_tipleri.json`'dan okunur. Kitabın her kuralı üç yerden birindedir: okunur, `kitapla_farkli`'da ya da
`kitaptan_okunmayan`'dadır. Hiçbir adet elle yazılmaz; formül ve ölçü yazıları da kuraldan üretilir ki kural değişince adetle çelişmesin. Yalnız ürün adının ya da sabit sipariş boyunun parçası olan ölçüler (iç çektirme U'su 2440, pencere U'su 2500, kapı, kubbe
takımı, latalar, H'lar) yazıdır; levha ölçüsü kuraldaki levha alanıyla denetlenir (`levha`). LLM yok, ağ yok.

Geometri iki yoldan gelir; ikisi aynı ara yapıya (`N`) çevrilir:
  - **Motor kipi** (İş Emri): pano Motor'unun planı (`geometry.kur`).
  - **Pafta kipi** (`--yapi`): Motor'un çizemediği projelerde pano geometrisi montaj paftasından okunmuş hali (Lokman, 13 Ekim 11:45).
Üç sütun: **adet** (varsayılan), **pafta** (o projenin paftasından okunan adet; `--pafta`), **aday** (karar bekleyen ya da öteki uygulama).
Varsayılan uygulama Portatifev şablonu (Lokman, 13 Ekim 11:45 ve 14:42); ikinci şablonun (Şablon B, Kasım 2025, PK-02) farklı yaptığı
kalemler aday sütunundadır.

7.3'ten bilinen farklar (BK-12 PR-2; Lokman'ın 18 Ekim 19:22 kararları): orta iniş uzunluğa bağlı (Lokman, 13 Ekim 15:10), eşik kural kitabının
9 m'si (`prefabrik.json › inis_orta`); 7.3'ün "her saçak hattına bir orta iniş" kuralı (R3) aday sütununda. Kural kitabıyla farklı on yedi kalemde
kitap geçer: çatı kaplamasının kapatması ve panel boyu, sandviç ve tek kat panel kapaması, trapez sac mahyası, veranda tavanı, pencere alıcıya aitken
vida ve mastik, metal tahta (ters mahyanın kenarı), müdahale kapağı, NYM kablo, buat kasa, alçıpan vidasının levhaları, silikonize mastik, dayson, çatı panelli
çatının kenarları ve duvar dibi (bu on yedi kalemde 7.3'ün değeri ya da yöntemi, kaldığı yerde aday sütununda).

PK-07 hedef örnekle düzeltmeler (BK-12 PR-2c; Lokman, 20 Ekim 15:27 ve 19:45–19:50): PVC betopan H'ı her evde 7 (baş makaslarda
betopanların birleşim yerlerine konur, tavanla bağı yok; Portatifev listelerindeki gibi Depo grubunda), profil vidalama aparatı yazılmaz. Kaynağı tek bir listeye dayanan kurallar `kurallar/liste/prefabrik_isaret.json`'da işaretli; satırlarının dayanağı
"Tek kaynak (zayıf)", Excel'de satır renkli. Metreyle sayılan satırların birimi m; formül yazılarında ondalık virgül.

T76 denemesinin cevapları (BK-12 PR-2d; Lokman, 20 Ekim 20:45 ve kart 20:59): 100'lük alt çerçeve dış duvarların altına (veranda sayılmaz; Motor
kipinde kapalı kısmın dış sınırı), 100'lük iç duvar varsa onların altına da; trapez çatıda panel kapaması yazılmaz; satır yazılarında "kalkan"
yerine "baş makas".

Çatı kaplamasının standardı (D-74; Lokman, 10 Kasım 2026 04:58, "Trapez Sac bizim Prefabrik evlerde Standardımız"): İş Emri çatı kaplamasını
yazmazsa trapez sac (`prefabrik.json › baz_cati_kaplamasi`, `cati_kaplamasi_yazisi`); kitabın tek kat paneli çeliğin standardıdır.

Elektrik oda kuralı (BK-12 PR-2f; Lokman, 18 Ekim 19:52, kartlar 19 Ekim 16:50 ve 22 Ekim 11:09–11:10): paftada elektrik sayımı yoksa noktalar
odalardan sayılır (`elektrik_oda`): oda başına 2 tekli priz, 1 tekli anahtar, 1 duy; açık mahale 2 glop, 1 çiftli anahtar; 15 m²'yi geçen her
15 m²'ye bir takım daha (yukarı); banyo, WC, mutfak ve hol kitabın sayılarıyla (ıslak hacimler banyo, koridor hol gibi); mutfağı ayrı mahal
olmayan evde salona yalnız tezgahın 4 tekli prizi (açık mutfak; Lokman, 23 Ekim 03:57); uydu prizi her evde 1. Sayım varsa sayım geçer, kuralın sonucu aday sütununda. Zil her
evde kitabın 1'i.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
KURAL_YOLU = KOK / "kurallar" / "liste" / "prefabrik.json"
DUVAR_TIPLERI = KOK / "kurallar" / "model" / "duvar_tipleri.json"
ISARET_YOLU = KOK / "kurallar" / "liste" / "prefabrik_isaret.json"
TEK_KAYNAK = "Tek kaynak (zayıf)"
ISARETLI = ("pencere_u_h_gecen", "omega_kapak")   # satırı `zayif(...)` ile yazılan kurallar (BK-12 PR-2c)

SURUM = "1.23 (22 Kasım 2026; D-144, BK-69, Lokman 22 Kasım 05:08 \"evet 1 adet sayılsın\": açık mahalin tek eğimli panel çatısında (69, 70, 71 m²) veranda başına 1 hafif çelik çatı paneli; önce adetsiz \"Kural yok\" satırıydı; 1.22, 20 Kasım 2026; D-133, BK-61, Lokman kart 20:02:05 \"Yalnız damlalık\": teras panelinin (sundurma paneli dahil) duvar kenarında yalnız damlalık (D-57), özel mahya (geniş) yazılmaz; 1.21, 20 Kasım 2026; D-130, BK-60, Lokman kart 19 Kasım 21:43:35 \"Her açık kenara kiriş\": verandada aynı yöndeki ikinci açık kenar da (U veranda) kendi kirişini alır, boyu mahalin o kenarından (dış ölçü − 10; iki ucunda kolon varsa − 2 × 10); yönde tek açık kenar aynen; ara kolonlu kenar D-129 gibi parça parça; 1.20, 19 Kasım 2026; D-129, BK-59, Lokman kartları 21:39:45 \"Eskizdeki gibi, yüzden yüze\" ve 21:45:21 \"Ara kolonlu her eve\": gövdedeki verandanın açık kenarında ara kolon varsa kiriş ara kolonlarda bölünür, her parça kolonun yüzünden yüzüne; ara kolonsuz kenar aynen; D-131 (kart 21:59:00 \"Eskizdeki gibi\"): dörtomuzun duvarsız ucunda ilk ana makas gövdenin duvarında, kısa makaslar karşı uç duvarının eklerinde; 1.19, 19 Kasım 2026; D-126, BK-57, Lokman 19 Kasım 19:00:47 (kart \"Evet, çatı şiltesi çıksın\"): İş Emri çatı izolasyonunu alıcıya ait yazarsa (izocam, şilte, çatı izolasyonu) çatı şiltesi satırı 0 ve \"alıcıya ait\"; yazmayan İş Emri aynen; 1.18, 16 Kasım 2026; D-122, BK-51, Lokman 16 Kasım 21:35:12 ve 21:34:48: şase pul listeden çıktı (çelik dübel aynen); özel pencere karkasının adı \"Pencere kör kasası (EN×BOY)\", ölçü ve adet aynı; 1.17, 10 Kasım 2026; D-74, Lokman 10 Kasım 04:58: prefabrikte çatı kaplamasının standardı trapez sac; İş Emri çatı kaplamasını yazmazsa liste trapez sac ve trapez sac mahyası (L 1000) yazar, önce tek kat panel ve metal kiremit mahyası yazıyordu; yazılı kaplama aynen; 1.16, 6 Kasım 2026; İE-33: iki uçlu (dörtomuz) kırmanın çatı satırları (AP-01; Lokman çizimi 6 Kasım 21:23'te onayladı; makas planı paftadan: ana makaslar mahyaya dik, kesintisiz saçak duvarının pano eklemlerinde, uç duvardan en az bir pano içeride; kırma uçlarında kısa makaslar uç duvarın pano eklemlerinde ve kırma noktalarında; köşelerde çapraz makas; kırma uçlarının altındaki gözler çatı paneli); iki ucu kırmada liste artık yazılır; paftanın dışında kalanda (mahya y boyunca, girintili gövde, taşan veranda, paftadan geniş makas aralığı) yazılmaz; 1.15, 6 Kasım 2026; D-61, Lokman 5 Kasım 22:49 (TK-04 kartı \"Öneriyle düzelt\"): çıkıntısız çapraz cumbanın kısa makası boyu çatı tanımından (\"Yavru makas · cumba\" iki satır, adet aynı); cumba ile ana çatının köşesinde iki dere tek inişte (`ana_makas: cumba_makasindan`); iki ucu kolonlu açık kenarın kirişi kolon yüzünden yüzüne (− 2 × 10; M-05, Lokman 6 Kasım 07:56); 1.14, 6 Kasım 2026; İE-29 PR-2, main'in 1.12 (İE-28) ve 1.13 (İE-30) sürümünün üstüne: D-54 madde 2 (Lokman 5 Kasım 10:41, 12:05): kubbeli İş Emri'nde kitabın kubbe takımı (R6) kubbe başına; kubbenin panoları (yan 79, ön 125,5; 203 boyunda) karkaslı özel pencere panosu, tabanı pano değil ve iki ucunda H yok; kubbenin üç yüzüne standart aşık, kubbe duvarlarına saçak omegası; kubbesiz evin listesi aynen; İE-29 PR-2: girintili gövdede iki saçak duvarının ortak pano eki her zaman makas alır (AP-12 paftası: ana çatıda 13 makas; öteki evlerin makas yeri aynı); İE-29: tek uçlu kırmanın çatı satırları (AP-27; makas planı paftadan: ana makas mahyaya paralel, saçak bantlarında kısa makas, kırma köşesinde çapraz ve köşe kısa makası; kaplama kitabın kırma çatı dizilimiyle); 1.13, 5 Kasım 2026; İE-30, D-52 (M-12, Lokman 5 Kasım 10:17): teras panelli verandanın kolonu dış kirişin altına kadar (Motor), yan kiriş yok, yalnız dış kiriş (D-56, Lokman 10:48), teras panelinde damlalık L 2800, terasların genişliği ÷ 2,8 (D-57, Lokman 11:02), teras başına bir panel (8 cm C, 80 × 0,8), komple cam PVC kapı ayrı satır (900 × 2100); 1.12, 4 Kasım 2026; İE-28, Lokman 4 Kasım 04:35 (D-46): karkaslı kaplama duvar panosu İş Emri'nden (paftadaki tek parça pano), içindeki pencereye üst ve alt panel ile özel pencere karkası yok; 1.11, 4 Kasım 2026; D-50, Lokman 4 Kasım 20:49–21:20 (M-11): trapez sac standart 100 cm kapatır, mahya sacın kapattığı kadar kapatır (L 1000, ÷ 1, bindirme yok); İş Emri'nin çatı kaplaması başka kapatma yazıyorsa o; trapez sac satırında `kapatma_m` (D-51, fiyat m²'den); 1.10, 3 Kasım 2026: İE-27, Lokman 3 Kasım 09:52 (D-45): 3'lü H dış duvarda da (iç duvarın T'si pano ekleminde); çektirme U'su 60 yerinden (eklemsiz T, dış köşe, serbest uç); köşe direği tipsiz (özel köşe 100'lük köşeye katılır); mahya bandı mahya boyundan; temiz su ıslak hacim başına; trapez vida 5,5 × 25 aşık ve omegadan; 1.9, 30 Ekim: K5b TK-01 kıyası (CIO onayı 30 Ekim 14:20): aşık sırası beşikte karar C (Lokman 24 Ekim); baş makas betopanı ve Z'si taşan verandanın kirişli kalkanında da (D-32 madde 2); 1.8, 30 Ekim: asma dizme tavanda da 100'lük iç duvarın üstü 100'lük duvar omegası, ayrı satır yok (Lokman 30 Ekim 07:04, D-32 ek); 1.7, 29 Ekim: baş makas omegası saçak ucundan saçak ucuna, taşan verandanın dış kirişindeki dahil (Lokman 29 Ekim 13:12, D-32); 1.6, 28 Ekim: vitrifiye banyo başına (İE-13 PR-2; Lokman onayı 28 Ekim, PR-3); nişin ağzındaki kiriş (BK-14 ek); taşan verandanın dış kirişi kolonun dış yüzünden dış yüzüne (Lokman, kart 28 Ekim); 1.5, 22 Ekim: kör test üreteci 7.3, kurallar kural kitabında; orta iniş 9 m, kitapla farklı on yedi kalemde kitap; PK-07 hedef örnek; T76 cevapları; 100'lük duvar omegası kirişlerin de üstünde; elektrik oda kuralı)"
GRUPLAR = {"1001": "Panel", "1002": "Metal aksam", "1003": "Kapı ve pencere", "1004": "Tavan", "1005": "Makas", "1006": "Çatı",
           "1007": "Elektrik", "1008": "Vida", "1009": "Depo", "1010": "Sıhhi tesisat", "1011": "Dere", "1012": "Boya"}
TAVAN = lambda x: int(math.ceil(x - 1e-9))
CEPHE_YAZISI = {"on": "ön", "arka": "arka", "sol": "sol", "sag": "sağ"}   # BK-150 (D-258): fugalı cephenin satır yazısındaki adı
# BK-150 (D-258): listede fuganın tek cepheye sınırı; kural satırı (`kurallar/prefabrik/liste_fugasi.json`)
LISTE_FUGASI = json.loads((Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik" / "liste_fugasi.json").read_text(encoding="utf-8"))["deger"]
# BK-155 (D-264): alıcıya ait çatı kaplaması ve tavan alçıpanı; kural satırı (`kurallar/prefabrik/alici_ait_liste.json`)
ALICI_AIT_LISTE = json.loads((Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik" / "alici_ait_liste.json").read_text(encoding="utf-8"))["deger"]


def aciklama_fugali(ozellikler: dict | None) -> bool:
    """İş Emri'nin Açıklama'sı fugalı cephe yazıyor mu (O1; liste ve `model_motor` aynı yerden okur)."""
    a = next((_kucuk(v) for k, v in (ozellikler or {}).items() if _kucuk(k) == "açıklama"), "")
    return "fugalı" in a or "fugali" in a
ASAGI = lambda x: int(math.floor(x + 1e-9))
MOD = 125.5                                                     # pano modülü (`geometry.MOD`); kural değil, sistemin ızgarası
IKI_YUZ = ("besik", "kirma")                                    # iki eğimli yüzü ve mahyası olan çatı (İE-29: tek uçlu kırma da)


def kurallari_oku(yol: Path | str | None = None) -> dict:
    """Prefabrik kuralları (`prefabrik.json`), kural kitabının o dosyada sabitlenmiş seti (`kitap_seti`, `kurallar/liste/setler/` altında;
    `PORTMAN_KURALLAR` bu listeyi etkilemez: kitapta çelik için yapılan bir değişiklik prefabrik listeyi sessizce değiştirmesin) ve duvar
    tipleri (`kurallar/model/duvar_tipleri.json`; iç duvarı olmayan planda iç duvar kalınlığı). Kaynağı tek listeye dayanan kuralların işaretleri
    `prefabrik_isaret.json › isaretler`'den (`prefabrik_isaret`; BK-12 PR-2c): her ad `prefabrik.json`'da bir kural ve adlar üretecin işaretli
    satırlarıyla (`ISARETLI`) aynı olmalı. İşaret eklemek ya da kaldırmak o satırın `zayif(...)` çağrısıyla birlikte yapılır; yalnız biri
    değişirse kurallar okunmaz (işaret sessizce yok sayılmasın, geometri hakemi PR-2c)."""
    p = json.loads(Path(yol or KURAL_YOLU).read_text(encoding="utf-8"))
    kitap = KOK / "kurallar" / "liste" / p["kitap_seti"]
    isaret = json.loads(ISARET_YOLU.read_text(encoding="utf-8"))["isaretler"]
    if set(isaret) - set(p["kurallar"]):
        raise ValueError(f"prefabrik_isaret.json: {sorted(set(isaret) - set(p['kurallar']))} prefabrik.json'da kural değil")
    if set(isaret) != set(ISARETLI):
        raise ValueError(f"prefabrik_isaret.json: işaretler {sorted(isaret)} üretecin işaretli satırlarıyla {sorted(ISARETLI)} aynı değil "
                         "(işaret, satırın `zayif(...)` çağrısıyla birlikte eklenir ya da kalkar)")
    return {"prefabrik": p, "ortak": json.loads(kitap.read_text(encoding="utf-8")), "duvar_tipleri": json.loads(DUVAR_TIPLERI.read_text(encoding="utf-8")),
            "prefabrik_isaret": isaret}


def _ortak(k: dict, *yol):
    v = k
    for a in yol:
        v = v[a]
        if isinstance(v, dict) and "deger" in v:
            v = v["deger"]
    return v


STANDART_PANO_CM = 250   # prefabrik standart pano yüksekliği (D-14; `duvar_tipleri.json` › PE-DIS-100 › pano › yukseklik_cm[0])


def _dt(k: dict, *yol):
    v = k
    for a in yol:
        v = v[a]
    return v


def _pr(k: dict, yol: str):
    a, *alt = yol.split(".")
    v = k["kurallar"][a]["deger"]
    for b in alt:
        v = v[b]
    return v


def _isaret(k: dict, kural: str) -> str:
    """Kaynağı zayıf kuralın işareti (`prefabrik_isaret.json`; CIO notu 5, BK-12 PR-2c). Yalnız `tek_kaynak` geçer; başka bir değer listeyi
    durdurur (işaret sessizce düşmesin). İşaret yalnız o kuralın satırı yazılırken okunur."""
    v = k[kural]
    if v != "tek_kaynak":
        raise ValueError(f"prefabrik_isaret.json: {kural} işareti {v!r} tanınmıyor (yalnız 'tek_kaynak')")
    return v


def siparis(cm: float, k: dict) -> int:
    """Pano sipariş boyu (PK-01 dersi 2, Portatifev): net boy − 2,5 mm, 5 mm'ye aşağı. PK-01'de 50 / 50; PK-02'de 39 → 390, 31 → 310.
    Modül katı (n × 125,5) panoda n × 1250 (J1; PK-03: 251 → 2500)."""
    s = _pr(k, "siparis_boyu")
    n = round(cm / MOD)
    if n >= 1 and abs(cm - n * MOD) < s["modul_tolerans_cm"]:
        return s["modul_siparis_mm"] * n
    return int(math.floor((cm * 10 - s["kesinti_mm"]) / s["yuvarlama_mm"] + 1e-6) * s["yuvarlama_mm"])


def mm(cm: float) -> str:
    v = round(cm * 10, 1)
    return f"{v:g}".replace(".", ",")


def sy(x: float) -> str:
    """Kuraldan gelen sayının formül ve ölçü yazısı (Türkçe ondalık): 2.3 → "2,3", 3.75 → "3,75". Yazılar kuraldan üretilir ki kural
    değişince adetle çelişmesin (geometri hakemi, BK-12 PR-2)."""
    return f"{round(x, 4):g}".replace(".", ",")


def od(x: float, b: int = 2) -> str:
    """Geometriden gelen sayının formül yazısı (Türkçe ondalık, sabit basamak): 112.917 → "112,92" (CIO notu 6, BK-12 PR-2c)."""
    return f"{x:.{b}f}".replace(".", ",")


def mm_m(m: float) -> str:
    """Metre → mm (parça boyu yazısı): 2.5 → "2500"."""
    return f"{round(m * 1000)}"


def ye(n: int) -> str:
    """Sayının yönelme hâli (yuvarlama yazısı): 100 → "100'e", 250 → "250'ye", 10 → "10'a"."""
    if n % 1000 == 0 or n % 100 == 0:
        ek = "e"                                                # bin, yüz
    elif n % 10 == 0:
        ek = {1: "a", 2: "ye", 3: "a", 4: "a", 5: "ye", 6: "a", 7: "e", 8: "e", 9: "a"}[(n // 10) % 10]
    else:
        ek = {1: "e", 2: "ye", 3: "e", 4: "e", 5: "e", 6: "ya", 7: "ye", 8: "e", 9: "a"}[n % 10]
    return f"{n}'{ek}"


def levha(olcu: str, alan_m2: float) -> str:
    """Levha ölçüsü yazısı (son iki sayı en × boy, mm). Alan kural kitabından gelir, ölçü ürünün adıdır; biri değişip öteki değişmezse
    adet ile ölçü çelişirdi, o yüzden çelişince liste üretilmez."""
    en, boy = (float(x) for x in olcu.split(" × ")[-2:])
    if abs(en * boy / 1e6 - alan_m2) > 1e-3:
        raise ValueError(f"levha ölçüsü {olcu} kuraldaki levha alanıyla ({alan_m2} m²) çelişiyor")
    return olcu


def pencere_olcusu(olcu: str) -> tuple[int, int]:
    en, boy = olcu.lower().replace("/", "x").split("x")
    return int(float(en)), int(float(boy))


# ── geometri: Motor kipi ────────────────────────────────────────────────────────
def ic_duvar_kalinligi_mm(N: dict, kurallar: dict) -> int:
    """İç duvar kalınlığı (mm): iç panoların en sık kalınlığı; iç duvarsız evde kural kitabındaki `PE-IC-60` anma kalınlığı. Satır adları
    bundan (6.1: iç duvar 100 mm olabilir, PK-07); montaj rehberi de buradan okur (İE-18 R1 ek 4, D-28 madde 1)."""
    ic = [p["kal_mm"] for p in N["panolar"] if p["duvar"] == "ic"]
    return Counter(ic).most_common(1)[0][0] if ic else _dt(kurallar["duvar_tipleri"], "tipler", "PE-IC-60", "anma_mm")


def dis_duvar_kalinligi_mm(N: dict, kurallar: dict) -> int:
    """Dış duvar kalınlığı (mm): dış panoların en sık kalınlığı; dış duvarsız girdide 100 (standart dış duvar, `PE-DIS-100`; eski adlar aynen).
    160 / 100 müşteri seçeneğinde (D-12, `yapi.duvar_kalinligi_cm` {dis 16}) 160: dış duvarın profilleri de 160'lık (BK-25, D-60)."""
    dis = [p["kal_mm"] for p in N["panolar"] if p["duvar"] == "dis"]
    return Counter(dis).most_common(1)[0][0] if dis else 100


def silte_alici(alici: list[str]) -> bool:
    """D-126 (BK-57; Lokman 19 Kasım 2026 19:00:47, TK-08 kartı "Evet, çatı şiltesi çıksın"): İş Emri'nin `alici_ait.kalemler`'inde
    çatı izolasyonu alıcıya aitse (izocam, şilte, çatı izolasyonu/yalıtımı) çatı şiltesi satırı 0 yazılır. Kalemler küçük harfle gelir."""
    return any("izocam" in x or "şilte" in x or "silte" in x or ("çatı" in x and ("izolasyon" in x or "yalıtım" in x)) for x in alici)


def alici_kalemi(alici: list[str], konu: str) -> bool:
    """D-264 (BK-155; Lokman 19 Aralık 2026 18:00:29 UTC, kart "Tablodaki gibi düşsün"): İş Emri'nin `alici_ait.kalemler`'i `konu`yu
    (`cati_kaplamasi`, `tavan_alcipani`) yazıyor mu. Tanıma kelimeleri kural satırından (`alici_ait_liste.json › tanima`): kalemde bir
    gruptaki bütün kelimeler geçerse tanınır. Kalemler küçük harfle gelir."""
    return any(all(w in x for w in grup) for x in alici for grup in ALICI_AIT_LISTE[konu]["tanima"])


def kor_kasa_adi(en: int, boy: int, kal_adi: str = "100'lük") -> str:
    """Pencere kör kasasının satır adı (D-122 madde 2, BK-51; Lokman 16 Kasım 2026 21:34:48: "bunları listede bizim mühendis yanlış yazmış
    … bunu gerçek isim PENCERE KÖR KASASI"; 45. hafta fiyat listesinde "PENCERE KÖR KASA Takım 120/120"). Önce "Özel pencere karkası
    (EN×BOY) (100'lük çektirme U'su + 100'lük H geçen)" yazıyordu. Standart dış 100'lükte kalınlık yazılmaz; 160'lık duvarda sonda."""
    return f"Pencere kör kasası ({en}×{boy})" + ("" if kal_adi == "100'lük" else f" ({kal_adi})")


def kalinlik_adi(kal_mm: int) -> str:
    """Satır adındaki kalınlık: 100 mm ve üstü "100'lük", altı "60'lık" (6.1, PK-07); 160 mm "160'lık" (BK-25, D-60: 160 / 100 seçeneğinin
    dış duvarı; önce "100'lük" yazıyordu)."""
    if kal_mm == 160:
        return "160'lık"
    return "100'lük" if kal_mm >= 100 else "60'lık"


def bina_brut_cm2(plan) -> float:
    """Brüt (cm²): yükleme listesindeki `bina_m2` ve ön onay antedindeki brüt m²'nin tek kaynağı (D-49 madde 2; D-28 madde 1: aynı sayıyı
    iki kod üretmez, `dxf_out.alan_yazisi` bunu okur). Gövde, veranda ve dikmelerin dış kutusu; taşan verandada gövde kutusu + veranda
    (BK-14, dış kutunun boş köşeleri sayılmaz); girintili gövdede gövdenin dış çizgisi (İE-24)."""
    from . import geometry as G
    from shapely.geometry import box
    from shapely.ops import unary_union
    g = unary_union([plan.footprint()] + [m.poly for m in plan.mahaller.values() if m.poly is not None] + [box(*r) for r in plan.dikmeler])
    bx0, by0, bx1, by1 = g.bounds
    brut = (bx1 - bx0) * (by1 - by0)
    if plan.dis_verandalar:
        gx0, gy0, gx1, gy1 = G.govde_kutusu(plan)
        brut = (gx1 - gx0) * (gy1 - gy0) + sum((v["rect"][2] - v["rect"][0]) * (v["rect"][3] - v["rect"][1]) for v in plan.dis_verandalar)
    if plan.girintili:
        brut = G.govde_cokgeni(plan).area
    return brut


def birlesim_uclari(plan) -> tuple[dict, list[dict]]:
    """İç duvar uçlarının birleşimi (İE-27; Lokman, 3 Kasım 2026 09:52, madde 3 ve 13): iç duvarın bir duvara T ile geldiği yer pano
    ekine denk gelirse o ekte 3'lü H (dış duvarda da), panonun ortasına gelirse çektirme U'su (`t_orta`); iç duvar dış köşeye geliyorsa
    (100'lük köşede 60'lığa geçiş; D-104; D-105 madde 2 ile aynı kalınlıkta da, `ince` iç duvar dış duvardan inceyse) `dis_kose`, bölme
    kapısız serbest bitiyorsa `serbest`.
    Uç uca gelen iki duvarın eki (D-29 giriş nişi: yan duvar içeride iç duvar olarak sürer, kapı duvarı orada biter) T değildir: 3'lü H'ı
    `G.uc_uca_ekler`'den sayılır (geometri hakemi). Tek kaynak (D-28 madde 1): yükleme listesi adedi, montaj rehberi yeri buradan okur.
    Dönüş: ({dış duvar id: [3'lü H'lı T'nin ekseni]}, [{"duvar": iç duvar, "uc": 0 | 1, "tur": t_orta | dis_kose | serbest, "ince"?}])."""
    W_ = {d.id: d for d in plan.duvarlar}
    t_uclari, yerler = {}, []
    for d in plan.duvarlar:
        if d.tur != "ic":
            continue
        for uc in (0, 1):
            n = d.uc_notu.get(uc, "")
            if n == "serbest":
                yerler.append({"duvar": d, "uc": uc, "tur": "serbest"})
                continue
            m = re.match(r"T→(\d+)(.*)$", n)
            if not m:
                continue
            o = W_[int(m.group(1))]
            if "köşe" in m.group(2):
                # İE-27: 100'lük köşede 60'lığa geçiş. BK-38 (D-105 madde 2; Lokman, kart 15 Kasım 2026 09:14:41 "Evet, 1 adet 100'lük"):
                # iç duvar dış duvarla aynı kalınlıktaysa da (100'lük) dış köşeye gelen iç duvara 1 çektirme U'su (paftada köşe direği +
                # 10'luk çektirme U'su; 91 m² 3+1, 71 m² 2+1). Önce yalnız iç duvar dış duvardan inceyse sayılıyordu
                yerler.append({"duvar": d, "uc": uc, "tur": "dis_kose", "ince": d.h < o.h - 1e-6})
                continue
            if any(w is not d and w.yon == d.yon and abs(w.c - d.c) < 1e-6
                   and (abs(w.p1 - d.p0) < 1e-6 if uc == 0 else abs(w.p0 - d.p1) < 1e-6) for w in plan.duvarlar):
                continue                                        # uç uca ek (giriş nişi): 3'lü H orada, çektirme yok
            if any(abs(p.a1 - d.c) <= o.h + 3.5 for p in o.panolar[:-1]):
                t_uclari.setdefault(o.id, []).append(d.c)
            else:
                yerler.append({"duvar": d, "uc": uc, "tur": "t_orta"})
    return t_uclari, yerler


def ek_yerleri(plan, t_uclari: dict | None = None) -> list[dict]:
    """Panoların ekleri: H'ın yeri ve türü. Tek kaynak (D-28 madde 1): yükleme listesinin H adedi ve 3D'nin H'ları (`ifc_uret.hazirla`;
    montaj rehberi ve kart modeli 3D'yi okur) buradan (BK-50; Lokman, kart 16 Kasım 2026 12:09:48 "Evet, ayrı PR").
    - Kubbenin iki ucunda H yok: açılı köşe direği (kubbe takımı, D-54).
    - `cins` "uclu": ekte 3'lü H. Motor'un planındaki 3'lü H'lar (`plan.h_baglantilar`: iç T, nişin T'si) ya da dış duvarın ekine T ile
      gelen iç duvar (İE-27; Lokman, 3 Kasım 2026 09:52, madde 3; `birlesim_uclari`): 3'lü H 100 × 100 × iç. İkincisi `ie27` ile işaretli
      (Motor'un DXF'inde bloğu yok; 3D bağlantıyı buradan kurar).
    - `arti`: dört kollu birleşimdeki ek (BK-14).
    - Sonda aynı hatta uç uca gelen iki duvarın eki (D-29, `G.uc_uca_ekler`).
    Dönen öğe `G.pano_ekleri`'nin biçiminde: {duvar, yon, c, h, e, x, y, cins, (ie27), (arti)}."""
    from . import geometry as G
    if t_uclari is None:
        t_uclari = birlesim_uclari(plan)[0]
    kubbe_tabani = lambda p: p.acilim is not None and p.acilim.tur == "kubbe"   # noqa: E731
    cik = []
    for d in plan.duvarlar:
        for a_, _b in zip(d.panolar, d.panolar[1:]):
            if kubbe_tabani(a_) or kubbe_tabani(_b):            # kubbenin iki ucunda H yok: açılı köşe direği (kubbe takımı, 4)
                continue
            x, yy = (a_.a1, d.c) if d.yon == "x" else (d.c, a_.a1)
            uclu = any(abs(h.x - x) <= d.h + 3.5 and abs(h.y - yy) <= d.h + 3.5 for h in plan.h_baglantilar)
            ie27 = False
            if d.tur == "dis" and not uclu:                     # İE-27: dış duvarın ekine T ile gelen iç duvar (3'lü H 100 × 100 × iç)
                uclu = ie27 = any(abs(a_.a1 - c_) <= d.h + 3.5 for c_ in t_uclari.get(d.id, []))
            k = {"duvar": d.tur, "yon": d.yon, "c": d.c, "h": d.h, "e": a_.a1, "x": x, "y": yy, "cins": "uclu" if uclu else "pano_eki"}
            if ie27:
                k["ie27"] = True
            if any(abs(ax - x) <= d.h + 3.5 and abs(ay - yy) <= d.h + 3.5 for ax, ay in plan.arti_birlesimler):
                k["arti"] = True                                # BK-14: dört kollu birleşimdeki ek; profili kitapta yok, satır uyarır
            cik.append(k)
    return cik + [dict(k) for k in G.uc_uca_ekler(plan)]   # D-29: giriş nişinde yan duvarın hol duvarıyla eki (kapı duvarının 3'lü H'ı)


def fugali_duvarlar(plan, cepheler) -> dict:
    """BK-150 (D-258; Lokman, 19 Aralık 2026 06:32:56 UTC "evet doğrusu bu bütünlük arz ediyor 9 pano fugalı"; kart 06:35:11 UTC "Bu sayımla
    girsin"): fuga yalnız `yapi.fugali_cepheler`'deki cephelerde. Bir cephenin duvarları: dış yüzü o cepheye bakan dış duvarlar ve o cepheye
    açılan açık mahalin (veranda) içine bakan dış duvarlar (60 m² evde verandanın yan duvarı; `LISTE_FUGASI["veranda_duvari"]`). Açık mahale
    bakan duvar yalnız mahalin açıldığı cephelere girer (nişin yan duvarı yan cepheye girmez). Kural satırı
    `kurallar/prefabrik/liste_fugasi.json`. Hedefi olmayan evde liste yazılmaz (K21, D-183): taşan verandalı ev, kubbeli ev. Döner: {"duvarlar": duvar kimlikleri, "h": o duvarların ekleri, "kose": {"dis": n, "ic": n} o duvarların ucundaki
    köşe direkleri}. Cephe yönleri gerçek çerçevede: ön −y, arka +y, sol −x, sağ +x."""
    from . import geometry as G
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    if plan.dis_verandalar or plan.kubbeler:                    # hedefi yok: sayı uydurulmaz (geometri hakemi, 19 Aralık 2026)
        raise ListeYazilmaz("fuga tek cephede (yapi.fugali_cepheler + Açıklama fugalı): "
                            f"{'taşan verandalı' if plan.dis_verandalar else 'kubbeli'} evde sayımın onaylı kuralı yok (D-258); liste yazılmaz")
    _fp = plan.footprint()                                      # kapalı kısım: ayak izinin dış sınırı, içi dolu (odalar çokgende delik)
    fp = unary_union([Polygon(g_.exterior) for g_ in getattr(_fp, "geoms", [_fp])])
    acik = [m for m in plan.mahaller.values() if (m.acik or m.tur in G.ACIK_MAHAL_TURLERI) and m.poly is not None]

    def acilir(m, cephe):                                       # açık mahalin o cephedeki kenarı açık mı (`plan.acik_kenarlar`)
        x0, y0, x1, y1 = m.poly.bounds
        for (ax0, ay0, ax1, ay1, *_r) in plan.acik_kenarlar:
            ox, oy = (ax0 + ax1) / 2, (ay0 + ay1) / 2
            yatay = abs(ay0 - ay1) < 1e-6
            if cephe in ("on", "arka") and yatay and x0 - 12 <= ox <= x1 + 12 and abs(oy - (y0 if cephe == "on" else y1)) <= 12:
                return True
            if cephe in ("sol", "sag") and not yatay and y0 - 12 <= oy <= y1 + 12 and abs(ox - (x0 if cephe == "sol" else x1)) <= 12:
                return True
        return False

    def bakar(d, p):                                            # panonun dış yüzü hangi cephelere bakar
        orta = (p.a0 + p.a1) / 2
        cik = set()
        for isaret in (-1, 1):
            q = (orta, d.c + isaret * (d.h + 3.0)) if d.yon == "x" else (d.c + isaret * (d.h + 3.0), orta)
            ote = (orta, d.c - isaret * (d.h + 3.0)) if d.yon == "x" else (d.c - isaret * (d.h + 3.0), orta)
            if fp.contains(Point(q)) or not fp.contains(Point(ote)):
                continue                                        # dış yüz: bu yanı kapalı kısmın dışında, öteki yanı içinde
            onunde = [m for m in acik if m.poly.buffer(1.0).contains(Point(q))]
            if not onunde:                                      # dış yüzü açıkta: baktığı cephe
                cik.add({("x", -1): "on", ("x", 1): "arka", ("y", -1): "sol", ("y", 1): "sag"}[(d.yon, isaret)])
            elif LISTE_FUGASI["veranda_duvari"]:                # dış yüzü açık mahalin içinde: mahalin açıldığı cepheler
                cik |= {c for m in onunde for c in G.CEPHE_ADLARI if acilir(m, c)}
        return cik

    secili = set(cepheler)
    duvarlar = [d for d in plan.duvarlar if d.tur == "dis" and any(bakar(d, p) & secili for p in d.panolar)]
    ustunde = lambda d, yon, c, e, pay: yon == d.yon and abs(c - d.c) <= pay and d.panolar[0].a0 - pay <= e <= d.panolar[-1].a1 + pay   # noqa: E731
    h = sum(1 for k in ek_yerleri(plan) if k["duvar"] == "dis" and any(ustunde(d, k["yon"], k["c"], k["e"], 1.0) for d in duvarlar))
    kose = Counter()
    for kk in plan.koseler:                                     # köşe direği: fugalı bir duvarın ucunda (direğin ortası duvarın hattında)
        kx, ky = (kk.rect[0] + kk.rect[2]) / 2, (kk.rect[1] + kk.rect[3]) / 2
        if any(ustunde(d, d.yon, ky if d.yon == "x" else kx, kx if d.yon == "x" else ky, d.h + 7.0) for d in duvarlar):
            kose["dis" if kk.tur == "dis" else "ic"] += 1
    return {"duvarlar": sorted(d.id for d in duvarlar), "h": h, "kose": dict(kose)}


def _kenar_parcalari(dikmeler, e: str, hat: float, a0: float, a1: float) -> list[float]:
    """D-129 (BK-59; Lokman, kart 19 Kasım 2026 21:39:45 "Eskizdeki gibi, yüzden yüze"; 110 m² HD-380): gövdedeki açık mahalin (ana çatının
    örttüğü veranda) bir açık kenarının ortasında kolon (ara kolon) varsa kiriş ara kolonlarda bölünür, her parça kolonun yüzünden yüzüne.
    Kenarın ucunda kolon varsa parça o kolonun yüzünden, yoksa kenarın ucundan (D-61'in tek kolonlu kenarı gibi). Kenar `e` yönünde
    (x: y = hat çizgisinde a0…a1). Ara kolon yoksa boş liste: kenar bugünkü yoldan (tek parça) gider."""
    kolonlar = sorted((k0_, k1_) for (kx0, ky0, kx1, ky1) in dikmeler
                      for (b0_, b1_, k0_, k1_) in [((ky0, ky1, kx0, kx1) if e == "x" else (kx0, kx1, ky0, ky1))]
                      if b0_ - 1.0 <= hat <= b1_ + 1.0 and k1_ > a0 - 1.0 and k0_ < a1 + 1.0)
    # uç kolon: kenarın ucuna yarım kolondan yakın (geometri hakemi: ucun 2 cm içindeki köşe kolonu 2 cm'lik parça açmaz); öteki ara kolon
    uc_mu = lambda k0_, k1_: k0_ - a0 < (k1_ - k0_) / 2 or a1 - k1_ < (k1_ - k0_) / 2   # noqa: E731
    ara = [(k0_, k1_) for k0_, k1_ in kolonlar if not uc_mu(k0_, k1_)]
    if not ara:
        return []
    bas = max([a0] + [k1_ for k0_, k1_ in kolonlar if uc_mu(k0_, k1_) and k0_ - a0 < (k1_ - k0_) / 2])
    son = min([a1] + [k0_ for k0_, k1_ in kolonlar if uc_mu(k0_, k1_) and a1 - k1_ < (k1_ - k0_) / 2])
    uclar = [bas] + [u for k in ara for u in k] + [son]
    return [round(b - a, 2) for a, b in zip(uclar[::2], uclar[1::2])]


def yan_kenar_araliklari(poly, e: str, c: float, acik: list[tuple[float, float]], ad: str = "",
                         dikmeler: list | tuple = ()) -> list[tuple[float, float]]:
    """D-130 (Lokman kartı 19 Kasım 2026 21:43:35 "Her açık kenara kiriş"): aynı yönde birden çok açık kenarı olan mahalde bir çizginin
    kirişleri. Mahalin dış çizgisinin o çizgi üstündeki bağlı parçaları; açık kenarla (`acik`, çizgideki açık kenarların aralıkları) 1 cm'den
    çok örtüşen her parça bir kiriştir, boyu parçanın boyu. Çizgiyi dik kesen kenarın izi ve kapalı yan sayılmaz. Kiriş boyu uydurulmaz,
    `ListeYazilmaz` (K21): açık kenarla örtüşen parça yoksa; parçanın içinde açık kenarlar arasında kolonla örtülmeyen kapalı bir aralık
    varsa (aynı çizgide iki ayrı açık kenar: kirişlerin ucu mahalin çizgisinden okunmaz)."""
    from shapely.geometry import LineString
    ln = LineString([(-1e5, c), (1e5, c)]) if e == "x" else LineString([(c, -1e5), (c, 1e5)])
    g = poly.exterior.intersection(ln.buffer(1.0))
    parcalar = []
    for gg in getattr(g, "geoms", [g]):
        if gg.is_empty:
            continue
        ks = [q[0] if e == "x" else q[1] for q in (gg.exterior.coords if gg.geom_type == "Polygon" else gg.coords)]
        parcalar.append([min(ks), max(ks)])
    birlesik: list[list[float]] = []
    for a, b in sorted(parcalar):
        if birlesik and a <= birlesik[-1][1] + 0.5:
            birlesik[-1][1] = max(birlesik[-1][1], b)
        else:
            birlesik.append([a, b])
    tutan = [(a, b) for a, b in birlesik if any(min(b, q1) - max(a, q0) > 1.0 for q0, q1 in acik)]
    if not tutan:
        raise ListeYazilmaz(f"{ad}: açık kenar ({e} = {c:g}) mahalin dış çizgisinde bulunamadı; kirişin boyu sorulmalı (D-130, K21)")
    for a, b in tutan:
        ic = sorted((max(a, q0), min(b, q1)) for q0, q1 in acik if min(b, q1) - max(a, q0) > 1.0)
        for (_p0, p1), (r0, _r1) in zip(ic, ic[1:]):
            kolonlu = any(b0 - 1.0 <= c <= b1 + 1.0 and k0 <= p1 + 1.0 and k1 >= r0 - 1.0
                          for (kx0, ky0, kx1, ky1) in dikmeler
                          for (b0, b1, k0, k1) in [((ky0, ky1, kx0, kx1) if e == "x" else (kx0, kx1, ky0, ky1))])
            if r0 - p1 > 1.0 and not kolonlu:
                raise ListeYazilmaz(f"{ad}: açık kenarın ({e} = {c:g}) ortasında kapalı aralık var ({p1:g}–{r0:g}); kiriş sayısı ve boyu "
                                    "sorulmalı (D-130, K21)")
    return tutan


def ic_kiris_hatlari(plan) -> list[tuple]:
    """İki kapalı oda arasındaki duvarsız sınırın kirişleri (İş Emri `acik_sinirlar`; liste `ic_kirisler_cm`): (x0, y0, x1, y1) hat
    parçaları, Motor çerçevesinde, aks arası. Liste boyu ve ön onay çizimi (D-140) bu işlevden okur (D-28 madde 1). `"kiris": false` yazan
    sınırda kiriş yoktur (D-298; `plan.kirissiz_sinirlar`)."""
    from . import geometry as G
    from shapely.geometry import Point

    def _hat(h_, u0, u1):
        yon, c = h_
        return (c, u0, c, u1) if yon == "y" else (u0, c, u1, c)
    acik = [m for m in plan.mahaller.values() if (m.acik or m.tur in G.ACIK_MAHAL_TURLERI)]
    acik_g = [m.poly for m in acik if m.poly is not None]
    hatlar = {}
    for x0, y0, x1, y1 in plan.acik_sinir_cizgileri:
        if (x0, y0, x1, y1) in plan.kirissiz_sinirlar:
            continue
        orta = Point((x0 + x1) / 2, (y0 + y1) / 2)
        if any(g_.distance(orta) < 0.5 for g_ in acik_g):
            continue
        dik = abs(x1 - x0) < 1e-6
        hatlar.setdefault(("y" if dik else "x", round(x0 if dik else y0, 2)), []).append(tuple(sorted((y0, y1) if dik else (x0, x1))))
    ic_kirisler = []
    for h_, parcalar in sorted(hatlar.items()):
        parcalar.sort()
        u0, u1 = parcalar[0]
        for p0, p1 in parcalar[1:]:
            if p0 <= u1 + 0.5:
                u1 = max(u1, p1)
            else:
                ic_kirisler.append(_hat(h_, u0, u1)); u0, u1 = p0, p1
        ic_kirisler.append(_hat(h_, u0, u1))
    return ic_kirisler


def kirisli_acik_kenarlar(plan, v) -> list[tuple]:
    """Gövdedeki açık mahalin (taşan veranda değil) kiriş alan açık kenarları: `plan.acik_kenarlar`'dan mahalin içinde kalanlar (1 cm
    payla), plandaki sırayla. Kirişin boyu `acik_mahal_kirisleri`'nde. Ön onay çizimi de kiriş profilini buradan okur (D-137,
    `dxf_out.Cizici._listede_kirisli`; D-28 madde 1: liste ve çizim aynı kenarı gösterir)."""
    from shapely.geometry import LineString
    kap = v.poly.buffer(1.0)
    return [k for k in plan.acik_kenarlar if kap.contains(LineString([(k[0], k[1]), (k[2], k[3])]))]


def acik_mahal_kirisleri(plan, v) -> list[tuple[float, int, bool]]:
    """Dikmeli açık mahalin (taşan veranda ve giriş nişi hariç) açık kenar kirişleri: [(boy cm, uçtaki kolon sayısı, ara kolon parçası mı)],
    yön sırasıyla (x, sonra y). Yönde tek açık kenar: mahalin o yöndeki dış ölçüsü (BK-14'ten beri). Yönde birden çok açık kenar: her kenar
    kendi boyuyla (D-130, `yan_kenar_araliklari`). Kenarın ortasında kolon varsa kiriş ara kolonlarda bölünür, parça kolonun yüzünden yüzüne
    (D-129, `_kenar_parcalari`; boy parçanın kendisi, uç kolon 2); yoksa boy kenarın dış ölçüsü."""
    from shapely.geometry import Point
    cik: list[float] = []
    cik_uc: list[int] = []
    cik_ara: list[bool] = []
    ic_kolon = [k for k in plan.dikmeler if v.poly.buffer(1.0).contains(Point((k[0] + k[2]) / 2, (k[1] + k[3]) / 2))]   # kenarın dışından değen dikme sayılmaz
    vx0, vy0, vx1, vy1 = v.poly.bounds
    yanlar: dict = {}                                      # yön → açık kenarların çizgileri (ilk görülen önce)
    acik_ = {}                                             # (yön, çizgi) → o çizgideki açık kenarların aralıkları
    for (x0, y0, x1, y1, *_r) in kirisli_acik_kenarlar(plan, v):
        e_ = "x" if abs(y1 - y0) < 1e-6 else "y"
        c_ = y0 if e_ == "x" else x0
        c_ = next((k_ for k_ in yanlar.setdefault(e_, []) if abs(k_ - c_) < 1.0), round(c_, 2))   # 1 cm'den yakın iki çizgi tek kenar
        if c_ not in yanlar[e_]:
            yanlar[e_].append(c_)
        acik_.setdefault((e_, c_), []).append(tuple(sorted((x0, x1) if e_ == "x" else (y0, y1))))
    for e in sorted(yanlar):
        for c_ in yanlar[e]:
            if len(yanlar[e]) == 1:                         # yönde tek açık kenar: kiriş mahalin dış ölçüsü (bugünkü yol)
                araliklar_ = [((vx0, vx1) if e == "x" else (vy0, vy1))]
            else:                                           # D-130: aynı yönde ikinci açık kenar (U veranda); her kenar kendi boyuyla
                araliklar_ = yan_kenar_araliklari(v.poly, e, c_, acik_[(e, c_)], v.ad, plan.dikmeler)
            for (a0_, a1_) in araliklar_:
                parcalar_ = _kenar_parcalari(ic_kolon, e, c_, a0_, a1_)
                if parcalar_:                                  # D-129: ara kolonlu açık kenar, parça parça (kolonun yüzünden yüzüne)
                    cik += parcalar_
                    cik_uc += [2] * len(parcalar_)
                    cik_ara += [True] * len(parcalar_)
                    continue
                cik.append(a1_ - a0_)
                cik_ara.append(False)
                # D-61 madde 3 (Lokman, 5 Kasım 2026 22:49, kart "Öneriyle düzelt"; TK-04 r07'nin salon duvarındaki kolonu, D-58): kenarın
                # iki ucunda da kolon varsa kiriş iki kolonun arasında, iki yüzünün arasına (dış ölçü − 2 × 10). Uçtaki kolon: kenarın
                # çizgisinde, ucu kenarın ucunda.
                uc_kolon = {u for (kx0, ky0, kx1, ky1) in plan.dikmeler
                            for (b0_, b1_, k0_, k1_) in [((ky0, ky1, kx0, kx1) if e == "x" else (kx0, kx1, ky0, ky1))]
                            if b0_ - 1.0 <= c_ <= b1_ + 1.0 for u, var in ((0, abs(k0_ - a0_) < 1.0), (1, abs(k1_ - a1_) < 1.0)) if var}
                cik_uc.append(len(uc_kolon))
    return list(zip(cik, cik_uc, cik_ara))


def model_motor(ie: dict) -> dict:
    from . import geometry as G
    from shapely.geometry import LineString, Point, box
    from shapely.ops import linemerge, unary_union
    ie = G.vadili_veranda(ie)                      # BK-140 (D-244): saçak duvarındaki veranda beşiği ana çatının cumbası
    plan = G.kur(json.loads(json.dumps(ie)))
    y = ie["yapi"]; c = ie.get("cati") or {}
    mx = c.get("makas_ekseni", "x") == "x"                     # makaslar x'i geçiyorsa saçak duvarları y yönünde koşar
    if c.get("yontem") == "kenar":                             # BK-64 (D-139): makas yönü çatıdan (mahyaya dik); İş Emri'nin değeri plan kuralı için
        from . import cati_iskelet as _CI
        from . import cati_prefabrik as _CP
        try:
            mx = _CI.makas_ekseni(_CP.cati(plan, ie)["duzlemler"]) == "x"
        except (_CP.PrefabrikCatiHatasi, _CI.IskeletHatasi) as e:
            raise ListeYazilmaz(f"kırma (kenar yöntemi) makas yönü kurulmadı: {e}") from None
    eave_yon = "y" if mx else "x"
    panolar, ekler = [], []
    # İE-27: 3'lü H'lı T'ler ve çektirme U'ları `birlesim_uclari`'nden (montaj rehberi aynı yerleri okur, D-28 madde 1)
    t_uclari, yerler = birlesim_uclari(plan)
    cektirme = {"t_orta": 0, "dis_kose": 0, "serbest": 0}
    for u in yerler:
        cektirme[u["tur"]] += 1
    ac_ = lambda a: {"tur": a.tur, "olcu": a.olcu, "genislik": a.genislik, "mentese": a.mentese, "dograma": a.dograma,
                     **({"kapi_turu": a.kapi_turu} if getattr(a, "kapi_turu", None) else {})}       # D-52: cam PVC kapı
    kubbe_tabani = lambda p: p.acilim is not None and p.acilim.tur == "kubbe"   # noqa: E731
    # BK-150 (D-258): fuga yalnız `yapi.fugali_cepheler`'de; anahtarsız İş Emri'nde `fuga` yok, liste bütün dış cepheyi sayar (aynen)
    fuga = fugali_duvarlar(plan, y["fugali_cepheler"]) if y.get("fugali_cepheler") and aciklama_fugali(ie.get("ozellikler")) else None
    for d in plan.duvarlar:
        for p in d.panolar:
            a = p.acilim
            if kubbe_tabani(p):                                 # İE-29 (D-54): kubbenin tabanı boşluk; üstündeki 50'lik parça kubbe takımında
                continue
            panolar.append({"duvar": d.tur, "kal_mm": round(2 * d.h * 10), "boy": p.boy, "aciklik": None if a is None else ac_(a)})
            if p.karkasli:                                      # D-46: karkaslı kaplama duvar panosu ve içindeki bütün açıklıklar
                panolar[-1].update({"karkasli": True, "aciklar": [ac_(x) for x in p.aciklar]})
            if fuga and d.id in fuga["duvarlar"]:
                panolar[-1]["fugali"] = True
    for kb in plan.kubbeler:                                   # İE-29 (D-54): kubbenin üç panosu (yan 79, ön 125,5), kendi pencereleriyle, 203 boyunda
        for q in kb["panolar"]:
            pk_ = G.pencere_kurali(q["pencere"])
            panolar.append({"duvar": "dis", "kal_mm": round(G.T_DIS * 10), "boy": q["boy"], "yukseklik_cm": G.KUBBE["duvar_cm"], "kubbe": True,
                            "aciklik": {"tur": "pencere", "olcu": q["pencere"], "genislik": float(pk_.en), "mentese": None, "dograma": None}})
    for k in ek_yerleri(plan, t_uclari):                       # BK-50: eklerin yeri ve türü tek kaynaktan (3D aynı yerleri okur)
        ekler.append({"duvar": k["duvar"], "cins": k["cins"], "sacak": k["yon"] == eave_yon, **({"arti": True} if k.get("arti") else {})})
    kapali = [m for m in plan.mahaller.values() if not (m.acik or m.tur in G.ACIK_MAHAL_TURLERI)]
    acik = [m for m in plan.mahaller.values() if (m.acik or m.tur in G.ACIK_MAHAL_TURLERI)]
    g = unary_union([plan.footprint()] + [m.poly for m in plan.mahaller.values() if m.poly is not None] + [box(*r) for r in plan.dikmeler])
    bx0, by0, bx1, by1 = g.bounds
    W, D = bx1 - bx0, by1 - by0
    fp = plan.footprint()
    # dış duvar boyu: kapalı kısmın dış sınırı; veranda ve dikmeler sayılmaz (Lokman, 20 Ekim 20:45; BK-12 PR-2d). Odalar çokgende delik, `.length` değil
    dis_duvar_m = sum(g_.exterior.length for g_ in getattr(fp, "geoms", [fp])) / 100
    # çatı kenarına gelmeyen dış duvarlar: kapalı kısmın açık mahallerle ortak sınırı. Motor'un çatısı dış dikdörtgeni örter; veranda dış çizgide,
    # ona bakan duvarlar çatının altında kalır ve 100'lük duvar omegası alır (Lokman, 21 Ekim 16:22; BK-12 PR-2e; PK-01 3,34 + 2,00).
    # Taşan verandaya (BK-14) bakan duvar ana çatının kenarındadır (baş makas ya da saçak omegası); verandanın omegası dış kirişinde,
    # baş makas omegası olarak (Lokman, 29 Ekim 13:12; D-32)
    dis_ad = {v["ad"] for v in plan.dis_verandalar}
    ic_kalan_m = sum(g_.exterior.intersection(m.poly).length for g_ in getattr(fp, "geoms", [fp]) for m in acik
                     if m.poly is not None and m.ad not in dis_ad) / 100
    # D-109: köşe boşluğundan taşan verandada boşluğa bakan duvarlar yine ana çatının altında (boşluk gövdede); yalnız boşluğun kutusu sayılır
    ic_kalan_m += sum(g_.exterior.intersection(box(*v["nis"]["kutu"])).length for g_ in getattr(fp, "geoms", [fp])
                      for v in plan.dis_verandalar if v.get("nis")) / 100
    # duvarsız sınır (İş Emri `acik_sinirlar`, ör. salon–mutfak): üstüne kiriş gelir (Lokman, kart 22 Ekim "Evet, gelir"; E5, TS-01). Sınır
    # çizgileri ızgara gözü başına; aynı hattaki bitişik parçalar tek kiriş, boyu aks arası. Motor iki açık mahalin (ör. iki veranda) arasına da
    # çizgi koyar; o sınır iki oda arası değil, kiriş sayılmaz (geometri hakemi 3. tur)
    ic_kirisler = [round((x1 - x0) + (y1 - y0), 2) for (x0, y0, x1, y1) in ic_kiris_hatlari(plan)]   # D-140: çizim aynı hatları okur

    def oda(m):
        x0, y0, x1, y1 = m.poly.bounds
        en, derin = ((y1 - y0), (x1 - x0)) if mx else ((x1 - x0), (y1 - y0))
        return {"ad": m.ad, "tur": m.tur, "alan_m2": m.alan_m2, "en_cm": en, "derin_cm": derin}
    kirisler, nis_agizlari, kenar_kolon, ara_parca_sira = [], [], [], []
    for v in acik:
        if v.ad in dis_ad:
            continue                                           # BK-14: taşan verandanın üç açık kenarı aşağıda, kenar kenar
        agiz = [LineString([(x0, y0), (x1, y1)]) for (x0, y0, x1, y1, *_r) in plan.acik_kenarlar
                if v.poly.buffer(1.0).contains(Point((x0 + x1) / 2, (y0 + y1) / 2))]   # ağız parçaları akstan başlar, ortası mahalde
        birlesik = linemerge(unary_union(agiz)) if agiz else None
        if (birlesik is not None and birlesik.geom_type == "LineString"
                and min(len({round(q[0], 6) for q in birlesik.coords}), len({round(q[1], 6) for q in birlesik.coords})) == 1
                and not any(v.poly.buffer(11.0).intersects(box(*k)) for k in plan.dikmeler)):
            # BK-14 ek: tek yüzü açık, dikmesiz açık mahal giriş nişidir (geometrinin tanımı: yanı da açık köşe verandası niş değil);
            # ağzı duvardan duvara, kiriş aks arası; plandaki öteki dikmelerden bağımsız
            nis_agizlari.append(round(birlesik.length, 2))
            continue
        if not plan.dikmeler:
            continue
        for boy_, uc_, ara_ in acik_mahal_kirisleri(plan, v):   # her açık kenar bir kiriş (D-130); boy, uçtaki kolon sayısı (D-61)
            if ara_:                                           # D-129: ara kolonlu açık kenarın parçası (kolonun yüzünden yüzüne)
                ara_parca_sira.append(len(kirisler))
            kirisler.append(boy_)
            kenar_kolon.append(uc_)
    dis_kenar_sira, dis_parca_sira = [], []                   # taşan verandanın dış kenarının `veranda_kenarlari_cm`'deki sırası
    for v in plan.dis_verandalar:                              # BK-14: dış kenar ve iki yan (TK-01 geçici yolu, PK-03/PK-06 paftası gibi)
        boylar = [max(x1 - x0, y1 - y0) for (x0, y0, x1, y1), _k in zip(v["kenarlar"], v["kirisler"])]   # D-56: teras panelinde yalnız dış
        parca = [max(x1 - x0, y1 - y0) for (x0, y0, x1, y1), _k in v.get("dis_parcalar") or []]
        if parca:                                              # D-109: ara kolonlu dış kiriş n + 1 parça (67 m²: 355,1 + 355,1)
            dis_parca_sira += range(len(kirisler), len(kirisler) + len(parca))
            dis_kenar_sira += range(len(kirisler), len(kirisler) + len(parca))
            boylar = parca + boylar[1:]
        else:
            dis_kenar_sira.append(len(kirisler))               # `kenarlar`: dış, yan 1, yan 2
        kirisler += boylar
    # BK-49 (D-116; Lokman, kart 16 Kasım 2026 12:10:16 "Yalnız bu evde"): İş Emri'nde `yan_kiris` yazan teras panelinde iki yan kenarda
    # duvardan panelin dış kenarına kiriş (92 m² PA-43 paftası: 80 × 80 × 2010, 2 adet); öteki teras panelleri D-56'daki gibi (AP-26, M-12)
    teras_yan = [float(v["cati"]["cikma_cm"]) for v in plan.dis_verandalar if v["cati"].get("yan_kiris") is True for _yan in (1, 2)]   # "egimli": `kirisler`de
    t_dis = 2 * next(d.h for d in plan.duvarlar if d.tur == "dis")
    # D-107 (BK-39, PC-43; Lokman 15 Kasım 2026, kart 10:48:34 "Eskizdeki gibi"): makas yönünde 7 m'yi aşan açıklıkta köşeye tavan kirişi
    # (`tavan_kirisi.bul`); kirişsiz evin modelinde anahtar yok (liste aynen)
    from . import tavan_kirisi as _tk
    tavan = _tk.bul(plan, ie)
    brut = bina_brut_cm2(plan)                                 # D-49: antet de bunu okur; BK-14 taşan veranda, İE-24 girintili gövde orada
    if plan.dis_verandalar:                                    # BK-14: ana çatı gövdeyi örter; brüt gövde + veranda, dış kutunun boş köşeleri sayılmaz
        gx0, gy0, gx1, gy1 = G.govde_kutusu(plan)
        GW, GD = gx1 - gx0, gy1 - gy0
    else:
        GW, GD = W, D
    aciklik, bina_boyu = (GW, GD) if mx else (GD, GW)
    serit = None
    from . import cati_serit as _cs
    from . import cati_prefabrik as CP
    if c.get("tip") == "kirma" and c.get("cumbalar") is not None:   # BK-124 (D-219): kırma + cumba yalnız çatı biçimi; makas planı yok
        raise ListeYazilmaz("kırma + cumba: makas planı kurala girmedi (Lokman 7 Aralık 2026 20:30:02 UTC \"makas yerleşimide girmesin\", "
                            "20:30:08 \"sadece çatı formu girsin\"; doğru çizimi kendisi verecek); liste yazılmaz")
    if c.get("tip") == "kirma":                                # İE-29: tek uçlu kırma (AP-27); İE-33: iki ucu kırma (AP-01), makas planı paftadan
        serit = (_iskelet_kirma_catilari(plan, ie) if c.get("yontem") == "kenar" else   # BK-64 (D-139): kenar yöntemi, düz iskelet
                 _tek_uclu_kirma_catilari(plan, ie) if c.get("kalkan_ucu") is not None else _iki_uclu_kirma_catilari(plan, ie))
    elif c.get("tip") == "besik_cumba":                        # İE-17 PR-1b/K7: beşik + çıkıntılı çapraz cumba (AP-22), çizimdeki çatıdan;
        serit = _capraz_cumba_catilari(plan, ie)               # D-109: köşe verandasının cumbası da (ayak izi verandanın taşan dikdörtgeni)
    elif plan.girintili or _cs.mahal_catilari_var(ie):         # İE-24 girintili gövde; İE-17 PR-1b/K7 açık mahalin kendi çatısı (AP-09, AP-03)
        serit = _serit_catilari(plan, ie)                      # (çatı parçaları, çatı tanımı)
    _cs.ic_makas_denetle(plan, ie)                             # D-154: düz beşikte `cati.cumba_ic_makasi` sessizce yok sayılmaz
    # kitap `kablo_en_uzak_mesafe`: sigorta kutusu (yeri İş Emri'nde yok) giriş kapısında; kapının ortasından kapalı kısmın en uzak köşesine kuş uçuşu
    kose = [q for g_ in getattr(fp, "geoms", [fp]) for q in g_.exterior.coords]
    giris = next(((d, p, a) for d in plan.duvarlar if d.tur == "dis" for p in d.panolar for a in p.aciklar if a.tur == "dis_kapi"), None)
    if giris:                                                   # karkaslı panoda kapı ötekiyle birlikte (D-46): kayma pano ortasına göre
        d, p, a = giris
        orta = (p.a0 + p.a1) / 2 + a.kayma
        kutu = (orta, d.c) if d.yon == "x" else (d.c, orta)
        en_uzak = {"m": max(math.hypot(qx - kutu[0], qy - kutu[1]) for qx, qy in kose) / 100, "nereden": "giriş kapısından kapalı kısmın en uzak köşesi"}
    else:
        fx0, fy0, fx1, fy1 = fp.bounds
        en_uzak = {"m": math.hypot(fx1 - fx0, fy1 - fy0) / 100, "nereden": "giriş kapısı yok: kapalı kısmın köşegeni"}
    cati_ = (serit[0] if serit else
             [{"ad": "ana çatı", "tip": "besik" if CP.tek_veranda_cumbasi(c) else c.get("tip", "besik"), "aciklik_cm": aciklik,
               "boy_cm": bina_boyu,
               "egim_yuzde": float(c.get("egim_yuzde", 33)), "sacak_cm": float(c.get("sacak_cm", 30)), "kalkan": 2,
               "makas_kosu_cm": bina_boyu - 2 * t_dis}] + _veranda_catilari(plan, ie)) + _kubbe_catilari(plan, ie)
    cati_ = ana_catiya_kat(cati_, t_dis)
    from . import makas_yeri
    dis_h = None
    if makas_yeri.anahtar(ie):                                 # BK-163 (D-273): yeni evde makas pano ekinde, H iki tür iki satır
        if serit is None or c.get("tip") == "besik_cumba":     # girintili gövde ve kırma kendi makas yerinden sayılır
            cati_[0] = {**cati_[0], "makas_adet": len(makas_yeri.ana_catisi(plan, ie)), "makas_ozeti": makas_yeri.ozet(plan, ie)}
            cati_ = [{**p_, "yavru_uyarisi": True} if p_.get("cikintisiz") and p_["makas_adet"] > 1 and not p_.get("kisa_makaslar_cm") else p_
                     for p_ in cati_]
        from . import kart_model
        try:
            dis_h = kart_model.dis_h_sayilari(ie)
        except Exception as e:                                 # noqa: BLE001 — 3B model kurulamazsa liste düşmez: tek satır yazar ve söyler (K16)
            dis_h = {"hata": f"{type(e).__name__}: {e}"}
    # D-270: tek sayılan çatıda ev ile veranda arasındaki duvarda baş makas yok; duvar çatının altındadır, tek beşikli evdeki gibi (D-180) duvar
    # omegası alır. Boy plandaki duvardan; köşe boşluğundan taşan verandada boşluğun ağzında duvar yok, duvarları yukarıda sayıldı (D-109)
    ic_kalan_m += sum(g_.exterior.intersection(box(*v["rect"])).length for g_ in getattr(fp, "geoms", [fp])
                      for v in plan.dis_verandalar if f"{_kucuk(v['ad'])} çatısı" in cati_[0].get("devam", ())) / 100
    return {"kaynak": "Motor", "H0": float(y.get("duvar_yuksekligi_cm", 250)), "W": W, "D": D, "brut_m2": round(brut / 1e4, 3),
            "dis_cevre_m": dis_duvar_m, "ic_kalan_dis_duvar_m": ic_kalan_m, "ic_kirisler_cm": ic_kirisler, "t_dis": t_dis, "panolar": panolar, "ekler": ekler,
            "koseler": dict(Counter("dis" if kk.tur == "dis" else "ic" for kk in plan.koseler)), "cektirme_yerleri": cektirme,
            **({"fuga_siniri": {"h": fuga["h"], "kose": fuga["kose"], "cepheler": list(y["fugali_cepheler"])}} if fuga else {}),
            "dikmeler": len(plan.dikmeler), **({"kose_kolonlari": len(plan.kose_kolonlari)} if plan.kose_kolonlari else {}),
            **_teras_kolon_boylari(plan, ie),
            "veranda_kenarlari_cm": kirisler, **({"veranda_dis_kenar_sira": dis_kenar_sira} if dis_kenar_sira else {}),
            **({"teras_yan_kirisleri_cm": teras_yan} if teras_yan else {}),
            **({"veranda_dis_parca_sira": dis_parca_sira} if dis_parca_sira else {}),
            **({"veranda_ara_kolon_parca_sira": ara_parca_sira} if ara_parca_sira else {}),
            **({"veranda_kenar_uc_kolonlari": kenar_kolon} if any(n_ > 1 for n_ in kenar_kolon) else {}),
            **({"nis_agizlari_cm": nis_agizlari} if nis_agizlari else {}),
            **({"tavan_kirisleri": tavan["kirisler"]} if tavan["kirisler"] else {}),
            **({"tavan_kirisi_uyarilari": tavan["uyarilar"]} if tavan["uyarilar"] else {}),
            **({"dis_h": dis_h} if dis_h else {}),
            "kapali": [oda(m) for m in kapali], "acik": [{**oda(m), "tur": "veranda"} for m in acik],
            "sigorta_en_uzak": en_uzak,
            # BK-23 (D-55): `yapi.lento_cm` yazılmışsa pencere üst kotu modelde taşınır; liste modülün durumunu okumaz (yazılmamışsa anahtar yok, 200)
            **({"ust_kot_cm": G.ust_kot()} if abs(G.ust_kot() - G.PENCERE_UST_KOTU_CM) > 1e-9 else {}),
            **({"cati_tanimi": serit[1]} if serit else {}),
            "cati": cati_,
            "ozellikler": ie.get("ozellikler") or {}, "alici_ait": ie.get("alici_ait") or {}, "is_emri_no": ie.get("is_emri_no"),
            "kod": y.get("referans_model")}


def _kubbe_catilari(plan, ie: dict) -> list[dict]:
    """İE-29 PR-2 (D-54; Lokman 5 Kasım 2026 10:41 ve 12:05): kubbe başına bir çatı girişi (`kubbe: True`; `liste` genel çatı satırlarına
    katmaz, kitabın kubbe takımını basar). Üç üçgen yüz: tepe düz duvarda kubbenin ortasında, kubbe duvarının üstünden `tepe_cm`; saçak
    `G.kubbe_sacagi` (18,5), saçak kotu kubbe duvarı + topuk. `yuzler`: her yüzün saçak boyu ve saçaktan tepeye eğik uzaklığı (aşık sıraları
    `liste`'de kitabın aralığıyla); `duvar_m`: kubbe duvarlarının dış çizgisi (saçak omegası duvar boyunca, M-01 gibi saçağa uzamaz)."""
    if not plan.kubbeler:
        return []
    from . import geometry as G
    K = G.KUBBE
    yukselme = K["tepe_cm"] - float((ie.get("cati") or {}).get("topuk_cm", 10))
    out = []
    for kb in plan.kubbeler:
        S, tp, E = G.kubbe_sacagi(kb, K["sacak_cm"]), kb["tepe"], kb["dis"]
        yuzler = []
        for a, b in zip(S, S[1:]):
            taban = math.dist(a, b)
            vx, vy = (b[0] - a[0]) / taban, (b[1] - a[1]) / taban
            yatay = abs((tp[0] - a[0]) * vy - (tp[1] - a[1]) * vx)          # tepenin saçak çizgisine yatay uzaklığı
            yuzler.append({"taban_cm": round(taban, 3), "egik_cm": round(math.hypot(yatay, yukselme), 3)})
        out.append({"ad": f"kubbe · {kb['mahal']}", "tip": "kubbe", "kubbe": True, "mahal": kb["mahal"], "yuzler": yuzler,
                    "duvar_m": round(sum(math.dist(a, b) for a, b in zip(E, E[1:])) / 100, 4)})
    return out


def kubbe_asigi_cm(c: dict, aralik_cm: float) -> float:
    """D-54 madde 2 ("üzerine standart çatı aşığı geliyor"): kubbe yüzlerinde aşık sıraları saçaktan `aralik_cm` arayla tepeye kadar (tepe
    hariç); sıranın boyu üçgen yüzün o uzaklıktaki genişliği (çok düzlemli çatının P2 kuralı gibi)."""
    top = 0.0
    for y in c["yuzler"]:
        x = 0.0
        while x < y["egik_cm"] - 1e-6:
            top += y["taban_cm"] * (1.0 - x / y["egik_cm"])
            x += aralik_cm
    return top
def _teras_kolon_boylari(plan, ie: dict) -> dict:
    """D-52 (M-12): teras panelli verandanın kolonu dış kirişin altına kadar (`veranda.teras_paneli` › kolon_ustu; AP-26 210, gerçek listede
    KUTU PROFİL (KOLON) 2100 × 4); öteki dikmeler duvar boyunda. Teras paneli yoksa boş: anahtarsız İş Emri'nin listesi aynı."""
    from . import veranda as VR
    teras = {tuple(round(q, 6) for q in k): VR.cati(v, ie)["kolon_ustu"]
             for v in plan.dis_verandalar if v["cati"]["tip"] == "teras_paneli" for k in v["kolonlar"]}
    if not teras:
        return {}
    H0 = float(ie["yapi"].get("duvar_yuksekligi_cm", 250))
    return {"kolon_boylari_cm": [round(teras.get(tuple(round(q, 6) for q in d), H0), 2) for d in plan.dikmeler],
            "kolon_boyu_notu": "teras panelli verandada dış kirişin altına kadar; Motor, D-52"}


def _kucuk(x) -> str:
    """Türkçe küçük harf: "İ" → "i", "I" → "ı" (`motor/yerlesim/girdi.kucuk` ile aynı)."""
    return str(x).replace("İ", "i").replace("I", "ı").lower()


def ana_catiya_kat(cati: list[dict], t_dis: float) -> list[dict]:
    """D-269 ve D-270 (BK-159, BK-160; Lokman, 22 Aralık 2026 09:41:11 UTC: "iki parça saymasın düzeltebilirsin sorun yok"; kart 12:19:09 UTC
    "Evet, bütün satırlar"): ana çatının devamı olan veranda beşiği (`ana_devami`, `veranda.ana_catinin_devami`) ana çatının boyuna katılır;
    bütün çatı satırları tek beşikten sayılır. Ana çatının veranda ucundaki kalkanı ve saçağı verandanın dış ucuna geçer, iki kez sayılmaz.
    Devam yoksa liste aynen. 3D aynı sayıda makas kurar (`ifc_uret.IfcUretici._devam_makaslari`)."""
    devam = [c for c in cati[1:] if c.get("ana_devami")]
    if not devam:
        return cati
    ana, ek = cati[0], sum(c["boy_cm"] for c in devam)
    boy = round(ana["boy_cm"] + ek, 4)
    tek = {**ana, "boy_cm": boy, "makas_kosu_cm": boy - 2 * t_dis, "devam": [c["ad"] for c in devam], "devam_cm": ek}
    return [tek] + [c for c in cati[1:] if not c.get("ana_devami")]


def _veranda_catilari(plan, ie: dict) -> list[dict]:
    """BK-14: taşan verandanın çatısı, açık çatı parçası olarak (pafta kipindeki PK-03, PK-06, TS-01 sundurması gibi). Beşiğin mahyası cepheye
    diktir (`veranda.cati`): açıklık cephe boyunca en, boy derinlik; kalkanı dış kenarda (1), altı açık, dış kirişin üstünde (`kalkan_kirisli`:
    baş makası kirişe oturur, baş makas omegası alır; D-32). Mahyası ana çatının mahyasına paralelse
    (veranda ana çatının kalkan yüzünde, TK-01) dere içi yok, mahya ve iki saçak derinlik + saçak; ana çatının saçak yüzündeyse çapraz beşiktir,
    mahya ana çatının yüzüne kadar uzar (5.1'in dere hesabıyla aynı yatay), saçaklar ana çatının saçak hattına kadar (iki saçak farklıysa
    farkı kadar; geometri hakemi, 27 Ekim). Tek eğim dışarı iner:
    açıklık derinlik, boy en; tek saçak hattı dış kenarda, iki yan saçakla."""
    from . import veranda as VR
    if not plan.dis_verandalar:
        return []
    ana_eg = float((ie.get("cati") or {}).get("egim_yuzde", 33)) / 100
    ana_s = float((ie.get("cati") or {}).get("sacak_cm", 30))
    ana_mahya = VR.ana_mahya_yonu(ie)
    out = []
    for v in plan.dis_verandalar:
        c = v["cati"]; s = float(c["sacak_cm"]); en, derin = float(v["en"]), float(v["derinlik"])
        ad = f"{_kucuk(v['ad'])} çatısı"
        if c["tip"] == "teras_paneli":                 # D-52: makassız düz panel çatı (AP-09'un açık mahal panel çatısı gibi; Lokman 4 Kasım 20:42:
            k_ = float(c["cikma_cm"])                  # "çatı paneli olarak kullandığımız ... C den oluşan panel"): açıklık duvardan panelin dış
            out.append({"ad": ad, "tip": "tek_yon", "aciklik_cm": k_, "boy_cm": en, "egim_yuzde": float(c["egim_yuzde"]), "sacak_cm": 0.0,   # kenarı,
                        "kalkan": 0,
                        "makas_yok": True, "acik": True, "teras_paneli": True, "mahya_boy_cm": en,                                  # boy eni;
                        "sacak_hatlari_m": [round(en / 100, 3)], "alin_kenarlari_m": [round(k_ / 100, 3)] * 2,                     # saçak dış
                        "not": f"Motor (D-52): teras paneli; saçağın {c.get('duvar_alti_cm', 10.0):g} cm altında, dışarı eğimle panel, üstü trapez sac (panel, damlalık ve "  # kenarda,
                               "tavan satırları çizim onayından sonra)"})                                                           # iki yan alın
            continue
        if c["tip"] == "cumba" and not (v.get("nis") and VR.ana_mahya_yonu(ie) != ("y" if v["cephe"] in ("on", "arka") else "x")):
            raise ListeYazilmaz(f"{v['ad']}: çatısı ana çatının cumbası; liste yalnız köşe boşluğundan taşan verandanın, ana çatının saçak "
                                "yüzündeki cumbasını sayar (D-109; PC-38'in iki cumbası sayılmaz)")
        if c["tip"] in ("besik", "cumba"):                 # D-109: köşe verandasının cumbası çapraz beşiğin sayımıyla (iki dere, mahya derelerin
            mahya = "y" if v["cephe"] in ("on", "arka") else "x"          # birleştiği yere; eğim ve saçak ana çatınınki)
            capraz = mahya != ana_mahya
            if capraz:                                     # saçak hattı dış kenardan ana çatının saçak hattına; mahya ana çatının yüzüne
                b = (en / 2 + s) * (c["egim_yuzde"] / 100) / max(ana_eg, 1e-6)
                out.append({"ad": ad, "tip": "besik", "aciklik_cm": en, "boy_cm": derin, "egim_yuzde": float(c["egim_yuzde"]), "sacak_cm": s,
                            "kalkan": 1, "kalkan_kirisli": True, "capraz": True, "acik": True, "mahya_boy_cm": round(derin + s - ana_s + b, 2),
                            "sacak_hatlari_m": [round((derin + s - ana_s) / 100, 3)] * 2,
                            "not": ("Motor (D-109): verandanın çatısı ana çatının cumbası; iki dereyle girer, mahya derelerin birleştiği yere kadar"
                                    if c["tip"] == "cumba" else "Motor (BK-14): ana çatının saçak yüzüne dik beşik; mahya ana çatının yüzüne kadar")})
            else:
                out.append({"ad": ad, "tip": "besik", "aciklik_cm": en, "boy_cm": derin, "egim_yuzde": float(c["egim_yuzde"]), "sacak_cm": s,
                            "kalkan": 1, "kalkan_kirisli": True, "capraz": False, "acik": True, "mahya_boy_cm": derin + s,
                            "sacak_hatlari_m": [round((derin + s) / 100, 3)] * 2,
                            "not": "Motor (BK-14): ana çatının kalkan yüzünde, ana çatıya paralel küçük beşik; dış kenarda saçak",
                            **({"ana_devami": True} if VR.ana_catinin_devami(plan, ie, v) else {})})   # D-269: kaplaması ana çatıyla tek çatı
        else:
            out.append({"ad": ad, "tip": "tek_yon", "aciklik_cm": derin, "boy_cm": en, "egim_yuzde": float(c["egim_yuzde"]), "sacak_cm": s,
                        "kalkan": 0, "acik": True, "sacak_hatlari_m": [round((en + 2 * s) / 100, 3)],
                        "not": "Motor (BK-14): cepheden dışarı inen tek eğim; dış kenarda ve iki yanda saçak"})
    t_dis = 2 * next(d.h for d in plan.duvarlar if d.tur == "dis")
    for c in out:                                              # makas koşusu pafta kipinin varsayılanıyla aynı (`model_pafta`)
        c["makas_kosu_cm"] = c["boy_cm"] - 2 * t_dis
    return out


def _gorunen_boy(ck: dict, p_a, p_b, za, zb, kendi, pay=0.5) -> float:
    """Kenarın başka çatının altında kalmayan plan boyu: kenar, öteki düzlemlerin planlarının sınırlarında bölünür; ortası o düzlemin
    planında olan ve o düzlemin orada kenardan (kenarın o noktadaki kotu) yüksek olduğu parça o çatının altındadır."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    hat_ = LineString([tuple(p_a[:2]), tuple(p_b[:2])])
    L0 = hat_.length
    alt = []
    for d in ck["duzlemler"]:
        if d["ad"] in kendi:
            continue
        ic = d["cokgen"].buffer(-0.5)
        kes = hat_.intersection(d["cokgen"])
        for p_ in getattr(kes, "geoms", [kes]):
            if p_.geom_type != "LineString" or p_.length < 1e-6:
                continue
            o = p_.interpolate(0.5, normalized=True)
            z_o = za + (zb - za) * (hat_.project(o) / L0 if L0 else 0.0)
            if ic.contains(o) and d["kot"]((o.x, o.y)) > z_o + pay:
                alt.append(p_)
    return hat_.difference(unary_union(alt)).length if alt else L0


def _sundurma_saclari(ie: dict) -> bool:
    """D-232: İş Emri'nin `rehber.panel_kenar_saci` anahtarı `sundurma_saclari` ise panel çatının kenar sacları listede montaj rehberindeki
    adlarla ve yerlerle sayılır (Yakup Toyran 101 m²). Anahtarsız İş Emri eski yoldan gider."""
    return ((ie.get("rehber") or {}).get("panel_kenar_saci") == "sundurma_saclari")


def _mahal_paneli_parcasi(ad: str, m: dict, ck: dict, uclar: bool = False) -> dict:
    """Açık mahalin kendi tek eğimli panel çatısının (`cati_serit.mahal_catilari`, tek_yon) liste parçası. Girintili gövdenin beşiği
    (`_serit_catilari`, AP-09) ve çapraz cumbalı çatı (`_capraz_cumba_catilari`, BK-102 / D-193) aynı parçayı buradan alır (D-183 madde 7)."""
    from .veranda import kot
    x0, y0, x1, y1 = m["kutu"]
    egim_x = m["yuksek_yan"] in ("sol", "sag")
    boy = (y1 - y0) if egim_x else (x1 - x0)                # yüksek yan boyunca
    derin = (x1 - x0) if egim_x else (y1 - y0)              # eğim boyunca, duvardan kirişin dış yüzüne
    if (m["duzlem"].get("ust_yapi") or "cati_paneli") != "cati_paneli":
        raise ListeYazilmaz(f"{ad}: açık mahalin kendi çatısının üst yapısı ({m['duzlem'].get('ust_yapi')}) listede yok")
    D_ = m["duzlem"]
    # panel çatı: kenarlar düzlemin planından; alçak kenar saçak, iki yan eğik kenar (bütünüyle başka çatının altındaysa sayılmaz, bir
    # kısmı görünüyorsa bütün boyuyla; çatının saçak kenarlarıyla aynı kural), yüksek kenar duvar dibi
    pl = D_["plan"]
    yan_k, sac_k = [], []
    for (ax, ay), (bx, by) in zip(pl, pl[1:] + pl[:1]):
        za, zb = kot(D_, ax, ay), kot(D_, bx, by)
        if _gorunen_boy(ck, (ax, ay), (bx, by), za, zb, (ad,)) <= 1.0:
            continue                                        # bütünüyle başka çatının altında (saçak kenarıyla aynı kural)
        L_ = math.hypot(bx - ax, by - ay)
        if abs(za - zb) < 1e-6:
            if abs(za - m["alt_kot"]) < 1e-6:
                sac_k.append(round(L_ / 100, 3))
        else:
            yan_k.append(round(math.hypot(L_, za - zb) / 100, 3))
    ek = {}
    if uclar:
        # D-232 (`rehber.panel_kenar_saci: sundurma_saclari`; Lokman kart 8 Aralık 2026 22:13:00 UTC "Üçü de tablodaki gibi (öneri)"):
        # sundurma yan kapama panelin açık uçlarında, montaj rehberindeki gibi (uç başına ayrı parça; başka çatının saçağı altında kalsa da).
        # Köşe panelinin çaprazı (eksene paralel olmayan eğik kenar) yan değildir: orada düz mahya (kırma hattı) var. Uç, saçağa (alçak
        # kenarın kotuna) inen eğik kenardır; saçağa inmeyen eğik kenar gövdenin öne çıkan duvarının yanıdır (rehberde Z damlalık).
        zinc, kosegen = [], []
        for (ax, ay), (bx, by) in zip(pl, pl[1:] + pl[:1]):
            za, zb = kot(D_, ax, ay), kot(D_, bx, by)
            if abs(za - zb) < 1e-6:
                continue
            L_ = math.hypot(math.hypot(bx - ax, by - ay), za - zb)
            if abs(bx - ax) > 0.5 and abs(by - ay) > 0.5:
                kosegen.append(round(L_ / 100, 3))
            elif zinc and zinc[-1][1] == (ax, ay):
                zinc[-1] = [zinc[-1][0] + L_, (bx, by), min(zinc[-1][2], za, zb)]
            else:
                zinc.append([L_, (bx, by), min(za, zb)])
        ek = {"uc_yanlari_m": [round(z_[0] / 100, 3) for z_ in zinc if abs(z_[2] - m["alt_kot"]) < 1e-6], "kosegen_m": kosegen}
    return {"ad": ad, "tip": "tek_yon", "aciklik_cm": derin, "boy_cm": boy, "egim_yuzde": round(float(m["egim"]) * 100, 4),
            "sacak_cm": float(m["sacak"]), "kalkan": 0, "makas_yok": True, "mahal_paneli": True, "acik": True, "mahya_boy_cm": boy,
            "sacak_hatlari_m": sac_k, "alin_kenarlari_m": yan_k, "makas_kosu_cm": boy, **ek,
            "not": "Motor (İE-17 PR-2): açık mahalin kendi panel çatısı (hafif çelik çatı paneli; PK-07'nin veranda saçağı gibi)"}


def _serit_catilari(plan, ie: dict) -> tuple[list[dict], dict]:
    """İE-24: girintili gövdenin çatısı (`cati_serit`; çizimdeki çatının aynısı): en derin şerit ana çatı, ötekiler ona paralel cumba
    (Lokman, 30 Ekim 2026 13:49: "en uzun makasları ana makas kabul et ve diğer makasları cumba makası kabul et"; cumba makası taşan
    verandanın makası mantığıyla). Parça başına açıklık, boy ve mahya çatı tanımından; makas adedi ve baş makas sayısı tanımın makas yerlerinden
    (orta makaslar saçak duvarlarının pano eklerinde; cumbada baş makas dış uçta, iç uçta makas yok). Saçak ve alın kenarları çatının kendi
    kenarlarından (`cati_genel.cati_kur`): başka bir çatı düzleminin altında kalan kenar sayılmaz. Aynı düzlemdeki ana çatı ve cumba yüzü tek
    saçak hattıdır (o hat ana çatıya yazılır); cumbanın iç ucu ana çatının kalkan saçağının altında, kenarı sayılmaz; ana çatının cumba
    üstündeki alın kenarı sayılır. Cumbalar ana çatıya paralel: dere içi yok.

    İE-17 PR-1b/K7: açık mahalin kendi çatısı (`cati.mahal_catilari`) da bir çatı parçasıdır. Köşe kırması (AP-03) tek eğimli yüz: kenarları
    çatının kenarlarından, makasları tanımdan (kısa makaslar ve kırmadaki çapraz makas), deresi (vadi) ve kırması o parçaya yazılır (ters
    mahya ve kırma mahyası). Panel çatı (AP-09, `ust_yapi` cati_paneli) makassız açık tek yön parça (PK-07'nin veranda saçağı gibi): saçağı
    alçak kenarı, yanları başka bir çatının altında kalmayan eğik kenarları, duvar dibi yüksek kenarı (kitabın kuralı). Dönen: (parçalar,
    çatı tanımı; aşık ve kaplama yüz yüz ondan)."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union
    from . import cati_serit
    from .cati_prefabrik import PrefabrikCatiHatasi
    from .genel import cati_genel
    from .veranda import kot
    try:
        t = cati_serit.tanim(plan, ie)
    except PrefabrikCatiHatasi as e:
        raise ListeYazilmaz(f"girintili gövdenin çatısı kurulmadı: {e}") from None
    c = ie.get("cati") or {}
    s, eg = float(t["sacak"]), float(c.get("egim_yuzde", 33))
    ck = cati_genel.cati_kur(t)
    mahal = {m["ad"]: m for m in t.get("mahal_catilari", [])}

    def ortulu_nokta(mx_, my_, z, pay=0.5):
        """Plandaki nokta başka bir çatı düzleminin planında ve o düzlem orada `z + pay`'dan yüksek: nokta o çatının altında."""
        m_ = Point(mx_, my_)
        return [d["ad"] for d in ck["duzlemler"] if d["cokgen"].buffer(-0.5).contains(m_) and d["kot"]((mx_, my_)) > z + pay]

    def ortulu(e):
        """Kenarın ortası başka bir düzlemin planında ve o düzlem orada kenardan yüksek: kenar o çatının altında. Açık mahalin çatısının
        kenarı aynı yükseklikteki düzlemin planında da örtülüdür: köşe kırmasının kırma hattı ana çatının kalkan saçağının altında sürer
        (AP-03; iki yüz orada aynı kotta, kenar ana çatının saçağının altında kalır)."""
        pay = -0.5 if e["duzlemler"][0] in mahal else 0.5
        return any(a not in e["duzlemler"]
                   for a in ortulu_nokta((e["p"][0] + e["q"][0]) / 2, (e["p"][1] + e["q"][1]) / 2, sum(e["kot"]) / 2, pay))

    def gorunen(p_a, p_b, za, zb, kendi, pay=0.5) -> float:
        return _gorunen_boy(ck, p_a, p_b, za, zb, kendi, pay)

    def gorunen_sacak(e) -> float:
        """Saçak kenarının (yatay) başka çatının altında kalmayan plan boyu."""
        return gorunen(e["p"], e["q"], e["kot"][0], e["kot"][1], e["duzlemler"], -0.5 if e["duzlemler"][0] in mahal else 0.5)
    parcalar = sorted(t["parcalar"], key=lambda q: q["rol"] != "ana")              # liste ana çatıyı ilk sırada bekler
    mahya_x = {q["ad"]: abs(q["mahya"][0][1] - q["mahya"][1][1]) < 1e-6 for q in parcalar}
    ana_ad = parcalar[0]["ad"]

    def parca_adi(duzlem: str) -> str:
        return duzlem if duzlem in mahal else duzlem.rsplit(" ", 1)[0]

    def kalkan_parcasi(e):
        """Alın kenarının parçası: kenarın mahya eksenindeki yeri o parçanın saçaklı ucu (ana çatının kalkanı, cumbanın dış ucu)."""
        if e["duzlemler"][0] in mahal:
            return e["duzlemler"][0]
        for q in parcalar:
            u = e["p"][0] if mahya_x[q["ad"]] else e["p"][1]
            if any(abs(u - v) < 0.5 for v in (q["a"][0] - s, q["a"][1] + s)):
                return q["ad"]
        raise ListeYazilmaz(f"girintili gövde: alın kenarı {e['p'][:2]}–{e['q'][:2]} hiçbir çatı parçasının ucunda değil")
    adlar = [q["ad"] for q in parcalar] + list(mahal)
    sacak = {a: [] for a in adlar}
    alin = {a: [] for a in adlar}
    hat = {a: {"vadi": [], "kirma": []} for a in adlar}
    for e in ck["kenarlar"]:
        if e["tur"] in ("vadi", "kirma"):                       # iki yüzün ortak hattı: ana çatı dışındaki parçaya (mahalin çatısı, cumba)
            sahip = next((parca_adi(d) for d in e["duzlemler"] if parca_adi(d) != ana_ad), ana_ad)
            hat[sahip][e["tur"]].append(round(e["boy"] / 100, 3))
            continue
        if e["tur"] == "sacak":
            # saçak kenarı bütünüyle başka çatının altındaysa sayılmaz; bir kısmı görünüyorsa bütün boyuyla sayılır: cumbanın saçağı ana
            # çatının kalkan saçağının altında da sürer, dere ve saç duvara kadar (TK-03'ün 26,53 m'si, M-01'in testleri). Tek ölçü: kenarın
            # ortasının nereye düştüğü sonucu değiştirmez (AP-15'te cumba 27,75 cm çıkıyor, saçağının ortası ana çatının 30'luk kalkan
            # saçağının altında; saçak 57,75 cm sayılır. Eski kod bu kenarı atıp yerine cumbanın boyunu iki kez sayıyordu)
            if gorunen_sacak(e) > 1.0:
                sacak[parca_adi(e["duzlemler"][0])].append(round(e["plan_boy"] / 100, 3))
            continue
        if e["tur"] != "alin" or ortulu(e):
            continue                                            # mahya, üst uç ve başka çatının altında kalan kenar
        alin[kalkan_parcasi(e)].append(round(e["boy"] / 100, 3))          # eğik boy
    t_dis = 2 * next(d.h for d in plan.duvarlar if d.tur == "dis")
    out = []
    for q in parcalar:
        bas = sum(1 for m in q["makaslar"] if m["rol"] == "bas")
        (mx0, my0), (mx1, my1) = q["mahya"]
        out.append({"ad": q["ad"], "tip": "besik", "aciklik_cm": q["aciklik_cm"], "boy_cm": q["boy_cm"], "egim_yuzde": eg, "sacak_cm": s,
                    "kalkan": bas, "capraz": False, "cumba": q["rol"] == "cumba", "makas_adet": len(q["makaslar"]),
                    "makas_yeri": q["makas_yeri"], "mahya_boy_cm": round(math.hypot(mx1 - mx0, my1 - my0), 2),
                    "sacak_hatlari_m": sacak[q["ad"]], "alin_kenarlari_m": alin[q["ad"]],
                    "makas_kosu_cm": q["boy_cm"] - 2 * t_dis,          # boy − 2 × t_dis
                    **({"dere_ici_m": hat[q["ad"]]["vadi"]} if hat[q["ad"]]["vadi"] else {}),
                    **({"kirma_m": hat[q["ad"]]["kirma"]} if hat[q["ad"]]["kirma"] else {}),
                    **({"ic_uc_makas": sum(1 for m in q["makaslar"] if m.get("ic_uc"))}          # D-154: `cati.cumba_ic_makasi`
                       if any(m.get("ic_uc") for m in q["makaslar"]) else {}),
                    "not": "Motor (İE-24): girintili gövdenin " + ("ana çatısı" if q["rol"] == "ana" else "cumbası, ana çatıya paralel")})
    for ad, m in mahal.items():
        x0, y0, x1, y1 = m["kutu"]
        yan = m["yuksek_yan"]
        egim_x = yan in ("sol", "sag")
        boy = (y1 - y0) if egim_x else (x1 - x0)                # yüksek yan boyunca
        derin = (x1 - x0) if egim_x else (y1 - y0)              # eğim boyunca, duvardan kirişin dış yüzüne
        if m["tip"] == "kirma":
            mk = m["makaslar"]
            kisa = [x for x in mk if x["rol"] == "kisa"]
            out.append({"ad": ad, "tip": "tek_yon", "aciklik_cm": derin, "boy_cm": boy, "egim_yuzde": eg, "sacak_cm": s, "kalkan": 0,
                        "acik": True, "makas_adet": len(mk), "kisa_makas": len(kisa), "capraz_makas": len(mk) - len(kisa),
                        "makas_boy_cm": {r: max(x["plan_boy_cm"] for x in mk if x["rol"] == r) for r in {x["rol"] for x in mk}},
                        "makas_yeri": "kiriş boyunca eşit aralık", "mahya_boy_cm": boy,
                        "sacak_hatlari_m": sacak[ad], "alin_kenarlari_m": alin[ad],
                        **({"dere_ici_m": hat[ad]["vadi"]} if hat[ad]["vadi"] else {}), **({"kirma_m": hat[ad]["kirma"]} if hat[ad]["kirma"] else {}),
                        "makas_kosu_cm": boy, "not": "Motor (İE-17 PR-2): açık mahalin köşe kırması, ana çatının yüzü; kenarları çatının kenarlarından"})
            continue
        out.append(_mahal_paneli_parcasi(ad, m, ck, _sundurma_saclari(ie)))
    return out, t


def _capraz_cumba_catilari(plan, ie: dict) -> tuple[list[dict], dict]:
    """İE-17 PR-1b/K7: beşik + çıkıntılı çapraz cumba (`cati_prefabrik`, `cumbalar`; AP-22), çizimdeki çatının aynısından. Ana çatı beşik:
    açıklık ve boy kendi dikdörtgeninden, makas kitabın kuralıyla (pano koşusu ÷ 125,5 yukarı + 1; AP-22 paftası MK01–09). Cumba ana
    çatıya dik küçük beşik, taşan verandanın çapraz beşiği gibi (BK-14; PK-03): kalkanı dış ucunda, iki deresi ana çatının yüzüyle (ters
    mahya; vadi kenarları), mahyası dereler birleşene kadar. Cumba makası (yavru makas) dış ucundaki kalkan duvarının ekseninden başlar,
    125,5 arayla, derelerin birleştiği yere kadar (AP-22 paftası MK10–12: 3). Saçak, alın, mahya, vadi kenarları çatının kendi
    kenarlarından (`cati_genel.cati_kur`). Çıkıntısız cumba (alnı ana çatının saçak duvarında; AP-06, AP-13, AP-16) aynı kuralla: makas
    planı üç paftada kıyaslandı (İE-29).

    BK-45 (PC-38, D-87; 45 m² ev, AP-07 ve iki standart hâli): ikinci cumba taşan verandanın çatısıysa (`cumbalar[1].veranda`; Lokman,
    14 Kasım 2026 08:41:58 "çapraz cumba çatısını nasıl çiziyorsan öyle çiz") o da aynı kuralla bir çatı parçasıdır: makas dış kirişin
    ekseninden 125,5 arayla derelerin birleştiği yere kadar (AP-07 paftası MK09–MK10: 2), kenarları çatının kendi kenarlarından; altı açık,
    kalkanı dış kirişin üstünde (taşan verandanın beşiği gibi, `kalkan_kirisli`; D-32). Öteki çok cumbalı çatı: liste yazılmaz. Dönen:
    (parçalar, çatı tanımı; aşık ve kaplama yüz yüz ondan)."""
    from . import cati_prefabrik as CP
    from . import geometry as G
    from .genel import cati_genel
    MOD_CM = G.MOD
    c = ie.get("cati") or {}
    cumbalar = c.get("cumbalar") or []
    iki = len(cumbalar) == 2 and bool(cumbalar[1].get("veranda")) and not cumbalar[0].get("veranda")
    if len(cumbalar) != 1 and not iki:
        raise ListeYazilmaz(f"beşik + cumba: {len(cumbalar)} cumba; liste tek çapraz cumbayı ve verandanın cumbasını sayar, liste yazılmaz")
    if iki:
        return _iki_cumba_catilari(plan, ie)
    # İE-29: çıkıntısız cumba (alnı ana çatının saçak duvarında; AP-06, AP-13, AP-16) aynı kuralla. Üç evin makas planında ana makaslar
    # gövdenin bütün derinliğini geçer (AP-13 M1–M7, AP-16 MKS1–7, AP-06 MK01–08) ve cumbada iki makas var: dış uçtaki kalkan makası
    # (M8, MKS8, MK09) ve onun arkasında, derelerin birleştiği yerden önce bir makas (M9, MKS9, MK10). Motor'un sayısı aynı (dış uçtan
    # 125,5 arayla derelerin birleştiği yere kadar: 2); paftada ikinci makas kalkan makasından 46,75–87,19 cm geride ve iki ana makasın
    # arasında kısa, Motor onu 125,5 geride yavru makas boyuyla yazar (adet aynı; satırın notunda ve IE-29.md'de). Sayım kuralı dört paftada
    # tuttu: üç çıkıntısız cumba (genişlik 386,5, dereler 193,25'te birleşir: 2) ve AP-22'nin çıkıntılı cumbası (574,75, 287,4: 3). Ön
    # cephe dışındaki cumba aynı yoldan (genel motor döndürür; `cati_uretici.DONUS_CUMBA`), paftayla kıyaslanmadı.
    try:
        t = CP.cati(plan, ie)
    except CP.PrefabrikCatiHatasi as e:
        raise ListeYazilmaz(f"beşik + cumba çatı kurulmadı: {e}") from None
    s, eg = float(t["sacak"]), float(c["egim_yuzde"])
    ana_k, rs_ = CP.cumba_dikdortgenleri(c, tuple(float(v) for v in G.govde_kutusu(plan)), plan)   # tek gövde cumbasında `_cumba`nın aynısı
    cb_k = rs_[0]
    veranda_ = CP.tek_veranda_cumbasi(c)                       # D-109: cumbanın altı taşan veranda; kalkanı dış kirişin üstünde (BK-14 gibi)
    ck = cati_genel.cati_kur(t)
    parca = lambda d: "ana" if d.startswith("ana ") else "cumba"          # noqa: E731 (genel motorun cumba düzlem adları)
    k_ = {"ana": {"sacak": [], "alin": [], "mahya": [], "vadi": []}, "cumba": {"sacak": [], "alin": [], "mahya": [], "vadi": []}}
    for e in ck["kenarlar"]:
        if e["tur"] not in k_["ana"]:
            raise ListeYazilmaz(f"beşik + cumba: beklenmeyen çatı kenarı {e['tur']} ({', '.join(e['duzlemler'])})")
        sahip = "cumba" if any(parca(d) == "cumba" for d in e["duzlemler"]) else "ana"
        k_[sahip][e["tur"]].append(e)
    mahya_ana = "x" if c.get("makas_ekseni", "x") == "y" else "y"
    ax0, ay0, ax1, ay1 = ana_k
    aciklik, boy = ((ay1 - ay0), (ax1 - ax0)) if mahya_ana == "x" else ((ax1 - ax0), (ay1 - ay0))
    t_dis = 2 * next(d.h for d in plan.duvarlar if d.tur == "dis")
    h = t_dis / 2
    cephe = c["cumbalar"][0]["cephe"]
    cx0, cy0, cx1, cy1 = cb_k
    c_ac = (cx1 - cx0) if cephe in ("on", "arka") else (cy1 - cy0)
    c_cik = (cy1 - cy0) if cephe in ("on", "arka") else (cx1 - cx0)
    dis = {"on": cy0, "arka": cy1, "sol": cx0, "sag": cx1}[cephe]
    mh = k_["cumba"]["mahya"]
    if len(mh) != 1:
        raise ListeYazilmaz(f"beşik + cumba: cumbanın mahyası {len(mh)} kenar (bir beklenir)")
    eks = 1 if cephe in ("on", "arka") else 0
    birlesim = max(abs(v[eks] - dis) for v in (mh[0]["p"], mh[0]["q"]))       # dış yüzden derelerin birleştiği yere (plan)
    makas = [h + i * MOD_CM for i in range(int(math.floor((birlesim - h) / MOD_CM - 1e-9)) + 1)]
    yavru_p = CP.pafta_yavrulari(cumbalar[0])                                # BK-49 (D-116): makas planı evin paftasından (çatı tanımı aynı)
    if yavru_p is not None:
        from . import cati_capraz as CC
        try:
            makas = CC.cumba_makaslari(t, ie, plan)["uzaklik"]
        except CP.PrefabrikCatiHatasi as e:
            raise ListeYazilmaz(f"beşik + cumba: cumbanın makas planı kurulmadı: {e}") from None
    ana_mahya = sum(e["plan_boy"] for e in k_["ana"]["mahya"])
    # D-61 madde 1 (Lokman, 5 Kasım 2026 22:49, kart "Öneriyle düzelt"): ana çatının üstündeki ilk cumba makası iki ana makasa oturan kısa
    # makastır (AP-06 paftası; `kurallar/yerlesim/prefabrik.json › cumba_yavru_makasi`). Boyu çatının tanımından (`cati_capraz.tanim`, kart
    # modeli ve montaj rehberi aynı makası okur; D-28 tek kaynak): uçlar arası. Tanım kurulamazsa (çıkıntılı cumba) ya da kural o evde
    # kurulamazsa (uyarı) makas eskisi gibi yavru makas boyuyla.
    from . import cati_capraz as CC
    try:
        tn = CC.tanim(plan, ie)
        kisa = [round(m_["uclar"][1] - m_["uclar"][0], 2) for m_ in tn["parcalar"][1]["makaslar"] if m_.get("uclar")]
    except CP.PrefabrikCatiHatasi:
        kisa = []
    if yavru_p is not None:                                                  # BK-49: yavru makasın boyu paftadan (`yavru_makaslari_cm`)
        kisa = list(yavru_p)
    # D-61 madde 2 (D-53 madde 8; Lokman, 5 Kasım 2026 12:51 ve kart 22:49): ana makaslar cumba makasının arkasına çekilince
    # (`ana_makas: "cumba_makasindan"`) cumbanın kısa yan saçağının inişi duvar tarafındaki ucunda; o uçta ana çatının saçağının deresi
    # başlıyorsa (cumba ile verandanın köşesi) iki dere tek inişte birleşir (kart modeli `yerlesim/serit.dere` ile aynı kural).
    birlesen = 0
    if CP.ana_geri_cm(c, plan) is not None:
        hatlar_ = k_["ana"]["sacak"] + k_["cumba"]["sacak"]
        for e in k_["cumba"]["sacak"]:
            ic_ = 1.0 if cephe in ("on", "sol") else -1.0     # dış yüzden içeri yön; iç uç evin tarafındaki (öteki uç saçağın ucu)
            P_ = max((e["p"], e["q"]), key=lambda v: ic_ * v[1 if cephe in ("on", "arka") else 0])
            birlesen += any(math.hypot(P_[0] - u[0], P_[1] - u[1]) < 1.0 for e2 in hatlar_ if e2 is not e for u in (e2["p"], e2["q"]))
    out = [{"ad": "ana çatı", "tip": "besik", "aciklik_cm": aciklik, "boy_cm": boy, "egim_yuzde": eg, "sacak_cm": s, "kalkan": 2,
            "mahya_boy_cm": round(ana_mahya, 2), "sacak_hatlari_m": [round(e["plan_boy"] / 100, 3) for e in k_["ana"]["sacak"]],
            "alin_kenarlari_m": [round(e["boy"] / 100, 3) for e in k_["ana"]["alin"]], "makas_kosu_cm": boy - 2 * t_dis,
            "not": "Motor (İE-17): beşik + çapraz cumbanın ana çatısı; kenarları çatının kenarlarından"},
           {"ad": "cumba", "tip": "besik", "aciklik_cm": c_ac, "boy_cm": c_cik, "egim_yuzde": eg, "sacak_cm": s, "kalkan": 1, "capraz": True,
            "makas_adet": len(makas), "makas_yeri": f"kalkan duvarının ekseninden {sy(MOD_CM)} arayla, derelerin birleştiği yere ({sy(round(birlesim, 1))} cm) kadar",
            "mahya_boy_cm": round(mh[0]["plan_boy"], 2), "sacak_hatlari_m": [round(e["plan_boy"] / 100, 3) for e in k_["cumba"]["sacak"]],
            "alin_kenarlari_m": [round(e["boy"] / 100, 3) for e in k_["cumba"]["alin"]],
            "dere_ici_m": [round(e["boy"] / 100, 3) for e in k_["cumba"]["vadi"]], "makas_kosu_cm": birlesim,
            **({"cikintisiz": True} if float(cumbalar[0].get("cikinti_cm", 0)) == 0 and not veranda_ else {}),
            **({"kalkan_kirisli": True, "acik": True} if veranda_ else {}),
            **({"kisa_makaslar_cm": kisa} if kisa else {}), **({"kose_inisi_birlesen": birlesen} if birlesen else {}),
            **({"yavru_paftadan": True} if yavru_p is not None else {}),
            "not": "Motor (İE-17): ana çatıya dik çapraz cumba (taşan verandanın çapraz beşiği gibi); iki deresi ana çatının yüzüyle"}]
    if yavru_p is not None:
        out[1]["makas_yeri"] = (f"evin paftasındaki makas planı (D-116): kalkan duvarının ekseninden {sy(MOD_CM)} arayla {len(makas)} makas")
    for m in t.get("mahal_catilari") or []:                                  # BK-102 (D-193): gömme verandanın tek eğimli paneli (AP-09'un parçası)
        out.append(_mahal_paneli_parcasi(m["ad"], m, ck, _sundurma_saclari(ie)))
    return out, t


def _iki_cumba_catilari(plan, ie: dict) -> tuple[list[dict], dict]:
    """BK-45 (PC-38): beşik + gövdenin çapraz cumbası + taşan verandanın cumbası (`cati_prefabrik.cumba_dikdortgenleri`, `_iki_cumba`;
    45 m² ev AP-07: yatak odasının öndeki cumbası ve arkadaki sundurma). Her cumba `_capraz_cumba_catilari`'nın tek cumbasının kuralıyla:
    makas dış uçtaki kalkanın ekseninden 125,5 arayla derelerin birleştiği yere kadar; saçak, alın, mahya ve vadi kenarları çatının kendi
    kenarlarından (`cati_genel.cati_kur`), her kenar o kenarın yüzünün sahibine. Verandanın cumbası açık çatı parçasıdır: altında duvar yok,
    kalkanı dış kirişin üstünde (`kalkan_kirisli`; baş makas omegası ve betopanı taşan verandanın beşiği gibi, D-32). Paftayla kıyas
    (AP-07 MK01–MK13): yatak odasının cumbası 3 (MK11–MK13), sundurma 2 (MK09–MK10)."""
    from . import cati_prefabrik as CP
    from . import geometry as G
    from . import veranda as VR
    from .genel import cati_genel
    MOD_CM = G.MOD
    c = ie.get("cati") or {}
    cumbalar = c["cumbalar"]
    try:
        t = CP.cati(plan, ie)
        ana_k, rs = CP.cumba_dikdortgenleri(c, tuple(float(v) for v in G.govde_kutusu(plan)), plan)
    except CP.PrefabrikCatiHatasi as e:
        raise ListeYazilmaz(f"beşik + iki cumba çatı kurulmadı: {e}") from None
    if len(rs) != 2:
        raise ListeYazilmaz(f"beşik + iki cumba: {len(rs)} cumba dikdörtgeni (iki beklenir); liste yazılmaz")
    s, eg = float(t["sacak"]), float(c["egim_yuzde"])
    ck = cati_genel.cati_kur(t)

    def parca(d: str):
        if d.startswith("ana "):
            return "ana"
        if d.startswith("cumba 2 "):                                      # `cati_prefabrik._iki_cumba`: verandanın cumbası
            return 1
        if d.startswith("cumba "):
            return 0
        raise ListeYazilmaz(f"beşik + iki cumba: tanınmayan çatı yüzü {d}; liste yazılmaz")
    turler = ("sacak", "alin", "mahya", "vadi")
    k_ = {sahip: {tr: [] for tr in turler} for sahip in ("ana", 0, 1)}
    for e in ck["kenarlar"]:
        if e["tur"] not in turler:
            raise ListeYazilmaz(f"beşik + iki cumba: beklenmeyen çatı kenarı {e['tur']} ({', '.join(e['duzlemler'])})")
        sahipler = {parca(d) for d in e["duzlemler"]} - {"ana"}
        if len(sahipler) > 1:
            raise ListeYazilmaz(f"beşik + iki cumba: iki cumbanın ortak kenarı ({', '.join(e['duzlemler'])}); liste yazılmaz")
        k_[sahipler.pop() if sahipler else "ana"][e["tur"]].append(e)
    mahya_ana = "x" if c.get("makas_ekseni", "x") == "y" else "y"
    ax0, ay0, ax1, ay1 = ana_k
    aciklik, boy = ((ay1 - ay0), (ax1 - ax0)) if mahya_ana == "x" else ((ax1 - ax0), (ay1 - ay0))
    t_dis = 2 * next(d.h for d in plan.duvarlar if d.tur == "dis")
    h = t_dis / 2
    out = [{"ad": "ana çatı", "tip": "besik", "aciklik_cm": aciklik, "boy_cm": boy, "egim_yuzde": eg, "sacak_cm": s, "kalkan": 2,
            "mahya_boy_cm": round(sum(e["plan_boy"] for e in k_["ana"]["mahya"]), 2),
            "sacak_hatlari_m": [round(e["plan_boy"] / 100, 3) for e in k_["ana"]["sacak"]],
            "alin_kenarlari_m": [round(e["boy"] / 100, 3) for e in k_["ana"]["alin"]], "makas_kosu_cm": boy - 2 * t_dis,
            "not": "Motor (BK-45): beşik + iki cumbanın ana çatısı; kenarları çatının kenarlarından"}]
    veranda_ad = {v["ad"]: v for v in plan.dis_verandalar}
    for i, (cb, rect) in enumerate(zip(cumbalar, rs)):
        cephe = cb["cephe"]
        cx0, cy0, cx1, cy1 = rect
        c_ac = (cx1 - cx0) if cephe in ("on", "arka") else (cy1 - cy0)
        c_cik = (cy1 - cy0) if cephe in ("on", "arka") else (cx1 - cx0)
        dis = {"on": cy0, "arka": cy1, "sol": cx0, "sag": cx1}[cephe]
        mh = k_[i]["mahya"]
        if len(mh) != 1:
            raise ListeYazilmaz(f"beşik + iki cumba: {i + 1}. cumbanın mahyası {len(mh)} kenar (bir beklenir)")
        eks = 1 if cephe in ("on", "arka") else 0
        birlesim = max(abs(v[eks] - dis) for v in (mh[0]["p"], mh[0]["q"]))     # dış yüzden derelerin birleştiği yere (plan)
        v = veranda_ad.get(cb.get("veranda")) if cb.get("veranda") else None
        if cb.get("veranda") and v is None:
            raise ListeYazilmaz(f"beşik + iki cumba: verandanın cumbası {cb['veranda']} planda taşan veranda değil; liste yazılmaz")
        h_ = VR.KIRIS_CM / 2 if v else h                                  # ilk makas kalkan duvarının ya da dış kirişin ekseninde
        makas = [h_ + j * MOD_CM for j in range(int(math.floor((birlesim - h_) / MOD_CM - 1e-9)) + 1)]
        ortak = {"tip": "besik", "aciklik_cm": c_ac, "boy_cm": c_cik, "egim_yuzde": eg, "sacak_cm": s, "kalkan": 1, "capraz": True,
                 "makas_adet": len(makas),
                 "pafta_kaynagi": f"45 m² paftası (AP-07) {'MK09–MK10: 2' if v else 'MK11–MK13: 3'} tuttu",
                 "makas_yeri": (f"{'dış kirişin' if v else 'kalkan duvarının'} ekseninden {sy(MOD_CM)} arayla, derelerin birleştiği yere "
                                f"({sy(round(birlesim, 1))} cm) kadar"),
                 "mahya_boy_cm": round(mh[0]["plan_boy"], 2), "sacak_hatlari_m": [round(e["plan_boy"] / 100, 3) for e in k_[i]["sacak"]],
                 "alin_kenarlari_m": [round(e["boy"] / 100, 3) for e in k_[i]["alin"]],
                 "dere_ici_m": [round(e["boy"] / 100, 3) for e in k_[i]["vadi"]], "makas_kosu_cm": birlesim,
                 # makasların plandaki yeri (3B modeli aynı yeri okur, D-28): cumbanın ekseninde, dış yüzden gövdeye doğru
                 "makas_konum_cm": {"eksen": "y" if eks == 1 else "x",
                                    "degerler": [round(dis + (1 if cephe in ("on", "sol") else -1) * m, 2) for m in makas]}}
        if v:
            out.append({"ad": f"{_kucuk(v['ad'])} çatısı", **ortak, "kalkan_kirisli": True, "acik": True,
                        "not": "Motor (BK-45, PC-38): taşan verandanın çatısı ana çatının cumbası; iki deresi ana çatının yüzüyle, kalkanı dış kirişin üstünde"})
        elif CP.ana_geri_cm(c, plan) is not None:
            # D-215 (BK-120; Lokman, kart 7 Aralık 2026 11:16:21 "Doğru, böyle olsun"): ana makaslar cumba makasından geri çekilen
            # çıkıntısız cumba + karşı yüzde verandanın cumbası. Gövdenin cumbası tek cumbalı çatıdaki satırın aynısı (D-47, D-61; yüzleri ve
            # o cephedeki kenarlar iki çatıda aynı); öteki evlerin listesi bu yoldan geçmez.
            tek, _ = _capraz_cumba_catilari(plan, {**ie, "cati": {**c, "cumbalar": [cb]}})
            out.append(tek[1])
        else:
            out.append({"ad": "cumba", **ortak,
                        "not": "Motor (BK-45): ana çatıya dik çapraz cumba (taşan verandanın çapraz beşiği gibi); iki deresi ana çatının yüzüyle"})
    return out, t


def _tek_uclu_kirma_catilari(plan, ie: dict) -> tuple[list[dict], dict]:
    """İE-29 (AP-27): tek uçlu kırma (bir ucu kalkan, öteki ucu kırma yüzü; `cati_prefabrik`, `kalkan_ucu`), çizimdeki çatının aynısından.
    Saçak, alın, mahya ve kırma hatları çatının kendi kenarlarından (`cati_genel.cati_kur`); kaplama ve aşık yüz yüz çatı tanımından.

    Makas planı AP-27 paftasından (makas ve panel yerleşim planı, MK1–MK25, P1–P6): ana makaslar mahyaya paralel, kalkan duvarından kırma
    yüzünün saçağına kadar bütün boyu geçer; kalkan duvarının pano koşusunda eşit aralıkla, aralık sayısı koşu ÷ 125,5 yukarı,
    ana makas aralık − 1 (paftada MK1–MK7: 7, ortadaki mahyada). Saçağa bakan iki dış bantta (saçak duvarından ilk ana makasa) kısa makaslar
    mahyaya dik, kalkan duvarından 125,5 arayla kırma hattına kadar: bant başına (boy − bant − yarım duvar) ÷ 125,5 yukarı + 1 (MK8–MK14,
    MK17–MK23: 7 + 7). Her kırma köşesinde bir çapraz makas (MK15, MK24) ve bir köşe kısa makası (MK16, MK25). Ana makasların arasındaki
    bantlar çatı paneli (P1–P6: ana − 1; paftadaki YP1–YP6 aynı panellerin yan görünüşü). Kural tek paftayla kıyaslandı (AP-27: 25 makas);
    iki ucu kırma çatı (AP-01, paftada 29) bu kuralla tutmuyor, orada liste yazılmaz."""
    from . import cati_prefabrik as CP
    from . import geometry as G
    from .genel import cati_genel
    MOD_CM = G.MOD
    c = ie.get("cati") or {}
    try:
        t = CP.cati(plan, ie)
    except CP.PrefabrikCatiHatasi as e:
        raise ListeYazilmaz(f"tek uçlu kırma çatı kurulmadı: {e}") from None
    if len(t["kalkanlar"]) != 1 or len(t["duzlemler"]) != 3:
        raise ListeYazilmaz(f"tek uçlu kırma: {len(t['kalkanlar'])} kalkan, {len(t['duzlemler'])} yüz (bir kalkan, üç yüz beklenir); liste yazılmaz")
    s, eg = float(t["sacak"]), float(c["egim_yuzde"])
    ck = cati_genel.cati_kur(t)
    kn = {"sacak": [], "alin": [], "mahya": [], "kirma": []}
    for e in ck["kenarlar"]:
        if e["tur"] not in kn:
            raise ListeYazilmaz(f"tek uçlu kırma: beklenmeyen çatı kenarı {e['tur']} ({', '.join(e['duzlemler'])})")
        kn[e["tur"]].append(e)
    if len(kn["mahya"]) != 1 or len(kn["kirma"]) != 2:
        raise ListeYazilmaz(f"tek uçlu kırma: {len(kn['mahya'])} mahya, {len(kn['kirma'])} kırma hattı (bir ve iki beklenir); liste yazılmaz")
    kl = t["kalkanlar"][0]
    gx0, gy0, gx1, gy1 = (float(v) for v in G.govde_kutusu(plan))
    Lk = float(kl["aralik"][1] - kl["aralik"][0])                     # kalkan duvarı (mahyaya dik)
    Lm = (gx1 - gx0) if kl["eksen"] == "x" else (gy1 - gy0)            # mahya yönünde gövde boyu
    t_dis = 2 * next(d.h for d in plan.duvarlar if d.tur == "dis")
    h = t_dis / 2
    n_ara = int(math.ceil((Lk - 2 * h) / MOD_CM - 1e-9))
    ana = n_ara - 1
    bant = h + (Lk - 2 * h) / n_ara                                    # saçak duvarının dış yüzünden ilk ana makasa
    kisa_bant = int(math.ceil((Lm - bant - h) / MOD_CM - 1e-9)) + 1
    if ana < 1 or kisa_bant < 1:
        raise ListeYazilmaz(f"tek uçlu kırma: kalkan {sy(Lk)} cm, boy {sy(Lm)} cm; makas planı kurulmadı")
    capraz = len(kn["kirma"])
    uc_ = Counter((round(v[0], 1), round(v[1], 1)) for e in kn["sacak"] for v in (e["p"], e["q"]))   # derenin uçları: köşede iki saçak buluşur
    out = [{"ad": "ana çatı", "tip": "kirma", "aciklik_cm": Lk, "boy_cm": Lm, "egim_yuzde": eg, "sacak_cm": s, "kalkan": 1,
            "mahya_boy_cm": round(kn["mahya"][0]["plan_boy"], 2),
            "sacak_hatlari_m": [round(e["plan_boy"] / 100, 3) for e in kn["sacak"]],
            "alin_kenarlari_m": [round(e["boy"] / 100, 3) for e in kn["alin"]],
            "kirma_m": [round(e["boy"] / 100, 3) for e in kn["kirma"]], "makas_kosu_cm": Lk - 2 * t_dis,
            "kirma_makas": {"ana": ana, "kisa": 2 * kisa_bant, "capraz": capraz, "kose_kisa": capraz, "aralik": n_ara, "kosu_cm": round(Lk - 2 * h, 2),
                            "bant_cm": round(bant, 2), "kisa_bant": kisa_bant,
                            "boy_cm": {"ana": round(Lm + s, 2), "kisa": round(bant + s, 2), "capraz": round((bant + s) * math.sqrt(2), 2)}},
            "cati_paneli": ana - 1,
            "kaplama_alani_m2": round(ck["yuzey_m2"], 3), "plan_m2": round(ck["plan_m2"], 3), "dere_serbest_uc": sum(1 for n in uc_.values() if n == 1),
            "not": "Motor (İE-29): tek uçlu kırma; kenarları çatının kenarlarından, makas planı AP-27 paftasından"}]
    return out, t


def _iki_uclu_kirma_catilari(plan, ie: dict) -> tuple[list[dict], dict]:
    """İE-33 (AP-01): iki ucu kırma (dörtomuz) çatı, çizimdeki çatının aynısından (`cati_prefabrik`; uç yüzlerin eğimi `kirma_egimleri`).
    Saçak, mahya ve kırma hatları çatının kendi kenarlarından (`cati_genel.cati_kur`); alın ve kalkan yok; kaplama ve aşık yüz yüz çatı
    tanımından (tek uçlu kırmanınki gibi).

    Makas planı AP-01 paftasından (makas ve dere yerleşim planı, M01–M29, CP1–CP6; Lokman çizimi 6 Kasım 2026 21:23'te onayladı):
    ana makaslar mahyaya dik, ön saçaktan arka saçağa bütün açıklığı geçer; yerleri kesintisiz saçak duvarının pano eklemleri (paftada arka
    duvar: 130,5 … 1260, yarım panoların eklemleri dahil), uç duvarların dış yüzünden en az bir pano (125,5) içeride (M10–M20: 11; 1322,75
    uç duvara 77 cm, makas yok). Her kırma ucunda kısa makaslar mahyaya paralel, uç duvardan ilk ana makasa: uç duvarın pano eklemlerinde
    (duvarsız açık kısımda 125,5 arayla sürer; kırma noktasına yarım panodan yakın eklem sayılmaz: solda 864,5, kırma noktası 871,9) ve
    kırma hattının ilk ana makası kestiği iki noktada (M02–M08, M22–M28: 7 + 7). Her köşede
    saçak köşesinden kırma hattı boyunca ilk ana makasa bir çapraz makas (M01, M09, M21, M29). Kırma ucunun üçgen yüzü altında iki ana
    makasın arasındaki göz çatı paneli (CP1–CP6; gözün ortası mahyanın ucundan dışarıda). Kural tek paftayla kıyaslandı (29 makas, 6
    panel). Mahya y boyunca (BK-45, 87 m² kırma) aynı kural 90° dönmüş; `kirma_makas › mahya` "y" (yoksa x), `ana_x_cm` mahya ekseninde.
    Uç bandı 1,5 panodan genişse ilk ana makas mahyanın ucuyla uç arasındaki en yakın duvarın üstünde (D-114; Lokman 16 Kasım 2026: 87 m²'de
    ön uç 330'daki duvar); duvar da yoksa uç duvarın dış yüzünden 125,5 içeride bir ana makas daha (D-166; 67 m² 2+1, arka uç). Paftanın
    dışında kalanda liste yazılmaz (geometri hakemi, 6 Kasım): girintili gövde; taşan veranda (verandanın çatısı kırmayla kıyaslanmadı); iki
    ana makasın arası 125,5'ten geniş (saçak duvarında geniş pano); iki kısa makasın arası 1,5 panodan (188,25) geniş. Yalnız
    `cati.genis_pencere_makasi: "ortada"` yazan evde uç duvardaki 251'lik pencere panosunun ortası da kısa makas yeridir (D-289)."""
    from . import cati_prefabrik as CP
    from . import geometry as G
    from .genel import cati_genel
    MOD_CM = G.MOD
    c = ie.get("cati") or {}
    if plan.girintili:
        raise ListeYazilmaz("iki uçlu kırma: girintili gövde; makas planı yalnız dikdörtgen gövdenin paftasıyla kıyaslandı (AP-01), liste yazılmaz")
    if plan.dis_verandalar:
        raise ListeYazilmaz("iki uçlu kırma: taşan veranda; verandanın çatısı kırmayla kıyaslanmadı (AP-01'de yok), liste yazılmaz")
    try:
        par = CP.parapet(ie)                                            # BK-152 (D-260): parapetli kırma; anahtarsız İş Emri aynen
        genis_pencere = CP.genis_pencere_makasi(ie)                     # BK-169 (D-289): anahtarsız İş Emri aynen
        t = CP.cati(plan, ie, parapetli=par is not None)
    except CP.PrefabrikCatiHatasi as e:
        raise ListeYazilmaz(f"iki uçlu kırma çatı kurulmadı: {e}") from None
    if t["kalkanlar"] or len(t["duzlemler"]) != 4:
        raise ListeYazilmaz(f"iki uçlu kırma: {len(t['kalkanlar'])} kalkan, {len(t['duzlemler'])} yüz (kalkansız dört yüz beklenir); liste yazılmaz")
    s, eg = float(t["sacak"]), float(c["egim_yuzde"])
    ck = cati_genel.cati_kur(t)
    kn = {"sacak": [], "mahya": [], "kirma": []}
    for e in ck["kenarlar"]:
        if e["tur"] not in kn:
            raise ListeYazilmaz(f"iki uçlu kırma: beklenmeyen çatı kenarı {e['tur']} ({', '.join(e['duzlemler'])})")
        kn[e["tur"]].append(e)
    if len(kn["sacak"]) != 4 or len(kn["mahya"]) != 1 or len(kn["kirma"]) != 4:
        raise ListeYazilmaz(f"iki uçlu kırma: {len(kn['sacak'])} saçak, {len(kn['mahya'])} mahya, {len(kn['kirma'])} kırma hattı "
                            "(dört, bir ve dört beklenir); liste yazılmaz")
    mh = kn["mahya"][0]
    if abs(mh["p"][1] - mh["q"][1]) <= 1e-6:
        i = 0                                                           # mahya x boyunca (AP-01 paftası)
    elif abs(mh["p"][0] - mh["q"][0]) <= 1e-6:
        i = 1                                                           # BK-45: mahya y boyunca; aynı kural 90° dönmüş (x ↔ y)
    else:
        raise ListeYazilmaz("iki uçlu kırma: mahya eksenlere paralel değil; liste yazılmaz")
    j = 1 - i
    kutu = tuple(float(v) for v in G.govde_kutusu(plan))
    gx0, gy0, gx1, gy1 = kutu
    W_, D_ = gx1 - gx0, gy1 - gy0
    g0, g1 = kutu[i], kutu[i + 2]                                       # mahya yönünde gövdenin uçları (kırma uçları)
    h0, h1 = kutu[j], kutu[j + 2]                                       # mahyaya dik yönde gövdenin kenarları (saçak duvarları)
    boy_, aciklik_ = (W_, D_) if i == 0 else (D_, W_)
    eksen, dik = ("x", "y") if i == 0 else ("y", "x")
    ax0, ax1 = sorted((float(mh["p"][i]), float(mh["q"][i])))           # mahyanın uçları (kırma uçlarının tepesi)
    t_dis = 2 * next(d.h for d in plan.duvarlar if d.tur == "dis")
    sacak_d = [d for d in plan.duvarlar if d.tur == "dis" and d.yon == eksen and d.panolar]
    if not sacak_d:
        raise ListeYazilmaz("iki uçlu kırma: saçak duvarı yok; liste yazılmaz")
    sd = max(sacak_d, key=lambda d: (d.panolar[-1].a1 - d.panolar[0].a0, -d.id))   # kesintisiz saçak duvarı (paftada arka)
    ana_x = [round(p.a1, 2) for p in sorted(sd.panolar, key=lambda p: p.a0)[:-1]
             if p.a1 - g0 >= MOD_CM - 1e-6 and g1 - p.a1 >= MOD_CM - 1e-6]
    # D-131 (BK-59; Lokman 19 Kasım 2026 21:49:23, 120 m² eskizine yorum: "çapraz makasları tam kırılma noktasını geçmiyorsa daha önce seninle
    # konuşmuştuk bina duvarının üzerine al"): ana çatının örttüğü verandada kırma ucu duvarsızdır. Uçta dış duvar yoksa ilk ana makas uca en
    # yakın, mahyaya dik dış duvarın (gövdenin duvarı) üstünde; kırma noktası o duvarla uç arasındaysa kural yok.
    acik_uc = {}
    for k_uc, kenar_x in enumerate((g0, g1)):
        if any(d.tur == "dis" and d.yon == dik and abs(abs(d.c - kenar_x) - d.h) < 1e-6 for d in plan.duvarlar):
            continue
        govde = [d.c for d in plan.duvarlar if d.tur == "dis" and d.yon == dik and d.panolar
                 and (d.c < (ana_x[0] if ana_x else g1) if k_uc == 0 else d.c > (ana_x[-1] if ana_x else g0))]
        if not govde:
            continue
        acik_uc[k_uc] = min(govde, key=lambda c_: abs(c_ - kenar_x))
    ana_x = sorted(set(ana_x) | {round(v, 2) for v in acik_uc.values()})
    if len(ana_x) < 2 or not (ana_x[0] < ax0 and ana_x[-1] > ax1):
        raise ListeYazilmaz(f"iki uçlu kırma: ana makas yerleri {ana_x} kırma uçlarını ({sy(ax0)}, {sy(ax1)}) geçmiyor; liste yazılmaz")
    aralik = max(b - a for a, b in zip(ana_x, ana_x[1:]))
    if aralik > MOD_CM + 1e-6:                                          # paftada en çok bir pano; geniş panoda makas yeri paftayla kıyaslanmadı
        raise ListeYazilmaz(f"iki uçlu kırma: iki ana makasın arası {sy(aralik)} cm, 125,5'ten geniş (saçak duvarında geniş pano); liste yazılmaz")

    # D-114 (Lokman, 16 Kasım 2026; 87 m² kırma): uç bandı 1,5 panodan genişse ilk ana makas, mahyanın ucuyla (Lokman'ın "kırma noktası")
    # uç arasındaki, mahyanın ucuna en yakın duvarın üstünde: "tam bu işaretli noktanın aşağı tarafına yakınsa o duvardan başlardım".
    # Duvar mahyaya dik (iç ya da dış), saçak duvarının bir pano ekinde ve bugünkü ilk ana makastan içeride; yoksa liste yazılmaz.
    duvarda = {}
    for k_uc, (tepe, kenar_x) in enumerate(((ax0, g0), (ax1, g1))):
        xf = ana_x[0] if k_uc == 0 else ana_x[-1]
        if abs(xf - kenar_x) <= 1.5 * MOD_CM + 1e-6:
            continue
        adaylar = sorted({x for x in ana_x for d in plan.duvarlar if d.yon == dik and abs(d.c - x) <= d.h + 1e-6
                          and (xf < x < tepe if k_uc == 0 else tepe < x < xf)}, key=lambda x: abs(tepe - x))
        if not adaylar:
            continue                                                    # bant denetimi aşağıda liste yazmaz (K21)
        duvarda[k_uc] = adaylar[0]
    for k_uc, x in acik_uc.items():                                     # D-131: duvarsız uçta ilk ana makas gövdenin duvarında
        duvarda[k_uc] = round(x, 2)
    # D-166 (BK-90; Lokman kartı 28 Kasım 2026 10:46:26 "Eskizdeki gibi, aynı durumdaki her evde"; 67 m² 2+1): uç bandı 1,5 panodan geniş
    # kalır ve uçta D-114/D-131 duvarı yoksa (uca bir panodan yakın pano eki makas almaz) uç duvarın dış yüzünden 125,5 içeride bir ana makas
    # daha; kısa makaslar o makasa kadar. Bugün listesi yazılan kırmalar aynen (bant zaten 1,5 panodan dar).
    for k_uc, kenar_x in enumerate((g0, g1)):
        xf = ana_x[0] if k_uc == 0 else ana_x[-1]
        if k_uc in duvarda or abs(xf - kenar_x) <= 1.5 * MOD_CM + 1e-6:
            continue
        ana_x = sorted(set(ana_x) | {round(kenar_x + MOD_CM if k_uc == 0 else kenar_x - MOD_CM, 2)})
        aralik = max(b - a for a, b in zip(ana_x, ana_x[1:]))       # bant 251'den genişse yeni makasla öncekinin arası da geniş (K21)
        if aralik > MOD_CM + 1e-6:
            raise ListeYazilmaz(f"iki uçlu kırma: uçtaki yeni ana makasla öncekinin arası {sy(aralik)} cm, 125,5'ten geniş; liste yazılmaz")
    if duvarda:
        ana_x = [x for x in ana_x if (0 not in duvarda or x >= duvarda[0] - 1e-6) and (1 not in duvarda or x <= duvarda[1] + 1e-6)]

    def _kesisim(e, x):                                                 # kırma hattının mahya eksenindeki x'te öteki koordinatı (çatının kendi kenarından)
        p_, q_ = e["p"], e["q"]
        return p_[j] + (x - p_[i]) / (q_[i] - p_[i]) * (q_[j] - p_[j])

    uc_adlari = ("sol", "sağ") if i == 0 else ("ön", "arka")
    uclar = []
    for k_uc, (ad_, xf, tepe, kenar_x) in enumerate(((uc_adlari[0], ana_x[0], ax0, g0), (uc_adlari[1], ana_x[-1], ax1, g1))):
        hatlar = [e for e in kn["kirma"] if any(abs(v[i] - tepe) < 1e-6 for v in (e["p"], e["q"]))]
        if len(hatlar) != 2:
            raise ListeYazilmaz(f"iki uçlu kırma: {ad_} uçta {len(hatlar)} kırma hattı (iki beklenir); liste yazılmaz")
        y_lo, y_hi = sorted(_kesisim(e, xf) for e in hatlar)
        uc_d = [d for d in plan.duvarlar if d.tur == "dis" and d.yon == dik and abs(abs(d.c - kenar_x) - d.h) < 1e-6]
        J = sorted({round(p.a1, 2) for d in uc_d for p in sorted(d.panolar, key=lambda p: p.a0)[:-1]})
        if not J and k_uc in acik_uc:                                   # D-131: duvarsız uçta kısa makaslar karşı uç duvarının eklemlerinde (pafta)
            ot = g1 if k_uc == 0 else g0
            J = sorted({round(p.a1, 2) for d in plan.duvarlar if d.tur == "dis" and d.yon == dik and abs(abs(d.c - ot) - d.h) < 1e-6
                        for p in sorted(d.panolar, key=lambda p: p.a0)[:-1]})
        if par is not None:                                             # D-260: kısa makaslar 125,5 arayla (Lokman 19 Aralık 2026 17:01:21 UTC
            J, y_ = [], h0 + t_dis + MOD_CM                             # "aynı prefabrik mantığıyla 125,5 cm aralıklarla"); geniş pano yeri değiştirmez
            while y_ < h1 - MOD_CM / 2:
                J.append(round(y_, 2)); y_ += MOD_CM
        if not J:
            raise ListeYazilmaz(f"iki uçlu kırma: {ad_} uç duvarında pano eklemi yok; liste yazılmaz")
        izgara = set(J)
        orta = []
        if genis_pencere:                                               # D-289: 251'lik pencere panosunun ortası (içinde pano eki yok)
            n_ = CP.GENIS_PENCERE_MAKASI["pencere_panosu_pano"]
            orta = [round((p.a0 + p.a1) / 2, 2) for d in uc_d for p in d.panolar
                    if p.acilim is not None and p.acilim.tur == "pencere" and abs(p.a1 - p.a0 - n_ * MOD_CM) < 1e-3]
            izgara |= set(orta)
        y_ = J[0] - MOD_CM
        while y_ > y_lo:                                                # duvarsız açık kısımda (veranda) eklem 125,5 arayla sürer
            izgara.add(round(y_, 2)); y_ -= MOD_CM
        y_ = J[-1] + MOD_CM
        while y_ < y_hi:
            izgara.add(round(y_, 2)); y_ += MOD_CM
        kisa_y = sorted(v for v in izgara if y_lo + MOD_CM / 2 < v < y_hi - MOD_CM / 2)   # kırma noktasına yarım panodan yakın eklemde ayrı makas yok
        if set(orta) - set(kisa_y):                                     # eskizde yok: panonun ortası kırma noktasına yarım panodan yakın (K21)
            raise ListeYazilmaz(f"iki uçlu kırma: {ad_} uçta 251'lik pencere panosunun ortası kırma noktasına yarım panodan yakın; makas yeri "
                                "eskizde yok (D-289), liste yazılmaz")
        bant = abs(xf - kenar_x)
        if par is not None:                                             # D-260: kısa makas yalnız ızgarada; kırma noktasında ayrı makas yok
            kisa_y = [v for v in J if y_lo - MOD_CM / 2 < v < y_hi + MOD_CM / 2]
        sira = [y_lo, *kisa_y, y_hi] if par is None else [h0, *kisa_y, h1]
        genis = max(bant, *(b - a for a, b in zip(sira, sira[1:])))
        if k_uc in duvarda:                                             # D-114: bant duvara kadar; yalnız kısa makas arası denetlenir
            genis = max([0.0, *(b - a for a, b in zip(sira, sira[1:]))])
        if genis > 1.5 * MOD_CM + 1e-6:                                 # paftada uç bandı 130,5 ve 140, kısa makas arası en çok 132,9
            raise ListeYazilmaz(f"iki uçlu kırma: {ad_} uçta bant ya da kısa makas arası {sy(genis)} cm, 1,5 panodan geniş; liste yazılmaz")
        capraz = [math.hypot(bant + s, yv - (h0 - s)) if yv - h0 < h1 - yv else math.hypot(bant + s, (h1 + s) - yv) for yv in (y_lo, y_hi)]
        panel = sum(1 for a, b in zip(ana_x, ana_x[1:]) if ((a + b) / 2 < tepe if k_uc == 0 else (a + b) / 2 > tepe))
        if par is not None:
            uclar.append({"uc": ad_, "bant_cm": round(bant, 2), "kisa": len(kisa_y), "kisa_y_cm": list(kisa_y), "kisa_boy_cm": round(bant + s, 2),
                          "capraz_boy_cm": [round(math.hypot(bant + s, bant + s), 2)] * 2, "cati_paneli": panel,
                          "kesik": 1 if abs(tepe - xf) > MOD_CM / 2 else 0,
                          "ilk_kisa_cm": round(min(min(kisa_y) - h0, h1 - max(kisa_y)), 2) if kisa_y else round(bant, 2)})
            continue
        uclar.append({"uc": ad_, "bant_cm": round(bant, 2), "kisa": len(kisa_y) + 2, "kisa_y_cm": [round(y_lo, 2), *kisa_y, round(y_hi, 2)],
                      "kisa_boy_cm": round(bant + s, 2), "capraz_boy_cm": [round(v, 2) for v in capraz], "cati_paneli": panel,
                      **({"ilk_ana_duvarda_cm": duvarda[k_uc]} if k_uc in duvarda else {}),
                      **({"pencere_ortasi_cm": [v for v in kisa_y if v in orta]} if any(v in orta for v in kisa_y) else {})})
    if genis_pencere and not any(u.get("pencere_ortasi_cm") for u in uclar):   # yazılan anahtar sessizce etkisiz kalmaz (K21)
        raise ListeYazilmaz("cati.genis_pencere_makasi yazılı ama kısa kenarda 251 cm'lik pencere panosu yok; anahtarı kaldırın (D-289)")
    uc_ = Counter((round(v[0], 1), round(v[1], 1)) for e in kn["sacak"] for v in (e["p"], e["q"]))   # dere dört saçakta kesintisiz: serbest uç yok
    out = [{"ad": "ana çatı", "tip": "kirma", "aciklik_cm": aciklik_, "boy_cm": boy_, "egim_yuzde": eg, "sacak_cm": s, "kalkan": 0,
            "mahya_boy_cm": round(mh["plan_boy"], 2),
            "sacak_hatlari_m": [round(e["plan_boy"] / 100, 3) for e in kn["sacak"]], "alin_kenarlari_m": [],
            "kirma_m": [round(e["boy"] / 100, 3) for e in kn["kirma"]], "makas_kosu_cm": boy_ - 2 * t_dis,
            "kirma_makas": {"tur": "iki_uclu", "ana": len(ana_x), "kisa": sum(u["kisa"] for u in uclar), "capraz": 2 * len(uclar),
                            "kose_kisa": 0, "mod_cm": MOD_CM, "ana_x_cm": ana_x, "uclar": uclar, **({"mahya": "y"} if i == 1 else {})},
            "cati_paneli": sum(u["cati_paneli"] for u in uclar),
            "kaplama_alani_m2": round(ck["yuzey_m2"], 3), "plan_m2": round(ck["plan_m2"], 3), "dere_serbest_uc": sum(1 for n in uc_.values() if n == 1),
            "not": ("Motor (İE-33): iki uçlu kırma; kenarları çatının kenarlarından, makas planı AP-01 paftasından" if i == 0 else
                    "Motor (İE-33, BK-45): iki uçlu kırma, mahya y boyunca; kenarları çatının kenarlarından, makas planı AP-01 paftasının "
                    "kuralı 90° dönmüş")}]
    if par is not None:                                                 # D-260: liste satırları `_parapet_satirlari`'nda
        out[0]["parapet"] = {**par, "dis_cm": [round(boy_ + 2 * par["cikma"], 2), round(aciklik_ + 2 * par["cikma"], 2)]}
    return out, t


def _iskelet_kirma_catilari(plan, ie: dict) -> tuple[list[dict], dict]:
    """BK-64 (D-139, PC-50): kenar yöntemli kırma (`cati.yontem: kenar`, düz iskelet; girintili gövde), çizimdeki çatının aynısından
    (`cati_prefabrik.cati` → `cati_iskelet`). Saçak, mahya, kırma ve vadi çatının kendi kenarlarından (`cati_genel.cati_kur`); alın ve kalkan
    yok; aşık yüz yüz çatı tanımından (çok düzlemli çatı kuralı, `model_motor` › `cati_tanimi`).

    Makas planı Lokman'ın onayladığı eskizden (kart 20 Kasım 2026 08:45:03 "Doğru, eskizdeki gibi"; 91 m² 3+1): İE-33'ün iki uçlu kırma
    kuralı (AP-01 paftası) kollara genişletilmiş. Bütün mahyalar aynı yönde olmalı; makaslar mahyaya dik.
    1. Makas hatları mahyaya paralel kesintisiz saçak duvarının pano eklemlerinde. Hat, gövdenin o hattaki kesitini geçer; kırma ucunun
       (mahyaya dik dış kenar) iç yüzünden 125,5'ten yakın hatta o ucun genişliği makassızdır (uç bandı). Bant kesiti bölüyorsa makas
       vadide biter. Gövdenin en geniş kesitini duvardan duvara geçen makas ana makas, ötekiler cumba makası (kanat).
    2. Her kırma ucunda kısa makaslar mahyaya paralel, uçtan uç yüzünün altındaki ilk makasa: uçtaki yüzün o makastaki iki ucunda (kırma
       hattıysa kısa makas, vadiyse makas yok) ve aradaki pano eklemlerinde (uç duvarının; uç duvarsızsa banttaki en yakın paralel dış duvarın,
       125,5 arayla sürer); kırma noktasına yarım panodan yakın eklemde ayrı makas yok.
    3. Her kırma ucunun dış köşesinde bir çapraz makas, saçak köşesinden kırma hattı boyunca ilk makasa.
    4. Uçtaki yüzün altında iki ana makasın arasındaki göz çatı paneli (gözün ortası mahyanın ucundan dışarıda; kart 08:57:26).
    Bu kuralın dışında kalanda liste yazılmaz (K21): taşan veranda, mahyalar iki yönde, makas arası 125,5'ten geniş, uç bandı ya da kısa
    makas arası 1,5 panodan geniş, bandın böldüğü makasın önünde vadi yok."""
    from shapely.geometry import LineString, Polygon
    from shapely.geometry.polygon import orient
    from . import cati_prefabrik as CP
    from . import geometry as G
    from .cati_serit import cati_izi
    from .genel import cati_genel
    M_ = G.MOD
    if plan.dis_verandalar:
        raise ListeYazilmaz("kırma (kenar yöntemi): taşan veranda; verandanın çatısı bu kuralla kıyaslanmadı, liste yazılmaz")
    try:
        t = CP.cati(plan, ie)
    except CP.PrefabrikCatiHatasi as e:
        raise ListeYazilmaz(f"kırma (kenar yöntemi) çatı kurulmadı: {e}") from None
    s, eg = float(t["sacak"]), float((ie.get("cati") or {})["egim_yuzde"])
    ck = cati_genel.cati_kur(t)
    kn = {"sacak": [], "mahya": [], "kirma": [], "vadi": []}
    for e in ck["kenarlar"]:
        if e["tur"] not in kn:
            raise ListeYazilmaz(f"kırma (kenar yöntemi): beklenmeyen çatı kenarı {e['tur']}")
        kn[e["tur"]].append(e)
    yon_ = {0 if abs(e["p"][1] - e["q"][1]) <= 1e-6 else 1 if abs(e["p"][0] - e["q"][0]) <= 1e-6 else -1 for e in kn["mahya"]}
    if len(yon_) != 1 or -1 in yon_:
        raise ListeYazilmaz("kırma (kenar yöntemi): mahyalar tek yönde ve eksenlere paralel değil; makas yönü kuralı yok, liste yazılmaz")
    i = yon_.pop()                                                      # mahya ekseni (0: x, 1: y); makaslar j eksenini geçer
    j = 1 - i
    eks, dik = ("x", "y") if i == 0 else ("y", "x")
    iz = cati_izi(plan, ie)
    cz_ = list(orient(iz, 1.0).exterior.coords)[:-1]
    ic_kose = sum(1 for k in range(len(cz_)) if (lambda a, b, c: (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))(
        cz_[k - 1], cz_[k], cz_[(k + 1) % len(cz_)]) < -1e-6)
    if ic_kose > 1:                                                     # yalnız dikdörtgen ve L gövde onaylı eskizle kıyaslandı (U, T, Z yok)
        raise ListeYazilmaz(f"kırma (kenar yöntemi): gövdede {ic_kose} iç köşe; yalnız dikdörtgen ve L gövde kıyaslandı, liste yazılmaz")
    yuzler = {d["ad"]: Polygon(d["plan"]) for d in t["duzlemler"]}
    uc_yuz = {d["ad"] for d in t["duzlemler"] if d["yukari"][j] == 0}  # yüzü mahya yönünde yükselen: kırma ucunun yüzü
    hat = lambda a: LineString([(a, -1e5), (a, 1e5)]) if i == 0 else LineString([(-1e5, a), (1e5, a)])   # mahya ekseninde a'daki dik hat

    def bkes(geo, a):                                                   # dik hattın bir geometriyle kesişimi: j eksenindeki aralıklar
        g = geo.intersection(hat(a))
        out = []
        for p_ in getattr(g, "geoms", [g]):
            if not p_.is_empty and p_.length > 1e-6:
                v = [c[j] for c in p_.coords]
                out.append((min(v), max(v)))
        return sorted(out)

    def nokta_turu(a, b):
        pt = [0.0, 0.0]; pt[i] = a; pt[j] = b
        from shapely.geometry import Point
        P_ = Point(*pt)
        for tur in ("kirma", "vadi"):
            if any(LineString([e["p"], e["q"]]).distance(P_) < 0.05 for e in kn[tur]):
                return tur
        return "duvar"

    # 1. kesintisiz saçak duvarı ve makas hatları
    sd = [d for d in plan.duvarlar if d.tur == "dis" and d.yon == eks and d.panolar]
    if not sd:
        raise ListeYazilmaz("kırma (kenar yöntemi): saçak duvarı yok; liste yazılmaz")
    sd_ = max(sd, key=lambda d: (d.panolar[-1].a1 - d.panolar[0].a0, -d.id))
    J = [round(p.a1, 2) for p in sorted(sd_.panolar, key=lambda p: p.a0)[:-1]]
    # kırma uçları: ayak izinin mahyaya dik kenarları (iç yön ile)
    cz = list(iz.exterior.coords)
    alan_isareti = 1.0 if iz.exterior.is_ccw else -1.0
    uclar = []
    for (x0_, y0_), (x1_, y1_) in zip(cz, cz[1:]):
        p_, q_ = (x0_, y0_), (x1_, y1_)
        if abs(p_[i] - q_[i]) > 1e-6 or abs(p_[j] - q_[j]) < 1e-6:
            continue                                                    # mahyaya dik (j boyunca) kenar değil
        d_ = (q_[0] - p_[0], q_[1] - p_[1])
        ic = (-d_[1], d_[0]) if alan_isareti > 0 else (d_[1], -d_[0])  # içe normal
        uclar.append({"a": p_[i], "b": tuple(sorted((p_[j], q_[j]))), "ic": 1.0 if ic[i] > 0 else -1.0})
    gen = max(b1 - b0 for b0, b1 in (bkes(iz, a) [0] if len(bkes(iz, a)) == 1 else (0, 0) for a in J)) if J else 0.0
    makaslar = []
    for a in J:
        kes = bkes(iz, a)
        if len(kes) != 1:
            raise ListeYazilmaz(f"kırma (kenar yöntemi): {sy(a)}'daki makas hattı gövdeyi iki kez kesiyor (U gövde); liste yazılmaz")
        b0, b1 = kes[0]
        bant = [u for u in uclar if 0 <= u["ic"] * (a - u["a"]) < M_ - 1e-6]
        parca = [(b0, b1)]
        for u in bant:
            yeni = []
            for c0, c1 in parca:
                if u["b"][1] <= c0 + 1e-6 or u["b"][0] >= c1 - 1e-6:
                    yeni.append((c0, c1)); continue
                if u["b"][0] > c0 + 1e-6:
                    yeni.append((c0, u["b"][0]))
                if u["b"][1] < c1 - 1e-6:
                    yeni.append((u["b"][1], c1))
            parca = yeni
        for c0, c1 in parca:
            uc_ = []
            for kenar, ic_y in ((c0, +1), (c1, -1)):                    # bandın kestiği uç: makas vadide biter
                if abs(kenar - (b0 if ic_y > 0 else b1)) <= 1e-6:
                    uc_.append(kenar); continue
                vb = [v for e in kn["vadi"] for v in bkes(LineString([e["p"], e["q"]]).buffer(1e-3), a)]
                vb = [(v0 + v1) / 2 for v0, v1 in vb if c0 - 1e-6 <= (v0 + v1) / 2 <= c1 + 1e-6]
                if not vb:
                    raise ListeYazilmaz(f"kırma (kenar yöntemi): {sy(a)}'daki makası uç bandı kesiyor, önünde vadi yok; liste yazılmaz")
                uc_.append(max(vb) if ic_y < 0 else min(vb))
            m0, m1 = sorted(uc_)
            tam = abs(m0 - b0) <= 1e-6 and abs(m1 - b1) <= 1e-6
            makaslar.append({"a": a, "b": [round(m0, 2), round(m1, 2)], "rol": "ana" if tam and b1 - b0 >= gen - 1e-6 else "cumba",
                             "vadide": not tam})
    ana_a = sorted(m["a"] for m in makaslar if m["rol"] == "ana")
    if len(ana_a) < 2:
        raise ListeYazilmaz("kırma (kenar yöntemi): ikiden az ana makas; liste yazılmaz")
    tum_a = sorted({m["a"] for m in makaslar})                          # ana ve cumba makasları birlikte (geometri hakemi, 20 Kasım)
    aralik = max(b_ - a_ for a_, b_ in zip(tum_a, tum_a[1:]))
    if aralik > M_ + 1e-6:
        raise ListeYazilmaz(f"kırma (kenar yöntemi): iki makasın arası {sy(aralik)} cm, 125,5'ten geniş; liste yazılmaz")
    # 2–3. kırma uçları: kısa ve çapraz makas
    kisa, capraz, uc_ozet = [], [], []
    for u in uclar:
        kapsar = [m for m in makaslar if m["b"][0] <= u["b"][0] + 1e-6 and m["b"][1] >= u["b"][1] - 1e-6 and u["ic"] * (m["a"] - u["a"]) > 0]
        if not kapsar:
            raise ListeYazilmaz(f"kırma (kenar yöntemi): {sy(u['a'])}'daki ucun önünde onu geçen makas yok; liste yazılmaz")
        m1 = min(kapsar, key=lambda m: abs(m["a"] - u["a"]))
        bant_ = abs(m1["a"] - u["a"])
        if bant_ > 1.5 * M_ + 1e-6:
            raise ListeYazilmaz(f"kırma (kenar yöntemi): uç bandı {sy(bant_)} cm, 1,5 panodan geniş; liste yazılmaz")
        sac_a = u["a"] - u["ic"] * s
        yz = [ad for ad in uc_yuz if bkes(yuzler[ad], sac_a + u["ic"] * 0.5)]
        yz = [ad for ad in yz if any(c0 < u["b"][1] and c1 > u["b"][0] for c0, c1 in bkes(yuzler[ad], sac_a + u["ic"] * 0.5))]
        if len(yz) != 1:
            raise ListeYazilmaz(f"kırma (kenar yöntemi): {sy(u['a'])}'daki ucun yüzü bulunamadı; liste yazılmaz")
        ar = bkes(yuzler[yz[0]], m1["a"])
        if len(ar) != 1:
            raise ListeYazilmaz(f"kırma (kenar yöntemi): {yz[0]} yüzü ilk makasta iki parça; liste yazılmaz")
        p_lo, p_hi = ar[0]
        t_lo, t_hi = nokta_turu(m1["a"], p_lo), nokta_turu(m1["a"], p_hi)
        uc_d = [d for d in plan.duvarlar if d.tur == "dis" and d.yon == dik and abs(abs(d.c - u["a"]) - d.h) < 1e-6]
        if not uc_d:                                                    # duvarsız uç (veranda): banttaki en yakın paralel dış duvar
            uc_d = sorted([d for d in plan.duvarlar if d.tur == "dis" and d.yon == dik and d.panolar
                           and 0 < u["ic"] * (d.c - u["a"]) <= bant_ + 1e-6], key=lambda d: abs(d.c - u["a"]))[:1]
        Jb = sorted({round(p.a1, 2) for d in uc_d for p in sorted(d.panolar, key=lambda p: p.a0)[:-1]})
        izg = set(Jb)
        if Jb:
            v = Jb[0] - M_
            while v > p_lo:
                izg.add(round(v, 2)); v -= M_
            v = Jb[-1] + M_
            while v < p_hi:
                izg.add(round(v, 2)); v += M_
        ara = sorted(v for v in izg if p_lo + M_ / 2 < v < p_hi - M_ / 2)
        noktalar = ([p_lo] if t_lo == "kirma" else []) + ara + ([p_hi] if t_hi == "kirma" else [])
        sira = [p_lo, *ara, p_hi]
        if max(b_ - a_ for a_, b_ in zip(sira, sira[1:])) > 1.5 * M_ + 1e-6:
            raise ListeYazilmaz(f"kırma (kenar yöntemi): {sy(u['a'])}'daki uçta kısa makas arası 1,5 panodan geniş; liste yazılmaz")
        kisa += [{"uc_cm": u["a"], "b": round(v, 2), "boy_cm": round(bant_ + s, 2)} for v in noktalar]
        for v, tur_ in ((p_lo, t_lo), (p_hi, t_hi)):
            if tur_ != "kirma":
                continue
            kose_b = min((u["b"][0] - s, u["b"][1] + s), key=lambda k_: abs(k_ - v))
            capraz.append({"uc_cm": u["a"], "boy_cm": round(math.hypot(bant_ + s, v - kose_b), 2)})
        uc_ozet.append({"uc_cm": u["a"], "aralik_cm": [u["b"][0], u["b"][1]], "ilk_makas_cm": m1["a"], "bant_cm": round(bant_, 2),
                        "kisa_cm": [round(v, 2) for v in noktalar], "yuz": yz[0]})
    # 4. çatı paneli: uç yüzünün altında iki ana makasın arası (gözün ortası mahyanın ucundan dışarıda)
    panel = []
    for a_, b_ in zip(ana_a, ana_a[1:]):
        orta = (a_ + b_) / 2
        if any(bkes(yuzler[ad], orta) for ad in uc_yuz):
            panel.append([a_, b_])
    uc_ = Counter((round(v[0], 1), round(v[1], 1)) for e in kn["sacak"] for v in (e["p"], e["q"]))
    gx0, gy0, gx1, gy1 = (float(v) for v in G.govde_kutusu(plan))
    boy_, aciklik_ = (gx1 - gx0, gy1 - gy0) if i == 0 else (gy1 - gy0, gx1 - gx0)
    t_dis = 2 * next(d.h for d in plan.duvarlar if d.tur == "dis")
    out = [{"ad": "ana çatı", "tip": "kirma", "aciklik_cm": aciklik_, "boy_cm": boy_, "egim_yuzde": eg, "sacak_cm": s, "kalkan": 0,
            "mahya_boy_cm": round(sum(e["plan_boy"] for e in kn["mahya"]), 2),
            "sacak_hatlari_m": [round(e["plan_boy"] / 100, 3) for e in kn["sacak"]], "alin_kenarlari_m": [],
            "kirma_m": [round(e["boy"] / 100, 3) for e in kn["kirma"]], "dere_ici_m": [round(e["boy"] / 100, 3) for e in kn["vadi"]],
            "makas_kosu_cm": boy_ - t_dis,
            "kirma_makas": {"tur": "iskelet", "ana": len(ana_a), "cumba": sum(1 for m in makaslar if m["rol"] == "cumba"),
                            "kisa": len(kisa), "capraz": len(capraz), "kose_kisa": 0, "mod_cm": M_, "mahya": eks,
                            "makaslar": makaslar, "kisa_makaslar": kisa, "capraz_makaslar": capraz, "uclar": uc_ozet},
            "cati_paneli": len(panel), "cati_paneli_cm": panel,
            "kaplama_alani_m2": round(ck["yuzey_m2"], 3), "plan_m2": round(ck["plan_m2"], 3),
            "dere_serbest_uc": sum(1 for n in uc_.values() if n == 1),
            "not": "Motor (BK-64, D-139): kenar yöntemli kırma (düz iskelet); kenarları çatının kenarlarından, makas planı Lokman'ın 20 Kasım "
                   "2026 onaylı eskizinden (İE-33 kuralı kollara genişletilmiş)"}]
    return out, t


def model_pafta(yp: dict) -> dict:
    """`yapi_pafta.json`: paftadan okunmuş geometri. Alanlar `model_motor` ile aynı; yalnız veranda kirişlerinin boyu
    `veranda_kirisleri_cm`'de paftadan okunmuş olarak gelir (Motor kipi açık kenarları verir, kiriş boyu kuraldan). Çatı kenarında olmayan kirişler
    (paftadaki yeşil kesikli profil: duvarsız açıklık, veranda ortası) isteğe bağlı `ic_kirisler_cm`'de; Motor kipinde iki oda arasındaki duvarsız sınırdan. L biçimli bir oda birden çok
    dikdörtgenle, aynı adla gelir. Sigortadan en uzak mesafe isteğe bağlı `sigorta_en_uzak`'ta, Motor kipindeki gibi `{"m": metre, "nereden": yazı}`
    (paftada sigorta kutusundan kapalı kısmın en uzak köşesine); okunmadıysa yoktur ve NYM dış ölçünün köşegenini alır (BK-12 PR-2f)."""
    N = dict(yp)
    N["kaynak"] = "pafta"
    N.setdefault("sigorta_en_uzak", None)
    se = N["sigorta_en_uzak"]
    if se is not None and not (isinstance(se, dict) and set(se) == {"m", "nereden"} and isinstance(se["m"], (int, float))
                               and not isinstance(se["m"], bool) and se["m"] > 0 and isinstance(se["nereden"], str) and se["nereden"].strip()):
        raise ValueError("pafta kipi: `sigorta_en_uzak` {\"m\": sıfırdan büyük metre, \"nereden\": ölçünün nereden alındığı} olmalı")
    N.setdefault("brut_m2", round(yp["W"] * yp["D"] / 1e4, 3))
    if "dis_cevre_m" not in N:
        if N.get("acik") or N.get("dikmeler"):
            raise ValueError("pafta kipi: verandalı yapıda dış duvar boyu (`dis_cevre_m`) paftadan okunmalı; dış dikdörtgen verandayı da sayar "
                             "(alt çerçeve yalnız dış duvarların altına: Lokman, 20 Ekim 20:45)")
        N["dis_cevre_m"] = 2 * (yp["W"] + yp["D"]) / 100       # verandasız: dikdörtgende ve köşesi çentikli L'de duvar boyu
    if "ic_kalan_dis_duvar_m" not in N:
        if N.get("acik") or N.get("dikmeler"):
            raise ValueError("pafta kipi: verandalı yapıda çatı kenarına gelmeyen dış duvar boyu (`ic_kalan_dis_duvar_m`) paftadan okunmalı; "
                             "verandaya bakan duvarlar 100'lük duvar omegası alır (Lokman, 21 Ekim 16:22)")
        N["ic_kalan_dis_duvar_m"] = 0.0                          # verandasız: bütün dış duvarlar çatı kenarında
    ik = N.get("ic_kirisler_cm")
    if ik is not None and not (isinstance(ik, list) and all(isinstance(x, (int, float)) and x > 0 for x in ik)):
        raise ValueError("pafta kipi: `ic_kirisler_cm` kiriş boylarının listesi olmalı (cm, sıfırdan büyük)")
    for c in N["cati"]:
        c.setdefault("kalkan", 2 if c["tip"] == "besik" else 0)
        c.setdefault("makas_kosu_cm", c["boy_cm"] - 2 * N["t_dis"])
    return N


def omega_hatlari(kapali, aralik_m: float, duvar_yuzu: bool = False) -> tuple[float, int]:
    """Tavan omega hatları: her kapalı odada mahyaya paralel, `aralik_m`'de bir; hat sayısı oda derinliği ÷ aralık en yakın tamsayı
    (en az 1), hat boyu oda net genişliği (PK-02 tavan planı: banyo 2, yatak 2, hol 1, mutfak 2, salon 3). Döner: (toplam m, hat).
    `duvar_yuzu` (O5; PK-07 ters tavan planı): her gözde iki duvar yüzünde de hat → ⌊derinlik ÷ aralık⌋ + 1."""
    L, n_top = 0.0, 0
    for m in kapali:
        n = (int(math.floor(m["derin_cm"] / 100 / aralik_m + 1e-9)) + 1) if duvar_yuzu else max(1, int(math.floor(m["derin_cm"] / 100 / aralik_m + 0.5)))
        L += n * m["en_cm"] / 100; n_top += n
    return L, n_top


def cati_olculeri(c: dict) -> dict:
    sac = c["sacak_cm"] / 100; eg = c["egim_yuzde"] / 100
    if c["tip"] in IKI_YUZ:                                     # İE-29: tek uçlu kırmanın ana yüzleri beşiğinki gibi (alın kenarı, kalkan)
        egik = (c["aciklik_cm"] / 200 + sac) * math.sqrt(1 + eg * eg); yuz = 2; sacak_hat = 2
    else:                                                       # tek yön: tek yüz, tek dere hattı; saçak yalnız alçak kenarda (L2)
        egik = (c["aciklik_cm"] / 100 + sac) * math.sqrt(1 + eg * eg); yuz = 1; sacak_hat = 1
    mahya_boy = c["mahya_boy_cm"] / 100 if c.get("mahya_boy_cm") else c["boy_cm"] / 100 + 2 * sac
    hatlar = list(c["sacak_hatlari_m"] if c.get("sacak_hatlari_m") is not None else [mahya_boy] * sacak_hat)   # pafta kipi: paftadaki gerçek
    # saçak / dere hatları; Motor kipinde çatının kendi kenarları (İE-17: saçağı dereyle kesilen cumbada boş liste, varsayılana dönmez)
    return {"sac": sac, "eg": eg, "egik": egik, "yuz": yuz, "sacak_hat": sacak_hat, "mahya_boy": mahya_boy, "hatlar": hatlar}


def tek_cati_yazisi(ana: dict, mahya_m: float) -> str:
    """D-269: tek sayılan çatının kaplama satırlarının formülüne eklenen yazı (evin mahyası + veranda derinliği); devam yoksa boş."""
    if not ana.get("devam"):
        return ""
    ek = ana["devam_cm"] / 100
    return f"; {' + '.join([ana['ad'], *ana['devam']])} tek çatı, mahya {od(mahya_m - ek, 3)} + {od(ek, 3)} m (D-269)"


def trapez_kapatma_ie(kap: str) -> float | None:
    """D-50 (M-11): İş Emri'nin çatı kaplaması trapez sacın kapatmasını yazıyorsa ("Trapez Saç (80 cm kapatır)") metre, yazmıyorsa None
    (standart liste kuralından, `trapez_kapatma_m`). Liste (› 1006 Çatı) ve kart modeli (`motor/yerlesim.trapez_kapatma_m`) buradan okur
    (D-28 madde 1; İE-15 K6)."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*cm\s*kapat", kap)
    return float(m.group(1).replace(",", ".")) / 100 if m else None


def cati_kaplamasi_yazisi(ozellikler: dict | None, kurallar: dict | None = None) -> tuple[str, bool]:
    """D-74 (Lokman, 10 Kasım 2026 04:58: "Trapez Sac bizim Prefabrik evlerde Standardımız"): İş Emri'nin "Çatı Kaplaması" özelliği küçük
    harfle ve standarttan mı geldiği. Yazılı değilse prefabriğin standardı (`baz_cati_kaplamasi`; kural kitabının `cati_kaplama` anahtarı,
    "trapez_sac" → "trapez sac"); kitabın `baz_paket_cati_kaplamasi`'sı (tek kat panel) çeliğin standardıdır, burada okunmaz. Yazılı kaplama
    opsiyondur, aynen döner. Liste (› 1006 Çatı) ve kart modeli (`motor/yerlesim.kaplama_yazisi`) buradan okur (D-28 madde 1)."""
    yazili = next((_kucuk(v) for a, v in (ozellikler or {}).items() if _kucuk(a) == "çatı kaplaması"), "")
    if yazili.strip():
        return yazili, False
    kurallar = kurallar or kurallari_oku()
    anahtar = _pr(kurallar["prefabrik"], "baz_cati_kaplamasi")
    if anahtar not in kurallar["ortak"]["cati_kaplama"]["deger"]:
        raise ValueError(f"baz_cati_kaplamasi: {anahtar!r} kural kitabının çatı kaplamalarından değil "
                         f"({', '.join(kurallar['ortak']['cati_kaplama']['deger'])})")
    return anahtar.replace("_", " "), True


def asik_mesafeleri(egik_cm: float, aralik_cm: float, sacak_esigi_cm: float, esik: float = 1e-6) -> list[float]:
    """Karar C (Lokman, 24 Ekim 2026 "Mahyadan 60"; `kurallar/yerlesim/prefabrik.json › asik_sirasi`): bir beşik yüzünde aşık sıralarının
    mahyadan eğik uzaklıkları (cm). İlk sıra mahyada, sonra aralıkla; saçağa aralıktan az kalınca saçakta bir sıra daha; saçağa
    `sacak_esigi_cm`'den az kalan sıra konmaz, saçak sırası onun yerini alır (liste kuralı `asik_sacak_esigi_m`, dört aşık planından).
    Liste üretecinin sıra sayısı ve kart modelinin sıraları (`motor/yerlesim/cati.asik`) buradan (D-28 madde 1)."""
    d, k = [], 0
    while k * aralik_cm < egik_cm - esik:
        d.append(k * aralik_cm)
        k += 1
    if len(d) > 1 and egik_cm - d[-1] < sacak_esigi_cm - esik:
        d.pop()
    d.append(egik_cm)
    return d


# kitabın oda kuralındaki nokta adı → pafta katmanındaki elektrik sayımının adı (`prefabrik.json › elektrik`)
ELEKTRIK_NOKTALARI = {"tijli_duy": "tavan_armaturu", "glop": "glop", "tekli_anahtar": "anahtar_tekli", "cift_anahtar": "anahtar_cift",
                      "tekli_priz": "priz_tekli", "cift_priz": "priz_cift", "uydu_prizi": "uydu_prizi"}


def elektrik_oda(N: dict, EO, odalar_k, AM) -> tuple[dict, dict]:
    """Elektrik noktalarının oda kuralı (`prefabrik.json › elektrik_oda`; BK-12 PR-2f). Odalar ve açık mahaller adla birleşir (L biçimli oda
    aynı adlı parçalarla gelir, buat kasadaki gibi tek oda; aynı adlı parçalar farklı türdeyse liste üretilmez). Banyo, WC, mutfak ve hol kitabın
    sayılarını alır (`kitaptan`; kitap `elektrik_oda.odalar`; ıslak hacim türleri banyo, koridor hol gibi); öteki her oda oda takımını, açık mahal
    veranda takımını alır. Takım sayısı alan ÷ `takim_m2`, yukarı, en az 1 (Lokman, 18 Ekim 19:52; kartlar 19 Ekim 16:50 ve 22 Ekim 11:10).
    Mutfak ayrı mahal değilse (açık mutfak, `elektrik_acik_mutfak`; planlayıcı açık mutfağı salona koyar) `AM["oda"]` türündeki ilk oda kendi
    takımını alır, ona yalnız tezgahın prizleri (`AM["ek"]`) eklenir (Lokman, 23 Ekim 03:57); o oda da yoksa satırın yazısı uyarıyla başlar,
    girdide hiç kapalı oda yoksa da (sessiz 0 değil). Uydu prizi her evde `uydu_prizi_ev_basina`
    (kart 22 Ekim 11:09). Döner: ({pafta katmanındaki ad: adet}, {pafta katmanındaki ad: oda oda döküm yazısı})."""
    say = dict.fromkeys(ELEKTRIK_NOKTALARI.values(), 0)
    dokum = {a: [] for a in say}
    tm = EO["takim_m2"]

    def takim(alan):
        return max(1, TAVAN(alan / tm))

    def alan_yazisi(alan, t):                                   # takım sayısı yazıdaki alandan da çıksın (15,04 m² "15,0" değil)
        b = 1
        while b < 6 and takim(round(alan, b)) != t:
            b += 1
        return od(alan, b)

    def topla(ad, sayilar, t=1, alan=None, ek=""):
        for kk in sayilar:
            if kk not in ELEKTRIK_NOKTALARI:
                raise ValueError(f"elektrik oda kuralı: {kk!r} tanınmıyor ({', '.join(ELEKTRIK_NOKTALARI)})")
            n = sayilar[kk]
            if n:
                a = ELEKTRIK_NOKTALARI[kk]
                say[a] += t * n
                dokum[a].append(f"{ad}: {n}{ek}" if t == 1 else f"{ad} ({alan_yazisi(alan, t)} m²): {t} takım × {n}")
    birlesik = {}
    for acik, mahaller in ((False, N["kapali"]), (True, N["acik"])):
        for m in mahaller:
            b = birlesik.setdefault((acik, m["ad"]), {"tur": m["tur"], "alan": 0.0})
            if b["tur"] != m["tur"]:
                raise ValueError(f"elektrik oda kuralı: {m['ad']!r} adlı parçalar farklı türde ({b['tur']}, {m['tur']}); aynı adlı parçalar tek oda sayılır")
            b["alan"] += m["alan_m2"]
    KT = EO["kitaptan"]

    def kitap_odasi(tur):
        if KT[tur] not in odalar_k:
            raise ValueError(f"elektrik oda kuralı: {tur} kitabın {KT[tur]!r} odasıyla sayılır, kitapta yok")
        return odalar_k[KT[tur]]
    odalar = [(ad, b) for (acik, ad), b in birlesik.items() if not acik]
    mutfak_var = any(b["tur"] == "mutfak" for _, b in odalar)
    acik_mutfak = None if mutfak_var else next((ad for ad, b in odalar if b["tur"] == AM["oda"]), None)
    for (acik, ad), b in birlesik.items():
        if acik:
            topla(ad, EO["acik_takimi"], takim(b["alan"]), b["alan"])
        elif b["tur"] in KT:
            topla(ad, kitap_odasi(b["tur"]), ek=" (kitap)")
        else:
            topla(ad, EO["oda_takimi"], takim(b["alan"]), b["alan"])
        if not acik and ad == acik_mutfak:
            topla(f"{ad} (açık mutfak)", AM["ek"], ek=" (tezgah)")
    if not odalar:                                              # odasız girdi: oda noktaları sayılmadı (0 kural sonucu değil)
        uyari = {a: "UYARI: girdide kapalı oda yok; oda noktaları sayılmadı." for a in say if a != "uydu_prizi"}
    elif not (mutfak_var or acik_mutfak):
        uyari = {ELEKTRIK_NOKTALARI[kk]: "UYARI: mutfak ayrı mahal değil, açık mutfağın odası da yok; tezgahın prizleri yazılmadı." for kk in AM["ek"]}
    else:
        uyari = {}
    u = EO["uydu_prizi_ev_basina"]
    say["uydu_prizi"] += u
    dokum["uydu_prizi"].append(f"her evde {u}")
    return say, {a: " ".join(x for x in (uyari.get(a), " + ".join(d)) if x) for a, d in dokum.items()}


def _tavan_kirisi_kurali() -> dict:
    """D-107: `kurallar/yerlesim/prefabrik.json › tavan_kirisi` (eşik, duvara oturma, kalem; `tavan_kirisi.kural`)."""
    from . import tavan_kirisi as _tk
    return _tk.kural()


def liste(N: dict, kurallar: dict | None = None, pafta: dict | None = None) -> dict:
    kurallar = kurallar or kurallari_oku()
    k, R = kurallar["ortak"], kurallar["prefabrik"]
    r = lambda yol: _pr(R, yol)
    zay = lambda a: 1 + _ortak(k, "zayiat", a)                  # kitabın zayiatı (fire çarpanı)
    lev = lambda a: _ortak(k, "levha_m2", a)
    pb = lambda a: _ortak(k, "parca_boyu_m", a)
    H0 = N["H0"]
    ISLAK = tuple(r("islak_hacim"))
    PENCERE_UST_KOTU_CM = r("pencere_ust_kotu_cm")
    from . import geometry as G
    if abs(PENCERE_UST_KOTU_CM - G.PENCERE_UST_KOTU_CM) > 1e-9:          # İE-27 PR-2: kural kitabı ile pencere veri tabanı aynı kotu söyler
        raise ValueError(f"pencere üst kotu iki yerde farklı: kural kitabı {PENCERE_UST_KOTU_CM:g}, pencere veri tabanı {G.PENCERE_UST_KOTU_CM:g}")
    UST_KOT = float(N.get("ust_kot_cm", PENCERE_UST_KOTU_CM))   # BK-23 (D-55): Motor kipinde `yapi.lento_cm`'den; pafta kipinde ve lentosuz 200
    ASMA_OMEGA_ARALIK_M, TERS_OMEGA_ARALIK_M = r("tavan_omegasi_aralik_m.asma"), _ortak(k, "tavan_omegasi_aralik_m")   # ters: kitabın 0,60
    TAVAN_H_ARALIK_M = r("tavan_h_aralik_m")
    ps_ = r("pencere_sinifi")
    kkp = r("karkasli_kaplama_panosu")                          # D-46: karkaslı kaplama duvar panosunun satırı ve içindeki pencere
    kucuk = _kucuk
    oz = {kucuk(kk): kucuk(v) for kk, v in (N.get("ozellikler") or {}).items()}
    alici = [kucuk(x) for x in ((N.get("alici_ait") or {}).get("kalemler") or [])]
    pencere_alici = any("pencere" in x for x in alici) or "alıcı" in oz.get("pencere rengi", "")
    satirlar = []
    P = pafta or {}
    kaynak_ad = "Motor planından" if N["kaynak"] == "Motor" else "paftadan okunan geometriden"

    def pk(*yol):
        v = P
        for a in yol:
            v = (v or {}).get(a)
        return (v or {}).get("adet"), (v or {}).get("not", "")

    def ekle(grup, kalem, olcu, adet, dayanak, formul, kaynak="", birim="adet", pafta=None, aday=None, aday_notu="", **ek):
        pa, pn = pk(*pafta) if pafta else (None, "")
        satirlar.append({"grup": grup, "grup_adi": GRUPLAR[grup], "kalem": kalem, "olcu": olcu, "adet": adet, "birim": birim, "dayanak": dayanak,
                         "formul": formul, "kaynak": kaynak, "pafta": pa, "pafta_notu": pn, "aday": aday, "aday_notu": aday_notu, **ek})

    def zayif(kural: str) -> str:
        """Kaynağı tek listeye dayanan kuralın satır dayanağı (`prefabrik_isaret.json`; CIO notu 5, BK-12 PR-2c)."""
        _isaret(kurallar["prefabrik_isaret"], kural)
        return TEK_KAYNAK

    def urun_adi(ad: str) -> str:
        """Listede üreticinin adı (kitap `urun_adlari`; Lokman, 8 Ekim 00:45: "üreticide ne yazıyorsa onu yaz")."""
        for eski, yeni in _ortak(k, "urun_adlari", "degistir"):
            if eski in ad:
                return ad.replace(eski, yeni)
        return ad

    bina_m2 = N["brut_m2"]
    tavan_kuru = sum(x["alan_m2"] for x in N["kapali"] if x["tur"] not in ISLAK)
    tavan_islak = sum(x["alan_m2"] for x in N["kapali"] if x["tur"] in ISLAK)
    tavan_net = tavan_kuru + tavan_islak
    kubbeler = [c for c in N["cati"] if c.get("kubbe")]          # R6: kubbe genel çatı satırlarına girmez, takımı ayrı
    C = [(c, cati_olculeri(c)) for c in N["cati"] if not c.get("kubbe")]
    ana, ao = C[0]

    def kubbe_takimi(grup):
        for g, kalem, olcu, n in r("kubbe_takimi"):
            if g == grup:
                ekle(g, kalem, olcu, n * len(kubbeler), "Kural (Lokman 13.10, R6)", f"kubbe başına {n} × {len(kubbeler)} kubbe",
                     "E2 − E3 (inceleme setinin kubbeli ve kubbesiz iki projesi); PK-08 aynı takım, makas ve membransız")
    # D-46: karkaslı kaplama duvar panosunun içindeki açıklıklar da kapı ve pencere sayılır (`aciklar`); üst ve alt panel, özel pencere
    # karkası ve 100'lük pencere U'su yazılmaz (karkas panonun kendisinde)
    acl = [a for p in N["panolar"] for a in (p.get("aciklar") if p.get("karkasli") else [p["aciklik"]] if p["aciklik"] else [])]
    karkas_ici = {id(a) for p in N["panolar"] if p.get("karkasli") for a in p["aciklar"]}
    if kkp["ic_pencereye_ust_alt_panel"] or kkp["ic_pencereye_ozel_karkas"] or kkp["boy"] != "gercek_boy":
        raise ValueError("karkasli_kaplama_panosu: içindeki pencereye üst/alt panel ya da özel karkas yazan, ya da gerçek boydan başka boy "
                         "yazan kural bu üreteçte yok (D-46)")
    pen = [a for a in acl if a["tur"] == "pencere"]
    vasistas = lambda a: pencere_olcusu(a["olcu"])[0] <= ps_["vasistas_en_cm"] and pencere_olcusu(a["olcu"])[1] <= ps_["vasistas_boy_cm"]   # 7.1
    standart = lambda a: pencere_olcusu(a["olcu"])[0] == ps_["standart_en_cm"]                  # 7.1: 120 genişlikte her pencere üst + alt panel (H7)
    cift = {id(a) for a in pen if not standart(a) and not vasistas(a)}                               # L1: karkaslı özel pencere panosu
    pen_k = [a for a in pen if not vasistas(a) and id(a) not in cift and id(a) not in karkas_ici]   # ayrı karkaslı pencereler (vasistas,
    # iki modüllük ve karkaslı kaplama panosundakiler hariç)

    # ── 1001 Panel ──────────────────────────────────────────────────────────
    fugali = aciklama_fugali(N.get("ozellikler"))
    fs = N.get("fuga_siniri") if fugali else None                # BK-150 (D-258): fuga yalnız yazılan cephelerde; yoksa bütün dış cephe
    ic_kal = ic_duvar_kalinligi_mm(N, kurallar)
    dk = dis_duvar_kalinligi_mm(N, kurallar)                   # BK-25 (D-60): 160 / 100 seçeneğinde dış duvarın profilleri 160'lık
    dka = kalinlik_adi(dk)
    D60 = "Lokman, 5 Kasım 2026 12:42: 160'lık dış duvarda profiller de 160'lık (D-60)"
    # BK-25: çektirme U'su kitabın parça boyu (244) standart pano yüksekliğinde (250, `PE-DIS-100` › pano › yukseklik_cm'nin ilki);
    # yükseklikle birlikte uzar. 45. hafta fiyat listesi (Lokman, 5 Kasım 2026 12:37) çektirme U'sunu 2440 / 2740 / 2940 mm verir
    # (pano 2500 / 2800 / 3000, D-14). 250'de ölçü ve adet eskisiyle bayt bayt aynı.
    cu_cm = r("cektirme_u_100_aday")["boy_cm"] + H0 - STANDART_PANO_CM
    cu_boy = mm(cu_cm)
    sayac = Counter()
    for p in N["panolar"]:
        kal_mm = p["kal_mm"]
        kal = kalinlik_adi(kal_mm)                              # 6.1: iç duvar 100 mm olabilir (PK-07 özellik tablosu)
        fg = " (FUGALI)" if (fugali and p["duvar"] == "dis" and (fs is None or p.get("fugali"))) else ""   # O1: fugalı dış panolar ayrı satır (PK-07)
        L = siparis(p["boy"], R); a = p["aciklik"]
        if p.get("karkasli"):                                   # D-46 (İE-28): paftadaki tek parça pano; içindeki açıklıklar kaynakta
            ic_ = ", ".join(x["olcu"].replace("x", "/") if x["tur"] == "pencere" else f"kapı {x['olcu']}" for x in p["aciklar"]) or "açıklıksız"
            sayac[(f"{kkp['kalem']}{fg}", f"{kal_mm} × {mm(p['boy'])} × {mm(H0)}", "İş Emri (D-46)",   # gerçek boy (sipariş boyu değil)
                   f"paftadaki tek parça pano, gerçek boyuyla; içinde {ic_}")] += 1
        elif a is None:
            sayac[(f"{kal} yapıştırma dolu pano{fg}", f"{kal_mm} × {L} × {mm(H0)}", "Sayım", "sipariş boyu (PK-01 dersi 2)")] += 1
        elif a["tur"] == "pencere":
            en, boy = pencere_olcusu(a["olcu"])
            if vasistas(a):
                sayac[(f"{kal} yapıştırma dolu vasistaslı pano ({en}/{boy}){fg}", f"{kal_mm} × {L} × {mm(H0)}", "Sayım", "vasistaslı pano")] += 1
            elif id(a) in cift:                                 # İE-29 (D-54): kubbenin panosu kendi boyunda (203)
                sayac[(f"Karkaslı özel pencere panosu ({en}/{boy}){fg}", f"{kal_mm} × {L} × {mm(p.get('yukseklik_cm', H0))}", "Kural (L1)",
                       "standart dışı pencere panosu tek parça (PK-03 160/180, PK-05 80/120)" + ("; kubbenin panosu, D-54" if p.get("kubbe") else ""))] += 1
            else:
                # İE-27 PR-2 (D-45 madde 11; D-28 madde 1): eşik ve üst kot Motor'un pencere kuralından (`geometry.pencere_kurali`,
                # `kurallar/pencere/pencereler.json`); boyu 200'ü geçen pencere döşemeden: alt panel yok, üst panel H − boy
                pkr = G.pencere_kurali(f"{en}x{boy}", ust=UST_KOT)
                sayac[(f"Pencere üst panel{fg}", f"{kal_mm} × {L} × {mm(H0 - pkr.ust)}", "Liste kuralı", "pencereli pano listede üst + alt panel")] += 1
                if pkr.esik > 1e-9:
                    sayac[(f"Pencere alt panel ({en}/{boy}){fg}", f"{kal_mm} × {L} × {mm(pkr.esik)}", "Liste kuralı",
                           f"alt panel = {sy(UST_KOT)} − pencere boyu (H7)")] += 1   # BK-23: üst kot `yapi.lento_cm`'den
        elif a["tur"] == "dis_kapi":
            sayac[(f"Karkaslı çelik kapı panosu{fg}", f"{kal_mm} × {L} × {mm(H0)}", "Sayım", "dış kapı boşluklu pano")] += 1
        elif a["tur"] == "ic_kapi":
            sayac[(f"{kal} karkaslı + kasalı pano", f"{kal_mm} × {L} × {mm(H0)}", "Sayım", "iç kapı boşluklu pano")] += 1
        else:
            sayac[(f"{kal} geçişli pano", f"{kal_mm} × {L} × {mm(H0)}", "Sayım", "kapısız geçiş")] += 1
    for (kalem, olcu, dayanak, kaynak), n in sorted(sayac.items(), key=lambda x: (x[0][0], -float(x[0][1].split(" × ")[1].replace(",", ".")))):
        ekle("1001", kalem, olcu, n, dayanak, f"{kaynak_ad} sayım", kaynak)

    if kubbeler:
        kubbe_takimi("1001")

    # ── 1002 Metal aksam ────────────────────────────────────────────────────
    kc = N["koseler"]
    # İE-27 (Lokman, 3 Kasım 2026 09:52, madde 4): köşe direğinin tipi (A, B, C, D, "özel") sayılmaz; önemli olan kaçlık (100 / 60) ve kaç
    # adet. 100'lükte özel köşe yok: dış köşeye konan ters çevrilince iç köşe olur. Bütün köşeler kalınlığına göre tek satırda
    oz_k = kc.get("ozel", 0)
    ozel_y = f" + dış çizginin iç köşesi {oz_k}" if oz_k else ""
    if dk != 100:                                              # BK-25 (D-60): 160'lık dış duvarın köşeleri 16'lık, iç köşeler iç duvarın
        ekle("1002", f"16'lık köşe direği {dk} × {dk}", f"{dk} × {dk} × {mm(H0)}", kc.get("dis", 0) + oz_k, "Sayım",
             f"dış duvarın köşeleri (dış {kc.get('dis', 0)}{ozel_y}; dış duvar {dk})", D60)
        if ic_kal >= 100:
            ekle("1002", "10'luk köşe direği 100 × 100", f"100 × 100 × {mm(H0)}", kc.get("ic", 0), "Sayım", f"iç köşeler (iç duvar {ic_kal})", D60)
        else:
            ekle("1002", "6'lık köşe direği 60 × 60", f"60 × 60 × {mm(H0)}", kc.get("ic", 0), "Sayım", "60'lık köşeler (iç)")
    elif ic_kal >= 100:                                        # 6.1: iç duvar 100 → iç köşe de 10'luk (PK-07)
        ekle("1002", "10'luk köşe direği 100 × 100", f"100 × 100 × {mm(H0)}", kc.get("dis", 0) + kc.get("ic", 0) + oz_k, "Sayım",
             f"bütün köşeler (dış {kc.get('dis', 0)} + iç {kc.get('ic', 0)}{ozel_y}; iç duvar 100)",
             "Lokman, 3 Kasım 2026 09:52: tip yok, kaçlık ve adet (İE-27)")
    else:
        ekle("1002", "10'luk köşe direği 100 × 100", f"100 × 100 × {mm(H0)}", kc.get("dis", 0) + oz_k, "Sayım",
             f"100'lük köşeler (dış {kc.get('dis', 0)}{ozel_y})", "Lokman, 3 Kasım 2026 09:52: tip yok, kaçlık ve adet (İE-27)")
        ekle("1002", "6'lık köşe direği 60 × 60", f"60 × 60 × {mm(H0)}", kc.get("ic", 0), "Sayım", "60'lık köşeler (iç)")
    ekle("1002", "Köşebent", f"L {mm_m(pb('kosebent'))}", r("kosebent"), "Kural (Portatifev)",
         f"sabit {r('kosebent')} (şablon notu \"tek kat 7\"; O3: PK-07 7, PK-06 7 tuttu; PK-01'de 0)", "",
         aday=r("kosebent_aday"), aday_notu=f"Şablon B sabit {r('kosebent_aday')} (PK-02 3, PK-03 ve PK-05 5)")
    if N["dikmeler"]:
        for L_k, n_k in sorted(Counter(N.get("kolon_boylari_cm") or [H0] * N["dikmeler"]).items(), reverse=True):   # O4: kolon boyu paftadan
            ekle("1002", "Özel kutu profil (kolon) 100 × 100", f"L {mm(L_k)}", n_k, "Sayım", "veranda dikmesi" + (f" ({N.get('kolon_boyu_notu') or 'boy paftadan, O4'})" if N.get("kolon_boylari_cm") else "")
                 + (f"; {N['kose_kolonlari']} tanesi açık mahalin iki açık kenarının birleştiği köşede, Motor kuralı" if N.get("kose_kolonlari") else ""),
                 "Lokman, 31 Ekim 15:08: kirişlerin birleştiği yerde kolon gelir, kirişler askıda kalmaz (D-38)" if N.get("kose_kolonlari") else "")
        # profil vidalama aparatı yazılmaz: kolonlu beş Portatifev listesinde yok, yalnız PK-01'de 2 ("ekstradan ekledik"; BK-12 PR-2c)
    kirisler = N.get("veranda_kirisleri_cm")
    if kirisler is not None:
        kirisler = [(L_, "paftadan okunan kiriş boyu", "PK-01'de tuttu") for L_ in kirisler]
    else:                                                       # Motor kipi açık kenarları verir; kiriş = açık kenar − 10
        dis_sira = set(N.get("veranda_dis_kenar_sira") or [])
        parca_sira = set(N.get("veranda_dis_parca_sira") or [])
        uc_k = N.get("veranda_kenar_uc_kolonlari") or []
        ara_sira = set(N.get("veranda_ara_kolon_parca_sira") or [])
        kirisler = []
        for i, x in enumerate(N.get("veranda_kenarlari_cm", [])):
            if i in ara_sira:                                   # D-129: gövdedeki verandanın ara kolonlu açık kenarı, model parçayı yüzden yüze verir
                kirisler.append((x, "gövdedeki verandanın açık kenarı ara kolonlarda bölünür; parça kolonun yüzünden yüzüne",
                                 "Lokman, kart 19 Kasım 2026 21:39:45 \"Eskizdeki gibi, yüzden yüze\" (110 m², D-129)"))
            elif i in parca_sira:                                 # D-109: ara kolonlu dış kirişin parçası, ara kolonun ortasında birleşir
                e = r("tasan_veranda_dis_kirisi_eksik_cm")
                kirisler.append((x - e, "taşan verandanın dış kirişi, ara kolonda eşit parçalara bölünür; köşe kolonunun dış yüzünden ara "
                                 "kolonun ortasına" + (f" − {mm(e)}" if e else ""),
                                 "Lokman, 15 Kasım 2026 22:16:38 (67 m²) \"aynen böyle olacak doğrusu bu\"; eskiz kartı 22:30:06 (D-109)"))
            elif i in dis_sira:                                 # taşan verandanın iki kolon arasındaki dış kirişi (Lokman, kart 28 Ekim)
                e = r("tasan_veranda_dis_kirisi_eksik_cm")
                kirisler.append((x - e, "taşan verandanın dış kenarı, kolonun dış yüzünden dış yüzüne" + (f" − {mm(e)}" if e else ""),
                                 "Lokman, kart 28 Ekim: dış yüzden dış yüze"))
            elif i < len(uc_k) and uc_k[i] > 1:                  # D-61 madde 3: iki ucunda kolon, kiriş iki kolonun yüzünden yüzüne
                e = r("veranda_kirisi_eksik_cm") * uc_k[i]
                kirisler.append((x - e, f"açık kenar dış ölçüsü − {mm(e)} (iki ucunda kolon, kolonun yüzünden yüzüne)",
                                 "Lokman, kart 5 Kasım 2026 22:49 (TK-04 ön kirişi L 4820, D-61)"))
            else:
                kirisler.append((x - r("veranda_kirisi_eksik_cm"), f"açık kenar dış ölçüsü − {mm(r('veranda_kirisi_eksik_cm'))}", "PK-01'de tuttu"))
    for L_, kiris_formul, kiris_notu in kirisler:
        ekle("1002", "Kutu profil (kiriş) 100 × 100", f"L {mm(L_)}", 1, "Liste kuralı", kiris_formul, kiris_notu)
    for L_ in N.get("teras_yan_kirisleri_cm") or []:           # BK-49 (D-116): teras panelinin yan kirişi, yalnız `yan_kiris` yazan evde
        ekle("1002", "Kutu profil (kiriş) 100 × 100", f"L {mm(L_)}", 1, "Liste kuralı",
             "teras panelli verandanın yan kenarı: duvardan panelin dış kenarına (cikma_cm), evin paftasındaki gibi (İş Emri `yan_kiris`)",
             "Lokman, kart 16 Kasım 2026 12:10:16 \"Yalnız bu evde\" (D-116); paftada 80 × 80 × 2010")
    for L_ in N.get("nis_agizlari_cm") or []:                  # BK-14 ek: giriş nişinin ağzı; dikmesi yok, kiriş duvardan duvara
        ekle("1002", "Kutu profil (kiriş) 100 × 100", f"L {mm(L_)}", 1, "Liste kuralı", "nişin ağzı, duvardan duvara (aks arası)",
             "duvarsız açıklığa kiriş gelir, aks arası (Lokman, kart 22 Ekim); nişe uygulanması yorum (BK-14 ek)")
    for L_ in N.get("ic_kirisler_cm") or []:                    # paftadaki yeşil kesikli profil (Lokman, 21 Ekim 16:22); Motor'da duvarsız sınır
        ekle("1002", "Kutu profil (kiriş) 100 × 100", f"L {mm(L_)}", 1, "Liste kuralı",
             "duvarsız sınırın boyu (İş Emri'nde açık sınır, aks arası)" if N["kaynak"] == "Motor" else "paftadan okunan kiriş boyu (çatı kenarında değil: duvarsız açıklık)",
             "E5 L 3255 ve TS-01 L 2800 gerçek listelerde var; duvarsız açıklığa kiriş gelir (Lokman, kart 22 Ekim)")
    tk_ = None
    for t_ in N.get("tavan_kirisleri") or []:                  # D-107: makas yönünde 7 m'yi aşan açıklığın kirişi; ucunda kolon yok
        tk_ = tk_ or _tavan_kirisi_kurali()
        if t_.get("uc") == "kolon":                              # D-127 (BK-58): verandada kiriş açık kenardaki kolondan gövdenin duvarına
            ek_ = [v for v in (tk_["oturma"], tk_["kolona_oturma"]) if v]
            ekle("1002", tk_["kalem"], f"L {mm(t_['liste_boyu_cm'])}", 1, "Liste kuralı",
                 f"tavan kirişi ({t_['oda']}, makas yönünde açıklık {sy(t_['aciklik_cm'])} cm > {sy(tk_['esik'])}, açık kenarların kirişlerinin "
                 f"arası): yüzden yüze {sy(t_['yuzden_yuze_cm'])}"
                 + (f" + {' + '.join(sy(v) for v in ek_)}" if len(set(ek_)) > 1 else f" + 2 × {sy(ek_[0])}" if len(ek_) == 2 else
                    f" + {sy(ek_[0])}" if ek_ else "")
                 + " (bir ucu açık kenardaki kolonda, öteki duvarda; yeni kolon yok)",
                 "Lokman, 19 Kasım 2026 19:05:44 \"verandanın tam ortasınada yani profil koyduğun yerede dikey bir kiriş gelecek makası ortadan "
                 "taşıması için\" (D-127); tavan kirişi D-107")
            continue
        ekle("1002", tk_["kalem"], f"L {mm(t_['liste_boyu_cm'])}", 1, "Liste kuralı",
             f"tavan kirişi ({t_['oda']}, makas yönünde açıklık {sy(t_['aciklik_cm'])} cm > {sy(tk_['esik'])}): yüzden yüze {sy(t_['yuzden_yuze_cm'])}"
             f" + 2 × {sy(tk_['oturma'])} (iki ucu duvarda; uçta kolon yok)",
             "Lokman, 15 Kasım 2026: 09:47:33 \"eşik 7 metre olsun\"; kart 10:22:40 \"Evet, bu kuralla\"; kart 10:48:34 \"Eskizdeki gibi\" (D-107)")
    for u_ in N.get("tavan_kirisi_uyarilari") or []:            # K21: yer bulunamadı ya da iki eşit yer: kiriş yazılmaz, sorulur
        ekle("1002", "Kutu profil (kiriş) 100 × 100", "L ?", None, "Kural yok", f"UYARI: {u_} (D-107)", "")
    ec = Counter((e["duvar"], e["cins"]) for e in N["ekler"])
    ek_s = Counter((e["duvar"], e["cins"]) for e in N["ekler"] if e["sacak"])
    ayri, uyari_h = _dis_h_turleri(N, ec)                       # BK-163 (D-273): yeni evde dış H iki satır (kulaklı, dübelli)
    if ayri:
        for tur, tur_adi, neden in DIS_H_TURLERI:
            ekle("1002", f"H {dk} {tur_adi} (dış pano eki)", f"{dk} × {dk} × {mm(H0)}", ayri["pano_eki"][tur], "Sayım", f"dış ekte bir H; {neden}",
                 DIS_H_KAYNAGI, pafta=("h_plani", "dis"))
    else:
        ekle("1002", f"H {dk} (dış pano eki)", f"{dk} × {dk} × {mm(H0)}", ec[("dis", "pano_eki")], "Sayım", "her dış ekte bir H" + uyari_h, "kulaklı / dübelli ayrımı: aday",
             aday=f"kulaklı {ek_s[('dis', 'pano_eki')]} / dübelli {ec[('dis', 'pano_eki')] - ek_s[('dis', 'pano_eki')]}",
             aday_notu="makasın denk geldiği dış ek kulaklı; PK-01 12 / 7, PK-02 8 / 9, PK-06 13 / 6 tuttu", pafta=("h_plani", "dis"))
    arti = sum(1 for e in N["ekler"] if e.get("arti"))
    ekle("1002", f"H standart {ic_kal} (iç pano eki)", f"{ic_kal} × {ic_kal} × {mm(H0)}", ec[("ic", "pano_eki")], "Sayım", "her iç ekte bir H"
         + (f"; UYARI: {arti} dört kollu (+) birleşim burada pano eki sayıldı, birleşim profili kural kitabında yok" if arti else ""),
         pafta=("h_plani", "h_standart"))
    if ayri:
        for tur, tur_adi, neden in DIS_H_TURLERI:
            ekle("1002", f"3'lü H {dk} × {dk} × {ic_kal} {tur_adi} (dış duvar T'si)", f"L {mm(H0)}", ayri["uclu"][tur], "Sayım",
                 f"iç duvarın dış duvara geldiği T; {neden}", DIS_H_KAYNAGI, pafta=("h_plani", "uclu_dis"))
    else:
        ekle("1002", f"3'lü H {dk} × {dk} × {ic_kal} (dış duvar T'si)", f"L {mm(H0)}", ec[("dis", "uclu")], "Sayım", "iç duvarın dış duvara geldiği T", "",
             aday=f"kulaklı {ek_s[('dis', 'uclu')]} / dübelli {ec[('dis', 'uclu')] - ek_s[('dis', 'uclu')]}", aday_notu="aynı kural; PK-01 2 / 3, PK-02 2 / 3",
             pafta=("h_plani", "uclu_dis"))
    ekle("1002", f"3'lü H standart {ic_kal} (iç T)", f"L {mm(H0)}", ec[("ic", "uclu")], "Sayım", "iç–iç T birleşimi", pafta=("h_plani", "uclu_standart"))
    dubelli = ec[("dis", "pano_eki")] + ec[("dis", "uclu")]
    for olcu, n in sorted(Counter(a["olcu"] for a in pen_k).items()):   # O12: pencere alıcıya ait olsa da karkas bizde (PK-07 C × 4)
        en, boy = pencere_olcusu(olcu)
        ekle("1002", kor_kasa_adi(en, boy, dka), f"{en * 10} × {boy * 10}", n, "Kural (Portatifev)",
             "her karkaslı pencereye bir (PK-01 dersi 3; PK-07 alıcıya ait pencerede de 4)", "", aday=0, aday_notu="Şablon B (PK-02): hazır karkas yok, U'lar yerinde",
             pafta=("pencere_karkasi",))
    if not pencere_alici:
        ua = r("cektirme_u_100_aday")
        ekle("1002", f"Çektirme U'su {dk}", f"{dk} × {cu_boy}", r("cektirme_u_100"), "Kural (Portatifev)",
             f"karkas hazır gidince {r('cektirme_u_100')} sabit (PK-01: \"pencere özel iletiliyor, 2 fix\")",
             aday=TAVAN(sum(2 * pencere_olcusu(a["olcu"])[0] for a in pen_k) / cu_cm + ua["ek"]), aday_notu=f"Şablon B (PK-02 6 ✓): karkaslı pencerelerde (2 × en = {sum(2 * pencere_olcusu(a['olcu'])[0] for a in pen_k)} cm) ÷ {sy(cu_cm)} + {ua['ek']}")
        ekle("1002", f"{dka} pencere U'su H geçen", "L 2500", r("pencere_u_h_gecen"), zayif("pencere_u_h_gecen"), f"sabit {r('pencere_u_h_gecen')} (yalnız PK-01)",
             aday=r("pencere_u_h_gecen_aday_pencere_basina") * len(pen_k), aday_notu=f"Şablon B (PK-02 8 ✓): karkaslı pencere {len(pen_k)} × {r('pencere_u_h_gecen_aday_pencere_basina')}")
    cy = N.get("cektirme_yerleri")
    if cy is not None:                                          # İE-27 (Lokman, 3 Kasım 2026 09:52, madde 13): yeri planın birleşimlerinden
        ic_e = "100'lüğe" if ic_kal >= 100 else "60'lığa"
        gecis = "100'lük köşede 60'lığa geçiş" if dk == 100 else f"{dka} köşede {ic_e} geçiş"   # BK-25: 160 / 100'de "160'lık köşede 100'lüğe"
        gecis_yeri = f"{gecis}te"
        if ic_kal >= dk:                                        # BK-38 (D-105 madde 2): aynı kalınlıkta geçiş yok, köşeye gelen iç duvar
            gecis, gecis_yeri = f"{dka} köşeye gelen {dka} iç duvar", "dış köşeye gelen iç duvarda"
        ekle("1002", f"Çektirme U'su {ic_kal}" + (" (iç duvar)" if ic_kal >= 100 else ""), f"{ic_kal} × {cu_boy}", cy["t_orta"] + cy["dis_kose"] + cy["serbest"],
             "Kural (Lokman 3.11)",
             f"panonun ortasına T ile gelen bölme {cy['t_orta']} + {gecis} {cy['dis_kose']} + kapısız "
             f"serbest biten bölme {cy['serbest']}", f"3'lü H olmayan yerde duvar odalara bölünüyorsa, {gecis_yeri}, kapısız "
             "yarım kalan bölmede (İE-27)")
    else:                                                       # pafta kipi: birleşimler okunmuyor, eski kural
        ekle("1002", f"Çektirme U'su {ic_kal}" + (" (iç duvar)" if ic_kal >= 100 else ""), f"{ic_kal} × {cu_boy}", r("cektirme_u_ic"), "Kural (Portatifev)",
             f"sabit {r('cektirme_u_ic')} (PK-01 ve PK-02'de 2; açık Portatifev listelerinde 2–5, ortak ölçü bulunamadı); pafta kipinde "
             "birleşimler okunmuyor (İE-27 kuralı Motor kipinde)")
    # tavan taşıyıcısı (H8)
    to = r("tavan_omegasi")
    to_b = round(pb("tavan_omegasi") - to["pay_m"], 4)              # şablonun 3,65'i: parça boyu − pay
    L_duvar = sum(p["boy"] for p in N["panolar"] if p["duvar"] == "ic") / 100
    tavan_tipi = oz.get("tavan", oz.get("tavan şekli", "asma"))
    ters = "ters" in tavan_tipi
    if ters and ic_kal >= 100:                                  # O5: iç duvar 100 → duvar üstleri 100'lük duvar omegasında; hatlar duvar yüzünden
        L_hat, n_hat = omega_hatlari(N["kapali"], TERS_OMEGA_ARALIK_M, duvar_yuzu=True)
        ekle("1002", "60'lık tavan omegası (ters tavan)", f"60 × {mm_m(pb('tavan_omegasi'))}", TAVAN(L_hat / to_b + to["ek"]), "Şablon formülü (Portatifev)",
             f"oda hatları {od(L_hat)} m [{n_hat} hat, her {sy(TERS_OMEGA_ARALIK_M * 100)} cm'de bir, iki duvar yüzünde de] ÷ {sy(to_b)} + {to['ek']} (iç duvar üstleri 100'lük omegada)",
             "PK-07 36 tuttu (O5)", pafta=("tavan_omegasi",), aday=TAVAN(L_hat / to_b), aday_notu=f"\"+{to['ek']}\" eklenmeden")
    elif ters:
        L_hat, n_hat = omega_hatlari(N["kapali"], TERS_OMEGA_ARALIK_M)
        ekle("1002", "60'lık tavan omegası (ters tavan)", f"60 × {mm_m(pb('tavan_omegasi'))}", TAVAN((L_hat + L_duvar) / to_b + to["ek"]), "Şablon formülü (Portatifev)",
             f"(oda içi hatlar {od(L_hat)} m [{n_hat} hat, her {sy(TERS_OMEGA_ARALIK_M * 100)} cm'de bir] + iç duvar üstleri {od(L_duvar)} m) ÷ {sy(to_b)} + {to['ek']}",
             "tavan: " + tavan_tipi + "; duvar üstleri PK-03 tavan planında da var", pafta=("tavan_omegasi",),
             aday=TAVAN((L_hat + L_duvar) / to_b), aday_notu=f"Şablon B (PK-02): \"+{to['ek']}\" eklenmeden")
    elif ana.get("parapet"):
        # BK-152 (D-260): parapetli çatıda tavan paneli var; asma dizme tavan kurulmaz, tavan alçıpanı tavan panelinin altına vidalanır (Lokman kart
        # 19 Aralık 2026 21:40:47 UTC "Düşsün, tavan panelin altı"): 60'lık duvar omegası, tavan H'ı ve PVC omega kapak yazılmaz
        L_hat, n_hat = omega_hatlari(N["kapali"], ASMA_OMEGA_ARALIK_M)
        L_ic = 0.0 if ic_kal >= 100 else L_duvar
        if L_ic:                                                # 60'lık iç duvarın üstü: kart yalnız tavanın parçalarını sordu
            ekle("1002", "60'lık duvar omegası (iç duvar üstü)", f"60 × {mm_m(pb('tavan_omegasi'))}", None, "Kural yok",
                 f"iç duvar üstleri {od(L_ic)} m; parapetli çatıda asma dizme tavan yok (D-260), iç duvar üstünün omegası sorulmadı")
    else:
        L_hat, n_hat = omega_hatlari(N["kapali"], ASMA_OMEGA_ARALIK_M)
        L_ic = 0.0 if ic_kal >= 100 else L_duvar                # D-32 ek: 100'lük iç duvarın üstü 100'lük duvar omegasında (aşağıda)
        ekle("1002", "60'lık duvar omegası (asma dizme tavan)", f"60 × {mm_m(pb('tavan_omegasi'))}", TAVAN((L_hat + L_ic) / to_b + to["ek"]), "Şablon formülü (Portatifev)",
             (f"(oda içi hatlar {od(L_hat)} m [{n_hat} hat, her {sy(ASMA_OMEGA_ARALIK_M * 100)} cm'de bir] + iç duvar üstleri {od(L_ic)} m) ÷ {sy(to_b)} + {to['ek']}"
              if ic_kal < 100 else f"oda içi hatlar {od(L_hat)} m [{n_hat} hat, her {sy(ASMA_OMEGA_ARALIK_M * 100)} cm'de bir] ÷ {sy(to_b)} + {to['ek']} (iç duvar üstleri 100'lük duvar omegasında)"),
             "PK-01'de formül 21, girilen 8 (soru 1)", pafta=("duvar_omegasi_asma",), aday=TAVAN((L_hat + L_ic) / to_b),
             aday_notu=f"Şablon B (PK-02 16 ✓): \"+{to['ek']}\" eklenmeden")
    # N2 (sürüm 6): veranda tavanının omegası ayrı satır değil — PK-01, PK-03 ve PK-06 listelerinde tek omega satırı var (PK-03 dersi 10, PK-06)
    # Lokman, 21 Ekim 16:22: çatının altında kalıp kenarına gelmeyen her şeyin üstü (BK-12 PR-2e). Kenardakiler saçak ya da baş makas omegası alır
    ic_kalan = N.get("ic_kalan_dis_duvar_m", 0.0)
    kiris_ic = sum(N.get("ic_kirisler_cm") or []) / 100
    # O5: 100'lük iç duvarların üstü de 100'lük duvar omegası (PK-07 10, ters tavan); asma dizme tavanda da (Lokman, 30 Ekim 07:04: "iç duvar
    # üstü omegası diğer adı 100'lük duvar omegası"; D-32 ek). 60'lık tavan ya da duvar omegasında sayılmaz (GB-017'nin çift sayımı)
    ust100 = L_duvar if ic_kal >= 100 else 0.0
    dob = r("duvar_omegasi_100_bolen_m")
    terim = " + ".join(t for t, v in ((f"çatı kenarına gelmeyen dış duvarlar {od(ic_kalan)} m", ic_kalan),
                                      (f"çatı kenarında olmayan kirişler {od(kiris_ic)} m", kiris_ic), (f"100'lük iç duvarlar {od(ust100)} m", ust100)) if v)
    uyari = ("UYARI: kenarda olmayan kiriş okunmadı (ic_kirisler_cm yok); paftada çatı kenarında olmayan yeşil kesikli profil varsa eksik. "
             if N["kaynak"] == "pafta" and N.get("ic_kirisler_cm") is None else "")
    if dk != 100 and ic_kalan > 0:                             # BK-25 (D-60): 160'lık dış duvarın üstü 160'lık duvar omegası; kiriş ve iç duvar 100'lük
        ekle("1002", f"{dka} duvar omegası", f"{dk} × {mm_m(dob)}", TAVAN(ic_kalan / dob), "Kural (J2, O5)",
             f"çatı kenarına gelmeyen dış duvarlar {od(ic_kalan)} m ÷ {sy(dob)} (dış duvar {dk})", D60)
        ic_kalan = 0.0
        terim = " + ".join(t for t, v in ((f"çatı kenarında olmayan kirişler {od(kiris_ic)} m", kiris_ic), (f"100'lük iç duvarlar {od(ust100)} m", ust100)) if v)
    bos = ("çatı kenarına gelmeyen duvar ve kiriş yok (bütün dış duvarlar saçak ya da baş makas omegası alır)" if dk == 100 or not N.get("ic_kalan_dis_duvar_m")
           else f"çatı kenarına gelmeyen dış duvarlar {dka} duvar omegasında; kiriş ve 100'lük iç duvar yok")
    ekle("1002", "100'lük duvar omegası", f"100 × {mm_m(dob)}", TAVAN((ic_kalan + kiris_ic + ust100) / dob), "Kural (J2, O5)",
         uyari + (f"{terim} ÷ {sy(dob)}" if terim else bos),
         "Portatifev E2, E3, E5, PK-07 elle tuttu; TS-01 kuralla 2, girdide kiriş yok (üretilen 0); Şablon B bilgi: E1, E4, PK-06")
    sacak_m = sum(sum(o["hatlar"]) for _c, o in C)                # bütün saçaklar (sandviç kapaması da toplamdan; kitapta da)
    # Çatı panelli (makassız) parçanın kenarları kural kitabından (`panel_cati_kenarlari`; Lokman, 10 Ekim 10:18; prefabrikte 18 Ekim 19:22):
    # saçakta özel büküm saçak sacı, yanlarda sundurma kapama; o kenarlarda düz saçak sacı, saçak omegası ve alın sacı yok
    # (`ek_yapi_ve_korkuluk.cati_panelli_cati`). 7.3'te öteki kenarlar gibi sayılıyordu.
    pck, ep = _ortak(k, "panel_cati_kenarlari"), _ortak(k, "ek_yapi_ve_korkuluk", "cati_panelli_cati")
    panelli = lambda c: bool(c.get("makas_yok"))
    alin_boy = lambda c, o: (sum(c["alin_kenarlari_m"]) if "alin_kenarlari_m" in c                  # İE-24: çatının kendi alın kenarları
                             else (2 * c["kalkan"] if c["tip"] == "besik" else 2) * o["egik"])
    sacak_om = sum(sum(o["hatlar"]) for c, o in C if ep["sacak_omegasi"] or not panelli(c))
    sacak_sc = sum(sum(o["hatlar"]) for c, o in C if ep["sacak_saci"] or not panelli(c))
    alin = sum(alin_boy(c, o) for c, o in C if ep["alin_saci"] or not panelli(c))
    p_sacak = sum(sum(o["hatlar"]) for c, o in C if panelli(c))
    p_yan = sum(alin_boy(c, o) for c, o in C if panelli(c))
    haric = lambda kalan, hepsi: " (çatı panelli parçanın kenarı hariç)" if hepsi - kalan > 1e-9 else ""   # noqa: E731
    ob0 = N.get("ozel_bukum") or {}                             # O6: paftadaki özel büküm saçlar düz saçtan düşülür (PK-07 2 + 2)
    # Özel büküm çatı panelli çatının kenarındadır (Lokman, 10 Ekim 10:18: "yandan sandviç panel kötü görünmesin diye ... özel bükümlü kapama").
    # Çatı panelli parçası olan girdide paftanın özel büküm saçlarını kitabın kenar satırları sayar; paftanın sayısı o satırların notuna gider
    # (çıkarım: PK-07'de paftanın 2 + 2'si veranda saçağının kenarlarıdır, kitabın kenar kuralı da 2 + 2 verir)
    ob = {} if any(panelli(c) for c, _o in C) else ob0
    sob = r("sacak_omegasi_bolen_m")
    # BK-25 (D-60): 160'lık dış duvarın üstündeki saçak omegası 160'lık. Verandalı ya da çok parçalı çatıda saçak omegasının bir kısmı kirişin
    # (100 × 100) üstünde (M-01) ve duvar ile kiriş üstü ayrılmıyor: satır eski adıyla (100'lük) sayılır, satırda uyarı yazar, Lokman'a sorulur.
    karma = dk != 100 and bool(len(C) > 1 or N["dikmeler"] or N.get("veranda_kenarlari_cm") or N.get("veranda_kirisleri_cm") or N.get("nis_agizlari_cm"))
    sk = 100 if karma else dk
    # D-54 madde 2 (Lokman 5 Kasım 10:41 "aynı normal çatı gibi saçak omegası"): Motor'un kubbesinde (`_kubbe_catilari`) kubbe duvarlarının
    # üstünde duvar boyunca (M-01 gibi); paftadan okunan kubbe girişinde (PK-08) duvar boyu yok, satır aynen
    kb_om = sum(c.get("duvar_m", 0.0) for c in kubbeler)
    kb_not = f" + kubbe duvarları {od(kb_om)} m (D-54)" if kb_om else ""
    ekle("1002", f"{kalinlik_adi(sk)} saçak omegası", f"{sk} × {mm_m(sob)}", TAVAN((sacak_om + kb_om) / sob), "Kural (PK-01)",
         ("UYARI (BK-25): 160'lık dış duvarın üstündeki saçak omegası 160'lık olmalı (D-60); verandalı ya da çok parçalı çatıda duvar ve kiriş "
          "üstü ayrılmıyor, satır 100'lük sayıldı; Lokman'a sorulur. " if karma else "")
         + f"saçak kenarları {od(sacak_om)} m{haric(sacak_om, sacak_m)}{kb_not} ÷ {sy(sob)}, bir kez yukarı", "PK-01 9, PK-02 7 tuttu")
    ps, bs = _ortak(k, "parca_boyu_m", "sacak_saci"), _ortak(k, "bindirme_m", "sacak_saci")
    par_s = ana.get("parapet")
    if par_s:
        # BK-152 (D-260): parapetli çatıda saçak sacı yok (Lokman kart 19 Aralık 2026 21:30:15 UTC "Düşsün, saçak altı Boardex"). Parapetin
        # Boardex'i tek satır, Tavan başlığında: yalnız dış yüz ve 40 cm çıkmanın altı; iç yüz ve üst kaplanmaz (Lokman 20 Aralık 2026 06:05:46,
        # 06:05:59, 06:06:55, 06:07:21 UTC). Dış yüz = dış çevre × karkas; çıkmanın altı = çıkma × orta çevre
        from .cati_prefabrik import PARAPET_LISTE as PL_s
        cik_ = par_s["cikma"] / 100
        cev_d = 2 * sum(par_s["dis_cm"]) / 100
        orta_ = cev_d - 4 * cik_
        kark_ = (par_s["yukseklik"] - PL_s["ust_kaplama_cm"]) / 100
        fire_s, lev_s = zay("boardex"), lev("boardex")
        alan_s = cev_d * kark_ + orta_ * cik_
        ekle("1004", "Parapet Boardex Kaplama",
             levha(f"{sy(_ortak(k, 'levha_kalinligi_mm', 'boardex'))} × 1200 × 2400", lev_s), TAVAN(alan_s * fire_s / lev_s), "Kural (D-260)",
             f"dış yüz {od(cev_d)} m × {od(kark_)} m + çıkmanın altı {sy(par_s['cikma'])} cm × orta çevre {od(orta_)} m = {od(alan_s)} m² × "
             f"{sy(fire_s)} ÷ {sy(lev_s)}; iç yüz ve üst kaplanmaz; saçak sacı yazılmaz",
             "Lokman, 20 Aralık 2026 06:05:46 UTC \"parapet kaplamayı Tek satırda 'Parapet Boardex Kaplama' satırı aç sadece altını ve dışa bakan "
             "yüzünü hesapla iç kaplanmayacak\"; 06:07:21 UTC \"'Parapet Boardex Kaplama' TAVAN başlığına ekle\"")
    else:
        ekle("1002", "Saçak sacı (30'luk, 3'ü menfezli)", f"300 × {mm_m(ps)}", TAVAN(sacak_sc / (ps - bs)) - ob.get("sacak", 0), "Kural",
             f"saçak kenarları {od(sacak_sc)} m{haric(sacak_sc, sacak_m)} ÷ {sy(ps - bs)}" + (f" − özel büküm {ob['sacak']}" if ob.get("sacak") else ""),
             "PK-01 ve PK-02'de tuttu; PK-07 9 + 2")
    if ob.get("sacak"):
        ekle("1002", "Özel büküm saçak sacı", f"L {mm_m(ps)}", ob["sacak"], "Pafta", "özel büküm saçlar paftası", "PK-07 2 tuttu")
    alin_hepsi = sum(alin_boy(c, o) for c, o in C)
    pa_, ba_ = _ortak(k, "parca_boyu_m", "alin_saci"), _ortak(k, "bindirme_m", "alin_saci")
    (lambda *a_, **k_: None if ana.get("parapet") else ekle(*a_, **k_))("1002", "Alın sacı (30'luk)", f"300 × {mm_m(pa_)}", TAVAN(alin / (pa_ - ba_)) - ob.get("alin", 0),
         "Kural", f"alın eğik kenarları {od(alin)} m{haric(alin, alin_hepsi)} ÷ {sy(pa_ - ba_)}" + (f" − özel büküm {ob['alin']}" if ob.get("alin") else ""),
         "PK-01 ve PK-02'de tuttu; PK-07'nin listesinde 9 + özel büküm 2 (iki kenar birlikte yuvarlanmış), kitap kenarları ayrı yuvarlar: 10 + sundurma kapama 2")
    if ob.get("alin"):
        ekle("1002", "Özel büküm alın sacı", f"L {mm_m(pa_)}", ob["alin"], "Pafta", "özel büküm saçlar paftası", "PK-07 2 tuttu")
    ss_ = any("uc_yanlari_m" in c for c, _o in C if panelli(c))      # D-232: kenar sacları montaj rehberindeki adlarla ve yerlerle
    for anahtar, boy_k, kenar, ob_k in (("sacak", p_sacak, "saçakları", "sacak"), ("yan", p_yan, "eğik kenarları (yanları)", "alin")):
        if boy_k > 0 and ss_:
            pr_ = pck[anahtar]
            pb_ = pr_["parca_boyu_m"] - pr_["bindirme_m"]
            if anahtar == "sacak":
                ekle("1002", "Panel sıfır saçak sacı", f"L {mm_m(pr_['parca_boyu_m'])}", TAVAN(boy_k / pb_), "Montaj rehberi (D-232)",
                     f"çatı panelli parçanın saçakları {od(boy_k)} m ÷ ({sy(pr_['parca_boyu_m'])} − {sy(pr_['bindirme_m'])} bindirme)",
                     "Lokman kart 8 Aralık 2026 22:13:00 UTC; rehberdeki panel sıfır saçak sacı (eski adı özel büküm saçak sacı)")
                continue
            uc = [x for c, _o in C if panelli(c) for x in c.get("uc_yanlari_m", [])]
            ekle("1002", "Sundurma yan kapama", f"L {mm_m(pr_['parca_boyu_m'])}", sum(TAVAN(x / pb_) for x in uc), "Montaj rehberi (D-232)",
                 f"çatı panelli parçanın açık uçları {' + '.join(od(x) for x in uc)} m, uç başına ayrı parça ({sy(pb_)} m'ye kadar bir parça); "
                 "köşe çaprazı yan sayılmaz", "Lokman kart 8 Aralık 2026 22:13:00 UTC; rehberdeki sundurma yan kapama (eski adı sundurma kapama)")
            kg = [x for c, _o in C if panelli(c) for x in c.get("kosegen_m", [])]
            if kg:
                pm_ = 2.8                                       # düz mahya L 2800 (M-16: tek kat panelin düz mahyası L 2800)
                ekle("1002", "Düz mahya (kırma hattı)", f"L {mm_m(pm_)}", TAVAN(max(kg) / pm_), "Montaj rehberi (D-232)",
                     f"köşe panelinin çaprazı {od(max(kg))} m ÷ {sy(pm_)} (iki kolun ortak kenarı, bir kez)",
                     "Lokman kart 8 Aralık 2026 22:13:00 UTC; rehberde köşe çaprazındaki düz mahya (63 m² evin kırma mahyası kesiti)")
        elif boy_k > 0:
            pr_ = pck[anahtar]
            ekle("1002", pr_["ad"], f"L {mm_m(pr_['parca_boyu_m'])}", TAVAN(boy_k / (pr_["parca_boyu_m"] - pr_["bindirme_m"])), "Kural kitabı",
                 f"çatı panelli parçanın {kenar} {od(boy_k)} m ÷ ({sy(pr_['parca_boyu_m'])} − {sy(pr_['bindirme_m'])} bindirme)",
                 "Lokman, 10 Ekim 10:18; prefabrikte 18 Ekim" + (f"; paftanın özel büküm saçlarında {ob0[ob_k]} (O6)" if ob0.get(ob_k) else ""))
    teras_en = [c["boy_cm"] for c, _o in C if c.get("teras_paneli")]
    if teras_en:                                                # D-57: teras panelinde damlalık, terasların genişliğinden (Lokman, 5 Kasım 11:02)
        td = r("teras_damlaligi.parca_boyu_m")
        ekle("1002", "Damlalık", f"L {mm_m(td)}", TAVAN(sum(teras_en) / 100 / td - 1e-9), "Kural (Lokman 5.11 11:02, D-57)",
             f"teras genişlikleri {' + '.join(od(x / 100) for x in teras_en)} = {od(sum(teras_en) / 100)} m ÷ {sy(td)}, yukarı",
             "AP-26'nın gerçek listesinde L 2500 × 12; kural Lokman'ın: L 2800, ön ve arka terasın genişliği birlikte")
    kk = lambda c: 0 if c.get("acik") else c["kalkan"]          # N1: açık çatı parçasının kalkanının altında duvar yok (PK-06 veranda)
    kalkan = sum((c["kalkan_duvar_cm"] / 100 if c.get("kalkan_duvar_cm") is not None else kk(c) * c["aciklik_cm"] / 100) for c, _o in C)   # 6.1: paftadaki kalkan duvarı
    acik_not = " (açık çatı parçası sayılmaz, N1)" if any(c.get("acik") for c, _o in C) else ""
    # Baş makas omegası saçak ucundan saçak ucuna, baş makasın boyunca (Lokman, 29 Ekim 13:12; D-32): kalkan başına açıklık + 2 × saçak.
    # Taşan verandanın kalkanı dış kirişin üstündedir (`kalkan_kirisli`): omegası veranda saçağından saçağına. Kirişsiz açık parça sayılmaz (N1).
    # Önceki kural (baş makasın altındaki duvar; PK-01 dersi 5, PK-06 7) aday sütununda
    kb = lambda c: c["kalkan"] if c.get("kalkan_kirisli") else kk(c)
    kalkan_s = sum(kb(c) * (c["aciklik_cm"] / 100 + 2 * o["sac"]) for c, o in C)
    bm_not = ((" (kirişsiz açık çatı parçası sayılmaz, N1)" if any(c.get("acik") and not c.get("kalkan_kirisli") for c, _o in C) else "")
              + (" (taşan verandanın dış kirişindeki dahil)" if any(c.get("kalkan_kirisli") for c, _o in C) else ""))
    bmo = r("bas_makas_omegasi_bolen_m")
    ekle("1002", "Baş makas omegası", f"L {mm_m(bmo)}", TAVAN(kalkan_s / bmo), "Kural (Lokman 29.10 13:12, D-32)",
         f"baş makasların boyu saçak ucundan saçak ucuna {od(kalkan_s)} m ÷ {sy(bmo)}" + bm_not, "Şablon B: PK-02 7 tuttu",
         aday=TAVAN(kalkan / bmo), aday_notu=f"önceki kural: baş makasların altındaki duvar {od(kalkan)} m ÷ {sy(bmo)} (PK-01 dersi 5, PK-06 7)" + acik_not)
    bzb = _ortak(k, "bas_makas_z", "parca_boyu_m")              # kitabın baş makas Z'si (L 2800); PK-02, PK-06, PK-07 paftalarında da
    if "alin_kenarlari_m" in ana:                               # İE-24: girintili gövdede çatının görünen alın kenarları, kenar başına (cumbanın
        z_k = [e for c, _o in C for e in c.get("alin_kenarlari_m", [])]   # dış ucundaki baş makas dahil; ana çatının cumba üstündeki kısa kenarı da)
        ekle("1002", "Baş makas Z'si", f"L {mm_m(bzb)}", sum(TAVAN(e / bzb - 1e-9) for e in z_k), "Kural (O7)",
             f"çatının görünen alın kenarları ({len(z_k)} kenar: ana çatının ve cumbaların baş makasları) × ⌈eğik ÷ {sy(bzb)}⌉, kenar başına",
             "PK-07 8, PK-06 8, PK-02 8 tuttu; PK-01'de 0; girintili gövdede kenarlar çatının kendi kenarlarından (İE-24)")
    else:
        # ana çatı ve taşan verandanın kirişli kalkanı (kalkan betopanlı, kenar detayı ana çatınınki; D-31 veranda çatısı ana çatının küçüğü)
        z_ver = [(c, o) for c, o in C if c is not ana and c.get("kalkan_kirisli")]
        z = sum(kb(c) * (2 if c["tip"] == "besik" else 1) * TAVAN(o["egik"] / bzb) for c, o in [(ana, ao), *z_ver])
        ekle("1002", "Baş makas Z'si", f"L {mm_m(bzb)}", z, "Kural (O7)",
             f"ana çatının alın kenarları (beşikte her baş makasın iki eğik kenarı, tek yönde bir) × ⌈eğik ÷ {sy(bzb)}⌉"
             + (" (taşan verandanın kirişli kalkanı dahil)" if z_ver else ""),
             "PK-07 8, PK-06 8, PK-02 8 tuttu; PK-01'de 0")
    bmb = r("bas_makas_betopani")
    bet = 0
    # taşan verandanın kirişli kalkanı da betopanlıdır: dış kiriş omegası "betopanın gireceği U yanaklı" (D-32 madde 2; K5b TK-01 kıyası)
    for c, o in C:
        if kb(c):
            yuks = (c["aciklik_cm"] / (200 if c["tip"] in IKI_YUZ else 100) + o["sac"] * (1 if c["tip"] in IKI_YUZ else 2)) * o["eg"]
            bet += kb(c) * TAVAN(bmb["katsayi"] * 0.5 * (c["aciklik_cm"] / 100 + 2 * o["sac"]) * yuks / bmb["levha_m2"])
    ekle("1002", "Baş makas betopanı", levha("1250 × 2500", bmb["levha_m2"]), bet, "Kural (H5)", f"baş makas başına ⌈{sy(bmb['katsayi'])} × saçaklı üçgen ÷ {sy(bmb['levha_m2'])}⌉" + bm_not, "PK-01 4, PK-02 6, PK-06 6")
    acb = r("alt_cerceve_bolen_m")
    if dk != 100:                                               # BK-25 (D-60): dış duvarın alt çerçevesi 160'lık, iç duvarınki iç kalınlıkta
        ekle("1002", f"{dka} alt çerçeve", f"{dk} × {mm_m(acb)}", TAVAN(N["dis_cevre_m"] / acb), "Şablon formülü (H4)",
             f"dış duvarlar {od(N['dis_cevre_m'])} m (veranda sayılmaz) ÷ {sy(acb)}", D60)
        ekle("1002", f"{kalinlik_adi(ic_kal)} alt çerçeve", f"{ic_kal} × {mm_m(acb)}", TAVAN(L_duvar / acb), "Şablon formülü (H4, O8)",
             f"{kalinlik_adi(ic_kal)} iç duvarlar {od(L_duvar)} m ÷ {sy(acb)}", "Lokman: alt çerçeve her zaman 3750")
    elif ic_kal >= 100:                                         # O8: iç duvar 100 → tek satır (PK-07 16)
        ekle("1002", "100'lük alt çerçeve", f"100 × {mm_m(acb)}", TAVAN((N["dis_cevre_m"] + L_duvar) / acb), "Şablon formülü (H4, O8)",
             f"(dış duvarlar {od(N['dis_cevre_m'])} + 100'lük iç duvarlar {od(L_duvar)}) m ÷ {sy(acb)}", "PK-07 16 tuttu")
    else:
        ekle("1002", "100'lük alt çerçeve", f"100 × {mm_m(acb)}", TAVAN(N["dis_cevre_m"] / acb), "Şablon formülü (H4)", f"dış duvarlar {od(N['dis_cevre_m'])} m (veranda sayılmaz) ÷ {sy(acb)}",
             "PK-01 9, PK-02 9 tuttu")
        ekle("1002", "60'lık alt çerçeve", f"60 × {mm_m(acb)}", TAVAN(L_duvar / acb), "Kural (Lokman 13.10, R1)", f"iç duvarlar {od(L_duvar)} m ÷ {sy(acb)}",
             "Lokman: alt çerçeve her zaman 3750 (2026 listelerinde 60 × 2500 yazıyordu)", aday=TAVAN(L_duvar / r("alt_cerceve_60_aday_bolen_m")),
             aday_notu=f"listelerdeki L {mm_m(r('alt_cerceve_60_aday_bolen_m'))}")

    if kubbeler:
        kubbe_takimi("1002")

    # ── 1003 Kapı ve pencere ────────────────────────────────────────────────
    for a in (a for a in acl if a["tur"] == "dis_kapi"):
        kapi_alici = a.get("dograma") == "alıcıya ait" or "alıcı" in oz.get("dış kapı", "")
        if a.get("kapi_turu") == "pvc_cam":                    # D-52: komple cam PVC kapı (paftanın kapı detayı 88 × 208 iç ölçü)
            ekle("1003", "PVC kapı (beyaz, komple cam)", "900 × 2100", 0 if kapi_alici else 1, "İş Emri (D-52)",
                 kaynak_ad + ("; alıcıya ait" if kapi_alici else "") + f"; kapi_turu pvc_cam, çizimde {mm(a['genislik'])}",
                 "AP-26 paftasının kapı detayı (88 × 208 iç ölçü); gerçek listesi PVC KAPI + BEYAZ 90 × 210: 1")
            continue
        ekle("1003", f"Prefabrik çelik kapı ({'SAĞ' if a.get('mentese') == 'sag' else 'SOL'})", "900 × 2000", 0 if kapi_alici else 1, "Sayım",
             kaynak_ad + ("; alıcıya ait" if kapi_alici else "") + f"; ölçü listede her zaman 90 × 200 (L4; çizimde {mm(a['genislik'])})")
    kapilar = Counter(a.get("mentese") for a in acl if a["tur"] == "ic_kapi")
    for ment, n in sorted(kapilar.items(), key=lambda x: str(x[0])):
        ekle("1003", f"Amerikan kapı (80'lik kanat) ({'SAĞ' if ment == 'sag' else 'SOL' if ment == 'sol' else '?'})", "82 × 196", n, "Sayım",
             "menteşe D-13 (PK-01 3 / 2, PK-02 1 / 3 tuttu)")
    if pencere_alici:
        ekle("1003", "Pencere grubu", "—", 0, "İş Emri", "alıcıya ait (PK-01 dersi 1)")
    else:
        for olcu, n in sorted(Counter(a["olcu"] for a in pen).items()):
            en, boy = pencere_olcusu(olcu)
            ekle("1003", "PVC vasistas" if (en <= ps_["vasistas_en_cm"] and boy <= ps_["vasistas_boy_cm"]) else "PVC pencere", f"{en}/{boy}", n, "Sayım", kaynak_ad)

    # ── 1004 Tavan ──────────────────────────────────────────────────────────
    ta, fire_t, lev_a = r("tavan_alcipani"), zay("tavan_alcipan"), lev("alcipan")
    # veranda tavanı (kitap `veranda_tavani.prefabrik`: prefabrikte yeşil alçıpan; Lokman, 7 Ekim 07:45; prefabrikte 18 Ekim 19:22). Çatı panelli açık
    # parçanın (veranda saçağı) tavanı çatının saçaklı planıyla (`panel_cati_kenarlari.acik_alan.tavan`); hangi açık mahali örttüğü girdide yok:
    # örttüğü alan, kalan açık alanı aşmadan planı kadar sayılır (çıkarım; PK-07'de plan veranda alanına eşit)
    ver_dis = sum(x["alan_m2"] for x in N["acik"])
    ver, ver_not = ver_dis, ""
    if N["acik"] and _ortak(k, "veranda_tavani", "prefabrik") != "yesil_alcipan":
        raise ValueError("veranda_tavani.prefabrik: prefabrik liste veranda tavanını yalnız yeşil alçıpanla yazar")
    acik_p = [(c, o) for c, o in C if panelli(c) and c.get("acik")]
    if acik_p:
        if pck["acik_alan"]["tavan"] != "cati_plani":
            raise ValueError("panel_cati_kenarlari.acik_alan.tavan: prefabrik liste yalnız çatının planını bilir")
        kalan = ver_dis
        for c, o in acik_p:
            plan = o["yuz"] * o["egik"] / math.sqrt(1 + o["eg"] ** 2) * o["mahya_boy"]
            ort = min(plan, kalan)
            kalan -= ort
            ver += plan - ort
        ver_not = f" (çatı panelli açık parçanın saçaklı planıyla; dış ölçüyle {od(ver_dis)})" if abs(ver - ver_dis) > 1e-9 else ""
    yesil = tavan_islak + ver
    n_beyaz = ASAGI(tavan_kuru * fire_t / lev_a + ta["kuru_ek"])
    n_yesil = ASAGI(yesil * fire_t / lev_a + ta["islak_ek"]) if yesil else 0
    tavan_alici = alici_kalemi(alici, "tavan_alcipani")           # D-264 (BK-155): tavan alçıpanı alıcıya ait; satırlar kalır, adet 0
    if tavan_alici:
        n_beyaz = n_yesil = 0
    if tavan_alici:
        for ad_t in ("Tavan beyaz alçıpan", "Tavan yeşil alçıpan"):
            ekle("1004", ad_t, levha("1200 × 2500", lev_a), 0, "İş Emri", "alıcıya ait",
                 "D-264 (Lokman 19 Aralık 2026 18:00:29): tavan alçıpanı alıcıya ait; alçıpan vidası kalan levhalardan")
    else:
        ekle("1004", "Tavan beyaz alçıpan", levha("1200 × 2500", lev_a), n_beyaz, "Şablon formülü (H6)",
             f"kuru tavan {od(tavan_kuru)} m² × {sy(fire_t)} ÷ {sy(lev_a)} + {ta['kuru_ek']}, aşağı", "PK-02 18 tuttu; PK-01 elle 8",
             aday=TAVAN(bina_m2 / lev_a) - (TAVAN(ver_dis / lev_a) if N['acik'] else 0),
             aday_notu=f"sürüm 1–2 (P6001): brüt ÷ {sy(lev_a)}, veranda düşülür")
        ekle("1004", "Tavan yeşil alçıpan", levha("1200 × 2500", lev_a), n_yesil, "Şablon formülü (H6)",
             f"(ıslak hacim {od(tavan_islak)}" + (f" + veranda tavanı {od(ver)}{ver_not}" if N["acik"] or acik_p else "") +
             f") m² × {sy(fire_t)} ÷ {sy(lev_a)} + {ta['islak_ek']}, aşağı",
             "PK-02 3 tuttu" + ("; veranda tavanı yeşil alçıpan (kitap; 7.3'te ayrı Boardex satırı, PK-07 2)" if N["acik"] or acik_p else ""))
    # çatı panelli parçanın kenar Boardex şeridi (`panel_cati_kenarlari.<acik_alan | ek_yapi>.kenar_boardex`): açık alanda yok, kapalı ek yapıda
    # yalnız saçağın ve yanların altı (`ek_yapi_ve_korkuluk.cati_panelli_cati.sacak_kaplamasi`)
    sk_ = ep["sacak_kaplamasi"]

    def kenar_eni(c):
        kb = pck["acik_alan" if c.get("acik") else "ek_yapi"]["kenar_boardex"]
        if kb == "yalniz_alt":
            return [sk_["alt_m"]]
        if kb is True:
            return [sk_["yuz_m"], sk_["alt_m"]]
        if kb is False:
            return []
        raise ValueError(f"panel_cati_kenarlari: bilinmeyen kenar_boardex {kb!r}")
    serit = [(sum(o["hatlar"]) + alin_boy(c, o), sum(kenar_eni(c))) for c, o in C if panelli(c)]
    serit = [(b, e) for b, e in serit if b * e > 0]
    n_bx = 0
    if serit:
        fire_b, lev_b = zay("boardex"), lev("boardex")
        serit_m2 = sum(b * e for b, e in serit)
        n_bx = TAVAN(serit_m2 * fire_b / lev_b)
        ekle("1004", urun_adi("Dış cephe Boardex (çatı panelli parçanın saçak ve yan altı)"),
             levha(f"{sy(_ortak(k, 'levha_kalinligi_mm', 'boardex'))} × 1200 × 2400", lev_b), n_bx, "Kural kitabı",
             " + ".join(f"{od(b)} m × {sy(e)} m" for b, e in serit) + f" = {od(serit_m2)} m² × {sy(fire_b)} ÷ {sy(lev_b)}",
             "kapalı ek yapının saçak ve yan altı (Lokman, 10 Ekim; PK-05'te yaklaşık 1,5 m²); 7.3'te yoktu")
    if "alçıpan" in oz.get("açıklama", "") or "alçıpan" in oz.get("iç cephe kaplaması", ""):
        da, fire_d = r("duvar_alcipani"), zay("duvar_alcipan")
        L_dis_ic = sum(p["boy"] for p in N["panolar"] if p["duvar"] == "dis") / 100
        bosluk = sum((pencere_olcusu(a["olcu"])[0] * pencere_olcusu(a["olcu"])[1] / 1e4) for a in pen) + \
            sum(da["kapi_en_m"] * da["kapi_boy_m"] * (2 if a["tur"] == "ic_kapi" else 1) for a in acl if a["tur"] in ("ic_kapi", "dis_kapi"))
        yuzey = (2 * L_duvar + L_dis_ic) * H0 / 100 - bosluk
        islak_duvar = sum(2 * (x["en_cm"] + x["derin_cm"]) / 100 for x in N["kapali"] if x["tur"] in ISLAK) * H0 / 100
        duvar_top = TAVAN(yuzey * fire_d / lev_a); duvar_yesil = ASAGI(islak_duvar * fire_d / lev_a)
        ekle("1004", "Duvar alçıpanı beyaz", levha("1200 × 2500", lev_a), duvar_top - duvar_yesil, "Kural (uydurma)",
             f"duvar yüzeyi (2 × iç {od(L_duvar)} + dış iç yüzü {od(L_dis_ic)}) × {sy(H0 / 100)} − boşluklar {od(bosluk)} (iç kapı {sy(da['kapi_en_m'])} × "
             f"{sy(da['kapi_boy_m'])}, iki yüz) = {od(yuzey, 1)} m² × {sy(fire_d)} ÷ {sy(lev_a)} = {duvar_top} − yeşil {duvar_yesil}",
             "paftanın açıklaması \"iç cephede alçıpan kaplama\"; PK-03 toplam 61 (62 tahmin)")
        ekle("1004", "Duvar alçıpanı yeşil", levha("1200 × 2500", lev_a), duvar_yesil, "Kural (J7)",
             f"ıslak hacim duvarları {od(islak_duvar, 1)} m² × {sy(fire_d)} ÷ {sy(lev_a)}, aşağı", "PK-03 7 (banyo)")
        ekle("1004", "Alçıpan destek straforu", f"paket / {sy(da['strafor_m2'])} m²", TAVAN(yuzey / da["strafor_m2"]), "Kural (J7)",
             f"duvar yüzeyi {od(yuzey, 1)} m² ÷ {sy(da['strafor_m2'])}", "PK-03 3")
    if fugali:                                                  # O1: fugalı cephe; ayrı betopan levhası yok, latalar var (PK-07)
        fc = r("fugali_cephe")
        kose_n = kc.get("dis", 0) + (kc.get("ic", 0) if ic_kal >= 100 else 0)
        dis_ek = ec[("dis", "pano_eki")] + ec[("dis", "uclu")]
        acl_f = acl; yer = ""                                   # BK-150 (D-258): fuga yalnız yazılan cephelerde; ek, köşe ve açıklık o duvarlardan
        if fs is not None:
            kose_n = fs["kose"].get("dis", 0) + (fs["kose"].get("ic", 0) if ic_kal >= 100 else 0)
            dis_ek = fs["h"]
            acl_f = [a_ for p in N["panolar"] if p.get("fugali") for a_ in (p.get("aciklar") if p.get("karkasli") else [p["aciklik"]] if p["aciklik"] else [])]
            yer = f"; yalnız fugalı cephe ({', '.join(CEPHE_YAZISI[c_] for c_ in fs['cepheler'])}; D-258)"
        ekle("1004", "H'lar için lata (10 mm betopan, oymalı)", "100 × 2500", dis_ek + fc["h_lata_yedek"], "Kural (Lokman 13.10, R5)",
             f"dış 100'lük duvar H'ları {dis_ek} (dış H + dış 3'lü H) + {fc['h_lata_yedek']} yedek{yer}", "PK-07 30 tuttu")
        ekle("1004", "Köşe latası", "150 × 2500", kose_n, "Kural (O1)", f"10'luk köşe direği başına{yer}", "PK-07 5 tuttu")
        ekle("1004", "Köşe latası", "130 × 2500", kose_n, "Kural (O1)", f"10'luk köşe direği başına{yer}", "PK-07 5 tuttu")
        cevre_l = (sum(2 * sum(pencere_olcusu(a_["olcu"])) / 100 for a_ in (pen if fs is None else acl_f) if a_["tur"] == "pencere")
                   + sum(2 * fc["kapi_boy_m"] + fc["kapi_en_m"] for a_ in acl_f if a_["tur"] == "dis_kapi"))
        n28 = ASAGI(cevre_l / fc["lata_boyu_m"] + 1e-9); kalan = cevre_l - n28 * fc["lata_boyu_m"]
        ekle("1004", "Pencere latası", f"100 × {mm_m(fc['lata_boyu_m'])}", n28, "Kural (O1)",
             f"pencere çevreleri + dış kapı (2 × {sy(fc['kapi_boy_m'])} + {sy(fc['kapi_en_m'])}) = {od(cevre_l)} m ÷ {sy(fc['lata_boyu_m'])}, aşağı{yer}", "PK-07 10 tuttu")
        ekle("1004", "Pencere latası", f"100 × {mm_m(fc['lata_kisa_boyu_m'])}", TAVAN(kalan / fc["lata_kisa_boyu_m"]) if kalan > fc["artik_esik_m"] else 0,
             "Kural (O1)", f"artan {od(kalan)} m ({sy(fc['artik_esik_m'])} m'yi geçerse) ÷ {sy(fc['lata_kisa_boyu_m'])}", "PK-07 1 tuttu")
    yal = r("yalipan_dis_cephe")                                # D-214 (BK-119): İş Emri dış cepheyi Yalıpan yazarsa; yazmayan liste aynen
    if yal["anahtar_kelime"] in oz.get("dış cephe kaplaması", ""):
        if yal["kalkan"] or yal["lata"]:
            raise ValueError("yalipan_dis_cephe: kalkan ya da lata sayan kural bu üreteçte yok (D-214)")
        acl_dis = [a for p in N["panolar"] if p["duvar"] == "dis"
                   for a in (p.get("aciklar") if p.get("karkasli") else [p["aciklik"]] if p["aciklik"] else [])]
        pen_m2 = sum(pencere_olcusu(a["olcu"])[0] * pencere_olcusu(a["olcu"])[1] / 1e4 for a in acl_dis if a["tur"] == "pencere")
        n_dk = sum(1 for a in acl_dis if a["tur"] == "dis_kapi")
        kapi_m2 = n_dk * yal["kapi_en_m"] * yal["kapi_boy_m"]
        brut_d = N["dis_cevre_m"] * H0 / 100
        net_d = brut_d - pen_m2 - kapi_m2
        ekle("1004", yal["kalem"], yal["olcu"], TAVAN(net_d / yal["levha_m2"] - 1e-9), "Kural (Lokman 7.12, D-214)",
             f"dış duvar {od(N['dis_cevre_m'])} m × {sy(H0 / 100)} = {od(brut_d, 1)} m² − pencereler {od(pen_m2)} − dış kapı {n_dk} × "
             f"{sy(yal['kapi_en_m'])} × {sy(yal['kapi_boy_m'])} = {od(net_d, 1)} m² ÷ {sy(yal['levha_m2'])}, yukarı; zayiat ve lata yok",
             "aynı dış ölçülü 91 m² evin (2020) gerçek listesinde 200")
    if not ters and not ana.get("parapet"):                    # D-260: parapetli çatıda asma dizme tavan yok (kart 21:40:47 UTC)
        okap = r("omega_kapak")
        okb = round(okap["parca_m"] - okap["pay_m"], 4)
        ekle("1004", "Tavan H'ı L 1185 (asma dizme tavan)", "adet", TAVAN(tavan_net / (ASMA_OMEGA_ARALIK_M * TAVAN_H_ARALIK_M) + r("tavan_h_ek")), "Şablon formülü (Portatifev)",
             f"net tavan {od(tavan_net)} m² ÷ ({sy(ASMA_OMEGA_ARALIK_M)} × {sy(TAVAN_H_ARALIK_M)}) + {r('tavan_h_ek')}", "PK-01 66, PK-02 75")
        ekle("1004", f"PVC omega kapak L {mm_m(okap['parca_m'])} (asma dizme tavan)", "adet", TAVAN(L_hat / okb + okap["ek"]), zayif("omega_kapak"),
             f"oda içi omega hatları {od(L_hat)} m ÷ {sy(okb)} + {okap['ek']} (\"+{okap['ek']}\" yalnız PK-01)", "PK-01'in gerçek listesinde 10 (formül 10,03): tutmuyor", aday=TAVAN(L_hat / okb),
             aday_notu=f"Şablon B (PK-02 11 ✓): \"+{okap['ek']}\" eklenmeden")
    silte = _ortak(k, "silte_adet_m2")
    if silte_alici(alici):                                        # D-126 (BK-57): çatı izolasyonu alıcıya ait (TK-08 "çatı arası izocam")
        ekle("1004", f"Çatı şiltesi / izolasyonu ({sy(silte)} m²/paket)", "paket", 0, "İş Emri", "alıcıya ait",
             "D-126 (Lokman 19 Kasım 19:00:47): alıcıya ait izocam çatı şiltesidir")
    else:
        ekle("1004", f"Çatı şiltesi / izolasyonu ({sy(silte)} m²/paket)", "paket", TAVAN(bina_m2 / silte), "Liste kuralı", f"brüt {od(bina_m2)} ÷ {sy(silte)}",
             "Portatifev kaba hesabı (PK-01 6,4; girilen 4)",
             aday=TAVAN(sum(c["plan_m2"] if "plan_m2" in c else (c["aciklik_cm"] / 100 + 2 * o["sac"]) * o["mahya_boy"] for c, o in C if not c.get("acik")) / silte),
             aday_notu=f"Şablon B (PK-02 7, PK-06 11 ✓): saçaklı çatı tabanı ÷ {sy(silte)}; açık çatı parçası (veranda) şilte almaz (N1)")

    # ── 1005 Makas ──────────────────────────────────────────────────────────
    makas_ara = r("makas_aralik_cm")
    n_makas_top, asik_top = 0, 0
    asik_ara, asik_esik, tek_yon_asik = _ortak(k, "asik", "aralik_m"), r("asik_sacak_esigi_m"), False
    for c, o in C:
        ad = c.get("ad", "çatı")
        if c.get("teras_paneli"):                               # D-52: teras başına tek panel (8 cm C; paftada P1, P2), makas ve aşık yok
            ekle("1005", f"Teras paneli (hafif çelik C 80) · {ad}", "80 × 0,8", 1, "Paftadan (D-52)",
                 "teras başına bir panel: 8 cm C'den, duvardan dış kenara (Lokman, 4 Kasım 2026 20:42: \"8 cm genişliğinde C den oluşan panel\")",
                 "AP-26 paftası P1, P2; gerçek listesi PANEL 80 × 0,8: 2 (iki teras)")
            continue
        if c.get("mahal_paneli"):                               # D-144 (BK-69): açık mahalin tek eğimli panel çatısı, veranda başına bir panel
            ekle("1005", f"Çatı paneli (hafif çelik) · {ad}", "—", 1, "Kural (D-144)",
                 "veranda başına bir hafif çelik çatı paneli, makas ve aşık yok (Lokman, 22 Kasım 2026 05:08: \"evet 1 adet sayılsın\")",
                 "teras panelinin kuralı gibi (D-52: AP-26 teras başına 1; D-133: 80 m² sundurması 1)", pafta=("cati_paneli",))
            continue
        if c.get("makas_yok"):
            ekle("1005", f"Çatı paneli (hafif çelik) · {ad}", "—", None, "Kural yok", "makas ve aşık yerine hafif çelik çatı paneli", c.get("not", ""), pafta=("cati_paneli",))
            continue
        km = c.get("kirma_makas")
        n_m = (km["ana"] + km.get("cumba", 0) + km["kisa"] + km["capraz"] + km["kose_kisa"] if km else
               c["makas_adet"] if "makas_adet" in c else TAVAN(c["makas_kosu_cm"] / makas_ara - 1e-6) + 1)
        n_makas_top += n_m
        yer = (f"{c['makas_ozeti']} = {n_m}" if "makas_ozeti" in c             # BK-163 (D-273)
               else f"çatı tanımının makas yerleri ({c.get('makas_yeri')}; en çok {mm(makas_ara)} arayla) = {n_m}" if "makas_adet" in c
               else f"saçak duvarının pano koşusu {mm(c['makas_kosu_cm'])} ÷ {mm(makas_ara)} yukarı + 1 = {n_m}")
        if km and km.get("tur") == "iskelet":                  # BK-64 (D-139): kenar yöntemli kırma, makas planı onaylı eskizden
            kay_ = "BK-64: Lokman'ın 20 Kasım 2026 kartları (makas planı 08:45:03, aşık ve çatı paneli 08:57:26: \"Doğru, eskizdeki gibi\")"
            ana_ = [m for m in km["makaslar"] if m["rol"] == "ana"]
            ekle("1005", f"Makas (ana, mahyaya dik) · {ad}", f"açıklık {mm(c['aciklik_cm'])}", km["ana"], "Kural (BK-64)",
                 f"kesintisiz saçak duvarının pano eklemlerinde, kırma uçlarından en az {sy(km['mod_cm'])} cm içeride: "
                 f"{', '.join(sy(m['a']) for m in ana_)} = {km['ana']}; saçaktan saçağa", kay_)
            for (b0_, b1_), n_ in sorted(Counter(tuple(m["b"]) for m in km["makaslar"] if m["rol"] == "cumba").items()):
                vd_ = any(m["vadide"] and tuple(m["b"]) == (b0_, b1_) for m in km["makaslar"])
                ekle("1005", f"Makas (cumba{', vadide biter' if vd_ else ''}) · {ad}", f"açıklık {mm(b1_ - b0_)}", n_, "Kural (BK-64)",
                     "kanadın makası: saçak duvarının pano ekleminde, kanadın kesitini geçer"
                     + ("; uç bandının yanında vadide biter (ana çatının üstünde)" if vd_ else ""), kay_)
            for b_, n_ in sorted(Counter(round(k_["boy_cm"] * 10) for k_ in km["kisa_makaslar"]).items()):
                ekle("1005", f"Makas (kısa, kırma ucu) · {ad}", f"L {b_}", n_, "Kural (BK-64)",
                     "kırma ucunda uçtan ilk makasa: kırma noktalarında ve aradaki pano eklemlerinde ("
                     + "; ".join(f"uç {sy(u['uc_cm'])}: {', '.join(sy(v) for v in u['kisa_cm'])}" for u in km["uclar"]) + ")", kay_)
            for b_, n_ in sorted(Counter(round(k_["boy_cm"] * 10) for k_ in km["capraz_makaslar"]).items()):
                ekle("1005", f"Makas (çapraz, kırma) · {ad}", f"L {b_}", n_, "Kural (BK-64)",
                     "kırma ucunun dış köşesi başına bir, saçak köşesinden kırma hattı boyunca ilk makasa", kay_)
            ekle("1005", f"Çatı paneli (makas arası) · {ad}", "—", c["cati_paneli"], "Kural (BK-64)",
                 "kırma ucunun yüzü altında iki ana makasın arasındaki gözler: "
                 + ", ".join(f"{sy(a_)}–{sy(b_)}" for a_, b_ in c["cati_paneli_cm"]), kay_)
        elif km and km.get("tur") == "iki_uclu" and c.get("parapet"):   # BK-152 (D-260): parapetli kırma; satırlar onaylı tablodan
            from .cati_prefabrik import PARAPET_LISTE as PL
            pr_, sc_ = c["parapet"], float(c["sacak_cm"])
            kay_ = ("D-260: Lokman'ın 19 Aralık 2026 kartı 18:00:33 UTC \"Onaylıyorum, böyle girsin\" (çatı satırları tablosu); makas planı "
                    "17:01:21 UTC sözünden (`kurallar/prefabrik/parapet.json › liste`)")
            kesik = sum(u["kesik"] for u in km["uclar"])
            alt_ = mm(c["aciklik_cm"] + 2 * sc_)
            ekle("1005", f"Makas (ana, tam) · {ad}", f"açıklık {alt_}", km["ana"] - kesik, "Kural (D-260)",
                 f"saçak duvarının pano eklemlerinde {', '.join(sy(x) for x in km['ana_x_cm'])} = {km['ana']}; kırma hattının kestiği "
                 f"uçtaki {kesik} makas kesik sayılır; baş makas yok", kay_)
            ekle("1005", f"Makas (ana, kesik) · {ad}", f"açıklık {alt_}", kesik, "Kural (D-260)",
                 "her kırma ucunda ilk ana makas kırma hattında kesilir (üstü düz)", kay_)
            for u in km["uclar"]:
                ekle("1005", f"Makas (kısa, {u['uc']} uç) · {ad}", f"L {round(u['kisa_boy_cm'] * 10)}", u["kisa"], "Kural (D-260)",
                     f"uç duvarda {sy(km['mod_cm'])} cm arayla ({', '.join(sy(y) for y in u['kisa_y_cm'])}) = {u['kisa']}; "
                     f"uç duvardan ilk ana makasa {od(u['bant_cm'])} cm + makas ucu {od(sc_)} cm", kay_)
            for u in km["uclar"]:
                ekle("1005", f"Makas (çapraz, kırma, {u['uc']} uç) · {ad}", f"L {round(u['capraz_boy_cm'][0] * 10)}", len(u["capraz_boy_cm"]),
                     "Kural (D-260)", "köşe başına bir, makas ucu köşesinden kırma hattı boyunca ilk ana makasa", kay_)
            mk_, cp_ = PL["makas_kalinligi_cm"], PL["capraz_pay_cm"]
            dis_boy, dis_ac = pr_["dis_cm"]                             # parapet dıştan dışa: mahya yönünde, mahyaya dik
            orta = len(km["ana_x_cm"]) - 1
            uc_goz = sum(len(u["kisa_y_cm"]) - 1 for u in km["uclar"])
            tp_ = f"{sy(pr_['tavan_paneli'])} cm"
            ekle("1005", f"Tavan paneli (makas arası, {tp_}) · {ad}", f"{mm(km['mod_cm'])} × {mm(dis_ac)}", orta, "Kural (D-260)",
                 f"iki ana makasın arasındaki gözler {orta}; panel parapetin dış yüzünden dış yüzüne ({od(dis_ac)} cm), yatay, makasların arasında", kay_)
            uc_boy = sorted({round(u["bant_cm"] + pr_["cikma"] - mk_ / 2, 2) for u in km["uclar"]})
            ekle("1005", f"Tavan paneli (uç, kısa makas arası, {tp_}) · {ad}", " / ".join(f"{mm(km['mod_cm'])} × {mm(v)}" for v in uc_boy), uc_goz,
                 "Kural (D-260)", f"kırma uçlarında iki kısa makasın arasındaki gözler {uc_goz}; ilk ana makastan parapetin dış yüzüne "
                 f"(bant + {od(pr_['cikma'])} − makas kalınlığının yarısı {od(mk_ / 2)})", kay_)
            kose = PL["kose_tavan_paneli_kose_basina"] * 2 * len(km["uclar"])
            ka = sorted({round(u["bant_cm"] + pr_["cikma"] - mk_ / 2 - cp_, 2) for u in km["uclar"]})
            kb = sorted({round(u["ilk_kisa_cm"] + pr_["cikma"] - mk_ / 2 - cp_, 2) for u in km["uclar"]})
            ekle("1005", f"Tavan paneli (üçgen köşe, {tp_}) · {ad}", f"dik kenar {' / '.join(mm(v) for v in ka)} ve {' / '.join(mm(v) for v in kb)}", kose,
                 "Kural (D-260)", f"köşe başına {PL['kose_tavan_paneli_kose_basina']}, çapraz makasın iki yanında; düz dik üçgen, çapraz makasla "
                 f"{od(cp_)} cm pay; makas hizası boş", kay_)
            ucgen = PL["ucgen_cati_paneli_goz_basina"] * c["cati_paneli"]
            ux = km["mod_cm"] - mk_
            ekle("1005", f"Çatı paneli (üçgen, makas arası) · {ad}", f"{mm(ux)} × {mm(ux * math.hypot(1, float(c['egim_yuzde']) / 100))}", ucgen,
                 "Kural (D-260)", f"kesik makas ile ilk tam makasın arasındaki göz başına {PL['ucgen_cati_paneli_goz_basina']} "
                 f"({c['cati_paneli']} göz); üst yüzü makasın üst yüzüyle aynı", kay_)
            kark = pr_["yukseklik"] - PL["ust_kaplama_cm"]
            cer = Counter()
            for boy_c, n_c in ((dis_boy, 2), (dis_ac - 2 * pr_["kalinlik"], 2)):
                bol = 1
                while boy_c / bol > PL["parapet_cerceve_en_cok_cm"] + 1e-6:
                    bol += 1
                cer[round(boy_c / bol, 2)] += n_c * bol
            for boy_c, n_c in sorted(cer.items()):
                ekle("1005", f"Parapet çerçevesi (çelik karkas, {sy(pr_['kalinlik'])} cm) · {ad}", f"{mm(boy_c)} × {mm(kark)}", n_c, "Kural (D-260)",
                     f"dört cephede, tavan panelinin üstünde; uzun cephe {od(dis_boy)} cm, kısa cephe parapetlerin arasında "
                     f"{od(dis_ac - 2 * pr_['kalinlik'])} cm; {od(PL['parapet_cerceve_en_cok_cm'])} cm'yi aşan cephe eşit bölünür; karkas "
                     f"{od(pr_['yukseklik'])} − üst kaplama {od(PL['ust_kaplama_cm'])}", kay_)
            # parapet kaplaması bu grupta yok: Tavan başlığında tek satır "Parapet Boardex Kaplama" (Lokman 20 Aralık 2026 06:05:46–06:07:21 UTC)
        elif km and km.get("tur") == "iki_uclu":                 # İE-33: iki uçlu kırma, makas planı AP-01 paftasından (M01–M29, CP1–CP6)
            kay_ = "İE-33: AP-01 paftasının makas ve dere yerleşim planı (M01–M29: 11 ana, 14 kısa, 4 çapraz; CP1–CP6)"
            ekle("1005", f"Makas (ana, mahyaya dik) · {ad}", f"açıklık {mm(c['aciklik_cm'])}", km["ana"], "Kural (İE-33, pafta)",
                 f"kesintisiz saçak duvarının pano eklemlerinde, uç duvarların dış yüzünden en az {sy(km['mod_cm'])} cm içeride: "
                 f"{', '.join(sy(x) for x in km['ana_x_cm'])} = {km['ana']}; ön saçaktan arka saçağa", kay_)
            for u in km["uclar"]:
                ekle("1005", f"Makas (kısa, {u['uc']} uç) · {ad}", f"L {round(u['kisa_boy_cm'] * 10)}", u["kisa"], "Kural (İE-33, pafta)",
                     f"uç duvarın pano eklemlerinde ve kırma hattının ilk ana makası kestiği iki noktada ({', '.join(sy(y) for y in u['kisa_y_cm'])}) "
                     + (f"(251'lik pencere panosunun ortasında: {', '.join(sy(y) for y in u['pencere_ortasi_cm'])}; D-289) " if u.get("pencere_ortasi_cm") else "")
                     + f"= {u['kisa']}; uç duvardan ilk ana makasa {od(u['bant_cm'])} cm + saçak", kay_)
            for u in km["uclar"]:
                for b_, n_ in sorted(Counter(round(v * 10) for v in u["capraz_boy_cm"]).items()):
                    ekle("1005", f"Makas (çapraz, kırma, {u['uc']} uç) · {ad}", f"L {b_}", n_, "Kural (İE-33, pafta)",
                         "köşe başına bir, saçak köşesinden kırma hattı boyunca ilk ana makasa", kay_)
            ekle("1005", f"Çatı paneli (makas arası) · {ad}", "—", c["cati_paneli"], "Kural (İE-33, pafta)",
                 "kırma uçlarının üçgen yüzü altında iki ana makasın arasındaki gözler: "
                 + " + ".join(f"{u['uc']} {u['cati_paneli']}" for u in km["uclar"]), "İE-33: AP-01 paftasında CP1–CP6")
        elif km:                                                # İE-29: tek uçlu kırma, makas planı AP-27 paftasından (MK1–MK25, P1–P6)
            mb_, kay_ = km["boy_cm"], "İE-29: AP-27 paftasının makas ve panel yerleşim planı (MK1–MK25: 7 ana, 14 kısa, 2 çapraz, 2 köşe kısa)"
            ekle("1005", f"Makas (ana, mahyaya paralel) · {ad}", f"L {round(mb_['ana'] * 10)}", km["ana"], "Kural (İE-29, pafta)",
                 f"kalkan duvarının pano koşusu {mm(km['kosu_cm'])} ÷ {mm(makas_ara)} yukarı = {km['aralik']} aralık, − 1 = {km['ana']}; "
                 "kalkan duvarından kırma yüzünün saçağına", kay_)
            ekle("1005", f"Makas (kısa) · {ad}", f"L {round(mb_['kisa'] * 10)}", km["kisa"], "Kural (İE-29, pafta)",
                 f"iki saçak bandında (saçak duvarından ilk ana makasa {od(km['bant_cm'])} cm), kalkan duvarından {mm(makas_ara)} arayla "
                 f"kırma hattına: 2 × {km['kisa_bant']}", kay_)
            ekle("1005", f"Makas (çapraz, kırma) · {ad}", f"L {round(mb_['capraz'] * 10)}", km["capraz"], "Kural (İE-29, pafta)",
                 "kırma köşesi başına bir, köşeden ilk ana makasa (45°)", kay_)
            ekle("1005", f"Makas (köşe kısa) · {ad}", "köşede", km["kose_kisa"], "Kural (İE-29, pafta)",
                 "kırma köşesi başına bir, çapraz makastan kırma yüzünün saçağına", kay_)
            ekle("1005", f"Çatı paneli (makas arası) · {ad}", "—", c["cati_paneli"], "Kural (İE-29, pafta)",
                 f"ana makasların arasındaki bantlar: {km['ana']} − 1", "İE-29: AP-27 paftasında P1–P6 (YP1–YP6 aynı panellerin yan görünüşü)")
        elif c.get("kisa_makas") is not None:                   # İE-17 PR-1b/K7: köşe kırması (AP-03 paftası MK9–13)
            mb_ = c["makas_boy_cm"]
            ekle("1005", f"Kısa makas · {ad}", f"L {round(mb_['kisa'] * 10)}", c["kisa_makas"], "Kural (J8)",
                 f"kiriş boyunca {mm(c['boy_cm'])} ÷ {mm(makas_ara)} yukarı + 1 = {n_m}, açık yandaki uçta çapraz makas: {c['kisa_makas']} kısa",
                 "AP-03 paftası MK9–12: 4 tuttu; boy duvardan saçak ucuna")
            if c["capraz_makas"]:
                ekle("1005", f"Çapraz makas (kırma) · {ad}", f"L {round(mb_['capraz'] * 10)}", c["capraz_makas"], "Kural (çok düzlemli çatı)",
                     "kırma hattı başına bir, kiriş köşesinden duvara (eşit eğim, 45°)", "AP-03 paftası MK13: 1 tuttu")
        elif c.get("cumba"):                                    # İE-24 (Lokman, 30 Ekim 13:49): ana çatı dışındaki makaslar cumba makası
            ekle("1005", f"Cumba makası · {ad}", f"L {round((c['aciklik_cm'] + 2 * c['sacak_cm']) * 10)}", n_m, "Kural (Lokman 30.10 13:49)",
                 yer + (f", dış uçta {c['kalkan']} baş" if c["kalkan"] else "") +
                 (f", iç uçta {c['ic_uc_makas']} (İş Emri `cati.cumba_ic_makasi`: evin montaj paftası, D-154)" if c.get("ic_uc_makas") else ""),
                 "taşan verandanın makası gibi (TK-01); TK-03 paftası: sol cumba 5, sağ cumba 4",
                 pafta=("makas_cumba",))
        elif c.get("yavru_paftadan"):                           # BK-49 (D-116): çıkıntısız cumbanın makas planı evin paftasından
            kisa_m = c.get("kisa_makaslar_cm") or []
            d116 = "Lokman, kart 16 Kasım 2026 12:08:22 \"Her ev kendi paftasındaki gibi\" (D-116)"
            ekle("1005", f"Yavru makas · {ad}", f"L {round((c['aciklik_cm'] + 2 * c['sacak_cm']) * 10)}", n_m - len(kisa_m), "Kural (J8)",
                 "cumbanın kalkan makası (dış uçtaki kalkan duvarının ekseninde); boy cumbanın açıklığı + 2 × saçak; makas planı evin "
                 f"paftasından (İş Emri `yavru_makaslari_cm`): {n_m} makas", d116)
            for L_k, n_k in sorted(Counter(round(v, 2) for v in kisa_m).items(), reverse=True):
                ekle("1005", f"Yavru makas · {ad}", f"L {round(L_k * 10)}", n_k, "Pafta (D-116)",
                     f"ana çatının üstündeki yavru makas, kalkan makasından {mm(makas_ara)} içeride (paftadaki yer); boy evin paftasının "
                     "listesinden (İş Emri `yavru_makaslari_cm`)", d116)
        elif c is not ana:
            kisa_m = c.get("kisa_makaslar_cm") or []            # D-61 madde 1: ana çatının üstündeki ilk cumba makası kısa (çatı tanımından)
            ekle("1005", f"Yavru makas · {ad}", f"L {round((c['aciklik_cm'] + 2 * c['sacak_cm']) * 10)}", n_m - len(kisa_m), "Kural (J8)",
                 (f"çatı tanımının makas yerleri ({c.get('makas_yeri')}) = {n_m}" if "makas_adet" in c else
                  f"ek çatı parçasının pano koşusu {mm(c['makas_kosu_cm'])} ÷ {mm(makas_ara)} yukarı + 1")
                 + (f", − {len(kisa_m)} kısa (ana çatının üstünde, aşağıdaki satır)" if kisa_m else "")
                 + ("; UYARI: ana çatının üstündeki yavru makas iki ana makasa oturtulamadı, burada kalkan makasının boyuyla (D-47, K16)"
                    if c.get("yavru_uyarisi") else ""),
                 c["pafta_kaynagi"] if c.get("pafta_kaynagi") else "PK-03: yavru makas 3 (MK10–MK12)" + (("; çıkıntısız cumba (D-47): AP-13 M8–M9, AP-16 MKS8–MKS9, AP-06 MK09–MK10 paftası 2 "
                                                         "tuttu; paftada ikinci makas kalkan makasından 47–87 cm geride, iki ana makasın arasında "
                                                         + ("kısa (D-61: aşağıdaki satır)" if kisa_m else "kısa; burada yavru makas boyuyla (artık, K16)"))
                                                        if c.get("cikintisiz") else
                                                        "; AP-22 paftası MK10–12: 3 tuttu" if c.get("capraz") and "makas_adet" in c else ""))
            for L_k, n_k in sorted(Counter(kisa_m).items(), reverse=True):
                ekle("1005", f"Yavru makas · {ad}", f"L {round(L_k * 10)}", n_k, "Kural (Lokman 5.11 22:49, D-61)",
                     "ana çatının üstündeki ilk cumba makası: iki ana makasa oturur, uçları onların ekseninden taşar (çatı tanımı, "
                     f"`cumba_yavru_makasi`; AP-06 paftası); uçtan uca {mm(L_k)}",
                     "AP-06 paftası MK10 kısa; montaj rehberi ve kart modeli aynı makası çizer")
        else:
            if c["kalkan"]:
                ekle("1005", f"Makas (baş) · {ad}", f"açıklık {mm(c['aciklik_cm'])}", c["kalkan"], "Kural", "çatının iki ucunda" if c["kalkan"] == 2 else "çatının ucunda", "",
                     pafta=("makas_bas",))
            ekle("1005", f"Makas (orta) · {ad}", f"açıklık {mm(c['aciklik_cm'])}", n_m - c["kalkan"], "Kural (P1)",
                 yer + (f", − {c['kalkan']} baş" if c["kalkan"] else ""),
                 "baş ve orta toplamı PK-01 9, PK-02 7, PK-03 9 tuttu", pafta=("makas_orta",))
        if o["yuz"] == 2:                                       # beşik: karar C (kart modeliyle aynı sıralar)
            sira = len(asik_mesafeleri(o["egik"] * 100, asik_ara * 100, asik_esik * 100))
        else:                                                   # tek yön: P2 (karar C beşikte; tek yönde kart modeli "kural yok", K6)
            sira = int(math.floor(o["egik"] / asik_ara + 0.5)) + 1
            tek_yon_asik = True
        asik_boy = o["yuz"] * sira * o["mahya_boy"]
        asik_top += asik_boy
    aa, az_, ap_ = r("asik_aday"), 1 + _ortak(k, "asik", "zayiat"), pb("asik")
    ab_ = round(ap_ - aa["pay_m"], 4)                              # şablonun 4,1'i: parça boyu − pay
    asik_dayanak = "Kural (karar C" + ("; tek yönde P2)" if tek_yon_asik else ")")
    sira_notu = (f"beşikte yüz başına karar C: ilk sıra mahyada, {sy(asik_ara)} arayla, saçakta bir sıra, saçağa {sy(asik_esik)} m'den az kalan sıra konmaz"
                 + (f"; tek yönde eğik ÷ {sy(asik_ara)} en yakın + 1 sıra" if tek_yon_asik else ""))
    asik_kaynak = "PK-01 36 (elle), PK-02 35; sıralar PK-01 aşık planıyla (karar C, Lokman 24.10)"
    ck_ = None
    if N.get("cati_tanimi"):                                    # İE-24: girintili gövdede çatının gerçek yüzleri (aynı düzlemdeki ana çatı ve
        from .genel import cati_genel                           # cumba tek yüz); kitabın çok düzlemli çatı kuralı (`cok_duzlemli_cati`)
        ck_ = cati_genel.cati_kur(N["cati_tanimi"], k)
        sr_ = [x for sl in ck_["asik"].values() for x in sl]
        asik_top = sum(x["boy"] for x in sr_) / 100
        sira_notu = (f"çok düzlemli çatı: {len(ck_['asik'])} yüzde {len(sr_)} sıra, saçaktan {sy(_ortak(k, 'asik', 'aralik_m'))} aralıkla, sıranın "
                     "boyu yüzün o yükseklikteki genişliği; aynı düzlemdeki ana çatı ve cumba tek yüz")
        asik_dayanak, asik_kaynak = "Kural (P2)", "PK-01 36 (elle), PK-02 35"
        mahyadan_ = N["cati_tanimi"].get("asik_siralari")       # D-158: yalnız İş Emri `cati.asik_siralari: mahyadan` yazarsa (63 m² ev)
        if mahyadan_:
            if abs(mahyadan_["sacak_esigi_cm"] - asik_esik * 100) > 1e-9:
                raise ListeYazilmaz(f"aşık sıraları mahyadan: çatı tanımının saçak eşiği ({mahyadan_['sacak_esigi_cm']:g} cm) liste kuralının "
                                    f"`asik_sacak_esigi_m`'siyle ({sy(asik_esik)} m) aynı değil")
            sira_notu = (f"çok düzlemli çatı: {len(ck_['asik'])} yüzde {len(sr_)} sıra, her yüzde ilk sıra yüzün üst kenarında (mahya), "
                         f"{sy(_ortak(k, 'asik', 'aralik_m'))} arayla, saçak çizgisinde eni olan yüzde saçakta bir sıra, o yüzde saçağa {sy(asik_esik)} m'den az kalan sıra konmaz "
                         "(karar C; İş Emri `cati.asik_siralari`: evin montaj paftası, D-158); sıranın boyu yüzün o yükseklikteki "
                         "genişliği; aynı düzlemdeki ana çatı ve cumba tek yüz")
            asik_dayanak = "Kural (karar C)"
    kb_y = [c for c in kubbeler if "yuzler" in c]               # D-54 madde 2 (Lokman, 5 Kasım 2026 10:41): Motor'un kubbesine standart çatı aşığı
    if kb_y:                                                    # (paftadan okunan kubbe girişinde yüz yok: PK-08 aynen)
        kb_asik = sum(kubbe_asigi_cm(c, asik_ara * 100) for c in kb_y) / 100
        asik_top += kb_asik
        sira_notu += f"; kubbe {len(kb_y)} × üç yüz {od(kb_asik, 1)} m (D-54: yüz yüz saçaktan {sy(asik_ara)} arayla, sıra yüzün genişliği)"
    ekle("1005", "Aşık", f"L {mm_m(ap_)}", TAVAN(asik_top * az_ / ap_), asik_dayanak,
         f"aşık boyları {od(asik_top, 1)} m × {sy(az_)} ÷ {sy(ap_)} ({sira_notu})", asik_kaynak,
         pafta=("asik",), aday=TAVAN(asik_top / ab_ + aa["ek"]), aday_notu=f"Portatifev kaba hesabı: ÷ {sy(ab_)} + {aa['ek']}")

    if kubbeler:
        kubbe_takimi("1005")

    # ── 1006 Çatı ───────────────────────────────────────────────────────────
    kap, kap_std = cati_kaplamasi_yazisi(N.get("ozellikler"), kurallar)   # D-74: yazılı değilse prefabrik standardı trapez sac
    std_notu = "; çatı kaplaması İş Emri'nde yazılı değil: prefabrik standardı trapez sac (D-74)" if kap_std else ""
    sandvic = "sandvi" in kap
    trapez = "trapez" in kap
    kaplama_alici = alici_kalemi(alici, "cati_kaplamasi")        # D-264 (BK-155): çatı kaplaması alıcıya ait
    if kaplama_alici and not trapez:                             # onaylı örnek yalnız trapez sacda (Nehir Prefabrik 82 m²); ötekinde kural yok (D-183)
        raise ListeYazilmaz(f"çatı kaplaması alıcıya ait ve kaplama trapez sac değil ({kap}): hangi satırların düşeceğinin onaylı kuralı yok (D-264)")
    kiremit = "kiremit" in kap and not (sandvic or trapez)          # 7.3: metal kiremit (TS-01 kaplama paftası "Kapatır: 105 cm")
    # kapatma ve panel boyu kural kitabından (Lokman, 4 Ekim 15:18 ve 7 Ekim 07:45; prefabrikte 18 Ekim 19:22): boy eğik boy + taşma, 10 mm'ye yukarı.
    # Kitabın uzatma kuralı (`panel_boyu_uzatma`) kırma çatının çapraz parçaları içindir: dikdörtgen yüzde adet boydan bağımsız
    # D-50 (Lokman, 4 Kasım 2026 21:20, M-11): prefabrikte trapez sac standart 100 cm kapatır (`trapez_kapatma_m`; kitabın 0,8'i çelikte).
    # Tedarikçi dönem dönem 80'lik verebilir: İş Emri'nin çatı kaplaması kapatmayı yazıyorsa ("Trapez Saç (80 cm kapatır)") o (formülde yazar;
    # satır adı "Trapez sac" kalır: kör kıyas sözlüğü ve fiyat defteri o adla)
    kap_ie = trapez_kapatma_ie(kap) if trapez else None
    kap_m = _ortak(k, "sandvic_panel_kapatma_m") if sandvic else ((kap_ie or r("trapez_kapatma_m")) if trapez else
                                                                 (_ortak(k, "kiremit_kapatma_m") if kiremit else _ortak(k, "tek_kat_panel_kapatma_m")))
    tasma, yuvarla_mm = _ortak(k, "cati_kaplama_tasma_m"), _ortak(k, "panel_boyu_yuvarlama_mm")
    boy_mm = lambda e_: int(math.ceil((e_ + tasma) * 1000 / yuvarla_mm - 1e-9) * yuvarla_mm)
    n_pan = 0
    if ck_ is not None and sandvic:                              # İE-24: girintili gövdede kaplama yüz yüz (kitabın çok düzlemli çatı dizilimi;
        from .genel.girdi_genel import _dizilim                 # aynı düzlemdeki ana çatı ve cumba tek yüz, şerit şerit saçağın ucundan)
        dz_ = _dizilim(ck_, k, "sandvic_panel")
        for b, n in sorted(dz_["boy_adet"].items(), reverse=True):
            c_ = min(C, key=lambda co: abs(boy_mm(co[1]["egik"]) - b * 10))[0]
            n_pan += n
            ekle("1006", f"Sandviç panel ({sy(kap_m * 100)} cm kapatır) · {c_.get('ad', 'çatı')}", f"L {round(b * 10)}", n, "Kural (P3, çok düzlemli çatı)",
                 f"çatının {len(ck_['duzlemler'])} yüzü gerçek boyutuyla, {sy(kap_m * 100)} cm'lik şeritler saçağın ucundan; boy eğik + taşma "
                 f"{sy(tasma)} m, {yuvarla_mm} mm'ye yukarı (kitap `cok_duzlemli_cati`, `kirma_cati_dizilim`)",
                 "KT-01 (çok düzlemli çatı) toplamı tuttu; TK-03 paftası: 375 × 11, 500 × 6, 405 × 10")
    kirma_ana = any(c["tip"] == "kirma" for c, _o in C)
    pan_boy_adet = None                                         # dizilimle yazılan kaplamanın boy → adet (vida bundan)
    tek_cati, n_ana = tek_cati_yazisi(ana, ao["mahya_boy"]), 0   # D-269: ana çatının devamı olan veranda beşiğiyle tek çatı
    if ck_ is not None and kirma_ana and not sandvic:           # İE-29: tek uçlu kırmanın kaplaması da yüz yüz, kitabın kırma çatı dizilimiyle
        from .genel.girdi_genel import _dizilim                 # (kırma yüzünün üçgen şeritleri; sandviçte yukarıdaki satır)
        k_dz = {**k, "trapez_sac_kapatma_m": {**k["trapez_sac_kapatma_m"], "deger": kap_m}} if trapez else k   # D-50: prefabrikte 100 cm
        dz_ = _dizilim(ck_, k_dz, "trapez_sac" if trapez else ("osb_kiremit" if kiremit else "tek_kat_panel"))
        pan_boy_adet = dict(dz_["boy_adet"])
        ad_ = "Trapez sac" if trapez else (f"Metal kiremit ({sy(kap_m * 100)} cm kapatır)" if kiremit else "Tek kat çatı paneli")
        for b, n in sorted(dz_["boy_adet"].items(), reverse=True):
            n_pan += n
            ekle("1006", f"{ad_} · {ana.get('ad', 'çatı')}", f"L {round(b * 10)}", n, "Kural (P3, çok düzlemli çatı)",
                 f"kırma çatının {len(ck_['duzlemler'])} yüzü gerçek boyutuyla, {sy(kap_m * 100)} cm'lik şeritler saçağın ucundan; boy eğik + "
                 f"taşma {sy(tasma)} m, {yuvarla_mm} mm'ye yukarı (kitap `cok_duzlemli_cati`, `kirma_cati_dizilim`)",
                 "İE-29: tek uçlu kırma (AP-27); paftanın kaplama planında üç yüzün eğik boyu aynı (562,91)" + std_notu,
                 **({"kapatma_m": kap_m} if trapez else {}))   # D-51: fiyat defteri trapez sacı m² fiyatıyla
    for c, o in (C if not (ck_ is not None and (sandvic or kirma_ana)) else ()):
        L_pan = boy_mm(o["egik"])
        n = o["yuz"] * TAVAN(o["mahya_boy"] / kap_m - 1e-9) if c is ana else TAVAN(o["yuz"] * o["mahya_boy"] / kap_m)   # O9: ana çatı yüz başına
        n_pan += n
        if c is ana and tek_cati:
            n_ana = n
        ad = (f"Sandviç panel ({sy(kap_m * 100)} cm kapatır)" if sandvic else ("Trapez sac" if trapez else
              (f"Metal kiremit ({sy(kap_m * 100)} cm kapatır)" if kiremit else "Tek kat çatı paneli")))
        ekle("1006", f"{ad} · {c.get('ad', 'çatı')}", f"L {L_pan}", n, "Kural (P3, O9)",
             (f"{o['yuz']} yüz × ⌈{od(o['mahya_boy'], 3 if tek_cati else 2)} m ÷ {sy(kap_m)}⌉" if c is ana else f"⌈{o['yuz']} yüz × {od(o['mahya_boy'])} m ÷ {sy(kap_m)}⌉")
             + (tek_cati if c is ana else "") + f"; boy eğik {od(o['egik'], 3)} + taşma {sy(tasma)} m, {yuvarla_mm} mm'ye yukarı (kitap)",
             "PK-01 22, PK-07 18 (yüz başına) tuttu" + std_notu, pafta=("sandvic_panel",) if c is ana else None,
             aday=TAVAN(o["yuz"] * o["mahya_boy"] / kap_m) if c is ana and o["yuz"] > 1 else None,
             aday_notu="Şablon B (PK-02 17 ✓): iki yüz toplam yukarı" if c is ana and o["yuz"] > 1 else "",
             **({"kapatma_m": kap_m} if trapez else {}))   # D-51: fiyat defteri trapez sacı m² fiyatıyla, satırın kapatmasından
    pm, bm = _ortak(k, "parca_boyu_m", "mahya"), _ortak(k, "bindirme_m", "mahya")
    if trapez:
        # D-50 (Lokman, 4 Kasım 2026 20:49–21:20, M-11): trapez mahya, trapez sac kaç kapatırsa o kadar kapatır (sac 100 → mahya L 1000,
        # ÷ 1; 80'lik sacta L 800, ÷ 0,8); kitabın parça boyu ve 20 cm bindirmesi prefabrikte okunmaz (`kitapla_farkli`)
        if r("trapez_mahyasi") != "sac_kapatmasi":
            raise ValueError(f"trapez_mahyasi: bilinmeyen yöntem {r('trapez_mahyasi')!r}")
        kh_ = [x for c, _o in C if c["tip"] == "kirma" for x in c.get("kirma_m", [])]   # İE-29: tek uçlu kırmanın kırma hatları da trapez mahyası
        mahya = sum(TAVAN(o["mahya_boy"] / kap_m) for c, o in C if c["tip"] in IKI_YUZ) + sum(TAVAN(x / kap_m) for x in kh_)
        ekle("1006", "Trapez sac mahyası", f"L {mm_m(kap_m)}", mahya, "Kural (Lokman 4.11 20:49 ve 21:20, D-50)",
             ("her beşiğin mahyası" if not kh_ else f"mahya ve kırma hatları ({' + '.join(od(x) for x in kh_)} m), hat başına") + f" ÷ {sy(kap_m)}, yukarı (mahya, trapez sacın kapattığı {sy(kap_m * 100)} cm'yi kapatır; bindirme düşülmez)" + tek_cati,
             "AP-06, AP-11, AP-14, AP-15, AP-16, AP-26, PK-03, PK-08 gerçek listelerinin adedi tuttu (eski ÷ 0,6 yalnız AP-25)" + std_notu)
        if kaplama_alici:
            # D-264 (BK-155; Lokman 19 Aralık 2026 18:00:29, kart "Tablodaki gibi düşsün"): trapez sac ve trapez sac mahyası satırları kalır,
            # adet 0. Ters mahya ve metal tahta gider (Nehir Prefabrik 82 m² gerçek listesi). Mahya bandı ve trapez vida 5,5 × 60 aşağıda
            # 0 yazılır (Lokman 19 Aralık 2026 21:20:07, kart "Vida ve mahya bandı düşsün")
            for s_ in satirlar:
                if s_["grup"] == "1006" and any(s_["kalem"].startswith(b) for b in ALICI_AIT_LISTE["cati_kaplamasi"]["sifirlanan_satirlar"]):
                    s_.update(adet=0, dayanak="İş Emri", formul="alıcıya ait", aday=None, aday_notu="",
                              kaynak="D-264 (Lokman 19 Aralık 2026 18:00:29): çatı kaplaması alıcıya ait")
    else:
        mahya = TAVAN(sum(o["mahya_boy"] for c, o in C if c["tip"] in IKI_YUZ) / (pm - bm))   # O10: toplam ÷ 2,6 (PK-06 6, PK-07 4)
        ekle("1006", "Metal kiremit mahyası", f"L {mm_m(pm)}", mahya, "Kural (O10)", f"beşik mahyalarının toplamı ÷ {sy(pm - bm)}" + tek_cati, "PK-01, PK-02, PK-06, PK-07 tuttu")
    ters_m, vadi_k = 0.0, False
    for c, o in C:
        if c.get("dere_ici_m"):                                 # İE-17 PR-1b/K7: çatının kendi vadi kenarları (çapraz cumba, köşe kırması)
            ters_m += sum(c["dere_ici_m"]); vadi_k = True
        elif c is not ana and c["tip"] == "besik" and c.get("capraz", True):    # 5.1: ana çatıya paralel ek beşikte dere içi yok
            a_ = c["aciklik_cm"] / 200 + o["sac"]; h_ = a_ * o["eg"]; b_ = h_ / max(ao["eg"], 1e-6)
            ters_m += 2 * math.sqrt(a_ * a_ + b_ * b_ + h_ * h_)
    if ters_m:
        n_ters = TAVAN(ters_m / (pm - bm))
        ekle("1006", "Ters mahya (dere içi)", f"L {mm_m(pm)}", n_ters, "Kural (J5)",
             (f"çatının dere içi (vadi) kenarları {od(ters_m)} m ÷ {sy(pm - bm)}" if vadi_k else f"çapraz beşiğin iki deresi {od(ters_m)} m ÷ {sy(pm - bm)}"),
             "PK-03 4 tuttu" + ("; AP-03 gerçek listesi 1 (ters mahya), kenar kutusu 2" if vadi_k else ""))
        tk = _ortak(k, "ters_mahya_kenar_kutusu")                  # kitap: cumbalı çatıda olmazsa olmaz (Lokman, 7 Ekim 08:02); 7.3'te yoktu
        if tk["varsayilan"]:
            ekle("1006", r("metal_tahta_adi"), tk["boyut"], n_ters * tk["ters_mahya_basina"], "Kural kitabı",
                 f"ters mahya {n_ters} × {tk['ters_mahya_basina']}", "Lokman, 7 Ekim 08:02 (Excel motoru ve Eylül 2026 listesi); 7.3'te yoktu")
    pkp = _ortak(k, "panel_kapamasi")                              # kitap: sandviçte var, tek kat panelde listeden çıktı (Lokman, 4 Ekim 16:18)
    if sandvic:
        if pkp["sandvic_panel"]:
            sk = _ortak(k, "sandvic_kapama")                         # kitap: kapama dere boyunca, saçakların toplamından (Lokman, 7 Ekim 07:45 ve 08:02)
            if sk["olcu"] != "sacak_toplami":
                raise ValueError(f"sandvic_kapama.olcu {sk['olcu']!r}: prefabrik liste yalnız saçak toplamını bilir")
            skb = round(sk["parca_boyu_m"] - sk["bindirme_m"], 4)
            ekle("1006", "Sandviç panel kapaması", f"L {mm_m(sk['parca_boyu_m'])}", TAVAN(sacak_m / skb), "Kural kitabı",
                 f"saçak kenarları toplamı {od(sacak_m)} m ÷ ({sy(sk['parca_boyu_m'])} − {sy(sk['bindirme_m'])} bindirme)",
                 "Lokman, 7 Ekim 07:45 ve 08:02; 7.3'te L 2800 ÷ 2,5 (PK-07 10, PK-02 7 tuttu)")
    elif kiremit or (pkp["tek_kat_panel"] and not trapez):     # trapez çatıda kapama olmaz, satır yazılmaz (Lokman, 20 Ekim 20:45; BK-12 PR-2d)
        pbk = pb("sandvic_kapama")
        ekle("1006", "Panel kapaması", f"L {mm_m(pbk)}", None, "Kural yok", "—", "PK-05 tek kat 6 (alın ÷ 2,5), PK-06 16",
             aday=TAVAN(sacak_m / pbk), aday_notu=f"saçak ÷ {sy(pbk)} (bindirmesiz)")
    kirma_hep = [x for c, _o in C for x in c.get("kirma_m", [])]   # mahya bandı bütün kırma hatlarından; trapez kırmada hatlar trapez mahyasında
    kirma_k = [x for c, _o in C if not (trapez and c["tip"] == "kirma") for x in c.get("kirma_m", [])]  # İE-17 PR-1b/K7: köşe kırmasının kırma hattı (çok düzlemli çatıda mahya hattı
    n_kirma = TAVAN(sum(kirma_k) / (pm - bm)) if kirma_k else 0  # mahya + kırma, kitap `cok_duzlemli_cati`; gerçek listede ayrı satır)
    if kirma_k:
        ekle("1006", "Kırma mahyası (metal kiremit mahyası, çapraz eğim)", f"L {mm_m(pm)}", n_kirma, "Kural (O10, çok düzlemli çatı)",
             f"kırma hatları {' + '.join(od(x) for x in kirma_k)} m ÷ {sy(pm - bm)}", "AP-03 gerçek listesi 1 tuttu")
    mb = _ortak(k, "mahya_bandi")                                  # kitabın rulosu; yöntem farkı `kitapla_farkli`
    # İE-27 (Lokman, 3 Kasım 2026 09:52, madde 6): "mahya bandı mahya boyu kadar, ötesi yok": bant mahya hattının boyu kadar (beşik mahyaları
    # ve kırma hatları), parça adedi × parça boyu değil (trapez mahyası L 800 olunca bant üç kat çıkıyordu)
    mahya_m = sum(o["mahya_boy"] for c, o in C if c["tip"] in IKI_YUZ) + sum(kirma_hep)
    ekle("1006", "Mahya bandı", f"rulo {sy(mb['rulo_m'])} m", TAVAN(mahya_m / mb["rulo_m"]), "Kural (Lokman 3.11)",
         f"mahya boyu {od(mahya_m, 3 if tek_cati else 2)} m" + (f" (kırma hatları {od(sum(kirma_hep))} m dahil)" if kirma_hep else "") + f" ÷ {sy(mb['rulo_m'])}",
         "mahya bandı mahya boyu kadar, ötesi yok (İE-27)")
    # duvar dibi (kitap `duvar_dibi`; Lokman, 8 Ekim 00:45): alçak çatının bina duvarına dayandığı kenara özel mahya, toplam boy ÷ (parça − mahya
    # bindirmesi). Kenar paftadan (`duvar_dibi_m`) gelir; gelmezse ana çatı dışındaki tek yön parçanın yüksek kenarı (mahya boyu) sayılır (çıkarım)
    dd_k = [(c.get("ad", "çatı"), c["duvar_dibi_m"] if c.get("duvar_dibi_m") is not None else (o["mahya_boy"] if c is not ana and c["tip"] == "tek_yon" and not c.get("teras_paneli") else 0.0))
            for c, o in C]                                     # D-133 (Lokman, kart 20 Kasım 2026 20:02:05 "Yalnız damlalık"): teras panelinin
                                                               # duvar kenarında yalnız damlalık (D-57), özel mahya yok
    dd_k = [(a, b) for a, b in dd_k if b > 0]
    if dd_k:
        dd = _ortak(k, "duvar_dibi")
        if dd["malzeme"] != "ozel_mahya":
            raise ValueError(f"duvar_dibi.malzeme {dd['malzeme']!r}: prefabrik liste yalnız özel mahyayı bilir")
        ekle("1006", "Özel mahya (geniş)", f"L {mm_m(dd['parca_boyu_m'])}", TAVAN(sum(b for _a, b in dd_k) / (dd["parca_boyu_m"] - bm)), "Kural kitabı",
             "çatının duvara dayandığı kenarlar " + " + ".join(f"{a} {od(b)} m" for a, b in dd_k) + f" ÷ ({sy(dd['parca_boyu_m'])} − {sy(bm)} bindirme)",
             "Lokman, 8 Ekim 00:45; kenar paftada işaretli değilse ek tek yön çatının yüksek kenarı (çıkarım); 7.3'te yoktu")
    cati_alani = sum(c["kaplama_alani_m2"] if "kaplama_alani_m2" in c else o["yuz"] * o["egik"] * o["mahya_boy"] for c, o in C)   # İE-29: kırmada yüzlerin alanı
    if "osb" in kap:                                                # 7.3: OSB + nem bariyeri kaplaması (TS-01; E2 / E3)
        oz_, lev_o = 1 + r("osb_cati.zayiat"), lev("osb")
        ekle("1006", f"OSB {sy(_ortak(k, 'levha_kalinligi_mm', 'osb'))} mm (çatı)", levha("1220 × 2440", lev_o), TAVAN(cati_alani * oz_ / lev_o), "Kural (ilk tahmin, 7.3)",
             f"çatı alanı {od(cati_alani, 1)} m² × {sy(oz_)} ÷ {sy(lev_o)}", "E2 / E3 29", pafta=("osb",))
    if "nem" in kap:
        ny = r("nem_bariyeri_yuvarlama_m2")
        ekle("1006", "Nem bariyeri", "m²", int(math.ceil(cati_alani / ny - 1e-9) * ny), "Kural (ilk tahmin, 7.3)",
             f"çatı alanı {od(cati_alani, 1)} m², {sy(ny)} m²'ye yukarı", "E2 / E3 80", birim="m²")

    if kubbeler:
        kubbe_takimi("1006")

    # ── 1007 Elektrik ───────────────────────────────────────────────────────
    # Noktalar montaj paftasındaki elektrik planının sayımından (kesin sayı, çelik hattındaki gibi; prefabrik.json › elektrik); sayım yoksa oda
    # kuralından (`elektrik_oda`; BK-12 PR-2f). Sayım varken oda kuralının sonucu aday sütununda (PR-3'te kıyas için). Zil her evde kitabın sayısı
    # (`elektrik.zil`; açık on bir listenin hepsinde 1, PK-07'nin paftasında yok), paftadaki sayım pafta sütununda
    el = P.get("elektrik") or {}
    E, Ea, Ek = r("elektrik"), r("elektrik_aday"), _ortak(k, "elektrik")
    ks, kd = elektrik_oda(N, r("elektrik_oda"), _ortak(k, "elektrik_oda", "odalar"), r("elektrik_acik_mutfak"))
    es = (lambda a: (el.get(a) or {}).get("adet")) if el else (lambda a: ks[a])
    v = lambda a: es(a) or 0
    sayim = ("Sayım (pafta)", "göz sayımı; prefabrik.json › elektrik")
    oda_k = ("Kural (Lokman 18.10, oda başına)",
             f"oda kuralı (prefabrik.json › elektrik_oda): oda ve veranda takımı Lokman, 18 Ekim 19:52; her {sy(r('elektrik_oda.takim_m2'))} m²'ye bir "
             "takım, yukarı (kartlar 19 Ekim 16:50 ve 22 Ekim 11:10); banyo, WC, mutfak ve hol kitaptaki gibi (kart 19 Ekim 16:50)")

    def nokta_satiri(kalem, a, formul_sayim="", kural_k=oda_k):
        if el:
            ekle("1007", kalem, "adet", es(a), sayim[0], formul_sayim or "elektrik planından", sayim[1], aday=ks[a],
                 aday_notu="oda kuralı: " + (kd[a] or "yok"))
        else:
            ekle("1007", kalem, "adet", ks[a], kural_k[0], kd[a] or "oda kuralında yok", kural_k[1])
    nokta_satiri("Tijli duy", "tavan_armaturu", "tavan armatürü")
    nokta_satiri("Yuvarlak glop", "glop", "ıslak hacim glopu (H1)")
    d, g = ks["tavan_armaturu"], ks["glop"]                         # ampul = duy + glop (kitap `elektrik.ampul`)
    if el:
        ekle("1007", "Ampul", "adet", v("tavan_armaturu") + v("glop"), sayim[0], "duy + glop; dış aplik girmez (H1)", sayim[1],
             aday=d + g, aday_notu=f"oda kuralı: duy {d} + glop {g}")
    else:
        ekle("1007", "Ampul", "adet", d + g, "Kural kitabı", f"duy {d} + glop {g}; dış aplik girmez (H1)", "kitap `elektrik.ampul`")
    for kalem, a in (("Tekli anahtar (takım)", "anahtar_tekli"), ("Çiftli anahtar (takım)", "anahtar_cift"), ("Tekli priz (takım)", "priz_tekli"),
                     ("Çiftli priz (takım)", "priz_cift")):
        nokta_satiri(kalem, a)
    nokta_satiri("Uydu prizi (takım)", "uydu_prizi", kural_k=("Kural (Lokman 22.10)", "Lokman, kart 22 Ekim 11:09 \"Her eve 1\" (salona; kitabın salonunda 1)"))
    z, sk = Ek["zil"], Ek["sigorta_kutusu_kat_basina"]
    ekle("1007", "Zil", "adet", z, "Kural kitabı", f"her evde {z}", "kitap `elektrik.zil`; açık on bir listenin hepsinde 1 (BK-12 PR-2f)", pafta=("elektrik", "zil"))
    if el:
        ekle("1007", "Sigorta kutusu (12'li)", "adet", es("sigorta_kutusu"), sayim[0], "elektrik planından", sayim[1], aday=sk, aday_notu=f"kitap: kat × {sk}")
    else:
        ekle("1007", "Sigorta kutusu (12'li)", "adet", sk, "Kural kitabı", f"kat × {sk}", "kitap `elektrik.sigorta_kutusu_kat_basina`")
    anah = v("anahtar_tekli") + 2 * v("anahtar_cift")
    # buat ve NYM kural kitabından (`elektrik.buat_kasa`, `elektrik.kablo`; Excel hesaplama motoru; prefabrikte Lokman, 18 Ekim 19:22)
    # oda sayısı adla: pafta girdisinde L biçimli oda aynı adlı parçalarla gelir (PK-03 9 parça, 6 oda); Motor'da her mahalin adı tektir
    anah_t, priz_t = v("anahtar_tekli") + v("anahtar_cift"), v("priz_tekli") + v("priz_cift") + v("uydu_prizi")
    oda = len({x["ad"] for x in N["kapali"]})
    ekle("1007", "Buat kasa", "adet", anah_t + priz_t + oda, "Kural kitabı", f"anahtar {anah_t} + priz {priz_t} (uydu dahil) + oda {oda} (veranda hariç)",
         "Excel hesaplama motoru; oda sayısı Lokman, 7 Ekim 07:45", aday=anah_t + priz_t + v("tavan_armaturu") + v("glop") + z,
         aday_notu=f"7.3 (O19): listedeki bütün elektrik noktaları (anahtar {anah_t} + priz {priz_t} + duy {v('tavan_armaturu')} + glop {v('glop')} + zil {z}; "
                   "PK-07'nin gerçek listesinde 31)")
    # sigorta adedi W otomat sayısıdır (kitapta da). En uzak mesafe kitabın yöntemiyle (Motor kipi: giriş kapısından kapalı kısmın en uzak köşesi);
    # pafta kipinde okunduysa `sigorta_en_uzak`, okunmadıysa dış ölçünün köşegeni (kitabın son çaresi kapalı kısmın köşegeni; `kitapla_farkli`)
    if _ortak(k, "kablo_en_uzak_mesafe") != "sigortadan":
        raise ValueError(f"kablo_en_uzak_mesafe {_ortak(k, 'kablo_en_uzak_mesafe')!r}: prefabrik liste yalnız sigortadan en uzak mesafeyi bilir")
    eu = N.get("sigorta_en_uzak") or {"m": math.hypot(N["W"], N["D"]) / 100, "nereden": "kapının yeri girdide yok: dış ölçünün köşegeni"}
    sig, kos, nm = E["w_otomat"], eu["m"], E["kablo_nokta_basina_m"]
    p_say = v("priz_tekli") + 2 * v("priz_cift") + v("uydu_prizi")
    for kalem, n_say, nokta_adi, aday_k in (("NYM kablo 3 × 2,5", p_say, "tekli priz + çiftli priz × 2 + uydu prizi", "nym_3x25_m"),
                                            ("NYM kablo 2 × 1,5", anah, "tekli anahtar + çiftli anahtar × 2", "nym_2x15_m")):
        ekle("1007", kalem, "metre", TAVAN(sig * kos + n_say * nm), "Kural kitabı",
             f"sigorta {sig} × en uzak {od(kos)} m ({eu['nereden']}) + ({nokta_adi} = {n_say}) × {sy(nm)} m",
             "Excel hesaplama motoru; sigortadan en uzak mesafe Lokman, 7 Ekim 07:45 ve 8 Ekim 00:45",
             birim="m", aday=Ea[aday_k], aday_notu=f"Portatifev şablonu sabit {sy(Ea[aday_k])} m (PK-01 130 / 100, PK-02 135 / 120)")
    uk, bk = Ek["uydu_kablo_priz_basina_m"], Ek["besleme_kablosu_kat_basina_m"]
    ekle("1007", "Uydu kablo", "metre", uk * v("uydu_prizi"), "Şablon formülü", f"uydu prizi {v('uydu_prizi')} × {sy(uk)} m", "PK-02 tuttu", birim="m")
    ekle("1007", "Besleme kablosu", "metre", bk, "Şablon formülü", f"kat × {sy(bk)} m", "PK-02 tuttu", birim="m")
    ekle("1007", "Besleme kablo borusu", "metre", E["besleme_boru_m"], "Şablon formülü", f"kat × {sy(E['besleme_boru_m'])} m", "PK-02 tuttu", birim="m")
    ekle("1007", "İzole bant", "adet", TAVAN(bina_m2 * Ek["izole_bant_m2_basina"]), "Şablon formülü",
         f"m² × {sy(Ek['izole_bant_m2_basina'])}", "PK-02 tuttu")
    ekle("1007", "Kaçak akım rölesi (ikili)", "adet", Ek["kacak_akim_rolesi"], "Şablon formülü", f"tek kat {Ek['kacak_akim_rolesi']} ikili", "PK-02 tuttu")
    ekle("1007", "W otomat 16 A", "adet", E["w_otomat"], "Kural (Lokman 13.10, R4)", f"Portatifev şablonu sabit {E['w_otomat']} (alandan bağımsız)",
         "PK-07, E2, E3, E5 8", aday=Ea["w_otomat"], aday_notu=f"Şablon B sabit {Ea['w_otomat']} (PK-02, -03, -05, -06, E1, E4)")

    # ── 1008 Vida ───────────────────────────────────────────────────────────
    V, Vk, va = r("vida"), _ortak(k, "vida"), r("vida_aday_yuvarlama")      # Vk: kitabın vida değerleri (çalışma kitabının notları)
    ekle("1008", "16 mm betopan ve kapı kolu vidası (3,9 × 32)", "adet", V["betopan_vidasi"], "Kural (O16)", f"sabit {V['betopan_vidasi']}", "PK-07 ve Şablon B 500 tuttu; PK-01 250")
    L_vida = (sum(b * 10 / Vk["trapez_panel_boyu_bolu_mm"] * n for b, n in pan_boy_adet.items()) if pan_boy_adet is not None else   # İE-29: kırmada dizilimden
              sum(boy_mm(o["egik"]) / Vk["trapez_panel_boyu_bolu_mm"] * (n_ana if c is ana and n_ana else TAVAN(o["yuz"] * o["mahya_boy"] / kap_m))
                  for c, o in C))                              # D-269: tek sayılan çatıda vida, listeye yazılan kaplama adedinden
    ky = V["kaplama_yuvarlama"]
    ekle("1008", "Trapez vida 5,5 × 110 (sandviç panel)" if sandvic else ("Trapez vida 5,5 × 60 (trapez sac)" if trapez else
                                                                         ("Trapez vida 5,5 × 60 (metal kiremit)" if kiremit else "Trapez vida 5,5 × 76 (tek kat panel)")),
         "adet", int(math.ceil(L_vida / ky - 1e-9) * ky),
         "Şablon formülü (Portatifev)", f"panel boyu ÷ {Vk['trapez_panel_boyu_bolu_mm']} × panel adedi = {L_vida:.0f}, {ye(ky)} yukarı", "PK-01 385 → 400",
         aday=int(math.ceil(L_vida / va - 1e-9) * va), aday_notu=f"Şablon B (PK-02 500 ✓): {ye(va)} yukarı")
    if kaplama_alici and any(all(w in x for w in grup) for x in alici for grup in ALICI_AIT_LISTE["cati_kaplamasi"]["baglanti_tanima"]):
        # Kalem yalnız sacı ve mahyayı sayıyorsa ("trapez saç ve mahya"; Nehir Prefabrik 82 m² gerçek listesi) vida ve bant gider.
        # D-264 eki (Lokman 19 Aralık 2026 21:14:38: "bir ürünü koymuyorsak vidasını koyma"; 21:20:07, kart "Vida ve mahya bandı düşsün"):
        # trapez sac alıcıya aitken sacın vidası ve mahya bandı da adet 0. Ters mahya, metal tahta, 8'lik trapez uç ve dayson gider
        for s_ in satirlar:
            if s_["grup"] in ("1006", "1008") and s_["kalem"] in ALICI_AIT_LISTE["cati_kaplamasi"]["sifirlanan_baglanti"]:
                s_.update(adet=0, dayanak="İş Emri", formul="alıcıya ait", aday=None, aday_notu="",
                          kaynak="D-264 (Lokman 19 Aralık 2026 21:20:07): çatı kaplaması alıcıya ait; vidası ve mahya bandı da gitmez")
    # İE-27 (Lokman, 3 Kasım 2026 09:52, madde 9: "nasıl olmaz sen ekle onu"): 5,5 × 25 trapez vida, çalışma kitabının vida notuyla (aşık
    # başına 10, 3,75'lik omega başına 10, 2,5'lik omega ve profil başına 6), 50'ye yukarı. Adetler listenin kendi satırlarından
    t25 = r("trapez_vida_5_5x25")

    def _top(kosul):
        return sum(s_["adet"] for s_ in satirlar if isinstance(s_["adet"], (int, float)) and kosul(s_))

    def _boy(s_):
        sy_ = re.findall(r"\d+", s_["olcu"])
        return int(sy_[-1]) if sy_ else 0
    omega = lambda s_: "omega" in s_["kalem"].lower() and not s_["kalem"].startswith("PVC")
    n_asik = _top(lambda s_: s_["kalem"] == "Aşık")
    n_o375 = _top(lambda s_: omega(s_) and _boy(s_) == 3750)
    n_o250 = _top(lambda s_: (omega(s_) and _boy(s_) == 2500) or s_["kalem"] == "Köşebent")
    v25 = n_asik * t25["asik"] + n_o375 * t25["omega_3750"] + n_o250 * t25["omega_2500"]
    disi = sorted({f"{s_['kalem']} ({s_['olcu']})" for s_ in satirlar if omega(s_) and _boy(s_) not in (3750, 2500)})   # K16: sayılmayan raporlanır
    ekle("1008", "Trapez vida 5,5 × 25 (aşık ve omega)", "adet", int(math.ceil(v25 / t25["yuvarlama"] - 1e-9) * t25["yuvarlama"]), "Kural (Lokman 3.11)",
         ("UYARI: boyu 3750 ya da 2500 olmayan omega satırı sayılmadı: " + "; ".join(disi) + ". " if disi else "")
         + f"aşık {n_asik} × {t25['asik']} + 3,75'lik omega {n_o375} × {t25['omega_3750']} + 2,5'lik parça {n_o250} × {t25['omega_2500']} = {v25:.0f}, "
         f"{ye(t25['yuvarlama'])} yukarı", "çalışma kitabının vida notu; Lokman 3 Kasım 2026: satır eklenir (İE-27)")
    ka = _ortak(k, "kapsam_alici", "pencere_aliciya_aitse")       # kitap: pencere alıcıya aitse vida ve mastik yazılmaz (KT-01; Lokman, 8 Ekim 00:45)
    if pen and (not pencere_alici or ka["pencere_vidasi"]):     # 7.3 (O12): alıcıya ait pencerede de vida yazıyordu (PK-07 120)
        ekle("1008", "Prefabrik pencere vidası (4,8 × 70)", "adet", Vk["pencere_vidasi_pencere_basina"] * len(pen), "Kural (H2)",
             f"pencere × {Vk['pencere_vidasi_pencere_basina']}", "PK-02 100 tuttu; pencere alıcıya aitse yazılmaz (kitap)")
    if not (trapez or kiremit):                                 # 7.1 / 7.3: trapez ve metal kiremitte 5,5 × 60 zaten kaplama vidası satırında
        ty = V["trapez_5560_yuvarlama"]
        ekle("1008", "Trapez vida 5,5 × 60 (trapez sac / metal kiremit)", "adet", int(math.ceil(bina_m2 * Vk["trapez_5_5x60_m2_basina"] / ty - 1e-9) * ty), "Kural (O16)",
             f"m² × {sy(Vk['trapez_5_5x60_m2_basina'])}, {ye(ty)} yukarı (m² başına adet kural kitabından: Excel motoru)", "PK-07 200 tuttu",
             aday=int(math.ceil(bina_m2 * Vk["trapez_5_5x60_m2_basina"] / va - 1e-9) * va), aday_notu=f"Şablon B: {ye(va)} yukarı")
    ekle("1008", "230'luk kesme taşı", "adet", TAVAN(bina_m2 * V["kesme_tasi_m2_basina"]), "Kural (O16)",
         f"m² × {sy(V['kesme_tasi_m2_basina'])}", "PK-06 2, PK-07 2 tuttu")
    ekle("1008", "Çırpı ipi", "adet", Vk["cirpi_ipi"], "Kural (O16)", f"sabit {Vk['cirpi_ipi']}", "PK-02, PK-05, PK-06, PK-07 1")
    inox_vb = ASAGI(bina_m2 / Vk["inox_tasi_m2_bolu"])            # N3 adayı: listedeki "VİDA BİLGİ" sayfası (PK-06)
    ub = r("uc_aday_inox_boleni")
    for kalem in ("8'lik trapez uç", "PH2 uç"):
        ekle("1008", kalem, "adet", TAVAN(bina_m2 / Vk["uc_m2_bolu"]), "Şablon formülü", f"m² ÷ {sy(Vk['uc_m2_bolu'])}", "PK-01 ve PK-02'de tuttu",
             aday=inox_vb // ub, aday_notu=f"\"VİDA BİLGİ\": inox {inox_vb} ÷ {ub}, aşağı (yalnız PK-06 4 ✓; PK-01…05 4–6)")
    ekle("1008", "İnox taş", "adet", TAVAN(bina_m2 / Vk["inox_tasi_m2_bolu"]), "Şablon formülü", f"m² ÷ {sy(Vk['inox_tasi_m2_bolu'])}", "PK-01 ve PK-02'de tuttu",
         aday=inox_vb, aday_notu=f"\"VİDA BİLGİ\": bina m² ÷ {sy(Vk['inox_tasi_m2_bolu'])}, aşağı (PK-01, -05, -06 ✓; PK-02, -03 ✗)")
    # kitap: alçıpan ve Boardex levhaları × 40 (çalışma kitabının vida notu; Lokman, 7 Ekim 07:45). Veranda tavanı yeşil alçıpanda sayılır
    lev_t = n_beyaz + n_yesil
    duvar_lev = sum(s_["adet"] or 0 for s_ in satirlar if s_["kalem"].startswith("Duvar alçıpanı"))
    avl, avy = Vk["alcipan_vidasi_levha_basina"], V["alcipan_vidasi_yuvarlama"]
    levhalar = f"tavan {lev_t}" + (f" + duvar {duvar_lev}" if duvar_lev else "") + (f" + Boardex {n_bx}" if n_bx else "")
    if duvar_lev:
        ekle("1008", "Alçıpan vidası", "adet", int(math.ceil((lev_t + duvar_lev + n_bx) * avl / avy - 1e-9) * avy), "Şablon formülü (J7)",
             f"({levhalar}) levha × {avl}, {ye(avy)} yukarı", "PK-03'ün gerçek listesinde 3750; alçıpan ve Boardex levhaları (kitap)")
    else:
        ekle("1008", "Alçıpan vidası", "adet", int(math.ceil((lev_t + n_bx) * avl / avy - 1e-9) * avy), "Şablon formülü (O16)",
             f"({levhalar}) levha × {avl}, {ye(avy)} yukarı", "PK-07 1000 tuttu; PK-01'de 0; alçıpan ve Boardex levhaları (kitap)",
             aday=va, aday_notu=f"Şablon B (PK-02, PK-05): sabit {va}")
    ry = V["rysb_yuvarlama"]
    ekle("1008", "RYSB pul başlı vida", "adet", int(math.ceil(bina_m2 * Vk["rysb_m2_basina"] / ry - 1e-9) * ry), "Şablon formülü (O16)",
         f"m² × {sy(Vk['rysb_m2_basina'])}, {ye(ry)} yukarı", "PK-07 550 tuttu; PK-01'de 0",
         aday=int(math.ceil(bina_m2 * Vk["rysb_m2_basina"] / va - 1e-9) * va), aday_notu=f"Şablon B (PK-02 500 ✓): {ye(va)} yukarı")

    # ── 1009 Depo ───────────────────────────────────────────────────────────
    # kitap: tek kalem, yapı başına 1 (Lokman, 7 Ekim 07:45, C6); çatı çıkış kapağı listede yok (10 Ekim 10:18). 7.3'ün ayrı "Çatı müdahale
    # kapağı" satırı (O16; PK-07 1) kalktı (Lokman, 18 Ekim 19:22)
    acil, acil_ad = _ortak(k, "cati_mudahale_kapagi", "yapi_basina"), _ortak(k, "cati_mudahale_kapagi", "ad")
    # PVC betopan H'ı: baş makaslarda betopanların birleşim yerlerine konur, tavanla bağı yok; her evde 7 (Lokman, 20 Ekim 19:45 ve kart 19:50;
    # BK-12 PR-2c). Portatifev listelerinde Depo grubunun ilk satırı
    ekle("1009", "PVC plastik betopan H'ı", "adet", r("pvc_betopan_h"), "Kural (Lokman 20.10)", f"her evde sabit {r('pvc_betopan_h')} (baş makas betopanlarının birleşimleri)",
         "PK-07, TS-01, AP-02, AP-03, AP-05 7 (baş makas betopanı 6–8 levha)", aday=r("pvc_betopan_h_aday"),
         aday_notu=f"Şablon B (PK-02, PK-03): {r('pvc_betopan_h_aday')}")
    ekle("1009", acil_ad, "adet", 0 if any("acil" in x for x in alici) else acil, "Şablon formülü (Portatifev)",
         f"yapı başına {acil}" + (" (alıcıya ait)" if any("acil" in x for x in alici) else ""), "Şablon B'de yok; 7.3'ün ayrı çatı müdahale kapağı satırı kitapta yok")
    if r("sase_pul"):                                          # D-122 (BK-51; Lokman 16 Kasım 2026 21:35:12): şase pul listeden çıktı
        ekle("1009", "Şase pul", "adet", dubelli, "Şablon formülü (Portatifev)", f"dübelli H adedi kadar (dış H {ec[('dis', 'pano_eki')]} + dış 3'lü H {ec[('dis', 'uclu')]})",
             "PK-01 24 tuttu", aday=0, aday_notu="Şablon B: şase pul yok")
    ekle("1009", "Çelik dübel", "adet", dubelli, "Şablon formülü (O16)", "dübelli H adedi kadar", "PK-07 27, PK-02 22, PK-06 24 tuttu; PK-01'de 0")

    # ── 1010 Sıhhi tesisat ──────────────────────────────────────────────────
    tes_alici = any("tesisat" in x for x in alici)
    if tes_alici:
        ekle("1010", "Sıhhi tesisat grubu", "—", 0, "İş Emri", "alıcıya ait")
    elif any(x["tur"] in ISLAK for x in N["kapali"]):           # O17: bir banyolu evde sabit takım (PK-03, PK-05, PK-07 birebir)
        tk = _ortak(k, "tesisat")                                  # takımın adetleri kitaptan, ıslak hacim başına (kitap ve İE-27)
        n_islak = sum(1 for x in N["kapali"] if x["tur"] in ISLAK)  # İE-27 (Lokman, 3 Kasım 2026 09:52, madde 7): 2 banyo varsa 2 takım
        for kalem, olcu, anahtar in r("tesisat_takimi"):
            n = tk[anahtar]
            ekle("1010", kalem, olcu, n * n_islak, "Kural (Lokman 3.11)", f"ıslak hacim {n_islak} × takım {n}",
                 "2 banyo varsa 2 takım (İE-27); tek ıslak hacimde PK-03, PK-05, PK-07 tuttu")
        vit_alici = any("vitrifiye" in x for x in alici)
        n_banyo, vit_b = sum(1 for x in N["kapali"] if x["tur"] == "banyo"), r("vitrifiye_banyo_basina")
        diger = sorted({x["tur"] for x in N["kapali"] if x["tur"] in ISLAK and x["tur"] != "banyo"})    # WC, lavabo: tam takım değil
        kalem, kaynak = "Vitrifiye ve batarya (duş teknesi, klozet, lavabo, batarya grubu)", "PK-07'de 4 satır × 1 (bir banyo); TK-01 banyo ve E. banyo: 2 takım (Lokman, 27 Ekim 22:00)"
        if vit_alici:
            ekle("1010", kalem, "takım", 0, "İş Emri", "alıcıya ait", kaynak)
        elif diger:                                              # ayrı WC ya da lavabo hacminin takımı kitapta yok: adet uydurulmaz
            ekle("1010", kalem, "takım", None, "Kural yok", f"banyo {n_banyo}; {', '.join(diger)} hacminin takımı kuralda yok", kaynak,
                 aday=n_banyo * vit_b or r("vitrifiye_aday"), aday_notu=f"banyo başına {vit_b} takım ({', '.join(diger)} hariç; banyosuz evde PK-07'nin 1'i)")
        else:
            ekle("1010", kalem, "takım", n_banyo * vit_b, "Kural (Lokman 27.10, banyo başına; onay 28.10)", f"banyo {n_banyo} × {vit_b}", kaynak,
                 aday=r("vitrifiye_aday"), aday_notu=f"PK-07 (dört satır × 1): ev başına {r('vitrifiye_aday')} takım")
    else:
        ekle("1010", "Sıhhi tesisat grubu", "—", None, "Kural yok", "—", "ıslak hacim yok")

    # ── 1011 Dere ───────────────────────────────────────────────────────────
    # 7.1: `dere_yok` (paftası deresiz parça); O15 (7.3): makassız açık veranda saçağı dere almazdı (PK-07). Kitapta her çatı panelli saçakta dere
    # (`panel_cati_kenarlari.dere`; Lokman, 10 Ekim; prefabrikte 18 Ekim 19:22): çatı panelli parça, paftası deresiz olsa da dere alır
    kanopi = lambda c: bool(c.get("dere_yok") or (c.get("acik") and c.get("makas_yok"))) and not (panelli(c) and pck["dere"])
    dere_hat = [x for c, o in C if not kanopi(c) for x in o["hatlar"]]
    pd_, bd = _ortak(k, "parca_boyu_m", "dere"), _ortak(k, "bindirme_m", "dere")
    dere = TAVAN(sum(dere_hat) / (pd_ - bd))
    dy = r("dere_aday_yuvarlama_mm")
    par_ = ana.get("parapet")                                   # BK-152 (D-260): parapetli çatıda metal dere yok, iki parçalı özel büküm dere
    if par_:
        from .cati_prefabrik import PARAPET_DERE as DR, PARAPET_LISTE as PL
        kay_ = ("D-260: Lokman, 19 Aralık 2026 18:11:30 UTC iki parçalı kesit (100 + 50 cm, sac 100 × 200); 18:14:51 UTC \"süpersin aynen bu\"; "
                "17:49:38 UTC 5 cm bindirme (`kurallar/prefabrik/parapet.json › liste`)")
        cevre = 2 * sum(par_["dis_cm"])
        pb_, bn_ = PL["dere_parca_boyu_cm"], PL["dere_bindirme_cm"]
        n_d = TAVAN(cevre / (pb_ - bn_) - 1e-9)
        uyar = abs(par_["yukseklik"] - DR["parapet_yuzu_cm"]) > 1e-6          # kesit yalnız 82 cm parapet yüzü için onaylı
        for ad_d, acn in (("1. parça", DR["parca_1_acinim_cm"]), ("2. parça", DR["parca_2_acinim_cm"])):
            ekle("1011", f"Özel büküm dere · {ad_d} ({sy(DR['sac_mm'])} mm galvaniz)", f"açınım {mm(sum(acn))} × L {mm(pb_)}",
                 None if uyar else n_d, "Kural yok" if uyar else "Kural (D-260)",
                 (f"onaylı kesit {sy(DR['parapet_yuzu_cm'])} cm parapet yüzü içindir; bu evde {sy(par_['yukseklik'])} cm" if uyar else
                  f"açınım {' + '.join(sy(v) for v in acn)} = {sy(sum(acn))} cm; parapetin dış çevresi {od(cevre / 100)} m ÷ "
                  f"({sy(pb_)} − bindirme {sy(bn_)}) cm, yukarı"), kay_)
    dere_satiri = lambda *a_, **k_: None if par_ else ekle(*a_, **k_)   # noqa: E731
    dere_satiri("1011", "Metal dere", f"L {mm_m(pd_)}", dere, "Şablon formülü (J3)",
         f"dere hatları {' + '.join(f'{od(x)}' for x in dere_hat)} = {od(sum(dere_hat))} m ÷ {sy(pd_ - bd)}", "PK-01 6, PK-03 5 tuttu",
         aday=" + ".join(f"{n} × L {L_}" for L_, n in sorted(Counter(int(math.ceil(x * 1000 / dy - 1e-9) * dy) for x in dere_hat).items())),
         aday_notu=f"Şablon B (PK-02 2 × L 8500 ✓): hat başına tek parça, {dy} mm'ye yukarı")
    dere_satiri("1011", "Dere kelepçesi", "adet", dere * _ortak(k, "dere_kelepcesi_dere_basina"), "Kural", f"dere {dere} × {_ortak(k, 'dere_kelepcesi_dere_basina')}",
         "PK-01 48 tuttu (PK-02 50)")
    ins = _ortak(k, "inis")
    akose, ekp = r("ana_cati_kose"), r("ek_cati_parcasi_basina")
    n_cumba = sum(1 for c, o in C[1:] if not kanopi(c) and o["hatlar"])   # İE-17: saçağı dereyle kesilen ek parçanın kendi deresi yok
    orta_esik = sum(1 for x in ao["hatlar"] if x > ins["orta_inis_esigi_m"])
    orta_her = len(ao["hatlar"])                                 # R3 (13 Ekim 14:35): her saçak hattının ortasına 1
    taban = akose["besik"] if ana["tip"] in IKI_YUZ else akose["tek_yon"]       # İE-29: tek uçlu kırmanın deresi üç saçakta, iki köşe + iki uç
    esik_m = sy(ins["orta_inis_esigi_m"])
    if r("inis_orta") == "esik":                                 # Lokman: orta iniş uzunluğa bağlı (13 Ekim 15:10), eşik kitabın 9 m'si (18 Ekim 19:22)
        orta, orta_aday = orta_esik, orta_her
        formul_orta = f"{esik_m} m'yi geçen saçak hattına 1 orta ({orta})"
        aday_notu_inis = "14:35 kuralı (R3): her saçak hattının ortasına 1"
        dayanak_inis = f"Kural (uzunluğa bağlı: Lokman 13.10 15:10; eşik {esik_m} m: Lokman 18.10)"
    else:
        orta, orta_aday = orta_her, orta_esik
        formul_orta = f"saçak hattı başına 1 orta ({orta})"
        aday_notu_inis = f"uzunluğa bağlı (Lokman 18.10): yalnız {esik_m} m'yi geçen saçağa orta"
        dayanak_inis = "Kural (Lokman 13.10 14:35, R3)"
    # D-61 madde 2 (D-53 madde 8): cumbanın kısa yan saçağının deresi ana çatının saçağının deresiyle köşede birleşirse tek iniş
    birlesen = sum(c.get("kose_inisi_birlesen", 0) for c, o in C[1:] if not kanopi(c) and o["hatlar"]) * ins["kose_basina"]
    inis = taban * ins["kose_basina"] + orta + ekp * n_cumba - birlesen
    inis_formul = (f"ana çatıda {taban} köşe × {ins['kose_basina']} + {formul_orta} + ek çatı parçası başına {ekp} ({n_cumba})"
                   + (f" − cumba ile ana çatının deresi köşede birleşir ({birlesen})" if birlesen else ""))
    if par_:                                                    # D-260: Lokman'ın kartı 19 Aralık 2026 17:58:33 UTC "Dört köşeden, 4 iniş"
        inis, orta_aday = PL["inis"], 0
        inis_formul = "parapetli çatıda gizli dere dört köşeden iner (Lokman'ın kartı 19 Aralık 2026 17:58:33 UTC)"
        dayanak_inis = "Kural (D-260)"
    ib = _ortak(k, "inis_basina")
    ekle("1011", "Metal dere inişi aparatı", "adet", inis * ib["inis_aparati"],
         dayanak_inis + ("; köşede tek iniş: Lokman 5.11 12:51, kart 22:49 (D-61)" if birlesen else ""),
         inis_formul + f" = {inis} iniş × {ib['inis_aparati']}",
         "E1, E4, E5, PK-01, PK-03 6; PK-07 8", pafta=("inis",),
         aday=None if par_ else (taban * ins["kose_basina"] + orta_aday + ekp * n_cumba - birlesen) * ib["inis_aparati"],
         aday_notu="" if par_ else aday_notu_inis)
    ib_ = r("inis_borusu")
    if "metal" in oz.get("yağmur iniş borusu", ""):
        ekle("1011", "Metal iniş borusu", f"L {mm_m(pb('inis_borusu'))}", inis * ib["inis_borusu"], "Kural (H3)",
             f"özellik: metal iniş borusu → iniş {inis} × {ib['inis_borusu']} × L {mm_m(pb('inis_borusu'))}", "PK-02 tuttu")
    else:
        p0, p1 = ib_["pvc"]
        # BK-25: L 2000 + L 500 bina yüksekliği 2500 içindir; 280'lik evde L 500 iki parça (2000 + 2 × 500 ≥ 2800)
        n_p1 = max(1, TAVAN((H0 * 10 - float(p0[2:])) / float(p1[2:]) - 1e-9))
        ekle("1011", "70 mm PVC dere iniş borusu", p0, inis, "Kural (Lokman 13.10, R2)",
             (f"iniş {inis} × {p0} (PVC; {p0[2:]} + {p1[2:]} = bina yüksekliği 2500)" if n_p1 == 1 else
              f"iniş {inis} × {p0} (PVC; {p0[2:]} + {n_p1} × {p1[2:]} ≥ bina yüksekliği {mm(H0)})"), "PK-03, -05, -06, E1–E4 L 2000",
             aday=f"{inis} × {r('inis_borusu_aday')}", aday_notu=f"PK-01, E5: {r('inis_borusu_aday')}")
        ekle("1011", "70 mm PVC dere iniş borusu", p1, inis * n_p1, "Kural (PK-01)", f"iniş {inis} × {p1} (PVC)" if n_p1 == 1 else
             f"iniş {inis} × {n_p1} × {p1} (PVC; bina yüksekliği {mm(H0)}, BK-25)")
    for kalem, anahtar in (("Açık dirsek", "acik_dirsek"), ("Kapalı dirsek", "kapali_dirsek"), ("PVC iniş kelepçesi", "inis_kelepcesi")):
        ekle("1011", kalem, "adet", inis * ib[anahtar], "Kural", f"iniş {inis} × {ib[anahtar]}", "PK-01 ve PK-02'de tuttu")
    kapak = ana.get("dere_serbest_uc", taban)                   # İE-29: kırmada dere üç saçakta tek parça, kapak yalnız iki serbest uçta
    dere_satiri("1011", "Dere kapağı", "adet", kapak + ekp * n_cumba, "Kural (J4)",
         (f"ana çatıda {taban} (beşik {akose['besik']}, tek yön {akose['tek_yon']})" if "dere_serbest_uc" not in ana else
          f"ana çatının deresi saçaklarda kesintisiz, serbest uç {kapak}") + f" + ek çatı parçası başına {ekp} ({n_cumba})",
         "PK-01 4, PK-02 4, PK-03 6 tuttu")

    # ── 1012 Boya ───────────────────────────────────────────────────────────
    B, Bk = r("boya"), _ortak(k, "boya")                             # Bk: kitabın cephe boyası, mastiğin pencere başına adedi, köpük
    boya_alici = any("boya" in x for x in alici) or ("alıcı" in oz.get("dış cephe boya", "") and "alıcı" in oz.get("iç cephe boya", ""))
    if boya_alici:
        ekle("1012", "Boya grubu", "—", 0, "İş Emri", "alıcıya ait")
    else:
        dc, ic_ = Bk["dis_cephe_kova_m2_basina"], Bk["ic_cephe_kova_m2_basina"]
        ekle("1012", "Dış cephe boya (17,5 kg kova)", "kova", TAVAN(bina_m2 * dc), "Şablon formülü", f"m² × {sy(dc)}", "PK-07 2 tuttu (O18)")
        ekle("1012", "İç cephe boya (17,5 kg kova)", "kova", TAVAN(bina_m2 * ic_), "Şablon formülü", f"m² × {sy(ic_)}", "PK-07 2 tuttu (O18)")
        ekle("1012", "Kenarlar için boya", "10 kg", B["kenar"], "Kural (O18)", f"sabit {B['kenar']}", "PK-07 1")
        ekle("1012", "Tavan boya (17,5 kg kova)", "kova", B["tavan"], "Kural (O18)", f"sabit {B['tavan']}", "PK-07 1")
        ekle("1012", "Astar (17,5 kg kova)", "kova", B["astar"], "Kural (O18)", f"sabit {B['astar']}", "PK-07 1")
    # mastik ve dayson kural kitabından (Lokman, 7 Ekim 07:45; prefabrikte 18 Ekim 19:22): mastik pencere başına, boyadan bağımsız; pencere
    # alıcıya aitse yazılmaz (`kapsam_alici`). 7.3'te pencere + m² × 2/3 (PK-02'de 60) ve dayson m² × 0,03 (PK-06 3, PK-07 3)
    if not pencere_alici or ka["silikonize_mastik"]:
        mp_ = Bk["mastik_pencere_basina"]
        ekle("1012", "Silikonize mastik", "adet", len(pen) * mp_, "Kural kitabı", f"pencere {len(pen)} × {sy(mp_)} (m² payı yok, boyadan bağımsız)",
             "Lokman, 7 Ekim 07:45: boyu ne olursa olsun pencere başı 1; 7.3'te pencere + m² × 2/3 (PK-02'de 60)")
    ekle("1012", "Dayson (çatı renginde)", "adet", TAVAN(bina_m2 * Bk["dayson_m2_basina"]), "Kural kitabı", f"m² × {sy(Bk['dayson_m2_basina'])}, yukarı",
         "Excel hesaplama motoru (Lokman, 7 Ekim 07:45); 7.3'te m² × 0,03 (PK-06 3, PK-07 3 tuttu)")
    ekle("1012", "Poliüretan köpük", "adet", Bk["kopuk"], "Şablon formülü (O18)", f"standart {Bk['kopuk']}", "PK-02, PK-05, PK-06, PK-07 2 tuttu; PK-01'de 0")

    say = {"geometri": N["kaynak"], "pano_dis": sum(p["duvar"] == "dis" for p in N["panolar"]), "pano_ic": sum(p["duvar"] == "ic" for p in N["panolar"]),
           "brut_m2": bina_m2, "dis_olcu_cm": [round(N["W"], 2), round(N["D"], 2)], "dis_cevre_m": round(N["dis_cevre_m"], 2),
           "cati": [{"ad": c.get("ad"), "tip": c["tip"], "egik_m": round(o["egik"], 3), "mahya_m": round(o["mahya_boy"], 3)} for c, o in C],
           "tavan_net_m2": round(tavan_net, 2), "tavan": tavan_tipi, "makas": n_makas_top, "omega_hat_m": round(L_hat, 2), "ic_duvar_m": round(L_duvar, 2)}
    return {"is_emri_no": N.get("is_emri_no"), "kod": N.get("kod"), "uretici_surum": SURUM,
            "uretildi": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
            "kural_seti": {"prefabrik": R.get("sema"), "ortak": k.get("surum") or k.get("sema"), "kitap_seti": R["kitap_seti"]}, "girdi_ozeti": say,
            "satirlar": satirlar,
            "ozet": {"satir": len(satirlar), "adetli": sum(s["adet"] is not None for s in satirlar), "kural_yok": sum(s["dayanak"] == "Kural yok" for s in satirlar),
                     "pafta_katmanli": sum(s["pafta"] is not None for s in satirlar), "aday_li": sum(s["aday"] is not None for s in satirlar)}}


# BK-163 (D-273; Lokman, 23 Aralık 2026 06:09:40 UTC "Evet, yeni evler için yazın"): (kart kuralının türü, satırdaki adı, formül)
DIS_H_TURLERI = (("dubelli_kulakli", "dübelli & kulaklı", "makas bu H'nin üstüne gelir"),
                 ("dubelli", "dübelli", "makas gelmez ya da duvar boyunca gider"))
DIS_H_KAYNAGI = "makas planı ve mühendisin H planı lejantı (D-273); 24 gerçek listenin 19'unda kulaklı H aynı"


def _dis_h_turleri(N: dict, ec: Counter) -> tuple[dict | None, str]:
    """Dış H'lerin iki türe ayrılmış sayısı ({"pano_eki" | "uclu": {tür: adet}}) ve uyarı. Anahtarsız evde (None, ""). Ayrılan sayıların
    toplamı listenin kendi H sayısı değilse ayrım yazılmaz, uyarı yazılır (K16)."""
    h = N.get("dis_h")
    if not h:
        return None, ""
    if "hata" in h:
        return None, f"; UYARI: kulaklı ve dübelli ayrılamadı, 3B model kurulmadı ({h['hata']})"
    fark = [c for c in ("pano_eki", "uclu") if sum(h[c].values()) != ec[("dis", c)]]
    if fark:
        return None, f"; UYARI: kulaklı ve dübelli ayrılamadı, 3B modeldeki dış H {[sum(h[c].values()) for c in ('pano_eki', 'uclu')]}, listede {[ec[('dis', c)] for c in ('pano_eki', 'uclu')]}"
    return h, ""


class ListeYazilmaz(Exception):
    """İş Emri'nden liste yazılmaz; `neden` kullanıcıya yazılır (paket "Yok: neden", komut satırı çıkış 1)."""

    def __init__(self, neden: str):
        super().__init__(neden)
        self.neden = neden


def is_emrinden(ie: dict, kurallar: dict | None = None, pafta: dict | None = None, ozellikler: dict | None = None) -> dict:
    """İş Emri → liste (Motor kipi). Komut satırı ve teklif (İE-13 PR-2) listeyi buradan alır, paket üreteci (İE-18) de buradan alır; yeni
    bir yol yazılmaz (D-28). `ozellikler` İş Emri'nin özelliklerini yalnız kopyada değiştirir (ör. teklifin tavan seçenekleri: {"Tavan":
    "Ters"}); Motor özellik adını küçük harfle okuduğu için aynı adın başka yazılışı ("tavan") düşer."""
    if ozellikler:
        ie = json.loads(json.dumps(ie))
        yeni = {_kucuk(k) for k in ozellikler}
        ie["ozellikler"] = {**{k: v for k, v in (ie.get("ozellikler") or {}).items() if _kucuk(k) not in yeni}, **ozellikler}
    return liste(model_motor(ie), kurallar or kurallari_oku(), pafta)


def xlsx(L: dict, yol: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook(); ws = wb.active; ws.title = "Liste"
    ws.append([f"{L['kod']} · prefabrik yükleme listesi (TASLAK; Motor'un hesabı) · {L['is_emri_no']} · üretici {L['uretici_surum']} · {L['uretildi']}"])
    ws.append(["Grup", "Kalem", "Ölçü", "Adet", "Birim", "Dayanak", "Formül", "Kaynak / not", "Pafta", "Pafta notu", "Aday", "Aday notu"])
    for c_ in ws[2]:
        c_.font = Font(bold=True, color="FFFFFF"); c_.fill = PatternFill("solid", fgColor="2F3B4C")
    ikonlu = []                                             # İE-48: (sayfa satırı, kalem, ölçü)
    renk = {"Kural yok": "F2F2F2", "Liste kuralı": "FFF2CC", "Kural (uydurma)": "FCE4D6", "Kural (Portatifev)": "DDEBF7", TEK_KAYNAK: "FFC7CE"}
    for s in L["satirlar"]:
        ws.append([f"{s['grup']} {s['grup_adi']}", s["kalem"], s["olcu"], s["adet"], s["birim"], s["dayanak"], s["formul"], s["kaynak"], s["pafta"],
                   s["pafta_notu"], s["aday"], s["aday_notu"]])
        r = renk.get(s["dayanak"]) or ("E2EFDA" if s["dayanak"].startswith("Şablon") else "FCE4D6" if s["dayanak"].startswith("Varsayım") else None)
        if r:
            for c_ in ws[ws.max_row]:
                c_.fill = PatternFill("solid", fgColor=r)
        ikonlu.append((ws.max_row, s["kalem"], s["olcu"]))
    for i, w in enumerate([16, 46, 22, 7, 7, 18, 60, 50, 8, 50, 16, 50], 1):
        ws.column_dimensions[chr(64 + i)].width = w
    for row in ws.iter_rows(min_row=3):
        for c_ in row:
            c_.alignment = Alignment(vertical="top", wrap_text=True)
    from motor import liste_ikon                            # İE-48: kalem hücresinin solunda kesit ikonu; hücreler aynı kalır
    liste_ikon.sayfaya_ekle(ws, ikonlu, sutun=2)
    ws.freeze_panes = "C3"
    wb.save(yol)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("is_emri", type=Path, nargs="?"); ap.add_argument("cikti", type=Path)
    ap.add_argument("--yapi", type=Path, default=None, help="pafta kipi: paftadan okunmuş geometri (yapi_pafta.json)")
    ap.add_argument("--pafta", type=Path, default=None, help="pafta katmanı: o projenin paftasından okunan adetler (karşılaştırma sütunu)")
    a = ap.parse_args(argv)
    if bool(a.yapi) == bool(a.is_emri):
        ap.error("ya İş Emri ya --yapi verilir")
    pafta = json.loads(a.pafta.read_text(encoding="utf-8")) if a.pafta else None
    if a.yapi:
        L = liste(model_pafta(json.loads(a.yapi.read_text(encoding="utf-8"))), kurallari_oku(), pafta)
    else:
        try:
            L = is_emrinden(json.loads(a.is_emri.read_text(encoding="utf-8")), pafta=pafta)
        except ListeYazilmaz as e:
            print(f"prefabrik liste: {e.neden}", file=sys.stderr)
            return 1
    a.cikti.mkdir(parents=True, exist_ok=True)
    kod = (L["kod"] or "PK").replace("-", "")
    (a.cikti / f"{kod}_liste.json").write_text(json.dumps(L, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    xlsx(L, a.cikti / f"{kod}_liste.xlsx")
    print(json.dumps(L["ozet"], ensure_ascii=False), "→", a.cikti / f"{kod}_liste.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
