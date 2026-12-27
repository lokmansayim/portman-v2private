"""Kural katmanı: Talep (LLM çıktısı) + konuşma durumu + bayi kaydı → Karar.

Burada LLM yok. Her karar deterministik ve gerekçeli. Geometri motoru ayrı (İş Emri'ni o çizer).
"""
from __future__ import annotations
import json, math, re, time
from pathlib import Path

from .sema import Talep, Karar, Musteri, Varyant
from .katalog import Katalog
from .konusma import Konusma, MAX_REVIZYON, MAX_SORU, ESKI_TASLAK_SN, _tekillestir
from . import varyant
from . import secenek as SC
from . import numara                     # BK-08 madde 9: gerekçedeki serbest metin maskelenir
from . import celik                      # İE-08: çelik aday zarfı, D-09 antet bilgisi
from . import celik_okuma as CO          # İE-08 PR-2b: çelik revizyonunda bayinin sözünden pencere / çatı / dış 140 okuması (K18)
from . import ozellik_sozu as OZS          # İE-50: "iç duvarlar 100 olsun" sözü
from . import form_ozellik               # İE-20 PR-6: prefabrik talep formundaki standart dışı seçimler İş Emri'ne
from . import yarim_pano as YP            # İE-39 (D-90): havuz evinde dış duvar yarım pano kayar
from . import yarim_pano_okuma as YPO     # İE-39 PR-2: bayinin "sağa yarım pano uzat" sözü (K18; ayar `yarim_pano.acik`)
from . import soru_cevap as SCV          # İE-50: bayinin sorusuna planın kendisinden cevap, "başka ev göster" sözleri
from . import cati_cevabi as CC          # İE-42 (17 Kasım 2026): çatı setine cevabı LLM okur (havuzdan örnekle), kod karar verir

MOD = 125.5
ROOT = Path(__file__).resolve().parent.parent
BAYI_JSON = Path(__file__).resolve().parent / "veri" / "bayiler.json"
# Onaylı örnek şablonlar: (grid nx, ny, oda programı) → İş Emri dosyası
GRID_SABLON = {(6.0, 8.0, "2+1"): "ALTIN_2plus1_6x8.json", (6.0, 8.5, "2+1"): "YAN_VERANDALI_2plus1_6x8p5.json",
               (6.0, 6.0, "2+1"): "P6001_2plus1_6x6.json"}
YONLENDIRME = "Bu konuyu Lokman Bey'e iletiyorum; en kısa sürede dönüş yapılacak."
# bayi deneyimi tur 1 (28 Kasım 2026, S07, S08): prefabrik planda yönlendirilen isteğin ardından yazıyla hemen yapılabilen iş söylenir
PREFABRIK_YAPILABILEN = "Pencere ölçüsünü yazıyla hemen değiştirebilirim (örn. \"mutfak penceresi 120x120 olsun\")."
# BK-28 (pano 196): bayiye giden örnek talepler. İkisi de canlıdaki modellerle seçenek setine gider (hedef: testler/bayi_metinleri/);
# eski "7x4 m, 2+1, ön verandalı" örneği hazır plana gitmiyordu (yönlendirme).
ORNEK_PREFABRIK = "Tek kat prefabrik, 2+1, 85 m²"
ORNEK_CELIK = "Tek kat çelik, 2+1, 88 m²"
ORNEK_METNI = f"\"{ORNEK_PREFABRIK}\" veya \"{ORNEK_CELIK}\""
ESKI_TASLAK_SORUSU = "yeni_mi_degisiklik"      # D-01
ESKI_TASLAK_EN_COK = 3                         # cevapsız kalırsa en çok bu kadar sorulur, sonra insana devredilir
ESKI_SORU_SN = 24 * 3600                       # D-01 sorusu bu süreden sonra cevaplanırsa yok sayılır, mesaj normal işlenir
_ODA_PROGRAMI = re.compile(r"\d\s*\+\s*\d")    # "2+1", "3 + 1": set numarası değil (İE-25)


def bayileri_yukle() -> dict:
    """Bayi kaydı. Hosting'de PORTMAN_NUMARALAR_JSON (panelin numaralar.json'u: {numara: {ad, ...}}) esas alınır;
    yoksa test kaydı veri/bayiler.json."""
    import os
    yol = os.environ.get("PORTMAN_NUMARALAR_JSON")
    if yol and Path(yol).exists():
        ham = json.loads(Path(yol).read_text(encoding="utf-8"))
        out = {}
        for numara, v in (ham.items() if isinstance(ham, dict) else []):
            if not isinstance(v, dict):
                continue
            ad = str(v.get("ad") or v.get("isim") or numara)
            out[str(numara)] = {"kod": str(v.get("kod") or numara[-4:]), "ad": ad, "firma": str(v.get("firma") or ""),
                                "rol": "patron" if ad.strip().lower() == "patron" else "bayi"}
        return out
    return json.loads(BAYI_JSON.read_text(encoding="utf-8")) if BAYI_JSON.exists() else {}


def _form_izi(k: Konusma, t: Talep, metin: str = "") -> None:
    """İE-20 PR-6: prefabrik talep formundan gelen talebin izi taslakta. Form mesajında (`k.prefabrik_formu`; `kanal/worker` yazar):
    `form = "prefabrik"` (formdaki seçimler İş Emri'ne işlenir, `form_ozellik`), öncelik taslağa yazılır (sohbette sorulmaz; plan başka
    bir mesajda çıksa da), ölçü "formdan" diye işaretlenir (pano + m² birlikte: hazır planlar m²'ye göre). Sonraki bir mesajda bayi
    ölçüyü sohbette yazarsa ölçü izi kalkar; plan henüz çıkmadıysa formun hesapladığı öteki değer de düşer: bayinin son sözü bugünkü
    yoldan okunur (pano ya da dış ölçü yazdıysa m², m² yazdıysa pano).
    İE-20 PR-9 (D-93): çelik talep formunun mesajında (`k.celik_formu`) `form = "celik"`; öncelik taslağa yazılır (çelikte öncelik
    sohbette sorulmaz; formda seçilen bütçe ya da yaşam alanı seti sıralar), dış duvar 140 mm karkas seçimi `form_dis140` olarak durur
    (`_celik_is_emri_uret` ilk planda çizime işler). Çelikte ölçü yuvarlanmaz: ölçü izi yok.
    İE-20 PR-11 (D-97): formda seçilen ve genel motorun hesapladığı çatı kaplaması `form_kaplama` olarak durur; ilk planda tanıma yazılır
    (pafta tablosu ve yükleme listesi o kaplamayla çıkar)."""
    ts = k.d["taslak"]
    cf = getattr(k, "celik_formu", None)
    k.celik_formu = None                          # yalnız bu mesaj için
    if cf is None and ts.get("form_kaplama_once") and ts.get("form_kaplama"):
        # Formdan önce yazılmış kaplama sözü formdan sonra yeniden yazıldı: artık son sözdür. Yalnız bayinin bu mesajındaki cümle bir
        # çatı malzemesi anıyorsa (K18: LLM'in bağlamdan yinelediği satır bayinin sözü değildir).
        # LLM cümleyi yeniden yazmasa da (söz taslakta zaten durur) bayinin metni aynı malzemeyi anıyorsa işaret kalkar (hakem, 4. tur).
        bu = {f"{a}: {v}" for a, v in (t.bina_ozellikleri or {}).items()} | set(t.ozel_istekler or [])
        anilan = _kap_oteki_malzemeler(metin, ts["form_kaplama"], baglam=_kaplama_istegi_mi(metin))
        if anilan:
            ts["form_kaplama_once"] = [x for x in ts["form_kaplama_once"]
                                       if not (x in bu or anilan & _kap_oteki_malzemeler(x, ts["form_kaplama"]))]
            if not ts["form_kaplama_once"]:
                ts.pop("form_kaplama_once")
    if cf is not None:
        ts["form"] = "celik"
        ts.pop("olcu_formdan", None)
        ts.pop("yazilan_kaplama", None)           # D-106: formdan önce yazılmış kaplama sözü son söz değildir (son söz form)
        if cf.get("oncelik"):
            ts["oncelik"] = cf["oncelik"]
        if cf.get("dis140"):
            ts["form_dis140"] = True
        else:
            ts.pop("form_dis140", None)
        if cf.get("kaplama"):                     # İE-20 PR-11 (D-97): çizime işlenen çatı kaplaması (kural kitabının anahtarı)
            ts["form_kaplama"] = cf["kaplama"]
            ts["form_kaplama_yazi"] = (t.bina_ozellikleri or {}).get(_KAPLAMA_SATIRI)   # formun özellik satırına yazdığı değer
            # Formdan önce sohbette yazılmış başka kaplama (taslaktan doldurulan formda taslak durur): son söz formdur. O sözler silinmez
            # (içinde başka bilgi olabilir: "kiremit, çift kat yalıtım"), "formdan önce" diye işaretlenir: ilk planda form seçimini
            # durdurmaz, özel istekte kalır. Formun bu cevapta yazdığı satırlar ve notu aynı mesajdır: işaretlenmez.
            bu = {f"{a}: {v}" for a, v in (t.bina_ozellikleri or {}).items()} | set(t.ozel_istekler or [])
            once = [x for x in _kaplama_sozleri(ts, cf["kaplama"], hepsi=True)[1] if x not in bu]
            ts["form_kaplama_once"] = once
            if not once:
                ts.pop("form_kaplama_once")
        else:
            ts.pop("form_kaplama", None); ts.pop("form_kaplama_yazi", None); ts.pop("form_kaplama_once", None)
        # Form yeniden geldiyse (aynı taslak) formun yazdığı satırlarda son form geçerli: bu cevapta olmayan satırın eski değeri kalkar
        # (`Konusma.birlestir` özellikleri üst üste ekler; standarda dönen seçim eski standart dışı değeri plana taşımasın).
        bo, bu = ts.get("bina_ozellikleri"), t.bina_ozellikleri or {}
        if isinstance(bo, dict):
            for a in cf.get("anahtarlar") or ():
                if a in bo and not bu.get(a):
                    del bo[a]
            if not bo:
                ts.pop("bina_ozellikleri", None)
        return
    form = getattr(k, "prefabrik_formu", None)
    k.prefabrik_formu = None                      # yalnız bu mesaj için (aynı konuşma nesnesi sonraki mesajda da kullanılırsa kalmasın)
    if form is not None:
        ts["form"] = "prefabrik"
        ts.pop("form_dis140", None)
        ts.pop("form_kaplama", None); ts.pop("form_kaplama_yazi", None); ts.pop("form_kaplama_once", None)
        ts.pop("yazilan_kaplama", None)
        ts["olcu_formdan"] = True
        if form.get("oncelik"):
            ts["oncelik"] = form["oncelik"]
        return
    if not ts.get("olcu_formdan"):
        return
    yeni_pano = t.pano is not None
    yeni_olcu = t.dis_olcu is not None and bool(t.dis_olcu.en_m or t.dis_olcu.boy_m)
    if not (yeni_pano or yeni_olcu or t.alan_m2 is not None):
        return
    ts.pop("olcu_formdan", None)
    if (k.d.get("son_is_emri") or {}).get("is_emri_no"):
        return                                    # plan çıktıktan sonra taslağa dokunulmaz (revizyon bugünkü yoldan)
    if not yeni_pano:
        ts.pop("pano", None)
    if (yeni_pano or yeni_olcu) and t.alan_m2 is None:
        ts.pop("alan_m2", None)


def pano_sayisi(metre: float, kose_cm: float) -> float:
    """Metre → pano adedi (0,5 adım). kose_cm: o kenardaki toplam köşe payı (20 kısa / 10 uzun)."""
    return round(max(1.0, (metre * 100 - kose_cm) / MOD) * 2) / 2


def dis_olcu_cm(nx: float, ny: float) -> tuple[float, float]:
    return MOD * nx + 20, MOD * ny + 10


def fmt_m(cm: float) -> str:
    return f"{cm / 100:.2f}".replace(".", ",") + " m"


def karar_ver(talep: Talep, k: Konusma, bayi: dict | None, katalog: Katalog, metin: str | None = None) -> Karar:
    """metin: bayinin kendi mesajı (ham). Kurallar "bayi ne dedi" sorusunu LLM'in özetinden değil bu metinden okur.
    Kural katmanı bu mesajın yerine bekletilen bir mesajı işlediyse (D-01), o talep Karar.kullanilan_talep'te döner."""
    k.kullanilan_talep, k.bekleyen_not = None, ""
    k.son_llm = None                                # İE-08 A4: bu mesajın LLM ipuçları (yalnız bu çağrıda; `_karar_ver` doldurur)
    k.rev0 = int(k.d.get("revizyon") or 0)          # G-2: _bitir, plan üretmeyen turda sayacı buna geri alır
    k.bu_mesaj_mahalleri, k.pencere_hicbiri = set(), False   # BK-29 PR-2: bu mesajın pencere satırlarının odaları; "Hangi pencere?" → hiçbiri
    k.degismedi_notu = ""                           # D-86: aynı değişiklik yeniden istendi ("YATAK ODASI 1 penceresi zaten 100x140")
    k.cati_secimi, k.cati_metni, k.cati_adi = None, "", ""          # İE-42 (D-94): onaydan sonraki çatı setinde bu mesajın seçimi ve plan metninin başı
    k.cati_adimi_secimi, k.cati_adimi_metni = None, None      # İE-42 (hakem tur 1, bulgu 6, 8): onaydan sonraki çatı setinde bu mesajın seçimi
    k.cati_sorusu_notu = ""                         # İE-42: "Hangi çatı olsun?" sorusunda aynı mesajın uygulanmayan isteği
    k.cati_cevabi_llm = talep.cati_cevabi           # İE-42 (20 Kasım 2026): onaydan önceki prefabrik çatı setinde LLM'in okuması
    k.cati_ek, k.cati_icerik, k.cati_on_not = False, [], ""   # İE-42 (hakem tur 2, 3): çatıyla aynı mesajdaki istek cümleleri; cevabın başı
    k.degismedi_tam = False                         # İE-42 (hakem tur 3, 4): bu mesajın her istek cümlesi D-86 notunda (planda zaten var)
    k.cati_fiyat_sorusu = False                     # İE-42 (hakem tur 4, D-E): çatı setinde seçimle birlikte fiyat, süre ya da teslim sorusu
    k.fiyat_notu = False                            # bayi deneyimi tur 1 (S02): fiyat sorusuyla gelen talep; cevabın sonunda fiyat cümlesi
    k.pencere_tamam = ""                            # İE-50: "salonda 2 pencere olsun" ve odada zaten 2 pencere var
    k.onceki_plan_cevabi = ""                       # İE-50: "önceki plan duruyor mu" sorusunun cevabı
    k.toplu_soz = None                              # İE-50: "pencereleri 120x140 yapalım banyo hariç": satırların okunacağı söz
    k.mutfak_salonda = ""                           # İE-50: "mutfak penceresi" açık mutfaklı planda salonun penceresi sayıldı
    k.oda_yonu: list[str] = []
    k.yapilamayan, k.istek_sozleri = [], []         # İE-50: çizime işlenemeyen istekler ve talebin özel istekleri (akış durmaz, not edilir)
    if getattr(k, "istek_notu", False) and (re.search(r"pencere|\bcam(?:\b|[ıi]|lar)", metin or "", re.I) or k.d.get("son_soru_alani") in PENCERE_SORULARI):
        metin = _metre_olcusu(_olcu_yazimi(metin))
        if any(v.tur.startswith("pencere") for v in talep.varyantlar):       # LLM bayinin sözünü aynen kopyalar: "banyo penceresi 60 80 olsun"
            talep = talep.model_copy(update={"varyantlar": [v.model_copy(update={"aciklama": _metre_olcusu(_olcu_yazimi(v.aciklama))}) if v.tur.startswith("pencere") else v
                                                            for v in talep.varyantlar]})
    if getattr(k, "istek_notu", False):
        metin = _BIR_DE.sub(r"\1, ", metin or "")
        metin, talep = _onceki_plan_sorusu(k, talep, _birakilan_cumle(k, metin))
        if _acik_plan_var(k) and not talep.pencereler and (dilek := _yapsak_dilegi(metin)):
            # "çatıyı kırmızı kiremit görünümlü yapsak nasıl durur" (canlı, 27 Aralık 2026 05:31): görünüş sorusu biçiminde istek; bot o resmi gönderemez
            metin = _YAPSAK.sub(lambda m: "olsun" if CO.norm(m.group(1)) in ("olsa", "yapilsa") else "yapalım", metin, count=1)
            talep = talep.model_copy(update={"niyet": "revizyon", "varyantlar": [Varyant(tur="diger", aciklama=dilek)], "bina_ozellikleri": {}, "ozel_istekler": []})
            k.not_dus("kural", "“yapsak nasıl durur”: istek sayıldı")
    talep = _musteri_adi_sozu(k, _yeni_is_sozu(k, talep, metin), metin)
    talep, sozden = _ozellik_sozunu_isle(k, _baca_dilegi(k, talep, metin), metin)
    talep = _dusen_pencere_sozu(k, _pencere_ekle_sozu(k, _cam_sozu(k, talep, metin), metin), metin)
    k.bu_talep = talep
    d0 = json.loads(json.dumps(k.d))                # BK-29 (pano 200): geri çevrilen istek açık planı kapatmaz; konuşma buna döner
    if k.onceki_plan_cevabi and not metin.strip(" .,;!?"):
        karar = _bitir(k, Karar(eylem="cevapla", gerekce="önceki plan duruyor", mesaj=k.onceki_plan_cevabi + " Açmak için \"Planlarım\" yazın ve listeden seçin."))
        k.onceki_plan_cevabi = ""
    else:
        karar = _karar_ver(talep, k, bayi, katalog, metin)
    karar = _ilk_mesaj_onu(d0, karar, metin)
    secim, ca0 = k.cati_adimi_secimi, d0.get("cati_adimi") or {}
    if secim and ca0 and karar.eylem != "is_emri" and karar.gerekce != PLAN_ONAYI and not _cati_soruyla_bekler(k, karar, secim):
        # İE-42 (hakem tur 1, bulgu 6): çatı seçildi ama aynı mesajdaki istek plan çizdirmedi. Evin çatısı + bu mesajın her istek cümlesi
        # planda zaten var (her cümle bayinin yazdığı bir D-86 notuyla tümüyle açıklanır; hakem tur 3, 4): r01 onaylanır. Öteki sonuç
        # (yönlendirme, okunamayan istek sorusu, Motor'un uygulamadığı istek; hakem tur 2, Y1): plan değişmez, set açık kalır, çatı seçimi
        # kaydedilmez ve bayiye yazılır (seçim ve istek sessizce düşmez, onaylanmamış çatı "seçildi" sayılmaz).
        if karar.gerekce == PLAN_DEGISMEDI and str(secim).upper() == str(ca0.get("kod") or "").upper() \
                and k.degismedi_notu and k.degismedi_tam:
            karar = _cati_degismedi_onayi(k, d0, katalog, secim)
        else:
            if karar.eylem not in ("yonlendir", "cevapla"):
                karar = Karar(eylem="cevapla", gerekce=f"çatı seçimi kaydedilmedi: {karar.gerekce}", mesaj=karar.mesaj)
            _plani_acik_tut(k, d0, karar, cati_secimi=secim)
    elif karar.eylem == "yonlendir" or karar.gerekce == PLAN_DEGISMEDI:
        _plani_acik_tut(k, d0, karar)
    if k.cati_on_not:                # İE-42 (hakem tur 2, O1): çatı seçimi talebin değişikliğiyle kaydedilmedi; bayiye yazılır
        karar.mesaj = k.cati_on_not + karar.mesaj
    elif ca0 and karar.gerekce != "iptal":
        # İE-42 (hakem tur 3): çatı seti açıkken konuşma başka bir eve ya da talebe geçti (başka model, yeni talep, başka müşteri: plan
        # kapandı ya da yeni plan r01). Set mesajı "Planınız onaylandı (r01)" demişti; onay çatı seçilmeden kaydedilmez, bayiye yazılır.
        no0, rev0 = ca0.get("is_emri_no"), int(ca0.get("rev") or 1)
        if no0 and (not (k.d.get("son_is_emri") or {}).get("is_emri_no") or (karar.eylem == "is_emri" and int(karar.revizyon or 0) <= 1)):
            karar.mesaj = f"Önceki planınızın ({no0} r{rev0:02d}) onayı kaydedilmedi; çatısı seçilmemişti. " + (karar.mesaj or "")
    if k.fiyat_notu and FIYAT_SORUSU_CEVABI not in (karar.mesaj or "") and "teklifle gelir" not in (karar.mesaj or ""):
        karar.mesaj = f"{(karar.mesaj or '').rstrip()} {FIYAT_SORUSU_CEVABI}".strip()   # bayi deneyimi tur 1 (S02): soru cevapsız kalmaz
    if k.cati_fiyat_sorusu and secim and FIYAT_SORUSU_CEVABI not in (karar.mesaj or ""):
        karar.mesaj = f"{(karar.mesaj or '').rstrip()} {FIYAT_SORUSU_CEVABI}".strip()   # hakem tur 4, D-E: soru cevapsız kalmaz
    if k.mutfak_salonda and karar.gerekce != PLAN_DEGISMEDI:
        karar.mesaj = k.mutfak_salonda + (karar.mesaj or "")
    _istek_notu(k, d0, karar, sozden, metin)
    _yan_soru(k, karar, metin, katalog)
    if k.kullanilan_talep is not None:
        karar.kullanilan_talep = k.kullanilan_talep.model_dump(mode="json")
    _onceki_plani_yaz(k, d0, karar, metin)
    if k.bekleyen_not:              # D-01: bekletilen mesaj işlenmeden düştüyse bayi bunu bu cevapta öğrenir
        karar.mesaj = k.bekleyen_not + karar.mesaj
    return karar


# ── İE-50 · yapılamayan istek akışı durdurmaz (Lokman, 26 Aralık 2026 20:34:42: "bayi yine en sona kadar gitsin") ─────────────────────────
# `k.istek_notu` (kanal/worker; standart adımı açıkken) kapalıysa bugünkü yol: yapılamayan istek insana devredilir.
ISTEK_NOTU = "Şu isteğinizi çizime işleyemedim, not aldım: {}. Lokman Bey bakacak."
ISTEK_NOTU_COK = "Şu isteklerinizi çizime işleyemedim, not aldım: {}. Lokman Bey bakacak."
ISTEK_NOTUMDA = "Bu isteğiniz notumda duruyor: {}. Lokman Bey bakacak."
TALEBE_YAZDIM = "Talebinize yazdım: {}."
MESAJ_ILETILDI = ("Mesajınızı Lokman Bey'e ilettim. Planınız ({no} r{rev:02d}) duruyor. Değişikliği oda ve ölçüyle yazın "
                  "(örn. \"mutfak penceresi 120x120 olsun\").")
SEVK_YAZDIM = "Sevk yerini talebinize yazdım: {}. Planınız ({no} r{rev:02d}) duruyor."
TALEPTE_VAR = "Talebinizde zaten yazılı: {}."
ONCE_EV = "Önce evi seçin: yukarıdaki planın düğmesine basın ya da kodunu yazın (örn. \"{}\")."
_BACA_SOZ = re.compile(r"\b(?:(?:salon|mutfa[kğ]|oturma odas[ıi]n|hol)[a-zçğıöşü]*\s+)?(?:soba|baca|şömine|somine|kuzine|klima|jenerat[öo]r|solar|foseptik|fosseptik|g[üu]ne[şs] (?:enerji|panel)|elektri(?:k|[ğg]i) g[üu]ne[şs])[a-zçğıöşü]*\b[^.,;!?\n]*", re.I)
# "yaşlı anne baba kalacak basamak olmasın" (canlı, 27 Aralık 2026 07:25 ve 07:27: iki kez yazıldı, plan geldi, istek anılmadı)
_ERISIM_SOZ = re.compile(r"\b(?:basamak|merdiven|e[şs]ik)[a-zçğıöşü]*\s+(?:hi[çc]\s+)?(?:olmas[ıi]n|istemiyor|istemez|olmayacak)[a-zçğıöşü]*|\b(?:tekerlekli sandalye|engelli|rampa|y[üu]r[üu]te[çc])[a-zçğıöşü]*\b[^.,;!?\n]*", re.I)


def _baca_dilegi(k: Konusma, t: Talep, metin: str | None) -> Talep:
    """"2 oda bi salon olsa yeter sobalı olacak baca ister" (canlı, 27 Aralık 2026 06:26: hiçbir yere yazılmadı): soba ve baca sözü okunmadıysa
    özel istek olur; plan gelince not diye yazılır. Soru cümlesi not edilmez."""
    if getattr(k, "istek_notu", False) and not _acik_plan_var(k) and t.niyet in ("yeni_talep", "diger") and not _soru_cumlesi(metin or "") and (e := _ERISIM_SOZ.search(metin or "")) \
            and not re.search(r"\b(?:basamak|merdiven|esik|tekerlekli|engelli|rampa|yurutec)", CO.norm(" ".join([*t.ozel_istekler, *(v.aciklama for v in t.varyantlar)]))):
        k.not_dus("kural", "ek istek bayinin sözünden (basamak, rampa, engelli)")
        t = t.model_copy(update={"ozel_istekler": [*t.ozel_istekler, e.group(0).strip()]})
    if not getattr(k, "istek_notu", False) or _acik_plan_var(k) or t.niyet in ("soru", "selam", "red") or not (m := _BACA_SOZ.search(metin or "")) \
            or re.match(r"\s*\?", (metin or "")[m.end():]) or re.search(r"\b(?:soba|baca|somine|kuzine|klima|jenerator|solar|foseptik|fosseptik|gunes)", CO.norm(" ".join([*t.ozel_istekler, *(v.aciklama for v in t.varyantlar), *map(str, (t.bina_ozellikleri or {}).values())]))):
        return t
    k.not_dus("kural", "ek istek bayinin sözünden (soba, baca, klima, güneş enerjisi)")
    return t.model_copy(update={"ozel_istekler": [*t.ozel_istekler, m.group(0).strip()]})


_CIZIME = ("Pano Yüksekliği", "İç Duvar")          # sohbette yazılınca planı değiştiren özellikler; ötekiler talebe yazılır (D-188)


def _ozellik_sozunu_isle(k: Konusma, t: Talep, metin: str | None) -> tuple[Talep, dict]:
    """Bayinin yazdığı özellik ("iç duvarlar 100 olsun") formun değeriyle talebe girer; LLM'in aynı söz için yazdığı satır düşer."""
    if not getattr(k, "istek_notu", False) or not (metin or "").strip() or getattr(k, "prefabrik_formu", None) or getattr(k, "celik_formu", None):
        return t, {}
    ts, ie = k.d.get("taslak") or {}, k.d.get("son_is_emri") or {}
    if "celik" in (t.yapi_turu, None if t.yapi_turu else ts.get("yapi_turu")) or (ie.get("yapi") or {}).get("sistem", "prefabrik") != "prefabrik" \
            or k.d.get("cati_adimi") or t.niyet == "selam" or (t.niyet == "soru" and not (_acik_plan_var(k) and _plan_dilegi(metin))):
        return t, {}
    bo, kalan = OZS.oku(metin)
    if not bo:
        return t, {}
    if bo.get(OZS.EK):                                          # önceki ek istekler durur
        onceki = str((ts.get("bina_ozellikleri") or {}).get(OZS.EK) or "")
        bo[OZS.EK] = "; ".join(dict.fromkeys([x for x in onceki.split("; ") if x] + bo[OZS.EK].split("; ")))
    llm = {a: v for a, v in (t.bina_ozellikleri or {}).items() if not (kalan == "" or OZS.oku(f"{a} {v}")[0])}
    degisen = {"bina_ozellikleri": {**llm, **bo}, "ozel_istekler": [] if kalan == "" else [x for x in t.ozel_istekler if not OZS.oku(x)[0]],
               "varyantlar": [v for v in t.varyantlar if v.tur not in ("diger", "cati_degistir", "yukseklik_degistir")
                              or not (kalan == "" or OZS.oku(v.aciklama)[0])]}
    if t.niyet == "diger" and _acik_plan_var(k):
        degisen["niyet"] = "revizyon"
    k.not_dus("kural", "özellik bayinin sözünden: " + ", ".join(OZS.yazi(bo)))
    return t.model_copy(update=degisen), bo


# "… ahşap görünüm yapın birde ebeveyn odası … büyütelim" (canlı, 27 Aralık 2026 02:56: ikinci istek düşüyordu): biten cümleden sonra gelen
# "bir de" yeni cümledir. "mutfağa bir de pencere ekle" bölünmez (öncesi fiil değil).
_BIR_DE = re.compile(r"(\b(?:olsun|olmas[ıi]n|olur|kals[ıi]n|yap(?:[ıi]n|al[ıi]m)|ekle(?:yin|yelim)?|kald[ıi]r(?:[ıi]n|al[ıi]m)|[çc][ıi]kar(?:[ıi]n|al[ıi]m)|de[ğg]i[şs]tir(?:in|elim)|"
                     r"b[üu]y[üu]t(?:[üu]n|elim)|k[üu][çc][üu]lt(?:[üu]n|elim)|koy(?:un|al[ıi]m)|gerek|laz[ıi]m|istiyor(?:um|uz|lar)?|istiyo|mus[ıiuü]n(?:uz)?|mis[ıi]n(?:iz)?)\??)"
                     r"[ ,]+(?:bir ?de|bi ?de|ayr[ıi]ca)\s+(?=\S+\s+\S)", re.I)


_OLCU_YAZIMI = (
    # "1,60 a 1,20", "1.60x1.20 m" → santimetre
    (re.compile(r"(?<![\d.,])([0-3])[.,](\d0|\d5)\s*(?:m\b|mt\b)?\s*(?:x|\*|×|['’]?\s*y?[ae]\b)\s*([0-3])[.,](\d0|\d5)(?![\d])(?:\s*(?:m|mt)\b)?", re.I),
     lambda m: f"{int(m.group(1)) * 100 + int(m.group(2))}x{int(m.group(3)) * 100 + int(m.group(4))}"),
    (re.compile(r"(?<![\d.,+])(\d{2,3})\s*(?:cm)?\s*['’]?\s*y?[ae]\s+(\d{2,3})(?:\s*cm\b)?(?![\d.,]|\s*(?:m2|m²|metre|lik|lık|luk|lük))", re.I), lambda m: f"{m.group(1)}x{m.group(2)}"),
    # "eni 120 boyu 140", "120 eninde 140 yüksekliğinde"
    (re.compile(r"\b(?:en[iı]?|geni[sş]li[gğ]i)\s+(\d{2,3})(?:\s*cm)?\s+(?:boy[uı]?|y[uü]ksekli[gğ]i)\s+(\d{2,3})(?:\s*cm\b)?", re.I), lambda m: f"{m.group(1)}x{m.group(2)}"),
    (re.compile(r"(?<![\d.,])(\d{2,3})(?:\s*cm)?\s+(?:en(?:inde)?|geni[sş]li[gğ]inde)\s+(\d{2,3})(?:\s*cm)?\s+(?:boy(?:unda)?|y[uü]ksekli[gğ]inde)\b", re.I), lambda m: f"{m.group(1)}x{m.group(2)}"),
    # "penceresi 60/80"
    (re.compile(r"(\bpencere\w*\s+)(\d{2,3})\s*[/-]\s*(\d{2,3})(?![\d.,]|\s*(?:m2|m²|metre|tane|adet))", re.I), lambda m: f"{m.group(1)}{m.group(2)}x{m.group(3)}"),
    # "penceresi 60 90 olsun"
    (re.compile(r"(\bpencere\w*\s+)(\d{2,3})\s+(\d{2,3})(?![\d.,]|\s*(?:m2|m²|metre|tane|adet))", re.I), lambda m: f"{m.group(1)}{m.group(2)}x{m.group(3)}"),
)


# "2 metreye 2 metre", "2 ye 2", "1,5 metreye 2 metre": yalnız pencere ölçüsü sorulmuşken ya da pencere cümlesinde (canlı, 27 Aralık 2026 05:03)
_METRE_OLCU = re.compile(r"(?<![\d.,+x])([1-3](?:[.,]\d{1,2})?|0[.,]\d{1,2})\s*(?:(?:m|mt|metre)(?:ye|ya|e|a)?\b\s*(?:x|×|\*)?|(?:x|×|\*)|['’ ]?\s*[yd]?[ea]\b)\s*([1-3](?:[.,]\d{1,2})?|0[.,]\d{1,2})(?![\d.,+x])(?:\s*(?:m|mt|metre)(?:lik)?\b)?(?!\s*(?:m2|m²|numara|nolu|\+|pencere|cam\b|oda|tane|adet))", re.I)


def _metre_olcusu(metin: str | None) -> str | None:
    cm = lambda x: int(round(float(x.replace(",", ".")) * 100))
    return _METRE_OLCU.sub(lambda m: f"{cm(m.group(1))}x{cm(m.group(2))}" if _pencere_olcusu_mu(f"{cm(m.group(1))}x{cm(m.group(2))}") else m.group(0), metin or "")


def _olcu_yazimi(metin: str | None) -> str | None:
    """Bayinin ölçü yazımı kuralların okuduğu biçime çevrilir: "160a 120", "1,60 a 1,20", "penceresi 60 90 olsun" (canlı, 27 Aralık 2026
    01:39 ve 01:57–01:59: aynı ölçü sorusu üst üste geliyordu)."""
    for rx, yeni in _OLCU_YAZIMI:
        metin = rx.sub(yeni, metin or "")
    return metin


_CAM_SOZU = re.compile(r"\b(?:cam cephe\w*|(?:komple|tamamen|full|ful|boydan\w*|hep|butun|tum) (?:\w+ )?cam\w*|cam duvar\w*|surgulu\w*|surme\w*|vasistas\w*|kepenk\w*|panjur\w*|"
                       r"fransiz balkon\w*|sineklik\w*|boydan boya|yerden tavana)\b")


def _cam_sozu(k: Konusma, t: Talep, metin: str | None) -> Talep:
    """"Ön tarafı komple cam olsun" (canlı, 27 Aralık 2026 02:08–02:10): çizimdeki pencere ölçülerinden biri değil; "hangi ölçü?" sorusu üç kez
    dönüyordu. Ölçü yazılmadıysa istek pencere değişikliği sayılmaz, not edilir. Çelikte cümleler ayrı okunur (`_celik_notu`)."""
    s = CO.norm(metin)
    if not getattr(k, "istek_notu", False) or not _acik_plan_var(k) or not _CAM_SOZU.search(s) or _olculer_metin(metin) \
            or ((k.d.get("son_is_emri") or {}).get("yapi") or {}).get("sistem", "prefabrik") != "prefabrik" or t.niyet not in ("revizyon", "diger", "yeni_talep"):
        return t
    olcusuz = [p for p in t.pencereler if not p.olcu and p.islem in (None, "degistir", "ekle")]
    varyantlar = [v for v in t.varyantlar if v.tur in ("pencere_degistir", "pencere_ekle") and not _olcu_bul(v.aciklama or "")]
    if not olcusuz and not varyantlar:
        return t
    soz = next((h.strip(" .,;!") for h in _cumleler(metin) if _CAM_SOZU.search(CO.norm(h))), (metin or "").strip(" .,;!"))
    k.not_dus("kural", "cam isteği pencere ölçüsü değil: not edildi")
    k.yapilamayan.append(soz)
    return t.model_copy(update={"niyet": "revizyon", "pencereler": [p for p in t.pencereler if p not in olcusuz], "varyantlar": [v for v in t.varyantlar if v not in varyantlar]})


_PENCERE_DAHA = re.compile(r"\b(?:pencere\w*|cam) daha\b|\b(?:daha|ek|ilave|fazladan|yeni) (?:bir |bi )?pencere\w*|\b(?:bir|bi|iki|uc|[1-4])(?: tane| adet)? pencere\w* (?:\w+ )?(?:koy\w*|ekle\w*|ac(?:alim|in|ilsin|sak)|konsun)\b")
_PENCERE_SAYISI = re.compile(r"\b(bir|iki|uc|dort|[1-6])(?: tane| adet)? pencere\w* (?:olsun|istiyor\w*|istiyo\w*|lazim|yeter\w*)\b")


def _pencere_ekle_sozu(k: Konusma, t: Talep, metin: str | None) -> Talep:
    """"Salona 2 pencere daha koyalım": var olan pencerenin ölçüsü değil, yeni pencere isteğidir; Motor pencere eklemez, istek not edilir. "salonda
    2 pencere olsun": odada o kadar pencere varsa plan zaten uyar."""
    s = CO.norm(metin)
    if not getattr(k, "istek_notu", False) or not _acik_plan_var(k) or k.d.get("son_soru_alani") in PENCERE_SORULARI or t.niyet not in ("revizyon", "diger", "yeni_talep") \
            or ((k.d.get("son_is_emri") or {}).get("yapi") or {}).get("sistem", "prefabrik") != "prefabrik":
        return t
    daha, sayi = _PENCERE_DAHA.search(s), _PENCERE_SAYISI.search(s)
    if not daha and not sayi:
        return t
    if not daha:
        ie = k.d["son_is_emri"]
        odalar = _pencereli_odalar(k, ie, metin)
        n = {"bir": 1, "iki": 2, "uc": 3, "dort": 4}.get(sayi.group(1)) or int(sayi.group(1))
        if len(odalar) == 1 and len(_oda_pencereleri(ie, odalar[0])) == n and not _olculer_metin(metin):
            k.pencere_tamam = f"{odalar[0]} odasında {n} pencere var; planınız buna uyuyor. Ölçü değişecekse yeni ölçüyü yazın (örn. \"salon penceresi 120x180 olsun\")."
            return t
        if len(odalar) != 1 or len(_oda_pencereleri(ie, odalar[0])) >= n or _olculer_metin(metin):
            return t
    rx = _PENCERE_DAHA if daha else _PENCERE_SAYISI
    soz = next((h.strip(" .,;!") for h in _cumleler(metin) if rx.search(CO.norm(h))), (metin or "").strip(" .,;!"))
    k.not_dus("kural", "yeni pencere isteği: not edildi")
    k.yapilamayan.append(soz)
    return t.model_copy(update={"niyet": "revizyon", "pencereler": [], "varyantlar": [v for v in t.varyantlar if not v.tur.startswith("pencere") and CO.norm(soz) not in CO.norm(v.aciklama or "") and CO.norm(v.aciklama or "") not in CO.norm(soz)]})


def _pencere_olculu(h: str) -> bool:
    """"salonun önündekini 200x120 yap": "pencere" yazmıyor, ölçü pencere ölçüsü (oda ölçüsü 2 metreden küçük olmaz)."""
    olc = _olculer_metin(h)
    if len(olc) != 1 or re.search(r"\b(?:kapi\w*|duvar\w*|veranda\w*|teras\w*|balkon\w*|dolap\w*|metre\w*|m2|cumba\w*)\b", CO.norm(h)):
        return False
    en, yuk = map(int, str(next(iter(olc))).split("x"))
    return 40 <= en <= 300 and 40 <= yuk <= 220 and min(en, yuk) < 200


def _dusen_pencere_sozu(k: Konusma, t: Talep, metin: str | None) -> Talep:
    """"girişi öne alsın …, bir de wc penceresi biraz büyüsün" (canlı, 27 Aralık 2026 05:48): LLM yalnız ilk isteği yazdı, pencere sessizce
    düştü. "wc penceresini diyorum büyüsün 60x60 yeterli": LLM hiçbir alana yazmadı. Odası ve değişikliği belli pencere cümlesi isteğe eklenir."""
    if not getattr(k, "istek_notu", False) or not _acik_plan_var(k) or k.d.get("son_soru_alani") in PENCERE_SORULARI or t.niyet not in ("revizyon", "diger", "yeni_talep") \
            or t.pencereler or t.katalog_kodu or t.oda_programi or k.yapilamayan or k.pencere_tamam or any(v.tur.startswith("pencere") for v in t.varyantlar) \
            or ((k.d.get("son_is_emri") or {}).get("yapi") or {}).get("sistem", "prefabrik") != "prefabrik":
        return t
    for h in [p.strip(" .,;!") for c in _cumleler(metin) for p in re.split(r",\s+|\s+(?:ama|fakat|bir de|bide|birde|bi de)\s+", c)]:
        s = CO.norm(h)
        if not (re.search(r"\bpencere\w*|\bcam(?:i|ini|in|lar\w*)?\b", s) or _pencere_olculu(h)) or _soru_cumlesi(h) or re.search(r"\b(?:olmasin|istemi\w*|gerek yok|kalsin|degis?mesin|kaldir\w*|tasi\w*|haric)\b", s) \
                or any(_soz_ayni(h, v.aciklama or "") for v in t.varyantlar):
            continue
        if len(_pencereli_odalar(k, k.d["son_is_emri"], h)) != 1 or not (_BUYUT.search(s) or _KUCULT.search(s) or _olculer_metin(h) and re.search(r"\b(?:ol\w*|yap\w*|yeter\w*|iyi\w*|degis\w*)\b", s)):
            continue
        k.not_dus("kural", "LLM'in yazmadığı pencere cümlesi isteğe eklendi")
        return t.model_copy(update={"niyet": "revizyon", "varyantlar": [*(v for v in t.varyantlar if CO.norm(v.aciklama or "") not in s or not v.aciklama), Varyant(tur="pencere_degistir", aciklama=h)]})
    return t


def _birakilan_cumle(k: Konusma, metin: str) -> str:
    """"neyse böyle bırak verandayı. iki evi aynı kamyona sığdırabilir misiniz" (canlı, 27 Aralık 2026 06:23): vazgeçilen değişikliğin cümlesi
    istek de soru da değildir; sorunun konusunu ("veranda") değiştirmesin diye okunmaz. Bot bir şey sorduysa söz onun cevabıdır, kalır."""
    cumleler = _cumleler(metin)
    if len(cumleler) < 2 or not _acik_plan_var(k) or k.d.get("yapilamayan") or k.d.get("son_soru_alani") in PENCERE_SORULARI or k.d.get("cati_adimi") or k.d.get("standart_adimi"):
        return metin
    kalan = [c for c in cumleler if not re.search(r"\b(?:(?:boyle|oyle|birak\w*|kalsin|bosver\w*|bos ver\w*|vazgectim|vazgectik)\b.*){1,2}", CO.norm(c)) or not re.match(r"(?:neyse|tamam|peki|iyi|yok|bosver|bos ver|vazgec)\b", CO.norm(c))]
    return " ".join(kalan) if kalan and len(kalan) < len(cumleler) and any(_soru_cumlesi(c) for c in kalan) else metin


_ONCEKI_PLAN_SORU = re.compile(r"\b(?:onceki|eski|ilk|oteki|diger|az onceki|demin\w*)\b(?: \S+){0,2} plan\w*(?: \S+){0,2} (?:dur\w*|kayitli\w*|silin\w*|gitti\w*|kaybol\w*|nerede\w*|nerde\w*|kaldi\w*|iptal (?:ol\w*|mi))")
_ONCEKI_PLAN_AC = re.compile(r"\b(?:onceki|eski|ilk|oteki|diger|az onceki|demin\w*)\b(?: \S+){0,2} (?:plan\w*|ev(?:i|e|in|imiz\w*)?)(?: \S+){0,2} (?:ac\w*|don\w*|getir\w*|goster\w*|gonder\w*|bak\w*)")
_YANINA_EV = re.compile(r"\b(?:bir de|bi de|bide|ayrica|yanina|ikinci|misafir|bahceye|arkaya)\b|\bde (?:isti\w*|lazim|var mi)\b")


def _onceki_plan_sorusu(k: Konusma, t: Talep, metin: str) -> tuple[str, Talep]:
    """"39 u ver bi de önceki 2+1 plan duruyo değil mi" (canlı, 27 Aralık 2026 06:14: aynı kartlar yeniden gitti): önceki planı soran cümle
    cevaplanır, mesajın kalanı işlenir. Dönen (kalan mesaj, talep). Önceki plan yoksa ya da mesaj onu sormuyorsa aynen."""
    onceki = k.d.get("onceki_plan") or {}
    if not onceki.get("no") or k.d.get("cati_adimi") or k.d.get("standart_adimi"):
        return metin, t
    parcalar = [p for p in re.split(r"[.!?;,\n]+|\s+(?:bir de|bi de|bide)\s+", metin or "") if p.strip()]
    degisti = int((k.d.get("son_is_emri") or {}).get("revizyon") or 1) > 1 and _acik_plan_var(k)      # "önceki plana dönelim": açık planın önceki revizyonu
    soran = [p for p in parcalar if _ONCEKI_PLAN_SORU.search(CO.norm(p)) or (not degisti and _ONCEKI_PLAN_AC.search(CO.norm(p)))]
    if not soran:
        return metin, t
    kalan = ", ".join(p.strip() for p in parcalar if p not in soran)
    k.onceki_plan_cevabi = f"Önceki planınız ({onceki['no']} r{int(onceki.get('rev') or 1):02d}) duruyor."
    k.not_dus("kural", "önceki plan sorusu cevaplandı")
    if t.oda_programi and t.oda_programi not in kalan.replace(" ", ""):
        t = t.model_copy(update={"oda_programi": None})
    return kalan, t


def _onceki_plani_yaz(k: Konusma, d0: dict, karar: Karar, metin: str | None) -> None:
    """Yeni talep açık planı kapatınca önceki planın numarası konuşmada durur. Bayi ikinci bir ev istediyse ("yanına bir de 1+1") ilk planının
    durduğu söylenir (canlı, 27 Aralık 2026 06:12)."""
    if not getattr(k, "istek_notu", False):
        return
    eski, yeni = d0.get("son_is_emri") or {}, k.d.get("son_is_emri") or {}
    if eski.get("is_emri_no") and eski["is_emri_no"] != yeni.get("is_emri_no") and d0.get("asama") in ACIK_PLAN_ASAMALARI:
        k.d["onceki_plan"] = {"no": eski["is_emri_no"], "rev": int(eski.get("revizyon") or 1)}
        if karar.eylem in ("secenek", "sor", "is_emri") and _YANINA_EV.search(CO.norm(metin)) and not _iptal_sozu(metin):
            k.onceki_plan_cevabi = f"Önceki planınız ({eski['is_emri_no']} r{int(eski.get('revizyon') or 1):02d}) \"Planlarım\" listesinde duruyor."
        k.kaydet()
    elif d0.get("onceki_plan") and not k.d.get("onceki_plan"):
        k.d["onceki_plan"] = d0["onceki_plan"]; k.kaydet()
    if k.onceki_plan_cevabi:
        karar.mesaj = f"{k.onceki_plan_cevabi} {karar.mesaj or ''}".strip()


_YENI_MUSTERI = re.compile(r"\b(?:bi|bir|baska|yeni|oteki|diger) (?:bir |bi )?musteri(?:m|miz)?(?: daha)? (?:var|geldi|ariyor|istiyor|aradi|sordu|cikti)\w*\b"
                           r"|\b(?:yeni|baska) (?:bir |bi )?musteri\w*\b")


_EV_ARIYOR = re.compile(r"\b(?:ev|evi|evler\w*|plan|proje|model\w*|yapi|ofis|bina|konut|dukkan|depo)\b(?: \w+){0,4} (?:laz\w*|isti\w*|iste\w*|bak\w*|ariyo\w*|var|gerek\w*|yap\w*|ciz\w*|goster\w*|hazirla\w*)\b"
                         r"|\b(?:yeni|baska|diger) (?:bir |bi )?(?:ev|plan|proje|is|talep)\w*\b")


def _yeni_is_sozu(k: Konusma, t: Talep, metin: str | None) -> Talep:
    """İE-50 (canlı, 27 Aralık 2026 01:43). "Müşteri vazgeçti, bunu iptal edelim, başka bi müşterim var 1+1": iptal ile yeni talep aynı
    mesajda; eski plan kapanır, yeni talep okunur ("Neyi değiştirelim?" geliyordu)."""
    if not getattr(k, "istek_notu", False) or not _acik_plan_var(k) or k.d.get("cati_adimi") or t.niyet not in ("revizyon", "red", "diger", "yeni_talep"):
        return t
    bilgi = bool(t.oda_programi or t.alan_m2 or t.dis_olcu or t.katalog_kodu or SCV.m2_araligi(metin))
    evsiz = not (t.yapi_turu or t.veranda or t.kat_sayisi or t.bina_ozellikleri or t.cati) and not _EV_ARIYOR.search(CO.norm(metin))
    if t.niyet == "yeni_talep" and not bilgi and k.d.get("asama") in ("onay_bekliyor", "uretildi") and len((metin or "").split()) >= 3 and (evsiz or _ISTEK_SOZU.search(CO.norm(metin))) \
            and not _acik_yeni_talep(metin) and not _YENI_MUSTERI.search(CO.norm(metin)) and not _KULUBE.search(CO.norm(metin)):
        k.not_dus("kural", "açık planın değişiklik sözü yeni talep sayılmadı")       # "bunda mutfak olmasın, çay ocağı olsun" (canlı, 27 Aralık 2026 02:51)
        return t.model_copy(update={"niyet": "revizyon" if _ISTEK_SOZU.search(CO.norm(metin)) else "diger"})
    if bilgi and t.niyet != "yeni_talep" and _acik_yeni_talep(metin):
        k.not_dus("kural", "eski plan kapandı, yeni müşterinin talebi okundu")
        return t.model_copy(update={"niyet": "yeni_talep"})
    # canlı, 27 Aralık 2026 02:40–02:41: pencere sorusu askıdayken "bi müşterim var … 3e 4" ve "iptal et bunu, yeni müşteri var" eski planın
    # pencere cevabını alıyordu. Yeni müşteri sözü ya da kendi ölçüsünü taşıyan talep askıdaki soruyu ve eski planı kapatır ("Planlarım"da durur).
    s = CO.norm(metin)
    yeni = bool(_YENI_MUSTERI.search(s)) and (_iptal_sozu(metin) or bilgi or t.niyet == "yeni_talep" or not re.search(r"\bbu(?:nu|nun|na)?\b", s))
    askida = k.d.get("son_soru_alani") in PENCERE_SORULARI and t.niyet == "yeni_talep" and not t.pencereler and _mesajda_talep_bilgisi(t, metin)
    if yeni or askida:
        no = f"{(k.d.get('son_is_emri') or {}).get('is_emri_no')} r{int((k.d.get('son_is_emri') or {}).get('revizyon') or 1):02d}"
        k.sifirla()
        k.not_dus("kural", f"yeni müşteri: {no} kapandı, yeni talep okundu")
        return t.model_copy(update={"niyet": "yeni_talep"})
    return t


# "bi de babamın adına olacak ev, adı Mehmet …" (canlı, 27 Aralık 2026 07:34: "Anlayamadım" ve yapı tipi düğmeleri geldi)
_MUSTERI_ADI = re.compile(r"(?:\bmüşteri(?:nin|mizin|min|miz|m)?\s+(?:ad[ıi]|ismi)(?:n[ıi]|na|ne)?|\bad[ıi]na\s+(?:olacak|olsun|yap\w*|haz[ıi]rla\w*)[^,.;\n]*[,.;]\s*(?:ad[ıi]|ismi))\s*[:=]?\s+(.+)", re.I | re.S)
_AD_SONU = {"yaz", "yazar", "yazin", "yazalim", "yazarmisin", "olsun", "olarak", "olacak", "plana", "plan", "ekle", "ekler", "ekleyin", "lutfen", "misin", "misiniz",
            "koy", "diye", "de", "da", "ve", "bu"}


def _musteri_adi_sozu(k: Konusma, t: Talep, metin: str | None) -> Talep:
    """"müşteri adı Ahmet Yılmaz yazar mısın plana" (canlı, 27 Aralık 2026 01:16: "otomatik yapılamıyor" geliyordu): LLM adı okumadıysa ad
    bayinin sözünden alınır ve planın müşteri adı olur. Ad 1–4 sözcük, yalnız harf, büyük harfle başlar."""
    if getattr(k, "istek_notu", False) and _acik_plan_var(k) and t.niyet in ("diger", "yeni_talep") and t.musteri and t.musteri.ad and _musteri_adi_oku(metin) \
            and not (t.katalog_kodu or t.oda_programi or t.alan_m2 or t.dis_olcu or t.yapi_turu):
        return t.model_copy(update={"niyet": "revizyon"})        # LLM adı okudu, niyeti "diğer" yazdı: ad plana yazılır
    ad = _musteri_adi_oku(metin) if _acik_plan_var(k) else None
    if not ad or (t.musteri and t.musteri.ad and t.niyet != "soru"):
        return t
    anar = lambda x: bool(_MUSTERI_ADI.search(str(x or "")) or _SEVK_ADRESI.search(str(x or "")))
    k.not_dus("kural", "müşteri adı bayinin sözünden")
    yer = _sevk_yeri_oku(t, metin)
    return t.model_copy(update={"musteri": (t.musteri or Musteri()).model_copy(update={"ad": ad, **({"sevk_adresi": yer} if yer else {})}), "niyet": "revizyon",
                                "varyantlar": [v for v in t.varyantlar if not anar(v.aciklama)], "ozel_istekler": [x for x in t.ozel_istekler if not anar(x)]})


def _musteri_adi_oku(metin: str | None) -> str | None:
    m, ad = _MUSTERI_ADI.search(metin or ""), []
    if not m:
        return None
    for w in m.group(1).split():
        temiz = w.strip(".,;:!?\"'“”")
        if CO.norm(temiz) in _AD_SONU or not temiz.isalpha():
            break
        ad.append(temiz)
        if temiz != w:
            break
    return " ".join(ad) if 1 <= len(ad) <= 4 and all(w[:1].isupper() for w in ad) else None


_SEVK_SOZU = re.compile(r"((?:[A-ZÇĞİÖŞÜ][a-zçğıöşü]+(?:\s+|(?=['’])))+)['’]?\s*(?:t[ea]|d[ea]|y[ea]|[ea]|n[ea])\b(?=.*\b(?:gidecek|gidiyor|kurulacak|kurulucak|sevk|teslim|nakliye|gönder\w*|yapılacak|yapacak)\b)")
# "sevk yeri Balıkesir Edremit", "teslimat adresi: Bursa Nilüfer olacak" (canlı, 27 Aralık 2026 05:56)
_SEVK_ADRESI = re.compile(r"\b(?:sevk|sevkiyat|teslim|teslimat|nakliye|kurulum|montaj)\s+(?:yeri|adresi|noktası|yer|adres)\s*[:=]?\s+((?:[A-ZÇĞİÖŞÜ][\wçğıöşü]*[\s,/]*)+)", re.U)
_SEVK_DEGIL = {"musteri", "musterim", "lokman", "bey", "hanim", "ev", "bu"}


def _sevk_yeri_oku(t: Talep, metin: str | None) -> str:
    m = _SEVK_ADRESI.search(metin or "") or _SEVK_SOZU.search(metin or "")
    return ((t.musteri.sevk_adresi if t.musteri else None) or " ".join(w for w in (m.group(1).split() if m else []) if CO.norm(w) not in _SEVK_DEGIL)).strip(" .,;")


def _musteri_yaz(k: Konusma, alanlar: dict) -> None:
    """Müşteri adı ya da sevk yeri talebe ve planın künyesine yazılır; plan yeniden çizilmez."""
    for a in ("taslak", "plan_taslagi"):
        if isinstance(k.d.get(a), dict):
            k.d[a]["musteri"] = {**(k.d[a].get("musteri") or {}), **alanlar}
    ie = k.d.get("son_is_emri") or {}
    if "sevk_adresi" in alanlar:
        ie["kunye"] = {**(ie.get("kunye") or {}), "sevk_adresi": alanlar["sevk_adresi"]}
    if "ad" in alanlar:
        ie["talep"] = {**(ie.get("talep") or {}), "musteri_adi": alanlar["ad"]}


def _soruda_musteri_bilgisi(k: Konusma, t: Talep, metin: str | None) -> Karar | None:
    """Pencere sorusu askıdayken yazılan müşteri adı ya da sevk yeri ("müşterinin adı Hasan Demir"): bilgi yazılır, soru aynı düğmelerle
    yeniden sorulur ("Anlayamadım" geliyordu)."""
    alan = k.d.get("son_soru_alani")
    ps = k.d.get({"pencere_secim": "pencere_secim", "pencere_mahal": "pencere_mahal_sorusu"}.get(alan or "", "")) or {}
    if not getattr(k, "istek_notu", False) or not ps.get("metin") or not k.d.get("son_is_emri") or t.pencereler or t.varyantlar or "?" in (metin or ""):
        return None
    ad, yer = (t.musteri.ad if t.musteri else None) or _musteri_adi_oku(metin), _sevk_yeri_oku(t, metin)
    if not ad and not yer:
        return None
    _musteri_yaz(k, {**({"ad": ad} if ad else {}), **({"sevk_adresi": yer} if yer else {})})
    k.not_dus("kural", "pencere sorusu askıdayken müşteri bilgisi yazıldı")
    yazilan = " ".join([*([f"Müşteri adını yazdım: {ad}."] if ad else []), *([f"Sevk yerini yazdım: {yer}."] if yer else [])])
    return _soru(k, alan, f"{yazilan} {ps['metin']}", ps.get("butonlar"))


def _sevk_yeri_sozu(k: Konusma, t: Talep, metin: str | None) -> Karar | None:
    """"müşteri Bursa Gemlik'te oraya gidecek bu ev" (canlı, 27 Aralık 2026 02:30: "Anlayamadım" geliyordu): yalnız sevk yeri taşıyan mesaj talebe
    ve planın künyesine yazılır; plan yeniden çizilmez. Yer LLM'in okuduğu adres, yoksa bayinin büyük harfle yazdığı yer adı (K18)."""
    if not getattr(k, "istek_notu", False) or not _acik_plan_var(k) or _set_acik(k) or k.d.get("cati_adimi") or "?" in (metin or "") \
            or t.niyet not in ("diger", "revizyon") or t.pencereler or t.varyantlar or t.ozel_istekler or t.bina_ozellikleri or t.katalog_kodu \
            or t.alan_m2 or t.oda_programi or (t.musteri and t.musteri.ad):
        return None
    yer = _sevk_yeri_oku(t, metin)
    if not yer:
        return None
    ie = k.d["son_is_emri"]
    _musteri_yaz(k, {"sevk_adresi": yer})
    return _bitir(k, Karar(eylem="cevapla", gerekce="sevk yeri yazıldı", butonlar=_plan_dugmeleri(ie) if k.d.get("asama") != "onaylandi" else None,
                            mesaj=SEVK_YAZDIM.format(yer, no=ie.get("is_emri_no"), rev=int(ie.get("revizyon") or 1))))


_ADET_SAYI = {"iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10}
_AYNI_EV = r"(?:ayni(?:si|sindan|si ndan|ndan)?|bundan|bu (?:ev|plan|model)(?:den|dan)|ayni (?:ev|plan|model)(?:den|dan)?)"
_ADET = r"(\d{1,2}|" + "|".join(_ADET_SAYI) + r") (?:tane|adet)"
_ADET_SOZU = re.compile(rf"\b{_AYNI_EV}\b(?: \w+){{0,3}} {_ADET}\b|\b{_ADET}(?: \w+){{0,2}} {_AYNI_EV}\b")
ADET_NOTU = "Not aldım: bu evden {n} adet. Adet, teklif isteğinizle birlikte Lokman Bey'e gider. Planınız ({no} r{rev:02d}) duruyor."


_TALEP_ADEDI = re.compile(r"\b(\d{1,3}|" + "|".join(_ADET_SAYI) + r") (?:tane|adet)(?: (?:ev|konut|bina|yapi|prefabrik|celik|ofis|villa))?\b")


def _talepte_adet(k: Konusma, t: Talep, metin: str | None) -> None:
    """Yeni talebin adedi ("acil konut 50 adet", "3 tane ev lazım") evle birlikte not edilir; oda, kapı, pencere adedi değildir."""
    s = CO.norm(metin)
    if not getattr(k, "istek_notu", False) or t.niyet != "yeni_talep" or _acik_plan_var(k) or t.katalog_kodu \
            or re.search(r"\b(?:pencere|cam|kapi|banyo|wc|mutfa|priz|dolap|tane oda|adet oda|plan)\w*", s) or not (m := _TALEP_ADEDI.search(s)):
        return
    n = _ADET_SAYI.get(m.group(1)) or int(m.group(1))
    if n >= 2 and not any(re.fullmatch(r"\d+ adet", x) for x in [*k.yapilamayan, *(k.d.get("bekleyen_istek") or [])]):
        k.yapilamayan.append(f"{n} adet")


def _adet_sozu(k: Konusma, t: Talep, metin: str | None) -> Karar | None:
    """"müşteri ikinci bir ev daha istiyor aynısından 2 tane olacak" (canlı, 27 Aralık 2026 03:11: açık plan kapanıyor, "Kaç oda istiyorsunuz?"
    soruluyordu): adet talebe not edilir, plan durur. Pencere, kapı ya da oda adedi değildir."""
    s = CO.norm(metin)
    m = _ADET_SOZU.search(s)
    if not m or not getattr(k, "istek_notu", False) or not _acik_plan_var(k) or _set_acik(k) or k.d.get("cati_adimi") or t.pencereler or t.katalog_kodu \
            or re.search(r"\b(?:pencere|cam|kapi|oda|banyo|wc|mutfa|priz|dolap)\w*", s):
        return None
    w = m.group(1) or m.group(2)
    n, ie = _ADET_SAYI.get(w) or int(w), k.d["son_is_emri"]
    if n < 2:
        return None
    rev = int(ie.get("revizyon") or 1)
    k.d["yapilamayan"] = [x for x in k.d.get("yapilamayan") or [] if not re.fullmatch(r"bu evden \d+ adet", str(x.get("metin") or ""))] + [{"metin": f"bu evden {n} adet", "rev": rev}]
    return _bitir(k, Karar(eylem="cevapla", gerekce="adet not edildi", butonlar=_plan_dugmeleri(ie) if k.d.get("asama") == "onay_bekliyor" else None,
                            mesaj=ADET_NOTU.format(n=n, no=ie.get("is_emri_no"), rev=rev)))


def _soz_ayni(a: str, b: str) -> bool:
    """İki istek sözü aynı mı: biri ötekinin sözcüklerini tümüyle taşıyorsa ("çelik kapı", "dış kapı çelik kapı olsun")."""
    x, y = (set(CO.norm(s).split()) - {"olsun", "istiyorum", "da", "de", "bir", "bi", "lazim", "istiyoruz"} for s in (a, b))
    return bool(x and y) and (x <= y or y <= x)


_ISTEK_SOZU = re.compile(r"\b(?:bunda|bunun|burasi\w*|orasi\w*|orayi|burayi|olsun|olmasin|kalsin|ekle\w*|kaldir\w*|cikar\w*|degis\w*|koy\w*|yapalim|yapsak|buyut\w*|kucult\w*|kapat\w*|"
                         r"ac(?:alim|in)|tasi\w*|cevir\w*|bol\w*|birlestir\w*)\b")


def _istek_notu(k: Konusma, d0: dict, karar: Karar, sozden: dict, metin: str | None = None) -> None:
    """Planla ya da "plan değişmedi" cevabıyla birlikte: işlenemeyen istek ve yalnız talebe yazılan özellik bayiye söylenir, konuşmaya yazılır.
    İstek yeni bir plana (r01) kadar durur; özet ve Lokman'a giden mesaj oradan okur (`d["yapilamayan"]`)."""
    if not getattr(k, "istek_notu", False):
        return
    st, st0 = k.d.get("secenek_seti") or {}, d0.get("secenek_seti") or {}
    if karar.eylem == "secenek" and st0.get("durum") == "acik" and st.get("tur") != "cati_varyanti" \
            and [a.get("kod") for a in st.get("adaylar") or []] == [a.get("kod") for a in st0.get("adaylar") or []]:
        # Açık sette evi seçmeden istek yazdı: aynı evler ikinci kez gitmez (Lokman, 26 Aralık 2026 21:03: "karışıklık olmasın"); istek durur.
        t = k.bu_talep
        sozler = [*OZS.yazi(sozden), *(f"“{x}”" for x in dict.fromkeys([*(v.aciklama for v in t.varyantlar), *(_pencere_istegi(p.model_dump()) for p in t.pencereler),
                                                                       *t.ozel_istekler]) if x)]
        ham = (metin or "").strip(" .,;!")
        if not sozler and t.niyet in ("revizyon", "yeni_talep") and 3 <= len(ham.split()) <= 25 and not (t.alan_m2 or t.dis_olcu or t.oda_programi or t.katalog_kodu) \
                and _ISTEK_SOZU.search(CO.norm(ham)):             # LLM hiçbir alana yazmadı: cümle evle birlikte not edilir (sessiz düşmez)
            sozler = [f"“{ham}”"]
            k.d["bekleyen_istek"] = [*(k.d.get("bekleyen_istek") or []), ham][-5:]
        if sozler:
            eski_id, yeni_id = st0.get("id"), st.get("id")
            k.d["secenek_seti"], k.d["eski_setler"] = st0, d0.get("eski_setler") or []
            k.not_dus("kural", f"açık sette istek: set yeniden gitmedi ({yeni_id} → {eski_id})")
            karar.eylem, karar.secenek_seti, karar.butonlar, karar.gerekce = "cevapla", None, None, "istek not edildi, ev bekleniyor"
            karar.mesaj = f"Not aldım: {', '.join(sozler)}. " + ONCE_EV.format(SC.gosterim((st0.get("adaylar") or [{}])[0]))
            k.kaydet()
        return
    if karar.eylem in ("sor", "secenek") and (sozden or k.yapilamayan or k.oda_yonu):      # soru ya da set araya girdi: yazılan özellik ve istek
        karar.mesaj = f"Not aldım: {', '.join([*OZS.yazi(sozden), *(f'“{x}”' for x in [*k.yapilamayan, *k.oda_yonu])])}. {karar.mesaj or ''}".strip()   # durur, bayi bilir
        if k.oda_yonu:
            k.d["bekleyen_yon"] = k.oda_yonu[-3:]
            k.kaydet()
        if k.yapilamayan:
            k.d["bekleyen_istek"] = [*(k.d.get("bekleyen_istek") or []), *k.yapilamayan][-5:]
            k.kaydet()
        return
    ie = k.d.get("son_is_emri") or {}
    ayni_talep = ie.get("is_emri_no") and ie.get("is_emri_no") == (d0.get("son_is_emri") or {}).get("is_emri_no")
    if karar.eylem != "is_emri" and karar.gerekce != PLAN_DEGISMEDI:
        return
    celik_mi = (ie.get("yapi") or {}).get("sistem", "prefabrik") != "prefabrik"
    eski = list(d0.get("yapilamayan") or []) if ayni_talep else []
    yeni: list[str] = []
    notumda = [e.get("metin") for e in eski for x in k.yapilamayan if _soz_ayni(x, e.get("metin") or "")]
    for x in [*(k.d.pop("bekleyen_istek", None) or []), *k.yapilamayan, *([] if celik_mi else k.istek_sozleri)]:      # çelikte öteki sözler paftaya özel istek olarak yazılır
        x = str(x or "").strip(" .,;")
        if x and not any(_soz_ayni(x, y) for y in [e.get("metin") or "" for e in eski] + yeni):
            yeni.append(x)
    soz = (metin or k.d.get("son_metin") or "").strip(" .,;!")          # tek istekte bayinin cümlesinin tamamı: "verandayı kapatalım oda yapalım orayı"
    if len(yeni) == 1 and not k.oda_yonu and karar.gerekce == PLAN_DEGISMEDI and not sozden and len(soz.split()) <= 15 and CO.norm(yeni[0]) in CO.norm(soz):
        yeni = [soz]
    # Tanınmayan değişiklik isteği sessiz düşmez (Lokman, 13 Ekim 2026; "bunu dubleks yapsak" yalnız "plan değişmedi" cevabı alıyordu)
    if not (yeni or notumda or sozden or k.oda_yonu or k.degismedi_notu or k.pencere_hicbiri) and karar.gerekce == PLAN_DEGISMEDI and k.bu_talep.niyet == "revizyon" \
            and (karar.mesaj or "").startswith("Planınız (") and 2 <= len(soz.split()) <= 25 and not k.d.get("bekleyen_yon"):
        yeni = [soz]
    adet = next((m.group(1) for x in yeni if (m := re.fullmatch(r"(\d+) adet", x))), None)       # ilk mesajdaki adet çizim isteği değildir
    yeni = [f"bu evden {x}" if re.fullmatch(r"\d+ adet", x) else x for x in yeni]
    k.d["yapilamayan"] = eski + [{"metin": x, "rev": int(ie.get("revizyon") or 1)} for x in yeni]
    if not k.d["yapilamayan"]:
        k.d.pop("yapilamayan")
    not_ = [ISTEK_NOTUMDA.format(", ".join(f"“{x}”" for x in dict.fromkeys(notumda)))] if notumda and not yeni else []
    yeni = [x for x in yeni if not re.fullmatch(r"bu evden \d+ adet", x)]
    if yeni:
        not_.append((ISTEK_NOTU if len(yeni) == 1 else ISTEK_NOTU_COK).format(", ".join(f"“{x}”" for x in yeni)))
    if adet:
        not_.append(f"Not aldım: bu evden {adet} adet. Adet, teklif isteğinizle birlikte Lokman Bey'e gider.")
    k.oda_yonu = [*(k.d.pop("bekleyen_yon", None) or []), *k.oda_yonu]
    if k.oda_yonu:
        not_.append(ODA_YONU.format(", ".join(f"“{x}”" for x in dict.fromkeys(k.oda_yonu))))
    # talebe yazılan özellik bir kez söylenir; plandan önceki mesajlarda yazılanlar da ilk planda (formdan gelenler formun kendi notunda)
    ts = k.d.get("taslak") or {}
    bo = {a: v for a, v in (ts.get("bina_ozellikleri") or {}).items() if OZS.formda_mi(a, v)} if ts.get("form") != "prefabrik" and not celik_mi else {}
    soylenen = dict(d0.get("talebe_yazilan") or {}) if ayni_talep else {}
    talebe = {a: v for a, v in {**bo, **sozden}.items() if a not in _CIZIME and soylenen.get(a) != v}
    if talebe:
        k.d["talebe_yazilan"] = {**soylenen, **talebe}
    elif not ayni_talep:
        k.d.pop("talebe_yazilan", None)
    if karar.gerekce == PLAN_DEGISMEDI and sozden:              # plan geri döndü: seçim taslakta ve planın kaydında kalır
        for a in ("taslak", "plan_taslagi", "son_is_emri"):
            if isinstance(k.d.get(a), dict):
                k.d[a]["bina_ozellikleri"] = {**(k.d[a].get("bina_ozellikleri") or {}), **sozden}
    if talebe:
        not_.append(TALEBE_YAZDIM.format(", ".join(OZS.yazi(talebe))))
    elif sozden and karar.gerekce == PLAN_DEGISMEDI:
        not_.append(TALEPTE_VAR.format(", ".join(OZS.yazi(sozden))))
    if not_:
        if karar.eylem == "is_emri" and YAZILAN_KAPLAMA_NOTU in (karar.mesaj or "") and list(talebe) == ["Çatı Kaplaması"]:
            not_ = not_[:-1]                                     # D-188: çatı kaplaması kendi üç cümlesiyle söylendi
        karar.mesaj = f"{(karar.mesaj or '').strip()} {' '.join(not_)}".strip() if karar.eylem == "is_emri" else f"{' '.join(not_)} {(karar.mesaj or '').strip()}".strip()
        k.not_dus("kural", "bayiye not: " + " ".join(not_))
        k.kaydet()


def _yan_soru(k: Konusma, karar: Karar, metin: str | None, katalog: Katalog) -> None:
    """İstekle aynı mesajdaki soru ("dışlar 140 olsun, çatı kaplaması ne oluyor bunda"; canlı, 27 Aralık 2026 01:40: soru "istek" sayılıp geri
    çevrildi) kayıttan cevaplanır. Yalnız cevabı kayıtta olan soru; rica biçimindeki istek ("büyütür müsünüz") soru sayılmaz."""
    pencere_sorusu = karar.eylem == "sor" and karar.soru_alani in PENCERE_SORULARI and bool(k.d.get("son_is_emri"))
    # "mutfak penceresi 120x120 olsun, nakliye dahil mi", "salon penceresini 200x120 yap, bi de … örnek ev var mı" (canlı, 27 Aralık 2026 07:15,
    # 07:22: soru hiç anılmadı): soru virgülden ya da "bir de"den sonra da ayrılır
    parcalar = [p.strip() for h in _cumleler(metin) for p in re.split(r"[,;]\s+|(?:^|\s)(?:bir|bi) ?de\s+", h) if p.strip()]
    if not getattr(k, "istek_notu", False) or (karar.eylem != "is_emri" and karar.gerekce != PLAN_DEGISMEDI and not pencere_sorusu) or len(parcalar) < 2:
        return
    ie, aday = _soruda_ev(k, None, katalog)
    if ie is None and pencere_sorusu:                            # soru askıdayken plan "açık" sayılmaz; soru yine o planındır
        ie = k.d["son_is_emri"]
        aday = katalog.aday((ie.get("talep") or {}).get("kaynak"))
    cevaplar, iletilen = [], []
    for h in parcalar:
        if _soru_cumlesi(h) and _fiyat_sorusu(h) and not _RICA.search(CO.norm(h)):
            c = SCV.paket_cevabi(h)[0] or FIYAT_SORUSU_CEVABI      # "nakliye dahil mi" formdan; "teslim ne zaman" fiyat cümlesi
            cevaplar += [c] if c not in cevaplar and c not in (karar.mesaj or "") and FIYAT_SORUSU_CEVABI not in (karar.mesaj or "") else []
        elif _soru_cumlesi(h) and not _RICA.search(CO.norm(h)):
            c = SCV.cevapla(h, ie, aday, standart=getattr(k, "standart_yazi", ""))
            if c is not None and not c[1]:
                cevaplar += [c[0]] if c[0] not in cevaplar else []
            elif len(h.split()) >= 3 and (pencere_sorusu or int(k.d.get("revizyon") or 0) >= 1) and not _olculer_metin(h) \
                    and not re.search(r"\bpencere\w*|\bcam\w*|\bolur m\w*|\bolmaz m\w*|\bmumkun\w*", CO.norm(h)):
                iletilen.append(h.strip(" .?!"))
    if iletilen:
        k.patrona_soru = " / ".join(iletilen)
        karar.mesaj = f"{(karar.mesaj or '').rstrip()} \"{iletilen[0]}\" sorunuzu Lokman Bey'e ilettim.".strip() if not pencere_sorusu else \
            f"\"{iletilen[0]}\" sorunuzu Lokman Bey'e ilettim. {karar.mesaj or ''}".strip()
        k.not_dus("kural", "istekle gelen soru Lokman'a iletildi")
        k.kaydet()
    if cevaplar:
        karar.mesaj = f"{' '.join(cevaplar)} {karar.mesaj or ''}".strip()
        k.not_dus("kural", "istekle gelen soru plandan cevaplandı")
        k.kaydet()


_RICA = re.compile(r"\b(?:olsun|yap\w*|degis\w*|buyut\w*|kucult\w*|kaldir\w*|ekle\w*|al(?:sak|abilir)\w*|koy\w*|cek\w*|tasi\w*)\b")
_UNVANLAR = {"bey", "hanim", "sayin", "usta", "abi", "abla", "hoca", "hocam"}


def _ad_sozcukleri(s) -> list[str]:
    """Adın sözcükleri: küçük harf, Türkçe harfler sade, unvan ("Bey", "Hanım") sayılmaz."""
    return [w for w in (varyant._norm(x) for x in re.split(r"[^0-9A-Za-zÇĞİÖŞÜçğıöşü]+", str(s or ""))) if w and w not in _UNVANLAR]


def _bayi_adi_musteri_degil(k: Konusma, t: Talep, bayi: dict | None, metin: str | None) -> Talep:
    """BK-29 tur 7 (canlı bulgu, 14–15 Kasım 2026): LLM bağlamında "bayinin adı/hitabı" yazar (D-06, `worker.bayi_tanimi`); LLM bunu
    bazen `musteri.ad`'a yazıyor ve bayinin adı İş Emri'nin `talep.musteri_adi`'sına, PDF başlığına ve çelik antetine çıkıyor. Müşteri
    adı bayinin kendi mesajından okunur (K18; şema: "Mesajda OLMAYAN hiçbir alan doldurulmaz"): LLM'in verdiği ad bayinin kartındaki
    adın ya da hitabın sözcüklerinden oluşuyorsa ve bu mesajda yazmıyorsa düşer (taslağa girmez; sevk adresi ve öteki alanlar aynen).
    Bayi kendi adını mesajına yazdıysa (kendi evi) ad kalır. Bayi kaydı ya da ham mesaj yoksa dokunulmaz."""
    ad = (t.musteri.ad if t.musteri else None) or ""
    sozcukler = _ad_sozcukleri(ad)
    if not sozcukler or not bayi or metin is None:
        return t
    bayinin = set(_ad_sozcukleri(bayi.get("ad"))) | set(_ad_sozcukleri(bayi.get("hitap")))
    if not set(sozcukler) <= bayinin:
        return t
    mesajdaki = _ad_sozcukleri(metin)
    if all(any(m.startswith(w) for m in mesajdaki) for w in sozcukler):      # "Lokman'ın evi", "müşteri Lokman": bayi kendi yazdı
        return t
    k.not_dus("kural", "müşteri adı bayinin adıyla aynı ve mesajda yok: alınmadı")
    return t.model_copy(update={"musteri": t.musteri.model_copy(update={"ad": None})})


def _karar_ver(talep: Talep, k: Konusma, bayi: dict | None, katalog: Katalog, metin: str | None) -> Karar:
    t = talep
    k.not_dus("gelen", t.ozet, {"niyet": t.niyet, "guven": t.guven})
    # Askıdaki "ölçü mü değiştirelim, pencere mi ekleyelim?" sorusunun cevabı: kısa ve açık bir "değiştir"/"ekle" ise
    # LLM'in niyet sınıflandırmasından bağımsız olarak taslaktaki pencere satırına işlenir ve akış devam eder.
    # Cevap yalnız kısa ve saf bir "değiştir"/"ekle" ise sayılır ("aynalı olsun" cevap değildir); yalnız sorulan pencere satırı
    # çözülür (B1 incelemesi, 28.09). Saf metin ("değiştir", "ekle" ve dolgu sözcükleri) yeni içerik taşıyamaz: LLM'in bu kısa
    # cevaba bağlamdan yinelediği oda, ölçü ya da model (29.09 G-1: Opus 5.5 böyle yaptı ve soru 'dustu' kapandı) yok sayılır.
    if getattr(k, "istek_notu", False) and t.pencereler and k.d["taslak"].get("pencereler"):
        # Bu mesaj pencereyi baştan söylüyor: odası da ölçüsü de bilinmeyen (ya da mesaj ikisini birden verdiyse yarım kalan) eski istek düşer
        tam = any(p.mahal and p.olcu for p in t.pencereler)
        k.d["taslak"]["pencereler"] = [p for p in k.d["taslak"]["pencereler"] if p.get("islem") == "kaldir" or p.get("pencere_sira") is not None
                                       or (p.get("mahal") and p.get("olcu")) or (not tam and (p.get("mahal") or p.get("olcu")))]
    if getattr(k, "istek_notu", False) and k.d.get("son_soru_alani") == "pencere_olcu" and len(set(_olculer_metin(metin))) == 1 \
            and not _iptal_sozu(metin) and not _acik_yeni_talep(metin):
        # "Pencereyi hangi ölçüye değiştirelim?" → "yazdım ya 160x120" (canlı, 27 Aralık 2026 01:59: ölçü alınıyor, oda unutuluyordu)
        bekleyen = [p for p in k.d["taslak"].get("pencereler") or [] if not p.get("olcu") and p.get("mahal") and p.get("islem") != "kaldir"]
        if len(bekleyen) == 1 and (not t.pencereler or all(p.mahal is None or p.mahal == bekleyen[0]["mahal"] for p in t.pencereler)):
            bekleyen[0]["olcu"] = _olculer_metin(metin)[0]
            k.d["son_soru_alani"] = None
            k.not_dus("kural", f"pencere_olcu cevabı: {bekleyen[0]['mahal']} {bekleyen[0]['olcu']}")
            t = Talep(niyet="revizyon" if k.d.get("son_is_emri") else "yeni_talep", guven=t.guven, ozet=t.ozet)
    if metin and k.d.get("son_soru_alani") == "pencere_islem" and len(metin.split()) <= 6 and _pencere_cevabi_saf(metin):
        cevap = _pencere_niyeti(metin)
        if cevap in ("ekle", "degistir"):
            sorulan = k.d.get("pencere_islem_satiri")
            for p in k.d["taslak"].get("pencereler") or []:
                if p.get("islem_kaynak") == "bayi cevabı":
                    continue
                if (list(_pencere_anahtari(p)) == sorulan) if sorulan else (p.get("islem") == "ekle" or p.get("soz_niyeti") == "belirsiz"):
                    p["islem"] = cevap; p["islem_kaynak"] = "bayi cevabı"
            k.d.pop("pencere_islem_satiri", None)
            k.d["son_soru_alani"] = None
            k.not_dus("kural", f"pencere_islem cevabı: {cevap}")
            t = Talep(niyet="yeni_talep", guven=t.guven, ozet=t.ozet)      # LLM'in bu kısa cevaba verdiği içerik yok sayılır
        elif _olumsuz_ya_da_soru(metin):
            # 29.09 (Astra): "değiştirme", "eklemeyin" gibi olumsuz ya da soru biçimli kısa cevap hiçbir işleme çevrilmez; LLM ne
            # derse desin (boş, bağlamdan doldurulmuş ya da "red") soru yinelenir: pencere değişmez, eklenmez, talep kapanmaz.
            k.not_dus("kural", "pencere_islem cevabı olumsuz ya da soru biçimli: soru yinelendi")
            return _soru(k, "pencere_islem", "Anlayamadım. " + (k.d.get("pencere_islem_sorusu") or
                         "Mevcut pencerenin ölçüsünü mü değiştirelim, yoksa ikinci bir pencere mi ekleyelim? \"değiştir\" ya da \"ekle\" yazmanız yeterli."))

    aciklama = (_soruyu_acikla(k, t, metin) or _soruda_musteri_bilgisi(k, t, metin)) if bayi is not None else None
    if aciklama is not None:
        return aciklama
    # İE-50 (canlı, 27 Aralık 2026 00:02): pencere sorusu açıkken "iptal" "Anlayamadım" alıyor, soru yineleniyordu. Bayinin açık iptal sözü
    # sorunun cevabı değildir; soru düşer ve talep açık plandaki gibi ilk yazışta kapanır (BK-29 tur 5).
    if k.d.get("son_soru_alani") in PENCERE_SORULARI and _iptal_sozu(metin):
        for a in ("pencere_secim", "pencere_mahal_sorusu", "pencere_islem_sorusu"):
            k.d.pop(a, None)
        k.d["son_soru_alani"] = None
        k.not_dus("kural", "pencere sorusu açıkken iptal: soru düştü, talep kapandı")
        t = Talep(niyet="red", guven=t.guven, ozet="")

    # BK-29 PR-2 (pano 201, 210; 13 Kasım 2026 denetimi): askıdaki "Hangi odanın penceresi?" ve "Hangi pencere?" sorularının cevabı.
    # Düğme (q:pencere_mahal:<n> → "seçenek <n>", q:pencere_secim:<n> → "<n>") ya da kısa yazı ("Oda 1", "soldaki", "120x100", "ikisi de")
    # bekleyen pencere isteğine işlenir; LLM'in bu kısa cevaba verdiği içerik yok sayılır (K18). İçerikli yeni istek soruyu düşürür (bayiye
    # söylenir); kısa ama anlaşılmayan cevap soruyu yineler.
    if k.d.get("son_soru_alani") == "pencere_mahal" and k.d.get("pencere_mahal_sorusu"):
        ps = k.d["pencere_mahal_sorusu"]
        ad = _oda_cevabi(metin, ps.get("odalar") or [])
        cok = _oda_cevaplari(metin, ps.get("odalar") or []) if getattr(k, "istek_notu", False) and not ps.get("istenen") else []
        if len(cok) > 1 and _odalara_yaz(k.d["taslak"], ps.get("hedef") or {}, cok, bool(_HEPSI_SOZU.search(CO.norm(metin))) or CO.norm(metin) == f"secenek {len(ps.get('odalar') or []) + 1}"):
            k.d.pop("pencere_mahal_sorusu", None); k.d["son_soru_alani"] = None
            k.not_dus("kural", f"pencere_mahal cevabı: {', '.join(cok)}")
            t = Talep(niyet="yeni_talep", guven=t.guven, ozet="")
        elif ad and _pencere_odasi_yaz(k.d["taslak"], ps.get("hedef") or {}, ad):
            if ps.get("istenen"):                    # aynı oda sözünü taşıyan öteki satır: oda ikinci kez sorulmaz (canlı, 27 Aralık 2026 01:06)
                ayni = varyant._norm(ps["istenen"])
                for p in k.d["taslak"].get("pencereler") or []:
                    if varyant._norm(p.get("mahal") or "") == ayni and p.get("pencere_sira") is None:
                        p["mahal"] = ad
                for v in k.d["taslak"].get("varyantlar") or []:
                    if v.get("tur") == "pencere_degistir" and varyant._norm(str((v.get("parametreler") or {}).get("mahal") or "")) == ayni:
                        v["parametreler"] = {**v["parametreler"], "mahal": ad}
            k.d.pop("pencere_mahal_sorusu", None); k.d["son_soru_alani"] = None
            k.not_dus("kural", f"pencere_mahal cevabı: {ad}")
            t = Talep(niyet="yeni_talep", guven=t.guven, ozet="")
        elif not _icerikli(t) and len((metin or "").split()) <= 4 and not _olcu_bul(metin or ""):
            k.not_dus("kural", "pencere_mahal cevabı anlaşılmadı: soru yinelendi")
            return _soru(k, "pencere_mahal", "Anlayamadım. " + ps.get("metin", ""), ps.get("butonlar"))
    if getattr(k, "istek_notu", False) and k.d.get("son_soru_alani") in PENCERE_SORULARI and _acik_plan_var(k) and not re.search(r"\d", metin or "") and len(CO.norm(metin).split()) <= 6 \
            and re.search(r"\bvazgec\w*|\bkalsin\b|\bbos ?ver\w*|\bgerek yok\b|\bdegistirme(?:yelim|yin)?\b|\bdursun\b", CO.norm(metin)) and not _odalar_metinde(metin, k.d["son_is_emri"]):
        # "vazgeçtim kalsın": sorulan pencere isteği düşer, plan olduğu gibi durur
        k.d["taslak"]["pencereler"] = [p for p in k.d["taslak"].get("pencereler") or [] if p.get("olcu") and p.get("mahal") and p.get("pencere_sira") is not None]
        k.d["taslak"]["varyantlar"] = [v for v in k.d["taslak"].get("varyantlar") or [] if v.get("tur") != "pencere_degistir" or (v.get("parametreler") or {}).get("yeni")]
        for x in ("pencere_secim", "pencere_olcu_sorusu", "pencere_islem_satiri", "pencere_islem_sorusu"):
            k.d.pop(x, None)
        k.d["son_soru_alani"], k.d["asama"], ie_ = None, "onay_bekliyor", k.d["son_is_emri"]
        k.not_dus("kural", "pencere sorusu: bayi vazgeçti")
        return _bitir(k, Karar(eylem="cevapla", gerekce="pencere sorusundan vazgeçildi", butonlar=_plan_dugmeleri(ie_),
                               mesaj=f"Tamam, pencereyi değiştirmedim. Planınız ({ie_.get('is_emri_no')} r{int(ie_.get('revizyon') or 1):02d}) olduğu gibi duruyor."))
    if k.d.get("son_soru_alani") == "pencere_olcu" and (k.d.get("pencere_olcu_sorusu") or {}).get("oda") and k.d.get("son_is_emri") and not re.search(r"\d", metin or "") \
            and not _iptal_sozu(metin) and len(CO.norm(metin).split()) <= 10 and (SCV.kararsiz(metin) or _BUYUT.search(CO.norm(metin)) or _KUCULT.search(CO.norm(metin)) or _YERE_KADAR.search(CO.norm(metin))
                                                                                or re.search(r"\bhangisi\w*|\bne varsa\b|\bstandart\w*|\bne olur\b", CO.norm(metin))):
        ps = k.d["pencere_olcu_sorusu"]                         # "bi boy büyüğü ne varsa", "bilmem ki hangisi olur sence"
        k.not_dus("kural", "pencere_olcu: bayi ölçüyü bilmiyor, seçenekler gösterildi")
        return _olcu_sorusu(k, k.d["son_is_emri"], [ps["oda"]], ps.get("soz") if SCV.kararsiz(metin) else f"{ps.get('soz')} {metin}", bilmiyor=True)
    if getattr(k, "istek_notu", False) and k.d.get("son_soru_alani") == "pencere_olcu" and k.d.get("son_is_emri") and not _iptal_sozu(metin) and not t.katalog_kodu \
            and (kalan := _olcu_cevabini_yaz(k, metin)):
        k.not_dus("kural", f"pencere_olcu cevabı: {kalan}")
        k.d["son_soru_alani"] = None
        t = Talep(niyet="yeni_talep", guven=t.guven, ozet="")
    if k.d.get("son_soru_alani") == "pencere_olcu":
        # BK-29 tur 4 (B4): "Pencereyi hangi ölçüye değiştirelim?" sorusunun cevabı ("120x150", "120x150 olsun") ölçüsü bekleyen pencere
        # isteğine yazılır; LLM'in bu kısa cevaba verdiği içerik yok sayılır (şema listede olmayan ölçüyü taşımıyor). Canlıda soru yineleniyordu.
        # Yalnız ölçüden oluşan cevap: oda ya da başka söz taşıyan mesaj ("mutfak penceresi 120x150 olsun") bugünkü yoldan gider.
        o = _yalniz_olcu(metin)
        if o and _bekleyen_olcuyu_yaz(k.d["taslak"], o):
            k.d["son_soru_alani"] = None
            k.not_dus("kural", f"pencere_olcu cevabı: {o}")
            t = Talep(niyet="yeni_talep", guven=t.guven, ozet="")
    if k.d.get("son_soru_alani") == "pencere_secim" and k.d.get("pencere_secim"):
        ps = k.d["pencere_secim"]
        secim = _pencere_secim_cevabi(metin, ps.get("secenekler") or [])
        if secim is None and getattr(k, "istek_notu", False):
            secim = _secim_cumlesi(ps, metin)
        if secim is not None:
            for p in k.d["taslak"].get("pencereler") or []:
                if list(_pencere_anahtari(p)) == ps.get("satir") and p.get("pencere_sira") is None:
                    if secim == "hicbiri":
                        p["_dusur"] = True
                    else:
                        p["pencere_sira"] = sorted({i for j in secim for i in ps["secenekler"][j]["sira"]})
                        for r in k.d["taslak"]["pencereler"]:
                            if r is not p and _ayni_pencere_istegi(r, p, ps):
                                r["_dusur"] = True           # aynı sözün ikinci satırı: aynı soru bir daha sorulmaz
                        p["islem"] = "degistir"               # hakem 1: soru değiştirme sözünden doğdu; LLM'in "ekle"si kalmaz
            dusen = [p for p in k.d["taslak"].get("pencereler") or [] if p.get("_dusur")]
            k.d["taslak"]["pencereler"] = [p for p in k.d["taslak"].get("pencereler") or [] if not p.get("_dusur")]
            k.d.pop("pencere_secim", None); k.d["son_soru_alani"] = None
            if secim == "hicbiri":
                k.pencere_hicbiri = True
                k.bekleyen_not = "Tamam, o pencereyi değiştirmedim. "
                _pencere_kopyalarini_dusur(k, {p["olcu"] for p in dusen if p.get("olcu")})
            k.not_dus("kural", "pencere_secim cevabı: " + ("hiçbiri" if secim == "hicbiri" else ", ".join(str(j + 1) for j in secim)))
            t = Talep(niyet="yeni_talep", guven=t.guven, ozet="")
        elif len(ps.get("secenekler") or []) == 1 and _BIRI.search(" " + CO.norm(metin or "") + " ") \
                and len((metin or "").split()) <= 6 and not _olcu_bul(metin or ""):
            # "İkisini de … yapalım mı?" sorusuna "sadece biri": aynı ölçü ve duvardaki pencereyi bayi ayırt edemez, kod da seçemez
            # (soru döngüye girmesin; hakem ikinci tur 2). Plan açık kalır (`_plani_acik_tut`), Patron'a bildirim gider.
            k.not_dus("kural", "pencere_secim: aynı duvardaki pencerelerden yalnız biri istendi")
            return _bitir(k, Karar(eylem="yonlendir", gerekce="aynı ölçü ve duvardaki pencerelerden biri seçilemiyor",
                                   mesaj="Aynı duvardaki aynı ölçülü pencerelerden yalnız birini otomatik seçemiyorum. " + YONLENDIRME))
        elif getattr(k, "istek_notu", False) and len((metin or "").split()) <= 6 and not _olculer_metin(metin) and (yon := _duvarlar_metin(metin) | ({"on"} if re.search(r"\böne\b", (metin or "").lower()) else set())) \
                and not yon & {g.get("duvar") for g in ps.get("secenekler") or []} and not [v for v in t.varyantlar if v.tur != "pencere_degistir"]:
            # "hangisi öne bakıyorsa o" (canlı, 27 Aralık 2026 07:16): o duvarda pencere yok; ölçü yeniden sorulmaz, sebep yazılır
            k.not_dus("kural", "pencere_secim: bayinin yazdığı duvarda pencere yok, soru yinelendi")
            adlar = " ve ".join({"on": "ön", "arka": "arka", "sol": "sol", "sag": "sağ"}.get(y, y) for y in sorted(yon))
            return _soru(k, "pencere_secim", f"{ps.get('mahal')} odasının {adlar} duvarında pencere yok. " + ps.get("metin", ""), ps.get("butonlar"))
        elif not _icerikli(t) and len((metin or "").split()) <= 6 and not _olcu_bul(metin or ""):
            k.not_dus("kural", "pencere_secim cevabı anlaşılmadı: soru yinelendi")
            return _soru(k, "pencere_secim", "Anlayamadım. " + ps.get("metin", ""), ps.get("butonlar"))
        else:
            k.d["taslak"]["pencereler"] = [p for p in k.d["taslak"].get("pencereler") or []
                                           if not (list(_pencere_anahtari(p)) == ps.get("satir") and p.get("pencere_sira") is None)]
            k.d.pop("pencere_secim", None); k.d["son_soru_alani"] = None
            ayni_oda = varyant._norm(ps.get("mahal") or "") in {varyant._norm(x.mahal or "") for x in t.pencereler} | \
                {varyant._norm(str((v.parametreler or {}).get("mahal") or "")) for v in t.varyantlar if v.tur == "pencere_degistir"}
            if not ayni_oda:                                  # aynı odanın penceresini yeniden yazdıysa bu mesaj sorunun yerine geçer
                k.bekleyen_not = "Önceki pencere sorumu cevaplamadığınız için o değişikliği uygulamadım; bu mesajınızı işliyorum. "
            k.not_dus("kural", "pencere_secim sorusu cevaplanmadan yeni istek geldi: soru düştü")
            if t.niyet in ("yeni_talep", "revizyon") and k.d.get("son_is_emri") and _tam_talep(t):
                # İE-50 (canlı, 27 Aralık 2026 00:02): "2+1 70 metrekare prefabrik ev istiyorum" açık pencere sorusunda eski planın
                # revizyonu sayılıyor, yeni ev hiç gelmiyordu. Oda programı ile m² yazan mesaj, soru yokken olduğu gibi yeni projedir.
                k.d["asama"], k.bekleyen_not = "onay_bekliyor", ""
                t = t.model_copy(update={"niyet": "yeni_talep"})

    # İE-04: askıdaki öncelik sorusunun cevabı ("bütçe", "yaşam alanı", "kısa montaj", "fark etmez"; buton kimliği q:oncelik:<deger>
    # aynı metne çevrilir). Kısa ve açık cevap taslağa yazılır; LLM'in bu kısa cevaba verdiği içerik yok sayılır. Cevap değilse
    # soru bir daha sorulmaz (öncelik "yok"), mesaj normal işlenir: "söylenen bilgi tekrar sorulmaz".
    if k.d.get("son_soru_alani") == "oncelik":
        cevap = _oncelik_cevabi(metin)
        k.d["son_soru_alani"] = None
        k.d["taslak"]["oncelik"] = cevap or "yok"
        if cevap:
            k.not_dus("kural", f"öncelik cevabı: {cevap}")
            t = Talep(niyet="yeni_talep", guven=t.guven, ozet=t.ozet)
        else:
            k.not_dus("kural", "öncelik sorusuna cevap yok: öncelik belirtilmedi sayıldı, mesaj normal işlendi")

    # İE-08 PR-2b (A4): askıdaki çelik okuma sorusunun cevabı — "1 / 2 / Hiçbiri" (buton q:okuma:<n> aynı metne çevrilir; numaralı
    # metin sorusunda "3" gibi) ya da ölçü sorusunun cevabı ("120x120"). Cevapsa LLM'in bu kısa mesaja verdiği içerik yok sayılır ve
    # seçilen değişiklik aynı projenin yeni revizyonu olarak uygulanır. "Hiçbiri" bir kez "Neyi değiştirelim?" sorusu açar, ikincisi
    # yönlendirir. Cevap değilse: içerikli yeni istek soruyu düşürür (bayiye söylenir), kısa anlaşılmaz cevap soruyu yineler.
    # Kapanış incelemesi (13.10): soru ilk planda (r01) da sorulabilir — cevap son plan olmadan da işlenir; cevaptan sonra niyet r01'de
    # yeni talep, sonra revizyondur. Aynı mesajda okunup sorudan önce hazırlanan değişiklikler (`hazir`: dış 140, başka bir pencere) ve
    # henüz sorulmamış pencere cümleleri (`kalan`) soruyla birlikte bekler; cevap gelince hepsi birlikte uygulanır. Bekleyen cümlenin
    # özeti ("kısa cevap: 2") taslağa yazılmaz (plan mesajına ve PDF başlığına sızıyordu).
    if k.d.get("son_soru_alani") in ("okuma", "okuma_olcu") and k.d.get("okuma_bekleyen"):
        ob = k.d["okuma_bekleyen"]
        cevap = CO.okuma_cevabi(metin, ob)
        if cevap is None and getattr(k, "istek_notu", False) and ob.get("tur") != "olcu":
            cevap = _okuma_secimi(metin, list(ob.get("adaylar") or []))
        sonraki = "revizyon" if k.d.get("son_is_emri") else "yeni_talep"
        if cevap is None:
            if _icerikli(t) or len((metin or "").split()) > 6 or CO.hizli_istek(metin):
                k.d.pop("okuma_bekleyen", None); k.d["son_soru_alani"] = None
                cok = bool(ob.get("hazir") or ob.get("kalan") or _bekleyen_cati(k, ob))
                k.bekleyen_not = ("Önceki pencere sorumu cevaplamadığınız için " + ("o mesajdaki değişiklikleri" if cok else "o değişikliği")
                                  + " uygulamadım; bu mesajınızı işliyorum. ")
                k.not_dus("kural", "okuma sorusu cevaplanmadan yeni istek geldi: soru düştü")
            else:
                return _okuma_sor(k, ob, yinele=True)
        elif cevap.get("hicbiri"):
            k.d.pop("okuma_bekleyen", None); k.d["son_soru_alani"] = None
            n = int(k.d.get("okuma_hicbiri") or 0) + 1; k.d["okuma_hicbiri"] = n
            k.not_dus("kural", f"okuma cevabı: hiçbiri ({n})")
            if n > 1:
                return _bitir(k, Karar(eylem="yonlendir", gerekce="okuma sorusuna iki kez 'hiçbiri' (PR-2b)",
                                       mesaj="Değişikliği netleştiremedim. " + YONLENDIRME))
            ek = (" Bu mesajdaki öteki değişiklikleri de uygulamadım; hepsini birlikte yazabilirsiniz."
                  if ob.get("hazir") or ob.get("kalan") or _bekleyen_cati(k, ob) else "")
            return _soru(k, "okuma_metin", _celik_neyi(k, katalog) + ek)
        elif "olcu" in cevap:
            en, yuk = cevap["olcu"]
            adaylar = list(ob.get("adaylar") or [])
            k.d.pop("okuma_bekleyen", None); k.d["son_soru_alani"] = None
            k.not_dus("kural", f"okuma cevabı: ölçü {en}x{yuk}")
            if len(adaylar) == 1:
                k.d["okuma_secilen"] = {**_bekleyen_devri(ob), "hazir": list(ob.get("hazir") or []) + [_pencere_op(adaylar[0], en, yuk)]}
                t = Talep(niyet=sonraki, guven=t.guven, ozet="")
            else:
                return _okuma_sor(k, {**ob, "tur": "secim", "olcu": [en, yuk]})
        else:
            secilen = [ob["adaylar"][i] for i in cevap["secimler"]]
            k.d["okuma_secilen"] = {**_bekleyen_devri(ob), "hazir": list(ob.get("hazir") or []) + [_pencere_op(a, *ob["olcu"]) for a in secilen]}
            k.d.pop("okuma_bekleyen", None); k.d["son_soru_alani"] = None
            k.not_dus("kural", "okuma cevabı: " + ", ".join(f"{i + 1} ({a.get('aciklik')})" for i, a in zip(cevap["secimler"], secilen)))
            t = Talep(niyet=sonraki, guven=t.guven, ozet="")
    # "Neyi değiştirelim?" sorusunun cevabı çelik isteği taşıyorsa (ölçü, pencere, çatı K/L, dış 140) LLM niyeti ne olursa olsun revizyondur
    # (ilk planda sorulduysa yeni talep)
    if k.d.get("son_soru_alani") == "okuma_metin" and t.niyet not in ("onay", "red") and CO.hizli_istek(metin):
        k.d["son_soru_alani"] = None
        t = t.model_copy(update={"niyet": "revizyon" if k.d.get("son_is_emri") else "yeni_talep"})
        k.not_dus("kural", "okuma_metin cevabı: çelik revizyon isteği")
    # İE-08 A2 (kapanış incelemesi 13.10): açık çelik seçenek setine yazılı numara ("3", "üçüncü") düğmeyle aynıdır; LLM'in bu kısa
    # cevaba verdiği içerik yok sayılır. İE-25 (geometri hakemi üçüncü tur 2): oda programı ("1+1 olsun", "3+1") numara değildir; talep
    # değişikliğidir, aşağıda okunur. BK-29 PR-3 (pano 208; 13 Kasım 2026 denetimi A6): prefabrik sette de ("3" aynı listeyi yeniden
    # getiriyordu; İE-08 A5'in "prefabrik setler değişmez" sınırı kalktı).
    # İE-42 (hakem tur 8): onaydan sonraki çatı setinde mesajı `_cati_adimi` okur (numara, sıra sözü ve aynı mesajın isteği birlikte);
    # burada koda çevrilirse mesajın öteki isteği sessizce düşüyordu ("2 olsun pencere 2 tane" → "PA06K olsun").
    if k.d.get("son_soru_alani") == "secenek" and _set_acik(k) and not _ODA_PROGRAMI.search(metin or "") and not k.d.get("cati_adimi"):
        st = k.d["secenek_seti"]
        no = CO.okuma_cevabi(metin, {"tur": "secim", "adaylar": st.get("adaylar") or []})
        sira = no["secimler"][0] + 1 if no and len(no.get("secimler") or []) == 1 else _plan_sirasi(metin, st.get("adaylar") or [])
        kalan = ""
        if not sira:                                          # "46 olsun bi de çelik kapı istiyorum": seçim işlenir, istek talebe yazılır
            sira, kalan = _secim_ve_istek(metin, st.get("adaylar") or [])
        if getattr(k, "istek_notu", False) and st.get("tur") != "cati_varyanti" and _kart_evi_sorusu(metin, st.get("adaylar") or []) and not (t.pencereler or t.varyantlar):
            # "48 güzel, ama salon biraz dar mı sanki" (canlı, 27 Aralık 2026 03:02): ev sorusudur, seçim değildir; cevabı kayıttan gelir
            sira, kalan = None, ""
            t = Talep(niyet="soru", guven=t.guven, ozet="kart evi sorusu")
        if not sira and getattr(k, "istek_notu", False) and st.get("tur") != "cati_varyanti" and len(st.get("adaylar") or []) == 1 \
                and t.niyet == "revizyon" and (m := re.match(r"\s*(?:onu|bunu|şunu)\s+(.{4,})$", metin or "", re.I | re.S)) and not _secim_onayi(metin):
            sira, kalan = st["adaylar"][0].get("sira"), m.group(1).strip()       # "onu ayna yap": tek ev ve istek
        if not sira and getattr(k, "istek_notu", False) and st.get("tur") != "cati_varyanti" and not t.pencereler:
            sira = _ovgulu_secim(metin, st.get("adaylar") or []) or _kart_resmi(metin, st.get("adaylar") or [])
            if not sira and (nitelikli := _nitelikli_kartlar(metin, st.get("adaylar") or [], katalog)):
                if len(nitelikli) > 1:
                    return _bitir(k, _hangi_ev({**st, "adaylar": nitelikli}))
                sira = nitelikli[0].get("sira")
            if not sira and not t.varyantlar and (coklu := _iki_kart_ovuldu(metin, st.get("adaylar") or [])):
                return _bitir(k, _hangi_ev({**st, "adaylar": coklu}))
        if not sira and getattr(k, "istek_notu", False) and st.get("tur") != "cati_varyanti" and not (t.pencereler or t.varyantlar) \
                and (tek := _tek_kart_sozu(metin, st.get("adaylar") or [])):
            if tek == "tek":
                a = st["adaylar"][0]
                kr = Karar(eylem="cevapla", gerekce="tek ev gösterildi", mesaj=f"Evet, bu isteğe uyan bir evimiz var: {SC.gosterim(a)}. Bu evi isterseniz düğmesine basın. "
                           "Başka ev için m² ya da oda sayısı yazın.")
                kr.butonlar = [{"id": f"s:{st['id']}:{a['kod']}", "baslik": f"{a['sira']}. {SC.gosterim(a)}"[:20]}]
                return _bitir(k, kr)
            sira = st["adaylar"][0].get("sira")
        if not sira and getattr(k, "istek_notu", False) and st.get("tur") != "cati_varyanti" and _secim_onayi(metin):
            if len(st.get("adaylar") or []) != 1:                 # "tamam onu gönder", birden çok ev: hangisi olduğu sorulur
                return _bitir(k, _hangi_ev(st))
            sira = st["adaylar"][0].get("sira")                   # tek ev: o ev (canlı, 27 Aralık 2026 01:48)
        if sira:
            kod = next((a.get("kod") for a in st.get("adaylar") or [] if a.get("sira") == sira), None)
            if kod:
                k.not_dus("kural", f"seçenek setine yazılı numara: {sira} → {kod}")
                metin = f"{kod} olsun" + (f", {kalan}" if kalan else "")
                t = Talep(niyet="yeni_talep", guven=t.guven, ozet=f"{kod} seçildi", katalog_kodu=kod,
                          **({a: v for a, v in t.model_dump().items() if a in ("pencereler", "varyantlar", "ozel_istekler", "bina_ozellikleri") and v}
                             if kalan else {}))
                if kalan and not (t.pencereler or t.varyantlar or t.ozel_istekler or t.bina_ozellikleri):
                    t = t.model_copy(update={"ozel_istekler": [kalan]})
    # BK-29 PR-3 (pano 208; denetim A5, A7): bayinin yalnız model kodu yazdığı kısa mesaj ("PA-04", "PA-04 olsun") LLM kodu vermese de o
    # modelin seçimidir (K18: kural bayinin kendi sözünü okur). Açık sette "PA-04 olsun" aynı listeyi yeniden getiriyor, boş sohbette
    # "PA-04" "Anlayamadım" alıyordu. İE-50 (canlı, 26 Aralık 2026 23:19): açık planın üstüne yazılan başka evin kodu da o evin seçimidir
    # (LLM kodu verince de böyle). Açık planın kendi kodu ("PA-54 uygun") seçim değildir, bugünkü yoldan gider.
    if t.katalog_kodu is None:
        kod = _yalniz_kod(metin, katalog)
        if kod and not _set_acik(k) and _acik_plan_var(k) and \
                Katalog.taban_kod(kod) == Katalog.taban_kod(str((k.d["son_is_emri"].get("talep") or {}).get("kaynak") or "")):
            kod = None
        if kod:
            k.not_dus("kural", f"mesajda yalnız model kodu: {kod}")
            t = t.model_copy(update={"niyet": "yeni_talep", "katalog_kodu": kod, "belirsizlikler": []})
    # İE-50 (canlı, 27 Aralık 2026 03:28): "kapıyı boşver, 43 ün planını gönder" ve "3+1 dedim ya 95 metre, PA-43 ü istiyorum" ev seçimidir;
    # seçim cümleciğin birindedir. Açık planın kendi evi yazılınca plan yeniden çizilmez, nerede olduğu söylenir.
    if getattr(k, "istek_notu", False) and t.katalog_kodu is None and t.niyet != "red" and (t.niyet != "onay" or not _acik_plan_var(k)) and not k.d.get("cati_adimi") and not k.d.get("standart_adimi"):
        secim = _cumlecikte_ev(metin, katalog, (k.d.get("secenek_seti") or {}).get("adaylar") or [] if _set_acik(k) else [],
                               str((k.d["son_is_emri"].get("talep") or {}).get("kaynak") or "") if _acik_plan_var(k) else None)
        if secim and _acik_plan_var(k) and not _set_acik(k) and \
                Katalog.taban_kod(secim[0]) == Katalog.taban_kod(str((k.d["son_is_emri"].get("talep") or {}).get("kaynak") or "")):
            return _bitir(k, Karar(eylem="cevapla", gerekce="açık planın kendi evi", butonlar=_plan_dugmeleri(k.d["son_is_emri"]),
                                   mesaj=f"{SC.gosterim(katalog.aday(secim[0]) or {'kod': secim[0]})} planınız yukarıda; resmi ve PDF'i duruyor. Uygunsa \"Onayla\" düğmesine basın. "
                                         "Değişiklik varsa tek cümleyle yazın (örn. \"mutfak penceresi 120x120 olsun\")."))
        if not secim and _set_acik(k) and (secim := _kart_evine_istek(k, t, metin, katalog)):
            t = t if t.pencereler or t.varyantlar else t.model_copy(update={"varyantlar": [Varyant(
                tur="pencere_degistir", aciklama=f"pencereler {_olculer_metin(metin)[0]} olsun", parametreler={"yeni": _olculer_metin(metin)[0]})]})
        if secim:
            kod, birakti = secim
            k.not_dus("kural", f"cümlecikte ev seçimi: {kod}")
            t = Talep(niyet="yeni_talep", guven=t.guven, ozet=f"{kod} seçildi", katalog_kodu=kod) if birakti else \
                t.model_copy(update={"niyet": "yeni_talep", "katalog_kodu": kod, "belirsizlikler": []})
            if birakti:
                metin = f"{kod} olsun"
    # Bayi deneyimi tur 3 (S16): "PA-06 fiyatı ne" genel fiyat cümlesi alıyor, plan açılmıyordu. Yalnız bir model kodu ve fiyat sorusu
    # taşıyan mesaj (açık set ya da açık plan yokken) o modelin seçimidir; cevabın sonuna fiyat cümlesi eklenir (S02 gibi, K18).
    if (_set_acik(k) or not _acik_plan_var(k)) and (t.katalog_kodu is None or t.niyet != "yeni_talep"):
        kod = _kodlu_fiyat_sorusu(metin, katalog)
        if kod and (t.katalog_kodu is None or str(Katalog.kod_normalize(t.katalog_kodu) or "").upper() == kod):
            k.not_dus("kural", f"mesajda model kodu ve fiyat sorusu: {kod}")
            t = t.model_copy(update={"niyet": "yeni_talep", "katalog_kodu": kod, "belirsizlikler": []})
            k.fiyat_notu = True
    # BK-29 tur 9 (v2026.11.15b canlı, adım 5): kodun yanında müşteri adı da yazılınca ("PA-04, müşteri Ayşe Kaya", "PA-04 olsun,
    # müşteri Ayşe Kaya") LLM mesajı "diğer" ya da "onay" okuyor, plan gelmiyordu ("Anlayamadım", "Onaylanacak açık bir plan
    # görünmüyor"). Mesaj yalnız bir model kodu, seçim sözcükleri ve "müşteri <ad>" parçasıysa o modelin seçimidir ve ad müşteri adıdır
    # (K18). LLM kodu ve adı doğru okuyup "yeni talep" dediyse dokunulmaz. Açık planın üstüne yazılan mesaj bugünkü yoldan gider.
    if (_set_acik(k) or not _acik_plan_var(k)) and not (t.niyet == "yeni_talep" and t.katalog_kodu and t.musteri and t.musteri.ad):
        kod, ad = _kod_ve_musteri(metin, katalog, t.musteri.ad if t.musteri else None)
        if kod and t.katalog_kodu and str(Katalog.kod_normalize(t.katalog_kodu) or "").upper() != kod:
            kod = None                                           # LLM başka bir kod okudu: karışmaz, bugünkü yol
        if kod:
            k.not_dus("kural", f"mesajda model kodu ve müşteri adı: {kod}")
            t = t.model_copy(update={"niyet": "yeni_talep", "katalog_kodu": kod, "belirsizlikler": [],
                                     "musteri": (t.musteri or Musteri()).model_copy(update={"ad": ad})})

    # D-01: askıda "yeni talep mi, önceki taslağın değişikliği mi?" sorusu varken gelen mesaj. Yalnız kısa ve saf bir cevap
    # ("yeni", "değişiklik", "önceki taslağın değişikliği") cevap sayılır; o zaman soruyu doğuran mesaj (bekletilen talep ve
    # bayinin o mesajdaki sözü) seçilen yola göre işlenir, LLM'in bu kısa cevaba verdiği niyete bakılmaz.
    eski_taslak_cevabi = None
    if k.d.get("son_soru_alani") == ESKI_TASLAK_SORUSU and k.d.get("bekleyen_talep") and bayi is not None:
        kodlar, kalan_metin = _model_kodlari_ve_kalan(metin, katalog)
        bekleyen_kod = Katalog.kod_normalize(k.d["bekleyen_talep"].get("katalog_kodu") or k.d["taslak"].get("katalog_kodu"))
        if time.time() - (k.d.get("bekleyen_zamani") or 0) > ESKI_SORU_SN:
            _bekleyeni_birak(k); k.d.pop("eski_taslak_soru", None)          # çok eski soru: normal akış
        elif t.niyet == "onay":
            return _eski_taslak_sor(k)       # "tamam/onay" bu sorunun cevabı değil; eski plan onaylanmaz, bekletilen mesaj düşmez
        elif t.niyet == "red":               # iptal yalnız bekletilen mesajı iptal eder; eski taslağa dokunulmaz
            bekleyen = _bekleyeni_birak(k); k.d.pop("eski_taslak_soru", None)
            return _bitir(k, Karar(eylem="cevapla", gerekce="bekletilen mesaj iptal edildi (D-01)",
                                   mesaj=f"Bekleyen mesajınızı («{_kisalt(bekleyen)}») iptal ettim; önceki taslağınız olduğu gibi duruyor."))
        elif any(Katalog.taban_kod(c) != Katalog.taban_kod(bekleyen_kod) for c in kodlar):   # İE-08: aynı tabanlı varyant başka model değil
            k.bekleyen_not = _dusen_not(_bekleyeni_birak(k))                # başka model kodlu yeni mesaj: normal akış
        else:
            # aynı model kodu cevabın parçası olabilir ("P6001 yeni", "P6001 değişiklik"): kod çıkarılıp kalan değerlendirilir
            cevap, saf, deneme = _eski_taslak_cevabi(kalan_metin)
            if cevap and saf:
                eski_taslak_cevabi = cevap
                bekleyen_metin = k.d.get("bekleyen_metin")
                t = Talep.model_validate(k.d["bekleyen_talep"])
                metin = bekleyen_metin or metin
                _bekleyeni_birak(k); k.d.pop("eski_taslak_soru", None)
                if cevap == "yeni":
                    k.sifirla()
                    t = t.model_copy(update={"niyet": "yeni_talep"})
                else:
                    t = t.model_copy(update={"niyet": "revizyon" if k.d.get("son_is_emri") else "yeni_talep"})
                k.kullanilan_talep = t
                k.not_dus("kural", f"eski taslak sorusunun cevabı: {cevap}")
            elif not deneme and (_icerikli(t) or len((metin or "").split()) > 6):
                k.bekleyen_not = _dusen_not(_bekleyeni_birak(k))            # cevap denemesi yok, yeni bir istek: normal akış
            else:
                return _eski_taslak_sor(k)          # anlaşılmadı, olumsuz, iki cevap birden ya da cevap + ek istek: yinele

    # 0) yalnız kayıtlı bayiler
    if bayi is None:
        return _bitir(k, Karar(eylem="yonlendir", gerekce="kayıtsız numara",
                                mesaj="Bu hat PortatifEv'in kayıtlı bayilerine hizmet verir. Kayıt ve bilgi için lütfen Lokman Bey ile iletişime geçin."))
    ad = bayi.get("ad", "")
    # İE-08 8b M5 (D-06): selamda önce kartın hitabı; ad numaraya düşmüşse (kanal gelen_bayisi) numara yazılmaz
    hitap = str(bayi.get("hitap") or "").strip() or ("" if (not ad or str(ad) == str(bayi.get("numara") or "") or str(ad).isdigit()) else str(ad))

    # İE-42 (D-94): plan onaylandı, çatı seti açık. Çatı seçimi okunur (evin çatısı → onay; başka çatı → aynı plan yeni çatıyla);
    # çatı sözü olmayan istek seti kapatır ve bugünkü yoldan gider.
    t, cati_karari = _cati_adimi(k, t, metin, katalog)
    if cati_karari is not None:
        return cati_karari
    if getattr(k, "cati_adimi_metni", None):          # onay ya da soru sözüyle çatı seçimi: revizyon yalnız çatıyı okur
        metin = k.cati_adimi_metni

    # WhatsApp bayi deneyimi tur 1 (28 Kasım 2026, S13): yalnız teşekkür ya da veda ("teşekkürler", "sağolun hocam", "kolay gelsin")
    # "Anlayamadım" alıyordu. Nezaketle cevaplanır; planı olan bayiye planın durumu söylenir, konuşma değişmez (K18: bayinin sözü).
    if _yalniz_tesekkur(metin):
        durum = _plan_durumu_cevabi(k)
        return _bitir(k, Karar(eylem="cevapla", gerekce="teşekkür",
                                mesaj="Rica ederim. " + (durum or "Yeni plan için model kodu ya da ölçü yazmanız yeterli.")))
    # S02: "8x10 prefabrik ev ne kadar" niyet "soru" okunuyor, bayinin yazdığı ölçü düşüyordu. Fiyat sorusuyla gelen talep bilgisi
    # (bu mesajda yazılı ölçü, m² ya da oda programı; açık plan yokken) talep sayılır; cevabın sonuna fiyat cümlesi eklenir.
    if t.niyet == "soru" and not k.d.get("son_is_emri") and _fiyat_sorusu(metin) and _mesajda_talep_bilgisi(t, metin):
        t = t.model_copy(update={"niyet": "yeni_talep"})
        k.fiyat_notu = True

    # İE-50 (canlı deneme, 26–27 Aralık 2026): "daha küçüğü yok mu", "65 metrekare olabilir mi", "iki planın farkı ne", "kaç metrekare",
    # "3 gündür teklif bekliyorum" aynı fiyat cümlesini alıyordu. Bayinin sözü okunur (K18), cevap ev kaydından yazılır.
    geri = _onceki_hale_don(k, t, bayi, katalog, metin) or _kapatma_sorusu(k, t, metin, katalog) or _bekletme_cevabi(k, t, metin) or _sevk_yeri_sozu(k, t, metin) or _adet_sozu(k, t, metin)
    if geri is not None:
        return geri
    if getattr(k, "pencere_tamam", ""):                        # "salonda 2 pencere olsun": odada zaten 2 pencere var
        return _bitir(k, Karar(eylem="cevapla", gerekce="pencere sayısı planda zaten var", mesaj=k.pencere_tamam, butonlar=_plan_dugmeleri(k.d["son_is_emri"])))
    birakilan, kalan = _nottan_vazgec(k, t, metin)
    if birakilan and not kalan:
        ie = k.d["son_is_emri"]
        return _bitir(k, Karar(eylem="cevapla", gerekce="nottan vazgeçildi", butonlar=_plan_dugmeleri(ie),
                               mesaj=f"{birakilan} Planınız ({ie.get('is_emri_no')} r{int(ie.get('revizyon') or 1):02d}) olduğu gibi duruyor."))
    if birakilan:                                              # mesajın kalanı ("kapı önden mi giriyor") bugünkü yoldan cevaplanır
        t = t.model_copy(update={"varyantlar": [v.model_copy(update={"aciklama": kalan}) if CO.norm(v.aciklama) == CO.norm(metin) else v for v in t.varyantlar]})
        k.bekleyen_not, metin = birakilan + " ", kalan
    t, sohbet = _sohbet_sozu(k, t, metin, katalog)
    if sohbet is not None:
        return sohbet
    _talepte_adet(k, t, metin)

    # 1) niyete göre
    if t.niyet == "selam":
        return _bitir(k, Karar(eylem="cevapla", gerekce="selam",
                                mesaj=f"Merhaba{(' ' + hitap) if hitap else ''}. Hangi model ya da ölçü için ön onay planı hazırlayalım? Örnek: {ORNEK_METNI}."))
    if t.niyet in ("diger", "soru", "red") and k.d["asama"] in ("onay_bekliyor", "uretildi", "revizyon") and k.d.get("son_is_emri") \
            and _iptal_olumsuz_sozu(metin):
        # BK-29 tur 6 (tur 5 canlı madde 10): "iptal etmeyin" canlıda "diğer" okunuyor, "Anlayamadım" ve [Talep formu] gidiyordu.
        # Niyet "red" gelince verilen cevabın aynısı (tur 5): talep kapanmaz, değişiklik sorulur. "Neyi değiştirelim?" açıkken
        # niyet "red" okunan "iptal etmeyin" de talebi kapatmaz (olumsuz söz iptal değildir, K21).
        k.d["asama"] = "revizyon"
        return _bitir(k, Karar(eylem="sor", soru_alani="revizyon_ne", gerekce="plan reddedildi",
                                mesaj="Anladım. " + _neyi_degistirelim(k, katalog) + (_BASKA_EV_SOZU if getattr(k, "istek_notu", False) else "")))
    if k.d.get("son_is_emri") and _musteriye_gonderme_sorusu(metin):
        # D-172 (bayi deneyimi tur 2, S09): "bu planı müşteriye gönderebilir miyim" cevapsız kalıyordu (plan durumu ve teklif cümlesi).
        durum = _plan_durumu_cevabi(k)
        return _bitir(k, Karar(eylem="cevapla", gerekce="genel soru: müşteriye gönderme",
                                mesaj="Evet, plan görselini ve PDF'i müşterinize gönderebilirsiniz. PDF'te \"TASLAK\" yazar."
                                      + ((" " + durum.split(". ")[0] + ".") if durum else "")))
    if _acik_plan_var(k) and not k.d.get("cati_adimi") and not getattr(k, "cati_secimi", None) and not _set_acik(k) \
            and _plan_yeniden_istegi(metin):
        # Bayi deneyimi tur 3 (S19, S20): "pdf açılmıyor", "planı tekrar gönderir misin" "Anlayamadım" ya da plan durumu alıyordu, dosya
        # gitmiyordu. Son planın görseli ve PDF'i yeniden gönderilir (kanal `worker.plan_yeniden_satirlari`); konuşma ve plan değişmez.
        return _plani_yeniden_gonder(k)
    if t.niyet == "soru":
        plan_cevabi = _plan_durumu_cevabi(k)                    # BK-29 tur 6 (pano 212, C7): açık ya da onaylı planı olan bayiye planı söylenir
        if plan_cevabi:
            return _bitir(k, Karar(eylem="cevapla", gerekce="genel soru: plan durumu", mesaj=plan_cevabi))
        if getattr(k, "istek_notu", False) and not _fiyat_sorusu(metin) and not re.search(r"\bteslim\w*|\bkac (?:gun|hafta|ay)\w*|\bne zaman\b|\bsure\w*|\bteklif\w*|\bode\w*|\btaksit\w*|\bpesin\w*", CO.norm(metin)):
            k.patrona_soru = (metin or "").strip()             # fiyat sorulmadı: fiyat cümlesi yazılmaz (canlı, 27 Aralık 2026 04:52–04:54)
            return _bitir(k, Karar(eylem="cevapla", gerekce="genel soru: Lokman'a iletildi",
                                    mesaj=SCV.ILETTIM + (" Evler yukarıda duruyor." if _set_acik(k) else " Plan için oda sayısını ya da m² yazın (örn. \"2+1, 85 m²\").")))
        ek = " Açık bir plan talebiniz devam ediyor; ölçü/model bilgisini yazınca planı hazırlarım." if k.d["asama"] == "topluyor" else ""
        return _bitir(k, Karar(eylem="cevapla", gerekce="genel soru",
                                mesaj="Fiyat, süre ve teslim bilgisi ön onaylı planın ardından teklifle gelir. Plan için model kodu ya da ölçü/oda programı yazmanız yeterli." + ek))
    if t.niyet == "diger" and _acik_plan_var(k) and not _set_acik(k):      # İE-50: açık planda yeni talep örneği karışıklık yapıyordu
        ie = k.d["son_is_emri"]
        if getattr(k, "istek_notu", False) and len(re.findall(r"[^\W\d_]{2,}", metin or "")) >= 3:
            # Açık planın bayisi cümle yazdı, kural okuyamadı ("çocuklar yazın gelecek ona göre"): Lokman'a gider, "Anlayamadım" yazılmaz
            k.patrona_soru = (metin or "").strip()
            return _bitir(k, Karar(eylem="cevapla", gerekce="anlaşılmadı: Lokman'a iletildi", butonlar=_plan_dugmeleri(ie),
                                    mesaj=MESAJ_ILETILDI.format(no=ie.get("is_emri_no"), rev=int(ie.get("revizyon") or 1))))
        return _bitir(k, Karar(eylem="cevapla", gerekce="anlaşılmadı",
                                mesaj=f"Anlayamadım. Açık planınız {ie.get('is_emri_no')} r{int(ie.get('revizyon') or 1):02d}. Değişikliği tek cümleyle yazın "
                                      "(örn. \"mutfak penceresi 120x120 olsun\"). Başka ev için kodunu yazın (örn. \"PA-54\")."))
    if t.niyet == "diger" and _set_acik(k) and getattr(k, "istek_notu", False) and (k.d["secenek_seti"].get("adaylar") or []):
        # kartlar açıkken okunamayan söz ("33 ün mutfağı küçük"): yeni talep örneği karışıklık yapıyordu
        return _bitir(k, Karar(eylem="cevapla", gerekce="anlaşılmadı: evler açık",
                                mesaj=f"Anlayamadım. Evler yukarıda duruyor. Beğendiğiniz evin kodunu yazın (örn. \"{SC.gosterim(k.d['secenek_seti']['adaylar'][0])}\"). "
                                      "Başka ev için m² ve oda sayısını yazın (örn. \"3+1, 100 m²\")."))
    if t.niyet == "diger":
        return _bitir(k, Karar(eylem="cevapla", gerekce="anlaşılmadı",
                                mesaj=f"Anlayamadım. Ön onay planı için model kodu (örn. P6001) ya da ölçü ve oda programı (örn. \"{ORNEK_PREFABRIK}\") yazabilirsiniz."))
    if t.niyet == "onay":
        if k.d["asama"] == "onay_bekliyor" and k.d.get("son_is_emri"):
            if _zayif_onay(metin) or (getattr(k, "istek_notu", False) and not _ACIK_ONAY.search(CO.norm(metin))):      # bayi deneyimi tur 1 (S10): yalnız "tamam" onay sayılmaz, düğmeyle sorulur
                return _onay_sorusu(k)
            cati = _onay_cati_seti(k, katalog)                 # İE-42 (D-94): çatı seçenekli evde onaydan sonra çatı seti
            if cati is not None:
                return cati
            return _onay_kaydet(k, katalog)
        if getattr(k, "istek_notu", False) and _set_acik(k) and (k.d["secenek_seti"].get("adaylar") or []):
            return _bitir(k, _hangi_ev(k.d["secenek_seti"]))   # kartlar açıkken okunamayan onay sözü (canlı, 27 Aralık 2026 05:18)
        return _bitir(k, Karar(eylem="cevapla", gerekce="onaylanacak plan yok",
                                mesaj="Onaylanacak açık bir plan görünmüyor. Yeni plan için model kodu ya da ölçü yazabilirsiniz."))
    if t.niyet == "red":
        if k.d["asama"] == "topluyor" and k.d.get("son_soru_alani") in PENCERE_SORULARI and k.d.get("son_is_emri") and not _iptal_sozu(metin):
            # İE-50: açık planın pencere sorusuna "yok, vazgeçtim" ya da "beğenmedim": soru düşer, plan ölmez ("Talep kapatıldı" geliyordu)
            k.d["taslak"] = json.loads(json.dumps(k.d.get("plan_taslagi") or k.d["taslak"]))
            for a in ("pencere_secim", "pencere_mahal_sorusu", "pencere_islem_sorusu"):
                k.d.pop(a, None)
            k.d["son_soru_alani"], k.d["asama"] = None, "onay_bekliyor"
        if k.d["asama"] in ("onay_bekliyor", "uretildi") and not _iptal_sozu(metin):
            k.d["asama"] = "revizyon"
            return _bitir(k, Karar(eylem="sor", soru_alani="revizyon_ne", gerekce="plan reddedildi",
                                    mesaj="Anladım. " + _neyi_degistirelim(k, katalog) + (_BASKA_EV_SOZU if getattr(k, "istek_notu", False) else "")))
        k.sifirla()
        return _bitir(k, Karar(eylem="cevapla", gerekce="iptal", mesaj="Talep kapatıldı. Yeni bir plan istediğinizde yazmanız yeterli."))

    # 2) yeni_talep / revizyon
    kapanmis = t.niyet == "yeni_talep" and k.d["asama"] in ("uretildi", "onay_bekliyor", "onaylandi", "yonlendirildi")
    # Bayi açıkça yeni talep dediyse ("yeni talep", "yeni bir ev", "başka müşteri için") süre ne olursa olsun eski taslak kapanır.
    if eski_taslak_cevabi is None and t.niyet in ("yeni_talep", "revizyon") and k.d["taslak"] and _acik_yeni_talep(metin):
        k.sifirla(); k.not_dus("kural", "açık yeni talep sözü: önceki taslak kapandı")
        t = t.model_copy(update={"niyet": "yeni_talep"}); kapanmis = False
    # İE-08: aynı tabandaki varyant (Ç8801 → Ç8801K, çatı seçeneği) başka model değildir; seçenek setinden seçim konuşmayı sıfırlamaz
    baska_model = bool(t.niyet == "yeni_talep" and t.katalog_kodu and k.d["taslak"].get("katalog_kodu")
                       and Katalog.taban_kod(t.katalog_kodu) != Katalog.taban_kod(k.d["taslak"]["katalog_kodu"]))
    # D-01: mesaj eski bir taslağa eklenecekse ve taslak ESKI_TASLAK_SN'den eskiyse, model koduyla başlayan mesajda tahmin
    # edilmez, sorulur (22.09: 3,5 saat sonra gelen "P6001 …" eski aynalı taslağın revizyonu sayılmıştı).
    if eski_taslak_cevabi is None and t.niyet in ("yeni_talep", "revizyon") and k.d["taslak"] and not kapanmis \
            and not baska_model and not getattr(k, "cati_secimi", None) and _eski_taslak(k) and _model_koduyla_basliyor(metin, katalog):
        return _eski_taslak_sor(k, t, metin)
    k.d.pop("eski_taslak_soru", None)
    if t.niyet == "revizyon" and k.d.get("son_is_emri"):
        k.d["revizyon"] += 1
        if k.d["revizyon"] > MAX_REVIZYON and not (getattr(k, "cati_secimi", None) and not getattr(k, "cati_ek", False)):
            # İE-42: onaydan sonraki çatı seçimi revizyon hakkına takılmaz; çatıyla gelen öteki istek takılır (hakem tur 6, D3)
            celik_mi = ((k.d["son_is_emri"].get("yapi") or {}).get("sistem") == "celik")      # İE-08 PR-2b (Lokman, 12.10): mühendis incelemesi
            return _bitir(k, Karar(eylem="yonlendir", gerekce="revizyon sınırı",
                                    mesaj=f"Bu plan için {MAX_REVIZYON} revizyon hakkı doldu" + ("; plan mühendis incelemesine alındı. " if celik_mi else ". ") + YONLENDIRME))
    elif kapanmis:
        k.sifirla()  # önceki proje kapandı ya da insana devredildi; yeni talep
    elif baska_model:
        k.sifirla()  # başka bir modele geçti
    # askıda kalan pencere sorusu cevaplanmadan başka bir istek geldiyse: pencere değişikliğini düşür, bayiye söyle
    dusen_not = ""
    if k.d.get("son_soru_alani") in ("pencere_mahal", "pencere_olcu") and not t.pencereler \
            and not any(v.tur.startswith("pencere") for v in t.varyantlar):
        # BK-29 PR-2: planı üreten taslak varsa yalnız askıdaki istek düşer (eski revizyonların pencereleri kalır); odası sorulan
        # pencere varyantı da düşer (kalınca her mesajda aynı soru yineleniyordu: 13 Kasım denetimi, "Oda 1")
        pt = k.d.get("plan_taslagi")
        if isinstance(pt, dict):
            k.d["taslak"]["pencereler"] = json.loads(json.dumps(pt.get("pencereler") or []))
        else:
            k.d["taslak"].pop("pencereler", None)
        k.d["taslak"]["varyantlar"] = [v for v in k.d["taslak"].get("varyantlar") or [] if v.get("tur") != "pencere_degistir"]
        k.d.pop("pencere_mahal_sorusu", None); k.d["son_soru_alani"] = None
        dusen_not = "Önceki pencere değişikliğini netleştirmediğiniz için uygulamadım; isterseniz sonra ekleriz. "
    # İE-25 (geometri hakemi bulgu 5; ikinci tur 1–2): çatı seti açıkken gelen m², dış ölçü, oda, kat ya da yapı türü değişikliği sessizce
    # düşmez: çatı seti "eskidi" kapanır (eski düğmesi geçmez), seçilen model bırakılır, talep yeni bilgisiyle yeniden okunur (yeni set, soru
    # ya da plan üretimi). Çatı seçimi ve bayinin yazdığı model kodu bunun dışında. Üçüncü tur: LLM'in bağlamdan yinelediği kod (mesajda
    # yazılı değil; K18, `_celik_dali` ilkesi) değişikliği gizlemez ve taslağa geri yazılmaz (1); değişimin kaynağı ya da olumsuz cümledeki
    # kod da seçim değildir ("Ç8801 yerine 100 m² olsun", "Ç8801 olmasın, 3+1 olsun"; dördüncü tur); yeni dış ölçü taslaktaki eski m²'nin,
    # yeni m² eski dış ölçünün yerine geçer (3); tek kenar da değişikliktir (4).
    st0 = k.d.get("secenek_seti") or {}
    if st0.get("durum") == "acik" and st0.get("tur") == "cati_varyanti" and t.niyet in ("yeni_talep", "revizyon") \
            and not _secim_kodlari(metin, katalog):
        taban0 = katalog.aday(next((a.get("kod") for a in st0.get("adaylar") or [] if a.get("sira") == 1), None))
        if _talep_bilgisi_degisti(k.d["taslak"], t, taban0):
            st0["durum"] = "eskidi"
            k.d.setdefault("eski_setler", []).append(st0)
            k.d["eski_setler"] = k.d["eski_setler"][-5:]
            ts0 = k.d["taslak"]
            ts0.pop("katalog_kodu", None)
            yeni_olcu = t.dis_olcu is not None and bool(t.dis_olcu.en_m or t.dis_olcu.boy_m)
            if yeni_olcu and t.alan_m2 is None:
                ts0.pop("alan_m2", None)
            elif t.alan_m2 is not None and not yeni_olcu:
                ts0.pop("dis_olcu", None)
            t = t.model_copy(update={"katalog_kodu": None})
            k.not_dus("kural", "çatı seti açıkken talep bilgisi değişti: set eskidi, talep yeniden okundu")
    if not getattr(k, "cati_secimi", None):           # İE-42: çatı setinden seçilen kod bayinin seçimidir (sıra sözü, etiket, numara)
        t = _yinelenen_kodu_birak(k, t, metin, katalog)
    t = _secim_kopyasini_birak(k, t, katalog)
    t = _toplu_pencere(k, t, metin)
    t = _pencere_varyantlarina_soz_isle(t, k.toplu_soz or metin)    # G-3/G-4 (29.09): pencere değişikliği tek yoldan, B1 kurallarıyla
    yp_komut = []
    if getattr(k, "yarim_pano", False):              # İE-39 PR-2 (D-90): ayar `yarim_pano.acik`; kapalıyken bugünkü yol
        yp = _yarim_pano_sozu(k, t, metin, katalog)
        if isinstance(yp, Karar):
            return yp
        if yp is not None:
            t, yp_komut = yp
    t = _bayi_adi_musteri_degil(k, t, bayi, metin)   # BK-29 tur 7: LLM'in bağlamdan aldığı bayi adı müşteri adı değildir (K18)
    t = _kaplama_cumlesini_talebe_yaz(k, t, metin)   # İE-20 PR-11 eki (canlı K7): formdan sonra yazılan başka çatı kaplaması düşmez
    k.birlestir(t.model_dump())
    if yp_komut:
        k.d["taslak"]["yarim_pano"] = list(k.d["taslak"].get("yarim_pano") or []) + yp_komut
    _form_izi(k, t, metin or "")                  # İE-20 PR-6: prefabrik talep formunun önceliği ve ölçü izi taslakta
    k.d["asama"] = "topluyor"
    k.d["son_metin"] = (metin or "").strip()      # sıfırlama(lar)dan SONRA: kurallar bayinin bu mesajdaki sözünü okur
    # İE-08 A4 (kapanış incelemesi 13.10): çelik okuması yalnız BU mesajın LLM ipuçlarına bakar; taslakta biriken eski pencere/varyant
    # satırları (düşen, "hiçbiri" denen ya da cevapsız soru) sonraki isteği yönlendirmez. Konuşma kaydına yazılmaz (yalnız bu çağrıda;
    # müşteri bilgisi ikinci kez saklanmasın): bilgi alanları revizyonda tanınmayan cümlenin antet/tablo bilgisi olup olmadığını söyler.
    m = t.musteri.model_dump() if t.musteri else {}
    k.son_llm = {"pencere": bool(t.pencereler) or any(v.tur.startswith("pencere") for v in t.varyantlar),
                 "varyantlar": [v.model_dump(mode="json") for v in t.varyantlar],
                 "bilgi": {**{a: str(b) for a, b in (t.bina_ozellikleri or {}).items() if b},
                           **{a: str(m[a]) for a in ("ad", "sevk_adresi") if m.get(a)}}}
    ts = k.d["taslak"]
    # B1: bu mesajdan gelen pencere satırlarına bayinin BU mesajdaki sözü işlenir (değiştir / ekle / belirsiz). Kural sonraki
    # mesajlarda da bu kayda bakar; "ayna olsun" gibi sonraki bir revizyonun sözü eski pencere satırını yeniden yorumlamaz.
    # Aynı oda için yeni bir satır gelince o odanın eski satırları düşer: son söz geçerli (eski belirsiz satır yeniden sorulmaz).
    if t.pencereler:
        yeni_anahtarlar = {_pencere_anahtari(p) for p in t.model_dump()["pencereler"]}
        yeni_mahaller = {varyant._norm(a[0]) for a in yeni_anahtarlar}
        k.bu_mesaj_mahalleri = set(yeni_mahaller)
        ts["pencereler"] = [p for p in ts.get("pencereler") or []
                            if _pencere_anahtari(p) in yeni_anahtarlar or p.get("pencere_sira") is not None
                            or varyant._norm(_pencere_anahtari(p)[0]) not in yeni_mahaller]   # BK-29 PR-2: seçilmiş pencere kalır
        for p in ts["pencereler"]:
            if _pencere_anahtari(p) in yeni_anahtarlar and p.get("islem_kaynak") != "bayi cevabı" and p.get("pencere_sira") is None:
                p["soz_niyeti"] = _pencere_soz_niyeti(k.toplu_soz or metin, p.get("mahal"), p.get("olcu"))
                p["soz"] = (k.toplu_soz or metin or "").strip()[:300]   # BK-29 PR-2: "Hangi pencere?" bu sözden okunur (sonraki cevap mesajından değil)
    if dusen_not:
        ts["_on_not"] = dusen_not

    # 2a) katalog modeli ya da aday (İE-04: aday kaydındaki şablon; seçim açık seçenek setini kapatır)
    if ts.get("katalog_kodu"):
        aday = _aday_bul(k, katalog, ts["katalog_kodu"])          # İE-14: üretilen plan ("YENI-…") konuşmadaki kayıttan
        model = katalog.bul(ts["katalog_kodu"])
        if aday is None and model is None:
            return _soru(k, "katalog_kodu", f"Katalogda \"{ts['katalog_kodu']}\" kodlu model bulamadım. Kodu kontrol eder misiniz? (örn. P6001, Ç8201, Ç8801)")
        if aday is not None and aday.get("motor") == "genel":      # İE-08 A2/A3: çelik aday (genel motor): çatı seçenekleri ya da r01
            return _celik_dali(k, bayi, katalog, aday, ts)
        kod = aday["kod"] if aday else model["code"]
        cati_istegi = None
        if aday is not None and aday.get("motor") != "genel":
            cati_istegi = getattr(k, "cati_secimi", None)           # İE-42: onaydan sonraki çatı setinden seçim; söz yeniden okunmaz
            if cati_istegi:
                ts["varyantlar"] = [v for v in ts.get("varyantlar") or [] if v.get("tur") != "cati_degistir"]
            else:
                cati_istegi = _prefabrik_cati_istegi(k, katalog, aday, ts)  # İE-37 (hakem): çatı sözü ve açık çatı seti bayinin sözünden
            if isinstance(cati_istegi, Karar):
                return cati_istegi
            if cati_istegi:
                aday, kod = katalog.aday(cati_istegi), cati_istegi
                ts["katalog_kodu"] = kod
        # İE-42 (D-94; Lokman 14 Kasım 2026): çatı seçenekli evde çatı yazılmadıysa plan evin kendi çatısıyla çizilir; çatı seti plan
        # onaylanınca gelir (`_onay_cati_seti`). İE-37'deki "plan seçilince çatı seti" kalktı.
        yol = katalog.sablon_yolu(kod)
        if yol is None:
            return _bitir(k, Karar(eylem="yonlendir", gerekce="şablon kodlanmamış",
                                    mesaj=f"{Katalog.kisa(model) if model else kod} katalogda kayıtlı; çizim şablonu sisteme henüz işlenmedi. " + YONLENDIRME))
        _seti_kapat(k, kod)
        return _is_emri_uret(k, bayi, katalog, json.loads(yol.read_text(encoding="utf-8")), kod, ts)

    # 2b) serbest talep — zorunlu: oda programı + (dış ölçü | pano | alan)
    cok_kat = _cok_katli_prefabrik(k, katalog, ts, metin)             # BK-29 tur 6 (pano 213, A12): iki kat prefabrikte soru sorulmaz, ilk cevapta söylenir
    if cok_kat is not None:
        return cok_kat
    if not ts.get("oda_programi") and getattr(k, "istek_notu", False):
        ts["oda_programi"] = k.d["taslak"]["oda_programi"] = SCV.oda_sayisi(metin)      # "2 oda bir toplantı odası" → 2+1
        odalar = [] if ts["oda_programi"] or ts.get("yapi_turu") == "celik" and not getattr(k, "oncelik_sorulmaz", False) else SCV.oda_programlari(metin)
        if len(odalar) == 1:                                    # "köydeki arsaya 2 odalı ucuz bişey" (canlı, 27 Aralık 2026 04:23)
            ts["oda_programi"] = k.d["taslak"]["oda_programi"] = odalar[0]
        elif len(odalar) == 2 and (kr := _karisik_kartlar(k, katalog, ts, odalar)) is not None:
            return kr
    if not ts.get("oda_programi") and getattr(k, "istek_notu", False) and (m := _BASKA_BINA.search(CO.norm(metin))):
        # "şantiye için yemekhane lazım 200 m2": ev değildir, oda sorulmaz; talep Lokman'a gider, çizim istenir
        ayri = re.search(r"\bbungalov\w*|\bher biri ayri\b|\bayri ayri\b|\bmustakil\w*|\btek tek\b", CO.norm(metin))
        if ayri and m.group(1) in ("otel", "motel", "pansiyon", "apart") and (kr := _baska_evler(k, katalog, "en_kucuk")) is not None:
            k.patrona_soru = (metin or "").strip()             # "otel yapıyoruz 12 oda bungalov tarzı her biri ayrı" (canlı, 27 Aralık 2026 04:49)
            kr.mesaj = "Her odayı ayrı bir küçük ev olarak okudum. Talebinizi Lokman Bey'e ilettim. " + (kr.mesaj or "")
            return kr
        k.patrona_soru = (metin or "").strip()
        ad = _BINA_ADI.get(m.group(1), m.group(1).capitalize())
        return _bitir(k, Karar(eylem="cevapla", gerekce="ev olmayan bina: Lokman'a iletildi",
                               mesaj=f"{ad} için hazır planımız yok. Talebinizi Lokman Bey'e ilettim. Elinizde çizim varsa fotoğrafını gönderin."))
    if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and ts.get("yapi_turu") != "celik":
        olcu = ts.get("dis_olcu") or {}
        m2 = float(ts["alan_m2"]) if ts.get("alan_m2") else round(float(olcu["en_m"]) * float(olcu["boy_m"]), 1) if olcu.get("en_m") and olcu.get("boy_m") else None
        if (m2 is not None and m2 < 0.75 * _en_kucuk_m2(katalog)) or (m2 is None and not ts.get("oda_programi") and _KULUBE.search(CO.norm(metin))):
            return _hazir_plan_yok(k, katalog, ts, metin, m2)
    if not ts.get("oda_programi"):
        if getattr(k, "oncelik_sorulmaz", False) and ts.get("alan_m2") and float(ts["alan_m2"]) <= KUCUK_EV_M2 and ts.get("yapi_turu") != "celik":
            kucuk = _secenekler(k, katalog, ts)                # İE-50: "30 metrekare ofis": bu m²'de oda sayısı ayırt etmez, evler gösterilir
            if kucuk is None:
                evler = SC.tek_plan([a for a in katalog.gorunur_adaylar() if a.get("yapi_turu", "prefabrik") != "celik" and a.get("katalog_m2")])
                evler = sorted(evler, key=lambda a: (abs(float(a["katalog_m2"]) - float(ts["alan_m2"])), str(a["kod"])))[:SC.EN_COK_GORSEL]
                kucuk = _secenekler(k, katalog, ts, uygun=[{**a, "sira": i, "puan": None, "hesap": ""} for i, a in enumerate(evler, 1)],
                                    gerekce_on="küçük ev, en yakın: ",
                                    ilk=f"{_sayi(float(ts['alan_m2']))} m² için hazır planımız yok. En yakın evler aşağıda. Kendi çiziminiz varsa "
                                        "fotoğrafını gönderin; planı ondan hazırlarım.") if evler else None
            if kucuk is not None:
                return kucuk
        if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and ts.get("yapi_turu") != "celik" and not ts.get("alan_m2") and not ts.get("dis_olcu"):
            if SCV.kucuk_istek(metin) and (kr := _baska_evler(k, katalog, "en_kucuk")) is not None:
                kr.mesaj = "Oda sayısı yazmadınız; en küçük evlerden başladım. " + (kr.mesaj or "")          # "anneme küçük ev", "hobi bahçesine ufak bişey"
                return kr
        return _soru(k, "oda_programi", "Kaç oda istiyorsunuz? (örn. 2+1, 3+1, tek oda)")
    nx = ny = None
    if ts.get("yapi_turu") == "celik":
        # İE-08 A2: çelikte pano ızgarası ve GRID_SABLON yok (serbest aks, D-08); dış ölçü verildiyse alana çevrilir, aday kaydından
        # (yedi çelik model; kat süzgeci) seçenek seti; uyan yoksa bugünkü davranış (katalog önerisi metinle)
        alan = ts.get("alan_m2")
        if alan is None and ts.get("dis_olcu") and ts["dis_olcu"].get("en_m") and ts["dis_olcu"].get("boy_m"):
            alan = round(float(ts["dis_olcu"]["en_m"]) * float(ts["dis_olcu"]["boy_m"]), 1)
        if alan is None:
            return _soru(k, "dis_olcu", "Dış ölçü (kısa x uzun, metre) ya da yaklaşık m² verir misiniz?")
        saklandi = _celik_istek_sakla(k)                # set sunulurken mesajdaki değişiklik isteği seçilen modele işlenir (düşmez)
        secenek = _secenekler(k, katalog, {**ts, "alan_m2": alan, "pano": None}, ek_not=CELIK_ISTEK_NOTU if saklandi else "")
        if secenek is not None:
            return secenek
        if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False):      # çizim şablonu olmayan katalog adları önerilmez; çizilen evler gösterilir
            yakin = SC.yakin_adaylar(katalog, {**ts, "alan_m2": alan})
            if yakin:
                return _secenekler(k, katalog, {**ts, "alan_m2": alan, "pano": None}, uygun=SC.puanla(yakin, {**ts, "alan_m2": alan}, True), yakin=True,
                                   gerekce_on="tam uyan çelik yok, en yakın: ")
        if getattr(k, "plan_uretimi", False) and plan_uretimi_uygun(ts):
            # İE-14 (D-18): uyan banka modeli yok → yeni plan üretimi. Karar saf kalır: istek konuşmaya yazılır, LLM'i worker çağırır
            # (`kanal/worker.py`), sonucu `plan_sonucu` seçenek setine (yeni plan + bankadan en yakınlar) ya da "uygulayamadım"a çevirir.
            k.d["plan_istegi"] = {"talep": plan_talebi(ts, alan), "mesaj_id": getattr(k, "son_mesaj_id", None)}
            k.not_dus("kural", f"uyan çelik model yok: yeni plan üretimi istendi ({ts['oda_programi']}, {alan:g} m²)")
            return _bitir(k, Karar(eylem="cevapla", gerekce=PLAN_URETIMI,
                                   mesaj=f"{alan:g} m² {ts['oda_programi']} çelik için bankamızda uyan hazır model yok. Sizin için yeni bir "
                                         "plan taslağı hazırlıyorum; birkaç dakika sürebilir."))
        adaylar = katalog.yakin_modeller(float(alan), ts["oda_programi"], "celik", kat=ts.get("kat_sayisi"))
        if adaylar:
            liste = ", ".join(Katalog.kisa(m) for m in adaylar)
            return _soru(k, "model_veya_olcu", f"{alan:g} m² {ts['oda_programi']} çelik için katalog önerilerim: {liste}. Birini seçin ya da dış ölçü verin (örn. 8x7,5 m).")
        return _bitir(k, Karar(eylem="yonlendir", gerekce="çelikte uyan aday ve katalog modeli yok",
                                mesaj=f"Anladım: {ts['oda_programi']}, yaklaşık {alan:g} m² çelik. Bu tanıma uyan hazır model bulamadım; " + YONLENDIRME))
    if ts.get("pano") and ts["pano"].get("nx") and ts["pano"].get("ny"):
        nx, ny = float(ts["pano"]["nx"]), float(ts["pano"]["ny"])
    elif ts.get("dis_olcu") and ts["dis_olcu"].get("en_m") and ts["dis_olcu"].get("boy_m"):
        en, boy = sorted([float(ts["dis_olcu"]["en_m"]), float(ts["dis_olcu"]["boy_m"])])
        nx, ny = pano_sayisi(en, 20), pano_sayisi(boy, 10)
    elif ts.get("alan_m2"):
        # İE-04: aday kaydında uyan aday varsa seçenekler sunulur (öncelik sorusu bir kez); yoksa bugünkü davranış.
        secenek = _secenekler(k, katalog, ts)
        if secenek is not None:
            return secenek
        # D-172 (bayi deneyimi tur 2, S04 ve S14; Lokman, kart 28 Kasım 2026 21:12:17 UTC "Altısı da olsun"): ±%10 içinde plan yoksa dış
        # ölçü sorulmaz (cevap çıkmaza gidiyordu: aynı soru ya da "hazır yerleşim şablonu yok"). Aynı oda programının en yakın planları
        # sunulur (öncelik sorusu yok); o da yoksa talep PortatifEv'e iletilir.
        yakin = SC.yakin_adaylar(katalog, ts)
        if yakin:
            secenek = _secenekler(k, katalog, ts, uygun=SC.puanla(yakin, ts, getattr(k, "istek_notu", False)), yakin=True, gerekce_on="tam uyan plan yok, en yakın: ")
            if secenek is not None:
                return secenek
        adaylar = katalog.yakin_modeller(float(ts["alan_m2"]), ts["oda_programi"], ts.get("yapi_turu"), kat=ts.get("kat_sayisi"))
        if adaylar:
            liste = ", ".join(Katalog.kisa(m) for m in adaylar)
            return _soru(k, "model_veya_olcu", f"{ts['alan_m2']:g} m² {ts['oda_programi']} için katalog önerilerim: {liste}. Birini seçin ya da dış ölçü verin (örn. 8x7,5 m).")
        if k.d.get("son_is_emri"):
            # açık plan varken yönlendirme konuşmayı eski plana döndürür (BK-29 `_plani_acik_tut`); yeni talep bugünkü soruyla bekler
            return _soru(k, "dis_olcu", "Dış ölçüyü verir misiniz? (kısa kenar x uzun kenar, metre; örn. 7,5x9)")
        if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False):
            return _hazir_plan_yok(k, katalog, ts, metin, float(ts["alan_m2"]))
        return _bitir(k, Karar(eylem="yonlendir", gerekce="m² için plan yok",
                                mesaj=f"{ts['alan_m2']:g} m² {SC.oda_adi(ts['oda_programi'])} için hazır planımız yok. Talebinizi PortatifEv'e iletiyorum; size dönüş yapılacak."))
    else:
        kartlar = _oda_kartlari(k, katalog, ts, metin)         # İE-50: kart açıkken m² sorulmaz, evler hemen gösterilir
        if kartlar is not None:
            return kartlar
        if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and ts.get("yapi_turu") != "celik" and int(ts.get("kat_sayisi") or 1) == 1 and not k.d.get("son_is_emri"):
            return _hazir_plan_yok(k, katalog, ts, metin, None)     # "tek oda içinde banyo olsun 12 tane" (canlı, 27 Aralık 2026 04:50)
        return _soru(k, "dis_olcu", "Dış ölçü (kısa x uzun, metre) ya da yaklaşık m² verir misiniz?")

    W, H = dis_olcu_cm(nx, ny)
    anahtar = (nx, ny, ts["oda_programi"])
    if anahtar not in GRID_SABLON:
        if ts.get("olcu_formdan") and ts.get("alan_m2") and ts.get("pano"):
            # İE-20 PR-6 (Lokman, 13 Kasım 2026 21:26 UTC): prefabrik talep formu ölçüyü pano katına yuvarlar, alanı da yazar. Bu ölçüyle
            # birebir hazır plan çoğu ölçüde yoktur: seçenekler alana göre sunulur (bayi ölçüyü ön notta görür, `talep_formu.olcu_notu`).
            # Yalnız formdan gelen ölçüde (`_form_izi`); sohbette yazılan pano ölçüsü bugünkü gibi pano ızgarasıyla aranır.
            secenek = _secenekler(k, katalog, {**ts, "pano": None})
        else:
            secenek = _secenekler(k, katalog, {**ts, "alan_m2": None, "pano": {"nx": nx, "ny": ny}})     # İE-04: pano ızgarasıyla aday
        if secenek is not None:
            return secenek
    if anahtar in GRID_SABLON:
        ie = json.loads((ROOT / "is_emri" / GRID_SABLON[anahtar]).read_text(encoding="utf-8"))
        ts.setdefault("belirsizlikler", []).append(f"Grid {nx:g}x{ny:g} pano → onaylı örnek şablonu kullanıldı ({GRID_SABLON[anahtar]}).")
        return _is_emri_uret(k, bayi, katalog, ie, f"GRID-{nx:g}x{ny:g}", ts, on_bilgi=f"Dış ölçü {fmt_m(W)} x {fmt_m(H)} ({nx:g}x{ny:g} pano). ")
    # Bayi deneyimi tur 3 (S27): şablonu ve pano ızgarasında adayı olmayan dış ölçü ("9x12 3+1") çıkmaza gidiyordu ("hazır yerleşim
    # şablonu yok"). Dış ölçünün m²'siyle seçenek, o da yoksa aynı oda programının en yakın planları sunulur (D-172 madde 1 gibi).
    if ts.get("dis_olcu") and ts["dis_olcu"].get("en_m") and ts["dis_olcu"].get("boy_m") and not ts.get("olcu_formdan"):
        alan = round(float(ts["dis_olcu"]["en_m"]) * float(ts["dis_olcu"]["boy_m"]), 1)
        ts_m2 = {**ts, "alan_m2": alan, "pano": None,
                 "olcu_yazisi": f"{float(ts['dis_olcu']['en_m']):g} x {float(ts['dis_olcu']['boy_m']):g} m".replace(".", ",")}
        secenek = _secenekler(k, katalog, ts_m2, gerekce_on="dış ölçünün m²'siyle: ")
        if secenek is None:
            yakin = SC.yakin_adaylar(katalog, ts_m2)
            if yakin:
                secenek = _secenekler(k, katalog, ts_m2, uygun=SC.puanla(yakin, ts_m2, getattr(k, "istek_notu", False)), yakin=True,
                                      gerekce_on="dış ölçünün m²'siyle tam uyan plan yok, en yakın: ")
        if secenek is not None:
            return secenek
    if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and (ts.get("dis_olcu") or {}).get("en_m") and ts["dis_olcu"].get("boy_m"):
        return _hazir_plan_yok(k, katalog, ts, metin, round(float(ts["dis_olcu"]["en_m"]) * float(ts["dis_olcu"]["boy_m"]), 1))
    if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and ts.get("olcu_formdan") and ts.get("alan_m2"):
        # İE-50: talep formuyla gelen 1+1 45 m² "hazır yerleşim şablonu yok" ile bitiyordu; sohbetteki gibi en yakın evler gösterilir
        ts_m2 = {**ts, "pano": None}
        yakin = SC.yakin_adaylar(katalog, ts_m2)
        secenek = _secenekler(k, katalog, ts_m2, uygun=SC.puanla(yakin, ts_m2, True), yakin=True, gerekce_on="form ölçüsüne tam uyan plan yok, en yakın: ") if yakin else None
        return secenek or _hazir_plan_yok(k, katalog, ts_m2, metin, float(ts["alan_m2"]))
    # yerleşim üretici henüz yok → dürüst yönlendirme, ölçü teyidiyle
    return _bitir(k, Karar(eylem="yonlendir", gerekce="serbest yerleşim üretici v0.1'de yok",
                            mesaj=f"Anladım: {ts['oda_programi']}, dış ölçü {fmt_m(W)} x {fmt_m(H)} ({nx:g}x{ny:g} pano). Bu ölçüde hazır yerleşim şablonu yok; " + YONLENDIRME))


KAT_ADI = {2: "İki", 3: "Üç"}
_KAT_SOZU = re.compile(r"\b(iki|2|uc|3)\s*kat(li|lı)?\b|\b(dubleks|tripleks)\b")


def _sozdeki_kat(metin: str | None) -> int:
    """D-172: bayinin sözündeki kat sayısı ("iki katlı", "2 katlı", "dubleks" → 2; "üç katlı", "tripleks" → 3); yoksa 1."""
    m = _KAT_SOZU.search(_sozcuk_norm(metin or ""))
    if not m:
        return 1
    return 3 if (m.group(1) in ("uc", "3") or m.group(3) == "tripleks") else 2


def _cok_katli_prefabrik(k: Konusma, katalog: Katalog, ts: dict, metin: str | None = None) -> Karar | None:
    """BK-29 tur 6 (pano 213; kabul seti A12): iki katlı prefabrik planı çizilmiyor (şablon ve aday tek kat). Bot eskiden oda ve dış ölçü
    sorup sonra yönlendiriyordu; dış ölçü verilince tek katlı ızgara şablonuna da düşebiliyordu. Talep ilk cevapta PortatifEv'e iletilir.
    Katalogda bu kata uyan model varsa (alan ve oda programıyla) bugünkü öneri yolu kalır. Çelik bu kurala girmez (kat süzgeci ve
    yönlendirme `2b` çelik dalında). D-172 (bayi deneyimi tur 2, S12): yapı tipi yazılmamış iki katlı talep de ilk cevapta iletilir
    (çelik adayların hepsi tek kat); kat sayısı bayinin sözünden de okunur ("iki katlı", "dubleks"; K18)."""
    try:
        kat = int(ts.get("kat_sayisi") or 1)
    except (TypeError, ValueError):
        return None
    if kat < 2:
        kat = _sozdeki_kat(metin)
    if kat < 2 or ts.get("yapi_turu") == "celik":
        return None
    if ts.get("alan_m2") and ts.get("oda_programi") and \
            katalog.yakin_modeller(float(ts["alan_m2"]), ts["oda_programi"], ts.get("yapi_turu"), kat=kat):
        return None
    ad = KAT_ADI.get(kat, str(kat))
    return _bitir(k, Karar(eylem="yonlendir", gerekce=f"{kat} katlı prefabrik: plan çizilmiyor",
                            mesaj=f"{ad} katlı ev planını henüz çizemiyorum. Talebinizi PortatifEv'e iletiyorum; size dönüş yapılacak."))


def _celik_dali(k: Konusma, bayi: dict, katalog: Katalog, aday: dict, ts: dict) -> Karar:
    """İE-08 A2/A3 · çelik aday (genel motor). Açık seçenek setinden seçim ya da bayinin metninde çatı seçimi → r01; katalog modelinin
    çatı varyantları varsa ve çatı seçilmemişse numaralı çatı seti (katalog çatısı, K, L; tek görsel, 3 düğme; öncelik sorusu yok)."""
    st = k.d.get("secenek_seti")
    kod = str(aday["kod"]).upper()
    metin = k.d.get("son_metin")
    if str(getattr(k, "cati_secimi", None) or "").upper() == kod:   # İE-42: onaydan sonraki çatı setinden seçim; söz yeniden okunmaz
        k.d["taslak"]["katalog_kodu"] = aday["kod"]
        _seti_kapat(k, aday["kod"])
        return _celik_is_emri_uret(k, bayi, katalog, aday, ts)
    if aday.get("uretilen"):                                   # İE-14: yeni plan çatı varyantı taşımaz; setten seçim ya da revizyon → plan
        _seti_kapat(k, aday["kod"])
        k.d["uretilen_plan"] = aday                            # r3: setteki iki yeni plandan seçilen; revizyon ondan sürer
        return _celik_is_emri_uret(k, bayi, katalog, aday, ts)
    taban = katalog.aday(aday.get("referans_model")) if aday.get("referans_model") and not aday.get("varyantlar") else None
    kat_aday = taban if (taban and taban.get("varyantlar")) else aday
    # Kapanış incelemesi (13.10): seçim ve çatı yalnız BU mesajın sözünden (bayinin yazdığı kod, düğme metni, çatı cümlesi). Taslakta kalan
    # eski kod ("Ç8801" set açılırken yazılmıştı) ya da LLM'in bağlamdan yinelediği kod seçim sayılmaz: set açıkken "L olsun" ya da setin
    # kendi örneği "çatı K olsun" katalog çatısını seçiyordu. "veranda L olsun" çatı değildir (celik_okuma.cati_okumasi).
    # Geometri hakemi dördüncü tur: değişimin kaynağı olan kod ("Ç8801K yerine Ç8801L") seçim değildir; mesajda iki ayrı çatı seçeneği
    # (katalog çatısı dahil: "Ç8801K mi katalog çatısı mı?") ya da setten iki kod geçiyorsa seçim yoktur (kararsızlık; set yeniden sunulur).
    # Beşinci tur: çatı seçeneği taşıyan olumsuz cümle ("Ç8801L olmasın", "Ç8801K'dan Ç8801L'ye geçmeyelim") ve LLM'in seçtiği kodun
    # mesajda değişimin kaynağı olması ("Ç8801K'dan farklı bir çatı olsun") da kararsızlıktır: koddan çatı seçilmez.
    kaynak = {str(Katalog.kod_normalize(c) or "").upper() for c in CO.cati_kaynak_kodlari(metin)}
    mesaj_kodlari = [c for c in (str(Katalog.kod_normalize(x) or "").upper() for x in _model_kodlari_ve_kalan(metin, katalog)[0]) if c not in kaynak]
    mahaller = _aday_mahalleri(aday)
    secenekler = CO.cati_secenekleri(metin, mahaller, CO.norm(str(kat_aday.get("kod") or "")) or None)
    cati = CO.cati_okumasi(metin, kat_aday, mahaller)
    kararsiz = len(secenekler) > 1 or CO.cati_olumsuz(metin, mahaller) or (kod in kaynak and not cati)
    son0 = (k.d.get("son_is_emri") or {}).get("yapi") or {}
    if (getattr(k, "llm_degisiklik", None) or {}).get("durum") == "tamam" and son0.get("sistem") == "celik" \
            and Katalog.taban_kod(son0.get("kod")) == Katalog.taban_kod(kod):            # hata dönen okuma kural okumasını ezmez
        cati, kararsiz = _llm_cati(k, katalog, aday), False      # İE-14 PR-3: revizyonda çatı LLM-önce okumadan (kod denetler)
    if st and st.get("durum") == "acik" and _celik_seti_acik(k):
        set_kodlari = {str(a.get("kod")).upper() for a in st.get("adaylar") or []}
        secimler = list(dict.fromkeys(c for c in mesaj_kodlari if c in set_kodlari))
        secim = None if (kararsiz or len(secimler) > 1) else \
            (cati.upper() if cati and cati.upper() in set_kodlari else None) or next(iter(secimler), None)
        if secim:
            secilen = aday if secim == kod else _aday_bul(k, katalog, secim)
            if secilen is not None and st.get("tur") != "cati_varyanti" and secilen.get("varyantlar"):
                # İE-25 (Lokman 1.11.2026): plan setten seçildi, çatı sonra. Bu mesaj (ya da set sunulurken saklanan istek) çatıyı
                # açıkça seçtiyse ("Ç8801 çatı K olsun", "88 m² 2+1 çelik, çatı L") o çatı; yoksa modelin çatı seti (katalog çatısı, K, L)
                istek_metni = (k.d.get("celik_istek") or {}).get("metin")
                cati0 = cati or (None if not istek_metni or CO.cati_olumsuz(istek_metni, mahaller)
                                 or len(CO.cati_secenekleri(istek_metni, mahaller)) > 1 else CO.cati_okumasi(istek_metni, secilen, mahaller))
                c0 = katalog.aday(cati0) if cati0 and Katalog.taban_kod(cati0) == Katalog.taban_kod(secilen["kod"]) else None
                istek_llm = (k.d.get("celik_istek") or {}).get("llm") or {}
                if c0 is None and ((istek_metni and (CO.cati_olumsuz(istek_metni, mahaller) or len(CO.cati_secenekleri(istek_metni, mahaller)) > 1
                                                     or _celik_cati_sozu(istek_metni, mahaller)))
                                   or any(v.get("tur") == "cati_degistir" for v in istek_llm.get("varyantlar") or [])
                                   or (not cati and _celik_cati_sozu(metin, mahaller, k))):
                    # kararsız ya da seçimsiz çatı sözü ("kırma çatı olsun", "çatı seçeneklerini görelim") planla geldi: set plandan önce
                    # (bugünkü gibi; İE-42 hakem tur 1, bulgu 4: plan katalog çatısıyla çiziliyor, istek düşüyordu)
                    return _cati_varyant_seti(k, bayi, katalog, secilen, ts)
                if c0 is not None:
                    k.not_dus("kural", f"plan ve çatı aynı istekte: {c0['kod']}")
                    _cati_secildi(k, c0["kod"])
                    secilen = c0
                # İE-42 (D-94): çatı yazılmadıysa plan katalog çatısıyla; çatı seti plan onaylanınca (`_onay_cati_seti`)
            if secilen is not None:
                k.d["taslak"]["katalog_kodu"] = secilen["kod"]
                _seti_kapat(k, secilen["kod"])                 # setten seçim (düğme, kod, çatı sözü ya da numara)
                return _celik_is_emri_uret(k, bayi, katalog, secilen, ts)
        if not mesaj_kodlari or kararsiz or len(secimler) > 1:  # seçim yok ya da kararsız: istek saklanır, set yeniden sunulur
            saklandi = _celik_istek_sakla(k)
            uygun = [{**x, **{kk: a.get(kk) for kk in ("sira", "puan", "hesap")}}
                     for a in sorted(st.get("adaylar") or [], key=lambda a: a.get("sira") or 0) for x in [_aday_bul(k, katalog, a.get("kod"))] if x]
            if len(uygun) >= 2:
                return _secenekler(k, katalog, ts, uygun=SC.cati_seti(uygun) if st.get("tur") == "cati_varyanti" else uygun,
                                   tur=st.get("tur") or "alan", referans=uygun[0],
                                   ek_not="Önce listeden seçin (numara ya da düğme)." + (" " + CELIK_ISTEK_NOTU if saklandi else ""))
    son = (k.d.get("son_is_emri") or {}).get("yapi") or {}
    ayni = son.get("sistem") == "celik" and Katalog.taban_kod(son.get("kod")) == Katalog.taban_kod(kod)
    hedef, sozden = None, False
    varyant_kodlari = [c for c in mesaj_kodlari if c != Katalog.taban_kod(c) and Katalog.taban_kod(c) == Katalog.taban_kod(kod)]
    # mesajda iki ayrı çatı ("Ç8801K ve Ç8801L arasında kararsızım", "çatı K mı L mi", "Ç8801L mi Ç8801 mi?") seçim değildir (geometri
    # hakemi üçüncü ve dördüncü tur)
    sozdeki = [c for c in varyant_kodlari if c[-1].lower() in secenekler]
    bekleyen = str((k.d.get("okuma_secilen") or {}).get("kod") or "").upper()
    if cati:
        hedef, sozden = cati.upper(), True
    elif sozdeki and not kararsiz:                             # yazılan varyant kodu ("Ç8801L") çatı seçimidir; taban kod ("Ç8801") değildir
        hedef, sozden = sozdeki[0], True
    elif bekleyen and Katalog.taban_kod(bekleyen) == Katalog.taban_kod(kod):
        hedef = bekleyen                                       # okuma sorusunun cevabı: soru turunda okunan çatı (son planınkine dönülmez; beşinci tur)
    elif ayni:
        hedef = str(son.get("kod")).upper()                    # revizyon: son planın çatısı (kapanmış setin eski seçimi değil; CR7)
    elif st and st.get("durum") == "secildi" and Katalog.taban_kod(st.get("secilen_kod")) == Katalog.taban_kod(kod):
        hedef = str(st.get("secilen_kod")).upper()
    if hedef and hedef != kod:
        secilen = katalog.aday(hedef)
        if secilen is None and sozden:                         # istenen çatı görünmüyor (K-A10 kabul kaydı yok): sessizce eskisi çizilmez
            return _bitir(k, Karar(eylem="yonlendir", gerekce=f"istenen çatı varyantı sunulamıyor: {hedef}",
                                    mesaj=f"{hedef} seçeneği şu an sunulamıyor. " + YONLENDIRME))
        if secilen is not None:
            if sozden:
                k.not_dus("kural", f"bayinin sözünden çatı seçimi: {secilen['kod']}")
                _cati_secildi(k, secilen["kod"])
            k.d["taslak"]["katalog_kodu"] = secilen["kod"]
            _seti_kapat(k, secilen["kod"])
            return _celik_is_emri_uret(k, bayi, katalog, secilen, ts)
    if cati and hedef == kod:                                  # yazılan çatı planın kendi çatısı ("katalog çatısı olsun"): seçildi
        _cati_secildi(k, kod)
    # İE-42 (D-94): çatısız seçimde (taban kod) plan katalog çatısıyla çizilir, çatı seti onaydan sonra; kararsız ya da seçimsiz çatı sözü
    # ("kırma çatı olsun", "çatı nasıl olacak?", "çatı seçeneklerini görelim"; hakem tur 1, bulgu 4) planla gelirse set plandan önce (bugünkü gibi)
    if not hedef and kat_aday.get("varyantlar") and (kararsiz or _celik_cati_sozu(metin, mahaller, k)) and not ayni:
        varyantlar = [katalog.aday(v) for v in kat_aday["varyantlar"]]
        uygun = [kat_aday] + [v for v in varyantlar if v is not None]
        if len(uygun) >= 2:
            saklandi = _celik_istek_sakla(k)
            return _secenekler(k, katalog, ts, uygun=SC.cati_seti(uygun), tur="cati_varyanti", referans=kat_aday,
                               ek_not=CELIK_ISTEK_NOTU if saklandi else "")
    _seti_kapat(k, kod)
    return _celik_is_emri_uret(k, bayi, katalog, aday, ts)


CELIK_ISTEK_NOTU = "Mesajınızdaki değişiklik isteğini seçtiğiniz plana işleyeceğim."


def _celik_cati_sozu(metin: str | None, mahaller: list[dict] | None = None, k: Konusma | None = None) -> bool:
    """İE-42 (hakem tur 1, bulgu 4): çelik mesajında seçim yapmayan çatı sözü var mı? Çatının şekli ya da eğimi ("kırma çatı olsun", "çatı
    şekli farklı olsun"), renk ve malzeme dışında "çatı" sözü ("çatı nasıl olacak?", "çatı seçeneklerini görelim"; `celik_okuma` cümle
    işareti `cati_sekil`) ya da LLM'in bu mesajda okuduğu çatı değişikliği (`k.son_llm`). Renk ve malzeme cümlesi bilgidir ("çatı rengi
    kırmızı"); tek ve olumlu çatı seçimi ("çatı K olsun") bu sözden önce okunur (`cati_okumasi`). Hakem tur 2 (D3): LLM okuması renk
    cümlesinde de seti getirir. Bilerek bırakıldı: okunmamış LLM çatı değişikliği planla gelirse çelik kuralı onu yönlendirir (13.10 kuralı,
    `_celik_degisiklikler` madde 1); set yönlendirmeden yumuşaktır, seçimi bayiye bırakır, tahmin etmez (K21)."""
    for p in CO._parcalar(metin, mahaller):
        if (CO.parca_oku(p, {"mahaller": mahaller or []}, None).get("isaret") or {}).get("cati_sekil"):
            return True
    llm = (getattr(k, "son_llm", None) or {}) if k is not None else {}
    return any(v.get("tur") == "cati_degistir" for v in llm.get("varyantlar") or [])


def _secim_kodlari(metin: str | None, katalog: Katalog) -> list[str]:
    """Bayinin bu mesajda seçim olarak yazdığı model kodları (`_celik_dali` ilkesi): değişimin kaynağı olan kod ("Ç8801 yerine …") ve
    olumsuz çatı cümlesindeki kod ("Ç8801 olmasın") seçim değildir."""
    if CO.cati_olumsuz(metin):
        return []
    kaynak = {str(Katalog.kod_normalize(c) or "").upper() for c in CO.cati_kaynak_kodlari(metin)}
    return [c for c in (str(Katalog.kod_normalize(x) or "").upper() for x in _model_kodlari_ve_kalan(metin, katalog)[0]) if c not in kaynak]


def _secim_kopyasini_birak(k: Konusma, t: Talep, katalog: Katalog) -> Talep:
    """İE-20 PR-10 (15 Kasım 2026 canlı denemesi, çelik formu C6 ve C7): bayi planı yazıyla seçince ("KT-02 olsun") LLM seçim cümlesini
    özel istek diye de yazıyordu; cümle paftanın özel isteklerine giriyordu (düğmeyle seçimde özel istek boş). Yalnız bir model kodu ve
    seçim sözcüğü taşıyan özel istek (`_yalniz_kod`) istek değildir: taslağa yazılmaz. Başka söz taşıyan istek ("KT-02 olsun, zemin
    laminat") aynen kalır."""
    ozel = [s for s in t.ozel_istekler if _yalniz_kod(s, katalog) is None]
    if len(ozel) == len(t.ozel_istekler):
        return t
    k.not_dus("kural", f"seçim cümlesi özel istek sayılmadı ({len(t.ozel_istekler) - len(ozel)} satır)")
    return t.model_copy(update={"ozel_istekler": ozel})


def _yinelenen_kodu_birak(k: Konusma, t: Talep, metin: str | None, katalog: Katalog) -> Talep:
    """BK-29 tur 5 (tur 4 canlı A18, 14 Kasım 00:02): LLM revizyon mesajında evin kodunu bağlamdan yineler ("mutfak penceresi 120x120 olsun"
    → katalog_kodu "PA-06"). Taslağa yazılınca seçilmiş çatı (PA06K) sessizce evin kendi çatısına dönüyordu; "hiçbiri" de planı "değişti"
    sayıp r02 çiziyordu. Çizilmiş prefabrik planın aynı tabandaki başka kodu, bayi bu mesajda kod yazmadıysa (K18, `_secim_kodlari`) taslağa
    yazılmaz; plan kendi koduyla kalır. Çatıyı sözle değiştirmek (`_prefabrik_cati_istegi`) ve kodu yazmak bugünkü gibi. Çelik ayrı yoldan."""
    yeni = str(Katalog.kod_normalize(t.katalog_kodu) or "").upper()
    eski = str(Katalog.kod_normalize(k.d["taslak"].get("katalog_kodu")) or "").upper()
    son = str(Katalog.kod_normalize(((k.d.get("son_is_emri") or {}).get("talep") or {}).get("kaynak")) or "").upper()
    if not (yeni and eski and yeni != eski and son == eski and Katalog.taban_kod(yeni) == Katalog.taban_kod(eski)):
        return t
    a = katalog.aday(eski)
    if a is None or a.get("motor") == "genel" or _secim_kodlari(metin, katalog):
        return t
    k.not_dus("kural", f"LLM'in yinelediği kod {t.katalog_kodu} taslağa yazılmadı; plan {eski} kalır")
    return t.model_copy(update={"katalog_kodu": None})


def _talep_bilgisi_degisti(ts: dict, t: Talep, model: dict | None) -> bool:
    """Bu mesajın okuması talebi değiştiriyor mu (çatı seti açıkken): m², dış ölçü, oda, kat ya da yapı türü yeni bir değer taşıyor. Kıyas
    taslaktaki değerle; taslakta yoksa seçilen modelinkiyle (Ç8801: 88 m², 2+1, tek kat, çelik), m² modelin setteki toleransıyla (±%10).
    LLM'in bağlamdan yinelediği aynı değer değişiklik değildir ("Ç8801 olsun" → "K olsun", oda 2+1, kat 1)."""
    model = model or {}
    km2 = model.get("katalog_m2") if isinstance(model.get("katalog_m2"), (int, float)) else None

    def m2_farkli(v: float) -> bool:
        e = ts.get("alan_m2")
        if isinstance(e, (int, float)):
            return abs(float(v) - float(e)) > 1e-6
        return km2 is not None and abs(float(v) - km2) > SC.ALAN_TOLERANS * float(v)

    if isinstance(t.alan_m2, (int, float)) and m2_farkli(t.alan_m2):
        return True
    beklenen = {"oda_programi": ts.get("oda_programi") or model.get("oda_programi"), "kat_sayisi": ts.get("kat_sayisi") or model.get("kat"),
                "yapi_turu": ts.get("yapi_turu") or model.get("yapi_turu")}
    for a, e in beklenen.items():
        v = getattr(t, a, None)
        if v not in (None, "") and e not in (None, "") and str(v) != str(e):
            return True
    d = t.dis_olcu.model_dump() if getattr(t, "dis_olcu", None) is not None else {}
    if d.get("en_m") or d.get("boy_m"):
        e = ts.get("dis_olcu") or {}
        yeni = [d.get("en_m") or e.get("en_m"), d.get("boy_m") or e.get("boy_m")]     # tek kenar taslaktakiyle birleşir (`birlestir`)
        if e.get("en_m") and e.get("boy_m"):
            return sorted(map(float, yeni)) != sorted([float(e["en_m"]), float(e["boy_m"])])
        if all(yeni):
            return m2_farkli(float(yeni[0]) * float(yeni[1]))
        return True                     # m²'yle başlayan talepte tek kenar: alan bilinmez, talep yeniden okunur (eksik kenar sorulur)
    return False


def _cati_varyant_seti(k: Konusma, bayi: dict, katalog: Katalog, taban: dict, ts: dict) -> Karar:
    """İE-25 · çatı varyantlı banka modeli alan setinden (ya da yeni plan setinden) seçildi, set sunulurken kararsız çatı sözü yazıldı
    (İE-42'den beri yalnız bu durumda; çatı yazılmadıysa plan katalog çatısıyla, set onaydan sonra): modelin çatı seti (katalog
    çatısı, K, L; İE-08 A2'nin seti, tek görsel). Seçilen set kayıtta "seçildi" kapanır (yeni set onu eskitmez, `depo._set_kaydi`); set
    sunulurken saklanan istek seçilen çatıya işlenir. Varyantı görünmüyorsa (K-A10 kabul kaydı yok) plan katalog çatısıyla çizilir."""
    uygun = [taban] + [v for v in (katalog.aday(x) for x in taban.get("varyantlar") or []) if v is not None]
    _seti_kapat(k, taban["kod"])
    k.d["taslak"]["katalog_kodu"] = taban["kod"]
    if len(uygun) < 2:
        return _celik_is_emri_uret(k, bayi, katalog, taban, ts)
    eski = k.d.get("secenek_seti")
    if eski and eski.get("durum") == "secildi":
        k.d.setdefault("eski_setler", []).append(eski)
        k.d["eski_setler"] = k.d["eski_setler"][-5:]
    saklandi = _celik_istek_sakla(k)
    k.not_dus("kural", f"plan seçildi, çatı sonra: {taban['kod']} çatı seti")
    k.d["soru_sayisi"] = max(0, int(k.d.get("soru_sayisi") or 0) - 1)   # çatı seti planın seçimiyle aynı soru (hakem ikinci tur 3: MAX_SORU)
    return _secenekler(k, katalog, ts, uygun=SC.cati_seti(uygun), tur="cati_varyanti", referans=taban,
                       ek_not=CELIK_ISTEK_NOTU if saklandi else "")


# ── İE-42 (D-94; Lokman, 14 Kasım 2026 20:33:41 kartı "Onaydan sonra, eskizdeki gibi") · çatı plan onayından sonra ─────────────────────
# Çatı seçenekli evde (bugün PA-06 ve Ç8801) plan evin kendi çatısıyla çizilir. Bayi planı onaylayınca onay hemen kaydedilmez: "Çatı seçin"
# seti gelir (`_onay_cati_seti`; görsel, düğmeler ve liste İE-25/İE-37'nin seti, ilk cümle yeni). Set açıkken (`cati_adimi`) evin kendi
# çatısı seçilirse onay o an kaydedilir (`_onay_kaydet`: prefabrikte Patron'a bildirim, çelikte mühendisin teknik kontrolü); başka çatı
# seçilirse plan aynı kalır, Motor yeni revizyonu o çatıyla çizer, bayi onu onaylar. Çatı sözü olmayan istek seti kapatır ve bugünkü
# yoldan gider (plan değişirse "r01 onayınızı geçersiz kıldı"). Talepte ya da plandan önce çatı seçildiyse (`cati_secilen`) set gelmez.
PLAN_ONAYI = "plan onaylandı"                          # kanal: onay denetimi, mühendis ve Patron kancaları bu gerekçeye bakar


def _cati_secildi(k: Konusma, kod: str) -> None:
    """Bu projede çatı seçildi (kodla, çatı setinden ya da çatı sözüyle): onayda çatı seti yeniden sunulmaz."""
    k.d["cati_secilen"] = str(kod)


def _cati_adi(a: dict | None) -> str:
    return str((a or {}).get("cati_adi") or ((a or {}).get("sunum") or {}).get("cati_adi") or "")


def _plan_cati_secenekleri(katalog: Katalog, ie: dict) -> tuple[dict, list[dict]] | None:
    """Planın evi çatı seçenekli mi ve plan evin kendi çatısıyla mı çizildi? Öyleyse (taban, [taban + görünür çatı seçenekleri]); görünür
    seçenek yoksa (K-A10 kabul kaydı yok), plan bir çatı seçeneğiyle çizildiyse ya da yeni çizilen plansa (İE-14) None."""
    celik_mi = (ie.get("yapi") or {}).get("sistem") == "celik"
    kod = str(((ie.get("yapi") or {}).get("kod") if celik_mi else (ie.get("talep") or {}).get("kaynak")) or "")
    plan = katalog.aday(kod) if kod else None
    if plan is None or plan.get("uretilen"):
        return None
    taban = katalog.aday(Katalog.taban_kod(plan["kod"]))
    if taban is None or not taban.get("varyantlar") or str(taban["kod"]).upper() != str(plan["kod"]).upper():
        return None
    uygun = [taban] + [v for v in (katalog.aday(x) for x in taban["varyantlar"]) if v is not None]
    return (taban, uygun) if len(uygun) >= 2 else None


def _onay_cati_seti(k: Konusma, katalog: Katalog) -> Karar | None:
    """Bayi planı onayladı: plan çatı seçenekli bir evin kendi çatısıyla çizildiyse ve bu projede çatı seçilmediyse çatı seti (onay henüz
    kaydedilmez; aşama "onay_bekliyor" kalır). Yoksa None: onay bugünkü gibi kaydedilir."""
    ie = k.d.get("son_is_emri") or {}
    sec = _plan_cati_secenekleri(katalog, ie)
    if sec is None:
        return None
    taban, uygun = sec
    secilen = str(Katalog.kod_normalize(k.d.get("cati_secilen")) or "").upper()
    if secilen and secilen == str(Katalog.kod_normalize(taban["kod"]) or "").upper():
        return None                                           # bayi bu evin kendi çatısını seçti (kodla, sözle ya da setten)
    if secilen:                                               # hakem tur 2, O3: seçilen çatı bu planda yok (seçim çizilmeden önce
        k.d.pop("cati_secilen", None)                         # yazıldı, sonra başka istek planı evin çatısıyla çizdi): seçim eskidi
        k.not_dus("kural", f"çatı seçimi ({secilen}) onaylanan planda yok: çatı seti yeniden")
    if taban.get("motor") != "genel":                         # prefabrik: kartın görseli çatının ön ve sol görünüşü (İE-37)
        uygun = [{**a, "sunum": {**(a.get("sunum") or {}), "cati_adi": a.get("cati_adi")}, "gorsel": a.get("cati_gorsel") or a.get("gorsel")}
                 for a in uygun]
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    eski = k.d.get("secenek_seti")
    if eski and eski.get("durum") == "secildi":
        k.d.setdefault("eski_setler", []).append(eski)
        k.d["eski_setler"] = k.d["eski_setler"][-5:]
    k.d["cati_adimi"] = {"is_emri_no": no, "rev": rev, "kod": taban["kod"]}
    k.d["son_soru_alani"] = None
    k.not_dus("kural", f"plan onaylandı ({no} r{rev:02d}), çatı sonra: {taban['kod']} çatı seti (D-94)")
    bas = (f"Planınız onaylandı (r{rev:02d}). Şimdi çatıyı seçin. Bu eve {len(uygun)} çatı uygulanır. "
           "Plan aynı kalır; yalnız çatı değişir.")
    return _secenekler(k, katalog, k.d.get("taslak") or {}, uygun=SC.cati_seti(uygun), tur="cati_varyanti", referans=uygun[0], bas=bas,
                       gerekce_on="plan onayından sonra çatı seti; ")


def _onay_kaydet(k: Konusma, katalog: Katalog, cati: str | None = None, not_: str = "") -> Karar:
    """Onay bekleyen planın onayı kaydedilir (`PLAN_ONAYI`; kanal onayı bayinin gördüğü revizyona bağlar). `cati`: onaydan sonraki çatı
    setinde evin kendi çatısı seçildi; plan aynen kalır, mesajın başına çatı yazılır. `not_`: aynı mesajın planda zaten olan isteği (D-86)."""
    k.d["asama"] = "onaylandi"
    k.d["son_soru_alani"] = None                               # askıdaki yeni plan sorusu onayla kapanır (soru kaydı açık kalmaz)
    rev = k.d["son_is_emri"].get("revizyon", k.d["revizyon"] + 1)   # gönderilen planın numarası (r01 = 1)
    k.d["onaylanan"] = [k.d["son_is_emri"].get("is_emri_no"), int(rev)]   # BK-29: geri çevrilen sonraki istek onayı geri getirir
    # İE-08 8b (plan kararı 6, Lokman 14.10): çelik plan onaydan sonra mühendisin teknik kontrolüne gider (kanal/muhendis.py)
    sonraki = ("Plan teknik kontrole gönderildi; sonucu size bildireceğiz." if (k.d["son_is_emri"].get("yapi") or {}).get("sistem") == "celik"
               else "Teklif aşamasına geçiliyor.")
    if getattr(k, "standart_adimi_acik", False) and (k.d["son_is_emri"].get("yapi") or {}).get("sistem") != "celik":
        sonraki = ""                                           # İE-50 (D-277): ardından Standartlar formu ya da özet gider (kanal/standart_adimi.py)
    a = katalog.aday(cati) if cati else None
    on = f"Çatı: {_cati_adi(a)} ({SC.gosterim(a)}). Plan r{int(rev):02d} aynen kalır{'; ' + not_ if not_ else ''}. " if a else ""
    return _bitir(k, Karar(eylem="cevapla", gerekce=PLAN_ONAYI, revizyon=rev,
                           mesaj=f"{on}Onayınız kaydedildi ({k.d['son_is_emri'].get('is_emri_no')}, revizyon {rev}). {sonraki}".rstrip()))


def _cati_soruyla_bekler(k: Konusma, karar: Karar, secim: str) -> bool:
    """Onaydan sonraki çatı setinden seçilen çatı, aynı mesajın pencere sorusuyla bekliyor mu? Çelikte okuma sorusu çatıyı taşır
    (`okuma_bekleyen.kod`), prefabrikte pencere soruları taslaktaki kodla (çatı seçenekli şablon) cevaplanır: cevap çatının revizyonunu çizer."""
    if karar.eylem != "sor":
        return False
    if karar.soru_alani in ("okuma", "okuma_olcu"):
        return str((k.d.get("okuma_bekleyen") or {}).get("kod") or "").upper() == str(secim).upper()
    return (karar.soru_alani in ("pencere_mahal", "pencere_secim", "pencere_islem", "pencere_olcu")
            and str((k.d.get("taslak") or {}).get("katalog_kodu") or "").upper() == str(secim).upper())


def _cati_degismedi_onayi(k: Konusma, d0: dict, katalog: Katalog, secim: str) -> Karar:
    """İE-42 (hakem tur 1, bulgu 6): onaydan sonraki çatı setinde evin kendi çatısı seçildi, aynı mesajdaki istek planda zaten var (D-86:
    plan değişmedi). Konuşma mesajdan önceki hâline döner (planı üreten taslak), çatı seçilir ve plan r01'in onayı kaydedilir; bayiye çatı,
    planın aynen kaldığı ve zaten olan istek yazılır. Çatı seçimi sessizce düşmez."""
    gecmis = k.d.get("gecmis") or []
    k.d = json.loads(json.dumps(d0))
    k.d["gecmis"] = gecmis
    if isinstance(d0.get("plan_taslagi"), dict):
        k.d["taslak"] = json.loads(json.dumps(d0["plan_taslagi"]))
    for a in ("okuma_bekleyen", "okuma_secilen", "okuma_hicbiri", "celik_istek", "pencere_islem_satiri", "pencere_islem_sorusu",
              "pencere_mahal_sorusu", "pencere_secim"):
        k.d.pop(a, None)
    _seti_kapat(k, secim)
    _cati_secildi(k, secim)
    k.d.pop("cati_adimi", None)
    k.d.pop("cati_onayi_dustu", None)
    k.not_dus("kural", f"onaydan sonraki çatı setinde evin çatısı: {secim}; istek planda zaten var, plan onaylandı")
    return _onay_kaydet(k, katalog, cati=secim, not_=getattr(k, "degismedi_notu", "") or "")


def _cati_adimini_kapat(k: Konusma, st: dict, neden: str) -> None:
    """Onaydan sonraki çatı seti seçim yapılmadan kapanır (plan değişikliği, yeni istek): set "eskidi", plan onayı düşer (yeni çizilen
    revizyonun mesajı "r01 onayınızı geçersiz kıldı" der)."""
    ca = k.d.pop("cati_adimi", None) or {}
    st["durum"] = "eskidi"
    k.d.setdefault("eski_setler", []).append(st)
    k.d["eski_setler"] = k.d["eski_setler"][-5:]
    k.d["son_soru_alani"] = None
    if ca.get("rev"):
        k.d["cati_onayi_dustu"] = int(ca["rev"])
    k.not_dus("kural", f"onaydan sonraki çatı seti kapandı: {neden}")


# İE-42 (hakem tur 4, D-D): onaydan sonraki çatı setinde numara cümlesinin hitap, teşekkür ve yeterlik sözü ("1 olsun abi", "1 numaralı çatı
# olsun hocam", "1 olsun saol", "ilk çatı yeterli", "1 yeter") ve ekli sıra sözü ("birinciyi seçiyoruz", "ilkini alalım")
_SECIM_NEZAKET = {"abi", "abim", "abla", "hocam", "hoca", "kardes", "kardesim", "usta", "ustam", "reis", "efendim", "hanimefendi", "bey",
                  "beyefendi", "hanim", "saol", "sagol", "sagolun", "sagolasin", "tesekkurler", "tesekkur", "tsk", "tskler", "eyv", "eyw",
                  "eyvallah", "yeter", "yeterli", "tmm", "tm", "ok", "okey", "peki", "simdilik", "artik", "hadi", "haydi", "alalim", "aliyoruz",
                  "uygun", "uygundur", "iyi", "guzel",
                  # hakem tur 5 (D1): devam ve alma sözü ("K ile devam edelim", "2'yi alın", "K'da kalalım", "kendi çatısıyla devam")
                  "devam", "edelim", "ediyoruz", "edin", "alin", "alinsin", "kalalim", "kaliyoruz", "gelsin", "isleme",
                  # hakem tur 6 (O2): hitap, teşekkür ve yüklemin WhatsApp yazımı ("2 olsun aga", "2 olsun eline sağlık", "2 olsn", "K kalsın")
                  "aga", "kanka", "saolasin", "saolun", "eline", "ellerine", "saglik", "olsn", "olcak", "kalsin", "kalacak"}


def _nezaket(w: str) -> bool:
    """Numara cümlesinde seçimi bozmayan söz: hitap, teşekkür, yeterlik, "olduğu gibi", ek ("1'i seçtik" → "1 i")."""
    return w in _SECIM_NEZAKET or w in _KALSIN_BAGLAM or w in _CATI_EKLERI


def _kendi_catisi_cumlesi(sozler: list[str]) -> bool:
    """Onaydan sonraki çatı setinde evin kendi çatısını söyleyen cümle ("evin kendi çatısı olsun", "aynı çatı kalsın", "olduğu gibi kalsın",
    "mevcut çatı iyi"): planın r01'deki çatısı (hakem tur 4, D-D). Başka sözcük (çatı adı, pencere, istek) varsa değil. Hakem tur 5 (Y1):
    "başka", "farklı" sözü ("mevcut çatıdan farklı olsun") ve olumsuz söz ("evin kendi çatısı olmasın") evin çatısı değildir. Hakem tur 7
    (O2): çatı sözü olmadan planı anan söz ("plan aynı kalsın", "plan olduğu gibi kalsın") iki türlü okunur ("değişiklik yok" ya da "evin
    çatısı"; set mesajı "Plan aynı kalır" der): evin çatısı değildir, sorulur."""
    if any(w in _BASKA_SOZU or CO._OLUMSUZ_FIIL_T.fullmatch(w) for w in sozler):
        return False
    if any(w.startswith("plan") for w in sozler) and not any(w.startswith("cati") for w in sozler):
        return False
    return bool(sozler) and any(w in ("kendi", "mevcut", "ayni", "eski", "oldugu") for w in sozler) and all(
        w in _CATI_BAGLAM or _nezaket(w) or w.startswith("cati") or CO._KALSIN_T.fullmatch(w) or w in ("ayni", "evin", "ev")
        for w in sozler)
_SIRA_EKI = ("i", "yi", "ni", "ini", "u", "yu", "nu", "unu", "in", "nin", "nun", "yle", "yla", "le", "la", "de", "da", "te", "ta", "den",
             "dan", "ye", "ya")                                # hakem tur 5: "ikinciyle devam", "birincide kalalım"


def _sira_kok(w: str, sira: dict) -> str | None:
    """Sıra sözü ekiyle de ("birinciyi", "ilkini", "sonuncuyu"): sözlükteki karşılığı; değilse None."""
    if w in sira:
        return w
    return next((s for s in sorted(sira, key=len, reverse=True) if w.startswith(s) and w[len(s):] in _SIRA_EKI), None)


# İE-42 (hakem tur 8, Y3): sıra sözünden sonra bu sözler gelirse sıra sözü çatı numarası değildir ("son haliyle onaylıyoruz", "son
# olarak", "ilk olarak", "ikinci kez", "son plan", "ilk çizim")
_SIRA_DISI_SONRA = ("hal", "olarak", "kez", "defa", "sefer", "plan", "ciz", "pdf", "gorsel", "versiyon", "surum", "revizyon", "durum",
                    "teklif", "mesaj", "karar")


def _sira_baglami(sozler: list[str], sira: dict) -> list[str]:
    """Çatı numarası olmayan sıra sözü boş sözcüğe çevrilir (`_SIRA_DISI_SONRA`); öteki sözcükler aynen. Boş sözcük dolgudur."""
    return ["" if _sira_kok(w, sira) and i + 1 < len(sozler) and sozler[i + 1].startswith(_SIRA_DISI_SONRA) else w
            for i, w in enumerate(sozler)]


def _celik_cati_adimi_okumasi(k: Konusma, katalog: Katalog, taban: dict, metin: str | None, st: dict,
                              cati_istegi: bool = False) -> str | Karar | None:
    """Çelik çatı setinde (onaydan sonra) bu mesajın çatı seçimi, bayinin sözünden (`_celik_dali` ilkeleri): yazılı kod (düğme ve numara
    koda çevrilmiş gelir) ya da çatı cümlesi ("çatı K olsun", "katalog çatısı"); tek ve olumlu ise kod. Hakem tur 2 (O7): yalnız numara ya
    da sıra sözünden oluşan cümle ("2 olsun", "ikinci çatı olsun") başka cümleyle birlikte de setin numarasıdır (prefabrik okumasıyla aynı);
    o cümle revizyon metninde koda çevrilir (`k.cati_numara_metni`). İki çatı, olumsuz çatı cümlesi ya da seçimsiz çatı sözü (çatı kökü:
    "kırma olsun"; ya da LLM'in `cati_degistir` okuması) "Hangi çatı olsun?"; çatı sözü yoksa None."""
    set_kodlari = {str(a.get("kod")).upper() for a in st.get("adaylar") or []}
    son_sira = str(max([int(a.get("sira") or 0) for a in st.get("adaylar") or []] or [0]))
    sira = {**_SIRA_SOZU, "son": son_sira, "sonuncu": son_sira}
    harfler, _ = _set_etiketleri(taban, st)
    numaralar, kalan = set(), []
    for ham in _cumleler(metin):
        sozler = CO.norm(ham).split()
        if _eksiltili(ham):                                    # hakem tur 8 (Y1): "2 de", "ikinciye de" seçim değil
            kalan.append(ham)
            continue
        etiket = [w for w in sozler if w in harfler]
        # hakem tur 5 (D1): devam ve alma sözlü etiket cümlesi ("K ile devam edelim", "K'yı alın", "K'da kalalım"); şekil sözü ("L tipi")
        # ve başka/farklı sözü olan cümle değil (çelik okuması bakar)
        if len(etiket) == 1 and not any(w in _BASKA_SOZU or w in ("tip", "tipi", "seklinde", "sekli") for w in sozler) and all(
                w in harfler or w in _CATI_BAGLAM or w.startswith("cati") or w in _SECIM_NEZAKET or w in _CATI_EKLERI for w in sozler):
            numaralar.add(harfler[etiket[0]])
            continue
        sozler = _sira_baglami(sozler, sira)                   # hakem tur 8 (Y3): "son haliyle", "son olarak" çatı numarası değil
        sayi = [w for w in sozler if w.isdigit()] + [sira[_sira_kok(w, sira)] for w in sozler if _sira_kok(w, sira)]
        if sozler and len(sayi) == 1 and all(w.isdigit() or _sira_kok(w, sira) or w in _CATI_BAGLAM or w.startswith("cati") or w in _NUMARA
                                             or _nezaket(w) for w in sozler):
            numaralar |= {str(a["kod"]).upper() for a in st.get("adaylar") or [] if str(a.get("sira")) == sayi[0]}
            continue
        if _kendi_catisi_cumlesi(sozler):                      # "evin kendi çatısı olsun", "aynı çatı kalsın" (hakem tur 4)
            numaralar.add(str(taban.get("kod")).upper())
            continue
        kalan.append(ham)
    k.cati_numara_metni = ", ".join(_cumle_temiz(h) for h in kalan) if numaralar else None
    metin_k = ", ".join(_cumle_temiz(h) for h in kalan) if numaralar else metin    # numara cümlesi kod okumasına girmez
    mahaller = _aday_mahalleri(taban)
    kodlar = {c for c in _secim_kodlari(metin_k, katalog) if c in set_kodlari} | numaralar
    cati = CO.cati_okumasi(metin_k, taban, mahaller)
    if cati and str(cati).upper() in set_kodlari:
        kodlar.add(str(cati).upper())
    secenekler = CO.cati_secenekleri(metin_k, mahaller, CO.norm(str(taban.get("kod") or "")) or None)
    olumsuz = CO.cati_olumsuz(metin_k, mahaller)
    if len(kodlar) == 1 and not olumsuz and len(secenekler) <= 1:
        return next(iter(kodlar))
    n = CO.norm(metin or "")
    if kodlar or secenekler or olumsuz or cati_istegi or any(re.search(rf"\b{kok}", n) for kok in _CATI_KOKLERI):
        k.not_dus("kural", "onaydan sonraki çatı setinde seçim yok ya da kararsız: soru")
        return _cati_sorusu(k, st)
    return None


def _cumleler(metin: str | None) -> list[str]:
    """Mesajın cümle parçaları, sonlarındaki noktalama işaretiyle ("PA-06-K nasıl bir çatı?" → soru işareti parçada kalır). İki rakamın
    arasındaki virgül ve nokta bölmez ("85,5 m2", "7,5x11,5", "1,20x1,20"; hakem tur 3)."""
    korunan = re.sub(r"(?<=\d)([.,])(?=\d)", lambda m: "\x00" if m.group(1) == "," else "\x01", metin or "")
    return [h.replace("\x00", ",").replace("\x01", ".") for h in re.findall(r"[^.,;:!?\n]+[.,;:!?\n]*", korunan) if h.strip()]


def _cumle_temiz(h: str) -> str:
    return h.strip().rstrip(".,;:!\n").strip()


# İE-42 (hakem tur 2, O2 ve D4; tur 3): çatıyı yalnız soru olmayan cümle seçer (her niyette); onay sözü cümleden çıkar.
_SORU_SOZU = {"ne", "neden", "niye", "nedir", "nasil", "nasildir", "kac", "kaca", "hangi", "hangisi", "mi", "mu", "misiniz", "musunuz",
              "midir", "mudur", "misin", "musun", "miyiz", "muyuz"}
_NE_UNLEM = {"guzel", "hos", "iyi", "harika", "guzelmis", "hosmus", "iyiymis"}       # "ne güzel olmuş" soru değil
_ONAY_SOZU = re.compile(r"\b(?:onay\w*|tamam\w*|evet)\b", re.IGNORECASE)
# hakem tur 4: iki sözcüklü nezaket kalıbı ("sağ olun", "kolay gelsin", "iyi günler") seçim ve istek değildir; "sağ" tek başına yöndür
# hakem tur 5: "sağ olsun" teşekkür değildir ("kalkan sağ olsun" yön sözüdür, Y2); "başka değişiklik yok", "başka bir isteğimiz yok", "başka
# değişiklik istemiyoruz" istek değildir (O2); tur 7 (D3): "eline sağlık" teşekkürdür ("K olsun, eline sağlık mutfak penceresi …")
_NEZAKET_SOZU = re.compile(r"\bsa[gğ]\s*ol(?:un|as[ıi]n)?\b|\b(?:eline|ellerine|eme[gğ]ine)\s*sa[gğ]l[ıi]k\b|\bkolay\s*gelsin\b|\biyi\s*(?:g[üu]nler|ak[şs]amlar|[çc]al[ıi][şs]malar)\b"
                           r"|\bhay[ıi]rl[ıi]\s*i[şs]ler\b|\bbu\s*[şs]ekilde\b"
                           r"|\b(?:ba[şs]ka|ekstra|ilave)\s+(?:[^\s,.;:!?]+\s+){0,2}?(?:yok\w*|istemiyor\w*|istemeyiz|gerek\s*yok\w*)(?=$|[\s,.;:!?])"
                           r"|\bba[şs]ka\s+(?:bir\s+)?(?:[şs]ey|iste[gğ]\w*|de[gğ]i[şs]iklik\w*)\s+(?:yok\w*|istemiyor\w*)(?=$|[\s,.;:!?])",
                           re.IGNORECASE)


def _soru_cumlesi(ham: str) -> bool:
    """Cümle soru mu: soru işareti ya da soru sözcüğü ("PA-06-K nasıl bir çatı", "K mi C mi"). "ne güzel" ünlemdir, soru değil."""
    if "?" in ham:
        return True
    w = CO.norm(ham).split()
    return any((x in _SORU_SOZU and not (x == "ne" and i + 1 < len(w) and w[i + 1] in _NE_UNLEM)) or _BITISIK_SORU.fullmatch(x)
               for i, x in enumerate(w))                       # tur 26 (Y4): "1 olsun tamammı"


def _cati_adimi_secim_metni(metin: str | None) -> str:
    """Çatı setinde mesajın çatı seçimi ve plan isteği okunan kısmı: soru cümleleri ("PA-06-K nasıl bir çatı?", "Ç8801K'nın fiyatı ne
    kadar?", "100 m2 olur mu?") çıkar, onay sözü ("onaylıyorum", "tamam", "evet") cümleden silinir ("2 olsun onaylıyorum" → "2 olsun").
    Soru seçim ve istek değildir (K21); soru cümlesindeki istek bayiye "uygulayamadım" diye yazılır (`_cati_icerik_cumleleri` sayar)."""
    parcalar = []
    for ham in _cumleler(metin):
        if _soru_cumlesi(ham):
            continue
        parca = _cumle_temiz(_ONAY_SOZU.sub(" ", _NEZAKET_SOZU.sub(" ", ham)))
        if CO.norm(parca):
            parcalar.append(re.sub(r"\s+", " ", parca))
    return ", ".join(parcalar)


# İE-42 (hakem tur 3, Y1): çatı setinde seçim cümlesini kuran sözcükler. Bu sözcüklerin dışında bir sözcük taşıyan cümle istek ya da bilgidir.
_SECIM_DOLGU = {"evet", "ok", "okey", "peki", "anladim", "anlasildi", "tabi", "tabii", "super", "guzel", "harika", "cok", "olmus",
                "gorunuyor", "begendik", "begendim", "kalsin", "olmasin", "istemiyoruz", "istemiyorum", "istemeyiz", "degil", "yerine",
                "vazgectik", "vazgectim", "daha", "simdi", "artik", "hemen", "bence", "bizce", "yani", "icin", "dedik", "dedim", "diyoruz",
                "diyelim", "lazim", "yok", "degisiklik", "degismesin", "ayni", "aynen", "calismalar", "ederiz", "ederim", "sagolun",
                "kolay", "rica", "hos", "iyi",
                # onay ve devam sözü ("onay veriyoruz", "devam edelim", "işleme alın", "müşteri beğendi", "PA-06'da kalalım"; hakem tur 4, O-B)
                "veriyoruz", "veriyorum", "verdik", "verdim", "verildi", "devam", "edelim", "ediyoruz", "edin", "ediniz", "edebilirsiniz",
                "uygundur", "boyle", "kalalim", "kaliyoruz", "isleme", "alin", "alinsin", "alabilirsiniz", "saygilar", "saygilarimla",
                "begendi", "begendiler", "begeniyor", "begeniyoruz", "begenildi", "lik", "luk", "yeter", "yeterli", "saol", "sagolasin",
                "bekliyoruz", "bekliyorum", "bekleriz", "sorun", "devami", "gelsin",
                # kararsızlık sözü ("çatı K mı L mi bilemedim"): seçim yok, istek de yok → "Hangi çatı olsun?"
                "bilemedim", "bilemedik", "bilmiyorum", "bilmiyoruz", "karar", "veremedim", "veremedik", "kararsiz", "kararsizim",
                "kaldik", "kaldim", "arasinda", "dusunuyoruz", "dusunuyorum", "emin", "degilim", "degiliz",
                # hitap, kısaltma ve dua sözleri ("1 olsun kardeşim", "tmm 2", "Allah razı olsun")
                "kardes", "kardesim", "usta", "ustam", "reis", "abla", "abi", "abim", "hocam", "hoca", "efendim", "hanimefendi", "tmm", "tm",
                "tsk", "tskler", "eyv",
                "eyw", "eyvallah", "allah", "razi", "insallah", "hepsi", "en", "iyisi", "guzeli", "uygun", "pdf", "gorsel", "gorseli",
                "cizim", "cizimi", "sonra", "ayrica", "halini", "haline", "halinde", "halde",
                "ise",                                 # hakem tur 7 (Y4): "… olsun çatı ise 2"
                "neyse", "oyleyse", "boyleyse",        # tur 12 (D): "Neyse 1 olsun", "Öyleyse 2 olsun"
                # tur 28: bildirilmiş onay ve teklifin gönderilmesi ("müşteri kabul etti", "onay verdi", "teklifi mail atın", "whatsapptan
                # atın"); "kabul etmedi", "fiyatı kabul etti" değil
                "kabul", "etti", "ettiler", "verdi", "verdiler", "atin", "atiniz", "atar", "atarsiniz", "atarmisin", "atarmisiniz",
                "atabilir", "atabilirsiniz", "mail", "maile", "mailden", "maille", "whatsapp", "whatsapptan", "wp", "wpden", "hazirlarsiniz",
                "hazirlayin", "hazirlar", "hazirlayabilir", "hazirlayabilirsiniz", "iletin", "iletirsiniz"}
_SECIM_KOKU = ("cati", "onay", "tamam", "tesekkur", "sagol", "besik", "kirma", "kalkan", "cumba", "katalog", "numara", "sira", "model",
               "sec", "tercih", "plan", "ilk", "birinci", "ikinci", "ucuncu", "sonuncu", "musteri", "gonder", "teklif")
# İE-42 (hakem tur 6, O2): seçimi bize bırakan ("fark etmez", "siz seçin", "hangisi iyiyse", "standart olsun") ve seçimi erteleyen söz
# ("müşteriye soralım, sonra döneriz") çatı setinde istek değildir: seçim yoksa "Hangi çatı olsun?" (set açık kalır; K21). Erteleyen söz
# seçimle gelse de seçim kaydedilmez, sorulur (`_ERTELEME_SOZU`, `_cati_atiflari`).
_DEVIR_SOZU = {"fark", "etmez", "farketmez", "siz", "size", "secin", "secebilirsiniz", "hangisi", "iyiyse", "uygunsa", "olursa", "ikisi",
               "biraktik", "birakiyoruz", "birakiyorum", "standart", "normal", "ucuzu", "ucuz", "degistirmeyin", "dokunmayin",
               "soralim", "sorup", "sorariz", "soracagiz", "doneriz", "donecegiz", "donus", "yapacagiz", "yapariz", "bakip", "dusunelim",
               "dusunup", "dusunecegiz", "henuz", "haber", "verecegiz", "veririz",
               # hakem tur 8 (O1): "müşteri karar verince haber vereceğiz", "konuşup bildiririz"
               "verelim", "bildiririz", "bildirecegiz", "bildirelim", "konusup", "gorusup", "danisip", "netlesince", "verince"}
# hakem tur 7 (D2), tur 8 (O1): haber verme sözü ("haber veririz", "bildiririz") erteleme sözüdür; aynı cümle başka bir konuyu anıyorsa
# ("montaj tarihini haber veririz") değildir (`_HABER_KONU`)
# hakem tur 11 (Y-1): zaman bağı her fiilde zaman bağıdır ("kabul edince", "evet deyince", "kapora yatınca", "kredi çıkınca"; tur 10'un fiil
# listesi bunları kaçırıyordu); zaman bildirmeyen ekli sözler sayılmaz (`_ZAMAN_DISI`: "boyunca", "süresince", "gereğince", "yeterince",
# "kalınca", "olabildiğince", "mümkün olduğunca"). Zaman ve koşul kalıpları da: "-dığında", "-dıktan sonra", "-madan önce", "takdirde"
_ZAMAN_BAGI_DESEN = r"\w{2,}(?:ince|inca|unce|unca)"
_ZAMAN_DISI = re.compile(r"\w*(?:boyunca|suresince|gerekince|geregince|yeterince|kalinca|derince|uzunca)|\w*[dt][iu]g(?:ince|inca|unca|unce)")
_ERTELEME_SOZU = re.compile(r"\b(?:soralim|sorup|sorariz|soracagiz|doneriz|donecegiz|donus\s+yap\w*|bakip|dusunelim|dusunup|dusunecegiz"
                            r"|henuz|haber\s+ver\w*|bildir\w*|konusup|gorusup|danisip|netlesince|verince"
                            # hakem tur 9: "karar vereceğiz", "müşteri karar verecek"; zaman bağı ("fiyatı öğrenince", "ödeme yapınca");
                            # tur 10: "siz karar verin", "ona göre", "bekliyoruz" kararı erteler ya da bize bırakır (bağlamı
                            # `_erteleme_var`'da); tur 11: "-dığında", "-dıktan sonra", "-madan önce", "takdirde"
                            r"|karar\s+ver(?:ecek|ece[gk]|ir|elim|sin|in)\w*|ona\s+gore|buna\s+gore|bekl\w*|" + _ZAMAN_BAGI_DESEN
                            + r"|\w+[dt][iu]g(?:inda|unda|inde|unde)|\w+[dt][iu]k(?:tan|ten)\s+sonra|\w+m[ae]d[ae]n\s+once"
                            r"|takdirde|durumunda|sartiyla|kosuluyla)\b")
# tur 12 (O-3), tur 13 (Orta-3), tur 14 (Orta-2, Orta-5): planın bir yerini anan istekte zaman sözü yalnız o yere giren, geçen, gelen ya da
# o yeri açan, gören hareketin zamanıysa isteğin betimidir ("kapıdan girince soldaki …", "salona girdikten sonra sağdaki …", "mutfağa
# girmeden önce …", "kapı açıldığında", "pencereye gelince"); öteki zaman ("kapora yatınca", "tapu alındığında", "havale yapıldığında",
# "teklif kabul edildiğinde") seçimin zamanı da olabilir: sorulur (`_betim_zamani`). Tur 15 (O-2): yer sözü yön eki almış oda, kapı ya da
# pencere olmalı ("kapıdan", "salona", "yatak odasına", "yatak odası 1'e"; "eve", "kapılar", "ölçü", "usta" değil); kapı ve pencerenin
# açılıp kapanması yalın da olur ("kapı açıldığında"). Bakma ve görme fiili ("salona bakınca söyleriz") ve bizim kararımızı anan fiil
# ("bakarız", "söyleriz", "sevinirim") betim değildir
_HAREKET_KOKU = ("gir", "gec", "gel", "cik", "don", "yuru", "ac", "kapa", "ilerle")
_YON_EKI = {"e", "a", "ye", "ya", "ne", "na", "den", "dan", "ten", "tan", "nden", "ndan"}
_BIZ_FIILI = ("riz", "ruz", "rim", "rum", "giz", "cegim", "cagim", "elim", "alim", "ayim", "eyim")   # tur 19: "bir sorayım"
# tur 16: zaman sözünün hemen ardından gelen konum sözü ("soldaki", "sağdaki", "karşıdaki") ve onun ardındaki oda, kapı ya da pencere
# hareketi betim yapar ("eve girince soldaki yatak odası", "salondan bakınca soldaki …", "salona oturunca karşıdaki …"); konum sözü yoksa
# "eve gelince", "eve dönünce" seçimin zamanıdır
_KONUM_SOZU = re.compile(r"(?:sol|sag|karsi|on|arka|yan|orta|kose|ust|alt|ic|dis|iceri|disari|ilk|son)(?:da|de|ta|te)ki")
_KONUM_FIILI = _HAREKET_KOKU + ("bak", "otur")
# tur 16 (O-B): betimi bozan bizim fiilimiz yalnız kararı erteleyen ya da bize bırakan fiildir ("bakarız", "söyleriz", "döneriz",
# "karar veririz"); isteğin kendi fiili ("istiyoruz", "yapalım", "ekleyelim", "rica ederiz", "seviniriz") betimi bozmaz
_BIZ_ERTELEME_KOKU = ("bak", "soyle", "dusun", "karar", "haber", "bildir", "konus", "gorus", "danis", "sor", "don", "ilet", "yaz", "ara",
                      "kontrol", "incele", "degerlendir", "netles", "kesinles", "sec", "belirle", "goster", "anlas", "ver",
                      "gor", "anla", "halle", "teyit", "ogren", "olc", "tespit", "hesapla",   # tur 17 (O-K): "görürüz", "anlarız"
                      "ayarla")                                                               # tur 18: "sonra ayarlarız"
# tur 17 (O-B): istek kipi ("120x180 yazalım", "verelim", "seçelim") isteğin kendi fiilidir; yalnız düşünme ve konuşma fiili ya da "karar"dan
# sonra ("bakalım", "konuşalım", "karar verelim") ertelemedir
_BIZ_ISTEK_KIPI = ("elim", "alim", "ayim", "eyim")
_BIZ_ISTEK_ERTELEME = ("bak", "dusun", "konus", "gorus", "danis", "bekle", "gor", "anla", "degerlendir", "incele", "netlestir",
                       "kesinlestir", "sor")
# tur 19 (O1), tur 20 (O2): sonraki zamanla istek kipi ertelemedir ("sonra seçelim", "sonra değiştirelim", "yarın tekrar yazalım"); yalnız
# işin kendisi ("yarın imzalayalım", "haftaya başlayalım", "sonra gönderelim", "yarın uğrayalım") değil (`_SONRA_IS_KOKU`)
_SONRA_IS_KOKU = ("imza", "basla", "gonder", "ode", "gel", "ugra", "yatir", "devam", "kur", "sevk", "getir", "yukle", "tasi", "teslim",
                  "cik", "yola", "bulus")
_SONRA_ERTELEME_KOKU = ("sec", "belirle", "karar", "netles", "kesinles", "degerlendir", "incele", "konus", "gorus", "danis", "dusun",
                        "bak", "gor", "kontrol", "teyit", "hesapla", "olc", "ayarla", "halle", "sor", "don", "anlas", "ara", "ogren",
                        "tespit", "bildir", "haber", "soyle")
# tur 18 (Orta 6): "sonra", "ileride" gibi sonraki zamanla istek kipi de ertelemedir ("… 120x180 olsun sonra seçelim")
_SONRAKI_ZAMAN = ("sonra", "ileride", "sonradan", "yarin", "haftaya", "sonraki")
# tur 17: kararın sonra belli olacağını söyleyen söz ("netlik kazanır", "belli olur", "anlaşılır") betim değildir
_BELLI_OLMA_KOKU = ("netlik", "netles", "kesinles", "belli", "anlasil", "belirginles")


def _belli_olma(sozler: list[str]) -> bool:
    """Kararın sonra belli olacağını söyleyen söz ("netlik kazanır", "belli olur", "ortaya çıkar"; "ortaya bakan pencere" değil)."""
    return any(w.startswith(_BELLI_OLMA_KOKU) or (w == "ortaya" and i + 1 < len(sozler) and sozler[i + 1].startswith("cik"))
               for i, w in enumerate(sozler))
# tur 17 (O-K): "kontrol ederiz", "teyit ederiz" de ertelemedir
_ERTELEME_ADI = ("kontrol", "teyit", "tespit", "karar", "olcum", "hesap", "revize", "gozden")   # tur 20: "sonra revize edelim"


_ERTELEME_DOLGU = {"ele", "yeniden", "bastan",                                  # tur 20: "sonra yeniden ele alalım"
                   "sonra", "bir", "de", "da", "biz", "bunu", "onu", "sunu", "bunlari", "hepsini", "tekrar", "yine", "beraber",
                   "birlikte", "musteriyle", "musteriye", "musteri", "musterimiz", "musterimizle", "ile", "once", "daha", "hele",
                   "simdilik", "ilk", "kez", "yerinde", "sahada", "ama", "ve", "ancak", "fakat", "yalniz", "tabi", "tabii", "bence",
                   "olarak", "kesin", "ayrica", "bi", "bakalim", "hemen", "en", "son", "gec", "ki", "o", "zaman", "simdi", "ondan",
                   "ardindan", "sonrasinda", "sizinle", "size", "siz", "sizlerle", "esimle", "hanimla", "ustayla", "ekiple"}


def _yalin_erteleme(sozler: list[str]) -> bool:
    """Cümle yalnız bizim ertelememizden mi kurulmuş (tur 18 kalanı, Orta 6): "sonra kontrol edelim", "bir bakalım", "teyit ederiz",
    "ölçüm yaparız", "müşteriye teyit ettirelim". Konusu olan cümle ("rengini sonra seçeriz") o konunun ertelemesidir."""
    if not sozler or not _biz_ertelemesi(sozler) or _veda(sozler) or _karar_bildirimi(sozler):
        return False                                           # "görüşürüz" vedalaşmadır; "kararı veriyoruz" karar bildirimidir
    return all(w in _ERTELEME_DOLGU or w.startswith(_ERTELEME_ADI + _SONRAKI_ZAMAN + _KARAR_ZAMANI) or w.endswith(_BIZ_FIILI)
               for w in sozler)


def _ertelemeli(sozler: list[str]) -> bool:
    """Cümle yalın erteleme mi ya da seçimin yükleminden sonrası yalın erteleme mi ("1 olsun bir bakalım", "Ç8801 olsun sonra bir
    bakalım"; tur 19, Y3). Soru eki atılır ("müşteriye soralım mı?", "bir düşünelim mi?")."""
    ws = [w for w in sozler if not _SORU_EKI.fullmatch(w)]
    j = max((n for n, w in enumerate(ws) if w in _YUKLEM_SOZU), default=-1)
    return _yalin_erteleme(ws) or (j >= 0 and _yalin_erteleme(ws[j + 1:]))


def _biz_ertelemesi(sozler: list[str]) -> bool:
    """Cümlede kararı erteleyen ya da bize bırakan bizim fiilimiz var mı (tur 16, O-B; tur 17, O-K, O-B)."""
    sonraki_zaman = any(w.startswith(_SONRAKI_ZAMAN) for w in sozler)
    for i, w in enumerate(sozler):
        if not w.endswith(_BIZ_FIILI) or _BEKLEME_OLUMSUZ.fullmatch(w) or _ERTELEME_OLUMSUZ.fullmatch(w):
            continue                                           # tur 40 (önceden var): "2 olsun. Bekletmeyelim", "ertelemeyelim" ivediliktir
        o = sozler[i - 1] if i else ""
        if w.endswith(_BIZ_ISTEK_KIPI):
            if (w.startswith(_BIZ_ISTEK_ERTELEME) and not w.startswith("anlat")) or o.startswith(("karar",) + _ERTELEME_ADI) \
                    or (sonraki_zaman and not w.startswith(_SONRA_IS_KOKU)):
                return True                                    # tur 18: "kontrol edelim", "… sonra seçelim"
            continue
        if (w.startswith(_BIZ_ERTELEME_KOKU) and not w.startswith("anlat")) \
                or (w.startswith(("ed", "yap", "eyle")) and o.startswith(_ERTELEME_ADI)):   # tur 40: "anlatırız" anlamak değildir
            return True
    return False
# tur 16 (O-C): "içeriden/dışarıdan bakınca", "içeri girince" bakışın yeridir
_DIS_IC = ("iceri", "disari", "iceriye", "disariya", "iceriden", "disaridan")
# tur 16 (O-G): yer sözünün önünde yalnız yerin parçası ya da dolgu olabilir ("yatak odasına", "lütfen kapıdan"); özne ya da zaman ("usta
# eve", "akşam eve", "hanım evine", "malzeme eve") seçimin zamanıdır
_YER_ONEKI = {"yatak", "oturma", "misafir", "cocuk", "ebeveyn", "calisma", "ana", "on", "arka", "ic", "dis", "buyuk", "kucuk", "ilk",
              "son", "sag", "sol", "ust", "alt", "bu", "su", "o", "lutfen", "ayrica", "bir", "de", "da", "ve", "peki", "ama"}
# tur 12 (Y-2, O-4), tur 13 (Orta-4): emirle biten zaman bağı yalnız bizim işimizin zamanıysa o emrin zamanıdır: öznesiz ya da işimizi
# anan "bitince", "tamamlanınca", "hazırlanınca", "çizince" ("çizim bitince gönderin"), öznesiz ya da işimizi anan "hazır/müsait
# olunca" ("hazır olunca haber verin"), "vaktiniz olunca", "sıra gelince". Müşterinin, paranın ya da işin öteki tarafının zamanı
# ("netleşince", "kapora yatınca", "ödeme bitince", "sözleşme tamamlanınca", "kapora hazır olunca", "inşaat bitince") seçimin zamanıdır
_IS_SOZU = {"cizim", "cizimi", "cizimler", "cizimleri", "plan", "plani", "proje", "projesi", "pdf", "teklif", "teklifi", "gorsel",
            "gorseli", "dosya", "dosyasi", "is", "isiniz", "isimiz", "siz", "sizin"}
# müşterinin kararı dışında seçimi bağlayabilen konu (para, belge, iş yeri): bu sözü anan koşul ve zaman istekte de seçimin olabilir
_BAGLI_KONU = ("kapora", "avans", "odeme", "kredi", "sozlesme", "fiyat", "stok", "banka", "butce", "imza", "evrak", "insaat",
               "arsa", "ruhsat", "izin", "maas", "taksit", "pesinat", "senet", "nakit", "tapu", "havale", "tutar")
_PARA_SOZU = {"para", "parasi", "parayi", "parasini", "paramiz", "paraniz", "paramizi", "paranizi", "paralar", "paralari", "parayla",
              "paranin", "paraya", "parada", "paradan", "parasal"}   # tur 14: "paravan" değil
_HABER_SOZU = re.compile(r"haber\s+ver\w*|bildir\w*")
_ZAMAN_BAGI = re.compile(_ZAMAN_BAGI_DESEN)
# hakem tur 9 (D-1): emir kipi ("haber verin", "bize bildirin") bayinin bizden istediğidir, erteleme değildir
_HABER_EMRI = re.compile(r"haber\s+verin(?:iz)?|bildirin(?:iz)?")
# hakem tur 9 (Y-4): koşul kipi ("onaylarsa", "olursa", "isterse", "uygunsa", "iyiyse"): seçim koşula bağlıdır, sorulur
# tur 11 (Y-2, Y-3): koşul eki ünsüzden sonra "-sa/-se" her sözde koşuldur ("stok varsa", "fiyat makulse", "düşükse", "kabul etmişse");
# "-sa/-se" ile biten ad ("Bursa", "terse", "Ayşe") koşul değildir (`_KOSUL_DISI`). "varsa" ardından cümle bize bir emirle biterse
# ("sorun varsa arayın", "yer varsa banyoya pencere ekleyin") o emrin koşuludur, çatının değil (`_kosul_var`)
_KOSUL_SOZU = re.compile(r"\w+[bcdfghjklmnprstvyz]s[ae]|\w+rs(?:eniz|aniz|ek|ak|en|an)|\w+m[ae]zs(?:ak|ek|am|em|an|en|aniz|eniz)")
_KOSUL_DISI = {"bursa", "terse", "ayse", "arsa", "dansa", "kursa", "pense", "elsa", "salsa",
               "neyse", "oyleyse", "boyleyse", "fransa"}                 # tur 12 (O-1, D): "Neyse 2 olsun", "Öyleyse 2 olsun", "Fransa'da"
# tur 12 (O-5): "varsa" + emir yalnız sorun sözüyle emrin koşuludur ("sorun varsa arayın"); "stok varsa gönderin", "imkan varsa çizin",
# "müşteri onayı varsa çizin" seçimin koşuludur: sorulur
_VARSA_KONU = ("sorun", "problem", "soru", "eksik", "hata", "sikinti", "takil", "yanlis", "aksilik", "merak")
# tur 13 (Orta-3): planın bir yerini anan istekte yalnız bu koşullar isteğindir ("mümkünse yatak odası 2 penceresi …", "isterseniz …",
# "yer varsa banyoya pencere ekleyin"); "fiyatı uygunsa yatak odası …" seçimin koşulu da olabilir: sorulur
_ISTEK_KOSULU = {"mumkunse", "isterseniz", "istersen", "isterseydiniz"}
_ISTEK_VARSA = ("yer", "alan", "imkan", "olanak", "bosluk", "mesafe")
# tur 14 (Orta-1): istekteki koşuldan hemen sonra nezaket sözü gelirse ("… yapabilirseniz sevinirim", "… olursa iyi olur") koşul isteğin
# ricasıdır, seçimin koşulu değildir (cümle müşteriyi ya da parayı anmıyorsa)
_RICA_SOZU = ("sevinir", "memnun", "makbule", "minnettar")
# tur 15 (O-1): yalnız isteğin kendi fiili ("yap", "et", "ol", "koy" …) ve hemen önünde ölçü ya da planın bir yeri ("120x180 yapabilirseniz
# sevinirim", "120x180 olursa iyi olur"); "hanım beğenirse iyi olur", "patron kabul ederse", "ucuz olursa" seçimin koşuludur
_RICA_FIILI = ("yap", "ed", "ol", "koy", "cevir", "degistir", "ekle", "kaldir", "tasi", "buyut", "kucult", "genislet", "uzat", "kisalt",
               "ver", "yaz", "sec", "belirle", "ciz")            # tur 17 (O-B): "120x180 verirseniz seviniriz"
# tur 16: koşulla nezaket sözü arasındaki pekiştirme ("120x180 olursa çok iyi olur", "yaparsanız çok sevinirim", "yapabilirseniz bizi
# memnun edersiniz") atlanır
_RICA_ARASI = ("cok", "pek", "gercekten", "cidden", "bizi", "beni", "bizleri", "hepimizi", "daha")
# tur 16 (O-H): olumsuz koşul ("olmazsa", "yapmasanız") ve olumsuz nezaket ("memnun olmayız", "iyi olmaz") rica değildir
_RICA_OLUMSUZ = ("olmaz", "olmay", "kalmaz", "kalmay", "degil")
# tur 13 (Orta-2): "-rsen/-rsan" ile biten fiil (koşul) adla karışmaz; ad sayılmaz
_FIIL_RSEN = ("ister", "eder", "der", "olur", "secer", "bakar", "alir", "verir", "yapar", "gelir", "onaylar", "begenir", "kalir",
              "gorur", "bulur", "sorar", "dusunur", "uyar", "kabul")
# tur 12 (Y-1, Y-3): onay kökünün olumsuz biçimi ("onaylamadı", "onaylayamadık", "onaylatmadık", "onaylatamadık", "onaylanamaz"; "-mış",
# "-mak" değil) ve onay sözünden sonra üç söz içinde "yok", "değil" ya da olumsuz fiil ("onay yok", "onaylamak istemiyoruz", "onay
# vermedi", "onay alamadık") olumsuz onaydır; "onaylıyoruz, sorun yok" değildir (`_OLUMSUZ_DISI`)
# tur 12 (O-2): soru cümlesinde ilgi eki alan çatı ("2'nin fiyatı ne olacak?", "PA-06-K'nın teslimi", "2 numaranın montajı") sorunun
# konusudur, seçim sorusu değildir
# tur 13 (Yüksek-1): yalnız fiyat, teslim, süre, montaj gibi konu sözü izlerse; "2'nin çatısı mı olsa?", "2'nin mi olsun?" seçim
# sorusudur. Sorunun konusu olan çatı seçilen çatı değilse ("1 olsun, 2'nin fiyatı ne olacak?") iki okuma vardır: sorulur
# tur 14 (Orta-3): ilgi eki yalnız seçim sözü izlerse ("mı", "-ki", çatı, çatının adı, "olsa", "olsun", "seç", "tercih") seçim sorusudur;
# öteki ilgi eki sorunun konusudur ("2'nin rengi, eğimi, sacı, de fiyatı, toplam fiyatı ne olacak?"). Oda programı ("2+1'in fiyatı")
# çatı numarası değildir
_IYELIK = re.compile(r"(?:\S+?['’`´]\s*(?:n[ıiuü]n|[ıiuü]n|y[ıiuü]n)|\b\d+\s*(?:n[ıiuü]n|[ıiuü]n)|\b\d+\s+numara(?:n[ıi]n|s[ıi]n[ıi]n))"
                     r"(?!\s*(?:m[ıiuü]\b|ki\b|[çc]at|k[ıi]rma|be[şs]ik|cumba|kalkan|ol(?:s|ac|ur|ma)|se[çc]|tercih))",
                     re.IGNORECASE)
# tur 15 (Y-1), tur 16 (O-A): kıyas sorusunda ilgi ekinden sonra ad ve soru eki ("2'nin şekli mi daha iyi?") de kıyastır; yüklemli soruda
# ("2'nin rengi mi olacak?") sorunun konusudur
_IYELIK_KIYAS = re.compile(_IYELIK.pattern[:-2] + r"|\S+\s+m[ıiuü]\b))", re.IGNORECASE)
# tur 16 (O-A): birimli sayı ("teslim 3 hafta mı?", "montaj 3 gün mü?") setin numarası değildir
_BIRIM_KOKU = ("hafta", "gun", "yil", "sene", "saat", "dakika", "metre", "adet", "tane", "kat", "kisi", "lira", "bin", "milyon", "derece",
               "kilo", "oda", "pencere", "kapi", "banyo", "yatak", "ayda", "ayl", "aylik", "taksit", "tir", "parca", "parti", "sefer", "kez",
               "defa", "arac", "kamyon", "senet", "usta", "ekip", "isci", "milim", "mili", "salon", "tuvalet", "balkon", "teras",
               "kanat", "metrekare", "litre")
_BIRIM_SOZU = {"ay", "aya", "ayi", "ayin", "aydan", "m", "tl", "kg", "mt", "cm", "mm", "m2", "ton", "dk", "yuz", "wc", "lt"}
# tur 17: birim öneki başka sözü yutmaz ("katalog", "kışın"); sayı aralığı ("2-3 hafta", "2,5 ay", "2 ila 3 hafta") ve "iş günü" de birimlidir
_BIRIM_DISI = ("katalog", "katki", "katil", "kisin")
_ARALIK_SOZU = {"ila", "veya", "ya", "yada", "yahut", "ile", "ve"}


def _birimli(ws: list[str], i: int) -> bool:
    """`ws[i]` (sayı) bir birimle mi geliyor ("3 hafta", "2-3 hafta", "2,5 ay", "3 iş günü"; tur 16, O-A; tur 17)."""
    j = i + 1
    while j < len(ws) and j < i + 4 and (ws[j].isdigit() or ws[j] in _ARALIK_SOZU):
        j += 1
    x = ws[j] if j < len(ws) else ""
    if x == "is" and j + 1 < len(ws) and ws[j + 1].startswith("gun"):
        return True
    return x in _BIRIM_SOZU or (x.startswith(_BIRIM_KOKU) and not x.startswith(_BIRIM_DISI))
# tur 16 (Y-A): kıyas sorusunda sıra sözü ("ikincisi daha mı iyi?") çatı numarasıdır; "hangisi", "diğeri" seçimi açar
_SORU_SIRASI = re.compile(r"(ilk|birinci|ikinci|ucuncu|sonuncu)(?:s[iu]|i)?")
# tur 17 (Y-A', O-M): sorudaki setin zamiri ("hangisi olsun?", "en iyisi hangisi?", "hangisini önerirsiniz?", "ilki salona daha mı
# uygun?", "diğeri", "öbürü") ve çatıyı anan sıfat ("başka çatı", "diğer ikisi", "hangi çatı") seçimi açar: sorulur. Başka bir şeyin
# çoğulundan seçen zamir ("kapılardan hangisi") ve sıfat sıra sözü ("ilk taksit", "birinci kalite", "öteki evin teslimi") sorunun konusudur
_SET_ZAMIRI = re.compile(r"hangisi\w*|(?:ilk|birinci|ikinci|ucuncu|sonuncu)(?:s[iu]\w*|i|in|ini|ine|inden|nden|y[iuea]"
                         r"|n[iu]n|d[ea]n)|digeri\w*|digerleri\w*"
                         r"|oburu\w*|oburleri\w*|otekisi\w*|otekiler\w*|oteki(?:n\w*|ne|nde|nden)|baskasi\w*")
_SET_SIFATI = ("diger", "obur", "oteki", "baska", "hangi", "ilk", "birinci", "ikinci", "ucuncu", "son", "sonuncu")
_SET_ADI = ("cati", "ikisi", "ucu", "ikisinden", "ucunden", "secenek", "alternatif")
# tur 18 (Yüksek 1, Orta 1): zamir gibi kullanılan sıfat ("ikinci daha mı iyi?", "öteki daha mı iyi?", "ikinci de olur mu?", "ikinci numara",
# "ikinci olsa"): ardından kıyas, dolgu, yüklem ya da "numara" gelir
# tur 20 (Y1): sıfattan sonraki söz önekle okunur ("olabilir", "olursa", "tercihimiz", "numaraya"); istisna `_sira_sifati`
_SIFAT_ZAMIR_ONEK = ("daha", "numara", "olsa", "olsun", "olur", "olabil", "olacak", "olmas", "iyi", "guzel", "uygun", "mantik", "secenek",
                     "tercih", "sira", "yapil", "secil", "alin", "gecel", "nasil")   # tur 20 kalanı: "1 olsun, ikinci nasıl?"
# tur 19 (O3), tur 20 (Y1): sıra sözünden sonra sayma ve derece sözü ("ilk defa", "son derece", "son dakika", "ikinci kez")
# tur 21 (O5): "ilk önce", "ilk başta", "ilk hafta", "ilk gün", "ilk sorum", "ilk adım"; tam söz: "ilk ay", "ilk iş", "ikinci el"
_SIRA_DISI_ARDI = ("defa", "kez", "sefer", "derece", "dakika", "saniye", "kadar", "olarak", "hal", "elden", "agizdan",
                   "once", "basta", "bastan", "hafta", "gun", "yil", "sene", "soru", "adim")
_SIRA_DISI_TAM = {"ay", "ayi", "ayda", "is", "isi", "isimiz", "el", "eli", "islem", "islemi", "islemler", "islemimiz"}   # tur 22 (O6)
_SIFAT_FIIL = re.compile(r"\w+(?:[ae]c[ae]k|[ae]n|d[iu]g[iu]|t[iu]g[iu]|m[ae]s[iu])")   # tur 22 (O6): "yapılması gereken"
# tur 22 (Y1): sıfat-fiil, "nasıl" ve değer sözünden sonra "bir" + setin adı ("başka nasıl bir çatı", "ikinci seçilen bir çatı", "başka
# seçilecek bir seçenek") setin seçeneğidir
_SET_ADI_KOKU = ("cati", "secene", "alternatif", "opsiyon", "kirma", "besik", "cumba", "kalkan", "model", "tip", "marka", "cins", "cesit")


_GENEL_SET_ADI = ("model", "tip", "marka", "cins", "cesit", "opsiyon")


def _genel_ad_konulu(ad: str, ardi: list[str]) -> bool:
    """Genel set adı ("model", "tip", "marka", "opsiyon") ardından üç söz içinde çatı dışı konu geliyor mu ("nasıl bir marka boya",
    "nasıl bir opsiyon var ödemede"; tur 23, O8): o konunun adıdır."""
    return ad.startswith(_GENEL_SET_ADI) and any(_konu_adi(a) for a in ardi[:3])


def _sira_sifati(w: str, x: str, x2: str = "", x3: str = "", ardi: list[str] | None = None) -> bool:
    """Sıra sözü (`w`) ardındaki sözle (`x`, `x2`) sıfat mı (çatı numarası değil): çatı dışı konu ("ilk taksit", "birinci kalite", "ikinci
    kapı"), sayma ya da derece sözü ("ilk defa", "ikinci kez", "ilk önce", "ilk iş"), "ilk/son" + plan ("ilk planda", "son plan": zamanın
    planı), ya da sıfat-fiil ya da "nasıl" + belirsiz ad ya da konu ("başka yapılacak bir şey", "ilk yapılacak iş", "başka olması gereken",
    "başka nasıl ödeme"; tur 21, O6)."""
    if _konu_adi(x) or x.startswith(_SIRA_DISI_ARDI) or x in _SIRA_DISI_TAM or (w in ("ilk", "son") and x.startswith("plan")):
        return True
    return bool(_SIFAT_FIIL.fullmatch(x) or x.startswith(("nasil", "olmas", "uygun", "farkli"))) and bool(x2) and (
        (x2 in ("bir", "bi") and not (x3.startswith(_SET_ADI_KOKU) and not _genel_ad_konulu(x3, ardi or [])))
        or x2.startswith(("sey", "bisey", "gerek")) or x2 in _SIRA_DISI_TAM
        or _konu_adi(x2) or (x2.startswith(_SIRA_DISI_ARDI) and not x.startswith(("nasil", "olmas"))))   # tur 22: "başka uygun gün"


def _set_adina_varir(ws: list[str], i: int) -> bool:
    """`i`'deki sıra ya da set sıfatı sıfat-fiil, "nasıl", "farklı" ya da "bir" üstünden setin adına mı varıyor ("ikinci olan çatı",
    "başka nasıl bir çatı", "başka seçilecek bir seçenek"; tur 22, Y1)."""
    j = i + 1
    while j < len(ws) and j <= i + 3 and (ws[j] in ("bir", "bi") or _SIFAT_FIIL.fullmatch(ws[j])
                                          or ws[j].startswith(("nasil", "farkli", "degisik", "uygun"))):
        j += 1
    return i + 1 < j < len(ws) and ws[j].startswith(_SET_ADI_KOKU) and not _soru_konu_adi(ws[j + 1] if j + 1 < len(ws) else "") \
        and not _genel_ad_konulu(ws[j], ws[j + 1:])           # tur 23 (O8): "başka nasıl bir marka boya var?"


_SIFAT_ZAMIR_ARDI = {"daha", "de", "da", "en", "numara", "numarali", "numaradaki", "olsa", "olsun", "olur", "iyi", "iyidir", "guzel",
                     "uygun", "mantikli", "secenek", "secenegi", "tercih", "tercihi", "sira", "siradaki"}   # tur 19 (O3): tam söz
_KIYAS_ARDI = {"daha", "mi", "mu", "de", "da", "iyi", "guzel", "uygun", "olsun", "olsa", "olur", "en"}
# tur 18 (Orta 2): zamirden ya da sıfattan önce çatı dışı bir konu ("kapıların hangisi", "kapı rengi hangisi", "renk seçeneklerinden
# hangisi", "taksitlerin birincisi", "kapı için başka seçenek") sorunun konusudur; sıfattan sonra çatı ve konu ("hangi çatı malzemesi",
# "başka çatı rengi") da
_SORU_KONU_ADI = ("renk", "reng", "malzeme", "taksit", "odeme", "montaj", "nakliye", "teslim", "kaplama", "klima", "dolap", "boya",
                  "fiyat", "kapora", "sozlesme", "etap", "asama", "kalite", "sinif", "sac", "oluk", "olug", "vida", "ekip", "usta", "kat",
                  "model", "tip", "marka", "cins")


def _soru_konu_adi(w: str) -> bool:
    """Çatı dışı bir konunun adı mı (planın yeri ya da `_SORU_KONU_ADI`; tur 18, Orta 2)."""
    return bool(_yer_koku(w)) or (w.startswith(_SORU_KONU_ADI) and not w.startswith(("katalog", "katil", "katki", "tipki"))
                                  and w not in ("ustam", "ustacim", "ustamcim"))   # tur 24 (Y1): "ustam" hitaptır


# tur 19 (Y1): "model", "tip", "marka", "çeşit" setin seçeneğini de anar ("modellerden hangisi", "hangi tip daha iyi?")
_KONU_DISI_AD = ("model", "tip", "marka", "cins", "cesit", "tur")
_EKLI_AD = re.compile(r"\w+(?:n?[iu]n|d[ae]n|t[ae]n)")


def _konu_adi(w: str) -> bool:
    """Çatı dışı bir konunun adı mı (çatı, çatı adı, model ve tip sözü değil; tur 19)."""
    return _soru_konu_adi(w) and not w.startswith(("cati",) + _CATI_AD_KOKU + _KONU_DISI_AD)


# tur 19 ara gerileme: yalın konu adı ("Kapı hangisi olacak?", "Montaj ve nakliye hangisi önce?") konudur; "usta" hitaptır, "kat",
# "model", "tip" setin seçeneğini de anar
_YALIN_KONU = ("renk", "malzeme", "taksit", "odeme", "montaj", "nakliye", "teslim", "teslimat", "kaplama", "klima", "dolap", "boya",
               "fiyat", "kapora", "sozlesme", "etap", "asama", "kalite", "sinif", "sac", "oluk", "vida", "ekip")


def _yalin_konu(w: str) -> bool:
    """Ekisiz (yalnız çoğul ekli) çatı dışı konu adı mı ("kapı", "kapılar", "nakliye", "renkler")."""
    k = _yer_koku(w)
    if k:
        return w in (k, k + "lar", k + "ler")
    return w in _YALIN_KONU or (w.endswith(("lar", "ler")) and w[:-3] in _YALIN_KONU)


# tur 20 (Y2, O7): ölçüt sözü ve ölçüt adı ("fiyat açısından", "fiyat için hangi …") seçimin ölçütüdür, sorunun konusu değil
_OLCUT_SOZU = ("acisindan", "acidan", "bakimindan", "yonunden", "yonuyle", "olarak", "itibariyle")
_OLCUT_KOKU = ("fiyat", "maliyet", "butce", "montaj", "nakliye", "teslim", "kalite", "dayanik", "saglam", "yalitim", "isi", "ekonomi",
               "para", "sure", "zaman")
_OLCUT_SURECI = ("montaj", "nakliye", "teslim")   # tur 22 (O3): "montaj için başka seçenek var mı?" işin sorusu; "fiyat için" ölçüt


def _var_sorusu(ws: list[str], i: int) -> bool:
    """`i`'deki zamir ya da sıfattan sonra varlık sorusu, kıyas ve çatı sözü olmadan ("hangi seçenekler var?", "başka seçenek var mı?";
    tur 21, O7): konunun seçeneklerini sorar."""
    ardi = ws[i + 1:]
    return any(x in ("var", "varmi", "mevcut") for x in ardi) and not any(
        x.startswith(("daha", "en", "cati") + _CATI_AD_KOKU) or (x.startswith(_KIYAS_SIFATI) and x not in ("son", "ilk")) for x in ardi)


def _konu_oncesi(ws: list[str], i: int, sifat: bool = False) -> bool:
    """`i`'deki zamir ya da sıfat çatı dışı bir konunun mu (tur 18; tur 19, Y1): hemen önünde ilgi ya da ayrılma ekli konu ("kapıların
    hangisi", "kapılardan hangisi", "renk seçeneklerinden hangisi", "taksitlerin birincisi"), iyelikli konu ("kapı rengi hangisi") ya da
    sıfattan önce "X için" ("kapı için başka seçenek"); yalın konu adı ("Kapı hangisi olacak?"; kıyas sözü izlemedikçe, yer adında her
    zaman). Öteki söz ölçüttür, seçimi kapatmaz ("fiyat olarak hangisi", "fiyat hangisi daha uygun", "montaj için hangisi", "salona
    hangisi", "usta hangisi")."""
    o = ws[i - 1] if i > 0 else ""
    oo = ws[i - 2] if i > 1 else ""
    nx = ws[i + 1] if i + 1 < len(ws) else ""
    if not o or o[0].isdigit():
        return False
    if o in _OLCUT_SOZU:
        return _konu_adi(oo) and (not oo.startswith(_OLCUT_KOKU) or oo.startswith(_OLCUT_SURECI)) and _var_sorusu(ws, i)
        # tur 20 (O7): "fiyat açısından hangisi" ölçüttür; tur 21 (O7): "ödeme açısından hangi seçenekler var?" konunun sorusudur; tur 22
        # (O3): "fiyat açısından başka seçenek var mı?" ölçüttür, "montaj bakımından hangi seçenekler var?" işin sorusu
    if o == "icin":
        return sifat and _konu_adi(oo) and (not oo.startswith(_OLCUT_KOKU) or (oo.startswith(_OLCUT_SURECI) and _var_sorusu(ws, i))) \
            and not nx.startswith(("cati",) + _CATI_AD_KOKU + _KONU_DISI_AD)   # tur 20 (Y2): "fiyat için hangi çatı daha iyi?"; tur 21
                                                                               # (O7): "montaj için başka seçenek var mı?"
    if _EKLI_AD.fullmatch(o) and (_konu_adi(o) or _konu_adi(oo)):
        return True
    if not sifat and _yalin_konu(o):
        s = ws[i + 1] if i + 1 < len(ws) else ""
        return bool(_yer_koku(o)) or not (s.startswith(("daha", "en")) or s.startswith(_KIYAS_SIFATI) or s in ("mantikli", "makul"))
    return _konu_adi(o) and bool(re.fullmatch(r"\w+s?[iu]", o)) and _konu_adi(oo)   # "kapı rengi hangisi"


# tur 19 (Y2): ayrık soruda konum ("soldaki mi sağdaki mi"), gösterme ("bu mu o mu"), kıyas ("ucuz mu pahalı mı") ve sayı sözü setin
# seçeneklerini anar
_AYRIK_SET_SOZU = {"bu", "su", "o", "bunu", "sunu", "onu", "bunlar", "sunlar", "onlar", "biri", "birisi", "obur", "oteki", "diger"}
_KIYAS_SIFATI = ("ikisi", "ucuz", "pahali", "duz", "egim", "dik", "yatik", "iyi", "guzel", "uygun", "buyuk", "kucuk", "yuksek", "alcak", "genis", "dar", "kisa", "uzun", "sade",
                                  "sik", "modern", "klasik", "hafif", "agir", "saglam", "basit", "yeni", "eski", "ilk", "son",
                                  # tur 20 (O7): "montaj hangisi kolay?", "sivri mi basık mı?", "saçaklı mı saçaksız mı?"
                                  "kolay", "zor", "hesapli", "dayanik", "hizli", "yavas", "sivri", "basik", "sacak", "sicak", "serin",
                                  "ekonomik", "kaliteli", "pratik")
# tur 20 (düşük): ayrık soruda bulunma ekli konum sözü setin seçeneğidir ("solda mı sağda mı"); "salonda mı mutfakta mı" değil
_SIRA_KOKU = ("birinci", "ikinci", "ucuncu", "dorduncu", "sonuncu")
_KONUM_DA = {"solda", "sagda", "ortada", "sonda", "basta", "ilkte", "onde", "arkada", "ustte", "altta", "yanda"}


def _ayrik_secenek(ws: list[str], set_sozu) -> bool:
    """Soruda çatı dışı iki seçenek ayrık soruyla sayılıyor mu ("PVC mi alüminyum mu?"; tur 18 kalanı): "hangisi" onlardandır. Konum,
    gösterme, kıyas, sıra ve sayı sözü ("soldaki mi sağdaki mi", "bu mu o mu", "ucuz mu pahalı mı") setin seçeneğidir (tur 19, Y2)."""
    def setin(w):
        return set_sozu(w) or w[:1].isdigit() or w in _AYRIK_SET_SOZU or w.startswith(_KIYAS_SIFATI + _SIRA_KOKU) \
            or w.endswith(("daki", "deki", "taki", "teki")) or w in _KONUM_DA or w in ("yazin", "kisin") \
            or (w.endswith(("da", "de", "ta", "te")) and not _yer_koku(w) and not _soru_konu_adi(w)) \
            or bool(_SET_ZAMIRI.fullmatch(w)) or w in _SET_SIFATI
    for i in range(len(ws) - 3):
        a, m1, b, m2 = ws[i:i + 4]
        if not (_SORU_EKI.fullmatch(m1) and _SORU_EKI.fullmatch(m2)) or _SORU_EKI.fullmatch(a) or _SORU_EKI.fullmatch(b):
            continue
        konulu = i + 4 < len(ws) and _konu_adi(ws[i + 4]) and all(
            x.endswith(("da", "de", "ta", "te")) and not set_sozu(x) and not x.startswith(_KIYAS_SIFATI + _SIRA_KOKU) for x in (a, b))
        if konulu or (not setin(a) and not setin(b)):
            return True                                        # tur 22 (O7): "kasımda mı aralıkta mı teslim?"
    return False


def _set_zamiri(ws: list[str]) -> bool:
    """Soru cümlesi setin bir seçeneğini zamirle ya da çatı sıfatıyla mı anıyor (tur 17, Y-A', O-M; tur 18). Zamirden ya da sıfattan
    önce çatı dışı bir konunun adı geçiyorsa o konunun sorusudur."""
    for i, w in enumerate(ws):
        x = ws[i + 1] if i + 1 < len(ws) else ""
        x2 = ws[i + 2] if i + 2 < len(ws) else ""
        zamir = bool(_SET_ZAMIRI.fullmatch(w)) and x != "kadar"                     # tur 19 (O3): "ikinciye kadar"
        sifat = w in _SET_SIFATI and (
            (x.startswith(_SET_ADI + _CATI_AD_KOKU) and not _soru_konu_adi(x2))      # "başka çatı" ("başka çatı rengi" değil)
            or (x.startswith(_KONU_DISI_AD) and w != "son" and not _konu_adi(x2))    # tur 19 (Y1), tur 20 (Y2): "hangi tip daha iyi?",
                                                                                     # "hangi modeli seçelim?" ("hangi model kapı", "son
                                                                                     # model mi?" değil)
            or (x.startswith("plan") and w not in ("ilk", "son"))                    # "ikinci planı da gönderir misiniz?" ("son plan bu mu?" değil)
            or not x or bool(_SORU_EKI.fullmatch(x))
            or (x in ("de", "da", "en") and not x2.startswith(("bir", "bi", "sey", "bisey", "ne")))    # "başka da bir şey lazım mı?" değil
            or (x.startswith(_SIFAT_ZAMIR_ONEK) and not _sira_sifati(w, x, x2, ws[i + 3] if i + 3 < len(ws) else "", ws[i + 4:]))
            or x == "icin"                                                           # tur 21 (Y3): "ikinci için fiyat ne olur?"
            or _set_adina_varir(ws, i))                                              # tur 22 (Y1): "başka nasıl bir çatı olabilir?"
        if not (zamir or sifat):
            continue
        if _konu_oncesi(ws, i, sifat=sifat and not zamir) or (zamir and w.startswith("hangisi") and _isin_hangisi(ws, i)):
            continue                                           # "kapıların hangisi", "kapı için başka seçenek", "taksitlerin birincisi";
        return True                                            # tur 37: "günlerden hangisi olursa", "kombinin hangisi olduğu"
    return False


def _soru_numaralari(ws: list[str], numaralar: dict, harfler: dict) -> set[str]:
    """Soru cümlesindeki setin numarası ve harfi; birimli sayı değil (tur 16, O-A)."""
    son = set()
    for i, w in enumerate(ws):
        if (w in numaralar and _birimli(ws, i)) or not (numaralar.get(w) or harfler.get(w)):
            continue
        son.add(numaralar.get(w) or harfler.get(w))
    return son
_ODA_PROGRAMI = re.compile(r"\d\s*\+\s*\d")
_ODA_BOSLUGU = re.compile(r"(\d)\s*\+\s*(\d)")
_ODA_PROGRAMI_SOZ = re.compile(r"\d\+\d\S*")
# tur 15 (Y-1): seçimi karşılaştıran soru ("1 olsun. 2 mi daha iyi?", "K mı daha iyi?", "2'nin şekli mi daha iyi?"): soru eki ya da "daha"
_SORU_EKI = re.compile(r"m[iu](?:dir|dur|ydi|ydu|yiz|yuz|sin|sun|siniz|sunuz)?")
# tur 13 (Yüksek-2): "-maktan/-makta" ("onaylamaktan vazgeçtik", "onaylamakta tereddüt ediyoruz") da; "onaylamaktayız" değil
_ONAY_OLUMSUZ = re.compile(r"(?!onayla(?:t|n)?maya$)onayla(?:t|n|s)?(?:y?a)?m(?!is|ak|ek)\w*"   # "onaylamaya hazırız" değil
                           r"|onayla(?:t|n)?mak(?:tan|ta(?!y[iı][mz]|dir))\w*")
_OLUMSUZ_FIIL = re.compile(r"\w+?m[ae](?:d[iu]|y[aei](?!n)|m[iu]s)\w*|\w+?m[iu]yor\w*|\w+?m[ae]z|\w*[^a\W]m[ae]m")   # "vermez", "veremem"
_CEKINCE_KOKU = ("vazgec", "tereddut", "cekin", "zorlan", "zor", "erken", "imkansiz")
_OLUMSUZ_DISI = ("sorun", "problem", "soru", "itiraz", "sikinti", "mahzur", "engel", "degisiklik", "eksik", "hata", "isteg", "istek",
                 "talep", "baska", "diyecek", "diyece", "soyleyece", "isteyece", "sey", "ek")
# tur 14: `_OLUMSUZ_DISI` yalnız yokluk bildiren olumsuzla ("sorun yok", "sorun olmaz", "değişiklik istemiyoruz") onayı olumsuzlamaz;
# "onay sorunu çözülmedi" olumsuz onaydır. "onaylamak zorundayız", "onaylıyoruz erkenden gönderin" çekince değildir
_YOKLUK_SOZU = ("yok", "olmaz", "olmay", "olmad", "istemiy", "istemey", "istemez", "gerekmiy", "gerekmez", "cikmad", "cikmaz", "yasamad",
                "yasamay", "degil")
_CEKINCE_DISI = ("zorunda", "erkenden", "zorunlu")   # tur 23 (O2): "zorunlu olarak pencere eklensin"
# hakem tur 10 (Y-1), tur 11 (O-1): onay kökünün yalnız olumsuz ("onaylamadı"), gelecek ("onaylayacak"), zaman ("onaylayınca", "onayından sonra") ve koşul
# ("onaylarsa") biçimleri ile "onay alalım", "onayını bekliyoruz", "onayı gelince" ertelenmiş onaydır; öteki biçimler onaydır
# ("onayımızdır", "onayımızı veriyoruz", "onaylanmış"; tur 10'un onay listesi bunları soruyordu)
_ONAY_ERTELEME = re.compile(r"\bonay\w*\s+(?:sonra|once|al(?:alim|acagiz|iriz|ip|in|sin|inca)|bekl\w*|gel\w*|cik\w*)\b")
# tur 10 (O-3): istekte "ikisi"yi pencere yapan ölçü ("120x180"); başka rakam ("3 gün içinde") değil
_OLCU_DESENI = re.compile(r"\d+\s*[x×*/]\s*\d+")
# tur 10 (O-2): devrik sayıdan önce bu kökler gelirse sayı o şeyindir ("pencere 1 olsun", "kapı 3 olsun", "yükseklik 3 olsun")
_EV_ADI_EK = ("yuksek", "kat", "boy", "genis", "derin", "sayi", "adet", "tane", "olcu", "kalin", "kanat", "kapi", "pencere")
_EV_ADI_DISI = ("katalog", "katil", "boya")                    # tur 11 (O-3): "katalogdaki 3 olsun", "Katılıyorum 2 olsun" çatı numarasıdır
# tur 11 (O-2): "bekliyoruz" yalnız müşterinin kararını beklerken ertelemedir ("müşterinin cevabını bekliyoruz"; "teklifi bekliyoruz" değil)
_KARAR_KONU = ("musteri", "karar", "cevap", "yanit", "donus", "fikir", "onay", "esi", "esinin", "sahib")
_BEKLEME_KONU = _KARAR_KONU + ("haber",)
# hakem tur 9 (O-1): istekte "ikisi" bu köklerle gelirse oda ya da pencere sayısıdır
# hakem tur 9 (D-2 eşi): sayıdan sonra seçim fiili ("Biz de 2 diyoruz", "müşteri 2 dedi", "2'yi seçtik") çatı numarasına atıftır
_SECIM_FIILI = ("diyor", "dedi", "dedik", "secti", "secelim", "seciyor", "tercih", "istiyor", "istedi")
_SAYI_EKI = {"yi", "i", "u", "yu", "ni", "nu"}                 # "2'yi seçtik" → "2 yi sectik"
_ODA_PENCERE_KOKU = ("pencere", "kapi", "oda", "yatak", "banyo", "mutfak", "salon", "wc", "duvar", "vasistas")
# tur 15 (O-2, O-5): planın yeri olan sözler (ölçü, metre değil); "mutfağa" için "mutfa"
_YER_KOKU = _ODA_PENCERE_KOKU + ("mutfa", "veranda", "balkon", "teras", "giris", "antre", "koridor", "tuvalet", "lavabo", "kiler", "hol",
                                 "merdiven")


def _yer_koku(w: str) -> str | None:
    """Planın yeri olan sözün kökü (`_YER_KOKU`). Tur 16 (O-E, O-G): "Hollanda" ("hol" yalnız ekiyle), "kapıcı", "mutfakçı", "banyocu" yer
    değildir."""
    k = next((k for k in _YER_KOKU if w.startswith(k)), None)
    if k is None or (k == "hol" and w[3:] not in ("", "e", "de", "den", "da", "dan", "u", "un", "deki", "a")):
        return None
    return None if re.match(re.escape(k) + r"[a-z]{0,2}c[iu]", w) else k
# tur 12 (O-1, O-3): koşul ve zaman sözü yalnız planın bir yerini anan istekte ("mümkünse yatak odası 2 penceresi 120x180 olsun", "kapıdan
# girildiğinde solda kalsın", "yer varsa banyoya pencere ekleyin") o isteğindir; öteki cümlede ("stok varsa gönderin", "itiraz yoksa
# gönderin", "kapora yatınca gönderin") seçimindir
_PLAN_ICERIK_KOKU = _ODA_PENCERE_KOKU + ("veranda", "balkon", "teras", "giris", "antre", "koridor", "tuvalet", "lavabo", "kiler", "bolme",
                                         "olcu", "metre", "cm")
_HABER_KONU = ("montaj", "teslim", "tarih", "fiyat", "odeme", "nakliye", "adres", "sevk", "kargo", "randevu", "kesif", "kapora", "avans",
               "zemin", "arsa")
# hakem tur 7 (O1): ikisini, ucuzu ya da pahalıyı anan söz istek cümlesi dışında seçimi bize bırakır ya da seçimle çelişir ("1 olsun, daha
# ucuz olsun", "1 olsun, ikisi de olsun"): seçim kaydedilmez, sorulur. Tur 8 (O4): istek cümlesinde "ikisi" ("2 olsun, ikisinden biri";
# fiyat sözü yoksa) ve soru biçimli devir ("1 olsun, hangisi ucuzsa", "hangisi uygunsa") de
_KARARSIZ_KOKU = ("ikisi", "ucuz", "pahali")
# tur 14 (Yüksek-1): seçimle gelen kararsızlık sözü ("1 olsun, bilemedik", "karar veremedik", "emin değiliz", "kararsızız") seçimi
# olumsuzlar: sorulur. "emin" ardından iki söz içinde "değil" ya da olumsuz fiil ("emin olamadık"); "karar" ardından "değil" ya da karar
# vermenin olumsuzu ("karar vermedik", "karara varamadık"). Tur 15 (O-5): "kararımız değişmez", "kararsızlık yok" kesinliktir; çatı
# sözü olmadan odayı, kapıyı ya da pencereyi anan kararsızlık ("iç kapı modelinde kararsızız") o konunundur
_KARAR_FIILI = ("ver", "kil", "var", "al", "netles", "kesinles", "ol")
_KARARSIZLIK_KOKU = ("bilemed", "bilemiy", "bilmiyor", "veremed", "veremiy", "kararsiz", "secemed", "secemiy", "netlestiremed",
                     "netlesemed", "anlasamad", "anlasamiy")
# soru cümlesinde fiyat, teslim ve süre sorusu planın isteği değildir ("1 olsun, fiyatı ne olur?"): cevabın sonuna "Fiyat, süre ve teslim
# bilgisi teklifle gelir." eklenir (`karar_ver`; hakem tur 4, D-E). Önek yalnız konu sözlerinde ("paravan olur mu?" fiyat sorusu değildir).
_SORU_KONU_KOKU = ("fiyat", "ucret", "tutar", "teslim", "nakliye", "odeme", "kdv", "pahali", "ucuz", "maliyet")
_SORU_KONU = {"para", "parasi", "sure", "suresi", "termin"}
_SORU_DOLGU = {"kadar", "zaman", "olur", "gun", "gunde", "hafta", "haftada", "ay", "dahil", "toplam", "olacak", "verir", "verirsiniz"}
FIYAT_SORUSU_CEVABI = "Fiyat, süre ve teslim bilgisi teklifle gelir."


def _soru_konusu(w: str) -> bool:
    return w.startswith(_SORU_KONU_KOKU) or w in _SORU_KONU


# başka bir şey isteyen söz ("bir de başka model gönderin"): çatı sözü olmayan cümlede seçim değil, istektir (hakem tur 4, O-C)
_BASKA_SOZU = {"baska", "farkli", "diger", "yeni", "ekstra"}          # "ayrıca" bağlaçtır ("ayrıca teşekkürler"; hakem tur 5, O2)
# evin kendi kat ve yapı sözü ("tek katlı prefabrik, 1 olsun") talebin bilgisidir; öteki kat ve yapı sözü istektir (hakem tur 4, B2)
_TEK_KAT_SOZU = re.compile(r"\b(?:tek|1)\s*kat(?:l[ıi])?\b(?!\s*(?:daha|ekle|ilave|[çc][ıi]k))", re.IGNORECASE)   # "1 kat daha" değil
_KAT_EKLE_SOZU = re.compile(r"\b(?:1|bir)\s*kat\s*(?:daha|ekle\w*|ilave\w*|[çc][ıi]k\w*)|\b(?:[üu]st\s*kat|kat\s*ilave\w*|kat\s*ekle\w*)",
                            re.IGNORECASE)                     # hakem tur 5: "üstüne 1 kat daha", "kat ilavesi" kat sayısını artırır
_COK_KAT_SOZU = re.compile(r"\b(?:([2-4])|(iki|üç|uc|çift|cift))\s*katl[ıi]\b|\bdubleks\b|\btripleks\b", re.IGNORECASE)
_KAT_DISI = re.compile(r"yal[ıi]t|izol|\bcam|boya|\bsac|kaplama|al[çc][ıi]pan|osb|panel|membran|kar[ıi]?ton|kontrplak", re.IGNORECASE)
_YAPI_SOZU = {"celik": re.compile(r"\b[çc]elik\b", re.IGNORECASE), "prefabrik": re.compile(r"\bprefabrik\b", re.IGNORECASE)}
_TALEP_OLUMSUZ = re.compile(r"olmas[ıi]n|olmayacak|olmamal[ıi]|istem(?:iyor|eyiz|ez)|de[gğ]il|vazge[çc]", re.IGNORECASE)   # "2 katlı olmasın"
_YAPI_DISI = re.compile(r"\b(?:kap[ıi]|pencere|do[gğ]rama|kolon|kiri[sş]|profil|[çc]atı|[çc]ati)", re.IGNORECASE)


def _set_etiketleri(taban: dict, st: dict) -> tuple[dict[str, str], dict[str, str]]:
    """Açık çatı setinin etiket harfleri ("k" → PA06K, "l" → Ç8801L) ve numaraları ("2" → PA06K)."""
    tk = str((taban or {}).get("kod") or "").upper()
    kodlar = [str(a.get("kod") or "").upper() for a in st.get("adaylar") or []]
    harfler = {c[len(tk):].lower(): c for c in kodlar if tk and c != tk and c.startswith(tk) and len(c) == len(tk) + 1}
    numaralar = {str(a.get("sira")): str(a.get("kod") or "").upper() for a in st.get("adaylar") or [] if a.get("sira") is not None}
    return harfler, numaralar


def _secim_sozcugu(w: str, adlar: set[str], harfler: set[str] | None = None, n: int = 9) -> bool:
    """Çatı setinde seçim ya da dolgu sözcüğü. Tek rakam yalnız setin numarasıdır ("85 değil 95 olsun" istektir, hakem tur 4; "5 numaralı
    modele geçelim" üç çatılı sette istektir, hakem tur 5); tek harf yalnız setin etiketi ya da ektir (`harfler`; "L tipi olsun" PA-06'da
    istektir)."""
    if len(w) == 1 and not w.isdigit():
        return harfler is None or w in harfler or w in _CATI_EKLERI
    return (w in _CATI_BAGLAM or w in _NUMARA or w in _SIRA_SOZU or w in ("son", "sonuncu") or w in _KALSIN_BAGLAM or w in _SELAM
            or w in _KOD_DOLGU or w in _CATI_EKLERI or w in _SORU_SOZU or w in _SECIM_DOLGU or w in _DEVIR_SOZU or w in _SECIM_NEZAKET
            or w in adlar
            or (w.isdigit() and 1 <= int(w) <= n) or w.startswith(_SECIM_KOKU)
            or bool(_BEKLEME_OLUMSUZ.fullmatch(w))          # tur 39 (önceden var): "bekletmeyin", "beklemeyelim" ivediliktir
            or bool(_ERTELEME_OLUMSUZ.fullmatch(w)))        # tur 40: "ertelemeyelim"


def _talep_sozu_cikar(h: str, kendi_yapi: str) -> str:
    """Çatı setindeki cümleden talebin bilgisi çıkar (küçük harfle): evin m²'si, oda programı ve dış ölçüsü (değiştiyse
    `_cati_adiminda_talep_degisti` okur, aynıysa "85 m2 2+1 olsun" istek değildir; oda, veranda ya da arsa m²'si içerik kalır), "tek
    katlı", evin kendi yapı türü ve nezaket kalıbı. Soru cümlesindeki m², oda ve ölçü sorudur ("100 m2 olur mu?"): içerik kalır."""
    def ev_olcusu(m: re.Match) -> str:                         # evin dış ölçüsü (3–30 m); pencere ölçüsü ("120x120") içeriktir
        a, b = (float(x.replace(",", ".")) for x in m.groups())
        return " " if 3 <= a <= 30 and 3 <= b <= 30 else m.group(0)
    q = h.lower()
    h2 = q if _soru_cumlesi(h) else _OLCU_SOZU.sub(ev_olcusu, _ODA_SOZU.sub(" ", _M2_SOZU.sub(
        lambda m: " " if _ev_m2_mi(q, m) else m.group(0), q)))
    return _NEZAKET_SOZU.sub(" ", _YAPI_SOZU[kendi_yapi].sub(" ", _TEK_KAT_SOZU.sub(" ", h2)))


_SAYI_ARALIGI = re.compile(r"\b(\d+)\s*(?:[-–,]|\bila\b|\bveya\b|\bya\s+da\b|\byahut\b)\s*\d+\b", re.IGNORECASE)


_KARAR_BILDIRIMI = re.compile(r"ver(?:ebil)?(?:dik|dim|di|iyoruz|iyorum|mis\w*)|kararlastirdik|netlestirdik|netlesti|kesinlesti"
                              r"|kesinlestirdik|aldik|verildi|kesin(?:dir|tir)?|net(?:tir|iz)?|belli(?:dir)?|degismez|degismeyecek")
# vedalaşma ("sonra görüşürüz", "görüşmek üzere") istek de erteleme de değildir
_VEDA_SOZU = {"sonra", "gorusuruz", "gorusmek", "uzere", "kolay", "gelsin", "iyi", "calismalar", "hayirli", "isler", "tesekkurler",
              "tesekkur", "ederiz", "ederim", "saygilar", "saygilarimla", "selamlar", "simdilik", "hoscakalin", "yine", "tekrar",
              "yarin", "haftaya", "aksam", "sabah", "aksamlar", "geceler", "gunler", "pazartesi", "sali", "carsamba", "persembe", "cuma",
              "cumartesi", "pazar", "bayramda", "insallah", "o", "zaman", "hadi", "haydi", "peki"}   # tur 19 (O1): "yarın görüşürüz"


def _veda(sozler: list[str]) -> bool:
    """Cümle vedalaşma mı ("sonra görüşürüz", "görüşmek üzere, kolay gelsin")."""
    return any(w in ("gorusuruz", "gorusmek") for w in sozler) and all(w in _VEDA_SOZU for w in sozler)
_KARAR_BILDIRIM_DOLGU = {"sonunda", "nihayet", "artik", "biz", "musteriyle", "musterimizle", "musteri", "ile", "birlikte", "beraber",
                         "de", "da", "olarak", "kesin", "son", "ve", "hep", "esimle", "ailecek", "ortak", "bugun", "simdi", "tamam",
                         "evet", "nihai", "boylece", "iste", "en", "sonunda"}


def _oteki_konu_devri(sozler: list[str]) -> bool:
    """Cümle yalnız öteki konuları sonraya mı bırakıyor (tur 31 Düşük): "gerisini sonra konuşuruz", "ayrıntıları yarın konuşalım",
    "diğer konuları sonra hallederiz". İstek değildir; seçimin yanında dolgudur: "1 olsun, gerisini sonra konuşuruz" onaydır ("isteğinizi
    plana uygulayamadım" değil). "diğerine de bakarız" öteki çatıdır, bu değildir."""
    return _bitisik_devir_var(sozler) \
        and any(w in ("konusuruz", "konusalim", "konusacagiz", "hallederiz", "halledelim", "halledecegiz") for w in sozler) \
        and all(w in _BITISIK_DEVIR_SOZU or w.startswith(_BITISIK_DEVIR_KONU) or _KONU_ADI_SOZU.fullmatch(w)
                or w in ("diger", "oteki", "baska", "konusacagiz", "halledecegiz") or w in _HITAP_SOZU for w in sozler)


def _karar_bildirimi(sozler: list[str]) -> bool:
    """Cümle yalnız kararın verildiğini mi söylüyor (tur 18 kalanı, Orta 3): "Kararımızı verebildik sonunda", "kararı veriyoruz",
    "kararımızı müşteriyle birlikte verdik". İstek ya da bilgi değildir; seçimin yanında dolgudur."""
    return any(w.startswith("karar") and not w.startswith("kararsiz") for w in sozler) \
        and any(_KARAR_BILDIRIMI.fullmatch(w) for w in sozler) \
        and all((w.startswith("karar") and not w.startswith("kararsiz")) or _KARAR_BILDIRIMI.fullmatch(w) or w in _KARAR_BILDIRIM_DOLGU
                for w in sozler)


def _cati_icerik_cumleleri(metin: str | None, katalog: Katalog, taban: dict, st: dict, fiyat_sorulari: list | None = None) -> list[str]:
    """İE-42 (hakem tur 3, Y1): çatı setinde bu mesajın çatı seçimi dışındaki cümleleri, bayinin kendi sözünden (K18). LLM'in alanlarına
    bakılmaz: LLM bağlamdan değer yineler ("tamam" → kartın 87 m²'si, eski pencere), sözsüz isteği de hiç yazmayabilir ("kapılar ahşap
    olsun", "çatı kaplaması kiremit olsun"). Cümle yalnız setin kodları, etiket harfi, numara ya da sıra sözü, çatı ve seçim sözcükleri,
    setteki çatıların adları, onay, selam, teşekkür ve soru sözcüklerinden kurulmuşsa seçimdir ya da dolgudur ("PA-06-K nasıl bir çatı?",
    "teşekkürler"). Öteki her cümle istek ya da bilgidir: pencere, yükseklik, kapı, kaplama, renk, müşteri, fiyat sorusu, başka evin kodu.
    Bu cümleler varsa evin kendi çatısı seçilse de onay o an kaydedilmez (istek sessizce düşmez; Lokman, 13 Ekim). Hakem tur 4: evin kendi
    kat ve yapı sözü bilgidir ("tek katlı", çelik evde "çelik"), öteki ("2 katlı", prefabrikte "çelik") istektir; "başka", "farklı" çatı
    sözü olmayan cümlede istektir; yalnız fiyat, süre ve teslim soran soru cümlesi `fiyat_sorulari`'na yazılır (cevabı teklif verir)."""
    tk = Katalog.taban_kod(taban.get("kod"))
    kendi_yapi = "celik" if str(tk or "").upper().startswith(("Ç", "C")) else "prefabrik"
    harfler, numaralar = _set_etiketleri(taban, st)
    adlar: set[str] = set()                                    # setteki çatıların adları ("kalkan önde"); oda adı ("salonda cumba") yalnız
    oda_adlari: set[str] = set()                               # çatı sözüyle aynı cümlede ("salonda pencere" istektir)
    for x in st.get("adaylar") or []:
        a = katalog.aday(x.get("kod"))
        for w in CO.norm(_cati_adi(a) if a else "").split():
            (oda_adlari if _alan_disi(w) or _alan_disi(_cati_govdesi(w)) else adlar).add(w)
    out = []
    for h in _cumleler(metin):
        h2 = _talep_sozu_cikar(h, kendi_yapi)
        soru = _soru_cumlesi(h)
        if soru:                                               # tur 17 (O-A): "teslim 2,5 ay mı?", "2 ila 3 hafta mı?" süre sorusudur
            h2 = _SAYI_ARALIGI.sub(r"\1", h2)
        sozler = CO.norm(h2).split()
        if not soru and (_karar_bildirimi(sozler) or _veda(sozler) or _oteki_konu_devri(sozler)):
            continue                                           # tur 18 kalanı: "Kararımızı verebildik sonunda, 1 olsun", "sonra görüşürüz";
                                                               # tur 31 Düşük: "gerisini sonra konuşuruz"
        cati_sozu = any(w.startswith(("cati", "cumba", "kirma", "besik", "kalkan")) for w in sozler)
        izinli = adlar | (oda_adlari if cati_sozu else set())
        icerik, konu = False, False
        for _, soz, kod in _sozcukler(h2, katalog):
            if kod and Katalog.taban_kod(kod) == tk:
                continue                                       # bu evin ve setin kodu (başka evin kodu istektir)
            for w in CO.norm(soz).split():
                if soru and (_soru_konusu(w) or w in _SORU_DOLGU):
                    konu = konu or _soru_konusu(w)
                    continue
                if (w in _BASKA_SOZU and not cati_sozu) or not _secim_sozcugu(w, izinli, set(harfler), len(numaralar) or 9):
                    icerik = True
                    break
            if icerik:
                break
        if icerik:
            out.append(_cumle_temiz(h))
        elif konu and fiyat_sorulari is not None:
            fiyat_sorulari.append(_cumle_temiz(h))
    return out


# İE-42 (hakem tur 6, Y1; tur 7, Y3, Y4, D3): cümlenin yüklemi ("K olsun ama yatak odası 2 penceresi …"); soru eki ("K olsun mu?") sınır
# değildir. Yüklemden sonraki bağlaç atılır, hitap ve teşekkür ("K olsun eline sağlık …") yüklemin yanında kalır.
_YUKLEM = re.compile(r"\b(?:olsun|olsn|olcak|olacak|kals[ıi]n|kalacak)\b(?![ \t]*m[ıiuü]\b)", re.IGNORECASE)
_YUKLEM_SOZU = {"olsun", "olsn", "olcak", "olacak", "kalsin", "kalacak", "olmasin", "alinsin", "olmali"}
_ISTEK_FIILI = ("yap", "ekle", "eklen", "koy", "konul", "konsun", "konacak", "degis", "buyu", "kucul", "kaldir", "kalksin", "iste",
                "isti", "lazim", "gerek", "cikar", "tasi", "uzat", "kisalt", "genislet", "daralt")
_YUKLEM_BAGLACI = re.compile(r"[ \t]+(?:ama|fakat|ancak|ve|ayr[ıi]ca|bir[ \t]+de)\b", re.IGNORECASE)
_SIRA_NUMARASI = re.compile(r"\s*\d{1,2}\s*\.\s*")          # tek başına "2." parçası: numaralı liste ya da sıra sayısı


def _secim_sozleri(h: str, katalog: Katalog, taban: dict, st: dict) -> tuple[bool, list[str], dict, dict, dict]:
    """Cümlenin setteki kodu var mı ve kod dışındaki sözcükleri (sıra bağlamı süzülmüş), etiket harfleri, numaralar, sıra sözlüğü."""
    harfler, numaralar = _set_etiketleri(taban, st)
    set_kodlari = set(numaralar.values()) | {str(taban.get("kod") or "").upper()}
    kod = any(c in set_kodlari for c in _secim_kodlari(h, katalog))
    son_sira = str(max([int(a.get("sira") or 0) for a in st.get("adaylar") or []] or [0]))
    sira = {**_SIRA_SOZU, "son": son_sira, "sonuncu": son_sira}
    sozler = [w for _, soz, k in _sozcukler(h, katalog) if not k for w in CO.norm(soz).split()]
    return kod, _sira_baglami(sozler, sira), harfler, numaralar, sira


def _secim_belirteci(h: str, katalog: Katalog, taban: dict, st: dict) -> bool:
    """Cümlede çatıyı seçebilecek söz var mı: setin kodu, yalın numarası, etiket harfi ya da sıra sözü (eksiz: "ikinciye" değil; hakem
    tur 8), çatı sözü ya da evin kendi çatısı sözü."""
    kod, sozler, harfler, numaralar, sira = _secim_sozleri(h, katalog, taban, st)
    return kod or any(w in numaralar or w in harfler or w in sira or w.startswith("cati") for w in sozler) or _kendi_catisi_cumlesi(sozler)


def _eksiltili(h: str) -> bool:
    """Eksiltili devam ("2 de", "2'nin de", "ikinciye de", "3 de olsun", "ilki gibi"): önceki isteğin devamıdır, çatı seçimi değildir
    (hakem tur 8, Y1). Ayrı yazılan "de/da" bağlacına bakılır; "çatı da 2 olsun"daki "da" çatı sözünün eşliğidir, "K'da kalalım"daki ek
    bağlaç değildir; "olduğu gibi" eksiltili değildir."""
    sozler = [CO.norm(x) for x in (h or "").lower().split()]
    for i, w in enumerate(sozler):
        onceki = sozler[i - 1] if i > 0 else ""
        if w in ("de", "da") and i > 0 and not onceki.startswith("cati"):
            return True
        if w == "gibi" and re.fullmatch(r"\d+\w*|(?:ilk|birinci|ikinci|ucuncu|son)\w*", onceki.replace(" ", "")):
            return True
    return False


def _ozel_adlar(h: str) -> set[str]:
    """Cümlede kişi ya da yer adı olan sözler (tur 12, O-1): cümle başı dışında büyük harfle başlayan söz ("müşteri Nursen Kaya", "müşteri
    Fransa'da"; "-rsa/-rse", "-ysa/-yse", "-ssa/-sse" ile biten değil: "İsterse"), "müşteri"den sonraki "-rsen/-rsan" adı ("müşteri nursen
    kaya") ve "bey/hanım"dan önceki söz. Ad koşul eki taşımaz."""
    out: set[str] = set()
    for n, t in enumerate((h or "").split()):
        t = t.strip("\"'’`.,;:!?()")
        if n > 0 and t[:1].isupper():                         # tur 13 (Orta-2): "Fiyat Uygunsa", "İsterse" koşuldur, ad değil
            out.update(x for x in CO.norm(t).split() if _rsen_adi(x))
    w = CO.norm(h or "").split()
    for i, x in enumerate(w):
        if x.startswith("musteri"):
            out.update(y for y in w[i + 1:i + 3] if _rsen_adi(y))
        if x in ("bey", "hanim", "beye", "hanima", "beyin", "hanimin") and i > 0:
            out.add(w[i - 1])
    return out


def _rsen_adi(w: str) -> bool:
    """"-rsen/-rsan" ile biten ad mı ("nursen", "ersan"; "istersen", "olursan" fiildir)."""
    return bool(re.fullmatch(r"\w+rs[ae]n", w)) and not w.startswith(_FIIL_RSEN)


def _bagli_konu(sozler: list[str]) -> bool:
    """Cümle müşterinin kararını ya da seçimi bağlayabilen başka bir konuyu (kapora, ödeme, fiyat, stok …) anıyor mu."""
    return any(w.startswith(_KARAR_KONU + _BAGLI_KONU) or w in _PARA_SOZU for w in sozler)


# tur 17 (O-J): yer sözünün önünde yalnız özne ya da zaman betimi bozar ("usta eve", "akşam eve", "hanım evine", "malzeme eve", "biz eve");
# hitap, dolgu ve kapının türü ("abi", "yalnız", "sürgülü kapıdan", "evin girişinden", "2 numaralı kapıdan") bozmaz
_BETIM_OZNE_KOKU = ("usta", "ekip", "isci", "montajci", "musteri", "hanim", "patron", "bayi", "aksam", "sabah", "ogle", "yarin", "bugun",
                    "hafta", "sonra", "once", "malzeme", "kamyon", "arac", "tir", "nakliye", "sevkiyat", "teslim", "kargo", "kapora",
                    "odeme", "insaat", "mimar", "muhendis", "komsu", "misafirler", "cocuklar", "annem", "babam", "kayinvalide")
_BETIM_OZNE = {"biz", "siz", "onlar", "ben", "sen", "es", "esim", "esimiz", "kizim", "oglum", "gece", "gun", "ay", "yil", "mal",
               "bey", "hanimefendi", "beyefendi"}


# tur 18 (Orta 4): kapalı özne listesi her özneyi tutmuyor ("arkadaş", "cumartesi", "taşeron", "montaj ekibi"): yerin önünde yalnız yerin
# parçası, hitap, dolgu, evin ve kapının türü olabilir (izin listesi; tur 16 `_YER_ONEKI` + tur 17 O-J)
_BETIM_ONEKI = _YER_ONEKI | {"yalniz", "sadece", "abi", "abla", "hocam", "usta", "simdi", "hem", "ek", "olarak", "tek", "istegimiz",
                             "bunun", "yaninda", "surgulu", "celik", "pvc", "ahsap", "aluminyum", "cam", "evde", "eve", "evin", "ev",
                             "evimizde", "evimize", "evimizin", "girisinden", "girisindeki", "kapisindan", "bizim", "numarali", "numara",
                             "sizin", "tamam", "evet", "tabi", "tabii", "yani", "sonra", "once", "ilk", "olarak", "sey", "su", "sunu",
                             "ekleyelim", "isteyelim", "rica", "lutfen", "acaba", "mesela", "ornegin"}
_BETIM_ONEKI |= {"efendim", "abicim", "bi", "disinda", "sey", "daha", "yan", "diger", "bahce", "ikinci", "birinci", "ucuncu",
                 "kapisi", "kapisindan", "giris", "servis"}                  # tur 19 (O4)
_BETIM_HITAP = {"kardesim", "kardes", "abim", "reis"}                                # tur 19 (O4): "eve" yolunda "abim eve gelince" öznedir
_BETIM_OZNE_KESIN = ("usta",)                                  # "usta eve gelince": hitap değil, öznedir (`_BETIM_OZNE_KOKU`)


def _betim_oncesi(sozler: list[str], hitap: bool = True) -> bool:
    """Yer sözünün önündeki sözler yalnız yerin parçası, hitap ya da dolgu mu ve özne ya da zaman yok mu (tur 16, O-G; tur 17, O-J;
    tur 18, Orta 4; `_BETIM_ONEKI`, `_BETIM_OZNE_KOKU`, `_BETIM_OZNE`)."""
    for w in sozler:
        if w.isdigit() or _yer_koku(w):
            continue
        if hitap and w in _BETIM_HITAP:
            continue
        if w in _BETIM_OZNE or w.startswith(_BETIM_OZNE_KOKU) or w not in _BETIM_ONEKI:
            return False
    return True


def _betim_zamani(g: str, once: list[str], sozler: list[str], sonra: list[str] = ()) -> bool:
    """Planın bir yerini anan istekteki zaman sözü (`g`; önündeki sözler `once`, ardındakiler `sonra`) o yerin betimi mi (tur 14, tur 15,
    tur 16; `_HAREKET_KOKU`): hareket fiili ve önünde yön eki almış oda, kapı ya da pencere ("kapıdan girince", "salona girdikten sonra",
    "yatak odası 1'e gelince"; "kapı açıldığında" yalın da) ya da ardında konum sözüyle oda ("eve girince soldaki yatak odası")."""
    if _bagli_konu(sozler) or _biz_ertelemesi(sozler) or _belli_olma(sozler):
        return False                                           # tur 17: "odaya girince netlik kazanır", "salona girince belli olur"
    yer = [w for w in once if not w.isdigit()]
    if not yer:
        return False
    sonra = list(sonra)
    if g.startswith(_KONUM_FIILI) and yer[-1] in _DIS_IC and _betim_oncesi(yer[:-1]):
        return True                                            # tur 16 (O-C): "dışarıdan bakınca", "içeri girince"
    if g.startswith(_KONUM_FIILI) and sonra and _KONUM_SOZU.fullmatch(sonra[0]) and any(_yer_koku(w) for w in sonra[1:3]) \
            and (yer[-1].startswith("ev") or _yer_koku(yer[-1])) and yer[-1].endswith(("e", "a", "den", "dan", "ten", "tan")) \
            and _betim_oncesi(yer[:-1], hitap=not yer[-1].startswith("ev")):
        return True                                            # tur 16: "eve girince soldaki yatak odası"
    if not g.startswith(_HAREKET_KOKU):
        return False
    if yer[-1] in _YON_EKI:                                    # "yatak odası 1'e" → "odasi", "e"
        return len(yer) > 1 and bool(_yer_koku(yer[-2])) and _betim_oncesi(yer[:-2])
    kok = _yer_koku(yer[-1])
    if kok is None or not _betim_oncesi(yer[:-1]):
        return False
    if g.startswith(("acil", "acin", "kapan")):               # "kapı açıldığında", "pencere kapanınca"
        return True
    ek = yer[-1][len(kok):]
    return ek.endswith(("a", "e", "dan", "den", "tan", "ten"))


_KARARSIZLIK_ARASI = {"karar", "emin", "tam", "hala", "henuz", "pek", "cok", "kesin", "biraz"}


# tur 17 (Y-B'): "karar" ile sahibi arasındaki dolgu ("karar yine müşterinin", "karar tamamen müşteriye ait")
_KARAR_DOLGU = {"yine", "gene", "tamamen", "hep", "artik", "simdi", "tabi", "tabii", "de", "da", "ise", "zaten", "yani", "biraz",
                "daha", "tam", "hala", "henuz", "en", "son", "kesin", "nihai", "asil"}
# sahibin ardından gelince kararın sahipliğini söyleyen söz ("müşterinin elinde"); başka söz gelirse ("müşterinin onayıyla verildi",
# "sonunda netleşti") tamlama ya da zarftır (tur 17, O-N)
_SAHIP_ARDI = {"", "elinde", "elindedir", "uzerinde", "takdirinde", "takdiri", "tercihinde", "tercihi", "inisiyatifinde", "dir", "tir",
               "artik", "simdilik", "su", "an", "olacak", "kalacak", "kaldi", "kalsin"}
_SAHIP_FIILI = ("kal", "birak", "devret", "havale", "ait")
# tur 18 (Yüksek 3): ekli sahip ancak ardından kararın verildiğini söyleyen söz ("netleşti", "kesinleşti", "verildi", "alındı", "oldu") ya
# da sahibin ad tamlaması ("müşterinin onayıyla", "müşterinin isteği", "müşterinin dediği") gelirse sahip değildir; dolgu ve yüklem
# ("karar müşteride tabi", "müşterinin bence", "müşteride olsun") sahipliği bozmaz
_KARAR_VERILDI = ("netles", "kesinles", "veril", "verdi", "alindi", "aldi", "oldu", "belli", "kararlastir", "bitti", "tamam", "vermis",
                  "almis")


def _verildi(ham: list[str], j: int) -> bool:
    """`ham[j]` kararın verildiğini mi söylüyor (tur 21, O11): geçmiş ("netleşti", "vermiştik", "belli oldu"); gelecek ve geniş zaman
    ("netleşecek", "kesinleşir", "verilecek", "belli olur") değil."""
    v, s = ham[j], ham[j + 1] if j + 1 < len(ham) else ""
    if not v.startswith(_KARAR_VERILDI) or re.search(r"[ae]c[ae][kg]", v) \
            or re.fullmatch(r"(?:netles|kesinles|veril|kararlastir)[iu]r\w*", v):
        return False
    if v.startswith("belli") and s.startswith("ol") and not s.startswith(("oldu", "olmus")):
        return False
    if re.search(r"[iu]yor", v) or (v == "belli" and not s.startswith(("oldu", "olmus"))) \
            or (re.fullmatch(r"\w+m[iu]s", v) and s.startswith(("olur", "olacak"))):
        return False                                           # tur 22: "karar yarın netleşiyor", "karar yarın belli", "netleşmiş olur"
    return True
_TAMLAMA_ADI = re.compile(r"\w+(?:s?[iu](?:yla|yle|na|ne|nda|nde|ndan|nden|n)?|ig[iu]|dig[iu]\w*)")
# tur 18 (Orta 1, önceden var): "karar"dan sonra zaman ("kesin karar haftaya", "karar pazartesi") kararın sonra verileceğidir
_KARAR_ZAMANI = ("haftaya", "yarin", "pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi", "pazar", "sonra", "aksam",
                 "hafta", "ileride", "bayram", "yilbasi")
_KARAR_AYI = {"ay", "aya", "ayin", "ayda", "aybasi", "aybasinda", "aysonu", "ay sonu"}
# tur 19 (O5): karardan sonra kesinlik ("karar sonra değişmez", "sonradan değiştirmeyiz") ya da verilmiş karar ("ayın 5'inde verildi")
_KARAR_KESIN = re.compile(r"degis\w*m(?:ez|az|eyiz|ayiz|em|am|eyecek\w*|ayacak\w*|eyeceg\w*|ayacag\w*)")   # tur 20 (O3): mastar değil
# tur 18 (Orta 1, Orta 3): kararı başkasının vereceği fiil ("verecek", "verir", "versin", "verilecek", "söyleyecek", "belirleyecek",
# "seçer"); birinci kişinin geçmişi ve şimdisi ("verdik", "verebildik", "veriyoruz", "verirken", "veren") değil
_KARAR_VERECEK = re.compile(r"(?:ver|soyle|belirle|sec|bildir|netlestir|kesinlestir)(?:il|n)?y?"
                            r"(?:ecek|acak|eceg|acag|ir(?!ken)|er(?!ken)|r(?!ken)|sin|iyor(?!uz|um)|[ae]bil(?:ir|ecek|acak))\w*"
                            r"|(?:soyl[u]|belirl[i])yor(?!uz|um)\w*")   # tur 18 kalanı: "söyleyecek", "belirleyecek", "söyler", "verebilir"
# tur 18 kalanı: kararı ikinci kişiye bırakan emir ("kararı siz verin", "karar verin"); "kararı verin" sözünün arasında yalnız "siz"
_KARAR_EMRI = ("verin", "veriniz", "verirsiniz", "verebilirsiniz", "verseniz", "versene")
# tur 20 (O5): karar fiilinin penceresi (5 söz) başka bir işin nesnesinde biter ("kararımızı verdik kaporayı müşteri yarın verecek")
_KARAR_DISI_IS = ("kapora", "imza", "odeme", "para", "avans", "sozlesme", "pesinat", "teslim", "fatura", "taksit", "senet")
# tur 26 sonrası (önceden var): müşterinin danıştığı kişi konu değildir ("müşteri ustasına / mimarına soracak")
_DANISILAN_KISI = re.compile(r"(?:usta|mimar|muhendis|danisman|avukat)\w*[ae]")


_KARAR_VERDIK = ("verdi", "verildi", "vermis", "aldi", "alindi", "almis", "netlesti", "kesinlesti", "kararlastir", "sectik", "sectim",
                 "secildi")
_IS_ZAMANI_ARDI = ("gun", "sira", "esna", "tarih", "zaman", "once", "sonra", "hafta")


def _karar_penceresi(ham: list[str], i: int) -> list[str]:
    p, pen = [], ham[i + 1:i + 6]
    for j, v in enumerate(pen):
        s = pen[j + 1] if j + 1 < len(pen) else ""
        if v.startswith(_KARAR_VERDIK):
            break                                              # tur 22 (O8): "kararımızı verdik teslim tarihini siz söyleyeceksiniz"
        if v.startswith(_KARAR_DISI_IS) and not v.endswith(("dan", "den", "tan", "ten", "da", "de", "ta", "te")) \
                and not (s in ("an", "ani", "aninda") or s.startswith(_IS_ZAMANI_ARDI)):
            break                                              # tur 21 (O4): zaman sözü ("kapora günü", "imza sırasında") pencereyi bitirmez
        p.append(v)
    return p


# tur 20 (O6, Y3): müşterinin ileride bakacağı, düşüneceği ya da diyeceği söz ("müşteri bakacak", "bakalım müşteri ne diyecek") kararı erteler
_ERTELEYEN_KISI = ("musteri", "esi", "esim", "hanim", "sahib", "aile")
_MUSTERI_ERTELEME = re.compile(r"(?:bak|dusun|incele|degerlendir|danis|konus|sor|karar|di|soyle|gor|sec|belirle|onayla)\w*"
                               r"(?:[ae]c[ae]k|[ae]c[ae]g)\w*")   # tur 23 (Y2): "çatıyı müşteri seçecek"


_MUSTERI_ISTEGI = re.compile(r"(?:bak|dusun|incele|degerlendir|gor|danis|sec|belirle|onayla)(?:s[iu]n(?:l[ae]r)?|[ae]r|[iu]r)"
                             r"|(?:onayla|belirle)r|(?:sec|bak|incele|degerlendir)[iu]yor|belirliyor|onayliyor")   # tur 24 (Y3): "müşteri
                                                               # onaylar", "çatıyı müşteri belirler", "müşteri seçiyor"   # tur 21:
                                                               # "eşi de görsün"; tur 23 (Y2): "müşteri onaylasın", "müşteri seçsin"
# tur 23 (Y2): müşterinin bakması, görmesi ya da onayı gerekiyor ("karar için müşterinin bir daha bakması lazım", "eşinin de görmesi lazım")
_MUSTERI_GEREGI = re.compile(r"(?:bak|dusun|incele|degerlendir|gor|danis|sec|belirle|onayla|karar)\w*m[ae]s[iu]")
_GEREK_SOZU = ("lazim", "lazimdir", "gerek", "gerekli", "gerekiyor", "gerekir", "sart", "sarttir")   # tur 24 (O5): tam söz ("gereken" değil)


def _gerek_ardi(ham: list[str], j: int) -> bool:
    """`ham[j]`'den sonra gerek sözü geliyor mu (tur 25, O3, Y3): "lazım", "gerekecek", "gerekebilir", "gerekiyormuş", "lazımdı"; araya
    `_GEREK_DOLGU` girebilir ("onayı da lazım", "onayı ayrıca lazım"); "ihtiyaç var" da. "gereken", "gerekmez", "lazım değil", "gerek
    yok" ve ardından alınmış onay ("gerekiyordu aldık") değil."""
    k = j + 1
    while k < len(ham) and ham[k] in _GEREK_DOLGU:
        k += 1
    if k >= len(ham):
        return False
    w, s = ham[k], (ham[k + 1] if k + 1 < len(ham) else "")
    return w.startswith(("lazim", "gerek", "sart", "ihtiyac")) \
        and not w.startswith(("gereken", "gerektig", "sartname", "sartli", "sartla")) \
        and not re.match(r"gerekm(?:ez|iyor|edi|eyecek)", w) and not s.startswith(("degil", "yok")) \
        and not any(_ALINMIS_ONAY.fullmatch(y) and ham[k + 2 + n:k + 3 + n] not in (["mi"], ["mu"]) for n, y in enumerate(ham[k + 1:k + 4]))
                                                               # tur 26 (O4); tur 27 (O6): yalnız geçmiş zaman, soru değil ("alınacak",
                                                               # "alınmadı", "onayladı mı" değil)
                                                               # "onayı gerekiyordu aldık" alınmış onaydır


_ALINMIS_ONAY = re.compile(r"(?:ald[iu]|alindi|aldirdi|verd[iu]|verildi|geld[iu]|onaylad[iu]|onaylandi)(?:k|m|lar|ler)?")
# tur 26 (Y5): gerek sözünden önceki dolgu ("onayı ayrıca / mutlaka / kesin lazım")
_GEREK_DOLGU = ("de", "da", "bir", "daha", "yine", "ayrica", "mutlaka", "kesin", "kesinlikle", "muhakkak", "illa", "illaki", "hala",
                "sizden", "bizden")
# tur 23 (O4): kişiden sonra başka bir özne ("müşterinin arsasına ustamız yarın bakacak", "müşteri için ekip zemine bakacak") ya da başka
# bir cümle ("müşteri kaporayı yatırdı ekip yarın bakacak", "müşteri memnun ve ustalar gelip bakacak") gelirse fiil onundur
# tur 24 (O6): yalın hâlde ("ustamız", "ekip", "ustalar"); ekli hâli ("ustayla birlikte", "mühendisine danışacak") müşterinin fiilidir
_BASKA_OZNE = re.compile(r"(?:usta|ekip|ekib|eleman|montajci|firma|muhendis|elektrikci|tesisatci|sofor|nakliyeci|taseron|muhasebe"
                         r"|muhasebeci|personel|isci)(?:lar|ler)?(?:[iu]?m[iu]z|[iu]n[iu]z|[iu]?m|s?[iu])?(?:lar|ler)?"
                         r"|(?:cocuk|arkadas)(?:lar|ler)(?:[iu]m[iu]z|[iu]m)?|arkadasim|kardesim|oglum|biz|ben"   # tur 25 (O8)
                         r"|mimar(?:lar)?(?:[iu]m[iu]z|[iu]m)?|ortag[iu]m(?:[iu]z)?|ortaklar[iu]m(?:[iu]z)?|abim|ablam|babam|annem|amcam|dayim|enistem|yegenim"
                         r"|kuzenim")   # tur 25 sonrası: "müşteri onayladı abim / ortağım / mimar bakacak"
# tur 25 (O7): kişiye bırakılan şeyin adı yoksa çatının kararıdır ("müşteriye kalsın", "çatı seçimi müşteriye kalsın"); "temel müşteriye
# kalsın", "fayans müşterinin tercihine kalsın", "bundan sonrası müşteriye kalsın" o işin sözüdür. Tur 26 (Y2): kara liste; hitap ve dolgu
# ("abi müşteriye kalsın", "en iyisi müşteriye kalsın", "valla müşteriye kalsın") çatının kararını bırakır
_KISIYE_IS_KOKU = ("temel", "zemin", "mobilya", "dekor", "tesisat", "elektrik", "iskele", "depo", "kombi", "perde", "peyzaj", "bahce",
                   "esya", "fayans", "seramik", "parke", "dolap", "malzeme", "sonrasi", "geris", "kalan", "diger", "oteki", "obur", "detay",
                   "ayrinti", "isler", "isleri", "dogalgaz", "aydinlatma", "lamba", "priz", "tente", "korkuluk", "merdiven", "beton",
                   # tur 27 (O5): yapının öteki işleri
                   "somine", "laminat", "panjur", "sineklik", "gunes", "panel", "kamera", "alarm", "sofben", "termosifon", "hafriyat",
                   "kazi", "ruhsat", "dizayn", "tasarim", "cit", "dusakabin", "izolasyon", "yalitim", "vinc", "avize", "baglanti",
                   "kanalizasyon", "fosseptik", "arac", "ankraj", "siva", "alci", "boya", "badana", "kartonpiyer", "tavan", "doseme",
                   "cini", "mermer", "granit", "tezgah", "lavabo", "klozet", "batarya", "musluk", "petek", "radyator", "soba", "isitma",
                   "havalandirma", "aspirator", "davlumbaz", "ankastre", "stor", "jaluzi", "kepenk", "kilit", "guvenlik", "interkom",
                   "diafon", "uydu", "anten", "internet", "sigorta", "kablo", "spot", "cim", "agac", "cicek", "havuz", "pergola",
                   "kamelya", "cardak", "barbeku", "otopark", "garaj", "kaldirim", "bordur", "duvar", "istinat", "bariyer", "harc",
                   "vergi", "abone", "forklift", "kurulum", "iscilik", "nakliye", "klima", "oluk", "drenaj", "cephe", "kaplama",
                   "veranda", "teras", "balkon", "sundurma", "parmaklik")
_KISIYE_IS_SOZU = ("tel", "teller", "sap", "suyu", "is", "isi", "isin")   # tam sözle ("şu" ve "telefon" değil)


def _kisiye_birakilan_cati(ham: list[str], i: int) -> bool:
    """Kişiden (`ham[i]`) önce başka bir işin adı yok mu (tur 25, O7; tur 26, Y2: kara liste)."""
    if i > 0 and ham[i - 1] == "ev" and ham[i].startswith("sahib"):
        i -= 1                                                 # "ev sahibine kalsın"
    return not any(not _hitap_yeri(ham, k, i) and (_konu_adi(a) or _yer_koku(a) or a.startswith(_KISIYE_IS_KOKU) or a in _KISIYE_IS_SOZU)
                   for k, a in enumerate(ham[:i]))             # tur 27 (Y1): "usta müşteriye kalsın" hitaptır


def _hitap_yeri(ham: list[str], k: int, son: int | None = None) -> bool:
    """`ham[k]` hitap mı: hitap sözü ve ardından (`son`'dan önce) iyelikli ad gelmiyor; "usta ücreti", "usta parası" işin adıdır (tur 28,
    O5); "usta bey", "usta müşteriye", "usta seçim" hitaptır."""
    son = len(ham) if son is None else son
    s = ham[k + 1] if k + 1 < son else ""
    return ham[k] in _HITAP_SOZU and not (len(s) > 3 and re.fullmatch(r"\w+[iu]", s) and s not in _HITAP_SOZU
                                          and s not in _HITAP_ZAMIRI
                                          and not s.startswith(_ERTELEYEN_KISI + _KISI_KARARI + ("sonuc",)))
                                                               # "usta seçimi müşteriye kalsın"; tur 29 (Y2, O7): "usta bunu müşteri
                                                               # seçecek", "usta sonucu müşteriye kalsın" hitaptır


_HITAP_ZAMIRI = {"bunu", "sunu", "onu", "bunun", "sunun", "onun", "bizi", "sizi", "beni", "seni", "kendisi", "kendileri", "hepsi",
                 "ikisi", "birisi", "hangisi", "digeri", "oburu", "bunlari", "onlari"}


# tur 26 (Y1): "müşteriye bıraktık" kararın müşteride beklediğini söyler; ardından müşterinin seçimi gelirse ("o da 2 dedi", "2'yi
# seçti") karar verilmiştir
_SECIM_BILDIRIMI = re.compile(r"(?:sec|onayla|begen)(?:t[iu]|d[iu]|m[iu]s)(?:k|m|ler|lar)?|kabul|razi")
_SOZ_BILDIRIMI = re.compile(r"(?:ded[iu]|demis|isted[iu]|istemis|verd[iu]|vermis|kild[iu]|kilmis)(?:k|m|ler|lar)?")
_GECMIS_ETTI = re.compile(r"et(?:t[iu]|mis)(?:k|m|ler|lar)?")          # "kabul etti", "tercih etmiş"; "etmedi", "edecek" değil
_GORDU = re.compile(r"(?:gord[iu]|gormus)(?:k|m|ler|lar)?")            # "uygun gördü"


def _secim_bildirildi(sozler: list[str]) -> bool:
    """Müşterinin seçimi bildirildi mi (tur 26, Y1; tur 27, Y2): "2'yi seçti", "onayladı", "o da 2 dedi", "karar verdi"; sıfat-fiil
    ("seçtiği olsun", "onayladığı zaman"), olasılık ("seçmiş olabilir"), soru ("onayladı mı") ve çatıyı anmayan söz ("düşünürüm dedi",
    "zaman istedi") değil."""
    for n, a in enumerate(sozler):
        s = sozler[n + 1] if n + 1 < len(sozler) else ""
        if s in ("mi", "mu") or s.startswith(("olabil", "olmali", "olur")) or (a == "kabul" and not _GECMIS_ETTI.fullmatch(s)) \
                or (a == "razi" and (s.startswith(("degil", "olmad", "olmaz", "olmay", "olac", "olsa", "olmas", "olur", "gibi", "gorun")))):
            continue                                           # tur 28 (Y5): "razı değil", "razı olacak"
        if _SECIM_BILDIRIMI.fullmatch(a):
            return True
        once = sozler[max(0, n - 2):n]

        def atif(xs):
            return any(x[:1].isdigit() or len(x) == 1 or x.startswith(("cati", "karar", "onay") + _CATI_AD_KOKU)
                       or x in ("bu", "bunu", "onu", "tamam", "evet", "olur", "ok", "okey") for x in xs)
        if _SOZ_BILDIRIMI.fullmatch(a) and atif(once):
            return True                                        # tur 28: "2'de karar kıldı"
        if a == "tercih" and _GECMIS_ETTI.fullmatch(s) and atif(once):
            return True                                        # tur 28: "2'yi tercih etti"
        if _GORDU.fullmatch(a) and once[-1:] in (["uygun"], ["makul"], ["mantikli"]) and atif(sozler[max(0, n - 3):n - 1]):
            return True                                        # tur 28: "o da 2'yi uygun gördü"
    return False


_GECMIS_FIIL = re.compile(r"\w*(?:d|t)[iu](?:k|m|n|niz|nuz|ler|lar)?|\w*m[iu]s(?:t[iu]k|t[iu]m|t[iu])?")   # "bıraktık", "bırakıldı", "kalmış"
# tur 24 (Y3): kararı kişiye bırakan tamlama ("çatı müşterinin kararı", "müşterinin tercihine kalsın")
_BAKILAN_IS = ("zemin", "arsa", "arazi", "temel", "montaj", "stati", "saha", "olcu", "kazi", "hafriyat", "beton", "iskele", "nakliye",
               "tesisat", "elektrik", "ankraj")
_KISI_KARARI = ("karar", "tercih", "secim", "onay", "takdir", "inisiyatif", "insiyatif")


_KARAR_ADI = re.compile(r"(?:karar|tercih|secim|onay|takdir|inisiyatif|insiyatif)(?:[iu]|[iu]n[iu]|[iu]m[iu]z[iu]?)?")   # ad; fiil değil


def _eksiltili_devir_sozu(a: str) -> bool:
    """Fiilsiz devir cümlesinin sözü (tur 30): karar ya da onay adı, kişi, seçim sözü, yüklem, hitap ve "son, de, ve" gibi dolgu."""
    return bool(_KARAR_ADI.fullmatch(a)) or a.startswith(_ERTELEYEN_KISI + ("cati",) + _CATI_AD_KOKU) or a in _YUKLEM_SOZU \
        or a in _HITAP_SOZU \
        or a in ("son", "nihai", "de", "da", "ve", "ile", "icin", "artik", "tamamen", "zaten", "ise", "evin", "kendi", "numara", "numarali", "nolu") \
        or a[:1].isdigit() or len(a) == 1


def _musteri_ertelemesi(ham: list[str], ardi: list[str] | tuple = ()) -> bool:
    """Müşteri ya da yakını kararı ileride verecek mi ("müşteri bakacak", "bakalım müşteri ne diyecek", "eşi de görsün", "müşteri bir
    bakar"); fiil başka bir konunun nesnesini alıyorsa ("müşteri teslim tarihini soracak", "fiyatı soracak") ya da gelip görmekse ("müşteri
    de gelip görecek") o işin sözüdür (tur 21, O10). `ardi`: sonraki cümlenin sözleri ("müşteriye bıraktık, 2'yi seçti")."""
    cati = any(a.startswith(("cati",) + _CATI_AD_KOKU) for a in ham)
    konulu = any(_konu_adi(a) and not _hitap_yeri(ham, k) for k, a in enumerate(ham)) and not cati   # tur 27 (Y1): "usta müşteriye
                                                               # kalsın"; tur 28 (O5): "usta ücreti müşteriye kalsın" değil
    for i, x in enumerate(ham):
        if not x.startswith(_ERTELEYEN_KISI):
            continue
        tamlayan = bool(re.fullmatch(r"\w+(?:n[iu]n|[iu]m[iu]n|[iu]m[iu]z[iu]n|l[ae]r[iu]n)", x))   # "müşterinin", "müşterimin" (tur 25, Y3)
        yonelme = bool(re.fullmatch(r"\w+(?:y[ae]|[iu]m[ae]|[iu]m[iu]z[ae]|l[ae]r[ae]|[iu]n[ae])", x))   # "müşteriye", "müşterime",
                                                               # "müşterilere", "ev sahibine", "eşine"
        s1, s2 = (ham[i + 1:i + 3] + ["", ""])[:2]
        bildirildi = _secim_bildirildi(list(ham[i + 2:]) + list(ardi))
        if not konulu and _kisiye_birakilan_cati(ham, i) and (
                (yonelme and s1.startswith(("kal", "birak")) and not (_GECMIS_FIIL.fullmatch(s1) and bildirildi))
                or (tamlayan and s1.startswith(_KISI_KARARI) and (not s2 or (s2.startswith(("kal", "birak", "bagli"))
                                                                              and not (_GECMIS_FIIL.fullmatch(s2) and bildirildi))))):
            return True                                        # tur 24 (Y3): "müşteriye kalsın", "müşterinin tercihine kalsın", "çatı
                                                               # müşterinin kararı"; tur 25 (O7): "temel müşteriye kalsın", "müşteriye
                                                               # bıraktık o da 2 dedi" değil; tur 26 (Y1): "müşteriye bıraktık" ertelemedir
        if not konulu and any(_KARAR_ADI.fullmatch(a) for a in ham[max(0, i - 2):i]
                              + (ham[i + 1:i + 3] if ham[i + 1:i + 2] == ["ile"] or re.fullmatch(r"\w+y?l[ae]", x) else [])) \
                and not tamlayan and not re.fullmatch(r"\w+(?:d[iu]|t[iu]|m[iu]s)", x) and all(_eksiltili_devir_sozu(a) for a in ham):
            return True                                        # tur 30 (önceden var): "son karar müşteriye", "onay müşteriden", "onayı
                                                               # müşteri" (fiilsiz); "onayı müşteri verdi", "karar müşterinindi" değil;
                                                               # tur 31 (O2): "müşteri kararı: 2", "müşteri onayı" bildirimdir; tur 32:
                                                               # "müşteri ile karar", "onay için müşteri" devirdir
        for j in range(max(0, i - 2), min(len(ham), i + 10)):
            v = ham[j]
            if j > i and not konulu and _MUSTERI_GEREGI.fullmatch(v) and _gerek_ardi(ham, j):
                return True                                    # tur 23 (Y2): "müşterinin bir daha bakması lazım"; tur 24 (O4): konulu değil
            if j > i and re.fullmatch(r"onay(?:[iu]|[iu]n[iu]|[iu]n[ae]|lar[iu])?", v) and _gerek_ardi(ham, j):
                return True                                    # tur 23 (Y2): "karar için müşterinin onayı lazım"
            if j == i or not (_MUSTERI_ERTELEME.fullmatch(v) or _MUSTERI_ISTEGI.fullmatch(v)) or _OLUMSUZ_FIIL.fullmatch(v) \
                    or re.search(r"[ae]c[ae]g[iu]z$", v):
                continue                                       # "bakacağız" bizim işimizdir
            ara = ham[i + 1:j] if j > i else []
            if ham[i + 1:i + 2] == ["icin"] or (ara[:1] not in (["ve"], ["ile"], ["la"], ["le"]) and any(
                    _BASKA_OZNE.fullmatch(a) and ara[n2 + 1:n2 + 2] not in (["ile"], ["birlikte"], ["beraber"])
                    and not (n2 == 0 and tamlayan)                                   # tur 26 (O3): "müşterinin ustası bakacak"
                    and not (ara[:1] == ["hem"] or (ara[:1] in (["de"], ["da"]) and ara[n2 + 1:n2 + 2] in (["de"], ["da"])))   # "hem
                                                                                     # müşteri hem usta", "müşteri de usta da" ortaktır
                    and not re.fullmatch(r"\w+y?l[ae]", ara[n2 + 1] if n2 + 1 < len(ara) else "")   # "mimar arkadaşıyla"
                    for n2, a in enumerate(ara))):
                continue                                       # tur 23 (O4), tur 24 (O6): yalın başka özne ("ustamız yarın bakacak")
            if v.startswith(("sec", "belirle")) and konulu:
                continue
            nesne = next((a for a in reversed(ara) if a not in ("de", "da", "bir", "yarin", "bugun", "haftaya", "tekrar", "gelip")), "")
            if v.startswith(("bak", "incele")) and re.fullmatch(r"\w+(?:y?[ae]|n[ae]|y?[iu]|n[iu])", nesne) and nesne not in _HITAP_SOZU \
                    and not re.fullmatch(r"\w+[dt][ae]", nesne) \
                    and not any(x.startswith(("haber", "donus", "donecek", "doner", "bildir", "karar", "onay")) for x in ham[j + 1:]) \
                    and not (any(x.startswith("cati") for x in ardi) and any(x.startswith(("bak", "incele", "karar", "sec")) for x in ardi)) \
                    and (_yer_koku(nesne) or nesne.startswith(_BAKILAN_IS)):   # tur 28 (O3): "müşteri arsada bakacak", "arsaya bakacak
                                                               # sonra haber verecek", "temele bakacak, çatıya da bakacak" ertelemedir
                continue                                       # tur 27 (O10): "müşterinin ustası zemine bakacak" o işin sözüdür                                       # tur 23 (Y2): "rengi müşteri seçecek" o konunundur
            if v.startswith(("sor", "soyle", "konus")) and any((_soru_konu_adi(a) or a.startswith(_KARAR_DISI_IS + ("tarih",)))
                                                                and not _DANISILAN_KISI.fullmatch(a) for a in ara):
                continue                                       # tur 22 (O4): "müşteri kapora günü bakacak" ertelemedir
            if ara and ara[-1] == "gelip" and ara[0] in ("de", "da") and re.fullmatch(r"gor[ue]c[ae][kg]\w*", v):
                continue                                       # "müşteri de gelip görecek"; "yarın gelip bakacak", "eşi de gelip görsün" değil
            return True
    return False


def _karar_sahibi(x: str, ardi: str = "", ardi2: str = "") -> bool:
    """"karar"dan sonraki söz kararın başkasında olduğunu mu söylüyor ("karar müşterinin", "müşteride", "sizin", "müşterinindir",
    "müşteriye kaldı", "müşteriye bıraktık", "müşteriye ait"; tur 16, Y-B; tur 17, Y-B', O-N)."""
    if not x or x[0].isdigit() or len(x) < 4 or x in ("bizim", "benim", "bizde", "bende", "kesin", "sonunda", "konusunda", "hakkinda", "icin",
                                                      "dogrultusunda", "sonucunda", "aslinda", "bizce", "bence") \
            or x.startswith(("ev", "cati", "kendi", "bu", "su")) or x.startswith(_CATI_AD_KOKU) or _yer_koku(x) \
            or x in _KARAR_AYI or x.startswith(_KARAR_ZAMANI):
        return False                                           # tur 19: zaman sözü sahip değil ("karar ayın 5'inde verildi")
    if x.endswith(("nindir", "nundur", "dedir", "dadir", "tedir", "tadir")):
        return True
    if x.endswith(("ye", "ya", "e", "a")) and (ardi.startswith(_SAHIP_FIILI) or ardi2.startswith(_SAHIP_FIILI)):
        return True                                            # tur 17 (Y-B'): "karar müşteriye kaldı", "kararı müşteriye bıraktık"
    if not x.endswith(("nin", "nun", "in", "un", "de", "da", "te", "ta")):
        return False
    if ardi in _SAHIP_ARDI or ardi.startswith(_SAHIP_FIILI) or ardi2.startswith(_SAHIP_FIILI):
        return True                                            # "müşterinin elinde", "müşterinin onayına kaldı"
    if ardi.startswith(_KARAR_VERILDI) or ardi2.startswith(_KARAR_VERILDI):
        return False                                           # tur 17 (O-N): "kararımız toplantıda kesinleşti", "müşterinin onayıyla verildi"
    if x.endswith(("nin", "nun", "in", "un")) and re.fullmatch(r"\w+[iu]nd[ae](?:dir)?", ardi):
        return True                                            # tur 18 kalanı: "karar müşterinin eşinde", "müşterinin kendisinde"
    if x.endswith(("nin", "nun", "in", "un")) and _TAMLAMA_ADI.fullmatch(ardi) and ardi not in _KARAR_DOLGU \
            and ardi not in ("bence", "bizce", "galiba", "herhalde", "olur", "olsun", "tabi", "tabii", "yani", "ama", "fakat"):
        return False                                           # tur 17 (O-N): "kararımız müşterinin isteği doğrultusunda"
    return True                                                # tur 18 (Yüksek 3): "karar müşteride tabi", "müşterinin bence", "müşteride olsun"


# tur 23 (Y1): kapanış sözü önekle değil kökün kendisiyle ("görüşümüz", "sağlam" kapanış değil); müşterinin geçici rızası ("müşteri
# şimdilik razı", "kabul etti", "ikna", "memnun", "sağlam görünüyor") seçimin sözüdür
_SIMDILIK_KAPANIS = ("baska", "tesekkur", "hosca", "sagol", "saol", "saglicak", "saygi", "gorusuruz", "gorusmek", "kolay", "bukadar",
                     "eyvallah", "tsk", "tesekur", "selam")
_SIMDILIK_SECIM = ("olsun", "kalsin", "sec", "cati", "karar", "kesin", "net", "belli", "emin", "tercih", "bu", "bunu", "boyle", "oyle",
                   "tamam", "uygun", "iyi", "olur", "dusun", "bil", "gecici", "idare", "plan", "razi", "kabul", "ikna", "memnun", "evet",
                   "olumlu", "onay", "gorun", "sagla", "guzel", "begen", "harika", "mutlu", "sicak")


def _simdilik_secimde(ham: list[str], i: int) -> bool:
    """"şimdilik" (`ham[i]`) seçimi geçici kılıyor mu ("Şimdilik 1 olsun", "1 olsun, şimdilik", "şimdilik iyi", "şimdilik tamam"; tur 21,
    Y1); kapanış ("şimdilik bu kadar", "şimdilik sağ olun", "şimdilik hepsi bu"), "yok" ya da olumsuz istek ("şimdilik sorumuz yok",
    "şimdilik değişiklik istemiyoruz") ve başka bir öznenin durumu ("müşteri şimdilik yurt dışında") değil (tur 22, O5, Y4)."""
    ardi = ham[i + 1:]
    if not ardi:
        return True
    if ardi[0].startswith(_SIMDILIK_KAPANIS) or (ardi[0] == "sag" and ardi[1:2] and ardi[1].startswith("ol")) \
            or (ardi[0] == "bu" and ardi[1:2] and ardi[1].startswith("kadar")) \
            or ardi[:2] == ["hepsi", "bu"] or (ardi[0] == "iyi" and ardi[1:2] and ardi[1].startswith(("gun", "aksam", "calisma", "hafta"))):
        return False
    secim = any(x[:1].isdigit() or x.startswith(_SIMDILIK_SECIM) for x in ham[:i] + ardi)
    if not secim and any(x in ("yok", "yoktur") or re.fullmatch(r"\w+m[iu]yor(?:uz|um)", x) for x in ardi):
        return False
    return i == 0 or secim


_DEGISEN_DOLGU = {"ama", "fakat", "ancak", "ve", "sonra", "sonradan", "belki", "yine", "de", "da", "ileride", "yarin", "haftaya", "tabi",
                  "tabii", "her", "zaman", "hala", "bile", "gerekirse", "istenirse", "olarak", "verildi",
                  "verdik", "alindi", "aldik", "kesin", "simdilik", "mi", "mu", "miyiz", "muyuz", "misiniz", "musunuz", "ki", "anda",
                  "son", "zamanla", "yakinda", "obur"}   # tur 25 (O2): "tabi ki", "son anda", "yarın öbür gün"
_DEGISEN_OZNE = ("karar", "cati", "secim", "tercih", "bu", "o", "su", "hepsi", "sey", "fikir", "fikr", "dusunce", "niyet",
                 "gorusu", "gorusum", "kanaat", "istek", "istegi", "akl", "kafa")   # "fikrimiz / aklımız değişebilir"


def _degisenin_oznesi(ham: list[str], k: int) -> bool:
    """"değişebilir" (`ham[k]`) seçimi mi anlatıyor (tur 24, O2): öznesi yok ("2 olsun, değişebilir", "karar verildi ama değişebilir"),
    karar, çatı, seçim ya da kişi; "tarih değişebilir", "randevu değişebilir" o şeyin değişmesidir."""
    j = k - 1
    while j >= 0 and (ham[j] in _DEGISEN_DOLGU or (ham[j] == "gun" and j > 0 and ham[j - 1] == "obur")):
        j -= 1                                                 # "yarın öbür gün değişebilir"; "gün değişebilir" günün değişmesidir
    return j < 0 or ham[j][:1].isdigit() or ham[j].startswith(_DEGISEN_OZNE + _CATI_AD_KOKU + _ERTELEYEN_KISI) \
        or ham[j] in ("olsun", "kalsin")


_GECICI_ATLA = {"evin", "kendi", "mevcut", "eski", "ayni", "su", "anki", "var", "olan", "orijinal", "standart", "birinci", "ikinci",
                "ucuncu", "dorduncu", "besinci", "ilk", "son", "sonuncu", "numara", "numarali", "nolu", "secenek", "secenegi", "hali",
                "haliyle", "simdiki", "ilki", "ikincisi", "sonuncusu"}   # tur 27 (O9): "geçici olarak ikinci / mevcut çatı kalsın"


def _degis_olasiligi(ham: list[str], m: int) -> bool:
    """"değiş…"ten sonraki söz (`ham[m]`) olasılık mı (tur 25; tur 26, O1; tur 27, O7): "isteyebilir", "düşünebiliriz", "olabilir",
    "gerekebilir", "zorunda kalabiliriz", "tercih edebilir", "değişiklik yapabiliriz"; bize rica ("yapabilir misiniz?", "gönderebilir
    misiniz?", "yapabilirsiniz") değil."""
    w, s = ham[m], (ham[m + 1] if m + 1 < len(ham) else "")
    if _OLUMSUZ_FIIL.fullmatch(w) or re.fullmatch(r"m[iu]s[iu]n(?:[iu]z)?", s) or re.search(r"s[iu]n(?:[iu]z)?$", w):
        return False
    return bool(re.fullmatch(r"(?:iste[iy]?ebil|dusunebil|olabil|gerekebil|kalabil|edebil)\w*|yapabilir(?:iz|im|ler)?", w))


def _gecici_secim(ham: list[str], j: int) -> bool:
    """"geçici olarak"tan sonra (`ham[j]`; süre atlanır: "6 ay") seçimin sözü mü geliyor ("geçici olarak 6 ay bu çatı kalsın"); "ev
    geçici olarak depoda kalsın", "kapı geçici olarak tek kanat olsun" değil (tur 26, O4)."""
    if j + 1 < len(ham) and ham[j][:1].isdigit() and not _birimsiz_sayi(ham, j):
        j += 2
    while j < len(ham) and (len(ham[j]) <= 2 or any(c.isdigit() for c in ham[j]) or ham[j] in _GECICI_ATLA):
        j += 1                                                 # numara, kod ya da etiket: "geçici bir süre Ç8801 / PA-06-K / 1 olsun"
        if j < len(ham) and ham[j] in ("olsun", "kalsin"):
            return True
    return j < len(ham) and (ham[j] in ("olsun", "kalsin", "boyle", "oyle", "yeterli", "yeter")
                             or ham[j].startswith(("bu", "cati", "secenek") + _CATI_AD_KOKU))


def _birimsiz_sayi(ham: list[str], j: int) -> bool:
    """`ham[j]` sayı ve ardından birim gelmiyor mu ("geçici 1 olsun"; "geçici olarak 6 ay" değil; tur 24, O3)."""
    if j >= len(ham) or not ham[j][:1].isdigit():
        return False
    return not (j + 1 < len(ham) and ham[j + 1].startswith(("ay", "yil", "sene", "hafta", "gun", "saat", "kisi", "metre", "m2", "ton")))


def _konulu_soru_sozu(ham: list[str], i: int) -> bool:
    """`ham[i]`'deki "bilmiyoruz / emin değiliz" bir bilgi sorusunun tümleci mi: ondan önceki son soru sözünün sorusunda (önceki soru
    sözünden sonra) bir konu var ("teslim ne zaman olur bilmiyoruz", "ne kadar sürede teslim olur emin değiliz"). Tur 25 (Y1): "ne
    yapalım bilemedik fiyat ne kadar?" seçimin kararsızlığıdır (konu kararsızlık sözünden sonra), "fiyat ne kadar ne yapalım bilemedik"
    de öyle (konu öteki sorunun)."""
    q = max((k for k in range(i) if ham[k] in _SORU_SOZU), default=-1)
    if q < 0:
        return False
    p = max((k for k in range(q) if ham[k] in _SORU_SOZU), default=-1)
    return any(_konu_adi(x) for x in ham[p + 1:i])


_DEVIR_KALIBI = {"size", "sana", "sizlere", "bize", "bana", "ben", "biz", "benim", "bizim", "icin", "de", "da", "hangisi", "hangisini",
                 "hangisinin", "ikisi", "ikisinden", "biri", "birini", "olsa", "olur", "olursa", "cok", "pek", "hic", "aslinda", "yani",
                 "valla", "vallahi", "etmez", "etmiyor", "artik", "tamamen", "o", "onu", "bunu", "bu", "su", "ama", "ve", "zaten",
                 "olsun", "kalsin", "numara", "numarali", "nolu", "evin", "kendi"}
_TAHMIN_SOZU = {"herhalde", "galiba", "sanirim", "saniyorum", "sanki", "muhtemelen", "galba", "heralde", "olabilir"}   # tur 29 (Y6):
                                                               # "1 olsun olabilir"


_DEVIR_DISI_KOKU = ("geri", "detay", "ayrinti", "zaman", "tarih", "nakit", "kart", "havale", "taksit", "odeme", "gelir", "gelse",
                    "gelince", "gelecek", "teslim", "renk", "reng", "sabah", "aksam", "ogle", "yarin", "bugun", "pazartesi", "sali",
                    "carsamba", "persembe", "cuma", "cumartesi", "pazar", "mail", "whatsapp", "telefon", "mesaj", "excel", "resim",
                    "marka", "maliyet", "para", "kargo", "vinc", "pesinat", "adres", "kalinlik", "olcu", "cephe", "kiremit", "desen",
                    "ekip", "ekib", "eleman", "fatura", "kapora", "hafta", "saat", "zemin", "doseme", "izolasyon", "yalitim", "klozet",
                    "batarya", "kombi", "korkuluk", "seramik", "seramig", "fayans", "parke", "boya", "tezgah", "musluk", "laminat",
                    "siva", "alci", "panjur", "sineklik", "perde", "mobilya", "esya", "sofben", "petek", "radyator", "kablo", "priz",
                    "aydinlatma", "lamba", "avize", "tesisat", "elektrik", "dogalgaz", "sigorta", "beton", "arsa", "parsel", "kurulum",
                    "isci", "firma", "sofor", "kamyon", "kredi", "banka", "imza", "noter", "tapu", "ruhsat", "indirim", "vade", "garanti",
                    "servis", "mantolama", "pvc", "aluminyum", "ahsap", "sonras", "gonderim", "nakli", "sevk")   # tur 31 (O1); tur 32: kara liste evin işleriyle genişledi: "sabah ya da akşam", "mail ya da whatsapp", "marka fark etmez"
_DEVIR_DISI = {"gun", "gunu", "gunde", "hafta", "haftaya", "ay", "ayda", "saat", "saatte", "kim", "kimin", "kime", "kimden", "kimle",
               "nereye", "nerede", "pdf", "kisi", "kisiye", "kisiyle", "kisilik", "kisinin", "gunun", "gununu", "gune", "gunden",
               "gunleri", "su", "suyu", "tir", "ton", "tonu", "temel", "temeli", "temelin"}   # "temelde" değil   # tur 32 (O1): "kişisel" değil
# tur 31: devir sözünün önünde atlanan bağlaç, şart ve görüş sözü ("ne olursa", "bence", "yine de")
_CATI_PARCASI = ("mahya", "sacak", "sacag", "egim", "kalkan", "makas")   # tur 35 (O7)
_CATI_TIPI_TAMLAYAN = re.compile(r"(?:kirma|besig|cumba)(?:s[iu])?n[iu]n|besigin")   # tur 36 (O6): "kırmanın", "beşiğin"; "kırma çatı" değil
_DEVIR_ATLA = {"ya", "da", "de", "veya", "yada", "ile", "ve", "hem", "ki", "olur", "ne", "hangi", "hangisi", "hangisini", "kac", "kacta",
               "kacinda", "nasil", "bence", "bizce", "sizce", "acikcasi", "valla", "vallahi", "aslinda", "zaten", "yani", "hic", "pek",
               "cok", "artik", "sonucta", "sahsen", "yine", "gercekten", "bizim", "benim", "sizin", "bana", "bize", "ben", "biz", "siz",
               "sen", "size", "sana", "hani", "iste", "ise", "tabi", "tabii", "dogrusu", "bizde", "bende", "gore", "inan", "inanin",
               "boyle", "soyle", "sizde", "sende", "sizlerde"}
# tur 32 (O1): bakış sözü; önündeki ad devrin nesnesi değil, bakışıdır ("maliyet açısından fark etmez", "kişisel olarak", "müşteri için")
_DEVIR_BAKIS = {"icin", "acisindan", "acidan", "acimdan", "acimizdan", "acisi", "olarak", "bakimindan", "yonunden", "konusunda",
                "hususunda", "adina"}
# tur 31: devir sözünün önünde durulan, seçimi anan söz ("ikisi de fark etmez", "1 olsun fark etmez")
_DEVIR_SECIM = {"o", "bu", "su", "onu", "bunu", "sunu", "ikisi", "ikisinden", "ikisini", "biri", "birini", "her", "hepsi", "numara",
                "numarali", "nolu", "evin", "kendi", "secim", "secimi", "tercih", "tercihi", "karar", "karari", "secenek", "secenekler",
                "digeri", "obur", "oburu", "oteki"}
# tur 32: seçimi anan ad kökü; devir sözünün önünde durulur ("renk ve tip fark etmez", "çatı şekli", "uygun olanı", "tercihinizi")
_DEVIR_SECIM_KOKU = re.compile(r"(?:tip|tipi|tipini|tipleri|sekil|sekl\w*|tur|turu|turunu|turleri|bicim\w*|cesit\w*|cesid\w*|secim\w*|secen\w*|"
                               r"tercih\w*|olan\w*|sey|seyi|seyler|neyse|birinci\w*|ikinci\w*|ucuncu\w*|takdir\w*|karar\w*|"
                               r"numara\w*|hangisi\w*|biri\w*|digeri\w*|obur\w*|oteki\w*)")
_DEVIR_SART = re.compile(r"\w+(?:rs[ae]|ls[ae])(?:n[iu]z|n)?|\w{3,}[ntkszy]s[ae](?:n[iu]z|n)?")   # "olursa", "gelirse",
                                                               # "isterseniz", "seçerseniz"; tur 33: "uygunsa", "müsaitse", "hangisiyse"
_DEVIR_ZARF = {"sonra", "once", "erken", "gec", "gece", "geceleri", "ogleden", "buradan", "burdan", "oradan", "ordan", "buraya",
               "oraya", "burada", "orada", "sonu", "ici", "basi", "sonunda", "icinde", "basinda", "sonlari"}   # tur 34: "hafta içi hafta sonu"
# tur 34 (O1): fiilimsi atlanır ("ne zaman gelmeniz", "nakit ya da kart olması", "kimin geleceği", "faturanın kime kesildiği")
_DEVIR_FIILIMSI = re.compile(r"\w{2,}(?:m[ae]s[iu](?:n[iu]|n[ae]|nd[ae]|yl[ae])?|m[ae]n[iu]z|m[ae]m[iu]z|[ae]c[ae]g[iu]\w*|[dt][iu]g[iu]\w*)")   # tur 33: "sabah ya da öğleden sonra fark etmez", "mailden ya da buradan"
# tur 33: işin nasıl yapılacağını söyleyen fiil atlanır ("mailden ya da buradan atın fark etmez", "hangisinden gönderirseniz")
_DEVIR_IS_FIILI = re.compile(r"(?:at|gonder|yolla|ilet|ciz|cizdir|yap|hazirla|getir|kur)"
                             r"(?:[iuy]{0,2}n(?:[iu]z)?|[ae]?r(?:s[iu]n[iu]z)?|[ae]bil\w*|s[iu]n\w*|[iu]ls[iu]n)?")
# tur 33 (O2): işi anan bakış sözü; önündeki zaman, ödeme, iletişim sözü ya da iş kalemi devrin nesnesidir ("tarih konusunda", "sabah
# için de akşam için de", "gün olarak", "nakit olarak da kart olarak da", "kombi için"). "açısından", para sözü ("maliyet açısından") ve
# bakan ("firma olarak", "firma adına", "servis olarak", "kişi olarak") ya da bilinmeyen söz ("ton olarak") seçimin bakışı kalır
_DEVIR_BAKIS_IS = {"icin", "olarak", "konusunda", "hususunda", "adina"}
_BAKIS_IS_KOKU = ("zaman", "tarih", "sabah", "aksam", "ogle", "gece", "pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi",
                  "pazar", "hafta", "saat", "nakit", "kart", "havale", "taksit", "odeme", "kapora", "pesinat", "fatura", "mail",
                  "whatsapp", "telefon", "mesaj", "vade")
# tur 34 (s224): ölçüt olan iş kalemi ("yalıtım olarak", "ruhsat için", "garanti olarak", "kredi için") bakışta iki okumalıdır
_BAKIS_OLCUT_IS = ("servis", "yalitim", "izolasyon", "kredi", "ruhsat", "garanti", "sigorta", "tapu", "noter", "kiremit", "temel", "zemin",
                   "mantolama", "doseme")
# tur 33 (Y1, O3): evin bir iş kalemi; fiyatın sahibi ("vinç fiyatı", "kurulum toplam fiyatı") ve seçim kökünün tamlayanı ("seramik
# seçimini", "kombi tipi"). Zaman zarfı ("bugün karar", "o zaman karar"), sıfat ve bilinmeyen söz ("bu modelin fiyatı", "en iyi
# fiyat", "müşteriye fiyat") iş kalemi değildir
_IS_KALEMI_KOKU = ("vinc", "kargo", "kurulum", "montaj", "nakli", "sevk", "gonderim", "tasima", "tesisat", "elektrik", "dogalgaz", "temel",
                   "beton", "iscilik", "isci", "kombi", "klozet", "batarya", "korkuluk", "seramik", "seramig", "fayans", "parke", "boya",
                   "tezgah", "musluk", "laminat", "siva", "alci", "panjur", "sineklik", "perde", "mobilya", "esya", "sofben", "petek",
                   "radyator", "kablo", "priz", "aydinlatma", "lamba", "avize", "mantolama", "izolasyon", "yalitim", "zemin", "doseme",
                   "kiremit", "klima", "dolap", "dolab", "oluk", "olug", "ruhsat", "tapu", "noter", "sigorta", "garanti", "servis", "hafriyat",
                   "pvc", "aluminyum", "ahsap")
_SECIM_TAMLAYANI = ("tarih", "fatura", "odeme", "mail", "whatsapp", "telefon", "iletisim", "renk", "reng", "marka", "firma", "desen")


def _is_kalemi(w: str) -> bool:
    """`w` evin bir iş kalemi mi (`_IS_KALEMI_KOKU`; tur 33). "kombinasyon" değil."""
    return w.startswith(_IS_KALEMI_KOKU) and not w.startswith("kombinas")


def _secim_tamlayani(w: str) -> bool:
    """Seçim kökünün önündeki ad bir iş mi (tur 33, O3): "seramik seçimini", "kombi tipi", "tarih seçimi", "gün seçimi"; "bugün karar",
    "o zaman karar", "çatı tipi" ve bulunma ekli kanal sözü ("telefonda seçimi", tur 34) değil."""
    if w.endswith(("da", "de", "ta", "te", "dan", "den", "tan", "ten")) \
            and w.startswith(("telefon", "mail", "whatsapp", "wp", "watsap", "mesaj", "sms", "yazi", "konusma", "gorusme", "toplanti")):
        return False
    return _is_kalemi(w) or w.startswith(_SECIM_TAMLAYANI) or w in ("gun", "gunu", "gunun", "saat", "saati", "saatin")


def _isin_hangisi(ham: list[str], j: int) -> bool:
    """`ham[j]` ("hangisi") bir işin, yerin ya da zamanın seçeneklerini mi anıyor (tur 37, önceden var): "günlerden hangisi", "haftanın
    hangisi", "kombinin hangisi", "sabah mı akşam mı hangisi", "hafta içi ya da sonu hangisi". Çatının, numaranın seçeneği değil. Yalın
    ya da yönelme ekli ad ölçüttür ("nakliye hangisi ucuz?", "salona hangisi yakışır?"): seçimi açar."""
    k = j - 1
    while k >= 0 and ham[k] in ("mi", "mu", "ya", "da", "de", "veya", "yoksa", "ici", "sonu", "basi"):
        k -= 1
    if k == j - 1 and not re.fullmatch(r"\w+(?:n[iu]n|[iu]n|d[ae]n|t[ae]n)", ham[k] if k >= 0 else ""):
        return False
    if k >= 1 and ham[k].startswith("model") and _is_kalemi(ham[k - 1]):
        return True                                            # tur 39 (önceden var): "kombi modellerinden hangisi uygunsa"
    if k >= 0 and ham[k].startswith(("kalan", "diger", "oteki", "obur", "secenek", "model", "cati", "cizim", "gonderdik", "gonderdig")):
        return False                                           # tur 38 (O5): "kalanlardan hangisi uygunsa" çatının seçeneğidir
    return k >= 0 and (_is_kalemi(ham[k]) or _bekle_disi(ham[k])
                       or (bool(re.fullmatch(r"(?:gun|hafta|ay|saat|sabah|aksam|ogle)\w*", ham[k]))
                           and not ham[k].startswith(("gunc", "gunes", "ayni"))))


def _devir_nesnesi_disi(ham: list[str], i: int) -> bool:
    """Devir sözünün (`ham[i]`: "fark", "size", "siz") nesnesi çatı dışı bir iş mi (tur 31, O1; tur 32, Y1: kara liste). Geriye doğru
    bağlaç, soru, görüş ve şart sözü atlanır ("ne olursa", "bence", "kime kesilirse", "ne zaman olursa olsun"); seçim sözü, yüklem,
    hitap, kişi, çatı, numara ya da cümle başı gelmeden kara listedeki bir söz ("sabah ya da akşam", "ekibi", "gerisini") ya da başka
    konunun modeli ("klozet modeli") bulunursa işin devridir. Devrin hemen önündeki bilinmeyen söz ve bilinmeyen söz kararsızdır ("çatı tipi fark etmez", "tercihini size
    bırakıyorum", "neyse fark etmez"); bakış sözünün önündeki ad da ("maliyet açısından fark etmez", "kişisel olarak") seçimin devridir."""
    if any(ham[j].startswith("hangisi") and _isin_hangisi(ham, j) for j in range(i)):
        return True
    if any(ham[j].startswith("hangisi") for j in range(i)):
        return False                                           # tur 36 (O5): "hangisini sabah çizmeniz fark etmez" seçeneği anar;
                                                               # "ne zaman çizmeniz", "kimin çizmesi" işin devri; "kombinin hangisi" iş
    bakis = ""
    for j in range(i - 1, -1, -1):
        w = ham[j]
        if w in _DEVIR_BAKIS:
            bakis = bakis or w
            continue
        if w in _DEVIR_ATLA or _DEVIR_SART.fullmatch(w) or (w in _YUKLEM_SOZU and j and _DEVIR_SART.fullmatch(ham[j - 1])) \
                or w in _DEVIR_ZARF or _DEVIR_IS_FIILI.fullmatch(w) or w in ("a", "e", "i", "u") \
                or (_DEVIR_FIILIMSI.fullmatch(w) and not _is_kalemi(w) and not w.startswith(("sec", "tercih"))):
            continue                                           # "ne zaman olursa olsun fark etmez"
        if bakis in _DEVIR_BAKIS_IS and ((_is_kalemi(w) and not w.startswith(_BAKIS_OLCUT_IS))
                                         or (w.startswith(_BAKIS_IS_KOKU) and not w.startswith("pazarl"))
                                         or (re.fullmatch(r"gun\w{0,4}", w) and not w.startswith(("gunc", "gunes")))):
            return True                                        # tur 33 (O2): "tarih konusunda fark etmez", "sabah için de akşam için de"
        if _DEVIR_SECIM_KOKU.fullmatch(w) and j and _secim_tamlayani(ham[j - 1]):
            return True                                        # tur 33 (O3): "seramik seçimini size bırakıyorum", "kombi tipi fark etmez"
        if w in _DEVIR_SECIM or _DEVIR_SECIM_KOKU.fullmatch(w) or w in _YUKLEM_SOZU or w in _HITAP_SOZU \
                or w.startswith(_ERTELEYEN_KISI + ("cati",) + _CATI_AD_KOKU) or (w[:1].isdigit() and not _birimli(ham, j)) \
                or (len(w) == 1 and w not in "aeiu") or bakis:
            return False                                       # "whatsapp a da" (ek) atlanır; "K" etiketi durur
        if any(x.startswith(_CATI_PARCASI) or _CATI_TIPI_TAMLAYAN.fullmatch(x) for x in ham[:j + 1]):   # tur 37: "saçağın nerede"
            return False                                       # tur 35 (O7): "mahyanın nerede olacağı fark etmez"; tur 36 (O6):
                                                               # "kırma çatı gerisi size kalmış" çatının adıdır, parçası değil
        if (w[:1].isdigit() and _birimli(ham, j)) or _devir_disi(w) or _baska_modeli(ham, j):
            return True
        return bool(j) and _secim_tamlayani(ham[j - 1])     # tur 33 (önceden var): devrin önündeki bilinmeyen söz devrin nesnesidir
                                                               # ("yarın da olur görünüş fark etmez"); tur 34 (O1): tamlayanı iş ise
                                                               # işin devri ("kurulum ücreti", "kombi yeri", "kargo takibini")
    return False


def _katilma_engeli(ardi: list[str]) -> bool:
    """Katılmanın ("bence de olur") ardında kararsız söz var mı (tur 34, Y2; tur 35, O3): bekleme ("bakalım"), soru ("mı", "acaba"),
    devir ("siz bilirsiniz"), sonraki kesinleşme ("kesinleşir", "değişebilir", "teyit edeceğim"); "ama"dan sonra yalnız sonraki zaman,
    kişi, danışma ya da şüphe sözü ("ama eşine soracak", "ama yarın teyit ederim"). "ama mutfak penceresi büyük olsun", "ama hızlı
    olsun", "değişiklik yok", "teyit ediyorum", "kesinleşti" engel değil."""
    for k, x in enumerate(ardi):
        if x in _BEKLE_GOR or x in ("acaba", "bilirsiniz", "bilir", "mi", "mu") \
                or (_KESINLESME_FIILI.fullmatch(x) and not _OLUMSUZ_FIIL.fullmatch(x)) \
                or (x == "teyit" and re.fullmatch(r"ed(?:[ae]c[ae][kg]|[iu]c[ae][kg]|[iu]cem)\w*", (ardi[k + 1:k + 2] or [""])[0])):
            return True
        if x in ("ama", "fakat", "ancak") and any(
                y.startswith(_SONRAKI_ZAMAN + _ERTELEYEN_KISI + ("sor", "danis", "dusun", "emin", "belki", "teyit", "karar", "kesin",
                                                                  "netles", "siz", "size", "sen", "sana"))
                for y in ardi[k + 1:]):
            return True
    kalan = [x for x in ardi if x not in _KATILMA_DOLGU]
    if kalan[:1] and (kalan[0] in _KATILMA_SOZU or kalan[0] in _GORUS_DEGERI):
        kalan = kalan[1:]                                      # katılmanın kendisi: "olur", "güzel", "uygun"
    while kalan[:1] and kalan[0] in ("ama", "fakat", "ancak", "yalniz", "sadece"):
        kalan = kalan[1:]
    while len(kalan) > 1 and (kalan[-1] in _KATILMA_KAPANIS or kalan[-1] in _HITAP_SOZU or kalan[-1] in _NEZAKET_KAPANIS):
        kalan = kalan[:-1]                                     # "ama kapı sağda olsun teşekkürler"; tur 37: "hemen başlayalım abi"
    if not kalan:
        return False
    if _katilma_vetosu(kalan):
        return True                                            # tur 37 (önceden var): "bir daha konuşulsun", "ustaya gösterilsin", "gerisi ortağın"
    return not (_katilma_istegi(kalan[-1]) or all(_katilma_acik(x) for x in kalan))   # tur 36 (O1): "ama ortağım bir daha
                                                               # bakacak", "ne dersiniz", "aklım karıştı", "babama göstereyim" kararsız


def _katilma_acik(x: str) -> bool:
    """Katılmanın ardındaki söz açık mı (tur 36): açık söz ("değişiklik yok", "bilginize"), görüş ("çok güzel oldu", "iyi olur"),
    kişinin geçmiş zamanlı seçim bildirimi ("müşteri onayladı", "müşteri iyi karar verdi", "doğru seçti"). "kabul" ve "razı" tek
    başına bildirim değildir ("müşteri kabul eder")."""
    return x in _KATILMA_ACIK or x in _KATILMA_SOZU or x in _GORUS_DEGERI or x in ("oldu", "olmus", "olacak") \
        or x.startswith(_ERTELEYEN_KISI) \
        or (x not in ("kabul", "razi") and bool(_SECIM_BILDIRIMI.fullmatch(x) or _SOZ_BILDIRIMI.fullmatch(x))) \
        or x in _HITAP_SOZU or x in _NEZAKET_ACIK or bool(_GECMIS_GORME.fullmatch(x))   # tur 37 (O2): "güzel abi", "eline sağlık",
                                                               # "güzel duruyor", "eşi de gördü"


# tur 37 (O1, O2): onay ve katılma sözünün ardındaki vurgu, selam, övgü ve nezaket sözü ("tabi ki", "elbette", "bu şekilde", "eline
# sağlık", "iyi günler", "sorun yok", "çizildiği gibi")
_NEZAKET_ACIK = {"tabi", "tabii", "ki", "tabiki", "tabiiki", "elbette", "valla", "vallahi", "vallaha", "tamamdir", "peki", "okey", "ok",
                 "oke", "seve", "memnuniyetle", "sartsiz", "kosulsuz", "oyleyse", "halde", "direkt", "direk", "dogrudan", "itirazimiz",
                 "itirazim", "itiraz", "anlastik", "sorun", "problem", "sikinti", "yok", "adina", "sekilde", "sekliyle", "plani", "plan",
                 "cizimi", "cizim", "masallah", "eline", "elinize", "ellerinize", "emeginize", "emegine", "emeklerinize", "saglik",
                 "selamlar", "selam", "gunler", "aksamlar", "geceler", "gayet", "cok", "devam", "hadi", "haydi", "hayirlisi", "hayirli",
                 "tebrikler", "tebrik", "zaten", "duruyor", "gorunuyor", "sik", "is", "ev", "evi", "sag", "olun", "olsun", "kolay",
                 "gelsin", "olmus", "oldu"}
_NEZAKET_KAPANIS = {"saglik", "masallah", "selamlar", "selam", "gunler", "aksamlar", "geceler", "tebrikler", "valla", "vallahi",
                    "zaten", "olun"}
_GECMIS_GORME = re.compile(r"(?:bakt|gord|geld|gosterd|konust|sord|inceled)[iu]\w*")
_KATILMA_VETO_FIILI = ("konus", "goster", "tartis", "ertele", "durdur", "dondur", "bekle", "dusun", "incele", "degerlendir", "danis", "sabr", "sabir")
_KATILMA_VETO_ADI = ("ortag", "ortak", "geris", "aski")
_KATILMA_KOSUL_KOKU = ("kapor", "kapar", "yatir", "avans", "pesinat", "odeme", "imza", "sozlesme", "havale", "eft")
_PARA_KOSULU = re.compile(r"para(?:y[iu]|s[iu](?:n[iu])?|n[iu]n|lar\w*|d[ae]n|m[iu]z?)?")
_KOSUL_KISI = _ERTELEYEN_KISI + ("usta", "ekip", "ekib", "montajci", "nakliyeci", "muhendis", "mimar", "patron", "ortag", "ortak", "hoca",
                                   "baba", "anne", "isci")   # tur 39 (önceden var): "babası bir baksın"; tur 41: "montaj işçileri baksın"


_KOSUL_FIILI_KOKU = ("gel", "bak", "gor", "incele", "onayla", "sec", "dusun", "imzala", "degerlendir", "sor", "danis", "ode", "yatir",
                     "kesinlestir", "netlestir", "bekle", "karar", "ugra")   # tur 39 (önceden var): "müşteri bir uğrasın"
_KOSUL_ADI_KOKU = ("kontrol", "onay", "karar", "goz", "teyit", "imza", "fikir", "son")
_KOSUL_ISCI = ("usta", "ekip", "ekib", "montajci", "nakliyeci", "isci")
_KOSUL_ISCI_BAKIS = ("bak", "gor", "incele", "olc", "kontrol", "karar")
# tur 39 (O1): kişinin isteği başka bir işe dönükse ("usta zemine bir baksın", "mühendis statiği kontrol etsin", "nakliyeyi müşteri
# ödesin", "müşteri gelsin teslim alsın", "temel için mühendise danışırız") çatının koşulu değildir
_KOSUL_DISI_IS = ("zemin", "statik", "statig", "temel", "beton", "nakli", "montaj", "kurulum", "vinc", "teslim", "tesisat", "elektrik",
                  "dogalgaz", "iskele", "ruhsat", "hafriyat", "arsa", "kamyon", "tir", "sevk", "kargo", "fatura", "anahtar",
                  "malzeme")   # tur 42 (O10): "teslim sırasında usta malzemeyi kontrol etsin"
_SORU_KONUSU_DISI = _KOSUL_DISI_IS + ("reng", "renk", "tarih", "gun", "olcu",   # "rengini müşteriye sorarız", "montaj günü için ekibe"
                                      "seram", "fayans", "parke", "boyay", "boyalar", "dolap", "dolab", "mutfak", "mutfag", "banyo",
                                      "kapi", "pencere", "iscilik", "adres", "odeme")   # tur 42 (önceden var): "banyo seramiğini müşteriye
                                                     # sorarız", "işçilik ücretini müşteriye sorarız"; tur 43 (G5): "ücret farkını",
                                                     # "ücretini", "işçiliğini", "boyasını" çatınınki olabilir, sorulur
# tur 44 (O2): boya, ücret ve işçiliğin sahibi başka iş ya da kişiyse ("duvar boyasını", "usta ücretini") soru başka işindir
_IS_SAHIBI = {"usta", "ustanin", "ustalarin", "ustalar", "ekip", "ekibin", "proje", "projenin", "cizim", "cizimin", "isci", "iscinin",
              "isciler", "iscilerin", "duvar", "duvarin", "duvarlarin", "duvarlar", "cephe", "cephenin", "ahsap", "ahsabin", "muhendis",
              "muhendisin", "mimar", "mimarin", "montajci", "montajcinin", "nakliyeci", "nakliyecinin", "elektrikci", "tesisatci", "boya",
              "boyaci", "boyacinin", "kaporta", "dekorasyon", "tadilat"}
_BASKA_ISCI = re.compile(r"isci(?:ler|leri|lerin|lerini|lere|nin|yi|ye)?|isciligi|boyaci\w*")
# tur 41 (O1): zaman sözünün ilgeci ("gün içinde", "teslim öncesi", "montaj sırasında") ve zarfı ("2 gün sonra")
_ZAMAN_ILGECI = ("icinde", "icerisinde", "oncesi", "oncesinde", "sonrasi", "sonrasinda", "boyunca", "sirasinda", "sonunda", "basinda",
                 "ortasinda", "itibaren")
_ZAMAN_ZARFI_ARDI = ("sonra", "once", "gibi", "kadar")
_GUN_KONUSU = re.compile(r"gun(?:unu|leri|lerini)")   # "montaj gününü müşteriye sorarız" konudur; "montaj günü" zamandır


def _is_sorusu_konusu(ws: list[str], p: int) -> bool:
    """`ws[p]` sorunun konusu olan başka iş mi ("kapı rengini", "montaj gününü", "ölçüleri", "teslim tarihini"; tur 39, tur 40). Zaman
    sözü konu değildir (tur 41, O1): "pazartesi günü", "montaj günü", "gün içinde", "2 gün sonra", "teslim öncesi", "montaj sırasında",
    "teslimde", "montajdan"."""
    w = ws[p]
    if _BASKA_ISCI.fullmatch(w) or (w.startswith(("boya", "ucret", "iscilig")) and p and ws[p - 1] in _IS_SAHIBI):
        return True                                            # tur 44 (O2): "duvar boyasını", "usta ücretini", "işçiliği", "boyacıyı" başka
                                                               # işindir; "boyasını", "ücretini", "işçiliğini", "çatı boyasını" değil
    if not w.startswith(_SORU_KONUSU_DISI) or re.fullmatch(r"\w+[dt][ae]n?", w):
        return False
    if w.startswith("gun"):
        return bool(_GUN_KONUSU.fullmatch(w))
    return not _zaman_ilgecli(ws, p)


def _zaman_ilgecli(ws: list[str], p: int) -> bool:
    """`ws[p]` zaman ilgecinin ya da gün adının önündeki iş adı mı (tur 41, O1): "teslim öncesi", "montaj sırasında", "nakliye
    öncesi", "montaj günü", "teslim gününde". "rengini gün içinde", "müşteriye gün içinde", "renk sonra", "montajı sonra" değil
    (tur 42, O2): yalın "gün" adın başı değildir, zarf sözü konuyu zamana çevirmez."""
    w = ws[p]
    s = ws[p + 1] if p + 1 < len(ws) else ""
    return s in _ZAMAN_ILGECI or (bool(_GUN_BASI.fullmatch(s)) and not re.search(r"[iu]$", w))


_GUN_BASI = re.compile(r"gun(?:u|un[ae]?|und[ae]|unden|lerind[ae])")   # "montaj günü", "teslim gününde"


_ZAMAN_SAYISI = ("bir", "iki", "uc", "dort", "bes", "birkac", "ayni", "ertesi", "her", "o", "bu", "bugun", "yarin", "haftaya", "aksam",
                 "sabah", "ogle", "ogleden")


def _zamansiz_bas(ws: list[str], k: int) -> int:
    """`ws[k]`'nin hemen önündeki zaman sözü atlanınca kalan yerin sınırı (tur 41, O1): "teslim tarihini gün içinde müşteriye
    sorarız"da "müşteriye"nin önü "tarihini"de biter."""
    j = k
    while j > 0 and (ws[j - 1] in _ZAMAN_ILGECI or ws[j - 1] in _ZAMAN_ZARFI_ARDI or ws[j - 1] in _ZAMAN_SAYISI
                     or ws[j - 1][:1].isdigit() or bool(_GUN_ADI.fullmatch(ws[j - 1]))
                     or (ws[j - 1].startswith("gun") and not _GUN_KONUSU.fullmatch(ws[j - 1])) or _zaman_ilgecli(ws, j - 1)):
        j -= 1
    return j


# tur 43 (G1): yalın "-dI" yalnız fiil gövdesiyle ya da edilgen / "-l" gövdeyle geçmiş fiildir ("seçti", "beğendi", "oldu", "seçildi",
# "onaylandı"); "ücreti", "saati", "fiyatı", "kodu", "tesisatı", "akşamüstü" iyelikli addır; tur 44: edilgen geçmiş "-dI" ile kurulur,
# "bağlantı", "toplantı" addır
_YARGI_DI = re.compile(r"\w+(?:[iu]l|[ae]n|[iu]n|l)d[iu]|(?:sec|begen|de|iste|sev|gor|onayla|bit|kesinles|netles|kararlas|anlas|yap|ver"
                       r"|cik|dusun|bak|sor|kur|et|konus|gorus|hallet)[dt][iu]")


def _yargi_sozu(w: str) -> bool:
    """Söz önündeki konuyu kendi yargısıyla kapatıyor mu (tur 42, O8): "kapı rengi tamam / belli / beyaz olsun / seçtik". İyelikli ad
    ("montaj ücreti", "montaj saati") yargı değildir (tur 43, G1)."""
    return w in _KATILMA_SOZU or w in ("belli", "net", "hazir", "kesin", "netlesti", "kesinlesti", "belirlendi") or w in _YUKLEM_SOZU \
        or w in _GORUS_DEGERI or bool(_SECIM_BILDIRIMI.fullmatch(w)) \
        or (_gecmis_fiil(w) and (not re.fullmatch(r"\w+[dt][iu]", w) or bool(_YARGI_DI.fullmatch(w))))


def _yargidan_sonra(ws: list[str], a: int, b: int) -> range:
    """`ws[a:b]`'nin son yargı sözünden sonraki yerleri (tur 42, O8): "kapı rengi tamam yarın müşteriye sorarız"da konu yoktur."""
    for p in range(b - 1, a - 1, -1):
        if _yargi_sozu(ws[p]):
            return range(p + 1, b)
    return range(a, b)
_RAZI_SIFATI = ("razi", "emin", "ikna", "hazir", "tamam")
# tur 40 (O2): gelme fiilinin ardındaki iş fiili işi devreder ("müşteri gelsin anahtarı alsın", "usta gelsin montaja başlasın");
# konuşma, ödeme ya da bakış fiili koşuldur ("müşteri gelsin konuşsun", "müşteri gelsin kaporayı versin")
_GEL_ISI_FIILI = ("basla", "al", "kur", "indir", "tasi", "bosalt", "yukle", "monte", "tak", "teslim", "gotur", "getir")
# tur 40 (O2): fiilin ardında kararı bekleten söz ("usta gelsin ona göre", "usta gelsin konuşuruz")
_KOSUL_ARDI = ("gore", "konus", "gorus", "karar", "dusun", "bakar", "bakal")
_EMIR_DISI = ("icin", "bugun", "dun", "butun", "evin", "isin", "kendin", "onun", "bunun", "sizin", "olsun", "kalsin",
              "yarin", "mumkun", "uzun", "zemin", "ayin", "kesin")   # tur 42 (O4): "usta gelsin yarın konuşuruz"
# tur 42 (O5): kararı ya da işi bekleten emir ("ona göre bekleyin / durun / onaylayın / son halini çizin")
_BEKLETEN_EMIR = ("bekle", "dur", "onay", "ciz", "sec", "karar", "netles", "kesinles", "dusun", "degerlendir")


def _bize_emir(w: str) -> bool:
    """Söz bize verilen iş emri mi ("gönderin", "ayarlayın", "hazırlanın", "yapın"; tur 41, O4); "-sIn", ilgi eki, "için", "yarın"
    ve bekleten emir ("bekleyin", "durun", "onaylayın", "çizin"; tur 42, O5) değil."""
    return bool(re.fullmatch(r"\w{2,}(?:[iu]n(?:[iu]z)?|y[iu]n(?:[iu]z)?)", w)) and w not in _EMIR_DISI \
        and not w.startswith(_BEKLETEN_EMIR) \
        and (not re.fullmatch(r"\w+(?:n[iu]n|s[iu]n|s[iu]n[iu]z)", w) or bool(re.fullmatch(r"\w+l[ae]n[iu]n(?:[iu]z)?", w)))
# tur 40 (O1): işçinin iyelik ekli adı ("montaj ekibi", "kurulum ustası", "montaj ustamız"): önündeki söz ekibin adıdır, işin değil
_ISCI_IYELIK = re.compile(r"(?:ekib[iu]|ekipler[iu]|ustas[iu]|ustalar[iu]|iscis[iu]|isciler[iu]|ustam[iu]z)\w*")


def _yalin_kisi(x: str) -> bool:
    """Kişi sözü yalın mı (fiilin öznesi olabilir): "müşteri", "müşterimiz", "eşi", "usta", "ekip"; "müşteriye", "müşterinin",
    "ustadan" değil (tur 38)."""
    return x in _YALIN_A or not re.search(r"(?:[ae]|[iu]n|d[ae]n|t[ae]n)$", x)


_YALIN_A = ("usta", "hoca", "aile", "baba", "anne", "abla")   # tur 40 (önceden var): "cuma günü usta bir baksın" yalındır


def _yonelme_kisi(x: str) -> bool:
    """Kişi sözü yönelme ekli mi ("müşteriye", "ustaya", "ekibe", "hocaya"); yalın "usta", "hoca" değil (tur 40)."""
    return bool(re.fullmatch(r"\w+(?:y[ae]|n[ae]|[ae])", x)) and x not in _YALIN_A


def _kisi_kosulu(ws: list[str]) -> bool:
    """Parçada işi bir kişiye bağlayan istek var mı (tur 38, Y1, önceden var): "müşteri gelsin", "hanım bir baksın", "usta baksın",
    "müşteriye sorun", "müşteriye de bir sorun". Geçmiş zamanlı bildirim ("müşteri geldi, gördü"), "olsun", "-sIn diye", aktarılan istek
    ("müşteri salon büyüsün istiyor"), "kolay gelsin", "müşteriye kalsın" ve "müşteri içini kendisi yapsın" (işin devri) ve
    "müşteriye gönderin" değil. Fiil gelme, bakma, görme, onaylama, seçme, düşünme, imza, ödeme ya da karar fiilidir ("müşteri bir göz
    atsın", "son onayı müşteri versin", "müşteri kontrol etsin")."""
    konular = {ws[p] for p in range(len(ws)) if _is_sorusu_konusu(ws, p)}
    zamanlar = {ws[p] for p in range(len(ws)) if _zaman_ilgecli(ws, p)}   # tur 41 (O1): "montaj öncesi ustaya danışırız"
    for k, x in enumerate(ws):
        if not x.startswith(_KOSUL_KISI):
            continue
        ardi = [y for y in ws[k + 1:k + 5] if y not in ("de", "da", "bir", "bi", "hele", "once", "yarin", "bugun", "simdi", "hemen")]
        for i, y in enumerate(ardi[:3]):
            s = ardi[i + 1] if i + 1 < len(ardi) else ""
            if _yalin_kisi(x) and y in _RAZI_SIFATI and s == "olsun" and not ardi[i + 2:i + 3] == ["diye"] \
                    and not (y == "hazir" and x.startswith(_KOSUL_ISCI)):   # tur 40 (O7): "ekip pazartesi hazır olsun" talimattır
                return True                                    # tur 39 (Y3, önceden var): "müşteri bir razı olsun", "müşteri emin olsun"
            if _gecmis_fiil(y) or _SECIM_BILDIRIMI.fullmatch(y) or _SOZ_BILDIRIMI.fullmatch(y):
                break
            o = ardi[i - 1] if i else (ws[k - 1] if k else "")   # "son onayı müşteri versin"
            cevre = ws[max(0, k - 2):k] + ardi[:i] + ardi[i + 1:i + 3]
            if _ISCI_IYELIK.fullmatch(x) and k and not re.fullmatch(r"\w+n[iu]n", ws[k - 1]):
                cevre = ws[max(0, k - 3):k - 1] + ardi[:i] + ardi[i + 1:i + 3]   # tur 40 (O1): "montaj ekibi bir baksın" ekibin adıdır;
                                                               # tur 41 (O4): "zemin için montaj ekibi baksın" zeminin işidir
            elif _ISCI_IYELIK.fullmatch(x) and k and ws[k - 1].startswith(_KOSUL_ISCI):
                cevre = ws[max(0, k - 4):k - 2] + ardi[:i] + ardi[i + 1:i + 3]   # tur 41: "montaj ekibinin ustası baksın"
            sonraki_fiil = [z for z in ardi[i + 1:i + 3] if re.fullmatch(r"\w{2,}s[iu]n(?:l[ae]r)?", z)]
            fiil_ardi = ws[ws.index(y, k + 1) + 1:] if y in ws[k + 1:] else []
            bekletir = y.startswith(("bekle", "ertele", "dur")) or any(_KESINLESME_FIILI.fullmatch(z) or z.startswith(_BELLI_OLMA_KOKU)
                                                                       for z in ardi[i + 1:]) \
                or (any(z.startswith(_KOSUL_ARDI) for z in fiil_ardi)   # tur 40 (O2): "usta gelsin ona göre", "usta gelsin konuşuruz"
                    and not any(_bize_emir(z) for z in fiil_ardi[max(j for j, z in enumerate(fiil_ardi) if z.startswith(_KOSUL_ARDI)) + 1:])
                                                               # tur 41 (O4): "ona göre malzeme gönderin" emirdir, "montaj
                                                               # tur 42 (O4): emir koşulun ardındadır ("usta gelsin yarın konuşuruz")
                    and not any(_is_sorusu_konusu(fiil_ardi, p) for p in range(len(fiil_ardi))))   # gününü konuşuruz" başka işin konuşmasıdır
            if y.startswith("gel") and sonraki_fiil and sonraki_fiil[0].startswith(_GEL_ISI_FIILI) and not bekletir:
                continue                                       # tur 39 (O1): "müşteri gelsin anahtarı alsın", "usta gelsin montaja başlasın";
                                                               # tur 40 (O2): "müşteri gelsin konuşsun / kaporayı versin" koşuldur
            if i == 0 and _yonelme_kisi(x) and not any(z.startswith(_CATI_KOKLERI) for z in ws[:k]) \
                    and (k and ws[k - 1] == "icin" or any(
                        c in konular for c in [ws[p] for p in _yargidan_sonra(ws, max(0, k - 2), k)] + ardi[i + 1:i + 3]
                        + [ws[p] for p in _yargidan_sonra(ws, max(0, _zamansiz_bas(ws, k) - 2), _zamansiz_bas(ws, k))])):
                                                               # tur 42 (O8): "kapı rengi tamam yarın müşteriye sorarız"
                                                               # tur 41 (O1): "pazartesi günü müşteriye
                                                               # sorarız" zamandır, konu değil
                continue                                       # tur 39 (önceden var): "montaj günü için ekibe sorarız", "rengini müşteriye
                                                               # sorarız"; "çatıyı müşteriye sorun" koşuldur
            if _yalin_kisi(x) and y in ("desin", "desinler") and o in ("evet", "tamam", "olur", "ok", "okey", "peki"):
                return True                                    # tur 39 (önceden var): "müşteri evet desin"
            if o == "kolay" or y.startswith("kolay") or (not bekletir and (
                    any(c.startswith(_KOSUL_DISI_IS) and not re.fullmatch(r"\w+[dt][ae]n", c) and c not in zamanlar for c in cevre)
                    or (x.startswith(_KOSUL_ISCI) and y.startswith(("gel", "ugra")) and not s.startswith(_KOSUL_ISCI_BAKIS)))):
                continue                                       # tur 39 (O1): "usta kolay gelsin", "ekip pazartesi gelsin", "usta zemine
                                                               # bir baksın"; "usta gelsin baksın", "montajdan önce müşteri
                                                               # görsün", ardında kesinleşme olan istek ("montaj ekibi gelsin
                                                               # yarın kesinleşir") ve bekletme ("montaj ekibi beklesin") koşuldur
            if _yalin_kisi(x) and re.fullmatch(r"\w{2,}s[iu]n(?:l[ae]r)?", y) \
                    and (y.startswith(_KOSUL_FIILI_KOKU) or (y.startswith(("et", "ver", "at")) and o.startswith(_KOSUL_ADI_KOKU))) \
                    and not s.startswith(("diye", "isti", "diyor", "dedi", "der")):
                return True
            if i == 0 and _yonelme_kisi(x) and re.fullmatch(r"sor(?:un|unuz|ar\w*|al[iu]m|sun)|danis\w*", y):
                return True
    return False


def _gecmis_fiil(x: str) -> bool:
    """Geçmiş zamanlı bildirim mi ("gösterdik", "konuştuk", "yatırdı", "baktı"; tur 37)."""
    return bool(re.fullmatch(r"\w{2,}(?:[dt][iu](?:k|m|niz|nuz|ler|lar)?|m[iu]s(?:t[iu]r|[iu]m|[iu]z)?)", x)) \
        and x not in ("kendi", "simdi", "hadi", "haydi", "ustu", "altti")


def _katilma_vetosu(kalan: list[str]) -> bool:
    """Katılmanın ardında işi bekleten emir, edilgen istek ya da başkasına bırakma var mı (tur 37, önceden var): "bir daha konuşulsun",
    "ustaya gösterilsin", "kontrol edilsin", "kapora yatırılsın", "bize biraz zaman verin", "çizimi durdurun", "durun", "gerisi
    ortağın", "onay ortağımın", "teyit edilsin". Geçmiş zamanlı bildirim ("müşteriye gösterdik", "ortağım da gördü") değil."""
    gecmis = any(_gecmis_fiil(x) for x in kalan)
    if any(x.startswith(_KATILMA_KOSUL_KOKU) or _PARA_KOSULU.fullmatch(x) for x in kalan) \
            and any(re.fullmatch(r"\w{2,}s[iu]n(?:l[ae]r)?", x) for x in kalan):
        return True                                            # "ama kapora yatırılsın", "ödeme gelsin"; "kapora yarın gelir" değil;
                                                               # tur 38 (O4): "para gelsin başlayalım"
    if _kisi_kosulu(kalan):
        return True                                            # tur 38 (önceden var): "bence de olur müşteri gelsin / müşteriye sorun"
    if any((x.startswith(_FIYAT_KOKU) or x.startswith("teklif")) and any(
            re.fullmatch(r"(?:al|ogren)(?:[ae]l[iu]m|[ae]y[iu]m|s[iu]n|[iu]r\w*|[ae]c[ae][kg]\w*)", y) for y in kalan[k + 1:k + 3])
           for k, x in enumerate(kalan)):
        return True                                            # tur 38 (önceden var): "bence de olur önce fiyat alalım"
    for k, x in enumerate(kalan):
        s = kalan[k + 1] if k + 1 < len(kalan) else ""
        if (x.startswith(_KATILMA_VETO_FIILI) and not _gecmis_fiil(x) and not _BEKLEME_OLUMSUZ.fullmatch(x)) \
                or (x.startswith(_KATILMA_VETO_ADI) and not gecmis) \
                or x in ("dur", "durun", "durunuz", "bekleyin") or (re.fullmatch(r"sor(?:ul|al|sun|ac|ar|ma)\w*", x) and x != "sorun") \
                or (x == "kontrol" and not _gecmis_fiil(s)) or (x == "zaman" and s.startswith("ver")) \
                or (x == "teyit" and bool(re.fullmatch(r"ed(?:ilsin|elim|in|iniz)|etsin\w*", s))) \
                or (x == "karar" and bool(re.fullmatch(r"ver(?:elim|ecegiz|ecegim|iriz|irim|sin)\w*", s))):
            return True
    return False


def _katilma_istegi(w: str) -> bool:
    """Katılmanın ardındaki sözün sonu bir istek mi (tur 35, O3; tur 36): "olsun", "kalsın", "edelim", emir "alın / koyun / yapınız",
    edilgen istek "alınsın / büyütülsün". Bakma, danışma ve onay fiili ("bir bakın", "usta baksın", "ortağım onaylasın") istek değildir;
    "dersiniz", "misiniz", "yarın", "için" emir değildir."""
    if w in _KATILMA_ISTEK_SONU:
        return True
    if re.fullmatch(r"\w+[ae]l[iu]m|\w+[ae]bilirsiniz", w) and not w.startswith(
            ("konus", "gorus", "bekle", "dusun", "bak", "gor", "sor", "danis", "karar", "ertele", "dur", "sabr", "incele", "degerlendir",
             "kontrol", "goster", "tartis", "netles", "kesinles", "dondur", "olalim", "emin")):   # tur 38 (O4): "emin olalım",
                                                               # "donduralım", "netleştirelim" istek değil
        return True                                            # tur 37 (O2): "hemen başlayalım", "onaylayalım", "siparişi verelim",
                                                               # "gönderebilirsiniz"; "konuşalım", "düşünelim" değil
    if _INCELEME_FIILI.fullmatch(w) or w.startswith(("onay", "karar", "gor", "sor", "danis", "dusun")) or w in _KATILMA_EMIR_DISI:
        return False
    return bool(re.fullmatch(r"\w{2,}(?<!s)[iu]n(?:[iu]z)?|\w{2,}[ln]s[iu]n", w))


def _devir_ardi_disi(ham: list[str], k: int) -> bool:
    """Devir sözünden sonra şartlı bir yan cümle çatı dışı işi anıyor mu (tur 30): "fark etmez ne zaman gelirse", "fark etmez hangi gün
    olursa". Şartsız ardıl söz ("fark etmez, yarın konuşuruz") devri işe bağlamaz (tur 32)."""
    ardi = ham[k + 2:]
    return any(_DEVIR_SART.fullmatch(x) for x in ardi) and any(_devir_disi(x) for x in ardi)


# tur 36 (önceden var): işin sahibine incelemeyi bırakan fiil ("usta baksın", "ekip görsün", "usta incelesin", "ekip kontrol etsin")
_INCELEME_FIILI = re.compile(r"(?:bak|incele|degerlendir|danis|dusun)\w*|gor(?:sun|ecek|eceg|elim|ur|meli)\w*|kontrol\w*"
                             r"|sor(?:sun|acak|acag|alim|ar|du|ul)\w*|goster(?:il|s|ec|el)\w*")   # tur 37: "sorulsun", "gösterilsin"
_KATILMA_DOLGU = {"de", "da", "cok", "gayet", "daha", "en", "bayagi", "gercekten", "cidden"}
_KATILMA_ISTEK_SONU = {"olsun", "olmasin", "olsa", "yapin", "yapiniz", "yapilsin", "edelim", "edin", "ediniz", "edilsin", "gelsin", "koyun",
                       "konsun", "cizin", "cizilsin", "eklensin", "ekleyin", "kalsin"}   # tur 35 (O3): "ama kapı beyaz olsun", "ancak acele edelim"
_KATILMA_ACIK = {"bir", "an", "once", "hizli", "acil", "acele", "hemen", "lutfen", "tesekkurler", "tesekkur", "ederim", "ederiz",
                 "sagolun", "sagol", "kolay", "gelsin", "iyi", "calismalar", "hayirli", "isler", "teyit", "ediyorum", "ediyoruz",
                 "kesinlesti", "degisiklik", "yok", "istemiyoruz", "istemiyorum", "degismez", "tamam", "kesin", "onayliyorum", "onayliyoruz",
                 "bu", "haliyle", "aynen", "boyle", "sorun", "problem", "sikinti",   # tur 35 (O3): "değişiklik yok", "teyit ediyorum", "ama teşekkürler"
                 "lazim", "gerek", "secim", "karar", "tercih", "bilginize", "bilgilerinize", "bilgi", "icin"}   # tur 36: "ama acele lazım",
                                                               # "doğru seçim", "bilginize"
_KATILMA_KAPANIS = {"tesekkurler", "tesekkur", "ederim", "ederiz", "sagolun", "sagol", "lutfen", "kolay", "gelsin", "iyi", "calismalar",
                    "hayirli", "isler", "rica"}
_KATILMA_EMIR_DISI = {"yarin", "bugun", "icin", "butun", "dun", "gun", "kesin", "sabahin", "aksamin", "ayin", "yilin", "evin", "isin",
                      "hepsinin", "birlikte", "yazin", "kisin"}   # tur 37: "ama yazın" mevsimdir
_GORUS_DEGERI = {"super", "guzel", "uygun", "mantikli", "iyi", "harika", "dogru", "olmus", "hos", "sahane", "mukemmel", "yerinde",
                 "isabetli", "guzeldi", "iyisi", "mantiklisi", "uygunu", "guzeli", "dogrusu", "isabet", "sik", "gosterisli", "zarif"}
# tur 33 (O4): "bence de olur", "bence de tamam", "bizce de öyle" bayinin katılmasıdır, tahmin değil
# tur 44 (Y1, O1): tahmin ya da dilek sözüyle ("inşallah", "gibi", "herhalde") gelen değerlendirme seçimi kesinleştirmez
_DEGER_TAHMINI = {"insallah", "inshallah", "gibi", "herhalde", "heralde", "sanirim", "saniyorum", "galiba", "muhtemelen", "umarim",
                  "umariz", "sanki"}
_DEGER_SOZU = {"sorun", "problem", "sikinti", "mesele", "dert", "onemli", "uygun", "uygundur", "guzel", "guzeldir", "iyi", "iyidir",
               "tamam", "tamamdir", "begenir", "begenecek", "begenecektir", "begenirler", "itiraz", "razi", "kabul"} | _GORUS_DEGERI
                                                               # tur 45 (Y1, önceden var): "hoş / süper / daha iyi / en iyisi bu gibi"
_DEGER_DOLGU = {"degil", "degildir", "yok", "yoktur", "hic", "pek", "cok", "gorunuyor", "gozukuyor", "duruyor", "musteri", "musteriye",
                "musterimiz", "musterinin", "icin", "bizim", "benim", "bize", "bana", "fiyat", "farki", "de", "da", "ki", "ya", "bir", "sey",
                "etmez", "eder", "ederler", "etmezler", "simdilik", "zaten", "artik", "daha", "en", "bu", "su", "secim", "secimi",
                "olur", "olmaz", "cikmaz", "olacaktir"}   # tur 45: "olur / olacak" dilek kipiyle `_deger_dilegi`
_DILEK_TAHMINI = {"insallah", "inshallah", "umarim", "umariz"}
_RIZA_DEGERI = {"tamam", "tamamdir", "razi", "kabul", "begenir", "begenecek", "begenecektir", "begenirler", "uygun", "uygundur"}
_OTEKI_SOZU = {"o", "bu", "su", "oteki", "otekisi", "obur", "oburu", "digeri", "ilki", "birincisi", "ikincisi", "ucuncusu",
               "dorduncusu", "sonuncusu"}   # tur 46 (Y2): sıra sözünün "-si" biçimi öteki çatıyı anar
_DILEK_YUKLEMI = {"olsun", "olsn", "olacak", "olcak", "olacaktir", "olur"}


def _gibi_karsilastirma(ham: list[str], k: int) -> bool:
    """`ham[k]` ("gibi") karşılaştırma mı (tur 45, O1): önündeki söz çatı, kod, sayı, etiket ya da "-ki / -DIğI" ile kurulmuş ad ("kırma
    gibi güzel bir çatı yok", "eskizdeki gibi", "dediğiniz gibi"); "daha iyi gibi", "güzel olmuş gibi" tahmindir."""
    o = ham[k - 1] if k else ""
    return bool(o) and (o[:1].isdigit() or len(o) == 1 or o.startswith(("cati", "pa") + _CATI_AD_KOKU)
                        or bool(re.fullmatch(r"\w+(?:ki|[dt][iu]g[iu]\w*)", o)))


def _deger_dilegi(ham: list[str]) -> bool:
    """Değerlendirme dilek kipiyle mi kurulmuş (tur 45, O1): tahmin sözü yalnız "inşallah / umarım" ve her değer sözünün ardında, araya
    olumsuz girmeden, "olsun / olacak / olur" var ("inşallah güzel olacak", "güzel olsun inşallah", "tamam olsun inşallah"). "sorun değil
    inşallah", "sorun olmaz inşallah", "müşteri beğenir inşallah", "güzel olur herhalde" değil."""
    tahmin = [w for k, w in enumerate(ham) if w in _DEGER_TAHMINI and not (w == "gibi" and _gibi_karsilastirma(ham, k))]
    if not tahmin or any(w not in _DILEK_TAHMINI for w in tahmin):
        return False
    deger = [k for k, w in enumerate(ham) if w in _DEGER_SOZU]
    if any(ham[k] in _RIZA_DEGERI and any(x.startswith(_KENDI_KISI) for x in ham[:k]) for k in deger):
        return False                                           # tur 46 (Y4): "inşallah müşteri tamam olur" kişinin rızasının tahminidir
    if any(w in ("mu", "mi", "acaba", "bakalim") for w in ham):
        return False                                           # tur 46 (önceden var): "güzel olur mu inşallah", "bakalım ne olacak"
    return bool(deger) and all(any(x in _DILEK_YUKLEMI for x in ham[k + 1:k + 4])
                               and not any(x in ("degil", "degildir", "yok", "yoktur", "olmaz", "cikmaz") for x in ham[k + 1:k + 4])
                               for k in deger)
_KATILMA_SOZU = {"olur", "tamam", "oyle", "boyle", "ayni", "katiliyorum", "katiliyoruz", "uygundur", "iyidir", "dogrudur"}   # tur 31 (O3): "bence süper", "bence de mantıklı" seçime görüştür, tahmin değil


_FIYAT_SIFATI = {"genel", "net", "son", "guncel", "kdv", "yaklasik", "tahmini", "ortalama", "toplam", "toplamda"}


def _fiyatin_sahibi(ws: list[str], n: int) -> bool:
    """Fiyat sözünün (`ws[n]`) sahibi evin bir iş kalemi mi (tur 32, O5; tur 33, Y1: yalnız iş kalemi): "vinç fiyatı", "kurulum toplam
    fiyatı", "tesisatı ücreti". Geriye fiyat sözü ve fiyat sıfatı ("toplam", "KDV dahil") atlanır. "bu modelin", "seçeneğin", "ev",
    "en iyi", "müşteriye", "güncel", "fark" ve bilinmeyen söz sahip değildir: fiyat çatınındır. Tur 36 (Y2): fiyat sözünün kendi "-(y)le"
    eki ve ardındaki "dahil / hariç" ("nakliye ücretiyle", "nakliye fiyatı da dahil") fiyatı çatıya bağlar; "ve" ile ayrılan fiyatın
    ("montajı ve fiyatı konuşuruz") sahibi yoktur. Tur 37 (O3): ardından "ne kadar"dan önce başka bir iş gelirse ("montaj ücretiyle
    birlikte nakliye", "montaj ücreti hariç nakliye") tutar o işindir; fiyatın sahibi geriye doğru aranır."""
    ardi = [x for x in ws[n + 1:n + 3] if x not in ("de", "da")]
    sonraki_is = False
    for k in range(n + 1, len(ws)):
        if ws[k] in _FIYAT_SORU_SOZU:
            break
        if _tutarin_isi(ws[k]) and not _katilan_is(ws, k):
            sonraki_is = True                                  # tur 38 (Y2): "nakliye ücreti dahil teslim / montaj dahil ne kadar?"
            break                                              # çatınındır
    if not sonraki_is and (_ile_eki(ws[n]) or (ardi[:1] and ardi[0] in ("dahil", "haric", "harici"))):
        return False
    sayi = 0
    for j in range(n - 1, -1, -1):
        o = ws[j]
        if o in _FIYAT_SORU_SOZU:
            continue                                           # tur 37: "vinç kaç para?", "kurulum ile nakliye ne kadar tutar?" işin;
        sayi += 1                                              # "bakalım kaç para?", "teslim kaç gün ne kadar tutar?" çatının
        if sayi > 3:
            break
        if o in ("dahil", "haric", "harici", "ile", "birlikte", "beraber", "olmadan", "ve", "veya") or re.fullmatch(r"\w+(?:l[iu]|s[iu]z)", o) \
                or _ile_eki(o) or (o.startswith("teslim") and not o.startswith("teslimat")):
            return False                                       # tur 34: "nakliye dahil fiyat", "kurulumlu fiyat" çatının fiyatıdır;
                                                               # tur 39 (Y2): "teslim fiyatı", "teslimdeki fiyat" de ("teslimat ücreti" değil)
        if _is_kalemi(o) or _yer_koku(o) or (_konu_adi(o) and not o.startswith(_FIYAT_KOKU)):
            return True
        if not (o.startswith(_FIYAT_KOKU + ("para", "tutar", "maliyet")) or o in _FIYAT_SIFATI):
            return False
    return False


def _baska_modeli(ws: list[str], n: int) -> bool:
    """`ws[n]` ("model…") çatı dışı bir şeyin modeli mi (tur 31, O5): "klozet modelini", "kombi modeli"; "çatı modeli", "modeli", "2
    modeli", "son modeli" (tur 32, O8) ve bilinmeyen sözün modeli (tur 33) değil."""
    o = ws[n - 1] if n else ""
    return ws[n].startswith("model") and bool(o) and (_secim_tamlayani(o) or bool(_yer_koku(o)) or _konu_adi(o))
                                                               # tur 33: yalnız evin iş kalemi ya da yeri ("klozet modeli", "kapı
                                                               # modeli"); "müşteri söyledi model", "ev modeli", "prefabrik modeli" değil


def _aktarilan_soz(x: str) -> bool:
    """"siz seçin demiştiniz", "sen seç dedin", "siz seçin dedi müşteri": devir aktarılan sözdür (tur 32). Bayinin kendi sözü ("siz seçin
    dedim", "dedik", "demiştim", "dediğimiz") devirdir (tur 33, Y2)."""
    return bool(re.fullmatch(r"de(?:di|mis|dig)\w*", x)) and not re.fullmatch(
        r"de(?:di[mk](?!ler|lar)|diyd[iu][mk]|mist[iu][mk](?!ler|lar)|mis[iu][mz]|dig[iu]m)\w*", x)


def _devir_disi(w: str) -> bool:
    """"Fark etmez" ve "size bırakıyorum"u çatı dışı bir şeye bağlayan söz (tur 30, Y1; kara liste): "gerisini size bırakıyorum", "fark
    etmez ne zaman gelirse", "hangi gün gelirse fark etmez", "nakit ya da kart fark etmez". "fark etmez ya", "bence fark etmez", "müşteri
    için fark etmez" seçimin devridir."""
    return (w.startswith(_DEVIR_DISI_KOKU) and not w.startswith("kombinas")) or w in _DEVIR_DISI


def _ucret_ardi(ham: list[str], k: int) -> bool:
    """"değişiklik ücreti", "değişiklik için ücret": değişmenin ücreti sorulur, değişme olasılığı değil (tur 28, O6). Tur 29 (O8): "sonra
    değiştirmek isterse ücret olabilir mi?" değişme olasılığıdır."""
    a = ham[k + 1:k + 2] + (ham[k + 2:k + 3] if ham[k + 1:k + 2] == ["icin"] else [])
    return bool(a) and a[-1].startswith(("ucret", "fiyat", "masraf", "bedel", "para", "zam"))


_BASKA_IS_YUKLEMI = re.compile(r"\w{2,}(?:[dt][iu](?:k|m|n|niz|nuz|ler|lar)?|m[iu]s(?:t[iu]\w*|lar)?|[iu]yor\w*|[iu]n|[iu]n[iu]z"
                               r"|y[iu]n|y[iu]n[iu]z|s[iu]n(?:l[ae]r)?|[ae]l[iu]m|y[ae]l[iu]m|[ae]c[ae](?:k\w*|g[iu]\w*)"
                               r"|[aeiu]r(?:[iu]z|s[iu]n[iu]z|l[ae]r)?)|hazir|var|belli|lazim|gerek")
_SECIM_FIILI_KOKU = ("sec", "al", "yap", "ciz", "gec", "kal", "devam", "tercih", "karar")
_DEGERLENDIRME = re.compile(r"(?:dusun|begen|incele|degerlendir|hos|bayil|karis|tart|gozuk|gorun|yakis|uyum|uydu|tutul|guzel|uygun"
                            r"|mantik|ucuz|pahali|hesapli|mutlu|memnun|makul)\w*|bak(?:t|iy|ar|al|mis)\w*|sin(?:d|mis|iyor)\w*"
                            r"|gor(?:d|uy|ur|mu|me)\w*|sev(?:d|iy|er|mis|in)\w*|iyi|sik|sade|sivri|super|harika|zarif|sahane|mukemmel")
_BASKA_IS_ADI = ("teklif", "fiyat", "sozlesme", "odeme", "kapora", "fatura", "siparis", "plan", "mesaj", "belge", "evrak", "ruhsat", "proje",
                 "arsa", "zemin", "temel", "nakliye", "montaj", "liste", "form", "taksit", "para", "avans", "havale", "banka", "kredi",
                 "tapu", "izin", "izn", "kargo", "sevk", "teslim", "arazi", "malzeme", "arac", "elektrik", "elektrig", "onay", "tarih",
                 "kesif", "nakit", "pesin", "senet", "vinc", "beton", "imza", "noter", "dekont", "adres", "konum")
_BASKA_IS_YALIN = {"suyu", "yer", "yeri", "yerini", "yere", "cek", "ceki", "yol", "yolu"}   # "su" yalnız ardında yüklemle ("su bağlandı")
_SECENEK_IZI = ("cati", "evin", "kendi", "numara", "model", "secenek", "alternatif", "gorsel", "resim", "foto", "cizim", "tasarim", "ornek",
                "diger", "obur", "otek", "birinci", "ikinci", "ucuncu", "sonuncu", "ilk", "kirma", "besik", "cumba", "kalkan", "resm")
_SECENEK_ANISI = {"bu", "bunu", "buna", "bunun", "bunlar", "bunlari", "bunlarin", "sunu", "suna", "sunun", "sunlar", "sunlari", "onu", "ona",
                  "onun", "onlar", "onlari", "farkli", "baska", "olan", "olani", "olanini", "olanina", "hangisi", "ikisi", "ikisini",
                  "ikisinden"}
_BU_ZAMAN_ARDI = ("hafta", "gun", "aksam", "sabah", "ogle", "gece", "sene", "yil", "sefer", "konu", "arada", "aralar", "donem", "sezon",
                  "ay", "saat", "is")                          # "bu hafta", "bu işi" seçeneği anmaz
_Y5_EDAT = {"icin", "gibi", "kadar", "gore", "diye", "ile", "beraber", "birlikte", "acisindan", "bakimindan", "adina", "dolayi"}
_SAYI_BIRIMI = ("bin", "tl", "lira", "milyon", "gun", "hafta", "ay", "saat", "metre", "kisi", "adet", "taksit", "tane", "yil", "sene")
_KARARSIZ_DOLGU = {"valla", "vallahi", "gerci", "aslinda", "acikcasi", "acikcasi", "yalniz", "tabi", "tabii", "hos", "hatta", "zaten",
                   "bizce", "bence", "cidden", "yine", "bana", "bize", "gore", "eh", "aa", "ha", "ama", "fakat", "ancak", "lakin", "bi",
                   "bir", "simdi", "yani", "hani", "sanki", "belki", "galiba", "herhalde", "iste", "artik", "hem", "gercekten", "dogrusu",
                   "sahsen", "kesin", "bile", "ise", "ayrica", "bide", "ben", "biz", "sen", "siz", "o", "bu", "benim", "bizim",
                   "sizin", "icin", "de", "da", "ve", "ki", "lutfen", "insallah", "tamam", "tamamdir", "peki", "ok", "okey", "evet", "ciddi",
                   "onu", "bunu", "sunu", "onlari", "bunlari", "sunlari", "hepsini", "ikisini", "hepsi", "ikisi", "sag", "cok"}


def _y5_isareti(ws: list[str], n: int) -> bool:
    """`ws[n]` seçimin işareti mi (tur 50, G-Y5): rakam, harf, kod ya da "devam / tercih / karar". Başka işin tutarı, süresi ya da sırası
    ("kapora 20 bin", "montaj 3 günde biter") değil."""
    w = ws[n]
    if w[:1].isdigit():
        return not ((n and ws[n - 1].startswith(_BASKA_IS_ADI)) or (n + 1 < len(ws) and ws[n + 1].startswith(_SAYI_BIRIMI)))
    return len(w) == 1 or w in ("devam", "tercih") or bool(re.fullmatch(r"karar(?:[iu]\w*)?|pa(?:\d{2}\w{0,4})?|c\d{4}\w{0,4}", w))


def _baska_is_bildirimi(ws: list[str] | tuple) -> bool:
    """Söz dizisi başka bir işin bildirimi mi (tur 49–50, G-Y5): başka işin adı ("kaporayı aldık", "ödemeyi yaptık", "kapora yatacak",
    "nakliye bizden", "kapora 20 bin", "müşteri yeri gördü"), kişinin işi ("müşteriyle görüştük", "müşteri yarın imzalar") ya da adsız
    bildirim ("betonu döktük"). Seçeneği anan ("bu daha uygun", "müşteri bunu istiyor", "eşi farklı istiyor", "resmini gördüm"), kıyaslayan
    ("iki teklifi kıyasladı") ya da başka işin adı olmadan değerlendiren ("bu çok güzel olmuş", "müşteri de beğendi", "aklı karışmış",
    "düşündük taşındık") söz, dolgu ("valla", "çok sağ olun"), seçim ("2'yi seçtik", "2 ile devam") değil."""
    ws = [w for w in ws if w not in _HITAP_SOZU and w not in ("de", "da", "ve", "ki")]
    isaret = [n for n in range(len(ws)) if _y5_isareti(ws, n)]
    if isaret:
        n = isaret[-1] + 1
        while n < len(ws) and ws[n] in _YUKLEM_SOZU:
            n += 1
        ws = ws[n:]                                            # "2 olsun ve teklifi de gönderin": seçimden sonrası
    if len(ws) < 2 or ws[-1] in _KARARSIZ_DOLGU or ws[-1] in _SELAM_SOZU or ws[-1] in _Y5_EDAT:
        return False
    son = ws[-1]
    ad = {n for n, w in enumerate(ws) if w.startswith(_BASKA_IS_ADI) or w in _BASKA_IS_YALIN
          or (w == "su" and n + 1 < len(ws) and _BASKA_IS_YUKLEMI.fullmatch(ws[n + 1]) and not _DEGERLENDIRME.fullmatch(ws[n + 1]))}
    kisi = {n for n, w in enumerate(ws) if _kisi_sozu(w) or w in _AKRABA or w in _KISI_ADI}
    if any((w in _SECENEK_ANISI and not (w == "bu" and n + 1 < len(ws) and ws[n + 1].startswith(_BU_ZAMAN_ARDI)))
           or w in _OTEKI_SOZU - {"o", "bu", "su"} or w.startswith(("kiyas", "karsilastir"))
           or (w.startswith(_SECENEK_IZI) and not ({n - 1, n + 1} & (ad | kisi)))
           for n, w in enumerate(ws)):
        return False                                           # tur 50 (G-Y5): "bu daha uygun", "müşteri bunu istiyor", "sivri olanı"
    if not ad and (any(w in ("daha", "en") or _DEGERLENDIRME.fullmatch(w) for w in ws) or son in _YUKLEM_SOZU
                   or (son.startswith(_SECIM_FIILI_KOKU) and not re.fullmatch(r"(?:yap|al|sec|ciz)[iu]l\w*|alin\w*", son))):
        return False                                           # "müşteri de beğendi / baktı", "hepsi güzel olmuş", "Allah razı olsun";
                                                               # "müşteri teklifi gördü", "fiyata baktık" değil
    if ad:
        return True                                            # tur 50 (G-Y5): "kaporayı aldık", "ödeme nakit olacak", "nakliye bizden"
    if not _BASKA_IS_YUKLEMI.fullmatch(son):
        return False                                           # "müşteri mutlu"
    return bool(kisi) or any(w not in _KARARSIZ_DOLGU and w not in _SELAM_SOZU for w in ws[:-1])


def _y5_onu(on: list[str] | tuple, onceki: list[str] | tuple | None) -> list[str] | tuple:
    """"o / şu da güzel"in önündeki cümle: parçada hitaptan başka söz yoksa önceki parça (tur 49, G-Y5)."""
    return on if any(w not in _HITAP_SOZU and w not in ("de", "da", "ve", "ki") for w in on) else (onceki or ())


def _kararsizlik_var(ham: list[str], soru: bool = False, ardi: list[str] | tuple = (), onceki: list[str] | tuple | None = None) -> bool:
    """Cümlede seçimin kararsızlık sözü var mı (tur 14, Yüksek-1; tur 15, O-5; `_KARARSIZLIK_KOKU`). Soru cümlesinde (`soru`) "şimdilik"
    ve "geçici" sayılmaz ("şimdilik ne yapmamız gerekiyor?")."""
    if _musteri_ertelemesi(ham, ardi):
        return True                                            # tur 20 (O6): "müşteri bakacak"
    if any(w in _TAHMIN_SOZU for w in ham) and all(
            w in _TAHMIN_SOZU or w in _YUKLEM_SOZU or w[:1].isdigit() or len(w) == 1 or w.startswith(("cati",) + _CATI_AD_KOKU)
            or w in _HITAP_SOZU or w in ("bu", "o", "su", "ya", "de", "da", "ki", "yani", "numara", "numarali", "nolu", "evin", "kendi")
            for w in ham):
        return True                                            # tur 28: "2 olsun herhalde", "galiba 1 olsun" tahmindir; "sanırım teklif
                                                               # yarın gelir" değil
    if not any((_konu_adi(x) and not x.startswith(_CATI_PARCASI)) or _yer_koku(x) for x in ham) and (   # tur 37: "saçağın nerede"
            ((devir := [k for k, (a, b) in enumerate(zip(ham, ham[1:] + [""]))
                        if (a == "fark" and b.startswith(("etmez", "etmiyor"))) or a == "farketmez"
                        or (a in ("secim", "secimi", "tercih", "tercihi", "takdir", "karar", "karari")
                            and b in ("sizde", "sizin", "sende", "senin", "sizindir"))   # tur 34: "seçim sizde"
                        or (a in ("size", "sana", "sizlere")
                            and b.startswith(("birak", "kalmis", "kalsin", "kaldi", "kaliyor", "kalir", "kalacak")))
                        or (a in ("siz", "sen") and (b in ("sec", "secin", "seciniz", "secersiniz", "secebilirsiniz", "belirleyin")
                                                     or (b == "karar" and not re.fullmatch(r"\w+(?:d[iu]|m[iu]s)\w*",
                                                                                           (ham[k + 2:k + 3] or [""])[0])))
                            and not any(_aktarilan_soz(x) for x in ham[k + 2:k + 4]))])
             and any(not (_devir_nesnesi_disi(ham, k) or _devir_ardi_disi(ham, k)) for k in devir))
            or any(a == "belki" and ((b[:1].isdigit() and not _birimli(hb, k + 1)) or (len(b) == 1 and not b.isdigit())
                                     or b.startswith(("cati", "digeri", "digerin", "digerler", "obur", "otek", "sonra") + _CATI_AD_KOKU)
                                     or (b == "diger" and (hb[k + 2:k + 3] in ([], ["de"], ["da"], ["olur"], ["olsun"])
                                                           or (hb[k + 2:k + 3] or [""])[0].startswith(("cati", "secenek", "model"))
                                                           or (hb[k + 2:k + 3] == ["plan"] and hb[k + 3:k + 4] in ([], ["de"], ["da"], ["olur"], ["olsun"])))))
                   for hb in ([x for k, x in enumerate(ham) if not (x in ("de", "da") and ham[k - 1:k] == ["belki"])],)
                   for k, (a, b) in enumerate(zip(hb, hb[1:]))) or ham[-1:] == ["belki"]):
        return True                                            # tur 28: "1 olsun, fark etmez", "size bırakıyorum", "2 olsun belki 3"
                                                               # seçimi bize bırakır ya da öteki çatıyı anar; "renk fark etmez" değil.
                                                               # Tur 30 (Y1): kara liste; "fark etmez ya", "bence fark etmez", "müşteri
                                                               # için fark etmez", "belki diğeri", "2 olsun, belki", "belki de 1" de.
                                                               # Tur 31: "çatı modeli fark etmez", "modelini siz seçin", "size kalmış";
                                                               # önündeki çatı dışı ad ("sabah ya da akşam", "ekibi") devri o işe bağlar
                                                               # Tur 32 (Y1): devrin nesnesi kara listede değilse kararsız ("çatı tipi
                                                               # fark etmez", "tercihini size bırakıyorum"); "siz seçin demiştiniz",
                                                               # "size kalan kısım" devir değil; "belki diğer çatı" öteki çatı
    konusuz = not any(_konu_adi(x) or _yer_koku(x) for x in ham)
    if konusuz and (any((a in _YUKLEM_SOZU or a in ("tamam", "olur")) and b == "gibi" for a, b in zip(ham, ham[1:]))
                    or any(a == "gibi" and b.startswith("dusun") for a, b in zip(ham, ham[1:]))):
        return True                                            # tur 30 (önceden var): "1 olsun gibi", "Ç8801 olsun gibi düşünüyoruz";
                                                               # "pencereler aynı kalsın gibi" değil
    if any(w in _DEGER_TAHMINI and not (w == "gibi" and _gibi_karsilastirma(ham, k)) for k, w in enumerate(ham)) \
            and any(w in _DEGER_SOZU for w in ham) and not _deger_dilegi(ham) and all(
            w in _DEGER_TAHMINI or w in _DEGER_SOZU or w in _DEGER_DOLGU or w in _YUKLEM_SOZU or w[:1].isdigit() or len(w) == 1
            or w.startswith(("cati",) + _CATI_AD_KOKU) or w in _HITAP_SOZU or w in ("numara", "numarali", "nolu", "evin", "kendi")
            or w in _SECIM_DOLGU or w.startswith(_SECIM_KOKU) or re.fullmatch(r"pa(?:\d{2}\w{0,4})?|c\d{4}\w{0,4}", w)
            or (w in _CATI_EKLERI and ham[k - 1:k] and ham[k - 1][:1].isdigit())
            or w in ("mu", "mi", "acaba", "bakalim", "ne") or re.fullmatch(r"\w+[dt][ae]ki", w)
            for k, w in enumerate(ham)):
        return True                                            # tur 44 (Y1, O1, önceden var): "1 olsun, sorun değil inşallah / gibi", "sorun
                                                               # yok inşallah", "uygun gibi", "tamam inşallah", "müşteri de beğenir
                                                               # inşallah" tahmindir; "bence sorun değil" görüştür, "hayırlı olsun
                                                               # inşallah" değil. Tur 45 (Y1): "daha iyi / süper / en iyisi bu gibi",
                                                               # "iyi olur herhalde"; (O1) "inşallah güzel olacak", "güzel olsun
                                                               # inşallah" dilektir, "kırma gibi güzel bir çatı yok" karşılaştırmadır.
                                                               # Tur 46 (Y1, önceden var): seçim cümlesinin sözüyle ("birinci / plan /
                                                               # çizim / bu model daha iyi gibi") ya da kodla ("Ç8801 olsun daha iyi gibi")
    if konusuz and (any(a in _OTEKI_SOZU and b in ("de", "da")
                        and (c.startswith(("olur", "olabilir"))
                             or (a != "bu" and (c in _GORUS_DEGERI or c in ("sorun", "problem", "tamam", "tamamdir", "fena"))
                                 and (a not in ("o", "su") or not _baska_is_bildirimi(_y5_onu(ham[:k], onceki)))))
                        for k, (a, b, c) in enumerate(zip(ham, ham[1:], ham[2:])))
                    or any(a in _OTEKI_SOZU and a not in ("o", "bu", "su") and b == "gibi" for a, b in zip(ham, ham[1:]))):
        return True                                            # tur 30 (önceden var): "2 olsun, o da olur" öteki çatıyı da kabul eder;
                                                               # tur 46 (Y2, önceden var): "ikincisi / sonuncusu de olur", "öteki de sorun
                                                               # değil", "ikincisi de güzel", "ikincisi gibi güzel"; "K olsun, bu da
                                                               # güzel" seçimin övgüsüdür. Tur 47 (Y5, önceden var): "o / şu da güzel"
                                                               # öteki çatı da olabilir, sorulur. Tur 48–49 (G-Y5): başka işin
                                                               # bildiriminin ardında değil ("müşteri de onayladı, o da tamam", "teklif
                                                               # geldi o da uygun"); "valla / gerçi o da güzel", "2'yi alalım, o da
                                                               # güzel" sorulur
    if konusuz and any(a in _ZAMIR_DE and b in ("de", "da") and (c.startswith(("ciz", "hazirla", "gonder", "yolla", "ilet", "yap"))
                                                                  or c in _BITISIK_AT) for a, b, c in zip(ham, ham[1:], ham[2:])):
        return True                                            # tur 31 (Y4, önceden var): "1 olsun, onu da çizin" öteki çatıyı da ister
    bildirim = [k for k, w in enumerate(ham) if (_SECIM_BILDIRIMI.fullmatch(w) or _SOZ_BILDIRIMI.fullmatch(w))
                and not (w == "kabul" and not _GECMIS_ETTI.fullmatch((ham[k + 1:k + 2] or [""])[0]))]   # tur 34 (Y3): "kabul etmez"
    for t, w in enumerate(ham):
        if bildirim and (w in _TAHMIN_SOZU or w in ("bence", "bizce")):
            ardi = [x for x in ham[t + 1:] if x not in ("de", "da", "cok", "gayet", "daha", "en", "bayagi", "gercekten", "cidden")]
            engel = _katilma_engeli(ham[t + 1:])
            katilma = not engel and w in ("bence", "bizce") and (
                (not ardi and ham[t + 1:t + 2] in (["de"], ["da"]) and min(bildirim) < t)
                or (ardi[:1] and ardi[0] in _KATILMA_SOZU) or ardi[:2] in (["sorun", "yok"], ["problem", "yok"], ["sikinti", "yok"])
                or any(a in _GORUS_DEGERI and (b.startswith("karar") or _SECIM_BILDIRIMI.fullmatch(b))
                       for a, b in zip(ardi, ardi[1:])))
            if katilma or (not engel and ardi[:1] and ardi[0] in _GORUS_DEGERI) or (min(bildirim) < t and any(
                    x.startswith(("teklif",) + _BITISIK_SUREC_KONU) for x in ardi)
                    and not (engel and (any(_INCELEME_FIILI.fullmatch(x) for x in ardi) or _katilma_vetosu(ardi)))):
                continue                                       # tur 31 (O3): "müşteri onayladı bence süper", "müşteri istedi sanırım
                                                               # teklif yarın gelir" seçimi bekletmez; tur 36 (önceden var): "ama bir
                                                               # de usta baksın" seçimi incelemeye bırakır
            return True                                        # tur 30 (önceden var): "müşteri istedi galiba", "müşteri istedi bence";
                                                               # tur 32 (Y2): "bence müşteri de onayladı", "müşteri bence bunu seçti"
    cati = any(x.startswith("cati") for x in ham)
    konulu = any(_konu_adi(x) for x in ham) and not any(x.startswith(("cati",) + _CATI_AD_KOKU) for x in ham)
    if not konulu and not any(_yer_koku(x) for x in ham) and any(
            (re.fullmatch(r"degis\w*[ae]bil\w*", x) or ("belki" in ham and x.startswith("degis") and not _OLUMSUZ_FIIL.fullmatch(x))
             or (x.startswith("degis") and any(_degis_olasiligi(ham, m) and not any(
                 _konu_adi(a) for a in ham[k + 1:m]) and not _ucret_ardi(ham, k)
                 for m in range(k + 1, min(len(ham), k + 4)))))   # tur 28 (O6): "değişiklik ücreti olabilir mi?"   # tur 25: "müşteri sonra değiştirmek isteyebilir"; tur 26 (O1):
                                                               # "değiştirip gönderebilir misiniz?" istektir
            and _degisenin_oznesi(ham, k) for k, x in enumerate(ham)):
        return True                                            # tur 23 (O9): "karar verildi ama değişebilir", "2 olsun, belki değişir";
                                                               # tur 24 (O2): "tarih değişebilir" değil
    for i, w in enumerate(ham):
        j = i - 1
        while j > 0 and ham[j] in _KARARSIZLIK_ARASI:
            j -= 1                                             # "pencere renginde karar veremedik", "iç kapıda hâlâ emin değiliz"
        if not cati and j >= 0 and (ham[j].endswith(("de", "da", "te", "ta")) or ham[j] in ("konusunda", "hakkinda", "icin")) \
                and any(_yer_koku(x) for x in ham[max(0, j - 2):j + 1]):
            continue                                           # "iç kapı modelinde kararsızız": o konunun kararsızlığı; tur 16 (O-D):
                                                               # "mutfak tamam ama kararsızız" seçimin kararsızlığıdır
        sonraki = ham[i + 1] if i + 1 < len(ham) else ""
        dolayli = soru and konulu and _konulu_soru_sozu(ham, i)    # tur 23 (O1), tur 24 (Y1): "teslim ne zaman olur bilmiyoruz" bilgi
                                                                   # sorusudur; "karar veremedik teslim ne zaman?" değil; tur 25 (Y1)
        if w.startswith(_KARARSIZLIK_KOKU) and not sonraki.startswith(("yok", "degil")) \
                and not (dolayli and w.startswith(("bilmiyor", "bilemiy", "bilemed"))):
            return True
        sonraki2 = ham[i + 2] if i + 2 < len(ham) else ""
        if not soru and ((w == "simdilik" and _simdilik_secimde(ham, i))
                         or (w.startswith("gecici") and (
                             (i == 0 and (w != "gecici" or _birimsiz_sayi(ham, i + 1) or sonraki.startswith(("cati", "bu", "boyle", "oyle", "secene"))))
                             or sonraki in ("", "olsun", "kalsin") or sonraki.startswith(("secim", "secil", "karar", "cozum", "tercih"))
                             or (sonraki == "bir" and sonraki2.startswith(("sure", "zaman"))
                                 and (i + 3 >= len(ham) or ham[i + 3] == "icin" or (not konulu and _gecici_secim(ham, i + 3))))
                             # tur 25 (O4): "geçici bir süre böyle kalsın"; tur 26 (O4): "ev geçici bir süre depoda kalsın" değil
                             or (sonraki == "olarak" and not konulu and _gecici_secim(ham, i + 2))   # tur 28 (O4): "pencereler
                                                               # geçici olarak aynı kalsın" pencerelerin sözüdür
                             or (sonraki == "olarak" and (_birimsiz_sayi(ham, i + 2) or sonraki2 in (
                                 "", "olsun", "kalsin", "secelim", "sectik", "secildi", "secilsin", "dusunuyoruz", "bu", "boyle")))))):
            return True                                        # tur 21 (Y1, Y2): "Şimdilik 1 olsun", "2 olsun, geçici olarak"; tur 22 (O5):
                                                               # "ev geçici olarak kullanılacak", "şimdilik sorumuz yok" değil
        if w == "emin" and sonraki.startswith("degil") and dolayli:
            continue                                           # tur 23 (O1): "ne kadar sürede teslim olur emin değiliz"
        if w in ("belli", "net", "kesin") and sonraki.startswith("degil") and not konulu:
            return True                                        # tur 22: "çatı ne olacak henüz belli değil"; tur 23 (O1): "montaj tarihi
                                                               # belli değil" o konunundur
        karar = (w.startswith("karar") and not w.startswith("kararsiz")
                 and not (w.endswith(("dan", "den")) and sonraki.startswith("sonra"))
                 and not sonraki.startswith("sonrasi")
                 and not (soru and sonraki.startswith("asama")
                          and not re.fullmatch(r"asama\w*d[ae](?:y[iu][zm]|l[ae]r|ym[iu]s(?:l[ae]r)?)", sonraki))) \
            or (w.startswith("soz") and i > 0 and ham[i - 1] == "son")        # tur 16 (D-B): "kararsız değiliz"; tur 17: "son söz"; tur 23
                                                                              # (O1): "karar sonrası", "karardan sonra", "karar aşamasında"
        if karar:
            k = i + 1
            while k < len(ham) and k < i + 4 and ham[k] in _KARAR_DOLGU:
                k += 1                                         # tur 17 (Y-B'): "karar yine müşterinin", "karar tamamen müşteriye ait"
            x, ardi, ardi2 = (ham[k:k + 3] + ["", "", ""])[:3]
            zaman = (x.startswith(_KARAR_ZAMANI) or x in _KARAR_AYI or (x == "o" and ardi.startswith("zaman"))) and not any(
                _verildi(ham, m) or _KARAR_KESIN.fullmatch(ham[m]) for m in range(k + 1, min(len(ham), k + 5)))
            if x.startswith("yok") or _karar_sahibi(x, ardi, ardi2) or "ait" in ham[i + 1:i + 4] or zaman \
                    or re.fullmatch(r"asama(?:s[iu]n)?d[ae](?:y[iu][zm]|l[ae]r|ym[iu]s(?:l[ae]r)?|d[iu]r)?", x):   # tur 26 (O4):
                                                               # "aşamasından çıktık" değil; tur 27 (O8): "aşamasındalar", "-ymış"
                return True                                    # tur 16 (Y-B): "karar yok", "son karar müşterinin", "karar müşteride";
                                                               # tur 25: "karar aşamasındayız"
            if any((_KARAR_VERECEK.fullmatch(v) and not (soru and re.fullmatch(r"(?:bildir|soyle|ilet)\w*(?:[ae]c[ae]g[iu]z|[iu]r[iu]z|[ae]l[iu]m)", v)))
                   or re.fullmatch(r"degis\w*[ae]bil\w*", v) for v in _karar_penceresi(ham, i)) \
                    or (ham[i + 1:i + 2] and ham[i + 1] in _KARAR_EMRI) \
                    or (ham[i + 1:i + 2] in (["siz"], ["sizler"]) and ham[i + 2:i + 3] and ham[i + 2] in _KARAR_EMRI):
                return True                                    # tur 17 (Y-B'), tur 18: "kararı müşteri verecek", "son karar yarın verilecek",
                                                               # "kararı müşteri söyleyecek"; "kararımızı verebildik", "veriyoruz" değil
        for x in ham[i + 1:i + 3] if (w == "emin" or karar) else ():
            if x.startswith("degil") or (_OLUMSUZ_FIIL.fullmatch(x) and (w == "emin" or x.startswith(_KARAR_FIILI))):
                return True
    return False


# tur 16 (O-F, O-I): "<-e> göre/bağlı/bakarak" seçimi başka bir şeye bağlar; plana, çizime, ölçüye, planın bir yerine ya da bize göre
# ("bana göre") ve ardından değer sözü ("fiyata göre en uygunu bu") gelen bağ gerekçedir; "ona/buna göre" `_ERTELEME_SOZU`'nda
_GORE_DISI = ("plan", "cizim", "olcu", "gorsel", "resim", "eskiz", "proje", "katalog", "sekil", "pdf", "bana", "bize", "ona", "buna",
              "suna", "bence", "bizce", "sizce", "kural", "standar",
              # tur 17 (O-O): evin ve yerin değişmeyen bir özelliğine göre ("manzaraya göre 120x180", "oluk rengi çatıya göre", "duvar
              # rengine göre") gerekçedir; bekleyen bir şeye (fiyat, bütçe, müşteri, durum, cevap) göre değil
              "cati", "duvar", "renk", "reng", "manzara", "gunes", "egim", "yon", "yola", "yolun", "arazi", "zemin", "iklim", "ruzgar",
              "deprem", "yonetmelik", "cephe", "bahce", "isig", "isik", "golge", "oner", "tavsiye", "taslag", "taslak", "ornek")
_GORE_DEGER = ("en", "daha", "uygun", "iyi", "mantik", "makul", "dogru", "guzel")
# tur 17 (O-L): değer sözünden sonra zaman ("fiyata göre daha sonra", "en geç", "en son") ya da olasılık ve bizim fiilimiz ("daha uygun
# olabilir", "en uygun olanı seçeriz") bağı gerekçe yapmaz
_GORE_ZAMAN = ("sonra", "gec", "son", "once", "erken", "yarin", "ileri")
# tur 18 (Orta 5): ölçülü istekte gerekçe yalnız evin ve yerin değişmeyen özelliği; öteki her söz ("duruma", "cevaba", "hanıma göre
# 120x180") koşuldur. Geçmiş seçim fiili yalnız seçmeyi anlatırsa kesindir ("seçtik", "karar verdik"; "dedik", "düşündük", "artık" değil)
_GORE_SABIT = ("cati", "duvar", "renk", "reng", "manzara", "gunes", "egim", "yon", "yola", "yolun", "arazi", "zemin", "iklim", "ruzgar",
               "deprem", "yonetmelik", "cephe", "bahce", "isig", "isik", "golge", "standar", "kural", "olcu", "plan")
_SECTIK = re.compile(r"(?:sec|belirle|kararlastir|tercih|ver|ett|al|yap|kil|anlas|uzlas|bul)\w*(?:tik|dik|tuk|duk|tim|dim)")


# tur 20: setin seçeneğini de anan konu adları ("modeli sonra seçeriz" çatının da seçimi olabilir); göre bağında kesin konu sayılmaz
_SET_ANAN_KONU = ("model", "tip", "marka", "cins", "kat", "usta", "ekip")
# tur 22 (O1): "isteriz"in sabit gerekçesi ("kar yüküne göre güçlendirme isteriz"); bekleyen şey (fiyat, bütçe, durum, cevap) değil
_ISTEK_GEREKCESI = ("yuk", "sicaklik", "soguk", "sogug", "nem", "deniz", "kullanim", "hava")
# tur 23 (O5): belirsiz ad ("başka", "değişik bir şey", "ek", "ilave"); ardından somut ad gelen "ek / ekstra / farklı" ("ek kolon",
# "farklı profil") isteğin kendisidir


def _belirsiz_istek(ardi: list[str]) -> bool:
    for j, x in enumerate(ardi):
        s = ardi[j + 1] if j + 1 < len(ardi) else ""
        if x.startswith(("degisik", "baska", "sey", "bisey")) \
                or (x in ("ek", "ilave", "ekstra", "farkli") and (s in ("", "bir", "bi") or s.startswith(("sey", "bisey", "iste")))):
            return True
    return False


def _gore_bagi(ham: list[str]) -> bool:
    """"<-e> göre", "<-e> bağlı", "<-e> bakarak" ("paranın gelmesine göre", "fiyata göre", "bütçeye bağlı", "duruma bakarak"): seçim
    başka bir şeye bağlıdır (tur 15, O-6; tur 16, O-I; istisnalar `_GORE_DISI`, `_GORE_DEGER`)."""
    for i, w in enumerate(ham[1:], 1):
        if not (w == "gore" or w.startswith("bagli") or w == "bakarak"):
            continue
        o, oo = ham[i - 1], ham[i - 2] if i > 1 else ""
        sonraki = ham[i + 1] if i + 1 < len(ham) else ""
        sonraki2 = ham[i + 2] if i + 2 < len(ham) else ""
        ardi = ham[i + 1:]
        konu = any(x.startswith(_SORU_KONU_ADI) and not x.startswith(("katalog", "katil", "katki", "tipki")) for x in ardi)
        set_ardi = any(x.startswith(("cati", "secene", "alternatif", "opsiyon") + _CATI_AD_KOKU + _SET_ANAN_KONU) for x in ardi)
        konu_kesin = any(x.startswith(_SORU_KONU_ADI) and not x.startswith(_SET_ANAN_KONU) for x in ardi) \
            and not set_ardi                                   # tur 21 (O2): "rengi ve çatıyı"; tur 22: "rengi ve seçeneği"
        olcu = any(re.fullmatch(r"\d+x\d+", x) for x in ardi)
        icerik = any(_yer_koku(x) or x.startswith(_PLAN_ICERIK_KOKU) for x in ardi)
        istek_temeli = (olcu or icerik or o.startswith(_GORE_SABIT + _ISTEK_GEREKCESI) or oo.startswith(_ISTEK_GEREKCESI)
                        or o in ("kar", "kara")) and not set_ardi and not _belirsiz_istek(ardi)   # tur 23 (O5): "nem oranına göre"
        biz = any(x.endswith(_BIZ_FIILI) and not x.endswith(_BIZ_ISTEK_KIPI)
                  and not (j and ardi[j - 1] in ("rica", "talep"))
                  and not (x.startswith("iste") and istek_temeli and not (j and re.fullmatch(r"\w+m[ae]k", ardi[j - 1])))
                  for j, x in enumerate(ardi))                 # tur 21 (O9); tur 22 (O1): "fiyata göre değişiklik isteriz" erteler
        istek_fiili = istek_temeli and any(x.startswith("iste") and x.endswith(_BIZ_FIILI) and j
                                           and not re.fullmatch(r"\w+m[ae]k", ardi[j - 1]) for j, x in enumerate(ardi))
        ertele = (sonraki2.startswith(_GORE_ZAMAN) and not konu_kesin) or any(re.fullmatch(r"(?:ol|degis)\w*[ae]bil\w*", x) for x in ardi) \
            or ((any(x.startswith(_SONRAKI_ZAMAN) for x in ardi) or _biz_ertelemesi(ardi) or (biz and not olcu and not icerik))
                and not konu)                                  # tur 20 (O4): "tavsiyenize göre değiştirmek isteriz"
        # tur 19 (O2): isteğin kendi fiili ("120x180 yapalım", "isteriz", "rica ederiz") ertelemez; konulu erteleme ("oluk rengini sonra
        # seçeriz") o konunundur; ölçüsüz ve konusuz bizim geniş zaman ya da gelecek fiilimiz ("tavsiyenize göre değiştiririz") erteler
        if ertele and not o[0].isdigit() and o.endswith(("a", "e")):
            return True                                        # tur 18 (Orta 5): "eğime göre sonra bakarız", "eğime göre en uygunu bu olabilir"
        deger = sonraki.startswith(_GORE_DEGER)
        if o[0].isdigit() or o.startswith(_GORE_DISI) or _yer_koku(o) or deger \
                or re.fullmatch(r"\w+[dt][iu]g[iu](?:m|n)(?:[iu]z)?[ae]", o) \
                or (re.fullmatch(r"\w+m[ae]s[iu]n[ae]", o) and _yer_koku(oo)):
            continue                                           # tur 16 (O-F): "plana göre", "fiyata göre en uygunu", "kapının açılmasına göre"
        if any(_SECTIK.fullmatch(x) for x in ham[i + 1:]) \
                or (o.startswith(_GORE_SABIT) and any(re.fullmatch(r"\d+x\d+", x) for x in ham[i + 1:])):
            continue                                           # tur 17 (O-O): "manzaraya göre 120x180 olsun", "eğime göre seçtik"; bekleyen
                                                               # konu ("paranın gelmesine göre 120x180") seçimin koşuludur
        if istek_fiili and not ertele:
            continue                                           # tur 21 (O9): "manzaraya göre geniş cam isteriz" isteğin fiilidir
        if konu_kesin and (biz or any(x.startswith(_SONRAKI_ZAMAN) for x in ardi) or _biz_ertelemesi(ardi)):
            continue                                           # tur 20 ara gerileme: "eğime göre oluğu sonra seçeriz" (bağ oluğun)
        if o.endswith(("a", "e")):
            return True                                        # tur 16 (O-I): "müşterinin cevabına göre", "bütçeye bağlı", "duruma bakarak"
    return False


def _is_zamani(g: str, once: list[str], sozler: list[str]) -> bool:
    """Zaman bağı (`g`; önündeki sözler `once`) bizim işimizin zamanı mı (tur 12, tur 13; `_IS_SOZU`)."""
    if _bagli_konu(sozler):
        return False
    o1 = once[-1] if once else ""
    o2 = once[-2] if len(once) > 1 else ""
    if g.startswith(("bit", "tamamlan", "hazirlan", "cizil", "uretil")) or g in ("cizince", "bitirince"):
        return o1 == "" or o1 in _IS_SOZU or o1 in _YUKLEM_SOZU
    if o1 in ("hazir", "musait"):
        return o2 == "" or o2 in _IS_SOZU or o2 in _YUKLEM_SOZU
    return o1.startswith(("vakit", "vaktin", "firsat")) or (g == "gelince" and o1.startswith("sira"))


def _karar_konusu(sozler: list[str]) -> bool:
    """Cümle müşterinin ya da bayinin kararını anıyor mu ("müşteri", "karar", "onay", "cevap"…)."""
    return any(w.startswith(_KARAR_KONU) for w in sozler)


def _kosul_var(ham: list[str], istek: bool = False, ozel: set[str] | frozenset = frozenset()) -> bool:
    """Cümlede seçimi koşula bağlayan söz var mı (`_KOSUL_SOZU`; hakem tur 9, tur 10, tur 11, tur 12). Sorun sözüyle "varsa"dan sonra cümle
    bize bir emirle biterse ("sorun varsa arayın") koşul o emrindir; planın bir yerini anan istekte yalnız "mümkünse", "isterseniz" ve yer
    sözüyle "varsa" ("yer varsa banyoya pencere ekleyin") isteğindir, cümle müşteriyi ya da parayı anmıyorsa (`_bagli_konu`); değiştirme sözü ("itirazı varsa değiştiririz"), öteki "varsa" + emir ("stok
    varsa gönderin") ve emirsiz son ("2 olsun, stok varsa") seçimin koşuludur. Kişi ve yer adı koşul değildir (`_ozel_adlar`)."""
    for i, w in enumerate(ham):
        if not _KOSUL_SOZU.fullmatch(w) or w in _KOSUL_DISI or w in ozel:
            continue
        if istek and not _bagli_konu(ham) and (w in _ISTEK_KOSULU or (w == "varsa" and i > 0 and ham[i - 1].startswith(_ISTEK_VARSA))
                                                or _rica_kosulu(ham, i)):
            continue                                           # tur 12 (O-1), tur 13: istekteki koşul isteğindir ("mümkünse yatak odası 2 …");
                                                               # tur 14 (Orta-1), tur 15 (O-1): "… 120x180 yapabilirseniz sevinirim"
        if w == "varsa" and 0 < i < len(ham) - 1 and _emirle_biter(ham) and ham[i - 1].startswith(_VARSA_KONU) \
                and not any(x.startswith("degis") for x in ham[i + 1:]):
            continue
        if (w == "olsa" and i > 0 and ham[i - 1] in ("da", "de")) or (i + 1 < len(ham) and ham[i + 1] in ("desin", "olsun", "bile")
                                                                       and ham[i + 1][:2] == w[:2]):
            continue                                           # ödünleme: "pahalı da olsa", "ne derse desin", "ne olursa olsun"
        return True
    return False


_IS_KOSULU_FIILI = ("degis", "kesinles", "netles", "sec", "donebil", "doner", "gecebil", "geceri")
_IS_KOSULU_KONUSU = _KARAR_DISI_IS + ("tarih", "gun", "siparis", "renk", "reng", "montaj", "nakliye", "teslim")
_IS_ARASI = ("ne", "zaman", "nasil", "sonra", "de", "da", "yine", "hala", "bir", "daha", "tekrar", "mi", "mu")


def _zaman_siniri_disi(ws: list[str]) -> list[str]:
    """Zaman sınırı düşülmüş sözler (tur 25, O6): "teslime kadar", "montaj gününe kadar" (tamlamanın başı da), "teslimden önce",
    "montajdan sonra", "sipariş sonrası" sınırdır; yalın "sonra", "daha sonra", "sonradan" zarftır."""
    out: list[str] = []
    for n, a in enumerate(ws):
        s = ws[n + 1] if n + 1 < len(ws) else ""
        if a in ("kadar", "sonra", "once", "sonradan", "daha", "sonrasi", "oncesi"):
            continue
        if (s == "kadar" and re.search(r"[ae]$", a)) or (s in ("sonra", "once") and re.search(r"[dt][ae]n$", a)) \
                or s in ("sonrasi", "oncesi"):
            if re.search(r"s?[iu]n(?:[ae]|d[ae]n)$", a) and out:
                out.pop()                                      # "montaj gününe kadar": tamlamanın başı
            continue
        out.append(a)
    return out


def _is_kosulu_disi(ham: list[str]) -> bool:
    """İş koşullu soru çatıya ya da seçime mi dokunuyor (tur 22, O2; tur 23, O3): çatının kendisi ("imzalarsak çatıyı değiştirebilir
    miyiz?"; "çatı malzemesi ne zaman gelir?" değil), vazgeçme ya da öznesi konu olmayan değişiklik ("plan değişir mi?"; "teslim tarihi
    değişir mi?", "montaj tarihini seçebilir miyiz?", "hangi ödeme seçenekleri var?", "bize ne zaman dönersiniz?" değil)."""
    for k, x in enumerate(ham):
        s = ham[k + 1] if k + 1 < len(ham) else ""
        if x.startswith(("cati",) + _CATI_AD_KOKU) and not _konu_adi(s):
            return True
        if x.startswith(("vazgec", "iptal", "cayma")):
            return True
        if not x.startswith(_IS_KOSULU_FIILI) or x.startswith("secene") or re.search(r"(?:s[iu]n[iu]z|s[iu]n|n[iu]z)$", x):
            continue
        bas = max([m + 1 for m in range(k) if re.fullmatch(r"\w+s[ae]k", ham[m])] + [0])
        onu = [a for a in _zaman_siniri_disi(ham[bas:k]) if a not in _IS_ARASI][-2:]   # koşulun kendi nesnesi ("kaporayı yatırırsak")
                                                                                       # sayılmaz; tur 24 (O7), tur 25 (O6): zaman sınırı
        if not any(_konu_adi(a) or a.startswith(_IS_KOSULU_KONUSU) for a in onu):
            return True
    return False


def _is_kosulu(ham: list[str]) -> bool:
    """Cümledeki her koşul birinci çoğul kişinin işimizdeki adımı mı ("kapora yatırırsak", "ödemeyi taksitle yaparsak", "sözleşmeyi
    imzalarsak"; tur 21, O8): süreç sorusudur, seçimin koşulu değildir."""
    kosul = [x for x in ham if _KOSUL_SOZU.fullmatch(x) and x not in _KOSUL_DISI]
    return bool(kosul) and all(re.fullmatch(r"\w+s[ae]k", x) for x in kosul) and any(x.startswith(_KARAR_DISI_IS) for x in ham) \
        and not _is_kosulu_disi(ham)                         # tur 22 (O2): "imzalarsak çatıyı değiştirebilir miyiz?"


def _rica_kosulu(ham: list[str], i: int) -> bool:
    """Koşul (`ham[i]`) isteğin ricası mı (tur 14, tur 15; `_RICA_FIILI`, `_RICA_SOZU`): isteğin kendi fiili, önünde ölçü ya da planın
    bir yeri, ardından (pekiştirme atlanır, `_RICA_ARASI`) nezaket sözü ("120x180 yapabilirseniz sevinirim", "120x180 olursa çok iyi olur")."""
    w, onceki = ham[i], ham[i - 1] if i > 0 else ""
    kok = next((k for k in _RICA_FIILI if w.startswith(k)), None)
    if kok is None or re.search(r"m[ae]z?s[ae]", w[len(kok):]):
        return False                                           # tur 16 (O-H): "120x180 olmazsa iyi olur"
    j = i + 1
    while j < len(ham) and j < i + 3 and ham[j] in _RICA_ARASI:
        j += 1
    sonraki, sonraki2 = (ham[j:j + 2] + ["", ""])[:2]
    rica = sonraki.startswith(_RICA_SOZU) or (sonraki in ("iyi", "hos", "guzel") and sonraki2.startswith("ol"))
    if any(x.startswith(_RICA_OLUMSUZ) or _OLUMSUZ_FIIL.fullmatch(x) for x in ham[j + 1:j + 3]):
        return False                                           # tur 16 (O-H): "memnun olmayız", "iyi olmaz"
    return rica and (any(c.isdigit() for c in onceki) or bool(_yer_koku(onceki)))


def _emirle_biter(sozler: list[str]) -> bool:
    """Cümle bize bir emirle mi bitiyor ("… arayın", "… haber verin", "… ekleyin"; "olsun" değil)."""
    son = sozler[-1] if sozler else ""
    return son.endswith(("in", "iniz", "un", "unuz")) and not son.endswith(("sin", "sun"))


def _onay_ertelenmis(ham: list[str]) -> bool:
    """Onay kökü taşıyan söz ertelenmiş ya da olumsuz mu (hakem tur 10 Y-1, tur 11 O-1): "onaylamadı", "onaylanmadı", "onaylayacak",
    "onaylayınca", "onayladıktan sonra", "onayından sonra", "onaylarsa", "onay alalım", "onayını bekliyoruz", "onayı gelince"."""
    for i, w in enumerate(ham):
        if not w.startswith("onay"):
            continue
        if _ONAY_OLUMSUZ.fullmatch(w):
            return True                                        # tur 12 (Y-1): "onaylayamadık", "onaylatmadık", "onaylanamaz"
        if re.fullmatch(r"onayl[ae]s[iu]n\w*", w) or (re.fullmatch(r"onay(?:[iu]|[iu]n[iu]|lar[iu])?", w) and _gerek_ardi(ham, i)):
            return True                                        # tur 23 (Y2): "müşteri onaylasın", "müşterinin onayı lazım"
        for j in range(i + 1, min(i + 4, len(ham))):
            x = ham[j]
            if x.startswith(("gerek", "lazim", "sart")) and re.fullmatch(r"onay(?:[iu]|[iu]n[ae]|[iu]n[iu]|lar[iu])?", w):
                break                                          # tur 25 sonrası: "müşterinin onayı gerekmiyor", "onayına gerek yok"
                                                               # gerekmeyen onaydır, verilmeyen onay değil ("onaylamaya gerek yok" değil)
            if x.startswith(_CEKINCE_KOKU) and not x.startswith(_CEKINCE_DISI):
                return True                                    # tur 13 (Yüksek-2): "onaydan vazgeçtik", "onaylamakta tereddüt ediyoruz"
            if x in ("gelir", "gelecek", "gelsin", "gelmedi", "gelmez", "gelince") and re.fullmatch(r"onay(?:[iu]|[iu]n[iu]|lar[iu])?", w):
                return True                                    # tur 30 (önceden var): "müşteri onayı ne zaman gelir" onay beklenir
            if (x == "yok" or x.startswith("degil") or _OLUMSUZ_FIIL.fullmatch(x)) \
                    and not (any(y.startswith(_OLUMSUZ_DISI) for y in ham[i + 1:j]) and x.startswith(_YOKLUK_SOZU)):
                return True                                    # tur 12 (Y-1, Y-3): "onay yok", "onaylamak istemiyoruz", "onay vermedi";
                                                               # tur 13 (Orta-1): "onaylıyoruz başka değişiklik istemiyoruz" onaydır;
                                                               # tur 14 (Düşük): "onaylamaya hazır değiliz", "onay isteğimize cevap vermediler"
        if any(x in w for x in ("acak", "ecek", "acag", "eceg")) or (_ZAMAN_BAGI.fullmatch(w) and not _ZAMAN_DISI.fullmatch(w)) \
                or (_KOSUL_SOZU.fullmatch(w) and w not in _KOSUL_DISI):
            return True
    return bool(_ONAY_ERTELEME.search(" ".join(ham)))


def _haber_bilgisi(sozler: list[str], zaman: bool = False) -> bool:
    """"Haber veririz" bilgi mi (konusu montaj, teslim, tarih, fiyat …) erteleme mi. Hakem tur 9 (Y-3): çatı ya da karar da
    bildirilecekse ("montaj tarihi ve çatıyı haber veririz", "kesin çatıyı …") ya da haber bir koşula bağlıysa ("fiyatına göre")
    erteleme. Tur 10: zaman bağı ("kesinleşince") fiyata bağlıysa ("fiyatı gelince haber veririz") erteleme, montaj ya da tarihe
    bağlıysa ("montaj tarihini kesinleşince bildiririz") bilgi."""
    return any(w.startswith(_HABER_KONU) for w in sozler) and not any(w.startswith(("cati", "karar", "gore")) for w in sozler) \
        and not (zaman and any(w.startswith(("fiyat", "ucret", "tutar", "maliyet", "teklif")) for w in sozler))


def _erteleme_var(sozler: list[str], istek: bool = False) -> bool:
    """Cümlede kararı erteleyen ya da bize bırakan söz var mı (`_ERTELEME_SOZU`). Bilgi veren haber ("montaj tarihini haber veririz"),
    emir kipi ("bize bildirin"; çatı sözüyle değil: "Çatıyı siz bildirin" bize bırakır) ve "çatıya gelince" ("çatı konusunda") sayılmaz
    (hakem tur 9, tur 10)."""
    metin = " ".join(sozler)
    haber = bool(_HABER_SOZU.search(metin))
    cati = any(w.startswith("cati") for w in sozler)
    for e in _ERTELEME_SOZU.finditer(metin):
        g = e.group(0)
        if _HABER_EMRI.fullmatch(g) and not cati:
            continue
        if _HABER_SOZU.fullmatch(g) and _haber_bilgisi(sozler):
            continue
        if g.startswith("bekl") and (g.startswith(("beklemeden", "beklenen", "bekletme"))
                                     or not any(w.startswith(_BEKLEME_KONU)
                                                and not re.fullmatch(r"onayl\w*(?:[iu]yor[iu][zm]|d[iu][km]|nd[iu])", w) for w in sozler)):
            continue                                           # tur 11 (O-2): "teklifi bekliyoruz", "beklemeden çizin"; tur 28:
                                                               # "onaylıyoruz, teklif bekliyoruz" onaydır
        if re.match(r"(?:sor|danis)", g):
            once = metin[:e.start()].split()
            j = len(once) - 1 - once[::-1].index("icin") if "icin" in once else -1
            if j >= 0 and any(x.startswith(_SORU_KONUSU_DISI) for x in once[max(0, j - 2):j]) \
                    and not any(x.startswith(_CATI_KOKLERI) for x in once[:j]):
                continue                                       # tur 39 (önceden var): "montaj günü için ekibe sorarız" başka işin sorusudur;
                                                               # tur 40 (O3): "çatı ve montaj için müşteriye sorarız" çatınındır
            ardi_s = metin[e.end():].split()
            uc = _zamansiz_bas(once, len(once)) if once else 0
            once = once[:uc] if uc else once                   # tur 42 (önceden var): "rengini müşteriye gün içinde sorarız"
            bz = _zamansiz_bas(once, len(once) - 1) if once else 0
            if once and once[-1].startswith(_KOSUL_KISI) and re.fullmatch(r"\w+(?:y[ae]|n[ae]|[ae])", once[-1]) \
                    and not cati and (any(_is_sorusu_konusu(once, p) for p in _yargidan_sonra(once, max(0, len(once) - 3), len(once) - 1))
                                      or any(_is_sorusu_konusu(once, p) for p in _yargidan_sonra(once, max(0, bz - 2), bz))
                                      or any(_is_sorusu_konusu(ardi_s, p) for p in range(min(2, len(ardi_s))))):
                                                               # tur 42 (O8): "kapı rengi tamam yarın müşteriye sorarız" sorulur
                continue                                       # tur 40 (önceden var): "kapı rengini müşteriye sorarız", "ustaya sorarız
                                                               # montaj gününü"; "çatıyı müşteriye sorarız" değil; tur 41 (O1):
                                                               # "pazartesi günü / teslim öncesi müşteriye sorarız" zamandır
        if g in ("ona gore", "buna gore") and not any(
                w.endswith(("riz", "ruz", "rim", "rum", "cegiz", "cagiz", "ecek", "acak", "elim", "alim")) for w in metin[e.end():].split()):
            continue                                           # tur 11 (O-2): "ona göre fiyat verin" emirdir; "ona göre seçeriz" ertelemedir
        if istek and _betim_zamani(g, metin[:e.start()].split(), sozler, metin[e.end():].split()):
            continue                                           # tur 12 (O-3), tur 13, tur 14: istekteki betim ("kapıdan girince soldaki …")
        if _ZAMAN_BAGI.fullmatch(g):
            once = metin[:e.start()].split()
            onceki = once[-1:]
            if _ZAMAN_DISI.fullmatch(g) or (_emirle_biter(sozler) and _is_zamani(g, once, sozler)):
                continue                                       # tur 11, 12, 13: "hazır olunca haber verin" bizden istenen işin zamanıdır
            if g == "gelince" and onceki and onceki[0].startswith("cati"):
                continue
            if haber and _haber_bilgisi(sozler, zaman=True):
                continue
        return True
    return False


# tur 29 (Y4, Y5): seçimi erteleyen kısa söz ("sonra", "şimdi değil", "bekliyoruz", "acele yok") ve bekleyip görme sözü ("bakalım",
# "görelim", "ona göre"): seçim kaydedilmez, sorulur
def _soru_sozu(w: str) -> bool:
    """Soru sözü: "ne", "kaç", "hangi", "nasıl", "mi"; "bakalım montaj ne zaman" fiyatı da bekler (tur 35)."""
    return w in ("ne", "nezaman", "nasil", "neden", "niye", "nerede", "nereye") or w.startswith(("kac", "hangi")) \
        or bool(re.fullmatch(r"m[iu](?:s[iu]n(?:[iu]z)?|y[iu]z|d[iu]r)?", w))


_BEKLE_GOR = {"bakalim", "gorelim", "bakariz", "goruruz", "konusuruz", "konusalim", "bakacagiz", "gorecegiz", "bakarsiniz"}
_ERTELE_KALIBI = {"sonra", "sonraya", "sonrasi", "degil", "simdi", "simdilik", "acele", "yok", "yarin", "aksam", "aksama", "haftaya",
                  "ona", "gore", "daha", "biraz", "bir", "bi", "ama", "fakat", "ancak", "ve", "hele", "hadi", "bakalim", "olsun", "kalsin",
                  "evin", "kendi", "cati", "catisi", "numara", "numarali", "nolu"}
_ERTELE_IPUCU = ("sonra", "degil", "yarin", "aksam", "haftaya", "bekl")   # tur 30 (O2): "acele" yalnız olumsuzla ("acele yok")
_ACIL_SOZU = ("acele", "acil", "ivedi", "hemen")
_TAAHHUT_ACIK = {"biz", "ben", "artik", "tamam", "bu", "bunu", "haliyle", "hali", "boyle", "aynen", "olarak", "de", "da", "evet", "hemen",
                 "simdi", "tabi", "tabii", "kesin", "kesinlikle", "olsun", "ve", "cati", "catiyi", "catisi"}   # tur 36: "biz kabul ederiz bu haliyle"
_RAZI_KOSULU = ("olmasi", "olmali", "olacak", "olacaklar", "olursa", "olsa", "olmazsa", "olacagini", "degil", "olmadi", "olmaz", "olmuyor",
                "edecek", "ederse", "olur", "gibi", "gorun")       # tur 30: "müşteri razı olur", "razı gibi", "razı görünüyor"


_BEKLE_DISI_KOKU = ("detay", "ayrinti", "kalan", "geris")   # tur 31 (O6): "diğer / başka" yalnız sıfat ("diğer konular"); "diğerine
                                                               # de bakarız" öteki çatıdır
_KONU_ADI_SOZU = re.compile(r"konu(?:yu|ya|da|lar|lari|lara|larda|nun|muz|muzu)?")   # "konuşuruz" değil
_FIYAT_KOKU = ("fiyat", "ucret", "masraf", "bedel")


def _olcu_adi(w: str) -> bool:
    """Fiyat dışı bir ölçünün adı mı (tur 33, O5): gün, süre, alan, metrekare, panel, yükseklik, peşinat. "güncel" değil."""
    return (w.startswith(("gun", "metrekare", "m2", "alan", "panel", "pesinat", "yukseklik", "genislik", "derinlik", "uzunluk",
                          "agirlik")) and not w.startswith(("gunc", "gunes"))) \
        or w in ("sure", "suresi", "sureyi", "surede", "ay", "ayda", "hafta", "haftada", "saat", "saatte", "ton", "kilo", "metre", "cm",
                 "adet", "tane", "boy", "boyu")


_DAHIL_ARDI = {"dahil", "haric", "harici", "ile", "birlikte", "beraber", "olmadan", "olmazsa", "olursa", "olsa", "eklersek",
               "eklenirse", "eklenince", "yaparsaniz", "yapilirsa", "yapilinca", "katarsak"}


def _belirtme_eki(w: str) -> bool:
    """İş adı belirtme ekli mi (tur 38): "montajı", "teslimi", "nakliyeyi", "kombiyi"; yalın "kombi", "nakliye" değil. Tur 39 (O2):
    "-CI" ekli meslek adı ("montajcı", "nakliyeci", "vinççi", "tesisatçı") değil; "vinci" belirtmedir."""
    if len(w) > 4 and w.endswith(("ci", "cu")) and (_tutarin_isi(w[:-2]) or w[:-2] in _BILESIK_ONADI):
        return False
    return w.endswith(("yi", "yu")) or (len(w) > 3 and w[-1] in "iu" and w[-2] not in "aeiou" and _tutarin_isi(w[:-1]))


# tur 39 (O2): iş adının önündeki yalın ad onu bileşik ad yapar ("su tesisatı fiyatını", "panel montajı ücretini"): fiyat o işindir
_BILESIK_ONADI = {"su", "panel", "cati", "duvar", "cephe", "ic", "dis", "zemin", "kapi", "pencere", "isi", "ses", "elektrik", "dogalgaz",
                  "temel", "beton", "celik", "ahsap", "seramik", "parke", "kamyon", "tir", "boya", "kombi", "klima", "mutfak", "banyo"}


def _ile_eki(w: str) -> bool:
    """Söz "-(y)la / -(y)le" ekli mi (tur 35): "kurulumla", "vinçle", "nakliyesiyle", "kombiyle"."""
    return len(w) > 4 and bool(re.fullmatch(r"\w+y?l[ae]", w))


def _dahil_sozu(ws: list[str], k: int) -> bool:
    """`ws[k]` çatının fiyatına katılan ya da ondan çıkan iş mi (tur 34): "nakliye dahil", "kurulum hariç", "kurulumlu", "montajsız";
    tur 35: "kurulumla", "nakliye ile", "vinçle birlikte", "kombi olmadan", "kombi de olursa", "kurulumu da yaparsanız"."""
    w = ws[k]
    if re.fullmatch(r"\w+(?:l[iu]|s[iu]z)", w) or _ile_eki(w):
        return True
    ardi = [x for x in ws[k + 1:k + 3] if x not in ("de", "da")]
    return bool(ardi) and ardi[0] in _DAHIL_ARDI


def _dahil_fiyati(ws: list[str]) -> bool:
    """Mesajdaki "ne kadar" çatının fiyatına katılan bir işle mi soruluyor (tur 35, Y1, O1): "nakliyesiyle ne kadar?", "kurulumla
    birlikte ne kadar?", "kombi de olursa ne kadar?", "anahtar teslim ne kadar?". Katılan işin ardında başka bir ad varsa tutar o
    işindir (tur 36, O4): "vinç ile nakliye ne kadar?", "montajlı klima ne kadar?", "vinçle indirme ne kadar?". Tur 37 (Y1): araya
    giren iş dışı söz ("KDV dahil", "hepsi", "bu ev", "yaklaşık") tutarı işe bağlamaz; yalnız işin, yerin ya da konunun adı bağlar."""
    dahil = [k for k, w in enumerate(ws) if (_bekle_disi(w) or _is_kalemi(w))
             and (_dahil_sozu(ws, k) or (k and ws[k - 1] == "anahtar" and w.startswith("teslim")))
             and not (k and re.fullmatch(r"\w+(?:l[iu]|s[iu]z)", w) and _tutarin_isi(ws[k - 1]) and not _dahil_sozu(ws, k - 1)
                      and not ws[k - 1].startswith(_HIZMET_KOKU))]   # tur 40 (O4): "nakliye montajlı ne kadar?" evin fiyatıdır
                                                               # tur 39 (önceden var): "klima montajlı ne kadar?" klimanın tutarıdır
    if not dahil:
        return False
    for k in range(max(dahil) + 1, len(ws)):
        if ws[k] in _FIYAT_SORU_SOZU:
            return True
        if _tutarin_isi(ws[k]) and not _katilan_is(ws, k):
            return False                                       # tur 38 (Y2, önceden var): "nakliye dahil teslim ne kadar?" çatınındır
    return True


_FIYAT_SORU_SOZU = ("ne", "kadar", "kadara", "kaca", "kac", "kactan")
_HIZMET_KOKU = ("nakli", "montaj", "kurulum", "teslim", "vinc", "iscilik", "sevk", "kargo", "tasima")
# tur 40 (önceden var): "kaç"ın ardındaki para ya da konuşma dili fiyat fiili ("kaç liraya", "kaç bine", "ne kadar tutuyo")
_KAC_PARA_ARDI = re.compile(r"(?:para|lira|tl|kurus|dolar|euro|avro)\w*|bin(?:e|den|lik|i|ler\w*|le|lira\w*)?"
                            r"|milyon(?:a|dan|luk|u|lar\w*|la)?"
                            r"|(?:tut|ed|gel|cik|ol)[iu]yo\w*")   # tur 41 (O5): "kaç binaya yeter" sayıdır; tur 42 (O7): "kaç binlere
                                                                  # çıkar", "kaç binle biter", "kaç binliraya"


def _katilan_is(ws: list[str], k: int) -> bool:
    """Fiyat sorusunda `ws[k]` çatının fiyatına katılan iş ya da teslim biçimi mi (tur 38, Y2, önceden var): "montaj dahil", "montajlı",
    "nakliyesiz", "teslim", "teslimde", "anahtar teslim". Tutarın sahibi değildir: "nakliye ücreti dahil teslim ne kadar?" çatınındır;
    "montaj ücreti hariç nakliye ne kadar?", "montajlı klima ne kadar?" işindir."""
    w = ws[k]
    if w.startswith("teslim"):
        return True
    ardi = [x for x in ws[k + 1:k + 3] if x not in ("de", "da")]
    return bool(re.fullmatch(r"\w+(?:l[iu]|s[iu]z)", w) and w not in ("ilgili", "alakali")) \
        or (bool(ardi) and ardi[0] in ("dahil", "haric", "harici"))


def _tutarin_isi(x: str) -> bool:
    """Fiyat sorusunda tutarın sahibi olabilecek iş, yer ya da konu adı mı (tur 37, Y1, O3): "nakliye", "klima", "tezgah", "mutfak",
    "indirme", "vinçle ilgili". "KDV", "hepsi", "ev", "çatı", "toplam", "yaklaşık", "indirimli", "hafta arası" değil."""
    return _bekle_disi(x) or _is_kalemi(x) or x.startswith(("indirme", "indirilme", "ilgili", "alakali"))


def _olcunun_kadari(ws: list[str], n: int) -> bool:
    """`ws[n]` ("kadar") bir ölçünün miktarını mı soruyor (tur 34, Y1): "alan ne kadar?", "süre ne kadar?", "peşinat ne kadar olur?".
    Zaman adı fiyatın zamanıdır: "bu ay ne kadar olur?", "1 haftada ne kadar?", "kaç gün ne kadar olur?" fiyatı bekler."""
    if ws[n] in ("kac", "kaca"):
        o = ws[n - 1] if n else ""
        s = ws[n + 1] if n + 1 < len(ws) else ""
        return ws[n] == "kac" and not s in ("para", "tl", "bin", "milyon", "mal") and not _KAC_PARA_ARDI.fullmatch(s) \
            and not re.fullmatch(r"(?:ed|tut|cik|gel|lira|euro|avro|dolar)\w*", s) and not re.fullmatch(r"\w+(?:y[ae]|n[ae])", o) \
            and (o.startswith(("metrekare", "m2", "alan", "panel", "pano", "yuksekl", "genisl", "derinl", "uzunl", "agirl",
                               "sayi", "adet", "egim", "brut", "olcu", "derece", "metre"))
                 or o in ("cm", "boy", "boyu", "ton", "kilo", "tane", "kat", "kati", "net"))   # tur 38 (O3): "metrekaresi kaç?",
                                                               # "panel sayısı kaç?", "eğim kaç?"; "metrekaresi kaç para?" değil; tur 39
                                                               # (O3): "metrekaresi kaça?", "kaç ediyor / tutuyor / kaça mal olur" fiyattır
    j = n - 2 if n >= 1 and ws[n - 1] == "ne" else n - 1
    return j >= 0 and (ws[j].startswith(("alan", "yuksekl", "genisl", "derinl", "uzunl", "agirl", "pesinat"))
                       or ws[j] in ("sure", "suresi", "sureyi", "boy", "boyu", "mesafe", "mesafesi"))


def _bekle_disi(w: str) -> bool:
    """Bekleyip görme sözünü seçimden ayıran öteki konu (tur 30 ara gerileme): "diğer konuları sonra konuşuruz", "montajı konuşuruz".
    Fiyat konu sayılmaz: "fiyatına bakalım" seçimi bekletir."""
    return (_konu_adi(w) and not w.startswith(_FIYAT_KOKU)) or w.startswith(_KARAR_DISI_KONU + _BEKLE_DISI_KOKU) or bool(_yer_koku(w)) \
        or bool(_KONU_ADI_SOZU.fullmatch(w)) or w in ("diger", "baska", "oteki")


def _fiyat_catiya_bagli(ws: list[str], n: int) -> bool:
    """Bekletilen konular arasında fiyat sözü (`ws[n]`) çatının fiyatı mı (tur 36, önceden var; tur 37, O4): öteki işle bağlaçla ya da
    "-(y)la" ekiyle sıralanmış ("montajı ve fiyatı konuşuruz", "fiyatla teslimi", "fiyat da montaj da") ya da katılan işle anılmış
    ("montaj dahil fiyatı", "kurulumlu fiyatı"). "montaj için fiyatı", "montaj işinin fiyatını", "montajla ilgili fiyatı", "fiyatlarını
    konuşuruz montaj ve nakliyenin", "bu fiyata montajı da konuşuruz" işin fiyatıdır ya da seçimi bekletmez."""
    ardi = [x for x in ws[n + 1:] if x not in ("de", "da")]
    once = ws[n - 1] if n else ""
    belirtme = _belirtme_eki(once) and not (n >= 2 and ((_tutarin_isi(ws[n - 2]) and not _belirtme_eki(ws[n - 2])
                                                         and not _ile_eki(ws[n - 2])) or ws[n - 2] in _BILESIK_ONADI))
                                                               # "montaj işçiliği fiyatını", tur 39 (O2): "su tesisatı fiyatını" bileşik
    if once.startswith("teslim") and n >= 2 and ws[n - 2] == "anahtar":
        return True                                            # tur 40 (önceden var): "anahtar teslim fiyatını" evin fiyatıdır
    if once and _tutarin_isi(once) and not (_ile_eki(once) or belirtme
                                            or (re.fullmatch(r"\w+(?:l[iu]|s[iu]z)", once) and once not in ("ilgili", "alakali"))):
        return False                                           # tur 38 (O1): fiyatın kendi sahibi var ("montaj fiyatını ve nakliyeyi",
                                                               # "kombi fiyatını ve montajı", "nakliye ücreti ile montajı", "montajın
                                                               # fiyatını", "montajla ilgili fiyatı"): işin fiyatıdır
    if once and _tutarin_isi(once) and belirtme:
        return True                                            # tur 38 (O1): "montajı fiyatı sonra konuşuruz" sıralıdır
    ardi2 = list(ardi)
    while ardi2[:1] and (ardi2[0] in ("ayrica", "ayri") or re.fullmatch(r"konu(?:s[iu](?:n[iu]|nda|na)?|y[iu]|lar[iu]?)?", ardi2[0])):
        ardi2 = ardi2[1:]                                      # "fiyat konusunu", "fiyatı ayrıca"
    yonelme = bool(re.fullmatch(r"\w+(?:y?[ae]|n[ae])", ws[n]))   # "bu fiyata montajı da konuşuruz" değil
    if _ile_eki(ws[n]) or ardi[:1] in (["ve"], ["veya"], ["ile"]) or once in ("ve", "veya", "ile") \
            or (_ile_eki(once) and _tutarin_isi(once) and not once.startswith(_KOSUL_KISI)) \
            or (ardi[:1] and re.fullmatch(r"konu(?:s[iu](?:n[iu]|nda|na)?|y[iu]|lar[iu]?)?", ardi[0]) and ardi[1:2] == ["ve"]) \
            or (ardi2[:1] and _tutarin_isi(ardi2[0]) and not ardi2[0].startswith(_KOSUL_KISI)
                and (_ile_eki(ardi2[0]) or ardi2[1:2] in (["ile"], ["birlikte"], ["beraber"]))):
        return True                                            # "fiyatı montajla beraber konuşuruz", tur 38: "fiyat konusunu montajla
                                                               # beraber"
    if not yonelme and ardi2[:1] and not _FIYAT_SORU_SOZU.count(ardi2[0]) and not ardi2[0].startswith(_KOSUL_KISI) \
            and (_tutarin_isi(ardi2[0]) or _bekle_disi(ardi2[0])
                 or ardi2[0].startswith(("detay", "kalan", "geri", "odeme", "diger", "gerisi"))) \
            and not re.fullmatch(r"\w+n[iu]n", ardi2[0]):
        return True                                            # tur 38 (O1): bağlaçsız sıra: "fiyatı montajı sonra konuşuruz", "fiyat
                                                               # montaj nakliye", "fiyatı detayları / ödemeyi / teslimi", "fiyatı ayrıca
                                                               # montajı da"
    if not yonelme and any(b in ("de", "da") and (_tutarin_isi(a) or _bekle_disi(a)) for a, b in zip(ws[n + 2:], ws[n + 3:])):
        return True                                            # tur 38 (O1): "fiyatı sonra konuşuruz montajı da"
    if not yonelme and any(_tutarin_isi(a) and not a.startswith(_KOSUL_KISI)
                           and (_ile_eki(a) or ws[k + 1:k + 2] in (["ile"], ["birlikte"], ["beraber"])
                                or ws[k - 2:k] in (["bir", "de"], ["bir", "da"]))
                           for k, a in enumerate(ws) if k > n + 1):
        return True                                            # tur 38: "fiyatı sonra montajla birlikte konuşuruz", "fiyatı konuşuruz
                                                               # bir de montajı"
    if n >= 2 and ws[n + 1:n + 2] in (["de"], ["da"]) and ws[n - 1] in ("de", "da") and _tutarin_isi(ws[n - 2]):
        return True                                            # "montajı da fiyatı da konuşuruz"
    if ws[n + 1:n + 2] in (["de"], ["da"]) and any(a in ("de", "da") and _tutarin_isi(b) for b, a in zip(ws[n + 2:], ws[n + 3:])):
        return True                                            # "fiyat da montaj da sonra"
    for j in range(n - 1, max(-1, n - 4), -1):
        o = ws[j]
        if o in ("dahil", "haric", "harici", "birlikte", "beraber", "olmadan") or (_ile_eki(o) and not o.startswith(_KOSUL_KISI)) \
                or (re.fullmatch(r"\w+(?:l[iu]|s[iu]z)", o) and o not in ("ilgili", "alakali")):
            return True                                        # tur 34: "nakliye dahil fiyat", "kurulumlu fiyat" çatının fiyatıdır;
                                                               # tur 39 (önceden var): "montajcıyla fiyatı" kişiyle konuşmadır
        if not (o.startswith(_FIYAT_KOKU + ("para", "tutar", "maliyet")) or o in _FIYAT_SIFATI):
            break
    return False


_YOK_ADI = ("sorun", "problem", "sikinti", "itiraz", "degisiklik", "engel", "eksik")   # tur 39: "… yok kabul ederiz"
_TAAHHUT_SUPHE = {"insallah", "belki", "herhalde", "heralde", "sanirim", "galiba", "muhtemelen", "umarim", "umariz", "bence", "bizce", "gibi",
                  "simdilik"}


def _taahhut_acik(ham: list[str], n: int, secim) -> bool:
    """Taahhüdün ("kabul ederiz", "onaylarız") parçasındaki söz açık mı (tur 36; tur 37, O1): seçim, hitap, vurgu, nezaket, selam ve
    övgü sözü ("bu şekilde", "tabi ki", "elbette", "eline sağlık", "iyi günler"), kişinin geçmiş bildirimi ("müşteri de onayladı"),
    istek ("çizimi gönderin", "devam edin"), ortaçla "gibi" ("çizildiği gibi", "olduğu gibi"), "o halde". "sonra", "inşallah", "bence",
    "gibi", "diye", "gelince" açık değildir."""
    w = ham[n]
    if secim(w):
        return True
    if w.startswith(_ERTELEYEN_KISI):
        ileri = [y for y in ham[n + 1:n + 6] if y not in ("de", "da", "biz", "ben", "ve", "hem", "olarak")]
        if ileri[:1] and (ileri[0] in ("kabul", "onay") or re.fullmatch(r"onaylar(?:iz|im)|onaylayalim", ileri[0])):
            return True                                        # tur 38: "müşteri de biz de kabul ederiz"
        if ileri[:1] and ileri[0].startswith(_YOK_ADI) and ileri[1:2] in (["yok"], ["yoktur"]):
            return True                                        # tur 39: "müşterinin itirazı yok kabul ederiz"
        return any(_gecmis_fiil(y) or y.startswith("adina") or (y not in ("kabul", "razi") and bool(
            _SECIM_BILDIRIMI.fullmatch(y) or _SOZ_BILDIRIMI.fullmatch(y))) for y in ham[n + 1:n + 4])   # tur 38 (Y1): "müşteri de
                                                               # onayladı kabul ederiz", "müşteri adına"; "müşteri gelsin" değil
    if (w in ("kabul", "onay", "itiraz") and n + 1 < len(ham) and _gecmis_fiil(ham[n + 1])) \
            or (n > 0 and ham[n - 1] in ("kabul", "onay", "itiraz") and _gecmis_fiil(w)):
        return True                                            # tur 39 (Düşük): "müşteri de kabul etti onaylarız", "onay verdi"
    if w.startswith(_YOK_ADI) and ham[n + 1:n + 2] in (["yok"], ["olmaz"], ["yoktur"]):
        return True                                            # tur 38 (Y1): "sorun yok"; tur 39: "sorun yoktur", "itirazı yok", "eksik yok"
    if w in ("sorun", "problem", "sikinti"):
        return False                                           # "müşteriye sorun" değil
    if w in ("yok", "yoktur", "olmaz"):
        return n > 0 and ham[n - 1].startswith(_YOK_ADI)       # "kabul ederiz müşteri yok / devam yok" değil
    if w in ("hic", "herhangi", "bir", "baska") and any(y.startswith(_YOK_ADI) for y in ham[n + 1:n + 3]) \
            and any(y in ("yok", "yoktur", "olmaz") for y in ham[n + 1:n + 4]):
        return True                                            # tur 39: "hiç sorun yok", "herhangi bir sorun yok"
    if bool(re.fullmatch(r"(?:ilk|ikinci|ucuncu|dorduncu|besinci|sonuncu)\w{0,3}", w)) and ham[n + 1:n + 2] in (["de"], ["da"]):
        return False                                           # tur 38 (Y1): "ikincisi de olur kabul ederiz" öteki çatıyı anar
    if re.fullmatch(r"(?:ilk|birinci|ikinci|ucuncu|dorduncu|besinci|sonuncu)\w{0,4}?[dt][ae]", w):
        return False                                           # tur 39 (Y1, önceden var): bitişik "ikincide olur", "ilkide", "sonuncuda"
    return w in _HITAP_SOZU or w in _TAAHHUT_ACIK or w in _KATILMA_KAPANIS or (w in _NEZAKET_ACIK and w != "gibi") \
        or (w not in _TAAHHUT_SUPHE and (_katilma_acik(w) or _katilma_istegi(w))) \
        or (w == "o" and ham[n + 1:n + 2] == ["halde"]) or (w == "ile" and n > 0 and ham[n - 1] in ("hali", "sekli", "plani")) \
        or (w == "gibi" and n > 0 and bool(re.fullmatch(r"\w+[dt][iu]g[iu]", ham[n - 1]))) or w in ("i", "u", "yi", "yu", "olan") \
        or (bool(re.fullmatch(r"\w+[dt][iu]g[iu]", w)) and ham[n + 1:n + 2] == ["gibi"]) \
        or bool(re.fullmatch(r"(?:ilk|ikinci|ucuncu|dorduncu|besinci|sonuncu)\w{0,3}", w)) \
        or (w in ("bence", "bizce") and ham[n + 1:n + 2] in (["de"], ["da"])
            and bool(ham[n + 2:n + 3]) and (ham[n + 2] in _KATILMA_SOZU or ham[n + 2] in _GORUS_DEGERI))   # "bence de olur onaylayalım"


_BEKLEME_OLUMSUZ = re.compile(r"(?:bekle(?:t)?|dondur)(?:m[ae](?:y(?:[iu]n(?:[iu]z)?|[ae]l[iu]m|[iu]z|[ae]c[ae][kg]\w*)"
                              r"|z(?:l[ae]r|s[iu]n(?:[iu]z)?|[iu]z)?|d[ae]n|s[iu]n(?:l[ae]r)?)?|y[ae]m[ae]\w*)")
# tur 40 (Y1): yalnız olumsuz fiil ("bekletmeyin", "beklemeyelim", "bekletmez", "beklemeden", "bekleyemeyiz", emir "bekletme"); bekleme
# adı ("beklemeye", "beklemeyi", "beklemenizi") olumsuz değildir; "bekleme olsun" `_bekleme_adi`'dır
_ERTELEME_OLUMSUZ = re.compile(r"ertele(?:t)?m[ae](?:y[ae]l[iu]m|y[iu]n(?:[iu]z)?|s[iu]n|y[iu]z)")   # "ertelemeyelim"
_BEKLEME_ADI = re.compile(r"(?:bekle(?:t)?|dondur|ertele(?:t)?)m[ae](?:y[ae]|y[iu]|d[ae]|n[iu]z(?:[iu]|[ae])?|m[iu]z(?:[iu]|[ae])?"
                          r"|s[iu]n[iu]|s[iu]n[ae]|k)?")   # tur 41 (önceden var): "ertelemek istiyoruz", "beklememiz lazım"
_BEKLEME_ONERISI = re.compile(r"(?:bekle(?:t)?|dondur|ertele)s[ae](?:k|m|n[iu]z)")
_OLUMSUZ_ARDI = ("yok", "yoktur", "olmaz", "olmasin", "gerekmez", "degil")
_GEREK_ADI = ("gerek", "luzum", "niyet", "ihtiyac", "sart", "hacet", "mecbur")
# tur 41 (O2): "beklemeye vakit / sabrımız / tahammülümüz yok"
_BEKLEME_IMKANI = _GEREK_ADI + ("vakit", "vakt", "sabr", "sabir", "tahammul", "mecal", "takat")
_BEKLEME_ADI_DISI = ("sure", "zaman", "oda", "salon", "yer", "alan", "liste", "sira", "hakk", "bedel", "ucret", "fiyat", "para", "masraf",
                     "tutar", "fark")   # tur 41 (O2): "kamyon bekleme parası"
# tur 41 (O2): bekleme adıyla olumsuzunun arasındaki dolgu ("beklemeye hiç gerek yok", "bekleme falan yok", "bekleme gibi bir durum yok")
_BEKLEME_DOLGU = ("hic", "artik", "falan", "filan", "de", "da", "bir", "bi", "pek", "kesinlikle", "asla", "gibi", "durum", "durumu", "sey",
                  "seyi", "olayi", "bize", "bana", "soz", "konusu")
_BEKLEME_EMRI_ARDI = ("bizi", "beni", "bizleri", "onu", "musteriyi", "ha", "valla", "vallahi", "nolur")   # "bekletme bizi"
# tur 42 (Y1, O3): yalın biçimin ardındaki ivedilik ("bekletme hemen gönder"); "acelemiz yok" değil. Önündeki ad sözü ("kısa bir
# bekleme") onu ad yapar
_BEKLEME_ACIL = ("hemen", "acil", "acilen", "acele", "ivedi", "ivedilikle", "derhal", "cabuk")
_BEKLEME_AD_ONU = ("bir", "bi", "kisa", "uzun", "biraz", "ufak", "az")
# tur 43 (G3): emrin dolgusu ("bizi bekletme artık", "bekletme de hemen başla", "bekletme sakın"); nesne ("bizi uzun bekletme")
_BEKLEME_EMRI_DOLGU = ("artik", "hic", "de", "da", "sakin", "hadi", "yeter", "ya", "yahu", "be")
_BEKLEME_EMRI_GUCLU = ("sakin", "hadi", "yeter", "olur", "sefer")    # yalnız emirde gelir ("ne olur", "bu sefer")
_BEKLEME_NESNESI = ("bizi", "beni", "bizleri", "onu", "musteriyi", "musterimizi", "kimseyi", "insanlari", "millet", "milleti")


def _bekleme_emri(ham: list[str], n: int) -> bool:
    """Yalın bekleme adı (`ham[n]`: "bekleme", "bekletme") olumsuz emir mi (tur 41, tur 42 Y1, tur 43 G3, G6): ardı boş, "lütfen",
    hitap, nesne ya da ivedilik ("bekletme", "bekletme bizi", "bekletme hemen gönder", "bekletme de hemen başla"), ya da emir dolgusu
    ("bekletme sakın / yeter / hadi / ne olur / bu sefer"); önünde nesne varsa ("bizi bekletme artık") her zaman. Yalnız zayıf dolgu
    ("bekletme artık / hiç", "bekleme de") iki okumalıdır (hakem tur 42, 43), sorulur. "bekleme gibi", "bekleme söz konusu", "kısa bir bekleme", "bekleme çabuk
    biter", "bekleme hemen hemen 1 hafta" addır."""
    if any(x in _BEKLEME_NESNESI for x in ham[max(0, n - 2):n]):
        return True
    if n and ham[n - 1] in _BEKLEME_AD_ONU:
        return False
    j = n + 1
    while j < len(ham) and (ham[j] in _BEKLEME_EMRI_DOLGU or (ham[j] == "ne" and ham[j + 1:j + 2] == ["olur"])
                            or (ham[j] == "olur" and ham[j - 1] == "ne") or (ham[j] == "bu" and ham[j + 1:j + 2] == ["sefer"])
                            or (ham[j] == "sefer" and ham[j - 1] == "bu")):
        j += 1
    s = ham[j] if j < len(ham) else ""
    s2 = ham[j + 1] if j + 1 < len(ham) else ""
    if not s and j > n + 1 and not any(x in _BEKLEME_EMRI_GUCLU for x in ham[n + 1:j]):
        return False                                           # yalnız zayıf dolgu ("bekletme artık / hiç", "bekleme de") iki okumalıdır
    if s == "ha" and "ha" in ham[j + 1:j + 4]:
        return False                                           # "bekleme ha bugün ha yarın": "ha … ha" bağlacıdır, emir değil
    return not s or s == "lutfen" or s in _HITAP_SOZU or s in _BEKLEME_EMRI_ARDI \
        or (s in _BEKLEME_ACIL and s2 not in _OLUMSUZ_ARDI and s2 not in _BEKLEME_ACIL and not s2[:1].isdigit()
            and s2 not in ("olur", "olacak", "oluyor") and not s2.startswith(("bit", "gec", "sur", "uza")))


def _bekleme_ardi(ham: list[str], n: int) -> list[str]:
    """Bekleme adının ardındaki sözler, dolgu ve yinelemesiz ("bekleme mekleme yok"; tur 41, O2)."""
    w = ham[n]
    return [x for x in ham[n + 1:n + 6] if x not in _BEKLEME_DOLGU and x != "m" + w[1:]]


def _bekleme_olumsuzu(x: str) -> bool:
    """Bekleme adının ardındaki söz onu olumsuzlar mı (tur 41, O2): "yok", "olmaz", "istemiyoruz", "olmadan", "yapmadan", "almayın",
    "yapmayın"."""
    return x in _OLUMSUZ_ARDI or bool(_OLUMSUZ_FIIL.fullmatch(x)) or bool(re.fullmatch(r"\w+m[ae](?:d[ae]n|y[iu]n(?:[iu]z)?)", x)) \
        or bool(re.fullmatch(r"\w+m[iu]yo\w*", x))           # tur 42 (önceden var): "beklemek istemiyoz"


def _bekleme_adinin_olumsuzu(ws: list[str], i: int) -> bool:
    """`ws[i]`'deki olumsuz fiil önündeki bekleme adını mı olumsuzluyor (tur 41, önceden var): "beklemek istemiyoruz", "beklemeye
    almayın", "bekleme yapmayın", "beklemeye gerek görmüyoruz", "dondurmayı düşünmüyoruz". Seçimin reddi değildir."""
    j = i - 1
    while j >= 0 and i - j <= 3 and (ws[j] in _BEKLEME_DOLGU or ws[j].startswith(_BEKLEME_IMKANI)):
        j -= 1
    return j >= 0 and bool(_BEKLEME_ADI.fullmatch(ws[j]))


def _bekleme_olumsuz(ws: list[str]) -> bool:
    """Bekleme sözü olumsuz mu (tur 39, O4): "bekleyemeyiz", "bekletmeyin", "bekletmeden", "beklemek yok", "dondurmayalım". Erteleme
    değildir. "bekleyelim", "beklemede", "beklesin" değil."""
    return any(_BEKLEME_OLUMSUZ.fullmatch(w) for w in ws) \
        or any(re.fullmatch(r"bekl\w*|dondur\w*", a) and (b in ("yok", "olmaz", "olmasin")
                                                         or (b.startswith(_GEREK_ADI) and c in _OLUMSUZ_ARDI))
               for a, b, c in zip(ws, ws[1:], ws[2:] + [""]))   # tur 40: "beklemeye gerek yok"


def _bekleme_adi(ham: list[str]) -> bool:
    """Bekleme adıyla ya da önerisiyle kurulmuş erteleme mi (tur 40, Y1): "beklemeye alalım", "beklemeyi tercih ederiz", "bekleme
    olsun", "beklemenizi rica ederiz", "biraz beklesek olmaz mı". "beklemeye gerek yok", "beklemek yok", "bekleme süresi", "beklesek
    olmaz" (beklenemez) değil."""
    for n, w in enumerate(ham):
        s = ham[n + 1] if n + 1 < len(ham) else ""
        s2 = ham[n + 2] if n + 2 < len(ham) else ""
        if _BEKLEME_ONERISI.fullmatch(w):
            if not (s == "olmaz" and s2 not in ("mi", "mu")):
                return True
            continue
        if not _BEKLEME_ADI.fullmatch(w):
            continue
        if re.fullmatch(r"(?:bekle(?:t)?|dondur|ertele(?:t)?)m[ae]", w) and _bekleme_emri(ham, n):
            continue                                           # "1 olsun, bekletme" olumsuz emirdir; tur 41 (O2): "bekletme hemen gönder";
                                                               # tur 42 (Y1, O3): "bekleme gibi", "bekleme söz konusu", "bekleme ama
                                                               # kısa", "kısa bir bekleme" addır; tur 43 (G3): "bizi bekletme artık"
        ardi = _bekleme_ardi(ham, n)
        s = ardi[0] if ardi else ""
        s2 = ardi[1] if len(ardi) > 1 else ""
        if _bekleme_olumsuzu(s) or s.startswith(_BEKLEME_ADI_DISI) \
                or (s.startswith(_BEKLEME_IMKANI) and _bekleme_olumsuzu(s2)):
            continue
        return True
    return False


def _bekle_gor(ham: list[str], secim, tum: list[str] = ()) -> bool:
    """Cümle seçimi erteliyor mu (tur 29): yalnız erteleme sözüyle kurulmuş kısa söz ("sonra", "ama sonra", "şimdi değil", "bekliyoruz",
    "acele yok"), bekleyip görme sözü ("teklif gelsin bakalım", "teklifi görelim") ya da koşullu rıza ("müşteri razı olması lazım").
    "Teklif bekliyoruz", "sonra teklifi gönderin" değil. Tur 30 ara gerileme: öteki konuyu ("diğer konuları sonra konuşuruz") ya da
    mesajda bildirilmiş onayı ("müşteri onayladı, ekibimizle bakacağız") bekleyen söz seçimi bekletmez; karşıtlık ya da fiyat sözü varsa
    ("beğendi ama fiyatına bakalım") bekletir. Tur 30: bildirim muafiyeti bekleme sözünün kendi tümleciyle ("ekibimizle", "teklif
    gelsin"); "müşteri beğendi, bakalım ne olacak" bekletir. Aciliyet ("2 olsun, acele", "acele bekliyoruz") erteleme değildir. Tur 40
    (Y1): bekleme adı ("beklemeye alalım", "bekleme olsun") ertelemedir."""
    if _bekleme_adi(ham):
        return True
    tumlec = [w for w in ham if not (secim(w) or w in _BEKLE_GOR or w in _ERTELE_KALIBI or w in _HITAP_SOZU or w in _YUKLEM_SOZU
                                     or w in ("ne", "neler", "olacak", "olur", "nasil", "de", "da", "ki") or w.startswith(_ERTELEYEN_KISI)
                                     or _SECIM_BILDIRIMI.fullmatch(w) or _SOZ_BILDIRIMI.fullmatch(w))]
    catinin_fiyati = any(w.startswith(_FIYAT_KOKU + ("para", "tutar", "maliyet")) and _fiyat_catiya_bagli(ham, n) for n, w in enumerate(ham))
    if (any(w in _BEKLE_GOR for w in ham) or ham[-2:] in (["ona", "gore"], ["buna", "gore"])) \
            and (catinin_fiyati or not any(_bekle_disi(w) or _is_kalemi(w) for w in ham)) \
            and not (_secim_bildirildi(list(tum) or ham) and tumlec
                     and not any(w in ("ama", "fakat", "ancak") or w.startswith(_FIYAT_KOKU) for w in ham)):
        return True                                            # "teklif gelsin ona göre"; "ona göre fiyat verin" değil; tur 36 (önceden
                                                               # var): "montajı ve fiyatı konuşuruz" fiyatı da bekletir, "montaj
                                                               # fiyatını konuşuruz" değil
    if any(w == "razi" and n + 1 < len(ham) and ham[n + 1].startswith(_RAZI_KOSULU) for n, w in enumerate(ham)):
        return True
    if any(w == "kabul" and n + 1 < len(ham)
           and re.fullmatch(r"etme\w*|eder|ederse\w*|ederler|edece[kg]\w*|etse\w*|edebilir\w*|edermi\w*|ederdi\w*", ham[n + 1])
           for n, w in enumerate(ham)):
        return True                                            # tur 34 (Y3): "müşteri kabul etmez", "müşteri kabul eder"
    taahhut = {m for n, w in enumerate(ham) for m in (n, n + 1)
               if (w == "kabul" and re.fullmatch(r"eder(?:iz|im)|edelim", (ham[n + 1:n + 2] or [""])[0]))
               or (w == "onay" and re.fullmatch(r"verir(?:iz|im)|verelim", (ham[n + 1:n + 2] or [""])[0]))} \
        | {n for n, w in enumerate(ham) if re.fullmatch(r"onaylar(?:iz|im)|onaylayalim", w)}
    if taahhut and any(n not in taahhut and not _taahhut_acik(ham, n, secim) for n, w in enumerate(ham)):
        return True                                            # tur 36 (Y1, Y3): "sonra kabul ederiz", "kabul ederiz inşallah / bence",
                                                               # "sonra onaylarız"; "2 olsun, kabul ederiz", "biz kabul ederiz bu haliyle" değil
    simdiki = [n for n, w in enumerate(ham) if (w == "kabul" and ham[n + 1:n + 2] in (["ediyoruz"], ["ediyorum"]))
               or w in ("onayliyoruz", "onayliyorum")]
    if simdiki and any(w.startswith(_SONRAKI_ZAMAN) or (w in _TAAHHUT_SUPHE and ham[n + 1:n + 2] not in (["de"], ["da"]))
                       for n, w in enumerate(ham)):
        return True                                            # tur 37 (iki okuma): "sonra kabul ediyoruz" "ardından" da "ileride" de olur
    if "insallah" in ham and "olur" in ham and all(secim(w) or w in ("olur", "insallah", "de", "da") or w in _HITAP_SOZU for w in ham):
        return True                                            # tur 37 (iki okuma): "olur inşallah" dilek de olasılık da olur
    kalan = [w for w in ham if not (secim(w) or w in _HITAP_SOZU or (w in _YUKLEM_SOZU and w != "olmasin"))]
    acele_yok = [n for n, w in enumerate(kalan) if w.startswith(_ACIL_SOZU) and kalan[n + 1:n + 2]
                 and (kalan[n + 1] in ("yok", "degil", "gerekmez", "olmasin", "olmaz") or kalan[n + 1].startswith("etme")
                      or (kalan[n + 1] in ("gerek", "sart") and kalan[n + 2:n + 3] in (["yok"], ["degil"])))]
    olumsuz = {n + 1 for n in acele_yok} | {n + 2 for n in acele_yok}   # tur 32 (O6): "acil gerek" ivediliktir, "acele gerek yok" değil                       # tur 31 (Y3): "hemen değil", "hemen olmasın", "acil değil" ertelemedir
    if any(w.startswith(_ACIL_SOZU) for w in kalan) and not acele_yok:
        return False                                           # tur 30 (O2): "2 olsun, acele", "acele bekliyoruz" aciliyettir
    amalar = [n for n, w in enumerate(kalan) if w in ("ama", "fakat", "ancak")]
    son = kalan[amalar[-1] + 1:] if amalar else []
    if son and not _bekleme_olumsuz(son) and all(w in _ERTELE_KALIBI or re.fullmatch(r"bekl\w*|dondur\w*", w) for w in son) \
            and any(w.startswith(_ERTELE_IPUCU + ("dondur",)) for w in son):
        return True                                            # tur 38 (önceden var): "güzel ama sonra", "bence de güzel ama bekleyelim",
                                                               # "ama şimdilik donduralım"; "ama teklif bekliyoruz" değil
    belge = [w for w in kalan if w.startswith(("plan", "cizim", "teklif", "proje", "pdf", "dosya"))]
    if belge and ("sonra" not in kalan or any(re.fullmatch(r"bekl\w*", w) for w in kalan)):
        return False                                           # tur 31 (Y4): "plan sonra" ertelemedir; "teklif bekliyoruz" değil
    return bool(kalan) and not _bekleme_olumsuz(kalan) \
        and all(w in _ERTELE_KALIBI or re.fullmatch(r"bekl\w*", w) or w.startswith(_ACIL_SOZU) or n in olumsuz
                or w in belge for n, w in enumerate(kalan)) \
        and (any(w.startswith(_ERTELE_IPUCU) for w in kalan) or bool(acele_yok))


def _plan_cumlesi(h: str) -> bool:
    """Çatı sözü olmadan planı anan, kendi yüklemi olan söz ("plan aynı kalsın", "planı değiştirmeyin"; hakem tur 8, D1): seçim cümlesine
    virgülsüz bağlanırsa ("Plan aynı kalsın çatı K olsun") yüklemden sonra ayrılır; plan sözü çatının adını taşımaz."""
    sozler = CO.norm(h).split()
    return any(w.startswith("plan") for w in sozler) and not any(w.startswith("cati") for w in sozler) \
        and any(w in _YUKLEM_SOZU or CO._KALSIN_T.fullmatch(w) for w in sozler)


def _acik_secim(h: str, katalog: Katalog, taban: dict, st: dict) -> bool:
    """Cümle tek başına açık bir çatı seçimi mi (hakem tur 8, Y2): yalnız seçim sözcüklerinden kurulmuş (setin kodu, yalın numarası,
    etiket harfi, sıra sözü, çatı ve bağlam sözü, hitap) ve kodu, etiketi ya da çatı sözü, yoksa yüklemi var ("K olsun", "Çatı K", "2
    olsun", "Çatı 2.", "PA-06-K"). "Son olarak teşekkürler", "PA-06 müşterisi", tek başına "2" ve eksiltili devam açık seçim değildir."""
    kod, sozler, harfler, numaralar, sira = _secim_sozleri(h, katalog, taban, st)
    if _eksiltili(h) or not all(w in numaralar or w in harfler or w in sira or w in _CATI_BAGLAM or w.startswith("cati") or w in _NUMARA
                                or _nezaket(w) for w in sozler):
        return False
    secim = kod or any(w in numaralar or w in harfler or w in sira for w in sozler)
    guclu = kod or any(w in harfler or w.startswith("cati") or w in _YUKLEM_SOZU for w in sozler)
    return (secim and guclu) or (_kendi_catisi_cumlesi(sozler) and any(w.startswith("cati") for w in sozler))


def _kendi_yuklemi(h: str) -> bool:
    """İstek cümlesinin kendi yüklemi ya da kendi sayısı, ölçüsü var mı ("yatak odası 2 penceresi 120x180", "dışlar 140'lık", "banyoya
    pencere ekleyin"). "banyo", "yatak odası sayısı" gibi yüklemsiz ve sayısız söz önceki sayının devrik cümlesidir ("2 olsun banyo"):
    ayrılmaz. Adet sayısı ("banyo 2 tane", "pencere 2 adet") kendi sayısı değildir (hakem tur 8, O3)."""
    sozler = CO.norm(h).split()
    return any(w[:1].isdigit() and not (i + 1 < len(sozler) and sozler[i + 1].startswith(("tane", "adet"))) for i, w in enumerate(sozler)) \
        or any(w in _YUKLEM_SOZU or w.startswith(_ISTEK_FIILI) for w in sozler)


def _cati_adimi_on_okuma(metin: str | None, katalog: Katalog, taban: dict, st: dict) -> str:
    """İE-42 (hakem tur 6, tur 7): onaydan sonraki çatı setinde mesaj okunmadan önce bayinin yazımı düzenlenir (sözcük eklenmez):
    - setin çatı kodu tire ya da boşlukla yazılmışsa ("PA-06K", "pa 06k", "PA06-K") gösterimine çevrilir ("PA-06-K"; tur 6, O1);
    - tek başına "N." ve ardından istek, mesajda ayrı bir seçim cümlesi varsa maddeye katılır ("2 olsun. 2. yatak odası penceresi …" → "2
      yatak odası penceresi …"); seçim cümlesi yoksa katılmaz, `_cati_atiflari` sorar (tur 7, Y1, Y2: numaralı listede çatı yanlış
      okunuyordu; tur 6'nın oda sözüne bakan birleştirmesi kalktı);
    - seçim cümlesi istek cümlesine virgülsüz bağlanmışsa yüklemden sonra ayrılır ("K olsun ama yatak odası 2 penceresi 120x180 olsun" →
      "K olsun, yatak odası 2 penceresi 120x180 olsun"; tur 6, Y1). Sol yan istek değil ve seçim sözü taşıyor; sağ yan istek, kendi
      yüklemi, sayısı ya da ölçüsü var ve çatı adı taşımıyor (tur 7, Y3: "2 olsun banyo", "3 olsun yatak odası sayısı" devrik cümledir;
      "3 olsun yalnız cumba yatak odasının üstünde olsun" koşullu seçimdir: ayrılmaz, sorulur);
    - istek cümlesinden sonra virgülsüz gelen seçim de ayrılır ("yatak odası 2 penceresi 120x180 olsun 2 olsun"; tur 7, Y4);
    - yüklemden sonraki hitap ve teşekkür seçim cümlesinde kalır ("K olsun eline sağlık mutfak …"; tur 7, D3). Soru cümlesi ayrılmaz.
    Virgüllü yazımla aynı okuma: çatı seçilir, istek aynı revizyonda uygulanır."""
    m = metin or ""
    b = _BASTAKI_SELAM.match(m)
    if b:
        m = m[b.end():]                                        # tur 28: "Merhaba hocam 1 olsun" → "1 olsun"; tur 29: baştaki selam
                                                               # atılır ("Abi nasılsın 1 olsun" selamı istek sanıyordu)
    # tur 28: konuşma dilinde gelecek zaman ("soracam", "bakıcaz", "gelicem") yazı diline çevrilir ("soracağım", "bakacağız", "geleceğim")
    m = re.sub(r"\b(bak|sor|gel|g[öo]r|d[öo]n|kal|ver|bil|de[ğg]i[şs]tir)c([ae])(k|m|z)\b",
               lambda x: x.group(1) + x.group(2) + "c" + x.group(2) + ("k" if x.group(3) == "k" else "ğ" + ("ı" if x.group(2) == "a" else "i")
                                                                    + x.group(3)), m, flags=re.IGNORECASE)   # "bakcak", "sorcam"
    m = re.sub(r"\b(\w{2,}?)[aıeiuü]c([ae])k\b", lambda x: x.group(1) + x.group(2) + "c" + x.group(2) + "k", m)   # "bakıcak"
    m = re.sub(r"\b(\w{2,}?)[aıeiuü]c([ae])(m|z)\b",
               lambda x: x.group(1) + x.group(2) + "c" + x.group(2) + "ğ" + ("ı" if x.group(2) == "a" else "i") + x.group(3), m)
    # hakem tur 11 (D-1): "Çatıya gelince" ("çatı konusunda") söylem sözüdür; istek ya da zaman bağı değildir, atılır
    m = re.sub(r"\b[çc]at[ıi](?:ya|\s+konusuna|\s+kısmına|\s+tarafına)\s+gelince\b[\s,:;-]*", "", m, flags=re.IGNORECASE)
    # hakem tur 13 (Düşük, önceden var): "değişiklik istemiyoruz", "değişiklik gerekmiyor" "değişiklik yok" demektir; olumsuz fiil seçimi
    # olumsuzlamaz ("1 olsun, onaylıyoruz, değişiklik istemiyoruz" soruluyordu)
    # tur 15 (O-3): "çatıda değişiklik istemiyoruz" da çevrilir; çatıya bağlı "değişiklik yok" evin kendi çatısıdır (`_cati_atiflari`)
    m = re.sub(r"\b((?:ba[şs]ka\s+)?(?:bir\s+)?de[ğg]i[şs]iklik)\s+(?:istemiyoru[mz]|istemeyiz|gerekmiyor|gerekmez)\b", r"\1 yok", m,
               flags=re.IGNORECASE)
    for x in st.get("adaylar") or []:
        kod = str(x.get("kod") or "").upper()
        p = re.fullmatch(r"([A-ZÇ]+)(\d+)([A-Z])", kod)
        a = katalog.aday(kod)
        if p is None or a is None:
            continue
        on = r"[\s\-_.]*".join("[çc]" if c == "Ç" else re.escape(c.lower()) for c in p.group(1))
        desen = rf"(?<!\w){on}[\s\-_.]*0*{p.group(2).lstrip('0') or '0'}[\s\-_.]*{p.group(3).lower()}(?!\w)"
        m = re.sub(desen, SC.gosterim(a), m, flags=re.IGNORECASE)

    def istek(x: str) -> bool:
        return bool(_cati_icerik_cumleleri(x, katalog, taban, st))

    # tek başına "N." parçası ardından istek geliyorsa ve mesajda ayrı bir seçim cümlesi varsa ("2 olsun. 2. yatak odası penceresi …",
    # "K olsun\n1. yatak odası 2 penceresi …\n2. kapılar ahşap") "N." maddenin ya da odanın sıra sayısıdır: maddeye katılır. Seçim cümlesi
    # yoksa ("1. yatak odası …\n2. mutfak …") katılmaz; `_cati_atiflari` sorar (hakem tur 7, Y1, Y2; tur 6 Y2).
    parcalar = _cumleler(m)
    numara = [bool(_SIRA_NUMARASI.fullmatch(x)) and n + 1 < len(parcalar) and istek(parcalar[n + 1]) for n, x in enumerate(parcalar)]
    if any(numara) and any(not _SIRA_NUMARASI.fullmatch(x) and not _soru_cumlesi(x) and not istek(x)
                           and _acik_secim(x, katalog, taban, st) for x in parcalar):
        m = "".join(x.strip().rstrip(".") + " " if numara[n] else x for n, x in enumerate(parcalar))

    def bol(h: str, soru: bool = False) -> str:
        for y in _YUKLEM.finditer(h):
            sol, i = h[:y.end()], y.end()
            karsitlik = False
            while True:                                        # bağlaç atılır, hitap ve teşekkür sol yanda kalır
                b = _YUKLEM_BAGLACI.match(h, i)
                if b:
                    karsitlik = karsitlik or CO.norm(b.group(0)).split()[0] in ("ama", "fakat", "ancak")
                    i = b.end()
                    continue
                z = re.compile(r"[ \t]+(\S+)").match(h, i)
                if z and (CO.norm(z.group(1)) in _SECIM_NEZAKET or not CO.norm(z.group(1))):
                    sol, i = sol + z.group(0), z.end()
                    continue
                break
            sag = h[i:]
            if not CO.norm(sol) or not CO.norm(sag):
                continue
            sol_istek, sag_istek = istek(sol), istek(sag)
            sag_sozler = CO.norm(sag).split()
            ilk = (sag_sozler or [""])[0]
            plan_istegi = sag_istek and (soru is False) and any(_konu_adi(w) or _yer_koku(w) or w[:1].isdigit() for w in sag_sozler)
            if not sol_istek and not plan_istegi and not karsitlik and _bitisik_secim(sol, katalog, taban, st) and not _eksiltili(sol) \
                    and not (_SORU_EKI.fullmatch(ilk) or ilk in _BITISIK_DEVAM or ilk.startswith(("diye", "ded", "diy", "der", "dem"))) \
                    and _bitisik_olumlu(sag_sozler):
                return f"{sol}, {bol(sag.lstrip(), soru)}"     # tur 28: virgülsüz seçim + çatı dışı söz ("1 olsun teklifi gönderin", "1
                                                               # olsun ne zaman gelir", "2 olsun müşteri onu beğendi"); virgüllü gibi okunur.
                                                               # Tur 29 (Y1, O1): yalnız olumlu söz ayrılır (`_bitisik_olumlu`); "1 olsun
                                                               # ama sonra", "2 olsun eşine soruyor" ayrılmaz, sorulur
            if soru:
                continue
            # çatı adı taşıyan istek seçimden ayrılmaz ("3 olsun yalnız cumba yatak odasının üstünde olsun"): koşullu seçimdir, sorulur
            cati_istegi = any(w.startswith(_CATI_AD_KOKU) for w in CO.norm(sag).split())
            if (not sol_istek and sag_istek and not cati_istegi and _secim_belirteci(sol, katalog, taban, st) and _kendi_yuklemi(sag)) \
                    or (sol_istek and not sag_istek and not _eksiltili(sag) and _secim_belirteci(sag, katalog, taban, st)) \
                    or (not sol_istek and not sag_istek and ((_plan_cumlesi(sol) and _secim_belirteci(sag, katalog, taban, st))
                                                              or (_plan_cumlesi(sag) and _secim_belirteci(sol, katalog, taban, st)))):
                return f"{sol}, {bol(sag.lstrip())}"
        return h

    return "".join(bol(h, soru=True) if _soru_cumlesi(h) else bol(h) for h in _cumleler(m))


def _bitisik_secim(sol: str, katalog: Katalog, taban: dict, st: dict) -> bool:
    """Virgülsüz yazımın sol yanı açık bir seçim mi: `_acik_secim` ya da sıra zamiri ve yüklem ("ilki kalsın", "ikincisi olsun")."""
    if _acik_secim(sol, katalog, taban, st):
        return True
    sozler = CO.norm(sol).split()
    return any(_SORU_SIRASI.fullmatch(w) for w in sozler) and any(w in _YUKLEM_SOZU for w in sozler) \
        and all(_SORU_SIRASI.fullmatch(w) or w in _YUKLEM_SOZU or w in _CATI_BAGLAM or w.startswith("cati") or _nezaket(w) for w in sozler)


# tur 28: selam ve hitapla başlayan virgülsüz seçim ("Merhaba hocam 1 olsun", "Hocam iyi misiniz 1 olsun"): selamdan sonra ayrılır
_SELAM_DESENI = (r"(?:merhabalar|merhaba|selamlar|selam|slm|mrb|g[üu]nayd[ıi]n|iyi\s+(?:g[üu]nler|ak[şs]amlar|[çc]al[ıi][şs]malar)"
               r"|kolay\s+gelsin|selam[üu]n\s*aleyk[üu]m)")
_SELAM_HITAP_DESENI = r"(?:\s+(?:hocam|hoca|abi|abim|abla|usta|ustam|karde[şs]im|reis|bey|efendim))*"
_BASTAKI_SELAM = re.compile(                                   # tur 30 (Düşük): hitap önde ("Hocam merhaba"), iki selam ("Merhaba hocam
    r"^(\s*(?:(?:(?:hocam|hoca|abi|abim|abla|usta|ustam|karde[şs]im|reis|efendim)\s+)?"   # iyi akşamlar"), "Selamünaleyküm"
    + _SELAM_DESENI + _SELAM_HITAP_DESENI + r"(?:\s+" + _SELAM_DESENI + _SELAM_HITAP_DESENI + r")?" +
    r"(?:\s+(?:iyi\s*mi(?:siniz|sin)|iyimi(?:siniz|sin)|nas[ıi]ls[ıi]n(?:[ıi]z)?))?"
    r"|(?:hocam|hoca|abi|abim|abla|usta|ustam|karde[şs]im|reis|efendim)\s+(?:iyi\s*mi(?:siniz|sin)|iyimi(?:siniz|sin)|nas[ıi]ls[ıi]n(?:[ıi]z)?)))"
    r"(?:[ \t]*[,.!?]+)?[ \t]+(?=\S)(?!(?:hocam|hoca|abi|abim|abla|usta|ustam|karde[şs]im|reis|bey|efendim|iyi|nas[ıi]l)\b)", re.IGNORECASE)


# tur 29 (hakem Y1, O1, O2): virgülsüz seçimden sonra ayrılan söz yalnız olumludur: teklif isteği ("teklifi gönderin", "teklif atar
# mısınız", "teklif ne zaman gelir"), müşterinin bildirilmiş onayı ("müşteri kabul etti", "onu seçti", "onay verdi"), selam, teşekkür ve
# veda. Öteki her söz (erteleme, bekleme, kararsızlık, başkasına soru, soru biçimli istek) ayrılmaz; cümle bütün olarak okunur, sorulur.
_BITISIK_OLUMLU = {"tamam", "tmm", "evet", "ok", "okey", "olur", "kesin", "kesinlikle", "insallah", "hayirli", "olsun",
                   "hayirlara", "musteri", "musterimiz", "musterim", "musteriye", "o", "onu", "bunu", "de", "da", "ve", "onayladi",
                   "onayladilar", "onaylandi", "onayladik", "onayladim", "onayliyoruz", "onayliyorum", "onaylariz", "begendi",
                   "begendiler", "begendik", "secti", "sectiler", "sectik", "istedi", "istediler", "kabul", "etti", "ettiler", "ettik",
                   "edildi", "anlastik", "anlasildi", "son", "karar", "selam", "selamlar", "saygilar", "saygilarimla", "gorusuruz",
                   "gorusmek", "uzere", "tesekkurler", "tesekkur", "ederim", "ederiz", "sagolun", "sagol", "saol", "lutfen", "rica",
                   "simdiden", "mail", "maile", "mailden", "maille", "mailine", "eposta", "whatsapp", "whatsapptan", "wp", "wpden",
                   "watsap", "buradan", "buraya", "bize", "bana", "hemen", "cok", "gercekten", "bayagi", "pek", "onay", "onayi",
                   "onayini", "onayimiz", "onayimizi", "ne", "zaman", "nezaman", "gelir", "gelecek", "teslim",
                   # tur 30 (O1): onay ve beğeni ("tamamdır", "aynen", "süper", "çok güzel olmuş", "müşteri bayıldı", "eşi de beğendi",
                   # "müşteri böyle istiyor", "müşterinin seçimi bu"), "acil", "aslında" (tek başına)
                   "tamamdir", "aynen", "super", "guzel", "olmus", "harika", "mukemmel", "valla", "vallahi", "bayildi", "bayildilar",
                   "esi", "esim", "boyle", "istiyor", "istiyorlar", "istiyoruz", "musterinin", "secimi", "secimimiz", "bu", "acil",
                   "aslinda", "tekrar", "yeniden", "mutlu", "memnun"}
_BITISIK_TEKLIF = ("teklif", "pdf", "cizim", "proje", "dosya", "liste", "fiyat", "plan")
_BITISIK_TEKLIFLE = {"bekliyoruz", "bekliyorum", "bekleriz", "ne", "zaman", "nezaman", "gelir", "gelsin", "gelecek", "kac", "gunde",
                     "simdi", "kadar", "olarak", "bugun", "sonra"}
_BITISIK_ISTEK = ("gonder", "ilet", "yolla", "hazirla", "ciz")       # tur 30 (O1): "hemen çizin", "yeniden çizin"
# tur 30 (O1): başka konunun süreç sorusu ("montaj ne zaman", "kapora ne kadar", "montaja kaç usta gelir", "müşteri yarın imzaya gelecek")
_BITISIK_SUREC_KONU = ("montaj", "kapora", "nakliye", "teslim", "odeme", "fiyat", "usta", "ekip", "kurulum", "sevk", "imza")
_BITISIK_SUREC_SORU = {"ne", "zaman", "nezaman", "kadar", "kac", "gun", "gunde", "gunu", "hafta", "haftada", "gelir", "gelecek", "olur",
                       "yapilir", "baslar", "biter", "bugun", "yarin", "kisi", "olacak", "iki", "uc", "yeter", "yeterli"}
# tur 30 (O1): başka konuyu sonraya bırakma ("detayları sonra konuşuruz", "diğer konuları sonra hallederiz")
_BITISIK_DEVIR_KONU = ("detay", "kalan", "ayrinti", "geris", "tarih", "isleri", "isler")   # "diğer / öteki" yalnız sıfat (tur 31, O6)
_BITISIK_DEVIR_SOZU = {"sonra", "konusuruz", "konusalim", "bakariz", "hallederiz", "halledelim", "goruruz", "ayrica", "de", "da", "yarin",
                       "haftaya", "netlesecek", "netlesir", "belli", "olur"}   # tur 31 (önceden var): "ayrıntıları yarın konuşalım"
_ZAMIR_DE = {"onu", "bunu", "sunu", "digerini", "digerine", "digerleri", "digerlerini", "oburunu", "otekini", "ikisini", "hepsini", "onun",
             "bunun", "o", "bu"}


def _bitisik_devir_var(ws: list[str]) -> bool:
    """Virgülsüz sağ yanda başka konuyu sonraya bırakma sözü var mı ("detayları sonra konuşuruz")."""
    return any(w.startswith(_BITISIK_DEVIR_KONU) or _KONU_ADI_SOZU.fullmatch(w) or w in ("diger", "oteki", "baska") for w in ws)


_BITISIK_AT = {"at", "atin", "atiniz", "atar", "atarsiniz", "atarsin", "atarmisin", "atarmisiniz", "atabilir", "atabilirsiniz",
               "atabilirmisiniz", "atabilirmisin", "atsaniz", "atarmsn"}


def _bitisik_olumlu(ws: list[str]) -> bool:
    """Virgülsüz seçimin sağ yanı yalnız olumlu sözden mi kurulmuş (tur 29): teklif isteği, bildirilmiş onay, selam, teşekkür, veda."""
    if not ws:
        return False
    def istek_fiili(w: str) -> bool:
        return w in _BITISIK_AT or (w.startswith(_BITISIK_ISTEK) and not w.startswith("cizim")
                                    and not re.match(r"(?:gonder|ilet|yolla|hazirla|ciz)m[ae]", w))
    teklif = any(w.startswith(_BITISIK_TEKLIF) or istek_fiili(w) for w in ws)
    istek = any(istek_fiili(w) for w in ws)
    if any(a in _ZAMIR_DE and b in ("de", "da") for a, b in zip(ws, ws[1:])):
        return False                                           # tur 31 (Y4): "1 olsun onu da çizin" öteki çatının isteğidir
    if "sonra" in ws and teklif and not istek and not _bitisik_devir_var(ws):
        return False                                           # tur 31 (Y4): "1 olsun plan sonra"; "teklifi sonra gönderin" değil
    surec = any(w.startswith(_BITISIK_SUREC_KONU) and not w.startswith("imzal") for w in ws)   # "imzalayacak" değil
    devir = any(w.startswith(_BITISIK_DEVIR_KONU) or _KONU_ADI_SOZU.fullmatch(w) or w in ("diger", "oteki", "baska") for w in ws)
    for n, w in enumerate(ws):
        onceki, sonraki = (ws[n - 1] if n else ""), (ws[n + 1] if n + 1 < len(ws) else "")
        if w in _BITISIK_OLUMLU or w in _HITAP_SOZU or istek_fiili(w) or w.startswith(_BITISIK_TEKLIF):
            continue
        if (teklif and w in _BITISIK_TEKLIFLE) or (surec and (w in _BITISIK_SUREC_SORU
                                                            or (w.startswith(_BITISIK_SUREC_KONU) and not w.startswith("imzal")))) \
                or (devir and (w in _BITISIK_DEVIR_SOZU or w.startswith(_BITISIK_DEVIR_KONU) or _KONU_ADI_SOZU.fullmatch(w)
                               or w in ("diger", "oteki", "baska"))):
            continue
        if w in ("verdi", "verdik", "verdiler", "verildi", "veriyoruz", "veriyorum", "verdim", "veriyor", "veriyorlar") \
                and onceki.startswith(("karar", "onay", "ok", "okey", "olur")):
            continue                                           # "onay verdi", "müşteri ok verdi"
        if w == "var" and onceki.startswith(("onay", "karar", "izin")):
            continue                                           # tur 30: "müşterinin onayı var"
        if w in ("dedi", "dediler", "dedik", "dedim") and onceki in ("evet", "tamam", "tmm", "ok", "okey", "olur", "aynen"):
            continue                                           # tur 30 (O1): "müşteri evet dedi"
        if (w == "allah" and sonraki == "razi") or (w == "razi" and onceki == "allah"):
            continue                                           # tur 30 (O1): "allah razı olsun"
        if (w in ("eline", "elinize", "ellerinize") and sonraki.startswith("saglik")) \
                or (w.startswith("saglik") and onceki in ("eline", "elinize", "ellerinize")):
            continue                                           # tur 30: "süper olmuş eline sağlık"
        if w.startswith(("degisiklik", "degisik")) and sonraki in ("yok", "istemiyoruz", "istemiyor", "istemiyorlar", "olmasin",
                                                                     "yapmayin", "gerekmiyor"):
            continue                                           # tur 30 (O1): "değişiklik yok", "değişiklik istemiyoruz"
        if w in ("yok", "istemiyoruz", "istemiyor", "istemiyorlar", "olmasin", "yapmayin", "gerekmiyor") \
                and onceki.startswith(("degisiklik", "degisik")):
            continue
        if w == "baska" and sonraki.startswith(("degisiklik", "degisik")):
            continue
        if (w in ("sorun", "problem", "sikinti") and sonraki == "yok") or (w == "yok" and onceki in ("sorun", "problem", "sikinti")) \
                or (w == "icin" and onceki.startswith("onay") and any(a in ("sorun", "problem", "sikinti") and b == "yok"
                                                                      for a, b in zip(ws, ws[1:]))):
            continue                                           # tur 31 (önceden var): "1 olsun onay için sorun yok"
        if re.fullmatch(r"(?:duzelt|degistir)[iu]p", w) and istek:
            continue                                           # tur 30 (O1): "düzeltip gönderin", "değiştirip gönderebilir misiniz"
        if w.startswith("acele") and sonraki in ("ediyor", "ediyorlar", "ediyoruz", "bekliyoruz", "bekliyor", ""):
            continue                                           # tur 30 (O1, O2): "müşteri acele ediyor", "acele bekliyoruz"; "acele
                                                               # yok" değil
        if w in ("ediyor", "ediyorlar", "ediyoruz") and onceki.startswith("acele"):
            continue
        if w in ("bekliyoruz", "bekliyor") and onceki.startswith(("acele", "acil")):
            continue
        if re.fullmatch(r"\w+(?:[ae]bilir|[ae]r|[iu]r)", w) and sonraki in ("misiniz", "misin", "musunuz", "musun") and istek:
            continue                                           # "değiştirip gönderebilir misiniz"
        if _SORU_EKI.fullmatch(w) or w in ("misin", "musun", "misiniz", "musunuz"):
            if istek_fiili(onceki) or re.fullmatch(r"\w+(?:[ae]bilir|[ae]r|[iu]r)", onceki) and istek \
                    or ((teklif or surec) and onceki in ("gelir", "gelecek", "olur", "yapilir", "yeter", "yeterli")):
                continue                                       # tur 30 (O1): "bugün teklif gelir mi"
            return False
        if (w == "iyi" and sonraki in ("aksamlar", "gunler", "calismalar", "geceler")) or (w == "kolay" and sonraki == "gelsin") \
                or (w in ("aksamlar", "gunler", "calismalar", "geceler", "gelsin") and onceki in ("iyi", "kolay")):
            continue
        return False
    return True


# tur 28: virgülsüz seçimden sonra ayrılmayan devam ("1 olsun da teklif gelsin", "1 olsun ki", "1 olsun veya 2", "1 olsun diye düşündük")
_BITISIK_DEVAM = {"de", "da", "ki", "veya", "yada", "ya", "yoksa", "ile", "gibi", "degil", "mi", "mu", "miyiz", "muyuz", "misiniz",
                  "musunuz", "dersek", "dersin", "dersiniz", "derim", "deriz", "demek", "olmaz", "olmazsa", "olursa", "ise", "ancak"}


# İE-42 (hakem tur 5, Y1, Y3): çatı adı kökleri ve evin kendi çatısını anan söz
_CATI_AD_KOKU = ("kirma", "besik", "cumba", "kalkan")
_KENDI_SOZU = {"kendi", "mevcut", "eski", "oldugu", "ayni"}


def _set_cati_adlari(katalog: Katalog, st: dict) -> dict[str, set[str]]:
    """Açık çatı setinde her seçeneğin adının sözcükleri (kart adı ve şablonun çatı tipi; "Beşik + salonda cumba" → besik, salon, cumba)."""
    out: dict[str, set[str]] = {}
    for x in st.get("adaylar") or []:
        kod = str(x.get("kod") or "").upper()
        a = katalog.aday(x.get("kod"))
        tip = ""
        try:
            yol = katalog.sablon_yolu(a["kod"]) if a is not None else None
            tip = str(((json.loads(yol.read_text(encoding="utf-8")) if yol else {}).get("cati") or {}).get("tip") or "")
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            tip = ""
        ad = _cati_adi(a) or str((x.get("sunum") or {}).get("cati_adi") or x.get("cati_adi") or "")
        out[kod] = set(CO.norm(tip.replace("_", " ") + " " + ad).split())
    return out


_PARCA_SECIM_FIILI = ("olsun", "kalsin", "olacak", "sectik", "sectim", "secelim", "secildi", "secilsin")


def _plan_istegi_parcasi(h: str) -> bool:
    """Parça planın bir yerini ya da ölçüsünü anan istek mi ("yatak odası 2 penceresi 120x180 olsun"; tur 21, Y1)."""
    return bool(_OLCU_DESENI.search(h)) or any(w.startswith(_PLAN_ICERIK_KOKU) or _yer_koku(w) for w in CO.norm(h).split())


def _baglac_ardi(parcalar: list[str], n: int) -> list[str]:
    """Bağlaçla biten parçanın (`n`) ardındaki parça; o parça isteği haber veriyorsa ("bir isteğimiz var:", "ricamız şu:") bir sonraki de
    (tur 21 ara gerileme)."""
    ardi = parcalar[n + 1:n + 2]
    if ardi and (ardi[0].rstrip().endswith(":") or any(w.startswith(("istek", "isteg", "rica", "talep")) for w in CO.norm(ardi[0]).split())):
        ardi += parcalar[n + 2:n + 3]
    return ardi


_BAGLAC_CEKINCE_KOKU = ("sonra", "ileride", "belki", "henuz", "bilmem", "insallah")   # tur 23: "1 olsun ama, çatı olacak inşallah"


def _cekince_sozu(ws: list[str], plan: bool, haber: bool) -> bool:
    """Parçada çekince sözü var mı (tur 22, Y2). Planın sırasını anlatan istekte "sonra" ("salondan sonra mutfak gelsin", "girişten sonraki
    oda", "kapının sonrasında", "penceresi sonra açılır olsun") ve "zor" ("penceresi zor açılıyor") çekince değil; isteği haber veren
    parçada ("bunu belki söylemiştik:") olasılık sözü de (tur 23, O2)."""
    son = ws[-1] if ws else ""
    istek_kipi = (son.endswith(("sin", "sun", "in", "un", "iniz", "unuz")) or son in ("olsun", "kalsin")) \
        and not son.startswith(("netles", "belirle", "belirl", "kesinles", "konus", "degis", "karar", "sec", "bak", "dusun", "gorus"))
                                                               # tur 24 (O8): "odalar sonra netleşsin", "banyo sonra konuşulsun"
    for k, w in enumerate(ws):
        o = ws[k - 1] if k else ""
        if w.startswith(_CEKINCE_DISI):
            continue
        if plan and w.startswith("zor") and not w.startswith("zorlan"):
            continue
        if plan and w.startswith("sonra") and (w.startswith(("sonraki", "sonrasi")) or re.fullmatch(r"\w+(?:d[ae]n|t[ae]n|n[iu]n)", o)
                                                or istek_kipi):
            continue
        if haber and w.startswith(_BAGLAC_CEKINCE_KOKU):
            continue
        if w.startswith(_CEKINCE_KOKU + _BAGLAC_CEKINCE_KOKU) or re.fullmatch(r"(?:ol|degis)\w*[ae]bil\w*", w):
            return True
    return False


def _cekincesiz(h: str, haber: bool = False) -> bool:
    """Bağlacın ardındaki parça çekincesiz mi (tur 22, Y2): soru ("çatı olsun mu bilmiyoruz", "çatı ne olacak?"), kararsızlık, koşul,
    erteleme ("çatıyı sonra seçelim", "verandayı sonra konuşuruz") ya da olasılık ("mutfak yeri değişebilir", "isteğimiz olabilir",
    "belki 120x180 olur") taşımaz."""
    ws = CO.norm(h).split()
    return not _soru_cumlesi(h) and not _kararsizlik_var(ws) and not _gore_bagi(ws) and not _erteleme_var(ws, _plan_istegi_parcasi(h)) \
        and not _ertelemeli(ws) and not _biz_ertelemesi(ws) and not _kosul_var(ws, True) and not _onay_ertelenmis(ws) \
        and not _cati_ertelemesi(ws) and not _cekince_sozu(ws, _plan_istegi_parcasi(h), haber)


def _secim_parcasi(h: str, katalog: Katalog, numaralar: dict, harfler: dict, sira: dict) -> bool:
    """Parça setin bir seçeneğini seçim fiiliyle mi anıyor ("2 olsun", "evin kendi çatısı kalsın"; tur 21, Y1)."""
    ws = CO.norm(h).split()
    ref = any(w in numaralar or w in harfler or w in sira or w.startswith(("cati",) + _CATI_AD_KOKU) for w in ws) \
        or bool(_secim_kodlari(h, katalog))
    return ref and any(w.startswith(_PARCA_SECIM_FIILI) for w in ws)


_KESINLESME_FIILI = re.compile(r"(?:kesinles|netles|degis)(?:ir\w*|ur|[ae]c[ae][kg]\w*|[ae]bil\w*|[iu]c[ae][kg]\w*|[iu]ce[mz])"
                               r"|(?:kesinlestir|netlestir|degistir)(?:[ie]c[ae][kg]\w*|ir(?:im|iz|ler)?|[ie]bilir\w*|[iu]ce[mz])")
                                                               # tur 40 (O6): "müşteri yarın kesinleştirir"


_KESINLESME_ZARFI = {"ama", "fakat", "ancak", "ve", "de", "da", "ki", "belki", "bence", "bizce", "herhalde", "muhtemelen", "henuz", "daha",
                     "bugun", "simdi", "aksam", "aksama", "yakinda", "birazdan", "bu", "o", "secim", "secimi", "karar", "karari", "teyit",
                     "ederim", "ederiz", "zaten", "yine", "tekrar", "bir", "kere", "insallah", "gibi", "galiba", "sanirim", "buyuk",
                     "ihtimalle", "en", "gec", "kadar", "icinde", "icerisinde", "birkac", "iki", "uc", "dort", "bes", "mi", "mu", "bilmem",
                     "bilmiyorum", "sonu", "sonuna", "basi", "hafta", "haftaya", "ay", "sabah", "aksamki", "ogleden", "gece", "aksamina",
                     "biraz", "umarim", "umariz", "umuyorum", "umuyoruz", "ici",   # tur 36 (önceden var)
                     "gelecek", "onumuzdeki", "ilerleyen", "kisa", "zamanda", "surede", "firsatta", "yakin", "ilk", "musait", "once",
                     "haftasonu", "haftaici", "aya", "ayin"}   # tur 50 (önceden var): "gelecek hafta / en kısa zamanda netleştiririz"
_GUN_ADI = re.compile(r"(?:pazartesi|sali|carsamba|persembe|cumartesi|cuma|pazar)(?:y?[ae]|[dt][ae]|[dt][ae]n|y?[iu])?")


def _odeme_kosul_adi(ws: list[str], k: int) -> bool:
    """`ws[k]` kesinleşmeyi koşula bağlayan ödeme ya da imza sözü mü (tur 37, O5): "kapora", "kaparo", "avans", "peşinat", "imza",
    "sözleşme", "para", "ödeme"; "ödeme planı", "ödeme tarihi", "ödeme günü" değil (kesinleşmenin öznesi)."""
    w = ws[k]
    if w.startswith(("odeme", "imza")):
        return not (ws[k + 1:k + 2] and ws[k + 1].startswith(("plan", "tarih", "gun", "takvim", "sekl", "yontem", "tur")))
    return w.startswith(("kapor", "kapar", "avans", "pesinat", "sozlesme", "havale", "eft")) or bool(_PARA_KOSULU.fullmatch(w))
                                                               # tur 38: "parapet", "imza tarihi" ödeme koşulu değil


def _kesinlesme_oznesi(ws: list[str]) -> bool:
    """Parçada kesinleşmenin öznesi olabilecek iş ya da konu var mı (tur 35, O6): "montaj tarihini soracağım", "ödeme planı". Koşul
    fiili olan parça ("kapora gelsin", "kapora yatsın", "müşteri kaporayı yarın yatıracak", "ödeme gelince") özne değil koşuldur (tur 36,
    O3). Tur 37 (O5): koşul yalnız ödeme sözüyle kurulur; "montaj tarihi değişecek", "gelecek hafta", "ödeme planı çıkacak", "nakliye
    günü ayarlanacak" öznedir."""
    if any(x.startswith(_KOSUL_KISI) for x in ws) and any(
            re.fullmatch(r"\w{3,}s[iu]n(?:l[ae]r)?|\w{2,}[iu]nc[ae]", x) and x not in ("olsun", "kalsin")
            or re.fullmatch(r"(?:bak|gor|goz|incele|olc|kontrol|karar|onayla|degerlendir|dusun|sor|danis)\w*[ae]c[ae]k\w*", x)
            for x in ws):
        return False                                           # tur 38 (O2): "usta baksın", "usta yarın bakacak", "ekip gelsin";
                                                               # "montaj ekibi pazartesi gelecek" bildirimdir
    if any(_odeme_kosul_adi(ws, k) for k in range(len(ws))) \
            and any(re.fullmatch(r"\w{3,}(?:s[iu]n(?:l[ae]r)?|[ae]c[ae]k(?:l[ae]r)?)|\w{2,}[iu]nc[ae]", x) for x in ws):
        return False
    return any((_bekle_disi(x) or _is_kalemi(x) or x.startswith(("tarih", "odeme", "fatura", "teslim", "randevu", "olcu", "kapora",
                                                                   "pesinat", "sozlesme")))
               and not (x in _HITAP_SOZU and (k == len(ws) - 1 or ws[k - 1] in _HITAP_SOZU or ws[k - 1] in _YUKLEM_SOZU))
               for k, x in enumerate(ws))                     # tur 42 (önceden var): "2 olsun usta, sonra değiştiririz"de "usta" hitaptır


_ISCI_HITABI = ("ustam", "ustacim", "ustamcim", "ustat", "ustadim")


def _ozne_siz_kesinlesme(ham: list[str]) -> bool:
    """Parçada öznesi söylenmemiş bir sonraki kesinleşme ya da teyit var mı (tur 34, s226): "müşteri istedi ama yarın kesinleşir",
    "2 olsun, ama değişebilir", "yarın teyit ederim". Fiilden başka yalnız zaman zarfı, bağlaç, kişi, bildirim ve hitap olabilir;
    öznesi söylenmişse ("gün değişebilir", "fiyat değişebilir", "montaj tarihi yarın kesinleşir") değil."""
    fiil = [k for k, w in enumerate(ham) if (_KESINLESME_FIILI.fullmatch(w) and not _OLUMSUZ_FIIL.fullmatch(w))
            or (re.fullmatch(r"(?:degistir|kesinlestir|netlestir)iyor\w*", w) and any(x.startswith(_SONRAKI_ZAMAN) for x in ham))]
                                                               # tur 42 (önceden var): "ustam sonra değiştiriyoruz"
    teyit = [k for k, (a, b) in enumerate(zip(ham, ham[1:])) if a == "teyit"
             and (re.fullmatch(r"ed(?:[ae]c[ae][kg]|[iu]c[ae][kg]|[iu]cem)\w*", b)
                  or (re.fullmatch(r"eder(?:im|iz)", b) and any(x.startswith(_SONRAKI_ZAMAN) for x in ham)))]
    if not (fiil or teyit):
        return False
    if not teyit and all(ham[k].startswith("degistir") and not re.search(r"(?:[iu]z|[iu]m)$", ham[k]) for k in fiil) \
            and any(w.startswith(_KOSUL_ISCI) and w not in _ISCI_HITABI and ham[j + 1:j + 2] not in (["bey"], ["abi"])
                    for j, w in enumerate(ham)) \
            and not any(w.startswith(_ERTELEYEN_KISI + _SONRAKI_ZAMAN) for w in ham):
        return False                                           # tur 41 (O4): "usta yerinde değiştirir" işçinin işidir; tur 42 (O6):
                                                               # "ustam sonra değiştiririz", "usta müşteri sonra değiştirir" değil
    kosul_fiili = [k for k, w in enumerate(ham) if re.fullmatch(r"\w{2,}(?:[iu]nc[ae]|s[iu]n|[ae]c[ae]k|[dt][iu]kt[ae]n)", w)]
    odeme = [k for k in range(len(ham)) if _odeme_kosul_adi(ham, k)
             and (kosul_fiili or (re.fullmatch(r"\w+[dt][ae]n", ham[k]) and ham[k + 1:k + 2] == ["sonra"]))]
                                                               # tur 37 (önceden var): "ödemeden sonra kesinleşir", "kapora gelince
                                                               # netleşir" koşuldur; "ödeme yarın kesinleşir" öznedir
    return all(k in fiil or (k - 1) in teyit or w in _KESINLESME_ZARFI or w.startswith(_SONRAKI_ZAMAN + _ERTELEYEN_KISI) or k in odeme
               or (odeme and k in kosul_fiili)
               or w in _HITAP_SOZU or w in _YUKLEM_SOZU or _SECIM_BILDIRIMI.fullmatch(w) or _SOZ_BILDIRIMI.fullmatch(w) or w[:1].isdigit()
               or len(w) == 1 or bool(_GUN_ADI.fullmatch(w))
               or w in _GORUS_DEGERI or w in _KATILMA_SOZU or w in ("lutfen", "tamamdir", "hic", "hicbir")   # tur 41: "hiç sorun yok"
               or bool(_BEKLEME_OLUMSUZ.fullmatch(w))
               or bool(_ERTELEME_OLUMSUZ.fullmatch(w))
               or w.startswith(_ACIL_SOZU)
               or (w.startswith(_YOK_ADI) and ham[k + 1:k + 2] in (["yok"], ["yoktur"]))
               or (w in ("yok", "yoktur") and k and ham[k - 1].startswith(_YOK_ADI))   # tur 40 (O6, önceden var): "tamam / güzel /
                                                               # lütfen / sorun yok / bekletmeyin yarın kesinleşir"
               or (re.fullmatch(r"\w+[dt][ae]n", w) and ham[k + 1:k + 2] == ["once"])   # tur 50: "montajdan önce netleştiririz"
               or (w in ("gun", "gune", "gunde", "gunu", "gunden") and k and (ham[k - 1][:1].isdigit() or bool(_GUN_ADI.fullmatch(ham[k - 1]))
                                                                              or ham[k - 1] in ("bir", "iki", "uc", "dort", "bes", "birkac")))
               for k, w in enumerate(ham))


_CATI_ERTELEME_FIILI = re.compile(r"(?:ol|sec|belirle|netles|kesinles|degis)\w*?(?:[ae]c[ae][kg]|[iu]r|[ae]r|[ae]l[iu]m|[ae]bil)\w*")
# tur 23 (Y2): çatının sonra belli olacağı ("çatı kesinleşecek", "çatı müşteriyle netleşecek", "çatı seçilecek") ya da kişinin yapacağı
# seçim ("çatı seçimini müşteri yapacak")
_CATI_BELIRLENECEK = re.compile(r"(?:netles|kesinles|belirlen|secil|netlestir|kesinlestir)\w*[ae]c[ae][kg]\w*")
_KISI_SECIMI = re.compile(r"(?:yap|sec|belirle|netlestir|kesinlestir|onayla)\w*(?:[ae]c[ae][kg]\w*|s[iu]n(?:l[ae]r)?)")


def _catinin_yuklemi(ham: list[str], k: int) -> bool:
    """Çatı sözüyle sonraki konu adının arasında çatının kendi yüklemi var mı (tur 41, O3): "çatıyı beğendik", "kırmayı seçtik", "çatıyı
    onayladık", "çatıyı tamam", "çatıyı kırma yapalım". Varsa çatı sonraki ertelemenin nesnesi değildir."""
    for x in ham[k + 1:]:
        if _konu_adi(x):
            return False
        if _gecmis_fiil(x) or _SECIM_BILDIRIMI.fullmatch(x) or x in _YUKLEM_SOZU or x in _KATILMA_SOZU or x in _GORUS_DEGERI \
                or re.fullmatch(r"(?:yap|sec|al|ciz)(?:[ae]l[iu]m|[iu]n(?:[iu]z)?|s[iu]n)", x):
            return True
    return False


_GERI_ZAMIR = {"onu", "bunu", "sunu", "hepsini", "ikisini", "tumunu", "kendisini", "kendini", "tipini", "seklini", "modelini", "turunu",
               "cesidini"}
_KENDI_KISI = ("musteri", "usta", "ekip", "esi", "esim", "hanim", "sahib", "aile", "mimar", "muhendis")


def _kisi_sozu(w: str) -> bool:
    """Kişinin sözü mü ("ustayla", "müşteriyle", "ekip", "Ali beyle"; tur 46, G2)."""
    return w.startswith(_KENDI_KISI + ("ekip", "ust", "montajci", "nakliyeci", "elektrikci", "tesisatci", "bey", "hanim", "abi", "abla",
                                       "hoca", "kardes", "kayin", "bacanak", "enist", "yenge", "arkadas", "komsu", "akraba"))
                                                               # tur 50: "kayınçoyu", "arkadaşı"


_ZAMAN_ADI = ("gun", "aksam", "sabah", "ogle", "hafta", "gece")
_DONEM_ADI = {"ay", "ayin", "hafta", "haftanin", "yil", "yilin", "sene", "senenin", "donem", "donemin",   # "ay sonu", "hafta başı"
              "sezon", "sezonun", "gun", "gunun"}           # tur 49 (önceden var): "sezon sonu", "gün içinde"
_ZAMAN_ONU = {"bu", "o", "su", "yarin", "ertesi", "bir", "iki", "uc", "her", "ayni", "sonraki", "gelecek", "onumuzdeki"}


def _zaman_sozu(ham: list[str], k: int) -> bool:
    """Gün ya da günün vakti zaman sözü mü (tur 47, O2): "pazartesi günü", "cuma akşamı", "yarın sabahı", "2 gün"; "birlikte günü / sabahı
    sonra konuşuruz"da nesnedir."""
    return ham[k].startswith(_ZAMAN_ADI) and k > 0 and (ham[k - 1][:1].isdigit() or bool(_GUN_ADI.fullmatch(ham[k - 1]))
                                                         or ham[k - 1] in _ZAMAN_ONU)


_NESNE_DISI = {"simdi", "belki", "gibi", "sanki", "iyi", "yani", "hani", "dahi", "tabi", "tabii", "hepsi", "ikisi", "biri", "birisi",
               "digeri", "geri", "ileri", "dogru", "sonu", "ertesi", "bizi", "sizi", "beni", "seni", "onlari", "bunlari", "sunlari", "ayri",
               "dedi", "istedi", "aradi", "soyledi", "aksamustu", "cogu", "kimi", "baska", "basi", "ortasi", "sonlari", "baslari",
               "sonrasi", "oncesi", "yarisi", "uzeri", "ici", "ciddi", "yazili", "resmi", "razi", "hayirlisi",   # tur 48 (G-O2)
               "cikisi", "arasi", "karsi"}                     # tur 49 (önceden var): "iş çıkışı", "hafta arası"; tur 50: "akşama karşı"
_KISI_ADI = {"remzi", "veli", "sabri", "hilmi", "fevzi", "nuri", "fikri", "zeki", "hulusi", "kadri", "nazmi", "seyfi", "hayri", "sirri",
             "veysi", "rustu", "hamdi", "hulki", "avni", "vehbi", "selami", "sami", "ruhi", "lutfi", "lutfu", "husnu", "sukru", "hakki",
             "sevgi", "mehdi", "suphi", "nafi", "rifki", "muhittin", "bedri", "nedim", "kazim", "fahri", "lutfi", "tevfik"}
_AKRABA = {"kizi", "oglu", "babasi", "annesi", "esi", "ustasi", "kardesi", "abisi", "ablasi", "damadi", "gelini", "ortagi", "patronu",
           "muduru", "sefi", "amcasi", "dayisi", "teyzesi", "halasi", "yegeni", "torunu", "komsusu", "mimari", "muhendisi", "sahibi",
           "bayisi", "kizimiz", "oglumuz", "ortagimiz", "patronumuz", "mudurumuz", "babam", "annem", "esim", "ortagim", "patronum",
           "arkadasi", "kocasi", "karisi", "enistesi", "yengesi", "bacanagi", "muhasebeci", "arkadasim", "kocam", "arkadasimiz"}
                                                               # tur 49 (önceden var): "sonra Remzi / kızı / babası konuşur" öznedir
_ZAMAN_BILESIGI = {"ici", "uzeri", "ustu", "yarisi", "sonu", "basi", "ortasi", "leyin", "sonlari", "baslari"}
_NESNE_FIIL_ARASI = {"de", "da", "ve", "ile", "bi", "bir", "ara", "ayrica", "tekrar", "yeniden", "birlikte", "beraber", "daha"}
_NESNE_FIIL_ZARFI = {"ayri", "yuz", "yuze", "uzun", "kisa", "detayli", "ayrintili", "rahat", "sakin", "toplu", "beraberce", "birebir",
                     "yakindan", "hep", "once", "en", "son", "bizim", "sizin", "benim", "kendi", "size", "bize", "sana", "bana", "onlara",
                     "mutlaka", "kesin", "insallah", "artik", "iyice", "etraflica", "enine", "boyuna", "hepbirlikte", "sonra"}
                                                               # tur 49 (G-O2): "sonra ayrı / yüz yüze / uzun uzun / hep beraber / size"
_UNVAN_ARDI = ("bey", "hanim", "efendi")
_GECISSIZ_ULAC = ("gel", "gid", "git", "otur", "toplan", "bulus", "dur", "ugra", "var", "don", "kalk", "yuru", "cik")
_INCELEME_ULACI = ("gor", "bak", "incele", "olc", "kontrol")
_SOYUT_NESNE = ("durum", "hesab", "hesap", "cevab", "cevap", "sonuc", "fikr", "haber", "bilgi", "netice", "karar", "gorus", "aksam",
                "bayram", "sabah", "vakit", "zaman", "isi", "isler")
_KURUM_KOKU = ("merkez", "ofis", "firma", "sirket", "fabrika", "bayi", "herkes", "belediye", "banka", "sigorta", "idare", "muhasebe",
               "yonetim", "santiye", "magaza", "atolye")


def _zaman_bilesigi(w: str) -> bool:
    """Günün ya da haftanın bileşik vakti mi (tur 48, G-O2): "akşamüzeri", "haftaiçi", "öğleüstü", "geceyarısı"."""
    return any(w.startswith(z) and w[len(z):] in _ZAMAN_BILESIGI for z in _ZAMAN_ADI)


def _ulacin_nesnesi(ham: list[str], k: int, x: str) -> bool:
    """`x` ulacı `ham[k]`yi kendi nesnesi alıyor mu (tur 50, G-O2): geçişli ulaç ("durumu sonra öğrenip", "hesabı yerinde yapıp",
    "fikrini de alıp", "bayramı da geçirip", "herkesi toplayıp"); "aramak" yalnız kurum ve kişiyi ("merkezi sonra arayıp"), inceleme
    ulacı ("görüp", "bakıp") kurumu, kişiyi ve soyut adı ("durumu ustayla görüp") alır. Geçişsiz ulaç ("gelip", "oturup"), "çiti sonra
    arayıp / sahada görüp" değil."""
    if x.startswith(_GECISSIZ_ULAC):
        return False
    kurum = ham[k].startswith(_KURUM_KOKU) or _kisi_sozu(ham[k])
    if x.startswith("ara"):
        return kurum
    if x.startswith(_INCELEME_ULACI):
        return kurum or ham[k].startswith(_SOYUT_NESNE)
    return True


def _bitisik_ulac(ham: list[str], k: int) -> bool:
    """`ham[k]`nin hemen ardında ("de / da" atlanır) onu nesne alan ulaç var mı (tur 50, önceden var): "kayınçoyu arayıp", "krediyi de
    çekip", "parayı da ayarlayıp", "aileyi toplayıp"; "araziye gidip" değil."""
    j = k + 1
    while j < len(ham) and ham[j] in ("de", "da"):
        j += 1
    x = ham[j] if j < len(ham) else ""
    return bool(re.fullmatch(r"\w+[iu]p", x)) and (x.startswith("ara") or _ulacin_nesnesi(ham, k, x))


def _fiilin_nesnesi(ham: list[str], k: int) -> bool:
    """`ham[k]`ten sonra erteleme fiili mi geliyor (tur 48, G-O2): arada yalnız bağlaç, zaman sözü, öteki nesne ya da "X-lA birlikte"
    olabilir ("çiti sonra konuşuruz", "çiti ve kapıyı yarın konuşuruz", "paneli montajla birlikte sonra konuşuruz"). "Allah razı
    olsun", "hayırlısı olsun", "acelesi yok", "Remzi beyle konuşuruz", "merkezi arayıp konuşuruz", "yılbaşı sonrası" nesne değil."""
    if ham[k + 1:k + 2] and (re.fullmatch(r"(?:sonra|once)s[iu]\w*|(?:sonu|basi|ortasi)(?:n?[dt][ae])?|ic(?:i|inde)|\w+[iu]p", ham[k + 1])
                             or ham[k + 1].startswith(_UNVAN_ARDI)):
        return False                                           # "yılbaşı sonrası / bayram öncesi / hafta içi" zamandır; tur 49 (G-O2):
                                                               # "merkezi arayıp" ulacın, "Remzi beyle / bey" kişinin sözüdür
    for m in range(k + 1, min(len(ham), k + 9)):
        x = ham[m]
        if x.startswith(_GERI_BAG_FIILI):
            return True
        if re.fullmatch(r"\w+[iu]p", x) and _ulacin_nesnesi(ham, k, x):
            return False                                       # tur 49: "merkezi / herkesi sonra arayıp / toplayıp" ulacın nesnesidir;
                                                               # tur 50 (G-O2): "durumu sonra öğrenip", "fikrini de alıp" de
        if x in _NESNE_FIIL_ARASI or x in _NESNE_FIIL_ZARFI or x.startswith(_SONRAKI_ZAMAN) or _GUN_ADI.fullmatch(x) \
                or _zaman_sozu(ham, m) or _zaman_bilesigi(x) or x[:1].isdigit() \
                or re.fullmatch(r"\w+y?l[ae]|\w+[dt][ae]n?|\w+[iu]p|soyle\w*", x) \
                or (x not in _NESNE_DISI and re.fullmatch(r"\w{2,}(?:[^aeiou\d][iu]|l[ae]r[iu]|[iu]n[iu]|[aeiou]y[iu])", x)):
            continue                                           # tur 49 (G-O2): "ustayla", "sizinle", "telefonda", "yerinde", "nakliyeden
                                                               # sonra", "gelip", "size söyleriz" konuşmanın ortağı, yeri ya da yoludur
        return False
    return False
_SIFAT_LI = {"ayrintili", "kaliteli", "faydali", "tehlikeli", "garantili", "sigortali", "kampanyali", "nakliyeli", "uzunlu"}


def _belirtme_nesnesi(ham: list[str], k: int) -> bool:
    """Belirtme ekli ad mı (tur 47, O2; nesnenin başka iş olduğu ünsüz ve çoğul biçimler): "çiti", "camı", "kilidi", "deposu", "keşfi",
    "kurulumu", "prizleri", "bahçe çitini", "günü / saati" (zaman sözü değilse). Geri zamir, hitap, kişi, gün adı, çatının niteliği
    ("rengini"), "-ki", "-mAsI", "-lI" sıfatı ("detaylı", "hayırlı") ve geçmiş fiil ("konuştu", "dedi") değil. Tur 48 (G-O2): ardında
    erteleme fiili olmalı (`_fiilin_nesnesi`); "Allah razı olsun", "bayram sonrası", "akşamüzeri", "Remzi beyle" nesne değil."""
    w = ham[k]
    if w in _GERI_ZAMIR or w in _HITAP_SOZU or w in _NESNE_DISI or _kisi_sozu(w) or _GUN_ADI.fullmatch(w) or _zaman_sozu(ham, k) \
            or _zaman_bilesigi(w) or w in _KISI_ADI or w in _AKRABA or w[:1].isdigit() \
            or w.startswith(("reng", "renk", "tip", "sekl", "model", "turu", "cesid", "kendi", "cati") + _CATI_AD_KOKU) or w in _SIFAT_LI \
            or re.fullmatch(r"\w+k[iu]|\w+m[ae]s[iu]|\w*(?:[lnr]d|[ptkcsfh]t)[iu]|\w*[^aeiou]l[iu]", w):
        return False
    return bool(re.fullmatch(r"\w{2,}(?:[^aeiou\d][iu]|l[ae]r[iu]|[iu]n[iu])", w)) and _fiilin_nesnesi(ham, k)
                                                               # tur 48 (G-O2): yalnız erteleme fiilinin nesnesi


def _cati_geri_bag(ham: list[str], kisi_bagi: bool = True) -> bool:
    """Çatı başka konuyla birlikte mi ertelenmiş (tur 42, O9): "rengiyle beraber", "montajla birlikte", "ile birlikte", "rengini ve
    kendisini"; "montaj ve nakliyeyi birlikte" değil. `kisi_bagi` yanlışsa kişinin "-(y)lA birlikte"si ("ustayla birlikte") bağ değildir
    (tur 46, G2: çatı sözü olmayan parçada kişi konuşmanın ortağıdır)."""
    return any(w in ("kendisini", "kendini") and not (j and ham[j - 1].startswith(_KENDI_KISI)) for j, w in enumerate(ham)) \
        or any(w == "kendisiyle" and not (j and (ham[j - 1].startswith(_KENDI_KISI) or ham[j - 1] in _HITAP_SOZU))
               and (ham[j + 1:j + 2] in (["birlikte"], ["beraber"])
                    or re.fullmatch(r"\w+(?:s[iu]|[^aeiou][iu])n[iu]", (ham[j + 1:j + 2] or [""])[0]))   # tur 45 (O3): "kendisiyle
               for j, w in enumerate(ham)) \
        or any(w in ("birlikte", "beraber") and j and re.fullmatch(r"\w+y?l[ae]|ile", ham[j - 1])
               and (kisi_bagi or not _kisi_sozu(ham[j - 1]))
               and not any((_konu_adi(x) and x not in _GERI_ZAMIR and x not in _AKRABA and not re.fullmatch(r"\w+[dt][ae]", x)
                            and not (_kisi_sozu(x) and re.fullmatch(r"\w+y?l[ae]", x))   # tur 50: "sonra ustayla konuşuruz"
                            and not (re.fullmatch(r"\w+[dt][ae]n", x) and ham[j + 2 + n:j + 3 + n] in (["sonra"], ["once"])))
                           or (re.fullmatch(r"\w+(?:y[iu]|n[iu]|ler[iu]|lar[iu])", x) and x not in _GERI_ZAMIR and x not in _NESNE_DISI
                               and x not in _AKRABA and not _zaman_sozu(ham, j + 1 + n) and not _kisi_sozu(x) and not _zaman_bilesigi(x)
                               and not _bitisik_ulac(ham, j + 1 + n))   # tur 50: "müşteriyi arayıp", "haftasonu", "krediyi de çekip"
                           or _belirtme_nesnesi(ham, j + 1 + n)
                           for n, x in enumerate(ham[j + 1:j + 3]))   # tur 47 (O2): "birlikte çiti / günü / saati"; bulunma
                                                               # ekli konu ("teslimde") yer ya da zamandır
               for j, w in enumerate(ham))                    # rengini" çatıya, "Ali bey kendisiyle nakliyeyi" işe döner
                                                               # tur 43 (G4): "montajla birlikte nakliyeyi sonra konuşuruz" nakliyenindir;
                                                               # tur 44 (O3): "montajla birlikte onu / hepsini / tipini", "kendisini de
                                                               # rengini de", "kendisiyle rengini" çatıyı geri bağlar; "müşteri
                                                               # kendisiyle gurur duydu" değil


_GERI_BAG_FIILI = ("konus", "bak", "netles", "gorus", "sec", "karar", "dusun", "hallet", "halled", "kesinles",   # tur 46: "kesinleştiririz"
                   "soyleriz", "soyleyecegiz", "soyleyelim", "yazis", "mesajlas")   # tur 50: "sonra size söyleriz / yazışırız"
_BASKA_IS_KOKU = ("elektrik", "elektrig", "tesisat", "arazi", "arsa", "saha", "temel", "fatura", "vinc", "beton", "zemin", "dogalgaz",
                  "kombi", "ruhsat", "izin", "tarih", "teslim", "sevk", "kargo", "kapora", "avans")


def _geri_bag_yabanci(ham: list[str], k: int) -> bool:
    """Çatısız geri bağ parçasını başka işe bağlayan söz mü (tur 46, G2; kara liste): başka işin ya da yerin adı ("nakliyeyi",
    "elektriği", "araziye", "nakliyesini"). Bağ ve konuşma ortağı ("montajla", "müşteriyle", "telefonla"), geri zamir, hitap, çatının
    iyelikli konusu ("rengini", "tipini") ve öteki sözler ("inşallah", "telefonda", "kolay gelsin") değil. Tur 47 (O2): belirtme ekli her
    ad ("çiti", "camları", "kurulumu") başka iştir; (önceden var) bulunma ekli yer ve iş ("sahada", "teslimde", "montajda"), "-dAn
    sonra" ve gün adı ("pazartesiye", "cumaya") konuşmanın yeri ya da zamanıdır."""
    w = ham[k]
    if w in _GERI_ZAMIR or w in _HITAP_SOZU or w in _AKRABA or w in _KISI_ADI or w[:1].isdigit() or re.fullmatch(r"\w+y?l[ae]|ile", w) \
            or w.startswith(("reng", "renk", "tip", "sekl", "model", "turu", "cesid", "kendi")) or _GUN_ADI.fullmatch(w) \
            or (re.fullmatch(r"\w+[dt][ae]", w) and w not in ("veranda", "oda", "tente", "perde")) or (re.fullmatch(r"\w+[dt][ae]n", w) and ham[k + 1:k + 2] in (["sonra"], ["once"])):
        return False
    return bool(_konu_adi(w) or _yer_koku(w) or w.startswith(_BASKA_IS_KOKU)) \
        or (bool(re.fullmatch(r"\w{2,}[aeiou](?:y[iuae]|s[iu]n[iu])", w)) and not _kisi_sozu(w)
            and w not in ("iyi", "haftaya", "sonraya", "araya", "oraya", "buraya", "suraya", "kolaya") and not _bitisik_ulac(ham, k)) \
        or _belirtme_nesnesi(ham, k)                           # "parkeyi", "sıvayı"; tur 47: "çiti", "prizleri"


def _cati_ertelemesi(ham: list[str], ardi: list[str] | tuple = ()) -> bool:
    """Çatıyı anan parçada bizim ertelememiz ya da sonraki zamanla seçim fiili var mı ("çatıyı sonra seçelim", "çatı sonra olacak", "çatı
    sonra değişebilir"; tur 22, Y2, Y3); çatının konusu ("çatı rengini sonra seçeriz") değil."""
    if not any(w.startswith(("cati",) + _CATI_AD_KOKU) for w in ham):
        return _cati_geri_bag(ham, kisi_bagi=False) \
            and any(w.startswith(_SONRAKI_ZAMAN) or _GUN_ADI.fullmatch(w) or re.fullmatch(r"(?:aksam|sabah|ogle|gece)(?:y?[ae]|leyin)", w)
                    or re.fullmatch(r"(?:teslim(?:at)?|montaj|kurulum|nakliye|sevk(?:iyat)?)[dt][ae]", w)
                    or (re.fullmatch(r"(?:sonu|basi|ortasi)(?:n?[dt][ae]|n[ae])?", w) and k and ham[k - 1] in _DONEM_ADI)
                    or (re.fullmatch(r"ic(?:i|inde|erisinde)", w) and k and ham[k - 1] in _DONEM_ADI) or _zaman_bilesigi(w)
                    or (w[:1].isdigit() and k and ham[k - 1] == "ayin")
                    or (w == "once" and k and re.fullmatch(r"\w+[dt][ae]n", ham[k - 1])) or w in ("oncesi", "ertesi", "yakinda")
                    or (w in ("arasi", "arasinda", "cikisi", "cikisinda") and k
                        and (ham[k - 1] in _DONEM_ADI or ham[k - 1].startswith(_ZAMAN_ADI) or ham[k - 1] == "is"))
                    or (w in ("gelecek", "onumuzdeki") and ham[k + 1:k + 2]
                        and ham[k + 1].startswith(("hafta", "ay", "gun", "sene", "yil", "donem", "sezon")))
                    or re.fullmatch(r"oglen\w*|ogleden", w)
                    or (w == "zamanda" and k and ham[k - 1] in ("kisa", "musait", "uygun", "yakin", "bir", "bi"))
                    or re.fullmatch(r"\d+[iu]n(?:d[ae]|[ae])", w) or (w == "surede" and k and ham[k - 1] == "kisa") or w == "firsatta"
                    or (re.fullmatch(r"\w{2,}[iu]p", w) and w not in ("grup", "kulup"))   # tur 50: "fikrini alıp konuşuruz" sonradır
                    or (w.startswith("gun") and k and (ham[k - 1][:1].isdigit() or ham[k - 1] in ("bir", "bi", "iki", "uc", "birkac",
                                                                                                   "ilerleyen", "onumuzdeki", "gelecek")))
                    or (w in _ZAMAN_BILESIGI and k and ham[k - 1].startswith(_ZAMAN_ADI))
                    or (w == "ara" and k and ham[k - 1] in ("bi", "bir")) or (w == "karsi" and k and ham[k - 1].startswith(_ZAMAN_ADI))
                    for k, w in enumerate(ham)) \
            and any(w.startswith(_GERI_BAG_FIILI) for w in ham) and not any(_geri_bag_yabanci(ham, k) for k in range(len(ham)))
                                                               # tur 49 (önceden var): "montajdan önce", "bayram öncesi / ertesi", "hafta
                                                               # arası", "iş çıkışı", "gelecek hafta", "öğlen", "en kısa zamanda"
                                                               # tur 47 (önceden var): "rengiyle birlikte akşama / teslimde konuşuruz"
                                                               # tur 44 (önceden var): "2 olsun, rengiyle birlikte sonra konuşuruz",
                                                               # "montajla birlikte onu sonra konuşuruz"; "nakliyeyi" değil. Tur 46 (G2):
                                                               # kara liste; "inşallah", "telefonda", "müşteriyle" bağı kesmez
    nesne = any(w.startswith(("cati",) + _CATI_AD_KOKU) and not re.fullmatch(r"\w+[dt][ae]n", w)
                and (bool(re.fullmatch(r"\w+(?:y[iu]|s[iu]n[iu]|lar[iu])|besig[iu]|kalkan[iu]", w))
                     or (ham[k + 1:k + 2] and ham[k + 1].startswith(_FIYAT_KOKU)))
                and not (_catinin_yuklemi(ham, k) and not _cati_geri_bag(ham))   # tur 41 (O3): "çatıyı beğendik montaj
                for k, w in enumerate(ham))                    # gününü sonra konuşuruz"; tur 42 (O9): "rengiyle beraber sonra konuşuruz"
    if any(_konu_adi(w) for w in ham) and not nesne:
        return False                                           # tur 40 (O5): "montajcı fiyatını ve çatıyı sonra konuşuruz", "ekiple
                                                               # çatıyı sonra konuşuruz", "montajcıyla çatı fiyatını sonra" çatıyı bekletir
    for k, x in enumerate(ham):
        s = ham[k + 1] if k + 1 < len(ham) else ""
        if x.startswith(_ERTELEYEN_KISI) and ((re.fullmatch(r"\w+(?:y[ae]|[ae])", x) and s.startswith(_SAHIP_FIILI)
                                              and not (_GECMIS_FIIL.fullmatch(s) and _secim_bildirildi(ham[k + 2:] + list(ardi))))
                                             or (re.fullmatch(r"\w+(?:n[iu]n|n[iu]nd[iu]r|d[ae]|t[ae])", x) and s in _SAHIP_ARDI)):
            return True                                        # tur 23 (Y2): "çatı müşteriye kalsın", "çatı seçimi müşterinin"
        if (x == "belli" and s.startswith(("olacak", "olur"))) or _CATI_BELIRLENECEK.fullmatch(x):
            return True                                        # tur 23 (Y2): "çatı belli olacak", "çatı kesinleşecek"
    if any(x.startswith(_ERTELEYEN_KISI) for x in ham) and any(_KISI_SECIMI.fullmatch(x) and not _OLUMSUZ_FIIL.fullmatch(x) for x in ham):
        return True                                            # tur 23 (Y2): "çatı seçimini müşteri yapacak", "çatıyı müşteri seçsin"
    return _biz_ertelemesi([w for w in ham if w not in ("gorusuruz", "gorusmek")]) \
        or (any(w.startswith(_SONRAKI_ZAMAN) for w in ham)
            and any(_CATI_ERTELEME_FIILI.fullmatch(w) and not _OLUMSUZ_FIIL.fullmatch(w) for w in ham))   # "görüşürüz" vedadır; tur 23 (O7):
                                                                                                          # "çatı sonradan değişmeyecek"


# tur 24 (Y2, O1): sayısız seçim sorusu yalnız bu sözlerle (ve setin sözüyle) kurulur; başka ad ("fatura", "PDF", "adres", "randevu")
# taşıyan soru o şeyin sorusudur
_SECIM_SORUSU_SOZU = {
    "mi", "mu", "miyiz", "muyuz", "misiniz", "musunuz", "midir", "mudur", "misin", "musun", "ki", "acaba", "sizce", "bence", "sence",
    "bizce", "bu", "bunu", "buna", "bunlar", "su", "sunu", "boyle", "oyle", "simdilik", "de", "da", "daha", "en", "bir", "iyi", "iyidir",
    "tamam", "uygun", "olur", "olabilir", "olsun", "olsa", "kalsin", "kalsa", "secelim", "secsek", "secsem", "alalim", "alsak", "kalalim",
    "yapalim", "yapsak", "gidelim", "emin", "eminiz", "dogru", "yeterli", "guzel", "mantikli", "degil", "ne", "dersiniz", "dersin",
    "saglam", "dayanikli", "guvenli",
    "diyorsunuz", "evin", "kendi", "kendisi", "secim", "secimi", "secimimiz", "sonra", "sonradan", "ileride", "degistirsek",
    "degistirebilir", "degisebilir", "degistirebiliriz", "gecici", "olarak", "karar", "kararimiz", "kararimizi", "karari", "karardan",
    "musteri", "musterimiz", "esi", "esim", "der", "diyecek", "begenir", "begenecek", "razi", "kabul", "eder", "edecek", "onaylar",
    "onaylayacak", "ister", "sever", "yapiyoruz", "secimimizi", "yine", "hala", "boylece", "boylesi", "hangisi",
    # tur 24 sonrası: hitap ve dolgu ("olur mu abi?", "tamam mı hocam?", "peki olur mu?"), kişiye uygunluk ("bize uygun mu?", "müşteri
    # için iyi mi?") ve ekli yüklem ("uygundur değil mi?")
    "abi", "abim", "abicim", "abla", "ablacim", "hocam", "hocacim", "ustam", "ustacim", "ustamcim", "kardesim", "kardes", "efendim",
    "bey", "beyim", "beyefendi", "hanim", "hanimefendi", "reis", "sef", "dostum", "patron", "patronum", "ya", "yahu", "peki", "hani",
    "yani", "bize", "bizim", "size", "sizin", "icin", "musteriye", "musterinin", "musterimize", "musterimizin", "uyar", "uygundur",
    "tamamdir", "dogrudur", "yeterlidir", "mantiklidir", "guzeldir", "yav", "sorun", "problem", "olmaz", "makul", "duser",
    # tur 25 (Y2, O1, O5): hitap ("olur mu usta?", "aga", "kanka"), yeterlik ve beğeni ("yeter mi?", "en iyisi bu mu?", "hoş mu?"), onay
    # arama ("değil mi?", "sorun yok değil mi?"), seçimin ve kararın kökü ("iyi bir tercih mi?", "onaylayalım mı?"), kişinin görüşü ("ev
    # sahibi beğenir mi?", "müşterim razı olur mu?")
    "usta", "aga", "agam", "kanka", "hoca", "yeter", "iyisi", "olmus", "hos", "super", "cok", "harika", "tabi", "tabii", "evet", "yok",
    "sikinti", "sakinca", "sakincasi", "var", "isabetli", "kotu", "yanlis", "plan", "plani", "edelim", "olmali", "ev", "begenirler",
    "diyor", "dediniz",
    # tur 25 sonrası kendi yoklamamız: "nasıl olur?", "iyi fikir mi?", "müşteri sever mi?", "onaylıyor musunuz?"
    "nasil", "fikir", "fikirdir", "sevecek", "hoslanir", "hoslanacak", "itiraz", "kizar", "dayi", "dayim", "ustat", "ustadim", "haci",
    "amca", "amcam", "is", "gorur",
    # tur 26 (Y3): onay arama ("okey mi?", "tmm mı?"), seçim fiili ("diyelim mi?", "geçelim mi?", "kullanılsın mı?"), kalma ("haliyle mi
    # kalsın?", "mevcut hali mi?"), kıyas ("ikisi de olur mu?", "ucuz mu?"), süreç ("devam mı?"), görüş ("ne düşünüyorsun?", "tavsiye
    # eder misiniz?"), hitap ("kral")
    "okey", "ok", "tmm", "farketmez", "fark", "etmez", "diyelim", "gecelim", "kullanalim", "verelim", "gecsin", "olacak", "uygulansin",
    "kullanilsin", "yapilsin", "alinsin", "haliyle", "aynen", "mevcut", "hali", "eski", "normal", "standart", "ikisi", "ucuz", "pahali",
    "devam", "kral", "dusunuyorsun", "dusunuyorsunuz", "dusunursun", "dusunursunuz", "tavsiye",
    "kolay", "zor", "ikisinden"}                               # tur 28 (Y3): "nakliye için daha mı kolay?"
_HITAP_SOZU = {"abi", "abim", "abicim", "abla", "ablacim", "hocam", "hocacim", "ustam", "ustacim", "ustamcim", "kardesim", "kardes",
               "efendim", "bey", "beyim", "beyefendi", "hanimefendi", "reis", "sef", "dostum", "patron", "patronum", "usta", "aga",
               "agam", "kanka", "hoca", "dayi", "dayim", "ustat", "ustadim", "haci", "amca", "amcam", "kral"}
# tur 26 (Y4): bitişik soru eki ("tamammı", "olsunmu", "onaylıyormusunuz")
_BITISIK_SORU = re.compile(r"(?:tamam|olur|uygun|iyi|yeter|yeterli|dogru|ok|okey|guzel|olmaz|olsun|kalsin|onayliyor|onayli|onaylar)"
                           r"m[iu](?:d[iu]r|y[iu]z)?|(?:onayliyor|onayli|onaylar)m[iu]s[iu]n(?:[iu]z)?")   # tur 27 (O2): "iyimisiniz"
                                                                                                        # selamdır
_SELAM_SORUSU = re.compile(r"(?:iyi|nasil)m[iu]s[iu]n(?:[iu]z)?|nasilsin(?:iz)?|naber|nbr|ne\s?haber")


def _selam_sorusu(ws: list[str]) -> bool:
    """Hal hatır sorusu mu ("iyi misiniz?", "iyimisin", "nasılsınız"; tur 27, O2): ikinci kişiye "iyi" seçimin sorusu değildir."""
    return any(_SELAM_SORUSU.fullmatch(w) or (w == "iyi" and n + 1 < len(ws) and re.fullmatch(r"m[iu]s[iu]n(?:[iu]z)?", ws[n + 1]))
               for n, w in enumerate(ws))


_SELAM_SOZU = {"merhaba", "merhabalar", "mrb", "selam", "selamlar", "slm", "gunaydin", "kolay", "gelsin", "tesekkurler", "tesekkur",
               "ederim", "sagolun", "sagol", "aksamlar", "gunler", "hayirli", "isler", "ellerinize", "saglik", "siz", "sen", "de", "da",
               "ya", "peki"}


def _selamsiz(ws: list[str]) -> list[str]:
    """Hal hatır sorusu ve selam çıkarılmış cümle (tur 28, Y2): "hocam iyi misiniz bu çatı olur mu" → "hocam bu çatı olur mu"; yalnız
    selamsa hitap ve selam sözlerinden başka söz kalmaz."""
    out, n = [], 0
    while n < len(ws):
        if ws[n] == "iyi" and n + 1 < len(ws) and re.fullmatch(r"m[iu]s[iu]n(?:[iu]z)?", ws[n + 1]):
            n += 2
            continue
        if not _SELAM_SORUSU.fullmatch(ws[n]):
            out.append(ws[n])
        n += 1
    return out


def _yalniz_selam(ws: list[str]) -> bool:
    """Cümle selamdan ibaret mi ("Hocam iyi misiniz", "siz iyi misiniz?", "abi iyimisin")."""
    return _selam_sorusu(ws) and all(w in _HITAP_SOZU or w in _SELAM_SOZU for w in _selamsiz(ws))
_OLCUT_ADI_RX = re.compile(r"(?:kar|kis|ruzgar|butce|para|fiyat|deprem|yagmur|sicak|soguk|hava|nem|bolge|iklim)"
                           r"(?:[ae]|y[ae]|n[iu]n|[iu]n|d[ae]|t[ae]|l[ae]r)?")   # tur 26 (O2): "kargo", "karavan", "kişi", "havale" değil
_KISI_SOZU_RX = re.compile(r"musteri\w*|es(?:i|im|imiz|iniz|in|ine|ime|inin|imin|imizin)|hanim\w*|sahib\w*|aile\w*")   # "eşik" değil
_SECIM_SORUSU_CAPA = ("olsun", "kalsin", "kalsa", "olsa", "secelim", "secsek", "secsem", "alalim", "alsak", "kalalim", "yapalim",
                      "yapsak", "iyi", "tamam", "uygun", "olur", "olabilir", "emin", "dogru", "yeterli", "guzel", "mantikli", "begen",
                      "saglam", "dayanikli", "guvenli",
                      "razi", "kabul", "onaylar", "dersiniz", "dersin", "diyorsunuz", "der", "diyecek", "degistir", "degisebilir",
                      "bu", "bunu", "boyle", "oyle", "uyar", "olmaz", "makul", "duser", "yeter", "iyisi", "olmus", "hos", "super",
                      "harika", "evet", "tercih", "sec", "onayl", "tamamla", "degil", "sorun", "sikinti", "sakinca", "isabetli", "kotu",
                      "yanlis", "sever", "sevecek", "ister", "hoslan", "itiraz", "kizar", "gorur",
                      "okey", "ok", "tmm", "farketmez", "diyelim", "gecelim", "kullanalim", "verelim", "gecsin", "olacak", "uygulansin",
                      "kullanilsin", "yapilsin", "alinsin", "haliyle", "aynen", "mevcut", "standart", "normal", "ikisi", "ucuz", "pahali",
                      "devam", "dusun", "tavsiye", "kolay", "zor")
_OLCUT_SOZU = ("acisindan", "bakimindan", "yonunden", "olarak", "icin")
_SECIM_SORUSU_KOKU = ("tercih", "secti", "secil", "secim", "onayl", "tamamla")   # "tercihimiz", "seçtiğimiz", "müşterim"
_HITAP_ARDI = ("bey", "beyim", "hanim", "abi", "abla", "usta", "hocam", "hoca", "kardes", "kardesim")   # "olur mu Ahmet bey?"
_OLCUT_ADI = ("kar", "kis", "ruzgar", "butce", "para", "fiyat", "deprem", "yagmur", "sicak", "soguk", "hava", "nem", "bolge", "iklim")


_SUREC_KOKU = ("plan", "cizim", "proje", "gonder", "teklif", "pdf", "gorsel", "katalog", "zaman", "kadar", "gun", "hafta", "toplam",
               "dahil", "hemen", "simdi", "kac", "fiyat", "ucret", "odeme", "teslim", "fatura", "model", "numara", "gel", "bekle",
               "yapiyor", "yapacag", "sonra")


_KARAR_SORUSU_KOKU = ("onay", "dusun", "sec", "karar", "tercih", "bekle")   # "_KARAR_FIILI" başkadır
_KARAR_DISI_KONU = ("renk", "reng", "tarih", "montaj", "seramik", "fayans", "parke", "teslim", "odeme", "fatura", "kapora", "taksit",
                    "nakliye", "boya", "desen", "ebat", "ebad", "olcu", "seramig")    # tur 30 (O4): "model" setin seçeneğini de anar ("modeli sonra mı seçelim?")
_ZARF_FIIL = re.compile(r"\w+(?:[iu]nc[ae]|[ae]nc[ae]|[iu]nca|[ae]rken)")   # "görünce", "alınca", "gelince", "bitince"


def _zaman_konusu(ws: list[str], n: int) -> bool:
    """`ws[n]`'deki konu sözü zaman bildiriyor mu (tur 30, Y2): "ödemeden sonra", "montajdan önce", "teslim tarihine göre", "faturayı
    görünce", "ölçüyü alınca", "ödemeyle birlikte". Kararın nesnesi değildir: "ödemeden sonra mı onaylayalım?" onayın sorusudur;
    "kapı rengini sonra mı seçelim?" değil."""
    yalin = ws[n] in ("teslim", "montaj", "odeme", "fatura", "kapora", "nakliye", "olcu", "taksit", "sozlesme")   # "teslim tarihine göre"
    for k in range(n, min(n + (2 if yalin else 1), len(ws))):           # tur 31 (O4): "kapıları montajdan sonra" kapıların kararıdır
        a, b = ws[k], (ws[k + 1] if k + 1 < len(ws) else "")
        if (re.fullmatch(r"\w+(?:d[ae]n|t[ae]n)", a) and b in ("sonra", "once", "itibaren", "beri")) \
                or (re.fullmatch(r"\w+(?:y?[ae]|n[ae])", a) and b in ("kadar", "gore")) \
                or (re.fullmatch(r"\w+y?l[ae]", a) and b in ("birlikte", "beraber")) \
                or (_ZARF_FIIL.fullmatch(b) and b not in ("bence", "sence", "bizce", "sizce")) \
                or (k == n and re.fullmatch(r"\w+[dt][iu]kt[ae]n", b) and ws[k + 2:k + 3] == ["sonra"]):
            return True                                        # tur 32 (O3): "ödemeyi yaptıktan sonra", "ustayla birlikte mi onaylayalım?";
    return False                                               # "seramiğe ustayla birlikte" seramiğin kararıdır (pencere tek söz)
_SUREC_KONUSU = ("plan", "cizim", "proje", "teklif", "pdf", "gorsel", "katalog", "fatura", "odeme", "teslim", "fiyat", "ucret")
_ZAMAN_SOZU = {"hemen", "simdi", "simdilik", "sonra", "bugun", "yarin", "artik", "once", "direkt", "direk", "boyle", "yani"}
_TEYIT_SOZU = {"tamam", "olur", "uygun", "iyi", "yeter", "yeterli", "dogru", "ok", "okey", "tmm", "emin", "olmaz", "peki"}


def _dilek_fiili(w: str) -> bool:
    """İstek ya da gelecek kipiyle birinci çoğul ya da üçüncü tekil emir: "yapalım", "onaylayalım", "yapacağız", "olsun", "gelsin",
    "onaylansın"; "gönderirsin", "gönderiyorsun", "misin" değil."""
    return bool(re.fullmatch(r"\w+(?:[ae]l[iu]m|[ae]c[ae]g[iu]z)", w)
                or (re.fullmatch(r"\w+s[iu]n", w) and not re.fullmatch(r"\w*(?:[aeiu]r|yor|m[iu])s[iu]n", w)))


def _karar_sorusu(ws: list[str]) -> bool:
    """Soru onayın, seçimin ya da ertelemenin kendisini mi soruyor (tur 28, Y1): "hemen onaylayalım mı?", "2 gün düşünelim mi?",
    "şimdi mi seçelim?", "onayı hafta sonu verelim mi?", "hemen mi onaylansın?", "şimdi mi onaylıyoruz?", "onaylayıp gönderelim mi?".
    "onay gönderir misiniz?", "teklifi bekleyelim mi?" ve "onaylıyoruz, teklif ne zaman?" değil."""
    konu = any(w.startswith(_SUREC_KONUSU) for w in ws)
    onayli = any(w.startswith(("onay", "karar")) for w in ws)   # zaman yalnız onayın ya da kararın sorusunda: "rengi görünce mi seçelim?"
    if not any(w.startswith(("cati",) + _CATI_AD_KOKU) for w in ws) \
            and any((_konu_adi(w) or _yer_koku(w) or w.startswith(_KARAR_DISI_KONU) or _baska_modeli(ws, n))
                    and not w.startswith(("plan", "cizim", "proje", "teklif", "pdf", "gorsel", "katalog", "onay"))
                    and not (onayli and _zaman_konusu(ws, n)) for n, w in enumerate(ws)):
        return False                                           # tur 29 (O3): "kapı rengini sonra mı seçelim?", "montaj tarihini ne zaman
                                                               # seçelim?" başka konunun kararıdır; tur 30 (Y2): "ödemeden sonra mı
                                                               # onaylayalım?" değil (`_zaman_konusu`)
    for n, w in enumerate(ws):
        o, s = (ws[n - 1] if n else ""), (ws[n + 1] if n + 1 < len(ws) else "")
        kok = w.startswith(_KARAR_SORUSU_KOKU) and not w.startswith(("secenek", "secim", "kararli")) and not (w.startswith("bekle") and konu)
        ad = (w.startswith(("ver", "yap")) and any(re.fullmatch(r"(?:onay|karar|secim|tercih)(?:[iu]|[iu]n[iu]|[iu]m[iu]z[iu]?|l[ae]r[iu])?", x)
                                                    for x in ws[max(0, n - 4):n]))   # "onayı verelim mi?"; "onayladı ne yapalım?" değil;
                                                               # tur 30: "onayı ödemeden sonra mı verelim?"
        if not (kok or ad):
            continue
        if _dilek_fiili(w) or (re.fullmatch(r"\w+yor(?:[iu]z)?", w) and (_SORU_EKI.fullmatch(o) or _SORU_EKI.fullmatch(s)
                                                                          or re.fullmatch(r"m[iu]y[iu]z", s))):
            return True
        if re.fullmatch(r"\w+[iu]p", w) and any(_dilek_fiili(x) for x in ws[n + 1:]):
            return True                                        # "onaylayıp gönderelim mi?"
    return False


def _surec_sorusu(ws: list[str]) -> bool:
    """Soru sürecin, planın ya da selamın sorusu mu (tur 27, O1): "ne zaman?", "kaç gün?", "teklifi gönderir misiniz?", "son plan bu
    mu?", "iyi misiniz?", "2 ve 3 ay mı?"; "ne der / ne düşünüyorsun" kişinin görüşüdür, sürecin değil. Tur 28 (Y1): onayın, seçimin
    ya da ertelemenin sorusu ("hemen onaylayalım mı?", "2 gün düşünelim mi?"), gösterme ("model bu mu?", "bu çatıyla mı gönderelim?"),
    konusuz dilek ("ne yapalım?", "ne olsun?", "gelsin mi?"), teyit ("şimdi tamam mı?"), numara ("1 numara mı?") ve yalnız zaman sözü
    ("şimdi mi?") sürecin sorusu değildir."""
    if _yalniz_selam(ws):
        return True
    if _selam_sorusu(ws):
        ws = _selamsiz(ws)                                     # tur 28 (Y2): "hocam iyi misiniz onaylayalım mı?"
    if _karar_sorusu(ws):
        return False
    konu = any(w.startswith(_SUREC_KONUSU) for w in ws)
    cati = any(w.startswith(("cati",) + _CATI_AD_KOKU) for w in ws)
    zamanli = any((w == "ne" and s in ("zaman", "kadar")) or (w == "kac" and (_birimli(ws, n) or not s))
                  for n, (w, s) in enumerate(zip(ws, ws[1:] + [""])))
    for n, w in enumerate(ws):
        s = ws[n + 1] if n + 1 < len(ws) else ""
        if w in ("bu", "bunu", "buna", "bunla", "bununla", "bunlar", "su", "sunu", "suna", "sunla", "bunun") \
                and (cati or (not konu and (_SORU_EKI.fullmatch(s) or not any(x.startswith(_SUREC_KOKU) for x in ws)))):
            return False                                       # "model bu mu?"; "son plan bu mu?" planın sorusudur (tur 19); tur 29 (O4):
                                                               # "bunu ne zaman gönderirsiniz?", "bu kaça olur?" sürecin sorusudur
        if _dilek_fiili(w) and not konu and not zamanli and not _SORU_EKI.fullmatch(w):
            return False                                       # "ne yapalım?", "kaç numara olsun?"; "ne zaman gelsin?" değil
        if w in _TEYIT_SOZU and (_SORU_EKI.fullmatch(s) or s in ("misin", "musun")) and not konu:
            return False                                       # "şimdi tamam mı?", "hemen olur mu?"
        if w.isdigit() and not _birimli(ws, n) and (not s or s.startswith(("numara", "nolu")) or _SORU_EKI.fullmatch(s)):
            return False                                       # "1 numara mı?"; "2 ve 3 ay mı?", "2+1 ne kadar?", "2. etap" değil
    if all(w in _ZAMAN_SOZU or _SORU_EKI.fullmatch(w) or w in _HITAP_SOZU for w in ws):
        return False                                           # "şimdi mi?", "hemen mi?"
    for n, w in enumerate(ws):
        s = ws[n + 1] if n + 1 < len(ws) else ""
        if w == "ne" and s.startswith(("der", "diye", "dus")):
            continue
        if w.startswith(_SUREC_KOKU) or w in ("ne", "neler", "nedir") or (w[:1].isdigit() and s and not _birimsiz_sayi(ws, n)):
            return True
    return False


def _secim_sorusu(ws: list[str]) -> bool:
    """Sayısız seçim sorusu mu (tur 23, Y3; tur 24, Y2 ve O1: yalnız `_SECIM_SORUSU_SOZU` ile kurulmuş soru): soru ekiyle seçim
    fiili ("kalsın mı?", "bu mu olsun?", "evin kendi çatısı mı kalsın?", "geçici olarak mı seçsek?"), "olur mu?", "tamam mı?", "emin
    miyiz?", "doğru mu?", sonraki değişiklik ("sonra değiştirsek olur mu?"), çatının olurluğu ("çatı olur mu ki?") ya da kişinin görüşü
    ("müşteri ne der acaba?", "ne dersiniz?"). Başka ad ("fatura şirkete mi olsun?", "adres doğru mu?"), konu ya da ölçü taşıyan soru
    ("salon penceresi büyük mü olsun?", "montaj ne zaman olsun?") seçimin değil o konunun sorusudur."""
    if _OLCU_DESENI.search(" ".join(ws)) or _yalniz_selam(ws):
        return False                                           # tur 27 (O2): "Hocam iyi misiniz?" selamdır
    if _selam_sorusu(ws):
        ws = [w for w in _selamsiz(ws) if w not in _SELAM_SOZU or w in ("de", "da")]   # tur 28 (Y2): "Hocam iyi misiniz bu çatı olur mu"
    def olcut(k: int, w: str) -> bool:                    # tur 24 (Y2), tur 25 (O5): "fiyat açısından", "bütçeye göre", "kar için"
        s = ws[k + 1] if k + 1 < len(ws) else ""
        return s in ("acisindan", "bakimindan", "yonunden", "gore") \
            or (s in ("icin", "olarak") and (_konu_adi(w) or bool(_OLCUT_ADI_RX.fullmatch(w))) and w != "kisi")
    for k, w in enumerate(ws):                             # tur 26 (O2): hitap yalnız başta, sonda ya da soru ekinden sonra ("olur mu
        if w in _HITAP_SOZU and not (k == 0 or k == len(ws) - 1 or _SORU_EKI.fullmatch(ws[k - 1]) or ws[k - 1] in _HITAP_SOZU
                                     or ws[k - 1] in ("acaba", "ya", "peki", "ki", "sizce", "sence", "bence", "bizce")
                                     or ws[k - 1].startswith("cati") or _KISI_SOZU_RX.fullmatch(ws[k - 1])):   # usta?"); "montajda
            return False                                       # usta olur mu?" değil; tur 27 (O3): "sizce abi olur mu?", "bu çatı hocam"
    kalan = [w for k, w in enumerate(ws) if not olcut(k, w) and w not in ("acisindan", "bakimindan", "yonunden", "gore")]
    konulu_olcut = any(olcut(k, w) and not _OLCUT_ADI_RX.fullmatch(w) and ws[k + 1] in ("icin", "olarak") for k, w in enumerate(ws))
    if konulu_olcut and not any(w in ("bu", "bunu", "buna", "su", "sunu", "boyle", "oyle", "olsun", "kalsin", "kalsa", "olsa",
                                      "daha", "ikisi", "ikisinden", "en", "iyisi", "mantikli", "uygun", "iyi", "olur", "ucuz", "pahali",
                                      "kolay", "zor")
                                or w[:1].isdigit() or w.startswith(("cati", "sec", "tercih", "hangi") + _CATI_AD_KOKU) for w in kalan):
        return False                                           # tur 27 (O4): "montaj için ne düşünüyorsunuz?" montajın sorusudur;
                                                               # "montaj için bu mu olsun?" seçimin; tur 28 (Y3, O2): kıyas ve değer-
                                                               # lendirme ("nakliye için daha mı ucuz?", "montaj için olur mu?") seçimin
    if kalan and all(w in ("sence", "sizce", "nasil") for w in kalan):
        return True                                            # tur 26 (Y3): "1 olsun, sence?", "1 olsun, nasıl?"
    for k, w in enumerate(kalan):
        if not (w in _SECIM_SORUSU_SOZU or w[:1].isdigit() or len(w) == 1 or w.startswith(("cati",) + _CATI_AD_KOKU + _SECIM_SORUSU_KOKU)
                or _KISI_SOZU_RX.fullmatch(w) or _BITISIK_SORU.fullmatch(w)
                or _SECIM_BILDIRIMI.fullmatch(w) or _SOZ_BILDIRIMI.fullmatch(w)   # tur 34: "müşteri istedi tamam mı?"
                or (k + 2 == len(kalan) and kalan[k + 1] in _HITAP_ARDI) or (w == "sahibi" and kalan[k - 1:k] == ["ev"])):
            return False                                       # tur 24 (O1): "fatura şirkete mi olsun?", "adres doğru mu?"
        if w == "nasil" and not (k + 1 < len(kalan) and kalan[k + 1] in ("olur", "olsun", "olacak", "olmus")):
            return False                                       # tur 26 (O2): "nasıl yapalım?" sürecin sorusudur
        if w == "is" and not (kalan[k - 1:k] in (["bu"], ["su"], ["o"]) or kalan[k + 1:k + 2] == ["gorur"]):
            return False                                       # tur 26 (O2): "iş nasıl olur?"; "bu iş olur mu?", "iş görür mü?" değil
    ek = any(_SORU_EKI.fullmatch(w) or _BITISIK_SORU.fullmatch(w) for w in kalan) or "acaba" in kalan or "nasil" in kalan \
        or any(a == "ne" and b in ("der", "diyecek", "dersin", "dersiniz", "diyorsunuz", "diyor", "dusunuyorsun", "dusunuyorsunuz",
                                   "dusunursun", "dusunursunuz") for a, b in zip(kalan, kalan[1:]))
    return ek and any(w.startswith(_SECIM_SORUSU_CAPA) or _BITISIK_SORU.fullmatch(w) for w in kalan)   # tur 25 (O1): "müşteri ne der?"


_DUZELTME_SOZU = {"pardon", "hayir", "yanlis", "yanlislikla", "ozur", "pardn", "duzeltme", "duzeltiyorum", "veya", "yada", "yahut",
                  "aslinda", "yok"}
_DUZELTME_ARDI = {"olsun", "kalsin", "numara", "numarali", "nolu", "cati", "catisi", "yi", "i", "u", "yu", "olacak", "dedim", "demek",
                  "istedim", "yazdim", "olarak", "ile", "devam", "secenek", "secenegi", "secelim", "sectik", "evet", "tamam", "de", "da",
                  "olur", "olabilir"}                          # tur 30 (önceden var): "2 olsun aslında 1 de olur"


def _cati_atiflari(metin: str | None, katalog: Katalog, taban: dict, st: dict) -> tuple[bool, set[str], list[set[str]]]:
    """İE-42 (hakem tur 5, Y1, Y3): onaydan sonraki çatı setinde bu mesajın çatıya atıfları, bayinin sözünden. Seçim okuması (`oku`) yalnız
    tanıdığı cümleyi okur; öteki cümledeki çatı sözü ("1 olsun, kırmayı alın", "1 olsun, K ile devam edelim", "teklifte 2 de olsun",
    "mevcut çatıdan farklı olsun") seçimle çelişebilir. Bu işlev her cümleye bakar (soru cümlesi hariç):
    - istek olmayan cümlede kod, etiket harfi, numara, sıra sözü (yalnız seçim sözcükleriyle kurulmuş cümlede) ve evin kendi çatısı sözü
      seçimin hedefidir; başka/farklı ya da olumsuz sözle birlikte çatı sözü, setin dışındaki numara ya da kod kararsızlıktır;
    - her cümlede çatı adı kökü ("kırma", "beşik", "cumba", "kalkan"; ekli de) adında o kök geçen seçenekleri gösterir.
    Dönen (kararsız, hedefler, ad kümeleri): seçim hedeflerin tek elemanı olmalı ve her ad kümesinde bulunmalı."""
    harfler, numaralar = _set_etiketleri(taban, st)
    tk = str(taban.get("kod") or "").upper()
    son_sira = str(max([int(a.get("sira") or 0) for a in st.get("adaylar") or []] or [0]))
    sira = {**_SIRA_SOZU, "son": son_sira, "sonuncu": son_sira}
    set_kodlari = set(numaralar.values()) | {tk}
    adlar_kod = _set_cati_adlari(katalog, st)
    kendi_yapi = "celik" if tk.startswith(("Ç", "C")) else "prefabrik"
    kararsiz, hedefler, ad_kumeleri, soru_hedefleri, soru_secim, soru_adlari = False, set(), [], set(), set(), []
    secim_dili_sorusu = False
    parcalar = _cumleler(metin)
    tum = CO.norm(metin or "").split()

    def tum_atif(j: int) -> bool:
        x = tum[j]
        return (x in numaralar and not _birimli(tum, j)) or x in harfler or x.startswith(_CATI_AD_KOKU) or bool(_secim_kodlari(x, katalog))
    for n, w in enumerate(tum):                                # tur 29 (Y7): "2 olsun pardon 1", "2 olsun, yanlış yazdım 1", "2 olsun veya
        if (w in _DUZELTME_SOZU or (w == "ya" and n + 1 < len(tum) and tum[n + 1] == "da")) \
                and any(tum_atif(j) for j in range(n)):        # 1": iki numara, hangisi belli değil; "Hayır, 2 olsun" değil
            for j in range(n + 1, len(tum)):
                if tum_atif(j):
                    if all(y in _YUKLEM_SOZU or y in _HITAP_SOZU or y in _DUZELTME_ARDI for y in tum[j + 1:]):
                        kararsiz = True
                    break
    for n, h in enumerate(parcalar):
        if _soru_cumlesi(h):
            w0 = CO.norm(h).split()
            konu_sorusu: list[str] = []
            if _karar_sorusu(_selamsiz(w0)) or _bekleme_adi(w0):
                kararsiz = True                                # tur 28 (Y1): "2 olsun, 2 gün düşünelim mi?", "hemen onaylayalım mı?";
                                                               # tur 40 (önceden var): "biraz beklesek olmaz mı?"
            if not _cati_icerik_cumleleri(h, katalog, taban, st, konu_sorusu) and not konu_sorusu and not _surec_sorusu(w0):
                                                               # "son plan bu mu?" planın sorusudur (tur 19); tur 27 (O1): "ne zaman?",
                                                               # "teklifi gönderir misiniz?", "iyi misiniz?" sürecin ve selamın sorusudur
                secim_dili_sorusu = True                       # tur 26 (Y3): "1 olsun, okey mi?", "diyelim mi?", "mevcut hali mi kalsın?"

            def set_sozu(w):
                return w in numaralar or w in harfler or w in sira or w.startswith(("cati",) + _CATI_AD_KOKU) \
                    or bool(_secim_kodlari(w, katalog))
            ayrik = any(_ayrik_secenek(CO.norm(x).split(), set_sozu) for x in parcalar[n:n + 2])
            rica = [w for w in w0 if re.fullmatch(r"(?:degis|cevir|gec|al|kullan|yap)\w*[ae]bil\w*", w)]

            def rica_atfi(k: int, w: str) -> bool:             # tur 28 (O1): oda numarası ("yatak odası 2 penceresini"), birimli sayı
                once, sonra = (w0[k - 1] if k else ""), (w0[k + 1] if k + 1 < len(w0) else "")   # ("3 taksit", "1 hafta") ve sıra
                if w in numaralar:                             # sıfatı ("son olarak", "ilk oda") çatı numarası değildir
                    return not _birimli(w0, k) and not (_konu_adi(once) or _yer_koku(once) or once.startswith("oda")) \
                        and not (_konu_adi(sonra) or _yer_koku(sonra))
                if w in sira:
                    return sonra.startswith(("cati", "secenek", "model"))
                return w in harfler or w.startswith(_CATI_AD_KOKU) or bool(_secim_kodlari(w, katalog))
            def guclu_atif(k: int, w: str) -> bool:            # tur 29 (Y3, Y8): "2'yi aynı fiyata yapabilir misiniz?", "Kırma çatıyı
                sonra = w0[k + 1] if k + 1 < len(w0) else ""   # kaporayla alabilir miyiz?" çatının ricasıdır; "kapıları 2'ye" değil
                once, s3 = (w0[k - 1] if k else ""), (w0[k + 2] if k + 2 < len(w0) else "")
                if w in numaralar:                             # tur 30 (O3): "2 numaralı pencereyi", "yatak odası 2'yi" değil
                    return not _birimli(w0, k) and not (_konu_adi(once) or _yer_koku(once) or once.startswith("oda")) \
                        and (sonra in ("yi", "i", "yu", "u")
                             or (sonra.startswith(("numaray", "numarali", "nolu"))
                                 and not (_konu_adi(s3) or _yer_koku(s3) or s3.startswith(("oda", "pencere", "kapi")))))
                return w in harfler or w.startswith(_CATI_AD_KOKU) or bool(_secim_kodlari(w, katalog))
            if rica and (any(guclu_atif(k, w) for k, w in enumerate(w0)) or (any(rica_atfi(k, w) for k, w in enumerate(w0))
                    and not any((_konu_adi(w) or _yer_koku(w) or w.startswith(("odeme", "teslim", "tarih", "fatura", "kapora", "taksit")))
                                and not w.startswith(("cati",) + _CATI_AD_KOKU) for w in w0))):
                kararsiz = True                                # tur 27 (Y3): "Çatıyı 2 ile değiştirebilir misiniz?" çatı isteğidir: seti
                                                               # düşürmez, sorulur; tur 28 (Y4): "2'yi yapabilir misiniz?", "Kırma
                                                               # alabilir miyiz?"; başka konunun ricası değil
            teklif_sureci = any(w in ("zaman", "nezaman") or w.startswith(("gel", "gonder", "ilet", "yolla")) for w in w0)
            fiyat_n = [n for n, w in enumerate(w0) if w.startswith(_FIYAT_KOKU + ("para", "tutar", "maliyet"))
                       or (w.startswith("toplam") and (not any(map(_olcu_adi, w0[n + 1:n + 4]))   # tur 33 (O5): "toplam kaç gün"
                                                       or (w0[n + 1:n + 3] == ["ne", "kadar"]       # tur 34: "toplam ne kadar metrekaresi
                                                           and not (w0[n + 3:n + 4] and _olcu_adi(w0[n + 3])   # kaç?"; tur 35: "toplam ne
                                                                    and w0[n + 4:n + 5] != ["kac"]))))         # kadar gün?" değil
                       or (w.startswith("teklif") and not teklif_sureci)]   # "bakalım teklif ne zaman gelir?" teklifin zamanıdır
            onceki_p = CO.norm(parcalar[n - 1]).split() if n else []
            bekle_var = any(w in _BEKLE_GOR for w in w0) \
                or (any(w in _BEKLE_GOR for w in onceki_p)     # tur 35 (O2): "montajı sonra konuşuruz, fiyat ne kadar?" başka işin
                    and (not any(_bekle_disi(x) or _is_kalemi(x) for x in onceki_p)   # ertelemesidir; "bakalım ne zaman teslim,
                         or any(x in ("bakalim", "gorelim") or _soru_sozu(x) or x.startswith(_FIYAT_KOKU + ("para", "tutar", "maliyet"))
                                for x in onceki_p)   # ne kadar?" fiyatı da bekler; tur 36 (O2): "fiyatı ve montajı sonra konuşuruz"
                         or (n >= 2 and len(CO.norm(parcalar[n - 2]).split()) <= 3   # tur 37 (önceden var): "fiyatı, montajı sonra
                             and any(x.startswith(_FIYAT_KOKU + ("para", "tutar", "maliyet"))   # konuşuruz, ne kadar?"
                                     for x in CO.norm(parcalar[n - 2]).split()))))
            if bekle_var and (any(not _fiyatin_sahibi(w0, k) for k in fiyat_n)   # tur 34: "bakalım nakliye dahil fiyat ne kadar?"
                              or (not fiyat_n and (_dahil_fiyati(w0) or not any((_bekle_disi(w) or _is_kalemi(w))
                                                                                and not (w.startswith("teslim") and not w.startswith("teslimat"))
                                                                                for w in w0)) and any(   # tur 39: "kdv dahil teslim"
                             w in ("kadar", "kadara", "kaca", "kac", "kactan") and not _olcunun_kadari(w0, n)   # tur 33 (O5), tur 34 (Y1): "alan ne
                             and not (w in ("kaca", "kactan") and (w0[n - 1:n] == ["saat"]   # tur 41 (O5): "saat kaçtan itibaren"
                                                                   or w0[n + 1:n + 2] in (["itibaren"], ["sonra"], ["once"])))
                             and ((w in ("kaca", "kactan") and w0[n + 1:n + 2] != ["kadar"])   # tur 40: "kaça verirsiniz", "kaçtan"
                                  or (w0[n + 1:n + 2] and bool(_KAC_PARA_ARDI.fullmatch(w0[n + 1])))   # "kaç liraya", "tutuyo"
                                  or w0[n + 1:n + 2] in ([], ["olacak"], ["olur"], ["tutar"], ["tutacak"], ["eder"], ["edecek"], ["cikar"],   # kadar";
                                                     ["cikacak"], ["tutuyor"], ["oluyor"], ["ediyor"], ["cikiyor"], ["mal"], ["para"],
                                                     ["lira"], ["tl"], ["oluyo"], ["olcak"], ["gelir"], ["gelecek"],   # tur 38 (önceden var): "kaça gelir?",
                                                     ["geliyor"], ["bin"], ["milyon"], ["dolar"], ["euro"], ["avro"], ["liradan"],
                                                     ["tlden"]))   # "kaç bin?"; "bu ay ne kadar" değil; tur 36: "ne kadar
                             for n, w in enumerate(w0)))):                 # tutuyor?"; tur 37 (Y2): "nakliye dahil kaça olur?", "hepsi kaç?"
                kararsiz = True                                # tur 31 (Y1, önceden var): "1 olsun, bakalım fiyat uygun mu?" fiyatı bekler;
                                                               # tur 32: "bakalım ne kadar olacak?", "maliyet", "teklif uygun mu?"; başka
                                                               # işin fiyatı değil ("bakalım vinç fiyatı ne kadar?")
            if any(w in _BEKLE_GOR for w in w0) and not [
                    w for w in w0 if not (w in numaralar or w in harfler or w in sira or w in _BEKLE_GOR or w in _HITAP_SOZU
                                          or w in _YUKLEM_SOZU or w in ("ne", "neler", "olacak", "olur", "nasil", "diyecek", "der", "de",
                                                                        "da", "ki")
                                          or w.startswith(_ERTELEYEN_KISI) or _SECIM_BILDIRIMI.fullmatch(w) or _SOZ_BILDIRIMI.fullmatch(w))]:
                kararsiz = True                                # tur 30 (önceden var): "2 olsun, müşteri beğendi, bakalım ne olacak";
                                                               # "bakalım teklif ne zaman gelir?" değil
            if "hangisi" in w0 and not ayrik and not _konu_oncesi(w0, w0.index("hangisi")) and not _isin_hangisi(w0, w0.index("hangisi")) \
                    and any(w.endswith(("sa", "se")) or w.startswith(_KARARSIZ_KOKU) for w in w0):
                kararsiz = True                                # hakem tur 8 (O4): "hangisi ucuzsa", "hangisi uygunsa" seçimi bize bırakır
            h = _ODA_BOSLUGU.sub(r"\1+\2", h)                  # tur 15 (D-2): "2 + 1'in" oda programıdır
            h = _ODA_PROGRAMI_SOZ.sub(" ", h)                  # tur 16: "3+1'in fiyatı mı daha yüksek?" çatı numarası değildir
            hq = _IYELIK.sub(" ", h)                           # tur 12 (O-2): "2'nin fiyatı ne olacak?" seçim sorusu değildir
            wq = CO.norm(hq).split()
            hk = _IYELIK_KIYAS.sub(" ", h)
            wk = CO.norm(hk).split()
            if (_karar_konusu(w0) or _bagli_konu(w0)) \
                    and ((_kosul_var(w0, False, _ozel_adlar(h)) and not _is_kosulu(w0)) or _onay_ertelenmis(w0)) \
                    or _musteri_ertelemesi(w0) or _kararsizlik_var(w0, soru=True) or _secim_sorusu(w0) \
                    or (_ozne_siz_kesinlesme(w0) and not (n and _kesinlesme_oznesi(CO.norm(parcalar[n - 1]).split()))):
                kararsiz = True                                # tur 20 (Y3): "1 olsun, müşteri onaylayınca teslim ne zaman olur?"; tur 22
                                                               # (Y3): "çatı ne olacak bilmiyoruz", "müşteri beğenir mi bilmiyoruz"
            if (_set_zamiri(w0) and not ayrik) or _ertelemeli(w0):
                kararsiz = True                                # tur 19 (Y3): "1 olsun, müşteriye soralım mı?", "bir düşünelim mi?"                                # tur 17 (Y-A'): "1 olsun, hangisi olsun?", "2 olsun, başka çatı daha mı iyi?"
            if any(_SORU_EKI.fullmatch(w) or w == "daha" for w in wk):
                soru_secim |= _soru_numaralari(wk, numaralar, harfler)
                soru_secim |= set(_secim_kodlari(hk, katalog)) & set_kodlari   # tur 15 (Y-1): "1 olsun. 2 mi daha iyi?"
                if not any(_yer_koku(w) for w in wk):        # tur 16 (Y-A): "hangisi daha iyi?", "ikincisi daha mı iyi?"
                    soru_secim |= {numaralar.get(sira.get(m.group(1), "")) for n2, w in enumerate(wk)
                                   if (m := _SORU_SIRASI.fullmatch(w))
                                   and not (w == m.group(1) and n2 + 1 < len(wk)
                                            and _sira_sifati(w, wk[n2 + 1], wk[n2 + 2] if n2 + 2 < len(wk) else "",
                                                             wk[n2 + 3] if n2 + 3 < len(wk) else "", wk[n2 + 4:]))} - {None}
                                                       # tur 17 (O-M), tur 18 (Yüksek 1), tur 20 (Y1): eksiz sıra sözü çatı numarasıdır
                                                       # ("ikinci daha mı iyi?", "ikinci olabilir mi?"); yalnız ardından çatı dışı konu,
                                                       # sayma ya da derece sözü gelirse sıfattır ("ilk taksit", "ilk defa mı")
                for w in wk:                                   # "Evin kendi çatısı olsun, kırma mı daha iyi?"
                    kok = next((x for x in _CATI_AD_KOKU if w.startswith(x)), None)
                    kume = {c for c, g in adlar_kod.items() if kok and any(a.startswith(kok) for a in g)}
                    if 0 < len(kume) < len(adlar_kod):
                        soru_adlari.append(kume)
            else:                                              # tur 28: soru eksiz soru da çatıyı anar ("1 olsun, kırma ne zaman olur?",
                                                               # "2 ne kadar?", "3 numara ne kadar?", "kırmanın fiyatı ne?"): seçilen
                                                               # çatı değilse iki okuma vardır (tur 13 gibi), sorulur
                for i2, w in enumerate(wq):
                    s2 = wq[i2 + 1] if i2 + 1 < len(wq) else ""
                    s3 = wq[i2 + 2] if i2 + 2 < len(wq) else ""
                    if (numaralar.get(w) or harfler.get(w)) and not _birimli(wq, i2) \
                            and (not s2 or s2 in ("ne", "neler", "nedir", "nasil", "hangi", "icin", "de", "da", "ise")
                                 or (s2.startswith(("kac", "numara", "nolu"))
                                     and not (_konu_adi(s3) or _yer_koku(s3) or s3.startswith("oda")))):   # tur 29 (O6): "1 numaralı
                                                                                                        # oda nerede?" değil
                        soru_secim.add(numaralar.get(w) or harfler.get(w))
                soru_secim |= set(_secim_kodlari(hq, katalog)) & set_kodlari
                for w in wq:
                    kok = next((x for x in _CATI_AD_KOKU if w.startswith(x)), None)
                    kume = {c for c, g in adlar_kod.items() if kok and any(a.startswith(kok) for a in g)}
                    if 0 < len(kume) < len(adlar_kod):
                        soru_adlari.append(kume)
            yuklem = any(w in _YUKLEM_SOZU or w.startswith(("alsak", "secsek", "olsa")) for w in w0)
            for iy in _IYELIK.finditer(h) if yuklem else ():   # tur 13: sorunun konusu olan çatı seçimle karşılaştırılır
                if _ODA_PROGRAMI.search(iy.group(0)):
                    continue                                   # tur 14 (Orta-3): "2+1'in fiyatı" oda programıdır
                soru_hedefleri |= {numaralar.get(w) or harfler.get(w) for w in CO.norm(iy.group(0)).split()} - {None}
                soru_hedefleri |= set(_secim_kodlari(iy.group(0), katalog)) & set_kodlari
            if yuklem and (_soru_numaralari(wq, numaralar, harfler) or set(_secim_kodlari(hq, katalog)) & set_kodlari):
                kararsiz = True                                # hakem tur 11 (Y-3): seçim sorusu ("PA-06-K mı olsun, müşteri Ayşe Kaya",
                                                               # "2 mi olsun, …") seçim değildir; istekle gelince set kapanıyor, soru
                                                               # cümlesindeki kod plana gidiyordu: sorulur
            continue
        istek = bool(_cati_icerik_cumleleri(h, katalog, taban, st))
        if not istek and _eksiltili(h) and any(w in numaralar or w in harfler or _sira_kok(w, sira) for w in CO.norm(h).split()):
            # hakem tur 8 (Y1): eksiltili devam ("…, 2 de", "…, ikinciye de") istekten sonra o isteğin devamıdır (çatı seçimi değil);
            # öteki yerde ("1 olsun, 2 de olabilir", tek başına "2 de olur") seçimle çelişir ya da kararsızdır: sorulur. Hakem tur 9 (Y-1,
            # O-2): çatı sözü ya da etiket harfi taşıyan eksiltili söz ("…, çatı 2 de olsun", "…, K da olabilir") istekten sonra da çatıya
            # atıftır: iki okuma (seçim ya da "o da olur"), sorulur (önce çatı sessizce düşüyor ya da K seçiliyordu); "… de olur", "…
            # de olabilir" ve eksiz sıra sözü ("sonuncu da olur") seçeneği anar: sorulur
            w_h = CO.norm(h).split()
            if not (n > 0 and _cati_icerik_cumleleri(parcalar[n - 1], katalog, taban, st)) \
                    or any(w.startswith(("cati", "olur", "olabilir")) or w in harfler or w in sira for w in w_h):
                kararsiz = True
            continue
        if _SIRA_NUMARASI.fullmatch(h) and any(_cati_icerik_cumleleri(x, katalog, taban, st) for x in parcalar[n + 1:n + 2]):
            # hakem tur 7 (Y1, Y2): istekten önce tek başına "N." (numaralı liste maddesi ya da sıra sayısı: "1. yatak odası penceresi …",
            # "2. mutfak …") çatı numarası mı belli değil: seçim kaydedilmez, sorulur (çalışma kuralı 15)
            kararsiz = True
            continue
        ham = CO.norm(h).split()
        plan_istegi = istek and (bool(_OLCU_DESENI.search(h)) or any(w.startswith(_PLAN_ICERIK_KOKU) for w in ham))
        if _kosul_var(ham, plan_istegi, _ozel_adlar(h)):
            kararsiz = True                                    # hakem tur 9 (Y-4): "1 olsun, müşteri onaylarsa" koşullu: onay kaydedilmez
        onceki_w = CO.norm(parcalar[n - 1]).split() if n else []
        ham_b = onceki_w + ["ve"] + ham if 0 < len(onceki_w) <= 2 and onceki_w[0].startswith(_FIYAT_KOKU + ("tutar", "maliyet")) \
            and all(x in ("de", "da") for x in onceki_w[1:]) else ham   # tur 38 (önceden var): "fiyatı, montajı sonra konuşuruz"
        if not plan_istegi and _kisi_kosulu(ham):
            kararsiz = True                                    # tur 38 (Y1, önceden var): "müşteri gelsin, kabul ederiz", "müşteriye sorun"
        if not plan_istegi and (_bekle_gor(ham_b, lambda w: w in numaralar or w in harfler or w in sira or bool(_secim_kodlari(w, katalog)),
                                           [w for x in parcalar for w in CO.norm(x).split()])
                                or any(a.startswith("teklif") and b.startswith(("verdi", "vermis")) for a, b in zip(ham, ham[1:]))):
            kararsiz = True                                    # tur 29 (Y4, Y5, Y6): "1 olsun, sonra", "Ç8801 olsun ama şimdi değil", "1
                                                               # olsun, bekliyoruz", "teklif gelsin bakalım", "müşteri razı olması lazım";
                                                               # "müşteri teklif verdi" (Y1b: onay mı, başka teklif mi belli değil)
        if _onay_ertelenmis(ham):
            kararsiz = True                                    # hakem tur 10 (Y-1): "müşteri onaylayınca", "onayından sonra", "onay alalım"
        if _kararsizlik_var(ham, ardi=CO.norm(parcalar[n + 1]).split() if n + 1 < len(parcalar) else (),
                            onceki=CO.norm(parcalar[n - 1]).split() if n else ()) or _gore_bagi(ham) \
                or (not plan_istegi and _ozne_siz_kesinlesme(ham)
                    and not (n and _kesinlesme_oznesi(CO.norm(parcalar[n - 1]).split()))):
            kararsiz = True                                    # tur 14 (Yüksek-1): "1 olsun, bilemedik", "emin değiliz", "karar veremedik"
        if _erteleme_var(ham, plan_istegi) or _ertelemeli(ham) \
                or (ham and ham[-1] in ("ama", "fakat", "ancak")
                    and not ((ardi_b := _baglac_ardi(parcalar, n))
                             and all(_cekincesiz(x, haber=len(ardi_b) == 2 and k == 0) for k, x in enumerate(ardi_b))
                             and any(_plan_istegi_parcasi(x) or _secim_parcasi(x, katalog, numaralar, harfler, sira) for x in ardi_b))) \
                or _cati_ertelemesi(ham, CO.norm(parcalar[n + 1]).split() if n + 1 < len(parcalar) else ()):
            kararsiz = True                                    # tur 20 (O1), tur 21 (Y1): "Tamam ama, 2 olsun" ve "2 olsun ama, yatak
                                                               # odası 2 penceresi 120x180 olsun" değil; "1 olsun ama, şimdilik" kararsız
                                                               # hakem tur 6 (O2): "müşteriye soralım, sonra döneriz" seçim değildir; tur 11:
                                                               # onay ve "evet" sözü silinmeden önce ("müşteri evet deyince")
        temiz = _ONAY_SOZU.sub(" ", _talep_sozu_cikar(h, kendi_yapi))     # evin m²'si, oda programı, ölçüsü sayı değildir
        sozler, kodlar = [], []
        for _, soz, kod in _sozcukler(temiz, katalog):
            if kod:
                kodlar.append(str(Katalog.kod_normalize(kod) or kod).upper())
            else:
                sozler += CO.norm(soz).split()
        secilen = set(_secim_kodlari(temiz, katalog))          # değişimin kaynağı seçim değildir ("Ç8801K yerine Ç8801L", "K'dan L'ye")
        kodlar = [c for c in kodlar if c in secilen]
        kaynak = {i for i, w in enumerate(sozler) if (i + 1 < len(sozler) and sozler[i + 1] in ("dan", "den", "tan", "ten", "yerine"))
                  or (w.startswith(_CATI_AD_KOKU) and w.endswith(("dan", "den")))}
        sozler = _sira_baglami([w for i, w in enumerate(sozler) if i not in kaynak], sira)   # hakem tur 8 (Y3): "son haliyle"
        adli = [w for w in sozler if w.startswith(_CATI_AD_KOKU)]
        for w in adli:
            kok = next(x for x in _CATI_AD_KOKU if w.startswith(x))
            kume = {c for c, g in adlar_kod.items() if any(n.startswith(kok) for n in g)}
            if not istek or 0 < len(kume) < len(adlar_kod):    # istek cümlesinde yalnız seçenekleri ayıran ad ("kırma çatıya pencere")
                ad_kumeleri.append(kume)
        if any(w.startswith(_KARARSIZ_KOKU) for w in sozler) if not istek else \
                (any(w.startswith("ikisi") for w in sozler) and not _OLCU_DESENI.search(h)
                 and not any(w.startswith(_ODA_PENCERE_KOKU) for w in sozler)):
            kararsiz = True                                    # hakem tur 7 (O1), tur 8 (O4): "1 olsun, daha ucuz olsun", "ikisinden biri",
                                                               # "2 olsun, ikisinin fiyatını da gönderin" (iki çatının fiyatı: karar verilmedi);
                                                               # tur 9 (O-1): ölçülü ya da odalı istekte "ikisi" pencerelerdir ("yatak
                                                               # odalarının ikisinin de penceresi 120x180 olsun"): kararsızlık değil
        if istek:
            # istek cümlesinde sayı ve harf isteğindir ("yatak odası 1 penceresi"); hakem tur 6 (Y1): setin çatı kodu, çatı sözüne bitişik
            # numara ya da etiket ("çatı 2 …", "2 numaralı çatıyla …", "K çatısıyla …") ve tek başına etiket harfi ("… 120x180 K olsun")
            # çatıya atıftır: seçim okunmadıysa sorulur (istek sessizce düşmez, çatı da)
            hedef = {c for c in kodlar if c in set_kodlari and c != tk}
            for i in range(len(sozler) - 1):
                j = i + 1                                      # "2 numara olsun banyo 2 tane", "2'yi seçtik", "2 numarayı seçtik"
                while j + 1 < len(sozler) and (sozler[j] in _SAYI_EKI or sozler[j].startswith("numara")):
                    j += 1
                if (sozler[j] in _YUKLEM_SOZU or sozler[j].startswith(_SECIM_FIILI)) \
                        and (i == 0 or not sozler[i - 1].startswith(_ALAN_DISI_KOK + _EV_ADI_EK)
                             or sozler[i - 1].startswith(_EV_ADI_DISI)) and \
                        (r0 := sozler[i] if sozler[i] in numaralar else (sira.get(_sira_kok(sozler[i], sira) or "") or None)) in numaralar:
                    hedef.add(numaralar[r0])                   # hakem tur 7 (Y3): devrik sayı cümlesi ("2 olsun banyo", "3 olsun yatak odası
                                                               # sayısı") çatı numarası mı oda sayısı mı belli değil: sorulur; tur 9 (Y-2):
                                                               # önünde söz olsa da ("Peki 2 olsun banyo 2 tane", "Müşteri 2 olsun dedi …");
                                                               # "pencere sayısı 2 olsun" sayıdır; "Biz de 2 diyoruz",
                                                               # "müşteri 2 diyor" seçim sözüdür
            for i, w in enumerate(sozler):
                if w in harfler and not (i + 1 < len(sozler) and sozler[i + 1] in ("tip", "tipi", "seklinde", "sekli")):
                    hedef.add(harfler[w])
                if not w.startswith("cati"):
                    continue
                for j in (i - 1, i - 2, i + 1, i + 2):
                    if not 0 <= j < len(sozler) or (abs(j - i) == 2 and sozler[(i + j) // 2] not in _NUMARA):
                        continue
                    v = sozler[j]
                    sonraki = sozler[j + 1] if j + 1 < len(sozler) else ""
                    if v in numaralar and not sonraki.startswith(("pencere", "oda", "kapi", "adet", "tane", "derece", "metre", "cm")):
                        hedef.add(numaralar[v])
                    elif v in harfler:
                        hedef.add(harfler[v])
            hedefler |= hedef
            continue
        hedef = {c for c in kodlar if c in set_kodlari}
        kararsiz = kararsiz or any(c not in set_kodlari and Katalog.taban_kod(c) == Katalog.taban_kod(tk) for c in kodlar)
        hedef |= {harfler[w] for w in sozler if w in harfler}
        for w in sozler:
            if w.isdigit():
                if w in numaralar:
                    hedef.add(numaralar[w])
                else:
                    kararsiz = True
        if all(w.isdigit() or _sira_kok(w, sira) or w in harfler or w in _CATI_BAGLAM or w in _NUMARA or w.startswith("cati")
               or _nezaket(w) for w in sozler):
            hedef |= {numaralar.get(sira[r], "") for w in sozler if (r := _sira_kok(w, sira))} - {""}
        if not _plan_cumlesi(h) and any(w in _KENDI_SOZU for w in sozler) and (any(w.startswith("cati") for w in sozler)
                                                                              or _kendi_catisi_cumlesi(sozler)
                                                      or any(w in _KENDI_SOZU for w in sozler if w in ("kendi", "mevcut", "oldugu"))):
            hedef.add(tk)
        degismez = any(w.startswith("cati") for w in sozler) and any(w.startswith("degisiklik") for w in sozler) \
            and not any(w in _BASKA_SOZU or w in ("haric", "disinda") for w in sozler) \
            and any(w == "yok" or CO._OLUMSUZ_FIIL_T.fullmatch(w) for w in sozler)   # tur 16: "çatı hariç değişiklik yok" değil
        if degismez:
            hedef.add(tk)                                      # tur 14 (Orta-4): "çatıda değişiklik istemiyoruz/yok" evin kendi çatısıdır
        cati_sozu = bool(hedef or adli or any(w.startswith("cati") or w in _KENDI_SOZU for w in sozler))
        if cati_sozu and not degismez and any(w in _BASKA_SOZU or CO._OLUMSUZ_FIIL_T.fullmatch(w) for w in sozler):
            kararsiz = True                                    # "mevcut çatıdan farklı olsun", "evin kendi çatısı olmasın"
        hedefler |= hedef
    if soru_hedefleri - hedefler or (hedefler and (soru_secim - hedefler or any(not (a & hedefler) for a in soru_adlari))):
        kararsiz = True                                        # tur 13: "1 olsun, 2'nin fiyatı ne olacak?" (1 mi, fiyata göre 2 mi): sorulur
    if secim_dili_sorusu and hedefler <= {tk}:
        kararsiz = True                                        # tur 26 (Y3): evin çatısı onaylanacakken yalnız seçim sözleriyle kurulan
                                                               # konusuz soru ("1 olsun, okey mi?") seçimin sorusudur: onay kaydedilmez
    return kararsiz, hedefler, ad_kumeleri


_M2_SOZU = re.compile(r"(?<![\d.,x×])(\d{2,3}(?:[.,]\d+)?)\s*(?:m2|m²|mt2|metre\s*kare|metrekare)", re.IGNORECASE)
_ODA_SOZU = re.compile(r"(?<![\d.,])(\d)\s*\+\s*(\d)(?![\d.,])")
_OLCU_SOZU = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d+)?)\s*(?:m\s*|metre\s*)?[x×*]\s*(\d{1,2}(?:[.,]\d+)?)(?![\d.,])", re.IGNORECASE)
_KENAR_SOZU = re.compile(r"(?<![\d.,x×])(\d{1,2}(?:[.,]\d+)?)\s*(?:m|mt|metre)(?![a-z0-9²])", re.IGNORECASE)
# m² sözünün evin alanı olmadığını gösteren sözcükler: oda, veranda, arsa, çatı, pencere ("salon 25 m2", "veranda 12 m2", "arsa 500 m2")
_ALAN_DISI_KOK = ("salon", "oturma", "yatak", "mutfa", "banyo", "wc", "tuvalet", "antre", "hol", "koridor", "veranda", "teras", "balkon",
                  "arsa", "bahce", "parsel", "depo", "kiler", "giyinme", "cati", "ofis", "dukkan", "garaj", "odasi", "odanin", "odaya",
                  "odalar", "pencere", "kapi", "vasistas", "cam", "sundurma", "giris", "kamelya", "pergole", "otopark", "havuz",
                  "bodrum", "camasir", "cocuk", "misafir", "ebeveyn", "calisma", "kisim", "bolum",
                  # hakem tur 5 (O3): evin yanındaki başka yapı ("4x5 sera", "yanına 3x4 kulübe")
                  "sera", "kulube", "cardak", "gazebo", "kumes", "ahir", "barinak", "konteyner", "yanina", "yaninda")


def _alan_disi(w: str) -> bool:
    return w == "oda" or w.startswith(_ALAN_DISI_KOK)


def _ev_m2_mi(q: str, m: re.Match) -> bool:
    """Cümledeki m² sözü evin alanı mı: önündeki beş sözcükte ya da hemen ardında oda, veranda, arsa ya da çatı sözü olan m² evin alanı
    değildir ("salon 25 m2", "veranda kısmının alanı da 12 m2", "12 m2 veranda", "15 m2'lik teras", "arsa 500 m2"); "85 m2 verandalı",
    "verandalı 85 m2" evin alanıdır (hakem tur 4, B1)."""
    sahip = lambda w: bool(re.search(r"l[iu]$", w))
    once = CO.norm(q[:m.start()]).split()[-5:]
    sonra = []                                                 # hakem tur 5 (O3): ardındaki üç sözcük ("15 m2 kadar veranda", "15
    for w in CO.norm(q[m.end():]).split():                     # metrekarelik bir veranda", "12 m2 kapalı teras"); yüklemde durur
        if w in _YAPI_DUR:                                     # ("85 m2 olsun, veranda kalsın" evin alanıdır)
            break
        if w not in ("lik", "luk", "li", "lu"):
            sonra.append(w)
        if len(sonra) == 3:
            break
    return not (any(_alan_disi(w) and not sahip(w) for w in once) or any(_alan_disi(w) and not sahip(w) for w in sonra))


def _ev_m2_sozleri(metin: str | None) -> list[float]:
    """Bayinin yazdığı evin m²'leri (`_ev_m2_mi`)."""
    out = set()
    for h in _cumleler(metin):
        q = h.lower()
        out |= {float(m.group(1).replace(",", ".")) for m in _M2_SOZU.finditer(q) if _ev_m2_mi(q, m)}
    return sorted(out)


def _m2_sozle_destekli(metin: str | None, deger: float) -> bool:
    """LLM'in okuduğu m² bayinin sözünde var mı ("alanı 100 olsun", "yüz metrekare"): oda, veranda, arsa ya da pencere sözü olmayan bir
    cümlede sayının kendisi ya da m²/alan sözü. Bağlamdan yinelenen değer ("tamam" → 87) sözde yoktur."""
    sayilar = {f"{deger:g}", f"{deger:g}".replace(".", ",")}
    for h in _cumleler(metin):
        if any(_alan_disi(w) for w in CO.norm(h).split()):
            continue
        ham = h.lower()
        if re.search(r"m2|m²|mt2|metre\s*kare|metrekare|\balan", ham) or any(
                re.search(rf"(?<![\d.,x×]){re.escape(s)}(?![\d.,x×])", ham) for s in sayilar):
            return True
    return False


def _dis_olcu_sozu(metin: str | None, t: Talep) -> dict | None:
    """Bayinin yazdığı dış ölçü (metre): iki kenar ("8x11", "7,5 x 11,5 m"; her kenar 3–30 m, pencere ya da kapı sözü olmayan cümlede)
    ya da LLM'in okuduğu bir kenarla aynı tek kenar ("boyu 8 metre"). Pencere ölçüsü ("60x40", "1,20x1,20") dış ölçü değildir."""
    def uygun(h: str) -> bool:                                 # hakem tur 4, B8: oda sözü olan cümle ("mutfak 3x4 olsun") de değil
        n = CO.norm(h).split()
        return "cm" not in n and not any(w.startswith(("pencere", "kapi", "vasistas", "cam", "dolap"))
                                         or (_alan_disi(w) and not w.startswith("cati") and not re.search(r"l[iu]$", w)) for w in n)
    llm = t.dis_olcu.model_dump() if t.dis_olcu is not None else {}
    for h in _cumleler(metin):
        if not uygun(h):
            continue
        for a, b in _OLCU_SOZU.findall(h.lower()):
            en, boy = sorted((float(a.replace(",", ".")), float(b.replace(",", "."))))
            if 3 <= en <= 30 and 3 <= boy <= 30:
                return {"en_m": en, "boy_m": boy}
    kenarlar = [float(v) for v in (llm.get("en_m"), llm.get("boy_m")) if v]
    for h in _cumleler(metin):
        if not uygun(h):
            continue
        for x in _KENAR_SOZU.findall(_M2_SOZU.sub(" ", h.lower())):
            v = float(x.replace(",", "."))
            if 3 <= v <= 30 and any(abs(v - e) <= 0.05 for e in kenarlar):
                return {a: v for a, v in llm.items() if v}
    return None


def _cati_adiminda_talep_degisti(k: Konusma, t: Talep, metin: str | None, taban: dict) -> dict:
    """İE-42 (hakem tur 2, O1, O4, O8; tur 3): çatı seti açıkken bu mesaj talebi değiştiriyor mu? Bayinin kendi sözünden okunur (K18;
    `metin` soru cümleleri çıkmış metindir: "100 m2 olur mu?" talep değildir): evin m²'si (`_ev_m2_sozleri`; LLM'in m²'si yalnız sözde
    varsa, `_m2_sozle_destekli`), oda programı ("3+1"), dış ölçü (`_dis_olcu_sozu`), kat ve yapı türü (yalnız sözü geçerse). Kıyas
    taslaktaki ve evin kartındaki değerle; ikisinden de farklı (m²'de 0,5 m²'den çok) olan değer değişikliktir. Dönen sözlük değişen
    alanlar (yoksa boş)."""
    ts, model = k.d.get("taslak") or {}, taban or {}
    q = (metin or "").lower()
    n = CO.norm(metin)
    yeni: dict = {}
    m2_ref = [float(v) for v in (ts.get("alan_m2"), model.get("katalog_m2")) if isinstance(v, (int, float))]
    farkli = lambda v: not m2_ref or all(abs(v - r) > 0.5 for r in m2_ref)
    m2ler = [v for v in _ev_m2_sozleri(metin) if farkli(v)]
    llm_m2 = float(t.alan_m2) if isinstance(t.alan_m2, (int, float)) else None
    if m2ler:
        yeni["alan_m2"] = llm_m2 if llm_m2 in m2ler else m2ler[0]
    elif llm_m2 is not None and farkli(llm_m2) and _m2_sozle_destekli(metin, llm_m2):
        yeni["alan_m2"] = llm_m2
    oda_ref = {str(v) for v in (ts.get("oda_programi"), model.get("oda_programi")) if v}
    odalar = [f"{a}+{b}" for a, b in _ODA_SOZU.findall(q)]
    farkli_oda = [o for o in odalar if o not in oda_ref]
    if farkli_oda:
        yeni["oda_programi"] = t.oda_programi if t.oda_programi in farkli_oda else farkli_oda[0]
    olcu = _dis_olcu_sozu(metin, t)
    if olcu:
        e = ts.get("dis_olcu") or {}
        if not (e.get("en_m") and e.get("boy_m") and olcu.get("en_m") and olcu.get("boy_m")
                and sorted(map(float, (olcu["en_m"], olcu["boy_m"]))) == sorted(map(float, (e["en_m"], e["boy_m"])))):
            yeni["dis_olcu"] = olcu
    kat_ref = {int(v) for v in (ts.get("kat_sayisi"), model.get("kat")) if isinstance(v, (int, float)) or str(v or "").isdigit()} or {1}
    kat_soz = None                                             # hakem tur 4, B2: "2 katlı", "iki katlı", "dubleks" (LLM kat yazmasa da)
    for h in _cumleler(q):                                     # malzeme katı ("çift kat yalıtım") değil; olumsuzlanan kat sözü ("2 katlı
        if _KAT_DISI.search(h):                                # olmasın") değil, "tek katlı olmasın 2 katlı olsun" 2 kattır (hakem tur 5)
            continue
        mk = next((m for m in _COK_KAT_SOZU.finditer(h) if not _sonra_olumsuz(h[m.end():])), None)
        if mk:
            kat_soz = int(mk.group(1)) if mk.group(1) else {"iki": 2, "çift": 2, "cift": 2, "üç": 3, "uc": 3}.get((mk.group(2) or "").lower(), 2)
            break
    if not kat_soz:
        for h in _cumleler(q):
            if _KAT_EKLE_SOZU.search(h) and not _KAT_DISI.search(h) and not _TALEP_OLUMSUZ.search(h):
                kat_soz = max(kat_ref) + 1
                break
    if t.kat_sayisi and re.search(r"\b(?:kat|katli|dubleks|tripleks)\b", n) and int(t.kat_sayisi) not in kat_ref:
        yeni["kat_sayisi"] = int(t.kat_sayisi)
    elif kat_soz and kat_soz not in kat_ref:
        yeni["kat_sayisi"] = kat_soz
    yapi_ref = {str(v) for v in (ts.get("yapi_turu"), model.get("yapi_turu")) if v} or \
        {"celik" if ((k.d.get("son_is_emri") or {}).get("yapi") or {}).get("sistem") == "celik" else "prefabrik"}
    for h in _cumleler(metin):                                 # yapı sözü bayinin cümlesinde (kapı, pencere, kolon, çatı sözü değil)
        if _YAPI_DISI.search(h):
            continue
        sozdeki = _olumlu_yapi_sozleri(h)                      # "çelik olmasın" istek değil; "prefabrik değil çelik olsun",
        if len(sozdeki) == 1 and sozdeki[0] not in yapi_ref:   # "prefabrik istemiyoruz çelik olsun" istektir (hakem tur 5, O1)
            yeni["yapi_turu"] = t.yapi_turu if t.yapi_turu == sozdeki[0] else sozdeki[0]
            break
    return yeni


_YAPI_DUR = {"olsun", "olacak", "olmali", "istiyoruz", "istiyorum", "isteriz", "yapin", "yapalim", "yapilsin", "ama", "fakat", "ve"}


def _sonra_olumsuz(kalan: str) -> bool:
    """Sözün ardındaki üç sözcükte, olumlu yükleme ya da başka yapı sözüne gelmeden olumsuz söz var mı ("… olmasın", "… istemiyoruz")."""
    for z in CO.norm(kalan).split()[:3]:
        if z.startswith(("celik", "prefabrik")) or z in _YAPI_DUR or re.fullmatch(r"\d|tek|iki|uc|cift", z):
            return False
        if CO._OLUMSUZ_FIIL_T.fullmatch(z):
            return True
    return False


def _olumlu_yapi_sozleri(h: str) -> list[str]:
    """Cümlede olumsuzlanmamış yapı türü sözleri (hakem tur 5, O1): yapı sözünden sonraki üç sözcükte, başka yapı sözüne ya da olumlu
    yükleme ("olsun") gelmeden olumsuz söz ("olmasın", "istemiyoruz", "değil") varsa o söz olumsuzdur."""
    w = CO.norm(h).split()
    out = []
    for i, x in enumerate(w):
        y = "celik" if x.startswith("celik") else "prefabrik" if x.startswith("prefabrik") else None
        if y is not None and not _sonra_olumsuz(" ".join(w[i + 1:])) and y not in out:
            out.append(y)
    return out


def _yeni_musteri(k: Konusma, t: Talep, metin: str | None) -> bool:
    """Bu mesaj başka bir müşterinin talebi mi: LLM'in okuduğu müşteri adı bayinin sözünde geçiyor ve adı taslaktaki müşterinin adından
    farklı ("Mehmet Deneme için 60 m2 1+1 lazım"; taslakta Ayşe Deneme). Taslakta müşteri yoksa ad bu planın bilgisidir; ilk adı aynı olan
    ad düzeltmedir ("Ayşe Deneme Yılmaz") (hakem tur 3, O5, O6)."""
    unvan = {"bey", "beye", "beyin", "hanim", "hanima", "bay", "bayan", "sayin", "musteri", "musterimiz"}
    yeni = [w for w in CO.norm(t.musteri.ad if t.musteri is not None and t.musteri.ad else "").split() if w not in unvan]
    eski = [w for w in CO.norm(((k.d.get("taslak") or {}).get("musteri") or {}).get("ad")).split() if w not in unvan]
    if not yeni or not eski or yeni[0] == eski[0]:
        return False
    sozler = CO.norm(metin).split()
    if any(w in ("adi", "ismi", "isim", "adini", "ismini") for w in sozler) and any(
            w.startswith(("yanlis", "duzelt", "hatali", "degis")) for w in sozler):
        return False                                           # "müşteri adı yanlış, Fatma Deneme olacak": adın düzeltmesi (hakem tur 4);
                                                               # "müşterinin adını Zeynep Deneme olarak değiştirin" (tur 5)
    # ekli ad da adın kendisidir ("Mehmet Yılmazın evi", "Mehmet beye"; hakem tur 4, B6)
    return all(any(s == w or (len(w) >= 3 and s.startswith(w) and len(s) - len(w) <= 3) for s in sozler) for w in yeni if len(w) >= 2)


def _cati_adiminda_istek_yok(k: Konusma, t: Talep, metin: str | None, secim_metni: str = "") -> bool:
    """Çatı sözü olmayan mesaj bir istek taşımıyor mu ("tamam", "bakalım", "teşekkürler"; LLM'in bağlamdan yinelediği kod, m², oda, ölçü,
    veranda, yükseklik sayılmaz: hakem tur 3, O4)? Öyleyse çatı sorulur, set açık kalır. İstek ya da bilgi taşıyan mesaj (bayinin sözünde
    istek cümlesi, `k.cati_ek`; iptal, pano komutu, açık yeni talep sözü) seti kapatır ve bugünkü yoldan gider: değişiklik isteği sessizce
    düşmez (Lokman, 13 Ekim). Hızlı istek ve pano komutu soru cümlesinde aranmaz ("Ç8801K mi Ç8801L mi olsun?" kararsızlıktır)."""
    if _iptal_sozu(metin) or _acik_yeni_talep(metin) or CO.hizli_istek(secim_metni) or any(YPO.oku(secim_metni)):
        return False
    if t.niyet not in ("diger", "revizyon", "yeni_talep"):
        return False
    return not getattr(k, "cati_ek", False)


def _sozdeki_pencere_alanlari(t: Talep, icerik: list[str]) -> dict:
    """İE-42 (hakem tur 4, Y5): çatı setinde LLM'in pencere okuması bayinin sözünde yoksa (cümlelerde pencere sözü ya da o ölçü yok) bağlamdan
    yinelemedir ("1 olsun, verandayı kaldırın" → eski SALON 120x120): talebe girmez, pencere sorusu açmaz (K18). Dönen: güncellenecek alanlar."""
    soz = any(_PENCERE_SOZU.search(CO.norm(h)) for h in icerik)
    if soz:
        return {}
    olculer = {_cm_olcu(a, b) for h in icerik for a, b in _PENCERE_OLCUSU.findall(h)}
    return {"pencereler": [p for p in t.pencereler if p.olcu and p.olcu in olculer],
            "varyantlar": [v for v in t.varyantlar if not v.tur.startswith("pencere")]}


def _cati_adimi_yeni_talep(k: Konusma, t: Talep, taban: dict, degisen: dict, yeni_musteri: bool = False) -> Talep:
    """Hakem tur 1 bulgu 9 ve tur 2 (O1, O6): çatı seti açıkken talep değişti (m², dış ölçü, oda, kat ya da yapı türü). Talep yeni talep olarak
    okunur; önceki mesajların bilgisi düşmez: müşteri (birleşir), özel istekler (birleşir), bina özellikleri (birleşir), oda programı, kat ve
    yapı türü (yazılmadıysa taslaktan, yoksa evin kartından; yapı türü yoksa planın sisteminden). Yeni dış ölçü eski m²'nin, yeni m² eski dış
    ölçünün yerine geçer. Pencereler bu mesajınkiler (eski evin pencereleri yeni eve taşınmaz). Hakem tur 3 (O6): talep başka bir müşterinin
    (`_yeni_musteri`) ise eski müşterinin adı, sevk adresi, özel istekleri ve bina özellikleri taşınmaz."""
    ts, model = k.d.get("taslak") or {}, taban or {}
    sistem = ((k.d.get("son_is_emri") or {}).get("yapi") or {}).get("sistem")
    bu_musteri = {a: v for a, v in (t.musteri.model_dump() if t.musteri else {}).items() if v}
    eski_ozel = list(ts.get("ozel_istekler") or [])
    m = bu_musteri if yeni_musteri else {**(ts.get("musteri") or {}), **bu_musteri}
    yeni_olcu = "dis_olcu" in degisen
    if "alan_m2" in degisen:
        alan = degisen["alan_m2"]
    elif yeni_olcu:
        alan = None
    else:
        alan = ts.get("alan_m2") if ts.get("alan_m2") is not None else model.get("katalog_m2")
    d = t.model_dump(mode="json")
    d.update({
        "niyet": "yeni_talep", "katalog_kodu": None, "alan_m2": alan,
        "dis_olcu": degisen.get("dis_olcu") if yeni_olcu else (None if "alan_m2" in degisen else ts.get("dis_olcu")),
        "oda_programi": degisen.get("oda_programi") or ts.get("oda_programi") or model.get("oda_programi"),
        "kat_sayisi": degisen.get("kat_sayisi") or ts.get("kat_sayisi") or model.get("kat"),
        "yapi_turu": degisen.get("yapi_turu") or ts.get("yapi_turu") or model.get("yapi_turu")
                     or ("celik" if sistem == "celik" else "prefabrik"),
        "musteri": m or None,
        "ozel_istekler": ([s for s in t.ozel_istekler if s not in eski_ozel] if yeni_musteri
                          else list(dict.fromkeys(eski_ozel + list(t.ozel_istekler)))),
        "bina_ozellikleri": ({**(t.bina_ozellikleri or {})} if yeni_musteri
                             else {**(ts.get("bina_ozellikleri") or {}), **(t.bina_ozellikleri or {})}),
    })
    if d["kat_sayisi"] is not None and not isinstance(d["kat_sayisi"], int):
        d["kat_sayisi"] = int(d["kat_sayisi"]) if str(d["kat_sayisi"]).isdigit() else None
    return Talep.model_validate(d)


def _cati_adimi(k: Konusma, t: Talep, metin: str | None, katalog: Katalog) -> tuple[Talep, Karar | None]:
    """Onaydan sonraki çatı seti açıkken gelen mesaj. Dönen (talep, karar): karar varsa o; yoksa talep bugünkü yoldan işlenir.
    - selam: bugünkü cevap, set açık kalır. Ret ("Revize et"): set kapanır.
    - Mesaj bayinin sözünden okunur (K18; hakem tur 3): soru cümlesi seçim ve istek değildir (`_cati_adimi_secim_metni`, her niyette),
      seçim dışındaki cümleler istek ya da bilgidir (`_cati_icerik_cumleleri`; LLM'in alanlarına bakılmaz).
    - Talep değişti (m², oda, dış ölçü, kat, yapı türü; `_cati_adiminda_talep_degisti`, her niyette): çatı seçiminden önce gelir. Set
      kapanır, talep önceki bilgisiyle yeni talep olur (başka müşterininse bilgisi taşınmaz); bayiye r01 onayının geçersiz kaldığı ve aynı
      mesajın çatı seçiminin kaydedilmediği yazılır (hakem tur 2, O1, O6; tur 3).
    - Çatı seçimi (düğme, numara, sıra sözü, kod, etiket; prefabrikte `_prefabrik_cati_istegi`, çelikte `_celik_cati_adimi_okumasi`):
      evin kendi çatısı ve istek cümlesi yok → onay kaydedilir, plan aynen; başka çatı (ya da istekle birlikte) → talep o çatının revizyonu
      olur (`k.cati_secimi`; revizyon hakkına takılmaz), metni soru cümlesiz söz (`k.cati_adimi_metni`), LLM'in talep alanları (m², oda,
      ölçü, kat, yapı) taşınmaz; istek cümlesi yoksa LLM'in pencere, varyant ve özel istek yinelemesi de taşınmaz. Mesajın başı "Çatı: …
      (kod)." İstek geri çevrilir ya da plan değişmezse `karar_ver` çatı seçimini ayrıca ele alır (`k.cati_adimi_secimi`).
    - Onay ve soru (hakem tur 1, bulgu 8; tur 2, O2 ve D4): seçim yoksa onay "Hangi çatı olsun?", soru bugünkü cevap.
    - Niyet "diğer" ya da "yeni talep" okunan istek ve bilgi revizyondur (hakem tur 2, O5); başka müşterinin talebi değildir (tur 3).
    - Çatı sözü olmayan mesaj: istek taşımıyorsa soru (`_cati_adiminda_istek_yok`); taşıyorsa set kapanır, mesaj bugünkü yoldan
      (planın değişikliği; onay düşer, "r01 onayınızı geçersiz kıldı")."""
    ca = k.d.get("cati_adimi")
    if not ca:
        return t, None
    st = k.d.get("secenek_seti") or {}
    ie = k.d.get("son_is_emri") or {}
    taban = katalog.aday(ca.get("kod"))
    if not (st.get("durum") == "acik" and st.get("tur") == "cati_varyanti" and k.d.get("asama") == "onay_bekliyor" and taban is not None
            and ie.get("is_emri_no") == ca.get("is_emri_no") and int(ie.get("revizyon") or 1) == ca.get("rev")):
        k.d.pop("cati_adimi", None)
        return t, None
    if t.niyet == "selam":
        return t, None
    if t.niyet == "red":
        _cati_adimini_kapat(k, st, "plan değişikliği istendi")
        return t, None
    k.cati_ham_metin = metin or ""                             # tur 48 (G-O4): yan kodun önündeki "ama" ön okumada atılır
    if metin:                                                  # hakem tur 6: kod yazımı, sıra sayısı, virgülsüz seçim + istek
        metin = _cati_adimi_on_okuma(metin, katalog, taban, st)
    son_metin0 = k.d.get("son_metin")
    celik_mi = (ie.get("yapi") or {}).get("sistem") == "celik"
    onay_soru = t.niyet in ("onay", "soru")
    secim_metni = _cati_adimi_secim_metni(metin)
    k.d["son_metin"] = secim_metni.strip()
    k.cati_numara_metni = None
    fiyat_sorulari: list[str] = []
    icerik = _cati_icerik_cumleleri(metin, katalog, taban, st, fiyat_sorulari)
    k.cati_fiyat_sorusu = bool(fiyat_sorulari)
    ek = bool(icerik) or any(YPO.oku(metin))
    k.cati_icerik, k.cati_ek = icerik, ek
    baska = [c for c in _secim_kodlari(metin, katalog) if Katalog.taban_kod(c) != Katalog.taban_kod(taban["kod"])]   # bayinin yazdığı başka ev
    baska_llm = bool(t.katalog_kodu and Katalog.taban_kod(t.katalog_kodu) != Katalog.taban_kod(taban["kod"]))
    yeni_soz = _iptal_sozu(metin) or _acik_yeni_talep(metin)
    yeni_musteri = _yeni_musteri(k, t, metin)
    llm_okuma = CC.okuma(t.cati_cevabi, st)
    llm_yolu = llm_okuma is not None and not (yeni_soz or yeni_musteri)
    if llm_yolu:
        # İE-42, Lokman 17 Kasım 2026 ("LLM okusun, kod karar versin"): çatıdan başka istek LLM'in okumasından; LLM'in bu mesajda okuduğu
        # pencere ve çatı dışı değişiklik de istektir (sessiz düşmez); yarım pano komutu koddan
        ek = llm_okuma["ek_istek"] or bool(t.pencereler) or any(v.tur != "cati_degistir" for v in t.varyantlar) or any(YPO.oku(metin))
        k.cati_ek = ek
    if t.niyet in ("diger", "yeni_talep") and ek and not baska and not baska_llm and not yeni_soz and not yeni_musteri:
        # hakem tur 2, O5: "diğer" ya da "yeni talep" okunan istek ve bilgi (başka ev, başka müşteri, iptal ve açık yeni talep sözü yok)
        # planın değişikliğidir; yalnız müşteri bilgisi konuşmayı sıfırlamaz. Talebin kendisi değiştiyse aşağıda yeni talep olur.
        t = t.model_copy(update={"niyet": "revizyon"})
    if ek:
        # çatı sözü kararsızsa "Hangi çatı olsun?" sorulur; aynı mesajın öteki isteği bu soruyla uygulanmaz, bayiye yazılır (sessiz düşmez)
        k.cati_sorusu_notu = "Mesajınızdaki öteki isteği uygulamadım. Önce çatıyı seçin, sonra o isteği yeniden yazın."
    rev = int(ca.get("rev") or 1)

    def oku():
        if celik_mi:
            return _celik_cati_adimi_okumasi(k, katalog, taban, secim_metni, st,
                                             cati_istegi=bool(CO.norm(secim_metni)) and any(v.tur == "cati_degistir" for v in t.varyantlar))
        vary = [v.model_dump(mode="json") for v in t.varyantlar] if CO.norm(secim_metni) else []   # soru cümlesinin LLM okuması seçim değil
        return _prefabrik_cati_istegi(k, katalog, taban, {"varyantlar": vary}, bos_ise_yok=True)

    def izsiz_oku():                                            # okumanın izi kalmaz (durum, notlar, son metin)
        yedek, notlar = json.loads(json.dumps(k.d)), len(getattr(k, "yeni_notlar", None) or [])
        s = oku()
        k.d = yedek
        if isinstance(getattr(k, "yeni_notlar", None), list):
            del k.yeni_notlar[notlar:]
        return s

    if not yeni_soz and not baska:
        degisen = _cati_adiminda_talep_degisti(k, t, secim_metni, taban)
        if degisen:
            # Hakem tur 1 bulgu 9, tur 2 O1, tur 3 (İE-25 kuralı: çatı seti açıkken m², dış ölçü, oda, kat ya da yapı türü değişikliği sessizce
            # düşmez): istek bu evin planı değil, başka bir ev ister. Talep değişikliği çatı seçiminden önce gelir (onay ve soru sözüyle de):
            # set kapanır, talep yeni talep olarak okunur; r01 onayının geçersiz kaldığı ve aynı mesajın çatı seçiminin kaydedilmediği yazılır.
            s = izsiz_oku()
            k.d["son_metin"] = son_metin0
            on = f"Talebiniz değişti; bu değişiklik r{rev:02d} onayınızı geçersiz kıldı. "
            if isinstance(s, str) and s:
                a = katalog.aday(s)
                on += f"Çatı seçiminizi ({SC.gosterim(a) if a else s}) kaydetmedim. "
            elif isinstance(s, Karar):
                on += "Çatı isteğinizi uygulamadım. "
            k.cati_on_not = on + "Önce yeni plan seçilir. "
            _cati_adimini_kapat(k, st, f"talep bilgisi değişti ({', '.join(degisen)})")
            k.d.pop("cati_onayi_dustu", None)
            k.not_dus("kural", "onaydan sonraki çatı setinde talep bilgisi değişti: yeni talep olarak okundu"
                      + (" (başka müşteri)" if yeni_musteri else ""))
            return _cati_adimi_yeni_talep(k, t, taban, degisen, yeni_musteri), None

    kararsiz, hedefler, ad_kumeleri = (False, set(), []) if (yeni_soz or baska or yeni_musteri or llm_yolu) else \
        _cati_atiflari(metin, katalog, taban, st)              # yeni talep, başka ev ya da müşteri: çatı sözü okunmaz
    yedek, notlar = json.loads(json.dumps(k.d)), len(getattr(k, "yeni_notlar", None) or [])

    def geri_al():                                             # okumanın izi kalmaz
        k.d = yedek
        if isinstance(getattr(k, "yeni_notlar", None), list):
            del k.yeni_notlar[notlar:]
        k.d["son_metin"] = son_metin0

    if llm_yolu:
        # İE-42 (17 Kasım 2026): seçimi LLM'in okuması verir (`cati_cevabi`); kararsız okuma sorulur. Mesajda açıkça yazılı set kodu
        # LLM'in seçtiğinden başkaysa da sorulur (tahmin yok, K21).
        secim = llm_okuma["kod"]
        set_kodlari = {str(a.get("kod")).upper() for a in st.get("adaylar") or []}
        yazili = {c for c in _secim_kodlari(secim_metni, katalog) if c in set_kodlari}
        acik = bool(secim)
        celiski = llm_okuma["durum"] == "kararsiz" or bool(acik and yazili - {secim.upper()})
        k.not_dus("kural", f"çatı setinde LLM okuması: {llm_okuma['durum']}" + (f" {secim}" if secim else ""))
    else:
        secim = oku()
        acik = isinstance(secim, str) and bool(secim)
    if llm_yolu:
        pass
    elif acik:
        # hakem tur 5 (Y1, Y3): mesajın öteki çatı sözü seçimle çelişiyor ("1 olsun, kırmayı alın", "1 olsun, K ile devam edelim",
        # "1 olsun, mevcut çatıdan farklı olsun"): seçim yok, "Hangi çatı olsun?"
        celiski = kararsiz or bool(hedefler - {secim.upper()}) or any(secim.upper() not in a for a in ad_kumeleri)
    else:                                                      # okunamayan çatı sözü ("teklifte 2 de olsun") sessizce düşmez
        celiski = not isinstance(secim, Karar) and t.niyet != "soru" and (kararsiz or bool(hedefler) or bool(ad_kumeleri))
    if celiski:
        geri_al()
        k.not_dus("kural", "onaydan sonraki çatı setinde çatı sözü seçimle çelişiyor ya da okunamadı: soru")
        return t, _cati_sorusu(k, st)
    if onay_soru:
        if not acik:                                           # açık çatı seçimi yok: okumanın izi kalmaz
            geri_al()
            if t.niyet == "onay":
                k.not_dus("kural", "çatı seti açıkken onay: plan zaten onaylandı, çatı bekleniyor")
                return t, _cati_sorusu(k, st)
            return t, None
        k.not_dus("kural", f"çatı seti açıkken {'onay' if t.niyet == 'onay' else 'soru'} sözüyle çatı seçimi: {secim}")
    if isinstance(secim, Karar):
        return t, secim
    if not secim:
        k.d["son_metin"] = son_metin0
        if _cati_adiminda_istek_yok(k, t, metin, secim_metni):
            k.not_dus("kural", "onaydan sonraki çatı setinde seçim ve istek yok: soru")
            return t, _cati_sorusu(k, st)
        _cati_adimini_kapat(k, st, "çatı seçimi yerine başka istek")
        if yeni_musteri:                                       # hakem tur 4, B7: eski müşterinin özel isteği ve bina özelliği (LLM'in
            ts0 = k.d.get("taslak") or {}                      # bağlamdan yinelemesi) başka müşterinin talebine taşınmaz
            eski_bo = ts0.get("bina_ozellikleri") or {}
            t = t.model_copy(update={
                "ozel_istekler": [x for x in t.ozel_istekler if x not in (ts0.get("ozel_istekler") or [])],
                "bina_ozellikleri": {a: v for a, v in (t.bina_ozellikleri or {}).items() if eski_bo.get(a) != v}})
        if not (baska or yeni_soz or yeni_musteri):
            # hakem tur 3: talep bayinin sözünde değişmedi (yukarıda okundu); LLM'in m², oda, ölçü, kat ve yapı okuması ("salon 25 m2" →
            # evin alanı 25) ya da bağlamdan yinelemesi taslağa yazılmaz; tur 4: sözde olmayan pencere okuması da
            t = t.model_copy(update={"alan_m2": None, "oda_programi": None, "dis_olcu": None, "kat_sayisi": None, "yapi_turu": None,
                                     **_sozdeki_pencere_alanlari(t, icerik)})
        return t, None
    secim = str(secim)
    a0 = katalog.aday(secim)
    gosterim = SC.gosterim(a0) if a0 else secim
    if celik_mi and k.cati_numara_metni is not None:           # çelik: numara cümlesi revizyonda koda çevrilir (hakem tur 2, O7)
        k.cati_adimi_metni = f"{gosterim} olsun" + (f", {k.cati_numara_metni}" if ek and k.cati_numara_metni else "")
    else:                                                      # soru cümlesi ve onay sözü revizyona girmez (hakem tur 3)
        k.cati_adimi_metni = secim_metni if ek else f"{gosterim} olsun"
    _seti_kapat(k, secim)
    _cati_secildi(k, secim)
    k.d.pop("cati_adimi", None)
    k.cati_adimi_secimi = secim                                # `karar_ver`: istek geri çevrilir ya da plan değişmezse çatı seçimi düşmez
    if secim.upper() == str(ca.get("plan_kod") or ca["kod"]).upper() and not ek:     # İE-50: set özetten yeniden açıldıysa planın bugünkü çatısı
        k.not_dus("kural", f"onaydan sonraki çatı setinde evin çatısı: {secim}; plan r{rev:02d} onaylandı")
        return t, _onay_kaydet(k, katalog, cati=secim)
    k.cati_secimi = secim
    k.cati_adi = _cati_adi(a0) if a0 else ""
    k.cati_metni = f"Çatı: {k.cati_adi} ({gosterim})." if a0 else ""
    if ek:
        k.d["cati_onayi_dustu"] = rev                          # çatıyla birlikte plan da değişiyor: onay düşer (yalnız çatı değişirse
                                                               # `_is_emri_uret`/`_celik_is_emri_uret` bu notu kaldırır: "Plan aynı.")
    k.not_dus("kural", f"onaydan sonraki çatı setinden seçim: {secim}" + (" (mesajda başka istek ya da bilgi de var)" if ek else ""))
    # hakem tur 3: çatı seçiminin revizyonu LLM'in talep alanlarını taşımaz (talep değişikliği yukarıda bayinin sözünden okundu); istek
    # cümlesi yoksa LLM'in bağlamdan yinelediği pencere, varyant ve özel istek de taşınmaz
    temiz = {"niyet": "revizyon", "katalog_kodu": secim, "alan_m2": None, "oda_programi": None, "dis_olcu": None, "kat_sayisi": None,
             "yapi_turu": None}
    if not ek:
        temiz.update({"pencereler": [], "varyantlar": [v for v in t.varyantlar if v.tur == "cati_degistir"], "ozel_istekler": []})
    else:                                                      # hakem tur 4, Y5: sözde olmayan pencere okuması taşınmaz
        temiz.update(_sozdeki_pencere_alanlari(t, icerik))
    return t.model_copy(update=temiz), None


def _prefabrik_cati_seti(k: Konusma, katalog: Katalog, taban: dict, ts: dict) -> Karar | None:
    """İE-37 (D-83): prefabrik ev alan setinden (ya da kodla) seçildi, çatı yazılmadı → evin çatı seti (evin kendi çatısı ve kayıtlı çatı
    seçenekleri; tek görsel, numara ve düğme; öncelik sorusu yok). Kartın görseli çatının ön ve sol görünüşü (`cati_gorsel`), adı
    `cati_adi`. Görünür seçenek yoksa (K-A10 kabul kaydı yok) None: plan evin kendi çatısıyla çizilir (bugünkü yol)."""
    uygun = [taban] + [v for v in (katalog.aday(x) for x in taban.get("varyantlar") or []) if v is not None]
    if len(uygun) < 2:
        return None
    _seti_kapat(k, taban["kod"])
    k.d["taslak"]["katalog_kodu"] = taban["kod"]
    eski = k.d.get("secenek_seti")
    if eski and eski.get("durum") == "secildi":
        k.d.setdefault("eski_setler", []).append(eski)
        k.d["eski_setler"] = k.d["eski_setler"][-5:]
    k.not_dus("kural", f"plan seçildi, çatı sonra: {taban['kod']} çatı seti (prefabrik)")
    k.d["soru_sayisi"] = max(0, int(k.d.get("soru_sayisi") or 0) - 1)   # çatı seti planın seçimiyle aynı soru (İE-25 gibi)
    sunulan = [{**a, "sunum": {**(a.get("sunum") or {}), "cati_adi": a.get("cati_adi")}, "gorsel": a.get("cati_gorsel") or a.get("gorsel")}
               for a in uygun]
    return _secenekler(k, katalog, ts, uygun=SC.cati_seti(sunulan), tur="cati_varyanti", referans=sunulan[0])


# İE-37 (geometri hakemi, üç tur): prefabrik evde bayinin çatı cümlesi. Bu köklerden birini taşıyan cümle çatı cümlesidir. Çatıyı yalnız
# seçeneğin kodu seçer ("PA-06-K olsun"); çatının adı ("kırma", "cumbalı") seçtirmez, çatı setini getirir: ek ve kuruluş ("cumbasız",
# "kırmadan farklı") okunmaz, tahmin yok (K21). Cümle yalnız seçeneklerin adı, model kodu ve bağlam sözcükleriyle kurulmamışsa (eğim,
# saçak, kaplama, renk, başka oda ya da cephe, sayı) istek seçeneklerin dışındadır: bugünkü gibi yönlendirilir (13.10 kuralı).
_CATI_KOKLERI = ("cati", "sacak", "mahya", "kiremit", "trapez", "shingle", "kalkan", "makas", "cumba", "kirma", "besik")
_CATI_ZAYIF = ("egim", "kaplama", "sandvic", "membran", "oluk", "dere", "osb")     # yalnız LLM çatı isteği okuduysa çatı sözü
_CATI_RICA = {"yapabilir", "yapabilirmiyiz", "yapabilirmisiniz", "yapabilirmisin", "yapilabilir", "miyiz", "miyim", "misiniz", "misin", "mi", "mu", "bunda", "buna", "bunun",
              "acaba", "mumkun", "mumkunmu", "olabilir", "olur", "rica", "etsek", "lutfen"}
_CATI_BAGLAM = {"olsun", "olacak", "olur", "olabilir", "olsa", "olmali", "mu", "mi", "misiniz", "musunuz", "yapin", "yapiniz", "yapalim",
                "yapilsin", "yapilabilir", "yapar", "istiyoruz", "isteriz", "istiyorum", "isterim", "istiyor", "tercih", "ediyoruz", "ediyorum",
                "edelim", "secelim", "sectik", "seciyoruz", "secin", "da", "de", "ile", "ve", "bir", "bu", "su", "o", "zaman", "ev", "evin",
                "evde", "model", "modeli", "plan", "plani", "olarak", "tipi", "tip", "seklinde", "sekli", "farkli", "baska", "ustunde",
                "ustune", "uzerinde", "uzerine", "lutfen", "tamam", "evet", "seciyorum", "sectim", "rica", "ederim", "ederiz", "olan",
                "olani", "olsun", "onu", "bunu", "ilk", "birinci", "ikinci", "ucuncu", "son", "sonuncu", "ortadaki", "sondaki",
                "gorelim", "bakalim", "olmasi", "yapilmasi", "istek", "istegi", "isteniyor", "ama", "fakat", "yap", "yapalim", "yapsin",
                "yapiyoruz", "yapacagiz", "gecelim", "gecin", "gecsin", "gecilsin", "gecis", "alalim", "alacagiz", "aliyoruz",
                "secildi", "secilsin", "secilen", "secim", "secimi", "kullanalim", "kullanilsin", "uygulayin", "uygulansin"}
_NUMARA = {"numarali", "numara", "nolu", "no", "sira", "sirada", "secenek", "secenegi"}
_SIRA_SOZU = {"ilk": "1", "birinci": "1", "ikinci": "2", "ucuncu": "3"}            # açık sette sıra sözü numaradır ("ikinci çatı olsun")
_KALSIN_BAGLAM = {"simdilik", "oldugu", "gibi", "hali", "haliyle", "mevcut", "kendi", "eski"}  # "çatı olduğu gibi kalsın"
_CATI_DISI = ("zemin", "doseme", "duvar", "rampa", "merdiven", "parke", "laminat", "seramik", "fayans")   # zayıf kökün çatı dışı öznesi
_CATI_EKLERI = {"", "i", "a", "e", "u", "si", "su", "yi", "yu", "ya", "ye", "ni", "nu", "da", "de", "ta", "te", "in", "un", "nin", "nun",
                "dan", "den", "nda", "nde", "ndan", "nden", "li", "lu", "siz", "suz", "sini", "sinin", "sina", "sinda", "ler", "lar"}


def _cati_govdesi(w: str) -> str:
    """Kart adındaki sözcüğün gövdesi ("salonda" → "salon"); gövde en az 4 harf kalır."""
    return w[:-2] if w.endswith(("da", "de")) and len(w) >= 6 else w


_DILEK_OLUMSUZ = re.compile(r"\w+m[ae]s[iu]n(?:l[ae]r)?")
_SORUN_ADI = ("sorun", "problem", "onemli", "mesele", "dert", "engel", "sikinti", "zor")   # tur 43 (önceden var): "sorun değil"


_SECIM_ARDI = {"olur", "olabilir", "yapalim", "yapariz", "yapin", "secelim", "seceriz", "secin", "gecelim", "geceriz", "alalim", "aliriz",
               "alin", "cizin", "cizelim", "isteriz", "istiyoruz", "ile", "veya", "yoksa", "mi", "mu", "numara", "numarali", "nolu",
               "devam", "dusunuruz", "bakariz", "kalsin", "kalir", "olsa", "le", "la", "tercih", "doneriz", "donelim", "yapilsin",
               "cizilsin", "gonderin", "gonderelim", "gonderirsiniz", "yollayin"} | _YUKLEM_SOZU   # tur 48 (G-O3)
_SAYILAN_HITAP = {"abi", "abla", "hoca", "kardes", "reis", "usta", "aga", "amca", "dayi", "haci", "kanka", "sef", "patron"}
_EKIPMAN = ("vinc", "iskele", "forklift", "makine", "platform", "merdiven", "eleman", "isci", "ekip", "arac", "kamyon", "adam", "personel",
            "usta", "sepet", "caraskal")


def _secilen_rakamlar(metin: str) -> set[str]:
    """Mesajda "N olsun" diye seçilen rakamlar (tur 50, G-O3)."""
    ws = CO.norm(metin or "").split()
    return {a for a, b in zip(ws, ws[1:]) if a.isdigit() and b in _YUKLEM_SOZU}


def _secim_bicimli(kalan: list[str], q: int, ayni: set[str] | tuple = ()) -> bool:
    """"olmasa"dan sonraki rakam, harf ya da çatı sözü öteki seçim mi (tur 47, O3): ardı boş, yüklem ("1 olsun", "kırmaya geçeriz", "1 de
    olur") ya da çatı sözü. "vinç olmasa 2 adam yeter", "çatıyı elle kurarız", "çatı 2 günde biter" başka şeyin sözüdür."""
    r = q + 1
    if r < len(kalan) and kalan[r] and kalan[r] in _CATI_EKLERI and (kalan[q][:1].isdigit() or len(kalan[q]) == 1):
        r += 1                                                 # "1'e", "K'yı"
    h = r
    while r < len(kalan) and kalan[r] in _HITAP_SOZU:
        r += 1                                                 # tur 48 (G-O3): "stok olmasa 1 hocam / 1 abi"
    if h < r < len(kalan) and all(w in _SAYILAN_HITAP for w in kalan[h:r]) \
            and any(w.startswith(_EKIPMAN) for w in kalan[max(0, q - 4):q]) and (kalan[r].startswith("cati") or kalan[q] in ayni):
        return False                                           # tur 49 (G-O3): "vinç olmasa 2 abi yollayın / 2 hoca gönderin" kişidir;
                                                               # tur 50 (G-O3): yalnız "çatıya çıkar" ya da rakam seçilenin rakamıysa
                                                               # ("2 olsun, …"); "vinç olmasa 1 abi o zaman / gönderin / olur" iki okumalı
    nx = kalan[r] if r < len(kalan) else ""
    if nx in ("de", "da"):
        nx2 = kalan[r + 1] if r + 1 < len(kalan) else ""
        return not nx2 or nx2 in _SECIM_ARDI or nx2 in _HITAP_SOZU
    return not nx or nx in _SECIM_ARDI or nx.startswith(("cati", "numara")) or nx in _GORUS_DEGERI \
        or (nx == "o" and kalan[r + 1:r + 2] == ["zaman"])     # tur 48 (G-O3): "1 iyi olur", "1 numarayı alırız", "1 o zaman"


def _olumsuz_soz(kalan: list[str], i: int, ayni: set[str] | tuple = ()) -> bool:
    """`kalan[i]` seçimi reddeden olumsuz söz mü: bekleme ve erteleme olumsuzu ("bekletmeyin", "ertelemeyelim"), bekleme adının olumsuzu
    ("beklemek istemiyoruz") ve sorunun olumsuzu ("sorun değil", "fiyat farkı önemli değil"; tur 43, önceden var) değil."""
    w = kalan[i]
    if re.fullmatch(r"olmasa(?:da)?|olmasaydi", w):
        j = i
        while j and kalan[j - 1] in _HITAP_SOZU | {"ama", "yani", "ve", "de", "da", "merhaba", "selam", "selamlar", "eger", "sayet",
                                                    "belki", "hani"}:
            j -= 1                                             # "Abi PA-06-K olmasa da" (kod ayrıldı): önündeki hitap özne değil
        o = kalan[j - 1] if j else ""
        return not o or o[:1].isdigit() or len(o) == 1 or o.startswith(("cati",) + _CATI_AD_KOKU) \
            or o in ("bu", "o", "su", "digeri", "oburu", "otekisi", "ikinci", "birinci", "ucuncu") \
            or any(((x[:1].isdigit() and not _birimli(kalan, i + 1 + n)) or (len(x) == 1 and x.isalpha() and x not in "aeiou")
                    or x.startswith(("cati", "besig", "digeri", "digerl", "oburu", "otekin", "otekis", "birinci", "ikinci", "ucuncu")
                                    + _CATI_AD_KOKU)                # tur 49 (önceden var): "stok olmasa birinciyi alırız"
                    or x in _OTEKI_SOZU - {"o", "bu", "su"} or x in ("ikinci", "ucuncu", "diger"))
                   and _secim_bicimli(kalan, i + 1 + n, ayni) for n, x in enumerate(kalan[i + 1:]))
                                                               # tur 44 (Y2, önceden var): "PA-06-K olmasa da olur / sorun değil" reddir;
                                                               # tur 45 (O4): "vinç olmasa daha iyi", "mutfak penceresi olmasa da olur"
                                                               # başka şeyin sözüdür; tur 46 (G3): ardında çatı varsa ("eğer / stok
                                                               # olmasa 1") koşulludur
    return bool(CO._OLUMSUZ_FIIL_T.fullmatch(w)) and not _BEKLEME_OLUMSUZ.fullmatch(w) and not _ERTELEME_OLUMSUZ.fullmatch(w) \
        and not _bekleme_adinin_olumsuzu(kalan, i) \
        and not (w in ("degil", "degildir") and kalan[i + 1:i + 2] not in (["mi"], ["mu"]) and i
                 and (kalan[i - 1] in _SORUN_ADI or (kalan[i - 1] == "hic" and kalan[i - 2:i - 1] and kalan[i - 2] in _SORUN_ADI)))
_EDILGEN_DILEK = re.compile(r"\w+(?:[iu]l|[iu]n)m[ae]s[iu]n(?:l[ae]r)?")
_DUA_ACILIS = ("allah", "rabbim", "allahim", "mevlam", "rabbimiz")
_DUA_ONU = ("insallah", "ama", "fakat", "yani")


def _sorun_oznesi(z: str) -> bool:
    """"sorun / önemli değil"in çatı dışı öznesi mi (tur 45, O2): tutar, fark, süre, iş ya da konu adı ("PA-06-K'nın fiyatı", "5 bin
    fark", "1 hafta gecikme"); "bizim için", "o kadar" değil."""
    return z[:1].isdigit() or z in ("tl", "bin", "lira", "milyon") or _konu_adi(z) \
        or z.startswith(_FIYAT_KOKU + ("fark", "renk", "reng", "sure", "gecik", "teslim", "tarih", "para", "odeme", "montaj", "nakliye",
                                       "maliyet", "masraf", "ucret", "bedel", "tutar", "pahali", "ucuz", "agirlik", "bakim"))
_SECIM_ADI = {"tipi", "modeli", "sekli", "turu", "cesidi", "secimi", "secenegi", "tercihi"}
_SECIM_ADI_YALIN = {"tip", "model", "sekil", "tur", "secim", "secenek", "tercih"}   # tur 46 (önceden var): "2 olsun, model önemli değil"
_OZNE_SINIRI = {"ama", "fakat", "ancak", "lakin", "gerisi", "gerisini", "gerikalan", "kalani", "kalanlar", "digeri", "digerleri", "oburu",
                "otekisi", "obur", "oteki", "baska", "bunun", "onun", "ki"}
_CATI_ISI = ("ekstra", "iscil", "ugras", "butce", "emek", "emeg", "zaman", "vinc", "yuksekl", "yuk", "fire", "egim", "mahya", "malzeme",
             "masraf", "kesim", "kullanim", "zahmet", "iskele", "maliyet", "isci",   # tur 48 (G-O1): "kırma için ekstra iş / işçilik"
             "vakit", "vakt", "mesai", "kamyon", "kiremi", "ruzgar", "izolasyon", "yalitim", "tadilat", "kiris", "detay")
_CATI_ISI_SOZU = {"is", "isi", "ek", "kar", "kari", "yol", "yolu", "gun", "hafta"}   # tur 49 (G-O1): "kırma için vakit / bir hafta /
                                                               # kamyon / yol", "kırmada kar / rüzgar / izolasyon"
_CATI_NITELIGI = ("egim", "yuksekl", "izolasyon", "yalitim", "kiremi", "aras", "usta", "reng", "renk", "agirl", "maliyet", "masraf",
                  "fiyat", "fark", "olcu", "acis", "sac", "olug", "mahya", "malzeme", "kaplama", "panel", "profil", "yuk", "alan", "boy",
                  "iscil", "montaj", "nakliye", "bakim", "sure", "tutar", "bedel", "ucret", "kesim", "fire", "omega", "makas", "dere",
                  "detay", "kiris", "kenar")                   # tur 49 (G-O1): "çatı detayı / kirişi / kenarı"
                                                               # tur 48 (G-O1): "çatı eğimi / yüksekliği / arası"; "çatı tarzı" değil
_OZNE_ARASI = {"bizim", "benim", "sizin", "bence", "bizce", "icin", "o", "kadar", "pek", "cok", "hic", "de", "da", "daha", "artik", "zaten",
               "simdilik", "aslinda", "acikcasi", "gercekten", "yani", "su", "an", "biraz", "fazla", "hicbir", "sekilde", "musteri",
               "musterimiz", "musteriye", "musterimize", "musteri", "hocam", "abi", "bu", "konuda"}
_IYELIK_DISI = {"simdi", "belki", "gibi", "sanki", "iyi", "yani", "hani", "dahi", "tabi", "tabii", "hepsi", "ikisi", "biri", "digeri", "geri",
                "dogru", "cogu", "kimi", "asla", "olup", "isi", "meselesi", "konusu", "kismi", "tarafi", "olayi", "durumu", "hususu",
                "mevzusu", "hikayesi", "fasli"}                 # "kırma işi / meselesi önemli değil" çatının kendisidir


def _cati_ozne_degil(kalan: list[str], m: int, j: int, tum_ad: set[str]) -> bool:
    """Çatı sözü (`kalan[m]`) "sorun / önemli değil"in öznesi değil mi (tur 47, O1): ardında çatı için yapılan iş ("kırma için ekstra iş",
    "kırmada işçilik", "çatıda kar yükü") ya da çatının niteliği ("çatı eğimi", "çatı arası") özne olarak durur. "kırma o kadar / bizim
    için / müşteri için önemli değil", "kırma için önemli değil", "kırma olması önemli değil" çatınındır."""
    o, ara = kalan[m], kalan[m + 1:j]
    if not ara:
        return False
    ek = o[4:] if o.startswith("cati") else next((o[len(g):] for g in tum_ad if o.startswith(g) and o[len(g):] in _CATI_EKLERI), None)
    if ek is None:
        return False
    if ara[0] == "icin" or ek in ("da", "de", "ta", "te", "nda", "nde", "ya", "ye", "a", "e", "sina", "sinda"):
        geri = ara[1:] if ara[0] == "icin" else ara
        return any(w not in _OZNE_ARASI and not _kisi_sozu(w) and (w in _CATI_ISI_SOZU or w.startswith(_CATI_ISI) or _sorun_oznesi(w))
                   and not (w.startswith("zaman") and n and geri[n - 1] in ("o", "su", "bu", "ayni", "her", "bir"))
                   and not (w.startswith("yuksek") and not w.startswith("yuksekl"))   # tur 49 (önceden var): "kırma için o zaman /
                   for n, w in enumerate(geri))                # yüksek ihtimalle önemli değil" dolgudur                              # "kırma için ekstra iş", "çatıda kar yükü"; tur 48 (G-O1): yalnız bilinen
                                                               # iş, tutar ya da konu; "kırma için valla / bana göre / Ali bey için" değil
    x = ara[0]
    return ek in ("", "si", "su") and x not in _OZNE_ARASI and x not in _IYELIK_DISI and not _kisi_sozu(x) \
        and bool(re.fullmatch(r"\w{2,}(?:s[iu]|[^aeiou\d][iu])", x)) and x.startswith(_CATI_NITELIGI) \
        and not re.fullmatch(r"\w+k[iu]|(?:ol|yap|kon|kur|ciz|sec|kal)\w*m[ae]s[iu]", x)   # "çatı eğimi / arası / yüksekliği";
                                                               # tur 48 (G-O1): "çatı tarzı / stili / biçimi / formu" çatının kendisidir


def _catiyi_anan_sorun_degil(kalan: list[str], kod_sozu, harfler, tum_ad: set[str]) -> bool:
    """Çatıyı anan "sorun / önemli değil" mi (tur 44, Y2): "PA-06-K önemli değil", "bizim için PA-06-K önemli değil", "2 olsun, kırma
    önemli değil" seçimin reddi ya da iki okumadır, sorulur. Son yüklemden ("olsun") sonra çatı sözü yoksa ("2 olsun, fiyat sorun
    değil", "1 olsun, sorun değil") değil."""
    for i, w in enumerate(kalan):
        if w in ("degil", "degildir") and i and (kalan[i - 1] in _SORUN_ADI
                                                 or (kalan[i - 1] == "hic" and kalan[i - 2:i - 1] and kalan[i - 2] in _SORUN_ADI)):
            bas = max([k + 1 for k in range(i) if kalan[k] in _YUKLEM_SOZU] + [0])
            j = i - 2 if kalan[i - 1] == "hic" else i - 1
            while j - 1 >= bas and kalan[j - 1] in ("de", "da", "pek", "cok", "hic"):
                j -= 1
            if kod_sozu and bas == 0 and not any(_sorun_oznesi(z) for z in kalan[bas:j]):
                return True                                    # tur 45 (O2): yalnız sözün öznesi ("5 bin fark", "kırmanın farkı",
            for m in range(j - 1, bas - 1, -1):                 # "1 hafta gecikme", "PA-06-K'nın fiyatı" değil)
                o = kalan[m]
                oo = kalan[m - 1] if m - 1 >= bas else ""
                if m + 1 < j and re.fullmatch(r"\w+n[iu]n", o) and kalan[m + 1] not in _SECIM_ADI \
                        and not kalan[m + 1].startswith("kendi") \
                        and not (re.fullmatch(r"(?:ol|yapil|konul|kurul|cizil|secil)\w*", kalan[m + 1])
                                 and ((o.startswith("cati") and o != "catisiz") or _cati_adi_mi(o, tum_ad))):
                    break                                      # "kırmanın maliyeti / pahalı olması": öznesi iyelikli addır
                if ((o.startswith("cati") and o != "catisiz") or _cati_adi_mi(o, tum_ad)) and _cati_ozne_degil(kalan, m, j, tum_ad):
                    break                                      # tur 47 (O1): "kırma için ekstra iş", "çatı eğimi önemli değil"
                if (o[:1].isdigit() and m == j - 1) or o in harfler \
                        or (o.startswith("cati") and o != "catisiz") or _cati_adi_mi(o, tum_ad) \
                        or ((o in _SECIM_ADI or o in _SECIM_ADI_YALIN)
                            and not (oo and (_konu_adi(oo) or _yer_koku(oo)
                                             or (re.fullmatch(r"\w+(?:n[iu]n|[^aeiou\d][iu]n)", oo)
                                                 and oo not in ("icin", "bugun", "butun", "sizin", "bizim")))
                                     and not oo.startswith("cati") and not _cati_adi_mi(oo, tum_ad))):
                    return True                                # "çatı tipi önemli değil" seçimin kendisidir; tur 47 (O1): "evin şekli" değil
                if _sorun_oznesi(o) or o in _OZNE_SINIRI or o in _GORUS_DEGERI or o in _YUKLEM_SOZU \
                        or (re.fullmatch(r"\w{2,}(?:mek|mak|mesi|masi|me|ma)", o)   # "kırma için bekleme sorun değil"
                            and not re.fullmatch(r"(?:ol|yapil|konul|kurul|cizil|secil)\w*m[ae]s[iu]", o)):
                    break                                      # tur 46 (G1): "kırma o kadar / bizim için önemli değil" çatınındır;
                                                               # özneyle "değil" arasındaki söz atlanır, konu adı ya da "gerisi" keser
    return False


def _dua_sozu(kalan: list[str], harfler, tum_ad: set[str]) -> bool:
    """Parça "Allah" ile başlayan dilek mi (tur 40, tur 42 O1, tur 43 G2): her olumsuz fiili etken dilek fiilidir ("utandırmasın",
    "mahcup etmesin", "kimseyi çatısız bırakmasın", "sizi de bizi de mahcup etmesin") ve önünde rakam, etiket, çatı sözü ya da adı yoktur.
    "Allah aşkına … olmasın / çizmeyin", "Allah korusun 3 olmasın", "Allah korusun kırma yapılmasın" seçimin reddidir. Önünde hitap,
    "inşallah" ya da "ama" olabilir; "Rabbim", "Allahım" da açar (tur 43, önceden var: "abi Allah utandırmasın", "Rabbim utandırmasın")."""
    b = 0
    while b < len(kalan) - 1 and (kalan[b] in _HITAP_SOZU or kalan[b] in _DUA_ONU):
        b += 1
    if kalan[b:b + 1] == [] or kalan[b] not in _DUA_ACILIS or kalan[b + 1:b + 2] == ["askina"]:
        return False
    for i, w in enumerate(kalan):
        if not _olumsuz_soz(kalan, i):
            continue
        if i < b or not _DILEK_OLUMSUZ.fullmatch(w) or w.startswith("ol") or _EDILGEN_DILEK.fullmatch(w) \
                or any(z[:1].isdigit() or z in harfler or (z.startswith("cati") and z != "catisiz") or _cati_adi_mi(z, tum_ad)
                       for z in kalan[b + 1:i]):
            return False
    return True


def _cati_adi_mi(w: str, adlar: set[str]) -> bool:
    """Sözcük bir seçeneğin adının gövdesi, yalın ya da bilinen bir ekle ("salonun", "cumbalı", "kırmadan")."""
    return any(w.startswith(g) and w[len(g):] in _CATI_EKLERI for g in adlar)


def _unlu_etiket(sozler: list[str], j: int) -> bool:
    """Koddan sonraki ünlü harf etiket mi (tur 46, Y3): ardında ek ("PA-06-A'yı"), "olsun" ya da mesajın sonu varsa etikettir ("PA-06 A
    olsun", "PA-06-E olsun"); "PA-06'ya onay" ektir."""
    if j >= len(sozler) or sozler[j] not in ("a", "e", "i", "u"):
        return False                                           # "PA-06 o olsun": "o" zamirdir
    n = sozler[j + 1] if j + 1 < len(sozler) else ""
    return not n or (n in _CATI_EKLERI and len(n) >= 2) or n in ("olsun", "olsn", "olacak", "olur", "istiyoruz", "istiyorum", "sectik",
                                                                 "secildi", "secelim", "secin", "secilsin", "yapalim", "yapin")


def _kodlari_ayir(sozler: list[str], adlar: dict) -> tuple[list[str], set[str]]:
    """Cümleden model kodlarını çıkarır ("pa 06 k", "pa06k", kesme ekiyle "pa 06 k yi"): kalan sözler ve yazılı kodlar. Harf yalnız
    seçeneğin kodu olunca koda katılır ("PA-06 e" evin kodu)."""
    i, kalan, yazili = 0, [], set()
    while i < len(sozler):
        w = sozler[i]
        if re.fullmatch(r"pa\d{2}[a-z]?", w):
            harf = sozler[i + 1] if len(w) == 4 and i + 1 < len(sozler) and len(sozler[i + 1]) == 1 else ""
            harf = harf if harf and (_unlu_etiket(sozler, i + 1) or (harf not in "aeiou" and w.upper() not in adlar)) \
                and f"{w.upper()}{harf.upper()}" not in adlar else ""
            yazili.add(w.upper() + harf.upper()); i += 2 if harf else 1   # tur 45: "pa08-c" başka evin kodu
        elif w == "pa" and i + 1 < len(sozler) and re.fullmatch(r"\d{2}", sozler[i + 1]):
            harf = sozler[i + 2] if i + 2 < len(sozler) and len(sozler[i + 2]) == 1 else ""
            harf = harf if harf and (f"PA{sozler[i + 1]}{harf.upper()}" in adlar or _unlu_etiket(sozler, i + 2)
                                     or (harf not in "aeiou" and f"PA{sozler[i + 1]}" not in adlar)) else ""
                                                               # tur 45 (koordinatör, canlı gözlemi): başka evin kodu "PA-08-C" bu
                                                               # evin "C"si değildir; kod bilinmez, çatı kaydedilmez
            yazili.add(f"PA{sozler[i + 1]}{harf.upper()}"); i += 3 if harf else 2
        else:
            kalan.append(w); i += 1
            continue
        if i < len(sozler) and sozler[i] and sozler[i] in _CATI_EKLERI:
            i += 1                                             # kesme eki ("PA-06-K'yı")
    return kalan, yazili


_YAN_KOD_SOZU = {"gibi", "icin", "benzeri", "benzer", "tarzi", "tarzinda", "ornegi", "orneginde", "ayarinda"}   # tur 48: "kadar" değil
_GECMIS_ONU = {"gecen", "onceki", "evvelki", "gectigimiz"}
_SECENEK_ONU = {"veya", "ya", "yada", "yoksa", "ile", "mi", "mu", "belki", "ama", "fakat", "ancak", "hatta"}   # tur 48 (G-O4)
_ICIN_KARARI = re.compile(r"(?:karar|dusun|bak|isra|iste|degerlendir|tart|sec|tercih|begen|git|gid|degistir|olur|olabil|guzel|uygun|iyi"
                          r"|gonl)\w*")                     # tur 50 (G-O4): "PA-08 için karar veririz / de düşünüyoruz / de olur"
_ICIN_AYRI_IS = ("ayri", "teklif", "fiyat", "ucret", "siparis", "liste", "proje", "tutar", "maliyet")
_YAN_KIYAS_ARDI = {"de", "da", "mi", "mu", "veya", "ya", "yada", "yoksa", "bisey"}


def _yan_kod_mu(metin: str, kod: str, secilen: set[str] | tuple = (), secilen_ad: set[str] | tuple = ()) -> bool:
    """Setin dışındaki kod yalnız yan sözde mi anılmış (tur 47, O4): karşılaştırma ("PA-08'deki gibi", "PA-08-K gibi"), ayrı iş ("PA-08
    için ayrıca teklif", "Ç8801 için de soracağız") ya da geçmiş ("Geçen ay PA-08 almıştık", "müşteri PA-08'i beğenmişti"). "PA-06-C ile
    PA-08-C arasında kaldık", "PA-08-C olmazsa PA-06-C olsun" öteki seçimdir. Karşılaştırılan kodun etiketi seçilenin etiketinden başkaysa
    ("2 olsun, PA-08-C gibi": kırma ile cumba) çelişkidir, sorulur. Tur 48 (G-O4): önünde seçenek ya da kararsızlık sözü ("veya", "ya
    da", "belki", "ama"), ardında "de / mi / olabilir", "bir şey" ya da seçilenin adı olmayan çatı adı ("PA-06-K olsun, PA-08 gibi
    cumbalı"; "PA-08 gibi kırma" değil) varsa yan söz değildir; "kadar"
    yan söz değildir; "-mIş" "ol-" değildir ("olurmuş"); "geçen / önceki" ardında geçmiş fiil ister ("önceki PA-08-C olsun" değil)."""
    hedef = CO.norm(kod).replace(" ", "").replace("-", "")
    harf = (re.fullmatch(r"(?:PA\d{2}|\D\d{4})([A-Z]?)", kod) or [None, ""])[1]
    secilen_harf = {(re.fullmatch(r"(?:PA\d{2}|\D\d{4})([A-Z]?)", c) or [None, ""])[1] for c in secilen}
    var = False
    for ham in re.split(r"[.,;:!?\n]+", metin or ""):
        t = CO.norm(ham).split()
        i = 0
        while i < len(t):
            n = next((n for n in (1, 2, 3) if "".join(t[i:i + n]) == hedef), 0)
            if not n:
                i += 1
                continue
            var = True
            onu = t[max(0, i - 3):i]
            r = i + n
            if r < len(t) and len(t[r]) == 1 and t[r].isalpha() and t[r] not in "aeiou":
                r += 1                                         # "PA-08-K"daki "PA-08" (katalog kodu) harfiyle anılır
            de = r < len(t) and t[r] in ("de", "da")
            if r < len(t) and t[r] in _CATI_EKLERI | {"deki", "daki", "teki", "taki", "dir"}:
                r += 1
            nx = t[r] if r < len(t) else ""
            if (any(w in ("veya", "yoksa", "mi", "mu") for w in onu) or (any(w in ("ya", "yada") for w in onu) and "icin" not in onu)
                or (any(w in _SECENEK_ONU - {"ile"} for w in onu) and any(_ICIN_KARARI.fullmatch(w) for w in t[r + 1:])
                    and not any(w.startswith(_ICIN_AYRI_IS) for w in t[r + 1:]))) \
                    if nx == "icin" else any(w in _SECENEK_ONU for w in onu):
                return False                                   # tur 50 (G-O4): "belki PA-08 için karar veririz", "ama PA-08 için de
                                                               # düşünüyoruz", "PA-06-K ile hatta PA-08-K gibi" öteki seçimdir ("PA-08-C
                                                               # için de olur" yan sözdür);
                                                               # tur 48 (G-O4): "PA-06-K veya / ya da / belki PA-08-K gibi", "ama
                                                               # müşteri PA-08-C'yi beğenmişti" öteki seçimdir; tur 49 (G-O4): "için"li
                                                               # ayrı iş yalnız "veya / yoksa / mı"yla ("ama / belki PA-08 için de
                                                               # teklif" yan iştir), "ile" yalnız kodun hemen önünde
            pencere = any(w in _GECMIS_ONU for w in onu)
            gecmis = not nx.startswith("ol") and (re.fullmatch(r"\w+m[iu]s(?:t[iu]\w*)?", nx)
                                                   or (pencere and re.fullmatch(r"\w+[dt][iu](?:k|g|m)\w*", nx)))
            if nx in _YAN_KOD_SOZU and not de:
                ardi = t[r + 1:r + 3]
                if nx != "icin" and (any(w in _YAN_KIYAS_ARDI or w.startswith(("olur", "olabil", "olsa")) for w in ardi)
                                     or ardi[:2] in (["bir", "sey"], ["bi", "sey"])
                                     or any(w.startswith(("besig",) + _CATI_AD_KOKU) and not _cati_adi_mi(w, set(secilen_ad))
                                            for w in t[r + 1:])):
                    return False                               # tur 48 (G-O4): "PA-08-K gibi de olabilir / mi", "PA-08 gibi cumbalı",
                                                               # "PA-08-K gibi bir şey"; "PA-08 için de olsun" yan iştir
            elif not (gecmis and (pencere or not de)):
                return False                                   # tur 48 (G-O4): "PA-08-C de olurmuş", "önceki PA-08-C olsun"; "geçen
                                                               # hafta PA-08-C de konuşmuştuk", "müşteri PA-08'i beğenmişti" geçmiştir
            if nx in ("gibi", "benzeri", "benzer", "tarzi", "tarzinda", "ornegi", "orneginde", "ayarinda") and harf \
                    and harf not in secilen_harf:
                return False                                   # "2 olsun, PA-08-C gibi": seçilen kırma, karşılaştırılan cumba
            i = r
    return var


def _okundu_mu(w: str, okunan: set[str]) -> bool:
    """LLM'in çatı isteğindeki söz bu mesajda okunan bir cümlede ya da bağlamda var (ilk 4 harfi aynı: "yapılsın" ~ "yapılması")."""
    return any(w == o or (len(w) >= 4 and len(o) >= 4 and w[:4] == o[:4] and (w.startswith(o) or o.startswith(w) or w[:5] == o[:5]))
               for o in okunan | _CATI_BAGLAM)


def _cati_sorusu(k: Konusma, st: dict) -> Karar:
    """Açık çatı setinde seçim yapılmadı: "Hangi çatı olsun?" (set açık kalır; numara, kod ya da düğme seçer)."""
    satirlar = "\n".join(f"{a.get('sira')}. {SC.gosterim(a)}" + (f" ({ad})" if (ad := (a.get("sunum") or {}).get("cati_adi")) else "")
                         for a in st.get("adaylar") or [])
    notu = getattr(k, "cati_sorusu_notu", "")
    return _soru(k, "secenek", f"Hangi çatı olsun?\n\n{satirlar}\n\nNumarasını ya da kodunu yazın." + (f"\n\n{notu}" if notu else ""))


def _prefabrik_cati_istegi(k: Konusma, katalog: Katalog, aday: dict, ts: dict, bos_ise_yok: bool = False) -> str | Karar | None:
    """İE-37 (geometri hakemi, 12 Kasım 2026; sekiz tur): çatı seçenekli prefabrik evde bayinin bu mesajı cümle cümle okunur (K18).
    - Çatıyı yalnız kod seçer: seçeneğin kodu ("PA-06-K olsun"), açık çatı setinde evin kodu ya da etiket harfi ("çatı K olsun"), düğme,
      numara. Tek kod, olumsuz söz yok ve aynı mesajdaki çatı adları o seçeneğin adıysa kod döner; kod ile çelişen ad ("PA-06-K olsun,
      cumbalı olsun"), iki kod ya da olumsuz söz kararsızlıktır: çatı seti (set açıksa soru). Tahmin yok (K21).
    - Çatının adı ("kırma", "salonun üstünde cumba"; bilinen eklerle) seçim yapmaz, çatı setini getirir; ek ve kuruluş okunmaz.
    - Seçeneklerin dışında bir şey isteyen çatı cümlesi (eğim, saçak, kaplama, renk, başka oda ya da cephe, sayı) ve önceki mesajdan kalan
      çatı isteği (LLM `cati_degistir`, bu mesajda çatı cümlesi yok) bugünkü gibi yönlendirilir; mesaj isteği ve seçilebilecek çatıları yazar
      (13.10 kuralı: istek sessizce düşmez).
    - Çatı seti açıkken seçim yoksa plan evin çatısıyla çizilmez: "Hangi çatı olsun?" (aynı mesajdaki pencere isteği taslakta bekler).
    Çatı içeriği yoksa ve set açık değilse ya da evin görünür seçeneği yoksa None: bugünkü yol. İE-42: `bos_ise_yok` (onaydan sonraki
    çatı seti) set açıkken de çatı içeriği olmayan mesajda None döner (mesaj planın değişikliğidir, set kapanır)."""
    taban = katalog.aday(Katalog.taban_kod(aday.get("kod")))
    if taban is None or not taban.get("varyantlar"):
        return None
    uygun = [taban] + [v for v in (katalog.aday(x) for x in taban["varyantlar"]) if v is not None]
    if len(uygun) < 2:
        return None
    st = k.d.get("secenek_seti") or {}
    set_acik = st.get("durum") == "acik" and st.get("tur") == "cati_varyanti"
    istekler = [v for v in ts.get("varyantlar") or [] if v.get("tur") == "cati_degistir"]
    metin = k.d.get("son_metin") or ""
    adlar: dict[str, set[str]] = {}                       # seçeneğin adı: çatı tipinin ve kart adının gövdeleri
    for a in uygun:
        yol = katalog.sablon_yolu(a["kod"])
        tip = str(((json.loads(yol.read_text(encoding="utf-8")) if yol else {}).get("cati") or {}).get("tip") or "")
        adlar[a["kod"]] = {_cati_govdesi(w) for w in CO.norm(tip.replace("_", " ") + " " + str(a.get("cati_adi") or "")).split() if len(w) >= 4}
    tum_ad = set().union(*adlar.values())
    harfler = {c[len(taban["kod"]):].lower(): c for c in adlar if c != taban["kod"]}       # etiket harfi: k → PA06K
    if set_acik and not bos_ise_yok:
        # İE-42 (Lokman, kart 20 Kasım 2026 08:04:29 "Evet, LLM okusun"): onaydan önceki açık sette de seçimi LLM'in okuması verir
        # ("cumbalı olanı istiyorum" → 2). Yalnız açık seçim okunur: ek istek, iptal, yeni talep ya da mesajda yazılı başka set kodu
        # varsa ve kararsız ya da seçimsiz okumada bugünkü kural yolu (tahmin yok, K21).
        llm = CC.okuma(getattr(k, "cati_cevabi_llm", None), st)
        if llm is not None and llm["durum"] == "secti" and llm["kod"] in adlar and not llm["ek_istek"] \
                and not (_iptal_sozu(metin) or _acik_yeni_talep(metin)) \
                and not ({c for c in _secim_kodlari(metin, katalog) if c in adlar} - {llm["kod"]}):
            secilen = llm["kod"]
            ts["varyantlar"] = [v for v in ts.get("varyantlar") or [] if v.get("tur") != "cati_degistir"]
            _seti_kapat(k, secilen)
            _cati_secildi(k, secilen)
            k.not_dus("kural", f"onaydan önceki çatı setinde LLM okuması: {secilen}")
            return secilen
    olumsuz, uygulanamaz, cati_cumlesi, kodlar, ad_sozleri, yazili = False, [], False, set(), [], set()
    kalsin_adlari, okunan = [], set()                          # "cumba kalsın" adları yalnız kodla çelişki için; okunan: LLM isteğinin kıyası
    son_sira = str(max([int(a.get("sira") or 0) for a in st.get("adaylar") or []] or [0]))
    for ham in re.split(r"[.,;:!?\n]+", metin):
        kalan, kod_sozu = _kodlari_ayir(CO.norm(ham).split(), adlar)   # seçimi `_secim_kodlari` da okur
        yazili |= kod_sozu
        dua = not kod_sozu and _dua_sozu(kalan, harfler, tum_ad)
                                                               # tur 41 (Y1): "Allah aşkına PA-06-K olmasın" seçimin reddidir; tur 42
                                                               # (O1): "Allah utandırmasın çatı da güzel olmuş" dilektir
        olumsuz = olumsuz or (not dua                          # tur 40 (önceden var): "Allah utandırmasın" dilektir
                              and any(_olumsuz_soz(kalan, i, _secilen_rakamlar(metin)) for i in range(len(kalan)))) \
            or (kod_sozu and any(re.fullmatch(r"olmasa(?:da)?|olmasaydi", w) for w in kalan)) \
            or _catiyi_anan_sorun_degil(kalan, kod_sozu, harfler, tum_ad)   # tur 44 (Y2): "PA-06-K önemli değil"   # "ertelemeyelim" ivediliktir; tur 41:
                                                               # "beklemek istemiyoruz"; tur 43: "sorun değil"
                                                               # İE-42 (hakem tur 39, önceden var): "2 olsun, bekletmeyin" kararsız değil
        etiket = [w for w in kalan if w in harfler]
        baska_yok = not (bos_ise_yok and any(w in _BASKA_SOZU for w in kalan))   # İE-42 (hakem tur 5): "farklı K olsun" seçim değil
        if bos_ise_yok and _eksiltili(ham):
            baska_yok = False                                  # İE-42 (hakem tur 8, Y1): "2 de", "ikinciye de" seçim değil
        # İE-42 (hakem tur 5, D1): onaydan sonraki sette devam ve alma sözü de etiket cümlesidir ("K ile devam edelim", "K'yı alın")
        if etiket and baska_yok and all(w in harfler or w in _CATI_BAGLAM or w.startswith("cati")
                                        or (bos_ise_yok and (w in _SECIM_NEZAKET or w in _CATI_EKLERI)) for w in kalan):
            kodlar |= {harfler[w] for w in etiket}             # "çatı K olsun", "K olsun": set mesajının etiketi
            okunan |= set(kalan)
            continue
        sira = {**_SIRA_SOZU, "son": son_sira, "sonuncu": son_sira}
        # İE-42 (hakem tur 4, D-D): onaydan sonraki sette (`bos_ise_yok`) ekli sıra sözü ve hitap, teşekkür sözü de numara cümlesidir
        sira_kok = (lambda w: _sira_kok(w, sira)) if bos_ise_yok else (lambda w: w if w in sira else None)
        if set_acik:
            kalan = _sira_baglami(kalan, sira)                 # İE-42 (hakem tur 8, Y3): "son haliyle", "son olarak" çatı numarası değil
        sayi = [w for w in kalan if w.isdigit()] + [sira[sira_kok(w)] for w in kalan if sira_kok(w)]
        if set_acik and baska_yok and len(sayi) == 1 and all(w.isdigit() or sira_kok(w) or w in _CATI_BAGLAM or w.startswith("cati")
                                                             or w in _NUMARA or (bos_ise_yok and _nezaket(w)) for w in kalan):
            kodlar |= {a["kod"] for a in st.get("adaylar") or [] if str(a.get("sira")) == sayi[0]}   # "2 numaralı", "ikinci çatı olsun"
            okunan |= set(kalan) | set(sayi)
            continue
        if bos_ise_yok and set_acik and _kendi_catisi_cumlesi(kalan):
            kodlar.add(taban["kod"])                           # İE-42 (hakem tur 4): "evin kendi çatısı olsun", "olduğu gibi kalsın"
            okunan |= set(kalan)
            continue
        if any(CO._KALSIN_T.fullmatch(w) or w == "ayni" for w in kalan) and all(
                CO._KALSIN_T.fullmatch(w) or w == "ayni" or w in _KALSIN_BAGLAM or w in _CATI_BAGLAM or w.startswith("cati")
                or _cati_adi_mi(w, tum_ad) for w in kalan):
            kalsin_adlari += [w for w in kalan if _cati_adi_mi(w, tum_ad)]   # "PA-06-K olsun, cumba kalsın": kodla çelişir (hakem yedinci tur)
            okunan |= set(kalan)
            continue                                           # "çatı aynı kalsın", "kırma kalsın": istek değil (13.10 kuralı); "cumba yatak
                                                               # odasının üstünde kalacak" bir istektir, aşağıda okunur (hakem altıncı tur)
        guclu = any(w.startswith(c) for w in kalan for c in _CATI_KOKLERI)
        zayif = istekler and any(w.startswith(c) for w in kalan for c in _CATI_ZAYIF) and not any(w.startswith(_CATI_DISI) for w in kalan)
        if not (guclu or zayif):
            continue                                           # çatı cümlesi değil (pencere, oda, zemin, rampa …): kendi yolundan
        if any(_cati_adi_mi(w, tum_ad) for w in kalan):        # İE-50 (canlı, 27 Aralık 2026 01:17): "çatıyı kırma yapabilir miyiz bunda" istektir;
            kalan = [w for w in kalan if w not in _CATI_RICA]  # evin seçeneği olduğu hâlde "otomatik yapılamıyor" geliyordu
        if not all(w in _CATI_BAGLAM or w.startswith(("cati", "degis")) or _cati_adi_mi(w, tum_ad)
                   or CO._OLUMSUZ_FIIL_T.fullmatch(w) for w in kalan):
            if istekler:                                       # LLM çatı isteği okudu: seçeneklerin dışında, yönlendirilir
                uygulanamaz.append(ham.strip())
            continue                                           # okumadıysa bugünkü yol (cümle prefabrikte okunmuyordu)
        cati_cumlesi = True
        okunan |= set(kalan)
        ad_sozleri += [w for w in kalan if _cati_adi_mi(w, tum_ad)]
    yazili |= set(_secim_kodlari(metin, katalog))
    kodlar |= {c for c in yazili if c in adlar and (c != taban["kod"] or set_acik)}
    if taban["kod"] in yazili and any(c in adlar and c != taban["kod"] for c in yazili):
        olumsuz = True                                         # evin kodu ve bir çatı kodu birlikte ("şimdilik PA-06, PA-06-K'yı da görelim")
    ham_metin = (getattr(k, "cati_ham_metin", None) if bos_ise_yok else None) or metin   # tur 48 (G-O4): ön okuma "ama"yı atar
    secilen_ad = set().union(*(adlar[c] for c in kodlar if c in adlar))
    if kodlar and any(c not in adlar and not (_yan_kod_mu(metin, c, kodlar, secilen_ad) and _yan_kod_mu(ham_metin, c, kodlar, secilen_ad))
                      for c in yazili):
        olumsuz = True                                         # tur 46 (önceden var): "PA-06-C ile PA-08-C arasında kaldık", "PA-08-C
                                                               # olmazsa PA-06-C olsun"; bilinmeyen kod öteki seçimdir
    if istekler and not cati_cumlesi and not kodlar:
        uygulanamaz += [str(v.get("aciklama") or "çatı değişikliği") for v in istekler]   # önceki mesajın isteği: bugünkü gibi
    for v in istekler:                                         # hakem yedinci tur: LLM'in okuduğu istek ("yağmur oluğu", "baca") okunan
        soz, _ = _kodlari_ayir(CO.norm(str(v.get("aciklama") or "")).split(), adlar)     # cümlelerde yoksa kodla da düşmez: yönlendirilir
        if any(_cati_adi_mi(w, tum_ad) for w in soz):
            soz = [w for w in soz if w not in _CATI_RICA]
        if any(not (_okundu_mu(w, okunan) or w.startswith(("cati", "degis")) or _cati_adi_mi(w, tum_ad) or w == "ayni"
                    or CO._OLUMSUZ_FIIL_T.fullmatch(w) or CO._KALSIN_T.fullmatch(w)) for w in soz):
            uygulanamaz.append(str(v.get("aciklama")))
    if uygulanamaz:
        secenek = ", ".join(SC.gosterim(a) + (f" ({a['cati_adi']})" if a.get("cati_adi") else "") for a in uygun)
        return _bitir(k, Karar(eylem="yonlendir", gerekce="prefabrik çatı isteği seçeneklerin dışında",
                                mesaj=f"\"{_kisalt(uygulanamaz[0])}\" isteği otomatik yapılamıyor; bu evde çatı için şunlar seçilebilir: {secenek}. "
                                      + YONLENDIRME))
    if not (kodlar or ad_sozleri or istekler or cati_cumlesi or (set_acik and not bos_ise_yok)):
        return None                                            # çatı içeriği yok: bugünkü yol (plan evin çatısıyla; İE-42)
    ts["varyantlar"] = [v for v in ts.get("varyantlar") or [] if v.get("tur") != "cati_degistir"]
    if len(kodlar) == 1 and not olumsuz:
        secilen = next(iter(kodlar))
        if all(_cati_adi_mi(w, adlar[secilen]) for w in ad_sozleri + kalsin_adlari):
            _seti_kapat(k, secilen)
            _cati_secildi(k, secilen)
            k.not_dus("kural", f"çatı seçimi kodla: {secilen}")
            return secilen
    k.not_dus("kural", "çatı seçimi yok ya da kararsız: çatı seti")
    if set_acik:
        return _cati_sorusu(k, st)
    return _prefabrik_cati_seti(k, katalog, taban, ts)


def _aday_mahalleri(aday: dict) -> list[dict]:
    """Çelik adayın oda adları (cümle bölme oda adlarını tanısın); tanım okunamazsa boş (zarf aşaması tanımı ayrıca doğrular)."""
    try:
        return list(celik.tanim_oku(aday).get("mahaller") or [])
    except (KeyError, OSError, ValueError):
        return []


# ── İE-14 · talepten plana (D-18) ─────────────────────────────────────────────────────────────────────────────────────
PLAN_URETIMI = "plan üretimi: uyan çelik model yok"
YENI_ONEK = "YENI-"


KURALA_UYMADI = "yeni plan: istek kurallara uymadı"         # Lokman 16.10 (G): gerekçede bu söz varsa worker Patron'a bilgi verir


def _istekler(liste) -> str:
    """Bayiye adıyla yazılan istekler: en çok üç, maskeli ve 80 karakter; kalanı sayıyla ("ve 2 istek daha"; hakem 16.10, sessiz düşmez)."""
    liste = [str(x) for x in liste or []]
    return "; ".join(f"\"{numara.maskele(x)[:80]}\"" for x in liste[:3])


def _istek_fazlasi(liste) -> str:
    n = len(list(liste or [])) - 3
    return f" (ve {n} istek daha)" if n > 0 else ""


def _m2(x) -> str:
    """Bayiye giden m²: Türkçe, bir ondalık ("95,1"; "95,03" → "95"; "88.0" → "88"); plan kartıyla aynı (`motor/bayi_gorseli._tr`,
    Lokman 12.10). Canlı deneme 16.10 (E): mesaj "95.03 m²", kart "95 m²" yazıyordu."""
    try:
        t = f"{float(x):.1f}".replace(".", ",")
    except (TypeError, ValueError):
        return str(x)
    return t[:-2] if t.endswith(",0") else t


def plan_uretimi_uygun(ts: dict) -> bool:
    """Üretim yalnız tek kat çelikte ve çözülebilen oda programıyla (14a): '3+1' gibi. Çift kat ve tanınmayan program bugünkü yolda kalır."""
    from .plan_denetim import program_coz
    return program_coz(ts.get("oda_programi")) is not None and (ts.get("kat_sayisi") in (None, 1))


def plan_talebi(ts: dict, alan: float) -> dict:
    """Üreticiye giden talep (yapısal; müşteri adı, numara ve adres yok — LLM'e gerekmez)."""
    return {"alan_m2": float(alan), "oda_programi": ts.get("oda_programi"), "yapi_turu": "celik", "kat_sayisi": 1,
            "cati": {"tip": (ts.get("cati") or {}).get("tip")}, "veranda": {a: (ts.get("veranda") or {}).get(a) for a in ("istiyor", "konum", "alan_m2")},
            "dis_olcu": ts.get("dis_olcu"), "ozel_istekler": [numara.maskele(str(x)) for x in ts.get("ozel_istekler") or []]}
    # KVKK (kapanış): LLM'in serbest özeti (ad, adres taşıyabilir) üreticiye gitmez; yapısal alanlar yeter (Z-08 açık iş)


def _aday_bul(k: Konusma, katalog: Katalog, kod: str | None) -> dict | None:
    """Banka adayı ya da bu konuşmada üretilen plan (`k.d['uretilen_plan']`; r3: setteki öteki üretilen plan `uretilen_planlar`'da). Seçilen
    üretilen plan `_celik_dali`'da `uretilen_plan` olur (revizyon ondan sürer); burada yan etki yok (set galerisi her adayı arar)."""
    if kod:
        for u in [k.d.get("uretilen_plan")] + list(k.d.get("uretilen_planlar") or []):
            if u and str(kod).strip().upper() == str(u.get("kod")).upper():
                return u
    return katalog.aday(kod)


YOL_ADI = {"uyarlama": "bankadaki bir modelden uyarlandı", "cozucu": "programdan çözüldü", "llm_program": "programdan çözüldü"}


def uretilen_aday(sonuc: dict, istek: dict, kart: str | None, sira: int = 1) -> dict:
    """Üretim sonucu (ya da r3'te tek aday) → aday kaydı biçiminde (tanım gömülü, durum 'uretilen'; banka adayı değil, K-A10 dışında; D-18).
    Uyarlamanın kaynak modeli bayiye yazılmaz (adsız; Lokman 14.10, 5. madde)."""
    import hashlib
    tanim = sonuc["tanim"]
    tohum = str(istek.get("mesaj_id") or json.dumps(istek.get("talep"), sort_keys=True)) + ("" if sira == 1 else f":{sira}")
    kod = YENI_ONEK + hashlib.sha256(tohum.encode()).hexdigest()[:6].upper()
    tanim = {**tanim, "kod": kod}
    oz = sonuc.get("ozet") or {}
    ver = 0.0
    for m in tanim["mahaller"]:
        if m.get("sinif") == "veranda" and m.get("poligon"):
            q = m["poligon"]
            ver += abs(sum(q[i][0] * q[(i + 1) % len(q)][1] - q[(i + 1) % len(q)][0] * q[i][1] for i in range(len(q)))) / 2 / 1e4
    from .plan_denetim import program_coz
    p = program_coz(istek["talep"].get("oda_programi"))
    return {"kod": kod, "gosterim": "Yeni plan" if sira == 1 else f"Yeni plan {sira}", "durum": "uretilen", "uretilen": True, "motor": "genel",
            "yapi_turu": "celik", "kat": 1, "yol": sonuc.get("yol"), "dogrulama": sonuc.get("dogrulama"),
            "tanim": tanim, "tanim_sha256": celik.tanim_sha_icerik(tanim), "gorsel": kart, "plan": sonuc.get("plan"),
            "oda_programi": f"{p[0]}+{p[1]}" if p else istek["talep"].get("oda_programi"), "katalog_m2": oz.get("brut_m2"),
            "kapali_m2": round(sum((oz.get("odalar_m2") or {}).values()), 2) or None, "veranda_m2": round(ver, 2) if ver else None,
            "sunum": {"ad": "Yeni plan (TASLAK)", "cati_adi": tanim["cati"].get("tip_adi")}, "referans_model": None, "varyantlar": [],
            "ozet": {"dis_olcu_cm": oz.get("dis_olcu_cm"), "odalar": oz.get("odalar_m2")}}


def plan_sonucu(k: Konusma, katalog: Katalog, sonuc: dict, kart=None) -> Karar:
    """İE-14 · worker'ın üretim sonucu → karar. Geçerliyse seçenek seti: üretilen planlar (r3: en çok 2; uyarlama ve çözücü puanla), ardından
    bankadan brüt alanı en yakın çelik modeller; görsel ve düğme en çok 3 (`SC.EN_COK_GORSEL`). Son basamakta (LLM programı) programdan
    değişen her şey bayiye yazılır. Geçersizse "uygulayamadım" ve Patron'a (yönlendirme; köprü sürer). `kart`: tek yol ya da liste."""
    istek = k.d.pop("plan_istegi", None) or {}
    talep = istek.get("talep") or {}
    alan = talep.get("alan_m2")
    uretilen = [a for a in (sonuc.get("adaylar") or ([sonuc] if sonuc.get("tanim") else [])) if a.get("tanim")]
    if sonuc.get("durum") != "gecerli" or not uretilen:
        neden = sonuc.get("hata") and "üretim hatası" or "kurallara uyan yerleşim çıkmadı"
        k.not_dus("kural", f"yeni plan üretilemedi: {neden}")
        return _bitir(k, Karar(eylem="yonlendir", gerekce=f"yeni plan üretilemedi ({neden})",
                                mesaj=f"{alan:g} m² {talep.get('oda_programi')} çelik için kurallara uyan yeni bir planı otomatik çizemedim. " + YONLENDIRME
                                if isinstance(alan, (int, float)) else "Kurallara uyan yeni bir planı otomatik çizemedim. " + YONLENDIRME))
    kartlar = list(kart) if isinstance(kart, (list, tuple)) else [kart]
    yeniler = [uretilen_aday(a, istek, kartlar[i] if i < len(kartlar) else None, i + 1) for i, a in enumerate(uretilen[:SC.EN_COK_GORSEL - 1])]
    k.d["uretilen_plan"] = yeniler[0]
    k.d["uretilen_planlar"] = yeniler
    varyant_kodlari = {v for a in katalog.gorunur_adaylar() for v in (a.get("varyantlar") or [])}
    banka = sorted((a for a in katalog.gorunur_adaylar() if a.get("motor") == "genel" and a.get("yapi_turu") == "celik"
                    and a["kod"] not in varyant_kodlari and isinstance(a.get("katalog_m2"), (int, float))),
                   key=lambda a: (abs(a["katalog_m2"] - (alan or 0)), a["kod"]))[:max(1, SC.EN_COK_GORSEL - len(yeniler))]
    uygun = [{**y, "tanim": None, "plan": None, "sira": i, "puan": None, "hesap": "yeni plan"} for i, y in enumerate(yeniler, 1)] + \
            [{**a, "sira": i, "puan": None, "hesap": "bankadan en yakın"} for i, a in enumerate(banka, len(yeniler) + 1)]
    kaynak_id = istek.get("mesaj_id") or f"{k.gonderen}:{int(time.time())}"
    st = SC.set_kaydi(kaynak_id, uygun, {"alan_m2": alan, "oda_programi": talep.get("oda_programi")}, tur="yeni_plan")
    eski = k.d.get("secenek_seti")
    if eski and eski.get("durum") == "acik" and eski.get("id") != st["id"]:
        eski["durum"] = "eskidi"
        k.d.setdefault("eski_setler", []).append(eski)
        k.d["eski_setler"] = k.d["eski_setler"][-5:]
    k.d["secenek_seti"] = st
    k.d["son_soru_alani"] = "secenek"
    satirlar = [f"{y['sira']}. {y['gosterim']} · {_m2(y['katalog_m2'])} m² · {y['oda_programi']} · TASLAK, {YOL_ADI.get(y.get('yol'), 'yeni')}"
                + "".join(f" ({d})" for d in (uretilen[i].get("degisen") or [])[:2]) for i, y in enumerate(uygun[:len(yeniler)])]
    satirlar += [f"{a['sira']}. {SC.gosterim(a)} · {_m2(a['katalog_m2'])} m² · {a.get('oda_programi') or ''} (bankadan en yakın)" for a in uygun[len(yeniler):]]
    degisen = list(sonuc.get("degisen") or [])
    not_ = (f"\n\nİsteğinizi olduğu gibi sığdıramadım; şunları değiştirdim: {'; '.join(degisen)}.") if degisen else ""
    olmayan = [numara.maskele(str(x))[:80] for x in (sonuc.get("okunamayan") or []) + ((sonuc.get("program") or {}).get("uygulanamayan") or [])]
    if olmayan:
        not_ += "\n" + "; ".join(f"\"{x}\"" for x in olmayan[:3]) + " isteğini otomatik uygulayamadım; plan okuyabildiklerimle çizildi."
    notlar = [str(x) for x in sonuc.get("notlar") or []]                 # kodun varsayımları da bayiye yazılır (sessiz değişiklik yok; G1, G2)
    if notlar:
        not_ += "\nNot: " + "; ".join(notlar[:3]) + "."
    bas = "yeni bir plan taslağı" if len(yeniler) == 1 else f"{len(yeniler)} yeni plan taslağı"
    son = "\n\nBirini seçin (düğme ya da numara)."
    mesaj = (f"{_m2(alan)} m² {talep.get('oda_programi')} çelik için {bas} çizdim; bankadaki en yakın model de yanında. Mühendis kontrolü "
             f"onayınızdan sonra.\n\n" + "\n".join(satirlar) + not_)[:1024 - len(son)] + son
    butonlar = [{"id": f"s:{st['id']}:{a['kod']}", "baslik": (f"{a['sira']}. {a['gosterim']}" if a.get("uretilen") else f"{a['sira']}. {SC.gosterim(a)}")[:20]}
                for a in uygun[:SC.EN_COK_GORSEL]]
    k.not_dus("kural", f"yeni plan üretildi: {', '.join(y['kod'] for y in yeniler)} ({sonuc.get('yol') or 'yeni'})")
    return _bitir(k, Karar(eylem="secenek", soru_alani="secenek", mesaj=mesaj, secenek_seti=st, butonlar=butonlar,
                           gerekce=f"seçenek seti {st['id']}: yeni plan {' + '.join(y['kod'] for y in yeniler)} + bankadan {len(banka)}"))


def _set_acik(k: Konusma) -> bool:
    """Açık bir seçenek seti var mı (alan seti ya da çatı seti; prefabrik ya da çelik)?"""
    return (k.d.get("secenek_seti") or {}).get("durum") == "acik"


def _acik_plan_var(k: Konusma) -> bool:
    """Konuşmada bayiye gitmiş ve kapanmamış bir plan var mı (onay bekleyen, revizyondaki ya da onaylı)?"""
    return bool(k.d.get("son_is_emri")) and k.d.get("asama") in ACIK_PLAN_ASAMALARI


# BK-29 PR-3: model kodunun yanında seçim anlamı taşıyan sözcükler (normalize). Başka sözcük varsa (istek, olumsuz söz) mesaj LLM'in
# okumasıyla gider: "PA-04 olmasın", "PA-04 ile PA-05 farkı ne?", "PA-04'te mutfak penceresi 120x120" yalnız kod değildir.
_KOD_DOLGU = {"olsun", "olur", "istiyorum", "istiyoruz", "isterim", "isteriz", "seciyorum", "seciyoruz", "sectim", "sectik", "secelim",
              "alalim", "alayim", "lutfen", "tamam", "evet", "ok", "bu", "model", "modeli", "modelini", "plan", "plani", "planini",
              "secenek", "secenegi", "secenegini", "uygun", "iyi", "guzel", "hazirlayin", "hazirlar", "misiniz", "musunuz", "cizin", "gonderin"}


def _yalniz_kod(metin: str | None, katalog: Katalog) -> str | None:
    """Mesaj yalnız bir model kodu (ve seçim sözcükleri) taşıyorsa o kod (katalogda ya da aday kaydında görünür olmalı); değilse None."""
    kodlar, kalan = _model_kodlari_ve_kalan(metin, katalog)
    kodlar = list(dict.fromkeys(str(Katalog.kod_normalize(c) or "").upper() for c in kodlar))
    if len(kodlar) != 1 or any(w not in _KOD_DOLGU for w in CO.norm(kalan).split()):
        return None
    return kodlar[0]


_PLAN_DOLGU = _KOD_DOLGU | {"no", "nolu", "numara", "numarali", "kodlu", "siradaki", "sirada", "siradakini", "olan", "olani", "ev", "evi", "evin", "planin",
                            "begendim", "begendik", "hosuma", "gitti", "olabilir", "alalim", "devam", "edelim", "ile", "biz", "ben", "bana",
                            "daha", "cok", "en", "su", "o", "onu", "bunu", "guzelmis", "hos", "hosmus", "dedim", "ya", "hocam", "abi", "merhaba", "inci", "nci", "uncu", "unci",
                            "numaraliyi", "noluyu", "kodluyu", "gonder", "gonderir", "gonderelim", "yolla", "yollar", "yollayin", "ciz", "hazirla", "iste", "misin",
                            "yap", "yapin", "yapalim", "hazirlayin", "cizin"}
_KOD_NUMARASI = re.compile(r"\b(?:numarali|nolu|no lu|kodlu)(?:yi|yu)?\b")      # yalın "5" kod sayılmaz (sette beş plan yoksa seçim değildir)
_PLAN_SIRASI = {**{w: n for w, n in CO._ODA_SAYI.items()}, "birincisi": 1, "ilkini": 1, "ikincisini": 2, "ucuncusu": 3, "ucuncusunu": 3, "dorduncusu": 4,
                "besincisi": 5, "son": -1, "sonuncu": -1, "sonuncusu": -1, "sonuncusunu": -1}


def _plan_sirasi(metin: str | None, adaylar: list[dict]) -> int | None:
    """Açık sette sözle seçim: "ilk plan olsun", "2. plan", "sonuncusu", "42 numaralı planı beğendim" (kartta PA-42 yazar). Mesaj yalnız bir
    sıra ya da kod numarası ve seçim sözcükleri taşır; başka söz, soru ya da iki ayrı okuma varsa None (K21)."""
    if "?" in (metin or "") or not adaylar:
        return None
    sira: set[int] = set()
    for w in CO.norm(metin).split():
        if w in _PLAN_SIRASI:
            sira.add(_PLAN_SIRASI[w] if _PLAN_SIRASI[w] > 0 else len(adaylar))
        elif re.fullmatch(r"\d{1,2}", w):
            n = int(w)
            kodla = {a.get("sira") for a in adaylar if ((n > len(adaylar) and (n >= 10 or len(CO.norm(metin).split()) > 1)) or _KOD_NUMARASI.search(CO.norm(metin))) and (m := re.search(r"(\d+)[A-Z]?$", str(a.get("kod") or ""))) and int(m.group(1)) == n}
            sirayla = {a.get("sira") for a in adaylar if a.get("sira") == n}
            if not kodla | sirayla:
                return None
            sira |= kodla | sirayla
        elif w not in _PLAN_DOLGU:
            return None
    return sira.pop() if len(sira) == 1 else None


_EV_EKI = {"u", "i", "yi", "yu", "un", "in", "nin", "nun", "e", "a", "ye", "ya", "peki", "sen", "bari", "o", "zaman", "simdi", "istemistim", "sectim", "atar", "at", "atin", "ac", "acar", "acin", "acalim",
          "bakayim", "bakalim", "goster", "gosterin", "gosterir", "gorelim", "goreyim", "musun", "miyiz", "muyuz", "olani", "olanin",
          "tamamdir", "onden", "nasil", "gorunuyo", "gorunuyor", "gorunuyormus", "diyorum", "dedim", "sana", "size", "ya", "iste", "yani"}
_BIRAK_SOZU = re.compile(r"\bbos ?ver\w*|\bvazgec\w*|\bgerek (?:yok|kalmadi)\b|\bistemiyor\w*|\biptal\b|\bkalsin\b|\bsimdilik gec\w*|\btakma\b")
_ISTIYOR = re.compile(r"\bistiyor\w*|\bolsun\b|\bgonder\w*|\byolla\w*|\bat(?:in|ar)?\b|\bciz\w*|\bhazirla\w*|\balalim\b|\bsec\w*|\bac(?:ar|in|alim)?\b|\bgoster\w*|\bbak(?:alim|ayim)\b|\bgor(?:elim|eyim)\b")
_EV_YORUMU = re.compile(r"\bkucuk\w*|\bdar\b|\bbuyuk\w*|\bbegenme\w*|\bolma(?:z|di|sin)\b|\bpahali\w*|\bistemi\w*|\bkalsin\b|\bbos ?ver\w*|\bguzel\w*|\bfena\w*")


def _cumlecikte_ev(metin: str | None, katalog: Katalog, adaylar: list[dict], acik_kaynak: str | None = None) -> tuple[str, bool] | None:
    """Mesajın bir cümleciği tek başına ev seçimi mi ("…, 43 ün planını gönder", "…, PA-43 ü istiyorum")? (kod, öteki söz bırakıldı mı).
    Mesajda iki ev, soru ya da olumsuz söz varsa None. Yalın sayı yalnız kartlardaki ya da açık plandaki evin numarasıysa koddur."""
    if ("?" in (metin or "") and not _RICA_SORUSU.search(CO.norm(metin))) or _fiyat_sorusu(metin):
        return None
    evler = adaylar or ([{"kod": Katalog.taban_kod(acik_kaynak) or acik_kaynak, "sira": 1}] if acik_kaynak else [])
    bulunan, oteki, yorum = [], [], False
    metin = re.sub(r"\b\d{2,3} ?(?:metre\w*|m2|m²) de[gğ]il\b", " ", metin or "", flags=re.I)      # "pa 58 diyorum sana 58 metre değil"
    for c in re.split(r"[,;\n]|\.\s|\bama\b", metin or "", flags=re.I):
        if not c.strip():
            continue
        kodlar, kalan = _model_kodlari_ve_kalan(c, katalog)
        kodlar = [str(Katalog.kod_normalize(x) or "").upper() for x in kodlar]
        if not kodlar and len(evler_c := _kart_numarasi(c, evler)) == 1:
            kodlar, kalan = [str(evler_c[0]["kod"]).upper()], re.sub(r"\d{1,3}", " ", c)
        sozler = CO.norm(kalan).split()
        if len(kodlar) == 1 and all(w in _PLAN_DOLGU | _EV_EKI for w in sozler):
            bulunan.append((kodlar[0], sozler, c))
        elif len(kodlar) == 1 and _EV_YORUMU.search(CO.norm(c)) and not _RICA_SORUSU.search(CO.norm(c)):
            yorum = True                                         # "50 olanın mutfağı biraz küçük gibi, 33 ü açar mısın" (canlı, 27 Aralık 2026 03:49)
        elif kodlar:
            return None                                          # ev adı başka sözle birlikte: kuralın işi değil
        else:
            oteki.append(c)
    if len({x[0] for x in bulunan}) != 1 or _BIRAK_SOZU.search(CO.norm(bulunan[0][2])):
        return None
    if yorum and not oteki:
        return (bulunan[0][0], True) if _ISTIYOR.search(CO.norm(bulunan[0][2])) else None
    if not oteki:                                                # "PA-43 ü gönder": tek cümlecik
        return (bulunan[0][0], False) if len(evler) != 1 or bulunan[0][1] or acik_kaynak else None
    birakti = all(_BIRAK_SOZU.search(CO.norm(c)) for c in oteki)
    return (bulunan[0][0], birakti) if birakti or _ISTIYOR.search(CO.norm(bulunan[0][2])) else None


def _kart_evine_istek(k: Konusma, t: Talep, metin: str | None, katalog: Katalog) -> tuple[str, bool] | None:
    """"44 ün pencerelerini 120x140 yapsak olur mu" (canlı, 27 Aralık 2026 04:09: aynı kartlar ikinci kez gitti, istek düştü): kartlardan tek
    evin numarası ve o eve pencere ölçüsü. Ev seçilir, istek onunla işlenir. (kod, False) ya da None."""
    s, evler = CO.norm(metin), (k.d.get("secenek_seti") or {}).get("adaylar") or []
    if (k.d.get("secenek_seti") or {}).get("tur") == "cati_varyanti" or len(_olculer_metin(metin)) != 1 or not re.search(r"\b(?:pencere|cam)\w*", s) or _fiyat_sorusu(metin):
        return None
    anilan = _kart_numarasi(re.sub(r"\d{2,3}\s*[xX×*]\s*\d{2,3}", " ", metin or ""), evler)
    return (str(anilan[0]["kod"]).upper(), False) if len(anilan) == 1 else None


# "bir tane mi var o zaman onu görek" (canlı, 27 Aralık 2026 05:17: aynı kart ikinci kez gitti): tek ev gösterilirken baştaki sayı sorusu
_TEK_MI = re.compile(r"\s*(?:e|ya|yani|sadece|yalnız|baska|başka)?\s*(?:bir|bi|1|tek)\s*(?:tane|ev|plan|model|adet)?\s*(?:mi|mı|mu|mü)\s*(?:var|yani|bu)?\s*(?:bu|bunlar|sizde|elinizde)?\s*[?,.]*\s*", re.I)
_TEK_GOR = re.compile(r"(?:(?:o zaman|o halde|hadi|madem|peki|iyi|tamam|neyse|bari) )*(?:onu|bunu|sunu|o) (?:da )?(?:bir |bi )?(?:gor\w*|goster\w*|bak\w*|ac|acar misin|ciz\w*|hazirla\w*|gonder\w*|yolla\w*|at\w*)(?: (?:bakalim|bakayim|bari|hadi|o zaman|misin\w*|bir|bi))*")


_KART_KONUMU = (("bas", r"\b(?:bastaki|en bastaki|soldaki|en soldaki)\w*\b"), ("orta", r"\b(?:ortadaki|ortanca)\w*\b"), ("son", r"\b(?:(?:en )?sondaki|sagdaki|en sagdaki)\w*\b"))
_OVGU = re.compile(r"\b(?:guzel\w*|hos\w*|begendi\w*|sevdi\w*|ideal|harika\w*|super\w*|tam (?:bize|bana|ona) gore|iyi\w*|uygun\w*)\b")
_ONU_AC = re.compile(r"\b(?:onu|bunu|o)\b(?: \w+){0,2} (?:ac\w*|gonder\w*|yolla\w*|ciz\w*|hazirla\w*|alal\w*|alay\w*|olsun|goster\w*|gor(?:elim|eyim|ek)|sec\w*|at(?:in|ar)?)\b")


def _konumlu_kart(metin: str | None, adaylar: list[dict]) -> dict | None:
    """"ortadaki", "baştaki", "sondaki": kartların sırası. Ortadaki yalnız tek sayıda kartta bellidir; "soldaki" ve "sağdaki" en çok üç kartta."""
    s, n = CO.norm(metin), len(adaylar)
    bulunan = [ad for ad, rx in _KART_KONUMU if re.search(rx, s)]
    if len(bulunan) != 1 or n < 2 or (bulunan[0] == "orta" and n % 2 == 0) or (re.search(r"\bsoldaki|\bsagdaki", s) and n > 3):
        return None
    return adaylar[{"bas": 0, "orta": n // 2, "son": n - 1}[bulunan[0]]]


_ILK_SON = re.compile(r"\b(ilk|bastaki|son|sondaki) (iki|uc|2|3)(?:si\w*|sin\w*|u\w*| tane\w*| ev\w*| plan\w*)?\b")


def _ilk_son_kartlar(metin: str | None, adaylar: list[dict]) -> list[dict]:
    """"ilk ikisi", "son iki evin" (canlı, 27 Aralık 2026 05:45): kartların baştan ya da sondan iki ya da üçü; söz yoksa []."""
    m = _ILK_SON.search(CO.norm(metin))
    n = {"iki": 2, "2": 2}.get(m.group(2), 3) if m else 0
    return [] if not m or len(adaylar) <= n else adaylar[-n:] if m.group(1).startswith("son") else adaylar[:n]


_RET_SOZU = re.compile(r"^(?:\S+ ){0,7}(?:istemi\w*|istemem|olmasin|degil|begenme\w*|olmaz)\b[,. ]*(.{2,})$")
_KARTI_AC = re.compile(r"\b(?:ac(?:in|alim|ar|sana|iver)?|gonder\w*|yolla\w*|ciz\w*|hazirla\w*|alal\w*|alay\w*|olsun|goster\w*|sec\w*|at(?:in|ar|sana)?|gor(?:elim|eyim|sek)|incele\w*|bak(?:alim|ayim))\b")
_KART_RICA = {"misin", "misiniz", "mu", "musun", "musunuz", "bi", "bir", "hadi", "lutfen", "de", "da", "planina", "plana", "eve", "evin", "modeli", "modelini", "modeline", "siz", "daha", "iyi"}


_KART_DISI = re.compile(r"\b(?:fiyat\w*|teklif\w*|liste\w*|konum\w*|foto\w*|video\w*|cati\w*|kapi\w*|duvar\w*|baska\w*|diger\w*|haric|disinda|metre\w*|m2|oda\w*|gibi\w*|benzer\w*|kucug\w*|buyug\w*|dis\w*|ic\w*|cephe\w*|uc boyut\w*|tane\w*|adet)\b")
_KART_VER = {"ver", "verin", "verir", "versene", "verelim", "kartta", "kart", "kartin", "yaziyo", "yaziyor", "yazan", "yazmisim", "yazdim", "diye", "neyse", "hadi", "madem", "kaldi", "kaldik", "aklimda", "aklim", "karar", "kildim", "kildik", "karari", "seciyorum", "seciyoruz"}


def _ovgulu_secim(metin: str | None, adaylar: list[dict]) -> int | None:
    """"ortadakinin verandası güzelmiş onu aç" (canlı, 27 Aralık 2026 05:38: aynı kartlar yeniden gitti), "10 un salonu güzel, onu alalım",
    "sondakini istemiyorum bana 63 numaralı olanı açar mısın" (canlı, 05:46): tek kart anılır ve istenir; baştaki "istemiyorum" cümlesi seçim
    değildir. Soru, ölçü ya da değişiklik fiili varsa None."""
    s = CO.norm(metin)
    if not adaylar or len(s.split()) > 14 or _ilk_son_kartlar(metin, adaylar):
        return None
    ret = _RET_SOZU.match(s)
    s = (ret.group(1) if ret else s).strip()
    if "?" in (metin or "") and not re.search(r"\b(?:ac|gonder|yolla|at|ciz|hazirla|goster)[ae]?r m[iu]s[iu]n", s):
        return None
    sirali = {n for w, n in _PLAN_SIRASI.items() if n > 0 and len(w) > 3 and re.search(rf"\b{w}\w*\b", s)}
    a = _konumlu_kart(s, adaylar)
    anilan = [a] if a else _kart_numarasi(s, adaylar) or [x for x in adaylar if x.get("sira") in sirali]
    if len(anilan) != 1:
        return None
    if re.search(r"\b(?:degil\w*|ama|yalniz|olmasa|istemi\w*|begenme\w*|buyut\w*|kucult\w*|kaldir\w*|ekle\w*|degis\w*|pencere\w*|cam\w*|yap\w*)\b", s) or _olculer_metin(metin):
        return None
    dolgu = _PLAN_DOLGU | _EV_EKI | _SECIM_ONAYI | _KART_RICA
    if not a and not sirali and all(w in dolgu | _KART_VER or re.fullmatch(r"\d{2,3}(?:u|i|yi|yu)?", w) for w in re.findall(r"\w+", s)):
        return anilan[0].get("sira")                             # "39 u ver", "39 numara diyorum ya kartta yazıyo" (canlı, 27 Aralık 2026 06:18)
    if not a and not sirali and len(s.split()) <= 7 and _KARTI_AC.search(s) and not _KART_DISI.search(s) and not re.search(rf"\b{SCV._ODA_KOKU}\b", s):
        return anilan[0].get("sira")                             # "43 lüyü bi aç bakalım" (canlı, 27 Aralık 2026 07:07: aynı kartlar yeniden gitti)
    kisa = all(w in dolgu or re.fullmatch(r"\d{1,3}(?:u|i|yi|yu|e|ye|a)?|pa|kt|c", w) or any(w.startswith(x) for x in _PLAN_SIRASI if len(x) > 3)
               or any(re.fullmatch(rx.replace(r"\b", ""), w) for _, rx in _KART_KONUMU) for w in re.findall(r"\w+", s))
    return anilan[0].get("sira") if (_OVGU.search(s) and _ONU_AC.search(s)) or (kisa and (a or ret and (_KARTI_AC.search(s) or _OVGU.search(s)))) else None


_RESIM_ISTE = re.compile(r"\b(?:res(?:im|mi|mini)|gorsel(?:i|ini)?|cizim(?:i|ini)?|plan(?:i|ini)?)\b")
_RESIM_FIIL = re.compile(r"\b(?:buyuk|buyut\w*|net|yakin\w*|at(?:ar|in|sana)?|gonder\w*|yolla\w*|goster\w*|gelsin)\b")


def _kart_resmi(metin: str | None, adaylar: list[dict]) -> int | None:
    """"40 ı büyük resim atar mısın gözlüğüm yok" (canlı, 27 Aralık 2026 06:54: fiyat cümlesi geliyordu): tek kart evinin resmi istenir; büyük
    resim ön onay planının kendisidir, ev seçilmiş sayılır."""
    s = CO.norm(metin)
    a = _kart_numarasi(s, adaylar)
    if len(a) != 1 or len(s.split()) > 12 or not (_RESIM_ISTE.search(s) and _RESIM_FIIL.search(s)) or _olculer_metin(metin) \
            or re.search(r"\b(?:istemi\w*|begenme\w*|degil|pencere\w*|ekle\w*|kaldir\w*|degis\w*|foto\w*|ic|dis|3 ?d)\b", s):
        return None
    return a[0].get("sira")


_NITELIKLI = re.compile(r"\b(verandali|verandasiz|sundurmali|(?:en )?kucuk|(?:en )?buyuk|(?:en )?genis|(?:en )?dar)(?: \w+){0,1} olan(?:i|ini|in|a)?\b(.*)$")


def _nitelikli_kartlar(metin: str | None, adaylar: list[dict], katalog: Katalog) -> list[dict]:
    """"verandalı olanı hazırla", "küçük olanı ver" (canlı, 27 Aralık 2026 06:17: aynı kartlar yeniden gitti): kartların o niteliği taşıyanları.
    Seçme fiili yoksa, soru ise ya da kartların hepsi uyuyorsa []."""
    if len(adaylar) < 2 or "?" in (metin or "") or _olculer_metin(metin):
        return []
    parcalar = [p for p in re.split(r"[.!;,\n]+", metin or "") if p.strip()]
    m = next((m for p in parcalar if (m := _NITELIKLI.search(CO.norm(p)))), None)
    if not m or len(CO.norm(metin).split()) > 12 or not all(w in _PLAN_DOLGU | _EV_EKI | _SECIM_ONAYI | _KART_RICA | _KART_VER for w in re.findall(r"\w+", m.group(2))) \
            or not (_KARTI_AC.search(m.group(2)) or set(re.findall(r"\w+", m.group(2))) & (_KART_VER | {"istiyorum", "istiyoruz", "isterim", "uygun"})):
        return []
    ad, evler = m.group(1).split()[-1], [{**(katalog.aday(a["kod"]) or {}), **a} for a in adaylar]
    acik = lambda a: SC.acik_alan_adi(a) if (SC._f(a.get("veranda_m2")) or 0) > 0 else ""
    if ad in ("verandali", "sundurmali", "verandasiz"):
        uyan = [a for a, e in zip(adaylar, evler) if (not acik(e) if ad == "verandasiz" else acik(e) == {"verandali": "veranda", "sundurmali": "sundurma"}[ad])]
    else:
        m2 = [SC._f(e.get("katalog_m2")) for e in evler]
        if None in m2:
            return []
        hedef = min(m2) if ad in ("kucuk", "dar") else max(m2)
        uyan = [a for a, x in zip(adaylar, m2) if x == hedef]
    return uyan if len(uyan) < len(adaylar) else []


def _iki_kart_ovuldu(metin: str | None, adaylar: list[dict]) -> list[dict]:
    """Seçim sözü birden çok karta uyuyor: "ilk ikisi güzel" → ikisi; on kart varken "ortadaki olsun" → hepsi. Hangisi olduğu sorulur."""
    s = CO.norm(metin)
    if _soru_cumlesi(metin or "") or len(s.split()) > 8:
        return []
    if (ilk := _ilk_son_kartlar(metin, adaylar)) and _OVGU.search(s):
        return ilk
    return adaylar if len(adaylar) > 3 and _konumlu_kart(metin, adaylar) is None and any(re.search(rx, s) for _, rx in _KART_KONUMU) and (_OVGU.search(s) or _KARTI_AC.search(s)) else []


def _tek_kart_sozu(metin: str | None, adaylar: list[dict]) -> str | None:
    """Tek ev kartı açıkken: "sec" (evi istiyor), "tek" ("bir tane mi var") ya da None."""
    if len(adaylar) != 1:
        return None
    kalan = CO.norm(_TEK_MI.sub("", metin or "", count=1)) if (tek := _TEK_MI.match(metin or "")) else CO.norm(metin)
    if tek and not kalan:
        return "tek"
    return "sec" if kalan and (_TEK_GOR.fullmatch(kalan) or (tek and _secim_onayi(kalan))) else None


_SECIM_ONAYI = {"onu", "bunu", "tamam", "olur", "evet", "ok", "alalim", "alayim", "gonder", "gonderin", "gonderelim", "gonderir", "cizin", "ciz", "hazirla",
                "hazirlayin", "begendim", "begendik", "olsun", "uygun", "yolla", "yollayin", "secelim", "bu"}


def _secim_onayi(metin: str | None) -> bool:
    """Mesaj yalnız seçim onayı mı ("tamam onu gönder", "olur bunu alalım")? Başka söz ya da soru varsa hayır."""
    q = CO.norm(metin).split()
    return bool(q) and "?" not in (metin or "") and all(w in _PLAN_DOLGU | _SECIM_ONAYI | {"misin", "musun"} for w in q) and bool(_SECIM_ONAYI & set(q))


def _hangi_ev(st: dict) -> Karar:
    adaylar = st.get("adaylar") or []
    kr = Karar(eylem="cevapla", gerekce="hangi ev", mesaj="Hangi evi hazırlayayım? Düğmesine basın ya da kodunu yazın: "
               + ", ".join(SC.gosterim(a) for a in adaylar) + ".")
    kr.butonlar = [{"id": f"s:{st['id']}:{a['kod']}", "baslik": f"{a['sira']}. {SC.gosterim(a)}"[:20]} for a in adaylar] if len(adaylar) <= 3 else []
    return kr


_YER_SORUSU = re.compile(r"\b(?:nere(?:de|den|ye|si|sinde|sinden)|nasil|kac|hangi|neden|niye)\b")


def _secim_ve_istek(metin: str | None, adaylar: list[dict]) -> tuple[int | None, str]:
    """Açık sette seçim ve ardından istek: "46 olsun bi de çelik kapı istiyorum" → (sıra, "çelik kapı istiyorum"). İlk cümlecik tek başına
    seçim değilse (None, ""). "9 numaralıyı ayna yapıp gönderir misin" gibi virgülsüz cümlede kod numarası ve kalan söz ayrılır."""
    m = re.match(r"\s*(\d{1,3})\s*(?:numaralı|nolu|no'lu|no lu|kodlu)\w*(?:\s+(?:ev|evi|plan|planı|model|modeli))?\s+(.{4,})$", (metin or "").strip(), re.I | re.S)
    if m and _YER_SORUSU.search(CO.norm(m.group(2))) and not _RICA_SORUSU.search(CO.norm(m.group(2))):
        return None, ""                                          # "24 numaralıda soba bacası nereden çıkar" (canlı, 27 Aralık 2026 06:33): soru, seçim değil
    if m and (sira := _plan_sirasi(f"{m.group(1)} numaralı", adaylar)):
        return sira, m.group(2).strip()
    m = re.match(r"(.{1,60}?)\s*(?:,|;|\.\s|\bbi de\b|\bbir de\b|\bbide\b|\bama\b|\bayrıca\b)\s*(.{4,})$", (metin or "").strip(), re.I | re.S)
    if not m or "?" in (metin or ""):
        return None, ""
    sira = _plan_sirasi(m.group(1), adaylar)
    return (sira, re.sub(r"^(?:bi de|bir de|bide|ayrıca)\s+", "", m.group(2).strip(), flags=re.I)) if sira else (None, "")


# ───────────────────────── İE-50: sohbet sözleri (soru, "başka ev göster") ─────────────────────────
KUCUK_EV_M2 = 45.0           # bu m²'ye kadar oda programı sorulmaz: kayıttaki küçük evler oda sayısıyla değil m²'yle ayrılır
KART_EN_COK = 10             # Meta: kayan resimde en çok 10 kart


def _gosterilen_kodlar(k: Konusma) -> set[str]:
    out = {str(a.get("kod")).upper() for st in [k.d.get("secenek_seti") or {}, *(k.d.get("eski_setler") or [])] for a in st.get("adaylar") or []}
    kaynak = ((k.d.get("son_is_emri") or {}).get("talep") or {}).get("kaynak")
    return out | ({str(Katalog.taban_kod(kaynak) or kaynak).upper()} if kaynak else set())


def _yayili(adaylar: list[dict], n: int = KART_EN_COK) -> list[dict]:
    """m²'ye göre küçükten büyüğe sıralı listeden en küçüğü ve en büyüğü de alan n örnek."""
    s = sorted(adaylar, key=lambda a: (SC._f(a.get("katalog_m2")) or 0, str(a["kod"])))
    return s if len(s) <= n else [s[round(i * (len(s) - 1) / (n - 1))] for i in range(n)]


def _karisik_kartlar(k: Konusma, katalog: Katalog, ts: dict, odalar: list[str] | None = None) -> Karar | None:
    """Birden çok oda programı ("2 ya da 3 oda olabilir") ya da hiçbiri ("bilmiyorum sen öner"): evler küçükten büyüğe. Kart kapalıysa None."""
    if not getattr(k, "oncelik_sorulmaz", False) or ts.get("yapi_turu") == "celik":
        return None
    evler = [a for a in katalog.gorunur_adaylar() if a.get("yapi_turu", "prefabrik") != "celik" and int(a.get("kat") or 1) == 1 and SC._f(a.get("katalog_m2"))
             and (not odalar or a.get("oda_programi") in odalar)]
    evler = SC.tek_plan(evler)
    if len(evler) < 2:
        return None
    sirali = [{**a, "sira": i, "puan": None, "hesap": ""} for i, a in enumerate(_yayili(evler), 1)]
    ad = " ve ".join(SC.oda_adi(o) for o in odalar) + " " if odalar else ""
    ilk = f"{ad + 'için ' if ad else ''}{len(evler)} ev planımız var. Küçükten büyüğe {len(sirali)} örnek aşağıda. Oda sayısı ya da m² yazarsanız daraltırım." if len(evler) > len(sirali) else \
          f"{ad[:1].upper() + ad[1:]}evler küçükten büyüğe aşağıda."
    return _secenekler(k, katalog, ts, uygun=sirali, ilk=ilk, gerekce_on="oda sayısı kesin değil: ")


def _oda_kartlari(k: Konusma, katalog: Katalog, ts: dict, metin: str | None) -> Karar | None:
    """Oda programı belli, m² yazılmamış ("3 oda 1 salon"): kayan kart açıkken m² sorulmaz; o oda programının evleri küçükten büyüğe
    gösterilir. "çok büyük olmasın", "ekonomik" denirse en küçükleri. Kart kapalıysa ya da ev yoksa None (bugünkü soru)."""
    if not getattr(k, "oncelik_sorulmaz", False) or ts.get("yapi_turu") == "celik":
        return None
    evler = SC.tek_plan([a for a in katalog.gorunur_adaylar() if a.get("oda_programi") == ts["oda_programi"]
                         and a.get("yapi_turu", "prefabrik") != "celik" and int(a.get("kat") or 1) == int(ts.get("kat_sayisi") or 1)])
    ver = SCV.veranda_sozu(metin) or {True: "verandali", False: "verandasiz"}.get((ts.get("veranda") or {}).get("istiyor")) if getattr(k, "istek_notu", False) else None
    if ver:                                                    # "verandasız 2+1 istiyorum" (canlı, 27 Aralık 2026 04:06)
        evler = [a for a in evler if ((SC._f(a.get("veranda_m2")) or 0) > 0 and SC.acik_alan_adi(a) == "veranda") == (ver == "verandali")] or evler
    if len(evler) < (1 if getattr(k, "istek_notu", False) else 2):
        return None
    s = CO.norm(metin)
    kucuk = bool(re.search(r"\bbuyuk (?:olma\w*|istemiyor\w*)|\bkucuk\w*|\bekonomik\w*|\bucuz\w*|\butce\w*|\bbutce\w*", s))
    n, oda = len(evler), {"verandali": "verandalı ", "verandasiz": "verandasız "}.get(ver, "") + SC.oda_adi(ts["oda_programi"])
    evler = sorted(evler, key=lambda a: (SC._f(a.get("katalog_m2")) or 0, str(a["kod"])))
    sirali = evler[:KART_EN_COK] if kucuk else _yayili(evler)
    ilk = (f"{n} {oda} ev planımız var." if n > len(sirali) and not getattr(k, "istek_notu", False) else f"{oda[:1].upper() + oda[1:]} için {n} ev planımız var.") + \
          (f" En küçük {len(sirali)} ev aşağıda." if kucuk and n > len(sirali) else f" Küçükten büyüğe {len(sirali)} örnek aşağıda." if n > len(sirali) else "") + \
          (" m² yazarsanız o ölçüdeki evleri gösteririm." if n > len(sirali) else "")
    for i, a in enumerate(sirali, 1):
        sirali[i - 1] = {**a, "sira": i, "puan": None, "hesap": ""}
    return _secenekler(k, katalog, ts, uygun=sirali, ilk=ilk, gerekce_on="oda belli, m² yok: ")


_KAT_SORUSU = re.compile(r"\b(?:kac kat\w*|(?:iki|2|tek|cift) kat(?:li|lı)? m[iı]\w*|dubleks m[iı]\w*)(?! (?:yap|ol|cevir))")


def _gosterilen_oda(k: Konusma, katalog: Katalog) -> str | None:
    """Açık planın ya da açık kartların ortak oda programı; farklıysa None."""
    if _acik_plan_var(k):
        return (_soruda_ev(k, None, katalog)[1] or {}).get("oda_programi")
    oda = {(katalog.aday(a["kod"]) or a).get("oda_programi") for a in (k.d.get("secenek_seti") or {}).get("adaylar") or []}
    return oda.pop() if len(oda) == 1 else None


_KULUBE = re.compile(r"\b(?:\w+ )?kulube\w*|\bbufe\w*|\bguvenlik nokta\w*")


_BASKA_BINA = re.compile(r"\b(yemekhane|yatakhane|kogus|santiye binasi|derslik|okul|kres|mescit|cami|sosyal tesis|depo|ambar|market|dukkan|magaza|restoran|kafeterya|kafe|cafe|klinik|"
                         r"saglik ocagi|ahir|kumes|garaj|showroom|hangar|otel|motel|pansiyon|apart)(?:si|yi|i|a|ya|ye|e|imiz|im)?\b")
_BINA_ADI = {"kogus": "Koğuş", "santiye binasi": "Şantiye binası", "dukkan": "Dükkân", "magaza": "Mağaza", "kres": "Kreş", "kumes": "Kümes", "ahir": "Ahır", "saglik ocagi": "Sağlık ocağı"}


def _en_kucuk_m2(katalog: Katalog) -> float:
    return min((SC._f(a.get("katalog_m2")) for a in katalog.gorunur_adaylar() if a.get("yapi_turu", "prefabrik") != "celik" and SC._f(a.get("katalog_m2"))), default=0.0)


_LISTE_SOZU = re.compile(r"\b(?:var|varmi|goster\w*|at|atin|atar|gonder\w*|yolla\w*|gorelim|gorebil\w*|lazim|isti\w*|bak\w*|olsun|olur|ariyo\w*)\b")


def _evsiz_soru(k: Konusma, t: Talep, metin: str | None, katalog: Katalog, set_acik: bool) -> tuple[Talep, Karar | None] | None:
    """Açık plan yokken gelen soru ("soru" ya da "diğer" okunan): "peki 40 metre 1+1 var mı" talep sayılır; "en yakın ne var elinizde",
    "küçük evlerin resmini at" evleri getirir; "bişey sorcam" karşılık alır (canlı, 27 Aralık 2026 04:52–04:54: üç mesaja aynı fiyat cümlesi)."""
    s = CO.norm(metin)
    if SCV.soracak(metin):
        return t, _bitir(k, Karar(eylem="cevapla", gerekce="bayi soru soracağını yazdı", mesaj="Buyurun, sorunuzu yazın."))
    if set_acik:
        evler = [katalog.aday(a["kod"]) or a for a in k.d["secenek_seti"].get("adaylar") or []]
        if SCV.ev_listesi_istegi(metin) and SCV.kucuk_istek(metin) and min((SC._f(a.get("katalog_m2")) or 999 for a in evler), default=0) > _en_kucuk_m2(katalog) \
                and (kr := _baska_evler(k, katalog, "en_kucuk")) is not None:
            return t, kr
        if evler and re.search(r"\bveranda\w*", s) and re.search(r"\bkac (?:tane\w*|ev\w*|i)\b|\bkaci\w*|\bkacinda\b", s):      # "verandalı olan kaç tane" (canlı, 27 Aralık 2026)
            uyan = [a for a in evler if (SC._f(a.get("veranda_m2")) or 0) > 0 and SC.acik_alan_adi(a) == "veranda"]
            k.d["asama"], k.d["son_soru_alani"] = "topluyor", "secenek"
            return t, _bitir(k, Karar(eylem="cevapla", gerekce="kartlarda veranda sayısı", mesaj=f"Yukarıdaki {len(evler)} evden {len(uyan)} tanesi verandalı" + (
                ": " + ", ".join(f"{SC.gosterim(a)} ({_sayi(round(SC._f(a['veranda_m2']), 1))} m² veranda)" for a in uyan) if uyan else "") + ". Beğendiğiniz evin düğmesine basın ya da kodunu yazın."))
        if evler and (SCV.ev_listesi_istegi(metin) or re.search(r"\bbaska(?: ev| plan| model| sey| bisey)?(?:e| ye)? (?:istemi\w*|gerek yok|lazim degil)\b", s)) \
                and not SCV.oda_programlari(metin) and not SCV.m2_sozu(metin):
            k.d["asama"], k.d["son_soru_alani"] = "topluyor", "secenek"
            liste = ", ".join(f"{SC.gosterim(a)} ({_sayi(round(SC._f(a.get('katalog_m2')) or 0))} m²)" for a in evler)
            return t, _bitir(k, Karar(eylem="cevapla", gerekce="evler yukarıda", mesaj=f"Evler yukarıda: {liste}. Beğendiğiniz evin düğmesine basın ya da kodunu yazın."))
        return None
    if t.niyet == "diger" and not re.search(r"\bfiyat\w* (?:sorma\w*|deme\w*|istemi\w*)", s) and (_fiyat_sorusu(metin) or re.search(r"\bkac (?:gun\w*|hafta\w*|ay\w*)\b|\bne zaman (?:teslim|gelir|biter|hazir)\w*", s)):
        return t.model_copy(update={"niyet": "soru"}), None
    ts = dict(k.d.get("taslak") or {})
    if ts.get("yapi_turu") == "celik" or not _LISTE_SOZU.search(s) and not SCV.ev_listesi_istegi(metin):
        return None
    odalar, m2 = SCV.oda_programlari(metin), SCV.m2_sozu(metin)
    oda = t.oda_programi or (odalar[0] if len(odalar) == 1 else None)
    alan = t.alan_m2 or (round((m2[0] + m2[1]) / 2, 1) if m2 else None)
    if (oda and re.search(r"\d\s*\+\s*\d|\boda\w*", s + " " + (metin or ""))) or (alan and re.search(r"\d", metin or "")):
        return t.model_copy(update={"niyet": "yeni_talep", "oda_programi": oda, "alan_m2": alan}), None
    if SCV.ev_listesi_istegi(metin) or SCV.kucuk_istek(metin):
        if SCV.kucuk_istek(metin) and (kr := _baska_evler(k, katalog, "en_kucuk")) is not None:
            return t, kr
        if ts.get("alan_m2"):
            return t, _hazir_plan_yok(k, katalog, ts, metin, float(ts["alan_m2"]))
        if (kr := _karisik_kartlar(k, katalog, ts, None)) is not None:
            return t, kr
    return None


def _hazir_plan_yok(k: Konusma, katalog: Katalog, ts: dict, metin: str | None, m2: float | None) -> Karar:
    """Kayıttaki evlerin hiçbiri bu ölçüye yakın değil ("bahçeye bekçi kulübesi 3e 4", "300 m² 6+1"; canlı, 27 Aralık 2026 02:43: "hazır
    yerleşim şablonu yok" ile konuşma bitiyordu). Talep Lokman'a iletilir, en yakın üç ev gösterilir ve çizim istenir: akış sürer."""
    evler = SC.tek_plan([a for a in katalog.gorunur_adaylar() if a.get("yapi_turu", "prefabrik") != "celik" and SC._f(a.get("katalog_m2"))])
    oda = ts.get("oda_programi") if m2 is None else None
    if oda and int(str(oda).split("+")[0]) >= 4:                # "7+1 ev": en küçükler değil, en büyükler yakındır
        evler = sorted(evler, key=lambda a: (-(SC._f(a["katalog_m2"]) or 0), str(a["kod"])))[:SC.EN_COK_GORSEL]
    else:
        evler = sorted(evler, key=lambda a: (abs(SC._f(a["katalog_m2"]) - (m2 or 0.0)), str(a["kod"])))[:SC.EN_COK_GORSEL]
    ne = f"{_sayi(m2)} m²" if m2 is not None else "Tek odalı ev" if SC.oda_adi(oda) == "tek oda" else f"{oda} ev" if oda else "Bu yapı"
    k.patrona_soru = (metin or "").strip() or f"{ne} talep"
    if _set_acik(k) and evler and [str(a["kod"]) for a in evler] == [str(a["kod"]) for a in (k.d["secenek_seti"].get("adaylar") or [])]:
        k.d["asama"], k.d["son_soru_alani"] = "topluyor", "secenek"                   # aynı evler ikinci kez gönderilmez
        return _bitir(k, Karar(eylem="cevapla", gerekce="hazır plan yok: ek söz Lokman'a iletildi",
                               mesaj="Notunuzu Lokman Bey'e ilettim. Yukarıdaki evler duruyor; beğendiğiniz varsa düğmesine basın."))
    ilk = f"{ne} için hazır planımız yok. Talebinizi Lokman Bey'e ilettim. Elinizde çizim varsa fotoğrafını gönderin. En yakın evlerimiz aşağıda."
    kr = _secenekler(k, katalog, ts, uygun=[{**a, "sira": i, "puan": None, "hesap": ""} for i, a in enumerate(evler, 1)], gerekce_on="hazır plan yok, en yakın: ", ilk=ilk) if evler else None
    return kr or _bitir(k, Karar(eylem="cevapla", gerekce="hazır plan yok: Lokman'a iletildi", mesaj=ilk.replace(" En yakın evlerimiz aşağıda.", "")))


def _acik_tur_celik(k: Konusma, katalog: Katalog) -> bool:
    """Açık planın ya da kartların yapı türü çelik mi."""
    ie = k.d.get("son_is_emri") or {}
    if ie:
        return (ie.get("yapi") or {}).get("sistem") == "celik"
    a = next(iter((k.d.get("secenek_seti") or {}).get("adaylar") or []), {})
    return ((katalog.aday(a.get("kod")) or a).get("yapi_turu") or (k.d.get("taslak") or {}).get("yapi_turu")) == "celik"


def _baska_evler(k: Konusma, katalog: Katalog, yon: str, baska_oda: str | None = None, celik: bool | None = None) -> Karar | None:
    """"daha küçüğü yok mu", "daha büyük var mı", "başka ev göster": açık set ya da açık planla aynı oda programı ve yapı türünden, henüz
    gösterilmemiş evler. Yoksa bayiye açıkça söylenir. Açık plan kapanmaz: bayi yeni ev seçince kapanır."""
    ts = dict(k.d.get("taslak") or {})
    ie = k.d.get("son_is_emri") or {}
    st = k.d.get("secenek_seti") or {}
    acik = [katalog.aday(a.get("kod")) or a for a in st.get("adaylar") or []] if st.get("durum") == "acik" and st.get("tur") != "cati_varyanti" else []
    plan = (katalog.aday(Katalog.taban_kod((ie.get("talep") or {}).get("kaynak") or ""))
            or katalog.aday(Katalog.taban_kod((ie.get("yapi") or {}).get("kod") or ""))) if ie else None      # çelikte kaynak "aday KT12" yazar
    kaynak = acik or ([plan] if plan else [])
    oda = ts.get("oda_programi") or (kaynak[0].get("oda_programi") if kaynak else None)
    uc = yon in ("en_kucuk", "en_buyuk")                        # "en küçük eviniz hangisi": oda yazılmadıysa bütün evler
    ver = yon in ("verandali", "verandasiz", "genis_veranda")   # "bu boyda verandalı ev var mı": aynı oda sayısı, yakın m² başta
    if yon == "tur" and not oda:
        return None
    if not uc and yon != "tur" and (not oda or baska_oda == oda and not ver):
        return None
    oda = baska_oda if uc else (baska_oda or oda)
    celik_mi = celik if celik is not None else (kaynak[0].get("yapi_turu") == "celik") if kaynak else ts.get("yapi_turu") == "celik"
    m2 = [SC._f(a.get("katalog_m2")) for a in kaynak if SC._f(a.get("katalog_m2")) is not None] or \
         ([float(ts["alan_m2"])] if ts.get("alan_m2") else [])
    evler = SC.tek_plan([a for a in katalog.gorunur_adaylar() if (uc and not oda or a.get("oda_programi") == oda)
                         and (a.get("yapi_turu", "prefabrik") == "celik") == celik_mi and SC._f(a.get("katalog_m2")) is not None])
    gosterilen = _gosterilen_kodlar(k)
    yeni = [a for a in evler if str(a["kod"]).upper() not in gosterilen]
    oda_yazi = (SC.oda_adi(oda) if oda else "") + (" çelik" if celik_mi else "")
    al = lambda a: SC._f(a["katalog_m2"])
    if uc:
        secilen = sorted(evler, key=lambda a: (al(a) if yon == "en_kucuk" else -al(a), str(a["kod"])))[:5]
        yok = f"{oda_yazi.strip() or 'Bu tipte'} evimiz yok."
        ilk = f"En {'küçük' if yon == 'en_kucuk' else 'büyük'}{(' ' + oda_yazi.strip()) if oda_yazi.strip() else ''} evlerimiz aşağıda."
    elif yon == "tur":                                          # çelikten prefabriğe ya da prefabrikten çeliğe: aynı oda sayısı, yakın m² başta
        orta = sum(m2) / len(m2) if m2 else 0.0
        secilen = sorted(evler, key=lambda a: (abs(al(a) - orta), str(a["kod"])))[:KART_EN_COK]
        ad = f"{SC.oda_adi(oda)} {'çelik' if celik_mi else 'prefabrik'}"
        yok, ilk = f"Hazır {ad} evimiz yok.", f"{ad[:1].upper() + ad[1:]} evler aşağıda. m²'si en yakın olan başta."
    elif ver:
        orta = sum(m2) / len(m2) if m2 else 0.0
        genis = max((SC._f(a.get("veranda_m2")) or 0 for a in kaynak), default=0) if yon == "genis_veranda" else 0
        var = lambda a: (SC._f(a.get("veranda_m2")) or 0) > genis and SC.acik_alan_adi(a) == "veranda" if yon != "verandasiz" else not (SC._f(a.get("veranda_m2")) or 0) > 0
        kodu = plan and str(plan["kod"]).upper()
        secilen = sorted([a for a in evler if var(a) and str(a["kod"]).upper() != kodu], key=lambda a: (abs(al(a) - orta) if m2 else al(a), str(a["kod"])))[:KART_EN_COK]
        ad = f"{dict(verandali='Verandalı', verandasiz='Verandasız', genis_veranda='Verandası daha büyük')[yon]} {oda_yazi}"
        yok, ilk = f"{'Başka ' + ad.lower() if plan and var(plan) else ad} evimiz yok.", f"{ad} evler aşağıda." + (" m²'si en yakın olan başta." if m2 else "")
    elif baska_oda and yon == "baska":
        orta = sum(m2) / len(m2) if m2 else 0.0
        secilen = sorted(yeni, key=lambda a: (abs(al(a) - orta), str(a["kod"])))[:KART_EN_COK]
        yok, ilk = f"{oda_yazi} evimiz yok.", f"{oda_yazi} evler aşağıda."
    elif yon == "kucuk":
        sinir = min(m2) if m2 else None
        secilen = sorted([a for a in yeni if sinir is None or al(a) < sinir], key=lambda a: (-al(a), str(a["kod"])))[:KART_EN_COK]
        yok, ilk = f"Daha küçük {oda_yazi} evimiz yok.", f"Daha küçük {oda_yazi} evler aşağıda."
    elif yon == "buyuk":
        sinir = max(m2) if m2 else None
        secilen = sorted([a for a in yeni if sinir is None or al(a) > sinir], key=lambda a: (al(a), str(a["kod"])))[:KART_EN_COK]
        yok, ilk = f"Daha büyük {oda_yazi} evimiz yok.", f"Daha büyük {oda_yazi} evler aşağıda."
    else:
        orta = float(ts["alan_m2"]) if ts.get("alan_m2") else (sum(m2) / len(m2) if m2 else 0.0)
        secilen = sorted(yeni, key=lambda a: (abs(al(a) - orta), str(a["kod"])))[:KART_EN_COK]
        yok, ilk = f"Başka {oda_yazi} evimiz yok; hepsini gösterdim.", f"Başka {oda_yazi} evler aşağıda."
    if not secilen:
        oneri = "Başka oda sayısı yazabilirsiniz (örn. \"2+1\")." if oda != "2+1" else "Başka oda sayısı yazabilirsiniz (örn. \"3+1\")."
        return _bitir(k, Karar(eylem="cevapla", gerekce="başka ev yok", mesaj=f"{yok} {oneri}"))
    if ie:                                                     # yeni ev aranıyor: seçim bu setten yeni talep olur; eski plan "Planlarım"da durur
        eski = {a: ts[a] for a in ("musteri", "bina_ozellikleri", "ozel_istekler") if ts.get(a)}
        gecmis_set = [st] if st.get("adaylar") else []
        no = f"{ie.get('is_emri_no')} r{int(ie.get('revizyon') or 1):02d}"
        eski_setler = [*(k.d.get("eski_setler") or []), *gecmis_set, {"durum": "eskidi", "adaylar": [{"kod": a["kod"]} for a in kaynak]}][-5:]
        k.sifirla()
        k.d["eski_setler"], k.d["asama"] = eski_setler, "topluyor"
        k.d["taslak"] = {**eski, **({"oda_programi": oda} if oda else {}), **({"yapi_turu": "celik"} if celik_mi else {})}
        k.not_dus("kural", f"açık plan varken başka ev istendi ({yon}): {no} kapandı")
        ts = k.d["taslak"]
    else:
        ts.pop("alan_m2", None)
        for a in ("alan_m2", "katalog_kodu", *(("dis_olcu", "pano") if uc else ())):
            k.d["taslak"].pop(a, None); ts.pop(a, None)
        k.d["taslak"]["oda_programi"] = oda
    secilen = [{**a, "sira": i, "puan": None, "hesap": ""} for i, a in enumerate(secilen, 1)]
    return _secenekler(k, katalog, {**ts, "oda_programi": oda}, uygun=secilen, ilk=ilk, gerekce_on=f"{yon} ev istendi: ")


def _soruda_ev(k: Konusma, metin: str | None, katalog: Katalog) -> tuple[dict | None, dict | None]:
    """Sorunun evi: mesajda yazılı tek ev kodu, yoksa açık plan. Dönen (İş Emri, ev kaydı)."""
    kodlar = SCV.kodlar(metin, katalog)
    if len(kodlar) == 1:
        a = kodlar[0]
        yol = katalog.sablon_yolu(a["kod"]) if a.get("motor") != "genel" else None
        return (json.loads(yol.read_text(encoding="utf-8")) if yol is not None else None), a
    if _acik_plan_var(k):
        ie = k.d["son_is_emri"]
        return ie, katalog.aday((ie.get("talep") or {}).get("kaynak")) or katalog.aday((ie.get("yapi") or {}).get("kod"))     # çelikte kaynak "aday KT12" yazar
    a = _karttaki_ev(k, metin)
    if a is not None:
        return _soruda_ev(k, str(a["kod"]), katalog)
    return None, None


_KART_SIRASI = (re.compile(r"\b(?:ilk(?:i|inde\w*|inin|indeki\w*)?|birinci\w*|soldaki\w*)\b|(?<![\d+])1\s*\."), re.compile(r"\bikinci\w*|(?<![\d+])2\s*\."), re.compile(r"\bucuncu\w*|(?<![\d+])3\s*\."),
                re.compile(r"\bdorduncu\w*|(?<![\d+])4\s*\."))


def _karttaki_ev(k: Konusma, metin: str | None) -> dict | None:
    """Kartlar açıkken sorunun evi: "ilkindeki sundurma ne kadar" → 1. kart; "sonuncusu" → son kart; tek kart varsa o. Belirsizse None."""
    if not getattr(k, "istek_notu", False) or not _set_acik(k) or not metin:
        return None
    adaylar = sorted((k.d.get("secenek_seti") or {}).get("adaylar") or [], key=lambda a: a.get("sira") or 0)
    s = _sozcuk_norm(metin)
    sira = {i for i, rx in enumerate(_KART_SIRASI, 1) if rx.search(s)} | ({len(adaylar)} if re.search(r"\b(?:son(?:uncu\w*|daki\w*)|sagdaki\w*)\b", s) else set())
    if len(adaylar) == 1 and not sira:
        return adaylar[0]
    if _ilk_son_kartlar(metin, adaylar):
        return None
    if (konumlu := _konumlu_kart(metin, adaylar)) is not None:                # "ortadakinin mutfağı ayrı mı" (yerel deneme, 27 Aralık 2026)
        return konumlu
    if not sira and len(kodla := _kart_numarasi(metin, adaylar)) == 1:       # "48 in salonu kaç metrekare" (canlı, 27 Aralık 2026 03:02)
        return kodla[0]
    return next((a for a in adaylar if a.get("sira") == next(iter(sira))), None) if len(sira) == 1 else None


_RICA_SORUSU = re.compile(r"\b\w+(?:[aeiu]r|[ae]bilir) (?:misin|misiniz|musun|musunuz|miyiz|miyim|muyuz|muyum)\b")


def _kart_evi_sorusu(metin: str | None, adaylar: list[dict]) -> bool:
    """Mesaj bir kart evinin odasını, alanını ya da çatısını mı soruyor ("16 numaralıda banyo pencereli mi", "48 in salonu kaç metrekare")?
    "9 numaralıyı ayna yapıp gönderir misin" istektir."""
    s = CO.norm(metin)
    # "33 ün mutfağı küçük": soru biçiminde değildir ama o evin odası konuşuluyor; m²'si yazılır
    soru = _soru_cumlesi(metin or "") or bool(re.search(r"\b(?:kucuk|dar|buyuk|genis)(?:mus|mis)?\b", s)) and len(s.split()) <= 6 and not _ISTIYOR.search(s)
    return len(_kart_numarasi(metin, adaylar)) == 1 and soru and not _RICA_SORUSU.search(s) and not _fiyat_sorusu(metin) \
        and bool(SCV.konular(metin) or SCV.oda_ozelligi(metin) or SCV.pencereli_oda(metin))


def _kart_numarasi(metin: str | None, adaylar: list[dict]) -> list[dict]:
    """Mesajda kod numarasıyla anılan kart evleri: "48 in salonu" → PA-48. Ölçü ve m² sayıları kod değildir."""
    s = CO.norm(re.sub(r"\d+(?:[.,]\d+)?\s*(?:m2|m²|mt2|metre|lik|lık|cm|x)\w*|\d\s*\+\s*\d", " ", metin or "", flags=re.I))
    sayilar = {int(x) for x in re.findall(r"(?<![\d.,])\d{1,3}(?![\d.,])", s)}
    return [a for a in adaylar if (m := re.search(r"(\d+)[A-Z]?$", str(a.get("kod") or ""))) and int(m.group(1)) in sayilar]


_EN_ODALI = re.compile(r"\b(?:salon|mutfa|banyo|wc|tuvalet|veranda|teras|sundurma|hol|yatak)\w*(?: oda\w*)? en (?:buyu|kucu|genis|dar|ferah)\w*|\ben (?:buyu|kucu|genis|dar|ferah)\w* (?:salon|mutfa|banyo|veranda|teras|yatak)\w*")


def _oda_ozellikli_evler(k: Konusma, evler: list[dict], katalog: Katalog, ad: str, bul, son: str) -> Karar:
    """Kartlardaki evlerden sorulan odayı taşıyanlar; hiçbirinde yoksa aynı oda sayısındaki öteki evlerin kodları."""
    uyan = SCV.odali_evler(evler, bul)
    if uyan and len(uyan) == len(evler) > 1:
        mesaj = f"Gösterdiğim evlerin hepsi {ad}."
    elif uyan:
        mesaj = f"{ad[:1].upper() + ad[1:]} evler: " + ", ".join(f"{SC.gosterim(a)} ({x})" for a, x in uyan) + "."
    else:
        programlar, turler = {a.get("oda_programi") for a in evler}, {str(a.get("yapi_turu") or "prefabrik") for a in evler}
        oteki = SCV.odali_evler([a for a in katalog.gorunur_adaylar() if a.get("oda_programi") in programlar and str(a.get("yapi_turu") or "prefabrik") in turler], bul)
        oteki.sort(key=lambda x: abs(float(x[0].get("katalog_m2") or 0) - float(evler[0].get("katalog_m2") or 0)))
        mesaj = f"Gösterdiğim evlerde {ad} ev yok." + (" Öteki evlerimizden: " + ", ".join(f"{SC.gosterim(a)} ({_m2_metni(a)})" for a, _ in oteki[:3]) + "." if oteki else "")
        if not oteki:
            return _bitir(k, Karar(eylem="cevapla", gerekce="istenen odalı ev yok", mesaj=mesaj + " Yukarıdaki evler duruyor."))
    return _bitir(k, Karar(eylem="cevapla", gerekce=f"kart evlerinden {ad} olanlar", mesaj=mesaj + son))


def _kart_sorusu(k: Konusma, metin: str | None, katalog: Katalog) -> Karar | None:
    """Kartlar açıkken ev adı yazılmadan gelen soru (canlı, 27 Aralık 2026 02:18: fiyat cümlesi geliyordu): "ikisinin farkı ne", "hangisi daha
    büyük" kart evlerinin farkıyla, "bunlarda wc ayrı mı" her kartın kendi kaydıyla cevaplanır; başka soru Lokman'a gider. Kartlar açık kalır."""
    evler = [katalog.aday(a["kod"]) or a for a in sorted((k.d.get("secenek_seti") or {}).get("adaylar") or [], key=lambda a: a.get("sira") or 0)]
    son = " Beğendiğiniz evin düğmesine basın ya da kodunu yazın."
    s = CO.norm(metin)
    anilan = _kart_numarasi(metin, evler)
    if not anilan and (konumlu := _konumlu_kart(metin, evler)) is not None:
        anilan = [konumlu]
    elif not anilan:
        anilan = _ilk_son_kartlar(metin, evler)
    if len(anilan) > 1 and re.search(r"\bfark\w*|\bkiyas\w*|\bkarsilas\w*", s) and (oz := SCV.oda_ozelligi(metin)) is not None and all(a.get("katalog_m2") for a in anilan):       # fark ve oda aynı mesajda
        uyan = SCV.odali_evler(anilan, oz[1])
        ek = f"{oz[0][:1].upper() + oz[0][1:]} olan: " + ", ".join(SC.gosterim(a) for a, _ in uyan) + "." if uyan else f"Bu evlerde {oz[0]} olan yok."
        return _bitir(k, Karar(eylem="cevapla", gerekce="kart evlerinin farkı ve odası", mesaj=SCV.karsilastir(*anilan[:6]) + "\n" + ek + son))
    if (sirali := SCV.oda_siralamasi(metin, evler)):             # "salonu en geniş hangisi" (canlı, 27 Aralık 2026 03:04)
        return _bitir(k, Karar(eylem="cevapla", gerekce="kart evleri oda alanına göre", mesaj=sirali + son))
    if (oz := SCV.oda_ozelligi(metin)) is not None:              # "mutfağı ayrı olan var mı bunlardan" (canlı, 27 Aralık 2026 03:03)
        return _oda_ozellikli_evler(k, anilan or evler, katalog, *oz, son)
    evler = anilan if len(anilan) > 1 else evler              # "23 ile 44 aynı gibi ne farkediyo" (canlı, 27 Aralık 2026 02:47): yalnız o iki ev
    if len(evler) > 1 and (len(anilan) > 1 and re.search(r"\bm[iu]\b.*\bm[iu]\b", s) or re.search(r"\bfark\w*|\bkiyas\w*|\bkarsilas\w*|\bhangisi\w* (?:daha )?(?:buyuk|kucuk|genis|ferah)\w*", s)) and all(a.get("katalog_m2") for a in evler):
        return _bitir(k, Karar(eylem="cevapla", gerekce="kart evlerinin farkı", mesaj=SCV.karsilastir(*evler[:6]) + "\n" + son.strip()))
    if 1 < len(evler) <= (6 if SCV.konular(metin) == ["oda"] else 3) and SCV.konular(metin) and not SCV.bilinmeyen_konu(metin):
        satirlar = []
        for a in evler:
            c = SCV.cevapla(metin, *_soruda_ev(k, str(a["kod"]), katalog), standart="")
            if c is None or c[1]:
                break
            satirlar.append(f"{SC.gosterim(a)}: {c[0]}")
        if len(satirlar) == len(evler) and len({x.split(": ", 1)[1] for x in satirlar}) > 1:
            return _bitir(k, Karar(eylem="cevapla", gerekce="soru: kart evlerinin kaydından cevap", mesaj="\n".join(satirlar) + "\n" + son.strip()))
    return None


def _resim_yaniti(k: Konusma, tur: str, metin: str | None, acik_plan: bool, set_acik: bool) -> Karar:
    """"bu evin dıştan resmi yok mu", "3 boyutlu görebilir miyim", "yapılmış hali var mı" (canlı, 27 Aralık 2026 04:14, 04:30). Dört cephe ön onay
    planının PDF'indedir (resimde yalnız kat planı var); botun gönderemediği resim Lokman'a iletilir. Açık plan ve kartlar durur."""
    yok = SCV.RESIM_YOK.get(tur, "")
    if yok:
        k.patrona_soru = (metin or "").strip()
        yok += " İsteğinizi Lokman Bey'e ilettim. "
    if acik_plan:
        dort = {"cad": "Plan ve dört cephe yukarıdaki PDF'te var.",
                "kucuk": "Resme dokunun, resim büyür. Kat planının büyüğü yukarıdaki PDF'tedir.",
                "baski": "Baskı için yukarıdaki PDF'i kullanın. PDF'te kat planı ve evin dört cephesi var. PDF'i yeniden istiyorsanız \"planı tekrar gönder\" yazın."}.get(
                    tur, "Evin dört cephesi yukarıdaki PDF'te var: ön, arka, sol, sağ.")
        return _bitir(k, Karar(eylem="cevapla", gerekce=f"resim sorusu: {tur}", mesaj=yok + dort, butonlar=_plan_dugmeleri(k.d["son_is_emri"])))
    if set_acik and tur == "kucuk":
        ilk = SC.gosterim(k.d["secenek_seti"]["adaylar"][0]) if k.d["secenek_seti"].get("adaylar") else "PA-54"
        return _bitir(k, Karar(eylem="cevapla", gerekce="resim sorusu: kucuk", mesaj=f"Resme dokunun, resim büyür. Evin büyük planı için kodunu yazın (örn. \"{ilk}\")."))
    if set_acik:
        return _bitir(k, Karar(eylem="cevapla", gerekce=f"resim sorusu: {tur}", mesaj=yok + "Ön onay planının PDF'inde evin dört cephesi var. Beğendiğiniz evin düğmesine basın; planı hemen gönderirim."))
    return _bitir(k, Karar(eylem="cevapla", gerekce=f"resim sorusu: {tur}", mesaj=yok + "Evlerin çizimlerini gösterebilirim. \"evler\" yazın ya da oda sayısını yazın (örn. \"2+1\")."))


def _teslim_sorusu(metin: str | None) -> bool:
    return bool(re.search(r"\b(?:teslim\w*|kac gun\w*|kac hafta\w*|kac ay\w*|ne zaman|sure\w*)\b", CO.norm(metin)))


_GERI_AL_PENCERE = re.compile(r"\b(?:onceki|eski|ilk) (?:hal\w*|sekl\w*|sekil\w*|durum\w*)\b|\bgeri al\w*|\beskisi gibi\b|\beski(?:si|sine)? (?:don\w*|kalsin|olsun)\b")
_GERI_AL = re.compile(r"\b(?:(?:onceki|bir onceki|eski|ilk) (?:hal\w*|plan\w*|sekl\w*|sekil\w*|durum\w*|cizim\w*)\b.*\b(?:don\w*|al\w*|getir\w*|kalsin|olsun|gec\w*|iyi\w*|guzel\w*)"
                      r"|geri al\w*|(?:degisikli\w+|yaptigimizi) (?:geri|iptal)\w*|eskisi gibi (?:kalsin|olsun)|eskisi (?:daha )?(?:iyi\w*|guzel\w*)|r ?0?[1-9] (?:\w+ ){0,3}(?:don\w*|iyi\w*|guzel\w*|kalsin|olsun|gec\w*))\b")


_ANLAMADI = re.compile(r"^(?:abi |hocam |ya |pardon |kusura bakma\w* )*(?:anlamadim|anlayamadim|anlamadik|ne demek\w*|nasil yani|nasil yazacagim|ne yazacagim|ne yazayim|o ne|bu ne|ne diyorsun\w*|ne soruyorsun\w*)\b")
_SORU_ACIKLAMA = {
    "oda_programi": "Evin oda sayısını soruyorum. \"2+1\" iki yatak odası ve bir salondur. Kaç oda istiyorsunuz?",
    "dis_olcu": "Evin büyüklüğünü soruyorum. m² yazmanız yeterli (örn. \"80 m2\").",
    "model_veya_olcu": "Evin büyüklüğünü soruyorum. m² yazmanız yeterli (örn. \"80 m2\").",
    "secenek": "Resimdeki evlerden birini seçmenizi istiyorum. Beğendiğiniz evin düğmesine basın ya da kodunu yazın.",
    "pencere_mahal": "Hangi odanın penceresi değişecek, onu soruyorum. Odanın düğmesine basın ya da adını yazın.",
    "pencere_secim": "Bu odada birden çok pencere var. Hangisi değişecek, onu soruyorum. Düğmesine basın.",
    "pencere_olcu": "Pencerenin yeni ölçüsünü soruyorum: en x boy, santimetre (örn. \"120x120\").",
    "pencere_islem": "Eldeki pencerenin ölçüsü mü değişecek, yeni bir pencere mi eklenecek, onu soruyorum. \"değiştir\" ya da \"ekle\" yazın.",
    "revizyon_ne": "Planda neyi değiştireceğimi soruyorum. Tek cümle yazın (örn. \"mutfak penceresi 120x120 olsun\").",
}


def _soruyu_acikla(k: Konusma, t: Talep, metin: str | None) -> Karar | None:
    """"anlamadım ne demek bu" (canlı, 27 Aralık 2026 03:00: fiyat cümlesi geliyordu): askıdaki soru sade sözle yeniden yazılır, düğmeleri durur."""
    alan = k.d.get("son_soru_alani")
    if getattr(k, "istek_notu", False) and _acik_plan_var(k) and k.d.get("asama") == "onay_bekliyor" and not k.d.get("cati_adimi") and not k.d.get("standart_adimi") \
            and t.niyet in ("soru", "diger") and not _icerikli(t) and len((metin or "").split()) <= 7 and _ANLAMADI.search(CO.norm(metin)):
        return _bitir(k, Karar(eylem="cevapla", gerekce="plan adımı açıklandı", butonlar=_plan_dugmeleri(k.d["son_is_emri"]),
                               mesaj="Planınızın resmi ve PDF'i yukarıda. Uygunsa \"Onayla\" düğmesine basın. Değişiklik varsa tek cümleyle yazın "
                                     "(örn. \"mutfak penceresi 120x120 olsun\")."))
    if not getattr(k, "istek_notu", False) or alan not in _SORU_ACIKLAMA or t.niyet not in ("soru", "diger") or _icerikli(t) or len((metin or "").split()) > 7 \
            or not _ANLAMADI.search(CO.norm(metin)):
        return None
    st = k.d.get("secenek_seti") or {}
    dugmeler = {"pencere_mahal": (k.d.get("pencere_mahal_sorusu") or {}).get("butonlar"), "pencere_secim": (k.d.get("pencere_secim") or {}).get("butonlar"),
                "oda_programi": [{"id": f"q:oda_programi:{o}", "baslik": o} for o in SCV.ONERI_ODALARI],
                "secenek": [{"id": f"s:{st.get('id')}:{a['kod']}", "baslik": f"{a.get('sira')}. {SC.gosterim(a)}"[:20]} for a in st.get("adaylar") or []][:3]
                if len(st.get("adaylar") or []) <= 3 else None}
    kr = _bitir(k, Karar(eylem="cevapla", gerekce="soru açıklandı", mesaj=_SORU_ACIKLAMA[alan], butonlar=dugmeler.get(alan)))
    k.d["son_soru_alani"] = alan                                # soru askıda kalır: cevabı bu alana yazılır
    k.kaydet()
    return kr


_ODA_SOZU_TOPLU = r"(?:yatak oda\w*|cocuk oda\w*|ebeveyn\w*|oturma oda\w*|banyo\w*|wc\w*|tuvalet\w*|lavabo\w*|salon\w*|mutfa\w*|antre\w*|hol\w*|kiler\w*|giris\w*|oda\w*)(?: [1-9]\b)?"
_HARIC = re.compile(rf"((?:{_ODA_SOZU_TOPLU}(?: ?(?:,|ve|ile|bide|bi de) ?| )?)+)(?:pencere\w* )?(?:haric\w*|disinda\w*|(?:eski\w* |ayni\w* |oldugu )?(?:gibi )?(?:kals\w*|kalac\w*|kali\w*|dursun)|dokunma\w*)")
_TOPLU = re.compile(r"\b(?:butun|tum) (?:pencere|cam)\w*|\b(?:pencere|cam)lar?i?n? (?:hepsi|tumu|tamami)\w*|\b(?:pencere|cam)ler\w* (?:hepsi|tumu|tamami)\w*|\bhepsi\w*\b.*\bpencere\w*|\bher (?:odanin|yerin) pencere\w*")


_CIFT_ODA = re.compile(r"\b(yatak oda|cocuk oda|ebeveyn|oturma oda|oturma alan|yasam alan|banyo|wc|tuvalet|lavabo|salon|mutfa[kg]|antre|hol|kiler|giris)(\w*)(?: ([1-9])(?!\d| ?x)(?: (?:ve|ile) ([1-9])(?!\d| ?x))?)?")
_CIFT_OLCU = re.compile(r"\b(\d{2,3}) ?x ?(\d{2,3})\b")
_CIFT_DOLGU = re.compile(r"\b(?:pencere\w*|cam\w*|olsun|olacak|olur|yap\w*|degis\w*|cevir\w*|ikisi\w*|iki|her|hepsi\w*|de|da|ve|ile|bir|bi|bide|birde|nin|nun|in|un|ki|ni|si|abi|hocam|lutfen|dedim|ya|ama|peki|bu|sefer|tamam|santim|cm|lik|luk|e|a|ye|m[iu]s[iu]n\w*|istiyor\w*|istiyo\w*)\b")
_CIFT_AD = {"yatak oda": r"\byatak|\by\.? ?oda|\bebeveyn", "cocuk oda": r"\bcocuk", "ebeveyn": r"\bebeveyn", "oturma oda": r"\boturma|\bsalon", "oturma alan": r"\boturma|\bsalon|\byasam", "yasam alan": r"\byasam|\bsalon|\boturma",
            "banyo": r"\bbanyo|\bwc", "wc": r"\bwc|\btuvalet|\bbanyo", "tuvalet": r"\bwc|\btuvalet|\bbanyo", "lavabo": r"\bwc|\btuvalet|\bbanyo", "salon": r"\bsalon|\byasam|\boturma",
            "mutfak": r"\bmutfak|\bsalon|\byasam", "mutfag": r"\bmutfak|\bsalon|\byasam", "antre": r"\bantre|\bgiris", "hol": r"\bhol", "kiler": r"\bkiler", "giris": r"\bgiris|\bantre"}


def _oda_olcu_ciftleri(metin: str | None, odalar: list[str]) -> list[tuple[str, str]]:
    """"yatak odalarının pencereleri 120x120 olsun ikisinin de salonunki 200x120" (canlı, 27 Aralık 2026 05:57: ölçü yeniden soruldu, sonra
    "120x120 zaten var, 120x120 yapalım mı" dendi): her odaya kendi ölçüsü. Oda ve ölçü sırayla gelmiyorsa, söz planda tek odaya
    uymuyorsa ya da başka istek varsa [] (bugünkü yol)."""
    s = CO.norm(metin)
    parcalar = sorted([(m.start(), "o", m) for m in _CIFT_ODA.finditer(s)] + [(m.start(), "x", m) for m in _CIFT_OLCU.finditer(s)], key=lambda p: p[0])
    dizi = "".join(p[1] for p in parcalar)
    olculer = {f"{m.group(1)}x{m.group(2)}" for _, tur, m in parcalar if tur == "x"}
    if len(olculer) < 2 or not (re.fullmatch(r"(?:o+x)+", dizi) or re.fullmatch(r"(?:xo+)+", dizi)):
        return []
    if re.search(r"\w", re.sub(r"[^\w]", "", _CIFT_DOLGU.sub(" ", _CIFT_OLCU.sub(" ", _CIFT_ODA.sub(" ", s))))):
        return []

    def bul(m) -> list[str]:
        soz, ek, n1, n2 = m.group(1), m.group(2), m.group(3), m.group(4)
        desenler = _CIFT_AD[soz].split("|")
        cogul = bool(re.match(r"(?:lar|si?lar|s?i?lar)", ek)) or bool(re.search(r"^\W*(?:pencere\w* )?(?:\d+ ?x ?\d+ )?(?:olsun )?(?:her )?iki(?:si|sinin|sini)\b", s[m.end():]))
        if cogul and soz == "yatak oda":
            return [o for o in odalar if re.search(r"\byatak|\by\.? ?oda|\bebeveyn|\bcocuk|^oda(?: \d+)?$", CO.norm(o))]
        uyan = next((u for d in desenler if (u := [o for o in odalar if re.search(d, CO.norm(o))])), [])
        if n1:
            return [o for n in (n1, n2) if n for o in uyan if re.search(rf"\b{n}\b", o)]
        return uyan if cogul or len(uyan) == 1 else []
    ciftler: list[tuple[str, str]] = []
    grup: list[str] = []
    ileri = dizi.startswith("o")
    olcu = None
    for _, tur, m in parcalar:
        if tur == "x":
            olcu = f"{m.group(1)}x{m.group(2)}"
            if ileri:
                ciftler += [(o, olcu) for o in grup]
                grup = []
            continue
        bulunan = bul(m)
        if not bulunan:
            return []
        if ileri:
            grup += bulunan
        else:
            ciftler += [(o, olcu) for o in bulunan]
    adlar = [o for o, _ in ciftler]
    return ciftler if len(adlar) == len(set(adlar)) else []


def _toplu_pencere(k: Konusma, t: Talep, metin: str | None) -> Talep:
    """"pencereleri 120x140 yapalım banyo hariç" (canlı, 27 Aralık 2026 04:12: LLM yalnız "banyo" odasını yazdı, TAM TERSİ çizildi) ve "bütün
    pencereler 120x140 olsun": bayinin sözünden pencereli odaların satırları yazılır. "hariç", "dışındaki", "kalsın" denen oda değişmez; "eskisi
    gibi kalacak" denirse o odanın önceki değişikliği de düşer. Tek ölçü yazılı değilse ve başka oda sözü okunamazsa karışmaz."""
    k.toplu_soz = None
    if not getattr(k, "istek_notu", False) or t.niyet in ("onay", "red") or not _acik_plan_var(k) or t.katalog_kodu:
        return t
    ie, s, olculer = k.d["son_is_emri"], CO.norm(metin), list(_olculer_metin(metin))
    if len(set(olculer)) > 1 and (ie.get("yapi") or {}).get("sistem", "prefabrik") == "prefabrik" \
            and (ciftler := _oda_olcu_ciftleri(metin, [m["ad"] for m in ie["mahaller"] if _oda_pencereleri(ie, m["ad"])])):
        k.toplu_soz = ", ".join(f"{o} penceresi {x} olsun" for o, x in ciftler)
        k.not_dus("kural", "oda ve ölçü çiftleri bayinin sözünden: " + "; ".join(f"{o} {x}" for o, x in ciftler))
        k.d["son_soru_alani"] = None if k.d.get("son_soru_alani") in PENCERE_SORULARI else k.d.get("son_soru_alani")
        return t.model_copy(update={"niyet": "revizyon", "pencereler": [], "ozel_istekler": [], "varyantlar":
                                    [v for v in t.varyantlar if not v.tur.startswith("pencere") and v.tur != "diger"]
                                    + [Varyant(tur="pencere_degistir", aciklama=f"{o} penceresi {x} olsun", parametreler={"mahal": o, "yeni": x, "soz": f"{o} penceresi {x} olsun"}) for o, x in ciftler]})
    if len(set(olculer)) != 1 or (ie.get("yapi") or {}).get("sistem", "prefabrik") != "prefabrik" or re.search(r"\b(?:ekle|kaldir|iptal)\w*", s):
        return t
    haric_m = _HARIC.search(s)
    if not haric_m and not _TOPLU.search(s) and not (t.pencereler or t.varyantlar) and re.search(r"\b(?:pencere|cam)l[ae]r\w*", s) and not re.search(_ODA_SOZU_TOPLU, s):
        return t.model_copy(update={"niyet": "revizyon", "ozel_istekler": [], "varyantlar":           # "pencereler 120x140 olsun": oda sorulur, "Hepsi" de seçenektir
                                    [Varyant(tur="pencere_degistir", aciklama=f"pencereler {olculer[0]} olsun", parametreler={"yeni": olculer[0]})]})
    sayili = re.search(rf"\b({_ODA_SOZU_TOPLU}) (\d|{'|'.join(_ADET_SAYI)}) (?:pencere|cam)\w*", s) if not haric_m else None      # "salonun 4 penceresi de 120x140"
    if sayili:
        oda = _mahal_bul(k, ie, _oda_yalin(re.sub(r" \d$", "", sayili.group(1))))
        n = _ADET_SAYI.get(sayili.group(2)) or int(sayili.group(2))
        if len(oda) != 1 or n < 2 or n != sum(1 for a in ie["acikliklar"] if a["tur"] == "pencere" and a.get("mahal") == oda[0]):
            return t
    cok_oda = not haric_m and re.search(rf"\b(?:{_ODA_SOZU_TOPLU}(?: ve | ile | ))+{_ODA_SOZU_TOPLU} (?:pencere|cam)l[ae]r\w*|\b{_ODA_SOZU_TOPLU} (?:icin )?(?:hepsi|tumu|tamami)\w*\b", s)
    if not haric_m and not sayili and not cok_oda and not _TOPLU.search(s) or haric_m and not re.search(r"\bpencere\w*|\bcam\w*|\bhepsi\w*|\btumu\w*|\bdiger\w*|\boteki\w*|\bkalan\w*|\bgeri kalan\w*", s):
        return t
    pencereli = [m["ad"] for m in ie["mahaller"] if any(a.get("mahal") == m["ad"] for a in ie["acikliklar"] if a["tur"] == "pencere")]

    def odalar(yazi: str) -> list[str]:
        return list(dict.fromkeys(o for w in re.findall(_ODA_SOZU_TOPLU, yazi)
                                  for o in _mahal_bul(k, ie, _oda_yalin(w)) or _mahal_bul(k, ie, _oda_yalin(re.sub(r" \d$", "", w)))))
    haric = odalar(haric_m.group(1)) if haric_m else []
    if haric and re.search(r"\byatak odala\w*", haric_m.group(1)):      # "yatak odaları hariç": 3+1 evde ötekilerin adı "ODA 2", "ODA 3"
        haric += [m["ad"] for m in ie["mahaller"] if re.fullmatch(r"ODA(?: ?\d)?", str(m["ad"]).strip()) and m["ad"] not in haric]
    if haric_m and not haric:
        return t
    kalan_soz = s.replace(haric_m.group(0), " ") if haric_m else s
    istenen = [o for o in odalar(re.sub(r"\bher odanin\b|\bbutun odalar\w*", " ", kalan_soz)) if o not in haric]
    hedef = [o for o in pencereli if o not in haric and (not istenen or o in istenen)]
    if not hedef or not istenen and re.search(rf"\b{_ODA_SOZU_TOPLU}", re.sub(r"\bher odanin\b|\bbutun odalar\w*", " ", kalan_soz)):      # oda sözü planda karşılıksız: hepsine yazılmaz
        return t
    ts = k.d.get("taslak") or {}
    if haric and re.search(r"\beski\w*|\bilk hal\w*", s):                                   # "banyo eskisi gibi kalacak": önceki değişikliği düşer
        haric_n = {varyant._norm(o) for o in haric}
        ts["pencereler"] = [p for p in ts.get("pencereler") or [] if varyant._norm(p.get("mahal") or "") not in haric_n]
        ts["varyantlar"] = [v for v in ts.get("varyantlar") or [] if not (v.get("tur", "").startswith("pencere")
                                                                          and varyant._norm(str((v.get("parametreler") or {}).get("mahal") or "")) in haric_n)]
    k.toplu_soz = f"bütün pencereler {olculer[0]} olsun"       # "kalsın", "hariç" sözü öteki odanın pencerelerini teke indirmesin
    k.not_dus("kural", f"toplu pencere: {olculer[0]} → {', '.join(hedef)}" + (f"; hariç {', '.join(haric)}" if haric else ""))
    return t.model_copy(update={"niyet": "revizyon", "pencereler": [], "ozel_istekler": [], "varyantlar":
                                [v for v in t.varyantlar if not v.tur.startswith("pencere") and v.tur != "diger"]
                                + [Varyant(tur="pencere_degistir", aciklama=f"{o} pencereleri {olculer[0]} olsun", parametreler={"mahal": o, "yeni": olculer[0], "soz": k.toplu_soz}) for o in hedef]})


def _oda_yalin(w: str) -> str:
    """"banyonunki", "salonu", "mutfağın" → oda adı aramasına uygun yalın söz; numara kalır ("yatak odasi 2")."""
    m = re.match(r"(yatak oda|cocuk oda|ebeveyn|oturma oda|banyo|wc|tuvalet|lavabo|salon|mutfa|antre|hol|kiler|giris|oda)\w*(?: ([1-9]))?", w)
    kok = {"yatak oda": "yatak odası", "cocuk oda": "çocuk odası", "oturma oda": "oturma odası", "mutfa": "mutfak", "giris": "giriş"}.get(m.group(1), m.group(1)) if m else w
    return f"{kok} {m.group(2)}" if m and m.group(2) else kok


def _pencereleri_geri_al(k: Konusma, t: Talep, bayi: dict | None, katalog: Katalog, metin: str | None) -> Karar | None:
    """"olmadı eski hâline dönsün pencereler" (canlı, 27 Aralık 2026 02:38: "Hangi odanın penceresini eski hali yapalım?" soruluyordu):
    planın ilk revizyonundaki ("önceki hâli" denirse bir önceki) pencere satırları geri gelir, öteki değişiklikler durur. Oda anılırsa yalnız
    o odanın penceresi döner. Pencere değişmediyse ya da mesajda başka istek varsa None."""
    s, gecmis = CO.norm(metin), k.d.get("onceki_planlar") or []
    ie = k.d.get("son_is_emri") or {}
    oda_anildi = [m["ad"] for m in ie.get("mahaller") or [] if _odayi_aniyor(metin or "", m["ad"])]      # "banyo eski haline dönsün 50x50" (canlı, 27 Aralık 2026 04:20)
    eski_olcu = bool(oda_anildi) and len(_olculer_metin(metin)) == 1 and not re.search(r"\bpencere\w*", s)
    if not getattr(k, "istek_notu", False) or not gecmis or not _acik_plan_var(k) or k.d.get("cati_adimi") or t.katalog_kodu or "?" in (metin or "") \
            or not _GERI_AL_PENCERE.search(s) or not (re.search(r"\bpencere\w*|\bcam\w*", s) or oda_anildi) or _olculer_metin(metin) and not eski_olcu \
            or any(not v.tur.startswith("pencere") and v.tur != "diger" for v in t.varyantlar):
        return None
    simdi = json.loads(json.dumps(k.d.get("plan_taslagi") or k.d.get("taslak") or {}))
    kaynak = (gecmis[-1] if re.search(r"\b(?:bir )?onceki\b", s) else gecmis[0])
    if kaynak["kaynak"] != k.d.get("plan_kaynagi"):
        return None
    odalar = [m["ad"] for m in (k.d["son_is_emri"].get("mahaller") or [])]
    istenen = [o for o in odalar if _odayi_aniyor(metin or "", o)] or list(dict.fromkeys(
        o for p in t.pencereler if p.mahal for o in _mahal_bul(k, k.d["son_is_emri"], p.mahal)))

    def satirlar(ts: dict, bu_odalar: bool) -> tuple[list[dict], list[dict]]:
        def uyar(ad) -> bool:
            return not istenen or any(varyant._norm(ad or "") == varyant._norm(o) for o in istenen)
        return ([p for p in ts.get("pencereler") or [] if uyar(p.get("mahal")) == bu_odalar],
                [v for v in ts.get("varyantlar") or [] if (v.get("tur", "").startswith("pencere") and uyar((v.get("parametreler") or {}).get("mahal"))) == bu_odalar])
    (p_eski, v_eski), (p_kalan, v_kalan) = satirlar(kaynak["taslak"], True), satirlar(simdi, False)
    ts = {**simdi, "pencereler": [*p_eski, *p_kalan], "varyantlar": [*v_eski, *v_kalan]}
    oz = lambda x: json.dumps([sorted(json.dumps(y, sort_keys=True) for y in x.get(a) or []) for a in ("pencereler", "varyantlar")])
    yol = katalog.sablon_yolu(kaynak["kaynak"])
    if yol is None or oz(ts) == oz(simdi):
        return None
    d0 = json.loads(json.dumps(k.d))
    k.d["taslak"], k.d["son_soru_alani"], k.rev0 = ts, None, int(k.d.get("revizyon") or 0)
    for a in ("pencere_secim", "pencere_mahal_sorusu", "pencere_islem_sorusu"):
        k.d.pop(a, None)
    karar = _is_emri_uret(k, bayi or {}, katalog, json.loads(yol.read_text(encoding="utf-8")), kaynak["kaynak"], ts)
    if karar.eylem != "is_emri":
        k.d = d0
        return None
    ne = (", ".join(istenen) + " penceresini") if istenen else "Pencereleri"
    karar.mesaj = f"{ne} {'önceki' if kaynak is gecmis[-1] and len(gecmis) > 1 else 'ilk plandaki'} hâline döndürdüm (r{int(karar.revizyon):02d}). " \
                  "Ön onay planınız hazır; plan görseli ve PDF ektedir."
    k.not_dus("kural", f"pencereler r{kaynak['rev']:02d} hâline döndü")
    k.kaydet()
    return karar


def _onceki_hale_don(k: Konusma, t: Talep, bayi: dict | None, katalog: Katalog, metin: str | None) -> Karar | None:
    """"önceki hâline dönelim", "değişikliği geri al" (canlı, 27 Aralık 2026 01:09: "Neyi değiştirelim?" geliyordu): açık planın bir önceki
    revizyonu ("ilk hâline" denirse r01'i) kendi taslağından yeniden çizilir, yeni revizyon numarasıyla gelir. Mesajda başka istek varsa,
    önceki revizyon yoksa ya da plan çizimden kurulduysa None: bugünkü yol."""
    pencere = _pencereleri_geri_al(k, t, bayi, katalog, metin)
    if pencere is not None:
        return pencere
    gecmis = k.d.get("onceki_planlar") or []
    s = CO.norm(metin)
    if getattr(k, "istek_notu", False) and _olculer_metin(metin):          # "eski haline dönsün ama oda penceresi 120x120 olsun": ikinci istek düşmesin
        return None
    ayni = getattr(k, "istek_notu", False) and not _olculer_metin(metin) and len(_cumleler(metin)) == 1      # LLM geri alma sözünü istek diye yazabilir ("bi önceki plana dönelim"; canlı, 04:21)
    baska = [v for v in t.varyantlar if not (ayni and v.tur in ("diger", "pencere_degistir") and (_GERI_AL.search(CO.norm(v.aciklama)) or CO.norm(v.aciklama) in s))] \
        or [p for p in t.pencereler if not (ayni and p.olcu is None)]
    if not gecmis or not _acik_plan_var(k) or k.d.get("cati_adimi") or baska or t.katalog_kodu or "?" in (metin or "") or not _GERI_AL.search(s):
        return None
    ilk = bool(re.search(r"\bilk (?:hal|plan|sek|durum|ciz)\w*", s))
    rev = re.search(r"\br ?0?([1-9])\b", s) if getattr(k, "istek_notu", False) else None                  # "r01 daha iyiydi"
    hedef = next((g for g in gecmis if g["rev"] == (int(rev.group(1)) if rev else 1)), None) if ilk or rev else gecmis[-1]
    yol = katalog.sablon_yolu(hedef["kaynak"]) if hedef else None
    if yol is None:
        return None
    ts = json.loads(json.dumps(hedef["taslak"]))
    for a in ("musteri",):                                   # adın sonradan yazıldığı plan geri alınınca ad kalır
        if (k.d.get("taslak") or {}).get(a):
            ts[a] = k.d["taslak"][a]
    d0 = json.loads(json.dumps(k.d))
    k.d["taslak"], k.d["son_soru_alani"], k.rev0 = ts, None, int(k.d.get("revizyon") or 0)
    karar = _is_emri_uret(k, bayi or {}, katalog, json.loads(yol.read_text(encoding="utf-8")), hedef["kaynak"], ts)
    if karar.eylem != "is_emri":
        k.d = d0
        return None
    k.d["onceki_planlar"] = [g for g in gecmis if g["rev"] < hedef["rev"]]       # ikinci "önceki hâli" bir öncekine gider
    k.d["plan_kaynagi"] = hedef["kaynak"]
    k.not_dus("kural", f"önceki hâline dönüldü: r{hedef['rev']:02d}")
    karar.mesaj = f"Planı r{hedef['rev']:02d} hâline döndürdüm (r{int(karar.revizyon):02d}). Ön onay planınız hazır; plan görseli ve PDF ektedir."
    k.kaydet()
    return karar


# "bunu kapatalım başka müşteri var acele" (canlı, 27 Aralık 2026 06:47: LLM "onay" okudu, onay kaydedildi). "Kapatalım" hem "anlaştık" hem
# "bırakalım" demektir: onay da iptal de sayılmaz, bir kez sorulur.
_KAPATMA = re.compile(r"\b(?:kapat(?:alim|in|ir misin\w*|iyorum|iyoruz|)|bitir(?:elim|in|iyorum|iyoruz)|birak(?:alim|in|iyorum|iyoruz)|gec(?:elim|iyoruz)|sil(?:elim|in)?)\b")
_KAPATMA_KONU = re.compile(r"\b(?:bunu|bu (?:is|plan|ev|talep|konu|proje|siparis|dosya)\w*|(?:plan|talep|konu|proje|siparis|dosya)(?:yi|i|u|leri)?|boyle|artik)\b")
_BASKA_EV = re.compile(r"\bbaska (?:bir |bi )?(?:ev|model|plan)\w*")


def _kapatma_sorusu(k: Konusma, t: Talep, metin: str | None, katalog: Katalog) -> Karar | None:
    """Onay bekleyen planda kapatma sözü: plan durur, onay ya da iptal açıkça istenir. "bunu bırakalım başka ev bakalım" başka evleri getirir."""
    s = CO.norm(metin)
    if not getattr(k, "istek_notu", False) or k.d.get("asama") != "onay_bekliyor" or not k.d.get("son_is_emri") or k.d.get("cati_adimi") or k.d.get("standart_adimi") \
            or t.niyet not in ("onay", "red", "diger", "soru") or _icerikli(t) or _iptal_sozu(metin) or not 0 < len(s.split()) <= 12 \
            or not (_KAPATMA.search(s) and _KAPATMA_KONU.search(s)) or re.search(r"\bonay\w*", s) or re.search(rf"\b{SCV._ODA_KOKU}\b|\bpencere\w*|\bkapi\w*|\bcati\w*", s):
        return None
    if _BASKA_EV.search(s) and (kr := _baska_evler(k, katalog, "baska")) is not None:
        return kr
    ie = k.d["son_is_emri"]
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    return _bitir(k, Karar(eylem="cevapla", gerekce="kapatma sözü: onay sayılmadı, soruldu",
                           mesaj=f"Planınız ({no} r{rev:02d}) duruyor. Planı kapatmak için \"iptal\" yazın. Planı onaylıyorsanız \"Onayla\" düğmesine basın.",
                           butonlar=[{"id": f"o:{no}:{rev}", "baslik": "Onayla"}, {"id": f"r:{no}:{rev}", "baslik": "Revize et"}]))


_BEKLET = re.compile(r"\b(?:sorayim|soralim|soracagim|soracagiz|gostereyim|gosterelim|gosterecegim|konusayim|konusalim|konusacagim|danisayim|danisacagim|"
                     r"dusuneyim|dusunelim|dusunecegim|dusunsun|donerim|doneriz|donecegim|donecegiz|doneyim|haber ver(?:irim|iriz|ecegim|ecegiz)|"
                     r"yazarim|yazariz|yazacagim|arayacagim|ararim|bakayim bir|bi bakayim|bir bakayim|sonra bakarim|sonra bakariz)\b")
_BEKLET_GECE = re.compile(r"\b(?:kararsiz\w*|bekleyelim|bekletelim|(?:simdilik|biraz|soyle|boyle|bi|bir) (?:dursun|kalsin dursun)|dursun bakalim|bakiyorum|bakiyoruz|inceliyorum|inceliyoruz|"
                          r"dusunuyorum|dusunuyoruz|dusunecek\w*|sorup|soracak\w*|bakacak\w*|donecek\w*|musteri(?:m|si|miz)? dusunuyo\w*|soruyorum|gosteriyorum|gosterip|sorup|konusup|danisip|sonra donus|musaade)\b")          # yalnız `istek_notu`
_BEKLET_SORU = re.compile(r"\b(?:kac|kaca|ne|nasil|neden|nerede|nerde|hangi\w*|var mi|olur mu|m[iu](?:yi[mz]|sin\w*|dir|yd\w*)?)\b")


_DOLGU_SOZ = re.compile(r"(?:h+[mı]+|ha+|haa+|anlad[ıi]m|peki|he+|👍|👌|🙏|😊|🙂|✅|\s|[\U0001F3FB-\U0001F3FF.!])+", re.I)


def _bekletme_cevabi(k: Konusma, t: Talep, metin: str | None) -> Karar | None:
    """"müşteriye sorayım yarın dönerim", "tamam bir düşüneyim": istek ya da onay değildir (canlı, 27 Aralık 2026 01:13: "Anlayamadım" geliyordu).
    Plan ve açık evler durur; bayiye söylenir. Mesajda istek, ölçü ya da soru varsa None."""
    yeni = getattr(k, "istek_notu", False)
    # "bunu eşime gösterip döneceğim" (canlı, 27 Aralık 2026 04:49): LLM "soru" dese de soru sözü yoksa bekletmedir
    if _icerikli(t) or (t.niyet == "soru" and (not yeni or _BEKLET_SORU.search(CO.norm(metin)))) or "?" in (metin or "") or not 0 < len((metin or "").split()) <= 12 or k.d.get("cati_adimi") \
            or k.d.get("standart_adimi") or _iptal_sozu(metin) or (yeni and SCV.resim_sozu(metin)) \
            or not (_BEKLET.search(CO.norm(metin)) or (yeni and _BEKLET_GECE.search(CO.norm(metin))) or (yeni and t.niyet == "diger" and _DOLGU_SOZ.fullmatch((metin or "").strip()))):
        return None
    ie = k.d.get("son_is_emri") or {}
    if _acik_plan_var(k) and k.d.get("asama") != "onaylandi":
        no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
        return _bitir(k, Karar(eylem="cevapla", gerekce="bayi sonra dönecek", mesaj=f"Tamam. Planınız ({no} r{rev:02d}) duruyor. Hazır olunca \"Onayla\" düğmesine "
                               "basın ya da değişikliği yazın.", butonlar=[{"id": f"o:{no}:{rev}", "baslik": "Onayla"}, {"id": f"r:{no}:{rev}", "baslik": "Revize et"}]))
    st = k.d.get("secenek_seti") or {}
    if _set_acik(k) and st.get("adaylar"):
        return _bitir(k, Karar(eylem="cevapla", gerekce="bayi sonra dönecek",
                               mesaj=f"Tamam, evler yukarıda duruyor. Karar verince evin kodunu yazın (örn. \"{SC.gosterim(st['adaylar'][0])}\")."))
    return _bitir(k, Karar(eylem="cevapla", gerekce="bayi sonra dönecek", mesaj="Tamam. Hazır olunca ev kodunu ya da m² ve oda sayısını yazın."))


_EV_DEGIL = re.compile(r"\b(?:degil\w*|olmasin|istemi\w+|begenme\w+|yerine|gibi|benze\w+|kadar|haric|disinda|fark\w*|kiyas\w*|karsilas\w*)\b")


_EV_ISTE = re.compile(r"\b(?:yolla|gonder|at|atin|atar|ciz|cizin|hazirla|alalim|alayim|olsun|sec|dedim|istiyor)\w*\b")


def _sozdeki_ev(t: Talep, metin: str | None, katalog: Katalog) -> str | None:
    """Mesajda tek bir ev kodu var ve bayi o evi istiyor: "PA-38 alayım, mutfağın penceresini kaldır", "PA-38 planını gönder yeter". LLM bu
    kodları yazmaz (`prompt.md` yalnız P ve Ç kodlarını sayar). Soru, olumsuz ya da kıyas sözünde None; kod LLM'den geldiyse None
    (niyeti "diğer" okunmuş kod seçim sayılmıyordu: o da sözden okunur)."""
    if t.katalog_kodu and t.niyet != "diger":
        return None
    evler = SCV.kodlar(metin, katalog)
    if len(evler) != 1:
        return None
    # kodun geçtiği cümle: "e plan nerde? sen KT-10'u yolla değişiklik yapma" (canlı, 27 Aralık 2026 01:33) sorudan sonra ev istiyor
    cumle, soru = next(((c, e == "?") for c, e in re.findall(r"([^?\n]+)(\?|\n|$)", metin or "") if SCV.kodlar(c, katalog)), ("", True))
    if soru or _EV_DEGIL.search(CO.norm(cumle)) or (t.niyet == "soru" and not _EV_ISTE.search(CO.norm(cumle))):
        return None
    return str(evler[0]["kod"]).upper()


def _koddan_sonraki_istek(t: Talep, metin: str | None, katalog: Katalog) -> list[str]:
    """"PA-04, müşteri salonu büyük istiyor": LLM isteği hiçbir alana yazmadıysa ev kodundan sonraki cümlecikler özel istektir (sessiz düşmez)."""
    if t.varyantlar or t.pencereler or t.bina_ozellikleri or (t.musteri and (t.musteri.ad or t.musteri.sevk_adresi)):
        return []
    parcalar = [p.strip() for p in re.split(r"[,;\n]|\.\s", metin or "") if p.strip()]
    i = next((i for i, p in enumerate(parcalar) if SCV.kodlar(p, katalog)), None)
    return [p for p in parcalar[i + 1:] if len(p.split()) >= 2 and not _yalniz_tesekkur(p) and not re.search(r"\bmusteri\w* ad\w*\b", CO.norm(p))] if i is not None else []


_YAPSAK = re.compile(r"\b(yapsak|yapt[ıi]rsak|olsa|koysak|se[çc]sek|boyasak|kaplasak|yap[ıi]lsa)\b[\s,]*(?:acaba\s+)?nas[ıi]l\s+(?:dur\w*|ol\w*|g[öo]r[üu]n\w*)", re.I)


def _yapsak_dilegi(metin: str | None) -> str | None:
    """"çatıyı kırmızı kiremit görünümlü yapsak nasıl durur" → "çatıyı kırmızı kiremit görünümlü yapalım"; evin bir yeri anılmıyorsa None."""
    m = _YAPSAK.search(metin or "")
    if not m or not _DILEK_YER.search(CO.norm(metin)):
        return None
    bas = re.split(r"[.!?;]\s*", (metin or "")[:m.start()])[-1].strip(" ,")
    return f"{bas} {'olsun' if CO.norm(m.group(1)) in ('olsa', 'yapilsa') else 'yapalım'}" if len(bas.split()) >= 2 else None


_SORU_DEGIL_FIIL = re.compile(r"\b(?:yapalim|yapin|yapar mi\w*|yapabil\w*|yapsak|yapsan\w*|yaptir\w*|degis\w*|buyut\w*|kucult\w*|genislet\w*|kaldir\w*|ekle\w*|koy\w*|cek\w*|tasi\w*|ayir\w*|birlestir\w*|cevir\w*|kapat\w*|"
                           r"olsun|olsa|olmasin|olmasa|olur|olmaz|olabilir|alalim|gonder\w*|goster\w*|ciz\w*|at(?:in|ar)?|yolla\w*)\b")


def _yalniz_soru(t: Talep, metin: str | None) -> bool:
    """Mesajın bütünü soru mu ("klima takılır mı", "elektrik tesisatı siz mi yapıyosunuz", "mutfak nerde göremedim")? LLM bunları revizyon ya da
    diğer okuyunca soru "isteğinizi not aldım" cevabı alıyordu (canlı, 27 Aralık 2026 05:29–05:35). İstek fiili ya da ölçü varsa soru değildir."""
    if t.pencereler or t.katalog_kodu or t.dis_olcu or t.alan_m2 or t.oda_programi or t.bina_ozellikleri or t.musteri or any(v.tur not in ("diger", "cati_degistir") for v in t.varyantlar):
        return False
    s = CO.norm(metin)
    if any(v.tur == "cati_degistir" for v in t.varyantlar) and re.search(r"\b(?:kirma|besik|tek egim\w*|cumba\w*|teras)\b", s):
        return False                                             # "kırma çatı mümkün mü": çatı seçenekleri gösterilir
    parcalar = [p for h in _cumleler(metin) for p in re.split(r",\s+", h) if p.strip()]
    return bool(parcalar) and not _SORU_DEGIL_FIIL.search(s) and not _olculer_metin(metin) and not _secim_onayi(metin) \
        and all(_soru_cumlesi(p) or re.search(r"\b(?:nerde|nerede)\w*|\b(?:goremedim|bulamadim|goremiyorum)\b", CO.norm(p)) for p in parcalar)


_DUVAR_KALIN = re.compile(r"\b(?:dis )?duvar\w*\b.*?\b(60|80|90|100|120|140|160|200)\b|\b(60|80|90|100|120|140|160|200)\b(?: ?(?:mm|luk|lik|lk))?\b.*?\bduvar\w*")


def _celik_duvar_sozu(k: Konusma, metin: str | None, katalog: Katalog) -> Karar | None:
    """"dış duvar neden 140 ben 80 seçmiştim", "duvarlar 80 lik olsa olmaz mı" (canlı, 27 Aralık 2026 05:21): çelik evin dış duvarı evin kendi
    paftasındadır; 140'tan başka kalınlığa otomatik çevrilmez. Kalınlık söylenir, istek not edilir. İç duvar ve 140 isteği bugünkü yoldan."""
    ie = k.d.get("son_is_emri") or {}
    s = CO.norm(metin)
    if (ie.get("yapi") or {}).get("sistem") != "celik" or not _DUVAR_KALIN.search(s) or re.search(r"\bic duvar\w*|\bicler\w*|\bpencere\w*|\bkapi\w*", s):
        return None
    istenen = {int(x) for x in re.findall(r"\b(60|80|90|100|120|140|160|200)\b", s)}
    simdi = SCV.celik_dis_duvar(ie)
    istenen -= {simdi}
    if not simdi or len(istenen) != 1 or 140 in istenen:
        return None
    x = istenen.pop()
    soz = f"dış duvar {x} mm"
    k.d["yapilamayan"] = [*(k.d.get("yapilamayan") or []), *([] if any(_soz_ayni(soz, e.get("metin") or "") for e in k.d.get("yapilamayan") or []) else
                                                              [{"metin": soz, "rev": int(ie.get("revizyon") or 1)}])]
    k.patrona_soru = (metin or "").strip()
    return _bitir(k, Karar(eylem="cevapla", gerekce="çelikte dış duvar kalınlığı: not edildi", butonlar=_plan_dugmeleri(ie),
                           mesaj=f"Bu çelik evin dış duvarı {simdi} mm karkasla hazırlandı. {x} mm karkasa otomatik çeviremiyorum. İsteğinizi not aldım, Lokman Bey bakacak."))


def _ozellikli_ev_ara(k: Konusma, t: Talep, metin: str | None, katalog: Katalog) -> Karar | None:
    """"olmazsa açık mutfaklı olanı var mı bunun gibi" (canlı, 27 Aralık 2026 05:41): açık planla aynı oda sayısı ve yapı türünden, sorulan
    odayı taşıyan evler. Yalnız başka ev arayan söz; "bunun mutfağı ayrı mı" açık planın sorusudur."""
    if t.pencereler or t.katalog_kodu or not getattr(k, "oncelik_sorulmaz", False) or not re.search(r"\b(?:olani?|olanlar\w*|baska\w*|gibi|ev|evler\w*|model\w*)\b", CO.norm(metin)) \
            or not (oz := SCV.oda_ozelligi(metin) or (SCV.oda_ozelligi(f"{metin} var mı") if len(CO.norm(metin).split()) <= 6 and re.search(r"\bev(?:ler\w*)?\b", CO.norm(metin)) else None)):
        return None                                              # "mutfağı ayrı ev": botun önerdiği yazı
    ad, bul = oz
    ie, aday = _soruda_ev(k, None, katalog)
    oda = t.oda_programi or (aday or {}).get("oda_programi") or (k.d.get("taslak") or {}).get("oda_programi")
    if not oda or not aday:
        return None
    celik_mi = aday.get("yapi_turu") == "celik"
    evler = [a for a in SC.tek_plan([a for a in katalog.gorunur_adaylar() if a.get("oda_programi") == oda and (a.get("yapi_turu", "prefabrik") == "celik") == celik_mi
                                     and SC._f(a.get("katalog_m2")) is not None]) if str(a["kod"]).upper() != str(aday["kod"]).upper()]
    uyan = [a for a, _ in SCV.odali_evler(evler, bul)]
    oda_yazi = SC.oda_adi(oda) + (" çelik" if celik_mi else "")
    if not uyan:
        return _bitir(k, Karar(eylem="cevapla", gerekce="istenen odalı ev yok", butonlar=_plan_dugmeleri(ie), mesaj=f"{ad[:1].upper() + ad[1:]} başka {oda_yazi} evimiz yok. Açık planınız duruyor."))
    m2 = float(SC._f(aday.get("katalog_m2")) or 0)
    uyan.sort(key=lambda a: (abs(float(SC._f(a["katalog_m2"])) - m2), str(a["kod"])))
    eski = {a: k.d["taslak"][a] for a in ("musteri", "bina_ozellikleri", "ozel_istekler") if (k.d.get("taslak") or {}).get(a)}
    eski_setler = [*(k.d.get("eski_setler") or []), {"durum": "eskidi", "adaylar": [{"kod": aday["kod"]}]}][-5:]
    no = f"{ie.get('is_emri_no')} r{int(ie.get('revizyon') or 1):02d}"
    k.sifirla()
    k.d["eski_setler"], k.d["asama"] = eski_setler, "topluyor"
    k.d["taslak"] = {**eski, "oda_programi": oda, **({"yapi_turu": "celik"} if celik_mi else {})}
    k.not_dus("kural", f"açık plan varken {ad} ev arandı: {no} kapandı")
    return _secenekler(k, katalog, dict(k.d["taslak"]), uygun=[{**a, "sira": i, "puan": None, "hesap": ""} for i, a in enumerate(uyan[:KART_EN_COK], 1)],
                       ilk=f"{ad[:1].upper() + ad[1:]} {oda_yazi} evler aşağıda. m²'si en yakın olan başta.", gerekce_on=f"{ad} ev arandı: ")


def _eni_sigan_evler(k: Konusma, t: Talep, metin: str | None, katalog: Katalog, sinir: float, set_acik: bool) -> Karar:
    """"arsa dar, eni 7 metreyi geçmesin" (canlı, 27 Aralık 2026 06:28): kısa kenarı sınırı geçmeyen evler. Kartlar sorulduysa ("bunlardan
    hangileri") cevap onların içinden; hiçbiri uymuyorsa aynı oda sayısındaki öteki evler, o da yoksa en dar evler."""
    ts, yazi = dict(k.d.get("taslak") or {}), f"Eni {_sayi(sinir)} m'yi geçmeyen"
    eni = lambda a: (SCV.dis_en_boy(a) or (99.0, 99.0))[0]
    if set_acik and re.search(r"\b(?:bunlar\w*|hangi\w*|gosterdik\w*|yukaridaki\w*)\b", CO.norm(metin)):
        evler = [{**(katalog.aday(a["kod"]) or {}), **a} for a in k.d["secenek_seti"]["adaylar"]]
        uyan = [a for a in evler if eni(a) <= sinir]
        if uyan:
            return _bitir(k, Karar(eylem="cevapla", gerekce="kart evlerinden eni sınıra uyanlar", mesaj=f"{yazi} evler: " + ", ".join(
                f"{SC.gosterim(a)} ({_sayi(round(eni(a), 2))} x {_sayi(round(SCV.dis_en_boy(a)[1], 2))} m)" for a in uyan) + ". Beğendiğiniz evin düğmesine basın ya da kodunu yazın."))
        ts.setdefault("oda_programi", evler[0].get("oda_programi"))
    oda = t.oda_programi or ts.get("oda_programi")
    parcalar = [c for c in re.split(r"[.,;!?\n]+", metin or "") if not re.search(r"\barsa|\bparsel", CO.norm(c))]
    aralik = next((r for c in parcalar if (r := SCV.m2_araligi(c) or SCV.m2_sozu(c, True))), None)
    orta = t.alan_m2 or (sum(aralik) / 2 if aralik else None) or ts.get("alan_m2")
    hepsi = [a for a in katalog.gorunur_adaylar() if str(a.get("yapi_turu") or "prefabrik") == (t.yapi_turu or ts.get("yapi_turu") or "prefabrik")
             and (not oda or a.get("oda_programi") == oda) and SCV.dis_en_boy(a)]
    m2 = lambda a: SC._f(a.get("katalog_m2")) or 0.0
    sirala = lambda x: SC.tek_plan(sorted(x, key=lambda a: (abs(m2(a) - float(orta)) if orta else -m2(a), str(a["kod"]))))
    uyan, oda_yazi = sirala([a for a in hepsi if eni(a) <= sinir]), f"{oda} " if oda else ""
    ilk = f"{yazi} {len(uyan)} {oda_yazi}ev var." + (" m²'si en yakın olan başta." if orta else "")
    if not uyan:
        uyan = sorted(SC.tek_plan(sorted(hepsi, key=lambda a: str(a["kod"]))), key=eni)[:3]
        if not uyan:
            return _bitir(k, Karar(eylem="cevapla", gerekce="eni sınıra uyan ev yok", mesaj=f"{yazi} {oda_yazi}evimiz yok. İsteğinizi yazın, Lokman Bey'e iletirim."))
        ilk = f"{yazi} {oda_yazi}evimiz yok. En dar {oda_yazi}evler aşağıda: " + ", ".join(f"{SC.gosterim(a)} {_sayi(round(eni(a), 2))} m" for a in uyan) + "."
    k.d["asama"] = "topluyor"
    if oda:
        k.d["taslak"]["oda_programi"] = ts["oda_programi"] = oda
    k.not_dus("kural", f"evin eni en çok {sinir:g} m")
    return _secenekler(k, katalog, ts, uygun=[{**a, "sira": i, "puan": None, "hesap": ""} for i, a in enumerate(uyan[:KART_EN_COK], 1)], ilk=ilk, gerekce_on="eni sınırlı evler: ")


_EK_EV = re.compile(r"\b(?:var mi\w*|yok mu\w*|lazim\w*|isti\w*|ariyo\w*|gerek\w*|bak(?:iyor\w*|alim|sak)|goster\w*|kuracak\w*)\b")


def _sohbet_sozu(k: Konusma, t: Talep, metin: str | None, katalog: Katalog) -> tuple[Talep, Karar | None]:
    """İE-50: soru ve gezinti sözleri. Dönen (talep, karar): karar varsa cevap odur; yoksa talep (düzeltilmiş niyetle) bugünkü yoldan işlenir.
    Çatı seti açıkken ve askıda okuma sorusu varken karışmaz."""
    if t.niyet in ("selam", "onay") or k.d.get("cati_adimi") or getattr(k, "cati_secimi", None) or _iptal_sozu(metin) \
            or _musteriye_gonderme_sorusu(metin) or (_plan_yeniden_istegi(metin) and not (getattr(k, "istek_notu", False) and _set_acik(k))):
        return t, None
    acik_plan, set_acik = _acik_plan_var(k), _set_acik(k)
    ev = _sozdeki_ev(t, metin, katalog) if getattr(k, "istek_notu", False) else None
    if ev and str(Katalog.taban_kod(((k.d.get("son_is_emri") or {}).get("talep") or {}).get("kaynak") or "")).upper() != (ev if acik_plan else None):
        t = t.model_copy(update={"katalog_kodu": ev, "niyet": "yeni_talep", "ozel_istekler": t.ozel_istekler or _koddan_sonraki_istek(t, metin, katalog)})
        k.not_dus("kural", f"ev kodu bayinin sözünden: {ev}")
        return t, None
    if getattr(k, "istek_notu", False) and (acik_plan or set_acik):
        if acik_plan and not set_acik and (kr := _celik_duvar_sozu(k, metin, katalog)) is not None:
            return t, kr
        if t.niyet in ("revizyon", "diger", "yeni_talep") and _yalniz_soru(t, metin):
            t = t.model_copy(update={"niyet": "soru", "varyantlar": [], "ozel_istekler": []})
            k.not_dus("kural", "mesaj yalnız soru: istek sayılmadı")
        if acik_plan and not set_acik and (t.niyet in ("soru", "diger", "revizyon") or t.niyet == "yeni_talep" and not (t.alan_m2 or t.dis_olcu)) \
                and (kr := _ozellikli_ev_ara(k, t, metin, katalog)) is not None:
            return t, kr
        if not (t.pencereler or t.alan_m2 or t.dis_olcu) and all(v.tur == "diger" for v in t.varyantlar) and SCV.genis_veranda(metin) \
                and (kr := _baska_evler(k, katalog, "genis_veranda", t.oda_programi)) is not None:
            return t, kr
    if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and not acik_plan and t.niyet in ("soru", "diger") and not (t.pencereler or t.varyantlar or t.katalog_kodu) \
            and (sonuc := _evsiz_soru(k, t, metin, katalog, set_acik)) is not None:
        return sonuc
    # "müşteri vazgeçti çelikten, prefabrik bakıyo şimdi, aynı büyüklükte" (canlı, 27 Aralık 2026 03:45): öteki yapı türünün aynı oda sayısı
    if getattr(k, "istek_notu", False) and (acik_plan or set_acik) and not t.pencereler and (tur := SCV.tur_degisimi(metin)):
        simdi = "celik" if _acik_tur_celik(k, katalog) else "prefabrik"
        if tur != simdi and not (t.oda_programi and (t.alan_m2 or t.dis_olcu) and t.niyet == "yeni_talep"):
            karar = _baska_evler(k, katalog, "tur", t.oda_programi, celik=tur == "celik")
            if karar is not None:
                return t, karar
    soru = t.niyet == "soru" or (t.niyet == "diger" and any(_soru_cumlesi(h) for h in _cumleler(metin)))
    if getattr(k, "istek_notu", False) and (acik_plan or set_acik) and _KAT_SORUSU.search(CO.norm(metin)) and not (t.pencereler or t.varyantlar):
        # "bu iki katlı mı" (canlı, 27 Aralık 2026 02:54): gösterilen evin katı ev kaydından; iki katlı talep değildir
        evler = [a for a in ([_soruda_ev(k, None, katalog)[1]] if acik_plan else [katalog.aday(a["kod"]) or a for a in k.d["secenek_seti"]["adaylar"]]) if a]
        katlar = {int(a.get("kat") or 1) for a in evler}
        if len(katlar) == 1:
            n, ad = katlar.pop(), SC.gosterim(evler[0]) if len(evler) == 1 else "Gösterdiğim evlerin hepsi"
            cevap = f"{ad} {'tek' if n == 1 else KAT_ADI.get(n, str(n)).lower()} katlı."
            kalan = " ".join(h for h in _cumleler(metin) if not _KAT_SORUSU.search(CO.norm(h))).strip()
            if kalan:
                t2, karar = _sohbet_sozu(k, t, kalan, katalog)
                if karar is not None:
                    karar.mesaj = f"{cevap} {karar.mesaj}"
                    return t2, karar
            return t, _bitir(k, Karar(eylem="cevapla", gerekce="soru: evin katı", mesaj=cevap, butonlar=_plan_dugmeleri(k.d["son_is_emri"]) if acik_plan else None))
    if getattr(k, "istek_notu", False) and not (t.pencereler or t.dis_olcu or t.katalog_kodu) and (tur := SCV.resim_sozu(metin)) and not SCV.kodlar(metin, katalog):
        return t, _resim_yaniti(k, tur, metin, acik_plan, set_acik)
    if set_acik and not acik_plan and getattr(k, "istek_notu", False) and not (t.pencereler or t.katalog_kodu) and re.search(r"\bbunlar\w*|\bolan(?:i|lar\w*)?\b|\bhangi\w*", CO.norm(metin)) \
            and (SCV.oda_ozelligi(metin) or _EN_ODALI.search(CO.norm(metin))) and (kr := _kart_sorusu(k, metin, katalog)) is not None:
        return t, kr                                           # "bunlardan mutfağı salondan ayrı olanı gönder" (canlı, 27 Aralık 2026 03:23): aynı kartlar yineleniyordu
    if getattr(k, "istek_notu", False) and k.d.get("son_soru_alani") == "oda_programi" and not (acik_plan or set_acik or t.oda_programi or t.pencereler or t.varyantlar or t.katalog_kodu) \
            and (odalar := SCV.oda_programlari(metin)) + ([""] if SCV.kararsiz(metin) else []):
        if len(odalar) == 1:                                    # cevap "2 odalı işte"
            return t.model_copy(update={"oda_programi": odalar[0], "niyet": "yeni_talep"}), None
        if (kr := _karisik_kartlar(k, katalog, dict(k.d.get("taslak") or {}), odalar)) is not None:
            return t, kr                                       # "bilmiyorum sen öner", "2 ya da 3 oda olabilir": soru yinelenmez, evler gösterilir (canlı, 27 Aralık 2026 04:24)
    uc = SCV.uc_ev(metin) if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and not (t.pencereler or t.varyantlar) else None
    if uc:
        if uc[1] is None and (acik_plan or set_acik) and not re.search(r"\b(?:ev|plan|model|yapi)\w*", CO.norm(metin)) and (oda := _gosterilen_oda(k, katalog)):
            uc = (uc[0], oda)                                  # kartlar açıkken "en ucuzu hangisiyse o olsun": gösterilen oda sayısı içinde
        turu = re.search(r"\b(celik|prefabrik)\w*", CO.norm(metin))              # "en büyük çelik eviniz hangisi" (canlı, 27 Aralık 2026 03:33)
        karar = _baska_evler(k, katalog, *uc, celik=turu.group(1) == "celik" if turu else None)
        if karar is not None:
            return t, karar
    # 1) başka ev göster ("2 odalısı yok mu bunun, daha ufak": başka oda programının evleri)
    ayni_tur = metin
    if getattr(k, "istek_notu", False) and (acik_plan or set_acik):      # "başka çelik yok mu 3 odalı": gösterilen evlerin türü yinelenmiş
        tur = {str(a.get("yapi_turu") or "prefabrik") for a in ([_soruda_ev(k, None, katalog)[1] or {}] if acik_plan else [katalog.aday(a["kod"]) or a for a in k.d["secenek_seti"]["adaylar"]])}
        if len(tur) == 1:
            ayni_tur = re.sub(r"\bçelik\w*\b" if tur == {"celik"} else r"\bprefabri\w*\b", " ", metin or "", flags=re.I)
    yon, oda_sozu = SCV.goreli(ayni_tur), SCV.oda_sozu(ayni_tur)
    if oda_sozu and oda_sozu[1] == _gosterilen_oda(k, katalog) and re.search(r"\b(?:baska\w*|diger\w*|farkli\w*)\b", CO.norm(metin)):
        yon, oda_sozu = yon or oda_sozu[0], None
    if oda_sozu and acik_plan and getattr(k, "istek_notu", False) and yon is None and oda_sozu[1] == _gosterilen_oda(k, katalog) and not (t.pencereler or t.varyantlar or t.alan_m2):
        n, ev = str(oda_sozu[1]).split("+")[0], SC.gosterim(_soruda_ev(k, None, katalog)[1] or {"kod": "Bu ev"})
        return t, _bitir(k, Karar(eylem="cevapla", gerekce="istenen oda sayısı açık planda var", butonlar=_plan_dugmeleri(k.d["son_is_emri"]),
                                  mesaj=f"{ev} zaten {oda_sozu[1]}: {n} yatak odası ve 1 salon. Başka {oda_sozu[1]} ev için \"başka ev göster\" yazın."))
    if getattr(k, "istek_notu", False) and acik_plan and t.niyet in ("soru", "diger", "revizyon") and not (t.pencereler or t.varyantlar) and _EK_EV.search(CO.norm(metin)) and _YANINA_EV.search(CO.norm(metin)) \
            and len(ek := sorted(set(re.findall(r"(?<!\d)[1-5]\+1(?!\d)", (metin or "").replace(" ", "")))) or SCV.oda_programlari(metin)) == 1 and ek[0] != _gosterilen_oda(k, katalog):      # "bu evin bi de 1+1 küçüğü var mı, misafir evi yapacak" (canlı, 27 Aralık 2026 06:11)
        k.not_dus("kural", f"ikinci ev isteği: {ek[0]}")
        return t.model_copy(update={"niyet": "yeni_talep", "oda_programi": ek[0]}), None
    if oda_sozu and t.alan_m2 is None and (acik_plan or set_acik) and t.niyet in ("soru", "red", "diger", "yeni_talep") and not (t.pencereler or t.varyantlar):
        karar = _baska_evler(k, katalog, *oda_sozu)
        if karar is not None:
            return t, karar
    if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and (acik_plan or set_acik) and t.niyet in ("soru", "red", "diger", "yeni_talep") \
            and not (t.pencereler or t.varyantlar or t.alan_m2 or t.dis_olcu) and (ver := SCV.veranda_sozu(metin)):
        karar = _baska_evler(k, katalog, ver, t.oda_programi)
        if karar is not None:
            return t, karar
    if yon and (acik_plan or set_acik or (k.d.get("taslak") or {}).get("oda_programi")):
        karar = _baska_evler(k, katalog, yon)
        if karar is not None:
            return t, karar
    if getattr(k, "istek_notu", False) and set_acik and not acik_plan and _KART_TEKRAR.search(CO.norm(metin)) and not (t.pencereler or t.varyantlar or t.oda_programi):
        k.d["asama"] = "topluyor"
        return t, _secenekler(k, katalog, dict(k.d.get("taslak") or {}), uygun=[dict(katalog.aday(a["kod"]) or a, **a) for a in k.d["secenek_seti"]["adaylar"]],
                              gerekce_on="kartlar yeniden istendi: ")
    if getattr(k, "istek_notu", False) and set_acik and (t.niyet in ("red", "diger", "soru") or not _icerikli(t)) and _BEGENMEDI.search(CO.norm(metin)) and not (t.pencereler or t.varyantlar):
        karar = _baska_evler(k, katalog, "baska")
        if karar is not None:
            return t, karar
    # 2) iki evin farkı
    ikisi = SCV.kodlar(metin, katalog)
    if set_acik and not ikisi and getattr(k, "istek_notu", False) and re.search(r"\bfark\w*|\bkiyas\w*|\bkarsilas\w*|\bhangisi\w*|\barasinda\b", CO.norm(metin)):
        ikisi = [{**(katalog.aday(a["kod"]) or {}), **a} for a in _kart_numarasi(metin, k.d["secenek_seti"]["adaylar"])]      # "63 le 24 arasında kaldık"
    if len(ikisi) == 2 and len({str(Katalog.taban_kod(a["kod"])).upper() for a in ikisi}) == 1:
        ikisi = []                                               # "Ç8801K ve Ç8801L arasında kararsızım": aynı evin çatıları, çatı seti gelir
    if len(ikisi) == 2 and (t.niyet == "soru" or re.search(r"\bfark\w*|\bkiyas\w*|\bkarsilas\w*|\bhangisi\w*|\barasinda\b", CO.norm(metin))) and all(a.get("katalog_m2") for a in ikisi):
        st = k.d.get("secenek_seti") or {}
        sette = {str(a.get("kod")).upper() for a in st.get("adaylar") or []} if set_acik else set()
        butonlar = [{"id": f"s:{st['id']}:{a['kod']}", "baslik": f"Seç: {SC.gosterim(a)}"[:20]} for a in ikisi] \
            if all(str(a["kod"]).upper() in sette for a in ikisi) else None
        return t, _bitir(k, Karar(eylem="cevapla", gerekce="iki evin farkı", butonlar=butonlar,
                                  mesaj=SCV.karsilastir(*ikisi) + ("" if butonlar else "\nBeğendiğiniz evin kodunu yazın.")))
    # 3) arsaya sığan evler
    if getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and not acik_plan and not (t.pencereler or t.varyantlar) and (sinir := SCV.en_siniri(metin)):
        return t, _eni_sigan_evler(k, t, metin, katalog, sinir, set_acik)
    arsa = SCV.arsa_olcusu(metin)
    if arsa and not acik_plan and getattr(k, "oncelik_sorulmaz", False):
        oda = t.oda_programi or (k.d.get("taslak") or {}).get("oda_programi")
        evler = SCV.arsaya_sigan(katalog, arsa, oda)
        yazi = f"{_sayi(arsa[0])} x {_sayi(arsa[1])} m arsaya"
        if evler:
            k.d["asama"] = "topluyor"
            sirali = [{**a, "sira": i, "puan": None, "hesap": ""} for i, a in enumerate(evler[:KART_EN_COK], 1)]
            return t, _secenekler(k, katalog, dict(k.d.get("taslak") or {}), uygun=sirali, gerekce_on="arsaya sığan evler: ",
                                  ilk=f"{yazi} dış ölçüsü sığan {len(evler)} ev var. Belediyenin istediği çekme mesafesini düşmedim.")
        return t, _bitir(k, Karar(eylem="cevapla", gerekce="arsaya sığan ev yok",
                                  mesaj=f"{yazi} sığan hazır evimiz yok. Evin en büyük dış ölçüsünü yazarsanız Lokman Bey'e iletirim."))
    if not arsa and not acik_plan and getattr(k, "istek_notu", False) and getattr(k, "oncelik_sorulmaz", False) and not t.oda_programi \
            and re.search(r"\b(?:arsa|parsel|bahce)\w*\b.*\b(?:sig\w*|ne olur|hangi ev\w*|kac metre ev)\b", CO.norm(metin)):       # "arsa 300 m2 içine ne sığar"
        return t, _bitir(k, Karar(eylem="cevapla", gerekce="arsa ölçüsü istendi", mesaj="Arsanın enini ve boyunu yazın (örn. \"arsa 12 x 25 m\"). Sığan evleri göstereyim."))
    # 4) m² aralığı, soru biçiminde yazılmış talep, "bu küçük geldi, 100 m² yok mu"
    aralik = SCV.m2_araligi(metin) or (SCV.m2_sozu(metin, k.d.get("son_soru_alani") == "dis_olcu") if getattr(k, "istek_notu", False) and not (t.dis_olcu or t.pano) else None)
    if aralik and t.alan_m2 is None and not acik_plan:
        t = t.model_copy(update={"alan_m2": float(int(sum(aralik) / 2 + 0.5)), "niyet": "yeni_talep"})
        k.not_dus("kural", f"m² aralığı bayinin sözünden: {aralik[0]:g}–{aralik[1]:g}")
    m2 = _ev_m2_sozleri(metin)
    if t.niyet in ("soru", "red", "diger") and not acik_plan and not set_acik and not t.oda_programi and getattr(k, "istek_notu", False) \
            and (m := re.search(r"(?<!\d)([1-6])\s*\+\s*([12])(?!\d)", metin or "")) and re.search(r"\bev\w*\b", CO.norm(metin)):
        t = t.model_copy(update={"oda_programi": f"{m.group(1)}+{m.group(2)}", "niyet": "soru"})        # "1+1 başka ev yok mu dedim": oda programı sözden
    if t.niyet in ("soru", "red") and not acik_plan and (_mesajda_talep_bilgisi(t, metin) or len(m2) == 1):
        t = t.model_copy(update={"niyet": "yeni_talep", "alan_m2": t.alan_m2 if t.alan_m2 is not None else (m2[0] if len(m2) == 1 else None)})
        if _fiyat_sorusu(metin):
            k.fiyat_notu = True
        k.not_dus("kural", "soru biçiminde yazılmış talep")
    elif t.niyet in ("soru", "red") and acik_plan and _tam_talep(t) and _mesajda_talep_bilgisi(t, metin) and not _ayni_ev(k, t, katalog):
        t = t.model_copy(update={"niyet": "yeni_talep"})
        k.not_dus("kural", "açık plan varken soru biçiminde yazılmış yeni talep")
    if t.niyet == "yeni_talep":
        return t, (_baska_kalmadi(k, t, katalog) if set_acik and t.alan_m2 is not None and re.search(r"\bbaska\w*", CO.norm(metin)) else None)
    if acik_plan and getattr(k, "istek_notu", False) and t.niyet in ("soru", "diger") and not (t.pencereler or t.varyantlar or t.katalog_kodu) and _plan_dilegi(metin):
        # "içinde mutfak olmasa olur mu", "kapılar geniş olsun", "duş teknesi yerine küvet" (canlı, 27 Aralık 2026 04:59): istek yolundan gider, not edilir
        soz = next((h.strip(" .,;!?") for h in _cumleler(metin) if _plan_dilegi(h)), (metin or "").strip(" .,;!?"))
        k.not_dus("kural", "açık planda dilek: istek sayıldı")
        ozellik = bool(OZS.oku(metin)[0])                      # "çatı kırmızı olsun": özellik zaten talebe yazıldı
        pencere = bool(re.search(r"\bpencere\w*|\bcam(?:i|in|ini|lar\w*)?\b", CO.norm(soz))) and len(_pencereli_odalar(k, k.d["son_is_emri"], soz)) == 1
        return t.model_copy(update={"niyet": "revizyon", "varyantlar": [] if ozellik else [Varyant(tur="pencere_degistir" if pencere else "diger", aciklama=soz)]}), None
    # 5) "ne önerirsin"
    if soru and SCV.oneri_sozu(metin):
        if set_acik and (k.d["secenek_seti"].get("adaylar") or []):
            ilk = next((a for a in k.d["secenek_seti"]["adaylar"] if a.get("sira") == 1), k.d["secenek_seti"]["adaylar"][0])
            return t, _bitir(k, Karar(eylem="cevapla", gerekce="öneri: setin ilk evi",
                                      mesaj=f"İsteğinize en yakın ev {SC.gosterim(ilk)} ({_m2_metni(ilk)}). Bu evi isterseniz \"{SC.gosterim(ilk)} olsun\" yazın."))
        if not acik_plan and not t.oda_programi and not (k.d.get("taslak") or {}).get("oda_programi"):
            k.d["asama"] = "topluyor"
            return t, _soru(k, "oda_programi", SCV.ONERI, [{"id": f"q:oda_programi:{o}", "baslik": o} for o in SCV.ONERI_ODALARI])
    if not soru:
        return t, (_soru_yaniti(k, metin, SCV.GECIKME, True) if t.niyet == "diger" and SCV.konular(metin) == ["gecikme"] else None)
    if acik_plan and getattr(k, "istek_notu", False) and _DOSYA_ISTE.search(CO.norm(metin)) and not (t.pencereler or t.varyantlar):
        return t, _plani_yeniden_gonder(k)                     # "bana bunun pdf ini atabilir misin"
    # 6) iki katlı ev sorusu; açık plan varken plan durur, soru Lokman'a gider (canlı, 27 Aralık 2026 02:15: fiyat cümlesi geliyordu)
    if not acik_plan and _sozdeki_kat(metin) >= 2:
        return t, _cok_katli_prefabrik(k, katalog, {"kat_sayisi": 2}, metin)
    if _sozdeki_kat(metin) >= 2 and getattr(k, "istek_notu", False):
        return t, _soru_yaniti(k, metin, KATLI_SORU.format(KAT_ADI.get(_sozdeki_kat(metin), "Çok")), True)
    if getattr(k, "istek_notu", False) and _SES_SORUSU.search(CO.norm(metin)):        # "yazamıyorum ses atsam olur mu"
        return t, _soru_yaniti(k, metin, SES_DINLEMEM + (" Açık planınız duruyor." if acik_plan else ""), False)
    # 6b) "elden çizim atsam okuyabiliyor musun" (canlı, 27 Aralık 2026 02:08): cevap menünün kendi cümlesi
    if getattr(k, "cizim_yazi", "") and _CIZIM_SORUSU.search(CO.norm(metin)):
        return t, _soru_yaniti(k, metin, k.cizim_yazi, False)
    # 7) çizilmeyen yapı ("konteyner de yapıyor musunuz"): açık plan durur
    if (kr := _cizilmeyen_yapi(k, metin, acik_plan or set_acik)) is not None:
        return t, kr
    if acik_plan and getattr(k, "istek_notu", False) and _DEGISIKLIK_RICASI.search(CO.norm(metin)) and not (t.pencereler or t.varyantlar):
        # "banyoyu büyütebilir miyiz": soru biçimindeki değişiklik isteği; istek yolundan gider, not edilir
        soz = next((h.strip(" .,;!?") for h in _cumleler(metin) if _DEGISIKLIK_RICASI.search(CO.norm(h))), (metin or "").strip(" .,;!?"))
        k.not_dus("kural", "soru biçiminde değişiklik isteği")
        return t.model_copy(update={"niyet": "revizyon", "varyantlar": [Varyant(tur="diger", aciklama=soz)]}), None
    # 8) plandan cevap; bilinmeyen soru Lokman'a
    ie, aday = _soruda_ev(k, metin, katalog)
    if ie is None and aday is None and set_acik and getattr(k, "istek_notu", False) and (kr := _kart_sorusu(k, metin, katalog)) is not None:
        return t, kr
    fiyat = _fiyat_sorusu(metin) or _teslim_sorusu(metin)
    if fiyat and getattr(k, "istek_notu", False) and re.search(r"\b(?:ara\w*|mesafe\w*|bosluk\w*|genislik\w*|uzunluk\w*|yukseklik\w*|kalinlik\w*|derinlik\w*|egim\w*) (?:en az )?ne kadar\b|\bne kadar (?:beton|demir|cakil|kablo|boru|derin|kalin|yuksek|genis|yer|alan|bosluk)\w*", CO.norm(metin)):
        fiyat = False                                          # "aralık ne kadar olmalı" (canlı, 27 Aralık 2026 05:01) fiyat sorusu değildir
    c = SCV.cevapla(metin, ie, aday, standart=getattr(k, "standart_yazi", ""), fiyat=fiyat, yer=getattr(k, "istek_notu", False))
    if c is not None and c[1] and ie is None and aday is None and not getattr(k, "istek_notu", False):
        c = None                                               # ayar kapalıyken evsiz soru bugünkü cevabı alır (altın set S03: "Nakliye Muğla'ya ne kadar tutar?")
    if c is not None:
        if set_acik and getattr(k, "istek_notu", False) and _RICA.search(CO.norm(metin)):      # "…, büyütebiliyor muyuz": istek ev seçilince yazılır
            c = (f"{c[0]} Değişiklik için önce evi seçin, isteğinizi sonra yazın.", c[1])
        elif set_acik and getattr(k, "istek_notu", False) and aday is not None and not acik_plan and _kart_numarasi(metin, [aday]):
            ad = SC.gosterim(aday)
            c = (f"{ad}: {c[0]}" + ("" if c[1] else f" Bu evi isterseniz \"{ad}\" yazın."), c[1])
        return t, _soru_yaniti(k, metin, *c)
    # 9) cevabı kayıtta olmayan soru (canlı, 27 Aralık 2026: "bungalov", "rampa", "dubleks" sorularına hep aynı fiyat cümlesi geliyordu)
    if getattr(k, "istek_notu", False) and (acik_plan or set_acik) and not fiyat and len(CO.norm(metin).split()) >= 3 \
            and any(_soru_cumlesi(h) for h in _cumleler(metin)) and not _nasil_isler_sorusu(metin):
        return t, _soru_yaniti(k, metin, SCV.ILETTIM + (" Açık planınız duruyor." if acik_plan else " Yukarıdaki evler duruyor."), True)
    return t, None


_DILEK = re.compile(r"\b(?:olsun|olsa|olmasin|olmasa|kalksin|kaldiralim|kaldirin|iptal ed(?:elim|in)|konsun|konulsun|koyalim|koyun|yapalim|yapin|yapilsin|eklensin|ekleyelim|ekleyin|ciksin|cikaralim|yerine|"
                    r"buyusun|kuculsun|genislesin|acilsin|kapansin|acalim|kapatalim|tasinsin|tasiyalim|donsun|gelsin)\b")
_DILEK_YER = re.compile(r"\b(?:kapi|pencere|cam|duvar|oda|salon|mutfa[kg]|banyo|wc|tuvalet|lavabo|klozet|dus|kuvet|dolap|tezgah|veranda|teras|balkon|cati|sacak|tavan|zemin|parke|fayans|seramik|priz|"
                        r"aydinlatma|lamba|kablo|tesisat|merdiven|rampa|kolon|kiris|baca|soba|somine|klima|panjur|kepenk|sineklik|korkuluk|tutunma|kol|esik|giris|hol|koridor|antre|kiler|ardiye|yatak|cephe|boya|renk|kaplama)\w*")


def _plan_dilegi(metin: str | None) -> bool:
    """Açık plan için dilek cümlesi: evin bir yeri ya da parçası ve dilek kipi birlikte. "hayırlı olsun", "teklif gelsin", "başka ev olsun" değil."""
    s = CO.norm(metin)
    return bool(_DILEK.search(s) and _DILEK_YER.search(s)) and not re.search(r"\b(?:hayirli|gecmis|haber\w*|kolay|teklif\w*|fiyat\w*|baska (?:ev|plan|model)\w*) (?:\w+ )?(?:olsun|gelsin)\b|\b(?:ne|kac\w*|kadar|hangi\w*|nasil|m[iu]) (?:\w+ )?(?:olsun|olsa)\b(?! m[iu]\b| olur)|\bneyse\b|\bkalsin\b", s)


_NOTTAN_VAZGEC = re.compile(r"\b(?:kalsin|vazgec\w*|bosver\w*|bos ver\w*|gerek yok|gerek kalmadi|iptal (?:olsun|et\w*))\b")


def _nottan_vazgec(k: Konusma, t: Talep, metin: str | None) -> tuple[str, str]:
    """"neyse kalsın mutfak. kapı önden mi giriyor" (canlı, 27 Aralık 2026 05:00): az önce not alınan istekten vazgeçildi. Not silinir; mesajın
    öteki cümlesi cevaplanır. Dönen: (bayiye yazılacak söz, kalan cümleler). Aynı oda ya da parça notta geçmiyorsa ("", "")."""
    notlar = list(k.d.get("yapilamayan") or [])
    if not getattr(k, "istek_notu", False) or not notlar or not _acik_plan_var(k) or t.pencereler or t.dis_olcu or t.katalog_kodu:
        return "", ""
    cumleler = _cumleler(metin)
    cumleler = [p.strip() for h in cumleler for p in re.split(r",\s+|\s+(?:ama|fakat)\s+", h) if p.strip()]
    c = next((h for h in cumleler if _NOTTAN_VAZGEC.search(CO.norm(h)) and len(h.split()) <= 6), None)
    if c is None:
        return "", ""
    yer = [m.group(0)[:4] for m in _DILEK_YER.finditer(CO.norm(c))]
    son = notlar[-1]
    if yer and not any(y in CO.norm(str(x.get("metin") or "")) for x in notlar for y in yer):
        return "", ""
    if yer:
        son = next(x for x in reversed(notlar) if any(y in CO.norm(str(x.get("metin") or "")) for y in yer))
    elif re.search(r"\b(?:plan|ev|boyle)\w*", CO.norm(c)):
        return "", ""
    notlar.remove(son)
    k.d["yapilamayan"] = notlar
    if not notlar:
        k.d.pop("yapilamayan")
    return f"Tamam, “{son.get('metin')}” notunu sildim.", " ".join(h for h in cumleler if h is not c).strip()


_DOSYA_ISTE = re.compile(r"\bpdf\w*\b.*\b(?:at|gonder|yolla|ilet|ver)(?!me)\w*\b")
_DEGISIKLIK_RICASI = re.compile(r"\b(?:buyut|kucult|genislet|uzat|kisalt|kaldir|ekle|tasi|kaydir|cevir|kapat|ayir|birlestir)(?:ebil|abil|sek|sak|elim|alim|ir|ur)\w*\b"
                                r"|\b(?:daha|biraz) (?:buyuk|kucuk|genis|derin|uzun|kisa|yuksek|alcak) (?:olabilir|olur|olsa|yapilabilir|yapilir)\b")
_KART_TEKRAR = re.compile(r"\b(?:resim\w*|kart\w*|evler\w*|planlar\w*|foto\w*|gorsel\w*)\b.*\b(?:tekrar|yeniden|bir daha|bi daha)\b.*\b(?:at\w*|gonder\w*|goster\w*|yolla\w*|gorelim|gor\w*)\b")
_BEGENMEDI = re.compile(r"\b(?:begenmedi\w*|begenmedik|hosuna gitmedi|icime sinmedi|olmadi bunlar|bunlar olmadi|bunlar olmaz|hicbiri (?:olmadi|olmaz|degil))\b")


def _nasil_isler_sorusu(metin: str | None) -> bool:
    """"Şimdi ne yapacağım", "sıra ne", "ne zaman onaylarım": işin sırası sorusu; bugünkü durum cümlesi cevaplar."""
    return bool(re.search(r"\b(?:simdi ne|sirada ne|ne yap(?:acag|ayim|alim|mam)\w*|nasil onay\w*|sonra ne|ne olacak|durum\w* ne|ne durumda|plan\w* (?:hazir|geldi|cikti|bitti) mi)\b", CO.norm(metin)))


_SES_SORUSU = re.compile(r"\bses\w*(?: kayd\w*| mesaj\w*)? (?:at|gonder|yolla|kaydet|birak)\w*\b|\bsesli (?:mesaj|kayit|soyle|anlat)\w*\b")
SES_DINLEMEM = "Sesli mesajı dinleyemiyorum. İsteğinizi kısa bir cümleyle yazın; ses kaydı gönderirseniz Lokman Bey'e iletirim."
KATLI_SORU = "{} katlı ev planını henüz çizemiyorum; sorunuzu Lokman Bey'e ilettim. Açık planınız duruyor."
_CIZIM_SORUSU = re.compile(r"\b(?:cizim\w*|kroki\w*|eskiz\w*|foto\w*|elden|el cizimi\w*|kagi[td]\w*)\b.*\b(?:oku\w*|anla(?:r|yabil|yor|din)\w*|at(?:sam|sak|ayim|abilir)\w*|gonder(?:sem|sek|eyim|ebilir)\w*|"
                           r"yolla(?:sam|sak|yayim|yabilir)\w*|cevir\w*)\b")
_CIZILMEYEN = (("Konteyner", re.compile(r"\b(?:konteyn[ae]r|container)\w*")), ("Bungalov", re.compile(r"\bbungal\w*")), ("Tiny house", re.compile(r"\btiny\b")),
               ("Karavan", re.compile(r"\bkaravan\w*")), ("Villa", re.compile(r"\bvilla\w*")), ("Kabin", re.compile(r"\bkabin\w*")),
               ("Depo ve hangar", re.compile(r"\b(?:hangar|depo)\w*")), ("Ahşap ev", re.compile(r"\bahsap ev\w*|\bkutuk ev\w*")))


def _cizilmeyen_yapi(k: Konusma, metin: str | None, acik: bool) -> Karar | None:
    """Canlı, 27 Aralık 2026 01:35 ve 01:53: açık plan varken "konteyner de yapıyor musunuz", "bungalov da yapıyor musunuz" fiyat cümlesi alıyordu.
    Açık plan yokken konteyner sözünü `_ilk_mesaj_onu` cevaplar (D-172)."""
    ad = next((a for a, rx in _CIZILMEYEN if rx.search(_sozcuk_norm(metin or ""))), None)
    if not ad or not getattr(k, "istek_notu", False) or (ad == "Konteyner" and not acik):
        return None
    son = " Açık planınız duruyor." if _acik_plan_var(k) else ""
    return _soru_yaniti(k, metin, f"{ad} planı çizmiyorum; sorunuzu Lokman Bey'e ilettim. Tek katlı prefabrik ya da çelik ev planı çizebilirim.{son}", True)


def _baska_kalmadi(k: Konusma, t: Talep, katalog: Katalog) -> Karar | None:
    """"100 metrekareye yakın başka yok mu": o ölçünün evleri zaten gösterildiyse aynı kartlar bir daha gitmez, bayiye söylenir."""
    ts = {**(k.d.get("taslak") or {}), "alan_m2": t.alan_m2, "pano": None}
    ts.update({a: v for a, v in (("oda_programi", t.oda_programi), ("yapi_turu", t.yapi_turu)) if v})
    evler = SC.tek_plan(SC.uygun_adaylar(katalog, ts)) if ts.get("oda_programi") else []
    if not evler or any(str(a["kod"]).upper() not in _gosterilen_kodlar(k) for a in evler):
        return None
    ad = SC.oda_adi(ts["oda_programi"]) + (" çelik" if ts.get("yapi_turu") == "celik" else "")
    return _bitir(k, Karar(eylem="cevapla", gerekce="başka ev yok",
                            mesaj=f"{_sayi(float(t.alan_m2))} m² civarında başka {ad} evimiz yok; hepsini gösterdim. Başka m² ya da oda sayısı yazabilirsiniz."))


def _ayni_ev(k: Konusma, t: Talep, katalog: Katalog) -> bool:
    """Mesajdaki oda programı ve m² açık planın eviyle aynı mı ("bu ev 3+1 84 m² değil mi" yeni talep değildir)?"""
    _, a = _soruda_ev(k, None, katalog)
    return bool(a) and a.get("oda_programi") == t.oda_programi and t.alan_m2 is not None and abs(float(a.get("katalog_m2") or 0) - float(t.alan_m2)) <= 1.0


def _m2_metni(a: dict) -> str:
    return f"{SC._m2_yazi(a.get('katalog_m2'))} m²"


def _sayi(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def _soru_yaniti(k: Konusma, metin: str | None, mesaj: str, haber: bool) -> Karar:
    if haber:
        k.patrona_soru = (metin or "").strip()                 # kanal (`worker.isle`) Lokman'a bildirim satırı yazar
    return _bitir(k, Karar(eylem="cevapla", gerekce="soru: Lokman'a iletildi" if haber else "soru: plandan cevap", mesaj=mesaj))


_FIYAT_DOLGU = {"fiyat", "fiyati", "fiyatini", "fiyatlari", "ne", "nedir", "kadar", "kac", "kaca", "para", "lira", "tl", "olur", "acaba",
                "bunun", "onun", "modelin", "modelinin", "planin", "planinin", "ogrenebilir", "miyim", "miyiz", "alabilir", "verir",
                "verebilir", "misiniz", "musunuz", "mi", "hocam", "abi", "merhaba", "selam", "su", "sizin", "guncel", "yaklasik"}


def _kodlu_fiyat_sorusu(metin: str | None, katalog: Katalog) -> str | None:
    """Tur 3 (S16): mesaj yalnız bir model kodu, fiyat sorusu ve dolgu sözcükleri taşıyorsa ("PA-06 fiyatı ne", "PA-06 ne kadar?")
    o kod; başka söz (istek, olumsuz söz, ikinci kod) varsa None."""
    if not _fiyat_sorusu(metin):
        return None
    kodlar, kalan = _model_kodlari_ve_kalan(metin, katalog)
    kodlar = list(dict.fromkeys(str(Katalog.kod_normalize(c) or "").upper() for c in kodlar))
    if len(kodlar) != 1 or any(w not in _KOD_DOLGU | _FIYAT_DOLGU for w in CO.norm(kalan).split()):
        return None
    return kodlar[0]


_MUSTERI_SOZU = {"musteri", "musterisi", "musterimiz", "musterim"}
_AD_SOZU = {"adi", "ismi", "ad", "isim"}


def _kod_ve_musteri(metin: str | None, katalog: Katalog, llm_adi: str | None = None) -> tuple[str | None, str | None]:
    """Mesaj bir model kodu, seçim sözcükleri ve "müşteri <ad>" parçasından oluşuyorsa (kod, ad); değilse (None, None).
    Ad bayinin kendi sözünden alınır (K18): "müşteri" sözünden sonraki 1–4 sözcük, yalnız harf. Ad sayılması için sözcüklerin hepsi
    büyük harfle başlar ("Ayşe Kaya") ya da LLM'in okuduğu müşteri adıyla aynıdır ("müşteri adı ayşe kaya"). Başka söz taşıyan mesaj
    ("PA-04, müşteri salonu büyük istiyor", "PA-04 müşteri Ayşe Kaya, mutfak penceresi 120x120") bu kurala girmez; LLM'in okumasıyla gider."""
    kodlar, kalan = _model_kodlari_ve_kalan(metin, katalog)
    kodlar = list(dict.fromkeys(str(Katalog.kod_normalize(c) or "").upper() for c in kodlar))
    sozler = kalan.split()
    i = next((j for j, w in enumerate(sozler) if CO.norm(w) in _MUSTERI_SOZU), None)
    if len(kodlar) != 1 or i is None or any(CO.norm(w) not in _KOD_DOLGU for w in sozler[:i]):
        return None, None
    ad = sozler[i + 1:]
    if ad and CO.norm(ad[0]) in _AD_SOZU:
        ad = ad[1:]
    while ad and ad[-1][:1].islower() and CO.norm(ad[-1]) in _KOD_DOLGU:          # "… Ayşe Kaya olsun": sondaki seçim sözcüğü ad değil
        ad = ad[:-1]
    if not 1 <= len(ad) <= 4 or any(not w.isalpha() for w in ad):
        return None, None
    buyuk = all(w[:1].isupper() for w in ad)
    llm_ayni = bool(llm_adi) and _ad_sozcukleri(llm_adi) == _ad_sozcukleri(" ".join(ad))
    return (kodlar[0], " ".join(ad)) if (buyuk or llm_ayni) else (None, None)


def _celik_seti_acik(k: Konusma) -> bool:
    """Açık seçenek seti çelik mi (çatı seti ya da çelik adaylı alan seti)? Prefabrik setler bu kurallara girmez (A5)."""
    st = k.d.get("secenek_seti") or {}
    return st.get("durum") == "acik" and (st.get("tur") == "cati_varyanti" or any(a.get("motor") == "genel" for a in st.get("adaylar") or []))


def _celik_istek_sakla(k: Konusma) -> bool:
    """Set sunulurken (ya da set açıkken seçim yerine) gelen mesaj çelik değişiklik isteği taşıyorsa metni ve LLM ipuçları saklanır;
    seçimden sonra `_celik_degisiklikler` önce bunu okur (ilk mesajdaki "mutfak penceresi 120x120" düşmez, başka pencereye yazılmaz).
    Dönen: set mesajına "isteğinizi seçtiğiniz plana işleyeceğim" notu yazılsın mı (yalnız gerçek değişiklik isteğinde)."""
    m = k.d.get("son_metin") or ""
    llm = getattr(k, "son_llm", None) or {}
    if not (CO.hizli_istek(m) or llm.get("pencere") or llm.get("varyantlar")):
        return False
    notlu = CO.degisiklik_var(m) or bool(llm.get("pencere"))  # not yalnız gerçek değişiklik isteğinde (çatı sorusunda değil)
    eski = k.d.get("celik_istek") or {}
    eski_llm = eski.get("llm") or {}
    k.d["celik_istek"] = {"metin": "\n".join(x for x in (eski.get("metin"), m) if x)[-1000:],      # üst sınır (KVKK ikinci tur): son 1000 karakter
                          "llm": {"pencere": bool(eski_llm.get("pencere") or llm.get("pencere")),
                                  "varyantlar": list(eski_llm.get("varyantlar") or []) + list(llm.get("varyantlar") or [])}}
    k.not_dus("kural", "set sunulurken çelik değişiklik isteği saklandı")
    return notlu


def _bekleyen_devri(ob: dict) -> dict:
    """Okuma sorusu cevaplanınca sorudan önce hazırlanan değişiklikler, sorulmamış pencere cümleleri ve soru turunda okunan çatı (planın
    kodu; beşinci tur: cevapta son planın çatısına dönülüyor, çatı isteği sessizce düşüyordu) bir sonraki adıma geçer."""
    return {"kalan": list(ob.get("kalan") or []), "okunan": list(ob.get("okunan") or []), "kod": ob.get("kod")}


def _bekleyen_cati(k: Konusma, ob: dict) -> str | None:
    """Soru turunda okunup soruyla bekleyen çatı değişikliği (son planla aynı taban, başka varyant) varsa kodu."""
    son = str(((k.d.get("son_is_emri") or {}).get("yapi") or {}).get("kod") or "").upper()
    kod = str(ob.get("kod") or "").upper()
    return kod if (son and kod and kod != son and Katalog.taban_kod(kod) == Katalog.taban_kod(son)) else None


def _pencere_op(a: dict, en: int, yuk: int) -> dict:
    return {"op": "pencere_olcu", "aciklik": a["aciklik"], "en": int(en), "yuk": int(yuk), "aciklama": f"{a.get('aciklama', a['aciklik'])} → {int(en)}/{int(yuk)}"}


def _hazir_notu(ops: list[dict]) -> str:
    return ("Not aldım: " + "; ".join(CO.aciklama(d) for d in ops) + ". ") if ops else ""


_OKUMA_DOLGU = re.compile(r"\b(?:o|su|bu|yani|abi|hocam|iste|olan\w*|pencere\w*|cam\w*|cephe\w*|taraf\w*|duvar\w*|olsun|yap\w*|lutfen|dedim|ya|evet|tamam|en|eski|olculu\w*|kendi|oda\w*|yatak|"
                          r"salon\w*|mutfa\w*|banyo\w*|wc|on\w*|arka\w*|sol\w*|sag\w*|yan\w*|buyu\w*|kucu\w*|genis\w*|dar\w*|uzun\w*|\d+|x)\b")


def _okuma_secimi(metin: str | None, adaylar: list[dict]) -> dict | None:
    """Çelikte "Hangi pencere?" sorusuna sıra dışı cevap (canlı, 27 Aralık 2026 05:23–05:26: "öndeki" ve "2.si" anlaşılmadı): cephe
    ("öndeki", "yandaki"), boy ("büyük olanı"), eski ölçü ("120/180 olan"), ekli numara ("2.si"). Tek pencereyi göstermiyorsa None."""
    q = CO.norm(metin)
    if not q or len(q.split()) > 6 or "?" in (metin or "") or CO._HICBIRI.search(" " + q + " "):
        return None
    if m := re.fullmatch(r"(\d) (?:si|su|i|u|ci|cu|nci|ncu|uncu|inci|ncisi|uncusu|incisi)(?: olsun| pencere\w*)?", q):
        return {"secimler": [int(m.group(1)) - 1]} if 1 <= int(m.group(1)) <= len(adaylar) else None
    if _OKUMA_DOLGU.sub(" ", q).strip():
        return None                                             # başka söz var: yeni istek olabilir
    olc = CO.olculer(metin)
    if olc and not set(olc) <= {(a.get("en"), a.get("yuk")) for a in adaylar}:
        return None                                             # yeni ölçü taşıyan cevap yeni istektir
    yon = _duvarlar_metin(metin) | ({"sol", "sag"} if re.search(r"\byan(?:daki\w*|\s+(?:cephe|taraf|duvar)\w*)", q) else set())
    kalan = [i for i, a in enumerate(adaylar) if (not olc or (a.get("en"), a.get("yuk")) in olc) and (not yon or a.get("cephe") in yon)]
    boy = re.search(r"\b(buyu|kucu|genis|dar|uzun)", q)
    if boy and kalan:
        alan = {i: (adaylar[i].get("en") or 0) * (adaylar[i].get("yuk") or 0) for i in kalan}
        hedef = (min if boy.group(1) in ("kucu", "dar") else max)(alan.values())
        kalan = [i for i in kalan if alan[i] == hedef]
    return {"secimler": kalan} if len(kalan) == 1 and (olc or yon or boy) else None


_DEDIM = re.compile(r"^\s*(?:(?:yaa*|ya hu|yahu|dedim|dedim ya|diyorum ya|abi|hocam)[\s,]+)+|[\s,]+(?:dedim|diyorum|demi[şs]tim|dedik|diyom)(?:\s+(?:ya|i[şs]te|size|sana))*\s*[.!]*\s*$", re.I)
_YON_PENCERE = re.compile(r"\b(ön|arka|sol|sağ|on|sag)\s+(?=pencere)", re.I)
_YON_OLCU = re.compile(r"\b(ön|arka|sol|sağ|on|sag)(?:deki|daki|taki)n[iı]\s+(?:de\s+|da\s+)?(?=\d{2,3}\s*(?:[xX×*/]|y?[ea])\s*\d{2,3})", re.I)


_OVGU_SOZU = r"(?:fena de[ğg]il|(?:[çc]ok |gayet )?(?:g[üu]zel|iyi|ho[şs]|s[üu]per)(?: (?:olmu[şs]|duruyor|g[öo]r[üu]n[üu]yor))?|be[ğg]endi(?:k|m)|elinize sa[ğg]l[ıi]k|te[şs]ekk[üu]rler)"
_OVGU_BASI = re.compile(rf"^\s*{_OVGU_SOZU}\s*(?:[,.]\s*(?:ama|fakat|yaln[ıi]z)?|ama|fakat|yaln[ıi]z)\s+", re.I)
_OVGU_YALIN = re.compile(rf"\s*{_OVGU_SOZU}(?:\s+(?:ama|yani|bence|ger[çc]ekten))*\s*", re.I)


def _celik_soz_duzelt(metin: str) -> str:
    """"ya yatak odasının ön cephesindeki penceresi 150x120 olsun dedim" (canlı, 27 Aralık 2026 05:24): baştaki ve sondaki "ya", "dedim"
    istek değildir. "sol penceresini" sol cephedir; "bir de öndekini 150x120" aynı odanın ön cephe penceresidir."""
    out = _YON_PENCERE.sub(r"\1 cephe ", _DEDIM.sub("", metin or ""))
    # "yatak odası 1 ve 2 nin pencereleri": ikinci numara da odadır
    out = re.sub(r"\b(yatak odas[ıi])\s*(\d)\s*(ve|ile)\s*(\d)(?!\d|\s*[xX×*+])", r"\1 \2 \3 \1 \4", out, flags=re.I)
    out = _OVGU_BASI.sub("", out)
    # "wc penceresini diyorum büyüsün 60x60 yeterli" (canlı, 27 Aralık 2026 05:50)
    out = re.sub(r"\bpenceresi(?:ni|nin)?\s+(?:(?:diyorum|dedim)\s+)?(?:büyüsün|büyütelim|küçülsün|küçültelim)[\s,]+(\d{2,3}\s*x\s*\d{2,3})(?:\s+(?:yeterli|yeter|olur|iyi))?\b", r"penceresi \1 olsun", out, flags=re.I)
    oda = re.search(r"((?:yatak|çocuk|oturma|ebeveyn)\s+odas\w*(?:\s+\d)?|salon\w*|mutfa\w*|banyo\w*)", out, re.I)
    return _YON_OLCU.sub(lambda m: f"{oda.group(1)} {m.group(1)} cephe penceresi ", out) if oda else out


def _okuma_sor(k: Konusma, ob: dict, yinele: bool = False) -> Karar:
    """İE-08 PR-2b: pencere okuması belirsiz. Seçim sorusu: iki adayda düğmeli "1 / 2 / Hiçbiri" (görseli worker `okuma_bekleyen`den
    çizer ve görsel gidiyorsa "Görselde 1 ve 2 ile işaretledim" der), üç ve daha çok adayda numaralı metin sorusu. Ölçü sorusu (tur 'olcu').
    Yinelenen soru aynı türdedir (kapanış incelemesi 13.10: yinelenen ölçü sorusu seçim sorusuna dönüyor, cevabı kabul edilmiyordu).
    Soruyla bekleyen hazır değişiklikler soruda söylenir. Soru sayacına girer (MAX_SORU)."""
    adaylar = list(ob.get("adaylar") or [])[:CO.EN_COK_ADAY]
    ob = {**ob, "adaylar": adaylar}
    k.d["okuma_bekleyen"] = ob
    cati = _bekleyen_cati(k, ob)
    bas = ("Anlayamadım. " if yinele else "") + _hazir_notu(([{"op": "cati_varyanti", "kod": cati}] if cati else []) + list(ob.get("hazir") or []))
    if ob.get("tur") == "olcu":
        odalar = {a.get("mahal") for a in adaylar}
        tarif = adaylar[0]["aciklama"] if len(adaylar) == 1 else (f"{next(iter(odalar))} penceresini" if len(odalar) == 1 and None not in odalar and "" not in odalar
                                                                  else "Pencereyi")
        return _soru(k, "okuma_olcu", f"{bas}{tarif} hangi ölçüye değiştirelim? (120x120, 120x180, 60x40 …)")
    en, yuk = ob.get("olcu") or (None, None)
    olcu = f" {en}x{yuk}" if en else ""
    if len(adaylar) == 2:
        mesaj = (f"{bas}Hangi pencereyi{olcu} yapalım? 1) {adaylar[0]['aciklama']}, 2) {adaylar[1]['aciklama']}. "
                 "\"1\", \"2\", \"ikisi de\" ya da \"hiçbiri\" yazmanız yeterli.")
        butonlar = [{"id": "q:okuma:1", "baslik": "1"}, {"id": "q:okuma:2", "baslik": "2"}, {"id": "q:okuma:0", "baslik": "Hiçbiri"}]
        return _soru(k, "okuma", mesaj, butonlar=butonlar)
    liste = "; ".join(f"{i}) {a['aciklama']}" for i, a in enumerate(adaylar, 1))
    return _soru(k, "okuma", f"{bas}Hangi pencereyi{olcu} yapalım? {liste}. Numarasını yazın (birden çoksa \"1 ve 3\", hepsi için \"hepsi\"; "
                             "ya da \"hiçbiri\").")


_BILGI_ETIKET = {"ad": "müşteri adı ismi isim", "sevk_adresi": "sevk adresi adres teslimat teslim"}


def _bilgi_cumlesi(p: dict, llm: dict) -> bool:
    """Revizyonda tanınmayan cümle antet ya da bina özellikleri bilgisi mi (renk, malzeme, müşteri adı, sevk adresi; LLM `bina_ozellikleri`,
    `musteri`)? Evet, ancak cümlenin tanınmayan **bütün** sözcükleri bu mesajın bilgi alanlarının adında ya da değerinde geçiyorsa ve
    cümle oda, ölçü ya da sayı taşımıyorsa (geometri hakemi ikinci tur: tek sözcük örtüşmesi "salonu büyütelim dış cephe gri olsun"u bütünüyle
    bilgi sayıp büyütmeyi düşürüyordu). Bilgi zarfa ve paftaya gider (sessiz düşme yok); sayılı cümle ("dış kapı 140 cm") bilgi değildir:
    çizimle çelişen bir değer tabloya yazılmasın."""
    metin = p.get("metin") or ""
    if re.search(r"\d", metin) or p.get("odalar") or any((p.get("isaret") or {}).values()):
        return False                                           # değişiklik işareti (çatı, pencere, dış 140, ekleme) taşıyan cümle bilgi değildir
    havuz: set[str] = set()
    for a, d in (llm.get("bilgi") or {}).items():
        if celik.satir_adi(a) in celik.GEOMETRI_SATIRLARI:
            continue                                           # çizimin geometrisi ya da sayısı ("Çatı Eğimi", "Dış Kapı"): değişiklik isteğidir (altıncı tur)
        havuz |= set(CO.norm(f"{_BILGI_ETIKET.get(a, a)} {d}").split())
    bilinmeyen = [w for w in p.get("bilinmeyen") or [] if len(w) >= 3]
    return bool(bilinmeyen) and all(w in havuz for w in bilinmeyen)


_NEYI_DEGISTIRELIM = ("Neyi değiştirelim? Odayı ve pencere ölçüsünü yazın (örn. \"mutfak penceresi 120x120\"); çatı için \"çatı K\" ya da "
                      "\"çatı L\", dış duvar için \"dışlar 140'lık olsun\" yazabilirsiniz.")


_NEYI_DEGISTIRELIM_YALIN = "Neyi değiştirelim? Odayı ve pencere ölçüsünü yazın (örn. \"mutfak penceresi 120x120\")"


def _dis140_uygulanir(t: dict, onceki: list[dict]) -> bool:
    """Dış 140 bu plana otomatik uygulanabilir mi: zaten 140 değil ve `dis_karkas_140` işlemi tanıma uygulanıyor (karkas modeli yok)."""
    if _zaten_140(t, onceki):
        return False
    try:
        varyant.tanim_uygula(t, {"op": "dis_karkas_140"})
        return True
    except varyant.VaryantHatasi:
        return False


def dis140_onerilir(yapi: dict | None) -> bool:
    """Çelik İş Emri'nin `yapi`sından: "dışlar 140'lık olsun" bu planda örnek gösterilir mi (`kanal/worker.form_cikarimi`, boş revizyon
    formu). Tanım okunamıyorsa False (yapılabildiği bilinmeyen örnek gösterilmez)."""
    y = yapi or {}
    onceki = [d for d in (y.get("degisiklikler") or []) if d.get("op") != "cati_varyanti"]
    try:
        t = celik.tanim_oku(y)
        for d in onceki:
            t = varyant.tanim_uygula(t, d)
        return _dis140_uygulanir(t, onceki)
    except Exception:                                          # kayıttaki tanım okunamadı ya da uygulanamadı: örnek gösterilmez, iş düşmez
        return False


def _celik_ornekleri(katalog: Katalog, aday: dict, t: dict, onceki: list[dict]) -> str:
    """Çelik planda "Neyi değiştirelim?" metni: yalnız bu planda otomatik yapılabilen örnekler (BK-29 pano 210 ilkesi; İE-20 PR-10,
    15 Kasım 2026 canlı denemesi: KT-03'te çatı seçeneği yok ve dış duvar zaten 140'lık, metin ikisini de öneriyordu). Çatı örneği
    yalnız çatı seçeneği olan modelde; dış 140 örneği yalnız bu plana uygulanabiliyorsa (zaten 140 değil, karkas modeli yok). İkisi de
    varsa metin `_NEYI_DEGISTIRELIM` ile aynıdır."""
    ek = []
    if _cati_kodlari(katalog, aday):
        ek.append("çatı için \"çatı K\" ya da \"çatı L\"")
    if _dis140_uygulanir(t, onceki):
        ek.append("dış duvar için \"dışlar 140'lık olsun\"")
    return _NEYI_DEGISTIRELIM_YALIN + ("; " + ", ".join(ek) + " yazabilirsiniz." if ek else ".")


def _celik_neyi(k: Konusma, katalog: Katalog) -> str:
    """`_celik_ornekleri`, konuşmadaki çelik plandan (son İş Emri; yoksa taslaktaki kod). Plan bulunamazsa genel metin."""
    y = (k.d.get("son_is_emri") or {}).get("yapi") or {}
    kod = y.get("kod") or (k.d.get("taslak") or {}).get("katalog_kodu")
    aday = _aday_bul(k, katalog, kod) if kod else None
    if aday is None or aday.get("motor") != "genel" or not celik.tanim_dogrula(aday):
        return _NEYI_DEGISTIRELIM
    onceki = [d for d in (y.get("degisiklikler") or []) if d.get("op") != "cati_varyanti"]
    try:
        t = celik.tanim_oku(aday)
        for d in onceki:
            t = varyant.tanim_uygula(t, d)
    except varyant.VaryantHatasi:
        return _NEYI_DEGISTIRELIM
    return _celik_ornekleri(katalog, aday, t, onceki)


_NEYI_DEGISTIRELIM_YENI = ("Planda neyi değiştirelim? Örneğin \"salonu 50 cm büyüt\", \"mutfağa 120x120 pencere ekle\", \"çatı kırma olsun\" ya da "
                           "\"dış duvarlar 140 olsun\" yazabilirsiniz; planı onaylıyorsanız Onayla'ya basın.")


_BASKA_DEGISIKLIK = "Başka bir değişiklik isterseniz yazın; planı onaylıyorsanız Onayla'ya basın."


def _bilgi_disi_cumle(k: Konusma, t: dict, aday: dict) -> bool:
    """Mesajda müşteri/antet bilgisi dışında bir cümle var mı (oda büyüt, kapı, çatı, pencere, belirsiz…)? Banka yolunun bilgi denetimi
    (`_bilgi_cumlesi`) cümle cümle; boş cümle sayılmaz (kod incelemesi üçüncü tur A: `degisiklik_var` oda ve kapı isteklerini tanımıyordu)."""
    try:
        y = varyant._kur(t)
    except varyant.VaryantHatasi:
        y = None
    r = CO.oku(k.d.get("son_metin") or "", t, aday, y=y)
    llm = getattr(k, "son_llm", None) or {}
    return any(p["tur"] != "bos" and not (p["tur"] == "baska" and _bilgi_cumlesi(p, llm)) for p in r["parcalar"])


def _yeni_plan_sorusu(k: Konusma, metin: str, gerekce: str = "yeni plan: değişiklik okunmadı") -> Karar:
    """Yeni plan revizyonunda soru: soru bütçesi işler, okuma alanı bırakılmaz ve plan bayide kalır (aşama `onay_bekliyor`): sonraki
    cevap yine LLM düzenleyicisine gider, bayi doğrudan onaylayabilir (ikinci tur bulgu 1)."""
    k.d["soru_sayisi"] += 1
    k.d["son_soru_alani"] = "yeni_plan_degisiklik"
    k.d["asama"] = "onay_bekliyor"
    if k.d["soru_sayisi"] > MAX_SORU:
        return _bitir(k, Karar(eylem="yonlendir", gerekce="soru sınırı", mesaj="Talebi netleştiremedim. " + YONLENDIRME))
    return _bitir(k, Karar(eylem="sor", soru_alani="yeni_plan_degisiklik", mesaj=metin, gerekce=gerekce))


_ODA_OLCUSU = re.compile(r"\b(?:buyu|kucul|genisle|daral|uzat|kisalt)\w*")
ODA_YONU = "{} isteği için odayı, yönü ve ölçüyü bu planın altına yazın (örn. \"salonu sağa 1 metre büyüt\")."


_SIRALI_ISTEK = re.compile(r"\b(olsun|olacak|yapal[ıi]m|b[üu]y[üu]telim|b[üu]y[üu]t|k[üu][çc][üu]ltelim|kald[ıi]ral[ıi]m|kald[ıi]r|ekleyelim|ekle|de[ğg]i[şs]tirelim)"
                           r"\s+(?!(?:isti|m[ıiuü]|diye|l[üu]tfen|art[ıi]k|gerek|laz[ıi]m|abi|hocam|yar[ıi]m|\d+ ?(?:m|cm|metre|santim)\b)\w*)(?=\w)", re.I)


def _celik_notu(k: Konusma, sozler) -> None:
    """İE-50 (canlı, 27 Aralık 2026 01:32: "KT-10, salonu 1 metre büyütelim" yazan bayiye plan hiç gitmedi): çelikte yapılamayan istek not
    edilir. Oda büyütme yönüyle yazılınca yapılabildiğinden (`banka_germe`) not değil, yön sorusu olur."""
    for x in sozler:
        x = re.sub(r"^(?:ama|birde|bir de|bi de|bide|ve|ayrıca|hem)\s+", "", str(x or "").strip(" ,.;"), flags=re.I)
        if _OVGU_YALIN.fullmatch(x) or _SEVK_ADRESI.match(x):
            continue                                            # "fena değil ama …": övgü istek değildir
        if _soru_cumlesi(x) and not _RICA.search(CO.norm(x)):
            continue                                            # soru istek değildir; cevabı `_yan_soru`
        hedef = k.oda_yonu if getattr(k, "banka_germe", False) and _ODA_OLCUSU.search(CO.norm(x)) and "pencere" not in CO.norm(x) else k.yapilamayan
        if x and not any(_soz_ayni(x, y) for y in hedef):
            hedef.append(x)


def _celik_degisiklikler(k: Konusma, katalog: Katalog, aday: dict, t: dict, onceki: list[dict], ayni_proje: bool,
                         kap_cumle: list[str] | tuple = ()) -> tuple[list[dict], set[str]] | Karar:
    """Bu mesajın (ve set sunulurken saklanan isteğin) çelik değişiklikleri, bayinin sözünden cümle cümle (K18). Dönen: ([op, …], okunan
    türler) ya da sorulacak/yönlendirilecek Karar. Sıra (kapanış incelemesi 13.10): önce desteklenmeyen LLM varyantı ve revizyonda tanınmayan
    cümle yönlendirilir (soru sormadan: sorulan soru öteki isteği düşürmesin), sonra ekleme/kaldırma, sonra revizyonda olumsuz ya da
    belirsiz cümle sorulur, en son pencere cümleleri sırayla çözülür (belirsiz olan için soru; öteki değişiklikler soruyla bekler).
    İlk planda (r01) tanınmayan cümle talep bilgisidir (bina özellikleri, özel istekler; zarfa gider)."""
    sec = k.d.pop("okuma_secilen", None)
    if sec:                                                     # okuma sorusu cevaplandı: hazır değişiklikler + kalan pencere cümleleri
        return _pencereleri_coz(k, aday, t, onceki, list(sec.get("hazir") or []), list(sec.get("kalan") or []), set(sec.get("okunan") or []))
    lo = getattr(k, "llm_degisiklik", None)
    if lo and lo.get("durum") == "tamam" and ayni_proje:      # İE-14 PR-3: LLM-önce revizyon okuması (ayar açıkken; worker hesaplar)
        return _llm_degisiklikler(k, katalog, aday, t, onceki, lo)
    istek = k.d.pop("celik_istek", None)
    metin = "\n".join(x for x in ((istek or {}).get("metin"), k.d.get("son_metin")) if x)
    llm = dict(getattr(k, "son_llm", None) or {})
    if istek:
        il = istek.get("llm") or {}
        llm = {**llm, "pencere": bool(il.get("pencere") or llm.get("pencere")),
               "varyantlar": list(il.get("varyantlar") or []) + list(llm.get("varyantlar") or [])}
    taban = katalog.aday(aday.get("referans_model")) if aday.get("referans_model") else None
    kat_aday = taban if (taban and taban.get("varyantlar")) else aday
    try:
        y = varyant._kur(t)                                     # cephe yüzlerden (L planda ortaya göre tahmin yanılabilir; geometri hakemi 13.10)
    except varyant.VaryantHatasi:
        y = None
    not_al = getattr(k, "istek_notu", False)                    # İE-50: yapılamayan istek planı durdurmaz, not edilir (`_istek_notu`)
    if not_al:
        metin = _celik_soz_duzelt(metin)
        if ciftler := _oda_olcu_ciftleri(metin, [m["ad"] for m in t.get("mahaller", []) if m["ad"] in {p.get("mahal") for p in CO.pencere_adaylari(t, y)}]):
            metin = ", ".join(f"{o} penceresi {x} olsun" for o, x in ciftler)
        # "verandası çok küçük kalmış, 2 metre olsun en az" (canlı, 27 Aralık 2026 05:32): veranda çelikte otomatik değişmez; cümlenin bütünü not
        veranda = [h for h in re.split(r"(?<=[.!?;])\s+|\n+", metin) if re.search(r"\b(?:veranda|sundurma|teras)\w*", CO.norm(h)) and not re.search(r"\bpencere\w*|\bcam\w*|\bcati\w*|\bduvar\w*|\bsalon\w*|\bmutfa\w*|\boda\w*", CO.norm(h))
                   and (_DILEK.search(CO.norm(h)) or _BUYUT.search(CO.norm(h)) or _KUCULT.search(CO.norm(h)))] if ayni_proje else []
        if veranda:
            _celik_notu(k, veranda)
            llm["varyantlar"] = [v for v in llm.get("varyantlar") or [] if not str(v.get("tur") or "").startswith("veranda")]
            for h in veranda:
                metin = metin.replace(h, " ")
        metin = re.sub(r"\b(\d{2,3}) (\d{2,3})(?= (?:olsun|olacak|yap))", r"\1x\2", _SIRALI_ISTEK.sub(r"\1, ", metin))      # "salonu 1 metre büyütelim arka mutfak penceresi 60 90 olsun birde çatı …"
    r = CO.oku(metin, t, kat_aday, ipucu=bool(llm.get("pencere")), y=y)
    # 0) çatı seçeneği olmayan modele (Ç8201, KT'ler) K/L çatı isteği sessizce düşmez (altıncı tur; PR-2a'dan kalma): revizyonda
    #    yönlendirilir, ilk planda plan katalog çatısıyla çizilir ve bu söylenir
    if not kat_aday.get("varyantlar") and any(p["tur"] == "cati" and not p["olumsuz"] and CO.cati_secenekleri(p["metin"]) & {"k", "l"}
                                              for p in r["parcalar"]):
        ad = aday.get("gosterim") or aday["kod"]
        if ayni_proje and not_al:
            k.yapilamayan += [p["metin"].strip(" ,.;") for p in r["parcalar"] if p["tur"] == "cati" and not p["olumsuz"]]
        elif ayni_proje:
            return _bitir(k, Karar(eylem="yonlendir", gerekce="çatı seçeneği olmayan modelde çatı isteği",
                                    mesaj=f"{ad} modelinin çatı seçeneği yok (yalnız katalog çatısı); çatı değişikliği otomatik yapılamıyor. " + YONLENDIRME))
        else:
            k.bekleyen_not = (k.bekleyen_not or "") + f"{ad} modelinin çatı seçeneği yok; plan katalog çatısıyla çizilir. "
    # 0b) "uygulayamadım" güvenlik ağı (Lokman, 13.10: ilk planda da revizyonda da değişiklik isteği taşıyan hiçbir cümle sessizce düşmez;
    #     okunamayan istek bayiye açıkça yazılır ya da yönlendirilir). Revizyonda okunamayan cümle aşağıda yönlendirilir; ilk planda
    #     pencere, dış 140, ekleme, çatı şekli ya da oda isteği taşıyan okunamayan cümle bayiye yazılır (cümle bölme yanılsa da istek görünür
    #     kalır). Çatı seçimi (kod, K/L, katalog) sayılmaz: onu kod ya da set belirler ("Ç8801L müşterimiz için" çatıyı uygular). Soru ve
    #     olumsuz cümlede uygulanacak bir şey yoktur (olumsuz pencere/dış 140 aşağıda sorulur).
    if not ayni_proje:
        def _istek(p: dict) -> bool:
            i = p.get("isaret") or {}
            degisiklik = i.get("pencere") or i.get("dis140") or i.get("ekle") or i.get("cati_sekil") or p.get("oda_istegi")
            return not p["olumsuz"] and ((p["tur"] == "baska" and bool(degisiklik))
                                         or (p["tur"] == "belirsiz" and p.get("neden") == "genel" and bool(p.get("sifat"))))
        okunamayan = [p["metin"].strip(" ,.;") for p in r["parcalar"] if _istek(p)]
        if not_al:
            _celik_notu(k, okunamayan)
        elif okunamayan:
            k.bekleyen_not = (k.bekleyen_not or "") + "".join(
                f"\"{_kisalt(m)}\" isteğini otomatik uygulayamadım; plan okuyabildiklerimle çizilir. " for m in okunamayan[:3])
    # 1) desteklenmeyen LLM varyantı (ayna, oda, kapı, veranda …): soru sormadan yönlendirme. Pencere ve "diger" metinden okunur.
    for v in llm.get("varyantlar") or []:
        tur = str(v.get("tur") or "")
        if tur.startswith("pencere") or tur == "diger":
            continue
        if tur == "cati_degistir":
            if r["cati"]:
                continue                                        # çatı cümlesi okundu (katalog/K/L); `_celik_dali` seçti
            if kap_cumle and not any((p.get("isaret") or {}).get("cati") or (p.get("isaret") or {}).get("cati_sekil")
                                     for p in r["parcalar"] if p["metin"] not in kap_cumle):
                continue                                        # LLM kaplama cümlesini çatı değişikliği okudu (canlı K8): kaplama kuralı işledi;
                #                                                 kaplama cümlesinin kendi çatı işareti sayılmaz (canlı D3: "çatı kiremidi olsun")
            if not_al:
                _celik_notu(k, [v.get("aciklama") or VARYANT_ADI.get(tur, tur)])
                continue
            return _bitir(k, Karar(eylem="yonlendir", gerekce=f"çelikte varyant henüz desteklenmiyor: {tur}",
                                    mesaj=f"\"{v.get('aciklama', '')}\" değişikliği çelik modelde otomatik yapılamıyor"
                                          + ("; çatı için katalog çatısı, K ya da L seçilebilir. " if kat_aday.get("varyantlar") else ". ") + YONLENDIRME))
        if not_al:
            _celik_notu(k, [v.get("aciklama") or VARYANT_ADI.get(tur, tur)])
            continue
        return _bitir(k, Karar(eylem="yonlendir", gerekce=f"çelikte varyant henüz desteklenmiyor: {tur}",
                                mesaj=f"\"{v.get('aciklama', '')}\" değişikliği çelik modelde henüz otomatik yapılamıyor. " + YONLENDIRME))
    # 2) revizyonda tanınmayan içerik: bina özelliği (renk, malzeme) değilse yönlendirme (K21: yanlış uygulanmaz, sessizce düşmez)
    if ayni_proje:
        baska = [p["metin"] for p in r["parcalar"] if p["tur"] == "baska" and not _bilgi_cumlesi(p, llm) and p["metin"] not in kap_cumle]
        if baska and not_al:
            _celik_notu(k, baska)
        elif baska:
            # gerekçe günlüğe yazılır (vps/agent.py): bayinin cümlesi yalnız bayiye giden mesajda (mesaj metni günlüğe yazılmaz)
            return _bitir(k, Karar(eylem="yonlendir", gerekce="çelik revizyonunda otomatik yapılamayan istek (cümle bayiye söylendi)",
                                    mesaj=f"\"{_kisalt(baska[0].strip(' ,.;'))}\" isteği çelik modelde otomatik yapılamıyor (otomatik yapabildiklerim: "
                                          "pencere ölçüsü, çatı katalog/K/L, dış duvarlar 140'lık). " + YONLENDIRME))
    # 3) pencere ekleme ya da kaldırma: 8a'da yalnız ölçü (ölçü yazılmış olsa da mevcut pencere değiştirilmez). Pencere sözü taşımayan ekleme
    #    cümlesi oda eklemedir ("bir yatak odası daha ekleyelim"; BK-15): gerekçe ve mesaj odayı söyler, pencereyi değil
    if r["ekle_kaldir"] and not_al:
        _celik_notu(k, [p["metin"] for p in r["parcalar"] if p["tur"] == "ekle_kaldir"])
    elif r["ekle_kaldir"]:
        ek = [p for p in r["parcalar"] if p["tur"] == "ekle_kaldir"]
        oda = any(not (p.get("isaret") or {}).get("pencere") for p in ek)
        pencere = any((p.get("isaret") or {}).get("pencere") for p in ek)
        if oda:
            return _bitir(k, Karar(eylem="yonlendir", gerekce="çelik katalog modelinde oda ekleme/kaldırma otomatik yapılamıyor"
                                                               + (" (pencere ekleme/kaldırma da: 8a yalnız ölçü)" if pencere else ""),
                                    mesaj="Oda ekleme ya da kaldırma " + ("ve pencere ekleme ya da kaldırma " if pencere else "")
                                          + "çelik modelde otomatik yapılamıyor. " + YONLENDIRME))
        return _bitir(k, Karar(eylem="yonlendir", gerekce="çelikte pencere ekleme/kaldırma otomatik yapılamıyor (8a: yalnız ölçü)",
                                mesaj="Pencere ekleme ya da kaldırma çelik modelde otomatik yapılamıyor; mevcut pencerenin ölçüsünü değiştirebilirim. " + YONLENDIRME))
    # 4) olumsuz/soru biçimli ya da belirsiz cümle, okunamayan çatı isteği → sor (K21). İlk planda yalnız gerçek değişiklik soruları:
    #    pencere/dış 140 cümlesi olumsuz ya da soru biçimliyse ("… olabilir mi?") ve belirsizlik bir değişiklikten geliyorsa (karma, ölçü
    #    dışı sayı, üç ölçü, "duvarlar 140"); oda listesi, çatı sorusu ("Ç8801K olur mu?", "çatı K mı L mi?") ilk planda talep
    #    bilgisidir — çatıyı set ya da kod belirler (geometri hakemi ikinci ve üçüncü tur). Duvar cümlesi soru biçimliyse yalnız 140 değeri
    #    taşıyorsa sorulur ("duvarlar 140 olabilir mi?" değişiklik isteğidir; "dış duvar kalınlığı ne kadar?" bilgi sorusudur; dördüncü tur).
    if ayni_proje:
        sor = bool(r["olumsuz"] or r["belirsiz"] or r["cati_belirsiz"])
    else:
        sor = any((p["olumsuz"] and p["tur"] in ("pencere", "dis140")) or (p["tur"] == "belirsiz" and p.get("neden") in ("karma", "sayi", "olcu"))
                  or (p["tur"] == "belirsiz" and p.get("neden") == "dis" and (not p["olumsuz"] or p.get("d140")))
                  for p in r["parcalar"])
    if sor and not_al and (not r["cati_belirsiz"] or not _cati_kodlari(katalog, aday)) and all(any(_soz_ayni(p["metin"], x) for x in [*k.yapilamayan, *k.oda_yonu]) for p in r["parcalar"]
                                                         if p["olumsuz"] or p["tur"] == "belirsiz"):
        sor = False                                             # İE-50: anlaşılmayan cümle zaten not edildi ("bir oda daha ekleyelim")
    if sor:
        return _soru(k, "okuma_metin", "Anlayamadım. " + _celik_ornekleri(katalog, aday, t, onceki))
    if llm.get("pencere") and not r["pencereler"]:
        return _soru(k, "okuma_metin", "Hangi odanın penceresini hangi ölçüye değiştirelim? (örn. \"mutfak penceresi 120x120\")")
    # 5) değişiklikler
    okunan: set[str] = set()
    ops: list[dict] = []
    if r["cati"]:
        okunan.add("cati")                                      # aday zaten o çatı (`_celik_dali` seçti); op zarfta
    if r["dis140"]:
        okunan.add("dis140")
        if _zaten_140(t, onceki):                               # üretilen plan ilk mesajdaki istekle zaten 140 çizilmiş olabilir (inceleme C1)
            k.not_dus("kural", "dış 140 zaten uygulanmış; yinelenmedi")
        else:
            ops.append({"op": "dis_karkas_140", "aciklama": "dış duvarlar 140'lık karkas (16,5 cm)"})
    pencereler = [p for p in r["pencereler"] if not p.get("olumsuz") and not p.get("ekle_kaldir")]
    if pencereler:
        okunan.add("pencere")
    return _pencereleri_coz(k, aday, t, onceki, ops, pencereler, okunan)


def _zaten_140(t: dict, onceki: list[dict]) -> bool:
    """Dış karkas zaten 140 mı: önceki revizyonda uygulanmış ya da tanımın dış sınıfı 140 (KT-03; ilk mesajdaki istekle üretilen plan)."""
    return any(o.get("op") == "dis_karkas_140" for o in onceki) or \
        bool(re.match(r"\s*140", str(((t.get("duvar_siniflari") or {}).get("dis") or {}).get("profil") or "")))


def _cati_kodlari(katalog: Katalog, aday: dict) -> set[str]:
    taban = katalog.aday(aday.get("referans_model")) if aday.get("referans_model") else None
    kat = taban if (taban and taban.get("varyantlar")) else aday
    return {kat["kod"], *(kat.get("varyantlar") or [])} if kat.get("varyantlar") else set()


def _llm_cati(k: Konusma, katalog: Katalog, aday: dict) -> str | None:
    """İE-14 PR-3: LLM-önce okumada çatı işlemi (kod denetler: bu modelin varyantı mı)."""
    from . import degisiklik_okuyucu as DO
    lo = getattr(k, "llm_degisiklik", None)
    if not lo or lo.get("durum") != "tamam":
        return None
    d = DO.denetle(lo, [], _cati_kodlari(katalog, aday))
    return next((o["kod"] for o in d["ops"] if o["op"] == "cati_varyanti"), None)


def _llm_degisiklikler(k: Konusma, katalog: Katalog, aday: dict, t: dict, onceki: list[dict], lo: dict) -> tuple[list[dict], set[str]] | Karar:
    """İE-14 PR-3 · LLM-önce okuma: LLM'in işlemleri kodla ayıklanır (`degisiklik_okuyucu.denetle`); çatı `_celik_dali`da seçildi. Çevrilemeyen
    istek revizyonda yönlendirilir, bayinin sözüyle ("… otomatik uygulayamadım"; sessiz düşme yok); iki aday "1 / 2 / Hiçbiri"."""
    from . import degisiklik_okuyucu as DO
    try:
        y = varyant._kur(t)
    except varyant.VaryantHatasi:
        y = None
    pencereler = CO.pencere_adaylari(t, y)
    germe = bool(lo.get("germe"))                               # İE-23 PR-2a: okuma germeli yapıldıysa (ayar banka_germe) oda işlemleri
    d = DO.denetle(lo, pencereler, _cati_kodlari(katalog, aday), odalar=[m["ad"] for m in t.get("mahaller", [])] if germe else None)
    k.not_dus("kural", f"LLM-önce okuma: {len(d['ops'])} işlem, {len(d['uygulanamaz'])} uygulanamaz" + (", soru" if d["sor"] else ""))
    if d["uygulanamaz"] and getattr(k, "istek_notu", False):
        _celik_notu(k, d["uygulanamaz"])
    elif d["uygulanamaz"]:
        alinti = "; ".join(f"\"{numara.maskele(x)[:80]}\"" for x in d["uygulanamaz"][:3])
        return _bitir(k, Karar(eylem="yonlendir", gerekce=f"LLM-önce okuma: {len(d['uygulanamaz'])} istek otomatik uygulanamıyor",
                                mesaj=f"{alinti} isteğini otomatik uygulayamadım. Otomatik yapabildiklerim: pencere ölçüsü, çatı seçeneği, dış duvarlar "
                                      "140'lık karkas" + (", oda büyütme ve küçültme" if germe else "") + ". " + YONLENDIRME))
    if d.get("yon_sor") and getattr(k, "istek_notu", False) and d["ops"]:      # İE-50: öteki değişiklikler çizilir, yön planın altında sorulur
        k.oda_yonu += [numara.maskele(str(x))[:80] for x in d["yon_sor"][:3]]
    elif d.get("yon_sor"):                                      # İE-23 PR-2a: oda büyütmede yön yok; plan bayide kalır, soru sorulur
        soz = numara.maskele(str(d["yon_sor"][0]))[:80]
        return _yeni_plan_sorusu(k, f"\"{soz}\" için yönü yazar mısınız: öne, arkaya, sola ya da sağa? (örn. \"salonu sağa 50 cm büyüt\") "
                                    + _BASKA_DEGISIKLIK, "banka germe: yön yok")
    zaten140 = _zaten_140(t, onceki)
    ops = [o for o in d["ops"] if o["op"] != "cati_varyanti" and not (o["op"] == "dis_karkas_140" and zaten140)]   # kural yoluyla aynı: yinelenmez
    okunan = {{"pencere_olcu": "pencere", "dis_karkas_140": "dis140"}.get(o["op"], o["op"]) for o in ops}
    if d["sor"]:
        ortak = {"hazir": ops, "kalan": [], "okunan": sorted(okunan), "tanim": aday.get("tanim"), "kod": aday["kod"], "degisiklikler": onceki,
                 "mahaller_t": [{"ad": m["ad"], "islev": m.get("islev") or []} for m in t.get("mahaller", [])]}
        tur = "secim" if d["sor"].get("olcu") else "olcu"
        return _okuma_sor(k, {**ortak, "tur": tur, "adaylar": d["sor"]["adaylar"], **({"olcu": d["sor"]["olcu"]} if d["sor"].get("olcu") else {})})
    return ops, okunan


def _pencereleri_coz(k: Konusma, aday: dict, t: dict, onceki: list[dict], ops: list[dict], kalan: list[dict], okunan: set[str]) -> tuple[list[dict], set[str]] | Karar:
    """Pencere cümlelerini sırayla çözer: tek aday + ölçü → değişiklik; ölçü yok → ölçü sorusu; iki ve daha çok aday → seçim sorusu.
    Soru sorulunca hazır değişiklikler (`hazir`) ve sorulmamış cümleler (`kalan`) soruyla bekler; cevapta hepsi birlikte uygulanır."""
    kalan = list(kalan)
    while kalan:
        p = kalan.pop(0)
        adaylar = p.get("adaylar") or []
        ortak = {"hazir": ops, "kalan": kalan, "okunan": sorted(okunan), "tanim": aday.get("tanim"), "kod": aday["kod"], "degisiklikler": onceki,
                 "mahaller_t": [{"ad": m["ad"], "islev": m.get("islev") or []} for m in t.get("mahaller", [])]}
        if not adaylar:
            ek = " Bu mesajdaki öteki değişiklikleri de uygulamadım; hepsini birlikte yazabilirsiniz." if ops or kalan else ""
            return _soru(k, "okuma_metin", f"O odada pencere bulamadım. Pencereli odalar: {', '.join(p.get('odalar') or [])}. "
                                           f"Hangi odanın penceresi, hangi ölçü?{ek}")
        if not p.get("olcu"):
            return _okuma_sor(k, {**ortak, "tur": "olcu", "adaylar": adaylar})
        if len(adaylar) == 1:
            ops = ops + [_pencere_op(adaylar[0], *p["olcu"])]
            continue
        return _okuma_sor(k, {**ortak, "tur": "secim", "olcu": list(p["olcu"]), "adaylar": adaylar})
    return ops, okunan


_KAPLAMA_SATIRI = "Çatı Kaplaması"                            # çelik pafta tablosunun satırı; formun `bina_ozellikleri` anahtarı


# ── İE-20 PR-11 (D-97; geometri hakemi, üç tur) · bayinin yazdığı çatı kaplaması, çizime işlenen form seçimine göre ──
# Desen geniş, istisna dar: sözcük kökleriyle (Türkçe harfsiz, küçük harf) bakılır; kalınlık, ek ve sıra fark etmez.
_KAP_KOK = {"sandvic_panel": ("sandvic", "sandwic", "sandvij"), "osb_kiremit": ("kiremit", "kiremid", "marsilya"), "trapez_sac": ("trapez",),
            "osb_trapez": ("trapez",), "osb_shingle": ("shingle", "shingil", "shingl", "singil", "singl")}
#   "kiremid": ünsüz yumuşaması ("çatı kiremidi olsun"); "kiremit" kökü bu yazımı yakalamıyordu (BK-33 geometri hakemi, 15 Kasım 2026)
_KAP_KESIN = ("ondulin", "eternit")                            # kitapta olmayan ama yalnız çatı örtüsü olan malzemeler
_KAP_BAGLAMLI = ("sac", "galvaniz", "aluminyum", "bakir", "cinko")   # yalnız çatı / kaplama sözüyle birlikte çatı kaplamasıdır
_KAP_KENDI_BAGLAMLI = {"osb_kiremit": ("sac",), "osb_trapez": ("sac",), "trapez_sac": ("sac",)}   # kaplamanın kendi adındaki sözcük: yalnız
#   adın içinde, kendi kökünün hemen ardında ("kiremit desen sac", "kiremit desenli sac", "kiremit sac"); "kiremit istemiyorum sac olsun"
#   ve "çatı düz sac olsun" başka malzemedir (geometri hakemi, 5. tur B1)
_KAP_RENK = ("kirmizi", "reng", "renk", "tonu")                # "kiremit kırmızısı", "kiremit rengi": renk adı, kaplama değil
_KAP_BASKA_YER = ("cephe", "duvar", "zemin", "tavan", "kapi", "doseme")
_KAP_CATI_PARCASI = ("oluk", "olug", "pencere", "sacak", "sacag", "baca")   # "çatı oluğu galvaniz": çatının parçası, örtüsü değil


def _bas_harf(s: str) -> str:
    return s[:1].upper() + s[1:]                               # `capitalize` kalanı küçültür ("… + osb")


def _kap_sozcukleri(metin) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", str(metin).replace("İ", "i").replace("I", "ı").lower().translate(celik._TR)) if w]


def _kaplama_istegi_mi(metin) -> bool:
    """Serbest metin çatı kaplamasından mı söz ediyor ("çatı kiremit olsun", "kaplama shingle")? Cephe, duvar, zemin ve tavan kaplaması değil."""
    ws = _kap_sozcukleri(metin)
    return any(w.startswith("cati") for w in ws) or (any(w.startswith("kaplama") for w in ws)
                                                     and not any(w.startswith(_KAP_BASKA_YER) for w in ws))


def _kap_oteki_malzemeler(deger, kap: str, baglam: bool = True) -> set[str]:
    """Metinde anılan, `kap` dışındaki çatı malzemelerinin kökleri ("kiremit", "galvaniz", "tekkat"). "kiremit kırmızısı" renk adıdır.
    `baglam` False ise yalnız çatıya özgü malzemeler sayılır ("sac" cephe de olabilir). Çatının bir parçasına yazılan metal ("çatı oluğu
    galvaniz", "alüminyum çatı penceresi") çatı örtüsü değildir."""
    ws = _kap_sozcukleri(deger)
    ws = [w for i, w in enumerate(ws) if not (w.startswith(("kiremit", "kiremid")) and i + 1 < len(ws) and ws[i + 1].startswith(_KAP_RENK))]
    kendi_kok = _KAP_KOK.get(kap, ())
    oteki_kok = tuple({x for a, ks in _KAP_KOK.items() if a != kap for x in ks} - set(kendi_kok)) + _KAP_KESIN
    bulunan = {kok for w in ws for kok in oteki_kok if w.startswith(kok)}
    bitisik = "".join(ws)
    if kap != "tek_kat_panel" and (any(x in bitisik for x in ("tekkatpanel", "tekkatlipanel", "tekkatsac")) or bitisik == "tekkat"):
        bulunan.add("tekkat")
    if kap in _KAP_KENDI_BAGLAMLI and any(w.startswith(kendi_kok) for w in ws):
        baglam = True                                          # kendi adını anan söz çatıdan söz eder ("kiremit istemiyorum sac olsun")
    if baglam:
        parca = lambda n: 0 <= n < len(ws) and ws[n].startswith(_KAP_CATI_PARCASI)
        for i, w in enumerate(ws):
            sonraki = parca(i + 1) or (i + 1 < len(ws) and ws[i + 1].startswith("cati") and parca(i + 2))
            if w.startswith(_KAP_CATI_PARCASI) or parca(i - 1) or (sonraki and not (i and ws[i - 1].startswith("cati"))):
                continue                                       # "oluğu galvaniz", "alüminyum çatı penceresi"; "çatı galvaniz, pencere …" değil
            adinda = bool(kendi_kok) and i > 0 and (ws[i - 1].startswith(kendi_kok)
                                                    or ws[i - 1].startswith("desen") and i > 1 and ws[i - 2].startswith(kendi_kok))
            bulunan |= {kok for kok in _KAP_BAGLAMLI if w.startswith(kok) and not (adinda and kok in _KAP_KENDI_BAGLAMLI.get(kap, ()))}
    return bulunan


def _kaplama_kiyasi(deger, kap: str, adlar=(), satir: bool = False, baglam: bool = True) -> str:
    """Bayinin yazdığı değer, çizime işlenen kaplamaya (`kap`, kural kitabının anahtarı) göre nedir:
    "ayni"  yalnız o kaplamanın adı (formun yazdığı değer, kitaptaki ad ya da adın ilk sözcüğü): tablo gösterir, ayrıca yazılmaz;
    "baska" başka bir çatı malzemesini anıyor ("kiremit", "galvaniz sac", "sandviç yerine shingle"), ya da tablonun "Çatı Kaplaması"
            satırına (`satir`) seçilen kaplamayı anmayan bir değer yazılmış ("onduline"): bayinin son sözü form seçimiyle çelişir;
    "ek"    başka malzeme anmıyor ("sandviç panel 5 cm", "çift kat yalıtım"): seçim işlenir, söz özel istekte kalır (bilgi düşmez).
    `baglam` False ise (çatıdan söz etmeyen satır ya da istek) yalnız çatıya özgü malzemeler sayılır ("sac" cephe de olabilir)."""
    d = varyant._norm(str(deger))
    if d in {varyant._norm(x) for ad in (*adlar, varyant.kaplama_adi(kap)) if ad for x in (str(ad), str(ad).split()[0])} \
            or d == varyant._norm(varyant.kaplama_kitap_adi(kap)):       # pafta tablosunun yazdığı ad da aynı kaplamadır (hakem 5. tur B3)
        return "ayni"
    ws = _kap_sozcukleri(deger)
    kendi_kok = _KAP_KOK.get(kap, ())
    kendi = any(w.startswith(kendi_kok) for w in ws) if kendi_kok else False
    if kap == "tek_kat_panel":
        bitisik = "".join(ws)
        kendi = kendi or any(x in bitisik for x in ("tekkatpanel", "tekkatlipanel", "tekkatsac")) or bitisik == "tekkat"
    return "baska" if _kap_oteki_malzemeler(deger, kap, baglam) or (satir and not kendi) else "ek"


def _kaplama_satiri_mi(anahtar) -> bool:
    """Özellik satırının adı çatı kaplamasını mı anlatıyor? Tablonun "Çatı Kaplaması" satırı ve LLM'in başka yazdığı adlar ("Kaplama",
    "Çatı kaplama", "Çatı Malzemesi", "Çatı"); tablonun öteki satırları (renk, çatı şekli, eğim) değil."""
    ad = celik.satir_adi(anahtar)
    if ad:
        return ad == _KAPLAMA_SATIRI
    ws = _kap_sozcukleri(anahtar)
    return (any(w.startswith("cati") for w in ws) or bool(ws) and ws[0].startswith("kaplama")) \
        and not any(w.startswith(("renk", "reng") + _KAP_CATI_PARCASI) for w in ws)


# D-106 (Lokman, kart 15 Kasım 2026 10:08:33 UTC "Üç cümle"): çelik formda kaplama seçilmeden, formdan sonra mesajla yazılan çatı kaplaması
# çizime işlenmez; söz talebe (özel istek) yazılır ve bayiye bu üç cümle söylenir. Metin kartta onaylandı; harfi harfine.
YAZILAN_KAPLAMA_NOTU = ("Mesajınızda çatı kaplaması yazdınız. Planı modelin kendi çatı kaplamasıyla çizdim. "
                        "Yazdığınız kaplamayı talebe yazdım. ")


# D-113: zarfta duran ama bayinin değişikliği olmayan işlemler ("Uygulanan" metnine, PDF başlığına ve LLM bağlamına yazılmaz).
_BAYI_DISI = ("standart_kaplama",)


def _baska_kaplama_sozu(soz: str, kap: str, adlar=()) -> bool:
    """Serbest söz (özel istek ya da bayinin cümlesi) `kap` dışında bir çatı kaplaması mı anıyor? Çatıdan söz etmeyen cephe, duvar, zemin
    sözü sayılmaz ("dış cephe trapez sac"); "çatı" demeyen sözde yalnız çatıya özgü malzeme sayılır ("kiremit olsun")."""
    cati = _kaplama_istegi_mi(soz)
    if not cati and any(w.startswith(_KAP_BASKA_YER) for w in _kap_sozcukleri(soz)):
        return False
    return _kaplama_kiyasi(soz, kap, adlar, baglam=cati) == "baska"


def _mesajin_kaplama_cumleleri(k: Konusma, aday: dict, kap: str, adlar=()) -> list[str]:
    """Bayinin BU mesajında, çizime işlenmiş kaplamadan (`kap`) başka bir çatı kaplaması isteyen cümleler (K18: kural bayinin kendi
    sözünü okur; LLM cümleyi özellik satırına, özel isteğe ya da çatı değişikliğine yazmış olabilir, hiç yazmamış da olabilir). Cümle
    `celik_okuma` ile bölünür. Yalnız yalın kaplama cümlesi sayılır: olumsuz ve soru biçimi ("… olabilir mi?"), oda, pencere, dış 140,
    ekleme ve çatı şekli işareti taşıyan cümle sayılmaz (onlar bugünkü yoldan sorulur ya da yönlendirilir; K21)."""
    metin = k.d.get("son_metin") or ""
    if not metin.strip():
        return []
    try:
        t0 = celik.tanim_oku(aday)
        try:
            y = varyant._kur(t0)
        except varyant.VaryantHatasi:
            y = None
        parcalar = CO.oku(metin, t0, aday, y=y)["parcalar"]
    except Exception:                                          # okuma düşerse kural susar: bugünkü yol (yönlendirme) işler
        return []
    return [p["metin"] for p in parcalar
            if p["tur"] == "baska" and not p.get("olumsuz") and not p.get("odalar") and _yalin_kaplama_isareti(p)
            and _baska_kaplama_sozu(p["metin"], kap, adlar)]


def _cati_isareti_yalniz_malzemeden(p: dict) -> bool:
    """Canlı deneme D3 (16 Kasım 2026, v2026.11.16a): "çatı kiremidi olsun". Okuyucu (`celik_okuma`) harfsiz "çatı" cümlesinde tanıdığı bir
    renk ya da malzeme sözü bulamazsa cümleyi çatı şekli isteği işaretler; "kiremidi", "şıngıl", "ondulin", "alüminyum" yazımlarını tanımaz.
    Cümlede şekil, eğim, yön sözü (`cati_geo`) ve çatı seçimi sözü (`cati_secim`: harf, kod, "katalog") yoksa işaretin tek nedeni budur.
    Cümlenin çatı kaplaması olup olmadığına kaplama kuralının kendi kökleri karar verir (`_baska_kaplama_sozu`)."""
    return bool((p.get("isaret") or {}).get("cati_sekil")) and not p.get("cati_geo") and not p.get("cati_secim")


def _yalin_kaplama_isareti(p: dict) -> bool:
    """Cümle yalın kaplama cümlesi olabilir mi: pencere, dış 140 ve ekleme işareti yok; çatı işareti yok ya da yalnız tanınmayan malzeme
    yazımından (`_cati_isareti_yalniz_malzemeden`)."""
    i = p.get("isaret") or {}
    if i.get("pencere") or i.get("dis140") or i.get("ekle"):
        return False
    return not (i.get("cati") or i.get("cati_sekil")) or _cati_isareti_yalniz_malzemeden(p)


def _kaplama_cumlesini_talebe_yaz(k: Konusma, t: Talep, metin: str | None) -> Talep:
    """İE-20 PR-11 eki (canlı deneme K7, 15 Kasım 2026, v2026.11.15d). Çelik formda çatı kaplaması seçildi, plan henüz çizilmedi; bayi
    sohbette başka bir çatı kaplaması yazdı ("çatı kiremit olsun"). Canlıda LLM cümleyi hiçbir alana yazmadı: plan form seçimiyle çizildi,
    söz talebe yazılmadı, bayiye söylenmedi (sessiz düşme). Kural bayinin kendi cümlesini okur (K18):
    - LLM bu mesajda kaplamayı bir özellik satırına ya da özel isteğe yazmadıysa cümle özel isteğe yazılır. İlk planda `_kaplama_sozleri`
      onu bayinin son sözü sayar: form seçimi çizime işlenmez, bayiye söylenir (`_celik_is_emri_uret`).
    - LLM cümleyi çatı değişikliği (`cati_degistir`) okuduysa ve mesajda çatı seçimi (katalog, K, L) ya da çatı şekli sözü yoksa o
      varyant düşer: kaplama isteği çatı şekli isteği değildir, plan onun yüzünden geri çevrilmez.
    Açık plan varken (revizyon) dokunulmaz: zarftaki kaplama işlemini `_celik_is_emri_uret` bayinin cümlesiyle çıkarır. Form mesajının
    kendisi bugünkü yoldan gider.
    D-106 (Lokman, kart 15 Kasım 2026 10:06:51 UTC "Evet, talebe yazılsın"): formda kaplama standart kaldıysa da bayinin formdan sonra
    yazdığı çatı kaplaması cümlesi aynı yoldan talebe yazılır; cümleler `taslak.yazilan_kaplama`'da durur, plan kesinleşince bayiye
    `YAZILAN_KAPLAMA_NOTU` söylenir (yazılan kaplama modelin kendi kaplamasıysa söylenmez)."""
    ts = k.d["taslak"]
    kap = ts.get("form_kaplama") or ""            # "": formda kaplama standart kaldı (D-106): her çatı kaplaması sözü sayılır
    if getattr(k, "celik_formu", None) is None and not ts.get("form") and (metin or "").strip() and not _acik_plan_var(k):
        # D-188 (BK-94 tur 5; Lokman, kart 30 Kasım 2026 20:41:10 UTC "Çelikteki üç cümle"): formsuz talepte bayinin yazdığı çatı
        # kaplaması cümlesi saklanır; prefabrik plan çizilince (`_is_emri_uret`) modelin kendi kaplamasından başkaysa söz talebe yazılır ve
        # bayiye D-106'nın üç cümlesi söylenir. Çelik yolu bu kaydı okumaz (formsuz çelik bugünkü gibi).
        pf = _yalin_kaplama_cumleleri(metin)
        if pf:
            ts["yazilan_kaplama_pf"] = [*(ts.get("yazilan_kaplama_pf") or []), *(c for c in pf if c not in (ts.get("yazilan_kaplama_pf") or []))]
    if getattr(k, "celik_formu", None) is not None or ts.get("form") != "celik" or not (metin or "").strip() or _acik_plan_var(k):
        return t
    adlar = (ts.get("form_kaplama_yazi"),) if kap else ()
    cumleler = [c.strip(" ,") for c in re.split(r"[\n.!?;]+", metin) if c.strip(" ,") and _baska_kaplama_sozu(c, kap, adlar)]
    if not kap:                                   # D-106: soru ve olumsuz cümle kaplama isteği değildir (revizyondaki kuralla aynı; K21)
        soru = {c.strip(" ,") for c in re.findall(r"([^\n.!?;]+)\?", metin)}
        cumleler = [c for c in cumleler if c not in soru
                    and not any(CO._SORU_T.fullmatch(w) or CO._OLUMSUZ_T.fullmatch(w) for w in CO.norm(c).split())]
    if not cumleler:
        return t
    if not kap:                                   # D-106: plan kesinleşince bayiye söylenir (`YAZILAN_KAPLAMA_NOTU`)
        ts["yazilan_kaplama"] = [*(ts.get("yazilan_kaplama") or []), *(c for c in cumleler if c not in (ts.get("yazilan_kaplama") or []))]
    degisen: dict = {}
    bu = {"bina_ozellikleri": dict(t.bina_ozellikleri or {}), "ozel_istekler": list(t.ozel_istekler or []), "form_kaplama_yazi": next(iter(adlar), None)}
    if not _kaplama_sozleri(bu, kap, hepsi=True)[1]:           # LLM kaplamayı hiçbir alana yazmadı: bayinin cümlesi talebe
        degisen["ozel_istekler"] = list(t.ozel_istekler or []) + [c for c in cumleler if c not in (t.ozel_istekler or [])]
        k.not_dus("kural", "çelik formu: bayinin yazdığı başka çatı kaplaması özel isteğe yazıldı (LLM alan doldurmadı)")
    sekil = CO.cati_secenekleri(metin) or any(CO._CATI_GEO_T.fullmatch(w) for w in CO.norm(metin).split())
    if not sekil and any(v.tur == "cati_degistir" for v in t.varyantlar):
        degisen["varyantlar"] = [v for v in t.varyantlar if v.tur != "cati_degistir"]
        k.not_dus("kural", "çelik formu: kaplama cümlesinden okunan çatı değişikliği düştü (çatı seçimi ya da şekli yok)")
    return t.model_copy(update=degisen) if degisen else t


def _yalin_kaplama_cumleleri(metin: str) -> list[str]:
    """D-188: bayinin cümlelerinden herhangi bir çatı kaplamasını anan, soru ve olumsuz biçimde olmayanlar (D-106'nın formda kaplama
    seçilmemiş yolundaki süzgeçle aynı; K18, K21)."""
    cumleler = [c.strip(" ,") for c in re.split(r"[\n.!?;]+", metin or "") if c.strip(" ,") and _baska_kaplama_sozu(c, "")]
    soru = {c.strip(" ,") for c in re.findall(r"([^\n.!?;]+)\?", metin or "")}
    return [c for c in cumleler if c not in soru
            and not any(CO._SORU_T.fullmatch(w) or CO._OLUMSUZ_T.fullmatch(w) for w in CO.norm(c).split())]


def _kaplama_anahtari(yazi: str) -> str:
    """D-188: İş Emri'nin "Çatı Kaplaması" yazısı → kural kitabının anahtarı (yazı yoksa prefabriğin standardı trapez sac, D-74)."""
    ws = "".join(_kap_sozcukleri(yazi or ""))
    for anahtar, kok in (("osb_kiremit", ("kiremit", "kiremid")), ("osb_shingle", ("shingle", "shingl")), ("sandvic_panel", ("sandvic", "sandwic")),
                         ("tek_kat_panel", ("tekkat",))):
        if any(x in ws for x in kok):
            return anahtar
    return "osb_trapez" if "trapez" in ws and "osb" in ws else "trapez_sac"


def _kaplama_sozleri(ts: dict, kap: str, hepsi: bool = False) -> tuple[list[str], list[str]]:
    """Taslakta çizime işlenen kaplamayla (`kap`) ilgili sözler: (tabloda zaten görünen "ayni" satırların adları, bayinin yazdığı başka
    kaplamalar). Özellik satırı "ad: değer" biçiminde, serbest istek kendi metniyle döner. Tablonun öteki satırlarına (dış duvar, renk)
    bakılmaz. Formdan önce yazılmış söz (`form_kaplama_once`) `hepsi` False iken sayılmaz: son söz formdur."""
    bo = ts.get("bina_ozellikleri") if isinstance(ts.get("bina_ozellikleri"), dict) else {}
    adlar, ayni, baska = (ts.get("form_kaplama_yazi"),), [], []
    for a, v in bo.items():
        if v in (None, ""):
            continue
        tablo = celik.satir_adi(a)
        if tablo and tablo != _KAPLAMA_SATIRI:
            continue
        aw = _kap_sozcukleri(a)
        if not tablo and any(w.startswith(_KAP_BASKA_YER) for w in aw) and not any(w.startswith("cati") for w in aw):
            continue                                           # "Dış Cephe Kaplaması: trapez sac": çatı değil (hakem, 4. tur)
        s = _kaplama_kiyasi(v, kap, adlar, satir=tablo == _KAPLAMA_SATIRI, baglam=_kaplama_satiri_mi(a))
        if s == "ayni" and tablo == _KAPLAMA_SATIRI:
            ayni.append(a)
        elif s == "baska":
            baska.append(f"{a}: {v}")
    for x in ts.get("ozel_istekler") or []:
        if isinstance(x, str) and _baska_kaplama_sozu(x, kap, adlar):
            baska.append(x)
    if not hepsi:
        once = set(ts.get("form_kaplama_once") or [])
        baska = [x for x in baska if x not in once]
    return ayni, baska


def _talep_numarasi(k: Konusma, bayi: dict) -> str:
    """D-101 (Lokman, kartlar 15 Kasım 2026: 07:26:12 UTC "Sabit kalsın", prefabrik; 21:51:26 UTC "Çelikte de sabit kalsın"): planda
    revizyon talebin numarasını taşır (…8813 r01, …8813 r02); revizyonu rNN ayırır. Prefabrik (`_is_emri_uret`) ve çelik (`celik.zarf`)
    aynı kuralla. Yeni numara yalnız ilk planda (konuşma sıfırlandıysa son plan yoktur) ve kanalın o numaranın sıradaki revizyon
    klasörünü dolu bulduğu işte (`k.yeni_numara`; yarım kalmış bir işin klasörü: üzerine yazılmaz) üretilir."""
    onceki_no = (k.d.get("son_is_emri") or {}).get("is_emri_no")
    if onceki_no and not getattr(k, "yeni_numara", False):
        return str(onceki_no)
    seq = int(time.time()) % 100000
    no = f"PM-{bayi.get('kod', 'BAYI')}-{time.strftime('%Y%m%d')}-{seq}"
    if no == onceki_no:                                # aynı saniye: yeni numara eskisiyle aynı çıkmaz
        no = f"PM-{bayi.get('kod', 'BAYI')}-{time.strftime('%Y%m%d')}-{(seq + 1) % 100000}"
    return no


def _celik_is_emri_uret(k: Konusma, bayi: dict, katalog: Katalog, aday: dict, ts: dict) -> Karar:
    """İE-08 A3/A4 · çelik İş Emri zarfı (`beyin/celik.zarf`): tanım gömülmez (yol + sha256), antet bilgisi bayi kartından (D-09).
    A4 (PR-2b): değişiklikler bayinin sözünden okunur (`celik_okuma`, cümle cümle), aynı projede birikir (`yapi.degisiklikler`), tanıma
    uygulanabildiği burada denenir (`varyant.tanim_uygula`; uygulanamazsa yönlendirme, çizim düşmez). Desteklenmeyen LLM varyantı ve
    revizyonda okunamayan cümle yönlendirilir: sessizce düşmez (K21). Revizyonda hiçbir şey değişmiyorsa aynı plan yeniden çizilmez,
    sorulur. Taslağın pencere/varyant listeleri tüketilir (sonraki revizyon yeniden okumaz)."""
    if not celik.tanim_dogrula(aday):                          # İE-14: üretilen planda tanım gömülü (kanonik sha)
        return _bitir(k, Karar(eylem="yonlendir", gerekce=f"model tanımı yok ya da değişmiş: {aday.get('tanim') if not celik.tanim_gomulu(aday) else aday['kod']}",
                                mesaj=f"{celik.kaynak_notu(aday)} modelinin tanımı sistemde doğrulanamadı. " + YONLENDIRME))
    son = k.d.get("son_is_emri") or {}
    son_y = son.get("yapi") or {}
    ayni_proje = son_y.get("sistem") == "celik" and Katalog.taban_kod(son_y.get("kod")) == Katalog.taban_kod(aday["kod"])
    onceki = [d for d in (son_y.get("degisiklikler") or []) if d.get("op") != "cati_varyanti"] if ayni_proje else []
    if not ayni_proje and not aday.get("uretilen") and not celik.tanim_gomulu(aday):
        # D-113 (BK-48; Lokman, kart 16 Kasım 2026 08:27:26 UTC "Standart: tek kat panel"): havuzdaki çelik ev yeni projede standart
        # kaplamayla çizilir; tanım dosyası (asıl proje, D-103) aynen. İşlem zarfta öteki değişikliklerden önce durur, revizyonda birikir
        # (`onceki`); bu karardan önce açılmış projenin revizyonu bugünkü gibi modelin kaplamasıyla sürer. Bayinin değişikliği değildir:
        # "Uygulanan" metnine ve PDF başlığına yazılmaz (`_BAYI_DISI`). Formda seçilen kaplama bundan sonra gelir (D-97).
        onceki = varyant.standart_kaplama_islemi(celik.tanim_oku(aday))
    # İE-20 PR-11 (D-97, geometri hakemi): formdan çizilmiş kaplama zarfta dururken bayi revizyonda başka bir kaplama yazarsa işlem
    # zarftan çıkar (plan modelin kendi kaplamasına döner), yazdığı kaplama özel isteğe gider, bayiye söylenir. Liste bayinin son sözüne
    # karşın eski seçimi saymaz. Taslak değişmez: erken dönüşlerde bir şey kaybolmaz.
    # Canlı deneme K8 (15 Kasım 2026, v2026.11.15d): LLM "çatı kaplaması kiremit olsun" cümlesini çatı değişikliği (`cati_degistir`) diye
    # okudu, özellik satırı yazmadı; istek kaplama kuralına gelmeden geri çevrildi. Kural bayinin kendi cümlesine de bakar (K18):
    # `kap_cumle` bu mesajın başka kaplama isteyen cümleleridir; `_celik_degisiklikler` onları yönlendirmez, söz özel isteğe yazılır.
    kap_notu, kap_cumle = "", []
    kap_op = next((d for d in onceki if d.get("op") == "cati_kaplamasi"), None)
    if kap_op is not None:
        kap_cumle = _mesajin_kaplama_cumleleri(k, aday, kap_op.get("kaplama"), (ts.get("form_kaplama_yazi"),))
        if kap_cumle and not _kaplama_sozleri(ts, kap_op.get("kaplama"))[1]:
            # LLM cümleyi hiçbir alana yazmadı: söz taslağa (özel istek) yazılır. Araya soru girse de (pencere sorusu) cevapta kural onu
            # bulur; "Yazdığınız kaplamayı talebe yazdım" doğru olur. Geri çevrilen istekte konuşma önceki hâline döner (BK-29).
            ts["ozel_istekler"] = list(ts.get("ozel_istekler") or []) + [c.strip(" ,.;") for c in kap_cumle]
    if kap_op is not None and _kaplama_sozleri(ts, kap_op.get("kaplama"))[1]:
        k.not_dus("kural", f"çelik revizyonu: çatı kaplaması {kap_op.get('kaplama')} zarftan çıktı, bayi başka kaplama yazdı")
        onceki = [d for d in onceki if d is not kap_op]
        kap_notu = (f"Mesajınızda başka bir çatı kaplaması yazdınız. {_bas_harf(varyant.kaplama_adi(kap_op.get('kaplama')))} seçiminizi "
                    "plandan çıkardım. Planı modelin kendi çatı kaplamasıyla çizdim. Yazdığınız kaplamayı talebe yazdım. ")
    t = celik.tanim_oku(aday)
    try:
        for d in onceki:
            t = varyant.tanim_uygula(t, d)
    except varyant.VaryantHatasi as e:
        return _bitir(k, Karar(eylem="yonlendir", gerekce=f"önceki değişiklikler yeni tanıma uygulanamadı: {e}",
                                mesaj=f"Önceki değişiklikleriniz bu modele taşınamadı ({e}). " + YONLENDIRME))
    if ayni_proje and kap_op is None and ts.get("form") == "celik" and not aday.get("uretilen"):
        # D-106: çelik formla açılmış planın revizyonunda, zarfta kaplama işlemi yokken bayi başka bir çatı kaplaması yazdı. Kaplama
        # çizime işlenmez; cümle taslağa özel istek olarak yazılır (LLM bu mesajda bir kaplama satırı yazdıysa o satır yeter), plan aynı
        # çizimle yeni revizyon olur ve bayiye söylenir. İstek geri çevrilmez (`kap_cumle`). Yeni çizilen plan (İE-14) bugünkü yoldan.
        kap_cumle = _mesajin_kaplama_cumleleri(k, aday, varyant.kaplama_oku(t))
        if kap_cumle:
            satirlar = {a: v for a, v in ((getattr(k, "son_llm", None) or {}).get("bilgi") or {}).items() if a not in ("ad", "sevk_adresi")}
            yazilan = [c.strip(" ,.;") for c in kap_cumle]
            if not _kaplama_sozleri({"bina_ozellikleri": satirlar}, varyant.kaplama_oku(t), hepsi=True)[1]:
                ts["ozel_istekler"] = [*(ts.get("ozel_istekler") or []), *(c for c in yazilan if c not in (ts.get("ozel_istekler") or []))]
            ts["yazilan_kaplama"] = [*(ts.get("yazilan_kaplama") or []), *(c for c in yazilan if c not in (ts.get("yazilan_kaplama") or []))]
    ly = getattr(k, "llm_yeni_plan", None)
    bilgi = bool((getattr(k, "son_llm", None) or {}).get("bilgi"))
    kod_metni = ""                                              # yeni plan + bilgi: istek notu (mesajın başı ve PDF başlığı; LLM özeti değil)
    if aday.get("uretilen") and ayni_proje and ly is not None:  # İE-14 PR-3 (T3): yeni planın revizyonu LLM'in yeniden planıyla
        # plan değişmedi (inceleme C2 ve ikinci tur): konuşma kapanmaz. Soru, sonraki cevap yine LLM düzenleyicisine gitsin diye
        # okuma alanı bırakmaz ("okuma_metin" LLM-önce yolu kapatıp cevabı kural yoluna, oradan Patron'a düşürüyordu). Aynı mesajda
        # bilgi (müşteri, antet) varsa soru yerine plan antetle yeniden çizilir, not başa yazılır: bilgi sessiz düşmez (geometri hakemi 15.10)
        if ly.get("durum") == "uygulanamadi":                  # Lokman 15.10 (karar 3): "otomatik uygulayamadım", plan aynen ve onaylanabilir
            uy = ly.get("uygulanamayan") or []
            olmayan = _istekler(uy)
            # Lokman 16.10 (canlı deneme G): kurallara uymayan istek de buradan; konuşma açık, Patron'a bilgiyi worker verir (KURALA_UYMADI)
            kurala = bool(ly.get("kurala_uymayan"))
            gerekce = f"{KURALA_UYMADI}, plan aynen" if kurala else "yeni plan: istek uygulanamadı, plan aynen"
            k.not_dus("kural", f"{gerekce} (revizyon)")
            if not bilgi:
                return _yeni_plan_sorusu(k, f"{olmayan} isteğini otomatik uygulayamadım{_istek_fazlasi(uy)}; planınız aynen geçerli. "
                                         + _BASKA_DEGISIKLIK, gerekce)
            kod_metni = f"{olmayan} isteğini otomatik uygulayamadım{_istek_fazlasi(uy)}; bilgileriniz plana işlendi."
        elif ly.get("durum") != "bos":
            return _yeni_plan_revizyonu(k, bayi, aday, ts, son, son_y, ly)
        elif ly.get("islemler"):                                # işlem okundu ama plan zaten öyle (ör. dış 140'lık planda "dışlar 140")
            if not bilgi:
                return _yeni_plan_sorusu(k, "İstediğiniz değişiklik planda zaten var. " + _BASKA_DEGISIKLIK)
            kod_metni = "İstediğiniz değişiklik planda zaten var; bilgileriniz plana işlendi."
        elif not bilgi:
            return _yeni_plan_sorusu(k, _NEYI_DEGISTIRELIM_YENI)
        elif _bilgi_disi_cumle(k, t, aday):                     # bilgiyle birlikte istek var ama LLM işlem çıkarmadı: sessiz düşmez
            k.not_dus("kural", "yeni plan revizyonu: değişiklik isteği okunamadı")
            return _bitir(k, Karar(eylem="yonlendir", gerekce="yeni plan revizyonu üretilemedi (istek okunamadı)",
                                   mesaj="İsteğinizi kurallara uyan bir plana otomatik çeviremedim; önceki planınız geçerli. " + YONLENDIRME))
        sonuc: tuple[list[dict], set[str]] | Karar = ([], set())   # yalnız bilgi: banka yoluyla aynı, plan antet bilgisiyle yeniden
    else:
        sonuc = _celik_degisiklikler(k, katalog, aday, t, onceki, ayni_proje, kap_cumle=kap_cumle)
    if isinstance(sonuc, Karar):
        return sonuc
    yeni, okunan = sonuc
    # İE-20 PR-9 (D-93): çelik talep formunun dış duvar seçimi ilk planda. Karar burada, işlem öteki değişikliklerden sonra (aşağıda).
    form_ilk = not ayni_proje and ts.get("form") == "celik"
    form_140 = form_ilk and bool(ts.get("form_dis140")) and not _zaten_140(t, onceki) \
        and not any(d.get("op") == "dis_karkas_140" for d in yeni)
    form_notu = "Bu planın dış duvarı 140 mm karkastır. " if form_ilk and not ts.get("form_dis140") and _zaten_140(t, []) else ""
    form_notu += kap_notu
    # İE-20 PR-11 (D-97; Lokman, kart 15 Kasım 2026 04:44:37 UTC "Plana ve listeye işlensin"): formda seçilen çatı kaplaması ilk planda
    # tanıma yazılır. Model zaten o kaplamadaysa işlem yok. D-113 (Lokman, kart 16 Kasım 2026 08:27:26 UTC "Standart: tek kat panel"):
    # formda kaplama standart kaldıysa plan standart kaplamayla çizilir; KT-01 … KT-10 (kendi paftasında sandviç panel) yeni projede
    # `standart_kaplama` işlemiyle (yukarıda). Bu kararın yerine geçtiği VARSAYIM: "plan modelin kendi kaplamasıyla çizilir".
    form_kap = ts.get("form_kaplama") if form_ilk else None
    kendi_kap = varyant.kaplama_oku(t)
    tekil: dict[str, dict] = {}
    for d in yeni:                                             # aynı pencereye iki değişiklik (saklanan istek + seçim mesajı): sonuncusu geçerli
        tekil[f"{d.get('op')}:{d.get('aciklik') or ''}:{d.get('mahal') or ''}:{d.get('yon') or ''}"] = d   # İE-23: oda işlemi odası ve yönüyle
    yeni = list(tekil.values())
    if ayni_proje and str(son_y.get("kod")).upper() != str(aday["kod"]).upper():          # çatı varyantı değişti: zarf tanım dosyasını değiştirir
        yeni.append({"op": "cati_varyanti", "kod": aday["kod"], "aciklama": f"çatı {aday.get('gosterim') or aday['kod']}"}); okunan.add("cati")
    if ayni_proje and not yeni and not bilgi and not kap_notu and not ts.get("yazilan_kaplama") and (k.yapilamayan or k.oda_yonu) and getattr(k, "istek_notu", False):
        return _bitir(k, Karar(eylem="cevapla", gerekce=PLAN_DEGISMEDI, mesaj=""))      # yapılamayan istek yukarıda not edildi; plan aynen
    if ayni_proje and not yeni and not bilgi and not kap_notu and not ts.get("yazilan_kaplama"):
        if "dis140" in okunan and _zaten_140(t, onceki):      # KT-03 gibi hazır 140'lık modelde aynı öneriyle geri sorulmaz (ikinci tur)
            kr = _soru(k, "okuma_metin", "Bu planda dış duvarlar zaten 140'lık karkas. " + _BASKA_DEGISIKLIK)
            if kr.eylem == "sor":
                if getattr(k, "istek_notu", False):            # İE-50 (canlı, 27 Aralık 2026 01:41): "Onayla'ya basın" yazıyor, düğme yoktu
                    kr.butonlar = _plan_dugmeleri(son)
                k.d["asama"] = "onay_bekliyor"                 # plan değişmedi, bayide: mesajın dediği gibi Onayla çalışır (dördüncü tur)
            return kr
        return _soru(k, "okuma_metin", _celik_ornekleri(katalog, aday, t, onceki))   # aynı plan yeniden çizilip revizyon hakkı harcanmaz
    from . import tanim_germe as TG
    try:
        for d in list(yeni):
            if d.get("op") in ("oda_buyut", "oda_kucult"):        # İE-23 PR-2a: kodun hesapladığı fark bayiye ve görsele
                try:
                    t, rapor = TG.oda_degistir(t, d.get("mahal"), d.get("yon"), d.get("cm"), buyut=d["op"] == "oda_buyut")
                except TG.GermeHatasi as e:
                    if not getattr(k, "istek_notu", False) or len(yeni) < 2:
                        raise
                    k.yapilamayan.append(f"{TG.istek_sozu(d)} ({e})")      # İE-50: öteki değişiklikler uygulanır, bu istek not edilir
                    yeni = [x for x in yeni if x is not d]
                    continue
                d["aciklama"] = TG.kisa_anlatim(rapor)
                d["fark"] = TG.anlatim(rapor) + (" (ölçü yazılmadığı için 50 cm aldım)" if d.get("cm_varsayilan") else "")
            else:
                t = varyant.tanim_uygula(t, d)
    except TG.GermeHatasi as e:                                # Lokman 15.10 (karar 3) kuralı: plan aynen, onaylanabilir; sessiz düşme yok
        istek = next((x for x in yeni if x.get("op") in ("oda_buyut", "oda_kucult") and not x.get("fark")), {})
        ne = TG.istek_sozu(istek) if istek else "değişiklik"
        obur = " Bu mesajdaki öteki değişiklikleri de uygulamadım." if len(yeni) > 1 else ""
        k.not_dus("kural", f"banka germe uygulanamadı: {e}")
        return _yeni_plan_sorusu(k, f"{ne} isteğinizi otomatik uygulayamadım: {e}.{obur} Planınız aynen geçerli. " + _BASKA_DEGISIKLIK,
                                 "banka germe: hakem geçirmedi, plan aynen")
    except varyant.VaryantHatasi as e:
        k.not_dus("kural", f"değişiklik uygulanamadı: {e}")
        return _bitir(k, Karar(eylem="yonlendir", gerekce=f"çelik değişikliği uygulanamadı: {e}",
                                mesaj=f"Bu değişiklik otomatik uygulanamadı ({e}). " + YONLENDIRME))
    if form_140:
        # Formda dış duvar 140 mm karkas seçildi: sohbette yazılan "dışlar 140" ile aynı işlem, bayinin öteki değişikliklerinden sonra
        # (onların üstüne) denenir. Bu modele uygulanamıyorsa plan öteki değişikliklerle ve modelin kendi dış duvarıyla çizilir, seçim
        # özel isteğe yazılır ve bayiye söylenir (sessiz düşmez; form seçimi yüzünden plan yönlendirilmez). Taslak yalnız burada, plan
        # kesinleşince değişir (yukarıdaki erken dönüşlerde dokunulmaz).
        d140 = {"op": "dis_karkas_140", "aciklama": "dış duvarlar 140'lık karkas (16,5 cm)"}
        try:
            t = varyant.tanim_uygula(t, d140)
            yeni = yeni + [d140]
        except varyant.VaryantHatasi as e:
            k.not_dus("kural", f"çelik formu: dış 140 bu modele uygulanamadı: {e}")
            ts["ozel_istekler"] = list(ts.get("ozel_istekler") or []) + ["Dış duvar: 140 mm karkas (formdan; çizime işlenemedi)"]
            ts.pop("form_dis140", None)
            form_notu = ("Dış duvar 140 mm karkası bu plana otomatik işleyemedim. Planı modelin kendi dış duvarıyla çizdim. "
                         "İsteğinizi talebe yazdım. ")
    if form_kap:
        # Seçilen kaplama tanıma yazılır (bayinin öteki değişikliklerinden ve dış 140'tan sonra; geometri değişmez). Pafta tablosu seçimi
        # gösterdiği için özel istekte ayrıca yazılmaz. Uygulanamazsa plan modelin kendi kaplamasıyla çizilir, seçim özel isteğe yazılır
        # ve bayiye söylenir (dış 140'taki kural: sessiz düşmez, form seçimi yüzünden plan yönlendirilmez).
        ad = varyant.kaplama_adi(form_kap)
        ayni, baska = _kaplama_sozleri(ts, form_kap)
        yazilan = baska[-1] if baska else None
        for a in ayni:                                         # formun kendi satırı: tablo gösterir (ya da bayinin sonraki sözü yerini aldı)
            ts["bina_ozellikleri"].pop(a)
        if "bina_ozellikleri" in ts and not ts["bina_ozellikleri"]:
            ts.pop("bina_ozellikleri")
        if yazilan:
            # Bayi formdan sonra başka bir kaplama yazdı (özellik satırı ya da serbest istek; K18: son söz bayinin kendi cümlesi). Form
            # seçimi çizime işlenmez; yazdığı kaplama bugünkü gibi özel isteğe gider ve bayiye söylenir (ön not "işleyemezsem plan
            # mesajında yazarım" demişti; sessiz düşmez, tabloyla çelişmez). Sohbetteki kaplama isteğini çizmek D-97'nin dışında.
            k.not_dus("kural", f"çelik formu: çatı kaplaması {ad} işlenmedi, bayi başka kaplama yazdı ({yazilan})")
            ts.pop("form_kaplama", None); ts.pop("form_kaplama_yazi", None); ts.pop("form_kaplama_once", None)
            form_notu += (f"Formda çatı kaplaması {ad} seçtiniz. Mesajınızda başka bir kaplama yazdınız. Planı modelin kendi çatı "
                          "kaplamasıyla çizdim. Yazdığınız kaplamayı talebe yazdım. ")
            form_kap = None
    if form_kap:
        if form_kap != kendi_kap:
            dk = {"op": "cati_kaplamasi", "kaplama": form_kap, "aciklama": f"çatı kaplaması {ad}"}
            try:
                t = varyant.tanim_uygula(t, dk)
                yeni = yeni + [dk]
            except varyant.VaryantHatasi as e:
                k.not_dus("kural", f"çelik formu: çatı kaplaması bu modele uygulanamadı: {e}")
                ts["ozel_istekler"] = list(ts.get("ozel_istekler") or []) + [f"Çatı kaplaması: {ad} (formdan; çizime işlenemedi)"]
                ts.pop("form_kaplama", None); ts.pop("form_kaplama_yazi", None); ts.pop("form_kaplama_once", None)
                form_notu += (f"Çatı kaplaması {ad} seçiminizi bu plana otomatik işleyemedim. Planı modelin kendi çatı kaplamasıyla çizdim. "
                              "İsteğinizi talebe yazdım. ")
    yk = ts.pop("yazilan_kaplama", None)                       # D-106: formda seçilmeden mesajla yazılan çatı kaplaması (taslak burada değişir)
    if yk and any(_baska_kaplama_sozu(c, kendi_kap) for c in yk):
        k.not_dus("kural", "çelik: bayinin mesajla yazdığı çatı kaplaması çizime işlenmedi, özel isteğe yazıldı")
        form_notu += YAZILAN_KAPLAMA_NOTU
    ts.pop("pencereler", None); ts["varyantlar"] = []          # tüketildi: sonraki revizyon bunları yeniden okumaz (değişiklikler zarfta birikir)
    ie = celik.zarf(aday, bayi, k.gonderen, ts, son, onceki + yeni, kaynak=f"aday {aday['kod']}", is_emri_no=_talep_numarasi(k, bayi))
    ie["yapi"]["bu_revizyon"] = [{**d} for d in yeni]
    ie["yapi"]["uygulanan"] = [CO.aciklama(d) for d in onceki + yeni if d.get("op") not in _BAYI_DISI]
    ie["yapi"]["onceki"] = ({"kod": son_y.get("kod"), "tanim": son_y.get("tanim"), "tanim_sha256": son_y.get("tanim_sha256"),
                             "degisiklikler": list(son_y.get("degisiklikler") or []), "revizyon": son.get("revizyon")} if ayni_proje else None)
    k.d["revizyon"] = ie["revizyon"] - 1                       # G-2: sayaç plan sayısıyla eşitlenir (prefabrikle aynı kural)
    k.d["son_is_emri"] = ie
    k.d["asama"] = "is_emri_hazir"
    k.d.pop("okuma_hicbiri", None)
    k.d["soru_sayisi"] = 0                                     # A4: çelikte soru sınırı (MAX_SORU) revizyon başına; yeni plan bütçeyi açar (prefabrik aynen)
    ozet = (ts.get("ozet") or "").strip()
    if ozet and ozet[-1] not in ".!?":
        ozet += "."
    on_not = ts.pop("_on_not", "")                             # düşen pencere sorusu notu (prefabrikle aynı)
    on_bilgi = f"{celik.kaynak_notu(aday)}" + (f" · {_m2(aday.get('katalog_m2'))} m², {aday.get('oda_programi')}" if isinstance(aday.get("katalog_m2"), (int, float)) else "")
    on_bilgi += (f" (müşteri: {_musteri_adi(ie)})" if _musteri_adi(ie) else "") + ". "    # BK-94 tur 4: prefabrikle aynı
    uyg = ("Uygulanan: " + "; ".join(CO.aciklama(d) for d in yeni) + ". ") if yeni else ""
    fark = [d["fark"] for d in yeni if d.get("fark")]
    if fark:                                                   # İE-23 PR-2a: kodun hesapladığı fark; ölçü değişti, plan taslak
        uyg += " ".join(f[0].upper() + f[1:] + "." for f in fark) + " Ölçüler değiştiği için plan taslaktır; mühendis kontrolünde kesinleşir. "
    if yeni:                                                   # BK-09 M1: kod değişiklik uyguladıysa LLM özeti yazılmaz (K18); özetin
        ozet = ""                                              # "teyit etmemiz gerekiyor" sorusu "Uygulanan"la çelişiyordu (14.10 canlı)
        ie["talep"]["metin"] = uyg.strip()                     # PDF açıklaması da kodun okuması (`worker`, `ozet_baslik`)
        if form_ilk:                                           # İE-20 PR-10 (canlı C5): çelik formdan gelen ilk planda PDF başlığından
            ie["talep"]["metin"] = (on_bilgi + uyg).strip()    # model adı ve m² düşmez ("Ç8801-K (…) · 88 m², 2+1. Uygulanan: …")
    elif kod_metni:                                            # bilgi + uygulanamayan/zaten olan istek: LLM özeti isteği taşır ("çatı L tipi
        ozet = kod_metni                                       # olsun"), plan değişmedi (geometri hakemi ikinci tur, K18): mesaj ve PDF
        ie["talep"]["metin"] = kod_metni                       # başlığı kodun metni
        ie["talep"]["metin_koddan"] = True
    else:                                                      # BK-10: ilk planda da LLM özeti yazılmaz (K18); Ç8801K r01'de "netleştirmeniz
        ozet = ""                                              # gerekiyor" mesaja ve PDF başlığına giriyordu, düğme seçiminde iç kod
        ie["talep"]["metin"] = on_bilgi.strip().rstrip(".")    # ("YENI-… seçildi"). PDF başlığı kodun okuması: model, çatı, m², oda programı
        ie["talep"]["metin_koddan"] = True
    gerekce = f"çelik aday {aday['kod']} (genel motor)" + (f"; değişiklik: {', '.join(d['op'] for d in yeni)}" if yeni else "")
    if kod_metni and aday.get("uretilen") and ly is not None and ly.get("durum") == "uygulanamadi" and ly.get("kurala_uymayan"):
        gerekce += f"; {KURALA_UYMADI}, plan aynen"            # bilgiyle yeniden çizimde de Patron'a bilgi (plan geometrisi aynen)
    # BK-08 madde 4: çelik planda görsel ve PDF bu metinle birlikte gider (çizim düşerse bu metin gitmez, `worker._cizim_hatasi`)
    mesaj = f"{on_not}{on_bilgi}{ozet} {uyg}{form_notu}Ön onay planınız hazır; plan görseli ve PDF ektedir.".replace("  ", " ")
    cati_metni = getattr(k, "cati_metni", "")
    if cati_metni:                                             # İE-42 (D-94): onaydan sonraki çatı setinden seçim
        if yeni and any(d.get("op") == "cati_varyanti" for d in yeni):
            # PDF başlığı: çatısı seçilen plan, eski akışın (İE-25) r01'i gibi model adı, m² ve çatı dışında planın bütün değişiklikleriyle
            # (İE-20 PR-10, canlı C5: "model adı ve m² düşmez"; hakem tur 6, D1 ve D2: ölçü farkı ve taslak notu da, çatıyla gelen istek de)
            obur = [d for d in onceki + yeni if d.get("op") != "cati_varyanti" and d.get("op") not in _BAYI_DISI]
            baslik = on_bilgi + ("Uygulanan: " + "; ".join(CO.aciklama(d) for d in obur) + ". " if obur else "")
            farklar = [d["fark"] for d in obur if d.get("fark")]
            if farklar:
                baslik += (" ".join(f[0].upper() + f[1:] + "." for f in farklar)
                           + " Ölçüler değiştiği için plan taslaktır; mühendis kontrolünde kesinleşir. ")
            ie["talep"]["metin"] = baslik.strip() if obur else baslik.strip().rstrip(".")
            ie["talep"]["metin_koddan"] = True
        if yeni and all(d.get("op") == "cati_varyanti" for d in yeni):
            k.d.pop("cati_onayi_dustu", None)                  # hakem tur 1, bulgu 7: yalnız çatı değişti, "onayınızı geçersiz kıldı" yazılmaz
            # hakem tur 2 ve 3: mesajın istek cümlesi (bayinin sözü) planı değiştirmedi ve bilgi de değil: sessiz düşmez
            uyg_yok = "; isteğinizi plana uygulayamadım" if getattr(k, "cati_ek", False) and not bilgi and not kod_metni else ""
            mesaj = f"{on_not}{cati_metni} Plan aynı{uyg_yok}. Ön onay planınız hazır (r{ie['revizyon']:02d})."
        else:
            mesaj = f"{on_not}{cati_metni} " + mesaj[len(on_not):]
    return _bitir(k, Karar(eylem="is_emri", is_emri=ie, revizyon=ie["revizyon"], gerekce=gerekce, mesaj=mesaj))


def _yeni_plan_revizyonu(k: Konusma, bayi: dict, aday: dict, ts: dict, son: dict, son_y: dict, ly: dict) -> Karar:
    """İE-14 PR-3 · yeni planın revizyonu: LLM mevcut planı istekle yeniden yazdı (`plan_uretici.duzenle`, worker), denetçi geçirdi. Zarfta
    yeni tanım gömülü, değişiklik listesi boş (tanım değişiklikleri içerir); önce–sonra görseli önceki gömülü tanımla. Uygulanamayan istek
    bayiye yazılır (sessiz düşmez). Geçmediyse plan değişmez, yönlendirme (hak düşmez: revizyon sayacı `_bitir` ile geri alınır)."""
    if ly.get("durum") != "gecerli" or not ly.get("tanim"):
        k.not_dus("kural", "yeni plan revizyonu kurallara uymadı")
        return _bitir(k, Karar(eylem="yonlendir", gerekce="yeni plan revizyonu üretilemedi",
                                mesaj="İsteğinizi kurallara uyan bir plana otomatik çeviremedim; önceki planınız geçerli. " + YONLENDIRME))
    yeni_t = {**ly["tanim"], "kod": aday["kod"]}
    oz = ly.get("ozet") or {}
    sunum = {**(aday.get("sunum") or {}), "cati_adi": (yeni_t.get("cati") or {}).get("tip_adi") or (aday.get("sunum") or {}).get("cati_adi")}
    guncel = {**aday, "sunum": sunum,                          # çatı adı revizyondaki plandan (canlı deneme 16.10, A: kırmaya "beşik" yazıyordu)
              "tanim": yeni_t, "tanim_sha256": celik.tanim_sha_icerik(yeni_t), "plan": ly.get("plan"), "katalog_m2": oz.get("brut_m2"),
              "kapali_m2": round(sum((oz.get("odalar_m2") or {}).values()), 2) or None,
              "ozet": {"dis_olcu_cm": oz.get("dis_olcu_cm"), "odalar": oz.get("odalar_m2")}}
    k.d["uretilen_plan"] = guncel
    fark = list(ly.get("fark") or []) or ["plan isteğinize göre yeniden düzenlendi"]
    ie = celik.zarf(guncel, bayi, k.gonderen, ts, son, [], kaynak=f"yeni plan {aday['kod']} (revizyon)", is_emri_no=_talep_numarasi(k, bayi))
    ie["yapi"]["bu_revizyon"] = [{"op": "plan_duzenleme", "aciklama": f} for f in fark]
    ie["yapi"]["uygulanan"] = fark
    ie["yapi"]["onceki"] = {"kod": son_y.get("kod"), "tanim": son_y.get("tanim"), "tanim_sha256": son_y.get("tanim_sha256"),
                            "degisiklikler": list(son_y.get("degisiklikler") or []), "revizyon": son.get("revizyon")}
    uyg = "Uygulanan: " + "; ".join(fark) + ". "
    ie["talep"]["metin"] = uyg.strip()
    uy = ly.get("uygulanamayan") or []
    not_ = f"{_istekler(uy)} isteğini otomatik uygulayamadım{_istek_fazlasi(uy)}. " if uy else ""
    k.d["revizyon"] = ie["revizyon"] - 1
    k.d["son_is_emri"] = ie
    k.d["asama"] = "is_emri_hazir"
    k.d["soru_sayisi"] = 0
    on_bilgi = f"{celik.kaynak_notu(guncel)}" + (f" · {_m2(guncel['katalog_m2'])} m², {guncel.get('oda_programi')}" if isinstance(guncel.get("katalog_m2"), (int, float)) else "") + ". "
    return _bitir(k, Karar(eylem="is_emri", is_emri=ie, revizyon=ie["revizyon"], gerekce=f"yeni plan revizyonu {aday['kod']} (LLM-önce)",
                            mesaj=f"{on_bilgi}{uyg}{not_}Ön onay planınız hazır; plan görseli ve PDF ektedir."))


VARYANT_ADI = {"ayna_x": "planı sağ sol ayna yap", "ayna_y": "planı ön arka ayna yap"}


# Onaylı ev havuzunda (184 İş Emri, 27 Aralık 2026 sayımı) odada en çok kullanılan pencere ölçüleri, çoktan aza
_SIK_OLCULER = (("BANYO WC TUVALET DUŞ KİLER", ("60x40", "50x50")), ("MUTFAK", ("120x180", "120x120", "120x100")), ("YATAK ODASI ÇOCUK EBEVEYN", ("120x120", "120x180", "140x150")),
                ("SALON YAŞAM OTURMA", ("120x120", "120x180", "180x210")))
def _odalar_metinde(metin: str | None, ie: dict) -> list[str]:
    return [m["ad"] for m in ie.get("mahaller") or [] if _odayi_aniyor(metin or "", m["ad"])]


_BUYUT = re.compile(r"\bbuyu\w*|\bgenis\w*|\buzat\w*|\bkucuk (?:kal\w*|gel\w*|geldi|bu|olmus)\w*")
_KUCULT = re.compile(r"\bkucul\w*|\bdaral\w*|\bdaha kucuk\w*|\bkucu(?:k|gu)\w*|\bbuyuk (?:kal\w*|gel\w*|geldi|olmus)\w*")
_YERE_KADAR = re.compile(r"\byere kadar\b|\bboydan(?: boya)?\b|\bfransiz\w*|\byerden\b")


_ODA_SOZU_TEK = re.compile(r"\b(?:(oturma|yasam)(?: (?:alan|yer|kism|bolum|kos)\w*)?|(yatak oda|cocuk oda|ebeveyn|salon|mutfa[kg]|banyo|wc|tuvalet|lavabo|antre|hol|koridor|kiler|giris)\w*(?: ([1-9])\b)?)")


def _pencereli_odalar(k: Konusma, ie: dict, metin: str | None) -> list[str]:
    """Sözde anılan, penceresi olan odalar: "oturma alanının camı büyük olsun" → ["SALON & MUTFAK"]."""
    ad = {m["ad"] for m in ie.get("mahaller") or [] if _oda_pencereleri(ie, m["ad"])}
    out, onceki = [], getattr(k, "mutfak_salonda", "")
    for m in _ODA_SOZU_TEK.finditer(CO.norm(metin)):
        soz = "salon" if m.group(1) else {"mutfag": "mutfak", "yatak oda": "yatak odası", "cocuk oda": "çocuk odası", "giris": "giriş"}.get(m.group(2), m.group(2)) + (f" {m.group(3)}" if m.group(3) else "")
        out += [x for x in _mahal_bul(k, ie, soz) if x in ad and x not in out]
    if len(out) != 1:
        k.mutfak_salonda = onceki
    return out


def _olcu_cevabini_yaz(k: Konusma, metin: str | None) -> str | None:
    """"Yeni ölçüyü yazın" sorusunun cümleyle yazılmış cevabı ("2 metreye 2 metre boydan cam gibi", "yazdım ya 2 ye 2"): ölçü, sorudaki odanın
    bekleyen tek isteğine yazılır (canlı, 27 Aralık 2026 05:02–05:05: bot oda ile ölçüyü sırayla unutuyordu, soru dönüyordu). Birden çok ölçü ya da
    başka oda yazılmışsa None (bugünkü yol)."""
    olculer = list(dict.fromkeys(f"{a}x{b}" for a, b in re.findall(r"(?<!\d)(\d{2,3})\s*[xX×*]\s*(\d{2,3})(?!\d)", metin or "")))
    if len(olculer) != 1 or not _pencere_olcusu_mu(olculer[0]):
        return None
    ie, ts = k.d["son_is_emri"], k.d["taslak"]
    oda, sozde = (k.d.get("pencere_olcu_sorusu") or {}).get("oda"), _pencereli_odalar(k, ie, metin)
    if len(sozde) > 1 or (oda and sozde and sozde != [oda]):
        return None
    if not (oda or sozde):                                       # "200x120 dedim ya, sağ taraftaki" (canlı, 27 Aralık 2026 07:17): ölçü yazılır, oda sorulur
        acik_v = [v for v in ts.get("varyantlar") or [] if v.get("tur") == "pencere_degistir" and not ((v.get("parametreler") or {}).get("yeni") or _olcu_bul(v.get("aciklama") or ""))]
        if len(acik_v) != 1 or ts.get("pencereler") or len(CO.norm(metin).split()) > 8:
            return None
        yon = next((ad for y, ad in (("sag", "sağdaki"), ("sol", "soldaki"), ("arka", "arkadaki"), ("on", "öndeki")) if _duvarlar_metin(metin) == {y}), "")
        acik_v[0]["aciklama"] = f"{yon} pencere {olculer[0]} olsun".strip()
        k.d.pop("pencere_olcu_sorusu", None)
        return olculer[0]
    oda = oda or sozde[0]
    bekleyen = [p for p in ts.get("pencereler") or [] if not p.get("olcu") and p.get("pencere_sira") is None and p.get("islem") in (None, "degistir")]
    bekleyen_v = [v for v in ts.get("varyantlar") or [] if v.get("tur") == "pencere_degistir" and not ((v.get("parametreler") or {}).get("yeni") or _olcu_bul(v.get("aciklama") or ""))]
    if not bekleyen and not bekleyen_v:
        return None
    ts["pencereler"] = [p for p in ts.get("pencereler") or [] if not any(p is b for b in bekleyen)] + [{"mahal": oda, "olcu": olculer[0], "islem": "degistir", "duvar": next((b.get("duvar") for b in bekleyen if b.get("duvar")), None)}]
    ts["varyantlar"] = [v for v in ts.get("varyantlar") or [] if not any(v is b for b in bekleyen_v)]
    k.d.pop("pencere_olcu_sorusu", None)
    return f"{oda} {olculer[0]}"


def _olcu_sorusu(k: Konusma, ie: dict, odalar: list[str], metin: str | None, bilmiyor: bool = False) -> Karar:
    """Pencerenin yeni ölçüsü sorulur. Oda belliyse bugünkü ölçü yazılır; büyütme ya da küçültme sözüne uyan, onaylı evlerde o odada
    kullanılan ölçüler düğme olur ("banyonun penceresini büyütelim biraz", "bi boy büyüğü ne varsa"; canlı, 27 Aralık 2026 04:36). Ölçüyü bayi seçer."""
    if not odalar and getattr(k, "istek_notu", False):           # LLM odayı yazmadı: "oturma alanının camı büyük olsun" (canlı, 27 Aralık 2026 05:02)
        odalar = _pencereli_odalar(k, ie, metin)
    oda = odalar[0] if len(odalar) == 1 else None
    if not getattr(k, "istek_notu", False) or oda is None or not _oda_pencereleri(ie, oda):
        return _soru(k, "pencere_olcu", f"{oda + ' penceresini' if oda else 'Pencereyi'} hangi ölçüye değiştirelim? (120x120, 120x180, 60x40 …)")
    simdi = list(dict.fromkeys(str(a.get("olcu")) for a in _oda_pencereleri(ie, oda)))
    alan = lambda o: math.prod(int(x) for x in re.findall(r"\d+", o)[:2]) if len(re.findall(r"\d+", o)) >= 2 else 0
    s, buyuk = CO.norm(metin), oda.upper()
    sik = next((o for adlar, o in _SIK_OLCULER if any(re.search(rf"\b{a}", buyuk) for a in adlar.split())), ("120x120", "120x180", "100x100"))
    sik = [o for o in sik if o not in simdi or len(simdi) > 1]
    if _YERE_KADAR.search(s):
        sik = [o for o in sik if int(re.findall(r"\d+", o)[1]) >= 180]
    elif _BUYUT.search(s):
        sik = [o for o in sik if alan(o) > 1.2 * min(map(alan, simdi))]
    elif _KUCULT.search(s):
        sik = [o for o in sik if 1.2 * alan(o) < max(map(alan, simdi))]
    n = len(_oda_pencereleri(ie, oda))
    bugun = f"{oda} penceresi şimdi {simdi[0]}." if n == 1 else f"{oda} odasında {n} pencere var: {', '.join(simdi)}." if len(simdi) > 1 else f"{oda} odasının {n} penceresi şimdi {simdi[0]}."
    if sik:
        soru = ("Evlerimizde bu odada en çok bu ölçüler var. Birini seçin ya da ölçü yazın" if bilmiyor else "Yeni ölçüyü seçin ya da yazın") + f" (örn. \"{sik[0]}\")."
    else:
        soru = f"Yeni ölçüyü yazın: en x boy, santimetre (örn. \"{'80x80' if alan(simdi[0]) < 6400 else '100x120'}\")."
    k.d["pencere_olcu_sorusu"] = {"oda": oda, "soz": (metin or "")[:200]}
    k.kaydet()
    return _soru(k, "pencere_olcu", f"{bugun} {soru}", [{"id": f"q:pencere_olcu:{o}", "baslik": o} for o in sik] or None)


def _pencere_istegi(p: dict) -> str:
    """Çizime işlenemeyen pencere isteğinin yazısı: "Mutfak: 120x120 pencere ekle"."""
    oda = str(p.get("mahal") or "").strip()
    oda = SC._kucuk(oda) if oda.isupper() else oda
    ek = {"ekle": "pencere ekle", "kaldir": "pencereyi kaldır"}.get(p.get("islem"), "pencere")
    return " ".join(x for x in ((oda[:1].upper() + oda[1:] + ":") if oda else "", str(p.get("olcu") or ""), ek) if x)


_PENCERE_KALDIR = re.compile(r"\b(?:kaldir\w*|kapat\w*|iptal\w*|olmasin|istemi\w*|sil(?:in|elim)?|cikar\w*|duvar olsun|kor duvar)\b")


def _is_emri_uret(k: Konusma, bayi: dict, katalog: Katalog, sablon: dict, kaynak: str, ts: dict, on_bilgi: str = "") -> Karar:
    ie = json.loads(json.dumps(sablon))
    notlar, ayni_olcu = [], []
    not_al = getattr(k, "istek_notu", False)          # İE-50: yapılamayan istek akışı durdurmaz, not edilir (`_istek_notu`)
    for v in list(ts.get("varyantlar") or []):
        tur = v.get("tur")
        try:
            if tur == "ayna_x":
                ie = varyant.ayna(ie, "x"); notlar.append("sol-sağ aynalandı")
            elif tur == "ayna_y":
                ie = varyant.ayna(ie, "y"); notlar.append("ön-arka aynalandı")
            elif tur == "pencere_degistir":
                p = v.get("parametreler") or {}
                acik = v.get("aciklama", "")
                yeni = p.get("yeni") or p.get("olcu") or p.get("yeni_olcu") or _olcu_bul(acik)
                if not yeni and not_al and _PENCERE_KALDIR.search(CO.norm(acik)):    # "salonun pencerelerini kaldır duvar olsun" (canlı, 27 Aralık 2026 06:08): ölçü sorulmaz
                    k.yapilamayan.append(acik)
                    ts["varyantlar"] = [x for x in ts.get("varyantlar") or [] if x is not v]
                    continue
                if not yeni:
                    hedef = _mahal_bul(k, ie, p["mahal"]) if p.get("mahal") else _mahal_eslestir_metinde(ie, acik)
                    return _olcu_sorusu(k, ie, hedef if not_al else [], k.d.get("son_metin") or acik)
                mahal = p.get("mahal")
                eslesen = _mahal_bul(k, ie, mahal) if mahal else _mahal_eslestir_metinde(ie, acik) or (_mahal_bul(k, ie, acik) if not_al else [])
                if not_al and not eslesen and not mahal and len(yon := _duvarlar_metin(acik)) == 1:      # "sağdaki pencere 200x120": yalnız o duvarda penceresi olan odalar
                    eslesen = [m["ad"] for m in ie["mahaller"] if any(a.get("mahal") == m["ad"] and a.get("duvar") in yon for a in ie["acikliklar"] if a["tur"] == "pencere")]
                    p = v["parametreler"] = {**p, "mahal": eslesen[0], "yeni": yeni} if len(eslesen) == 1 else p
                if len(eslesen) != 1:
                    return _oda_sorusu(k, ie, f"Hangi odanın penceresini {yeni} yapalım?", {"tur": "varyant", "aciklama": acik}, eslesen, mahal)
                # G-3/G-4 (29.09): oda ve ölçü belli; değişikliği satır yolu B1 kurallarıyla uygular. Bu mesajda aynı odanın satırı varsa
                # varyant düşer (not iki kez yazılmaz); yoksa varyant, geldiği mesajdaki sözle satıra çevrilir. Oda parametrede değil yalnız
                # açıklamada yazılı olsa da (Astra) söz belirsizse B1 sorar: pencere varyant yoluyla sessizce değişmez. BK-29 PR-2: önceki
                # revizyonun aynı oda satırı varyantı düşürmez (yeni ölçü sessizce düşüyordu); son söz geçerli, seçilmiş pencere kalır.
                # BK-29 tur 4 (canlı B5, 13 Kasım): LLM aynı isteği hem odasız pencere satırı hem varyant olarak yazabiliyor ("pencere
                # 120x120 olsun"). Odası bulunan varyant aynı ölçülü odasız satırı da karşılar: oda ikinci kez sorulmaz, not iki kez yazılmaz.
                ts["pencereler"] = [r for r in ts.get("pencereler") or []
                                    if r.get("pencere_sira") is not None or r.get("mahal") or r.get("islem") not in (None, "degistir")
                                    or r.get("olcu") not in (None, yeni)]
                if not_al:                                       # aynı isteğin planda karşılığı olmayan odayla yazılmış satırı: oda ikinci kez sorulmaz
                    ts["pencereler"] = [r for r in ts["pencereler"] if r.get("pencere_sira") is not None or not r.get("mahal") or r.get("islem") not in (None, "degistir")
                                        or r.get("olcu") not in (None, yeni) or _mahal_bul(k, ie, r["mahal"])]
                if varyant._norm(eslesen[0]) not in getattr(k, "bu_mesaj_mahalleri", set()):
                    ts["pencereler"] = [r for r in ts.get("pencereler") or []
                                        if r.get("pencere_sira") is not None or varyant._norm(r.get("mahal") or "") != varyant._norm(eslesen[0])]
                    satir = {"mahal": eslesen[0], "olcu": yeni, "adet": None, "duvar": None, "islem": "degistir"}
                    if p.get("soz_niyeti"):
                        satir["soz_niyeti"] = p["soz_niyeti"]
                    if p.get("soz"):                             # toplu istek: "Hangi pencere?" bu sözden okunur
                        satir["soz"] = p["soz"]
                    ts.setdefault("pencereler", []).append(satir)
                ts["varyantlar"] = [x for x in ts.get("varyantlar") or [] if x is not v]
            elif not_al:
                k.yapilamayan.append(v.get("aciklama") or VARYANT_ADI.get(tur, tur))
                ts["varyantlar"] = [x for x in ts.get("varyantlar") or [] if x is not v]
            else:
                return _bitir(k, Karar(eylem="yonlendir", gerekce=f"varyant desteklenmiyor: {tur}",
                                        mesaj=f"\"{v.get('aciklama','')}\" değişikliği otomatik yapılamıyor. " + YONLENDIRME
                                              + " " + PREFABRIK_YAPILABILEN))   # bayi deneyimi tur 1 (S07, S08): ne yapılabildiği söylenir
        except varyant.VaryantHatasi as e:
            if not_al:
                k.yapilamayan.append(VARYANT_ADI.get(tur) or v.get("aciklama") or tur)
                k.not_dus("kural", f"varyant uygulanamadı, not edildi: {tur} ({e})")
                ts["varyantlar"] = [x for x in ts.get("varyantlar") or [] if x is not v]
                continue
            return _bitir(k, Karar(eylem="yonlendir", gerekce=f"varyant hatası: {e}", mesaj=f"Değişiklik uygulanamadı ({e}). " + YONLENDIRME))
    if ts.get("yarim_pano"):                          # İE-39 PR-2 (D-90): bayinin yarım pano komutları, şablondan sırayla
        yp = _yarim_pano_uygula(k, ie, ts)
        if isinstance(yp, Karar):
            return yp
        ie, yp_notlar = yp
        notlar += yp_notlar
    # pencere listesi: 'degistir' → şablondaki mahalle eşleştirip ölçü değiştir; 'ekle'/'kaldir' → v0.1'de yönlendirme
    ie_pencere0 = json.loads(json.dumps(ie))          # BK-29 PR-2: seçilmiş pencerelerin notu şablondaki adlarıyla (son satırlardan)
    for p0 in list(ts.get("pencereler") or []):
        if p0.get("pencere_sira") is None and p0.get("soz") and p0.get("islem") != "kaldir":
            # BK-29 tur 4 (B4): ölçü bayinin sözünden. LLM ölçü vermediyse ya da verdiği ölçü sözde hiç geçmiyorsa (listedeki bir ölçüye
            # kaymış) sözdeki yeni ölçü geçerlidir; söz satırın geldiği mesajdır (`soz`), ölçü kayda yazılır (sonraki revizyonlar da görür).
            o = _odanin_yeni_olcusu(p0["soz"], ie, p0.get("mahal"))
            if o and o != p0.get("olcu") and (not p0.get("olcu") or p0["olcu"] not in _olculer_metin(p0["soz"])):
                k.not_dus("kural", f"pencere ölçüsü bayinin sözünden: {o}" + (f" (LLM: {p0['olcu']})" if p0.get("olcu") else ""))
                p0["olcu"] = o
        p = {**p0, "islem": "degistir"} if p0.get("pencere_sira") is not None else p0    # seçilmiş pencere: ölçü değişikliği (hakem 1)
        if p.get("islem") in (None, "degistir", "ekle") and p.get("olcu") and p.get("mahal") and p.get("islem_kaynak") != "bayi cevabı" \
                and p.get("pencere_sira") is None:
            # Mahalde zaten TEK pencere varsa ölçüt bayinin KENDİ sözüdür, LLM'in işlem alanı ya da özeti değil (K18, K21; 22.09 canlı
            # hata: LLM 'ekle' dedi; B1: LLM boş ya da 'degistir' verince belirsiz söz sessizce değişiklik sayılıyordu):
            #   açık değiştirme sözü → ölçü değişikliği; açık ekleme sözü → ekleme (v0.1'de yönlendirme); ikisi de yoksa → SORULUR.
            # Söz, pencere satırının geldiği mesajdan kaydedilir (soz_niyeti); eski kayıtlarda son mesaja bakılır.
            eslesen = _mahal_bul(k, ie, p.get("mahal"))
            mevcut = [a for a in ie.get("acikliklar", []) if a["tur"] == "pencere" and a.get("mahal") == (eslesen[0] if len(eslesen) == 1 else None)]
            niyet = p.get("soz_niyeti")
            if niyet is None:   # v1.1.1'den kalan kayıt: İş Emri'ne girmiş satır değişiklik sayılır, yoksa son mesaja bakılır
                niyet = "degistir" if k.d.get("son_is_emri") else _pencere_soz_niyeti(k.d.get("son_metin") or p.get("aciklama") or "",
                                                                                     p.get("mahal"), p.get("olcu"))
            if len(eslesen) == 1 and len(mevcut) > 1:
                # BK-29 PR-2 (pano 201): birden çok pencereli oda. Açık ekleme sözü → ekleme; açık değiştirme sözü → hangi pencere olduğu
                # aşağıda bayinin sözünden (duvar, eski ölçü) okunur ya da düğmeyle sorulur; söz belirsizse önce "değiştir mi, ekle mi?"
                if niyet == "ekle":
                    p = {**p, "islem": "ekle"}
                elif niyet == "degistir":
                    p = {**p, "islem": "degistir"}
                else:
                    olculer = ", ".join(a.get("olcu", "?") for a in mevcut)
                    k.d["pencere_islem_satiri"] = list(_pencere_anahtari(p))
                    k.d["pencere_islem_sorusu"] = (f"{eslesen[0]} odasında {len(mevcut)} pencere var ({olculer}). Birinin ölçüsünü {p['olcu']} "
                                                   "yapalım mı, yoksa yeni bir pencere mi ekleyelim? \"değiştir\" ya da \"ekle\" yazmanız yeterli.")
                    return _soru(k, "pencere_islem", k.d["pencere_islem_sorusu"])
            if len(eslesen) == 1 and len(mevcut) == 1:
                if niyet == "degistir":
                    if p.get("islem") == "ekle":
                        notlar.append(f"{eslesen[0]} mevcut penceresi ölçü değişikliği sayıldı (ekleme değil)")
                    p = {**p, "islem": "degistir"}
                elif niyet == "ekle":
                    p = {**p, "islem": "ekle"}
                elif not_al and mevcut[0].get("olcu") == p["olcu"]:      # "zaten 120x120 var, 120x120 yapalım mı" (canlı, 27 Aralık 2026 05:58–06:02) sorulmaz
                    p = {**p, "islem": "degistir"}
                else:
                    k.d["pencere_islem_satiri"] = list(_pencere_anahtari(p))
                    k.d["pencere_islem_sorusu"] = (f"{eslesen[0]} odasında zaten bir pencere var ({mevcut[0].get('olcu', '?')}). "
                                                   f"Ölçüsünü {p['olcu']} yapalım mı, yoksa ikinci bir pencere mi ekleyelim? \"değiştir\" ya da \"ekle\" yazmanız yeterli.")
                    return _soru(k, "pencere_islem", k.d["pencere_islem_sorusu"])
        if p.get("islem") in ("ekle", "kaldir") and not_al:
            k.yapilamayan.append(_pencere_istegi(p))
            ts["pencereler"] = [x for x in ts.get("pencereler") or [] if x is not p0]
            continue
        if p.get("islem") in ("ekle", "kaldir"):
            return _bitir(k, Karar(eylem="yonlendir", gerekce="pencere ekle/kaldır v0.1'de yok",
                                    mesaj="Pencere ekleme/kaldırma otomatik yapılamıyor. " + YONLENDIRME))
        if p.get("islem") == "degistir" or (p.get("olcu") and ie.get("acikliklar")):
            if not p.get("olcu"):
                oda = _mahal_bul(k, ie, p.get("mahal")) if not_al else []
                return _olcu_sorusu(k, ie, oda, k.d.get("son_metin"))
            eslesen = _mahal_bul(k, ie, p.get("mahal"))
            if len(eslesen) != 1:
                return _oda_sorusu(k, ie, "Hangi odanın penceresi?", {"tur": "satir", "anahtar": list(_pencere_anahtari(p0))}, eslesen, p.get("mahal"))
            oda = _oda_pencereleri(ie, eslesen[0])
            sira = p0.get("pencere_sira")
            if sira is None and len(oda) > 1:                  # BK-29 PR-2: hangi pencere? sözden ya da soruyla (pencere_sira kayda yazılır)
                secim = _pencere_secimi(k, ie, eslesen[0], p0)
                if isinstance(secim, Karar):
                    return secim
                p0["pencere_sira"] = sira = list(secim)
                p0["islem"] = "degistir"
            try:
                ie = varyant.pencere_degistir(ie, eslesen[0], None, p["olcu"], sira=sira if len(oda) > 1 else None)
                if len(oda) == 1:
                    if not_al and oda[0].get("olcu") == p["olcu"]:       # planda zaten o ölçü: değişiklik listesine yazılmaz
                        ayni_olcu.append(f"{eslesen[0]} penceresi {p['olcu']}")
                    notlar.append(f"{eslesen[0]} penceresi {p['olcu']}")
                else:
                    p0["_oda"] = eslesen[0]                 # not aşağıda, örtüşmeler ayrıldıktan sonra
            except varyant.VaryantHatasi as e:
                if not_al:
                    k.yapilamayan.append(_pencere_istegi({**p, "mahal": eslesen[0]}))
                    k.not_dus("kural", f"pencere değişmedi, not edildi: {e}")
                    ts["pencereler"] = [x for x in ts.get("pencereler") or [] if x is not p0]
                    continue
                return _bitir(k, Karar(eylem="yonlendir", gerekce=f"pencere hatası: {e}", mesaj=f"Pencere değişikliği uygulanamadı ({e}). " + YONLENDIRME))
    if ts.get("pencereler"):
        ts["pencereler"] = _tekillestir(_secilenleri_ayir(ts["pencereler"]), "pencereler")   # seçilen pencerenin eski satırı düşer
        for r in ts["pencereler"]:
            oda_adi = r.pop("_oda", None)
            if oda_adi and r.get("pencere_sira"):
                gruplar = [_onceki_olcuyle(g, k.d.get("son_is_emri"), ie_pencere0, oda_adi, r["pencere_sira"], r["olcu"])
                           for g in _pencere_gruplari(ie_pencere0, oda_adi) if set(g["sira"]) & set(r["pencere_sira"])]
                butun = getattr(k, "istek_notu", False) and len(r["pencere_sira"]) > 1 and len(gruplar) > 1 and \
                    {x for g in _pencere_gruplari(ie_pencere0, oda_adi) for x in g["sira"]} <= set(r["pencere_sira"])
                notlar.append(f"{oda_adi} odasının {len(r['pencere_sira'])} penceresi {r['olcu']}" if butun else          # odanın bütün pencereleri: tek tek sayılmaz
                              f"{oda_adi} " + ", ".join(_grup_adi(g, kisa=True) for g in gruplar) + f" penceresi {r['olcu']}")
    if [x for x in notlar if x not in ayni_olcu]:
        notlar = [x for x in notlar if x not in ayni_olcu]
    notlar = list(dict.fromkeys(notlar))              # BK-29 tur 4: aynı değişiklik iki kez yazılmaz (canlı B5: "ODA 1 …, ODA 1 …")
    ie["is_emri_no"] = _talep_numarasi(k, bayi)       # D-101: revizyon talebin numarasını taşır
    # G-2 (29.09): numara, gönderilmiş son planın numarasından (konuşma sıfırlandıysa 1); sayaç plan sayısıyla eşitlenir.
    ie["revizyon"] = int((k.d.get("son_is_emri") or {}).get("revizyon") or 0) + 1
    k.d["revizyon"] = ie["revizyon"] - 1
    ie["talep"] = {"bayi": {"kod": bayi.get("kod"), "ad": bayi.get("ad")}, "kaynak": kaynak,
                   "musteri_adi": (ts.get("musteri") or {}).get("ad") or "", "metin": ts.get("ozet", "")}
    ie["kunye"] = {"proje_kodu": ie["is_emri_no"], "ilgili_kisi_telefon": f"{bayi.get('ad','')} / {k.gonderen}",
                   "sevk_adresi": (ts.get("musteri") or {}).get("sevk_adresi") or "", "tarih": time.strftime("%d/%m/%Y"),
                   "cizen": "Portman", "kontrol": "", "onay": ""}
    ie["bina_ozellikleri"] = {**ie.get("bina_ozellikleri", {}), **(ts.get("bina_ozellikleri") or {})}
    # İE-20 PR-6: prefabrik talep formundaki standart dışı seçimler (pano yüksekliği, iç duvar, çatı kaplaması …) İş Emri'ne
    if ts.get("form") == "prefabrik":
        notlar += form_ozellik.uygula(ie, ts.get("bina_ozellikleri"), k.d.get("son_is_emri"))
    elif not_al:                                       # İE-50: sohbette yazılan yükseklik ve iç duvar çizime işlenir
        notlar += form_ozellik.uygula(ie, {a: v for a, v in (ts.get("bina_ozellikleri") or {}).items() if a in _CIZIME}, k.d.get("son_is_emri"))
    kap_notu = ""
    yk = ts.pop("yazilan_kaplama_pf", None)            # D-188: formsuz talepte yazılan çatı kaplaması (taslak burada tüketilir)
    if yk and not ts.get("form"):
        kendi = _kaplama_anahtari(next((str(v) for a, v in (ie.get("ozellikler") or {}).items() if a == _KAPLAMA_SATIRI), ""))
        baska = [c for c in yk if _baska_kaplama_sozu(c, kendi)]
        if baska:
            if not _kaplama_sozleri(ts, kendi, hepsi=True)[1]:     # LLM sözü hiçbir alana yazmadı: bayinin cümlesi özel isteğe
                ts["ozel_istekler"] = [*(ts.get("ozel_istekler") or []), *(c for c in baska if c not in (ts.get("ozel_istekler") or []))]
            k.not_dus("kural", "prefabrik: bayinin yazdığı çatı kaplaması çizime işlenmedi, talebe yazıldı (D-188)")
            kap_notu = YAZILAN_KAPLAMA_NOTU
    ie["ozel_istekler"] = list(ts.get("ozel_istekler") or [])
    if not_al:
        k.istek_sozleri = list(ie["ozel_istekler"])
    ie.setdefault("eksikler", [])
    son = k.d.get("son_is_emri") or {}
    if son and (son.get("talep") or {}).get("kaynak") == kaynak and _plan_ozu(ie, not_al) == _plan_ozu(son, not_al):
        # BK-29 PR-2: "Hangi pencere?" sorusuna "hiçbiri" dendi ve mesajda başka değişiklik yok: aynı plan yeniden çizilmez, revizyon
        # hakkı harcanmaz; plan açık kalır (karar_ver → _plani_acik_tut). D-86 (Lokman 13 Kasım 21:36 kartı "Değişmedi desin"; tur 4 canlı
        # gözlem 3, …4303 r03 → …4342 r04): aynı değişiklik yeniden istenince de aynı plan yeni numarayla çizilmez; bayiye "Planınız (… rNN)
        # değişmedi; YATAK ODASI 1 penceresi zaten 100x140." gider (altın set D03 bu kararla değişti).
        bu = getattr(k, "bu_mesaj_mahalleri", set())   # yalnız bu mesajın odaları yazılır (önceki revizyonların notları değil)
        eslesen = [n for n in notlar if any(varyant._norm(n).startswith(m) for m in bu if m)]
        if getattr(k, "cati_adimi_secimi", None):
            # İE-42 (hakem tur 3, 4): çatı setinde önceki revizyonun notu ve LLM'in yinelediği pencere bu mesajın isteği sayılmaz: not
            # yalnız bayinin yazdığı ölçüden; onayı ancak her istek cümlesi bir notla tümüyle açıklanırsa kaydettirir (`_zaten_kapsar`)
            icerik = list(getattr(k, "cati_icerik", None) or [])
            eslesen = _sozdeki_notlar(eslesen, icerik)
            k.degismedi_tam = _zaten_kapsar(icerik, eslesen)
            k.degismedi_notu = _zaten_notu(eslesen)
        else:
            k.degismedi_notu = _zaten_notu(eslesen or notlar)
            icerik = list(getattr(k, "cati_icerik", None) or [])
            if icerik:                                 # İE-42 (hakem tur 4): çatı seti bu mesajın isteğiyle kapandı; plan değişmediyse
                k.degismedi_tam = _zaten_kapsar(icerik, _sozdeki_notlar(eslesen or notlar, icerik))   # istek sessiz düşmez
        return _bitir(k, Karar(eylem="cevapla", gerekce=PLAN_DEGISMEDI, mesaj=ts.pop("_on_not", "").strip()))
    k.d["son_is_emri"] = ie
    k.d["asama"] = "is_emri_hazir"
    ek = f" ({', '.join(notlar)})" if notlar else ""
    on_not = ts.pop("_on_not", "")
    # BK-29 tur 5 (pano 202; Lokman'ın metin onayı): plan görseli ve PDF bu metinle birlikte gider. Metin planın hazır olduğunu söyler
    # ("hazırlıyorum" demez); LLM'in talep özeti bayiye gitmez. Kodu bayinin gördüğü biçimde ("PA-06-K"), değişikliği kodun notuyla yazar.
    # PDF başlığı da aynı metin (`worker`, `ozet_baslik`). Çelik metniyle aynı kalıp ("… Ön onay planınız hazır; plan görseli ve PDF ektedir.").
    bas = _plan_basi(katalog, kaynak, ie["revizyon"], ts.get("ozet") or "")
    if _musteri_adi(ie):                               # BK-94 tur 4: müşteri adı planın başında (baş yoksa ayrı cümle)
        bas = f"{bas} (müşteri: {_musteri_adi(ie)})" if bas else f"Müşteri: {_musteri_adi(ie)}"
    degisiklik = f"Değişiklik: {', '.join(notlar)}" if notlar else ""
    ie["talep"]["metin"] = " · ".join(x for x in (bas or on_bilgi.strip().rstrip("."), degisiklik) if x)
    ie["talep"]["metin_koddan"] = True
    mesaj = f"{on_not}{on_bilgi}" + "".join(f"{x}. " for x in (bas, degisiklik) if x) + kap_notu + "Ön onay planınız hazır; plan görseli ve PDF ektedir."
    cati_metni = getattr(k, "cati_metni", "")
    yalniz_cati = bool(son and _cati_disi_ozu(ie) == _cati_disi_ozu(son))
    if not cati_metni and k.d.get("cati_onayi_dustu") and yalniz_cati and kaynak != (son.get("talep") or {}).get("kaynak"):
        a = katalog.aday(kaynak)                      # hakem tur 2, D2: çatı seçimi pencere sorusuyla bekledi, cevap ("hiçbiri") yalnız çatıyı değiştirdi
        if a is not None:
            cati_metni = f"Çatı: {_cati_adi(a)} ({SC.gosterim(a)})."
            k.cati_adi = _cati_adi(a)
    son_kaynak = str((son.get("talep") or {}).get("kaynak") or "")
    if not cati_metni and not_al and yalniz_cati and son_kaynak and son_kaynak != kaynak and Katalog.taban_kod(son_kaynak) == Katalog.taban_kod(kaynak) \
            and (a := katalog.aday(kaynak)) is not None:       # İE-50 (canlı, 27 Aralık 2026 01:21): onaydan önce çatı değişti, bayiye yazılmıyordu
        cati_metni, k.cati_adi = f"Çatı: {_cati_adi(a)} ({SC.gosterim(a)}).", _cati_adi(a)
    if cati_metni:                                    # İE-42 (D-94): onaydan sonraki çatı setinden seçim; plan yalnız çatıda değiştiyse "Plan aynı."
        if yalniz_cati:
            cati_adi = SC._kucuk(getattr(k, "cati_adi", "") or "yeni")          # eskiz: "PDF'teki 4 görünüş kırma çatıyı gösterir"
            k.d.pop("cati_onayi_dustu", None)                  # hakem tur 1, bulgu 7: yalnız çatı değişti, "onayınızı geçersiz kıldı" yazılmaz
            bu = getattr(k, "bu_mesaj_mahalleri", set())       # aynı mesajın planda zaten olan isteği (D-86 gibi); yalnız bu mesajın odaları
            eslesen = [n for n in notlar if any(varyant._norm(n).startswith(m) for m in bu if m)]   # (hakem tur 2, D1)
            icerik = list(getattr(k, "cati_icerik", None) or [])
            eslesen = _sozdeki_notlar(eslesen, icerik)         # hakem tur 4, Y-A: yalnız bayinin yazdığı ölçü
            zaten = _zaten_notu(eslesen)
            if not _zaten_kapsar(icerik, eslesen):             # hakem tur 2, 3, 4: bayinin istek cümlesi planı değiştirmedi
                zaten = f"{zaten}; öteki isteğinizi plana uygulayamadım" if zaten else "isteğinizi plana uygulayamadım"
            mesaj = (f"{on_not}{cati_metni} Plan aynı{'; ' + zaten if zaten else ''}. Ön onay planınız hazır (r{ie['revizyon']:02d}); "
                     f"PDF'teki 4 görünüş {cati_adi} çatıyı gösterir.")
        else:
            mesaj = f"{on_not}{cati_metni} " + mesaj[len(on_not):]
    return _bitir(k, Karar(eylem="is_emri", is_emri=ie, revizyon=ie["revizyon"], gerekce=f"şablon {kaynak}" + ek, mesaj=mesaj))


# ── İE-39 PR-2 (D-90) · havuz evinde bayinin "sağa yarım pano uzat" komutu ────────────────────────────────────────────────────────
# Kural bayinin kendi sözünü okur (`yarim_pano_okuma`, K18); LLM'in bu cümleden yazdığı değişiklik ve özel istek kopyası taslağa girmez.
# Komut taslakta birikir (`taslak.yarim_pano`) ve her revizyonda şablondan sırayla uygulanır (duvar başına toplam). Kural tutmazsa komut
# durur, bayiye gerekçe gider ve plan açık kalır (`_plani_acik_tut`). Ayar kapalıyken (varsayılan) bugünkü yol: LLM'in değişikliği.
_YP_NEDEN = {
    "dilim": "bugün yalnız sağ ve ön duvar uzatılıp kısaltılabiliyor",
    "muhur": "bu evin planı sabit, değiştirilemiyor",
    "sistem": "bu komut yalnız prefabrik evde çalışıyor",
    "motor": "yeni plan kurulamadı",
    "cizim": "yeni plan kurulamadı",
    "konum": "evin planı bu komuta uygun değil",
    "veranda": "veranda bu duvara değiyor; veranda uzamaz",
    "karkasli": "bu duvarda karkaslı pano var",
    "girinti": "bu duvarda girinti var",
    "kubbe": "bu duvarda kubbe var",
    "cumba": "bu duvarda cumba var",
    "aciklik": "kapı ya da pencere yerinde kalmıyor",
    "cati": "çatının açıklığı değişiyor",
    "olcu": "dış ölçü yarım panoya uymuyor",
    "dizilim": "öteki duvarlardaki panolar da değişiyor",
}
_YP_HARIC_TUR = ("ayna_x", "ayna_y", "pencere_degistir", "pencere_ekle", "pencere_kaldir", "cati_degistir")


def _yp_miktar(adim: int) -> str:
    """Yarım pano sayısının bayinin sözüyle yazılışı: 1 → "yarım pano", 2 → "1 pano", 3 → "3 yarım pano"."""
    n = abs(int(adim))
    return "yarım pano" if n == 1 else (f"{n // 2} pano" if n % 2 == 0 else f"{n} yarım pano")


def _yp_istek(cephe: str, adim: int) -> str:
    return f"{YP.CEPHE_ADI[cephe].capitalize()} duvarı {_yp_miktar(adim)} {'uzatma' if adim > 0 else 'kısaltma'}"


def _yarim_pano_sozu(k: Konusma, t: Talep, metin: str | None, katalog: Katalog):
    """Bu mesajdaki yarım pano sözü. Komut yoksa ya da ev seçilmemişse (çelik ev dahil) None: bugünkü yol. Komut varsa (Talep, komutlar):
    LLM'in aynı cümleden yazdığı değişiklik ve özel istek kopyası düşer. Açık planda okunamayan pano isteği bayiye söylenir (K21)."""
    komutlar, belirsiz = YPO.oku(metin)
    if not komutlar and not belirsiz:
        return None
    kod = t.katalog_kodu or k.d["taslak"].get("katalog_kodu")
    aday = _aday_bul(k, katalog, kod) if kod else None
    if aday is None or aday.get("motor") == "genel":
        return None
    if belirsiz:
        if not k.d.get("son_is_emri") or k.d.get("asama") not in ACIK_PLAN_ASAMALARI:
            return None                               # ilk plan: bugünkü yol (ev seçimi düşmez)
        b = belirsiz[0]
        k.not_dus("kural", f"İE-39: yarım pano sözü komut sayılmadı ({b.neden})")
        if b.neden.startswith("oda adı"):
            return _bitir(k, Karar(eylem="yonlendir", gerekce="yarım pano: oda büyütme",
                                    mesaj=f"\"{b.soz}\" isteği otomatik yapılamıyor: yarım pano komutu evin dış duvarını kaydırır, odayı "
                                          "büyütmez. " + YONLENDIRME))
        ornek = "Örnek: \"sağa yarım pano uzat\" ya da \"öne 1 pano kısalt\"."
        return _bitir(k, Karar(eylem="cevapla", gerekce=PLAN_DEGISMEDI,
                                mesaj=f"\"{b.soz}\" isteğini uygulamadım: {b.neden}. {ornek}"))
    varyantlar = [v for v in t.varyantlar if v.tur in _YP_HARIC_TUR or not YPO.soz_komut_mu(v.aciklama, komutlar)]
    ozel = [s for s in t.ozel_istekler if not YPO.soz_komut_mu(s, komutlar)]
    if len(varyantlar) != len(t.varyantlar) or len(ozel) != len(t.ozel_istekler):
        k.not_dus("kural", f"İE-39: yarım pano sözünün LLM kopyası düştü ({len(t.varyantlar) - len(varyantlar)} değişiklik, "
                           f"{len(t.ozel_istekler) - len(ozel)} özel istek)")
    t = t.model_copy(update={"varyantlar": varyantlar, "ozel_istekler": ozel})
    k.not_dus("kural", "İE-39: yarım pano komutu " + ", ".join(f"{c.cephe} {c.adim:+d}" for c in komutlar))
    return t, [{"cephe": c.cephe, "adim": c.adim, "soz": c.soz[:200]} for c in komutlar]


def _yarim_pano_uygula(k: Konusma, ie: dict, ts: dict):
    """Taslaktaki komutlar şablondan sırayla (duvar başına toplam). Dönüş (İş Emri, notlar) ya da yönlendirme Karar'ı (K21)."""
    notlar = []
    toplam = YPO.birlestir(ts.get("yarim_pano") or [])
    for cephe in dict.fromkeys(c["cephe"] for c in ts.get("yarim_pano") or []):
        if cephe not in {c["cephe"] for c in toplam}:     # uzatıp kısaltınca duvar ilk yerine döner; bayi bunu da okur
            notlar.append(f"{YP.CEPHE_ADI[cephe]} duvar ilk yerine döndü")
    for c in toplam:
        try:
            s = YP.uygula(ie, c["cephe"], c["adim"])
        except YP.KomutDurdu as e:
            k.not_dus("kural", f"İE-39: komut durdu ({e.kod}): {e.neden}")
            return _bitir(k, Karar(eylem="yonlendir", gerekce=f"yarım pano komutu durdu: {e.kod}",
                                    mesaj=f"{_yp_istek(c['cephe'], c['adim'])} isteği bu evde otomatik yapılamıyor: "
                                          f"{_YP_NEDEN.get(e.kod, 'kural tutmuyor')}. " + YONLENDIRME))
        ie = s["is_emri"]
        (W0, H0), (W1, H1) = s["dis_olcu"]["once"], s["dis_olcu"]["sonra"]
        odalar = "; ".join(f"{u['ad']} {_m2(u['once_m2'])} → {_m2(u['sonra_m2'])} m²" for u in s["uzayan"])
        birikti = sum(1 for x in ts.get("yarim_pano") or [] if x["cephe"] == c["cephe"]) > 1     # notlar evin ilk hâline göre
        notlar.append(f"{YP.CEPHE_ADI[c['cephe']]} duvar {'toplam ' if birikti else ''}{_yp_miktar(c['adim'])} "
                      f"{'uzadı' if c['adim'] > 0 else 'kısaldı'} ("
                      + (f"uçtaki {YP._tr(s['silinen'])} cm özel pano kaldırıldı; " if s.get("silinen") else "")    # kart 14:57:40
                      + f"dış ölçü {YP._tr(W0)} × {YP._tr(H0)} → {YP._tr(W1)} × {YP._tr(H1)} cm" + (f"; {odalar}" if odalar else "") + ")")
    return ie, notlar


_ADDAKI_OLCU = re.compile(r" \d{2,3}x\d{2,3}(?= |$)")
_PENCERE_OLCUSU = re.compile(r"(?<![\d.,])(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:cm\s*)?[x×*]\s*(\d{1,3}(?:[.,]\d{1,2})?)(?![\d.,])", re.IGNORECASE)
_PENCERE_KOKU = ("pencere", "vasistas", "cam", "olcu", "ebat", "boyut")


def _cm_olcu(a: str, b: str) -> str:
    """Bayinin yazdığı pencere ölçüsü santimetreyle ("120x120", "1,20x1,20" → "120x120")."""
    f = lambda v: float(v.replace(",", ".")) * (100 if float(v.replace(",", ".")) < 10 else 1)
    return f"{round(f(a))}x{round(f(b))}"


def _notun_olcusu(n: str) -> str | None:
    m = re.fullmatch(r"(.+?) penceresi (\d{2,3}x\d{2,3})", n)
    return m.group(2) if m else None


def _sozdeki_notlar(notlar: list[str], cumleler: list[str]) -> list[str]:
    """İE-42 (hakem tur 4, Y-A): D-86 notlarından bayinin bu mesajda yazdığı ölçüyü taşıyanlar. LLM'in bağlamdan yinelediği eski pencere
    ("1 olsun, iç kapılar ahşap olsun" → YATAK ODASI 1 120x120) bayinin sözü değildir; notu cevaba girmez, onayı kaydettirmez."""
    olculer = {_cm_olcu(a, b) for h in cumleler for a, b in _PENCERE_OLCUSU.findall(h)}
    return [n for n in notlar if _notun_olcusu(n) in olculer]


# D-86 notunu açıklayan cümlenin dolgusu (hakem tur 5, Y4): "bir", "daha", "hepsi", oda ve alan sözü dolgu değildir
_ZATEN_DOLGU = {"olsun", "olacak", "olmali", "olarak", "kalsin", "yapin", "yapiniz", "yapalim", "yapilsin", "istiyoruz", "istiyorum",
                "isteriz", "isterim", "lutfen", "de", "da", "ve", "ile", "icin", "tamam", "evet", "bu", "su", "boyle", "ayni", "aynen",
                "cm", "santim", "olcusu", "olculeri", "ebadi", "zaten"}


def _ortak_kok(w: str, n: str) -> bool:
    """Bayinin sözcüğü notun sözcüğüyle aynı kökten mi ("mutfağın" ~ MUTFAK, "odası" ~ ODASI, "sol" = sol, "1" = 1)."""
    if w == n:
        return True
    if w.isdigit() or n.isdigit() or len(w) < 3 or len(n) < 3:
        return False
    i = next((j for j, (a, b) in enumerate(zip(w, n)) if a != b), min(len(w), len(n)))
    return i >= 4 or (i >= 3 and w.startswith("oda") and n.startswith("oda"))


def _zaten_kapsar(cumleler: list[str], notlar: list[str]) -> bool:
    """İE-42 (hakem tur 4, Y-A; tur 5, Y4): bu mesajın her istek cümlesi bir D-86 notuyla tümüyle açıklanıyor mu? Cümlede notun ölçüsü
    olmalı; ölçü, pencere sözü ve dolgu (`_ZATEN_DOLGU`, hitap) çıkınca kalan her sözcük ölçüsü cümlede geçen notun odasının sözcüğüdür
    ("yatak odası 1 penceresi 120x120 olsun" evet; "… ve veranda olsun", "… ve bir oda daha olsun", "yatak odası 1 ve salon penceresi
    120x120", "mutfak penceresi 120x120" (not YATAK ODASI 1), "… 120x120 ve yükseklik 260 olsun", "iç kapılar ahşap olsun" hayır). Çoğul
    oda sözü ("yatak odaları") en az iki not ister; "hepsi", "bütün" kapsamaz. Pencere notu olmayan D-86 notu sözle denetlenemez."""
    olculer = {_notun_olcusu(n) for n in notlar} - {None}
    if not cumleler or not olculer:
        return not cumleler
    for h in cumleler:
        sozdeki = {_cm_olcu(a, b) for a, b in _PENCERE_OLCUSU.findall(h)} & olculer
        if not sozdeki:
            return False                                       # cümlede notun ölçüsü yok
        kalan = _PENCERE_OLCUSU.sub(lambda m: " " if _cm_olcu(*m.groups()) in olculer else m.group(0), h.lower())
        eslesen = [n for n in notlar if _notun_olcusu(n) in sozdeki]
        oda = set()
        for n in eslesen:
            oda |= set(CO.norm(_ADDAKI_OLCU.sub("", re.sub(r" penceresi \d{2,3}x\d{2,3}$", "", n))).split())
        for w in CO.norm(kalan).split():
            if w.startswith(_PENCERE_KOKU) or w in _ZATEN_DOLGU or w in _SECIM_NEZAKET or w in _CATI_EKLERI:
                continue
            if not any(_ortak_kok(w, x) for x in oda):
                return False
            if re.search(r"l[ae]r(?:i|in|ini|a|e|da|de|dan|den)?$", w) and len(eslesen) < 2:
                return False                                   # çoğul oda sözü tek notla kapsanmaz
    return True


def _zaten_notu(notlar: list[str]) -> str:
    """D-86: istenen değişiklik planda zaten var. Pencere notu "… penceresi zaten 100x140" olur (seçilmiş pencerenin önceki ölçüsü yazılmaz:
    "MUTFAK 120x120 sol penceresi 120x120" → "MUTFAK sol penceresi zaten 120x120"); başka not genel cümleyle; not yoksa boş."""
    parcalar = []
    for n in notlar:
        if "sayıldı" in n:                              # "… mevcut penceresi ölçü değişikliği sayıldı (ekleme değil)": açıklama notu
            continue
        m = re.fullmatch(r"(.+?) penceresi (\d{2,3}x\d{2,3})", n)
        if not m:
            return "istediğiniz değişiklik planda zaten var"
        ad = _ADDAKI_OLCU.sub("", m.group(1))
        parcalar.append(f"{ad} penceresi zaten {m.group(2)}")
    return ", ".join(parcalar)


_CIZIM_OKUMA = "cizim-okuma"                           # `gorsel_okuma.KAYNAK`: plan bayinin çiziminden okundu (İE-20)


def _plan_basi(katalog: Katalog, kaynak: str, rev: int, ozet: str) -> str:
    """D-85: prefabrik plan metninin başı, kodun metni. Model: "PA-06 seçildi" / "PA-06 r02". Çizimden okunan plan: r01'de okumanın
    kod metni ("Çiziminizdeki plan (7,73 × 8,88 m, 2+1)", `worker`), sonra "Çiziminizdeki plan r02". Dış ölçüden kurulan plan (GRID):
    r01'de baş yok ("Dış ölçü … pano)." ön bilgisi yeter), sonra "Plan r02"."""
    if kaynak == _CIZIM_OKUMA:
        ad = "Çiziminizdeki plan"
        return (ozet.strip().rstrip(".") if ozet.startswith(ad) else ad) if rev == 1 else f"{ad} r{rev:02d}"
    if str(kaynak).startswith("GRID-"):
        return "" if rev == 1 else f"Plan r{rev:02d}"
    ad = _gorunen_kod(katalog, kaynak)
    return f"{ad} seçildi" if rev == 1 else f"{ad} r{rev:02d}"


def _musteri_adi(ie: dict) -> str:
    """BK-94 tur 4 (S06, canlı 29 Kasım 2026): bayinin yazdığı müşteri adı plan mesajında ve PDF başlığında görünür (D-33):
    "PA-16 seçildi (müşteri: Ahmet Yılmaz)". Ad yoksa boş (mesaj bugünkü gibi); ada karışan numara maskelenir (D-09)."""
    return celik.numarasiz(" ".join(str((ie.get("talep") or {}).get("musteri_adi") or "").split()))


def _gorunen_kod(katalog: Katalog, kod: str) -> str:
    """Bayinin gördüğü kod: aday kaydının gösterimi ("PA06K" → "PA-06-K"); katalog modeli kendi kodu ("P6001")."""
    a = (getattr(katalog, "adaylar", None) or {}).get(Katalog.kod_normalize(kod) or "")
    return SC.gosterim(a) if a else str(kod)


_TR = str.maketrans("ıİşŞğĞüÜöÖçÇâÂîÎûÛ", "iissgguuooccaaiiuu")
_EKLE_RX = re.compile(r"\b(ekle\w*|ilave\w*|fazladan|ek (bir )?pencere|yeni (bir )?pencere|ikinci (bir )?pencere|bir tane daha|bir de\b"
                      r"|(bir|1) (tane )?pencere (koy\w*|ac\w*|olsun|istiyor\w*|lazim|gerek\w*)|pencere koy\w*)")
_DEGISTIR_RX = re.compile(r"\b(degis\w*|yap\w*|olsun|olacak|olmali|penceresi\w*|olcusu\w*|buyut\w*|kucult\w*|yerine|cevir\w*|genislet\w*)\b")


def _sozcuk_norm(metin: str) -> str:
    """Küçük harf, Türkçe harfler sadeleştirilmiş, noktalama boşluk; SÖZCÜK SINIRLARI KORUNUR ('bekle' ≠ 'ekle')."""
    q = (metin or "").translate(_TR).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", q)).strip()


_PENCERE_CEVAP_SOZ = re.compile(r"degis\w*|ekle\w*|ilave\w*|yap\w*|olsun|olcu\w*|pencere\w*|ikinci|tane|daha|sadece|onu")


def _pencere_cevabi_saf(metin: str | None) -> bool:
    """Kısa cevapta "değiştir"/"ekle" ve dolgu sözcükleri dışında sözcük yok mu? ("aynalı olsun" saf değildir.)"""
    return all(_PENCERE_CEVAP_SOZ.fullmatch(w) or w in _DOLGU or w in _SELAM for w in _sozcuk_norm(metin).split())


def _pencere_anahtari(p: dict) -> tuple:
    """Konuşma taslağındaki pencere satırının kimliği (konusma._anahtar ile aynı: mahal, işlem, duvar)."""
    return (str(p.get("mahal") or "").strip().lower(), p.get("islem"), p.get("duvar"))


_OLUMSUZ_PENCERE = re.compile(r"\b(olmasin\w*|olmayacak|istemiyor\w*|istemem|degil\w*|yok|degistirme\w*|yapma\w*|ekleme\w*|koyma\w*)\b")
_SORU_EKI = re.compile(r"\b(mi|mu|misiniz|musunuz|miyiz|muyuz|midir|mudur|mismiz)\b")
_ACIK_YENI = re.compile(r"\b(yeni (bir |bi )?(talep|proje|ev|siparis|musteri|teklif)\w*|baska (bir |bi )?(talep|proje|ev|musteri|siparis)\w*|sifirdan)\b")


def _acik_yeni_talep(metin: str | None) -> bool:
    """Bayi açıkça yeni bir talep mi diyor? ("yeni talep", "yeni bir ev", "başka müşteri için", "sıfırdan"; "yeni pencere"
    ve hemen ardından olumsuzlanan "yeni talep değil" sayılmaz)"""
    q = " " + _sozcuk_norm(metin) + " "
    return any(not re.match(r"\s*(degil|yok)\b", q[m.end():]) for m in _ACIK_YENI.finditer(q))


def _olcu_norm(s: str | None) -> str | None:
    m = re.search(r"(\d{2,3})\s*[xX×*]\s*(\d{2,3})", s or "")
    return f"{m.group(1)}x{m.group(2)}" if m else None


def _pencere_soz_niyeti(metin: str | None, mahal: str | None, olcu: str | None) -> str:
    """Bir pencere satırı için bayinin sözü. Yalnız o satırı anan bölümler okunur (oda adı, ölçü ya da "pencere" geçen);
    "çatı beşik olsun"daki "olsun" pencereye sayılmaz. Bu bölümlerde olumsuzluk ("olmasın", "değiştirmeyin") ya da soru
    ("… yapsak değişir mi?") varsa söz belirsizdir: pencere sessizce değişmez, sorulur."""
    parcalar = re.findall(r"[^;,.!?\n]+[;,.!?\n]*", metin or "")
    mahal_n = varyant._norm(mahal or "") if mahal else ""
    olcu_n = _olcu_norm(olcu) if olcu else None
    ilgili = []
    for parca in parcalar:
        q = _sozcuk_norm(parca)
        bitisik = q.replace(" ", "")
        if (olcu_n and _olcu_norm(parca) == olcu_n) or (mahal_n and mahal_n in bitisik) or re.search(r"\bpencere\w*", q):
            ilgili.append(parca)
    if not ilgili:
        return _pencere_niyeti(metin)
    for parca in ilgili:
        q = " " + _sozcuk_norm(parca) + " "
        if "?" in parca or _SORU_EKI.search(q) or _OLUMSUZ_PENCERE.search(q):
            return "belirsiz"
    return _pencere_niyeti(" ".join(ilgili))


def _olumsuz_ya_da_soru(metin: str | None) -> bool:
    q = " " + _sozcuk_norm(metin) + " "
    return "?" in (metin or "") or bool(_SORU_EKI.search(q)) or bool(_OLUMSUZ_PENCERE.search(q))


def _pencere_niyeti(metin: str | None) -> str:
    """Bayinin sözünde pencere için ne var: 'ekle' (açık ekleme sözü), 'degistir' (açık ölçü değiştirme sözü), 'belirsiz' (ikisi de yok
    ya da ikisi de var). Sözcük sınırıyla arar: 'bekle' ekleme değildir; 'bir pencere koy' eklemedir; 'penceresi 120x180 olsun' değişikliktir."""
    q = " " + _sozcuk_norm(metin) + " "
    if _olumsuz_ya_da_soru(metin):      # 29.09 (Astra): "değiştirme", "eklemeyin", "olmasın", "… mi?" hiçbir işlem sayılmaz
        return "belirsiz"
    ekle = bool(_EKLE_RX.search(q)); degistir = bool(_DEGISTIR_RX.search(q))
    if ekle and not degistir:
        return "ekle"
    if degistir and not ekle:
        return "degistir"
    return "belirsiz"


def _pencere_varyantlarina_soz_isle(t: Talep, metin: str | None) -> Talep:
    """Bu mesajdan gelen her "pencere_degistir" varyantına bayinin bu mesajdaki sözü (soz_niyeti) işlenir. Varyant İş Emri
    üretilirken odası bulunursa pencere satırına çevrilir ve B1 kuralları uygulanır (bkz. _is_emri_uret): söz belirsizse sorulur."""
    if not any(v.tur == "pencere_degistir" for v in t.varyantlar):
        return t
    from .sema import Varyant
    yeni = []
    for v in t.varyantlar:
        if v.tur == "pencere_degistir":
            prm = dict(v.parametreler or {})
            olcu = prm.get("yeni") or prm.get("olcu") or prm.get("yeni_olcu") or _olcu_bul(v.aciklama)
            prm["soz_niyeti"] = _pencere_soz_niyeti(metin, prm.get("mahal"), olcu)
            v = Varyant(tur=v.tur, aciklama=v.aciklama, parametreler=prm)
        yeni.append(v)
    return t.model_copy(update={"varyantlar": yeni})


def _olcu_bul(metin: str) -> str | None:
    import re
    m = re.search(r"(\d{2,3})\s*[xX×]\s*(\d{2,3})", metin or "")
    return f"{m.group(1)}x{m.group(2)}" if m else None


def _mahal_eslestir_metinde(ie: dict, metin: str) -> list[str]:
    """Serbest metinde geçen mahal adını şablon mahalleriyle eşleştir; en uzun (en özgül) eşleşmeyi tercih et."""
    q = varyant._norm(metin or "")
    adaylar = [m["ad"] for m in ie["mahaller"] if varyant._norm(m["ad"]) in q]
    if not adaylar:
        return []
    en_uzun = max(len(varyant._norm(a)) for a in adaylar)
    return [a for a in adaylar if len(varyant._norm(a)) == en_uzun]


def _mahal_eslestir(ie: dict, mahal: str | None) -> list[str]:
    """LLM'in yazdığı mahal adını şablondaki mahallerle eşleştir (normalize alt dize). Birden çok eşleşme → belirsiz."""
    if not mahal:
        return []
    q = varyant._norm(mahal)
    adlar = [m["ad"] for m in ie["mahaller"]]
    tam = [a for a in adlar if varyant._norm(a) == q]
    if tam:
        return tam
    return [a for a in adlar if q in varyant._norm(a) or varyant._norm(a) in q]


# Oda adının sözcükleri: plandaki yazılış ("Y.ODASI", "EBV BANYO 1", "SALON+MUTFAK") ile bayinin sözü ("yatak odası", "ebeveyn banyosu")
_ODA_TURU = (("ebeveyn", r"ebeveyn\w*|ebv|e|buyuk(?= yatak)"), ("cocuk", r"cocuk\w*"), ("yatak", r"yatak\w*|y(?= odasi)"), ("salon", r"salon\w*|oturma\w*|yasam\w*"), ("mutfak", r"mutfa(?:k|g)\w*"),
             ("banyo", r"banyo\w*|dus\w*"), ("wc", r"wc\w*|tuvalet\w*|lavabo\w*"), ("hol", r"hol\w*|koridor\w*"), ("antre", r"antre\w*|giris\w*"), ("veranda", r"veranda\w*|teras\w*|sundurma\w*"))
_ODA_SIRASI = {"birinci": 1, "ilk": 1, "ikinci": 2, "ucuncu": 3, "dorduncu": 4}


def _oda_kimligi(ad: str | None) -> tuple[frozenset, int | None]:
    """Oda adının türleri ve numarası: "Y.ODASI 2" → ({yatak}, 2); "2. yatak odası" → ({yatak}, 2)."""
    s = re.sub(r"[^a-z0-9]+", " ", CO.norm(str(ad or "").replace(".", " ").replace("+", " ")))
    no = next((int(w) if w.isdigit() else _ODA_SIRASI[w] for w in s.split() if w in _ODA_SIRASI or re.fullmatch(r"[1-9]", w)), None)
    return frozenset(t for t, rx in _ODA_TURU if re.search(rf"\b(?:{rx})\b", s)), no


def _oda_esi(adlar: list[str], mahal: str | None) -> list[str]:
    """Bayinin oda sözünün plandaki karşılığı ("yatak odası" → "Y.ODASI"; canlı, 27 Aralık 2026 02:31: yatak odası adı "Y.ODASI" yazılı
    evlerde bot aynı oda sorusunu iki kez soruyordu). Planda banyo yoksa WC, WC yoksa banyo; "Y.ODASI" yanında "Y.ODASI 2" varsa ilki 1."""
    tur, no = _oda_kimligi(mahal)
    if not tur:
        return []
    odalar = [(a, *_oda_kimligi(a)) for a in adlar]
    for istenen in (tur, *((frozenset({"wc"}),) if tur == {"banyo"} else (frozenset({"banyo"}),) if tur == {"wc"} else ())):
        uyan = [(a, n) for a, t, n in odalar if istenen <= t]
        if istenen == {"yatak"} and not uyan:                       # "ODA 1", "ODA 2" yazan planlar
            uyan = [(a, n) for a, t, n in odalar if not t and re.match(r"\s*oda\b", CO.norm(a))]
        if uyan:
            break
    if no is not None and uyan:
        return [a for a, n in uyan if (n or 1) == no] if len(uyan) > 1 or uyan[0][1] is not None else [uyan[0][0]] if no == 1 else []
    return [a for a, _ in uyan]


def _mahal_bul(k: Konusma, ie: dict, mahal: str | None) -> list[str]:
    """`_mahal_eslestir`; planda ayrı mutfak yoksa ve tek salon varsa "mutfak" salondur (açık mutfak; canlı, 27 Aralık 2026 01:04: bayi
    "mutfak penceresi" yazdı, bot dört kez oda sordu). Bayiye söylenir (`k.mutfak_salonda`)."""
    out = _mahal_eslestir(ie, mahal)
    if not out and getattr(k, "istek_notu", False):
        out = _oda_esi([m["ad"] for m in ie["mahaller"]], mahal)
    if out or not re.fullmatch(r"(?:acik )?mutfa(?:k|g)\w*", CO.norm(mahal)):
        return out
    salon = [m["ad"] for m in ie["mahaller"] if re.search(r"\bsalon|\boturma", CO.norm(m["ad"]))]
    if len(salon) != 1:
        return out
    k.mutfak_salonda = f"Bu planda mutfak {salon[0]} odasının içinde. "
    return salon


def _eski_taslak(k: Konusma) -> bool:
    """Taslağın son değiştiği an (selam ya da genel soru cevabı saymaz); eski durum dosyasında yoksa son kayıt anı."""
    son = k.d.get("taslak_zamani") or k.d.get("guncellendi") or 0
    return son > 0 and time.time() - son > ESKI_TASLAK_SN


_SELAM = {"merhaba", "merhabalar", "selam", "selamlar", "slm", "sa", "gunaydin", "iyi", "gunler", "aksamlar", "hayirli",
          "isler", "kolay", "gelsin", "lokman", "bey", "beyefendi", "hocam", "abi", "abim", "hanim", "tesekkurler"}


def _model_kodlari_ve_kalan(metin: str | None, katalog: Katalog) -> tuple[list[str], str]:
    """Mesajdaki katalog kodları ve kodlar çıkarılınca kalan metin (başa gelen selamlaşma sözcükleri dahil edilmez)."""
    kodlar, kalan = [], []
    for sira, soz, kod in _sozcukler(metin, katalog):
        (kodlar.append(kod) if kod else kalan.append(soz))
    return kodlar, " ".join(kalan)


def _sozcukler(metin: str | None, katalog: Katalog) -> list[tuple[int, str, str | None]]:
    """(sözcük sırası, sözcük, katalog kodu ya da None). WhatsApp biçim işaretleri (*_~) atlanır; "P 6001", "p-6001",
    "6001", "P6001'i", "P6001/aynalı" kod olarak tanınır. Baştaki selamlaşma sözcükleri atlanır, sıra onlardan sonra başlar."""
    toks = [x for x in re.split(r"[\s,.;:!?'’/()*_~\-]+", metin or "") if x]
    out, i, sira = [], 0, 0
    while i < len(toks):
        a = toks[i]
        if sira == 0 and _sozcuk_norm(a) in _SELAM:
            i += 1; continue
        if a.upper() in ("P", "Ç", "C") and i + 1 < len(toks) and re.fullmatch(r"\d{4}", toks[i + 1]):
            a = a + toks[i + 1]; i += 1
        elif a.upper() in ("KT", "PA") and i + 1 < len(toks) and re.fullmatch(r"\d{2}", toks[i + 1]):        # İE-08: "KT-01", "KT 01"; İE-36: "PA-04"
            a = a + toks[i + 1]; i += 1
        # İE-08: varyant harfi ayrı belirteçse ("Ç8801-K", "Ç8801 K") ve o aday kayıtlıysa birleşir; LLM'siz, yalnız kayıtlı kodlar
        # İE-37: prefabrik çatı seçeneği de ("PA-06-K", "PA 06 K"; yalnız kayıtlı ve görünür kod)
        if re.fullmatch(r"[PÇC]\d{4}|PA\d{2}", a.upper()) and i + 1 < len(toks) and re.fullmatch(r"[A-Za-z]", toks[i + 1]) and katalog.aday(a + toks[i + 1].upper()):
            a = a + toks[i + 1].upper(); i += 1
        m = katalog.bul(a)
        ad = katalog.aday(a) if m is None else None
        out.append((sira, a, m["code"] if m else (ad["kod"] if ad else None)))
        sira += 1; i += 1
    return out


def _model_koduyla_basliyor(metin: str | None, katalog: Katalog) -> str | None:
    """Bayinin mesajı (selamlaşma sözcüklerinden sonra) katalogdaki bir model koduyla mı başlıyor? Öyleyse kodu döner."""
    ilk = [kod for sira, _soz, kod in _sozcukler(metin, katalog) if sira == 0 and kod]
    return ilk[0] if ilk else None


_YENI_SOZ = re.compile(r"yeni(si|sini)?|sifirdan|baska")
_DEGISIKLIK_SOZ = re.compile(r"degisikli[kg]\w*|degistir\w*|revizyon\w*|revize|onceki\w*|devam\w*|ayni(si|sina)?|eski(si|sinin|sine|sini)?")
_OLUMSUZ = {"degil", "yok", "hayir", "olmasin", "istemiyorum", "istemem"}
_DOLGU = {"ve", "ama", "evet", "tamam", "lutfen", "bu", "o", "su", "bir", "talep", "talebi", "talebim", "olsun", "proje", "projesi",
          "taslak", "taslagin", "taslagi", "taslaga", "mesaj", "mesajim", "benim", "is", "isi", "plan", "plani", "planin"}


def _eski_taslak_cevabi(metin: str | None) -> tuple[str | None, bool, bool]:
    """(cevap, saf, deneme). cevap: 'yeni' | 'degisiklik' | None (yok, ikisi birden ya da olumsuzlanmış). saf: cevap ve
    dolgu sözcükleri dışında sözcük yok. deneme: mesajda cevap sözcüğü ya da olumsuzluk var (bayi cevap vermeye çalışmış).
    "yeni değil", "değişiklik yok" anlaşılmadı sayılır; "yeniden" yeni sayılmaz."""
    soz = _sozcuk_norm(metin).split()
    yeni = [w for w in soz if _YENI_SOZ.fullmatch(w)]
    degis = [w for w in soz if _DEGISIKLIK_SOZ.fullmatch(w)]
    olumsuz = [w for w in soz if w in _OLUMSUZ]
    kalan = [w for w in soz if w not in yeni and w not in degis and w not in olumsuz and w not in _DOLGU and w not in _SELAM]
    deneme = bool(yeni or degis or olumsuz)
    if olumsuz or bool(yeni) == bool(degis):
        return None, False, deneme
    return ("yeni" if yeni else "degisiklik"), not kalan, deneme


def _icerikli(t: Talep) -> bool:
    """LLM çıkarımında plan içeriği var mı (model, ölçü, oda, pencere, varyant, özel istek…)?"""
    d = t.model_dump(exclude={"niyet", "guven", "ozet", "belirsizlikler", "musteri"})
    return any(v not in (None, [], {}, "") for v in d.values())


def _kisalt(metin: str | None, n: int = 60) -> str:
    m = " ".join((metin or "").split())
    return m if len(m) <= n else m[:n - 1] + "…"


def _dusen_not(bekleyen_metin: str) -> str:
    return f"Sorumu cevaplamadan yeni mesaj yazdığınız için önceki mesajınızı («{_kisalt(bekleyen_metin)}») işlemedim; gerekirse yeniden yazın. "


def _sure_metni(saniye: float) -> str:
    saat = int(saniye // 3600)
    return f"{saat // 24} gün" if saat >= 48 else f"{max(saat, 1)} saat"


def _bekleyeni_birak(k: Konusma) -> str:
    """Askıdaki D-01 sorusunu kapatır; bekletilen mesajın metnini döner. Soru sayacı (eski_taslak_soru) kalır."""
    k.d.pop("bekleyen_talep", None); k.d.pop("bekleyen_zamani", None)
    if k.d.get("son_soru_alani") == ESKI_TASLAK_SORUSU:
        k.d["son_soru_alani"] = None
    return k.d.pop("bekleyen_metin", "") or ""


def _eski_taslak_sor(k: Konusma, t: Talep | None = None, metin: str | None = None) -> Karar:
    """D-01: mesaj bekletilir, bayiye yeni mi değişiklik mi diye sorulur. t verilmezse bekleyen mesaj korunur ve soru
    yinelenir. Soru, eksik bilgi sorularının sınırına (MAX_SORU) sayılmaz; ESKI_TASLAK_EN_COK kez sorulduktan sonra
    talep insana devredilir."""
    n = k.d.get("eski_taslak_soru", 0) + 1
    if t is not None:
        k.d["bekleyen_talep"] = t.model_dump(mode="json")
        k.d["bekleyen_metin"] = (metin or "").strip()
    if n > ESKI_TASLAK_EN_COK:
        # BK-08 madde 9: gerekçe günlüğe gider; bayinin cümlesi yazılmaz, yalnız bekleyen talebin kodu (metin konuşma kaydında ve panelde)
        kod = (k.d.get("bekleyen_talep") or {}).get("katalog_kodu") or "kodsuz"
        _bekleyeni_birak(k); k.d.pop("eski_taslak_soru", None)
        return _bitir(k, Karar(eylem="yonlendir", gerekce=f"eski taslak sorusu cevapsız (D-01); bekleyen mesaj: {numara.maskele(str(kod))} talebi",
                               mesaj="Önceki taslakla ilgili sorumu netleştiremedim. " + YONLENDIRME))
    k.d["bekleyen_zamani"] = int(time.time())
    k.d["son_soru_alani"] = ESKI_TASLAK_SORUSU
    k.d["eski_taslak_soru"] = n
    if n == 1:
        ts = k.d["taslak"]
        ie_no = (k.d.get("son_is_emri") or {}).get("is_emri_no")
        ne = ts.get("ozet") or ts.get("katalog_kodu") or "açık taslak"
        son = k.d.get("taslak_zamani") or k.d.get("guncellendi") or time.time()
        mesaj = (f"Önceki taslağınız ({_kisalt(ne)}{', ' + ie_no if ie_no else ''}) {_sure_metni(time.time() - son)} önce kaldı. "
                 "Bu mesaj yeni bir talep mi, yoksa o taslağın değişikliği mi? \"yeni\" ya da \"değişiklik\" yazmanız yeterli.")
    else:
        mesaj = ("Anlayamadım: bu yeni bir talep mi, yoksa önceki taslağınızın değişikliği mi? Lütfen yalnız \"yeni\" ya da "
                 "\"değişiklik\" yazın; ek isteğinizi sonra yazabilirsiniz.")
    return _bitir(k, Karar(eylem="sor", soru_alani=ESKI_TASLAK_SORUSU, mesaj=mesaj,
                           gerekce="eski taslak: yeni mi değişiklik mi (D-01)" + (" · yinelendi" if n > 1 else "")))


_ONCELIK_SOZ = {"butce": re.compile(r"\b(butce|ucuz|ekonomik|fiyat|maliyet)\w*"),
                "yasam": re.compile(r"\b(yasam|salon|genis|ferah|buyuk oda)\w*"),
                "montaj": re.compile(r"\b(montaj|hizli|cabuk|kisa sure|erken)\w*"),
                "yok": re.compile(r"\b(fark etmez|farketmez|hepsi|yok|onemli degil|onemsiz|gecin|atla)\w*")}


def _oncelik_cevabi(metin: str | None) -> str | None:
    """Kısa öncelik cevabı: 'butce' | 'yasam' | 'montaj' | 'yok' | None (cevap değil ya da iki öncelik birden)."""
    q = " " + _sozcuk_norm(metin) + " "
    if len(q.split()) > 8:
        return None
    eslesen = [ad for ad, rx in _ONCELIK_SOZ.items() if rx.search(q)]
    return eslesen[0] if len(eslesen) == 1 else None


def _seti_kapat(k: Konusma, kod: str) -> None:
    """Açık seçenek seti varsa seçimle kapanır (setteki ya da set dışı bir aday kodu)."""
    st = k.d.get("secenek_seti")
    if st and st.get("durum") == "acik":
        st["durum"] = "secildi"; st["secilen_kod"] = kod
        st["set_disi"] = kod not in {a["kod"] for a in st.get("adaylar") or []}
        if st.get("tur") == "cati_varyanti":
            _cati_secildi(k, kod)                     # İE-42: çatı seçildi; onayda çatı seti yeniden sunulmaz
        k.not_dus("kural", f"seçenek setinden seçim: {kod}" + (" (set dışı)" if st["set_disi"] else ""))


def _secenekler(k: Konusma, katalog: Katalog, ts: dict, uygun: list[dict] | None = None, tur: str = "alan", referans: dict | None = None,
                ek_not: str = "", bas: str | None = None, gerekce_on: str = "", yakin: bool = False, ilk: str = "") -> Karar | None:
    """İE-04: aday kaydından uyan aday varsa seçenek seti. Önce (bir kez) öncelik sorulur; sonra set sunulur. Hiç aday yoksa None
    (çağıran bugünkü davranışa döner). Set kaydı konuşmadadır; kimlikler s:<set>:<kod>; eski set 'eskidi' olur.
    İE-08: `uygun` verilirse (çatı seti, tur 'cati_varyanti') sıra hazırdır, puanlanmaz; çelikte öncelik sorusu hiç sorulmaz (Lokman, 12.10.2026).
    `ek_not` (yalnız çelik): set mesajının sonuna (saklanan değişiklik isteği, yeniden sunum)."""
    hazir = uygun is not None
    uygun = SC.tek_plan(SC.uygun_adaylar(katalog, ts)) if uygun is None else uygun     # İE-25: çatı varyantı plan seçilince
    if not uygun:
        return None
    if not hazir and getattr(k, "istek_notu", False) and ((ts.get("veranda") or {}).get("istiyor") is False or SCV.veranda_sozu(k.d.get("son_metin")) == "verandasiz"):
        uygun = [a for a in uygun if not (SC._f(a.get("veranda_m2")) or 0) > 0] or uygun        # "verandasız 2+1 istiyorum": verandasız ev varsa yalnız onlar
    celik_mi = ts.get("yapi_turu") == "celik" or SC.celik_seti_mi(uygun)
    if ts.get("oncelik") is None and len(uygun) >= 2 and not celik_mi and tur != "cati_varyanti" and not yakin \
            and not getattr(k, "oncelik_sorulmaz", False):      # İE-50: kayan kartlar açıkken sorulmaz; bayi evleri yan yana görür. İE-37: çatı setinde
                                                                                                    # öncelik yok; D-172: en yakın planlarda da
        k.d["taslak"]["oncelik_soruldu"] = True
        return _soru(k, "oncelik", "Sıralamada ne öne çıksın: bütçe mi, yaşam alanı mı, kısa montaj mı? Fark etmezse \"fark etmez\" yazın.",
                     butonlar=[{"id": "q:oncelik:butce", "baslik": "Bütçe önce"}, {"id": "q:oncelik:yasam", "baslik": "Yaşam alanı önce"},
                               {"id": "q:oncelik:montaj", "baslik": "Kısa montaj"}])
    sirali = uygun if hazir else SC.puanla(uygun, ts, getattr(k, "istek_notu", False))
    kaynak_id = getattr(k, "son_mesaj_id", None) or f"{k.gonderen}:{int(time.time())}"   # worker.isle verir: aynı mesaj → aynı set kimliği
    st = SC.set_kaydi(kaynak_id, sirali, ts, tur=tur)
    eski = k.d.get("secenek_seti")
    if eski and eski.get("durum") == "acik" and eski.get("id") != st["id"]:
        eski["durum"] = "eskidi"
        k.d.setdefault("eski_setler", []).append(eski)
        k.d["eski_setler"] = k.d["eski_setler"][-5:]
    k.d["secenek_seti"] = st
    test_var = any(a.get("durum") == "test" for a in st["adaylar"])
    mesaj = SC.cati_mesaji(sirali, referans or sirali[0], bas) if tur == "cati_varyanti" else SC.mesaj_metni(sirali, ts, yakin=yakin, ilk=ilk)
    if test_var:
        mesaj = "[TEST VERİSİ — gerçek seçenek değildir] " + mesaj
    if ek_not:
        mesaj = f"{mesaj}\n\n{ek_not}"
    butonlar = [{"id": f"s:{st['id']}:{a['kod']}", "baslik": f"{a['sira']}. {SC.gosterim(a)}"[:20]} for a in sirali[:SC.EN_COK_GORSEL]]
    if not getattr(k, "oncelik_sorulmaz", False):              # İE-50: kart setine bakmak soru değildir; dördüncü sette "Talebi netleştiremedim" geliyordu
        k.d["soru_sayisi"] += 1
    else:
        k.d["soru_sayisi"], k.d["son_sorulan"] = 0, None       # evler geldi: soru hakkı yenilenir (canlı, 27 Aralık 2026 03:20: üç "Kaç oda?" sorusundan
    k.d["son_soru_alani"] = "secenek"                          # sonra eksiksiz doldurulan talep formu "Talebi netleştiremedim" aldı, hiç ev gelmedi)
    if k.d["soru_sayisi"] > MAX_SORU:
        return _bitir(k, Karar(eylem="yonlendir", gerekce="soru sınırı", mesaj="Talebi netleştiremedim. " + YONLENDIRME))
    return _bitir(k, Karar(eylem="secenek", soru_alani="secenek", mesaj=mesaj, secenek_seti=st, butonlar=butonlar,
                           gerekce=f"{gerekce_on}seçenek seti {st['id']}: {len(sirali)} aday" + (" (test verisi)" if test_var else "")))


ANLASILMADI_ILETTIM = "Bu isteğinizi anlayamadım. Lokman Bey'e ilettim; size dönüş yapacak."


def _soru_siniri(k: Konusma) -> Karar:
    """İE-50 (canlı, 27 Aralık 2026 02:02: "Talebi netleştiremedim", isteğin tamamı yazılmışken). Aynı soru MAX_SORU kez cevapsız kaldı: istek
    Lokman'a gider, askıdaki istek düşer, açık plan ve talep durur (Lokman, 26 Aralık 20:34: "bayi yine en sona kadar gitsin")."""
    ie = k.d.get("son_is_emri") or {}
    if _acik_plan_var(k):
        if isinstance(k.d.get("plan_taslagi"), dict):
            k.d["taslak"] = json.loads(json.dumps(k.d["plan_taslagi"]))
        k.d["asama"] = "onay_bekliyor"
    k.d["soru_sayisi"], k.d["son_soru_alani"], k.d["son_sorulan"] = 0, None, None
    for a in ("pencere_islem_satiri", "pencere_islem_sorusu", "pencere_mahal_sorusu", "pencere_secim"):
        k.d.pop(a, None)
    kr = _soru_yaniti(k, k.d.get("son_metin"), ANLASILMADI_ILETTIM + (f" Planınız ({ie.get('is_emri_no')} r{int(ie.get('revizyon') or 1):02d}) değişmedi."
                                                                       if ie else ""), True)
    if ie:
        kr.butonlar = _plan_dugmeleri(ie)
    return kr


def _soru(k: Konusma, alan: str, metin: str, butonlar: list[dict] | None = None) -> Karar:
    if getattr(k, "istek_notu", False) and k.d.get("son_sorulan") != alan:      # yalnız yinelenen soru sayılır; başka soru yeni sorudur
        k.d["soru_sayisi"] = 0
    k.d["soru_sayisi"] += 1
    k.d["son_soru_alani"] = k.d["son_sorulan"] = alan
    if k.d["soru_sayisi"] >= MAX_SORU and getattr(k, "istek_notu", False):
        return _soru_siniri(k)
    if k.d["soru_sayisi"] > MAX_SORU:
        return _bitir(k, Karar(eylem="yonlendir", gerekce="soru sınırı", mesaj="Talebi netleştiremedim. " + YONLENDIRME))
    return _bitir(k, Karar(eylem="sor", soru_alani=alan, mesaj=metin, gerekce=f"eksik: {alan}", butonlar=butonlar))


# ───────────────────────── BK-29 PR-2 (pano 201, 210): oda ve pencere soruları, plan değişmedi ─────────────────────────
# 13 Kasım 2026 WhatsApp denetimi: iki pencereli odada bot soru sormadan yönlendiriyordu ("mutfak penceresi 120x120 olsun", PA-06);
# "salonun sol penceresi" sözündeki "sol" okunmuyordu; "Hangi odanın penceresi?" sorusuna "Oda 1" cevabı anlaşılmıyordu.
PLAN_DEGISMEDI = "plan değişmedi"
_DUVAR_ADI = {"sol": "sol", "sag": "sağ", "on": "ön", "arka": "arka"}
# "öndekileri", "salonun önündekini", "soldakini" (canlı, 27 Aralık 2026 06:00) aynı duvar sözünün ekli hâlidir
_DUVAR_SOZ = {"sol": re.compile(r"\bsol(da|daki\w*|u|unda|undaki\w*)?\b"),
              "sag": re.compile(r"\bsag(da|daki\w*|i|inda|indaki\w*)?\b"),
              "arka": re.compile(r"\barka(da|daki\w*|si|sinda|sindaki\w*)?\b"),
              "on": re.compile(r"\b(onde|ondeki\w*|onunde|onundeki\w*)\b|\bon (duvar|cephe|taraf)\w*")}
_ON_HAM = re.compile(r"(?<!\w)(ön|önde|öndeki\w*|önü|önünde|önündeki\w*)(?!\w)(?!\s+onay)")    # "ön onay planı" duvar değil (hakem 4)
# BK-29 tur 5 (pano 216; tur 3 canlı gözlem 1): onay bekleyen planda "iptal" ilk yazışta "Anladım. Neyi değiştirelim?" alıyordu, talep
# ikinci "iptal"le kapanıyordu. Bayinin açık iptal sözü (K18) talebi ilk yazışta kapatır; "beğenmedim", "olmadı", "hayır" revizyon sorusu alır.
_IPTAL_SOZU = re.compile(r"(?:(?:bu |o )?(?:talebi|talep|plani|siparisi|isi) )?(?:iptal(?: e[td]\w*| olsun)?"
                         r"|vazgec\w*)(?: lutfen| ltf)?$")
_IPTAL_OLUMSUZ = re.compile(r"\b(?:e[td]|vazgec)\w*?m[ei](?:y|z|s|d|$|\s)")    # "iptal etmeyin", "etme", "edilmesin", "vazgeçmedim"


def _iptal_sozu(metin: str | None) -> bool:
    """Mesaj yalnız açık iptal sözü mü ("iptal", "iptal edin", "talebi iptal et", "vazgeçtik")? Olumsuz ve soru biçimi değil."""
    q = _sozcuk_norm(metin or "")
    return bool(_IPTAL_SOZU.match(q)) and not _IPTAL_OLUMSUZ.search(q)


def _iptal_olumsuz_sozu(metin: str | None) -> bool:
    """Mesaj yalnız iptal sözünün olumsuz biçimi mi ("iptal etmeyin", "iptal etme", "vazgeçmedim")? Açık planı kapatmaz."""
    q = _sozcuk_norm(metin or "")
    return bool(_IPTAL_SOZU.match(q)) and bool(_IPTAL_OLUMSUZ.search(q))


_BASKA_EV_SOZU = " Başka ev görmek için \"başka ev\" yazın."
_NEYI_DEGISTIRELIM_PREFABRIK = "Neyi değiştirelim? Odayı ve pencere ölçüsünü yazın (örn. \"mutfak penceresi 120x120 olsun\")."


def _neyi_degistirelim(k: Konusma, katalog: Katalog) -> str:
    """"Revize et" cevabı: yalnız otomatik yapılabilen değişiklikler örnek gösterilir (pano 210; kapı, veranda, oda yerleşimi yok)."""
    ie = k.d.get("son_is_emri") or {}
    if str((k.d.get("taslak") or {}).get("katalog_kodu") or "").startswith(YENI_ONEK):
        return _NEYI_DEGISTIRELIM_YENI
    if (ie.get("yapi") or {}).get("sistem") == "celik":
        return _celik_neyi(k, katalog)                # İE-20 PR-10: yalnız bu planda yapılabilen örnekler
    return _NEYI_DEGISTIRELIM_PREFABRIK


def _olculer_metin(metin: str | None) -> list[str]:
    return [f"{a}x{b}" for a, b in re.findall(r"(\d{2,3})\s*[xX×*]\s*(\d{2,3})", metin or "")]


# BK-29 tur 4 (pano 201, canlı B4): LLM şeması pencere ölçüsünü listeden seçer (`sema.Pencere.olcu`); listede olmayan ölçü ("120x150") null
# döner ya da listedeki bir ölçüye kayar, bot ölçüyü yeniden sorar, "120x150" cevabını da almaz. Kayıtta olmayan ölçü kurulur (İE-27
# madde 11; Lokman 3 Kasım 09:52 "hangisi geldiyse onu uygula"): yeni ölçüyü kod bayinin sözünden okur (K18).
_YENI_OLCU_FIILI = re.compile(r"(olsun|olacak|olmali\w*|yap\w*|cevir\w*|degis\w*|buyut\w*|kucult\w*|ile|istiyor\w*|isteriz|lazim|gerek\w*)$")
_OLCU_EKI = {"lik", "luk", "e", "a", "ye", "ya", "olarak", "cm"}


def _pencere_olcusu_mu(o: str) -> bool:
    en, yuk = (int(x) for x in o.split("x"))
    return varyant.PENCERE_EN[0] <= en <= varyant.PENCERE_EN[1] and varyant.PENCERE_YUK[0] <= yuk <= varyant.PENCERE_YUK[1]


def _sozdeki_yeni_olcu(metin: str | None) -> str | None:
    """Sözdeki yeni pencere ölçüsü: ardından değiştirme sözü gelen ölçü ("120x150 olsun", "120x150'ye çevir", "120x150 yapın"); böyle
    ölçü yoksa sözdeki tek ölçü. Eski ölçü sayılmaz: "pencere", "yerine" ya da "olan"dan önceki ölçü ("120x100 pencere", "120x100 olan").
    Birden çok aday kalırsa okunmaz (soru gelir; K21). Pencere ölçüsü aralığı dışındaki sayı ("700x400" dış ölçü) ölçü sayılmaz."""
    q = CO.norm(re.sub(r"(\d{2,3})\s*[xX×*]\s*(\d{2,3})", r" \1x\2 ", metin or ""))
    toks = q.split()
    yeni, eski, hepsi = set(), set(), set()
    for i, t in enumerate(toks):
        if not re.fullmatch(r"\d{2,3}x\d{2,3}", t) or not _pencere_olcusu_mu(t):
            continue
        hepsi.add(t)
        j = i + 1
        while j < len(toks) and toks[j] in _OLCU_EKI:
            j += 1
        sonraki = toks[j] if j < len(toks) else ""
        if sonraki in ("yerine", "olan", "olani", "olanin") or sonraki.startswith("pencere"):
            eski.add(t)
        elif _YENI_OLCU_FIILI.match(sonraki):
            yeni.add(t)
    kalan = hepsi - eski
    if yeni:                                          # "120x150 ve 120x180 olsun": sınıflanmayan ölçü varken okunmaz
        return yeni.pop() if len(yeni) == 1 and kalan == yeni else None
    return kalan.pop() if len(kalan) == 1 else None


_OLCU_CEVABI_DOLGU = {"lik", "luk", "olsun", "olacak", "olmali", "olsa", "yap", "yapin", "yapiniz", "yapalim", "yapar", "misiniz", "cm",
                      "lutfen", "olarak", "ebatinda", "olcusunde", "olcude", "tamam", "evet", "e", "a", "ye", "ya"}


def _yalniz_olcu(metin: str | None) -> str | None:
    """Ölçü sorusunun cevabı yalnız bir pencere ölçüsüyse ("120x150", "120 x 150 olsun", "120x150'lik yapın lütfen") o ölçü; değilse None."""
    q = CO.norm(re.sub(r"(\d{2,3})\s*[xX×*]\s*(\d{2,3})", r" \1x\2 ", metin or "")).split()
    olcu = [t for t in q if re.fullmatch(r"\d{2,3}x\d{2,3}", t)]
    if len(olcu) != 1 or not _pencere_olcusu_mu(olcu[0]) or any(t not in _OLCU_CEVABI_DOLGU for t in q if t != olcu[0]):
        return None
    return olcu[0]


def _odanin_yeni_olcusu(soz: str | None, ie: dict, mahal: str | None) -> str | None:
    """Pencere satırının yeni ölçüsü bayinin sözünden; söz birden çok odayı anıyorsa yalnız bu odanın parçası okunur ("Yatak odası 1
    penceresi 120x150, salon 160x180 olsun" → yatak odası 1 için 120x150). Oda tek bir odayla eşleşmiyorsa bütün söz."""
    odalar = [m["ad"] for m in ie.get("mahaller") or []]
    eslesen = (_mahal_eslestir(ie, mahal) or _oda_esi(odalar, mahal)) if mahal else []
    if len(eslesen) != 1:
        return _sozdeki_yeni_olcu(soz)
    oda, oteki = eslesen[0], [o for o in odalar if o != eslesen[0]]
    parcalar = [x for x in re.split(r"[;,.!?\n]+", soz or "") if x.strip()]
    ilgili = [_oda_parcasi(x, oda, oteki) for x in parcalar if _odayi_aniyor(x, oda)] \
        or [x for x in parcalar if not any(_odayi_aniyor(x, o) for o in oteki)]
    adaylar = {o for x in ilgili for o in [_sozdeki_yeni_olcu(x)] if o}
    return adaylar.pop() if len(adaylar) == 1 else None


def _duvarlar_metin(metin: str | None) -> set[str]:
    """Bayinin sözündeki duvar: "sol", "soldaki", "sağ duvarındaki", "ön cephedeki", "arkadaki" (İş Emri: sol, sag, on, arka)."""
    q = " " + _sozcuk_norm(metin or "") + " "
    out = {d for d, rx in _DUVAR_SOZ.items() if rx.search(q)}
    if _ON_HAM.search((metin or "").lower()):
        out.add("on")
    return out


def _oda_pencereleri(ie: dict, mahal: str) -> list[dict]:
    return [a for a in ie.get("acikliklar", []) if a["tur"] == "pencere" and a.get("mahal") == mahal]


def _pencere_gruplari(ie: dict, mahal: str) -> list[dict]:
    """Odanın pencereleri, bayinin ayırt edebildiği gibi: aynı ölçü ve aynı duvardakiler tek seçenek. sira: odadaki pencere sırası (0'dan)."""
    gruplar: list[dict] = []
    for i, a in enumerate(_oda_pencereleri(ie, mahal)):
        g = next((g for g in gruplar if (g["olcu"], g["duvar"]) == (a.get("olcu"), a.get("duvar"))), None)
        if g is None:
            gruplar.append({"olcu": a.get("olcu"), "duvar": a.get("duvar"), "sira": [i]})
        else:
            g["sira"].append(i)
    return gruplar


def _grup_adi(g: dict, kisa: bool = False) -> str:
    d, n = _DUVAR_ADI.get(g.get("duvar") or "", ""), len(g.get("sira") or [])
    if kisa:                                          # düğme başlığı (en çok 20 karakter): "120x100 sol", "120x120 arka (2)"
        return (f"{g['olcu']} {d}".strip() + (f" ({n})" if n > 1 else ""))[:20]
    return str(g["olcu"]) + (f", {d} duvar" if d else "") + (f" ({n} pencere)" if n > 1 else "")


def _onceki_olcuyle(g: dict, onceki: dict | None, ie0: dict, oda: str, sira: list[int], yeni: str) -> dict:
    """Değişiklik notundaki pencere adı, bayinin önceki planda gördüğü ölçüyle (BK-29 tur 4, canlı gözlem 4: r02'de 120x120 olan sol
    pencere r03'ün notunda "120x100 sol" anılıyordu). Pencere önceki planda zaten yeni ölçüdeyse (önceki revizyonun değişikliği sürer)
    ya da önceki plan bu odada başka sayıda pencere taşıyorsa şablondaki ölçü kalır. Sıra şablonla aynıdır (`varyant.pencere_degistir`
    pencereyi yerinde değiştirir)."""
    p0, p1 = _oda_pencereleri(ie0, oda), _oda_pencereleri(onceki or {"acikliklar": []}, oda)
    if len(p1) != len(p0):
        return g
    olculer = {p1[i].get("olcu") for i in set(g["sira"]) & set(sira) if i < len(p1)}
    if len(olculer) == 1 and None not in olculer and yeni not in olculer:
        return {**g, "olcu": olculer.pop()}
    return g


# çoğul söz: aynı ölçü ve duvardaki pencerelerin hepsi. Tekil kısıt ("biri", "sadece", "diğer pencereler kalsın") varsa çoğul değildir
# (hakem ikinci tur 1: "arka pencerelerinden biri" ikisini birden değiştiriyordu)
_COGUL = re.compile(r"\b(pencereler|pencereleri|pencerelerin|pencerelerini|pencerelerinin|ikisi de|ikiside|ikisini de|her ikisi\w*|"
                    r"hepsi|hepsini|tumu|tumunu|butun pencere\w*|tum pencere\w*)\b")
# "İkisini de … yapalım mı?" sorusuna "yalnız biri" anlamı taşıyan cevap (yönlendirilir); "diğer her şey kalsın", "tek kanat" değil
_BIRI = re.compile(r"\b(biri|birini|birisi|birisini|bir tane\w*|1 tane\w*|tek tane\w*|tekini|sadece bir\w*|yalniz bir\w*|yalnizca bir\w*|"
                   r"sadece 1|yalniz 1|ilki\w*|ilkini|birinci\w*|ikinci\w*|sonuncu\w*|soldaki\w*|sagdaki\w*)\b")
_TEKIL = re.compile(r"\b(biri|birini|birinin|birisi|birisini|tek|tekini|sadece|yalniz|yalnizca|diger\w*|kalsin|haric|\w+den biri)\b")


def _govde(w: str) -> str:
    """Oda adı sözcüğünün eksiz gövdesi: "mutfak" → "mutfa" ("mutfağın"), "yatak" → "yata" ("yatağın"); sayı olduğu gibi."""
    return w[:-1] if len(w) > 3 and not w.isdigit() and w[-1] in "kptc" else w


def _acik_ad(ad) -> str:
    """Plandaki kısa oda adı açık yazılır: "Y.ODASI 2" → "YATAK ODASI 2", "EBV BANYO" → "EBEVEYN BANYO" (50'den çok evin adı kısa)."""
    s = re.sub(r"\bY\s*\.\s*ODA", "YATAK ODA", str(ad or ""))
    return re.sub(r"\bE\s*\.\s*(?=YATAK|BANYO)", "EBEVEYN ", re.sub(r"\bEBV\b\.?", "EBEVEYN", s))


def _odayi_aniyor(parca: str, mahal: str) -> bool:
    """Cümle bu odayı anıyor mu (eklerle: "mutfağın", "salonun", "yatak odası 1'in")? "SALON+MUTFAK" parçalarından biri yeter; öteki
    adlarda bütün sözcükler (numara dahil) geçmeli."""
    soz, mahal = CO.norm(parca).split(), _acik_ad(mahal)
    if not soz:
        return False
    adlar = [CO.norm(x).split() for x in str(mahal).split("+")] if "+" in str(mahal) else [CO.norm(mahal).split()]
    for ad in adlar:
        if ad and all(any((t == w) if w.isdigit() else t.startswith(_govde(w)) for t in soz) for w in ad):
            return True
    return False


def _oda_parcasi(parca: str, mahal: str, oteki: list[str]) -> str:
    """Cümle birden çok odayı anıyorsa bu odanın kendi parçası: odanın adından öteki bir odanın adına kadar ("Salonun ön penceresi ile
    mutfak penceresi 120x180 olsun" → mutfak için "mutfak penceresi 120x180 olsun"). Duvar ve eski ölçü odanın adından sonra yazılır
    ("mutfağın sol penceresi"); adından önce yazılan söz okunmaz, soru gelir (güvenli yön)."""
    if not any(_odayi_aniyor(parca, o) for o in oteki):
        return parca
    toks = parca.split()

    def basi(ad: str) -> set[int]:
        out = set()
        for parca_ad in _acik_ad(ad).split("+"):
            w = CO.norm(parca_ad).split()
            if w:
                out |= {i for i, t in enumerate(toks) if any(x.startswith(_govde(w[0])) for x in CO.norm(t).split())}
        return out

    bu = sorted(basi(mahal))
    if not bu:
        return parca
    obur = sorted(set().union(*(basi(o) for o in oteki)) - set(bu))
    son = next((i for i in obur if i > bu[0]), len(toks))
    if son < len(toks):
        # öteki odanın adından önceki sıfat ("ile öndeki salon", "ve ön cephedeki salon") o odanındır: parça bağlaçta biter
        # (hakem üçüncü tur 2); bağlaç yoksa iki odanın sözü ayrılamaz, yalnız oda adı kalır (duvar okunmaz, soru gelir)
        # öteki odaya en yakın bağlaç: odanın kendi içindeki "sol ve ön pencereleri" bölünmez (hakem dördüncü tur)
        baglac = next((i for i in range(son - 1, bu[0], -1) if CO.norm(toks[i]) in ("ile", "ve", "veya", "ya", "yada")), None)
        son = baglac if baglac is not None else bu[0] + 1
    return " ".join(toks[bu[0]:son])


def _sozle_daralt(metin: str | None, yeni: str | None, gruplar: list[dict], mahal: str = "", odalar: list[str] | None = None) \
        -> tuple[list[int], bool]:
    """Bayinin sözünde pencereyi ayıran eski ölçü ve duvar (K18): "Mutfağın sol duvarındaki 120x100 pencere 120x120 olsun",
    "salonun sol penceresi 120x180 olsun". Okunan cümleler (hakem 3: başka odanın cümlesi okunmaz): yeni ölçünün geçtiği ve bu odayı anan
    cümle; yoksa yeni ölçünün geçtiği ve hiçbir odayı anmayan cümle; yoksa bu odayı anan cümle. Döner: (kalan grupların sırası, çoğul söz
    var mı: "pencereleri", "ikisi de"). Söylenen ölçü ya da duvar odada yoksa o ipucu daraltmaz (soru gelir)."""
    parcalar = [x for x in re.split(r"[;,.!?\n]+", metin or "") if x.strip()]
    oteki = [o for o in odalar or [] if o != mahal]
    olculu = [x for x in parcalar if yeni and yeni in _olculer_metin(x)]
    ilgili = [x for x in olculu if _odayi_aniyor(x, mahal)] \
        or [x for x in olculu if not any(_odayi_aniyor(x, o) for o in oteki)] \
        or [x for x in parcalar if _odayi_aniyor(x, mahal)]
    ilgili = [_oda_parcasi(x, mahal, oteki) for x in ilgili]       # hakem ikinci tur 3: cümlede öteki odanın sözü okunmaz
    eski = {o for x in ilgili for o in _olculer_metin(x)} - ({yeni} if yeni else set())
    duvarlar: set[str] = set()
    for x in ilgili:
        duvarlar |= _duvarlar_metin(x)
    kalan = list(range(len(gruplar)))
    if eski:
        kalan = [i for i in kalan if gruplar[i]["olcu"] in eski] or kalan
    if duvarlar:
        kalan = [i for i in kalan if gruplar[i]["duvar"] in duvarlar] or kalan
    q = [" " + CO.norm(x) + " " for x in ilgili]
    return kalan, any(_COGUL.search(x) for x in q) and not any(_TEKIL.search(x) for x in q)


def _secilenleri_ayir(satirlar: list[dict]) -> list[dict]:
    """Aynı odada seçilmiş pencere satırları örtüşmez: bir pencere en son hangi satırla değiştiyse o satırda kalır, eski satırdan çıkar;
    penceresi kalmayan eski satır düşer (hakem 2: r03 "ikisi de" [0, 1], r04 ön [1]; sonraki revizyonda ön pencere r03'ün ölçüsüne
    dönüyordu). Sıra korunur; seçilmemiş satırlar olduğu gibi."""
    alinan: dict[str, set[int]] = {}
    out: list[dict] = []
    for r in reversed(satirlar):
        if r.get("pencere_sira") is None:
            out.append(r); continue
        oda = varyant._norm(r.get("mahal") or "")
        kalan = [i for i in r["pencere_sira"] if i not in alinan.setdefault(oda, set())]
        if not kalan:
            continue
        alinan[oda] |= set(kalan)
        out.append({**r, "pencere_sira": kalan} if kalan != list(r["pencere_sira"]) else r)
    return list(reversed(out))


def _pencere_secimi(k: Konusma, ie: dict, mahal: str, p0: dict) -> list[int] | Karar:
    """Birden çok pencereli odada değişecek pencere: bayinin sözü ayırıyorsa o, ayırmıyorsa "Hangi pencere?" (her pencereye bir düğme;
    3'ten çoksa liste). Aynı ölçü ve aynı duvardaki pencereler bayi için ayırt edilemez, birlikte değişir. Döner: odadaki pencere sırası."""
    gruplar = _pencere_gruplari(ie, mahal)
    kalan, cogul = _sozle_daralt(p0.get("soz") or k.d.get("son_metin"), p0.get("olcu"), gruplar, mahal,
                                 [m["ad"] for m in ie.get("mahaller") or []])
    if kalan and (cogul or (len(kalan) == 1 and len(gruplar[kalan[0]]["sira"]) == 1)):
        # tek pencere ya da çoğul söz ("mutfak pencereleri", "sol ve ön pencereleri", "arka pencereleri"): sözün kapsadığı hepsi
        k.not_dus("kural", f"BK-29: {mahal} penceresi bayinin sözünden seçildi ({'; '.join(_grup_adi(gruplar[i]) for i in kalan)})")
        return sorted(i for j in kalan for i in gruplar[j]["sira"])
    # İE-50 (canlı, 27 Aralık 2026 01:07): "120x120 yapalım" sorusu zaten 120x120 olan pencereleri de seçenek yazıyordu. Onlar seçenek değildir;
    # geriye tek pencere kalırsa o değişir. Bu odanın bir penceresi bu ölçüye daha önce çevrildiyse söz o pencere için de olabilir: sorulur.
    farkli = [i for i in kalan if gruplar[i]["olcu"] != p0.get("olcu")]
    if getattr(k, "istek_notu", False) and farkli and len(farkli) < len(kalan):
        once = any(r is not p0 and r.get("pencere_sira") and r.get("olcu") == p0.get("olcu") and varyant._norm(r.get("mahal") or "") == varyant._norm(mahal)
                   for r in k.d["taslak"].get("pencereler") or [])
        kalan = kalan if once else farkli
        if len(kalan) == 1 and len(gruplar[kalan[0]]["sira"]) == 1 and not once:
            k.not_dus("kural", f"{mahal}: öteki pencereler zaten {p0['olcu']}; değişen {_grup_adi(gruplar[kalan[0]])}")
            return list(gruplar[kalan[0]]["sira"])
    n = len(_oda_pencereleri(ie, mahal))
    if len(kalan) == 1:
        # hakem 5: aynı ölçü ve aynı duvardaki pencereleri bayi ayırt edemez; tekil sözle hepsi sessizce değişmez, sorulur
        g = gruplar[kalan[0]]
        m = len(g["sira"])
        yer = f"{_DUVAR_ADI[g['duvar']]} duvarında" if g.get("duvar") in _DUVAR_ADI else "aynı duvarda"
        hepsi = "İkisini de" if m == 2 else "Hepsini"
        secenekler = [g]
        metin = f"{mahal} odasının {yer} {m} adet {g['olcu']} pencere var. {hepsi} {p0['olcu']} yapalım mı?"
        butonlar = [{"id": "q:pencere_secim:1", "baslik": "İkisi de" if m == 2 else "Hepsi"},
                    {"id": "q:pencere_secim:0", "baslik": "Hiçbiri"}]
    else:
        secenekler = [gruplar[i] for i in kalan][:10]
        liste = "; ".join(f"{i}) {_grup_adi(g)}" for i, g in enumerate(secenekler, 1))
        metin = f"{mahal} odasında {n} pencere var. Hangisini {p0['olcu']} yapalım? {liste}."
        butonlar = [{"id": f"q:pencere_secim:{i}", "baslik": _grup_adi(g, kisa=True)} for i, g in enumerate(secenekler, 1)]
    k.d["pencere_secim"] = {"mahal": mahal, "olcu": p0["olcu"], "soz": p0.get("soz") or k.d.get("son_metin"),
                            "satir": list(_pencere_anahtari(p0)), "secenekler": secenekler,
                            "metin": metin, "butonlar": butonlar}
    return _soru(k, "pencere_secim", metin, butonlar)


# tek seçenekli onay sorusunun cevabı yalnız bu sözcüklerden oluşursa onaydır; "evet sadece biri", "olur mu", "tamam ama birini" değildir
# (hakem ikinci tur 2): soru yinelenir
_ONAY_OLUMLU = {"evet", "olur", "tamam", "ok", "ikisi", "ikiside", "ikisini", "ikisinide", "hepsi", "hepsini", "tumu", "tumunu", "yapalim", "yapin",
                "degistir", "degistirin", "degistirelim"}
_ONAY_SOZ = _ONAY_OLUMLU | {"de", "da", "her", "olsun", "lutfen", "evet,", "aynen"}


def _pencere_secim_cevabi(metin: str | None, secenekler: list[dict]) -> list[int] | str | None:
    """"Hangi pencere?" sorusunun cevabı: numara ("1", "ikinci", "1 ve 2"), "ikisi de"/"hepsi", "hiçbiri", eski ölçü ("120x100") ya da
    duvar ("soldaki"). Döner: seçeneklerin sırası (0'dan), "hicbiri" ya da None (cevap değil)."""
    if not metin or not secenekler:
        return None
    c = CO.okuma_cevabi(metin, {"tur": "secim", "adaylar": secenekler})
    soz = CO.norm(metin).split()
    if len(secenekler) == 1:
        # "İkisini de … yapalım mı?": düğme ("1", "hiçbiri"), olumsuz cevap ya da yalın onay ("evet", "ikisi de", "olur"). Sayı
        # ayrıştırması yok: "bir tane", "ilki" tek pencere ister, onay değildir (hakem üçüncü tur 1)
        if c is not None and c.get("hicbiri"):
            return "hicbiri"
        if soz == ["1"] or (soz and set(soz) <= _ONAY_SOZ and set(soz) & _ONAY_OLUMLU):
            return [0]
        return None
    sayi = re.search(r"\b(?:(uc)u|(dord)u|(bes)i|(alti)si|([3-9]) ?[iu]?(?:si)?)(?:n[iu]|n[iu]n)? de\b", " ".join(soz))      # "dördünü de dedim ya" (canlı, 27 Aralık 2026 04:16)
    if sayi and len(soz) <= 6 and not _olculer_metin(metin):
        n = int(sayi.group(5)) if sayi.group(5) else {"uc": 3, "dord": 4, "bes": 5, "alti": 6}[next(x for x in sayi.groups()[:4] if x)]
        if n in (len(secenekler), sum(int(g.get("adet") or len(g.get("sira") or []) or 1) for g in secenekler)):
            return list(range(len(secenekler)))
    if c is not None and (c.get("hicbiri") or c.get("secimler")):
        return "hicbiri" if c.get("hicbiri") else list(c["secimler"])
    if len(metin.split()) > 6:
        return None
    boy = re.fullmatch(r"(?:(?:o|su|yani|abi|hocam|iste|en) )*(buyu[kg]|kucu[kg]|genis|dar|uzun)\w*(?: (?:olan\w*|pencere\w*|cam\w*))?(?: (?:olsun|iste|lutfen|yapalim|yap))*", " ".join(soz))
    if boy and all(re.fullmatch(r"\d+x\d+", str(g.get("olcu"))) for g in secenekler):      # "büyük olanı" (İE-50; 27 Aralık 2026)
        alan = [math.prod(map(int, str(g["olcu"]).split("x"))) for g in secenekler]
        hedef = min(alan) if boy.group(1) in ("kucuk", "kucug", "dar") else max(alan)
        return [alan.index(hedef)] if alan.count(hedef) == 1 else None
    olc = _olculer_metin(metin)
    if olc and not set(olc) <= {g["olcu"] for g in secenekler}:
        return None                                   # yeni ölçü taşıyan cevap yeni istektir
    duvarlar = _duvarlar_metin(metin)
    if not olc and not duvarlar:
        return None
    kalan = [i for i, g in enumerate(secenekler) if (not olc or g["olcu"] in olc) and (not duvarlar or g["duvar"] in duvarlar)]
    return kalan if len(kalan) == 1 else None


def _secim_cumlesi(ps: dict, metin: str | None) -> list[int] | None:
    """"Hangisini 200x120 yapalım?" sorusuna cümleyle cevap: "onu boşver, salonun önündekini 200x120 yap" (canlı, 27 Aralık 2026 06:00: aynı soru
    dönüyordu). Sorulan yeni ölçüyü ve tek bir duvarı anan parça o duvarın penceresini seçer; başka ölçü anılıyorsa None (yeni istektir)."""
    olculer, sec = set(_olculer_metin(metin)), ps.get("secenekler") or []
    if olculer != {ps.get("olcu")} or len(sec) < 2:
        return None
    for h in re.split(r"[,;.!\n]+", metin or ""):
        yon = _duvarlar_metin(h) if _olculer_metin(h) else set()
        kalan = [i for i, g in enumerate(sec) if g.get("duvar") in yon]
        if len(yon) == 1 and len(kalan) == 1:
            return kalan
    if len(CO.norm(metin).split()) <= 7:                         # "200x120 dedim ya, sağ taraftaki" (canlı, 27 Aralık 2026 07:17): ölçü ile duvar ayrı parçada
        kalan = [i for i, g in enumerate(sec) if g.get("duvar") in _duvarlar_metin(metin)]
        return kalan if len(kalan) == 1 else None
    return None


PENCERE_SORULARI = ("pencere_secim", "pencere_mahal", "pencere_islem", "pencere_olcu")


def _ayni_pencere_istegi(r: dict, secilen: dict, ps: dict) -> bool:
    """LLM bir sözü iki satır yazabilir ("salon penceresi 280x210" → SALON ve SALON VE MUTFAK; canlı, 27 Aralık 2026 00:00). İkinci satır:
    ölçüsü aynı ya da henüz okunmamış, penceresi seçilmemiş, sorulan odanın adını taşıyor ve bayinin sözü o adı ayrıca anmıyor."""
    if r.get("pencere_sira") is not None or r.get("islem") == "ekle" or r.get("olcu") not in (None, secilen.get("olcu")):
        return False
    ad, oda = (set(CO.norm(x or "").split()) - {"ve"} for x in (r.get("mahal"), ps.get("mahal")))
    if not ad or not ad <= oda:
        return False
    ayri = ad - set(CO.norm(secilen.get("mahal") or "").split())
    soz = CO.norm(ps.get("soz") or "").split()
    return not (ayri and all(any(w.startswith(_govde(a)) for w in soz) for a in ayri))


def _tam_talep(t: Talep) -> bool:
    """Mesaj tek başına yeni bir ev talebi mi: oda programı ile m² ya da dış ölçü birlikte."""
    return bool(t.oda_programi and (t.alan_m2 is not None or (t.dis_olcu is not None and (t.dis_olcu.en_m or t.dis_olcu.boy_m))))


def _oda_sorusu(k: Konusma, ie: dict, soru: str, hedef: dict, eslesen: list[str] | None = None, istenen: str | None = None) -> Karar:
    """"Hangi odanın penceresi?" sorusu; seçenekler pencereli odalar (bayinin sözü birkaç odaya uyuyorsa yalnız onlar), her odaya bir
    düğme (3'ten çoksa liste; q:pencere_mahal:<n>). hedef: cevabın yazılacağı bekleyen istek (varyant ya da pencere satırı)."""
    odalar = [m["ad"] for m in ie["mahaller"] if any(a.get("mahal") == m["ad"] for a in ie["acikliklar"] if a["tur"] == "pencere")]
    if eslesen and len(eslesen) > 1:
        odalar = [o for o in odalar if o in eslesen] or odalar
    # İE-50 (canlı, 27 Aralık 2026 01:04): "mutfak penceresi" istendi, planda ayrı mutfak yok; bayi sorunun nedenini görmüyordu
    yok = f"Bu planda ayrı {SC._kucuk(istenen)} yok. " if istenen and not eslesen and len(istenen) <= 30 else ""
    metin = f"{yok}{soru} Seçenekler: {', '.join(odalar)}."
    butonlar = [{"id": f"q:pencere_mahal:{i}", "baslik": ad[:20]} for i, ad in enumerate(odalar[:10], 1)]
    if getattr(k, "istek_notu", False) and not (eslesen and len(eslesen) > 1) and not yok and 2 <= len(odalar) <= 9:      # "pencereler 120x140 olsun": bütün odalar da seçilebilir
        butonlar.append({"id": f"q:pencere_mahal:{len(odalar) + 1}", "baslik": "Hepsi"})
        metin = metin[:-1] + ", hepsi."
    k.d["pencere_mahal_sorusu"] = {"odalar": odalar[:10], "hedef": hedef, "metin": metin, "butonlar": butonlar, **({"istenen": istenen} if yok else {})}
    return _soru(k, "pencere_mahal", metin, butonlar)


def _oda_cevabi(metin: str | None, odalar: list[str]) -> str | None:
    """Oda sorusunun kısa cevabı: düğme ("seçenek 2") ya da oda adı ("Oda 1", "ODA 1", "salon"). Yalnız numara yazılırsa oda adındaki
    numarayla karışır ("2" → "ODA 2" mi ikinci seçenek mi?): cevap sayılmaz, soru yinelenir (K21)."""
    if not metin or not odalar or _olcu_bul(metin):
        return None
    if len(metin.split()) > 4:                        # "mutfak salonun içinde işte, salon" (canlı, 27 Aralık 2026 01:05): tek oda anan kısa cümle
        if len(metin.split()) > 8 or _olumsuz_ya_da_soru(metin):
            return None
        gecen = [o for o in odalar if varyant._norm(o) and varyant._norm(o) in varyant._norm(metin)]
        return gecen[0] if len(gecen) == 1 else None
    m = re.fullmatch(r"\s*se[cç]enek\s+(\d{1,2})\s*", metin, re.IGNORECASE)
    if m:
        i = int(m.group(1))
        return odalar[i - 1] if 1 <= i <= len(odalar) else None
    q = varyant._norm(metin)
    if not q or q.isdigit():
        return None
    tam = [o for o in odalar if varyant._norm(o) == q]
    if len(tam) == 1:
        return tam[0]
    icinde = [o for o in odalar if varyant._norm(o) and varyant._norm(o) in q]
    if icinde:
        en_uzun = max(len(varyant._norm(o)) for o in icinde)
        aday = [o for o in icinde if len(varyant._norm(o)) == en_uzun]
        return aday[0] if len(aday) == 1 else None
    kapsayan = [o for o in odalar if q in varyant._norm(o)] or _oda_esi(odalar, metin)
    return kapsayan[0] if len(kapsayan) == 1 else None


_HEPSI_SOZU = re.compile(r"^(?:evet )?(?:hepsi(?:ni|nin)?|tumu(?:nu)?|butun(?:u|unu| odalar\w*| pencereler\w*)|her(?:birini| odanin| yer\w*))(?: de| olsun| yap\w*| degis\w*)*$")


def _oda_cevaplari(metin: str | None, odalar: list[str]) -> list[str]:
    """"Hangi odanın penceresi?" sorusunun birden çok odalı cevabı: "hepsi", "salon ve yatak odası", iki seçenekte "ikisi de" (canlı, 27 Aralık
    2026 02:39: "hepsi" yazılınca aynı soru yineleniyordu). Her parça tek bir odaya uymuyorsa boş liste: soru yinelenir."""
    s = CO.norm(metin)
    if not s or _olcu_bul(metin or "") or _olumsuz_ya_da_soru(metin or ""):
        return []
    if _HEPSI_SOZU.search(s) or s == f"secenek {len(odalar) + 1}" or (len(odalar) == 2 and re.fullmatch(r"(?:evet )?(?:her )?ikisi(?:ni|nin)?(?: de| olsun| yap\w*)*", s)):
        return list(odalar)
    parcalar = [p for p in re.split(r"\s*(?:,|\+|&|\bve\b|\bile\b|\bbi de\b|\bbir de\b)\s*", (metin or "").strip(), flags=re.I) if p.strip()]
    adlar = [_oda_cevabi(p, odalar) for p in parcalar]
    return list(dict.fromkeys(adlar)) if len(parcalar) > 1 and all(adlar) else []


def _odalara_yaz(ts: dict, hedef: dict, adlar: list[str], hepsi: bool) -> bool:
    """Bekleyen pencere isteğini birden çok odaya yazar: ilk oda bekleyen satıra, ötekiler kopyasına. "hepsi" her odanın bütün pencereleridir."""
    liste = ts.get("varyantlar" if hedef.get("tur") == "varyant" else "pencereler") or []
    asil = next((x for x in liste if (x.get("tur") == "pencere_degistir" and (x.get("aciklama") or "") == (hedef.get("aciklama") or "")
                                      if hedef.get("tur") == "varyant" else list(_pencere_anahtari(x)) == hedef.get("anahtar") and x.get("pencere_sira") is None)), None)
    if asil is None:
        return False
    kopya = json.dumps(asil)
    for i, ad in enumerate(adlar):
        x = asil if i == 0 else json.loads(kopya)
        if hedef.get("tur") == "varyant":
            prm = x.get("parametreler") or {}
            olcu = prm.get("yeni") or prm.get("olcu") or prm.get("yeni_olcu") or _olcu_bul(x.get("aciklama") or "")
            x["parametreler"] = {**prm, "mahal": ad, **({"soz": f"bütün pencereler {olcu} olsun"} if hepsi and olcu else {})}
        else:
            x["mahal"] = ad
            if hepsi and x.get("olcu"):
                x["soz"] = f"bütün pencereler {x['olcu']} olsun"
        if i:
            liste.append(x)
    return True


def _pencere_odasi_yaz(ts: dict, hedef: dict, ad: str) -> bool:
    """Oda sorusunun cevabını bekleyen isteğe yazar (pencere varyantının odası ya da pencere satırının odası)."""
    if hedef.get("tur") == "varyant":
        for v in ts.get("varyantlar") or []:
            if v.get("tur") == "pencere_degistir" and (v.get("aciklama") or "") == (hedef.get("aciklama") or ""):
                v["parametreler"] = {**(v.get("parametreler") or {}), "mahal": ad}
                return True
    elif hedef.get("tur") == "satir":
        for p in ts.get("pencereler") or []:
            if list(_pencere_anahtari(p)) == hedef.get("anahtar") and p.get("pencere_sira") is None:
                p["mahal"] = ad
                return True
    return False


_PENCERE_SOZU = re.compile(r"\b(pencere\w*|cam|cami|camin\w*|camlar\w*|vasistas\w*)\b")   # "çamaşır" değil


def _pencere_kopyalarini_dusur(k: Konusma, olculer: set[str] | None = None) -> None:
    """"Hangi pencere?" sorusuna "hiçbiri" (BK-29 tur 4; tur 3 canlı gözlem 2): LLM pencere isteğini serbest istek ya da pafta alanı olarak
    da yazabiliyor ("Mutfak penceresi 120x120 olsun"). Planı üreten taslakta olmayan ve pencereyi anan bu kopyalar da düşer; kalınca plan
    "değişti" sayılıyor, aynı plan yeni revizyon numarasıyla çiziliyordu (revizyon hakkı harcanıyordu). Mesajın başka değişikliği kalır.
    Tur 5 (tur 4 canlı A18): "pencere" sözü olmayan kopya da pencereyi anar: cam, vasistas ya da reddedilen ölçü ("Salon: 120x180")."""
    ts, pt = k.d["taslak"], k.d.get("plan_taslagi")
    if not isinstance(pt, dict):
        return
    olculer = set(olculer or ())

    def pencereyi_anar(x: str) -> bool:
        return bool(_PENCERE_SOZU.search(CO.norm(x)) or olculer & set(_olculer_metin(x)))

    eski = pt.get("ozel_istekler") or []
    ts["ozel_istekler"] = [x for x in ts.get("ozel_istekler") or [] if x in eski or not pencereyi_anar(str(x))]
    eski_bo = pt.get("bina_ozellikleri") or {}
    ts["bina_ozellikleri"] = {a: b for a, b in (ts.get("bina_ozellikleri") or {}).items()
                              if eski_bo.get(a) == b or not pencereyi_anar(f"{a} {b}")}


def _bekleyen_olcuyu_yaz(ts: dict, olcu: str) -> bool:
    """Ölçü sorusunun cevabını ölçüsü olmayan bekleyen pencere isteğine yazar (pencere satırı ya da "pencere_degistir" varyantı)."""
    yazildi = False
    for p in ts.get("pencereler") or []:
        if not p.get("olcu") and p.get("pencere_sira") is None and p.get("islem") in (None, "degistir"):
            p["olcu"] = olcu; yazildi = True
    for v in ts.get("varyantlar") or []:
        prm = v.get("parametreler") or {}
        if v.get("tur") == "pencere_degistir" and not (prm.get("yeni") or prm.get("olcu") or prm.get("yeni_olcu") or _olcu_bul(v.get("aciklama") or "")):
            v["parametreler"] = {**prm, "yeni": olcu}; yazildi = True
    return yazildi


def _plan_ozu(ie: dict, yalniz_cizim: bool = False) -> str:
    """Planın bayinin gördüğü içeriği (numara, tarih, varsayım notları ve talep metni hariç): aynıysa plan değişmemiştir.
    `yalniz_cizim` (İE-50): yalnız talebe yazılan özellik ve not edilen istek yeni revizyon çizdirmez."""
    disi = ("is_emri_no", "revizyon", "talep", "kunye", "varsayimlar") + (("bina_ozellikleri", "ozel_istekler") if yalniz_cizim else ())
    o = {a: b for a, b in ie.items() if a not in disi}
    o["_musteri"] = (ie.get("talep") or {}).get("musteri_adi") or ""
    o["_sevk"] = (ie.get("kunye") or {}).get("sevk_adresi") or ""
    return json.dumps(o, sort_keys=True, ensure_ascii=False)


def _cati_disi_ozu(ie: dict) -> str:
    """İE-42: planın çatısı dışındaki içeriği (çatı ve çatının adını taşıyan referans model hariç): aynıysa yalnız çatı değişmiştir."""
    o = json.loads(json.dumps(ie))
    o.pop("cati", None)
    (o.get("yapi") or {}).pop("referans_model", None)
    return _plan_ozu(o)


ACIK_PLAN_ASAMALARI = ("onay_bekliyor", "revizyon", "topluyor", "onaylandi")


# ───────────────────────── WhatsApp bayi deneyimi tur 1 (28 Kasım 2026; canlı v2026.11.25, 15 muhtemel bayi talebi) ─────────────────────────
_TR_SADE = str.maketrans("ıİçÇğĞöÖşŞüÜâîû", "iiccggoossuuaiu")
# yalnız teşekkür ve veda: en az bir teşekkür ya da veda kökü, geri kalanı hitap ve dolgu. "tamam", "olur", "evet" yok (onay ya da cevap olabilir)
_TESEKKUR_KOKU = ("tesekkur", "tesekur", "tsk", "sagol", "saol", "eyvallah", "eyv", "eyw", "allaha emanet")
_TESEKKUR_SOZU = {"tesekkurler", "tesekkur", "tesekurler", "tesekkurlr", "ederim", "ederiz", "cok", "sagolun", "sagol", "saol",
                  "saolun", "sagolasin", "saolasin", "tsk", "tskler", "tsklr", "eyvallah", "eyv", "eyw", "kolay", "gelsin", "iyi", "calismalar",
                  "hayirli", "isler", "gorusuruz", "gorusmek", "uzere", "hocam", "hoca", "abi", "abim", "abla", "usta", "ustam", "bey", "hanim",
                  "kardesim", "reis", "efendim", "lokman", "size", "de", "da", "hepinize", "ilginiz", "icin", "yardiminiz", "emeginize",
                  "emeginiz", "ellerinize", "eline", "saglik", "rica", "allah", "razi", "olsun", "selametle", "simdilik", "hosca", "kalin"}
_TESEKKUR_KOK_SOZ = {"tesekkurler", "tesekkur", "tesekurler", "tesekkurlr", "sagolun", "sagol", "saol", "saolun", "sagolasin", "saolasin",
                     "tsk", "tskler", "tsklr", "eyvallah", "eyv", "eyw", "gorusuruz", "calismalar", "gelsin", "saglik", "razi"}


def _sade_sozler(metin: str | None) -> list[str]:
    s = str(metin or "").translate(_TR_SADE).lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).split()


def _yalniz_tesekkur(metin: str | None) -> bool:
    """Mesaj yalnız teşekkür ya da veda mı ("teşekkürler", "sağolun hocam", "kolay gelsin, iyi çalışmalar"; tur 1 S13). Sayı, kod, oda ya da
    başka söz varsa değil ("teşekkürler, 1 olsun" seçimdir). "kolay gelsin" tek başına selam da sayılabilir; ikisinde de istek yok."""
    ws = _sade_sozler(metin)
    return bool(ws) and len(ws) <= 8 and all(w in _TESEKKUR_SOZU for w in ws) and any(w in _TESEKKUR_KOK_SOZ for w in ws)


def _fiyat_sorusu(metin: str | None) -> bool:
    """Bayinin sözünde fiyat sorusu var mı ("ne kadar", "kaça", "fiyatı", "kaç para"; tur 1 S02)."""
    ws = _sade_sozler(metin)
    s = " ".join(ws)
    return any(_soru_konusu(w) for w in ws) or bool(re.search(r"\bne kadar\b|\bkaca\b(?! kac)|\bkac (?:para|lira|tl)\b|\bkac olur\b", s))


def _mesajda_talep_bilgisi(t: Talep, metin: str | None) -> bool:
    """LLM'in okuduğu ölçü, m² ya da oda programı bayinin bu mesajında yazılı mı (K18; bağlamdan yinelenen değer sayılmaz)."""
    s = " ".join(_sade_sozler(metin))
    op = re.fullmatch(r"(\d+)\+(\d+)", str(t.oda_programi or "").strip())
    if op and re.search(rf"\b{op.group(1)}\s*{op.group(2)}\b", s):
        return True
    sayilar = re.findall(r"\d+(?:[.,]\d+)?", str(metin or ""))
    if not sayilar:
        return False
    if t.alan_m2 and any(abs(float(x.replace(",", ".")) - float(t.alan_m2)) < 0.01 for x in sayilar):
        return True
    d = t.dis_olcu
    if d is not None:
        en, boy = getattr(d, "en_m", None), getattr(d, "boy_m", None)
        vals = [float(x.replace(",", ".")) for x in sayilar]
        return bool(en and boy and any(abs(v - en) < 0.01 for v in vals) and any(abs(v - boy) < 0.01 for v in vals))
    return False


# S10 (28 Kasım 2026): açık planda yalnız "tamam" onay sayılıyordu (PA-03 r01 deneme onayı). Onay açık sözdür ("onaylıyorum", "onay",
# "Onayla" düğmesi); yalnız kabul ya da anlama sözünden kurulan mesaj onay değildir, bot planı düğmeyle sorar. "tamam onaylıyorum" onaydır.
# Yalnız `istek_notu` (canlı, 27 Aralık 2026 06:47): LLM'in "onay" dediği yazıda bu sözlerden biri yoksa onay kaydedilmez, düğmeyle sorulur.
_ACIK_ONAY = re.compile(r"\bonay\w*|\bevet\b|\bkabul\w*|\buygun\w*|\baynen\b")          # övgü ("beğendik") onay sayılmaz (Lokman, 7 Kasım 2026)
_ZAYIF_ONAY_SOZU = {"tamam", "tamamdir", "tmm", "tm", "ok", "okey", "okay", "peki", "olur", "anladim", "anlasildi", "anlastik",
                    "guzel", "super", "harika", "iyi", "hocam", "hoca", "abi", "abim", "abla", "usta", "bey", "hanim", "kardesim",
                    "reis", "efendim", "o", "zaman", "de", "da", "cok", "gayet", "olmus"}


def _zayif_onay(metin: str | None) -> bool:
    """Mesaj yalnız "tamam", "ok", "peki", "olur", "güzel" ve hitaptan mı kuruldu (onay kökü, "evet", seçim ya da istek yok)."""
    ws = _sade_sozler(metin)
    return bool(ws) and all(w in _ZAYIF_ONAY_SOZU for w in ws) and any(
        w in ("tamam", "tamamdir", "tmm", "tm", "ok", "okey", "okay", "peki", "olur", "anladim", "anlasildi", "anlastik", "guzel", "super",
              "harika", "olmus") for w in ws)


def _onay_sorusu(k: Konusma) -> Karar:
    """Onay bekleyen plan düğmeyle sorulur; onay kaydedilmez, plan ve aşama aynen."""
    ie = k.d.get("son_is_emri") or {}
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    k.not_dus("kural", "yalnız kabul sözü: onay sayılmadı, düğmeyle soruldu")
    karar = _bitir(k, Karar(eylem="cevapla", gerekce="onay soruldu",
                             mesaj=f"Planı ({no} r{rev:02d}) onaylıyor musunuz? Onaylamak için \"Onayla\" düğmesine basın ya da "
                                   "\"onaylıyorum\" yazın. Değişiklik için \"Revize et\" düğmesine basın."))
    karar.butonlar = [{"id": f"o:{no}:{rev}", "baslik": "Onayla"}, {"id": f"r:{no}:{rev}", "baslik": "Revize et"}]
    return karar


_MUSTERIYE_GONDER = re.compile(r"\bmusteri\w*\b(?:\s+\w+){0,2}\s+(?:gonder|ilet|yolla|paylas|at)\w*")
_SORU_EKI = re.compile(r"\b(?:mi|mu)(?:yim|yiz|sin|siniz|dir|yum|yuz)?\b|\bolur mu\b")


_KONTEYNER = re.compile(r"\b(?:konteyn[ae]r|container)\w*")
KONTEYNER_NOTU = "Konteyner ev planı çizmiyorum. Tek katlı prefabrik ya da çelik ev planı çizebilirim. "


def _ilk_mesaj_onu(d0: dict, karar: Karar, metin: str | None) -> Karar:
    """D-172 (bayi deneyimi tur 2; Lokman, kart 28 Kasım 2026 21:12:17 UTC "Altısı da olsun"). Açık plan ve açık set yokken gelen
    talebin cevabına: selamla başlayan mesaja selam ("Selamün aleyküm …" → "Aleyküm selam.", öteki selam → "Merhaba."; S01);
    konteyner isteğine Portman'ın çizdiği yapılar (S11). Yalnız selam olan mesajın cevabı bugünkü gibi (niyet selam)."""
    if not karar.mesaj or d0.get("son_is_emri") or (d0.get("secenek_seti") or {}).get("durum") == "acik":
        return karar
    on = ""
    b = _BASTAKI_SELAM.match(metin or "")
    if b and karar.gerekce not in ("selam", "teşekkür") and not karar.mesaj.startswith("Merhaba"):
        on = "Aleyküm selam. " if "aleyk" in _sozcuk_norm(b.group(0)) else "Merhaba. "
    if _KONTEYNER.search(_sozcuk_norm(metin or "")) and karar.eylem in ("sor", "cevapla", "secenek") \
            and not karar.mesaj.startswith("Konteyner"):
        on += KONTEYNER_NOTU
    if on:
        karar.mesaj = on + karar.mesaj
    return karar


PLAN_YENIDEN = "plan yeniden gönderildi"
_YENIDEN_GONDER = re.compile(r"\b(?:tekrar|yeniden|bir daha|birdaha)\b(?:\s+\w+){0,2}\s+(?:gonder|at|yolla|ilet)\w*"
                             r"|\b(?:gonder|at|yolla|ilet)\w*\s+(?:\w+\s+){0,1}(?:tekrar|yeniden|bir daha)\b")
_DOSYA_SORUNU = re.compile(r"\b(?:pdf|plan|plani|gorsel|gorseli|resim|resmi|dosya|dosyasi|dosyalar|cizim|cizimi)\w*\s+(?:\w+\s+){0,1}"
                           r"(?:acilmiyor|acilmadi|acamadim|acamiyorum|gelmedi|gelmiyor|inmiyor|inmedi|indiremedim|goremiyorum|gorunmuyor|"
                           r"gozukmuyor|yuklenmiyor|bozuk)\b")


def _plani_yeniden_gonder(k: Konusma) -> Karar:
    ie = k.d.get("son_is_emri") or {}
    etiket = f"{ie.get('is_emri_no')} r{int(ie.get('revizyon') or 1):02d}"
    return _bitir(k, Karar(eylem="cevapla", gerekce=PLAN_YENIDEN,
                            mesaj=f"Planınızı ({etiket}) yeniden gönderiyorum: plan görseli ve PDF aşağıda."))


def _plan_yeniden_istegi(metin: str | None) -> bool:
    """Tur 3 (S19, S20): bayi son planın dosyalarını yeniden istiyor ya da açamadığını söylüyor ("planı tekrar gönderir misin",
    "pdf açılmıyor", "plan gelmedi"). Ölçü taşıyan mesaj (değişiklik isteğidir), uzun mesaj ve olumsuz istek ("tekrar göndermeyin") değildir."""
    q = _sozcuk_norm(metin or "")
    if re.search(r"\d+\s*x\s*\d+|\b\d+\s*(?:cm|m|mt|m2|metre)\b", q) or re.search(r"\b(?:gonder|yolla|at|ilet)me(?:yin|yiniz|sin|)\b", q) or len(q.split()) > 12:
        return False
    return bool(_YENIDEN_GONDER.search(q) or _DOSYA_SORUNU.search(q))


def _musteriye_gonderme_sorusu(metin: str | None) -> bool:
    """D-172 (S09): bayi planı müşterisine gönderip gönderemeyeceğini soruyor mu ("bu planı müşteriye gönderebilir miyim",
    "müşteriye atayım mı", "müşteriyle paylaşabilir miyiz?"). Soru biçimi gerekir; "müşteriye gönderdim" bildirimdir."""
    q = _sozcuk_norm(metin or "")
    m = _MUSTERIYE_GONDER.search(q)
    return bool(m) and (bool(_SORU_EKI.search(q[m.start():])) or (metin or "").rstrip().endswith("?"))


def _plan_durumu_cevabi(k: Konusma) -> str:
    """BK-29 tur 6 (pano 212; kabul seti C7): fiyat, süre ya da teklif sorusuna cevap bayinin planını bilir. Onaylı plan: teklifi
    PortatifEv hazırlıyor (çelikte plan önce teknik kontrolde). Onay bekleyen plan: teklif onaydan sonra. Planı olmayan bayiye
    bugünkü genel cevap gider (boş dize)."""
    ie = k.d.get("son_is_emri") or {}
    no = ie.get("is_emri_no")
    if not no:
        return ""
    etiket = f"{no} r{int(ie.get('revizyon') or 1):02d}"
    celik = (ie.get("yapi") or {}).get("sistem") == "celik"
    if getattr(k, "adim_durumu", ""):                 # İE-50 (D-277): Standartlar formu ya da özet cevap bekliyor (kanal/standart_adimi.py yazar)
        return k.adim_durumu
    if k.d.get("asama") == "onaylandi":
        if celik:
            return (f"Onayladığınız plan ({etiket}) teknik kontrolde. Kontrol bitince teklifi PortatifEv hazırlar ve bu sohbete gönderir. "
                    "Fiyat ve teslim süresi teklifte yazar.")
        return (f"Onayladığınız plan ({etiket}) için teklifi PortatifEv hazırlıyor. Teklif bu sohbete gönderilir. "
                "Fiyat ve teslim süresi teklifte yazar.")
    if k.d.get("asama") == "onay_bekliyor" and k.d.get("cati_adimi"):        # İE-42: plan onaylandı, çatı bekleniyor
        return (f"Planınız ({etiket}) onaylandı; çatı seçiminizi bekliyor. "
                + ("Çatı seçilince plan teknik kontrole gider. " if celik else "Teklifi PortatifEv, çatı seçildikten sonra hazırlar. ")
                + "Fiyat ve teslim süresi teklifte yazar.")
    if k.d.get("asama") == "onay_bekliyor":
        return (f"Planınız ({etiket}) onayınızı bekliyor. Teklifi PortatifEv, planı onayladıktan sonra hazırlar. "
                "Fiyat ve teslim süresi teklifte yazar.")
    return ""


def _plan_dugmeleri(ie: dict) -> list[dict]:
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    return [{"id": f"o:{no}:{rev}", "baslik": "Onayla"}, {"id": f"r:{no}:{rev}", "baslik": "Revize et"}]


def _plani_acik_tut(k: Konusma, d0: dict, karar: Karar, cati_secimi: str | None = None) -> None:
    """BK-29 (pano 200; 13 Kasım 2026 WhatsApp denetimi): açık bir planın üstüne gelen istek geri çevrilince (yönlendirme) plan ölmez.
    Konuşma bu mesajdan önceki hâline döner (taslak, revizyon sayacı, plan); askıdaki soru, saklanan istek ve açık set kapanır, soru hakkı
    yenilenir. Plan onay bekliyorsa yine onay bekler (Onayla düğmesi ve "onaylıyorum" çalışır), onaylıysa onaylı kalır. Bayiye planın
    durduğu söylenir; Patron'a bildirim bugünkü gibi gider (eylem değişmez). Konuşma bu mesajda sıfırlandıysa (yeni talep, başka model)
    ya da plan zaten yoksa bugünkü yol: taslak kapanır. İE-42: onaydan sonraki çatı seti açıkken istek geri çevrildiyse set kapanır, plan
    onay bekler ("Onayla" seti yeniden getirir); aynı mesajda çatı seçildiyse (`cati_secimi`; hakem tur 1, bulgu 6) set açık kalır, bayiye
    seçimin kaydedilmediği yazılır ve setin düğmeleri yeniden gider (çatı seçimi sessizce düşmez)."""
    ie0 = d0.get("son_is_emri") or {}
    ie = k.d.get("son_is_emri") or {}
    no, rev = ie0.get("is_emri_no"), int(ie0.get("revizyon") or 1)
    if not no or d0.get("asama") not in ACIK_PLAN_ASAMALARI or (ie.get("is_emri_no"), ie.get("revizyon")) != (no, ie0.get("revizyon")):
        return
    gecmis = k.d.get("gecmis") or []
    k.d = json.loads(json.dumps(d0))
    k.d["gecmis"] = gecmis
    if isinstance(d0.get("plan_taslagi"), dict):
        k.d["taslak"] = json.loads(json.dumps(d0["plan_taslagi"]))   # askıdaki sorunun isteği (ör. odası sorulan pencere) taslakta kalmaz
    onayli = k.d.get("onaylanan") == [no, rev]
    st0 = k.d.get("secenek_seti") or {}
    cati_acik = bool(cati_secimi and k.d.get("cati_adimi") and st0.get("durum") == "acik" and st0.get("tur") == "cati_varyanti")
    if not cati_acik and k.d.pop("cati_adimi", None):  # İE-42: onaydan sonraki çatı seti kapanır; plan onay bekler (Onayla seti yeniden getirir)
        onayli = False
    k.d["asama"] = "onaylandi" if onayli else "onay_bekliyor"
    k.d["bekleyen_onay"] = no
    k.d["son_soru_alani"] = "secenek" if cati_acik else None
    k.d["soru_sayisi"] = 0
    for a in ("okuma_bekleyen", "okuma_secilen", "okuma_hicbiri", "celik_istek", "pencere_islem_satiri", "pencere_islem_sorusu",
              "eski_taslak_soru", "bekleyen_talep", "bekleyen_metin", "bekleyen_zamani", "pencere_mahal_sorusu", "pencere_secim"):
        k.d.pop(a, None)
    st = k.d.get("secenek_seti")
    if st and st.get("durum") == "acik" and not cati_acik:
        st["durum"] = "dustu"
    etiket = f"{no} r{rev:02d}"
    zaten = f"; {getattr(k, 'degismedi_notu', '')}" if getattr(k, "degismedi_notu", "") else ""     # D-86
    if cati_acik:
        a = next((x for x in st0.get("adaylar") or [] if str(x.get("kod")).upper() == str(cati_secimi).upper()), None)
        uygulanmadi = ""                               # hakem tur 2, Y1: Motor'un uygulamadığı istek (yükseklik, kapı, veranda) sessiz düşmez
        if karar.gerekce == PLAN_DEGISMEDI:
            uygulanmadi = "; öteki isteğinizi plana uygulayamadım" if zaten else "; isteğinizi plana uygulayamadım"
        cumle = (f"Planınız ({etiket}) değişmedi{zaten}{uygulanmadi}. Çatı seçiminizi ({SC.gosterim(a) if a else cati_secimi}) "
                 "kaydetmedim; çatıyı yeniden seçin.")
        karar.butonlar = [{"id": f"s:{st0['id']}:{x['kod']}", "baslik": f"{x['sira']}. {SC.gosterim(x)}"[:20]}
                          for x in sorted(st0.get("adaylar") or [], key=lambda x: x.get("sira") or 0)[:SC.EN_COK_GORSEL]]
    elif onayli:
        cumle = f"Onaylı planınız ({etiket}) değişmedi{zaten}."
    elif karar.gerekce == "revizyon sınırı":
        cumle = f"Planınız ({etiket}) değişmedi; onaylayabilirsiniz."
        karar.butonlar = [{"id": f"o:{no}:{rev}", "baslik": "Onayla"}]
    else:
        uyg = ""                                       # İE-42 (hakem tur 4): çatı setini kapatan istek planı değiştirmedi; bayiye yazılır
        if karar.gerekce == PLAN_DEGISMEDI and getattr(k, "cati_icerik", None) and not getattr(k, "degismedi_tam", False):
            uyg = "; öteki isteğinizi plana uygulayamadım" if zaten else "; isteğinizi plana uygulayamadım"
        cumle = f"Planınız ({etiket}) değişmedi{zaten}{uyg}. Onaylayabilir ya da başka bir değişiklik yazabilirsiniz."
        karar.butonlar = [{"id": f"o:{no}:{rev}", "baslik": "Onayla"}, {"id": f"r:{no}:{rev}", "baslik": "Revize et"}]
    karar.mesaj = f"{karar.mesaj} {cumle}".strip()
    neden = "plan değişmedi" if karar.gerekce == PLAN_DEGISMEDI else "istek geri çevrildi"
    k.not_dus("kural", f"BK-29: {neden}; plan {etiket} açık kaldı ({k.d['asama']})")
    k.kaydet()


def _bitir(k: Konusma, karar: Karar) -> Karar:
    if karar.eylem in ("is_emri", "yonlendir"):
        k.d["son_soru_alani"] = None                  # plan çıktı ya da insana devredildi: askıda soru kalmaz
        k.d.pop("celik_istek", None)                  # İE-08 A4: set sunulurken saklanan çelik isteği planla tüketildi ya da insana devredildi
    st = k.d.get("secenek_seti")
    if st and st.get("durum") == "acik" and karar.eylem == "yonlendir":
        st["durum"] = "dustu"                         # insana devredildi: açık set seçim yapmaz
    if k.d.get("son_soru_alani") != ESKI_TASLAK_SORUSU:
        k.d.pop("eski_taslak_soru", None)             # D-01 sorusu askıda değilse sayaç da kalmaz
    if k.d.get("son_soru_alani") != "pencere_islem":
        k.d.pop("pencere_islem_satiri", None)         # B1: sorulan pencere satırı yalnız soru askıdayken tutulur
        k.d.pop("pencere_islem_sorusu", None)
    if k.d.get("son_soru_alani") not in ("okuma", "okuma_olcu"):
        k.d.pop("okuma_bekleyen", None)               # PR-2b: okuma adayları yalnız soru askıdayken tutulur
        k.d.pop("okuma_secilen", None)
    if k.d.get("son_soru_alani") != "pencere_mahal":
        k.d.pop("pencere_mahal_sorusu", None)         # BK-29 PR-2: oda ve pencere sorularının seçenekleri yalnız soru askıdayken
    if k.d.get("son_soru_alani") != "pencere_secim":
        k.d.pop("pencere_secim", None)
    if karar.eylem == "is_emri":
        onayli = k.d.pop("onaylanan", None)            # BK-29 tur 6 (pano 212, C8): onaylı planın üstüne yeni revizyon geldi; onay düşer, bayiye söylenir
        dusen = k.d.pop("cati_onayi_dustu", None)      # İE-42: "Planınız onaylandı" denmişti, çatı seti açıkken plan değişti
        yeni_rev = int((karar.is_emri or {}).get("revizyon") or 1)
        onceki = int(onayli[1]) if onayli else (int(dusen) if dusen else None)
        if onceki and yeni_rev > 1 and onceki < yeni_rev:
            karar.mesaj = (f"{karar.mesaj} Bu değişiklik r{onceki:02d} onayınızı geçersiz kıldı. "
                           f"r{yeni_rev:02d} için yeniden onay gerekir.").strip()
        k.d["bekleyen_onay"] = karar.is_emri.get("is_emri_no") if karar.is_emri else None
        k.d["asama"] = "onay_bekliyor"
        k.d["soru_sayisi"] = 0      # BK-29: soru hakkı (MAX_SORU) her planda yenilenir; prefabrikte talebin soruları revizyonda tükeniyordu
        kaynak = str(((karar.is_emri or {}).get("talep") or {}).get("kaynak") or "")
        if yeni_rev > 1 and k.d.get("plan_taslagi") is not None and k.d.get("plan_kaynagi"):     # İE-50: "önceki hâline dönelim"
            k.d["onceki_planlar"] = ((k.d.get("onceki_planlar") or []) + [{"rev": yeni_rev - 1, "kaynak": k.d["plan_kaynagi"], "taslak": k.d["plan_taslagi"]}])[-4:]
        elif yeni_rev <= 1:
            k.d.pop("onceki_planlar", None)
        k.d["plan_kaynagi"] = kaynak
        k.d["plan_taslagi"] = json.loads(json.dumps(k.d.get("taslak") or {}))   # BK-29: planı üreten taslak; geri çevrilen istekten sonra buna dönülür
    elif karar.eylem == "yonlendir":
        k.d["asama"] = "yonlendirildi"; k.d["taslak"] = {}; k.d["soru_sayisi"] = 0   # insana devredildi; taslak kapanır
    rev0 = getattr(k, "rev0", None)
    if karar.eylem != "is_emri" and rev0 is not None and int(k.d.get("revizyon") or 0) > rev0:
        k.d["revizyon"] = rev0      # G-2 (29.09): soru soran ya da yönlendiren revizyon turu revizyon numarası tüketmez
    k.not_dus("giden", karar.mesaj, {"eylem": karar.eylem, "gerekce": karar.gerekce})
    k.kaydet()
    return karar
