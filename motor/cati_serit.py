"""İE-24 · Girintili gövdenin beşik çatısı: ana çatı ve ona paralel cumbalar (TK-03; Lokman, 30 Ekim 2026 13:49).

Lokman: "çatıda 3 tür makas var; en uzun makasları ana makas kabul et, diğer makasları cumba makası kabul et; Altan bey'in projesindeki
veranda makası mantığıyla aynı". Gövdenin dış çizgisi (`G.govde_cokgeni`) mahyaya dik şeritlere bölünür: bir şeritte makaslar aynı
açıklığı geçer. Açıklığı en büyük şerit ana çatıdır (ana makas), ötekiler cumbadır (cumba makası). Cumba, TK-01'in veranda çatısı gibi
(BK-14) komşu şeridin kalkan yüzüne dayanan, ona paralel küçük beşiktir: eğim, saçak ve saçak kotu ana çatınınki; dış ucunda kalkan ve
saçak; iç ucu komşunun kalkan saçağının altına girer, komşunun duvarının dış yüzünde biter (paftanın aşık planı: sol cumbanın arka yüzü
−30 → 543,5). Şeridin açıklığı ana çatıya doğru komşusununkinin içinde kalmalı (çatısı komşunun altında kalır); kalmıyorsa ya da gövde bir
şeritte iki parçaya bölünüyorsa (U gövde) çatı çizilmez, hata söylenir (yanlış çatı çizilmez).

Düzlemler genel motorun biçiminde (`cati_genel.cati_kur`; `cephe_gorunus` görünüşleri bundan çizer): her şeridin iki yüzü. Saçak çizgisi
aynı olan bitişik yüzler aynı düzlemdir ve birleşir (TK-03: sol cumbanın ön yüzü ana çatının ön yüzünün devamı, ön saçak −30 → 815,6 tek
hat; sağ cumbanın arka yüzü ana çatının arka yüzünün devamı). Kalkanlar: şeridin dış ucunda duvar üstünden; komşusu alçak olan uçta komşunun
çatısının üstünde kalan kısım (`alt`), komşusu olmayan kısım duvar üstünden. Cumbanın iç ucunda kalkan yoktur.

Makaslar (paftanın makas planı MKS01–12; sayfa 9: makaslar dış duvarın H'larına gelir): ana çatıda iki baş makas iki kalkan duvarının
ekseninde, cumbada tek baş makas dış uçtaki duvarın ekseninde; orta makaslar şeridin saçak duvarlarının pano eklerinde, en çok 125,5 arayla
(baştan başlayarak en uzaktaki ek). Cumbanın iç ucunda makas yoktur: son açıklık komşunun baş makasına kadardır. Uçtaki açıklık
125,5 + duvarın yarı kalınlığına kadar (kalkan duvarının yanında saçak duvarının panosu iç yüzden başlar: AP-15 paftası); ekler en az
sayıdan fazla makas verse de açıklıklar sınırı aşmıyorsa makaslar eklerdedir (AP-09 cumbası; İE-17 PR-1b/K7). İki saçak duvarında da ek
olan yer (iki duvarın H'ı karşı karşıya) her zaman makas alır, aradakiler aynı kuralla (AP-12 paftası: pencere panosunun yanındaki 62,75'lik
panoların ekinde, ana çatıda 13 makas; İE-29 PR-2); ortak eklerle sınır aşılıyorsa yalnız en uzak ek kuralı. Ekler sınırı aşıyorsa eşit
aralık, en az sayıyla (ana ⌈eksenler arası ÷ 125,5⌉ + 1, cumba ⌈dış eksenden komşunun eksenine ÷ 125,5⌉) ve uyarı (K16).

Cumbanın iç ucunda makas (D-154; Lokman, 26 Kasım 2026 05:52:33 UTC: "cumbada 2 makas gördüm ana makasın tam önünde 1 tane daha makas
var"; 63 m² evin montaj paftasında MK13): `cati.cumba_ic_makasi: true` yalnız yazıldığı evde her paralel cumbanın iç ucuna, ana çatının
kalkan duvarının dış yüzüne bir cumba makası daha koyar (ekseni duvar yüzünden duvarın yarı kalınlığı kadar içeride; rolü orta, `ic_uc`
işaretli: kalkanı, baş makas omegası ve Z'si yok). Anahtar yoksa kural aynen (iç uçta makas yok, D-44). Başka değer, cumbasız çatı ve yan
yana cumbalar hata (K21).

Açık mahalin kendi çatısı (İE-17 PR-2, AP-09 paftası, 1 Kasım 2026): `cati.mahal_catilari` [{`mahal` (ızgaradaki açık mahal: veranda),
`tip` tek_yon, `egim_yuzde` (paftadan; varsayılan yok), `yuksek_yan` on | arka | sol | sag (çatının dayandığı, kapalı gövdeye bitişik yan),
`sacak_cm` (açık yanlarda, 0)}]. Ana çatı o mahali örtmez: ayak izinden mahalin kutusu çıkar (`cati_izi`), kalan gövdenin şeritleri ana
çatı ve paralel cumbalardır (AP-09: verandanın arka duvarından arkaya ana çatı, sağ öndeki bölümde cumba). Mahalin çatısı tek eğimli panel
çatıdır (paftada P1, 381,5 × 245,48): yüksek kenarı dayandığı duvarın üstünde (duvar üstü), alçak kenarı eğimle dış yana iner; alçak kenarda
mahalin boyunca kiriş (10 × 10, üstü çatının alt kenarı; paftanın montaj planındaki V02 ön profili), serbest dikme kirişin altına, gövdenin
duvar ucundaki dikme (paftanın A profili, 250) duvar üstüne kadar. Ana çatının ve cumbanın
saçağının altında kalır; kalmıyorsa çatı çizilmez, hata söylenir (yanlış çatı çizilmez).

Köşe kırması (`tip` kirma; İE-17 PR-2, AP-03 paftası s. 7 makas ve s. 9 aşık planı; Lokman, 1 Kasım 2026 10:17 karar kartında "Paftadaki
gibi köşe kırma"): mahalin çatısı ana çatının parçasıdır, eğimi, saçağı ve saçak kotu ana çatınınki (`egim_yuzde`, `sacak_cm` yazılmaz).
Yüksek yanı ana çatının kalkan yüzü (paftada salonun sağ duvarı), alçak kenarı karşı yanın saçağı (MK9–12 kısa makaslar). Öteki iki yan:
açık yanda o yöne inen ana çatı yüzü mahalin üstüne uzar ve iki yüz eşit eğimle 45° kırmada buluşur (MK13 çapraz makas; paftada kırmanın
salon duvarındaki ucu arka yüzden 155,5 içeride); kapalı yanda o yandaki çatının (paftada cumba) mahala inen yüzüyle dere. Aşık planı
bunu verir: veranda yüzü kırma ile dere arasında paralelkenar (aşık 444,25 = 865,75 − 421,5), cumbanın arka yüzü dereyle kesilir, ana
çatının arka yüzü kırmaya kadar 823. Kiriş ve dikme taşan verandanınki gibi (BK-14): açık yanlarda yatay kiriş duvar üstünün 10 altından
duvar üstüne, serbest dikme kirişin altına; makas kirişe oturur. Makaslar (`makaslar`, PR-1b/K7): kiriş boyunca eşit aralıkla en çok
125,5, ⌈yan ÷ 125,5⌉ + 1; açık yandaki uçta çapraz makas (MK13), öteki uçta ve arada kısa makas (MK9–12). Mahalin yüzü duvarda komşu
yüzün mahyasından yüksekse kırma ya da dere mahyayı aşar; kırmaya uzayan yüz başka yüze binerse; ikisinde de çatı çizilmez (geometri hakemi,
1 Kasım: makas x'li AP-09 verandasında kırma 21 cm basamaklı çatı veriyordu).

Köşe kırmasında yüzün kendi eğimi (İE-29, AP-24 paftası s. 4 makas ve s. 5 aşık planı; AP-03'ün kubbeli eşi, aynı gövde): paftada çapraz
makas (MK09) planda 45° değil, 0,61 eğik; veranda yüzü ana çatıdan yatık iner (%32,88 × 0,61 = %20). `yuz_egimi_yuzde` (yalnız kırmada;
paftadan) yüzün eğimidir; saçak, saçak kotu ve öteki her şey ana çatınınki kalır, kırma ve dere iki düzlemin kesişiminden (kırmanın
duvardaki ucu arka saçaktan 155,5 × 20 ÷ 32,88 = 94,6 içeride; paftada 94–95). Yazılmazsa eşit eğim (AP-03, 45°); `egim_yuzde`
kırmada yine yazılmaz. İki uçta cumba ve iki veranda (İE-29, AP-23 ikiz ev): dere yanında aynı saçak hattında
birden çok yüz varsa mahala en yakını alınır (öteki ucun cumbası değil).

Köşe kırmasında kısa makasların yeri paftadan (D-156; Lokman, 26 Kasım 2026 10:19:48 UTC kartı "63 m2 evde 4 veranda makası hangi
yerlerde dursun?": "A: Paftadaki yerlerde"): eşit aralık kuralı ilk kısa makası kapalı yandaki duvarın hizasına koyar; orada paralel
cumbanın makaslarının saçağa uzanan uçları kısa makasın içinden geçer (63 m² ev: 391,5'teki kısa makası 642,5 ve 758'deki cumba
makasları keser). `kisa_makas_yerleri_cm` (yalnız kırmada; evin montaj paftasından; yüksek yan boyunca makasın ekseni; gerçek çerçevede:
ön y = 0, sol x = 0, `dizilim.baslangic: arka-sol` olan evde de önden sayılır, `konum_cm` gibi arkadan değil) kısa makasları yazılan
yerlere koyar: 63 m² evde 425,5 / 512,75 / 637,75 / 762,75. Sayı kuralın sayısıdır (liste aynı kalır); yerler artan sıradadır, iki kısa
makas arası en az makas kalınlığıdır (8 cm), yerler mahalin yanı içindedir, kısa makas çapraz makasın yüksek yandaki ucunu geçmez
(geçerse onu keser), iki makas arası (uçlar ve çapraz makas dahil) en çok 125,5'tir; değilse çatı kurulmaz (yok sayılmaz, K21). Yazılan
yer yuvarlanmaz. Çapraz makas kırma hattında kalır. Anahtar yoksa eşit aralık aynen (AP-03, M-07).

Aşık sıraları mahyadan (D-158; Lokman, 26 Kasım 2026 23:34:15 UTC kartı "Cumbalı ve verandalı çatıda aşık sıraları nereden sayılsın?":
"A: Yalnız bu evde mahyadan"): bu çatının aşık sıralarını kitabın çok düzlemli kuralı saçaktan sayar (`cati_genel.asik_siralari`); karar
C ("Mahyadan 60", D-39) yalnız düz beşikte uygulanır. `cati.asik_siralari: "mahyadan"` yalnız yazıldığı evde her yüzün sıralarını yüzün
en üst kenarından saydırır (`cati_genel._asik_mahyadan`; saçak eşiği karar C'ninki, `kurallar/liste/prefabrik.json ›
asik_sacak_esigi_m`): 63 m² evde paftanın aşık yerleşim planındaki 26 sıra. Tanım `asik_siralari` {baslangic, sacak_esigi_cm} taşır;
liste, kart modeli, montaj paftası ve rehber aynı sıraları okur. Anahtar yoksa kural aynen. Başka değer ve düz beşik hata (K21).

Yan yana iki cumba (İE-29, AP-12 paftası s. 5 makas, s. 6 baş makas betopanı, s. 7 aşık planı; Lokman, 4 Kasım 2026 04:33 "Evet, sırayla
çiz"): `cati.yan_yana_cumbalar` {`cephe` (ana çatının bir ucu: mahya y boyuncaysa on | arka, x boyuncaysa sol | sag), `kalkan_mahali`
(ana çatının o uçtaki kalkanı bu mahalin o cepheye bakan dış duvarının dış yüzünde), `bolme_cm` (iki cumbayı ayıran duvarın ekseni, cephe
boyunca dış yüzden: on / arka x, sol / sag y)}. Kalkanın önündeki gövde mahyaya paralel bölme duvarında ikiye ayrılır: her yarı kendi
beşiğidir (sol cumba dış yüzden bölme duvarının öteki yüzüne, sağ cumba bölme duvarının öteki yüzünden dış yüze; ikisi de bölme duvarını
örter), eğim, saçak ve saçak kotu ana çatınınki. Dış yüzleri ana çatının yüzlerinin devamıdır (aynı düzlem, birleşir: aşık planında ana
yüzler kalkanın önüne uzar), iç yüzleri bölme ekseninde derede buluşur. Ana çatının o ucundaki kalkan iki cumbanın üstünde kalan kısımdır
(betopan yerleşiminde ana kalkanın altı iki cumbanın profili), saçağı kalkanın önüne 30 uzar; cumbaların dış ucunda kendi kalkanı ve
saçağı, iç ucu ana çatının kalkan duvarının dış yüzünde. Bir cumba ötekinden kısaysa (AP-12: sol cumba verandanın yarım duvarında,
sağdaki açık verandanın önünde biter) uzun cumbanın iç yüzü kısanın önünde kendi saçağına uzar (aşık planında 80,2'lik basamak: sağ
cumbanın iç yüzü sol cumbanın duvar yüzüne kadar). Her yarı tek şerit olmalı; olmazsa çatı çizilmez, hata söylenir.
"""
from __future__ import annotations

import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from . import geometry as G
from .cati_prefabrik import PrefabrikCatiHatasi

MOD = G.MOD
TOL = 0.01


def _eksen(ie: dict):
    """Kanonik eksenler: a mahya boyunca, b makas boyunca. (a, b) → (x, y) ve geri."""
    if (ie.get("cati") or {}).get("makas_ekseni", "x") == "y":       # makaslar y'yi geçer, mahya x boyunca (TK-03)
        return (lambda a, b: (a, b)), (lambda x, y: (x, y)), "y"
    return (lambda a, b: (b, a)), (lambda x, y: (y, x)), "x"


def seritler(cokgen, ie: dict) -> list[list[float]]:
    """Gövdenin mahyaya dik şeritleri, mahya boyunca sırayla: [a0, a1, b0, b1] (kanonik, dış yüzler). Aynı açıklıktaki komşu dilimler tek şerit."""
    P, K, _ = _eksen(ie)
    noktalar = [K(x, y) for x, y in cokgen.exterior.coords]
    a_lar = sorted({round(a, 2) for a, _b in noktalar})
    b_min, b_max = min(b for _a, b in noktalar) - 1, max(b for _a, b in noktalar) + 1
    out: list[list[float]] = []
    for a0, a1 in zip(a_lar, a_lar[1:]):
        am = (a0 + a1) / 2
        k = cokgen.intersection(LineString([P(am, b_min), P(am, b_max)]))
        parca = [g for g in getattr(k, "geoms", [k]) if g.geom_type == "LineString" and g.length > TOL]
        if len(parca) != 1:
            raise PrefabrikCatiHatasi(f"girintili gövde: mahyaya dik kesitte gövde {len(parca)} parça (U gövde); çatısı bu sürümde çizilmez")
        bs = [K(x, y)[1] for x, y in parca[0].coords]
        b0, b1 = round(min(bs), 2), round(max(bs), 2)
        if out and abs(out[-1][2] - b0) < TOL and abs(out[-1][3] - b1) < TOL:
            out[-1][1] = a1
        else:
            out.append([a0, a1, b0, b1])
    return out


def cati_izi(plan: G.Plan, ie: dict | None = None):
    """Çatının ayak izi: gövdenin dış çizgisi (`G.govde_cokgeni`); açık mahalin (veranda) dikmeleriyle birlikte dış kutusu da içinde.
    İE-17 PR-2 (AP-15 paftası, 1 Kasım 2026): verandanın sağ kenarı köşe dikmesinden yatak odası 2'nin köşesine 17,75 açık; gövde çizgisi
    orada dikmenin dış yüzünden 5 cm içeri girer ve şeritleri böler. Paftada cumba 0–386,5, dikmenin dış yüzüne kadar. Dikmesiz açık mahal
    ve dikmesi kutusunu büyütmeyen mahal izi değiştirmez (TK-03). Kendi çatısı olan açık mahal (`cati.mahal_catilari`, AP-09) izden çıkar:
    ana çatı onu örtmez."""
    g = G.govde_cokgeni(plan)
    kendi_l = mahal_catilari(plan, ie) if ie else []
    kendi = {m["mahal"]: m for m in kendi_l}
    ekler = []
    for m in plan.mahaller.values():
        if not m.acik or m.poly is None or m.poly.is_empty or m.ad in kendi:
            continue
        dk = [box(*d) for d in plan.dikmeler if box(*d).distance(m.poly) < 0.5]
        if dk:
            ekler.append(box(*unary_union([m.poly, *dk]).bounds))
    u = unary_union([g, *ekler]) if ekler else g
    if kendi and any("iz" in m for m in kendi_l):                       # BK-115 (D-209): köşe panelinin kolları kendi ayak iziyle (L mahal)
        u = u.difference(unary_union([Polygon(m["iz"]) if "iz" in m else box(*m["kutu"]) for m in kendi_l]))
    elif kendi:
        u = u.difference(unary_union([box(*m["kutu"]) for m in kendi.values()]))
    if not ekler and not kendi:
        return g
    en = max(getattr(u, "geoms", [u]), key=lambda p: p.area)
    return Polygon(en.exterior.coords).simplify(TOL)


MAKAS_KALINLIGI = 8.0      # cm · D-156: makas çerçevesi üstten 8 cm (çubuğun sırtı 80 mm, makas düzlemine dik; `araclar/uretim/makas.py` PROFIL)
MAHAL_CATI_ALANLARI = {"mahal", "tip", "egim_yuzde", "yuksek_yan", "sacak_cm", "yuz_egimi_yuzde", "kisa_makas_yerleri_cm", "duvar_alti_cm",
                       "kollar", "acik_yan_girintide"}
KOSE_KOL_ALANLARI = {"yuksek_yan"}         # BK-115 (D-209): köşe panelinin kolu
DUVAR_ALTI_SINIRI_CM = 50.0      # BK-106 (D-198): panelin üstü duvarda duvar üstünün en çok bu kadar altında (teras panelinin sınırı, D-133)
GIRINTI_SERIDI_CM = 10.0       # BK-151 (D-259): girintiye bakan açık yanın dışında bakılan şerit (dış duvarın kalınlığı; panel en çok bu kadar uzar)
PANEL_KALINLIGI_CM = 8.0      # tek eğimli panelin kalınlığı (8 cm C; D-52, UP-01)
KIRIS_CM = 10.0      # mahal çatısının kirişi 10 × 10 (dikme gibi; `veranda.KIRIS_CM`)
_YAN_YON = {"on": (0, -1), "arka": (0, 1), "sol": (-1, 0), "sag": (1, 0)}      # yanın dışarı yönü (gerçek çerçeve: ön y = 0)


def _asik_sacak_esigi_cm() -> float:
    """Karar C'nin saçak eşiği (cm): liste kuralı `asik_sacak_esigi_m` (liste üreteci ve kart modeli aynı değeri okur; D-28 madde 1)."""
    import json
    from pathlib import Path
    yol = Path(__file__).resolve().parents[1] / "kurallar" / "liste" / "prefabrik.json"
    return float(json.loads(yol.read_text(encoding="utf-8"))["kurallar"]["asik_sacak_esigi_m"]["deger"]) * 100


def mahal_catilari_var(ie: dict) -> bool:
    return bool((ie.get("cati") or {}).get("mahal_catilari"))


def ic_makas_denetle(plan: G.Plan, ie: dict) -> None:
    """D-154 · `cati.cumba_ic_makasi` yalnız `tanim`'ın kurduğu paralel cumbalı çatıda anlamlıdır. Düz beşikte (girintisiz gövde, mahal
    çatısı yok) çatı tanımı kurulmaz; anahtar orada sessizce yok sayılmaz (K21): çizim (`sunum.cati_tanimi`), liste
    (`prefabrik_liste`) ve 3D model (`ifc_uret.hazirla`) aynı hatayı verir. Beşik dışı tipte `cati_prefabrik` tanınmayan alan der.
    D-158 · `cati.asik_siralari` da yalnız `tanim`'ın kurduğu çatıda okunur; düz beşikte aynı yoldan hata."""
    c = ie.get("cati") or {}
    duz_besik = c.get("tip", "besik") == "besik" and not (plan.girintili or mahal_catilari_var(ie))
    if c.get("cumba_ic_makasi") is not None and duz_besik:
        raise PrefabrikCatiHatasi("cati.cumba_ic_makasi yalnız girintili gövdenin paralel cumbasında; bu çatıda cumba yok (yok sayılmaz)")
    if c.get("capraz_cumbalar") is not None and duz_besik:     # BK-115 (D-209): çapraz cumba girintili gövdenin beşiğinde (gövde çıkıntılı)
        raise PrefabrikCatiHatasi("cati.capraz_cumbalar yalnız girintili gövdenin beşiğinde yazılır (gövde cumbanın çıkıntısıyla girintili "
                                  "olur; yok sayılmaz)")
    if c.get("asik_siralari") is not None and duz_besik:      # D-158: düz beşikte sıralar zaten mahyadan (karar C); anahtar orada anlamsız
        raise PrefabrikCatiHatasi("cati.asik_siralari yalnız çok yüzlü çatıda (girintili gövde ya da mahal çatısı) yazılır; düz beşikte "
                                  "aşık sıraları zaten mahyadan sayılır (karar C; yok sayılmaz)")


def mahal_catilari(plan: G.Plan, ie: dict) -> list[dict]:
    """`cati.mahal_catilari` → [{"ad", "mahal", "tip" (tek_yon | kirma), "kutu" (mahalin dış kutusu, cm), "yuksek_yan", "duzlem" (genel
    motorun düzlem biçimi), "egim", "ust_kot" (yüksek kenar: duvar üstü), "alt_kot" (alçak kenar, saçak ucunda), "kolonlar" [(x0, y0, x1, y1,
    üst kot)] (mahalin dikmeleri), "kirisler" [(x0, y0, x1, y1, z0, z1)] (alçak kenarda, yatay), "egik_kirisler" [(x0, y0, x1, y1)] (eğim
    boyunca açık yanda; üstü çatının kotu, `kiris_kotu`)}]. Kirişin üstü çatının o kirişin üstündeki en alçak kotu, altı 10 aşağısı; serbest
    dikme kirişin altına, gövdenin duvar ucundaki dikme duvar üstüne.
    Köşe kırması (`tip` kirma, AP-03; modül belgesi): eğim ve saçak ana çatınınki, saçak kotu ana çatınınki (duvar üstü + topuk); yüksek yan
    ana çatının kalkan yüzünde; kirişler açık yanların hepsinde yatay, üstü duvar üstü; serbest dikme kirişin altına; "yanlar" {yan: acik |
    kapali} (kırma ya da dere, `_kirma`); düzlemin planı `tanim`'de kırma ve dereyle kesilir ve ana çatının düzlemlerine girer.
    Denetim: mahal ızgarada açık mahal ve dikdörtgen; yüksek yanı boyunca kapalı gövdeye bitişik, karşı yanı açık, öteki yanları ya açık ya
    kapalı (kısmen değil); açık yanlar dış ölçüde (kirişleri planın ve IFC'nin veranda profilleri). Kapalı gövde gövdenin çokgeninden bütün açık mahaller düşülerek (girintiye ya da öteki açık mahale bakan yan açık
    sayılır; geometri hakemi, 1 Kasım). Tanınmayan alan yok sayılmaz."""
    lst = (ie.get("cati") or {}).get("mahal_catilari") or []
    if not lst:
        return []
    if not isinstance(lst, list):
        raise PrefabrikCatiHatasi("cati.mahal_catilari bir liste olur")
    if (ie.get("cati") or {}).get("tip", "besik") != "besik":
        raise PrefabrikCatiHatasi("cati.mahal_catilari yalnız beşik ana çatıyla çizilir (kırma ve beşik + cumbada yok; yok sayılmaz)")
    from .veranda import kot
    H0 = float((ie.get("yapi") or {}).get("duvar_yuksekligi_cm", 250))
    acik = {m.ad: m for m in plan.mahaller.values() if m.acik and m.poly is not None and not m.poly.is_empty}
    dis_v = {v["ad"] for v in plan.dis_verandalar}
    kutular = []
    for g in lst:
        if not isinstance(g, dict):
            raise PrefabrikCatiHatasi("cati.mahal_catilari'nin her girişi bir sözlük olur")
        fazla = sorted(set(g) - MAHAL_CATI_ALANLARI)
        if fazla:
            raise PrefabrikCatiHatasi(f"mahal çatısında tanınmayan alan: {', '.join(fazla)} (yok sayılmaz; yanlış çatı çizilmez)")
        ad = g.get("mahal")
        if ad not in acik or ad in dis_v:
            raise PrefabrikCatiHatasi(f"mahal çatısı: '{ad}' ızgaradaki açık mahal değil (taşan veranda kendi çatısıyla `verandalar`'da)")
        kutular.append(acik[ad].poly.bounds)
    kapali = G.govde_cokgeni(plan).difference(unary_union([m.poly for m in acik.values()]))
    c = ie.get("cati") or {}
    out = []
    govde_m = G.govde_cokgeni(plan)
    if plan.dikmeler:
        govde_m = govde_m.difference(unary_union([box(*d) for d in plan.dikmeler]))
    for g, (x0, y0, x1, y1) in zip(lst, kutular):
        ad = g["mahal"]
        tip = g.get("tip")
        if "kollar" in g and tip != "kose_paneli":
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): kollar yalnız köşe panelinde (kose_paneli) yazılır")
        if tip == "kose_paneli":                                           # BK-115 (D-209): köşeyi dönen veranda paneli (L mahal)
            out += _kose_paneli(g, acik[ad].poly, kapali, plan, H0)
            continue
        if tip not in ("tek_yon", "kirma"):
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): tek_yon (tek eğimli panel çatı) ya da kirma (ana çatının köşe kırması) çizilir; "
                                      f"'{tip}' yok")
        if "duvar_alti_cm" in g and tip != "tek_yon":
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): duvar_alti_cm yalnız tek eğimli panelde (tek_yon) yazılır")
        if "yuz_egimi_yuzde" in g and tip != "kirma":
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): yuz_egimi_yuzde yalnız köşe kırmasında yazılır (tek_yon'da egim_yuzde)")
        yerler = g.get("kisa_makas_yerleri_cm")                           # D-156: kısa makasların yeri paftadan (yalnız yazılırsa)
        if "kisa_makas_yerleri_cm" in g:
            if tip != "kirma":
                raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): kisa_makas_yerleri_cm yalnız köşe kırmasında yazılır (tek_yon'da makas yok)")
            if not isinstance(yerler, list) or not yerler or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                                                                 for v in yerler):
                raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): kisa_makas_yerleri_cm sayı listesi olur (cm; yok sayılmaz): {yerler!r}")
            yerler = [float(v) for v in yerler]
        if tip == "kirma":
            yazili = sorted(a for a in ("egim_yuzde", "sacak_cm") if a in g)
            if yazili:
                raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): köşe kırmasının eğimi ve saçağı ana çatınınki; {', '.join(yazili)} yazılmaz "
                                          "(eşit eğim 45° kırma verir)")
            g = {**g, "egim_yuzde": float(c.get("egim_yuzde", 33)), "sacak_cm": float(c.get("sacak_cm", 30))}
            if "yuz_egimi_yuzde" in g:                                     # İE-29 (AP-24 paftası s. 4: MK09 planda 0,61 eğik): yüzün kendi
                g["egim_yuzde"] = g["yuz_egimi_yuzde"]                    # eğimi paftadan; saçak ve saçak kotu yine ana çatınınki
        if g.get("egim_yuzde") is None:
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): eğim paftadan yazılır (`egim_yuzde`; varsayılan yok)")
        eg = float(g["egim_yuzde"]) / 100.0
        if not 0 < eg < 1:
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): eğim %{g['egim_yuzde']} olmaz")
        s = float(g.get("sacak_cm", 0))
        if s < 0:
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): saçak {s:g} cm olmaz")
        yan = g.get("yuksek_yan")
        if yan not in _YAN_YON:
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): yuksek_yan on, arka, sol ya da sag olur: {yan}")
        if tip == "kirma" and (yan in ("sol", "sag")) != (c.get("makas_ekseni", "x") == "y"):
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): köşe kırması ana çatının kalkan yüzüne dayanır; yüksek yanı ({yan}) ana çatının "
                                      "saçak yanında (mahyaya paralel), kırma kurulmaz")

        def serit(y_, d=1.0):
            """Mahalin `y_` yanının hemen dışındaki d cm'lik şerit."""
            return {"on": box(x0, y0 - d, x1, y0), "arka": box(x0, y1, x1, y1 + d),
                    "sol": box(x0 - d, y0, x0, y1), "sag": box(x1, y0, x1 + d, y1)}[y_]

        # BK-151 (D-259) · `acik_yan_girintide: true` (yalnız yazılırsa; yazmayan İş Emri eski yoldan, M-07 aynen): mahalin kenarına binen
        # dikme (yarısı mahalde, yarısı dışında; girintili gövdede köşe dikmesi duvarın hizasında durur) kapalı gövde sayılmaz.
        gir_acik = g.get("acik_yan_girintide")
        if "acik_yan_girintide" in g and (gir_acik is not True or tip != "tek_yon"):
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): acik_yan_girintide yalnız true olur ve yalnız tek eğimli panelde (tek_yon) yazılır "
                                      f"(yok sayılmaz): {gir_acik!r}")
        binen = [] if not gir_acik else [box(*d) for d in plan.dikmeler if box(*d).intersection(acik[ad].poly).area > 1e-6 and box(*d).difference(acik[ad].poly).area > 1e-6]
        kapali_m = kapali.difference(unary_union(binen)) if binen else kapali

        def bitisik(y_):                                                   # yanı boyunca kapalı gövde var mı (1 cm şeridin dolu oranı)
            return kapali_m.intersection(serit(y_)).area / serit(y_).area
        karsi = {"on": "arka", "arka": "on", "sol": "sag", "sag": "sol"}[yan]
        if bitisik(yan) < 0.99:
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): yüksek yanı ({yan}) boyunca kapalı gövde yok; çatı dayanmaz")
        if bitisik(karsi) > 0.01:
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): alçak yanı ({karsi}) kapalı gövdeye bitişik; su duvara iner")
        for y_ in _YAN_YON:
            if 0.01 <= bitisik(y_) < 0.99:
                raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): {y_} yanı kısmen kapalı gövdeye bitişik; çatının kenarı belirsiz")
        if abs(acik[ad].poly.area - (x1 - x0) * (y1 - y0)) > 1.0:
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): mahal dikdörtgen değil; tek eğimli panel çatı dikdörtgen mahale çizilir")
        ac = {y_: bitisik(y_) < 0.01 for y_ in _YAN_YON}                   # açık yan: saçak orada
        dis = {"sol": abs(x0) < 1e-6, "sag": abs(x1 - plan.W) < 1e-6, "on": abs(y0) < 1e-6, "arka": abs(y1 - plan.H) < 1e-6}
        for y_ in (y_ for y_ in _YAN_YON if ac[y_] and not dis[y_]):      # kirişi planın veranda profilidir (`dxf_out`, IFC): dış ölçüde olur
            # BK-151 (D-259) · `acik_yan_girintide: true`: tek eğimli panelin eğim boyunca açık yanı gövdenin girintisine bakıyorsa da kurulur (72 m² 2+1 kubbeli ev:
            # arka solda taşan küçük oda gövdeyi girintili yapar; veranda evin dış ölçüsünde değil, gövdenin dış çizgisindedir). Panelin
            # kenarı, dayandığı duvarın dış yüzüne kadar uzar (onaylı 71 m² evdeki gibi: panel kenarı = duvarın ve dikmenin dış yüzü).
            if not gir_acik or y_ in (yan, karsi) or govde_m.intersection(serit(y_, GIRINTI_SERIDI_CM)).area > 1e-6:
                raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): açık {y_} yanı dış ölçüde değil; kirişinin planda profili yok (geometri hakemi, 1 Kasım)")
            d_ = GIRINTI_SERIDI_CM
            arka_ = {("sol", "arka"): box(x0 - d_, y1, x0, y1 + 1), ("sol", "on"): box(x0 - d_, y0 - 1, x0, y0),
                     ("sag", "arka"): box(x1, y1, x1 + d_, y1 + 1), ("sag", "on"): box(x1, y0 - 1, x1 + d_, y0),
                     ("on", "sol"): box(x0 - 1, y0 - d_, x0, y0), ("on", "sag"): box(x1, y0 - d_, x1 + 1, y0),
                     ("arka", "sol"): box(x0 - 1, y1, x0, y1 + d_), ("arka", "sag"): box(x1, y1, x1 + 1, y1 + d_)}[(y_, yan)]
            yuz = kapali_m.intersection(arka_)                             # dayandığı duvarın girintiye taşan ucu (aks ile dış yüz arası)
            if not yuz.is_empty and yuz.area > 1e-6:
                bx0, by0, bx1, by1 = yuz.bounds
                if y_ == "sol":
                    x0 = bx0
                elif y_ == "sag":
                    x1 = bx1
                elif y_ == "on":
                    y0 = by0
                else:
                    y1 = by1
        X0, Y0, X1, Y1 = x0 - s * ac["sol"], y0 - s * ac["on"], x1 + s * ac["sag"], y1 + s * ac["arka"]
        ux, uy = _YAN_YON[yan]                                             # yukarı yönü: yüksek yana doğru
        derin = (Y1 - Y0) if uy else (X1 - X0)
        sacak = {"on": {"y": Y1}, "arka": {"y": Y0}, "sol": {"x": X1}, "sag": {"x": X0}}[yan]     # alçak kenar
        K = KIRIS_CM
        if tip == "kirma":                                                 # ana çatının parçası: saçak kotu ana çatınınki; plan `tanim`'de kesilir
            zs = H0 + float(c.get("topuk_cm", 10))
            dz = {"ad": f"{ad} çatısı", "plan": [[X0, Y0], [X1, Y0], [X1, Y1], [X0, Y1]], "yukari": [ux, uy], "egim": eg, "sacak_kotu": zs,
                  "sacak": sacak}
            yanlar = [y_ for y_ in _YAN_YON if y_ not in (yan, karsi)]
            serit_ = {"sol": (x0, y0, x0 + K, y1), "sag": (x1 - K, y0, x1, y1), "on": (x0, y0, x1, y0 + K), "arka": (x0, y1 - K, x1, y1)}
            kiris = [(*serit_[y_], H0 - K, H0) for y_ in (karsi, *yanlar) if ac[y_]]     # açık yanlarda yatay, üstü duvar üstü (BK-14)
            kolon = [(*d, H0 if kapali.intersection(box(*d)).area > 1e-6 else H0 - K) for d in plan.dikmeler
                     if box(*d).distance(acik[ad].poly) < 0.5]
            out.append({"ad": dz["ad"], "mahal": ad, "tip": "kirma", "kutu": (x0, y0, x1, y1), "yuksek_yan": yan, "duzlem": dz, "egim": eg,
                        "sacak": s, "ust_kot": round(zs + derin * eg, 4), "alt_kot": zs, "kolonlar": kolon, "kirisler": kiris, "egik_kirisler": [],
                        "yanlar": {y_: ("acik" if ac[y_] else "kapali") for y_ in yanlar},
                        **({"kisa_makas_yerleri": yerler} if yerler is not None else {})})
            continue
        da = g.get("duvar_alti_cm", 0.0)       # BK-106 (D-198; Lokman 1 Aralık 2026 20:50:00, kart 20:51:12 "20 cm"): panelin üstü duvarda
        if "duvar_alti_cm" in g and (isinstance(da, bool) or not isinstance(da, (int, float)) or not 0 < da <= DUVAR_ALTI_SINIRI_CM):
            raise PrefabrikCatiHatasi(f"mahal çatısı ({ad}): duvar_alti_cm 0'dan büyük, en çok {DUVAR_ALTI_SINIRI_CM:g} olur "
                                      f"(panelin üstü duvar üstünün kaç cm altında; yazılmazsa duvar üstünde): {da!r}")
        ust_d = H0 - float(da)                  # duvar üstünün o kadar altında; yazmayan İş Emri duvar üstünde (AP-09, M-07 aynen)
        pk = PANEL_KALINLIGI_CM if "duvar_alti_cm" in g else 0.0   # aşağı alınan panelde kiriş ve dikme panelin altında (panel 8 cm C, D-52);
        # yazmayan İş Emri'nde kiriş çatı düzleminin hemen altında (AP-09, M-07 aynen)
        alt = ust_d - derin * eg
        dz = {"ad": f"{ad} çatısı", "plan": [[X0, Y0], [X1, Y0], [X1, Y1], [X0, Y1]], "yukari": [ux, uy], "egim": eg, "sacak_kotu": alt,
              "sacak": sacak, "ust_yapi": "cati_paneli"}
        ust = lambda r: min(kot(dz, x, y) for x in (r[0], r[2]) for y in (r[1], r[3]))   # çatının kirişin ya da dikmenin üstündeki en alçak kotu
        kiris = [(x0, y0, x1, y0 + K) if uy > 0 else (x0, y1 - K, x1, y1) if uy < 0 else (x0, y0, x0 + K, y1) if ux > 0 else (x1 - K, y0, x1, y1)]
        kiris = [(*k, round(ust(k) - pk - K, 4), round(ust(k) - pk, 4)) for k in kiris]  # alçak kenarda, mahalin boyunca; saçak varsa çatı kirişin üstünde
        egik = [r for y_, r in (("sol", (x0, y0, x0 + K, y1)), ("sag", (x1 - K, y0, x1, y1)), ("on", (x0, y0, x1, y0 + K)),
                                ("arka", (x0, y1 - K, x1, y1))) if ac[y_] and (ux != 0) == (y_ in ("on", "arka"))]   # eğim boyunca açık yan
        kolon = []                                                         # dikme: gövdenin duvar ucundaki profil (AP-09 paftası A) duvar üstüne,
        for d in plan.dikmeler:                                            # serbest dikme kirişin altına
            if box(*d).distance(acik[ad].poly) < 0.5:
                kolon.append((*d, H0 if kapali_m.intersection(box(*d)).area > 1e-6 else round(ust(d) - pk - K, 4)))
        out.append({"ad": dz["ad"], "mahal": ad, "tip": "tek_yon", "kutu": (x0, y0, x1, y1), "yuksek_yan": yan, "duzlem": dz, "egim": eg,
                    "sacak": s, "ust_kot": ust_d, "alt_kot": round(alt, 4), "kolonlar": kolon, "kirisler": kiris, "egik_kirisler": egik,
                    **({"duvar_alti": float(da), "panel_kalinligi": pk} if "duvar_alti_cm" in g else {})})
    return out


def _kose_paneli(g: dict, poly, kapali, plan: G.Plan, H0: float) -> list[dict]:
    """BK-115 (D-209; Lokman, kartlar 5 Aralık 2026 21:53:23 UTC "Evet, eskiz doğru" ve 21:55:41 UTC "Evet, bu hakemle yaz"; Yakup Toyran
    101 m² evi, 2020 montaj paftası "VERANDA PANELLERİ"): köşeyi dönen (L biçimli) açık mahalin tek eğimli panel çatısı. `cati.mahal_catilari`
    girişi {`mahal`, `tip` kose_paneli, `egim_yuzde` (ilk kolun eğimi), `kollar` [{`yuksek_yan`}, {`yuksek_yan`}], `duvar_alti_cm`
    isteğe bağlı}. Her kol tek eğimli paneldir (`tek_yon`'un aynısı: yüksek kenarı dayandığı duvarda, alçak kenarı dış yanda, kirişi alçak
    kenarda); iki kol köşede çapraz birleşir: birleşim çizgisi mahalin iç köşesinden (iki duvarın buluştuğu köşe) dış köşesine (iki alçak
    kenarın buluştuğu köşe) gider. İki kolun alçak kenarı aynı kottadır (kiriş ve kolon tek kotta); ikinci kolun eğimi bundan çıkar
    (yüksekliği aynı, derinliği farklı). Dönen: kol başına bir `tek_yon` girişi (`kose`: öteki kolun adı ve birleşim çizgisi; `iz`: kolun
    plandaki ayak izi, `cati_izi` bunu çıkarır). Saçak bu sürümde yok (kiriş dış yüzde biter). Mahal L değilse, kollar dik iki yan değilse
    ya da bir kolun yüksek yanı duvara dayanmıyorsa çatı çizilmez (K21)."""
    from shapely.geometry.polygon import orient
    from shapely.ops import split
    from .veranda import kot
    ad = g["mahal"]
    kollar = g.get("kollar")
    if not isinstance(kollar, list) or len(kollar) != 2 or not all(isinstance(k_, dict) for k_ in kollar):
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): kollar iki girişli liste olur ([{{yuksek_yan}}, {{yuksek_yan}}])")
    for k_ in kollar:
        fazla = sorted(set(k_) - KOSE_KOL_ALANLARI)
        if fazla:
            raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): kolda tanınmayan alan: {', '.join(fazla)} (yok sayılmaz)")
        if k_.get("yuksek_yan") not in _YAN_YON:
            raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): kolun yuksek_yan'ı on, arka, sol ya da sag olur: {k_.get('yuksek_yan')}")
    yanlar = [k_["yuksek_yan"] for k_ in kollar]
    if (yanlar[0] in ("on", "arka")) == (yanlar[1] in ("on", "arka")):
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): iki kolun yüksek yanı birbirine dik olur ({', '.join(yanlar)} yazılmış)")
    if float(g.get("sacak_cm", 0)) != 0:
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): saçak bu sürümde yok (sacak_cm yazılmaz)")
    if g.get("egim_yuzde") is None:
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): ilk kolun eğimi yazılır (`egim_yuzde`; varsayılan yok)")
    eg1 = float(g["egim_yuzde"]) / 100.0
    if not 0 < eg1 < 1:
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): eğim %{g['egim_yuzde']} olmaz")
    da = g.get("duvar_alti_cm", 0.0)
    if "duvar_alti_cm" in g and (isinstance(da, bool) or not isinstance(da, (int, float)) or not 0 < da <= DUVAR_ALTI_SINIRI_CM):
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): duvar_alti_cm 0'dan büyük, en çok {DUVAR_ALTI_SINIRI_CM:g} olur: {da!r}")
    ust_d = H0 - float(da)
    pk = PANEL_KALINLIGI_CM if "duvar_alti_cm" in g else 0.0
    x0, y0, x1, y1 = poly.bounds
    dikey = next(y_ for y_ in yanlar if y_ in ("sol", "sag"))         # yüksek yanı x'e dik olan kol (duvarı x = sabit)
    yatay = next(y_ for y_ in yanlar if y_ in ("on", "arka"))
    O = (x1 if dikey == "sol" else x0, y0 if yatay == "arka" else y1)  # dış köşe: iki alçak kenarın buluştuğu köşe
    pl = list(orient(poly, 1.0).exterior.coords)[:-1]
    reflex = []
    for i, (bx, by) in enumerate(pl):
        ax, ay = pl[i - 1]
        cx, cy = pl[(i + 1) % len(pl)]
        if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) < -1e-9:       # saat yönünde dönüş: iç köşe (mahalin içine girinti)
            reflex.append((bx, by))
    if not reflex:
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): mahal L değil (iç köşesi yok); tek eğimli panel yazılır")
    R = min(reflex, key=lambda q: math.hypot(q[0] - O[0], q[1] - O[1]))   # iç köşe: iki kolun duvarlarının buluştuğu köşe
    d1 = abs(R[1] - O[1]) if yanlar[0] in ("on", "arka") else abs(R[0] - O[0])   # ilk kolun derinliği (duvardan alçak kenara)
    d2 = abs(R[0] - O[0]) if yanlar[0] in ("on", "arka") else abs(R[1] - O[1])
    if d1 <= TOL or d2 <= TOL:
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): iç köşe ({R[0]:g}, {R[1]:g}) dış köşeyle ({O[0]:g}, {O[1]:g}) aynı hizada")
    alt = ust_d - d1 * eg1
    egimler = [eg1, (ust_d - alt) / d2]                               # iki kolun alçak kenarı aynı kotta
    if not 0 < egimler[1] < 1:
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): ikinci kolun eğimi %{egimler[1] * 100:.1f} olur; panel kurulmaz")
    ux, uy = O[0] - R[0], O[1] - R[1]
    n_ = math.hypot(ux, uy)
    ux, uy = ux / n_, uy / n_
    hat = LineString([(R[0] - ux, R[1] - uy), (O[0] + ux, O[1] + uy)])
    parcalar = [p_ for p_ in getattr(split(poly, hat), "geoms", []) if p_.area > 1.0]
    if len(parcalar) != 2:
        raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): iç köşeden dış köşeye çizgi mahali {len(parcalar)} parçaya böldü (2 beklenir)")

    def kolun(p_, yan):                                               # parça bu kolun mu: kolun duvarı parçanın yüksek yanında
        bx0, by0, bx1, by1 = p_.bounds
        return {"sol": abs(bx0 - R[0]) < TOL, "sag": abs(bx1 - R[0]) < TOL, "arka": abs(by1 - R[1]) < TOL, "on": abs(by0 - R[1]) < TOL}[yan]
    K = KIRIS_CM
    adlar = [f"{ad} çatısı {i + 1}" for i in range(2)]
    out = []
    kol_parca: dict[int, object] = {}
    for i, yan in enumerate(yanlar):
        p_ = next((p_ for p_ in parcalar if kolun(p_, yan) and all(p_ is not q for q in kol_parca.values())), None)
        if p_ is None:
            raise PrefabrikCatiHatasi(f"köşe paneli ({ad}): {i + 1}. kolun ({yan}) yüksek yanı iç köşenin duvarında değil")
        kol_parca[i] = p_
    for i, yan in enumerate(yanlar):
        p_ = kol_parca[i]
        ux_, uy_ = _YAN_YON[yan]
        sacak = {"x": O[0]} if yan in ("sol", "sag") else {"y": O[1]}
        coords = [[round(x, 4), round(y, 4)] for x, y in orient(p_, 1.0).exterior.coords[:-1]]
        dz = {"ad": adlar[i], "plan": coords, "yukari": [ux_, uy_], "egim": egimler[i], "sacak_kotu": alt, "sacak": sacak,
              "ust_yapi": "cati_paneli"}
        bx0, by0, bx1, by1 = p_.bounds
        kot_ust = round(alt - pk, 4)
        if yan in ("on", "arka"):                                     # alçak kenarın kirişi kolun boyunca; köşedeki kolon ilk kolda
            ky = (O[1], O[1] + K) if O[1] == y0 else (O[1] - K, O[1])
            kiris = [(bx0, ky[0], bx1, ky[1], kot_ust - K, kot_ust)]
        else:
            kx = (O[0] - K, O[0]) if O[0] == x1 else (O[0], O[0] + K)
            kiris = [(kx[0], by0, kx[1], by1, kot_ust - K, kot_ust)]
        if i == 1:                                                    # köşede iki kiriş üst üste binmez: ikinci kol köşeden kiriş eni geride başlar
            k0 = kiris[0]
            if yan in ("sol", "sag"):
                kiris = [(k0[0], k0[1] + K, k0[2], k0[3], k0[4], k0[5]) if O[1] == by0 else (k0[0], k0[1], k0[2], k0[3] - K, k0[4], k0[5])]
            else:
                kiris = [(k0[0] + K, k0[1], k0[2], k0[3], k0[4], k0[5]) if O[0] == bx0 else (k0[0], k0[1], k0[2] - K, k0[3], k0[4], k0[5])]
        egik = []                                                     # eğim boyunca açık yan (mahalin dış çizgisinde, kapalı gövdeye bitişik değil)
        for (ax, ay), (cx, cy) in zip(coords, coords[1:] + coords[:1]):
            boyunca = abs(ax - cx) < TOL if yan in ("on", "arka") else abs(ay - cy) < TOL
            if not boyunca or math.hypot(cx - ax, cy - ay) < TOL:
                continue
            kenar = LineString([(ax, ay), (cx, cy)])
            if hat.distance(Point(ax, ay)) < TOL and hat.distance(Point(cx, cy)) < TOL:
                continue                                              # birleşim çizgisi
            serit_ = kenar.buffer(1.0, cap_style=2).difference(poly)
            if kapali.intersection(serit_).area > 0.01 * serit_.area or not poly.exterior.buffer(TOL).contains(kenar):
                continue
            if yan in ("on", "arka"):
                xe = ax
                egik.append((xe, min(ay, cy), xe + K, max(ay, cy)) if abs(xe - bx0) < TOL else (xe - K, min(ay, cy), xe, max(ay, cy)))
            else:
                ye = ay
                egik.append((min(ax, cx), ye, max(ax, cx), ye + K) if abs(ye - by0) < TOL else (min(ax, cx), ye - K, max(ax, cx), ye))
        ust = lambda r: min(kot(dz, x, y) for x in (r[0], r[2]) for y in (r[1], r[3]))   # noqa: E731
        kolon = []
        for d in plan.dikmeler:
            if box(*d).distance(poly) >= 0.5:
                continue
            orta = Point((d[0] + d[2]) / 2, (d[1] + d[3]) / 2)
            sahip = next((j for j, y_ in enumerate(yanlar) if j in kol_parca and kol_parca[j].buffer(0.5).contains(orta)), None)
            if sahip is None:                                             # mahalin dışındaki dikme: en yakın kola
                sahip = min(kol_parca, key=lambda j: kol_parca[j].distance(orta))
            if sahip != i:
                continue
            kolon.append((*d, H0 if kapali.intersection(box(*d)).area > 1e-6 else round(ust(d) - pk - K, 4)))
        out.append({"ad": adlar[i], "mahal": ad, "tip": "tek_yon", "kutu": (bx0, by0, bx1, by1), "yuksek_yan": yan, "duzlem": dz,
                    "egim": egimler[i], "sacak": 0.0, "ust_kot": ust_d, "alt_kot": round(alt, 4), "kolonlar": kolon, "kirisler": kiris,
                    "egik_kirisler": egik, "iz": coords,
                    "kose": {"oteki": adlar[1 - i], "hat": [[round(R[0], 4), round(R[1], 4)], [round(O[0], 4), round(O[1], 4)]]},
                    **({"duvar_alti": float(da), "panel_kalinligi": pk} if "duvar_alti_cm" in g else {})})
    return out


def kiris_kotu(m: dict, x: float, y: float) -> tuple[float, float]:
    """Mahal çatısının eğik kirişinin (x, y)'deki altı ve üstü: üstü çatının kotu, altı 10 aşağısı."""
    from .veranda import kot
    z = kot(m["duzlem"], x, y) - m.get("panel_kalinligi", 0.0)
    return z - KIRIS_CM, z


def _yari(A: dict, B: dict):
    """{kot_A ≥ kot_B}: iki düzlemin (genel motorun biçimi) kotlarının eşit olduğu doğrunun bir yanı, büyük bir kutunun içinde çokgen."""
    def katsayi(d):
        yx, yy = d["yukari"]
        n = math.hypot(yx, yy)
        sc = d["sacak"]
        rx, ry = (sc["x"], 0.0) if "x" in sc else (0.0, sc["y"])
        e = d["egim"]
        return e * yx / n, e * yy / n, d["sacak_kotu"] - e * (rx * yx + ry * yy) / n
    (a1, b1, c1), (a2, b2, c2) = katsayi(A), katsayi(B)
    f = lambda q: (a1 - a2) * q[0] + (b1 - b2) * q[1] + (c1 - c2)
    B_ = 1e5
    kose = [(-B_, -B_), (B_, -B_), (B_, B_), (-B_, B_)]
    out = []
    for q, r in zip(kose, kose[1:] + kose[:1]):                         # Sutherland–Hodgman: kutu f ≥ 0 yanına kırpılır
        fq, fr = f(q), f(r)
        if fq >= 0:
            out.append(q)
        if (fq >= 0) != (fr >= 0):
            t = fq / (fq - fr)
            out.append((q[0] + t * (r[0] - q[0]), q[1] + t * (r[1] - q[1])))
    return Polygon(out) if len(out) >= 3 else Polygon()


def _tek(g, ne: str):
    """Tek parça çokgen (kırpma ve birleştirme sonrası); değilse çatı çizilmez."""
    parca = [h for h in getattr(g, "geoms", [g]) if h.geom_type == "Polygon" and h.area > 1.0]
    if len(parca) != 1:
        raise PrefabrikCatiHatasi(f"köşe kırması: {ne} {len(parca)} parça oldu; çatı çizilmez (yanlış çatı çizilmez)")
    return Polygon(parca[0].exterior.coords).simplify(TOL)


def _kirma(m: dict, duzlemler: list[dict], kalkanlar: list[dict], ana_iz) -> list[dict]:
    """Köşe kırması (`tip` kirma; modül belgesi): mahalin yüzünü kırma ve dereyle keser, açık yandaki ana çatı yüzünü kırmaya kadar uzatır,
    kapalı yandaki çatının mahala inen yüzünü dereyle keser; yüksek yandaki kalkan mahalin yüzüne değdiği aralıkta onun üstünde kalır.
    `duzlemler` ve `kalkanlar` yerinde değişir; mahalin yüzü `duzlemler`'in başına girer (çizimde altta). Döner: kırma ve dere hatlarının
    planda görünen kısmı (ana çatının saçağının altında kalan kısım atılır) [{"tur": kirma | dere, "p", "q"}]."""
    from .veranda import kot
    x0, y0, x1, y1 = m["kutu"]
    s, yan, P = m["sacak"], m["yuksek_yan"], dict(m["duzlem"])
    egim_x = yan in ("sol", "sag")                                      # eğim x boyunca; yanlar on ve arka
    yuksek = {"sol": x0, "sag": x1, "on": y0, "arka": y1}[yan]
    alcak = {"sol": x1 + s, "sag": x0 - s, "on": y1 + s, "arka": y0 - s}[yan]
    a_lo, a_hi = sorted((yuksek, alcak))
    B_ = 1e5
    serit = box(a_lo, -B_, a_hi, B_) if egim_x else box(-B_, a_lo, B_, a_hi)     # mahalin eğim aralığı
    lat = {"on": y0, "arka": y1, "sol": x0, "sag": x1}
    yon = {"on": -1.0, "arka": 1.0, "sol": -1.0, "sag": 1.0}
    adli = {d["ad"]: d for d in duzlemler}
    p_ust = kot(P, yuksek, y0) if egim_x else kot(P, x0, yuksek)        # mahalin yüzünün duvardaki (yüksek yan) kotu
    sinir, kesik, eski = serit, {}, {}
    lo_hi = []
    ana_eg = P["egim"]                                                  # kırma yanındaki ana çatı yüzünün eğimi (çapraz makasın doğrultusu)
    for L, durum in m["yanlar"].items():
        out_yon = tuple(float(v) for v in _YAN_YON[L])
        eks = "y" if L in ("on", "arka") else "x"
        if durum == "acik":                                             # kırma: o yöne inen ana çatı yüzü, saçağı mahalin saçağında
            hedef, iç = lat[L] + yon[L] * s, tuple(-v for v in out_yon)
        else:                                                           # dere: kapalı yandaki çatının mahala inen yüzü, saçağı mahalin içinde
            hedef, iç = lat[L] - yon[L] * s, out_yon
        aday = [d for d in duzlemler if abs(d["sacak"].get(eks, 1e9) - hedef) < 0.5 and tuple(float(v) for v in d["yukari"]) == iç]
        # İE-29 (AP-23: iki uçta cumba, iki veranda): aynı saçak hattında birden çok yüz varsa mahala en yakını (öteki ucun cumbası değil)
        D = min(aday, key=lambda d: Polygon(d["plan"]).distance(box(x0, y0, x1, y1))) if aday else None
        if D is None:
            raise PrefabrikCatiHatasi(f"köşe kırması ({m['mahal']}): {L} yanında " + (
                "o yöne inen ve saçağı mahalin saçağında biten ana çatı yüzü yok; kırma kurulmaz" if durum == "acik" else
                "mahala inen çatı yüzü yok (saçağı mahalin içinde değil); dere kurulamaz"))
        eski[D["ad"]] = Polygon(D["plan"])
        d_ust = max(kot(D, px, py) for px, py in D["plan"])            # D'nin mahyası; mahalin yüzü duvarda bunu aşarsa hat mahyayı geçer
        if p_ust > d_ust + 0.5:
            raise PrefabrikCatiHatasi(f"köşe kırması ({m['mahal']}): mahalin yüzü duvarda {p_ust:.2f} kotunda, {D['ad']} yüzünün mahyası "
                                      f"{d_ust:.2f}; {'kırma' if durum == 'acik' else 'dere'} mahyayı aşar, çatı çizilmez (geometri hakemi, 1 Kasım)")
        if durum == "acik":
            ana_eg = D["egim"]
            sinir = sinir.intersection(_yari(D, P))                     # mahalin yüzü ana çatı yüzünün altında kalan yanda
            lo_hi.append(hedef)
            yaka = (box(-B_, -B_, B_, hedef) if yon[L] > 0 else box(-B_, hedef, B_, B_)) if eks == "y" else \
                   (box(-B_, -B_, hedef, B_) if yon[L] > 0 else box(hedef, -B_, B_, B_))     # ana çatı yüzünün saçağının içi
            kesik[D["ad"]] = ("ekle", serit.intersection(_yari(P, D)).intersection(yaka))
        else:
            sinir = sinir.intersection(_yari(P, D))                     # mahalin yüzü cumba yüzünün üstünde kalan yanda
            b = eski[D["ad"]].bounds
            lo_hi.append(b[1] if L == "on" else b[3] if L == "arka" else b[0] if L == "sol" else b[2])
            kesik[D["ad"]] = ("cikar", serit.intersection(_yari(P, D)))
    l0, l1 = min(lo_hi), max(lo_hi)
    kx = {y_: s if m["yanlar"].get(y_) == "acik" else 0.0 for y_ in _YAN_YON}
    alan = serit.intersection(box(-B_, y0 - kx["on"], B_, y1 + kx["arka"]) if egim_x else box(x0 - kx["sol"], -B_, x1 + kx["sag"], B_))
    sinir = sinir.intersection(box(-B_, l0, B_, l1) if egim_x else box(l0, -B_, l1, B_))
    pp = _tek(sinir, f"{P['ad']} yüzü")
    yeni = {}
    for ad, (is_, g) in kesik.items():
        yeni[ad] = _tek(unary_union([eski[ad], g]) if is_ == "ekle" else eski[ad].difference(g), f"{ad} yüzü")
        if is_ == "cikar" and pp.difference(unary_union([alan, eski[ad]])).area > 1.0:
            raise PrefabrikCatiHatasi(f"köşe kırması ({m['mahal']}): mahalin yüzü dere yanında {ad} yüzünün dışına taşıyor; çatı çizilmez")
    for ad, g in yeni.items():
        adli[ad]["plan"] = [[round(x, 4), round(y, 4)] for x, y in g.exterior.coords[:-1]]
    for ad in (ad for ad, (is_, _g) in kesik.items() if is_ == "ekle"):   # uzatılan kısım başka yüzün son planına girmez (dere kesildikten
        ek = yeni[ad].difference(eski[ad])                                # sonra; yanların sırası sonucu değiştirmez, geometri hakemi 2. tur)
        for o in (o for o in duzlemler if o["ad"] != ad):
            if ek.intersection(Polygon(o["plan"])).area > 1.0:
                raise PrefabrikCatiHatasi(f"köşe kırması ({m['mahal']}): {ad} yüzü kırmaya uzarken {o['ad']} yüzüne biniyor; çatı çizilmez")
    P["plan"] = [[round(x, 4), round(y, 4)] for x, y in pp.exterior.coords[:-1]]
    duzlemler.insert(0, P)
    # kalkan: yüksek yandaki kalkan, mahalin yüzünün değdiği aralıkta (dereden kırma yanındaki mahal kenarına) yüzün üstünde
    hat = LineString([(yuksek, -B_), (yuksek, B_)] if egim_x else [(-B_, yuksek), (B_, yuksek)])
    temas = pp.intersection(hat.buffer(0.01))
    if temas.is_empty:                  # iki açık yanda kırmalar duvardan önce kesişir (mahya denetiminin 0,5 payı içinde): kalkan belirsiz
        raise PrefabrikCatiHatasi(f"köşe kırması ({m['mahal']}): mahalin yüzü yüksek yandaki duvara değmiyor (kırmalar duvardan önce "
                                  "kesişiyor); çatı çizilmez")
    t0, t1 = (temas.bounds[1], temas.bounds[3]) if egim_x else (temas.bounds[0], temas.bounds[2])
    for L, durum in m["yanlar"].items():                               # kırma yanında ana çatı yüzü mahalin üstünden geçer: kalkan yok
        if durum == "acik":
            t0, t1 = (min(t0, lat[L]), t1) if yon[L] < 0 else (t0, max(t1, lat[L]))
    k_eks = "x" if egim_x else "y"
    yeni_k = []
    for k in kalkanlar:
        r0, r1 = k["aralik"]
        if k["eksen"] != k_eks or abs(k["konum"] - yuksek) > 0.5 or r1 <= t0 + TOL or r0 >= t1 - TOL:
            yeni_k.append(k)
            continue
        kok = k["ad"].split(" (")[0]
        for q0, q1, ust_ in ((r0, max(r0, t0), False), (max(r0, t0), min(r1, t1), True), (min(r1, t1), r1, False)):
            if q1 - q0 <= TOL:
                continue
            onceki = yeni_k[-1] if yeni_k else None
            if ust_ and onceki and onceki.get("alt") == [P["ad"]] and onceki["eksen"] == k["eksen"] and onceki["konum"] == k["konum"] \
                    and onceki["ust"] == k["ust"] and abs(onceki["aralik"][1] - q0) < TOL:
                onceki["aralik"] = [onceki["aralik"][0], q1]               # bitişik iki parça: tek kalkan
                onceki["ad"] = f"{kok} ({onceki['aralik'][0]:g}–{q1:g}, {P['ad']} üstü)"
            elif ust_:
                yeni_k.append({**{a: b for a, b in k.items() if a != "alt"}, "ad": f"{kok} ({q0:g}–{q1:g}, {P['ad']} üstü)", "aralik": [q0, q1],
                               "alt": [P["ad"]]})
            else:
                yeni_k.append({**k, "ad": f"{kok} ({q0:g}–{q1:g})", "aralik": [q0, q1]})
    kalkanlar[:] = yeni_k
    # kırma ve dere hatları: iki yüzün ortak kenarı; ana çatının (saçaklı şeridi) altında kalan kısmı görünmez
    hatlar = []
    for ad, (is_, _g) in kesik.items():
        ortak = Polygon(adli[ad]["plan"]).boundary.intersection(pp.boundary.buffer(0.05))   # ortak kenar (kırpmanın yuvarlaması payıyla)
        gor = ortak.difference(ana_iz)
        for h in getattr(gor, "geoms", [gor]):
            if h.geom_type == "LineString" and h.length > 1.0:
                koseler = list(pp.exterior.coords) + list(Polygon(adli[ad]["plan"]).exterior.coords) + \
                          [c_ for g_ in getattr(ana_iz.boundary.intersection(h.buffer(0.2)), "geoms", []) for c_ in getattr(g_, "coords", [])]

                def oturt(q):                                           # buffer payıyla kısalan ucu köşeye ya da ana çatının kenarına oturt
                    en = min(koseler, key=lambda c_: math.hypot(c_[0] - q[0], c_[1] - q[1]), default=q)
                    return en if math.hypot(en[0] - q[0], en[1] - q[1]) < 0.5 else q
                (ax_, ay_), (bx_, by_) = oturt(h.coords[0]), oturt(h.coords[-1])
                hatlar.append({"tur": "kirma" if is_ == "ekle" else "dere", "duzlemler": [P["ad"], ad],
                               "p": [round(ax_, 2), round(ay_, 2)], "q": [round(bx_, 2), round(by_, 2)]})
    # makaslar (İE-17 PR-1b/K7; AP-03 paftası s. 7, MK9–13): yüksek yana dik, alçak kenardaki kirişe oturur; kiriş boyunca (mahalin yanı)
    # eşit aralıkla, en çok 125,5: sayı ⌈yan ÷ 125,5⌉ + 1 (taşan verandanın makası gibi). Açık yandaki uçta kırma hattında çapraz makas
    # (MK13; eşit eğimde 45°, boyu yanın √2 katı; yüzün kendi eğimi varsa kırmanın doğrultusunda, AP-24 MK09), öteki uçta ve arada kısa
    # makas (MK9–12). Liste sayıyı buradan okur
    lo_, hi_ = (y0, y1) if egim_x else (x0, x1)
    uc_yan = ("on", "arka") if egim_x else ("sol", "sag")
    n_ = math.ceil((hi_ - lo_) / MOD - 1e-6)
    kosu = abs(alcak - yuksek)                                          # duvardan saçak ucuna (plan)
    mk = []
    for i in range(n_ + 1):
        yan_ = uc_yan[0] if i == 0 else uc_yan[1] if i == n_ else None
        capraz = yan_ is not None and m["yanlar"].get(yan_) == "acik"
        mk.append({"konum": round(lo_ + (hi_ - lo_) * i / n_, 2), "rol": "capraz" if capraz else "kisa",
                   "plan_boy_cm": round(kosu * (math.hypot(1.0, P["egim"] / ana_eg) if capraz else 1.0), 2)})
    if m.get("kisa_makas_yerleri") is not None:                         # D-156: kısa makaslar evin montaj paftasındaki yerlerde
        ic = kosu * P["egim"] / ana_eg - s                                # kırma hattı yüksek yana uçtan bu kadar içeride varır
        _kisa_makas_yerleri(m["ad"], mk, m["kisa_makas_yerleri"], lo_, hi_, {lo_: lo_ + ic, hi_: hi_ - ic})
    m["makaslar"] = mk
    return hatlar


def _kisa_makas_yerleri(ad: str, mk: list[dict], yerler: list[float], lo_: float, hi_: float, capraz_ic: dict) -> None:
    """D-156 · kısa makasları İş Emri'nin yazdığı yerlere koyar (`kisa_makas_yerleri_cm`; evin montaj paftası). Yerler gerçek çerçevededir
    (ön y = 0, sol x = 0; mahalin `kutu`'su gibi): `dizilim.baslangic: arka-sol` olan evde de önden sayılır, `konum_cm` gibi arkadan değil.
    Sayı kuralın sayısı (liste aynı kalır); yerler artan sırada, iki kısa makasın ekseni arası en az makas kalınlığı, mahalin yanı içinde;
    kısa makas çapraz makasın yüksek yandaki ucunu (`capraz_ic`: yanın ucu → kırma hattının duvara vardığı yer) geçmez; iki makas arası
    (yanın iki ucu ve çapraz makas dahil) en çok 125,5. Değilse çatı kurulmaz (yok sayılmaz). Çapraz makasın yeri değişmez; yazılan yer
    yuvarlanmaz."""
    kisa = [q for q in mk if q["rol"] == "kisa"]
    if len(yerler) != len(kisa):
        raise PrefabrikCatiHatasi(f"{ad}: kisa_makas_yerleri_cm {len(yerler)} yer yazıyor, kuralın kısa makas sayısı {len(kisa)} "
                                  "(sayı değişmez; yok sayılmaz)")
    if any(b - a <= TOL for a, b in zip(yerler, yerler[1:])):
        raise PrefabrikCatiHatasi(f"{ad}: kisa_makas_yerleri_cm artan sırada yazılır: {yerler}")
    yakin = [(a, b) for a, b in zip(yerler, yerler[1:]) if b - a < MAKAS_KALINLIGI - TOL]
    if yakin:                                                           # geometri hakemi: iki makas birbirinin içine yazılamaz
        raise PrefabrikCatiHatasi(f"{ad}: kisa_makas_yerleri_cm'de iki kısa makas arası en az {MAKAS_KALINLIGI:g} cm olur (makas kalınlığı): "
                                  + ", ".join(f"{a:g}–{b:g}" for a, b in yakin))
    capraz = sorted(q["konum"] for q in mk if q["rol"] == "capraz")
    alt = lo_ + TOL if any(abs(c_ - lo_) < TOL for c_ in capraz) else lo_ - TOL        # çapraz makasın ucunda kısa makas olmaz
    ust = hi_ - TOL if any(abs(c_ - hi_) < TOL for c_ in capraz) else hi_ + TOL
    if not alt <= yerler[0] or not yerler[-1] <= ust:
        raise PrefabrikCatiHatasi(f"{ad}: kisa_makas_yerleri_cm mahalin yanı içinde olur ({lo_:g}–{hi_:g}; çapraz makasın ucu hariç): {yerler}")
    sira = sorted({lo_, hi_, *capraz, *yerler})
    genis = [(a, b) for a, b in zip(sira, sira[1:]) if b - a > MOD + TOL]
    if genis:
        raise PrefabrikCatiHatasi(f"{ad}: kisa_makas_yerleri_cm ile iki makas arası {MOD:g} cm'yi aşıyor: "
                                  + ", ".join(f"{a:g}–{b:g}" for a, b in genis))
    for c_ in capraz:                                                   # geometri hakemi: çapraz makasın yolundaki kısa makas onu keser
        uc = lo_ if abs(c_ - lo_) < TOL else hi_
        sinir = capraz_ic[uc]
        gecen = [v for v in yerler if (v < sinir - TOL if uc == lo_ else v > sinir + TOL)]
        if gecen:
            raise PrefabrikCatiHatasi(f"{ad}: kisa_makas_yerleri_cm'de kısa makas çapraz makasın iç ucunu ({round(sinir, 2):g}) geçemez "
                                      f"(geçerse çapraz makası keser): {gecen}")
    for q, v in zip(kisa, yerler):
        q["konum"] = v


def _mahal_cati_denetle(mc: list[dict], duzlemler: list[dict]) -> None:
    """Mahal çatısı, planda üst üste geldiği ana çatı ve cumba düzlemlerinin altında kalır (saçak bandı; 0,5 cm pay)."""
    from .veranda import kot
    for m in mc:
        pv = Polygon(m["duzlem"]["plan"])
        for dm in duzlemler:
            k = pv.intersection(Polygon(dm["plan"]))
            for gg in getattr(k, "geoms", [k]):
                if gg.is_empty or gg.geom_type != "Polygon" or gg.area < 1e-6:
                    continue
                for x, y in gg.exterior.coords:
                    f = kot(m["duzlem"], x, y) - kot(dm, x, y)
                    if f > 0.5:
                        raise PrefabrikCatiHatasi(f"{m['ad']}: {dm['ad']} düzleminin {f:.0f} cm üstüne çıkıyor (saçağının altında kalmalı); "
                                                  "yanlış çatı çizilmez")


def _ekler(plan: G.Plan, serit, eksen: str, h: float) -> tuple[list[float], list[float]]:
    """Şeridin saçak duvarlarının (b0 ve b1 yüzündeki dış duvarlar) pano ekleri, mahya boyunca (a). Döner: (bütün ekler, iki yüzde de olan
    ekler)."""
    a0, a1, b0, b1 = serit
    yon = "x" if eksen == "y" else "y"                                  # saçak duvarı mahyaya paralel
    yuz: tuple[set, set] = (set(), set())
    for d in plan.duvarlar:
        if d.tur != "dis" or d.yon != yon:
            continue
        i = 0 if abs(d.c - d.h - b0) < TOL else 1 if abs(d.c + d.h - b1) < TOL else None
        if i is None:
            continue
        ps = sorted(d.panolar, key=lambda p: p.a0)
        for p, q in zip(ps, ps[1:]):
            if abs(p.a1 - q.a0) < 1e-6 and a0 + h - TOL < p.a1 < a1 + h + TOL:
                yuz[i].add(round(p.a1, 2))
    return sorted(yuz[0] | yuz[1]), sorted(yuz[0] & yuz[1])


def _makas_yerleri(bas: float, son: float, son_makas: bool, ekler: list[float], h: float = 0.0,
                   ortak: list[float] = ()) -> tuple[list[float], bool]:
    """`bas` (baş makas) → `son` (öteki baş makas ya da komşunun ekseni) arasında makaslar. Döner: (yerler, eklerde mi).

    Orta açıklık en çok 125,5. Uçtaki açıklık (baş makastan ilk eke, son ekten `son`'a) en çok 125,5 + `h` (duvarın yarı kalınlığı):
    kalkan duvarının yanında saçak duvarının panosu duvarın iç yüzünden başlarsa ilk ek eksenden 125,5 + h'dedir (AP-15, köşe paftadan;
    paftada uçlarda 130,5, ana çatıda 7 makas). Ekler en az sayıdan fazla makas verse de hiçbir açıklık sınırı aşmıyorsa makaslar eklerdedir
    (AP-09 cumbası: saçak duvarında 56 + 125,5 + 57,75'lik panolar, paftada da eklerde); ekler sınırı aşıyorsa eşit aralık (İE-17 PR-1b/K7).
    `ortak` (iki saçak duvarında da ek olan yerler) her zaman makas alır; aralarında ve uçlarda en uzak ek (AP-12 paftası, İE-29 PR-2).
    Ortak eklerle bir açıklık sınırı aşıyorsa yalnız en uzak ek kuralı (ortak eklersiz)."""
    yon = 1.0 if son > bas else -1.0
    L = abs(son - bas)
    n = math.ceil(L / MOD - 1e-6)
    uc = MOD + h + 1e-6
    aday = [e for e in ekler if TOL < (e - bas) * yon < L - TOL]

    def doldur(p: float, q: float):
        """p → q arasında en uzak ekler; sınır aşılıyorsa None."""
        xs, cur = [], p
        while abs(q - cur) > (uc if q == son else MOD + 1e-6):
            sinir = uc if cur == bas else MOD + 1e-6
            uygun = [e for e in aday if 1e-6 < (e - cur) * yon <= sinir and (q - e) * yon > 1e-6]
            if not uygun:
                return None
            cur = max(uygun, key=lambda e: (e - cur) * yon)
            xs.append(cur)
        return xs

    sabit = sorted({e for e in ortak if TOL < (e - bas) * yon < L - TOL}, key=lambda e: (e - bas) * yon)
    for duraklar in ([bas, *sabit, son], [bas, son]) if sabit else ([bas, son],):
        xs = [bas]
        for p, q in zip(duraklar, duraklar[1:]):
            ara = doldur(p, q)
            if ara is None:
                break
            xs += ara + [q]
        else:
            return xs[:-1] + ([son] if son_makas else []), True
    esit = [bas + yon * L * i / n for i in range(n + 1)]
    return (esit if son_makas else esit[:-1]), False


YAN_YANA_ALANLARI = {"cephe", "kalkan_mahali", "bolme_cm"}


def _yan_yana(plan: G.Plan, ie: dict, sr: list, k: int, eksen: str, P, K):
    """`cati.yan_yana_cumbalar` (modül belgesi) → (şeritler, ana şeridin dizini, {şerit dizini: 0 alt b | 1 üst b}, bölme ekseni (b),
    bölme duvarının yarı kalınlığı). Kalkanın önündeki şeritler (gövdenin o kısmı) bölme duvarında iki yarıya ayrılır; her yarı tek şerit."""
    yy = (ie.get("cati") or {}).get("yan_yana_cumbalar")
    if not isinstance(yy, dict) or set(yy) != YAN_YANA_ALANLARI:
        raise PrefabrikCatiHatasi(f"cati.yan_yana_cumbalar {{cephe, kalkan_mahali, bolme_cm}} olur (yok sayılmaz): {yy}")
    uclar = ("on", "arka") if eksen == "x" else ("sol", "sag")
    if yy["cephe"] not in uclar:
        raise PrefabrikCatiHatasi(f"yan yana cumbalar ana çatının bir ucunda olur ({' ya da '.join(uclar)}): {yy['cephe']}")
    m = plan.mahaller.get(yy["kalkan_mahali"])
    if m is None or m.poly is None or m.acik:
        raise PrefabrikCatiHatasi(f"yan yana cumbalar: kalkan mahali kapalı bir mahal olur: {yy['kalkan_mahali']}")
    alt_uc = yy["cephe"] in ("on", "sol")                                  # cephe kanonik a'nın küçük ucunda mı
    x0, y0, x1, y1 = m.poly.bounds
    ma0, ma1 = (y0, y1) if eksen == "x" else (x0, x1)                      # mahalin a aralığı
    mb0, mb1 = (x0, x1) if eksen == "x" else (y0, y1)
    yon = "x" if eksen == "x" else "y"                                     # kalkan duvarı mahyaya dik
    hedef = ma0 if alt_uc else ma1
    duv = [d for d in plan.duvarlar if d.tur == "dis" and d.yon == yon and abs(d.c - hedef) <= d.h + TOL
           and d.p0 < mb1 - TOL and d.p1 > mb0 + TOL]
    if len(duv) != 1:
        raise PrefabrikCatiHatasi(f"yan yana cumbalar: {m.ad} mahalinin {yy['cephe']} yanında bir dış duvar olmalı ({len(duv)} bulundu)")
    a_k = duv[0].c - duv[0].h if alt_uc else duv[0].c + duv[0].h          # ana kalkanın a'sı: duvarın o cepheye bakan dış yüzü
    a0, a1, b0, b1 = sr[k]
    if not a0 + TOL < a_k < a1 - TOL:
        raise PrefabrikCatiHatasi(f"yan yana cumbalar: ana kalkan ({a_k:g}) ana çatının şeridinde ({a0:g}–{a1:g}) değil")
    bol = float(yy["bolme_cm"])
    bd = [d for d in plan.duvarlar if d.yon != yon and abs(d.c - bol) < TOL]
    if not bd or not b0 + TOL < bol < b1 - TOL:
        raise PrefabrikCatiHatasi(f"yan yana cumbalar: bölme ekseninde ({bol:g}) mahyaya paralel bir duvar yok ya da ana çatının dışında")
    h_b = bd[0].h
    iz = cati_izi(plan, ie)
    A0, A1 = min(q[0] for q in sr) - 1, max(q[1] for q in sr) + 1
    on = box(*P(A0, b0 - 1), *P(a_k, b1 + 1)) if alt_uc else box(*P(a_k, b0 - 1), *P(A1, b1 + 1))
    bolge = iz.intersection(on)
    yarilar = []
    for n_, (lo, hi) in enumerate(((b0 - 1, bol - h_b), (bol + h_b, b1 + 1))):  # bölme duvarının iki yanı; yarı duvarı da örter
        g = bolge.intersection(box(*P(A0, lo), *P(A1, hi)))
        g = max(getattr(g, "geoms", [g]), key=lambda q: q.area)
        ss = seritler(Polygon(g.exterior.coords).simplify(TOL), ie)
        if len(ss) != 1:
            raise PrefabrikCatiHatasi(f"yan yana cumbalar: bölmenin bir yanı tek şerit değil ({len(ss)}); kademeli cumba bu sürümde çizilmez")
        q = list(ss[0])
        if abs(q[3 if n_ == 0 else 2] - (bol - h_b if n_ == 0 else bol + h_b)) > TOL:
            raise PrefabrikCatiHatasi("yan yana cumbalar: cumba bölme duvarına dayanmıyor")
        q[3 if n_ == 0 else 2] = bol + h_b if n_ == 0 else bol - h_b
        if (abs(q[1] - a_k) if alt_uc else abs(q[0] - a_k)) > TOL:
            raise PrefabrikCatiHatasi("yan yana cumbalar: cumba ana çatının kalkan duvarına dayanmıyor")
        yarilar.append(q)
    ana = [a_k, a1, b0, b1] if alt_uc else [a0, a_k, b0, b1]
    if alt_uc:
        yeni = yarilar + [ana] + sr[k + 1:]
        return yeni, 2, {0: 0, 1: 1}, bol, h_b
    yeni = sr[:k] + [ana] + yarilar
    return yeni, k, {k + 1: 0, k + 2: 1}, bol, h_b


YAVRU_ICERI = 52.0                                                 # çapraz cumbanın yavru makası: ana çatının saçak duvarının dış yüzünden içeri (cm)
CAPRAZ_ALANLARI = {"cephe", "bas_cm", "bit_cm", "cikinti_cm"}       # BK-115 (D-209): `cati.capraz_cumbalar` girişi


def _capraz_cumba_girdisi(c: dict, iz, P, K, eksen: str) -> dict:
    """BK-115 (D-209; Yakup Toyran 101 m², 2020 makas planı: salonun önünde 1 no'lu cumba, makas 562 × 2, kubbeli): girintili gövdenin
    beşiğinde ana çatının saçak yüzüne dik çapraz cumba. `cati.capraz_cumbalar` [{`cephe` (ana çatının saçak cephesi: mahya x boyuncaysa
    on | arka, y boyuncaysa sol | sag), `bas_cm`–`bit_cm` (cephe boyunca dış yüzden, gerçek çerçevede: on / arka x, sol / sag y),
    `cikinti_cm` (gövdenin o cepheden ana çatının saçak duvarının dış yüzüne kadar çıkıntısı)}]. Dönen kanonik eksenlerde (a mahya boyunca,
    b makas boyunca) cumbanın dikdörtgeni: {cephe, sig (+1: b'nin küçük yanı), a [bas, bit], b [küçük, büyük], dis (kalkan duvarının dış
    yüzü), ic (ana çatının saçak duvarının dış yüzü)}. Bu sürümde tek çapraz cumba; yazılan dikdörtgen gövdenin içinde, o bantta gövdenin
    en dışında olur (K21)."""
    lst = c["capraz_cumbalar"]
    if not isinstance(lst, list) or len(lst) != 1 or not isinstance(lst[0], dict):
        raise PrefabrikCatiHatasi("cati.capraz_cumbalar tek girişli liste olur (bu sürümde bir çapraz cumba; yok sayılmaz)")
    u = lst[0]
    fazla = sorted(set(u) - CAPRAZ_ALANLARI)
    if fazla:
        raise PrefabrikCatiHatasi(f"çapraz cumbada tanınmayan alan: {', '.join(fazla)} (yok sayılmaz)")
    eksik = sorted(CAPRAZ_ALANLARI - set(u))
    if eksik:
        raise PrefabrikCatiHatasi(f"çapraz cumbada eksik alan: {', '.join(eksik)}")
    yanlar = ("on", "arka") if eksen == "y" else ("sol", "sag")
    if u["cephe"] not in yanlar:
        raise PrefabrikCatiHatasi(f"çapraz cumba ana çatının saçak cephesinde olur ({' ya da '.join(yanlar)}; {u['cephe']!r} yazılmış)")
    sayi = lambda q: isinstance(q, (int, float)) and not isinstance(q, bool) and math.isfinite(q)      # noqa: E731
    if not all(sayi(u[a]) for a in ("bas_cm", "bit_cm", "cikinti_cm")):
        raise PrefabrikCatiHatasi(f"çapraz cumbanın bas_cm, bit_cm ve cikinti_cm'si sayı olur: {u}")
    bas, bit, cik = float(u["bas_cm"]), float(u["bit_cm"]), float(u["cikinti_cm"])
    if not (0 <= bas < bit) or cik <= 0:
        raise PrefabrikCatiHatasi(f"çapraz cumba: 0 ≤ bas < bit ve çıkıntı > 0 olur ({bas:g}, {bit:g}, {cik:g})")
    sig = 1 if u["cephe"] == yanlar[0] else -1
    ka = [K(x, y) for x, y in iz.exterior.coords]
    bmin, bmax = min(q[1] for q in ka) - 1, max(q[1] for q in ka) + 1
    bant = iz.intersection(box(*P(bas, bmin), *P(bit, bmax)))
    if bant.is_empty:
        raise PrefabrikCatiHatasi(f"çapraz cumba {bas:g}–{bit:g}: gövdenin dışında")
    bb = [K(x, y)[1] for g_ in getattr(bant, "geoms", [bant]) if g_.geom_type == "Polygon" for x, y in g_.exterior.coords]
    dis = min(bb) if sig == 1 else max(bb)
    b_ = sorted([dis, dis + sig * cik])
    r = box(*P(bas, b_[0]), *P(bit, b_[1]))
    if abs(iz.intersection(r).area - r.area) > 1.0:
        raise PrefabrikCatiHatasi(f"çapraz cumba: dikdörtgeni ({bas:g}–{bit:g}, çıkıntı {cik:g}) gövdenin içinde değil; çatı çizilmez")
    return {"cephe": u["cephe"], "sig": sig, "a": [bas, bit], "b": b_, "dis": dis, "ic": dis + sig * cik}


def _capraz_cumba_kur(cc: dict, sk: list, ham: list, parcalar: list, ana_adi: str, yuz_adi: tuple, P, eksen: str, s: float,
                      eg: float, zs: float, top: float, h: float) -> dict:
    """BK-115 (D-209): çapraz cumbanın iki yüzü, ana çatının yüzündeki V oyuğu (iki vadi), makasları ve kalkanı. Cumba ana çatıya dik küçük
    beşiktir (genel motorun çapraz cumbası gibi, `cati_uretici.uret` "cumba"): eğim, saçak ve saçak kotu ana çatınınki; kalkanı dış uçta
    (saçaklı), iki yüzü ana çatının saçak yüzüyle vadide buluşur, mahyası vadilerin birleştiği yerde biter (ana çatının mahyasının altında
    kalmalı; kalmıyorsa çatı çizilmez). Makaslar dış uçtaki kalkan duvarının ekseninden 125,5 arayla, ana çatının saçak çizgisine
    kadar: iç makas ana makasların ucunda durur, ana makaslar kesilmez (Lokman, 6 Aralık 2026 07:33:42 UTC: "cumba makasını ana makasın
    ucuna koy ana makası kesmekten vaz geçtim"; kart 07:35:06 UTC. 2020 makas planı 562 × 2: sayı ve boy aynı, iç makas 30 cm dışarıda); ana çatının üstünde cumba makası yok (ana
    çatının makasları cumbanın altından geçer). `ham`'daki ana yüzü keser, cumbanın yüzlerini `ham`'a, parçasını `parcalar`'a ekler;
    dönen cumbanın kalkanı."""
    a0, a1, b0, b1 = sk
    bas, bit = cc["a"]
    sig = cc["sig"]
    yuz_b = b0 if sig == 1 else b1                                   # ana çatının cumbaya bakan saçak duvarının dış yüzü
    if abs(cc["ic"] - yuz_b) > TOL:
        raise PrefabrikCatiHatasi(f"çapraz cumba ana çatının saçak duvarına dayanmıyor (cumbanın iç ucu {cc['ic']:g}, ana çatının duvarı "
                                  f"{yuz_b:g}); çatı çizilmez")
    if bas < a0 - TOL or bit > a1 + TOL:
        raise PrefabrikCatiHatasi(f"çapraz cumba ({bas:g}–{bit:g}) ana çatının boyunun ({a0:g}–{a1:g}) dışına taşıyor; çatı çizilmez")
    w, am, bm = bit - bas, (bas + bit) / 2, (b0 + b1) / 2
    eave = yuz_b - sig * s
    b_r = yuz_b + sig * w / 2                                         # vadilerin birleştiği yer (cumbanın mahyasının iç ucu)
    if (b_r - bm) * sig >= -TOL:
        raise PrefabrikCatiHatasi(f"çapraz cumbanın mahyası ({b_r:g}) ana çatının mahyasına ({bm:g}) ulaşıyor; çatı çizilmez")
    b_out = cc["dis"] - sig * s
    ana_yuz = f"{ana_adi} {yuz_adi[0 if sig == 1 else 1]}"
    d = next(d for d in ham if d["ad"] == ana_yuz)
    g_ = Polygon(d["plan"]).difference(Polygon([P(bas - s, eave), P(am, b_r), P(bit + s, eave)]))
    if g_.geom_type != "Polygon":
        raise PrefabrikCatiHatasi("çapraz cumba: ana çatının yüzü cumbanın oyuğuyla iki parçaya bölünüyor; çatı çizilmez")
    d["plan"] = [[round(x, 4), round(y, 4)] for x, y in g_.simplify(TOL).exterior.coords[:-1]]
    cad = {"on": "ön", "arka": "arka", "sol": "sol", "sag": "sağ"}[cc["cephe"]] + " çapraz cumba"
    yan_ad = ("sol", "sağ") if eksen == "y" else ("ön", "arka")
    yuk = (lambda sg: [sg, 0]) if eksen == "y" else (lambda sg: [0, sg])          # noqa: E731
    sac = (lambda v: {"x": v}) if eksen == "y" else (lambda v: {"y": v})          # noqa: E731
    yuzler = ((yan_ad[0], [P(bas - s, b_out), P(am, b_out), P(am, b_r), P(bas - s, eave)], 1, bas - s),
              (yan_ad[1], [P(am, b_out), P(bit + s, b_out), P(bit + s, eave), P(am, b_r)], -1, bit + s))
    for nm, pl, yk, sv in yuzler:
        ham.append({"ad": f"{cad} {nm}", "serit": -1, "plan": [[round(x, 4), round(y, 4)] for x, y in pl], "yukari": yuk(yk), "egim": eg,
                    "sacak_kotu": zs, "sacak": sac(sv)})
    from .cati_capraz import yavru_kurali
    ilk, son = cc["dis"] + sig * h, eave - sig * yavru_kurali()["kalinlik"] / 2                            # kalkan duvarının ekseni → ana çatının saçak çizgisi (ana makasların ucu)
    n = int(math.floor(abs(son - ilk) / MOD + 1e-9))
    yer = [ilk + sig * i * MOD for i in range(n + 1)]
    if abs(yer[-1] - son) > TOL:
        yer.append(son)
    egik = (w / 2 + s) * math.sqrt(1 + eg * eg)
    # Yavru makas (Lokman, 6 Aralık 2026 07:42:46 UTC kart: "Evet, yavru makas ekle"; 07:43:13 UTC: "aynı kerimoğlu 53 m² deki gibi yap"):
    # ana çatının saçak duvarının dış yüzünden YAVRU_ICERI cm içeride, ana makasların üstünde (53 m² evde 428,5 − 376,5).
    yavru = yuz_b + sig * YAVRU_ICERI
    parcalar.append({"ad": cad, "rol": "capraz", "cephe": cc["cephe"], "a": sorted([cc["dis"], yuz_b]), "b": [bas, bit],
                     "aciklik_cm": round(w, 2), "boy_cm": round(abs(yuz_b - cc["dis"]), 2),
                     "mahya": [list(P(am, b_out)), list(P(am, b_r))], "mahya_kotu": round(zs + eg * (w / 2 + s), 2),
                     "makas_ust_boy_cm": round(egik, 2), "makas_yuksekligi_cm": round(top + eg * (w / 2 + s), 2),
                     "makaslar": [{"konum": round(v, 2), "rol": "bas" if i == 0 else "orta"} for i, v in enumerate(yer)]
                     + [{"konum": round(yavru, 2), "rol": "orta", "ana_ustunde": True}],
                     "makas_yeri": f"kalkan duvarının ekseninden {MOD:g} arayla ana çatının saçak çizgisine (ana makasların ucu)", "komsu": ana_adi})
    ic = {("y", 1): "kuzey", ("y", -1): "guney", ("x", 1): "dogu", ("x", -1): "bati"}[(eksen, sig)]
    return {"ad": f"{cad} kalkanı", "eksen": "y" if eksen == "y" else "x", "konum": cc["dis"], "ic": ic,
            "ust": [f"{cad} {yan_ad[0]}", f"{cad} {yan_ad[1]}"], "aralik": [bas, bit]}


def tanim(plan: G.Plan, ie: dict) -> dict:
    """Girintili gövdenin çatısı → `sunum.cati_tanimi`'nin beşik biçimi (`tip`, `sacak`, `topuk`, `duvar_ustu`, `duzlemler`) ve ek olarak
    `kalkanlar` (`cati_genel.cati_kur`, görünüşte örtü), `parcalar` (şerit başına ana ya da cumba: açıklık, boy, mahya, makaslar) ve
    `uyarilar`; açık mahalin kendi çatısı varsa `mahal_catilari` (`mahal_catilari`; düzlemi `duzlemler`'de değil: makası, topuğu ve kalkanı
    yok, sacı değil paneli var)."""
    c = ie.get("cati") or {}
    if c.get("tip", "besik") != "besik":
        raise PrefabrikCatiHatasi(f"girintili gövdede yalnız beşik çatı çizilir (ana çatı ve paralel cumbalar); '{c.get('tip')}' yok")
    if plan.dis_verandalar:
        raise PrefabrikCatiHatasi("girintili gövdede taşan veranda bu sürümde çizilmez (iki çatı kuralının birleşimi)")
    mc = mahal_catilari(plan, ie)
    s = float(c.get("sacak_cm", 30)); eg = float(c.get("egim_yuzde", 33)) / 100.0; top = float(c.get("topuk_cm", 10))
    H0 = float((ie.get("yapi") or {}).get("duvar_yuksekligi_cm", 250))
    zs = H0 + top
    P, _K, eksen = _eksen(ie)
    h = next(d.h for d in plan.duvarlar if d.tur == "dis")
    iz = cati_izi(plan, ie)
    capraz = _capraz_cumba_girdisi(c, iz, P, _K, eksen) if c.get("capraz_cumbalar") is not None else None   # BK-115 (D-209)
    if capraz is not None:
        iz = iz.difference(box(*P(capraz["a"][0], capraz["b"][0]), *P(capraz["a"][1], capraz["b"][1])))
        if iz.geom_type != "Polygon":
            raise PrefabrikCatiHatasi("çapraz cumba: cumbanın dikdörtgeni çıkınca gövde tek parça kalmıyor; çatı çizilmez")
        iz = Polygon(iz.exterior.coords).simplify(TOL)
    sr = seritler(iz, ie)
    k = max(range(len(sr)), key=lambda i: (round(sr[i][3] - sr[i][2], 2), round(sr[i][1] - sr[i][0], 2), -i))
    ikiz, bol = {}, None                                                # İE-29 (AP-12): yan yana iki cumba
    if capraz is not None and c.get("yan_yana_cumbalar") is not None:
        raise PrefabrikCatiHatasi("çapraz cumba yan yana cumbalarla birlikte bu sürümde yok")
    if c.get("yan_yana_cumbalar") is not None:
        sr, k, ikiz, bol, _h_b = _yan_yana(plan, ie, sr, k, eksen, P, _K)
    asik_sira = c.get("asik_siralari")                                  # D-158: aşık sıraları mahyadan (yalnız yazılırsa)
    if asik_sira is not None and asik_sira != "mahyadan":
        raise PrefabrikCatiHatasi(f"cati.asik_siralari yalnız \"mahyadan\" olur (yok sayılmaz): {asik_sira!r}")
    ic_makas = c.get("cumba_ic_makasi")                                 # D-154: cumbanın iç ucunda da makas (yalnız yazılırsa)
    if ic_makas is not None:
        if ic_makas is not True:
            raise PrefabrikCatiHatasi(f"cati.cumba_ic_makasi yalnız true olur (yok sayılmaz): {ic_makas!r}")
        if ikiz:
            raise PrefabrikCatiHatasi("cati.cumba_ic_makasi yan yana cumbalarla birlikte tanımlı değil (iç uçları aynı kalkanda)")
        if len(sr) < 2:
            raise PrefabrikCatiHatasi("cati.cumba_ic_makasi: çatıda paralel cumba yok (yok sayılmaz)")
    for i in range(len(sr)):                                            # cumba ana çatıya doğru komşusunun açıklığı içinde
        if i == k or i in ikiz:
            continue
        j = i + 1 if i < k else i - 1
        if not (sr[j][2] - TOL <= sr[i][2] and sr[i][3] <= sr[j][3] + TOL):
            raise PrefabrikCatiHatasi(f"girintili gövde: {i + 1}. şeridin açıklığı ({sr[i][2]:g}–{sr[i][3]:g}) ana çatıya doğru komşusununkinin "
                                      f"({sr[j][2]:g}–{sr[j][3]:g}) içinde değil; çatısı komşunun altında kalmaz (kademeli çatı bu sürümde yok)")
    yan_adi = ("sol", "sağ") if eksen == "y" else ("ön", "arka")
    yuz_adi = ("ön", "arka") if eksen == "y" else ("sol", "sağ")
    adlar = []
    for i in range(len(sr)):
        if i == k:
            adlar.append("ana çatı")
        elif i in ikiz:
            adlar.append(f"{yan_adi[0] if i < k else yan_adi[1]} {yuz_adi[ikiz[i]]} cumba")
        else:
            taraf = yan_adi[0] if i < k else yan_adi[1]
            ayni = [j for j in range(len(sr)) if j != k and j not in ikiz and (j < k) == (i < k)]
            sira = sorted(ayni, key=lambda j: abs(j - k)).index(i)
            adlar.append(f"{taraf} cumba" + (f" {sira + 1}" if len(ayni) > 1 else ""))

    def yukari(b_yon):
        return [0, b_yon] if eksen == "y" else [b_yon, 0]

    def sacak(b):
        return {"y": b} if eksen == "y" else {"x": b}

    ham, parcalar, uyarilar = [], [], []
    for i, (a0, a1, b0, b1) in enumerate(sr):
        bm = (b0 + b1) / 2
        A0 = a0 - s if i <= k else a0                                    # cumbanın iç ucu komşunun duvar yüzünde
        A1 = a1 + s if i >= k else a1
        for n_, (yuz, (c0, c1, by, sb)) in enumerate(zip(yuz_adi, ((b0 - s, bm, 1, b0 - s), (bm, b1 + s, -1, b1 + s)))):
            pl = [list(P(A0, c0)), list(P(A1, c0)), list(P(A1, c1)), list(P(A0, c1))]
            if i in ikiz and n_ != ikiz[i]:                              # yan yana cumbanın iç yüzü: ötekinin önünde bölme ekseninde dere
                t0, t1 = next(sr[j][:2] for j in ikiz if j != i)
                kes = box(*P(t0, bol), *P(t1, b1 + s + 1)) if ikiz[i] == 0 else box(*P(t0, b0 - s - 1), *P(t1, bol))
                g = Polygon(pl).difference(kes)
                pl = [[round(x, 4), round(y, 4)] for x, y in g.simplify(TOL).exterior.coords[:-1]]
            ham.append({"ad": f"{adlar[i]} {yuz}", "serit": i, "plan": pl,
                        "yukari": yukari(by), "egim": eg, "sacak_kotu": zs, "sacak": sacak(sb)})
        # makaslar
        ekler, ortak = _ekler(plan, sr[i], eksen, h)
        if i == k:
            yer, duzenli = _makas_yerleri(a0 + h, a1 - h, True, ekler, h, ortak)
            roller = ["bas"] + ["orta"] * (len(yer) - 2) + ["bas"]
        elif i < k:
            yer, duzenli = _makas_yerleri(a0 + h, a1 + h, False, ekler, h, ortak)
            roller = ["bas"] + ["orta"] * (len(yer) - 1)
        else:
            yer, duzenli = _makas_yerleri(a1 - h, a0 - h, False, ekler, h, ortak)
            roller = ["bas"] + ["orta"] * (len(yer) - 1)
        if not duzenli:
            uyarilar.append(f"makas yeri ({adlar[i]}): saçak duvarlarının pano ekleri makasları 125,5 arayla vermiyor; eşit aralıklı {len(yer)} makas")
        mk_l = [{"konum": round(x, 2), "rol": r} for x, r in sorted(zip(yer, roller))]
        if ic_makas and i != k:                                          # D-154: iç uçta, komşunun kalkan duvarının dış yüzünde
            ic = round(a1 - h if i < k else a0 + h, 2)
            if any(abs(m["konum"] - ic) < 2 * h for m in mk_l):
                raise PrefabrikCatiHatasi(f"cati.cumba_ic_makasi: {adlar[i]} iç ucunda ({ic:g}) zaten makas var")
            mk_l = sorted(mk_l + [{"konum": ic, "rol": "orta", "ic_uc": True}], key=lambda m: m["konum"])
        gorunen = (A0, A1) if i == k else (A0, a1 - s) if i < k else (a0 + s, A1)      # cumbanın mahyası komşunun saçağına kadar görünür
        egik = (bm - b0 + s) * math.sqrt(1 + eg * eg)
        parcalar.append({"ad": adlar[i], "rol": "ana" if i == k else "cumba", "a": [a0, a1], "b": [b0, b1],
                         "aciklik_cm": round(b1 - b0, 2), "boy_cm": round(a1 - a0, 2),
                         "mahya": [list(P(gorunen[0], bm)), list(P(gorunen[1], bm))], "mahya_kotu": round(zs + eg * (bm - b0 + s), 2),
                         "makas_ust_boy_cm": round(egik, 2), "makas_yuksekligi_cm": round(top + eg * (bm - b0 + s), 2),
                         "makaslar": mk_l,
                         "makas_yeri": "pano ekleri" if duzenli else "eşit aralık",
                         "komsu": None if i == k else adlar[i + 1 if i < k else i - 1]})

    capraz_kalkan = None
    if capraz is not None:                                              # BK-115 (D-209): ana çatının saçak yüzüne dik çapraz cumba
        capraz_kalkan = _capraz_cumba_kur(capraz, sr[k], ham, parcalar, adlar[k], yuz_adi, P, eksen, s, eg, zs, top, h)

    # aynı düzlemdeki bitişik yüzler birleşir (ön saçak tek hat)
    gruplar: list[dict] = []
    for d in sorted(ham, key=lambda d: d["serit"] != k):                 # ana çatının yüzleri önce: birleşen düzlem onun adını alır
        anahtar = (tuple(d["yukari"]), tuple(d["sacak"].items()))
        for g in gruplar:
            if g["anahtar"] == anahtar:
                u = unary_union([g["cokgen"], Polygon(d["plan"])])
                if u.geom_type == "Polygon":
                    g["cokgen"] = u
                    g["uyeler"].append(d["ad"])
                    break
        else:
            gruplar.append({"anahtar": anahtar, "cokgen": Polygon(d["plan"]), "uyeler": [d["ad"]], "d": d})
    ad_of, duzlemler = {}, []
    for g in sorted(gruplar, key=lambda g: g["d"]["serit"] == k):        # çizim sırası: cumba yüzleri önce, ana çatınınkiler üstte
        d = g["d"]
        pl = [[round(x, 4), round(y, 4)] for x, y in g["cokgen"].simplify(TOL).exterior.coords[:-1]]
        duzlemler.append({"ad": d["ad"], "plan": pl, "yukari": d["yukari"], "egim": eg, "sacak_kotu": zs, "sacak": d["sacak"],
                          **({"birlesen": g["uyeler"]} if len(g["uyeler"]) > 1 else {})})
        for u in g["uyeler"]:
            ad_of[u] = d["ad"]

    def yuzleri(i):
        return sorted({ad_of[f"{adlar[i]} {y}"] for y in yuz_adi})

    def birlesmemis(j, i):
        """j şeridinin, i şeridinin yüzüyle birleşmemiş yüzleri (birleşende iki çatı aynı düzlemde: arada kalkan yok)."""
        return sorted({ad_of[f"{adlar[j]} {y}"] for y in yuz_adi} - set(yuzleri(i)))

    kalkanlar = []
    ic_adi = {("y", 1): "dogu", ("y", -1): "bati", ("x", 1): "kuzey", ("x", -1): "guney"}

    def komsular(i, uc):
        """Şeridin `uc` ucundaki komşu şeritler (a boyunca); yan yana cumbanın iki yarısı ana çatının o ucunda birlikte komşudur."""
        if i in ikiz:
            ic_uc = (uc == 1) == (i < k)                                  # yarının ana çatıya bakan ucu
            return [k] if ic_uc else []
        j = i - 1 if uc == 0 else i + 1
        if j in ikiz:
            return sorted(ikiz)
        return [j] if 0 <= j < len(sr) else []

    ikiz_yuzleri = sorted({f for j in ikiz for f in yuzleri(j)})
    for i, (a0, a1, b0, b1) in enumerate(sr):
        for uc, konum, ic in ((0, a0, 1), (1, a1, -1)):
            js = komsular(i, uc)
            if js and all(abs(j - k) < abs(i - k) or j == k for j in js) and i != k:
                continue                                                  # cumbanın iç ucu: komşu yüksek, kalkan yok
            ad = f"{adlar[i]} {('sol', 'sağ')[uc] if eksen == 'y' else ('ön', 'arka')[uc]} kalkanı"
            temel = {"eksen": "x" if eksen == "y" else "y", "konum": konum, "ic": ic_adi[(eksen, ic)],
                     "ust": ikiz_yuzleri if i in ikiz else yuzleri(i)}
            if not js:
                kalkanlar.append({"ad": ad, **temel, "aralik": [b0, b1]})
                continue
            lo, hi = max(b0, min(sr[j][2] for j in js) - s), min(b1, max(sr[j][3] for j in js) + s)   # komşunun saçaklı açıklığı
            kalkanlar.append({"ad": ad, **temel, "aralik": [lo, hi], "alt": sorted({f for j in js for f in birlesmemis(j, i)})})
            for r0, r1 in ((b0, lo), (hi, b1)):
                if r1 - r0 > TOL:
                    kalkanlar.append({"ad": f"{ad} ({r0:g}–{r1:g})", **temel, "aralik": [r0, r1]})
    if capraz_kalkan is not None:
        kalkanlar.append(capraz_kalkan)
    ozel = []
    if ikiz:                                                            # iç yüzün bölme eksenindeki kenarının, ötekinin iç yüzüne değmeyen
        ic = {i: ad_of[f"{adlar[i]} {yuz_adi[1 - ikiz[i]]}"] for i in ikiz}  # kısmı (kısa cumbanın önünde) derenin devamıdır: iki yüz
        cizgi = LineString([P(-1e5, bol), P(1e5, bol)])                  # o çizgide aynı kotta buluşur
        boy_ = {}
        for i, ad in ic.items():
            pl = next(d["plan"] for d in duzlemler if d["ad"] == ad)
            g = Polygon(pl).exterior.intersection(cizgi)
            ks = sorted(_K(x, y)[0] for gg in getattr(g, "geoms", [g]) if gg.geom_type == "LineString" for x, y in gg.coords)
            boy_[i] = (ks[0], ks[-1])
        for i, (u0, u1) in boy_.items():
            v0, v1 = next(boy_[j] for j in ikiz if j != i)
            for r0, r1 in ((u0, min(u1, v0)), (max(u0, v1), u1)):
                if r1 - r0 > TOL:
                    ozel.append({"duzlem": ic[i], "p": list(P(r0, bol)), "q": list(P(r1, bol)), "tur": "vadi"})
    hatlar = []
    if mc:
        a0_, a1_, b0_, b1_ = sr[k]                                       # ana çatının saçaklı şeridi: altında kalan hat görünmez
        ana_iz = box(*P(a0_ - s, b0_ - s), *P(a1_ + s, b1_ + s))
        for m in (m for m in mc if m["tip"] == "kirma"):                 # İE-17 PR-2 (AP-03): köşe kırması ana çatının parçası
            hatlar += _kirma(m, duzlemler, kalkanlar, ana_iz)
        _mahal_cati_denetle([m for m in mc if m["tip"] != "kirma"], duzlemler)
    return {"tip": "besik", "tip_adi": "beşik: ana çatı + paralel cumba" + (" + çapraz cumba" if capraz is not None else ""), "sacak": s, "topuk": top, "duvar_ustu": H0, "duzlemler": duzlemler,
            "kalkanlar": kalkanlar, "parcalar": parcalar, "uyarilar": uyarilar, **({"mahal_catilari": mc} if mc else {}),
            **({"kenar_ozel": ozel} if ozel else {}),
            **({"hatlar": hatlar} if hatlar else {}),
            **({"asik_siralari": {"baslangic": "mahyadan", "sacak_esigi_cm": _asik_sacak_esigi_cm()}} if asik_sira else {})}
