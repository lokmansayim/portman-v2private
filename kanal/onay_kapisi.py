"""İE-50 (D-277) · Sondaki onay kapısı: bayi "Teklif iste" deyince plan önce Lokman'a gider (LLM yok; tek kat prefabrik).

Lokman, 26 Aralık 2026 20:33:26 UTC: "'human on the loop' için biraz erken biz 'human in the loop' kuralım sistem geliştikçe işi makineye
bırakırız"; 20:34:42 UTC: "bayi yine en sona kadar gitsin seçeneleri kartlar özelikleri ne varsa kullansın en son bana veya mühendise gider".
  1. `teklif_kancasi`: "Teklif iste" kaydedildi. Bayiye "kontrol ediliyor" denir; Lokman'a tek mesaj gider: bayinin çizimi ile plan yan yana,
     ev, çatı, standart dışı seçimler ve botun yapamadığı istekler, [Doğru] [Düzelt] [Mühendise gönder].
  2. Doğru: bayiye planın onaylandığı yazılır; teklif Lokman'da. Plan bu arada düzeltildiyse bayiye yeni çizim ve PDF de gider.
  3. Düzelt: Lokman'ın bir sonraki yazısı, bayi yazmış gibi aynı koddan geçer (`worker.isle`). Yeni plan bayiye değil yine Lokman'a gelir. Soru
     doğarsa ya da çizilemezse Lokman'a yazılır (`onay_kapisi.konusma` deneme kopyası).
     Kontroldeki plan kapının kaydındadır (`plan_durumu`): bayi bu arada başka eve geçebilir, düzeltilen plan "Doğru"ya kadar ona görünmez.
     Bayi aynı planı değiştirir ya da talebi kapatırsa kontrol kapanır; kontroldeyken yazdığı not Lokman'a gider (`konusma_kancasi`).
  4. Mühendise gönder: aynı mesaj ve PDF aktif mühendis kartına; [Uygun] [Not yaz]. Cevabı Lokman'a döner, karar yine onundur.
Lokman'ın 24 saat penceresi kapalıysa onaylı Patron şablonu gider; düğmeli mesaj Lokman yazınca kendiliğinden yeniden gelir (`gitmeyenler`).
Ayar: `standart_adimi.onay_kapisi` (adım açıkken varsayılan açık). Kapalıyken "Teklif iste" bugünkü gibi yalnız bildirim yazar.
Kayıt `onay_kapisi` tablosundadır (göç 014). Bayinin numarası Lokman'a ve mühendise yazılmaz (bayi kodu yazılır).
"""
from __future__ import annotations

import copy
import hashlib
import re
from pathlib import Path

import sablonlar as S
import worker as W
from depo import Depo

from beyin.konusma import BellekKonusma

YUK_ONEKI = "kapi:"                    # kapi:<islem>:<is_emri_no>:<rev>
PATRON_ISLEMLERI, MUHENDIS_ISLEMLERI = ("dogru", "duzelt", "muhendis"), ("uygun", "not")
ACIK = ("lokmanda", "muhendiste")      # Lokman'ın kararı bekleniyor
NOT_SURESI_SN = 3600                   # "Düzelt"ten sonra yazılan ilk mesaj bu süre içinde düzeltmedir
NOT_EN_COK = 600
SORU_SONU = "Plan doğru mu?"
DUZELT_SORUSU = ("Neyi düzeltelim? Tek mesajla yazın. Örnek: \"salon penceresi 200x210 olsun\". Vazgeçerseniz \"vazgeç\" yazın.")
VAZGECTI = "Düzeltmeyi bıraktım. Plan aynı duruyor."
HATA = "Düzeltmeyi işlerken hata oldu. Plan aynı duruyor; yeniden deneyin."
KAPANDI = "Bayi bu arada planı değiştirdi ya da talebi kapattı ({e}). İşlem yapmadım; yeni teklif isteği gelirse size gönderirim."
KART_YOK = "Aktif mühendis kartı yok. Önce panelden mühendis kartını girin."
KARAR_VAR = {"onaylandi": "{e} için kararınız kayıtlı: doğru.", "duzeltildi": "{e} düzeltildi; son çizimin düğmelerini kullanın.",
             "degisti": KAPANDI}
_VAZGEC = re.compile(r"vazgec\w*|iptal|bosver\w*|kalsin|gerek yok")      # mesajın tamamı: "kalsın ama mutfak penceresi 120x120 olsun" düzeltmedir


def acik(settings: dict | None) -> bool:
    a = (settings or {}).get("standart_adimi") or {}
    return a.get("acik") is True and a.get("onay_kapisi") is True


def etiket(no: str, rev: int) -> str:
    return f"{no} r{int(rev):02d}"


def yuk(islem: str, no: str, rev: int) -> str:
    return f"{YUK_ONEKI}{islem}:{no}:{int(rev)}"


def yuk_coz(kimlik) -> tuple[str, str, int] | None:
    p = str(kimlik or "").split(":")
    if len(p) != 4 or p[0] + ":" != YUK_ONEKI or p[1] not in PATRON_ISLEMLERI + MUHENDIS_ISLEMLERI or not S.is_emri_no_gecerli(p[2]) \
            or not p[3].isdigit():
        return None
    return p[1], p[2], int(p[3])


# ───────────────────────── görsel: bayinin çizimi | Portman'ın planı ─────────────────────────
PANEL, UST, ARA = (900, 1000), 70, 20


def _cizim_resmi(yol: Path, mime: str | None):
    """Bayinin dosyası: resim (telefonun döndürme bilgisi uygulanır) ya da PDF'in ilk sayfası. Açılamazsa None."""
    from PIL import Image, ImageOps
    try:
        if "pdf" in str(mime or "").lower() or yol.suffix.lower() == ".pdf":
            import pymupdf
            with pymupdf.open(str(yol)) as b:
                pix = b[0].get_pixmap(dpi=130, alpha=False)
                return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        with Image.open(yol) as im:
            return ImageOps.exif_transpose(im).convert("RGB")
    except Exception as e:
        W.log("onay kapısı: bayinin çizimi açılamadı:", type(e).__name__)
        return None


def kiyas_gorseli(cizim: dict | None, plan: dict | None, baslik: str, klasor: Path) -> dict | None:
    """Lokman'ın baktığı tek görsel. Bayi çizim göndermediyse (hazır ev) yalnız plan. Plan görseli yoksa None."""
    from PIL import Image, ImageDraw, ImageFont
    import matplotlib.font_manager as fm
    if not plan or not Path(str(plan.get("file") or "")).is_file():
        return None
    sol = _cizim_resmi(Path(cizim["yol"]), cizim.get("mime")) if cizim and cizim.get("yol") and Path(cizim["yol"]).is_file() else None
    if sol is None:
        return dict(plan)
    with Image.open(plan["file"]) as im:
        sag = im.convert("RGB")
    font = ImageFont.truetype(fm.findfont("DejaVu Sans:bold"), 32)
    en, boy = PANEL
    tuval = Image.new("RGB", (2 * en + 3 * ARA, UST + boy + ARA), "white")
    d = ImageDraw.Draw(tuval)
    for i, (im, yazi) in enumerate(((sol, "BAYİNİN ÇİZİMİ"), (sag, baslik))):
        x = ARA + i * (en + ARA)
        im = im.copy()
        im.thumbnail((en, boy), Image.Resampling.LANCZOS)
        tuval.paste(im, (x + (en - im.width) // 2, UST + (boy - im.height) // 2))
        d.rectangle([x, UST, x + en, UST + boy], outline="#9aa0a6", width=2)
        d.text((x + 6, 18), yazi, font=font, fill="#1f1f1f")
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / "kontrol.png"
    tuval.save(yol, "PNG")
    return {"file": str(yol), "filename": yol.name, "sha256": W._sha(yol), "mime": "image/png"}


# ───────────────────────── satırlar ─────────────────────────
def _satir(gelen: dict, metin: str, alici: str, butonlar: list[tuple[str, str]] | None = None, gorsel: dict | None = None,
           no: str | None = None, rev: int | None = None) -> dict:
    r = W.giden_etkilesim(gelen, metin, 0, butonlar=butonlar, gorsel=gorsel, altbilgi=etiket(no, rev), is_emri_no=no, revizyon=rev) if butonlar \
        else W.giden_metin(gelen, metin, 0)
    r.update(to=alici, tur="bildirim")
    return r


def _patron_dugmeleri(no: str, rev: int, muhendis: bool = True) -> list[tuple[str, str]]:
    b = [(yuk("dogru", no, rev), "Doğru"), (yuk("duzelt", no, rev), "Düzelt")]
    return b + ([(yuk("muhendis", no, rev), "Mühendise gönder")] if muhendis else [])


def _numarala(satirlar: list[dict], yeni: list[dict], gelen_id: str) -> None:
    sira = max((int(s.get("seq") or 0) for s in satirlar if int(s.get("seq") or 0) < Depo.ERKEN_SIRA), default=0)
    for r in yeni:
        sira += 1
        r.update(seq=sira, id=W.satir_id(gelen_id, sira))
        satirlar.append(r)


def _patron_sablonu(gelen_id: str, k: dict) -> dict:
    s = S.sablon_satiri(gelen_id, 0, "PATRON", "bildirim", S.PATRON_BILDIRIM, [_kod(k), str(k["is_emri_no"])], f"konusma/{k['bayi']}",
                        pencere_kapaliysa=True)
    s["kardes_dugmeli"] = True
    return s


def _kod(k: dict) -> str:
    return S.bayi_kodu({"kod": k.get("bayi_kod")}, str(k.get("bayi") or ""))


def plan_bilgisi(d: dict, katalog) -> str:
    """Lokman'ın ve mühendisin mesajındaki ev satırları (`standart_adimi` özetiyle aynı kaynaktan)."""
    import adim as AD
    import standart_adimi as SA
    ev, cati = SA._ev_ve_cati(d, katalog)
    ie, st = d.get("son_is_emri") or {}, d.get("standart_adimi") or {}
    sd, degisiklik = SA.standart_disi(ie, st.get("bo") or {}), SA._plan_degisikligi(ie)
    p = [f"Ev: {ev}"] + ([f"Çatı: {cati}"] if cati else []) + ([f"Plan değişikliği: {AD.degisiklik_yazisi(degisiklik)}"] if degisiklik else [])
    p.append(f"Standart dışı: {', '.join(sd)}" if sd else "Özellikler: standart")
    notlar = notlari(d)
    return "\n".join(p + ([f"Botun yapamadığı istek: {'; '.join(notlar)}"] if notlar else []))


def notlari(d: dict | None) -> list[str]:
    """Botun yapamadığı istekler ve bayinin notları; numara maskeli (Lokman'ın ve mühendisin mesajına gider)."""
    return [W.maske_numaralar(str(x.get("metin") or "")) for x in (d or {}).get("yapilamayan") or []]


def _bayinin_cizimi(depo: Depo, d: dict) -> dict | None:
    co = d.get("cizim_okuma") or {}
    return depo.mesajin_dosyasi(co["mesaj_id"]) if co.get("durum") == "cizildi" and co.get("mesaj_id") else None


def _gorsel(depo: Depo, k, no: str, rev: int, hazirlik: Path, gelen_id: str) -> dict | None:
    """Klasör adı mesajın izini taşır: aynı revizyonun ikinci mesajı eskisinin üzerine yazmaz (`kalici._yerlestir`)."""
    iz = hashlib.sha256(gelen_id.encode()).hexdigest()[:8]
    try:
        return kiyas_gorseli(_bayinin_cizimi(depo, k.d), (W.plan_dosyalari(k, hazirlik) or {}).get("gorsel"), f"PORTMAN'IN PLANI · r{rev:02d}",
                             Path(hazirlik) / f"KONTROL-{no}-{iz}" / f"r{rev:02d}")
    except Exception as e:                                       # görsel kurulamazsa mesaj görselsiz gider; onay durmaz
        W.log("onay kapısı görseli kurulamadı:", type(e).__name__, W.maske_numaralar(str(e))[:160])
        return None


# ───────────────────────── 1 · bayi teklif istedi ─────────────────────────
def teklif_kancasi(depo: Depo, gelen: dict, k, cikti: dict, settings: dict, katalog, hazirlik: Path) -> None:
    """kalici.bir_is: "Teklif iste" bu işte kaydedildiyse (onay denetiminden sonra) Lokman'a kontrol mesajı ve kapı kaydı (yerinde)."""
    if not cikti.get("teklif_istendi") or not acik(settings):
        return
    no, rev = W._form_plani(k.d)
    kayit = {"is_emri_no": no, "rev": rev, "bayi": gelen["sender"], "bayi_kod": (gelen.get("bayi") or {}).get("kod"), "bayi_rev": rev,
             "cipa_mesaj_id": gelen["id"], "ozet": plan_bilgisi(k.d, katalog), "plan_durumu": copy.deepcopy(k.d)}
    r = _satir(gelen, f"{_kod(kayit)} kodlu bayi teklif istiyor.\n{kayit['ozet']}\n\n{SORU_SONU}", "PATRON", _patron_dugmeleri(no, rev),
               _gorsel(depo, k, no, rev, hazirlik, gelen["id"]), no, rev)
    _numarala(cikti["satirlar"], [r, _patron_sablonu(gelen["id"], kayit)], gelen["id"])
    cikti["onay_kapisi"] = {**kayit, "satir_id": r["id"]}
    cikti["sonuc"]["onay_kapisi"] = "lokmanda"


# ───────────────────────── 2–4 · Lokman'ın ve mühendisin cevabı ─────────────────────────
def bul(depo: Depo, gelen: dict) -> dict | None:
    """Bu mesaj kapıya mı ait: {"tur": dugme | not | muhendis, "islem"?, "kapi": kayıt ya da None}; değilse None (bugünkü yol)."""
    rol = gelen.get("role") or "bayi"
    if rol not in ("patron", "muhendis"):
        return None
    rid = str(gelen.get("reply_id") or "")
    y = yuk_coz(rid)
    if y and y[0] in (PATRON_ISLEMLERI if rol == "patron" else MUHENDIS_ISLEMLERI):
        return {"tur": "dugme" if rol == "patron" else "muhendis", "islem": y[0], "kapi": depo.kapi(y[1], y[2]), "e": etiket(y[1], y[2])}
    if rol == "muhendis":
        m = S.muhendis_yuku_coz(rid)                               # pencere kapalıyken giden şablonun "Gönder"i: dosyalar şimdi gider
        if m and m[0] == "gonder" and depo.muhendis_kontrolu(m[1], m[2]) is None and (kp := depo.kapi(m[1], m[2])) is not None:
            return {"tur": "muhendis", "islem": "gonder", "kapi": kp, "e": etiket(m[1], m[2])}
    if rid:                                                        # Lokman'a giden soru düğmesi (ör. hangi pencere): düzeltmenin cevabı
        s = depo.giden_satiri(gelen.get("context_id")) if rol == "patron" and gelen.get("context_id") else None
        kp = depo.kapi_bekleyen("patron_notu", NOT_SURESI_SN) if s and s.get("onay_kapisi") else None
        return {"tur": "not", "kapi": kp} if kp else None
    if gelen.get("type") in W.GELEN_YAZILI and not gelen.get("form") and (gelen.get("text") or "").strip():
        kp = depo.kapi_bekleyen(f"{rol}_notu", NOT_SURESI_SN, gelen["sender"] if rol == "muhendis" else None)
        if kp is not None:
            return {"tur": "not" if rol == "patron" else "muhendis", "islem": "not_metni", "kapi": kp}
    return None


def bayi_adina(depo: Depo, gelen: dict, kapi: dict) -> dict:
    """Lokman'ın kararı bayinin konuşmasında işlenir ve ona yazılır: iş o konuşmayı okur; kaydı Lokman'ın mesajında kalır."""
    return {**gelen, "sender": kapi["bayi"], "role": "bayi", "bayi": depo.gelen_bayisi(kapi["bayi"]) or {"kod": kapi.get("bayi_kod")}}


def _ayni_talep(kapi: dict, d: dict | None) -> bool:
    """Konuşma kapıdaki planın talebinde mi? Başka eve geçen bayinin konuşması başka projededir."""
    p, d = kapi["plan_durumu"], d or {}
    return bool(d.get("proje_id") and d["proje_id"] == p.get("proje_id"))


def _bayide(kapi: dict, d: dict | None) -> bool:
    """Bayinin konuşması bu planın teklifini mi bekliyor (bayinin gördüğü revizyonda)?"""
    st = (d or {}).get("standart_adimi") or {}
    return st.get("durum") == "teklif" and [st.get("no"), st.get("rev")] == list(W._form_plani(d)) == list(kapi["plan_durumu"]["onaylanan"])


def _surer(kapi: dict, d: dict | None) -> bool:
    """Teklif isteği geçerli mi? Bayi aynı planı değiştirdiyse hayır; başka eve geçtiyse istek durur."""
    return _bayide(kapi, d) or not _ayni_talep(kapi, d)


def konusma_kancasi(depo: Depo, gelen: dict, d0: dict | None, k, cikti: dict, settings: dict, katalog) -> None:
    """kalici.bir_is, bayinin kendi mesajı (yerinde): kontroldeki planını değiştirdiyse ya da talebini kapattıysa kontrol kapanır. Teklif
    istedikten sonra yazdığı not Lokman'a ayrıca gider; kontrol sürüyorsa düğmeleriyle."""
    if ((d0 or {}).get("standart_adimi") or {}).get("durum") != "teklif" or not acik(settings):
        return
    kapi = next((x for x in depo.acik_kapilar(gelen["sender"]) if _ayni_talep(x, d0)), None)
    if kapi is not None and ((cikti.get("sonuc") or {}).get("gerekce") == "iptal" or not _surer(kapi, k.d)):
        return _kapat(cikti, kapi, "degisti")
    yeni = [x for x in notlari(k.d) if x not in notlari(d0)] if W._form_plani(k.d) == W._form_plani(d0) else []
    if not yeni:
        return
    no, rev = (kapi["is_emri_no"], int(kapi["rev"])) if kapi else W._form_plani(k.d)
    kayit = kapi or {"is_emri_no": no, "bayi": gelen["sender"], "bayi_kod": (gelen.get("bayi") or {}).get("kod")}
    metin = f"{_kod(kayit)} kodlu bayi teklif isteğinden sonra not yazdı ({etiket(no, rev)}): \"{'; '.join(yeni)}\""
    r = _satir(gelen, metin + (f"\n\n{SORU_SONU}" if kapi else ""), "PATRON", _patron_dugmeleri(no, rev) if kapi else None, None, no, rev)
    _numarala(cikti["satirlar"], [r, _patron_sablonu(gelen["id"], kayit)], gelen["id"])
    if kapi:
        plan = {**kapi["plan_durumu"], "yapilamayan": [*(kapi["plan_durumu"].get("yapilamayan") or []),
                                                       *[x for x in k.d["yapilamayan"] if x not in (d0.get("yapilamayan") or [])]]}
        cikti.setdefault("kapi_guncelle", []).append((kapi["id"], {"satir_id": r["id"], "plan_durumu": plan, "ozet": plan_bilgisi(plan, katalog)}, ACIK))


def deneme_konusmasi(kapi: dict) -> dict:
    """Düzeltmenin yürüdüğü kopya: plan "Neyi değiştirelim?" cevabını bekler. Lokman'ın düzeltmesi bayinin revizyon hakkına takılmaz."""
    x = copy.deepcopy(kapi.get("konusma") or {**kapi["plan_durumu"], "asama": "revizyon", "son_soru_alani": "revizyon_ne"})
    x.update(revizyon=0, soru_sayisi=0)
    return x


def _bos_cikti(gerekce: str = "") -> dict:
    return {"satirlar": [], "sonuc": {"eylem": "onay_kapisi", "gerekce": gerekce}, "kapi_guncelle": [], "cipa_satirlari": []}


def vazgecti(gelen: dict) -> bool:
    return bool(_VAZGEC.fullmatch(W.sade_soz(gelen.get("text"))))


def _kapat(cikti: dict, kapi: dict, durum: str, **alan) -> None:
    cikti.setdefault("kapi_guncelle", []).append((kapi["id"], {"durum": durum, "karar_zamani": Depo.SIMDI, "bekleyen": None, "konusma": None, **alan}, ACIK))


def isle(depo: Depo, gelen: dict, k, bulunan: dict, settings: dict, katalog=None) -> dict:
    """Düğmeler ve mühendisin notu (LLM yok). `gelen`: Lokman'ın düğmesinde bayi adına, mühendiste kendi mesajı. `k`: o konuşma."""
    c, kapi, islem = _bos_cikti(), bulunan["kapi"], bulunan["islem"]
    rol = "MUHENDIS" if bulunan["tur"] == "muhendis" else "PATRON"
    c["sonuc"].update(kapi=islem, buton=gelen.get("reply_id"))

    def bitir(gerekce: str, *satirlar: dict) -> dict:
        _numarala(c["satirlar"], list(satirlar), gelen["id"])
        c["sonuc"]["gerekce"] = f"onay kapısı: {gerekce}"
        return c
    if kapi is None:
        return bitir("kayıt yok", _satir(gelen, f"Bu planın kaydını bulamadım ({bulunan.get('e') or '-'}).", rol))
    no, rev = kapi["is_emri_no"], int(kapi["rev"])
    e = etiket(no, rev)
    c["sonuc"].update(is_emri_no=no, revizyon=rev)
    if bulunan["tur"] == "muhendis":
        return _muhendis(depo, gelen, kapi, islem, c, bitir)
    if kapi["durum"] not in ACIK:
        return bitir("karar zaten verildi", _satir(gelen, KARAR_VAR[kapi["durum"]].format(e=e), rol))
    if not _surer(kapi, k.d):
        _kapat(c, kapi, "degisti")
        return bitir("bayi planı değiştirdi", _satir(gelen, KAPANDI.format(e=e), rol))
    if islem == "dogru":
        _dogru(depo, k, kapi, c, katalog)
        return bitir("doğru", _satir(gelen, f"Kaydettim: {e} doğru. Bayiye yazdım. Teklif sizde.", rol))
    if islem == "duzelt":
        c["kapi_guncelle"].append((kapi["id"], {"bekleyen": "patron_notu", "bekleyen_zamani": Depo.SIMDI, "konusma": None}, ACIK))
        return bitir("düzelt", _satir(gelen, DUZELT_SORUSU, rol))
    numara = depo.muhendis_numarasi()
    if not numara:
        return bitir("mühendis kartı yok", _satir(gelen, KART_YOK, rol))
    c["kapi_guncelle"].append((kapi["id"], {"durum": "muhendiste", "muhendis": numara, "muhendis_cevabi": None, "bekleyen": None}, ACIK))
    sablon = S.sablon_satiri(gelen["id"], 0, "MUHENDIS", "bildirim", S.MUHENDIS_KONTROL, [no, f"r{rev:02d}"], S.muhendis_yuku("gonder", no, rev),
                             pencere_kapaliysa=True)
    sablon["kardes_dugmeli"] = True
    return bitir("mühendise", *_muhendis_satirlari(depo, gelen, kapi), sablon, _satir(gelen, f"{e} mühendise gitti. Cevabı size yazarım.", rol))


def sonuc_metni(d: dict, katalog, duzeltildi: bool) -> str:
    """Bayiye giden sonuç (onaylı akış, r04): "PA-06, çatı kırma, iç duvar 100 mm." """
    import adim as AD
    import standart_adimi as SA
    ie, (ev, cati) = d.get("son_is_emri") or {}, SA._ev_ve_cati(d, katalog)
    sd = SA.standart_disi(ie, (d.get("standart_adimi") or {}).get("bo") or {})
    ad = ev.split(", ")[0] if katalog.aday(str((ie.get("talep") or {}).get("kaynak") or "")) is not None else AD.plan_adi(ie, katalog, rev=False)
    ne = ", ".join([ad] + ([f"çatı {cati}"] if cati else []) + sd)
    return f"*Planınız kontrol edildi*\n{ne}.\n" + ("PortatifEv planınızı düzeltti. Son çizim ektedir. Uymayan yer varsa yazın.\n" if duzeltildi else "") \
        + "Teklifiniz hazırlanıyor. PDF olarak bu sohbete gelir."


def _dogru(depo: Depo, k, kapi: dict, c: dict, katalog) -> None:
    """Bayiye onay. Plan kontrolde düzeltildiyse yeni çizim ve PDF de gider ve bayinin konuşması o plana geçer; bayi başka eve geçtiyse
    konuşması değişmez, yalnız sonuç yazılır. Bayinin penceresi kapandıysa onaylı "bilgi hazır" şablonu."""
    import adim as AD
    no, rev = kapi["is_emri_no"], int(kapi["rev"])
    e, duzeltildi = etiket(no, rev), bool(kapi["duzeltme"])
    pk = BellekKonusma(kapi["bayi"], kapi["plan_durumu"])
    if _bayide(kapi, k.d):
        if duzeltildi:
            k.d = {**pk.d, "gecmis": k.d.get("gecmis") or []}
        k.d["standart_adimi"].pop("kontrolde", None)
        k.d["onaylanan"] = [no, rev]
        k.not_dus("kural", f"onay kapısı: Lokman planı doğruladı ({e})")
    cipa = {"id": kapi["cipa_mesaj_id"], "sender": kapi["bayi"]}
    satirlar = [W.giden_metin(cipa, sonuc_metni(pk.d, katalog, duzeltildi), 0)]
    if duzeltildi:
        dosya = W.plan_dosyalari(pk, None)
        if dosya and dosya["gorsel"]:
            g = dosya["gorsel"]
            satirlar.append(W.giden_gorsel(cipa, Path(g["file"]), g["filename"], e, 0, g["sha256"], no, rev))
        if dosya:
            satirlar.append(W.giden_belge(cipa, dosya["pdf"], AD.pdf_adi(pk.d["son_is_emri"], katalog), e, 0, no, rev, W._sha(dosya["pdf"])))
    sablon = S.bayi_bilgi_hazir_satiri(cipa["id"], 0, kapi["bayi"], depo.gelen_bayisi(kapi["bayi"]), kaynak="sistem")
    sablon["pencere_kapaliysa"] = True
    c["cipa_satirlari"].append({"mesaj_id": cipa["id"], "satirlar": [{**s, "kaynak": "sistem"} for s in [satirlar[0], sablon, *satirlar[1:]]]})
    _kapat(c, kapi, "onaylandi")
    c["kapi_onayi"] = {"is_emri_no": no, "rev": rev}


def _muhendis_satirlari(depo: Depo, gelen: dict, kapi: dict) -> list[dict]:
    """Mühendise kontrol mesajı ve PDF; görsel Lokman'a giden mesajın aynısıdır."""
    no, rev = kapi["is_emri_no"], int(kapi["rev"])
    s = depo.giden_kaydi(kapi.get("satir_id")) or {}
    g = {a: s.get(a) for a in ("file", "filename", "sha256", "mime")} if s.get("file") and Path(s["file"]).is_file() else None
    out = [_satir(gelen, f"Lokman Bey bu planın kontrolünü istiyor.\n{kapi['ozet']}\n\nPlan uygun mu?", "MUHENDIS",
                  [(yuk("uygun", no, rev), "Uygun"), (yuk("not", no, rev), "Not yaz")], g, no, rev)]
    pdf = (depo.revizyon_kaydi(no, rev) or {}).get("pdf_yolu")
    if pdf and Path(pdf).is_file():
        b = W.giden_belge(gelen, Path(pdf), f"Portman_{no}_r{rev:02d}.pdf", f"{etiket(no, rev)} · plan ve görünüşler (TASLAK)", 0, no, rev, W._sha(Path(pdf)))
        b.update(to="MUHENDIS", tur="bildirim")
        out.append(b)
    return out


def _muhendis(depo: Depo, gelen: dict, kapi: dict, islem: str, c: dict, bitir) -> dict:
    no, rev = kapi["is_emri_no"], int(kapi["rev"])
    e = etiket(no, rev)
    if kapi["durum"] not in ACIK or str(kapi.get("muhendis") or "") != str(gelen.get("sender") or ""):
        return bitir("mühendis: iş kapalı", _satir(gelen, f"{e} için kontrol kapandı. Teşekkürler.", "MUHENDIS"))
    if islem == "gonder":
        return bitir("mühendise yeniden", *_muhendis_satirlari(depo, gelen, kapi))
    if islem == "not":
        c["kapi_guncelle"].append((kapi["id"], {"bekleyen": "muhendis_notu", "bekleyen_zamani": Depo.SIMDI}, ACIK))
        return bitir("mühendis not yazacak", _satir(gelen, "Notunuzu tek mesajla yazın. Lokman Bey'e iletirim.", "MUHENDIS"))
    notu = "uygun" if islem == "uygun" else W.maske_numaralar(" ".join(str(gelen.get("text") or "").split()))[:NOT_EN_COK]
    metin = f"Mühendis planı uygun buldu ({e})." if islem == "uygun" else f"Mühendisin notu ({e}): \"{notu}\""
    c["kapi_guncelle"].append((kapi["id"], {"durum": "lokmanda", "muhendis_cevabi": notu, "bekleyen": None}, ACIK))
    r = _satir(gelen, f"{metin}\n\n{SORU_SONU}", "PATRON", _patron_dugmeleri(no, rev, muhendis=False), None, no, rev)
    out = bitir("mühendis: " + ("uygun" if islem == "uygun" else "not"), r, _patron_sablonu(gelen["id"], kapi),
                _satir(gelen, "Teşekkürler. Lokman Bey'e ilettim.", "MUHENDIS"))
    c["kapi_guncelle"][-1][1]["satir_id"] = r["id"]
    return out


# ───────────────────────── 3 · Lokman'ın düzeltmesi ─────────────────────────
def vazgecti_ciktisi(gelen: dict, kapi: dict) -> dict:
    c = _bos_cikti("onay kapısı: düzeltmeden vazgeçildi")
    c["kapi_guncelle"].append((kapi["id"], {"bekleyen": None, "konusma": None}, ACIK))
    no, rev = kapi["is_emri_no"], int(kapi["rev"])
    _numarala(c["satirlar"], [_satir(gelen, f"{VAZGECTI}\n\n{SORU_SONU}", "PATRON", _patron_dugmeleri(no, rev), None, no, rev)], gelen["id"])
    return c


def _lokmana(metin: str) -> str:
    """Bayiye yazılan cümleden Lokman'a gereksiz kısımlar çıkar ("Lokman Bey'e iletiyorum", "onaylayabilir ya da …")."""
    from beyin.karar import YONLENDIRME
    for s in (YONLENDIRME, "Bu konuyu Lokman Bey'e iletiyorum.", "Onaylayabilir ya da başka bir değişiklik yazabilirsiniz."):
        metin = metin.replace(s, "")
    return " ".join(metin.split())


def duzeltme_ciktisi(depo: Depo, gelen: dict, kapi: dict, k, ks, cikti: dict, katalog, hazirlik: Path) -> dict:
    """`worker.isle` düzeltmeyi deneme kopyasında (`ks`) işledi. Yeni çizim çıktıysa kapının yeni kaydına yazılır, Lokman'a yeni kontrol
    mesajı gider. Soru doğduysa ya da çizilemediyse cevap Lokman'a yazılır. Bayinin konuşması (`k`) bu işte değişmez, ona satır gitmez."""
    sonuc, no0, rev0 = cikti["sonuc"], kapi["is_emri_no"], int(kapi["rev"])
    c = {**cikti, "satirlar": [], "kapi_guncelle": [], "cipa_satirlari": []}
    for a in ("teklif_istendi", "konum", "acik_is_kapanisi"):
        c.pop(a, None)
    sonuc["kapi"] = "duzeltme"

    def ekle(*satirlar: dict) -> dict:
        for r in satirlar:
            r["onay_kapisi"] = kapi["id"]
        _numarala(c["satirlar"], list(satirlar), gelen["id"])
        return c
    if not _surer(kapi, k.d):
        _kapat(c, kapi, "degisti")
        c["sonuc"] = {"eylem": "onay_kapisi", "gerekce": "onay kapısı: bayi planı değiştirdi", "kapi": "duzeltme"}
        return ekle(_satir(gelen, KAPANDI.format(e=etiket(no0, rev0)), "PATRON"))
    if sonuc.get("eylem") == "is_emri" and (sonuc.get("cizim") or {}).get("passed"):
        p0, no, rev = kapi["plan_durumu"], str(sonuc["is_emri_no"]), int(sonuc["revizyon"])
        ks.d.update(asama="onaylandi", son_soru_alani=None, revizyon=p0.get("revizyon") or 0, onaylanan=p0["onaylanan"],       # bayinin gördüğü
                    standart_adimi={**p0["standart_adimi"], "no": no, "rev": rev, "durum": "teklif", "kontrolde": True})
        ks.not_dus("kural", f"onay kapısı: Lokman düzeltti ({etiket(no, rev)})")
        ozet = plan_bilgisi(ks.d, katalog)
        r = _satir(gelen, f"Düzelttim. Yeni plan bayiye gitmedi.\n{ozet}\n\n{SORU_SONU}", "PATRON", _patron_dugmeleri(no, rev),
                   _gorsel(depo, ks, no, rev, hazirlik, gelen["id"]), no, rev)
        ekle(r)
        _kapat(c, kapi, "duzeltildi")
        c["onay_kapisi"] = {a: kapi[a] for a in ("bayi", "bayi_kod", "bayi_rev", "cipa_mesaj_id")}
        c["onay_kapisi"].update(is_emri_no=no, rev=rev, ozet=ozet, satir_id=r["id"], duzeltme=True, plan_durumu=ks.d)
        c["plan_konusmasi"] = ks.d
        return c
    # çizim yok: soru ya da yapılamayan istek
    ilk = next((s for s in cikti.get("satirlar") or [] if s.get("to") == gelen["sender"] and s.get("body")), None)
    metin = _lokmana(str((ilk or {}).get("body") or ""))
    c.pop("plan_uretimi", None)
    c["sonuc"] = {"eylem": "onay_kapisi", "gerekce": f"onay kapısı: düzeltme çizilmedi ({sonuc.get('gerekce')})", "kapi": "duzeltme"}
    if sonuc.get("eylem") == "sor" and ilk is not None:
        c["kapi_guncelle"].append((kapi["id"], {"konusma": ks.d, "bekleyen_zamani": Depo.SIMDI}, ACIK))
        soru = {**ilk, "body": metin, "to": "PATRON", "tur": "bildirim"}
        if (soru.get("interactive") or {}).get("type") not in ("button", "list"):        # form: Lokman yazıyla cevaplar
            soru = _satir(gelen, metin, "PATRON")
        return ekle(soru)
    c["kapi_guncelle"].append((kapi["id"], {"bekleyen": None, "konusma": None}, ACIK))
    return ekle(_satir(gelen, f"Bu düzeltmeyi çizemedim. {metin}\n\nPlan aynı duruyor ({etiket(no0, rev0)}). Başka türlü yazmak için Düzelt'e basın."[:1000],
                       "PATRON", _patron_dugmeleri(no0, rev0), None, no0, rev0))


# ───────────────────────── pencere kapalıyken gitmeyen kontrol mesajı ─────────────────────────
def gitmeyenler(depo: Depo, gelen: dict, cikti: dict) -> None:
    """Lokman yazdı (24 saat penceresi açıldı): pencere kapalı olduğu için gitmeyen kontrol mesajları bu işle yeniden gider (yerinde).
    Bu işin kendisinin karar verdiği plan atlanır."""
    islenen = {kid for kid, *_ in cikti.get("kapi_guncelle") or []}
    for kapi in [x for x in depo.gitmeyen_kapilar() if x["id"] not in islenen]:
        r = {**kapi["satir"], "inbound_id": gelen["id"], "to": "PATRON", "tur": "bildirim"}
        r.pop("yedek", None)
        _numarala(cikti["satirlar"], [r], gelen["id"])
        cikti.setdefault("kapi_guncelle", []).append((kapi["id"], {"satir_id": r["id"]}, ACIK))

