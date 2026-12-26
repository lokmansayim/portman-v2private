"""İE-51 (D-279) · Kayan resim kartları: plan ve çatı seçiminde her seçenek kendi resmi, ölçüsü ve düğmesiyle bir kart (WhatsApp interaktif
"carousel"; Meta: 2–10 kart). `worker.secenek_satirlari` ayar açıkken (`kayan_kart.acik`) kullanır.

- Metin kodun bugünkü mesajından çıkar (`beyin/secenek.mesaj_metni`, `cati_mesaji`): numaralı seçenek satırları kartlara geçer, son cümle
  Lokman'ın onayladığı eskizdeki cümle olur; öteki notlar aynen kalır. Hiçbir şey kesilmez: metin tanınmazsa ya da Meta'nın sınırına
  sığmazsa `KartYok` yükselir ve bugünkü mesaj gider.
- Resim: prefabrik planda Motor'un plan görseli (`bayi_gorseli.plan_gorseli`), kart boyunda okunacak yazıyla yeniden çizilir; çatı setinde
  ve çelikte kayıttaki görsel. Meta kart resmini cihaza göre yatay kesebilir (şablon kartlarının belgesi); resim bu yüzden yatay beyaz zemine
  ortalanır, alt alta iki parçalı görsel (ön ve sol görünüş; plan ve perspektifler) yan yana konur. Oran ayardan (`kayan_kart.oran`).
- Yayın: `<veri>/yayin/kart/<22 karakter>.png`; ad resmin özetidir (aynı resim bir kez yazılır), nginx yalnız bu adı sunar
  (`vps/nginx/portman.conf`, `/kart/`). Meta resmi bu adresten alamadı (131000, 26 Aralık 2026): gönderici yayın dizinindeki dosyayı
  WhatsApp'a yükler, kart yüklenen kimlikle gider (`meta_api.kart_resimleri`); satırdaki adres dosyanın adını taşır.
  Resimde bayi, müşteri ve İş Emri bilgisi yoktur: yalnız katalog planı.
"""
from __future__ import annotations

import base64
import hashlib
import io
import os
import re
from pathlib import Path

EN_AZ, EN_COK = 2, 10                        # Meta: carousel 2–10 kart
GOVDE_EN_COK, KART_METNI_EN_COK, KART_SATIR_SONU, DUGME_EN_COK = 1024, 160, 2, 20
ORAN = 1.91                                  # kart resminin eni ÷ boyu; ayar `kayan_kart.oran` (0,8–2,0)
GENISLIK_PX = 1200
KENAR = 0.03                                 # resmin çevresindeki beyaz pay (boyun oranı)
EN_GENIS = 1.6                               # içerik eni ≤ 1,6 × boy: daha dar kesen telefonda yandan yalnız beyaz pay gider
PLAN_CM_PX = 2.4                             # plan görselinin ölçeği: oda adı kartta okunur, m² yazısına binmez
SAYFA_PAYI_PT = 120                          # plan sayfasına yanlardan eklenen pay (başlık ve alt not kesilmesin; fazlası kırpılır)
YAN_YANA_ORAN = 1.4                          # bundan dar kartta iki parçalı görsel alt alta kalır
ANAHTAR = re.compile(r"[A-Za-z0-9_-]{22}")   # vps/nginx/portman.conf'taki desenle aynı (testle denetlenir)

KAYDIR = "Resimleri yana kaydırın."
_ALAN_SONU = re.compile(r"Planın düğmesine basın ya da kodunu yazın \((örn\. \"[^\"\n]+\")\)\.")
_CATI_SONU = re.compile(r"Birini seçin ya da yazın \(örn\. \"[^\"\n]+\"\)\.")
_ILK_UC = re.compile(r" İlk \d+ plan:$")
_PLAN_SAYISI = re.compile(r" için (\d+) plan var\.")
LISTE_NOTU = ("Önce listeden seçin (numara ya da düğme).", "Önce kartlardan seçin (kod ya da düğme).")     # beyin/karar.py; kartta numara yok


class KartYok(ValueError):
    """Kart kurulamadı (neden metni günlük içindir); çağıran bugünkü seçenek mesajını gönderir."""


# ───────────────────────── metin ─────────────────────────
def _gosterim(a: dict) -> str:
    return str(a.get("gosterim") or a["kod"])


def ana_metin(metin: str, adaylar: list[dict], tur: str) -> tuple[str, list[str]]:
    """Bugünkü seçenek mesajı → (kartların üstündeki ana metin, çıkan seçenek satırlarının numarasız metni)."""
    if tur not in ("alan", "cati_varyanti"):                      # İE-14'ün yeni plan seti: bugünkü mesaj (eskizde yok)
        raise KartYok(f"set türü {tur}")
    satirlar = str(metin or "").split("\n")
    basliklar = [f"{a.get('sira')}. {_gosterim(a)} · " for a in adaylar]
    bas = next((i for i, s in enumerate(satirlar) if s.startswith(basliklar[0])), None)
    if bas is None:
        raise KartYok("mesajda seçenek satırı yok")
    n = 0
    while n < len(basliklar) and bas + n < len(satirlar) and satirlar[bas + n].startswith(basliklar[n]):
        n += 1
    if tur == "cati_varyanti" and n != len(adaylar):              # çatı satırlarının hepsi mesajdadır; alan setinde ilk üç plan
        raise KartYok(f"mesajda {n} satır, sette {len(adaylar)} çatı")
    on, kalan = "\n".join(satirlar[:bas]).rstrip(), "\n".join(satirlar[bas + n:]).lstrip("\n")
    m = (_ALAN_SONU if tur == "alan" else _CATI_SONU).match(kalan)
    if not m:
        raise KartYok("mesajın son cümlesi tanınmadı")
    son = f"{KAYDIR} Beğendiğiniz planın düğmesine basın ya da kodunu yazın ({m.group(1)})." if tur == "alan" else KAYDIR
    n_plan = _PLAN_SAYISI.search(on)                              # sette en çok 10 plan durur; bulunan sayı büyükse kaçının geldiği yazılır
    ilk = f" İlk {len(adaylar)} plan aşağıda." if n_plan and int(n_plan.group(1)) > len(adaylar) else ""
    govde = (_ILK_UC.sub(ilk, on) + " " + son + kalan[m.end():].replace(*LISTE_NOTU)).strip()
    if len(govde) > GOVDE_EN_COK:
        raise KartYok(f"ana metin {len(govde)} karakter")
    return govde, [s[len(b):] for s, b in zip(satirlar[bas:bas + n], basliklar)]


def kart_metni(a: dict, tur: str, satir: str | None = None) -> str:
    """Kartın metni: ilk satır kalın. Plan: kod, m², oda programı; kapalı alan; veranda (adıyla). Çatı: kod, "evin çatısı" ya da
    "çatı K"; çatının adı (`satir`: mesajdaki "evin çatısı (Beşik, kalkan önde)")."""
    from beyin import secenek as SC
    g = _gosterim(a)
    if tur == "cati_varyanti":
        etiket, _, ad = str(satir or "").partition(" (")
        parca = [f"*{g} · {etiket}*"] + ([ad.removesuffix(")") if ad.count("(") < ad.count(")") else ad] if ad else [])
    else:
        bas = [g] + ([f"{SC._m2_yazi(a['katalog_m2'])} m²"] if a.get("katalog_m2") is not None else []) \
            + ([SC.oda_adi(a["oda_programi"])] if a.get("oda_programi") else [])
        parca = [f"*{' · '.join(bas)}*"]
        if a.get("kapali_m2") is not None:
            parca.append(f"Kapalı {SC._m2_yazi(a['kapali_m2'])} m²")
        if (SC._f(a.get("veranda_m2")) or 0) > 0:
            parca.append(f"{SC.acik_alan_adi(a).capitalize()} {SC._m2_yazi(a['veranda_m2'])} m²")
    out = "\n".join(parca)
    if len(out) > KART_METNI_EN_COK or out.count("\n") > KART_SATIR_SONU:
        raise KartYok(f"{g} kartının metni sığmadı ({len(out)} karakter)")
    return out


def dugme(a: dict) -> str:
    b = f"Seç: {_gosterim(a)}"
    if len(b) > DUGME_EN_COK:
        raise KartYok(f"düğme yazısı uzun: {len(b)} karakter")
    return b


# ───────────────────────── resim ─────────────────────────
def oran_oku(ayar: dict | None) -> float:
    o = (ayar or {}).get("oran")
    return float(o) if isinstance(o, (int, float)) and not isinstance(o, bool) and 0.8 <= o <= 2.0 else ORAN


def _kirp(im):
    """Beyaz kenarı atar; bomboş resim olduğu gibi döner."""
    from PIL import Image, ImageChops
    kutu = ImageChops.difference(im, Image.new("RGB", im.size, "white")).point(lambda v: 255 if v > 5 else 0).getbbox()
    return im.crop(kutu) if kutu else im


def ikiye_bol(im):
    """Alt alta iki parçalı görselin (ön ve sol görünüş; plan ve altındaki çatı planı, perspektifler) iki parçası. Ayrım, bir başlık
    satırının hemen üstündeki en geniş boş banttır. Böyle bir bant yoksa None (görsel tek parça kalır)."""
    import numpy as np
    dolu = (np.asarray(im.convert("L")) < 250).any(axis=1)
    H, bloklar, bas = len(dolu), [], None
    for i, d in enumerate([*dolu, False]):
        if d and bas is None:
            bas = i
        elif not d and bas is not None:
            bloklar.append((bas, i)); bas = None
    aday = [(b[0] - a[1], a[1], b[0]) for a, b in zip(bloklar, bloklar[1:])
            if b[1] - b[0] <= 0.035 * H and 0.35 * H <= a[1] and b[0] <= 0.85 * H]
    if not aday or max(aday)[0] < 0.02 * H:
        return None
    _, ust_son, alt_bas = max(aday)
    return im.crop((0, 0, im.width, ust_son)), im.crop((0, alt_bas, im.width, H))


def kart_resmi(im, oran: float = ORAN):
    """Çizim → kart resmi: beyaz zemine ortalanmış, bütünü görünen (GENISLIK_PX × GENISLIK_PX ÷ oran). Çizim değişmez, yalnız ölçeklenir;
    yatay kartta iki parçalı görselin parçaları yan yana gelir."""
    from PIL import Image
    W, H = GENISLIK_PX, int(round(GENISLIK_PX / oran))
    pay = int(round(KENAR * H)); eh, ew = H - 2 * pay, min(W - 2 * pay, int(EN_GENIS * H))
    im = im.convert("RGB")
    olcek = lambda gen, yuk: min(ew / gen, eh / yuk)
    parcalar = ikiye_bol(im) if oran >= YAN_YANA_ORAN else None
    tek = _kirp(im)
    if parcalar:
        p, q = (_kirp(x) for x in parcalar)
        ara = 2 * pay                                              # iki parça kendi ölçeğiyle, yan yana ve ortalı
        q_ew = max(1, ew - ara - int(p.width * olcek(p.width, p.height)))
        s_ort = min((ew - ara) / (p.width + q.width), eh / max(p.height, q.height))      # iki parça aynı ölçekte (iki görünüş)
        if s_ort > olcek(tek.width, tek.height):
            olcekler = (s_ort, s_ort)
        else:                                                     # büyük plan solda tam boy, alt şerit kalan ene (çelik kartı)
            olcekler = (olcek(p.width, p.height), min(q_ew / q.width, eh / q.height))
        if olcekler[0] > olcek(tek.width, tek.height) and olcekler[1] >= 0.8 * olcek(tek.width, tek.height):
            kucuk = [x.resize((max(1, round(x.width * s)), max(1, round(x.height * s))), Image.LANCZOS) for x, s in zip((p, q), olcekler)]
            zemin = Image.new("RGB", (W, H), "white"); x0 = (W - kucuk[0].width - ara - kucuk[1].width) // 2
            for k in kucuk:
                zemin.paste(k, (x0, (H - k.height) // 2)); x0 += k.width + ara
            return zemin
    s = olcek(tek.width, tek.height)
    k = tek.resize((max(1, round(tek.width * s)), max(1, round(tek.height * s))), Image.LANCZOS)
    zemin = Image.new("RGB", (W, H), "white"); zemin.paste(k, ((W - k.width) // 2, (H - k.height) // 2))
    return zemin


def _yazi_tipini_sabitle() -> None:
    """Kart resmi her makinede aynı çıksın: matplotlib'in kendi varsayılanları ve DejaVu Sans (canlı sunucunun plan görsellerindeki yazı tipi).
    Makinenin ayar dosyası (MATPLOTLIBRC) başka yazı tipi verirse kart resmi değişiyordu. `rc_context` içinde çağrılır."""
    import matplotlib
    matplotlib.rcdefaults()
    matplotlib.rcParams.update({"font.family": ["sans-serif"], "font.sans-serif": ["DejaVu Sans"], "text.hinting": "default"})


def plan_resmi(ie: dict, odalar: dict | None):
    """Prefabrik planın kart için çizimi: Motor'un plan görseli (aynı çizim), yazısı kart boyunda okunacak ölçekte; vektörden resme."""
    import tempfile
    import matplotlib
    import pymupdf
    from PIL import Image
    from motor import bayi_gorseli as BG, geometry as G
    pl = G.kur(G.vadili_veranda(ie))
    x = [0.0, float(pl.W)] + [v["rect"][i] for v in pl.dis_verandalar for i in (0, 2)] + [n[0] for kb in pl.kubbeler for n in kb["dis"]]
    en = max(x) - min(x) + 240                                    # plan_gorseli'nin çerçevesi ve iki yanındaki 120 cm pay
    with tempfile.TemporaryDirectory(prefix="pm_kart_") as d, matplotlib.rc_context():
        _yazi_tipini_sabitle()
        yol = BG.plan_gorseli(ie, Path(d) / "plan.pdf", {"rooms_m2": odalar or {}}, int(round(en / PLAN_CM_PX)))
        with pymupdf.open(str(yol)) as b:
            r = b[0].rect                                         # dar evde başlık ve alt not sayfadan taşar: sayfa yanlardan genişler
            b[0].set_mediabox(pymupdf.Rect(r.x0 - SAYFA_PAYI_PT, r.y0, r.x1 + SAYFA_PAYI_PT, r.y1))
            pix = b[0].get_pixmap(dpi=250, alpha=False)
            return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def aday_resmi(a: dict, tur: str, katalog, kok: Path):
    """Seçeneğin çizimi: prefabrik alan setinde plan yeniden çizilir (çizilemezse kayıttaki görsel), öteki setlerde kayıttaki görsel."""
    from PIL import Image
    if tur == "alan" and a.get("motor") != "genel":
        try:
            import json
            tam = katalog.aday(a["kod"])
            ie = json.loads((Path(kok) / tam["sablon"]).read_text(encoding="utf-8"))
            return plan_resmi(ie, (tam.get("ozet") or {}).get("odalar"))
        except Exception:
            pass
    yol = Path(kok) / str(a.get("gorsel") or "")
    if not a.get("gorsel") or not yol.is_file():
        raise KartYok(f"{_gosterim(a)} görseli yok")
    with Image.open(yol) as im:
        return im.convert("RGB")


# ───────────────────────── yayın ─────────────────────────
def yayinla(png: bytes, ayar: dict | None, kok: Path) -> str:
    """Resmi yayın dizinine koyar, https adresini döner. Dizini `vps/nginx_uygula.sh` açar; adres `kayan_kart.taban_url`."""
    taban = str((ayar or {}).get("taban_url") or "").rstrip("/")
    if not re.fullmatch(r"https://[^\s\"'<>]+", taban):
        raise KartYok("kayan_kart.taban_url yok ya da https:// ile başlamıyor (vps/kart_ac.sh yazar)")
    kok = Path(kok)
    if not kok.is_dir():
        raise KartYok(f"yayın dizini yok ({kok.name}); sunucuda vps/nginx_uygula.sh açar")
    ad = base64.urlsafe_b64encode(hashlib.sha256(png).digest()).decode("ascii")[:22]
    hedef = kok / f"{ad}.png"
    if not hedef.is_file():
        gecici = kok / f".{ad}.{os.getpid()}.yeni"               # nginx deseni bu adı sunmaz; yarım dosya görünmez
        gecici.write_bytes(png)
        os.chmod(gecici, 0o644)
        os.replace(gecici, hedef)
    return f"{taban}/{ad}.png"


def etkilesim(metin: str, st: dict, katalog, ayar: dict, sablon_koku: Path, yayin_koku: Path, kayit_koku: Path | None = None) -> dict:
    """Seçenek seti → Meta'nın carousel nesnesi. Kurulamazsa `KartYok`. `kayit_koku`: kart resimlerinin iş kaydındaki kopyası."""
    adaylar, tur = st["adaylar"], str(st.get("tur") or "alan")
    if not EN_AZ <= len(adaylar) <= EN_COK:
        raise KartYok(f"{len(adaylar)} seçenek")
    if any(a.get("durum") == "test" for a in adaylar):            # deneme verisinin işareti bileşik görselde
        raise KartYok("test verisi")
    govde, satirlar = ana_metin(metin, adaylar, tur)
    hazir = [(kart_metni(a, tur, satirlar[i] if i < len(satirlar) else None), dugme(a)) for i, a in enumerate(adaylar)]
    kartlar, oran = [], oran_oku(ayar)
    for i, (a, (yazi, d)) in enumerate(zip(adaylar, hazir)):
        b = io.BytesIO(); kart_resmi(aday_resmi(a, tur, katalog, sablon_koku), oran).save(b, "PNG")
        png = b.getvalue()
        if kayit_koku:
            Path(kayit_koku).mkdir(parents=True, exist_ok=True)
            (Path(kayit_koku) / f"kart_{i + 1:02d}.png").write_bytes(png)
        kartlar.append({"card_index": i, "type": "cta_url", "header": {"type": "image", "image": {"link": yayinla(png, ayar, yayin_koku)}},
                        "body": {"text": yazi},
                        "action": {"buttons": [{"type": "quick_reply", "quick_reply": {"id": f"s:{st['id']}:{a['kod']}", "title": d}}]}})
    return {"type": "carousel", "body": {"text": govde}, "action": {"cards": kartlar}}


def ornek(veri: Path, taban: str, kod: Path, aday: str = "PA06") -> dict:
    """Depodaki bir katalog planının kart resmini ajanın koduyla üretir ve yayımlar (`vps/kart_ac.sh`; kişi ve bayi verisi yok)."""
    import json
    tam = next(a for a in json.loads((Path(kod) / "beyin" / "veri" / "adaylar_prefabrik.json").read_text(encoding="utf-8")) if a["kod"] == aday)
    ie = json.loads((Path(kod) / "is_emri" / tam["sablon"]).read_text(encoding="utf-8"))
    b = io.BytesIO(); kart_resmi(plan_resmi(ie, tam["ozet"]["odalar"])).save(b, "PNG")
    url = yayinla(b.getvalue(), {"taban_url": taban}, Path(veri) / "yayin" / "kart")
    return {"url": url, "ad": url.rsplit("/", 1)[1]}


if __name__ == "__main__":
    import argparse
    import json
    import sys
    ap = argparse.ArgumentParser(description="İE-51 kart resminin örnek yayını (vps/kart_ac.sh)")
    ap.add_argument("islem", choices=["ornek"])
    ap.add_argument("--veri", required=True)
    ap.add_argument("--taban", required=True)
    ns = ap.parse_args()
    KOD = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(KOD))
    print(json.dumps(ornek(Path(ns.veri), ns.taban, KOD), ensure_ascii=False))
