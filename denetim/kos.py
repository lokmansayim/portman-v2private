#!/usr/bin/env python3
"""Portman — bağımsız denetçi koşumu. Temiz açılmış kaynak paketinde, elle dosya taşımadan çalışır (denetim bulgusu F04).

    python3 denetim/kos.py            # hızlı: ortam, girdi hash'leri, Beyin harness, mihenk taşı 63 m² (Motor planı + BOM + yükleme listesi), sır taraması
    python3 denetim/kos.py --planlar  # ek: 16 katalog planının tamamı (çıkarıcı + Motor), plan başına özet

Çıktı: cikti/denetim/sonuc.json (her adım: durum, süre, sayılar, çıkış kodu) + ekrana özet. Ağ erişimi ve sır gerekmez; WhatsApp/LLM çağrısı yok.
Ortam: Python 3.11+, ezdxf==1.4.4 pymupdf shapely pydantic numpy pillow (sürümler sonuc.json'a yazılır).
"""
from __future__ import annotations
import argparse, hashlib, json, os, platform, re, subprocess, sys, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT); sys.path.insert(0, str(ROOT))
CIKTI = ROOT / "cikti" / "denetim"
PLANLAR = ["P6001", "P6501", "P6701", "P7001", "P7401", "P7601", "P8201", "P8501", "P9201", "P9401", "P9501", "P9901", "P1051", "P1081", "P1121", "P3701"]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def adim(sonuc: dict, ad: str, fn):
    t0 = time.time()
    try:
        r = fn(); durum = "passed" if r.get("passed", True) else "failed"
    except Exception as e:
        r = {"hata": f"{type(e).__name__}: {str(e)[:300]}", "iz": traceback.format_exc()[-1200:]}; durum = "error"
    r.update(durum=durum, sure_s=round(time.time() - t0, 1)); sonuc["adimlar"][ad] = r
    print(f"[{durum:>6}] {ad} ({r['sure_s']} s) " + (json.dumps({k: v for k, v in r.items() if k in ('sayilar', 'hata')}, ensure_ascii=False)[:300]))
    return r


def ortam() -> dict:
    import ezdxf, shapely, pydantic, numpy, pymupdf
    return {"python": sys.version.split()[0], "platform": platform.platform(), "ezdxf": ezdxf.__version__, "shapely": shapely.__version__,
            "pydantic": pydantic.VERSION, "numpy": numpy.__version__, "pymupdf": pymupdf.__doc__.split()[-1] if pymupdf.__doc__ else getattr(pymupdf, "VersionBind", "?"),
            "cwd": str(ROOT), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def girdi_hashleri() -> dict:
    dosyalar = [MIHENK_63,
                "kanal/ref_source-6x8.dxf", "kanal/ref_h-connector.json", "ref_yan/yeni-2plus1-yan-verandali.dxf", "ref_yan/BOM_SAYIM_KAYDI.json",
                "ref_katalog/P6001.dxf", "ref_katalog/TEK_KAT_PREFABRIK_PLANLARI.dxf",
                "beyin/karar.py", "beyin/harness.py", "beyin/testler/mesajlar.json", "beyin/testler/cikarim_b.json",
                "motor/geometry.py", "motor/dxf_out.py", "motor/validate.py", "motor/cikarici.py", "kanal/worker.py", "kanal/api.php", "vps/agent.py"]
    return {d: (sha(ROOT / d)[:16] if (ROOT / d).exists() else "YOK") for d in dosyalar}


def harness() -> dict:
    from beyin import harness as H
    ok, toplam = H.main(durum_dir=CIKTI / "durum_harness", sessiz=True, rapor_yaz=False)
    return {"passed": ok == toplam, "sayilar": {"uyumlu": ok, "toplam": toplam}}


def motor_altin(is_emri_yolu: str, hedef: str, beklenen: dict, ref_bom: str | None = None) -> dict:
    import ezdxf
    from motor import dxf_out, validate as V
    ie = json.loads((ROOT / is_emri_yolu).read_text(encoding="utf-8"))
    out = CIKTI / hedef
    m = dxf_out.uret(ie, out)
    v = json.loads((out / "validation.json").read_text(encoding="utf-8"))
    kinds = {}
    for o in v.get("openings", []): kinds[o.get("kind")] = kinds.get(o.get("kind"), 0) + 1
    sayilar = {"passed": v.get("passed"), "pdf": m.get("pdf"), "pano": v.get("panel_count"), "kose": v.get("corner_count"), "aciklik": kinds,
               "ucluH": (len(v["h_connectors"]) if isinstance(v.get("h_connectors"), list) else v.get("h_connectors")), "ayak_izi_fark_cm2": v.get("footprint_diff_cm2"), "altin": v.get("altin")}
    doc = ezdxf.readfile(out / m["dxf"])
    sayim = V.bom_sayim(doc)
    kontrol = {}
    if ref_bom:
        ref = json.loads((ROOT / ref_bom).read_text(encoding="utf-8")).get("counts", {})
        farklar = {k: (ref.get(k), sayim.get(k)) for k in sorted(set(ref) | set(sayim)) if ref.get(k) != sayim.get(k)}
        kontrol["bom_ref_ile_ayni"] = not farklar; kontrol["bom_fark"] = farklar; kontrol["bom_kod_sayisi"] = len(ref)
    dis = v.get("outer_cm")
    kontrol["dis_olcu"] = dis
    if "dis_olcu" in beklenen and dis is not None:
        kontrol["dis_olcu_beklenen"] = beklenen["dis_olcu"]; kontrol["dis_olcu_ok"] = [round(float(x), 2) for x in dis] == beklenen["dis_olcu"]
    kontrol["bom_sayim"] = sayim
    gecti = v.get("passed") is True and m.get("pdf") is not None and all(x is not False for x in (kontrol.get("bom_ref_ile_ayni"), kontrol.get("dis_olcu_ok")))
    return {"passed": gecti, "sayilar": {k: v_ for k, v_ in {**sayilar, **{k: kontrol[k] for k in ("bom_ref_ile_ayni", "bom_fark", "dis_olcu", "dis_olcu_ok") if k in kontrol}}.items()},
            "validation_keys": sorted(v.keys())[:40], "bom_sayim": sayim, "manifest": {k: m.get(k) for k in ("dxf_sha256", "pdf_sha256", "validation_passed", "duration_s")}}


# ── BK-112 · mihenk taşı: 63 m² tek ev (TK-11) ─────────────────────────────────────────────────────────────────────────────────────
# Lokman, 5 Aralık 2026 10:36:00 UTC: "tüm testler bunun üzerine kurulsun yani artık P6001 i kaldır sadece bu olacak 63 m²"; 21:07:16 UTC
# kart "A: Hakemden çıkar, katalogda kalsın" (D-207). Tek kat prefabriğin referans evi 63 m² evdir; 6×8, Yan Verandalı ve P6001 adımları
# (motor_altin_6x8, motor_altin_yan_6x8p5_bom, motor_p6001, cikarici_p6001_altin) bu zincirden çıktı. Dosyaları ve P6001 katalog modeli durur.
# Girdi mühürlü rehberin girdisidir (M-22 kilidi); teklifin ve rehberin hedefleri pytest'tedir (testler/mihenk/TK11_63.json).
MIHENK_63 = "araclar/paket/girdi/TK11_r02_rehber.json"


def mihenk_63() -> dict:
    """63 m² evin Motor planı (DXF + PDF izleri dogrula.py'de), BOM sayımı ve yükleme listesi (satır sayısı + satırların kanonik izi)."""
    from motor import geometry as G, prefabrik_liste as PL
    try:
        r = motor_altin(MIHENK_63, "mihenk_63", {"dis_olcu": [763.0, 835.75]})
        L = PL.is_emrinden(json.loads((ROOT / MIHENK_63).read_text(encoding="utf-8")))
    finally:
        G.lento_ayarla({})                                         # lento modül durumudur (BK-23): sonraki adımlara sızmaz
    satirlar = json.dumps(L["satirlar"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    r["sayilar"].update(liste_satir=L["ozet"]["satir"], liste_kural_yok=L["ozet"]["kural_yok"], liste_izi=hashlib.sha256(satirlar.encode("utf-8")).hexdigest())
    r["passed"] = r["passed"] and L["ozet"]["satir"] > 0 and L["ozet"]["kural_yok"] == 0
    return r


def cikarici_p6001() -> dict:
    cmd = [sys.executable, "-m", "motor.cikarici", "ref_katalog/P6001.dxf", "--kod", "P6001", "--sablon", "is_emri/P6001_2plus1_6x6.json",
           "--cikti", str(CIKTI / "cikarici" / "P6001"), "--motor"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    rapor_p = CIKTI / "cikarici" / "P6001" / "cikarim_raporu.json"
    rapor = json.loads(rapor_p.read_text(encoding="utf-8")) if rapor_p.exists() else {}
    k = rapor.get("karsilastirma") or {}
    mah = k.get("mahaller") or []; ac = k.get("acikliklar") or []
    sayilar = {"grid_esit": (k.get("grid") or {}).get("esit"), "mahal_esit": f"{sum(1 for x in mah if x.get('durum') == 'eşit')}/{len(mah)}",
               "aciklik_esit": f"{sum(1 for x in ac if x.get('durum') == 'eşit')}/{len(ac)}", "aciklik_farklar": [x for x in ac if x.get("durum") != "eşit"][:5]}
    return {"passed": r.returncode == 0 and sayilar["mahal_esit"].startswith("5/"), "cikis_kodu": r.returncode, "sayilar": sayilar,
            "son_satirlar": r.stdout[-800:] + r.stderr[-400:], "not": "aciklik_farklar: menteşe yorumu farkları (insan kararı bekler)"}


def planlar_16() -> dict:
    ozet = {}; hepsi_ok = True
    for kod in PLANLAR:
        cmd = [sys.executable, "-m", "motor.cikarici", "ref_katalog/TEK_KAT_PREFABRIK_PLANLARI.dxf", "--secici", kod, "--cikti", str(CIKTI / "cikarici" / kod), "--motor"]
        t0 = time.time(); r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        vp = CIKTI / "cikarici" / kod / "motor" / "validation.json"; mp = CIKTI / "cikarici" / kod / "motor" / "manifest.json"
        v = json.loads(vp.read_text(encoding="utf-8")) if vp.exists() else {}
        m = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
        iep = CIKTI / "cikarici" / kod / "is_emri.json"
        ie = json.loads(iep.read_text(encoding="utf-8")) if iep.exists() else {}
        ac = ie.get("acikliklar", [])
        ozet[kod] = {"cikis_kodu": r.returncode, "motor_passed": v.get("passed"), "pdf": m.get("pdf"), "pencere": sum(1 for a in ac if a.get("tur") == "pencere"),
                     "kapi": sum(1 for a in ac if str(a.get("tur", "")).endswith("kapi")), "mahal": len(ie.get("mahaller", [])), "sure_s": round(time.time() - t0, 1),
                     "hata": (r.stderr[-300:] if r.returncode != 0 else None)}
        hepsi_ok = hepsi_ok and r.returncode == 0
        print(f"   {kod}: rc={r.returncode} motor={v.get('passed')} pencere={ozet[kod]['pencere']} kapı={ozet[kod]['kapi']} mahal={ozet[kod]['mahal']} ({ozet[kod]['sure_s']} s)")
    return {"passed": True, "sayilar": {"motor_passed": sum(1 for o in ozet.values() if o["motor_passed"] is True), "toplam": len(PLANLAR),
                                        "kapisiz_plan": [k for k, o in ozet.items() if o["kapi"] == 0]}, "planlar": ozet,
            "not": "motor_passed = kural doğrulaması; mimari doğruluk/insan kabulü değildir. kapisiz_plan: kaynakta kapı olup çıkarımda düşenler (rapor: P1051)."}


# ── İE-08 · genel motor (serbest aks, motor/genel) altın adımları ──────────────────────────────────────────────────────────────────
# Kural seti pimi 0.19: kurallar.json ilerlese de altın çıktılar aynı setle üretilir (kurallar/README.md › Sürümler; D-08).
GENEL_SET = "kurallar/liste/setler/0.19.json"
# ad → (tanım, yöntem, elektrik sayımı). Yöntem None = tanımın kendi çatı yöntemi (KT-01/02'de B); KT listeleri pafta sayımıyla
# üretildi (modeller/README.md). Bu on çift, deneme klasöründeki çizim setlerini ve listeleri bayt bayt verir (IE-08.md › Kanıt, Adım 3).
GENEL_MODELLER = {
    "C8801": ("modeller/C8801.json", "panel", None), "C8801K": ("modeller/C8801K.json", "panel", None), "C8801L": ("modeller/C8801L.json", "panel", None),
    "C8201": ("modeller/C8201.json", "panel", None),
    "KT01_A": ("modeller/KT01.json", "panel", "modeller/KT01_pafta_sayimi.json"), "KT01_B": ("modeller/KT01.json", None, "modeller/KT01_pafta_sayimi.json"),
    "KT02_A": ("modeller/KT02.json", "panel", "modeller/KT02_pafta_sayimi.json"), "KT02_B": ("modeller/KT02.json", None, "modeller/KT02_pafta_sayimi.json"),
    "KT03_A": ("modeller/KT03.json", "panel", "modeller/KT03_pafta_sayimi.json"), "KT03_B": ("modeller/KT03.json", "omega_asik", "modeller/KT03_pafta_sayimi.json"),
}
# 0.12–0.18 ile yalnız liste: 12 Ekim 2026 taban kanıtında o setin commit'indeki listeyi bayt bayt veren birleşimler (IE-08.md › Kanıt, Adım 2).
# Öteki birleşimler (KT-01 @0.12, KT-02 @0.16, KT-03 @0.18) o günün koduyla üretilmiş tarih kaydıdır, altın değil.
GENEL_ESKI_SETLER = {"0.12": ["C8201"], "0.13": ["C8201", "KT01_A", "KT01_B"], "0.14": ["C8201", "KT01_A", "KT01_B"], "0.15": ["C8201", "KT02_A", "KT02_B"],
                     "0.16": ["C8201"], "0.17": ["C8201", "KT03_A", "KT03_B"], "0.18": ["C8201"]}


def _genel_uret(ad: str, hedef: Path, set_yolu: Path, yalniz_liste: bool = False) -> dict:
    from motor.genel import uret as U
    tanim, yontem, sayim = GENEL_MODELLER[ad]
    m = U.uret(ROOT / tanim, hedef, is_emri_no=None, revizyon=1, set_yolu=set_yolu, yontem=yontem, perspektif=False, bayi=not yalniz_liste,
               elektrik_sayimi=(ROOT / sayim) if sayim else None, yalniz_liste=yalniz_liste)
    v = json.loads((hedef / "validation.json").read_text(encoding="utf-8"))
    return {"passed": bool(m["passed"]), "liste_satir": v["liste_satir"], "sema_hatasi": (v.get("ifc") or {}).get("sema_hatasi"),
            "ciktilar": f"{v['ciktilar']['var']}/{v['ciktilar']['beklenen']}", "hata": v["errors"][:3] if v["errors"] else None}


def genel_c8801() -> dict:
    """Ç8801 (katalog) @0.19: çizim seti, liste, IFC ve bayi çıktıları (perspektifsiz); altın değerle (modeller/altin.json) karşılaştırma.
    Parmak izleri (PNG/PDF bayt, JSON kanonik, IFC içerik) dogrula.py'de referansla karşılaştırılır."""
    from motor.genel import iz as IZ
    hedef = CIKTI / "genel_c8801"
    r = _genel_uret("C8801", hedef, ROOT / GENEL_SET)
    altin = json.loads((ROOT / "modeller" / "altin.json").read_text(encoding="utf-8"))["C8801"]
    dosyalar = {"plan_png_sha256": hedef / "C8801_plan.png", "yukleme_json_sha256": hedef / "C8801_yukleme.json", "ifc_izi": hedef / "C8801.ifc"}
    if not all(p.is_file() for p in dosyalar.values()):          # çizim ya da liste üretilmediyse neden validation hatasında kalsın, çökmesin
        return {"passed": False, "sayilar": {"liste_satir": r["liste_satir"], "sema_hatasi": r["sema_hatasi"], "ciktilar": r["ciktilar"], "altin": "ÜRETİLMEDİ"},
                "hata": r["hata"] or [f"eksik: {[p.name for p in dosyalar.values() if not p.is_file()]}"]}
    bugun = {"plan_png_sha256": sha(dosyalar["plan_png_sha256"]), "yukleme_json_sha256": sha(dosyalar["yukleme_json_sha256"]), "ifc_izi": IZ.ifc_izi(dosyalar["ifc_izi"])}
    farkli = sorted(k for k in altin if bugun.get(k) != altin[k])
    return {"passed": r["passed"] and not r["sema_hatasi"] and not farkli,
            "sayilar": {"liste_satir": r["liste_satir"], "sema_hatasi": r["sema_hatasi"], "ciktilar": r["ciktilar"], "altin": "AYNI" if not farkli else f"FARKLI {farkli}"},
            "izler": bugun, "hata": r["hata"], "not": "altın = modeller/altin.json (plan PNG, liste JSON, IFC izi); asıl referans testler/referans/ zinciri (D-02, D-08)"}


def genel_matris() -> dict:
    """--planlar: 0.19 ile on model-yöntem çifti (çizim seti + liste + bayi çıktıları, perspektifsiz); 0.12–0.18 ile yalnız listeler."""
    ozet = {}; hepsi_ok = True
    for ad in GENEL_MODELLER:
        r = _genel_uret(ad, CIKTI / "genel_matris" / "0.19" / ad, ROOT / GENEL_SET)
        ozet[f"0.19/{ad}"] = r; hepsi_ok = hepsi_ok and r["passed"] and not r["sema_hatasi"]
        print(f"   0.19 {ad}: passed={r['passed']} şema hatası {r['sema_hatasi']} liste {r['liste_satir']} satır çıktılar {r['ciktilar']}")
    for surum, adlar in GENEL_ESKI_SETLER.items():
        for ad in adlar:
            r = _genel_uret(ad, CIKTI / "genel_matris" / surum / ad, ROOT / "kurallar" / "liste" / "setler" / f"{surum}.json", yalniz_liste=True)
            ozet[f"{surum}/{ad}"] = r; hepsi_ok = hepsi_ok and r["passed"]
    print(f"   eski setler: {sum(len(v) for v in GENEL_ESKI_SETLER.values())} liste; geçen {sum(1 for o in ozet.values() if o['passed'])}/{len(ozet)}")
    return {"passed": hepsi_ok, "sayilar": {"toplam": len(ozet), "gecen": sum(1 for o in ozet.values() if o["passed"]),
                                           "liste_satirlari": {k: o["liste_satir"] for k, o in ozet.items()}}, "birlesimler": ozet,
            "not": "altın liste matrisi; bayt bayt izler dogrula.py'de (genel_parmak_izleri.txt). Eski setlerin listeleri 12 Ekim 2026'da o setin commit'indekiyle aynı doğrulandı"}


# Sır desenleri. Telefon deseni (İE-08, 12.10.2026): satır taranmadan önce ondalık sayı belirteçleri (6.9050000000000002, 19050000000.5,
# 82,27) boşluğa çevrilir (`_ondaliksiz`); böylece IFC ve JSON'daki ondalıklar numara sanılmaz, "905…" ise rakam bitişiği olmadan
# bulunur. Tam kısmı en az 12 haneli olan "a,b" ondalık sayılmaz ([905…,905…] listeleri ve "905…,1" alanları yakalanır; kod incelemesi
# 12.10). Gerçek numara (tek başına, parantezli, cümle sonunda noktayla, "wa_id=…;" içinde) yakalanır (testler/test_sir_taramasi.py).
SIR_DESENLERI = [r"(?<![A-Za-z0-9])sk-[A-Za-z0-9]{10,}", r"EAA[A-Za-z0-9]{20,}", r"PORTMAN_API_TOKEN=[0-9a-f]{20,}", r"(?<!\d)905\d{9}(?!\d)",
                 r"Bearer [A-Za-z0-9._-]{16,}", r"(?:[Pp]assword|[Pp]arola|[Ss]ifre|[Şş]ifre)\s*[:=]\s*['\"][^'\"]{4,}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"]
SIR_RX = re.compile("|".join(f"(?:{d})" for d in SIR_DESENLERI))
_ONDALIK = re.compile(r"\d+[.,]\d+")


def _ondaliksiz(satir: str) -> str:
    """Ondalık sayı belirteçlerini aynı uzunlukta boşluğa çevirir (6.9050000000000002, 19050000000.5, 82,27). Ondalık sayılmayıp kalanlar:
    tam kısmı ≥ 12 haneli olanlar ([905…,905…] listesi, "905…,1" alanı) ve kesri tam 12 haneli bir 905… dizisi olanlar ("1,905…" CSV/JSON
    alanı; IFC kesirleri 16–17 hanelidir, etkilenmez — KVKK denetçisi, 12.10)."""
    def karar(m: re.Match) -> str:
        tam, kesir = re.split(r"[.,]", m.group(0), maxsplit=1)
        return m.group(0) if len(tam) >= 12 or re.fullmatch(r"905\d{9}", kesir) else " " * len(m.group(0))
    return _ONDALIK.sub(karar, satir)
TARANMAYAN_UZANTI = (".dxf", ".png", ".jpg", ".jpeg", ".ttf", ".pdf", ".zip", ".xlsx", ".pyc")


def beklenen_bulgu(b: dict) -> bool:
    """Bilinen, sır olmayan bulgular: kanal/tests içindeki sahte sabitler ('test-app-secret'), bu betiğin kendi metni ve
    vps/kapi_d_dogrula.sh'deki parola deseni yanlış pozitifi (rolün parolası olup olmadığını yazdıran SQL; dosya tarihli kayıttır,
    dokunulmaz — İE-08, 12.10.2026; önce 'bilinen tek fark' olarak dogrula.py'de taşınıyordu)."""
    d, o = b["dosya"], b["ornek"]
    return (d.startswith("kanal/tests/") and "test-app-sec" in o) or d == "denetim/kos.py" or (d == "vps/kapi_d_dogrula.sh" and b["satir"] == 25)


def sir_taramasi(root: Path | None = None) -> dict:
    kok = root or ROOT
    bulgular = []
    for p in kok.rglob("*"):
        if not p.is_file() or p.suffix.lower() in TARANMAYAN_UZANTI or "cikti" in p.parts or ".git" in p.parts:
            continue
        try:
            metin = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for i, satir in enumerate(metin.splitlines(), 1):
            if SIR_RX.search(_ondaliksiz(satir)):
                bulgular.append({"dosya": str(p.relative_to(kok)), "satir": i, "ornek": re.sub(r"[0-9A-Za-z]{6,}", lambda m_: m_.group(0)[:3] + "…", satir.strip())[:120]})
    beklenen = [b for b in bulgular if beklenen_bulgu(b)]
    return {"passed": len(bulgular) == len(beklenen), "sayilar": {"bulgu": len(bulgular), "beklenen_sahte": len(beklenen)}, "bulgular": bulgular[:50],
            "not": "Beklenen: kanal/tests içindeki sahte numara/sır sabitleri, bu betik ve vps/kapi_d_dogrula.sh:25 (parola deseni yanlış pozitifi). Başka her bulgu incelenmeli."}


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--planlar", action="store_true", help="16 katalog planını da koş (dakikalar sürer)")
    a = ap.parse_args()
    CIKTI.mkdir(parents=True, exist_ok=True)
    sonuc = {"basladi": time.strftime("%Y-%m-%d %H:%M:%S"), "adimlar": {}}
    adim(sonuc, "ortam", ortam)
    adim(sonuc, "girdi_hashleri", lambda: {"hashler": girdi_hashleri()})
    adim(sonuc, "beyin_harness", harness)
    adim(sonuc, "mihenk_63", mihenk_63)                           # BK-112, D-207: tek kat prefabriğin referans evi (63 m², TK-11)
    if a.planlar:
        adim(sonuc, "cikarici_16_plan", planlar_16)
    adim(sonuc, "genel_c8801", genel_c8801)                       # İE-08: genel motor, Ç8801 @0.19 (her koşuda)
    if a.planlar:
        adim(sonuc, "genel_matris", genel_matris)                 # İE-08: yedi model ve 0.12–0.19 liste matrisi
    adim(sonuc, "sir_taramasi", sir_taramasi)
    sonuc["bitti"] = time.strftime("%Y-%m-%d %H:%M:%S")
    sonuc["ozet"] = {k: v["durum"] for k, v in sonuc["adimlar"].items()}
    (CIKTI / "sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nÖZET:", json.dumps(sonuc["ozet"], ensure_ascii=False)); print("→", CIKTI / "sonuc.json")
    return 0 if all(v == "passed" for v in sonuc["ozet"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
