"""Disk arşivinin proje tablosu (geniş katman; İE-43, disk arşivi sınıflandırması): 628 projenin her birine bir satır.

  python3 araclar/hdd_tablo.py oku <türev kökü> <aday.jsonl> <kod_esleme.csv> <çıktı.jsonl> [--sn 600] [--paralel 2]
        Kaynak makinede (ya da türev dosyaları getirilmiş bulutta): montaj planı olan her DXF'i `hdd_turev/pafta_kart.py` ile okur,
        dosya başına bir satır ekler (biten atlanır). Ad yalnız eşleşme için okunur, çıktıya yazılmaz.
  python3 araclar/hdd_tablo.py kartlar <okuma.jsonl> [<okuma.jsonl> …]
        Okumalardan her projenin pafta kartını seçer → testler/hdd/pafta_kartlari.json (ad yok).
  python3 araclar/hdd_tablo.py kur        testler/hdd/proje_tablosu.json'u depodaki kayıtlardan yeniden yazar.
  python3 araclar/hdd_tablo.py csv <yol>  Tablonun düz hâli (bir proje bir satır; Excel ve arama için).
  python3 araclar/hdd_tablo.py            Özet ve otomatik okumanın onaylı evlerdeki isabeti.

Her alanın kaynağı yazılıdır; okunamayan alan `null` kalır ("bilinmiyor"), tahminle doldurulmaz (Lokman, 17 Aralık 2026 10:59:23
UTC kartı "Onaylıyorum, bu iki ölçü"; D-183). Pafta kartının güveni dört düzeydir:
- `onayli`: ev havuzda; kart Lokman'ın görselle onayladığı evin kartıdır (`testler/havuz/hdd_kartlari.json`).
- `otomatik`: kod paftadan okudu, kimse bakmadı. Seçim: başlığı ya da anteti projenin adıyla eşleşen planlar tek dış ölçüdeyse o
  plan (`ad_eslesti`); eşleşen yoksa ve projenin bütün dosyalarında tek plan varsa o (`tek_plan`).
- `belirsiz`: montaj planı var ama hangisinin bu projenin olduğu koddan söylenemiyor (aday sayısı yazılı).
- `yok`: projede montaj planı olan çizim yok ya da okunamadı (`neden`).
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
HDD = KOK / "testler" / "hdd"
KARTLAR = HDD / "pafta_kartlari.json"
TABLO = HDD / "proje_tablosu.json"
ONAYLI = KOK / "testler" / "havuz" / "hdd_kartlari.json"
KIMLIK = KOK / "testler" / "havuz" / "yapi_kimlikleri.json"
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))
SEMA = "portman.hdd_proje_tablosu/0.1"
KART_ALANLARI = ("dis_olcu_cm", "baslik_m2", "net_m2", "oda_sayisi", "yatak_odasi", "veranda_adedi", "kapi_adedi", "cati_sekli",
                 "dis_duvar", "ic_duvar", "acikliklar")
ISABET_ALANLARI = ("dis_olcu_cm", "baslik_m2", "oda_sayisi", "yatak_odasi", "veranda_adedi", "kapi_adedi", "acikliklar")
OLCU_PAYI_CM = 1.0


def _oku(yol: Path):
    return json.loads(Path(yol).read_text(encoding="utf-8"))


# ── okuma (kaynak dosyaların olduğu yerde) ───────────────────────────────────────────────────────────────────────────────
def _esleme(yol: Path) -> dict:
    E = {}
    with open(yol, encoding="utf-8-sig") as f:
        for r in csv.reader(f, delimiter=";"):
            if r and r[0].startswith("HD-"):
                E[(r[0], str(r[1]))] = (r[2], Path(r[3].replace("\\", "/")).stem)
    return E


def _bir_dosya(a: dict, kok: Path, E: dict, sn: float) -> dict:
    t0 = time.time()
    klasor, dosya = E.get((a["kod"], str(a["sira"])), ("", ""))
    with tempfile.TemporaryDirectory() as t:
        cik = Path(t) / "p.json"
        try:
            p = subprocess.run([sys.executable, str(KOK / "araclar" / "hdd_turev" / "pafta_kart.py"), str(kok / a["dxf"]), "--json", str(cik),
                                "--klasor-adi", klasor, "--dosya-adi", dosya], capture_output=True, text=True, timeout=sn)
        except subprocess.TimeoutExpired:
            return {**a, "durum": "sure", "sure": round(time.time() - t0, 1)}
        if p.returncode != 0:
            son = p.stderr.strip().splitlines()[-1][:200] if p.stderr.strip() else f"çıkış {p.returncode}"
            return {**a, "durum": "hata", "sure": round(time.time() - t0, 1), "hata": son}
        return {**a, "durum": "tamam", "sure": round(time.time() - t0, 1), "planlar": _oku(cik)}


def oku(kok: Path, aday: Path, esleme: Path, cikti: Path, sn: float, paralel: int) -> int:
    E = _esleme(esleme)
    biten = set()
    if cikti.exists():
        for l in cikti.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                biten.add((r["kod"], str(r["sira"]), r["tur"]))
    A = [json.loads(l) for l in aday.read_text(encoding="utf-8").splitlines() if l.strip()]
    A = sorted((a for a in A if (a["kod"], str(a["sira"]), a["tur"]) not in biten and (kok / a["dxf"]).exists()), key=lambda a: a["mb"])
    say = collections.Counter()
    with ThreadPoolExecutor(max_workers=max(1, paralel)) as havuz, open(cikti, "a", encoding="utf-8") as f:
        for r in havuz.map(lambda a: _bir_dosya(a, kok, E, sn), A):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            say[r["durum"]] += 1
    print("okunan", dict(say), "· önceden biten", len(biten))
    return 0


# ── seçim ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _iki_olcu(p: dict) -> bool:
    o = (p.get("kart") or {}).get("dis_olcu_cm") or [None, None]
    return bool(o[0] and o[1])


def _dolu(p: dict) -> int:
    k = p["kart"]
    return sum(1 for a in KART_ALANLARI if k.get(a) not in (None, {}, [])) + (1 if p.get("pano_sayisi") else 0)


def _kart(p: dict, kaynak: str, secim: str) -> dict:
    k = p["kart"]
    return {"guven": "otomatik", "secim": secim, "kaynak": kaynak, **{a: k.get(a) for a in KART_ALANLARI},
            "pano_sayisi": p.get("pano_sayisi") or None, "sablon": p.get("sablon"),
            "mahaller": [[m["ad"], m["m2"]] for m in p.get("mahaller") or []]}


def sec(satirlar: list[dict]) -> dict:
    """Bir projenin dosya okumalarından pafta kartı (modül belgesindeki seçim kuralı). Düzeltme ve tahmin yok."""
    okunan = [r for r in satirlar if r.get("durum") == "tamam"]
    if not okunan:
        neden = "montaj planlı çizim okunamadı: " + ", ".join(sorted({str(r.get("durum")) for r in satirlar})) if satirlar else "montaj planı olan çizim yok"
        return {"guven": "yok", "neden": neden}
    hepsi = [(r, i, p) for r in okunan for i, p in enumerate(r.get("planlar") or []) if not p.get("kopya")]
    aday = [x for x in hepsi if _iki_olcu(x[2])]
    if not aday:
        return {"guven": "yok", "neden": f"montaj planı var ({len(hepsi)}), dış ölçüsü okunamadı"}

    def kaynak(x) -> str:
        return f"{x[0]['kod']};{x[0]['sira']} · plan {x[1]}"
    es = [x for x in aday if x[2].get("klasor_eslesir")]
    if es:
        olculer = {tuple(x[2]["kart"]["dis_olcu_cm"]) for x in es}
        if len(olculer) == 1:
            x = max(es, key=lambda x: (_dolu(x[2]), int(x[0]["sira"]) if str(x[0]["sira"]).isdigit() else 0, x[1]))
            return _kart(x[2], kaynak(x), "ad_eslesti")
        return {"guven": "belirsiz", "neden": f"adı eşleşen {len(es)} plan {len(olculer)} ayrı dış ölçüde", "aday_plan": len(aday),
                "aday_olculer": sorted([list(o) for o in olculer])}
    if len(hepsi) == 1:
        x = aday[0]
        return _kart(x[2], kaynak(x), "tek_plan")
    return {"guven": "belirsiz", "neden": f"{len(aday)} plan var, hiçbirinin adı projeyle eşleşmedi", "aday_plan": len(aday)}


def kartlar_yaz(yollar: list[Path]) -> dict:
    R: dict[tuple, dict] = {}
    for y in yollar:
        for l in Path(y).read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                k = (r["kod"], str(r["sira"]), r["tur"])
                if k not in R or r.get("durum") == "tamam":          # sonraki okuma öncekinin yerine (okuyucunun yeni sürümü)
                    R[k] = r
    proje = collections.defaultdict(list)
    for r in R.values():
        proje[r["kod"]].append(r)
    cikti = {"aciklama": "Disk arşivi projelerinin otomatik pafta kartları. Elle yazılmaz: python3 araclar/hdd_tablo.py kartlar <okuma.jsonl>. "
                         "Ad yok, yalnız HD kodu. Kaynak çizimler depoda değildir (D-99); bu dosya kaynak makinedeki okumadan gelir.",
             "okuyucu": "araclar/hdd_turev/pafta_kart.py", "dosya": len(R), "proje": len(proje),
             "projeler": {kod: sec(sorted(rs, key=lambda r: (str(r["sira"]), r["tur"]))) for kod, rs in sorted(proje.items())}}
    KARTLAR.write_text(json.dumps(cikti, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return cikti


# ── tablo ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _onayli_kart(e: dict) -> dict:
    return {"guven": "onayli", "secim": "havuz", "kaynak": f"{e['kaynak']['dosya']} · plan {e['kaynak'].get('plan_sirasi')}",
            **{a: e.get(a) for a in KART_ALANLARI}, "brut_oturum_m2": e.get("brut_oturum_m2"), "varsayim": e.get("varsayim") or []}


def isabet(oto: dict, onayli: dict) -> dict:
    """Otomatik okumanın onaylı evlerdeki isabeti: alan → [tutan, kıyaslanan] (yalnız otomatik kartı olan evlerde)."""
    say = {a: [0, 0] for a in ISABET_ALANLARI}
    evler = []
    for kod, e in sorted(onayli.items()):
        o = oto.get(kod) or {}
        if o.get("guven") != "otomatik":
            continue
        evler.append(kod)
        for a in ISABET_ALANLARI:
            if e.get(a) is None or o.get(a) is None:
                continue
            say[a][1] += 1
            if a == "dis_olcu_cm":
                tutar = all(abs(float(x) - float(y)) <= OLCU_PAYI_CM for x, y in zip(o[a], e[a]))
            else:
                tutar = o[a] == e[a]
            say[a][0] += int(tutar)
    return {"ev": evler, "alanlar": say}


def tablo() -> dict:
    from araclar import hdd_kalan
    dizin = _oku(HDD / "dizin.json")["projeler"]
    sinif = _oku(HDD / "sinif_tahmini.json")["projeler"]
    kalan = hdd_kalan.hesapla()
    oto = _oku(KARTLAR)["projeler"] if KARTLAR.exists() else {}
    onayli = _oku(ONAYLI)["evler"]
    kimlik = {e["kod"]: e for e in _oku(KIMLIK)["evler"]} if KIMLIK.exists() else {}
    aday = set(kalan.get("aday") or [])
    satirlar = []
    for kod in sorted(dizin):
        d, s = dizin[kod], sinif.get(kod) or {}
        havuz = (kalan.get("havuzda") or {}).get(kod) or []
        durum = "havuzda" if havuz else "partide" if kod in (kalan.get("partide") or {}) else "elendi" if kod in (kalan.get("elendi") or {}) \
            else "aday" if kod in aday else "kalan"
        pafta = _onayli_kart(onayli[kod]) if kod in onayli else (oto.get(kod) or {"guven": "yok", "neden": "montaj planı olan çizim yok"})
        satirlar.append({
            "kod": kod, "durum": durum, "parti": (kalan.get("partide") or {}).get(kod), "havuz": havuz,
            "dizin": {k: d.get(k) for k in ("dosya", "uzantilar", "tarih_ilk", "tarih_son", "kaynak_bolumu", "revize")},
            "tahmin": {"kaynak": "klasör adı ve dosya metni (testler/hdd/sinif_tahmini.json)",
                       **{k: s.get(k) for k in ("sinif", "kat", "m2", "yatak_odasi", "veranda", "tam_set", "sablon_liste", "montaj_paftasi_pdf", "yil_son")}},
            "pafta": pafta,
            "kimlik": [{"havuz": h, **{k: kimlik[h.replace("-", "")].get(k) for k in ("oda_programi", "oturum_m2", "duzen", "imza")}}
                       for h in havuz if h.replace("-", "") in kimlik]})
    guven = collections.Counter(r["pafta"]["guven"] for r in satirlar)
    return {"sema": SEMA,
            "aciklama": "Disk arşivinin proje tablosu: her projeye bir satır. Elle yazılmaz: python3 araclar/hdd_tablo.py kur. Ad yok, yalnız HD "
                        "kodu. `tahmin` klasör adından tahmindir; `pafta` paftadan okunandır ve güven düzeyi yazılıdır; null = bilinmiyor.",
            "sayilar": {"proje": len(satirlar), "durum": dict(sorted(collections.Counter(r["durum"] for r in satirlar).items())),
                        "pafta_guveni": dict(sorted(guven.items()))},
            "otomatik_okuma_isabeti": isabet(oto, onayli), "projeler": satirlar}


def tablo_metni(t: dict) -> str:
    return json.dumps(t, ensure_ascii=False, indent=1) + "\n"


DUZ = ("kod", "durum", "parti", "havuz", "sinif_tahmini", "kat_tahmini", "m2_tahmini", "yil_son", "dosya", "pafta_guveni", "pafta_secimi",
       "dis_olcu_x_cm", "dis_olcu_y_cm", "baslik_m2", "net_m2", "oda_sayisi", "yatak_odasi", "veranda_adedi", "kapi_adedi", "pano_sayisi",
       "cati_sekli", "dis_duvar", "ic_duvar", "pencereler", "kimlik_duzen", "kimlik_imza", "pafta_notu")


def duz_satirlar(t: dict) -> list[dict]:
    out = []
    for r in t["projeler"]:
        p, th = r["pafta"], r["tahmin"]
        o = p.get("dis_olcu_cm") or [None, None]
        k = (r["kimlik"] or [{}])[0]
        out.append({"kod": r["kod"], "durum": r["durum"], "parti": r["parti"], "havuz": " ".join(r["havuz"]), "sinif_tahmini": th["sinif"],
                    "kat_tahmini": th["kat"], "m2_tahmini": th["m2"], "yil_son": th["yil_son"], "dosya": r["dizin"]["dosya"],
                    "pafta_guveni": p["guven"], "pafta_secimi": p.get("secim"), "dis_olcu_x_cm": o[0], "dis_olcu_y_cm": o[1],
                    "baslik_m2": p.get("baslik_m2"), "net_m2": p.get("net_m2"), "oda_sayisi": p.get("oda_sayisi"), "yatak_odasi": p.get("yatak_odasi"),
                    "veranda_adedi": p.get("veranda_adedi"), "kapi_adedi": p.get("kapi_adedi"), "pano_sayisi": p.get("pano_sayisi"),
                    "cati_sekli": p.get("cati_sekli"), "dis_duvar": p.get("dis_duvar"), "ic_duvar": p.get("ic_duvar"),
                    "pencereler": " ".join(f"{a}×{n}" for a, n in sorted((p.get("acikliklar") or {}).items())) or None,
                    "kimlik_duzen": k.get("duzen"), "kimlik_imza": k.get("imza"), "pafta_notu": p.get("neden")})
    return out


def csv_yaz(yol: Path) -> None:
    with open(yol, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=DUZ, delimiter=";")
        w.writeheader()
        for s in duz_satirlar(_oku(TABLO)):
            w.writerow({k: ("" if v is None else str(v).replace(".", ",") if isinstance(v, float) else v) for k, v in s.items()})


def ozet(t: dict) -> str:
    s = t["sayilar"]
    i = t["otomatik_okuma_isabeti"]
    satir = [f"proje {s['proje']} · durum {s['durum']} · pafta güveni {s['pafta_guveni']}",
             f"otomatik okumanın onaylı evlerdeki isabeti ({len(i['ev'])} ev): " +
             ", ".join(f"{a} {v[0]}/{v[1]}" for a, v in i["alanlar"].items())]
    return "\n".join(satir)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Disk arşivinin proje tablosu")
    alt = ap.add_subparsers(dest="komut")
    o = alt.add_parser("oku")
    for ad in ("kok", "aday", "esleme", "cikti"):
        o.add_argument(ad, type=Path)
    o.add_argument("--sn", type=float, default=600.0)
    o.add_argument("--paralel", type=int, default=2)
    k = alt.add_parser("kartlar")
    k.add_argument("okumalar", nargs="+", type=Path)
    alt.add_parser("kur")
    c = alt.add_parser("csv")
    c.add_argument("yol", type=Path)
    a = ap.parse_args(argv)
    if a.komut == "oku":
        return oku(a.kok, a.aday, a.esleme, a.cikti, a.sn, a.paralel)
    if a.komut == "kartlar":
        c_ = kartlar_yaz(a.okumalar)
        print(f"{KARTLAR.relative_to(KOK)}: {c_['proje']} proje, {c_['dosya']} dosya ·",
              dict(collections.Counter(p["guven"] for p in c_["projeler"].values())))
        return 0
    if a.komut == "kur":
        t = tablo()
        TABLO.write_text(tablo_metni(t), encoding="utf-8")
        print(ozet(t))
        return 0
    if a.komut == "csv":
        csv_yaz(a.yol)
        return 0
    t = tablo()
    print(ozet(t))
    if not TABLO.exists() or TABLO.read_text(encoding="utf-8") != tablo_metni(t):
        print("TABLO ESKİ: python3 araclar/hdd_tablo.py kur")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
