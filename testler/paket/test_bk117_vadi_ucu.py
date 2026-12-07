"""BK-117, D-212: vadinin dereye döküldüğü uç (kural tablosu `vadi_ucu`).

Hakem: Lokman'ın 6 Aralık 2026 sözleri (D-212 tablosu, madde 7, 8 ve "Vadi ucu") ve onayladığı resimler (08j: 08:37:00 UTC "onaylıyorum
bir sorun gözükmüyor"). Kapsam: şimdilik yalnız `rehber.surum: "D-212"` yazan ev (63 m²; Lokman 11:51:57 UTC). Ölçü: vadinin bir dereye vardığı her uçta dere vadi ucundan
en az 10 cm öteye uzar (eşik 0,5 cm); ucu iç köşede dik bir dereyle buluşan dere uzamaz (D-208 gönyesi). Rehberli evlerin hepsinde koşar
(D-183 madde 4). Çizimin kuralı uyguladığı yerler metin olarak denetlenir; parçaların son hâlini onaylı izler tutar.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hakem_sacak_dere as H  # noqa: E402

UZAMA = 10.0
ESIK = 0.5
EVLER = H.evler()
# Lokman'a 6 Aralık 2026'da resimle gösterilen evler: ev → vadi ucunda 10 cm uzayan dere hatları
UZAYAN = {
    "TK-11": {"veranda çatısı"},
}


def _vadi_uclari(d: dict) -> list[list[float]]:
    return [p for y in (d.get("yuz") or {}).values() for p in (y.get("dere") or [])]


def _ic_kosede(h: dict, u: str, hatlar: list[dict]) -> bool:
    return any(k is not h and k["yon"] != h["yon"] and abs(h[u] - k["kenar"]) < 0.5
               and min(abs(k["a0"] - h["kenar"]), abs(k["a1"] - h["kenar"])) < 0.5 for k in hatlar)


@pytest.mark.parametrize("ev", EVLER, ids=lambda e: e.get("kod") or e["ad"])
def test_vadi_ucunda_dere_10_cm_uzar(ev):
    if ev.get("veri"):
        pytest.skip("verisi kayıtlı ev (62 m²): dere hattı koddan kurulmaz; bu evde kural ölçülmez (bilinmiyor)")
    d, _ = H.veri(ev)
    if not d.get("d212"):
        pytest.skip("kural şimdilik yalnız `rehber.surum: \"D-212\"` yazan evde (63 m²) açık (Lokman, 6 Aralık 2026 11:51:57 UTC); öteki evlere ayrı işle yayılır")
    hatlar = [h for h in d.get("dere", {}).get("hatlar", []) if "alt" not in h]
    for p in _vadi_uclari(d):
        for h in hatlar:
            i = 0 if h["yon"] == "x" else 1
            lo, hi = min(h["a0"], h["a1"]), max(h["a0"], h["a1"])
            if abs(p[1 - i] - h["kenar"]) > 2 or not lo - 2 <= p[i] <= hi + 2:
                continue                                        # vadi ucu bu derenin üstünde değil
            for u in ("a0", "a1"):
                if abs(h[u] - p[i]) < UZAMA - ESIK:             # derenin ucu vadi ucuna 10 cm'den yakın
                    assert _ic_kosede(h, u, hatlar), (h["ad"], u, h[u], p)


def test_uzayan_dereler_gosterilen_evlerde():
    """63 m² evde veranda deresi 444,45 → 454,45 cm (Lokman 05:46:32 UTC: "dereyi 10 cm … uzak")."""
    for ev in EVLER:
        kod = ev.get("kod") or ev["ad"]
        if kod not in UZAYAN:
            continue
        d, _ = H.veri(ev)
        hatlar = [h for h in d["dere"]["hatlar"] if "alt" not in h]
        uzayan = set()
        for p in _vadi_uclari(d):
            for h in hatlar:
                i = 0 if h["yon"] == "x" else 1
                if abs(p[1 - i] - h["kenar"]) <= 2 and any(abs(abs(h[u] - p[i]) - UZAMA) < ESIK + 0.3 for u in ("a0", "a1")):
                    uzayan.add(h["ad"])
        assert UZAYAN[kod] <= uzayan, (kod, uzayan)
    veranda = next(h for h in H.veri(next(e for e in EVLER if e.get("kod") == "TK-11"))[0]["dere"]["hatlar"] if h["ad"] == "veranda çatısı")
    assert abs(abs(veranda["a1"] - veranda["a0"]) - 454.45) < 0.01


def test_sahne_vadi_ucu_kurallarini_uygular():
    js = (KOK / "araclar/paket/rehber/sahne.js").read_text(encoding="utf-8")
    assert "function kalkanVadisi(G, K, ot)" in js                                   # yalnız ucu dereye dökülen vadinin ucuna dayanan kalkan
    assert "vadiBindir(Y, w, vadiKenari(Y).dS, 'ust')" in js                         # alın sacı trapez sacın kesim hizasında açılı kesik, üstte
    assert "vadiBindir(Y, K.w, vadiKenari(Y).dS, 'kes')" in js                       # C kapama aynı açıda kesik
    assert "vadiBindir(Y, g, null)" in js                                            # damlalık yükselen sacın üstünde
    assert "if (D212) { F.length = 1;" in js                                                     # trapez sac vadinin bütün boyunca metal tahtanın üstünde
    assert "const katT = !D212 ? kat : (gr, d0, d1, n0, n1, m) => { const P = VK.bant(d0, d1, n1, PV);" in js   # metal tahta vadinin bütün boyunca
    assert "const PV = !D212 || (Y.alin && Y.alin.length) ? Y.P : PVof(Y);" in js             # alın sacı takılan yüzde ters mahya ve tahta kalkan kenarında biter


def test_kart_modeli_duzeltmeleri():
    """D-212 madde 1 ve 2 (kural satırları `kurallar/yerlesim/prefabrik.json › h_turu.duvar_boyunca_makas`, `tavan_omegasi_yerlesimi.
    kose_kirmali_mahal`): 63 m² evin onaylı rehberinde verandaya bakan duvardaki 3 H kulaksızdır (kulaklı 12 → 9, kulaksız 4 → 7);
    tavan omegası 41 parçadır (verandada kısa makaslara dik 4 parça; önce makaslara paralel 8 parça). Anahtarı yazmayan aynı evde
    (27 Kasım'ın onaylı girdisi, D-160) sayılar eski hâlindedir: kural yalnız `rehber.surum: "D-212"` ile açılır."""
    import json
    from collections import Counter
    say = lambda y: Counter(p["ad"] for p in json.loads((KOK / y).read_text(encoding="utf-8"))["parts"])   # noqa: E731
    yeni, eski = say("testler/paket/rehber_tk11_63_onayli/iz.json"), say("testler/paket/rehber_tk11_63/iz.json")
    KULAKLI, DUBELLI, OMEGA = "H 100 dübelli & kulaklı (dış pano eki)", "H 100 dübelli (dış pano eki)", "60'lık tavan omegası (ters tavan)"
    assert (yeni[KULAKLI], yeni[DUBELLI], yeni[OMEGA]) == (9, 7, 39)   # BK-118 (D-213; Lokman, 6 Aralık 2026 18:19:56 UTC): veranda duvarındaki 100'lük duvar omegasının izinde 2 tavan omegası yok (41 → 39)
    assert (eski[KULAKLI], eski[DUBELLI], eski[OMEGA]) == (12, 4, 45)
    K = json.loads((KOK / "kurallar/yerlesim/prefabrik.json").read_text(encoding="utf-8"))["kurallar"]
    assert K["h_turu"]["duvar_boyunca_makas"]["deger"] == "kulaksiz" and K["tavan_omegasi_yerlesimi"]["kose_kirmali_mahal"]["deger"] == "kisa_makasa_dik"
