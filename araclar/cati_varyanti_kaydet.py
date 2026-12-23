"""İE-37 (D-83) · Prefabrik evin çatı seçenekleri: aday kaydındaki evin şablonu → her çatı için şablon (yalnız `cati` değişir) → Motor
koşumu (doğrulama geçmeli, K23) → çatı görseli (ön ve sol görünüş) → kayıt `beyin/veri/cati_varyantlari/<taban>.json`.

    python3 araclar/cati_varyanti_kaydet.py --taban PA-06 --karar D-83 --cati-adi "Beşik, kalkan önde" \\
        --varyant K "Kırma" '{"tip": "kirma", ...}' --varyant C "Beşik + salonda cumba" '{"tip": "besik_cumba", ...}' [--kaynak "…"]

Yazdıkları: is_emri/adaylar/<taban>_cati.png (evin kendi çatısı), is_emri/adaylar/<taban><harf>.json (şablon; is_emri_no PM-ADAY-<kod>,
yapi.referans_model bayinin gördüğü kod), is_emri/adaylar/<taban><harf>.png (çatı görseli), beyin/veri/cati_varyantlari/<taban>.json.
Ev başına bir dosya (İE-44: kayıtlı seçenek düşürülmez; yeni seçenek `--ekle` ile eklenir, karar `ek_kararlar`'a): evin kaydı (`adaylar_prefabrik.json`, referans girdi) değişmez; Katalog seçenekleri evin kaydına bellekte bağlar.
Her seçenek önce havuz denetiminden geçer (D-112, BK-47): hata veren seçenek varsa hiçbir dosya yazılmaz. Seçenek `gecerli` yazılır, yalnız Lokman'ın kararıyla (`--karar D-NN`; karar dosyası her seçeneğin kodunu yazar, İE-36 kuralı). Bayiye
sunulma yine K-A10 kabul kaydına bağlıdır (her kod ayrı). Plan aynı kalmalı: Motor'un brüt alanı ve pano sayısı evinkiyle aynı değilse durur.
LLM, ağ ve sunucu yok.

D-111 (İE-43 PR-4b): taban aday havuzundaki ev de olabilir (`beyin/veri/havuz/<kod>.json`; havuz kaydı da değişmez). CATI_JSON ya ana
çatıdır (`{"tip": …}`, bugünkü yol) ya da yalnız verandanın çatısını değiştiren seçenektir: `{"veranda_catilari": {"<veranda adı>": {…}}}`
(92 m²'nin iki veranda çatısı; ana çatı ve plan aynı). İkisi birlikte: `{"cati": {…}, "veranda_catilari": {…}}`. Değişiklik yoksa durur.

D-179 (İE-43 PR-9): ana çatı ön cephedeki taşan verandayı da örtüyorsa (paftanın makas planı; 67 m² 2+1 dörtomuz) seçenek
`{"cati": {…}, "ana_cati_verandasi": {"ad": "VERANDA", "ara_kolon_merkez_cm": [355]}}` yazar: veranda gövdenin açık mahali olur
(`araclar/hdd_turev/plan_geometri.verandayi_govdeye_al`, okuyucunun dönüşümü; ara kolonlar paftadaki yerinde, merkez x, cm). Plan yine
aynı kalmalı: pano sayısı aynı, brüt en çok 100 cm² farklı (verandanın eni gövdeninkinden 0,05 cm kısa okunmuş olabilir).
"""
from __future__ import annotations
import argparse, copy, json, re, sys, tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

VARYANT_DIR = KOK / "beyin" / "veri" / "cati_varyantlari"
ADAY_DIR = KOK / "is_emri" / "adaylar"
EVDEN = ("yapi_turu", "kat", "oda_programi", "katalog_m2", "kapali_m2", "veranda_m2", "ozet")   # plan aynı: evin kaydından


def ciz(ie: dict, png: Path) -> dict:
    """Motor'u geçici klasörde koşar (doğrulama geçmezse durur), PDF'in ön ve sol görünüşünden çatı görselini yazar; özet döner."""
    from motor import dxf_out, bayi_gorseli as BG, geometry as G, prefabrik_liste as PL
    with tempfile.TemporaryDirectory() as tmp:
        yerler: dict = {}
        m = dxf_out.uret(ie, Path(tmp), bolge_yerleri=yerler)
        if not m.get("validation_passed") or not m.get("pdf"):
            raise SystemExit(f"DUR: {ie.get('is_emri_no')} Motor doğrulamasından geçmedi (K23); uyarılar: {m.get('warnings')}")
        BG.cati_gorseli(Path(tmp) / m["pdf"], yerler, png)
        plan = G.kur(ie)
        return {"brut_cm2": round(PL.bina_brut_cm2(plan)), "pano": len(plan.panolar), "uyarilar": list(m.get("warnings") or [])}


def cati_uygula(ie: dict, deger: dict) -> None:
    """Seçeneğin çatısını şablonun kopyasına yazar: `{"tip": …}` ana çatı; ya da `cati` ve/veya `veranda_catilari` {veranda adı: çatı}."""
    if not isinstance(deger, dict) or not deger:
        raise SystemExit(f"DUR: çatı JSON nesnesi olur: {deger}")
    makas_yeri = (ie.get("cati") or {}).get("makas_yeri")                          # D-273: evin makas kuralı çatı seçeneğinde de sürer
    evin = lambda c: {**c, "makas_yeri": makas_yeri} if makas_yeri is not None and "makas_yeri" not in c else c   # noqa: E731
    if "tip" in deger:
        ie["cati"] = evin(deger)
        return
    if set(deger) - {"cati", "veranda_catilari", "ana_cati_verandasi"}:
        raise SystemExit(f"DUR: çatı seçeneği {{'tip': …}} ya da cati / veranda_catilari / ana_cati_verandasi alır: {sorted(deger)}")
    if "ana_cati_verandasi" in deger:                                             # D-179: ana çatı taşan verandayı da örter
        sys.path.insert(0, str(KOK / "araclar" / "hdd_turev"))
        from plan_geometri import verandayi_govdeye_al
        acv = deger["ana_cati_verandasi"]
        if "cati" not in deger or not isinstance(acv, dict) or set(acv) - {"ad", "ara_kolon_merkez_cm"} or "ad" not in acv:
            raise SystemExit(f"DUR: ana_cati_verandasi {{ad, ara_kolon_merkez_cm}} yazar ve cati ile birlikte gelir: {acv}")
        X, Yb = ie["yapi"]["dis_olcu_cm"]["x"], ie["yapi"]["dis_olcu_cm"]["y"]
        cephe = next((v.get("cephe") for v in ie.get("verandalar") or [] if v.get("ad") == acv["ad"]), "on")
        orta = acv.get("ara_kolon_merkez_cm") or []
        if cephe == "sol":                                   # BK-96 (D-177): pafta çerçevesinde y yukarıdan; merkez önden
            kolonlar = [[0.0, Yb, 0.0, Yb]] + [[0.0, Yb - c, 0.0, Yb - c] for c in orta] + [[0.0, 0.0, 0.0, 0.0]]
        else:
            kolonlar = [[0.0, 0.0, 0.0, 0.0]] + [[c, 0.0, c, 0.0] for c in orta] + [[X, 0.0, X, 0.0]]
        try:
            yeni = verandayi_govdeye_al(ie, {"H": Yb, "verandalar": [{"cephe": cephe, "kolonlar": kolonlar}]}, acv["ad"])
        except ValueError as h:
            raise SystemExit(f"DUR: {h}")
        for v in (yeni.get("verandalar") or []) + [m for m in yeni["mahaller"] if m.get("ad") == acv["ad"]]:
            v.pop("ara_kolon", None)
        ie.clear(); ie.update(yeni)
    if "cati" in deger:
        ie["cati"] = evin(deger["cati"])
    verandalar = {str(v.get("ad")): v for v in ie.get("verandalar") or []}
    for ad, c in (deger.get("veranda_catilari") or {}).items():
        if ad not in verandalar:
            raise SystemExit(f"DUR: şablonda {ad} adlı veranda yok ({', '.join(verandalar) or 'veranda yok'})")
        verandalar[ad]["cati"] = c


def ev_kaydi(taban: str) -> dict | None:
    """Evin aday kaydı: önce `adaylar_prefabrik.json` (İE-36), yoksa aday havuzu (İE-38; D-111: disk arşivi evleri)."""
    from beyin.katalog import ADAYLAR_PREFABRIK_JSON, havuz_kayitlari
    ev = next((x for x in json.loads(ADAYLAR_PREFABRIK_JSON.read_text(encoding="utf-8")) if str(x.get("kod")).upper() == taban), None)
    return ev if ev is not None else next((x for x in havuz_kayitlari(yapi="prefabrik") if str(x.get("kod")).upper() == taban), None)


def main() -> int:
    from beyin.katalog import Katalog, SABLON_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--taban", required=True, help="evin kodu (ör. PA-06)")
    ap.add_argument("--karar", required=True, help="Lokman'ın kararı (KARARLAR/<D-NN>.md; her seçeneğin kodunu yazar)")
    ap.add_argument("--cati-adi", required=True, help="evin kendi çatısının adı (bayinin kartında)")
    ap.add_argument("--varyant", nargs=3, action="append", metavar=("HARF", "AD", "CATI_JSON"), required=True)
    ap.add_argument("--kaynak", default="")
    ap.add_argument("--ekle", action="store_true", help="evin kayıtlı seçenekleri var: yenileri dosyaya eklenir (eskiler aynen kalır)")
    a = ap.parse_args()
    taban = Katalog.kod_normalize(a.taban)
    ev = ev_kaydi(taban)
    if ev is None or not ev.get("sablon"):
        print(f"DUR: {a.taban} prefabrik aday kaydında ve havuzda yok"); return 2
    karar_yolu = KOK / "KARARLAR" / f"{a.karar}.md" if re.fullmatch(r"D-\d{2,3}", a.karar) else None
    karar_metni = karar_yolu.read_text(encoding="utf-8").upper() if karar_yolu and karar_yolu.exists() else ""
    gosterim_taban = str(ev.get("gosterim") or ev["kod"])
    harfler = [h.upper() for h, _ad, _c in a.varyant]
    if len(set(harfler)) != len(harfler) or not all(re.fullmatch(r"[A-Z]", h) for h in harfler):
        print("DUR: her seçeneğin harfi tek büyük harf ve farklı olur"); return 2
    for h in harfler:
        if f"{gosterim_taban}-{h}".upper() not in karar_metni:
            print(f"DUR: {a.karar} {gosterim_taban}-{h} kodunu yazmıyor (seçenek yalnız Lokman'ın kararıyla; İE-36 kuralı)"); return 2
    sablon = json.loads((SABLON_DIR / ev["sablon"]).read_text(encoding="utf-8"))
    from araclar import havuz_denetimi as HD
    denetim = {}
    for h, _ad, cati_json in a.varyant:                                         # D-112 (BK-47): hata veren seçenek havuza yazılmaz;
        h = h.upper(); gosterim = f"{gosterim_taban}-{h}"                       # önce hepsi denetlenir, hiçbir dosya yazılmadan
        ie = copy.deepcopy(sablon); cati_uygula(ie, json.loads(cati_json))
        dur, uyari = HD.kayit_kapisi(HD.denetle_prefabrik(ie))
        if dur:
            print(f"DUR: {gosterim} havuz denetimi geçmedi (D-112); kayıt yazılmadı:\n- " + "\n- ".join(dur)); return 1
        denetim[h] = {"sonuc": "geçti", "karar": "D-112", "uyarilar": uyari}
    yol = VARYANT_DIR / f"{taban}.json"
    eski = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else None   # İE-44: kayıtlı seçenek ezilmez (denetimden sonra, yazmadan önce)
    var = {str(v["kod"]).upper() for v in (eski or {}).get("varyantlar") or []}
    yeni = {f"{taban}{h}" for h in harfler}
    if eski is not None and not a.ekle and var - yeni:                          # yeniden yazmak kayıtlı seçeneği düşürürdü
        print(f"DUR: {gosterim_taban} evinin kayıtlı seçenekleri ({', '.join(sorted(var - yeni))}) bu komutta yok; yeni seçenek --ekle ile "
              "eklenir"); return 2
    if a.ekle and eski is None:
        print(f"DUR: --ekle: {gosterim_taban} evinin kayıtlı çatı seçeneği yok"); return 2
    if a.ekle and var & yeni:
        print(f"DUR: --ekle: {gosterim_taban} için bu seçenek zaten kayıtlı: {', '.join(sorted(var & yeni))}"); return 2
    if not a.ekle:
        eski = None                                                             # aynı seçeneklerle yeniden yazım (bugünkü yol)
    ev_png = ADAY_DIR / f"{taban}_cati.png"
    if eski is not None:                                                        # evin görseli kayıtlı; yeniden yazılmaz
        with tempfile.TemporaryDirectory() as tmp:
            ev_ozet = ciz(sablon, Path(tmp) / "ev.png")
    else:
        ev_ozet = ciz(sablon, ev_png)
    print(f"{gosterim_taban}: evin çatısı {sablon.get('cati', {}).get('tip')}, brüt {ev_ozet['brut_cm2']} cm², {ev_ozet['pano']} pano → {ev_png.relative_to(KOK)}")
    varyantlar = []
    for h, ad, cati_json in a.varyant:
        h = h.upper(); kod = f"{taban}{h}"; gosterim = f"{gosterim_taban}-{h}"
        ie = copy.deepcopy(sablon)
        cati_uygula(ie, json.loads(cati_json))
        if ie == {**sablon, "is_emri_no": ie["is_emri_no"], "yapi": ie["yapi"]}:
            print(f"DUR: {gosterim} çatısı evinkiyle aynı"); return 2
        ie["is_emri_no"] = f"PM-ADAY-{kod}"
        ie.setdefault("yapi", {})["referans_model"] = gosterim
        png = ADAY_DIR / f"{kod}.png"
        oz = ciz(ie, png)
        if oz["pano"] != ev_ozet["pano"] or abs(oz["brut_cm2"] - ev_ozet["brut_cm2"]) > 100:   # D-179: 100 cm² okuma payı
            print(f"DUR: {gosterim} planı evinkinden farklı (brüt {oz['brut_cm2']} ↔ {ev_ozet['brut_cm2']} cm², pano {oz['pano']} ↔ "
                  f"{ev_ozet['pano']}); çatı seçeneği planı değiştirmez"); return 2
        (ADAY_DIR / f"{kod}.json").write_text(json.dumps(ie, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        varyantlar.append({"kod": kod, "gosterim": gosterim, "durum": "gecerli", "taban": taban, "sablon": f"adaylar/{kod}.json",
                           "gorsel": f"adaylar/{kod}.png", "cati_adi": ad, "referans_model": gosterim,
                           **{k: copy.deepcopy(ev[k]) for k in EVDEN if k in ev},
                           "uyarilar": [u for u in oz["uyarilar"] if u not in ev_ozet["uyarilar"]],
                           "kaynak": {"metin": a.kaynak, "karar": a.karar, "ev": gosterim_taban, "havuz_denetimi": denetim[h]}})
        print(f"{gosterim}: {ad} ({ie['cati'].get('tip')}) → {png.relative_to(KOK)}; yeni uyarı: {varyantlar[-1]['uyarilar'] or 'yok'}")
    kayit = {"taban": taban, "cati_adi": a.cati_adi, "cati_gorsel": f"adaylar/{taban}_cati.png", "karar": a.karar, "varyantlar": varyantlar}
    if eski is not None:                                                        # eski seçenekler, evin adı ve ilk karar aynen; yenisi sona
        kayit = {**eski, "varyantlar": list(eski.get("varyantlar") or []) + varyantlar,
                 "ek_kararlar": list(eski.get("ek_kararlar") or []) + ([a.karar] if a.karar != eski.get("karar") else [])}
    VARYANT_DIR.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(kayit, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"kayıt: {yol.relative_to(KOK)} ({len(varyantlar)} seçenek)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
