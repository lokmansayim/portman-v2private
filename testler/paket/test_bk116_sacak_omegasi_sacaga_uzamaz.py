"""BK-116: montaj rehberinde saçak omegası saçağa uzamaz (M-01, D-41).

Hakem: mühürlü kural M-01 ("100'lük saçak omegası saçak duvarının üstünde duvar boyunca, taşan verandada yan kirişin üstünde kiriş
boyunca; saçağa uzamaz") ve Lokman'ın sözü (7 Aralık 2026 11:58:28 UTC, birebir: "bu kuralı belki sana 2 ay önce ilk evlerde verdim
niye yine karşımıza çıktı standart beşik çatı gibi düşün"). Ölçü: rehberin verisindeki her saçak omegası parçasının orta noktası bir
duvar panosunun ya da bir veranda kirişinin üstündedir; eşik 1 cm. Rehberli evlerin hepsinde koşar (D-183 madde 4).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hakem_sacak_dere as H  # noqa: E402

ESIK = 1.0
EVLER = H.evler()


def _icinde(r, x: float, y: float) -> bool:
    return r[0] - ESIK <= x <= r[2] + ESIK and r[1] - ESIK <= y <= r[3] + ESIK


def duvarsiz_parcalar(d: dict) -> list[str]:
    """Altında duvar panosu ya da veranda kirişi olmayan saçak omegası parçaları (veriden bağımsız ölçüm)."""
    alt = [p["rect"] for p in d.get("panels", [])]
    alt += [k["rect"] for v in d.get("verandalar", []) for k in v.get("kiris", []) if isinstance(k, dict) and "rect" in k]
    out = []
    for o in d.get("omega_duvar", []):
        if o.get("tur") != "sacak":
            continue
        m = (o["a0"] + o["a1"]) / 2
        x, y = (o["perp"], m) if o["o"] == "v" else (m, o["perp"])
        if not any(_icinde(r, x, y) for r in alt):
            out.append(f"{o['yer']}: {o['a0']}–{o['a1']} (hat {o['perp']})")
    return out


@pytest.mark.parametrize("ev", EVLER, ids=lambda e: e.get("kod") or e["ad"])
def test_sacak_omegasi_duvar_ya_da_kiris_ustunde(ev):
    d = H.veri(ev)[0]
    assert any(o.get("tur") == "sacak" for o in d.get("omega_duvar", [])), "saçak omegası yok"
    assert duvarsiz_parcalar(d) == []


def test_olcum_duvarsiz_parcayi_yakalar():
    """Ölçümün kendisi: kalkanın ötesindeki 30 cm'lik saçağa çıkan parça (BK-116'da görülen hata) yakalanır."""
    d = {"panels": [{"rect": [0, 0, 10, 763]}], "verandalar": [{"kolon": [], "kiris": [{"rect": [0, 763, 10, 900]}]}],
         "omega_duvar": [{"tur": "sacak", "o": "v", "perp": 5, "a0": 0, "a1": 763, "yer": "sol duvar"},
                         {"tur": "sacak", "o": "v", "perp": 5, "a0": 763, "a1": 900, "yer": "veranda kirişi"},
                         {"tur": "sacak", "o": "v", "perp": 5, "a0": -28.8, "a1": 0, "yer": "kalkan saçağı"},
                         {"tur": "duvar", "o": "v", "perp": 300, "a0": 0, "a1": 100, "yer": "iç duvar"}]}
    assert duvarsiz_parcalar(d) == ["kalkan saçağı: -28.8–0 (hat 5)"]
