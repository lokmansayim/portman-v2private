"""BK-164 (D-274): 63 m² rehberinde yükleme listesindeki 5. ve 6. dere inişi.

Lokman, 23 Aralık 2026 (UTC): 21:35:12 "Listemizdeki gibi olsun" (rehber 4, liste 6 iniş yazıyordu); 21:50:26 "H tan aşağı insin ortay en
yakın pencereye denk gelmeyen H'tan aşağıya insin"; 21:50:59 "6. inişte 1 ve 2 nin tam ortasındaki en yakın H'tan aşağıya insin"; 22:00:03,
kart: "Hayır, toplam 6 iniş".

Geometrinin hakemi onaylı rehber izidir (`rehber_tk11_63_onayli/iz.json`, README › Yeniden alınışlar 14; `test_rehber_tk11_onayli.py`). Bu
dosya anahtarı, izdeki iniş sayısını ve yer kuralını (`ek_inis.ekle`) tarayıcısız denetler.
"""
import json
import re
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import ek_inis, veri  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
HEDEF = KOK / "testler" / "paket" / "rehber_tk11_63_onayli" / "iz.json"
KURAL = KOK / "kurallar" / "rehber" / "sac_parcalari.json"


class Desteklenmiyor(Exception):
    pass


def _r(x: float) -> float:
    return round(x, 2)


def _ev() -> dict:
    """Küçük ev: ön dere 0–800 cm; sağda köşe kırmasının deresi 250–800 cm (arka ucu arka dereyle birleşik); evin köşe direği 215–225 cm'de.
    Ön duvarın yüzü 30'da, sağ duvarın yüzü 770'te. H profilleri 155, 280, 405, 530'da; 405–530 panosunda pencere var."""
    def pano(x0, x1, **ek):
        return {"o": "h", "duvar": "dis", "rect": [x0, 30, x1, 40], **ek}
    return {
        "inisler": [{"hat": "ön", "s": s, "yuz": 30, "duvar": "ön duvar", "dis": 0} for s in (33, 767)]
                   + [{"hat": "arka", "s": 33, "yuz": 770, "duvar": "arka duvar", "dis": 0}, {"hat": "veranda çatısı", "s": 697, "yuz": 770, "duvar": "kolon", "dis": 0}],
        "dere_hat": [{"ad": "ön", "yon": "x", "out": -1, "kenar": 0, "a0": 0, "a1": 800},
                     {"ad": "arka", "yon": "x", "out": 1, "kenar": 800, "a0": 0, "a1": 800, "gonye": ["a1"]},
                     {"ad": "veranda çatısı", "yon": "y", "out": 1, "kenar": 800, "a0": 250, "a1": 800, "gonye": ["a1"]}],
        "mahal_hatlari": ["veranda çatısı"],
        "hs": [{"o": "h", "xy": [x, 35], "t": 10} for x in (155, 280, 405, 530)] + [{"o": "v", "xy": [390, 35], "t": 10}],
        "panels": [pano(30, 155, ops=[{"tip": "pencere"}]), pano(155, 280), pano(280, 405), pano(405, 530, op={"tip": "pencere"}), pano(530, 770)],
        "posts": [{"rect": [760, 215, 770, 225]}, {"rect": [760, 690, 770, 700]}, {"rect": [400, 215, 410, 225]}, {"rect": [760, 225, 770, 235], "ic": True}],
    }


def _ekle(e: dict) -> list[dict]:
    return ek_inis.ekle(e["inisler"], e["dere_hat"], e["mahal_hatlari"], e["hs"], e["panels"], e["posts"], Desteklenmiyor, _r)


def test_anahtar_yalniz_63m2_girdisinde():
    """`rehber.ek_inis` anahtarının tek değeri vardır ve yalnız 63 m² rehber girdisinde yazılıdır (öteki evler ayrı işle)."""
    assert veri.REHBER_ANAHTARLARI["ek_inis"] == ("mahal_ucu_ve_on_orta",)
    yazan = sorted(p.name for p in (KOK / "araclar" / "paket" / "girdi").glob("*.json") if '"ek_inis"' in p.read_text(encoding="utf-8"))
    assert yazan == ["TK11_r02_rehber.json"]
    assert json.loads(IE.read_text(encoding="utf-8"))["rehber"]["ek_inis"] == "mahal_ucu_ve_on_orta"


def test_kural_satiri():
    """Kural kural dosyasında bir satırdır (D-183 madde 6): Lokman'ın sözleri ve saatleri, durumu, kodun yeri."""
    k = json.loads(KURAL.read_text(encoding="utf-8"))["parcalar"]["ek_inis"]
    assert k["durum"] == "lokman" and (KOK / k["kod"]).is_file()
    for soz in ("21:35:12", "Listemizdeki gibi olsun", "21:50:26", "ortay en yakın pencereye denk gelmeyen H'tan aşağıya insin", "21:50:59",
                "6. inişte 1 ve 2 nin tam ortasındaki en yakın H'tan aşağıya insin", "22:00:03", "Hayır, toplam 6 iniş"):
        assert soz in k["kaynak"], soz


def test_hedefte_6_inis_listeyle_ayni():
    """Onaylı izde 6 iniş vardır; dere adımının liste satırındaki "Metal dere inişi aparatı" adedi de 6'dır. Her iniş ayrı yerdedir."""
    a = json.loads(HEDEF.read_text(encoding="utf-8"))
    inis = [p for p in a["parts"] if p["kod"] == "DR-02"]
    assert len(inis) == len({p["geo"] for p in inis}) == 6
    adim = next(x for x in a["adimlar"] if x["t"] == "Dere ve inişler")
    satir = re.search(r"Metal dere inişi aparatı.*?class=\"v\">(\d+) adet", adim["satirlar"])
    assert int(satir.group(1)) == 6
    assert "5 iniş saçak hatlarının uçlarında, 1 iniş ön derenin ortasında" in adim["p"]
    assert "pencereye denk gelmeyen en yakın H profilinin önünde" in adim["p"]


def test_yer_kurali():
    """5. iniş derenin açık ucundaki dış köşe direğinin hizasında; 6. iniş ön derenin ortasına (400) en yakın, yanında pencere olmayan H'de.
    405'teki H daha yakındır ama yanındaki panoda pencere vardır; 280'deki seçilir. Verilen dört iniş aynen kalır."""
    e = _ev()
    c = _ekle(e)
    assert c[:4] == e["inisler"] and len(c) == 6
    assert (c[4]["hat"], c[4]["s"], c[4]["yuz"], c[4]["kose"]) == ("veranda çatısı", 222, 770, True)
    assert "deresinin ön ucu" in c[4]["duvar"]
    assert (c[5]["hat"], c[5]["s"], c[5]["agiz"], c[5]["yuz"], c[5]["kose"]) == ("ön", 280, 280, 30, False)


def _esit(e):                 # pencere kalkar, 405'teki H silinir: 280 ve 520 ortaya eşit uzaklıkta
    e["panels"] = [{k: v for k, v in p.items() if k not in ("op", "ops")} for p in e["panels"]]
    e["hs"] = [{"o": "h", "xy": [x, 35], "t": 10} for x in (155, 280, 520)]


def _h_yok(e):
    e["hs"] = [h for h in e["hs"] if h["xy"][0] in (155, 405)]


def _direk_yok(e):
    e["posts"] = e["posts"][1:]


def _iki_mahal(e):
    e["mahal_hatlari"] = ["veranda çatısı", "arka"]


def _acik_uc_yok(e):
    e["dere_hat"][2]["gonye"] = ["a0", "a1"]


def _on_inis_tek(e):
    e["inisler"] = e["inisler"][1:]


@pytest.mark.parametrize("boz, yazi", [(_esit, "eşit uzaklıkta"), (_h_yok, "H profili yok"), (_direk_yok, "0 köşe direği"), (_iki_mahal, "bir köşe kırması deresi"),
                                       (_acik_uc_yok, "açık ucu 0"), (_on_inis_tek, "iki ucunda birer iniş")])
def test_yer_bulunamazsa_durur(boz, yazi):
    """Yer tek değilse ya da bulunamazsa rehber açık hatayla durur; sessizce yer seçilmez (K21)."""
    e = _ev()
    boz(e)
    with pytest.raises(Desteklenmiyor, match=yazi):
        _ekle(e)
