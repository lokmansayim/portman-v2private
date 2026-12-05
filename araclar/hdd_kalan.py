"""Disk arşivinin kalan listesi: 628 proje klasörü ↔ havuz (İE-43 PR-10, D-201).

Lokman, 3 Aralık 2026 05:33:23 UTC: "her seferinde ben hatırlatıyorum kendin bir liste yap ya kural koy her seferinde
2 listeyi karşılaştır". Kural: disk arşivinin her projesi tek bir durumdadır ve bu liste depoda durur. Liste elle
yazılmaz; bu araç iki listeyi kıyaslar ve yazar. CI aynı kıyası koşar (`testler/hdd/test_hdd_kalan.py`): havuza bir
disk evi girer ya da çıkarsa ve liste yenilenmezse CI kırmızıdır.

  python3 araclar/hdd_kalan.py            Kıyaslar, özeti basar (her partiden önce ve sonra). Liste eskiyse 1 ile çıkar.
  python3 araclar/hdd_kalan.py kur        `testler/hdd/kalan.json` dosyasını yeniden yazar.
  python3 araclar/hdd_kalan.py sinif <proje tablosu CSV> <kod_esleme.csv>
      Mac'teki adlı proje tablosundan (15 Kasım 2026 dökümü) adsız `testler/hdd/sinif_tahmini.json` yazar.

Kaynaklar:
  - disk listesi: `testler/hdd/dizin.json` (HD-001…, mühürlü dizin; D-99);
  - havuz listesi: `beyin/veri/havuz/*.json` › `kaynak.kart_kiyasi.kart` (HD kodu);
  - parti kaydı (elle, Lokman'ın sözüyle): `testler/hdd/partiler.json` (seçilen ve elenen evler);
  - sınıf: `testler/hdd/sinif_tahmini.json`. Sınıf TAHMİNDİR (klasör adı ve dosya metninden); karar değildir.

Durumlar: `havuzda` (havuz kaydı var), `partide` (bir partiye seçildi, daha havuzda değil), `elendi` (Lokman'ın sözüyle
dışarıda; nedeni yazılı), `kalan` (ötekiler). Aday = kalan + tek kat prefabrik + tam set. Ad yoktur; yalnız HD kodu.
"""

from __future__ import annotations

import collections
import csv
import json
import sys
import unicodedata
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
DIZIN = KOK / "testler/hdd/dizin.json"
SINIF = KOK / "testler/hdd/sinif_tahmini.json"
PARTILER = KOK / "testler/hdd/partiler.json"
KALAN = KOK / "testler/hdd/kalan.json"
HAVUZ = KOK / "beyin/veri/havuz"
ADAY_SINIFI = "prefabrik_tek"


def _oku(yol: Path):
    return json.loads(yol.read_text(encoding="utf-8"))


def havuzdakiler() -> dict[str, list[str]]:
    """HD kodu → havuzdaki gösterim kodları (PA-NN)."""
    sonuc: dict[str, list[str]] = collections.defaultdict(list)
    for dosya in sorted(HAVUZ.glob("*.json")):
        kayit = _oku(dosya)
        kart = ((kayit.get("kaynak") or {}).get("kart_kiyasi") or {}).get("kart") or ""
        if kart.startswith("HD-"):
            sonuc[kart].append(kayit.get("gosterim") or dosya.stem)
    return dict(sorted(sonuc.items()))


def hesapla() -> dict:
    projeler = _oku(DIZIN)["projeler"]
    sinif = _oku(SINIF)["projeler"]
    parti = _oku(PARTILER)
    havuz = havuzdakiler()
    secilen = {kod: ad for ad, p in parti["partiler"].items() for kod in p["evler"]}
    elenen = parti["elenen"]
    hatalar = []
    for ad, kume in (("havuz", havuz), ("parti", secilen), ("elenen", elenen), ("sınıf", sinif)):
        yok = sorted(set(kume) - set(projeler))
        if yok:
            hatalar.append(f"{ad} listesinde dizinde olmayan kod: {', '.join(yok)}")
    if set(sinif) != set(projeler):
        hatalar.append("sınıf dosyası dizinle aynı kodları taşımıyor")
    cift = sorted(set(secilen) & set(elenen))
    if cift:
        hatalar.append(f"hem partide hem elenen: {', '.join(cift)}")

    durum = {}
    for kod in sorted(projeler):
        if kod in havuz:
            durum[kod] = "havuzda"
        elif kod in secilen:
            durum[kod] = "partide"
        elif kod in elenen:
            durum[kod] = "elendi"
        else:
            durum[kod] = "kalan"
    kalan_sinif: dict[str, list[str]] = collections.defaultdict(list)
    for kod, d in durum.items():
        if d == "kalan":
            kalan_sinif[sinif[kod]["sinif"]].append(kod)
    aday = [k for k in kalan_sinif.get(ADAY_SINIFI, []) if sinif[k]["tam_set"]]
    say = collections.Counter(durum.values())
    return {
        "aciklama": "Disk arşivi ↔ havuz kıyası (İE-43 PR-10, D-201). Elle yazılmaz: python3 araclar/hdd_kalan.py kur. "
                    "Sınıf tahmindir (testler/hdd/sinif_tahmini.json). Ad yok, yalnız HD kodu.",
        "sayilar": {
            "proje": len(projeler),
            "havuzda": say["havuzda"],
            "partide": say["partide"],
            "elendi": say["elendi"],
            "kalan": say["kalan"],
            "kalan_sinif": {s: len(k) for s, k in sorted(kalan_sinif.items())},
            "aday": len(aday),
        },
        "havuzda": havuz,
        "partide": {k: v for k, v in sorted(secilen.items()) if durum[k] == "partide"},     # havuza giren ev yalnız `havuzda`
        "elendi": dict(sorted(elenen.items())),
        "aday": aday,
        "kalan": dict(sorted(kalan_sinif.items())),
        "_hatalar": hatalar,
    }


def metin(sonuc: dict) -> str:
    sonuc = {k: v for k, v in sonuc.items() if k != "_hatalar"}
    return json.dumps(sonuc, ensure_ascii=False, indent=1) + "\n"


def ozet(sonuc: dict) -> str:
    s = sonuc["sayilar"]
    sinif = ", ".join(f"{ad} {n}" for ad, n in s["kalan_sinif"].items())
    return (f"Disk arşivi {s['proje']} proje: havuzda {s['havuzda']}, partide {s['partide']}, elendi {s['elendi']}, "
            f"kalan {s['kalan']} ({sinif}). Aday (tek kat prefabrik, tam set) {s['aday']}.")


def sinif_yaz(tablo: str, esleme: str) -> None:
    nfc = lambda s: unicodedata.normalize("NFC", s)
    with open(esleme, encoding="utf-8-sig", newline="") as f:
        kod = {nfc(r["proje_klasoru"]): r["kod"] for r in csv.DictReader(f, delimiter=";")}
    sayi = lambda s: float(s.replace(",", ".")) if s.strip() else None
    tam = lambda s: int(s) if s.strip() else None
    projeler = {}
    with open(tablo, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            projeler[kod[nfc(r["Proje klasörü"])]] = {
                "sinif": r["Sınıf (tahmin)"],
                "kat": r["Kat"],
                "m2": sayi(r["m²"]),
                "tam_set": r["Tam set"] == "E",
                "sablon_liste": r["Bugünkü şablonda liste"] == "E",
                "montaj_paftasi_pdf": tam(r["Montaj paftası PDF"]),
                "yatak_odasi": tam(r["Yatak odası (plandan)"]),
                "veranda": tam(r["Veranda (plandan)"]),
                "izgara_izi_pdf": tam(r["125,5 ızgara izi (PDF)"]),
                "yil_son": tam(r["Yıl (son)"]),
            }
    veri = {
        "aciklama": "Disk arşivi projelerinin sınıfı: 15 Kasım 2026 dökümünden (Mac `_portman_analiz/"
                    "2026-11-15_HDD_proje_tablosu.csv`). TAHMİNDİR: klasör adı ve dosya metninden; karar değildir. "
                    "Ad yok. Üreten: python3 araclar/hdd_kalan.py sinif <tablo> <kod_esleme.csv>.",
        "projeler": dict(sorted(projeler.items())),
    }
    SINIF.write_text(json.dumps(veri, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    if argv[:1] == ["sinif"]:
        sinif_yaz(argv[1], argv[2])
        return 0
    sonuc = hesapla()
    for h in sonuc["_hatalar"]:
        print("HATA:", h)
    if sonuc["_hatalar"]:
        return 1
    if argv[:1] == ["kur"]:
        KALAN.write_text(metin(sonuc), encoding="utf-8")
    print(ozet(sonuc))
    if not KALAN.exists() or KALAN.read_text(encoding="utf-8") != metin(sonuc):
        print("DİKKAT: testler/hdd/kalan.json eski. Yenile: python3 araclar/hdd_kalan.py kur")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
