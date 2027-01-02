"""PORTMAN KANAL — işleme çekirdeği (İE-06'dan beri yalnız Postgres akışı; kanal/kalici.py::bir_is çağırır).

Gelen WhatsApp mesajı (webhook → Postgres)
  → Beyin: LLM çıkarım (yalnız "bayi ne dedi?") + deterministik kural katmanı
  → giden METİN satırı (Postgres giden; kanal/gonderici.py gönderir)
  → İş Emri çıktıysa Motor (DXF → yeniden aç → doğrula → PDF) → giden BELGE satırı (+ İE-04: görsel, etkileşim, 3D)
  → yönlendirme / hata → Patron'a bildirim satırı.

Bu dosya WhatsApp'a bağlanmaz ve HİÇBİR ŞEY GÖNDERMEZ; dışarı yalnız LLM çağrısı çıkar. Kurulum öz-testi (self-test-request.json)
çıktıları checks/ altına yazar. Hosting dosya modu (state.json, cron, pip kurulumu) İE-06 ile kaldırıldı.
"""
from __future__ import annotations
import hashlib, json, os, re, sys, time, traceback, warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)

KOD = Path(__file__).resolve().parent                                   # kod (kanal/); beyin/, motor/, is_emri/ bir üstte
KANAL = Path(os.environ.get("PORTMAN_KANAL_DIR") or KOD).resolve()     # veri (settings.json, projects/, checks/)
for _yol in (KOD.parent, KOD):
    if str(_yol) not in sys.path:
        sys.path.insert(0, str(_yol))
os.umask(0o077)
SURUM = "kanal-v2.0"    # İE-06: tek sunucu; v1.3 mesaj katmanı (image, interactive, buton kimlikleri) aynen
GELEN_YAZILI = ("text", "button", "interactive")
GORSEL_TURLERI = ("image", "document")      # İE-20: `gorsel_okuma.acik` iken okunan gelen medya (plan resmi, el çizimi, PDF)
# İE-49 (D-276): sesli mesajın cevabı; hedef örnek testler/bayi_metinleri/hedef.json › sesli_mesaj*
SES_CEVABI = "Sesli mesajınızı aldım ama dinleyemiyorum. {istek}; ön onay planını hazırlarım."
SES_ILETILDI = " Ses kaydınızı Lokman Bey'e ilettim."
# İE-52 (D-280): videonun cevabı; hedef örnek testler/bayi_metinleri/hedef.json › video*
VIDEO_CEVABI = "Videonuzu aldım ama izleyemiyorum. {istek}; ön onay planını hazırlarım."
VIDEO_ILETILDI = " Videonuzu Lokman Bey'e ilettim."
# Dinlenmeyen ve izlenmeyen kayıt: tür → (çıkarımdaki adı, bayiye cevap, indiyse eki, Patron'a haber, indiyse eki, inmediyse eki)
KAYITLI_MEDYA = {"audio": ("ses", SES_CEVABI, SES_ILETILDI, "sesli mesaj", "Panelden indirip dinleyebilirsiniz.", "Ses kaydı indirilemedi."),
                 "video": ("video", VIDEO_CEVABI, VIDEO_ILETILDI, "video", "Panelden indirip izleyebilirsiniz.", "Video indirilemedi.")}
# Kısa cevaplı sorular buton taşır (kimlik dilbilgisi: kanal/etkilesim.py). Metinle cevap yolu her zaman açık kalır.
SORU_BUTONLARI = {"pencere_islem": [("q:pencere_islem:degistir", "Değiştir"), ("q:pencere_islem:ekle", "Ekle")],
                  "yeni_mi_degisiklik": [("q:yeni_mi_degisiklik:yeni", "Yeni talep"), ("q:yeni_mi_degisiklik:degisiklik", "Değişiklik")]}
# WhatsApp Cloud API sınırları (feature.php aynı sınırları gönderimden önce yeniden denetler)
WA_BUTON = 3; WA_BUTON_BASLIK = 20; WA_LISTE_SATIR = 10; WA_SATIR_BASLIK = 24; WA_SATIR_ACIKLAMA = 72; WA_GOVDE = 1024; WA_ALTBILGI = 60


# ───────────────────────── dosya yardımcıları ─────────────────────────
def oku(p: Path, varsayilan=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return varsayilan


def yaz(p: Path, veri) -> None:
    tmp = p.with_name(p.name + "." + hashlib.sha256(os.urandom(8)).hexdigest()[:8] + ".tmp")
    tmp.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def log(*parca) -> None:
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *parca, flush=True)


def maske(numara: str) -> str:
    return "…" + str(numara)[-4:] if numara else "-"


# ───────────────────────── öz-test ─────────────────────────
def oz_test(settings: dict) -> None:
    """self-test-request.json varsa ve sonucu yoksa bir kez koşar (sürüm başına; vps/agent.py). Hiçbir şey göndermez."""
    istek_p = KANAL / "self-test-request.json"
    if not istek_p.exists():
        istek_p = KOD / "self-test-request.json"     # VPS: istek paketle gelir, sonuç veri dizinine yazılır
    sonuc_p = KANAL / "self-test-result.json"
    if not istek_p.exists() or sonuc_p.exists():
        return
    istek = oku(istek_p, {}) or {}
    baslangic = time.time()
    sonuc = {"state": "running", "started_at": int(baslangic), "surum": SURUM, "python": sys.version.split()[0], "adimlar": {}}
    yaz(sonuc_p, sonuc)
    kok = KANAL / "checks" / "selftest"
    kok.mkdir(parents=True, exist_ok=True)
    try:
        import ezdxf, shapely, pydantic, fitz  # noqa
        sonuc["adimlar"]["surumler"] = {"ezdxf": ezdxf.__version__, "shapely": shapely.__version__, "pydantic": pydantic.VERSION,
                                       "pymupdf": getattr(fitz, "VersionBind", getattr(fitz, "version", ("?",))[0])}
        # 1) Beyin kural katmanı: 15 mesajlık koşum (LLM yok; hazır çıkarımlar)
        from beyin import harness
        ok, toplam = harness.main(durum_dir=kok / "durum", sessiz=True, rapor_yaz=False)
        sonuc["adimlar"]["beyin_harness"] = {"uyumlu": ok, "toplam": toplam, "passed": ok == toplam}
        # 2) Manuel çıkarım → kural → İş Emri → Motor (çizim + doğrulama), PDF checks/ altında kalır
        from beyin import llm, katalog as KT
        from beyin.konusma import Konusma
        from beyin.karar import karar_ver
        from motor import dxf_out
        talep, _ = llm.cikar_detayli(istek["mesaj"], backend="manuel", hazir=istek["hazir_cikarim"])
        k = Konusma("SELFTEST", kok / "durum")
        bayi = {"kod": "TEST", "ad": "Öz-test", "firma": "PortatifEv", "rol": "patron"}
        karar = karar_ver(talep, k, bayi, KT.Katalog(), metin=istek["mesaj"])
        sonuc["adimlar"]["karar"] = {"eylem": karar.eylem, "gerekce": karar.gerekce, "passed": karar.eylem == "is_emri"}
        if karar.eylem == "is_emri":
            t0 = time.time()
            m = dxf_out.uret(karar.is_emri, kok / "cizim")
            v = oku(kok / "cizim" / "validation.json", {}) or {}
            sonuc["adimlar"]["motor"] = {"sure_s": round(time.time() - t0, 1), "pdf": m.get("pdf"), "pdf_sha256": m.get("pdf_sha256"),
                                        "dxf_sha256": m.get("dxf_sha256"), "validation_passed": v.get("passed"),
                                        "errors": (v.get("errors") or [])[:5], "passed": v.get("passed") is True}
        # 3) LLM yolu (isteğe bağlı; anahtar sunucudaki ayar dosyasından, hiçbir yere yazılmaz)
        if istek.get("llm_dene") and settings.get("llm", {}).get("backend", "openai_chat") != "manuel":
            try:
                llm.anahtar_bul(settings["llm"].get("backend", "openai_chat"), ayarlar_json=settings.get("ayarlar_json"))
            except llm.LLMHatasi as e:
                sonuc["adimlar"]["llm"] = {"passed": None, "atlandi": str(e)[:200]}
            try:
                if "llm" in sonuc["adimlar"]:
                    raise StopIteration
                t0 = time.time()
                tl, meta = llm.cikar_guvenli(istek.get("llm_mesaj") or istek["mesaj"], backend=settings["llm"].get("backend", "openai_chat"),
                                             model=settings["llm"].get("model") or None, ayarlar_json=settings.get("ayarlar_json"),
                                             timeout=int(settings["llm"].get("timeout_s", 60)))
                sonuc["adimlar"]["llm"] = {"passed": True, "niyet": tl.niyet, "katalog_kodu": tl.katalog_kodu,
                                          "varyantlar": [x.tur for x in tl.varyantlar], "guven": tl.guven, "ozet": tl.ozet, **meta}
            except StopIteration:
                pass
            except Exception as e:
                sonuc["adimlar"]["llm"] = {"passed": False, "hata": str(e)[:300]}
        sonuc["state"] = "passed" if all(a.get("passed") is not False for a in sonuc["adimlar"].values() if isinstance(a, dict)) else "failed"
    except Exception:
        sonuc["state"] = "failed"; sonuc["traceback"] = traceback.format_exc()[-4000:]
    sonuc["finished_at"] = int(time.time()); sonuc["sure_s"] = round(time.time() - baslangic, 1)
    sonuc["not"] = "Öz-test hiçbir WhatsApp mesajı göndermez; giden satırı yazmaz."
    yaz(sonuc_p, sonuc)
    log("öz-test", sonuc["state"], f"{sonuc['sure_s']} s")


# ───────────────────────── üretim ─────────────────────────
def satir_id(gelen_id: str, sira: int) -> str:
    return "out_" + hashlib.sha256(f"{gelen_id}|{sira}".encode()).hexdigest()[:24]


def giden_metin(gelen: dict, metin: str, sira: int, to: str | None = None, tur: str = "cevap") -> dict:
    return {"id": satir_id(gelen["id"], sira), "kind": "text", "to": to or gelen["sender"], "body": metin[:4000], "tur": tur,
            "inbound_id": gelen["id"], "seq": sira, "state": "pending", "wamid": None, "media_id": None, "attempts": 0,
            "error": None, "delivery_state": None, "created_at": int(time.time()), "updated_at": int(time.time())}


def giden_belge(gelen: dict, dosya: Path, ad: str, aciklama: str, sira: int, is_emri_no: str, revizyon: int, sha: str) -> dict:
    r = giden_metin(gelen, aciklama[:1000], sira, tur="belge")
    r.update(kind="document", file=str(dosya), filename=ad, mime="application/pdf", sha256=sha, is_emri_no=is_emri_no, revizyon=revizyon)
    return r


def _kes(m: str | None, n: int) -> str:
    m = " ".join(str(m or "").split())
    return m if len(m) <= n else m[:n - 1] + "…"


def _govde(m: str | None, n: int) -> str:
    """Etkileşimli mesaj gövdesi: satır sonları kalır (BK-10 F), satır içi boşluk sadeleşir, ardışık boş satır teke iner."""
    out: list[str] = []
    for s in str(m or "").splitlines():
        s = " ".join(s.split())
        if s or (out and out[-1]):
            out.append(s)
    m = "\n".join(out).strip()
    return m if len(m) <= n else m[:n - 1] + "…"


def giden_gorsel(gelen: dict, dosya: Path, ad: str, aciklama: str, sira: int, sha: str, is_emri_no: str | None = None,
                 revizyon: int | None = None) -> dict:
    """Plan görseli (PNG/JPEG ≤5 MB) satırı; altyazı ≤1024."""
    r = giden_metin(gelen, aciklama[:1024], sira, tur="gorsel")
    r.update(kind="image", file=str(dosya), filename=ad, mime="image/png" if str(ad).lower().endswith(".png") else "image/jpeg", sha256=sha,
             is_emri_no=is_emri_no, revizyon=revizyon)
    return r


def giden_etkilesim(gelen: dict, metin: str, sira: int, butonlar: list[tuple[str, str]] | None = None, liste: dict | None = None,
                    baglanti: dict | None = None, gorsel: dict | None = None, altbilgi: str | None = None, tur: str = "cevap",
                    is_emri_no: str | None = None, revizyon: int | None = None) -> dict:
    """Etkileşimli satır: butonlar [(id, başlık)] (≤3) | liste {"dugme", "bolumler": [{"baslik", "satirlar": [{"id","baslik","aciklama"}]}]} (≤10 satır)
    | baglanti {"metin", "url"}. gorsel: {"file","filename","sha256","mime"} başlık görseli (buton ve bağlantı mesajında). Sınırlar kesilerek uygulanır;
    feature.php gönderimden önce yeniden denetler. Gövde metni 'body'de de durur (panel ve yedek)."""
    r = giden_metin(gelen, metin[:WA_GOVDE], sira, tur=tur)
    i: dict = {"body": {"text": _govde(metin, WA_GOVDE)}}
    if altbilgi:
        i["footer"] = {"text": _kes(altbilgi, WA_ALTBILGI)}
    if liste:
        satir_sayisi = 0; bolumler = []
        for b in liste.get("bolumler") or []:
            rows = []
            for x in b.get("satirlar") or []:
                if satir_sayisi >= WA_LISTE_SATIR:
                    break
                rows.append({"id": str(x["id"])[:200], "title": _kes(x["baslik"], WA_SATIR_BASLIK), "description": _kes(x.get("aciklama") or "", WA_SATIR_ACIKLAMA)})
                satir_sayisi += 1
            if rows:
                bolumler.append({"title": _kes(b.get("baslik") or "Seçenekler", WA_SATIR_BASLIK), "rows": rows})
        i["type"] = "list"; i["action"] = {"button": _kes(liste.get("dugme") or "Seçenekleri gör", WA_BUTON_BASLIK), "sections": bolumler}
    elif baglanti:
        i["type"] = "cta_url"; i["action"] = {"name": "cta_url", "parameters": {"display_text": _kes(baglanti["metin"], WA_BUTON_BASLIK), "url": str(baglanti["url"])}}
    else:
        i["type"] = "button"
        i["action"] = {"buttons": [{"type": "reply", "reply": {"id": str(bid)[:256], "title": _kes(bas, WA_BUTON_BASLIK)}} for bid, bas in (butonlar or [])[:WA_BUTON]]}
    if gorsel and i["type"] in ("button", "cta_url"):
        i["header"] = {"type": "image", "file": str(gorsel["file"])}
        r.update(file=str(gorsel["file"]), filename=gorsel.get("filename") or Path(str(gorsel["file"])).name, sha256=gorsel.get("sha256"),
                 mime=gorsel.get("mime") or "image/png")
    r.update(kind="interactive", interactive=i, is_emri_no=is_emri_no, revizyon=revizyon)
    return r


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def bayi_tanimi(bayi: dict | None) -> str:
    """İE-08 8b M5 (D-06; iş emri M5 "bayinin hitabı, yoksa adı"): LLM bağlamında yalnız hitap, hitap yoksa ad; ikisi birden değil (veri
    en aza). Telefon numarası asla: ad numaraya düşmüşse yazılmaz, numara biçimli her şey maskelenir. Kayıtsız ya da boşsa ''."""
    b = bayi or {}
    hitap = maske_numaralar(str(b.get("hitap") or "").strip())[:40]
    if hitap:
        return f"bayinin hitabı: {hitap}"
    ad = str(b.get("ad") or "").strip()
    if not ad or ad == str(b.get("numara") or "") or ad.isdigit():
        return ""
    return f"bayinin adı: {maske_numaralar(ad)[:80]}"


def baglam_ozeti(k) -> str:
    d = k.d
    if d.get("asama") == "topluyor" and d.get("taslak"):
        t = d["taslak"]
        parca = [f"aşama: bilgi toplanıyor", f"taslak özeti: {t.get('ozet', '')}"]
        if t.get("katalog_kodu"): parca.append(f"katalog kodu: {t['katalog_kodu']}")
        if t.get("oda_programi"): parca.append(f"oda programı: {t['oda_programi']}")
        if d.get("son_soru_alani"): parca.append(f"bayiye sorulan son soru alanı: {d['son_soru_alani']}")
        y = (d.get("son_is_emri") or {}).get("yapi") or {}
        if y.get("sistem") == "celik":                                     # İE-08 A4: açık çelik plan ve uygulanmış değişiklikler (numara ve ad yok)
            parca.append(f"açık plan: çelik model {y.get('gosterim') or y.get('kod')}" + (f", uygulanan: {'; '.join(y['uygulanan'])}" if y.get("uygulanan") else ""))
        return "; ".join(parca)
    if d.get("asama") in ("onay_bekliyor", "uretildi") and d.get("son_is_emri"):
        ie = d["son_is_emri"]; y = ie.get("yapi") or {}
        celik = f", çelik model {y.get('gosterim') or y.get('kod')}" if y.get("sistem") == "celik" else ""      # İE-08: model kodu; numara ve ad yok (Z-08)
        if y.get("sistem") == "celik" and y.get("uygulanan"):            # A4: aynı projede birikmiş değişiklikler (LLM revizyonu doğru okusun)
            celik += f", uygulanan: {'; '.join(y['uygulanan'])}"
        return f"aşama: ön onay planı gönderildi ({ie.get('is_emri_no')}{celik}), bayinin onay/revizyon cevabı bekleniyor"
    return ""


def teknik_not(karar, talep, meta: dict, cizim: dict | None) -> str:
    p = [f"eylem={karar.eylem}", f"gerekçe={karar.gerekce}", f"niyet={talep.niyet}/{talep.guven}"]
    if meta.get("backend") != "manuel":
        p.append(f"LLM {meta.get('model')} {meta.get('girdi_token')}+{meta.get('cikti_token')} token {meta.get('sure_ms')} ms" + (" (tekrar)" if meta.get("tekrar") else ""))
    if cizim:
        p.append(f"çizim {cizim.get('sure_s')} s{' (genel motor' + (', perspektif ' + str(cizim.get('perspektif'))) + ')' if cizim.get('motor') == 'genel' else ''}, doğrulama {'geçti' if cizim.get('passed') else 'GEÇMEDİ'}")
        ek = cizim.get("ekler")
        if ek is not None:      # İE-04: aynı revizyondan türeyen ekler (görsel, IFC, 3D sayfası); üretilemeyen 'yok'
            p.append("ekler görsel " + ("var" if ek.get("gorsel") else "yok") + ", IFC " + ("var" if ek.get("ifc") else "yok")
                     + ", 3D " + ("bağlantı" if (ek.get("ucb") or {}).get("url") else ("sayfa" if ek.get("ucb") else "yok")))
    return "\n— teknik: " + " | ".join(p)


def katalog_nesnesi(settings: dict, kabul_edilmis: set | None = None):
    """İE-04: test adayları yalnız settings.test_adaylari true iken görünür (yerel); kalıcı mod kabul kümesini verir (K-A10)."""
    from beyin import katalog as KT
    return KT.Katalog(test_adaylari=bool(settings.get("test_adaylari")), kabul_edilmis=kabul_edilmis)


def isle(gelen: dict, settings: dict, k=None, cikarim: dict | None = None, proje_koku: Path | None = None, giden_bul=None,
         katalog=None, ek_kaydet=None, ara_gonder=None, kapida: bool = False) -> dict:
    """Bir gelen mesajı işler; giden satırlarını ve sonucu döndürür (kayda yazmaz — çağıran yazar: kanal/kalici.py).
    k verilirse konuşma o nesneden okunur (Postgres); verilmezse Beyin'in dosya tabanlı Konusma'sı (yalnız yerel koşum ve
    testler). cikarim verilirse ({"talep": …, "meta": …} ya da {"hata": …}) LLM çağrılmaz; proje_koku verilirse Motor çıktısı
    projects/ yerine oraya yazılır (kalıcı akış önce hazırlık klasörüne yazar, kayıtla birlikte yerine taşır).
    İE-04: gelen satırda reply_id varsa (buton ya da liste cevabı) LLM çağrılmaz; kimlik kanal/etkilesim.py ile çözülür
    (cikarim["etkilesim"] verilmişse o kullanılır). giden_bul(context_id) cevaplanan giden satırı verir (doğrulama için);
    None ise bu doğrulama yapılmaz. kapida: yazı Lokman'ın son kontroldeki düzeltmesidir (İE-50); bayinin adımları (başlık, form, özet) işlemez."""
    from beyin.konusma import Konusma
    from beyin.karar import karar_ver, plan_sonucu, PLAN_ONAYI, PLAN_URETIMI
    from motor import dxf_out
    import etkilesim as ET

    sender = gelen["sender"]; rol = gelen.get("role") or "bayi"; bayi = gelen.get("bayi")
    patron_mu = rol == "patron"
    satirlar: list[dict] = []; sira = 0
    sonuc = {"eylem": None, "gerekce": None}

    def ekle(metin: str, to: str | None = None, tur: str = "cevap"):
        nonlocal sira
        sira += 1; satirlar.append(giden_metin(gelen, metin, sira, to, tur))

    def ekle_satir(r: dict):
        nonlocal sira
        sira += 1; r["seq"] = sira; r["id"] = satir_id(gelen["id"], sira); satirlar.append(r)

    def patrona(metin: str, sablon: bool = False, is_emri_no: str | None = None):
        """Patron'a bildirim: metin satırı (pencere açıkken gider). İE-07: sablon=True ise ek bir Meta şablon satırı yazılır
        (yönlendirme, hata, dosya penceresi); gönderici pencere kapalıysa onu gönderir, açıksa 'sablon_gereksiz' yapar (P4)."""
        if patron_mu:
            return
        ekle(metin, "PATRON", "bildirim")
        if sablon:
            import sablonlar as S
            ekle_satir(S.patron_bildirim_satiri(gelen, sira + 1, bayi, is_emri_no, baslangic.get("son_no")))

    import adim as AD

    def adimda_dur(on: str) -> dict | None:
        """İE-50 (D-297): okunamayan mesajın cevabı: ne olduğu ve bulunulan adımın düğmesi. Altı adımlı akış kapalıysa None (bugünkü yol)."""
        du = AD.durak(k, katalog or katalog_nesnesi(settings)) if k is not None and AD.acik(settings) else None
        return adim_satiri(gelen, k, f"{on}\n\n{du['metin']}", du.get("form"), du.get("butonlar"), bayi, settings) if du else None

    baslangic: dict = {}                          # mesaj işlenmeden önceki taslağın son İş Emri no'su (yönlendirme taslağı siler)
    if k is not None and isinstance(getattr(k, "d", None), dict):
        baslangic["son_no"] = (k.d.get("son_is_emri") or {}).get("is_emri_no")
    kim = f"{(bayi or {}).get('ad') or gelen.get('name') or ''} ({maske(sender)})"
    reply_id = str(gelen.get("reply_id") or "")
    import sablonlar as S0
    if nasil_calisir_mesaji(gelen):
        reply_id = S0.BILGI_NASIL                 # BK-29 tur 6 (pano 206, D3): yazıyla "Nasıl çalışır?" düğmeyle aynı (LLM'siz; fiyat cevabı gidiyordu)
    if gelen.get("type") in GELEN_YAZILI and reply_id.startswith("dosya:") and S0.is_emri_no_gecerli(reply_id[len("dosya:"):]):
        # İE-07 P5: bayi "dosyalarınız hazır" şablonunun hızlı yanıt düğmesine bastı → Meta tarafında 24 saat penceresi açıldı.
        # LLM çağrılmaz, konuşma durumu değişmez; bayiye onaylı sabit cevap, Patron'a bildirim (metin + şablon, ekleme A).
        import sablonlar as S
        no = reply_id[len("dosya:"):][:60]
        ekle(S.BAYI_DOSYA_CEVABI)
        patrona(f"Portman: {kim} dosya penceresini açtı ({no}). Panelden dosyaları gönderebilirsiniz.", sablon=True, is_emri_no=no)
        sonuc.update(eylem="cevapla", gerekce="şablon cevabı: dosya penceresi açıldı", buton=reply_id, is_emri_no=no)
        return {"satirlar": satirlar, "sonuc": sonuc}
    if gelen.get("type") in GELEN_YAZILI and reply_id in (S0.BILGI_NASIL, S0.BILGI_HAZIR):
        # İE-08 8b M4: karşılama şablonunun "Nasıl çalışır?" düğmesi → kılavuz ve Talep formu; "bilgi hazır" şablonunun "Bilgiyi gönder" düğmesi →
        # sabit cevap + Patron'a bildirim (pencere açıldı, Patron panelden yazar). LLM çağrılmaz, konuşma durumu değişmez.
        if reply_id == S0.BILGI_NASIL:             # D-297: PDF yerine kılavuzun düğmesi (ayar `kilavuz.url`), sonra Talep formu
            if (ks := kilavuz_satiri(gelen, settings)) is not None:
                ekle_satir(ks)
            fs = talep_formu_sunusu(gelen, bayi, None, settings)   # İE-20 PR-2: aynı satır [Talep formu] düğmeli; PR-6: yapı tipine göre
            metin = AD.ILK_MESAJ if AD.acik(settings) else NASIL_TALEP.replace("yazabilirsiniz", "yazabilir ya da formu doldurabilirsiniz") if fs else NASIL_TALEP
            ekle_satir(form_satiri(gelen, metin, fs, settings)) if fs is not None else ekle(metin)
            sonuc.update(eylem="cevapla", gerekce="şablon cevabı: nasıl çalışır", buton=reply_id)
        else:
            ekle(S0.BAYI_BILGI_CEVABI)
            patrona(f"Portman: {kim} bilgi penceresini açtı. Panelden yazabilirsiniz.", sablon=True)
            sonuc.update(eylem="cevapla", gerekce="şablon cevabı: bilgi penceresi açıldı", buton=reply_id)
        return {"satirlar": satirlar, "sonuc": sonuc}
    form = gelen.get("form") if isinstance(gelen.get("form"), dict) else None    # İE-20 PR-2: talep ya da revizyon formunun cevabı
    medya = gorsel_acik(settings) and (gelen.get("type") in GORSEL_TURLERI      # İE-20: çizim okunur (kalıcı akış dosyayı indirip okur)
                                       or (form is not None and form.get("tur") == "talep" and bool(form.get("dosyalar"))))
    istek = "Talebinizi yazın ya da çizimini gönderin" if gorsel_acik(settings) else "Talebinizi yazın"
    if gelen.get("type") in KAYITLI_MEDYA:        # İE-49, İE-52: ses dinlenmez, video izlenmez; kayıt panelde ("indi" kaydını kalici.bir_is yazar)
        ad, cevap, iletildi, ne, indi_eki, inmedi_eki = KAYITLI_MEDYA[gelen["type"]]
        indi = bool(((cikarim or {}).get(ad) or {}).get("indi"))
        du = adimda_dur(cevap.split(" {istek}")[0] + (iletildi if indi and not patron_mu else ""))
        ekle_satir(du) if du else ekle(cevap.format(istek=istek) + (iletildi if indi and not patron_mu else ""))
        patrona(f"Portman: {kim} {ne} gönderdi. " + (indi_eki if indi else inmedi_eki))
        sonuc.update(eylem="cevapla", gerekce=ne, **{ad: "indi" if indi else "inmedi"})
        return {"satirlar": satirlar, "sonuc": sonuc}
    if isinstance(gelen.get("konum"), dict):      # İE-52: arsanın konumu; evin kaydına depo yazar (işle aynı işlemde)
        import konum as KO
        no = KO.evin_nosu(gelen, getattr(k, "d", None), giden_bul)
        if no:
            KO.tamamla(k.d, no)                   # konumu gelen evden onayda yeniden istenmez
        ekle(KO.KAYDEDILDI if no else f"{KO.KAYDEDILDI} {istek}; ön onay planını hazırlarım.")
        patrona(KO.PATRONA.format(kim=kim))
        sonuc.update(eylem="cevapla", gerekce="konum", konum=no or "evsiz")
        return {"satirlar": satirlar, "sonuc": sonuc, "konum": {"is_emri_no": no, **gelen["konum"], "mesaj_id": gelen["id"]}}
    if isinstance(gelen.get("kisi"), dict) and k is not None:     # İE-53: müşterinin kişi kartı
        import kisi as KS
        cevap, ad = KS.isle(k, gelen["kisi"])
        ekle(cevap)
        if ad:
            patrona(KS.PATRONA.format(kim=kim, ad=ad))
        sonuc.update(eylem="cevapla", gerekce="kişi kartı", kisi="kaydedildi" if ad else "okunamadı")
        return {"satirlar": satirlar, "sonuc": sonuc}
    if not medya and (gelen.get("type") not in GELEN_YAZILI or not ((gelen.get("text") or "").strip() or gelen.get("reply_id"))):
        from beyin.karar import ORNEK_METNI                # BK-28 (pano 196): çalışan örnekler, tek kaynak
        du = adimda_dur("Bu mesaj türünü okuyamıyorum." + ("" if patron_mu else " Gönderdiğiniz dosyayı Lokman Bey'e ilettim."))
        ekle_satir(du) if du else ekle(f"Şu an yalnız yazılı talepleri işleyebiliyorum. Talebinizi yazıyla iletirseniz (örn. {ORNEK_METNI}) ön onay planını hazırlarım."
             + ("" if patron_mu else " Gönderdiğiniz dosyayı Lokman Bey'e ilettim."))
        patrona(f"Portman: {kim} yazılı olmayan mesaj gönderdi (tür: {gelen.get('type')}). Panelden bakabilirsiniz.")
        sonuc.update(eylem="cevapla", gerekce="metin dışı mesaj")
        return {"satirlar": satirlar, "sonuc": sonuc}

    if k is None:
        k = Konusma(sender, KANAL / "durum")
    k.son_mesaj_id = gelen["id"]                  # seçenek seti kimliği bu mesajdan türer (aynı mesaj → aynı set)
    if katalog is None:
        katalog = katalog_nesnesi(settings)
    metin_kural = gelen.get("text") or ""
    kisi_karti, kart_asama = k.d.get("musteri_karti"), k.d.get("asama")          # İE-53: plana yazılmayı bekleyen kişi kartı; kapanan taslakla düşmez
    fc = None; form_on = ""
    if form is not None:
        fc = (cikarim or {}).get("form") or form_cikarimi(gelen, k.d, giden_bul)
        if fc is not None and fc.get("durum") not in ("talep", "standart"):
            return _form_cevabi(gelen, k, fc, sonuc, satirlar, ekle, patrona, kim)
        if form.get("tur") == "album" and katalog.aday(form["alanlar"]["kod"]) is None:      # İE-53: formda olup bayiye açılmamış ev
            import album
            ekle(album.SUNULMUYOR)
            patrona(album.SUNULMUYOR_PATRONA.format(kim=kim, ev=album.tam_ad(album.ev_bul(form["alanlar"]["kod"]))))
            sonuc.update(eylem="cevapla", gerekce="albüm: ev bayiye açık değil")
            return {"satirlar": satirlar, "sonuc": sonuc}
        if fc is not None and fc.get("durum") == "standart":
            pass                                      # D-148: çizim okumasının standart formu; `cizim_karari` işler (taslağa dokunulmaz)
        elif fc is not None and medya:
            fc, medya, form_on, cikarim = _form_okumasi(fc, cikarim, gelen, patrona, kim)
            if medya and form.get("form") == "celik":     # İE-20 PR-9: çizim esas; çelik formun standart dışı seçimleri plana işlenmez, söylenir
                import talep_formu as TF
                form_on = " ".join(x for x in (form_on.strip(), TF.celik_cizim_notu(form)) if x)
        if fc is not None and fc.get("durum") == "standart":
            pass
        elif fc is None:                              # revizyon formunun açıklaması okunur; dosyası Patron'a (işaretli plan otomatik okunmaz)
            if form.get("dosyalar"):
                patrona(f"Portman: {kim} revizyon formuna dosya ekledi; panelden bakabilirsiniz.")
        elif not medya:
            metin_kural = ""                          # formun özeti kural katmanına bayinin sözü diye gitmez
            if form.get("form") == "prefabrik":       # İE-20 PR-6: ölçü ve seçimler ön notta
                k.prefabrik_formu = {}                # `karar._form_izi` taslağa yazar
            if form.get("form") == "celik":           # İE-20 PR-9 (D-93): dış duvar 140 mm karkas formda seçildi
                import talep_formu as TF
                k.celik_formu = {"dis140": TF.celik_dis140(form),
                                 "kaplama": TF.celik_kaplamasi(form),                  # İE-20 PR-11 (D-97): çizime işlenen çatı kaplaması
                                 "anahtarlar": TF.celik_anahtarlari()}                # `karar._form_izi` taslağa yazar
            if form.get("dosyalar") and not form_on:
                patrona(f"Portman: {kim} talep formuna dosya ekledi (çizim okuması kapalı); panelden bakabilirsiniz.")
            k.d.pop("cizim_okuma", None)              # formla gelen talep açık çizim okumasının yerine geçer
            if k.d.get("son_soru_alani") == "cizim_okuma":
                k.d["son_soru_alani"] = None
            # bayinin görmediği taslağa karışmaz: taslaktan doldurulmamış form (`taslaga` yok) açık taslağı kapatır; "Revize et" denmiş
            # plan ya da katalog kodlu taslak varken de form yeni talep
            if k.d.get("asama") == "revizyon" or (k.d.get("asama") == "topluyor" and (not fc.get("taslaga")
                                                                                     or (k.d.get("taslak") or {}).get("katalog_kodu"))):
                k.sifirla(); k.not_dus("kural", "talep formu: önceki taslak kapandı, formdaki talep yeni talep")
    etk = None
    if gelen.get("reply_id"):
        etk = (cikarim or {}).get("etkilesim") or ET.coz(gelen, k.d, giden_bul)
        if not etk.get("gecerli"):
            # Eski ya da tanınmayan buton: hiçbir durum değişmez; bayiye güncel durum söylenir. (LLM çağrılmaz.)
            du = adimda_dur(AD.ESKI_DUGME)
            if du:
                etk = {**etk, "mesaj": du["body"]}
            k.not_dus("gelen", f"buton {etk.get('kimlik')}", {"niyet": "buton", "guven": "yuksek"})
            k.not_dus("kural", f"eski buton: {etk.get('neden')}")
            k.not_dus("giden", etk["mesaj"], {"eylem": "cevapla", "gerekce": "eski buton"})
            k.kaydet()
            teknik = f"— teknik: eylem=cevapla | gerekçe=eski buton: {etk.get('neden')} | kimlik={etk.get('kimlik')}" if (patron_mu and settings.get("patron_teknik_not", True)) else ""
            if du:
                ekle_satir(du)
                if teknik:
                    ekle(teknik)
            elif teknik and settings.get("mesaj_katmani"):
                ekle(etk["mesaj"]); ekle(teknik)
            else:
                ekle(etk["mesaj"] + ("\n" + teknik if teknik else ""))
            sonuc.update(eylem="cevapla", gerekce=f"eski buton: {etk.get('neden')}", buton=etk.get("kimlik"), asama=k.d.get("asama"))
            return {"satirlar": satirlar, "sonuc": sonuc}
        metin_kural = etk["metin"]
        if etk["tur"] == "yapi_form":
            s = yapi_formu_satiri(gelen, bayi, etk["secim"], settings)
            k.not_dus("gelen", f"buton {etk['kimlik']}", {"niyet": "buton", "guven": "yuksek"})
            k.not_dus("kural", etk["not"])
            k.not_dus("giden", s["body"], {"eylem": "cevapla", "gerekce": "açık plan varken talep formu"})
            k.kaydet()
            ekle_satir(s)
            sonuc.update(eylem="cevapla", gerekce="açık plan varken talep formu", buton=etk["kimlik"], asama=k.d.get("asama"))
            return {"satirlar": satirlar, "sonuc": sonuc}
    try:
        if etk is not None:
            from beyin.sema import Talep
            talep, meta = Talep.model_validate(etk["talep"]), {"backend": "etkilesim", "kimlik": etk["kimlik"], "tur": etk["tur"]}
        elif fc is not None and fc.get("durum") == "standart":     # D-148: standart formu, LLM'siz (`cizim_karari` → `_cizim_standart`)
            from beyin.sema import Talep
            talep, meta = Talep(niyet="diger", guven="yuksek", ozet="standart formu"), {"backend": "form", "tur": "standart"}
        elif fc is not None and not medya:            # İE-20 PR-2: talep formu, LLM'siz
            from beyin.sema import Talep
            talep, meta = Talep.model_validate(fc["talep"]), {"backend": "form", "tur": "talep"}
        elif medya:                                 # İE-20: okuma kalıcı akışta yapıldı (`gorsel_oku`); talep yalnız kayıt için
            from beyin.sema import Talep
            g = (cikarim or {}).get("gorsel") or {"durum": "dosya_yok"}
            if g.get("durum") == "hata":
                raise CikarimHatasi(f"çizim okunamadı: {g.get('hata')}")
            talep = Talep(niyet="yeni_talep", guven="orta", ozet="bayi çizim gönderdi")
            meta = {"backend": "gorsel", **{a: g.get(a) for a in ("model", "girdi_token", "cikti_token", "sure_ms", "cagri")}}
        elif cikarim is not None:
            if cikarim.get("hata"):
                raise CikarimHatasi(cikarim["hata"])
            from beyin.sema import Talep
            talep, meta = Talep.model_validate(cikarim["talep"]), dict(cikarim.get("meta") or {})
        else:
            talep, meta = cikar(gelen, settings, k)
    except Exception as e:
        hata = maske_numaralar(str(e))[:320] if isinstance(e, CikarimHatasi) else maske_numaralar(f"{type(e).__name__}: {str(e)}")[:300]
        ekle(("Çiziminizi şu an okuyamadım" if medya else "Mesajınızı şu an işleyemedim") + "; Lokman Bey'e iletiyorum, en kısa sürede dönüş yapılacak.")
        patrona(f"Portman: {kim} " + ("çizimi okunamadı (okuma hatası); dosya panelde." if medya else "mesajı işlenemedi (çıkarım hatası).")
                + f" Mesaj: \"{maske_numaralar(gelen.get('text') or '')[:300]}\"", sablon=True)
        sonuc.update(eylem="hata", gerekce="çıkarım hatası", hata=hata)
        return {"satirlar": satirlar, "sonuc": sonuc, "hata": hata}

    if kisi_karti:
        import kisi as KS
        k.d["musteri_karti"] = kisi_karti
        talep = KS.talebe_yaz(talep, k.d)
        kisi_karti = k.d.get("musteri_karti")
    if form is not None and form.get("tur") == "album" and k.d.get("cati_adimi"):
        _album_cati_adiminda(k, katalog, form["alanlar"]["kod"])
    d0 = _anlik(k.d)                               # İE-08 A4 "hak düşmez": çelik çizim düşerse konuşma bu duruma döner
    pu_kayit = None
    pu_ayar = settings.get("plan_uretimi") or {}
    k.plan_uretimi = bool(pu_ayar.get("acik"))       # İE-14 (D-18): kapalıysa uyan-yok dalı bugünkü davranış
    k.yarim_pano = bool((settings.get("yarim_pano") or {}).get("acik"))   # İE-39 PR-2 (D-90): kapalıysa bugünkü yol
    k.llm_golge = None
    k.banka_germe = bool((settings.get("banka_germe") or {}).get("acik")) and okuma_modu(settings.get("llm_once_revizyon") or {}) == "acik"
    import standart_adimi as SA                      # İE-50 (D-277): onaydan sonra Standartlar formu, özet, teklif isteği
    k.standart_adimi_acik = not kapida and SA.acik(settings) and form_kimligi(settings, "standart") is not None      # kapalıysa bugünkü yol
    k.adim_durumu = SA.durum_cevabi(k.d)
    k.standart_yazi = SA.standart_yazisi()           # İE-50: "neler dahil" sorusunun cevabı (formun standartları)
    import menu as MN
    k.cizim_yazi = MN.CIZIM_IST if gorsel_acik(settings) else MN.CIZIM_KAPALI      # "elden çizim atsam okuyabiliyor musun"
    k.adimli = AD.acik(settings) and not kapida      # D-297: altı adımlı akış (kanal/adim.py); kapalıysa hiçbir metin değişmez
    k.istek_notu = SA.acik(settings)                 # İE-50: yapılamayan istek akışı durdurmaz, not edilir (Lokman, 26 Aralık 2026 20:34:42)
    import ayarlar as AY
    import onay_kapisi as OK                         # İE-50: "Teklif iste"den sonra plan önce Lokman'a gider
    k.onay_kapisi_acik = OK.acik(settings)
    k.oncelik_sorulmaz = AY.acik_mi(settings, "kayan_kart")   # İE-50 (Lokman, 26 Aralık 2026 21:03: "yeni özellikler
                                                                                    # kalsın eskiler karışıklık olmasın"): evler hemen gelir
    son0 = k.d.get("son_is_emri") or {}
    # D-101: revizyon (prefabrik ve çelik) talebin numarasını taşır. O numaranın sıradaki revizyon klasörü doluysa (kaydı yazılamamış yarım bir
    # işin klasörü; `kalici._yerlestir` üzerine yazmaz ve iş sıraya geri dönerdi) bu iş yeni numara alır: iş aynı klasörde dönüp durmaz.
    k.yeni_numara = bool(son0.get("is_emri_no")) and \
        (KANAL / "projects" / str(son0["is_emri_no"]) / f"r{int(son0.get('revizyon') or 0) + 1:02d}").exists()
    son_y0 = son0.get("yapi") or {}                               # gölge kıyası karar öncesi açık plana karşı
    okuma_k = None
    sk = None
    if not medya:
        def cizim_plani():
            return _cizim_plani(gelen, settings, k, katalog, bayi, proje_koku)
        sk = (AD.karar(gelen, k, etk, metin_kural, katalog, bayi, cizim_plani) if k.adimli else None) \
            or SA.karar(gelen, k, talep, etk, metin_kural, katalog, bayi, cizim_plani)
    gk = sk or cizim_karari(gelen, settings, k, talep, etk, medya, cikarim, katalog, bayi, proje_koku, ek_kaydet)    # İE-20; None: bugünkü yol
    if gk is not None:
        karar, cizim_ek = gk
        sonuc["cizim_okuma"] = cizim_ek.get("kayit")
    else:
        cizim_ek = {}
        k.llm_yeni_plan, k.llm_degisiklik = llm_once_revizyon(k, talep, gelen, etk, cikarim, settings, katalog, ek_kaydet)
        for a, v in (("plan_duzenleme", k.llm_yeni_plan), ("llm_degisiklik", k.llm_degisiklik)):
            if v is not None:
                sonuc[a] = {b: v.get(b) for b in ("durum", "cagri", "girdi_token", "cikti_token", "hata")}
        karar = karar_ver(talep, k, bayi, katalog, metin=metin_kural)
        if getattr(k, "llm_golge", None) is not None:        # r3 P4: kararı etkilemez; kayıt (göç 008) ve iş sonucu
            from beyin import numara as _nm
            okuma_k = okuma_kiyasi(son_y0, _nm.maskele((gelen.get("text") or "").strip()), katalog, k.llm_golge)
            if okuma_k:
                okuma_k.update(is_emri_no=son0.get("is_emri_no"), rev=son0.get("revizyon"))     # okunan plan (inceleme C8), bu işin ürettiği değil
                sonuc["okuma_kiyasi"] = {"sinif": okuma_k["sinif"], "cagri": okuma_k["cagri"]}
    adim = (sk[1] if sk is not None else {})          # {"sunum": form | ozet, "teklif": True, "ilk": …}
    if sk is None and karar.gerekce == PLAN_ONAYI and k.standart_adimi_acik and SA.prefabrik_mi(k.d):
        adim = {**SA.baslat(k, katalog, satir_id(gelen["id"], 0)[4:16]), "ardindan": True}     # önce onayın cevabı, sonra form ya da özet
    yon: dict = {}                                    # D-297: adımın başlığı ve cevapla giden form
    if k.adimli:
        if AD.cati_degisti(k, karar, son0, bool(d0.get("cati_adimi"))):      # Adım 4: çatı seçildi; plan yeniden onaya gitmez, özet gelir
            adim = AD.cati_sonrasi(k, karar, katalog, SA.baslat(k, katalog, satir_id(gelen["id"], 0)[4:16]))
        else:
            yon = AD.yaz(k, karar, katalog, None if etk is not None or form is not None else gelen.get("text"), sk is not None,
                         ozette=adim.get("sunum") == "ozet", niyet=talep.niyet or "")
    if karar.gerekce == PLAN_URETIMI and k.d.get("plan_istegi"):
        # İE-14: bayiye önce "hazırlıyorum", sonra üretim (LLM, en çok 3 çağrı; sonuç iş satırına yazılır, yeniden denenen iş çağırmaz),
        # yeni planın kartı ve seçenek seti (`karar.plan_sonucu`). Üretim düşerse "uygulayamadım" + Patron.
        erken = ara_gonder(karar.mesaj) if ara_gonder is not None else None   # kalıcı akış: üretimden önce yazılır, hemen gider (C7)
        if erken:
            satirlar.append({**erken, "erken": True})           # kayıtta; isi_bitir yinelemez, ajan sırası (1..n) değişmez
        else:
            ekle(karar.mesaj)
        plan_talep = k.d["plan_istegi"]["talep"]
        pu = (cikarim or {}).get("plan_uretimi")
        if pu is None:
            pu = plan_uret(k.d["plan_istegi"]["talep"], pu_ayar)
            if ek_kaydet is not None:
                ek_kaydet("plan_uretimi", pu)
        kartlar = []
        if pu.get("durum") == "gecerli":                    # r3: en çok 2 yeni plan; her birinin kartı ve doğrulama raporu (bayiye gitmez)
            for i, a in enumerate((pu.get("adaylar") or [pu])[:2]):
                kart = plan_karti(a.get("tanim"), gelen, proje_koku, i + 1)
                kartlar.append(kart)
                a["dogrulama"] = plan_dogrulamasi(a, kart)
        karar = plan_sonucu(k, katalog, pu, kartlar)
        sonuc["plan_uretimi"] = {a: pu.get(a) for a in ("durum", "cagri", "girdi_token", "cikti_token", "hata", "model", "yol", "puan", "sure_ms")}
        sonuc["plan_uretimi"]["adaylar"] = [{"yol": a.get("yol"), "puan": a.get("puan")} for a in pu.get("adaylar") or []]
        sonuc["plan_uretimi"]["basamaklar"] = [d.get("basamak") for d in pu.get("denemeler") or []]
        from beyin import plan_uretici as PU
        kodlar = [u["kod"] for u in k.d.get("uretilen_planlar") or []] if karar.eylem == "secenek" else []
        kayit = PU.kayit({"cagri": 0, "girdi_token": 0, "cikti_token": 0, **pu}, plan_talep, "kanal")
        for x, a, kod_ in zip(kayit["adaylar"], pu.get("adaylar") or [], kodlar + [None] * 2):
            x["kod"] = kod_
            x["dogrulama"] = a.get("dogrulama")
        pu_kayit = {**kayit, "plan_kodu": kodlar[0] if kodlar else None}                # göç 007 kaydı
    if kisi_karti:                                 # İE-53: kart, yeni planı çizilene kadar bekler; bayinin iptal ettiği taslakla düşer
        k.d.pop("musteri_karti", None)
        yeni_plan = karar.eylem == "is_emri" and (karar.is_emri or {}).get("is_emri_no") != son0.get("is_emri_no")
        if not yeni_plan and not (kart_asama == "topluyor" and k.d.get("asama") == "bos"):
            k.d["musteri_karti"] = kisi_karti
    if etk is not None:
        sonuc["buton"] = etk["kimlik"]
    if karar.kullanilan_talep:      # D-01: bayi "yeni"/"değişiklik" diye cevap verdi; işlenen, bekletilen mesajın talebidir
        talep = type(talep).model_validate(karar.kullanilan_talep)
    sonuc.update(eylem=karar.eylem, gerekce=karar.gerekce, niyet=talep.niyet, guven=talep.guven, katalog_kodu=talep.katalog_kodu,
                 varyantlar=[v.tur for v in talep.varyantlar], ozet=talep.ozet, llm=meta, asama=k.d.get("asama"))
    cizim = None
    if karar.eylem == "is_emri" and karar.is_emri:
        ie = karar.is_emri; no = ie["is_emri_no"]; rev = int(ie.get("revizyon", 1))
        hedef = (Path(proje_koku) if proje_koku else KANAL / "projects") / no / f"r{rev:02d}"
        t0 = time.time()
        motor_adi, uret_fn = motor_sec(ie)                      # İE-08 (D-08): zarfın yapi.sistem'i motoru seçer; çağrı anında
        try:
            m = uret_fn(ie, hedef)
            v = oku(hedef / "validation.json", {}) or {}
            cizim = {"motor": motor_adi, "sure_s": round(time.time() - t0, 1), "passed": v.get("passed") is True and bool(m.get("pdf")),
                     "errors": [maske_numaralar(str(x)) for x in (v.get("errors") or [])[:5]],
                     "pdf": str(hedef / m["pdf"]) if m.get("pdf") else None, "dxf": str(hedef / m["dxf"]) if m.get("dxf") else None,
                     "pdf_sha256": m.get("pdf_sha256"), "dxf_sha256": m.get("dxf_sha256"), "warnings": m.get("warnings")}
            if motor_adi == "genel":                            # bayiye giden PDF adı prefabrikle aynı biçimde; kural seti ve perspektif kayda
                cizim["pdf_ad"] = f"Portman_{no}_r{rev:02d}.pdf"; cizim["set"] = Path(str(m.get("set") or "")).name or None
                cizim["perspektif"] = (v.get("perspektif") or {}).get("durum")
            if cizim["passed"] and settings.get("mesaj_katmani"):
                cizim["ekler"] = ekler_uret(ie, hedef, v, settings, m)   # İE-04: aynı İş Emri'nden bayi görseli, IFC ve 3D sayfası
        except Exception as e:
            hedef.mkdir(parents=True, exist_ok=True)
            yaz(hedef / "failure.json", {"traceback": maske_numaralar(traceback.format_exc()[-6000:]), "failed_at": int(time.time())})
            cizim = {"motor": motor_adi, "sure_s": round(time.time() - t0, 1), "passed": False, "errors": [maske_numaralar(f"{type(e).__name__}: {str(e)[:300]}")]}
        sonuc["is_emri_no"] = no; sonuc["revizyon"] = rev; sonuc["cizim"] = cizim
        if motor_adi == "genel" and not cizim["passed"]:
            _dusen_klasoru_ayir(hedef, cizim)                   # D-101: düşen çizim rNN klasörünü tutmaz; aynı istek aynı numarayla rNN olur
            return _cizim_hatasi(k, d0, karar, talep, meta, cizim, ie, settings, sonuc, satirlar, ekle, patrona, kim, patron_mu)
    if fc is not None and not medya and not form_on and (form or {}).get("form") == "prefabrik":
        import talep_formu as TF                  # İE-20 PR-6: ölçü ve standart dışı seçimler ön notta (yönlendirme ve plan metni ölçüyü kendisi söyler)
        form_on = TF.olcu_notu(form, olcu=karar.eylem not in ("yonlendir", "is_emri"), secim=not (k.adimli and karar.eylem in ("is_emri", "secenek")))
    if fc is not None and not medya and (form or {}).get("form") == "celik":
        import talep_formu as TF                  # İE-20 PR-9: m²'den hesaplanan kenar ve standart dışı seçimler ön notta. Plan bu mesajda
        # çıktıysa (`is_emri`) dış 140'ın çizime işlenip işlenmediğini plan metni söyler (`karar._celik_is_emri_uret`); ön not söz vermez.
        form_on = " ".join(x for x in (form_on.strip(), TF.celik_notu(form, cizim=karar.eylem not in ("yonlendir", "is_emri"))) if x)
    if form_on and not medya and len(form_on.strip() + " " + karar.mesaj) > WA_GOVDE:
        ekle(form_on.strip()); form_on = ""       # İE-20 PR-6: ön not gövdeye sığmıyorsa ayrı satır (seçenek mesajı kesilmez)
    metin = ("" if medya or not form_on else form_on.strip() + " ") + karar.mesaj   # çizim yolunda ön not ayrı satır (teyit gövdesi sınırlı)
    if form is not None:
        sonuc["form"] = {"tur": form.get("tur"), "durum": (fc or {}).get("durum") or "okundu", "dosya": len(form.get("dosyalar") or [])}
        if fc is not None and not medya and (fc.get("talep") or {}).get("ozel_istekler") and karar.eylem in ("is_emri", "secenek"):
            metin += "\n\n" + FORM_NOTU
    # PDF başlığındaki özet: soru düğmesinin cevabıysa ("kısa cevap: 2") talebin özeti (kapanış incelemesi 13.10)
    ozet_baslik = ((k.d.get("taslak") or {}).get("ozet") or "") if meta.get("tur") == "soru" else (talep.ozet or "")
    if karar.is_emri and ((karar.is_emri.get("yapi") or {}).get("bu_revizyon") or (karar.is_emri.get("talep") or {}).get("metin_koddan")):
        # BK-09 M1: çelikte değişiklik uygulandıysa; İE-14: yeni planda istek uygulanamadı ya da zaten vardı (bilgiyle yeniden çizim)
        ozet_baslik = (karar.is_emri.get("talep") or {}).get("metin") or ""          # LLM özeti değil, kodun okuması ("Uygulanan: …")
    if cizim and not cizim["passed"]:
        metin = plan_hazir_sozsuz(metin)          # BK-80: plan gitmiyorsa "plan hazır, ektedir" sözü de gitmez
        if adim.get("sunum") == "ozet":           # İE-50: çizilemeyen planın özeti gitmez; seçimler durur, bayi formu yeniden gönderebilir
            metin = ""
            k.d["standart_adimi"]["durum"] = "form"
    if yon.get("baslik") and karar.eylem != "secenek" and metin.strip():
        metin = f"{yon['baslik']}\n{metin.strip()}"
    if patron_mu:
        metin = metin.replace("Bu konuyu Lokman Bey'e iletiyorum; en kısa sürede dönüş yapılacak.", "Bu talep şu an otomatik karşılanamıyor (Patron modu: ayrıca bildirim gönderilmez).")
    teknik = teknik_not(karar, talep, meta, cizim) if (patron_mu and settings.get("patron_teknik_not", True)) else ""
    if teknik and not settings.get("mesaj_katmani"):
        metin += teknik; teknik = ""          # katman kapalı: v1.2 ile aynı tek metin
    # ── İE-04: satır türü karara göre; yalnız settings.mesaj_katmani açıkken (hosting v1.3). Kapalıyken bugünkü metin + PDF.
    # Metin yolu her zaman kalır (buton yalnız kısayoldur).
    katman = bool(settings.get("mesaj_katmani"))
    if medya and form_on:                         # İE-20 PR-2: formdaki not çizim yolunda otomatik işlenmez
        ekle(form_on)
    if cizim_ek.get("on_metin"):                  # İE-20: okumanın varsayımları gövdeye sığmadı; düğmeli mesajdan önce ayrı metin
        ekle(cizim_ek["on_metin"])
    butonlar = [(b["id"], b["baslik"]) for b in (karar.butonlar or [])] or \
               ([tuple(x) for x in SORU_BUTONLARI[karar.soru_alani]] if karar.eylem == "sor" and karar.soru_alani in SORU_BUTONLARI else [])
    if not butonlar and k.istek_notu and karar.eylem == "sor" and karar.soru_alani == "oda_programi" and form is None and (etk or {}).get("tur") != "yapi":
        butonlar = oda_dugmeleri(k.d.get("taslak") or {})      # İE-50: "Kaç oda?" sorusunun cevabı oda düğmesidir, yapı tipi düğmesi değil
    if not katman:
        butonlar = []
    if karar.eylem == "secenek" and karar.secenek_seti and not katman:
        ekle(metin + "\n\nSeçmek için kodunu yazın.")
        sonuc["secenek_seti"] = {"id": karar.secenek_seti["id"], "adaylar": [a["kod"] for a in karar.secenek_seti["adaylar"]]}
    elif karar.eylem == "secenek" and karar.secenek_seti:
        ss = secenek_satirlari(gelen, karar, katalog, metin, proje_koku, settings)
        if yon.get("baslik"):
            AD.basina(ss[0], yon["baslik"])
        for r in ss:
            ekle_satir(r)
        kart_son_yeri(k, proje_koku)
        sonuc["secenek_seti"] = {"id": karar.secenek_seti["id"], "adaylar": [a["kod"] for a in karar.secenek_seti["adaylar"]]}
    elif karar.gerekce == PLAN_YENIDEN_GEREKCE:
        # bayi deneyimi tur 3 (S19, S20): son planın görseli ve PDF'i yeniden; dosya bulunmazsa bayiye ve Patron'a söylenir
        ys = plan_yeniden_satirlari(gelen, k, metin, proje_koku, katman, AD.pdf_adi(k.d["son_is_emri"], katalog) if k.adimli else None)
        if ys:
            for r in ys:
                ekle_satir(r)
        else:
            ekle(PLAN_YENIDEN_YOK)
            patrona(f"Portman: {kim} planın dosyalarını yeniden istedi; dosya bulunamadı "
                    f"({(k.d.get('son_is_emri') or {}).get('is_emri_no')}). Panelden gönderebilirsiniz.")
    elif cizim and cizim["passed"] and not katman:
        ekle(ek_sozu(metin, gorsel_var=False))
        ad = cizim.get("pdf_ad") or Path(cizim["pdf"]).name
        ekle_satir(giden_belge(gelen, Path(cizim["pdf"]), ad, f"{sonuc['is_emri_no']} r{sonuc['revizyon']:02d} · ÖN ONAYA SUNULAN TASLAK · {ozet_baslik}".strip(),
                               0, sonuc["is_emri_no"], sonuc["revizyon"], cizim["pdf_sha256"]))
    elif cizim and cizim["passed"]:
        ekler = cizim.get("ekler") or {}
        no, rev = sonuc["is_emri_no"], sonuc["revizyon"]
        gorsel = ekler.get("gorsel")
        if adim.get("onaysiz"):                         # D-297: çatı seçildi; planın onayı özetteki "Teklif iste"dir
            ekle_satir(giden_gorsel(gelen, Path(gorsel["file"]), gorsel["filename"], metin, 0, gorsel["sha256"], no, rev) if gorsel
                       else giden_metin(gelen, metin, 0))
        else:
            ekle_satir(giden_etkilesim(gelen, ek_sozu(metin, gorsel_var=bool(gorsel)), 0,
                                       butonlar=butonlar if adim.get("sunum") == "ozet" else [(f"o:{no}:{rev}", "Onayla"), (f"r:{no}:{rev}", "Revize et")],
                                       gorsel=gorsel, altbilgi=f"{no} r{rev:02d}", is_emri_no=no, revizyon=rev))
        ad = AD.pdf_adi(karar.is_emri, katalog) if k.adimli else cizim.get("pdf_ad") or Path(cizim["pdf"]).name
        ekle_satir(giden_belge(gelen, Path(cizim["pdf"]), ad, f"{no} r{rev:02d} · ÖN ONAYA SUNULAN TASLAK · {ozet_baslik}".strip(),
                               0, no, rev, cizim["pdf_sha256"]))
        if (eg := ekler.get("etiketli")):            # BK-88 (D-163): düzeltme için etiketli plan
            ekle_satir(giden_gorsel(gelen, Path(eg["file"]), eg["filename"], eg["altyazi"], 0, eg["sha256"], is_emri_no=no, revizyon=rev))
        ucb = ekler.get("ucb")
        if ucb and ucb.get("url"):                  # İE-21: rehberin "3D'yi aç" düğmesi (metin kanal/sablonlar.py)
            import sablonlar as S
            ekle_satir(giden_etkilesim(gelen, S.ucb_metni(no, rev), 0, baglanti={"metin": S.UCB_DUGME, "url": ucb["url"]},
                                       tur="cevap", is_emri_no=no, revizyon=rev))
        # ucb_taban_url boşsa ya da yayın dizini yoksa 3D sayfası yalnız kayıtta (revizyonlar.ekler) durur; bayiye söz veren mesaj gönderilmez
    elif adim.get("sunum") == "ozet" and not cizim and not adim.get("ardindan"):      # İE-50: plan aynı, özet planın görseliyle
        ekle_satir(ozet_satiri(gelen, k, metin, proje_koku, katman))
    elif adim.get("sunum") == "form" and not adim.get("ardindan") and k.standart_adimi_acik:     # İE-50: "Özellikler" düğmesi
        ekle_satir(standartlar_satiri(gelen, k, metin, settings))
        sonuc["form_sunuldu"] = "standart"
    elif adim.get("liste") and katman:                          # D-297: "Neyi değiştirelim?" ve pencere listesi
        ekle_satir(giden_etkilesim(gelen, metin, 0, liste=adim["liste"]))
    elif adim.get("standart_iz"):                               # D-297: plan onay beklerken özellikler
        import talep_formu as TF
        no, rev = _form_plani(k.d)
        ekle_satir(giden_form(gelen, metin, 0, "standart", settings, TF.standart_tokeni(adim["standart_iz"]), {}, is_emri_no=no, revizyon=rev))
        sonuc["form_sunuldu"] = "standart"
    elif yon.get("form_gider") or adim.get("form_gider"):       # D-297: okunamayan söz; bulunulan adımın formu
        ekle_satir(adim_satiri(gelen, k, metin, yon.get("form_gider") or adim["form_gider"], None, bayi, settings))
    elif k.adimli and adim.get("ardindan") and not cizim:       # D-297: onayın ayrı cevabı yok; form ya da özet hemen gelir (aşağıda)
        if (ek_soz := AD.onay_eki(karar.mesaj)):
            ekle(ek_soz)
    elif cizim and not metin:                                   # BK-80: plan geçmedi, karar metninde "hazır" sözünden başka bir şey yok
        pass
    elif butonlar and karar.soru_alani == "okuma" and len((k.d.get("okuma_bekleyen") or {}).get("adaylar") or []) == 2:
        # İE-08 A4: "1 / 2 / Hiçbiri" — iki okuma tek görselde numaralı (görsel üretilemezse düğmeler metinle gider; akış durmaz).
        # "Görselde işaretledim" cümlesi yalnız görsel gerçekten giderse (kapanış incelemesi 13.10)
        g = okuma_gorseli(gelen, k.d["okuma_bekleyen"], proje_koku)
        ekle_satir(giden_etkilesim(gelen, metin + (" Görselde 1 ve 2 ile işaretledim." if g else ""), 0, butonlar=butonlar, gorsel=g,
                                   altbilgi="1, 2 ya da Hiçbiri"))
    elif cizim_ek.get("gorsel") and butonlar:                  # İE-20: okunan yerleşimin görseli + [Doğru] [Düzelt]
        ekle_satir(giden_etkilesim(gelen, metin, 0, butonlar=butonlar, gorsel=cizim_ek["gorsel"], altbilgi="Düğmeyle ya da yazarak cevaplayın"))
    elif cizim_ek.get("gorsel") and katman:                     # İE-20: soru ya da çizilemezlik: görsel + altyazı
        g = cizim_ek["gorsel"]
        ekle_satir(giden_gorsel(gelen, Path(g["file"]), g["filename"], metin, 0, g["sha256"]))
    elif butonlar and len(butonlar) > WA_BUTON:                 # BK-29 PR-2: 3'ten çok kısa cevap (oda, pencere) liste olarak
        ekle_satir(giden_etkilesim(gelen, metin, 0, liste={"dugme": "Seçenekler", "bolumler": [
            {"baslik": "Seçenekler", "satirlar": [{"id": bid, "baslik": bas} for bid, bas in butonlar]}]}))
    elif butonlar:
        ekle_satir(giden_etkilesim(gelen, metin, 0, butonlar=butonlar))
    elif katman and (fs := form_sunusu(gelen, karar, k, bayi, settings, metin)) is not None:     # İE-20 PR-2: aynı metin + form düğmesi
        if (etk is not None and etk.get("tur") == "yapi" and karar.eylem == "sor" and karar.soru_alani in YAPI_DAVET_SORULARI
                and fs[0] in YAPI_FORM_METNI):
            metin = YAPI_FORM_METNI[fs[0]]        # İE-20 PR-6: yapı tipi düğmesinden sonra "kaç oda?" yerine formun daveti
        if k.istek_notu and fs[0] == "yapi_sor":                 # İE-50: aynı iki düğme her soruda yinelenmez (Lokman, 26 Aralık 2026 21:00)
            k.d["yapi_dugmesi_zamani"] = time.time()
            k.kaydet()
        ekle_satir(form_satiri(gelen, metin, fs, settings))
        sonuc["form_sunuldu"] = fs[0]
    else:
        ekle(metin)
    if (cikarim or {}).get("erken_form"):          # İE-50: form okuma sürerken gitti (`erken_standart_formu`)
        sonuc["form_sunuldu"] = "standart"
        if (celik_notu := erken_formu_bagla(gelen, k)):
            ekle(celik_notu)
    elif medya and form is None and katman and (sf := standart_formu_satiri(gelen, k, settings)) is not None:
        ekle_satir(sf)                            # D-148: çizim gelince standart formu (okumanın cevabından sonra)
        sonuc["form_sunuldu"] = "standart"
    if cizim and not cizim["passed"] and adim.get("ardindan"):
        adim = {}                                               # çizilemeyen planın formu ve özeti gitmez
        k.d["standart_adimi"]["durum"] = "form"
    if adim.get("ardindan") and adim["sunum"] == "form":        # İE-50 (D-277): onayın cevabından sonra Standartlar formu
        ekle_satir(standartlar_satiri(gelen, k, SA.FORM_METNI, settings))
        sonuc["form_sunuldu"] = "standart"
    elif adim.get("ardindan"):                                  # bayi özellikleri daha önce seçti: doğrudan özet
        ekle_satir(ozet_satiri(gelen, k, adim["metin"], proje_koku, katman))
    teklif_istendi = False
    if adim.get("ardindan") or adim.get("teklif"):
        import sablonlar as S
        kod = S.bayi_kodu(bayi, sender)
        if adim.get("teklif") and k.onay_kapisi_acik:
            teklif_istendi = True                     # Lokman'a kontrol mesajını `onay_kapisi.teklif_kancasi` yazar (kalıcı akış)
        elif adim.get("teklif"):
            patrona(SA.teklif_bildirimi(k.d, katalog, kod), sablon=True, is_emri_no=_form_plani(k.d)[0])
        elif adim.get("ilk") and not (k.adimli and k.onay_kapisi_acik):      # kapı açıkken plan Lokman'a "Teklif iste" ile bir kez gider
            patrona(SA.onay_bildirimi(k.d, kod))
    if adim:
        sonuc["standart_adimi"] = (k.d.get("standart_adimi") or {}).get("durum")
    if cizim_ek.get("patrona"):
        patrona(cizim_ek["patrona"])
    if getattr(k, "patrona_soru", None):             # İE-50: cevabı kayıtta olmayan soru ya da geciken iş (`beyin/soru_cevap.py`)
        patrona(f"Portman: {kim} soruyor: \"{maske_numaralar(k.patrona_soru)[:300]}\". Panelden cevaplayabilirsiniz.", sablon=True)
    if teknik:
        ekle(teknik.strip())
    if cizim and not cizim["passed"]:
        ekle("Ön onay planı otomatik doğrulamadan geçmedi; Lokman Bey'e iletiyorum, en kısa sürede dönüş yapılacak.")
        patrona(f"Portman: {kim} için {sonuc['is_emri_no']} çizimi doğrulamadan geçmedi: {'; '.join(cizim['errors'])[:400]}")
    from beyin.karar import KURALA_UYMADI
    if KURALA_UYMADI in (karar.gerekce or "") and karar.eylem != "yonlendir":
        # Lokman 16.10 (canlı deneme G): kurallara uymayan istek konuşmayı kapatmaz; bayi planı onaylayabilir, Patron elle yardım için bilgilenir.
        # Kararın yoluna bağlı (geometri hakemi: LLM sonucuna bakmak, karar yeni plan dalına girmese de bilgi gönderiyordu; kısmi başarı kapsam dışı)
        patrona(f"Portman bilgi: {kim} — yeni plan revizyonunda kurallara uymayan istek otomatik uygulanmadı; konuşma açık, plan onaylanabilir. "
                f"Mesaj: \"{maske_numaralar(gelen.get('text') or '')[:300]}\"", sablon=True, is_emri_no=sonuc.get("is_emri_no"))
    if karar.eylem == "yonlendir":
        model = katalog.bul(talep.katalog_kodu) if talep.katalog_kodu else None
        model_notu = f" Katalog notu ({model['code']}): {model['not']}" if model and model.get("not") else ""   # D-07: yalnız Patron'a
        patrona(f"Portman yönlendirme: {kim} — {karar.gerekce}.{model_notu} Mesaj: \"{maske_numaralar(gelen.get('text') or '')[:300]}\"",
                sablon=True, is_emri_no=sonuc.get("is_emri_no"))
    return {"satirlar": satirlar, "sonuc": sonuc, **({"teklif_istendi": True} if teklif_istendi else {}), **({"plan_uretimi": pu_kayit} if pu_kayit else {}),
            **({"okuma_kiyasi": okuma_k} if okuma_k else {})}


def standartlar_satiri(gelen: dict, k, metin: str, settings: dict) -> dict:
    """İE-50: Standartlar formunun satırı (yayımlı form, D-148; token konuşmadaki adımın izi)."""
    import talep_formu as TF
    no, rev = _form_plani(k.d)
    return giden_form(gelen, metin, 0, "standart", settings, TF.standart_tokeni(k.d["standart_adimi"]["iz"]), {}, is_emri_no=no, revizyon=rev)


def adim_satiri(gelen: dict, k, metin: str, form: str | None, butonlar: list[dict] | None, bayi: dict | None, settings: dict) -> dict:
    """D-297: bulunulan adımın satırı (`adim.durak`): formu, düğmeleri ya da yalnız metni."""
    if form == "standart" and form_kimligi(settings, "standart"):
        return standartlar_satiri(gelen, k, metin, settings)
    if form == "talep":
        taslak = (k.d.get("taslak") if k.d.get("asama") == "topluyor" else None) or None
        if (fs := talep_formu_sunusu(gelen, bayi, taslak, settings)) is not None:
            return form_satiri(gelen, metin, fs, settings)
    return giden_etkilesim(gelen, metin, 0, butonlar=[(b["id"], b["baslik"]) for b in butonlar]) if butonlar else giden_metin(gelen, metin, 0)


def ozet_satiri(gelen: dict, k, metin: str, proje_koku: str | Path | None, katman: bool) -> dict:
    """İE-50: özet, plan yeniden çizilmediyse son planın görseliyle ve [Teklif iste] [Değiştir] düğmeleriyle; görsel yoksa düğmeler metinle."""
    import standart_adimi as SA
    no, rev = _form_plani(k.d)
    if not katman:
        return giden_metin(gelen, metin, 0)
    return giden_etkilesim(gelen, metin, 0, butonlar=[(b["id"], b["baslik"]) for b in SA.ozet_dugmeleri(k.d)],
                           gorsel=(plan_dosyalari(k, proje_koku) or {}).get("gorsel"), altbilgi=f"{no} r{rev:02d}", is_emri_no=no, revizyon=rev)


def _form_cevabi(gelen: dict, k, fc: dict, sonuc: dict, satirlar: list, ekle, patrona, kim: str) -> dict:
    """İE-20 PR-2: LLM'siz form cevabı (eski ya da tanınmayan form, boş ya da yalnız dosyalı revizyon formu). Plan değişmez."""
    k.not_dus("gelen", f"form: {(gelen.get('form') or {}).get('tur')}", {"niyet": "form", "guven": "yuksek"})
    if fc["durum"] in ("bos", "dosya"):
        k.d["son_soru_alani"] = "revizyon_ne"          # bayinin yazısı revizyon olarak okunur (bugünkü yol)
    k.not_dus("giden", fc["mesaj"], {"eylem": "sor" if fc["durum"] in ("bos", "dosya") else "cevapla", "gerekce": f"form: {fc['durum']}"})
    k.kaydet()
    ekle(fc["mesaj"])
    if fc["durum"] == "dosya":
        patrona(f"Portman: {kim} revizyon formuna dosya ekledi ({fc.get('no')} r{int(fc.get('rev') or 0):02d}); panelden bakabilirsiniz.")
    sonuc.update(eylem="sor" if fc["durum"] in ("bos", "dosya") else "cevapla", gerekce=f"form: {fc['durum']}", asama=k.d.get("asama"),
                 form={"tur": (gelen.get("form") or {}).get("tur"), "durum": fc["durum"], "dosya": len((gelen.get("form") or {}).get("dosyalar") or [])})
    return {"satirlar": satirlar, "sonuc": sonuc}


def _form_okumasi(fc: dict, cikarim: dict | None, gelen: dict, patrona, kim: str) -> tuple:
    """Talep formunun dosyası okunduysa: plan okunduysa çizim yolu (çizim esas; okumanın boş bıraktığı yapı tipi ve kat formdan, not
    otomatik işlenmez: ön not ayrı satır); okunamadıysa (plan değil, dosya inmedi, türü okunmuyor, okuma hatası) formun bilgileriyle
    devam. Dönen: (fc, medya, ön not, cikarim)."""
    g = (cikarim or {}).get("gorsel") or {"durum": "dosya_yok"}
    o = g.get("okuma") or {}
    if g.get("durum") == "tamam" and o.get("tur") == "plan":
        t = fc.get("talep") or {}
        o = {**o, **{a: t[a] for a in ("yapi_turu", "kat_sayisi") if t.get(a) and not o.get(a)}}
        return fc, True, FORM_NOTU_CIZIM if t.get("ozel_istekler") else "", {**(cikarim or {}), "gorsel": {**g, "okuma": o}}
    if g.get("durum") != "tamam":
        patrona(f"Portman: {kim} talep formuna dosya ekledi ama okunamadı ({g.get('durum')}); panelden bakabilirsiniz.")
    return fc, False, "Formdaki dosyadan plan çıkaramadım; formdaki bilgilerle devam ediyorum. ", cikarim


def _cizim_hatasi(k, d0: dict, karar, talep, meta: dict, cizim: dict, ie: dict, settings: dict, sonuc: dict, satirlar: list, ekle, patrona,
                  kim: str, patron_mu: bool) -> dict:
    """İE-08 A4 · "hak düşmez" (Lokman, 12.10.2026): çelik çizim üretilemezse (istisna ya da doğrulama) konuşma karar öncesine döner
    (revizyon sayacı, taslak, askıdaki soru, seçenek seti); `revizyonlar`'a satır yazılmaz (`eylem cizim_hatasi`; `depo._isi_bitir` yalnız
    `is_emri`de yazar), eski planın Onayla/Revize et düğmeleri geçerli kalır. Bayiye önceki planın geçerli olduğu söylenir, Patron'a metin +
    şablon. `isler.sonuc`'a zarfın yalnız yapısı yazılır (antet `bilgi` yok: D-09). Prefabrik (pano Motor'u) bugünkü davranışta kalır (A5)."""
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    k.d = _geri_al(d0, k.d)
    if hasattr(k, "yeni_notlar"):                   # bu işin notları geri alınan değişikliğe aitti (soru kaydı onları okumasın)
        k.yeni_notlar = []; k.sifirlandi = False
    onceki = k.d.get("son_is_emri") or {}
    if onceki.get("is_emri_no") and k.d.get("asama") == "topluyor":
        # mesaj bir soruyu cevaplıyordu (aşama "topluyor"): bayiye "önceki planınız geçerli" denir, o planın düğmeleri de çalışmalı
        # (kapanış incelemesi 13.10: Onayla "onay beklenmiyor" diyordu). Askıdaki soru ve saklanan istek kapanır.
        k.d["asama"] = "onay_bekliyor"; k.d["son_soru_alani"] = None; k.d["bekleyen_onay"] = onceki["is_emri_no"]
        for a in ("okuma_bekleyen", "okuma_secilen", "celik_istek"):
            k.d.pop(a, None)
    k.not_dus("kural", f"çelik çizim üretilemedi ({no} r{rev:02d}); konuşma önceki duruma döndü, revizyon hakkı düşmedi")
    k.kaydet()
    if onceki.get("is_emri_no"):
        mesaj = (f"Çizimi şu an üretemedim; önceki planınız ({onceki['is_emri_no']} r{int(onceki.get('revizyon') or 1):02d}) geçerli: onaylayabilir "
                 "ya da değişikliği yeniden isteyebilirsiniz, revizyon hakkınız düşmedi. Lokman Bey'e iletiyorum, en kısa sürede dönüş yapılacak.")
    else:
        mesaj = "Çizimi şu an üretemedim; talebiniz duruyor, revizyon hakkınız düşmedi. Lokman Bey'e iletiyorum, en kısa sürede dönüş yapılacak."
    if patron_mu:
        mesaj = mesaj.replace(" Lokman Bey'e iletiyorum, en kısa sürede dönüş yapılacak.", " (Patron modu: ayrıca bildirim gönderilmez.)")
    ekle(mesaj)
    if patron_mu and settings.get("patron_teknik_not", True):
        ekle(teknik_not(karar, talep, meta, cizim).strip())
    patrona(f"Portman: {kim} için {no} r{rev:02d} çelik çizimi üretilemedi; konuşma önceki planda, revizyon hakkı düşmedi: "
            f"{'; '.join(cizim.get('errors') or [])[:300]}", sablon=True, is_emri_no=no)
    y = ie.get("yapi") or {}
    sonuc.update(eylem="cizim_hatasi", gerekce="çelik çizim üretilemedi; hak düşmez (konuşma önceki duruma döndü)", asama=k.d.get("asama"),
                 denenen={"is_emri_no": no, "revizyon": rev, "yapi": {a: y.get(a) for a in ("kod", "tanim", "tanim_sha256", "degisiklikler", "bu_revizyon")}})
    return {"satirlar": satirlar, "sonuc": sonuc}


def _dusen_klasoru_ayir(hedef: Path, cizim: dict) -> None:
    """D-101 (çelik; Lokman, kart 15 Kasım 2026 21:51:26 UTC "Çelikte de sabit kalsın"): çelik çizim düşünce konuşma önceki plana döner
    (`_cizim_hatasi`, hak düşmez) ve aynı istek yine aynı numaranın rNN'i olur. Düşen denemenin klasörü (`failure.json`, yarım çıktı)
    `rNN-dusen-<8 hane>` adını alır: `rNN` boş kalır, yeniden denenen revizyon talebin numarasını taşır (klasör `rNN` adıyla kalsaydı
    kanal onu dolu bulur, `k.yeni_numara` ile yeni numara verirdi). Kayıt silinmez; `cizim` kaydındaki yollar yeni ada çevrilir."""
    import uuid
    if not hedef.is_dir():
        return
    yeni = hedef.with_name(f"{hedef.name}-dusen-{uuid.uuid4().hex[:8]}")
    try:
        os.replace(hedef, yeni)
    except OSError:                                 # ad değişmedi: hak düşmez yolu yine koşar; sonraki deneme `k.yeni_numara` ile yeni numara alır
        return
    eski = str(hedef)

    def cevir(x):
        if isinstance(x, dict):
            return {a: cevir(b) for a, b in x.items()}
        if isinstance(x, list):
            return [cevir(b) for b in x]
        return str(yeni) + x[len(eski):] if isinstance(x, str) and x.startswith(eski + os.sep) else x
    for a in list(cizim):
        cizim[a] = cevir(cizim[a])


def _anlik(d: dict) -> dict:
    """Konuşmanın karar öncesi anlık görüntüsü ("hak düşmez" için). Geçmiş (en çok 40 not, `Konusma.not_dus`) yalnız sığ kopyalanır: notlar
    sonradan değişmez, yalnız eklenir (kod incelemesi 13.10: her mesajda bütün durumu JSON'la çoğaltmak gereksizdi). Sığ kopya geri almada
    geçmişi tam verir (KVKK ikinci tur: uzunlukla kesmek, 40'ta dolu geçmişte bu işin notlarını değil en eskileri düşürüyordu)."""
    return {"_gecmis": list(d.get("gecmis") or []), **json.loads(json.dumps({a: b for a, b in d.items() if a != "gecmis"}))}


def _geri_al(anlik: dict, simdiki: dict) -> dict:
    d = {a: b for a, b in anlik.items() if a != "_gecmis"}
    d["gecmis"] = list(anlik.get("_gecmis") or [])
    return d


def _cizim_tanimi(yol_veya_tanim, degisiklikler: list[dict] | None) -> dict:
    """Model tanımı (`modeller/<kod>.json` ya da İE-14'te gömülü sözlük) + sırayla uygulanmış değişiklikler (`beyin/varyant.tanim_uygula`)."""
    from beyin import varyant
    t = json.loads(json.dumps(yol_veya_tanim)) if isinstance(yol_veya_tanim, dict) else \
        json.loads((KOD.parent / str(yol_veya_tanim)).read_text(encoding="utf-8"))
    for d in degisiklikler or []:
        t = varyant.tanim_uygula(t, d)
    return t


def okuma_gorseli(gelen: dict, ob: dict, proje_koku: Path | None) -> dict | None:
    """İE-08 A4: iki okumalı "1 / 2 / Hiçbiri" sorusunun başlık görseli (`motor/genel/okuma_gorseli.okumalar`); üretilemezse None."""
    try:
        from motor.genel import okuma_gorseli as OG
        t = _cizim_tanimi(ob["tanim"], ob.get("degisiklikler"))
        kok = (Path(proje_koku) if proje_koku else KANAL / "projects") / f"OKUMA-{satir_id(gelen['id'], 0)[4:16]}" / "r01"
        from motor.genel.uret import kod_govde
        yol = OG.okumalar(t, ob["adaylar"], kok, kod_govde(t), olcu=ob.get("olcu"))
        return {"file": str(yol), "filename": yol.name, "sha256": _sha(yol), "mime": "image/png"}
    except Exception as e:
        log("okuma görseli üretilemedi:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}"))
        return None


def kart_satirlari(gelen: dict, st: dict, katalog, metin: str, proje_koku: Path | None, settings: dict | None) -> list[dict] | None:
    """İE-51: plan ve çatı seçimi kayan resim kartlarıyla (kanal/kartlar.py). Ayar kapalıysa ya da kart kurulamazsa None (bugünkü mesaj)."""
    ayar = (settings or {}).get("kayan_kart")
    if not isinstance(ayar, dict) or ayar.get("acik") is not True:
        return None
    import kartlar as KR
    try:
        kok = (Path(proje_koku) if proje_koku else KANAL / "projects") / f"SECENEK-{st['id']}" / "r01"
        i = KR.etkilesim(metin, st, katalog, ayar, KT_KOK(), KANAL / "yayin" / "kart", kok)
    except KR.KartYok as e:                         # beklenen: set kartla anlatılamıyor, adres ya da görsel yok
        log("kayan kart yok, bugünkü seçenek mesajı:", maske_numaralar(str(e)[:160])); return None
    except Exception as e:                          # kart üretilemezse akış durmaz
        log("kayan kart üretilemedi:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}")); return None
    r = giden_metin(gelen, i["body"]["text"], 0)
    r.update(kind="interactive", interactive=i, is_emri_no=None, revizyon=None)
    return [r]


def secenek_satirlari(gelen: dict, karar, katalog, metin: str, proje_koku: Path | None, settings: dict | None = None) -> list[dict]:
    """Seçenek seti: bileşik görsel (varsa) başlıklı buton mesajı (en çok 3 seçim) + üçten çok aday varsa tam liste. İE-51: ayar açıksa
    onların yerine kayan resim kartları (`kart_satirlari`). İE-53: kartlı satır bu mesajı `yedek` olarak taşır; Meta kartları kabul
    etmezse ya da telefona ulaştıramazsa gönderici ve webhook onu sıraya koyar (`Depo.yedek_sirala`). Bayi cevapsız kalmaz."""
    st = karar.secenek_seti
    kartli = kart_satirlari(gelen, st, katalog, metin, proje_koku, settings)
    rows = _secenek_mesaji(gelen, karar, metin, proje_koku)
    if kartli:
        kartli[-1]["yedek"] = {"set": st["id"], "satirlar": rows}
        return kartli
    return rows


def _secenek_mesaji(gelen: dict, karar, metin: str, proje_koku: Path | None) -> list[dict]:
    """Seçenek setinin kartsız mesajı: bileşik görsel ve düğmeler (+ üçten çok adayda tam liste)."""
    st = karar.secenek_seti
    adaylar = st["adaylar"]
    butonlar = [(b["id"], b["baslik"]) for b in (karar.butonlar or [])]
    gorsel = None
    try:
        from beyin import secenek as SC
        from motor import bayi_gorseli as BG
        kok = (Path(proje_koku) if proje_koku else KANAL / "projects") / f"SECENEK-{st['id']}" / "r01"
        kok.mkdir(parents=True, exist_ok=True)
        celik = any(a.get("motor") == "genel" for a in adaylar)      # İE-08: çelik kartı (plan + çatı planı + perspektif) daha geniş panelde okunur
        # İE-25: çatı setinin başlığı kodun metni (plan seçildi, çatı seçilecek); öteki setlerde bayinin mesajı (bugünkü gibi)
        baslik = "Çatı seçin: plan aynı, fark çatıda" if st.get("tur") == "cati_varyanti" else f"{gelen.get('text') or ''}"[:60]
        if st.get("tur") != "cati_varyanti" and (gelen.get("form") or {}).get("form") in ("prefabrik", "celik"):
            import talep_formu as TF              # İE-20 PR-6: formun özeti 60 karakterde kesiliyordu; başlık kısa özet (PR-9: çelik form da)
            baslik = TF.set_basligi(gelen["form"])
        cati_karti = st.get("tur") == "cati_varyanti" and not celik      # İE-37: prefabrik çatı setinde kart çatının adını söyler
        yol = BG.bilesik_gorsel([{**a, "gorsel_yolu": (KT_KOK() / a["gorsel"]) if a.get("gorsel") else None, **({"cati_karti": True} if cati_karti else {})}
                                 for a in adaylar[:SC.EN_COK_GORSEL]], kok / "secenekler.png", baslik=baslik, panel_px=600 if celik else 460)
        if yol:
            gorsel = {"file": str(yol), "filename": yol.name, "sha256": _sha(yol), "mime": "image/png"}
    except Exception as e:      # görsel üretilemezse metinli buton mesajı gider; akış durmaz
        log("seçenek görseli üretilemedi:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}"))
    rows = [giden_etkilesim(gelen, metin, 0, butonlar=butonlar, gorsel=gorsel, altbilgi="Butonla ya da yazarak seçin")]
    if len(adaylar) > len(butonlar):
        from beyin import secenek as SC
        liste = {"dugme": "Tüm seçenekler", "bolumler": [{"baslik": "Planlar", "satirlar": [      # D-172: puan bayiye yazılmaz
            {"id": f"s:{st['id']}:{a['kod']}", "baslik": SC.kisa_ad(a), "aciklama": SC.aciklama(a)} for a in adaylar]}]}
        rows.append(giden_etkilesim(gelen, f"{len(adaylar)} planın tamamı listede.", 0, liste=liste))
    return rows


# ───────────────────────── İE-20 PR-2: talep formu ve revizyon formu (WhatsApp Flow) ─────────────────────────
FORM_SORULARI = ("oda_programi", "dis_olcu", "model_veya_olcu")      # eksik bilgi sorusu: aynı metin + [Talep formu]
FORM_CEVAPLARI = ("selam", "anlaşılmadı")                            # karşılık: "hangi model ya da ölçü?" metni + [Talep formu]
FORM_NOTU = "Formdaki notunuz plana özel istek olarak yazıldı; planı değiştirmesi gereken bir istekse planı gördükten sonra yazın."
FORM_NOTU_CIZIM = "Çiziminizi esas aldım; formdaki notunuz plana otomatik işlenmez, planı gördükten sonra değişiklik olarak yazabilirsiniz."
NASIL_TALEP = "Talebinizi bu sohbete yazabilirsiniz; örnek: \"Tek kat çelik, 2+1, 88 m² civarı, beşik çatı.\""
# İE-20 PR-6 (Lokman, 13 Kasım 2026 21:32 UTC kartı "Önce iki düğmeyle sor"): yapı tipi bilinmiyorsa form yerine iki düğme; prefabrik →
# prefabrik talep formu, çelik → bugünkü talep formu (çelik formu kurulana kadar; İE-20 PR-9: çelik formunun kimliği ayarda varsa çelik
# talep formu). Düğme `y:<iz>:prefabrik|celik` (kanal/etkilesim.py).
YAPI_SORUSU = "Formla iletmek için yapı tipini seçin."
YAPI_DUGMELERI = (("prefabrik", "Prefabrik"), ("celik", "Çelik"))
YAPI_FORM_METNI = {"prefabrik": "Prefabrik talep formunu doldurun. İsterseniz talebinizi yazın.",
                   "talep": "Çelik için talep formunu doldurun. İsterseniz talebinizi yazın.",    # düğmeden sonra sunulan forma göre
                   "talep2": "Çelik için talep formunu doldurun. İsterseniz talebinizi yazın.",
                   "celik": "Çelik talep formunu doldurun. İsterseniz talebinizi yazın.",
                   "celik2": "Çelik talep formunu doldurun. İsterseniz talebinizi yazın."}
YAPI_DAVET_SORULARI = ("oda_programi", "dis_olcu")      # katalog önerisi taşıyan soru ("model_veya_olcu") kendi metniyle gider


def form_kimligi(settings: dict, tur: str) -> str | None:
    """Sunulacak formun Meta kimliği (`talep_formu.<tur>_flow_id`); form kapalıysa, kimlik yoksa ya da mesaj katmanı kapalıysa None
    (bugünkü metin gider)."""
    import talep_formu as TF
    a = settings.get("talep_formu") or {}
    fid = str(a.get(f"{tur}_flow_id") or "")
    return fid if a.get("acik") is True and settings.get("mesaj_katmani") and TF.FLOW_ID.match(fid) else None


def giden_form(gelen: dict, metin: str, sira: int, tur: str, settings: dict, token: str, veri: dict, is_emri_no: str | None = None,
               revizyon: int | None = None) -> dict:
    """Formu açan düğmeli mesaj (Flow; gövde sorunun metni, satır sonları korunur). `form_kimligi` None değilken çağrılır; gövdeye
    (1024) sığmayan metin formla sunulmaz (`form_sunusu`)."""
    import talep_formu as TF
    govde = metin.strip()[:WA_GOVDE]
    r = giden_metin(gelen, govde, sira)
    i = TF.etkilesim(tur, govde, form_kimligi(settings, tur), token, veri, (settings.get("talep_formu") or {}).get("taslak", True) is not False)
    r.update(kind="interactive", interactive=i, is_emri_no=is_emri_no, revizyon=revizyon)
    return r


def talep_formu_sunusu(gelen: dict, bayi: dict | None, taslak: dict | None, settings: dict) -> tuple | None:
    """Hangi talep formu sunulur: (tur, token, veri, None, None). İE-20 PR-6: prefabrik formun kimliği ayarda yoksa
    (`talep_formu.prefabrik_flow_id`) bugünkü talep formu. Varsa yapı tipine göre (açık taslak > bayi kartının varsayılanı): prefabrik →
    prefabrik talep formu; çelik → bugünkü talep formu; bilinmiyorsa `yapi_sor` (iki düğme; token yerine mesajın izi).
    İE-20 PR-8 (D-89): verandasız formun kimliği ayarda varsa (`talep_formu.talep2_flow_id`) bugünkü talep formunun yerine o sunulur
    (veranda ayrıca sorulmaz); yoksa bugünkü form, davranış aynı.
    İE-20 PR-9 (D-93): çelik formunun kimliği ayarda varsa (`talep_formu.celik_flow_id`) yapı tipi çelikken çelik talep formu sunulur
    (prefabrik formun kimliği olmasa da); yoksa bugünkü yol (verandasız ya da ilk form), davranış aynı.
    İE-20 PR-12 (D-102): çelik formun ikinci sürümünün kimliği ayarda varsa (`talep_formu.celik2_flow_id`) çelik formun yerine o sunulur
    (trapez saclı seçenek yok); yoksa davranış aynı."""
    import talep_formu as TF
    iz = satir_id(gelen["id"], 0)[4:16]
    if form_kimligi(settings, "talep2"):
        v1 = ("talep2", TF.talep_tokeni(iz, taslaktan=taslak is not None), TF.talep2_ekran_verisi(bayi, taslak), None, None)
    else:
        v1 = ("talep", TF.talep_tokeni(iz, taslaktan=taslak is not None), TF.ekran_verisi(bayi, taslak), None, None) \
            if form_kimligi(settings, "talep") else None
    yapi = (taslak or {}).get("yapi_turu") or TF.kart_varsayilanlari(bayi).get("yapi")
    cf = next((f for f in ("celik2", "celik") if form_kimligi(settings, f)), None)
    if yapi == "celik" and cf:
        return cf, TF.celik_tokeni(iz, taslaktan=taslak is not None), TF.celik_ekran_verisi(bayi, taslak), None, None
    if not form_kimligi(settings, "prefabrik"):
        return v1
    import adim as AD
    if yapi is None and AD.acik(settings):        # D-297: yapı tipi sorulmaz; "çelik" yazan ya da kartı çelik olan bayi çelik formunu alır
        yapi = "prefabrik"
    if yapi == "prefabrik":
        return "prefabrik", TF.prefabrik_tokeni(iz, taslaktan=taslak is not None), TF.prefabrik_ekran_verisi(bayi, taslak), None, None
    if yapi == "celik":
        return v1
    return "yapi_sor", iz, None, None, None


def form_satiri(gelen: dict, metin: str, fs: tuple, settings: dict) -> dict:
    """`form_sunusu` / `talep_formu_sunusu` sonucunun giden satırı: form düğmeli mesaj ya da (yapı tipi bilinmiyorsa) iki düğme."""
    if fs[0] == "yapi_sor":
        govde = metin.strip()                    # sığmazsa sorunun metni aynen gider; düğmeler kendini anlatır (metin düşmez)
        if not govde or len(govde) + len(YAPI_SORUSU) + 2 <= WA_GOVDE:
            govde = (govde + "\n\n" if govde else "") + YAPI_SORUSU
        return giden_etkilesim(gelen, govde, 0, butonlar=[(f"y:{fs[1]}:{deger}", baslik) for deger, baslik in YAPI_DUGMELERI])
    return giden_form(gelen, metin, 0, fs[0], settings, fs[1], fs[2], is_emri_no=fs[3], revizyon=fs[4])


def yapi_formu_satiri(gelen: dict, bayi: dict | None, yapi: str, settings: dict) -> dict:
    """Açık plan varken basılan yapı tipi düğmesinin cevabı: seçilen tipin boş talep formu. Formu ayarda olmayan tipte talep yazıyla istenir."""
    b = {**(bayi or {}), "varsayilanlar": {**((bayi or {}).get("varsayilanlar") or {}), "yapi_turu": yapi}}
    fs = talep_formu_sunusu(gelen, b, None, settings)
    return form_satiri(gelen, YAPI_FORM_METNI[fs[0]], fs, settings) if fs is not None else giden_metin(gelen, "Yeni talep için talebinizi yazın.", 0)


def _form_plani(d: dict | None) -> tuple[str, int]:
    """Revizyon formunun planı: (İş Emri no, revizyon); sunuş ve çözüm aynı yerden okur."""
    ie = (d or {}).get("son_is_emri") or {}
    return str(ie.get("is_emri_no") or ""), int(ie.get("revizyon") or 1)


def form_sunusu(gelen: dict, karar, k, bayi: dict | None, settings: dict, metin: str = "") -> tuple | None:
    """Bu cevap formla mı gitsin: (tur, token, veri, is_emri_no, rev) ya da None. Eksik bilgi sorusu, selam ve "anlayamadım" → talep formu
    (açık taslağın bilgileri ve kartın varsayılanları seçili); "Neyi değiştirelim?" → revizyon formu (planın numarası). Gövdeye sığmayan
    metin formla gitmez (bugünkü düz metin, kesilmez)."""
    import talep_formu as TF
    if len(metin.strip()) > WA_GOVDE:
        return None
    no, rev = _form_plani(k.d)
    if karar.soru_alani == "revizyon_ne" and karar.eylem == "sor" and no and form_kimligi(settings, "revizyon"):
        return ("revizyon", TF.revizyon_tokeni(no, rev), {"plan": f"{no} r{rev:02d} planı için değişikliğinizi yazın; isterseniz dosya da ekleyin."},
                no, rev)
    if (karar.eylem == "sor" and karar.soru_alani in FORM_SORULARI) or (karar.eylem == "cevapla" and karar.gerekce in FORM_CEVAPLARI
                                                                                   and not (karar.gerekce == "anlaşılmadı" and no and k.d.get("asama") == "onay_bekliyor")):
        taslak = (k.d.get("taslak") if k.d.get("asama") == "topluyor" else None) or None
        fs = talep_formu_sunusu(gelen, bayi, taslak, settings)
        if fs and fs[0] == "yapi_sor" and getattr(k, "istek_notu", False) and time.time() - float(k.d.get("yapi_dugmesi_zamani") or 0) < YAPI_DUGMESI_ARASI_SN:
            return None                                          # düğmeler az önce gitti: soru düz yazıyla
        return fs
    return None


YAPI_DUGMESI_ARASI_SN = 30 * 60


def oda_dugmeleri(taslak: dict) -> list[tuple]:
    """İE-50: "Kaç oda?" sorusunun üç düğmesi. Küçük evde 1+1 de vardır."""
    kucuk = 0 < float(taslak.get("alan_m2") or 0) <= 60
    return [(f"q:oda_programi:{o}", o) for o in (("1+1", "2+1", "3+1") if kucuk else ("2+1", "3+1", "4+1"))]


def _album_cati_adiminda(k, katalog, kod: str) -> None:
    """İE-53: "Hangi çatı olsun?" beklerken albümden başka ev seçildi: bayi "PA-58 olsun" yazmış gibi çatı adımı kapanır, o evin planı çizilir.
    Aynı ev seçildiyse adım açık kalır (çatı seçimi sayılmaz, çatı yeniden sorulur)."""
    from beyin import karar as KR
    if katalog.taban_kod(kod) != katalog.taban_kod(k.d["cati_adimi"].get("kod")):
        KR._cati_adimini_kapat(k, k.d.get("secenek_seti") or {}, "albümden başka ev seçildi")


def form_cikarimi(gelen: dict, d: dict | None, giden_bul=None) -> dict | None:
    """Form cevabının LLM'siz çözümü (kalıcı akışta işten önce; iş satırına yazılır). None: revizyon formunun açıklaması bayinin yazısı
    gibi okunacak (bugünkü yol, LLM). Dönen `durum`: talep (talep formu → Talep) | eski | bilinmiyor | bos | dosya (LLM'siz cevap, `mesaj`)."""
    import talep_formu as TF
    oz = gelen.get("form") or {}
    d = d or {}
    ctx = gelen.get("context_id")
    satir = giden_bul(ctx) if ctx and giden_bul is not None else None
    if oz.get("tur") == "standart" and (satir is None or TF.satir_tokeni(satir) == oz.get("token")):
        return {"durum": "standart"}                 # D-148: çizim okumasının standart formu (`cizim_karari` iz ile denetler)
    if oz.get("tur") == "album" and (oz.get("alanlar") or {}).get("kod") and (satir is None or TF.satir_tokeni(satir) == oz.get("token")):
        import album                                 # İE-53: albümden seçilen ev, kodla gelen talep gibi ("PA-58 olsun")
        ev = album.ev_bul(oz["alanlar"]["kod"])
        return {"durum": "talep", "dosya": False, "taslaga": False, "talep": {"niyet": "yeni_talep", "guven": "yuksek", "yapi_turu": "prefabrik",
                                                                              "ozet": album.tam_ad(ev), "katalog_kodu": ev["gosterim"]}}
    if oz.get("tur") not in ("talep", "revizyon") or (satir is not None and TF.satir_tokeni(satir) != oz.get("token")):
        return {"durum": "bilinmiyor", "mesaj": "Bu formu tanıyamadım; isteğinizi yazarak iletirseniz devam ederim."}
    m = TF.TOKEN.match(oz.get("token") or "")
    if oz["tur"] == "talep":                       # `taslaga`: form açık taslağın bilgileriyle dolu sunulmuştu (token `:1`)
        return {"durum": "talep", "talep": TF.talep(oz), "dosya": bool(oz.get("dosyalar")), "taslaga": bool(m and m.group(3) == "1")}
    no, rev = m.group(2), int(m.group(3) or 0)
    guncel = _form_plani(d)
    if (no, rev) != guncel or d.get("asama") not in ("onay_bekliyor", "revizyon"):
        return {"durum": "eski", "no": no, "rev": rev,
                "mesaj": f"Bu form {no} r{rev:02d} planına ait; " + (f"güncel plan {guncel[0]} r{guncel[1]:02d}. " if guncel[0] else "şu an açık bir plan yok. ")
                         + "Değişikliği yazarak iletirseniz devam ederim."}
    if (oz.get("alanlar") or {}).get("aciklama"):
        return None
    if oz.get("dosyalar"):
        return {"durum": "dosya", "no": no, "rev": rev,
                "mesaj": "Dosyanızı Lokman Bey'e ilettim. Değişikliği kısaca yazarsanız (örn. \"mutfak penceresi 120x120\") planı hemen güncellerim."}
    yapi = (d.get("son_is_emri") or {}).get("yapi") or {}                                   # BK-29 (pano 210): yalnız yapılabilen örnek
    from beyin import karar as KR
    dis140 = yapi.get("sistem") == "celik" and KR.dis140_onerilir(yapi)                    # İE-20 PR-10: zaten 140'lık ya da karkas modelli planda yok
    return {"durum": "bos", "no": no, "rev": rev,
            "mesaj": "Neyi nasıl değiştirelim? Kısaca yazmanız yeterli; örneğin \"mutfak penceresi 120x120\""
                     + (" ya da \"dışlar 140'lık olsun\"." if dis140 else ".")}


def form_dosyasi_okunur(cikarim: dict | None, settings: dict) -> bool:
    """Talep formunun dosyası PR-1'in okumasından geçer mi (görsel okuma açıkken)."""
    fc = (cikarim or {}).get("form") or {}
    return fc.get("durum") == "talep" and bool(fc.get("dosya")) and gorsel_acik(settings)


# ───────────────────────── İE-20: görsel ve PDF ile talep ─────────────────────────
def gorsel_ayari(settings: dict) -> dict:
    """`gorsel_okuma` ayarı: {acik, backend, model, effort, timeout_s, max_tokens, bekle_sn, hazir_dosya (yalnız manuel), eşikler}."""
    return dict(settings.get("gorsel_okuma") or {})


def gorsel_acik(settings: dict) -> bool:
    return gorsel_ayari(settings).get("acik") is True


def _esik(settings: dict) -> dict:
    """Ayardaki denetim eşikleri (`gorsel_okuma.ESIK` anahtarları); yazmayan eşik varsayılanından."""
    from beyin import gorsel_okuma as GO
    return {a: v for a, v in gorsel_ayari(settings).items() if a in GO.ESIK}


def _llm_ayari(ayar: dict) -> dict:
    return {a: ayar[a] for a in ("backend", "model", "effort", "timeout_s", "max_tokens") if a in ayar}


def _dosya_bilgisi(dosya: dict) -> dict:
    return {"yol": str(dosya.get("yol")), "mime": (str(dosya.get("mime") or "").split(";")[0].strip().lower() or None),
            "boyut": dosya.get("boyut"), "sha256": dosya.get("sha256")}


def gorsel_oku(gelen: dict, settings: dict, dosya: dict | None) -> dict:
    """İE-20 (kalıcı akış, işten önce; `kalici.bir_is`): indirilen dosyayı okur (LLM, 1 çağrı; LLM yalnız okur). Sonuç iş satırına yazılır,
    yeniden denenen iş çağırmaz. `dosya`: gelen dosya kaydı ({yol, mime, boyut, sha256}) ya da None (indirilemedi). İstisna fırlatmaz.
    Dönen `durum`: tamam | hata | dosya_yok | desteklenmiyor."""
    from beyin import gorsel_okuma as GO
    if not dosya or not dosya.get("yol") or not Path(str(dosya["yol"])).is_file():
        return {"durum": "dosya_yok"}
    bilgi = _dosya_bilgisi(dosya)
    neden = GO.okunabilir_mi(bilgi["mime"], bilgi["boyut"])
    if neden:
        return {"durum": "desteklenmiyor", "neden": neden, "dosya": bilgi}
    ayar = gorsel_ayari(settings)
    try:
        h = _hazir(ayar)
        soz = gelen.get("text") or ""
        if isinstance(gelen.get("form"), dict):            # İE-20 PR-2: formun özeti bayinin sözü; not okumaya (LLM'e) gitmez
            import talep_formu as TF
            soz = TF.ozet(gelen["form"])
        s = GO.oku(Path(bilgi["yol"]), bilgi["mime"], soz, ayar=_llm_ayari(ayar),
                   hazir=(h.get("okuma", h) if isinstance(h, dict) else None))
        n = int(ayar.get("okuma_sayisi") or 1)
        if n > 1 and s.get("durum") == "tamam":
            s = _cok_okuma(s, n, bilgi, soz, settings, ayar, h)
    except Exception as e:
        s = {"durum": "hata", "okuma": None, "cagri": 0, "hata": maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}")}
    if ayar.get("ikinci_bakis") is True and s.get("durum") == "tamam":
        s = _ikinci_bakis(s, bilgi, settings, ayar, h)
    log("çizim okuma:", s.get("durum"), "çağrı", s.get("cagri"))
    return {**s, "dosya": bilgi}


def _cok_okuma(s: dict, n: int, bilgi: dict, soz: str, settings: dict, ayar: dict, h) -> dict:
    """BK-72 kural 3 (D-150; ayar `gorsel_okuma.okuma_sayisi`, varsayılan 1): çizim n kez okunur (n − 1 çağrı daha), çoğunluğu kod seçer
    (`GO.cogunluk_sec`). Ek okuma hata verirse eldekilerle seçilir. Plan olmayan resimde ek okuma yok. İstisna fırlatmaz."""
    from beyin import gorsel_okuma as GO
    try:
        if (s.get("okuma") or {}).get("tur") != "plan":
            return s
        hazirlar = (h.get("ek_okumalar") or []) if isinstance(h, dict) else []
        okumalar, cagri, gt, ct = [s["okuma"]], int(s.get("cagri") or 0), int(s.get("girdi_token") or 0), int(s.get("cikti_token") or 0)
        for k in range(n - 1):
            hz = hazirlar[k] if k < len(hazirlar) else None
            if isinstance(h, dict) and not hz and str(ayar.get("backend")) == "manuel":
                break
            e = GO.oku(Path(bilgi["yol"]), bilgi["mime"], soz, ayar=_llm_ayari(ayar), hazir=hz)
            cagri += int(e.get("cagri") or 0); gt += int(e.get("girdi_token") or 0); ct += int(e.get("cikti_token") or 0)
            if e.get("durum") == "tamam" and e.get("okuma"):
                okumalar.append(e["okuma"])
        sec, ozet = GO.cogunluk_sec(okumalar, ayar=_esik(settings))
        s = {**s, "okuma": sec or s["okuma"], "cagri": cagri, "girdi_token": gt, "cikti_token": ct, "cok_okuma": ozet}
        log("çizim çok okuma:", len(okumalar), "okuma, çoğunluk", ozet.get("cogunluk"), "seçilen", ozet.get("secilen"))
    except Exception as e:
        log("çok okuma atlandı:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}"))
    return s


def _ikinci_bakis(s: dict, bilgi: dict, settings: dict, ayar: dict, h) -> dict:
    """BK-71 (D-145; ayar `gorsel_okuma.ikinci_bakis`, varsayılan kapalı): ilk okumada kod soru çıkarırsa okuyucu çizime soruların
    listesiyle bir kez daha bakar (1 çağrı daha). Hangi okumanın bayiye gideceğine kod karar verir (`GO.ikinci_bakis_sec`).
    Çizilemez okumada ve plan olmayan resimde ikinci bakış yok. İstisna fırlatmaz; hata olursa ilk okuma aynen kalır."""
    from beyin import gorsel_okuma as GO
    try:
        okuma = s.get("okuma") or {}
        if okuma.get("tur") != "plan":
            return s
        esik = _esik(settings)
        den = GO.denetle(okuma, ayar=esik)
        if den["cizilemez"] or not den["sorular"]:
            return s
        b = GO.ikinci_bakis(okuma, list(den["sorular"]), Path(bilgi["yol"]), bilgi["mime"], ayar=_llm_ayari(ayar),
                            hazir=(h.get("ikinci_bakis") if isinstance(h, dict) else None))
        yeni, den2, secildi = GO.ikinci_bakis_sec(okuma, den, b.get("okuma") if b.get("durum") == "tamam" else None, ayar=esik)
        s = {**s, "okuma": yeni, "cagri": int(s.get("cagri") or 0) + int(b.get("cagri") or 0),
             "girdi_token": int(s.get("girdi_token") or 0) + int(b.get("girdi_token") or 0),
             "cikti_token": int(s.get("cikti_token") or 0) + int(b.get("cikti_token") or 0),
             "ikinci_bakis": {"durum": b.get("durum"), "secildi": secildi, "soru_once": len(den["sorular"]),
                              "soru_sonra": len(den2["sorular"]), "degisenler": b.get("degisenler") or [], "hata": b.get("hata")}}
        log("çizim ikinci bakış:", b.get("durum"), "soru", len(den["sorular"]), "→", len(den2["sorular"]), "seçildi" if secildi else "ilk okuma")
    except Exception as e:
        log("ikinci bakış atlandı:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}"))
    return s


def gorsel_duzelt(co: dict, metin: str, settings: dict, revizyon: bool = False) -> dict:
    """İE-20: bayinin düzeltmesi ya da çizilmiş planın revizyonu (LLM, 1 çağrı): önceki okuma + bayinin sözü → yeni okuma. İstisna fırlatmaz."""
    from beyin import gorsel_okuma as GO, numara
    ayar = gorsel_ayari(settings)
    try:
        h = _hazir(ayar)
        d = co.get("dosya") or {}
        s = GO.duzelt(co["okuma"], numara.maskele(metin), sorulanlar=co.get("sorular"), yol=Path(d["yol"]) if d.get("yol") else None,
                      mime=d.get("mime"), ayar=_llm_ayari(ayar), hazir=(h.get("duzeltme", h) if isinstance(h, dict) else None), revizyon=revizyon)
    except Exception as e:
        s = {"durum": "hata", "niyet": None, "okuma": None, "degisenler": [], "cagri": 0,
             "hata": maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}")}
    log("çizim düzeltme:", s.get("durum"), s.get("niyet"), "çağrı", s.get("cagri"))
    return s


def _cizim_gorseli(gelen: dict, okuma: dict, den: dict, proje_koku: Path | None) -> dict | None:
    """Okunan yerleşimin görseli (`beyin/gorsel_okuma.yerlesim_gorseli`); üretilemezse None (mesaj görselsiz gider, akış durmaz)."""
    try:
        from beyin import gorsel_okuma as GO
        kok = (Path(proje_koku) if proje_koku else KANAL / "projects") / f"CIZIM-{satir_id(gelen['id'], 0)[4:16]}" / "r01"
        yol = GO.yerlesim_gorseli(okuma, den, kok / "okunan_yerlesim.png")
        return {"file": str(yol), "filename": yol.name, "sha256": _sha(yol), "mime": "image/png"}
    except Exception as e:
        log("okuma görseli üretilemedi:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}"))
        return None


def _okuma_kaydi(g: dict) -> dict:
    """İş sonucuna (kayıt) giden okuma özeti: okumanın kendisi konuşmada; burada çağrı ve sayılar."""
    return {a: g.get(a) for a in ("durum", "niyet", "cagri", "girdi_token", "cikti_token", "model", "hata", "ikinci_bakis", "cok_okuma")
            if g.get(a) is not None}


def cizim_karari(gelen: dict, settings: dict, k, talep, etk, medya: bool, cikarim: dict | None, katalog, bayi: dict | None,
                 proje_koku: Path | None, ek_kaydet) -> tuple | None:
    """İE-20 · çizim okuma yolu. None: bugünkü yol (karar_ver). Yoksa (Karar, ek): ek = {gorsel (okuma görseli başlığı), patrona, kayit}.
    Durum konuşmada `cizim_okuma` = {iz, durum (teyit | soru | duzeltme | cizildi | devredildi), okuma, sorular, dosya, mesaj_id, revizyon}.
      - medya: okunan → kod denetimi → teyit [Doğru] [Düzelt] (`c:<iz>:d|z`), soru (emin olunamayanlar) ya da çizilemez (Patron'a)
      - [Doğru] (ya da teyit beklerken "doğru/onaylıyorum") → plan: prefabrikte İş Emri (`karar._is_emri_uret`), çelikte İE-14 yolu
      - [Düzelt] → "neyi düzelteyim?"; teyit ya da soru beklerken yazı → düzeltme (LLM okur, kod yeniden denetler)
      - okumadan çizilmiş prefabrik planın revizyonu (yazı) → okuma güncellenir, kod denetler, plan yeniden çizilir (değişen bayiye)."""
    from beyin import karar as KR, gorsel_okuma as GO
    co = k.d.get("cizim_okuma")
    if (gelen.get("form") or {}).get("tur") == "standart":
        return _cizim_standart(gelen, settings, k, katalog, bayi, proje_koku)
    if medya:
        return _cizim_medya(gelen, settings, k, (cikarim or {}).get("gorsel") or {"durum": "dosya_yok"}, bayi, proje_koku)
    if not gorsel_acik(settings):          # ayar kapandı: açık okuma kapanır, yazı bugünkü yoldan; LLM'le düzeltme ve çizim yok (G7)
        if co:
            k.d.pop("cizim_okuma", None)
            if k.d.get("son_soru_alani") == "cizim_okuma":
                k.d["son_soru_alani"] = None
        if etk is not None and etk.get("tur") == "cizim":
            k.not_dus("gelen", f"buton {etk.get('kimlik')}", {"niyet": "buton", "guven": "yuksek"})
            return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="çizim okuması kapalı",
                                         mesaj=f"Çizimden talep şu an kapalı. Talebinizi yazıyla iletirseniz (örn. {KR.ORNEK_METNI}) "
                                               "ön onay planını hazırlarım.")), {}
        return None
    if etk is not None and etk.get("tur") == "cizim":
        if etk.get("secim") == "d":
            return _cizim_plani(gelen, settings, k, katalog, bayi, proje_koku)
        co["durum"] = "duzeltme"
        k.d["son_soru_alani"] = "cizim_okuma"
        k.not_dus("gelen", "çizim okuması: düzelt", {"niyet": "buton", "guven": "yuksek"})
        return KR._bitir(k, KR.Karar(eylem="sor", soru_alani="cizim_okuma", gerekce="çizim okuması: düzeltme istendi",
                                     mesaj="Neyi düzelteyim? Yazmanız yeterli; örneğin \"salon 20 m²\", \"mutfak penceresi 120x120\" ya da "
                                           "\"veranda arkada değil, solda\".")), {}
    if etk is not None and etk.get("tur") == "soru" and co and co.get("etiket_bekleyen") \
            and str(etk.get("kimlik") or "").startswith("q:etiket_duvar:"):
        return _etiket_komutu(gelen, settings, k, katalog, bayi, proje_koku, duvar=str(etk["kimlik"]).rsplit(":", 1)[1])
    if etk is not None or not co or not (gelen.get("text") or "").strip():
        return None
    son = k.d.get("son_is_emri") or {}
    okumadan = (son.get("talep") or {}).get("kaynak") == GO.KAYNAK and (son.get("yapi") or {}).get("sistem") == "prefabrik"
    if co.get("durum") in ("teyit", "soru", "duzeltme"):
        if talep.niyet == "onay" and (co["durum"] == "teyit" or (co["durum"] == "duzeltme" and not co.get("sorular"))):
            return _cizim_plani(gelen, settings, k, katalog, bayi, proje_koku)     # [Düzelt]'den sonra "doğru": okuma yeniden denetlenir
        if talep.niyet == "onay" and co.get("sorular"):
            # BK-88 (WhatsApp çıkmazı, 27 Kasım): soru beklerken "onaylıyorum" plan değildir; bekleyen soru açıkça yinelenir (LLM yok)
            k.not_dus("gelen", talep.ozet or "", {"niyet": talep.niyet, "guven": talep.guven})
            return KR._bitir(k, KR.Karar(eylem="sor", soru_alani="cizim_okuma", gerekce="çizim okuması: soru beklerken onay",
                                         mesaj=_bekleyen_sorular(co))), {}
        if talep.niyet in ("selam", "soru") or (talep.niyet == "yeni_talep" and talep.katalog_kodu):
            if talep.niyet == "yeni_talep":                    # başka bir talep: okuma kapanır, mesaj bugünkü yoldan
                k.d.pop("cizim_okuma", None); k.d["son_soru_alani"] = None
            return None
        return _cizim_duzeltme(gelen, settings, k, talep, cikarim, katalog, bayi, proje_koku, ek_kaydet, revizyon=bool(co.get("revizyon")))
    if co.get("durum") == "cizildi" and okumadan and k.d.get("asama") in ("onay_bekliyor", "revizyon"):
        # BK-88 (D-163): etiketli plan komutu ("O3 sağa büyüt", "P1 120x180 olsun") LLM'siz, kodla; yoksa bugünkü yol
        from beyin.konusma import MAX_REVIZYON
        if int(k.d.get("revizyon") or 0) + 1 <= MAX_REVIZYON:
            dv = _yazili_duvar(gelen.get("text") or "") if co.get("etiket_bekleyen") else None
            r = _etiket_komutu(gelen, settings, k, katalog, bayi, proje_koku, duvar=dv)
            if r is not None:
                return r
    if co.get("durum") == "cizildi" and okumadan and k.d.get("asama") in ("onay_bekliyor", "revizyon") \
            and (talep.niyet == "revizyon" or (k.d.get("asama") == "revizyon" and talep.niyet in ("diger", "red", "yeni_talep")
                                               and not talep.katalog_kodu)):
        from beyin.konusma import MAX_REVIZYON
        if int(k.d.get("revizyon") or 0) + 1 > MAX_REVIZYON:
            return None                                         # hak doldu: bugünkü yol (karar) yönlendirir
        return _cizim_duzeltme(gelen, settings, k, talep, cikarim, katalog, bayi, proje_koku, ek_kaydet, revizyon=True)
    return None


OKUMA_TEYIDI = ("Seçimlerinizi kaydettim. Planı çizmem için okuduğum yerleşimi onaylayın: \"Doğru\" düğmesine basın. "
                "Hata varsa \"Düzelt\" düğmesine basın.")        # İE-50: standart formunun cevabı, okuma teyidi beklerken


def _bekleyen_sorular(co: dict, son: str = "ölçüyle") -> str:
    """BK-88: soru beklerken gelen cevap okumayı değiştirmedi; bekleyen sorular numaralı ve açıkça yinelenir (çıkmaz olmasın)."""
    s = list(dict.fromkeys(co.get("sorular") or []))
    if len(s) == 1:
        return "Planı çizmem için bu sorunun cevabı lazım: " + s[0] + (f" Cevabı {son} yazın." if son else "")
    return "Planı çizmem için bu soruların cevabı lazım:\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(s, 1)) + (f"\nCevapları {son} yazın." if son else "")


def _yazili_duvar(metin: str) -> str | None:
    """"Hangi duvar?" sorusuna yazılı cevap: yalnız bir duvar sözü ("sol", "sağdan", "ön duvar") → sol | sag | on | arka."""
    from beyin import etiket_komut as EK
    q = re.sub(r"[^\wçğıöşü ]+", " ", (metin or "").lower()).split()
    q = [w for w in q if w not in ("duvar", "duvarı", "duvardan", "taraf", "tarafı", "taraftan", "olsun", "lütfen")]
    if len(q) != 1:
        return None
    d = [a for a, r in EK._DUVAR.items() if r.search(q[0])]
    return d[0] if len(d) == 1 else None


def _etiket_komutu(gelen: dict, settings: dict, k, katalog, bayi, proje_koku: Path | None, duvar: str | None = None) -> tuple | None:
    """BK-88 (D-163; Lokman 28 Kasım 2026 05:59:11 "oda ismi versin büyüt veya küçült desin", kart 06:00:14 "Yarım pano, duvarı
    sorsun"): çizimden çizilmiş planın etiketli görseline göre yazılan komut kodla okunur ve uygulanır; LLM'le düzeltme çağrısı yok.
    Komut yoksa None (bugünkü yol). Yön yazılmamışsa ve iki iç duvar kayabiliyorsa "Hangi duvar?" düğmeyle sorulur."""
    import copy as _copy
    from beyin import etiket_komut as EK, etiketli_plan as EP, karar as KR, gorsel_okuma as GO
    from beyin.sema import Karar
    from motor import geometry as G
    co = k.d["cizim_okuma"]
    son = k.d.get("son_is_emri") or {}
    bek = co.get("etiket_bekleyen") if duvar else None
    try:
        et = EP.etiketler(G.kur(_copy.deepcopy(son)))
    except Exception:
        return None
    metin = bek["metin"] if bek else (gelen.get("text") or "")
    komutlar, sorular = EK.oku(metin, et)
    if not komutlar and not sorular:
        return None
    co.pop("etiket_bekleyen", None)
    if k.d.get("son_soru_alani") == "etiket_duvar":
        k.d["son_soru_alani"] = None
    if bek:
        for km in komutlar:
            if km.cumle == bek["cumle"]:
                km.notlar = [duvar]
    k.not_dus("gelen", "etiketli plan komutu", {"niyet": "revizyon", "guven": "yuksek"})
    no, rev = son.get("is_emri_no"), int(son.get("revizyon") or 1)
    kayit = {"etiket_komutu": True}
    if sorular and not komutlar:
        return KR._bitir(k, Karar(eylem="cevapla", gerekce="etiket komutu: olumsuz ya da soru",
                                  mesaj=f"Planınız ({no} r{rev:02d}) değişmedi. " + " ".join(sorular))), {"kayit": kayit}
    sorulacak, islemler = [], []
    yeni, anladim, olmayan = EK.uygula(son, et, komutlar, sorulacak=sorulacak, islemler=islemler)
    if sorulacak and not anladim:
        km, secenek = sorulacak[0]
        co["etiket_bekleyen"] = {"metin": metin, "cumle": km.cumle}
        soru = next(o for o in olmayan if "?" in o).split(" [")[0]
        return KR._soru(k, "etiket_duvar", soru, [{"id": f"q:etiket_duvar:{d}", "baslik": EK.DUVAR_ADI[d]} for d in secenek]), \
            {"kayit": kayit}
    if not anladim:
        return KR._bitir(k, Karar(eylem="cevapla", gerekce="etiket komutu uygulanamadı",
                                  mesaj=f"Planınız ({no} r{rev:02d}) değişmedi. " + " ".join(olmayan))), {"kayit": kayit}
    co["etiket_islemleri"] = list(co.get("etiket_islemleri") or []) + islemler
    ts = {**(k.d.get("taslak") or {}), "varyantlar": [], "pencereler": []}
    on = "Uygulanan: " + "; ".join(anladim) + "." + (" Uygulayamadığım: " + " ".join(olmayan) if olmayan else "")
    return KR._is_emri_uret(k, bayi, katalog, _copy.deepcopy(yeni), GO.KAYNAK, ts, on_bilgi=on), {"kayit": {**kayit, "uygulanan": anladim}}


def _cizim_sonucu(gelen: dict, settings: dict, k, okuma: dict, dosya: dict | None, bayi, proje_koku: Path | None, mesaj_id: str,
                  bas: str = "", revizyon: bool = False, kayit: dict | None = None, onceki: dict | None = None) -> tuple:
    """Okuma → kod denetimi → bayiye teyit, soru ya da çizilemez (görseliyle). Konuşmaya `cizim_okuma` yazılır. `onceki`: aynı çizimin
    düzeltmeden önceki kaydı; İE-50: giden Standartlar formu ve bayinin ondaki seçimleri düzeltmeyle düşmez."""
    from beyin import karar as KR, gorsel_okuma as GO
    den = GO.denetle(okuma, ayar=_esik(settings))
    den["form_gidiyor"] = not revizyon and not den["cizilemez"] and _standart_formu_gider(gelen, okuma, settings)
    iz = hashlib.sha256(f"{mesaj_id}|{json.dumps(okuma, sort_keys=True)}".encode()).hexdigest()[:10]
    gorsel = _cizim_gorseli(gelen, okuma, den, proje_koku) if settings.get("mesaj_katmani") and den.get("kanonik") and (den["kanonik"] or {}).get("W") else None
    co = {"iz": iz, "okuma": okuma, "sorular": list(den["sorular"]), "dosya": dosya, "mesaj_id": mesaj_id, "revizyon": revizyon,
          "zaman": int(time.time()), **{a: onceki[a] for a in ("standart_iz", "standart", "standart_musteri") if (onceki or {}).get(a)}}
    k.d["cizim_okuma"] = co
    ek = {"gorsel": gorsel, "kayit": {**(kayit or {}), "iz": iz, "sorular": len(den["sorular"]), "cizilemez": list(den["cizilemez"])}}
    if den["cizilemez"]:
        co["durum"] = "devredildi"
        k.d["son_soru_alani"] = None
        mesaj, ek["on_metin"] = GO.cizilemez_metni(okuma, den, on=bas, ek=" " + KR.YONLENDIRME)
        return KR._bitir(k, KR.Karar(eylem="yonlendir", gerekce="çizim okundu, otomatik çizilemez: " + "; ".join(den["cizilemez"])[:200],
                                     mesaj=mesaj)), ek
    if den["sorular"]:
        co["durum"] = "soru"
        k.d["son_soru_alani"] = "cizim_okuma"
        adimli = getattr(k, "adimli", False) and den.get("yapi_turu") != "celik"
        import adim as AD
        mesaj, ek["on_metin"] = GO.soru_metni(okuma, den, gorsel_var=gorsel is not None, on=f"{AD.OKUMA_BASI}\n{bas}" if adimli else bas)
        return KR._bitir(k, KR.Karar(eylem="sor", soru_alani="cizim_okuma", gerekce=f"çizim okuması: {len(den['sorular'])} soru",
                                     mesaj=mesaj)), ek
    co["durum"] = "teyit"
    k.d["son_soru_alani"] = "cizim_okuma"
    butonlar = [{"id": f"c:{iz}:d", "baslik": "Doğru"}, {"id": f"c:{iz}:z", "baslik": "Düzelt"}]
    if getattr(k, "adimli", False) and den.get("yapi_turu") != "celik":
        import adim as AD
        mesaj, ek["on_metin"] = AD.okuma_metni(okuma, den, bas)
    else:
        mesaj, ek["on_metin"] = GO.teyit_metni(okuma, den, gorsel_var=gorsel is not None, on=bas)
    return KR._bitir(k, KR.Karar(eylem="sor", soru_alani="cizim_okuma", gerekce="çizim okundu: teyit", butonlar=butonlar,
                                 mesaj=mesaj)), ek


def _cizim_medya(gelen: dict, settings: dict, k, g: dict, bayi, proje_koku: Path | None) -> tuple:
    from beyin import karar as KR
    k.not_dus("gelen", "çizim gönderdi (" + str(gelen.get("type")) + ")", {"niyet": "yeni_talep", "guven": "orta"})
    kayit = _okuma_kaydi(g)
    if bayi is None:
        return KR._bitir(k, KR.Karar(eylem="yonlendir", gerekce="kayıtsız numara",
                                     mesaj="Bu hat PortatifEv'in kayıtlı bayilerine hizmet verir. Kayıt ve bilgi için lütfen Lokman Bey ile iletişime geçin.")), {}
    if g.get("durum") == "dosya_yok":
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="çizim: dosya indirilemedi",
                                     mesaj="Gönderdiğiniz dosyayı alamadım; yeniden gönderebilir misiniz? Talebinizi yazıyla da iletebilirsiniz.")), \
            {"kayit": kayit, "patrona": f"Portman: {maske(gelen['sender'])} dosya gönderdi ama indirilemedi; panelden bakabilirsiniz."}
    if g.get("durum") == "desteklenmiyor":                    # bugünkü gibi dosya Patron'a da bildirilir (panelde)
        tur = (g.get("dosya") or {}).get("mime") or gelen.get("type")
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="çizim: dosya türü okunmuyor",
                                     mesaj=(g.get("neden") or "") + " Gönderdiğiniz dosyayı Lokman Bey'e ilettim.")), \
            {"kayit": kayit, "patrona": f"Portman: {maske(gelen['sender'])} okunamayan bir dosya gönderdi (tür: {tur}); panelden bakabilirsiniz."}
    okuma = g.get("okuma") or {}
    if okuma.get("tur") != "plan":
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce=f"çizim: plan değil ({okuma.get('tur')})",
                                     mesaj="Gönderdiğiniz resimden plan çıkaramıyorum (ölçülü bir kat planı değil). Dış ölçüyü (örn. 8 × 9 m) ve oda "
                                           "sayısını (örn. 3+1) yazar mısınız? Elinizde ölçülü bir çizim varsa onu da gönderebilirsiniz.")), {"kayit": kayit}
    on_secim = k.d.pop("cizim_on_secim", None)                  # İE-50: okunamayan önceki çizimle giden formdaki seçimler
    if k.d.get("asama") in ("onaylandi", "yonlendirildi"):      # kapanmış proje: yeni çizim yeni talep
        k.sifirla()
    return _cizim_sonucu(gelen, settings, k, okuma, g.get("dosya"), bayi, proje_koku, gelen["id"], kayit=kayit, onceki=on_secim)


def _cizim_duzeltme(gelen: dict, settings: dict, k, talep, cikarim: dict | None, katalog, bayi, proje_koku: Path | None, ek_kaydet,
                    revizyon: bool) -> tuple:
    from beyin import karar as KR, gorsel_okuma as GO
    co = k.d["cizim_okuma"]
    if not revizyon and co.get("sorular") and GO.STANDART_SOZU.search(gelen.get("text") or "") \
            and any("ölçü zinciri" in x for x in co["sorular"]):
        # BK-88 (Lokman, kart 29 Kasım 2026 09:35:20 UTC "Pano ızgarasına uyan"): "standarda göre al" → ızgaraya uyan ölçü (LLM yok)
        st = GO.standart_zincir(co["okuma"])
        if st is not None:
            k.not_dus("gelen", talep.ozet or "", {"niyet": talep.niyet, "guven": talep.guven})
            return _cizim_sonucu(gelen, settings, k, st[0], co.get("dosya"), bayi, proje_koku, gelen["id"],
                                 bas="Standart: " + " ".join(st[1]) + "\n\n", revizyon=False, kayit={"standart_zincir": True}, onceki=co)
    dz = (cikarim or {}).get("gorsel_duzeltme")
    if dz is None:
        dz = gorsel_duzelt(co, gelen.get("text") or "", settings, revizyon=revizyon)
        if ek_kaydet is not None:
            ek_kaydet("gorsel_duzeltme", dz)
    if dz.get("durum") == "tamam" and dz.get("niyet") == "baska_talep":     # bu çizimle ilgisiz: mesaj bugünkü yoldan (not orada düşer)
        if not revizyon:
            k.d.pop("cizim_okuma", None); k.d["son_soru_alani"] = None
        return None
    k.not_dus("gelen", talep.ozet or "", {"niyet": talep.niyet, "guven": talep.guven})
    kayit = _okuma_kaydi(dz)
    if dz.get("durum") != "tamam":
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="çizim düzeltmesi okunamadı",
                                     mesaj="Yazdığınızı şu an işleyemedim; Lokman Bey'e iletiyorum, en kısa sürede dönüş yapılacak.")), \
            {"kayit": kayit, "patrona": f"Portman: {maske(gelen['sender'])} çizim düzeltmesi işlenemedi ({dz.get('hata')}); panelden bakabilirsiniz."}
    if dz.get("niyet") == "iptal":
        k.d.pop("cizim_okuma", None); k.d["son_soru_alani"] = None
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="çizim okuması: bayi vazgeçti",
                                     mesaj="Tamam, çizimden okumayı bıraktım. Yeni bir plan için yazabilir ya da çizim gönderebilirsiniz.")), {"kayit": kayit}
    yeni = dz["okuma"]
    ds = GO.degisenler(co["okuma"], yeni)
    fark = list(dict.fromkeys(list(dz.get("degisenler") or []) + ds))
    if not ds:
        msg = ("İstediğiniz değişikliği okumaya işleyemedim; neyi değiştirelim? Örneğin \"salon 20 m²\" ya da \"mutfak penceresi 120x120\"."
               if revizyon and co.get("durum") == "cizildi" else
               _bekleyen_sorular(co) if co.get("sorular") else       # BK-88: soru bekliyorsa aynı genel cümle yerine soru yinelenir
               "Yazdığınızdan okumada değişecek bir şey çıkaramadım. Neyi düzelteyim? Örneğin \"salon 20 m²\" ya da \"veranda solda\".")
        k.d["son_soru_alani"] = "cizim_okuma"
        return KR._bitir(k, KR.Karar(eylem="sor", soru_alani="cizim_okuma", gerekce="çizim düzeltmesi: değişiklik yok", mesaj=msg)), {"kayit": kayit}
    bas = "Düzelttim: " + "; ".join(fark[:4]) + ".\n\n"
    if revizyon and co.get("durum") == "cizildi":
        # okumadan çizilmiş planın revizyonu: kod denetimi temizse plan doğrudan yeniden çizilir (planın kendisi teyittir)
        esik = _esik(settings)
        den = GO.denetle(yeni, ayar=esik)
        if den.get("cevrim") and not den["sorular"] and not den["cizilemez"]:
            # planın kendisi teyittir; ama bu değişiklikle gelen yeni varsayımlar (ızgara kayması, ölçüsüz pencere …) bayiye yazılır (K21)
            eski = GO.denetle(co["okuma"], ayar=esik)
            yeni_var = (GO.bayi_notlari([n for n in den["notlar"] if n not in eski["notlar"]])          # BK-80: Sade Teknik Türkçe (D-70)
                        + GO.sade_tahminler([t for t in den["tahminler"] if t not in eski["tahminler"]]))
            co.update(okuma=yeni, sorular=[], revizyon=True)
            var = "Varsaydıklarım: " + " ".join(yeni_var) + " " if yeni_var else ""     # BK-80: her biri kendi cümlesi, noktalı
            uzun = len(var) > 300                                   # düğmeli mesajın gövdesine sığmayacaksa önden ayrı metin
            karar, ek = _cizim_plani(gelen, settings, k, katalog, bayi, proje_koku, den=den,
                                     on_not="Uygulanan: " + "; ".join(fark[:4]) + ". " + ("" if uzun else var), kayit=kayit)
            if uzun:
                ek["on_metin"] = ("Bu değişiklikte varsaydıklarım:\n" + "\n".join(f"• {x}" for x in yeni_var))[:GO.METIN_SINIRI]
            return karar, ek
    return _cizim_sonucu(gelen, settings, k, yeni, co.get("dosya"), bayi, proje_koku, gelen["id"], bas=bas, revizyon=revizyon, kayit=kayit, onceki=co)


def _oda_programi(okuma: dict) -> str | None:
    odalar = okuma.get("odalar") or []
    y = sum(1 for o in odalar if o.get("islev") == "yatak_odasi")
    s = sum(1 for o in odalar if o.get("islev") == "salon")
    return f"{y}+{s}" if y or s else None


STANDART_FORM_METNI = ("Çiziminizi aldım. Standart özellikler formda seçili: 2,50 m pano, trapez sac, antrasit çatı, 100 mm dış duvar, "
                      "60 mm iç duvar, asma tavan, beyaz pencere. Değiştirmek isterseniz formu açın.")


def _standart_formu_gider(gelen: dict, okuma: dict, settings: dict) -> bool:
    """Çizimle birlikte Standartlar formu gider mi (D-148)? Çelik okumada, form ayarda yokken ve talep formla geldiyse gitmez. Varsayım
    mesajı da bunu okur: "Standartlar formda seçili" yalnız form gidiyorsa yazar (`gorsel_okuma.bayi_notlari`)."""
    return bool(okuma.get("yapi_turu") != "celik" and not gelen.get("form") and settings.get("mesaj_katmani")
                and form_kimligi(settings, "standart"))


ERKEN_FORM_METNI = ("*Adım 1 / 6 · Çiziminizi okuyorum*\nOkuma 1–2 dakika sürer. Bu sürede özellikleri seçin. "
                    "Standartlar formda seçili gelir.")
ERKEN_FORMSUZ = "*Adım 1 / 6 · Çiziminizi okuyorum*\nOkuma 1–2 dakika sürer. Önceki özellik seçimlerinizi kullanacağım."
_CELIK_SOZU = re.compile(r"\bçelik", re.IGNORECASE)


def erken_standart_formu(gelen: dict, d: dict | None, settings: dict, dosya: dict | None, sira: int) -> dict | None:
    """İE-50 (Lokman, 26 Aralık 2026 20:31:33 UTC: "öyle yap bot çizimi okuyana kadar özellikler gitsin"): dosya inince, okuma başlamadan
    giden Standartlar formu. Adım kapalıyken, talep formundan gelen dosyada, okunmayan dosyada ve çelik olduğu belli talepte (altyazı, açık
    taslak ya da bayi kartı) None. Seçimler önceki çizimde kaydedildiyse (`cizim_on_secim`) form yeniden gitmez."""
    from beyin import gorsel_okuma as GO
    import standart_adimi as SA
    import talep_formu as TF
    d = d or {}
    if not SA.acik(settings) or not dosya or not dosya.get("yol") or not _standart_formu_gider(gelen, {}, settings):
        return None
    bilgi = _dosya_bilgisi(dosya)
    if GO.okunabilir_mi(bilgi["mime"], bilgi["boyut"]) or _CELIK_SOZU.search(gelen.get("text") or ""):
        return None
    if "celik" in ((d.get("taslak") or {}).get("yapi_turu"), TF.kart_varsayilanlari(gelen.get("bayi")).get("yapi")):
        return None
    if (d.get("cizim_on_secim") or {}).get("standart"):
        return giden_metin(gelen, ERKEN_FORMSUZ, sira)
    return giden_form(gelen, ERKEN_FORM_METNI, sira, "standart", settings, TF.standart_tokeni(satir_id(gelen["id"], 0)[4:16]), {})


def erken_formu_bagla(gelen: dict, k) -> str | None:
    """İE-50: erken giden formun belirteci bu çizimin okumasına yazılır. Okuma olmadıysa (resim plan değil, okuma hatası) seçimler sonraki
    çizim için `cizim_on_secim`de bekler. Dönen: çelik okumada bayiye not (form prefabrik içindir), yoksa None."""
    iz = satir_id(gelen["id"], 0)[4:16]
    co = k.d.get("cizim_okuma") or {}
    if co.get("mesaj_id") != gelen["id"]:
        k.d["cizim_on_secim"] = {**(k.d.get("cizim_on_secim") or {}), "standart_iz": iz}
        return None
    co["standart_iz"] = iz
    return "Gönderdiğim özellik formu prefabrik ev içindir. Çelik evde formu doldurmayın." if (co.get("okuma") or {}).get("yapi_turu") == "celik" else None


def standart_formu_satiri(gelen: dict, k, settings: dict) -> dict | None:
    """D-148 (Lokman, 23 Kasım 2026 11:55:43 UTC; 24 Kasım 06:55:41 UTC "sana elle çizim geldiği anda formu gönder"): bayi çizimi formsuz
    gönderdiyse okumanın cevabıyla birlikte standart formu gider (tek ekran, standartlar seçili). Yalnız prefabrik okumada (çelik okumada
    çelik formu ayrı), form kimliği ayarda varsa (`talep_formu.standart_flow_id`) ve mesaj katmanı açıkken; yoksa None (bugünkü yol).
    İE-50: adım açıkken de çizimle gider (Lokman, 26 Aralık 2026 20:30:08 UTC: "form baştan gelince açıkcası can alıcı duruyor"); bayi
    doldurmadan planı onaylarsa form onaydan sonra yeniden gelir."""
    import talep_formu as TF
    co = k.d.get("cizim_okuma") or {}
    if (not co or co.get("revizyon") or co.get("standart") or co.get("durum") not in ("teyit", "soru")
            or not _standart_formu_gider(gelen, co.get("okuma") or {}, settings)):
        return None
    iz = satir_id(gelen["id"], 0)[4:16]
    co["standart_iz"] = iz
    return giden_form(gelen, STANDART_FORM_METNI, 0, "standart", settings, TF.standart_tokeni(iz), {})


def _secim_metni(sd: list[str]) -> str:
    return ("Standart dışı seçimleriniz: " + ", ".join(sd) + ". ") if sd else "Standart özellikler aynen kaldı. "


def _cizim_standart(gelen: dict, settings: dict, k, katalog, bayi, proje_koku: Path | None) -> tuple:
    """D-148: standart formunun cevabı (LLM'siz). Plan çizilmeden geldiyse seçimler okumaya yazılır, plan onlarla çizilir. Plan çizildikten
    sonra geldiyse standart dışı seçim (ya da müşteri adı, teslim yeri) aynı planı yeni revizyonla çizer; seçim değişmediyse plan aynı kalır."""
    from beyin import karar as KR, gorsel_okuma as GO
    import talep_formu as TF
    oz = gelen.get("form") or {}
    co = k.d.get("cizim_okuma")
    m = TF.TOKEN.match(oz.get("token") or "")
    k.not_dus("gelen", "standart formu", {"niyet": "form", "guven": "yuksek"})
    on = k.d.get("cizim_on_secim") or {}
    if m and m.group(2) == on.get("standart_iz") and m.group(2) != (co or {}).get("standart_iz"):      # İE-50: resim okunamadı, seçim bekler
        bo, mus = TF.standart_ozellikleri(oz)
        k.d["cizim_on_secim"] = {**on, "standart": bo, "standart_musteri": {**(on.get("standart_musteri") or {}), **mus}}
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="standart formu: çizim bekleniyor", mesaj=_secim_metni(TF.standart_disi(oz))
                                     + "Seçimlerinizi kaydettim. Ölçülü çizimi gönderin; planı bu seçimlerle çizerim.")), {}
    if co and m and m.group(2) == co.get("standart_iz") and (co.get("okuma") or {}).get("yapi_turu") == "celik":
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="standart formu: çizim çelik",
                                     mesaj="Bu form prefabrik ev içindir. Çiziminiz çelik ev; formdaki seçimleri kullanmadım. "
                                           "Değişiklik isterseniz yazın.")), {}
    if not co or not m or m.group(2) != co.get("standart_iz"):
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="standart formu: eski ya da tanınmayan",
                                     mesaj="Bu form güncel çiziminize ait değil. Değişikliği yazarak iletirseniz devam ederim.")), {}
    bo, mus = TF.standart_ozellikleri(oz)
    sd = TF.standart_disi(oz)
    eski_bo, eski_mus = co.get("standart") or {}, co.get("standart_musteri") or {}
    yeni_mus = {**eski_mus, **mus}                 # İE-53: formda ad yazılmadıysa kişi kartının adı kalır
    co["standart"], co["standart_musteri"] = bo, yeni_mus
    secim = _secim_metni(sd)
    if co.get("durum") == "devredildi":            # İE-50: form okumadan önce gitti; çizim otomatik çizilemedi, Lokman'da
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="standart formu: çizim Lokman'da", mesaj=secim + "Seçimlerinizi kaydettim. "
                                     "Çiziminize Lokman Bey bakıyor; size dönüş yapacak.")), \
            {"patrona": f"Portman: {maske(gelen['sender'])} çizimi için özellik seçti. " + (("Standart dışı: " + ", ".join(sd) + ".") if sd else "Özellikler standart.")}
    if co.get("durum") != "cizildi":
        karar = KR.Karar(eylem="cevapla", gerekce="standart formu: plan öncesi kaydedildi", mesaj=secim + "Plan bu seçimlerle çizilecek.")
        if co.get("durum") in ("teyit", "soru", "duzeltme"):   # İE-50: plan bayinin cevabını bekler; "çizilecek" deyip susulmaz (canlı, 25 Aralık 10:38)
            k.d["son_soru_alani"] = "cizim_okuma"
            if co.get("sorular"):
                karar.mesaj = secim + "Seçimlerinizi kaydettim.\n\n" + _bekleyen_sorular(co, son="")
            elif co["durum"] == "teyit":
                karar.mesaj = secim + OKUMA_TEYIDI
                karar.butonlar = [{"id": f"c:{co['iz']}:d", "baslik": "Doğru"}, {"id": f"c:{co['iz']}:z", "baslik": "Düzelt"}]
            else:
                karar.mesaj = secim + "Seçimlerinizi kaydettim. Çizimde neyi düzelteyim? Yazın; plan ondan sonra çizilir."
        return KR._bitir(k, karar), {"kayit": {"standart": len(sd)}}
    son = k.d.get("son_is_emri") or {}
    if (son.get("talep") or {}).get("kaynak") != GO.KAYNAK or (bo == eski_bo and yeni_mus == eski_mus) or (not sd and not mus and not eski_bo):
        no, rev = _form_plani(k.d)
        return KR._bitir(k, KR.Karar(eylem="cevapla", gerekce="standart formu: plan değişmedi",
                                     mesaj=secim + (f"Planınız ({no} r{rev:02d}) değişmedi." if no else ""))), {"kayit": {"standart": len(sd)}}
    co.update(revizyon=True)
    k.d["cizim_okuma"] = co
    return _cizim_plani(gelen, settings, k, katalog, bayi, proje_koku, on_not=secim, kayit={"standart": len(sd)})


def _cizim_plani(gelen: dict, settings: dict, k, katalog, bayi, proje_koku: Path | None, den: dict | None = None, on_not: str = "",
                 kayit: dict | None = None) -> tuple:
    """Teyit edilmiş okuma → plan. Prefabrik: İş Emri şablonu (`gorsel_okuma.is_emri_prefabrik`) → `karar._is_emri_uret` (numara, künye,
    revizyon; Motor worker'da çizer). Çelik: İE-14 denetçisinin tanımı → üretilen aday → `karar._celik_dali` (r01). Yeni çizim yeni
    projedir (konuşma sıfırlanır); okumadan çizilmiş planın revizyonu aynı projede sürer."""
    from beyin import karar as KR, gorsel_okuma as GO
    co = dict(k.d["cizim_okuma"])
    k.not_dus("gelen", "çizim okuması: doğru", {"niyet": "onay", "guven": "yuksek"})
    if den is None:
        den = GO.denetle(co["okuma"], ayar=_esik(settings))
    ek = {"kayit": {**(kayit or {}), "iz": co.get("iz"), "cizim": True}}
    if den["sorular"] or den["cizilemez"] or not den.get("cevrim"):       # teyitten sonra değişen durum (ör. Motor sürümü): yeniden sunulur
        return _cizim_sonucu(gelen, settings, k, co["okuma"], co.get("dosya"), bayi, proje_koku, co.get("mesaj_id") or gelen["id"],
                             revizyon=bool(co.get("revizyon")), kayit=kayit, onceki=co)
    revizyon = bool(co.get("revizyon")) and ((k.d.get("son_is_emri") or {}).get("talep") or {}).get("kaynak") == GO.KAYNAK
    from kisi import bekleyen_ad                   # İE-53: müşterinin adı kişi kartından (yeni plan) ya da planın kaydından (sürüm)
    ad = ((k.d.get("taslak") or {}).get("musteri") or {}).get("ad") if revizyon else bekleyen_ad(k.d)
    mus = {**({"ad": ad} if ad else {}), **(co.get("standart_musteri") or {})}
    if not revizyon:
        k.sifirla()
    co["durum"] = "cizildi"; co["sorular"] = []
    if mus:
        co["standart_musteri"] = mus
    k.d["cizim_okuma"] = co
    k.d["son_soru_alani"] = None
    program = _oda_programi(co["okuma"])
    kan = den["kanonik"]
    ozet = f"Çiziminizdeki plan ({GO._m(kan['W'])} × {GO._m(kan['H'])} m" + (f", {program}" if program else "") + ")."
    ts = {"ozet": ozet, "varyantlar": [], "pencereler": [], "oda_programi": program, "yapi_turu": den["yapi_turu"], **({"musteri": mus} if mus else {})}
    if den["yapi_turu"] == "celik":
        c = den["cevrim"]
        aday = KR.uretilen_aday({"tanim": c["tanim"], "ozet": c.get("ozet"), "plan": c["plan"], "yol": "cizim"},
                                {"mesaj_id": co.get("mesaj_id"), "talep": {"oda_programi": program}}, None)
        aday.update(gosterim="Çiziminizdeki plan", sunum={**aday["sunum"], "ad": "Bayi çizimi (TASLAK)"})
        k.d["uretilen_plan"] = aday
        k.d["taslak"] = {**ts, "katalog_kodu": aday["kod"]}
        k.d["asama"] = "topluyor"
        return KR._celik_dali(k, bayi, katalog, aday, k.d["taslak"]), ek
    if co.get("standart"):                     # D-148: standart formunun seçimleri (İş Emri'ne `form_ozellik` işler)
        ts.update(form="prefabrik", bina_ozellikleri=dict(co["standart"]))
    k.d["taslak"] = {"ozet": ozet, "oda_programi": program, "yapi_turu": "prefabrik", **({"musteri": dict(mus)} if mus else {})}
    sablon = den["cevrim"]["is_emri"]
    if revizyon and co.get("etiket_islemleri"):      # BK-88: etiket komutuyla yapılan değişiklik okumanın revizyonunda kaybolmaz
        from beyin import etiket_komut as EK
        sablon, dusen = EK.tekrar_uygula(sablon, co["etiket_islemleri"])
        if dusen:
            on_not = (on_not + " " if on_not else "") + "Önceki değişikliklerden bu planda uygulanamayan: " + ", ".join(dusen) + "."
    elif not revizyon:
        co.pop("etiket_islemleri", None)
    return KR._is_emri_uret(k, bayi, katalog, sablon, GO.KAYNAK, ts, on_bilgi=on_not), ek


def plan_uret(talep: dict, ayar: dict) -> dict:
    """İE-14 r3: üretici (`beyin/plan_uretici.uret`): program → bankadan uyarlama → çözücü → en son sınırlı LLM programı. LLM koordinat
    yazmaz; çoğu talepte hiç çağrılmaz. Sonuç kayda yazılabilir biçimde (istisna fırlatmaz)."""
    from beyin import plan_uretici as PU
    try:
        h = _hazir(ayar)
        s = PU.uret(talep, ayar={"acik": True, **{a: ayar[a] for a in ("model", "effort", "en_cok_cagri", "timeout_s", "max_tokens", "backend")
                                                  if a in ayar}}, hazir=(h.get("uretim", h) if isinstance(h, dict) else None))
    except Exception as e:                                       # beklenmeyen: kayda hata yazılır, yeniden denenen iş çağırmaz
        s = {"durum": "hata", "hata": maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}"), "adaylar": [], "denemeler": [], "cagri": 0,
             "girdi_token": 0, "cikti_token": 0}
    log("plan üretimi:", s.get("durum"), "yol", s.get("yol"), "aday", len(s.get("adaylar") or []), "çağrı", s.get("cagri"))
    return s


def plan_dogrulamasi(aday: dict, kart: str | None) -> dict | None:
    """İE-14 r3 (P1): üretilen planın çok durumlu doğrulama raporu; kartın klasörüne `dogrulama.json` (bayiye gitmez). İstisna fırlatmaz."""
    try:
        from beyin import plan_dogrulama as D
        cikti = Path(kart).parent if kart else None
        r = D.rapor(aday.get("denetim") or {}, aday.get("tanim"), cikti)
        if cikti:
            D.yaz(r, cikti / "dogrulama.json")
        return r
    except Exception as e:
        log("doğrulama raporu yazılamadı:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}"))
        return None


def llm_once_revizyon(k, talep, gelen: dict, etk, cikarim: dict | None, settings: dict, katalog, ek_kaydet) -> tuple[dict | None, dict | None]:
    """İE-14 PR-3: çelik revizyon mesajı (yazılı, düğme değil) karardan önce LLM-önce okunur; karar sonucu kodla denetler. Yeni plan
    (`YENI-…`, `plan_uretimi.acik`) → `plan_duzenle` (en çok 3 çağrı); banka modeli (`llm_once_revizyon.acik`) → `degisiklik_oku` (1 çağrı).
    Sonuç iş satırına yazılır (`ek_kaydet`); yeniden denenen iş çağırmaz. Revizyon hakkı dolmuşsa ya da okuma sorusu askıdaysa çağrılmaz."""
    from beyin.konusma import MAX_REVIZYON
    from beyin import numara
    metin = numara.maskele((gelen.get("text") or "").strip())      # KVKK: LLM'e numara tam maskeli (son dört hane de gitmez)
    from beyin.karar import ESKI_TASLAK_SORUSU
    son_y = (k.d.get("son_is_emri") or {}).get("yapi") or {}
    # kapanış incelemesi: ücretli çağrı yalnız karar revizyon yoluna girecekse — plan bayide (onay bekliyor ya da "Revize et" denmiş),
    # askıda D-01 / seçenek / okuma sorusu yok, revizyon hakkı var
    if etk is not None or talep.niyet != "revizyon" or son_y.get("sistem") != "celik" or not metin \
            or k.d.get("asama") not in ("onay_bekliyor", "revizyon") or k.d.get("bekleyen_talep") \
            or int(k.d.get("revizyon") or 0) + 1 > MAX_REVIZYON \
            or k.d.get("son_soru_alani") in ("okuma", "okuma_olcu", "okuma_metin", "secenek", ESKI_TASLAK_SORUSU):
        return None, None
    temel = f"{(k.d.get('son_is_emri') or {}).get('is_emri_no')}:{(k.d.get('son_is_emri') or {}).get('revizyon')}"

    def onceki(anahtar):                               # yeniden denemede yalnız aynı plana karşı hesaplanmış sonuç kullanılır
        v = (cikarim or {}).get(anahtar)
        return v if v is not None and v.get("_temel") == temel else None
    yeni_mi = str(son_y.get("kod") or "").startswith("YENI-")
    u = k.d.get("uretilen_plan") or {}
    # kural yoluyla değişiklik almış yeni plan LLM'e yeniden yazdırılmaz (o değişiklikler plan şemasında yok, düşerdi): kural okuması sürer
    if yeni_mi and u.get("plan") and not son_y.get("degisiklikler") and (settings.get("plan_uretimi") or {}).get("acik"):
        pd = onceki("plan_duzenleme")
        if pd is None:
            pd = {**plan_duzenle(u["plan"], metin, {"oda_programi": u.get("oda_programi")}, settings.get("plan_uretimi") or {}), "_temel": temel}
            if ek_kaydet is not None:
                ek_kaydet("plan_duzenleme", pd)
        return pd, None
    lo_ayar = settings.get("llm_once_revizyon") or {}
    mod = okuma_modu(lo_ayar)
    if not yeni_mi and mod == "acik":
        lo = onceki("degisiklik")
        if lo is None:
            germe = {"germe": True} if (settings.get("banka_germe") or {}).get("acik") else {}   # kapalıyken çağrı bugünküyle aynı
            lo = {**degisiklik_oku(son_y, metin, katalog, lo_ayar, **germe), "_temel": temel}
            if ek_kaydet is not None:
                ek_kaydet("degisiklik", lo)
        return None, lo
    if not yeni_mi and mod == "golge":                    # r3 P4: kural karar verir; LLM okuması yalnız kayda ve kıyasa (bayiye gitmez)
        lg = onceki("degisiklik_golge")
        if lg is None:
            lg = {**degisiklik_oku(son_y, metin, katalog, lo_ayar), "_temel": temel}
            if ek_kaydet is not None:
                ek_kaydet("degisiklik_golge", lg)
        k.llm_golge = lg
    return None, None


def okuma_modu(lo_ayar: dict) -> str:
    """`llm_once_revizyon.mod`: kapali | golge | acik; `mod` yoksa geriye uyum (`acik: true` → acik)."""
    m = lo_ayar.get("mod")
    if m in ("kapali", "golge", "acik"):
        return m
    return "acik" if lo_ayar.get("acik") else "kapali"


def okuma_kiyasi(son_y: dict, metin: str, katalog, lg: dict) -> dict | None:
    """Gölge kipinde iki okumanın kıyası (`beyin/okuma_kiyas.py`): açık planın tablosuna karşı kural ve LLM okuması, sınıf. Metin satıra
    yazılmaz (mesajlar tablosunda). İstisna fırlatmaz."""
    from beyin import celik_okuma as CO, okuma_kiyas as OK, varyant
    try:
        t = _cizim_tanimi(son_y["tanim"], son_y.get("degisiklikler"))
        y = varyant._kur(t)
        aday = katalog.aday(son_y.get("kod")) or {}
        taban = katalog.aday(aday.get("referans_model")) if aday.get("referans_model") else None
        kat = taban if (taban and taban.get("varyantlar")) else aday
        kodlar = {kat["kod"], *(kat.get("varyantlar") or [])} if kat.get("varyantlar") else set()
        k = OK.kiyas(metin, t, kat if kat.get("varyantlar") else None, lg, CO.pencere_adaylari(t, y), kodlar, y)
        return {"model": son_y.get("kod"), "kural": OK.kayit_ozeti(k["kural"]), "llm": OK.kayit_ozeti(k["llm"]), "sinif": k["sinif"],
                **{a: lg.get(a) or 0 for a in ("cagri", "girdi_token", "cikti_token")}}
    except Exception as e:
        log("okuma kıyası yapılamadı:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}"))
        return None


def _hazir(ayar: dict):
    """manuel arka uç (yerel test; LLM çağrısı yok): kayıtlı cevap `hazir_dosya`dan. İE-14 r3: üretim ve yeni plan düzenlemesi aynı dosyada
    `uretim` ({program, yeniden}) ve `duzenleme` (işlem listesi) anahtarlarıyla ayrılabilir."""
    return json.loads(Path(ayar["hazir_dosya"]).read_text(encoding="utf-8")) if ayar.get("backend") == "manuel" else None


def plan_duzenle(plan: dict, metin: str, talep: dict, ayar: dict) -> dict:
    """İE-14 r3: yeni planın revizyonu (`beyin/plan_islem.duzenle`): LLM isteği koordinatsız işlemlere çevirir (1 çağrı, ücretli), kod
    uygular, denetçi karar verir. İstisna fırlatmaz."""
    from beyin import plan_islem as PI
    try:
        h = _hazir(ayar)
        s = PI.duzenle(plan, metin, talep, ayar={a: ayar[a] for a in ("model", "effort", "timeout_s", "max_tokens", "backend") if a in ayar},
                       hazir=(h.get("duzenleme", h) if isinstance(h, dict) else None))
    except Exception as e:
        s = {"durum": "hata", "hata": maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}"), "denemeler": [], "cagri": 0, "girdi_token": 0, "cikti_token": 0}
    log("plan düzenleme:", s.get("durum"), "işlem", len(s.get("islemler") or []), "çağrı", s.get("cagri"))
    return s


def degisiklik_oku(son_y: dict, metin: str, katalog, ayar: dict, germe: bool = False) -> dict:
    """İE-14 PR-3: banka modelinin revizyonu LLM-önce (`degisiklik_okuyucu.oku`; 1 çağrı). Tablo: son planın pencereleri (değişikliklerle),
    modelin çatı seçenekleri, dış karkas. İE-23 PR-2a (`germe`, ayar `banka_germe.acik`): son planın yapı kimliğinden odalar da (oda
    büyütme / küçültme). İstisna fırlatmaz."""
    from beyin import celik_okuma as CO, degisiklik_okuyucu as DO, varyant
    try:
        t = _cizim_tanimi(son_y["tanim"], son_y.get("degisiklikler"))
        pencereler = CO.pencere_adaylari(t, varyant._kur(t))
        aday = katalog.aday(son_y.get("kod")) or {}
        taban = katalog.aday(aday.get("referans_model")) if aday.get("referans_model") else None
        kat = taban if (taban and taban.get("varyantlar")) else aday
        catilar = [{"kod": x["kod"], "ad": (x.get("sunum") or {}).get("cati_adi") or ""} for x in
                   [kat] + [katalog.aday(v) for v in kat.get("varyantlar") or []] if x] if kat.get("varyantlar") else []
        dis140 = "140" in str((t.get("duvar_siniflari") or {}).get("dis", {}).get("profil", ""))
        odalar = None
        if germe:
            from beyin import yapi_kimligi as YK
            odalar = YK.tanimdan(t)["anlamsal"]["mahaller"]
        return DO.oku(metin, pencereler, catilar, dis140, ayar={a: ayar[a] for a in ("model", "effort", "timeout_s", "backend") if a in ayar},
                      hazir=_hazir(ayar), odalar=odalar)
    except Exception as e:
        return {"durum": "hata", "islemler": [], "bilgi": [], "cagri": 0, "hata": maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}")}


def kart_son_yeri(k, proje_koku: Path | None) -> None:
    """İE-14: yeni planların kartları hazırlık klasöründe çizilir; kalıcı akış `<ad>/r01`'i projects/'e taşır (`kalici._yerlestir`). Konuşmadaki
    yollar (sonraki set sunumları; r3: iki yeni plan) taşınan yere çevrilir."""
    if not proje_koku:
        return
    planlar = [k.d.get("uretilen_plan") or {}] + list(k.d.get("uretilen_planlar") or [])
    for u in planlar:
        g = u.get("gorsel")
        if not (g and str(g).startswith(str(proje_koku))):
            continue
        son = str(KANAL / "projects" / Path(g).relative_to(Path(proje_koku)))
        for x in planlar + list((k.d.get("secenek_seti") or {}).get("adaylar") or []):
            if x.get("gorsel") == g:
                x["gorsel"] = son


def plan_karti(tanim: dict | None, gelen: dict, proje_koku: Path | None, sira: int = 1) -> str | None:
    """İE-14: yeni planın seçenek kartı (`<kod>_bayi_gorsel.png`, perspektifsiz; genel motor). Üretilemezse None (set görselsiz gider).
    r3: ikinci yeni planın klasörü `-2` ekiyle."""
    if not tanim:
        return None
    try:
        from motor.genel import uret as U
        kok = (Path(proje_koku) if proje_koku else KANAL / "projects") / (f"YENI-{satir_id(gelen['id'], 0)[4:16]}" + ("" if sira == 1 else f"-{sira}"))
        kok.mkdir(parents=True, exist_ok=True)
        yol = kok / "tanim.json"
        yol.write_text(json.dumps(tanim, ensure_ascii=False), encoding="utf-8")
        U.uret(yol, kok / "r01", is_emri_no="YENI", revizyon=1, perspektif=False, bayi=True)     # r01: kalıcı akış projects/'e taşır
        kart = kok / "r01" / f"{U.kod_govde(tanim)}_bayi_gorsel.png"
        return str(kart) if kart.is_file() else None
    except Exception as e:
        log("yeni plan kartı üretilemedi:", maske_numaralar(f"{type(e).__name__}: {str(e)[:160]}"))
        return None


def KT_KOK() -> Path:
    from beyin import katalog as KT
    return KT.SABLON_DIR


def motor_sec(ie: dict):
    """İE-08 (D-08): zarfın `yapi.sistem`i motoru seçer: 'celik' → genel motor (`cizim_genel`), yoksa pano birimli Motor (`dxf_out.uret`).
    Çağrı anında bakılır: testler `dxf_out.uret`'i sahte üreticiyle değiştirir. Dönen: (ad, uret(ie, hedef) → manifest)."""
    if (ie.get("yapi") or {}).get("sistem") == "celik":
        return "genel", cizim_genel
    from motor import dxf_out
    return "pano", dxf_out.uret


def cizim_genel(ie: dict, hedef: Path) -> dict:
    """Çelik İş Emri → genel motor (İE-08 A3). Tanım zarfta gömülü değildir: `modeller/<kod>.json` yüklenir, sha256 doğrulanır,
    `yapi.degisiklikler` sırayla uygulanır (A4, PR-2b: `beyin/varyant.tanim_uygula`), tanım `hedef/tanim.json`'a yazılır ve
    `motor.genel.uret` (perspektifli; VTK yoksa görsel perspektifsiz, iş düşmez) güncel kural kitabıyla (sürümle gider) koşar.
    Antet bilgisi zarfın `bilgi`sinden (D-09). Manifest prefabrik Motor'unkiyle aynı anahtarları taşır (`pdf`, `pdf_sha256`, `warnings`)."""
    from motor.genel import uret as U
    from beyin import celik as C
    y = ie.get("yapi") or {}
    if C.tanim_gomulu(y):                                       # İE-14 (D-18): üretilen planın tanımı zarfta gömülü; kanonik sha
        if not C.tanim_dogrula(y):
            raise ValueError(f"gömülü tanım zarftaki sha ile uyuşmuyor: {y.get('kod')}")
    else:
        tanim_yolu = KOD.parent / str(y.get("tanim") or "")
        if not y.get("tanim") or not tanim_yolu.is_file():
            raise FileNotFoundError(f"model tanımı yok: {y.get('tanim')}")
        if y.get("tanim_sha256") and hashlib.sha256(tanim_yolu.read_bytes()).hexdigest() != y["tanim_sha256"]:
            raise ValueError(f"model tanımı zarftaki sha ile uyuşmuyor: {y.get('tanim')}")
    t = _cizim_tanimi(y["tanim"], y.get("degisiklikler"))
    hedef = Path(hedef); hedef.mkdir(parents=True, exist_ok=True)
    calisma = hedef / "tanim.json"
    calisma.write_text(json.dumps(t, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    return U.uret(calisma, hedef, is_emri_no=no, revizyon=rev, set_yolu=None, yontem=y.get("yontem") or "panel", perspektif=True, bayi=True,
                  kaynak=f"İş Emri {no} r{rev:02d} ({y.get('referans_model') or y.get('kod')})", bilgi=ie.get("bilgi"))


_PLAN_HAZIR = re.compile(r"\s*Ön onay planınız hazır[^.]*\.")


def plan_hazir_sozsuz(metin: str) -> str:
    """BK-80 (D-155; 26 Kasım canlı denemesi, Lokman kart 06:41:28 UTC "Evet, dördü de bakımda"): plan Motor'un doğrulamasından geçmezse
    PDF ve görsel gitmez; bayiye önce "Ön onay planınız hazır; plan görseli ve PDF ektedir.", sonra "doğrulamadan geçmedi" gidiyordu. Karar
    metninden "planınız hazır" cümlesi (ve aynı cümledeki ek sözü, r02'nin görünüş notu) çıkar; özet ve uyarılar kalır. Metin bundan başka
    bir şey söylemiyorsa boş döner; o zaman bayiye yalnız "doğrulamadan geçmedi" cümlesi gider."""
    return _PLAN_HAZIR.sub("", metin).strip()


PLAN_YENIDEN_GEREKCE = "plan yeniden gönderildi"      # beyin.karar.PLAN_YENIDEN ile aynı (test denetler)
PLAN_YENIDEN_YOK = "Planınızın dosyasını şu an bulamadım. Lokman Bey'e iletiyorum, en kısa sürede dönüş yapılacak."


def _plan_dosyasi(ie: dict, hedef: Path, m: dict) -> dict:
    """Bir planın gönderilecek dosyaları {"pdf", "ad", "gorsel"}; `hedef` planın klasörü, `m` Motor'un manifest'i."""
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    pdf = hedef / str(m["pdf"])
    celik = (ie.get("yapi") or {}).get("sistem") == "celik"
    ad = f"Portman_{no}_r{rev:02d}.pdf" if celik else pdf.name
    gorsel = None
    for g in ((str(m.get("bayi_gorsel") or ""), str(m.get("plan_bayi") or "")) if celik else ("plan_bayi.png",)):
        if g and (hedef / g).is_file():
            gorsel = {"file": str(hedef / g), "filename": g, "sha256": _sha(hedef / g), "mime": "image/png"}
            break
    return {"pdf": pdf, "ad": ad, "gorsel": gorsel}


def plan_dosyalari(k, proje_koku: str | Path | None) -> dict | None:
    """Konuşmanın son planının (son_is_emri) dosyaları (`_plan_dosyasi`). Klasör `projects/<no>/rNN`; PDF Motor'un manifest'inden
    (`manifest.json › pdf`, çelikte görünen ad `Portman_<no>_rNN.pdf`), görsel prefabrikte `plan_bayi.png`, çelikte bayi görseli."""
    ie = k.d.get("son_is_emri") or {}
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    if not no:
        return None
    # Kalıcı akış her mesajı yeni bir hazırlık klasörüne (proje_koku) yazar; önceki planın dosyaları projects/'e taşınmıştır. Canlı
    # deneme 29 Kasım 2026 (tur 3, "pdf açılmıyor"): yalnız hazırlıkta aranınca "bulamadım" gitti. Önce hazırlık, sonra projects/.
    for kok in dict.fromkeys(x for x in (Path(proje_koku) if proje_koku else None, KANAL / "projects") if x is not None):
        h = kok / no / f"r{rev:02d}"
        mm = oku(h / "manifest.json", {}) or {}
        if mm.get("pdf") and (h / str(mm["pdf"])).is_file():
            return _plan_dosyasi(ie, h, mm)
    return None


def onay_dugmesi_gerekir(k) -> bool:
    """Konuşmanın planı onay bekliyor mu (çatı adımı değil): planla birlikte [Onayla] [Revize et] gider."""
    return k.d.get("asama") == "onay_bekliyor" and not k.d.get("cati_adimi")


def plan_dugmeleri(k) -> list[tuple[str, str]]:
    """Konuşmanın planıyla birlikte giden düğmeler: onay bekleyen planda [Onayla] [Revize et]; İE-50: özet cevap bekliyorsa özetin düğmeleri
    ([Teklif iste] [Değiştir]); öteki durumda yok."""
    import standart_adimi as SA
    if (SA.aktif(k.d) or {}).get("durum") == "ozet":
        return [(b["id"], b["baslik"]) for b in SA.ozet_dugmeleri(k.d)]
    no, rev = _form_plani(k.d)
    return [(f"o:{no}:{rev}", "Onayla"), (f"r:{no}:{rev}", "Revize et")] if onay_dugmesi_gerekir(k) else []


def plan_yeniden_satirlari(gelen: dict, k, metin: str, proje_koku: str | Path | None, katman: bool, ad: str | None = None) -> list[dict]:
    """Tur 3 (S19, S20): konuşmanın son planının dosyaları yeniden (`plan_dosyalari`), düğmeleriyle (`plan_dugmeleri`). Dosya yoksa boş
    liste (çağıran bayiye söyler)."""
    dosya = plan_dosyalari(k, proje_koku)
    return _plan_satirlari(gelen, k.d["son_is_emri"], metin, dosya, katman, plan_dugmeleri(k), ad=ad) if dosya else []


def plan_dosya_satirlari(gelen: dict, ie: dict, pdf: Path, metin: str, dugmeler: list[tuple[str, str]], taslak: bool, ad: str | None = None) -> list[dict]:
    """İE-53 ("Planlarım"): kayıttaki bir planın görseli ve PDF'i (`revizyonlar.pdf_yolu`). Dosya yoksa boş liste."""
    if not pdf.is_file():
        return []
    m = {**(oku(pdf.parent / "manifest.json", {}) or {}), "pdf": pdf.name}
    return _plan_satirlari(gelen, ie, metin, _plan_dosyasi(ie, pdf.parent, m), True, dugmeler, taslak, ad)


def _plan_satirlari(gelen: dict, ie: dict, metin: str, dosya: dict, katman: bool, dugmeler: list[tuple[str, str]], taslak: bool = True,
                    ad: str | None = None) -> list[dict]:
    """`taslak`: belgenin altına "ön onaya sunulan taslak" yazılır; onaylanmış ya da kapanmış planda yazılmaz. `ad`: belgenin bayiye giden adı."""
    no, rev = ie.get("is_emri_no"), int(ie.get("revizyon") or 1)
    pdf, gorsel = dosya["pdf"], dosya["gorsel"]
    satirlar = []
    if katman and (gorsel or dugmeler):
        satirlar.append(giden_etkilesim(gelen, metin, 0, butonlar=dugmeler,
                                        gorsel=gorsel, altbilgi=f"{no} r{rev:02d}", is_emri_no=no, revizyon=rev) if dugmeler else
                        giden_gorsel(gelen, Path(gorsel["file"]), gorsel["filename"], metin, 0, gorsel["sha256"], no, rev))
    else:
        satirlar.append(giden_metin(gelen, metin.replace("plan görseli ve PDF aşağıda", "PDF aşağıda"), 0))
    satirlar.append(giden_belge(gelen, pdf, ad or dosya["ad"], f"{no} r{rev:02d}" + (" · ÖN ONAYA SUNULAN TASLAK" if taslak else ""), 0, no, rev, _sha(pdf)))
    return satirlar


def ek_sozu(metin: str, gorsel_var: bool) -> str:
    """BK-08 madde 4: çelik plan mesajı "plan görseli ve PDF ektedir" der; görsel gitmiyorsa (mesaj katmanı kapalı ya da bayi görseli
    üretilemedi) yalnız PDF'in ekte olduğu söylenir. D-85'ten (13 Kasım 2026) beri prefabrik plan metni de aynı sözü taşır."""
    return metin if gorsel_var else metin.replace("plan görseli ve PDF ektedir", "PDF ektedir")


def maske_numaralar(metin: str) -> str:
    """Günlük, hata iletisi, Patron metni ve kayıt kopyası için: telefon numaraları "…" + son dört hane olur (K09, D-09). BK-08 madde 9:
    bitişik 10–15 hanenin yanında boşluklu, tireli, parantezli ve `+90`'lı biçimler de (`beyin/numara.py`, paftayla aynı desen)."""
    from beyin import numara
    return numara.maskele(metin, son_dort=True)


# D-297 (Lokman, 2 Ocak 2027 08:15:33 UTC: "Portman nasıl çalışır PDF'ni kaldır … bu akışı paylaş"): kılavuz bir sayfadır, bağlantı düğmesiyle gider.
KILAVUZ_METNI = "*Portman Kullanım Kılavuzu*\nDört yolu adım adım gösterir. Açmak için düğmeye basın."
KILAVUZ_DUGMESI = "Kılavuzu aç"


def kilavuz_satiri(gelen: dict, settings: dict, sira: int = 0) -> dict | None:
    """Kılavuzun bağlantı düğmesi; adres ayarda yoksa (`kilavuz.url`, yalnız https) None."""
    url = str((settings.get("kilavuz") or {}).get("url") or "")
    if not settings.get("mesaj_katmani") or not re.fullmatch(r"https://[^\s\"'<>]{4,500}", url):
        return None
    return giden_etkilesim(gelen, KILAVUZ_METNI, sira, baglanti={"metin": KILAVUZ_DUGMESI, "url": url})


_NASIL_SOZU = re.compile(r"^(portman |bu |sistem |bu sistem |burasi |siz )?nasil (calisir|calisiyor|calisiyorsunuz|kullanilir|kullanirim|kullanacagim)$"
                         # bayi deneyimi tur 1 (28 Kasım 2026, S15): "ne yapabiliyorsun" fiyat cevabı alıyordu; aynı soru, aynı yol
                         r"|^(portman |sen |siz |bu sistem |sistem )?(ne|neler) (yapabiliyorsun|yapabiliyorsunuz|yapabilirsin|yapabilirsiniz"
                         r"|yapiyorsun|yapiyorsunuz)$|^(bu )?(sistem|portman) (ne|nedir|ne ise yarar|ne yapar)$")


def sade_soz(metin: str | None) -> str:
    """Sözün kıyas hâli: küçük harf, Türkçe harfler ASCII, noktalama boşluk."""
    s = str(metin or "").translate(str.maketrans("ıİçÇğĞöÖşŞüÜâî", "iiccggoossuuai")).lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def nasil_calisir_sozu(metin: str | None) -> bool:
    """BK-29 tur 6 (pano 206; kabul seti D3): mesaj yalnız "Nasıl çalışır?" sorusu mu (K18: bayinin kendi sözü). Başka söz taşıyan
    cümle ("bu pencere nasıl çalışır", "nasıl çalışır, fiyat ne") bugünkü yoldan gider."""
    return bool(_NASIL_SOZU.match(sade_soz(metin)))


def nasil_calisir_mesaji(gelen: dict) -> bool:
    """Kayıtlı bayinin düğmesiz yazı mesajı yalnız "Nasıl çalışır?" mı. Kalıcı akış bu mesajda LLM'i çağırmaz (`kalici.bir_is`);
    `isle` düğmenin yolundan cevaplar. Kayıtsız gönderen ve mühendis bu yola girmez."""
    return (not gelen.get("reply_id") and gelen.get("type") == "text" and bool(gelen.get("bayi"))
            and (gelen.get("role") or "bayi") != "muhendis" and nasil_calisir_sozu(gelen.get("text")))


def liste_exceli(json_yolu: Path, hedef: Path, no: str, rev: int, set_yolu=None) -> dict:
    """İE-08 8b (D-17): yükleme listesinin Excel'i sunucuda, `motor/genel/excel_liste.xlsx_yaz` ile (kabul paketiyle aynı düzen);
    `uret`'in dışında: genel motorun altın çıktısı ve referans izleri değişmez. Ad `Portman_<no>_rNN_yukleme_listesi.xlsx`.
    Üretilemezse (openpyxl yok, liste bozuk) {"hata": …}; çizim ve bayi akışı durmaz, mühendise Excel'siz gider."""
    try:
        from motor.genel import excel_liste
        hedef_x = Path(hedef) / f"Portman_{no}_r{int(rev):02d}_yukleme_listesi.xlsx"
        excel_liste.xlsx_yaz(json.loads(Path(json_yolu).read_text(encoding="utf-8")), hedef_x, kaynak=Path(json_yolu).name,
                             set_adi=Path(str(set_yolu or "")).name or None)
        return {"dosya": str(hedef_x), "sha256": _sha(hedef_x), "bayiye_gider": False}
    except Exception as e:
        return {"hata": maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}")}


def _ucb_eki(ifc: Path, hedef: Path, no: str, rev: int, settings: dict) -> dict:
    """İE-21: IFC'den tek dosyalık 3D sayfası (kayıtta `<rev>/3d/index.html`) ve yayın kopyası. Bağlantı yalnız `ucb_taban_url` doluysa ve
    yayın dizini varsa gelir (`kanal/ucb_yayin.py`; adres rastgele anahtarlı, İş Emri numarası taşımaz)."""
    from motor import ucb_sayfa as US
    import ucb_yayin as UY
    html = US.uret(ifc, hedef / "3d" / "index.html", baslik=f"{no} r{rev:02d}")
    return {"dosya": str(html), "sha256": _sha(html), **UY.yayinla(html, settings, KANAL / "yayin" / "3d")}


def ekler_uret(ie: dict, hedef: Path, v: dict, settings: dict, m: dict | None = None) -> dict:
    """Aynı İş Emri revizyonundan türetilen ekler: {"gorsel": {...}, "ifc": {...}, "ucb": {...}}. Her biri ayrı denenir; üretilemeyen
    ek akışı durdurmaz (satır metinle gider) ve 'hata' ile kaydedilir. Motor'un DXF/PDF'ine dokunulmaz.
    İE-08 çelik (manifest `m`, motor genel): görsel = `<kod>_bayi_gorsel.png` (plan + çatı planı + perspektifler; yoksa `plan_bayi.png`),
    IFC genel motorun IFC'si; 3D sayfası o IFC'den (İE-21). Yükleme listesi klasörde kalır, bayiye gitmez."""
    ekler: dict = {}
    no, rev = ie.get("is_emri_no", ""), int(ie.get("revizyon") or 1)
    if (ie.get("yapi") or {}).get("sistem") == "celik" and m is not None:
        for anahtar in ("bayi_gorsel", "plan_bayi"):
            yol = hedef / str(m.get(anahtar) or "")
            if m.get(anahtar) and yol.is_file():
                ekler["gorsel"] = {"file": str(yol), "filename": yol.name, "sha256": _sha(yol), "mime": "image/png", "kaynak": anahtar}
                break
        else:
            ekler["gorsel_hata"] = "bayi görseli üretilmedi"
        if m.get("ifc") and (hedef / m["ifc"]).is_file():
            oz = (v.get("ifc") or {})
            ekler["ifc"] = {"dosya": str(hedef / m["ifc"]), "sha256": m.get("ifc_sha256") or _sha(hedef / m["ifc"]), "sema_hatasi": oz.get("sema_hatasi"),
                            **{k: (oz.get("urunler") or {}).get(x) for k, x in (("duvar", "IfcWall"), ("pencere", "IfcWindow"), ("kapi", "IfcDoor"), ("mahal", "IfcSpace"))}}
        else:
            ekler["ifc_hata"] = "IFC üretilmedi"
        if ekler.get("ifc"):
            try:
                ekler["ucb"] = _ucb_eki(Path(ekler["ifc"]["dosya"]), hedef, no, rev, settings)
            except Exception as e:
                ekler["ucb_hata"] = maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}")
        if m.get("yukleme_json"):
            ekler["yukleme_listesi"] = {"dosya": str(hedef / m["yukleme_json"]), "bayiye_gider": False}
            excel = liste_exceli(hedef / m["yukleme_json"], hedef, no, rev, m.get("set"))   # İE-08 8b (D-17): mühendise gider, bayiye gitmez
            ekler.update({"excel": excel} if "dosya" in excel else {"excel_hata": excel["hata"]})
        if m.get("duzenlenebilir_dxf") and (hedef / m["duzenlenebilir_dxf"]).is_file():      # D-11: düzenlenebilir DXF (plan + görünüşler); kayıtta, bayiye gitmez
            ekler["dxf"] = {"dosya": str(hedef / m["duzenlenebilir_dxf"]), "sha256": _sha(hedef / m["duzenlenebilir_dxf"]), "bayiye_gider": False}
        y = ie.get("yapi") or {}
        if y.get("onceki") and rev >= 2 and (hedef / "tanim.json").is_file():
            # İE-08 A4: r02 ve sonrasında başlık görseli önce–sonra (önceki plan | bu plan; altta çatı planı ve iki perspektif, aynı görselde)
            try:
                from motor.genel import okuma_gorseli as OG, uret as U
                from beyin import celik as C
                o = y["onceki"]
                if not C.tanim_dogrula(o):                          # dosyada bayt sha'sı, gömülüde (İE-14) kanonik sha
                    raise ValueError("önceki planın tanımı değişmiş")
                t0 = _cizim_tanimi(o["tanim"], o.get("degisiklikler"))
                t1 = json.loads((hedef / "tanim.json").read_text(encoding="utf-8"))
                yol = OG.once_sonra(t0, t1, hedef, U.kod_govde(t1), y.get("bu_revizyon") or [],
                                    int(o.get("revizyon") or rev - 1), rev, yontem=y.get("yontem") or "panel",
                                    perspektif=((v or {}).get("perspektif") or {}).get("durum") == "TAMAM")
                if ekler.get("gorsel"):
                    ekler["kart"] = ekler["gorsel"]                 # bu planın bayi görseli (kart) kayıtta kalır
                ekler["gorsel"] = {"file": str(yol), "filename": yol.name, "sha256": _sha(yol), "mime": "image/png", "kaynak": "once_sonra"}
            except Exception as e:                                  # görsel üretilemezse kart başlık olur; akış durmaz
                ekler["once_sonra_hata"] = maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}")
        return ekler
    try:
        from motor import bayi_gorseli as BG
        yol = BG.plan_gorseli(ie, hedef / "plan_bayi.png", v)
        ekler["gorsel"] = {"file": str(yol), "filename": yol.name, "sha256": _sha(yol), "mime": "image/png"}
    except Exception as e:
        ekler["gorsel_hata"] = f"{type(e).__name__}: {str(e)[:200]}"
    if (ie.get("talep") or {}).get("kaynak") == "cizim-okuma":    # BK-88 (D-163): çizimden çizilen plana etiketli görsel (ayrı; M-02 aynen)
        try:
            from beyin import etiketli_plan as EP
            yol, et = EP.ciz(ie, hedef / "etiketli_plan.png", f"{no} r{rev:02d} · düzeltme için adlar")
            ekler["etiketli"] = {"file": str(yol), "filename": yol.name, "sha256": _sha(yol), "mime": "image/png",
                                 "altyazi": et["bayi_notu"]}
        except Exception as e:
            ekler["etiketli_hata"] = maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}")
    try:
        from motor import ifc_uret as IU
        ad = f"Portman_{no}_r{rev:02d}.ifc"
        oz = IU.uret(ie, hedef / ad, baslik=f"Portman — {no} r{rev:02d}")
        ekler["ifc"] = {"dosya": str(hedef / ad), "sha256": _sha(hedef / ad), **{k: oz.get(k) for k in ("duvar", "pencere", "kapi", "mahal", "sema_hatasi")},
                        **({"cati_uyari": oz["cati"]["uyari"]} if (oz.get("cati") or {}).get("uyari") else {})}   # makas yeri uyarısı (BK-12 PR-R, K16)
        try:
            ekler["ucb"] = _ucb_eki(hedef / ad, hedef, no, rev, settings)
        except Exception as e:
            ekler["ucb_hata"] = maske_numaralar(f"{type(e).__name__}: {str(e)[:200]}")
    except Exception as e:
        ekler["ifc_hata"] = f"{type(e).__name__}: {str(e)[:200]}"
    return ekler


class CikarimHatasi(Exception):
    """Kayıtlı çıkarım bir hata taşıyor (kalıcı akış: LLM çağrısı önceki denemede başarısız oldu)."""


def cikar(gelen: dict, settings: dict, k):
    """LLM çıkarımı (yalnız "bayi ne dedi?"). isle() ve kalıcı akış (kanal/kalici.py) aynı yolu kullanır."""
    from beyin import llm
    llm_ayar = settings.get("llm") or {}
    backend = llm_ayar.get("backend", "openai_chat")
    from beyin import cati_cevabi as CC                      # İE-42 (17 Kasım 2026): çatı seti açıkken liste + havuzdan benzer örnekler
    baglam = "; ".join(x for x in (bayi_tanimi(gelen.get("bayi")), baglam_ozeti(k), CC.baglam(k, gelen.get("text") or "")) if x)   # İE-08 8b M5: ad ve hitap (D-06), numara yok
    return llm.cikar_guvenli(gelen["text"], baglam, backend=backend, model=llm_ayar.get("model") or None,
                             hazir=gelen.get("test_cikarim") if backend == "manuel" else None,   # yalnız yerel test
                             ayarlar_json=settings.get("ayarlar_json"), timeout=int(llm_ayar.get("timeout_s", 60)))


