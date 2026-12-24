"""BK-127 (D-222) · 63 m² rehberinde kartı olmayan 84 parçaya var olan kart.

Lokman, 8 Aralık 2026 04:51:04 UTC, kart "Evet, bağla" (soru: "Kartı olmayan 84 parçaya var olan kartları bağlayayım mı?").

Hakem:
- Neyle: onaylı rehber izi `rehber_tk11_63_onayli/iz.json` (510 parça; M-22, D-274) ve kart kataloğu `kurallar/urun/kartlar.json`.
- Hangi ölçüyle: aşağıdaki 84 parça tablodaki kartı taşır; parça sayısı 510; her kart kodu katalogda var; kartsız parça 126. Eşik: fark 0.
  Komut çıktısının izle aynı olduğu `test_rehber_tk11_onayli.py`'de denetlenir.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
IZ = Path(__file__).with_name("rehber_tk11_63_onayli") / "iz.json"
KART = KOK / "kurallar" / "urun" / "kartlar.json"
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"

BEKLENEN = {   # kart: (ad öneki, adet)
    "KP-03": (("Trapez sac",), 29),
    "AL-01": (("Ters tavan alçıpanı · beyaz",), 28),
    "AL-02": (("Ters tavan alçıpanı · yeşil", "Veranda tavanı · yeşil alçıpan"), 6),
    "IZ-01": (("Çatı izolasyonu · 10 cm rulo cam yünü",), 7),
    "BT-01": (("Baş makas betopanı · saçak ucu", "Baş makas betopanı · makas ucu"), 6),
    "CK-08": (("Z damlalık",), 5),
    "OM-02": (("100’lük duvar omegası",), 3),
}


def _kartlar() -> set[str]:
    k = json.loads(KART.read_text(encoding="utf-8"))
    k = k.get("kartlar", k) if isinstance(k, dict) else k
    return set(k) if isinstance(k, dict) else {x["kod"] for x in k}


def test_anahtar_girdide():
    assert json.loads(IE.read_text(encoding="utf-8"))["rehber"]["kartsiz_parca"] == "var_olan_kart"


def test_84_parca_kartinda():
    a = json.loads(IZ.read_text(encoding="utf-8"))
    assert len(a["parts"]) == 510
    kartlar = _kartlar()
    for kod, (onek, adet) in BEKLENEN.items():
        assert kod in kartlar, kod
        p = [x for x in a["parts"] if x["ad"].startswith(onek) and not x["ad"].startswith("Trapez sac mahyası")]   # mahya kendi kartında (CK-07)
        assert len(p) == adet, (kod, len(p))
        assert {x.get("kod") for x in p} == {kod}, (kod, Counter(x.get("kod") for x in p))
        assert all(any(s[0] == "Kart ölçüsü" for s in x["satir"]) for x in p), kod
    assert sum(1 for x in a["parts"] if not x.get("kod")) == 126
