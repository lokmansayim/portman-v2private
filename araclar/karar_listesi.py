#!/usr/bin/env python3
"""Karar listesi ve sıradaki boş numara: elle yazılmaz, dosyalardan üretilir (D-262, BK-154).

Kaynak dosyalardır: her karar `KARARLAR/D-NN.md`, her iş emri `docs/is_emirleri/BK-NN.md` ya da `IE-NN*.md`.
Liste ve "sıradaki boş" bu dosyalardan hesaplanır; hiçbir iş ortak bir listeye satır yazmaz (çakışma buradan doğuyordu).

Kullanım:
  python3 araclar/karar_listesi.py                 karar listesi (Markdown tablo, numara sırasıyla) ekrana
  python3 araclar/karar_listesi.py --yaz <dosya>   aynı liste dosyaya (depo dışına; depoya commit'lenmez)
  python3 araclar/karar_listesi.py numara          sıradaki boş D, BK ve İE: main + açık PR'lar (gh gerekir)
  python3 araclar/karar_listesi.py numara --yerel  yalnız bu çalışma ağacı (ağ yok)
  python3 araclar/karar_listesi.py denetle         başlık ve çift numara denetimi; çıkış 0 temiz, 1 hata

Çıkış kodu (numara): 0 tamam; 2 açık PR'lar okunamadı (sonuç yalnız yerel dosyalardan, güvenilmez).
Yalnız okur. Ağ çağrısı yalnız GitHub'a (`gh api`), yalnız `numara` komutunda.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
DEPO = "lokmansayim/portman-v2private"
SERILER = ("D", "BK", "İE")

_KARAR_DOSYASI = re.compile(r"^[Dd]-(\d+)\.md$")
_IS_EMRI_DOSYASI = re.compile(r"^(BK|IE)-(\d+)(?:-[^/]*)?\.md$", re.I)
_YOL_KARAR = re.compile(r"^KARARLAR/[Dd]-(\d+)\.md$")
_YOL_IS_EMRI = re.compile(r"^docs/is_emirleri/(BK|IE)-(\d+)(?:-[^/]*)?\.md$", re.I)
# PR başlığındaki numaralar: "BK-153 (D-261): …", "İE-43 PR-13"
_BASLIKTA = re.compile(r"(?<![\w-])(D|BK|İE|IE)-(\d+)(?!\d)")


def _seri(ad: str) -> str:
    ad = ad.upper().replace("İ", "I")
    return "İE" if ad == "IE" else ad


def kararlar(kok: Path = KOK) -> list[dict]:
    """KARARLAR/D-NN.md dosyaları, numara sırasıyla: {no, kod, dosya, baslik, ilk_satir}."""
    cikti = []
    for p in (kok / "KARARLAR").iterdir():
        m = _KARAR_DOSYASI.match(p.name)
        if not m:
            continue
        with p.open(encoding="utf-8") as f:
            ilk = f.readline().rstrip("\n")
        no = int(m.group(1))
        kod = f"D-{no:02d}"
        b = re.match(rf"^# {re.escape(kod)}(?:\s*[·:—-]\s*|\s+)(.*)$", ilk)
        cikti.append({"no": no, "kod": kod, "dosya": p.name, "baslik": (b.group(1).strip() if b else ""), "ilk_satir": ilk})
    return sorted(cikti, key=lambda k: (k["no"], k["dosya"]))


def is_emirleri(kok: Path = KOK) -> list[dict]:
    """docs/is_emirleri/ belgeleri: {seri, no, dosya}. Bir numaranın birden çok belgesi olabilir (IE-04-canli.md)."""
    cikti = []
    for p in (kok / "docs" / "is_emirleri").iterdir():
        m = _IS_EMRI_DOSYASI.match(p.name)
        if m:
            cikti.append({"seri": _seri(m.group(1)), "no": int(m.group(2)), "dosya": p.name})
    return sorted(cikti, key=lambda k: (k["seri"], k["no"], k["dosya"]))


def denetle(kok: Path = KOK) -> list[str]:
    """Hata listesi: başlığı dosya adıyla tutmayan karar, aynı numarayı taşıyan iki karar dosyası."""
    hatalar, gorulen = [], {}
    for k in kararlar(kok):
        if k["dosya"] != f"{k['kod']}.md":
            hatalar.append(f"{k['dosya']}: dosya adı {k['kod']}.md olmalı")
        if not k["baslik"]:
            hatalar.append(f"{k['dosya']}: ilk satır '# {k['kod']} · <başlık>' değil: {k['ilk_satir'][:60]!r}")
        if k["no"] in gorulen:
            hatalar.append(f"{k['kod']}: iki dosya ({gorulen[k['no']]}, {k['dosya']})")
        gorulen[k["no"]] = k["dosya"]
    return hatalar


def tablo(kok: Path = KOK) -> str:
    """Karar listesi, Markdown tablo. Bağlantılar KARARLAR/ klasörüne göredir."""
    ks = kararlar(kok)
    satirlar = [f"# Karar listesi (D serisi, {len(ks)} karar)", "",
                "Bu liste `python3 araclar/karar_listesi.py` ile karar dosyalarından üretildi; elle yazılmaz (D-262).", "",
                "| No | Karar |", "|---|---|"]
    for k in ks:
        satirlar.append(f"| [{k['kod']}]({k['dosya']}) | {k['baslik'].replace('|', chr(92) + '|')} |")
    return "\n".join(satirlar) + "\n"


def numaralar(yollar=(), basliklar=()) -> dict[str, set[int]]:
    """Dosya yollarından ve PR başlıklarından kullanılmış numaralar: {"D": {…}, "BK": {…}, "İE": {…}}."""
    kullanilan = {s: set() for s in SERILER}
    for y in yollar:
        m = _YOL_KARAR.match(y)
        if m:
            kullanilan["D"].add(int(m.group(1)))
            continue
        m = _YOL_IS_EMRI.match(y)
        if m:
            kullanilan[_seri(m.group(1))].add(int(m.group(2)))
    for b in basliklar:
        for seri, no in _BASLIKTA.findall(b):
            kullanilan[_seri(seri)].add(int(no))
    return kullanilan


def yerel_yollar(kok: Path = KOK) -> list[str]:
    return ([f"KARARLAR/{k['dosya']}" for k in kararlar(kok)]
            + [f"docs/is_emirleri/{i['dosya']}" for i in is_emirleri(kok)])


def siradaki_bos(*kaynaklar: dict[str, set[int]]) -> dict[str, int]:
    """Her seride bütün kaynaklardaki en büyük numara + 1. Aradaki boşluk doldurulmaz (eski numara geri verilmez)."""
    return {s: max((n for k in kaynaklar for n in k.get(s, ())), default=0) + 1 for s in SERILER}


def _gh(yol: str):
    r = subprocess.run(["gh", "api", yol], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:200])
    return json.loads(r.stdout)


def _sayfali(yol: str) -> list:
    hepsi, sayfa = [], 1
    while True:
        parca = _gh(f"{yol}{'&' if '?' in yol else '?'}per_page=100&page={sayfa}")
        hepsi += parca
        if len(parca) < 100:
            return hepsi
        sayfa += 1


def acik_prlar(depo: str = DEPO) -> list[dict]:
    """Açık PR'lar: {no, baslik, yollar}. Yalnız karar ve iş emri dosyaları tutulur."""
    cikti = []
    for pr in _sayfali(f"repos/{depo}/pulls?state=open"):
        yollar = [d["filename"] for d in _sayfali(f"repos/{depo}/pulls/{pr['number']}/files")
                  if _YOL_KARAR.match(d["filename"]) or _YOL_IS_EMRI.match(d["filename"])]
        cikti.append({"no": pr["number"], "baslik": pr["title"], "yollar": yollar})
    return cikti


def _numara_komutu(o) -> int:
    yerel = numaralar(yerel_yollar())
    kaynaklar, cikis, notlar = [yerel], 0, []
    if not o.yerel:
        try:
            prlar = acik_prlar(o.depo)
            for pr in prlar:
                k = numaralar(pr["yollar"], [pr["baslik"]])
                kaynaklar.append(k)
                alinan = ", ".join(f"{s}-{n}" for s in SERILER for n in sorted(k[s]) if n not in yerel[s])
                if alinan:
                    notlar.append(f"  açık PR #{pr['no']}: {alinan}")
            notlar.insert(0, f"Bakılan yer: bu çalışma ağacı + {len(prlar)} açık PR.")
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as e:
            cikis = 2
            notlar.append(f"DİKKAT: açık PR'lar okunamadı ({e}). Sonuç yalnız bu çalışma ağacından; numarayı almadan önce yeniden dene.")
    else:
        notlar.append("Bakılan yer: yalnız bu çalışma ağacı (--yerel). Açık PR'ların numaraları görünmez.")
    bos = siradaki_bos(*kaynaklar)
    print("Sıradaki boş: " + ", ".join(f"{s}-{bos[s]}" for s in SERILER))
    print("\n".join(notlar))
    print("Numarayı alınca aynı gün karar ya da iş emri dosyasını yaz ve taslak PR aç: numara o zaman herkese görünür.")
    return cikis


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="karar_listesi.py", description="Karar listesi ve sıradaki boş numara (D-262)")
    ap.add_argument("komut", nargs="?", choices=["liste", "numara", "denetle"], default="liste")
    ap.add_argument("--yaz", metavar="DOSYA", help="listeyi dosyaya yaz (depo dışına)")
    ap.add_argument("--yerel", action="store_true", help="numara: açık PR'lara bakma")
    ap.add_argument("--depo", default=DEPO, help="GitHub deposu (sahip/ad)")
    o = ap.parse_args(argv)
    if o.komut == "numara":
        return _numara_komutu(o)
    if o.komut == "denetle":
        hatalar = denetle()
        print("\n".join(hatalar) if hatalar else f"temiz: {len(kararlar())} karar dosyası, çift numara yok")
        return 1 if hatalar else 0
    metin = tablo()
    if o.yaz:
        hedef = Path(o.yaz).resolve()
        if hedef == KOK or KOK in hedef.parents:
            print("DUR: liste depoya yazılmaz (her iş aynı dosyayı değiştirir, çakışır). Depo dışında bir yol ver.", file=sys.stderr)
            return 1
        hedef.write_text(metin, encoding="utf-8")
        print(f"{hedef}: {len(kararlar())} karar")
    else:
        sys.stdout.write(metin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
