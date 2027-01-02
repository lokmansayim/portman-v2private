"""BK-92 (D-169), D-301 · "Portman Kullanım Kılavuzu" (etkileşimli ekran): python -m araclar.kilavuz <çıktı.html>

`kilavuz.json` (açıklama, ipucu, bayinin yazdıkları) + `senaryo.uret` (Portman'ın mesajları, düğmeleri, kartları, listeleri, PDF adları ve
resimleri; main'deki akış koduyla, D-28) + `kanal/formlar` (form ekranları) + `sablon.html` → tek dosya HTML. Resimler JPEG olarak gömülür (Portman'ın /rehber/ CSP'si: img-src data:), yazı tipi
Google Fonts'tan. Yayın: Lokman `vps/rehber_yayinla.sh` ile (kanal/rehber_yayin.py kılavuzu da denetler). Hedef örnek
`testler/kilavuz/hedef.json`, kıyas `testler/test_kilavuz.py`: Portman'ın bir mesajı değişirse test kırmızı olur ve kılavuz yeniden bakılır.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import sys
import tempfile
from pathlib import Path

from . import senaryo

KLASOR = Path(__file__).resolve().parent
METIN = KLASOR / "kilavuz.json"
SABLON = KLASOR / "sablon.html"
GORSEL_ENI = 620                 # sohbet ekranı 300 px: iki kat


def _form(o: dict, img: dict) -> dict:
    """Formun ekranı `kanal/formlar`'daki formdan: başlık, alan adları, seçeneklerin yazısı ve resmi. `img`e resimler eklenir."""
    import talep_formu as TF
    form = TF.tanim(o["kaynak"])
    ekran = next((e for e in form["screens"] if e["id"] == o["ekran"]), None)
    if ekran is None:
        raise senaryo.KilavuzHatasi(f"{o['kaynak']}: ekran yok: {o['ekran']}")
    cocuk = {c.get("name") or c["type"]: c for c in ekran["layout"]["children"]}

    def resim(ad: str, b64: str) -> str:
        img[ad] = "data:image/jpeg;base64," + b64
        return ad

    def sec(ad: str, kayit: dict, goster: list, deger: str) -> list:
        if eksik := [x for x in [*goster, deger] if x not in kayit]:
            raise senaryo.KilavuzHatasi(f"{o['kaynak']} › {ad}: seçenek yok: {', '.join(eksik)}")
        return [[resim(f"{ad}_{x}", kayit[x][1]), kayit[x][0], *([1] if x == deger else [])] for x in goster]
    if "liste" in o:                                                    # albüm: resimli ev listesi
        if o["liste"] not in cocuk:
            raise senaryo.KilavuzHatasi(f"{o['kaynak']}: liste yok: {o['liste']}")
        kayit = {x["id"]: (x["main-content"]["title"], x["start"]["image"]) for x in cocuk[o["liste"]]["list-items"]}
        alanlar = [{"ad": cocuk[o["liste"]]["label"], "secenek": sec("ev", kayit, o["goster"], o["deger"])}]
        son = next(c["label"] for e in form["screens"] for c in e["layout"]["children"] if c["type"] == "Footer")
        return {"tur": "form", "ad": ekran["title"], "dugme": son, "alanlar": alanlar}
    alanlar = []
    for a in o["alanlar"]:
        if a["alan"] not in cocuk:
            raise senaryo.KilavuzHatasi(f"{o['kaynak']}: alan yok: {a['alan']}")
        c = cocuk[a["alan"]]
        alanlar.append({"ad": c["label"], "yazi": a["yazi"]} if "yazi" in a else
                       {"ad": c["label"], "secenek": sec(a["alan"], {x["id"]: (x["title"], x["image"]) for x in c["data-source"]}, a["goster"], a["deger"])})
    return {"tur": "form", "ad": ekran["title"], "dugme": cocuk["Footer"]["label"], "alanlar": alanlar}


def _ev_sayisi() -> int:
    import talep_formu as TF
    return sum(len(c["list-items"]) for e in TF.tanim("album")["screens"] if e["id"].startswith("EVLER") for c in e["layout"]["children"] if "list-items" in c)


def _kart(metin: str) -> list[str]:
    """Kartın metni: "*PA-06 · 87 m² · 2+1*\nKapalı 72,6 m²…" → [başlık, metin]."""
    b = senaryo._BASLIK.match(metin)
    return [b[1], b[2]] if b else ["", metin]


def ogeleri_coz(metin: dict, m: dict) -> tuple[dict, dict]:
    """kilavuz.json'daki 'kaynak' anahtarlarını senaryonun mesajlarıyla ve formlarla doldurur. Dönen: (şablonun okuduğu VERI, form resimleri).
    Bayinin bastığı düğme, kart ya da satır önceki mesajda yoksa durur: kılavuz kodun sunmadığı bir adımı göstermez."""
    img: dict[str, str] = {}
    sorular = json.loads((senaryo.DEPO / "kanal" / "menu.json").read_text(encoding="utf-8"))["prompts"]

    def kay(o: dict) -> dict:
        if o["kaynak"] not in m:
            raise senaryo.KilavuzHatasi(f"kılavuzda bilinmeyen kaynak: {o['kaynak']}")
        return m[o["kaynak"]]

    def gerek(o: dict, ne: str):
        v = kay(o).get(ne)
        if not v:
            raise senaryo.KilavuzHatasi(f"{o['kaynak']}: {ne} beklenirdi")
        return v
    bolumler = []
    for bl in metin["bolumler"]:
        adimlar, dugmeler, basilan = [], [], None
        for a in bl["adimlar"]:
            og = []
            for o in a["ogeler"]:
                t = o["tur"]
                if t in ("yaziyor", "konum"):
                    og.append(o)
                elif t == "sorular":
                    og.append({"tur": t, "liste": sorular, "on": o["on"]})
                    basilan = sorular[o["on"]]
                elif t in ("sec", "seckart"):
                    if o["sira"] >= len(dugmeler):
                        raise senaryo.KilavuzHatasi(f"{a['baslik']}: {o['sira'] + 1}. düğme yok ({dugmeler})")
                    og.append(o)
                    basilan = dugmeler[o["sira"]] if dugmeler[o["sira"]] else None
                elif t == "out":
                    if basilan is not None and o.get("metin") != basilan:
                        raise senaryo.KilavuzHatasi(f"{a['baslik']}: bayi \"{o.get('metin')}\" yazıyor, basılan \"{basilan}\"")
                    og.append(o)
                    basilan = None
                elif t == "in":
                    b = kay(o)
                    govde = b["metin"].split("\n\n")[0] if o.get("ilk_paragraf") else b["metin"]
                    og.append({"tur": t, **({"bas": b["bas"]} if b["bas"] else {}), "metin": govde, **{x: o[x] for x in ("saat", "img", "alinti") if x in o}})
                elif t == "doc":
                    og.append({"tur": "in", "doc": o["ornek"] if "ornek" in o else gerek(o, "pdf"), "saat": o["saat"]})
                elif t == "cta":
                    og.append({"tur": t, "liste": [gerek(o, "cta")]})
                    dugmeler = [None]                                   # form ve konum düğmesi: bayinin mesajı formun cevabıdır
                elif t == "btns":
                    dugmeler = [x["baslik"] for x in gerek(o, "butonlar")]
                    og.append({"tur": t, "liste": dugmeler})
                elif t == "kart":
                    dugmeler = [x["baslik"] for x in gerek(o, "butonlar")]
                    og.append({"tur": t, "liste": [[k["resim"], *_kart(k["metin"]), d] for k, d in zip(gerek(o, "kartlar"), dugmeler)]})
                elif t == "liste":
                    satir = [[x["baslik"], x["aciklama"], *([1] if x["baslik"] == o["sec"] else [])] for x in gerek(o, "liste")]
                    if o["sec"] not in [x[0] for x in satir]:
                        raise senaryo.KilavuzHatasi(f"{o['kaynak']}: satır yok: {o['sec']}")
                    og.append({"tur": t, "ad": kay(o)["metin"], "satir": satir})
                    basilan = o["sec"]
                elif t == "form":
                    og.append(_form(o, img))
                else:
                    raise senaryo.KilavuzHatasi(f"bilinmeyen öge türü: {t}")
            adimlar.append({**a, "metin": a["metin"].replace("{ev_sayisi}", str(_ev_sayisi())), "ogeler": og})
        bolumler.append({**bl, "adimlar": adimlar})
    return {"yol": metin["yol"], "bolumler": bolumler}, img


def hedef_ozeti(m: dict) -> dict:
    """Kıyas için: Portman'ın mesajları, düğmeleri, kartları, listeleri ve PDF adları (bayinin gördüğü her yazı; talep numarası yok)."""
    return {a: {"bas": v["bas"], "metin": v["metin"], "butonlar": [b["baslik"] for b in v["butonlar"]],
                **({"kartlar": [k["metin"] for k in v["kartlar"]]} if v.get("kartlar") else {}),
                **({"liste": [[x["baslik"], x["aciklama"]] for x in v["liste"]]} if v.get("liste") else {}),
                **{x: v[x] for x in ("cta", "pdf") if v.get(x)}} for a, v in sorted(m.items())}


def _jpeg(yol: Path, en: int) -> str:
    from PIL import Image
    im = Image.open(yol).convert("RGB")
    if im.width > en:
        im = im.resize((en, round(im.height * en / im.width)), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=82, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def sayfa(gorseller: Path | None = None) -> tuple[str, dict]:
    """Dönen: (index.html metni, senaryonun mesajları)."""
    with tempfile.TemporaryDirectory(prefix="kilavuz_gorsel_") as d:
        g = Path(gorseller or d)
        g.mkdir(parents=True, exist_ok=True)
        m = senaryo.uret(gorseller=g)
        veri, img = ogeleri_coz(json.loads(METIN.read_text(encoding="utf-8")), m)
        ogeler = [o for b in veri["bolumler"] for a in b["adimlar"] for o in a["ogeler"]]
        kullanilan = {o["img"] for o in ogeler if "img" in o} | {k[0] for o in ogeler if o["tur"] == "kart" for k in o["liste"]}
        yollar = {ad: g / f"{ad}.png" for ad in kullanilan}
        yollar["kaynak"] = senaryo.CIZIM
        eksik = sorted(ad for ad in kullanilan if not yollar[ad].exists())
        if eksik:
            raise senaryo.KilavuzHatasi(f"resim üretilmedi: {', '.join(eksik)}")
        img.update({ad: _jpeg(yollar[ad], GORSEL_ENI) for ad in sorted(kullanilan)})
    s = SABLON.read_text(encoding="utf-8")
    for yer, deger in (("__VERI__", veri), ("__GORSELLER__", img)):
        if s.count(yer) != 1:
            raise senaryo.KilavuzHatasi(f"şablonda {yer} bir kez olmalı")
        s = s.replace(yer, json.dumps(deger, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    return s, m


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m araclar.kilavuz", description=__doc__.split("\n")[0])
    ap.add_argument("cikti", type=Path, help="yazılacak HTML (ör. portman_kullanim_kilavuzu.html)")
    ap.add_argument("--gorseller", type=Path, help="ara resimlerin (PNG) kalacağı klasör")
    a = ap.parse_args(argv)
    try:
        s, m = sayfa(a.gorseller)
    except senaryo.KilavuzHatasi as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1
    sys.path.insert(0, str(senaryo.DEPO / "kanal"))
    import rehber_yayin
    sorun, bilgi = rehber_yayin.denetle(s.encode("utf-8"))
    if sorun:
        print("HATA: yayın denetimi: " + "; ".join(sorun), file=sys.stderr)
        return 1
    a.cikti.write_text(s, encoding="utf-8")
    print(f"{a.cikti} · {bilgi['boyut'] / 1e3:.0f} KB · sha256 {bilgi['sha256'][:16]}… · {bilgi.get('baslik')} · {len(m)} Portman mesajı")
    return 0
