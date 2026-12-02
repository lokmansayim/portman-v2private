"""Skor sayısı (BK-101, D-190): yükleme listesinin gerçek listelerle skoru, ev ev ve toplam.

Tanım (Lokman, karar kartı 1 Aralık 2026 12:25:14 UTC, "Tutan satır, düşmez kuralı"): skor = tutan satır ÷ gerçek listenin dolu satırı.
Kural satırı ve evlerin tabanı `kurallar/liste/skor.json`'da; sayılar `testler/kor/projeler/<KOD>/sonuc.json › sayilar`'dan okunur
(tek kaynak; bu araç saymaz, okur). `kapi: false` olan ev (gerçek listesi hedef değil) skora girmez, ayrı satırda bilgi olarak durur.

    python3 -m araclar.skor [--md <tablo.md>]            kayıtlı skor; bir evde tutan satır tabanın altındaysa çıkış 1
    python3 -m araclar.skor --olc --kaynak <klasör> …    bugünkü kodla yeniden ölçüm (yalnız okur, kayda yazmaz)

`--olc`: gerçek listeler depo dışındaki klasörlerde mühürdeki bayt ve SHA-256 ile bulunur (dosya adına bakılmaz, ad yazılmaz);
evin listesi bugünkü Motor'la bellekte kurulur ve kör kıyasın okuyucusu ile eşleyicisinden geçer. Kaydı güncellemek ayrı adımdır
(`testler/kor/kiyas.py --sonuc-yaz`; kendi listemiz önce commit'lenir, protokol `docs/sartname/prefabrik_kor_test.md`).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))

KURAL = KOK / "kurallar" / "liste" / "skor.json"
PROJELER = KOK / "testler" / "kor" / "projeler"


def _oku(yol: Path) -> dict:
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def kural_oku(yol: Path = KURAL) -> dict:
    return _oku(yol)["skor"]


def kayitli(projeler: Path = PROJELER) -> list[dict]:
    """Her evin kayıtlı sayısı: kod, kip, tarih, tutan, toplam, skora girer mi."""
    out = []
    for pd in sorted(p for p in Path(projeler).iterdir() if (p / "sonuc.json").is_file()):
        s = _oku(pd / "sonuc.json")
        out.append({"kod": s["kod"], "klasor": pd.name, "kip": s["kip"], "tarih": s["tarih"], "tutan": s["sayilar"]["dogru"],
                    "toplam": s["sayilar"]["gercek_dolu"], "skorda": bool(s.get("kapi", True))})
    return out


def toplam(evler: list[dict], alan: str = "tutan") -> tuple[int, int]:
    e = [x for x in evler if x["skorda"]]
    return sum(x[alan] for x in e), sum(x["toplam"] for x in e)


def dusenler(evler: list[dict], kural: dict) -> list[dict]:
    """Düşmez kuralı: tutan satırı tabanın altına inen ya da tabanı yazılmamış evler (fark tablosunun satırları)."""
    taban = kural["taban"]
    return [{"kural": "Skor düşmez", "girdi": x["kod"], "beklenen": taban.get(x["kod"]), "cikan": x["tutan"]}
            for x in evler if x["skorda"] and (x["kod"] not in taban or x["tutan"] < taban[x["kod"]])]


def yuzde(t: int, n: int) -> str:
    return (f"%{100 * t / n:.1f}" if n else "—").replace(".", ",")


def tablo_md(evler: list[dict], kural: dict, olcum: dict | None = None) -> str:
    bas = ["Ev", "Kip", "Ölçüm tarihi", "Tutan", "Toplam", "Skor", "Taban"] + (["Bugünkü kod", "Fark"] if olcum is not None else [])
    satir = ["| " + " | ".join(bas) + " |", "|" + "---|" * len(bas)]
    for x in evler:
        h = [x["kod"] + ("" if x["skorda"] else " (bilgi)"), x["kip"], x["tarih"], str(x["tutan"]), str(x["toplam"]),
             yuzde(x["tutan"], x["toplam"]), str(kural["taban"].get(x["kod"], "—")) if x["skorda"] else "—"]
        if olcum is not None:
            y = olcum.get(x["kod"])
            h += [str(y) if y is not None else "ölçülmedi", f"{y - x['tutan']:+d}" if y is not None else "—"]
        satir.append("| " + " | ".join(h) + " |")
    t, n = toplam(evler)
    son = ["**Toplam**", "", "", f"**{t}**", f"**{n}**", f"**{yuzde(t, n)}**", str(sum(kural["taban"].values()))]
    if olcum is not None:
        e = [x for x in evler if x["skorda"]]
        if all(olcum.get(x["kod"]) is not None for x in e):
            y = sum(olcum[x["kod"]] for x in e)
            son += [f"**{y}** ({yuzde(y, n)})", f"{y - t:+d}"]
        else:
            son += ["eksik", "—"]
    satir.append("| " + " | ".join(son) + " |")
    return "\n".join(satir) + "\n"


def olc(kaynaklar: list[Path], projeler: Path = PROJELER) -> dict:
    """Bugünkü Motor'un listesi gerçek listeyle: ev kodu → tutan satır. Kaynağı bulunamayan ev sözlükte yoktur."""
    from testler.kor import esle, kiyas as K, oku

    for k in kaynaklar:
        if Path(k).resolve().is_relative_to(KOK):
            raise SystemExit("kaynak klasörü depo dışında olmalı")
    dosyalar: dict[int, list[Path]] = {}
    for k in kaynaklar:
        for f in Path(k).rglob("*"):
            if f.is_file():
                dosyalar.setdefault(f.stat().st_size, []).append(f)
    gruplar = esle.sozluk_oku(K.SOZLUK)
    muhur = K.muhur_oku()
    out = {}
    for pd in sorted(p for p in Path(projeler).iterdir() if (p / "sonuc.json").is_file()):
        s, P = _oku(pd / "sonuc.json"), _oku(pd / "proje.json")
        kaynak = next((f for f in dosyalar.get(s["muhur"]["bayt"], []) if K.sha256(f) == s["muhur"]["sha256"]), None)
        if kaynak is None:
            continue
        kayit = K.muhur_denetle(kaynak, muhur, s["kod"])
        if kayit["durum"] != "acik":
            continue
        gercek = oku.oku(kaynak, kayit.get("uzanti") or kaynak.suffix, P.get("sayfa"), {"baslik": 0, "personel": 0, "adetli": 0})
        r = esle.esle(K.bizim_liste_uret(pd)["satirlar"], gercek, gruplar)
        if r["sayilar"]["gercek_dolu"] != s["sayilar"]["gercek_dolu"]:
            raise SystemExit(f"{s['kod']}: gerçek listenin satır sayısı kayıttakinden farklı (okuyucu ya da sözlük değişmiş)")
        out[s["kod"]] = r["sayilar"]["dogru"]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--md", type=Path, help="tabloyu dosyaya yaz")
    ap.add_argument("--olc", action="store_true", help="bugünkü kodla yeniden ölç (yalnız okur)")
    ap.add_argument("--kaynak", type=Path, action="append", default=[], help="gerçek listelerin klasörü (depo dışında; yinelenebilir)")
    a = ap.parse_args(argv)
    kural, evler = kural_oku(), kayitli()
    olcum = None
    if a.olc:
        if not a.kaynak:
            ap.error("--olc için --kaynak gerekir")
        olcum = olc(a.kaynak)
    metin = tablo_md(evler, kural, olcum)
    print(metin, end="")
    if a.md:
        a.md.write_text(metin, encoding="utf-8")
    d = dusenler(evler, kural)
    if olcum:
        taban = kural["taban"]
        d += [{"kural": "Skor düşmez (bugünkü kod)", "girdi": k, "beklenen": taban[k], "cikan": v}
              for k, v in olcum.items() if k in taban and v < taban[k]]
    for x in d:
        print(f"DÜŞTÜ | {x['kural']} | {x['girdi']} | beklenen en az {x['beklenen']} | çıkan {x['cikan']}")
    return 1 if d else 0


if __name__ == "__main__":
    sys.exit(main())
