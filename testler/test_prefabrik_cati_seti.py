"""İE-37 (D-83) · Prefabrik evde çatı seçimi: PA-06 evine üç çatı (PA-06, PA-06-K, PA-06-C). LLM'siz, Postgres'siz.

Lokman 12 Kasım 2026 08:36:09 ("olabilirse başka seçeneklerde sunulsun … salonun üzerine kampanyalı binada olduğu gibi cumba
koyabilirsin") ve 08:41:09 ("burada 1, 2 ve 5 sunulsun"). Seçenekler ayrı aday kaydıdır, görünmesi K-A10 kabulüne bağlıdır. Kabulsüz
yol (harness) ve seçeneği kabul edilmemiş ev bugünkü gibi doğrudan çizilir.

İE-42 (D-94; Lokman 14 Kasım 2026 20:33:41 kartı "Onaydan sonra, eskizdeki gibi"): çatı plan seçilince değil, plan onaylanınca sorulur.
r01 evin kendi çatısıyla gelir; "Onayla" → "Planınız onaylandı (r01). Şimdi çatıyı seçin." seti; evin çatısı seçilirse r01 onaylanır, başka
çatı seçilirse aynı plan o çatıyla r02 → onay. Talepte çatı yazılıysa adım yok. Bu dosyanın İE-37 vakaları bu sıraya göre değişti
(`_cati_seti` artık r01 → onay → set; setten evin çatısı onaydır, başka çatı r02); gerekçe `docs/is_emirleri/IE-42.md` › Testler.
"""
from __future__ import annotations
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from beyin import karar as K  # noqa: E402
from beyin.katalog import ADAYLAR_PREFABRIK_JSON, CATI_VARYANT_DIR, SABLON_DIR, Katalog  # noqa: E402
from test_celik_revizyon_karar import Sohbet, pen, var  # noqa: E402

PA = {f"PA0{i}" for i in range(1, 9)}
CATILAR = {"PA06K", "PA06C"}
KAYIT = json.loads((CATI_VARYANT_DIR / "PA06.json").read_text(encoding="utf-8"))
EV = next(a for a in json.loads(ADAYLAR_PREFABRIK_JSON.read_text(encoding="utf-8")) if a["kod"] == "PA06")
CATI = {   # D-83 tablosu "Çatılar": kararla yazılan iki çatı (eğim, saçak, topuk evin çatısından)
    "PA06K": {"tip": "kirma", "egim_yuzde": 33, "sacak_cm": 30, "topuk_cm": 10, "makas_yonu": "kisa_kenar", "makas_ekseni": "x"},
    "PA06C": {"tip": "besik_cumba", "egim_yuzde": 33, "sacak_cm": 30, "topuk_cm": 10, "makas_yonu": "uzun_kenar", "makas_ekseni": "y",
              "cumbalar": [{"cephe": "on", "bas_cm": 444.25, "bit_cm": 800, "cikinti_cm": 0, "ana_makas": "cumba_makasindan"}]},
}


def _plan(tmp_path: Path, kabul=PA | CATILAR, m2: float = 85):
    """85 m² 2+1 → öncelik "fark etmez" → alan seti → PA-06 düğmesi → r01 evin kendi çatısıyla (İE-42: çatı sorulmaz)."""
    s = Sohbet(tmp_path, kabul=set(kabul))
    k = s.yaz(f"{m2:g} m2 2+1 prefabrik ev", alan_m2=m2, oda_programi="2+1", yapi_turu="prefabrik")
    if k.eylem == "sor" and "öne çıksın" in (k.mesaj or ""):
        k = s.yaz("fark etmez", niyet="yeni_talep")
    assert k.eylem == "secenek" and s.k.d["secenek_seti"]["tur"] == "alan", k.mesaj
    k = s.dugme("s:{set}:PA06")
    assert k.eylem == "is_emri" and k.revizyon == 1 and k.is_emri["talep"]["kaynak"] == "PA06", k.mesaj
    return s, k


def _onayla(s: Sohbet):
    return s.dugme(f"o:{s.plan['is_emri_no']}:{s.plan['revizyon']}")


def _cati_seti(tmp_path: Path, kabul=PA | CATILAR, m2: float = 85):
    """r01 (evin çatısı) → Onayla → çatı seti (İE-42, D-94)."""
    s, _ = _plan(tmp_path, kabul, m2)
    return s, _onayla(s)


def _secildi(s: Sohbet, k, kod: str, rev: int = 2):
    """Onaydan sonraki setten seçim: evin çatısı (PA06) r01'i onaylar (yeni çizim yok); başka çatı aynı planı o çatıyla rNN çizer."""
    if kod == "PA06":
        assert (k.eylem, k.gerekce, s.k.d["asama"]) == ("cevapla", K.PLAN_ONAYI, "onaylandi"), k.mesaj
        assert (s.plan["revizyon"], s.plan["talep"]["kaynak"]) == (1, "PA06"), k.mesaj
    else:
        assert k.eylem == "is_emri" and k.revizyon == rev and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
        assert s.k.d["asama"] == "onay_bekliyor"


# ── kayıt ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_kayit_bicimi():
    assert (KAYIT["taban"], KAYIT["cati_adi"], KAYIT["cati_gorsel"], KAYIT["karar"]) == ("PA06", "Beşik, kalkan önde", "adaylar/PA06_cati.png", "D-83")
    assert [(v["kod"], v["gosterim"], v["cati_adi"]) for v in KAYIT["varyantlar"]] == [
        ("PA06K", "PA-06-K", "Kırma"), ("PA06C", "PA-06-C", "Beşik + salonda cumba")]
    for v in KAYIT["varyantlar"]:
        assert (v["durum"], v["taban"], v["referans_model"], v["kaynak"]["karar"]) == ("gecerli", "PA06", v["gosterim"], "D-83")
        for a in ("yapi_turu", "kat", "oda_programi", "katalog_m2", "kapali_m2", "veranda_m2", "ozet"):
            assert v[a] == EV[a], (v["kod"], a)                      # plan aynı: alanlar evin kaydından
        assert (SABLON_DIR / v["gorsel"]).stat().st_size > 10_000
    assert (SABLON_DIR / KAYIT["cati_gorsel"]).stat().st_size > 10_000
    karar = (KOK / "KARARLAR/D-83.md").read_text(encoding="utf-8")
    assert "burada 1, 2 ve 5 sunulsun" in karar and "PA-06-K" in karar and "PA-06-C" in karar


def test_sablon_evin_sablonu_yalniz_cati_degisir():
    """Şablon evin şablonudur; yalnız kimlik, referans kodu ve `cati` değişir (D-28: elle düzeltme yok); çatı kararın yazdığı."""
    ev = json.loads((SABLON_DIR / EV["sablon"]).read_text(encoding="utf-8"))
    for v in KAYIT["varyantlar"]:
        sab = json.loads((SABLON_DIR / v["sablon"]).read_text(encoding="utf-8"))
        assert sab["is_emri_no"] == f"PM-ADAY-{v['kod']}" and sab["yapi"]["referans_model"] == v["gosterim"]
        assert sab["cati"] == CATI[v["kod"]], v["kod"]
        a, b = copy.deepcopy(ev), copy.deepcopy(sab)
        for d in (a, b):
            d.pop("is_emri_no"); d.pop("cati"); d["yapi"].pop("referans_model")
        assert a == b, v["kod"]


def test_plan_ayni_motor_gecer():
    """Üç çatıda plan aynı (brüt alan, pano, mahaller); çatı Motor'un denetiminden geçer (K23 `uret` ayrıca, gorsel testinde)."""
    from motor import geometry as G, prefabrik_liste as PL
    ev = json.loads((SABLON_DIR / EV["sablon"]).read_text(encoding="utf-8"))
    p0 = G.kur(ev)
    for v in KAYIT["varyantlar"]:
        p = G.kur(json.loads((SABLON_DIR / v["sablon"]).read_text(encoding="utf-8")))
        assert PL.bina_brut_cm2(p) == PL.bina_brut_cm2(p0) and len(p.panolar) == len(p0.panolar)
        assert {a: m.alan_m2 for a, m in p.mahaller.items()} == {a: m.alan_m2 for a, m in p0.mahaller.items()}


@pytest.mark.parametrize("kod", ["PA06", "PA06K", "PA06C"])
def test_cati_gorseli_koddan_bayt_bayt(tmp_path, kod):
    """Çatı görseli Motor'un ön onay PDF'inden (ön ve sol görünüş) bayt bayt yeniden üretilir (`araclar/cati_varyanti_kaydet.ciz`)."""
    sys.path.insert(0, str(KOK / "araclar"))
    import cati_varyanti_kaydet as CV
    sablon = EV["sablon"] if kod == "PA06" else f"adaylar/{kod}.json"
    hedef = KAYIT["cati_gorsel"] if kod == "PA06" else f"adaylar/{kod}.png"
    oz = CV.ciz(json.loads((SABLON_DIR / sablon).read_text(encoding="utf-8")), tmp_path / "c.png")
    assert (tmp_path / "c.png").read_bytes() == (SABLON_DIR / hedef).read_bytes(), kod
    assert oz["brut_cm2"] == 870400 and oz["pano"] == 54


def test_arac_karar_ister(tmp_path):
    arac = [sys.executable, str(KOK / "araclar/cati_varyanti_kaydet.py"), "--taban", "PA-06", "--cati-adi", "x", "--varyant", "Z", "x", "{}"]
    for karar in ("D-999", "yok", "D-80", "D-83"):          # D-83 PA-06-Z'yi yazmaz; D-80 hiçbirini
        r = subprocess.run(arac + ["--karar", karar], capture_output=True, text=True, cwd=tmp_path)
        assert r.returncode == 2 and "Lokman'ın kararıyla" in r.stdout, r.stdout + r.stderr
    assert not (SABLON_DIR / "adaylar/PA06Z.json").exists()


# ── katalog ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_kabulsuz_yolda_gorunmez():
    """Harness `Katalog()`'u kabul kümesiz kurar: çatı seçeneği de görünmez (22 vaka aynen)."""
    for kat in (Katalog(), Katalog(test_adaylari=True), Katalog(kabul_edilmis={"PA06"})):
        assert not {a["kod"] for a in kat.gorunur_adaylar()} & CATILAR
        assert kat.aday("PA-06-K") is None
    tum = Katalog(kabul_edilmis=PA | CATILAR)
    assert tum.aday("pa-06-c")["kod"] == "PA06C" and tum.aday("PA06")["varyantlar"] == ["PA06K", "PA06C"]
    assert tum.aday("PA06")["cati_gorsel"] == "adaylar/PA06_cati.png"
    assert json.loads(ADAYLAR_PREFABRIK_JSON.read_text(encoding="utf-8")) == json.loads(ADAYLAR_PREFABRIK_JSON.read_text(encoding="utf-8"))
    assert "varyantlar" not in EV                                     # evin kaydı (referans girdi) değişmedi; bağ bellekte


@pytest.mark.parametrize("girdi,kod", [("PA-06-K", "PA06K"), ("pa06c", "PA06C"), ("PA 06 K", "PA06K"), ("PA-06", "PA06")])
def test_kod_normalize(girdi, kod):
    assert Katalog.kod_normalize(girdi) == kod and Katalog.taban_kod(girdi) == "PA06"


def test_alan_setinde_her_plan_bir_kez(tmp_path):
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz("85 m2 2+1 prefabrik ev", alan_m2=85, oda_programi="2+1", yapi_turu="prefabrik")
    k = s.yaz("fark etmez", niyet="yeni_talep")
    assert [a["kod"] for a in s.k.d["secenek_seti"]["adaylar"]] == ["PA06", "PA05", "PA04"], k.mesaj


# ── karar: çatı seti ve seçim ─────────────────────────────────────────────────────────────────────────────────────────
def test_plan_secilince_r01_onaydan_sonra_cati_seti(tmp_path):
    """İE-42: plan seçilince çatı sorulmaz, r01 evin kendi çatısıyla; "Onayla" çatı setini getirir (eskizin 3. adımı). Set mesajı
    bugünkü setin listesi ve görseliyle; yalnız ilk cümle yeni. Onay henüz kaydedilmez (kanalın onay kancaları "plan onaylandı" bekler)."""
    s, r01 = _plan(tmp_path)
    assert r01.mesaj == "PA-06 seçildi. Ön onay planınız hazır; plan görseli ve PDF ektedir.", r01.mesaj
    assert r01.is_emri["cati"]["tip"] == "besik" and s.k.d["secenek_seti"]["durum"] == "secildi"
    k = _onayla(s)
    st = s.k.d["secenek_seti"]
    assert k.eylem == "secenek" and st["tur"] == "cati_varyanti" and st["durum"] == "acik", k.mesaj
    assert K.PLAN_ONAYI not in k.gerekce and s.k.d["asama"] == "onay_bekliyor"
    assert [a["kod"] for a in st["adaylar"]] == ["PA06", "PA06K", "PA06C"]
    assert [a["gorsel"] for a in st["adaylar"]] == ["adaylar/PA06_cati.png", "adaylar/PA06K.png", "adaylar/PA06C.png"]
    assert [b["baslik"] for b in k.butonlar] == ["1. PA-06", "2. PA-06-K", "3. PA-06-C"]
    assert k.mesaj.startswith("Planınız onaylandı (r01). Şimdi çatıyı seçin. Bu eve 3 çatı uygulanır. Plan aynı kalır; yalnız çatı "
                              "değişir.\n\n1. PA-06 · evin çatısı (Beşik, kalkan önde)\n"), k.mesaj
    assert "3. PA-06-C · çatı C (Beşik + salonda cumba)" in k.mesaj and 'örn. "PA-06-K olsun"' in k.mesaj and "öne çıksın" not in k.mesaj
    eski = next(e for e in s.k.d["eski_setler"] if e["tur"] == "alan")
    assert (eski["durum"], eski["secilen_kod"]) == ("secildi", "PA06")


@pytest.fixture
def sabit_saat(monkeypatch):
    """Karar katmanının saati test boyunca durur. Prefabrik planın numarası her revizyonda saniyeden üretilir (`_is_emri_uret`, ilk
    sürümden beri): r01 ile r02 ayrı saniyeye düşerse numara yalnız saat yüzünden ayrışır (BK-43 saat dedektörü, 16 Kasım 2026)."""
    import time as _time
    an = _time.time()

    class _DuranSaat:
        def __getattr__(self, ad):
            return getattr(_time, ad)

        def time(self):
            return an

        def localtime(self, t=None):
            return _time.localtime(an if t is None else t)

        def strftime(self, fmt, t=None):
            return _time.strftime(fmt, self.localtime() if t is None else t)

    monkeypatch.setattr(K, "time", _DuranSaat())


@pytest.mark.parametrize("kod", ["PA06", "PA06K", "PA06C"])
def test_dugmeyle_cati_secimi(tmp_path, kod, sabit_saat):
    """Evin çatısı: r01 aynen onaylanır ("Çatı: … Plan r01 aynen kalır. Onayınız kaydedildi …"). Başka çatı: aynı plan o çatıyla r02
    ("Çatı: Kırma (PA-06-K). Plan aynı. …"); r02'nin onayı kaydedilir, çatı yeniden sorulmaz."""
    s, _ = _cati_seti(tmp_path)
    r01 = s.plan
    k = s.dugme(f"s:{{set}}:{kod}")
    _secildi(s, k, kod)
    sab = json.loads((SABLON_DIR / ("adaylar/PA06.json" if kod == "PA06" else f"adaylar/{kod}.json")).read_text(encoding="utf-8"))
    assert (s.k.d["eski_setler"][-1] if kod == "PA06" else s.k.d["secenek_seti"])["secilen_kod"] == kod
    if kod == "PA06":
        assert k.mesaj.startswith(f"Çatı: Beşik, kalkan önde (PA-06). Plan r01 aynen kalır. Onayınız kaydedildi ({r01['is_emri_no']}, "
                                  "revizyon 1)."), k.mesaj
        return
    ie = k.is_emri
    assert (ie["cati"], ie["mahaller"], ie["acikliklar"], ie["is_emri_no"]) == (sab["cati"], r01["mahaller"], r01["acikliklar"], r01["is_emri_no"])
    ad = {"PA06K": "Kırma", "PA06C": "Beşik + salonda cumba"}[kod]
    assert k.mesaj == (f"Çatı: {ad} ({kod[:2]}-{kod[2:4]}-{kod[4:]}). Plan aynı. Ön onay planınız hazır (r02); PDF'teki 4 görünüş "
                       f"{ad.lower()} çatıyı gösterir."), k.mesaj
    k = _onayla(s)
    assert (k.eylem, k.gerekce, s.k.d["asama"], s.plan["revizyon"]) == ("cevapla", K.PLAN_ONAYI, "onaylandi", 2), k.mesaj


@pytest.mark.parametrize("metin,kod", [("2", "PA06K"), ("3", "PA06C"), ("1", "PA06")])
@pytest.mark.parametrize("niyet", ["revizyon", "diger"])
def test_numarayla_cati_secimi(tmp_path, metin, kod, niyet):
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin, niyet=niyet), kod)


def test_yaziyla_cati_kodu(tmp_path):
    """Bayi "PA-06-K olsun" yazar: kod LLM'siz tanınır (`_sozcukler`); LLM'in okuduğu kodla da seçilir."""
    s, _ = _cati_seti(tmp_path)
    assert K._secim_kodlari("PA-06-K olsun", s.kat) == ["PA06K"]
    _secildi(s, s.yaz("PA-06-K olsun", katalog_kodu="PA-06-K"), "PA06K")
    s, _ = _cati_seti(tmp_path / "b")
    _secildi(s, s.yaz("PA-06-K olsun"), "PA06K")


def test_kodla_ev_secilince_r01_evin_catisiyla(tmp_path):
    """Set açılmadan "PA-06 olsun": r01 evin çatısıyla (İE-42; önce çatı seti geliyordu). Onaydan önce "PA-06-C olsun" revizyondur: r02."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz("PA-06 olsun", katalog_kodu="PA-06", yapi_turu="prefabrik")
    assert k.eylem == "is_emri" and k.revizyon == 1 and k.is_emri["talep"]["kaynak"] == "PA06", k.mesaj
    k = s.yaz("PA-06-C olsun", katalog_kodu="PA-06-C", yapi_turu="prefabrik")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06C", k.mesaj
    k = _onayla(s)                                        # çatıyı bayi yazdı: onayda çatı seti gelmez
    assert (k.eylem, k.gerekce) == ("cevapla", K.PLAN_ONAYI), k.mesaj


def test_cati_koduyla_ilk_mesaj_seti_atlar(tmp_path):
    """Bayi çatıyı ilk mesajda yazdıysa ("PA-06-K olsun") set gelmez, r01 o çatıyla ve onayda da çatı sorulmaz (D-94: talepte çatı varsa
    adım yok); çatısı tek olan ev (PA-05) bugünkü gibi r01 ve onay."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz("PA-06-K olsun", katalog_kodu="PA-06-K", yapi_turu="prefabrik")
    assert k.eylem == "is_emri" and k.is_emri["talep"]["kaynak"] == "PA06K" and k.is_emri["cati"]["tip"] == "kirma", k.mesaj
    k = _onayla(s)
    assert (k.eylem, k.gerekce, s.plan["revizyon"]) == ("cevapla", K.PLAN_ONAYI, 1), k.mesaj
    assert "Çatı:" not in k.mesaj
    s = Sohbet(tmp_path / "b", kabul=PA | CATILAR)
    k = s.yaz("PA-05 olsun", katalog_kodu="PA-05", yapi_turu="prefabrik")
    assert k.eylem == "is_emri" and k.is_emri["talep"]["kaynak"] == "PA05", k.mesaj
    k = _onayla(s)
    assert (k.eylem, k.gerekce) == ("cevapla", K.PLAN_ONAYI), k.mesaj


def test_revizyonda_cati_seti_yeniden_gelmez(tmp_path):
    """Evin kendi çatısıyla çizilmiş planın revizyonu çatıyı yeniden sormaz; plan aynı çatıyla kalır.
    D-86 (Lokman 13 Kasım 2026 21:36:32 kartı "Değişmedi desin"): yalnız kodu yineleyen yazı ("PA-06 olsun") planı değiştirmez; yeni
    revizyon numarası gitmez (önce aynı plan r02 diye yeniden çiziliyordu). Gerçek bir değişiklik r02 üretir: çatı seti yine gelmez,
    LLM'in yinelediği kodla da plan evin çatısında (PA06) kalır. İE-42: çatı seti r02'nin onayında gelir ("Planınız onaylandı (r02)")."""
    s, _ = _plan(tmp_path)
    k = s.yaz("PA-06 olsun", katalog_kodu="PA-06", niyet="revizyon")
    assert (k.eylem, k.gerekce) == ("cevapla", K.PLAN_DEGISMEDI), k.mesaj
    assert s.plan["revizyon"] == 1 and s.plan["talep"]["kaynak"] == "PA06"
    assert (s.k.d.get("secenek_seti") or {}).get("durum") != "acik"          # çatı seti yeniden açılmadı
    k = s.yaz("yatak odası 1 penceresi 120x180 olsun", katalog_kodu="PA-06", pencereler=[pen("yatak odası 1", "120x180")])
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06", k.mesaj
    k = _onayla(s)
    assert k.eylem == "secenek" and k.mesaj.startswith("Planınız onaylandı (r02). Şimdi çatıyı seçin."), k.mesaj
    k = s.dugme("s:{set}:PA06K")
    assert k.eylem == "is_emri" and k.revizyon == 3 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert [a["olcu"] for a in k.is_emri["acikliklar"] if a.get("mahal") == "YATAK ODASI 1"] == ["120x180"], k.mesaj


def test_revizyonda_cati_degisir(tmp_path):
    """r01 evin çatısıyla; bayi sonra "PA-06-C olsun" yazar (LLM revizyon okur) → aynı plan, cumbalı çatıyla r02. LLM yeni talep
    okursa bugünkü kural geçer (gönderilmiş plandan sonra yeni talep konuşmayı kapatır): cumbalı çatıyla yeni r01, çatı yeniden sorulmaz."""
    s, r01 = _plan(tmp_path)
    r01 = r01.is_emri
    k = s.yaz("PA-06-C olsun", katalog_kodu="PA-06-C")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["cati"]["tip"] == "besik_cumba", k.mesaj
    assert k.is_emri["talep"]["kaynak"] == "PA06C" and (k.is_emri["mahaller"], k.is_emri["acikliklar"]) == (r01["mahaller"], r01["acikliklar"])
    assert (_onayla(s).gerekce, s.plan["revizyon"]) == (K.PLAN_ONAYI, 2)          # çatıyı bayi seçti: onayda set gelmez
    s, _ = _plan(tmp_path / "b")
    k = s.yaz("PA-06-C olsun", katalog_kodu="PA-06-C", niyet="yeni_talep")
    assert k.eylem == "is_emri" and k.revizyon == 1 and k.is_emri["talep"]["kaynak"] == "PA06C", k.mesaj
    assert _onayla(s).gerekce == K.PLAN_ONAYI


# ── çatı isteği (geometri hakemi, 12 Kasım 2026, üç tur): LLM `cati_degistir` okursa çatıyı yalnız seçeneğin kodu seçer; çatının adı
#    seti getirir (ek ve kuruluş okunmaz, tahmin yok, K21); seçeneklerin dışındaki çatı isteği bugünkü gibi yönlendirilir, düşmez ──
@pytest.mark.parametrize("metin,kod", [
    ("PA-06-K çatısı olsun", "PA06K"), ("PA-06-C olsun, salonun üstünde cumba", "PA06C"), ("PA 06 K olsun", "PA06K"),
    ("PA-06 olsun, çatı K olsun", "PA06K"),
])
def test_cati_kodu_secer(tmp_path, metin, kod):
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz(metin, katalog_kodu=metin[:5], yapi_turu="prefabrik", varyantlar=[var("cati_degistir", metin)])
    assert k.eylem == "is_emri" and k.is_emri["talep"]["kaynak"] == kod and k.is_emri["cati"] == CATI[kod], k.mesaj


@pytest.mark.parametrize("metin", [
    "PA-06 olsun, çatı kırma olsun", "PA-06 olsun, kırma çatılı olsun", "PA-06 olsun, salonun üstünde cumba olsun",
    "PA-06 olsun, cumbalı beşik çatı olsun", "PA-06 olsun, çatı beşik olsun", "PA-06 olsun, kırma çatı olmasın",
    "PA-06 olsun, çatıyı değiştirelim", "PA-06 olsun, cumba istemiyoruz kırma olsun", "PA-06 olsun, kırma ve cumba olsun",
    "PA-06 olsun, cumbasız beşik olsun", "PA-06 olsun, kalkansız bir çatı olsun", "PA-06 olsun, kırmadan farklı bir çatı olsun",
    "PA-06 olsun, cumbadan başka bir çatı olsun", "PA-06 olsun, salonda çatı farklı olsun", "PA-06 olsun, o zaman kırma olsun",
    "PA-06 olsun, PA-06-K mı PA-06-C mi", "PA-06 olsun, PA-06-K olmasın", "PA-06 olsun, PA-06-K olsun, cumbalı olsun",
    "PA-06 olsun, PA-06-C olsun, kırma olsun", "şimdilik PA-06 olsun, PA-06-K'yı da görelim", "PA-06 olsun, çatı PA-06-K olsun",
    "PA-06 olsun, kırma çatıyı seçiyorum", "PA-06 olsun, kırma çatı olsun rica ederim", "PA-06 olsun, kırma çatılı olanı istiyoruz",
    "PA-06-K olsun, cumba kalsın", "PA-06-K olsun, kalkan önde kalsın",
])
def test_cati_adi_seti_getirir_secilen_cizilir(tmp_path, metin):
    """Çatının adı, olumsuz ya da kararsız söz: çatı seti (istek setin cevabı); setten seçilen çatı çizilir, yönlendirmeye düşmez."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz(metin, katalog_kodu="PA-06", yapi_turu="prefabrik", varyantlar=[var("cati_degistir", metin.split(", ", 1)[1])])
    assert k.eylem == "secenek" and s.k.d["secenek_seti"]["tur"] == "cati_varyanti", k.mesaj
    k = s.dugme("s:{set}:PA06C")
    assert k.eylem == "is_emri" and k.is_emri["talep"]["kaynak"] == "PA06C", k.mesaj


@pytest.mark.parametrize("metin", [
    "PA-06 olsun, çatı eğimi %40 olsun", "PA-06 olsun, saçak 50 cm olsun", "PA-06 olsun, çatı kırmızı kiremit olsun",
    "PA-06 olsun, çatı sandviç panel olsun", "PA-06 olsun, tek eğimli çatı olsun", "PA-06 olsun, mahya önde olsun",
    "PA-06 olsun, çatı kırma olsun, eğim %40 olsun", "PA-06 olsun, kırma çatı olsun, saçak 60 cm", "PA-06-K olsun, eğim %40 olsun",
    "PA-06 olsun, yatak odasının üstüne cumba olsun", "PA-06 olsun, mutfağın üstüne cumba yapın", "PA-06 olsun, arka cepheye cumba olsun",
    "PA-06 olsun, iki cumba olsun", "PA-06 olsun, mutfak duvarını kırmak istiyoruz, çatıyı da değiştirelim",
    "PA-06 olsun, salona cumba pencere olsun, çatı da değişsin", "PA-06 olsun, mutfak ve salonun üstüne cumba olsun",
    "PA-06 olsun, yatak odası ve salonun üstünde cumba olsun", "PA-06 olsun, çatı kalkar mı",
    "PA-06-C olsun, yatak odasının üstüne de aynı cumbadan olsun", "PA-06-C olsun, cumba yatak odasının üstünde kalacak",
    "PA-06-C olsun, cumba arka cephede dursun", "PA-06 olsun, cumbalı olsun, arka cepheye de aynı cumbadan yapın",
    "PA-06-K olsun, duvar tarafına oluk olsun", "PA-06-K olsun, yağmur oluğu da olsun", "PA-06-K olsun, baca olsun",
])
def test_cati_istegi_seceneklerin_disindaysa_yonlendirilir(tmp_path, metin):
    """Seçeneklerin adı dışında bir şey isteyen çatı cümlesi (eğim, saçak, kaplama, başka oda ya da cephe, sayı) bugünkü gibi
    yönlendirilir; mesaj bayinin cümlesini aynen ve seçilebilecek çatıları yazar. Salon cumbası başka odaya çizilmez; istek düşmez."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz(metin, katalog_kodu=metin[:5], yapi_turu="prefabrik", varyantlar=[var("cati_degistir", metin.split(", ", 1)[1])])
    assert k.eylem == "yonlendir" and "otomatik yapılamıyor" in k.mesaj and "PA-06-K (Kırma)" in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin,aciklama,eylem", [
    ("PA-06 olsun, kırma çatı olsun, zemin kaplaması laminat olsun", "kırma çatı olsun", "secenek"),
    ("PA-06 olsun, kırma çatı yapılsın", "kırma çatı yapılması", "secenek"),
    ("PA-06-C olsun, cumba kalsın", "cumba kalsın", "is_emri"), ("PA-06-C olsun, cumba kalsın", None, "is_emri"),
    ("PA-06-K olsun, cumba kalsın", None, "secenek"), ("PA-06-K'yı alalım", "PA-06-K'yı alalım", "is_emri"),
    ("PA-06-K modelini alalım", "PA-06-K modelini alalım", "is_emri"), ("PA-06-K olsun", "kırma çatıya geçiş", "is_emri"),
    ("PA-06-K olsun", "PA-06-K kırma çatı seçildi", "is_emri"), ("PA-06 olsun, kırma çatı yapalım", "kırma çatı yap", "secenek"),
    ("PA-06 olsun ama kırma çatı olsun", "kırma çatı olsun", "secenek"), ("PA-06 olsun, çatıyı kırma yap", "çatıyı kırma yap", "secenek"),
])
def test_llm_cati_istegi_okunan_cumleyle_kiyaslanir(tmp_path, metin, aciklama, eylem):
    """Hakem yedinci tur: LLM'in çatı isteği bu mesajda okunan cümlelerle karşılanıyorsa (bayinin sözü ya da adlaştırması) seçim ya da set;
    çatı dışı cümle ("zemin kaplaması") isteği yönlendirtmez. "cumba kalsın" kodun çatısıyla çelişirse set, uyarsa o çatı."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz(metin, katalog_kodu=metin[:5], yapi_turu="prefabrik", varyantlar=[var("cati_degistir", aciklama)] if aciklama else [])
    assert k.eylem == eylem, k.mesaj
    if eylem == "is_emri":
        assert k.is_emri["talep"]["kaynak"] == ("PA06C" if "PA-06-C" in metin else "PA06K"), k.mesaj
    else:
        assert s.k.d["secenek_seti"]["tur"] == "cati_varyanti", k.mesaj


@pytest.mark.parametrize("metin,kod", [("PA-06-K'ya geçelim", "PA06K"), ("PA-06-C'ye geçelim", "PA06C"), ("PA-06-K modeline geçelim", "PA06K")])
def test_revizyonda_kodla_gecis_llm_okumasiyla(tmp_path, metin, kod):
    """Hakem sekizinci tur: r01 evin çatısıyla; LLM bayinin sözünü `aciklama`ya yazsa da kodla geçiş seçimdir (yönlendirilmez)."""
    s, _ = _plan(tmp_path)
    k = s.yaz(metin, katalog_kodu=metin[:7], varyantlar=[var("cati_degistir", metin)])
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    s, _ = _cati_seti(tmp_path / "b")
    _secildi(s, s.yaz("ikinci çatı olsun", varyantlar=[var("cati_degistir", "2. çatı")]), "PA06K")
    s, _ = _cati_seti(tmp_path / "c")
    _secildi(s, s.yaz(metin, katalog_kodu=metin[:7], varyantlar=[var("cati_degistir", metin)]), kod)


def test_cumba_kalsin_kodla_celisirse_sorulur(tmp_path):
    """Set açıkken "ikinci çatı olsun, cumba kalsın" (kırma + cumba) seçim değil: soru; r01 PA-06-C'de revizyon "PA-06-K olsun, cumba
    kalsın" çatı setini getirir, cumbasız plan çizilmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("ikinci çatı olsun, cumba kalsın")
    assert k.eylem == "sor" and "Hangi çatı olsun?" in k.mesaj, k.mesaj
    s = Sohbet(tmp_path / "b", kabul=PA | CATILAR)
    assert s.yaz("PA-06-C olsun", katalog_kodu="PA-06-C", yapi_turu="prefabrik").eylem == "is_emri"
    k = s.yaz("PA-06-K olsun, cumba kalsın", katalog_kodu="PA-06-K", varyantlar=[var("cati_degistir", "PA-06-K olsun, cumba kalsın")])
    assert k.eylem == "secenek" and s.k.d["secenek_seti"]["tur"] == "cati_varyanti", k.mesaj


def test_yonlendirme_bayinin_cumlesini_aynen_yazar(tmp_path):
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz("PA-06 olsun, çatı eğimi %40 olsun", katalog_kodu="PA-06", yapi_turu="prefabrik", varyantlar=[var("cati_degistir", "eğim %40")])
    assert k.mesaj.startswith('"çatı eğimi %40 olsun" isteği otomatik yapılamıyor; bu evde çatı için şunlar seçilebilir: PA-06 (Beşik, '
                              'kalkan önde), PA-06-K (Kırma), PA-06-C (Beşik + salonda cumba).'), k.mesaj


def test_cati_istegi_ve_pencere_birlikte(tmp_path):
    """Çatı kodu seçer, pencere cümlesi kendi yolundan uygulanır (aynı mesajda)."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz("PA-06-K olsun, banyo penceresi 120x50 olsun", katalog_kodu="PA-06-K", yapi_turu="prefabrik",
              varyantlar=[var("cati_degistir", "PA-06-K")], pencereler=[pen("banyo", "120x50")])
    assert k.eylem == "is_emri" and k.is_emri["talep"]["kaynak"] == "PA06K" and k.is_emri["cati"]["tip"] == "kirma", k.mesaj
    assert [a["olcu"] for a in k.is_emri["acikliklar"] if a.get("mahal") == "BANYO"] == ["120x50"], k.mesaj     # şablonda 60x40


def test_cati_seti_acikken_ve_revizyonda_secenek_disi_istek(tmp_path):
    """Seçeneklerin dışındaki çatı isteği yönlendirilir. Set açıkken (İE-42) plan onay bekler kalır, set düşer: sonraki "Onayla" çatıyı
    yeniden sorar (yönlendirilen istek onayı kaydettirmez)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("çatı eğimi %40 olsun", varyantlar=[var("cati_degistir", "çatı eğimi %40")])
    assert k.eylem == "yonlendir" and "otomatik yapılamıyor" in k.mesaj, k.mesaj
    assert s.k.d["asama"] == "onay_bekliyor" and (s.k.d.get("secenek_seti") or {}).get("durum") != "acik"
    k = _onayla(s)
    assert k.eylem == "secenek" and k.mesaj.startswith("Planınız onaylandı (r01). Şimdi çatıyı seçin."), k.mesaj
    s, _ = _plan(tmp_path / "b")
    k = s.yaz("çatı eğimi %40 olsun", varyantlar=[var("cati_degistir", "çatı eğimi %40")])
    assert k.eylem == "yonlendir" and "otomatik yapılamıyor" in k.mesaj, k.mesaj
    s = Sohbet(tmp_path / "c", kabul=PA | CATILAR)          # hakem altıncı tur: "kalacak" sözlü istek düşmez, r02 çizilmez
    assert s.yaz("PA-06-K olsun", katalog_kodu="PA-06-K", yapi_turu="prefabrik").eylem == "is_emri"
    m = "PA-06-C olsun, cumba yatak odasının üstünde kalacak"
    k = s.yaz(m, katalog_kodu="PA-06-C", varyantlar=[var("cati_degistir", "cumba yatak odasının üstünde")])
    assert k.eylem == "yonlendir" and k.mesaj.startswith('"cumba yatak odasının üstünde kalacak" isteği otomatik'), k.mesaj


@pytest.mark.parametrize("metin", ["kırma olsun", "kırmadan farklı olsun", "cumbasız olsun"])
def test_cati_seti_acikken_cati_adi_sorulur(tmp_path, metin):
    """Set açıkken çatının adı seçim yapmaz: "Hangi çatı olsun?" sorulur, set açık kalır, numara cevabı seçer."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, varyantlar=[var("cati_degistir", metin)])
    assert k.eylem == "sor" and "Hangi çatı olsun?" in k.mesaj and "3. PA-06-C (Beşik + salonda cumba)" in k.mesaj, k.mesaj
    assert s.k.d["secenek_seti"]["durum"] == "acik"
    _secildi(s, s.yaz("2", niyet="diger"), "PA06K")


@pytest.mark.parametrize("metin,kod", [("çatı K olsun", "PA06K"), ("K olsun", "PA06K"), ("C olsun", "PA06C"), ("PA-06 olsun", "PA06")])
def test_cati_seti_acikken_etiket_ve_evin_kodu(tmp_path, metin, kod):
    """Set açıkken mesajın etiketi ("çatı K") ve evin kodu seçimdir (LLM varyant okumasa da); evin kodu evin çatısıdır: onay."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin, katalog_kodu=None), kod)


@pytest.mark.parametrize("metin,alan", [
    ("kırma olsun", {}), ("cumbalı olan", {}), ("tamam", {}), ("kırma çatıyı seçiyorum", {}), ("kırma olsun", {"niyet": "diger"}),
    ("tamam", {"niyet": "onay"}), ("tamam", {"niyet": "diger"}), ("bakalım", {"katalog_kodu": "PA-06", "alan_m2": 85}),
])
def test_cati_seti_acikken_secim_yoksa_evin_catisi_cizilmez(tmp_path, metin, alan):
    """Hakem dördüncü tur: set açıkken kodsuz ve varyantsız mesaj evin çatısıyla çizilmiyor; "Hangi çatı olsun?" sorulur. İE-42: onay da
    seçim değildir (plan onaylandı, çatı bekleniyor); LLM'in bağlamdan yinelediği kod ve m² istek sayılmaz, onay kaydedilmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert k.eylem == "sor" and "Hangi çatı olsun?" in k.mesaj and s.k.d["secenek_seti"]["durum"] == "acik", k.mesaj
    assert K.PLAN_ONAYI not in k.gerekce and s.k.d["asama"] == "onay_bekliyor" and s.k.d.get("cati_adimi")


def test_cati_seti_acikken_pencere_istegi_plani_degistirir(tmp_path):
    """İE-42 (D-94: "Çatı seti açıkken plan değişirse set kapanır"): set açıkken yalnız pencere isteği planın değişikliğidir. Set kapanır,
    pencere evin çatısıyla r02'de uygulanır, r01'in onayı düşer; r02 onaylanınca çatı yeniden sorulur. (İE-37'de çatı sorulup pencere
    bekliyordu; plan o zaman henüz çizilmemişti.)"""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("banyo penceresi 120x50 olsun", pencereler=[pen("banyo", "120x50")])
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06", k.mesaj
    assert [a["olcu"] for a in k.is_emri["acikliklar"] if a.get("mahal") == "BANYO"] == ["120x50"], k.mesaj
    assert k.mesaj.endswith("Bu değişiklik r01 onayınızı geçersiz kıldı. r02 için yeniden onay gerekir."), k.mesaj
    assert s.k.d["asama"] == "onay_bekliyor" and not s.k.d.get("cati_adimi")
    eski = next(e for e in s.k.d["eski_setler"] if e["tur"] == "cati_varyanti")
    assert eski["durum"] == "eskidi"
    k = _onayla(s)                                       # r02'nin onayında çatı yeniden sorulur
    assert k.eylem == "secenek" and k.mesaj.startswith("Planınız onaylandı (r02). Şimdi çatıyı seçin."), k.mesaj
    k = s.yaz("2", niyet="diger")
    _secildi(s, k, "PA06K", rev=3)
    assert [a["olcu"] for a in k.is_emri["acikliklar"] if a.get("mahal") == "BANYO"] == ["120x50"], k.mesaj


def test_cati_seti_acikken_cati_ve_pencere_birlikte(tmp_path):
    """Set açıkken çatı ve pencere aynı mesajda: çatı seçilir, pencere uygulanır; plan değiştiği için mesaj onayın düştüğünü yazar."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("2 olsun, banyo penceresi 120x50 olsun", pencereler=[pen("banyo", "120x50")])
    _secildi(s, k, "PA06K")
    assert [a["olcu"] for a in k.is_emri["acikliklar"] if a.get("mahal") == "BANYO"] == ["120x50"], k.mesaj
    assert k.mesaj.startswith("Çatı: Kırma (PA-06-K). ") and k.mesaj.endswith("Bu değişiklik r01 onayınızı geçersiz kıldı. r02 için "
                                                                                "yeniden onay gerekir."), k.mesaj
    assert _onayla(s).gerekce == K.PLAN_ONAYI                # çatı seçildi: r02'nin onayında set gelmez


@pytest.mark.parametrize("metin", ["PA-06 olsun, çatı aynı kalsın", "PA-06 olsun, zemin kaplaması laminat olsun",
                                   "PA-06 olsun, girişe eğimli rampa yapın"])
def test_cati_istegi_olmayan_cumle_bugunku_yol(tmp_path, metin):
    """Hakem beşinci tur: "kalsın" cümlesi ve çatı dışı "kaplama", "eğimli" sözü çatı isteği değildir; plan evin çatısıyla r01 (İE-42),
    çatı onaydan sonra sorulur."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz(metin, katalog_kodu="PA-06", yapi_turu="prefabrik")
    assert k.eylem == "is_emri" and k.revizyon == 1 and k.is_emri["talep"]["kaynak"] == "PA06", k.mesaj


@pytest.mark.parametrize("metin,pencere", [("banyo penceresi 120x50 olsun, çatı aynı kalsın", True),
                                           ("kırma kalsın, banyo penceresi 120x50 olsun", True),
                                           ("banyo penceresi 120x50 olsun, çatı olduğu gibi kalsın", True),
                                           ("salonun zemin kaplaması laminat olsun", False)])
def test_cati_secenekli_evde_revizyon_yonlenmez(tmp_path, metin, pencere):
    """r01 PA-06-K; pencere revizyonu ve çatıyı koruyan söz çatı okumasına takılmaz: r02 aynı çatıyla."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    assert s.yaz("PA-06-K olsun", katalog_kodu="PA-06-K", yapi_turu="prefabrik").eylem == "is_emri"
    k = s.yaz(metin, pencereler=[pen("banyo", "120x50")] if pencere else [])
    assert k.eylem != "yonlendir" or "çatı için" not in k.mesaj, k.mesaj
    if pencere:
        assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
        assert [a["olcu"] for a in k.is_emri["acikliklar"] if a.get("mahal") == "BANYO"] == ["120x50"], k.mesaj


@pytest.mark.parametrize("metin,kod", [("2 numaralı çatı olsun", "PA06K"), ("3 numaralı olsun", "PA06C"), ("ikinci çatı olsun", "PA06K"),
                                      ("birinci çatı olsun", "PA06"), ("üçüncü olsun", "PA06C"), ("son çatı olsun", "PA06C")])
def test_cati_seti_acikken_numarali_secim(tmp_path, metin, kod):
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin), kod)


def test_revizyonda_cati_adi_seti_getirir(tmp_path):
    """r01 evin çatısıyla; onaydan önce revizyonda "çatı kırma olsun" → çatı seti; seçilen çatıyla r02 (plan aynı)."""
    s, r01 = _plan(tmp_path)
    r01 = r01.is_emri
    k = s.yaz("çatı kırma olsun", varyantlar=[var("cati_degistir", "çatı kırma olsun")])
    assert k.eylem == "secenek" and s.k.d["secenek_seti"]["tur"] == "cati_varyanti", k.mesaj
    k = s.dugme("s:{set}:PA06K")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert k.is_emri["mahaller"] == r01["mahaller"]


def test_cati_istegi_secenek_gorunmezse_bugunku_yol(tmp_path):
    """Seçenekleri kabul edilmemiş evde çatı isteği bugünkü gibi yönlendirilir (sessizce düşmez)."""
    s = Sohbet(tmp_path, kabul=PA)
    k = s.yaz("PA-06 olsun, çatı kırma olsun", katalog_kodu="PA-06", yapi_turu="prefabrik", varyantlar=[var("cati_degistir", "çatı kırma")])
    assert k.eylem == "yonlendir" and "otomatik yapılamıyor" in k.mesaj, k.mesaj


def test_kismi_kabul(tmp_path):
    """Yalnız kırma kabul edildiyse set iki çatı ("Bu eve 2 çatı uygulanır"); hiçbiri kabul edilmediyse onayda çatı sorulmaz, onay kaydedilir
    (bugünkü yol; öteki 28 ev de böyle)."""
    s, k = _cati_seti(tmp_path, kabul=PA | {"PA06K"})
    assert [a["kod"] for a in s.k.d["secenek_seti"]["adaylar"]] == ["PA06", "PA06K"], k.mesaj
    assert k.mesaj.startswith("Planınız onaylandı (r01). Şimdi çatıyı seçin. Bu eve 2 çatı uygulanır."), k.mesaj
    s, k = _cati_seti(tmp_path / "b", kabul=PA)
    assert (k.eylem, k.gerekce, s.plan["cati"]["tip"]) == ("cevapla", K.PLAN_ONAYI, "besik"), k.mesaj
    assert k.mesaj.startswith("Onayınız kaydedildi"), k.mesaj


def test_cati_seti_acikken_olcu_degisirse_set_eskir(tmp_path):
    """İE-25 kuralı prefabrikte de: çatı seti açıkken yeni m² sessizce düşmez. İE-42: plan çizilmiş olduğu için yeni talep konuşmayı
    kapatır (gönderilmiş plandan sonraki bugünkü kural) ve talep yeniden okunur. Hakem tur 1 (bulgu 9): LLM "revizyon" okusa da m²
    isteği aynı evin planında "değişmedi" diye düşmez; set kapanır, talep yeni m²'yle (oda programı taslaktan) yeniden okunur. Onay iki
    yolda da kaydedilmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("80 m2 2+1 olsun", alan_m2=80, oda_programi="2+1", niyet="yeni_talep")
    assert k.eylem == "sor" and "öne çıksın" in k.mesaj and not s.k.d.get("cati_adimi") and K.PLAN_ONAYI not in k.gerekce, k.mesaj
    k = s.yaz("fark etmez", niyet="yeni_talep")
    assert k.eylem == "secenek" and s.k.d["secenek_seti"]["tur"] == "alan", k.mesaj
    assert [a["kod"] for a in s.k.d["secenek_seti"]["adaylar"]] == ["PA04", "PA05", "PA06"]
    s, _ = _cati_seti(tmp_path / "b")
    k = s.yaz("80 m2 olsun", alan_m2=80)
    assert k.eylem == "sor" and "öne çıksın" in k.mesaj and not s.k.d.get("cati_adimi") and K.PLAN_ONAYI not in k.gerekce, k.mesaj
    assert "değişmedi" not in k.mesaj and s.k.d["taslak"]["alan_m2"] == 80 and s.k.d["taslak"]["oda_programi"] == "2+1"
    k = s.yaz("fark etmez", niyet="yeni_talep")
    assert k.eylem == "secenek" and [a["kod"] for a in s.k.d["secenek_seti"]["adaylar"]] == ["PA04", "PA05", "PA06"], k.mesaj
    s, _ = _cati_seti(tmp_path / "c")
    k = s.yaz("85 m2 2+1 olsun", alan_m2=85, oda_programi="2+1")             # LLM'in yinelediği aynı m² ve oda: istek değil, çatı sorulur
    assert k.eylem == "sor" and k.mesaj.startswith("Hangi çatı olsun?") and s.k.d.get("cati_adimi"), k.mesaj


def test_kabul_araci_cati_kodlarini_tanir(capsys):
    """K-A10 kabul aracı prefabrik kaydıyla çatı kodlarını da yazabilir (her kod ayrı; `--kuru` yazmaz); kayıtta olmayan kod durur."""
    from araclar import aday_kabul
    ev = str(ADAYLAR_PREFABRIK_JSON)
    assert aday_kabul.main(["--kodlar", "PA-06,PA-06-K,PA-06-C", "--tarih", "2026-11-12", "--adaylar", ev, "--kuru"]) == 0
    assert "3 kayıt yazılacak (PA06, PA06K, PA06C)" in capsys.readouterr().out
    assert aday_kabul.main(["--kodlar", "PA-06-Z", "--tarih", "2026-11-12", "--adaylar", ev, "--kuru"]) == 2
    assert "olmayan kod: PA06Z" in capsys.readouterr().out


def test_kart_altyazisi():
    from motor import bayi_gorseli as BG
    a = {**KAYIT["varyantlar"][1], "sunum": {"cati_adi": "Beşik + salonda cumba"}}
    assert BG.kart_altyazisi({**a, "cati_karti": True}) == ["Çatı: Beşik + salonda cumba", "87 m² katalog · kapalı 72,6 m²"]
    assert BG.kart_altyazisi(a) == ["Beşik + salonda cumba · 87 m² katalog · kapa"]     # işaretsiz: bugünkü tek satır (değişmez)


# ── İE-42 · geometri hakemi tur 1 (14 Kasım 2026 gece) ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin, alan", [
    ("tamam", {"niyet": "yeni_talep"}),                                          # bulgu 5: içeriksiz "yeni talep" konuşmayı sıfırlamaz
    ("bakalım", {"niyet": "yeni_talep", "katalog_kodu": "PA-06"}),               # LLM'in yinelediği evin kodu
    ("tamam", {"niyet": "diger"}),
])
def test_hakem1_iceriksiz_mesaj_cati_sorar(tmp_path, metin, alan):
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert k.eylem == "sor" and k.mesaj.startswith("Hangi çatı olsun?") and s.k.d.get("cati_adimi"), k.mesaj
    assert (s.plan["revizyon"], s.k.d["asama"], s.k.d["secenek_seti"]["durum"]) == (1, "onay_bekliyor", "acik")


def test_hakem1_acik_yeni_talep_sozu_seti_kapatir(tmp_path):
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("yeni talep: 60 m2 1+1 prefabrik", niyet="yeni_talep", alan_m2=60, oda_programi="1+1", yapi_turu="prefabrik")
    assert not k.mesaj.startswith("Hangi çatı olsun?") and not s.k.d.get("cati_adimi") and K.PLAN_ONAYI not in k.gerekce, k.mesaj


def test_hakem1_yalniz_musteri_bilgisi_dusmez(tmp_path):
    """Bulgu 3: set açıkken yalnız müşteri adı ya da sevk adresi taşıyan mesaj istektir: "Hangi çatı olsun?" sorulup düşmez; plan bilgiyle
    r02 olur, r01'in onayı düşer."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("müşteri Ayşe Deneme, sevk adresi Deneme İlçesi", musteri={"ad": "Ayşe Deneme", "sevk_adresi": "Deneme İlçesi"})
    assert k.eylem == "is_emri" and k.revizyon == 2 and s.plan["talep"]["kaynak"] == "PA06", k.mesaj
    assert (s.plan["talep"]["musteri_adi"], s.plan["kunye"]["sevk_adresi"]) == ("Ayşe Deneme", "Deneme İlçesi")
    assert k.mesaj.endswith("Bu değişiklik r01 onayınızı geçersiz kıldı. r02 için yeniden onay gerekir."), k.mesaj


@pytest.mark.parametrize("metin, alan, alanin_yeri", [
    ("1 olsun, sevk adresi Deneme İlçesi", {"musteri": {"sevk_adresi": "Deneme İlçesi"}}, ("kunye", "sevk_adresi", "Deneme İlçesi")),
    ("1 olsun, mutfak dolapları beyaz olsun", {"ozel_istekler": ["mutfak dolapları beyaz olsun"]},
     ("ozel_istekler", None, ["mutfak dolapları beyaz olsun"])),
    ("1 olsun, yatak odası 1 penceresi 120x180 olsun", {"pencereler": [pen("yatak odası 1", "120x180")]}, None),
])
def test_hakem1_evin_catisi_ve_ayni_mesajdaki_bilgi(tmp_path, metin, alan, alanin_yeri):
    """Bulgu 2: evin çatısı seçilip aynı mesajda bilgi ya da istek varsa onay o an kaydedilmez (bilgi düşerdi): plan bilgiyle r02, çatı
    seçilmiş sayılır (r02'nin onayında çatı yeniden sorulmaz)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert k.eylem == "is_emri" and k.revizyon == 2 and s.plan["talep"]["kaynak"] == "PA06" and K.PLAN_ONAYI not in k.gerekce, k.mesaj
    assert k.mesaj.startswith("Çatı: Beşik, kalkan önde (PA-06).") and "r01 onayınızı geçersiz kıldı" in k.mesaj, k.mesaj
    if alanin_yeri:
        a, b, deger = alanin_yeri
        assert (s.plan[a][b] if b else s.plan[a]) == deger
    k = _onayla(s)
    assert (k.eylem, k.gerekce, s.k.d["asama"]) == ("cevapla", K.PLAN_ONAYI, "onaylandi"), k.mesaj


def test_hakem1_evin_catisi_ve_planda_olan_istek_onaylar(tmp_path):
    """Bulgu 6: evin çatısı + planda zaten olan pencere ölçüsü (D-86: plan değişmedi) çatı seçimini düşürmez: r01 onaylanır, bayiye
    çatı ve zaten olan ölçü yazılır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("1 olsun, yatak odası 1 penceresi 120x120 olsun", pencereler=[pen("yatak odası 1", "120x120")])
    assert (k.eylem, k.gerekce, s.k.d["asama"], s.plan["revizyon"]) == ("cevapla", K.PLAN_ONAYI, "onaylandi", 1), k.mesaj
    assert k.mesaj.startswith("Çatı: Beşik, kalkan önde (PA-06). Plan r01 aynen kalır; YATAK ODASI 1 penceresi zaten 120x120. "
                              "Onayınız kaydedildi"), k.mesaj
    assert s.k.d["cati_secilen"] == "PA06" and not s.k.d.get("cati_adimi")


def test_hakem1_cati_ve_geri_cevrilen_istek_secimi_dusurmez(tmp_path):
    """Bulgu 6: çatı seçimi + otomatik yapılamayan istek (yönlendirme): plan değişmez, set açık kalır, bayiye çatı seçiminin kaydedilmediği
    yazılır ve setin düğmeleri yeniden gider; düğmeyle seçim r02'yi çizer."""
    s, _ = _cati_seti(tmp_path)
    st = s.k.d["secenek_seti"]
    k = s.yaz("2 olsun, verandayı arkaya alın", varyantlar=[var("veranda_degistir", "verandayı arkaya al")])
    assert k.eylem == "yonlendir" and k.mesaj.endswith("değişmedi. Çatı seçiminizi (PA-06-K) kaydetmedim; çatıyı yeniden seçin."), k.mesaj
    assert [b["id"] for b in k.butonlar] == [f"s:{st['id']}:{c}" for c in ("PA06", "PA06K", "PA06C")]
    assert (s.k.d["asama"], s.k.d["secenek_seti"]["durum"], s.plan["revizyon"]) == ("onay_bekliyor", "acik", 1) and s.k.d.get("cati_adimi")
    assert not s.k.d.get("cati_secilen")
    _secildi(s, s.dugme(f"s:{st['id']}:PA06K"), "PA06K")


def test_hakem1_yalniz_cati_degisince_onay_dusme_notu_yok(tmp_path):
    """Bulgu 7: başka çatı + planda zaten olan pencere: plan yalnız çatıda değişti, "r01 onayınızı geçersiz kıldı" yazılmaz; zaten olan
    ölçü yazılır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("2 olsun, yatak odası 1 penceresi 120x120 olsun", pencereler=[pen("yatak odası 1", "120x120")])
    _secildi(s, k, "PA06K")
    assert k.mesaj.startswith("Çatı: Kırma (PA-06-K). Plan aynı; YATAK ODASI 1 penceresi zaten 120x120. Ön onay planınız hazır (r02)"), k.mesaj
    assert "geçersiz kıldı" not in k.mesaj


@pytest.mark.parametrize("metin, niyet, kod", [
    ("K olsun, onaylıyorum", "onay", "PA06K"),
    ("1 olsun, onaylıyorum", "onay", "PA06"),
    ("PA-06-K olsun, fiyatı ne olur?", "soru", "PA06K"),
])
def test_hakem1_onay_ve_soru_sozunde_cati_secimi(tmp_path, metin, niyet, kod):
    """Bulgu 8: LLM "onay" ya da "soru" okusa da mesajdaki açık çatı seçimi okunur (evin çatısı onaylar, başka çatı r02)."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin, niyet=niyet), kod)


@pytest.mark.parametrize("metin, niyet, beklenen", [
    ("onaylıyorum", "onay", "Hangi çatı olsun?"),
    ("fiyatı ne olur?", "soru", "Planınız"),
])
def test_hakem1_secimsiz_onay_ve_soru(tmp_path, metin, niyet, beklenen):
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet=niyet)
    assert k.mesaj.startswith(beklenen) and s.k.d.get("cati_adimi") and s.k.d["secenek_seti"]["durum"] == "acik", k.mesaj
    assert K.PLAN_ONAYI not in k.gerekce and s.plan["revizyon"] == 1


def test_hakem1_kararsiz_cati_ve_istek_bayiye_yazilir(tmp_path):
    """Çatı sözü kararsız ("olmasın" sözü) ve mesajda başka istek var: "Hangi çatı olsun?" sorulur, öteki isteğin uygulanmadığı yazılır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("1 olsun, mutfak penceresi olmasın", pencereler=[pen("mutfak", None, islem="kaldir")])
    assert k.eylem == "sor" and k.mesaj.startswith("Hangi çatı olsun?") and s.k.d.get("cati_adimi"), k.mesaj
    assert k.mesaj.endswith("Mesajınızdaki öteki isteği uygulamadım. Önce çatıyı seçin, sonra o isteği yeniden yazın."), k.mesaj


# ── İE-42 · geometri hakemi tur 2 (14 Kasım 2026 gece) ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin, alan", [
    ("1 olsun, yükseklik 260 olsun", {"yukseklik_cm": 260}),
    ("1 olsun, dış kapı çelik olsun", {"dis_kapi": "çelik"}),
    ("PA-06 olsun, veranda olsun", {"katalog_kodu": "PA-06", "veranda": {"istiyor": True}}),
])
def test_hakem2_evin_catisi_ve_uygulanmayan_istek(tmp_path, metin, alan):
    """Y1: evin çatısı + Motor'un plana işlemediği istek (yükseklik, kapı, veranda): plan değişmedi ama onay kaydedilmez (istek sessiz
    düşerdi). Set açık kalır; bayiye isteğin uygulanmadığı ve çatı seçiminin kaydedilmediği yazılır, düğmeler yeniden gider."""
    s, _ = _cati_seti(tmp_path)
    st = s.k.d["secenek_seti"]
    k = s.yaz(metin, **alan)
    assert K.PLAN_ONAYI not in k.gerekce and s.k.d["asama"] == "onay_bekliyor" and s.plan["revizyon"] == 1, k.mesaj
    assert k.mesaj.endswith("değişmedi; isteğinizi plana uygulayamadım. Çatı seçiminizi (PA-06) kaydetmedim; çatıyı yeniden seçin."), k.mesaj
    assert s.k.d.get("cati_adimi") and s.k.d["secenek_seti"]["durum"] == "acik" and not s.k.d.get("onaylanan")
    assert [b["id"] for b in k.butonlar] == [f"s:{st['id']}:{c}" for c in ("PA06", "PA06K", "PA06C")]
    _secildi(s, s.dugme(f"s:{st['id']}:PA06"), "PA06")


def test_hakem2_baska_cati_ve_uygulanmayan_istek(tmp_path):
    """Y1'in başka çatıdaki karşılığı: plan yalnız çatıda değişti, istek "Plan aynı" ile düşmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("2 olsun, yükseklik 260 olsun", yukseklik_cm=260)
    _secildi(s, k, "PA06K")
    assert k.mesaj.startswith("Çatı: Kırma (PA-06-K). Plan aynı; isteğinizi plana uygulayamadım. Ön onay planınız hazır (r02)"), k.mesaj


@pytest.mark.parametrize("metin, alan, secim", [
    ("2 olsun, 100 m2 olsun", {"alan_m2": 100}, "PA-06-K"),
    ("PA-06-K olsun, 3+1 olsun", {"katalog_kodu": "PA-06-K", "oda_programi": "3+1"}, "PA-06-K"),
    ("1 olsun, 100 m2 olsun", {"alan_m2": 100}, "PA-06"),
])
def test_hakem2_cati_ve_talep_degisikligi(tmp_path, metin, alan, secim):
    """O1: çatı seçimiyle aynı mesajda m² ya da oda değişti: talep değişikliği önce gelir (istek "Plan aynı" ile düşmezdi). Set kapanır,
    talep yeni talep olur; bayiye çatı seçiminin kaydedilmediği yazılır, onay kaydedilmez. Hakem tur 3: set mesajı "Planınız onaylandı
    (r01)" demişti; cevap önce r01 onayının geçersiz kaldığını yazar."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="revizyon", **alan)
    assert k.mesaj.startswith(f"Talebiniz değişti; bu değişiklik r01 onayınızı geçersiz kıldı. Çatı seçiminizi ({secim}) kaydetmedim. "
                              "Önce yeni plan seçilir."), k.mesaj
    assert k.eylem != "is_emri" and K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("cati_adimi") and not s.k.d.get("cati_secilen")
    ts = s.k.d["taslak"]
    assert ts.get("alan_m2") == alan.get("alan_m2", 85) and ts.get("oda_programi") == alan.get("oda_programi", "2+1"), ts


@pytest.mark.parametrize("metin, niyet", [
    ("PA-06-K nasıl bir çatı?", "soru"),
    ("PA-06-K'nın fiyatı ne kadar?", "soru"),
    ("PA-06-K mı PA-06-C mi bilemedim, onaylıyorum", "onay"),
])
def test_hakem2_soru_cumlesindeki_kod_secim_degil(tmp_path, metin, niyet):
    """O2: soru cümlesindeki kod çatı seçimi değildir (K21): plan çizilmez, çatı seçilmiş yazılmaz, set açık kalır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet=niyet)
    assert k.eylem != "is_emri" and K.PLAN_ONAYI not in k.gerekce and s.plan["revizyon"] == 1, k.mesaj
    assert not s.k.d.get("cati_secilen") and s.k.d.get("cati_adimi") and s.k.d["secenek_seti"]["durum"] == "acik"


def test_hakem2_tamam_ve_kartin_m2_si(tmp_path):
    """O4: "tamam"ı LLM kartın m²'siyle yeni talep okur (87; taslakta 85): bayi sayı yazmadı, konuşma sıfırlanmaz, çatı sorulur."""
    s, _ = _cati_seti(tmp_path)
    no = s.plan["is_emri_no"]
    for niyet in ("yeni_talep", "revizyon", "diger"):
        k = s.yaz("tamam", niyet=niyet, katalog_kodu="PA-06", alan_m2=87)
        assert k.eylem == "sor" and k.mesaj.startswith("Hangi çatı olsun?") and s.plan["is_emri_no"] == no, (niyet, k.mesaj)


@pytest.mark.parametrize("metin, alan", [
    ("müşteri adı Ayşe Deneme", {"musteri": {"ad": "Ayşe Deneme"}}),
    ("mutfak penceresi 120x180 olsun", {"pencereler": [pen("mutfak", "120x180")]}),
])
@pytest.mark.parametrize("niyet", ["diger", "yeni_talep"])
def test_hakem2_diger_ve_yeni_talep_okunan_istek(tmp_path, metin, alan, niyet, sabit_saat):
    """O5: "diğer" ya da "yeni talep" okunan istek ve bilgi planın değişikliğidir: set sessizce kapanmaz, konuşma sıfırlanmaz; plan
    değişikliği bugünkü yoldan (r02 ya da pencere sorusu), r01'in onayı düşer.
    Saat sabit (`sabit_saat`): r01 ile r02 ayrı saniyeye düşünce numara değişiyor ve test yükte ara sıra kırmızı oluyordu (15 Kasım 2026)."""
    s, _ = _cati_seti(tmp_path)
    no = s.plan["is_emri_no"]
    k = s.yaz(metin, niyet=niyet, **alan)
    assert not k.mesaj.startswith("Anlayamadım") and s.plan["is_emri_no"] == no and not k.mesaj.startswith("Kaç oda"), k.mesaj
    if k.eylem == "is_emri":
        assert k.revizyon == 2 and k.mesaj.endswith("Bu değişiklik r01 onayınızı geçersiz kıldı. r02 için yeniden onay gerekir."), k.mesaj
    else:
        assert k.eylem == "sor" and s.k.d.get("cati_onayi_dustu") == 1, k.mesaj


def test_hakem2_talep_degisince_onceki_bilgi_kalir(tmp_path):
    """O6: m² değişikliği yeni talep olur ama önceki mesajların bilgisi düşmez (müşteri, özel istek)."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz("85 m2 2+1 prefabrik ev, müşteri Ayşe Deneme, mutfak dolapları beyaz olsun", alan_m2=85, oda_programi="2+1",
              yapi_turu="prefabrik", musteri={"ad": "Ayşe Deneme"}, ozel_istekler=["mutfak dolapları beyaz olsun"])
    if k.eylem == "sor" and "öne çıksın" in (k.mesaj or ""):
        k = s.yaz("fark etmez", niyet="yeni_talep")
    k = s.dugme("s:{set}:PA06")
    assert k.eylem == "is_emri", k.mesaj
    assert _onayla(s).eylem == "secenek"
    k = s.yaz("80 m2 olsun", niyet="revizyon", alan_m2=80)
    ts = s.k.d["taslak"]
    assert (ts.get("musteri") or {}).get("ad") == "Ayşe Deneme" and ts.get("ozel_istekler") == ["mutfak dolapları beyaz olsun"], ts
    assert (ts.get("alan_m2"), ts.get("oda_programi"), ts.get("yapi_turu")) == (80, "2+1", "prefabrik"), ts


def test_hakem2_kodla_secilen_evde_m2_istegi(tmp_path):
    """O8: kodla seçilen evde (taslakta m² yok) "80 m2 olsun" ±%10 toleransa takılmaz: talep değişti (87 m²'lik ev)."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz("PA-06 olsun", katalog_kodu="PA-06")
    assert k.eylem == "is_emri" and s.plan["talep"]["kaynak"] == "PA06", k.mesaj
    assert _onayla(s).eylem == "secenek"
    k = s.yaz("80 m2 olsun", niyet="revizyon", alan_m2=80)
    assert not k.mesaj.startswith("Hangi çatı olsun?") and not s.k.d.get("cati_adimi") and s.k.d["taslak"].get("alan_m2") == 80, k.mesaj


def test_hakem2_zaten_notu_yalniz_bu_mesajin_odasi(tmp_path):
    """D1: r02'de yatak odası penceresi değişti; çatı setinden K seçilince "Plan aynı" notu önceki revizyonun penceresini yazmaz."""
    s, _ = _plan(tmp_path)
    k = s.yaz("yatak odası 1 penceresi 120x180 olsun", pencereler=[pen("yatak odası 1", "120x180")])
    assert k.eylem == "is_emri" and k.revizyon == 2, k.mesaj
    st = _onayla(s)
    k = s.dugme("s:{set}:PA06K")
    _secildi(s, k, "PA06K", rev=3)
    assert k.mesaj.startswith("Çatı: Kırma (PA-06-K). Plan aynı. Ön onay planınız hazır (r03)"), k.mesaj


def test_hakem2_pencere_sorusu_hicbiri_yalniz_cati(tmp_path):
    """D2: çatı + iki pencereli oda → "Hangi pencere?" → "hiçbiri": plan yalnız çatıda değişti; "Çatı:" yazılır, onay düşme notu yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("2 olsun, salon penceresi 120x180 olsun", pencereler=[pen("salon", "120x180")])
    assert k.eylem == "sor" and k.soru_alani == "pencere_secim", k.mesaj
    k = s.yaz("hiçbiri", niyet="diger")
    _secildi(s, k, "PA06K")
    assert "Çatı: Kırma (PA-06-K). Plan aynı." in k.mesaj and "geçersiz kıldı" not in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin, kod", [("2 olsun onaylıyorum", "PA06K"), ("ikinci çatı olsun, onaylıyorum", "PA06K")])
def test_hakem2_virgulsuz_onay_sozunde_secim(tmp_path, metin, kod):
    """D4: onay sözü virgülsüz ya da sıra sözüyle gelince de seçim okunur."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin, niyet="onay"), kod)


def test_hakem2_onay_sozunde_secimsiz_istek_bayiye_yazilir(tmp_path):
    """D4: onay niyetinde seçim yok ama pencere isteği var: "Hangi çatı olsun?" ve isteğin uygulanmadığı yazılır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("onaylıyorum, mutfak penceresi 120x180 olsun", niyet="onay", pencereler=[pen("mutfak", "120x180")])
    assert k.eylem == "sor" and k.mesaj.startswith("Hangi çatı olsun?"), k.mesaj
    assert k.mesaj.endswith("Mesajınızdaki öteki isteği uygulamadım. Önce çatıyı seçin, sonra o isteği yeniden yazın."), k.mesaj


# ── İE-42 · geometri hakemi üçüncü tur (14 Kasım 2026 gecesi): istek bayinin sözünden, LLM'in alanından değil (K18) ─────────────────────
def _ayse_seti(tmp_path: Path) -> Sohbet:
    """Müşterisi ve özel isteği olan talep → PA-06 r01 → Onayla → çatı seti."""
    s = Sohbet(tmp_path, kabul=PA | CATILAR)
    k = s.yaz("85 m2 2+1 prefabrik ev, müşteri Ayşe Deneme, mutfak dolapları beyaz olsun", alan_m2=85, oda_programi="2+1",
              yapi_turu="prefabrik", musteri={"ad": "Ayşe Deneme"}, ozel_istekler=["mutfak dolapları beyaz olsun"])
    if k.eylem == "sor" and "öne çıksın" in (k.mesaj or ""):
        k = s.yaz("fark etmez", niyet="yeni_talep")
    assert s.dugme("s:{set}:PA06").eylem == "is_emri"
    assert _onayla(s).eylem == "secenek"
    return s


@pytest.mark.parametrize("metin, alan", [
    ("1 olsun, yükseklik 260 olsun", {}),                                          # LLM alanı yok, istek yalnız sözde
    ("1 olsun, çatı kaplaması kiremit olsun", {"cati": {"kaplama": "kiremit"}}),
    ("1 olsun, çatı eğimi %30 olsun", {}),
    ("1 olsun, mutfak duvarını kaldırın", {}),
    ("1 olsun, banyoya küvet koyalım", {}),
    ("1 olsun, veranda 12 m2 olsun", {"veranda": {"istiyor": True, "alan_m2": 12}}),
])
def test_hakem3_evin_catisi_ve_sozdeki_istek_onay_kaydetmez(tmp_path, metin, alan):
    """Y1 (genel): evin çatısıyla aynı mesajdaki istek Motor'un okuduğu bir alan taşımasa da istektir. Onay kaydedilmez, set açık kalır,
    bayiye isteğin uygulanmadığı ve çatı seçiminin kaydedilmediği yazılır (önce "Onayınız kaydedildi" gidiyordu, istek düşüyordu)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert K.PLAN_ONAYI not in k.gerekce and s.k.d["asama"] == "onay_bekliyor" and not s.k.d.get("onaylanan"), k.mesaj
    assert "isteğinizi plana uygulayamadım" in k.mesaj and "Çatı seçiminizi (PA-06) kaydetmedim" in k.mesaj, k.mesaj
    assert s.k.d.get("cati_adimi") and s.k.d["secenek_seti"]["durum"] == "acik" and s.k.d["taslak"]["alan_m2"] == 85


@pytest.mark.parametrize("metin, alan", [("2 olsun, çatı kaplaması shingle olsun", {"cati": {"kaplama": "shingle"}}),
                                         ("2 olsun, 100 m2 olur mu?", {"niyet": "soru", "alan_m2": 100})])
def test_hakem3_baska_cati_ve_uygulanmayan_istek_yazilir(tmp_path, metin, alan):
    """Y1: başka çatı + uygulanmayan istek (ya da soru): plan yalnız çatıda değişir, istek "Plan aynı; isteğinizi plana uygulayamadım"
    diye yazılır. Soru cümlesindeki m² talebi değiştirmez (bulgu 4)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    _secildi(s, k, "PA06K")
    assert k.mesaj.startswith("Çatı: Kırma (PA-06-K). Plan aynı; isteğinizi plana uygulayamadım."), k.mesaj
    assert s.k.d["taslak"]["alan_m2"] == 85


@pytest.mark.parametrize("metin, alan", [
    ("salon 25 m2 olsun", {"ozel_istekler": ["salon 25 m2 olsun"], "alan_m2": 25}),
    ("1 olsun, veranda 12 m2 olsun", {"veranda": {"istiyor": True, "alan_m2": 12}, "alan_m2": 12}),
    ("2 olsun, yatak odası 15 m2 olsun", {"ozel_istekler": ["yatak odası 15 m2"], "alan_m2": 15}),
    ("1 olsun, arsa 500 m2", {"ozel_istekler": ["arsa 500 m2"], "alan_m2": 500}),
])
def test_hakem3_oda_veranda_arsa_m2_si_evin_m2_si_degil(tmp_path, metin, alan):
    """Bulgu 1: önünde oda, veranda ya da arsa sözü olan m² evin alanı değildir (LLM evin alanı diye okusa da). Plan düşmez, konuşma
    sıfırlanmaz; taslağın m²'si 85 kalır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert "Talebiniz değişti" not in k.mesaj and s.k.d["taslak"]["alan_m2"] == 85 and s.plan["is_emri_no"], k.mesaj


@pytest.mark.parametrize("metin, alan", [("alanı 100 olsun", {"alan_m2": 100}), ("yüz metrekare olsun", {"alan_m2": 100})])
def test_hakem3_birimsiz_m2_sozu_talep_degisikligi(tmp_path, metin, alan):
    """Bulgu 9: birimsiz ya da yazıyla m² (LLM okur, söz destekler) talebin değişikliğidir; sessizce düşmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="revizyon", **alan)
    assert k.mesaj.startswith("Talebiniz değişti; bu değişiklik r01 onayınızı geçersiz kıldı. Önce yeni plan seçilir."), k.mesaj
    assert s.k.d["taslak"]["alan_m2"] == 100 and not s.k.d.get("cati_adimi")


def test_hakem3_pencere_olcusu_dis_olcu_degil(tmp_path):
    """Bulgu 8: pencere ölçüsü ("60x40", "1,20x1,20") dış ölçü değildir; LLM'in bağlamdan yinelediği dış ölçü talebi değiştirmez."""
    yanki = {"dis_olcu": {"en_m": 7.5, "boy_m": 11.5}}
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("1 olsun, banyo penceresi 60x40 olsun", pencereler=[pen("banyo", "60x40")], **yanki)
    _secildi(s, k, "PA06")
    assert "BANYO penceresi zaten 60x40" in k.mesaj, k.mesaj
    s, _ = _cati_seti(tmp_path / "b")
    k = s.yaz("mutfak penceresi 1,20x1,20 olsun", pencereler=[pen("mutfak", "120x120")], **yanki)
    assert k.eylem == "sor" and k.soru_alani == "pencere_secim" and "Talebiniz değişti" not in k.mesaj, k.mesaj


def test_hakem3_onceki_revizyonun_notu_onay_kaydettirmez(tmp_path):
    """Bulgu 3: r02'nin çatı setinde "1 olsun, mutfak penceresi 120x120 olsun" (LLM pencere okumadı): önceki revizyonun "zaten" notu bu
    mesajın isteği sayılmaz, onay kaydedilmez."""
    s, _ = _plan(tmp_path)
    k = s.yaz("yatak odası 1 penceresi 120x180 olsun", pencereler=[pen("yatak odası 1", "120x180")])
    assert k.revizyon == 2, k.mesaj
    assert _onayla(s).eylem == "secenek"
    k = s.yaz("1 olsun, mutfak penceresi 120x120 olsun")
    assert K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan"), k.mesaj
    assert "isteğinizi plana uygulayamadım" in k.mesaj and "zaten" not in k.mesaj, k.mesaj


def test_hakem3_onay_sozuyle_talep_degisikligi(tmp_path):
    """Bulgu 4: onay sözüyle gelen talep değişikliği de çatı seçiminden önce gelir."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("onaylıyorum, PA-06-K olsun, 3+1 olsun", niyet="onay", oda_programi="3+1")
    assert k.mesaj.startswith("Talebiniz değişti; bu değişiklik r01 onayınızı geçersiz kıldı. Çatı seçiminizi (PA-06-K) kaydetmedim."), k.mesaj
    assert K.PLAN_ONAYI not in k.gerekce and s.k.d["taslak"]["oda_programi"] == "3+1" and not s.k.d.get("cati_secilen")


@pytest.mark.parametrize("niyet", ["diger", "revizyon", "yeni_talep"])
def test_hakem3_soru_cumlesi_her_niyette_secim_degil(tmp_path, niyet):
    """Bulgu 5: soru cümlesindeki kod her niyette seçim değildir (r02 çizilmez); çatı sorulur."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("PA-06-K nasıl bir çatı?", niyet=niyet)
    assert k.eylem == "sor" and k.mesaj.startswith("Hangi çatı olsun?") and s.plan["revizyon"] == 1 and s.k.d["secenek_seti"]["durum"] == "acik", k.mesaj


def test_hakem3_baska_musterinin_talebi(tmp_path):
    """Bulgu 6, 7: başka müşterinin talebi (ad sözde geçiyor, ilk adı farklı) eski planın revizyonu olmaz ve eski müşterinin bilgisini
    taşımaz; bayiye önceki planın onayının kaydedilmediği yazılır."""
    # D-172 (BK-94): 60 m² 1+1 için plan yok, talep artık iletilir (taslak kapanır); müşteri değişimi planı olan 2+1 ile sınanır
    s = _ayse_seti(tmp_path / "a")
    k = s.yaz("Mehmet Deneme için 60 m2 1+1 lazım", niyet="yeni_talep", alan_m2=60, oda_programi="1+1", musteri={"ad": "Mehmet Deneme"},
              ozel_istekler=["mutfak dolapları beyaz olsun"])
    assert k.eylem == "yonlendir" and k.mesaj.startswith("Talebiniz değişti; bu değişiklik r01 onayınızı geçersiz kıldı."), k.mesaj
    assert "Ayşe" not in k.mesaj and not s.k.d.get("son_is_emri"), k.mesaj
    s = _ayse_seti(tmp_path)
    k = s.yaz("Mehmet Deneme için 60 m2 2+1 lazım", niyet="yeni_talep", alan_m2=60, oda_programi="2+1", musteri={"ad": "Mehmet Deneme"},
              ozel_istekler=["mutfak dolapları beyaz olsun"])
    ts = s.k.d["taslak"]
    assert k.mesaj.startswith("Talebiniz değişti; bu değişiklik r01 onayınızı geçersiz kıldı."), k.mesaj
    assert ts["musteri"]["ad"] == "Mehmet Deneme" and not ts.get("ozel_istekler"), ts
    s = _ayse_seti(tmp_path / "b")
    no = s.plan["is_emri_no"]
    k = s.yaz("Mehmet Deneme için de aynısından bir tane", niyet="yeni_talep", musteri={"ad": "Mehmet Deneme"}, katalog_kodu="PA-06")
    assert k.mesaj.startswith(f"Önceki planınızın ({no} r01) onayı kaydedilmedi; çatısı seçilmemişti."), k.mesaj
    assert k.revizyon == 1 and not s.k.d.get("onaylanan"), k.mesaj
    s = _ayse_seti(tmp_path / "c")                                              # ad düzeltmesi aynı müşteridir (O5: planın revizyonu)
    k = s.yaz("müşteri adı Ayşe Deneme Yılmaz olsun", niyet="yeni_talep", musteri={"ad": "Ayşe Deneme Yılmaz"})
    assert k.eylem == "is_emri" and k.revizyon == 2 and s.k.d["taslak"]["ozel_istekler"] == ["mutfak dolapları beyaz olsun"], k.mesaj


@pytest.mark.parametrize("alan", [{"dis_olcu": {"en_m": 7.5, "boy_m": 11.6}}, {"veranda": {"istiyor": True}}, {"yukseklik_cm": 280},
                                  {"cati": {"kaplama": "trapez"}}, {"katalog_kodu": "PA-06", "alan_m2": 87, "oda_programi": "2+1"}])
def test_hakem3_yanki_alanlar_soruyu_bozmaz(tmp_path, alan):
    """Bulgu 10 (O4): "tamam" mesajında LLM'in yinelediği alan (ölçü, veranda, yükseklik, kaplama) istek değildir: çatı sorulur."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("tamam", niyet="yeni_talep", **alan)
    assert k.eylem == "sor" and k.mesaj.startswith("Hangi çatı olsun?") and s.k.d["secenek_seti"]["durum"] == "acik", k.mesaj


def test_hakem3_baska_eve_gecince_onceki_onay_yazilir(tmp_path):
    """Set "Planınız onaylandı (r01)" demişti; bayi başka bir eve geçince onayın kaydedilmediği yazılır."""
    s, _ = _cati_seti(tmp_path)
    no = s.plan["is_emri_no"]
    k = s.yaz("PA-04 olsun", niyet="yeni_talep", katalog_kodu="PA-04")
    assert k.eylem == "is_emri" and k.mesaj.startswith(f"Önceki planınızın ({no} r01) onayı kaydedilmedi; çatısı seçilmemişti."), k.mesaj


# ── İE-42 · geometri hakemi dördüncü tur (15 Kasım 2026 gecesi) ──────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin, alan", [
    ("1 olsun, yatak odası 1 penceresi 120x120 ve yükseklik 260 olsun", {"pencereler": [pen("yatak odası 1", "120x120")]}),
    ("1 olsun, yatak odaları 120x120 olsun, iç kapılar ahşap olsun",
     {"pencereler": [pen("yatak odası 1", "120x120"), pen("yatak odası 2", "120x120")]}),
])
def test_hakem4_zaten_olan_pencere_ve_baska_istek_onay_kaydetmez(tmp_path, metin, alan):
    """Y-A: planda zaten olan pencere + aynı mesajın başka isteği (aynı cümlede ya da ayrı): istek cümlesi sayısı not sayısıyla değil, her
    cümle notla tümüyle açıklanıyor mu diye kıyaslanır. Onay kaydedilmez; bayiye zaten olan pencere ve öteki isteğin uygulanmadığı yazılır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan"), k.mesaj
    assert "penceresi zaten 120x120; öteki isteğinizi plana uygulayamadım" in k.mesaj and "kaydetmedim" in k.mesaj, k.mesaj


@pytest.mark.parametrize("kod", ["1", "2"])
def test_hakem4_llm_yankisi_pencere_notu_degil(tmp_path, kod):
    """Y-A: LLM'in yinelediği eski pencere ("1 olsun, iç kapılar ahşap olsun" → YATAK ODASI 1 120x120) bayinin sözü değildir: "zaten"
    notu cevaba girmez, onay kaydedilmez, kapı isteği "uygulayamadım" diye yazılır (başka çatıda da)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(f"{kod} olsun, iç kapılar ahşap olsun", pencereler=[pen("yatak odası 1", "120x120")])
    assert K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan") and "zaten" not in k.mesaj, k.mesaj
    assert "isteğinizi plana uygulayamadım" in k.mesaj, k.mesaj
    if kod == "2":
        _secildi(s, k, "PA06K")


def test_hakem4_llm_yankisi_pencere_sorusu_acmaz(tmp_path):
    """Y5: sözde pencere yokken LLM'in yinelediği pencere taslağa girmez, "Hangi pencere?" sorusu açılmaz."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("1 olsun, verandayı kaldırın", pencereler=[pen("salon", "120x120")])
    assert k.soru_alani != "pencere_secim" and "pencere" not in k.mesaj.lower() and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", ["1 olsun, ev 2 katlı olsun", "1 olsun, dubleks olsun", "1 olsun, çelik olsun",
                                   "1 olsun, prefabrik değil çelik olsun"])
def test_hakem4_kat_ve_yapi_sozu_talep_degisikligi(tmp_path, metin):
    """B2: kat ve yapı türü sözü LLM alanı boşken de bayinin sözünden okunur: talep değişti, onay kaydedilmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin)
    assert k.mesaj.startswith("Talebiniz değişti; bu değişiklik r01 onayınızı geçersiz kıldı."), k.mesaj
    assert K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan")


@pytest.mark.parametrize("metin", ["PA-06 tek katlı prefabrik, 1 olsun", "1 olsun, 2 katlı olmasın"])
def test_hakem4_evin_kendi_kat_ve_yapi_sozu_talep_degil(tmp_path, metin):
    """B2: evin kendi kat ve yapı sözü ("tek katlı prefabrik") ve olumsuz kat sözü talebi değiştirmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin)
    assert "Talebiniz değişti" not in k.mesaj and s.k.d["taslak"]["alan_m2"] == 85, k.mesaj


@pytest.mark.parametrize("metin, alan", [
    ("1 olsun, 15 m2'lik veranda ekleyin", {"veranda": {"istiyor": True, "alan_m2": 15}, "alan_m2": 15}),
    ("1 olsun, 15 m²'lik teras olsun", {"alan_m2": 15}),
    ("1 olsun, veranda kısmının alanı da 12 m2 olsun", {"alan_m2": 12}),
    ("1 olsun, sundurma 15 m2 olsun", {"alan_m2": 15}),
    ("1 olsun, giriş 12 m2 olsun", {"alan_m2": 12}),
])
def test_hakem4_ekli_ve_uzak_alan_sozu_evin_m2_si_degil(tmp_path, metin, alan):
    """B1: "15 m2'lik veranda", "veranda kısmının alanı da 12 m2", sundurma ve giriş m²'si evin alanı değildir: talep değişmez, onay
    kaydedilmez (istek uygulanmadıysa bayiye yazılır)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert "Talebiniz değişti" not in k.mesaj and K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan"), k.mesaj
    assert s.k.d["taslak"]["alan_m2"] == 85


@pytest.mark.parametrize("metin, alan", [("2 olsun, mutfak 3x4 olsun", {"dis_olcu": {"en_m": 3, "boy_m": 4}}),
                                         ("1 olsun, salonu 5x6 yapın", {"dis_olcu": {"en_m": 5, "boy_m": 6}}),
                                         ("1 olsun, yatak odası 1 3x4 olsun", {})])
def test_hakem4_oda_olcusu_dis_olcu_degil(tmp_path, metin, alan):
    """B8: oda sözüyle gelen ölçü evin dış ölçüsü değildir: talep değişmez, taslak boşalmaz, onay kaydedilmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert "Talebiniz değişti" not in k.mesaj and "dış ölçü" not in k.mesaj and not s.k.d.get("onaylanan"), k.mesaj
    assert s.k.d["taslak"]["alan_m2"] == 85 and not s.k.d["taslak"].get("dis_olcu"), s.k.d["taslak"]


@pytest.mark.parametrize("metin", ["Mehmet Yılmazın evi için de aynısı lazım", "Mehmet beye de aynısı"])
def test_hakem4_ekli_ad_baska_musteri(tmp_path, metin):
    """B6: ekli ad ("Yılmazın", "beye") da müşterinin adıdır: Ayşe'nin planının revizyonu çizilmez, özel isteği taşınmaz."""
    s = _ayse_seti(tmp_path)
    no = s.plan["is_emri_no"]
    k = s.yaz(metin, niyet="yeni_talep", musteri={"ad": "Mehmet Yılmaz" if "Yılmaz" in metin else "Mehmet Bey"},
              ozel_istekler=["mutfak dolapları beyaz olsun"])
    assert k.eylem != "is_emri" and k.mesaj.startswith(f"Önceki planınızın ({no} r01) onayı kaydedilmedi"), k.mesaj
    assert not s.k.d["taslak"].get("ozel_istekler"), s.k.d["taslak"]


def test_hakem4_baska_musteride_ozel_istek_yankisi_tasinmaz(tmp_path):
    """B7: başka müşterinin talebinde LLM'in yinelediği eski özel istek yeni talebe girmez."""
    s = _ayse_seti(tmp_path)
    s.yaz("Mehmet Deneme için 85 m2 2+1 lazım", niyet="yeni_talep", alan_m2=85, oda_programi="2+1", musteri={"ad": "Mehmet Deneme"},
          ozel_istekler=["mutfak dolapları beyaz olsun"])
    ts = s.k.d["taslak"]
    assert ts["musteri"]["ad"] == "Mehmet Deneme" and not ts.get("ozel_istekler"), ts


@pytest.mark.parametrize("metin", ["1 olsun, onay veriyoruz", "1 olsun, devam edelim", "1 olsun, işleme alın", "1 olsun, saygılar",
                                   "1 olsun, müşteri beğendi", "PA-06'da kalalım", "1 olsun, 85 m²'lik olan", "1 olsun abi",
                                   "1 numaralı çatı olsun hocam", "birinciyi seçiyoruz", "1 olsun saol", "ilk çatı yeterli", "1 yeter",
                                   "1 olsun sağ olun", "1 olsun kolay gelsin", "1'i seçtik, bu şekilde devam", "1 olsun, başka isteğimiz yok",
                                   "evin kendi çatısı olsun", "olduğu gibi kalsın", "1 olsun bu haliyle onaylıyoruz", "1 uygun"])
def test_hakem4_onay_ve_nezaket_sozu_secimdir(tmp_path, metin):
    """O-B, D-D: onay, devam, teşekkür, hitap ve yeterlik sözü istek değildir; ekli sıra sözü ve "evin kendi çatısı" seçimdir: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin)
    _secildi(s, k, "PA06")


@pytest.mark.parametrize("metin", ["1 olsun, bir de başka model gönderin", "1 olsun, paravan olur mu?", "1 olsun, 85 değil 95 olsun",
                                   "1 olsun, sağ tarafa kapı", "aynı çatı kalsın, salon büyük olsun", "1 olsun, 2 kat olsun"])
def test_hakem4_istek_ve_soru_onay_kaydetmez(tmp_path, metin):
    """O-C, D-E: "başka model", "paravan" ("para" değil), sayı ve oda isteği seçimle birlikte gelince onay kaydedilmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin)
    assert K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan"), k.mesaj


def test_hakem4_fiyat_ve_teslim_sorusu_cevaplanir(tmp_path):
    """D-E: seçimle birlikte gelen fiyat, süre ya da teslim sorusu onayı engellemez ve cevapsız kalmaz."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("1 olsun, teslim ne zaman olur?")
    _secildi(s, k, "PA06")
    assert k.mesaj.endswith("Teklif aşamasına geçiliyor. Fiyat, süre ve teslim bilgisi teklifle gelir."), k.mesaj


def test_hakem4_seti_kapatan_istek_yazilir(tmp_path):
    """Çatı seçimi olmadan gelen ve planı değiştirmeyen istek ("yükseklik 260 olsun") seti kapatır; bayiye uygulanmadığı yazılır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("yükseklik 260 olsun")
    assert k.gerekce == K.PLAN_DEGISMEDI and "değişmedi; isteğinizi plana uygulayamadım. Onaylayabilir" in k.mesaj, k.mesaj


# ── İE-42 · geometri hakemi tur 5 (15 Kasım 2026 gecesi): çatı sözü seçimle çelişmez, istek dar okunur ─────────────────────────────
def _soruldu(s: Sohbet, k):
    """Seçim yok: "Hangi çatı olsun?"; plan r01, set açık, onay kaydedilmedi."""
    assert k.eylem == "sor" and k.mesaj.startswith("Hangi çatı olsun?"), k.mesaj
    assert (s.plan["revizyon"], s.k.d["secenek_seti"]["durum"], s.k.d.get("onaylanan")) == (1, "acik", None), k.mesaj
    assert s.k.d.get("cati_adimi") and K.PLAN_ONAYI not in k.gerekce


@pytest.mark.parametrize("metin", ["mevcut çatıdan farklı olsun", "eski çatıdan başka bir çatı olsun", "kendi çatısı farklı olsun",
                                   "evin kendi çatısından farklı bir çatı olsun", "evin kendi çatısı olmasın",
                                   "1 olsun, mevcut çatıdan farklı olsun", "1 olsun, evin kendi çatısı olmasın"])
def test_hakem5_farkli_ve_olumsuz_kendi_cati_secim_degil(tmp_path, metin):
    """Y1: "farklı", "başka" ya da olumsuz sözlü "evin kendi çatısı" evin çatısını seçmez; numarayla birlikte de kararsızlıktır."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin))


@pytest.mark.parametrize("metin", ["1 olsun, kalkan sağ olsun", "1 olsun, çatı sağ olsun", "1 olsun, kalkan sağda olsun"])
def test_hakem5_sag_olsun_yon_sozudur(tmp_path, metin):
    """Y2: "sağ olsun" teşekkür değildir; yön isteği onay kaydettirmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin)
    assert K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan") and s.plan["revizyon"] == 1, k.mesaj


@pytest.mark.parametrize("metin", ["1 olsun, kırmayı alın", "1 olsun, kırmada kalalım", "1 olsun, cumbalı devam edelim",
                                   "1 olsun, müşteri kırmayı beğendi", "1 olsun, K ile devam edelim", "1 olsun, kırma ile devam",
                                   "1 olsun, teklifte K de olsun", "1 olsun, teklifte 2 de olsun", "şimdilik 1 olsun, başka çatıya da bakalım",
                                   "1 olsun, kırma gelsin", "1 olsun, cumba gelsin", "1 olsun, başka çatı modeli de görelim",
                                   "1 olsun, farklı çatı da olsun", "K olsun, kalkan sağ olsun", "2 olsun, cumbalı olsun"])
def test_hakem5_cati_adi_ve_etiket_secimle_celisir(tmp_path, metin):
    """Y3: numarayla seçilen çatı ile aynı mesajdaki başka çatı adı, etiketi, numarası ya da "başka çatı" sözü çelişir: "Hangi çatı olsun?"."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin))


@pytest.mark.parametrize("metin", ["1 olsun, 5 numaralı modele geçelim", "1 olsun, L tipi olsun", "1 olsun, model 6 olsun"])
def test_hakem5_setin_disindaki_numara_ve_harf_istektir(tmp_path, metin):
    """Y3: setin dışındaki numara ("5", "6") ve harf ("L" üç çatılı PA-06'da) dolgu değildir: onay kaydedilmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin)
    assert K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin, mahal", [
    ("1 olsun, yatak odası 1 penceresi 120x120 olsun ve veranda olsun", "yatak odası 1"),
    ("1 olsun, yatak odası 1 penceresi 120x120 olsun ve bir oda daha olsun", "yatak odası 1"),
    ("1 olsun, yatak odası 1 penceresi 120x120 olsun ve banyo penceresi olsun", "yatak odası 1"),
    ("1 olsun, yatak odası 1 penceresi 120x120 olsun ve mutfak salon olsun", "yatak odası 1"),
    ("1 olsun, yatak odası 1 ve salon penceresi 120x120 olsun", "yatak odası 1"),
    ("1 olsun, yatak odaları 120x120 olsun", "yatak odası 1"),
    ("1 olsun, odaların hepsi 120x120 olsun", "yatak odası 1"),
    ("1 olsun, mutfak penceresi 120x120 olsun", "yatak odası 1"),            # not başka odanın
])
def test_hakem5_zaten_notu_odayla_kiyaslanir(tmp_path, metin, mahal):
    """Y4: "zaten" notu cümleyi ancak cümlenin her sözü notun ölçüsü, pencere sözü, dolgu ya da notun odası ise açıklar: öteki oda, "bir
    oda daha", veranda, çoğul ve "hepsi" sözü onay kaydettirmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, pencereler=[pen(mahal, "120x120")])
    assert K.PLAN_ONAYI not in k.gerekce and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", ["1 olsun, yatak odası 1 penceresi 120x120 olsun", "1 olsun, yatak odasının penceresi 120x120 olsun abi"])
def test_hakem5_zaten_notu_kendi_odasiyla_onaydir(tmp_path, metin):
    """Y4: notun odasıyla (ekli de) yazılmış zaten olan pencere onayı engellemez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, pencereler=[pen("yatak odası 1", "120x120")])
    _secildi(s, k, "PA06")
    assert "YATAK ODASI 1 penceresi zaten 120x120" in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin, alan, degisen", [
    ("1 olsun ama prefabrik olmasın çelik olsun", {"yapi_turu": "celik"}, ("yapi_turu", "celik")),
    ("prefabrik istemiyoruz çelik olsun", {}, ("yapi_turu", "celik")),
    ("1 olsun, tek katlı olmasın 2 katlı olsun", {}, ("kat_sayisi", 2)),
    ("1 olsun, üstüne 1 kat daha", {}, ("kat_sayisi", 2)),
])
def test_hakem5_olumsuz_soz_sonrasi_talep_degisikligi(tmp_path, metin, alan, degisen):
    """O1: olumsuz söz yalnız kendi yapı ya da kat sözünü olumsuzlar ("prefabrik olmasın çelik olsun" çeliktir); "1 kat daha" kat ekler."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert k.mesaj.startswith("Talebiniz değişti; bu değişiklik r01 onayınızı geçersiz kıldı."), k.mesaj
    assert s.k.d["taslak"][degisen[0]] == degisen[1] and not s.k.d.get("onaylanan"), s.k.d["taslak"]


@pytest.mark.parametrize("metin", ["1 olsun, başka değişiklik yok", "1 olsun, başka yok", "1 olsun başka değişiklik istemiyoruz",
                                   "1 olsun, ayrıca teşekkürler", "1 olsun, son halini onaylıyoruz", "1 olsun, başka çatı istemiyoruz"])
def test_hakem5_baska_degisiklik_yok_istek_degil(tmp_path, metin):
    """O2: "başka değişiklik yok" ve "ayrıca teşekkürler" istek değildir: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin), "PA06")


def test_hakem5_baska_cati_ile_degisiklik_yok_plan_ayni(tmp_path):
    """O2: "K olsun, başka değişiklik yok" r02'yi kırma çatıyla çizer; bayiye "uygulayamadım" yazılmaz."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("K olsun, başka değişiklik yok")
    _secildi(s, k, "PA06K")
    assert "Plan aynı." in k.mesaj and "uygulayamadım" not in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin, alan", [
    ("1 olsun, 15 metrekarelik bir veranda ekleyin", {"veranda": {"istiyor": True, "alan_m2": 15}}),
    ("1 olsun, 15 m2 kadar veranda olsun", {"veranda": {"istiyor": True, "alan_m2": 15}}),
    ("1 olsun, 15 m2 büyüklüğünde veranda olsun", {"veranda": {"istiyor": True, "alan_m2": 15}}),
    ("1 olsun, 15 m2 de veranda olsun", {}),
    ("1 olsun, 12 m2 kapalı teras", {}),
    ("1 olsun, yanına 3x4 kulübe yapalım", {}),
    ("1 olsun, 4x5 sera olsun", {}),
])
def test_hakem5_veranda_ve_ek_yapi_olcusu_evin_degil(tmp_path, metin, alan):
    """O3: m²'den sonraki üç sözcükteki veranda ya da teras, evin yanındaki sera ve kulübe evin alanı ya da dış ölçüsü değildir."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **alan)
    assert "Talebiniz değişti" not in k.mesaj and not s.k.d.get("onaylanan"), k.mesaj
    assert s.k.d["taslak"]["alan_m2"] == 85 and not s.k.d["taslak"].get("dis_olcu"), s.k.d["taslak"]


def test_hakem5_ev_m2_si_yuklemde_durur(tmp_path):
    """O3: "95 m2 olsun, veranda kalsın" evin alanıdır (yüklemden sonraki veranda sözü m²'yi verandaya bağlamaz)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("95 m2 olsun, veranda kalsın", alan_m2=95)
    assert k.mesaj.startswith("Talebiniz değişti"), k.mesaj


@pytest.mark.parametrize("metin, kod", [("K ile devam edelim", "PA06K"), ("K'yı alın", "PA06K"), ("K uygundur", "PA06K"),
                                        ("K'da kalalım", "PA06K"), ("2 ile devam edelim", "PA06K"), ("2 yi alın", "PA06K"),
                                        ("ikinciyle devam", "PA06K"), ("1 ile devam edelim", "PA06"),
                                        ("kendi çatısıyla devam edelim", "PA06")])
def test_hakem5_devam_ve_alma_sozu_secimdir(tmp_path, metin, kod):
    """D1: devam, alma ve kalma sözüyle yazılan etiket, numara ve "kendi çatısı" seçimdir."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin), kod)


def test_hakem5_ad_degistirme_baska_musteri_degil(tmp_path):
    """Müşterinin adını değiştirme sözü ("adını … olarak değiştirin") başka müşterinin talebi değildir: plan adla r02 olur."""
    s = _ayse_seti(tmp_path)
    k = s.yaz("müşterinin adını Zeynep Deneme olarak değiştirin", niyet="diger", musteri={"ad": "Zeynep Deneme"})
    assert k.eylem == "is_emri" and k.revizyon == 2 and s.k.d["taslak"]["musteri"]["ad"] == "Zeynep Deneme", k.mesaj
    assert s.k.d["taslak"]["ozel_istekler"] == ["mutfak dolapları beyaz olsun"]


# ── İE-42 · geometri hakemi altıncı tur (15 Kasım 2026 gece) ──────────────────────────────────────────────────────────────────────────

_Y2_120x180 = dict(pencereler=[pen("yatak odası 2", "120x180")])


@pytest.mark.parametrize("metin, kod", [
    ("K olsun ama yatak odası 2 penceresi 120x180 olsun", "PA06K"), ("2 olsun yatak odası 2 penceresi 120x180 olsun", "PA06K"),
    ("K olsun yatak odası 2 penceresi 120x180", "PA06K"), ("3 olsun ama yatak odası 2 penceresi 120x180 olsun", "PA06C"),
    ("2 olsun kanka, yatak odası 2 penceresi 120x180 olsun", "PA06K"), ("PA06K yatak odası 2 penceresi 120x180", "PA06K"),
    ("ikinci çatı olsun bir de yatak odası 2 penceresini 120x180 yapalım", "PA06K"),
    ("PA-06-K olsun yatak odası 2 penceresi de 120x180 olsun", "PA06K")])
def test_hakem6_virgulsuz_secim_ve_istek(tmp_path, metin, kod):
    """Y1: seçim cümlesi istek cümlesine virgülsüz bağlanınca da (yüklemden sonra ayrılır) çatı seçilir, istek aynı revizyonda uygulanır:
    virgüllü yazımla aynı. Önce set kapanıyor, r02 evin kendi çatısıyla çiziliyor, çatı sessizce düşüyordu."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **_Y2_120x180)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert k.mesaj.startswith("Çatı: ") and "YATAK ODASI 2 penceresi 120x180" in k.mesaj and "geçersiz kıldı" in k.mesaj, k.mesaj
    k = _onayla(s)                                                    # çatı seçildi: r02'nin onayı kaydedilir, çatı yeniden sorulmaz
    assert k.gerekce == K.PLAN_ONAYI and s.k.d["asama"] == "onaylandi", k.mesaj


@pytest.mark.parametrize("metin", ["çatı 2 yatak odası 2 penceresi 120x180", "2 numaralı çatıyla yatak odası 2 penceresi 120x180 olsun",
                                   "yatak odası 2 penceresi 120x180 K olsun", "kırma çatı olsun ve yatak odası 2 penceresi 120x180 olsun"])
def test_hakem6_istek_cumlesinde_cati_atfi_sorulur(tmp_path, metin):
    """Y1: istek cümlesindeki çatı atfı (çatı sözüne bitişik numara ya da etiket, tek başına etiket harfi, seçenekleri ayıran ad) seçim
    okunmadıysa sorulur; öteki isteğin uygulanmadığı da yazılır (çatı da istek de sessizce düşmez)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **_Y2_120x180)
    _soruldu(s, k)
    assert "Mesajınızdaki öteki isteği uygulamadım" in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin, al", [
    ("2. yatak odası penceresi 120x180 olsun", _Y2_120x180), ("2. yatak odasının penceresi 120x180 olsun", _Y2_120x180),
    ("2. odanın penceresi 120x180 olsun", _Y2_120x180),
    ("1. yatak odası penceresi 120x180 olsun", dict(pencereler=[pen("yatak odası 1", "120x180")])),
    ("3. olarak banyo penceresi 80x120 olsun", dict(pencereler=[pen("banyo", "80x120")]))])
def test_hakem6_oda_sira_sayisi_cati_numarasi_degil(tmp_path, metin, al):
    """Y2: oda ya da sıra sözünden önceki sıra sayısı ("2. yatak odası") çatı numarası değildir. Önce "2." ayrı cümle sayılıyor, bayinin
    seçmediği çatı çizilip onaylanıyordu. Tur 7 (Y1, Y2): "N." numaralı listenin maddesi de olabilir ("1. yatak odası …\n2. mutfak …");
    tur 6'nın birleştirmesi listede yanlış çatı çizdiriyordu. Tek başına "N." ve ardından istek: çatı sorulur, öteki isteğin uygulanmadığı
    yazılır (çalışma kuralı 15: iki okuma varsa biri sessizce seçilmez)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **al)
    _soruldu(s, k)
    assert "Mesajınızdaki öteki isteği uygulamadım" in k.mesaj and not s.k.d.get("cati_secilen"), k.mesaj


def test_hakem6_secimle_gelen_oda_sira_sayisi(tmp_path):
    """Y2: "2 olsun, 1. yatak odası penceresi 120x180": çatı 2, pencere birinci yatak odasının. Tur 7: mesajda ayrı seçim cümlesi varken
    "N." maddenin ya da odanın sıra sayısıdır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("2 olsun, 1. yatak odası penceresi 120x180", pencereler=[pen("yatak odası 1", "120x180")])
    assert k.eylem == "is_emri" and k.is_emri["talep"]["kaynak"] == "PA06K" and "YATAK ODASI 1 penceresi 120x180" in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin, kod", [("Pa-06K olsun", "PA06K"), ("PA-06K", "PA06K"), ("PA06-K", "PA06K"), ("pa 06k", "PA06K"),
                                        ("pa06 k", "PA06K"), ("PA-06C", "PA06C"), ("pa06-c", "PA06C")])
def test_hakem6_kod_yazimi(tmp_path, metin, kod):
    """O1: setin çatı kodu tire ya da boşlukla yazılınca da seçimdir (gösterimine çevrilir). Önce set kapanıyor, "Planınız değişmedi;
    isteğinizi plana uygulayamadım" gidiyordu."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin), kod)


@pytest.mark.parametrize("metin", ["fark etmez", "farketmez siz seçin", "en ucuzu olsun", "standart olsun", "değiştirmeyin",
                                   "ikisi de olur", "müşteriye soralım sonra döneriz", "tamam bakıp dönüş yapacağız",
                                   "1 olsun, müşteriye soralım"])
def test_hakem6_devir_ve_erteleme_sozu_sorulur(tmp_path, metin):
    """O2: seçimi bize bırakan ve erteleyen söz istek değildir: "Hangi çatı olsun?" (set açık). Erteleyen söz seçimle gelse de onay
    kaydedilmez. Önce set kapanıyor, "isteğinizi plana uygulayamadım" gidiyordu."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    _soruldu(s, k)
    assert "öteki isteği" not in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin, kod", [("2 olsun eline sağlık", "PA06K"), ("2 olsun aga", "PA06K"), ("2 olsun saolasın", "PA06K"),
                                        ("2 olsn", "PA06K"), ("2 olcak", "PA06K"), ("ilk çatı kalsın", "PA06")])
def test_hakem6_whatsapp_yazimi_secimdir(tmp_path, metin, kod):
    """O2: hitap, teşekkür ve yüklemin WhatsApp yazımı seçimi bozmaz."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin, niyet="diger"), kod)


def test_hakem6_revizyon_sinirinda_cati_ve_istek(tmp_path):
    """D3: revizyon hakkı dolmuş planda çatıyla gelen öteki istek sınıra takılır (yalnız çatı seçimi takılmaz); çatı seçimi kaydedilmez."""
    s, _ = _plan(tmp_path)
    for i, olcu in enumerate(["120x180", "120x120", "120x180", "120x120"][:K.MAX_REVIZYON]):
        k = s.yaz(f"yatak odası 2 penceresi {olcu} olsun", pencereler=[pen("yatak odası 2", olcu)])
        assert k.eylem == "is_emri" and k.revizyon == i + 2, k.mesaj
    rev = s.plan["revizyon"]
    assert _onayla(s).eylem == "secenek"
    k = s.yaz("2 olsun, yatak odası 1 penceresi 120x180 olsun", pencereler=[pen("yatak odası 1", "120x180")])
    assert k.eylem == "yonlendir" and "revizyon hakkı doldu" in k.mesaj and s.plan["revizyon"] == rev, k.mesaj
    assert not s.k.d.get("onaylanan")


# ── İE-42 · geometri hakemi yedinci tur (15 Kasım 2026 gece) ──────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("metin", [
    "1. yatak odası penceresi 120x180 olsun\n2. mutfak penceresi 120x120 olsun",
    "1. mutfak penceresi 120x120 olsun\n2. yatak odası penceresi 120x180 olsun",
    "1. yatak odası 2 penceresi 120x180\n2. mutfak tezgahı beyaz", "1. mutfak tezgahı beyaz\n2. yatak odası 2 penceresi 120x180",
    "1. yatak odası 2 penceresi 120x180 olsun\n2. salon kapısı ahşap olsun\n3. banyo fayansı beyaz",
    "2. Yatak odası 1 penceresi 120x180 olsun"])
def test_hakem7_numarali_liste_sorulur(tmp_path, metin):
    """Y1, Y2: numaralı listenin "N." maddesi çatı numarası mı belli değil (mesajda ayrı seçim cümlesi yok): çatı sorulur, öteki isteğin
    uygulanmadığı yazılır. Tur 6'nın birleştirmesiyle bayinin seçmediği çatı r02'de çiziliyor, Onayla'da kaydediliyordu."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **_Y2_120x180)
    _soruldu(s, k)
    assert "Mesajınızdaki öteki isteği uygulamadım" in k.mesaj and not s.k.d.get("cati_secilen"), k.mesaj
    assert _onayla(s).eylem == "sor" and not s.k.d.get("onaylanan")   # Onayla da çatıyı sorar; onay kaydedilmez


@pytest.mark.parametrize("metin, al, kod", [
    ("Çatı 2. Kapılar ahşap olsun", dict(ozel_istekler=["kapılar ahşap"]), "PA06K"),
    ("Seçim 2. Pencereler aynı kalsın", {}, "PA06K"),
    ("Çatı 3. Banyo penceresi 80x120 olsun", dict(pencereler=[pen("banyo", "80x120")]), "PA06C"),
    ("2 olsun. 2. yatak odası penceresi 120x180 olsun", _Y2_120x180, "PA06K"),
    ("Çatı 2 olsun. 2. yatak odasının penceresi 120x180", _Y2_120x180, "PA06K"),
    ("K olsun\n1. yatak odası 2 penceresi 120x180\n2. kapılar ahşap", dict(**_Y2_120x180, ozel_istekler=["kapılar ahşap"]), "PA06K")])
def test_hakem7_secim_cumlesi_ve_numarali_madde(tmp_path, metin, al, kod):
    """Y2: çatı sözüne bitişik "Çatı 2." seçimdir, ardından gelen cümle istektir (tur 6'daki gibi). Mesajda ayrı seçim cümlesi varken
    tek başına "N." maddenin ya da odanın sıra sayısıdır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod and k.mesaj.startswith("Çatı: "), k.mesaj
    assert s.k.d.get("cati_secilen") == kod


@pytest.mark.parametrize("metin, al", [
    ("3 olsun yatak odası sayısı", dict(oda_programi="3+1")), ("3 olsun oda", dict(oda_programi="3+1")), ("2 olsun banyo", {}),
    ("2 olsun banyo sayısı", {}), ("2 olsun wc", {}), ("2 olacak banyo", {}), ("2 kalsın banyo", {}),
    ("2 olsun pencere sayısı salonda", {}), ("3 olsun yalnız cumba yatak odasının üstünde olsun", {})])
def test_hakem7_devrik_sayi_cumlesi_sorulur(tmp_path, metin, al):
    """Y3: "2 olsun banyo" çatı numarası da oda ya da banyo sayısı da okunur; çatı adlı koşul ("yalnız cumba yatak odasının üstünde")
    seçimi koşula bağlar: bölünmez, sorulur. Tur 6'nın bölmesiyle bayinin seçmediği çatı çiziliyordu."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **al)
    _soruldu(s, k)
    assert not s.k.d.get("cati_secilen"), k.mesaj


@pytest.mark.parametrize("metin, kod", [
    ("yatak odası 2 penceresi 120x180 olsun 2 olsun", "PA06K"), ("yatak odası 2 penceresi 120x180 olsun ikinci çatı olsun", "PA06K"),
    ("yatak odası 2 penceresi 120x180 olsun çatı da 2 olsun", "PA06K"),
    ("yatak odası 2 penceresi 120x180 olsun çatıyı da 2 yapalım", "PA06K"),
    ("yatak odası 2 penceresi 120x180 olsun çatı olarak 2 olsun", "PA06K"),
    ("yatak odası 2 penceresi 120x180 olsun 2 numara olsun", "PA06K"),
    ("yatak odası 2 penceresi 120x180 olsun çatı üçüncü olsun", "PA06C")])
def test_hakem7_istekten_sonra_virgulsuz_secim(tmp_path, metin, kod):
    """Y4: istek önce, seçim sonra ve virgülsüz gelince de çatı seçilir, istek aynı revizyonda uygulanır (virgüllü yazımla aynı). Önce
    set kapanıyor, r02 evin kendi çatısıyla çiziliyor, çatı sessizce düşüyordu."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **_Y2_120x180)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert k.mesaj.startswith("Çatı: ") and "YATAK ODASI 2 penceresi 120x180" in k.mesaj and "geçersiz kıldı" in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin", ["yatak odası 2 penceresi 120x180 olsun çatı ise 2",
                                   "yatak odası 2 penceresi 120x180 olsun çatı tercihimiz 2"])
def test_hakem7_istekten_sonra_okunamayan_secim_sorulur(tmp_path, metin):
    """Y4: istekten sonra gelen ve okunamayan çatı sözü sessizce düşmez: sorulur."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **_Y2_120x180)
    _soruldu(s, k)


@pytest.mark.parametrize("metin", ["1 olsun, daha ucuz olsun", "1 olsun, ikisi de olsun", "1 olsun, ikisi de olur", "en ucuzu olsun",
                                   "Plan aynı kalsın", "plan aynı kalsın teşekkürler", "plan olduğu gibi kalsın"])
def test_hakem7_ucuz_ikisi_ve_plan_ayni_sorulur(tmp_path, metin):
    """O1: ucuzu, pahalıyı ya da ikisini anan söz seçimle çelişir; onay kaydedilmez, sorulur (önce "1 olsun, daha ucuz olsun" r01'i
    onaylıyordu). O2: "plan aynı kalsın" iki türlü okunur ("değişiklik yok" ya da "evin çatısı"): sorulur."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    _soruldu(s, k)


@pytest.mark.parametrize("metin, kod", [("2. sıradaki olsun", "PA06K"), ("2. sıradaki çatı olsun", "PA06K"), ("3. sıradaki çatı", "PA06C"),
                                        ("1. sıradaki kalsın", "PA06"), ("2 olsun, montaj tarihini haber veririz", "PA06K"),
                                        ("evin kendi çatısı olsun", "PA06")])
def test_hakem7_sira_ve_haber_sozu_secimdir(tmp_path, metin, kod):
    """D1: "2. sıradaki olsun" seçimdir (tur 6'nın birleştirmesi soruya çeviriyordu). D2: "haber veririz" tek başına erteleme değildir."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin, niyet="diger"), kod)


# ── İE-42 · geometri hakemi sekizinci tur (15 Kasım 2026 gece) ────────────────────────────────────────────────────────────────────────
_Y12_120x180 = dict(pencereler=[pen("yatak odası 1", "120x180"), pen("yatak odası 2", "120x180")])
_LISTE = "1. yatak odası penceresi 120x180 olsun\n2. mutfak penceresi 120x120 olsun"
_LISTE_AL = dict(pencereler=[pen("yatak odası 1", "120x180"), pen("mutfak", "120x120")])


def _set_kapali_r02(s: Sohbet, k):
    """Çatı seçimi yok, istek var: set kapanır, r02 evin kendi çatısıyla (PA06) çizilir, r01 onayı geçersiz kalır, çatı kaydedilmez."""
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06", k.mesaj
    assert s.k.d["secenek_seti"]["durum"] == "eskidi" and not s.k.d.get("cati_secilen") and not s.k.d.get("onaylanan"), k.mesaj
    assert "geçersiz kıldı" in k.mesaj and not k.mesaj.startswith("Çatı: "), k.mesaj
    k = _onayla(s)                                       # çatı kaybolmaz: r02'nin onayında çatı yeniden sorulur
    assert k.eylem == "secenek" and k.mesaj.startswith("Planınız onaylandı (r02). Şimdi çatıyı seçin."), k.mesaj


@pytest.mark.parametrize("metin", [
    "yatak odası 1 penceresi 120x180 olsun 2 de", "yatak odası 1 penceresi 120x180 olsun, 2 de",
    "yatak odası 1'in penceresi 120x180 olsun 2'nin de", "yatak odası 1 penceresi 120x180 olsun ikinciye de",
    "yatak odası 1 penceresi 120x180 olsun 2 de olsun", "yatak odası 1 penceresi 120x180 olsun sonuncuya da",
    "yatak odası 1 penceresi 120x180 olsun 2 nolu da", "yatak odası 2 penceresi 120x180 olsun 1 de"])
def test_hakem8_eksiltili_devam_cati_secimi_degil(tmp_path, metin):
    """Y1: istekten sonra gelen eksiltili devam ("… olsun 2 de", "ikinciye de", "2'nin de") isteğin devamıdır: çatı seçmez. Tur 7'de
    bölme "2 de"yi seçim sanıyor, bayinin seçmediği PA-06-K'yi çiziyordu; Onayla onu onaylıyordu."""
    s, _ = _cati_seti(tmp_path)
    _set_kapali_r02(s, s.yaz(metin, **_Y12_120x180))


@pytest.mark.parametrize("metin", ["1 olsun, 2 de olabilir", "2 de olur", "1 olsun 2 de olur"])
def test_hakem8_eksiltili_secim_kararsizdir(tmp_path, metin):
    """Y1: istekten sonra gelmeyen eksiltili numara ("1 olsun, 2 de olabilir") seçimle çelişir ya da karar değildir: sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin, al", [
    (_LISTE + "\nSon olarak teşekkürler", _LISTE_AL), (_LISTE + "\nSon olarak, teşekkürler", _LISTE_AL),
    (_LISTE + "\nikinci olarak teşekkürler", _LISTE_AL), ("Son haliyle onaylıyoruz", dict(niyet="onay")),
    ("Son haliyle kalsın", {}), ("Son hali güzel", {}), ("son hali uygun", {})])
def test_hakem8_sira_sozu_cati_numarasi_degil(tmp_path, metin, al):
    """Y2, Y3: "son olarak", "son haliyle", "ikinci olarak" sıra sözü değil (sonuncu çatı değil): numaralı listenin kapanışı çatıyı
    seçmez, sorulur. Tur 7'de "Son olarak teşekkürler" PA-06-C'yi çizdiriyor, "Son haliyle onaylıyoruz" PA-06-C r02 açıyordu."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **al)
    _soruldu(s, k)
    assert not s.k.d.get("cati_secilen"), k.mesaj


@pytest.mark.parametrize("metin", ["Son olarak, yatak odası 2 penceresi 120x180 olsun", "İlk olarak, yatak odası 2 penceresi 120x180 olsun",
                                   "Son olarak yatak odası 2 penceresi 120x180 olsun"])
def test_hakem8_son_olarak_istek_cati_secmez(tmp_path, metin):
    """Y2: "Son olarak, …" isteği çatı seçmez (tur 7'de PA-06-C çiziliyordu)."""
    s, _ = _cati_seti(tmp_path)
    _set_kapali_r02(s, s.yaz(metin, **_Y2_120x180))


@pytest.mark.parametrize("metin", ["Şimdilik 1, haber veririz", "1 olsun, haber vereceğiz", "1 olsun ama haber vereceğiz",
                                   "1 olsun, kesinleşince haber vereceğiz", "1 olsun, müşteri karar verince haber vereceğiz",
                                   "Müşteri karar verince haber vereceğiz", "2 olsun, haber vereceğiz"])
def test_hakem8_haber_sozu_ertelemedir(tmp_path, metin):
    """O3: konusu olmayan "haber veririz" kararı erteler: onay kaydedilmez, sorulur. "Montaj tarihini haber veririz" seçimdir (tur 7 D2)."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin, al", [("2 olsun banyo 2 tane", {}), ("2 olsun pencere 2 tane", {}),
                                       ("3 olsun yatak odası 3 tane", dict(oda_programi="3+1")),
                                       ("2 olsun yatak odası 2 tane", dict(oda_programi="2+1"))])
def test_hakem8_devrik_sayi_ve_adet_sorulur(tmp_path, metin, al):
    """Y4: "2 olsun banyo 2 tane" çatı numarası da banyo sayısı da okunur: sorulur; istek sessizce düşmez (tur 7'de PA-06-K çiziliyor,
    "2 olsun pencere 2 tane" BK-29 süzgecinde isteği düşürüyordu)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **al)
    _soruldu(s, k)
    assert "Mesajınızdaki öteki isteği uygulamadım" in k.mesaj, k.mesaj


@pytest.mark.parametrize("metin", ["1 olsun, hangisi ucuzsa", "1 olsun, hangisi uygunsa", "1 olsun, hangisi daha ucuzsa o",
                                   "hangisi ucuzsa o olsun", "2 olsun, ikisinden biri", "2 olsun, ikisinin fiyatını da gönderin"])
def test_hakem8_secimi_bize_birakan_soz_sorulur(tmp_path, metin):
    """O4: "hangisi ucuzsa", "ikisinden biri", "ikisinin fiyatını da gönderin" seçimi bize bırakır ya da karar verilmedi: sorulur
    (tur 7'de "1 olsun, hangisi ucuzsa" r01'i onaylıyor, "2 olsun, ikisinin fiyatını da gönderin" PA-06-K çiziyordu)."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin, kod", [("K'da kalalım", "PA06K"), ("Plan aynı kalsın çatı K olsun", "PA06K"),
                                        ("çatı K olsun plan aynı kalsın", "PA06K"), ("plan aynı kalsın 1 olsun", "PA06")])
def test_hakem8_secim_okunur(tmp_path, metin, kod):
    """D1: plan sözü seçim cümlesine virgülsüz bağlansa da çatı seçilir ("Plan aynı kalsın, çatı K olsun" ile aynı); "K'da" eki eksiltili
    "da" değildir."""
    s, _ = _cati_seti(tmp_path)
    _secildi(s, s.yaz(metin, niyet="diger"), kod)


# ── İE-42 · geometri hakemi dokuzuncu tur (15 Kasım 2026 sabaha karşı) ───────────────────────────────────────────────────────────────
_ISTEK_Y2 = "yatak odası 2 penceresi 120x180 olsun, "


@pytest.mark.parametrize("ek", ["çatı 2 de olsun", "çatısı 2 de olsun", "çatı olarak 2 de olur", "çatı 3 de olabilir",
                                "çatı tercihimiz 2 de", "K de olsun", "K da olabilir", "C de olsun", "PA-06-K de olsun", "sonuncu da olur",
                                "çatı K de olsun"])
def test_hakem9_istekten_sonra_eksiltili_cati_sozu_sorulur(tmp_path, ek):
    """Y-1, O-2: istekten sonra gelen eksiltili çatı sözü ("…, çatı 2 de olsun", "…, K da olabilir") çatıya atıftır; seçim mi "o da olur"
    mu belli değil: sorulur, istek uygulanmaz. Tur 8'de rakamlı biçimde çatı sessizce düşüyor, harfli biçimde K seçiliyordu."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(_ISTEK_Y2 + ek, **_Y2_120x180)
    _soruldu(s, k)
    assert "Mesajınızdaki öteki isteği uygulamadım" in k.mesaj and not s.k.d.get("cati_secilen"), k.mesaj


@pytest.mark.parametrize("metin, al", [
    ("Peki 2 olsun banyo 2 tane", {}), ("Ok 2 olsun banyo 2 tane", {}), ("Şimdilik 2 olsun banyo 2 tane", {}),
    ("Bence 2 olsun banyo 2 tane", {}), ("Müşteri 2 olsun dedi banyo 2 tane", {}), ("plan aynı kalsın 2 olsun banyo 2 tane", {}),
    ("2 numara olsun banyo 2 tane", {}), ("Peki 3 olsun yatak odası 3 tane", dict(oda_programi="3+1")), ("Biz de 2 diyoruz", {}),
    ("Müşteri de 2 diyor", {}), ("plan aynı kalsın müşteri 2 diyor", {})])
def test_hakem9_onekli_devrik_sayi_sorulur(tmp_path, metin, al):
    """Y-2: devrik sayı cümlesinin önünde söz olsa da ("Peki 2 olsun banyo 2 tane") ya da sayıdan sonra seçim fiili gelse de ("Biz de 2
    diyoruz") çatı numarası mı oda sayısı mı belli değil: sorulur. Tur 8'de set kapanıyor, çatı sessizce düşüyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, **al))


@pytest.mark.parametrize("metin", ["2 olsun, montaj tarihi ve çatıyı haber veririz", "2 olsun, montaj tarihini ve çatı kararını bildiririz",
                                   "2 olsun, kesin çatıyı ve teslim tarihini haber veririz", "2 olsun, fiyatına göre haber veririz",
                                   "2 olsun, fiyatı gelince haber veririz", "1 olsun, fiyatı öğrenince karar vereceğiz",
                                   "Müşteri karar verecek", "1 olsun, müşteri fiyatı görünce karar verir"])
def test_hakem9_cati_ya_da_kosula_bagli_haber_ertelemedir(tmp_path, metin):
    """Y-3: haberin konusu çatıysa ya da haber bir koşula bağlıysa ("fiyatına göre", "fiyatı gelince") karar ertelenir: sorulur. Tur 8'de
    PA-06-K çiziliyor, Onayla onu kaydediyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", ["1 olsun, müşteri onaylarsa", "1 olsun, uygunsa", "1 olsun, olursa", "Evin kendi çatısı olsun, müşteri onaylarsa",
                                   "1 olsun müşteri isterse", "1 olsun, müşteri tamam derse", "1 olsun, sorun yoksa",
                                   "1 olsun, müşteri beğenirse onaylarız"])
def test_hakem9_kosullu_soz_onay_degildir(tmp_path, metin):
    """Y-4: koşullu söz ("müşteri onaylarsa", "uygunsa") onay değildir: onay kaydedilmez, sorulur (tur 8'de r01 onaylanıyordu)."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", ["yatak odalarının ikisinin de penceresi 120x180 olsun", "ikisi de 120x180 olsun",
                                   "yatak odası penceresi ikisi de 120x180 olsun"])
def test_hakem9_istekte_ikisi_pencerelerdir(tmp_path, metin):
    """O-1: ölçülü ya da odalı istekte "ikisi" pencerelerdir: kararsızlık değil; set kapanır, r02 evin çatısıyla (tur 8'de soruluyordu)."""
    s, _ = _cati_seti(tmp_path)
    _set_kapali_r02(s, s.yaz(metin, **_Y12_120x180))


@pytest.mark.parametrize("metin, kod", [("2 olsun, yatak odalarının ikisinin de penceresi 120x180 olsun", "PA06K"),
                                        ("plan olduğu gibi kalsın 2 olsun", "PA06K"), ("2 olsun, bize bildirin", "PA06K"),
                                        ("2 olsun, montaj tarihini haber veririz", "PA06K")])
def test_hakem9_secim_okunur(tmp_path, metin, kod):
    """O-1, D-1: seçimle gelen pencere isteğindeki "ikisi", planı anan "olduğu gibi" ve emir kipindeki "bildirin" seçimi bozmaz."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **(_Y12_120x180 if "pencere" in metin else dict(niyet="diger")))
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert s.k.d.get("cati_secilen") == kod


# ── İE-42 · geometri hakemi onuncu tur (15 Kasım 2026 sabaha karşı) ──────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", ["1 olsun, müşteri onaylayınca", "1 olsun, müşteri onaylayınca teklif gönderin", "2 olsun, müşteri onaylayınca",
                                   "1 olsun, müşteri daha onaylamadı", "1 olsun, müşteri onaylamadı daha", "1 olsun, müşteri onaylayacak",
                                   "K olsun, müşteri onaylayacak", "1 olsun, müşteri onayladıktan sonra", "1 olsun, müşteri onayından sonra",
                                   "Evin kendi çatısı olsun, müşteri onayından sonra", "2 olsun, müşteri onayından sonra",
                                   "1 olsun, müşteri onayını bekliyoruz", "Evin kendi çatısı olsun, müşteri onayını bekliyoruz",
                                   "1 olsun, müşteriye gönderip onay alalım"])
def test_hakem10_ertelenen_onay_sozu_onay_degildir(tmp_path, metin):
    """Y-1: onay kökü taşıyan ertelenen ya da olumsuz söz ("müşteri onaylayınca", "onayından sonra", "daha onaylamadı", "onaylayacak",
    "onayını bekliyoruz") onay değildir: sorulur. Tur 9'da onay sözü okunmadan silindiği için r01 onaylanıyor ya da çatı çiziliyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", ["2'yi seçtik banyo 2 tane", "2'yi seçtik banyo 2 tane olsun", "Müşteri 2'yi seçti banyo 2 tane",
                                   "2 numarayı seçtik banyo 2 tane", "Müşteri 2'yi istiyor banyo 2 tane", "Çatıya siz karar verin",
                                   "Siz karar verin", "Çatıyı siz bildirin", "Fiyatları haber verin, ona göre çatıyı seçeriz",
                                   "2 olsun, ikisinin fiyatını da 3 gün içinde gönderin", "2 olsun, ikisinin de 3D görselini gönderin"])
def test_hakem10_secim_sozu_ve_birakma_sorulur(tmp_path, metin):
    """Y-2, O-3, O-4: "2'yi seçtik" (ekli sayı) istekle de çatıya atıftır; çatıyı bize bırakan söz ve "ikisinin fiyatı" (ölçü olmadan
    rakamla da) sorulur. Tur 9'da set kapanıyor ya da PA-06-K çiziliyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin, kod", [
    ("2 olsun, müşteri Bursa'da", "PA06K"), ("2 olsun, montaj adresi Bursa", "PA06K"), ("K olsun, giriş kapısı terse açılsın", "PA06K"),
    ("2 olsun, sorun varsa arayın", "PA06K"), ("K olsun, veranda ön cephe boyunca olsun", "PA06K"), ("Çatıya gelince, K olsun", "PA06K"),
    ("2 olsun, olabildiğince çabuk gönderin", "PA06K"), ("2 olsun, mümkün olduğunca erken gönderin", "PA06K"),
    ("K olsun, yönetmelik gereğince yapın", "PA06K"), ("2 olsun, kalınca sac kullanın", "PA06K"),
    ("2 olsun, montaj tarihini kesinleşince bildiririz", "PA06K"), ("2 olsun, kesin montaj tarihini bildiririz", "PA06K"),
    ("çatı 2 olsun, pencere 1 olsun", "PA06K"), ("K olsun, kapı 3 olsun", "PA06K"), ("2 olsun, hazır olunca haber verin", "PA06K")])
def test_hakem10_acik_secim_soruya_donmez(tmp_path, metin, kod):
    """O-1, O-2, D-1: koşul ya da zaman bildirmeyen söz ("Bursa", "terse", "boyunca", "olabildiğince", "çatıya gelince"), başka konudaki
    "varsa", montaj tarihinin haberi ve istekteki adet ("pencere 1 olsun") açık seçimi soruya çevirmez (tur 10 kodunda soruluyordu)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert s.k.d.get("cati_secilen") == kod


# ── İE-42 · geometri hakemi on birinci tur (15 Kasım 2026 sabaha karşı) ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "2 olsun, müşteri kabul edince", "PA-06-K olsun, müşteri kabul edince", "K olsun, müşteri evet deyince", "3 olsun, kapora yatınca",
    "3 olsun, müşteri tamam deyince", "2 olsun, müşteri imzalayınca", "2 olsun, kredi çıkınca", "2 olsun, banka onayı çıkınca",
    "K olsun, ödeme yapılınca", "2 olsun, avans yatırılınca", "2 olsun, stok varsa", "2 olsun, müşterinin itirazı varsa değiştiririz",
    "2 olsun, fiyat farkı varsa değiştiririz", "2 olsun, müşteri kabul ettikten sonra", "2 olsun, müşteri kabul ettiğinde",
    "2 olsun, müşteri kabul etmeden önce", "2 olsun, müşteri kabul ettiği takdirde", "2 olsun, müşteri kabul etmişse",
    "2 olsun, fiyat makulse", "2 olsun, fiyat düşükse", "PA-06-K mı olsun, müşteri Ayşe Kaya", "2 mi olsun, müşteri Ayşe Kaya",
    "Tamam katalogdaki 3 olsun banyo 2 tane", "katalogtaki 2 numara olsun banyo 2 tane"])
def test_hakem11_kosullu_zamanli_ve_soru_bicimli_secim_sorulur(tmp_path, metin):
    """Y-1, Y-2, Y-3, O-3: zamana ("müşteri kabul edince", "kredi çıkınca", "kabul ettikten sonra") ya da koşula ("stok varsa", "fiyat
    makulse", "kabul etmişse") bağlı seçim, soru biçimli seçim ("PA-06-K mı olsun, müşteri Ayşe Kaya") ve "katalogdaki 3 olsun" + istek
    sorulur. Tur 10 kodunda çoğu başka çatıyı r02 çiziyordu (tek Onayla ile kaydediliyordu) ya da çatı sözü düşüyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))
    _soruldu(s, _onayla(s))                                    # Onayla da seçim değildir: soru yinelenir, onay kaydedilmez


@pytest.mark.parametrize("metin", ["1 olsun, onayımızdır", "1 olsun, onayımdır", "1 olsun, onayımızı veriyoruz", "1 olsun, onaylanmış",
                                   "1 olsun, onaylamak istiyoruz", "1 olsun, onaylayıp gönderiyoruz", "1 olsun, onaylarımızla",
                                   "1 olsun, teklifi bekliyoruz", "Evin kendi çatısı olsun, teklifi bekliyoruz", "1 olsun, teklifinizi bekleriz"])
def test_hakem11_acik_onay_soruya_donmez(tmp_path, metin):
    """O-1, O-2: onay kökünün ertelenmemiş biçimleri onaydır; "teklifi bekliyoruz" müşterinin kararını beklemek değildir (tur 10 kodunda
    soruluyordu)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("metin, kod", [
    ("2 olsun, müşterinin onayını aldık", "PA06K"), ("2 olsun, yeni çizimi bekliyorum", "PA06K"), ("2 olsun, beklemeden çizin", "PA06K"),
    ("2 olsun, ona göre fiyat verin", "PA06K"), ("2 olsun, buna göre çizin", "PA06K"), ("Çatıya gelince 2 olsun", "PA06K"),
    ("Çatı konusuna gelince 3 olsun", "PA06C"), ("2 olsun, pahalı da olsa", "PA06K"), ("2 olsun, ne olursa olsun", "PA06K")])
def test_hakem11_acik_secim_soruya_donmez(tmp_path, metin, kod):
    """O-2, D-1: "bekliyorum", "ona göre … verin", "çatıya gelince" (söylem sözü, atılır) ve ödünleme ("da olsa", "ne olursa olsun") açık
    seçimi soruya çevirmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert s.k.d.get("cati_secilen") == kod


# ── İE-42 × BK-29 tur 9 (main c0a31afb, 15 Kasım 2026): kod ve müşteri adı çatı setinde ───────────────────────────────────────────────
@pytest.mark.parametrize("metin, kod, al", [
    ("PA-06 olsun, müşteri Ayşe Kaya", "PA06", dict(niyet="diger")), ("PA-06-K olsun, müşteri Ayşe Kaya", "PA06K", dict(niyet="diger")),
    ("PA-06, müşteri Ayşe Kaya", "PA06", dict(niyet="onay")),
    ("PA-06-C olsun, müşteri Ayşe Kaya", "PA06C", dict(niyet="yeni_talep", katalog_kodu="PA06C", musteri={"ad": "Ayşe Kaya"}))])
def test_bk29_tur9_kod_ve_musteri_adi_cati_setinde(tmp_path, metin, kod, al):
    """BK-29 tur 9'un kuralı (kod + "müşteri <ad>" o modelin seçimidir, ad müşteri adıdır) çatı setinde de koşar: çatı seçilir, ad plana
    girer, aynı plan r02 çizilir ("r01 onayınızı geçersiz kıldı"). Onay sessizce kaydedilmez, ad düşmez; çatı aynı mesajda seçildiği için
    r02'nin Onayla'sı çatıyı yeniden sormaz."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert "geçersiz kıldı" in k.mesaj and not s.k.d.get("onaylanan"), k.mesaj
    assert s.k.d.get("cati_secilen") == kod and (s.k.d["taslak"].get("musteri") or {}).get("ad") == "Ayşe Kaya"
    k = _onayla(s)
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 2, k.mesaj


# ── İE-42 · geometri hakemi on ikinci tur (15 Kasım 2026 sabaha karşı) ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun, onaylayamadık", "1 olsun, onaylayamayız", "1 olsun, müşteri onaylayamadı", "1 olsun, onaylatmadık", "1 olsun, müşteri onaylatmadı",
    "1 olsun, onaylatamadık", "1 olsun, onaylatamıyoruz", "1 olsun, onaylanamaz", "1 olsun, onaylamak yok", "1 olsun, onaylamak istemiyoruz",
    "Evin kendi çatısı olsun, onaylatmadık", "1 olsun, onay yok", "1 olsun, onayımız yok", "1 olsun, onay daha yok",
    "1 olsun, müşterinin onayı yok", "1 olsun, müşteri onay vermedi", "1 olsun, onay alamadık", "1 olsun, onayı henüz gelmedi",
    "1 olsun, netleşince gönderin", "1 olsun, netleşince işleme alın", "1 olsun, sonra netleşince işleme alın",
    "Evin kendi çatısı olsun, netleşince gönderin", "2 olsun, netleşince gönderin", "3 olsun, avans gelince çizin",
    "2 olsun, kapora yatınca gönderin", "2 olsun, ödeme yapılınca çizin", "2 olsun, sözleşme imzalanınca gönderin",
    "2 olsun, kredi çıkınca gönderin", "2 olsun, stok varsa gönderin", "2 olsun, müşteri onayı varsa çizin", "2 olsun, imkan varsa çizin",
    "1 olsun, itiraz yoksa gönderin", "1 olsun, mümkünse", "PA-06-K olsun, müşteri İsterse"])
def test_hakem12_olumsuz_onay_ve_bagli_secim_sorulur(tmp_path, metin):
    """Y-1, Y-2, Y-3, O-4, O-5: onay kökünün olumsuz biçimi ("onaylayamadık", "onaylatmadık", "onaylanamaz"), onaydan sonra "yok" ya da
    olumsuz fiil ("onay yok", "onaylamak istemiyoruz", "onay vermedi"), emirle biten "netleşince" ve müşterinin ya da paranın zamanı
    ("kapora yatınca gönderin"), sorun sözü olmayan "varsa" + emir ("stok varsa gönderin") sorulur. Tur 11 kodunda çoğu onay diye
    kaydediliyordu ya da başka çatıyı r02 çiziyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))
    _soruldu(s, _onayla(s))                                    # Onayla da seçim değildir: soru yinelenir, onay kaydedilmez


@pytest.mark.parametrize("metin, kod, ad", [
    ("PA-06-K olsun, müşteri Nursen Kaya", "PA06K", "Nursen Kaya"), ("PA-06-K olsun, müşteri Ersan Yılmaz", "PA06K", "Ersan Yılmaz"),
    ("PA-06-K olsun müşteri Ersen Kaya", "PA06K", "Ersen Kaya"), ("PA-06-K olsun, müşteri Nurşen Arslan", "PA06K", "Nurşen Arslan")])
def test_hakem12_kod_ve_rsen_adli_musteri_cati_setinde(tmp_path, metin, kod, ad):
    """O-1: "-rsen/-rsan" ile biten müşteri adı ("Nursen", "Ersan") koşul eki değildir: BK-29 tur 9 kuralı çalışır, çatı seçilir, ad
    plana girer, plan r02 (tur 11 kodunda soruluyor, ad "öteki istek" diye düşüyordu)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert s.k.d.get("cati_secilen") == kod and (s.k.d["taslak"].get("musteri") or {}).get("ad") == ad, k.mesaj


@pytest.mark.parametrize("metin, kod, al", [
    ("Neyse, 2 olsun", "PA06K", {}), ("2 olsun, ev Fransa'ya gidecek", "PA06K", {}), ("2 olsun, müşteri Fransa'da", "PA06K", {}),
    ("2 olsun, mümkünse yatak odası 2 penceresi 120x180 olsun", "PA06K", dict(pencereler=[pen("yatak odası 2", "120x180")])),
    ("2 olsun, yatak odası 2 penceresi 120x180 olsun, müşteri Fransa'da", "PA06K", dict(pencereler=[pen("yatak odası 2", "120x180")])),
    ("2 olsun, yatak odası 2 penceresi 120x180 olsun, uzunca olsun", "PA06K", dict(pencereler=[pen("yatak odası 2", "120x180")])),
    ("2 olsun, yatak odası 2 penceresi 120x180 olsun, kapıdan girildiğinde solda kalsın", "PA06K",
     dict(pencereler=[pen("yatak odası 2", "120x180")])),
    ("2 olsun, 2'nin fiyatı ne olacak?", "PA06K", {}), ("K olsun, K'nın fiyatı ne olacak?", "PA06K", {}),
    ("PA-06-K olsun. PA-06-K'nın fiyatı ne kadar olacak?", "PA06K", {}), ("2 olsun. 2 numaranın montajı kaç gün olacak?", "PA06K", {}),
    ("2 olsun, çizim bitince gönderin", "PA06K", {}), ("2 olsun, müsait olunca gönderin", "PA06K", {})])
def test_hakem12_acik_secim_soruya_donmez(tmp_path, metin, kod, al):
    """O-1, O-2, O-3: "Neyse", yer adı ("Fransa"), planın bir yerini anan istekteki koşul ve zaman ("mümkünse yatak odası 2 penceresi …",
    "kapıdan girildiğinde …", "uzunca"), seçilen çatının fiyat ya da süre sorusu ("2'nin fiyatı ne olacak?") ve bizim işimizin zamanı
    ("çizim bitince gönderin") açık seçimi soruya çevirmez (tur 11 kodunda soruluyordu)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert s.k.d.get("cati_secilen") == kod


@pytest.mark.parametrize("metin", ["1 olsun, 1'in teslimi ne zaman olacak?", "1 olsun, onaylıyoruz, sorun yok", "1 olsun, onaylıyoruz, değişiklik yok",
                                   "1 olsun, onayımızdır, başka isteğimiz yok", "1 olsun, müşteri onaylamış", "1 olsun, onaylamak istiyoruz"])
def test_hakem12_acik_onay_soruya_donmez(tmp_path, metin):
    """O-2 ve Y-1'in öbür yanı: evin kendi çatısının süre sorusu ve olumlu onay ("onaylamış", "onaylıyoruz, sorun yok") onaydır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi on üçüncü tur (15 Kasım 2026 sabah) ──────────────────────────────────────────────────────────────────────
_Y2 = dict(pencereler=[pen("yatak odası 2", "120x180")])


@pytest.mark.parametrize("metin, al", [
    ("1 olsun, 2'nin çatısı mı olsa?", {}), ("1 olsun, ama 2'nin çatısı mı olsa?", {}), ("1 olsun, 2'nin kırması mı olsa?", {}),
    ("1 olsun, 3'ün çatısı mı olsa?", {}), ("1 olsun, 2'nin mi olsa?", {}), ("1 olsun. 2 numaranın çatısı mı olsun?", {}),
    ("1 olsun, PA-06-K'nın çatısı mı olsa?", {}), ("PA-06 olsun, PA-06-K'nın çatısı mı olsa?", {}), ("2 olsun, 3'ün çatısı mı olsa?", {}),
    ("1 olsun, yoksa 2'nin çatısı mı olsun?", {}), ("PA-06-K'nın çatısı mı olsun, müşteri Ayşe Kaya", {}),
    ("PA-06-K'nın çatısı mı olsun, yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2'nin çatısı mı olsun, yatak odası 2 penceresi 120x180 olsun", _Y2), ("1 olsun, 2'nin fiyatı ne olacak?", {}),
    ("1 olsun, onaylamaktan vazgeçtik", {}), ("1 olsun, onaylamakta tereddüt ediyoruz", {}), ("1 olsun, onaylamaktan çekiniyoruz", {}),
    ("1 olsun, onaylamak için erken", {}), ("1 olsun, onay veremem", {}), ("1 olsun, müşteri onay vermez", {}),
    ("2 olsun, Fiyat Uygunsa", {}), ("1 olsun, Fiyat Uygunsa", {}), ("1 olsun, İtiraz Yoksa", {}), ("1 olsun, müşteri istersen", {}),
    ("2 olsun yatak odası 2 penceresi 120x180 olsun kapora yatınca", _Y2),
    ("2 olsun, kapora yattıktan sonra yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, fiyatı uygunsa yatak odası 2 penceresi 120x180 olsun", _Y2), ("2 olsun, ödeme bitince gönderin", {}),
    ("2 olsun, kapora hazır olunca çizin", {}), ("2 olsun, sözleşme tamamlanınca çizin", {}), ("2 olsun, arsa hazırlanınca gönderin", {}),
    ("2 olsun, inşaat bitince gönderin", {}), ("2 olsun, evraklar hazırlanınca gönderin", {})])
def test_hakem13_ilgi_ekli_secim_sorusu_cekince_ve_bagli_zaman_sorulur(tmp_path, metin, al):
    """Yüksek-1, Yüksek-2, Orta-2, Orta-3, Orta-4: ilgi ekli seçim sorusu ("2'nin çatısı mı olsa?"; ilgi eki yalnız fiyat, teslim, süre,
    montaj sözüyle sorunun konusudur), sorudaki başka çatının fiyatı ("1 olsun, 2'nin fiyatı ne olacak?": 1 mi, fiyata göre 2 mi), çekince
    ("onaylamaktan vazgeçtik", "onay veremem"), büyük harfli koşul ("Fiyat Uygunsa"), plan isteğine bağlanmış para zamanı ve koşulu
    ("… kapora yatınca", "fiyatı uygunsa …") ve işimiz dışındaki zaman ("ödeme bitince", "kapora hazır olunca") sorulur. On ikinci tur
    kodunda çoğu onay kaydediyor ya da sorulan çatıyı çiziyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **al))
    _soruldu(s, _onayla(s))                                    # Onayla da seçim değildir: soru yinelenir, onay kaydedilmez


@pytest.mark.parametrize("metin", ["1 olsun, onaylıyoruz başka değişiklik istemiyoruz", "1 olsun, onaylıyoruz, değişiklik istemiyoruz",
                                   "1 olsun, onaylıyoruz değişiklik gerekmiyor", "PA-06 olsun, onaylıyoruz başka değişiklik istemiyoruz",
                                   "Evin kendi çatısı olsun, onaylıyoruz başka değişiklik istemiyoruz", "1 olsun, onaylamaktayız",
                                   "1 olsun, onaylamıştık", "1 olsun, onaylattık"])
def test_hakem13_olumlu_onay_soruya_donmez(tmp_path, metin):
    """Orta-1 ve Yüksek-2'nin öbür yanı: "başka değişiklik istemiyoruz" onayın olumsuzu değildir; "onaylamaktayız", "onaylamıştık" onaydır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("metin, kod", [("2 olsun, onaylıyoruz başka değişiklik istemiyoruz", "PA06K"), ("2 olsun, sıra gelince çizin", "PA06K"),
                                        ("2 olsun, PA-06-C'nin fiyatı ne olur?", "PA06K"), ("2 olsun, çizim tamamlanınca gönderin", "PA06K")])
def test_hakem13_acik_secim_soruya_donmez(tmp_path, metin, kod):
    """Orta-1, Düşük: "başka değişiklik istemiyoruz", sıramızın zamanı ve yüklemsiz fiyat sorusu açık seçimi soruya çevirmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert s.k.d.get("cati_secilen") == kod


# ── İE-42 · geometri hakemi on dördüncü tur (15 Kasım 2026 sabah) ────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin, al", [
    ("1 olsun, emin değiliz", {}), ("2 olsun, kararsızız", {}), ("1 olsun, bilemedik", {}), ("2 olsun, karar veremedik", {}),
    ("1 olsun, bilmiyoruz", {}), ("Evin kendi çatısı olsun, onaydan emin değiliz", {}), ("1 olsun, emin olamadık", {}),
    ("1 olsun, karar vermedik", {}), ("Bilemedim, 1 olsun", {}), ("2 olsun, çatıda değişiklik istemiyoruz", {}),
    ("Çatıda değişiklik istemiyoruz, 2 olsun", {}), ("2 olsun, çatıda değişiklik yok", {}), ("Çatıda değişiklik istemiyoruz", {}),
    ("Çatıda değişiklik gerekmiyor", {}), ("2 olsun, tapu alındığında yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, havale yapıldığında yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, teklif kabul edildiğinde yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, sipariş verildiğinde yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, anlaşma sağlandığında yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, havale gelince yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, stok varsa yatak odası 2 penceresi 120x180 olursa iyi olur", _Y2), ("2 olsun, müşteri onaylarsa iyi olur", {}),
    ("1 olsun, 2'nin rengi ne olacak?", {}), ("1 olsun, 2'ninki mi olsa?", {}), ("1 olsun, onaylamaya hazır değiliz", {}),
    ("1 olsun, onay isteğimize cevap vermediler", {}), ("1 olsun, onay sorunu çözülmedi", {}),
    ("2 olsun, yatak odası penceresi usta gelince 120x180 olsun", _Y2), ("2 olsun, kapora parası yatınca gönderin", {})])
def test_hakem14_kararsizlik_catida_degisiklik_ve_bagli_zaman_sorulur(tmp_path, metin, al):
    """Yüksek-1, Orta-4, Orta-5, Düşük: seçimle gelen kararsızlık sözü ("emin değiliz", "karar veremedik", "kararsızız"), çatıya bağlı
    "değişiklik istemiyoruz" (evin kendi çatısıdır: başka çatıyla çelişir; tek başına sorulur), istekteki işimiz dışındaki zaman ("tapu
    alındığında …", "havale gelince …"), sorudaki başka çatının özelliği ve olumsuz onay ("onaylamaya hazır değiliz") sorulur. On üçüncü
    tur kodunda bir kısmı r02 çiziyor, "Çatıda değişiklik istemiyoruz" seti döngüye sokuyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **al))
    _soruldu(s, _onayla(s))                                    # Onayla da seçim değildir: soru yinelenir, onay kaydedilmez


@pytest.mark.parametrize("metin, kod, al", [
    ("2 olsun, yatak odası 2 penceresi 120x180 yapabilirseniz sevinirim", "PA06K", _Y2),
    ("2 olsun, yatak odası 2 penceresi 120x180 olursa iyi olur", "PA06K", _Y2),
    ("2 olsun, yatak odası 2 penceresi 120x180 ederseniz iyi olur", "PA06K", _Y2),
    ("1 olsun, yatak odası 2 penceresi 120x180 yapabilirseniz sevinirim", "PA06", _Y2),
    ("2 olsun, kapıdan girince soldaki yatak odası 2 penceresi 120x180 olsun", "PA06K", _Y2),
    ("2 olsun, salondan geçince sağdaki yatak odası 2 penceresi 120x180 olsun", "PA06K", _Y2),
    ("2 olsun, salona girdikten sonra sağdaki yatak odası 2 penceresi 120x180 olsun", "PA06K", _Y2),
    ("2 olsun, yatak odasına gelince penceresi 120x180 olsun", "PA06K", _Y2),
    ("Çatıya gelince 2, pencereye gelince 120x180 olsun", "PA06K", _Y2),
    ("2 olsun, 2'nin rengi ne olacak?", "PA06K", {}), ("2 olsun, 2'nin eğimi ne olacak?", "PA06K", {}),
    ("2 olsun. 2'nin kaplaması ne olacak?", "PA06K", {}), ("2 olsun, 2'nin de fiyatı ne olacak?", "PA06K", {}),
    ("2 olsun, 2'nin toplam fiyatı ne olacak?", "PA06K", {}), ("Planda değişiklik istemiyoruz, çatı 2 olsun", "PA06K", {}),
    ("2 olsun, mümkünse salona paravan koyun", "PA06K", {}),
    ("2 olsun, yatak odası 1'e gelince penceresi 120x120 olsun", "PA06K", dict(pencereler=[pen("yatak odası 1", "120x120")]))])
def test_hakem14_acik_secim_soruya_donmez(tmp_path, metin, kod, al):
    """Orta-1, Orta-2, Orta-3, Düşük: istekteki nezaket koşulu ("… yapabilirseniz sevinirim"), planın bir yerine giden hareket ("kapıdan
    girince soldaki …"), seçilen çatının özelliğini soran ilgi eki ("2'nin rengi ne olacak?") ve "paravan" açık seçimi soruya çevirmez
    (on üçüncü tur kodunda soruluyordu)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert s.k.d.get("cati_secilen") == kod


def test_hakem14_nezaketli_istek_secimsiz_r02(tmp_path):
    """Orta-1: çatı seçimi olmadan gelen nezaketli istek ("… yapabilirseniz sevinirim") soru değildir: r02 evin kendi çatısıyla çizilir."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz("yatak odası 2 penceresi 120x180 yapabilirseniz sevinirim", niyet="diger", **_Y2)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06", k.mesaj


@pytest.mark.parametrize("metin", ["1 olsun, 2+1'in fiyatı ne olacak?", "1 olsun, onaylıyoruz sorun yok",
                                   "1 olsun, onaylıyoruz başka değişiklik istemiyoruz"])
def test_hakem14_acik_onay_soruya_donmez(tmp_path, metin):
    """Orta-3: oda programı ("2+1'in fiyatı") çatı numarası değildir; olumsuz fiilden hemen önceki sorun sözü onayı olumsuzlamaz."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi on beşinci tur (15 Kasım 2026 sabah) ─────────────────────────────────────────────────────────────────────
_Y2_ISTEK = "2 olsun, yatak odası 2 penceresi 120x180 olsun "


@pytest.mark.parametrize("metin, al", [
    ("1 olsun. 2 mi daha iyi?", {}), ("1 olsun. 2'nin şekli mi daha iyi?", {}), ("1 olsun. 2'nin mi daha iyi olur?", {}),
    ("1 olsun. 2'nin kırması daha mı güzel?", {}), ("Evin kendi çatısı olsun, kırma mı daha iyi?", {}),
    (_Y2_ISTEK + "hanım beğenirse iyi olur", _Y2), (_Y2_ISTEK + "patron kabul ederse iyi olur", _Y2),
    (_Y2_ISTEK + "ucuz olursa iyi olur", _Y2), (_Y2_ISTEK + "havale gelirse iyi olur", _Y2),
    (_Y2_ISTEK + "tutar uygun çıkarsa sevinirim", _Y2), (_Y2_ISTEK + "paraya sıkışmazsak iyi olur", _Y2),
    ("2 olsun, usta eve gelince yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, eve dönünce yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, kapılar gelince yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, mutfakçıyla görüşünce yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, yatak odası 2 penceresi ölçü gelince 120x180 olsun", _Y2),
    ("2 olsun, salona bakınca söyleriz yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, yatak odası 2 penceresi paranın gelmesine göre 120x180 olsun", _Y2), ("2 olsun, fiyata göre", {}),
    ("2 olsun, çatıda kararsızız", {})])
def test_hakem15_karsilastirma_sorusu_kosullu_ve_zamanli_secim_sorulur(tmp_path, metin, al):
    """Y-1, O-1, O-2, O-6: çatıları kıyaslayan soru ("1 olsun. 2 mi daha iyi?"), isteğin fiili olmayan nezaketli koşul ("hanım beğenirse
    iyi olur", "ucuz olursa iyi olur"), yön eki almış oda ya da kapı olmadan hareket zamanı ("usta eve gelince", "kapılar gelince") ve
    "-e göre" bağı ("paranın gelmesine göre") sorulur. On dördüncü tur kodunda kıyas sorusu onay kaydediyor, öteki r02 çiziyordu."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **al))
    _soruldu(s, _onayla(s))                                    # Onayla da seçim değildir: soru yinelenir, onay kaydedilmez


@pytest.mark.parametrize("metin, kod, al", [
    ("2 olsun, kararımız değişmez", "PA06K", {}), ("2 olsun, kararımızdan dönmeyiz", "PA06K", {}), ("Kararsızlık yok, 2 olsun", "PA06K", {}),
    ("2 olsun, iç kapı modelinde kararsızız", "PA06K", {}),
    ("2 olsun, yatak odası 2 penceresi 120x180 yapabilirseniz sevinirim", "PA06K", _Y2),
    ("2 olsun, kapıdan girildiğinde soldaki yatak odası 2 penceresi 120x180 olsun", "PA06K", _Y2)])
def test_hakem15_acik_secim_soruya_donmez(tmp_path, metin, kod, al):
    """O-5 ve O-1, O-2'nin öbür yanı: kesin karar ("kararımız değişmez"), başka konunun kararsızlığı ve isteğin kendi fiiliyle nezaket ya
    da yön ekli yerin zamanı açık seçimi soruya çevirmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == kod, k.mesaj
    assert s.k.d.get("cati_secilen") == kod


@pytest.mark.parametrize("metin", ["1 olsun, çatıda değişiklik istemiyoruz", "PA-06 olsun, çatıda değişiklik istemiyoruz",
                                   "Evin kendi çatısı olsun, çatıda değişiklik istemiyoruz",
                                   "Çatıda değişiklik istemiyoruz, evin kendi çatısı olsun", "1 olsun, onaylıyoruz başka söyleyeceğimiz yok",
                                   "1 olsun, onaylıyoruz başka diyeceğimiz yok", "1 olsun, 2 + 1'in fiyatı ne olacak?"])
def test_hakem15_acik_onay_soruya_donmez(tmp_path, metin):
    """O-3, O-4, D-2: evin çatısıyla gelen "çatıda değişiklik istemiyoruz", araya söz giren "başka söyleyeceğimiz yok" ve boşluklu oda
    programı ("2 + 1'in") onaydır (on dördüncü tur kodunda soruluyordu)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, eve girince soldaki yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, içeri girince sağdaki yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, salona oturunca karşıdaki yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, salondan bakınca soldaki yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, yatak odası 2 penceresi 120x180 olursa çok iyi olur",
    "2 olsun, yatak odası 2 penceresi 120x180 yaparsanız çok sevinirim",
    "2 olsun, yatak odası 2 penceresi 120x180 yapabilirseniz bizi memnun edersiniz"])
def test_hakem16_konum_betimi_ve_pekistirmeli_rica_r02(tmp_path, metin):
    """Tur 16 (on beşinci tur düzeltmesinin taramasında): zaman sözünün hemen ardından konum sözü ve oda ("eve girince soldaki yatak
    odası") yerin betimidir; isteğin fiiliyle nezaket arasındaki pekiştirme ("olursa çok iyi olur", "yapabilirseniz bizi memnun
    edersiniz") ricadır. İkisi de açık seçimdir: r02 çizilir."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **_Y2)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", [
    "2 olsun, usta gelince soldaki yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, eve gelince yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, yatak odası 2 penceresi 120x180 olsun hanım beğenirse çok sevinirim",
    "2 olsun, yatak odası 2 penceresi 120x180 olsun ucuz olursa çok iyi olur"])
def test_hakem16_kisinin_zamani_ve_kosulu_sorulur(tmp_path, metin):
    """Tur 16'nın öbür yanı: konum sözü yer olmayan sözün ("usta gelince") zamanını betim yapmaz; pekiştirme isteğin fiili olmayan
    koşulu ("hanım beğenirse çok sevinirim", "ucuz olursa çok iyi olur") rica yapmaz. Seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **_Y2))


# ── İE-42 · geometri hakemi on altıncı tur (15 Kasım 2026 sabah) ─────────────────────────────────────────────────────────────────────
_Y2_ = "2 olsun, {} yatak odası 2 penceresi 120x180 olsun"


@pytest.mark.parametrize("metin, al", [
    ("1 olsun, hangisi daha iyi?", {}), ("1 olsun, ikincisi daha mı iyi?", {}), ("1 olsun, sonuncusu daha mı iyi?", {}),
    ("2 olsun, hangisi daha iyi?", {}), ("1 olsun, karar yok", {}), ("1 olsun, son karar müşterinin", {}),
    ("1 olsun, karar müşteride", {}), ("2 olsun, son karar müşterinin", {}), ("2 olsun, mutfak tamam ama kararsızız", {}),
    ("Odalar güzel ama kararsızız, 2 olsun", {}), (_Y2_.format("usta eve gelince soldaki"), _Y2),
    (_Y2_.format("akşam eve gelince soldaki"), _Y2), (_Y2_.format("Hollanda'dan dönünce"), _Y2), (_Y2_.format("kapıcıya gelince"), _Y2),
    ("2 olsun, yatak odası 2 penceresi 120x180 olmazsa iyi olur", _Y2),
    ("2 olsun, yatak odası 2 penceresi 120x180 yaparsanız memnun olmayız", _Y2), ("2 olsun, müşterinin cevabına göre", {}),
    ("2 olsun, bütçeye bağlı", {}), ("2 olsun, duruma bakarak", {}), ("2 olsun, kaporanın yatmasına bağlı", {})])
def test_hakem16_kiyas_karar_sahibi_ve_kosul_sorulur(tmp_path, metin, al):
    """Y-A, Y-B (önceden var): "hangisi daha iyi?", sıra sözüyle kıyas ("ikincisi daha mı iyi?"), "karar yok", "son karar müşterinin"
    onay ya da çatı kaydediyordu. O-D (gerileme): yer sözünden sonraki kararsızlık ("mutfak tamam ama kararsızız") r02 çizdiriyordu.
    O-E, O-G, O-H, O-I (önceden var ya da gerileme): öznenin zamanı ("usta eve gelince soldaki"), yer olmayan söz ("Hollanda'dan",
    "kapıcıya"), olumsuz nezaket ("olmazsa iyi olur", "memnun olmayız") ve "-e göre/bağlı/bakarak" bağı. Seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **al))


@pytest.mark.parametrize("metin, al", [
    ("2 olsun, teslim 3 hafta mı?", {}), ("2 olsun, 2'nin rengi mi olacak?", {}),
    ("2 olsun, kapıdan girince soldaki yatak odası 2 penceresini 120x180 istiyoruz", _Y2),
    ("2 olsun, kapıdan girince soldaki yatak odası 2 penceresi 120x180 olsun teşekkür ederiz", _Y2),
    ("2 olsun, yatak odasına girince penceresini 120x180 istiyorum", _Y2), (_Y2_.format("dışarıdan bakınca sağdaki"), _Y2),
    (_Y2_.format("içeriden bakınca sağdaki"), _Y2), ("2 olsun, fiyata göre en uygunu bu", {})])
def test_hakem16_acik_secim_soruya_donmez(tmp_path, metin, al):
    """O-A, O-B, O-C, O-F (gerileme): birimli sayı ("teslim 3 hafta mı?"), yüklemli soruda seçilen çatının ilgi eki, isteğin birinci
    kişi fiili ("istiyoruz", "teşekkür ederiz"), "dışarıdan bakınca" ve değer sözlü "göre" açık seçimi soruya çevirmez: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", ["1 olsun, teslim 3 hafta mı?", "1 olsun. Teslim 2 haftada mı?", "Evin kendi çatısı olsun, teslim 3 hafta mı?"])
def test_hakem16_acik_onay_soruya_donmez(tmp_path, metin):
    """O-A (gerileme): teslim süresi sorusundaki sayı setin numarası değildir; evin çatısı r01'i onaylar."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi on yedinci tur (15 Kasım 2026 sabah) ───────────────────────────────────────────────────────────────────────
_KAPI_ = "2 olsun, {} kapıdan girince soldaki yatak odası 2 penceresi 120x180 olsun"


@pytest.mark.parametrize("metin, al", [
    ("1 olsun, hangisi olsun?", {}), ("1 olsun, en iyisi hangisi?", {}), ("1 olsun, hangisi iyi?", {}),
    ("1 olsun, başka çatı daha mı iyi?", {}), ("1 olsun, başka çatı mı güzel?", {}), ("2 olsun, hangisi olsun?", {}),
    ("2 olsun, hangisini önerirsiniz?", {}), ("2 olsun, sizce hangisi?", {}), ("2 olsun, hangisini tavsiye edersiniz?", {}),
    ("2 olsun, diğer çatı daha mı iyi?", {}), ("2 olsun, öbür çatı daha mı iyi?", {}), ("2 olsun, diğer ikisi daha mı iyi?", {}),
    ("2 olsun, ilki salona daha mı uygun?", {}), ("2 olsun, hangisi verandaya daha çok yakışır?", {}),
    ("2 olsun, hangi çatı daha iyi?", {}),
    ("2 olsun, kararı müşteri verecek", {}), ("2 olsun, kararı müşteri verir", {}), ("2 olsun, kararı müşteri versin", {}),
    ("2 olsun, son kararı eşim verecek", {}), ("2 olsun, son söz müşterinin", {}), ("2 olsun, karar müşteriye kaldı", {}),
    ("2 olsun, kararı müşteriye bıraktık", {}), ("2 olsun, karar tamamen müşteriye ait", {}),
    ("2 olsun, karar yine müşterinin", {}), ("2 olsun, kararımız yoktur", {}), ("1 olsun, kararı müşteri verecek", {}),
    ("2 olsun, karar müşterinin onayına kaldı", {}), ("2 olsun, fotoğrafa bakarak", {}),
    ("1 olsun, 2 katalogda daha mı iyi görünüyor?", {}), ("2 olsun, 3 kışın daha mı iyi?", {}),
    ("2 olsun, salona girince görürüz", {}), ("2 olsun, salona girince kontrol ederiz", {}),
    ("2 olsun, odaya girince netlik kazanır", {}), ("2 olsun, salona girince belli olur", {}),
    (_Y2_.format("salona girince görürüz,"), _Y2),
    ("2 olsun, fiyata göre daha sonra konuşuruz", {}), ("2 olsun, fiyata göre en geç yarın söyleriz", {}),
    ("2 olsun, fiyata göre en son karar", {}), ("2 olsun, fiyata göre daha uygun olabilir", {}),
    ("2 olsun, bütçeye göre en uygun olanı seçeriz", {}),
    ("2 olsun, yatak odası 2 penceresi paranın gelmesine göre 120x180 olsun", _Y2)])
def test_hakem17_tavsiye_karar_birakma_ve_erteleme_sorulur(tmp_path, metin, al):
    """Y-A' (tur 14 kodundan beri): soru eki ya da "daha" taşımayan tavsiye sorusu ("hangisi olsun?", "en iyisi hangisi?") ve çatıyı
    anan sıfat ("başka çatı", "diğer ikisi") onay ya da çatı kaydediyordu. Y-B': kararı başkasına bırakan sözün öteki biçimleri
    ("kararı müşteri verecek", "müşteriye kaldı", "son söz müşterinin"). Birim öneki "katalog"u ve "kışın"ı yutuyordu. O-K ("görürüz",
    "kontrol ederiz") ve O-L ("fiyata göre daha sonra", "en uygun olanı seçeriz") onaylanabilir r02 çizdiriyordu. Seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **al))


@pytest.mark.parametrize("metin, al", [
    (_KAPI_.format("yalnız"), _Y2), (_KAPI_.format("sadece"), _Y2), (_KAPI_.format("abi"), _Y2), (_KAPI_.format("hocam"), _Y2),
    (_KAPI_.format("şimdi"), _Y2), (_KAPI_.format("ek olarak"), _Y2), (_KAPI_.format("tek isteğimiz"), _Y2),
    (_KAPI_.format("sürgülü"), _Y2), (_KAPI_.format("evin girişinden ana"), _Y2), (_KAPI_.format("2 numaralı"), _Y2),
    ("2 olsun, kapıdan girince soldaki yatak odası 2 penceresini 120x180 yazalım", _Y2),
    ("2 olsun, kapıdan girince soldaki yatak odası 2 penceresini 120x180 verelim", _Y2),
    ("2 olsun, kapıdan girince soldaki yatak odası 2 penceresini 120x180 seçelim", _Y2),
    ("2 olsun, yatak odası 2 penceresi manzaraya göre 120x180 olsun", _Y2),
    ("2 olsun, yatak odası 2 penceresi eğime göre 120x180 olsun", _Y2),
    ("2 olsun, ilk taksit daha mı az?", {}), ("2 olsun, birinci kalite malzeme mi?", {}), ("2 olsun, ilk ödeme mi daha fazla?", {}),
    ("2 olsun, öteki evin teslimi daha mı geç?", {}), ("2 olsun, kararımız sonunda netleşti", {}),
    ("2 olsun, karar müşterinin onayıyla verildi", {}), ("2 olsun, karar konusunda netiz", {}),
    ("2 olsun, bütçeye bağlı olarak 2'yi seçtik", {}), ("2 olsun, teslim 1,5 ay mı?", {}), ("2 olsun, teslim 3 iş günü mü?", {})])
def test_hakem17_acik_secim_soruya_donmez(tmp_path, metin, al):
    """O-J, O-M, O-N, O-O, O-B, O-A (tur 16 daraltmalarının bedeli): hitap, dolgu ve kapının türü ("abi", "yalnız", "sürgülü kapıdan"),
    isteğin kendi kipi ("120x180 yazalım"), evin özelliğine göre istek ("manzaraya göre 120x180"), sıfat sıra sözü ("ilk taksit"),
    olumlu karar sözü ("kararımız sonunda netleşti") ve sayı aralığı açık seçimi soruya çevirmez: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", ["1 olsun, teslim 2-3 hafta mı?", "1 olsun, teslim 2,5 ay mı?", "1 olsun, teslim 2 ila 3 hafta mı?",
                                   "1 olsun, teslim 2 veya 3 hafta mı?", "PA-06 olsun, teslim 2-3 hafta mı?",
                                   "Evin kendi çatısı olsun, teslim 2-3 hafta mı?"])
def test_hakem17_acik_onay_soruya_donmez(tmp_path, metin):
    """O-A kalanı: sayı aralığı ve ondalık ("2-3 hafta", "2,5 ay", "2 ila 3 hafta") setin numarası değildir; evin çatısı r01'i onaylar."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi on sekizinci tur (15 Kasım 2026 sabah) ─────────────────────────────────────────────────────────────────────
_KAPI_ERT = "2 olsun, kapıdan girince soldaki yatak odası 2 penceresi 120x180 olsun, {}"
_EVE_ = "2 olsun, {} eve gelince soldaki yatak odası 2 penceresi 120x180 olsun"


@pytest.mark.parametrize("metin, al", [
    ("1 olsun, ikinci daha mı iyi?", {}), ("1 olsun, ikinci numara daha mı iyi?", {}), ("1 olsun, ikinci de mi iyi?", {}),
    ("1 olsun, sonuncu daha mı iyi?", {}), ("1 olsun, ikinci olsa daha mı iyi?", {}), ("1 olsun, öteki daha mı iyi?", {}),
    ("Evin kendi çatısı olsun, ikinci daha mı iyi?", {}), ("PA-06 olsun, ikinci daha mı iyi?", {}), ("2 olsun, ilk daha mı iyi?", {}),
    ("2 olsun, birinciyi önerir misiniz?", {}), ("2 olsun, üçüncü daha mı güzel?", {}), ("1 olsun, ikinciye de bakar mısınız?", {}),
    ("1 olsun, gönderdiklerinizden hangisi daha uygun?", {}), ("1 olsun, planlardan hangisi daha iyi?", {}),
    ("1 olsun, katalogdakilerden hangisi daha iyi?", {}), ("1 olsun, katalogdan hangisi daha iyi?", {}),
    ("1 olsun, tekliflerden hangisi daha iyi?", {}), ("2 olsun, gönderdiklerinizden hangisi daha iyi?", {}),
    ("1 olsun, karar müşteride tabi", {}), ("1 olsun, karar müşterinin bence", {}), ("1 olsun, son karar müşteride olsun", {}),
    ("1 olsun, karar müşterinin olur", {}), ("1 olsun, karar müşteride ama", {}), ("Evin kendi çatısı olsun, karar müşterinin tabii", {}),
    ("2 olsun, karar müşterinin eşinde", {}), ("1 olsun, karar müşterinin kendisinde", {}), ("2 olsun, son kararı müşteri söyleyecek", {}),
    ("2 olsun, kararı müşteri belirleyecek", {}), ("2 olsun, kararı müşteri söyler", {}), ("2 olsun, kararı müşteri verebilir", {}),
    ("Kararı siz verin, 2 olsun", {}), ("2 olsun, kesin karar haftaya", {}), ("2 olsun, karar pazartesi", {}),
    ("2 olsun, eğime göre sonra bakarız", {}), ("2 olsun, eğime göre en uygunu bu olabilir", {}), ("2 olsun, çatıya göre sonra seçeriz", {}),
    ("2 olsun, duruma göre yatak odası 2 penceresi 120x180 olsun", _Y2), ("2 olsun, hanıma göre yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, cevaba göre yatak odası 2 penceresi 120x180 olsun", _Y2), (_EVE_.format("arkadaş"), _Y2), (_EVE_.format("cumartesi"), _Y2),
    (_EVE_.format("Ahmet"), _Y2), (_EVE_.format("yazın"), _Y2), (_EVE_.format("montaj ekibi"), _Y2),
    ("2 olsun, montaj ekibi kapıdan girince soldaki yatak odası 2 penceresi 120x180 olsun", _Y2),
    (_KAPI_ERT.format("sonra kontrol edelim"), _Y2), (_KAPI_ERT.format("teyit edelim"), _Y2), (_KAPI_ERT.format("ölçüm yaparız"), _Y2),
    (_KAPI_ERT.format("bakacağız"), _Y2), (_KAPI_ERT.format("sonra seçelim"), _Y2), (_KAPI_ERT.format("sonra değerlendirelim"), _Y2),
    (_KAPI_ERT.format("müşteriye teyit ettirelim"), _Y2), (_KAPI_ERT.format("kontrolünü yapalım"), _Y2),
    ("2 olsun, salona girince soldaki pencere 120x180 olsun, bir bakalım", {})])
def test_hakem18_sira_secim_sahip_ve_erteleme_sorulur(tmp_path, metin, al):
    """Tur 18 (tur 17 daraltmalarının bedeli ve kalanlar): eksiz ve eksli sıra sözü ("ikinci daha mı iyi?", "birinciyi önerir misiniz?"),
    setten seçen ayrılma ("gönderdiklerinizden hangisi", "katalogdakilerden hangisi"), dolgu ya da yüklemle sahip ("karar müşteride
    tabi", "son karar müşteride olsun", "müşterinin eşinde"), kaynaştırmalı ve emir karar fiili ("söyleyecek", "kararı siz verin"),
    karardan sonra zaman ("karar pazartesi"), değişen şeye göre bağ ("duruma göre", "eğime göre sonra bakarız"), betimin öznesi ("arkadaş
    eve gelince") ve yalın erteleme cümlesi ("…, sonra kontrol edelim", "bir bakalım"). Seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **al))


@pytest.mark.parametrize("metin, al", [
    ("2 olsun. Kapıların hangisi çelik?", {}), ("2 olsun. Hangi model kapı kullanıyorsunuz?", {}), ("2 olsun, kapı rengi hangisi olsun?", {}),
    ("2 olsun, taksitlerin birincisi ne zaman?", {}), ("2 olsun, başka model kapı var mı?", {}),
    ("2 olsun, kapı için başka seçenek var mı?", {}), ("2 olsun, hangi çatı malzemesi kullanılıyor?", {}),
    ("2 olsun, başka çatı rengi var mı?", {}), ("2 olsun. Kapılardan hangisi daha ucuz?", {}),
    ("2 olsun, hangisi daha ucuz, PVC mi alüminyum mu?", {}), ("2 olsun, montajcıların hangisi gelecek?", {}),
    ("Sonunda kararımızı verebildik, 2 olsun", {}), ("Kararımızı veriyoruz, 2 olsun", {}), ("2 olsun, kararı verirken çok düşündük", {}),
    ("2 olsun, kararı veren müşteri oldu", {}), ("2 olsun, kararımızı verebildik", {}), ("2 olsun, görüşürüz", {}),
    ("2 olsun, salona girince ortaya bakan pencere 120x180 olsun", {}), ("2 olsun, karar pazartesi kesinleşti", {})])
def test_hakem18_acik_secim_soruya_donmez(tmp_path, metin, al):
    """Tur 18 (Orta 2, Orta 3, Düşük): çatı dışı konunun sorusu ("kapıların hangisi", "hangi model kapı", "kapılardan hangisi daha ucuz",
    "PVC mi alüminyum mu"), olumlu karar sözü ("kararımızı verebildik", "kararı verirken") ve "ortaya bakan pencere" açık seçimi soruya
    çevirmez: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", ["Kararımızı veriyoruz, 1 olsun", "Kararımızı verebildik sonunda, 1 olsun", "1 olsun, kararı veriyoruz",
                                   "1 olsun, kararımızı müşteriyle birlikte verdik", "1 olsun, kararımız kesin",
                                   "1 olsun, sonra görüşürüz"])
def test_hakem18_olumlu_karar_onayi_bozmaz(tmp_path, metin):
    """Tur 18 (Orta 3): kararın verildiğini söyleyen söz ve vedalaşma istek ya da erteleme değildir; evin çatısı r01'i onaylar."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi on dokuzuncu tur (15 Kasım 2026 sabah) ─────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin, al", [
    ("1 olsun, fiyat olarak hangisi daha uygun?", {}), ("Tamam 1 olsun. Fiyat olarak hangisi daha uygun?", {}),
    ("1 olsun, fiyat olarak hangisi ucuz?", {}), ("1 olsun, modellerden hangisi daha iyi?", {}),
    ("1 olsun, bu modellerin hangisi daha uygun?", {}), ("1 olsun, usta hangisi daha iyi?", {}), ("1 olsun, hangi tip daha iyi?", {}),
    ("2 olsun, salona hangisi daha çok yakışır?", {}), ("2 olsun, kapıdan girince hangisi daha iyi?", {}),
    ("2 olsun, montaj için hangisi daha kolay?", {}), ("1 olsun, hangisi daha iyi, ucuz mu pahalı mı?", {}),
    ("1 olsun, hangisi daha iyi, ortadaki mi sondaki mi?", {}), ("2 olsun, hangisi daha güzel, soldaki mi sağdaki mi?", {}),
    ("2 olsun, sizce hangisi daha uygun, bu mu o mu?", {}), ("1 olsun, hangisi daha iyi, düz mü eğimli mi?", {}),
    ("1 olsun bir bakalım", {}), ("PA-06 olsun bir bakalım", {}), ("Evin kendi çatısı olsun bir bakalım", {}), ("2 olsun bir bakalım", {}),
    ("1 olsun, müşteriye soralım mı?", {}), ("1 olsun, sonra bir düşünelim mi?", {}), ("2 olsun, müşteriye bir sorayım", {}),
    ("1 olsun, bir düşüneyim", {}), ("2 olsun, kararı müşteri ve eşi birlikte verecek", {}), ("2 olsun, karar değişebilir", {}),
    ("2 olsun, kararımızı verdik ama", {}), (_EVE_.format("abim"), _Y2), ("1 olsun, fiyat hangisi daha uygun?", {}),
    ("2 olsun, tavsiyenize göre değiştiririz", {})])
def test_hakem19_olcutlu_kiyas_ayrik_ve_erteleme_sorulur(tmp_path, metin, al):
    """Tur 19: Y1 (gerileme) ölçütle kıyas ("fiyat olarak hangisi", "modellerden hangisi", "montaj için hangisi", "hangi tip daha iyi?")
    onay kaydediyordu; çatı dışı konu yalnız zamirin hemen önündeki ekli addır. Y2 (gerileme): ayrık soruda konum, gösterme ve kıyas sözü
    ("soldaki mi sağdaki mi", "bu mu o mu", "ucuz mu pahalı mı") setin seçeneğidir. Y3 (önceden var): seçimle aynı cümlede ve soru
    biçiminde erteleme ("1 olsun bir bakalım", "müşteriye soralım mı?", "bir sorayım"). O6: uzak fiil, "değişebilir", sondaki "ama".
    "abim eve gelince" öznedir. Ara gerileme: yalın ölçüt ("fiyat hangisi daha uygun?") ve göreli bizim fiilimiz ("tavsiyenize göre
    değiştiririz"). Seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **al))


@pytest.mark.parametrize("metin, al", [
    ("2 olsun, yarın imzalayalım", {}), ("2 olsun, haftaya başlayalım", {}), ("2 olsun, sonra gönderelim", {}),
    ("2 olsun, yarın görüşürüz", {}), ("2 olsun. İyi akşamlar, yarın görüşürüz", {}), ("2 olsun, pazartesi görüşürüz", {}),
    ("2 olsun, manzaraya göre yatak odası 2 penceresi 120x180 yapalım", _Y2),
    ("2 olsun, manzaraya göre yatak odası 2 penceresi 120x180 rica ederiz", _Y2), ("2 olsun, bütçeye göre karar kıldık", {}),
    ("2 olsun, fiyata göre anlaştık", {}), ("2 olsun, çatıya göre oluk rengini sonra seçeriz", {}),
    ("2 olsun. Başka da bir şey gerekiyor mu?", {}), ("2 olsun, son plan bu mu?", {}), ("2 olsun, ilk defa mı böyle ev yapıyorsunuz?", {}),
    (_KAPI_.format("kardeşim"), _Y2), (_KAPI_.format("efendim"), _Y2), (_KAPI_.format("yan"), _Y2), (_KAPI_.format("ikinci"), _Y2),
    ("2 olsun, karar sonra değişmez", {}), ("2 olsun, karar ayın 5'inde verildi", {}), ("2 olsun. Kapı hangisi olacak?", {}),
    ("2 olsun. Montaj ve nakliye hangisi önce?", {})])
def test_hakem19_acik_secim_soruya_donmez(tmp_path, metin, al):
    """Tur 19 (O1–O5, gerileme): işin kendi istek kipi ("yarın imzalayalım", "sonra gönderelim"), zamanlı veda ("yarın görüşürüz"),
    göreli istekte isteğin kendi fiili ("120x180 yapalım", "rica ederiz"), geçmiş seçim ("karar kıldık", "anlaştık"), konulu erteleme
    ("oluk rengini sonra seçeriz"), çatı dışı sıra ve sıfat sözü ("başka da bir şey", "son plan", "ilk defa"), yer önünde hitap ve kapının
    türü, karardan sonra kesinlik ("sonra değişmez", "ayın 5'inde verildi"), yalın konu adının sorusu ("Kapı hangisi olacak?") açık seçimi
    soruya çevirmez: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", ["1 olsun, sonra gönderelim", "1 olsun, yarın görüşürüz", "1 olsun, son plan bu mu?",
                                   "1 olsun, ikinciye kadar teslim olur mu?"])
def test_hakem19_acik_onay_soruya_donmez(tmp_path, metin):
    """Tur 19 (O1, O3): işin istek kipi, zamanlı veda ve çatı dışı sıra sözü onayı bozmaz; evin çatısı r01'i onaylar."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi yirminci tur (15 Kasım 2026 sabah) ─────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun, ikinci olabilir mi?", "1 olsun, sonuncu olabilir mi?", "1 olsun, ikinci olursa nasıl olur?", "1 olsun, ikinci yapılabilir mi?",
    "1 olsun, ikinci numaraya geçelim mi?", "1 olsun, ikinci planı da gönderir misiniz?", "PA-06 olsun, ikinci olabilir mi?",
    "Evin kendi çatısı olsun, ikinci olabilir mi?", "2 olsun, üçüncü olabilir mi?",
    "1 olsun, fiyat için hangi çatı daha iyi?", "1 olsun, hangi modeli seçelim?", "2 olsun, hangi modeli önerirsiniz?",
    "1 olsun, ikinci modeli nasıl?", "2 olsun, fiyat açısından hangi çatı daha uygun?",
    "1 olsun, müşteri onaylayınca teslim ne zaman olur?", "1 olsun, fiyat uygunsa ne zaman teslim olur?",
    "1 olsun, müşteri ne zaman onaylarsa çizin", "2 olsun, müşteri ne derse o olsun", "2 olsun, bakalım müşteri ne diyecek",
    "2 olsun, sonra değiştirelim", "2 olsun, yarın tekrar yazalım", "2 olsun, kararı sonra değiştirmeyi düşünüyoruz",
    "2 olsun, karar sonra değiştirmek mümkün", "2 olsun, tavsiyenize göre değiştirmek isteriz",
    "2 olsun, eğime göre bir kez daha düşünmek isteriz", "2 olsun, yarın görüşürüz, karar o zaman", "2 olsun, karar o zaman",
    "2 olsun, müşteri bakacak", "2 olsun, montaj hangisi kolay?", "2 olsun, hangisi daha iyi, sivri mi basık mı?",
    "2 olsun, fiyat açısından hangisi daha uygun?", "2 olsun, montaj yönünden hangisi daha kolay?", "1 olsun, ikinci nasıl?",
    "2 olsun, sonra revize edelim", "2 olsun, sonra gözden geçirelim", "2 olsun, sonra yeniden ele alalım",
    "2 olsun, eğime göre modeli sonra seçeriz"])
def test_hakem20_sira_olcut_kosul_ve_erteleme_sorulur(tmp_path, metin):
    """Tur 20: Y1 (gerileme) eksiz sıra sözü ardından beyaz listede olmayan söz gelince ("ikinci olabilir mi?") onay kaydediyordu: sıra
    sözü çatı numarasıdır, yalnız ardından çatı dışı konu, sayma ya da derece sözü gelirse sıfattır. Y2: "fiyat için hangi çatı", "hangi
    modeli seçelim". Y3 (önceden var): soru cümlesinde müşteriye ya da paraya bağlı koşul ve ertelenen onay. O2–O4, O6, O7: istek kipinde
    erteleme (kara liste), mastar kesinlik değil, göreli bizim fiilimiz, "karar o zaman", "müşteri bakacak", ölçüt sözü ve kıyas sıfatı.
    Kalan (önceden var): "ikinci nasıl?", "sonra revize edelim / gözden geçirelim / ele alalım". Göre bağında setin seçeneğini de anan
    konu ("modeli sonra seçeriz") ertelemedir. Seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin, al", [
    ("Tamam ama, 2 olsun", {}), ("Peki ama, 2 olsun", {}), ("2 olsun. Ancak, yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun ama, yatak odası 2 penceresi 120x180 olsun", _Y2), ("2 olsun, kararımızı verdik kaporayı müşteri yarın verecek", {}),
    ("2 olsun, karar verildi kapora yarın verilecek", {}), ("2 olsun, hangisi daha iyi, salonda mı mutfakta mı?", {}),
    ("2 olsun, eğime göre oluğu sonra seçeriz", {})])
def test_hakem20_acik_secim_soruya_donmez(tmp_path, metin, al):
    """Tur 20 (O1, O5, düşük; gerileme): sondaki bağlaç yalnız mesajın son parçasında kararsızlıktır ("Tamam ama, 2 olsun" değil); karar
    fiilinin penceresi parayı anan sözde biter ("kaporayı müşteri yarın verecek"); "salonda mı mutfakta mı" setin seçeneği değil; "oluğu
    sonra seçeriz" oluğun ertelemesidir (tur 18'den beri soruluyordu): r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", ["Tamam ama, 1 olsun", "Tamam ama, evin kendi çatısı olsun"])
def test_hakem20_acik_onay_soruya_donmez(tmp_path, metin):
    """Tur 20 (O1): baştaki "Tamam ama," seçimi bozmaz; evin çatısı r01'i onaylar."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi yirmi birinci tur (15 Kasım 2026 öğle) ─────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun ama, şimdilik", "1 olsun ama, bu şimdilik", "Evin kendi çatısı olsun ama, şimdilik", "PA-06 olsun ama, şimdilik",
    "Şimdilik 1 olsun", "1 olsun şimdilik", "1 olsun, şimdilik böyle", "Şimdilik evin kendi çatısı kalsın", "Şimdilik 2 olsun",
    "2 olsun, şimdilik", "2 olsun ama, geçici olarak", "1 olsun, ikinci için fiyat ne olur?",
    "2 olsun ama, sonra değişebilir", "2 olsun ama, ya beğenmezsek?", "2 olsun ama, müşteri ne der bilmem",
    "2 olsun ama, hâlâ aklımız karışık", "2 olsun ama, aklımız 3'te",
    "2 olsun, fiyata göre rengi ve çatıyı sonra seçeriz", "2 olsun, fiyata göre renk ve çatı sonra belli olur",
    "2 olsun, bütçeye göre kaplamayı ve modeli sonra konuşuruz", "2 olsun, hangisi daha dayanıklı, karda mı rüzgarda mı?",
    "2 olsun, hangisi daha iyi, birincide mi ikincide mi?", "2 olsun, kararı müşteri kapora günü verecek",
    "2 olsun, son kararı müşteri imza sırasında verecek", "2 olsun, kararı müşteri teslimattan önce verecek",
    "2 olsun, karar yarın netleşecek", "2 olsun, karar o zaman belli olur", "2 olsun, müşterinin eşi de görsün",
    "1 olsun, müşteri bir bakar"])
def test_hakem21_simdilik_baglac_ve_erteleme_sorulur(tmp_path, metin):
    """Tur 21: Y1 (gerileme) bağlaçtan sonraki "şimdilik" r01 onayını kaydediyordu; Y2 (önceden var) "şimdilik" ve "geçici olarak" seçimi
    geçici kılar; Y3 (önceden var) "ikinci için" setin seçeneğini anar. O1: sondaki bağlaç, ardındaki parça çatı seçimi ya da plan isteği
    değilse kararsızlıktır. O2: göre bağında ertelemenin nesnesinde çatı ya da setin seçeneğini anan söz varsa erteleme çatınındır. O3:
    ayrık soruda bulunma ekli söz (planın yeri ve çatı dışı konu dışında) setin seçeneği ya da ölçütüdür. O4: karar penceresi zaman
    sözündeki iş adında bitmez. Önceden var: "netleşecek", "belli olur" verilmiş karar değildir; "eşi de görsün", "müşteri bir bakar"
    kararı erteler. Seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, ilk önce kaporayı mı yatıralım?", "2 olsun, ilk başta ölçü mü alınacak?", "2 olsun, ilk hafta gelebilir misiniz?",
    "2 olsun, ilk ay mı başlar?", "2 olsun, ilk iş kapora mı?", "2 olsun, ilk yapılacak iş ne, kapora mı?",
    "2 olsun, ilk sorum montaj dahil mi?", "2 olsun, ikinci el malzeme mi kullanıyorsunuz?",
    "2 olsun, başka yapılacak bir şey var mı?", "2 olsun, başka alınacak bir şey var mı?",
    "2 olsun, başka olması gereken bir şey var mı?", "2 olsun, başka nasıl ödeme seçenekleri var?",
    "2 olsun, ödeme açısından hangi seçenekler var?", "2 olsun, montaj bakımından hangi seçenekler var?",
    "2 olsun, montaj için hangi seçenekler var?", "2 olsun, nakliye için başka seçenek var mı?",
    "2 olsun, kapora yatırırsak ne zaman teslim olur?", "2 olsun, ödemeyi taksitle yaparsak faiz olur mu?",
    "2 olsun, sözleşmeyi imzalarsak ne zaman başlarsınız?", "2 olsun, manzaraya göre geniş cam isteriz",
    "2 olsun, iklime göre kalın yalıtım isteriz", "2 olsun, müşteri teslim tarihini soracak", "2 olsun, müşteri fiyatı soracak",
    "2 olsun, montajı ustamız yapacak, müşteri de gelip görecek", "2 olsun, kararı o zaman vermiştik",
    "2 olsun, kararı o zaman almıştık", "Peki ama, 2 olsun"])
def test_hakem21_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 21 (O5–O11, gerileme): çatı dışı sıra sözü ("ilk önce", "ilk hafta", "ilk iş", "ikinci el"), sıfat-fiil + belirsiz ad ("başka
    yapılacak bir şey"), konunun varlık sorusu ("ödeme açısından hangi seçenekler var?", "montaj için başka seçenek var mı?"), bizim
    işimizin koşulu ("kapora yatırırsak"), adla "isteriz" ("geniş cam isteriz"), nesneli müşteri fiili ("müşteri fiyatı soracak") ve
    geçmiş karar ("o zaman vermiştik") açık seçimi soruya çevirmez: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", ["2 olsun ama, bir isteğimiz var: yatak odası 2 penceresi 120x180 olsun",
                                   "2 olsun ama, ricamız şu: yatak odası 2 penceresi 120x180 olsun"])
def test_hakem21_istek_haberi_secimi_bozmaz(tmp_path, metin):
    """Tur 21 ara gerileme: bağlacın ardındaki parça isteği haber veriyorsa ("bir isteğimiz var:") bir sonraki parça da okunur; plan
    isteği seçimi bozmaz: r02 çatı ve istekle."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **_Y2)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



# ── İE-42 · geometri hakemi yirmi ikinci tur (15 Kasım 2026 öğle) ──────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun, ikinci seçilen bir çatı olur mu?", "1 olsun, başka nasıl bir çatı olabilir?", "1 olsun, ikinci olan çatı nasıl?",
    "2 olsun, başka seçilecek bir çatı var mı?", "2 olsun, başka nasıl bir seçenek var?",
    "1 olsun ama, çatı ne olacak bilmiyoruz", "1 olsun ama, çatı olsun mu bilmiyoruz", "1 olsun ama, çatı kalsın mı bilmiyoruz",
    "1 olsun ama, evin kendi çatısı kalsın mı emin değiliz", "1 olsun ama, çatı seçtik mi emin değilim", "1 olsun ama, çatı sonra olacak",
    "1 olsun ama, çatıyı sonra seçelim", "1 olsun fakat, çatı ne olacak bilmiyoruz",
    "Evin kendi çatısı olsun ama, çatı ne olacak bilmiyoruz", "2 olsun ama, kırma olsun mu bilemedik",
    "2 olsun ama, çatı ne olacak henüz belli değil", "2 olsun ama, salon için müşteri ne der bilmiyorum",
    "2 olsun ama, mutfak yeri değişebilir", "2 olsun ama, verandayı sonra konuşuruz", "2 olsun ama, veranda olsun mu bilemedik",
    "1 olsun, çatı ne olacak bilmiyoruz", "1 olsun, ne olacak bilmiyoruz", "1 olsun, uygun mu bilemedik", "1 olsun, çatı sonra olacak",
    "1 olsun, çatıyı sonra seçelim", "1 olsun. Ama çatı ne olacak bilmiyoruz", "2 olsun, müşteri ne der bilmiyoruz",
    "2 olsun, müşteri beğenir mi bilmiyoruz", "2 olsun, bu mu olur emin değilim", "1 olsun, şimdilik iyi",
    "1 olsun, şimdilik iyi görünüyor"])
def test_hakem22_cekince_ve_dolayli_soru_sorulur(tmp_path, metin):
    """Tur 22: Y1 (gerileme) sıfat-fiil ya da "nasıl" + "bir" + setin adı ("başka nasıl bir çatı") setin seçeneğidir; Y2 (tur 20'den beri)
    bağlacın ardındaki parça çatıyı ansa da soru, kararsızlık, erteleme ya da olasılık taşıyorsa ("çatı ne olacak bilmiyoruz", "çatıyı
    sonra seçelim", "mutfak yeri değişebilir") bağlacın kararsızlığını kaldırmaz; Y3 (önceden var) dolaylı soru ("ne olacak bilmiyoruz",
    "uygun mu bilemedik") ve çatıyı anan erteleme ("çatı sonra olacak") kararsızlıktır; Y4 (önceden var) "şimdilik iyi" seçimi geçici
    kılar. r01 onayı ya da r02 kaydediliyordu: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "1 olsun ama, isteğimiz değişebilir, yatak odası 2 penceresi 120x180 olsun",
    "1 olsun ama, bir isteğimiz olabilir, yatak odası 2 penceresi 120x180 olsun",
    "1 olsun ama, ricamız şu, belki yatak odası 2 penceresi 120x180 olur"])
def test_hakem22_istek_cekincesi_sorulur(tmp_path, metin):
    """Tur 22 (Y2, tur 21'den beri): isteği haber veren parça ya da istek çekince taşıyorsa ("isteğimiz değişebilir", "belki") bağlacın
    kararsızlığı kalır: seçim sorulur (r02 istekle çiziliyordu)."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger", **_Y2))


@pytest.mark.parametrize("metin", [
    "2 olsun, fiyata göre değişiklik isteriz", "2 olsun, fiyata göre başka bir şey isteriz", "2 olsun, bütçeye göre çatıyı isteriz",
    "2 olsun, müşterinin cevabına göre değişiklik isteriz", "2 olsun, bütçeye göre değişiklik isteyeceğiz",
    "2 olsun, duruma göre başka çatı isteriz", "2 olsun, fiyata göre rengi ve seçeneği sonra seçeriz",
    "2 olsun, fiyata göre rengi ve çatıyı isteriz",
    "2 olsun, sözleşmeyi imzalarsak çatıyı değiştirebilir miyiz?", "2 olsun, kapora yatırırsak çatı değişebilir mi?",
    "2 olsun, imzalarsak sonra vazgeçebilir miyiz?", "2 olsun, kapora verirsek plan değişebilir mi?",
    "2 olsun, ödemeyi yaparsak çatı kesinleşir mi?",
    "2 olsun, fiyat açısından başka seçenek var mı?", "2 olsun, kalite açısından başka seçenek var mı?",
    "2 olsun, fiyat için hangi seçenekler var?",
    "2 olsun, müşteri kapora günü bakacak", "2 olsun, müşteri imzadan önce bir daha bakacak", "2 olsun, müşteri yarın gelip bakacak",
    "2 olsun, müşteri fiyatlara bakacak", "2 olsun, müşteri kaporadan sonra düşünecek",
    "2 olsun, müşteri önümüzdeki hafta sonuna kadar planı bir daha inceleyecek", "2 olsun, eşi de gelip görsün",
    "2 olsun, müşteri montaj öncesi bir daha görsün",
    "2 olsun, karar yarın belli", "2 olsun, karar yarın netleşiyor", "2 olsun, karar yarın netleşmiş olur", "2 olsun, geçici seçim"])
def test_hakem22_kosul_erteleme_ve_olcut_sorulur(tmp_path, metin):
    """Tur 22: O1 (gerileme) göre bağında "isteriz" yalnız ölçülü, planın yerini anan ya da evin sabit özelliğine dayanan istekte isteğin
    fiilidir ("fiyata göre değişiklik isteriz" erteler); O2 (gerileme) bizim işimizin koşulu çatıyı ya da planı değiştirme, vazgeçme
    ve kesinleşme sorusunda süreç sorusu değildir; O3 (gerileme) fiyat ve kalite ölçüttür; O4 (gerileme) müşteri fiilinin nesne kuralı
    yalnız sorma ve konuşmada, "gelip" yalnız "de gelip görecek"te; önceden var: "netleşiyor", yüklemsiz "belli" ve "-miş olur"
    verilmiş karar değildir, "geçici seçim" seçimi geçici kılar. Onaylanabilir r02 çiziliyordu: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, şimdilik sorumuz yok", "2 olsun, şimdilik bir değişiklik yok", "2 olsun, şimdilik ilave istek yok",
    "2 olsun, şimdilik arsada elektrik yok", "2 olsun, müşteri şimdilik yurt dışında", "2 olsun, ev geçici olarak kullanılacak",
    "2 olsun, şantiyede geçici olarak kalınacak", "2 olsun, başka yapılması gereken bir şey var mı?",
    "2 olsun, başka alınması gereken bir şey var mı?", "2 olsun, başka yapılacak işlem var mı?",
    "2 olsun, başka yapılması gerekenler neler?", "2 olsun, hangisi daha uygun, kasımda mı aralıkta mı teslim?",
    "2 olsun, hangisi daha hızlı, fabrikada mı sahada mı montaj?",
    "2 olsun, kararımızı verdik teslim tarihini siz söyleyeceksiniz", "2 olsun, kararı verdik ödeme günü belirlenecek",
    "2 olsun, başka uygun gün var mı?"])
def test_hakem22_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 22: O5 (gerileme) "şimdilik" kapanışta, "yok" ve olumsuz istekte ve başka öznenin durumunda, "geçici olarak" seçim dışı
    işte seçimi geçici kılmaz; O6 (tur 20'den beri) ad-fiil + "gereken" ve "işlem" sıra sözünü sıfat yapar; O7 (gerileme) bulunma
    ekli iki seçenekten sonra konu adı ayrık sorudur; O8 (gerileme) geçmiş karar fiili karar penceresini bitirir; önceden var: "başka
    uygun gün". r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", ["1 olsun, şimdilik ekstra bir isteğimiz yok", "1 olsun, şimdilik değişiklik istemiyoruz",
                                   "1 olsun, şimdilik sağ olun", "1 olsun, şimdilik saygılar", "1 olsun, şimdilik hepsi bu",
                                   "1 olsun, şimdilik görüşmek üzere"])
def test_hakem22_acik_onay_soruya_donmez(tmp_path, metin):
    """Tur 22 (O5, gerileme): kapanıştaki "şimdilik" evin çatısının onayını bozmaz: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("metin, al", [
    ("2 olsun. Ancak, kapıdan girince soldaki yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, kar yüküne göre güçlendirme isteriz", {}), ("2 olsun ama, salona bakan yatak odası 2 penceresi 120x180 olsun", _Y2)])
def test_hakem22_ara_gerileme_secimi_bozmaz(tmp_path, metin, al):
    """Tur 22 ara gerilemeleri: bağlacın ardındaki istekte betim zamanı ("kapıdan girince soldaki …") ve "bakan" çekince değildir; "kar
    yüküne göre … isteriz" evin sabit özelliğine dayanan istektir: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


# ── İE-42 · geometri hakemi yirmi üçüncü tur (15 Kasım 2026 öğleden sonra) ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun, müşteri şimdilik razı", "1 olsun, ama şimdilik müşteri razı", "Evin kendi çatısı kalsın, müşteri şimdilik razı",
    "PA-06 olsun, müşteri şimdilik razı", "2 olsun, müşteri şimdilik kabul etti", "2 olsun, müşteri şimdilik ikna",
    "3 olsun, müşteri şimdilik kabul etti", "2 olsun, şimdilik görüşümüz bu", "2 olsun, şimdilik sağlam görünüyor",
    "1 olsun, müşteri onaylasın", "1 olsun, bir de müşteri onaylasın", "1 olsun ama, çatı olsun da müşteri onaylasın",
    "1 olsun, çatıyı müşteri seçecek", "1 olsun, çatıyı müşteri seçsin", "1 olsun, müşteri seçecek",
    "Evin kendi çatısı olsun, çatıyı müşteri seçecek", "1 olsun, çatı müşteriye kalsın", "1 olsun, çatı seçimi müşteriye kalsın",
    "1 olsun, çatı seçimi müşterinin", "1 olsun ama, çatı müşteriye kalsın", "1 olsun, karar için müşterinin onayı lazım",
    "2 olsun, çatı seçimini müşteri yapacak", "2 olsun, çatı müşteriyle netleşecek", "2 olsun, çatı belli olacak",
    "2 olsun, çatı kesinleşecek", "2 olsun, karar için müşterinin bir daha bakması lazım", "2 olsun, karar için eşinin de görmesi lazım"])
def test_hakem23_musteri_onayi_ve_secimi_sorulur(tmp_path, metin):
    """Tur 23: Y1 (gerileme) müşterinin geçici rızası ("müşteri şimdilik razı / kabul etti") ve önekle kapanış sanılan söz ("şimdilik
    görüşümüz bu", "sağlam görünüyor") seçimi geçici kılar; Y2 (önceden var) müşterinin onayını ya da seçimini bekleyen söz ("müşteri
    onaylasın", "çatıyı müşteri seçecek", "çatı müşteriye kalsın", "çatı seçimi müşterinin", "müşterinin onayı lazım", "çatı
    kesinleşecek") kararı erteler. r01 onayı ya da r02 kaydediliyordu: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "1 olsun, kalsın mı?", "1 olsun, bu mu olsun?", "1 olsun, bu olsun mu?", "1 olsun, evin kendi çatısı mı kalsın?",
    "1 olsun, çatı böyle mi kalsın?", "1 olsun, şimdilik kalsın mı?", "2 olsun, böyle mi olsun?", "1 olsun, emin miyiz?",
    "2 olsun, kararımız doğru mu?", "2 olsun, müşteri ne der acaba?", "2 olsun, sizce müşteri beğenir mi?",
    "2 olsun, sonra değiştirsek olur mu?", "2 olsun, geçici olarak mı seçsek?", "2 olsun, çatı olur mu ki?",
    "2 olsun, karar verildi ama değişebilir", "2 olsun, kararı verdik ama müşteri yarın değiştirebilir",
    "1 olsun, karar verildi ama değişebilir", "2 olsun, değişebilir", "2 olsun, belki değişir", "2 olsun, geçicisi de olur",
    "1 olsun ama, çatı olacak inşallah"])
def test_hakem23_secim_sorusu_ve_degisiklik_sorulur(tmp_path, metin):
    """Tur 23: Y3 (önceden var) sayısız seçim sorusu ("kalsın mı?", "bu mu olsun?", "emin miyiz?", "müşteri ne der acaba?") seçimin
    kendisini sorar; O9 (gerileme) geçmiş karar fiilinden sonra gelen "değişebilir" ve konusuz olasılık ("2 olsun, belki değişir")
    kararsızlıktır; "geçicisi de olur" (ara gerileme) seçimi geçici kılar; bağlaçtan sonraki "inşallah" (önceden var) çekincedir. r01 onayı ya da onaylanabilir r02 kaydediliyordu: seçim
    sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin, al", [
    ("2 olsun, teslim ne zaman olur bilmiyoruz", {}), ("2 olsun, montaj kaç gün sürer bilemiyoruz", {}),
    ("2 olsun, nakliye ücreti ne kadar bilmiyoruz", {}), ("2 olsun, montaj ekibi kaç kişi gelir bilmiyorum", {}),
    ("2 olsun, fiyat kesin değil mi?", {}), ("2 olsun, teslim tarihi belli değil mi?", {}),
    ("2 olsun, karar sonrası teslim ne kadar sürer?", {}), ("2 olsun, karardan sonra kaporayı ne zaman yatıralım?", {}),
    ("2 olsun, karar sonrası ne yapmamız gerekiyor?", {}), ("2 olsun, karar aşamasında başka ne lazım?", {}),
    ("2 olsun, kararı onayla mı bildireceğiz?", {}),
    ("2 olsun ama, salondan sonra mutfak gelsin", {}), ("2 olsun ama, banyo yatak odasından sonra olsun", {}),
    ("2 olsun ama, girişten sonraki ilk oda salon olsun", {}), ("2 olsun ama, salonun penceresi kapının sonrasında olsun", {}),
    ("2 olsun ama, banyoya zorunlu olarak pencere eklensin", {}), ("2 olsun ama, mutfak penceresi zor açılıyor, 120x120 olsun", {}),
    ("2 olsun ama, bunu belki söylemiştik: yatak odası 2 penceresi 120x180 olsun", _Y2),
    ("2 olsun, kapora yatırırsak çatı malzemesi ne zaman gelir?", {}), ("2 olsun, kapora yatırırsak hangi ödeme seçenekleri var?", {}),
    ("2 olsun, kapora yatırırsak montaj tarihini seçebilir miyiz?", {}),
    ("2 olsun, kaporayı yatırırsak kesin planı ne zaman gönderirsiniz?", {}),
    ("2 olsun, ödemeyi yaparsak teslim tarihi değişir mi?", {}), ("2 olsun, kaporayı yatırırsak bize ne zaman dönersiniz?", {}),
    ("2 olsun, kapora yatırırsak sipariş kesinleşir mi?", {}),
    ("2 olsun, müşterinin arsasına ustamız yarın bakacak", {}), ("2 olsun, müşteri için usta yarın zemine bakacak", {}),
    ("2 olsun, müşteri kaporayı yatırdı ekip yarın arsaya bakacak", {}), ("2 olsun, müşteri memnun ve ustalar yarın gelip bakacak", {}),
    ("2 olsun, kar yüküne göre ek kolon isteriz", {}), ("2 olsun, soğuğa göre yalıtım isteriz", {}),
    ("2 olsun, nem oranına göre havalandırma isteriz", {}), ("2 olsun, kara göre güçlendirme isteriz", {}),
    ("2 olsun, geçici elektrik lazım", {}), ("2 olsun, geçici depo da isteriz", {}),
    ("2 olsun, çatıyı sonra değiştirmeyiz", {}), ("2 olsun, çatı sonradan değişmeyecek", {}),
    ("2 olsun, başka nasıl bir marka boya var?", {}), ("2 olsun, başka nasıl bir opsiyon var ödemede?", {}),
    ("2 olsun, müşteri de onayladı", {}), ("2 olsun, rengi müşteri seçecek", {}), ("2 olsun, emin misiniz teslim kasımda mı?", {}),
    ("2 olsun, şimdilik sağlıcakla kalın", {})])
def test_hakem23_acik_secim_soruya_donmez(tmp_path, metin, al):
    """Tur 23 (bu turun gerilemeleri): O1 konusu belli bilgi ve süreç sorusu ("teslim ne zaman olur bilmiyoruz", "fiyat kesin değil
    mi?", "karar sonrası …", "karar aşamasında …"); O2 planın sırasını anlatan istek ("salondan sonra", "zorunlu", haberdeki "belki");
    O3 iş koşullu soruda çatının konusu ya da konulu değişiklik; O4 başka öznenin fiili; O5 somut ek istek ve sabit gerekçe; O6 "geçici"
    + ad; O7 olumsuz fiil; O8 genel set adından sonra konu; ara gerileme "şimdilik sağlıcakla kalın" kapanıştır. Açık seçimdir: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger", **al)
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", ["1 olsun, teslim ne zaman olur bilmiyoruz", "Evin kendi çatısı olsun, teslim ne zaman olur bilmiyoruz",
                                   "1 olsun, şimdilik sağ olun"])
def test_hakem23_acik_onay_soruya_donmez(tmp_path, metin):
    """Tur 23 (O1, gerileme): konusu belli bilgi sorusu ve kapanış evin çatısının onayını bozmaz: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi yirmi dördüncü tur (15 Kasım 2026 öğleden sonra) ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun, karar veremedik teslim ne zaman?", "1 olsun, karar veremedik fiyat ne kadar?",
    "1 olsun, emin değiliz teslim ne zaman?", "1 olsun, emin değilim fiyat ne kadar?",
    "1 olsun, emin değiliz abi teslim ne zaman?", "1 olsun, henüz emin değiliz teslim ne zaman?",
    "1 olsun, bilemedik teslim ne zaman?", "1 olsun, bilmiyoruz teslim ne zaman?", "1 olsun, kararsızım teslim ne zaman?",
    "1 olsun, kararsız kaldık teslim ne zaman?", "1 olsun, karar müşterinin teslim ne zaman?",
    "1 olsun, son karar müşterinin teslim ne zaman?", "1 olsun, son karar müşterinin fiyat ne olur?",
    "1 olsun, karar sonra teslim ne zaman?", "1 olsun, emin değiliz ustam fiyat ne olur?",
    "1 olsun, ustam karar veremedik ne yapalım?", "Evin kendi çatısı olsun, emin değiliz teslim ne zaman?",
    "PA-06 olsun, karar veremedik fiyat ne kadar?", "2 olsun, karar veremedik teslim ne zaman?",
    "2 olsun, emin değiliz teslim ne zaman?", "2 olsun, kararsızım fiyat ne kadar?",
    "2 olsun, fiyatı görünce karar veririz ne zaman gelir?", "2 olsun, karar veremedik ustam ne yapalım?",
    "3 olsun, emin değiliz teslim ne zaman?", "1 olsun, fiyatı görünce karar veririz ne zaman gelir?",
    "1 olsun, teslime göre karar veririz?", "1 olsun, fiyatı görünce karar veririz, ne zaman gelir?",
    "1 olsun, montajı görüp mü karar versek?", "1 olsun, emin değiliz, teslim ne zaman?",
    "1 olsun, karar veremedik, fiyat ne kadar?"])
def test_hakem24_kararsizlik_sorulur(tmp_path, metin):
    """Tur 24: Y1 (tur 23'ün gerilemesi) konu adı taşıyan tek soru cümlesindeki kararsızlık ("karar veremedik teslim ne zaman?",
    "emin değiliz fiyat ne kadar?", "karar müşterinin …", "fiyatı görünce karar veririz ne zaman gelir?") ve "ustam" hitabı. r01 onayı ya
    da onaylanabilir r02 kaydediliyordu (iki biçim kayıtsız cevap alıyordu): seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "1 olsun, olur mu?", "1 olsun, tamam mı?", "1 olsun, uygun mu?", "1 olsun, iyi mi?", "1 olsun, bu mu iyi?",
    "1 olsun, böyle mi yapalım?", "1 olsun, iyi bir seçim mi?", "1 olsun, bu çatı iyi mi?", "1 olsun, yeterli mi?",
    "2 olsun, olur mu?", "2 olsun, tamam mı?", "2 olsun, uygun mu?", "2 olsun, ne dersiniz?", "2 olsun, böyle mi yapalım?",
    "2 olsun, sonra değiştirebilir miyiz?", "2 olsun, fiyat açısından bu mu olsun?",
    "2 olsun, kapora yatırırsak teslime kadar değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak montaja kadar değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak sipariş sonrası değiştirebilir miyiz?",
    "2 olsun, ödemeyi yaparsak teslimden önce değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak montaj gününe kadar değişiklik yapabilir miyiz?",
    "2 olsun, karardan sonra değiştirebilir miyiz?", "1 olsun, ne dersiniz?", "1 olsun, mantıklı mı?",
    "1 olsun, değişebilir mi?", "1 olsun, sonra değiştirebilir miyiz?", "1 olsun, bu olsa olur mu?",
    "1 olsun, kapora yatırırsak montaja kadar değiştirebilir miyiz?", "1 olsun, karardan sonra değiştirebilir miyiz?"])
def test_hakem24_secim_sorusu_sorulur(tmp_path, metin):
    """Tur 24: Y2 (önceden var) seçimin kendisini soran söz ("olur mu?", "tamam mı?", "uygun mu?", "ne dersiniz?", "fiyat açısından bu
    mu olsun?"); O7 (gerileme) zaman sınırlı değişiklik sorusu ("kapora yatırırsak montaja kadar değiştirebilir miyiz?"); O9
    "karardan sonra değiştirebilir miyiz?". Onay ya da onaylanabilir r02 kaydediliyordu (bazı "1 olsun" biçimleri kayıtsız cevap
    alıyordu): seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "1 olsun, çatıyı müşteri seçiyor", "1 olsun, müşteri onaylar", "1 olsun, müşteriye kalsın",
    "1 olsun, çatı müşterinin tercihine kalsın", "1 olsun, çatı müşterinin onayına kalsın", "2 olsun, çatıyı müşteri belirler",
    "2 olsun, çatı müşterinin kararı", "2 olsun, müşteri dün aradı yarın bakacak",
    "2 olsun, müşteri planı gördü bir daha bakacak", "2 olsun, müşteri arsayı gördü çatıya da bakacak",
    "2 olsun, müşteri aradı tekrar düşünecek", "3 olsun, müşteri baktı yine bakacak", "2 olsun, müşteri geldi ve bakacak",
    "2 olsun, müşteri gelecek ve bakacak", "2 olsun, müşteri memnun ve bir daha bakacak",
    "2 olsun, müşteri ustayla birlikte bakacak", "2 olsun, müşteri mühendisine danışacak",
    "2 olsun, müşteri firmasıyla konuşacak", "2 olsun, müşteri bizim teklife bakacak", "2 olsun, müşterinin oğlu da bakacak",
    "2 olsun, müşterinin ortağı da görsün", "2 olsun ama, odalar sonra netleşsin",
    "2 olsun ama, pencere ölçüleri sonra belirlensin", "2 olsun ama, mutfak yeri sonra kesinleşsin",
    "2 olsun ama, banyo sonra konuşulsun", "2 olsun ama, pencereler sonra değişsin", "2 olsun ama, odaları sonra belirleyin",
    "2 olsun ama, salonu sonra çatıyla birlikte değiştirin", "2 olsun, karar sonraki hafta",
    "2 olsun, karar sonraki hafta mı?", "2 olsun, müşteri karar aşamasında", "2 olsun, müşteri şimdilik harika dedi",
    "2 olsun, müşteri şimdilik mutlu", "2 olsun, müşteri elemanlarıyla görüşecek", "1 olsun, müşteri dün aradı yarın bakacak",
    "1 olsun, müşteri mühendisine danışacak", "1 olsun ama, odalar sonra netleşsin", "1 olsun, müşteri karar aşamasında",
    "1 olsun, karar sonraki hafta", "1 olsun, kesin karar sonraki görüşmede", "2 olsun, müşteri şimdilik sıcak bakıyor",
    "1 olsun, müşteri şimdilik harika dedi", "1 olsun, müşteri çatıyı belirler", "1 olsun, çatı müşterinin kararı",
    "1 olsun, çatıyı müşteriye bırakıyoruz", "1 olsun, çatı tercihi müşterinin"])
def test_hakem24_musteri_ve_erteleme_sorulur(tmp_path, metin):
    """Tur 24: Y3 (önceden var) seçimi müşteriye bırakan söz ("çatıyı müşteri seçiyor", "müşteri onaylar", "müşteriye kalsın", "çatı
    müşterinin tercihine kalsın", "çatı müşterinin kararı"); O6 (gerileme) müşterinin araya geçmiş fiil, "ve", başka kişi ya da nesne
    giren ertelemesi ("müşteri dün aradı yarın bakacak", "müşteri mühendisine danışacak", "müşterinin oğlu da bakacak"); O8 (gerileme)
    bağlaçtan sonra planın ertelenmesi ("odalar sonra netleşsin"); O9 (gerileme) kararın zamanı ("karar sonraki hafta", "müşteri karar
    aşamasında"); müşterinin geçici rızası ("şimdilik harika dedi"). Seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, fatura şirkete mi olsun?", "2 olsun, fatura şahıs adına mı olsun?", "2 olsun, PDF mi olsun?",
    "2 olsun, randevu salı mı olsun?", "2 olsun, keşif yarın mı olsun?", "2 olsun, kurulum hafta sonu mu olsun?",
    "2 olsun, iletişim WhatsApp'tan mı olsun?", "2 olsun, adres İzmir mi olsun?", "2 olsun, zemin beton mu olsun?",
    "2 olsun, cephe beyaz mı olsun?", "2 olsun, cumartesi olsa olur mu?", "2 olsun, doğru mu anladım, teslim kasım?",
    "2 olsun, adres doğru mu?", "2 olsun, ölçüler doğru mu?", "2 olsun, IBAN doğru mu?",
    "2 olsun, kargo firmasından emin misiniz?", "2 olsun, müşteri razı ne zaman başlarız?",
    "2 olsun, müşteri beğendi ne zaman başlıyoruz?", "2 olsun, müşterinin eşi de beğendi ne zaman başlarız?",
    "2 olsun, müşteri kabul etti ne yapmamız gerekiyor?", "2 olsun, müşteri onayladı ne yapalım?",
    "2 olsun, müşteri ne zaman gelmek ister?", "2 olsun, müşteri derhal başlamak istiyor ne zaman başlarız?",
    "2 olsun, müşteri dere kenarında sorun olur mu?", "2 olsun, çatıya güneş paneli koysak olur mu?",
    "2 olsun, çatıya kar tutucu olur mu?", "2 olsun, kapı sağda mı olsun?", "2 olsun, müşteri ne zaman gelsin?",
    "2 olsun, sözleşme şirket adına mı olsun?", "2 olsun, tarih değişebilir", "2 olsun, gün değişebilir",
    "2 olsun, randevu değişebilir", "2 olsun, adresimiz değişebilir", "2 olsun, kişi sayısı değişebilir",
    "2 olsun, hava durumu değişebilir", "2 olsun, belki tarih değişir", "2 olsun, ama keşif tarihi değişebilir",
    "2 olsun, montaj günü değişebilir", "2 olsun, fiyatlar değişebilir mi?", "2 olsun, ev geçici olarak 6 ay kullanılacak",
    "2 olsun, ev geçici bir süre kullanılacak", "2 olsun, şantiyede geçici bir süre kalacağız",
    "2 olsun, montajdan önce müşterinin zemine bakması lazım", "2 olsun, teslimde müşterinin malzemeyi görmesi lazım",
    "2 olsun onaylıyoruz gereken neyse yapın", "Çatı 2 olsun, müşteri böyle seçti", "2 olsun, montajı müşteri yapacak",
    "2 olsun, müşterinin arsasına ustamız yarın bakacak", "2 olsun, müşteri kaporayı yatırdı ekip yarın arsaya bakacak",
    "2 olsun, müşteri memnun ve ustalar yarın gelip bakacak", "2 olsun, müşteri için usta yarın zemine bakacak",
    "2 olsun, müşterinin istediği gibi ekip montajdan önce zemine bakacak", "2 olsun, müşterinin arsasını ekip yarın görecek",
    "2 olsun, müşteri kapora yatırdı bizim usta da zemine bakacak", "2 olsun, sevkiyat pazartesi mi olsun?",
    "2 olsun, iskele bizden mi olsun?", "2 olsun, yalıtım taşyünü mü olsun?", "2 olsun, keşif yarın olsa olur mu?",
    "2 olsun, telefon numarası doğru mu?", "2 olsun, dogru mu yazdım adresi?", "2 olsun, ödeme nakit mi olsun?",
    "2 olsun, müşteri ne iş yapıyor diye sormuştunuz", "2 olsun, geçici olarak 2 yıl kalacağız",
    "2 olsun, geçici 6 ay kullanacağız", "Çatı 2 olsun, eşi de onayladı"])
def test_hakem24_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 24 (bu turun gerilemeleri): O1 çatı dışı plan ve süreç sorusu ("fatura şirkete mi olsun?", "adres doğru mu?", "müşteri
    beğendi ne zaman başlıyoruz?", "çatıya güneş paneli koysak olur mu?"); O2 çatı dışı "değişebilir" ("tarih değişebilir", "belki
    tarih değişir"); O3 süreli "geçici" ("ev geçici olarak 6 ay kullanılacak"); O4 başka işin gereği ("montajdan önce müşterinin zemine
    bakması lazım"); O5 "onaylıyoruz gereken neyse yapın"; kişiyi anan açık seçim ("müşteri böyle seçti", "montajı müşteri yapacak") ve
    başka öznenin fiili. Açık seçimdir: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", [
    "1 olsun, şimdilik eyvallah", "1 olsun, şimdilik sağ olun", "1 olsun, şimdilik teşekkürler",
    "Evin kendi çatısı kalsın, müşterinin de isteği bu", "1 olsun, şimdilik tşk", "1 olsun, şimdilik selamlar",
    "1 olsun, müşteri seçti", "1 olsun, müşteri onayladı"])
def test_hakem24_acik_onay_soruya_donmez(tmp_path, metin):
    """Tur 24: kapanış sözü ("şimdilik eyvallah / tşk / selamlar", önceden soruluyordu) ve müşterinin geçmiş onayı ("müşteri seçti",
    "müşterinin de isteği bu") evin çatısının onayını bozmaz: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("metin", [
    "1 olsun, olur mu abi?", "1 olsun, olur mu hocam?", "1 olsun, tamam mı ustam?", "1 olsun, tamam mı kardeşim?",
    "1 olsun, uygun mu efendim?", "1 olsun, olur mu ya?", "1 olsun, olur mu peki?", "1 olsun, peki olur mu?",
    "1 olsun, uygundur değil mi?", "1 olsun, müşteriye uygun mu?", "1 olsun, müşteri için iyi mi?", "1 olsun, bu çatı bize uygun mu?",
    "1 olsun, bizim için iyi mi?", "1 olsun, sizin için de olur mu?", "1 olsun, size de uyar mı?", "2 olsun, olur mu abi?",
    "2 olsun, tamam mı hocam?", "2 olsun, bize uygun mu?", "1 olsun, sorun olur mu?", "1 olsun, olur mu yav?", "1 olsun, makul mü?",
    "1 olsun, uygun düşer mi?", "2 olsun, fikrimiz değişebilir", "2 olsun, müşterinin fikri değişebilir"])
def test_hakem24_hitapli_secim_sorusu_sorulur(tmp_path, metin):
    """Tur 24 sonrası (kendi yoklamamızla): seçim sorusundaki hitap ve dolgu ("olur mu abi?", "tamam mı hocam?", "peki olur mu?"),
    kişiye uygunluk ("bize uygun mu?", "müşteri için iyi mi?"), "sorun olur mu?", "makul mü?" seçim sorusudur; "fikrimiz değişebilir"
    kararsızlıktır. Onay ya da onaylanabilir r02 kaydediliyordu (bir
    kısmı kayıtsız cevap alıyordu): seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, kasım uygun mu?", "2 olsun, montaj için cumartesi uygun mu?", "2 olsun, saat 10 uygun mu?", "2 olsun, taksit olur mu?",
    "2 olsun, kredi kartı olur mu?", "2 olsun, KDV dahil mi?", "2 olsun, yarın uygun mu?", "2 olsun, bize de fatura olur mu?",
    "2 olsun, bunu ne zaman gönderirsiniz?", "2 olsun, gerisi müşteriye kalsın"])
def test_hakem24_surec_uygunlugu_soruya_donmez(tmp_path, metin):
    """Tur 24 sonrası (sınır): başka şeyin uygunluğu ("kasım uygun mu?", "taksit olur mu?") seçim sorusu değildir; kalan işi
    müşteriye bırakan söz ("gerisi müşteriye kalsın") çatıyı ertelemez: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", ["1 olsun, tamam abi", "1 olsun abi", "1 olsun hocam, teşekkürler", "1 olsun, uygundur",
                                   "1 olsun, fiyatı uygun mu?"])
def test_hakem24_hitapli_onay_soruya_donmez(tmp_path, metin):
    """Tur 24 sonrası (sınır): soru olmayan hitaplı söz ve fiyat sorusu evin çatısının onayını bozmaz: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi yirmi beşinci tur (15 Kasım 2026 öğleden sonra) ─────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun, ne yapalım bilemedik fiyat ne kadar?", "1 olsun, ne yapalım bilemedik teslim ne zaman?",
    "1 olsun, ne yapalım bilmiyoruz fiyat ne kadar?", "1 olsun, ne diyelim bilemedik teslim ne zaman?",
    "1 olsun, ne olsun bilmiyoruz teslim ne zaman?", "1 olsun, ne seçsek bilemedik teslim ne zaman?",
    "1 olsun, ne seçeceğimizi bilmiyoruz teslim ne zaman?", "1 olsun, nasıl olacak bilmiyoruz teslim ne zaman?",
    "1 olsun, nasıl olur bilmiyoruz fiyat ne kadar?", "1 olsun, ne olur bilmiyorum teslim ne zaman?",
    "1 olsun, ne yapalım emin değiliz teslim ne zaman?", "Evin kendi çatısı olsun, ne yapalım bilemedik teslim ne zaman?",
    "PA-06 olsun, ne yapalım bilemedik fiyat ne kadar?", "2 olsun, ne yapalım bilemedik teslim ne zaman?",
    "2 olsun, ne yapacağımızı bilmiyoruz teslim ne zaman?", "1 olsun, ne zaman karar veririz bilmiyoruz?",
    "1 olsun, ne yapacağız bilmiyoruz fiyat ne kadar?", "1 olsun, ne diyeceğimizi bilemedik fiyat ne kadar?",
    "1 olsun, kararsızız teslim ne zaman?", "1 olsun, emin değiliz fiyat ne kadar?", "1 olsun, fiyat ne kadar ne yapalım bilemedik",
    "2 olsun, karar aşamasındayız", "2 olsun, karar aşamasındayız teslim ne zaman?", "1 olsun, karar aşamasındayım fiyat ne kadar?"])
def test_hakem25_kararsizlik_sorulur(tmp_path, metin):
    """Tur 25: Y1 (önceden var) virgülsüz dolaylı kararsızlık ve bilgi sorusu ("ne yapalım bilemedik fiyat ne kadar?"): kararsızlığın
    kendi soru sözü bilgi sorusunun soru sözü sayılıyordu; artık o sorunun konusu kararsızlık sözünden önce aranır. "karar
    aşamasındayız" (önceden var). r01 onayı ya da onaylanabilir r02 kaydediliyordu: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "1 olsun, olur mu usta?", "1 olsun, tamam mı usta?", "1 olsun, olur mu aga?", "1 olsun, uygun mu aga?", "1 olsun, uygun mu kanka?",
    "1 olsun, olur mu hoca?", "1 olsun, yeter mi?", "1 olsun, bu yeter mi?", "1 olsun, en iyisi bu mu?", "1 olsun, güzel olmuş mu?",
    "1 olsun, iyi olmuş mu?", "1 olsun, hoş olur mu?", "1 olsun, hoş mu?", "1 olsun, süper mi?", "1 olsun, çok iyi değil mi?",
    "1 olsun, harika olur değil mi?", "1 olsun, iyi mi tabi?", "1 olsun, evet mi?", "1 olsun, değil mi?",
    "1 olsun, sorun yok değil mi?", "1 olsun, sorun yok değil mi abi?", "1 olsun, iyi bir tercih mi?", "1 olsun, bu tercih iyi mi?",
    "1 olsun, tercih edelim mi?", "1 olsun, bunu mu tercih edelim?", "1 olsun, seçtiğimiz çatı iyi mi?", "1 olsun, bu plan tamam mı?",
    "1 olsun, onaylayalım mı?", "1 olsun, tamamlayalım mı?", "Evin kendi çatısı olsun, olur mu usta?", "PA-06 olsun, en iyisi bu mu?",
    "2 olsun, olur mu usta?", "2 olsun, en iyisi bu mu?", "2 olsun, yeter mi?", "2 olsun, doğru tercih mi?",
    "2 olsun, tercihimiz doğru mu?", "2 olsun, bize göre bu mu olsun?", "2 olsun, sıkıntı olur mu?", "2 olsun, olur mu Ahmet bey?",
    "2 olsun, sakıncası var mı?", "2 olsun, isabetli mi?", "2 olsun, değil mi?", "2 olsun, bütçeye göre bu mu iyi?",
    "2 olsun, bu iyi mi kötü mü?", "2 olsun, montaj için bu mu olsun?", "1 olsun, olur mu reis?", "1 olsun, olur mu patron?",
    "1 olsun, olur mu efendim?", "1 olsun, olur mu dayı?", "1 olsun, olur mu üstat?", "1 olsun, uygun olur mu sizce?",
    "1 olsun, mantıklı mı?", "1 olsun, mantıklı olur mu?", "1 olsun, iyi fikir mi?", "1 olsun, doğru mu?", "1 olsun, yeterli mi?",
    "1 olsun, iş görür mü?", "1 olsun, olmaz mı?", "1 olsun, kötü mü?", "1 olsun, nasıl olur?", "1 olsun, onaylıyor musunuz?",
    "2 olsun, mantıklı mı?", "2 olsun, iyi fikir mi?", "2 olsun, bu iş olur mu?", "2 olsun, kar için bu mu iyi?",
    "1 olsun, doğru mu seçtik?", "1 olsun, seçtiğimiz doğru mu?"])
def test_hakem25_secim_sorusu_sorulur(tmp_path, metin):
    """Tur 25: Y2 (önceden var) seçim cümlesinin sözüyle kurulan seçim sorusu: hitap ("olur mu usta?", "aga", "kanka", "dayı"), yeterlik
    ve beğeni ("yeter mi?", "en iyisi bu mu?", "hoş mu?"), onay arama ("değil mi?"), seçimin kökü ("iyi bir tercih mi?", "onaylayalım
    mı?", "onaylıyor musunuz?"); O5 (gerileme) doğruluk ve ölçüt ("doğru tercih mi?", "bize göre bu mu olsun?"); "nasıl olur?", "iyi
    fikir mi?". r01 onayı ya da onaylanabilir r02 kaydediliyordu (bir kısmı kayıtsız cevap alıyordu): seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "1 olsun, müşterime kalsın", "1 olsun, müşterimin tercihine kalsın", "1 olsun, müşterilere kalsın",
    "1 olsun, müşterimize bırakıyoruz", "1 olsun, müşterinin onayı da lazım", "2 olsun, müşteri ne der?", "2 olsun, eşi ne der?",
    "2 olsun, eşim ne der?", "2 olsun, sizce müşteri ne der?", "2 olsun, müşterimiz ne der?", "2 olsun, müşteri ne der ki?",
    "2 olsun, müşterim ne der acaba?", "2 olsun, müşterim beğenir mi?", "2 olsun, müşterim razı olur mu?",
    "2 olsun, ev sahibi beğenir mi?", "2 olsun, müşteriler beğenir mi?", "2 olsun, hanımım beğenir mi?", "2 olsun, ailesi beğenir mi?",
    "2 olsun, ama tabi ki değişebilir", "2 olsun, aklımız değişebilir", "2 olsun, müşterinin aklı değişebilir",
    "2 olsun, ama son anda değişebilir", "2 olsun, ama yarın öbür gün değişebilir", "2 olsun, müşterinin bakması gerekecek",
    "2 olsun, müşterinin onayı gerekebilir", "2 olsun, geçici bir süre böyle kalsın", "1 olsun, geçici olarak 6 ay bu çatı kalsın",
    "1 olsun, müşteriye kalsın", "1 olsun, müşterinin takdirine kalsın", "2 olsun, müşteri usta ile birlikte bakacak",
    "2 olsun, müşteri ve usta bakacak", "2 olsun, eşi ve usta bakacak", "2 olsun, müşteri ile usta bakacak",
    "2 olsun, ama müşteri sonra değiştirmek isteyebilir", "1 olsun, karardan sonra müşteri bakacak", "1 olsun, ne dersin?",
    "1 olsun, ne dersiniz?", "2 olsun, ne dersiniz?", "1 olsun, müşterilerimize kalsın", "1 olsun, müşterinin de onayı lazım",
    "1 olsun, müşterinin onayı da gerekiyor", "1 olsun, müşterimin onayı gerek", "1 olsun, eşime kalsın",
    "1 olsun, ev sahibine kalsın", "2 olsun, çatı müşteriye kalsın", "2 olsun, karar müşteriye kalsın",
    "2 olsun, seçim müşterimize kalsın", "2 olsun, son karar müşteriye kalsın", "2 olsun, müşteri ne diyecek?",
    "2 olsun, müşteri ne diyecek acaba?", "2 olsun, müşteri ne düşünür?", "2 olsun, müşteri sever mi?", "2 olsun, eşim kabul eder mi?",
    "2 olsun, ama bu değişebilir", "2 olsun, fikrim değişebilir", "2 olsun, düşüncemiz değişebilir",
    "2 olsun, müşterinin onayı gerekiyor", "2 olsun, müşterinin görmesi gerekir", "2 olsun, müşterinin onayı şart",
    "2 olsun, müşterinin de görmesi lazım", "2 olsun, geçici bir süre için", "1 olsun, eşine kalsın", "2 olsun, ev sahibine kalsın",
    "2 olsun, müşteri eşine danışacak", "1 olsun, müşterinin onayı gerekecek", "1 olsun, müşterinin onayı gerekebilir",
    "1 olsun, müşterinin onayı gerekmekte", "1 olsun, müşterinin bir daha bakması gerekecek",
    "1 olsun, müşterinin de görmesi gerekiyormuş", "1 olsun, müşterinin bakması lazımdı", "1 olsun, eşinin de görmesi gerekecek",
    "1 olsun, ama aklımız değişebilir", "1 olsun, ama kafamız değişebilir", "1 olsun, ama zamanla değişebilir",
    "1 olsun, ama yakında değişebilir", "1 olsun, geçici bir süre bu çatı kalsın", "1 olsun, geçici bir süre bununla idare ederiz",
    "1 olsun, müşteri ne der?", "1 olsun, müşterim beğenir mi?"])
def test_hakem25_musteri_ve_erteleme_sorulur(tmp_path, metin):
    """Tur 25: Y3 (önceden var) iyelikli ve çoğul kişi ("müşterime kalsın", "müşterimin tercihine kalsın", "ev sahibine kalsın") ve araya
    "de" giren gerek ("onayı da lazım"); O1 (gerileme) kişinin görüşü ("müşteri ne der?", "müşterim beğenir mi?", "müşteri sever mi?");
    O2 (gerileme) "aklımız değişebilir", "tabi ki değişebilir"; O3 (gerileme) gerek sözünün çekimi ("gerekecek", "gerekebilir",
    "lazımdı"); O4 (gerileme) "geçici bir süre böyle kalsın"; önceden var: ayrı yazılmış ortaklık ("müşteri usta ile birlikte bakacak",
    "müşteri ve usta bakacak"). Onaylanabilir r02 ya da r01 onayı kaydediliyordu (bir kısmı kayıtsız cevap alıyordu): seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, montaj ne zaman olur emin değiliz?", "2 olsun, tarih değişebilir",
    "2 olsun, kapora yatırırsak ödeme tarihini sonra değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak montaj gününü sonra değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak taksit sayısını sonra değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak kapı rengini sonra değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak montaj tarihini sonradan değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak montaj tarihini teslimden önce değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak montaj tarihini teslimata kadar değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak renk seçimini montajdan önce değiştirebilir miyiz?",
    "2 olsun, kapora yatırırsak teslim tarihini montajdan sonra netleştirebilir miyiz?",
    "2 olsun, sözleşmeyi imzalarsak teslim tarihini daha sonra değiştirebilir miyiz?",
    "2 olsun, ödemeyi yaparsak teslim gününü sonra seçebilir miyiz?",
    "2 olsun, kapora yatırırsak sonra montaj tarihini değiştirebilir miyiz?", "2 olsun, temel müşteriye kalsın",
    "2 olsun, zemin müşteriye kalsın", "2 olsun, mobilya müşteriye kalsın", "2 olsun, iç dekorasyon müşteriye kalsın",
    "2 olsun, elektrik tesisatı müşteriye kalsın", "2 olsun, iskele müşteriye kalsın", "2 olsun, su deposu müşteriye kalsın",
    "2 olsun, kombi müşteriye kalsın", "2 olsun, perdeler müşteriye kalsın", "2 olsun, peyzaj müşteriye kalsın",
    "2 olsun, bahçe düzeni müşteriye kalsın", "2 olsun, beyaz eşya müşteriye kalsın", "2 olsun, öbür işler müşteriye kalsın",
    "2 olsun, bundan sonrası müşteriye kalsın", "2 olsun, tesisat müşteriye bırakıldı", "2 olsun, fayans müşterinin tercihine kalsın",
    "2 olsun, müşteriye bıraktık o da 2 dedi", "2 olsun, müşteriye bıraktık, 2'yi seçti", "2 olsun, renk seçimi müşteriye kalsın",
    "2 olsun, gerisi müşteriye kalsın", "2 olsun, müşteri kaporayı yatırdı muhasebe bakacak",
    "2 olsun, müşteri kaporayı yatırdı bizim çocuklar yarın bakacak", "2 olsun, müşteri kaporayı yatırdı ustam bakacak",
    "2 olsun, müşteri kaporayı yatırdı montaj ekibi bakacak", "2 olsun, müşteri onayladı kardeşim bakacak",
    "2 olsun, müşteri onayladı oğlum gelip bakacak", "2 olsun, müşteri onayladı arkadaşlar bakacak",
    "2 olsun, müşteri onayladı taşeron bakacak", "2 olsun, müşteri şimdilik yurt dışında dedi",
    "2 olsun, müşteri şimdilik ödemeyi nakit yaparız dedi", "2 olsun, müşteri kaporayı yatırdı ve usta bakacak",
    "2 olsun, bizim için yarın uygun mu?", "2 olsun, size uyar mı teslim?", "2 olsun, müşteri için de olur mu indirim?",
    "2 olsun, bunu ne zaman gönderirsiniz?", "2 olsun, böyle mi ödeyeceğiz?", "2 olsun, peki sonra ne olacak?",
    "2 olsun, ödeme böyle mi olsun?", "2 olsun, müşteriye böyle mi söyleyelim?", "2 olsun, bunu mu imzalayalım?",
    "Çatı 2 olsun, müşterinin kararı bu", "2 olsun, karar müşterinindi, verdi", "2 olsun, müşterinin seçimi bu",
    "2 olsun, müşterinin onayı var", "2 olsun, karar sonrası ödeme ne zaman?",
    "2 olsun, ne kadar sürede teslim olur emin değiliz, söyler misiniz?", "2 olsun, teslimat ne zaman olur bilmiyoruz?",
    "2 olsun, çatı rengi müşteriye kalsın", "2 olsun, boya müşteriye kalsın", "2 olsun, kapı rengi müşteriye kalsın",
    "2 olsun, kombi seçimi müşteriye bırakıldı", "2 olsun, müşteri onayladı bizim usta bakacak",
    "2 olsun, müşteri onayladı abim bakacak", "2 olsun, müşteri onayladı babam bakacak", "2 olsun, müşteri onayladı ortağım bakacak",
    "2 olsun, kapora yatırırsak teslimat tarihini ileride değiştirebilir miyiz?",
    "2 olsun, ödemeyi yaparsak montajı bir hafta sonra yapabilir miyiz?",
    "2 olsun, imzalarsak rengi montaja kadar değiştirebilir miyiz?", "2 olsun, fiyat değişebilir", "2 olsun, ödeme günü değişebilir",
    "2 olsun, montaj günü değişebilir", "2 olsun, gün değişebilir", "2 olsun, müşterinin onayına gerek yok",
    "2 olsun, müşteri dedi ki 2 olsun", "2 olsun, müşteri öyle dedi", "2 olsun, iş ne zaman biter?", "2 olsun, işe ne zaman başlarız?",
    "2 olsun, montaj işi ne zaman olur?", "2 olsun, temel işi müşteriye kalsın", "2 olsun, kapı rengi ev sahibine kalsın",
    "2 olsun, müşterinin eşine sorduk o da onayladı", "2 olsun, müşteri eşine danıştı", "2 olsun, montaj usta işi"])
def test_hakem25_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 25 (bu turun gerilemeleri): O6 zaman sözü konudan sonra gelen süreç sorusu ("ödeme tarihini sonra değiştirebilir miyiz?");
    O7 başka bir işi müşteriye bırakan söz ("temel müşteriye kalsın", "fayans müşterinin tercihine kalsın") ve geçmiş zaman ("müşteriye
    bıraktık o da 2 dedi"); O8 başka öznenin fiili ("muhasebe bakacak", "montaj ekibi bakacak", "abim bakacak"); O9 "şimdilik … dedi";
    önceden var: "onayına gerek yok". Sınır: bilgi sorusu ("teslim ne zaman olur bilmiyoruz?"), çatı dışı "değişebilir" ("gün
    değişebilir", "fiyat değişebilir"), çatı dışı süreç sorusu. Açık seçimdir: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", [
    "1 olsun, teslim ne zaman olur bilmiyoruz?", "1 olsun, şimdilik selamlar", "1 olsun, şimdilik eyvallah",
    "1 olsun, fiyat ne kadar olur bilmiyoruz?"])
def test_hakem25_acik_onay_soruya_donmez(tmp_path, metin):
    """Tur 25 (sınır): konusu kararsızlık sözünden önce gelen bilgi sorusu ("teslim ne zaman olur bilmiyoruz?") ve kapanış sözü evin
    çatısının onayını bozmaz: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


# ── İE-42 · geometri hakemi yirmi altıncı tur (15 Kasım 2026 akşam) ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun, seçimi müşteriye bıraktık", "1 olsun, tercihi müşteriye bıraktık", "1 olsun, müşteriye bıraktık",
    "1 olsun, müşterinin tercihine bıraktık", "1 olsun, müşterinin seçimine bıraktık", "1 olsun, müşterinin onayına bıraktık",
    "1 olsun, son seçimi müşteriye bıraktık", "1 olsun, seçimi tamamen müşteriye bıraktık", "1 olsun, seçimi de müşteriye bıraktık",
    "1 olsun, tercihi müşteriye bıraktık bakalım", "Evin kendi çatısı olsun, seçimi müşteriye bıraktık",
    "PA-06 olsun, müşteriye bıraktık", "2 olsun, müşteriye bıraktık", "2 olsun, seçimi müşteriye bıraktık",
    "2 olsun, müşterinin tercihine bıraktık", "1 olsun, abi müşteriye kalsın", "1 olsun, hocam müşteriye kalsın",
    "1 olsun, kardeşim müşteriye kalsın", "1 olsun, ustam müşteriye kalsın", "1 olsun, reis müşteriye kalsın",
    "1 olsun, tabi müşteriye kalsın", "1 olsun, tabii müşteriye kalsın", "1 olsun, ya da müşteriye kalsın",
    "1 olsun, en iyisi müşteriye kalsın", "1 olsun, en iyisi müşterinin tercihine kalsın", "1 olsun, abi müşterinin tercihine kalsın",
    "1 olsun, hocam müşteriye bırakıyoruz", "1 olsun, abi müşteriye bırakıyoruz", "Evin kendi çatısı olsun, abi müşteriye kalsın",
    "2 olsun, abi müşteriye kalsın", "2 olsun, valla müşteriye kalsın", "2 olsun, açıkçası müşteriye kalsın",
    "2 olsun, sonuçta müşteriye kalsın", "2 olsun, o zaman müşteriye kalsın", "2 olsun, gerçi müşteriye kalsın",
    "2 olsun, tabii ki müşteriye kalsın", "2 olsun, şu an için müşteriye kalsın", "2 olsun, yani aslında müşteriye kalsın",
    "2 olsun, bu konu müşteriye kalsın", "2 olsun, her şey müşteriye kalsın", "2 olsun, seçenekler müşteriye kalsın",
    "2 olsun, abi müşterinin tercihine kalsın", "1 olsun, seçimi müşterimize bıraktık", "2 olsun, en son karar müşteriye kalsın",
    "2 olsun, çatı tipi müşteriye kalsın"])
def test_hakem26_birakilan_karar_sorulur(tmp_path, metin):
    """Tur 26: Y1 (gerileme) geçmiş zamanda "bıraktık" ("seçimi müşteriye bıraktık"): kararı müşteride bekletir, ardından müşterinin
    seçimi gelmedikçe ertelemedir; Y2 (gerileme) kişiden önce hitap ya da dolgu ("abi müşteriye kalsın", "en iyisi müşteriye kalsın",
    "valla müşteriye kalsın"): beyaz liste kara listeye döndü, yalnız başka bir işin adı ("temel", "mobilya") kararı o işe bağlar. r01
    onayı ya da onaylanabilir r02 kaydediliyordu: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "1 olsun, okey mi?", "1 olsun, ok mu?", "1 olsun, tmm mı?", "1 olsun, farketmez mi?", "1 olsun, nasıl?", "1 olsun, diyelim mi?",
    "1 olsun, evet mi diyelim?", "1 olsun, geçelim mi?", "1 olsun, kullanalım mı?", "1 olsun, verelim mi?", "1 olsun, geçsin mi?",
    "1 olsun, olacak mı?", "1 olsun, uygulansın mı?", "1 olsun, kullanılsın mı?", "1 olsun, yapılsın mı?", "1 olsun, alınsın mı?",
    "1 olsun, haliyle mi kalsın?", "1 olsun, aynen mi kalsın?", "1 olsun, mevcut hali mi kalsın?", "1 olsun, eski hali mi kalsın?",
    "1 olsun, normal mi kalsın?", "1 olsun, standart mı kalsın?", "1 olsun, ikisi de olur mu?", "1 olsun, ucuz mu?",
    "1 olsun, devam mı?", "1 olsun, devam edelim mi?", "1 olsun, böyle mi devam?", "2 olsun, evet mi diyelim?", "2 olsun, diyelim mi?",
    "2 olsun, geçelim mi?", "2 olsun, kullanalım mı?", "2 olsun, okey mi?", "2 olsun, haliyle mi kalsın?", "2 olsun, ucuz mu?",
    "2 olsun, ikisi de olur mu?", "2 olsun, olur mu kral?", "2 olsun, sence?", "2 olsun, ne düşünüyorsun?",
    "2 olsun, tavsiye eder misiniz?", "1 olsun, sizce?", "1 olsun tamammı", "1 olsun, tamammı?", "1 olsun tamammi",
    "1 olsun tamammıdır", "1 olsun tamammı abi", "evin kendi çatısı tamammı", "1 olsun onaylıyormusunuz", "2 olsun, tamammı"])
def test_hakem26_secim_sorusu_sorulur(tmp_path, metin):
    """Tur 26: Y3 (önceden var) seçim cümlesinin sözleriyle kurulan seçim sorusu ("okey mi?", "diyelim mi?", "mevcut hali mi kalsın?",
    "sence?", "olur mu kral?"): konusu olmayan ve yalnız seçim sözleriyle kurulan soru evin çatısının onayını kaydetmez; Y4 (önceden
    var) bitişik soru eki ("tamammı", "onaylıyormusunuz"). r01 onayı ya da onaylanabilir r02 kaydediliyordu: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "1 olsun, müşterinin onayı ayrıca lazım", "2 olsun, müşterinin onayı mutlaka lazım", "2 olsun, müşterinin onayı kesin lazım",
    "2 olsun, müşterinin onayına ihtiyaç var", "2 olsun, hem müşteri hem usta bakacak", "2 olsun, müşteri de usta da bakacak",
    "2 olsun, müşteri mimarına danışacak", "2 olsun, müşteri mimarla görüşecek", "2 olsun, müşteri mimarıyla bakacak",
    "2 olsun, müşteri mimara soracak", "2 olsun, müşteri mimarlara danışacak", "2 olsun, müşteri yarın mimarıyla gelip bakacak",
    "2 olsun, müşteri mimar arkadaşıyla bakacak", "2 olsun, müşteri mimarisine bakacak", "2 olsun, müşterinin mimarı bakacak",
    "2 olsun, müşterinin ustası bakacak", "2 olsun, müşterinin mühendisi bakacak"])
def test_hakem26_musteri_onayi_ve_danismasi_sorulur(tmp_path, metin):
    """Tur 26: Y5 (önceden var) dolgulu gerek sözü ("onayı ayrıca / mutlaka / kesin lazım", "onayına ihtiyaç var"); O3 (gerileme)
    müşterinin kendi danışması ("müşteri mimarına danışacak", "müşterinin mimarı / ustası bakacak") ve ortak özne ("hem müşteri hem
    usta bakacak"). Onay ya da onaylanabilir r02 kaydediliyordu: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, müşteriye bıraktık o da 2 dedi", "2 olsun, müşteriye bıraktık, 2'yi seçti", "2 olsun, temel müşteriye kalsın",
    "2 olsun, zemin müşteriye kalsın", "2 olsun, çatı rengi müşteriye kalsın", "2 olsun, renk seçimi müşteriye kalsın",
    "2 olsun, gerisi müşteriye kalsın", "2 olsun, kalan işler müşteriye kalsın", "2 olsun, öbür işler müşteriye kalsın",
    "2 olsun, bundan sonrası müşteriye kalsın", "2 olsun, fayans müşterinin tercihine kalsın", "2 olsun, tesisat müşteriye bırakıldı",
    "2 olsun, mobilya müşteriye kalsın", "2 olsun, iç dekorasyon müşteriye kalsın", "2 olsun, beyaz eşya müşteriye kalsın",
    "2 olsun, su deposu müşteriye kalsın", "2 olsun, değiştirip gönderebilir misiniz?", "2 olsun, değiştirip atabilir misiniz?",
    "2 olsun, değiştirip yollayabilir misiniz?", "2 olsun, değiştirip çizebilir misiniz?",
    "2 olsun, değişikliği gönderebilir misiniz?", "2 olsun, değişikliği yapabilir misiniz?", "2 olsun, değişiklik yapabilir misiniz?",
    "2 olsun, değişikliği görebilir miyiz?", "2 olsun, değiştirip gönderebilirsiniz", "2 olsun, değiştirip atabilirsin",
    "2 olsun, değişikliği yapabilirsiniz", "2 olsun, değiştirin gönderebilir misiniz?", "2 olsun değiştirip atabilirmisin abi",
    "Çatı 2 olsun, değiştirip gönderebilir misiniz?", "2 olsun, montajda usta olur mu?", "2 olsun, montaja usta yeter mi?",
    "2 olsun, iki usta yeter mi?", "2 olsun, iki usta yeterli olur mu?", "2 olsun, montaj için usta yeterli mi?",
    "2 olsun, montaj için 2 usta yeter mi?", "2 olsun, montaj için tek usta yeter mi?", "2 olsun, montajda usta iyi olur mu?",
    "2 olsun, montaja usta tamam mı?", "2 olsun, nasıl yapalım?", "2 olsun, peki nasıl yapalım?", "2 olsun, iş nasıl olur?",
    "2 olsun, 4 kişi için yeter mi?", "2 olsun, 6 kişi için yeterli mi?", "2 olsun, kargo için uygun mu?",
    "2 olsun, kargo için tamam mı?", "2 olsun, havale için uygun mu?", "2 olsun, havale için tamam mı?",
    "2 olsun, karavan için iyi mi?", "2 olsun, eşik olur mu?", "2 olsun, eşik de olsun mu?", "2 olsun, eşiksiz olur mu?",
    "2 olsun, iş ne zaman biter?", "2 olsun, montaj ekibi yeter mi?", "2 olsun, kapı rengi nasıl olur?",
    "2 olsun, evet mi diyelim fatura için?", "2 olsun, karar aşamasından çıktık", "2 olsun, karar aşamasındaydık artık netleşti",
    "2 olsun, ev geçici bir süre depoda kalsın", "2 olsun, malzemeler geçici bir süre sizde kalsın",
    "2 olsun, ev geçici olarak depoda kalsın", "2 olsun, geçici olarak montaj sonraya kalsın",
    "2 olsun, kapı geçici olarak tek kanat olsun", "2 olsun, geçici olarak salon penceresi 120x120 olsun",
    "2 olsun, müşterinin onayı gerekiyordu aldık", "2 olsun, müşterinin onayına gerek yok",
    "2 olsun, müşteri kaporayı yatırdı ve usta bakacak", "2 olsun, müşteri onayladı abim bakacak",
    "2 olsun, müşteri kaporayı yatırdı montaj ekibi bakacak", "2 olsun, bizim için yarın uygun mu?", "2 olsun, peki sonra ne olacak?",
    "2 olsun, sonra ne yapalım?", "2 olsun, bunu ne zaman gönderirsiniz?"])
def test_hakem26_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 26 (bu turun gerilemeleri): O1 "değiştirip gönderebilir misiniz?" (değişikliği isteyen rica); O2 çatı dışı soru (hitap
    sözün ortasında: "montajda usta olur mu?", "nasıl yapalım?", "iş nasıl olur?", ölçüt öneki: "kargo / havale / karavan için",
    "4 kişi için", "eşik"); O4 "karar aşamasından çıktık", çatı dışı geçici söz ("ev geçici bir süre depoda kalsın", "kapı geçici
    olarak tek kanat olsun"), alınmış onay ("onayı gerekiyordu aldık"). Sınır: başka işi müşteriye bırakan söz ("temel müşteriye
    kalsın"), müşterinin seçimini bildiren "bıraktık" ("müşteriye bıraktık, 2'yi seçti"). Açık seçimdir: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", [
    "1 olsun, teslim ne zaman olur bilmiyoruz?", "1 olsun, fiyatı uygun mu?", "1 olsun, şimdilik eyvallah", "1 olsun, tamam abi",
    "1 olsun abi", "1 olsun, uygundur", "1 olsun, müşteri seçti", "1 olsun, müşteri onayladı", "1 olsun, şimdilik teşekkürler"])
def test_hakem26_acik_onay_soruya_donmez(tmp_path, metin):
    """Tur 26 (sınır): hitaplı onay ("1 olsun, tamam abi"), müşterinin bildirilmiş seçimi ("müşteri seçti"), kapanış sözü ve konulu
    soru ("fiyatı uygun mu?") evin çatısının onayını bozmaz: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, müşteri ustasına soracak", "2 olsun, müşteri mimarına soracak", "2 olsun, rüzgar için sağlam mı?",
    "1 olsun, kar için sağlam mı?", "1 olsun, deprem için güvenli mi?", "2 olsun, dayanıklı mı?", "1 olsun, sağlam mı?",
    "Geçici bir süre 1 olsun", "Geçici bir süre PA-06-K olsun", "Geçici bir süre evin kendi çatısı olsun"])
def test_hakem26_kendi_yoklamamiz_sorulur(tmp_path, metin):
    """Tur 26 sonrası kendi yoklamamızla: müşterinin danıştığı kişi ("ustasına soracak"; önceden var, r02) konu değildir; dayanıklılık
    sorusu ("rüzgar için sağlam mı?"; önceden var, r02) seçimin sorusudur; numaralı ya da kodlu "geçici bir süre" (ara gerileme) geçici
    seçimdir: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, müşteri ustaya teslim tarihini soracak", "2 olsun, müşteri ustaya kapora gününü soracak", "2 olsun, kapı sağlam mı?",
    "2 olsun, montaj sağlam mı?", "2 olsun, pencereler sağlam mı?", "2 olsun, kapı güvenli mi?",
    "2 olsun, montaj ekibi geçici bir süre sizde kalsın"])
def test_hakem26_kendi_yoklamamiz_acik_secim(tmp_path, metin):
    """Tur 26 sonrası (sınır): konulu soru ve konulu dayanıklılık sorusu açık seçimi soruya çevirmez: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


# ── İE-42 · geometri hakemi yirmi yedinci tur (15 Kasım 2026 gece) ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "2 olsun, sizce abi olur mu?", "2 olsun, sence hocam iyi mi?", "2 olsun, bu çatı hocam olur mu?", "2 olsun, bence abi olur mu?",
    "2 olsun, müşterinin onayı gerekiyor ama yarın alınacak", "2 olsun, müşterinin onayı gerekiyor yarın alınacak",
    "2 olsun, müşterinin onayı lazım alınacak", "2 olsun, müşterinin onayı lazım onayladı mı sorarım",
    "2 olsun, müşterinin onayı lazım alınması gerekiyor", "2 olsun, müşterinin onayı lazım verilecek",
    "2 olsun, değiştirmek gerekebilir", "2 olsun, değiştirmemiz gerekebilir", "2 olsun, değişiklik gerekebilir",
    "2 olsun, değişiklik yapabiliriz", "2 olsun, değiştirmek zorunda kalabiliriz", "2 olsun, müşteri değiştirmeyi tercih edebilir",
    "2 olsun, değişiklik yapmak isteyebiliriz", "2 olsun, karar aşamasındalar", "2 olsun, müşteriler karar aşamasındalar",
    "2 olsun, onlar karar aşamasındalar", "2 olsun, hala karar aşamasındalar", "2 olsun, müşteri hâlâ karar aşamasındaymış",
    "2 olsun, karar aşamasındaymışlar", "2 olsun, eşiyle karar aşamasındalar", "2 olsun, ailece karar aşamasındalar",
    "Geçici olarak mevcut çatı kalsın", "Geçici bir süre mevcut çatı kalsın", "Geçici olarak eski çatı kalsın",
    "Geçici olarak aynı çatı kalsın", "Geçici olarak şu anki çatı kalsın", "Geçici olarak var olan çatı kalsın",
    "Geçici olarak orijinal çatı kalsın", "Geçici olarak standart çatı kalsın", "Geçici bir süre birinci çatı kalsın",
    "Geçici bir süre ilk çatı kalsın", "Geçici olarak evin mevcut çatısı kalsın", "Geçici olarak birinci çatı olsun",
    "Geçici olarak ilk seçenek kalsın", "Geçici bir süre mevcut hali kalsın", "Geçici olarak mevcut haliyle kalsın",
    "Geçici olarak ikinci çatı kalsın", "Geçici bir süre ikinci çatı kalsın", "1 olsun, usta müşteriye kalsın",
    "1 olsun, usta seçim müşteriye kalsın", "1 olsun, usta müşteriye bıraktık", "1 olsun, usta müşterinin tercihine kalsın",
    "1 olsun, usta bey müşteriye kalsın", "1 olsun, usta müşteriye bırakıyoruz", "Evin kendi çatısı olsun, usta müşteriye kalsın",
    "2 olsun, usta müşteriye kalsın", "2 olsun, usta seçim müşteriye kalsın", "1 olsun, müşteriye bıraktık, onayladığı olsun",
    "1 olsun, müşteriye bıraktık, seçtiği olsun", "1 olsun, müşteriye bıraktık seçtiği olsun",
    "1 olsun, müşteriye bıraktık. Onayladığı zaman", "1 olsun, müşteriye bıraktık. Seçmiş olabilir",
    "1 olsun, müşteriye bıraktık. Onaylamış olabilir", "2 olsun, müşteriye bıraktık o da düşünürüm dedi",
    "2 olsun, müşteriye bıraktık, biraz zaman istedi", "2 olsun, müşteri değişiklik yapabilir", "1 olsun, sizce hocam uygun mu?",
    "1 olsun, müşteriler karar aşamasındalar", "2 olsun, müşteri değişiklik isteyebilir",
    "2 olsun, müşteriye bıraktık, onayladı mı bilmiyorum", "2 olsun, montaj için bu mu olsun?", "1 olsun, fiyat için okey mi?",
    "1 olsun, iyi mi?", "2 olsun, sence iyi mi?", "2 olsun, müşteri çatıya bakacak", "2 olsun, müşteri yarın bakacak",
    "2 olsun, müşteri arsayı gördü çatıya da bakacak", "1 olsun, şu an için müşteriye kalsın", "1 olsun, valla müşteriye kalsın",
    "1 olsun, kanka müşteriye kalsın", "Kırma çatıya geçebilir misiniz?", "Çatıyı kırma yapabilir misiniz?",
    "Çatıyı 2 ile değiştirebilir misiniz?"])
def test_hakem27_kararsizlik_ve_erteleme_sorulur(tmp_path, metin):
    """Tur 27: Y1 "usta" hitabıyla müşteriye bırakma ("1 olsun, usta müşteriye kalsın"); Y2 seçimi bildirmeyen "bıraktık" ("seçtiği
    olsun", "onaylamış olabilir", "düşünürüm dedi", "zaman istedi"); Y3 seti düşüren girişler ("Geçici olarak ikinci çatı kalsın",
    rica biçimli "Çatıyı 2 ile değiştirebilir misiniz?", "Kırma çatıya geçebilir misiniz?"); O3 hitabı ortada seçim sorusu ("sizce abi
    olur mu?"); O6 alınacak onay ("onayı lazım alınacak", "onayladı mı sorarım"); O7 olasılık sözlü değişiklik ("değiştirmek
    gerekebilir"); O8 "karar aşamasındalar", "aşamasındaymış"; O9 "geçici olarak mevcut / eski / ilk çatı kalsın". Onay, onaylanabilir
    r02 ya da kayıtsız cevap veriliyordu: seçim sorulur. Sınır: "onayladı mı bilmiyorum", "valla müşteriye kalsın", "müşteri arsayı
    gördü çatıya da bakacak"."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, şömine müşteriye kalsın", "2 olsun, laminat müşteriye kalsın", "2 olsun, panjur müşteriye kalsın",
    "2 olsun, sineklik müşteriye kalsın", "2 olsun, güneş paneli müşteriye kalsın", "2 olsun, kamera müşteriye kalsın",
    "2 olsun, alarm müşteriye kalsın", "2 olsun, şofben müşteriye kalsın", "2 olsun, termosifon müşteriye kalsın",
    "2 olsun, hafriyat müşteriye kalsın", "2 olsun, kazı müşteriye kalsın", "2 olsun, ruhsat müşteriye kalsın",
    "2 olsun, iç dizayn müşteriye kalsın", "2 olsun, çit müşteriye kalsın", "2 olsun, duşakabin müşteriye kalsın",
    "2 olsun, izolasyon müşteriye kalsın", "2 olsun, vinç müşteriye kalsın", "2 olsun, avize müşteriye kalsın",
    "2 olsun, su bağlantısı müşteriye kalsın", "2 olsun, kanalizasyon müşteriye kalsın", "2 olsun, fosseptik müşteriye kalsın",
    "2 olsun, araç yolu müşteriye kalsın", "2 olsun, vinç parası müşteriye kalsın", "2 olsun, ankraj müşteriye kalsın",
    "2 olsun, şap müşteriye kalsın", "2 olsun, sıva müşteriye kalsın", "2 olsun, şömine müşterinin tercihine kalsın",
    "2 olsun, şömine müşteriye bırakıyoruz", "2 olsun, şömine müşteriye bıraktık", "Hocam iyimisiniz, 2 olsun",
    "Abi iyimisin, 2 olsun", "Hocam iyimisiniz? 2 olsun", "2 olsun, abi iyimisin", "2 olsun, hocam iyimisiniz",
    "Kardeşim iyimisin, 2 olsun", "2 olsun, ellerinize sağlık, iyimisiniz", "Hocam iyi misiniz, 2 olsun",
    "Merhaba hocam, iyi misiniz? 2 olsun", "Hocam iyi misiniz? 2 olsun", "2 olsun, montaj için ne düşünüyorsunuz?",
    "2 olsun, montaj için tavsiye eder misiniz?", "2 olsun, renk için ne düşünüyorsunuz?", "2 olsun, kaplama için ne düşünürsünüz?",
    "2 olsun, ödeme için ne düşünüyorsunuz?", "2 olsun, nakliye için tavsiye eder misiniz?", "2 olsun, kapı için ne düşünüyorsun?",
    "2 olsun, pencereler için ne düşünüyorsunuz?", "2 olsun, montaj için okey mi?", "2 olsun, ödeme için standart mı?",
    "2 olsun, kapora için normal mi?", "2 olsun, teslim için ok mu?", "2 olsun, montaj için devam mı?",
    "2 olsun, montaj için güvenli mi?", "2 olsun, ne düşünüyorsun montaj için?", "2 olsun, montaj için ne dersiniz?",
    "2 olsun, teslim için ne dersin?", "2 olsun, müşterinin ustası zemine bakacak", "2 olsun, müşterinin ustası yarın arsaya bakacak",
    "2 olsun, müşterinin ustası temele bakacak", "2 olsun, müşterinin mühendisi statiğe bakacak",
    "2 olsun, müşterinin ustası montaja bakacak", "2 olsun, müşterinin ekibi zemine bakacak",
    "2 olsun, müşterinin ustası zemini inceleyecek", "2 olsun, hem müşteri hem usta montaja bakacak",
    "2 olsun, müşteri de usta da zemine bakacak", "2 olsun, müşteri mimar arkadaşıyla arsaya bakacak",
    "2 olsun, müşteri zemine bakacak", "2 olsun, müşteri arsaya bakacak", "2 olsun, müşteri yarın temele bakacak",
    "2 olsun, müşteriye bıraktık, 2'yi istedi", "2 olsun, müşteriye bıraktık karar verdi", "Abi nasılsın, 2 olsun",
    "2 olsun, montaja geçebilir misiniz?", "2 olsun, kapı kolu müşteriye kalsın", "2 olsun, çatıya pencere koyabilir misiniz?"])
def test_hakem27_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 27 (bu turun gerilemeleri): O2 bitişik selam sorusu ("Hocam iyimisiniz, 2 olsun"); O4 "<konu> için" + seçim sözü ("montaj için
    ne düşünüyorsunuz?", "ödeme için standart mı?"); O5 kara listede olmayan işi müşteriye bırakan söz ("şömine / vinç / ruhsat müşteriye
    kalsın"); O10 müşterinin ya da ustasının başka işe bakması ("müşterinin ustası zemine bakacak", "müşteri arsaya bakacak"). Sınır:
    bildirilmiş seçim ("müşteriye bıraktık karar verdi"), başka işi isteyen rica ("montaja geçebilir misiniz?"). Açık seçimdir: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", [
    "1 olsun, ne zaman?", "1 olsun, kaç gün?", "1 olsun, ne kadar?", "1 olsun, ne zaman olur?",
    "1 olsun, kaç günde olur?", "1 olsun, kaç günde?", "1 olsun, ne zaman gönderirsiniz?", "1 olsun, teklifi gönderir misiniz?",
    "1 olsun, teklifi ne zaman gönderirsiniz?", "1 olsun, pdf gönderir misiniz?", "1 olsun, görseli gönderir misiniz?",
    "1 olsun, gönderir misiniz?", "1 olsun, teklifi de gönderirsiniz değil mi?", "1 olsun, sonra ne olacak?",
    "1 olsun, şimdi ne olacak?", "1 olsun, teklif gelsin mi?", "Evin kendi çatısı olsun, ne zaman?",
    "Evin kendi çatısı olsun, teklifi gönderir misiniz?", "1 olsun, iyi akşamlar, ne zaman?", "1 olsun. Ne zaman?",
    "1 olsun. Teklifi gönderir misiniz?", "1 olsun, hemen gönderir misiniz?", "1 olsun, hemen mi gönderiyorsunuz?",
    "1 olsun, onay gönderir misiniz?", "1 olsun, onayı gönderir misiniz?", "1 olsun, onaylı halini gönderir misiniz?",
    "1 olsun, teşekkürler, ne zaman?", "1 olsun, teklifi bekliyoruz, ne zaman?", "1 olsun, müşteri onayladı, ne zaman?",
    "1 olsun, toplam ne kadar?", "1 olsun, dahil mi?", "1 olsun, şimdi ne yapıyoruz?", "1 olsun, model numarası ne?",
    "1 olsun, katalog gönderir misiniz?", "1 olsun, görseli müşteriye gönderir misiniz?", "1 olsun, müşteriye de gönderir misiniz?",
    "Merhaba abi, 1 olsun, teklifi gönderir misin?", "1 olsun, siz iyi misiniz?", "Selam abi iyi misin, 1 olsun",
    "Abi iyi misin, 1 olsun", "1 olsun, 2 ve 3 ay mı?", "Merhaba, iyi misiniz? 1 olsun", "Hocam iyi misiniz, 1 olsun",
    "Kolay gelsin, iyi misiniz? 1 olsun", "1 olsun, iyi misiniz?", "Merhaba, iyi misiniz? Evin kendi çatısı olsun",
    "1 olsun, müşterinin onayı lazım verildi", "1 olsun, müşterinin onayı lazım onaylandı", "1 olsun, müşteriye bıraktık, beğendi",
    "1 olsun, fiyat ne kadar?"])
def test_hakem27_acik_onay_soruya_donmez(tmp_path, metin):
    """Tur 27 (bu turun gerilemesi): O1 yapısal seçim sorusu kuralı çatı dışı süreç sorusunu ("ne zaman?", "kaç gün?", "teklifi gönderir
    misiniz?", "model numarası ne?") ve selamı ("iyi misiniz?") seçim sorusu sayıyordu. Sınır: alınmış onay ("onayı lazım verildi") ve
    bildirilmiş seçim ("müşteriye bıraktık, beğendi"). Evin çatısının onayıdır: r01 onaylanır. Tur 28 (Y1): "1 olsun, hemen mi?"
    yalnız zaman sözüyle seçimin sorusudur; `test_hakem28_karar_sorusu_ve_kararsizlik_sorulur`'a taşındı."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("metin", [
    "1 olsun, şömine müşteriye kalsın", "1 olsun, laminat müşteriye kalsın", "1 olsun, vinç müşteriye kalsın"])
def test_hakem27_kayitsiz_cevap_secim_kaydetmez(tmp_path, metin):
    """Tur 27 (O2, O5): başka isteği taşıyan mesajda ("1 olsun, şömine müşteriye kalsın") evin çatısının seçimi soruya dönmüyor; öteki
    istek sessiz düşmüyor, çatı seçimi kaydedilmiyor, plan r01 kalıyor (güvenli yön, c3545b32'deki gibi). Tur 29: bitişik selam ("Hocam
    iyimisiniz, 1 olsun") artık baştan atılır, istek sayılmaz: evin çatısının onayıdır (`test_hakem29_virgulsuz_ve_selamli_onay`)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj
    assert k.eylem != "sor", k.mesaj


@pytest.mark.parametrize("ilk", ["Geçici olarak ikinci çatı kalsın", "Çatıyı 2 ile değiştirebilir misiniz?", "Kırma çatıya geçebilir misiniz?"])
def test_hakem27_set_dusurmeden_sorulur_sonraki_secim_kaydedilir(tmp_path, ilk):
    """Tur 27 (Y3): bu girişler seti düşürüyordu; ardından gelen "2 olsun" sessizce düşüyordu ("Planınız değişmedi"). Set açık kalır,
    seçim sorulur; sonraki "2 olsun" r02'yi çizer."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(ilk, niyet="diger"))
    k = s.yaz("2 olsun")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


# ── İE-42 · geometri hakemi yirmi sekizinci tur (15–16 Kasım 2026 gece) ────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("metin", [
    "1 olsun, hemen onaylayalım mı?", "1 olsun, şimdi onaylayalım mı?", "1 olsun, onaylayalım mı hemen?", "1 olsun, hemen mi onaylayalım?",
    "1 olsun, onay verelim mi şimdi?", "1 olsun, onayı hemen verelim mi?", "1 olsun, şimdi mi onaylıyoruz?",
    "1 olsun, hemen mi onaylansın?", "1 olsun, teklif için onaylayalım mı?", "1 olsun, onaylayıp gönderelim mi?",
    "1 olsun, 2 gün düşünelim mi?", "1 olsun, 2-3 gün düşünelim mi?", "1 olsun, kaç gün düşünelim?",
    "1 olsun, onayı 2 gün sonra verelim mi?", "1 olsun, bu mu gelsin?", "1 olsun, bu mu gönderilsin?",
    "1 olsun, bu çatıyla mı gönderelim?", "1 olsun, teklifi bu çatıyla mı alalım?", "1 olsun, bu mu kalsın şimdi?",
    "1 olsun, şimdi mi seçelim?", "1 olsun, hemen mi olsun?", "1 olsun, ne olsun?", "1 olsun, kaç numara olsun?", "1 olsun, 1 numara mı?",
    "1 olsun, model bu mu?", "1 olsun, şimdi tamam mı?", "1 olsun, hemen olur mu?", "1 olsun, şimdi mi?", "1 olsun, hemen mi?",
    "1 olsun, gelsin mi?", "1 olsun, ne yapalım?", "1 olsun, ne yapacağız?", "Evin kendi çatısı olsun, hemen onaylayalım mı?",
    "Evin kendi çatısı olsun, kaç gün düşünelim?", "2 olsun, 2 gün düşünelim mi?", "2 olsun, teklif gelince mi onaylayalım?",
    "2 olsun, onayı hafta sonu verelim mi?", "Hocam iyi misiniz bu çatı olur mu, 1 olsun", "Hocam iyi misiniz bu mu kalsın, 1 olsun",
    "Merhaba iyi misiniz bu olur mu? 1 olsun", "1 olsun, hocam iyi misiniz bu olur mu?", "1 olsun, iyi misiniz tamam mı?",
    "1 olsun, hocam iyi misiniz onaylayalım mı?", "1 olsun, bu mu kalsın iyi misiniz?", "Abi iyimisin bu çatı olur mu, 1 olsun",
    "Hocam nasılsınız bu çatı olur mu, 1 olsun", "1 olsun, nakliye için daha mı uygun?", "1 olsun, nakliye için uygun mu?",
    "1 olsun, teslim için daha mı iyi?", "1 olsun, nakliye için daha mı ucuz?", "1 olsun, nakliye için daha mı kolay?",
    "2 olsun, montaj için ikisi de olur mu?", "2 olsun, montaj için daha mı pahalı?", "2 olsun, montaj için daha ucuz mu?",
    "2 olsun, montaj için en iyisi mi?", "2 olsun, montaj için mantıklı mı?", "2 olsun, montaj için olur mu?",
    "2 olsun, teslim için iyi mi?", "2 olsun, müşteri arsada bakacak", "2 olsun, müşteri sahada bir bakacak",
    "2 olsun, eşi de arsada bakacak", "2 olsun, müşteri montajda bakacak", "2 olsun, müşteri arazide inceleyecek",
    "2 olsun, müşteri arsaya bakacak sonra haber verecek", "2 olsun, müşteri temele bakacak, çatıya da bakacak",
    "1 olsun, müşteriye bıraktık, razı olacak", "1 olsun, müşteriye bıraktık, razı değil", "1 olsun müşteriye soracam",
    "2 olsun müşteriye soracam", "2 olsun müşteri bakcak", "1 olsun yarın dönücem", "2 olsun herhalde", "2 olsun galiba",
    "1 olsun fark etmez", "1 olsun, size bırakıyorum", "2 olsun belki 3", "Merhaba hocam 1 olsun ama müşteri bakacak", "1 olsun mu",
    "Merhaba hocam 1 olsun mu", "1 olsun olur mu", "2 olsun da müşteri bir baksın", "1 olsun diye düşündük"])
def test_hakem28_karar_sorusu_ve_kararsizlik_sorulur(tmp_path, metin):
    """Tur 28: Y1 onayın, seçimin ya da ertelemenin sorusu süreç sorusu sayılıyordu ("1 olsun, hemen onaylayalım mı?", "2 gün düşünelim
    mi?", "model bu mu?", "şimdi mi?"); Y2 selam aynı cümledeki seçim sorusunu siliyordu ("Hocam iyi misiniz bu çatı olur mu, 1 olsun");
    Y3, O2 "<konu> için" + kıyas ya da değerlendirme ("nakliye için daha mı ucuz?", "montaj için ikisi de olur mu?"); O3 bulunma ekli yer
    ve sonradan haber ("müşteri arsada bakacak", "arsaya bakacak sonra haber verecek"); Y5 "razı olacak", "razı değil". Kendi
    yoklamamızla: virgülsüz ve konuşma dili ("1 olsun müşteriye soracam", "2 olsun müşteri bakcak"), tahmin ("2 olsun herhalde"),
    seçimi bize bırakma ("1 olsun fark etmez") ve öteki çatı ("2 olsun belki 3"). Onay, onaylanabilir r02 ya da kayıtsız cevap
    veriliyordu: seçim sorulur."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(metin, niyet="diger"))


@pytest.mark.parametrize("metin", [
    "2 olsun, yatak odası 2 penceresini değiştirebilir misiniz?", "2 olsun, yatak odası 1 penceresini değiştirebilir misiniz?",
    "2 olsun, son olarak salon kapısını değiştirebilir misiniz?", "2 olsun, kapıyı 2 kanatlı olarak yapabilir misiniz?",
    "2 olsun, kapıyı ikinci odaya geçirebilir misiniz?", "2 olsun, ilk odayı salona çevirebilir misiniz?",
    "2 olsun, verandayı 2 metre olarak yapabilir misiniz?", "2 olsun, ödemeyi 3 taksit olarak yapabilir miyiz?",
    "2 olsun, teslim tarihini 1 hafta değiştirebilir miyiz?", "2 olsun, faturayı 2 kişi adına ayrı olarak yapabilir misiniz?",
    "2 olsun, kapıları 2 tane olarak yapabilir misiniz?", "2 olsun, kapora yatırırsak teslim tarihini 2 gün sonra değiştirebilir miyiz?",
    "2 olsun, pencereler geçici olarak aynı kalsın", "2 olsun, kapılar geçici olarak standart kalsın",
    "2 olsun, mutfak geçici olarak standart olsun", "2 olsun, iç kapılar geçici olarak eski haliyle kalsın",
    "2 olsun, salon geçici olarak şu anki haliyle kalsın", "2 olsun, kapı geçici olarak ilk haliyle kalsın",
    "2 olsun, banyo geçici olarak var olan haliyle kalsın", "2 olsun, usta ücreti müşteriye kalsın",
    "2 olsun, usta parası müşteriye kalsın", "2 olsun, usta masrafı müşteriye kalsın", "2 olsun, usta yemeği müşteriye kalsın",
    "2 olsun, usta konaklaması müşteriye kalsın", "2 olsun, değişiklik ücreti olabilir mi?", "2 olsun teklifi gönderin",
    "2 olsun müşteri beğendi", "Merhaba hocam 2 olsun", "Selam 2 olsun", "hocam 2 numaralı olsun müşteri onu beğendi",
    "2 olsun abi ne zaman gönderirsiniz", "Günaydın hocam 2 olsun teklif bekliyoruz", "2 olsun müşteri kabul etti",
    "Merhaba abi nasılsınız 2 olsun", "Hocam iyi misiniz 2 olsun"])
def test_hakem28_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 28 (bu turun gerilemeleri): O1 rica kuralı oda numarasını, birimli sayıyı ve sıra sıfatını çatı numarası sayıyordu ("yatak
    odası 2 penceresini değiştirebilir misiniz?", "ödemeyi 3 taksit olarak yapabilir miyiz?"); O4 konulu geçici söz ("pencereler geçici
    olarak aynı kalsın"); O5 "usta ücreti müşteriye kalsın" (işin adı); O6 "değişiklik ücreti olabilir mi?". Kendi yoklamamızla:
    virgülsüz seçim ve selam ("2 olsun teklifi gönderin", "Merhaba hocam 2 olsun", "Hocam iyi misiniz 2 olsun"). Açık seçimdir: r02."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"


@pytest.mark.parametrize("metin", [
    "1 olsun teklifi gönderin", "1 olsun müşteri onayladı", "1 olsun onaylıyoruz teklif bekliyoruz",
    "1 olsun, onaylıyoruz, teklif bekliyoruz", "ilki kalsın teklif gönderin", "Merhaba hocam 1 olsun teklifi gönderir misiniz",
    "Merhaba hocam 1 olsun", "Selam abi 1 olsun", "Günaydın 1 olsun", "1 olsun müşteri kabul etti", "1 olsun müşteri onay verdi",
    "1 olsun teklifi mail atın", "Merhaba hocam 1 olsun teşekkürler", "1 olsun saygılar", "1 olsun görüşürüz", "Kolay gelsin 1 olsun",
    "1 olsun hocam teklif ne zaman", "1 olsun teklifi gönderir misiniz", "1 olsun selamlar iyi akşamlar"])
def test_hakem28_virgulsuz_onay_soruya_donmez(tmp_path, metin):
    """Tur 28 (hakemin önceden var Orta'sı, olasılığı yüksek): virgülsüz yazımda seçim ve çatı dışı söz ("1 olsun teklifi gönderin",
    "Merhaba hocam 1 olsun", "1 olsun müşteri kabul etti", "1 olsun onaylıyoruz teklif bekliyoruz") "Hangi çatı olsun?" alıyordu.
    Virgüllü yazım gibi okunur: evin çatısının onayıdır, r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("ilk", [
    "2'yi yapabilir misiniz?", "2'yi alabilir miyiz?", "Kırma yapabilir misiniz?", "Kırmayı yapabilir misiniz?",
    "2 numarayı yapabilir misiniz?", "2'yi kullanabilir miyiz?", "Kırma alabilir miyiz?", "Abi 2'yi yapabilir misiniz?",
    "Hocam kırmayı yapabilir misiniz?"])
def test_hakem28_rica_seti_dusurmez_sonraki_secim_kaydedilir(tmp_path, ilk):
    """Tur 28 (Y4, önceden var): "yap / al / kullan" ricasıyla yalın çatı isteği ("2'yi yapabilir misiniz?", "Kırma alabilir miyiz?")
    seti düşürüyordu; ardından gelen "2 olsun" sessizce düşüyordu ("Planınız değişmedi"). Set açık kalır, seçim sorulur; sonraki "2
    olsun" r02'yi çizer."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(ilk, niyet="diger"))
    k = s.yaz("2 olsun")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj
    assert s.k.d.get("cati_secilen") == "PA06K"



# İE-42 hakem tur 29: virgülsüz bölme yalnız olumlu sözde; erteleme, bekleme, düzeltme ve konulu karar sorusu
@pytest.mark.parametrize("metin", [
    "1 olsun ama sonra", "1 olsun ama bekliyoruz", "1 olsun bekliyoruz", "1 olsun sonra", "1 olsun daha sonra",
    "1 olsun teklif gelsin bakalım", "1 olsun teklif gelsin görelim", "1 olsun teklifi görelim", "1 olsun teklifi atın bakalım",
    "1 olsun sonra görüşürüz", "Selam hocam 1 olsun ama sonra", "Hocam 1 olsun ama sonra", "Selam hocam 1 olsun bekliyoruz",
    "Abi 1 olsun bekliyoruz", "Merhaba hocam 1 olsun teklif gelsin bakalım", "Abi 1 olsun teklif gelsin bakalım", "2 olsun ama sonra",
    "2 olsun ama bekliyoruz", "2 olsun bekliyoruz", "2 olsun ama acele yok", "2 olsun ama müşteri hala düşünüyor",
    "2 olsun müşteri hala düşünüyor", "2 olsun ama onayı müşteri verecek", "2 olsun onayı müşteri verecek", "2 olsun ama önce teklif",
    "2 olsun bakalım ne olacak", "2 olsun umarım", "2 olsun belki", "2 olsun ama belki", "2 olsun dimi", "2 olsun acaba", "2 olsun sizce",
    "2 olsun siz bilirsiniz", "2 olsun bence herhalde", "2 olsun ama müşteri ne der bilmem", "2 olsun ama müşterinin onayına göre",
    "2 olsun ama fiyatı görünce ne yapacağımızı bilemedik", "2 olsun eşine soruyor", "2 olsun müşteri yarın cevap verecek",
    "2 olsun müşteri yarın kesin cevap verecek", "2 olsun teyit edip dönerim", "2 olsun ben bir daha dönerim",
    "2 olsun akşam arayıp kesinleştiririz", "2 olsun teklif gelsin bakalım", "2 olsun teklif gelsin görelim", "2 olsun teklifi görelim",
    "2 olsun bi teklifi görelim", "2 olsun teklif gelsin konuşuruz", "2 olsun teklif gelsin ona göre", "2 olsun teklife bakarız",
    "2 olsun teklifi müşteriye gösterip dönerim", "2 olsun müşteriye gösterip dönerim", "2 olsun yarın belli olur",
    "2 olsun akşama belli olur", "2 olsun yarın kesinleşir", "2 olsun müşteri yarın kesinleştirecek", "2 olsun kesin cevabı yarın veririm",
    "2 olsun babasına soracak", "2 olsun oğluna soracak", "2 olsun oğlu bakacak", "2 olsun kızı bakacak", "2 olsun mimarı bakacak",
    "2 olsun ortağına soracak", "2 olsun patrona soracağım", "2 olsun kocam bakacak", "2 olsun müşteri teyit edecek",
    "2 olsun müşteri onay verecek", "Abi 2 olsun eşine soruyor", "Abi 2 olsun müşteri yarın cevap verecek",
    "2 olsun abi akşam arayıp kesinleştiririz", "2 olsun bilcem yarın", "Merhaba hocam 2 olsun müşteri yarın cevap verecek",
    "Merhaba hocam 2 olsun eşine soruyor", "Abi 2 olsun teklif gelsin bakalım", "2 olsun teklifi atın bakalım", "2 olsun dimi?",
    "2 olsun di mi abi", "1 olsun ama yarın", "1 olsun ama acele yok", "1 olsun ama müşteri hala düşünüyor",
    "1 olsun onayı müşteri verecek", "1 olsun acaba", "1 olsun dimi", "1 olsun sizce", "1 olsun umarım", "1 olsun belki",
    "1 olsun eşine soruyor", "1 olsun müşteri yarın cevap verecek", "1 olsun teyit edip dönerim", "1 olsun yarın belli olur",
    "1 olsun oğlu bakacak", "1 olsun ama belki bir daha düşünürüz", "1 olsun, sonra", "1 olsun, bekliyoruz", "1 olsun, ama sonra",
    "1 olsun, teklif gelsin bakalım", "1 olsun, teklifi atın bakalım", "1 olsun, müşteri teklif verdi", "2 olsun, ama sonra",
    "2 olsun, teklif gelsin bakalım", "1 olsun olabilir", "1 olsun, olabilir", "1 olsun, müşteri razı olması lazım", "2 olsun olabilir",
    "2 olsun, müşteri razı olacak", "2 olsun pardon 1", "2 olsun hayır 1", "2 olsun yanlış yazdım 1", "2 olsun, pardon 1",
    "2 olsun, hayır 1", "2 olsun, yanlış yazdım 1", "2 olsun veya 1", "1 olsun, usta bunu müşteri seçecek",
    "2 olsun, usta bunu müşteri seçecek", "2 olsun, usta bunu müşteriye bırakalım", "2 olsun, usta sonucu müşteriye kalsın",
    "2 olsun, sonra değiştirmek isterse ücret olabilir mi?", "2 olsun yatak odası 2 penceresi 120x180 olsun mu",
    "2 olsun yatak odası 2 penceresi 120x180 olsun mu?", "2 olsun yatak odası 2 penceresi 120x180 olabilir mi",
    "2 olsun yatak odası 2 penceresi 120x180 yapılır mı", "2 olsun yatak odası 2 penceresi 120x180 olur mu",
    "1 olsun yatak odası 2 penceresi 120x180 olsun mu", "Müşteri 2'yi beğendi ama fiyatına bakalım", "2 olsun, fiyatına bakalım",
    "2 olsun, ekibimizle bakacağız"])
def test_hakem29_erteleme_ve_kararsizlik_kaydedilmez(tmp_path, metin):
    """Tur 29 (Y1, Y1b, Y2, Y4, Y6, Y7, O1, O2, O7, O8): virgülsüz yazımda tur 28'in bölmesi erteleyen ve kararsız sözü ("1 olsun ama sonra",
    "1 olsun bekliyoruz", "2 olsun eşine soruyor", "2 olsun yatak odası 2 penceresi 120x180 olsun mu") virgüllü yola götürüyor, orada
    onay kaydediliyor ya da r02 çiziliyordu. Bölme artık yalnız olumlu sözde (`_bitisik_olumlu`). Virgüllü "1 olsun, sonra", "teklif gelsin
    bakalım", "müşteri razı olması lazım", "olabilir", düzeltme ("2 olsun pardon 1"), "usta bunu müşteri seçecek" de kayıt almaz: plan r01,
    onay yok, r02 yok (soru ya da kayıtsız cevap)."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, kapı rengini sonra mı seçelim?", "2 olsun, pencere rengine nasıl karar verelim?", "2 olsun, renk seçimini ne zaman yapalım?",
    "2 olsun, montaj tarihini ne zaman seçelim?", "2 olsun, sizce hangi rengi seçelim?", "2 olsun, banyo seramiğini sonra seçelim mi?",
    "2 olsun, fark etmez ne zaman gelirse", "2 olsun, hangi gün gelirse fark etmez", "2 olsun, nakit ya da kart fark etmez",
    "2 olsun, gerisini size bırakıyorum", "2 olsun, detayları size bırakıyorum", "2 olsun, belki 2 ay sonra başlarız",
    "2 olsun, belki 1 hafta sonra gelirler", "2 olsun, belki 3 gün sürer", "2 olsun, belki 2 kişi gelir", "2 olsun, 1 numaralı oda nerede?",
    "2 olsun, 1 nolu pencere nasıl?", "Selam hocam 2 olsun", "Merhaba 2 olsun", "Selam usta 2 olsun", "2 olsun inşallah",
    "2 olsun karar verdik", "2 olsun müşteri onu seçti", "2 olsun abi müşteri kabul etti teklifi atın", "2 olsun teklif gelsin",
    "ikinci çatı olsun teklif atarmısınız", "2 olsun ve teklifi gönderin", "2 olsun teklif bekliyoruz",
    "2 olsun abi ne zaman gönderirsiniz", "Çatı 2 olsun diğer konuları sonra konuşuruz", "2 olsun, müşteri onayladı ekibimizle bakacağız",
    "2 olsun, montajı sonra konuşuruz", "2 olsun, diğer detaylara sonra bakarız", "2 olsun, müşteri beğendi, teslim tarihine bakalım",
    "2 olsun müşteri onayladı, teklif gelsin bakalım", "2 olsun, banyoya sonra bakarız"])
def test_hakem29_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 29 (O3, O5, O6 ve olumlu virgülsüz yazım): başka konunun karar sorusu ("kapı rengini sonra mı seçelim?"), çatı dışı devir ve
    "belki" ("gerisini size bırakıyorum", "belki 2 ay sonra"), oda numarası ("1 numaralı oda nerede?") ve selamlı, teklifli virgülsüz seçim
    açık seçimi soruya çevirmez: r02 PA-06-K. Tur 29 ara gerileme: bekleyip görme sözü öteki konuyu ("diğer konuları sonra konuşuruz") ya
    da bildirilmiş onayı ("müşteri onayladı, ekibimizle bakacağız") anarsa seçimi bekletmez."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", [
    "Selam hocam 1 olsun", "Günaydın hocam 1 olsun", "Merhaba hocam ilki kalsın", "Merhaba hocam evin kendi çatısı olsun",
    "1 olsun inşallah", "1 olsun hayırlı olsun", "1 olsun karar verdik", "1 olsun son karar", "1 olsun müşteri onu seçti",
    "1 olsun hocam teklifi atın", "1 olsun teklifi mail atın", "1 olsun müşteri kabul etti", "tamam 1 olsun teklif gelsin",
    "evin kendi çatısı kalsın müşteri onayladı", "ilk çatı olsun teklif atarmısınız", "1 olsun, bunu ne zaman gönderirsiniz?",
    "1 olsun, bu kaça olur?", "1 olsun, bunu müşteriye nasıl göndereyim?", "Abi nasılsın 1 olsun", "Merhaba hocam nasılsınız 1 olsun",
    "Hocam iyimisiniz, 1 olsun", "Abi iyimisin, 1 olsun", "Hocam iyimisiniz, evin kendi çatısı olsun", "Abi nasılsın, 1 olsun",
    "1 olsun müşteri onay verdi", "1 olsun onay veriyoruz", "1 olsun müşteri çok beğendi teklif gönderin"])
def test_hakem29_virgulsuz_ve_selamli_onay(tmp_path, metin):
    """Tur 29: olumlu virgülsüz söz ("1 olsun müşteri onay verdi", "1 olsun hocam teklifi atın"), baştan atılan selam ("Abi nasılsın 1
    olsun", "Hocam iyimisiniz, 1 olsun"; tur 27'de kayıtsız sınırdı) ve gösterme sözlü süreç sorusu ("1 olsun, bunu ne zaman
    gönderirsiniz?", O4) evin çatısının onayıdır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj


@pytest.mark.parametrize("ilk", [
    "2'yi kapı sağda olarak yapabilir misiniz?", "Kırma çatıyı veranda uzatarak yapabilir misiniz?",
    "Kırma çatıyı kaporayla alabilir miyiz?", "Kırma çatıyı aynı fiyata alabilir miyiz?", "2'yi aynı fiyata yapabilir misiniz?",
    "Kırmayı aynı fiyata yapabilir misiniz?", "2'yi salona pencere ekleyerek yapabilir misiniz?", "2'yi yapabilir misiniz fiyatı ne olur?",
    "2'yi teslim tarihi aynı kalırsa yapabilir misiniz?"])
def test_hakem29_konulu_rica_seti_dusurmez(tmp_path, ilk):
    """Tur 29 (Y3, Y8): belirtme ekli numara ya da çatı adıyla rica ("2'yi aynı fiyata yapabilir misiniz?", "Kırma çatıyı kaporayla alabilir
    miyiz?") konu sözü taşısa da çatının ricasıdır: set açık kalır, seçim sorulur; sonraki "2 olsun" r02'yi çizer."""
    s, _ = _cati_seti(tmp_path)
    _soruldu(s, s.yaz(ilk, niyet="diger"))
    k = s.yaz("2 olsun")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



# İE-42 hakem tur 30: devir ve karar sorusu yine kararsızlık; virgülsüz olumlu söz, ivedilik ve numaralı pencere ricası seçimi bekletmez
@pytest.mark.parametrize("metin", [
    "1 olsun, fark etmez işte", "1 olsun, fark etmez ki", "1 olsun, fark etmez sizce", "1 olsun, fark etmez açıkçası",
    "1 olsun, sonuçta fark etmez", "1 olsun, yine de size bırakıyorum", "1 olsun, size bırakıyorum siz bilirsiniz",
    "1 olsun, montajdan sonra mı onaylayalım?", "1 olsun, kaporadan sonra mı onaylayalım?", "1 olsun, faturayı görünce mi onaylayalım?",
    "1 olsun, ölçüyü alınca mı karar verelim?", "1 olsun, fark etmez ya", "1 olsun, farketmez ya", "1 olsun, bence fark etmez",
    "1 olsun, bizce fark etmez", "1 olsun, müşteri için fark etmez", "1 olsun, müşteriye fark etmez",
    "1 olsun, müşteri için de fark etmez", "1 olsun, ne olursa fark etmez", "1 olsun, fark etmez abi ya", "1 olsun, size bırakıyoruz ya",
    "Fark etmez ya, 1 olsun", "Bence fark etmez, 1 olsun", "2 olsun, fark etmez ya", "2 olsun, farketmez ya", "2 olsun, bence fark etmez",
    "2 olsun, müşteri için fark etmez", "2 olsun, ne olursa fark etmez", "2 olsun, açıkçası fark etmez", "2 olsun, fark etmez işte",
    "1 olsun, ödemeden sonra mı onaylayalım?", "1 olsun, ödemeden sonra onaylayalım mı?", "1 olsun, teslimden sonra mı onaylayalım?",
    "1 olsun, nakliyeden sonra mı onaylayalım?", "1 olsun, ödemeden sonra mı karar verelim?", "1 olsun, ödemeden sonra mı onay verelim?",
    "2 olsun, ödemeden sonra mı onaylayalım?", "2 olsun, montajdan sonra mı onaylayalım?", "2 olsun, kaporadan sonra mı onay verelim?",
    "2 olsun, montajdan sonra mı karar verelim?", "2 olsun, teslim tarihine göre mi karar verelim?", "2 olsun, modeli sonra mı seçelim?",
    "1 olsun, müşteri beğendi, bakalım ne olacak", "1 olsun, son karar müşteriye", "1 olsun son karar müşteriye",
    "1 olsun, karar müşteriye", "1 olsun, onay müşteriye", "1 olsun, onay müşteriden", "1 olsun onayı müşteri",
    "1 olsun, müşteri razı olur", "1 olsun, müşteri de razı olur", "1 olsun, müşteri razı gibi", "1 olsun, müşteri razı görünüyor",
    "1 olsun gibi", "1 olsun, onayı ödemeden sonra mı verelim?", "2 olsun, son karar müşteriye", "2 olsun, müşteri razı olur",
    "2 olsun, müşteri razı gibi", "2 olsun gibi", "2 olsun o da olur", "2 olsun, o da olur", "2 olsun hayırlısı",
    "2 olsun müşteri istedi galiba", "2 olsun müşteri istedi bence", "2 olsun müşteri onayı ne zaman gelir", "2 olsun, belki",
    "2 olsun, belki diğeri", "2 olsun, belki öbürü", "2 olsun, belki sonra", "2 olsun aslında 1 de olur",
    "2 olsun, müşteri beğendi, bakalım ne olacak", "2 olsun, kararı montajdan sonra mı verelim?", "1 olsun müşteri istedi ama",
    "1 olsun tamam mı", "1 olsun hemen değil", "2 olsun müşteri istedi mi", "1 olsun teklif gönderin sonra karar veririz",
    "1 olsun mail atın bakarız", "2 olsun mail atın bakarız", "1 olsun, müşteri onayladı ama bakalım",
    "2 olsun, müşteri onayladı ama yine de bakalım", "1 olsun müşteri razı olur", "1 olsun veya fark etmez", "1 olsun ya da fark etmez",
    "1 olsun, yok 2 olsun", "2 olsun, belki 3", "1 olsun, belki kırma", "Merhaba hocam, 2 olsun ama sonra", "1 olsun, bekleyin",
    "2 olsun inşallah müşteri beğenir", "2 olsun hayırlısı bakalım", "2 olsun yada 1 bakalım", "Merhaba hocam, K olsun ama sonra",
    "2 olsun, bakalım ne olacak", "2 olsun, müşteri ne diyecek bakalım", "2 olsun eşi bakacak", "2 olsun müşteri istemiyor",
    "1 olsun müşteri değişiklik istiyor", "1 olsun müşteri başka istiyor", "2 olsun bu mu", "1 olsun tekrar düşünelim",
    "2 olsun müşteri imzalayacak", "1 olsun usta yarın", "2 olsun montaj sonra", "2 olsun acele yok", "2 olsun acelemiz yok",
    "2 olsun, acele etmeyin", "1 olsun, hangisi olursa fark etmez", "2 olsun, fark etmez ki", "Fark etmez, 2 olsun",
    "2 olsun gibi düşünüyoruz", "2 olsun, bu da olur", "2 olsun, onay ne zaman gelir", "2 olsun, faturayı görünce mi onaylayalım?",
    "2 numaralıyı yapabilir misiniz?", "2 numaralı çatıyı yapabilir misiniz?", "1 olsun, onayı müşteri", "2 olsun değişiklik olabilir",
    "2 olsun müşteri hayır dedi", "2 olsun olur mu",
    "2 olsun belki de 1", "2 olsun, onayı ödemeyle birlikte verelim mi?", "1 olsun, onay müşteride", "1 olsun, müşteri razı olur herhalde",
    "2 olsun ya da öbürü"])
def test_hakem30_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 30 (Y1–Y7, O4 ve önceden var olan Orta): dolgulu ya da görüşlü devir ("1 olsun, fark etmez ya", "bence fark etmez", "müşteri
    için fark etmez", "size bırakıyoruz ya"), onayın zamanını soran soru ("ödemeden sonra mı onaylayalım?", "teslim tarihine göre mi karar
    verelim?"), fiilsiz devir ("son karar müşteriye", "onayı müşteri"), tahmin ("müşteri razı olur", "1 olsun gibi", "o da olur", "müşteri
    istedi galiba"), "belki diğeri" ve bekleyip görme ("müşteri beğendi, bakalım ne olacak") kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun değişiklik yok", "Çatı 2 olsun değişiklik yok", "2 olsun tamamdır teklifi atın", "2 olsun allah razı olsun", "2 olsun valla",
    "2 olsun müşteri evet dedi", "2 olsun müşteri tamam dedi", "2 olsun müşteri ok verdi", "2 olsun müşteri bayıldı",
    "2 olsun eşi de beğendi", "2 olsun müşteri böyle istiyor", "2 olsun müşterinin seçimi bu", "2 olsun planı atın", "2 olsun hemen çizin",
    "2 olsun çizin", "2 olsun montaj ne zaman", "2 olsun fiyat ne kadar", "2 olsun kapora ne kadar",
    "2 olsun değiştirip gönderebilir misiniz", "2 olsun düzeltip gönderin", "2 olsun yeniden çizin", "2 olsun teklif pdf olarak gelsin",
    "2 olsun bugün teklif gelir mi", "2 olsun teklifi acil atın", "2 olsun acil", "2 olsun müşteri acele ediyor",
    "2 olsun müşteri yarın imzaya gelecek", "2 olsun aynen", "2 olsun süper", "2 olsun çok güzel", "2 olsun aslında",
    "Çatı tamam 2 olsun detayları sonra konuşuruz", "2 olsun abi montaja kaç usta gelir", "2 olsun, acele", "2 olsun acele",
    "2 olsun, biraz acele", "2 olsun, acele bekliyoruz", "2 olsun acele bekliyoruz",
    "2 olsun, 2 numaralı pencereyi 120x180 yapabilir misiniz?", "2 olsun, 2 nolu pencereyi 120x180 yapabilir misiniz?",
    "2 olsun, yatak odası 2'yi 120x180 yapabilir misiniz?", "Merhaba, 2 olsun", "Merhaba hocam nasılsınız 2 olsun teklif gönderin",
    "2 olsun, sonra teklifi gönderin", "2 olsun, kiremit rengini sonra mı seçelim?", "2 olsun, gerisini sonra konuşuruz",
    "2 olsun, diğer detayları sonra konuşuruz", "2 olsun, renk de ona göre", "2 olsun teşekkürler", "2 olsun tamamdır",
    "2 olsun, allah razı olsun", "Merhaba, K olsun", "2 olsun, bakalım teklif ne zaman gelir?", "2 olsun tekrar gönderin",
    "2 olsun eşim de istiyor", "2 olsun teklifi sonra gönderin", "2 olsun, acil gönderin", "2 olsun, renk fark etmez",
    "2 olsun, kapı rengi fark etmez", "2 olsun, teslim günü fark etmez", "2 olsun, belki 2 hafta sonra başlarız",
    "2 olsun, pencereler de aynı kalsın gibi", "2 olsun, o da olur mu pencere 120x180", "2 olsun, teklif ne zaman gelir",
    "2 olsun, ödemeden sonra montaj mı yapılır?", "2 olsun, ödemeden sonra teslim ne zaman?", "2 olsun, faturayı ne zaman kesersiniz?",
    "2 olsun başka değişiklik yok", "2 olsun hayırlı olsun",
    "Hocam merhaba 2 olsun", "Abi merhaba 2 olsun", "Merhaba hocam iyi akşamlar 2 olsun", "Selamünaleyküm 2 olsun",
    "2 olsun süper olmuş eline sağlık", "2 olsun müşteri çok mutlu", "2 olsun kapora ne kadar olacak", "2 olsun montaj ne zaman olur",
    "2 olsun, kapı rengini teslimden sonra mı seçelim?", "2 olsun, rengi görünce mi seçelim?"])
def test_hakem30_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 30 (O1–O3): virgülsüz olumlu söz ("2 olsun değişiklik yok", "müşteri evet dedi", "Allah razı olsun", "planı atın", "montaj ne
    zaman", "teklif pdf olarak gelsin"), ivedilik ("2 olsun acele", "acele bekliyoruz"), numaralı pencere ricası ("2 numaralı pencereyi
    120x180 yapabilir misiniz?"), konusu belli devir ("renk fark etmez", "gerisini sonra konuşuruz") ve önde hitaplı selam ("Hocam merhaba
    2 olsun") açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", [
    "1 olsun değişiklik yok", "1 olsun onaylıyoruz değişiklik istemiyoruz", "1 olsun tamamdır teklifi atın", "1 olsun allah razı olsun",
    "1 olsun müşteri ok verdi", "1 olsun müşteri böyle istiyor", "1 olsun müşterinin seçimi bu", "1 olsun planı atın",
    "1 olsun hemen çizin", "1 olsun fiyat ne kadar", "1 olsun teklif pdf olarak gelsin", "1 olsun aynen", "1 olsun süper",
    "1 olsun güzel olmuş", "1 olsun çok güzel", "Evin kendi çatısı kalsın sonra planı gönderin", "Merhaba, 1 olsun",
    "Merhaba hocam nasılsınız 1 olsun teklif gönderin", "Selamün aleyküm hocam 1 olsun", "Mrb 1 olsun", "1 olsun başka değişiklik yok",
    "1 olsun teklif bekliyoruz", "1 olsun teşekkürler", "1 olsun müşteri beğendi", "1 olsun hemen gönderin",
    "1 olsun, müşteri onayladı, teklif gelsin bakalım", "1 olsun tamamdır", "1 olsun, allah razı olsun", "1 olsun, onayı müşteri verdi",
    "1 olsun, müşterinin seçimi bu", "1 olsun, karar verdik", "1 olsun, müşteri razı", "Evin kendi çatısı kalsın sonra planı gönderin",
    "Hocam merhaba 1 olsun", "1 olsun eline sağlık"])
def test_hakem30_virgulsuz_olumlu_onay(tmp_path, metin):
    """Tur 30 (O1'in evin çatısı yüzü): virgülsüz olumlu söz ("1 olsun değişiklik yok", "1 olsun müşteri ok verdi", "1 olsun planı atın",
    "1 olsun aynen") ve bildirilmiş seçim ("onayı müşteri verdi", "müşteri razı") evin çatısının onayıdır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 31: fiyatı bekleyen soru, çatı modelinin devri ve zamirli istek kayıt almaz; konusu belli devir, bildirilmiş karar ve
# başka konunun modeli açık seçimi bekletmez
@pytest.mark.parametrize("metin", [
    "2 olsun, karar müşterinindir", "1 olsun, ne zaman olursa olsun fark etmez çatı size kalmış", "1 olsun değişiklik olabilir",
    "1 olsun müşteri hayır dedi", "1 olsun planı atın bakalım", "1 olsun çizin müşteri bakacak", "1 olsun montaj ne zaman belli değil",
    "1 olsun aslında emin değilim", "2 olsun tekrar düşünelim", "1 olsun bu mu", "1 olsun acele etmeyin sonra", "1 olsun acele etmeyin",
    "2 olsun acil değil", "2 olsun ama acele", "1 olsun, müşteri beğenir gibi", "1 olsun, müşteri onayı gelince",
    "1 olsun onay gelince teklif atın", "1 olsun, karar müşterinin", "1 olsun, son söz müşterinin", "1 olsun, son karar eşinin",
    "1 olsun, karar eşine", "1 olsun karar eşinde", "2 olsun müşteri onay vermedi", "2 olsun müşteri onay verecek mi",
    "2 olsun hangisi daha iyi", "2 olsun hangisi ucuz", "2 olsun mu", "2 olsun olur mu acaba", "2 olsun ama emin değilim",
    "1 olsun ya da diğeri", "2 olsun mu dersiniz", "1 olsun mu dersiniz", "2 olsun derim ama müşteri bilir",
    "2 olsun dedim ama müşteri bakacak", "1 olsun, ödemeyi yapınca onaylarız", "2 olsun ödemeden sonra onaylarız",
    "1 olsun ödeme yapılınca onay veririz", "1 olsun, ama onayı ödemeden sonra", "1 olsun, fark eder mi", "2 olsun fark eder mi",
    "1 olsun, açıkçası fark etmez", "1 olsun, bana kalırsa fark etmez", "1 olsun, bizim için fark etmez",
    "1 olsun, benim açımdan fark etmez", "1 olsun, ikisi de fark etmez", "1 olsun, her ikisi de fark etmez",
    "1 olsun, hangisi olsa fark etmez", "1 olsun, müşteriye göre fark etmez", "1 olsun, çatı fark etmez",
    "1 olsun, kırma ya da beşik fark etmez", "1 olsun, 1 ya da 2 fark etmez", "1 olsun, size kalmış", "1 olsun, siz seçin",
    "2 olsun, siz karar verin", "1 olsun, fark etmez artık", "1 olsun, inanın fark etmez", "1 olsun valla fark etmez",
    "2 olsun fark etmez", "2 olsun, bakalım fiyat ne kadar olacak?", "2 olsun, fiyat ne kadar bakalım?", "1 olsun, teklif sonra",
    "1 olsun, bunu da gönderin", "2 olsun, galiba müşteri istedi", "2 olsun müşteri galiba istedi", "2 olsun, müşteri istedi sanırım",
    "2 olsun, çatı modeli fark etmez", "1 olsun, modeli fark etmez", "1 olsun, ödemeden sonra onaylarız",
    "2 olsun, teslimden sonra mı onaylayalım?", "2 olsun diğerine de bakarız", "2 olsun, diğerine de bakarız",
    "2 olsun, başkasına da bakalım", "2 olsun belki diğeri", "2 olsun, tamam gibi", "1 olsun tamam gibi", "1 olsun, ama emin değilim",
    "1 olsun ama karar müşteride", "1 olsun, karar müşteriyle", "1 olsun, karar müşteri ile", "1 olsun, bakalım fiyat ne kadar olacak?",
    "1 olsun, bakalım fiyat ne olacak?", "1 olsun, bakalım fiyatı ne kadar?", "1 olsun, bakalım kaç para tutar?",
    "1 olsun, görelim fiyat ne olacak?", "1 olsun, bakalım fiyat uygun mu?", "1 olsun, çatı modeli fark etmez",
    "1 olsun, model fark etmez", "1 olsun, modeli size bırakıyorum", "1 olsun, modelini siz seçin", "1 olsun, kaç olursa fark etmez",
    "1 olsun, kaç numara olursa fark etmez", "1 olsun, kaç olsa fark etmez", "1 olsun onu da çizin", "1 olsun bunu da çizin",
    "1 olsun, onu da çizin", "1 olsun onu da hazırlayın", "1 olsun plan sonra", "1 olsun çizim sonra", "1 olsun planı sonra",
    "1 olsun, plan sonra", "2 olsun diğerini de konuşuruz", "1 olsun o da olur", "1 olsun bu da olur", "1 olsun müşteri o da olur dedi",
    "1 olsun diğeri de olur", "1 olsun hayırlısı", "1 olsun, tercih müşteriye", "1 olsun, onay eşinde", "1 olsun, inisiyatif müşteride",
    "1 olsun, takdir müşteriye", "1 olsun, bu da olur müşteri için", "1 olsun, o da olur bu da", "1 olsun, olsun gibi",
    "1 olsun, kalsın gibi düşündük", "2 olsun, şu da olur", "2 olsun, öteki de olur", "2 olsun, diğeri de olabilir",
    "2 olsun, bu da olur bence", "1 olsun aslında 2 de olur", "1 olsun, aslında 2 de olabilir", "2 olsun, belki de 1",
    "1 olsun belki de 2", "1 olsun, ödemeyle birlikte mi onaylayalım?", "1 olsun, montajla beraber mi onaylayalım?",
    "1 olsun, faturayla birlikte mi onay verelim?", "1 olsun, teslimden itibaren mi onaylayalım?",
    "1 olsun, ödeme yapınca mı onay verelim?", "1 olsun, kararımızı kaporayla birlikte mi verelim?", "1 olsun, müşteri seçti bakarız",
    "1 olsun, acelemiz yok", "1 olsun, acelesi yok", "1 olsun, fark etmez ya, teslim tarihi önemli", "2 olsun, bakalım ne olacak?",
    "2 olsun, müşteri ne der bakalım?", "1 olsun, karar eşiyle", "2 olsun, görelim fiyat ne olacak?", "2 olsun, kaç olursa fark etmez",
    "2 olsun, model fark etmez"])
def test_hakem31_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 31 (Y1, Y2, Y4, O6, O7): fiyatı bekleyen soru ("bakalım fiyat ne kadar olacak?", "görelim fiyat ne olacak?"), çatı modelinin
    ya da numaranın devri ("çatı modeli fark etmez", "modeli size bırakıyorum", "kaç olursa fark etmez"), zamirli ek istek ("onu da
    çizin", "bunu da çizin", "plan sonra") ve "diğerine de bakarız" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, boyası fark etmez", "2 olsun, kaç kişi gelirse fark etmez", "2 olsun onay verildi",
    "2 olsun müşteri onay verdi teklif gönderin", "2 olsun teklif ne zaman gelecek", "2 olsun hemen gönderin lütfen",
    "2 olsun çizimi bekliyoruz", "2 olsun teşekkürler hocam iyi çalışmalar", "2 olsun hayırlı işler", "2 olsun, ödemeyi yarın yaparız",
    "2 olsun, renk fark eder mi", "2 olsun, rengini siz seçin", "2 olsun, rengi size kalmış", "2 olsun, çatı rengi fark etmez",
    "2 olsun, ödeme şekli fark etmez", "2 olsun, nakliye fark etmez", "2 olsun, montaj günü fark etmez", "2 olsun, kapı kolu size kalmış",
    "2 olsun, banyo seramiği size kalmış", "2 olsun, iç kapılar fark etmez", "2 olsun, zemin fark etmez",
    "2 olsun, fayans rengi fark etmez", "2 olsun, döşeme fark etmez", "2 olsun, izolasyon fark etmez", "2 olsun, yalıtım fark etmez",
    "2 olsun, pencere fark etmez", "2 olsun, PVC rengi fark etmez", "2 olsun, montaj fiyatına bakalım mı?",
    "2 olsun, teklifi sonra gönderin", "2 olsun, müşteri istedi bence çok güzel oldu", "2 olsun, klozet modeli fark etmez",
    "2 olsun, kombi modelini siz seçin", "2 olsun, kapıları montajdan sonra onaylarız", "2 olsun, seramiği teslimden sonra mı seçelim?",
    "2 olsun, diğer konuları yarın konuşuruz", "2 olsun diğer işleri sonra konuşuruz", "2 olsun, başka konuları sonra konuşuruz",
    "2 olsun, belki diğer evde de yaparız", "2 olsun iki usta yeter mi", "2 olsun tarih yarın netleşecek",
    "2 olsun, sabah ya da akşam fark etmez", "2 olsun, yarın ya da bugün fark etmez", "2 olsun, yarın da olur bugün de fark etmez",
    "2 olsun, pazartesi ya da salı fark etmez", "2 olsun, teklifi mailden ya da buradan atın fark etmez",
    "2 olsun, mail ya da whatsapp fark etmez", "2 olsun, telefonla ya da mesajla fark etmez", "2 olsun, teklif pdf ya da excel fark etmez",
    "2 olsun, teklif bugün ya da yarın fark etmez", "2 olsun, teklif yarın da olur fark etmez", "2 olsun, marka fark etmez",
    "2 olsun, maliyet fark etmez", "2 olsun, para fark etmez", "2 olsun, kargo fark etmez", "2 olsun, vinç fark etmez",
    "2 olsun, peşinat fark etmez", "2 olsun, adres fark etmez", "2 olsun, kalınlık fark etmez", "2 olsun, ölçü fark etmez",
    "2 olsun, dış cephe fark etmez", "2 olsun, kiremit fark etmez", "2 olsun, ekibi size bırakıyorum",
    "2 olsun, pdf ya da resim fark etmez", "2 olsun, kiremit desen fark etmez", "Müşteri kararı: 2 olsun", "Müşteri kararı, 2 olsun",
    "Müşteri kararı: 2", "Müşteri tercihi: 2 olsun", "Müşteri onayı: 2 olsun", "Müşteri onayı, 2 olsun", "2 olsun, müşteri kararı",
    "2 olsun, müşteri tercihi", "2 olsun, müşteri onayı", "2 olsun müşteri onayı", "2 olsun, müşteri seçimi", "2 olsun, eşi tercihi",
    "2 olsun, müşteri onayladı bence süper", "2 olsun, müşteri onayladı bence de güzel", "2 olsun, müşteri seçti bence de uygun",
    "2 olsun müşteri istedi bence de mantıklı", "2 olsun müşteri istedi sanırım teklif yarın gelir",
    "2 olsun, kapıları montajdan sonra mı onaylayalım?", "2 olsun, seramikleri teslimden önce mi onaylayalım?",
    "2 olsun, rengi ödemeden sonra mı onaylayalım?", "2 olsun, boyayı montajdan sonra mı onaylayalım?",
    "2 olsun, faturayı montajdan sonra mı onaylayalım?", "2 olsun, ödemeyi teslimden sonra mı onaylayalım?",
    "2 olsun, pencereleri ödeme yapınca mı onaylayalım?", "2 olsun, parkeyi teslimden önce mi onaylayalım?",
    "2 olsun, kapıları montaj bitince mi onaylayalım?", "2 olsun, taksiti kaporadan sonra mı onaylayalım?",
    "2 olsun, ebatları montaja göre mi onaylayalım?", "2 olsun, ölçüleri montaja kadar mı onaylayalım?",
    "2 olsun, rengine montajdan sonra mı karar verelim?", "2 olsun, desene ödemeden sonra mı karar verelim?",
    "2 olsun, seramiğe ustayla birlikte mi karar verelim?", "2 olsun, renge numuneyi görünce mi karar verelim?",
    "2 olsun, klozet modelini sonra mı seçelim?", "2 olsun, batarya modelini sonra mı seçelim?",
    "2 olsun, kombi modelini sonra mı seçelim?", "2 olsun, kiremit modelini sonra mı seçelim?",
    "2 olsun, korkuluk modelini sonra mı seçelim?", "2 olsun, belki diğer evde de bunu yaparız", "Hocam günaydın 2 olsun kolay gelsin",
    "Usta merhaba 2 olsun", "Kardeşim selam 2 olsun", "Merhaba iyi günler 2 olsun", "Hocam merhaba nasılsınız 2 olsun",
    "2 olsun montaj ne zaman başlar", "2 olsun nakliye ne kadar", "2 olsun ekip kaç kişi gelir", "2 olsun sevk ne zaman",
    "2 olsun planı hazırlar mısınız", "2 olsun çizip gönderin", "2 olsun bugün atabilir misiniz", "2 olsun müşteri bunu istiyor",
    "2 olsun müşterinin onayı var", "2 olsun hocam ellerinize sağlık teklif bekliyoruz", "2 olsun, montaj ne zaman olursa fark etmez",
    "2 olsun, mutfak dolabı modelini sonra mı seçelim?", "2 olsun, kapı rengine montajdan sonra mı karar verelim?",
    "2 olsun, teslim tarihine ödemeyle birlikte mi karar verelim?", "2 olsun, montaj tarihini kaporadan sonra mı onaylayalım?",
    "2 olsun, müşteri onaylı", "2 olsun, müşteri onayı ile", "2 olsun, müşteri kararıdır", "2 olsun, bence de en iyisi bu",
    "2 olsun, bizce de uygun, müşteri onayladı", "2 olsun, kapı rengini ödemeden sonra mı onaylayalım?",
    "2 olsun, kombi modelini sonra seçeriz", "Çatı 2 olsun ayrıntıları yarın konuşalım", "Çatı K olsun kalanını yarın konuşuruz",
    "Çatı 2 olsun tarih yarın netleşecek", "Çatı 2 olsun öteki işleri yarın hallederiz"])
def test_hakem31_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 31 (O1–O5, tur 30'dan kalan O1): konusu belli devir ("sabah ya da akşam fark etmez", "mail ya da whatsapp fark etmez",
    "ekibi size bırakıyorum"), bildirilmiş karar ("Müşteri kararı: 2", "2 olsun, müşteri onayı"), görüş sözü ("müşteri onayladı bence
    süper"), başka konunun zamanı ("kapıları montajdan sonra mı onaylayalım?") ve modeli ("klozet modelini sonra mı seçelim?") açık
    seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", [
    "1 olsun karar verildi", "1 olsun onay verildi", "1 olsun, hemen gönderin", "1 olsun onay için sorun yok", "Hocam selam 1 olsun",
    "Abi selamlar 1 olsun teklif gönderin", "1 olsun, müşteriyle karar verdik", "1 olsun böyle", "1 olsun müşteri olur verdi"])
def test_hakem31_olumlu_soz_onay(tmp_path, metin):
    """Tur 31 (O1–O3'ün evin çatısı yüzü): konusu belli devir ve bildirilmiş karar evin çatısının onayıdır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 32: seçimin devri kara listeyle (bilinmeyen söz kararsız), bitişik olmayan tahmin, fiyatı ve teklifi bekleyen soru kayıt
# almaz; işin devri, başka işin fiyatı, olayın zamanı ve aktarılan söz açık seçimi bekletmez
@pytest.mark.parametrize("metin", [
    "1 olsun, diğerine de bakarız", "1 olsun, çatıyı sonra konuşuruz", "1 olsun, gerisini konuşuruz ama çatı belli değil",
    "1 olsun, çatı tipi fark etmez", "1 olsun, tip fark etmez", "1 olsun, çatı türü fark etmez", "1 olsun, neyse fark etmez",
    "1 olsun, ne bileyim fark etmez", "1 olsun, seçimi size bırakıyorum", "1 olsun, uygun olanı siz seçin",
    "1 olsun, maliyet açısından fark etmez", "1 olsun, fiyat olarak fark etmez", "1 olsun, bence müşteri de onayladı",
    "1 olsun, galiba müşteri onay verdi", "1 olsun, müşteri istedi bence", "1 olsun, bakalım teklif ne olacak?",
    "1 olsun, bakalım maliyeti ne olur?", "1 olsun, bakalım ne kadar tutar?", "1 olsun, ödemeyi yaptıktan sonra mı onaylayalım?",
    "1 olsun, ustayla birlikte mi onaylayalım?", "1 olsun, belki diğer çatı", "1 olsun, temelde fark etmez",
    "1 olsun, fark etmez yarın konuşuruz", "1 olsun onay için müşteri", "1 olsun, müşteri ile karar", "1 olsun, son modeli fark etmez",
    "2 olsun, acele gerek yok", "1 olsun, ikisi de fark etmez valla", "1 olsun, renk olarak fark etmez", "1 olsun, birini siz seçin",
    "1 olsun, çatı şekli fark etmez", "1 olsun, çatı seçeneği fark etmez", "1 olsun, çatının şekli fark etmez",
    "1 olsun, çatının tipi fark etmez", "1 olsun, çatı olarak fark etmez", "1 olsun, şekli fark etmez", "1 olsun, seçeneği fark etmez",
    "1 olsun, numarası fark etmez", "1 olsun, çatı tipi çok fark etmez", "1 olsun, seçenekler arasında fark etmez",
    "1 olsun, birincisi ya da ikincisi fark etmez", "1 olsun, ne seçerseniz fark etmez", "Çatı tipi fark etmez, 1 olsun",
    "Merhaba 1 olsun. Çatı tipi fark etmez.", "1 olsun, çatı seçimini size bırakıyorum", "1 olsun, seçimini size bırakıyorum",
    "1 olsun, tercihini size bırakıyorum", "1 olsun, çatı tercihini size bırakıyorum", "1 olsun, tercihinizi size bırakıyorum",
    "1 olsun, uygun olanı size bırakıyorum", "Tercihini size bırakıyorum, 1 olsun", "1 olsun, bence müşteri bunu seçti",
    "1 olsun, müşteri bence bunu seçti", "1 olsun, müşteri bence de bunu seçti", "Bence müşteri de onayladı, 1 olsun",
    "2 olsun, çatı tipi fark etmez", "2 olsun, tip fark etmez", "2 olsun, çatı seçimini size bırakıyorum",
    "2 olsun, uygun olanı size bırakıyorum", "2 olsun, neyse fark etmez", "2 olsun, birincisi ya da ikincisi fark etmez",
    "2 olsun, çatı seçeneği fark etmez", "2 olsun, ne bileyim fark etmez", "2 olsun, şey fark etmez", "2 olsun, müşteri bence bunu seçti",
    "2 olsun, galiba müşteri de onayladı", "2 olsun, müşteri galiba onay verdi", "2 olsun, sanırım müşteri tamam dedi",
    "2 olsun, ödemeyi yaptıktan sonra mı onaylayalım?", "2 olsun, montajı bitirdikten sonra mı onaylayalım?",
    "2 olsun, kaporayı yatırdıktan sonra mı onaylayalım?", "2 olsun, faturayı kestikten sonra mı onaylayalım?",
    "2 olsun, ölçüleri aldıktan sonra mı onaylayalım?", "2 olsun, ödemeyi yaptıktan sonra mı onay verelim?",
    "2 olsun, kaporayı verdikten sonra mı onaylayalım?", "2 olsun, ustayla birlikte mi onaylayalım?", "2 olsun, belki diğer çatı",
    "2 olsun, belki diğer seçenek", "2 olsun, belki diğerleri", "2 olsun, belki diğer model", "2 olsun, belki de diğer çatı",
    "2 olsun, son modeli sonra mı seçelim?", "1 olsun, evin modeli fark etmez", "1 olsun, çatının modeli fark etmez",
    "1 olsun, kendi modeli fark etmez", "1 olsun, çatısını siz seçin", "1 olsun, sen seç", "1 olsun, siz belirleyin",
    "1 olsun, seçim size kalsın", "1 olsun, size kalsın", "1 olsun, sana kalmış", "1 olsun, tercih size kalmış",
    "1 olsun, onay müşteri ile", "1 olsun, tercih müşteri ile", "1 olsun, tamam gibi", "1 olsun, olur gibi", "1 olsun, onu da gönderin",
    "1 olsun, bunu da yapın", "1 olsun, çizim sonra", "1 olsun, pdf sonra", "1 olsun, plan ve teklif sonra", "1 olsun bu da güzel",
    "1 olsun, bakalım fiyatlar nasıl?", "1 olsun, bakalım fiyat uygun olur mu?", "1 olsun, bakalım toplam tutar ne olur?",
    "1 olsun, müşteri için çatı fark etmez", "1 olsun, valla abi fark etmez", "1 olsun, bizim için hiç fark etmez",
    "1 olsun, açıkçası pek fark etmez", "1 olsun, hangisini çizerseniz fark etmez", "1 olsun, montaj bittikten sonra mı onaylayalım?",
    "1 olsun, ödeme yapıldıktan sonra mı onaylayalım?", "1 olsun, kapora yatınca mı onaylayalım?", "1 olsun çatı yarın netleşecek",
    "2 olsun çatı yarın netleşecek", "1 olsun tarih ve çatı yarın netleşecek", "2 olsun, ikisi de olur", "1 olsun, belki diğer de olur",
    "1 olsun, belki diğer", "1 olsun müşteri istedi ama bence emin değil", "1 olsun, bakalım ne kadar olacak?",
    "1 olsun, bakalım maliyet ne olur?", "1 olsun, görelim toplam ne kadar?", "1 olsun, bakalım teklif uygun mu?",
    "1 olsun, bakalım maliyeti ne olacak?", "1 olsun. Uygun olanı siz seçin.", "1 olsun, onay için müşteri",
    "1 olsun, çatı modeli şekli fark etmez", "2 olsun, bakalım maliyet ne olur?", "2 olsun, bakalım teklif uygun mu?",
    "2 olsun, bakalım ne kadar olacak?", "2 olsun, uygun olanı siz seçin", "2 olsun, müşteri ile karar"])
def test_hakem32_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 32 (Y1–Y3, önceden var Yüksek, O1, O2, O4, O8): seçimin devri ("çatı tipi fark etmez", "tercihini size bırakıyorum", "neyse
    fark etmez", "maliyet açısından fark etmez"), bitişik olmayan tahmin ("bence müşteri de onayladı"), fiyatı ya da teklifi bekleyen soru
    ("bakalım ne kadar olacak?", "bakalım teklif uygun mu?"), "onay için müşteri", "müşteri ile karar", "belki diğer çatı", "ustayla
    birlikte mi onaylayalım?", "ödemeyi yaptıktan sonra mı onaylayalım?" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, tezgah fark etmez", "2 olsun, kombi markası fark etmez", "2 olsun, teslim ne zaman olursa olsun fark etmez",
    "2 olsun, siz seçin demiştiniz", "2 olsun, sen seç dedin", "2 olsun, müşteri onayladı bence çok güzel oldu",
    "2 olsun, bakalım vinç fiyatı ne kadar?", "2 olsun, bakalım montaj ne kadar sürer?", "2 olsun acil gerek", "2 olsun, perde fark etmez",
    "2 olsun, elektrik tesisatı size kalmış", "2 olsun, teklif maile de whatsapp a da fark etmez",
    "2 olsun, bakalım kurulum fiyatı ne kadar?", "2 olsun, bakalım kargo ücreti ne kadar?", "2 olsun, bakalım kombi fiyatı ne kadar?",
    "2 olsun, bakalım temel fiyatı ne kadar?", "2 olsun, bakalım sevkiyat ücreti ne kadar?",
    "2 olsun, bakalım elektrik tesisatı ücreti ne kadar?", "2 olsun. Bakalım kurulum fiyatı ne kadar?", "2 olsun hemen gerek",
    "2 olsun, gününü siz seçin", "2 olsun, saati siz belirleyin", "2 olsun, klozeti siz seçin",
    "2 olsun, öğleden sonra ya da akşam fark etmez", "2 olsun, haftaiçi ya da haftasonu fark etmez",
    "2 olsun, cuma veya cumartesi fark etmez", "2 olsun, vinci size bırakıyorum", "2 olsun, telefon ya da whatsapp fark etmez",
    "2 olsun, teklif yarın olur fark etmez", "2 olsun, montaj ekibini size bırakıyorum", "2 olsun, bakalım montaj fiyatı ne kadar?",
    "2 olsun, bakalım pencere fiyatı ne kadar?", "2 olsun, bakalım taksit ne kadar?", "2 olsun, belki diğer projede de kullanırız",
    "2 olsun, belki diğer bayilere de gösteririz", "2 olsun, bence de güzel müşteri onayladı", "2 olsun sorun yok", "2 olsun problem yok",
    "2 olsun onay için sorun yok", "2 olsun ekip yeterli mi", "2 olsun ayrıntıları yarın konuşalım", "2 olsun gerisi yarın belli olur",
    "2 olsun. Sabah ya da akşam fark etmez.", "2 olsun, kapı rengini kaporayı yatırdıktan sonra mı onaylayalım?",
    "2 olsun planı sonra atın"])
def test_hakem32_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 32 (O5–O7, s216, önceden var Orta): işin devri ("montaj günü fark etmez", "klozeti siz seçin", "zemin fark etmez", "kaporayı
    ne zaman isterseniz"), başka işin fiyatı ("bakalım vinç fiyatı ne kadar?"), ivedilik ("acil gerek"), aktarılan söz ("siz seçin
    demiştiniz", "sen seç dedin"), "seramiğe ustayla birlikte mi karar verelim?" ve "gerisini sonra konuşuruz" açık seçimi soruya
    çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", [
    "Evin kendi çatısı kalsın gerisini yarın konuşuruz", "1 olsun, gerisini sonra konuşuruz", "1 olsun gerisini sonra konuşuruz",
    "1 olsun. Detayları yarın konuşalım.", "1 olsun, diğer konuları sonra hallederiz", "1 olsun, ayrıntıları sonra konuşuruz abi",
    "1 olsun, teslim ne zaman olursa olsun fark etmez", "1 olsun, müşteri onayladı bence süper", "1 olsun, mail ya da whatsapp fark etmez",
    "1 olsun sorun yok", "1 olsun, teklifi sonra gönderin", "1 olsun, teklif bekliyoruz"])
def test_hakem32_olumlu_soz_onay(tmp_path, metin):
    """Tur 32: öteki konuyu sonraya bırakma ("1 olsun, gerisini sonra konuşuruz", "detayları yarın konuşalım"; önceden "isteğinizi plana
    uygulayamadım … kaydetmedim"), işin zamanı ("teslim ne zaman olursa olsun fark etmez") ve seçime görüş ("müşteri onayladı bence süper")
    evin çatısının onayıdır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 33: fiyatın sahibi yalnız evin iş kalemi, bayinin kendi devri ("siz seçin dedim") kayıt almaz; işi anan bakış sözü,
# iş kaleminin seçimi, bayinin katılması ("bence de olur") ve ölçünün "ne kadar"ı açık seçimi bekletmez
@pytest.mark.parametrize("metin", [
    "1 olsun, bakalım bu modelin fiyatı ne kadar?", "1 olsun, bakalım en iyi fiyat ne olur?", "1 olsun, bakalım müşteriye fiyat ne olur?",
    "1 olsun, bakalım KDV dahil fiyat ne kadar?", "1 olsun, bakalım güncel fiyat ne olur?", "1 olsun, bakalım ekstra masraf ne kadar?",
    "1 olsun, bakalım metrekare fiyatı ne kadar?", "1 olsun, bakalım fark maliyeti ne olur?", "1 olsun, bakalım bu işin fiyatı ne kadar?",
    "1 olsun, bakalım evin toplam fiyatı ne kadar?", "1 olsun, bakalım toplam ne kadar?", "1 olsun, bakalım güncel toplam ne kadar?",
    "1 olsun, bakalım toplam kaç olur?", "1 olsun, bakalım bu haliyle ne kadar olur?", "1 olsun, bakalım kaç gün sürer ne kadar olur?",
    "1 olsun, bakalım kaç günde biter ne kadar tutar?", "1 olsun, bakalım vinç ve toplam fiyat ne kadar?",
    "1 olsun, bakalım yarın fiyat ne olur?", "1 olsun, bakalım şimdi fiyat ne olur?", "1 olsun, bakalım prefabrik fiyatı ne kadar?",
    "1 olsun, siz seçin dedim", "1 olsun, siz seçin dedik", "1 olsun, sen seç demiştim", "1 olsun, siz seçin dediğimiz gibi",
    "1 olsun, kişisel olarak fark etmez", "1 olsun, para olarak fark etmez", "1 olsun, bugün karar size kalmış",
    "1 olsun, o zaman karar size kalmış", "1 olsun, yarın seçimi size bırakıyorum", "1 olsun, ev tipi fark etmez",
    "1 olsun, model seçimini size bırakıyorum", "1 olsun, şimdi seçim size kalmış", "1 olsun, müşteri istedi sanırım olur",
    "1 olsun, müşteri istedi bence olmaz", "1 olsun, müşteri istedi bence olur herhalde",
    "1 olsun, müşteri istedi bence de olur ama emin değilim", "1 olsun, bence müşteri iyi seçer",
    "1 olsun, yarın da olur görünüş fark etmez", "1 olsun, ev modeli fark etmez", "1 olsun, prefabrik modeli fark etmez",
    "1 olsun, müşteri söyledi model fark etmez", "1 olsun, görünüşü fark etmez", "1 olsun, yarın gelse de görünüşü fark etmez",
    "2 olsun, müşteri söyledi model fark etmez", "2 olsun, yarın da olur görünüş fark etmez", "1 olsun, belki diğer model",
    "2 olsun, kombinasyon fark etmez", "1 olsun, kombinasyon fark etmez", "1 olsun, bakalım modelin fiyatı ne kadar?",
    "1 olsun, bakalım bu seçeneğin fiyatı ne kadar?", "1 olsun, bakalım uygun fiyat olur mu?", "1 olsun, bakalım ev fiyatı ne kadar?",
    "1 olsun, bakalım bu planın fiyatı ne kadar?", "1 olsun, bakalım bu haliyle fiyat ne olur?",
    "1 olsun, bakalım bu şekilde fiyat ne olur?", "1 olsun, bakalım bu modelin fiyatı uygun mu?",
    "1 olsun, bakalım en uygun fiyat ne olur?", "1 olsun, bakalım modelin toplam fiyatı ne kadar?",
    "1 olsun, bakalım fark fiyatı ne olur?", "1 olsun, görelim modelin fiyatı ne kadar?", "1 olsun. Bakalım bu modelin fiyatı ne kadar?",
    "Merhaba 1 olsun, bakalım bu modelin fiyatı ne kadar?", "1 olsun hocam, bakalım modelin fiyatı ne kadar?",
    "1 olsun, size siz seçin dedim", "2 olsun, bakalım bu modelin fiyatı ne kadar?", "2 olsun, bakalım müşteriye fiyat ne olur?",
    "2 olsun, bakalım ev fiyatı ne kadar?", "2 olsun, bakalım en iyi fiyat ne olur?", "2 olsun, bakalım uygun fiyat olur mu?",
    "2 olsun, bakalım güncel fiyat ne olur?", "2 olsun, bakalım bu işin fiyatı ne kadar?", "2 olsun, siz seçin dedim",
    "2 olsun, bakalım ekstra masraf ne kadar?", "2 olsun, bakalım KDV dahil fiyat ne kadar?",
    "2 olsun, bakalım metrekare fiyatı ne kadar?", "1 olsun, eğim fark etmez", "1 olsun, görünüş fark etmez",
    "1 olsun, çatının görünüşü fark etmez", "1 olsun, tasarımı size bırakıyorum", "1 olsun, dizaynı size bırakıyorum",
    "1 olsun, firma olarak fark etmez", "1 olsun, şu an fark etmez", "1 olsun, ton olarak fark etmez",
    "1 olsun, bütçe açısından fark etmez", "1 olsun, firma adına fark etmez", "1 olsun, bakalım bunun fiyatı ne kadar?",
    "1 olsun, bakalım toplam maliyet ne olur?", "1 olsun, bakalım bu teklif ne olur?", "1 olsun, bakalım ötekinin fiyatı ne kadar?",
    "1 olsun, bakalım diğerinin fiyatı ne kadar?", "1 olsun, bakalım bu çatının fiyatı ne kadar?",
    "1 olsun, gerisini sonra konuşuruz çatı dahil", "1 olsun, gerisini çatıyla birlikte sonra konuşuruz",
    "1 olsun, diğerlerini sonra konuşuruz", "1 olsun, size kaldı bu iş", "1 olsun, size kalıyor", "1 olsun, sizlere kalmış",
    "1 olsun, müşteriyle karar", "1 olsun, uygun modeli siz seçin", "1 olsun, müşteri onayladı sanırım ama yarın teyit ederim",
    "2 olsun, maliyet açısından fark etmez", "2 olsun, kapıyı taktıktan sonra mı onaylayalım?",
    "2 olsun, rengi gördükten sonra mı onaylayalım?", "2 olsun, müşteri galiba onu seçti",
    "2 olsun, müşteri onayladı sanırım ama yarın teyit ederim", "2 olsun, yeni modeli sonra mı seçelim?", "2 olsun, onay için müşteri",
    "2 olsun, gerisini sonra konuşuruz çatı dahil", "2 olsun, diğerlerini sonra konuşuruz", "2 olsun, size kaldı bu iş",
    "2 olsun, bakalım diğerinin fiyatı ne kadar?", "1 olsun, bakalım bu modelin maliyeti ne olur?",
    "1 olsun, bakalım bu seçeneğin maliyeti ne olur?", "1 olsun, bakalım müşteriye maliyet ne olur?",
    "1 olsun, bakalım müşteriye teklif ne olur?", "2 olsun, telefonda konuştuk zaten görünüşü fark etmez"])
def test_hakem33_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 33 (Y1, Y2, önceden var Yüksek, s221): fiyatı bekleyen soru ("bakalım bu modelin fiyatı ne kadar?", "bakalım en iyi fiyat ne
    olur?", "bakalım müşteriye maliyet ne olur?"), bayinin kendi devri ("siz seçin dedim", "sen seç demiştim"), devrin hemen önündeki
    bilinmeyen söz ("yarın da olur görünüş fark etmez", "müşteri söyledi model fark etmez"), zaman zarfı ("bugün karar size kalmış") ve
    tahmin ("müşteri istedi sanırım olur") kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, bakalım süre ne kadar?", "2 olsun, kurulum günü için fark etmez", "2 olsun, nakit olarak da kart olarak da fark etmez",
    "2 olsun, parke çeşidi fark etmez", "2 olsun, gönderim şekli fark etmez", "2 olsun, bence müşteri doğru seçti",
    "2 olsun, belki diğer planda da kullanırız", "2 olsun, sonrası size kalmış", "2 olsun, sabah için de akşam için de fark etmez",
    "2 olsun, tarih konusunda fark etmez", "2 olsun, gün olarak fark etmez", "2 olsun, saat olarak fark etmez",
    "2 olsun, zaman konusunda fark etmez", "2 olsun, cumartesi için de pazar için de fark etmez", "2 olsun, kombi için fark etmez",
    "2 olsun, vinç için fark etmez", "2 olsun, kargo olarak fark etmez", "Merhaba 2 olsun, gün olarak fark etmez",
    "2 olsun, seramik seçimini size bırakıyorum", "2 olsun, fayans tercihini size bırakıyorum", "2 olsun, zemin seçimini size bırakıyorum",
    "2 olsun, kombi tipi fark etmez", "2 olsun, klozet tipi fark etmez", "2 olsun, zemin türü fark etmez",
    "2 olsun, tezgah tipini size bırakıyorum", "2 olsun, seramik seçimini siz belirleyin",
    "Merhaba 2 olsun, fayans seçimini size bırakıyoruz", "2 olsun, müşteri istedi bence de olur",
    "2 olsun, müşteri onayladı bence de tamam", "2 olsun, müşteri seçti bence de en iyisi", "2 olsun, müşteri onayladı bence sorun yok",
    "2 olsun, müşteri onayladı bence de", "2 olsun, müşteri kabul etti bence de olur", "2 olsun, müşteri beğendi bence de olur",
    "2 olsun abi müşteri istedi bence de olur", "Merhaba 2 olsun. Müşteri istedi bence de olur.", "Müşteri istedi bence de olur, 2 olsun",
    "2 olsun, bence müşteri iyi karar verdi", "2 olsun, müşteri istedi bence de en mantıklısı", "2 olsun, bakalım toplam kaç gün?",
    "2 olsun, bakalım toplam kaç gün sürer?", "2 olsun, bakalım alan ne kadar?", "2 olsun, bakalım yükseklik ne kadar olur?",
    "2 olsun, bakalım toplam kaç panel gider?", "2 olsun, bakalım toplamda kaç metrekare olur?",
    "Merhaba 2 olsun. Bakalım toplam kaç gün.", "2 olsun, bakalım peşinat ne kadar olur?", "2 olsun, montaj için gün fark etmez",
    "2 olsun, ödeme olarak nakit ya da kart fark etmez", "2 olsun, kurulum için gün fark etmez", "2 olsun, teslimat için gün fark etmez",
    "2 olsun, iletişim olarak mail ya da whatsapp fark etmez", "2 olsun, kombi modeli fark etmez", "2 olsun, acil gerek",
    "2 olsun, bakalım kurulum ücreti ne kadar?", "2 olsun, bakalım teklif nasıl gelir?", "2 olsun, bakalım teslim ne kadar sürer?",
    "2 olsun, bakalım montaj toplam kaç gün sürer?", "2 olsun, toplam kaç gün?", "2 olsun, rengi ustayla birlikte mi seçelim?",
    "2 olsun, seramiği ustayla birlikte mi onaylayalım?", "2 olsun, kombi modeli sonra mı seçelim?",
    "2 olsun, müşteri onayladı bence de mantıklı", "2 olsun, müşteri onayladı bence de iyi olur",
    "2 olsun. Müşteri istedi, bence de olur."])
def test_hakem33_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 33 (O2–O6, s220): işi anan bakış sözü ("tarih konusunda", "sabah için de akşam için de", "gün olarak", "kombi için fark
    etmez"), iş kaleminin seçimi ("seramik seçimini size bırakıyorum", "kombi tipi fark etmez"), bayinin katılması ("müşteri istedi bence
    de olur", "bence müşteri doğru seçti"), ölçünün "toplam / ne kadar"ı ("bakalım toplam kaç gün?", "bakalım alan ne kadar?"), "belki
    diğer planda", "sonrası size kalmış" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, bakalım toplam kaç gün?", "1 olsun, müşteri onayladı bence de tamam", "1 olsun, müşteri seçti bence de en iyisi",
    "1 olsun, müşteri onayladı bence sorun yok", "1 olsun, müşteri onayladı bence de", "1 olsun, bence müşteri iyi karar verdi",
    "1 olsun, başka konuları sonra konuşuruz", "1 olsun, tarihleri sonra konuşuruz", "Abi 1 olsun, gerisini yarın konuşuruz",
    "1 olsun, müşteri onayladı bence de güzel"])
def test_hakem33_olumlu_soz_onay(tmp_path, metin):
    """Tur 33: başka işin fiyatı ("bakalım vinç fiyatı ne kadar?"), ölçü sorusu ve bayinin katılması evin çatısının onayıdır: r01
    onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 34: zaman adı fiyatın zamanıdır ("bu ay ne kadar olur?"), katılmanın ardındaki bekleme ve soru kararsızdır, "kabul
# etmez" bildirim değildir; fiilimsi ve iyelikli iş adı ("ne zaman gelmeniz", "kurulum ücreti") işin devridir
@pytest.mark.parametrize("metin", [
    "1 olsun, bugün görünüş fark etmez", "1 olsun, kırma olması fark etmez", "2 olsun, evin görünüşü fark etmez",
    "2 olsun, neyin olduğu fark etmez", "2 olsun, hangisinin olduğu fark etmez", "2 olsun, hangisi olması fark etmez",
    "1 olsun, bakalım bu ay ne kadar olur?", "1 olsun, bakalım kaç gün, ne kadar?", "1 olsun, bakalım nakliye dahil fiyat ne kadar?",
    "1 olsun, bakalım nakliye dahil ne kadar?", "1 olsun, bakalım kurulumlu ne kadar olur?", "1 olsun, bakalım montajsız ne kadar?",
    "1 olsun, bakalım toplam ne kadar metrekaresi kaç?", "1 olsun, müşteri beğendi bence süper bakalım",
    "1 olsun, müşteri beğendi bence olur bakalım", "1 olsun, müşteri kabul etmez", "1 olsun, müşteri kabul eder",
    "1 olsun, müşteri istedi bence de olur ama yarın kesinleşir", "2 olsun, seçim sizde", "2 olsun, tercih sizin",
    "2 olsun, telefonda seçimi size bırakmıştık", "2 olsun, siz seçin dediydim", "2 olsun, yalıtım olarak fark etmez",
    "2 olsun, ruhsat için fark etmez", "2 olsun, kiremit için fark etmez", "2 olsun, yarın kesinleşir",
    "2 olsun, müşteri istedi ama yarın kesinleşir", "2 olsun, müşteri istedi ama değişebilir",
    "2 olsun, müşteri istedi ama yarın teyit ederim", "2 olsun, müşteri istedi tamam mı?", "2 olsun, müşteri istedi olur mu acaba",
    "2 olsun, belki diğer plan", "2 olsun, belki diğer plan olur", "1 olsun, bakalım kiremitli ne kadar?",
    "1 olsun, bakalım bu ay ne kadar tutar?", "1 olsun, bakalım bu hafta ne kadar olur?", "1 olsun, bakalım bu ay ne kadar olacak?",
    "1 olsun, bakalım 1 haftada ne kadar olur?", "1 olsun, bakalım 2 haftada ne kadar olur?", "1 olsun, bakalım kaç gün ne kadar olur?",
    "1 olsun, bakalım kaç günde ne kadar olur?", "Merhaba 1 olsun, bakalım bu ay ne kadar olur?", "1 olsun. Bakalım bu ay ne kadar olur?",
    "1 olsun, müşteri beğendi bence de olur bakalım", "1 olsun, müşteri onayladı bence de olur bakalım",
    "1 olsun, müşteri onayladı bence tamam bakalım", "1 olsun, müşteri onayladı bence sorun yok bakalım",
    "1 olsun, müşteri onayladı bence aynı bakalım", "1 olsun, müşteri seçti bence de olur görelim",
    "Merhaba 1 olsun, müşteri beğendi bence olur bakalım", "1 olsun, müşteri kabul etmez bence de olur",
    "1 olsun, müşteri kabul etmez bence de", "1 olsun, müşteri kabul etmez bence tamam", "2 olsun, bakalım bu ay ne kadar olur?",
    "2 olsun, bakalım bu hafta ne kadar olur?", "2 olsun, bakalım 1 haftada ne kadar olur?", "2 olsun, bakalım kaç gün ne kadar olur?",
    "2 olsun, bakalım ayda ne kadar olur?", "2 olsun, müşteri beğendi bence olur bakalım",
    "2 olsun, müşteri beğendi bence de olur bakalım", "2 olsun, müşteri onayladı bence de olur bakalım",
    "2 olsun, müşteri istedi bence de olur ama yarın kesinleşir", "2 olsun, müşteri istedi bence de olur mu acaba",
    "2 olsun, müşteri istedi bence tamam mı?", "2 olsun, müşteri istedi bence de olur mu?", "2 olsun, müşteri kabul eder bence de olur",
    "2 olsun, müşteri kabul edecek bence de olur", "2 olsun, müşteri istedi bence sorun yok ama yarın teyit ederim",
    "2 olsun, müşteri istedi bence tamam ama değişebilir", "2 olsun, müşteri istedi bence de olur ama siz bilirsiniz",
    "2 olsun, bence müşteri iyi karar verdi ama yarın teyit edeceğim", "2 olsun, müşteri kabul etmez bence de olur",
    "2 olsun, whatsappta seçimi size bırakmıştık", "2 olsun, telefonda tercihi size bırakmıştık",
    "2 olsun, telefonda seçimi size bırakmıştım", "2 olsun, mailde seçimi size bırakmıştık",
    "2 olsun, telefonda seçim size kalmış demiştim", "2 olsun, izolasyon olarak fark etmez", "2 olsun, ısı yalıtımı için fark etmez",
    "2 olsun, kredi olarak fark etmez", "2 olsun, banka kredisi için fark etmez", "2 olsun, garanti olarak fark etmez",
    "2 olsun, bakalım metrekaresi ne kadar?", "2 olsun, bakalım metrekaresi ne kadar olur?", "2 olsun, bakalım m2 ne kadar?",
    "2 olsun, bakalım kaç metrekare ne kadar olur?", "2 olsun, bakalım toplam ne kadar metrekaresi kaç?",
    "1 olsun, bakalım net fiyat ne kadar?", "1 olsun, bakalım KDV dahil toplam fiyat ne kadar?",
    "1 olsun, bakalım yaklaşık fiyat ne olur?", "1 olsun, bakalım kurulumla birlikte fiyat ne kadar?",
    "1 olsun, bakalım metrekaresi ne kadar tutar?", "1 olsun, bakalım toplam metrekare fiyatı ne kadar?",
    "1 olsun, bakalım toplamda metrekare fiyatı ne olur?", "1 olsun, bakalım haftaya ne kadar olur?",
    "1 olsun, bakalım bu sene ne kadar olur?", "1 olsun, bakalım kaç gün ne kadar tutar?",
    "1 olsun, bakalım toplam kaç metrekare ne kadar tutar?", "1 olsun, siz seçin dedim ya", "1 olsun, siz seçin dedimya",
    "1 olsun, siz seçin demiştik ya", "1 olsun, siz seçin demiştim zaten", "1 olsun, siz seçin dediğim gibi",
    "1 olsun, ben siz seçin dedim", "1 olsun, siz seçin diyorum", "1 olsun, siz seçin derim", "Merhaba 1 olsun. Siz seçin dedim.",
    "1 olsun, siz seçin demişiz", "1 olsun, yarın seçim size kalmış", "1 olsun, kırma ya da beşik hangisi uygunsa fark etmez",
    "1 olsun, ne gönderirseniz fark etmez", "1 olsun, yarın hangisini yaparsanız fark etmez", "1 olsun, sabah yapın görünüş fark etmez",
    "1 olsun, sabah gelin şekli fark etmez", "1 olsun, bence müşteri doğru karar verecek", "1 olsun, bence müşteri iyi karar verir",
    "1 olsun, bence müşteri iyi seçecek", "1 olsun, müşteri istedi bence de olur, sizce?",
    "1 olsun, müşteri onayladı bence de tamam ama eşine soracak", "1 olsun, müşteri beğendi bence de olur ama fiyatına bakalım",
    "1 olsun, müşteri razı olur bence de olur", "1 olsun, müşteri onaylar bence de", "1 olsun, müşteri istedi bence tamam bakalım",
    "1 olsun, belki öteki plan", "1 olsun, belki diğer seçenek", "2 olsun, kırma ya da beşik hangisi uygunsa fark etmez",
    "2 olsun, ne gönderirseniz fark etmez", "2 olsun, hangisi uygunsa fark etmez", "2 olsun, size uygunsa fark etmez",
    "2 olsun, yarın hangisini yaparsanız fark etmez", "2 olsun, hangisini çizerseniz çizin fark etmez", "2 olsun, sizde fark etmez",
    "2 olsun, kararı sizde fark etmez", "2 olsun, siz seçin diyorum", "2 olsun, siz seçin dedik", "2 olsun, siz seçin demiştim",
    "2 olsun, maliyet olarak fark etmez", "2 olsun, bütçe olarak fark etmez", "2 olsun, yalıtım açısından fark etmez",
    "2 olsun, kredi açısından fark etmez", "2 olsun, ruhsat açısından fark etmez", "2 olsun, kış için fark etmez",
    "2 olsun, sağlamlık için fark etmez", "2 olsun, bence müşteri doğru karar verecek", "2 olsun, bence müşteri iyi karar verir",
    "2 olsun, müşteri razı olur bence de olur", "2 olsun, müşteri onaylar bence de", "2 olsun, sabah yapın görünüş fark etmez",
    "2 olsun, öğleden sonra gelin görüntüsü fark etmez", "2 olsun, eğim seçimi size kalmış", "2 olsun, karar sizde",
    "1 olsun, bakalım nakliye dahil toplam ne kadar?", "1 olsun, bakalım nakliyeli fiyat ne kadar?",
    "1 olsun, bakalım teslim dahil fiyat ne kadar?", "1 olsun, bakalım nakliye dahil kaç para?",
    "Merhaba 1 olsun, bakalım nakliye dahil fiyat ne kadar?", "1 olsun, bakalım kaç gün, fiyat ne kadar?",
    "1 olsun, bakalım ne zaman teslim, ne kadar?", "1 olsun, bakalım teslim kaç gün ne kadar tutar?",
    "1 olsun, bakalım teslim süresi ve fiyat ne kadar?", "1 olsun, müşteri beğendi bence de güzel bakalım",
    "2 olsun, bakalım kurulum dahil fiyat ne kadar?", "2 olsun, bakalım nakliye dahil fiyat ne kadar?",
    "2 olsun, bakalım kaç gün, ne kadar?", "2 olsun, müşteri kabul etmez"])
def test_hakem34_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 34 (Y1–Y3, önceden var Yüksek ve Orta): zamanlı fiyat sorusu ("bakalım bu ay ne kadar olur?", "kaç gün ne kadar olur?"),
    çatıya katılan iş ("nakliye dahil ne kadar?", "kurulumlu fiyat"), katılmanın ardındaki bekleme ("müşteri beğendi bence olur bakalım"),
    "müşteri kabul etmez", öznesiz kesinleşme ("müşteri istedi ama yarın kesinleşir"), bildirilmiş seçimin onay sorusu ("müşteri istedi
    tamam mı?"), "seçim sizde", "dediydim" ve ölçüt olan iş kalemiyle bakış ("yalıtım olarak fark etmez") kayıt almaz: plan r01, onay
    yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, ne zaman gelmeniz fark etmez", "2 olsun, hangi gün gelmeniz fark etmez", "2 olsun, kurulum ücreti fark etmez",
    "2 olsun, kombi yeri fark etmez", "2 olsun, hafta içi hafta sonu fark etmez", "2 olsun, faturanın kime kesildiği fark etmez",
    "2 olsun, çatının rengi fark etmez", "2 olsun, bakalım kapı fiyatı ne kadar?", "2 olsun, bakalım vinç ne kadar?",
    "2 olsun, perde tipi fark etmez", "2 olsun, seramik seçimini size bırakıyoruz", "2 olsun, ödeme olarak fark etmez",
    "2 olsun, montaj tarihi yarın kesinleşir", "2 olsun, ödeme yarın kesinleşir", "2 olsun, çatı değişmeyecek", "2 olsun, müşteri istedi",
    "2 olsun, müşteri onayladı", "2 olsun, teşekkürler", "2 olsun, değişiklik yok", "2 olsun, pencereyi değiştirin",
    "2 olsun, diğer planda da aynı çatı olsun", "2 olsun, saat kaçta gelmeniz fark etmez", "2 olsun, sabah gelmeniz fark etmez",
    "2 olsun, sabah ya da akşam gelmeniz fark etmez", "2 olsun, ekibin sabah gelmesi fark etmez",
    "2 olsun, nakit ya da kart olması fark etmez", "2 olsun, sabah ya da akşam olması fark etmez", "2 olsun, kargo ücreti fark etmez",
    "2 olsun, kimin geleceği fark etmez", "2 olsun, ekibin kaç kişi olduğu fark etmez", "2 olsun, kurulumun ne zaman olacağı fark etmez",
    "2 olsun, kurulumu sabah yapmanız fark etmez", "2 olsun, vinç ayarlamasını size bırakıyorum",
    "2 olsun, kurulum organizasyonunu size bırakıyorum", "2 olsun, kargo takibini size bırakıyorum", "2 olsun, sabah yapın fark etmez",
    "2 olsun, sabah müsaitseniz fark etmez", "2 olsun, kombi kurun fark etmez", "2 olsun, buradan ya da mailden atın fark etmez",
    "2 olsun, kartlı ödeme olarak fark etmez", "2 olsun, taksit olarak fark etmez", "2 olsun, tarih olarak fark etmez",
    "2 olsun, zamanlama olarak fark etmez", "2 olsun, marka seçimi size kalmış", "2 olsun, firma tercihi size kalmış",
    "2 olsun, desen tipi fark etmez", "2 olsun, tarih seçimi size kalmış", "2 olsun, gün seçimi size kalmış",
    "2 olsun, iletişim şekli fark etmez", "2 olsun, kiremit tipi fark etmez", "2 olsun, sonrasını size bırakıyorum",
    "2 olsun, gönderimi size bırakıyorum", "2 olsun, sevkiyatı size bırakıyorum", "2 olsun, müşteri istedi bence de aynı",
    "2 olsun, müşteri istedi bence de katılıyorum", "2 olsun, müşteri istedi bizce de uygundur",
    "2 olsun, müşteri istedi bence de doğrudur", "2 olsun. kombi tipi fark etmez. teşekkürler", "2 olsun, bakalım toplam kaç gün",
    "2 olsun, ne zaman gelirseniz fark etmez", "2 olsun, ne zaman gelseniz fark etmez", "2 olsun, ekip ne zaman gelirse fark etmez",
    "2 olsun, kombinin markası fark etmez", "2 olsun, ödemenin nakit olması fark etmez", "2 olsun, kurulum gününü size bırakıyorum",
    "2 olsun, kapı modeli fark etmez", "2 olsun, bakalım toplam süre ne kadar?", "Merhaba 2 olsun. Kurulum için fark etmez.",
    "2 olsun, kurulum için de fark etmez"])
def test_hakem34_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 34 (O1, s225): fiilimsi ("ne zaman gelmeniz", "nakit ya da kart olması", "kimin geleceği"), iyelikli iş adı ("kurulum
    ücreti", "kombi yeri", "kargo takibini"), zamanın parçası ("hafta içi hafta sonu") ve işin kesinleşmesi ("montaj tarihi yarın
    kesinleşir") açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, bakalım süre ne kadar?", "1 olsun, bakalım toplam ne kadar süre?", "1 olsun, müşteri kabul etti",
    "1 olsun, müşteri kabul etti bence de olur", "1 olsun, bence müşteri iyi seçti", "1 olsun, müşteri kabul etti bence de",
    "1 olsun, bakalım toplam süre ne kadar?"])
def test_hakem34_olumlu_soz_onay(tmp_path, metin):
    """Tur 34: başka işin tutarı ("bakalım vinç ne kadar?"), ölçünün miktarı ("bakalım alan ne kadar?") ve bildirilmiş kabul ("müşteri
    kabul etti bence de olur") evin çatısının onayıdır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 35: işi çatının fiyatına katan söz ("nakliyesiyle", "kurulumla birlikte", "kombi de olursa") fiyat sorusudur; öznesiz
# kesinleşme soruda da kararsızdır; başka işin ertelemesi ("montajı sonra konuşuruz"), katılmanın ardındaki istek ("ama kapı beyaz olsun")
# ve "kabul ederiz" açık sözdür
@pytest.mark.parametrize("metin", [
    "1 olsun, bakalım nakliyesiyle ne kadar?", "1 olsun, bakalım nakliye ile ne kadar olur?", "1 olsun, bakalım teslimatla ne kadar?",
    "1 olsun, bakalım teslimatıyla ne kadar olur?", "Merhaba 1 olsun, bakalım nakliyesiyle ne kadar olur?",
    "2 olsun, bakalım nakliyesiyle ne kadar?", "2 olsun, bakalım kurulumla ne kadar olur?",
    "2 olsun, bakalım kurulumla birlikte ne kadar?", "2 olsun, bakalım kurulum ile birlikte ne kadar?",
    "2 olsun, bakalım kurulumuyla beraber ne kadar?", "2 olsun, bakalım vinçle ne kadar?", "2 olsun, bakalım vinç ile ne kadar olur?",
    "2 olsun, bakalım kombiyle beraber ne kadar eder?", "2 olsun, bakalım kombi de olursa ne kadar olur?",
    "2 olsun, bakalım kombi eklersek ne kadar olur?", "2 olsun, bakalım kombi olmadan ne kadar?",
    "2 olsun, bakalım elektrik tesisatıyla ne kadar olur?", "2 olsun, bakalım elektrikle ne kadar?",
    "2 olsun, bakalım kurulum olmadan ne kadar olur?", "2 olsun, bakalım vinç olmazsa ne kadar olur?",
    "2 olsun, bakalım kurulumu da yaparsanız ne kadar olur?", "2 olsun, bakalım kargoyla ne kadar?",
    "2 olsun, bakalım temeliyle ne kadar?", "2 olsun, bakalım kurulum ve vinçle ne kadar?",
    "Merhaba, 2 olsun. Bakalım kurulumla birlikte ne kadar olur?", "2 olsun abi, bakalım kurulumla ne kadar olur?",
    "1 olsun, bakalım kurulumla ne kadar olur?", "1 olsun, bakalım vinçle birlikte ne kadar?",
    "1 olsun, bakalım kurulum olmadan ne kadar?", "1 olsun, bakalım montajla birlikte ne kadar?", "1 olsun, bakalım klimayla ne kadar?",
    "2 olsun, bakalım montajla birlikte ne kadar?", "2 olsun, bakalım kurulumla fiyat ne kadar?", "2 olsun, bakalım, fiyat ne kadar?",
    "1 olsun, sonra bakarız, fiyat ne kadar?", "2 olsun, müşteri istedi bence de olur ama eşine soracak",
    "2 olsun, müşteri istedi bence de olur ama fiyatına bakalım", "2 olsun, müşteri istedi bence de olur ama son kararı yarın verecek",
    "1 olsun, müşteri istedi bence tamam mı?", "1 olsun, müşteri kabul ederse", "1 olsun, müşteri de kabul edecek",
    "1 olsun, bakalım toplam ne kadar olur?", "2 olsun, müşteriye sordum, yarın kesinleşir",
    "2 olsun, hangisini sabah çizmeniz fark etmez", "2 olsun, hangisini yarın çizmeniz fark etmez",
    "2 olsun, hangisini seçtiğiniz fark etmez", "2 olsun, mahyanın nerede olacağı fark etmez", "2 olsun, kırma olması fark etmez",
    "2 olsun, bakalım bu mesafeye ne kadar olur?", "1 olsun, bakalım bu mesafeye ne kadar olur?",
    "1 olsun, bakalım bu mesafede ne kadar olur?", "2 olsun, pazartesi kesinleşir", "2 olsun, inşallah kesinleşir",
    "2 olsun, kesinleşir inşallah", "2 olsun, akşama kadar netleşir", "2 olsun, hafta sonu kesinleşir", "2 olsun, en geç yarın kesinleşir",
    "2 olsun, cumaya kadar netleşir", "2 olsun, bir iki güne netleşir", "2 olsun, 2 gün içinde kesinleşir",
    "2 olsun, yarın kesinleşir gibi", "2 olsun, büyük ihtimalle yarın kesinleşir", "2 olsun, değişir mi bilmem",
    "2 olsun, bakalım montaj ne zaman, fiyat ne kadar?", "2 olsun, bakalım teslim kaç gün, fiyat ne kadar?",
    "2 olsun, bakalım nakliye var mı, ne kadar?", "2 olsun, montaja bakalım, fiyat ne kadar?",
    "2 olsun, montajı ne zaman yaparsınız bakalım, fiyat ne kadar?", "2 olsun, montaj tarihine bakalım, fiyat ne kadar?"])
def test_hakem35_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 35 (Y1 önceden var, O1, O3, O5): işin katıldığı fiyat sorusu ("bakalım nakliyesiyle ne kadar?", "kurulumla birlikte ne
    kadar?", "kombi de olursa ne kadar?"), "kaç gün, ne kadar?", "bakalım ne zaman teslim, ne kadar?", katılmanın ardındaki koşul ("ama
    yarın kesinleşir", "ama eşine soracak"), "müşteri kabul eder / etmez", kanalda bırakılmış seçim ("telefonda seçimi size bırakmıştık"),
    çatı parçasının devri ("mahyanın nerede olacağı fark etmez") ve öznesiz kesinleşme ("pazartesi kesinleşir", "inşallah kesinleşir")
    kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, bakalım montaj ne kadar?", "2 olsun, montajı konuşuruz, fiyat ne kadar?",
    "2 olsun, montajı sonra konuşuruz, fiyat ne kadar?", "Merhaba, 2 olsun. Montajı sonra konuşuruz. Fiyat ne kadar?",
    "2 olsun, nakliyeyi sonra konuşuruz, fiyat ne kadar?", "2 olsun, teslim tarihine bakarız, fiyat ne kadar?",
    "2 olsun, detayları konuşuruz, toplam ne kadar?", "2 olsun, diğer konuları sonra konuşuruz, fiyat ne kadar olur?",
    "2 olsun, renge sonra bakarız, fiyatı ne kadar?", "2 olsun, kapıya bakarız, ne kadar olur?",
    "2 olsun, kapıları sonra konuşalım, toplam fiyat nedir?", "2 olsun, ödemeyi sonra konuşalım, fiyat ne kadar?",
    "2 olsun, müşteri beğendi bence de güzel ama mutfak penceresi büyük olsun",
    "2 olsun, müşteri istedi bence de olur ama kapı beyaz olsun", "2 olsun, müşteri istedi bence de olur ama hızlı olsun",
    "2 olsun, müşteri istedi bence de olur ancak acele edelim", "2 olsun, müşteri istedi bence de olur ama bir an önce",
    "2 olsun, müşteri beğendi bence de güzel değişiklik yok", "2 olsun, müşteri istedi bence de olur teyit ediyorum",
    "2 olsun, müşteri istedi bence de uygun kesinleşti", "2 olsun, müşteri beğendi bence de güzel değişmez",
    "2 olsun, müşteri istedi bence de olur ama teşekkürler", "2 olsun, kabul ederiz", "2 olsun kabul ederiz", "Kabul ederiz, 2 olsun",
    "2 olsun, biz kabul ederiz", "2 olsun, kabul ederim", "2 olsun, kabul edelim artık", "2 olsun, seramikte seçim size kalmış",
    "2 olsun, fayansta seçim size kalmış", "2 olsun, seramikte seçimi size bırakıyorum", "2 olsun, kombide tip fark etmez",
    "2 olsun, kombide tercih size kalmış", "2 olsun, tarihte seçim size kalmış", "2 olsun, faturada tercih size kalmış",
    "2 olsun, bakalım toplam ne kadar metrekare?", "2 olsun, bakalım toplam ne kadar metrekare çıkıyor?",
    "2 olsun, bakalım toplam ne kadar gün?", "2 olsun, montaj tarihini soracağım, yarın kesinleşir",
    "2 olsun, kapı rengini müşteriye sordum, yarın kesinleşir", "2 olsun, ödeme planı, yarın kesinleşir", "2 olsun, döşemesi fark etmez",
    "2 olsun, iç döşemesi fark etmez", "2 olsun, kiremit olması fark etmez", "2 olsun, değişecek bir şey yok",
    "2 olsun, montaj günü pazartesi kesinleşir", "2 olsun, montaj tarihini sonra konuşuruz, fiyat ne kadar?",
    "2 olsun, kapı rengine sonra bakarız, toplam ne kadar?"])
def test_hakem35_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 35 (O2, O4, O6, O7): başka işin tutarı ("bakalım vinç ne kadar?"), başka işin ertelemesi ("montajı sonra konuşuruz, fiyat ne
    kadar?"), katılmanın ardındaki istek ("bence de olur ama kapı beyaz olsun"), "kabul ederiz", yerdeki seçim ("seramikte seçim size
    kalmış"), ölçünün miktarı ("toplam ne kadar metrekare?"), öznesi olan kesinleşme ("montaj tarihi yarın kesinleşir") ve işin devri
    ("kurulumu sabah yapmanız fark etmez") açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, bakalım nakliye ne kadar?", "1 olsun, diğer konuları sonra konuşuruz, fiyat ne kadar olur?", "1 olsun, kabul ederiz",
    "1 olsun, bakalım toplam ne kadar gün?"])
def test_hakem35_olumlu_soz_onay(tmp_path, metin):
    """Tur 35: başka işin tutarı ("bakalım nakliye ne kadar?"), başka işin ertelemesi, "kabul ederiz", "müşteri kabul etti" ve ölçünün
    miktarı ("toplam ne kadar gün?") evin çatısının onayıdır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 36: ertelenmiş ya da koşullu taahhüt ("sonra kabul ederiz", "kabul ederiz inşallah"), fiyat sözünün kendi "-(y)le" eki
# ve "dahil" sözü, katılmanın ardındaki kararsızlık, fiyatı bir işle erteleyen söz ve kesinleşmenin koşulu kararsızdır; başka işin tutarı
# ("vinç ile nakliye ne kadar?"), çizimin zamanının devri ve katılmanın ardındaki istek açık sözdür
@pytest.mark.parametrize("metin", [
    "1 olsun, sonra kabul ederiz", "Sonra kabul ederiz, 1 olsun", "1 olsun, kabul ederiz ama sonra", "1 olsun, kabul ederiz daha sonra",
    "1 olsun, kabul ederiz inşallah", "1 olsun kabul ederiz inşallah", "Abi 1 olsun, kabul ederiz inşallah",
    "Kabul ederiz inşallah, 1 olsun", "1 olsun, inşallah kabul ederiz", "1 olsun, kabul ederiz bence", "1 olsun, bence de kabul ederiz",
    "1 olsun, kabul ederiz bence de", "1 olsun, bizce kabul ederiz", "1 olsun, kabul ederiz gibi", "2 olsun, sonra kabul ederiz",
    "2 olsun, kabul ederiz sonra", "2 olsun, yarın kabul ederiz", "2 olsun, kabul ederiz herhalde", "2 olsun, kabul ederiz sanırım",
    "2 olsun, kabul ederiz galiba", "2 olsun, kabul ederiz umarım", "2 olsun, kabul ederiz büyük ihtimalle",
    "2 olsun, kabul ederiz diye düşünüyorum", "2 olsun, kabul ederiz ama müşteriye sorayım", "2 olsun, müşteri kabul ederdi",
    "1 olsun, sonra onaylarız", "1 olsun, sonra onay veririz", "1 olsun, onay veririz inşallah", "1 olsun, onaylarız inşallah",
    "1 olsun, bence de onaylarız", "1 olsun, onaylarız bence", "2 olsun, sonra onaylarız", "1 olsun, bakalım nakliye ücretiyle ne kadar?",
    "1 olsun, bakalım nakliye fiyatıyla ne kadar?", "1 olsun, bakalım nakliye ücreti dahil ne kadar?",
    "1 olsun, bakalım nakliye fiyatı dahil ne kadar?", "1 olsun, bakalım nakliye ücreti de dahil ne kadar?",
    "1 olsun, bakalım nakliye fiyatı da dahil ne kadar?", "1 olsun, bakalım nakliye parası dahil ne kadar?",
    "1 olsun, nakliye ücretiyle ne kadar olur bakalım?", "2 olsun, bakalım nakliye ücretiyle ne kadar?",
    "2 olsun, bakalım nakliye parası dahil ne kadar?", "1 olsun, bakalım kurulum ücretiyle ne kadar?",
    "2 olsun, müşteri istedi bence de olur ama ortağım bir daha bakacak", "2 olsun, müşteri istedi bence de olur ne dersiniz",
    "2 olsun, müşteri istedi bence de olur ama ne dersiniz", "2 olsun, müşteri istedi bence de olur ama hala tereddüdümüz var",
    "2 olsun, müşteri istedi bence de olur ama aklım karıştı", "2 olsun, müşteri istedi bence de olur ama ortağıma da göstereyim",
    "2 olsun, müşteri beğendi bence de güzel ama daha görüşeceğiz", "2 olsun, müşteri beğendi bence de güzel ama babama göstereyim",
    "2 olsun, müşteri istedi bence de olur ama bir de usta baksın", "2 olsun, fiyatı ve montajı sonra konuşuruz, ne kadar?",
    "2 olsun, fiyata da montaja da bakarız, toplam ne kadar?", "2 olsun, fiyatı ve teslimi konuşuruz, ne kadar olur?",
    "2 olsun, fiyatla montajı konuşuruz, ne kadar?", "2 olsun, ücreti ve montajı konuşuruz, toplam ne kadar?",
    "2 olsun, montajı ve fiyatı konuşuruz", "2 olsun, montaja ve fiyata bakarız", "2 olsun, kapora gelsin, kesinleşir",
    "2 olsun, kapora yatsın, netleşir", "2 olsun, müşteri kaporayı yarın yatıracak, kesinleşir",
    "2 olsun, bakalım anahtar teslim ne kadar?", "2 olsun, bakalım kurulum ücreti dahil ne kadar?", "2 olsun, bakalım ne kadar tutuyor?",
    "2 olsun, salı günü kesinleşir", "2 olsun, biraz sonra kesinleşir", "2 olsun, yarın kesinleşir umarım",
    "2 olsun, hafta içi kesinleşir", "2 olsun, müşteri istedi bence de olur ama ekip bir görsün", "2 olsun, fiyata ve teslime bakarız",
    "2 olsun, hangisini çizmeniz fark etmez", "2 olsun, müşteri istedi bence de olur ama ortağım onaylasın",
    "2 olsun, müşteri istedi bence de olur ama müşteri karar versin", "2 olsun, müşteri istedi bence de olur ama ne diyorsunuz",
    "2 olsun, müşteri istedi bence de olur müşteri de onaylar", "2 olsun, müşteri istedi bence de güzel olur müşteri isterse"])
def test_hakem36_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 36 (Y1, Y2, Y3, O1, O2, O3, önceden var): ertelenmiş ya da koşullu taahhüt ("sonra kabul ederiz", "kabul ederiz inşallah /
    bence / herhalde", "sonra onaylarız", "onay veririz inşallah"), fiyat sözünün "-(y)le" eki ya da "dahil" sözü ("nakliye ücretiyle ne
    kadar?", "kurulum ücreti dahil ne kadar?", "anahtar teslim ne kadar?", "ne kadar tutuyor?"), katılmanın ardındaki kararsızlık ("ama
    ortağım bir daha bakacak", "ama ne dersiniz", "ama bir de usta baksın"), fiyatı bir işle erteleyen söz ("fiyatı ve montajı sonra
    konuşuruz", "montaja ve fiyata bakarız"), kesinleşmenin koşulu ("kapora gelsin, kesinleşir") ve öznesiz kesinleşme ("salı günü
    kesinleşir") kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, biz kabul ederiz bu haliyle", "2 olsun, hemen kabul ederiz", "2 olsun, onay veririz",
    "2 olsun, bakalım nakliye ücreti ne kadar?", "2 olsun, montajı ve rengi sonra konuşuruz, fiyat ne kadar?",
    "2 olsun, bakalım vinç ile nakliye ne kadar?", "2 olsun, bakalım kapı ile pencere ne kadar olur?",
    "2 olsun, bakalım kombiyle klima ne kadar?", "2 olsun, bakalım kombi ile şofben ne kadar olur?",
    "2 olsun, bakalım elektrik tesisatı ile su tesisatı ne kadar?", "2 olsun, bakalım vinçle indirme ne kadar?",
    "2 olsun, bakalım montajlı klima ne kadar?", "2 olsun, bakalım kurulumlu kombi ne kadar?", "2 olsun, bakalım renkli kapı ne kadar?",
    "2 olsun, bakalım ısı yalıtımlı kapı ne kadar?", "Hocam 2 olsun. Bakalım vinç ile nakliye ne kadar?",
    "2 olsun, ne zaman çizmeniz fark etmez", "2 olsun, planı ne zaman çizmeniz fark etmez", "2 olsun, kimin çizmesi fark etmez",
    "2 olsun, planın ne zaman çizileceği fark etmez", "2 olsun, montaj fiyatını konuşuruz", "2 olsun, montaj fiyatını sonra konuşuruz",
    "2 olsun, müşteri istedi sanırım usta yarın gelir", "2 olsun, montajı konuşuruz", "2 olsun, hangi gün kurulum yapmanız fark etmez",
    "2 olsun, müşteri istedi bence de olur bilginize", "2 olsun, müşteri beğendi bence de gayet iyi ama acele lazım",
    "2 olsun, müşteri istedi bence de güzel ama kapıyı sağa alın", "2 olsun, müşteri seçti bence de doğru seçim",
    "2 olsun, müşteri beğendi bence de güzel ama kapı sağda olsun teşekkürler",
    "2 olsun, müşteri istedi bence de olur ama pencereyi büyütün", "2 olsun, müşteri istedi bence de olur ama kapı sağa alınsın",
    "2 olsun, kabul ederiz teşekkürler"])
def test_hakem36_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 36 (O4, O5, O6): başka işin tutarı ("vinç ile nakliye ne kadar?", "montajlı klima ne kadar?", "vinçle indirme ne kadar?"),
    çizimin zamanının devri ("ne zaman çizmeniz fark etmez", "kimin çizmesi fark etmez"), çatı adının ardındaki devir ("PA-06-K olsun
    kırma çatı gerisi size kalmış"), katılmanın ardındaki istek ("ama kapıyı sağa alın", "ama pencereyi büyütün"), işin fiyatının
    beklemesi ("montaj fiyatını konuşuruz") ve "kabul ederiz teşekkürler" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, onaylarız", "1 olsun, bakalım nakliye ücreti ne kadar?", "1 olsun kabul ederiz teşekkürler"])
def test_hakem36_olumlu_soz_onay(tmp_path, metin):
    """Tur 36: "1 olsun, kabul ederiz", "onaylarız", "kabul ederiz teşekkürler" ve işin kendi fiyatı ("bakalım nakliye ücreti ne
    kadar?") evin çatısının onayıdır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 37: dahil fiyatının "KDV dahil / hepsi / kaça" ile sorulması, katılmanın ardındaki emir ve edilgen istek, ödemenin
# koşulu kararsızdır; taahhüdün ve katılmanın vurgu, selam, övgü ve nezaket sözü, işin "için / işinin / ilgili" fiyatı, kesinleşmenin
# öznesi ve işin, günün seçeneğinin devri açık sözdür
@pytest.mark.parametrize("metin", [
    "1 olsun, müşteri gelince kabul ederiz", "1 olsun, kabul ederiz ama müşteri bir baksın",
    "2 olsun, müşteri istedi bence de olur ama bir daha konuşulsun", "2 olsun, müşteri istedi bence de olur ama ustaya gösterilsin",
    "2 olsun, müşteri istedi bence de olur ama mühendise gösterilsin", "2 olsun, müşteri istedi bence de olur ama kapora yatırılsın",
    "2 olsun, müşteri istedi bence de olur ama bize biraz zaman verin", "2 olsun, müşteri istedi bence de olur ama tartışılsın",
    "2 olsun, müşteri istedi bence de olur ama askıya alın", "2 olsun, müşteri istedi bence de olur ama çizimi durdurun",
    "2 olsun, müşteri istedi bence de olur ama ortağın fikrini alın", "2 olsun, müşteri istedi bence de olur ama bir de ustaya sorulsun",
    "2 olsun, müşteri istedi bence de olur ama kontrol edilsin", "1 olsun, müşteri istedi bence de olur ama ustaya gösterilsin",
    "1 olsun, müşteri istedi bence de olur ama bir daha konuşulsun", "1 olsun, bakalım nakliye dahil yaklaşık ne kadar?",
    "1 olsun, bakalım kurulum dahil KDV dahil ne kadar?", "1 olsun, bakalım kurulumla beraber genel olarak ne kadar?",
    "1 olsun, bakalım nakliye dahil tahminen ne kadar?", "1 olsun, bakalım nakliye dahil hepsi ne kadar?",
    "1 olsun, bakalım nakliye dahil peşin ne kadar?", "1 olsun, bakalım montaj dahil kabaca ne kadar?",
    "1 olsun, bakalım nakliyesiyle beraber aşağı yukarı ne kadar?", "1 olsun, bakalım nakliye dahil şu an ne kadar?",
    "1 olsun, bakalım montajlı olarak ortalama ne kadar?", "1 olsun, bakalım nakliye dahil bize ne kadar?",
    "1 olsun, bakalım kurulumla beraber genel ne kadar?", "1 olsun, bakalım nakliye dahil kdvli ne kadar?",
    "1 olsun, bakalım nakliye dahil hepsi birlikte ne kadar?", "1 olsun, bakalım montaj dahil komple ne kadar?",
    "1 olsun, bakalım nakliye dahil ev ne kadar?", "1 olsun, bakalım nakliye dahil bu ev ne kadar?",
    "1 olsun, bakalım montaj ile beraber son ne kadar?", "1 olsun, bakalım nakliye dahil kaça olur?",
    "1 olsun, bakalım nakliye dahil kaç lira?", "1 olsun, bakalım anahtar teslim yaklaşık ne kadar?",
    "1 olsun, bakalım nakliye dahil yaklaşık olarak ne kadar?", "1 olsun, bakalım montaj dahil tamamı ne kadar?",
    "1 olsun, bakalım nakliye dahil net ne kadar?", "2 olsun, bakalım nakliye dahil yaklaşık ne kadar?",
    "2 olsun, bakalım kurulum dahil KDV dahil ne kadar?", "2 olsun, bakalım kurulumla beraber genel olarak ne kadar?",
    "2 olsun, bakalım nakliye dahil tahminen ne kadar?", "2 olsun, bakalım montaj dahil kabaca ne kadar?",
    "2 olsun, ödeme gelince kesinleşir", "2 olsun, ödemeden sonra kesinleşir", "2 olsun, hangisi olursa fark etmez",
    "2 olsun, saçağın nerede olacağı fark etmez", "1 olsun, bakalım kaça çıkar?", "1 olsun, bakalım kaça mal olur?",
    "1 olsun, bakalım kaç lira olur?", "1 olsun, bakalım kurulumla kaça olur?", "1 olsun, nakliye dahil kaça olur bakalım?",
    "2 olsun, bakalım kaça olur?", "2 olsun, bakalım nakliye dahil kaça olur?", "1 olsun, bakalım montaj dahil hepsi ne kadar?",
    "1 olsun, bakalım nakliye dahil komple ne kadar olur?", "1 olsun, bakalım nakliye dahil bu ne kadar?",
    "1 olsun, bakalım nakliye dahil bu çatı ne kadar?", "1 olsun, bakalım nakliye dahil bu model ne kadar?",
    "1 olsun, bakalım nakliye dahil ev kaça?", "1 olsun, bakalım nakliyeyle birlikte bu ev ne kadar?",
    "1 olsun, bakalım kurulumla birlikte hepsi ne kadar?", "1 olsun, bakalım nakliye dahil kdv dahil ne kadar?",
    "1 olsun. Bakalım nakliye dahil hepsi ne kadar?", "1 olsun, bakalım montaj dahil hepsi ne kadar olur?",
    "1 olsun, bakalım nakliye dahil evimiz ne kadar?", "1 olsun, bakalım nakliye dahil hepsi kaç?",
    "1 olsun, bakalım nakliye dahil hepsine ne kadar?", "1 olsun, bakalım nakliye dahil kdvsi ile ne kadar?",
    "1 olsun, bakalım nakliye dahil kdvli olarak ne kadar?", "1 olsun, bakalım montaj dahil kdv dahil ne kadar?",
    "1 olsun, bakalım nakliye ve montaj dahil hepsi ne kadar?", "2 olsun, bakalım nakliye dahil hepsi ne kadar?",
    "2 olsun, bakalım nakliye dahil kdvli ne kadar?", "2 olsun, bakalım nakliye dahil bu ev ne kadar?",
    "2 olsun, müşteri istedi bence de olur gerisi ortağın", "2 olsun, müşteri istedi bence de olur ama yazın",
    "2 olsun, müşteri istedi bence de olur ama bu iş ortağın", "2 olsun, müşteri istedi bence de olur ama fikir ortağın",
    "2 olsun, müşteri istedi bence de olur onay ortağımın", "2 olsun, müşteri istedi bence de olur ama ertelensin",
    "2 olsun, müşteri istedi bence de olur ama durdurulsun", "2 olsun, müşteri istedi bence de olur teyit edilsin",
    "2 olsun, müşteri istedi bence de olur ama biraz sabredin", "2 olsun, müşteri istedi bence de olur ama durun",
    "1 olsun, müşteri istedi bence de olur ama kontrol edilsin", "1 olsun, müşteri istedi bence de olur ama askıya alın",
    "1 olsun, müşteri istedi bence de olur ama çizimi durdurun", "1 olsun, müşteri istedi bence de olur ama bize biraz zaman verin",
    "1 olsun, müşteri istedi bence de olur ama kapora yatırılsın", "1 olsun, müşteri istedi bence de olur ama tartışılsın",
    "1 olsun, müşteri istedi bence de olur ama biraz sabredin", "1 olsun, müşteri istedi bence de olur gerisi ortağın",
    "1 olsun, ödemeden sonra kesinleşir", "2 olsun, kaporadan sonra kesinleşir", "2 olsun, imzadan sonra netleşir",
    "1 olsun, bakalım kaç para?", "2 olsun, hafta arası bakarız", "2 olsun, montaj dahil fiyatı konuşuruz",
    "2 olsun, fiyatı sonra konuşuruz", "2 olsun, montajla fiyatı sonra konuşuruz", "2 olsun, fiyat konusunu ve montajı sonra konuşuruz",
    "1 olsun, müşteri istedi bence kırma daha güzel", "2 olsun, müşteri istedi bence de olur ama kapora gelsin",
    "2 olsun, müşteri istedi bence de olur ama müşteriye gösterin", "2 olsun, müşteri istedi bence de olur ama gerisi ortağın",
    "2 olsun, müşteri istedi bence de olur ama bir daha konuşalım", "1 olsun, kabul ediyoruz inşallah", "1 olsun, sonra onaylıyoruz",
    "1 olsun, onaylıyoruz sanırım", "1 olsun, olur inşallah", "2 olsun, olur inşallah", "2 olsun, kabul ederiz gibi",
    "2 olsun, onaylarız gibi geliyor", "2 olsun, bence de kabul ederiz", "2 olsun, kapora gelince netleşir",
    "2 olsun, sözleşmeden sonra kesinleşir", "2 olsun, ödeme gelince, yarın kesinleşir", "2 olsun, bakalım toplam ne kadar tutar?",
    "2 olsun, bakalım nakliye dahil toplam kaça olur?", "2 olsun, çatının hangisi olduğu fark etmez",
    "2 olsun, bakalım nakliye dahil hepsi kaç?", "2 olsun, bakalım kombiyle beraber ne kadar?", "1 olsun, bakalım ne tutar?",
    "1 olsun, bakalım nakliye dahil ne tutar?", "1 olsun, bakalım kaç gün, ne kadar tutar?"])
def test_hakem37_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 37 (Y1, Y2, önceden var): dahil fiyatı ("nakliye dahil KDV dahil / hepsi / bu ev ne kadar?", "nakliye dahil kaça olur?",
    "hepsi kaç?", "bakalım kaça olur?"), iki parça önceki fiyat ("fiyatı, montajı sonra konuşuruz, ne kadar?"), katılmanın ardındaki
    emir ve edilgen istek ("ama ustaya gösterilsin", "ama kapora yatırılsın", "durun", "gerisi ortağın"), ödemenin koşulu ("ödemeden
    sonra kesinleşir", "imzadan sonra netleşir"), şimdiki zamanlı taahhüdün şüphesi ("sonra kabul ediyoruz") ve "olur inşallah" kayıt
    almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun kabul ederiz eline sağlık", "2 olsun kabul ederiz çizimi gönderin", "2 olsun, bu şekilde kabul ederiz",
    "2 olsun, tamamdır kabul ederiz", "2 olsun, peki kabul ederiz", "2 olsun, okey kabul ederiz", "2 olsun, kabul ederiz sorun yok",
    "2 olsun, seve seve kabul ederiz", "2 olsun, memnuniyetle kabul ederiz", "2 olsun, kabul ederiz çok güzel olmuş",
    "2 olsun çok güzel olmuş kabul ederiz", "2 olsun, kabul ederiz devam edin", "2 olsun, kabul ederiz selamlar",
    "2 olsun, kabul ederiz sağ olun", "2 olsun kabul ederiz iyi günler", "2 olsun, şartsız kabul ederiz", "2 olsun, onaylarız tabi ki",
    "2 olsun, tabi ki kabul ederiz", "2 olsun, elbette kabul ederiz", "2 olsun, kabul ederiz elbette", "2 olsun, kabul ederiz tabiki",
    "2 olsun, kabul ederiz valla", "2 olsun, kabul ederiz itirazımız yok", "2 olsun, kabul ederiz anlaştık",
    "2 olsun, müşteri de biz de kabul ederiz", "2 olsun, biz kabul ederiz müşteri de onayladı", "2 olsun, onay veririz eline sağlık",
    "2 olsun, onaylarız gönderin", "2 olsun, kabul ederiz maşallah", "2 olsun, kabul ederiz ellerinize sağlık",
    "2 olsun, müşteri beğendi bence de güzel abi", "2 olsun, müşteri beğendi bence de çok güzel olmuş eline sağlık",
    "2 olsun, müşteri beğendi bence de güzel olmuş ellerinize sağlık", "2 olsun, müşteri istedi bence de olur hocam",
    "2 olsun, müşteri istedi bence de olur kardeşim", "2 olsun, müşteri istedi bence de olur valla",
    "2 olsun, müşteri istedi bence de olur zaten", "2 olsun, müşteri istedi bence de olur hemen başlayalım",
    "2 olsun, müşteri istedi bence de olur onaylayalım", "2 olsun, müşteri istedi bence de olur siparişi verelim",
    "2 olsun, müşteri istedi bence de olur işe başlayalım", "2 olsun, müşteri istedi bence de olur iyi günler",
    "2 olsun, müşteri istedi bence de olur selamlar", "2 olsun, müşteri beğendi bence de güzel maşallah",
    "2 olsun, müşteri beğendi bence de harika olmuş tebrikler", "2 olsun, müşteri beğendi bence de süper olmuş emeğinize sağlık",
    "2 olsun, müşteri istedi bence de olur gönderebilirsiniz", "2 olsun, müşteri istedi bence de olur sözleşmeyi hazırlayalım",
    "2 olsun, müşteri istedi bence de olur yola çıkalım", "2 olsun, müşteri istedi bence de olur bu iş tamam",
    "2 olsun, müşteri istedi bence de olur hadi hayırlısı", "2 olsun, müşteri istedi bence de olur ev çok güzel olacak",
    "2 olsun, müşteri beğendi bizce de uygun abi", "2 olsun, bakalım montaj ücretiyle birlikte nakliye ne kadar?",
    "2 olsun, bakalım nakliye ücreti dahil montaj ne kadar?", "2 olsun, bakalım nakliye fiyatıyla montaj fiyatı ne kadar?",
    "2 olsun, bakalım montaj ücreti hariç nakliye ne kadar?", "2 olsun, bakalım vinç ücreti dahil nakliye ne kadar tutar?",
    "2 olsun, montaj için fiyatı sonra konuşuruz", "2 olsun, montaj ve nakliye için fiyatları konuşuruz",
    "2 olsun, montaj işinin fiyatını konuşuruz", "2 olsun, montaj kısmının fiyatını sonra konuşuruz",
    "2 olsun, montajla ilgili fiyatı konuşuruz", "2 olsun, nakliye için ayrıca fiyat konuşuruz",
    "2 olsun, fiyatlarını konuşuruz montaj ve nakliyenin", "2 olsun, bu fiyata montajı da konuşuruz",
    "2 olsun, vinç parasını sonra konuşuruz", "2 olsun, montaj için ücret konusunu sonra konuşuruz",
    "2 olsun, kurulum ekibinin ücretini konuşuruz", "2 olsun, montaj tarihi gelecek hafta, yarın kesinleşir",
    "2 olsun, montaj tarihi değişecek, yarın kesinleşir", "2 olsun, ödeme planı çıkacak, yarın netleşir",
    "2 olsun, montaj ekibi pazartesi gelecek, yarın kesinleşir", "2 olsun, nakliye günü ayarlanacak, yarın netleşir",
    "2 olsun, günlerden hangisi olursa fark etmez", "2 olsun, kombinin hangisi olduğu fark etmez",
    "2 olsun, kapıların hangisi olursa fark etmez", "2 olsun, haftanın hangisi olursa fark etmez",
    "2 olsun, hafta içi ya da sonu hangisi olursa fark etmez", "2 olsun, sabah mı akşam mı hangisi olursa fark etmez",
    "2 olsun hocam müşteri istedi bence de olur iyi akşamlar", "2 olsun, öyleyse kabul ederiz", "2 olsun, bu şekilde onaylarız",
    "2 olsun, çizildiği gibi kabul ederiz", "2 olsun, müşteri istedi bence de olur eşi de gördü",
    "2 olsun, müşteri istedi bence de olur müşteri de baktı beğendi", "2 olsun, müşteri istedi bence de olur müşteri de geldi gördü",
    "2 olsun, müşteri beğendi bence de güzel kardeşim", "2 olsun, müşteri beğendi bence de çok şık",
    "2 olsun, müşteri beğendi bence de güzel duruyor", "2 olsun, müşteri beğendi bence de güzel görünüyor",
    "2 olsun, bakalım kaç gün sürer?", "2 olsun, kombiyi sonra konuşuruz", "2 olsun, müşteri istedi bence de olur müşteriye gösterdik",
    "2 olsun, müşteri beğendi bence de güzel, ortağım da gördü", "2 olsun, ödeme planı yarın kesinleşir",
    "2 olsun, montaj günü gelecek hafta kesinleşir", "2 olsun, bakalım kurulum ile nakliye ne kadar tutar?",
    "2 olsun, bakalım vinç kaça olur?", "2 olsun, bakalım vinç kaç para?", "2 olsun, bakalım nakliye dahil vinç ne kadar?",
    "2 olsun, bakalım kombiyle beraber klima ne kadar?", "2 olsun, bakalım kurulum ile nakliye ne tutar?",
    "2 olsun, bakalım vinç ne tutar?", "2 olsun, bakalım montajlı klima ne kadar tutar?"])
def test_hakem37_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 37 (O1, O2, O3, O4, O5, önceden var): taahhüdün vurgu, selam ve nezaket sözü ("bu şekilde / tabi ki / elbette kabul ederiz",
    "kabul ederiz eline sağlık", "çizildiği gibi"), katılmanın hitap, övgü ve isteği ("bence de güzel abi", "güzel duruyor", "hemen
    başlayalım", "eşi de gördü"), başka işin tutarı ("montaj ücreti hariç nakliye ne kadar?", "kurulum ile nakliye ne kadar tutar?"),
    işin fiyatının beklemesi ("montaj için fiyatı sonra konuşuruz", "vinç parasını"), kesinleşmenin öznesi ("montaj tarihi değişecek,
    yarın kesinleşir") ve işin, günün seçeneğinin devri ("günlerden hangisi olursa fark etmez") açık seçimi soruya çevirmez: r02
    PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, kabul ederiz abi eline sağlık", "1 olsun, bu şekilde kabul ederiz", "1 olsun, planı kabul ederiz",
    "1 olsun, bu planı onaylarız", "1 olsun, kabul ediyoruz", "1 olsun, müşteri beğendi bence de güzel abi",
    "1 olsun, müşteri beğendi bence de çok güzel olmuş eline sağlık", "1'i seçtik onaylarız", "1 olsun, öyleyse kabul ederiz",
    "1 olsun, olduğu gibi onaylarız", "1 olsun, onaylıyoruz"])
def test_hakem37_olumlu_soz_onay(tmp_path, metin):
    """Tur 37: evin çatısının vurgulu ve övgülü açık sözü ("1 olsun, bu şekilde kabul ederiz", "olduğu gibi onaylarız", "bence de
    güzel abi") onaydır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 38: kişinin isteği ("müşteri gelsin", "müşteriye sorun"), öteki çatıyı anan taahhüt, "teslim"li dahil fiyatı, bağlaçsız
# sıralanan fiyat, kişinin koşuluyla kesinleşme ve "ama sonra" kararsızdır; ölçünün "kaç"ı, işin kendi fiyatı ve kalan çatıların seçeneği
# değil
@pytest.mark.parametrize("metin", [
    "1 olsun, müşteri gelsin kabul ederiz", "1 olsun, müşteri gelsin onaylarız", "1 olsun, kabul ederiz müşteri de gelsin",
    "1 olsun, onaylarız eşi de gelsin", "1 olsun, kabul ederiz netleştirelim", "1 olsun, kabul ederiz netleşelim",
    "1 olsun, kabul ederiz müşteriye sorun", "1 olsun, onaylarız bir de müşteriye sorun", "1 olsun, kabul ederiz müşteriye de sorun",
    "1 olsun, kabul ederiz ev sahibi yok", "1 olsun, kabul ederiz müşteri yok", "1 olsun, kabul ederiz devam yok",
    "1 olsun, kabul ederiz çizim yok", "1 olsun, ikincisi de olur kabul ederiz", "1 olsun, kabul ederiz ikincisi de olur",
    "2 olsun, kabul ederiz müşteri de gelsin", "2 olsun, müşteri gelsin kabul ederiz", "2 olsun, kabul ederiz netleştirelim",
    "2 olsun, kabul ederiz müşteriye sorun", "2 olsun, ikincisi de olur kabul ederiz",
    "1 olsun, müşteri istedi bence de olur ama donduralım", "1 olsun, müşteri istedi bence de olur yarın netleştirelim",
    "1 olsun, müşteri istedi bence de olur emin olalım", "1 olsun, müşteri istedi bence de olur bir daha emin olalım",
    "1 olsun, müşteri istedi bence de olur sonra netleşelim", "1 olsun, müşteri istedi bence de olur ama önce fiyat alalım",
    "1 olsun, müşteri istedi bence de olur önce teklif alalım", "1 olsun, müşteri istedi bence de olur önce bir fiyat alalım",
    "1 olsun, müşteri istedi bence de olur para gelsin başlayalım", "1 olsun, müşteri istedi bence de olur havale gelsin başlayalım",
    "1 olsun, müşteri istedi bence de olur müşteriye sorun", "1 olsun, müşteri istedi bence de olur bir de müşteriye sorun",
    "2 olsun, müşteri istedi bence de olur emin olalım", "2 olsun, müşteri istedi bence de olur ama donduralım",
    "2 olsun, müşteri istedi bence de olur önce fiyat alalım", "2 olsun, müşteri istedi bence de olur müşteriye sorun",
    "2 olsun, müşteri istedi bence de olur para gelsin başlayalım", "1 olsun, bakalım nakliye dahil teslim ne kadar?",
    "1 olsun, bakalım nakliye dahil teslimde ne kadar?", "1 olsun, bakalım nakliye ücreti dahil teslim ne kadar?",
    "1 olsun, bakalım nakliye ücreti dahil montajlı ne kadar?", "1 olsun, bakalım nakliye ücretiyle kurulumlu ne kadar?",
    "1 olsun, bakalım nakliye fiyatı dahil montaj dahil ne kadar?", "1 olsun, bakalım nakliye ücreti dahil kurulum da dahil ne kadar?",
    "1 olsun, bakalım montaj ücreti dahil nakliyeli ne kadar?", "1 olsun, bakalım kaça gelir?", "1 olsun, bakalım ne kadara gelir?",
    "1 olsun, bakalım nakliye dahil kaça gelir?", "1 olsun, bakalım kaç bin?", "1 olsun, bakalım kaç bin lira?",
    "2 olsun, bakalım nakliye ücreti dahil montajlı ne kadar?", "2 olsun, bakalım nakliye fiyatı dahil montaj dahil ne kadar?",
    "2 olsun, bakalım kaça gelir?", "2 olsun, bakalım kaç bin?", "2 olsun, fiyatı sonra konuşuruz montajı da",
    "2 olsun, fiyatı montajı sonra konuşuruz", "2 olsun, fiyat montaj nakliye sonra konuşuruz",
    "2 olsun, fiyat konusunu montajla beraber konuşuruz", "2 olsun, fiyatı sonra montajla birlikte konuşuruz",
    "2 olsun, fiyatı ayrıca montajı da konuşuruz", "2 olsun, fiyatı konuşuruz bir de montajı", "2 olsun, fiyatı, montajı sonra konuşuruz",
    "2 olsun, fiyatı ödemeyi sonra konuşuruz", "2 olsun, fiyatı teslimi sonra konuşuruz",
    "2 olsun, fiyatı montajı nakliyeyi sonra konuşuruz", "2 olsun, fiyatı montajı hepsini sonra konuşuruz",
    "1 olsun, fiyatı sonra konuşuruz montajı da", "1 olsun, montaj ekibi gelsin, yarın kesinleşir",
    "1 olsun, usta baksın, yarın kesinleşir", "1 olsun, montajcı yarın bakacak, kesinleşir",
    "2 olsun, montaj ekibi gelsin, yarın kesinleşir", "2 olsun, usta baksın, yarın kesinleşir",
    "2 olsun, montajcı yarın bakacak, kesinleşir", "1 olsun, kalanlardan hangisi uygunsa",
    "1 olsun kardeşim, usta baksın, yarın kesinleşir", "2 olsun, abi montaj ekibi gelsin yarın kesinleşir",
    "1 olsun, onaylarız. Müşteri gelsin", "1 olsun, eşim gelsin kabul ederiz", "1 olsun, hanım gelsin onaylarız",
    "1 olsun, ev sahibi gelsin kabul ederiz", "1 olsun, müşteri dönsün kabul ederiz", "1 olsun, müşteri bir gelsin kabul ederiz",
    "1 olsun, müşteri de bir gelsin onaylarız", "1 olsun, müşteri gelsin hemen onaylarız", "1 olsun abi, müşteri gelsin kabul ederiz",
    "1 olsun, müşteri gelsin kabul ederiz abi", "Merhaba, 1 olsun, müşteri gelsin onaylarız", "1 olsun, müşteri gelsin onay veririz",
    "1 olsun, müşteri gelsin onaylayalım", "1 olsun, müşteri gelsin, kabul ederiz", "1 olsun. Müşteri gelsin kabul ederiz",
    "1 olsun, müşteriye sorun kabul ederiz", "1 olsun, kabul ederiz müşteriye bir sorun", "1 olsun, eşine de sorun kabul ederiz",
    "1 olsun, kabul ederiz müşteriyi arayın", "1 olsun, kabul ederiz ikincisi de güzel", "1 olsun, üçüncüsü de olur kabul ederiz",
    "1 olsun, kabul ederiz üçüncüsü de uygun", "2 olsun, üçüncüsü de olur kabul ederiz",
    "1 olsun, bakalım montaj ücreti dahil teslim ne kadar?", "1 olsun, bakalım nakliye bedeli dahil teslim ne kadar?",
    "1 olsun, bakalım nakliye ücreti dahil anahtar teslim ne kadar?", "1 olsun, bakalım montaj ücreti dahil anahtar teslim kaç para?",
    "1 olsun, bakalım nakliye ücreti hariç teslim ne kadar?", "1 olsun, bakalım montaj fiyatı dahil teslim fiyatı ne kadar?",
    "1 olsun, bakalım nakliye ücreti dahil teslim fiyatı ne kadar?", "1 olsun, bakalım nakliye ücretiyle teslim ne kadar?",
    "1 olsun, bakalım montaj ücretiyle birlikte teslim ne kadar?", "2 olsun, bakalım nakliye ücreti dahil anahtar teslim ne kadar?",
    "2 olsun, fiyatı montajı falan sonra konuşuruz", "2 olsun, fiyatı detayları sonra konuşuruz",
    "2 olsun, fiyatı geri kalanı sonra konuşuruz", "2 olsun, fiyatı ödeme şeklini sonra konuşuruz", "2 olsun, ekip gelsin, sonra netleşir",
    "2 olsun, montaj ekibi baksın, kesinleşir", "2 olsun, nakliyeci gelsin, kesinleşir", "2 olsun, usta yarın bakacak, kesinleşir",
    "1 olsun, kabul ederiz müşteri gelsin", "1 olsun, onaylarız müşteri gelsin", "1 olsun, bence de olur kabul ederiz müşteri gelsin",
    "1 olsun, müşteri istedi bence de olur müşteri gelsin", "2 olsun, müşteri istedi bence de olur müşteri gelsin",
    "2 olsun, kabul ederiz müşteri gelsin", "2 olsun, kalanlardan hangisi uygunsa", "2 olsun, diğerlerinden hangisi uygunsa",
    "2 olsun, fiyatı, detayları sonra konuşuruz", "1 olsun, fiyatı detayları sonra konuşuruz",
    "2 olsun, fiyatı montajı ödemeyi sonra konuşuruz", "2 olsun, müşteri bir baksın", "2 olsun, eşi de görsün",
    "1 olsun, hanım bir baksın kabul ederiz", "2 olsun, montaj ekibi gelsin, kesinleşir", "2 olsun, kapora gelince kesinleşir",
    "2 olsun, bakalım metrekaresi kaç para?", "2 olsun, montajı fiyatı sonra konuşuruz", "1 olsun, güzel ama sonra",
    "1 olsun, bence de güzel ama sonra", "2 olsun, bence de güzel ama bekleyelim", "2 olsun, bence de güzel ama donduralım",
    "1 olsun, son onayı müşteri versin", "1 olsun, müşteri kontrol etsin kabul ederiz"])
def test_hakem38_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 38 (Y1, Y2, O1, O2, O4, O5, önceden var): kişinin isteği ("müşteri gelsin kabul ederiz", "kabul ederiz müşteriye sorun",
    "müşteri gelsin, kabul ederiz"), öteki çatıyı anan taahhüt ("ikincisi de olur kabul ederiz"), "teslim"li dahil fiyatı ("nakliye
    ücreti dahil teslim ne kadar?"), bağlaçsız sıralanan fiyat ("fiyatı montajı sonra konuşuruz", "fiyatı, detayları sonra
    konuşuruz"), kişinin koşuluyla kesinleşme ("usta baksın, yarın kesinleşir"), "emin olalım", "para gelsin başlayalım", "güzel ama
    sonra", "kaça gelir?", "kalanlardan hangisi uygunsa" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, bakalım metrekaresi kaç?", "2 olsun, bakalım panel sayısı kaç?", "2 olsun, bakalım metrekare kaç?",
    "2 olsun, montaj fiyatını ve nakliyeyi sonra konuşuruz", "2 olsun, montajın fiyatı ile nakliyeyi sonra konuşuruz",
    "2 olsun, imza tarihi değişecek, yarın kesinleşir", "2 olsun, bakalım eğim kaç?", "2 olsun, bakalım brüt kaç?",
    "2 olsun, montaj fiyatını ve nakliye fiyatını sonra konuşuruz", "2 olsun, montaj ücretini ve nakliyeyi sonra konuşuruz",
    "2 olsun, kombi fiyatını ve montajı sonra konuşuruz", "2 olsun, nakliye ücreti ile montajı sonra konuşuruz",
    "2 olsun, sorun yok kabul ederiz", "2 olsun, müşteri de beğendi kabul ederiz", "2 olsun, kabul ederiz kolay gelsin",
    "2 olsun, müşteri istedi bence de olur çizimi gönderin", "2 olsun, müşteri istedi, çizimi müşteriye gönderin",
    "2 olsun, bakalım yüksekliği kaç?", "2 olsun, montajla ilgili fiyatı sonra konuşuruz", "2 olsun, montaj işçiliği fiyatını konuşuruz",
    "2 olsun, güzel ama teklif bekliyoruz", "Çatı 2 olsun müşteri içini kendisi yapsın", "2 olsun, müşteri boyasını kendisi alsın"])
def test_hakem38_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 38 (O1, O3, sınır): ölçünün "kaç"ı ("metrekaresi kaç?", "eğim kaç?"), işin kendi fiyatı ("montaj fiyatını ve nakliyeyi
    sonra konuşuruz", "montaj işçiliği fiyatını"), devir ("temel müşteriye kalsın"), bildirim ("müşteri de biz de kabul ederiz",
    "montaj ekibi pazartesi gelecek, yarın kesinleşir") açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, müşteri de onayladı kabul ederiz", "1 olsun, sorun yok kabul ederiz"])
def test_hakem38_olumlu_soz_onay(tmp_path, metin):
    """Tur 38: evin çatısının bildirimli ve "sorun yok"lu açık sözü ("1 olsun, müşteri de onayladı kabul ederiz", "sorun yok kabul
    ederiz") onaydır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 39: kişinin razılığı ve onayı ("müşteri razı olsun", "müşteri evet desin"), bitişik sıra sözlü taahhüt ("ikincide
# olur"), "teslim fiyatı", fiyatın "kaça"sı ve ardında kesinleşme olan işçi isteği kararsızdır; "kolay gelsin", başka işin isteği, -cI'lı
# meslek ve bileşik ad, "bekletmeyin" ve "bekleyemeyiz" değil
@pytest.mark.parametrize("metin", [
    "1 olsun, müşteri razı olsun", "2 olsun, müşteri bir uğrasın", "2 olsun, müşteri razı olsun", "2 olsun, müşteri evet desin",
    "2 olsun, babası bir baksın", "1 olsun, ikincide olur kabul ederiz", "1 olsun, kabul ederiz ikincide olur",
    "1 olsun, bakalım teslim fiyatı ne kadar?", "2 olsun, bakalım kdv dahil teslim ne kadar?", "2 olsun, bakalım metrekaresi kaça?",
    "2 olsun, bakalım metrekaresi kaça geliyor?", "2 olsun, bakalım metrekaresi kaça gelir?", "2 olsun, bakalım m2 kaça?",
    "2 olsun, bakalım metrekare kaça?", "2 olsun, bakalım metrekaresi kaç liradan?", "2 olsun, bakalım metrekaresi kaç euro?",
    "2 olsun, bakalım metrekaresi kaç dolar?", "2 olsun, bakalım metrekaresi kaç ediyor?", "2 olsun, bakalım metrekaresi kaç tutuyor?",
    "2 olsun, bakalım metrekaresi kaça mal olur?", "2 olsun, bakalım metrekaresi kaça çıkar?", "2 olsun, bakalım metrekaresi kaça olur?",
    "2 olsun, bakalım panel kaça?", "2 olsun, bakalım brüt kaça?", "2 olsun, bakalım net kaça?", "2 olsun, bakalım metresi kaça?",
    "2 olsun, bakalım tane kaça?", "2 olsun, bakalım metrekareye kaç?", "2 olsun, bakalım toplam metrekare kaça?",
    "Selam 2 olsun, bakalım metrekaresi kaça?", "2 olsun, güzel ama bekleyelim", "2 olsun, müşteri istedi bence de olur fiyatı öğrenelim",
    "2 olsun, müşteri istedi bence de olur önce fiyatı öğrenelim", "2 olsun. Bakalım metrekaresi kaça geliyor",
    "1 olsun, usta gelsin baksın", "1 olsun, montajdan önce müşteri bir görsün", "1 olsun, müşteri kaporayı yatırsın",
    "1 olsun, müşteri tamam olsun", "2 olsun, müşteri emin olsun", "2 olsun, vinci fiyatı sonra konuşuruz",
    "2 olsun, güzel ama beklemede kalsın", "2 olsun, bekleyelim"])
def test_hakem39_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 39 (Y1, Y2, Y3, önceden var): kişinin razılığı ve onayı ("müşteri bir razı olsun", "müşteri emin olsun", "müşteri evet
    desin", "babası bir baksın", "müşteri bir uğrasın"), bitişik sıra sözlü taahhüt ("ikincide olur kabul ederiz"), "teslim fiyatı ne
    kadar?", fiyatın "kaça"sı ("metrekaresi kaça?", "kaç euro?", "kaça mal olur?") ve ardında kesinleşme olan işçi isteği ("montaj
    ekibi gelsin, kesinleşir") kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, usta kolay gelsin", "Patron kolay gelsin, 2 olsun", "2 olsun patron kolay gelsin", "Ustalar kolay gelsin, 2 olsun",
    "Ekip kolay gelsin, 2 olsun", "2 olsun, montajcı arkadaşlara kolay gelsin", "2 olsun, ekip arkadaşlara kolay gelsin",
    "2 olsun, ustalar kolay gelsin", "Hocam 2 olsun, ekip kolay gelsin", "2 olsun, usta gelsin montaja başlasın",
    "2 olsun, ekip gelsin kursun", "2 olsun, montaj ekibi gelsin montaja başlasın", "2 olsun, ustalar pazartesi gelsin",
    "2 olsun, ekip hafta sonu gelsin", "2 olsun, nakliyeci cumartesi gelsin", "2 olsun, montaj ekibi hemen gelsin",
    "2 olsun, montajcı arkadaş gelsin kursun", "2 olsun, müşteri gelsin teslim alsın", "2 olsun, usta temeli kontrol etsin",
    "2 olsun, usta zemini kontrol etsin", "2 olsun, ekip zemine baksın", "2 olsun, usta arsaya baksın",
    "2 olsun, usta zemine bir baksın montajdan önce", "2 olsun, mühendis statiği kontrol etsin", "2 olsun, nakliyeyi müşteri ödesin",
    "2 olsun, nakliye parasını müşteri ödesin", "2 olsun, vinç parasını müşteri ödesin", "2 olsun, temel parasını müşteri ödesin",
    "2 olsun, müşteri faturayı imzalasın", "2 olsun, temel için mühendise danışırız", "2 olsun, montaj ekibine danışırız gün için",
    "2 olsun, montaj günü için ekibe sorarız", "2 olsun, montaj tarihi için ekibe sorun", "2 olsun, usta pazartesi baksın temele",
    "2 olsun, usta gelsin temeli kontrol etsin", "2 olsun, ekip gelsin vinçle indirsin", "2 olsun, müşteri gelsin anahtarı alsın",
    "2 olsun, hiç sorun yok kabul ederiz", "2 olsun, bakalım teslimat ücreti ne kadar?", "2 olsun, bakalım klima montajlı ne kadar?",
    "2 olsun, bakalım kombi montajlı ne kadar?", "2 olsun, bakalım mutfak dolabı montajlı ne kadar?",
    "2 olsun, montajcı fiyatını sonra konuşuruz", "2 olsun, nakliyeci fiyatını sonra konuşuruz",
    "2 olsun, nakliyeci ücretini sonra konuşuruz", "2 olsun, montajcı ücretini sonra konuşuruz",
    "2 olsun, elektrikçi fiyatını sonra konuşuruz", "2 olsun, tesisatçı fiyatını sonra konuşuruz",
    "2 olsun, boyacı fiyatını sonra konuşuruz", "2 olsun, vinççi fiyatını sonra konuşuruz",
    "2 olsun, montajcının fiyatını sonra konuşuruz", "2 olsun, panel montajı ücretini sonra konuşuruz",
    "2 olsun, su tesisatı fiyatını sonra konuşuruz", "2 olsun, montajcı fiyatı verir sonra konuşuruz",
    "2 olsun, montajcıyla fiyatı sonra konuşuruz", "2 olsun, nakliyeciyle fiyatı sonra konuşuruz",
    "2 olsun, fiyatı nakliyeciyle sonra konuşuruz", "2 olsun, güzel ama bekleyemeyiz", "2 olsun, güzel ama beklemek yok",
    "2 olsun, güzel ama bekletmeden", "2 olsun, güzel ama bekletmeyin", "2 olsun, güzel ama beklemeyelim", "2 olsun, güzel ama beklemeyin",
    "2 olsun, güzel ama dondurmayın", "2 olsun, beğendik ama bekletmeyin", "2 olsun, müşteri beğendi ama bekletmeyin",
    "2 olsun, tamamdır ama bekletmeyin", "2 olsun, güzel ama bekletmeyelim", "2 olsun, kombi modellerinden hangisi uygunsa",
    "Selam hocam, 2 olsun, ustalar kolay gelsin", "Kolay gelsin, 2 olsun. Ekip pazartesi gelsin", "2 olsun. Ekip cumartesi gelsin kursun",
    "2 olsun. Usta zemine bi baksın", "2 olsun, nakliyeci fiyatını sonra konuşuruz abi", "2 olsun. Montajcı fiyatını sonra konuşuruz",
    "Hayırlı işler, 2 olsun, ekip kolay gelsin", "2 olsun, bekletmeyin"])
def test_hakem39_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 39 (O1, O2, O4, sınır): "kolay gelsin", başka işin isteği ("ustalar pazartesi gelsin", "nakliyeyi müşteri ödesin", "usta
    zemine bir baksın"), -cI'lı meslek ("tesisatçı fiyatını sonra konuşuruz"), "klima montajlı ne kadar?", "bekletmeyin",
    "bekleyemeyiz" ve "bekletmeden" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, usta kolay gelsin", "1 olsun, müşteri de kabul etti onaylarız", "1 olsun, müşteri de onay verdi kabul ederiz",
    "1 olsun, güzel ama bekleyemeyiz", "1 olsun, güzel ama bekletmeyin", "1 olsun, güzel ama bekletmeden"])
def test_hakem39_olumlu_soz_onay(tmp_path, metin):
    """Tur 39: evin çatısının "kolay gelsin"li, bildirimli, "sorun yok"lu ve "bekletmeyin"li açık sözü ("1 olsun, usta kolay gelsin",
    "müşteri de onay verdi kabul ederiz", "güzel ama bekleyemeyiz") onaydır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 40: bekleme adı ("beklemeye alalım", "bekleme olsun", "biraz beklesek olmaz mı"), ekibin kendi adıyla inceleme
# ("montaj ekibi bir baksın"), gelmenin ardındaki koşul ("usta gelsin ona göre", "müşteri gelsin konuşsun"), çatıyı da anan soru
# ("çatı ve montaj için müşteriye sorarız"), iki hizmetli fiyat ("nakliye montajlı ne kadar?"), konuyla birlikte bekletilen çatı
# ("montajcı fiyatını ve çatıyı sonra konuşuruz"), dolgulu kesinleşme ("bekletmeyin yarın kesinleşir") ve "kaç" fiyat soruları
# kararsızdır; "ekip hazır olsun", "usta yarın uğrasın", "kapı rengini müşteriye sorarız", "Allah utandırmasın" değil
@pytest.mark.parametrize("metin", [
    "2 olsun, montaj ekibi bir baksın", "2 olsun, montaj ekibi baksın", "2 olsun, montaj ustası bir baksın",
    "2 olsun, montaj ekibi gelsin baksın", "2 olsun, montaj ekibi bir görsün", "2 olsun, montaj ekibi incelesin",
    "2 olsun, montaj ekibi kontrol etsin", "2 olsun, kurulum ekibi baksın", "2 olsun, montaj ustası gelsin görsün",
    "Hocam 2 olsun, montaj ekibi bir baksın", "2 olsun abi, montaj ekibi gelsin bir baksın", "2 olsun, cuma günü usta bir baksın",
    "2 olsun, usta gelsin ona göre", "2 olsun, usta gelsin konuşuruz", "2 olsun, usta gelsin bir ölçsün ona göre",
    "2 olsun, müşteri gelsin konuşsun", "2 olsun, müşteri gelsin bir konuşsun", "2 olsun, müşteri gelsin kaporayı versin",
    "2 olsun, müşteri gelsin parayı versin", "1 olsun, beklemeye alalım", "1 olsun, beklemeye alın", "1 olsun, beklemeye alın lütfen",
    "Hocam 1 olsun, beklemeye alalım", "1 olsun. Beklemeye alalım", "1 olsun tamam, beklemeye alın", "1 olsun, tamam beklemeye alalım",
    "1 olsun, beğendik beklemeye alalım", "1 olsun, güzel ama beklemeye alalım", "1 olsun, bekletmeye alın", "1 olsun, dondurmaya alalım",
    "1 olsun, beklemeye geçelim", "1 olsun, beklemeyi düşünüyoruz", "1 olsun, beklemeyi isteriz", "1 olsun, beklemeyi tercih ederiz",
    "1 olsun, beklemenizi rica ederiz", "1 olsun, bekletmenizi rica ederiz", "1 olsun, beklemenizi istiyoruz", "1 olsun, bekleme olsun",
    "1 olsun, bekleme yapalım", "1 olsun, bekleme yapın", "Evin kendi çatısı olsun, beklemeye alın",
    "Kendi çatısı kalsın, beklemeye alalım", "PA-06 olsun, beklemeye alın", "2 olsun, beklemeye alalım", "2 olsun, beklemeye alın",
    "2 olsun, bekleme olsun", "2 olsun, beklemeyi tercih ederiz", "2 olsun, beklemenizi rica ederiz",
    "2 olsun, beklemeyelim ama sonra kesinleşir", "2 olsun, bekletmeyin yarın kesinleşir", "2 olsun, biraz beklesek olmaz mı",
    "2 olsun, itiraz yok ama sonra kesinleşir", "2 olsun, sorun yok yarın kesinleşir",
    "2 olsun, montajcı fiyatını ve çatıyı sonra konuşuruz", "2 olsun, montajcı fiyatını da çatıyı da sonra konuşuruz",
    "2 olsun, nakliyeci ücretini ve çatıyı sonra konuşuruz", "2 olsun, montajcı fiyatını ve çatı fiyatını sonra konuşuruz",
    "2 olsun, montaj fiyatını ve çatı fiyatını sonra konuşuruz", "2 olsun, montaj fiyatını ve çatıyı sonra konuşuruz",
    "2 olsun, elektrikçi fiyatını ve kırma çatıyı sonra konuşuruz", "2 olsun, montajcı fiyatını sonra konuşuruz çatıyı da",
    "2 olsun, anahtar teslim fiyatını sonra konuşuruz", "2 olsun, ekiple çatıyı sonra konuşuruz",
    "2 olsun, montajcıyla çatıyı sonra konuşuruz", "2 olsun, duvar fiyatı ile çatıyı sonra konuşuruz",
    "2 olsun, montajcıyla çatı fiyatını sonra konuşuruz", "2 olsun, bakalım kaçtan?", "2 olsun, bakalım metrekaresi kaç bine?",
    "2 olsun, bakalım metrekaresi kaçtan?", "2 olsun, bakalım metrekaresi kaç kuruş?", "2 olsun, bakalım metrekaresine kaç?",
    "2 olsun, bakalım metrekaresini kaça veriyorsunuz?", "2 olsun, bakalım kaça verirsiniz?", "2 olsun, bakalım kaça patlar?",
    "2 olsun, bakalım kaça yaparsınız?", "2 olsun, bakalım kaç liraya?", "2 olsun, bakalım metrekaresi kaç dolardan?",
    "2 olsun, bakalım metrekaresi kaç ediyo?", "2 olsun, bakalım metrekaresi kaç tutuyo?", "2 olsun, bakalım metrekaresi kaç geliyo?",
    "2 olsun, bakalım ne kadar tutuyo?", "2 olsun, bakalım ne kadar ediyo?", "2 olsun, bakalım kaça geliyo?",
    "2 olsun, bakalım nakliye montajlı ne kadar?", "2 olsun, bakalım montaj nakliyeli ne kadar?",
    "2 olsun, bakalım nakliye kurulumlu ne kadar?", "2 olsun, çatı ve montaj için müşteriye sorarız",
    "2 olsun, çatı tipi ve teslim tarihi için müşteriye soralım", "2 olsun, çatı ve renk için müşteriye soracağız",
    "Merhaba 1 olsun, beklemeye alalım", "2 olsun hocam, montaj ekibi gelsin bir baksın", "2 olsun. Montaj ekibi baksın",
    "2 olsun, montaj ekibimiz bir baksın", "2 olsun, bizim montaj ekibi bir göz atsın", "2 olsun, montaj ustamız bir baksın",
    "2 olsun, bakalım kaça verirsiniz", "2 olsun, bekletmeyin ama yarın kesinleşir", "2 olsun, beklemeye aldık",
    "2 olsun, tamam yarın kesinleşir", "1 olsun, ertelemeyelim ama yarın kesinleşir"])
def test_hakem40_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 40 (Y1, O1–O6, önceden var): bekleme adı ("1 olsun, beklemeye alalım", "bekleme olsun", "beklemenizi rica ederiz"),
    "montaj ekibi bir baksın", "usta gelsin ona göre", "müşteri gelsin kaporayı versin", "çatı ve montaj için müşteriye sorarız",
    "nakliye montajlı ne kadar?", "montajcı fiyatını ve çatıyı sonra konuşuruz", "anahtar teslim fiyatını sonra konuşuruz",
    "bekletmeyin yarın kesinleşir", "tamam yarın kesinleşir", "kaça verirsiniz", "kaç liraya", "ne kadar tutuyo?" kayıt almaz: plan
    r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, ekip hazır olsun", "2 olsun, ekip pazartesi hazır olsun", "2 olsun, montaj ekibi hazır olsun", "2 olsun, usta hazır olsun",
    "2 olsun, ekip pazartesi uğrasın", "2 olsun, usta yarın uğrasın", "2 olsun, Allah utandırmasın", "2 olsun, beklemeyin hemen başlayın",
    "2 olsun, bakalım eğim kaç derece?", "2 olsun, bakalım kaç kişi gelecek?", "Selam hocam 2 olsun, ekip pazartesi hazır olsun",
    "Merhaba, 2 olsun. Ekip hazır olsun", "2 olsun. Bekletmeyelim", "2 olsun, beklemeye gerek yok", "2 olsun, beklemek yok",
    "2 olsun, ekip pazartesi gelsin", "2 olsun, montaj tarihini sonra konuşuruz", "2 olsun, kapı rengini müşteriye sorarız",
    "2 olsun, ustaya sorarız montaj gününü", "2 olsun, ertelemeyelim"])
def test_hakem40_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 40 (O7, önceden var, sınır): "ekip pazartesi hazır olsun", "usta yarın uğrasın", "kapı rengini müşteriye sorarız",
    "ustaya sorarız montaj gününü", "Allah utandırmasın", "Bekletmeyelim", "beklemeye gerek yok", "eğim kaç derece?" ve "montaj
    tarihini sonra konuşuruz" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, hayırlı işler", "1 olsun, bekletmeyin", "1 olsun, ertelemeyelim"])
def test_hakem40_olumlu_soz_onay(tmp_path, metin):
    """Tur 40: evin çatısının "bekletmeyin"li ve "hayırlı işler"li açık sözü onaydır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 41: kodla yazılmış ret "Allah …" ile açılsa da seçim değildir ("Allah aşkına PA-06-K olmasın"); zaman sözüyle kişiye
# sorma ("pazartesi günü / gün içinde / teslim öncesi müşteriye sorarız", "montaj öncesi ustaya danışırız"), erteleme adı ("ertelemek
# istiyoruz", "beklememiz lazım"), işçinin iyelik adıyla inceleme ("montaj işçileri baksın", "montaj ekibinin ustası baksın") ve
# öznesiz değişme ("hiç sorun yok sonra değişebilir") kararsızdır; ivedilik ("beklemeye hiç gerek yok", "bekleme olmadan başlayın"),
# bekleme adının başka anlamı ("bekleme parası"), beğenilmiş çatının yanındaki başka konunun ertelemesi ("çatıyı beğendik montaj
# gününü sonra konuşuruz"), "ona göre"nin emri ("ona göre malzeme gönderin"), işçinin işi ("usta yerinde değiştirir") ve sayı ya da
# saat sorusu ("kaç binaya yeter", "saat kaçtan itibaren") değil
@pytest.mark.parametrize("metin", [
    "1 olsun, beklemede kalsın", "2 olsun, bir süre beklemek istiyoruz", "2 olsun, biraz beklememiz lazım",
    "2 olsun, montaj ekibinin ustası baksın", "2 olsun, usta gelsin ona göre karar veririz", "2 olsun, montaj işçileri bir baksın",
    "2 olsun, gün içinde müşteriye sorarız", "2 olsun, iki gün sonra müşteriye sorarız", "2 olsun, 2 gün içinde müşteriye sorarız",
    "2 olsun, pazartesi günü müşteriye sorarız", "1 olsun, pazartesi günü müşteriye sorarız", "2 olsun, cuma günü ustaya sorarız",
    "2 olsun, gündüz müşteriye sorarız", "2 olsun, toplantı günü müşteriye sorarız", "2 olsun, teslim öncesi müşteriye sorarız",
    "2 olsun, montaj öncesi müşteriye sorarız", "2 olsun, müşteriye sorarız gün içinde", "2 olsun, müşteriye sorarız montaj öncesi",
    "2 olsun, müşteriye sorarız teslim öncesi", "2 olsun, müşteriye sorarız iki gün sonra", "2 olsun, bakalım nakliye montajlı kaça?",
    "2 olsun, bakalım kaçtan veriyorsunuz?", "2 olsun, hiç sorun yok sonra değişebilir", "2 olsun, müşteri sonra değiştirir",
    "2 olsun, ertelemeyi düşünüyoruz", "2 olsun, ertelemeye aldık", "2 olsun, ertelemek istiyoruz", "Allah aşkına 2 olmasın",
    "Allah aşkına kırma olmasın", "Allah aşkına PA-06-K olmasın", "2 olsun hocam 2 gün sonra müşteriye sorarız",
    "2 olsun, yarın gündüz müşteriye sorarız", "2 olsun, gün sonunda müşteriye sorarız", "2 olsun, randevu günü müşteriye sorarız",
    "2 olsun, imza günü müşteriye sorarız", "2 olsun, kapora günü müşteriye sorarız", "2 olsun, montaj sırasında müşteriye sorarız",
    "2 olsun, teslimde müşteriye sorarız", "2 olsun, nakliye öncesi müşteriye danışırız", "2 olsun, montaj günü müşteriye sorarız",
    "2 olsun, montaj günü ustaya sorarız", "2 olsun, birkaç gün içinde müşteriye sorarız", "2 olsun, 1 gün sonra müşteriye sorarız",
    "2 olsun, bir gün müşteriye sorarız", "2 olsun, aynı gün müşteriye sorarız", "2 olsun, ertesi gün müşteriye sorarız",
    "2 olsun, haftaya salı günü müşteriye sorarız", "2 olsun, müşteriye sorarız pazartesi günü", "2 olsun, müşteriye sorarız teslimde",
    "2 olsun, ustaya danışırız montaj öncesi", "2 olsun, eşine sorarız gün içinde", "2 olsun, ev sahibine sorarız pazartesi günü",
    "2 olsun, mühendise sorarız teslim öncesi", "Merhaba 2 olsun, pazartesi günü müşteriye sorarız",
    "2 olsun hocam, gün içinde müşteriye sorarız", "2 olsun. Pazartesi günü müşteriye sorarız",
    "2 olsun, tamam pazartesi günü müşteriye sorarız", "PA-06-K olsun, pazartesi günü müşteriye sorarız",
    "Çatı 2 olsun, pazartesi günü müşteriye sorarız", "2 numara olsun, gün içinde müşteriye sorarız",
    "3 olsun, pazartesi günü müşteriye sorarız", "Allah aşkına PA06K olmasın", "Allah korusun PA-06-K olmasın",
    "Allah korusun PA-06-C olmasın", "Allah bilir PA-06-K olmaz", "Allah aşkına PA-06-K istemiyoruz", "Allah aşkına PA-06-K yapmayın",
    "Allah aşkına PA-06-K'yı çizmeyin", "Allah'tan PA-06-K olmasın", "Allah var PA-06-K olmaz", "Allah şahit PA-06-K olmaz",
    "Allah aşkına PA-06-K değil", "Allah aşkına PA-06-K'yı seçmeyin", "Allah aşkına PA-06-K'dan vazgeçtik",
    "Allah aşkına PA-06-K olmasın abi", "Allah rızası için PA-06-C olmasın", "Allah biliyor ya PA-06-K istemiyoruz",
    "2 olsun, çatıyı müşteriye sorarız", "2 olsun, müşteriye sorun", "2 olsun, montajdan önce müşteri görsün",
    "2 olsun, usta gelsin baksın", "2 olsun, müşteri yarın kesinleştirir", "2 olsun, beklemeye vaktimiz var",
    "2 olsun, çatıyı ve montaj gününü sonra konuşuruz", "2 olsun, bakalım kaç bine?"])
def test_hakem41_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 41 (Y1, O1, önceden var): "Allah aşkına PA-06-K olmasın", "Allah korusun PA-06-C olmasın", "2 olsun, pazartesi günü
    müşteriye sorarız", "teslim öncesi müşteriye sorarız", "ustaya danışırız montaj öncesi", "ertelemek istiyoruz", "biraz beklememiz
    lazım", "montaj işçileri bir baksın", "hiç sorun yok sonra değişebilir" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, beklemeye hiç gerek yok", "2 olsun, beklemeye vakit yok", "2 olsun, beklemeye vaktimiz yok", "2 olsun, bekleme falan yok",
    "2 olsun, bekleme mekleme yok", "2 olsun, beklemek bize uymaz", "2 olsun, beklemek istemiyoruz",
    "2 olsun, beklemek istemiyoruz hemen başlayın", "2 olsun, beklemenize gerek yok", "2 olsun, beklemeye gerek kalmadı",
    "2 olsun, beklemeye gerek görmüyoruz", "2 olsun, beklemeye almayın", "2 olsun, sakın beklemeye almayın",
    "2 olsun, bekleme olmadan başlayın", "2 olsun, hiç bekleme yapmadan gönderin", "2 olsun, bekleme yapmayın", "2 olsun, bekleme olmasın",
    "2 olsun, nakliyede bekleme olmasın", "2 olsun, bekletme hemen gönder", "2 olsun, beklemeden başlayın",
    "2 olsun, dondurmayı düşünmüyoruz", "2 olsun, zemin için montaj ekibi bir baksın", "2 olsun, montaj ekibi zemine baksın",
    "2 olsun, statik için montaj ustası baksın", "2 olsun, usta gelsin kursun", "2 olsun, usta gelsin sonra başlarız",
    "2 olsun, usta gelsin montaja başlasın ona göre malzemeyi gönderin", "2 olsun, montaj tarihini müşteriye sorarız",
    "2 olsun, teslim gününü müşteriye sorarız", "2 olsun, ölçüleri ustaya sorarız",
    "2 olsun, çatıyı onayladık montaj tarihini sonra konuşuruz", "2 olsun, çatı rengini sonra seçeriz",
    "2 olsun, bakalım saat kaçtan itibaren gelirsiniz?", "2 olsun, bakalım saat kaçtan sonra müsaitsiniz?",
    "2 olsun, bakalım kaç binaya yeter?", "2 olsun, tamam montaj tarihi yarın kesinleşir", "2 olsun, kapıyı değiştirirler",
    "2 olsun, usta yerinde değiştirir", "2 olsun, Allah mahcup etmesin", "2 olsun, Allah kimseyi darda bırakmasın",
    "2 olsun, beklemeye gerek de yok", "2 olsun, beklemeye artık gerek yok", "2 olsun, beklemeye pek gerek yok",
    "2 olsun, beklemenize hiç gerek yok", "2 olsun, beklemenize artık gerek yok", "2 olsun, bekletmeye hiç gerek yok",
    "2 olsun, beklemeye tahammülümüz yok", "2 olsun, beklemeye mecalimiz yok", "2 olsun, beklemeye sabrımız yok",
    "2 olsun, bekleme yapmadan başlayın", "2 olsun, bekleme olmadan çizin", "2 olsun, bekleme durumu yok",
    "2 olsun, bekleme gibi bir durum yok", "2 olsun, bekleme söz konusu değil", "2 olsun, bekleme kesinlikle yok",
    "2 olsun, bekletme bizi", "2 olsun abi beklemeye hiç gerek yok", "Hocam 2 olsun, bekleme falan yok hemen çizin",
    "2 olsun, vinç bekleme parası ne kadar?", "2 olsun, nakliyede bekleme masrafı olur mu?",
    "2 olsun, kırmayı beğendik rengini sonra seçeriz", "2 olsun, çatıları beğendik rengi sonra konuşuruz",
    "2 olsun, çatıyı beğendik montaj gününü sonra konuşuruz", "2 olsun, kırma çatıyı beğendik montaj tarihini yarın konuşuruz",
    "2 olsun, çatıyı tamam montajı sonra konuşuruz", "2 olsun, çatıyı onayladık nakliyeyi sonra konuşuruz",
    "2 olsun, kırmayı seçtik rengini sonra konuşuruz", "2 olsun, çatıyı kırma yapalım rengini sonra seçeriz",
    "2 olsun, usta gelsin montaja başlasın ona göre", "2 olsun, ekip gelsin ona göre malzeme gönderin",
    "2 olsun, montaj ekibi gelsin ona göre kamyonu ayarlayın", "2 olsun, usta pazartesi gelsin ona göre hazırlık yapın",
    "2 olsun, ekip gelsin konuşalım montajı", "2 olsun, usta gelsin montaj gününü konuşuruz",
    "2 olsun, çatıyı çok beğendik montajı sonra konuşuruz", "2 olsun, rengini sonra müşteriye sorarız", "2 olsun, usta zemine bir baksın",
    "Çatı 2 olsun, kırma çatıyı yarın ustaya anlatırız"])
def test_hakem41_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 41 (O2–O5, önceden var): "beklemeye hiç gerek yok", "beklemeye vakit yok", "bekleme olmadan başlayın", "beklemeye
    almayın", "kamyon bekleme parası", "çatıyı beğendik montaj gününü sonra konuşuruz", "ekip gelsin ona göre malzeme gönderin",
    "zemin için montaj ekibi baksın", "usta yerinde değiştirir", "saat kaçtan itibaren gelirsiniz?", "teslim tarihini gün içinde
    müşteriye sorarız" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, ertelemeyin", "1 olsun, bekletme", "1 olsun, bekletme hemen gönder"])
def test_hakem41_olumlu_soz_onay(tmp_path, metin):
    """Tur 41: evin çatısının ivedi açık sözü ("1 olsun, bekletme", "bekletme hemen gönder", "ertelemeyin") onaydır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 42: yalın bekleme adının ad okuması ("bekleme gibi", "bekleme söz konusu", "bekleme ama kısa", "kısa bir
# bekleme"), işçinin gelmesine bağlı konuşma ("usta gelsin yarın konuşuruz"), bekleten emir ("ona göre bekleyin / durun / çizin"),
# hitap ve "biz" fiiliyle değişme ("ustam sonra değiştiririz", "2 olsun usta, sonra değiştiririz"), yargıyla kapanmış konudan sonra
# kişiye sorma ("kapı rengi tamam yarın müşteriye sorarız"), başka konuyla birlikte ertelenen çatı ("rengiyle beraber sonra
# konuşuruz") ve "kaç binlere çıkar" kararsızdır; "Allah utandırmasın" dileği, belirtme ekli konunun "gün içinde" sorusu, malzemenin
# işi ve konu listesinin yeni adları ("banyo seramiğini", "işçilik ücretini") değil
@pytest.mark.parametrize("metin", [
    "2 olsun, montaj öncesi ustaya danışırız", "2 olsun, bekleme söz konusu", "2 olsun, bekletme söz konusu",
    "2 olsun, bir bekleme söz konusu", "2 olsun, bekleme durumu söz konusu", "2 olsun, bir bekleme durumu söz konusu",
    "2 olsun, kısa bir bekleme söz konusu", "2 olsun, bekleme durumu var", "2 olsun, bekleme gibi", "2 olsun, bekleme durumu",
    "2 olsun, bekleme olayı", "2 olsun, bekleme ama kısa sürer", "2 olsun, bekleme de söz konusu", "2 olsun, erteleme söz konusu",
    "2 olsun, erteleme durumu söz konusu", "1 olsun, bekleme gibi", "1 olsun, bekleme de",
    "2 olsun, çatıyı beğendik ama sonra karar veririz", "2 olsun, usta gelsin yarın konuşuruz", "2 olsun usta, müşteri sonra değiştirir",
    "2 olsun, usta müşteri sonra değiştirir", "2 olsun, ustam sonra değiştiririz", "2 olsun, usta sonra değiştiririz",
    "2 olsun usta, sonra değiştiririz", "2 olsun hocam usta, sonra değiştiririz", "2 olsun, bakalım kaç binlere çıkar?",
    "2 olsun, bakalım kaç binlere mal olur?", "2 olsun, bakalım kaç binle biter?", "2 olsun, bakalım kaç milyonlara çıkar?",
    "2 olsun, bakalım kaç binliraya?", "2 olsun, bekleme söz konusu abi", "2 olsun, bi bekleme durumu söz konusu",
    "2 olsun, bakalım kaç binlere çıkıyo", "2 olsun, kaç binlere mal olur bakalım", "2 olsun, kapı rengi belli yarın müşteriye sorarız",
    "2 olsun, kapı rengi tamam yarın müşteriye sorarız", "2 olsun, renk tamam akşam müşteriye sorarız",
    "2 olsun, ölçüler tamam yarın ustaya sorarız", "2 olsun, montaj tarihi belli yarın müşteriye sorarız",
    "2 olsun, kapı rengi tamam bugün müşteriye sorarız", "2 olsun, kapı rengi tamam pazartesi müşteriye sorarız",
    "2 olsun, montaj tarihi tamam gün içinde müşteriye sorarız", "2 olsun, usta gelsin ona göre bekleyin",
    "2 olsun, usta gelsin ona göre bekletin", "2 olsun, ekip gelsin ona göre durun", "2 olsun, usta gelsin ona göre onaylayın",
    "2 olsun, usta gelsin ona göre son halini çizin", "2 olsun, çatıyı beğendik ama rengiyle beraber sonra konuşuruz",
    "2 olsun, çatıyı beğendik ama montajla birlikte sonra konuşuruz", "2 olsun, çatıyı beğendik ama rengini ve kendisini sonra konuşuruz",
    "2 olsun, çatıyı müşteri beğendi ama rengiyle beraber sonra konuşuruz", "2 olsun, montaj ekibi gelsin yarın konuşuruz",
    "2 olsun, ekip gelsin yarın konuşalım", "2 olsun, usta gelsin yarın konuşuruz ona göre", "2 olsun hocam, usta gelsin yarın konuşuruz",
    "2 olsun, usta bir gelsin yarın konuşuruz", "3 olsun, usta gelsin yarın konuşuruz", "2 olsun, ustacım sonra değiştiririz",
    "2 olsun, usta sonra değiştirebiliriz", "2 olsun, ustam müşteri sonra değiştirir", "2 olsun, ustam sonra değiştiriyoruz",
    "2 olsun, usta bey sonra değiştiririz", "3 olsun, ustam sonra değiştiririz", "2 olsun, bakalım kaç binlira?",
    "2 olsun, bakalım kaç binlere?", "2 olsun, bakalım kaç binlerde?", "2 olsun, bakalım kaç binler?",
    "2 olsun, bakalım kaç binle çıkarız?", "2 olsun, bakalım kaç milyonla biter?", "3 olsun, bakalım kaç binlere çıkar?",
    "2 olsun, çatıyı beğendik ama kapı rengiyle birlikte sonra konuşuruz", "2 olsun, kırmayı beğendik montajla beraber sonra konuşuruz",
    "2 olsun, çatıyı beğendik ama montajı ve kendisini sonra konuşuruz", "2 olsun, bekleme söz konusu hocam",
    "2 olsun, şu an bekleme söz konusu", "2 olsun, bir süre bekleme söz konusu", "2 olsun, maalesef bekleme söz konusu",
    "2 olsun, bekletme söz konusu abi", "3 olsun, bekleme söz konusu", "2 olsun, bekleme gibi bir durum", "2 olsun, bekleme gibi bir şey",
    "2 olsun, bir bekleme durumu", "2 olsun, kısa bir bekleme", "2 olsun, bekleme falan", "2 olsun, bekleme ama kısa",
    "2 olsun, bekleme acelemiz yok", "2 olsun, erteleme gibi bir durum", "2 olsun. Allah aşkına bunu çizmeyin",
    "2 olsun, Allah aşkına öyle yapmayın", "2 olsun. Allah aşkına onu istemiyoruz", "2 olsun. Allah aşkına bunu seçmeyin",
    "2 olsun, Allah aşkına PA-06-K olmasın", "2 olsun, Allah korusun 3 olmasın", "2 olsun, Allah korusun kırma olmasın",
    "2 olsun, Allah korusun kırma yapılmasın", "2 olsun, Allah aşkına usta kırmayı yapmasın", "2 olsun, Allah utandırmasın kırma olmasın",
    "2 olsun, teslim gününde müşteriye sorarız", "2 olsun, müşteriye gün içinde sorarız", "2 olsun, çatıyı müşteriye gün içinde sorarız",
    "2 olsun, müşteriye yarın sorarız", "2 olsun, kapı rengi tamam müşteriye sorarız", "2 olsun, usta gelsin ona göre durun",
    "2 olsun, çatıyı beğendik rengini ve kendisini sonra konuşuruz"])
def test_hakem42_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 42 (Y1, O3–O9, önceden var): "1 olsun, bekleme gibi", "2 olsun, bekleme söz konusu", "kısa bir bekleme", "usta gelsin
    yarın konuşuruz", "usta gelsin ona göre bekleyin", "ustam sonra değiştiririz", "kaç binlere çıkar?", "kapı rengi tamam yarın
    müşteriye sorarız", "çatıyı beğendik ama rengiyle beraber sonra konuşuruz" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, Allah utandırmasın çatı da güzel olmuş", "2 olsun, Allah utandırmasın kırma çok güzel",
    "2 olsun, Allah utandırmasın 2 gün içinde gönderin", "2 olsun, Allah utandırmasın 3 güne bitirin",
    "2 olsun, Allah mahcup etmesin 1 haftada bitsin", "2 olsun, Allah kimseyi çatısız bırakmasın",
    "2 olsun, Allah utandırmasın kırma daha şık", "2 olsun, Allah kimseyi mahcup etmesin 1 hafta içinde başlayın",
    "Merhaba 2 olsun. Allah utandırmasın çatı çok güzel", "2 olsun hocam, Allah utandırmasın çatı da süper oldu",
    "PA-06-K olsun, Allah utandırmasın kırma çok güzel", "2 olsun, kapı rengini gün içinde müşteriye sorarız",
    "2 olsun, rengini gün içinde müşteriye sorarız", "2 olsun, rengi gün içinde müşteriye sorarız",
    "2 olsun, ölçüleri gün içinde ustaya sorarız", "2 olsun, ölçüyü gün içinde müşteriye sorarız",
    "2 olsun, tarihi gün içinde müşteriye sorarız", "2 olsun, kapı rengini gün sonunda müşteriye sorarız",
    "2 olsun, kapı rengini gün boyunca müşteriye sorarız", "2 olsun, dış cephe rengini gün içinde müşteriye sorarız",
    "2 olsun, teslim tarihini gün içinde müşteriye sorarız", "2 olsun, montajı gün içinde müşteriye sorarız",
    "2 olsun, nakliyeyi gün içinde müşteriye sorarız", "2 olsun, kapı rengini müşteriye gün içinde sorarız",
    "2 olsun, kapı rengini gün içinde müşteriye sorup dönerim", "Merhaba 2 olsun, kapı rengini gün içinde müşteriye sorarız",
    "2 olsun. Kapı rengini gün içinde müşteriye sorarız", "PA-06-K olsun, kapı rengini gün içinde müşteriye sorarız",
    "Abi 2 olsun, Allah utandırmasın çatı süper", "2 olsun. Allah utandırmasın çatıyı çok beğendik",
    "2 olsun, beklemek istemiyoz hemen başlayın", "2 olsun, kapıların rengini gün içinde müşteriye sorarız",
    "2 olsun, teslim sırasında usta malzemeyi kontrol etsin", "2 olsun, renk sonra müşteriye sorarız",
    "2 olsun, renk önce müşteriye sorarız", "2 olsun, işçilik ücretini müşteriye sorarız", "2 olsun, Allah bozmasın çatı çok güzel",
    "2 olsun, Allah eksik etmesin kırma süper", "2 olsun, Allah utandırmasın 2 haftada bitirelim",
    "2 olsun, Allah utandırmasın çatıyı beğendik", "2 olsun, Allah mahcup etmesin çatı süper oldu",
    "2 olsun, dış kapının rengini gün içinde müşteriye sorarız", "2 olsun, kapı ve pencere rengini gün içinde müşteriye sorarız",
    "2 olsun, iç kapıların rengini gün içinde müşteriye sorarız", "2 olsun, banyo seramiğini gün içinde müşteriye sorarız",
    "2 olsun, banyo seramiğini yarın müşteriye sorarız", "2 olsun, seramik rengini gün içinde müşteriye sorarız",
    "2 olsun, adresi gün içinde müşteriye sorarız", "2 olsun, Allah utandırmasın çatı çok güzel",
    "2 olsun, kapı rengini müşteriye yarın sorarız", "2 olsun, montaj gününü müşteriye sorarız",
    "2 olsun, usta gelsin ona göre malzeme hazırlayın", "2 olsun, bekletme hemen gönderin", "2 olsun, bekletme lütfen",
    "2 olsun, kamyon bekleme parası bizden", "2 olsun, kaç binaya yeter", "2 olsun, saat kaçtan itibaren gelirsiniz?",
    "2 olsun, usta malzemeyi kontrol etsin"])
def test_hakem42_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 42 (O1, O2, O10, önceden var): "Allah utandırmasın çatı da güzel olmuş", "Allah eksik etmesin kırma süper", "kapı
    rengini gün içinde müşteriye sorarız", "renk sonra müşteriye sorarız", "teslim sırasında usta malzemeyi kontrol etsin", "banyo
    seramiğini yarın müşteriye sorarız", "beklemek istemiyoz hemen başlayın" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, bekletme lütfen"])
def test_hakem42_olumlu_soz_onay(tmp_path, metin):
    """Tur 42: evin çatısının ivedi açık sözü ("1 olsun, bekletme", "bekletme hemen gönder", "bekletme lütfen") onaydır: r01
    onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 43: yalın bekleme adının ad okuması ("bekleme çabuk biter", "bekleme hemen hemen 1 hafta", "bekleme ha bugün ha
# yarın"), yalnız zayıf dolgulu olumsuz emir ("bekletme artık / hiç"; iki okuma),
# çatının fiyatını anabilecek söz ("ücret farkını / ücretini / işçiliğini / boyasını müşteriye sorarız") ve yargıyla kapanmış konu
# kararsızdır; iyelikli adın sorusu ("montaj ücreti / saati müşteriye sorarız"), uzak dilek ("Allah sizi de bizi de mahcup etmesin"),
# "sorun değil", nesneli ya da dolgulu olumsuz emir ("bizi bekletme artık", "bekletme de hemen başla") ve başka konuya bağlı
# "birlikte" ("montajla birlikte nakliyeyi sonra konuşuruz") değil
@pytest.mark.parametrize("metin", [
    "2 olsun, bekleme çabuk biter", "2 olsun, bekleme hemen hemen 1 hafta", "2 olsun, ücretini müşteriye sorarız",
    "2 olsun, ücret farkını müşteriye sorarız", "2 olsun, aradaki ücret farkını müşteriye sorarız",
    "2 olsun, ücretini müşteriye danışırız", "2 olsun, ücretini müşteriye sorup dönerim", "2 olsun, işçiliğini müşteriye sorarız",
    "2 olsun, boyasını müşteriye sorarız", "2 olsun hocam, ücret farkını müşteriye sorarız", "2 olsun. Ücret farkını müşteriye sorarız",
    "2 olsun, bekleme çabuk geçer", "2 olsun, bekleme hemen bitecek", "2 olsun, kapı rengi seçildi müşteriye sorarız",
    "2 olsun, kırma değil", "2 olsun, 3 değil", "2 olsun, çatıyı seçtik ama fiyatıyla birlikte yarın konuşuruz",
    "2 olsun, bekleme ha bugün ha yarın", "2 olsun, abi Allah korusun kırma olmasın", "2 olsun, Rabbim 3'ü göstermesin",
    "1 olsun, Rabbim kırmayı göstermesin", "1 olsun, bekletme artık", "1 olsun, bekleme artık", "2 olsun, bekletme hiç",
    "2 olsun, bekletme artık"])
def test_hakem43_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 43 (G5, G6): "ücret farkını müşteriye sorarız", "ücretini müşteriye sorarız", "işçiliğini müşteriye sorarız", "bekleme
    çabuk biter", "bekleme hemen hemen 1 hafta", "bekletme artık", "kırma değil" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, Allah kimseyi bu işte mahcup etmesin", "2 olsun, Allah sizi de bizi de mahcup etmesin",
    "2 olsun, Allah bu işte emeği geçenleri utandırmasın", "2 olsun, Allah bu evde oturanlara zeval vermesin",
    "2 olsun, Allah bizi müşterimize karşı mahcup etmesin", "2 olsun, Allah hiç kimseyi yarı yolda bırakmasın",
    "2 olsun, Allah müşteriyi de bizi de utandırmasın", "2 olsun, Allah işimizi rast getirsin kimseyi mahcup etmesin",
    "2 olsun, Allah bu işten kimseyi mahrum etmesin", "2 olsun, Allah bizi bu kışta yolda bırakmasın",
    "2 olsun, Allah montajda da bizi mahcup etmesin", "2 olsun, Allah montajda da kimseyi mahcup etmesin",
    "Merhaba, 2 olsun, Allah kimseyi bu işte mahcup etmesin", "Selamün aleyküm, 2 olsun, Allah sizi de bizi de mahcup etmesin",
    "Hayırlı akşamlar. 2 olsun. Allah kimseyi bu işte yarı yolda bırakmasın", "PA-06-K olsun, Allah sizi de bizi de mahcup etmesin",
    "2 olsun, bizi bekletme artık", "2 olsun, bekletme artık hemen başlayın", "Tamam 2 olsun, bekletme de hemen başla",
    "2 olsun, bekletme de hemen başla", "2 olsun, bizi uzun bekletme", "2 olsun, bekletme sakın", "2 olsun, bekletme yeter",
    "2 olsun, bekletme hadi", "2 olsun, bekletme ne olur", "2 olsun, montaj saati müşteriye sorarız",
    "2 olsun, montaj ücreti müşteriye sorarız", "2 olsun, nakliye ücreti müşteriye sorarız", "2 olsun, montaj fiyatı müşteriye sorarız",
    "2 olsun, renk kodu müşteriye sorarız", "2 olsun, teslim saati müşteriye sorarız", "2 olsun, kurulum ücreti müşteriye sorarız",
    "2 olsun, elektrik tesisatı müşteriye sorarız", "2 olsun, kapı rengi ve montaj saati müşteriye sorarız",
    "2 olsun, montaj ücreti ustaya sorarız", "2 olsun, kapı rengini akşamüstü müşteriye sorarız",
    "2 olsun hocam, montaj ücreti müşteriye sorarız", "Abi 2 olsun, montaj saati müşteriye sorarız",
    "PA-06-K olsun, montaj saati müşteriye sorarız", "2 olsun. Montaj ücreti müşteriye sorarız",
    "2 olsun, çatıyı beğendik montajla birlikte nakliyeyi sonra konuşuruz",
    "2 olsun, çatıyı beğendik ödemeyle birlikte montajı sonra konuşuruz",
    "2 olsun, çatıyı beğendik ödemeyle beraber montaj tarihini sonra konuşuruz",
    "2 olsun, çatıyı beğendik montaj ile birlikte nakliyeyi yarın konuşuruz",
    "2 olsun, çatıyı beğendik kapıyla beraber pencereleri sonra konuşuruz",
    "2 olsun, çatıyı beğendik müşteri kendisiyle gurur duydu montajı sonra konuşuruz",
    "2 olsun hocam, kırmayı çok beğendik montajla birlikte nakliyeyi sonra konuşuruz",
    "Selamün aleyküm hocam, 2 olsun. Montaj ücreti müşteriye sorarız", "Merhaba abi 2 olsun, nakliye ücreti müşteriye sorarız yarın",
    "Hocam 2 olsun, montaj saati müşteriye soracaz", "2 olsun, eline sağlık, Allah sizi de bizi de utandırmasın",
    "2 olsun, montaj ücreti ve nakliye ücreti müşteriye sorarız", "2 olsun, montaj ve nakliye ücreti müşteriye sorarız",
    "2 olsun, nakliye fiyatı müşteriye sorarız", "2 olsun, vinç ücreti müşteriye sorarız", "2 olsun, kargo ücreti müşteriye sorarız",
    "2 olsun, montaj saati ustaya sorarız", "2 olsun, montaj saati ekibe sorarız", "2 olsun, kapı rengi akşamüstü müşteriye sorarız",
    "2 olsun, kapı rengini öğleüstü müşteriye sorarız", "2 olsun, bizi bekletme hiç", "2 olsun, müşteriyi bekletme artık",
    "2 olsun, sorun değil", "2 olsun, fiyat farkı sorun değil", "2 olsun, fiyat farkı önemli değil",
    "2 olsun, Allah utandırmasın sorun değil", "2 olsun, Allah razı olsun hiç önemli değil", "2 olsun, bekletme bu sefer",
    "2 olsun, işçilik ücreti müşteriye sorarız", "2 olsun, kapı adedi müşteriye sorarız", "2 olsun, pencere adedi müşteriye sorarız",
    "2 olsun, kapı kilidi müşteriye sorarız", "2 olsun, banyo seti müşteriye sorarız", "2 olsun, hiç sorun değil",
    "2 olsun, fark sorun değil", "2 olsun, problem değil", "2 olsun, montaj ücretini müşteriye sorarız", "2 olsun, bekletme hemen olsun",
    "2 olsun, müşteri kendisiyle gurur duydu montajı sonra konuşuruz", "2 olsun, abi Allah utandırmasın",
    "2 olsun, inşallah Allah utandırmasın", "2 olsun, ama Allah utandırmasın", "2 olsun, Rabbim utandırmasın",
    "2 olsun, Allahım utandırmasın", "Abi Allah utandırmasın, 2 olsun"])
def test_hakem43_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 43 (G1–G4, önceden var): "montaj ücreti müşteriye sorarız", "montaj saati ustaya sorarız", "kapı rengini akşamüstü
    müşteriye sorarız", "Allah sizi de bizi de mahcup etmesin", "abi Allah utandırmasın", "Rabbim utandırmasın", "sorun değil", "fiyat farkı önemli değil", "bizi bekletme artık",
    "bekletme de hemen başla", "çatıyı beğendik montajla birlikte nakliyeyi sonra konuşuruz" açık seçimi soruya çevirmez: r02
    PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, bekletme yeter", "1 olsun, bekletme hadi", "1 olsun, bekletme ne olur", "1 olsun, sorun değil"])
def test_hakem43_olumlu_soz_onay(tmp_path, metin):
    """Tur 43: evin çatısının açık sözü ("1 olsun, sorun değil", "1 olsun, bekletme yeter") onaydır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 44: tahmin ya da dilek sözlü değerlendirme ("sorun değil inşallah / gibi", "uygun gibi", "tamam inşallah"), çatıyı
# anan "sorun / önemli değil" ("PA-06-K önemli değil", "PA-06-K olmasa da sorun değil") ve çatıyı geri bağlayan "birlikte / kendisini"
# ("montajla birlikte onu sonra konuşuruz", "kendisini de rengini de sonra konuşuruz") kararsızdır; sahibi başka iş olan boya, ücret
# ve işçilik ("duvar boyasını", "usta ücretini", "işçiliği müşteriye sorarız") değil
@pytest.mark.parametrize("metin", [
    "2 olsun, kırma önemli değil", "PA-06-K önemli değil", "PA-06-K olmasa da sorun değil", "PA-06-K benim için önemli değil",
    "PA-06-K bizim için önemli değil", "PA-06-K pek önemli değil", "PA-06-K çok önemli değil", "PA-06-K o kadar önemli değil",
    "PA-06-K hiç önemli değil", "PA-06-C önemli değil", "Bizim için PA-06-K önemli değil", "Abi PA-06-K önemli değil",
    "PA-06-K önemli değil abi", "PA06K önemli değil", "1 olsun, sorun değil gibi", "1 olsun, sorun değil inşallah",
    "1 olsun, inşallah sorun değil", "1 olsun, sorun değil gibi görünüyor", "1 olsun, sorun değil gibi görünüyor abi",
    "1 olsun, müşteri için sorun değil gibi", "1 olsun, müşteri için sorun değil inşallah",
    "1 olsun, müşteri için de sorun değil inşallah", "1 olsun hocam, sorun değil gibi", "Selam 1 olsun. Sorun değil inşallah",
    "1 olsun abi, inşallah sorun değil", "1 numara olsun, sorun değil gibi", "Birinci olsun, sorun değil inşallah",
    "1 olsun, sorun değil inşallah abi", "1 olsun, sorun değil insallah", "1 olsun, sorun degil inşallah",
    "Merhaba 1 olsun, sorun değil gibi", "1 olsun. Sorun değil gibi", "1 olsun, sorun değil gibi abi",
    "Evin kendi çatısı olsun, sorun değil gibi", "PA-06 olsun, sorun değil inşallah", "2 olsun, sorun değil gibi",
    "2 olsun, sorun değil inşallah", "2 olsun, sorun değil herhalde", "2 olsun, fiyat farkı sorun değil gibi",
    "2 olsun, fiyat farkı sorun değil inşallah", "2 numara olsun, sorun değil gibi", "PA-06-K olsun, sorun değil gibi",
    "PA-06-K olsun, sorun değil inşallah", "2 olsun, müşteri için problem değil inşallah", "3 olsun, sorun değil inşallah",
    "1 olsun, uygun gibi", "1 olsun, güzel gibi", "1 olsun, iyi gibi", "1 olsun, sorun yok gibi", "1 olsun, sorun yok inşallah",
    "1 olsun, uygun inşallah", "1 olsun, uygundur inşallah", "1 olsun, tamamdır inşallah", "1 olsun, tamam inşallah",
    "2 olsun, uygun gibi", "2 olsun, sorun yok inşallah", "2 olsun, güzel gibi",
    "2 olsun, çatıyı beğendik ama montajla birlikte onu da sonra konuşuruz",
    "2 olsun, çatıyı beğendik montajla birlikte onu sonra konuşuruz", "2 olsun, çatıyı beğendik rengiyle birlikte bunu sonra konuşuruz",
    "2 olsun, çatıyı beğendik montajla beraber hepsini sonra konuşuruz",
    "2 olsun, çatıyı beğendik rengiyle beraber kendisini sonra konuşuruz",
    "2 olsun, çatıyı beğendik rengiyle birlikte tipini sonra konuşuruz",
    "2 olsun, çatıyı beğendik rengiyle birlikte şeklini sonra konuşuruz",
    "2 olsun, çatıyı beğendik ama rengiyle birlikte şeklini de sonra konuşuruz",
    "2 olsun, kırmayı beğendik rengiyle birlikte onu sonra netleştiririz",
    "2 olsun, çatıyı beğendik kendisini de rengini de sonra konuşuruz",
    "2 olsun, kırmayı beğendik ama kendisini de rengini de sonra konuşuruz",
    "2 olsun, çatıyı beğendik hem kendisini hem rengini sonra konuşuruz", "2 olsun, çatıyı beğendik kendisiyle rengini sonra konuşuruz",
    "2 olsun, çatıyı beğendik rengiyle kendisini sonra konuşuruz", "2 olsun, çatıyı beğendik kendini ve rengini sonra konuşuruz",
    "2 olsun, çatıyı beğendik kendisini ve rengini sonra konuşuruz",
    "2 olsun, çatıyı beğendik kendisiyle birlikte rengini sonra konuşuruz", "2 olsun, rengiyle birlikte sonra konuşuruz",
    "2 olsun, montajla birlikte onu sonra konuşuruz", "2 olsun, çatıyı beğendik, montajla beraber hepsini sonra konuşuruz",
    "1 olsun. Sorun değil inşallah.", "1 olsun. Sorun değil gibi.", "1 olsun hocam. Sorun değil gibi.", "1 olsun, sorun değil inşallah 👍",
    "2 olsun. Sorun değil inşallah.", "2 olsun. PA-06-K olmasa da sorun değil", "PA-06-K olmasa da olur", "PA-06-K olmasa da önemli değil",
    "PA-06-K olmasa bile sorun değil", "Çatı PA-06-K olmasa da sorun değil", "Abi PA-06-K olmasa da sorun değil",
    "2 olsun. Çatıyı beğendik ama kendisini de rengini de sonra konuşuruz",
    "1 olsun, sorun değil inşallah, yatak odası 2 penceresi 120x180 olsun",
    "1 olsun, sorun değil gibi, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, sorun değil inşallah, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, sorun değil gibi, yatak odası 2 penceresi 120x180 olsun", "PA-06-K önemli değil, yatak odası 2 penceresi 120x180 olsun",
    "PA-06-K olmasa da sorun değil, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, çatıyı beğendik kendisini de rengini de sonra konuşuruz, yatak odası 2 penceresi 120x180 olsun",
    "Yatak odası 2 penceresi 120x180 olsun, PA-06-K önemli değil", "2 olsun, sorun değilmi", "2 olsun, müşteri de beğenir inşallah",
    "2 olsun, inşallah müşteri itiraz etmez", "2 olsun, çatı boyasını müşteriye sorarız"])
def test_hakem44_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 44 (Y1, Y2, O1, O3): "1 olsun, sorun değil inşallah", "PA-06-K önemli değil", "2 olsun, sorun değil gibi", "çatıyı
    beğendik montajla birlikte onu sonra konuşuruz" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, işçiliği ustaya sorarız", "2 olsun, işçiliği müşteriye sorarız", "2 olsun, duvar boyasını müşteriye sorarız",
    "2 olsun, duvar boyasını ustaya sorarız", "2 olsun, duvar boyası müşteriye sorarız", "2 olsun, iç duvar boyasını müşteriye sorarız",
    "2 olsun, duvarların boyasını müşteriye sorarız", "2 olsun, dış cephe boyasını müşteriye sorarız",
    "2 olsun, iç cephe boyasını müşteriye sorarız", "2 olsun, cephe boyasını müşteriye sorarız",
    "2 olsun, ahşap boyasını müşteriye sorarız", "2 olsun, boya işçiliğini müşteriye sorarız", "2 olsun, boyacıyı ustaya sorarız",
    "2 olsun, boyacıyı müşteriye sorarız", "2 olsun, işçileri ustaya sorarız", "2 olsun, işçi ücretini ustaya sorarız",
    "2 olsun, işçilerin ücretini müşteriye sorarız", "2 olsun, işçilerin ücretini ustaya sorarız",
    "2 olsun, usta ücretini müşteriye sorarız", "2 olsun, ustanın ücretini müşteriye sorarız",
    "2 olsun, ekibin ücretini müşteriye sorarız", "2 olsun, proje ücretini müşteriye sorarız", "2 olsun, çizim ücretini müşteriye sorarız",
    "2 olsun hocam, usta ücretini müşteriye sorarız", "2 olsun, ustanın ücretini sonra müşteriye sorarız",
    "2 olsun. Boya işçiliğini müşteriye sorarız", "Selam, 2 olsun. Dış cephe boyasını müşteriye soracaz",
    "2 olsun, duvar boyasını yarın müşteriye sorarız", "PA-06-K olsun, usta ücretini müşteriye sorarız",
    "2 olsun abi. Duvar boyasını müşteriye soracaz", "2 olsun hocam. Usta ücretini müşteriye sorarız",
    "2 olsun. İşçilerin ücretini ustaya sorarız", "2 olsun, duvar boyasını müşteriye sorarız, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, usta ücretini müşteriye sorarız, yatak odası 2 penceresi 120x180 olsun", "2 olsun, fiyat sorun değil",
    "2 olsun, fiyat farkı hiç önemli değil", "2 olsun, inşallah çatı güzel olur", "2 olsun, kapı boyasını müşteriye sorarız",
    "2 olsun, işçilik ücretini ustaya sorarız", "2 olsun, çatıyı beğendik ödemeyle birlikte kaporayı sonra konuşuruz"])
def test_hakem44_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 44 (O2, önceden var): "duvar boyasını müşteriye sorarız", "usta ücretini müşteriye sorarız", "işçiliği ustaya sorarız",
    "fiyat sorun değil", "inşallah çatı güzel olur" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, hayırlı olsun inşallah"])
def test_hakem44_olumlu_soz_onay(tmp_path, metin):
    """Tur 44: evin çatısının açık sözü ("1 olsun, sorun değil", "hayırlı olsun inşallah") onaydır: r01 onaylanır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 45: "gibi"li değerlendirme ("daha iyi / süper / en iyisi bu gibi", "güzel olmuş gibi") ve "olur herhalde" kararsızdır;
# başka evin kodu ("PA-08-C olsun") bu evin çatısını seçmez. Dilek ("inşallah güzel olacak", "güzel olsun inşallah"), çatı dışının
# "sorun değil"i ("5 bin fark sorun değil"), nesnesi belli iş ("nakliyeyi montajla birlikte sonra konuşuruz") ve çatı dışının "olmasa"sı
# ("vinç olmasa daha iyi") açık seçimdir
@pytest.mark.parametrize("metin", [
    "1 olsun, daha iyi gibi, yatak odası 2 penceresi 120x180 olsun", "2 olsun, daha iyi gibi, yatak odası 2 penceresi 120x180 olsun",
    "1 olsun, süper gibi, yatak odası 2 penceresi 120x180 olsun", "1 olsun, en iyisi bu gibi", "1 olsun, bu daha uygun gibi",
    "1 olsun, daha iyi gibi", "1 olsun, güzel olmuş gibi", "2 olsun, inşallah sıkıntı çıkmaz", "2 olsun, sıkıntı çıkmaz herhalde",
    "2 olsun, problem çıkmaz inşallah", "2 olsun, uygun olur herhalde", "2 olsun, iyi olur herhalde", "2 olsun, iyi olur sanırım",
    "2 olsun, müşteri beğenecektir inşallah", "2 olsun, sorun çıkmaz herhalde", "2 olsun, sanırım doğru seçim",
    "2 olsun, doğru seçim gibi", "2 olsun, en iyisi bu gibi", "2 olsun, en uygunu bu herhalde", "2 olsun, bu daha uygun gibi",
    "2 olsun, daha iyi gibi", "2 olsun, daha mantıklı gibi", "2 olsun, mantıklı gibi", "2 olsun, sanki daha güzel",
    "2 olsun, güzel olmuş gibi", "1 olsun, daha güzel gibi", "1 olsun, bu daha güzel gibi", "1 olsun, en güzeli bu gibi",
    "1 olsun, hoş gibi", "1 olsun, süper gibi", "1 olsun, harika gibi", "Hocam 1 olsun, daha iyi gibi", "1 olsun. Daha iyi gibi",
    "1 olsun. En iyisi bu gibi", "Merhaba, 1 olsun. Güzel olmuş gibi", "1 olsun abi, daha güzel gibi", "1 numara olsun, daha iyi gibi",
    "Evin kendi çatısı olsun, daha iyi gibi", "PA-06 olsun, daha iyi gibi", "Birinci olsun, en iyisi bu gibi",
    "2 olsun, sıkıntı çıkmaz inşallah", "1 olsun, 3 sorun değil", "2 olsun, beşik hiç önemli değil", "kırma olmasa beşik olsun",
    "2 olsun, olmasa da olur", "2 olsun, kendisini de rengini de sonra konuşuruz", "PA-08-C olsun", "PA-08-K olsun", "PA-03-C olsun",
    "PA-08-C", "PA-08-K'yı istiyoruz", "pa08-c olsun", "PA-08 C olsun", "bizim için PA-06-K önemli değil",
    "2 olsun, çatı tipi önemli değil", "Merhaba PA-06-K olmasa da olur"])
def test_hakem45_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 45 (Y1, önceden var; koordinatörün canlı gözlemi): "1 olsun, daha iyi gibi", "1 olsun. En iyisi bu gibi", "2 olsun, iyi olur
    herhalde", "PA-08-C olsun" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, 5 bin fark sorun değil, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, çatının farkı önemli değil, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, vinç olmasa daha iyi, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, nakliyeyi montajla birlikte sonra konuşuruz, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, ustayla birlikte yarın araziye bakarız, yatak odası 2 penceresi 120x180 olsun",
    "Yatak odası 2 penceresi 120x180 olsun, 2 olsun, 5 bin fark sorun değil", "2 olsun, vinç olmasa daha iyi",
    "2 olsun, montajda vinç olmasa daha iyi olur", "2 olsun, yağmur olmasa montaja hemen başlarız",
    "2 olsun, bayram olmasa bu hafta başlardık", "2 olsun, mutfakta pencere olmasa da olur", "2 olsun, kombi olmasa da olur",
    "2 olsun, banyoda cam olmasa iyi olur", "2 olsun, kar olmasaydı geçen hafta kurulurdu", "2 olsun, 1 hafta gecikme sorun değil",
    "2 olsun, 2 gün gecikme sorun değil", "2 olsun, 10 gün sonra olması sorun değil", "2 olsun, 3 gün geç gelmesi önemli değil",
    "2 olsun, 1-2 gün gecikmesi problem değil", "2 olsun, 5 bin fark sorun değil", "2 olsun, 5000 TL fark önemli değil",
    "2 olsun, 20 bin fark hiç sorun değil", "2 olsun, 500 lira fark önemli değil", "2 olsun, aradaki 5 bin lira sorun değil",
    "2 olsun, %10 fark sorun değil", "2 olsun, 2. kat önemli değil", "2 olsun, 3 cm fark önemli değil",
    "2 olsun, 1 hafta geç olması sıkıntı değil", "2 olsun, çatı rengi önemli değil", "2 olsun, çatının rengi hiç önemli değil",
    "2 olsun, çatı kaplaması sorun değil", "2 olsun, çatının fiyat farkı sorun değil", "2 olsun, çatı farkı sorun değil",
    "2 olsun, çatı için fiyat farkı önemli değil", "PA-06-K fiyat önemli değil", "PA-06-K'nın fiyat farkı sorun değil",
    "2 olsun, kırmanın fiyatı önemli değil", "2 olsun, kırma pahalı ama sorun değil", "2 olsun, PA-06-K'nın fiyatı sorun değil",
    "2 olsun, nakliyeyi de montajla birlikte yarın konuşuruz", "2 olsun, nakliyeyi montajla birlikte sonra konuşuruz",
    "2 olsun, ödemeyi kaporayla birlikte sonra konuşuruz", "2 olsun, teslimi montajla birlikte sonra konuşuruz",
    "2 olsun, kapı rengini montajla birlikte sonra konuşuruz", "2 olsun, vinci nakliyeyle birlikte sonra konuşuruz",
    "2 olsun, montaj tarihini nakliyeyle birlikte sonra konuşuruz", "2 olsun, nakliye ücretini montajla beraber yarın konuşuruz",
    "2 olsun, kapıyı pencereyle birlikte sonra konuşuruz", "2 olsun, ödeme planını montajla birlikte sonra netleştiririz",
    "2 olsun, sözleşmeyi kaporayla birlikte yarın konuşuruz", "2 olsun, Ali bey kendisiyle nakliyeyi sonra konuşuruz",
    "2 olsun, ekip montajla birlikte yarın bakar", "2 olsun, ustayla birlikte yarın bakarız zemine",
    "2 olsun, ustayla birlikte yarın yere bakarız", "2 olsun, ustayla birlikte sonra araziye bakarız",
    "2 olsun, ustayla birlikte yarın temeli konuşuruz", "Selam 2 olsun, 5 bin fark sorun değil", "2 olsun hocam. 5 bin fark sorun değil",
    "Abi 2 olsun, aradaki fark 5 bin sorun değil", "2 olsun abi, 10 bin fark önemli değil müşteri öder",
    "2 numara olsun, 5 bin fark sorun değil", "İkinci olsun, 3 bin fark sorun değil", "PA-06-K olsun, 5 bin fark sorun değil",
    "2 olsun, nakliyeyi montajla birlikte yarın konuşuruz hocam", "Merhaba 2 olsun. Nakliyeyi montajla birlikte sonra konuşuruz",
    "2 olsun abi, ödemeyi kaporayla beraber yarın konuşuruz", "2 olsun, teslim tarihini montajla birlikte sonra netleştiririz",
    "2 olsun, zemini ustayla birlikte yarın konuşuruz", "2 olsun, temeli ustayla birlikte sonra konuşuruz",
    "2 olsun, vinç olmasa iyi olur yol dar", "2 olsun, mutfak penceresi olmasa da olur", "2 olsun, kombi yeri olmasa da olur",
    "2 olsun, kırmanın 5 bin farkı sorun değil", "2 olsun, kırmanın farkı sorun değil", "2 olsun, çatının farkı önemli değil",
    "2 olsun, çatı farkını müşteri öder sorun değil", "2 olsun, güzel olsun inşallah", "2 olsun, inşallah güzel olsun",
    "2 olsun, iyi olsun inşallah", "2 olsun, inşallah güzel olacak", "2 olsun, güzel olacak inşallah",
    "2 olsun, çok güzel olacak inşallah", "2 olsun, kırma çok güzel olacak inşallah", "2 olsun, müşteri için iyi olsun inşallah",
    "2 olsun, umarım güzel olacak", "2 olsun, tamam olsun inşallah", "2 olsun, iyi olacak inşallah",
    "Kırma güzel olacak inşallah, 2 olsun", "2 olsun, inşallah müşteri için güzel olacak", "2 olsun abi, güzel olsun inşallah",
    "2 olsun. İnşallah güzel olacak", "2 olsun, kırma gibi güzel bir çatı yok", "2 olsun, 5 bin fark önemli değil",
    "2 olsun, 5 bin fark dert değil", "2 olsun, 5 bin fark mesele değil", "2 olsun, ustayla birlikte ekibi sonra konuşuruz",
    "2 olsun, ustayla birlikte vinci sonra konuşuruz", "2 olsun, ustayla birlikte temeli sonra konuşuruz",
    "2 olsun, montajla birlikte elektriği sonra konuşuruz", "2 olsun, montajla birlikte tesisatı sonra konuşuruz",
    "Abi 2 olsun, inşallah güzel olacak", "Selamlar, 2 olsun. İnşallah güzel olacak", "2 olsun, güzel olsun inşallah 🙏",
    "2 olsun. Hayırlı olsun, güzel olsun inşallah", "2 olsun, müşteri için güzel olacak inşallah", "2 numara olsun, inşallah güzel olacak",
    "PA-06-K olsun, inşallah güzel olacak", "Kırma olsun dedik, 2 olsun, inşallah güzel olacak", "2 olsun hocam, 5 bin fark sorun değil",
    "2 olsun abi. Aradaki 5 bin sorun değil", "Kırmayı seçtik, 2 olsun, 5 bin fark sorun değil", "2 olsun, 7.500 TL fark sorun değil",
    "2 olsun, 7500 fark önemli değil", "2 olsun, kırmanın fiyat farkı sorun değil müşteri öder",
    "2 olsun, kırmanın farkı müşteri için sorun değil", "2 olsun, çatı farkı müşteri için önemli değil",
    "2 olsun, 2-3 gün gecikme önemli değil", "2 olsun, 2 hafta sonra teslim sorun değil",
    "2 olsun abi, nakliyeyi montajla beraber sonra konuşuruz", "2 olsun. Ödemeyi montajla birlikte yarın konuşuruz",
    "Selam 2 olsun, teslim tarihini nakliyeyle birlikte sonra konuşuruz", "2 olsun hocam, elektriği tesisatla birlikte sonra konuşuruz",
    "2 olsun, kapı rengini pencere rengiyle birlikte sonra konuşuruz", "2 olsun, ustayla birlikte yarın arsaya bakarız",
    "2 olsun, ustayla beraber yarın yere bakacağız", "2 olsun, ustayla birlikte yarın araziye bakarız", "2 olsun, inşallah güzel olur",
    "2 olsun, hayırlı olsun inşallah", "abi vinç olmasa daha iyi, 2 olsun"])
def test_hakem45_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 45 (O1–O4): "2 olsun, inşallah güzel olacak", "2 olsun, 5 bin fark sorun değil", "2 olsun, nakliyeyi montajla birlikte sonra
    konuşuruz", "2 olsun, vinç olmasa daha iyi" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "1 olsun, güzel olsun inşallah", "1 olsun, inşallah güzel olacak", "1 olsun, iyi olsun inşallah", "1 olsun, inşallah iyi olacak",
    "Evin kendi çatısı olsun, inşallah güzel olacak", "1 olsun abi, güzel olsun inşallah",
    "1 olsun, müşteri onayladı, inşallah güzel olacak", "Tamam, 1 olsun inşallah"])
def test_hakem45_olumlu_soz_onay(tmp_path, metin):
    """Tur 45 (O1): evin çatısının dilekli sözü ("1 olsun, güzel olsun inşallah", "1 olsun, inşallah güzel olacak") onaydır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 46: seçim cümlesinin sözüyle ya da kodla gelen tahminli değerlendirme ("1 olsun, plan güzel gibi", "PA-06 olsun
# daha iyi gibi"), öteki çatıyı da kabul eden sıra sözü ("ikincisi de olur"), ünlü harfli etiket ("PA-06-A olsun"), kişinin rızası
# ("inşallah müşteri tamam olur"), çatıyı anan "o kadar / bizim için önemli değil", çatıya dönen erteleme ("rengiyle birlikte sonra
# telefonda konuşuruz") ve koşullu "olmasa" ("eğer olmasa 1") kayıt almaz. Başka işin ertelemesi ("montajla birlikte parkeyi") ve
# iyelikli öznenin "sorun değil"i ("kırmanın maliyeti") açık seçimdir
@pytest.mark.parametrize("metin", [
    "2 olsun, güzel olur mu inşallah", "2 olsun, inşallah güzel olur mu", "2 olsun, inşallah güzel olur mu acaba",
    "2 olsun, inşallah güzel olur bakalım ne olacak", "PA06K olsun daha iyi gibi", "2 olsun, eskizdeki daha güzel gibi",
    "2 olsun, ikincisi daha iyi gibi", "2 olsun, ikinci daha güzel gibi", "2 olsun, çatı bizim için önemli değil",
    "2 olsun, kırma bizim için önemli değil", "2 olsun, kırma o kadar önemli değil", "2 olsun, çatı o kadar önemli değil",
    "2 olsun, çatı aslında önemli değil", "2 olsun, çatı şu an önemli değil", "2 olsun, çatı tipi bizim için önemli değil",
    "2 olsun, çatı müşteri için önemli değil", "2 olsun, kırma müşteri için önemli değil", "2 olsun, çatı bizim için çok önemli değil",
    "2 olsun, çatı sizin için önemli değil", "2 olsun, model önemli değil", "2 olsun, seçim önemli değil",
    "2 olsun, diğeri de sorun değil", "2 olsun, rengiyle birlikte sonra konuşuruz inşallah",
    "2 olsun, rengiyle birlikte sonra konuşuruz teşekkürler", "2 olsun, rengiyle birlikte yarın telefonda konuşuruz",
    "2 olsun, rengiyle birlikte sonra yüz yüze konuşuruz", "2 olsun, rengiyle birlikte sonra ofiste konuşuruz",
    "2 olsun, rengiyle birlikte sonra müşteriyle konuşuruz", "2 olsun, montajla birlikte onu sonra müşteriyle konuşuruz",
    "2 olsun, montajla birlikte onu yarın ofiste konuşuruz", "2 olsun, rengiyle birlikte pazartesi konuşuruz",
    "2 olsun, rengiyle birlikte sonra konuşuruz kolay gelsin", "2 olsun, rengiyle birlikte sonra konuşmak üzere",
    "2 olsun, montajla birlikte onu sonra konuşuruz inşallah", "2 olsun, montajla birlikte onu sonra kesinleştiririz",
    "2 olsun, rengiyle birlikte sonra halledelim", "2 olsun, rengiyle birlikte sonra hallederiz",
    "2 olsun, rengiyle birlikte sonra kesinleştiririz", "2 olsun, şayet olmasa 1", "PA-06-A olsun", "PA-06-E olsun",
    "2 olsun, PA-08-C gibi", "PA-08-C ile PA-06-C arasında kaldık", "1 olsun, birinci daha iyi gibi", "1 olsun, ilki daha iyi gibi",
    "1 olsun, ilk çatı daha iyi gibi", "1 olsun, birinci çatı daha iyi gibi", "1 olsun, ilk seçenek daha iyi gibi",
    "1 olsun, birinci seçenek daha uygun gibi", "1 olsun, bu model daha iyi gibi", "1 olsun, bu tercih daha iyi gibi",
    "1 olsun, yani daha iyi gibi", "1 olsun, yani en iyisi bu gibi", "1 olsun, çizim güzel gibi", "1 olsun, çizimi daha güzel gibi",
    "1 olsun, görseli daha güzel gibi", "1 olsun, plan güzel gibi", "1 olsun, plan daha iyi gibi", "1 olsun, teklif uygun gibi",
    "1 olsun, katalogdaki daha iyi gibi", "1 olsun, şimdi daha iyi gibi", "1 olsun, tabi daha iyi gibi", "1 olsun, evet daha iyi gibi",
    "1 olsun, bence daha iyi gibi", "1 olsun, bence de daha iyi gibi", "1 olsun, bizce daha uygun gibi",
    "1 olsun, birinci daha iyi inşallah", "1 olsun, ilk çatı daha iyi inşallah", "1 olsun, plan güzel inşallah",
    "1 olsun, çizim uygun inşallah", "1 olsun, birinci sorun yok gibi", "1 olsun, plan sorun yok gibi", "1 olsun, birinci uygun gibi",
    "1 olsun, ilki güzel gibi", "1 olsun, modeli daha iyi gibi", "Birinci olsun, ilki daha iyi gibi",
    "Evin kendi çatısı olsun, ilki daha iyi gibi", "1 olsun. Birinci daha iyi gibi", "1 olsun. Plan güzel gibi",
    "Merhaba 1 olsun. Çizim güzel gibi", "PA06 olsun daha iyi gibi", "PA-06 olsun daha iyi gibi", "pa06 olsun süper gibi",
    "PA-06 olsun sorun yok gibi", "PA-06 olsun uygun gibi", "PA-06'yı seçtik daha iyi gibi", "2 olsun, ikinci çatı daha iyi gibi",
    "2 olsun, plan güzel gibi", "2 olsun, çizim güzel gibi", "2 olsun, yani daha iyi gibi", "PA-06-K olsun daha iyi gibi",
    "PA-06-K olsun süper gibi", "PA06K olsun uygun gibi", "C8801 olsun daha iyi gibi", "2 olsun, kırma bizim için o kadar önemli değil",
    "2 olsun, kırma benim için önemli değil", "2 olsun, kırma zaten önemli değil", "2 olsun, kırma artık önemli değil",
    "2 olsun, kırma gerçekten önemli değil", "2 olsun, kırma şimdilik önemli değil", "2 olsun, kırma açıkçası önemli değil",
    "2 olsun, kırma bence önemli değil", "2 olsun, kırma fazla önemli değil", "2 olsun, kırma öyle önemli değil",
    "2 olsun, çatı bizim için sorun değil", "2 olsun, çatı tipi o kadar önemli değil", "2 olsun, çatı şekli bizim için önemli değil",
    "2 olsun, çatı müşterimiz için önemli değil", "2 olsun, çatının şekli bizim için önemli değil",
    "PA-06-K olsun, kırma o kadar önemli değil", "PA-06-K olsun, çatı bizim için önemli değil",
    "Hocam 2 olsun, kırma o kadar önemli değil", "2 olsun. Kırma o kadar önemli değil", "2 olsun. Çatı bizim için önemli değil",
    "Selam, 2 olsun. Kırma bizim için çok önemli değil", "2 numara olsun, çatı müşteri için önemli değil",
    "İkinci olsun, çatı bizim için önemli değil", "2 olsun, kırma bizim için önemli değil, fiyat önemli",
    "2 olsun, kırma o kadar önemli değil, yatak odası 2 penceresi 120x180 olsun", "1 olsun, ikincisi de sorun değil",
    "2 olsun, öteki de sorun değil", "2 olsun, ikincisi de sorun değil", "1 olsun, ikincisi de güzel olacak inşallah",
    "2 olsun, öbürü de güzel olur inşallah", "1 olsun, ikincisi de olur", "1 olsun, ikincisi de güzel", "1 olsun, ikincisi de uygun",
    "1 olsun, ikincisi de olabilir", "1 olsun, sonuncusu da olur", "1 olsun, üçüncüsü de sorun değil", "2 olsun, stok olmasa 1",
    "2 olsun, kırma mümkün olmasa 1", "2 olsun, eğer olmasa 1", "2 olsun, belki olmasa 1",
    "2 olsun, rengiyle birlikte sonra bakarız inşallah", "2 olsun, rengiyle birlikte sonra arayıp konuşuruz",
    "2 olsun, rengiyle birlikte yarın sabah konuşuruz", "2 olsun, rengiyle birlikte yarın öğlen konuşuruz",
    "2 olsun, rengiyle birlikte sonra yine konuşuruz", "2 olsun, rengiyle birlikte sonra şirkette konuşuruz",
    "2 olsun, rengiyle birlikte haftaya bakarız inşallah", "2 olsun, rengiyle birlikte sonra bir ara konuşuruz",
    "2 olsun, rengiyle birlikte sonra müşteriyle birlikte bakarız", "2 olsun, montajla beraber hepsini sonra konuşuruz inşallah",
    "2 olsun, montajla birlikte bunu da yarın netleştiririz inşallah", "2 olsun, kendisiyle rengini sonra konuşuruz inşallah",
    "2 olsun, rengini ve kendisini sonra konuşuruz inşallah", "2 olsun, kendisini de rengini de sonra telefonda konuşuruz",
    "Hocam 2 olsun, rengiyle birlikte sonra konuşuruz inşallah", "Selam, 2 olsun. Rengiyle birlikte sonra telefonda konuşuruz",
    "2 numara olsun, montajla birlikte onu sonra müşteriyle konuşuruz", "PA-06-K olsun, rengiyle birlikte sonra konuşuruz inşallah",
    "PA-06-A'yı istiyoruz", "PA-06 A olsun", "pa 06 a olsun", "PA-06-C ile PA-08-C arasında kaldık", "PA-06-C ya da PA-08-C olsun",
    "PA-06-K ile PA-08-K arasında kaldık", "PA-06-K olsun, belki olmasa 1", "PA-06-K veya PA-08-C olsun", "PA-08-C olmazsa PA-06-C olsun",
    "PA-06-C olsun, olmazsa PA-08-C", "2 olsun, birincisi de olur", "2 olsun, üçüncüsü de olur", "PA-06 olsun, ikincisi de olur",
    "Evin kendi çatısı olsun, ikincisi de olur", "1 olsun, ikincisi de güzel olmuş", "1 olsun, inşallah müşteri tamam olur",
    "1 olsun, inşallah müşteri de tamam olur", "1 olsun, inşallah müşteri kabul olur", "1 olsun, inşallah müşteri için de uygun olur",
    "2 olsun, inşallah müşteri tamam olur", "1 olsun, plan güzel gibi, yatak odası 2 penceresi 120x180 olsun",
    "1 olsun, ikincisi gibi güzel", "1 olsun, ikincisi de olur, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, beklemek bizim için sorun değil",
    "2 olsun, rengiyle birlikte sonra konuşuruz inşallah, yatak odası 2 penceresi 120x180 olsun",
    "2 olsun, ustayla birlikte sonra konuşuruz", "2 olsun, eğer olmasa 1, yatak odası 2 penceresi 120x180 olsun",
    "1 olsun, kapı rengi güzel gibi", "2 olsun, kırma için bekleme sorun değil", "2 olsun, kırma için 1 hafta beklemek sorun değil",
    "2 olsun, rengiyle birlikte pazartesi günü konuşuruz", "2 olsun, rengiyle birlikte cuma konuşuruz", "PA-06 o olsun",
    "2 olsun, kırmanın kendisi önemli değil", "2 olsun, montajla birlikte hepsini sonra müşteriyle konuşuruz",
    "1 olsun, kırma bizim için önemli değil", "2 olsun, montajla birlikte onu pazartesi günü konuşuruz"])
def test_hakem46_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 46 (Y1–Y4, önceden var; G1–G3): "1 olsun, plan güzel gibi", "1 olsun, ikincisi de olur", "PA-06-A olsun", "2 olsun, kırma
    o kadar önemli değil", "2 olsun, eğer olmasa 1" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, elektriğini montajla birlikte sonra konuşuruz", "2 olsun, nakliyesini montajla birlikte sonra konuşuruz",
    "2 olsun, montajını nakliyeyle birlikte sonra konuşuruz", "2 olsun, kapısını pencereyle birlikte sonra konuşuruz",
    "2 olsun, ödemesini kaporayla birlikte sonra konuşuruz", "2 olsun, faturasını montajla birlikte sonra konuşuruz",
    "2 olsun, temelini montajla birlikte sonra konuşuruz", "2 olsun, tesisatını elektrikle birlikte sonra konuşuruz",
    "PA-06-K'yı istiyoruz", "PA-06 K olsun", "pa06 k olsun", "2 olsun, çatının fiyatı sorun değil", "2 olsun, kırmanın rengi önemli değil",
    "2 olsun, kırma güzel, gerisi önemli değil", "2 olsun, fiyat bizim için önemli değil", "2 olsun, kapı rengi bizim için önemli değil",
    "2 olsun, nakliye o kadar önemli değil", "PA-06-K olsun, nakliye bizim için önemli değil", "2 olsun, kırmanın maliyeti sorun değil",
    "2 olsun, elektriği tesisatla birlikte sonra konuşuruz", "2 olsun, kapı rengini sonra konuşuruz",
    "2 olsun, montajla birlikte nakliyesini sonra konuşuruz", "2 olsun, yağmur olmasa yarın başlarız",
    "PA-06-K olsun, vinç olmasa da olur", "2 olsun, vinç olmasa 2 gün erken başlarız", "2 olsun, inşallah müşteri için hayırlı olsun",
    "2 olsun, kapı rengi güzel gibi", "2 olsun, kırma için montaj süresi önemli değil",
    "2 olsun, montajla birlikte parkeyi sonra konuşuruz", "2 olsun, montajla birlikte sıvayı sonra konuşuruz",
    "2 olsun, montajla birlikte kapısını sonra konuşuruz", "2 olsun, kırma için fiyat farkı önemli değil",
    "2 olsun, montajla birlikte nakliyeyi pazartesi günü konuşuruz", "2 olsun, teklifi gönderin, inşallah güzel olur"])
def test_hakem46_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 46: "2 olsun, kırmanın maliyeti sorun değil", "2 olsun, montajla birlikte parkeyi sonra konuşuruz", "2 olsun, vinç olmasa 2
    gün erken başlarız" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj



@pytest.mark.parametrize("metin", [
    "PA-06'ya onay veriyoruz", "PA-06'yı istiyoruz", "1 olsun, teklifi gönderin, inşallah güzel olur"])
def test_hakem46_olumlu_soz_onay(tmp_path, metin):
    """Tur 46: evin çatısının açık sözü ("PA-06'yı istiyoruz", "PA-06'ya onay veriyoruz") onaydır."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.gerekce == K.PLAN_ONAYI and k.revizyon == 1, k.mesaj



# İE-42 hakem tur 47: öteki çatıyı da anabilen "o / şu da güzel", çelişen karşılaştırma ("2 olsun, PA-08-C gibi"), çatıya dönen erteleme
# ("rengiyle birlikte akşama / teslimde konuşuruz") ve koşullu "olmasa" kayıt almaz. Çatı için yapılan iş ya da çatının niteliği
# ("kırma için ekstra iş sorun değil", "çatı eğimi önemli değil"), başka işin belirtme ekli nesnesi ("montajla birlikte çiti sonra
# konuşuruz"), "olmasa"dan sonraki başka sayı ("vinç olmasa 2 adam yeter") ve yan sözde anılan kod ("PA-08'deki gibi") açık seçimdir
@pytest.mark.parametrize("metin", [
    "2 olsun, kırma olması önemli değil", "2 olsun, kırma yapılması önemli değil", "2 olsun, rengiyle birlikte pazartesiye konuşuruz",
    "2 olsun, rengiyle birlikte cumaya konuşuruz", "2 olsun, rengiyle birlikte akşama konuşuruz",
    "2 olsun, rengiyle birlikte sonra sahada konuşuruz", "2 olsun, rengiyle birlikte sonra arazide konuşuruz",
    "2 olsun, kendisini de rengini de sonra sahada konuşuruz", "2 olsun, rengiyle birlikte teslimde konuşuruz",
    "2 olsun, rengiyle birlikte montajda konuşuruz", "2 olsun, montajla birlikte onu sonra sahada konuşuruz",
    "2 olsun, montajla birlikte onu sonra arazide konuşuruz", "2 olsun, kırma olup olmaması önemli değil",
    "2 olsun, kırma olması bizim için önemli değil", "2 olsun, kırma için önemli değil", "2 olsun, şekli o kadar önemli değil",
    "2 olsun, ama kırma önemli değil", "2 olsun, kırma pek önemli değil", "2 olsun, rengiyle birlikte sonra telefonda konuşuruz",
    "2 olsun, rengiyle birlikte cuma akşamı konuşuruz", "2 olsun, stokta olmasa 1 olsun", "2 olsun, stok olmasa 1 de olur",
    "2 olsun, stok olmasa kırmaya geçeriz", "2 olsun, stok olmasa beşik olsun", "PA-06-K mı PA-08-K mı", "1 olsun, şu da güzel",
    "1 olsun. Şu da güzel", "1 olsun, şu da sorun değil", "1 olsun, şu da uygun", "Evin kendi çatısı olsun, şu da güzel",
    "2 olsun, o da güzel", "2 olsun, şu da uygun", "1 olsun, o da güzel", "1 olsun, PA-08-K gibi",
    "2 olsun, rengiyle birlikte sonra detaylı konuşuruz", "2 olsun, rengiyle birlikte sonra konuşuruz hayırlı işler",
    "2 olsun, rengiyle birlikte sonra ayrıntılı konuşuruz",
    "2 olsun, kırma işi önemli değil", "2 olsun, çatı meselesi önemli değil", "2 olsun, kırma konusu bizim için önemli değil",
    "2 olsun, çatı kısmı önemli değil", "2 olsun, kırma aslında önemli değil", "2 olsun, kırma için şu an önemli değil",
    "2 olsun, rengiyle birlikte ay başı konuşuruz", "2 olsun, rengiyle birlikte ay sonu konuşuruz",
    "2 olsun, rengiyle birlikte hafta sonu konuşuruz", "2 olsun, rengiyle birlikte sonra karar veririz",
    "2 olsun, stok olmasa 1 olsa da olur", "2 olsun, stok olmasa diğeri olsun", "2 olsun, stok olmasa ikincisi de olur",
    "2 olsun, stok olmasa 1'le devam ederiz", "1 olsun, o da fena değil", "1 olsun, şu da fena değil"])
def test_hakem47_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 47 (Y5, önceden var; G1–G3 sınırı): "1 olsun, şu da güzel", "2 olsun, PA-08-C gibi", "2 olsun, rengiyle birlikte akşama
    konuşuruz", "2 olsun, stok olmasa 1" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, kırma için kar yükü önemli değil", "2 olsun, çatı yüksekliği önemli değil", "2 olsun, çatı eğimi önemli değil",
    "2 olsun, çatı eğimi bizim için önemli değil", "2 olsun, çatı izolasyonu önemli değil", "2 olsun, çatı kiremidi önemli değil",
    "2 olsun, çatı yüksekliği o kadar önemli değil", "2 olsun, kırma için vinç önemli değil", "2 olsun, kırma için yükseklik önemli değil",
    "2 olsun, kırmada eğim sorun değil", "2 olsun, çatıda kar yükü sorun değil", "2 olsun, kırmada işçilik önemli değil",
    "2 olsun, çatı yalıtımı önemli değil", "2 olsun, kırma için ekstra iş sorun değil", "2 olsun, kırmada biraz fire sorun değil",
    "2 olsun, evin şekli önemli değil", "PA-06-K olsun, çatı eğimi önemli değil", "PA-06-K olsun çatı eğimi önemli değil",
    "2 olsun, kırma için çatı eğimi hiç önemli değil", "2 olsun, kırmada mahya önemli değil",
    "2 olsun, çatı arası bizim için önemli değil", "2 olsun, çatıda kullanım alanı önemli değil", "2 olsun. Çatı eğimi önemli değil",
    "2 olsun, kırma için zaman önemli değil", "2 olsun, kırma için biraz daha emek sorun değil", "2 olsun, kırma için işçilik sorun değil",
    "2 olsun, kırma için bütçe sorun değil", "2 olsun, kırma için ek iş sorun değil", "2 olsun, kırma için uğraş sorun değil",
    "PA-06-K olsun, kırma için ekstra iş sorun değil", "2 olsun, kırma çatı için ekstra iş sorun değil",
    "2 olsun, çatıda biraz fazla iş sorun değil", "Hocam 2 olsun, kırma için ekstra iş sorun değil",
    "Selam 2 olsun, kırmada işçilik bizim için sorun değil", "2 olsun, montajla birlikte çiti sonra konuşuruz",
    "2 olsun, nakliyeyle birlikte çiti sonra konuşuruz", "2 olsun, montajla birlikte camı sonra konuşuruz",
    "2 olsun, montajla birlikte sonra da prizleri konuşuruz", "2 olsun, montajla birlikte kurulumu sonra konuşuruz",
    "2 olsun, montajla birlikte peyzajı sonra konuşuruz", "2 olsun, montajla birlikte deposu sonra konuşuruz",
    "2 olsun, montajla birlikte kilidi sonra konuşuruz", "2 olsun, montajla birlikte çardağı sonra konuşuruz",
    "2 olsun, montajla birlikte paneli sonra konuşuruz", "2 olsun, montajla birlikte kepengi sonra konuşuruz",
    "2 olsun, montajla birlikte keşfi sonra konuşuruz", "2 olsun, montajla birlikte demiri sonra konuşuruz",
    "2 olsun, nakliyeyle birlikte yarın çiti konuşuruz", "Selam 2 olsun. Montajla birlikte çiti sonra konuşuruz",
    "2 olsun, çiti montajla birlikte sonra konuşuruz", "2 olsun, camları montajla birlikte sonra konuşuruz",
    "2 olsun, paneli montajla birlikte sonra konuşuruz", "2 olsun, keşfi montajla birlikte yarın konuşuruz",
    "2 olsun, kilitleri montajla birlikte sonra konuşuruz", "2 olsun, demir işini montajla birlikte sonra konuşuruz",
    "2 olsun, peyzajı montajla birlikte sonra konuşuruz", "2 olsun, çardağı montajla birlikte sonra konuşuruz",
    "2 olsun, montajla birlikte çiti de sonra konuşuruz", "2 olsun, bahçe çitini montajla birlikte sonra konuşuruz",
    "2 olsun, vinç olmasa 2 adam yeter", "2 olsun, vinç olmasa çatıyı elle kurarız", "2 olsun, iskele olmasa çatıya çıkamayız",
    "2 olsun, elektrik olmasa 2 jeneratör getiririz", "2 olsun vinç olmasa 3 adam yeter", "2 olsun, vinç olmasa 2 forklift yeter",
    "2 olsun, vinç olmasa çatı 2 günde biter", "2 olsun, vinç olmasa çatıyı da elle kurarız", "2 olsun, iskele olmasa çatı işi zor",
    "2 olsun abi vinç olmasa 3 adam yeter", "2 olsun, vinç olmasa da 2 adam yeter", "2 olsun, vinç olmasa 3 adamla kurarız",
    "2 olsun, vinç olmasa çatıyı elle çıkarırız", "2 olsun, vinç olmasa kırmayı elle kurarız",
    "2 olsun, vinç olmasa çatı panelleri elle taşınır", "2 olsun, yağmur olmasa çatıyı yarın kurarız",
    "2 olsun, kar olmasa çatıyı hemen kaplarız", "2 olsun, rüzgar olmasa çatıyı yarın kapatırız", "2 olsun, vinç olmasa 2 3 adam yeter",
    "2 olsun, elektrik olmasa 1 jeneratör yeter", "Hocam 2 olsun, vinç olmasa 2 adam yeter", "2 olsun, yol olmasa 2 traktörle taşırız",
    "PA-08'deki gibi PA-06-K olsun", "PA-06-K olsun, PA-08-K gibi", "PA-06-K olsun, PA-08'deki gibi",
    "PA-06-K olsun PA-08'deki gibi olsun", "PA-06-K olsun, geçen sefer PA-08'de yaptığımız gibi",
    "Geçen ay PA-08 almıştık, şimdi PA-06-K olsun", "PA-06-K olsun, P6001'deki gibi", "Abi PA-08'deki gibi PA-06-K olsun",
    "PA-06-K olsun, müşteri PA-08'i beğenmişti ama bu daha uygun", "PA-06-K olsun, PA-08 için ayrıca teklif isteyeceğiz",
    "PA-06-K olsun, ayrıca PA-08 için de fiyat alalım", "PA-06-K olsun. PA-08 için ayrı yazacağım", "2 olsun, PA-08 için ayrıca yazacağım",
    "PA-06-K olsun, Ç8801 için de ayrıca soracağız", "PA-08'deki gibi PA-06-K olsun hocam",
    "2 olsun abi çatı yüksekliği önemli değil müşteri öyle istiyor", "Selamlar 2 olsun vinç olmasa 2 adam yeter",
    "2 olsun, montajla birlikte günü sonra konuşuruz", "2 olsun, montajla birlikte saati sonra konuşuruz",
    "2 olsun, nakliyeyle birlikte günü yarın netleştiririz", "2 olsun, nakliyeyle birlikte sabahı sonra konuşuruz",
    "2 olsun, çatı ustası önemli değil", "2 olsun, kırmanın eğimi sorun değil", "2 olsun, kırma için fazla malzeme sorun değil",
    "2 olsun, çatı için ekstra masraf sorun değil", "2 olsun, kırmanın getirdiği ekstra iş sorun değil",
    "2 olsun, montajla birlikte duvarı sonra konuşuruz", "2 olsun, montajla birlikte merdiveni sonra konuşuruz",
    "2 olsun, montajla birlikte bahçeyi sonra konuşuruz", "2 olsun, montajla birlikte bahçe kapısını sonra konuşuruz",
    "2 olsun, montajla birlikte montaj gününü sonra konuşuruz", "2 olsun, montajla birlikte eğimini sonra konuşuruz",
    "2 olsun, vinç olmasa 3 kişi yeter", "2 olsun, vinç olmasa 2 hafta sürer", "2 olsun, montajla birlikte rengini sonra konuşuruz",
    "PA-08-K gibi olsun ama PA-06-K olsun", "2 olsun, montajla birlikte ölçüleri sonra konuşuruz",
    "2 olsun, ölçüleri montajla birlikte sonra konuşuruz", "2 olsun, montajla birlikte profili sonra konuşuruz",
    "2 olsun, montajla birlikte yolu sonra konuşuruz",
    "2 olsun, kırma için para sorun değil", "PA-06-K olsun PA-08-K gibi olsun", "2 olsun, PA-08-C için fiyat verin"])
def test_hakem47_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 47 (O1–O4): "2 olsun, kırma için ekstra iş sorun değil", "2 olsun, montajla birlikte çiti sonra konuşuruz", "2 olsun, vinç
    olmasa 2 adam yeter", "PA-08'deki gibi PA-06-K olsun" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", [
    "3 olsun, cumba için ekstra iş sorun değil", "3 olsun, cumba için kesim sorun değil", "PA-06-C olsun, PA-08-C'deki gibi",
    "PA-08-C gibi PA-06-C olsun"])
def test_hakem47_cumba_secimi_soruya_donmez(tmp_path, metin):
    """Tur 47 (O1, O4): "3 olsun, cumba için ekstra iş sorun değil", "PA-08-C gibi PA-06-C olsun": r02 PA-06-C."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06C", k.mesaj



# İE-42 hakem tur 48: çatıya dönen erteleme kapanış sözüyle ("rengiyle birlikte sonra konuşuruz Allah razı olsun", "bayram sonrası"),
# "olmasa"dan sonra hitapla biten seçim ("stok olmasa 1 hocam"), çatının kendisi ("çatı tarzı / kırma için valla önemli değil") ve
# seçenek ya da çelişen adla anılan kod ("belki PA-08-K gibi", "PA-08'deki gibi cumbalı") kayıt almaz. Önceki işi anan "o da tamam"
# ("müşteri de onayladı, o da tamam") açık seçimdir
@pytest.mark.parametrize("metin", [
    "2 olsun, kırma tarzı önemli değil", "2 olsun, kırma için cidden önemli değil", "2 olsun, kırma için valla önemli değil",
    "2 olsun, kırma için vallahi önemli değil", "2 olsun, kırma için harbiden önemli değil", "2 olsun, kırma için hakikaten önemli değil",
    "2 olsun, kırma için kesinlikle önemli değil", "2 olsun, kırma için şu anda önemli değil",
    "2 olsun, kırma için bana göre önemli değil", "2 olsun, kırma için öyle önemli değil",
    "2 olsun, kırma için bizim açımızdan önemli değil", "2 olsun, kırma için müşteri açısından önemli değil",
    "2 olsun, kırmada valla sorun değil", "2 olsun, kırma biçimi önemli değil", "2 olsun, kırma stili önemli değil",
    "2 olsun, çatı tarzı önemli değil", "2 olsun, çatı stili önemli değil", "2 olsun, çatı biçimi önemli değil",
    "2 olsun, çatı görüntüsü önemli değil", "2 olsun, çatı görünüşü önemli değil", "2 olsun, çatı formu önemli değil",
    "2 olsun, kırmanın olup olmaması önemli değil", "2 olsun, kırmanın olması önemli değil",
    "2 olsun, kırma için Ali bey için önemli değil", "2 olsun, rengiyle birlikte bayram sonrası konuşuruz",
    "2 olsun, rengiyle birlikte tatil sonrası konuşuruz", "2 olsun, rengiyle birlikte yılbaşı sonrası konuşuruz",
    "2 olsun, rengiyle birlikte sonra akşamüzeri konuşuruz", "2 olsun, rengiyle birlikte ayın 15'i konuşuruz",
    "2 olsun, rengiyle birlikte hafta içi konuşuruz", "2 olsun, rengiyle birlikte sonra haftaiçi konuşuruz",
    "2 olsun, rengiyle birlikte sonra gece yarısı konuşuruz", "2 olsun, rengiyle birlikte sonra konuşuruz Allah razı olsun",
    "2 olsun, rengiyle birlikte sonra konuşuruz hayırlısı olsun", "2 olsun, rengiyle birlikte sonra konuşuruz acelesi yok",
    "2 olsun, rengiyle birlikte sonra konuşuruz sıkıntısı yok", "2 olsun, rengiyle birlikte sonra konuşuruz zararı yok",
    "2 olsun, rengiyle birlikte sonra konuşuruz bi problemi yok", "2 olsun, rengiyle birlikte sonra konuşuruz Allah razı olsun hocam",
    "2 olsun rengiyle birlikte sonra konuşuruz Allah razı olsun",
    "Selam 2 olsun rengini montajla birlikte sonra konuşuruz Allah razı olsun", "2 olsun, rengiyle birlikte sonra Remzi beyle konuşuruz",
    "2 olsun, rengiyle birlikte sonra Sabri abiyle konuşuruz", "2 olsun, rengiyle birlikte sonra Veli ustayla konuşuruz",
    "2 olsun, rengiyle birlikte sonra Remzi bey konuşur", "2 olsun, rengiyle birlikte sonra yazılı konuşuruz",
    "2 olsun, rengiyle birlikte sonra ciddi ciddi konuşuruz", "2 olsun, rengiyle birlikte sonra resmi olarak konuşuruz",
    "2 olsun, rengiyle birlikte sonra merkezi arayıp konuşuruz", "2 olsun, rengiyle birlikte sonra herkesi toplayıp konuşuruz",
    "2 olsun, montajla birlikte onu sonra konuşuruz Allah razı olsun", "2 olsun, stok olmasa 1 numarayı alırız",
    "2 olsun, stok olmasa diğerini çizin", "2 olsun, stok olmasa 1 hocam", "2 olsun, stok olmasa 1 abi", "2 olsun, stok olmasa 1 iyi olur",
    "2 olsun, stok olmasa 1 numaraya geçeriz", "2 olsun, stok olmasa beşiği tercih ederiz", "3 olsun, stok olmasa 2 hocam",
    "2 olsun, P6001'deki gibi cumbalı", "2 olsun, PA-08'deki gibi cumbalı", "PA-06-K olsun, PA-08 gibi cumbalı",
    "PA-06-K veya PA-08-K gibi bir şey", "PA-06-K olsun ya da PA-08-K gibi bir şey", "PA-06-K olsun veya PA-08 gibi",
    "PA-06-K ya da PA-08 benzeri", "PA-06-K olsun ama müşteri PA-08-C'yi beğenmişti", "PA-06-K olsun ama müşteri PA-08-C de istemişti",
    "PA-06-K olsun, PA-08-C de olurmuş", "PA-06-K olsun, PA-08-C kadar güzel", "PA-06-K olsun, önceki PA-08-C olsun",
    "PA-06-K olsun, PA-08'deki gibi beşik", "Selam 2 olsun çatı stili önemli değil müşteri öyle istiyor",
    "2 olsun hocam rengiyle beraber sonra konuşuruz hayırlısı olsun", "2 olsun montajla beraber onu sonra konuşuruz Allah razı olsun",
    "2 olsun stok olmasa 1 hocam", "Abi 2 olsun ama stok olmasa 1 abi", "2 olsun, stok olmasa 1 numaraya geçeriz hocam",
    "PA-06-K ya da PA-08-K gibi bir şey olsun", "PA-06-C olsun, PA-08-C'deki gibi ama kırmalı", "PA-06-K olsun, PA-08-K'deki gibi cumbalı",
    "PA-06-K olsun, PA-08-K gibi ama cumbalı olsun", "PA-06-K olsun, PA-08 gibi beşik olsun", "PA-06-K olsun, PA-08-K gibi beşik olsun",
    "PA-06-K olsun ya PA-08-K gibi olsun", "PA-06-K olsun, ya da PA-08-K gibi", "PA-06-K olabilir ya da PA-08-K gibi",
    "PA-06-K veya PA-08-K benzeri", "PA-06-K belki PA-08-K gibi", "PA-06-K olsun, belki PA-08-K gibi",
    "PA-06-K olsun, PA-08-K gibi de olabilir", "PA-06-K olsun, PA-08-K tarzı da olur",
    "2 olsun, rengiyle birlikte nakliyeden sonra konuşuruz", "PA-06-K olsun, stok olmasa 1 hocam",
    "PA-06-K olsun, rengiyle birlikte sonra konuşuruz Allah razı olsun", "PA-06-K olsun, kırma için valla önemli değil",
    "PA-06-K olsun, çatı tarzı önemli değil", "2 olsun. Rengiyle birlikte sonra konuşuruz Allah razı olsun",
    "2 olsun, rengiyle birlikte sonra konuşuruz hayırlısı inşallah", "2 olsun, rengiyle birlikte sonra konuşuruz bi sorunu yok",
    "2 olsun, montajla birlikte sonra konuşuruz Allah razı olsun", "2 olsun, rengiyle birlikte sonra konuşuruz, Allah razı olsun",
    "1 olsun, rengiyle birlikte sonra konuşuruz Allah razı olsun", "2 olsun, stok olmasa 1 o zaman", "1 olsun, stok olmasa 2 hocam",
    "1 olsun, stok olmasa 2 o zaman", "1 olsun, stok olmasa 2 iyi olur", "1 olsun, stok olmasa 2'yi gönderin",
    "1 olsun, stok olmasa kırmayı tercih ederiz", "1 olsun, stok olmasa kırma yapılsın", "1 olsun, kırma için ekstra iş sorun değil",
    "2 olsun, cumba için ekstra iş sorun değil", "3 olsun, kırma için ekstra iş sorun değil",
    "PA-06-K olsun ya da PA-08-K gibi bir şey olsun", "PA-06-K olsun, PA-08-K gibi bir şey", "PA-06-K mı PA-08-K gibi mi",
    "PA-06-K mı PA-08-K gibi mi olsun", "PA-06-K mı PA-08-K gibi mi abi", "PA-06-K mi yoksa PA-08-K gibi mi",
    "PA-06-K olsun mu PA-08-K gibi mi", "PA-06-K yoksa PA-08-K gibi mi", "2 olsun o da güzel", "2 olsun hocam, o da güzel",
    "PA-06-K olsun, PA-08 gibi kalkanlı olsun"])
def test_hakem48_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 48 (G-O1–G-O4): "2 olsun, rengiyle birlikte sonra konuşuruz Allah razı olsun", "2 olsun, stok olmasa 1 hocam", "2 olsun,
    çatı tarzı önemli değil", "PA-06-K olsun, belki PA-08-K gibi" kayıt almaz: plan r01, onay yok, r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, müşteri de onayladı, o da tamam", "2 olsun, teklif geldi o da uygun", "2 olsun, müşteri de istedi o da güzel",
    "PA-08 için PA-06-K olsun", "PA-06-K olsun, PA-08-C için de olur", "PA-06-K olsun, müşteri PA-08-C'yi beğenmişti",
    "Geçen hafta PA-08-C demiştik, şimdi PA-06-K olsun", "Önceki mesajda PA-08-C dedik ama PA-06-K olsun",
    "PA-06-K olsun, geçen hafta PA-08-C de konuşmuştuk", "2 olsun, PA-08 için de", "2 olsun, PA-08 için de aynısı",
    "PA-06-K olsun, PA-08 için de olsun", "PA-08 için de PA-06-K gibi olsun", "2 olsun, çiti ve kapıyı sonra konuşuruz",
    "2 olsun, kapıyı ve çiti sonra konuşuruz", "2 olsun, vinç olmasa 2 usta yeter", "PA-06-K olsun, PA-08-K gibi kırma olsun",
    "PA-06-K olsun, PA-08 gibi kırma"])
def test_hakem48_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 48 (G-Y5 ve sınırlar): "2 olsun, müşteri de onayladı, o da tamam", "2 olsun, çiti ve kapıyı sonra konuşuruz", "PA-06-K
    olsun, geçen hafta PA-08-C de konuşmuştuk" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", [
    "PA-06-C olsun, PA-08-C gibi", "PA-06-C olsun, PA-08-C gibi cumbalı olsun"])
def test_hakem48_cumba_secimi_soruya_donmez(tmp_path, metin):
    """Tur 48: "PA-06-C olsun, PA-08-C gibi": r02 PA-06-C."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06C", k.mesaj



# İE-42 hakem tur 49: kararsız "o da güzel" dolgu sözüyle ya da "olsun"suz seçimle gelince ("2 olsun, valla o da güzel", "2'yi alalım,
# o da güzel") kayıt almaz; başka işin bildirimi ("müşteri de onayladı, o da tamam"), konuşma ortağı ya da yeriyle ertelenen başka iş
# ("çiti sonra ustayla konuşuruz"), "için"li yan iş ("ama PA-08 için ayrıca teklif") ve sayılan kişi ("vinç olmasa 2 abi yollayın")
# açık seçimdir
@pytest.mark.parametrize("metin", [
    "2 olsun, rengiyle birlikte bi ara herkesi toplayıp konuşuruz", "2 olsun, rengiyle birlikte bi ara herkesi toplar konuşuruz",
    "2 olsun, rengiyle birlikte sonra babası konuşur", "2 olsun, rengiyle birlikte sonra ortağı konuşur",
    "2 olsun, rengiyle birlikte sonra patronu konuşur", "2 olsun, rengiyle birlikte sonra müdürü bakar",
    "2 olsun, rengiyle birlikte bayram ertesi konuşuruz", "2 olsun, rengiyle birlikte hafta arası konuşuruz",
    "2 olsun, rengiyle birlikte sonra öğle arası konuşuruz", "2 olsun, rengiyle birlikte sonra iş çıkışı konuşuruz",
    "2 olsun, rengiyle birlikte sonra Remzi konuşur", "2 olsun, rengiyle birlikte sonra Veli konuşur",
    "2 olsun, rengiyle birlikte sonra ustası konuşur", "2 olsun, rengiyle birlikte ay sonuna doğru konuşuruz",
    "2 olsun, rengiyle birlikte önümüzdeki günlerde konuşuruz", "2 olsun, rengiyle birlikte yakında konuşuruz",
    "2 olsun, rengiyle birlikte en kısa zamanda konuşuruz", "2 olsun, rengiyle birlikte ayın 20si konuşuruz",
    "2 olsun, rengiyle birlikte gelecek ay konuşuruz", "2 olsun, rengiyle birlikte gelecek hafta konuşuruz",
    "2 olsun, rengiyle birlikte hafta içerisinde konuşuruz", "2 olsun, rengiyle birlikte gün içinde konuşuruz",
    "2 olsun, rengiyle birlikte gün içi konuşuruz", "2 olsun, rengiyle birlikte akşam üstü konuşuruz",
    "2 olsun, rengiyle birlikte öğlen konuşuruz", "2 olsun, rengiyle birlikte sezon sonu konuşuruz",
    "2 olsun, rengiyle birlikte bayram öncesi konuşuruz", "2 olsun, rengiyle birlikte nakliyeden önce konuşuruz",
    "2 olsun, rengiyle birlikte montajdan önce konuşuruz", "2 olsun, stok olmasa birinciyi alırız",
    "2 olsun, kırma için o zaman önemli değil", "2 olsun, kırma için şu zamanda önemli değil",
    "2 olsun, kırma için yüksek ihtimalle önemli değil", "2 olsun, gerçi o da güzel", "2 olsun, aslında o da güzel",
    "2 olsun, açıkçası o da güzel", "2 olsun, valla o da güzel", "2 olsun, yalnız o da güzel", "2 olsun, tabi o da güzel",
    "2 olsun, hoş o da güzel", "2 olsun, aslında şu da uygun", "2 olsun, aslında o da güzeldi", "2 olsun, bizce o da güzel",
    "2 olsun, valla şu da güzel", "2 olsun, hatta o da güzel", "2 olsun, zaten o da güzel", "2 olsun. Gerçi o da güzel",
    "2 olsun, ama yine de o da güzel", "2 olsun, valla o da güzel değil mi?", "2 olsun, gerçi o da uygun değil mi",
    "İkinci olsun, o da güzel", "2'yi alalım, o da güzel", "2'yi seçtik, o da güzel", "2 ile devam edelim, o da güzel",
    "2'de kalalım, o da güzel", "2 yapın, o da güzel", "2'yi tercih ediyoruz, o da güzel", "2 olsun lütfen, o da güzel",
    "2 olsun inşallah, o da güzel", "Tamam 2 olsun, valla o da güzel", "PA-06-K olsun, aslında o da güzel",
    "PA-06-K ile devam, o da güzel", "3 olsun, gerçi o da güzel", "2 olsun, ama valla o da güzel", "2 olsun, bi de o da güzel",
    "2 olsun, cidden o da güzel", "2 olsun, yine de o da güzel", "2 olsun, bana göre o da güzel", "2 olsun, açıkçası şu da güzel",
    "2 olsun, valla o da sorun değil", "2 olsun, valla o da tamam", "2 olsun, valla o da uygun", "2 olsun, aslında o da mantıklı",
    "2 olsun, aslında o da hoş", "2 olsun, gerçi o da süper", "2 olsun, ha o da güzel", "2 olsun, eh o da güzel", "2 olsun, aa o da güzel",
    "2 olsun, açıkçası müşteri için o da güzel", "2 numara olsun, valla o da güzel", "2'si olsun, o da güzel", "2 alalım, o da güzel",
    "2 ile devam, o da güzel", "2 uygun, o da güzel", "2 iyi, o da güzel", "PA-06-K'yı seçtik, o da güzel",
    "PA-06-K olsun lütfen, o da güzel", "3'ü alalım, o da güzel", "2 olsun abi, gerçi o da güzeldi", "2'yi alalım abi, valla o da güzel",
    "Tamamdır 2 olsun, valla o da güzel", "2 olsun hocam. Aslında o da güzel", "PA06K olsun, aslında o da güzel",
    "pa06k olsun valla o da güzel", "2 olsun. Rengiyle birlikte montajdan önce konuşuruz", "Müşteri onayladı 2 olsun, o da güzel",
    "2 olsun, ben de baktım o da güzel", "2 olsun, şimdi baktım o da güzel", "2 olsun, diğerine baktık o da güzel",
    "2 olsun, resmini gördüm o da güzel", "2 olsun, müşteri de beğendi, o da güzel", "2 olsun, müşteri de baktı o da güzel",
    "2 olsun, şunu da gönderin o da güzel", "2 olsun, kırmayı da gördük o da güzel", "2 olsun, kırmayı da çizin, o da güzel",
    "2 olsun, açıkçası beğendik o da güzel", "2 olsun, biz de düşündük o da güzel", "2 olsun valla o da güzel",
    "2 olsun, rengiyle birlikte merkezi sonra arayıp konuşuruz", "2 olsun, rengiyle birlikte sonra kızı konuşur",
    "2 olsun, rengiyle birlikte bi ara konuşuruz", "2 olsun, rengiyle birlikte iş çıkışı konuşuruz",
    "2 olsun, rengiyle birlikte acelesi yok sonra konuşuruz", "PA-06-K olsun veya PA-08 için", "PA-06-K ile PA-08 gibi",
    "2 olsun, stok olmasa 1 abi gönderin", "2 olsun, rengiyle birlikte sonra herkesi ofiste toplayıp konuşuruz",
    "2 olsun, rengiyle birlikte sonra merkezi telefonda arayıp konuşuruz"])
def test_hakem49_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 49 (G-Y5, önceden var): "2 olsun, valla o da güzel", "2'yi alalım, o da güzel", "2 olsun, stok olmasa 1 abi gönderin",
    "2 olsun, rengiyle birlikte sonra ustası konuşur", "rengiyle birlikte montajdan önce konuşuruz" kayıt almaz: plan r01, onay yok,
    r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, montajla birlikte çiti sonra ustayla konuşuruz", "2 olsun, montajla birlikte çiti sonra sizinle konuşuruz",
    "2 olsun, montajla birlikte çiti sonra telefonda konuşuruz", "2 olsun, montajla birlikte çiti sonra yerinde konuşuruz",
    "2 olsun, montajla birlikte çiti sonra ayrı konuşuruz", "2 olsun, montajla birlikte çiti sonra yüz yüze konuşuruz",
    "2 olsun, montajla birlikte çiti sonra uzun uzun konuşuruz", "2 olsun, montajla birlikte çiti sonra gelip konuşuruz",
    "2 olsun, montajla birlikte çiti sonra arayıp konuşuruz", "2 olsun, montajla birlikte çiti nakliyeden sonra konuşuruz",
    "2 olsun, montajla birlikte çiti teslimden sonra konuşuruz", "2 olsun, montajla birlikte çiti müşteriyle sonra konuşuruz",
    "2 olsun, montajla birlikte deposu sonra ekiple konuşuruz", "2 olsun, montajla birlikte kurulumu sonra telefonda konuşuruz",
    "2 olsun hocam, montajla beraber çiti de sonra yerinde bakarız", "2 olsun, montajla birlikte çiti sonra bi ustayla konuşuruz",
    "2 olsun, nakliyeyle birlikte çiti sonra hep beraber konuşuruz", "2 olsun, montajla birlikte çiti sonra mesajla konuşuruz",
    "2 olsun, montajla birlikte çiti sonra bizim ustayla konuşuruz", "2 olsun, montajla birlikte çiti sonra kendi aramızda konuşuruz",
    "2 olsun, montajla birlikte çiti sonra size söyleriz konuşuruz", "2 olsun, montajla birlikte çiti yarın ofiste konuşuruz",
    "2 olsun, montajla birlikte çiti cuma günü ofiste konuşuruz", "2 olsun, vinç olmasa 2 abi yollayın",
    "2 olsun, iskele olmasa 2 abi çatıya çıkar", "2 olsun, vinç olmasa 2 hoca gönderin", "2 olsun, kırma için vakit sorun değil",
    "2 olsun, kırma için bir hafta sorun değil", "2 olsun, kırma için birkaç gün sorun değil", "2 olsun, kırmada kar sorun değil",
    "2 olsun, kırmada rüzgar sorun değil", "2 olsun, kırma için fazla mesai sorun değil", "2 olsun, çatı detayı önemli değil",
    "2 olsun, çatı kirişi önemli değil", "2 olsun, çatı kenarı önemli değil", "2 olsun, kırma için kamyon sorun değil",
    "2 olsun, kırma için yol sorun değil", "2 olsun, kırmada su yalıtımı sorun değil", "2 olsun, kırmada izolasyon sorun değil",
    "2 olsun, kırma için kiremit sorun değil", "2 olsun, kırmada tadilat sorun değil", "Abi 2 olsun, kırmada kar sorun değil",
    "PA-06-K olsun, belki PA-08 için de teklif isteriz", "PA-06-K ile devam edelim PA-08 için ayrıca teklif atın",
    "PA-06-K olsun ama PA-08 için ayrıca teklif atın", "PA-06-K olsun ancak PA-08 için de fiyat verin",
    "PA-06-K olsun, ama PA-08 için ayrı teklif lazım", "PA-06-K olsun, belki ileride PA-08 için de yazarız",
    "PA-06-K olsun, PA-08 için ya da PA-10 için de teklif lazım", "Hocam 2 olsun. Montajla birlikte çiti sonra yerinde konuşuruz",
    "2 olsun, montajla beraber çiti de sonra telefonda konuşuruz", "2 olsun. Montajla birlikte çiti sonra sizinle konuşuruz",
    "Selam abi, 2 olsun, montajla birlikte çiti sonra gelip konuşuruz", "pa06k olsun, belki pa08 için de teklif isteriz",
    "Abi PA-06-K olsun ama PA-08 için de teklif at", "2 olsun, kırmada kar sorun değil abi", "2 olsun, teklif geldi. O da uygun",
    "2 olsun, müşteri teklifi gördü, o da uygun", "2 olsun, arsa hazır o da tamam", "2 olsun, ruhsat çıktı o da tamam",
    "2 olsun, müşteri sözleşmeyi imzaladı, o da tamam", "2 olsun, ödeme yapıldı o da tamam", "2 olsun, kapora yatırıldı, o da tamam",
    "2 olsun ve teklifi de gönderin, o da tamam", "2 olsun, montajla birlikte çiti Remzi beyle konuşuruz",
    "2 olsun, vinç olmasa 2 hocam yeter"])
def test_hakem49_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 49 (G-O1–G-O4 ve sınırlar): "2 olsun, montajla birlikte çiti sonra ustayla konuşuruz", "PA-06-K olsun ama PA-08 için ayrıca
    teklif atın", "2 olsun, vinç olmasa 2 abi yollayın", "2 olsun, kırma için vakit sorun değil", "2 olsun ve teklifi de gönderin, o da
    tamam" açık seçimi soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj


@pytest.mark.parametrize("metin", [
    "3 olsun, cumba için vakit sorun değil"])
def test_hakem49_cumba_secimi_soruya_donmez(tmp_path, metin):
    """Tur 49: "3 olsun, cumba için vakit sorun değil": r02 PA-06-C."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06C", k.mesaj



# İE-42 hakem tur 50: seçeneği anan ya da başka işin adı olmadan değerlendiren cümleden sonraki "o da güzel" ("2 olsun, bu daha uygun,
# abi o da güzel"), başka seçilen rakamla "vinç olmasa 1 abi o zaman", "için"in ardındaki karar sözü ("belki PA-08 için karar veririz")
# ve ulacın kendi nesnesi ("durumu sonra öğrenip konuşuruz") kayıt almaz; başka işin bildirimi ("kaporayı aldık, o da tamam") açık
# seçimdir
@pytest.mark.parametrize("metin", [
    "2 olsun, bu daha uygun, o da güzel", "2 olsun, bu bize daha uygun, o da güzel", "2 olsun, bu müşteriye daha uygun, o da güzel",
    "2 olsun, bu çok güzel olmuş, o da güzel", "2 olsun, bu daha şık duruyor, o da güzel", "2 olsun, hepsi güzel olmuş, o da güzel",
    "2 olsun, eşi farklı istiyor, o da güzel", "2 olsun, eşi daha sade istiyor, o da güzel",
    "2 olsun, eşi sivri olanı istiyor, o da güzel", "2 olsun, müşterinin aklı karışmış, o da güzel",
    "2 olsun, açıkçası müşteri de bayıldı, o da güzel", "2 olsun, abi bu daha uygun, o da güzel", "2 olsun, bu daha uygun, abi o da güzel",
    "2 olsun, bu daha uygun, hocam o da güzel", "2 olsun, bu çok güzel olmuş, abi o da güzel",
    "2 olsun, bu çok güzel olmuş, hocam şu da güzel", "2 olsun, bu daha şık duruyor, abi o da güzel",
    "2 olsun, bu daha uygun, ve o da güzel", "2 olsun, bu daha uygun. Abi o da güzel", "2 olsun. Bu daha uygun. O da güzel",
    "2'yi seçtik, bu daha uygun, o da güzel", "2 olsun, bu daha mantıklı geldi, o da güzel", "2 olsun, bu daha hoşumuza gitti, o da güzel",
    "2 olsun, bu tarz daha çok tutuluyor, o da güzel", "2 olsun, müşteri bunu daha çok istiyor, o da güzel",
    "2 olsun, müşterinin içine sindi, o da güzel", "2 olsun, bu daha ucuz geldi, o da güzel", "2 olsun, bu daha uygun düştü, o da güzel",
    "2 olsun, bu hesaplı çıktı, o da güzel", "2 olsun, bu daha uygun, o da sorun değil", "2 olsun, bu daha uygun, şu da güzel",
    "3 olsun, bu daha uygun, o da güzel", "PA-06-K olsun, bu daha uygun, o da güzel",
    "2 olsun, rengiyle birlikte müşterinin fikrini de alıp konuşuruz", "2 olsun, rengiyle birlikte müşterinin fikrini alıp konuşuruz",
    "2 olsun, rengiyle birlikte eşinin de fikrini alıp konuşuruz", "2 olsun, rengiyle birlikte durumu sonra öğrenip konuşuruz",
    "2 olsun, rengiyle birlikte işleri bitirip konuşuruz", "2 olsun, rengiyle birlikte işleri de bitirip konuşuruz",
    "2 olsun, rengiyle birlikte bayramı da geçirip konuşuruz", "2 olsun, rengiyle birlikte haftayı da bekleyip konuşuruz",
    "2 olsun, rengiyle birlikte toplantıyı da yapıp konuşuruz", "2 olsun, rengiyle birlikte hesabı da yapıp konuşuruz",
    "2 olsun, montajla birlikte müşterinin fikrini de alıp bakarız", "2 olsun, rengiyle birlikte sonra arkadaşı konuşur",
    "2 olsun, rengiyle birlikte sonra kocası bakar", "2 olsun, rengiyle birlikte sonra eniştesi bakar",
    "2 olsun, rengiyle birlikte sonra muhasebeci bakar", "2 olsun, rengiyle birlikte sonra müşteriyi arayıp konuşuruz",
    "2 olsun, rengiyle birlikte ekibi de toplayıp konuşuruz", "2 olsun, rengiyle birlikte müşteriyi de alıp gelip konuşuruz",
    "2 olsun, montajla birlikte yeri görüp konuşuruz", "2 olsun, rengiyle birlikte sonra hesabı yerinde yapıp konuşuruz",
    "2 olsun, rengiyle birlikte sonra durumu ustayla görüp konuşuruz", "2 olsun, rengiyle birlikte sonra cevabı ofiste alıp konuşuruz",
    "2 olsun, rengiyle birlikte sonra sonucu da bekleyip konuşuruz", "2 olsun, rengiyle birlikte sonra fikrini de alıp konuşuruz",
    "2 olsun, rengiyle birlikte sonra müşterinin fikrini de alıp konuşuruz", "2 olsun, montajla birlikte sonra hesabı da yapıp bakarız",
    "2 olsun, rengiyle birlikte hesabı sonra yapıp konuşuruz", "2 olsun, rengiyle birlikte hesabı ustayla yapıp konuşuruz",
    "2 olsun, rengiyle birlikte cevabı size söyleyip konuşuruz", "2 olsun, rengiyle beraber akşam işi bitirip konuşuruz",
    "2 olsun, rengiyle beraber sonra bütçeyi hesaplayıp konuşuruz", "Hocam 2 olsun, rengiyle birlikte durumu sonra öğrenip konuşuruz",
    "2 olsun, rengiyle birlikte sonra ustayla konuşuruz", "2 olsun, rengiyle birlikte sonra size söyleriz",
    "2 olsun, rengiyle birlikte haftaya ustayla konuşuruz", "2 olsun, rengiyle birlikte ustabaşıyla sonra konuşuruz",
    "2 olsun, rengiyle birlikte sonra kayınçoyu arayıp konuşuruz", "2 olsun, rengiyle birlikte sonra aileyi toplayıp konuşuruz",
    "2 olsun, rengiyle birlikte sonra beyi de alıp gelip konuşuruz", "2 olsun, rengiyle birlikte akşamı bekleyip konuşuruz",
    "2 olsun, rengiyle birlikte sonra akşamı da bekleyip konuşuruz", "2 olsun, rengiyle birlikte sonra pazartesiyi bekleyip konuşuruz",
    "2 olsun, rengiyle birlikte sonra bayramı da geçirip konuşuruz", "2 olsun, rengiyle birlikte sonra krediyi de çekip konuşuruz",
    "2 olsun, rengiyle birlikte sonra parayı da ayarlayıp konuşuruz", "2 olsun, rengiyle birlikte 15inde konuşuruz",
    "2 olsun, rengiyle birlikte 2 3 güne konuşuruz", "2 olsun, rengiyle birlikte bi iki güne konuşuruz",
    "2 olsun, rengiyle birlikte sonra yazışırız", "2 olsun, rengiyle birlikte sonra mesajlaşırız",
    "PA-06-K olsun, belki PA-08 için karar veririz", "PA-06-K olsun, ama PA-08 için de düşünüyoruz",
    "PA-06-K olsun ama müşteri PA-08 için de ısrar ediyor", "PA-06-K olsun, belki PA-08 için gideriz",
    "PA-06-K olsun ancak PA-08 için de bakıyoruz", "PA-06-K olsun, ama müşteri PA-08 için de olabilir diyor",
    "PA-06-K olsun, belki PA-08 için de olur", "PA-06-K olsun, ama PA-08 için de karar verebiliriz",
    "PA-06-K olsun, fakat PA-08 için de içimiz gidiyor", "PA-06-K olsun, belki de PA-08 için değiştiririz",
    "PA-06-K olsun, ama PA-08 için de güzel olurdu", "PA-06-K olsun ama belki PA-08 için yeniden düşünürüz",
    "2 olsun, ama PA-08 için de düşünüyoruz", "2 olsun, belki PA-08 için karar veririz", "PA-06-K ile hatta PA-08-K gibi",
    "PA-06-K olsun ile birlikte PA-08 benzeri", "2 olsun, vinç olmasa 1 abi o zaman", "2 olsun, vinç olmasa 1 abi uygun",
    "2 olsun, vinç olmasa 1 abi olur", "2 olsun, vinç olmasa 1 abi de olur", "2 olsun, vinç olmasa 1 abi iyi olur",
    "2 olsun, vinç olmasa 1 abi süper", "2 olsun, iskele olmasa 1 abi o zaman", "2 olsun, kamyon olmasa 1 abi olsun",
    "2 olsun, vinç olmasa 1 abi çizin", "2 olsun, vinç olmasa 1 abi gönderin", "2 olsun, vinç olmasa 1 hoca olur",
    "2 olsun, vinç olmasa 1 reis olur", "2 olsun, ekip olmasa 1 abi o zaman", "2 olsun, araç olmasa 1 abi o zaman",
    "2 olsun, eleman olmasa 1 abi o zaman", "2 olsun, makine olmasa 1 abi o zaman", "2 olsun abi, vinç olmasa 1 abi olur",
    "3 olsun, vinç olmasa 1 abi o zaman", "2 olsun, rengiyle birlikte akşama karşı konuşuruz",
    "2 olsun, rengiyle birlikte müsait bir zamanda konuşuruz", "2 olsun, rengiyle birlikte kısa sürede konuşuruz",
    "2 olsun, rengiyle birlikte ilerleyen günlerde konuşuruz", "2 olsun, rengiyle birlikte haftasonu konuşuruz",
    "2 olsun, rengiyle birlikte ilk fırsatta konuşuruz", "2 olsun, rengiyle birlikte en yakın zamanda konuşuruz",
    "2 olsun, çok sağolun, o da güzel", "2 olsun, sağ olun, o da güzel", "2 olsun, düşündük taşındık o da güzel",
    "2 olsun, müşteri onun fiyatını da sordu, o da uygun", "2 olsun, müşteri bunu istedi, o da güzel",
    "2 olsun, müşteri onu da istedi, o da güzel", "2 olsun, müşteri iki teklifi kıyasladı, o da uygun",
    "2 olsun, bu eve daha çok yakışıyor, o da güzel", "2 olsun, bu evle uyumlu duruyor, o da güzel",
    "2 olsun, rengiyle birlikte cuma ustayla konuşuruz", "2 olsun, gelecek hafta netleştiririz",
    "2 olsun, önümüzdeki hafta kesinleştiririz", "2 olsun, en kısa zamanda netleştiririz", "2 olsun, montajdan önce netleştiririz",
    "2 olsun, müşteriyle gelecek hafta netleştiririz", "2 olsun, müşteri mutlu, o da güzel", "2 olsun, eline sağlık, o da güzel",
    "2 olsun, Allah razı olsun, o da güzel", "2 olsun, eşim beğendi, o da güzel", "2 olsun, müşteri de gördü, o da güzel",
    "2 olsun, şu daha uygun, o da güzel", "2 olsun, şu bize uygun, o da güzel", "2 olsun, vinç olmasa 1 abi yollayın",
    "PA-06-K olsun, ama PA-08 için karar verebiliriz", "PA-06-K olsun, ama PA-08 için güzel olurdu",
    "2 olsun, müşteri de çok sevindi, o da güzel", "2 olsun, müşteri sevindi, o da güzel"])
def test_hakem50_kararsiz_ve_kosullu_soz_kaydedilmez(tmp_path, metin):
    """Tur 50 (G-Y5, G-O2–G-O4, önceden var): "2 olsun, bu daha uygun, abi o da güzel", "2 olsun, vinç olmasa 1 abi o zaman", "PA-06-K
    olsun, belki PA-08 için karar veririz", "2 olsun, rengiyle birlikte durumu sonra öğrenip konuşuruz" kayıt almaz: plan r01, onay yok,
    r02 yok."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert K.PLAN_ONAYI not in k.gerekce and k.eylem != "is_emri" and s.plan["revizyon"] == 1 and not s.k.d.get("onaylanan"), k.mesaj


@pytest.mark.parametrize("metin", [
    "2 olsun, kaporayı aldık, o da tamam", "2 olsun, kaporayı da aldık, o da tamam", "2 olsun, ödemeyi yaptık, o da tamam",
    "2 olsun, sözleşmeyi yaptık, o da tamam", "2 olsun, siparişe geçtik, o da tamam", "2 olsun, müşteriden onayı aldık, o da tamam",
    "2 olsun, ruhsatı aldık, o da tamam", "2 olsun, parayı aldık, o da tamam", "2 olsun, müşteriyle görüştük, o da tamam",
    "2 olsun, ustayla görüştük, o da tamam", "2 olsun, bankayla görüştük, o da tamam", "2 olsun, müşteri görüştü, o da tamam",
    "2 olsun, müşteri yeri gördü, o da tamam", "2 olsun, müşteri araziyi gördü, o da tamam",
    "2 olsun, müşteri ustayla görüştü, o da tamam", "2 olsun, malzemeyi sevkettik, o da tamam", "2 olsun, kapora yatacak, o da tamam",
    "2 olsun, müşteri kaporayı yatırır, o da tamam", "2 olsun, kapora yarın yatar, o da tamam", "2 olsun, teslim cuma, o da uygun",
    "2 olsun, nakliye bizden, o da tamam", "2 olsun, fiyat makul, o da uygun", "2 olsun, kapora lazım, o da tamam",
    "2 olsun, ödeme yapılacak, o da tamam", "2 olsun, teklif hazırdır, o da tamam", "2 olsun, ikinci taksit de yatırıldı, o da tamam",
    "2 olsun, arsanın fotoğraflarını gönderdik, o da tamam", "2 olsun, montaj tarihini kararlaştırdık, o da tamam",
    "2 olsun, çatı ustası geldi, o da tamam", "2 olsun, ilk ödeme yapıldı, o da tamam", "2 olsun, kendi aracımızla alacağız, o da tamam",
    "2 olsun, müşteri ödemeyi yaptı, o da tamam", "2 olsun, zemini yaptık, o da tamam", "2 olsun, krediyi aldık, o da tamam",
    "2 olsun, iznini aldık, o da tamam", "Abi 2 olsun, kaporayı da aldık, o da tamam", "2 olsun hocam. Ödemeyi yaptık, o da tamam",
    "2 olsun abi, müşteriyle görüştük, o da tamam", "Selam abi 2 olsun, sözleşmeyi de yaptık, o da tamam",
    "2 olsun, kapora 20 bin, o da tamam", "2 olsun, montaj 3 günde biter, o da tamam", "2 olsun, teslim 15 gün sonra, o da tamam",
    "2 olsun, teslim cuma olsun, o da uygun", "2 olsun, ödeme nakit olacak, o da tamam", "2 olsun, ödemeyi peşin yapacağız, o da tamam",
    "2 olsun, kaporayı yarın yatıracağız, o da tamam", "2 olsun, müşteri yeri görmüş, o da tamam", "2 olsun, su bağlandı, o da tamam",
    "2 olsun, ödeme planını yaptık, o da tamam", "2 olsun, müşteri yarın gelip imzalayacak, o da tamam",
    "2 olsun, müşteri yarın imzalar, o da tamam", "2 olsun, kaporayı aldım, o da tamam", "2 olsun, kaporayı alıyoruz, o da tamam",
    "2 olsun. Kaporayı aldık. O da tamam", "2 olsun, kaporayı aldık, şu da tamam", "2'yi alalım, kaporayı da aldık, o da tamam",
    "PA-06-K olsun, kaporayı aldık, o da tamam", "2 olsun, kaporayı yatırdık, o da tamam", "2 olsun, kaporayı yatırıyoruz, o da tamam",
    "2 olsun, kaporayı yatıralım, o da tamam", "2 olsun, kapora alındı, o da tamam", "2 olsun, kapora geldi, o da tamam",
    "2 olsun, müşteri kaporayı getirdi, o da tamam", "2 olsun, müşteri kaporayı yatırmış, o da tamam",
    "2 olsun, müşteri sözleşmeyi okudu, o da tamam", "2 olsun, müşteri teklifi inceledi, o da tamam",
    "2 olsun, müşteri planı beğendi, o da tamam", "2 olsun, eşi de onay verdi, o da tamam", "2 olsun, müşteri tamam dedi, o da tamam",
    "2 olsun, ödeme tamamlandı, o da tamam", "2 olsun, nakliyeyi ayarladık, o da tamam", "2 olsun, vinci ayarladık, o da tamam",
    "2 olsun, montaj ekibini ayarladık, o da tamam", "2 olsun, temeli attık, o da tamam", "2 olsun, betonu döktük, o da tamam",
    "2 olsun, izin çıktı, o da tamam", "2 olsun, fiyatta anlaştık, o da tamam", "2 olsun, fiyata baktık, o da tamam",
    "2 olsun, teslim tarihi belli, o da tamam", "2 olsun, kapora 20 bin yatırıldı, o da tamam", "2 olsun, müşteri razı oldu, o da tamam",
    "2 olsun, vinç olmasa 1 abi gelir yardım eder", "2 olsun, vinç olmasa 1 usta olur",
    "2 olsun, montajla birlikte çiti sonra sahada görüp konuşuruz", "2 olsun, montajla birlikte çiti sonra oturup konuşuruz",
    "2 olsun, rengiyle birlikte nakliyeyi sonra konuşuruz", "2 olsun, rengiyle birlikte akşama teslim ederiz",
    "2 olsun, montajla birlikte 15inde teslim edin", "2 olsun, montaj tarihi gelecek hafta kesinleşir", "2 olsun, fiyat yarın kesinleşir",
    "2 olsun, montajla birlikte nakliyeyi ayarlayıp konuşuruz", "2 olsun, rengiyle birlikte nakliyeyi de sonra konuşuruz",
    "2 olsun, montajla birlikte çiti yapıp teslim ederiz", "2 olsun, müşteri gelecek hafta gelip imzalayacak",
    "2 olsun, kapora gelecek hafta yatacak", "2 olsun, montajla birlikte çiti sonra hep beraber konuşuruz",
    "2 olsun, rengiyle birlikte teklifi sonra konuşuruz", "2 olsun, PA-08-C için de olur"])
def test_hakem50_acik_secim_soruya_donmez(tmp_path, metin):
    """Tur 50 (G-Y5 ve sınırlar): "2 olsun, kaporayı aldık, o da tamam", "2 olsun, müşteriyle görüştük, o da tamam", "2 olsun, kapora
    20 bin, o da tamam", "2 olsun, vinç olmasa 2 abi yollayın", "2 olsun, montajla birlikte çiti sonra sahada görüp konuşuruz" açık seçimi
    soruya çevirmez: r02 PA-06-K."""
    s, _ = _cati_seti(tmp_path)
    k = s.yaz(metin, niyet="diger")
    assert k.eylem == "is_emri" and k.revizyon == 2 and k.is_emri["talep"]["kaynak"] == "PA06K", k.mesaj