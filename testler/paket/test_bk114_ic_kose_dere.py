"""BK-114, D-208: iç köşede buluşan iki dere 45° kesilir (kural tablosu `dere_kosesi`).

Hakem: Lokman'ın sözü (5 Aralık 2026 21:30:54 UTC; resme "doğru" 21:44:29 UTC) ve hakem tablosunun K3 köşe satırı
(`testler/paket/hakem_sacak_dere.py`). Ölçü: uçları iç köşede buluşan her dere çiftinde iki uç da gönyeli (`gonye_ic`); eşik 0,5 cm.
Rehberli evlerin hepsinde koşar (D-183 madde 4). 62 m² evde uçlar buluşmaz (15,2 cm); köşe bilinen açıktır (D-186).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hakem_sacak_dere as H  # noqa: E402

ESIK = 0.5
EVLER = H.evler()
# Lokman'a 5 Aralık 2026'da tabloyla gösterilen iç köşeler: ev → gönyeli uçlar
IC_KOSE = {
    "TK-14": {"ana çatı sağ (cumbanın önü)": ["a1"], "cumba ön yanı": ["a0"]},
    "TK-04": {"ana çatı ön (cumbanın sağı)": ["a0"], "cumba sağ yanı": ["a1"]},
    "KP-85": {"ana çatı ön (cumbanın sağı)": ["a0"], "cumba sağ yanı": ["a1"]},
    # 101 m² (D-229, Lokman kart 8 Aralık 2026 11:32:49 UTC "Onaylıyorum"): ön çapraz cumbanın sağında iç köşe, D-208 kuralıyla gönyeli
    "YT-01": {"ana çatı ön": ["a0"], "ön çapraz cumba sağ": ["a1"]},
    # 37 m² (D-239, Lokman 16 Aralık 2026 20:03:41 UTC "onaylıyorum"): çapraz cumbanın sağında iç köşe, D-208 kuralıyla gönyeli
    "TK-20": {"ana çatı ön (cumbanın sağı)": ["a0"], "cumba sağ yanı": ["a1"]},
}


def _ic_koseler(hatlar: list[dict]) -> dict:
    """Veriden bağımsız ölçüm: iki dik derenin ucu aynı noktada, her biri ötekinin dış yanında."""
    out: dict = {}
    for h in hatlar:
        for u, v in (("a0", "a1"), ("a1", "a0")):
            for k in hatlar:
                if k is h or k["yon"] == h["yon"] or "alt" in h or "alt" in k:
                    continue
                for ku, kv in (("a0", "a1"), ("a1", "a0")):
                    if (abs(h[u] - k["kenar"]) < ESIK and abs(k[ku] - h["kenar"]) < ESIK
                            and (k[kv] - h["kenar"]) * h["out"] > 0 and (h[v] - k["kenar"]) * k["out"] > 0):
                        out.setdefault(h["ad"], set()).add(u)
    return {ad: sorted(u) for ad, u in out.items()}


@pytest.mark.parametrize("ev", EVLER, ids=lambda e: e.get("kod") or e["ad"])
def test_ic_kosede_dere_gonyeli(ev):
    d, _ = H.veri(ev)
    hatlar = d.get("dere", {}).get("hatlar", [])
    veride = {h["ad"]: h["gonye_ic"] for h in hatlar if h.get("gonye_ic")}
    assert veride == _ic_koseler(hatlar)                       # buluşan her iç köşe gönyeli, başka uç gönyeli değil
    assert veride == IC_KOSE.get(ev.get("kod") or ev["ad"], {})   # tabloda gösterilen evler; öteki evlerde iç köşe yok
    assert not any(set(h.get("gonye", [])) & set(h.get("gonye_ic", [])) for h in hatlar)   # bir uç ya dış ya iç köşe


def test_sahne_ic_koseyi_ters_yonde_keser():
    """Dış köşede dere dışa doğru uzar, iç köşede içe doğru kısalır: gönye yönü terstir. Kesilen uca kapak takılmaz."""
    js = (KOK / "araclar/paket/rehber/sahne.js").read_text(encoding="utf-8")
    assert "GZ.forEach(zc => gonyele(k, zc, Math.abs(zc - z1 / 100) < 1e-6 ? 1 : -1, 0));" in js
    assert "const GI = (h.gonye_ic || []).map(u => S.zOf(h[u]) / 100);" in js
    assert "GI.forEach(zc => gonyele(k, zc, Math.abs(zc - z1 / 100) < 1e-6 ? -1 : 1, 0));" in js
    assert "GZ.push(...GI);" in js
