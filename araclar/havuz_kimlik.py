"""Havuz evlerinin yapı kimliği tablosu (derin katman; İE-23 PR-3, disk arşivi sınıflandırması).

  python3 araclar/havuz_kimlik.py kur                    # testler/havuz/yapi_kimlikleri.json'u yeniden yazar
  python3 araclar/havuz_kimlik.py denetle                # hakem: fark tablosu (çıkış 1: fark var)
  python3 araclar/havuz_kimlik.py tam <klasör> [KOD …]   # her evin tam kimliği (JSON) ve görseli

Kaynak: `beyin/veri/havuz/<kod>.json` (havuz kaydı). Prefabrik evde İş Emri kaydın `sablon`'u (`is_emri/…`), çelik evde Yapı Tanımı
kaydın `tanim`'ı. Kimliği `beyin/yapi_kimligi.oku` üretir (LLM yok; aynı girdi aynı kimlik). Tabloda ad yok, yalnız havuz kodu.

Hakem (Lokman, 17 Aralık 2026 10:59:23 UTC kartı "Onaylıyorum, bu iki ölçü"; D-183): 66 evin 66'sı kimlik alır; her odanın alanı
havuz kaydındaki alanla `ALAN_ESIGI_M2` içinde; her kapı İş Emri'nde yazdığı iki odayı bağlar; her odaya girişten ulaşılır.
Lokman'ın tabloda görüp kabul ettiği fark `testler/havuz/kimlik_bilinen_acik.json`'da (D-183 madde 7; oturum kendi ekleyemez).
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

HAVUZ = KOK / "beyin" / "veri" / "havuz"
TABLO = KOK / "testler" / "havuz" / "yapi_kimlikleri.json"
BILINEN = KOK / "testler" / "havuz" / "kimlik_bilinen_acik.json"
SEMA = "portman.havuz_kimlik_tablosu/0.1"
ALAN_ESIGI_M2 = 0.1
KAPI_TURLERI = ("dis_kapi", "ic_kapi", "gecis")
IS_EMRI_DIS = "__DIS__"


def kayitlar() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(HAVUZ.glob("*.json"))]


def girdi(kayit: dict) -> tuple[str, dict]:
    """Havuz kaydının kimlik girdisi: (depodaki yolu, içerik)."""
    yol = ("is_emri/" + kayit["sablon"]) if kayit.get("sablon") else kayit["tanim"]
    return yol, json.loads((KOK / yol).read_text(encoding="utf-8"))


def kimlik(kayit: dict) -> dict:
    from beyin import yapi_kimligi as YK
    return YK.oku(girdi(kayit)[1])


def hakem(kayit: dict, k: dict, g: dict) -> list[dict]:
    """Kimlik ↔ havuz kaydı farkları: [{kural, yer, beklenen, cikan}] (D-183 madde 5'in tablosu)."""
    fark = []
    kod = kayit["kod"]
    odalar = (kayit.get("ozet") or {}).get("odalar") or {}
    alan = {m["ad"]: m["alan_m2"] for m in k["anlamsal"]["mahaller"]}
    for ad in sorted(set(odalar) ^ set(alan)):
        fark.append({"kural": "oda kayıtta ve kimlikte aynı", "yer": f"{kod} · {ad}", "beklenen": "ikisinde de var",
                     "cikan": "yalnız kayıtta" if ad in odalar else "yalnız kimlikte"})
    for ad in sorted(set(odalar) & set(alan)):
        if abs(odalar[ad] - alan[ad]) > ALAN_ESIGI_M2 + 1e-9:
            fark.append({"kural": f"oda alanı kayıtla {ALAN_ESIGI_M2} m² içinde", "yer": f"{kod} · {ad}", "beklenen": odalar[ad], "cikan": alan[ad]})
    for ad in k["topolojik"]["ulasilamayan"]:
        fark.append({"kural": "her odaya girişten ulaşılır", "yer": f"{kod} · {ad}", "beklenen": "en az 1 kapı ya da açık geçiş", "cikan": "ulaşılamıyor"})
    if "mahaller" in g and "yapi" in g:                        # prefabrik İş Emri: kapılar `arasi`'ndaki iki odayı bağlar
        kenar = {tuple(sorted((e["a"], e["b"]))): len(e["kapilar"]) for e in k["topolojik"]["kenarlar"]}
        beklenen = collections.Counter()
        for a in g.get("acikliklar") or []:
            if a["tur"] in KAPI_TURLERI:
                ara = ["dis" if x == IS_EMRI_DIS else x for x in a.get("arasi") or []]
                beklenen[tuple(sorted(ara if len(ara) == 2 else ["dis"] + ara))] += 1
        for cift in sorted(set(beklenen) | {c for c, n in kenar.items() if n}):
            if beklenen.get(cift, 0) != kenar.get(cift, 0):
                fark.append({"kural": "her kapı İş Emri'ndeki iki odayı bağlar", "yer": f"{kod} · {cift[0]} ↔ {cift[1]}",
                             "beklenen": beklenen.get(cift, 0), "cikan": kenar.get(cift, 0)})
        pencere = sum(1 for a in g.get("acikliklar") or [] if a["tur"] == "pencere")
        if pencere != k["sayisal"]["pencere"] or k["topolojik"]["eslesmeyen_acikliklar"]:
            fark.append({"kural": "her pencere kimlikte bir odaya bağlı", "yer": kod, "beklenen": pencere, "cikan": k["sayisal"]["pencere"]})
    return fark


def bilinen_aciklar() -> list[dict]:
    return json.loads(BILINEN.read_text(encoding="utf-8"))["aciklar"] if BILINEN.exists() else []


def _bilinen_mi(f: dict, bilinen: list[dict]) -> bool:
    return any(b["kural"] == f["kural"] and b["yer"] == f["yer"] for b in bilinen)


def satir(kayit: dict, k: dict, yol: str) -> dict:
    """Tablonun bir satırı: aramaya ve kıyasa yetecek kadar kimlik (tam kimlik `tam` komutuyla)."""
    an, topo = k["anlamsal"], k["topolojik"]
    derin = {d["ad"]: d["derinlik"] for d in topo["dugumler"]}
    return {"kod": kayit["kod"], "gosterim": kayit.get("gosterim"), "yapi_turu": kayit.get("yapi_turu"), "kaynak": yol,
            "kaynak_sha256": k["kaynak"]["tanim_sha256"], "alan_olcusu": k["kaynak"].get("alan_olcusu"),
            "oda_programi": an["oda_programi"], "dis_olcu_cm": an["dis_olcu_cm"], "oturum_m2": an["oturum_m2"],
            "kapali_m2": an["kapali_m2"], "veranda_m2": an["veranda_m2"], "cati": an["cati"]["tip"],
            "duzen": topo["duzen"], "merkez": topo["merkez"], "imza": topo["imza"],
            "mahaller": [{"ad": m["ad"], "islev": m["islev"], "sinif": m["sinif"], "alan_m2": m["alan_m2"], "derinlik": derin.get(m["ad"]),
                          "cepheler": m["cepheler"], "pencere": len(m["pencereler"])} for m in an["mahaller"]],
            "baglantilar": [{"a": e["a"], "b": e["b"], "kapi": len(e["kapilar"]), "acik": bool(e["acik"]), "ortak_duvar_cm": e["ortak_duvar_cm"]}
                            for e in topo["kenarlar"]],
            "sayisal": k["sayisal"]}


def tablo() -> dict:
    satirlar = []
    for kayit in kayitlar():
        yol, _ = girdi(kayit)
        satirlar.append(satir(kayit, kimlik(kayit), yol))
    return {"sema": SEMA,
            "aciklama": "Havuz evlerinin yapı kimliği tablosu. Elle yazılmaz: python3 araclar/havuz_kimlik.py kur. Ad yok, yalnız havuz kodu. "
                        "Prefabrikte alan Motor'un net alanı, çelikte genel motorun metrajı; derinlik girişten kapı sayısı.",
            "ev": len(satirlar), "evler": satirlar}


def tablo_metni(t: dict) -> str:
    return json.dumps(t, ensure_ascii=False, indent=1) + "\n"


def denetle() -> tuple[list[dict], list[dict], list[str]]:
    """(kabul edilmemiş farklar, bilinen açık olarak görülen farklar, kimlik alamayan evler)."""
    bilinen = bilinen_aciklar()
    yeni, eski, hata = [], [], []
    for kayit in kayitlar():
        try:
            _, g = girdi(kayit)
            k = kimlik(kayit)
        except Exception as e:  # noqa: BLE001 — her evin hatası tabloya yazılır
            hata.append(f"{kayit['kod']}: {type(e).__name__}: {e}")
            continue
        for f in hakem(kayit, k, g):
            (eski if _bilinen_mi(f, bilinen) else yeni).append(f)
    return yeni, eski, hata


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Havuz evlerinin yapı kimliği tablosu ve hakemi")
    alt = ap.add_subparsers(dest="komut", required=True)
    alt.add_parser("kur")
    alt.add_parser("denetle")
    t = alt.add_parser("tam")
    t.add_argument("klasor", type=Path)
    t.add_argument("kodlar", nargs="*")
    a = ap.parse_args(argv)
    if a.komut == "kur":
        tb = tablo()
        TABLO.write_text(tablo_metni(tb), encoding="utf-8")
        print(f"{TABLO.relative_to(KOK)}: {tb['ev']} ev")
        return 0
    if a.komut == "denetle":
        yeni, eski, hata = denetle()
        n = len(kayitlar())
        print(f"kimlik alan ev: {n - len(hata)}/{n}")
        for h in hata:
            print("KİMLİK YOK:", h)
        print("kural | yer | beklenen | çıkan")
        for f in yeni:
            print(f"{f['kural']} | {f['yer']} | {f['beklenen']} | {f['cikan']}")
        for f in eski:
            print(f"(bilinen açık) {f['kural']} | {f['yer']} | {f['beklenen']} | {f['cikan']}")
        return 1 if yeni or hata else 0
    from beyin import yapi_kimligi as YK
    a.klasor.mkdir(parents=True, exist_ok=True)
    for kayit in kayitlar():
        if a.kodlar and kayit["kod"] not in a.kodlar:
            continue
        _, g = girdi(kayit)
        kay = YK.kaynak(g)
        k = YK.oku(kay)
        (a.klasor / f"{kayit['kod']}_kimlik.json").write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        YK.gorsel(kay, a.klasor / f"{kayit['kod']}_kimlik.png", k)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
