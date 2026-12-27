"""İE-04 · Seçenek üretimi: aday kaydından talebe uyan adayları süzer, sabit ağırlıkla puanlar, hesabı yazar.

LLM yok. Sayılar aday kaydındaki özetten gelir (Motor çıktısından kaydedilmiş); LLM sayı üretmez.
Eşikler ve ağırlıklar GEÇİCİDİR: alan tanımı K-A1, sıralama ağırlıkları İE-04 açık kararı. Karar gelince yalnız bu dosyadaki
sabitler değişir; mesaj katmanı ve kayıt biçimi değişmez.
"""
from __future__ import annotations
import hashlib

ALAN_TOLERANS = 0.10          # K-A1 bekliyor: bayinin m²'si katalog m²'siyle ±%10 içinde eşleşir
EN_COK_SUNUM = 10             # WhatsApp liste mesajı en çok 10 satır
EN_COK_GORSEL = 3             # bileşik görselde ve butonlarda en çok 3 aday
GEREKEN_ADAY = 3              # A2: üç geçerli aday yoksa sayı tamamlanmaz, sistem durumu söyler
AGIRLIKLAR = {"alan_puan_basi_yuzde": 2.0, "alan_en_cok_kesinti": 40.0, "veranda_yok": 15.0, "oncelik_ikramiyesi": 10.0}
ONCELIKLER = {"butce": "bütçe", "yasam": "yaşam alanı", "montaj": "kısa montaj"}


def set_id(kaynak_mesaj_id: str) -> str:
    """Seçenek seti kimliği: buton kimlikleri s:<set>:<kod> bunu taşır; veritabanı sırası gerekmez."""
    return "ss_" + hashlib.sha256(str(kaynak_mesaj_id).encode()).hexdigest()[:16]


def _f(x):
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None


def uygun_adaylar(katalog, ts: dict, tolerans: float = ALAN_TOLERANS) -> list[dict]:
    """Talep taslağına (oda_programi + alan_m2 | dis_olcu | pano) uyan görünür adaylar. Alan eşleşmesi katalog m²'ye göre (K-A1)."""
    oda = ts.get("oda_programi")
    alan = _f(ts.get("alan_m2"))
    nx = ny = None
    if ts.get("pano") and ts["pano"].get("nx") and ts["pano"].get("ny"):
        nx, ny = float(ts["pano"]["nx"]), float(ts["pano"]["ny"])
    yapi = ts.get("yapi_turu")
    kat = ts.get("kat_sayisi")
    out = []
    for a in katalog.gorunur_adaylar():
        if oda and a.get("oda_programi") and a["oda_programi"] != oda:
            continue
        if yapi == "celik" and a.get("yapi_turu", "prefabrik") != "celik":
            continue
        if yapi != "celik" and a.get("yapi_turu", "prefabrik") == "celik":
            continue                                                   # İE-08: yapı türü "çelik" denmedikçe çelik aday sunulmaz (prefabrik akışı değişmez; geometri hakemi 12.10)
        if yapi == "prefabrik" and a.get("yapi_turu", "prefabrik") != "prefabrik":
            continue
        if kat and a.get("kat") and int(a["kat"]) != int(kat):        # İE-08: "tek kat / çift kat" söylendiyse kat süzgeci (İE-07 kat kuralı gibi)
            continue
        km2 = _f(a.get("katalog_m2"))
        if alan is not None:
            if km2 is None or abs(km2 - alan) > tolerans * alan:
                continue
        elif nx is not None:
            g = (a.get("ozet") or {}).get("grid") or {}
            if abs(float(g.get("x_pano") or 0) - nx) > 0.5 or abs(float(g.get("y_pano") or 0) - ny) > 0.5:
                continue
        else:
            continue
        out.append(a)
    return out


YAKIN_EN_COK = 0.50          # D-172: tam uyan plan yoksa en yakın planlar; m² farkı bundan büyükse sunulmaz (talep PortatifEv'e iletilir)


def yakin_adaylar(katalog, ts: dict, n: int = EN_COK_GORSEL) -> list[dict]:
    """D-172 (bayi deneyimi tur 2, S04 ve S14): m² yazılı, ±%10 içinde plan yok. Aynı oda programının (ve yapı türü, kat süzgecinin)
    görünür adaylarından m²'ye en yakın n plan; fark %50'den büyükse alınmaz. Eskiden bot dış ölçüyü soruyordu ve cevap çıkmaza
    gidiyordu ("hazır yerleşim şablonu yok")."""
    alan = _f(ts.get("alan_m2"))
    if alan is None or alan <= 0 or not ts.get("oda_programi"):
        return []
    genis = uygun_adaylar(katalog, {**ts, "pano": None}, tolerans=YAKIN_EN_COK)
    genis.sort(key=lambda a: (abs((_f(a.get("katalog_m2")) or 0) - alan), str(a["kod"])))
    return tek_plan(genis)[:n]


def puanla(adaylar: list[dict], ts: dict, gercek_veranda: bool = False) -> list[dict]:
    """Sabit ağırlıkla puan; her adayda hesap satırı. Sıralama puana, eşitlikte alan yakınlığına göre. `gercek_veranda` (İE-50): "verandalı"
    istenince 1,8 m² sundurmalı ev verandalı sayılmaz (canlı, 27 Aralık 2026 02:24: ilk kart sundurmalı evdi)."""
    alan = _f(ts.get("alan_m2"))
    oncelik = ts.get("oncelik")
    veranda_ist = bool((ts.get("veranda") or {}).get("istiyor"))
    W = AGIRLIKLAR
    if oncelik == "butce":
        hedef = min((_f(a.get("kapali_m2")) for a in adaylar if _f(a.get("kapali_m2")) is not None), default=None)
        ikramiye = lambda a: _f(a.get("kapali_m2")) == hedef
    elif oncelik == "yasam":
        salon = lambda a: max((_f(v) or 0) for k, v in ((a.get("ozet") or {}).get("odalar") or {}).items()
                              if any(x in k.upper() for x in ("SALON", "YASAM", "YAŞAM", "OTURMA"))) if (a.get("ozet") or {}).get("odalar") else 0
        hedef = max((salon(a) for a in adaylar), default=None)
        ikramiye = lambda a: salon(a) == hedef
    elif oncelik == "montaj":
        hedef = min((int((a.get("ozet") or {}).get("pano") or 10**6) for a in adaylar), default=None)
        ikramiye = lambda a: int((a.get("ozet") or {}).get("pano") or 10**6) == hedef
    else:
        ikramiye = lambda a: False
    sonuc = []
    for a in adaylar:
        puan, hesap = 100.0, []
        km2 = _f(a.get("katalog_m2"))
        if alan is not None and km2 is not None and alan > 0:
            fark = abs(km2 - alan) / alan * 100
            kes = min(W["alan_puan_basi_yuzde"] * fark, W["alan_en_cok_kesinti"])
            puan -= kes
            if round(kes) > 0:                                  # BK-09 M3: sıfır kesinti bayiye yazılmaz ("%0 → −0"); puan aynı
                fs = f"{fark:.0f}" if round(fark) >= 1 else f"{fark:.1f}".replace(".", ",")      # %0,3 → −1 (yuvarlanmış "%0" değil)
                hesap.append(f"alan farkı %{fs} → −{kes:.0f}")
        if veranda_ist and (not (_f(a.get("veranda_m2")) or 0) > 0 or (gercek_veranda and acik_alan_adi(a) != "veranda")):
            puan -= W["veranda_yok"]; hesap.append(f"veranda yok → −{W['veranda_yok']:.0f}")
        if oncelik in ONCELIKLER and ikramiye(a):
            puan += W["oncelik_ikramiyesi"]; hesap.append(f"{ONCELIKLER[oncelik]} önceliği → +{W['oncelik_ikramiyesi']:.0f}")
        sonuc.append({**a, "puan": int(round(max(0.0, min(100.0, puan)))), "hesap": "; ".join(hesap) or "kesinti yok"})
    sonuc.sort(key=lambda a: (-a["puan"], abs((_f(a.get("katalog_m2")) or 0) - (alan or 0)), str(a["kod"])))
    for i, a in enumerate(sonuc, 1):
        a["sira"] = i
    return sonuc


def celik_seti_mi(adaylar: list[dict]) -> bool:
    """Adayların hepsi çelik mi (İE-08: çelikte öncelik sorusu hiç sorulmaz — Lokman, 12 Ekim 2026)."""
    return bool(adaylar) and all(a.get("yapi_turu") == "celik" for a in adaylar)


def tek_plan(adaylar: list[dict]) -> list[dict]:
    """İE-25 (Lokman, 1.11.2026: çatı plan seçildikten sonra, elimizdeki modellerle): alan setinde her plan bir kez. Banka modelinin
    çatı varyantları (Ç8801K, Ç8801L) listeden çıkar; taban model seçilince çatı setinde gelir. Tabanı listede olmayan varyant kalır
    (yeni plan setinin banka süzgeciyle aynı ilke, `karar.plan_sonucu`)."""
    varyant = {str(v).upper() for a in adaylar for v in (a.get("varyantlar") or [])}
    return [a for a in adaylar if str(a["kod"]).upper() not in varyant]


def cati_seti(adaylar: list[dict]) -> list[dict]:
    """Katalog modelinin çatı seçenekleri (katalog çatısı, K, L …) numaralı, puansız (İE-05 devir §3.1 kural 5)."""
    out = []
    for i, a in enumerate(adaylar, 1):
        out.append({**a, "sira": i, "puan": None, "hesap": ""})
    return out


def set_kaydi(kaynak_mesaj_id: str, siralanmis: list[dict], ts: dict, tur: str = "alan") -> dict:
    """Konuşma durumuna ve secenek_setleri tablosuna yazılan set (şablon yolu ve büyük alanlar hariç). tur: alan | cati_varyanti."""
    return {"id": set_id(kaynak_mesaj_id), "durum": "acik", "kaynak_mesaj_id": kaynak_mesaj_id, "tur": tur,
            "oncelik": ts.get("oncelik"), "agirliklar": dict(AGIRLIKLAR),
            "adaylar": [{**{k: a.get(k) for k in ("kod", "sira", "puan", "hesap", "referans_model", "oda_programi", "katalog_m2",
                                                    "kapali_m2", "veranda_m2", "durum", "gorsel", "motor", "tanim", "gosterim", "sunum", "yapi_turu", "kat")
                            if k in a},
                         **({"acik_alan": acik_alan_adi(a)} if acik_alan_adi(a) != "veranda" else {})}     # set kaydında `ozet` yok: ad buradan okunur
                        for a in siralanmis[:EN_COK_SUNUM]]}


def gosterim(a: dict) -> str:
    return str(a.get("gosterim") or a["kod"])


def kisa_ad(a: dict) -> str:
    """Liste satırı başlığı (≤24): 'P9401 · 94 m²'."""
    m2 = a.get("katalog_m2")
    g = gosterim(a)
    return f"{g} · {m2:g} m²"[:24] if isinstance(m2, (int, float)) else (f"{g} · {m2} m²"[:24] if m2 is not None else g[:24])


# Lokman, 14 Kasım 2026 13:08:54 UTC kartı "Kendi adıyla yazılsın" (D-87): açık alan planda sundurma ya da giriş adını taşıyorsa
# seçenek satırı ve mesajı "veranda" yerine o adı yazar (PA-27 ve KT-11 sundurma, KT-09 giriş). Öteki evlerde metin aynı kalır.
ACIK_ALAN_ADLARI = ("sundurma", "giriş")


def _kucuk(s) -> str:
    return str(s).replace("İ", "i").replace("I", "ı").lower().strip()


def acik_alan_adi(a: dict) -> str:
    """Açık alanın bayiye yazılan adı: kayıttaki `acik_alan` (set kaydı), yoksa planın odaları içinde `veranda_m2`'ye eşit tek alanın adı
    sundurma ya da giriş ise o; başka her durumda "veranda" (toplam, adı başka ya da odalar yok)."""
    if a.get("acik_alan"):
        return str(a["acik_alan"])
    v = _f(a.get("veranda_m2"))
    if not v:
        return "veranda"
    adlar = [_kucuk(ad) for ad, m2 in ((a.get("ozet") or {}).get("odalar") or {}).items() if _f(m2) == v]
    return next((ad for ad in adlar if ad in ACIK_ALAN_ADLARI), "veranda")


def aciklama(a: dict) -> str:
    """Liste satırı açıklaması (≤72): oda programı, kapalı alan, veranda (sundurma, giriş). D-172: puan bayiye yazılmaz."""
    p = [a.get("oda_programi") or ""]
    if a.get("kapali_m2") is not None:
        p.append(f"kapalı {a['kapali_m2']} m²")
    p.append(f"{acik_alan_adi(a)} {a['veranda_m2']} m²" if (_f(a.get("veranda_m2")) or 0) > 0 else "verandasız")
    return " · ".join(x for x in p if x)[:72]


def cati_mesaji(siralanmis: list[dict], referans: dict, bas: str | None = None) -> str:
    """Çatı seçenek mesajı (tek görselde üç çatı; plan aynı): 'Ç8801 için üç çatı seçeneği: 1 katalog çatısı, 2 K, 3 L…'.
    İE-37: prefabrik evde ilk satır "evin çatısı"; örnek yazı varyantın kodu ("PA-06-K olsun"): prefabrikte "çatı K olsun" okunmaz.
    İE-42 (D-94): plan onayından sonra sunulan sette ilk cümle `bas` ("Planınız onaylandı (r01). Şimdi çatıyı seçin. …"); liste aynı."""
    g = gosterim(referans); m2 = referans.get("katalog_m2"); oda = referans.get("oda_programi") or ""
    prefabrik = referans.get("motor") != "genel" and referans.get("yapi_turu", "prefabrik") != "celik"
    satirlar = []
    for a in siralanmis:
        ca = (a.get("sunum") or {}).get("cati_adi") or ""
        etiket = ("evin çatısı" if prefabrik else "katalog çatısı") if str(a["kod"]).upper() == str(referans["kod"]).upper() \
            else f"çatı {gosterim(a)[-1]}"
        satirlar.append(f"{a['sira']}. {gosterim(a)} · {etiket}" + (f" ({ca})" if ca else ""))
    ornek = next((gosterim(a) for a in siralanmis if str(a["kod"]).upper() != str(referans["kod"]).upper()), g) if prefabrik else ""
    ilk = bas or (f"{g} için {len(siralanmis)} çatı seçeneği. Plan {'üçünde' if len(siralanmis) == 3 else 'hepsinde'} aynı"
                  + (f" ({m2:g} m², {oda})" if isinstance(m2, (int, float)) else "") + "; fark çatıda.")
    govde = (ilk + "\n\n" + "\n".join(satirlar)
             + (f"\n\nBirini seçin ya da yazın (örn. \"{ornek} olsun\")." if prefabrik else "\n\nBirini seçin ya da yazın (örn. \"çatı K olsun\")."))
    return govde[:1024]


def oda_adi(oda: str | None) -> str:
    """Bayiye giden oda programı yazısı. Tur 3 (S28): "1+0" bayinin dilinde "tek oda"dır."""
    oda = str(oda or "").strip()
    return "tek oda" if oda in ("1+0", "0+1") else oda


def _m2_yazi(x) -> str:
    """Bayiye giden m²: bir ondalık, virgülle; tamsayı ondalıksız (60.6 → "60,6", 9.32 → "9,3", 88.0 → "88")."""
    v = _f(x)
    if v is None:
        return str(x)
    return f"{round(v, 1):g}".replace(".", ",")


def mesaj_metni(siralanmis: list[dict], ts: dict, gerekli: int = GEREKEN_ADAY, yakin: bool = False, ilk: str = "") -> str:
    """Seçenek mesajının gövdesi: ilk üç plan alanıyla. D-172 (bayi deneyimi tur 2; Lokman, kart 28 Kasım 2026 21:12:17 UTC "Altısı da
    olsun"): puan, hesap satırı, "katalog", "Kurallardan geçen" ve "doğrulanmış aday … (hedef 3)" bayiye yazılmaz; sıra ve puan
    kayıtta aynı (`puanla`). `ilk`: çağıranın yazdığı ilk cümle. `yakin`: talebin m²'sine ±%10 içinde plan yok, aynı oda programının en yakın planları sunuluyor."""
    n = len(siralanmis)
    satirlar = []
    for a in siralanmis[:EN_COK_GORSEL]:
        ek = []
        if a.get("kapali_m2") is not None:
            ek.append(f"kapalı {_m2_yazi(a['kapali_m2'])} m²")
        if (_f(a.get("veranda_m2")) or 0) > 0:
            ek.append(f"{acik_alan_adi(a)} {_m2_yazi(a['veranda_m2'])} m²")
        satirlar.append(f"{a['sira']}. {gosterim(a)} · {_m2_yazi(a.get('katalog_m2'))} m²" + (f" ({', '.join(ek)})" if ek else ""))
    oda = oda_adi(ts.get("oda_programi"))
    celik = " çelik" if ts.get("yapi_turu") == "celik" else ""
    if ts.get("olcu_yazisi") and _f(ts.get("alan_m2")) is not None:     # tur 3 (S27): dış ölçüden gelen m² ölçüyle yazılır
        bas = f"{ts['olcu_yazisi']} ({_m2_yazi(ts['alan_m2'])} m²) {oda}{celik}".strip()
    else:
        bas = (f"{ts.get('alan_m2'):g} m² civarı {oda}{celik}".strip() if _f(ts.get("alan_m2")) is not None
               else (f"{oda}{celik}".strip() or "talebiniz"))
    onc = f" Öncelik: {ONCELIKLER.get(ts.get('oncelik'), 'belirtilmedi')}." if ts.get("oncelik") in ONCELIKLER else ""
    if ilk:                                    # İE-50: "Daha küçük 2+1 evler aşağıda." gibi hazır ilk cümle (`karar._baska_evler`)
        govde = ilk
    elif yakin:
        k = min(n, EN_COK_GORSEL)          # tek plan: "En yakın 4+1 plan aşağıda."; birden çok: "En yakın 1+1 planlar aşağıda."
        govde = f"{bas} için tam uyan plan yok. " + (f"En yakın {oda} plan aşağıda." if k == 1 else f"En yakın {oda} planlar aşağıda.")
    elif not n:
        govde = f"{bas} için bugün plan yok."
    else:
        govde = f"{bas} için {n} plan var.{onc}" + (f" İlk {EN_COK_GORSEL} plan:" if n > EN_COK_GORSEL else "")
    if satirlar:
        ornek = gosterim(siralanmis[0])      # BK-09 M2: örnek listedeki ilk aday; İE-36: prefabrikte de (sabit "P9401" setin dışındaydı)
        govde += "\n\n" + "\n".join(satirlar) + f"\n\nPlanın düğmesine basın ya da kodunu yazın (örn. \"{ornek}\")."
    return govde[:1024]
