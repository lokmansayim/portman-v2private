"""Portman motor v1.1 — geometri çekirdeği.

İş Emri (pano birimli, JSON) → cm cinsinden duvarlar, panolar, köşe parçaları,
açıklıklar, veranda dikmeleri ve net alan poligonları. Çizim (DXF/PDF) ayrı modüldedir.

Kural kaynağı: prefabrik-cizim-kurallari.md v1.4.3, onaylı 2+1 / 6×8 örneği (Astra, 13 Eylül)
ve Yan Verandalı 6×8,5 projesi (7 Eylül, v1.4.3 BOM'lu son örnek).
Bütün ölçüler cm. Koordinat: sol-alt dış köşe (0,0); +x sağa, +y arkaya (kuzey).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import difflib
import json
import math
import re
from pathlib import Path

from shapely.geometry import box, Polygon, MultiPolygon
from shapely.ops import unary_union

MOD = 125.5          # tam pano
T_DIS = 10.0         # dış duvar kalınlığı
T_IC = 6.0           # iç duvar kalınlığı
OUT = "__DIS__"      # bina dışı
X_SON = Y_SON = None  # ölçüye kesimde son aksın yeri (cm); yoksa None
TAMAMLAMA: dict = {}  # D-30: tam panoya tamamlanan yön → (eski son aks, yeni son aks, eski dış ölçü, yeni dış ölçü) (cm)
AYNA_Y = False        # D-30: dizilim arka-sol (Motor y'yi arka duvardan sayar); gerçek çerçevedeki y değerleri tamamlamada kayar (`tamamla_gercek_cm`)
KISA_KENAR = "x"     # İE-17: köşe 10 cm hangi yönde (`yapi.kisa_kenar`); "y" → x ızgarası duvar ekseninden, y iç yüzden (x ↔ y aynası)
_AKS = {"x": None, "y": None}   # İE-11: aks tabloları (cm; dizin = yarım pano adımı). None → tekdüze ızgara (formül)
_AKS_ANA = {"x": None, "y": None}   # İE-11: ana akslar (tam pano aksları + ek akslar + uç); çizimde aks çizgileri ve ölçü zinciri
_AKS_EK = {"x": [], "y": []}   # İE-11: ek aks değerleri (etiket için)
IZGARA_X_SAGDAN = False   # BK-96: `dizilim.izgara_x: sagdan` → x ızgarası sağ dış duvardan sayılır (sol yan veranda gövdede; kesik parça solda)

PENCERE_OLCULERI = {"120x120": (120, 120), "120x180": (120, 180), "60x40": (60, 40)}   # BK-13'e kadarki katalog (DXF kaynak blokları ve çıkarıcı bunlar)
# BK-13 (Lokman, kartlar 23 Ekim 06:23): her ölçü tek kuraldan (`pencere_kurali`); üstü 200 ("Üstü 200"), panodan geniş pencere 251'lik
# panoda ("251'lik pano"). İE-27 madde 11 (Lokman, 3 Kasım 2026 09:52: "pencereler konusunda da bir veri tabanın olmalı hangisi geldiyse onu
# uygula yani kısaltma"): kural ve bildiğimiz pencereler `kurallar/pencere/pencereler.json`'da; gelen ölçü kısaltılmaz (boy 180, en 247 sınırı kalktı)
PENCERE_VT = json.loads((Path(__file__).resolve().parents[1] / "kurallar" / "pencere" / "pencereler.json").read_text(encoding="utf-8"))
_PK = {k: v["deger"] for k, v in PENCERE_VT["kural"].items()}
PENCERE_UST_KOTU_CM = float(_PK["ust_kot_cm"])   # eşik = 200 − boy (bugünkü üçü: 80, 20, 160; malzeme kataloğu P01–P03)
UST_KOT_CM = PENCERE_UST_KOTU_CM   # BK-23 (D-55): bu kurulumun pencere/kapı üst kotu; `yapi.lento_cm` yazılınca yükseklik − lento, yoksa 200 (`kur()`)
PENCERE_EN_SINIRI = tuple(_PK["en_cm"])         # (30, 999): üst sınır yok; pano sayısı enden, duvarda yer yoksa açık hata
PENCERE_BOY_SINIRI = tuple(_PK["boy_cm"])       # (20, 240): üst kotu (200) geçen pencere döşemeden (eşik 0), üst kotu boyu kadar
PENCERE_PANO_PAYI_CM = float(_PK["pano_payi_cm"])   # açıklık panodan en az 4 cm dar
PENCERE_MODELLERI = frozenset(m["olcu"] for m in PENCERE_VT["modeller"])
# BK-143 (D-250): ön onay görünüşünde cephe fugası ve pencere karolajı; sayılar kural satırından (`kurallar/prefabrik/gorunus_fugasi.json`)
GORUNUS_FUGASI = json.loads((Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik" / "gorunus_fugasi.json").read_text(encoding="utf-8"))["deger"]
# BK-145 (D-252): kat planında oda ölçüleri dıştan; uzaklıklar kural satırından (`kurallar/prefabrik/oda_olcu_zinciri.json`)
ODA_OLCU_ZINCIRI = json.loads((Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik" / "oda_olcu_zinciri.json").read_text(encoding="utf-8"))["deger"]
CEPHE_ADLARI = ("on", "arka", "sol", "sag")
_GENIS_PENCERE = _PK["genis_pencere"]            # BK-147 (D-254): tek panoya sığmayan pencere üç eşit bölmeli, 240 cm ve üstü dört eşit bölmeli; kural satırı pencere kaydında
_VASISTAS_MODELLERI = frozenset(m["olcu"] for m in PENCERE_VT["modeller"] if m.get("tur") == "vasistas")


class _PencereBolmeleri(dict):
    """Kayıtta bölmeleri yazılı model (İE-29) + genel kural (BK-147, D-254): kayıtta bölmesi olmayan, eni tek panoya sığmayan
    (en + pano payı > 125,5 cm) her pencere eşit bölünür: üç bölme (sabit + açılır orta kanat + sabit); 240 cm ve üstü dört bölme
    (sabit + açılır + açılır + sabit). Düzen kural satırından (`kural.genis_pencere`). Görünüş (`dxf_out`), karolaj denetimi
    ve montaj rehberi (`araclar/paket/rehber/veri.py`) aynı sözlükten okur (tek kaynak, D-28). Sözlüğün kendi kayıtları yalnız yazılı
    modellerdir (`==` ve döngü kaydı verir); `get`, `in` ve `[]` genel kuralı da uygular."""

    def _genel(self, olcu):
        if olcu in _VASISTAS_MODELLERI or not isinstance(olcu, str):
            return None
        try:
            en = float(olcu.split("x")[0])
        except ValueError:
            return None
        if en + PENCERE_PANO_PAYI_CM <= MOD:
            return None
        duzen = _GENIS_PENCERE["dort_bolme"] if en >= _GENIS_PENCERE["dort_bolme_en_cm"] else _GENIS_PENCERE["uc_bolme"]
        return [dict(b, en_cm=(int(en / len(duzen)) if en % len(duzen) == 0 else en / len(duzen))) for b in duzen]

    def get(self, olcu, varsayilan=None):
        return dict.get(self, olcu) or self._genel(olcu) or varsayilan

    def __contains__(self, olcu):
        return self.get(olcu) is not None

    def __missing__(self, olcu):
        b = self._genel(olcu)
        if b is None:
            raise KeyError(olcu)
        return b


PENCERE_BOLMELERI = _PencereBolmeleri({m["olcu"]: m["bolmeler"] for m in PENCERE_VT["modeller"] if m.get("bolmeler")})   # İE-29: kayıtta bölmeleri yazılı model; görünüş (`dxf_out`) ve montaj rehberi (`araclar/paket/rehber/veri.py`) buradan okur (tek kaynak, D-28)
KAPI_GENISLIK = {"ic_kapi": 82.0, "dis_kapi": 97.0, "gecis": 82.0}
# İE-11 (PK-01 montaj paftası, 13.10.2026; yalnız `dizilim.pencere` / `dizilim.kapi` anahtarıyla):
PENCERE_ORTALAMA_ESIGI_CM = MOD / 4.0   # oda ortası ızgara panosunun ortasından en çok ¼ pano kaçıyorsa ızgara kalır (paftada 6 pencerenin 4'ü), yoksa pencereli pano odaya ortalanır
TAM_PANOYA_TAMAMLAMA_CM = 122.0      # D-30 (Lokman 29.10.2026 10:48): "122 ve üzeri biten tüm projeleri tam panoya tamamlar"; ölçüye kesimde son
                                       # pano 122 cm ya da daha uzunsa kesilmez, dış ölçü tam panoya büyür (uyarıyla; K16)
PENCERE_YARIM_PANO_ESIGI_CM = 5.0     # D-29: oda ortası en yakın ekten en çok 5 cm kaçıyorsa pencereli pano eke ortalanır, iki yanı 62,75 (Lokman'ın örneği
                                       # 0,25; bugünkü planlarda 0,25–2,5); daha çoksa odanın ortası (kör PK-02: 20,5 cm'de mühendis 42,25 / 83,25 bırakmış)
KAPI_YASLAMA_CM = 11.5                  # oda kapısı boşluğu menteşe tarafındaki pano ucundan 11,5 cm içeride (paftada 4 kapı: 11,3 / 11,3 / 11,6 / 11,5)
ACIK_MAHAL_TURLERI = {"veranda", "balkon", "sundurma", "teras"}
# İE-29 PR-2 (AP-17, AP-23, AP-24 montaj paftaları; AP-02 aynı modül): kubbe. Kapalı mahalin dış duvarında 251'lik (iki pano) boşluğun
# önünde üç panolu, 45° yan duvarlı çıkma; dış yüzde taban 251, ön 133,78, çıkma 58,61 (paftanın ölçü zinciri 58,61 · 133,78 · 58,61).
# Yan panolar 79 (paftada "790", pencere 59/170), ön pano 125,5 (pencere 105/170); köşelerde açılı köşe direği. Kubbenin küçük çatısı
# (shingle; AP-24 paftası "KUBBE SHİNGLE KAPLAMA YAPILACAK") üç makasla duvarın ortasında birleşir: tepe duvarda, kubbenin ortasında.
# D-54 (Lokman, 5 Kasım 2026 10:41 kubbe detayı ve 12:05 düzeltmesi): kubbenin çıkıntılı tarafı (duvarları) 203 cm; üstüne konan 50'lik
# parça (ana duvarın kubbe üstündeki bandı, kitapta "Kubbe özel pano 100 × 2500 × 500") uçlardan 3 cm kertilir, alttan alçıpan vurulunca
# saçak omegasıyla aynı seviyede (ana duvarın üstü değişmez); kubbe çatısının tepesi kubbe duvarının üstünden 35 cm, düz duvarda kubbenin
# ortasında; saçağı 18,5 cm (ana çatınınki değil); üç makas (biri düz duvar boyunca, ikisi tepeden ön köşelere).
KUBBE = {"taban_cm": 251.0, "cikma_cm": 58.61, "yan_pano_cm": 79.0, "on_pano_cm": 125.5, "on_pencere": "105x170", "yan_pencere": "59x170",
         "duvar_cm": 203.0, "tepe_cm": 35.0, "sacak_cm": 18.5, "makas": 3}
KUBBE_ANAHTARLARI = frozenset({"cephe", "mahal", "bas_cm", "on_pencere", "yan_pencere"})


class IsEmriHatasi(ValueError):
    pass


@dataclass(frozen=True)
class PencereKurali:
    en: int                          # cm
    boy: int                         # cm
    esik: float                      # cm, döşemeden
    pano: int                        # 1: tek pano (125,5); 2: panodan geniş, 251'lik pencereli pano; 3: 376,5'lik (İE-27) …

    @property
    def ust(self) -> float:
        """Pencerenin üst kotu (cm, döşemeden): 200; boyu 200'ü geçen pencerede boyu kadar (eşik 0)."""
        return self.esik + self.boy


def pencere_kurali(olcu, ust: float | None = None) -> PencereKurali:
    """Pencere ölçüsünün tek kuralı (BK-13; İE-27 madde 11, `kurallar/pencere/pencereler.json`): "ENxBOY" (tam cm) → en, boy, eşik (üst kot
    200 − boy; boyu 200'ü geçen pencere döşemeden, eşik 0) ve pano sayısı ⌈(en + 4) ÷ 125,5⌉ (en 121,5'i geçerse 2, 247'yi geçerse 3 …).
    Motor, IFC, DXF, pafta yazısı ve testler ölçüyü ve eşiği buradan alır. Ölçü kısaltılmaz; yazım ya da sınır dışı ölçü açık hata."""
    m = re.fullmatch(r"([1-9]\d{1,2})x([1-9]\d{1,2})", olcu) if isinstance(olcu, str) else None
    if not m:
        raise IsEmriHatasi(f"Katalog dışı pencere ölçüsü: {olcu} (biçim ENxBOY, tam cm; ör. 150x140)")
    en, boy = int(m[1]), int(m[2])
    (e0, e1), (b0, b1) = PENCERE_EN_SINIRI, PENCERE_BOY_SINIRI
    if not (e0 <= en <= e1 and b0 <= boy <= b1):
        raise IsEmriHatasi(f"Katalog dışı pencere ölçüsü: {olcu} (en {e0}–{e1}, boy {b0}–{b1} cm)")
    u = UST_KOT_CM if ust is None else float(ust)                # BK-23: `ust` verilirse modül durumu okunmaz (liste kendi modelinden verir)
    esik = max(0.0, u - boy) if _PK["dosemeden"] else u - boy
    return PencereKurali(en, boy, esik, max(1, math.ceil((en + PENCERE_PANO_PAYI_CM) / MOD - 1e-9)))


def pencere_yazisi(olcu: str) -> str:
    """Paftadaki ölçü yazısı: "en/boy" (120x120 → 120/120)."""
    k = pencere_kurali(olcu)
    return f"{k.en}/{k.boy}"


YENI_ANAHTARLAR = ("duvar_kalinligi_cm", "dis_olcu_cm", "dizilim", "ek_akslar_cm")   # İE-11 (6 Ekim denemesi + genişletme)
DIZILIM_ANAHTARLARI = frozenset({"baslangic", "hiza", "dis_duvar_t_bolme", "pencere", "kapi", "kose", "kapi_yeri", "son_pano",
                                 "dis_pano_dayanagi", "genis_pencere", "genis_pencere_eki", "kose_uzayan", "karkasli_panolar",
                                 "tek_ozel_pano", "dik_duvar_pencere", "izgara_x"})   # İE-11, İE-17, D-34 madde 5, İE-17 PR-2, İE-29, D-46, D-92, D-121
KARKAS_ARTIK_CM = 20.0        # D-46: karkaslı panonun dışında kalan bu boydan kısa parça komşu panoyla tek parça olur (AP-14 veranda: 8,25 + 54,67)
KARKAS_ACIKLIK_TURLERI = ("pencere", "dis_kapi")   # D-46: karkaslı kaplama duvar panosunun içindeki açıklıklar (dış duvar)
# D-92 (BK-30, PC-39; Lokman 14 Kasım 2026 13:12–13:24, kart 14:05:21 "Okuma 2: duvar boyunca"): tek özel pano kuralı (`_tek_ozel_pano`).
# Değer kalan özel panonun yeridir; tek değer "dizilim_sonu" (Lokman, kart 14 Kasım 2026 14:27:09 "Montaj köşesinden uzak uçta"; başka yer yeni değerle gelir).
TEK_OZEL_PANO_YERLERI = ("dizilim_sonu",)
# D-121 (BK-52, PC-46; Lokman 16 Kasım 2026 20:56:44 "makas yönüne dik olan akslar kayabilir ama yine kurallı kaysın", kartlar 21:14:20,
# 21:15:33, 21:36:53, 21:38:12): makasa dik dış duvarda pencere odanın duvar parçasının tam ortasına (`_dik_duvar_pencere`). Tek değer
# "tam_orta"; anahtarsız İş Emri aynen (kart 21:38:12 "Yalnız yeni çizilen evlere").
DIK_DUVAR_PENCERE_DEGERLERI = ("tam_orta",)
TEK_PANO_TAM_ESIGI_CM = 119.9      # D-92 eskizi: köşe (120,5) ve T (122,5) payıyla kısalmış pano tam sayılır; altı "tam olmayan" pano
TEK_PANO_EKSEN_PAYI_CM = 6.01      # D-92 eskizi: aralığın ucu dik duvarın eksenine ya da duvarın aks ucuna bu kadar yakınsa boy oradan ölçülür
# D-108 (BK-41, PC-44; Lokman 15 Kasım 2026 22:04 ve 22:21:41, kart 22:28:26 "Doğru, 59,75 başta"): iç duvarın dış duvar ucu
# (`_ic_duvar_dis_ucu`). 62,75'ten büyük parça bir tam pano, 62,75 ve küçüğü yarım pano harcar.
YARIM_PANO_CM = MOD / 2.0          # 62,75
IC_DUVAR_YUZ_PAYI_CM = 0.6         # D-108: aralığın ucu dış duvarın iç yüzüne bu kadar yakınsa "dış duvar ucu" (pano a0/a1 yüzdedir)


PANO_YUKSEKLIKLERI_CM = (250.0, 280.0, 300.0)   # Lokman 13.10.2026 07:28: %80 / %19 / %1; başka ölçü yok (kurallar/model/duvar_tipleri.json PE-DIS-100.pano)


def geometri_anahtari_var(is_emri: dict) -> bool:
    """İE-11 geometri anahtarlarından biri varsa True (yükseklik hariç). Doğrulamanın dış ölçü / açık kenar kuralı buna bağlıdır:
    yükseklik planın geometrisini ve dolayısıyla hangi geometrinin kabul edileceğini değiştirmez (geometri hakemi 2. tur, önemli 1)."""
    yapi = is_emri.get("yapi", {})
    return any(k in yapi for k in YENI_ANAHTARLAR) or yapi.get("kisa_kenar", "x") != "x" \
        or any("konum_cm" in m for m in is_emri.get("mahaller", [])) \
        or any(("konum_cm" in a) or ("hizalama" in a) or ("duvar_ucu" in a) for a in is_emri.get("acikliklar", [])) \
        or bool(is_emri.get("verandalar")) or bool(is_emri.get("girintiler")) or bool(is_emri.get("duvarli_sinirlar")) \
        or bool(is_emri.get("kubbeler")) or bool(is_emri.get("ortak_duvarlar")) or bool(is_emri.get("ucu_bos_duvarlar"))
    # `acikliklar[].dograma` geometri anahtarı değildir (kod incelemesi D1): yalnız BOM işaretini etkiler, kendi varlığıyla çalışır


def yeni_anahtar_var(is_emri: dict) -> bool:
    """İE-11 anahtarlarından biri varsa True. Yoksa Motor eski İş Emri'nde bayt bayt aynı çıktıyı verir (altın testler).
    250 dışı pano yüksekliği (280 / 300) de yeni anahtar sayılır: eski yol her yüksekliğe 2500 kodunu ve 50 lentoyu veriyordu;
    canlıdaki ve altın İş Emri'lerin hepsi 250 (Lokman 13.10.2026 07:28; İE-11 › Lokman'ın kararları)."""
    yapi = is_emri.get("yapi", {})
    yukseklik_farkli = "duvar_yuksekligi_cm" in yapi and abs(float(yapi["duvar_yuksekligi_cm"]) - 250.0) > 1e-9
    return geometri_anahtari_var(is_emri) or yukseklik_farkli


def ust_kot() -> float:
    """Bu kurulumun pencere ve kapı üst kotu (cm, döşemeden). BK-23 (D-55; Lokman, 5 Kasım 2026 10:47 "yükseklik 280cm lento 70"):
    İş Emri `yapi.lento_cm` yazarsa yükseklik − lento (280 − 70 = 210); yazmazsa pencere veri tabanının 200'ü (D-14, BK-13): anahtarsız
    İş Emri bayt bayt eski yoldan."""
    return UST_KOT_CM


def lento_ayarla(yapi: dict) -> None:
    """BK-23 (D-55): `yapi.lento_cm` → pencere/kapı üst kotu = duvar yüksekliği − lento; yoksa 200. Lento yalnız İş Emri'nin seçeneğidir:
    D-14'ün varsayılanı (lento = yükseklik − 200) değişmez. Lento sayı değilse ya da kalan üst kot 200'ün altına düşerse ya da
    duvardan taşarsa açık hata (K21; kapı 200'den alçak çizilmez)."""
    global UST_KOT_CM
    UST_KOT_CM = PENCERE_UST_KOTU_CM
    if "lento_cm" not in yapi:
        return
    lento, hy = yapi["lento_cm"], float(yapi.get("duvar_yuksekligi_cm", 250))
    if isinstance(lento, bool) or not isinstance(lento, (int, float)) or not (0 < float(lento) <= hy - PENCERE_UST_KOTU_CM):
        raise IsEmriHatasi(f"lento_cm geçersiz: {lento!r} (sayı; 0 < lento ≤ duvar yüksekliği − {PENCERE_UST_KOTU_CM:g} = {hy - PENCERE_UST_KOTU_CM:g} cm)")
    UST_KOT_CM = hy - float(lento)


def kalinlik_ayarla(dis_cm: float, ic_cm: float) -> None:
    """Deneme: dış / iç duvar kalınlığı (cm). Verilmezse 10 / 6. Eşit kalınlık (100 / 100) BK-18'den beri çizilir: iç köşe profili
    kendi katmanındadır (`katman`)."""
    global T_DIS, T_IC
    if not (6.0 <= ic_cm <= dis_cm <= 30.0):
        raise IsEmriHatasi(f"Duvar kalınlığı aralık dışı: dış {dis_cm} / iç {ic_cm} cm")
    T_DIS, T_IC = float(dis_cm), float(ic_cm)


def olcu_ayarla(dis_olcu, nx: float, ny: float, son_pano: str = "kosu") -> list[str]:
    """Deneme: dış ölçü verilirse (cm) son aks yapının bitişine çekilir; son pano özel ölçülü olur. Verilmezse akslar tam modüldür.
    D-30: son pano `TAM_PANOYA_TAMAMLAMA_CM` (122) ya da daha uzunsa kesilmez, o yönde dış ölçü tam panoya büyür; eski son aks ve eski dış
    ölçü `tamamla_cm` ile yenisine eşlenir (mahal sınırı, veranda ve cumba ucu). Son pano, koşu başından 125,5'lerle kalan parçadır
    (`dizilim.son_pano` kosu; yarım ızgarada en çok 62,75, tamamlanmaz); `son_aks`ta ızgaranın sondan bir önceki aksından başlar (geometri
    hakemi, 29 Ekim: yarım ızgarada 60,25'lik parça 62,75'e tamamlanıyordu). Dönüş: plan uyarısı (sessiz yuvarlama yok, K16)."""
    global X_SON, Y_SON
    X_SON = Y_SON = None
    TAMAMLAMA.clear()
    if not dis_olcu:
        return []
    xs, ys = float(dis_olcu["x"]) - ilk_aks("x"), float(dis_olcu["y"]) - ilk_aks("y")
    sonlar = {}
    for ad_, son, bas, n in (("x", xs, ilk_aks("x"), nx), ("y", ys, ilk_aks("y"), ny)):
        if not (bas + MOD * (n - 0.5) < son - 1e-9 and son <= bas + MOD * n + 1e-9):
            raise IsEmriHatasi(f"Dış ölçü ile grid uyuşmuyor ({ad_}): son aks {son:g} cm, grid {n:g} pano → son pano {son - bas - MOD * (n - 1):g} cm; "
                               f"kesilmiş son pano 62,75'ten büyük ve 125,5'ten küçük ya da eşit olmalı (tam yarım pano için grid'i yarım adımla yazın: {n - 0.5:g})")
        tam = bas + MOD * n
        parca = son - bas - MOD * ((n - 1) if son_pano == "son_aks" else math.floor((son - bas) / MOD + 1e-9))
        if parca >= TAM_PANOYA_TAMAMLAMA_CM - 1e-9 and son < tam - 1e-9:
            TAMAMLAMA[ad_] = (son, tam, float(dis_olcu[ad_]), float(dis_olcu[ad_]) + tam - son)
            son = tam
        sonlar[ad_] = son
    X_SON, Y_SON = sonlar["x"], sonlar["y"]
    if not TAMAMLAMA:
        return []
    f = lambda v: f"{v:g}".replace(".", ",")
    olcu = lambda i: " × ".join(f(TAMAMLAMA[a][i]) if a in TAMAMLAMA else f(float(dis_olcu[a])) for a in ("x", "y"))
    kalan = ", ".join(f"{a}: {f(TAMAMLAMA[a][0] - (TAMAMLAMA[a][1] - MOD))}" for a in ("x", "y") if a in TAMAMLAMA)
    return [f"Dış ölçü {olcu(2)} → {olcu(3)} cm: son pano ({kalan} cm) 122 ve üzeri olduğu için tam panoya (125,5) tamamlandı (D-30)"]


def tamamla_cm(v: float, yon: str) -> float:
    """D-30: tam panoya tamamlanan yönde İş Emri'nin eski son aksı ve eski dış ölçüsü yenisine eşlenir; öteki değerler aynen."""
    if yon in TAMAMLAMA:
        eski_son, yeni_son, eski_dis, yeni_dis = TAMAMLAMA[yon]
        if abs(float(v) - eski_son) < 1e-6:
            return yeni_son
        if abs(float(v) - eski_dis) < 1e-6:
            return yeni_dis
    return float(v)


def tamamla_gercek_cm(v: float, yon: str) -> float:
    """D-30: gerçek çerçevedeki (ön altta) değer; taşan veranda ve cumba `bas_cm` / `bit_cm`, dikme. Tamamlama son aksın ötesini (son aks ile
    dış yüz arası, ikisi dahil) kaydırır, öncesi aynen (eski son aks ve eski dış ölçü `tamamla_cm` gibi yenisine). Dizilim arka-solda Motor
    y'yi arka duvardan sayar, tamamlama gerçek çerçevede ön tarafa düşer: ön dış yüzden son aksa (ilk aks uzaklığı) kadarki değer aynen,
    ötekiler kayar (geometri hakemi, 29 Ekim: sol verandanın 506,5'teki ucu 507'ye giden derzin gerisinde kalıyordu)."""
    if yon not in TAMAMLAMA:
        return float(v)
    eski_son, _, eski_dis, yeni_dis = TAMAMLAMA[yon]
    if yon == "y" and AYNA_Y:
        return float(v) if float(v) <= eski_dis - eski_son + 1e-6 else float(v) + yeni_dis - eski_dis
    return float(v) + yeni_dis - eski_dis if float(v) >= eski_son - 1e-6 else float(v)


def _mm(cm: float) -> str:
    return f"{cm * 10:g}"


def katman(ad: str) -> str:
    """Kalınlık taşıyan katman adını geçerli kalınlığa çevirir (10 / 6 cm'de ad değişmez). Dış ve iç aynı kalınlıktaysa (BK-18) iç köşe
    profili `IC_KOSE_PROFIL_<mm>` olur; yoksa iki köşe aynı katmana düşer, dış ile iç köşe ayrışmaz."""
    ic_kose = f"IC_KOSE_PROFIL_{_mm(T_IC)}" if T_IC == T_DIS else f"KOSE_PROFIL_{_mm(T_IC)}"
    return {"DIS_DUVAR_100": f"DIS_DUVAR_{_mm(T_DIS)}", "IC_DUVAR_60": f"IC_DUVAR_{_mm(T_IC)}",
            "KOSE_PROFIL_100": f"KOSE_PROFIL_{_mm(T_DIS)}", "KOSE_PROFIL_60": ic_kose,
            "IC_UCLU_H_60": f"IC_UCLU_H_{_mm(T_IC)}", "DIS_UCLU_H_100": f"DIS_UCLU_H_{_mm(T_DIS)}"}.get(ad, ad)


def ilk_aks(yon: str) -> float:
    """İlk aksın dış yüzden uzaklığı (cm). Köşe 10 cm yönünde (kısa kenar) dış duvarın iç yüzü: o yöndeki çevre duvarları araya girer.
    Öteki yönde dış duvarın ekseni: o yöndeki çevre duvarları köşeden geçer (köşe parçası 5 × 10 onların). İE-17 (on montaj paftası):
    makasın oturduğu iki duvar köşeden geçer; makas x'i geçiyorsa kısa kenar x (varsayılan, PK-01), y'yi geçiyorsa y (AP-13, 16, 01)."""
    return T_DIS if yon == KISA_KENAR else T_DIS / 2.0


def izgara_basi(yon: str) -> float:
    """Pano ızgarasının başlangıcı (cm): akslar başlangıç + 62,75k. Varsayılan ilk aks (`ilk_aks`). BK-96: `izgara_x: sagdan` olan evde x
    ızgarası sağ uçtaki aksa hizalıdır; başlangıç, sağ uçtan tam pano adımlarıyla sol ilk aksın gerisine kadar geri gidilen yerdir."""
    if yon == "x" and IZGARA_X_SAGDAN and _AKS["x"] is not None:
        lo, hi = _AKS["x"][0], _AKS["x"][-1]
        return hi - MOD * math.ceil((hi - lo) / MOD - 1e-9)
    return ilk_aks(yon)


def X(i: float) -> float:
    """Düşey aks: kısa kenar x'te (varsayılan) dış duvar iç yüzünden başlar (köşe 10 cm), y'de dış duvarın ekseninden (İE-17).
    Aks tablosu varsa oradan (İE-11)."""
    if _AKS["x"] is not None:
        return _AKS["x"][int(round(i * 2))]
    v = ilk_aks("x") + MOD * i
    return v if X_SON is None else min(v, X_SON)


def Y(j: float) -> float:
    """Yatay aks: kısa kenar x'te (varsayılan) ön duvar orta eksenidir (köşe 5 cm), y'de dış duvar iç yüzünden (İE-17).
    Aks tablosu varsa oradan (İE-11)."""
    if _AKS["y"] is not None:
        return _AKS["y"][int(round(j * 2))]
    v = ilk_aks("y") + MOD * j
    return v if Y_SON is None else min(v, Y_SON)


def aks_tablosu_kur(ek_akslar, nx2: int, ny2: int, zorunlu: bool = False) -> tuple[int, int]:
    """İE-11: `ek_akslar_cm` verilince (ya da zorunluysa) yarım adım aksları + ek akslardan sıralı aks tablosu kurar.
    Dönen (nx2, ny2) tablo uzunluğudur. Tablo yokken Motor eskisi gibi formülle çalışır.
    İE-29 (AP-24): `x_yardimci` / `y_yardimci` → tabloya giren ama ana aks olmayan (çizimde aks çizgisi ve adı yok) akslar: duvar hattı
    olmayan, yalnız bir duvarın paftadaki pano eklerini veren dayanak noktaları (`dizilim.dis_pano_dayanagi`)."""
    global _AKS, _AKS_ANA, _AKS_EK
    _AKS = {"x": None, "y": None}; _AKS_ANA = {"x": None, "y": None}; _AKS_EK = {"x": [], "y": []}
    if not ek_akslar and not zorunlu:
        return nx2, ny2
    ek = ek_akslar or {}
    yeni = {}; ana = {}; ekler = {}
    for yon, n2, f in (("x", nx2, X), ("y", ny2, Y)):
        taban = [f(k / 2) for k in range(n2 + 1)]          # tablo henüz yok: formül (kesim dahil)
        lo, hi = taban[0], taban[-1]
        if yon == "x" and IZGARA_X_SAGDAN:               # BK-96: ızgara sağ uçtan 62,75 arayla; kesik parça solda (ilk aks ile ilk ızgara aksı)
            taban = sorted([hi - MOD / 2 * k for k in range(n2) if hi - MOD / 2 * k > lo + 1e-6] + [lo])
            if len(taban) != n2 + 1:
                raise IsEmriHatasi(f"izgara_x sagdan: x ızgarası {len(taban) - 1} yarım adım, grid {n2 / 2:g} pano")
        tab = list(taban)
        for v in list(ek.get(yon) or []) + list(ek.get(f"{yon}_yardimci") or []):
            v = float(v)
            if not (lo + 1e-6 < v < hi - 1e-6):
                raise IsEmriHatasi(f"Ek aks ({yon}) yapının içinde değil: {v} cm (aralık {lo:g}–{hi:g})")
            if not any(abs(v - t) < 1e-6 for t in tab):
                tab.append(v)
        yeni[yon] = sorted(tab)
        tam = [taban[k] for k in range(0, n2 + 1, 2)] + [taban[-1]]
        if yon == "x" and IZGARA_X_SAGDAN:               # BK-96: tam akslar sağ uçtan sayılır
            tam = [taban[0]] + [taban[k] for k in range(n2, -1, -2)]
        ekler[yon] = sorted({float(v) for v in (ek.get(yon) or [])
                             if not any(abs(float(v) - t) < 1e-6 for t in tam)})   # tam ızgara aksıyla çakışan ek aks o aksın adını taşır
        ana[yon] = sorted(set(tam + ekler[yon]))
    _AKS = yeni; _AKS_ANA = ana; _AKS_EK = ekler
    return len(yeni["x"]) - 1, len(yeni["y"]) - 1


def aks_durumu_sifirla() -> None:
    """Aks tablosu ve kesim durumunu temizler. `kur()` başında çağrılır: hatayla düşen bir kurulumdan sonraki çağrı eski tabloyu
    ya da kesimi görmez (`olcu_ayarla` ve `aks_tablosu_kur` kendi değerlerini sonra yeniden kurar)."""
    global _AKS, _AKS_ANA, _AKS_EK, X_SON, Y_SON, KISA_KENAR, AYNA_Y, IZGARA_X_SAGDAN
    _AKS = {"x": None, "y": None}; _AKS_ANA = {"x": None, "y": None}; _AKS_EK = {"x": [], "y": []}
    X_SON = Y_SON = None
    IZGARA_X_SAGDAN = False
    TAMAMLAMA.clear()
    AYNA_Y = False
    KISA_KENAR = "x"


def ana_akslar(yon: str):
    """Tablo modunda ana akslar (tam pano aksları + ek akslar + uç), cm; tablo yoksa None (eski çizim yolu)."""
    return None if _AKS_ANA[yon] is None else list(_AKS_ANA[yon])


def ana_aks_etiketleri(yon: str):
    """Tablo modunda ana aks adları: ızgara aksları sırayla (x: A, B, …; y: 1, 2, …), ek aks önceki ızgara aksının adı + ′
    (örn. PK-01'de 205 → "2′"); böylece ek aks numaralandırmayı kaydırmaz. Tablo yoksa None."""
    vals = ana_akslar(yon)
    if vals is None:
        return None
    out, n = [], 0
    for v in vals:
        if any(abs(v - e) < 1e-6 for e in _AKS_EK[yon]):
            out.append((out[-1] if out else "0") + "′")
        else:
            out.append(chr(ord("A") + n) if yon == "x" else str(n + 1)); n += 1
    return out


def aks_dizini(v: float, yon: str) -> int:
    """cm değerinin aks tablosundaki dizini; aks üstünde değilse hata (sessiz yuvarlama yok, K21)."""
    tab = _AKS[yon]
    for k, t in enumerate(tab):
        if abs(t - float(v)) < 1e-6:
            return k
    raise IsEmriHatasi(f"Sınır aks üstünde değil ({yon} = {v} cm); `yapi.ek_akslar_cm` ile ekleyin. Akslar: {[round(t, 2) for t in tab]}")


BIRLESIM_T = ("cektirme_u", "uclu_h")


def _birlesimleri_oku(birlesimler, tablo: bool) -> tuple[dict, set, set]:
    """D-49 madde 3 (Lokman, 4 Kasım 2026 19:59; TK-04: "5 numaralı aks ile D aksının kesiştiği iç köşenin yönünü değiştir ... C ve D aksları
    ortasındaki pano tam pano oluyor ortasına 3'lü H değil Çektirme U'su koyacaksın"): İş Emri tek tek birleşimi yazar, Motor'un kuralı orada
    uygulanmaz. `yapi.birlesimler`: [{"nokta_cm": [x, y], "kose": "x" | "y"}] iki iç duvarın L köşesinde geçen duvar (x: x boyunca uzanan,
    öteki onun yüzünde biter); [{"nokta_cm": [x, y], "t": "cektirme_u"}] bir duvarın ortasına iç duvarın T ile geldiği yer: geçen duvar orada
    bölünmez, 3'lü H yok, listede çektirme U'su (İE-27). Nokta mahallerin `konum_cm`'i gibi (aks tablosunda, Motor çerçevesinde).
    D-96 (Lokman, 14 Kasım 2026 20:46:54, 71 m²: "orada köşe direği olmayacak üçlü H olacak yanlış çizmiş mühendis"; kart 20:57:28):
    [{"nokta_cm": [x, y], "t": "uclu_h"}] iki dış ve bir iç duvarın buluştuğu köşede (dış duvarlardan biri iç duvarla aynı hatta sürer,
    öteki ona dik) köşe direği yerine 3'lü H: D-29'un niş T'si yalnız bu noktada, `dis_duvar_t_bolme` ve kapı duvarının iki ucu aranmadan.
    Yalnız yazılan noktada; genel kural değildir."""
    kose_yonu, eklemsiz_t, uclu_h = {}, set(), set()
    for b in birlesimler or []:
        if not isinstance(b, dict) or set(b) - {"nokta_cm", "kose", "t"} or ("kose" in b) == ("t" in b) \
                or not isinstance(b.get("nokta_cm"), list) or len(b["nokta_cm"]) != 2 \
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in b["nokta_cm"]) \
                or b.get("kose", "x") not in ("x", "y") or b.get("t", "cektirme_u") not in BIRLESIM_T:
            raise IsEmriHatasi(f"yapi.birlesimler: nokta_cm [x, y] ve ya kose (x | y) ya da t (cektirme_u | uclu_h) ister: {b}")
        if not tablo:
            raise IsEmriHatasi("yapi.birlesimler aks tablosu ister (`konum_cm` ya da `yapi.ek_akslar_cm`)")
        P = (aks_dizini(tamamla_cm(b["nokta_cm"][0], "x"), "x"), aks_dizini(tamamla_cm(b["nokta_cm"][1], "y"), "y"))
        if P in kose_yonu or P in eklemsiz_t or P in uclu_h:
            raise IsEmriHatasi(f"yapi.birlesimler: aynı nokta iki kez yazılmış: {b}")
        if "kose" in b:
            kose_yonu[P] = b["kose"]
        elif b["t"] == "uclu_h":
            uclu_h.add(P)
        else:
            eklemsiz_t.add(P)
    return kose_yonu, eklemsiz_t, uclu_h


def _ayna_aciklik(ac: dict) -> dict:
    """Dizilim arka-sol: İş Emri gerçek cepheleri yazar; Motor y'de aynalı kurar → ön ↔ arka çevrilir.
    Menteşe çevrilmez: kapı varyantı (`kapi_varyanti`) çizim anında, `_aynala_y` sonrası gerçek çerçevede, gerçek normalle hesaplanır;
    İş Emri'nin menteşesi de gerçek çerçevededir (geometri hakemi, 13.10.2026: takas menteşeyi ters çiziyordu)."""
    a = dict(ac)
    for k in ("duvar", "duvar_ucu"):                       # İE-17: kapının ortak duvar ucu da gerçek cephe adıyla yazılır
        if a.get(k) in ("on", "arka"):
            a[k] = "arka" if a[k] == "on" else "on"
    return a


@dataclass
class Mahal:
    ad: str
    tur: str
    rects: list
    acik: bool = False
    cells: set = field(default_factory=set)
    poly: Optional[Polygon] = None
    alan_m2: float = 0.0
    ek: list = field(default_factory=list)   # İE-29: mahalin gövde dışındaki net alan parçaları (kubbenin içi); `poly` gövdenin içinde kalır


@dataclass
class Acilim:
    tur: str                         # pencere | ic_kapi | dis_kapi | gecis
    olcu: str
    genislik: float
    yukseklik: Optional[float]
    mahal: Optional[str] = None
    arasi: Optional[tuple] = None
    mentese: Optional[str] = None
    disari_normal: Optional[str] = None
    icine_normal: Optional[str] = None
    varyant: Optional[str] = None
    alan_kime: Optional[str] = None  # geçiş boşluğunun alanı hangi mahale yazılır
    dograma: Optional[str] = None    # İE-11: None | "alıcıya ait"
    kayma: float = 0.0               # İE-11: boşluk merkezinin pano merkezinden kayması (+a yönünde, cm); 0 → ortada (eski)
    mentese_is_emri: Optional[str] = None   # İE-11: İş Emri'nin yazdığı menteşe (yoksa None); `kapi: mantik` kuralı bununla karşılaştırır
    pano_is_emri: Optional[int] = None      # İE-11: İş Emri'nin yazdığı pano dizini (yoksa None)
    kapi_yeri: Optional[str] = None         # İE-17: İş Emri'nin bu kapıya yazdığı yer ("mentese_ucu" | "ortada"); yoksa `dizilim.kapi_yeri`
    acilis: Optional[str] = None            # D-31 madde 11: pencerenin açılışı; None (ölçünün bloğu) | "surgulu" (görünüşte sürgülü kanat)
    bolmeler: Optional[tuple] = None        # İE-29: açıklığın kendi bölmeleri (İş Emri'nde; veri tabanındakini ezer), görünüşte soldan sağa
    kapi_turu: Optional[str] = None         # D-52: dış kapının türü; None (çelik kapı) | "pvc_cam" (beyaz, komple cam PVC kapı)
    karolaj: Optional[str] = None           # BK-143 (D-250): pencerenin karolajı; None | "fransiz" (görünüşte her bölme çıtalarla camlara bölünür)


@dataclass
class Pano:
    duvar: "Duvar"
    a0: float
    a1: float
    acilim: Optional[Acilim] = None
    # D-46 (İE-28; Lokman 4 Kasım 2026 04:35, "Paftadan, ev ev"): karkaslı kaplama duvar panosu. İş Emri'nin `dizilim.karkasli_panolar`
    # satırından; içinde derz ve H yok, birden çok açıklık taşıyabilir (`acilim` ilki, `ek_acilimlar` ötekiler; her birinin kayması pano
    # ortasına göre). Anahtarsız İş Emri'nde hep False ve boş
    karkasli: bool = False
    ek_acilimlar: list = field(default_factory=list)

    @property
    def boy(self) -> float:
        return round(self.a1 - self.a0, 6)

    @property
    def aciklar(self) -> list:
        """Panonun bütün açıklıkları, duvar boyunca sırayla (standart panoda en çok bir: `acilim`)."""
        return ([self.acilim] if self.acilim else []) + list(self.ek_acilimlar)

    def bosluk(self, ac: Acilim) -> tuple:
        """Açıklığın duvar boyunca aralığı (a0, a1; cm). `gap()` ile aynı formül."""
        s = (self.boy - ac.genislik) / 2.0
        sl, sr = s + ac.kayma, s - ac.kayma
        return self.a0 + sl, self.a1 - sr

    def bosluk_dortgeni(self, ac: Acilim) -> tuple:
        b0, b1 = self.bosluk(ac)
        d = self.duvar
        return (b0, d.c - d.h, b1, d.c + d.h) if d.yon == "x" else (d.c - d.h, b0, d.c + d.h, b1)

    def gaps(self) -> list:
        """Bütün açıklıkların boşluk dörtgenleri (standart panoda `[gap()]` ya da boş)."""
        if not self.ek_acilimlar:
            return [self.gap()] if self.acilim else []
        return [self.bosluk_dortgeni(ac) for ac in self.aciklar]

    def rect(self) -> tuple:
        d = self.duvar
        if d.yon == "x":
            return (self.a0, d.c - d.h, self.a1, d.c + d.h)
        return (d.c - d.h, self.a0, d.c + d.h, self.a1)

    def rects(self) -> list:
        if self.ek_acilimlar:                                   # D-46: birden çok açıklıklı karkaslı pano; açıklıkların arası dolu
            d, kes, cik = self.duvar, [self.a0], []
            for b0, b1 in sorted(self.bosluk(ac) for ac in self.aciklar):
                kes += [b0, b1]
            kes.append(self.a1)
            for u, v in zip(kes[::2], kes[1::2]):
                cik.append((u, d.c - d.h, v, d.c + d.h) if d.yon == "x" else (d.c - d.h, u, d.c + d.h, v))
            return cik
        if not self.acilim:
            return [self.rect()]
        if self.acilim.tur == "kubbe":                      # İE-29: kubbenin boşluğu panonun tamamı; kubbenin üç panosu `Plan.kubbeler`'de
            return []
        w = self.acilim.genislik
        s = (self.boy - w) / 2.0
        sl, sr = s + self.acilim.kayma, s - self.acilim.kayma      # kayma 0 → eski formül bit bit (a1 − s)
        d = self.duvar
        if d.yon == "x":
            return [(self.a0, d.c - d.h, self.a0 + sl, d.c + d.h), (self.a1 - sr, d.c - d.h, self.a1, d.c + d.h)]
        return [(d.c - d.h, self.a0, d.c + d.h, self.a0 + sl), (d.c - d.h, self.a1 - sr, d.c + d.h, self.a1)]

    def gap(self) -> Optional[tuple]:
        if not self.acilim:
            return None
        w = self.acilim.genislik
        s = (self.boy - w) / 2.0
        sl, sr = s + self.acilim.kayma, s - self.acilim.kayma
        d = self.duvar
        if d.yon == "x":
            return (self.a0 + sl, d.c - d.h, self.a1 - sr, d.c + d.h)
        return (d.c - d.h, self.a0 + sl, d.c + d.h, self.a1 - sr)


@dataclass
class Duvar:
    id: int
    yon: str                         # 'x' yatay duvar, 'y' düşey duvar
    hat: int                         # aks indeksi (yarım pano birimi)
    c: float                         # orta eksen (cm)
    h: float                         # yarım kalınlık
    tur: str                         # 'dis' | 'ic'
    cevre: bool                      # gövdesi aks dışında duran dış düşey duvar
    govde_yonu: int                  # +1 gövde aksın +x tarafında, -1 -x, 0 eksende
    n0: int
    n1: int
    edges: list = field(default_factory=list)
    p0: float = 0.0
    p1: float = 0.0
    panolar: list = field(default_factory=list)
    uc_notu: dict = field(default_factory=dict)
    yukseklik: float | None = None   # İE-29 (AP-12): yarım duvar (`duvarli_sinirlar[].yukseklik_cm`); None: bina yüksekliği

    @property
    def a0(self) -> float:
        return X(self.n0 / 2) if self.yon == "x" else Y(self.n0 / 2)

    @property
    def a1(self) -> float:
        return X(self.n1 / 2) if self.yon == "x" else Y(self.n1 / 2)


@dataclass
class Kose:
    rect: tuple
    tur: str                         # 'dis' | 'ic'


@dataclass
class HBaglanti:
    x: float
    y: float
    rot: float
    tur: str = "ic"                  # İE-11: "ic" (60) | "dis" (dış duvardaki T; 100×60)


@dataclass
class Plan:
    nx: float
    ny: float
    W: float
    H: float
    mahaller: dict
    duvarlar: list
    koseler: list
    h_baglantilar: list
    dikmeler: list                   # veranda dikmeleri: (x0,y0,x1,y1)
    acik_kenarlar: list
    acik_sinir_cizgileri: list
    uyarilar: list
    is_emri: dict
    arti_birlesimler: list = field(default_factory=list)   # BK-14: dört kollu birleşim noktaları (x, y; cm); profili kitapta yok, liste uyarır
    dis_verandalar: list = field(default_factory=list)     # BK-14: gövdeden taşan verandalar (İş Emri `verandalar`; `_dis_verandalar`)
    girintili: bool = False                                 # İE-24: İş Emri'nde `girintiler` var (gövde dikdörtgen değil; `govde_cokgeni`)
    kose_kolonlari: list = field(default_factory=list)     # D-38: açık mahalin iki açık kenarının birleştiği köşeye Motor'un koyduğu dikmeler
    kubbeler: list = field(default_factory=list)           # İE-29: kubbeler (`_kubbeler`; gerçek çerçevede plan geometrisi)
    tek_ozel_pano: list = field(default_factory=list)      # D-92: kuralın yeniden dizdiği aralıklar ({duvar, once, sonra}; anahtarsız boş)
    dik_duvar_pencere: list = field(default_factory=list)  # D-121: makasa dik duvarda ortalanan pencereler ({duvar, once, sonra}; anahtarsız boş)
    ucu_bos_duvarlar: list = field(default_factory=list)   # D-167: ucu boşta iç duvarların duvar no'ları (`ucu_bos_duvarlar` girişi)
    ic_duvar_dis_ucu: list = field(default_factory=list)   # D-108: iç duvarın dış duvar ucunda yeniden dizilen aralıklar ({duvar, once, sonra})
    kirissiz_sinirlar: list = field(default_factory=list)  # D-298: kirişsiz duvarsız sınırın çizgileri (`acik_sinir_cizgileri`'nden; anahtarsız boş)

    @property
    def panolar(self) -> list:
        return [p for d in self.duvarlar for p in d.panolar]

    def footprint(self):
        rects = [box(*r) for p in self.panolar for r in p.rects()] + [box(*k.rect) for k in self.koseler]
        gaps = [box(*g) for p in self.panolar for g in p.gaps()]
        return unary_union(rects + gaps)


def _cells_of_rect(rect):
    x0, y0, x1, y1 = rect
    for v in (x0, y0, x1, y1):
        if abs(v * 2 - round(v * 2)) > 1e-9:
            raise IsEmriHatasi(f"Mahal koordinatı yarım pano adımında değil: {rect}")
    if x1 <= x0 or y1 <= y0:
        raise IsEmriHatasi(f"Geçersiz mahal dikdörtgeni: {rect}")
    return {(u, v) for u in range(int(round(x0 * 2)), int(round(x1 * 2))) for v in range(int(round(y0 * 2)), int(round(y1 * 2)))}


def kur(is_emri: dict) -> Plan:
    """İş Emri → Plan. Hatayla düşerse modül durumu (aks tablosu, kesim, kalınlık) varsayılana döner: `kur()` dışından
    `X()/Y()/T_DIS` okuyan kod (`cikarici`) yarım kalmış kurulumun değerlerini görmez."""
    if (is_emri.get("cati") or {}).get("makas_yeri") is not None:   # BK-163 (D-273): tanınmayan değer sessizce yok sayılmaz (K21)
        from . import makas_yeri
        makas_yeri.anahtar(is_emri)
    if (is_emri.get("cati") or {}).get("genis_pencere_makasi") is not None:   # BK-169 (D-289): beşikte de sessizce yok sayılmaz (K21)
        from . import cati_prefabrik
        cati_prefabrik.genis_pencere_makasi(is_emri)
    try:
        return _kur(is_emri)
    except BaseException:
        aks_durumu_sifirla(); kalinlik_ayarla(10.0, 6.0); lento_ayarla({})
        raise


def oda_zinciri_noktalari(plan, cephe: str) -> list:
    """BK-145 (D-252): kat planının `cephe` kenarındaki oda ölçü zincirinin noktaları (cm, kenar boyunca): dış yüz, o cepheye ulaşan her
    duvarın ekseni, öteki dış yüz. Duvar cepheye ulaşır: ucu cephedeki dış duvarın içinde ya da yüzündedir (uç ≤ 2 × dış duvar).
    Kenardaki dış duvarların kendi eksenleri nokta değildir (zincir dış yüzden dış yüze). Parçaların toplamı genel ölçüdür."""
    yon = "y" if cephe == "on" else "x"                      # zinciri bölen duvarların yönü: öne ulaşan düşey, sola ulaşan yatay duvar
    boy = plan.W if cephe == "on" else plan.H
    ic = sorted({round(d.c, 4) for d in plan.duvarlar
                 if d.yon == yon and 2 * T_DIS < d.c < boy - 2 * T_DIS and min(d.p0, d.p1) <= 2 * T_DIS})
    return [0.0] + ic + [float(boy)]


def vadili_veranda(is_emri: dict, coklu_hata: bool = True) -> dict:
    """BK-140 (D-244; Lokman, 17 Aralık 2026 11:00:56 UTC: "cumbalar her zaman ana çatı ile birleşir yani vadi oluşur"; 11:01:14 UTC, ana
    çatıdan kopuk veranda çatısına: "böyle bir şey yok bunu kim üretiyorsa sil"): beşik ana çatının SAÇAK duvarındaki taşan verandanın
    beşiği (`verandalar[].cati.tip: besik` ya da yazılmamış) ayrı küçük çatı değildir; ana çatının cumbasıdır, iki vadiyle ana çatıya girer.
    İş Emri'nin eşdeğerini döndürür: ana çatı `besik_cumba`, `cumbalar` [{cephe, veranda}], verandada `cati.tip: cumba` (onaylı 52 m² ve
    55 m² evin yolu, PC-38 eki). Kalkan duvarındaki veranda beşiği (90 m² ev, M-02), tek eğim ve teras paneli aynen. Değişecek bir şey yoksa
    aynı nesne döner; varsa kopya (girdi değişmez). İki kez çağırmak sonucu değiştirmez. Verandanın yazdığı eğim ya da saçak ana çatınınkinden
    farklıysa açık hata (K21: cumbada eğim, saçak ve topuk ana çatınındır). Evde başka taşan veranda da varsa açık hata: o birleşimin onaylı
    örneği yok; kopuk beşik çizilmez, kural uydurulmaz. `coklu_hata=False` yalnız kat planını kuran `_kur` içindir: plan kurulur, çatıyı
    çizen ya da sayan her çıktı (çizim, liste, 3D, rehber) hatayı verir."""
    ana = is_emri.get("cati") or {}
    vs = is_emri.get("verandalar")
    if ana.get("tip", "besik") != "besik" or not isinstance(vs, list):
        return is_emri
    mahya_y = ana.get("makas_ekseni", "x") == "x"                       # makaslar x'i geçiyorsa mahya y boyunca: saçak duvarları sol ve sağ
    sacak_cepheleri = ("sol", "sag") if mahya_y else ("on", "arka")
    secilen = [i for i, v in enumerate(vs) if isinstance(v, dict) and v.get("cephe") in sacak_cepheleri
               and isinstance(v.get("cati") or {}, dict) and (v.get("cati") or {}).get("tip", "besik") == "besik"]
    if not secilen:
        return is_emri
    if len(vs) > 1 and not coklu_hata:                                  # kat planı kurulur (`_kur`); çatıyı çizen her çıktı aşağıdaki hatayı verir
        return is_emri
    if len(vs) > 1:                                                     # K21: öteki verandayla birlikte cumbanın onaylı örneği ve kuralı yok; kopuk beşik de çizilmez
        adlar = ", ".join(str(vs[i].get("ad", vs[i].get("nis"))) for i in secilen)
        raise IsEmriHatasi(f"Veranda {adlar}: saçak duvarındaki veranda beşiği ana çatının cumbasıdır (vadiyle girer; D-244); evde başka "
                           f"taşan veranda da var ({len(vs)} veranda), bu birleşimin kuralı yok. Verandaya tek eğimli çatı yazın ya da Lokman'a sorun")
    import copy
    ie = copy.deepcopy(is_emri)
    c = ie.setdefault("cati", {})
    cumbalar = []
    for i in secilen:
        v = ie["verandalar"][i]
        ad = v.get("ad", v.get("nis"))
        vc = v.get("cati") or {}
        for alan, varsayilan in (("egim_yuzde", None), ("sacak_cm", 30)):
            if alan in vc and abs(float(vc[alan]) - float(ana.get(alan, vc[alan] if varsayilan is None else varsayilan))) > 1e-9:
                raise IsEmriHatasi(f"Veranda {ad}: saçak duvarındaki veranda beşiği ana çatının cumbasıdır (vadiyle girer; D-244); {alan} ana "
                                   f"çatınınki olur ({vc[alan]:g} yazılmış, ana çatıda {ana.get(alan, varsayilan)})")
        v["cati"] = {"tip": "cumba"}
        cumbalar.append({"cephe": v.get("cephe"), "veranda": ad})
    c["tip"] = "besik_cumba"
    c["cumbalar"] = cumbalar
    return ie


def _kur(is_emri: dict) -> Plan:
    global AYNA_Y
    is_emri = vadili_veranda(is_emri, coklu_hata=False)    # BK-140 (D-244): saçak duvarındaki veranda beşiği ana çatının cumbası
    aks_durumu_sifirla()                                   # önceki (hatalı bitmiş) kurulumun tablosu ve kesimi sızmasın
    yapi = is_emri["yapi"]
    _k = yapi.get("duvar_kalinligi_cm") or {}
    kalinlik_ayarla(float(_k.get("dis", 10.0)), float(_k.get("ic", 6.0)))
    if yapi.get("sistem", "prefabrik") != "prefabrik":
        raise IsEmriHatasi("v1 yalnız prefabrik sistemi destekler")
    _hy = float(yapi.get("duvar_yuksekligi_cm", 250))
    if not any(abs(_hy - h) < 1e-9 for h in PANO_YUKSEKLIKLERI_CM):   # K21: sessizce 2500 koduna düşmez
        raise IsEmriHatasi(f"Prefabrik pano yüksekliği {_hy:g} cm tanımlı değil; yalnız 250 / 280 / 300 cm (Lokman 13.10.2026)")
    lento_ayarla(yapi)                                     # BK-23 (D-55): `yapi.lento_cm` yoksa üst kot 200 (eski yol)
    _fc = is_emri["yapi"].get("fugali_cepheler")   # BK-143 (D-250): görünüşte fugalı cepheler; kural yalnız onaylı yükseklikte (K21)
    if _fc is not None:
        if not isinstance(_fc, list) or not _fc or len(set(_fc)) != len(_fc) or any(c not in CEPHE_ADLARI for c in _fc):
            raise IsEmriHatasi(f"yapi.fugali_cepheler {' | '.join(CEPHE_ADLARI)} adlarının listesi olur: {_fc}")
        _fh = float(is_emri["yapi"].get("duvar_yuksekligi_cm", 250))
        if abs(_fh - float(GORUNUS_FUGASI["fuga"]["duvar_yuksekligi_cm"])) > 1e-6:
            raise IsEmriHatasi(f"yapi.fugali_cepheler: fuga dizilimi yalnız {GORUNUS_FUGASI['fuga']['duvar_yuksekligi_cm']} cm duvarda "
                               f"onaylı (kurallar/prefabrik/gorunus_fugasi.json); {_fh:g} cm için kural yok")
    if (is_emri.get("cikti") or {}).get("plan_olcusu") not in (None, "en_boy"):   # BK-23 madde 3: K21, bilinmeyen değer sessizce yutulmaz
        raise IsEmriHatasi(f"cikti.plan_olcusu yalnız en_boy olabilir: {is_emri['cikti']['plan_olcusu']!r}")
    _oz = (is_emri.get("cikti") or {}).get("oda_olcu_zinciri")   # BK-145 (D-252): kat planında oda ölçüleri dıştan; yalnız onaylı durumda (K21)
    if _oz is not None:
        if not isinstance(_oz, list) or not _oz or len(set(_oz)) != len(_oz) or any(c not in ODA_OLCU_ZINCIRI["cepheler"] for c in _oz):
            raise IsEmriHatasi(f"cikti.oda_olcu_zinciri {' | '.join(ODA_OLCU_ZINCIRI['cepheler'])} adlarının listesi olur: {_oz}")
        if (is_emri.get("cikti") or {}).get("plan_olcusu") != ODA_OLCU_ZINCIRI["plan_olcusu"]:
            raise IsEmriHatasi("cikti.oda_olcu_zinciri yalnız cikti.plan_olcusu: en_boy ile onaylı (kurallar/prefabrik/oda_olcu_zinciri.json)")
    if any((is_emri.get("cikti") or {}).get(k) is not None for k in ("tefris", "mutfak", "mobilya")):   # İE-54 (D-295, D-296, D-297): tefriş; yalnız onaylı odalar (K21)
        from . import tefris as _TF
        _TF.istenen(is_emri)
        _TF.mobilya(is_emri)
    if int(yapi.get("kat_sayisi", 1)) != 1:
        raise IsEmriHatasi("v1 yalnız tek kat destekler")
    global KISA_KENAR
    if yapi.get("kisa_kenar", "x") not in ("x", "y"):
        raise IsEmriHatasi(f"kisa_kenar bilinmiyor: {yapi.get('kisa_kenar')} (x | y; köşe 10 cm o yönde)")
    KISA_KENAR = yapi.get("kisa_kenar", "x")
    makas_ekseni = (is_emri.get("cati") or {}).get("makas_ekseni", "x")   # İE-17 (on montaj paftası): köşe makasın oturduğu duvarlarda
    # İE-17 PR-2 (AP-15 paftası, 1 Kasım 2026): makas x'i geçtiği hâlde ön ve arka duvar köşeden geçiyor; kuralın istisnası yalnız İş Emri
    # açıkça "köşe paftadan" diyorsa çizilir (`yapi.kose_kaynagi: pafta`), uyarıyla. Yazılmamışsa birleşim eskisi gibi hata (K21)
    kose_kaynagi = yapi.get("kose_kaynagi")
    if kose_kaynagi not in (None, "pafta"):
        raise IsEmriHatasi(f"kose_kaynagi bilinmiyor: {kose_kaynagi} (yalnız \"pafta\": köşe montaj paftasından, makas kuralının istisnası)")
    if KISA_KENAR == "y" and makas_ekseni != "y" and kose_kaynagi != "pafta":
        raise IsEmriHatasi(f"kisa_kenar: y yalnız makas y'yi geçerken (cati.makas_ekseni: y); makas_ekseni {makas_ekseni} "
                           f"(paftada böyleyse yapi.kose_kaynagi: pafta)")
    if yapi.get("ozel_pano") and any(abs(float(v)) > 1e-9 for v in yapi["ozel_pano"].values()):
        raise IsEmriHatasi("v1 özel pano (ruhsat ölçüsü) desteklemiyor")
    nx, ny = float(yapi["grid"]["x_pano"]), float(yapi["grid"]["y_pano"])
    nx2, ny2 = int(round(nx * 2)), int(round(ny * 2))
    if abs(nx2 - nx * 2) > 1e-9 or abs(ny2 - ny * 2) > 1e-9 or nx < 2 or ny < 2:
        raise IsEmriHatasi("Grid yarım pano adımında ve en az 2×2 olmalı")
    tamamlama_uyarisi = olcu_ayarla(yapi.get("dis_olcu_cm"), nx, ny, (yapi.get("dizilim") or {}).get("son_pano", "kosu"))
    # İE-11: dizilim başlangıcı ve aks tablosu
    dizilim = yapi.get("dizilim") or {}
    _yanlis = sorted(set(dizilim) - DIZILIM_ANAHTARLARI)        # İE-17 (K21): bilinmeyen ya da bir düzey kayık anahtar sessizce yutulmaz
    if _yanlis:
        raise IsEmriHatasi(f"dizilim'de bilinmeyen anahtar: {', '.join(_yanlis)} ({' | '.join(sorted(DIZILIM_ANAHTARLARI))})")
    _yanlis = sorted(DIZILIM_ANAHTARLARI & set(yapi))
    if _yanlis:
        raise IsEmriHatasi(f"{', '.join(_yanlis)} yapi.dizilim altında yazılır, yapi altında okunmaz")
    baslangic = dizilim.get("baslangic", "on-sol")
    if baslangic not in ("on-sol", "arka-sol"):
        raise IsEmriHatasi(f"dizilim.baslangic bilinmiyor: {baslangic} (on-sol | arka-sol)")
    ayna_y = baslangic == "arka-sol"
    global IZGARA_X_SAGDAN
    izgara_x = dizilim.get("izgara_x", "soldan")            # BK-96: sol yan veranda gövdede; gövdenin panoları sağ dış duvardan
    if izgara_x not in ("soldan", "sagdan"):
        raise IsEmriHatasi(f"dizilim.izgara_x bilinmiyor: {izgara_x} (soldan | sagdan)")
    if izgara_x == "sagdan" and dizilim.get("hiza") != "izgara":
        raise IsEmriHatasi("dizilim.izgara_x: sagdan yalnız hiza: izgara ile yazılır")
    IZGARA_X_SAGDAN = izgara_x == "sagdan"
    if IZGARA_X_SAGDAN:                                       # BK-96 (geometri hakemi): kesik parça solda; D-30 tamamlaması ve konum_pano
        if "x" in TAMAMLAMA:                                  # sağ uca göre kurulu, bu kipte kural yok (K21)
            raise IsEmriHatasi("dizilim.izgara_x: sagdan ile x'te D-30 tamamlaması yok (kesik parça solda; kural sorulmadı)")
        if X_SON is not None:
            kosu = X_SON - ilk_aks("x")
            sol = kosu - MOD * math.floor(kosu / MOD + 1e-9)
            if sol >= TAM_PANOYA_TAMAMLAMA_CM - 1e-9:
                raise IsEmriHatasi(f"dizilim.izgara_x: sagdan: soldaki kesik parça {sol:g} cm; 122 ve üzeri parçanın tamamlanması bu "
                                   "kipte yok (D-30; kural sorulmadı)")
        if any("konum_pano" in m for m in is_emri["mahaller"]):
            raise IsEmriHatasi("dizilim.izgara_x: sagdan yalnız konum_cm ile yazılır (konum_pano soldan sayılır)")
    AYNA_Y = ayna_y                                           # D-30: gerçek çerçevedeki veranda ve cumba ucu (`tamamla_gercek_cm`)
    hiza = dizilim.get("hiza", "kosu")                     # İE-11: "kosu" (koşu başından 125,5; eski) | "izgara" (ızgara akslarına hizalı)
    if hiza not in ("kosu", "izgara", "tam_izgara"):        # İE-17: "tam_izgara" (ekler yalnız tam akslarda, iç duvar T'de bölünmez; AP paftaları)
        raise IsEmriHatasi(f"dizilim.hiza bilinmiyor: {hiza} (kosu | izgara | tam_izgara)")
    dis_t_bolme = bool(dizilim.get("dis_duvar_t_bolme", False))   # İE-11: dış duvar iç T'de bölünür, oraya dış üçlü H
    konum_cm_var = any("konum_cm" in m for m in is_emri["mahaller"]) or bool(is_emri.get("girintiler")) \
        or any(isinstance(s, dict) and s.get("parca_cm") for s in is_emri.get("acik_sinirlar", [])) \
        or any(isinstance(s, dict) and s.get("parca_cm") for s in is_emri.get("duvarli_sinirlar") or []) \
        or bool(is_emri.get("ucu_bos_duvarlar"))   # girinti, sınır parçası ve ucu boşta iç duvar cm
    nx2, ny2 = aks_tablosu_kur(yapi.get("ek_akslar_cm"), nx2, ny2, zorunlu=ayna_y or konum_cm_var or IZGARA_X_SAGDAN)
    tablo = _AKS["x"] is not None
    grid_nx, grid_ny = nx, ny                                 # İş Emri ızgarası (Plan.nx/ny, pafta yazısı, bayi görseli): ek akslarla değişmez
    if tablo:
        nx, ny = nx2 / 2.0, ny2 / 2.0                         # son aks dizini (tablo); hücre sayısı nx2 × ny2
        W, H = X(nx) + ilk_aks("x"), Y(ny) + ilk_aks("y")
    else:
        W, H = (MOD * nx + 2.0 * ilk_aks("x"), MOD * ny + 2.0 * ilk_aks("y")) if X_SON is None else (X_SON + ilk_aks("x"), Y_SON + ilk_aks("y"))
    dis_v_konum = yapi.get("dis_dusey_duvar", "aks_disinda")   # 'aks_disinda' (v1.4.3 son örnek) | 'eksende' (eski 6×8); kısa kenar y'de yatay dış duvar (İE-17)
    if dis_v_konum not in ("aks_disinda", "eksende", "cevre_aks_disinda"):   # İE-11: 'cevre_aks_disinda' → yalnız çevre duvarı aks dışında,
        raise IsEmriHatasi(f"dis_dusey_duvar bilinmiyor: {dis_v_konum} (aks_disinda | eksende | cevre_aks_disinda)")   # veranda duvarı aksa ortalı (PK-01)
    pencere_dizilimi = dizilim.get("pencere", "pano")         # İE-11: "pano" (İş Emri dizini / orta aday; eski) | "oda_ortasi"
    kapi_kurali = dizilim.get("kapi", "is_emri")            # İE-11: "is_emri" (menteşe İş Emri'nden, kapı panoda ortada; eski) | "mantik"
    if pencere_dizilimi not in ("pano", "oda_ortasi"):
        raise IsEmriHatasi(f"dizilim.pencere bilinmiyor: {pencere_dizilimi} (pano | oda_ortasi)")
    if kapi_kurali not in ("is_emri", "mantik"):
        raise IsEmriHatasi(f"dizilim.kapi bilinmiyor: {kapi_kurali} (is_emri | mantik)")
    kapi_yeri = dizilim.get("kapi_yeri", "mentese_ucu")    # İE-17: `kapi: mantik`ta oda kapısı "mentese_ucu" (11,5 yaslı; PK-01 paftası) | "ortada"
    if kapi_yeri not in ("mentese_ucu", "ortada"):          # (AP-13, AP-16 paftaları: kapı panoda ortada, menteşe yine kapı mantığından)
        raise IsEmriHatasi(f"dizilim.kapi_yeri bilinmiyor: {kapi_yeri} (mentese_ucu | ortada)")
    if kapi_kurali != "mantik" and ("kapi_yeri" in dizilim or any("kapi_yeri" in a for a in is_emri.get("acikliklar", []))):
        raise IsEmriHatasi("kapi_yeri yalnız dizilim.kapi: mantik ile yazılır (kapı mantığı olmadan kapı panoda ortadadır)")
    kose_kurali = dizilim.get("kose", "eski")               # İE-11: "eski" (gövdesi aks dışındaki V uzar) | "oda" (kollar arasında kapalı oda → V uzar)
    if kose_kurali not in ("eski", "oda"):
        raise IsEmriHatasi(f"dizilim.kose bilinmiyor: {kose_kurali} (eski | oda)")
    # İE-29 (AP-24 paftası, montaj planı): `kose_uzayan` [{x, y (Motor çerçevesinde, arkadan), uzayan: x | y}] → o L köşesinde köşe kuralı
    # yerine paftadaki: uzayan duvar ötekinin eksenine kadar gider, öteki uzayanın yüzünde biter (holün yatak odası 2'ye bakan duvarı köşeden
    # geçer, salonun iç duvarı onun yüzünde biter; kuralın verdiği 3 cm'lik pano yok). Köşeye düşmeyen giriş sessizce yutulmaz (K21).
    kose_uzayan: dict = {}
    for k_ in dizilim.get("kose_uzayan") or []:
        if not isinstance(k_, dict) or set(k_) != {"x", "y", "uzayan"} or k_.get("uzayan") not in ("x", "y"):
            raise IsEmriHatasi(f"dizilim.kose_uzayan girişi {{\"x\", \"y\" (aks, Motor çerçevesinde), \"uzayan\": x | y}} olmalı: {k_}")
        kose_uzayan[(round(float(k_["x"]), 4), round(float(k_["y"]), 4))] = k_["uzayan"]
    kose_uzayan_kullanilan: set = set()
    son_pano = dizilim.get("son_pano", "kosu")             # İE-17: "kosu" (koşu başından 125,5; kalan son parça) | "son_aks" (kesilmiş son pano
    if son_pano not in ("kosu", "son_aks"):                 # ızgaranın sondan bir önceki aksından başlar, gerekirse önünde yarım pano; montaj paftası)
        raise IsEmriHatasi(f"dizilim.son_pano bilinmiyor: {son_pano} (kosu | son_aks)")
    genis_pencere = dizilim.get("genis_pencere", "komsu")   # İE-17 PR-2: panodan geniş pencere "komsu" (BK-13: komşu tam panoyla 251; yoksa hata) |
    genis_pencere_eki = []                                   # BK-116: [{"yon": "x" | "y", "eksen_cm": duvarın ekseni, "ek_cm": ek}] (Motor çerçevesinde)
    for ge in dizilim.get("genis_pencere_eki") or []:
        if not isinstance(ge, dict) or set(ge) != {"yon", "eksen_cm", "ek_cm"} or ge["yon"] not in ("x", "y") \
                or not all(isinstance(ge[k], (int, float)) and not isinstance(ge[k], bool) for k in ("eksen_cm", "ek_cm")):
            raise IsEmriHatasi(f"dizilim.genis_pencere_eki satırı yon (x | y), eksen_cm ve ek_cm ister: {ge}")
        genis_pencere_eki.append((ge["yon"], float(ge["eksen_cm"]), float(ge["ek_cm"])))
    if genis_pencere_eki and genis_pencere != "oda_ortasi":
        raise IsEmriHatasi("dizilim.genis_pencere_eki yalnız genis_pencere: oda_ortasi ile yazılır")
    if genis_pencere not in ("komsu", "yarim_pano", "oda_ortasi"):   # "yarim_pano" (komşu yoksa odanın duvar parçası 62,75 + pencereli + 62,75;
        raise IsEmriHatasi(f"dizilim.genis_pencere bilinmiyor: {genis_pencere} (komsu | yarim_pano | oda_ortasi)")   # AP-09) | "oda_ortasi" (D-46, AP-11)
    karkasli_satirlar = _karkasli_satirlari(dizilim.get("karkasli_panolar"))   # D-46: doğrulama burada, uygulama planın sonunda
    tek_ozel_pano = dizilim.get("tek_ozel_pano")           # D-92: None (eski yol) | "dizilim_sonu"; uygulama planın son hâlinde
    dik_duvar_pencere = dizilim.get("dik_duvar_pencere")   # D-121: None (eski yol) | "tam_orta"; uygulama planın son hâlinde
    if dik_duvar_pencere is not None and dik_duvar_pencere not in DIK_DUVAR_PENCERE_DEGERLERI:   # K21
        raise IsEmriHatasi(f"dizilim.dik_duvar_pencere bilinmiyor: {dik_duvar_pencere!r} ({' | '.join(DIK_DUVAR_PENCERE_DEGERLERI)})")
    if tek_ozel_pano is not None and tek_ozel_pano not in TEK_OZEL_PANO_YERLERI:   # K21: bilinmeyen değer sessizce yutulmaz
        raise IsEmriHatasi(f"dizilim.tek_ozel_pano bilinmiyor: {tek_ozel_pano!r} ({' | '.join(TEK_OZEL_PANO_YERLERI)}; kalan özel panonun yeri)")
    # D-34 madde 5 (TK-03; Lokman 30 Ekim 2026 15:33, PC-29): dış duvarın panoları bir aralıkta ızgara yerine bir iç duvarın aksına dayanır
    # (yatak odası 2'nin ön ve arka duvarı banyo duvarının aksına, 780,6). Aralıkta ekler aks ± 125,5k ve aralığın iki ucu; aralığın dışı ızgarada.
    # Aks ve uçlar aks tablosunda (K21); x aksı x boyunca uzanan dış duvarlara, y aksı (Motor çerçevesinde, arkadan) y boyuncakilere.
    # İE-29 (AP-12 paftası): isteğe bağlı `duvar_cm` → yalnız o hattaki duvar (y dayanağında duvarın x'i, x dayanağında y'si; aks tablosunda).
    # AP-12: sağ dış duvar kiler hizasında ızgaraya döner, sol dış duvar dönmez (kilerin iki T'si arasında tek pano).
    # BK-23 madde 2 (D-55; Lokman, 5 Kasım 2026 11:10, TK-05: "öndeki 120/120 pencereyi tam ortala yani sağına ve soluna 62,75 pano koy"):
    # isteğe bağlı `cephe` (on | arka x aksında, sol | sag y aksında; gerçek çerçevede) dayanağı yalnız o cephedeki dış duvara uygular;
    # yazılmamışsa aralıktaki bütün dış duvarlara (D-34, TK-03 aynen).
    dayanaklar: dict[str, list] = {"x": [], "y": []}
    dayanak_hatti: dict = {}
    for dy in dizilim.get("dis_pano_dayanagi") or []:
        yon_ = [k for k in ("x", "y") if k in dy] if isinstance(dy, dict) else []
        cephe_ = dy.get("cephe") if isinstance(dy, dict) else None
        if len(yon_) != 1 or set(dy) - {"x", "y", "aralik_cm", "ic_duvarlar", "cephe", "duvar_cm"} or not isinstance(dy.get("aralik_cm"), list) \
                or len(dy["aralik_cm"]) != 2 or not isinstance(dy.get("ic_duvarlar", False), bool) \
                or cephe_ not in ((None, "on", "arka") if yon_ == ["x"] else (None, "sol", "sag")):
            raise IsEmriHatasi(f"dizilim.dis_pano_dayanagi bir aks (x ya da y), iki uçlu aralik_cm, isteğe bağlı ic_duvarlar (true | false), "
                               f"isteğe bağlı cephe (x aksında on | arka, y aksında sol | sag) ve isteğe bağlı duvar_cm ister: {dy}")
        if cephe_ is not None and dy.get("ic_duvarlar", False):   # K21: cephe yalnız dış duvarı seçer; iç duvarlar sessizce düşmesin
            raise IsEmriHatasi(f"dizilim.dis_pano_dayanagi: cephe ile ic_duvarlar birlikte yazılmaz (cephe yalnız o cephedeki dış duvara): {dy}")
        if "duvar_cm" in dy:
            dayanak_hatti[(yon_[0], len(dayanaklar[yon_[0]]))] = aks_dizini(float(dy["duvar_cm"]), "x" if yon_[0] == "y" else "y")
        if not tablo:
            raise IsEmriHatasi("dizilim.dis_pano_dayanagi aks tablosu ister (`yapi.ek_akslar_cm`)")
        aks_, (lo_, hi_) = float(dy[yon_[0]]), sorted(float(v) for v in dy["aralik_cm"])
        for v in (aks_, lo_, hi_):
            aks_dizini(v, yon_[0])
        if not lo_ < hi_ or not lo_ <= aks_ <= hi_:
            raise IsEmriHatasi(f"dizilim.dis_pano_dayanagi: aks {aks_:g} aralığın ({lo_:g}–{hi_:g}) dışında ya da aralık boş")
        if ayna_y and cephe_ in ("on", "arka"):               # arka-sol: Motor y'yi arkadan sayar, cephe adı açıklıktaki gibi çevrilir
            cephe_ = "arka" if cephe_ == "on" else "on"
        normal_ = {"on": "-y", "arka": "+y", "sol": "-x", "sag": "+x", None: None}[cephe_]
        dayanaklar[yon_[0]].append((lo_, hi_, aks_, bool(dy.get("ic_duvarlar", False)), normal_))
    dayanak_duvari: set = set()
    kose_yonu, eklemsiz_t, uclu_h_nokta = _birlesimleri_oku(yapi.get("birlesimler"), tablo)   # D-49 madde 3, D-96
    birlesim_kullanildi: set = set()
    eklemsiz_yer: dict = {}                                 # D-49 madde 3: nokta → (geçen duvar, T ile gelen duvar)
    uyarilar = list(tamamlama_uyarisi)                    # D-30: tam panoya tamamlama söylenir
    if KISA_KENAR == "x" and makas_ekseni == "y":
        uyarilar.append("Makas y'yi geçiyor ama kisa_kenar x: montaj paftalarında köşe makasın oturduğu duvarlardadır; "
                        "pano ızgarası iki yönde 5 cm kayık olabilir, kisa_kenar: y doğrulanmalı")
    if KISA_KENAR == "y" and makas_ekseni != "y":
        uyarilar.append(f"Köşe paftadan (yapi.kose_kaynagi: pafta): makas {makas_ekseni}'i geçiyor ama ön ve arka duvar köşeden geçiyor; "
                        "İE-17 köşe kuralının istisnası (AP-15)")

    # ---------------- mahaller
    mahaller: dict[str, Mahal] = {}
    cell_owner: dict[tuple, str] = {}
    for m in is_emri["mahaller"]:
        ad = m["ad"]
        if ad in mahaller:
            raise IsEmriHatasi(f"Mahal adı tekrar ediyor: {ad}")
        if "konum_cm" in m:                                   # İE-11: cm sınırlar (akslar; dış yüzlerden)
            rects = [[aks_dizini(tamamla_cm(r[0], "x"), "x") / 2, aks_dizini(tamamla_cm(r[1], "y"), "y") / 2,
                      aks_dizini(tamamla_cm(r[2], "x"), "x") / 2, aks_dizini(tamamla_cm(r[3], "y"), "y") / 2] for r in m["konum_cm"]]
        elif tablo:                                           # pano birimi → cm → tablo dizini
            rects = []
            for r in m["konum_pano"]:
                cm = [ilk_aks("x") + MOD * float(r[0]), ilk_aks("y") + MOD * float(r[1]), ilk_aks("x") + MOD * float(r[2]), ilk_aks("y") + MOD * float(r[3])]
                # ölçüye kesimde yalnız ızgaranın SON aksı (r = nx / ny) kesilmiş yere eşlenir; grid dışı değer kırpılmaz, aks_dizini hata verir (K21)
                for i, (son, n) in ((0, (X_SON, grid_nx)), (2, (X_SON, grid_nx)), (1, (Y_SON, grid_ny)), (3, (Y_SON, grid_ny))):
                    if son is not None and abs(float(r[i]) - n) < 1e-9: cm[i] = son
                rects.append([aks_dizini(cm[0], "x") / 2, aks_dizini(cm[1], "y") / 2, aks_dizini(cm[2], "x") / 2, aks_dizini(cm[3], "y") / 2])
        else:
            rects = [list(map(float, r)) for r in m["konum_pano"]]
        mh = Mahal(ad=ad, tur=m["tur"], rects=rects, acik=(m["tur"] in ACIK_MAHAL_TURLERI))
        for rect in mh.rects:
            for cell in _cells_of_rect(rect):
                u, v = cell
                if not (0 <= u < nx2 and 0 <= v < ny2):
                    raise IsEmriHatasi(f"{ad} grid dışına taşıyor: {rect}")
                if cell in cell_owner:
                    raise IsEmriHatasi(f"{ad} ile {cell_owner[cell]} çakışıyor (hücre {u/2},{v/2})")
                cell_owner[cell] = ad
                mh.cells.add(cell)
        mahaller[ad] = mh
    # TK-03 (girintili gövde; Lokman'ın 87 m² paftası, 30 Ekim): `girintiler` ızgaranın bina dışında kalan dikdörtgenleridir (cm, `konum_cm`
    # gibi akslarda ve aynı çerçevede). Hücreleri hiçbir mahalin değildir: komşu oda duvarı dış duvardır (köşeye gömülü verandanın duvarı gibi),
    # girinti kenarında profil ve alan yoktur. Dış ölçü kutusu ve ızgara değişmez
    dis_hucreler: set = set()
    for r in is_emri.get("girintiler", []):
        if len(r) != 4:
            raise IsEmriHatasi(f"Girinti [x0, y0, x1, y1] (cm) olmalı: {r}")
        rect = [aks_dizini(tamamla_cm(r[0], "x"), "x") / 2, aks_dizini(tamamla_cm(r[1], "y"), "y") / 2,
                aks_dizini(tamamla_cm(r[2], "x"), "x") / 2, aks_dizini(tamamla_cm(r[3], "y"), "y") / 2]
        for cell in _cells_of_rect(rect):
            u, v = cell
            if not (0 <= u < nx2 and 0 <= v < ny2):
                raise IsEmriHatasi(f"Girinti grid dışına taşıyor: {r}")
            if cell in cell_owner or cell in dis_hucreler:
                raise IsEmriHatasi(f"Girinti {r} {cell_owner.get(cell, 'başka bir girinti')} ile çakışıyor (hücre {u/2},{v/2})")
            dis_hucreler.add(cell)
    eksik = [(u / 2, v / 2) for u in range(nx2) for v in range(ny2) if (u, v) not in cell_owner and (u, v) not in dis_hucreler]
    if eksik:
        raise IsEmriHatasi(f"Grid tamamen mahallere bölünmemiş; boş hücreler: {eksik[:8]}")
    if dis_hucreler:                                          # girinti gövdenin dış kenarından girer; gövde tek parça kalır (geometri hakemi,
        def _parcalar(hucreler: set) -> list[set]:              # 31 Ekim: iç avlu ve kopuk gövde sessizce en büyük parçaya iniyordu)
            kalan, out = set(hucreler), []
            while kalan:
                yigin = [kalan.pop()]; p_ = set(yigin)
                while yigin:
                    u, v = yigin.pop()
                    for q in ((u + 1, v), (u - 1, v), (u, v + 1), (u, v - 1)):
                        if q in kalan:
                            kalan.discard(q); p_.add(q); yigin.append(q)
                out.append(p_)
            return out
        for p_ in _parcalar(dis_hucreler):
            if not any(u in (0, nx2 - 1) or v in (0, ny2 - 1) for u, v in p_):
                u, v = min(p_)
                raise IsEmriHatasi(f"Girinti gövdenin dış kenarına değmiyor (iç avlu, hücre {u / 2},{v / 2}): girinti dış kenardan girer")
        if len(_parcalar(set(cell_owner))) > 1:
            raise IsEmriHatasi("Girintiler gövdeyi birden çok parçaya bölüyor: gövde tek parça olmalı")

    acik_ciftler, strip_sahibi, acik_parcalar = set(), {}, {}
    kirissiz: dict = {}                                       # D-298: çift → [[None (bütün sınır) | acik_parcalar girdisi, çizgi sayısı]]
    for s in is_emri.get("acik_sinirlar", []):
        a, b = (s["arasi"] if isinstance(s, dict) else s)
        strip_sahibi[frozenset((a, b))] = (s.get("serit", a) if isinstance(s, dict) else a)
        for n in (a, b):
            if n not in mahaller:
                raise IsEmriHatasi(f"Açık sınırda bilinmeyen mahal: {n}")
        parca = s.get("parca_cm") if isinstance(s, dict) else None
        # D-298 (Lokman, 2 Ocak 2027 10:18 UTC, 75 m² ev: "buraya profil koymana gerek yok mesafe kısa"): `"kiris": false` yazan duvarsız
        # sınıra kiriş gelmez (liste, omega, ön onay çizimi, rehber, tavan kirişinin desteği). Anahtarsız sınır eskisi gibi kirişli
        if isinstance(s, dict) and "kiris" in s:
            if s["kiris"] is not False:
                raise IsEmriHatasi(f"Açık sınır {a}–{b}: kiris yalnız false olabilir ({s['kiris']!r}); kirişli sınıra anahtar yazılmaz")
            if any(mahaller[n].acik or mahaller[n].tur in ACIK_MAHAL_TURLERI for n in (a, b)):
                raise IsEmriHatasi(f"Açık sınır {a}–{b}: kiris: false yalnız iki kapalı oda arasında yazılır (açık mahalin kirişi ayrı kural)")
            kirissiz.setdefault(frozenset((a, b)), []).append([None, 0])
        if not parca:
            acik_ciftler.add(frozenset((a, b)))
            continue
        # D-34 (Lokman, 30 Ekim 2026 14:45, TK-03 merdiven ağzı "Burası yok"): sınırın yalnız bir parçası duvarsız. `parca_cm` bir hat ve
        # üstünde bir aralık (Motor çerçevesinde, `konum_cm` gibi): {"y": 359.75, "x": [548.5, 650.4]}; uçlar aks üstünde (K21)
        hat_yon = [k for k in ("x", "y") if not isinstance(parca.get(k), list)]
        if sorted(parca) != ["x", "y"] or len(hat_yon) != 1:
            raise IsEmriHatasi(f"Açık sınır {a}–{b}: parca_cm bir hat ve bir aralık ister (ör. {{'y': 359.75, 'x': [548.5, 650.4]}}): {parca}")
        hy = hat_yon[0]; by = "x" if hy == "y" else "y"
        lo, hi = sorted(aks_dizini(v, by) for v in parca[by])
        acik_parcalar.setdefault(frozenset((a, b)), []).append(["x" if hy == "y" else "y", aks_dizini(parca[hy], hy), lo, hi, 0])
        if "kiris" in s:
            kirissiz[frozenset((a, b))][-1][0] = acik_parcalar[frozenset((a, b))][-1]

    # İE-29 (AP-12 paftası, 4 Kasım 2026): açık mahalin duvarlı kenarı. Açık mahal (veranda) dışarıya ya da başka açık mahale duvarsız
    # açılır; paftada duvar varsa `duvarli_sinirlar` o sınırı dış duvar yapar: {"arasi": [açık mahal, öteki açık mahal | "__DIS__"],
    # "parca_cm": isteğe bağlı, `acik_sinirlar`'daki gibi bir hat ve aralık (Motor çerçevesinde; uçlar aks üstünde)}. AP-12: verandanın sol
    # duvarı (120/120 pencereli) ve açık verandayla arasındaki duvar (kapılı). Yazılan parçanın tamamı o iki mahalin duvarsız sınırında olmalı.
    # `yukseklik_cm` (isteğe bağlı, parca_cm ile): yarım duvar (AP-12 paftası: verandanın önü "Yarım Duvar h:80"); duvar dış duvardır,
    # panoları dış duvarınki gibi dizilir, yüksekliği planda yazılır ve görünüşte o kadar çizilir. Bina yüksekliğinden alçak olur.
    # İE-29 (AP-23 paftası, 4 Kasım 2026): ikiz evin ortak duvarı. Paftada iki dairenin arasındaki duvar 10'luk, panoları dış duvarınki
    # gibi (dış pano, 10'luk köşe); iki yanı kapalı mahal. `ortak_duvarlar` [[mahal, mahal], ...]: iki kapalı mahalin sınırı iç duvar
    # yerine dış duvar olur. İki yanı içeride olduğundan görünüşte çizilmez (dışarı yönü yok); ona gelen iç duvar yüzünde biter, ortak
    # duvarı kesen iç duvar orada bölünür (ortak duvar geçer; paftada salonların ön duvarı ortak duvarın iki yüzünde biter).
    ortak_ciftler: set = set()
    for s in is_emri.get("ortak_duvarlar") or []:
        if not isinstance(s, list) or len(s) != 2 or s[0] == s[1]:
            raise IsEmriHatasi(f"ortak_duvarlar girişi iki ayrı mahal adı olur ([mahal, mahal]): {s}")
        for n in s:
            if n not in mahaller:
                raise IsEmriHatasi(f"Ortak duvarda bilinmeyen mahal: {n}")
            if mahaller[n].acik:
                raise IsEmriHatasi(f"Ortak duvar iki kapalı mahalin arasındadır; {n} açık mahal: {s}")
        if frozenset(s) in acik_ciftler or frozenset(s) in acik_parcalar:
            raise IsEmriHatasi(f"Ortak duvar açık sınırda olmaz: {s}")
        ortak_ciftler.add(frozenset(s))

    duvarli_parcalar: dict = {}
    yarim_kenar: dict = {}
    for s in is_emri.get("duvarli_sinirlar") or []:
        if not isinstance(s, dict) or sorted(set(s) - {"parca_cm", "yukseklik_cm"}) != ["arasi"] or len(s["arasi"]) != 2:
            raise IsEmriHatasi(f"duvarli_sinirlar girişi {{\"arasi\": [mahal, mahal | {OUT}], \"parca_cm\": isteğe bağlı, \"yukseklik_cm\": "
                               f"isteğe bağlı}} olur: {s}")
        yuk = s.get("yukseklik_cm")
        if yuk is not None and (s.get("parca_cm") is None or not 0 < float(yuk) < float(yapi.get("duvar_yuksekligi_cm", 250))):
            raise IsEmriHatasi(f"duvarli_sinirlar: yarım duvarın yüksekliği (`yukseklik_cm`) parca_cm ile yazılır ve bina yüksekliğinden alçak "
                               f"olur: {s}")
        a, b = s["arasi"]
        for n in (a, b):
            if n != OUT and n not in mahaller:
                raise IsEmriHatasi(f"Duvarlı sınırda bilinmeyen mahal: {n}")
        if not any(n != OUT and mahaller[n].acik for n in (a, b)) or any(n != OUT and not mahaller[n].acik for n in (a, b)):
            raise IsEmriHatasi(f"Duvarlı sınır açık mahalin kenarıdır (iki açık mahal ya da açık mahal ile dışarı): {a}–{b}")
        parca = s.get("parca_cm")
        if parca is None:
            duvarli_parcalar.setdefault(frozenset((a, b)), []).append(None)
            continue
        hat_yon = [k for k in ("x", "y") if not isinstance(parca.get(k), list)]
        if sorted(parca) != ["x", "y"] or len(hat_yon) != 1:
            raise IsEmriHatasi(f"Duvarlı sınır {a}–{b}: parca_cm bir hat ve bir aralık ister (ör. {{'x': 10, 'y': [1260, 1583.25]}}): {parca}")
        hy = hat_yon[0]; by = "x" if hy == "y" else "y"
        lo, hi = sorted(aks_dizini(v, by) for v in parca[by])
        duvarli_parcalar.setdefault(frozenset((a, b)), []).append(["x" if hy == "y" else "y", aks_dizini(parca[hy], hy), lo, hi, 0,
                                                                   None if yuk is None else float(yuk)])

    def duvarli(yon, hat, k, a, b):
        for p in duvarli_parcalar.get(frozenset((a, b)), []):
            if p is None:
                return True
            if p[0] == yon and p[1] == hat and p[2] <= k < p[3]:
                p[4] += 1
                if p[5] is not None:
                    yarim_kenar[(yon, hat, k)] = p[5]
                return True
        return False

    def owner(u, v):
        return cell_owner.get((u, v), OUT) if (0 <= u < nx2 and 0 <= v < ny2) else OUT   # girinti hücresi bina dışı

    def is_out(name):
        return name == OUT or mahaller[name].acik

    def sinif(a, b):
        if a == b:
            return None
        if a == OUT or b == OUT:
            m = mahaller[b] if a == OUT else mahaller[a]
            return "acik_profil" if m.acik else "dis"
        ma, mb = mahaller[a], mahaller[b]
        if ma.acik and mb.acik:
            return "acik_sinir"
        if ma.acik or mb.acik:
            return "dis"
        if frozenset((a, b)) in acik_ciftler:
            return "acik_sinir"
        if frozenset((a, b)) in ortak_ciftler:                 # İE-29 (AP-23): ikiz evin ortak duvarı
            return "dis"
        return "ic"

    def parca_acik(yon, hat, k, a, b):
        for p in acik_parcalar.get(frozenset((a, b)), []):
            if p[0] == yon and p[1] == hat and p[2] <= k < p[3]:
                p[4] += 1
                return True
        return False

    # Ucu boşta iç duvar (Lokman, 28 Kasım 2026 10:55 UTC, disk arşivi 52 m² ve 58 m² paftaları: "yarım pano ekle"): bir duvardan dik
    # çıkan, öteki ucu serbest iç duvar. Motor duvarı mahal sınırından kurar; bu duvar tek mahalin içindedir, sınırı yoktur.
    # `ucu_bos_duvarlar` [{"x": hat, "y": [bağlı uç, serbest uç]} | {"y": hat, "x": [...]}] (Motor çerçevesinde, cm): hat ve bağlı uç aks
    # üstünde (bağlı uç bir duvarın aksı), serbest uç panonun fiziksel ucu (aks üstünde olmak zorunda değil). Duvar iç duvardır (T_IC),
    # hücre kenarları bağlı uçtan serbest uca en yakın, onu aşmayan aksa kadar; aynı hatta bir iç duvar sürüyorsa onunla tek koşu olur.
    ucu_bos: list = []
    ucu_bos_kenar: list = []
    if is_emri.get("ucu_bos_duvarlar") and hiza == "tam_izgara":   # K21: tam ızgarada iç duvar T'de bölünmez; ucu boşta duvarla kuralı yok
        raise IsEmriHatasi("ucu_bos_duvarlar dizilim.hiza: tam_izgara ile yazılmaz (kural yok, D-167)")
    for s in is_emri.get("ucu_bos_duvarlar") or []:
        hat_yon = [k for k in ("x", "y") if isinstance(s, dict) and k in s and not isinstance(s[k], list)]
        if not isinstance(s, dict) or sorted(s) != ["x", "y"] or len(hat_yon) != 1 \
                or not isinstance(s["y" if hat_yon[0] == "x" else "x"], list) or len(s["y" if hat_yon[0] == "x" else "x"]) != 2:
            raise IsEmriHatasi(f"ucu_bos_duvarlar girişi bir hat ve [bağlı uç, serbest uç] ister (ör. {{\"x\": 381.5, \"y\": [198.25, 261]}}): {s}")
        hy = hat_yon[0]; by = "x" if hy == "y" else "y"
        hat_ = aks_dizini(s[hy], hy)
        bagli, serbest = float(s[by][0]), float(s[by][1])
        kb = aks_dizini(bagli, by)
        yon_ = 1 if serbest > bagli else -1
        n_son = len(_AKS[by]) - 1
        kf = kb
        while 0 <= kf + yon_ <= n_son and (_AKS[by][kf + yon_] - serbest) * yon_ <= 1e-6:
            kf += yon_
        if kf == kb:
            raise IsEmriHatasi(f"ucu_bos_duvarlar: serbest uç bağlı uçtan sonraki aksa ulaşmıyor (en az yarım hücre): {s}")
        for k in range(min(kb, kf), max(kb, kf)):
            u, v = (hat_, k) if hy == "x" else (k, hat_)
            a_ = owner(u - 1, v) if hy == "x" else owner(u, v - 1)
            b_ = owner(u, v)
            if a_ != b_ or a_ == OUT or mahaller[a_].acik:
                raise IsEmriHatasi(f"ucu_bos_duvarlar: duvar tek kapalı mahalin içinde olmalı ({a_} | {b_}, hücre {k}): {s}")
            ucu_bos_kenar.append(("y" if hy == "x" else "x", hat_, k, a_, a_, "ic"))
        ucu_bos.append(("y" if hy == "x" else "x", hat_, kb, kf, serbest, s))

    edges = []
    for u in range(0, nx2 + 1):
        for v in range(0, ny2):
            a, b = owner(u - 1, v), owner(u, v); s = sinif(a, b)
            if s == "ic" and parca_acik("y", u, v, a, b): s = "acik_sinir"
            if s in ("acik_profil", "acik_sinir") and duvarli("y", u, v, a, b): s = "dis"
            if s: edges.append(("y", u, v, a, b, s))
    for v in range(0, ny2 + 1):
        for u in range(0, nx2):
            a, b = owner(u, v - 1), owner(u, v); s = sinif(a, b)
            if s == "ic" and parca_acik("x", v, u, a, b): s = "acik_sinir"
            if s in ("acik_profil", "acik_sinir") and duvarli("x", v, u, a, b): s = "dis"
            if s: edges.append(("x", v, u, a, b, s))
    edges += ucu_bos_kenar
    for pair, ps in acik_parcalar.items():
        for p in ps:
            if p[4] != p[3] - p[2]:
                raise IsEmriHatasi(f"Açık sınır {'–'.join(sorted(pair))}: parca_cm aralığının bir kısmı iki mahalin arasındaki iç duvarda değil")
    for pair, ps in duvarli_parcalar.items():
        for p in ps:
            if p is not None and p[4] != p[3] - p[2]:
                raise IsEmriHatasi(f"Duvarlı sınır {'–'.join(sorted(pair))}: parca_cm aralığının bir kısmı iki mahalin duvarsız sınırında değil")
        if None in ps and not any(e[5] == "dis" and frozenset((e[3], e[4])) == pair for e in edges):
            raise IsEmriHatasi(f"Duvarlı sınır {'–'.join(sorted(pair))}: iki mahalin duvarsız sınırı yok")
    for pair in ortak_ciftler:
        if not any(frozenset((e[3], e[4])) == pair for e in edges):
            raise IsEmriHatasi(f"Ortak duvar {'–'.join(sorted(pair))}: iki mahal komşu değil")

    # ---------------- duvar koşuları
    duvarlar: list[Duvar] = []
    acik_kenarlar, acik_sinir_edges = [], []
    by_line: dict = {}
    for e in edges:
        yon, hat, k, a, b, s = e
        if s == "acik_profil":
            if yon == "y":
                x = 0.0 if hat == 0 else (W if hat == nx2 else X(hat / 2))
                acik_kenarlar.append((x, Y(k / 2), x, Y((k + 1) / 2), yon, hat, a, b))
            else:
                y = 0.0 if hat == 0 else (H if hat == ny2 else Y(hat / 2))
                acik_kenarlar.append((X(k / 2), y, X((k + 1) / 2), y, yon, hat, a, b))
            continue
        if s == "acik_sinir":
            acik_sinir_edges.append(e); continue
        by_line.setdefault((yon, hat, s, yarim_kenar.get((yon, hat, k), 0.0)), []).append((k, a, b))   # yarım duvar ayrı koşu
    wid = 0
    for (yon, hat, s, yuk), lst in sorted(by_line.items()):
        lst.sort()
        runs, cur = [], [lst[0]]
        for item in lst[1:]:
            if item[0] == cur[-1][0] + 1: cur.append(item)
            else: runs.append(cur); cur = [item]
        runs.append(cur)
        for run in runs:
            h = T_DIS / 2 if s == "dis" else T_IC / 2
            cevre, govde = False, 0
            ax = X(hat / 2) if yon == "y" else Y(hat / 2)
            c = ax
            if s == "dis" and (yon == "y") == (KISA_KENAR == "x"):    # aksı iç yüzde olan yönün dış duvarı (varsayılan düşey; İE-17 y'de yatay)
                # dış taraf hangi yanda? (neg = -x / -y tarafı a, pos = +x / +y tarafı b)
                son = nx2 if yon == "y" else ny2
                neg_out = all(is_out(a) for k, a, b in run); pos_out = all(is_out(b) for k, a, b in run)
                if hat == 0: neg_out, pos_out = True, False
                if hat == son: neg_out, pos_out = False, True
                if dis_v_konum == "aks_disinda" or hat in (0, son):
                    if neg_out and not pos_out: c, cevre, govde = ax - h, True, -1
                    elif pos_out and not neg_out: c, cevre, govde = ax + h, True, +1
                    else:
                        uyarilar.append(f"{'Düşey' if yon == 'y' else 'Yatay'} dış duvar {hat/2}: dış taraf belirsiz, eksene ortalandı")
            d = Duvar(id=wid, yon=yon, hat=hat, c=c, h=h, tur=s, cevre=cevre, govde_yonu=govde, n0=run[0][0], n1=run[-1][0] + 1,
                      edges=[(k, a, b) for k, a, b in run], yukseklik=yuk or None)
            d.p0, d.p1 = d.a0, d.a1
            duvarlar.append(d); wid += 1

    # ---------------- dört kollu (+) birleşim (BK-14; yalnız yeni anahtarlı İş Emri'nde ve iki iç duvar arasında): iki iç duvar aynı noktadan
    # geçiyorsa ve orada hiçbir duvar bitmiyorsa kısa olan (cm, bölünmeden önceki boyuyla; eşitse düşey) o noktada bölünür; uçları aşağıdaki
    # T kuralıyla geçen duvarın yüzünde biter. Önceden iki duvar da geçiyordu, birleşim karesi iki kez doluyordu (doğrulama "Duvar çakışması");
    # + birleşimi olan İş Emri çizilemiyordu (TK-01). Kararlar bölmeden önce bütün noktalar için verilir: sonuç tarama sırasına ve ek akslara
    # bağlı değil (geometri hakemi, 27 Ekim). Dış duvarın + yaptığı plan (çapraz iki veranda) eskisi gibi doğrulamada kalır
    arti_noktalari = []
    if yeni_anahtar_var(is_emri):
        uclar = {((d.n0, d.hat) if d.yon == "x" else (d.hat, d.n0)) for d in duvarlar} | \
                {((d.n1, d.hat) if d.yon == "x" else (d.hat, d.n1)) for d in duvarlar}
        kesim: dict[int, list] = {}
        for dx in (d for d in duvarlar if d.yon == "x" and d.tur == "ic"):
            for dy in (d for d in duvarlar if d.yon == "y" and d.tur == "ic"):
                P = (dy.hat, dx.hat)
                if dx.n0 < dy.hat < dx.n1 and dy.n0 < dx.hat < dy.n1 and P not in uclar:
                    bol, gecen = (dx, dy) if (dx.a1 - dx.a0) < (dy.a1 - dy.a0) - 1e-6 else (dy, dx)   # uzun geçer; eşitse düşey bölünür
                    kesim.setdefault(bol.id, []).append((P[0] if bol.yon == "x" else P[1], P, gecen.id, False))
        # İE-29 (AP-23): ortak duvarı kesen iç duvar orada bölünür, ortak duvar geçer; iki ucu onun yüzünde biter (iki T, dört kollu değil)
        for o in (d for d in duvarlar if d.tur == "dis" and any(frozenset((a, b)) in ortak_ciftler for _k, a, b in d.edges)):
            for d in (d for d in duvarlar if d.tur == "ic" and d.yon != o.yon):
                P = (o.hat, d.hat) if o.yon == "y" else (d.hat, o.hat)
                if d.n0 < o.hat < d.n1 and o.n0 < d.hat < o.n1 and P not in uclar:
                    kesim.setdefault(d.id, []).append((o.hat, P, o.id, True))
        for bol in list(duvarlar):
            for k, P, gecen_id, ortak_ in sorted(kesim.get(bol.id, [])):
                yeni = Duvar(id=wid, yon=bol.yon, hat=bol.hat, c=bol.c, h=bol.h, tur=bol.tur, cevre=bol.cevre, govde_yonu=bol.govde_yonu,
                             n0=k, n1=bol.n1, edges=[e for e in bol.edges if e[0] >= k], yukseklik=bol.yukseklik)
                bol.edges = [e for e in bol.edges if e[0] < k]; bol.n1 = k
                bol.p0, bol.p1 = bol.a0, bol.a1; yeni.p0, yeni.p1 = yeni.a0, yeni.a1
                duvarlar.append(yeni); wid += 1
                if not ortak_:
                    arti_noktalari.append((X(P[0] / 2), Y(P[1] / 2)))
                    uyarilar.append(f"Aks noktası {P}: dört kollu birleşim; duvar {bol.id} o noktada bölündü ({bol.id}, {yeni.id}), uçları "
                                    f"geçen duvarın ({gecen_id}) yüzünde; birleşim profili kural kitabında yok")
                bol = yeni

    # ---------------- birleşimler (nokta tabanlı)
    def pt_of_end(d, uc):
        n = d.n0 if uc == 0 else d.n1
        return (n, d.hat) if d.yon == "x" else (d.hat, n)

    ends_at, through_at = {}, {}
    for d in duvarlar:
        for uc in (0, 1):
            ends_at.setdefault(pt_of_end(d, uc), []).append((d, uc))
        for n in range(d.n0 + 1, d.n1):
            P = (n, d.hat) if d.yon == "x" else (d.hat, n)
            through_at.setdefault(P, []).append(d)

    def stop_at_face(d, uc, o):
        if uc == 0: d.p0 = o.c + o.h
        else:       d.p1 = o.c - o.h

    koseler, h_bag = [], []

    def L_kose(Hw, H_uc, Vw, V_uc, tur):
        H_side = +1 if H_uc == 0 else -1          # H duvarı köşenin hangi tarafında uzanıyor
        V_side = +1 if V_uc == 0 else -1
        if KISA_KENAR == "x":
            v_extender = (Vw.govde_yonu != 0 and H_side != Vw.govde_yonu)
        else:                                     # İE-17: köşe 10 cm y'de, x ↔ y aynası: gövdesi aks dışındaki H uzar
            v_extender = not (Hw.govde_yonu != 0 and V_side != Hw.govde_yonu)
        if kose_kurali == "oda":                  # İE-11 (PK-01 paftası): kollar arasında kapalı oda varsa V uzar, köşe parçası odanın dışında
            u, v = Vw.hat, Hw.hat
            kapali = not is_out(owner(u if H_side > 0 else u - 1, v if V_side > 0 else v - 1))
            # İE-17 (kısa kenar y, yedi montaj paftası): dış köşede H uzar (42 köşenin 39'u, verandanın iç köşesi dahil); iç köşede kural aynı
            v_extender = kapali if (KISA_KENAR == "x" or tur == "ic") else False
        if tur == "ic" and (P_ := (Vw.hat, Hw.hat)) in kose_yonu:    # D-49 madde 3: İş Emri bu iç köşede geçen duvarı yazmış
            v_extender = kose_yonu[P_] == "y"; birlesim_kullanildi.add(P_)
        anahtar_ = (round(Vw.c, 4), round(Hw.c, 4))
        if anahtar_ in kose_uzayan:                # İE-29: köşe paftadan (`dizilim.kose_uzayan`)
            v_extender = kose_uzayan[anahtar_] == "y"
            kose_uzayan_kullanilan.add(anahtar_)
        if (Hw.yukseklik is None) != (Vw.yukseklik is None):
            # İE-29 (AP-12 paftası, montaj ve kaynaklı profil planı): yarım duvarın köşesinde iki duvar da köşenin yüzünde biter, köşe parçası
            # tam kare (paftada K ve L kaynaklı profilleri, 10 × 10); yarım duvarın panoları öteki duvarın iç yüzünden (10 ve 507'de)
            if H_uc == 0: Hw.p0 = Vw.c + Vw.h
            else:         Hw.p1 = Vw.c - Vw.h
            if V_uc == 0: Vw.p0 = Hw.c + Hw.h
            else:         Vw.p1 = Hw.c - Hw.h
            koseler.append(Kose((Vw.c - Vw.h, Hw.c - Hw.h, Vw.c + Vw.h, Hw.c + Hw.h), tur))
            Hw.uc_notu[H_uc] = f"L→{Vw.id} (yarım duvar köşesi)"; Vw.uc_notu[V_uc] = f"L→{Hw.id} (yarım duvar köşesi)"
            return
        if v_extender:
            # V uzatan: V, H'nin orta eksenine kadar; H, V'nin yüzünde (aks) biter; köşe parçası V şeridinde
            if V_uc == 0: Vw.p0 = Hw.c
            else:         Vw.p1 = Hw.c
            if H_uc == 0: Hw.p0 = Vw.c + Vw.h
            else:         Hw.p1 = Vw.c - Vw.h
            ys = (Hw.c - Hw.h, Hw.c) if V_uc == 0 else (Hw.c, Hw.c + Hw.h)
            koseler.append(Kose((Vw.c - Vw.h, ys[0], Vw.c + Vw.h, ys[1]), tur))
        else:
            # H uzatan: H, V'nin orta eksenine kadar; V, H'nin yüzünde biter; köşe parçası H şeridinde
            if H_uc == 0: Hw.p0 = Vw.c
            else:         Hw.p1 = Vw.c
            if V_uc == 0: Vw.p0 = Hw.c + Hw.h
            else:         Vw.p1 = Hw.c - Hw.h
            xs = (Vw.c - Vw.h, Vw.c) if H_uc == 0 else (Vw.c, Vw.c + Vw.h)
            koseler.append(Kose((xs[0], Hw.c - Hw.h, xs[1], Hw.c + Hw.h), tur))
        Hw.uc_notu[H_uc] = f"L→{Vw.id}"; Vw.uc_notu[V_uc] = f"L→{Hw.id}"

    Hs = lambda lst: [(d, uc) for d, uc in lst if d.yon == "x"]
    Vs = lambda lst: [(d, uc) for d, uc in lst if d.yon == "y"]

    def _nis_t(ends):
        """İki dış ve bir iç duvar ucu; dışlardan biri iç duvarla aynı hatta ve aynı eksende karşılıklı (hat sürüyor), öteki ona dik:
        ((hat dışı), (iç), (dik)). Eksenler ayrıysa (`dis_dusey_duvar` aks dışında) niş T'si yok, köşe parçası kalır (geometri hakemi)."""
        ext = [(d, uc) for d, uc in ends if d.tur == "dis"]; ic = [(d, uc) for d, uc in ends if d.tur == "ic"]
        if len(ends) != 3 or len(ext) != 2 or len(ic) != 1:
            return None
        hat = [(e, ue) for e, ue in ext if e.yon == ic[0][0].yon and e.hat == ic[0][0].hat and abs(e.c - ic[0][0].c) < 1e-6 and ue != ic[0][1]]
        dik = [(e, ue) for e, ue in ext if e.yon != ic[0][0].yon]
        return (hat[0], ic[0], dik[0]) if len(hat) == 1 and len(dik) == 1 else None
    # D-29: giriş nişinin kapı duvarı iki ucunda da böyle T yapar (yan duvarlar içeride sürer); verandanın iç köşesi (PK-01 paftası: kapı
    # duvarının öteki ucu serbest) köşe parçasıyla kalır
    # D-104 (Lokman, 15 Kasım 2026 07:32:42 ve 07:47:55): üçlü H yalnız aynı hatta süren iç duvar dış duvarla aynı kalınlıktaysa (100'lük);
    # standart H'da 100'lükten 60'lığa geçiş parçası yok, 60'lık iç duvarlı evde orada köşe direği kalır (niş T'si kurulmaz)
    ayni_kalinlik = abs(T_IC - T_DIS) < 1e-9
    nis_t = {P: m for P in ends_at if dis_t_bolme and ayni_kalinlik and not through_at.get(P) and (m := _nis_t(ends_at[P]))}
    nis_t = {P: m for P, m in nis_t.items() if sum(1 for q in nis_t.values() if q[2][0] is m[2][0]) == 2}
    if uclu_h_nokta and not ayni_kalinlik:       # D-104: yazılan üçlü H da yalnız aynı kalınlıkta (K21: sessizce köşe direğine dönmez)
        yazilan = ", ".join(f"({_AKS['x'][i]:g}, {_AKS['y'][j]:g})" for i, j in sorted(uclu_h_nokta))
        raise IsEmriHatasi(f"yapi.birlesimler: üçlü H yalnız iç duvar dış duvarla aynı kalınlıktaysa kurulur (iç {_mm(T_IC)}, dış "
                           f"{_mm(T_DIS)} mm; 100'lükten 60'lığa geçen H yok, orada köşe direği kalır; D-104): {yazilan}")
    for P in uclu_h_nokta:                        # D-96: İş Emri'nin yazdığı köşede köşe direği yerine 3'lü H (yalnız o nokta)
        if P in ends_at and not through_at.get(P) and (m := _nis_t(ends_at[P])):
            nis_t[P] = m; birlesim_kullanildi.add(P)
    for P in set(ends_at) | set(through_at):
        ends = ends_at.get(P, []); thr = through_at.get(P, [])
        if not ends:
            continue
        if thr:
            if len(thr) > 1:
                uyarilar.append(f"Aks noktası {P}: iki geçen duvar (+ birleşim); yüz kuralı uygulandı")
            for d, uc in ends:
                o = next((t for t in thr if t.yon != d.yon), None)
                if o is None:
                    uyarilar.append(f"Aks noktası {P}: duvar {d.id} aynı hatta geçen duvarla çakışıyor"); continue
                stop_at_face(d, uc, o); d.uc_notu[uc] = f"T→{o.id}"
            t = thr[0]
            branches = [(d, uc) for d, uc in ends if d.tur == "ic" and d.yon != t.yon]
            if P in eklemsiz_t:                    # D-49 madde 3: geçen duvar burada bölünmez, 3'lü H yok (listede çektirme U'su)
                if len(branches) == 1 and len(thr) == 1 and len(ends) == 1:
                    birlesim_kullanildi.add(P); eklemsiz_yer[P] = (t, branches[0][0])
                continue
            if (t.tur == "ic" or dis_t_bolme) and len(branches) == 1 and len(thr) == 1:
                d, uc = branches[0]
                # simge geçen duvarın merkezinde (t.c): eksendeki duvarda aks, gövdesi aks dışındaki yan dış duvarda gövde ortası (hakem 2. tur 6)
                if d.yon == "x": h_bag.append(HBaglanti(t.c, d.c, 0.0 if uc == 0 else 180.0, t.tur))
                else:            h_bag.append(HBaglanti(d.c, t.c, 90.0 if uc == 0 else 270.0, t.tur))
            continue
        ext = [(d, uc) for d, uc in ends if d.tur == "dis"]
        ic = [(d, uc) for d, uc in ends if d.tur == "ic"]
        if P in nis_t:
            # D-29 (Lokman, 29 Ekim 2026: "giriş kapısındaki hole açılan taraftaki köşe direklerini kaldır"): nişin yan duvarı (dış) iç duvar
            # olarak sürüyor, kapı duvarı (dış) ona dik: T birleşimi, köşe parçası yok, 3'lü H. Dış T bölmesi gibi hattın iki duvarı kapı
            # duvarının ekseninde buluşur, kapı duvarı hattın (dış duvarın) yüzünde biter.
            (t, ut), (i_, ui), (d, uc) = nis_t[P]
            for w, uw in ((t, ut), (i_, ui)):
                if uw == 0: w.p0 = d.c
                else:       w.p1 = d.c
                w.uc_notu[uw] = f"T→{d.id}"
            stop_at_face(d, uc, t); d.uc_notu[uc] = f"T→{t.id} (3'lü H)"
            if d.yon == "x": h_bag.append(HBaglanti(t.c, d.c, 0.0 if uc == 0 else 180.0, "dis"))
            else:            h_bag.append(HBaglanti(d.c, t.c, 90.0 if uc == 0 else 270.0, "dis"))
            continue
        if Hs(ext) and Vs(ext):
            (Hw, H_uc), (Vw, V_uc) = Hs(ext)[0], Vs(ext)[0]
            L_kose(Hw, H_uc, Vw, V_uc, "dis")
            if len(ext) > 2:
                uyarilar.append(f"Aks noktası {P}: ikiden fazla dış duvar ucu; ilk çift köşe yapıldı")
            for d, uc in ic:
                o = Vw if d.yon == "x" else Hw
                stop_at_face(d, uc, o); d.uc_notu[uc] = f"T→{o.id} (dış köşe)"
        elif Hs(ic) and Vs(ic) and not ext:
            (Hw, H_uc), (Vw, V_uc) = Hs(ic)[0], Vs(ic)[0]
            L_kose(Hw, H_uc, Vw, V_uc, "ic")
            if len(ic) > 2:
                uyarilar.append(f"Aks noktası {P}: iç duvar + birleşimi; kural tanımsız")
        elif ext and ic and len(ends) == 2 and ((Hs(ext) and Vs(ic)) or (Vs(ext) and Hs(ic))):
            (Hw, H_uc) = (Hs(ext) or Hs(ic))[0]; (Vw, V_uc) = (Vs(ext) or Vs(ic))[0]
            L_kose(Hw, H_uc, Vw, V_uc, "dis")
            uyarilar.append(f"Aks noktası {P}: dış-iç L köşe; v1.4.3 100×50 kuralı el ile kontrol edilmeli")
        elif len(ends) == 1:
            ends[0][0].uc_notu[ends[0][1]] = "serbest"
        else:
            uyarilar.append(f"Aks noktası {P}: çözümsüz birleşim {[(d.id, uc) for d, uc in ends]}")
    ucu_bos_duvar_idleri: list = []
    for yon_, hat_, kb, kf, serbest, s_ in ucu_bos:                # ucu boşta iç duvar: serbest uç panonun fiziksel ucunda
        d = next((d for d in duvarlar if d.yon == yon_ and d.hat == hat_ and d.tur == "ic" and d.n0 <= min(kb, kf) and max(kb, kf) <= d.n1), None)
        uc_b, uc_s = (0, 1) if kf > kb else (1, 0)
        if d is None or (d.n1 if uc_s else d.n0) != kf:
            raise IsEmriHatasi(f"ucu_bos_duvarlar: serbest uçta başka duvar var: {s_}")
        if d.uc_notu.get(uc_s) != "serbest":
            raise IsEmriHatasi(f"ucu_bos_duvarlar: serbest uç boşta değil ({d.uc_notu.get(uc_s)}): {s_}")
        if (d.n0 if uc_s else d.n1) == kb and str(d.uc_notu.get(uc_b) or "serbest").startswith("serbest"):
            raise IsEmriHatasi(f"ucu_bos_duvarlar: bağlı uç bir duvara değmiyor: {s_}")
        if uc_s: d.p1 = serbest
        else:    d.p0 = serbest
        ax_f = _AKS[yon_][kf]                                 # K21 (geometri hakemi): son aksla serbest uç arasında başka duvara değmez
        lo_, hi_ = sorted((ax_f, serbest))
        for o in duvarlar:
            if o is d:
                continue
            if o.yon != yon_:
                carpar = o.p0 - 1e-6 <= d.c <= o.p1 + 1e-6 and o.c - o.h <= hi_ + 1e-6 and o.c + o.h >= lo_ - 1e-6 \
                    and not (abs(o.c - ax_f) < 1e-6 and abs(serbest - ax_f) < 1e-6)
            else:
                carpar = abs(o.c - d.c) < o.h + d.h - 1e-6 and o.p0 <= hi_ + 1e-6 and o.p1 >= lo_ - 1e-6 \
                    and not (o.p1 <= min(d.p0, d.p1) + 1e-6 or o.p0 >= max(d.p0, d.p1) - 1e-6)
            if carpar:
                raise IsEmriHatasi(f"ucu_bos_duvarlar: serbest uç başka bir duvara değiyor ya da giriyor (duvar {o.id}): {s_}")
        ucu_bos_duvar_idleri.append(d.id)                     # uç notu "serbest" kalır: liste orada çektirme U'su sayar (İE-27)
    bos_kose = sorted(set(kose_uzayan) - kose_uzayan_kullanilan)
    if bos_kose:                                              # K21: L köşesine düşmeyen giriş sessizce yutulmaz
        raise IsEmriHatasi(f"dizilim.kose_uzayan L köşesine düşmüyor: {', '.join(f'({x:g}, {y:g})' for x, y in bos_kose)}")

    for P in sorted((set(kose_yonu) | eklemsiz_t | uclu_h_nokta) - birlesim_kullanildi):
        nokta = f"{X(P[0] / 2):g}, {Y(P[1] / 2):g} cm"
        raise IsEmriHatasi(f"yapi.birlesimler: {nokta} " + ("iki iç duvarın L köşesi değil" if P in kose_yonu else
                           "iki dış ve bir iç duvarın köşesi değil (t: uclu_h; dış duvarlardan biri iç duvarla aynı hatta ve eksende sürer, "
                           "öteki ona dik)" if P in uclu_h_nokta else "bir duvarın ortasına tek iç duvarın T ile geldiği yer değil"))

    # ---------------- açıklık listesi (aynalı çerçevede) ve oda ortası pencere hedefleri (İE-11; bölmeden önce gerekir)
    NORMAL = {"sol": "-x", "sag": "+x", "on": "-y", "arka": "+y"}
    acikliklar = [(_ayna_aciklik(a) if ayna_y else a) for a in is_emri.get("acikliklar", [])]
    pencere_hedef = {}          # açıklık sırası → [duvar id, oda net merkezi, aks aralığı lo, hi, seçilen pano başı]
    if pencere_dizilimi == "oda_ortasi":
        for i, ac in enumerate(acikliklar):
            if ac.get("tur") != "pencere" or "pano" in ac or ac.get("mahal") not in mahaller or ac.get("duvar") not in NORMAL:
                continue                                        # hatalı girdi aşağıdaki döngüde açık hata verir; "pano" yazılmışsa o geçerli
            try:
                pk = pencere_kurali(ac.get("olcu"))
            except IsEmriHatasi:
                continue
            if pk.pano >= 2:                                    # BK-13: geniş pencerenin 251'lik panosu odaya ortalanmaz (ayrı PR)
                uyarilar.append(f"Pencere {ac['mahal']} {ac['olcu']}: panodan geniş pencere oda ortasına alınmadı; ızgara panosunda kaldı")
                continue
            cand = _edges_of_room_side(duvarlar, ac["mahal"], NORMAL[ac["duvar"]])
            if not cand:
                continue
            d, k0, k1 = max(cand, key=lambda c: c[2] - c[1])
            lo, hi = (X(k0 / 2), X(k1 / 2)) if d.yon == "x" else (Y(k0 / 2), Y(k1 / 2))
            lo, hi = min(lo, hi), max(lo, hi)
            nlo, nhi = _oda_net_araligi(duvarlar, d, lo, hi)
            pencere_hedef[i] = [d.id, (nlo + nhi) / 2.0, lo, hi, None]
        # BK-70: aynı odanın aynı duvarında birden çok pencere (TK-07 61 m²: arka 2, ön 2): hepsi odanın ortasına gidip "Aynı panoya iki
        # açıklık" hatası veriyordu. Odanın net duvarı n + 1 eşit parçaya bölünür, k. pencere k. bölme noktasına (soldan / arkadan sırayla).
        # Tek pencereli duvar aynen; bugün hata veren İş Emri dışında hiçbir planı değiştirmez.
        gruplar: dict = {}
        for i, h in pencere_hedef.items():
            gruplar.setdefault((h[0], h[2], h[3], acikliklar[i]["mahal"]), []).append(i)
        for (did, lo, hi, _), ii in gruplar.items():
            if len(ii) < 2:
                continue
            d = next(x for x in duvarlar if x.id == did)
            nlo, nhi = _oda_net_araligi(duvarlar, d, lo, hi)
            mahal = acikliklar[ii[0]]["mahal"]
            if (nhi - nlo) / (len(ii) + 1) < MOD:               # pencereli panolar üst üste biner: sessiz özel pano yok (K21)
                raise IsEmriHatasi(f"Pencere {mahal}: duvarda {len(ii)} pencere için yer yok (net {nhi - nlo:.2f} cm; "
                                   f"her pencere arası en az {MOD} cm)")
            for k, i in enumerate(sorted(ii), 1):
                pencere_hedef[i][1] = nlo + (nhi - nlo) * k / (len(ii) + 1)
            uyarilar.append(f"Pencere {mahal}: aynı duvardaki {len(ii)} pencere duvara eşit aralıkla dağıtıldı "
                            f"(İş Emri'ndeki sırayla)")
    kapi_hedef = {}             # İE-17 `acikliklar[].duvar_ucu`: açıklık sırası → (duvar id, kapı panosunun aks aralığı q0, q1)
    for i, ac in enumerate(acikliklar):
        if "duvar_ucu" not in ac:
            continue
        uc = ac["duvar_ucu"]
        dis = OUT in ac.get("arasi", ())                      # İE-29 (AP-27): dışarı açılan kapıda da, cephesi (`duvar`) yazılmışsa
        if ac.get("tur") not in ("ic_kapi", "dis_kapi") or uc not in NORMAL or "pano" in ac \
                or (dis and (ac.get("tur") != "dis_kapi" or ac.get("duvar") not in NORMAL)):
            raise IsEmriHatasi(f"duvar_ucu yalnız iki mahal arasındaki kapıda ya da cephesi yazılmış dış kapıda, pano dizini olmadan ve "
                               f"on | arka | sol | sag olarak yazılır: {ac}")
        a, b = ac["arasi"]
        if any(n not in mahaller and not (dis and n == OUT) for n in (a, b)):
            raise IsEmriHatasi(f"Açıklık için bilinmeyen mahal: {ac}")
        yon = "y" if uc in ("on", "arka") else "x"           # ön / arka uç y boyunca uzanan duvarda, sol / sağ uç x boyunca uzananda
        if dis:                                              # dış kapı: mahalin o cephedeki dış duvarı (açıklık seçimiyle aynı aday)
            cand = [c for c in _edges_of_room_side(duvarlar, b if a == OUT else a, NORMAL[ac["duvar"]]) if c[0].yon == yon]
        else:
            cand = [c for c in _edges_between(duvarlar, a, b) if c[0].yon == yon]
        if not cand:
            raise IsEmriHatasi(f"duvar_ucu {uc}: {a}–{b} arasında {'ön–arka' if yon == 'y' else 'sol–sağ'} uzanan ortak duvar yok: {ac}")
        d, k0, k1 = max(cand, key=lambda c: c[2] - c[1])
        lo, hi = (X(k0 / 2), X(k1 / 2)) if yon == "x" else (Y(k0 / 2), Y(k1 / 2))
        lo, hi = min(lo, hi), max(lo, hi)
        q0, q1 = (lo, lo + MOD) if uc in ("on", "sol") else (hi - MOD, hi)   # Motor çerçevesinde (arka-solda ön ↔ arka çevrildi)
        if q0 < lo - 1e-6 or q1 > hi + 1e-6:
            raise IsEmriHatasi(f"duvar_ucu {uc}: {a}–{b} ortak duvarı ({hi - lo:g} cm) tam panoya kısa: {ac}")
        kapi_hedef[i] = (d.id, q0, q1)
    # İE-29 PR-2 (AP-17, 23, 24): kubbeler (`kubbeler[]`: cephe, mahal, bas_cm; bas_cm gerçek çerçevede, dış yüzde kubbenin başı: x soldan,
    # y önden). Düz duvarda kubbenin tabanı (251) tek pano olur, boşluk (iki ucu derz); dizilim iki yanında kendi ucundan başlar (AP-17
    # paftası: 94,13 · kubbe · 94,13; AP-23: 67,75 · kubbe · 57,75). Kubbe yalnız kapalı mahalin dış duvarında.
    kubbe_hedef = []            # (duvar id, q0, q1, İş Emri girdisi); q Motor çerçevesinde
    kubbe_panolari = []         # (kubbenin panosu, İş Emri girdisi); geometri aynadan sonra (`_kubbe_geometrisi`)
    if is_emri.get("kubbeler") and abs(_hy - 250.0) > 1e-9:  # K21, D-54: kubbe duvarı 203 + 50'lik parça − 3 kertik = 250
        raise IsEmriHatasi(f"kubbe yalnız 250 cm'lik duvarda (D-54: kubbe duvarı 203, üstündeki 50'lik parça 3 cm kertilir); "
                           f"{_hy:g} cm duvarda kubbenin ölçüsü kararda yok")
    for kb in is_emri.get("kubbeler") or []:
        if not isinstance(kb, dict) or not {"cephe", "mahal", "bas_cm"} <= set(kb) or set(kb) - KUBBE_ANAHTARLARI:
            raise IsEmriHatasi(f"kubbeler girişi {{\"cephe\": on | arka | sol | sag, \"mahal\", \"bas_cm\" (gerçek çerçevede, dış yüzde "
                               f"kubbenin başı), \"on_pencere\" ve \"yan_pencere\" isteğe bağlı}} olmalı: {kb}")
        cephe = kb["cephe"]
        if cephe not in NORMAL:
            raise IsEmriHatasi(f"kubbe cephesi bilinmiyor: {cephe} (on | arka | sol | sag)")
        m_ = mahaller.get(kb["mahal"])
        if m_ is None or m_.acik:
            raise IsEmriHatasi(f"kubbe kapalı bir mahalin dış duvarında olur: {kb}")
        for k_ in ("on_pencere", "yan_pencere"):
            if k_ in kb:
                pencere_kurali(kb[k_])                       # K21: yanlış yazılmış ölçü açık hata
        cephe_m = {"on": "arka", "arka": "on"}.get(cephe, cephe) if ayna_y else cephe
        yon_ = "x" if cephe in ("on", "arka") else "y"
        b0 = tamamla_gercek_cm(float(kb["bas_cm"]), yon_)
        b1 = b0 + KUBBE["taban_cm"]
        q0, q1 = (H - b1, H - b0) if (yon_ == "y" and ayna_y) else (b0, b1)
        hedef_d = None
        for d, k0, k1 in _edges_of_room_side(duvarlar, kb["mahal"], NORMAL[cephe_m]):
            lo, hi = (X(k0 / 2), X(k1 / 2)) if d.yon == "x" else (Y(k0 / 2), Y(k1 / 2))
            lo, hi = max(min(lo, hi), d.p0), min(max(lo, hi), d.p1)
            if d.tur == "dis" and lo - 1e-6 <= q0 and q1 <= hi + 1e-6:
                hedef_d = d
        if hedef_d is None:
            raise IsEmriHatasi(f"kubbe {kb['mahal']} mahalinin {cephe} dış duvarına sığmıyor (taban {KUBBE['taban_cm']:g} cm, baş "
                               f"{kb['bas_cm']}): {kb}")
        if any(did == hedef_d.id and q0 < b - 1e-6 and a < q1 - 1e-6 for did, a, b, _k in kubbe_hedef):
            raise IsEmriHatasi(f"iki kubbe aynı duvarda üst üste: {kb}")
        kubbe_hedef.append((hedef_d.id, q0, q1, kb))

    # ---------------- pano ayrıştırma
    for d in duvarlar:
        splits = []
        if (d.tur == "ic" and hiza != "tam_izgara") or dis_t_bolme:
            for (u, v), lst in ends_at.items():
                if (u, v) in eklemsiz_t:              # D-49 madde 3: T panonun ortasında, çektirme U'su
                    continue
                if d.yon == "x" and v == d.hat and d.n0 < u < d.n1 and any(o.yon != d.yon for o, _ in lst):
                    splits.append(X(u / 2))
                if d.yon == "y" and u == d.hat and d.n0 < v < d.n1 and any(o.yon != d.yon for o, _ in lst):
                    splits.append(Y(v / 2))
        if son_pano == "son_aks":                             # İE-17: kesilmiş son panonun başı (olcu_ayarla) derzdir; önündeki koşu yarım panoyla biter
            son, n_ = (X_SON, grid_nx) if d.yon == "x" else (Y_SON, grid_ny)
            if d.yon == "x" and IZGARA_X_SAGDAN:              # BK-96: x'te kesik parça solda; sağ uç tam ızgarada
                son = None
            if son is not None and abs(d.a1 - son) < 1e-6:
                bas_ = ilk_aks(d.yon) + MOD * (n_ - 1)
                # D-69 (BK-26): son pano kesilmemişse de (tam 125,5; yarım ızgarada n − 1 yarım akstadır) başı derzdir; yoksa `tam_izgara`
                # tam aksları son panonun başında kestiği için önündeki yarım pano onunla birleşip 188,25'lik açıklıksız pano kalıyordu
                if son - bas_ < MOD + 1e-6 and d.a0 + 1e-6 < bas_ < d.a1 - 1e-6 and not any(abs(bas_ - v) < 1e-6 for v in splits):
                    splits.append(bas_)
        kubbe_d = [(q0, q1) for did, q0, q1, _k in kubbe_hedef if did == d.id]    # İE-29: dizilim kubbenin iki ucundan da başlar
        splits += [q for q0, q1 in kubbe_d for q in (q0, q1) if d.a0 + 1e-6 < q < d.a1 - 1e-6]
        marks = sorted(set([d.a0, d.a1] + splits))
        sinirlar = []
        son_, n_ = (X_SON, grid_nx) if d.yon == "x" else (Y_SON, grid_ny)
        son_bas = ilk_aks(d.yon) + MOD * (n_ - 1) if son_pano == "son_aks" and son_ is not None \
            and not (d.yon == "x" and IZGARA_X_SAGDAN) else None
        kubbe_bas = {round(q0, 6) for q0, _q1 in kubbe_d}
        kubbe_son = {round(q1, 6) for _q0, q1 in kubbe_d}
        for s0, s1 in zip(marks, marks[1:]):
            if round(s0, 6) in kubbe_son or round(s1, 6) in kubbe_bas:   # İE-29: kubbenin yanındaki koşu kubbenin ucundan dışarı 125,5
                if round(s0, 6) in kubbe_son:                            # (AP-17: 94,13 · kubbe · 94,13); kalan parça öteki uçta
                    sinirlar += [s0 + MOD * i for i in range(1, math.ceil((s1 - s0) / MOD - 1e-9))]
                else:
                    sinirlar += [s1 - MOD * i for i in range(1, math.ceil((s1 - s0) / MOD - 1e-9))]
                continue
            if hiza == "tam_izgara":                             # İE-17 (AP-01, 13, 16 paftaları): ek her tam aksta, T'de değil; son_aks'ta
                bas = ilk_aks(d.yon)                               # kesilmiş son panonun başından sonra tam aks yok
                v = bas + MOD * (math.floor((s0 - bas) / MOD + 1e-9) + 1)
                while v < s1 - 1e-9 and (son_bas is None or v < son_bas + 1e-6):
                    sinirlar.append(v); v += MOD
                continue
            if hiza == "izgara":                                  # İE-11 (PK-01 paftası): segment başı yarım ızgaradaysa koşu başından
                bas = izgara_basi(d.yon)                               # 125,5; değilse önce bir sonraki tam aksa kadar parça, sonra 125,5
                yarim = (s0 - bas) / (MOD / 2.0)
                if abs(yarim - round(yarim)) < 1e-6:
                    k = math.ceil((s1 - s0) / MOD - 1e-9)
                    sinirlar += [s0 + MOD * i for i in range(1, k)]
                else:
                    v = bas + MOD * (math.floor((s0 - bas) / MOD + 1e-9) + 1)
                    while v < s1 - 1e-9:
                        sinirlar.append(v); v += MOD
                continue
            k = math.ceil((s1 - s0) / MOD - 1e-9)
            sinirlar += [s0 + MOD * i for i in range(1, k)]
        sinirlar += splits
        for j, (lo_, hi_, aks_, ic_, nrm_) in enumerate(dayanaklar[d.yon]):   # D-34 madde 5: aralıkta ekler aksa dayalı
            # İE-17 PR-2 (AP-03 paftası): `ic_duvarlar: true` → aralıktaki iç duvarlar da aynı akslara dayanır (paftada ön bölümün bütün
            # duvarları salonun ön duvarının aksından 125,5 arayla). Yazılmamışsa yalnız dış duvarlar (D-34, TK-03)
            if d.tur != "dis" and not (ic_ and d.tur == "ic"):
                continue
            if (d.yon, j) in dayanak_hatti and d.hat != dayanak_hatti[(d.yon, j)]:
                continue
            if nrm_ is not None and (d.tur != "dis" or _dis_normal(d, mahaller) != nrm_):   # BK-23: yalnız yazılan cephedeki dış duvar
                continue
            if min(hi_, d.p1) - max(lo_, d.p0) < 1e-6:
                continue
            dayanak_duvari.add((d.yon, j))
            n_ = int((hi_ - lo_) // MOD) + 1
            sinirlar = [s for s in sinirlar if not lo_ + 1e-9 < s < hi_ - 1e-9] + [lo_, hi_] \
                + [round(aks_ + MOD * k, 6) for k in range(-n_, n_ + 1) if lo_ - 1e-9 <= aks_ + MOD * k <= hi_ + 1e-9]
        for yon_, hat_, kb, kf, serbest, _s in ucu_bos:       # ucu boşta iç duvar: bağlı uçtan 125,5 arayla, kalan serbest uçta
            if d.yon == yon_ and d.hat == hat_:
                bagli = _AKS["y" if yon_ == "y" else "x"][kb]
                lo_, hi_ = sorted((bagli, serbest))
                n_ = int(abs(serbest - bagli) / MOD - 1e-9)
                sinirlar = [q for q in sinirlar if not lo_ + 1e-9 < q < hi_ - 1e-9] + [bagli] \
                    + [bagli + MOD * k * (1 if serbest > bagli else -1) for k in range(1, n_ + 1)]
        pts = [d.p0] + sorted(s for s in set(sinirlar) if d.p0 + 1e-9 < s < d.p1 - 1e-9) + [d.p1]
        for did, q0, q1 in kapi_hedef.values():               # İE-17: kapı panosu ortak duvarın ucundaki kavşaktan tam pano; içindeki derzler kalkar
            if did == d.id:
                pts = [pts[0]] + sorted(set([q for q in pts[1:-1] if not (q0 - 1e-9 < q < q1 + 1e-9)]
                                            + [q for q in (q0, q1) if pts[0] + 1e-9 < q < pts[-1] - 1e-9])) + [pts[-1]]
        for q0, q1 in kubbe_d:                                 # İE-29: kubbenin tabanı tek pano; içindeki derzler kalkar
            pts = [pts[0]] + sorted(set([q for q in pts[1:-1] if not (q0 - 1e-9 < q < q1 + 1e-9)]
                                        + [q for q in (q0, q1) if pts[0] + 1e-9 < q < pts[-1] - 1e-9])) + [pts[-1]]
        for i, hedef in pencere_hedef.items():                # İE-11 `dizilim.pencere: oda_ortasi`
            did, mrk, lo, hi, _ = hedef
            if did != d.id:
                continue
            w = float(pencere_kurali(acikliklar[i]["olcu"]).en)
            lo_p, hi_p = max(lo, d.p0), min(hi, d.p1)
            if d.tur == "dis" and any(a - 1e-6 <= mrk <= b + 1e-6 and dayanak_hatti.get((d.yon, j), d.hat) == d.hat
                                      and (nrm is None or _dis_normal(d, mahaller) == nrm)
                                      for j, (a, b, _, _ic, nrm) in enumerate(dayanaklar[d.yon])):
                # D-34 madde 5: dayanak aralığında panolar sabit; pencere odanın pencereye yeten, ortası oda ortasına en yakın panosuna girer
                uygun = [(a, b) for a, b in zip(pts, pts[1:]) if a >= lo_p - 1e-6 and b <= hi_p + 1e-6 and b - a >= w + 4 - 1e-9]
                if uygun:
                    hedef[4] = min(uygun, key=lambda ab: abs((ab[0] + ab[1]) / 2.0 - mrk))[0]
                else:
                    uyarilar.append(f"Pencere {acikliklar[i].get('mahal')} {acikliklar[i].get('olcu')}: dayanak aralığında pencereye yeten pano yok; "
                                    "ızgara panosunda kaldı")
                continue
            parca = next(((a, b) for a, b in zip(pts, pts[1:]) if a - 1e-9 <= mrk <= b + 1e-9 and a >= lo_p - 1e-6 and b <= hi_p + 1e-6), None)
            if parca and abs((parca[0] + parca[1]) / 2.0 - mrk) <= PENCERE_ORTALAMA_ESIGI_CM + 1e-6 and parca[1] - parca[0] >= w + 4 - 1e-9:
                hedef[4] = parca[0]; continue                  # ızgara panosu oda ortasına yeterince yakın: ek kesim yok
            q0, q1 = mrk - MOD / 2.0, mrk + MOD / 2.0
            # D-29 (Lokman, 29 Ekim 2026: "63 değil 627,5 mm"): oda ortasına 5 cm içindeki ek, iki yanında tam pano varsa pencereli pano o eke
            # ortalanır; iki yanı 62,75'lik yarım pano olur, artık köşe panosunda kalır. İki yanı tam pano değilse (PK-01 paftası) ya da ek
            # uzaksa (kör PK-02) odanın ortası.
            ek = min(pts[1:-1], key=lambda a: abs(a - mrk), default=None)
            eke_ortali = False
            if ek is not None and abs(ek - mrk) <= PENCERE_YARIM_PANO_ESIGI_CM + 1e-6 and \
                    all(any(abs(q - b) < 1e-6 for q in pts) for b in (ek - MOD, ek + MOD)) and lo_p - 1e-6 <= ek - MOD and ek + MOD <= hi_p + 1e-6:
                q0, q1 = ek - MOD / 2.0, ek + MOD / 2.0
                eke_ortali = True
            if q0 < lo_p - 1e-6 or q1 > hi_p + 1e-6:
                uyarilar.append(f"Pencere {acikliklar[i].get('mahal')} {acikliklar[i].get('olcu')}: oda duvarı 125,5'lik pencereli panoya dar; ızgara panosunda kaldı")
                continue
            pts = [pts[0]] + sorted(set([q for q in pts[1:-1] if not (q0 - 1e-9 < q < q1 + 1e-9)] + [q for q in (q0, q1) if pts[0] + 1e-9 < q < pts[-1] - 1e-9])) + [pts[-1]]
            hedef[4] = q0
            if not eke_ortali:
                pts = _pencere_yani_tek_pano(pts, q0, q1, lo_p, hi_p, d, splits, kapi_hedef, pencere_hedef, i, acikliklar)
        d.panolar = [Pano(d, pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        for q0, q1, kb in [(q0, q1, kb) for did, q0, q1, kb in kubbe_hedef if did == d.id]:
            p_ = next((p for p in d.panolar if abs(p.a0 - q0) < 1e-6 and abs(p.a1 - q1) < 1e-6), None)
            if p_ is None:
                raise IsEmriHatasi(f"kubbenin tabanı duvarın ucuna değiyor ya da köşeye giriyor ({q0:g}–{q1:g}, duvar {d.p0:g}–{d.p1:g}): {kb}")
            p_.acilim = Acilim("kubbe", "kubbe", float(KUBBE["taban_cm"]), None, mahal=kb["mahal"],
                               disari_normal=NORMAL[{"on": "arka", "arka": "on"}.get(kb["cephe"], kb["cephe"]) if ayna_y else kb["cephe"]])
            kubbe_panolari.append((p_, kb))
        for p in d.panolar:
            if p.boy < 20 - 1e-9:
                uyarilar.append(f"Duvar {d.id}: {p.boy} cm'lik çok kısa pano (özel pano kuralı doğrulanmalı)")
            if p.boy > MOD + 1e-6 and not (p.acilim is not None and p.acilim.tur == "kubbe"):   # kubbenin tabanı pano değil, boşluk
                uyarilar.append(f"Duvar {d.id}: {p.boy} cm'lik uzun özel pano (125,5 üstü) — doğrulanmalı")

    _cephe_adi = {"-y": "arka" if ayna_y else "on", "+y": "on" if ayna_y else "arka", "-x": "sol", "+x": "sag"}   # BK-23: gerçek çerçevede
    bos_dayanak = [f"{y_} {a:g} ({lo_:g}–{hi_:g}{', cephe ' + _cephe_adi[n_] if n_ else ''})"
                   for y_ in ("x", "y") for j, (lo_, hi_, a, _ic, n_) in enumerate(dayanaklar[y_]) if (y_, j) not in dayanak_duvari]
    if bos_dayanak:                                           # K21: hiçbir dış duvara düşmeyen dayanak sessizce yutulmaz
        raise IsEmriHatasi(f"dizilim.dis_pano_dayanagi hiçbir dış duvara düşmüyor: {', '.join(bos_dayanak)}")

    # ---------------- açıklıklar
    genis_pencereler = []                                     # BK-13: (duvar, ızgara panosu, odanın duvar aralığı, açıklık)
    for i_ac, ac in enumerate(acikliklar):
        tur = ac["tur"]
        if "konum_cm" in ac or "hizalama" in ac:               # İE-11 madde 4 (cm konumlu / odada ortalı açıklık) PR-2'ye ertelendi; sessizce yutulmaz (K21)
            raise IsEmriHatasi(f"Açıklıkta konum_cm / hizalama henüz desteklenmiyor (İE-11 PR-2); pano dizini kullanın: {ac}")
        pk = None
        if tur == "pencere":
            pk = pencere_kurali(ac["olcu"])
            w, hh = pk.en, pk.boy
            if ac["olcu"] not in PENCERE_MODELLERI:             # İE-27 madde 11: kayıtta olmayan pencere de kurulur; kayda eklensin diye uyarılır
                uyarilar.append(f"Pencere {ac.get('mahal')} {ac['olcu']}: pencere veri tabanında yok (kurallar/pencere/pencereler.json); "
                                "ölçüsüyle kuruldu, kayda eklenmeli")
            if "kapi_yeri" in ac:                                # K21: kapı anahtarı pencerede sessizce yutulmaz (duvar_ucu yukarıda)
                raise IsEmriHatasi(f"kapi_yeri yalnız kapıda yazılır: {ac}")
            mahal = ac["mahal"]
            if mahal not in mahaller:
                raise IsEmriHatasi(f"Pencere için bilinmeyen mahal: {mahal}")
            normal = NORMAL[ac["duvar"]]
            cand = _edges_of_room_side(duvarlar, mahal, normal)
            if not cand:
                raise IsEmriHatasi(f"{mahal} mahalinin {ac['duvar']} tarafında dış duvar yok")
            acl = Acilim("pencere", ac["olcu"], float(w), float(hh), mahal=mahal, disari_normal=normal)
        else:
            if tur not in KAPI_GENISLIK:
                raise IsEmriHatasi(f"Bilinmeyen açıklık türü: {tur}")
            a, b = ac["arasi"]
            for n in (a, b):
                if n not in mahaller and n != OUT:   # verandasız yapıda dış kapı doğrudan dışarı açılır
                    raise IsEmriHatasi(f"Açıklık için bilinmeyen mahal: {n}")
            w = float(ac.get("olcu", KAPI_GENISLIK[tur]))
            cand = _edges_between(duvarlar, a, b)
            if OUT in (a, b):   # dışarı açılan kapı: cephe İş Emri'nde yazılır ("duvar": on | arka | sol | sag)
                if ac.get("duvar") not in NORMAL:
                    raise IsEmriHatasi(f"Dışarı açılan kapıda cephe (duvar) yazılmalı: {ac}")
                cand = _edges_of_room_side(duvarlar, b if a == OUT else a, NORMAL[ac["duvar"]])
            elif "duvar" in ac:
                # BK-70: iki mahal birden çok duvarla değiyorsa (TK-08 76 m²: L verandanın salona iki duvarı) kapının duvarı yazılır:
                # on | arka ön-arka doğrultusundaki (x boyunca uzanan) duvar, sol | sag yan duvar. Bugün hiçbir İş Emri bunu yazmıyor.
                if ac["duvar"] not in NORMAL:
                    raise IsEmriHatasi(f"Kapıda duvar yalnız on | arka | sol | sag olabilir: {ac}")
                cand = [c for c in cand if c[0].yon == ("x" if ac["duvar"] in ("on", "arka") else "y")]
            if not cand:
                raise IsEmriHatasi(f"{a}–{b} arasında duvar yok: {ac}")
            if "kapi_yeri" in ac and tur != "ic_kapi":                          # K21: kapı yeri kuralı yalnız oda kapısında çalışır
                raise IsEmriHatasi(f"kapi_yeri yalnız oda kapısında (ic_kapi) yazılır: {ac}")
            if ac.get("kapi_yeri") not in (None, "mentese_ucu", "ortada"):    # K21: bilinmeyen değer sessizce yutulmaz
                raise IsEmriHatasi(f"Kapıda kapi_yeri yalnız mentese_ucu | ortada olabilir: {ac}")
            acl = Acilim(tur, str(int(w)) if w == int(w) else str(w), w, None, arasi=(a, b), mentese=ac.get("mentese", "sag"),
                         alan_kime=ac.get("alan_kime", a), mentese_is_emri=ac.get("mentese"), kapi_yeri=ac.get("kapi_yeri"))
        panolar, pano_araliklari = [], []
        for d, k0, k1 in cand:
            lo = X(k0 / 2) if d.yon == "x" else Y(k0 / 2)
            hi = X(k1 / 2) if d.yon == "x" else Y(k1 / 2)
            pano_araliklari.append((d, min(lo, hi), max(lo, hi)))
            yarim = MOD / 2 if pk is not None and pk.pano >= 2 else acl.genislik / 2   # BK-13: geniş pencerede aday panonun kendisi aralıkta
            for p in d.panolar:
                mid = (p.a0 + p.a1) / 2
                if p.acilim is not None and p.acilim.tur == "kubbe":   # İE-29: kubbenin panosuna açıklık konmaz
                    continue
                if mid - yarim >= lo - 1e-6 and mid + yarim <= hi + 1e-6 and p not in [q for _, q in panolar]:
                    panolar.append((d, p))
        panolar.sort(key=lambda dp: dp[1].a0)
        if not panolar:
            raise IsEmriHatasi(f"Açıklık için uygun pano yok: {ac}")
        idx = ac.get("pano")
        if i_ac in kapi_hedef:                                  # İE-17 duvar_ucu: bölmede kurulan kapı panosu; kapı mantığı panoyu değiştirmez
            did, q0, q1 = kapi_hedef[i_ac]
            idx = next((j for j, (dd, pp) in enumerate(panolar) if dd.id == did and abs(pp.a0 - max(q0, dd.p0)) < 1e-6
                        and abs(pp.a1 - min(q1, dd.p1)) < 1e-6), None)
            if idx is None:
                raise IsEmriHatasi(f"duvar_ucu: kapı panosu başka bir açıklığın panosuyla çakışıyor: {ac}")
        acl.pano_is_emri = idx
        hedef = pencere_hedef.get(i_ac)
        if idx is None and hedef is not None and hedef[4] is not None:     # İE-11 oda ortası pencere: bölmede seçilen pano
            idx = next((j for j, (dd, pp) in enumerate(panolar) if dd.id == hedef[0] and abs(pp.a0 - hedef[4]) < 1e-6), None)
        if idx is None:
            idx = (len(panolar) - 1) // 2
        if not (0 <= idx < len(panolar)):
            raise IsEmriHatasi(f"Açıklık pano indeksi aralık dışı: {ac} (aday {len(panolar)})")
        d, p = panolar[idx]
        if p.acilim:
            raise IsEmriHatasi(f"Aynı panoya iki açıklık: {ac}")
        if pk is not None and pk.pano >= 2:                     # BK-13: panodan geniş pencere; komşusu bütün açıklıklar yerleşince seçilir
            genis_pencereler.append((d, p, next(((lo, hi) for dd, lo, hi in pano_araliklari if dd is d and lo - 1e-6 <= p.a0 and p.a1 <= hi + 1e-6), None), ac))
        elif acl.genislik > p.boy - 4:
            raise IsEmriHatasi(f"Açıklık panodan geniş: {ac} (pano {p.boy})")
        if tur != "pencere":
            acl.icine_normal = _normal_from_to(d, a, b)
        if ac.get("dograma") not in (None, "alıcıya ait"):    # K21: bilinmeyen değer sessizce yutulmaz
            raise IsEmriHatasi(f"Açıklıkta dograma yalnız \"alıcıya ait\" olabilir: {ac}")
        acl.dograma = ac.get("dograma")           # İE-11: "alıcıya ait" → boşluk var, doğrama blok olarak çizilir, BOM satırı işaretli (listeye girmez)
        if ac.get("acilis") not in (None, "surgulu") or (ac.get("acilis") and tur != "pencere"):   # K21
            raise IsEmriHatasi(f"Açıklıkta acilis yalnız pencerede ve \"surgulu\" olabilir: {ac}")
        acl.acilis = ac.get("acilis")             # D-31 madde 11: geometri değil; görünüşün pencere bloğunu seçer
        if "bolmeler" in ac:                      # İE-29: açıklığın kendi bölmeleri (aynı ölçü başka evde başka bölmeli: 120x120 TK-01/02'de de)
            if tur != "pencere":
                raise IsEmriHatasi(f"Açıklıkta bolmeler yalnız pencerede ve acilis'siz yazılır: {ac}")
            acl.bolmeler = bolmeler_dogrula(ac["bolmeler"], pk.en, ac)
            if any(b["tur"] == "surgulu" for b in acl.bolmeler) != (ac.get("acilis") == "surgulu"):   # D-52: sürgülü bölmeli pencere sürgülüdür
                raise IsEmriHatasi(f"Açıklıkta bolmeler yalnız pencerede ve acilis'siz yazılır; sürgülü bölmesi olan pencere "
                                   f"acilis: surgulu ile (D-52): {ac}")
        if ac.get("karolaj") is not None:         # BK-143 (D-250): geometri değil; görünüşte bölmeli pencere bloğuna çıta ekler (K21)
            _bol = acl.bolmeler or (PENCERE_BOLMELERI.get(acl.olcu) if tur == "pencere" and not acl.acilis else None)
            if tur != "pencere" or ac["karolaj"] not in GORUNUS_FUGASI["karolaj"] or not _bol or any(b["tur"] not in ("kanat", "sabit") for b in _bol):
                raise IsEmriHatasi(f"Açıklıkta karolaj yalnız bölmeleri kanat ve sabit olan pencerede ve "
                                   f"{' | '.join(GORUNUS_FUGASI['karolaj'])} olabilir: {ac}")
            acl.karolaj = ac["karolaj"]
        if ac.get("kapi_turu") is not None:       # D-52: paftanın kapı detayı (AP-26: komple cam PVC kapı)
            if tur != "dis_kapi" or ac["kapi_turu"] not in DIS_KAPI_TURLERI:
                raise IsEmriHatasi(f"Açıklıkta kapi_turu yalnız dış kapıda ve {' | '.join(DIS_KAPI_TURLERI)} olabilir: {ac}")
            acl.kapi_turu = ac["kapi_turu"]
        p.acilim = acl
    # BK-13: komşu tam panoyla 251'lik pano. Bütün açıklıklar yerleştikten sonra: İş Emri'nin pano dizinleri ızgaraya göre kalır ve komşu kuralı
    # listede sonra yazılan açıklıkları da görür. Aynı duvardaki geniş pencereler dizilimin sonundan başına kurulur: her biri önce kendi sonraki
    # panosunu alır, sonuç yazılış sırasından bağımsızdır (geometri hakemi, 23 Ekim).
    genis_pencereler.sort(key=lambda t: (t[0].id, -next(k for k, q in enumerate(t[0].panolar) if q is t[1])))
    for d, p, aralik, ac in genis_pencereler:
        yeni = _genis_pencere_panosu(d, p, aralik, ac, yarim_pano=genis_pencere == "yarim_pano", oda_ortasi=genis_pencere == "oda_ortasi",
                                     ekler=genis_pencere_eki)
        if yeni.acilim.genislik > yeni.boy - 4:
            raise IsEmriHatasi(f"Açıklık panodan geniş: {ac} (pano {yeni.boy})")

    # ---------------- veranda dikmeleri (İş Emri'nde cm konum: sol-alt köşe, 10×10)
    _dikme = lambda v, yon: tamamla_gercek_cm(float(v) + 5.0, yon) - 5.0     # D-30: dikme merkeziyle eşlenir (köşedeki dikme köşeyle kayar)
    dikmeler = [(_dikme(x, "x"), _dikme(y, "y"), _dikme(x, "x") + 10.0, _dikme(y, "y") + 10.0) for x, y in is_emri.get("dikmeler", [])]
    # arka-solda da aynalanmaz: dikmeler İş Emri'nde gerçek çerçevede (cm) ve yalnız çizimde kullanılır (alandan düşülmez)

    # ---------------- açık sınırlar ve net alanlar
    acik_sinir_cizgileri, kirissiz_sinirlar = [], []
    ekle, cikar = {ad: [] for ad in mahaller}, {ad: [] for ad in mahaller}
    runs_by = {}
    for yon, hat, k, a, b, s in acik_sinir_edges:
        runs_by.setdefault((yon, hat, frozenset((a, b))), []).append((k, a, b))
    for (yon, hat, pair), lst in runs_by.items():
        lst.sort(); groups, cur = [], [lst[0]]
        for item in lst[1:]:
            if item[0] == cur[-1][0] + 1: cur.append(item)
            else: groups.append(cur); cur = [item]
        groups.append(cur)
        for run in groups:
            k0, k1 = run[0][0], run[-1][0] + 1
            _, a, b = run[0]
            sahip = strip_sahibi.get(pair, a)
            hs = [d.h for d in duvarlar if d.yon == yon and d.hat == hat and (d.n1 == k0 or d.n0 == k1)]
            if len(set(hs)) > 1:
                uyarilar.append(f"Açık sınır {a}–{b}: iki ucunda farklı kalınlıkta duvar; ilki esas alındı")
            h = hs[0] if hs else T_IC / 2
            for k, _a, _b in run:
                _acik_strip(k, yon, hat, a, b, sahip, h, acik_sinir_cizgileri, ekle, cikar)
                for w in kirissiz.get(pair, ()):              # D-298
                    q = w[0]
                    if q is not None and not ((q[0], q[1]) == (yon, hat) and q[2] <= k < q[3]):
                        continue
                    if (is_emri.get("cati") or {}).get("makas_ekseni", "x") != yon or (is_emri.get("cati") or {}).get("yontem") == "kenar":
                        raise IsEmriHatasi(f"Açık sınır {a}–{b}: kiris: false yalnız makasa paralel geçişte yazılır; bu geçişin kirişine makas "
                                           "oturabilir, sorulmalı (D-298, K21)")
                    w[1] += 1
                    kirissiz_sinirlar.append(acik_sinir_cizgileri[-1])
    for pair, ws in kirissiz.items():
        if len(ws) > 1 and any(w[0] is None for w in ws) or any(not w[1] for w in ws):
            raise IsEmriHatasi(f"Açık sınır {'–'.join(sorted(pair))}: kiris: false karşılıksız ya da aynı sınır iki kez yazılmış (D-298)")

    wall_geoms = [box(*p.rect()) for d in duvarlar for p in d.panolar] + [box(*k.rect) for k in koseler]   # dikme izleri alandan düşülmez
    walls = unary_union(wall_geoms)
    gecis_ekle = {}
    for d in duvarlar:
        for p in d.panolar:
            if p.acilim and p.acilim.tur == "gecis":
                gecis_ekle.setdefault(p.acilim.alan_kime, []).append(box(*p.gap()))
    for ad, m in mahaller.items():
        cells = [box(X(u / 2), Y(v / 2), X((u + 1) / 2), Y((v + 1) / 2)) for (u, v) in m.cells]
        poly = unary_union(cells)
        if m.acik:
            acik_hatlar = set()
            for (x0, y0, x1, y1, yon, hat, a, b) in acik_kenarlar:
                if ad not in (a, b):
                    continue
                acik_hatlar.add((yon, hat))
                if yon == "y":
                    cx = X(hat / 2); poly = unary_union([poly, box(min(cx, x0), y0, max(cx, x0), y1)])
                else:
                    cy = Y(hat / 2); poly = unary_union([poly, box(x0, min(cy, y0), x1, max(cy, y0))])
            corners = {(0, 0): box(0, 0, X(0), Y(0)), (nx2 - 1, 0): box(X(nx), 0, W, Y(0)),
                       (0, ny2 - 1): box(0, Y(ny), X(0), H), (nx2 - 1, ny2 - 1): box(X(nx), Y(ny), W, H)}
            for (cu, cv), cb in corners.items():
                if (cu, cv) in m.cells and ("y", 0 if cu == 0 else nx2) in acik_hatlar and ("x", 0 if cv == 0 else ny2) in acik_hatlar:
                    poly = unary_union([poly, cb])
        if ekle[ad]: poly = unary_union([poly] + ekle[ad])
        if cikar[ad]: poly = poly.difference(unary_union(cikar[ad]))
        poly = poly.difference(walls)
        if ad in gecis_ekle:
            poly = unary_union([poly] + gecis_ekle[ad])
        if isinstance(poly, MultiPolygon):
            poly = max(poly.geoms, key=lambda g: g.area)
            uyarilar.append(f"{ad} net alanı birden çok parçaya bölündü; en büyük parça alındı")
        m.poly = poly
        m.alan_m2 = poly.area / 10000.0

    # D-49 madde 3 (geometri hakemi, 4 Kasım 2026): çektirme U'su panonun ortasına gelen T'ye yazılır. T geçen duvarın bir ekine denk
    # geliyorsa (ızgara aksı) o ekte 3'lü H olur; birleşim yazılırsa 3'lü H sessizce kalkar, listede de sayılmazdı. Tolerans listedeki gibi
    # (`prefabrik_liste.model_motor`, T'nin ekte mi ortada mı olduğu)
    for P, (t, d) in sorted(eklemsiz_yer.items()):
        if any(abs(p.a1 - d.c) <= t.h + 3.5 for p in t.panolar[:-1]):
            raise IsEmriHatasi(f"yapi.birlesimler: {X(P[0] / 2):g}, {Y(P[1] / 2):g} cm'deki T geçen duvarın pano ekine denk geliyor (orada 3'lü H "
                               f"olur); t: cektirme_u yalnız panonun ortasına gelen T'ye yazılır")

    profil = [(x0, y0, x1, y1) for (x0, y0, x1, y1, *_r) in acik_kenarlar]
    plan = Plan(grid_nx, grid_ny, W, H, mahaller, duvarlar, koseler, h_bag, dikmeler, profil, acik_sinir_cizgileri, uyarilar, is_emri,
                arti_birlesimler=arti_noktalari, girintili=bool(dis_hucreler))
    plan.ucu_bos_duvarlar = ucu_bos_duvar_idleri
    plan.kirissiz_sinirlar = kirissiz_sinirlar
    if ayna_y:
        _aynala_y(plan, ny2)
    if kapi_kurali == "mantik":
        _kapi_mantigi(plan, kapi_yeri, kapi_yeri_yazili="kapi_yeri" in dizilim)
    _kose_kolonlari(plan)
    # İE-17 PR-2 (AP-09 paftası): verandanın açık kenarı gövdenin dış köşesinde bitiyorsa o köşedeki dikme köşe parçasının yerini alır;
    # paftada orada yalnız kolon var. Açık kenarın üstündeki köşe parçasını dikme tamamen örtüyorsa köşe çizilmez, sayılmaz (net alanlar
    # yukarıda hesaplandı, değişmez) ve o köşede biten duvar dikmenin yüzünden başlar (geometri hakemi, 1 Kasım: AP-09'un salon–veranda duvarı
    # dikmeyle 5 cm çakışıyordu; paftada ilk pano 10,1–60,6). Yalnız açık kenardaki köşe (geometri hakemi, 2. tur: kapalı odanın köşesindeki
    # dikme, ör. TK-02'nin sağ ön köşesi, köşeyi ve duvarı değiştirmez); kırpılan panoda açıklık varsa hata (boyu ve kayması yeniden kurulmaz)
    from shapely.geometry import LineString
    aciklar = [LineString([(x0, y0), (x1, y1)]) for (x0, y0, x1, y1, *_r) in plan.acik_kenarlar]
    ortu = lambda k, d: d[0] - 0.5 <= k.rect[0] and k.rect[2] <= d[2] + 0.5 and d[1] - 0.5 <= k.rect[1] and k.rect[3] <= d[3] + 0.5
    dusen = [(k, d) for k in plan.koseler for d in plan.dikmeler
             if ortu(k, d) and any(a.intersection(box(*k.rect)).length > 1e-6 for a in aciklar)]
    plan.koseler = [k for k in plan.koseler if not any(k is k_ for k_, _d in dusen)]
    for w in plan.duvarlar:
        for _k, dk in dusen:
            e0, e1, k0, k1 = (dk[1], dk[3], dk[0], dk[2]) if w.yon == "y" else (dk[0], dk[2], dk[1], dk[3])   # duvar boyunca, kalınlıkta
            if not (k0 - 0.5 <= w.c - w.h and w.c + w.h <= k1 + 0.5):
                continue
            for uc, p in ((0, w.panolar[0]), (1, w.panolar[-1])):
                kirp = (e0 - 0.5 <= w.p0 < e1 - 1e-6 and p.a1 > e1 + 1e-6) if uc == 0 else (e0 + 1e-6 < w.p1 <= e1 + 0.5 and p.a0 < e0 - 1e-6)
                if not kirp:
                    continue
                if p.acilim is not None:
                    raise IsEmriHatasi(f"Dikmenin yüzünden başlayan duvarın uç panosunda açıklık var (pano {p.a0:g}–{p.a1:g}, dikme {dk}); "
                                       "açıklık başka panoya yazılır")
                if uc == 0:
                    w.p0 = p.a0 = e1
                else:
                    w.p1 = p.a1 = e0
    if karkasli_satirlar:
        _karkasli_panolar(plan, karkasli_satirlar, ayna_y)
    _dis_verandalar(plan, is_emri)
    _kubbe_geometrisi(plan, kubbe_panolari)
    if tek_ozel_pano is not None:                             # D-92: dizilimin son hâline (açıklık, karkaslı pano, kubbe yerleşmiş)
        plan.tek_ozel_pano = _tek_ozel_pano(plan, ayna_y)
        for P, (t, d) in sorted(eklemsiz_yer.items()):        # D-49 madde 3 denetimi yeni eklerle yeniden (çerçeve gerçek; t ve d aynalandı)
            if any(abs(p.a1 - d.c) <= t.h + 3.5 for p in t.panolar[:-1]):
                x_, y_ = (d.c, t.c) if t.yon == "x" else (t.c, d.c)
                raise IsEmriHatasi(f"dizilim.tek_ozel_pano: yeni pano eki {x_:g}, {y_:g} cm'deki çektirme U'lu T'ye denk geliyor (orada "
                                   f"3'lü H olur); yapi.birlesimler'deki t: cektirme_u ile bu duvarda kural birlikte uygulanamaz")
    plan.ic_duvar_dis_ucu = _ic_duvar_dis_ucu(plan)          # D-108: anahtarsız (D-29 madde 6), dizilimin son hâline; D-92'den sonra
    if plan.ic_duvar_dis_ucu:
        for P, (t, d) in sorted(eklemsiz_yer.items()):        # D-49 madde 3 denetimi yeni eklerle yeniden
            if any(abs(p.a1 - d.c) <= t.h + 3.5 for p in t.panolar[:-1]):
                x_, y_ = (d.c, t.c) if t.yon == "x" else (t.c, d.c)
                raise IsEmriHatasi(f"D-108: iç duvarın yeni pano eki {x_:g}, {y_:g} cm'deki çektirme U'lu T'ye denk geliyor (orada 3'lü H "
                                   f"olur); yapi.birlesimler'deki t: cektirme_u ile bu duvarda kural birlikte uygulanamaz")
    if dik_duvar_pencere is not None:                         # D-121: D-92 ve D-108'den sonra, dizilimin son hâline
        plan.dik_duvar_pencere = _dik_duvar_pencere(plan, makas_ekseni, (is_emri.get("cati") or {}).get("tip"))
        for P, (t, d) in sorted(eklemsiz_yer.items()):        # D-49 madde 3 denetimi yeni eklerle yeniden
            if any(abs(p.a1 - d.c) <= t.h + 3.5 for p in t.panolar[:-1]):
                x_, y_ = (d.c, t.c) if t.yon == "x" else (t.c, d.c)
                raise IsEmriHatasi(f"dizilim.dik_duvar_pencere: yeni pano eki {x_:g}, {y_:g} cm'deki çektirme U'lu T'ye denk geliyor "
                                   f"(orada 3'lü H olur); yapi.birlesimler'deki t: cektirme_u ile bu duvarda kural birlikte uygulanamaz")
    plan.h_baglantilar = [hb for hb in plan.h_baglantilar if not ortadaki_h(plan, hb)]   # BK-38: çizim listeyle aynı parçayı gösterir (D-108'den sonra)
    genis_pano_denetimi(plan)                                 # D-69: bütün dizilim yollarından sonra, planın son hâlinde
    return plan


def ortadaki_h(plan: "Plan", hb: "HBaglanti"):
    """BK-38: 3'lü H geçen duvarın pano ekinde olur (iki panoyu ve T ile gelen duvarı birleştirir). T geçen duvarın panosunun ortasına geliyorsa
    (`dizilim.hiza: tam_izgara`: ek her tam aksta, iç duvar T'de bölünmez; İE-17) orada ek yoktur, parça 60'lık çektirme U'sudur (İE-27, D-45;
    Lokman, 3 Kasım 2026 09:52). Yükleme listesi bunu böyle sayıyordu (`prefabrik_liste.model_motor` › `t_orta`), çizim ise 3'lü H basıyordu.
    Panonun ortasındaki H'ın geçen duvarını döndürür, değilse None. Ek toleransı listeninki (geçen duvarın yarı kalınlığı + 3,5 cm). Kapsam
    D-105'in kapsamı: T panonun ortasında (Lokman, 15 Kasım 2026 08:51:58: "125,5 cm ise ve böleceğimiz pano tam ortaya geliyorsa"; kart 09:14:09
    "Evet, 15 yerin hepsinde": 122,5'lik panoda bir uç dik duvarın yüzünde, orta 1,5 cm kayık) → `ORTADAKI_H_PAYI_CM`. Panonun ortasında olmayan
    eksiz T'deki H (TK-03'ün üç yeri) Lokman'ın sözünde yok, dokunulmaz. Duvarın ucundaki H (D-29 niş T'si, D-96: iki duvar uç uca) ve geçen
    duvarı bulunmayan H dokunulmaz. Yalnız okur."""
    kol_x = hb.rot % 180 == 0                                 # kol x yönünde: geçen duvar düşey (yon y)
    hat, konum = (hb.x, hb.y) if kol_x else (hb.y, hb.x)
    for t in plan.duvarlar:
        if t.yon != ("y" if kol_x else "x") or abs(t.c - hat) > t.h + 1e-6:
            continue
        if not (t.p0 + t.h + 1e-6 < konum < t.p1 - t.h - 1e-6):
            continue
        if any(abs(p.a1 - konum) <= t.h + 3.5 for p in t.panolar[:-1]):
            continue
        if any(p.a0 - 1e-6 <= konum <= p.a1 + 1e-6 and abs(konum - (p.a0 + p.a1) / 2.0) <= ORTADAKI_H_PAYI_CM + 1e-6 for p in t.panolar):
            return t
    return None


ORTADAKI_H_PAYI_CM = 1.5      # BK-38 (D-105): T'nin panonun ortasından en çok kayması (122,5'lik panoda 62,75 / 59,75)


def tek_pano_araliklari(plan: "Plan", d: "Duvar") -> list:
    """D-92: duvarın panolarını sırayla gruplar (her grup bir liste). Açıklıksız, karkaslı olmayan, uç uca panolar bir aralıktır; aralığı T eki
    (dik duvarın ekseni ekte), açıklıklı pano (pencere, kapı, geçiş, kubbe), karkaslı pano ve duvardaki boşluk keser. Açıklıklı ve karkaslı
    pano kendi başına bir gruptur. Yalnız okur."""
    ps = sorted(d.panolar, key=lambda p: p.a0)
    dikler = [d2 for d2 in plan.duvarlar if d2.yon != d.yon]
    t_var = lambda v: any(abs(d2.c - v) < 1.0 and min(d2.a0, d2.a1) - 20 <= d.c <= max(d2.a0, d2.a1) + 20 for d2 in dikler)
    acik = lambda p: not p.aciklar and not p.karkasli
    cik, i = [], 0
    while i < len(ps):
        j = i
        if acik(ps[i]):
            while j + 1 < len(ps) and abs(ps[j].a1 - ps[j + 1].a0) < 0.6 and not t_var(ps[j].a1) and acik(ps[j + 1]):
                j += 1
        cik.append(ps[i:j + 1])
        i = j + 1
    return cik


def _tek_ozel_pano(plan: "Plan", ayna_y: bool) -> list:
    """D-92 (BK-30, PC-39): tek özel pano kuralı. Lokman, 14 Kasım 2026 13:24: "125,5 daha büyük bir ölçü varsa 125,5 ölçüsünü çıkar kalanı
    özel pano olarak ekle"; 13:21: "durduk yere hiç bir şey yokken 62,75 pano bölmeyiz"; kart 14:05:21 "Okuma 2: duvar boyunca" ("İki köşe ya
    da T arasında 125,5'ler çıkar, kalan tek özel pano olur; pencereli panolar yerinde kalır."). Dış ve iç duvarda.

    Aralıklar `tek_pano_araliklari`'ndan. Aralıkta en az iki tam olmayan pano (boy < `TEK_PANO_TAM_ESIGI_CM`) varsa aralık yeniden dizilir:
    boy aks üstünden ölçülür (uç, dik duvarın eksenine ya da duvarın aks ucuna `TEK_PANO_EKSEN_PAYI_CM` içindeyse oradan; köşe ve T payı
    gerçek uçta kalır), 125,5'ler çıkar, kalan tek özel pano olur. Kalan dizilimin sonundadır ("dizilim_sonu"; arka-solda düşey duvarda ön
    uçta; Lokman, kart 14:27:09 "Montaj köşesinden uzak uçta"). Kısa kalan parça (ör. 9,5 cm) silinmez, pano kalır (soru açık; 20 cm'den kısa panoya
    Motor'un var olan uyarısı düşer); kalan köşe ya da T payından kısaysa (pano boyu ≤ 0 olurdu) açık hata (K21). "En az iki tam olmayan
    pano" koşulu Lokman'ın kartıdır (14:55:45 "A: Yerinde kalsın": tek özel pano yerinde kalır); eşikler eskizindir (D-92 › Varsayım). Açıklıklı panolar, dış ölçü ve odalar değişmez; paftadan
    gelen dayanak ekleri (`dis_pano_dayanagi`, `son_aks`) aralığın içindeyse yeniden dizilir. Önce ve sonra aynıysa aralığa dokunulmaz. Dönüş:
    değişen aralıklar ({duvar, once, sonra}; boylar cm, duvar sırasıyla). Algoritma eskizle (`Havuz_Standart_Pano/tek_pano_kurali/
    eskiz2_okuma.py`, okuma "duvar") birebirdir; Lokman seçimini o eskizle yaptı."""
    acik = lambda p: not p.aciklar and not p.karkasli
    tam = lambda p: p.boy >= TEK_PANO_TAM_ESIGI_CM
    kisa = lambda d, p: f"Duvar {d.id}: {p.boy} cm'lik çok kısa pano (özel pano kuralı doğrulanmalı)"   # `_kur`'un pano döngüsündeki yazı
    cik = []
    for d in plan.duvarlar:
        if len(d.panolar) < 2:
            continue
        eksenler = [d.a0, d.a1] + [d2.c for d2 in plan.duvarlar
                                   if d2.yon != d.yon and min(d2.a0, d2.a1) - 1 <= d.c <= max(d2.a0, d2.a1) + 1]
        eksen = lambda v: min(eksenler, key=lambda a: abs(a - v)) if min(abs(a - v) for a in eksenler) <= TEK_PANO_EKSEN_PAYI_CM else v
        yeni, degisti = [], False
        for grup in tek_pano_araliklari(plan, d):
            if not acik(grup[0]) or sum(1 for p in grup if not tam(p)) < 2:
                yeni += grup
                continue
            a0, a1 = grup[0].a0, grup[-1].a1
            e0 = eksen(a0)
            nom = round(eksen(a1) - e0, 4)
            k = int(nom // MOD + 1e-9)
            kalan = round(nom - k * MOD, 4)
            boylar = [MOD] * k + ([kalan] if kalan > 0.01 else [])
            if d.yon == "y" and ayna_y:                       # arka-sol: dizilim arkadan başlar, sonu gerçek çerçevede ön (küçük y)
                boylar = boylar[::-1]
            sinirlar, x = [a0], e0
            for b in boylar[:-1]:
                x += b
                sinirlar.append(round(x, 6))
            sinirlar.append(a1)
            parca = [Pano(d, u, v) for u, v in zip(sinirlar, sinirlar[1:])]
            if any(p.boy <= 1e-6 for p in parca):            # kalan köşe ya da T payından kısa: pano dik duvarın içine taşar (K21)
                raise IsEmriHatasi(f"dizilim.tek_ozel_pano: duvar {d.tur} {d.yon} {d.c:g}'de aks üstünde kalan {kalan:g} cm köşe ya da T "
                                   f"payından kısa ({min(p.boy for p in parca):g} cm'lik pano olurdu); kısa parçanın kuralı yok (D-92 › Açık), "
                                   f"kural bu duvarda uygulanamaz")
            once, sonra = [round(p.boy, 2) for p in grup], [round(p.boy, 2) for p in parca]
            if once == sonra:
                yeni += grup
                continue
            yeni += parca
            degisti = True
            cik.append({"duvar": f"{d.tur} {d.yon} {d.c:g}", "once": once, "sonra": sonra})
            for p in grup:                                    # Motor'un kısa pano uyarısı planın son panolarını söyler (K16)
                if p.boy < 20 - 1e-9 and kisa(d, p) in plan.uyarilar:
                    plan.uyarilar.remove(kisa(d, p))
            plan.uyarilar += [kisa(d, p) for p in parca if p.boy < 20 - 1e-9]
        if degisti:
            d.panolar = yeni                                  # duvar boyunca sıralı (aynalanan düşey duvar da `_aynala_y`'den sonra sıralı)
    return cik


def pano_harcamasi(boylar) -> float:
    """D-108: parçaların harcadığı pano (Lokman, 15 Kasım 2026 22:04: "eğer yarısı olan 62,75 den büyük bir sayı alırsan o tam pano
    sayılır"): 62,75'ten büyük parça 1, 62,75 ve küçüğü 0,5."""
    return sum(1.0 if b > YARIM_PANO_CM + 1e-6 else 0.5 for b in boylar)


def _ic_duvar_dis_ucu(plan: "Plan") -> list:
    """D-108 (BK-41, PC-44): iç duvarın dış duvar ucunda kalan parça. Lokman, 15 Kasım 2026 22:04 (67 m² banyosunun 120,5 + 64,75'i):
    "bizim standart panomuz 125,5 cm eğer yarısı olan 62,75 den büyük bir sayı alırsan o tam pano sayılır"; 22:21:41: "standart aks
    düzenimizi bozma sadece sen orada yanlış ölçü vermiştin ... aynı akstaki 60'lık duvarlar köşe yerleşim planı/kuralından dolayı 5'er
    santim kesilir ve 59,75 ile başlar wc"; kart 22:28:26 "Doğru, 59,75 başta" (soru: "Banyonun yan duvarları bu eskizdeki gibi olsun mu?";
    seçeneğin metni: "İç duvar dış duvardan 62,75'ten küçük parçayla başlar, 125,5 öteki köşeye gider. Bugün yalnız 67 m² değişir.").

    Aralıklar `tek_pano_araliklari`'ndan (açıklıklı ve karkaslı pano, T eki ve boşluk keser). Yalnız bir ucu dış duvarın iç yüzünde olan,
    açıklıksız iç duvar aralığı denetlenir. Aralıkta 62,75'ten büyük en az iki eksik parça (125,5'ten kısa pano; kartın Okuma 1'i) varsa ve
    yeni dizilim `pano_harcamasi`'na göre daha az pano harcıyorsa (ör. 120,5 + 64,75 = 2 pano; 59,75 + 125,5 = 1,5 pano) aralık yeniden
    dizilir: 125,5'ler öteki uçtan dizilir, kalan parça dış duvar ucundadır. Öteki uçta boy D-92 gibi aks üstünden ölçülür (uç dik duvarın
    eksenine `TEK_PANO_EKSEN_PAYI_CM` içindeyse oradan; köşe ve T payı uçtaki panodan düşer, ekler ızgara aksında kalır; Lokman 22:21:41
    "standart aks düzenimizi bozma"; kart 16 Kasım 2026 08:24:27 "T'nin aksından: 122,5 + 62,75"). Fazla harcamayan aralığa dokunulmaz. Kalan 0,05 cm'den kısa ama sıfır değilse aralığa dokunulmaz
    (kıymık pano yok, komşu pano 125,5'i aşmaz). İki ucu da dış duvarda ya da hiçbir ucu dış duvarda olmayan aralık bu kuralın dışındadır
    (D-108 › Açık). Dış duvar, açıklıklı pano, dış ölçü ve odalar değişmez. 20 cm'den kısa yeni panoya Motor'un kısa pano uyarısı düşer.
    Dönüş: değişen aralıklar ({duvar, once, sonra}; boylar cm, duvar sırasıyla)."""
    kisa = lambda d, p: f"Duvar {d.id}: {p.boy} cm'lik çok kısa pano (özel pano kuralı doğrulanmalı)"   # `_kur`'un pano döngüsündeki yazı
    cik = []
    for d in plan.duvarlar:
        if d.tur != "ic" or len(d.panolar) < 2:
            continue
        yuzler = [d2.c + s * d2.h for d2 in plan.duvarlar if d2.tur == "dis" and d2.yon != d.yon
                  and min(d2.p0, d2.p1) - d2.h - 1 <= d.c <= max(d2.p0, d2.p1) + d2.h + 1 for s in (-1, 1)]
        dis_uc = lambda v: any(abs(v - f) < IC_DUVAR_YUZ_PAYI_CM for f in yuzler)
        eksenler = [d.a0, d.a1] + [d2.c for d2 in plan.duvarlar
                                   if d2.yon != d.yon and min(d2.a0, d2.a1) - 1 <= d.c <= max(d2.a0, d2.a1) + 1]
        eksen = lambda v: min(eksenler, key=lambda a: abs(a - v)) if min(abs(a - v) for a in eksenler) <= TEK_PANO_EKSEN_PAYI_CM else v
        eksik = lambda p: YARIM_PANO_CM + 1e-6 < p.boy < MOD - 1e-6
        yeni, degisti = [], False
        for grup in tek_pano_araliklari(plan, d):
            if len(grup) < 2 or grup[0].aciklar or grup[0].karkasli or sum(1 for p in grup if eksik(p)) < 2:
                yeni += grup
                continue
            a0, a1 = grup[0].a0, grup[-1].a1
            u0, u1 = dis_uc(a0), dis_uc(a1)
            if u0 == u1:
                yeni += grup
                continue
            once = [round(p.boy, 2) for p in grup]
            e = eksen(a1) if u0 else eksen(a0)                # öteki ucun aksı (köşe ya da T payı uçtaki panodan düşer)
            nom = round(abs(e - (a0 if u0 else a1)), 6)       # dış duvarın iç yüzünden öteki ucun aksına
            k = int(nom // MOD + 1e-9)
            kalan = round(nom - k * MOD, 6)
            if 1e-6 < kalan < 0.05:                           # kıymık: kalan pano olmaz, komşusu 125,5'i aşardı (D-69); dokunulmaz
                yeni += grup
                continue
            if u0:                                            # kalan a0'da (dış duvar ucu); 125,5'ler öteki ucun aksından geriye
                ekler = [round(e - MOD * i, 6) for i in range(k, 0, -1)]
            else:                                             # kalan a1'de; 125,5'ler öteki ucun aksından ileri
                ekler = [round(e + MOD * i, 6) for i in range(1, k + 1)]
            ekler = [x for x in ekler if a0 + 1e-6 < x < a1 - 1e-6]
            sinirlar = [a0] + ekler + [a1]
            parca = [Pano(d, u, v) for u, v in zip(sinirlar, sinirlar[1:])]
            sonra = [round(p.boy, 2) for p in parca]
            if (any(p.boy <= 1e-6 or p.boy > MOD + 1e-6 for p in parca)
                    or pano_harcamasi([p.boy for p in parca]) >= pano_harcamasi([p.boy for p in grup]) - 1e-9):
                yeni += grup                                  # fazla harcamayan aralık: aks düzeni aynen
                continue
            yeni += parca
            degisti = True
            cik.append({"duvar": f"{d.tur} {d.yon} {d.c:g}", "once": once, "sonra": sonra})
            for p in grup:                                    # Motor'un kısa pano uyarısı planın son panolarını söyler (K16)
                if p.boy < 20 - 1e-9 and kisa(d, p) in plan.uyarilar:
                    plan.uyarilar.remove(kisa(d, p))
            plan.uyarilar += [kisa(d, p) for p in parca if p.boy < 20 - 1e-9]
        if degisti:
            d.panolar = yeni
    return cik


def _t_eki_var(plan: "Plan", d: "Duvar", v: float) -> bool:
    """`tek_pano_araliklari`'nın T denetimi: dik bir duvarın ekseni duvarın `v` noktasında ve o duvar bu duvara değiyor."""
    return any(abs(d2.c - v) < 1.0 and min(d2.a0, d2.a1) - 20 <= d.c <= max(d2.a0, d2.a1) + 20 for d2 in plan.duvarlar if d2.yon != d.yon)


def _t_noktalari(plan: "Plan", d: "Duvar") -> list:
    """Duvara değen dik duvarların eksenleri (T ve köşe), pano ekinde olsun ya da panonun ortasında (çektirme U'lu T) olsun. Yalnız okur."""
    return sorted(d2.c for d2 in plan.duvarlar if d2.yon != d.yon and min(d2.a0, d2.a1) - 20 <= d.c <= max(d2.a0, d2.a1) + 20)


def _yerinde_kalan_pencere(plan: "Plan"):
    """D-124 (D-121'in istisnası; Lokman, 17 Kasım 2026 08:35:02): "banyo ebeveyn banyo wc tuvalet yani vasistas pencresi ne varsa onlar
    kendi konumlarında kalacak ortalamıyacaksın". Pencere iki durumda yerinde kalır: odası ıslak hacimse (türü yükleme listesinin ıslak
    hacim türlerinden: `kurallar/liste/prefabrik.json › islak_hacim`, Lokman 13 Ekim; WC ve ebeveyn banyosu Motor'da `banyo` türündedir) ya da
    pencere vasistassa (pencere kataloğunda türü vasistas olan her ölçü, `kurallar/pencere/pencereler.json`: 60x40, 100x60, 50x50, 60x60,
    30x30; sözdeki "ne varsa"). Sözdeki "yani" iki okumayı eşitler; Motor ikisini birlikte uygular: ıslak hacmin 120'lik penceresi de, kuru
    odanın vasistası da yerinde kalır. Dönüş: Acilim → bool."""
    vasistas = {m["olcu"].lower() for m in PENCERE_VT["modeller"] if m.get("tur") == "vasistas"}
    kitap = json.loads((Path(__file__).resolve().parents[1] / "kurallar" / "liste" / "prefabrik.json").read_text(encoding="utf-8"))
    islak = set(kitap["kurallar"]["islak_hacim"]["deger"])
    turu = {ad: m.tur for ad, m in plan.mahaller.items()}
    return lambda a: (a.olcu or "").lower() in vasistas or turu.get(a.mahal) in islak


def _dik_duvar_pencere(plan: "Plan", makas_ekseni: str, cati_tipi=None) -> list:
    """D-121 (BK-52, PC-46): makasa dik dış duvarda pencere odanın duvar parçasının tam ortasında. Lokman, 16 Kasım 2026 20:56:44:
    "makas yönündeki akslar çok önemli makasları o akslara oturtuyoruz ama makas yönüne dik olan akslar kayabilir ama yine kurallı kaysın";
    örnek 20:50:02 (60 m² küçük yatak odası): "120/180 penceresini tam ortaya al yani 125,5 + 62,75 = 188,25 / 2 = 94,125 sağına ve soluna
    koy bu panoları". Kartlar: 21:14:20 "Okuma 1: aks kaymaz, yarım pano olur" (makasın oturduğu saçak duvarı bu kuralın dışında);
    21:15:33 "Her zaman tam ortada"; 21:36:53 "B) 125,5 pencere yanında, kalan uçta"; 21:38:12 "Yalnız yeni çizilen evlere" (anahtar).

    Makas x'i geçiyorsa (`cati.makas_ekseni` x, varsayılan) makas y boyunca uzanan saçak duvarlarına oturur; makasa dik duvar x boyunca
    uzanan dış duvardır (ön ve arka). Duvar parçası: pencereli panonun iki yanındaki açıklıksız aralıklar (`tek_pano_araliklari`), duvarın
    ucuna ya da bir T ekine kadar. Parçada başka açıklık ya da karkaslı pano varsa (T'siz bitişik), pencere panodan genişse (125,5 değil) ya
    da pencereli pano karkaslıysa dokunulmaz (VARSAYIM V1, V2; BK-52). Ortalama pano koordinatıyla: parçanın iki ucunun (köşe payı ya da T
    aksı) ortası; 60 m²'de 10 ile 323,75 arası. Yan 125,5 ya da kısaysa tek pano; uzunsa pencerenin yanına 125,5'ler, kalan parça uçta
    (köşede ya da T'de). Pencere ortadan 0,05 cm'den az kaçıksa ya da kalan 0,05 cm'den kısa ama sıfır değilse (kıymık; komşusu 125,5'i
    aşardı, D-69) dokunulmaz. Parçanın içinde panonun ortasına düşen bir T varsa (çektirme U'lu T; parça iki odayı kapsar) dokunulmaz
    (VARSAYIM V6; geometri hakemi, PA-21 banyosu). Kırma çatıda makasa dik duvar da makas taşır (ana ve kısa makas, BK-46): kural
    uygulanmaz, uyarı yazılır (VARSAYIM V7; Lokman'ın sözü "makasları o akslara oturtuyoruz"). Ortalanmayan her pencere için uyarı
    yazılır (K16). Islak hacmin ve vasistasın penceresi kurala girmez, yerinde kalır (D-124, `_yerinde_kalan_pencere`; uyarı yazılmaz:
    sapma değil, kuraldır). Dış ölçü, odalar, T ekleri ve saçak duvarları değişmez. Dönüş: değişen parçalar ({duvar, once, sonra})."""
    kisa = lambda d, p: f"Duvar {d.id}: {p.boy} cm'lik çok kısa pano (özel pano kuralı doğrulanmalı)"   # `_kur`'un pano döngüsündeki yazı
    acik = lambda g: not g[0].aciklar and not g[0].karkasli
    yerinde = _yerinde_kalan_pencere(plan)                   # D-124: ıslak hacim ve vasistas penceresi ortalanmaz
    ortalanmadi = lambda d, w, neden: plan.uyarilar.append(f"Duvar {d.id}: pencere ({w.a0:g}–{w.a1:g}) ortalanmadı; {neden} (D-121)")
    cik = []
    if cati_tipi == "kirma":
        plan.uyarilar.append("dizilim.dik_duvar_pencere: kırma çatıda makasa dik duvar da makas taşır; pencereler ortalanmadı (D-121)")
        return cik
    for d in plan.duvarlar:
        if d.tur != "dis" or d.yon != makas_ekseni:
            continue
        tler = _t_noktalari(plan, d)
        gruplar = tek_pano_araliklari(plan, d)
        yeni_gruplar, degisti = list(gruplar), False
        for gi, g in enumerate(gruplar):
            w = g[0]
            if len(g) != 1 or w.acilim is None or w.acilim.tur != "pencere":
                continue
            if yerinde(w.acilim) and not w.ek_acilimlar:     # ek açıklıklı pano aşağıda uyarıyla kalır (K16)
                continue
            if w.ek_acilimlar or w.karkasli or abs(w.boy - MOD) > 1e-6:
                ortalanmadi(d, w, "pencereli pano tek pano (125,5) değil ya da karkaslı")
                continue
            yanlar, gecerli = [], True
            for yon in (-1, 1):                               # sol (−1) ve sağ (+1) yan
                sinir = w.a0 if yon < 0 else w.a1
                j = gi + yon
                kom = gruplar[j] if 0 <= j < len(gruplar) else None
                bitisik = kom is not None and abs((kom[-1].a1 if yon < 0 else kom[0].a0) - sinir) < 0.6
                if not bitisik or _t_eki_var(plan, d, sinir):
                    yanlar.append([])                         # pencere duvarın ucunda ya da T ekinde
                    continue
                if not acik(kom):
                    gecerli = False                           # aynı parçada başka açıklık: dokunulmaz (V1)
                    break
                uc = kom[0].a0 if yon < 0 else kom[-1].a1
                k2 = j + yon
                otesi = gruplar[k2] if 0 <= k2 < len(gruplar) else None
                if otesi is not None and abs((otesi[-1].a1 if yon < 0 else otesi[0].a0) - uc) < 0.6 and not _t_eki_var(plan, d, uc):
                    gecerli = False
                    break
                yanlar.append(kom)
            if not gecerli:
                ortalanmadi(d, w, "oda duvarında başka açıklık var")
                continue
            a = yanlar[0][0].a0 if yanlar[0] else w.a0
            b = yanlar[1][-1].a1 if yanlar[1] else w.a1
            m = (a + b) / 2.0
            if any(a + 0.6 < t < b - 0.6 for t in tler):
                ortalanmadi(d, w, "oda duvarı panonun ortasındaki T'de bitiyor")
                continue
            if abs(m - (w.a0 + w.a1) / 2.0) < 0.05:
                continue
            q0, q1 = round(m - MOD / 2.0, 6), round(m + MOD / 2.0, 6)
            s_ = round(q0 - a, 6)
            k = int(s_ // MOD + 1e-9) if s_ > MOD + 1e-6 else 0
            kalan = round(s_ - k * MOD, 6)
            if s_ < 0.05 or 1e-6 < kalan < 0.05:
                plan.uyarilar.append(f"Duvar {d.id}: pencere ({w.a0:g}–{w.a1:g}) ortalanmadı; yan {s_:g} cm kıymık pano bırakırdı (D-121)")
                continue
            sinirlar = sorted({round(a, 6), q0, q1, round(b, 6)} | {round(q0 - MOD * i, 6) for i in range(1, k + 1)}
                              | {round(q1 + MOD * i, 6) for i in range(1, k + 1)})
            parca = [Pano(d, u, v) for u, v in zip(sinirlar, sinirlar[1:])]
            for p in parca:
                if abs(p.a0 - q0) < 1e-6:
                    p.acilim = w.acilim
            if any(p.boy <= 1e-6 or p.boy > MOD + 1e-6 for p in parca):
                ortalanmadi(d, w, "yeni dizilim kurulamadı")
                continue
            once = [round(p.boy, 3) for p in yanlar[0] + [w] + yanlar[1]]
            yeni_gruplar[gi], degisti = parca, True
            if yanlar[0]:
                yeni_gruplar[gi - 1] = []
            if yanlar[1]:
                yeni_gruplar[gi + 1] = []
            for p in yanlar[0] + yanlar[1]:
                if p.boy < 20 - 1e-9 and kisa(d, p) in plan.uyarilar:
                    plan.uyarilar.remove(kisa(d, p))
            plan.uyarilar += [kisa(d, p) for p in parca if p.boy < 20 - 1e-9]
            cik.append({"duvar": f"{d.tur} {d.yon} {d.c:g}", "once": once, "sonra": [round(p.boy, 3) for p in parca]})
        if degisti:
            d.panolar = [p for g in yeni_gruplar for p in g]
    return cik


MAKAS_AKSI_IZGARASI_CM = MOD / 2.0   # D-121 kart 21:14:20 "Okuma 1": saçak duvarında ek tam ya da yarım aksta (125,5 ve 62,75)


def makas_aksi_denetimi(plan: "Plan", makas_ekseni: str = "x", cati_tipi=None) -> list:
    """D-121 hakemi (BK-52; Lokman, 16 Kasım 2026 20:56:44 "makas yönündeki akslar çok önemli makasları o akslara oturtuyoruz", kart
    21:14:20 "Okuma 1: aks kaymaz, yarım pano olur"): makasın oturduğu saçak duvarlarının (makas x'i geçiyorsa y boyunca uzanan dış duvarlar)
    bütün pano ekleri tek bir 62,75'lik ızgaradadır: ek tam aksta ya da yarım aksta olur, ek aksa kaymaz. Kırma çatıda makasa dik duvar da
    makas taşır (ana ve kısa makas, BK-46): onun ekleri de kendi yönünde ayrı bir ızgarada denetlenir (VARSAYIM V7). Izgaranın başı eklerin
    en çoğunu tutan ektir. Yalnız okur, planı değiştirmez. Dönüş: ızgara dışında kalan her ek için bir bulgu yazısı (boşsa kural sağlanıyor)."""
    m = MAKAS_AKSI_IZGARASI_CM
    disarida = lambda e, k: min((e - k) % m, m - (e - k) % m) > 0.05
    sy = "y" if makas_ekseni == "x" else "x"
    cik = []
    for yon in [sy] + ([makas_ekseni] if cati_tipi == "kirma" else []):
        ekler = sorted({round(p.a0, 3) for d in plan.duvarlar if d.tur == "dis" and d.yon == yon for p in d.panolar[1:]})
        if not ekler:
            continue
        bas = min(ekler, key=lambda k: (sum(1 for e in ekler if disarida(e, k)), k))
        ad = "Saçak duvarında" if yon == sy else "Kırma çatının makasa dik duvarında"
        cik += [f"{ad} pano eki {yon} = {e:g} cm makas aksı ızgarasının dışında ({bas:g} ± 62,75k); makas aksı kaymaz (D-121)"
                for e in ekler if disarida(e, bas)]
    return cik


def genis_pano_denetimi(plan: "Plan") -> None:
    """D-69 (BK-26; Lokman, 7 Kasım 2026 14:33): 125,5 aks aralığını aşan pano ancak içinde pencere ya da kapı gibi bir boşlukla olur.
    Panodan geniş pencere için iki tam pano (251) birleşir, boşluk ortadadır (BK-13); karkaslı kaplama panosu (D-46) ve kubbenin tabanı da
    açıklık taşır. Açıklıksız pano en çok 125,5'tir. Planın son hâlinde bütün duvarların (dış ve iç) panoları denetlenir; aykırı pano açık
    hatadır (K21), Motor onu sessizce bölmez ya da kısaltmaz. Yalnız denetler: kurala uyan planı değiştirmez (çizim ve liste bayt bayt aynı)."""
    aykiri = [p for d in plan.duvarlar for p in d.panolar if p.boy > MOD + 1e-6 and not p.aciklar]
    if aykiri:
        yazi = "; ".join(f"{'dış' if p.duvar.tur == 'dis' else 'iç'} duvar {p.duvar.id} ({p.duvar.yon} boyunca, eksen {p.duvar.c:g}) "
                         f"{p.a0:g}–{p.a1:g}, boy {p.boy:g}" for p in aykiri[:4])
        raise IsEmriHatasi(f"125,5'i aşan açıklıksız pano ({len(aykiri)} adet: {yazi}{' …' if len(aykiri) > 4 else ''}); 125,5 aks aralığını "
                           "aşan pano ancak içinde pencere ya da kapı gibi bir boşlukla olur (D-69)")


def _kubbe_geometrisi(plan: "Plan", kubbe_panolari: list) -> None:
    """İE-29 PR-2: kubbelerin plan geometrisi, gerçek çerçevede (aynadan sonra). Düz duvar boyunca u, dış yüzden dışarı s (s = 0 dış yüz,
    −T_DIS iç yüz). Dış çizgi tabanda 251, önde 133,78, çıkma 58,61; 45° yan panonun iç yüzü düz duvarın iç yüzünü ve ön panonun iç yüzünü
    10·(√2 − 1) = 4,14 içeride keser (ön pano 125,5 = 133,78 − 2 × 4,14; paftadaki gibi). Yan pano 79 (dış kenarı tabandan 79/√2 = 55,86
    çıkar; ön köşedeki açılı köşe direği kalanı doldurur). Kubbenin içi (iç çizgiyle düz duvarın iç yüzü arası) mahalin net alanına girer
    (`Mahal.ek`); gövde (`Mahal.poly`, çatının ayak izi) değişmez. Kubbenin çatısı (D-54): kubbe duvarı 203 cm; tepe düz duvarda kubbenin
    ortasında, kubbe duvarının üstünden 35 cm; üç yüzün saçağı kubbenin dış çizgisinden 18,5 cm dışarıda (`kubbe_sacagi`; görünüşte
    `cephe_gorunus._kubbe_gorunusu`)."""
    K, t, r2 = KUBBE, T_DIS, math.sqrt(2.0)
    c, yb = K["cikma_cm"], K["yan_pano_cm"] / r2
    k2 = t * (r2 - 1.0)
    for p, kb in kubbe_panolari:
        d, n = p.duvar, p.acilim.disari_normal
        sg = 1.0 if n[0] == "+" else -1.0
        yuz = d.c + sg * d.h
        t0, t1 = p.a0, p.a1
        tm = (t0 + t1) / 2.0
        P = (lambda u, s_, yuz=yuz, sg=sg: (round(u, 6), round(yuz + sg * s_, 6))) if d.yon == "x" else \
            (lambda u, s_, yuz=yuz, sg=sg: (round(yuz + sg * s_, 6), round(u, 6)))
        V = (lambda du, ds: (du, sg * ds)) if d.yon == "x" else (lambda du, ds: (sg * ds, du))
        dis = [P(t0, 0), P(t0 + c, c), P(t1 - c, c), P(t1, 0)]
        ic = [P(t0 + k2, -t), P(t0 + c + k2, c - t), P(t1 - c - k2, c - t), P(t1 - k2, -t)]
        bant = dis + [P(t1, -t)] + ic[::-1] + [P(t0, -t)]
        h2 = t / r2
        on_e = K["on_pano_cm"] / 2.0
        panolar = [
            {"tur": "yan", "boy": K["yan_pano_cm"], "pencere": kb.get("yan_pencere", K["yan_pencere"]).replace("/", "x"),
             "dis_kenar": (P(t0, 0), P(t0 + yb, yb)), "ic_kenar": (P(t0 + h2, -h2), P(t0 + yb + h2, yb - h2)),
             "orta": P(t0 + yb / 2 + h2 / 2, yb / 2 - h2 / 2), "boyunca": V(1 / r2, 1 / r2), "disari": V(-1 / r2, 1 / r2)},
            {"tur": "on", "boy": K["on_pano_cm"], "pencere": kb.get("on_pencere", K["on_pencere"]).replace("/", "x"),
             "dis_kenar": (P(tm - on_e, c), P(tm + on_e, c)), "ic_kenar": (P(tm - on_e, c - t), P(tm + on_e, c - t)),
             "orta": P(tm, c - t / 2), "boyunca": V(1.0, 0.0), "disari": V(0.0, 1.0)},
            {"tur": "yan", "boy": K["yan_pano_cm"], "pencere": kb.get("yan_pencere", K["yan_pencere"]).replace("/", "x"),
             "dis_kenar": (P(t1 - yb, yb), P(t1, 0)), "ic_kenar": (P(t1 - yb - h2, yb - h2), P(t1 - h2, -h2)),
             "orta": P(t1 - yb / 2 - h2 / 2, yb / 2 - h2 / 2), "boyunca": V(1 / r2, -1 / r2), "disari": V(1 / r2, 1 / r2)}]
        for q in panolar:                                    # pencere panoya sığmalı (pano payı kadar dar)
            pk = pencere_kurali(q["pencere"])
            if pk.en > q["boy"] - PENCERE_PANO_PAYI_CM + 1e-9:
                raise IsEmriHatasi(f"kubbe {q['tur']} panosu ({q['boy']:g}) {q['pencere']} penceresine dar: {kb}")
        derzler = [(P(t0, 0), P(t0 + h2, -h2)), (P(t0 + yb, yb), P(t0 + yb + h2, yb - h2)), (P(tm - on_e, c), P(tm - on_e, c - t)),
                   (P(tm + on_e, c), P(tm + on_e, c - t)), (P(t1 - yb, yb), P(t1 - yb - h2, yb - h2)), (P(t1, 0), P(t1 - h2, -h2))]
        ic_alan = Polygon(ic)
        m = plan.mahaller[kb["mahal"]]
        m.ek.append(ic_alan)
        m.alan_m2 = unary_union([m.poly] + m.ek).area / 10000.0
        cephe = {"-y": "on", "+y": "arka", "-x": "sol", "+x": "sag"}[n]
        plan.kubbeler.append({"mahal": kb["mahal"], "cephe": cephe, "duvar": d.id, "yon": d.yon, "u0": t0, "u1": t1, "yuz": yuz,
                              "isaret": sg, "dis": dis, "ic": ic, "bant": bant, "panolar": panolar, "derzler": derzler,
                              "ic_alan": [tuple(v) for v in ic_alan.exterior.coords][:-1], "tepe": P(tm, 0), "cikma_cm": c})



def kubbe_sacagi(kb: dict, sacak: float) -> list:
    """D-54 (Lokman, 5 Kasım 2026 10:41: "aynı normal çatı gibi saçak omegası ve saçak sacı geliyor"; 12:05: "kubbenin saçakları 18.5 cm
    olacak"): kubbe çatısının saçak çizgisi, gerçek çerçevede: [düz duvarda sol uç, sol ön köşe, sağ ön köşe, düz duvarda sağ uç]. Üç yüzün
    saçağı kubbenin dış çizgisinden `sacak` (`KUBBE["sacak_cm"]`) dışarıda, köşeler gönye; 45° yan yüzün saçağı düz duvarın dış yüzüne kadar
    uzar (tabandan sacak·√2 dışarıda)."""
    t0, t1, c, sg, yuz = kb["u0"], kb["u1"], kb["cikma_cm"], kb["isaret"], kb["yuz"]
    k = sacak * math.sqrt(2.0)
    P = (lambda u, s_: (round(u, 4), round(yuz + sg * s_, 4))) if kb["yon"] == "x" else (lambda u, s_: (round(yuz + sg * s_, 4), round(u, 4)))
    return [P(t0 - k, 0.0), P(t0 + c + sacak - k, c + sacak), P(t1 - c - sacak + k, c + sacak), P(t1 + k, 0.0)]


BOLME_TURLERI = ("kanat", "sabit", "surgulu", "vasistas")   # D-52: sürgülü (AP-26 280/210: sabit, sürgülü, sürgülü, sabit) ve vasistas (50/50)


def bolmeler_dogrula(bolmeler, en: float, kaynak=None) -> tuple:
    """İE-29: pencerenin bölmeleri (veri tabanının `modeller[].bolmeler` biçimi; dışarıdan bakınca soldan sağa): [{"tur": kanat | sabit |
    surgulu | vasistas, "en_cm", "mentese": sol | sag (yalnız kanatta), "yon": sol | sag (yalnız sürgülüde, sürüldüğü yan; D-52)}]; enlerin
    toplamı pencerenin eni. Vasistas (D-52) alttan menteşeli, üstten açılır. Yanlış yazılan açık hata (K21)."""
    if not isinstance(bolmeler, list) or not bolmeler:
        raise IsEmriHatasi(f"bolmeler soldan sağa bölmelerin listesi olur: {kaynak}")
    out = []
    for b in bolmeler:
        if not isinstance(b, dict) or b.get("tur") not in BOLME_TURLERI or set(b) - {"tur", "en_cm", "mentese", "yon"} \
                or not isinstance(b.get("en_cm"), (int, float)) or isinstance(b.get("en_cm"), bool) or b["en_cm"] <= 0 \
                or (b["tur"] == "kanat") != ("mentese" in b) or b.get("mentese", "sol") not in ("sol", "sag") \
                or (b["tur"] == "surgulu") != ("yon" in b) or b.get("yon", "sol") not in ("sol", "sag"):
            raise IsEmriHatasi(f"bölme {{\"tur\": kanat | sabit | surgulu | vasistas, \"en_cm\", \"mentese\": sol | sag (yalnız kanatta), \"yon\": sol | sag "
                               f"(yalnız sürgülüde)}} olur: {b} ({kaynak})")
        out.append(dict(b))
    if abs(sum(float(b["en_cm"]) for b in out) - float(en)) > 1e-6:
        raise IsEmriHatasi(f"bölmelerin enleri toplamı pencerenin eni ({en:g}) olmalı: {kaynak}")
    return tuple(out)


KOSE_KOLONU_YAKIN_CM = 11.0   # D-38: köşeye bu uzaklıktan yakın bir dikme varsa (İş Emri'nde yazılı) yenisi eklenmez
KOSE_HIZA_CM = 6.0            # açık kenar çizgisinin mahalin dış ölçüsüne uzaklığı (ağız aksta, dış yüz 5 cm dışarıda)


def _kose_kolonlari(plan: "Plan") -> None:
    """D-38 (Lokman, 31 Ekim 2026 15:08): "kirişlerin birleştiği yerde kolon gelir ... hiçbir zaman kirişler askıda kalmaz". Gövdenin içindeki
    açık mahalin (balkon, köşe verandası) birbirine dik iki açık kenarı bir köşede birleşiyorsa o köşeye 10 × 10 dikme konur; dış yüzleri
    mahalin dış ölçüsüyle aynı hizada (PK-01'in ve katalog evlerinin köşe dikmesi gibi). İş Emri'nde o köşede dikme yazılıysa yenisi eklenmez.
    Taşan veranda kendi kolonlarıyla gelir (`_dis_verandalar`). Dikme planın `dikmeler`'ine girer: çizim, liste, 3B model ve rehber oradan okur."""
    from shapely.geometry import Point
    k = VERANDA_KOLON_CM
    for m in plan.mahaller.values():
        if not m.acik or m.poly is None or m.poly.is_empty:
            continue
        ic = m.poly.buffer(1.0)
        yatay, dusey = {}, {}                                   # açık kenar çizgisi → kapladığı aralık
        for (x0, y0, x1, y1) in plan.acik_kenarlar:
            if not ic.contains(Point((x0 + x1) / 2, (y0 + y1) / 2)):
                continue
            if abs(y0 - y1) < 1e-6:
                a = yatay.setdefault(round(y0, 6), [math.inf, -math.inf]); a[0], a[1] = min(a[0], x0, x1), max(a[1], x0, x1)
            elif abs(x0 - x1) < 1e-6:
                a = dusey.setdefault(round(x0, 6), [math.inf, -math.inf]); a[0], a[1] = min(a[0], y0, y1), max(a[1], y0, y1)
        vx0, vy0, vx1, vy1 = m.poly.bounds
        for cx, (dy0, dy1) in sorted(dusey.items()):
            for cy, (dx0, dx1) in sorted(yatay.items()):
                X = vx0 if abs(cx - vx0) <= abs(cx - vx1) else vx1
                Y = vy0 if abs(cy - vy0) <= abs(cy - vy1) else vy1
                if abs(cx - X) > KOSE_HIZA_CM or abs(cy - Y) > KOSE_HIZA_CM:
                    continue                                    # açık kenar mahalin dış çizgisinde değil
                if min(abs(dx0 - X), abs(dx1 - X)) > k + KOSE_HIZA_CM or min(abs(dy0 - Y), abs(dy1 - Y)) > k + KOSE_HIZA_CM:
                    continue                                    # iki açık kenar bu köşeye ulaşmıyor
                x0 = X if X == vx0 else X - k
                y0 = Y if Y == vy0 else Y - k
                kutu = (x0, y0, x0 + k, y0 + k)
                if not m.poly.buffer(0.5).contains(box(*kutu)):
                    continue                                    # köşe mahalin içinde değil
                if any(box(*d).distance(Point(X, Y)) < KOSE_KOLONU_YAKIN_CM for d in plan.dikmeler):
                    continue                                    # İş Emri'nde köşede dikme var
                plan.dikmeler.append(kutu)
                plan.kose_kolonlari.append(kutu)


VERANDA_KOLON_CM = 10.0      # veranda dikmesi 10 × 10 (DXF bloğu VERANDA_DIKME_100x100; liste "Özel kutu profil (kolon) 100 × 100")
VERANDA_CATI_TIPLERI = ("besik", "tek_yon", "teras_paneli", "cumba")   # cumba: ana çatının ikinci cumbası (`cati_prefabrik.cumba_dikdortgenleri`)
# D-109 (BK-40, PC-45; Lokman, kart 16 Kasım 2026 08:42:16 "Kolon arası en çok 565 cm"): taşan verandanın dış kenarında kolon ekseni
# arası 565 cm'yi geçerse Motor eşit aralıkla ara kolon koyar (`_gerekli_ara_kolon`). Arşivde (112 veranda) bunu geçen yok; daha kısada pafta
# ara kolon gösteriyorsa İş Emri `ara_kolon` yazar.
VERANDA_KOLON_ARASI_EN_COK_CM = 565.0


def _kolon_eksen_araligi(en: float, ara: int, k: float = VERANDA_KOLON_CM) -> float:
    """Dış kenarda `ara` ara kolonla en büyük kolon ekseni arası (cm): köşe kolonları uçta (ekseni uçtan k / 2), ara kolonlar n + 1 eşit
    parçanın eklerinde (`_dis_verandalar` ile aynı yer)."""
    eksen = [k / 2] + [en * i / (ara + 1) for i in range(1, ara + 1)] + [en - k / 2]
    return max(b - a for a, b in zip(eksen, eksen[1:]))


def _gerekli_ara_kolon(en: float, k: float = VERANDA_KOLON_CM) -> int:
    """D-109: kolon ekseni arası `VERANDA_KOLON_ARASI_EN_COK_CM`'yi geçmeyen en az ara kolon sayısı (52 m² 635,5 → 1; 55 m² 449,25 → 0;
    67 m² 710,25 → 1)."""
    sinir = VERANDA_KOLON_ARASI_EN_COK_CM + 1e-6
    if en - k <= sinir:                                 # ara kolonsuz: iki köşe kolonu
        return 0
    if en / 2 - k / 2 <= sinir:                         # tek ara kolon: ortada
        return 1
    return math.ceil(en / sinir) - 1                    # n ≥ 2: en büyük aralık ortadaki parçalar, en / (n + 1)
# D-52 (İE-30; Lokman 4 Kasım 2026 20:42: "teras ayrı bir teknikle yapılıyor çatı saçağının 10 cm altında çatı paneli olarak kullandığımız bir
# 8 cm genişliğinde C den oluşan panel yapıyoruz üzerine yine Trapez sac araya damlalık atıyoruz yani çatı gibi şekilli değil"; 21:14 "Paftadan,
# ev ev"): verandanın üstü `cati: {tip: teras_paneli, cikma_cm}` → düz panel, üst yüzü ana çatının saçak altı çizgisinin (duvar üstü) 10 cm
# altında, 8 cm kalınlıkta; duvardan `cikma_cm` (paftada P1 ve P2: 140) dışarı, cephe boyunca verandanın eni kadar; makas ve aşık yok.
# D-52 ek (Lokman, 5 Kasım 2026 00:36: "teraslara biraz eğim vereceksin"): panel duvardan dışarı `egim_yuzde` ile iner; üst yüzü duvarda saçak
# altının 10 cm altında kalır. Dış kiriş panelin altında, kolon dış kirişin altında (`veranda.teras_paneli`).
TERAS_PANELI_SACAK_ALTI_CM = 10.0
TERAS_PANELI_KALINLIK_CM = 8.0
TERAS_PANELI_EGIM_SINIRI = 20.0      # % (açık hata üstünde; eğimsiz teras paneli yok)
TERAS_PANELI_DUVAR_ALTI_SINIRI = 50.0   # cm; D-133: `duvar_alti_cm` (panelin üstü duvarda duvar üstünün kaç cm altında; yazılmazsa 10)


VERANDA_D109_ANAHTARLARI = {"nis": "mi", "ara_kolon": "mu"}     # anahtar → soru eki (hata yazısında)
VERANDA_BILINEN_ANAHTARLAR = frozenset({"ad", "tur", "cephe", "bas_cm", "bit_cm", "derinlik_cm", "cati", "alan_m2", "kenar", "kiris", "kolon",
                                        *VERANDA_D109_ANAHTARLARI})   # depodaki İş Emri'lerinde bugün geçenler (15 Kasım 2026)


def _kose_boslugu(plan: "Plan", nm: "Mahal", ad: str, cephe: str, ic: tuple, bas: float, bit: float, sinir) -> dict:
    """D-109 (BK-40; Lokman 15 Kasım 2026 22:10:48 "kiriş olacak ama kolon olmayacak", 22:16:59, 22:17:51 "242,5 tek kiriş 100*100 profil
    olacak yani altında 1 tane daha kolon olmayacak"; eskiz r04 kartı 22:30:06): verandanın `nis`'i gövdedeki köşe boşluğudur (52 m² ve 55 m²
    paftası). Denetim: boşluk dikdörtgen, ağzı verandanın iç kenarında, yalnız bir yanı açık ve o yan verandanın bir yanıyla aynı hatta;
    iç kenarın gövdeye oturmayan kısmı boşluğun ağzı, öteki iç köşe gövdede, yanın uzak ucu gövdenin köşesinde. Döner: `yan` (0 bas, 1 bit),
    `uzak` (yan kirişin gövde köşesindeki ucu), `kutu` (boşluğun kendisi), silinecek açık kenarlar ve köşe kolonu. Nişin köşesine İş Emri
    dikme yazmışsa açık hata (K21; nişte kolon yok: köşesinde, ağzında ve yan kirişin altında)."""
    from shapely.geometry import LineString, Point
    yatay = cephe in ("on", "arka")
    uv = (lambda x, y: (x, y)) if yatay else (lambda x, y: (y, x))      # (cephe boyunca, cepheye dik); kendi tersi
    c = ic[0][1] if yatay else ic[0][0]
    ice = 1.0 if cephe in ("on", "sol") else -1.0
    nx0, ny0, nx1, ny1 = nm.poly.bounds
    if abs(nm.poly.area - (nx1 - nx0) * (ny1 - ny0)) > 1.0:
        raise IsEmriHatasi(f"Veranda {ad}: nişi ({nm.ad}) dikdörtgen değil")
    (u0, w0), (u1, w1) = uv(nx0, ny0), uv(nx1, ny1)
    yakin, uzak = (w0, w1) if ice > 0 else (w1, w0)
    if abs(yakin - c) > 0.5 or u0 < bas - 0.5 or u1 > bit + 0.5:
        raise IsEmriHatasi(f"Veranda {ad}: nişin ({nm.ad}) ağzı verandanın iç kenarında değil")
    tampon = nm.poly.buffer(1.0)
    kenarlar = [e for e in plan.acik_kenarlar if tampon.contains(Point((e[0] + e[2]) / 2, (e[1] + e[3]) / 2))]
    yanlar = set()
    for e in kenarlar:
        (ua, wa), (ub, wb) = uv(e[0], e[1]), uv(e[2], e[3])
        if abs(wa - c) < KOSE_HIZA_CM and abs(wb - c) < KOSE_HIZA_CM:
            continue                                    # nişin ağzı: verandanın iç kenarında
        s = next((i for i, u in enumerate((bas, bit)) if abs(ua - u) < KOSE_HIZA_CM and abs(ub - u) < KOSE_HIZA_CM), None)
        if s is None:
            raise IsEmriHatasi(f"Veranda {ad}: nişin ({nm.ad}) açık kenarı ({e[0]:g}, {e[1]:g})–({e[2]:g}, {e[3]:g}) verandanın iç kenarında "
                               f"ya da yanında değil")
        yanlar.add(s)
    if len(yanlar) != 1:
        raise IsEmriHatasi(f"Veranda {ad}: nişin ({nm.ad}) yalnız bir yanı açık olur (köşe boşluğu); yalnız önü açık nişe nis yazılmaz")
    s = yanlar.pop()
    yan_u = (bas, bit)[s]
    if abs((u0, u1)[s] - yan_u) > 0.5:
        raise IsEmriHatasi(f"Veranda {ad}: nişin ({nm.ad}) açık yanı verandanın yanıyla aynı hatta değil")
    agiz = LineString([uv(u0, c), uv(u1, c)])
    bosluk = LineString(ic).difference(sinir.buffer(1e-6))
    if bosluk.difference(agiz.buffer(1e-6)).length > 1e-6 or sinir.distance(Point(ic[1 - s])) > 1e-6:
        raise IsEmriHatasi(f"Veranda {ad}: iç kenar gövdenin dış yüzüne ve nişin ({nm.ad}) ağzına tam oturmuyor")
    uzak_nokta = uv(yan_u, uzak)
    if sinir.distance(Point(uzak_nokta)) > 0.5:
        raise IsEmriHatasi(f"Veranda {ad}: yan kiriş gövdenin köşesinde bitmiyor ({uzak_nokta[0]:g}, {uzak_nokta[1]:g})")
    kose = Point(uv(yan_u, c))
    kolon_sil = []
    for r in plan.dikmeler:
        b = box(*r)
        if r in plan.kose_kolonlari:
            if b.distance(kose) < KOSE_KOLONU_YAKIN_CM:
                kolon_sil.append(r)                     # D-38'in köşe kolonu kalkar
        elif b.intersection(nm.poly).area > 1e-6 or b.distance(kose) < KOSE_KOLONU_YAKIN_CM:
            raise IsEmriHatasi(f"Veranda {ad}: nişte ({nm.ad}) İş Emri dikmesi var ({r[0]:g}, {r[1]:g}); köşe boşluğundan taşan verandada "
                               f"nişin köşesinde, ağzında ve yan kirişin altında kolon yok (yan kiriş tek parça, D-109)")
    return {"yan": s, "uzak": uzak_nokta, "kutu": (nx0, ny0, nx1, ny1), "kenar_sil": kenarlar, "kolon_sil": kolon_sil}


def _dis_verandalar(plan: "Plan", is_emri: dict) -> None:
    """BK-14: gövdeden taşan veranda (İş Emri `verandalar`, TK-01). Gövde ve pano ızgarası değişmez; veranda gövdenin dış yüzüne dışarıdan
    eklenir: açık mahal (net alan dikdörtgenin kendisi), üç açık kenar (dış kenar ve iki yan; çizimde veranda profili, listede kiriş) ve iki dış
    köşede 10 × 10 dikme. Konum gerçek çerçevede (ön altta; `dizilim.baslangic` arka-sol olsa da, `dikmeler` gibi): `cephe` on | arka | sol | sag,
    `bas_cm`–`bit_cm` cephe boyunca dış yüzden (on / arka: x, sol / sag: y), `derinlik_cm` dış yüzden dışarı. Çatı `cati` {tip besik | tek_yon,
    egim_yuzde, sacak_cm}: beşiğin mahyası cepheye dik, kalkanı dış kenarda; tek eğim duvardan dışarı iner. `cati` yazılmamışsa beşik ve ana
    çatının eğimi alınır, uyarı düşer (K21). Gövde cephesine tam oturmayan (gövdedeki açık mahalin, ör. giriş nişinin, ağzı cephe sayılır),
    gövdeye ya da başka mahale binen veranda açık hata.

    D-109 (BK-40, PC-45; Lokman, eskiz r04 kartı 15 Kasım 2026 22:30:06 "Doğru, böyle yap"): `nis` gövdedeki köşe boşluğunun (önü ve yanı açık
    açık mahal) adıysa veranda o boşluktan öne taşar ve boşlukla tek mahal olur (`_kose_boslugu`): nişin ağzında kiriş yok, nişin köşesinde
    kolon yok (D-38'in köşe kolonu kalkar), boşluğun yanındaki kiriş gövdenin köşesinden ön kolona tek parça. `ara_kolon` n → dış kenarda eşit
    aralıkla n kolon daha, dış kiriş n + 1 eşit parça (`dis_parcalar`). `ara_kolon` yazılmazsa Motor kolon ekseni arası 565 cm'yi geçmeyen en
    az sayıyı koyar (kart 16 Kasım 08:42:16); yazılan sayı bundan azsa açık hata. İkisi de yazılmazsa ve dış kenar 575 cm'yi geçmiyorsa
    veranda eski yoldan."""
    liste = is_emri.get("verandalar") or []
    if not liste:
        return
    if not isinstance(liste, list):
        raise IsEmriHatasi("verandalar bir liste olmalı")
    fp = plan.footprint()
    sinir = fp.boundary
    fx0, fy0, fx1, fy1 = fp.bounds
    from shapely.geometry import LineString, Point
    nisler = []                                     # BK-14 ek: gövdedeki açık mahallerin (giriş nişi) açık kenarları, mahal mahal
    for m in plan.mahaller.values():
        if m.acik and m.poly is not None:
            tampon = m.poly.buffer(1.0)
            ag = [LineString([(x0, y0), (x1, y1)]) for (x0, y0, x1, y1) in plan.acik_kenarlar
                  if tampon.contains(Point((x0 + x1) / 2, (y0 + y1) / 2))]
            if ag:
                nisler.append(unary_union(ag))
    ana = is_emri.get("cati") or {}
    k = VERANDA_KOLON_CM
    for v in liste:
        nis_ad = v.get("nis")                           # D-109: köşe boşluğundan taşan veranda (boşlukla tek mahal)
        ad, cephe = v.get("ad", nis_ad), v.get("cephe")
        if isinstance(v, dict):                         # K21: yeni anahtarın yanlış yazımı sessizce eski yola düşmez (ör. ara_kolonu, nıs)
            yanlis = [a for a in v if a not in VERANDA_BILINEN_ANAHTARLAR
                      and difflib.get_close_matches(a, VERANDA_D109_ANAHTARLARI, n=1, cutoff=0.6)]
            if yanlis:
                oneri = difflib.get_close_matches(yanlis[0], VERANDA_D109_ANAHTARLARI, n=1, cutoff=0.6)[0]
                raise IsEmriHatasi(f"Veranda {ad}: bilinmeyen anahtar {yanlis[0]!r}; {oneri} {VERANDA_D109_ANAHTARLARI[oneri]}?")
        nm = None
        if "nis" in v:
            nm = plan.mahaller.get(nis_ad) if isinstance(nis_ad, str) else None
            if nm is None or not nm.acik or not nm.cells or any(x["ad"] == nis_ad for x in plan.dis_verandalar):
                raise IsEmriHatasi(f"Veranda {ad}: nis gövdedeki (ızgaradaki) bir açık mahalin adı olur: {nis_ad!r}")
            if ad != nis_ad:
                raise IsEmriHatasi(f"Veranda {ad}: köşe boşluğuyla tek mahal olur; ad yazılmaz ya da nişin adı yazılır ({nis_ad})")
            if v.get("tur", nm.tur) != nm.tur:
                raise IsEmriHatasi(f"Veranda {ad}: türü nişinkiyle aynı olur ({nm.tur})")
        elif not ad or ad in plan.mahaller:
            raise IsEmriHatasi(f"Veranda adı boş ya da başka mahalle aynı: {ad}")
        ara = v.get("ara_kolon")                        # D-109: dış kenarda eşit aralıkla ara kolon (67 m² 2+1: 1); yazılmazsa Motor (565)
        if "ara_kolon" in v and (isinstance(ara, bool) or not isinstance(ara, int) or ara < 0):
            raise IsEmriHatasi(f"Veranda {ad}: ara_kolon 0 ya da pozitif tam sayı olur: {ara!r}")
        if cephe not in ("on", "arka", "sol", "sag"):
            raise IsEmriHatasi(f"Veranda cephesi bilinmiyor: {cephe} (on | arka | sol | sag)")
        tur = v.get("tur", "veranda")
        if tur not in ACIK_MAHAL_TURLERI:
            raise IsEmriHatasi(f"Veranda türü açık mahal değil: {tur} ({' | '.join(sorted(ACIK_MAHAL_TURLERI))})")
        try:
            boyunca = "x" if v.get("cephe") in ("on", "arka") else "y"     # D-30: tam panoya tamamlanan yönde eski köşe yenisine
            bas, bit, d = tamamla_gercek_cm(v["bas_cm"], boyunca), tamamla_gercek_cm(v["bit_cm"], boyunca), float(v["derinlik_cm"])
        except (KeyError, TypeError, ValueError):
            raise IsEmriHatasi(f"Verandada bas_cm, bit_cm ve derinlik_cm sayı olmalı: {v}") from None
        if bit - bas < 2 * k + 20 - 1e-9 or d < k + 20 - 1e-9:
            raise IsEmriHatasi(f"Veranda {ad}: {bit - bas:g} × {d:g} cm çok dar (en az {2 * k + 20:g} × {k + 20:g})")
        if ara and (bit - bas) / (ara + 1) < 2 * k + 20 - 1e-9:
            raise IsEmriHatasi(f"Veranda {ad}: {ara} ara kolonla dış kirişin parçası {(bit - bas) / (ara + 1):g} cm, çok kısa "
                               f"(en az {2 * k + 20:g})")
        if cephe == "on":
            rect, ic, dis = (bas, fy0 - d, bit, fy0), ((bas, fy0), (bit, fy0)), ((bas, fy0 - d), (bit, fy0 - d))
            kolonlar = [(bas, fy0 - d), (bit - k, fy0 - d)]
        elif cephe == "arka":
            rect, ic, dis = (bas, fy1, bit, fy1 + d), ((bas, fy1), (bit, fy1)), ((bas, fy1 + d), (bit, fy1 + d))
            kolonlar = [(bas, fy1 + d - k), (bit - k, fy1 + d - k)]
        elif cephe == "sol":
            rect, ic, dis = (fx0 - d, bas, fx0, bit), ((fx0, bas), (fx0, bit)), ((fx0 - d, bas), (fx0 - d, bit))
            kolonlar = [(fx0 - d, bas), (fx0 - d, bit - k)]
        else:
            rect, ic, dis = (fx1, bas, fx1 + d, bit), ((fx1, bas), (fx1, bit)), ((fx1 + d, bas), (fx1 + d, bit))
            kolonlar = [(fx1 + d - k, bas), (fx1 + d - k, bit - k)]
        kutu = box(*rect)
        cizgi = LineString(ic)
        bosluk = cizgi.difference(sinir.buffer(1e-6))
        nis = None
        if nm is not None:
            nis = _kose_boslugu(plan, nm, ad, cephe, ic, bas, bit, sinir)
        elif bosluk.length > 1e-6:
            # nişin ağzı dış yüz sayılır, yalnız şöyleyse: verandanın iki iç köşesi duvarda, nişin bütün açık kenarı verandanın iç kenarında
            # (yanı da açık ızgara verandası niş değildir) ve boşluğun tamamı nişlerin ağzı
            agiz = [n for n in nisler if n.intersection(bosluk.buffer(1e-6)).length > 1e-6]
            if not (agiz and all(sinir.distance(Point(q)) < 1e-6 for q in ic)
                    and all(n.difference(cizgi.buffer(1e-6)).length < 1e-6 for n in agiz)
                    and bosluk.difference(unary_union(agiz).buffer(1e-6)).length < 1e-6):
                raise IsEmriHatasi(f"Veranda {ad}: {cephe} cephesinde {bas:g}–{bit:g} cm gövdenin dış yüzüne tam oturmuyor")
        if kutu.intersection(fp).area > 1e-6:
            raise IsEmriHatasi(f"Veranda {ad} gövdeye biniyor")
        for m in plan.mahaller.values():
            if m.poly is not None and kutu.intersection(m.poly).area > 1e-6:
                raise IsEmriHatasi(f"Veranda {ad} ile {m.ad} çakışıyor")
        gerekli = _gerekli_ara_kolon(bit - bas, k)      # D-109 (kart 08:42:16): kolon ekseni arası en çok 565 cm
        if ara is None:
            ara = gerekli
        elif ara < gerekli:                             # K21: yazılan sayı Lokman'ın kuralıyla çelişiyorsa sessizce değişmez
            raise IsEmriHatasi(f"Veranda {ad}: {ara} ara kolonla kolon ekseni arası {_kolon_eksen_araligi(bit - bas, ara, k):g} cm, "
                               f"{VERANDA_KOLON_ARASI_EN_COK_CM:g}'i geçiyor; en az {gerekli} ara kolon (ara_kolon yazılmazsa Motor koyar)")
        c = v.get("cati")
        varsayim = c is None
        c = dict(c or {})
        tip = c.get("tip", "besik")
        if tip not in VERANDA_CATI_TIPLERI:
            raise IsEmriHatasi(f"Veranda {ad}: çatı tipi bilinmiyor: {tip} ({' | '.join(VERANDA_CATI_TIPLERI)})")
        if tip == "teras_paneli" and nis is not None:
            raise IsEmriHatasi(f"Veranda {ad}: teras panelinde yan kiriş yok; köşe boşluğundan taşan verandada (nis) yazılmaz")
        if tip == "teras_paneli":                   # D-52: panel; saçağı, topuğu yok (K21: yazılırsa yok sayılmaz); D-52 ek: eğimi İş Emri'nden
            cikma, eg = c.get("cikma_cm"), c.get("egim_yuzde")
            sayi = lambda q: isinstance(q, (int, float)) and not isinstance(q, bool)
            da = c.get("duvar_alti_cm", TERAS_PANELI_SACAK_ALTI_CM)
            if (set(c) - {"tip", "cikma_cm", "egim_yuzde", "yan_kiris", "duvar_alti_cm"} or not sayi(cikma) or not d <= float(cikma) <= d + 60
                    or not sayi(eg) or not 0 < float(eg) <= TERAS_PANELI_EGIM_SINIRI or c.get("yan_kiris", True) not in (True, "egimli")
                    or not sayi(da) or not 0 < float(da) <= TERAS_PANELI_DUVAR_ALTI_SINIRI):
                raise IsEmriHatasi(f"Veranda {ad}: teras_paneli cikma_cm ve egim_yuzde alır (cikma_cm duvardan panelin dış kenarı, derinlikten "
                                   f"{d:g} en çok 60 cm fazla; egim_yuzde duvardan dışarı, 0'dan büyük, en çok "
                                   f"{TERAS_PANELI_EGIM_SINIRI:g}; yan_kiris yazılırsa true ya da 'egimli'; duvar_alti_cm yazılırsa 0'dan büyük, en çok "
                                   f"{TERAS_PANELI_DUVAR_ALTI_SINIRI:g}): {c}")
            cati = {"tip": tip, "egim_yuzde": float(eg), "sacak_cm": 0.0, "topuk_cm": float(ana.get("topuk_cm", 10)), "cikma_cm": float(cikma)}
            if "duvar_alti_cm" in c:                # D-133 (BK-61, PC-48; Lokman 20 Kasım 2026 07:54:25): sundurma paneli ana çatıdan 20 cm aşağıda;
                cati["duvar_alti_cm"] = float(da)   # yazmayan İş Emri 10 (D-52) ile aynen
            if c.get("yan_kiris") == "egimli":      # D-133 ek (BK-61; Lokman, kart 20 Kasım 2026 20:19:34 "Eğimli, panelin altında"; 80 m²):
                cati["yan_kiris"] = "egimli"        # iki yan kiriş planda, görünüşte, 3B'de ve listede; panelin altında eğimle (`veranda.teras_paneli`)
            elif c.get("yan_kiris"):                # BK-49 (D-116; Lokman, kart 16 Kasım 2026 12:10:16 "Yalnız bu evde"; 92 m² PA-43): listede
                cati["yan_kiris"] = True            # 2 yan kiriş, evin paftasındaki gibi (`prefabrik_liste`); çizim ve 3B aynı (D-56'nın kirişi)
        elif tip == "cumba":                        # 14 Kasım 2026 (Lokman 08:41–08:42): verandanın çatısı ana çatının cumbası; vadiyle girer
            if set(c) - {"tip"}:
                raise IsEmriHatasi(f"Veranda {ad}: cumba çatısında eğim, saçak ve topuk ana çatınındır; yalnız tip yazılır: {c}")
            if ana.get("tip") != "besik_cumba" or not any(u.get("veranda") == ad for u in ana.get("cumbalar") or []):
                raise IsEmriHatasi(f"Veranda {ad}: cumba çatısı için ana çatı besik_cumba olur ve `cati.cumbalar`'da veranda: {ad} yazılır")
            cati = {"tip": tip, "egim_yuzde": float(ana["egim_yuzde"]), "sacak_cm": float(ana.get("sacak_cm", 30)),
                    "topuk_cm": float(ana.get("topuk_cm", 10))}
        else:
            cati = {"tip": tip, "egim_yuzde": float(c.get("egim_yuzde", ana.get("egim_yuzde", 33))),
                    "sacak_cm": float(c.get("sacak_cm", ana.get("sacak_cm", 30))), "topuk_cm": float(ana.get("topuk_cm", 10))}
        if varsayim:
            eg_yazi = f"{cati['egim_yuzde']:g}".replace(".", ",")
            plan.uyarilar.append(f"Veranda {ad}: çatısı İş Emri'nde yok; beşik, ana çatının eğimi (%{eg_yazi}) alındı")
        yan0, yan1 = (dis[0], ic[0]), (dis[1], ic[1])
        kenarlar = [(min(p[0] for p in e), min(p[1] for p in e), max(p[0] for p in e), max(p[1] for p in e)) for e in (dis, yan0, yan1)]
        kirisler = [kutu.intersection(LineString([e[:2], e[2:]]).buffer(k, cap_style=2)).bounds for e in kenarlar]   # açık kenarda, içeride 10'luk
        if tip == "teras_paneli" and cati.get("yan_kiris") == "egimli":   # D-133 ek: yan kiriş duvardan dış kirişin iç yüzüne (kart 20:19:34)
            kirisler = kirisler[:1] + [box(*r).difference(box(*kirisler[0])).bounds for r in kirisler[1:]]
        elif tip == "teras_paneli":                 # D-56 (Lokman, 5 Kasım 2026 10:48, "Kaldır, gerçek liste gibi"): yan kiriş yok, yalnız dış
            kirisler = kirisler[:1]                 # kiriş; panel duvara ve dış kirişe oturur (AP-26 gerçek listesi: iki dış kiriş, dört kolon)
        if nis is not None:                         # D-109: boşluğun yanındaki kiriş gövdenin köşesinden ön kolona tek parça (Lokman 22:17:51)
            s_ = nis["yan"]
            uzun = LineString([dis[s_], nis["uzak"]])
            kenarlar[1 + s_] = uzun.bounds
            birlesik = unary_union([nm.poly, kutu])
            kirisler[1 + s_] = birlesik.intersection(uzun.buffer(k, cap_style=2)).bounds
            plan.acik_kenarlar = [e for e in plan.acik_kenarlar if e not in nis["kenar_sil"]]   # nişin ağzında ve yanında ayrı kiriş yok
            for r_ in nis["kolon_sil"]:             # nişin köşesinde kolon yok (Lokman 22:10:48)
                plan.dikmeler.remove(r_); plan.kose_kolonlari.remove(r_)
            nm.poly, nm.alan_m2 = birlesik, birlesik.area / 10000.0
        else:
            mh = Mahal(ad=ad, tur=tur, rects=[], acik=True, poly=kutu, alan_m2=kutu.area / 10000.0)
            plan.mahaller[ad] = mh
        ara_kolonlar = [(u, kolonlar[0][1]) if cephe in ("on", "arka") else (kolonlar[0][0], u)
                        for u in (bas + (bit - bas) * i / (ara + 1) - k / 2 for i in range(1, ara + 1))]
        for x, y in ara_kolonlar:                       # K21: İş Emri dikmesi ara kolonun yerindeyse kolon iki kez sayılmaz (geometri hakemi)
            r_ = next((r for r in plan.dikmeler if box(*r).intersection(box(x, y, x + k, y + k)).area > 1e-6), None)
            if r_ is not None:
                raise IsEmriHatasi(f"Veranda {ad}: İş Emri dikmesi ({r_[0]:g}, {r_[1]:g}) ara kolonun yerinde; taşan verandanın ara kolonunu "
                                   f"Motor koyar (ara_kolon), dikme yazılmaz")
        dikmeler = [(x, y, x + k, y + k) for x, y in kolonlar + ara_kolonlar]
        plan.dikmeler.extend(dikmeler)
        plan.acik_kenarlar.extend(kenarlar)
        kayit = {"ad": ad, "cephe": cephe, "rect": rect, "en": bit - bas, "derinlik": d, "kolonlar": dikmeler,
                 "kenarlar": kenarlar, "kirisler": kirisler, "cati": cati}
        if ara:                                     # D-109: dış kiriş ara kolonlarda bölünür, n + 1 eşit parça (67 m²: 355,1 + 355,1)
            kesik = [bas + (bit - bas) * i / (ara + 1) for i in range(ara + 2)]
            (e0, e1, e2, e3), (q0, q1, q2, q3) = kenarlar[0], kirisler[0]
            kayit["ara_kolon"] = ara
            kayit["dis_parcalar"] = [((a, e1, b, e3), (max(a, q0), q1, min(b, q2), q3)) if cephe in ("on", "arka") else
                                     ((e0, a, e2, b), (q0, max(a, q1), q2, min(b, q3))) for a, b in zip(kesik, kesik[1:])]
        if nis is not None:
            kayit["nis"] = {"ad": nis_ad, "yan": nis["yan"], "kutu": nis["kutu"]}
        plan.dis_verandalar.append(kayit)
    from . import veranda as VR                                 # burada: veranda bu modülü içe aktarır
    plan.uyarilar.extend(VR.uyarilar(plan, is_emri))


def disari_yon(plan: "Plan", d) -> str | None:
    """Dış duvarın dışa bakan yönü: dışarı ya da açık mahal olan yan (DXF ön görünüşü ve bayi paftasının görünüşleri aynı kuralı kullanır)."""
    for k, a, b in d.edges:
        ma, mb = plan.mahaller.get(a), plan.mahaller.get(b)
        a_out = (a == OUT) or (ma is not None and ma.acik); b_out = (b == OUT) or (mb is not None and mb.acik)
        if a_out and not b_out: return "-x" if d.yon == "y" else "-y"
        if b_out and not a_out: return "+x" if d.yon == "y" else "+y"
    for k, a, b in d.edges:                                   # İE-29: açık mahalin duvarlı kenarı (`duvarli_sinirlar`): dışarı olan yan
        if (a == OUT) != (b == OUT):
            return ("-x" if d.yon == "y" else "-y") if a == OUT else ("+x" if d.yon == "y" else "+y")
    return None


def disari_yonleri(plan: "Plan", d) -> list[str]:
    """Görünüşün kullandığı yönler, ilki `disari_yon`. Bir kısmı iki açık mahalin arasındaki duvarlı sınır olan duvarda (İE-29, AP-12:
    verandayla açık verandanın arasındaki duvar) öteki yan da (o yandan duvarın yalnız görünen kısmı çizilir, `cephe_gorunus.cephe`)."""
    y = disari_yon(plan, d)
    acik = lambda n: n != OUT and plan.mahaller.get(n) is not None and plan.mahaller[n].acik
    if d.tur == "dis" and any(acik(a) and acik(b) for k, a, b in d.edges):
        iki = ["-x", "+x"] if d.yon == "y" else ["-y", "+y"]
        return [y] + [v for v in iki if v != y] if y is not None else iki
    return [y] if y is not None else []


def _govde_birlesimi(plan: "Plan"):
    dis = {v["ad"] for v in plan.dis_verandalar}
    kolon = {r for v in plan.dis_verandalar for r in v["kolonlar"]}
    return unary_union([plan.footprint()] + [m.poly for m in plan.mahaller.values() if m.poly is not None and m.ad not in dis]
                       + [box(*r) for r in plan.dikmeler if r not in kolon])


def govde_kutusu(plan: "Plan") -> tuple:
    """Gövdenin dış ölçü kutusu: duvarlar, köşeler, ızgara içindeki açık mahaller ve İş Emri dikmeleri; taşan veranda ve dikmeleri hariç
    (ana çatı bunu örter). Taşan veranda yoksa `sunum.sinirlar` ile aynı."""
    return _govde_birlesimi(plan).bounds


def kapali_govde_cokgeni(plan: "Plan"):
    """D-34: kapalı gövdenin plandaki dış çizgisi: duvarlar, köşeler ve kapalı mahaller; açık mahal (balkon, niş, veranda) dışarıda kalır.
    Planın dış parça ölçüleri (`dxf_out.Cizici._dis_parca_olculeri`) bu çizginin düz parçalarıdır (TK-03: paftanın ölçü zincirleri)."""
    g = unary_union([plan.footprint()] + [m.poly for m in plan.mahaller.values() if m.poly is not None and not m.acik])
    en = max(getattr(g, "geoms", [g]), key=lambda p: p.area)
    return Polygon(en.exterior.coords).simplify(0.01)


def govde_cokgeni(plan: "Plan"):
    """İE-24: gövdenin plandaki dış çizgisi (çatının ayak izi; görünüşte duvarın önündeki gövde). Girintili gövdede (TK-03'ün Z gövdesi)
    `govde_kutusu`'nun birleşiminin en büyük parçasının dış halkası, odalar dahil (delik yok); girintisiz planda dış ölçü kutusu (çıktılar
    aynen)."""
    if not plan.girintili:
        return box(*govde_kutusu(plan))
    g = _govde_birlesimi(plan)
    en = max(getattr(g, "geoms", [g]), key=lambda p: p.area)
    return Polygon(en.exterior.coords).simplify(0.01)


def _aynala_y(plan: "Plan", ny2: int) -> None:
    """İE-11, dizilim arka-sol: Motor y'yi arka duvardan saydı; Plan gerçek yöne (ön altta) çevrilir. Pano boyları ve sayıları
    değişmez; yalnız konumlar y → H − y, normaller ±y, H açıları 90 ↔ 270, aks tablosu tersine. `ny2` hücre sayısıdır (aks tablosu
    uzunluğu − 1; ek aks varsa İş Emri ızgarasından çok). Menteşe çevrilmez (varyant gerçek çerçevede hesaplanır)."""
    global _AKS, _AKS_ANA
    from shapely import affinity
    H = plan.H
    def ny_(v):
        return {"+y": "-y", "-y": "+y"}.get(v, v)
    for d in plan.duvarlar:
        if d.yon == "x":
            d.c = H - d.c; d.hat = ny2 - d.hat
            d.edges = [(k, b, a) for (k, a, b) in d.edges]
            for p in d.panolar:
                if p.acilim:
                    p.acilim.disari_normal = ny_(p.acilim.disari_normal); p.acilim.icine_normal = ny_(p.acilim.icine_normal)
        else:
            d.p0, d.p1 = H - d.p1, H - d.p0
            d.n0, d.n1 = ny2 - d.n1, ny2 - d.n0
            d.edges = [(ny2 - 1 - k, a, b) for (k, a, b) in d.edges][::-1]
            d.uc_notu = {1 - uc: n for uc, n in d.uc_notu.items()}
            for p in d.panolar:
                p.a0, p.a1 = H - p.a1, H - p.a0
            d.panolar.reverse()
    plan.koseler = [Kose((x0, H - y1, x1, H - y0), k.tur) for k in plan.koseler for (x0, y0, x1, y1) in [k.rect]]
    plan.h_baglantilar = [HBaglanti(h.x, H - h.y, {90.0: 270.0, 270.0: 90.0}.get(h.rot, h.rot), h.tur) for h in plan.h_baglantilar]
    plan.acik_kenarlar = [(x0, H - y0, x1, H - y1) for (x0, y0, x1, y1) in plan.acik_kenarlar]
    plan.arti_birlesimler = [(x, H - y) for (x, y) in plan.arti_birlesimler]
    plan.acik_sinir_cizgileri = [(x0, H - y0, x1, H - y1) for (x0, y0, x1, y1) in plan.acik_sinir_cizgileri]
    plan.kirissiz_sinirlar = [(x0, H - y0, x1, H - y1) for (x0, y0, x1, y1) in plan.kirissiz_sinirlar]
    for m in plan.mahaller.values():
        if m.poly is not None and not m.poly.is_empty:
            m.poly = affinity.scale(m.poly, xfact=1.0, yfact=-1.0, origin=(0.0, H / 2.0))
        m.rects = [[x0, ny2 / 2.0 - y1, x1, ny2 / 2.0 - y0] for (x0, y0, x1, y1) in m.rects]
        m.cells = {(u, ny2 - 1 - v) for (u, v) in m.cells}
    if _AKS["y"] is not None:
        _AKS["y"] = [H - v for v in reversed(_AKS["y"])]
    if _AKS_ANA["y"] is not None:
        _AKS_ANA["y"] = [H - v for v in reversed(_AKS_ANA["y"])]
    _AKS_EK["y"] = [H - v for v in reversed(_AKS_EK["y"])]


def _acik_strip(k, yon, hat, a, b, sahip, h, cizgiler, ekle, cikar):
    diger = b if sahip == a else a
    if yon == "y":
        x = X(hat / 2); y0, y1 = Y(k / 2), Y((k + 1) / 2)
        xs = x + h if sahip == a else x - h
        cizgiler.append((xs, y0, xs, y1)); strip = box(min(x, xs), y0, max(x, xs), y1)
    else:
        y = Y(hat / 2); x0, x1 = X(k / 2), X((k + 1) / 2)
        ys = y + h if sahip == a else y - h
        cizgiler.append((x0, ys, x1, ys)); strip = box(x0, min(y, ys), x1, max(y, ys))
    ekle[sahip].append(strip); cikar[diger].append(strip)


def _oda_net_araligi(duvarlar, d, lo, hi):
    """İE-11: d duvarı boyunca [lo, hi] aks aralığının net hali — uçta d'ye değen dik duvarın gövdesi düşülür (PK-01: mutfak ön duvarı
    10 … 256, salon ön duvarı 389,5 … 590)."""
    for w in duvarlar:
        if w.yon == d.yon:
            continue
        if not (min(w.p0, w.p1) <= d.c + d.h + 1e-6 and max(w.p0, w.p1) >= d.c - d.h - 1e-6):
            continue                                            # w, d'nin hattına değmiyor
        if abs(w.c - lo) <= w.h + 1e-6:
            lo = max(lo, w.c + w.h)
        if abs(w.c - hi) <= w.h + 1e-6:
            hi = min(hi, w.c - w.h)
    return lo, hi


def _dayanak(duvarlar, d, e, isaret) -> bool:
    """İE-11 kapı mantığı: d duvarındaki pano ucunda (e, d boyunca cm) açılma tarafına (isaret ±1, d'ye dik eksende) giden dik bir duvar var mı?
    Kanat açıkken o duvara yaslanır."""
    for w in duvarlar:
        # D-29: giriş nişinde hat dış duvarla başlayıp iç duvarla sürer; kapı duvarı dış duvarın yüzünde biter, hol duvarı (iç, ince) da
        # dayanaktır: pay hattın en kalın duvarının yarısı (hat tek kalınlıktaysa eskisi gibi w.h)
        h_hat = max(x.h for x in duvarlar if x.yon == w.yon and abs(x.c - w.c) < 1e-6)
        if w.yon == d.yon or abs(w.c - e) > h_hat + 1e-6:
            continue
        lo_w, hi_w = min(w.p0, w.p1), max(w.p0, w.p1)
        if isaret > 0 and lo_w <= d.c + d.h + 1e-6 and hi_w > d.c + d.h + 1.0:
            return True
        if isaret < 0 and hi_w >= d.c - d.h - 1e-6 and lo_w < d.c - d.h - 1.0:
            return True
    return False


def _kapi_mantigi(plan: "Plan", kapi_yeri: str = "mentese_ucu", kapi_yeri_yazili: bool = False) -> None:
    """İE-11 `dizilim.kapi: mantik` (Lokman 13.10.2026: "iç oda kapılarının kanatları birbirine doğru açılır"; PK-01 montaj paftası).
    Gerçek çerçevede, aynadan sonra koşar. Her kapı için:
      1. Pano: İş Emri dizin vermediyse aday panolardan, ucunda açılma tarafına dik duvar (dayanak) olan seçilir (kanat duvara yaslanır).
      2. Menteşe ucu: dayanaklı uç; iki uç da dayanaklıysa komşu panoda (aynı hat, kavşağın öte yanı) kapı olan uç — kanatlar birbirine
         doğru açılır, ikisi de bölmeye yaslanır; yine eşitse a0 ucu (sol / ön). Hiç dayanak yoksa İş Emri menteşesi kalır.
      3. Oda kapısı (iç kapı) menteşe ucuna kayar: boşluk o pano ucundan KAPI_YASLAMA_CM içeride. Dış kapı panoda ortada kalır (pafta).
         `dizilim.kapi_yeri: ortada` (İE-17; AP-13, AP-16 paftaları) oda kapısını da panoda ortada bırakır; 1. ve 2. adım aynı.
         Kapının kendi `kapi_yeri`'si dizilimin değerini ezer (AP-01 paftası: yedi kapı ortada, iki banyo kapısı menteşe ucunda).
         Açıkça yazılmış "mentese_ucu" dayanaksız panoda uygulanamazsa uyarı yazılır (K21); yazılmamış varsayılan eskisi gibi sessiz.
    İş Emri menteşe yazdıysa ve kural farklı diyorsa İş Emri geçerli, uyarı yazılır."""
    duvarlar = plan.duvarlar
    tum = [(d, p) for d in duvarlar for p in d.panolar]
    isaret_of = {"+x": 1, "-x": -1, "+y": 1, "-y": -1}

    def dayanaklar(d, p, n):
        k = isaret_of[n]
        return _dayanak(duvarlar, d, p.a0, k), _dayanak(duvarlar, d, p.a1, k)

    def sigar(p, acl):
        return acl.genislik <= p.boy - 4 + 1e-9

    # 1) pano seçimi (yalnız dizinsiz kapılar)
    for d, p in list(tum):
        acl = p.acilim
        if not acl or acl.tur not in ("ic_kapi", "dis_kapi") or acl.pano_is_emri is not None:
            continue
        a, b = acl.arasi
        cand = _edges_between(duvarlar, a, b) if OUT not in (a, b) else [(d, 0, 0)]
        adaylar = []
        for dd, k0, k1 in cand:
            if OUT in (a, b):
                adaylar = [(d, p)]; break
            lo = X(k0 / 2) if dd.yon == "x" else Y(k0 / 2); hi = X(k1 / 2) if dd.yon == "x" else Y(k1 / 2)
            lo, hi = min(lo, hi), max(lo, hi)
            for pp in dd.panolar:
                mid = (pp.a0 + pp.a1) / 2
                if mid - acl.genislik / 2 >= lo - 1e-6 and mid + acl.genislik / 2 <= hi + 1e-6 and (pp.acilim is None or pp is p) and sigar(pp, acl):
                    adaylar.append((dd, pp))
        dayanakli = [(dd, pp) for dd, pp in adaylar if any(dayanaklar(dd, pp, _normal_from_to(dd, a, b)))]
        if dayanakli and (d, p) not in dayanakli:
            dayanakli.sort(key=lambda dp: (dp[0].id, dp[1].a0))
            dd, pp = dayanakli[(len(dayanakli) - 1) // 2]
            p.acilim = None; acl.icine_normal = _normal_from_to(dd, a, b); pp.acilim = acl

    # 2–3) menteşe ucu ve kayma
    def komsu_kapi(d, p, uc):
        e = p.a0 if uc == 0 else p.a1
        for dd in duvarlar:
            if dd.yon != d.yon or abs(dd.c - d.c) > 1e-6:
                continue
            for q in dd.panolar:
                if q is p or not q.acilim or q.acilim.tur not in ("ic_kapi", "dis_kapi"):
                    continue
                if (uc == 0 and abs(q.a1 - e) < 1e-6) or (uc == 1 and abs(q.a0 - e) < 1e-6):
                    return True
        return False

    for d in duvarlar:
        for p in d.panolar:
            acl = p.acilim
            if not acl or acl.tur not in ("ic_kapi", "dis_kapi"):
                continue
            n = acl.icine_normal
            d0, d1 = dayanaklar(d, p, n)
            if d0 and d1:
                k0, k1 = komsu_kapi(d, p, 0), komsu_kapi(d, p, 1)
                uc = 1 if (k1 and not k0) else 0
            elif d0 or d1:
                uc = 0 if d0 else 1
            else:
                uc = None
            if uc is None:                                      # dayanak yok: İş Emri menteşesi ve ortalı kapı kalır
                if acl.tur == "ic_kapi" and (acl.kapi_yeri or (kapi_yeri if kapi_yeri_yazili else None)) == "mentese_ucu":
                    plan.uyarilar.append(f"Kapı {'–'.join(acl.arasi)}: kapi_yeri mentese_ucu yazılı ama panonun iki ucunda da dayanak yok; "
                                         "kapı panoda ortada kaldı")
                continue
            # menteşe adı: açılma yönünde yürürken sol / sağ (`mentese_ucu`, `kapi_varyanti` ile aynı sözleşme)
            acl.mentese = "sol"
            kural = "sol" if mentese_ucu(acl) == uc else "sag"
            if acl.mentese_is_emri is not None and acl.mentese_is_emri != kural:
                plan.uyarilar.append(f"Kapı {'–'.join(acl.arasi)}: İş Emri menteşesi '{acl.mentese_is_emri}', kapı mantığı '{kural}' diyor; İş Emri uygulandı")
                kural = acl.mentese_is_emri
            acl.mentese = kural; acl.varyant = None
            uc = mentese_ucu(acl)
            if acl.tur == "ic_kapi" and (acl.kapi_yeri or kapi_yeri) == "mentese_ucu":
                s = (p.boy - acl.genislik) / 2.0
                if s > KAPI_YASLAMA_CM:
                    acl.kayma = (s - KAPI_YASLAMA_CM) if uc == 1 else -(s - KAPI_YASLAMA_CM)


def _pencere_yani_tek_pano(pts: list, q0: float, q1: float, lo_p: float, hi_p: float, d: "Duvar", splits: list, kapi_hedef: dict,
                           pencere_hedef: dict, i: int, acikliklar: list) -> list:
    """D-49 (Lokman, 4 Kasım 2026 14:25, TK-04 mutfağı: "pencereyi güzel ortalamışsın ama pencerenin sağındaki panel duvarı yanlış
    ölçeklendirmişsin 2 parça gibi ölçeklendirmişsin"): odaya ortalanan pencereli panonun (oda ortası; D-29'un eke ortalı yarım pano yolu
    değil) duvarın ucuna (köşeye) bakan yanında, pencereli panodan duvarın ucuna kadar kalan duvar 125,5 ya da kısaysa tek panodur: aradaki
    ızgara eki kalkar (TK-04: 32,38 + 62,75 değil 95,13). Yan bir T'de (oda sınırı) bitiyorsa ekler aynen: kör PK-02'nin gerçek listesi
    pencereyle T arasında 42,25 + 39 bırakmış (D-29 madde 2, `test_uzak_ekte_oda_ortasi_kalir`). Kalan duvar 125,5'ten uzunsa, arada kapı
    panosu, aynı duvardaki öteki pencerenin panosu ya da T varsa, odanın dış kapısı varsa yan dokunulmaz. Dönüş: yeni ek listesi."""
    mahal = acikliklar[i].get("mahal")
    if any(a.get("tur") == "dis_kapi" and mahal in (a.get("arasi") or ()) for a in acikliklar):
        return pts                                             # dış kapının panosu sonra seçilir; kapılı odanın duvarı değişmez
    korunan = set(splits) | {d.p0, d.p1}
    for did, k0, k1 in kapi_hedef.values():
        if did == d.id:
            korunan |= {k0, k1}
    obur = []                                                  # aynı duvardaki öteki pencerelerin panosu (seçildiyse) ya da oda ortası
    for j, h in pencere_hedef.items():
        if j == i or h[0] != d.id:
            continue
        if h[4] is not None:
            son = next((q for q in pts if q > h[4] + 1e-6), h[4])
            korunan |= {h[4], son}
        obur.append(h[1])
    yeni = list(pts)
    for yan, a, b in (("sol", lo_p, q0), ("sag", q1, hi_p)):
        if abs((a - d.p0) if yan == "sol" else (b - d.p1)) > 1e-6:
            continue                                           # yan duvarın ucunda (köşede) bitmiyor: T'deki ekler aynen (PK-02)
        ic = [q for q in yeni if a + 1e-6 < q < b - 1e-6]
        if not ic or any(any(abs(q - k) < 1e-6 for k in korunan) for q in ic) or any(a - 1e-6 <= m <= b + 1e-6 for m in obur):
            continue
        kalan = [q for q in yeni if q not in ic]
        if yan == "sol":                                       # birleşen pano: odanın ucundaki ekten pencereli panonun kenarına
            bas = max((q for q in kalan if q <= a + 1e-6), default=None)
            boy = None if bas is None else q0 - bas
        else:
            son = min((q for q in kalan if q >= b - 1e-6), default=None)
            boy = None if son is None else son - q1
        if boy is not None and boy <= MOD + 1e-6:
            yeni = kalan
    return yeni


def _genis_pencere_panosu(d: "Duvar", p: Pano, aralik: Optional[tuple], ac: dict, yarim_pano: bool = False, oda_ortasi: bool = False,
                          ekler: tuple = ()) -> Pano:
    """BK-13 (Lokman, kart 23 Ekim 06:23 "251'lik pano"): panodan geniş pencerenin panosu aynı duvardaki komşu tam panoyla birleşir.
    Komşu önce dizilim yönünde sonraki pano (+x ya da +y; arka-sol başlangıçta y duvarında arkadan öne), olmazsa önceki; ikisi de tam boy
    (125,5), komşu açıklıksız ve odanın duvar aralığında olmalı. Komşu yoksa açık hata; yalnız `dizilim.genis_pencere: yarim_pano` yazılıysa
    (İE-17 PR-2) odanın duvar parçası 62,75 + pencereli pano + 62,75 olur (aşağıda), o da olmazsa yine hata. Her koşuda aynı komşu seçilir.
    İE-27 madde 11 (kısaltma yok): iki panoya sığmayan pencere (AP-26 280/210) n = ⌈(en + 4) ÷ 125,5⌉ panoyla aynı kuralla birleşir: önce
    pencerenin panosu ve sonraki n − 1 pano, olmazsa bir geri kayarak (iki panoda bugünkü sıra: sonraki, önceki)."""
    i = next(k for k, q in enumerate(d.panolar) if q is p)
    n = pencere_kurali(p.acilim.olcu).pano
    tam = lambda q: abs(q.boy - MOD) < 1e-6
    if oda_ortasi:
        return _genis_pencere_oda_ortasi(d, p, i, n, aralik, ac, ekler)
    if tam(p) and aralik is not None:
        lo, hi = aralik
        for a in range(i, i - n, -1):
            b = a + n - 1
            if a < 0 or b >= len(d.panolar):
                continue
            qs = [d.panolar[j] for j in range(a, b + 1)]
            if all(tam(q) and (q is p or q.acilim is None) and q.a0 >= lo - 1e-6 and q.a1 <= hi + 1e-6 for q in qs):
                yeni = Pano(d, d.panolar[a].a0, d.panolar[b].a1, p.acilim)
                d.panolar[a:b + 1] = [yeni]
                return yeni
    # İE-17 PR-2 (AP-09 paftası, ön duvardaki 170/180): yanında tam pano yoksa (odanın o duvarı 251'lik panoya göre kesik) pencere odanın
    # duvar parçasına ortalanır; parçanın iki ucu 62,75'lik yarım pano, ortası pencereli pano (paftada 62,75 + 213 + 62,75). Parçadaki öteki
    # panolar açıklıksız olmalı; pencereli pano 251'i aşmaz. Yalnız anahtarla (geometri hakemi, 1 Kasım: sessiz geri dönüş olmaz, BK-13 hata
    # ister); anahtarsız İş Emri'nde eskisi gibi hata, var olan çizimler değişmez
    if yarim_pano and aralik is not None:
        lo, hi = max(aralik[0], d.p0), min(aralik[1], d.p1)
        ic = [k for k, q in enumerate(d.panolar) if q.a0 >= lo - 1e-6 and q.a1 <= hi + 1e-6]
        orta = hi - lo - MOD
        if n == 2 and ic and i in ic and ic == list(range(ic[0], ic[-1] + 1)) and abs(d.panolar[ic[0]].a0 - lo) < 1e-6 \
                and abs(d.panolar[ic[-1]].a1 - hi) < 1e-6 and all(d.panolar[k].acilim is None for k in ic if k != i) \
                and p.acilim.genislik + 4 - 1e-9 <= orta <= 2 * MOD + 1e-6:
            yeni = Pano(d, lo + MOD / 2, hi - MOD / 2, p.acilim)
            d.panolar[ic[0]:ic[-1] + 1] = [Pano(d, lo, lo + MOD / 2), yeni, Pano(d, hi - MOD / 2, hi)]
            return yeni
    raise IsEmriHatasi(f"Panodan geniş pencere için yanında tam pano yok ({n} panoluk; sonraki ya da önceki pano 125,5, açıklıksız ve aynı odada olmalı"
                       f"{'; odanın duvar parçası 62,75 + pencereli pano + 62,75 olmuyor' if yarim_pano else ''}): {ac}")


def _genis_pencere_oda_ortasi(d: "Duvar", p: Pano, i: int, n: int, aralik: Optional[tuple], ac: dict, ekler: tuple = ()) -> Pano:
    """D-46 (İE-28; AP-11 paftası, 180/200: 62,75 + 251 + 62,75): `dizilim.genis_pencere: oda_ortasi`. Panodan geniş pencerenin n panoluk
    panosu odanın duvar parçasının (aks aralığı) ortasına konur; iki yanında kalan parça birer pano (ikisi de 20 ile 125,5 arası). Parçadaki öteki
    panolar açıklıksız, parçanın iki ucu pano ekinde olmalı; olmuyorsa açık hata (K21). Komşu kuralı (BK-13) bu anahtarla çalışmaz."""
    if aralik is not None:
        lo, hi = max(aralik[0], d.p0), min(aralik[1], d.p1)
        ic = [k for k, q in enumerate(d.panolar) if q.a0 >= lo - 1e-6 and q.a1 <= hi + 1e-6]
        L = n * MOD
        yan = (hi - lo - L) / 2.0
        if ic and i in ic and ic == list(range(ic[0], ic[-1] + 1)) and abs(d.panolar[ic[0]].a0 - lo) < 1e-6 \
                and abs(d.panolar[ic[-1]].a1 - hi) < 1e-6 and all(d.panolar[k].acilim is None for k in ic if k != i) \
                and -1e-6 <= yan <= MOD + 1e-6 and (yan <= 1e-6 or yan >= 20.0 - 1e-9):   # yan parça yok ya da en az 20 (çok kısa pano sınırı)
            orta = (lo + hi) / 2.0
            a0, a1 = orta - L / 2.0, orta + L / 2.0
            # BK-116 (`dizilim.genis_pencere_eki`; Lokman, kart 6 Aralık 2026 09:35:24 UTC "Pano ekini makasa kaydır"): pencereli panonun yazılan
            # eke yakın kenarı o eke (makasın ekseni) kayar; pano kısalır, yan parça uzar; pencere panonun ortasında kalır. Anahtarsız aynen.
            for yon_, eksen_, ek_ in ekler:
                if yon_ == d.yon and abs(eksen_ - d.c) < 0.5 and lo + 20.0 - 1e-9 <= ek_ <= hi - 20.0 + 1e-9:
                    if abs(ek_ - a0) <= abs(ek_ - a1):
                        a0 = ek_
                    else:
                        a1 = ek_
                    if not (lo <= a0 < a1 <= hi) or a1 - a0 < MOD or max(a0 - lo, hi - a1) > MOD + 1e-6:
                        raise IsEmriHatasi(f"dizilim.genis_pencere_eki: ek {ek_:g} pencereli panoyu 125,5'ten kısa bırakıyor ya da yan parçayı 125,5'ten uzun: {ac}")
            yan = max(a0 - lo, hi - a1)
            yeni = Pano(d, a0, a1, p.acilim)
            parca = ([Pano(d, lo, yeni.a0)] if yeni.a0 - lo > 1e-6 else []) + [yeni] + ([Pano(d, yeni.a1, hi)] if hi - yeni.a1 > 1e-6 else [])
            d.panolar[ic[0]:ic[-1] + 1] = parca
            return yeni
    raise IsEmriHatasi(f"genis_pencere: oda_ortasi: {n} panoluk pencereli pano odanın duvar parçasına ortalanamıyor (parçanın uçları pano ekinde, "
                       f"öteki panoları açıklıksız ve iki yanda kalan ya hiç ya da 20 ile 125,5 arası olmalı): {ac}")


DIS_KAPI_TURLERI = ("pvc_cam",)                           # D-52: çelik kapı dışında paftadan yazılan dış kapı türleri


def _karkasli_satirlari(satirlar) -> list:
    """D-46: `yapi.dizilim.karkasli_panolar` satırlarının biçimi. Her satır bir dış duvar: `yon` (duvarın uzandığı yön, x | y), `eksen_cm`
    (duvarın ekseni) ve `aralik_cm` (duvar boyunca iki uç); değerler Motor çerçevesinde (`dis_pano_dayanagi` gibi: arka-solda y arkadan).
    İsteğe bağlı `aciklik_ortasi_cm`: aralıktaki her açıklığın paftadaki ortası, duvar boyunca sırayla (null → Motor'un yeri). Biçim bozuksa
    açık hata (K21)."""
    if satirlar is None:
        return []
    if not isinstance(satirlar, list) or not satirlar:
        raise IsEmriHatasi(f"dizilim.karkasli_panolar boş olmayan bir liste olmalı: {satirlar}")
    cik = []
    for st in satirlar:
        sayi = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        orta_ = st.get("aciklik_ortasi_cm") if isinstance(st, dict) else None
        if not isinstance(st, dict) or not {"yon", "eksen_cm", "aralik_cm"} <= set(st) <= {"yon", "eksen_cm", "aralik_cm", "aciklik_ortasi_cm"} \
                or st["yon"] not in ("x", "y") \
                or ("aciklik_ortasi_cm" in st and (not isinstance(orta_, list) or not orta_ or not all(v is None or sayi(v) for v in orta_))) \
                or not isinstance(st["eksen_cm"], (int, float)) or isinstance(st["eksen_cm"], bool) or not isinstance(st["aralik_cm"], list) \
                or len(st["aralik_cm"]) != 2 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in st["aralik_cm"]):
            raise IsEmriHatasi(f"dizilim.karkasli_panolar satırı yon (x | y), eksen_cm, iki uçlu aralik_cm ve isteğe bağlı aciklik_ortasi_cm "
                               f"(sayı ya da null listesi) ister: {st}")
        lo, hi = sorted(float(v) for v in st["aralik_cm"])
        if hi - lo < 1.0:
            raise IsEmriHatasi(f"dizilim.karkasli_panolar: aralık boş: {st}")
        orta = None if orta_ is None else [None if v is None else float(v) for v in orta_]
        cik.append((st["yon"], float(st["eksen_cm"]), lo, hi, orta, st))
    return cik


def _karkasli_panolar(plan: "Plan", satirlar: list, ayna_y: bool) -> None:
    """D-46 (İE-28; Lokman 4 Kasım 2026 04:35, "Paftadan, ev ev"): paftadaki karkaslı kaplama duvar panosu. Her satırın aralığı tek bir dış
    duvarda tek panodur: aralığa düşen panolar birleşir, içindeki pencere ve dış kapı yerinde kalır (açıklığın ortası değişmez), içinde derz ve
    H yok. Aralığın dışında kalan parça ayrı pano olur; KARKAS_ARTIK_CM'den kısaysa komşu panoyla tek parça (AP-14 veranda: 242,75 + 62,75).
    Planın sonunda koşar (aynadan, kapı mantığından ve dikme kırpmasından sonra): bütün açıklıklar yerindedir. Açık hata (K21): duvar yok,
    aralık duvarın panolarının dışında, aralıkta dış duvar birleşimi ya da üçlü H (iç duvar T'si olabilir), aralıkta açıklık yok, açıklık
    aralığın ucuna pano payından yakın ya da dışına taşıyor, iç duvar T'sine biniyor ya da T'nin öteki yanına geçiyor, iç kapı veya geçiş,
    aralık başka bir karkaslı panoyla çakışıyor, kısa artığın komşusu yok, açıklıklı, birleşince 125,5'i aşıyor ya da arada birleşim var."""
    H = plan.H
    pay = PENCERE_PANO_PAYI_CM / 2.0
    for yon, eksen, lo, hi, orta_yazili, st in satirlar:
        if ayna_y:                                            # Motor çerçevesi → gerçek çerçeve (`_aynala_y`)
            if yon == "x":
                eksen = H - eksen
            else:
                lo, hi = H - hi, H - lo
                if orta_yazili is not None:
                    orta_yazili = [None if v is None else H - v for v in reversed(orta_yazili)]
        aday = [d for d in plan.duvarlar if d.tur == "dis" and d.yon == yon and abs(d.c - eksen) <= d.h + 0.5 and d.panolar
                and d.panolar[0].a0 - 1e-6 <= lo and hi <= d.panolar[-1].a1 + 1e-6]
        if len(aday) != 1:
            raise IsEmriHatasi(f"dizilim.karkasli_panolar: aralığı içine alan {'tek bir ' if aday else ''}dış duvar yok: {st}")
        d = aday[0]
        # iç duvarın T'si aralıkta olabilir (AP-26 paftası: 428,8'lik pano 381,5'teki bölmeyi geçiyor; o T panonun ortasında, listede 3'lü H
        # yerine çektirme U'su, D-45 madde 13); dış duvar (köşe, girinti) ve üçlü H'lı birleşim aralıkta olamaz
        birlesim = _dik_birlesimler(plan, d, lo, hi)
        for tur, e_, w in birlesim:
            if tur == "dis":
                raise IsEmriHatasi(f"dizilim.karkasli_panolar: aralıkta dış duvar birleşimi var (duvar {w.id}, eksen {w.c:g}); karkaslı pano "
                                   f"köşeden geçmez: {st}")
            if tur == "H":
                raise IsEmriHatasi(f"dizilim.karkasli_panolar: aralıkta üçlü H birleşimi var ({w.x:g}, {w.y:g}); karkaslı pano içinde H yok: {st}")
        ic_t = [w for tur, _e, w in birlesim if tur == "ic"]
        ps = d.panolar
        S = [k for k, q in enumerate(ps) if q.a0 < hi - 1e-6 and q.a1 > lo + 1e-6]
        i0, i1 = S[0], S[-1]
        if any(ps[k].karkasli for k in S):
            raise IsEmriHatasi(f"dizilim.karkasli_panolar: aralık başka bir karkaslı panoyla çakışıyor: {st}")
        aciklar = []
        for q in ps[i0:i1 + 1]:
            for ac in q.aciklar:
                b0, b1 = q.bosluk(ac)
                if ac.tur not in KARKAS_ACIKLIK_TURLERI or b0 < lo + pay - 1e-6 or b1 > hi - pay + 1e-6:
                    raise IsEmriHatasi(f"dizilim.karkasli_panolar: {ac.tur} {ac.olcu} ({b0:g}–{b1:g}) karkaslı panoya girmiyor (yalnız pencere ve dış "
                                       f"kapı, aralığın ucundan en az {pay:g} cm içeride): {st}")
                aciklar.append(((b0 + b1) / 2.0, ac))
        aciklar.sort(key=lambda t: t[0])
        if not aciklar:                                       # D-46: karkaslı pano içinde bir ya da birden çok pencere ve kapı taşır
            raise IsEmriHatasi(f"dizilim.karkasli_panolar: aralıkta pencere ya da dış kapı yok; karkaslı pano açıklıksız olmaz: {st}")
        motor_yeri = [m for m, _ac in aciklar]
        if orta_yazili is not None:                           # paftadaki yer: açıklıklar duvar boyunca sırayla
            if len(orta_yazili) != len(aciklar):
                raise IsEmriHatasi(f"dizilim.karkasli_panolar: aciklik_ortasi_cm {len(orta_yazili)} değer, aralıkta {len(aciklar)} açıklık var: {st}")
            aciklar = [(m if v is None else v, ac) for (m, ac), v in zip(aciklar, orta_yazili)]
            for m, ac in aciklar:
                if m - ac.genislik / 2.0 < lo + pay - 1e-6 or m + ac.genislik / 2.0 > hi - pay + 1e-6:
                    raise IsEmriHatasi(f"dizilim.karkasli_panolar: {ac.tur} {ac.olcu} ortası {m:g} aralığın ucuna pano payından yakın: {st}")
            if any(b[0] - b[1].genislik / 2.0 < a[0] + a[1].genislik / 2.0 + 1e-6 for a, b in zip(aciklar, aciklar[1:])):
                raise IsEmriHatasi(f"dizilim.karkasli_panolar: aciklik_ortasi_cm'deki açıklıklar üst üste biniyor ya da sırası değişiyor: {st}")
        # aralıktaki iç duvar T'si açıklığın üstüne gelmez ve açıklık T'nin öteki yanına (başka odaya) geçmez
        for (m, ac), m0 in zip(aciklar, motor_yeri):
            for w in ic_t:
                if m - ac.genislik / 2.0 < w.c + w.h - 1e-6 and m + ac.genislik / 2.0 > w.c - w.h + 1e-6 or (m - w.c) * (m0 - w.c) < 0:
                    raise IsEmriHatasi(f"dizilim.karkasli_panolar: {ac.tur} {ac.olcu} (ortası {m:g}) iç duvarın T'sine (duvar {w.id}, eksen "
                                       f"{w.c:g}) biniyor ya da onun öteki yanına geçiyor: {st}")
        yeni = Pano(d, lo, hi, karkasli=True)
        orta = (lo + hi) / 2.0
        for m, ac in aciklar:
            ac.kayma = m - orta
        if aciklar:
            yeni.acilim = aciklar[0][1]
            yeni.ek_acilimlar = [ac for _m, ac in aciklar[1:]]
        sol, sag = ps[i0].a0, ps[i1].a1
        bas, son = i0, i1 + 1
        parca = [yeni]
        # kısa artık açıklıksız komşu panoyla tek parça; birleşen pano 125,5'i aşamaz, içine birleşim (T, köşe, H) almaz (pano eki yerinde kalır)
        birlesmez = lambda a, b: b - a > MOD + 1e-6 or _dik_birlesimler(plan, d, a, b)
        if lo - sol > 1e-6:
            if lo - sol < KARKAS_ARTIK_CM - 1e-6:
                if i0 == 0 or ps[i0 - 1].aciklar or ps[i0 - 1].karkasli or birlesmez(ps[i0 - 1].a0, lo):
                    raise IsEmriHatasi(f"dizilim.karkasli_panolar: aralığın başında kalan {lo - sol:g} cm'lik parça komşu panoyla birleşemiyor "
                                       f"(komşu açıklıksız olmalı, birleşen pano en çok 125,5 ve arada birleşim yok): {st}")
                bas = i0 - 1
                parca.insert(0, Pano(d, ps[bas].a0, lo))
            else:
                parca.insert(0, Pano(d, sol, lo))
        if sag - hi > 1e-6:
            if sag - hi < KARKAS_ARTIK_CM - 1e-6:
                if i1 + 1 >= len(ps) or ps[i1 + 1].aciklar or ps[i1 + 1].karkasli or birlesmez(hi, ps[i1 + 1].a1):
                    raise IsEmriHatasi(f"dizilim.karkasli_panolar: aralığın sonunda kalan {sag - hi:g} cm'lik parça komşu panoyla birleşemiyor "
                                       f"(komşu açıklıksız olmalı, birleşen pano en çok 125,5 ve arada birleşim yok): {st}")
                son = i1 + 2
                parca.append(Pano(d, hi, ps[i1 + 1].a1))
            else:
                parca.append(Pano(d, hi, sag))
        d.panolar[bas:son] = parca


def _dik_birlesimler(plan: "Plan", d: "Duvar", a: float, b: float) -> list:
    """D-46: d duvarına (a, b) aralığında (uçlardan 1 cm içeride) bağlanan dik duvarlar ve d'nin üstündeki üçlü H'lar, [(tür, eksen, nesne)];
    tür dis | ic | H. Dik duvar d'nin kalınlığına değiyorsa bağlıdır (T ya da köşe)."""
    cik = []
    for w in plan.duvarlar:
        if w is d or w.yon == d.yon or not a + 1.0 < w.c < b - 1.0:
            continue
        if min(w.p0, w.p1) <= d.c + d.h + 1e-6 and max(w.p0, w.p1) >= d.c - d.h - 1e-6:
            cik.append((w.tur, w.c, w))
    for h in plan.h_baglantilar:
        e_, c_ = (h.x, h.y) if d.yon == "x" else (h.y, h.x)
        if abs(c_ - d.c) <= d.h + 3.5 and a + 1.0 < e_ < b - 1.0:
            cik.append(("H", e_, h))
    return cik


def _dis_normal(d, mahaller: dict) -> str | None:
    """BK-23: dış duvarın dışarı baktığı yön (Motor çerçevesinde "-y" | "+y" | "-x" | "+x"), `disari_yon` ile aynı kural: dışarı ya da açık
    mahal (veranda, balkon, giriş nişi) olan yan; görünüşler duvara cephesini buradan verir (`_edges_of_room_side` ile aynı çerçeve: x duvarında
    a duvarın -y yanı, b +y yanı). İki yanı da kapalıysa ya da ikisi de açıksa None."""
    for _k, a, b in d.edges:
        ma, mb = mahaller.get(a), mahaller.get(b)
        a_out = a == OUT or (ma is not None and ma.acik); b_out = b == OUT or (mb is not None and mb.acik)
        if a_out and not b_out:
            return "-y" if d.yon == "x" else "-x"
        if b_out and not a_out:
            return "+y" if d.yon == "x" else "+x"
    return None


def _edges_of_room_side(duvarlar, mahal, normal):
    out = []
    for d in duvarlar:
        if d.tur != "dis":
            continue
        ks = []
        for k, a, b in d.edges:
            if d.yon == "y":
                if (normal == "+x" and a == mahal) or (normal == "-x" and b == mahal): ks.append(k)
            else:
                if (normal == "+y" and a == mahal) or (normal == "-y" and b == mahal): ks.append(k)
        if ks:
            out.append((d, min(ks), max(ks) + 1))
    return out


def _edges_between(duvarlar, a, b):
    out = []
    for d in duvarlar:
        ks = [k for k, x, y in d.edges if {x, y} == {a, b}]
        if ks:
            out.append((d, min(ks), max(ks) + 1))
    return out


def _normal_from_to(d, a, b):
    for k, x, y in d.edges:
        if {x, y} == {a, b}:
            if d.yon == "y": return "+x" if x == a else "-x"
            return "+y" if x == a else "-y"
    raise IsEmriHatasi("kapı normali bulunamadı")


def mentese_ucu(ac) -> int:
    """Menteşenin panonun hangi ucunda olduğu: 0 → a0 (−x / ön), 1 → a1 (+x / arka). Sözleşme `kapi_varyanti` ile aynı: menteşe adı,
    açılma yönünde (icine_normal) yürürken sol / sağ."""
    sol_eksen = {"+x": 1, "-x": -1, "+y": -1, "-y": 1}[ac.icine_normal]   # sol vektörün duvar ekseni boyunca işareti
    yon = sol_eksen if (ac.mentese or "sag") == "sol" else -sol_eksen
    return 1 if yon > 0 else 0


def kapi_varyanti(d, ac) -> str:
    """İç kapı panosu kaynak blok varyantı (SOL/SAG × ALT/UST). Kanonik pano çerçevesi: pano +y boyunca, kalınlık +x."""
    n, m = ac.icine_normal, (ac.mentese or "sag")
    if d.yon == "y":
        taraf = "SAG" if n == "+x" else "SOL"
        uc = ("UST" if m == "sol" else "ALT") if n == "+x" else ("ALT" if m == "sol" else "UST")
    else:
        taraf = "SOL" if n == "+y" else "SAG"
        uc = ("ALT" if m == "sol" else "UST") if n == "+y" else ("UST" if m == "sol" else "ALT")
    return f"{taraf}_{uc}"


H_PROFIL_GORUNEN_CM = 5.0   # İE-12 (Lokman 13.10.2026 09:39): pano eki H profili dışarıdan bakınca 5 cm, eke tam ortalı


def pano_ekleri(plan: "Plan") -> list:
    """İE-12: bir duvardaki ardışık iki panonun her eki (Lokman 13.10.2026 09:39: "her panonun arasına H birleştirme profili gelir").
    Ekte üçlü H varsa (iç duvar T'si ya da dış duvar T bölmesi; `plan.h_baglantilar`) `cins` "uclu", yoksa "pano_eki".
    Yalnız okur; Motor'un çizimini ve sayımını değiştirmez. PK-01 paftasıyla: pano eki 19 dış + 10 iç, üçlü 5 dış + 4 iç."""
    cik = []
    for d in plan.duvarlar:
        for a, b in zip(d.panolar, d.panolar[1:]):
            e = a.a1
            x, y = (e, d.c) if d.yon == "x" else (d.c, e)
            uclu = any(abs(h.x - x) <= d.h + 3.5 and abs(h.y - y) <= d.h + 3.5 for h in plan.h_baglantilar)
            cik.append({"duvar": d.tur, "yon": d.yon, "c": d.c, "h": d.h, "e": e, "x": x, "y": y, "cins": "uclu" if uclu else "pano_eki"})
    return cik + uc_uca_ekler(plan)


def uc_uca_ekler(plan: "Plan") -> list:
    """D-29: aynı hatta uç uca gelen iki duvarın eki (giriş nişinin yan duvarı içeride hol duvarı olarak sürer; kapı duvarının T'si, 3'lü H).
    `pano_ekleri`'nin biçimi; duvar türü ve yarım kalınlık dış olanınki. Böyle birleşim yoksa boş (bugünkü planlar aynı)."""
    cik = []
    for a in plan.duvarlar:
        for b in plan.duvarlar:
            if a is b or a.yon != b.yon or a.hat != b.hat or abs(a.c - b.c) > 1e-6 or abs(a.p1 - b.p0) > 1e-6 or not a.panolar or not b.panolar:
                continue
            d = a if a.tur == "dis" or b.tur != "dis" else b
            e = a.p1
            x, y = (e, d.c) if d.yon == "x" else (d.c, e)
            uclu = any(abs(h.x - x) <= d.h + 3.5 and abs(h.y - y) <= d.h + 3.5 for h in plan.h_baglantilar)
            cik.append({"duvar": d.tur, "yon": d.yon, "c": d.c, "h": d.h, "e": e, "x": x, "y": y, "cins": "uclu" if uclu else "pano_eki"})
    return cik
