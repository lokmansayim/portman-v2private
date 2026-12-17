"""Çelik teklif ve satış onay formu (PDF): metrajla fiyatlanan çelik yapılar (ev, hangar, dükkân) için. D-28: yalnız bu komutla.

    python3 araclar/teklif_metraj.py <girdi.json> <çıktı klasörü> [--tarih GG.AA.YYYY] [--taslak]

Düzen Türkçe bayi formunun düzenidir (`araclar/teklif_pdf.py`, `kurallar/teklif/form.json`; M-14'e dokunmaz): başlık, 01 Bayi / firma
bilgileri, 02 Ürün detayı (tek satır, toplam fiyat), 03 Ödeme, 04 Paket içeriği ve teknik özellikleri, 05 Kapsam dışı işler; arkasında
Ek-1 malzeme listesi: kalem, ölçü, birim, adet. Ek-1'de fiyat sütunu yoktur; fiyat yalnız 02'deki toplamdır. Adedi 0 olan satır yazılmaz.

Bütün proje değerleri girdiden gelir; girdi proje klasöründe durur, depoya girmez. Kod ölçü, adet ya da fiyat hesaplamaz. Boş zorunlu
alan durur (ValueError): form uydurmaz. `--taslak` verilirse boş değer kırmızı "BELİRTİLECEK" yazılır ve başlığa " · TASLAK" eklenir;
bu çıktı bayiye gitmez, yalnız önizlemedir.

Girdi alanları:
  kod          teklif kimliği (sağ üstte ve dosya adında)
  bilgi        {"Bayi", "Müşteri / proje", "İletişim (GSM)", "Adres"} (form.json › bayi_formu.bilgi_satirlari; "Bayi" zorunlu)
  urun         02'deki ürün tanımı
  alan_m2      brüt alan, m²
  fiyat        {"tutar": toplam fiyat (TL), "kdv_orani": 0}
  kosullar     {"Teslim süresi", "Teslim şekli", "Ödeme şekli"} (form.json › bayi_formu.odeme_satirlari)
  teknik       [[satır adı, değer], …] (04, sırasıyla)
  kapsam_disi  [madde, …] (05); sabit maddeler (`kurallar/teklif/form_celik.json`, D-236) kodca sona eklenir
  liste        [{"grup", "kalem", "olcu", "birim", "adet"}, …] (Ek-1, sırasıyla)
Not alanları (okunmaz): sema, aciklama, *_kaynagi.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))

from araclar.teklif_pdf import A4, CSS, KENAR, _bas, _urun, e, form_oku, sayi, satir  # noqa: E402  (aynı görünüş; teklif_pdf.py değişmez)

ALANLAR = {"kod", "bilgi", "urun", "alan_m2", "fiyat", "kosullar", "teknik", "kapsam_disi", "liste"}
NOT_ALANLARI = {"sema", "aciklama"}
LISTE_ALANLARI = {"grup", "kalem", "olcu", "birim", "adet"}
EKSIK_YAZISI = "BELİRTİLECEK"
CSS_EK = """
.eksik { color: #b0161b; font-weight: bold; }
"""
EK_GENISLIK = [265, 110, 50, 60]                        # nokta; toplam yazı alanını (523) aşmaz
CELIK_FORM_YOLU = KOK / "kurallar" / "teklif" / "form_celik.json"
FIYAT_ACIKLAMASI = ("Fiyat; 04'teki teknik özellikler ve Ek-1'deki malzeme listesiyle paketin toplam satış fiyatıdır, teslim ve ödeme "
                    "koşulları 03'tedir. Ek-1'de birim fiyat yoktur. Alan, yapının brüt alanıdır.")


def sabit_kapsam_disi() -> list[str]:
    """Her çelik formun 05 bölümünde çıkan sabit maddeler (D-236); metin kural dosyasından."""
    return [str(m["madde"]) for m in json.loads(CELIK_FORM_YOLU.read_text(encoding="utf-8"))["sabit_kapsam_disi"]]


def _yalin(m: str) -> str:
    return " ".join(str(m).split()).rstrip(".").casefold()


def bos_mu(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def adet_yazisi(x) -> str:
    """28000 → "28.000"; 12,5 → "12,5"."""
    if float(x) == int(x):
        return f"{int(x):,}".replace(",", ".")
    return sayi(x)


def hazirla(G: dict, form: dict | None = None, taslak: bool = False) -> dict:
    """Girdiyi denetler, formun değerlerini döndürür. Bilinmeyen alan her zaman durur; boş zorunlu değer `taslak` değilse durur."""
    form = form or form_oku()
    B = form["bayi_formu"]
    bilinmeyen = sorted(k for k in G if k not in ALANLAR | NOT_ALANLARI and not k.endswith("_kaynagi"))
    bilgi, kosul, fiyat = (dict(G.get(k) or {}) for k in ("bilgi", "kosullar", "fiyat"))
    bilinmeyen += [f"bilgi.{k}" for k in bilgi if k not in B["bilgi_satirlari"]]
    bilinmeyen += [f"kosullar.{k}" for k in kosul if k not in B["odeme_satirlari"]]
    bilinmeyen += [f"fiyat.{k}" for k in fiyat if k not in {"tutar", "kdv_orani"}]
    if bilinmeyen:
        raise ValueError(f"metraj formu: bilinmeyen alan {bilinmeyen}")
    eksik: list[str] = []

    def al(ad: str, v):
        if bos_mu(v):
            eksik.append(ad)
            return None
        return v

    teknik = G.get("teknik")
    if not isinstance(teknik, list) or not teknik or any(not isinstance(r, list) or len(r) != 2 for r in teknik):
        raise ValueError("metraj formu: teknik [[satır adı, değer], …] olmalı, boş olamaz")
    liste = G.get("liste")
    if not isinstance(liste, list) or not liste:
        raise ValueError("metraj formu: liste boş olamaz")
    for n, s in enumerate(liste, 1):
        if not isinstance(s, dict) or set(s) - LISTE_ALANLARI or bos_mu(s.get("grup")) or bos_mu(s.get("kalem")):
            raise ValueError(f"metraj formu: liste satırı {n} {sorted(LISTE_ALANLARI)} alanlarıyla yazılır; grup ve kalem boş olamaz")
        if not isinstance(s.get("adet"), (int, float)) or isinstance(s.get("adet"), bool) or s["adet"] < 0:
            raise ValueError(f"metraj formu: liste satırı {n} ({s['kalem']}) adedi sayı olmalı")
    tutar = al("fiyat.tutar", fiyat.get("tutar"))
    if tutar is not None and (not isinstance(tutar, (int, float)) or tutar <= 0):
        raise ValueError(f"metraj formu: fiyat.tutar pozitif sayı olmalı ({tutar!r})")
    kdv = fiyat.get("kdv_orani", 0)
    if not isinstance(kdv, (int, float)) or not 0 <= kdv < 1:
        raise ValueError(f"metraj formu: fiyat.kdv_orani 0 ile 1 arasında sayı olmalı ({kdv!r})")
    alan = al("alan_m2", G.get("alan_m2"))
    if alan is not None and (not isinstance(alan, (int, float)) or alan <= 0):
        raise ValueError(f"metraj formu: alan_m2 pozitif sayı olmalı ({alan!r})")
    kapsam = G.get("kapsam_disi")
    if not isinstance(kapsam, list) or not kapsam or any(bos_mu(m) for m in kapsam):
        raise ValueError("metraj formu: kapsam_disi [madde, …] olmalı, boş olamaz")
    kapsam = [str(m) for m in kapsam]
    kapsam += [m for m in sabit_kapsam_disi() if _yalin(m) not in {_yalin(x) for x in kapsam}]
    D = {
        "kod": al("kod", G.get("kod")),
        "bilgi": [(k, al(f"bilgi.{k}", bilgi.get(k)) if k in B["zorunlu_bilgi"] else str(bilgi.get(k) or "")) for k in B["bilgi_satirlari"]],
        "urun": al("urun", G.get("urun")), "alan_m2": alan, "tutar": tutar, "kdv_orani": kdv,
        "kosullar": [(k, al(f"kosullar.{k}", kosul.get(k))) for k in B["odeme_satirlari"]],
        "teknik": [(str(a), al(f"teknik.{a}", v)) for a, v in teknik],
        "kapsam_disi": kapsam,
        "liste": [s for s in liste if s["adet"] != 0],
    }
    if eksik and not taslak:
        raise ValueError(f"metraj formu: boş değer {eksik}; değer girdiden verilir, uydurulmaz (önizleme için --taslak)")
    D["eksik"] = eksik
    return D


def _deger_satiri(ad: str, v) -> str:
    if v is None:
        return f"<tr><td style='width:130px' class='kalin'>{e(ad)}</td><td style='width:370px'><span class='eksik'>{EKSIK_YAZISI}</span></td></tr>"
    return satir(ad, v)


def ilk_sayfa(D: dict, form: dict, tarih: str) -> str:
    ek = " · TASLAK" if D["eksik"] else ""
    k = [_bas(form, tarih, str(D["kod"] or "TASLAK"), ek), "<h2>01 &nbsp; BAYİ / FİRMA BİLGİLERİ</h2><table>"]
    k += [_deger_satiri(ad, v) for ad, v in D["bilgi"]] + ["</table>"]
    if D["tutar"] is None:
        k.append(f"<h2>02 &nbsp; ÜRÜN DETAYI</h2><p class='eksik'>{EKSIK_YAZISI}</p>")
    else:
        toplam = round(D["tutar"] * (1 + D["kdv_orani"]), 2)
        k.append(_urun(D["urun"] or EKSIK_YAZISI, D["alan_m2"], D["tutar"], f"%{sayi(D['kdv_orani'] * 100)}", toplam))
    k.append(f"<p class='soluk'>{e(FIYAT_ACIKLAMASI)}</p>")
    k.append("<h2>03 &nbsp; ÖDEME</h2><table>")
    k += [_deger_satiri(ad, v) for ad, v in D["kosullar"]] + ["</table>"]
    k.append("<h2>04 &nbsp; PAKET İÇERİĞİ VE TEKNİK ÖZELLİKLERİ</h2><table>")
    k += [_deger_satiri(ad, v) for ad, v in D["teknik"]] + ["</table>"]
    k.append("<h2>05 &nbsp; KAPSAM DIŞI İŞLER (ALICIYA AİT)</h2><table>")
    k += [f"<tr><td>• {e(m)}</td></tr>" for m in D["kapsam_disi"]] + ["</table>"]
    return "".join(k)


def ek_satirlari(D: dict, form: dict) -> tuple[str, str, list[tuple[str, str, str]]]:
    """Ek-1'in parçaları: (başlık, tablo başı, satırlar). Satır (tür, grup, html); tür "grup" ya da "kalem". Fiyat sütunu yok."""
    w = lambda i: f" style='width:{EK_GENISLIK[i]}px'"       # noqa: E731
    adlar = [("Kalem", ""), ("Ölçü", ""), ("Birim", "orta"), ("Adet", "sag")]
    bas = "<tr>" + "".join(f"<th{w(i)} class='{c}'>{a}</th>" for i, (a, c) in enumerate(adlar)) + "</tr>"
    satirlar: list[tuple[str, str, str]] = []
    onceki = None
    for s in D["liste"]:
        if s["grup"] != onceki:
            satirlar.append(("grup", s["grup"], f"<tr class='grup'><td colspan='4'>{e(str(s['grup']).upper())}</td></tr>"))
            onceki = s["grup"]
        satirlar.append(("kalem", s["grup"], f"<tr><td{w(0)}>{e(s['kalem'])}</td><td{w(1)} class='nw'>{e(s.get('olcu') or '')}</td>"
                                                f"<td{w(2)} class='orta'>{e(s.get('birim') or '')}</td>"
                                                f"<td{w(3)} class='sag'>{e(adet_yazisi(s['adet']))}</td></tr>"))
    return f"<p class='kalin'>{e(form['bayi_formu']['ek_basligi'])}</p>", bas, satirlar


def ek_sayfalari(baslik: str, bas: str, satirlar: list[tuple[str, str, str]], sigar) -> list[str]:
    """Ek-1'i sayfalara böler: sütun başlığı her sayfada; grup başlığı sayfanın son satırı olmaz, bölünen grubun başlığı "(devam)" ile yinelenir."""
    sayfalar, i = [], 0
    while i < len(satirlar):
        ust = baslik if not sayfalar else ""
        ust_satir = [f"<tr class='grup'><td colspan='4'>{e(str(satirlar[i][1]).upper())} (devam)</td></tr>"] if satirlar[i][0] == "kalem" else []
        j = i + 1
        while j < len(satirlar) and sigar(ust + "<table>" + bas + "".join(ust_satir + [h for _, _, h in satirlar[i:j + 1]]) + "</table>"):
            j += 1
        if j < len(satirlar) and satirlar[j - 1][0] == "grup" and j - 1 > i:
            j -= 1
        sayfalar.append(ust + "<table>" + bas + "".join(ust_satir + [h for _, _, h in satirlar[i:j]]) + "</table>")
        i = j
    return sayfalar


def dosya_adi(D: dict, form: dict) -> str:
    ad = form["bayi_formu"]["dosya"].format(kod=str(D["kod"] or "TASLAK").replace("-", "").replace(" ", "_"))
    return ad.replace(".pdf", "_TASLAK.pdf") if D["eksik"] else ad


def pdf_yaz(D: dict, yol: Path, form: dict | None = None, tarih: str | None = None) -> Path:
    """İlk sayfa form (sığmazsa küçülür, yarıdan küçükse durur), arkasında Ek-1 (gerektiği kadar sayfa)."""
    import pymupdf
    form = form or form_oku()
    tarih = tarih or dt.date.today().strftime("%d.%m.%Y")
    css = CSS + CSS_EK
    kimlik = str(D["kod"] or "TASLAK")
    alan = pymupdf.Rect(KENAR, 28, A4[0] - KENAR, A4[1] - 34)
    doc = pymupdf.open()
    if doc.new_page(width=A4[0], height=A4[1]).insert_htmlbox(alan, ilk_sayfa(D, form, tarih), css=css, scale_low=0.5)[0] < 0:
        raise ValueError(f"metraj formu: ilk sayfa yarı ölçekte de sığmadı ({kimlik})")
    with pymupdf.open() as deneme:
        def sigar(h: str) -> bool:
            sayfa = deneme.new_page(width=A4[0], height=A4[1])
            sonuc = sayfa.insert_htmlbox(alan, h, css=css, scale_low=1)[0] >= 0
            deneme.delete_page(-1)
            return sonuc
        for h in ek_sayfalari(*ek_satirlari(D, form), sigar):
            if doc.new_page(width=A4[0], height=A4[1]).insert_htmlbox(alan, h, css=css, scale_low=1)[0] < 0:
                raise ValueError(f"metraj formu: Ek-1 sayfası sığmadı ({kimlik})")
    alt_yazi = form["bayi_formu"]["alt_yazi"]
    for i, sayfa in enumerate(doc):
        sayfa.insert_htmlbox(pymupdf.Rect(KENAR, A4[1] - 26, A4[0] - KENAR, A4[1] - 12),
                             f"<p class='alt'>{e(kimlik)} · {e(alt_yazi)} · sayfa {i + 1} / {doc.page_count}</p>", css=CSS)
    doc.set_metadata({"title": f"{kimlik} {alt_yazi}", "creator": "Portman · araclar/teklif_metraj.py", "producer": "",
                      "creationDate": "", "modDate": ""})
    yol.parent.mkdir(parents=True, exist_ok=True)
    doc.save(yol, garbage=3, deflate=True, no_new_id=True)
    doc.close()
    return yol


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Metrajdan teklif ve satış onay formu")
    ap.add_argument("girdi", help="girdi dosyası (JSON)")
    ap.add_argument("cikti", help="çıktı klasörü")
    ap.add_argument("--tarih", help="GG.AA.YYYY (yoksa bugün)")
    ap.add_argument("--taslak", action="store_true", help="boş değerleri BELİRTİLECEK yaz, TASLAK işaretle (önizleme)")
    a = ap.parse_args(argv)
    form = form_oku()
    try:
        D = hazirla(json.loads(Path(a.girdi).read_text(encoding="utf-8")), form, taslak=a.taslak)
    except ValueError as h:
        print(h, file=sys.stderr)
        return 1
    yol = pdf_yaz(D, Path(a.cikti) / dosya_adi(D, form), form, a.tarih)
    print(yol)
    if D["eksik"]:
        print(f"TASLAK: boş {D['eksik']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
