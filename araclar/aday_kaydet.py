"""İE-04 / İE-08 · Aday kaydı: (prefabrik) İş Emri JSON → Motor koşumu → özet, şablon, bayi görseli ve kayıt satırı;
(çelik, `--motor genel`) Yapı Tanımı → genel motor koşumu → bayi görseli (aday kartı) ve kayıt satırı.

    python3 araclar/aday_kaydet.py <is_emri.json> --kod TEST01 --durum test --katalog-m2 94 [--referans P9401] [--kaynak "…"] [--not "…"]
                                   [--ayna x|y] [--test-dosyasi]
    python3 araclar/aday_kaydet.py <is_emri.json> --kod PA-04 --durum gecerli --karar D-80 --katalog-m2 80 [--referans PA-04] [--kaynak "…"]
    python3 araclar/aday_kaydet.py testler/kor/projeler/AP02/is_emri.json --kod PA-09 --gosterim PA-09 --referans PA-09 --durum gecerli \
                                   --karar D-87 --kart AP-02 --standart --havuz --kaynak "…"   (İE-38: proje kartı hakemi, standart, havuz dosyası)
    python3 araclar/aday_kaydet.py testler/havuz/is_emirleri/AP07_STD45.json --kod PA-28 … --karar D-91 --kart AP-07 \
                                   --standart-hal testler/havuz/is_emirleri/AP07.json --standart --havuz
                                   (D-91: dış duvardaki özel panoları standarda çekilmiş ev; hakemin standart hâl kipi, kaynak evin İş Emri'siyle)
    python3 araclar/aday_kaydet.py testler/havuz/is_emirleri/PA12_SILME.json --kod PA-30 … --karar D-92 --kart AP-11 \
                                   --silme-hali is_emri/adaylar/PA12.json --standart --havuz [--veranda-sozu "<Lokman'ın ev kartı, saatiyle>"]
                                   (BK-31: tek özel pano kuralının kısa parçası silinmiş ev; hakemin silme hâli kipi, kaynak evin İş Emri'siyle)
                                   [--buyume-sozu "<Lokman'ın ev sözü, saatiyle>"] (BK-31 PR-2: kalan özel pano tam ya da yarım panoya
                                   tamamlanmış, dış duvar dışarı kaymış ev; yalnız Lokman'ın o evdeki sözüyle)
                                   [--kesim-hatti on:17:770 --kesim-sozu "…"] [--uclu-h-sozu "…"] [--aciklik-sozu "…"] (BK-34: kısa parça
                                   içerideki hatta kesilmiş, köşe direği yerine üçlü H, yeniden dizilen duvarda açıklık kaymış; yalnız ev kartıyla)
    python3 araclar/aday_kaydet.py --motor genel --tanim modeller/C8801.json [--kod Ç8801] [--durum gecerli] [--referans Ç8801]
                                   [--varyantlar Ç8801K,Ç8801L] [--kat 1] [--musteri-projesi] [--kaynak "…"] [--not "…"] [--perspektifsiz]

Yazdıkları (prefabrik): is_emri/adaylar/<kod>.json (şablon; is_emri_no PM-ADAY-<kod>, revizyon 1), is_emri/adaylar/<kod>.png (bayi görseli),
beyin/veri/adaylar_prefabrik.json (İE-36; ya da --test-dosyasi ile adaylar_test.json) içinde <kod> satırı (varsa yenilenir); `--havuz` ile
beyin/veri/havuz/<kod>.json (İE-38, D-87: ev başına bir dosya).
Havuza giden kayıt (`--havuz`, durum gecerli / kosullu) önce havuz denetiminden geçer (D-112, BK-47; `araclar/havuz_denetimi.py`):
hata veren ev yazılmaz, uyarılar kaydın `kaynak.havuz_denetimi`'ne yazılır.
Özet Motor doğrulamasından gelir (oda alanları, pano, pencere, kapı, dış ölçü); kapalı alan = dış kutu − veranda (kutu içi).
Prefabrikte 'gecerli' yalnız Lokman'ın kararıyla verilir (`--karar D-NN`, dosyası KARARLAR/'da; İE-36, D-80: sekiz ev). Bayiye sunulma
yine K-A10 kabul kaydına bağlıdır: Katalog 'gecerli' prefabrik adayı yalnız kabul kümesinde açıkça varsa gösterir (IE-04-aday-teslimi.md).

Çelik (İE-08 Adım 8; D-08 madde 4, D-10): tanım `modeller/` altında durur (gömülmez; sha256 kayda yazılır), çizim `motor.genel.uret` ile
geçici klasörde koşar (perspektifli: aday kartında ön-sağ ve arka-sağ perspektif, VTK yoksa görünüşler), bayi görseli
`is_emri/adaylar/<kod>.png` (= `<kod>_bayi_gorsel.png`). Kayıt `durum: gecerli` yazılabilir (Lokman, 12 Ekim 2026: yedi aday gecerli);
bayiye sunulma yine K-A10 kabul kaydına bağlıdır (`araclar/aday_kabul.py`, mühendis yedi modeli kabul paketiyle görür). Alan
(`katalog_m2`) brüt oturumdur: yükleme listesindeki `bina_m2` (K-A1, D-08 madde 5). KT'ler müşteri projesidir, bayiye adsız.
"""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, sys, tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))


def kod_normalize(s: str) -> str:
    """Aday kodu (Ç8801-K → Ç8801K, KT-01 → KT01): tek kaynak `beyin.katalog.Katalog.kod_normalize`."""
    from beyin.katalog import Katalog
    return Katalog.kod_normalize(s) or s.strip().upper()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("is_emri", nargs="?"); ap.add_argument("--motor", choices=["pano", "genel"], default="pano")
    ap.add_argument("--tanim", default=None, help="çelik: Yapı Tanımı (modeller/<kod>.json)")
    ap.add_argument("--kod", default=None); ap.add_argument("--durum", choices=["test", "kosullu", "gecerli"], default="test")
    ap.add_argument("--katalog-m2", type=float, default=None); ap.add_argument("--referans", default=None); ap.add_argument("--kaynak", default="")
    ap.add_argument("--not", dest="not_", default=""); ap.add_argument("--ayna", choices=["x", "y"], default=None)
    ap.add_argument("--varyantlar", default="", help="çelik: aynı planın çatı varyantları (virgülle; yalnız katalog modelinde)")
    ap.add_argument("--kat", type=int, default=None); ap.add_argument("--musteri-projesi", action="store_true")
    ap.add_argument("--perspektifsiz", action="store_true", help="çelik: aday kartında perspektif yerine görünüşler")
    ap.add_argument("--test-dosyasi", action="store_true", help="kaydı beyin/veri/adaylar_test.json'a yaz (yalnız yerel testlerde yüklenir)")
    ap.add_argument("--karar", default=None, help="prefabrik 'gecerli' için Lokman'ın kararı (KARARLAR/<D-NN>.md; İE-36)")
    ap.add_argument("--gosterim", default=None, help="prefabrik: bayinin gördüğü kod (varsayılan --kod; ör. PA-04)")
    ap.add_argument("--kart", default=None, help="proje kartı hakemi (İE-38, D-87; prefabrik AP-14, çelik ÇP-18): kıyas geçmezse kayıt yazılmaz")
    ap.add_argument("--standart-hal", metavar="KAYNAK", default=None,
                    help="--kart ile: hakemin standart hâl kipi; KAYNAK kaynak evin İş Emri'si (D-91: dış duvardaki özel panolar standarda "
                         "çekilmiş; ölçü kaynaktan en çok 62,75 cm)")
    ap.add_argument("--standart-kart", action="store_true",
                    help="--kart ile: kaynağı Motor'da kurulamayan standart hâl (aks dışı pafta, İE-43); ev doğrudan kartla, dış ölçü en çok "
                         "62,75 cm farklı, dışta özel pano yok")
    ap.add_argument("--silme-hali", metavar="KAYNAK", default=None,
                    help="--kart ile: hakemin silme hâli kipi; KAYNAK kaynak evin İş Emri'si (BK-31: tek özel pano kuralının dizilim sonunda "
                         "bıraktığı 30 cm'den kısa parça silinmiş)")
    ap.add_argument("--veranda-sozu", default=None,
                    help="--silme-hali ile: veranda da silinen kadar kısalırsa Lokman'ın o evin kartı, sözü ve saatiyle (BK-31); kayda yazılır")
    ap.add_argument("--buyume-sozu", default=None,
                    help="--silme-hali ile: dış duvar kalan özel panoyu tam ya da yarım panoya tamamlamak için dışarı kayarsa Lokman'ın o "
                         "evdeki sözü ve saati (BK-31 PR-2; tek ev sözü); kayda yazılır")
    from araclar.havuz_hakemi import KESIM_SECENEKLERI
    for ad, yardim in KESIM_SECENEKLERI:                                       # BK-34: hakemle aynı seçenekler; sözler kayda yazılır
        ap.add_argument(ad, default=None, help=yardim + "; kayda yazılır")
    ap.add_argument("--havuz", action="store_true",
                    help="İE-38 (D-87): kaydı beyin/veri/havuz/<kod>.json'a yaz (ev başına bir dosya; adaylar.json ve adaylar_prefabrik.json aynen)")
    ap.add_argument("--standart", action="store_true",
                    help="prefabrik: müşterinin seçimleri (`ozellikler`, `alici_ait`) şablona girmez; standart geçerli (D-74; İE-38)")
    a = ap.parse_args()
    if a.standart_hal and a.silme_hali:
        print("DUR: --standart-hal ve --silme-hali ayrı kalemlerdir; birlikte verilmez"); return 2
    if (a.veranda_sozu or a.buyume_sozu or a.kesim_hatti or a.kesim_sozu or a.uclu_h_sozu or a.aciklik_sozu or a.aks_sozu
            or a.tam_yarim_sozu) and not a.silme_hali:
        print("DUR: --veranda-sozu, --buyume-sozu, --kesim-hatti ve öteki söz seçenekleri yalnız --silme-hali ile"); return 2
    if bool(a.kesim_hatti) != bool(a.kesim_sozu and a.kesim_sozu.strip()):
        print("DUR: --kesim-hatti ve --kesim-sozu birlikte verilir (içerideki hatta kesim yalnız Lokman'ın ev kartıyla; BK-34)"); return 2
    if a.aks_sozu and not a.kesim_hatti:
        print("DUR: --aks-sozu yalnız --kesim-hatti ile (aksa oturan duvar kesim hattıyla yazılır; BK-35)"); return 2
    if a.motor == "genel":
        if a.standart_hal or a.silme_hali:
            print("DUR: --standart-hal ve --silme-hali yalnız prefabrikte (D-91, BK-31); çelikte yok"); return 2
        return genel(a)
    if not a.is_emri or not a.kod:
        print("DUR: prefabrik aday için <is_emri.json> ve --kod gerekir"); return 2
    if a.durum == "gecerli":
        karar_yolu = KOK / "KARARLAR" / f"{a.karar}.md" if a.karar and re.fullmatch(r"D-\d{2,3}", a.karar) else None
        kod_yazisi = (a.gosterim or a.kod).strip().upper()
        if not (karar_yolu and karar_yolu.exists() and kod_yazisi in karar_yolu.read_text(encoding="utf-8").upper()):
            # geometri hakemi: karar dosyası bu adayın kodunu (bayinin gördüğü) yazmalı; başka bir karar 'gecerli' yazdırmaz
            print("DUR: prefabrik adayda 'gecerli' yalnız Lokman'ın kararıyla (--karar D-NN; KARARLAR/<D-NN>.md adayın kodunu yazar; "
                  "IE-04-aday-teslimi.md, İE-36)"); return 2
    from motor import dxf_out, bayi_gorseli as BG, geometry as G, prefabrik_liste as PL
    from beyin import varyant
    ie = json.loads(Path(a.is_emri).read_text(encoding="utf-8"))
    if a.standart:                                                             # İE-38: gerçek projenin müşteri seçimleri havuz evine girmez;
        for anahtar in ("ozellikler", "alici_ait"):                            # liste ve teklif standartla (D-74 trapez sac) sayar
            ie.pop(anahtar, None)
    if a.ayna:
        ie = varyant.ayna(ie, a.ayna)
    kart_kiyasi = None
    if a.kart:                                                                 # İE-38 (D-87): hakem önce; geçmeyen ev havuza girmez
        from araclar import havuz_hakemi as HH
        kart = HH.kartlar().get(a.kart.strip().upper())
        if kart is None:
            print(f"DUR: {a.kart} için proje kartı yok (testler/havuz/proje_kartlari.json)"); return 2
        kaynak_yolu = a.standart_hal or a.silme_hali
        if a.standart_kart:
            bulgular, olc = HH.denetle_standart_kart(ie, kart)
        elif a.standart_hal:
            kaynak_ie = json.loads(Path(a.standart_hal).read_text(encoding="utf-8"))
            bulgular, olc = HH.denetle_standart(ie, kart, kaynak_ie)
        elif a.silme_hali:                                                     # BK-31: kısa parça silinmiş ev
            kaynak_ie = json.loads(Path(a.silme_hali).read_text(encoding="utf-8"))
            bulgular, olc = HH.denetle_silme(ie, kart, kaynak_ie, a.veranda_sozu, a.buyume_sozu, a.kesim_hatti, a.kesim_sozu,
                                             a.uclu_h_sozu, a.aciklik_sozu, a.aks_sozu, a.tam_yarim_sozu)
        else:
            bulgular, olc = HH.denetle(ie, kart)
        if bulgular:
            print(f"DUR: proje kartı hakemi geçmedi ({a.kart}):\n- " + "\n- ".join(bulgular)); return 1
        kart_kiyasi = {"kart": a.kart.strip().upper(), "kart_sha256": kart["kart_sha256"], "sonuc": "geçti", "olcum": olc,
                       **({"kip": "standart_kart"} if a.standart_kart else {}),
                       **({"kip": "standart_hal" if a.standart_hal else "silme_hali", "kaynak_is_emri": str(Path(kaynak_yolu)),
                           "kaynak_sha256": hashlib.sha256(Path(kaynak_yolu).read_bytes()).hexdigest()} if kaynak_yolu else {}),
                       **({"veranda_sozu": a.veranda_sozu} if a.veranda_sozu and olc.get("veranda_kisalan") else {}),
                       **({"buyume_sozu": a.buyume_sozu} if a.buyume_sozu and olc.get("tamamlanan") else {}),
                       **({"kesim_sozu": a.kesim_sozu} if olc.get("kesim_hatti") else {}),
                       **({"uclu_h_sozu": a.uclu_h_sozu} if a.uclu_h_sozu and olc.get("uclu_h") else {}),
                       **({"aciklik_sozu": a.aciklik_sozu} if a.aciklik_sozu and olc.get("kayan_aciklik") else {}),
                       **({"aks_sozu": a.aks_sozu} if a.aks_sozu and olc.get("aksa_oturan") else {}),
                       **({"tam_yarim_sozu": a.tam_yarim_sozu} if a.tam_yarim_sozu and olc.get("tam_yarim") else {})}
    elif a.standart_hal or a.silme_hali or a.standart_kart:
        print("DUR: --standart-hal, --standart-kart ve --silme-hali yalnız --kart ile (kaynak evin proje kartı)"); return 2
    kod = kod_normalize(a.kod)                                                 # PA-04 → PA04 (kayıt kodu); bayinin gördüğü `gosterim`
    gosterim = (a.gosterim or a.kod).strip().upper()
    ie["is_emri_no"] = f"PM-ADAY-{kod}"; ie["revizyon"] = 1
    ie.setdefault("yapi", {})["referans_model"] = a.referans or ie.get("yapi", {}).get("referans_model")
    ie["talep"] = {"bayi": {"kod": "ADAY", "ad": "Aday kaydı"}, "musteri_adi": f"ADAY {kod}", "metin": a.kaynak or ie.get("talep", {}).get("metin", "")}
    havuz_denetimi = None
    from araclar import havuz_denetimi as HD
    if HD.havuza_mi(a.havuz, a.durum, a.test_dosyasi):                         # D-112 (BK-47): hata veren yeni ev havuza yazılmaz
        dur, uyari = HD.kayit_kapisi(HD.denetle_prefabrik(json.loads(json.dumps(ie))))
        if dur:
            print("DUR: havuz denetimi geçmedi (D-112); kayıt yazılmadı:\n- " + "\n- ".join(dur)); return 1
        havuz_denetimi = {"sonuc": "geçti", "karar": "D-112", "uyarilar": uyari}
        for u in uyari:
            print("UYARI (havuz denetimi):", u)
    with tempfile.TemporaryDirectory() as t:
        m = dxf_out.uret(ie, Path(t))
        v = json.loads((Path(t) / "validation.json").read_text(encoding="utf-8"))
        if not v.get("passed"):
            print("DUR: Motor doğrulaması geçmedi:", v.get("errors")); return 1
        rooms = v.get("rooms_m2") or {}
        W, H = v.get("outer_cm") or [0, 0]
        # İE-36: brüt m² ön onay antedindeki ve listedeki `bina_m2`'nin tek kaynağından (D-49, K-A1; D-28 madde 1): veranda dahil, taşan
        # veranda da. Veranda = Motor'un açık mahalleri (veranda, giriş nişi, balkon; D-95'ten beri antedin netine de girerler;
        # geometri hakemi: adla ikinci bir sınıflama yok); kapalı = brüt − veranda.
        plan = G.kur(json.loads(json.dumps(ie)))
        brut = PL.bina_brut_cm2(plan) / 1e4
        katalog_m2 = float(round(brut)) if a.katalog_m2 is None else a.katalog_m2
        if abs(katalog_m2 - brut) >= 1:
            print(f"UYARI: --katalog-m2 {katalog_m2:g}, Motor'un brüt alanı {brut:.2f} m² (D-49)")
        veranda = round(sum(mh.alan_m2 for mh in plan.mahaller.values() if mh.acik), 2)
        # Girintili gövdenin brütü gövdenin dış çizgisidir (`bina_brut_cm2`): ondan taşan açık mahal (AP-07'nin sundurması) brütte
        # yoktur, kapalı alandan da düşülmez. Öteki evlerde fark 0 (kayıtlar aynen).
        disarida = 0.0
        if plan.girintili and plan.dis_verandalar:
            ic = G.govde_cokgeni(plan)
            disarida = round(sum(mh.poly.area - mh.poly.intersection(ic).area for mh in plan.mahaller.values() if mh.acik) / 1e4, 2)
        kapali = round(brut - veranda + disarida, 1)
        oda_prog = ie.get("oda_programi") or _oda_programi(ie)
        sablon_dir = KOK / "is_emri" / "adaylar"; sablon_dir.mkdir(parents=True, exist_ok=True)
        (sablon_dir / f"{kod}.json").write_text(json.dumps(ie, ensure_ascii=False, indent=1), encoding="utf-8")
        BG.plan_gorseli(ie, sablon_dir / f"{kod}.png", v)
        kayit = {"kod": kod, "gosterim": gosterim, "durum": a.durum, "sablon": f"adaylar/{kod}.json", "gorsel": f"adaylar/{kod}.png",
                 "referans_model": ie["yapi"].get("referans_model"), "yapi_turu": "prefabrik", "kat": int(a.kat or 1),
                 "oda_programi": oda_prog, "katalog_m2": katalog_m2, "kapali_m2": kapali, "veranda_m2": veranda,
                 "ozet": {"grid": ie["yapi"]["grid"], "dis_olcu_cm": [W, H], "brut_m2": round(brut, 2), "pano": v.get("panel_count"), "pencere": v.get("windows"), "kapi": v.get("doors"),
                          "odalar": {k: round(x, 2) for k, x in rooms.items()}, **({"brut_disi_acik_m2": disarida} if disarida else {})},
                 "kaynak": {"metin": a.kaynak, "dosya": str(Path(a.is_emri)), "ayna": a.ayna, "karar": a.karar,
                            **({"standart": True} if a.standart else {}), **({"kart_kiyasi": kart_kiyasi} if kart_kiyasi else {}),
                            **({"havuz_denetimi": havuz_denetimi} if havuz_denetimi else {})},
                 "not": a.not_}
    _yaz(kayit, a.test_dosyasi, dosya="adaylar_prefabrik.json", havuz=a.havuz)
    return 0


def genel(a) -> int:
    """Çelik aday: Yapı Tanımı genel motorla çizilir, bayi görseli aday kartı olur, kayıt satırı yazılır (D-08 madde 4, D-10)."""
    if not a.tanim:
        print("DUR: --motor genel için --tanim gerekir"); return 2
    from motor.genel import uret as U, yapi, cati_genel, kural, girdi_genel
    from motor.genel.bayi_gorseli import oda_programi, musteri_projesi, sahip_adi
    tanim_yolu = Path(a.tanim)
    if not tanim_yolu.is_absolute():
        tanim_yolu = KOK / tanim_yolu
    try:
        gorece = tanim_yolu.resolve().relative_to(KOK).as_posix()        # kayıt depo köküne göre yol taşır (zarf da öyle)
    except ValueError:
        print("DUR: tanım depo kökünün altında olmalı (modeller/<kod>.json):", tanim_yolu); return 2
    t = json.loads(tanim_yolu.read_text(encoding="utf-8"))
    kod = kod_normalize(a.kod or t["kod"])
    if a.karar:                                                                # İE-38: karar dosyası bu adayın kodunu yazmalı (prefabrikteki gibi)
        karar_yolu = KOK / "KARARLAR" / f"{a.karar.strip()}.md"
        if not (karar_yolu.exists() and str(t["kod"]).upper() in karar_yolu.read_text(encoding="utf-8").upper()):
            print(f"DUR: {a.karar} {t['kod']} kodunu yazmıyor (KARARLAR/)"); return 2
    kart_kiyasi = None
    if a.kart:                                                                 # İE-38 (D-87): çelik hakemi önce; geçmeyen proje havuza girmez
        from araclar import havuz_hakemi as HH
        kk = "ÇP-" + "".join(ch for ch in a.kart if ch.isdigit())[-2:].zfill(2)
        kart = HH.celik_kartlari().get(kk)
        if kart is None:
            print(f"DUR: {kk} için çelik hedef değeri yok (testler/havuz/celik_kartlari.json)"); return 2
        kaynak_t = json.loads((KOK / kart["tanim"]).read_text(encoding="utf-8"))
        if {k: v for k, v in t.items() if k not in ("kod", "ad")} != {k: v for k, v in kaynak_t.items() if k not in ("kod", "ad")}:
            print(f"DUR: tanım {kart['tanim']} ile aynı değil (yalnız kod ve ad farklı olabilir)"); return 1
        bulgular, olc = HH.celik_denetle(tanim_yolu, kart)
        if bulgular:
            print(f"DUR: çelik hakemi geçmedi ({kk}):\n- " + "\n- ".join(bulgular)); return 1
        kart_kiyasi = {"kart": kk, "tanim": kart["tanim"], "tanim_sha256": kart["tanim_sha256"], "sonuc": "geçti", "olcum": olc}
    havuz_denetimi = None
    from araclar import havuz_denetimi as HD
    if HD.havuza_mi(a.havuz, a.durum, a.test_dosyasi):                         # D-112 (BK-47): hata veren yeni ev havuza yazılmaz
        dur, uyari = HD.kayit_kapisi(HD.denetle_genel(tanim_yolu))
        if dur:
            print("DUR: havuz denetimi geçmedi (D-112); kayıt yazılmadı:\n- " + "\n- ".join(dur)); return 1
        havuz_denetimi = {"sonuc": "geçti", "karar": "D-112", "uyarilar": uyari}
        for u in uyari:
            print("UYARI (havuz denetimi):", u)
    with tempfile.TemporaryDirectory() as tmp:
        m = U.uret(tanim_yolu, Path(tmp), is_emri_no=None, revizyon=None, set_yolu=None, yontem="panel", perspektif=not a.perspektifsiz, bayi=True,
                   kaynak=f"Yapı Tanımı 0.5 ({tanim_yolu.name})")          # revizyon None: aday kartında "TASLAK", r01 yok (Lokman 12.10)
        v = json.loads((Path(tmp) / "validation.json").read_text(encoding="utf-8"))
        if not m.get("passed"):
            print("DUR: genel motor doğrulaması geçmedi:", v.get("errors")); return 1
        if not m.get("bayi_gorsel"):
            print("DUR: bayi görseli üretilmedi:", v.get("warnings")); return 1
        gk = U.kod_govde(t)
        girdi = json.loads((Path(tmp) / f"{gk}_girdi.json").read_text(encoding="utf-8"))
        with kural.secili(None):
            kur = kural.oku()
        y = yapi.kur(t); c = cati_genel.cati_kur(t["cati"], kur)
        odalar = {ad: round(b["alan_m2"], 2) for ad, b in y["bolgeler"].items() if b.get("sinif") != "dis"}
        acl = y["acikliklar"]
        bina = round(float(girdi["bina_m2"]), 2)                               # listedeki bina_m2 (brüt oturum, tam sayıya yuvarlı; K-A1, D-08 madde 5) → katalog_m2
        oturum = round(float(girdi.get("oturum_m2") or girdi["bina_m2"]), 2)   # yuvarlanmamış brüt oturum (K16: sessiz yuvarlama yok; geometri hakemi 12.10) → özet ve kapalı alan
        vm = girdi.get("veranda_m2") or 0                                       # girdi: {"brut", "net", ...} ya da sayı
        veranda = round(float(vm.get("net") or vm.get("brut") or 0) if isinstance(vm, dict) else float(vm), 2)
        sablon_dir = KOK / "is_emri" / "adaylar"; sablon_dir.mkdir(parents=True, exist_ok=True)
        dosya = kod.replace("Ç", "C")                                           # dosya adı ASCII (Mac/Linux/git uyumu); kayıt kodu Ç ile
        shutil.copyfile(Path(tmp) / m["bayi_gorsel"], sablon_dir / f"{dosya}.png")
        varyantlar = [kod_normalize(x) for x in a.varyantlar.split(",") if x.strip()]
        try:                                                                   # çatı tipinin okunur adı (kural anahtarı; iç anahtar bayiye basılmaz)
            cati_adlari = (json.loads((KOK / "kurallar" / "cizim" / "pafta_sablonu.json").read_text(encoding="utf-8")).get("cati_tipi_adi") or {}).get("deger") or {}
        except Exception:
            cati_adlari = {}
        ct = t.get("cati") or {}
        cati_adi = (ct.get("tip_adi") or "").split(":")[0].strip() or cati_adlari.get(ct.get("tip"), ct.get("tip") or "")
        cati_adi = cati_adi[:1].upper() + cati_adi[1:]                         # "beşik + cumba" → "Beşik + cumba" (kural anahtarındaki adlarla aynı biçim)
        kayit = {"kod": kod, "gosterim": t["kod"], "durum": a.durum, "motor": "genel", "tanim": gorece,
                 "tanim_sha256": hashlib.sha256(tanim_yolu.read_bytes()).hexdigest(), "gorsel": f"adaylar/{dosya}.png",
                 "referans_model": kod_normalize(a.referans) if a.referans else kod,
                 "yapi_turu": "celik", "kat": int(a.kat if a.kat is not None else (1 if str(t.get("kat", "zemin")) in ("zemin", "1") else 2)),
                 "oda_programi": oda_programi(t), "katalog_m2": bina, "kapali_m2": round(oturum - veranda, 2), "veranda_m2": veranda,
                 "varyantlar": varyantlar, "musteri_projesi": bool(a.musteri_projesi or musteri_projesi(t)),
                 "sunum": {"cati_adi": cati_adi, "ad": sahip_adi(t) if (a.musteri_projesi or musteri_projesi(t)) else t.get("ad", "")},   # D-33
                 "ozet": {"dis_olcu_cm": [round(x, 1) for x in girdi_genel.metraj(y, c, kur)["dis_olcu_cm"]], "oturum_m2": oturum, "odalar": odalar,
                          "pencere": sum(1 for x in acl if x["tur"] == "pencere"), "kapi": sum(1 for x in acl if x["tur"] in ("dis_kapi", "ic_kapi")),
                          "cati": t.get("cati", {}).get("tip"), "liste_satir": v.get("liste_satir"), "kural_seti": Path(v.get("set", "")).name,
                          "perspektif": v.get("perspektif", {}).get("durum")},
                 "kaynak": {"metin": a.kaynak, "dosya": gorece, "dogrulama": "çizim seti (İE-08, 12 Ekim 2026)", "karar": a.karar or "D-08 madde 4; D-10",
                            **({"kart_kiyasi": kart_kiyasi} if kart_kiyasi else {}),
                            **({"havuz_denetimi": havuz_denetimi} if havuz_denetimi else {})},
                 "not": a.not_}
    _yaz(kayit, a.test_dosyasi, havuz=a.havuz)
    return 0


def _yaz(kayit: dict, test_dosyasi: bool, dosya: str = "adaylar.json", havuz: bool = False) -> None:
    kod = kayit["kod"]
    if havuz and not test_dosyasi:                                             # İE-38 (D-87): ev başına bir dosya; var olan aday kayıtları değişmez
        veri = KOK / "beyin" / "veri"
        for ad in ("adaylar.json", "adaylar_prefabrik.json"):
            if any(str(x.get("kod")).upper() == kod for x in json.loads((veri / ad).read_text(encoding="utf-8"))):
                raise SystemExit(f"DUR: {kod} {ad}'da var; havuz aynı kodu yazmaz")
        yol = veri / "havuz" / f"{kod.replace('Ç', 'C')}.json"
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(json.dumps(kayit, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: kayit.get(k) for k in ("kod", "durum", "oda_programi", "katalog_m2", "kapali_m2", "veranda_m2", "motor")}, ensure_ascii=False), "→", f"havuz/{yol.name}")
        return
    yol = KOK / "beyin" / "veri" / ("adaylar_test.json" if test_dosyasi else dosya)
    liste = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else []
    liste = [x for x in liste if str(x.get("kod")).upper() != kod] + [kayit]
    yol.write_text(json.dumps(liste, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: kayit.get(k) for k in ("kod", "durum", "oda_programi", "katalog_m2", "kapali_m2", "veranda_m2", "motor")}, ensure_ascii=False), "→", yol.name)


def _oda_programi(ie: dict) -> str:
    yatak = sum(1 for m in ie.get("mahaller", []) if m.get("tur") == "yatak_odasi")
    salon = 1 if any(m.get("tur") in ("salon", "mutfak") for m in ie.get("mahaller", [])) else 0
    return f"{yatak}+{salon}"


if __name__ == "__main__":
    sys.exit(main())
