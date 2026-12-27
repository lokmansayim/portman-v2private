"""İE-50 · canlı deneme sohbetlerinin gerileme kaydı (26–27 Aralık 2026, WhatsApp Web).

`ie50_sohbet/kayit.json`: canlıda yanlış ya da yarım cevap alan sözler, bayinin yazdığı gibi, elle kurulmuş okumalarla (`llm`) ve düzeltmeden
sonraki cevaplarla. Lokman'ın onayladığı hedef örnek DEĞİLDİR (D-28); metinler onayına ayrıca sunulur. Kayıt, düzeltilen bir sözün başka
bir işte geri bozulmasını yakalar. Cevap bilerek değişirse: `python testler/test_ie50_sohbet_kaydi.py --yaz` ve fark incelemede gösterilir.
LLM, Postgres ve çizim yok.
"""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
for yol in (KOK, KOK / "kanal", Path(__file__).resolve().parent):
    sys.path.insert(0, str(yol))
from beyin.katalog import Katalog  # noqa: E402
import standart_adimi as SA  # noqa: E402
from test_celik_revizyon_karar import Sohbet  # noqa: E402

DOSYA = Path(__file__).resolve().parent / "ie50_sohbet" / "kayit.json"
KAYIT = json.loads(DOSYA.read_text(encoding="utf-8"))
KABUL = {str(k).upper() for k in Katalog().adaylar}
CIZIM = "Çiziminizin fotoğrafını ya da PDF'ini buraya gönderin. Okuyup ön onay planını hazırlarım."
NO = re.compile(r"PM-B01-\d{8}-\d+")


def sohbet(kok: Path, germe: bool = False) -> Sohbet:
    """Standart adımı açık kanalın konuşması (`kanal/worker.py`): öncelik sorulmaz, işlenmeyen istek not edilir."""
    s = Sohbet(kok, kabul=KABUL)
    s.k.oncelik_sorulmaz = s.k.istek_notu = True
    s.k.standart_yazi, s.k.cizim_yazi, s.k.banka_germe, s.k.sessiz = SA.standart_yazisi(), CIZIM, germe, 0
    return s


def cikti(s: Sohbet, kr) -> dict:
    st = kr.secenek_seti or {}
    c = {"eylem": kr.eylem, "soru": kr.soru_alani, "rev": kr.revizyon, "mesaj": NO.sub("<NO>", kr.mesaj or ""), "dugmeler": [b["baslik"] for b in kr.butonlar or []],
         "evler": [a["kod"] for a in st.get("adaylar") or []], "not": [x["metin"] for x in s.k.d.get("yapilamayan") or []], "haber": bool(getattr(s.k, "patrona_soru", None))}
    return {a: v for a, v in c.items() if v or a == "mesaj"}


def surdur(kok: Path, satir: dict) -> list[dict]:
    s, sonuc = sohbet(kok, satir["banka_germe"]), []
    for a in satir["adimlar"]:
        s.k.patrona_soru = None
        sonuc.append(cikti(s, s.yaz(a["yaz"], **json.loads(json.dumps(a["llm"])))))
    return sonuc


@pytest.mark.parametrize("satir", KAYIT, ids=[f"{i:03d}-{x['adimlar'][-1]['yaz'][:40]}" for i, x in enumerate(KAYIT)])
def test_sohbet_kaydi(tmp_path, satir):
    for a, c in zip(satir["adimlar"], surdur(tmp_path, satir)):
        assert c == a["beklenen"], a["yaz"]


def test_hicbir_cevap_canlidaki_bos_cumle_degil():
    """Canlıda en sık görülen iki kusur: her soruya aynı fiyat cümlesi ve "otomatik yapılamıyor". Çatı seçeneklerini sayan cevap ayrıdır."""
    for satir in KAYIT:
        for a in satir["adimlar"]:
            m = a["beklenen"]["mesaj"]
            assert "Patron modu" not in m and "bu talep şu an otomatik" not in m.lower(), (a["yaz"], m)


if __name__ == "__main__" and "--yaz" in sys.argv:
    import tempfile
    for x in KAYIT:
        for a, c in zip(x["adimlar"], surdur(Path(tempfile.mkdtemp()), x)):
            a["beklenen"] = c
    DOSYA.write_text("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in KAYIT) + "\n]\n", encoding="utf-8")
