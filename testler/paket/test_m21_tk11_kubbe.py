"""BK-97 · D-181 · BK-109 · D-200 · M-21 · 63 m² tek evin (TK-11) montaj rehberinde kubbe: kilit testi (hedef örnek
`rehber_tk11_kubbe/hedef.json`).

Lokman, 29 Kasım 2026 09:47:59 UTC, `main`'den (`07be6e25`) üretilen rehber için: "kubbeyi onaylıyorum ama rehberde eksikler var kubbeyi
mühürle". Kubbe o rehberdeki hâliyle mühürlendi (M-21, D-181; 38 parça).

BK-109 (D-200). Lokman, 3 Aralık 2026 21:31:07 UTC: "kubbe saçak omegasına ezme eklensin tekde herşeyiyle 63 m² doğru yapalım mühürlensin". Mühür bu sözle açıldı. Sac parçaları sac malzeme dosyasındaki
kesitlerle ve Lokman'ın 2, 3, 4 ve 5 Aralık sözleriyle çizildi (`kurallar/rehber/sac_parcalari.json`). Lokman rehberin bütününü onayladı:
5 Aralık 2026 09:20:15 UTC "hepsini onaylıyorum mühürle". Kubbe bugünkü hâliyle mühürlüdür (M-21, `KARARLAR/muhurlu.json`): 38 parçanın adı, adımı, sırası,
yazısı ve ölçüsü (32 parça değişti, 6 parça aynı; kubbe saçak sacının yerine kubbeli kapama, iki yan pencere sabit cam, kaplamanın adı
yaprak shingle). Kubbenin altındaki 3 alt çerçeve, kubbe çatısının düz duvar kenarındaki 2 Z damlalık ve 2 mastik bu hedefte değildir
(adlarında kubbe geçmez): alt çerçeve bütün rehberin hedefinde (`rehber_tk11_63_onayli/`), Z damlalık ve mastik ayrıca çatı birleşimi
hedefinde (`rehber_tk11_birlesim/yerler.json`) durur. Önceki onay hedefte `onceki_onay` alanında durur. Değişen vakaların gerekçesi
`docs/is_emirleri/BK-109.md`'de.
Kubbenin kuralları ve onların sözleri `KARARLAR/D-164.md`, `KARARLAR/D-176.md` ve `KARARLAR/D-200.md`'de; parça parça testleri
`test_rehber_tk11_kubbe.py`'de.

- `test_hedef_onayli`: hedef örnek Lokman'ın sözüne, saatine ve kararına bağlı (D-28 madde 2).
- `test_kubbe_hedefle_ayni`: evin rehber girdisinden (`araclar/paket/girdi/TK11_r02_rehber.json`) kurulan rehber verisinde kubbenin
  parçaları hedeftekiyle aynı (D-28 madde 3): ad, adım, adımın içindeki sıra, sıralı oynatma, malzeme, yazı satırları birebir; çubuk,
  kaplama, ağ ve cam koordinatları 0,011 cm içinde (veri 0,01 cm'ye yuvarlanır).
- `test_kubbe_uretim_dosyasindan`: kubbenin karkası ve makasları onaylı üretim dosyasından (`araclar/uretim/veri/kubbe.json`); hedef o
  dosyanın izini taşır.

Rehberin öteki yerleri (odalar, ana çatı, veranda, adımların sayısı ve bakış açısı) bu mühürde değil: adım hedefte numarayla değil
başlığıyla yazılır, sıra kubbenin kendi parçaları arasındaki sıradır. Kubbenin yükleme listesi ve teklifi de bu mühürde değil.

Bilerek yapılan fark yalnız Lokman'ın onayıyla, mühür açılıp yeni kararla yeniden dondurulur (D-02): testi geçirmek için hedef
değiştirilmez. Yeniden dondurma: `python testler/paket/test_m21_tk11_kubbe.py --dondur --karar D-NN` (karar dosyası depoda olmalı).
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

HEDEF = Path(__file__).with_name("rehber_tk11_kubbe") / "hedef.json"
DIREK = "Özel açılı köşe direği + kapaması"                       # kubbenin adında "kubbe" geçmeyen tek parçası
PAY = 0.011                                                      # cm: rehber verisi 0,01 cm'ye yuvarlanır
SAYILAR = ("cubuk", "kap", "mesh", "cam", "bina_penceresi")      # koordinat taşıyan alanlar; `bina_penceresi`: kubbe ön penceresinin yeri ve ölçüsü (BK-149, D-256)


def kubbe_parcalari(d: dict) -> list[dict]:
    """Rehber verisinin ek parçalarından kubbeninkiler, verideki sırayla."""
    return [e for e in d["ek"] if re.search("kubbe", e["ad"], re.I) or e["ad"] == DIREK]


def kubbe_izi(d: dict) -> list[dict]:
    """Kubbenin parçaları hedef örneğin biçiminde. Adım başlığıyla (oda adımında odanın adıyla), sıra kubbenin o adımdaki parçaları
    arasındaki sırayla yazılır: rehberin öteki yerleri değişince (adım eklenir, odaya pano girer) kubbenin izi değişmez."""
    ks = kubbe_parcalari(d)
    oda = {r["id"]: r["ad"] for r in d["rooms"]}
    baslik = lambda i: d["adimlar"][i].get("t") or oda[d["adimlar"][i]["oda"]]                 # noqa: E731
    out = []
    for e in ks:
        ayni = sorted({x["sira"] for x in ks if x["adim"] == e["adim"]})
        p = {"ad": e["ad"], "adim": baslik(e["adim"]), "sira": ayni.index(e["sira"]), "sirali": e.get("sirali", False), "mat": e["mat"],
             "satir": e["satir"]}
        p.update({k: e[k] for k in SAYILAR if k in e})
        out.append(p)
    return out


def _yakin(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_yakin(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_yakin(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return a == b
    return abs(a - b) <= PAY


def _kur(tmp: Path) -> dict:
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import veri
    h = json.loads(HEDEF.read_text(encoding="utf-8")) if HEDEF.exists() else {"girdi": {"is_emri": "araclar/paket/girdi/TK11_r02_rehber.json",
                                                                                        "tavan": "ters", "kod": "TK-11"}}
    g = h["girdi"]
    ie = json.loads((KOK / g["is_emri"]).read_text(encoding="utf-8"))
    satirlar = uret.listeler(copy.deepcopy(ie), [g["tavan"]])[g["tavan"]]["satirlar"]
    uret.kart_modeli(copy.deepcopy(ie), tmp, g["kod"])
    try:
        return veri.kur(copy.deepcopy(ie), tmp / "kart", g["kod"], copy.deepcopy(satirlar), g["kod"])
    finally:
        G.lento_ayarla({})                                       # lento modül durumudur (BK-23): öteki testlere sızmaz


def _yaz(h: dict) -> None:
    """Hedef örneği yazar: başlık girintili, her parça tek satırda (fark parça parça okunur)."""
    bas = json.dumps({k: v for k, v in h.items() if k != "parcalar"}, ensure_ascii=False, indent=1)
    satirlar = ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in h["parcalar"])
    HEDEF.write_text(bas[:-2] + ',\n "parcalar": [\n' + satirlar + "\n ]\n}\n", encoding="utf-8")
    assert json.loads(HEDEF.read_text(encoding="utf-8")) == h


@pytest.fixture(scope="module")
def H():
    return json.loads(HEDEF.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def d(tmp_path_factory):
    return _kur(tmp_path_factory.mktemp("m21_kubbe"))


def test_hedef_onayli(H):
    assert H["sema"] == "portman.rehber_kubbe_hedef/1" and H["muhur"] == "M-21" and H["karar"] == "D-256"   # BK-149: Lokman, 19 Aralık 2026 06:28:25 UTC "süper onaylıyorum" (kubbe ön penceresi binanın pencere kodundan; `yeniden_alinis`); önce D-213. BK-118: Lokman, 6 Aralık 2026 19:53:26 UTC, karttan "Evet, doğru; dondur" (kubbede bitüm izolasyon; önce D-212, D-200)
    assert (KOK / "KARARLAR" / "D-213.md").is_file() and (KOK / "KARARLAR" / "D-212.md").is_file() and (KOK / "KARARLAR" / "D-200.md").is_file() and (KOK / "KARARLAR" / "D-181.md").is_file()
    assert H["onay"] == {"zaman": "2026-12-05T09:20:15Z", "soz": "hepsini onaylıyorum mühürle",
                         "mesaj": "cmsg_01UAFvcnfVuTR1wfFux5fQPPUUS8jwjZnaw5FvDuZ1Evpq"}
    assert H["acilis"] == {"zaman": "2026-12-03T21:31:07Z", "mesaj": "cmsg_01UAFvcnfVuTR1wfFux5fQPPLUQzB4oAKyqTQbBFV629ca",
                           "soz": "kubbe saçak omegasına ezme eklensin tekde herşeyiyle 63 m² doğru yapalım mühürlensin"}
    o = H["onceki_onay"]                                           # 29 Kasım onayı kayıtta durur (D-181, 38 parça)
    assert (o["zaman"], o["soz"], o["karar"], o["parca"]) == ("2026-11-29T09:47:59Z", "kubbeyi onaylıyorum ama rehberde eksikler var kubbeyi mühürle",
                                                              "D-181", 38)
    assert o["mesaj"] == "cmsg_01UAFvcnfVuTR1wfFux5fQPPNoyaHyjZuPByt4EewJKYLn"
    assert json.loads((KOK / H["girdi"]["is_emri"]).read_text(encoding="utf-8"))["rehber"]["kubbe"] == "karkasli_pano"
    assert H["parca"] == len(H["parcalar"]) == 38
    y = H["yeniden_alinis"]                                        # D-256: 38 parçadan yalnız kubbe ön penceresi değişti
    assert (y["karar"], y["zaman"], y["soz"], y["mesaj"]) == ("D-256", "2026-12-19T06:28:25Z", "süper onaylıyorum", "cmsg_01UAFvcnfVuTR1wfFux5fQPPXny1hZR7jj5oG1kc9wMdYB")
    assert "aynı koddan üretilsin" in y["istek"] and (KOK / "KARARLAR" / "D-256.md").is_file()
    pen = [p for p in H["parcalar"] if p["ad"] == "PVC pencere 105/170 (kubbe)"]
    assert len(pen) == 1 and "mesh" not in pen[0] and pen[0]["bina_penceresi"]["aciklik"]["size"] == "105/170"


def test_kubbe_hedefle_ayni(H, d):
    """Parça parça kıyas: ilk farkta parçanın adı ve farkın alanı yazılır."""
    iz = kubbe_izi(d)
    assert [p["ad"] for p in iz] == [p["ad"] for p in H["parcalar"]]
    for p, h in zip(iz, H["parcalar"]):
        assert p.keys() == h.keys(), p["ad"]
        for k in p:
            assert _yakin(p[k], h[k]), f"{p['ad']} · {k}"


def test_kubbe_uretim_dosyasindan(H):
    u = KOK / H["girdi"]["uretim"]["yol"]
    assert hashlib.sha256(u.read_bytes()).hexdigest() == H["girdi"]["uretim"]["sha256"]
    from araclar.paket.rehber import ek
    assert ek.URETIM == u


if __name__ == "__main__":                                       # yeniden dondurma: yalnız Lokman'ın onayı ve kararla (D-02)
    import argparse
    import tempfile
    ap = argparse.ArgumentParser(description="Kubbenin hedef örneğini yeniden dondurur (D-02: Lokman'ın onayı ve karar dosyası gerekir)")
    ap.add_argument("--dondur", action="store_true", required=True)
    ap.add_argument("--karar", required=True, help="KARARLAR/ altında var olan karar (D-NN)")
    a = ap.parse_args()
    if not (KOK / "KARARLAR" / f"{a.karar}.md").is_file():
        sys.exit(f"KARARLAR/{a.karar}.md yok: hedef örnek yalnız var olan bir kararla dondurulur (D-02)")
    eski = json.loads(HEDEF.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as t:
        iz = kubbe_izi(_kur(Path(t)))
    u = KOK / eski["girdi"]["uretim"]["yol"]
    eski["girdi"]["uretim"]["sha256"] = hashlib.sha256(u.read_bytes()).hexdigest()
    eski.update({"karar": a.karar, "parca": len(iz), "parcalar": iz})
    _yaz(eski)
    print(HEDEF, len(iz), "parça")
