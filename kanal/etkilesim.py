"""İE-04 · Gelen buton ve liste cevaplarının çözümü (kanal v1.3).

Kimlik dilbilgisi (docs/is_emirleri/IE-04-mesaj-katmani.md): s:<set>:<kod> seçim · o:<is_emri_no>:<rev> onay ·
r:<is_emri_no>:<rev> revizyon isteği · q:<alan>:<deger> bekleyen sorunun kısa cevabı · c:<iz>:d|z çizim okumasının teyidi (İE-20:
Doğru / Düzelt; <iz> konuşmadaki `cizim_okuma.iz`) · y:<iz>:prefabrik|celik yapı tipi (İE-20 PR-6: talep formundan önce iki düğme;
<iz> sorunun gittiği mesajın izi, durum tutmaz) · t:<is_emri_no>:<rev> teklif iste · d:<is_emri_no>:<rev> değiştir ·
g:<is_emri_no>-r<rev>:plan|cati|ozellik|standart onaydan sonraki adım (İE-50, D-277; kanal/standart_adimi.py).

Kural: görünen başlık metni tek başına seçim kimliği sayılmaz. Kimlik çözülür; cevabın verildiği giden mesaj (context_id →
giden satırı) bulunabiliyorsa kimliğin o mesajın butonları arasında olduğu doğrulanır; sonra güncellik denetlenir. Güncel
değilse hiçbir durum değişmez, bayiye eski buton olduğu ve güncel durumun ne olduğu söylenir. Geçerli kimlik LLM çağrılmadan
deterministik bir Talep'e çevrilir. Serbest metin bu dosyaya girmez (LLM yolu değişmez).
"""
from __future__ import annotations
import re

BUTON_ID = re.compile(r"^(s|o|r|q|c|y|t|d|g):([^:]{1,120}):([^:]{1,60})$")
YAPI_TIPI = {"prefabrik": "prefabrik", "celik": "çelik"}       # y:<iz>:<deger> → bayinin sözü gibi okunan metin
ADIMLAR = {"cati": "çatı", "ozellik": "özellikler"}      # g:<plan>:<adım> (İE-50)
KISA_CEVAP = {  # q:<alan>:<deger> → kural katmanının okuyacağı metin
    "pencere_islem": {"degistir": "değiştir", "ekle": "ekle"},
    "yeni_mi_degisiklik": {"yeni": "yeni", "degisiklik": "değişiklik"},
    "okuma": {"1": "1", "2": "2", "0": "hiçbiri"},        # İE-08 PR-2b: çelik pencere okuması "1 / 2 / Hiçbiri"
    # BK-29 PR-2 (pano 201, 210): prefabrik oda sorusu ("seçenek <n>"; yalnız numara oda adındaki numarayla karışır) ve pencere sorusu
    "pencere_mahal": {str(i): f"seçenek {i}" for i in range(1, 11)},
    "pencere_secim": {"0": "hiçbiri", **{str(i): str(i) for i in range(1, 11)}},
    # BK-88 (D-163, kart 28 Kasım 2026 06:00:14 "Yarım pano, duvarı sorsun"): etiketli plan komutunda "Hangi duvar?"
    "etiket_duvar": {"sol": "sol", "sag": "sağ", "on": "ön", "arka": "arka"},
}


def mesaj_kimlikleri(satir: dict | None) -> set[str]:
    """Bir giden satırın (hosting biçimi) taşıdığı buton, liste satırı ve kart düğmesi kimlikleri."""
    if not satir or satir.get("kind") != "interactive":
        return set()
    i = satir.get("interactive") or {}
    a = i.get("action") or {}
    ids = {str(b.get("id") or (b.get("reply") or {}).get("id")) for b in (a.get("buttons") or []) if isinstance(b, dict)}   # Meta biçimi: {type: reply, reply: {id, title}}
    for sec in a.get("sections") or []:
        for r in (sec.get("rows") or []):
            if isinstance(r, dict):
                ids.add(str(r.get("id")))
    for k in a.get("cards") or []:                   # İE-51: kayan resim kartlarının düğmeleri
        for b in (((k or {}).get("action") or {}).get("buttons") or []):
            if isinstance(b, dict):
                ids.add(str((b.get("quick_reply") or {}).get("id")))
    return ids


def _talep(niyet: str, ozet: str, **alan) -> dict:
    return {"niyet": niyet, "guven": "yuksek", "ozet": ozet, **alan}


def coz(gelen: dict, d: dict | None, giden_bul=None) -> dict:
    """reply_id çözümü. Dönen sözlük:
      {"gecerli": True, "tur": secim|onay|revize|soru, "talep": {...}, "metin": str, "kimlik": str, "not": str}
      {"gecerli": False, "kimlik": str, "neden": str, "mesaj": bayiye gidecek metin}
    d: işten önceki konuşma durumu. giden_bul(context_id) → giden satırın hosting biçimi (satir) ya da None."""
    d = d or {}
    kimlik = str(gelen.get("reply_id") or "").strip()
    m = BUTON_ID.match(kimlik)
    if not m:
        return {"gecerli": False, "kimlik": kimlik, "neden": "kimlik çözülemedi",
                "mesaj": "Bu butonu tanıyamadım; isteğinizi yazarak iletirseniz devam ederim."}
    tur, a, b = m.group(1), m.group(2), m.group(3)
    # Cevap hangi mesaja verildi: kimlik o mesajın butonları arasında olmalı (varsa)
    ctx = gelen.get("context_id")
    if ctx and giden_bul is not None:
        satir = giden_bul(ctx)
        if satir is not None and kimlik not in mesaj_kimlikleri(satir):
            return {"gecerli": False, "kimlik": kimlik, "neden": "kimlik cevaplanan mesajın butonlarında yok",
                    "mesaj": "Bu cevabı hangi mesaja verdiğinizi doğrulayamadım; isteğinizi yazarak iletirseniz devam ederim."}
    ie = d.get("son_is_emri") or {}
    guncel = (str(ie.get("is_emri_no") or ""), int(ie.get("revizyon") or 0))
    st = d.get("secenek_seti") or {}
    if tur == "s":
        if st.get("id") != a or st.get("durum") != "acik":
            if st.get("id") == a and st.get("durum") == "secildi":
                secilen = next((x for x in st.get("adaylar") or [] if x.get("kod") == st.get("secilen_kod")), {})
                ad = secilen.get("gosterim") or st.get("secilen_kod")          # BK-10: üretilen planın iç kodu (YENI-…) bayiye yazılmaz
                neden, mesaj = "set zaten seçilmiş", (f"Bu seçenek listesinden {ad} zaten seçildi. "
                                                      + (f"Güncel plan {guncel[0]} r{guncel[1]:02d}. " if guncel[0] else "") + "Değişiklik isterseniz yazın.")
            elif st.get("durum") == "acik":
                neden, mesaj = "eski seçenek seti", "Bu butonlar eski bir seçenek listesine ait; güncel listeyi az önce gönderdim, oradan seçin ya da kodu yazın."
            else:
                neden, mesaj = "açık seçenek seti yok", ("Bu seçenek listesi artık geçerli değil. "
                                                      + (f"Güncel plan {guncel[0]} r{guncel[1]:02d}. " if guncel[0] else "") + "Yeni seçenek için talebinizi yazın.")
            return {"gecerli": False, "kimlik": kimlik, "neden": neden, "mesaj": mesaj}
        if b not in {x.get("kod") for x in st.get("adaylar") or []}:
            return {"gecerli": False, "kimlik": kimlik, "neden": "kod sette yok", "mesaj": "Bu seçenek listede yok; listeden seçin ya da kodu yazın."}
        return {"gecerli": True, "tur": "secim", "kimlik": kimlik, "metin": f"{b} olsun",
                "talep": _talep("yeni_talep", f"{b} seçildi", katalog_kodu=b), "not": f"seçim butonu: {b}"}
    if tur in ("o", "r"):
        try:
            rev = int(b)
        except ValueError:
            rev = -1
        if (a, rev) != guncel or d.get("asama") != "onay_bekliyor":
            if guncel[0]:
                mesaj = (f"Bu buton {a} r{rev:02d} planına ait; güncel plan {guncel[0]} r{guncel[1]:02d}. "
                         + ("Güncel planı onaylamak ya da değiştirmek için onun mesajındaki butonları kullanın ya da yazın." if d.get("asama") == "onay_bekliyor"
                            else "Bu plan için onay beklenmiyor; isteğinizi yazın."))
            else:
                mesaj = f"Bu buton {a} r{rev:02d} planına ait; şu an açık bir plan yok. İsteğinizi yazın."
            return {"gecerli": False, "kimlik": kimlik, "neden": "eski revizyon butonu" if (a, rev) != guncel else "onay beklenmiyor", "mesaj": mesaj}
        if tur == "o":
            return {"gecerli": True, "tur": "onay", "kimlik": kimlik, "metin": "onaylıyorum",
                    "talep": _talep("onay", f"{a} r{rev:02d} onaylandı (buton)"), "not": f"onay butonu: {a} r{rev:02d}"}
        return {"gecerli": True, "tur": "revize", "kimlik": kimlik, "metin": "revize et",
                "talep": _talep("red", f"{a} r{rev:02d} için değişiklik istendi (buton)"), "not": f"revizyon butonu: {a} r{rev:02d}"}
    if tur in ("t", "d", "g"):                       # İE-50 (D-277): özetin düğmeleri ve geri dönülen adım
        import standart_adimi as SA
        import adim as AD
        st = SA.aktif(d)
        if tur == "g" and a == f"{guncel[0]}-r{guncel[1]:02d}" and AD.SECIM.match(b) and SA.prefabrik_mi(d) \
                and (b != "cati" and (b != "ozellik" or st is None)) and d.get("asama") in ("onay_bekliyor", "revizyon", "onaylandi"):
            return {"gecerli": True, "tur": "adim", "secim": b, "kimlik": kimlik, "metin": "değişiklik listesi",      # D-297: "Neyi değiştirelim?"
                    "talep": _talep("diger", f"listeden seçim: {b}"), "not": f"liste seçimi: {b}"}
        eski = (a != f"{guncel[0]}-r{guncel[1]:02d}") if tur == "g" else (a, b) != (guncel[0], str(guncel[1]))
        if st is None or eski or (tur != "g" and st.get("durum") == "form") or (tur == "g" and b not in ADIMLAR):
            return {"gecerli": False, "kimlik": kimlik, "neden": "eski adım düğmesi",
                    "mesaj": "Bu düğme eski bir mesaja ait. " + (f"Güncel plan {guncel[0]} r{guncel[1]:02d}. " if guncel[0] else "")
                             + "Son mesajdaki düğmeleri kullanın ya da isteğinizi yazın."}
        if tur == "t":
            return {"gecerli": True, "tur": "teklif", "kimlik": kimlik, "metin": "teklif istiyorum",
                    "talep": _talep("onay", f"{a} r{guncel[1]:02d} için teklif istendi (buton)"), "not": f"teklif iste butonu: {a} r{guncel[1]:02d}"}
        if tur == "d":
            return {"gecerli": True, "tur": "degistir", "kimlik": kimlik, "metin": "değiştir",
                    "talep": _talep("diger", "özette değişiklik istendi (buton)"), "not": "özet butonu: değiştir"}
        return {"gecerli": True, "tur": "adim", "secim": b, "kimlik": kimlik, "metin": ADIMLAR[b],
                "talep": _talep("diger", f"özette değişecek adım: {ADIMLAR[b]} (buton)"), "not": f"adım butonu: {b}"}
    if tur == "y":                                   # İE-20 PR-6: yapı tipi düğmesi; bayi "prefabrik" ya da "çelik" yazmış gibi yeni talep
        if b not in YAPI_TIPI:
            return {"gecerli": False, "kimlik": kimlik, "neden": "bilinmeyen yapı tipi", "mesaj": "Bu cevabı tanıyamadım; lütfen yazarak cevaplayın."}
        import standart_adimi as SA
        adimda = (SA.aktif(d) or {}).get("durum") in ("form", "ozet")            # İE-50: Standartlar formu ya da özet beklerken plan açık sayılır
        if guncel[0] and (adimda or d.get("asama") in ("onay_bekliyor", "revizyon")):       # İE-53 (Lokman'ın denemesi, 26 Aralık 2026): açık
            # plan düğmeyle kapanmaz; yalnız seçilen tipin formu gider (`worker.isle`), yeni talebi formun kendisi açar
            return {"gecerli": True, "tur": "yapi_form", "secim": b, "kimlik": kimlik, "metin": YAPI_TIPI[b], "talep": None,
                    "not": f"yapı tipi düğmesi: {b} (açık plan durur)"}
        return {"gecerli": True, "tur": "yapi", "secim": b, "kimlik": kimlik, "metin": YAPI_TIPI[b],
                "talep": _talep("yeni_talep", f"Yapı tipi: {YAPI_TIPI[b]}", yapi_turu=b), "not": f"yapı tipi düğmesi: {b}"}
    if tur == "c":                                   # İE-20: çizim okumasının teyidi
        co = d.get("cizim_okuma") or {}
        if b not in ("d", "z"):
            return {"gecerli": False, "kimlik": kimlik, "neden": "bilinmeyen çizim cevabı", "mesaj": "Bu cevabı tanıyamadım; lütfen yazarak cevaplayın."}
        if co.get("iz") != a or co.get("durum") not in (("teyit", "duzeltme") if b == "d" else ("teyit", "soru", "duzeltme")):
            neden = "eski çizim okuması" if co.get("iz") != a else f"çizim okuması {co.get('durum')}"
            mesaj = ("Bu düğme çiziminizin daha önceki bir okumasına ait; güncel okumayı az önce gönderdim, oradan cevaplayın ya da yazın."
                     if co.get("iz") != a and co.get("durum") in ("teyit", "soru", "duzeltme") else
                     "Bu çizim okuması artık açık değil" + (f"; güncel plan {guncel[0]} r{guncel[1]:02d}" if guncel[0] else "") + ". İsteğinizi yazın.")
            return {"gecerli": False, "kimlik": kimlik, "neden": neden, "mesaj": mesaj}
        if b == "d":
            return {"gecerli": True, "tur": "cizim", "secim": "d", "kimlik": kimlik, "metin": "doğru",
                    "talep": _talep("onay", "çizim okuması doğru (buton)"), "not": "çizim teyit butonu: doğru"}
        return {"gecerli": True, "tur": "cizim", "secim": "z", "kimlik": kimlik, "metin": "düzelt",
                "talep": _talep("diger", "çizim okuması düzeltilecek (buton)"), "not": "çizim teyit butonu: düzelt"}
    # q: bekleyen sorunun kısa cevabı
    if d.get("son_soru_alani") != a:
        return {"gecerli": False, "kimlik": kimlik, "neden": "soru artık askıda değil",
                "mesaj": "Bu buton cevaplanmış ya da kapanmış bir soruya ait; güncel isteğinizi yazın."}
    if a == "oda_programi" and re.fullmatch(r"[1-5]\+[01]", b):                # İE-50: "Kaç odalı ev gerekiyor?" düğmesi
        return {"gecerli": True, "tur": "soru", "kimlik": kimlik, "metin": b, "talep": _talep("yeni_talep", f"{b} ev", oda_programi=b),
                "not": f"soru butonu: {a} = {b}"}
    metin = KISA_CEVAP.get(a, {}).get(b)
    if metin is None:
        return {"gecerli": False, "kimlik": kimlik, "neden": "bilinmeyen kısa cevap", "mesaj": "Bu cevabı tanıyamadım; lütfen yazarak cevaplayın."}
    return {"gecerli": True, "tur": "soru", "kimlik": kimlik, "metin": metin,
            "talep": _talep("diger", f"kısa cevap: {metin}"), "not": f"soru butonu: {a} = {b}"}
