"""BK-92 (D-169), D-297 · "Portman Kullanım Kılavuzu" (araclar/kilavuz): kılavuzdaki Portman mesajları main'deki akış kodunun bugünkü
cevaplarıyla aynı (hedef örnek testler/kilavuz/hedef.json, D-28 madde 3); sayfa kurulur ve Portman'ın /rehber/ yayın denetiminden geçer
(kanal/rehber_yayin.py); kılavuz imi montaj rehberinin denetimini gevşetmez. LLM, WhatsApp, Postgres ve canlı yok.

Bir Portman mesajı bilerek değiştiyse: kılavuzun o adımı yeniden okunur, hedef Lokman'ın onayıyla yeniden yazılır (D-02); test gevşetilmez.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
for _y in (KOK, KOK / "kanal"):
    if str(_y) not in sys.path:
        sys.path.insert(0, str(_y))

import rehber_yayin as RY  # noqa: E402
from araclar.kilavuz import senaryo as S, uret as U  # noqa: E402

HEDEF = KOK / "testler" / "kilavuz" / "hedef.json"


@pytest.fixture(scope="module")
def sayfa():
    return U.sayfa()


def _gomulu(s: str, ad: str) -> dict:
    return json.loads(re.search(rf"const {ad}=(\{{.*?\}});\n", s).group(1))


def test_portman_mesajlari_hedefle_ayni(sayfa):
    hedef = json.loads(HEDEF.read_text(encoding="utf-8"))["mesajlar"]
    simdi = U.hedef_ozeti(sayfa[1])
    farkli = sorted(a for a in set(hedef) | set(simdi) if hedef.get(a) != simdi.get(a))
    assert not farkli, "kılavuzdaki Portman mesajı değişti (kılavuzun adımına bakın, hedef Lokman'ın onayıyla): " + ", ".join(
        f"{a}: {simdi.get(a)!r} ≠ hedef {hedef.get(a)!r}" for a in farkli)[:3000]


def test_mesajlar_onayli_taslakla_ayni():
    """Koddan çıkan mesajlar Lokman'ın onayladığı taslağın aynısıdır; ayrılan her yer `farklar`da nedeniyle yazar."""
    h = json.loads(HEDEF.read_text(encoding="utf-8"))
    farkli = {f"{a}.{x}" for a, t in h["taslak"].items() for x, v in t.items() if h["mesajlar"][a].get(x) != v}
    assert farkli == set(h["farklar"])


def test_sayfa_yayin_denetiminden_gecer(sayfa):
    s = sayfa[0]
    sorun, bilgi = RY.denetle(s.encode("utf-8"))
    assert sorun == [] and bilgi["baslik"] == "Portman Kullanım Kılavuzu"
    assert "__VERI__" not in s and "__GORSELLER__" not in s
    veri, gorsel = _gomulu(s, "VERI"), _gomulu(s, "IMG")
    assert [(b["tab"], len(b["adimlar"])) for b in veri["bolumler"]] == [("1 · Talep formuyla", 10), ("2 · Çizimle", 4), ("3 · Hazır evden", 4), ("4 · Değiştirmek", 5)]
    ogeler = [o for b in veri["bolumler"] for a in b["adimlar"] for o in a["ogeler"]]
    kullanilan = {o["img"] for o in ogeler if "img" in o} | {k[0] for o in ogeler if o["tur"] == "kart" for k in o["liste"]} \
        | {x[0] for o in ogeler if o["tur"] == "form" for f in o["alanlar"] for x in f.get("secenek", [])}
    assert kullanilan == set(gorsel) and all(v.startswith("data:image/jpeg;base64,") for v in gorsel.values())


def test_her_portman_mesaji_hazir_soruyla_ve_adimla(sayfa):
    """Onaylı akış (Lokman, 2 Ocak 2027 08:14:04 UTC): adımın ana mesajı "Adım n / 6 · …" başlığıyla gelir; bayi hiçbir yerde cümle kurmaz:
    form, kart, düğme, liste ve tek bir serbest istek."""
    veri = _gomulu(sayfa[0], "VERI")
    for b in veri["bolumler"]:
        for a in b["adimlar"]:
            for o in a["ogeler"]:
                if o["tur"] == "in" and (m := re.match(r"Adım (\d) / 6 · ", o.get("bas") or "")):
                    assert int(m[1]) in (a["yol"], a["yol"] - 1, a["yol"] + 1), (a["baslik"], o["bas"])
    yazilan = [o["metin"] for b in veri["bolumler"] for a in b["adimlar"] for o in a["ogeler"] if o["tur"] == "out" and o.get("metin")]
    assert [x for x in yazilan if len(x.split()) > 4 and not x.startswith("✓")] == ["şu girişi biraz ferahlatsak mı"]


def test_kilavuzda_ic_not_yok(sayfa):
    """Bayiye giden sayfada iç not (pano, "için not", "yeni sürümle") ve bayi numarası yok."""
    metin = json.dumps(json.loads(U.METIN.read_text(encoding="utf-8"))["bolumler"], ensure_ascii=False).lower()
    for y in ("pano 2", "için not", "yeni sürümle", "lokman bey için", "taslak"):
        assert y not in metin, y
    assert S.BAYI["numara"] not in sayfa[0]


def test_kodun_sunmadigi_adim_durur(sayfa):
    """Kılavuz kodun bugün vermediği bir mesajı, düğmeyi, satırı ya da form seçeneğini gösteremez."""
    m, metin = sayfa[1], json.loads(U.METIN.read_text(encoding="utf-8"))
    U.ogeleri_coz(metin, m)

    def bozuk(degis) -> None:
        v = copy.deepcopy(metin)
        degis([o for b in v["bolumler"] for a in b["adimlar"] for o in a["ogeler"]])
        with pytest.raises(S.KilavuzHatasi):
            U.ogeleri_coz(v, m)
    bozuk(lambda o: next(x for x in o if x["tur"] == "in").update(kaynak="yok"))
    bozuk(lambda o: next(x for x in o if x["tur"] == "seckart").update(sira=7))
    bozuk(lambda o: next(x for x in o if x.get("metin") == "Onayla").update(metin="Tamam"))
    bozuk(lambda o: next(x for x in o if x["tur"] == "liste").update(sec="Kapı ölçüsü"))
    bozuk(lambda o: next(x for x in o if x["tur"] == "form")["alanlar"][1].update(deger="7+1"))


def test_kilavuz_imi_denetimi_gevsetmez(sayfa):
    s = sayfa[0]
    assert "başlık" in " ".join(RY.denetle(s.replace(RY.KILAVUZ_BASLIGI, "<title>X</title>").encode())[0])
    dis = s.replace("</body>", '<img src="https://ornek.com/x.png"></body>')
    assert any("izinsiz dış adres" in x for x in RY.denetle(dis.encode())[0])
    tel = s.replace("</body>", "<p>0532 123 45 67</p></body>")
    assert any("telefon" in x for x in RY.denetle(tel.encode())[0])
    # İmsiz sayfa montaj rehberi gibi denetlenir: kılavuzun başlığı rehber imlerini karşılamaz.
    imsiz = RY.denetle(s.replace(RY.KILAVUZ_IMI, "").encode())[0]
    assert any("Montaj Rehberi" in x for x in imsiz) and any("rehber imi yok" in x for x in imsiz)
