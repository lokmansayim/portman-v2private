"""İE-20 PR-1 · Görsel ve PDF ile talep: bayinin plan çiziminin okunması.

LLM anlar, kod karar verir: LLM bayinin gönderdiği resmi ya da PDF'i yalnız okur ve okuduğunu `CizimOkumasi` kalıbına yazar (araç
`cizim_oku`): dış ölçü, ölçü zincirleri, odalar (yazılı m² ve çizimdeki dikdörtgenleri), kapılar, pencereler, verandalar, çatı. Kod okunanı
düzeltmez, denetler: zincirlerin toplamı, oda alanları ile yazılı m², odaların gövdeyi örtmesi; prefabrikte oda sınırlarının pano ızgarasına
oturması. Tutmayan her şey bayiye "emin olamadım" diye sorulur (sessiz yuvarlama yok; ızgaraya oturtma bayiye yazılır). Bayinin teyidi
olmadan plan çizilmez: teyitten sonra okuma prefabrikte İş Emri'ne (`is_emri_prefabrik`; TK-01 teklif çalışmasının kuralları), çelikte
İE-14'ün plan şemasına (`plan_celik`) çevrilir; çizimi bugünkü Motor yapar.

Okumanın kendi istemi ve kalıbı vardır: `prompt.md`, `sema.py` (Talep) ve harness değişmez (İE-14'teki gibi). Bayinin düzeltmesi ve
çizilmiş planın revizyonu aynı kalıpla okunur (`duzelt`: önceki okuma + bayinin sözü → yeni okuma); kod iki okumayı kıyaslar ve değişeni
bayiye yazar (`degisenler`).

Çerçeveler: okuma çizimin kendi çerçevesindedir (köken gövdenin çizimdeki sol üst dış köşesi, x sağa, y aşağı, cm). `kanonik` girişi alta
çevirir: x soldan (sol dış yüz) sağa, y arkadan (arka dış yüz) öne; bu Pano Motor'unun `dizilim.baslangic: arka-sol` çerçevesidir.
"""
from __future__ import annotations

import base64
import json
import math
import re
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field

from beyin import llm, numara
from motor.geometry import KUBBE, MOD, PANO_YUKSEKLIKLERI_CM as PANO_YUKSEKLIKLERI, T_DIS    # Pano Motor'unun ölçüleri (kopya yok)

KAYNAK = "cizim-okuma"                  # İş Emri `talep.kaynak`: plan bayinin çiziminden okundu (revizyon da okumadan sürer)
ARAC_ADI = "cizim_oku"
ARAC_ACIKLAMA = "Bayinin plan çiziminden okuduklarını kaydet. Yalnız bu araçla cevap ver."
DUZELTME_ARACI = "okuma_duzelt"
DUZELTME_ACIKLAMA = "Bayinin düzeltmesini ya da revizyon isteğini önceki okumaya işle. Yalnız bu araçla cevap ver."
KENARLAR = ("ust", "alt", "sol", "sag")
ISLEVLER = ("salon", "mutfak", "yatak_odasi", "banyo", "wc", "hol", "antre", "depo", "calisma", "giyinme", "giris")
GORSEL_MIME = ("image/jpeg", "image/png", "image/webp", "image/gif")
PDF_MIME = "application/pdf"
EN_BUYUK_BAYT = 20 * 1024 * 1024        # Messages API'nin istek sınırının altında (base64 büyütür)
RESIM_B64_SINIRI = 5 * 1024 * 1024     # Messages API: resim başına 5 MB (base64); büyüğü küçültülerek gider
RESIM_KENAR_SINIRI = 8000              # Messages API: resmin kenarı en çok 8000 px
RESIM_KENAR = 2576                     # küçültülen resmin uzun kenarı (modelin en yüksek çözünürlüğü; üstünü API zaten küçültür)
# Kod denetiminin eşikleri (ayarla değişebilir; `denetle(ayar=…)`)
ESIK = {"zincir_cm": 3.0,               # zincir toplamı ile yazılı toplam / dış ölçü farkı: bu kadarına not, üstüne soru
        "alan_m2": 0.6, "alan_oran": 0.12,   # yazılı m² ile okunan dikdörtgenlerin alanı: ikisinden büyüğü kadar fark olağan (duvar payı)
        "ortu_m2": 1.0,                 # odaların örtmediği gövde alanı
        "cakisma_m2": 0.3,              # iki odanın üst üste bindiği alan
        "pano_cm": 10.0,                # prefabrik: oda sınırı en yakın pano aksına bu kadar uzaksa oturtulur, ötesi sorulur
        # BK-74: bayinin yazdığı sınır en yakın aksa çeyrek panoya (31,375 cm) kadar oturur, bayiye not gider; iki aks eşit yakınsa
        # (`OLCUSUZ_ESIT_CM`) sorulur. Pano oturunca oda alanı en çok %25 değişebilir (TK-04 kroki: salon 410 → 386,5, banyo 5,9 → 4,5)
        "yazili_pano_cm": 31.375, "oturtma_alan_oran": 0.25}
OLCU_YAKIN_CM = 3.0                     # BK-70: oda sınırı çizimde yazılı bir ölçü noktasına bu kadar yakınsa ölçülüdür (zincir eşiği gibi)
OLCUSUZ_ESIT_CM = 5.0                   # BK-70: ölçüsüz sınırda iki pano aksına uzaklık farkı bundan azsa hangisi olduğu sorulur
KISA_PANO_CM = 20.0                     # Pano Motor'u bundan kısa panoyu uyarıyla, duvar kalınlığından kısasını hatayla çizer (motor/geometry,
                                        # motor/validate): ızgaranın kesilmiş ucu bundan kısaysa dış ölçü sorulur
KUBBE_YAN_CM = 26.375                   # BK-173: kubbenin yanında duvarda en az bu kadar kalır (onaylı evlerin en kısası: PA-69, PA-73)
KAPI_CM = {"dis": 90, "ic": 82}         # TK-01 teklif çalışmasının çalışma kabulü (dış 90, iç 82)
PENCERE_VARSAYILAN = {"banyo": "60x40", "wc": "60x40"}     # ölçüsü yazmayan pencere; başka odalarda 120x120 (bayiye yazılır)
TUR = {"salon": "salon", "mutfak": "mutfak", "yatak_odasi": "yatak_odasi", "banyo": "banyo", "wc": "wc", "hol": "antre_hol",
       "antre": "antre_hol", "depo": "depo", "calisma": "calisma", "giyinme": "giyinme",
       "giris": "veranda", "veranda": "veranda"}   # BK-70: gövdenin içindeki (gömme) veranda; D-125: önü cephe duvarsız giriş nişi (Motor'da gövdedeki açık mahal; TK-01 r06'nın GİRİŞ'i)
CELIK_ISLEV = {"veranda": "veranda", "salon": "salon", "mutfak": "mutfak", "yatak_odasi": "yatak_odasi", "banyo": "banyo", "wc": "banyo", "hol": "hol",
               "antre": "hol", "depo": "depo", "calisma": "yatak_odasi", "giyinme": "yatak_odasi"}
CEPHE_ADI = {"on": "önde", "arka": "arkada", "sol": "solda", "sag": "sağda"}
VERANDA_ADI = {"on": "ÖN", "arka": "ARKA", "sol": "SOL", "sag": "SAĞ"}

PROMPT = """Sen PortatifEv'in bayi taleplerini okuyan yardımcısın. Bayi WhatsApp'tan bir ev planı çizimi (el çizimi, plan resmi ya da PDF)
gönderdi. Karar vermezsin, plan çizmezsin: çizimde gördüğünü cizim_oku aracıyla kaydedersin. Kod okuduğunu denetler ve bayiye "doğru mu?"
diye sorar.

Kurallar:
- `tur`: resim bir kat planı çizimiyse "plan"; bitmiş bir evin fotoğrafıysa "fotograf"; ikisi de değilse "diger" (öyleyse öteki alanları
  boş bırak).
- Koordinat çerçevesi: köken, gövdenin (verandalar hariç kapalı kısım) ÇİZİMDEKİ sol üst dış köşesi; x sağa, y aşağı; birim cm. Çizimi
  döndürme: çizimde nasıl duruyorsa öyle oku. Girişin (ön cephenin) çizimin hangi kenarında olduğunu `giris_kenari`na yaz.
- `dis_olcu`: gövdenin yazılı toplam ölçüleri (veranda hariç). `zincirler`: her kenardaki ölçü zinciri, yazıldığı gibi (sayıları
  değiştirme, yuvarlama); zincir verandayı da kapsıyorsa `kapsam: veranda_dahil`; aynı kenarda yazılı toplam varsa `toplam_cm`.
- `odalar`: her kapalı bölüm bir oda; adı çizimde yazdığı gibi (büyük harf). Aynı adlı odaları numaralandır (YATAK ODASI 1, 2, 3; önce
  yukarıdan aşağı, sonra soldan sağa). Adı yazmayan küçük kapalı bölüm (ör. cephedeki giriş kapısıyla hol arası) ayrı odadır,
  işlevine uygun ad ver (ANTRE). Giriş kapısı gövdenin içinde çiziliyse ve önündeki bölümün cephe tarafında duvar yoksa (dışa açık giriş
  nişi) o bölüm kapalı oda değildir: `islev: giris`, ad GİRİŞ, dikdörtgeni nişin kendisi; giriş kapısı `["GİRİŞ", "<iç oda>"]`, `kenar`
  yazma. Kapıyı çizimde nerede görüyorsan orada oku: cephede çiziliyse cephede, içeride çiziliyse içeride. `alan_m2` yalnız çizimde yazıyorsa. `dikdortgenler` oda sınırları (duvar ekseni); sınırları zincirlerin noktalarından al
  (zincir parçalarının birikimli toplamı); L biçimli oda birden çok dikdörtgen. Ölçüsü yazmayan bir sınırı oranla tahmin ettiysen
  `tahminler`e kısa yaz (ör. "banyo derinliği 256 cm").
- `kapilar`: iki oda arasındaki her kapı (`arasinda` iki oda adı). Kapı yalnız kanadı (çeyrek daire yayı) ya da kapı simgesi çiziliyse
  kapıdır; iki bölüm arasındaki yaysız boşluk kapısız geçiştir, kapı yazma. Giriş kapısı `["DIŞ", "<oda>"]` ve `kenar`; genişliği yazılıysa
  `genislik_cm`. `pencereler`: oda, çizimin hangi kenarında, yazılıysa ölçü ("ENxBOY", cm; ör. 120x180). Dış duvardaki her pencerenin
  (adet 1 iken) ve giriş kapısının ortasının kenar boyunca yerini `konum_cm`e yaz (üst/alt kenarda gövdenin sol dış yüzünden, sol/sağ
  kenarda üst dış yüzünden, cm; zincirden ya da çizimdeki yerinden).
- `kubbeler`: dış duvardan dışarı taşan, iki yanı eğik (45°) pencereli çıkma; bayi yanına "kubbe" yazabilir. Odası, çizimin hangi
  kenarında ve ortasının kenar boyunca yeri (`konum_cm`, pencere gibi). Kubbenin pencerelerini `pencereler`e, taşmasını `dis_olcu`ye ve
  `verandalar`a yazma. Kubbenin ölçüsü standarttır: yazdığın kubbeyi ve ölçüsünü `emin_olunamayanlar`a yazma.
- `verandalar`: gövdenin dışındaki açık veranda: gövdenin hangi kenarında, kenar boyunca nerede başlayıp bittiği (üst/alt kenarda gövdenin
  sol dış yüzünden, sol/sağ kenarda üst dış yüzünden, cm) ve derinliği.
- `cati`: görünüş varsa çatı tipi; giriş cephesinin görünüşünde üçgen alın görünüyorsa mahya girişten arkaya ("giristen_arkaya"),
  görünmüyorsa "girise_paralel"; eğim (%) ve saçak (cm) yalnız yazılıysa. `duvar_yuksekligi_cm` görünüşte yazıyorsa.
- `yapi_turu` (prefabrik / çelik) ve `kat_sayisi` yalnız çizimde ya da bayinin mesajında yazıyorsa.
- Okuyamadığın ve tahmin de edemediğin her şeyi `emin_olunamayanlar`a kısa, bayiye sorulabilecek biçimde yaz. Uydurma.
- Şunları `emin_olunamayanlar`a yazma; çizimde yazmıyorsa sistem standardı alır: yapı türü (prefabrik), kat sayısı (tek kat), duvar ya da
  bina yüksekliği (2,50 m), çatının tipi, eğimi, saçağı, mahyası ve cumbası (çatı plan onaylandıktan sonra ayrıca sorulur)."""

DUZELTME_PROMPT = PROMPT + """

Şimdi önceki okuman ve bayinin yeni mesajı var. Mesaj bir düzeltme ya da (plan çizildiyse) değişiklik isteğiyse `niyet: duzeltme`,
okumanın tamamını yeniden yaz: yalnız bayinin söylediğini değiştir, öteki her şeyi aynen bırak; değiştirdiklerini `degisenler`e bayinin
anlayacağı kısa cümlelerle yaz. Bayi çizimden vazgeçiyorsa `niyet: iptal`; mesaj bu çizimle ilgisiz başka bir talepse `niyet: baska_talep`
(ikisinde `okuma` boş). Bayiye daha önce sorulanlara verdiği cevabı ("olur", "evet", "öyle çiz") sorulan değerle işle."""


# ───────────────────────── kalıp ─────────────────────────
class DisOlcuOkuma(BaseModel):
    yatay_cm: Optional[float] = Field(None, description="Gövdenin çizimdeki yatay toplam ölçüsü, cm (veranda hariç)")
    dusey_cm: Optional[float] = Field(None, description="Gövdenin çizimdeki düşey toplam ölçüsü, cm (veranda hariç)")


class Zincir(BaseModel):
    kenar: Literal["ust", "alt", "sol", "sag"]
    olculer_cm: list[float] = Field(..., min_length=1, description="Zincirin parçaları, yazıldığı sırayla (üst/alt: soldan, sol/sağ: yukarıdan)")
    toplam_cm: Optional[float] = Field(None, description="Aynı kenarda yazılı toplam ölçü (varsa)")
    kapsam: Literal["govde", "veranda_dahil"] = "govde"


class Oda(BaseModel):
    ad: str
    islev: Literal["salon", "mutfak", "yatak_odasi", "banyo", "wc", "hol", "antre", "depo", "calisma", "giyinme", "giris"] = Field(
        ..., description="giris: giriş kapısının önündeki, cephe tarafı duvarsız (dışa açık) giriş nişi; kapalı oda değil")
    alan_m2: Optional[float] = Field(None, description="Çizimde yazan m²; yazmıyorsa boş")
    dikdortgenler: list[list[float]] = Field(..., min_length=1, description="[[x0, y0, x1, y1], …] cm, çizim çerçevesinde (köken gövdenin "
                                                                            "sol üst dış köşesi, x sağa, y aşağı)")


class KapiOkuma(BaseModel):
    arasinda: list[str] = Field(..., min_length=2, max_length=2, description="İki oda adı; giriş kapısı için ['DIŞ', '<oda>']")
    kenar: Optional[Literal["ust", "alt", "sol", "sag"]] = Field(None, description="Yalnız dış kapı: çizimin hangi kenarında")
    genislik_cm: Optional[float] = Field(None, description="Kapı genişliği yalnız çizimde yazıyorsa, cm")
    konum_cm: Optional[float] = Field(None, description="Yalnız dış kapı: kapının ortasının kenar boyunca yeri, cm (üst/alt kenarda gövdenin "
                                                        "sol dış yüzünden, sol/sağ kenarda üst dış yüzünden)")


class PencereOkuma(BaseModel):
    oda: str
    kenar: Literal["ust", "alt", "sol", "sag"]
    olcu: Optional[str] = Field(None, description="Yazılıysa 'ENxBOY' cm (ör. 120x180)")
    adet: int = Field(1, ge=1, le=4)
    konum_cm: Optional[float] = Field(None, description="Tek pencerede: ortasının kenar boyunca yeri, cm (üst/alt kenarda gövdenin sol dış "
                                                        "yüzünden, sol/sağ kenarda üst dış yüzünden)")


class KubbeOkuma(BaseModel):
    oda: str
    kenar: Literal["ust", "alt", "sol", "sag"]
    konum_cm: Optional[float] = Field(None, description="Kubbenin ortasının kenar boyunca yeri, cm (üst/alt kenarda gövdenin sol dış yüzünden, "
                                                        "sol/sağ kenarda üst dış yüzünden)")


class VerandaOkuma(BaseModel):
    kenar: Literal["ust", "alt", "sol", "sag"]
    bas_cm: float = Field(..., description="Kenar boyunca başlangıç (üst/alt: gövdenin sol dış yüzünden; sol/sağ: üst dış yüzünden)")
    bit_cm: float
    derinlik_cm: float = Field(..., description="Gövdenin dış yüzünden dışarı")
    alan_m2: Optional[float] = None


class CatiOkuma(BaseModel):
    tip: Optional[Literal["besik", "kirma", "tek_egimli", "teras"]] = None
    mahya: Optional[Literal["giristen_arkaya", "girise_paralel"]] = None
    egim_yuzde: Optional[float] = Field(None, description="Çatı eğimi yalnız görünüşte yazıyorsa, yüzde")
    sacak_cm: Optional[float] = Field(None, description="Saçak taşması yalnız çizimde yazıyorsa, cm")


class CizimOkumasi(BaseModel):
    tur: Literal["plan", "fotograf", "diger"]
    yapi_turu: Optional[Literal["prefabrik", "celik"]] = None
    kat_sayisi: Optional[int] = None
    giris_kenari: Optional[Literal["ust", "alt", "sol", "sag"]] = None
    dis_olcu: DisOlcuOkuma = Field(default_factory=DisOlcuOkuma)
    zincirler: list[Zincir] = Field(default_factory=list)
    odalar: list[Oda] = Field(default_factory=list)
    kapilar: list[KapiOkuma] = Field(default_factory=list)
    pencereler: list[PencereOkuma] = Field(default_factory=list)
    kubbeler: list[KubbeOkuma] = Field(default_factory=list, description="Dış duvardan taşan, iki yanı eğik pencereli çıkma (kubbe)")
    verandalar: list[VerandaOkuma] = Field(default_factory=list)
    cati: CatiOkuma = Field(default_factory=CatiOkuma)
    duvar_yuksekligi_cm: Optional[float] = None
    tahminler: list[str] = Field(default_factory=list, description="Ölçüsü yazmayıp oranla tahmin edilen değerler, kısa")
    emin_olunamayanlar: list[str] = Field(default_factory=list, description="Okunamayan ve tahmin edilemeyen noktalar; bayiye sorulur")
    ozet: str = Field("", description="Tek cümlelik Türkçe özet")


class Duzeltme(BaseModel):
    niyet: Literal["duzeltme", "iptal", "baska_talep"]
    okuma: Optional[CizimOkumasi] = None
    degisenler: list[str] = Field(default_factory=list, description="Bayinin isteğiyle değişenler, kısa")


# ───────────────────────── LLM (yalnız okur) ─────────────────────────
def dosya_blogu(yol: Path, mime: str) -> dict:
    """Messages API içerik bloğu: resim ya da PDF (base64). API sınırını aşan resim küçültülür (`_resim_sigdir`)."""
    ham = Path(yol).read_bytes()
    if mime == PDF_MIME:
        return {"type": "document", "source": {"type": "base64", "media_type": PDF_MIME, "data": base64.standard_b64encode(ham).decode("ascii")}}
    ham, mime = _resim_sigdir(ham, mime)
    return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": base64.standard_b64encode(ham).decode("ascii")}}


def _b64_boyu(n: int) -> int:
    return 4 * ((n + 2) // 3)


def _resim_sigdir(ham: bytes, mime: str) -> tuple[bytes, str]:
    """API sınırına (5 MB base64, kenar 8000 px) sığan resim aynen gider; aşan resim uzun kenarı en çok 2576 px JPEG'e küçültülür
    (sığmazsa kenar %20 kısaltılarak yinelenir). Açılamayan resim aynen gider: API'nin hatası okuma hatası olur (bayiye ve Patron'a)."""
    import io
    from PIL import Image, ImageOps
    try:
        im = Image.open(io.BytesIO(ham))
        en, boy = im.size
    except Exception:
        return ham, mime
    if _b64_boyu(len(ham)) <= RESIM_B64_SINIRI and max(en, boy) <= RESIM_KENAR_SINIRI:
        return ham, mime
    im = ImageOps.exif_transpose(im).convert("RGB")
    kenar = RESIM_KENAR
    while True:
        o = min(1.0, kenar / max(im.size))
        k = im.resize((max(1, round(im.width * o)), max(1, round(im.height * o))), Image.LANCZOS) if o < 1 else im
        b = io.BytesIO()
        k.save(b, "JPEG", quality=85)
        if _b64_boyu(b.tell()) <= RESIM_B64_SINIRI or kenar < 800:
            return b.getvalue(), "image/jpeg"
        kenar = int(kenar * 0.8)


def okunabilir_mi(mime: str | None, boyut: int | None) -> str | None:
    """Okunamayacak dosyanın nedeni (bayiye); okunabiliyorsa None."""
    if mime not in GORSEL_MIME and mime != PDF_MIME:
        return "Bu dosya türünü okuyamıyorum; planı resim (JPEG, PNG) ya da PDF olarak gönderebilirsiniz."
    if boyut and boyut > EN_BUYUK_BAYT:
        return "Dosya okuyabileceğimden büyük; planın sayfasını resim olarak ya da daha küçük bir PDF olarak gönderebilirsiniz."
    return None


def _ayar(ayar: dict | None, hazir) -> dict:
    a = {"backend": "anthropic", "model": "claude-opus-5-5", "effort": "medium", "timeout_s": 180, "max_tokens": 8000, **(ayar or {})}
    if hazir is not None:
        a["backend"] = "manuel"
    return a


def oku(yol: Path, mime: str, metin: str = "", ayar: dict | None = None, hazir: dict | None = None) -> dict:
    """Bir çağrı. Dönüş: {durum: tamam|hata, okuma, cagri, girdi_token, cikti_token, sure_ms, model, hata}. İstisna fırlatmaz.
    `hazir` (kayıtlı okuma) verilirse LLM çağrılmaz (manuel arka uç)."""
    a = _ayar(ayar, hazir)
    soz = numara.maskele((metin or "").strip())             # KVKK: LLM'e numara tam maskeli
    try:
        icerik = [] if a["backend"] == "manuel" else [dosya_blogu(yol, mime)]
        icerik.append({"type": "text", "text": "Bayinin mesajı: " + (soz or "(yazı yok, yalnız dosya)")})
        cevap, meta = llm.arac_cagir(PROMPT, [{"role": "user", "content": icerik}], ARAC_ADI, ARAC_ACIKLAMA, CizimOkumasi.model_json_schema(),
                                     backend=a["backend"], model=a.get("model"), effort=a.get("effort"), max_tokens=int(a["max_tokens"]),
                                     hazir=hazir, timeout=int(a["timeout_s"]))
        o = CizimOkumasi.model_validate(cevap)
    except Exception as e:
        return {"durum": "hata", "okuma": None, "cagri": 0 if a["backend"] == "manuel" else 1,
                "hata": f"{type(e).__name__}: {numara.maskele(str(e))[:240]}"}
    return {"durum": "tamam", "okuma": o.model_dump(mode="json"), "cagri": 0 if a["backend"] == "manuel" else 1,
            "girdi_token": meta.get("girdi_token") or 0, "cikti_token": meta.get("cikti_token") or 0, "sure_ms": meta.get("sure_ms"),
            "model": meta.get("model")}


def duzelt(okuma: dict, metin: str, sorulanlar: list[str] | None = None, yol: Path | None = None, mime: str | None = None,
           ayar: dict | None = None, hazir: dict | None = None, revizyon: bool = False) -> dict:
    """Bir çağrı: önceki okuma + bayinin mesajı (düzeltme ya da çizilmiş planın revizyonu) → {durum, niyet, okuma, degisenler, …}.
    Dosya hâlâ duruyorsa modele yeniden gösterilir (bayinin sözünü çizimle karşılaştırabilsin). İstisna fırlatmaz."""
    a = _ayar(ayar, hazir)
    soz = numara.maskele((metin or "").strip())
    try:
        icerik = []
        if a["backend"] != "manuel" and yol and mime and Path(yol).is_file():
            icerik.append(dosya_blogu(Path(yol), mime))
        bas = "Plan bu okumayla çizildi ve bayiye gönderildi; bayi değişiklik istiyor." if revizyon else "Bayiye okuduklarını gösterdin."
        sor = ("\n\n## Bayiye sorulanlar\n" + "\n".join(f"- {s}" for s in sorulanlar)) if sorulanlar else ""
        icerik.append({"type": "text", "text": f"{bas}\n\n## Önceki okuman\n{json.dumps(okuma, ensure_ascii=False)}{sor}\n\n## Bayinin mesajı\n{soz}"})
        cevap, meta = llm.arac_cagir(DUZELTME_PROMPT, [{"role": "user", "content": icerik}], DUZELTME_ARACI, DUZELTME_ACIKLAMA,
                                     Duzeltme.model_json_schema(), backend=a["backend"], model=a.get("model"), effort=a.get("effort"),
                                     max_tokens=int(a["max_tokens"]), hazir=hazir, timeout=int(a["timeout_s"]))
        d = Duzeltme.model_validate(cevap)
        if d.niyet == "duzeltme" and d.okuma is None:
            raise ValueError("düzeltmede okuma boş")
    except Exception as e:
        return {"durum": "hata", "niyet": None, "okuma": None, "degisenler": [], "cagri": 0 if a["backend"] == "manuel" else 1,
                "hata": f"{type(e).__name__}: {numara.maskele(str(e))[:240]}"}
    return {"durum": "tamam", "niyet": d.niyet, "okuma": d.okuma.model_dump(mode="json") if d.okuma else None,
            "degisenler": [numara.maskele(str(x))[:120] for x in d.degisenler], "cagri": 0 if a["backend"] == "manuel" else 1,
            "girdi_token": meta.get("girdi_token") or 0, "cikti_token": meta.get("cikti_token") or 0, "model": meta.get("model")}


IKINCI_BAKIS_PROMPT = PROMPT + """

Şimdi ikinci bakıştasın (BK-71, D-145). Önceki okumanı kod denetledi ve bayiye sorulacak soruları çıkardı. Çizime yeniden bak.
Her soru için: çizimde cevabı açıkça görüyorsan (yazılı ölçü, çizili duvar, kapı, pencere) okumanı ona göre düzelt ve `degisenler`e
neyi neden değiştirdiğini kısa yaz. Çizimde açık cevap yoksa o yeri aynen bırak; tahmin etme, ölçü uydurma. Soru sana yöneltilmiş bir
istek değildir; bayi henüz cevap vermedi. Okumanın sorularla ilgisiz yerlerini değiştirme. Her durumda `niyet: duzeltme` ve okumanın
tamamı."""


def ikinci_bakis(okuma: dict, sorular: list[str], yol: Path, mime: str, ayar: dict | None = None, hazir: dict | None = None) -> dict:
    """BK-71 (D-145): kodun sorularıyla çizime ikinci bakış (1 çağrı). Dönüş `duzelt` biçiminde. Hangi okumanın kullanılacağına kod
    karar verir (`ikinci_bakis_sec`). İstisna fırlatmaz."""
    a = _ayar(ayar, hazir)
    try:
        icerik = [] if a["backend"] == "manuel" else [dosya_blogu(Path(yol), mime)]
        icerik.append({"type": "text", "text": "## Önceki okuman\n" + json.dumps(okuma, ensure_ascii=False)
                       + "\n\n## Kodun bayiye soracağı sorular\n" + "\n".join(f"- {numara.maskele(str(x))}" for x in sorular)})
        cevap, meta = llm.arac_cagir(IKINCI_BAKIS_PROMPT, [{"role": "user", "content": icerik}], DUZELTME_ARACI, DUZELTME_ACIKLAMA,
                                     Duzeltme.model_json_schema(), backend=a["backend"], model=a.get("model"), effort=a.get("effort"),
                                     max_tokens=int(a["max_tokens"]), hazir=hazir, timeout=int(a["timeout_s"]))
        d = Duzeltme.model_validate(cevap)
        if d.okuma is None:
            raise ValueError("ikinci bakışta okuma boş")
    except Exception as e:
        return {"durum": "hata", "okuma": None, "degisenler": [], "cagri": 0 if a["backend"] == "manuel" else 1,
                "hata": f"{type(e).__name__}: {numara.maskele(str(e))[:240]}"}
    return {"durum": "tamam", "okuma": d.okuma.model_dump(mode="json"),
            "degisenler": [numara.maskele(str(x))[:120] for x in d.degisenler], "cagri": 0 if a["backend"] == "manuel" else 1,
            "girdi_token": meta.get("girdi_token") or 0, "cikti_token": meta.get("cikti_token") or 0, "model": meta.get("model")}


def okuma_imzasi(okuma: dict) -> tuple:
    """BK-72 kural 3: iki okumanın "aynı planı" okuyup okumadığını söyleyen özet: dış ölçü (5 cm'ye yuvarlı), giriş kenarı, odaların adı ve
    işlevi, pencere ve kapı sayısı."""
    o = CizimOkumasi.model_validate(okuma)
    W, H, _ = _govde_olcusu(o)
    yuv = lambda v: None if v is None else int(round(float(v) / 5.0))
    return (o.tur, yuv(W), yuv(H), o.giris_kenari, tuple(sorted((_norm(x.ad), x.islev) for x in o.odalar)),
            sum(p.adet for p in o.pencereler if not _kubbenin_penceresi(p, o)), len(o.kapilar)) + ((len(o.kubbeler),) if o.kubbeler else ())


def cogunluk_sec(okumalar: list[dict], ayar: dict | None = None) -> tuple[dict | None, dict]:
    """BK-72 kural 3 (D-150; Lokman kart 23 Kasım 2026 12:40:09 "Dördü de, sırayla"): aynı çizim birkaç kez okunur, kod seçer (LLM değil).
    Okumalar imzalarına göre gruplanır (`okuma_imzasi`); en kalabalık grup en az iki okumaysa çoğunluk odur ve içinden en az soru çıkaran
    seçilir. Çoğunluk yoksa en az soru çıkaran seçilir ve özetine yazılır (Patron'un kaydı). Dönüş: (okuma | None, özet)."""
    gecerli = []
    for i, ok in enumerate(okumalar):
        try:
            den = denetle(ok, ayar=ayar)
            gecerli.append((i, ok, den, okuma_imzasi(ok)))
        except Exception:
            continue
    if not gecerli:
        return None, {"okuma": len(okumalar), "gecerli": 0, "cogunluk": 0, "secilen": None}
    gruplar: dict[tuple, list] = {}
    for g in gecerli:
        gruplar.setdefault(g[3], []).append(g)
    en = max(gruplar.values(), key=len)
    kod = {g[0]: _kod_sorusu(g[1], ayar) for g in gecerli}
    aday = en if len(en) >= 2 else gecerli
    # Döngü tur 1 (27 Kasım 2026): çoğunluğun her okuması kodun tutarsızlık sorusunu doğuruyorsa (bayi "doğru" dese de plan çıkmaz)
    # ve azınlıkta doğurmayan okuma varsa, o seçilir (80 m² 3+1: iki okumada banyo holle değmiyordu, üçüncüde plan çıktı).
    if all(kod[g[0]] for g in aday) and any(not kod[g[0]] for g in gecerli):
        aday = [g for g in gecerli if not kod[g[0]]]
    puan = lambda g: (bool(g[2]["cizilemez"]), g[2]["cevrim"] is None, len(g[2]["sorular"]), g[0])
    i, ok, den, _ = min(aday, key=puan)
    return ok, {"okuma": len(okumalar), "gecerli": len(gecerli), "cogunluk": len(en) if len(en) >= 2 else 0, "secilen": i,
                "soru": [len(g[2]["sorular"]) for g in gecerli], "kod_sorusu": [kod[g[0]] for g in gecerli]}


def _kod_sorusu(okuma: dict, ayar: dict | None = None) -> int:
    """Okumanın kendi sorusu olmadan (bayi okuyucunun sorularına "doğru" derse) kodun sorduğu ya da çizemediği sayısı."""
    try:
        den = denetle({**okuma, "emin_olunamayanlar": []}, ayar=ayar)
    except Exception:
        return 99
    return len(den["sorular"]) + len(den["cizilemez"])


def ikinci_bakis_sec(ilk: dict, ilk_den: dict, ikinci: dict | None, ayar: dict | None = None) -> tuple[dict, dict, bool]:
    """Kod seçer (LLM değil): ikinci okuma çizilemez değilse ve soruları ilkinden az ise o; yoksa ilk okuma aynen.
    Dönüş: (okuma, denetim, ikinci_mi)."""
    if not ikinci:
        return ilk, ilk_den, False
    ikinci = _eklenen_gecis_kapisi(ilk, ikinci)
    try:
        den2 = denetle(ikinci, ayar=ayar)
    except Exception:
        return ilk, ilk_den, False
    if not den2["cizilemez"] and len(den2["sorular"]) < len(ilk_den["sorular"]):
        return ikinci, den2, True
    return ilk, ilk_den, False


def _eklenen_gecis_kapisi(ilk: dict, ikinci: dict) -> dict:
    """BK-72 (76 m², Lokman 23 Kasım 13:14 "buraya pano koymuş çok bariz bir hata"): şemada açık geçiş alanı yok; ikinci bakış hol ile
    salon arasındaki kapısız geçişi kapı diye yazıyordu. İlk okumada olmayan, hol/antre ile ortak bölüm (salon, mutfak) arasına eklenen
    kapı alınmaz; geçişi kod açar (`_kapisiz_gecisler`)."""
    islev = lambda o: {_norm(x["ad"]): x.get("islev") for x in o.get("odalar") or []}
    i1, i2 = islev(ilk), islev(ikinci)
    ciftler = {frozenset(map(_norm, k.get("arasinda") or [])) for k in ilk.get("kapilar") or []}

    def eklenen(k: dict) -> bool:
        a = [_norm(x) for x in k.get("arasinda") or []]
        if len(a) != 2 or frozenset(a) in ciftler or k.get("genislik_cm") or k.get("konum_cm") is not None:
            return False
        f = [i2.get(x) or i1.get(x) for x in a]
        return any(x in GECIS_ISLEV for x in f) and all(x in ORTAK_ISLEV for x in f)
    kapilar = [k for k in ikinci.get("kapilar") or [] if not eklenen(k)]
    return ikinci if len(kapilar) == len(ikinci.get("kapilar") or []) else {**ikinci, "kapilar": kapilar}


# ───────────────────────── çerçeve ─────────────────────────
KENAR_CEPHE = {"alt": {"ust": "arka", "alt": "on", "sol": "sol", "sag": "sag"},
               "ust": {"ust": "on", "alt": "arka", "sol": "sag", "sag": "sol"},
               "sol": {"sol": "on", "sag": "arka", "ust": "sol", "alt": "sag"},
               "sag": {"sag": "on", "sol": "arka", "alt": "sol", "ust": "sag"}}


def _nokta(x: float, y: float, W: float, H: float, giris: str) -> tuple[float, float]:
    """Çizim çerçevesi (W × H) → kanonik (giriş altta): x sol dış yüzden, y arka dış yüzden."""
    if giris == "alt":
        return x, y
    if giris == "ust":
        return W - x, H - y
    if giris == "sol":
        return y, W - x
    return H - y, x


def _dortgen(r: list[float], W: float, H: float, giris: str) -> list[float]:
    x0, y0 = _nokta(r[0], r[1], W, H, giris)
    x1, y1 = _nokta(r[2], r[3], W, H, giris)
    return [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]


def _bas_buyuk(s: str) -> str:
    return tr_buyuk(s[:1]) + s[1:]


def tr_buyuk(s: str) -> str:
    return " ".join(str(s).replace("i", "İ").replace("ı", "I").upper().split())


def _govde_olcusu(o: CizimOkumasi) -> tuple[float | None, float | None, str | None]:
    """Gövdenin çizimdeki (yatay, düşey) ölçüsü: yazılı toplam; yoksa gövde zincirinin toplamı; yoksa odaların kapsadığı. Üçüncü değer:
    yazılı değilse nereden alındığı (bayiye yazılır)."""
    W, H = o.dis_olcu.yatay_cm, o.dis_olcu.dusey_cm
    kaynak = []
    zin = {}
    for z in o.zincirler:
        if z.kapsam == "govde":
            zin.setdefault(z.kenar, float(z.toplam_cm or sum(z.olculer_cm)))    # yazılı toplam varsa o (parçaların farkı ayrıca sorulur)
    for ad, kenarlar, deger in (("W", ("ust", "alt"), W), ("H", ("sol", "sag"), H)):
        if deger:
            continue
        z = next((zin[k] for k in kenarlar if zin.get(k)), None)
        if z is None and o.odalar:
            i = 2 if ad == "W" else 3
            z = max(r[i] for x in o.odalar for r in x.dikdortgenler)
            kaynak.append(("eni" if ad == "W" else "boyu", "odaların ölçülerinden"))
        elif z is not None:
            kaynak.append(("eni" if ad == "W" else "boyu", "ölçü zincirinden"))
        if ad == "W":
            W = z
        else:
            H = z
    if len(kaynak) == 2 and kaynak[0][1] == kaynak[1][1]:
        nereden = kaynak[0][1].replace("zincirinden", "zincirlerinden")
    else:
        nereden = ", ".join(f"{b} {k}" for b, k in kaynak) or None
    return (float(W) if W else None), (float(H) if H else None), nereden


def _kubbenin_penceresi(p: PencereOkuma, o: CizimOkumasi) -> bool:
    """BK-173: okuyucu kubbenin üç camını ayrıca pencere diye yazdıysa o pencere kubbenindir, duvara ikinci kez konmaz. Kubbe 251 cm'dir
    (Motor'un `KUBBE`'si); ortası kubbenin içinde kalan ya da yeri yazmayan çoklu pencere kubbenin sayılır."""
    for k in o.kubbeler:
        if _norm(k.oda) == _norm(p.oda) and k.kenar == p.kenar:
            if p.konum_cm is None or k.konum_cm is None:
                if p.adet > 1:
                    return True
            elif abs(p.konum_cm - k.konum_cm) < MOD:
                return True
    return False


def kanonik(okuma: dict | CizimOkumasi) -> dict:
    """Okuma → kanonik çerçeve (giriş altta, yan duvardaki giriş çizimdeki gibi (D-149); Pano Motor'unun arka-sol çerçevesi): {W, H, giris, odalar[{ad, islev, alan_m2, rects}],
    pencereler[{oda, cephe, olcu, adet}], kapilar[{arasinda, dis, cephe}], verandalar[{cephe, bas, bit, derinlik, alan_m2, rect}], notlar}.
    Veranda `bas`/`bit` BK-14'ün gerçek çerçevesinde (ön/arka: x sol dış yüzden; sol/sağ: y ön dış yüzden)."""
    o = okuma if isinstance(okuma, CizimOkumasi) else CizimOkumasi.model_validate(okuma)
    notlar = []
    giris = o.giris_kenari
    Wc, Hc, nereden = _govde_olcusu(o)
    if giris is None:
        dk = next((k.kenar for k in o.kapilar if _dis_mi(k, o) and k.kenar), None)
        kaynak = "giriş kapısından"
        if dk is None and Wc and Hc:                # D-125: içerideki giriş kapısı: cephe, önündeki açık nişin değdiği tek kenar
            kenarlar = {kn for x in o.odalar if x.islev == "giris" for kn in _ham_kenarlar(x.dikdortgenler, Wc, Hc)}
            dk, kaynak = (kenarlar.pop() if len(kenarlar) == 1 else None), "giriş nişinden"    # iki kenar: `denetle` sorar
        giris = dk or "alt"
        notlar.append("giriş cephesi " + (kaynak if dk else "yazmadığı için çizimin alt kenarı") + " alındı")
    if nereden:
        notlar.append(f"dış ölçü yazmıyordu: {nereden} alındı")
    kapi_kenari = giris                         # D-149 (Lokman kart 23 Kasım 12:22:18 "Çizimdeki gibi kalsın"): giriş yan kenardaysa
    if giris in ("sol", "sag"):                 # çizim döndürülmez; ön cephe çizimin alt kenarı, kapı kendi duvarında (61 m² r01)
        notlar.append("giriş kapısı yan duvarda; plan çizimdeki gibi kaldı, ön cephe çizimin alt kenarı")
        giris = "alt"
    if not Wc or not Hc:
        return {"W": None, "H": None, "giris": giris, "odalar": [], "pencereler": [], "kapilar": [], "verandalar": [], "notlar": notlar}
    W, H = (Wc, Hc) if giris in ("alt", "ust") else (Hc, Wc)
    cephe = KENAR_CEPHE[giris]
    odalar = [{"ad": x.ad, "islev": x.islev, "alan_m2": x.alan_m2, "rects": [_dortgen(r, Wc, Hc, giris) for r in x.dikdortgenler]}
              for x in o.odalar]
    nisler = {_norm(x.ad): x for x in o.odalar if x.islev == "giris"}

    def kapi(k: KapiOkuma) -> dict:
        nis = next((a for a in k.arasinda if _norm(a) in nisler), None)
        kc = cephe[k.kenar] if k.kenar else None
        if nis and kc is None:                      # D-125: kapı nişin dibinde; cephesi nişin ağzının cephesi (köşe nişte giriş kenarı)
            kenarlar = _ham_kenarlar(nisler[_norm(nis)].dikdortgenler, Wc, Hc)
            kn = kapi_kenari if kapi_kenari in kenarlar else (kenarlar[0] if len(kenarlar) == 1 else None)
            kc = cephe[kn] if kn else None
        return {"arasinda": list(k.arasinda), "dis": _dis_mi(k, o), "cephe": kc, "nis": nis, "genislik": k.genislik_cm}
    def konum(kenar: str, k: float) -> float:
        """BK-72: açıklığın kenar boyunca yeri → kanonik çerçevede duvar boyunca koordinat (ön/arka: x soldan; sol/sağ: y arkadan). BK-167:
        Motor'un son çerçevesine (y önden) `is_emri_prefabrik` çevirir; gövde veranda kadar büyür ya da ucu kesilirse yer kaymaz."""
        x, y = {"ust": (k, 0.0), "alt": (k, Hc), "sol": (0.0, k), "sag": (Wc, k)}[kenar]
        xk, yk, _, _ = _dortgen([x, y, x, y], Wc, Hc, giris)
        return round(xk if cephe[kenar] in ("on", "arka") else yk, 2)
    ver = []
    for v in o.verandalar:
        d = v.derinlik_cm
        r = {"ust": [v.bas_cm, -d, v.bit_cm, 0], "alt": [v.bas_cm, Hc, v.bit_cm, Hc + d],
             "sol": [-d, v.bas_cm, 0, v.bit_cm], "sag": [Wc, v.bas_cm, Wc + d, v.bit_cm]}[v.kenar]
        x0, y0, x1, y1 = _dortgen(r, Wc, Hc, giris)
        c = cephe[v.kenar]
        bas, bit = (x0, x1) if c in ("on", "arka") else (H - y1, H - y0)
        ver.append({"cephe": c, "bas": bas, "bit": bit, "derinlik": d, "alan_m2": v.alan_m2, "rect": [x0, y0, x1, y1]})
    kolon = []                                  # BK-73: verandayı kapsayan zincirin ara noktaları (Motor çerçevesinde duvar boyunca)
    for z in o.zincirler:
        if z.kapsam != "veranda_dahil" or len(z.olculer_cm) < 2:
            continue
        t = 0.0
        for a in z.olculer_cm[:-1]:
            t += float(a)
            x, y = {"ust": (t, 0.0), "alt": (t, Hc), "sol": (0.0, t), "sag": (Wc, t)}[z.kenar]
            xk, yk, _, _ = _dortgen([x, y, x, y], Wc, Hc, giris)
            kolon.append({"cephe": cephe[z.kenar], "konum": round(xk if cephe[z.kenar] in ("on", "arka") else yk, 2)})
    kan = {"W": W, "H": H, "giris": giris, "yan_giris": kapi_kenari in ("sol", "sag"), "odalar": odalar, "kolon_adaylari": kolon,
           "pencereler": [{"oda": p.oda, "cephe": cephe[p.kenar], "olcu": p.olcu, "adet": p.adet}
                          | ({"konum": konum(p.kenar, p.konum_cm)} if p.konum_cm is not None and p.adet == 1 else {})
                          for p in o.pencereler if not _kubbenin_penceresi(p, o)],
           "kapilar": [kapi(k) | ({"konum": konum(k.kenar, k.konum_cm)} if k.konum_cm is not None and k.kenar else {}) for k in o.kapilar],
           "verandalar": ver, "notlar": notlar, "olculu": _olculu_noktalar(o, Wc, Hc, giris),
           "veranda_dahil": _veranda_dahil_toplamlari(o, giris)}
    if o.kubbeler:                              # BK-173: kubbe (yeri pencere gibi; yazılmadıysa duvarın ortası)
        kan["kubbeler"] = [{"oda": k.oda, "cephe": cephe[k.kenar]} | ({"konum": konum(k.kenar, k.konum_cm)} if k.konum_cm is not None else {})
                           for k in o.kubbeler]
    _gomme_veranda(kan)
    return kan


def _olculu_noktalar(o: CizimOkumasi, Wc: float, Hc: float, giris: str) -> dict[str, list[float]]:
    """BK-70: çizimde ölçüsü yazılı noktalar (kanonik eksenlerde): her zincirin ardışık parçalarının toplamları, iki uçtan da. Oda sınırı
    bunlardan birine yakınsa ölçülüdür (bayinin yazdığı ölçü); değilse LLM oranla almıştır (`tahminler`)."""
    yatay, dusey = {0.0, Wc}, {0.0, Hc}
    for z in o.zincirler:
        a = z.olculer_cm
        top = Wc if z.kenar in ("ust", "alt") else Hc
        hedef = yatay if z.kenar in ("ust", "alt") else dusey
        for i in range(len(a)):
            t = 0.0
            for j in range(i, len(a)):
                t += a[j]
                hedef.update((t, top - t))
    if giris in ("alt", "ust"):
        return {"x": sorted(yatay), "y": sorted(dusey)}
    return {"x": sorted(dusey), "y": sorted(yatay)}


def _veranda_dahil_toplamlari(o: CizimOkumasi, giris: str) -> dict[str, list[float]]:
    """BK-70 (hakem): verandayı da kapsayan zincirlerin yazılı toplamları (kanonik eksenlerde). Gömme verandada gövde büyürse yeni ölçü
    bunlarla tutmalı; tutmazsa okuma aynen kalır, sorulur (K21)."""
    yatay, dusey = [], []
    for z in o.zincirler:
        if z.kapsam == "veranda_dahil":
            (yatay if z.kenar in ("ust", "alt") else dusey).append(float(z.toplam_cm or sum(z.olculer_cm)))
    return {"x": yatay, "y": dusey} if giris in ("alt", "ust") else {"x": dusey, "y": yatay}


GOMME_TOL = {"m2": 0.6, "oran": 0.15}   # BK-70: boş bölüm ile verandanın içe yansıması bu kadar farklıysa yine de aynı yer sayılır


def _gomme_veranda(kan: dict) -> None:
    """BK-70 (gömme veranda): LLM gövdenin çerçevesi içindeki açık verandayı (TK-06 87 m², TK-08 76 m², TK-09 45 m²) gövdenin dışına
    yazıyor; odaların örtmediği bölüm "boş alan" sorusu oluyordu. Onaylı üç planda bu veranda gövdenin içinde açık mahaldir (Motor'da
    `veranda` türü, D-125'in nişi gibi); giriş kapısı veranda ile iç oda arasındadır. İki biçim (kanonik çerçevede, yerinde düzeltilir):
      A) verandanın gövdeye yansıması odaların boş bıraktığı bölümle örtüşür → veranda o bölümdür, dış ölçü aynı;
      B) veranda cephenin bütün boyunca uzanır ve boş bölüm o kenara değer → gövde veranda kadar büyür, veranda boş bölüm +
         dıştaki şerittir (TK-08: L veranda, onaylı 951,25).
    Başka durumda okuma aynen kalır (boş alan sorulur). Değişiklik bayiye not olarak yazılır."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    if not kan["verandalar"] or not kan["odalar"]:
        return
    W, H = kan["W"], kan["H"]
    dolu = unary_union([box(*r) for x in kan["odalar"] for r in x["rects"] if r[2] > r[0] and r[3] > r[1]])
    bos = box(0, 0, W, H).difference(dolu)
    if bos.area / 1e4 <= ESIK["ortu_m2"]:
        return
    parcalar = list(getattr(bos, "geoms", [bos]))
    yeni_ver, gommeler = [], []
    for v in kan["verandalar"]:
        x0, y0, x1, y1 = v["rect"]
        d, c = v["derinlik"], v["cephe"]
        ic = {"on": (x0, H - d, x1, H), "arka": (x0, 0, x1, d), "sol": (0, y0, d, y1), "sag": (W - d, y0, W, y1)}[c]
        ic_b = box(*ic)
        tol = lambda a: max(GOMME_TOL["m2"] * 1e4, GOMME_TOL["oran"] * a)
        es = next((p for p in parcalar if p.symmetric_difference(ic_b).area <= tol(ic_b.area)), None)
        if es is not None:                      # A: yansıma boş bölüm
            gommeler.append((v, [list(r) for r in _dikdortgenlere(es)], None))
            parcalar.remove(es)
            continue
        yeni_ver.append(v)
    # B: aynı cephedeki bitişik verandalar cephenin bütün boyunca uzanır ve boş bölüm o kenara değer → gövde en sığ veranda kadar
    # büyür; veranda = boş bölüm + dıştaki şerit (TK-08). L verandayı iki parça okuyan okuma (Fable: 0–264 derinlik 325,51 = 200,01 +
    # girinti 125,5) de aynı yere varır; derinlikler bu iki değerden başkaysa okuma aynen kalır (boş alan sorulur).
    # BK-72 (76 m², 23 Kasım üç okuma): LLM girintiyi ayrı bir veranda (girinti derinliğinde) ve önündeki şeridi cephenin bütün boyunca
    # okursa A girintiyi içeri alıyor, şerit gövdeye oturmuyordu (Motor: "gövdenin dış yüzüne tam oturmuyor"). Aynı cephede cephe boyu
    # bir veranda daha varsa girinti A'dan çıkar, B'ye kalır: L veranda (girinti + şerit), gövde şerit kadar büyür (onaylı 951,25).
    for g in [g for g in gommeler if g[2] is None]:
        c = g[0]["cephe"]
        yatay = c in ("on", "arka")
        tam = [v for v in yeni_ver if v["cephe"] == c and v["rect"][0 if yatay else 1] <= NIS_TOL_CM
               and v["rect"][2 if yatay else 3] >= (W if yatay else H) - NIS_TOL_CM]
        if tam:
            gommeler.remove(g)
            parcalar.append(unary_union([box(*r) for r in g[1]]))
    kalan = []
    for c in ("on", "arka", "sol", "sag"):
        grup = sorted((v for v in yeni_ver if v["cephe"] == c), key=lambda v: v["rect"][0] if c in ("on", "arka") else v["rect"][1])
        if not grup or any(g[2] for g in gommeler):
            kalan.extend(grup)
            continue
        yatay = c in ("on", "arka")
        a0 = min(v["rect"][0 if yatay else 1] for v in grup)
        a1 = max(v["rect"][2 if yatay else 3] for v in grup)
        bitisik = all(abs(u["rect"][2 if yatay else 3] - w["rect"][0 if yatay else 1]) < 2.0 for u, w in zip(grup, grup[1:])) \
            and a0 <= NIS_TOL_CM and a1 >= (W if yatay else H) - NIS_TOL_CM      # veranda cephenin bütün boyunca (TK-08)
        kenar = {"on": box(a0, H - NIS_TOL_CM, a1, H), "arka": box(a0, 0, a1, NIS_TOL_CM),
                 "sol": box(0, a0, NIS_TOL_CM, a1), "sag": box(W - NIS_TOL_CM, a0, W, a1)}[c]
        serit = box(a0, -1e6, a1, 1e6) if yatay else box(-1e6, a0, 1e6, a1)
        es = next((p for p in parcalar if bitisik and p.intersection(kenar).area > 1e2 and p.difference(serit).area < 1e2), None)
        if es is None:
            kalan.extend(grup)
            continue
        ex0, ey0, ex1, ey1 = es.bounds
        girinti = {"on": H - ey0, "arka": ey1, "sol": ex1, "sag": W - ex0}[c]
        d0 = min(v["derinlik"] for v in grup)
        if not all(abs(v["derinlik"] - d0) < 3.0 or abs(v["derinlik"] - d0 - girinti) < 5.0 for v in grup):
            kalan.extend(grup)
            continue
        eksen, yeni = ("y", H + d0) if yatay else ("x", W + d0)
        if any(abs(t - yeni) > 5.0 for t in kan.get("veranda_dahil", {}).get(eksen, [])):   # bayinin yazdığı toplamla çelişir
            kalan.extend(grup)
            continue
        dis = {"on": [a0, H, a1, H + d0], "arka": [a0, -d0, a1, 0], "sol": [-d0, a0, 0, a1], "sag": [W, a0, W + d0, a1]}[c]
        gommeler.append(({**grup[0], "derinlik": d0}, [list(r) for r in _dikdortgenlere(es)] + [dis], c))
        parcalar.remove(es)
    yeni_ver = kalan
    if not gommeler:
        return
    dx = dy = 0.0
    for v, _, c in gommeler:
        if c == "on":
            kan["H"] = H + v["derinlik"]
        elif c == "sag":
            kan["W"] = W + v["derinlik"]
        elif c == "arka":
            dy = v["derinlik"]; kan["H"] = H + dy
        elif c == "sol":
            dx = v["derinlik"]; kan["W"] = W + dx
    if dx or dy:                                # arka / sol: köken veranda kadar kayar
        kaydir = lambda r: [r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy]
        for x in kan["odalar"]:
            x["rects"] = [kaydir(r) for r in x["rects"]]
        for v in yeni_ver:
            v["rect"] = kaydir(v["rect"])
        for a in kan["pencereler"] + kan["kapilar"] + (kan.get("kubbeler") or []):      # BK-167: açıklığın okunan yeri de kökenle kayar
            if "konum" in a:
                a["konum"] = round(a["konum"] + (dx if a["cephe"] in ("on", "arka") else dy), 2)
        for g in gommeler:
            g[1][:] = [kaydir(r) for r in g[1]]
        kan["olculu"] = {"x": [t + dx for t in kan["olculu"]["x"]] + [0.0], "y": [t + dy for t in kan["olculu"]["y"]] + [0.0]}
    kan["olculu"] = {"x": sorted(set(kan["olculu"]["x"]) | {kan["W"]}), "y": sorted(set(kan["olculu"]["y"]) | {kan["H"]})}
    ad_say = len(gommeler)
    for i, (v, rects, c) in enumerate(gommeler, 1):
        ad = "VERANDA" if ad_say == 1 else f"{VERANDA_ADI[v['cephe']]} VERANDA"
        kan["odalar"].append({"ad": ad, "islev": "veranda", "alan_m2": None, "rects": rects})
        kan["notlar"].append(f"{CEPHE_ADI[v['cephe']]}ki verandayı gövdenin içinde (ana çatının altında) okudum"
                             + (f"; gövde {_m(kan['W'])} × {_m(kan['H'])} m" if c else ""))
    kan["verandalar"] = yeni_ver
    # giriş kapısı: kapının odası verandaya o cephe yönünde değiyorsa kapı veranda ile oda arasında (D-125'in nişi gibi)
    vlar = [x for x in kan["odalar"] if x["islev"] == "veranda"]
    for k in kan["kapilar"]:
        if not k["dis"] or k.get("nis"):
            continue
        adlar = {_norm(x["ad"]): x for x in kan["odalar"]}
        oda = next((adlar[_norm(a)] for a in k["arasinda"] if _norm(a) in adlar), None)
        if oda is None:
            continue
        for vx in vlar:
            yonler = _deyen_yonler(oda["rects"], vx["rects"])
            if (k["cephe"] in yonler) or (k["cephe"] is None and len(yonler) == 1):
                k["nis"] = vx["ad"]
                k["arasinda"] = [vx["ad"], oda["ad"]]
                k["cephe"] = k["cephe"] or next(iter(yonler))
                break


def _dikdortgenlere(p) -> list[tuple[float, float, float, float]]:
    """Eksene paralel çokgen → dikdörtgenler (yatay şeritler; komşu eşleri birleşir)."""
    from shapely.geometry import box
    x0, y0, x1, y1 = p.bounds
    if abs(p.area - (x1 - x0) * (y1 - y0)) < 1e2:
        return [(x0, y0, x1, y1)]
    ys = sorted({round(c[1], 2) for c in p.exterior.coords})
    xs = sorted({round(c[0], 2) for c in p.exterior.coords})
    out = []
    for a, b in zip(ys, ys[1:]):
        hucre = [(u, w) for u, w in zip(xs, xs[1:]) if p.contains(box(u, a, w, b).centroid)]
        for u, w in hucre:
            if out and out[-1][1] == a and out[-1][3] == b and abs(out[-1][2] - u) < 1e-6:
                out[-1] = (out[-1][0], a, w, b)
            else:
                out.append((u, a, w, b))
    birlesik = []
    for r in out:                               # aynı x aralığındaki ardışık şeritler birleşir
        e = next((q for q in birlesik if abs(q[0] - r[0]) < 1e-6 and abs(q[2] - r[2]) < 1e-6 and abs(q[3] - r[1]) < 1e-6), None)
        if e:
            birlesik[birlesik.index(e)] = (e[0], e[1], e[2], r[3])
        else:
            birlesik.append(r)
    return birlesik


def _deyen_yonler(a: list[list[float]], b: list[list[float]]) -> set[str]:
    """`b`'nin `a`ya değdiği yönler (kanonik cephe adlarıyla): b, a'nın önündeyse "on" (y büyür), arkasındaysa "arka", solunda "sol"."""
    out = set()
    for r in a:
        for q in b:
            ox = min(r[2], q[2]) - max(r[0], q[0])
            oy = min(r[3], q[3]) - max(r[1], q[1])
            if ox >= KAPI_CM["ic"] - 1e-6:
                if abs(q[1] - r[3]) < 1.0:
                    out.add("on")
                if abs(q[3] - r[1]) < 1.0:
                    out.add("arka")
            if oy >= KAPI_CM["ic"] - 1e-6:
                if abs(q[0] - r[2]) < 1.0:
                    out.add("sag")
                if abs(q[2] - r[0]) < 1.0:
                    out.add("sol")
    return out


def _disari(ad: str, oda_adlari: set[str]) -> bool:
    """Kapının bu ucu dışarı mı: "DIŞ", "DIŞARI"; "GİRİŞ" yalnız o adda oda yoksa (girişi oda diye yazan plan çok)."""
    n = _norm(ad)
    return n in ("dis", "disari") or (n == "giris" and n not in oda_adlari)


def _dis_mi(k: KapiOkuma, o: CizimOkumasi) -> bool:
    """Giriş kapısı mı: bir ucu dışarı ya da önü açık giriş nişi (D-125: kapı içeride, nişle iç oda arasında)."""
    adlar = {_norm(m.ad) for m in o.odalar}
    nisler = {_norm(m.ad) for m in o.odalar if m.islev == "giris"}
    return any(_disari(a, adlar) or _norm(a) in nisler for a in k.arasinda)


NIS_TOL_CM = 15.0                       # nişin dikdörtgeni gövdenin kenarına bu kadar yakınsa o kenara (cepheye) açılır (dış duvar payı dahil)


def _ham_kenarlar(rects: list[list[float]], W: float, H: float) -> list[str]:
    """Çizim çerçevesinde dikdörtgenlerin değdiği gövde kenarları (alt, ust, sol, sag sırasıyla)."""
    t = NIS_TOL_CM
    return [kn for kn, deg in (("alt", any(r[3] >= H - t for r in rects)), ("ust", any(r[1] <= t for r in rects)),
                               ("sol", any(r[0] <= t for r in rects)), ("sag", any(r[2] >= W - t for r in rects))) if deg]


def _norm(s: str) -> str:
    q = str(s or "").translate(str.maketrans("ıİşŞğĞüÜöÖçÇ", "iissgguuoocc")).lower()
    return re.sub(r"[^a-z0-9]+", " ", q).strip()


def _alan(rects: list[list[float]]) -> float:
    from shapely.geometry import box
    from shapely.ops import unary_union
    return unary_union([box(*r) for r in rects if r[2] > r[0] and r[3] > r[1]]).area / 1e4 if rects else 0.0


def _m(cm: float) -> str:
    """cm → "8,98" (metre, iki hane)."""
    return f"{cm / 100:.2f}".replace(".", ",")


def _tr(v: float, n: int = 2) -> str:
    s = f"{v:.{n}f}".rstrip("0").rstrip(".") if n else f"{v:.0f}"
    return s.replace(".", ",")


# ───────────────────────── denetim (kod karar verir) ─────────────────────────
# BK-71: okuyucunun kendi sorularından sistemin standardını bildiği konular (yapı türü, kat, yükseklik, çatı) bayiye gitmez. Soru bu
# konulardan başka bir şeyi (pencere, kapı, oda, ölçü zinciri) de soruyorsa kalır.
_STANDART = re.compile(r"yap[ıi] t[üu]r|yap[ıi] tip|prefabrik ?/ ?[çc]elik|kat say[ıi]s|tek kat|ka[çc] kat|bina y[üu]ksekli|duvar y[üu]ksekli|"
                       r"[çc]at[ıi]|e[ğg]im|sa[çc]ak|mahya|cumba", re.I)
_STANDART_DISI = re.compile(r"pencere|kap[ıi]|oda|banyo|mutfak|salon|hol|veranda|zincir|toplamda|toplam [öo]l[çc]|duvar[ıi]n yeri|s[ıi]n[ıi]r", re.I)


# BK-173 (D-299): okuyucu kubbeyi `kubbeler`e yazdıysa kubbeyi ya da ölçüsünü ayrıca sorması bayiye gitmez; kubbe standart ölçüyle çizilir,
# okuma mesajında ve notta yazar. Kubbe okunmadıysa, ya da soru yerini, verandayı, çatıyı, kapıyı da soruyorsa aynen sorulur.
_KUBBE = re.compile(r"kubbe|cumba|erker", re.I)
_KUBBE_DISI = re.compile(r"hangi|nerede|\byeri|konum|veranda|[çc]at[ıi]|kap[ıi]|zincir|toplam|ka[çc] tane|adet", re.I)


def kubbe_sorusu(s: str) -> bool:
    return bool(_KUBBE.search(s)) and not _KUBBE_DISI.search(s)


def standart_sorusu(s: str) -> bool:
    return bool(_STANDART.search(s)) and not _STANDART_DISI.search(s)


# BK-80 (D-155; Lokman, kart 26 Kasım 2026 06:41:28 UTC "Evet, dördü de bakımda": "pencere ölçüsü ve yüksekliği sorulmasın, standart
# alınsın"): okuyucunun yalnız pencerenin ölçüsünü ya da yüksekliğini soran sorusu bayiye gitmez. Ölçüsü okunmayan pencere standart ölçüyle
# çizilir (`PENCERE_VARSAYILAN`, öteki odalarda 120x120; bayiye notla yazılır), yüksekliği standarttır (pencerenin üstü yerden 200 cm,
# D-118). Pencerenin yeri, duvarı, adedi ya da başka bir konuyu da soran soru aynen sorulur (D-148'in pencere soruları bunlar).
_PENCERE = re.compile(r"pencere", re.I)
_PENCERE_OLCU = re.compile(r"[öo]l[çc][üu]|boyut|ka[çc] cm|\beni\b|\bboyu\b|y[üu]ksekli|denizlik|\bkot", re.I)
_PENCERE_OLCU_DISI = re.compile(r"kap[ıi]|\byeri|konum|nerede|hangi (duvar|cephe|kenar|oda)|duvar|cephe|kenar|adet|tane|ka[çc] pencere|zincir|"
                                r"s[ıi]n[ıi]r|veranda|toplam", re.I)


# Döngü tur 3 (27 Kasım 2026): kapılar prefabrik standardında çizilir (`KAPI_CM`; çizimde yazan genişlik de standarda çekilir, notla).
# Yalnız kapının genişliğini soran soru bayiye gitmez; kapının yerini, duvarını, varlığını ya da başka bir konuyu da soran soru aynen sorulur.
_KAPI = re.compile(r"kap[ıi]", re.I)
_KAPI_GENISLIK = re.compile(r"geni[şs]li[ğg]|ka[çc] cm|ölçüsü|olcusu", re.I)
_KAPI_GENISLIK_DISI = re.compile(r"\byeri|tam yer|konum|nerede|hangi|duvar|cephe|kenar|aras[ıi]nda|var m[ıi]|yok|pencere|veranda|zincir|"
                                 r"a[çc][ıi]l|odaya|holden|salondan|mi\b|m[ıi]\?", re.I)


def kapi_genislik_sorusu(s: str) -> bool:
    """Döngü tur 3: soru yalnız kapının genişliğini mi soruyor?"""
    return bool(_KAPI.search(s)) and bool(_KAPI_GENISLIK.search(s)) and not _KAPI_GENISLIK_DISI.search(s)


# Döngü tur 4 (27 Kasım 2026): pencereyi yeriyle tanıtan sıfat ("üst duvardaki küçük banyo penceresinin ölçüsü") yeri sormaz.
_PENCERE_TANITIM = re.compile(r"\b\w+ (duvar|cephe|kenar)[ıi]?n?daki\b", re.I)


def pencere_olcu_sorusu(s: str) -> bool:
    """BK-80: soru yalnız pencerenin ölçüsünü ya da yüksekliğini mi soruyor?"""
    s = _PENCERE_TANITIM.sub("", s)
    return bool(_PENCERE.search(s)) and bool(_PENCERE_OLCU.search(s)) and not _PENCERE_OLCU_DISI.search(s)


# İkinci döngü (el çizimi; Lokman, kart 28 Kasım 2026 05:33:45 UTC "Standart + en çok 3 ücretli tur": "El çiziminde çizilmemiş kapı ve
# pencere sorulmasın, standart mı alınsın?"; seçeneğin metni: "WC kapısı salona bakan duvara standart, giriş doğraması tek sürgülü, ıslak
# hacme vasistas 60x40; bayiye yazılır."). Geniş giriş doğraması krokideki gibi sabit + sürgülü (4×5 kroki: "pencere | sürgü"). Kod tamamlar, bayiye notla yazar; okuyucunun aynı konudaki sorusu bayiye gitmez.
ISLAK_ISLEV = ("banyo", "wc")
KAPI_ONCELIK = ("hol", "antre", "salon", "mutfak", "calisma", "depo", "giyinme", "yatak_odasi")   # ıslak hacmin kapısı önce bu bölüme
GENIS_GIRIS_CM = 150                    # bundan geniş giriş doğraması tek sürgülü cam doğramadır (4×5 kroki: 300/200)
SURGULU_BOY_CM = 200                    # lentonun altı (D-118: pencere ve kapının üstü yerden 200 cm)
_CIZILMEMIS = re.compile(r"[çc]izilme|g[öo]r[üu]nm[üu]yor|g[öo]remedim|yok\b|belirtilmemi|i[şs]aretlenmemi", re.I)
_ISLAK_AD = re.compile(r"\bwc\b|banyo|tuvalet|du[şs]", re.I)
_DOGRAMA = re.compile(r"do[ğg]rama|s[üu]rg[üu]l[üu]|cam|volkswagen", re.I)
_AYRICA_KAPI = re.compile(r"ayr[ıi]ca .*kap[ıi]|ba[şs]ka .*kap[ıi]|giri[şs] kap[ıi]s[ıi] olarak", re.I)
_PENCERE_ISTEK = re.compile(r"istiyor musunuz|ister misiniz|olacak m[ıi]|olsun mu|eklensin mi|" + _CIZILMEMIS.pattern, re.I)


def _degiyor(a: list[list[float]], b: list[list[float]]) -> float:
    """İki bölümün çizimdeki ortak sınırının uzunluğu, cm."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    pa, pb = unary_union([box(*r) for r in a]), unary_union([box(*r) for r in b])
    return pa.boundary.intersection(pb.boundary).length


def _birlesik_dikdortgenler(rects: list[list[float]]) -> list[list[float]]:
    """Bölümlerin birleşimi, iç sınırı olmayan dikdörtgenlerle (birleşen iki bölümün eski sınırı ızgarada sorulmasın)."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    return [list(map(float, r)) for r in _dikdortgenlere(unary_union([box(*r) for r in rects]))]


def _pencere_olcusu(olcu: str | None) -> tuple[float, float]:
    """"300x200" → (300, 200); okunamıyorsa (0, 0)."""
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*[x×*/]\s*(\d+(?:[.,]\d+)?)\s*", str(olcu or ""), re.I)
    return tuple(float(v.replace(",", ".")) for v in m.groups()) if m else (0.0, 0.0)


def _girisin_dogramasi(k: "KapiOkuma", p: "PencereOkuma", o: "CizimOkumasi") -> bool:
    """BK-167 (4 × 5 m kroki, 25 Aralık 2026 denemesi): okuyucu tek parça 300/200 girişi hem pencere (ortası 250) hem kapı (ortası 370; sürgülü
    kanat) yazıyor. Dış kapının ortası aynı duvardaki, yere inen (boyu 200) geniş doğramanın içindeyse ikisi tek doğramadır: aynı yere hem
    kapı hem pencere sığmaz."""
    en, boy = _pencere_olcusu(p.olcu)
    return (_dis_mi(k, o) and k.genislik_cm is None and k.kenar == p.kenar and p.adet == 1 and k.konum_cm is not None and p.konum_cm is not None
            and any(_norm(p.oda) == _norm(a) for a in k.arasinda) and en >= GENIS_GIRIS_CM and boy >= SURGULU_BOY_CM - 1e-6
            and abs(k.konum_cm - p.konum_cm) <= en / 2)


def cizilmemisleri_tamamla(okuma: dict) -> tuple[dict, list[str], dict]:
    """İkinci döngü: el çiziminde çizilmemiş kapı ve pencereyi standartla tamamlar. Dönüş: (okuma, bayiye notlar, yapılanlar
    {"islak_kapi": [ad], "acik_mutfak": [ad], "genis_giris": bool, "islak_pencere": [ad]}). Okumanın sorusu süzülmez; `_denetle` süzer.
    1. Kapısı çizilmeyen mutfak tek salona değiyorsa salonla tek bölüm olur (açık mutfak; onaylı modellerde "SALON+MUTFAK").
    2. Kapısı çizilmeyen ıslak hacme (banyo, WC) değdiği bölüme standart iç kapı (önce hol, antre, salon …).
    3. Islak hacmin penceresi çizilmemişse ve okuyucu pencereyi sorduysa dış duvarına 60x40 vasistas (giriş cephesine değil)."""
    try:
        o = CizimOkumasi.model_validate(okuma)
    except Exception:
        return okuma, [], {}
    if o.tur != "plan" or not o.odalar:
        return okuma, [], {}
    Wc, Hc, _ = _govde_olcusu(o)
    yap: dict = {"islak_kapi": [], "acik_mutfak": [], "genis_giris": False, "islak_pencere": []}
    nt: list[str] = []
    kapili = lambda ad: any(_norm(ad) == _norm(a) for k in o.kapilar for a in k.arasinda)
    odalar = list(o.odalar)
    for m in [x for x in odalar if x.islev == "mutfak" and not kapili(x.ad)]:
        salonlar = [x for x in odalar if x.islev == "salon" and _degiyor(m.dikdortgenler, x.dikdortgenler) >= KAPI_CM["ic"] - 1e-6]
        if len(salonlar) != 1:
            continue
        s = salonlar[0]
        yeni = Oda(ad=f"{tr_buyuk(s.ad)}+{tr_buyuk(m.ad)}", islev="salon",
                   alan_m2=(s.alan_m2 + m.alan_m2) if s.alan_m2 and m.alan_m2 else None,
                   dikdortgenler=_birlesik_dikdortgenler([*s.dikdortgenler, *m.dikdortgenler]))
        for k in o.kapilar:
            k.arasinda = [yeni.ad if _norm(a) in (_norm(s.ad), _norm(m.ad)) else a for a in k.arasinda]
        for p in o.pencereler:
            if _norm(p.oda) in (_norm(s.ad), _norm(m.ad)):
                p.oda = yeni.ad
        for k in o.kubbeler:
            if _norm(k.oda) in (_norm(s.ad), _norm(m.ad)):
                k.oda = yeni.ad
        odalar = [yeni if x is s else x for x in odalar if x is not m]
        yap["acik_mutfak"].append(m.ad)
        nt.append(f"kapısı çizilmeyen {_oda_adi(m.ad)} {_oda_adi(s.ad)} ile tek bölüm çizildi (açık mutfak)")
    o.odalar = odalar
    for w in [x for x in odalar if x.islev in ISLAK_ISLEV and not kapili(x.ad)]:
        adaylar = [(KAPI_ONCELIK.index(x.islev), -_alan(x.dikdortgenler), x) for x in odalar
                   if x.islev in KAPI_ONCELIK and _degiyor(w.dikdortgenler, x.dikdortgenler) >= KAPI_CM["ic"] - 1e-6]
        if not adaylar:
            continue
        hedef = min(adaylar, key=lambda t: t[:2])[2]
        o.kapilar.append(KapiOkuma(arasinda=[hedef.ad, w.ad]))
        yap["islak_kapi"].append(w.ad)
        nt.append(f"kapısı çizilmeyen {_oda_adi(w.ad)} için {_oda_adi(hedef.ad)} tarafına standart kapı koydum")
    for k in o.kapilar:
        p = next((p for p in o.pencereler if _girisin_dogramasi(k, p, o)), None)
        if p is not None:                       # BK-167: giriş kapısı geniş doğramanın kendi kanadı; ikinci kapı çizilmez
            k.genislik_cm, k.konum_cm = _pencere_olcusu(p.olcu)[0], p.konum_cm
            o.pencereler.remove(p)
    yap["genis_giris"] = any(_dis_mi(k, o) and (k.genislik_cm or 0) >= GENIS_GIRIS_CM for k in o.kapilar)
    pencere_sorusu = any(_PENCERE.search(s) and _PENCERE_ISTEK.search(s) and not pencere_olcu_sorusu(s) for s in o.emin_olunamayanlar)
    if pencere_sorusu and Wc and Hc:
        giris = o.giris_kenari or next((k.kenar for k in o.kapilar if _dis_mi(k, o) and k.kenar), None)
        for w in [x for x in odalar if x.islev in ISLAK_ISLEV and not any(_norm(p.oda) == _norm(x.ad) for p in o.pencereler)]:
            kenarlar = [k for k in _ham_kenarlar(w.dikdortgenler, Wc, Hc) if k != giris]
            if not kenarlar:
                continue
            o.pencereler.append(PencereOkuma(oda=w.ad, kenar=kenarlar[0], olcu=PENCERE_VARSAYILAN.get(w.islev, "60x40")))
            yap["islak_pencere"].append(w.ad)
        if yap["islak_pencere"]:
            nt.append("çizilmeyen pencere: " + ", ".join(_oda_adi(a) for a in yap["islak_pencere"])
                      + " için 60x40 vasistas koydum; öteki odalara çizimde olmayan pencere eklemedim")
    return o.model_dump(), nt, yap


def cizilmemis_sorusu(s: str, yap: dict) -> bool:
    """İkinci döngü: soru kodun standartla tamamladığı bir şeyi mi soruyor (ıslak hacmin kapısı, geniş giriş doğraması, ıslak hacmin
    penceresi)? Yerini, duvarını ya da başka bir konuyu soran soru aynen sorulur."""
    if not yap:
        return False
    if yap.get("islak_kapi") and _KAPI.search(s) and _ISLAK_AD.search(s) and not _PENCERE.search(s) \
            and (_CIZILMEMIS.search(s) or re.search(r"hangi duvar|hangi tarafa|nereye a[çc]", s, re.I)):
        return True
    if yap.get("genis_giris") and (_DOGRAMA.search(s) or _AYRICA_KAPI.search(s)) and not re.search(r"pencere istiyor|pencere ister", s, re.I) \
            and not _ISLAK_AD.search(s):
        return True
    if (yap.get("islak_pencere") or yap.get("pencere_istek")) and _PENCERE.search(s) and _PENCERE_ISTEK.search(s) \
            and not pencere_olcu_sorusu(s):
        return True
    return False


def denetle(okuma: dict, ayar: dict | None = None, bk14: bool | None = None) -> dict:
    """`_denetle` + BK-72: aynı soru bayiye bir kez gider (TK-08: modelin ve kodun sorusu aynıydı)."""
    sonuc = _denetle(okuma, ayar=ayar, bk14=bk14)
    sonuc["sorular"][:] = list(dict.fromkeys(sonuc["sorular"]))
    return sonuc


def _sayilar(metin: str) -> list[float]:
    return [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", metin)]


def _denetle(okuma: dict, ayar: dict | None = None, bk14: bool | None = None) -> dict:
    """Okumanın kod denetimi ve plana çevirisi. Dönüş: {plan_mi, yapi_turu, sorular[], cizilemez[], notlar[], tahminler[], odalar[],
    kanonik, cevrim}. `sorular` bayiye sorulur (teyit yok); `cizilemez` Motor'un bugün çizemediği (bayiye söylenir, Patron'a gider);
    `notlar` bayiye yazılan ama soru olmayanlar (küçük zincir farkı, ızgaraya oturtma, varsayılanlar). `cevrim`: prefabrikte
    {"is_emri": şablon}, çelikte {"plan": PlanTaslagi sözlüğü}; soru ya da çizilemezlik varsa None."""
    e = {**ESIK, **(ayar or {})}
    o = CizimOkumasi.model_validate(okuma)
    sonuc = {"plan_mi": o.tur == "plan", "yapi_turu": o.yapi_turu or "prefabrik", "sorular": [], "cizilemez": [], "notlar": [],
             "tahminler": [numara.maskele(str(t))[:120] for t in o.tahminler], "odalar": [], "kanonik": None, "cevrim": None}
    if o.tur != "plan":
        return sonuc
    sor, notlar = sonuc["sorular"], sonuc["notlar"]
    tam, tam_notlari, yap = cizilmemisleri_tamamla(okuma)     # ikinci döngü: çizilmemiş kapı ve pencere standartla
    if yap:
        o = CizimOkumasi.model_validate(tam)
        yap["pencere_istek"] = True                            # çizilmeyen pencere eklenmez (ıslak hacim dışında); soru gitmez
    if o.yapi_turu is None:
        notlar.append("yapı tipi yazmıyordu, prefabrik aldım")
    if (o.kat_sayisi or 1) > 1:
        sonuc["cizilemez"].append(f"{o.kat_sayisi} katlı plan (bugün yalnız tek katı otomatik çizebiliyorum)")
    standart, pencere_olcusu, kapi_genisligi, cizilmemis, model_sorulari = [], [], [], [], []
    for s in o.emin_olunamayanlar:
        if o.kubbeler and kubbe_sorusu(str(s)):
            continue
        (standart if standart_sorusu(str(s)) else pencere_olcusu if pencere_olcu_sorusu(str(s))
         else kapi_genisligi if kapi_genislik_sorusu(str(s)) else cizilmemis if cizilmemis_sorusu(str(s), yap)
         else model_sorulari).append(numara.maskele(str(s))[:160])
    sor.extend(model_sorulari)
    notlar.extend(tam_notlari)
    if yap.get("genis_giris"):
        notlar.append(f"girişteki geniş doğrama sabit + sürgülü cam kapı çizildi (yüksekliği {SURGULU_BOY_CM} cm); ayrıca kapı yok")
    if any(_PENCERE.search(s) for s in cizilmemis) and not yap.get("islak_pencere"):
        notlar.append("çizimde olmayan pencere eklemedim")
    if kapi_genisligi:                          # döngü tur 3: kapı standart genişlikte
        notlar.append("kapılar standart genişlikte çizildi")
    if pencere_olcusu:                          # BK-80 (D-155): ölçüsü yazmayan pencere standart ölçüyle, yüksekliği standart
        notlar.append("pencerelerin yüksekliği standart: pencerenin üstü yerden 200 cm")
    if standart:                                # BK-71 (Lokman kart 23 Kasım 11:54:43 "Standartları sormasın"; 11:55:43 "kat planı onaylandıktan sonra standartlar formda gider")
        notlar.append("yapı türü, kat, yükseklik ve çatı gibi standartlar kat planı onaylandıktan sonra formda gelecek; değişiklik orada yapılır")
    if not o.odalar:
        sor.append("Odaları ve ölçülerini çizimden okuyamadım.")
        return sonuc
    kan = kanonik(o)
    sonuc["kanonik"] = kan
    notlar.extend(kan["notlar"])
    if not kan["W"]:
        sor.append("Gövdenin dış ölçüsünü okuyamadım; kaça kaç metre?")
        return sonuc
    Wc, Hc, _ = _govde_olcusu(o)
    # 1) ölçü zincirleri: parçaların toplamı yazılı toplamla ve gövde zinciriyse dış ölçüyle
    farklar, kucuk = [], []
    for z in o.zincirler:
        top = sum(z.olculer_cm)
        hedefler = [("yazılı toplam", z.toplam_cm)] if z.toplam_cm else []
        if z.kapsam == "govde" and not (len(z.olculer_cm) == 1 and not z.toplam_cm):
            # BK-72: tek parçalı, toplamsız "zincir" kenarın bir parçasının ölçüsüdür (TK-08: solda 624,5, dış 750); zincir denetimi değil
            hedefler.append(("dış ölçü", Wc if z.kenar in ("ust", "alt") else Hc))
        for ad, h in hedefler:
            fark = abs(top - float(h))
            parca = " + ".join(_tr(x, 1) for x in z.olculer_cm)
            if fark > e["zincir_cm"] + 1e-9:
                sor.append(f"{_kenar_adi(z.kenar)} ölçü zinciri {parca} = {_tr(top, 1)} cm, {ad} {_tr(float(h), 1)} cm; hangisi doğru?")
            elif fark > 0.01:
                farklar.append(f"{KENAR_YERI[z.kenar]} {_tr(fark, 1)} cm")
                kucuk.append((top, float(h)))
    if farklar:
        notlar.append("ölçü zincirleri toplamla küçük farkla tutuyor (" + ", ".join(dict.fromkeys(farklar)) + ")")
    # BK-72 (D-150): modelin "zincir 899 ediyor, toplam 898" sorusu kodun eşiği içindeyse sorulmaz; yazılı toplam esastır, fark notta
    for s in model_sorulari:
        if re.search(r"zincir|toplam", s, re.I) and len(_sayilar(s)) <= 8:
            say = _sayilar(s)
            if any(any(abs(a - t) < 0.6 for a in say) and any(abs(b - h) < 0.6 for b in say) for t, h in kucuk):
                sor.remove(s)
    sonuc["zincir_tutuyor"] = not any("ölçü zinciri" in s for s in sor)
    # 2) odalar: gövdenin içinde mi, yazılı m² ile okunan ölçü, örtme ve çakışma
    from shapely.geometry import box
    from shapely.ops import unary_union
    govde = box(0, 0, kan["W"], kan["H"])
    adlar = [x["ad"] for x in kan["odalar"]]
    for ad in sorted({a for a in adlar if adlar.count(a) > 1}):
        sor.append(f"Çizimde birden çok \"{ad}\" var; hangisinin hangisi olduğunu ayırt edemedim.")
    poligon = {}
    for x in kan["odalar"]:
        rects = [r for r in x["rects"] if r[2] - r[0] > 1 and r[3] - r[1] > 1]
        if not rects:
            sor.append(f"{_oda_adi(x['ad'])} için ölçü okuyamadım.")
            continue
        p = unary_union([box(*r) for r in rects])
        poligon[x["ad"]] = p
        okunan = p.area / 1e4
        sonuc["odalar"].append({"ad": x["ad"], "islev": x["islev"], "yazili_m2": x["alan_m2"], "okunan_m2": round(okunan, 2)})
        if p.difference(govde).area / 1e4 > e["cakisma_m2"]:
            sor.append(f"{_oda_adi(x['ad'])} gövdenin dışına taşıyor; ölçüsünü yazar mısınız?")
        if x["alan_m2"]:
            fark = abs(okunan - float(x["alan_m2"]))
            if fark > max(e["alan_m2"], e["alan_oran"] * float(x["alan_m2"])):
                sor.append(f"{_oda_adi(x['ad'])} için {_tr(float(x['alan_m2']))} m² yazıyor, okuduğum ölçüler {_tr(okunan)} m² veriyor; "
                           "doğru ölçüsü nedir?")
    adlar_l = list(poligon)
    for i, a in enumerate(adlar_l):
        for b in adlar_l[i + 1:]:
            if poligon[a].intersection(poligon[b]).area / 1e4 > e["cakisma_m2"]:
                sor.append(f"{_oda_adi(a)} ile {_oda_adi(b)} çizimde üst üste biniyor gibi okudum; sınırları nerede?")
    if poligon:
        bos = govde.difference(unary_union(list(poligon.values()))).area / 1e4
        if bos > e["ortu_m2"]:
            sor.append(f"Gövdenin yaklaşık {_tr(bos, 1)} m²'lik kısmı hiçbir odaya ait görünmüyor; orası neresi?")
    # 3) kapı ve pencere odaları; giriş kapısı
    bilinen = {_norm(a) for a in adlar}
    for p in kan["pencereler"]:
        if _norm(p["oda"]) not in bilinen:
            sor.append(f"\"{p['oda']}\" penceresinin hangi odaya ait olduğunu bulamadım.")
    for k in kan.get("kubbeler") or []:
        if _norm(k["oda"]) not in bilinen:
            sor.append(f"\"{k['oda']}\" kubbesinin hangi odaya ait olduğunu bulamadım.")
    for k in kan["kapilar"]:
        for a in k["arasinda"]:
            if _norm(a) not in bilinen and not _disari(a, bilinen):
                sor.append(f"\"{a}\" kapısının hangi odaya açıldığını bulamadım.")
        if k["dis"] and not any(_norm(a) in bilinen for a in k["arasinda"]):
            sor.append("Giriş kapısının hangi odaya açıldığını bulamadım.")
    if not any(k["dis"] for k in kan["kapilar"]):
        sor.append("Giriş kapısını çizimde göremedim; hangi odadan giriliyor?")
    # D-125: önü açık giriş nişi gövdenin bir kenarına açılır; dış kapı nişin dibinde, bir iç odayla arasında
    for x in kan["odalar"]:
        if x["islev"] != "giris":
            continue
        n, ad = _norm(x["ad"]), x["ad"]
        kenarlar = _ham_kenarlar(x["rects"], kan["W"], kan["H"])
        if not kenarlar:
            sor.append(f"{_oda_adi(ad)} bölümünü önü açık giriş nişi okudum ama gövdenin kenarına değmiyor; önü açık mı?")
        elif len(kenarlar) > 1 and not o.giris_kenari:
            sor.append(f"{_oda_adi(ad)} bölümü iki cepheye açılıyor gibi okudum; giriş hangi cephede?")
        kapilari = [k for k in kan["kapilar"] if any(_norm(a) == n for a in k["arasinda"])]
        if any(any(_disari(a, bilinen) for a in k["arasinda"]) for k in kapilari):
            sor.append(f"{_oda_adi(ad)} bölümünün önünü açık okudum ama önünde dış kapı da var; giriş kapısı nerede?")
        elif not kapilari:
            sor.append(f"{_oda_adi(ad)} bölümünün önünü açık okudum ama içeri açılan kapısını göremedim; giriş kapısı nerede?")
        elif len(kapilari) > 1:
            sor.append(f"{_oda_adi(ad)} bölümünden {len(kapilari)} kapı okudum; giriş kapısı hangisi, öteki iç kapı mı?")
    if sor or sonuc["cizilemez"]:
        return sonuc
    if sonuc["yapi_turu"] == "celik":
        plan, sr, cz, nt = plan_celik(kan, o)
        sor.extend(sr); sonuc["cizilemez"].extend(cz); notlar.extend(nt)
        if not sr and not cz:
            from beyin import plan_denetim
            d = plan_denetim.denetle(plan, {}, kod="CIZIM")          # İE-14 denetçisi: oda kuralları, geometri, açıklıklar, çatı
            if d.get("gecerli"):
                sonuc["cevrim"] = {"plan": plan, "tanim": d["tanim"], "ozet": d.get("ozet")}
            else:
                sonuc["cizilemez"].extend(f"çelik plan kuralı: {x}" for x in (d.get("ihlaller") or [])[:3])
        return sonuc
    ie, sr, cz, nt = is_emri_prefabrik(kan, o, bk14=bk14, esik=e)
    sor.extend(sr); sonuc["cizilemez"].extend(cz); notlar.extend(nt)
    if not sr and not cz:
        # BK-173: Motor'un geri çevireceği kısa pano kalıyorsa öteki mahya yönü ve kesilmiş dış ölçü denenir (açıklıklar aranmadan önce bakılır)
        secim = _kisa_panosuz(kan, o, bk14, e) if _kisa_panolu({**ie, "acikliklar": []}, gecmez=True) else None
        if secim is None:
            motor_sorusu, yerlesim_notu = _motor_denemesi(ie)
            if not motor_sorusu and _kisa_panolu(ie, gecmez=True):
                secim = _kisa_panosuz(kan, o, bk14, e)
        if secim:
            motor_sorusu, (ie, nt2, yerlesim_notu) = None, secim
            notlar[len(notlar) - len(nt):] = nt2
        if motor_sorusu:
            sor.append(motor_sorusu)
        else:
            notlar.extend(yerlesim_notu)
            sonuc["cevrim"] = {"is_emri": ie}
    return sonuc


KONUM = "_konum_cm"                     # BK-72: açıklığın çizimdeki yeri (Motor çerçevesi); İş Emri'ne yazılmaz, `_motor_denemesi` alır
GIRIS = "_giris"                        # BK-167: açıklık evin girişi (dış kapı ya da geniş sürgülü giriş); değeri cephesi; İş Emri'ne yazılmaz
GIRIS_YERI_CM = MOD / 4                 # BK-167 (D-284): girişin ortası okunan yerinden bundan uzaksa daha yakın pano aranır, kalırsa bayiye yazılır
YERLESIM_DENEME = 3                     # BK-72: Motor'un açıklık hatasında en çok bu kadar açıklığın panosu aranır
BIRLIKTE_DENEME = 512                   # BK-73: yeri okunan açıklıkların birlikte denenen pano sırası (dayanak seçeneği başına)


def _gecicisiz(ie: dict) -> dict:
    """İş Emri'nin kopyası, geçici anahtarlar (`KONUM`, `GIRIS`) olmadan: Motor'a giden hâli."""
    import copy
    temiz = copy.deepcopy(ie)
    for a in temiz.get("acikliklar") or []:
        for k in (KONUM, GIRIS):
            a.pop(k, None)
    return temiz


def _aciklik_merkezleri(plan) -> list[tuple[dict, float, str]]:
    """Kurulmuş planda her açıklığın (tur, mahal/arasi, olcu) anahtarı, duvar boyunca orta noktası (Motor çerçevesi) ve duvar yönü."""
    out = []
    for pn in plan.panolar:
        for a in [pn.acilim] + list(pn.ek_acilimlar or []):
            if a is not None and a.tur in ("pencere", "dis_kapi"):
                out.append(({"tur": a.tur, "mahal": a.mahal, "arasi": tuple(a.arasi) if a.arasi else None, "olcu": str(a.olcu),
                             "normal": a.disari_normal if a.tur == "pencere" else None},
                            (pn.a0 + pn.a1) / 2 + (a.kayma or 0.0), pn.duvar.yon))
    return out


def _ayni_aciklik(ac: dict, anahtar: dict) -> bool:
    if ac["tur"] != anahtar["tur"] or str(ac["olcu"]) != anahtar["olcu"]:
        return False
    return ac.get("mahal") == anahtar["mahal"] if ac["tur"] == "pencere" else tuple(ac.get("arasi") or ()) == anahtar["arasi"]


def _cephesinde(ac: dict, anahtar: dict, yon: str) -> bool:
    """Kurulan açıklık İş Emri'nin yazdığı cephede mi? Bir odanın iki cephesinde eş pencere olabilir (63 m²: salonun sağ ve ön
    penceresi 120/180); yeri öteki cephedeki eşinden ölçülmez."""
    cephe = ac.get("duvar") or ac.get(GIRIS)
    if cephe is None:
        return True
    if anahtar.get("normal"):
        return anahtar["normal"] == {"sol": "-x", "sag": "+x", "on": "-y", "arka": "+y"}[cephe]
    return yon == ("x" if cephe in ("on", "arka") else "y")


def _dayanak_adaylari(ie: dict, acs: list[dict], akslar: dict[str, list[float]] | None = None) -> list[dict]:
    """BK-73: açıklıkların duvarındaki dış duvar parçası bir iç duvarın aksına dayanabilir mi (D-34 `dis_pano_dayanagi`)? Odanın o cepheye
    bakan her duvar parçası (Motor çerçevesi, arka-sol) için parçanın içine düşen her iç duvar aksı bir aday. Kod yalnız aday üretir;
    seçimi `_yerlesim_ara` okunan yerlerle yapar. `akslar` ({"x": [...], "y": [...]}; BK-167): iç duvar aksları yerine bu akslar."""
    mahaller = ie.get("mahaller") or []
    out = []
    for ad, cephe in dict.fromkeys((a.get("mahal") or next((m for m in a.get("arasi") or [] if m != "__DIS__"), None), a.get("duvar"))
                                   for a in acs):
        rects = [q for m in mahaller if m["ad"] == ad for q in m["konum_cm"]]
        if not rects or cephe not in ("on", "arka", "sol", "sag"):
            continue
        yatay = cephe in ("on", "arka")
        for q in rects:
            hat = {"on": q[3], "arka": q[1], "sol": q[0], "sag": q[2]}[cephe]
            lo, hi = (q[0], q[2]) if yatay else (q[1], q[3])
            # aynı odanın öteki dikdörtgeninin örttüğü kısım duvar değil (L oda: salonun önü mutfağın arkasında)
            parcalar = [(lo, hi)]
            for r in rects:
                if r is q:
                    continue
                karsi = {"on": r[1], "arka": r[3], "sol": r[2], "sag": r[0]}[cephe]
                if abs(karsi - hat) > 1e-6:
                    continue
                a0, a1 = (r[0], r[2]) if yatay else (r[1], r[3])
                parcalar = [p for x0, x1 in parcalar for p in ((x0, min(x1, a0)), (max(x0, a1), x1)) if p[1] - p[0] > 1e-6]
            eksen = akslar["x" if yatay else "y"] if akslar is not None else \
                sorted({v for m in mahaller for r in m["konum_cm"] for v in ((r[0], r[2]) if yatay else (r[1], r[3]))})
            for x0, x1 in parcalar:
                for a in eksen:
                    if x0 + 1e-6 < a < x1 - 1e-6:
                        out.append({"x" if yatay else "y": a, "aralik_cm": [x0, x1], "duvar_cm": hat})
    return out


def _bolunmus_dayanaklar(ie: dict, acs: list[dict]) -> list[list[dict]]:
    """BK-173: açıklıkların duvar parçası bir yarım aksta ikiye bölünür; iki parçanın panoları 125,5'in yarısı kadar kaymış akslara
    dayanır. Ekler tam ya da yarım aksta kalır (D-121), yeni kısa pano çıkmaz: bölme noktası parçanın iki ucundan en az bir pano uzaktadır."""
    dis = ie["yapi"]["dis_olcu_cm"]
    _, xs, _, ys, _ = _izgara(float(dis["x"]), float(dis["y"]), ie["yapi"]["kisa_kenar"])
    out, parcalar = [], {}
    for d in _dayanak_adaylari(ie, acs, {"x": xs[:-1], "y": ys[:-1]}):
        yon = "x" if "x" in d else "y"
        parcalar.setdefault((yon, tuple(d["aralik_cm"]), d["duvar_cm"]), []).append(d[yon])
    for (yon, (lo, hi), hat), akslar in parcalar.items():
        for c in akslar:
            if c - lo < MOD - 1e-6 or hi - c < MOD - 1e-6:
                continue
            for bas in (c, c + MOD / 2):                     # sol parçanın eki bölme noktasında ya da yarım pano ötesinde
                sol, sag = bas - MOD, bas + MOD / 2 if bas == c else c
                if lo - 1e-6 <= sol and sag <= hi + 1e-6:
                    out.append([{yon: round(sol, 2), "aralik_cm": [lo, c], "duvar_cm": hat}, {yon: round(sag, 2), "aralik_cm": [c, hi], "duvar_cm": hat}])
    return out


def _yerlesim_ara(ie: dict, hata: str, G) -> tuple[dict | None, list[str]]:
    """BK-72 (D-150): Motor açıklığı panoya yerleştiremezse (aynı panoya iki açıklık, geniş pencerenin yanında pano yok) kod, aynı duvardaki
    açıklıkların pano sırasını dener. Motor'un kurduğu yerleşimler aynı yerleri veriyorsa onu alır; farklıysa yalnız duvardaki her açıklığın
    çizimdeki yeri okunduysa okunan yerlere en yakın olanı seçer. Yer okunmadıysa ya da iki yerleşim eşit yakınsa seçmez (soru kalır, K21).
    Dönüş: (İş Emri | None, bayiye notlar)."""
    import ast
    import copy

    def hatadaki(h: str) -> dict | None:
        m = re.search(r"(\{.*\})", h)
        try:
            x = ast.literal_eval(m.group(1)) if m else None
        except (ValueError, SyntaxError):
            return None
        return x if isinstance(x, dict) else None
    hatali = hatadaki(hata)
    if hatali is None:
        return None, []
    acs = ie["acikliklar"]
    ayni = lambda a, b: a["tur"] == b["tur"] and str(a["olcu"]) == str(b["olcu"]) and a.get("mahal") == b.get("mahal") \
        and list(a.get("arasi") or []) == list(b.get("arasi") or [])
    j = next((i for i, a in enumerate(acs) if ayni(a, hatali)), None)
    if j is None or acs[j]["tur"] not in ("pencere", "dis_kapi"):
        return None, []
    oda = set([acs[j].get("mahal")] if acs[j]["tur"] == "pencere" else acs[j].get("arasi") or []) - {"__DIS__", None}
    komsu = [i for i, a in enumerate(acs) if a["tur"] in ("pencere", "dis_kapi") and a.get("duvar") == acs[j].get("duvar")
             and oda & (set([a.get("mahal")]) | set(a.get("arasi") or []))]
    sonuclar = []
    tam_yer = all(KONUM in acs[k] for k in komsu)

    def dene(x: dict, i: int, dayanak: int) -> str | None:
        temiz = _gecicisiz(x)
        try:
            plan = G.kur(temiz)
        except G.IsEmriHatasi as h:
            return str(h)
        merkez = _aciklik_merkezleri(plan)
        uzak, yerler, en_uzak = 0.0, [], 0.0
        for a in (x["acikliklar"][k] for k in komsu):
            yer = next((c for anahtar, c, yon in merkez if _ayni_aciklik(a, anahtar) and _cephesinde(a, anahtar, yon)), None)
            yerler.append(None if yer is None else round(yer, 1))
            if KONUM in a and yer is not None:
                uzak += abs(yer - float(a[KONUM]))
                en_uzak = max(en_uzak, abs(yer - float(a[KONUM])))
        sonuclar.append((round(uzak, 1), dayanak, tuple(yerler), i, temiz, en_uzak))
        return None

    for i in komsu[:YERLESIM_DENEME]:
        for p in range(8):
            x = copy.deepcopy(ie)
            x["acikliklar"][i]["pano"] = p
            h = dene(x, i, 0)
            if h is not None and "aralık dışı" in h:
                break
    if tam_yer and len(komsu) > 1:
        # 76 m² (Nimet Doğan): tek açıklığın panosu değişince Motor geniş pencereyi yan duvara atıyordu (180/150 mutfağın önüne). Yeri okunan
        # açıklıklar birlikte denenir; duvar bir iç duvarın aksına dayanınca (D-34 `dis_pano_dayanagi`, onaylı r05'teki gibi) okunan yere
        # daha yakın düşüyorsa o da denenir. Seçim yine okunan yerlere en yakın olandır.
        import itertools
        secenekler = [[]] + [[d] for d in _dayanak_adaylari(ie, [acs[k] for k in komsu])]
        def birlikte(ek: list[dict], n: int) -> None:
            sinir = [8] * len(komsu)            # duvarda olmayan pano sırası bir kez denenir (sonucu değiştirmez, süreyi kısaltır)
            for pp in itertools.islice(itertools.product(range(8), repeat=min(len(komsu), YERLESIM_DENEME)), BIRLIKTE_DENEME):
                if any(p >= u for p, u in zip(pp, sinir)):
                    continue
                x = copy.deepcopy(ie)
                if ek:
                    x["yapi"]["dizilim"]["dis_pano_dayanagi"] = list(x["yapi"]["dizilim"].get("dis_pano_dayanagi") or []) + ek
                for k, p in zip(komsu, pp):
                    x["acikliklar"][k]["pano"] = p
                h = dene(x, komsu[0], n)
                if h and "aralık dışı" in h and (b := hatadaki(h)):
                    for q, k in enumerate(komsu[:len(pp)]):
                        if ayni(acs[k], b) and pp[q] == b.get("pano"):
                            sinir[q] = pp[q]

        for n, ek in enumerate(secenekler):
            birlikte(ek, n)
        if not sonuclar or min(t[5] for t in sonuclar) > GIRIS_YERI_CM + 1e-6:
            # BK-173 (63 m² ev): hiçbir dizilimde bütün açıklıklar yerinde değil. Duvar iki açıklığın arasında yarım panoyla bölünür; her
            # parça kendi aksına dayanır (onaylı örnek PA-20, verandanın duvarı: pencere panosu, 62,75, kapı panosu).
            for n, ek in enumerate(_bolunmus_dayanaklar(ie, [acs[k] for k in komsu]), len(secenekler)):
                birlikte(ek, n)
    if not sonuclar:
        return None, []
    sonuclar.sort(key=lambda t: (t[0], t[1]))
    farkli = {t[2] for t in sonuclar}
    if len(farkli) > 1:
        # yeri okunmamış açıklık varken birden çok yerleşim: kod yer uydurmaz, soru kalır (K21)
        if not tam_yer:
            return None, []
        ikinci = next((t for t in sonuclar[1:] if t[2] != sonuclar[0][2]), None)
        if ikinci is not None and ikinci[0] - sonuclar[0][0] < 1.0:
            return None, []
    if tam_yer and sonuclar[0][5] > MOD:
        # okunan yerden bir panodan uzak düşen yerleşim seçilmez (76 m²: 180/150 okunan yerinden 464 cm uzağa düşüyordu); soru kalır (K21)
        return None, []
    sonuclar = [(t[0], t[2], t[3], t[4]) for t in sonuclar]
    _, _, i, sec = sonuclar[0]
    a = acs[i]
    ad = _oda_adi(a["mahal"]) + " penceresi" if a["tur"] == "pencere" else "giriş kapısı"
    notlar = [f"{ad} panoya sığmadığı için bir yan panoya alındı; yeri plandaki gibi"]
    eski = (ie["yapi"].get("dizilim") or {}).get("dis_pano_dayanagi") or []
    yeni = ((sec["yapi"].get("dizilim") or {}).get("dis_pano_dayanagi") or [])[len(eski):]
    if len(yeni) > 1:                           # BK-173: duvar yarım panoyla bölündü; iki dayanak bayiye tek cümledir
        notlar = [f"pencere ve kapı çizimdeki yerine gelsin diye {_oda_adi(a.get('mahal') or '')} {CEPHE_ADI.get(a.get('duvar'), '')}ki "
                  "duvarın arasına yarım pano koydum"]
        yeni = []
    for d in yeni:
        notlar.append(f"pencerenin çizimdeki yerine gelmesi için {_oda_adi(a.get('mahal') or '')} {CEPHE_ADI.get(a.get('duvar'), '')}ki "
                      f"duvarın panolarını iç duvarın aksına ({_tr(d.get('x', d.get('y')), 2)} cm) dayadım")
    return sec, notlar


def _yer_olc(acikliklar: list[dict], plan) -> tuple[list[float | None], float]:
    """Açıklıkların ortaları (İş Emri sırasıyla) ve en kısa dış pano. Aynı odada aynı duvarda eş iki pencere yerlerine göre eşlenir."""
    merkez = sorted(_aciklik_merkezleri(plan), key=lambda t: t[1])
    yer: list[float | None] = [None] * len(acikliklar)
    for i in sorted(range(len(yer)), key=lambda i: acikliklar[i].get(KONUM, 0.0)):
        a = acikliklar[i]
        j = next((j for j, (k, _, yon) in enumerate(merkez) if _ayni_aciklik(a, k) and _cephesinde(a, k, yon)), None)
        if j is not None:
            yer[i] = merkez.pop(j)[1]
    return yer, min(p.boy for d in plan.duvarlar if d.tur == "dis" for p in d.panolar)


def _oda_duvari(plan, ad: str, cephe: str, c: float) -> tuple[float, float] | None:
    """Kurulan planda odanın o cepheye bakan duvarının net aralığı (içten içe; `c`'yi içeren parça)."""
    m = plan.mahaller.get(ad)
    if m is None or m.poly is None or m.poly.is_empty:
        return None
    i = 0 if cephe in ("on", "arka") else 1                 # duvar boyunca koordinat
    nokta = list(m.poly.exterior.coords)
    kenar: dict[float, list[tuple[float, float]]] = {}
    for p, q in zip(nokta, nokta[1:]):
        if abs(p[1 - i] - q[1 - i]) < 1e-6:
            kenar.setdefault(round(p[1 - i], 2), []).append((min(p[i], q[i]), max(p[i], q[i])))
    for hat in sorted(kenar, reverse=cephe in ("arka", "sag")):
        lo = hi = None
        for a, b in sorted(kenar[hat]):
            if hi is None or a > hi + 1e-6:
                if lo is not None and lo - 1e-6 <= c <= hi + 1e-6:
                    return lo, hi
                lo, hi = a, b
            else:
                hi = max(hi, b)
        if lo is not None and lo - 1e-6 <= c <= hi + 1e-6:
            return lo, hi
    return None


def _yarim_aks_dayanaklari(ie: dict, oda: str, cephe: str) -> list[dict]:
    """Odanın o cephedeki dış duvarının panolarını tam ve yarım aksa dayayan farklı dizilimler."""
    dis = ie["yapi"]["dis_olcu_cm"]
    _, xs, _, ys, _ = _izgara(float(dis["x"]), float(dis["y"]), ie["yapi"]["kisa_kenar"])
    fazlar, out = set(), []
    for d in _dayanak_adaylari(ie, [{"mahal": oda, "duvar": cephe}], {"x": xs[:-1], "y": ys[:-1]}):   # son aks kesilmiş uçtur, dayanak olmaz
        faz = (tuple(d["aralik_cm"]), round(d.get("x", d.get("y")) % MOD, 2) % MOD)
        if faz not in fazlar:                               # dayanaktan 125,5'in katı uzaktaki aks aynı dizilimi verir
            fazlar.add(faz)
            out.append(d)
    return out


def _pencereleri_yerlestir(ie: dict, G) -> None:
    """BK-173 (63 m² ev): saçak duvarındaki pencere. Kural değişmez (D-15, D-121): pencere odanın ortasına en yakın tam ya da yarım aksta
    durur, aks kaymaz. Odanın ortası iki yarım aksın arasındaysa iki yer de ortaya eşit uzaktır (fark en çok `OLCUSUZ_ESIT_CM`); o zaman
    bayinin çizdiği yere yakın olan seçilir. Onaylı örnek PA-20: yatak odalarında 130,5, salonun arkasında 507. Makasa dik duvarda
    pencere tam ortada kalır (D-121). Öteki açıklıklar oynamaz, kısa pano çıkmaz. İş Emri yerinde güncellenir."""
    import copy
    makas = ie["cati"].get("makas_ekseni")
    sacak = ("sol", "sag") if makas == "x" else ("on", "arka")
    for i, a in enumerate(ie["acikliklar"]):
        if a["tur"] != "pencere" or GIRIS in a or KONUM not in a or a.get("duvar") not in sacak:
            continue
        okunan = float(a[KONUM])
        plan = G.kur(_gecicisiz(ie))
        bugun, kisa = _yer_olc(ie["acikliklar"], plan)
        if bugun[i] is None or abs(bugun[i] - okunan) <= GIRIS_YERI_CM - OLCUSUZ_ESIT_CM / 2:
            continue
        net = _oda_duvari(plan, a["mahal"], a["duvar"], bugun[i])
        if net is None:
            continue
        orta, kacik = (net[0] + net[1]) / 2, len(G.makas_aksi_denetimi(plan, makas))
        en_iyi = (abs(bugun[i] - okunan) - 1.0, None)
        var = ie["yapi"]["dizilim"].get("dis_pano_dayanagi") or []
        ekler = [None] + [e for e in _yarim_aks_dayanaklari(ie, a["mahal"], a["duvar"])
                          if not any(v.get("duvar_cm") == e["duvar_cm"] and ("x" in v) == ("x" in e) for v in var)]   # dayanağı olan duvar bölünmez
        for e, p in ((e, p) for e in ekler for p in range(8)):
            x = copy.deepcopy(ie)
            if e is not None:
                x["yapi"]["dizilim"]["dis_pano_dayanagi"] = [*var, e]
            x["acikliklar"][i]["pano"] = p
            try:
                plan = G.kur(_gecicisiz(x))
            except G.IsEmriHatasi:
                continue
            yer, k = _yer_olc(x["acikliklar"], plan)
            if yer[i] is None or abs(yer[i] - orta) > GIRIS_YERI_CM + OLCUSUZ_ESIT_CM / 2 or k < min(kisa, KISA_PANO_CM) - 1e-6 \
                    or len(G.makas_aksi_denetimi(plan, makas)) > kacik:
                continue
            if any(j != i and (y is None) != (b is None) or j != i and y is not None and abs(y - b) > 1.0
                   for j, (y, b) in enumerate(zip(yer, bugun))):
                continue
            if abs(yer[i] - okunan) < en_iyi[0] - 1e-6:
                en_iyi = (abs(yer[i] - okunan), x)
        if en_iyi[1] is not None:
            ie["yapi"], ie["acikliklar"] = en_iyi[1]["yapi"], en_iyi[1]["acikliklar"]


def _girisi_yerlestir(ie: dict, G) -> list[str]:
    """BK-167 (D-284): giriş çizimdeki yerine en yakın panoya oturur. 25 Aralık 2026 canlı planı: 4 × 5 m krokide 300/200 giriş
    duvarın ortasında (250), Motor ızgara panosunda bırakmıştı (193,25).
    Girişin ortası okunan yerinden `GIRIS_YERI_CM`'den uzaksa kod duvarın öteki panolarını dener, duvarın panolarını yarım aksa da dayar
    (`dis_pano_dayanagi`; onaylı örnek 46 m² ofis D-260 ve 54 m² ev TK-14). Ekler tam ya da yarım aksta kalır (D-121).
    Öteki açıklıklar yerinde kalır, giriş yeri okunan bir pencerenin öteki yanına geçmez, yeni kısa pano çıkmaz; seçim okunan yere en
    yakın olandır. İş Emri yerinde güncellenir.
    Dönüş: yine de uzakta kalan giriş için bayiye not."""
    import copy
    olc = lambda plan: _yer_olc(ie["acikliklar"], plan)     # noqa: E731
    notlar: list[str] = []
    for i, a in enumerate(ie["acikliklar"]):
        if not a.get(GIRIS) or KONUM not in a:
            continue
        okunan = float(a[KONUM])
        bugun, kisa = olc(G.kur(_gecicisiz(ie)))
        if bugun[i] is None or abs(bugun[i] - okunan) <= GIRIS_YERI_CM + 1e-6:
            continue
        dayanaklar: list[dict | None] = [None]
        if not ie["yapi"]["dizilim"].get("dis_pano_dayanagi"):
            dayanaklar += _yarim_aks_dayanaklari(ie, a.get("mahal") or a["arasi"][1], a[GIRIS])     # kapının iç odası (öteki yan dışarısı ya da veranda)
        komsu = [j for j, b in enumerate(ie["acikliklar"]) if j != i and KONUM in b and (b.get("duvar") or b.get(GIRIS)) == a[GIRIS]]
        ters = lambda yer: sum((yer[i] > yer[j]) != (okunan > ie["acikliklar"][j][KONUM]) for j in komsu if yer[j] is not None)   # noqa: E731
        en_iyi = (abs(bugun[i] - okunan) - 1.0, None)
        for d in dayanaklar:
            for p in (None, *range(8)):
                x = copy.deepcopy(ie)
                if d is not None:
                    x["yapi"]["dizilim"]["dis_pano_dayanagi"] = [d]
                if p is not None:
                    x["acikliklar"][i]["pano"] = p
                try:
                    yer, k = olc(G.kur(_gecicisiz(x)))
                except G.IsEmriHatasi as h:
                    if "aralık dışı" in str(h):
                        break
                    continue
                if yer[i] is None or k < min(kisa, KISA_PANO_CM) - 1e-6 or ters(yer) > ters(bugun):
                    continue
                if any(j != i and (y is None) != (b is None) or j != i and y is not None and abs(y - b) > 1.0
                       for j, (y, b) in enumerate(zip(yer, bugun))):
                    continue                                # başka bir pencere ya da kapı yerinden oynuyor
                if abs(yer[i] - okunan) < en_iyi[0] - 1e-6:
                    en_iyi = (abs(yer[i] - okunan), x, yer[i])
        yeri = bugun[i]
        if en_iyi[1] is not None:
            ie["yapi"], ie["acikliklar"], yeri = en_iyi[1]["yapi"], en_iyi[1]["acikliklar"], en_iyi[2]
        fark = yeri - okunan
        if abs(fark) > GIRIS_YERI_CM + 1e-6:
            yon = ("sağa" if fark > 0 else "sola") if a[GIRIS] in ("on", "arka") else ("arkaya" if fark > 0 else "öne")
            notlar.append(f"girişi çizimdeki yerinden {_tr(abs(fark), 0)} cm {yon} koydum; daha yakınında boş pano yok")
    return notlar


def _motor_denemesi(ie: dict) -> tuple[str | None, list[str]]:
    """BK-70: şablon bayiye "doğru mu?" diye gitmeden önce Pano Motor'unda kurulur (LLM yok, kayıt yok). Motor kuramazsa (61 m²: "Aynı
    panoya iki açıklık") bayi teyit ettikten sonra plan hata veriyordu; şimdi bayiye soru olur. BK-72: önce aynı duvarda yerleşim aranır
    (`_yerlesim_ara`); bulunursa İş Emri yerinde güncellenir. BK-167: plan kurulunca giriş okunan yerine en yakın panoya alınır
    (`_girisi_yerlestir`). Açıklığın okunan yeri İş Emri'nden her durumda silinir.
    Dönüş: (soru | None, bayiye notlar)."""
    import copy
    from motor import geometry as G
    notlar: list[str] = []
    try:
        for _ in range(YERLESIM_DENEME):
            temiz = _gecicisiz(ie)
            try:
                G.kur(copy.deepcopy(temiz))
                break
            except G.IsEmriHatasi as h:
                yeni, nt = _yerlesim_ara(ie, str(h), G)
                if yeni is None:
                    raise
                gecici = [{k: a[k] for k in (KONUM, GIRIS) if k in a} for a in ie["acikliklar"]]
                ie["acikliklar"] = [a | g for a, g in zip(yeni["acikliklar"], gecici)]
                ie["yapi"] = yeni["yapi"]                  # BK-73: dış pano dayanağı da seçilen yerleşimden
                notlar.extend(nt)
        else:
            G.kur(copy.deepcopy(temiz))
        notlar.extend(_girisi_yerlestir(ie, G))
        _pencereleri_yerlestir(ie, G)
    except G.IsEmriHatasi as hata:
        m = re.search(r"'mahal': '([^']+)'.*?'duvar': '([^']+)'", str(hata)) or re.search(r"'arasi': \['([^']+)', '([^']+)'\]", str(hata))
        if m and "mahal" in m.re.pattern:
            cephe = {"on": "arka", "arka": "on"}.get(m.group(2), m.group(2))     # Motor açıklığı arka-sol çerçevesinde yazar (ön ↔ arka)
            yer = f"{_oda_adi(m.group(1))} {CEPHE_ADI.get(cephe, cephe)}ki duvarında"
        elif m:
            yer = f"{_oda_adi(m.group(1))} ile {_oda_adi(m.group(2))} arasındaki duvarda"
        else:
            yer = "bir duvarda"
        return (f"Planı panolara yerleştirirken {yer} pencere ve kapıları sığdıramadım. Bu duvardaki pencerelerin ve kapının yerini "
                "(köşeden cm) yazar mısınız?"), []
    except Exception:                           # Motor'un başka hatası: plan adımında bugünkü gibi raporlanır
        return None, notlar
    finally:
        for a in ie.get("acikliklar") or []:
            for k in (KONUM, GIRIS):
                a.pop(k, None)
    return None, notlar


def _kisa_panolu(ie: dict, gecmez: bool = False) -> bool:
    """Kurulan planda 20 cm'den kısa pano var mı (D-150)? `gecmez`: duvarın kalınlığından (dış 10, iç 6 cm) kısa pano var mı? Onu Motor'un
    doğrulaması geri çevirir, bayiye plan gitmez."""
    import copy
    from motor import geometry as G
    try:
        return any(p.boy < ((G.T_DIS if d.tur == "dis" else G.T_IC) if gecmez else KISA_PANO_CM) - 1e-9
                   for d in G.kur(copy.deepcopy(ie)).duvarlar for p in d.panolar)
    except Exception:                           # kurulamayan plan plan adımında bugünkü gibi raporlanır
        return False


def _kisa_panosuz(kan: dict, o: CizimOkumasi, bk14: bool | None, esik: dict) -> tuple[dict, list[str], list[str]] | None:
    """BK-173 (63 m² ev, Lokman kartı 2 Ocak 2027 10:19:51 UTC): seçilen mahya yönünde Motor'un geri çevireceği kısa pano kalıyorsa öteki yön ve kısa ucu
    kesilmiş dış ölçü denenir (D-150'nin kuralı). Mahya çizimde yazılıysa yön değişmez. Dış ölçüden en az kesen, eşitse ilk yön kazanır;
    sorusu olan ya da kısa panosu kalan seçenek alınmaz. Dönüş: (İş Emri, çizim notları, yerleşim notları) ya da None (bugünkü sonuç kalır)."""
    W, H = float(kan["W"]), float(kan["H"])
    adaylar = []
    for sira, m in enumerate(("x", "y") if W <= H + 50 else ("y", "x")):
        adaylar.append((0.0, sira, m, W, H, []))
        if (y := izgaraya_oturt(W, H, m, tam=True)):
            adaylar.append(((W - y[0]) + (H - y[1]), sira, m, y[0], y[1], ["dış ölçüyü pano ızgarasına oturttum: " + "; ".join(y[2])]))
    for _, _, m, W2, H2, on in sorted(adaylar, key=lambda t: t[:2]):
        ie, sr, cz, nt = is_emri_prefabrik({**kan, "W": W2, "H": H2}, o, bk14, esik, makas=m, oturt=False)
        if ie is None or sr or cz:
            continue
        if _kisa_panolu({**ie, "acikliklar": []}):
            continue
        soru, yerlesim = _motor_denemesi(ie)
        if not soru and not _kisa_panolu(ie):
            return ie, on + nt, yerlesim
    return None


KENAR_YERI = {"ust": "üstte", "alt": "altta", "sol": "solda", "sag": "sağda"}


def _izgara_sapmasi(L: float) -> float:
    """Gövde ölçüsünün pano ızgarasına uzaklığı (cm): köşe 10 ya da 5 cm, arası yarım pano katı (62,75)."""
    return min(min((L - 2 * b) % (MOD / 2), MOD / 2 - (L - 2 * b) % (MOD / 2)) for b in (T_DIS, T_DIS / 2))


STANDART_SOZU = re.compile(r"\bstandar[td]", re.I)


def standart_zincir(okuma: dict, esik_cm: float = 2.0) -> tuple[dict, list[str]] | None:
    """BK-88 (Lokman, kart 29 Kasım 2026 09:35:20 UTC "Pano ızgarasına uyan"): ölçü zinciri sorusuna bayi "standarda göre al"
    derse zincirin toplamı ile yazılı ölçüden pano ızgarasına uyan alınır. Toplam uyuyorsa zincir yazılı ölçüye göre bırakılır
    (zincir okumadan düşer); zincir uyuyorsa yazılı ölçü zincirin toplamı olur. İkisi de uymuyor ya da ikisi de uyuyorsa None (soru kalır)."""
    o = CizimOkumasi.model_validate(okuma)
    W, H, _ = _govde_olcusu(o)
    yeni = json.loads(json.dumps(okuma))
    notlar, dus = [], []
    for i, z in enumerate(o.zincirler):
        top = sum(z.olculer_cm)
        hedef = z.toplam_cm or ((W if z.kenar in ("ust", "alt") else H) if z.kapsam == "govde" else None)
        if not hedef or abs(top - float(hedef)) <= ESIK["zincir_cm"] + 1e-9:
            continue
        a, b = _izgara_sapmasi(top), _izgara_sapmasi(float(hedef))
        if b <= esik_cm < a:
            dus.append(i)
            notlar.append(f"{_kenar_adi(z.kenar)} ölçüde pano ızgarasına uyan {_tr(float(hedef), 1)} cm'yi aldım "
                          f"(zincirin toplamı {_tr(top, 1)} cm).")
        elif a <= esik_cm < b:
            yz = yeni["zincirler"][i]
            if z.toplam_cm:
                yz["toplam_cm"] = top
            if z.kapsam == "govde":
                yeni["dis_olcu"]["yatay_cm" if z.kenar in ("ust", "alt") else "dusey_cm"] = top
            notlar.append(f"{_kenar_adi(z.kenar)} ölçüde pano ızgarasına uyan {_tr(top, 1)} cm'yi aldım (yazılı {_tr(float(hedef), 1)} cm).")
        else:
            return None
    if not notlar:
        return None
    yeni["zincirler"] = [z for i, z in enumerate(yeni["zincirler"]) if i not in dus]
    return yeni, notlar


def _kenar_adi(k: str) -> str:
    return {"ust": "Üstteki", "alt": "Alttaki", "sol": "Soldaki", "sag": "Sağdaki"}[k]


def _oda_adi(ad: str) -> str:
    return " ".join(w[:1] + w[1:].replace("I", "ı").replace("İ", "i").lower() for w in str(ad).split())


# ───────────────────────── prefabrik: okuma → İş Emri ─────────────────────────
def bk14_var() -> bool:
    """Pano Motor'u gövdeden taşan verandayı ve dört kollu (+) iç duvar birleşimini çizebiliyor mu (BK-14, PR #50; ikisi aynı PR'da)?
    Birleşmeden bunları taşıyan plan çizilmez (sapmalı plan yok; + birleşimde Motor doğrulamadan düşer)."""
    try:
        from motor import geometry as G
        return hasattr(G, "_dis_verandalar")
    except Exception:
        return False


def _mahya_notu(makas: str, oturan: bool = False) -> str:
    return ("mahya yönü görünmüyordu, " + ("girişten arkaya" if makas == "x" else "girişe paralel") + " aldım"
            + (" (gövde ölçüleri pano ızgarasına bu yönde oturuyor)" if oturan else ""))


def pano_akslari(uzunluk: float, bas: float) -> tuple[float, list[float]]:
    """Dış ölçü (cm) → (pano sayısı, yarım adım aksları). Son aks dış ölçüye kesilir (motor/geometry.olcu_ayarla): kısa kenar yönünde
    bas = 10 (köşe), öteki yönde 5 (`motor.geometry.ilk_aks`). Son pano 62,75'ten büyük ve 125,5'ten küçük ya da eşit."""
    son = uzunluk - bas
    n = math.ceil(2 * (son - bas) / MOD - 1e-9) / 2
    return n, [bas + MOD / 2 * k for k in range(int(round(2 * n)))] + [son]


def _izgara(W: float, H: float, makas: str) -> tuple[float, list[float], float, list[float], list[str]]:
    """Makas eksenine göre pano ızgarası: (nx, x aksları, ny, y aksları, kısa uç soruları). Köşe 10 cm kısa kenar (= makas) yönünde."""
    bx, by = (T_DIS, T_DIS / 2) if makas == "x" else (T_DIS / 2, T_DIS)
    nx, xs = pano_akslari(W, bx)
    ny, ys = pano_akslari(H, by)
    sor = []
    if nx < 2 or ny < 2:
        return nx, xs, ny, ys, sor
    # ızgaranın kesilmiş ucu: yarım adımlı ızgarada son tam aks ile dış ölçü arası panodur; çok kısaysa Motor çizemez (sessiz yuvarlama yok)
    for cephe, n, eks, uc in (("ön cephesi", nx, xs, bx), ("yan cephesi", ny, ys, by)):
        kalan = eks[-1] - eks[-2]
        if n % 1 and kalan < KISA_PANO_CM - 1e-9:
            alt, ust = math.floor(eks[-2] + uc), math.floor(eks[-2] + MOD / 2 + uc)
            sor.append(f"Gövdenin {cephe} {_m(eks[-1] + uc)} m; pano ızgarasında sonda {_tr(kalan, 1)} cm'lik pano kalıyor, bu ölçü "
                       f"prefabrikte olmuyor. En yakın ölçüler {_m(alt)} m ve {_m(ust)} m; hangisiyle çizeyim?")
    return nx, xs, ny, ys, sor


def izgaraya_oturt(W: float, H: float, makas: str, tam: bool = False) -> tuple[float, float, list[str]] | None:
    """BK-72 (D-150; Lokman, kart 23 Kasım 2026 12:40:09 UTC "Dördü de, sırayla"): ızgaranın sonunda 20 cm'den kısa pano kalan dış ölçü
    sorulmaz; kısa uç kesilir, gövde en yakın oturan ölçüyle çizilir, bayiye notla yazılır. Onaylı planlar böyle: TK-04 kroki 9,00 → 8,885,
    TK-09 6,50 → 6,475. Kısa uç 20 cm'den kısa, bir sonraki ölçü 42,75 cm'den uzak olduğu için en yakını her zaman kesilmiş ölçüdür.
    `tam` (BK-173): son pano tam panonun parçasıysa da kesilir (63 m² ev: 836 → 835,75; yarım aksta başlayan duvarda 0,25 cm kalıyordu).
    Dönüş: (W, H, notlar) ya da kısa uç yoksa None."""
    bx, by = (T_DIS, T_DIS / 2) if makas == "x" else (T_DIS / 2, T_DIS)
    nx, xs = pano_akslari(W, bx)
    ny, ys = pano_akslari(H, by)
    if nx < 2 or ny < 2:
        return None
    yeni, notlar = [W, H], []
    for i, (cephe, n, eks, uc) in enumerate((("ön cephesi", nx, xs, bx), ("yan cephesi", ny, ys, by))):
        kalan = eks[-1] - eks[-2]
        if (n % 1 or tam) and kalan < KISA_PANO_CM - 1e-9:
            yeni[i] = round(eks[-2] + uc, 2)
            notlar.append(f"gövdenin {cephe} {_m(eks[-1] + uc)} m yerine {_tr(yeni[i] / 100, 3)} m (pano ızgarasında sonda "
                          f"{_tr(kalan, 1)} cm'lik pano kalıyordu, prefabrikte olmuyor)")
    return (yeni[0], yeni[1], notlar) if notlar else None


# BK-53 (D-121 V5; Lokman, kart 17 Kasım 2026 04:52:24 UTC "Evet, ayrı işte açılsın"): bayinin çiziminden okunan ev yeni çizilen evdir;
# Beyin İş Emri'ne `dizilim.dik_duvar_pencere: tam_orta` yazar, Motor makasa dik dış duvarda pencereyi odanın duvar parçasının tam ortasına
# alır (`motor/geometry._dik_duvar_pencere`). Havuz, katalog ve onaylı şablonlar (`karar._is_emri_uret`'in öteki kaynakları) anahtarsız
# kalır (kart 16 Kasım 21:38:12 "Yalnız yeni çizilen evlere"; D-103).
DIK_DUVAR_PENCERE = "tam_orta"

# BK-163 (D-273; Lokman, kart 23 Aralık 2026 06:09:40 UTC "Evet, yeni evler için yazın"): yeni çizilen evde makas pano ekine oturur, yükleme
# listesi dübelli & kulaklı ve dübelli H'yi iki satır yazar (`motor/makas_yeri`). Kat planı ve görünüşler değişmez. Havuz, katalog ve onaylı
# şablonlar anahtarsız kalır (aynı kart: "63 m² ev aynı kalır"; D-103).
MAKAS_YERI = "pano_eki"


def is_emri_prefabrik(kan: dict, o: CizimOkumasi, bk14: bool | None = None, esik: dict | None = None, makas: str | None = None,
                      oturt: bool = True) -> tuple[dict | None, list[str], list[str], list[str]]:
    """Kanonik okuma → Pano Motor'u İş Emri şablonu (numarasız; `karar._is_emri_uret` numara ve künyeyi yazar). Teklif çalışmasının
    kuralları (TK-01 r04): dış ölçüye kesilmiş ızgara, oda sınırları yarım pano akslarına (en çok `tol` cm kayma; bayiye yazılır),
    dizilim arka-sol, ızgaraya hizalı, oda ortası pencere, makasa dik duvarda pencere tam ortada (D-121, BK-53), kapı mantığı; dış kapı 90, iç kapı 82; çatı kural kitabından (eğim %33, saçak 30,
    topuk 10). `makas`: mahya görünmeyen çizimde denenen makas ekseni (iç kullanım). Dönüş: (şablon | None, sorular, çizilemezler, notlar)."""
    W, H = float(kan["W"]), float(kan["H"])
    if makas is None and not o.cati.mahya:
        # mahya görünmüyor: makas ızgarayı da belirler (kısa kenar, İE-17). Önce PR-1'in kuralı (W ≤ H + 50 → x), sonra öteki yön; plan
        # hangisinde çiziliyorsa o (öteki yönse not bayiye gider). İkisinde de çizilmiyorsa ızgarası oturan yönün soruları ya da nedenleri
        # (önce ilk yön; ızgarası oturan ölçü "olmuyor" diye sorulmaz), hiçbiri oturmuyorsa ilk yönünkiler; mahya varsayımı notta (K21)
        ilk = "x" if W <= H + 50 else "y"
        sonuclar = {}
        # BK-72: önce ölçüsü olduğu gibi oturan yön; ikisi de oturmuyorsa kısa ucu kesilmiş ölçüyle (aynı sırayla)
        def kesilen(m: str) -> float:          # BK-72: kısa ucu kesilecekse en az kesilen yön önce (9,00: x'te 1,5 cm, y'de 11,5 cm)
            y = izgaraya_oturt(W, H, m)
            return (W - y[0]) + (H - y[1]) if y else 0.0
        for kes in ((False, True) if oturt else (False,)):
            yonler = (ilk, "y" if ilk == "x" else "x")
            for m in (sorted(yonler, key=kesilen) if kes else yonler):
                sonuclar[m] = is_emri_prefabrik(kan, o, bk14, esik, makas=m, oturt=kes)
                if sonuclar[m][0] is not None:
                    return sonuclar[m]
        sec = next((m for m in sonuclar if (g := _izgara(W, H, m))[0] >= 2 and g[2] >= 2 and not g[4]), ilk)
        sonuc = sonuclar[sec]
        if not any(n.startswith("mahya yönü") for n in sonuc[3]):
            sonuc[3].append(_mahya_notu(sec, oturan=sec != ilk))
        return sonuc
    e = {**ESIK, **(esik or {})}
    tol = e["pano_cm"]
    sor, cz, nt = [], [], []
    # İE-17 köşe kuralı: makasın oturduğu iki duvar köşeden geçer; kısa kenar makasın geçtiği yöndür (`yapi.kisa_kenar`), köşe 10 cm o yönde
    if o.cati.mahya:
        makas = "x" if o.cati.mahya == "giristen_arkaya" else "y"
        if kan.get("yan_giris"):                # D-149: mahya giriş kapısının duvarına göre okundu; plan döndürülmediği için eksen döner
            makas = "y" if makas == "x" else "x"
    if oturt and (abs(W * 4 - round(W * 4)) > 1e-6 or abs(H * 4 - round(H * 4)) > 1e-6):
        # BK-72: pano ölçüleri 0,25 cm adımlıdır; dış ölçünün 0,25'ten küçük artığı (76 m²: 800,05 → 800; onaylı plan 800) atılır, bayiye not
        W2, H2 = round(W * 4) / 4, round(H * 4) / 4
        ie, sr, cz2, nt2 = is_emri_prefabrik({**kan, "W": W2, "H": H2}, o, bk14, esik, makas=makas, oturt=True)
        return ie, sr, cz2, [f"dış ölçüyü {_tr(W, 2)} × {_tr(H, 2)} cm yerine {_tr(W2, 2)} × {_tr(H2, 2)} cm aldım (pano ölçüleri 0,25 cm adımlı)"] + nt2
    if oturt and (yeni := izgaraya_oturt(W, H, makas)):
        W2, H2, oturan = yeni
        ie, sr, cz2, nt2 = is_emri_prefabrik({**kan, "W": W2, "H": H2}, o, bk14, esik, makas=makas, oturt=False)
        return ie, sr, cz2, ["dış ölçüyü pano ızgarasına oturttum: " + "; ".join(oturan)] + nt2
    nx, xs, ny, ys, sor = _izgara(W, H, makas)
    if nx < 2 or ny < 2:
        return None, [], [f"gövde {_m(W)} × {_m(H)} m pano ızgarası için çok küçük"], []
    if sor:
        return None, sor, cz, nt
    kaymalar = []
    olcusuz: list[tuple[float, str]] = []
    yazili: dict[tuple[bool, float], tuple[float, str]] = {}     # BK-74: sınır başına bir not
    sorulan: set[tuple[bool, float]] = set()
    olculu = (kan.get("olculu") or {}).get("x") or [], (kan.get("olculu") or {}).get("y") or []

    def yasla(v: float, eksen: list[float], uz: float, ad: str) -> float | None:
        """Okunan sınır → yarım pano aksı. Dış duvarın içindeki değer (0–10 cm, uz−10–uz) duvarın kendisidir, kayma sayılmaz."""
        if v <= T_DIS + tol:
            kaymalar.append(max(0.0, v - T_DIS))
            return eksen[0]
        if v >= uz - T_DIS - tol:
            kaymalar.append(max(0.0, uz - T_DIS - v))
            return eksen[-1]
        a = min(eksen[1:-1], key=lambda t: abs(t - v)) if len(eksen) > 2 else None
        if a is not None and abs(a - v) > tol + 1e-9 and not _olculu(v, olculu[0 if eksen is xs else 1]):
            # BK-70: çizimde ölçüsü yazmayan sınır (LLM oranla aldı) en yakın pano aksına oturur, bayiye notla yazılır; iki aks eşit
            # yakınsa sorulur (TK-01: banyo derinliği 245 okundu, onaylı plan 256)
            iki = sorted(eksen[1:-1], key=lambda t: abs(t - v))[:2]
            if len(iki) == 2 and abs(abs(iki[0] - v) - abs(iki[1] - v)) < OLCUSUZ_ESIT_CM:
                sor.append(f"{_oda_adi(ad)} sınırının ölçüsü çizimde yazmıyor; {_tr(iki[0], 2)} cm mi, {_tr(iki[1], 2)} cm mi olsun?")
                return None
            olcusuz.append((abs(a - v), f"{_oda_adi(ad)} {_tr(v, 1)} → {_tr(a, 2)} cm"))
            if eksen[-1] - a < KISA_PANO_CM - 1e-9:
                sor.append(f"{_oda_adi(ad)} sınırı ({_tr(v, 1)} cm) dış duvara {_tr(eksen[-1] - a, 1)} cm kalıyor; pano ızgarasında bu kadar "
                           "kısa pano olmuyor. Sınır nerede olsun?")
                return None
            return a
        if a is not None and abs(a - v) > tol + 1e-9 and abs(a - v) <= e["yazili_pano_cm"] + 1e-9:
            # BK-74: yazılı sınır; ikinci aks belirgin uzaksa en yakın aksa oturur, bayiye notla yazılır
            iki = sorted(eksen[1:-1], key=lambda t: abs(t - v))[:2]
            if (len(iki) < 2 or abs(abs(iki[1] - v) - abs(iki[0] - v)) >= OLCUSUZ_ESIT_CM) and eksen[-1] - a >= KISA_PANO_CM - 1e-9:
                yazili.setdefault((eksen is xs, round(v, 1)), (abs(a - v), f"{_oda_adi(ad)} {_tr(v, 1)} → {_tr(a, 2)} cm"))
                return a
        if a is None or abs(a - v) > tol + 1e-9:
            if (eksen is xs, round(v, 1)) in sorulan:     # BK-74: aynı sınır için tek soru (TK-04: hol, salon, giriş üç kez)
                return None
            sorulan.add((eksen is xs, round(v, 1)))
            sor.append(f"{_oda_adi(ad)} sınırı ({_tr(v, 1)} cm) pano ızgarasına oturmuyor; en yakın pano aksı {_tr(a, 2)} cm. "
                       "Öyle çizebilir miyim?")
            return None
        if eksen[-1] - a < KISA_PANO_CM - 1e-9:
            sor.append(f"{_oda_adi(ad)} sınırı ({_tr(v, 1)} cm) dış duvara {_tr(eksen[-1] - a, 1)} cm kalıyor; pano ızgarasında bu kadar "
                       "kısa pano olmuyor. Sınır nerede olsun?")
            return None
        kaymalar.append(abs(a - v))
        return a
    mahaller = []
    for x in kan["odalar"]:
        rects = []
        for r in x["rects"]:
            q = [yasla(r[0], xs, W, x["ad"]), yasla(r[1], ys, H, x["ad"]), yasla(r[2], xs, W, x["ad"]), yasla(r[3], ys, H, x["ad"])]
            if None in q:
                continue
            if q[2] - q[0] < 1 or q[3] - q[1] < 1:
                sor.append(f"{_oda_adi(x['ad'])} pano ızgarasına oturtunca kayboluyor (yarım panodan dar); ölçüsünü yazar mısınız?")
                continue
            rects.append(q)
        mahaller.append({"ad": tr_buyuk(x["ad"]), "tur": TUR[x["islev"]], "konum_cm": rects})
    if sor:
        return None, sor, cz, nt
    # oturtmadan sonra oda alanı: okunan (dış duvarda dış yüzden) ile oturtulan (aynı çerçevede) kıyaslanır
    degisen = []
    for x, m in zip(kan["odalar"], mahaller):
        dis = [[0.0 if q[0] == xs[0] else q[0], 0.0 if q[1] == ys[0] else q[1], W if q[2] == xs[-1] else q[2], H if q[3] == ys[-1] else q[3]]
               for q in m["konum_cm"]]
        once, sonra = _alan(x["rects"]), _alan(dis)
        if x["islev"] in ISLAK_ISLEV and once - sonra > max(e["alan_m2"], e["oturtma_alan_oran"] * once) and not kan.get("_islak_buyudu"):
            # İkinci döngü (Lokman, kart 28 Kasım 2026 05:50:20 UTC "Bir sonraki aksa büyüsün (B)": "WC ve banyo yazılı ölçüden küçük
            # çıkacaksa bir sonraki pano aksına oturur; bayiye notla yazılır, soru gitmez"): ıslak hacmin içe kayan sınırı dışa doğru bir
            # sonraki aksa taşınır; aynı sınırı paylaşan bölümler de o aksa oturur. 4×5 kroki: WC derinliği 1 m → 0,63 değil 1,26 m.
            aday: list[tuple[float, tuple[int, float], float]] = []    # (içe kayma, (eksen, okunan), dıştaki aks)
            for r, q in zip(x["rects"], m["konum_cm"]):
                for i in range(4):
                    eksen = xs if i % 2 == 0 else ys
                    if q[i] in (eksen[0], eksen[-1]):
                        continue
                    if i < 2 and q[i] > r[i] + 1e-6:
                        yeni = max((t for t in eksen if t <= r[i] + 1e-6), default=None)
                    elif i >= 2 and q[i] < r[i] - 1e-6:
                        yeni = min((t for t in eksen if t >= r[i] - 1e-6), default=None)
                    else:
                        continue
                    if yeni is not None and yeni not in (eksen[0], eksen[-1]):
                        aday.append((abs(q[i] - r[i]), (i % 2, round(r[i], 2)), yeni))
            aday.sort(key=lambda t: -t[0])                       # en çok içe kayan sınırdan başlayarak, küçülme bitene kadar
            for k in range(1, len(aday) + 1):
                degis = {a[1]: a[2] for a in aday[:k]}
                odalar2 = [{**y, "rects": [[degis.get((i % 2, round(c, 2)), c) for i, c in enumerate(r)] for r in y["rects"]]}
                           for y in kan["odalar"]]
                ie2, sr2, cz2, nt2 = is_emri_prefabrik({**kan, "odalar": odalar2, "_islak_buyudu": True}, o, bk14, esik, makas=makas,
                                                       oturt=False)
                if ie2 is None:
                    continue
                yeni_alan = _alan([[0.0 if q[0] == xs[0] else q[0], 0.0 if q[1] == ys[0] else q[1], W if q[2] == xs[-1] else q[2],
                                    H if q[3] == ys[-1] else q[3]] for y in ie2["mahaller"] if y["ad"] == m["ad"] for q in y["konum_cm"]])
                if once - yeni_alan > max(e["alan_m2"], e["oturtma_alan_oran"] * once):
                    continue
                not_ = (f"{_oda_adi(x['ad'])} pano ızgarasında küçülmesin diye bir sonraki pano aksına oturdu: "
                        f"{_tr(once, 1)} m² yerine {_tr(yeni_alan, 1)} m²")
                ie2["varsayimlar"].append(_bas_buyuk(not_) + ".")
                return ie2, sr2, cz2, [not_] + nt2
        if abs(sonra - once) > max(e["alan_m2"], e["oturtma_alan_oran"] * once):
            sor.append(f"{_oda_adi(x['ad'])} pano ızgarasına oturtunca {_tr(once, 1)} m² yerine {_tr(sonra, 1)} m² oluyor; öyle çizebilir miyim?")
        elif abs(sonra - once) >= 0.2:
            degisen.append((abs(sonra - once), f"{_oda_adi(x['ad'])} {_tr(once, 1)} → {_tr(sonra, 1)} m²"))
    if sor:
        return None, sor, cz, nt
    if yazili:
        nt.append("çizimde yazılı oda ölçülerini en yakın pano aksına oturttum (" + ", ".join(t for _, t in sorted(yazili.values(), reverse=True)[:3])
                  + ")")
    if olcusuz:
        nt.append("ölçüsü çizimde yazmayan sınırları en yakın pano aksına oturttum (" + ", ".join(t for _, t in sorted(olcusuz, reverse=True)[:3])
                  + ")")
    kayma = max(kaymalar or [0.0])
    if kayma > 0.5 or degisen:
        nt.append("oda sınırlarını pano ızgarasına oturttum (en çok " + _tr(kayma, 1) + " cm kayma"
                  + (f"; en çok değişen {max(degisen)[1]}" if degisen else "") + ")")
    # ızgaranın her yarım hücresi tek odaya (Motor da denetler; burada bayiye anlaşılır soru)
    sahip: dict[tuple[int, int], str] = {}
    for m in mahaller:
        for q in m["konum_cm"]:
            for u in range(xs.index(q[0]), xs.index(q[2])):
                for w in range(ys.index(q[1]), ys.index(q[3])):
                    if (u, w) in sahip and sahip[(u, w)] != m["ad"]:
                        sor.append(f"Pano ızgarasına oturtunca {_oda_adi(sahip[(u, w)])} ile {_oda_adi(m['ad'])} çakışıyor; aradaki duvar nerede?")
                        return None, list(dict.fromkeys(sor)), cz, nt
                    sahip[(u, w)] = m["ad"]
    if len(sahip) != (len(xs) - 1) * (len(ys) - 1):
        sor.append("Pano ızgarasına oturtunca gövdede hiçbir odaya ait olmayan bir bölüm kalıyor; orası neresi?")
        return None, sor, cz, nt
    arti = []                                   # dört kollu (+) iç duvar birleşimi: aks noktasının dört yanında da duvar var
    for u in range(1, len(xs) - 1):
        for w in range(1, len(ys) - 1):
            a, b, c, d = sahip[(u - 1, w - 1)], sahip[(u, w - 1)], sahip[(u - 1, w)], sahip[(u, w)]
            if a != b and c != d and a != c and b != d:
                arti.append(sorted({a, b, c, d}))
    ad_haritasi = {_norm(x["ad"]): tr_buyuk(x["ad"]) for x in kan["odalar"]}
    kenar_degeri = {"sol": ("x", xs[0]), "sag": ("x", xs[-1]), "arka": ("y", ys[0]), "on": ("y", ys[-1])}

    acik_mahal = {m["ad"] for m in mahaller if m["tur"] == "veranda"}

    def disa_bakar(ad: str, cephe: str) -> bool:
        """Oda o cephede dış duvara ya da (BK-70) gövdedeki açık mahale (veranda, giriş nişi) değiyor mu? Motor açık mahale bakan duvarı da
        dış duvar sayar (TK-06 r02: verandaya bakan mutfak penceresi)."""
        yon, deger = kenar_degeri[cephe]
        for m in mahaller:
            if m["ad"] == ad:
                if any((q[0] if cephe == "sol" else q[2] if cephe == "sag" else q[1] if cephe == "arka" else q[3]) == deger for q in m["konum_cm"]):
                    return True
                du, dw = {"sol": (-1, 0), "sag": (1, 0), "arka": (0, -1), "on": (0, 1)}[cephe]
                return any(sahip.get((u + du, w + dw)) in acik_mahal for (u, w), sa in sahip.items() if sa == ad)
        return False
    def yeri(x: dict, giris: bool = False) -> dict:
        """Açıklığın okunan yeri Motor'un son çerçevesinde (ön/arka: x soldan; sol/sağ: y önden); `giris`: evin girişi (BK-167)."""
        if "konum" not in x:
            return {}
        return {KONUM: x["konum"] if x["cephe"] in ("on", "arka") else round(H - x["konum"], 2)} | ({GIRIS: x["cephe"]} if giris else {})
    acik = []
    varsayilan = []
    for p in kan["pencereler"]:
        ad = ad_haritasi.get(_norm(p["oda"]))
        if not disa_bakar(ad, p["cephe"]):
            sor.append(f"{_oda_adi(ad)} penceresini {CEPHE_ADI[p['cephe']]} okudum ama oda o cepheye değmiyor; pencere hangi duvarda?")
            continue
        olcu = (p.get("olcu") or "").lower().replace(" ", "").replace("*", "x").replace("×", "x") or None
        if olcu is None:
            olcu = PENCERE_VARSAYILAN.get(_islev(kan, ad), "120x120")
            varsayilan.append((olcu, _oda_adi(ad)))
        elif not pencere_gecerli(olcu):
            sor.append(f"{_oda_adi(ad)} penceresinin ölçüsünü ({p.get('olcu')}) okuyamadım; eni ve boyu kaç cm?")
            continue
        for _ in range(int(p.get("adet") or 1)):
            acik.append({"tur": "pencere", "olcu": olcu, "mahal": ad, "duvar": p["cephe"]}
                        | yeri(p))
    kubbeler = []
    for k in kan.get("kubbeler") or []:
        ad = ad_haritasi.get(_norm(k["oda"]))
        bas, soru = _kubbe_yeri(k, ad, mahaller, kenar_degeri, W, H)
        if soru:
            sor.append(soru)
        else:
            kubbeler.append({"cephe": k["cephe"], "mahal": ad, "bas_cm": bas})
    if varsayilan:                              # ölçüye göre gruplu: "120x120 (Salon 2, Mutfak), 60x40 (Banyo)"
        gruplar: dict[str, list[str]] = {}
        for olcu, ad in varsayilan:
            gruplar.setdefault(olcu, []).append(ad)
        nt.append("ölçüsü yazmayan pencereler: " + ", ".join(
            f"{olcu} (" + ", ".join(ad + (f" {n}" if (n := adlar.count(ad)) > 1 else "") for ad in dict.fromkeys(adlar)) + ")"
            for olcu, adlar in gruplar.items()))
    kapilar = sorted(kan["kapilar"], key=lambda k: not k["dis"])
    for k in kapilar:
        if k["dis"] and k.get("nis"):           # D-125: kapı içeride, önü açık nişle iç oda arasında (TK-01 r06: GİRİŞ–HOL)
            nis = ad_haritasi[_norm(k["nis"])]
            ic = next((ad_haritasi[_norm(a)] for a in k["arasinda"] if _norm(a) in ad_haritasi and _norm(a) != _norm(k["nis"])), None)
            if ic is None:
                sor.append("Giriş kapısının hangi odaya açıldığını bulamadım.")
                continue
            if not _komsu(mahaller, nis, ic):
                sor.append(f"Giriş kapısını {_oda_adi(nis)} ile {_oda_adi(ic)} arasında okudum ama ikisi yan yana değil; kapı nerede?")
                continue
            acik.append({"tur": "dis_kapi", "olcu": KAPI_CM["dis"], "arasi": [nis, ic]}
                        | ({"duvar": k["cephe"]} if k["cephe"] and _islev(kan, nis) == "veranda" else {})
                        | yeri(k, True))                # BK-70: gömme verandanın kapı duvarı
        elif k["dis"]:
            ic = next((ad_haritasi[_norm(a)] for a in k["arasinda"] if _norm(a) in ad_haritasi), None)
            if ic is None:
                sor.append("Giriş kapısının hangi odaya açıldığını bulamadım.")
                continue
            cephe = k["cephe"] or next((c for c in ("on", "sol", "sag", "arka") if disa_bakar(ic, c)), None)
            if cephe is None or not disa_bakar(ic, cephe):
                sor.append(f"Giriş kapısını {_oda_adi(ic)} için okudum ama oda dış duvara değmiyor; giriş hangi odadan?")
                continue
            if (k.get("genislik") or 0) >= GENIS_GIRIS_CM:     # ikinci döngü: geniş giriş doğraması tek sürgülü cam kapı
                en = _yuvarla(float(k["genislik"]))
                acik.append({"tur": "pencere", "olcu": f"{en:g}x{SURGULU_BOY_CM}", "mahal": ic, "duvar": cephe, "acilis": "surgulu",
                             "bolmeler": [{"tur": "sabit", "en_cm": en / 2}, {"tur": "surgulu", "en_cm": en / 2, "yon": "sol"}]}
                            | yeri(k, True))
                continue
            acik.append({"tur": "dis_kapi", "olcu": KAPI_CM["dis"], "arasi": ["__DIS__", ic], "duvar": cephe}
                        | yeri(k, True))
        else:
            a, b = (ad_haritasi[_norm(x)] for x in k["arasinda"])
            if not _komsu(mahaller, a, b):
                sor.append(f"{_oda_adi(a)} ile {_oda_adi(b)} arasında kapı okudum ama iki oda yan yana değil; kapı nerede?")
                continue
            acik.append({"tur": "ic_kapi", "olcu": KAPI_CM["ic"], "arasi": _kapi_yonu(kan, mahaller, a, b)})
    if sor:
        return None, list(dict.fromkeys(sor)), cz, nt
    acik_sinirlar = _kapisiz_gecisler(mahaller, acik, kan)
    if acik_sinirlar:
        nt.append("kapısı çizilmeyen bölümü yanındaki bölüme açık (duvarsız) çizdim: "
                  + ", ".join(f"{_oda_adi(a)} ile {_oda_adi(b)}" for a, b in acik_sinirlar))
    # duvar yüksekliği ve çatı
    hy = o.duvar_yuksekligi_cm
    if hy is None:
        hy = 250
        nt.append("duvar yüksekliği yazmıyordu, 2,50 m aldım")
    elif not any(abs(hy - h) < 0.5 for h in PANO_YUKSEKLIKLERI):
        sor.append(f"Duvar yüksekliğini {_m(hy)} m okudum; prefabrikte 2,50 / 2,80 / 3,00 m var, hangisi olsun?")
        return None, sor, cz, nt
    if kubbeler:
        if abs(hy - 250) > 0.5:
            cz.append(f"{_m(hy)} m duvarda kubbe (kubbe yalnız 2,50 m duvarda yapılıyor)")
        nt.append(f"kubbeyi standart ölçüyle çizdim: eni {_m(KUBBE['taban_cm'])} m, dışarı {_m(KUBBE['cikma_cm'])} m")
    tip = o.cati.tip or "besik"
    if o.cati.tip is None:
        nt.append("çatı tipi görünmüyordu, beşik aldım")
    if tip != "besik":
        cz.append({"kirma": "kırma çatı", "tek_egimli": "tek eğimli çatı", "teras": "teras çatı"}[tip] + " (prefabrikte bugün beşik çiziyorum)")
    kural = _cati_kurali()
    if not o.cati.mahya:                        # makas ızgaradan önce seçildi (kısa kenar); not burada, öteki çatı notlarıyla
        nt.append(_mahya_notu(makas, oturan=makas != ("x" if W <= H + 50 else "y")))
    egim, sacak = kural["egim_yuzde"], kural["sacak_cm"]
    if o.cati.egim_yuzde is not None and abs(o.cati.egim_yuzde - egim) > 0.5:
        egim = _yuvarla(float(o.cati.egim_yuzde))
        nt.append(f"çatı eğimi çizimdeki gibi %{_tr(egim, 1)} (standardımız %{_tr(kural['egim_yuzde'], 1)})")
    if o.cati.sacak_cm is not None and abs(o.cati.sacak_cm - sacak) > 0.5:
        sacak = _yuvarla(float(o.cati.sacak_cm))
        nt.append(f"saçak çizimdeki gibi {_tr(sacak, 1)} cm (standardımız {_tr(kural['sacak_cm'], 1)} cm)")
    farkli = sorted({f"{_tr(k.genislik_cm, 1)} cm" for k in o.kapilar
                     if k.genislik_cm and abs(k.genislik_cm - KAPI_CM["dis" if _dis_mi(k, o) else "ic"]) > 2
                     and not (_dis_mi(k, o) and k.genislik_cm >= GENIS_GIRIS_CM)})
    if farkli:
        nt.append(f"kapılar prefabrik standardında: giriş {KAPI_CM['dis']}, iç {KAPI_CM['ic']} cm (çizimde {', '.join(farkli)} yazıyordu)")
    verandalar = []
    for i, v in enumerate(kan["verandalar"]):
        ad = f"{VERANDA_ADI[v['cephe']]} VERANDA"
        verandalar.append({"ad": ad, "cephe": v["cephe"], "bas_cm": _yuvarla(v["bas"]), "bit_cm": _yuvarla(v["bit"]),
                           "derinlik_cm": _yuvarla(v["derinlik"]), "cati": {"tip": "besik", "egim_yuzde": egim}})
    if len({v["ad"] for v in verandalar}) != len(verandalar):
        for i, v in enumerate(verandalar, 1):
            v["ad"] = f"{v['ad']} {i}"
    if (verandalar or arti) and bk14 is None:
        bk14 = bk14_var()
    if verandalar and not bk14:
        cz.append("gövdenin dışına taşan veranda")
    if arti and not bk14:
        cz.append("dört kollu duvar birleşimi (" + ", ".join(" / ".join(_oda_adi(x) for x in k) for k in arti[:2]) + ")")
    if cz:
        return None, sor, cz, nt
    dikmeler = _ara_kolonlar(kan, mahaller, acik_mahal, xs, ys, W, H, nt)
    ie = {
        "is_emri_no": "", "revizyon": 0,
        "talep": {},
        "yapi": {"sistem": "prefabrik", "kat_sayisi": 1, "duvar_yuksekligi_cm": int(round(hy)), "duvar_kalinligi_cm": {"dis": 10, "ic": 6},
                 "olcu_kaynagi": "dis_olcu", "dis_olcu_cm": {"x": _yuvarla(W), "y": _yuvarla(H)}, "referans_model": "CIZIM",
                 "grid": {"x_pano": _yuvarla(nx), "y_pano": _yuvarla(ny)}, "kisa_kenar": makas, "giris_cephesi": "on", "dis_dusey_duvar": "cevre_aks_disinda",
                 "dizilim": {"baslangic": "arka-sol", "hiza": "izgara", "dis_duvar_t_bolme": True, "pencere": "oda_ortasi", "kapi": "mantik",
                             "kose": "oda", "dik_duvar_pencere": DIK_DUVAR_PENCERE},
                 "ek_akslar_cm": {"x": [], "y": []}},
        "mahaller": mahaller,
        "acik_sinirlar": [list(x) for x in acik_sinirlar],
        "acikliklar": acik,
        "cati": {"tip": "besik", "egim_yuzde": egim, "sacak_cm": sacak, "topuk_cm": 10, "makas_yonu": "kisa_kenar",
                 "makas_ekseni": makas, "makas_yeri": MAKAS_YERI},
        "cikti": {"pdf": True, "dxf": True, "pafta": "A2",
                  "icerik": ["aksli_plan", "alanli_kopya", "montaj_kopyasi", "on_gorunus", "cati_profili", "ozellik_tablosu"]},
        "ozellikler": {"Çatı Şekli": "Beşik"},
        "alici_ait": {"kalemler": [], "kaynak": "bayi çizimi"},
        "varsayimlar": [f"Ölçüler bayi çiziminden okundu ve bayi teyit etti: gövde {_tr(W, 1)} × {_tr(H, 1)} cm, {nx:g} × {ny:g} pano."]
                       + [_bas_buyuk(n) + "." for n in nt],
        "eksikler": [],
        "dikmeler": dikmeler,
    }
    if verandalar:
        ie["verandalar"] = verandalar
    if kubbeler:
        ie["kubbeler"] = kubbeler
    return ie, sor, cz, nt


def _kubbe_yeri(k: dict, ad: str, mahaller: list[dict], kenar_degeri: dict, W: float, H: float) -> tuple[float | None, str | None]:
    """BK-173: kubbenin duvardaki başı (`kubbeler[].bas_cm`: ön/arka x soldan, sol/sağ y önden, dış yüzde). Onaylı evlerdeki gibi: kubbe
    odanın o duvardaki parçasının ortasında (PA-20, PA-09, AP-23: dış köşede 10 cm duvar, iç uçta duvarın aksı; 72,61–72,75 cm). Çizimdeki
    yeri ortadan çeyrek panodan (31,375 cm) uzaksa çizimdeki yerinde kalır (PA-62, PA-68), iki ucunda en az `KUBBE_YAN_CM`. Dönüş: (baş, soru)."""
    cephe = k["cephe"]
    yon, deger = kenar_degeri[cephe]
    i = 1 if yon == "x" else 0                  # duvar boyunca koordinatın konum_cm'deki yeri (sol/sağ: y, ön/arka: x)
    L = H if yon == "x" else W
    ilk, son = (kenar_degeri["arka"][1], kenar_degeri["on"][1]) if yon == "x" else (kenar_degeri["sol"][1], kenar_degeri["sag"][1])
    parca = sorted((q[i], q[i + 2]) for m in mahaller if m["ad"] == ad for q in m["konum_cm"]
                   if q[{"sol": 0, "sag": 2, "arka": 1, "on": 3}[cephe]] == deger)
    bir: list[list[float]] = []
    for a, b in parca:
        if bir and a <= bir[-1][1] + 1e-6:
            bir[-1][1] = max(bir[-1][1], b)
        else:
            bir.append([a, b])
    yer = f"{_oda_adi(ad)} {CEPHE_ADI[cephe]}ki duvarı"
    if not bir:
        return None, f"Kubbeyi {_oda_adi(ad)} için {CEPHE_ADI[cephe]} okudum ama oda o cepheye değmiyor; kubbe hangi duvarda?"
    aralik = [(T_DIS if a == ilk else a, L - T_DIS if b == son else b) for a, b in bir]
    c = k.get("konum")
    a, b = max(aralik, key=lambda r: r[1] - r[0]) if c is None else min(aralik, key=lambda r: max(r[0] - c, c - r[1], 0.0))
    yari = KUBBE["taban_cm"] / 2
    if b - a < 2 * (yari + KUBBE_YAN_CM) - 1e-6:
        return None, (f"Kubbenin eni {_m(KUBBE['taban_cm'])} m; {yer} {_m(b - a)} m ve kubbe sığmıyor. Kubbe hangi duvarda olsun?")
    orta = (a + b) / 2
    if c is not None and abs(c - orta) > MOD / 4 + 1e-6:
        orta = min(max(c, a + yari + KUBBE_YAN_CM), b - yari - KUBBE_YAN_CM)
    bas = orta - yari
    return round(bas if yon == "y" else H - bas - KUBBE["taban_cm"], 3), None


KOLON_YAKIN_CM = 15                     # BK-73: zincir noktası bir oda sınırına bu kadar yakınsa duvarın ölçüsüdür, kolon değil


def _ara_kolonlar(kan: dict, mahaller: list[dict], acik_mahal: set, xs: list[float], ys: list[float], W: float, H: float,
                  nt: list[str]) -> list[list[float]]:
    """BK-73 (76 m², Nimet Doğan: verandanın ön kenarında 391,5 / 408,55 zinciri, onaylı r05'te x 391,5'te 10 × 10 ara kolon): gövdedeki açık
    mahalin dış kenarında verandayı kapsayan zincirin ara noktası, kenarın içinde ve hiçbir oda sınırına yakın değilse ara kolondur. Kolon
    zincirdeki ölçüyle konur (dikme 10 × 10, ortası noktada); İş Emri'nde `dikmeler` gerçek çerçevede (sol-ön köşeden). Bayiye not."""
    out, yazi = [], []
    for k in kan.get("kolon_adaylari") or []:
        c, p = k["cephe"], float(k["konum"])
        yatay = c in ("on", "arka")
        sinir = {"on": ys[-1], "arka": ys[0], "sol": xs[0], "sag": xs[-1]}[c]
        ici = False
        for m in mahaller:
            if m["ad"] not in acik_mahal:
                continue
            for q in m["konum_cm"]:
                hat = {"on": q[3], "arka": q[1], "sol": q[0], "sag": q[2]}[c]
                lo, hi = (q[0], q[2]) if yatay else (q[1], q[3])
                if abs(hat - sinir) < 1e-6 and lo + KOLON_YAKIN_CM < p < hi - KOLON_YAKIN_CM:
                    ici = True
        if not ici:
            continue
        sinirlar = {v for m in mahaller for q in m["konum_cm"] for v in ((q[0], q[2]) if yatay else (q[1], q[3]))}
        if any(abs(p - v) < KOLON_YAKIN_CM for v in sinirlar):
            continue
        d = {"on": [p - 5, 0.0], "arka": [p - 5, H - 10], "sol": [0.0, H - p - 5], "sag": [W - 10, H - p - 5]}[c]
        d = [_yuvarla(round(v * 4) / 4) for v in d]
        if d not in out:
            out.append(d)
            yazi.append(f"{CEPHE_ADI[c]} {_tr(p, 2)} cm")
    if yazi:
        nt.append("verandanın açık kenarına çizimdeki ölçüyle ara kolon koydum (" + ", ".join(yazi) + ")")
    return out


def _olculu(v: float, noktalar: list[float]) -> bool:
    """BK-70: değer çizimde yazılı bir ölçü noktasına (`kanonik › olculu`) yakın mı? Nokta listesi yoksa (eski kayıt) ölçülü sayılır."""
    return not noktalar or any(abs(v - t) <= OLCU_YAKIN_CM + 1e-9 for t in noktalar)


def pencere_gecerli(olcu: str) -> bool:
    """Pencere ölçüsü Pano Motor'unun tek kuralına uyuyor mu (`motor/geometry.pencere_kurali`: "ENxBOY", en 30–999, boy 20–240; `kurallar/pencere/pencereler.json`)?"""
    from motor.geometry import IsEmriHatasi, pencere_kurali
    try:
        pencere_kurali(olcu)
        return True
    except IsEmriHatasi:
        return False


def _yuvarla(v: float):
    return int(v) if abs(v - round(v)) < 1e-9 and float(v).is_integer() else round(float(v), 2)


def _islev(kan: dict, ad: str) -> str:
    return next((x["islev"] for x in kan["odalar"] if tr_buyuk(x["ad"]) == ad), "")


def _kapi_yonu(kan: dict, mahaller: list[dict], a: str, b: str) -> list[str]:
    """BK-80 (D-155; Lokman, kart 26 Kasım 2026 06:47:13 UTC "Odanın içine, eskizdeki gibi"): oda kapısı odanın içine açılır. Motor kapıyı
    `arasi`nın ilk mahalinden ikincisine açar (`geometry._normal_from_to`); okuyucu LLM'in yazdığı sırayı kullanıyordu (26 Kasım canlı
    denemesi: dört kapı 125,5'lik hole açıldı, kanatlar çarpıştı, Motor denetimi planı durdurdu). Kod karar verir: geçiş bölümü (hol,
    antre, giriş nişi) ile oda arasındaki kapı odaya açılır; iki oda arasındaki kapı küçük odaya açılır (alan eşitse okunan sıra); iki
    geçiş bölümü arasında okunan sıra kalır. Dönüş: [kapının açıldığı yerden, açıldığı yere]."""
    gecis = lambda ad: _islev(kan, ad) in KAPI_GECIS_ISLEV
    if gecis(a) != gecis(b):
        return [a, b] if gecis(a) else [b, a]
    if gecis(a):
        return [a, b]
    alan = {ad: _alan([q for m in mahaller if m["ad"] == ad for q in m["konum_cm"]]) for ad in (a, b)}
    return [b, a] if alan[a] < alan[b] - 1e-9 else [a, b]


KAPI_GECIS_ISLEV = ("hol", "antre", "giris")   # BK-80: oda kapısı bu bölümlere açılmaz
GECIS_ISLEV = ("hol", "antre")          # BK-72: kapısı çizilmeyen ve eve bağlanmayan bölüm bu işlevdeyse yanındaki ortak alana açıktır
ORTAK_ISLEV = ("salon", "mutfak", "hol", "antre")


def _kapisiz_gecisler(mahaller: list[dict], acik: list[dict], kan: dict) -> list[tuple[str, str]]:
    """BK-72 (Lokman, 23 Kasım 2026 13:14:12 UTC, 76 m² okuyucu planı: "buraya pano koymuş çok bariz bir hata"): giriş kapısından kapılarla
    ulaşılamayan hol ya da antre, yanındaki ulaşılan ortak bölüme (salon, mutfak, hol) duvarsız açılır (onaylı 76 m² r05:
    `acik_sinirlar` [["HOL", "SALON+MUTFAK"]]). Aday bir tane değilse dokunulmaz. Dönüş: [(hol, ortak bölüm), …]."""
    islev = {m["ad"]: _islev(kan, m["ad"]) for m in mahaller}
    kenar: dict[str, set] = {m["ad"]: set() for m in mahaller}
    ulasilan = set()
    for a in acik:
        ar = [x for x in (a.get("arasi") or []) if x in kenar]
        if a["tur"] == "dis_kapi":
            ulasilan.update(ar)
        if len(ar) == 2:
            kenar[ar[0]].add(ar[1]); kenar[ar[1]].add(ar[0])
    ulasilan |= {ad for ad, i in islev.items() if i == "veranda"}
    if not ulasilan:
        return []
    sonuc: list[tuple[str, str]] = []
    while True:
        yigin, gorulen = list(ulasilan), set(ulasilan)
        while yigin:
            for b in kenar[yigin.pop()] - gorulen:
                gorulen.add(b); yigin.append(b)
        eklenen = False
        for ad in [m["ad"] for m in mahaller if m["ad"] not in gorulen and islev[m["ad"]] in GECIS_ISLEV]:
            aday = [b for b in gorulen if islev.get(b) in ORTAK_ISLEV and _komsu(mahaller, ad, b)]
            if len(aday) == 1:
                sonuc.append((ad, aday[0])); kenar[ad].add(aday[0]); kenar[aday[0]].add(ad); eklenen = True
                break
        if not eklenen:
            return sonuc


def _komsu(mahaller: list[dict], a: str, b: str) -> bool:
    """İki mahal en az bir kapı genişliği kadar ortak sınırı paylaşıyor mu (yarım pano akslarında)?"""
    from shapely.geometry import box
    from shapely.ops import unary_union
    pa = unary_union([box(*q) for m in mahaller if m["ad"] == a for q in m["konum_cm"]])
    pb = unary_union([box(*q) for m in mahaller if m["ad"] == b for q in m["konum_cm"]])
    return pa.boundary.intersection(pb.boundary).length >= KAPI_CM["ic"] - 1e-6


def _cati_kurali() -> dict:
    """Kural kitabının çatı varsayılanı (kurallar/plan/oda_kurallari.json › cati: eğim %33, saçak 30; TK-01 r04)."""
    yol = Path(__file__).resolve().parent.parent / "kurallar" / "plan" / "oda_kurallari.json"
    c = json.loads(yol.read_text(encoding="utf-8")).get("cati") or {}
    return {"egim_yuzde": c.get("egim_yuzde", 33), "sacak_cm": c.get("sacak_cm", 30)}


# ───────────────────────── çelik: okuma → plan şeması (İE-14) ─────────────────────────
def plan_celik(kan: dict, o: CizimOkumasi) -> tuple[dict | None, list[str], list[str], list[str]]:
    """Kanonik okuma → İE-14 plan şeması (köken güneybatı dış köşe, +y kuzey = arka, 5 cm ızgara). Veranda şerit olarak mahal olur
    (denetçi kuralına uymazsa çizilemez). Dönüş: (plan, sorular, çizilemezler, notlar). Plan denetimi (`plan_denetim.denetle`) `denetle`de."""
    nt, cz, sor = [], [], []
    if any(x["islev"] == "giris" for x in kan["odalar"]):
        return None, sor, ["gövdedeki önü açık giriş nişi (çelikte bugün otomatik çizemiyorum)"], nt
    if kan.get("kubbeler"):
        return None, sor, ["kubbe (çelikte bugün otomatik çizemiyorum)"], nt
    W, H = kan["W"], kan["H"]
    vy = list(kan["verandalar"])
    xmin = min([0.0] + [v["rect"][0] for v in vy]); xmax = max([W] + [v["rect"][2] for v in vy])
    ymin = min([0.0] + [v["rect"][1] for v in vy]); ymax = max([H] + [v["rect"][3] for v in vy])
    kayma = []

    def izg(v: float) -> int:
        r = int(round(v / 5) * 5)
        if abs(r - v) > 0.5:
            kayma.append(abs(r - v))
        return r

    def donustur(r: list[float]) -> list[int]:
        """kanonik (x soldan, y arkadan öne) → plan (köken güneybatı dış köşe; ön güney, +y kuzey = arka)"""
        return [izg(r[0] - xmin), izg(ymax - r[3]), izg(r[2] - xmin), izg(ymax - r[1])]
    en, boy = izg(xmax - xmin), izg(ymax - ymin)
    mahaller = [{"ad": _oda_adi(x["ad"]), "islev": CELIK_ISLEV[x["islev"]], "dikdortgenler": [donustur(r) for r in x["rects"]]}
                for x in kan["odalar"]]
    for i, v in enumerate(vy, 1):
        mahaller.append({"ad": "Veranda" if len(vy) == 1 else f"Veranda {i}", "islev": "veranda", "dikdortgenler": [donustur(v["rect"])],
                         "ortu": "cati"})
    if kayma:
        nt.append(f"ölçüleri 5 cm ızgaraya oturttum (en çok {_tr(max(kayma), 1)} cm)")
    cephe_harf = {"on": "G", "arka": "K", "sol": "B", "sag": "D"}
    ad_haritasi = {_norm(x["ad"]): _oda_adi(x["ad"]) for x in kan["odalar"]}
    from beyin.plan_sema import PENCERE_OLCULERI
    pencereler = []
    for p in kan["pencereler"]:
        olcu = (p.get("olcu") or "").lower().replace(" ", "").replace("×", "x").replace("*", "x") or None
        if olcu is None:
            olcu = "60x40" if _islev(kan, tr_buyuk(p["oda"])) in ("banyo", "wc") else "120x120"
            nt.append(f"ölçüsü yazmayan {ad_haritasi[_norm(p['oda'])]} penceresi {olcu}")
        elif olcu not in PENCERE_OLCULERI:
            sor.append(f"{ad_haritasi[_norm(p['oda'])]} penceresini {p.get('olcu')} okudum; çelikte pencere ölçüleri "
                       f"{', '.join(PENCERE_OLCULERI)}. Hangisi olsun?")
            continue
        pencereler.append({"mahal": ad_haritasi[_norm(p["oda"])], "cephe": cephe_harf[p["cephe"]], "olcu": olcu, "adet": int(p.get("adet") or 1)})
    kapilar = []
    for k in kan["kapilar"]:
        if k["dis"]:
            ic = next((ad_haritasi[_norm(a)] for a in k["arasinda"] if _norm(a) in ad_haritasi), None)
            if ic is None:
                sor.append("Giriş kapısının hangi odaya açıldığını bulamadım.")
                continue
            kapilar.append({"arasinda": ["dis", ic], **({"cephe": cephe_harf[k["cephe"]]} if k["cephe"] else {})})
        else:
            kapilar.append({"arasinda": [ad_haritasi[_norm(a)] for a in k["arasinda"]]})
    tip = o.cati.tip or "besik"
    if tip not in ("besik", "kirma"):
        cz.append({"tek_egimli": "tek eğimli çatı", "teras": "teras çatı"}[tip])
    mahya = None
    if o.cati.mahya:
        mahya = "y" if o.cati.mahya == "giristen_arkaya" else "x"
    plan = {"dis_olcu": {"en": en, "boy": boy}, "mahaller": mahaller, "kapilar": kapilar, "pencereler": pencereler,
            "cati": {"tip": tip if tip in ("besik", "kirma") else "besik", **({"mahya_yonu": mahya} if mahya and tip == "besik" else {})},
            "gerekce": "bayi çiziminden okundu (İE-20)"}
    return plan, sor, cz, nt


# ───────────────────────── bayiye ─────────────────────────
ISLEV_ADI = {"salon": "salon", "mutfak": "mutfak", "yatak_odasi": "yatak odası", "banyo": "banyo", "wc": "WC", "hol": "hol",
             "antre": "antre", "depo": "depo", "calisma": "çalışma odası", "giyinme": "giyinme odası"}


def _ozet(okuma: dict, den: dict) -> tuple[list[str], list[str]]:
    """(okunanlar, varsayımlar): varsayımlar (kodun notları ve LLM'in oranla aldıkları) bayiye her zaman gider (K21)."""
    o = CizimOkumasi.model_validate(okuma)
    kan = den.get("kanonik") or kanonik(o)
    s = []
    yapi = "çelik" if den.get("yapi_turu") == "celik" else "prefabrik"
    kat = "tek katlı" if (o.kat_sayisi or 1) == 1 else f"{o.kat_sayisi} katlı"
    parca = [f"{kat} {yapi}"]
    if kan.get("W"):
        parca.append(f"gövde {_m(kan['W'])} × {_m(kan['H'])} m")
    if o.duvar_yuksekligi_cm:
        parca.append(f"duvar {_m(o.duvar_yuksekligi_cm)} m")
    if o.cati.tip:
        parca.append({"besik": "beşik", "kirma": "kırma", "tek_egimli": "tek eğimli", "teras": "teras"}[o.cati.tip] + " çatı")
    s.append(_bas_buyuk(", ".join(parca) + "."))
    gruplar: dict[str, list] = {}
    for x in den.get("odalar") or []:
        gruplar.setdefault(x["islev"], []).append(x)
    oda = []
    for islev in ("salon", "mutfak", "yatak_odasi", "banyo", "wc", "hol", "antre", "calisma", "giyinme", "depo"):
        g = gruplar.get(islev) or []
        if not g:
            continue
        m2 = [_tr(float(x["yazili_m2"]), 1) if x.get("yazili_m2") else None for x in g]
        if islev in ("banyo", "wc") and len(g) > 1:
            oda.extend(f"{_oda_adi(x['ad']).lower()}" + (f" {m} m²" if m else "") for x, m in zip(g, m2))
        elif len(g) > 1:
            yazili = [m for m in m2 if m]
            oda.append(f"{len(g)} {ISLEV_ADI[islev]}" + (f" ({' / '.join(yazili)} m²)" if yazili else ""))
        else:
            oda.append(ISLEV_ADI[islev] + (f" {m2[0]} m²" if m2[0] else ""))
    if oda:
        s.append("Odalar: " + ", ".join(oda) + ".")
    if kan.get("verandalar"):
        s.append("Veranda: " + ", ".join(f"{CEPHE_ADI[v['cephe']]} {_m(v['bit'] - v['bas'])} × {_m(v['derinlik'])} m"
                                         for v in kan["verandalar"]) + ".")
    if kan.get("kubbeler"):
        s.append("Kubbe: " + ", ".join(f"{_oda_adi(k['oda'])}, {CEPHE_ADI[k['cephe']]}" for k in kan["kubbeler"]) + ".")
    pencere = sum(int(p.get("adet") or 1) for p in kan.get("pencereler") or [])
    giris = next((k for k in kan.get("kapilar") or [] if k["dis"]), None)
    kp = [f"{pencere} pencere"] if pencere else []
    if giris and giris.get("cephe"):
        kp.append(f"giriş kapısı {CEPHE_ADI[giris['cephe']]}" + (", içeride; önü açık giriş nişi" if giris.get("nis") else ""))
    if kp:
        s.append(_bas_buyuk(", ".join(kp) + "."))
    if den.get("zincir_tutuyor") and not any("küçük farkla" in n for n in den.get("notlar") or []) and o.zincirler:
        s.append("Ölçü zincirleri toplamla tutuyor.")
    v = bayi_notlari(den.get("notlar") or [], bool(den.get("form_gidiyor")))
    v.extend(sade_tahminler(den.get("tahminler") or []))
    return s, v


_STANDART_NOTU = [(re.compile(r"^yapı tipi yazmıyordu, prefabrik aldım$"), lambda m: "prefabrik"),
                  (re.compile(r"^duvar yüksekliği yazmıyordu, ([\d,]+) m aldım$"), lambda m: f"duvar {m[1]} m"),
                  (re.compile(r"^çatı tipi görünmüyordu, (\S+) aldım$"), lambda m: f"{m[1]} çatı"),
                  (re.compile(r"^mahya yönü görünmüyordu, (.+?) aldım( \(.*\))?$"), lambda m: f"mahya {m[1]}"),
                  (re.compile(r"^yapı türü, kat, yükseklik ve çatı gibi standartlar"), lambda m: None)]
_SADE_NOT = [
    (re.compile(r"gövdenin (ön|yan) cephesi ([\d,]+) m yerine ([\d,]+) m \(pano ızgarasında sonda ([\d,]+) cm'lik pano kalıyordu, "
                r"prefabrikte olmuyor\)"),
     lambda m: f"{m[1].capitalize()} cephe {m[2]} m yerine {m[3]} m oldu. Sonda {m[4]} cm'lik pano kalıyordu; bu boyda pano yapılmaz."),
    (re.compile(r"^çizimde yazılı oda ölçülerini en yakın pano aksına oturttum \((.+)\)$"),
     lambda m: f"Yazılı oda ölçülerini en yakın pano aksına getirdim: {m[1]}."),
    (re.compile(r"^ölçüsü çizimde yazmayan sınırları en yakın pano aksına oturttum \((.+)\)$"),
     lambda m: f"Ölçüsü yazmayan duvarları en yakın pano aksına getirdim: {m[1]}."),
    (re.compile(r"^oda sınırlarını pano ızgarasına oturttum \(en çok ([\d,]+) cm kayma(?:; en çok değişen (.+))?\)$"),
     lambda m: " ".join(([] if m[2] and float(m[1].replace(",", ".")) <= 0.5 else [f"Duvarlar pano aksına en çok {m[1]} cm kaydı."])    # İE-50: "0 cm" yazılmaz
                        + ([f"En çok değişen oda: {m[2]}."] if m[2] else []))),
    (re.compile(r"^ölçüsü yazmayan pencereler: (.+)$"), lambda m: f"Ölçüsü yazmayan pencereleri standart ölçüyle çizdim: {m[1]}."),
    (re.compile(r"^pencerelerin yüksekliği standart: (.+)$"), lambda m: f"Pencere yüksekliği standart: {m[1]}."),
    (re.compile(r"^girişi çizimdeki yerinden ([\d,]+) cm (\S+) koydum; daha yakınında boş pano yok$"),
     lambda m: f"Girişi çizimdeki yerinden {m[1]} cm {m[2]} çizdim. Daha yakınında boş pano yok."),
]


def bayi_notlari(notlar: list[str], form_gidiyor: bool = False) -> list[str]:
    """BK-80 (D-155; 26 Kasım canlı denemesi, Lokman kart 06:41:28 UTC): kodun notları bayiye Sade Teknik Türkçe ile gider (D-70). Çizimde
    yazmayıp standart alınanlar (yapı türü, yükseklik, çatı, mahya) tek satırda. Standartlar formu bu cevapla birlikte gidiyorsa (`form_gidiyor`) değişikliğin yeri olarak yazılır (D-148; İE-50: canlı
    krokide metin "plan onaylanınca formda gelir" derken form hemen gelmişti, 26 Aralık 2026 23:13).
    Pano aksına oturtma notları kısa cümlelerle. Kalıba uymayan not aynen (büyük harfle, noktayla) gider; hiçbiri düşmez (K21). Notların
    kendisi (`den["notlar"]`) değişmez: kayıtlar ve testler onu okur."""
    cik, standart, standart_var = [], [], False
    for n in notlar:
        for desen, f in _STANDART_NOTU:
            if (m := desen.search(n)):
                standart_var = True
                if (x := f(m)) is not None:
                    standart.append(x)
                break
        else:
            for desen, f in _SADE_NOT:
                if (m := desen.search(n)):
                    cik.append(f(m))
                    break
            else:
                cik.append(_bas_buyuk(n) + ".")
    if standart_var:
        cik.insert(0, (("Çizimde yazmayanları standart aldım" + (": " + ", ".join(standart) if standart else "") + "."
                       if standart or form_gidiyor else "")
                   + (" Standartlar formda seçili; değişikliği orada yapabilirsiniz." if form_gidiyor
                      else " Plan onaylanınca standartlar formda gelir; değişikliği orada yapabilirsiniz.")).strip())
    return cik


def sade_tahminler(tahminler: list[str]) -> list[str]:
    """BK-80 (D-155; 26 Kasım canlı denemesi, Lokman kart 06:41:28 UTC): LLM'in oranla aldığı ölçülerin metni bayiye gitmez; okuyucunun
    kendi notudur ("duvar eksenleri x=310, 530 ve y=390", "saçak = (860,05 − 800,05) / 2"), Sade Teknik Türkçe değildir (D-70). Bayiye
    tek cümle gider: kaç yer oranla alındı; sonucu yerleşim görselinde ölçüsüyle görür ve düzeltir. Varsayım sessizce düşmez (K21): sayı
    cümlede, metin kayıtta (`den["tahminler"]`). Yalnız pencerenin ölçüsü ya da yüksekliği üstüne olan tahmin sayılmaz: standart alınır,
    kodun notu söyler."""
    n = sum(1 for t in tahminler if str(t).strip() and not all(pencere_olcu_sorusu(p) for p in re.split(r"\s*;\s*", str(t))))
    return [f"Ölçüsü yazmayan {n} yeri çizimdeki orana göre aldım. Ölçüleri görselde; yanlışsa yazın."] if n else []


MESAJ_SINIRI = 1000             # düğmeli mesajın gövdesi ve görsel altyazısı (WhatsApp 1024)
METIN_SINIRI = 4000             # düz metin mesajı (WhatsApp 4096)


def teyit_metni(okuma: dict, den: dict, gorsel_var: bool = True, on: str = "") -> tuple[str, str | None]:
    """[Doğru] [Düzelt] mesajı: (gövde ≤ 1000, önden giden ek metin ya da None). `on`: başa ek ("Düzelttim: …")."""
    son = ("\n\nOkuduğum yerleşim görselde. " if gorsel_var else "\n\n") + "Doğru mu? Düzeltme varsa yazmanız yeterli."
    return _parcala(on, okuma, den, son)


def soru_metni(okuma: dict, den: dict, gorsel_var: bool = True, on: str = "") -> tuple[str, str | None]:
    """Emin olunamayanlar varken (teyit yok): okunan + sorular; (gövde, ek metin)."""
    sorular = list(dict.fromkeys(den.get("sorular") or []))
    son = "\n\nŞunlardan emin olamadım:\n" + "\n".join(f"{i}. {q}" for i, q in enumerate(sorular[:5], 1)) + \
          ("\n\nOkuduğum yerleşim görselde." if gorsel_var else "") + "\nDoğrusunu yazar mısınız?"
    return _parcala(on, okuma, den, son)


def cizilemez_metni(okuma: dict, den: dict, on: str = "", ek: str = "") -> tuple[str, str | None]:
    """Motor'un bugün çizemediği okuma: okunan + neden; (gövde, ek metin). `ek`: sona (yönlendirme cümlesi)."""
    neden = "; ".join(str(x) for x in den.get("cizilemez") or [])
    son = f"\n\nBu planı şu an otomatik çizemiyorum: {neden}." + ek
    return _parcala(on, okuma, den, son)


def _parcala(on: str, okuma: dict, den: dict, son: str) -> tuple[str, str | None]:
    """Gövde sığarsa tek mesaj. Sığmazsa varsayımlar önden ayrı bir metin mesajında gider (hiçbiri düşmez; K21), gövdede okunanlar
    ve bunu söyleyen bir satır kalır."""
    bas = on + "Çiziminizden şunları okudum:\n"
    okunan, varsayim = _ozet(okuma, den)
    tam = bas + "\n".join(f"• {x}" for x in okunan + varsayim) + son
    if len(tam) <= MESAJ_SINIRI or not varsayim:
        return _sigdir(bas, okunan + varsayim, son), None
    ek = "Çiziminizi okurken varsaydıklarım:\n" + "\n".join(f"• {x}" for x in varsayim)
    return _sigdir(bas, okunan, "\n• Varsaydıklarımı bir önceki mesajda yazdım." + son), ek[:METIN_SINIRI]


def _sigdir(bas: str, satirlar: list[str], son: str, sinir: int = MESAJ_SINIRI) -> str:
    """Özet satırları sığmazsa sondan atılır; baş ve son (soru, teyit cümlesi) her zaman kalır."""
    govde = [f"• {x}" for x in satirlar]
    while govde and len(bas + "\n".join(govde) + son) > sinir:
        govde.pop()
    metin = bas + "\n".join(govde) + son
    if len(metin) > sinir:                      # baş ve son tek başına sığmıyor: baş kısalır, son (soru, teyit) kalır
        metin = (bas[:max(0, sinir - len(son) - 1)] + "…" + son)[-sinir:]
    return metin


def degisenler(eski: dict, yeni: dict) -> list[str]:
    """İki okumanın bayinin anlayacağı farkı (kodun kıyası; LLM'in `degisenler`i yanında): oda alanı ve ölçüsü, eklenen ve çıkan oda,
    pencere, kapı, veranda, dış ölçü, ölçü zinciri, giriş cephesi, yapı tipi, duvar yüksekliği, çatı; başka fark yoksa cevaplanan soru."""
    a, b = CizimOkumasi.model_validate(eski), CizimOkumasi.model_validate(yeni)
    out = []
    if (a.dis_olcu.yatay_cm, a.dis_olcu.dusey_cm) != (b.dis_olcu.yatay_cm, b.dis_olcu.dusey_cm):
        out.append(f"dış ölçü {_olcu(a)} → {_olcu(b)}")
    for alan, ad in (("yapi_turu", "yapı tipi"), ("kat_sayisi", "kat"), ("duvar_yuksekligi_cm", "duvar yüksekliği")):
        if getattr(a, alan) != getattr(b, alan):
            out.append(f"{ad} {getattr(a, alan) or '—'} → {getattr(b, alan) or '—'}")
    if a.cati != b.cati:
        out.append("çatı değişti")
    oa, ob = {_norm(x.ad): x for x in a.odalar}, {_norm(x.ad): x for x in b.odalar}
    for k in oa.keys() - ob.keys():
        out.append(f"{_oda_adi(oa[k].ad)} çıkarıldı")
    for k in ob.keys() - oa.keys():
        out.append(f"{_oda_adi(ob[k].ad)} eklendi")
    for k in oa.keys() & ob.keys():
        x, y = oa[k], ob[k]
        if x.islev != y.islev and "giris" in (x.islev, y.islev):     # D-125: kapalı oda ↔ önü açık giriş nişi
            out.append(f"{_oda_adi(y.ad)} " + ("önü açık giriş nişi" if y.islev == "giris" else "kapalı oda") + " oldu")
        if x.dikdortgenler != y.dikdortgenler:
            out.append(f"{_oda_adi(y.ad)} ölçüsü değişti ({_tr(_alan(x.dikdortgenler))} → {_tr(_alan(y.dikdortgenler))} m²)")
        elif x.alan_m2 != y.alan_m2:
            out.append(f"{_oda_adi(y.ad)} {_tr(x.alan_m2 or 0)} → {_tr(y.alan_m2 or 0)} m²")
    pa = sorted((_norm(p.oda), p.kenar, p.olcu or "", p.adet) for p in a.pencereler)
    pb = sorted((_norm(p.oda), p.kenar, p.olcu or "", p.adet) for p in b.pencereler)
    if pa != pb:
        out.append("pencereler değişti")
    ka = sorted(tuple(sorted(_norm(x) for x in k.arasinda)) for k in a.kapilar)
    kb = sorted(tuple(sorted(_norm(x) for x in k.arasinda)) for k in b.kapilar)
    if ka != kb:
        out.append("kapılar değişti")
    if [v.model_dump() for v in a.verandalar] != [v.model_dump() for v in b.verandalar]:
        out.append("veranda değişti")
    if [(_norm(k.oda), k.kenar, k.konum_cm) for k in a.kubbeler] != [(_norm(k.oda), k.kenar, k.konum_cm) for k in b.kubbeler]:
        out.append("kubbe " + ("eklendi" if not a.kubbeler else "çıkarıldı" if not b.kubbeler else "değişti"))
    za = {z.kenar: z for z in a.zincirler}
    for z in b.zincirler:
        x = za.get(z.kenar)
        if x is None or (x.olculer_cm, x.toplam_cm) != (z.olculer_cm, z.toplam_cm):
            out.append(f"{KENAR_YERI[z.kenar]} ölçü zinciri " + " + ".join(_tr(v, 1) for v in z.olculer_cm))
    if a.giris_kenari != b.giris_kenari:
        out.append("giriş cephesi değişti")
    cevaplanan = [x for x in a.emin_olunamayanlar if x not in b.emin_olunamayanlar]
    if cevaplanan and not out:
        out.append("sorduğum " + ("nokta" if len(cevaplanan) == 1 else f"{len(cevaplanan)} nokta") + " cevabınızla kapandı")
    return out


def _olcu(o: CizimOkumasi) -> str:
    x, y = o.dis_olcu.yatay_cm, o.dis_olcu.dusey_cm
    return f"{_tr((x or 0) / 100)} × {_tr((y or 0) / 100)} m" if x and y else "—"


# ───────────────────────── okunan yerleşimin görseli ─────────────────────────
def yerlesim_gorseli(okuma: dict, den: dict, hedef: Path) -> Path:
    """Okunan yerleşim (kanonik çerçeve, giriş altta): gövde, odalar (ad ve yazılı m²), verandalar (kesikli), pencereler (mavi) ve giriş
    kapısı (ok); üstte dış ölçü. Plan değil, "doğru okudum mu?" görseli: oda sınırları okunduğu gibidir (ızgaraya oturtulmamış)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    kan = den.get("kanonik") or kanonik(okuma)
    W, H = float(kan["W"]), float(kan["H"])
    yaz = {x["ad"]: x for x in den.get("odalar") or []}
    xs = [0, W] + [v["rect"][0] for v in kan["verandalar"]] + [v["rect"][2] for v in kan["verandalar"]]
    ys = [0, H] + [v["rect"][1] for v in kan["verandalar"]] + [v["rect"][3] for v in kan["verandalar"]]
    for k in kan.get("kubbeler") or []:
        (ys if k["cephe"] in ("on", "arka") else xs).append({"on": H, "arka": 0, "sol": 0, "sag": W}[k["cephe"]]
                                                            + (1 if k["cephe"] in ("on", "sag") else -1) * KUBBE["cikma_cm"])
    x0, x1, y0, y1 = min(xs) - 80, max(xs) + 80, min(ys) - 110, max(ys) + 80
    oran = (x1 - x0) / (y1 - y0)
    fig = plt.figure(figsize=(8, 8 / oran) if oran >= 1 else (8 * oran, 8), dpi=130)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.set_aspect("equal"); ax.axis("off")
    renk = {"salon": "#f4efe1", "mutfak": "#eaf2e3", "yatak_odasi": "#e6eef7", "banyo": "#e3f1f3", "wc": "#e3f1f3", "hol": "#f2f2f2",
            "antre": "#f2f2f2", "giris": "#fffbe6"}
    from shapely.geometry import box
    from shapely.ops import unary_union
    from matplotlib.patches import Polygon as Cokgen
    for v in kan["verandalar"]:
        r = v["rect"]
        ax.add_patch(Rectangle((r[0], r[1]), r[2] - r[0], r[3] - r[1], fill=False, ls="--", lw=1.2, ec="#9a3b2e"))
        dx, dy = {"on": (0, 1), "arka": (0, -1), "sol": (-1, 0), "sag": (1, 0)}[v["cephe"]]
        mx = (r[0] + r[2]) / 2 if dx == 0 else (r[2] - 30 if dx > 0 else r[0] + 30)
        my = (r[1] + r[3]) / 2 if dy == 0 else (r[3] - 30 if dy > 0 else r[1] + 30)
        ax.text(mx, my, f"VERANDA {_m(v['bit'] - v['bas'])} × {_m(v['derinlik'])} m", ha="center", va="center", fontsize=7, color="#9a3b2e",
                rotation=0 if dx == 0 else 90)
    for x in kan["odalar"]:
        g = unary_union([box(*r) for r in x["rects"] if r[2] > r[0] and r[3] > r[1]])
        for parca in getattr(g, "geoms", [g]):
            ax.add_patch(Cokgen(list(parca.exterior.coords), closed=True, fc=renk.get(x["islev"], "#f7f7f7"), ec="#555", lw=1.0))
        b = max(x["rects"], key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        m2 = (yaz.get(x["ad"]) or {}).get("yazili_m2")
        boy = min(8.5, max(5.0, (b[2] - b[0]) / 40))
        ax.text((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, _sar(x["ad"], b[2] - b[0], boy) + (f"\n{_tr(float(m2), 1)} m²" if m2 else ""),
                ha="center", va="center", fontsize=boy)
    ax.add_patch(Rectangle((0, 0), W, H, fill=False, ec="#222", lw=2.4))
    for x in kan["odalar"]:                     # D-125: önü açık giriş nişinin ağzında gövde çizgisi yok (cephe duvarsız)
        if x["islev"] != "giris":
            continue
        for r in x["rects"]:
            for kn in _ham_kenarlar([r], W, H):    # kanonik çerçeve: alt = ön
                (a0, b0), (a1, b1) = {"alt": ((r[0], H), (r[2], H)), "ust": ((r[0], 0), (r[2], 0)),
                                      "sol": ((0, r[1]), (0, r[3])), "sag": ((W, r[1]), (W, r[3]))}[kn]
                ax.plot([a0, a1], [b0, b1], color=renk["giris"], lw=3.4, solid_capstyle="butt")
    for p in kan["pencereler"]:
        oda = next((x for x in kan["odalar"] if _norm(x["ad"]) == _norm(p["oda"])), None)
        if not oda:
            continue
        r = _ic_cephe_parcasi(oda["rects"], p, W, H) or _cephe_parcasi(oda["rects"], p["cephe"], W, H)
        if r:
            (a0, b0), (a1, b1) = r
            ax.plot([a0, a1], [b0, b1], color="#1f6fb2", lw=4, solid_capstyle="butt")
    for k in kan.get("kubbeler") or []:         # BK-173: kubbenin dış çizgisi (taban 251, dışarı 58,61)
        oda = next((x for x in kan["odalar"] if _norm(x["ad"]) == _norm(k["oda"])), None)
        r = _cephe_parcasi(oda["rects"], k["cephe"], W, H) if oda else None
        if not r:
            continue
        boyuna = k["cephe"] in ("on", "arka")
        m = k.get("konum", (r[0][0] + r[1][0]) / 2 if boyuna else (r[0][1] + r[1][1]) / 2)
        y, c = KUBBE["taban_cm"] / 2, KUBBE["cikma_cm"]
        uc = [(m - y, 0), (m - y + c, c), (m + y - c, c), (m + y, 0)]
        nokta = [{"on": (t, H + d), "arka": (t, -d), "sol": (-d, t), "sag": (W + d, t)}[k["cephe"]] for t, d in uc]
        ax.add_patch(Cokgen(nokta, closed=True, fc=renk.get(oda["islev"], "#f7f7f7"), ec="#222", lw=2.0))
        mx, my = sum(p[0] for p in nokta) / 4, sum(p[1] for p in nokta) / 4
        ax.text(mx, my, "KUBBE", ha="center", va="center", fontsize=6.5, rotation=0 if boyuna else 90)
    giris = next((k for k in kan["kapilar"] if k["dis"] and k.get("cephe")), None)
    if giris:
        ad = giris.get("nis")                  # D-125: ok nişin ağzına
        adlar = [_norm(ad)] if ad else [_norm(a) for a in giris["arasinda"]]
        oda = next((x for x in kan["odalar"] if _norm(x["ad"]) in adlar), None)
        r = _cephe_parcasi(oda["rects"], giris["cephe"], W, H) if oda else None
        if r:
            (a0, b0), (a1, b1) = r
            mx, my = (a0 + a1) / 2, (b0 + b1) / 2
            dx, dy = {"on": (0, 1), "arka": (0, -1), "sol": (-1, 0), "sag": (1, 0)}[giris["cephe"]]
            ax.annotate("GİRİŞ", xy=(mx, my), xytext=(mx + dx * 45, my + dy * 45), ha="center", va="center", fontsize=7,
                        arrowprops={"arrowstyle": "->", "lw": 1.2})
    ax.text(W / 2, min(ys) - 40, f"{_tr(W / 100)} m", ha="center", va="bottom", fontsize=8)
    ax.text(max(xs) + 40, H / 2, f"{_tr(H / 100)} m", ha="left", va="center", fontsize=8, rotation=90)
    ax.text(x0 + 10, y1 - 10, "Okuduğum yerleşim (ön cephe altta) · plan değildir", ha="left", va="bottom", fontsize=6.5, color="#666")
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(hedef, dpi=130, facecolor="white", metadata={"Software": None})
    plt.close(fig)
    return hedef


def _sar(ad: str, en_cm: float, boy: float) -> str:
    """Oda adı dar odada iki satıra bölünür (yazı odadan taşmasın)."""
    sigan = max(4, int(en_cm / (boy * 2.2)))
    if len(ad) <= sigan or " " not in ad:
        return ad
    p = ad.split(" ")
    return " ".join(p[:len(p) // 2]) + "\n" + " ".join(p[len(p) // 2:])


def _ic_cephe_parcasi(rects: list[list[float]], p: dict, W: float, H: float):
    """BK-173: okunan yeri odanın verandaya bakan iç duvarına düşen pencerenin parçası (63 m²: salonun veranda penceresi görselde kubbenin
    üstüne çiziliyordu). Pencere gövdenin dış kenarındaysa None (bugünkü yer: duvarın ortası)."""
    c, cephe = p.get("konum"), p["cephe"]
    if c is None:
        return None
    i, k, buyuk = {"sol": (1, 0, False), "sag": (1, 2, True), "arka": (0, 1, False), "on": (0, 3, True)}[cephe]
    kenarlar = [r[k] for r in rects if r[i] - 1e-6 <= c <= r[i + 2] + 1e-6]
    if not kenarlar:
        return None
    hat = max(kenarlar) if buyuk else min(kenarlar)
    if abs(hat - {"sol": 0.0, "arka": 0.0, "sag": W, "on": H}[cephe]) < 15:
        return None
    return ((hat, c - 60), (hat, c + 60)) if i == 1 else ((c - 60, hat), (c + 60, hat))


def _cephe_parcasi(rects: list[list[float]], cephe: str, W: float, H: float):
    """Odanın verilen dış cepheye değen kenar parçasının ortadaki 1,2 m'si (görselde pencere ya da kapı yeri); değmiyorsa None."""
    for r in rects:
        if cephe == "on" and abs(r[3] - H) < 15:
            m = (r[0] + r[2]) / 2; return (m - 60, H), (m + 60, H)
        if cephe == "arka" and r[1] < 15:
            m = (r[0] + r[2]) / 2; return (m - 60, 0), (m + 60, 0)
        if cephe == "sol" and r[0] < 15:
            m = (r[1] + r[3]) / 2; return (0, m - 60), (0, m + 60)
        if cephe == "sag" and abs(r[2] - W) < 15:
            m = (r[1] + r[3]) / 2; return (W, m - 60), (W, m + 60)
    return None
