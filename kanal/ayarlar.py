"""İE-06 · Kanal ayarları: /opt/portman/data/settings.json (hosting'teki settings.json'un yerine; aynı anahtarlar).
Webhook, ajan, gönderici ve panel her turda yeniden okur; Lokman vps/ayar.sh ile değiştirir. Sır içermez (anahtarlar /etc/portman'da)."""
from __future__ import annotations

import json
import os
from pathlib import Path

DOSYA = "settings.json"
VARSAYILAN = {
    "enabled": False,                 # ana anahtar: false → webhook sahiplenmez, gönderici göndermez, ajan iş almaz
    "enabled_at": 0,                  # bundan eski mesajlar sahiplenilmez
    "dry_run": True,                  # true → giden satırlar gönderilmez (sonradan da gönderilmez)
    "mode": "patron",                 # patron | kayitli | hepsi
    "llm": {"backend": "anthropic", "model": "claude-opus-5-5", "timeout_s": 60},
    "patron_teknik_not": False,
    "mesaj_katmani": True,
    "ucb_taban_url": None,
    "kayitsiz_cevap": "Bu hat PortatifEv bayileri için Portman planlama hattıdır. Kayıtlı bayi değilseniz lütfen PortatifEv ofisiyle görüşün.",
    # İE-07: Meta onaylı şablon adları (WhatsApp Manager'da onaylanınca Lokman ayar.sh ile girer; None = tanımsız → satır 'sablon_yok')
    "sablon_patron_bildirim": None,       # Patron'a: "[bayi kodu] kodlu bayinin [iş no] numaralı talebi sizi bekliyor" (url düğmesi)
    "sablon_bayi_dosyalar_hazir": None,   # bayiye: "Merhaba [hitap], [iş no] numaralı projenizin dosyaları hazır" (hızlı yanıt)
    # İE-08 8b (docs/kanal/2026-10-14_Meta_sablon_basvurusu_8b.md): mühendis bildirimi ve hatırlatması, bayiye karşılama ve bilgi hazır
    "sablon_muhendis_kontrol": None,      # mühendise: "[iş no] numaralı işin [rNN] revizyonu … teknik kontrolünüzü bekliyor" (hızlı yanıt Gönder)
    "sablon_muhendis_hatirlatma": None,   # mühendise: "Hatırlatma: [iş no] … [saat] saattir sizi bekliyor" (hızlı yanıt Gönder)
    "sablon_bayi_karsilama": None,        # bayiye (panelden, hiç yazmamış karta): "Merhaba [hitap], Portman bayi kaydınız onaylandı…" (Nasıl çalışır?)
    "sablon_bayi_bilgi_hazir": None,      # bayiye (panelden): "Merhaba [hitap], talebinizle ilgili bilgi hazır…" (Bilgiyi gönder)
    "sablon_dil": "tr",                   # şablonların Meta'daki dil kodu
    # İE-14 (D-18; r3): uyan çelik model yoksa yeni plan (program → bankadan uyarlama → çözücü; LLM koordinat yazmaz). Yapısal talepte LLM
    # çağrısı yok; tanınmayan serbest istek için 1, sığmayan programda en son en çok `en_cok_cagri` (ücretli). Kapalıyken bugünkü davranış.
    "plan_uretimi": {"acik": False, "model": "claude-opus-5-5", "effort": "low", "en_cok_cagri": 2, "timeout_s": 60},
    # İE-14 r3 (P4): çelik banka modelinin revizyonunda LLM-önce okuma. `mod`: "kapali" (kural okuması, celik_okuma) · "golge" (kural karar
    # verir; LLM aynı mesajı gölgede okur, iki okuma okuma_kiyaslari'na yazılır; mesaj başına 1 ücretli çağrı) · "acik" (LLM-önce karar).
    # Geriye uyum: `acik: true` ve `mod` yoksa "acik".
    "llm_once_revizyon": {"acik": False, "model": "claude-opus-5-5", "effort": "low", "timeout_s": 60},   # `mod` yok = kapali (inceleme C5)
    # İE-23 PR-2a: banka modelinde oda büyütme / küçültme (LLM-önce yol `llm_once_revizyon.mod = "acik"` iken; ek çağrı yok, aynı okuma
    # kimlikten oda tablosuyla). Kod uygular (beyin/tanim_germe.py), hakem karar verir; geçmeyen istek gerekçesiyle bayiye yazılır, plan
    # aynen kalır. Kapalıyken bugünkü okuma (oda büyütme "otomatik uygulayamadım").
    "banka_germe": {"acik": False},
    # İE-20: bayinin plan resmi, el çizimi ya da PDF'i okunur (LLM yalnız okur; çizim başına 1, her düzeltme 1 ücretli çağrı); okunan
    # bayiye [Doğru] [Düzelt] ile gösterilir. `bekle_sn`: gönderici dosyayı indirene kadar ajanın beklediği en uzun süre. Kapalıyken bugünkü
    # cevap ("yalnız yazılı talepleri işleyebiliyorum").
    "gorsel_okuma": {"acik": False, "model": "claude-opus-5-5", "effort": "medium", "timeout_s": 180, "max_tokens": 8000, "bekle_sn": 60,
                     "ikinci_bakis": False,    # BK-71 (D-145): kod soru çıkarınca çizime ikinci bakış (+1 çağrı)
                     "okuma_sayisi": 1},       # BK-72 (D-150): çizim kaç kez okunur; çoğunluğu kod seçer (n − 1 çağrı daha)
    # İE-20 PR-2: talep formu ve revizyon formu (WhatsApp Flow, uç noktasız; kanal/formlar/). Meta'da kurulan formların kimlikleri
    # (`talep_flow_id`, `revizyon_flow_id`; rakam). `taslak`: true iken form yayımlanmamış (taslak) kipte gönderilir, yalnız WhatsApp
    # Manager'daki test numaralarında açılır. Kapalıyken (ya da kimlik yokken) bugünkü metin; gelen form cevabı her durumda LLM'siz işlenir.
    # İE-20 PR-6 (D-88): `prefabrik_flow_id` (varsayılanda yok; `vps/flow_taslak.py --form prefabrik` ile kurulan prefabrik talep formunun
    # kimliği) yazılınca yapı tipi bilinmeyen bayiye önce [Prefabrik] [Çelik] sorulur; prefabrik → o form, çelik → `talep_flow_id`.
    # Anahtar yokken davranış bugünküyle aynıdır.
    # İE-20 PR-8 (D-89): `talep2_flow_id` (varsayılanda yok; `vps/flow_taslak.py --form talep2` ile kurulan verandasız talep formunun kimliği)
    # yazılınca `talep_flow_id`'nin formu yerine o sunulur (veranda ayrıca sorulmaz). Anahtar yokken davranış bugünküyle aynıdır.
    # İE-20 PR-9 (D-93): `celik_flow_id` (varsayılanda yok; `vps/flow_taslak.py --form celik` ile kurulan çelik talep formunun kimliği)
    # yazılınca yapı tipi çelikken (açık taslak ya da bayi kartı) o form sunulur. Anahtar yokken davranış bugünküyle aynıdır.
    # İE-20 PR-12 (D-102): `celik2_flow_id` (varsayılanda yok; `vps/flow_taslak.py --form celik2` ile kurulan, trapez sac seçeneği olmayan
    # çelik talep formunun kimliği) yazılınca `celik_flow_id`'nin formu yerine o sunulur. Anahtar yokken davranış bugünküyle aynıdır.
    # D-148 (24 Kasım 2026): `standart_flow_id` (varsayılanda yok; `vps/flow_taslak.py --form standart` ile kurulan tek ekranlı standart
    # formunun kimliği) yazılınca bayi çizimi formsuz gönderdiğinde okumanın cevabıyla bu form gider. Anahtar yokken davranış aynıdır.
    "talep_formu": {"acik": False, "talep_flow_id": None, "revizyon_flow_id": None, "taslak": True},
    # İE-22: WhatsApp'tan bayi kaydı (kanal/kayit.py; LLM yok). Açıkken kartı hiç olmayan numaraya ad ve firma sorulur, Patron'a [Onayla]
    # [Reddet] gider; onayla kart açılır ve karşılama şablonu gider. `gunluk_en_cok`: 24 saatte açılan yeni talep tavanı (aşılırsa sabit
    # cevap). Kapalıyken bugünkü sabit cevap (kayitsiz_cevap).
    "bayi_kaydi": {"acik": False, "gunluk_en_cok": 10},
    # İE-39 PR-2 (D-90): havuz evinin açık planında bayinin "sağa yarım pano uzat" sözü koddan okunur (LLM ve ek çağrı yok); dış duvar
    # yarım pano (62,75 cm) kayar, "1 pano" 125,5 cm. Bugün sağ ve ön duvar; kural tutmazsa bayiye gerekçe gider. Kapalıyken bugünkü yol.
    "yarim_pano": {"acik": False},
    # İE-50 (D-277; Lokman, 25 Aralık 2026 07:17:41 UTC "Çatı seçiminden sonra, fiyattan önce"): prefabrik plan (ve çatı) onaylanınca
    # Standartlar formu, sonra özet, sonra teklif isteği (kanal/standart_adimi.py; LLM yok). Formun kimliği (`talep_formu.standart_flow_id`)
    # ve mesaj katmanı gerekir. Kapalıyken onaydan sonra bugünkü "Teklif aşamasına geçiliyor." cevabı.
    # `onay_kapisi` (Lokman, 26 Aralık 2026 20:34:42 UTC "en son bana veya mühendise gider"): "Teklif iste"den sonra plan önce Lokman'a gider
    # (kanal/onay_kapisi.py). Yalnız `true` yazılırsa açıktır; kapalıyken "teklif istiyor" bildirimi gider.
    "standart_adimi": {"acik": False},
    # İE-49 (D-276): gönderici cevap verilecek mesajı "okundu" yapar (mavi tik), iş sürerken "yazıyor" gösterir. Mesaj değildir, ücreti yoktur.
    "okundu_yaziyor": {"acik": False},
    # İE-49 (D-276): bayi arka arkaya yazdıysa her cevabın ilk satırı kendi mesajını alıntılar; tek mesajda alıntı yok.
    "alintili_cevap": {"acik": False},
    # İE-51 (D-279): plan ve çatı seçimi kayan resim kartlarıyla (kanal/kartlar.py). `taban_url`: kart resimlerinin https adresi
    # (https://<alan>/kart); `vps/kart_ac.sh` ikisini birlikte yazar. İsteğe bağlı `oran`: kart resminin eni ÷ boyu. Kapalıyken, adres
    # yokken ya da kart kurulamazsa bugünkü üçlü görsel ve düğmeler gider.
    "kayan_kart": {"acik": False, "taban_url": None},
    # İE-52 (D-280): plan onaylanınca bayiden arsanın konumu WhatsApp'ın kendi "Konum gönder" düğmesiyle istenir (kanal/konum.py); ev başına
    # bir ek mesaj. Kapalıyken istenmez; bayinin kendiliğinden gönderdiği konum yine kaydedilir.
    # `standart_adimi` (İE-50) açıksa konum onayda değil, "Teklif iste"den sonra istenir.
    "konum_isteme": {"acik": False},
    # İE-53: sohbet açılış soruları, "/" komutları ve aynı işlerin düz yazısı ("planlarım") LLM'siz cevaplanır (kanal/menu.py). Kapalıyken
    # bugünkü yoldan gider. Meta'daki metinleri `vps/menu_kur.py` yazar.
    "menu": {"acik": False},
    # D-288: "Portman Kullanım Kılavuzu"nun adresi (`vps/rehber_yayinla.sh` yazdırır). "Nasıl çalışır?" diyen ve ilk kez yazan bayiye
    # [Kılavuzu aç] düğmesi gider (bayi başına bir kez). Adres yokken kılavuz gitmez.
    "kilavuz": {"url": None},
}
ANAHTARLAR = tuple(VARSAYILAN)
SABLON_ANAHTARLARI = ("sablon_patron_bildirim", "sablon_bayi_dosyalar_hazir", "sablon_muhendis_kontrol", "sablon_muhendis_hatirlatma",
                      "sablon_bayi_karsilama", "sablon_bayi_bilgi_hazir")


def dosya(veri) -> Path:
    return Path(veri) / DOSYA


def oku(veri) -> dict:
    """Dosya yoksa ya da bozuksa varsayılanlar (enabled=false, dry_run=true: güvenli taraf)."""
    a = {k: (dict(v) if isinstance(v, dict) else v) for k, v in VARSAYILAN.items()}
    try:
        d = json.loads(dosya(veri).read_text(encoding="utf-8"))
    except Exception:
        return a
    if isinstance(d, dict):
        for k, v in d.items():
            if k in ("llm", "plan_uretimi", "llm_once_revizyon", "banka_germe", "gorsel_okuma", "talep_formu", "bayi_kaydi",
                     "yarim_pano", "standart_adimi", "okundu_yaziyor", "alintili_cevap", "kayan_kart", "konum_isteme", "menu",
                     "kilavuz") and isinstance(v, dict):
                a[k] = {**a[k], **v}
            else:
                a[k] = v
    return a


def acik_mi(ayar: dict, anahtar: str) -> bool:
    """`{"acik": true}` biçimli ayar açık mı. Başka biçim (elle yazılmış `true`) kapalı sayılır; hata yükselmez."""
    v = ayar.get(anahtar)
    return isinstance(v, dict) and v.get("acik") is True


def yaz(veri, anahtar: str, deger) -> dict:
    """Tek anahtarı değiştirir (atomik). Değer JSON olarak yorumlanır ('true', '5', '"metin"'); değilse metin."""
    p = dosya(veri)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    if not isinstance(d, dict):
        d = {}
    if anahtar.startswith("llm."):
        d.setdefault("llm", {})
        d["llm"][anahtar[4:]] = deger
    else:
        d[anahtar] = deger
    p.parent.mkdir(parents=True, exist_ok=True)
    gecici = p.with_suffix(".json.tmp")
    gecici.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(gecici, p)
    return oku(veri)


def deger_coz(metin: str):
    try:
        return json.loads(metin)
    except ValueError:
        return metin


MODLAR = ("patron", "kayitli", "hepsi")


def _sablon_kaliplari():
    """Şablon adı ve dil kalıpları kanal/meta_api.py ile aynı (gönderim anında da aynı kuralla denetlenir)."""
    import sys as _sys
    kok = str(Path(__file__).resolve().parent)
    if kok not in _sys.path:
        _sys.path.insert(0, kok)
    import meta_api as _M
    return _M.SABLON_AD_KALIBI, _M.SABLON_DIL_KALIBI
MANTIKSAL = ("enabled", "dry_run", "patron_teknik_not", "mesaj_katmani")
ACIK_BICIMLI = ("okundu_yaziyor", "alintili_cevap", "kayan_kart")   # İE-49, İE-51: değer {"acik": true} ya da {"acik": false}


def main(argv=None) -> int:
    """Komut satırı (vps/ayar.sh): `ayarlar.py [--veri DIZIN] oku` · `ayarlar.py [--veri DIZIN] yaz <anahtar> <değer>`.
    'enabled true' yazılınca enabled_at da şimdi olur (eski mesajlar sahiplenilmesin). Sır içermez."""
    import argparse
    import sys
    import time
    ap = argparse.ArgumentParser(description="Portman kanal ayarları (settings.json)")
    ap.add_argument("--veri", default=os.environ.get("PORTMAN_KANAL_DIR") or "/opt/portman/data")
    alt = ap.add_subparsers(dest="komut", required=True)
    alt.add_parser("oku")
    y = alt.add_parser("yaz"); y.add_argument("anahtar"); y.add_argument("deger")
    ns = ap.parse_args(argv)
    if ns.komut == "yaz":
        llm_alt = ns.anahtar[4:] if ns.anahtar.startswith("llm.") else None
        if ns.anahtar not in ANAHTARLAR and llm_alt not in VARSAYILAN["llm"]:
            print(f"DUR: bilinmeyen anahtar '{ns.anahtar}'. Geçerli: {', '.join(ANAHTARLAR)}, " + ", ".join("llm." + k for k in VARSAYILAN["llm"]), file=sys.stderr)
            return 1
        deger = deger_coz(ns.deger)
        if ns.anahtar in MANTIKSAL and not isinstance(deger, bool):
            print(f"DUR: {ns.anahtar} için değer true ya da false olmalı", file=sys.stderr); return 1
        if ns.anahtar in ACIK_BICIMLI and not (isinstance(deger, dict) and isinstance(deger.get("acik"), bool)):
            print(f"DUR: {ns.anahtar} için değer '{{\"acik\": true}}' ya da '{{\"acik\": false}}' olmalı", file=sys.stderr); return 1
        if ns.anahtar == "mode" and deger not in MODLAR:
            print(f"DUR: mode şunlardan biri olmalı: {', '.join(MODLAR)}", file=sys.stderr); return 1
        if ns.anahtar == "enabled_at" and not isinstance(deger, int):
            print("DUR: enabled_at tam sayı (epoch) olmalı", file=sys.stderr); return 1
        ad_kalibi, dil_kalibi = _sablon_kaliplari()
        if ns.anahtar in SABLON_ANAHTARLARI and deger is not None and not (isinstance(deger, str) and ad_kalibi.match(deger)):
            print(f"DUR: {ns.anahtar} Meta şablon adı olmalı (küçük harf, rakam, alt çizgi) ya da null", file=sys.stderr); return 1
        if ns.anahtar == "sablon_dil" and not (isinstance(deger, str) and dil_kalibi.match(deger)):
            print("DUR: sablon_dil 'tr' gibi bir dil kodu olmalı", file=sys.stderr); return 1
        yaz(ns.veri, ns.anahtar, deger)
        if ns.anahtar == "enabled" and deger is True:
            yaz(ns.veri, "enabled_at", int(time.time()))
        print(f"yazıldı: {ns.anahtar} = {json.dumps(deger, ensure_ascii=False)}" + (" (enabled_at = şimdi)" if ns.anahtar == "enabled" and deger is True else ""))
    print(json.dumps(oku(ns.veri), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
