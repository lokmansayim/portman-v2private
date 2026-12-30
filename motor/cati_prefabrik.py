"""İE-17 · Prefabrik evin beşik dışı çatısı: İş Emri'nin `cati` alanı → genel motorun çatı biçimi (düzlemler, kalkanlar).

Lokman ve CIO, 27 Ekim 2026: çıktı biçimi canlı ön onay PDF'i (`dxf_out`), genel motordan yalnız çatı geometrisi, değerler prefabrikten.
Bu modül çatı geometrisini kendisi kurmaz; genel motorun çatı üreticisini (`genel.cati_uretici.uret`: `cati_cumba`, `cati_kirma`)
prefabrik değerleriyle çağırır ve sonucu onun denetiminden (`cati_uretici.denetle`: `cati_genel.cati_kur`, düzlemler saçaklı ayak izini
boşluksuz ve örtüşmesiz örter, desteksiz üst kenar yok) geçirir.
Denetim bulgu verirse çatı çizilmez, hata söylenir (yanlış çatı çizilmez); tanınmayan alan da (ör. kırmada `cumbalar`, cumbada başka
eğim) yok sayılmaz, hata verir.

Değerler İş Emri'nden: eğim (`egim_yuzde`, paftadan; burada varsayılan yok), saçak (`sacak_cm`, 30), topuk (`topuk_cm`, 10), duvar üstü
`yapi.duvar_yuksekligi_cm` (250 / 280 / 300, D-14). Ayak izi Motor'un gövde dikdörtgeni (`G.govde_kutusu`). Mahya `makas_ekseni`'nden
(`sunum.cati_tanimi` ile aynı: "x" makaslar x'i geçer, mahya y boyunca; "y" mahya x boyunca). Kaplama payı pano Motor'unun IFC'siyle aynı
(`ust_pay` 14: düzlemin 10 cm üstünde 4 cm sac; düzlem başına pay yazılmaz). Kalkanlar dış duvarın dış yüzünde, duvarlar arasında (saçaksız).

Tipler:
- `besik`: bu modülde değil; `sunum.cati_tanimi` aynen (P6001 ve bugünkü paftalar).
- `besik_cumba`: ana beşik ve ona dik küçük beşik (çapraz cumba; AP-13, 16, 22). `cumbalar`: bir giriş {cephe on | arka | sol | sag,
  `bas_cm`–`bit_cm` cephe boyunca dış yüzden (on / arka: x, sol / sag: y; taşan verandayla aynı), `cikinti_cm` 0, `egim_yuzde` yazılırsa
  ana çatınınki}. Cumba ana mahyaya paralel cephede olur; alnı o cephenin duvarında. Çıkıntılı cumba (İE-17 PR-2, AP-22): `cikinti_cm`
  kadar gövdeden taşar; gövde girintili olur ve dış çizgisi ana çatı ile cumbanın birleşimidir (denetlenir). Paralel cumba girintili
  gövdenin beşiğinde (`cati_serit`, AP-15); farklı eğimli cumba (PK-03) kapsam dışı. Çıkıntısız cumbada `ana_makas` "cumba_makasindan"
  (İE-15 K6, D-53 madde 7; TK-04 r06): ana makaslar cumbanın baş makasının arkasına geri çekilir; ana çatının ayak izi o cepheden
  `ana_geri_cm` + saçak geride, cumba o şeridi örter (çıkıntılı cumbanın düzlemleri gibi; gövde girintisiz, girinti denetimi yapılmaz).
  Çıkıntısız cumbada `yavru_makaslari_cm` (BK-49, D-116): cumbanın makas planı evin paftasından (`pafta_yavrulari`); çatı aynı.
  Gömme verandanın paneli (BK-102, D-193; Lokman 1 Aralık 2026, Kerimoğlu 54 m²): `veranda_panelleri` [{mahal, tip tek_yon, …}] tek gövde
  cumbasıyla yazılır (`veranda_panelleri`); panel beşikteki panelin aynısı, ana çatı ve cumba verandayı örtmez (ayak izi gövdeden
  verandanın kutusu çıkarılarak denetlenir). Köşe kırması, iki cumba, veranda cumbası ve `ana_makas` ile birlikte yok (hata).
- `kirma`: dört düzlem, kalkan yok; mahya uzun kenar boyunca (AP-01). Uçtaki iki kırma yüzünün eğimi paftada ana yüzlerden farklıysa
  `kirma_egimleri` {sol, sag} (mahya x boyunca) ya da {on, arka} (mahya y boyunca), yüzde: kırma çizgileri 45° olmaz, mahya o yana kayar
  (AP-01: ana %33, sol %32,5, sağ %36,2). Verilmezse eşit eğim (`genel.cati_kirma`, kırmalar 45°).
  Tek uçlu kırma (İE-29, AP-27): `kalkan_ucu` sol | sag (mahya x boyunca) ya da on | arka (mahya y boyunca) → o uçta kalkan (beşikteki
  gibi, dış duvarın dış yüzünde; saçak o uçta da), öteki uçta kırma yüzü; eşit eğim, kırma çizgileri 45° (`_tek_uclu_kirma`). Mahya
  kısa kenar boyunca da olur (AP-27 773 × 1000, mahya 773 boyunca). `kirma_egimleri` ile birlikte yazılmaz.
  `genis_pencere_makasi: "ortada"` (BK-169, D-289): çatı aynı; kısa kenardaki 251'lik pencere panosunun ortasında kısa makas (liste, 3B).
  Kenar yöntemi (BK-64, D-139, PC-50; Lokman 20 Kasım 2026): `yontem: "kenar"` → ayak izi gövde + ana çatının örttüğü veranda
  (`cati_serit.cati_izi`), dik açılı her biçim (girintili gövde dahil); her saçak kenarı aynı eğimle bir yüz, yüzler düz iskeletle
  (`cati_iskelet`). Anahtarsız İş Emri bugünkü yoldan gider.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import geometry as G

TIPLER = ("besik_cumba", "kirma")
TIP_ADI = {"besik_cumba": "beşik + cumba", "kirma": "kırma"}
UST_PAY_CM = 14.0                  # ifc_uret: sac düzlemin 10 cm üstünde, 4 cm (pano Motor'unun beşik IFC'siyle aynı)
CEPHE_YAN = {"on": "G", "arka": "K", "sol": "B", "sag": "D"}
ALANLAR = {"tip", "egim_yuzde", "sacak_cm", "topuk_cm", "makas_ekseni", "makas_yonu", "makas_yeri"}   # her tipte; tanınmayan alan yok sayılmaz
TIP_ALANI = {"besik_cumba": {"cumbalar", "veranda_panelleri"}, "kirma": {"kirma_egimleri", "kalkan_ucu", "yontem", "cumbalar", "parapet", "genis_pencere_makasi"}}
YONTEMLER = ("kenar",)            # BK-64 (D-139): `cati.yontem: kenar` → yüzler gövdenin saçak kenarlarından (düz iskelet, `cati_iskelet`)
KALKAN_UCLARI = {"x": ("sol", "sag"), "y": ("on", "arka")}       # İE-29: tek uçlu kırmada kalkanlı uç (mahya yönüne göre)
CUMBA_ALANLARI = {"cephe", "bas_cm", "bit_cm", "cikinti_cm", "egim_yuzde", "ana_makas", "yavru_makaslari_cm", "makas_yerleri_cm"}
VERANDA_CUMBA_ALANLARI = {"cephe", "veranda"}   # ikinci cumba: taşan verandanın çatısı (Lokman, 14 Kasım 2026 08:41)
KARSI = {"on": "arka", "arka": "on", "sol": "sag", "sag": "sol"}
ANA_MAKAS = ("cumba_makasindan",)   # İE-15 K6, D-53 madde 7: ana makaslar cumbanın baş makasının arkasından 10 cm topukla


# BK-152 (D-260): parapetli kırma çatı; sayılar kural satırından (`kurallar/prefabrik/parapet.json`), yükseklik İş Emri'nden
_PARAPET_KURALI = json.loads((Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik" / "parapet.json").read_text(encoding="utf-8"))
PARAPET = _PARAPET_KURALI["deger"]
PARAPET_LISTE = _PARAPET_KURALI["liste"]["deger"]              # liste satırlarının sayıları (D-260, liste)
PARAPET_DERE = _PARAPET_KURALI["ozel_bukum_dere"]["deger"]      # özel büküm derenin kesiti (M-25)
PARAPET_ALANLARI = {"yukseklik_cm"}
# BK-169 (D-289): kısa kenardaki geniş pencere panosunun ortasında kısa makas; sayılar kural satırından
GENIS_PENCERE_MAKASI = json.loads((Path(__file__).resolve().parents[1] / "kurallar" / "prefabrik" / "kisa_makas_genis_pencere.json")
                                  .read_text(encoding="utf-8"))["deger"]


class PrefabrikCatiHatasi(G.IsEmriHatasi):
    pass


def parapet(ie: dict) -> dict | None:
    """BK-152 (D-260; Lokman, 19 Aralık 2026 09:05:11 "onaylıyorum", 09:07:02 "evet doğru"): `cati.parapet` {yukseklik_cm} → parapetin
    ölçüleri (cm): `cikma` (dış yüzü dış duvarın dış yüzünden), `kalinlik`, `alt` ve `ust` (duvar üstünden; parapet tavan panelinin
    üstünden başlar), `tavan_paneli`, `yukseklik`. Anahtar yoksa None (öteki çatılar aynen). Yalnız dikdörtgen gövdede iki uçlu kırma
    çatıda: makas ucu ve topuk kural satırındaki değerde yazılmış olmalı (`sacak_cm` 10, `topuk_cm` 28); cumba, kalkanlı uç, farklı uç
    eğimi, taşan veranda, girintili gövde, gövdedeki açık mahal ve kubbeyle birlikte yazılmaz (onaylı eskiz yalnız kapalı dikdörtgen
    gövdede dört yüzlü kırma, %33)."""
    c = ie.get("cati") or {}
    p = c.get("parapet")
    if p is None:
        return None
    if c.get("tip") != "kirma":
        raise PrefabrikCatiHatasi("parapet yalnız kırma çatıda (`cati.tip: kirma`; D-260)")
    if not isinstance(p, dict) or set(p) != PARAPET_ALANLARI:
        raise PrefabrikCatiHatasi("cati.parapet: {yukseklik_cm} yazılır (öteki ölçüler kural satırından; D-260)")
    yasak = sorted(a for a in ("cumbalar", "kalkan_ucu", "kirma_egimleri", "yontem") if c.get(a) is not None)
    yasak += sorted(a for a in ("verandalar", "girintiler", "acik_sinirlar", "dikmeler", "kubbeler") if ie.get(a))   # açık mahal, kubbe: eskiz yok
    if yasak:
        raise PrefabrikCatiHatasi(f"parapet: {', '.join(yasak)} ile birlikte çizilmez (onaylı eskiz yalnız kapalı dikdörtgen gövde; D-260)")
    h = p["yukseklik_cm"]
    if isinstance(h, bool) or not isinstance(h, (int, float)) or not 0 < h <= PARAPET["yukseklik_en_cok_cm"]:
        raise PrefabrikCatiHatasi(f"cati.parapet.yukseklik_cm: 0'dan büyük, en çok {PARAPET['yukseklik_en_cok_cm']:g} (yazılan {h!r})")
    for alan, deger in (("sacak_cm", PARAPET["makas_ucu_cm"]), ("topuk_cm", PARAPET["topuk_cm"]), ("egim_yuzde", PARAPET["egim_yuzde"])):
        if c.get(alan) is None or abs(float(c[alan]) - deger) > 1e-9:
            raise PrefabrikCatiHatasi(f"parapetli çatıda cati.{alan} {deger:g} yazılır (yazılan {c.get(alan)!r}; D-260)")
    if abs(PARAPET["makas_ucu_cm"] + PARAPET["dere_boslugu_cm"] + PARAPET["kalinlik_cm"] - PARAPET["cikma_cm"]) > 1e-9:
        raise PrefabrikCatiHatasi("parapet kural satırı: makas ucu + dere boşluğu + kalınlık çıkmaya eşit değil")
    return {"cikma": PARAPET["cikma_cm"], "kalinlik": PARAPET["kalinlik_cm"], "tavan_paneli": PARAPET["tavan_paneli_cm"],
            "alt": PARAPET["tavan_paneli_cm"], "yukseklik": float(h), "ust": PARAPET["tavan_paneli_cm"] + float(h)}


def genis_pencere_makasi(ie: dict) -> bool:
    """BK-169 (D-289; Lokman kartı 30 Aralık 2026 10:02:03 UTC "Evet, yalnız bu iki evde"): `cati.genis_pencere_makasi: "ortada"` → iki uçlu
    kırmanın kısa kenarındaki 251 cm'lik pencere panosunun ortasında kısa makas (`prefabrik_liste._iki_uclu_kirma_catilari`). Tanınmayan
    değer ve makas planı başka kuraldan gelen kırma hatadır (K21)."""
    c = ie.get("cati") or {}
    d = c.get("genis_pencere_makasi")
    if d is None:
        return False
    if d != GENIS_PENCERE_MAKASI["yer"]:
        raise PrefabrikCatiHatasi(f"cati.genis_pencere_makasi yalnız \"{GENIS_PENCERE_MAKASI['yer']}\" olur: {d!r} (D-289)")
    yasak = sorted(a for a in ("cumbalar", "kalkan_ucu", "yontem", "parapet") if c.get(a) is not None)
    if c.get("tip") != "kirma" or yasak:
        raise PrefabrikCatiHatasi("cati.genis_pencere_makasi yalnız iki uçlu kırma çatıda yazılır"
                                  + (f" ({', '.join(yasak)} ile birlikte olmaz)" if yasak else "") + "; D-289")
    return True


def ana_geri_cm(c: dict, plan: G.Plan | None) -> float | None:
    """İE-15 K6 (D-53 madde 7; Lokman, 5 Kasım 2026 07:19–10:15): cumbanın `ana_makas` "cumba_makasindan" ise ana makaslar kesilmez, geri
    çekilir: cumbanın baş makasının iç yüzünden 10 cm topukla başlar, arka saçak aynı; makas kısalır, mahyası arkaya kayar, ön saçak (verandanın
    üstü dahil) içeri çekilir, cumbanın iki yanında dere oluşur. Dönen: ana çatının ön kenarının (makasın topuklu ucunun) cumbanın cephesindeki
    dış yüzden uzaklığı (dış duvarın yarı kalınlığı + makas kalınlığının yarısı, `cumba_altindaki_ana_makas`); anahtar yoksa None (eski yol)."""
    u = next((u for u in (c.get("cumbalar") or []) if isinstance(u, dict) and "veranda" not in u), {})   # D-215: iki cumbada gövdenin cumbası
    if u.get("ana_makas") is None:
        return None
    if u["ana_makas"] not in ANA_MAKAS:
        raise PrefabrikCatiHatasi(f"cumbanın ana_makas'ı {u['ana_makas']!r}: {', '.join(ANA_MAKAS)} olur (yanlış çatı kurulmaz)")
    if float(u.get("cikinti_cm", 0)) != 0:
        raise PrefabrikCatiHatasi("cumbanın ana_makas'ı yalnız çıkıntısız cumbada (çıkıntılı cumbada ana çatı zaten geride)")
    if plan is None:
        raise PrefabrikCatiHatasi("cumbanın ana_makas'ı: dış duvar kalınlığı için plan gerekir")
    from .cati_capraz import bitis_kurali, yavru_kurali
    h = next(d.h for d in plan.duvarlar if d.tur == "dis")
    return h + (yavru_kurali()["kalinlik"] / 2 if bitis_kurali() == "yuz" else 0.0)


def pafta_yavrulari(u: dict) -> list[float] | None:
    """BK-49 (D-116; Lokman, kart 16 Kasım 2026 12:08:22 "Her ev kendi paftasındaki gibi"): çıkıntısız cumbanın makas planı evin
    paftasından. `yavru_makaslari_cm` cumbanın kalkan makasının arkasındaki yavru makasların boyları (cm, paftanın listesinden): makas sayısı
    1 + bu listenin uzunluğu, yerleri kalkan duvarının ekseninden 125,5 arayla (37 m² PA-39: [192], kalkan makası + yavru 192; 59 m² PA-41:
    [], yalnız kalkan makası). Yavru makasın yeri paftadaki gibi kalkan makasından 125,5 içeride, boyu paftanın listesinden; AP-06'nın kısa
    yavru kuralı (D-61) bu cumbada kurulmaz. Boy kalkan makasının boyundan kısa olmalı (`cati_capraz.cumba_makaslari` denetler; K21). Anahtar
    yoksa None: D-47'nin kuralı (derelerin birleştiği yere kadar 125,5 arayla) ve D-61 aynen; öteki evler değişmez."""
    if "yavru_makaslari_cm" not in u:
        return None
    y = u["yavru_makaslari_cm"]
    sayi = lambda q: isinstance(q, (int, float)) and not isinstance(q, bool)      # noqa: E731
    if not isinstance(y, list) or not all(sayi(v) and v > 0 for v in y):
        raise PrefabrikCatiHatasi(f"cumbanın yavru_makaslari_cm'si boyların listesi olur (cm, 0'dan büyük; boş liste: yalnız kalkan makası): {y!r}")
    if float(u.get("cikinti_cm", 0)) != 0 or u.get("ana_makas") is not None:
        raise PrefabrikCatiHatasi("cumbanın yavru_makaslari_cm'si yalnız çıkıntısız cumbada, ana_makas'sız (BK-49'un iki evi gibi)")
    return [float(v) for v in y]


def _cumba(c: dict, kutu: tuple, plan: G.Plan | None = None) -> tuple[list[float], list[float]]:
    """`cumbalar`'ın tek girişi → (ana çatının dikdörtgeni, cumba dikdörtgeni). Çıkıntı 0: ana çatı gövdenin kutusu, cumba onun kenarında
    sıfır derinlikli şerit. Çıkıntılı cumba (İE-17 PR-2, AP-22: veranda ve üstündeki cumba gövdeden 62,75 öne taşar): ana çatı kutunun o
    cephesinden `cikinti_cm` geride, cumba kutunun kenarından ana çatıya kadar (gövdenin girintisiyle denetlenir, `cati`).
    İE-15 K6 (`ana_makas` "cumba_makasindan", `ana_geri_cm`): ana çatının ayak izi o cepheden geri + saçak kadar geride (saçaklı ön kenarı
    cumbanın baş makasının iç yüzünde), cumba kutunun kenarından ana çatıya kadar; gövde değişmez (girinti denetimi yok)."""
    x0, y0, x1, y1 = kutu
    cs = c.get("cumbalar") or []
    if len(cs) != 1:
        raise PrefabrikCatiHatasi(f"beşik + cumba: bir cumba yazılır ({len(cs)} yazılmış; çift cumba yol haritasında sonra)")
    u = cs[0]
    fazla = sorted(set(u) - CUMBA_ALANLARI)
    if fazla:
        raise PrefabrikCatiHatasi(f"cumbada tanınmayan alan: {', '.join(fazla)} (yok sayılmaz; yanlış çatı çizilmez)")
    if u.get("egim_yuzde") is not None and float(u["egim_yuzde"]) != float(c["egim_yuzde"]):
        yuzde = lambda v: f"%{float(v):g}".replace(".", ",")
        raise PrefabrikCatiHatasi(f"cumba eğimi ana çatıdan farklı ({yuzde(u['egim_yuzde'])} ↔ {yuzde(c['egim_yuzde'])}): genel motorun "
                                  f"cumbası ana çatının eğimiyle kurulur; farklı eğimli cumba bu sürümde çizilmez")
    cephe = u.get("cephe")
    if cephe not in CEPHE_YAN:
        raise PrefabrikCatiHatasi(f"cumba cephesi on, arka, sol ya da sag olur: {cephe}")
    pafta_yavrulari(u)                                          # BK-49 (D-116): yazıldıysa biçimi denetlenir
    cik = float(u.get("cikinti_cm", 0))
    yon = "x" if cephe in ("on", "arka") else "y"               # D-30: tam panoya tamamlanan yönde eski köşe yenisine
    a, b = G.tamamla_gercek_cm(u["bas_cm"], yon), G.tamamla_gercek_cm(u["bit_cm"], yon)
    boy = (x1 - x0) if cephe in ("on", "arka") else (y1 - y0)
    derin = (y1 - y0) if cephe in ("on", "arka") else (x1 - x0)
    if not 0 <= a < b <= boy + 1e-6:
        raise PrefabrikCatiHatasi(f"cumba {cephe} cephesinde {a:g}–{b:g} cm; cephe {boy:g} cm")
    if not 0 <= cik < derin / 2:
        raise PrefabrikCatiHatasi(f"cumbanın çıkıntısı {cik:g} cm: 0 ya da gövdenin derinliğinin yarısından az olur")
    geri = ana_geri_cm(c, plan)
    if geri is not None:
        cik = geri + float(c.get("sacak_cm", 30))
    if cephe == "on":
        return [x0, y0 + cik, x1, y1], [x0 + a, y0, x0 + b, y0 + cik]
    if cephe == "arka":
        return [x0, y0, x1, y1 - cik], [x0 + a, y1 - cik, x0 + b, y1]
    if cephe == "sol":
        return [x0 + cik, y0, x1, y1], [x0, y0 + a, x0 + cik, y0 + b]
    return [x0, y0, x1 - cik, y1], [x1 - cik, y0 + a, x1, y0 + b]


def _veranda_cumbasi(u: dict, plan: G.Plan | None) -> list[float]:
    """Taşan verandanın üstündeki cumba (`cumbalar[]` öğesinde `veranda`: verandanın adı; verandanın `cati.tip`'i "cumba"): cumbanın ayak izi
    verandanın dikdörtgeni (kolonlar içinde); eğim, saçak ve topuk ana çatınınki. Lokman, 14 Kasım 2026 08:41–08:42 (45 m² ev, arka sundurma):
    "cumba çatısı gibi birleştireceksin vadi dere oluşacak böyle eğrelti olmayacak", "çapraz cumba çatısını nasıl çiziyorsan öyle çiz"."""
    fazla = sorted(set(u) - VERANDA_CUMBA_ALANLARI)
    if fazla:
        raise PrefabrikCatiHatasi(f"verandanın cumbasında yalnız cephe ve veranda yazılır ({', '.join(fazla)} yazılmış; yeri ve eğimi verandadan "
                                  "ve ana çatıdan)")
    if plan is None:
        raise PrefabrikCatiHatasi("verandanın cumbası: verandanın yeri için plan gerekir")
    v = next((v for v in plan.dis_verandalar if v["ad"] == u["veranda"]), None)
    if v is None:
        raise PrefabrikCatiHatasi(f"cumbanın verandası yok: {u['veranda']} (İş Emri `verandalar`'ında taşan veranda olmalı)")
    if v["cephe"] != u.get("cephe"):
        raise PrefabrikCatiHatasi(f"cumba {u.get('cephe')} cephesinde, verandası {v['ad']} {v['cephe']} cephesinde")
    if v["cati"]["tip"] != "cumba":
        raise PrefabrikCatiHatasi(f"veranda {v['ad']}: çatısı cumba değil ({v['cati']['tip']}); cumbanın verandasında `cati.tip` cumba yazılır")
    return [float(t) for t in v["rect"]]


def tek_veranda_cumbasi(c: dict) -> bool:
    """Ana çatının tek cumbası taşan verandanın cumbası mı (`cumbalar` tek öğe, `veranda` ile; D-109). Liste ve IFC buna göre yol seçer."""
    cs = c.get("cumbalar") or []
    return c.get("tip") == "besik_cumba" and len(cs) == 1 and isinstance(cs[0], dict) and "veranda" in cs[0]


def _kose_verandasi_cumbasi(u: dict, kutu: tuple, plan: G.Plan | None) -> list[float]:
    """D-109 (BK-40): köşe boşluğundan taşan verandanın (`verandalar[].nis`) çatısı ana çatının tek cumbası, gövdenin cumbası olmadan.
    Ayak izi verandanın taşan dikdörtgeni (`_veranda_cumbasi`); boşluk gövdede, ana çatının altında. Lokman, kart 16 Kasım 2026 08:05:51
    "52/55 öneri doğru, 67 böyle" (soru: "Köşe verandasının çatısı bu eskizdeki gibi mi olsun?"; eskiz: veranda çatısı ana çatının cumbası,
    iki vadiyle ana çatıya girer). Başka taşan verandada gövde cumbası olmadan veranda cumbası PC-38'in hatası (K21)."""
    r = _veranda_cumbasi(u, plan)
    v = next(v for v in plan.dis_verandalar if v["ad"] == u["veranda"])
    x0, y0, x1, y1 = kutu
    bitisik = {"on": r[3] == y0, "arka": r[1] == y1, "sol": r[2] == x0, "sag": r[0] == x1}[u["cephe"]]
    if not bitisik:
        raise PrefabrikCatiHatasi(f"veranda {v['ad']}: cumbası ana çatının {u['cephe']} kenarına bitişik değil ({r} ↔ ana çatı {list(kutu)})")
    return r


def cumba_dikdortgenleri(c: dict, kutu: tuple, plan: G.Plan | None = None) -> tuple[list[float], list[list[float]]]:
    """`cumbalar` → (ana çatının dikdörtgeni, [cumba dikdörtgeni, …]). Tek cumba `_cumba` (eski yol, aynen). İki cumba (14 Kasım 2026, 45 m² ev:
    önde gövdenin cumbası, arkada sundurmanın cumbası): ana çatının iki karşı saçak yüzünde; her biri tek cumbanın kuralıyla kurulur, ana çatı
    iki çıkıntının arasında. Taşan verandanın cumbası `veranda` ile (`_veranda_cumbasi`). Gövdenin cumbası çıkıntısız olursa
    ana makasları geri çekilir (`ana_makas`; D-215, BK-120, TK-17 Seçenek 6: Lokman kart 7 Aralık 2026 11:16:21 "Doğru, böyle olsun"); öteki
    çıkıntısız gövde cumbası iki cumbada hata."""
    cs = c.get("cumbalar") or []
    veranda_var = any(isinstance(u, dict) and "veranda" in u for u in cs)
    if len(cs) == 1 and veranda_var:                                            # D-109 (BK-40): köşe boşluğundan taşan verandanın tek cumbası
        return list(kutu), [_kose_verandasi_cumbasi(cs[0], kutu, plan)]
    if len(cs) != 2 or not veranda_var:                                         # verandasız: eski yol (iki gövde cumbası orada hata)
        if veranda_var:
            raise PrefabrikCatiHatasi("verandanın cumbası yalnız gövdenin çıkıntılı cumbasıyla birlikte, ikinci cumba olarak yazılır (PC-38)")
        ana, cumba = _cumba(c, kutu, plan)
        return ana, [cumba]
    if KARSI.get(cs[0].get("cephe")) != cs[1].get("cephe"):
        raise PrefabrikCatiHatasi(f"iki cumba ana çatının karşı iki saçak yüzünde olur ({cs[0].get('cephe')}, {cs[1].get('cephe')} yazılmış)")
    if sum("veranda" in u for u in cs) != 1:
        raise PrefabrikCatiHatasi("iki cumbanın biri gövdenin çıkıntılı cumbası, öteki taşan verandanın cumbası (`veranda`) olur (PC-38); "
                                  "iki veranda cumbası bu sürümde yok")
    if not all(float(u.get("cikinti_cm") or 0) > 0 or u.get("ana_makas") is not None for u in cs if "veranda" not in u):
        raise PrefabrikCatiHatasi("veranda cumbasının karşısındaki gövde cumbası çıkıntılı olur (`cikinti_cm` > 0; PC-38, 45 m² ev); "
                                  "çıkıntısız gövde cumbasıyla iki cumba bu sürümde yok")
    ana, rs = list(kutu), []
    for u in cs:
        if "veranda" in u:
            rs.append(_veranda_cumbasi(u, plan))
            continue
        a_, r = _cumba({**c, "cumbalar": [u]}, kutu, plan)
        ana = [max(ana[0], a_[0]), max(ana[1], a_[1]), min(ana[2], a_[2]), min(ana[3], a_[3])]
        rs.append(r)
    for u, r in zip(cs, rs):
        bitisik = {"on": r[3] == ana[1], "arka": r[1] == ana[3], "sol": r[2] == ana[0], "sag": r[0] == ana[2]}[u["cephe"]]
        if not bitisik:
            raise PrefabrikCatiHatasi(f"{u['cephe']} cumbası ana çatının kenarına bitişik değil ({r} ↔ ana çatı {ana})")
    return ana, rs


def _iki_cumba(ana: list, rs: list, mahya: str, c: dict, H0: float, k: dict) -> dict:
    """İki cumbalı çatı: her cumba tek cumbanın üreticisiyle (`cati_uretici.uret`, "cumba") aynı ana çatıya kurulur; çatı, birincinin girdiği
    ana yüz ve onun cumbası + ikincinin girdiği karşı yüz ve onun cumbası. Ana çatının uç kalkanları iki kurulumun aralıklarının birleşimi
    (cumba bir uçla aynı hizadaysa kalkan onun yanını da örter). İkinci cumbanın yüzleri "cumba 2 …" adını alır."""
    from .genel import cati_uretici as CU
    us = []
    for r in rs:
        try:
            us.append(CU.uret([ana, r], "cumba", mahya=mahya, egim_yuzde=float(c["egim_yuzde"]), duvar_ustu=H0, kural=k))
        except CU.CatiHatasi as e:
            raise PrefabrikCatiHatasi(str(e))
    u1, u2 = us
    ana_ad = {d["ad"] for d in u1["duzlemler"] if d["ad"].startswith("ana ")}
    giris1 = next(d["ad"] for d in u1["duzlemler"] if d["ad"].startswith("ana ") and len(d["plan"]) > 4)
    giris2 = next(d["ad"] for d in u2["duzlemler"] if d["ad"].startswith("ana ") and len(d["plan"]) > 4)
    if giris1 == giris2 or giris2 not in ana_ad:
        raise PrefabrikCatiHatasi("iki cumba ana çatının aynı yüzüne giriyor; karşı iki yüzde olmalı")
    yeni = lambda ad: ad.replace("cumba ", "cumba 2 ", 1) if ad.startswith("cumba ") else ad
    duz = [d for d in u1["duzlemler"] if d["ad"] != giris2]
    duz += [dict(d, ad=yeni(d["ad"])) for d in u2["duzlemler"] if d["ad"] == giris2 or not d["ad"].startswith("ana ")]
    kal, uc2 = [], {kk["ad"]: kk for kk in u2["kalkanlar"]}
    for kk in u1["kalkanlar"]:
        o = uc2.pop(kk["ad"], None) if not kk["ad"].startswith("cumba") else None
        if o is not None:
            kk = dict(kk, aralik=[min(kk["aralik"][0], o["aralik"][0]), max(kk["aralik"][1], o["aralik"][1])])
        kal.append(kk)
    kal += [dict(kk, ad=kk["ad"].replace("cumbanın", "cumba 2'nin", 1), ust=[yeni(a) for a in kk["ust"]]) for kk in uc2.values()]
    return dict(u1, duzlemler=duz, kalkanlar=kal)


def _kirma_farkli(kutu: tuple, mahya: str, e: float, uc: dict, b: dict, k: dict) -> list[dict]:
    """Uç yüzleri farklı eğimli kırma: ana iki yüz `e`, uçlar `uc` (yüzde). Kanonik yön mahya x boyunca (uçlar sol / sağ); mahya y boyunca
    çatı devrik kurulup geri çevrilir (`cati_ortak.devrik`; uçlar ön / arka). Mahya yüksekliği ana yüzden: R = (derinlik / 2 + saçak) · e;
    uçta kırma çizgisinin plandaki boyu R / e_uç."""
    from .genel import cati_ortak as CO
    x0, y0, x1, y1 = kutu
    adlar = ("sol", "sag") if mahya == "x" else ("on", "arka")
    if set(uc) != set(adlar):
        raise PrefabrikCatiHatasi(f"kırma: uç eğimleri {', '.join(adlar)} için yazılır ({', '.join(sorted(uc))} yazılmış)")
    lo, hi = k["egim_yuzde_aralik"]
    for ad in adlar:
        if not lo <= float(uc[ad]) <= hi:
            raise PrefabrikCatiHatasi(f"kırma: {ad} yüzünün eğimi %{uc[ad]:g} aralık dışı (%{lo}–%{hi})")
    if mahya == "y":                                  # devrik: x ↔ y
        x0, y0, x1, y1 = y0, x0, y1, x1
    e0, e1 = float(uc[adlar[0]]) / 100, float(uc[adlar[1]]) / 100
    S = b["S"]
    X0, Y0, X1, Y1 = x0 - S, y0 - S, x1 + S, y1 + S
    ym = (Y0 + Y1) / 2
    R = (ym - Y0) * e
    xa, xb = X0 + R / e0, X1 - R / e1
    if xb - xa < float(k["kirma_mahya_en_az_cm"]):
        raise PrefabrikCatiHatasi(f"kırma: mahya {xb - xa:.1f} cm (uç eğimleriyle); en az {k['kirma_mahya_en_az_cm']:g} cm")
    duz = [CO.duzlem(b, "güney", [[X0, Y0], [X1, Y0], [xb, ym], [xa, ym]], [0, 1], {"y": Y0}, "güney yüzü"),
           CO.duzlem(b, "kuzey", [[xa, ym], [xb, ym], [X1, Y1], [X0, Y1]], [0, -1], {"y": Y1}, "kuzey yüzü"),
           CO.duzlem(b, "batı", [[X0, Y0], [xa, ym], [X0, Y1]], [1, 0], {"x": X0}, "batı kırması", egim=e0),
           CO.duzlem(b, "doğu", [[X1, Y0], [X1, Y1], [xb, ym]], [-1, 0], {"x": X1}, "doğu kırması", egim=e1)]
    if mahya == "y":
        duz = CO.devrik({"duzlemler": duz, "kalkanlar": []})["duzlemler"]
    return duz


def _tek_uclu_kirma(kutu: tuple, mahya: str, uc: str, b: dict, k: dict) -> tuple[list[dict], list[dict]]:
    """İE-29 (AP-27): bir ucu kalkan, öteki ucu kırma; eşit eğim (kırma çizgileri 45°). Kanonik yön mahya x (kalkan sol ya da sağda);
    mahya y boyunca çatı devrik kurulup geri çevrilir (kalkan ön ya da arkada). Saçak her yanda S, kalkanlı uçta da (`cati_besik` gibi;
    kalkan dış duvarın dış yüzünde). Mahya kalkanlı uçtaki saçaktan kırmanın tepesine: uzun kenar + 2 S − (derinlik / 2 + S)."""
    from .genel import cati_ortak as CO
    if uc not in KALKAN_UCLARI[mahya]:
        raise PrefabrikCatiHatasi(f"tek uçlu kırma: kalkan ucu mahya {mahya} boyunca {' ya da '.join(KALKAN_UCLARI[mahya])} olur ({uc} yazılmış)")
    x0, y0, x1, y1 = kutu
    if mahya == "y":                                  # devrik: x ↔ y (ön ↔ sol, arka ↔ sağ)
        x0, y0, x1, y1 = y0, x0, y1, x1
    bati = uc in ("sol", "on")
    S = b["S"]
    X0, Y0, X1, Y1 = x0 - S, y0 - S, x1 + S, y1 + S
    ym = (Y0 + Y1) / 2
    yari = ym - Y0
    if (X1 - X0) - yari < float(k["kirma_mahya_en_az_cm"]):
        raise PrefabrikCatiHatasi(f"tek uçlu kırma: mahya {(X1 - X0) - yari:.1f} cm; en az {k['kirma_mahya_en_az_cm']:g} cm")
    if bati:                                          # kalkan batıda, kırma doğuda
        xb = X1 - yari
        duz = [CO.duzlem(b, "güney", [[X0, Y0], [X1, Y0], [xb, ym], [X0, ym]], [0, 1], {"y": Y0}, "güney yüzü"),
               CO.duzlem(b, "kuzey", [[X0, ym], [xb, ym], [X1, Y1], [X0, Y1]], [0, -1], {"y": Y1}, "kuzey yüzü"),
               CO.duzlem(b, "doğu", [[X1, Y0], [X1, Y1], [xb, ym]], [-1, 0], {"x": X1}, "doğu kırması")]
        kal = [CO.kalkan("batı kalkanı", "x", x0, (y0, y1), "dogu", ["güney", "kuzey"])]
    else:                                             # kalkan doğuda, kırma batıda
        xa = X0 + yari
        duz = [CO.duzlem(b, "güney", [[X0, Y0], [X1, Y0], [X1, ym], [xa, ym]], [0, 1], {"y": Y0}, "güney yüzü"),
               CO.duzlem(b, "kuzey", [[xa, ym], [X1, ym], [X1, Y1], [X0, Y1]], [0, -1], {"y": Y1}, "kuzey yüzü"),
               CO.duzlem(b, "batı", [[X0, Y0], [xa, ym], [X0, Y1]], [1, 0], {"x": X0}, "batı kırması")]
        kal = [CO.kalkan("doğu kalkanı", "x", x1, (y0, y1), "bati", ["güney", "kuzey"])]
    if mahya == "y":
        c = CO.devrik({"duzlemler": duz, "kalkanlar": kal})
        duz, kal = c["duzlemler"], c["kalkanlar"]
    return duz, kal


def _zarf_katsayi(d: dict) -> tuple[float, float, float]:
    """Düzlemin yüksekliği z = a·x + b·y + c (saçak çizgisinden, yukarı yönüyle)."""
    u, s, e = d["yukari"], d["sacak"], float(d["egim"])
    a, b = e * u[0], e * u[1]
    return a, b, float(d["sacak_kotu"]) - (a * s["x"] if "x" in s else b * s["y"])


def _alti(d1: dict, d2: dict):
    """Planda d1'in d2'den alçak (ya da eşit) olduğu yarı düzlem (shapely)."""
    import math
    from shapely.geometry import Polygon, box
    B_ = 1e5
    a1, b1, c1 = _zarf_katsayi(d1)
    a2, b2, c2 = _zarf_katsayi(d2)
    A, B, C = a1 - a2, b1 - b2, c1 - c2                       # A·x + B·y + C <= 0
    n = math.hypot(A, B)
    if n < 1e-12:
        return box(-B_, -B_, B_, B_) if C <= 1e-9 else Polygon()
    A, B, C = A / n, B / n, C / n
    px, py, tx, ty = -C * A, -C * B, -B, A
    return Polygon([(px + tx * B_, py + ty * B_), (px - tx * B_, py - ty * B_),
                    (px - tx * B_ - A * B_, py - ty * B_ - B * B_), (px + tx * B_ - A * B_, py + ty * B_ - B * B_)])


def _kirma_cumba(u: dict, ana: list, cumba: list, mahya: str, b: dict) -> dict:
    """BK-124 (D-219; Lokman, 7 Aralık 2026 15:34:50 UTC, TK-18 Seçenek 3: "seçenek 3 'ü sağdan ve soldan kır cumba kalsın ona dokunma"):
    beşik + çıkıntısız cumbanın (`ana_makas` cumba_makasindan) ana çatısının iki ucu kırma olur; cumba aynen kalır. Kurulum: beşik + cumba
    çatısı (`cati_uretici`, "cumba") kurulur; ana çatının iki uç kalkanı yerine iki kırma yüzü gelir (saçak dış yüzden S, ana yüzlerin
    eğimi; kırma çizgileri 45°). Yüzler zarfla bölünür: ana çatı = ana yüzlerin en alçağı, cumba = cumba yüzlerinin en alçağı, çatı =
    ikisinin yükseği. Cumbanın bir yüzü bir kırma yüzüyle aynı düzlemdeyse (cumba evin ucuna dayanıyorsa) tek yüz olur, adı kırma yüzünün
    adıdır. Cumbanın alnındaki kalkan aynen kalır."""
    from shapely.geometry import box
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    from .genel import cati_ortak as CO
    S = b["S"]
    X0, Y0, X1, Y1 = ana[0] - S, ana[1] - S, ana[2] + S, ana[3] + S
    R = box(X0, Y0, X1, Y1)
    ana_d = [d for d in u["duzlemler"] if d["ad"].startswith("ana ")]
    cum_d = [d for d in u["duzlemler"] if d["ad"].startswith("cumba ")]
    if len(ana_d) != 2 or len(cum_d) != 2:
        raise PrefabrikCatiHatasi("kırma + cumba: beşik + cumba çatısı iki ana, iki cumba yüzüyle kurulmadı")
    if mahya == "x":
        uc = [CO.duzlem(b, "ana batı kırması", [[X0, Y0], [X0, Y1]], [1, 0], {"x": X0}, "ana çatının batı kırması"),
              CO.duzlem(b, "ana doğu kırması", [[X1, Y0], [X1, Y1]], [-1, 0], {"x": X1}, "ana çatının doğu kırması")]
    else:
        uc = [CO.duzlem(b, "ana güney kırması", [[X0, Y0], [X1, Y0]], [0, 1], {"y": Y0}, "ana çatının güney kırması"),
              CO.duzlem(b, "ana kuzey kırması", [[X0, Y1], [X1, Y1]], [0, -1], {"y": Y1}, "ana çatının kuzey kırması")]
    ana_t = ana_d + uc
    bolge = {}
    for d in ana_t:
        r = R
        for o in ana_t:
            if o is not d:
                r = r.intersection(_alti(d, o))
        bolge[d["ad"]] = r
    cx0, cy0, cx1, cy1 = cumba[0] - S, cumba[1] - S, cumba[2] + S, cumba[3] + S
    xm, ym = (X0 + X1) / 2, (Y0 + Y1) / 2                       # cumba ana mahyayı geçmez (beşikte üretici denetler): şerit mahyaya kadar
    if mahya == "x":
        serit = box(cx0, cy0, cx1, ym) if (cy0 + cy1) / 2 < ym else box(cx0, ym, cx1, cy1)
    else:
        serit = box(cx0, cy0, xm, cy1) if (cx0 + cx1) / 2 < xm else box(xm, cy0, cx1, cy1)
    serit = serit.intersection(unary_union([R, box(cx0, cy0, cx1, cy1)]))
    disari = serit.difference(R)
    for d in cum_d:
        r = serit
        for o in cum_d:
            if o is not d:
                r = r.intersection(_alti(d, o))
        ust = unary_union([_alti(o, d) for o in ana_t])            # cumba ana zarfın üstünde (ya da ana çatının dışında)
        bolge[d["ad"]] = r.intersection(unary_union([ust, disari]))
    cumba_b = unary_union([bolge[d["ad"]] for d in cum_d])
    for d in ana_t:
        bolge[d["ad"]] = bolge[d["ad"]].difference(cumba_b)
    ad_degis = {}
    for d in cum_d:                                                 # cumba ucun kırma yüzüyle aynı düzlemde: tek yüz
        es = next((o for o in uc if all(abs(p - q) < 1e-6 for p, q in zip(_zarf_katsayi(d), _zarf_katsayi(o)))), None)
        if es is not None:
            bolge[es["ad"]] = unary_union([bolge[es["ad"]], bolge.pop(d["ad"])])
            ad_degis[d["ad"]] = es["ad"]
            es["not"] = f"{es['not']}; cumbanın {d['ad'].split(' ', 1)[1]} yüzüyle tek düzlem"
    duz = []
    for d in ana_t + cum_d:
        if d["ad"] not in bolge:
            continue
        g = bolge[d["ad"]].buffer(0.01, join_style=2).buffer(-0.01, join_style=2).simplify(0.01)
        if g.is_empty or g.area < 1.0:
            continue
        if g.geom_type != "Polygon" or len(g.interiors):
            raise PrefabrikCatiHatasi(f"kırma + cumba: '{d['ad']}' yüzü tek parça değil; çatı kurulmadı (yanlış çatı çizilmez)")
        pts = list(orient(g, 1.0).exterior.coords)[:-1]           # saat yönünün tersine (üreticilerin düzlemleri gibi)
        duz.append(dict(d, plan=[[CO.r2(x), CO.r2(y)] for x, y in CO.sade([list(p) for p in pts])]))
    kal = [dict(k, ust=[ad_degis.get(a, a) for a in k["ust"]]) for k in u["kalkanlar"] if k["ad"].startswith("cumba")]
    return dict(u, tip="kirma", duzlemler=duz, kalkanlar=kal)


def ana_karkasi(duz: list[dict]) -> list[dict]:
    """Çapraz cumbada ana çatının aşıkları cumbanın arkasında kesilmez (D-135, BK-62; Lokman, 20 Kasım 2026 07:12: "ana makasdaki aşıklar cumbanın
    arkasına gelince kesilmez devam eder ... baştan sona kadar devam eder yarım bırakılmaz"). Ana çatının makasları cumbanın altından da
    geçer (`cati_capraz`); ana yüzün görünen kısmı cumbanın oturduğu yerde kesik olsa da makaslarla taşınan kısmı (`karkas`,
    `cati_genel.duzlem_kur`) cumbanın altındaki parçayla birlikte tam yüzdür. Karkas = görünen yüz ∪ (yüzün dışbükey zarfı ∩ cumba
    yüzleri). Aşık sıraları (`cati_genel.asik_siralari`: liste, kart modeli, montaj paftası ve rehber) bu kısmı okur; çizim, kaplama ve
    kenarlar görünen yüzden aynen."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    cumba = unary_union([Polygon(d["plan"]) for d in duz if not d["ad"].startswith("ana ")])
    if cumba.is_empty:
        return duz
    out = []
    for d in duz:
        if d["ad"].startswith("ana ") and not d.get("karkas"):
            yuz = Polygon(d["plan"])
            dolu = yuz.union(yuz.convex_hull.intersection(cumba)).buffer(0.01, join_style=2).buffer(-0.01, join_style=2).simplify(0.01)
            if dolu.geom_type == "Polygon" and dolu.area - yuz.area > 1.0:
                d = dict(d, karkas=[[round(x, 4), round(y, 4)] for x, y in list(dolu.exterior.coords)[:-1]])
        out.append(d)
    return out


def veranda_panelleri(plan: G.Plan, ie: dict) -> tuple[list[dict], dict | None]:
    """BK-102 (D-193; Lokman, 1 Aralık 2026 13:48:11: "62 m² nin çatı şekli olacak seçenek 1 deki panel olacak hiç bozmayacaksın paneli"):
    beşik + tek gövde cumbasında `cati.veranda_panelleri` [{mahal, tip tek_yon, egim_yuzde, yuksek_yan, sacak_cm}] → (paneller, gölge İş
    Emri). Panel beşik ana çatıdaki açık mahal panelinin aynısıdır: tanımı o kodla kurulur (`cati_serit.mahal_catilari`, AP-09), beşik
    tipli gölge İş Emri'yle; ayak izi de aynı gölgeyle (`cati_serit.cati_izi`: verandanın kutusu izden çıkar). `cati.mahal_catilari` beşik
    dışı çatıda eskisi gibi tanınmayan alandır (İE-17 PR-2, M-07). Anahtar yoksa ([], None). Yalnız tek_yon; köşe kırması, iki cumba, veranda
    cumbası ve `ana_makas` ile birlikte yok (hata)."""
    c = ie.get("cati") or {}
    lst = c.get("veranda_panelleri")
    if lst is None:
        return [], None
    if c.get("tip") != "besik_cumba":
        raise PrefabrikCatiHatasi("cati.veranda_panelleri yalnız beşik + cumba çatıda yazılır (beşikte cati.mahal_catilari; yok sayılmaz)")
    if not isinstance(lst, list) or not lst:
        raise PrefabrikCatiHatasi("cati.veranda_panelleri boş yazılmaz; dolu bir liste olur (yok sayılmaz)")
    if any(not isinstance(g, dict) or g.get("tip") != "tek_yon" for g in lst):
        raise PrefabrikCatiHatasi("beşik + cumba çatıda veranda paneli yalnız tek_yon (tek eğimli panel) olur; köşe kırması yok (yok sayılmaz)")
    if len(c.get("cumbalar") or []) != 1 or tek_veranda_cumbasi(c) or ana_geri_cm(c, plan) is not None:
        raise PrefabrikCatiHatasi("veranda paneli tek gövde cumbasıyla çizilir; veranda cumbası, iki cumba ve `ana_makas` ile birlikte "
                                  "bu sürümde yok")
    from .cati_serit import mahal_catilari
    golge = {**ie, "cati": {k: v for k, v in c.items() if k in ALANLAR and k != "tip"} | {"tip": "besik", "mahal_catilari": lst}}
    return mahal_catilari(plan, golge), golge


def cati(plan: G.Plan, ie: dict, parapetli: bool = False) -> dict:
    """Beşik dışı ana çatı → genel motorun `cati` biçimi. Dönen sözlük `sunum.cati_tanimi`'nin beşik çatısının anahtarlarında,
    ek olarak `tip_adi`, `ust_pay` ve `kalkanlar` (`cati_genel.cati_kur` ve `cephe_gorunus` okur)."""
    from .genel import cati_uretici as CU
    ie = G.vadili_veranda(ie)                      # BK-140 (D-244): saçak duvarındaki veranda beşiği ana çatının cumbası
    c = ie.get("cati") or {}
    tip = c.get("tip", "besik")
    if tip not in TIPLER:
        raise PrefabrikCatiHatasi(f"çatı tipi '{tip}' prefabrik çatıda yok (beşik `sunum.cati_tanimi`; {', '.join(TIPLER)} burada)")
    fazla = sorted(set(c) - ALANLAR - TIP_ALANI[tip])
    if fazla:
        raise PrefabrikCatiHatasi(f"{TIP_ADI[tip]} çatıda tanınmayan alan: {', '.join(fazla)} (yok sayılmaz; yanlış çatı çizilmez)")
    if c.get("parapet") is not None:                           # BK-152 (D-260): parapeti yalnız ön onay çiziminin görünüşü bilir
        parapet(ie)                                            # (`parapetli=True`); liste, 3D, kart ve bayi paftası parapetsiz çatı kurmaz
        if not parapetli:
            raise PrefabrikCatiHatasi("parapetli çatı bu çıktıda yok: kural yalnız ön onay çiziminin görünüşlerinde (D-260); "
                                      "parapetsiz çatı kurulmaz (yanlış liste ve model çıkmaz)")
    if c.get("egim_yuzde") is None:
        raise PrefabrikCatiHatasi(f"{TIP_ADI[tip]} çatının eğimi paftadan yazılır (`cati.egim_yuzde`; varsayılan yok)")
    k = dict(CU.kurallar())
    k["sacak_cm"] = float(c.get("sacak_cm", 30))
    k["topuk_cm"] = float(c.get("topuk_cm", 10))
    H0 = float((ie.get("yapi") or {}).get("duvar_yuksekligi_cm", 250))
    kutu = tuple(float(v) for v in G.govde_kutusu(plan))
    mahya = "y" if c.get("makas_ekseni", "x") == "x" else "x"
    mc, golge = [], None
    if c.get("veranda_panelleri") is not None:                 # BK-102 (D-193): gömme verandanın tek eğimli paneli; ana çatı ve cumba onu örtmez
        mc, golge = veranda_panelleri(plan, ie)
    if "yontem" in c and c["yontem"] not in YONTEMLER:
        raise PrefabrikCatiHatasi(f"çatı yöntemi '{c['yontem']}' yok ({', '.join(YONTEMLER)})")
    kirma_cumba = tip == "kirma" and c.get("cumbalar") is not None
    if kirma_cumba:                                             # BK-124 (D-219): kırma ana çatı + geri çekilen çıkıntısız cumba (TK-18 Seçenek 3)
        cs = c["cumbalar"]
        if c.get("kalkan_ucu") is not None or c.get("kirma_egimleri") or "yontem" in c:
            raise PrefabrikCatiHatasi("kırma + cumba: `kalkan_ucu`, `kirma_egimleri` ve `yontem` bu sürümde yok (iki uç kırma, eşit eğim)")
        if not isinstance(cs, list) or len(cs) != 1 or not isinstance(cs[0], dict) or "veranda" in cs[0]:
            raise PrefabrikCatiHatasi("kırma + cumba: bir gövde cumbası yazılır (veranda cumbası ve iki cumba bu sürümde yok)")
        if cs[0].get("ana_makas") is None or float(cs[0].get("cikinti_cm") or 0) != 0:
            raise PrefabrikCatiHatasi("kırma + cumba: yalnız çıkıntısız cumba, `ana_makas: cumba_makasindan` ile (Lokman'ın gördüğü tek biçim)")
        if plan.girintili:
            raise PrefabrikCatiHatasi("kırma + cumba: girintili gövde bu sürümde yok")
        from .genel import cati_ortak as CO
        ana, cumba = _cumba(c, kutu, plan)
        ayak = [ana, cumba]
        try:
            u0 = CU.uret(ayak, "cumba", mahya=mahya, egim_yuzde=float(c["egim_yuzde"]), duvar_ustu=H0, kural=k)
        except CU.CatiHatasi as e:
            raise PrefabrikCatiHatasi(f"kırma + cumba: {e}")
        u = _kirma_cumba(u0, ana, cumba, mahya, CO.baglam(k, round(float(c["egim_yuzde"]) / 100, 5), H0))
    elif tip == "kirma" and c.get("yontem") == "kenar":           # BK-64 (D-139, PC-50): girintili gövdede kırma, düz iskeletle
        if c.get("kalkan_ucu") is not None or c.get("kirma_egimleri"):
            raise PrefabrikCatiHatasi("kenar yöntemli kırmada `kalkan_ucu` ve `kirma_egimleri` bu sürümde yok (bütün yüzler aynı eğimde)")
        from . import cati_iskelet as CI
        from .cati_serit import cati_izi
        iz = cati_izi(plan, ie)
        e = round(float(c["egim_yuzde"]) / 100, 5)
        try:
            duz0 = CI.duzlemler(iz, k["sacak_cm"], e, H0 + k["topuk_cm"])
        except CI.IskeletHatasi as h:
            raise PrefabrikCatiHatasi(f"kırma (kenar yöntemi): {h}") from None
        bulgu = CI.denetle(duz0, iz, k["sacak_cm"])
        if bulgu:
            raise PrefabrikCatiHatasi(f"kırma (kenar yöntemi) çatı denetimden geçmedi: {'; '.join(bulgu)}")
        return {"tip": "kirma", "tip_adi": TIP_ADI[tip], "tip_kaynak": "BK-64 düz iskelet (motor/cati_iskelet.py; D-139)", "yontem": "kenar",
                "sacak": k["sacak_cm"], "topuk": k["topuk_cm"], "duvar_ustu": H0, "ust_pay": UST_PAY_CM, "duzlemler": duz0, "kalkanlar": []}
    elif tip == "kirma" and c.get("kalkan_ucu") is not None:   # İE-29: tek uçlu kırma (AP-27); genel motorun üreticisi değişmez
        if c.get("kirma_egimleri"):
            raise PrefabrikCatiHatasi("tek uçlu kırmada uç eğimi (`kirma_egimleri`) bu sürümde yok: kırma yüzü ana yüzlerin eğiminde")
        from .genel import cati_ortak as CO
        lo, hi = k["egim_yuzde_aralik"]
        if not lo <= float(c["egim_yuzde"]) <= hi:
            raise PrefabrikCatiHatasi(f"tek uçlu kırma: eğim %{c['egim_yuzde']:g} aralık dışı (%{lo}–%{hi})")
        ayak = [list(kutu)]
        e = round(float(c["egim_yuzde"]) / 100, 5)
        duz0, kal0 = _tek_uclu_kirma(kutu, mahya, c["kalkan_ucu"], CO.baglam(k, e, H0), k)
        u = {"tip": "kirma", "sacak": k["sacak_cm"], "topuk": k["topuk_cm"], "duvar_ustu": H0, "panel_kalinligi": k["panel_kalinligi_cm"],
             "duzlemler": duz0, "kalkanlar": kal0}
    elif tip == "kirma":
        ayak = [list(kutu)]
        try:
            u = CU.uret(ayak, "kirma", mahya=mahya, egim_yuzde=float(c["egim_yuzde"]), duvar_ustu=H0, kural=k)
        except CU.CatiHatasi as e:
            raise PrefabrikCatiHatasi(f"kırma çatı: {e}")
        if c.get("kirma_egimleri"):                  # uç yüzler paftadaki eğimle (ana yüzler ve mahya yönü üreticinin denetiminden geçti)
            from .genel import cati_ortak as CO
            u["duzlemler"] = _kirma_farkli(kutu, mahya, round(float(c["egim_yuzde"]) / 100, 5), dict(c["kirma_egimleri"]),
                                           CO.baglam(k, round(float(c["egim_yuzde"]) / 100, 5), H0), k)
    elif tek_veranda_cumbasi(c):                                                  # D-109 (BK-40): köşe boşluğundan taşan verandanın cumbası
        ana, rs = cumba_dikdortgenleri(c, kutu, plan)
        from shapely.geometry import box
        from .cati_serit import cati_izi
        fark = cati_izi(plan).symmetric_difference(box(*ana).union(box(*rs[0]))).area
        if fark > 1.0:
            raise PrefabrikCatiHatasi(f"veranda cumbası: gövdenin ve verandanın dış çizgisi ana çatı ile cumbanın birleşimi değil ({fark:.0f} cm² fark)")
        ayak = [ana, rs[0]]
        try:
            u = CU.uret(ayak, "cumba", mahya=mahya, egim_yuzde=float(c["egim_yuzde"]), duvar_ustu=H0, kural=k)
        except CU.CatiHatasi as e:
            raise PrefabrikCatiHatasi(str(e))
    elif len(c.get("cumbalar") or []) == 2 and any(isinstance(u, dict) and "veranda" in u for u in c["cumbalar"]):   # PC-38: gövde + veranda cumbası
        ana, rs = cumba_dikdortgenleri(c, kutu, plan)
        from shapely.geometry import box
        from shapely.ops import unary_union
        from .cati_serit import cati_izi
        geri_ = ana_geri_cm(c, plan)                    # D-215: geri çekilen ana çatıda gövde kutusu (tek cumbadaki gibi girinti yok)
        fark = cati_izi(plan).symmetric_difference(unary_union([box(*(kutu if geri_ is not None else ana))] + [box(*r) for r in rs])).area
        if fark > 1.0:
            raise PrefabrikCatiHatasi(f"iki cumba: gövdenin ve verandanın dış çizgisi ana çatı ile cumbaların birleşimi değil ({fark:.0f} cm² fark)")
        ayak = [ana, *rs]
        u = _iki_cumba(ana, rs, mahya, c, H0, k)
    else:
        ana, cumba = _cumba(c, kutu, plan)
        if mc or (ana != list(kutu) and ana_geri_cm(c, plan) is None) or plan.girintili:                   # çıkıntılı cumba: gövde = ana çatı + cumba (girinti cumbanın yanında)
            from shapely.geometry import box
            from .cati_serit import cati_izi
            fark = cati_izi(plan, golge).symmetric_difference(box(*ana).union(box(*cumba))).area
            if fark > 1.0:
                ne = ("beşik + cumba (verandası panelli)" if mc else "beşik + cumba (ana makaslar cumba makasının arkasından)" if ana_geri_cm(c, plan) is not None else
                      "çıkıntılı cumba" if ana != list(kutu) else "beşik + cumba (girintili gövde)")
                raise PrefabrikCatiHatasi(f"{ne}: gövdenin dış "
                                          f"çizgisi ana çatı ile cumbanın birleşimi değil ({fark:.0f} cm² fark; çıkıntı ve cumbanın yeri gövdenin "
                                          "girintisiyle aynı olmalı)")
        ayak = [ana, cumba]
        try:
            u = CU.uret(ayak, "cumba", mahya=mahya, egim_yuzde=float(c["egim_yuzde"]), duvar_ustu=H0, kural=k)
        except CU.CatiHatasi as e:
            raise PrefabrikCatiHatasi(str(e))
    bulgu = CU.denetle(u, ayak)
    if bulgu:
        raise PrefabrikCatiHatasi(f"{TIP_ADI[tip]} çatı denetimden geçmedi: {'; '.join(bulgu)}")
    duz = []
    for d in u["duzlemler"]:
        d = dict(d)
        d.pop("ust_pay", None)                       # kaplama payı çatının `ust_pay`'ından (pano Motor'unun sacı), çeliğin paneli değil
        duz.append(d)
    if tip == "besik_cumba":
        duz = ana_karkasi(duz)
    elif kirma_cumba:                                # D-135 ana yüzlerde; kırma yüzleri olduğu gibi
        kd = {d["ad"]: d for d in ana_karkasi([d for d in duz if not d["ad"].endswith("kırması")] + [d for d in duz if d["ad"].startswith("cumba ")])}
        duz = [kd.get(d["ad"], d) for d in duz]
    return {"tip": u["tip"], "tip_adi": "kırma + cumba" if kirma_cumba else TIP_ADI[tip], "tip_kaynak": "İE-17 prefabrik çatı (motor/cati_prefabrik.py; İE-14 çatı üreticisi)",
            "sacak": k["sacak_cm"], "topuk": k["topuk_cm"], "duvar_ustu": H0, "ust_pay": UST_PAY_CM, "duzlemler": duz,
            "kalkanlar": u["kalkanlar"], **({"mahal_catilari": mc} if mc else {})}
