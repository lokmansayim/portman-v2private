"""İE-18 · Montaj rehberi sayfası: kabuk.html (62 m² rehberinin arayüzü) + sahne.js (tek şablon) + veri → tek dosya HTML.

    python -m araclar.paket.rehber.sayfa <veri.json> <çıktı.html>
    python -m araclar.paket.rehber.sayfa --fener <rehber.html> <çıktı.html>      (Fener deneme sayfası, BK-161)

Veri `veri.py`'den (motorun planı ve kimlik kartlı modeli) ya da hedef örnekten (`testler/paket/rehber62/veri.json`) gelir.
Başlık, rozet, özellik satırı ve kaynak notu verinin `kabuk` alanından; yerleştirme sırası 62 m²'nin `uret.py`'siyle aynı
(önce sahne ve veri, sonra başlık ve proje adı; proje adı verinin içindeki `__PROJE__` yerlerini de doldurur).
three.js 0.160.0 jsDelivr'den yüklenir; GLB'yi `glb.js` yazar (Playwright); galerinin görsellerini `galeri.py` (Blender) sayfaya gömer;
evin altındaki ön onay sayfası `kagit.py`'den (İE-15 K6).
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parent


RENK = D.parents[2] / "kurallar" / "rehber" / "renkler.json"


def renk_tablosu() -> dict:
    """Parça türü renk tablosu (BK-105, D-197): bütün rehberler aynı tabloyu kullanır. Dönen alanlar sayfanın verisine eklenir:
    `palet` {malzeme anahtarı: renk}, `soluk` (önceki adımların beyaza karışma oranı), `palet_metal` (canlı renkte metal parlaklığı)."""
    t = json.loads(RENK.read_text(encoding="utf-8"))
    return {"palet": {r["anahtar"]: int(r["renk"][1:], 16) for r in t["renkler"]}, "soluk": t["soluk"]["deger"],
            "palet_metal": t["metal_parlakligi_en_cok"]}


DIS_RENK = D.parents[2] / "kurallar" / "rehber" / "dis_renkler.json"


def dis_renk_tablosu(kod: str | None) -> dict:
    """Dış Renkler sekmesi (BK-139, D-242): yalnız kural dosyasının `evler` listesindeki evin sayfa verisine `dis_renkler` eklenir
    (80 renk, sekmenin yazıları, metal sayılan malzeme anahtarları). Öteki evlerde boş döner; sayfaları aynı kalır."""
    t = json.loads(DIS_RENK.read_text(encoding="utf-8"))
    if kod not in t["evler"]:
        return {}
    pn = t["pencere"]                                        # pencere rengi satırı (D-245): beyaz, antrasit gri, altın meşe
    return {"dis_renkler": {**t["metin"], "renkler": t["renkler"],
                            "metal_anahtarlar": [y["anahtar"] for y in t["yuzeyler"] if y["metal"]],
                            "pencere": {k: pn[k] for k in ("anahtar", "baslik", "duvar_baslik", "aciklama", "renkler")}}}


PEN_DUZEN = D.parents[2] / "kurallar" / "rehber" / "pencere_duzeni.json"


def pencere_duzeni_tablosu(kod: str | None) -> dict:
    """Pencere düzeni sekmesi (BK-149, D-256): yalnız kural dosyasının `evler` listesindeki evin sayfa verisine `pencere_duzeni` eklenir
    (düzenler, sekmenin yazıları, seçilebilen pencerenin en sınırı, cephe adları, kamera). Öteki evlerde boş döner; sayfaları aynı kalır."""
    t = json.loads(PEN_DUZEN.read_text(encoding="utf-8"))
    if kod not in t["evler"]:
        return {}
    return {"pencere_duzeni": {**t["metin"], "duzenler": t["duzenler"], "en": [t["secilebilir"]["en_alt_cm"], t["secilebilir"]["en_ust_cm"]],
                               "cepheler": {k: t["cepheler"][k] for k in ("h+", "h-", "v+", "v-")}, "on_cephe": t["cepheler"]["on"],
                               "kamera": {k: t["kamera"][k] for k in ("uzaklik_m", "yan_m", "yukari_m", "sure_sn")}, "oynatma_sn": t["oynatma_sn"]}}


HAVA = D.parents[2] / "kurallar" / "rehber" / "hava_testi.json"
HAVA_YERI = "/*__HAVA_TESTI__*/"                              # `sahne.js`'te sekmenin yeri; listede olmayan evde boş kalır


def hava_testi_tablosu(kod: str | None) -> dict:
    """Hava testi sekmesi (BK-158, D-268): yalnız kural dosyasının `evler` listesindeki evin sayfa verisine `hava_testi` eklenir (yağmurun
    sınırları, bakışlar, yazılar) ve sayfaya `hava_testi.js` girer. Öteki evlerde boş döner; sayfaları aynı kalır."""
    t = json.loads(HAVA.read_text(encoding="utf-8"))
    if kod not in t["evler"]:
        return {}
    # kural dosyasının açıklamaları ve durumları sayfaya girmez (site herkese açıktır; iç not taşımaz)
    return {"hava_testi": {**t["metin"], **{k: t[k] for k in ("yagmur", "kare_hedefi", "bakislar")}, "dere_alin_bitisik": {"deger": t["dere_alin_bitisik"]["deger"]},
                           "ortu": {k: t["ortu"][k] for k in ("parcalar", "pay_mm")}}}


FENER = D.parents[2] / "kurallar" / "rehber" / "fener.json"


def fener_tablosu(kod: str | None, deneme: bool = False) -> dict:
    """Fener sekmesi (BK-161, D-271): sayfa verisine `fener` (ışığın sınırları, katman payları, bakışlar, yazılar) eklenir ve sayfaya
    `fener.js` girer. Rehberin kendisinde yalnız kural dosyasının `evler` listesindeki evde vardır (BK-162, D-272); rehber yine montaj
    adımlarıyla açılır. `deneme`: ayrı komutla üretilen deneme sayfası; yalnız `deneme_evler` listesindeki evde, sayfa Fener'le açılır (`basta`)."""
    t = json.loads(FENER.read_text(encoding="utf-8"))
    if kod not in (t["deneme_evler"] if deneme else t["evler"]):
        return {}
    # kural dosyasının açıklamaları ve durumları sayfaya girmez (`dis_renk_tablosu` ile aynı kural)
    return {"fener": {**t["metin"], **({} if deneme else t["rehber_metin"]), "kare_hedefi": t["kare_hedefi"], "liste_payi": t["olcu_tanimi"]["liste_payi"], "bakislar": t["bakislar"], "katmanlar": t["katmanlar"]["liste"], "basta": deneme,
                      "isik": {k: t["isik"][k] for k in ("ad", "birim", "en_az", "en_cok", "adim", "ilk")}, "tur": {k: t["tur"][k] for k in ("sure_sn", "noktalar")}}}


SAC = D.parents[2] / "kurallar" / "rehber" / "sac_parcalari.json"


def sac_tablosu() -> dict:
    """Sac parçalarının kesiti ve yeri (BK-109, D-200): bütün rehberler aynı tabloyu kullanır. Dönen alan sayfanın verisine eklenir:
    `sac` {parça: {değerler (cm), kart yazıları}}. Değerler `kurallar/rehber/sac_parcalari.json`'dan; kırma hattındaki düz mahyanın
    sayıları yerleşim kural dosyasındadır (`okunan`), veriye `veri.py` yazar."""
    t = json.loads(SAC.read_text(encoding="utf-8"))
    return {"sac": {ad: {**p["deger"], "kural": p["kural"]} for ad, p in t["parcalar"].items() if "deger" in p}}


def metin(d: dict, gorseller: list | None = None, kagit: dict | None = None, deneme: bool = False) -> str:
    """`gorseller`: galerinin [[src, başlık], …]'ı (`galeri.uret`; boşsa "Render görselleri" düğmesi görünmez). `kagit`: evin altına serilen
    ön onay sayfası (`kagit.kur`; yoksa temel plak görünür, İE-15 K6). `deneme`: Fener deneme sayfası (`fener_tablosu`)."""
    k = d["kabuk"]
    d = {**d, **renk_tablosu(), **sac_tablosu(), **dis_renk_tablosu(d.get("kod")), **pencere_duzeni_tablosu(d.get("kod")),
         **hava_testi_tablosu(d.get("kod")), **fener_tablosu(d.get("kod"), deneme)}
    ek = [(D / f"{ad}.js").read_text(encoding="utf-8") for ad in ("hava_testi", "fener") if ad in d]     # sekmelerin kodu, sırayla
    js = (D / "sahne.js").read_text(encoding="utf-8").replace(HAVA_YERI, "\n" + "\n".join(ek) if ek else "")
    s = (D / "kabuk.html").read_text(encoding="utf-8").replace("__SCRIPT__", js)
    s = s.replace("__DATA__", json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    gal = json.dumps(gorseller or [], ensure_ascii=False).replace("</", "<\\/")
    kg = json.dumps(kagit, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    s = (s.replace("__GORSELLER__", gal).replace("__KAGIT__", kg).replace("__CHIP__", html.escape(k["chip"], quote=False))
          .replace("__SPEC__", "".join(f"<span>{html.escape(x, quote=False)}</span>" for x in k["spec"]))
          .replace("__NOTE__", html.escape(k["note"], quote=False))
          .replace("__KISA__", k.get("kisa") or k["proje"]).replace("__PROJE__", k["proje"]))
    return s


def yaz(d: dict, cikti: Path, gorseller: list | None = None, kagit: dict | None = None) -> Path:
    cikti = Path(cikti)
    cikti.write_text(metin(d, gorseller, kagit), encoding="utf-8")
    return cikti


def fener_sayfasi(rehber: Path, cikti: Path) -> Path:
    """Üretilmiş montaj rehberinden Fener deneme sayfası (BK-161, D-271): veri, ön onay sayfası ve galeri rehberin kendi sayfasından okunur,
    sayfa aynı şablonla ve `deneme` ile yeniden kurulur. Rehber dosyası değişmez."""
    s = Path(rehber).read_text(encoding="utf-8")
    al = lambda bas, son: s.split(bas, 1)[1].split(son, 1)[0].replace("<\\/", "</")
    d = json.loads(al('<script type="application/json" id="pafta">', "</script>"))
    d.pop("fener", None)                                     # rehberin kendi sekmesi; deneme sayfası kendi verisini kurar
    if not fener_tablosu(d.get("kod"), True):
        raise SystemExit(f"Fener deneme sayfası bu evde kurulmaz: {d.get('kod')} (kurallar/rehber/fener.json › deneme_evler)")
    f = json.loads(FENER.read_text(encoding="utf-8"))["sayfa"]
    y = metin(d, json.loads(al("const GORSELLER = ", ";\n")), json.loads(al("const KAGIT = ", ";\n")), deneme=True)
    bas, son = y.split("<title>", 1)[0], y.split("</title>", 1)[1]
    cikti = Path(cikti)
    cikti.write_text(f'<!DOCTYPE html>\n<html lang="tr">\n<meta charset="utf-8">\n{bas}<title>{html.escape(f["baslik"])}</title>'
                     f'<meta name="claude:search" content="{html.escape(f["tanitim"])}">{son}', encoding="utf-8")
    return cikti


if __name__ == "__main__":
    if sys.argv[1:2] == ["--fener"]:                         # python -m araclar.paket.rehber.sayfa --fener <rehber.html> <çıktı.html>
        print(fener_sayfasi(*map(Path, sys.argv[2:4])))
        raise SystemExit
    veri, cikti = sys.argv[1:3]
    print(yaz(json.loads(Path(veri).read_text(encoding="utf-8")), Path(cikti)))
