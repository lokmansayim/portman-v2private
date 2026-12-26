"""İE-53 · Hazır evler albümü: havuzdaki tek kat prefabrik evler WhatsApp formunun (Flow, uç noktasız) içinde resimli liste olarak gezilir.

Ekranlar: ALBUM (gruplar) → EVLER_x (grubun evleri) → EV (seçilen evin planı ve [Planını gönder] düğmesi). Bayinin seçtiği ev katalog koduyla
gelen talep gibi işlenir (`worker.form_cikarimi`): plan, onay ve çatı bugünkü yoldan gider; LLM çağrılmaz.

- Gruplar `formlar/album.json`'dadır; evler kayıttan okunur (`beyin/veri/adaylar_prefabrik.json` ve `havuz/`). Hiçbir grubun almadığı, iki
  gruba giren ya da resmi olmayan ev `AlbumHatasi` verir: ev albümden sessizce düşmez. Resimleri `araclar/album_resimleri.py` çizer.
- Meta'nın sınırları (NavigationList, Flow JSON 6.2+): listede en çok 20 satır, ekranda en çok 2 liste ve listeden başka bileşen yok; satır başlığı
  en çok 30, alt satırı en çok 80 harf; resim en çok 100 KB. Liste son ekranda olamaz, bu yüzden seçim ayrı ekranda gönderilir.
- `ev_resmi`: son ekranın resmi satırdan geçirilir. Meta'nın belgesi satırdan resim geçirmeyi yazmıyor; taslakta (telefonda) denenir, çalışmazsa
  `false` yapılır ve son ekran yazıyla kalır.
Yalnız standart kitaplık: `vps/flow_taslak.py` bu modülü sunucunun sistem Python'uyla yükler."""
from __future__ import annotations

import base64
import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
FORMLAR = Path(__file__).resolve().parent / "formlar"
RESIMLER = FORMLAR / "album"
KARELER = FORMLAR / "kare"                                                        # satır resmi: Meta satırdaki resmi kareye kırpar
KAYIT = KOK / "beyin" / "veri" / "adaylar_prefabrik.json"
HAVUZ = KOK / "beyin" / "veri" / "havuz"
LISTE_EN_COK, LISTE_EKRANDA = 20, 2
BASLIK_EN_COK, ALT_SATIR_EN_COK, RESIM_EN_COK = 30, 80, 100 * 1024
DAVET = "Hazır evlerimiz bu albümde. Beğendiğiniz eve dokunun, ön onay planını hazırlayayım."
ALBUMSUZ = "Hazır evlerden size uygun olanları göstereyim. Oda sayısını ve metrekareyi yazın (örn. \"2+1, 70 m²\")."

SUNULMUYOR = "Bu evin planını şu an hazırlayamıyorum. Lokman Bey'e ilettim."
SUNULMUYOR_PATRONA = "Portman: {kim} albümden {ev} evini seçti; evin bayiye açılma (kabul) kaydı yok, plan çizilmedi."


class AlbumHatasi(ValueError):
    """Albüm kurulamadı (nedeni metninde)."""


def _oku(yol: Path):
    return json.loads(yol.read_text(encoding="utf-8"))


def evler() -> dict[str, dict]:
    """kod → havuz kaydı; tek kat prefabrik, geçerli. Sıra: alan, sonra kod."""
    kayitlar = _oku(KAYIT) + [_oku(f) for f in sorted(HAVUZ.glob("*.json"))]
    secilen = [a for a in kayitlar if a.get("yapi_turu", "prefabrik") == "prefabrik" and a.get("kat", 1) == 1 and a.get("durum") == "gecerli"]
    return {a["kod"]: a for a in sorted(secilen, key=lambda a: (float(a["katalog_m2"]), a["kod"]))}


def _sayi(x: float) -> str:
    return f"{float(x):.1f}".rstrip("0").rstrip(".").replace(".", ",")


def baslik(ev: dict) -> str:
    return f"{ev['gosterim']} · {_sayi(ev['katalog_m2'])} m²"


def alt_satir(ev: dict) -> str:
    en, boy = ev["ozet"]["dis_olcu_cm"]
    veranda = float(ev.get("veranda_m2") or 0)
    return f"{round(en)} × {round(boy)} cm · " + (f"veranda {_sayi(veranda)} m²" if veranda else "verandasız")


def tam_ad(ev: dict) -> str:
    return f"{baslik(ev)} · {ev['oda_programi']}"


def ev_bul(kod) -> dict | None:
    return evler().get(str(kod or ""))


def gruplar(t: dict | None = None) -> list[tuple[dict, list[dict]]]:
    """[(grup, evleri)]; her ev tam bir gruptadır ve grup bir ekrana sığar."""
    t = t or _oku(FORMLAR / "album.json")
    tum, out, yer = evler(), [], {}
    for g in t["gruplar"]:
        icinde = [e for e in tum.values() if e["oda_programi"] in g["oda"]
                  and g.get("en_az_m2", 0) <= float(e["katalog_m2"]) < g.get("en_cok_m2", 10 ** 6) + 1]
        for e in icinde:
            if e["kod"] in yer:
                raise AlbumHatasi(f"{e['gosterim']} iki grupta: {yer[e['kod']]} ve {g['baslik']}")
            yer[e["kod"]] = g["baslik"]
        if not 1 <= len(icinde) <= LISTE_EN_COK * LISTE_EKRANDA:
            raise AlbumHatasi(f"{g['baslik']} grubunda {len(icinde)} ev; bir ekran en çok {LISTE_EN_COK * LISTE_EKRANDA} ev alır")
        out.append((g, icinde))
    disarida = [e["gosterim"] for k, e in tum.items() if k not in yer]
    if disarida:
        raise AlbumHatasi("hiçbir gruba girmeyen ev: " + ", ".join(disarida))
    return out


def _resim(kod: str, klasor: Path | None = None) -> str:
    yol = (klasor or RESIMLER) / f"{kod}.jpg"
    if not yol.is_file():
        raise AlbumHatasi(f"{kod} resmi yok; python -m araclar.album_resimleri koşun")
    veri = yol.read_bytes()
    if len(veri) > RESIM_EN_COK:
        raise AlbumHatasi(f"{kod} resmi {len(veri)} bayt; en çok {RESIM_EN_COK}")
    return base64.b64encode(veri).decode("ascii")


def _satir(kimlik: str, ust: str, alt: str, resim: str, aciklama: str, ekran: str, yuk: dict) -> dict:
    if len(ust) > BASLIK_EN_COK or len(alt) > ALT_SATIR_EN_COK:
        raise AlbumHatasi(f"satır yazısı uzun: {ust} / {alt}")
    return {"id": kimlik, "main-content": {"title": ust, "metadata": alt}, "start": {"image": resim, "alt-text": aciklama},
            "on-click-action": {"name": "navigate", "next": {"type": "screen", "name": ekran}, "payload": yuk}}


def _m2_araligi(ev: list[dict]) -> str:
    a, b = _sayi(ev[0]["katalog_m2"]), _sayi(ev[-1]["katalog_m2"])
    return f"{a} m²" if a == b else f"{a}–{b} m²"


def _liste(ad: str, satirlar: list[dict], etiket: str | None = None) -> dict:
    return {"type": "NavigationList", "name": ad, **({"label": etiket} if etiket else {}), "media-size": "large", "list-items": satirlar}


def _ekran(kimlik: str, baslik_: str, cocuklar: list[dict], **ek) -> dict:
    return {"id": kimlik, "title": baslik_, **ek, "layout": {"type": "SingleColumnLayout", "children": cocuklar}}


def _ev_yuku(ev: dict, resimli: bool) -> dict:
    return {"kod": ev["kod"], "ad": tam_ad(ev), "olcu": alt_satir(ev), **({"resim": _resim(ev["kod"])} if resimli else {})}


def tanim() -> dict:
    """Albümün Flow JSON'u; `formlar/album.json`, ev kayıtları ve resimlerden kurulur."""
    t = _oku(FORMLAR / "album.json")
    resimli, gr = bool(t["ev_resmi"]), gruplar(t)
    ekranlar = [_ekran("ALBUM", "Hazır evler", [_liste("gruplar", [
        _satir(g["ekran"].lower(), g["baslik"], f"{len(e)} ev · {_m2_araligi(e)}", _resim(g["ornek"], KARELER), f"{g['baslik']} evlerden birinin kat planı",
               g["ekran"], {}) for g, e in gr])])]
    for g, e in gr:
        if g["ornek"] not in {x["kod"] for x in e}:
            raise AlbumHatasi(f"{g['baslik']} grubunun örnek evi {g['ornek']} bu grupta değil")
        parca = [e[i:i + LISTE_EN_COK] for i in range(0, len(e), LISTE_EN_COK)]
        ekranlar.append(_ekran(g["ekran"], f"Evler · {g['baslik']}", [
            _liste(f"evler_{i + 1}", [_satir(x["kod"], baslik(x), alt_satir(x), _resim(x["kod"], KARELER), f"{x['gosterim']} kat planı", "EV", _ev_yuku(x, resimli))
                                      for x in p], _m2_araligi(p) if len(parca) > 1 else None) for i, p in enumerate(parca)]))
    ornek = _ev_yuku(gr[0][1][0], resimli)
    cocuk = [{"type": "TextHeading", "text": "${data.ad}"}, {"type": "TextBody", "text": "${data.olcu}"}]
    if resimli:
        cocuk.insert(0, {"type": "Image", "src": "${data.resim}", "scale-type": "contain", "height": 300, "alt-text": "Seçilen evin kat planı"})
    cocuk += [{"type": "TextCaption", "text": "Ön onay planını sohbete gönderirim. Değişikliklerinizi sonra yazabilirsiniz."},
              {"type": "Footer", "label": "Planını gönder", "on-click-action": {"name": "complete", "payload": {"kod": "${data.kod}"}}}]
    ekranlar.append(_ekran("EV", "Seçtiğiniz ev", cocuk, terminal=True, success=True,
                           data={k: {"type": "string", "__example__": v} for k, v in ornek.items()}))
    return {"version": t["version"], "screens": ekranlar}
