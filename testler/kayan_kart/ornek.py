"""İE-51 (D-279) · kayan resim kartlarının örneği (D-28 hedef örneği): "85 m² 2+1 prefabrik" (öncelik "fark etmez") → plan kartları
(PA-06, PA-05, PA-04) → PA-06 → r01 → Onayla → çatı kartları (evin çatısı, PA-06-K, PA-06-C) → PA-06-K → r02.

Konuşma `testler/cati_secimi/ornek_prefabrik.py` ile aynıdır (M-08'in akışı); tek fark `kayan_kart` ayarının açık olmasıdır. Main'deki
kodla üretir: setler `worker.secenek_satirlari` ve `worker.isle` ile, Meta yükü `meta_api.etkilesim_yuku` ile, düğme cevabı
`meta_api.cevap_kimligi` ve `etkilesim.coz` ile. LLM, WhatsApp ve ağ yok; kart resimleri `<çıktı>/kanal/yayin/kart`a yazılır.

    python -m testler.kayan_kart.ornek <çıktı klasörü> [--ciz]

Çıktı: `ozet.json` (iki setin Meta yükü, kart resimlerinin içerik izleri, seçimin sonucu) ve kart resimleri.
`--ciz` r01 ve r02'yi gerçek Motor'la çizer (yavaş; kıyasa girmez). Kıyas `testler/kayan_kart/test_kayan_kart_hedef.py`.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
for p in (KOK, KOK / "kanal"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from testler.cati_secimi.ornek_prefabrik import (AYAR, BAYI, KABUL, KIMLIK, MESAJ, NUMARA, ONCELIK, TALEP, _gelen, _iz)  # noqa: E402

TABAN = "https://portman.ornek.invalid/kart"
AYAR_KART = {**AYAR, "kayan_kart": {"acik": True, "taban_url": TABAN}}


def _set_ozeti(satir: dict, st: dict, yayin: Path) -> dict:
    """Meta'ya giden yük (adres ve set kimliği yer tutucuyla) ve kart resimlerinin içerik izi."""
    import meta_api as M
    assert satir["body"] == satir["interactive"]["body"]["text"] and not satir.get("file"), satir
    yuk = M.etkilesim_yuku(satir, None)
    izler = []
    for k in yuk["action"]["cards"]:
        g = k["header"]["image"]; ad = g["link"].rsplit("/", 1)[1]
        izler.append(_iz(yayin / ad)); g["link"] = "{kart}"
        q = k["action"]["buttons"][0]["quick_reply"]; q["id"] = q["id"].replace(st["id"], "{set}")
    return {"tur": st["tur"], "adaylar": [a["kod"] for a in st["adaylar"]], "yuk": yuk, "resim_izleri": izler}


def _kart_cevabi(mid: str, satir: dict, sira: int) -> dict:
    """Bayi kartın düğmesine bastı: Meta'nın düğme cevabı kanalın okuyucusundan geçer (metin ve kimlik)."""
    import meta_api as M
    q = satir["interactive"]["action"]["cards"][sira]["action"]["buttons"][0]["quick_reply"]
    m = {"type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": q["id"], "title": q["title"]}}}
    kimlik, tur = M.cevap_kimligi(m)
    assert (kimlik, tur) == (q["id"], "button_reply")
    return _gelen(mid, M.gelen_metin(m), kimlik)


def uret(cikti: Path, ciz: bool = False) -> dict:
    import worker as W
    from beyin import karar as K
    from beyin.katalog import Katalog
    from beyin.konusma import Konusma
    from beyin.sema import Talep
    from kanal import etkilesim as ET
    cikti = Path(cikti); cikti.mkdir(parents=True, exist_ok=True)
    hazirlik, yayin = cikti / "projeler", cikti / "kanal" / "yayin" / "kart"
    yayin.mkdir(parents=True, exist_ok=True)
    kat, k = Katalog(kabul_edilmis=set(KABUL)), Konusma(NUMARA, kok=cikti / "durum")
    onceki, W.KANAL = W.KANAL, cikti / "kanal"
    try:
        def sec(g: dict) -> dict:
            """Kart düğmesi → iş: `--ciz` ile çizimli (`worker.isle`), yoksa çözüm ve karar."""
            k.son_mesaj_id = g["id"]
            if ciz:
                s = W.isle(g, AYAR_KART, k=k, proje_koku=hazirlik, katalog=kat)
                assert s["sonuc"]["eylem"] == "is_emri", s["sonuc"]
            else:
                etk = ET.coz(g, k.d, lambda _: satirlar[-1])
                assert etk.get("gecerli"), etk
                r = K.karar_ver(Talep.model_validate(etk["talep"]), k, BAYI, kat, etk["metin"])
                assert r.eylem == "is_emri", r
            ie = k.d["son_is_emri"]
            return {"metin": g["text"], "kaynak": ie["talep"]["kaynak"], "revizyon": ie["revizyon"], "cati": ie["cati"]}
        satirlar: list[dict] = []
        # 1) talep → öncelik → plan kartları
        k.son_mesaj_id = KIMLIK[0]
        K.karar_ver(Talep.model_validate(TALEP), k, BAYI, kat, MESAJ)
        k.son_mesaj_id = KIMLIK[1]
        r = K.karar_ver(Talep.model_validate({"niyet": "yeni_talep", "guven": "yuksek", "ozet": ONCELIK}), k, BAYI, kat, ONCELIK)
        [s1] = W.secenek_satirlari(_gelen(KIMLIK[1], ONCELIK), r, kat, r.mesaj, hazirlik, AYAR_KART)
        satirlar.append(s1)
        ozet = {"talep": MESAJ, "oncelik": ONCELIK, "plan_kartlari": _set_ozeti(s1, k.d["secenek_seti"], yayin)}
        ozet["plan_secimi"] = sec({**_kart_cevabi(KIMLIK[2], s1, 0), "context_id": "wamid.KART1"})
        # 2) Onayla → çatı kartları
        no = k.d["son_is_emri"]["is_emri_no"]
        s = W.isle(_gelen(KIMLIK[3], "Onayla", f"o:{no}:1"), AYAR_KART, k=k, proje_koku=hazirlik, katalog=kat)
        [s2] = [x for x in s["satirlar"] if x.get("kind") == "interactive"]
        satirlar.append(s2)
        ozet["cati_kartlari"] = _set_ozeti(s2, k.d["secenek_seti"], yayin)
        # 3) kırma çatı → r02
        ozet["cati_secimi"] = sec({**_kart_cevabi(KIMLIK[4], s2, 1), "context_id": "wamid.KART2"})
    finally:
        W.KANAL = onceki
    (cikti / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {**ozet, "_satirlar": satirlar, "_yayin": yayin}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    o = uret(Path(sys.argv[1]), ciz="--ciz" in sys.argv[2:])
    print(json.dumps({a: b for a, b in o.items() if not a.startswith("_")}, ensure_ascii=False, indent=1))
    print("kart resimleri:", o["_yayin"])
