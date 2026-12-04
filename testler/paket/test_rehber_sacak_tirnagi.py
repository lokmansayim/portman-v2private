"""Saçak sacının tırnağı aşağı kıvrık, saçak omegasının dudağının içinde (Lokman, 28 Kasım 2026).

Lokman çizimi 28.11.2026 15:38:25 UTC (18:38 İstanbul; PF `Teklif_Calisma/TK-11/rehber_bakim/2026-11-28_Lokman_sacak_cizimi_1838.pdf`),
sözü: "saçak omegasını ve saçağı çizdim yeniden yani anlamıyorum nasıl şimdiye kadar montaj rehberi olsun github olsun hep hatalı
çizdin". Eskiz r07 kartı 16:05:32 UTC: "Doğru; uç alınla aynı hizada". Kayıt `kurallar/yerlesim/prefabrik.json › sacak_saci_yerlesimi
› tirnak` (durum lokman), çizen tek kod `araclar/paket/rehber/sahne.js` › Saçak sacı. Bütün evlerin saçak sacı bu koddan çizilir.

Önce (25 Ekim varsayımı) tırnak omeganın üstünde yataydı (`lb(-2.8, 30.2, …)`). Şimdi:
1. Omeganın üstünde saçak sacı yok: duvarın içinden aşağı inen ışın önce saçak omegasına çarpar.
2. Tırnak omeganın dış kanadının dışında, dudağın içinde: dudağın içinden duvara doğru atılan yatay ışın önce saçak sacına çarpar.
3. Tırnak aşağı iner: tırnağın alt ucunun hemen üstünde de tırnak var.
Denetim 62 m² hedef örneğinin verisiyle (`testler/paket/rehber62/veri.json`), arka saçak boyunca, `bakis.js` ile.

4 Aralık 2026 (Lokman, 05:09:03 UTC: "saçak sacında çizime uy ama 30 cm olacak"; 05:09:45 UTC: "geriye kalan tümünü mühendis çizimine
uy"): tırnak 3 cm yerine 2 cm, omeganın dudağı 3 cm yerine 2 cm ve daha diktir (kural tablosu `kurallar/rehber/sac_parcalari.json ›
sacak_saci`, `omega_uclari`). Üç kural aynıdır; 2. ve 3. denetimin ışın pencereleri eski boya göre sabitti, şimdi tablodan hesaplanır
(`_kesit`). Gerekçe `docs/is_emirleri/BK-109.md`'de.
Node, Playwright ve three.js 0.160.0 (`THREE_DIR`) ister; yoksa atlanır, CI'da kurulur (`dogrulama.yml`).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

B = KOK / "testler" / "paket" / "rehber62"
JS = KOK / "araclar" / "paket" / "rehber"
IKI = r"^(100’lük saçak omegası · |Saçak sacı · arka saçak)"

SAC = 0.1          # cm: rehberin çizim sacı
KANAT_DIS = 0.3    # cm: saçak omegasının dış kanadının dış yüzü, duvarın dış yüzünden (`sahne.js`: HS + SAC); tırnak bu yüze yaslanır
SACAK_ALTI = 0.2   # cm: saçak altının üst yüzü omeganın üstünden bu kadar yukarıda; tırnak buradan aşağı ölçülür

pytestmark = pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber denetimi: {iz.hazir()}")


def _kesit() -> dict:
    """Tırnağın ve dudağın yeri kural tablosundan (cm). Yükseklikler omeganın üstünden (H) aşağı, uzaklıklar duvarın dış yüzünden dışa.
    `tirnak_alt`: tırnağın alt ucu. `dudak_ic(a)`: H'nin a cm altında dudağın duvara bakan yüzü. `ezme_alt`: dudağın ucundaki ezmenin alt ucu."""
    from araclar.paket.rehber import sac_sozleri
    P = sac_sozleri.parcalar()
    uc, tirnak = P["omega_uclari"]["deger"], P["sacak_saci"]["deger"]["tirnak_mm"] / 10
    disa, yukari = uc["sacak_dudagi_disa_mm"] / 10, uc["sacak_dudagi_yukari_mm"] / 10
    return {"tirnak_dis": KANAT_DIS + SAC, "tirnak_alt": tirnak - SACAK_ALTI, "dudak_ust": 3 - yukari, "ezme_alt": 3 - yukari + uc["sacak_dudagi_ezme_mm"] / 10,
            "dudak_ic": lambda a: KANAT_DIS - SAC / 2 + (3 - a) * disa / yukari - SAC / 2}


@pytest.fixture(scope="module")
def sayfa(tmp_path_factory):
    from araclar.paket.rehber import sayfa as S
    d = json.loads((B / "veri.json").read_text(encoding="utf-8"))
    tmp = tmp_path_factory.mktemp("sacak_tirnagi")
    return {"html": S.yaz(d, tmp / "62.html").resolve(), "dis": d["dis"], "h": d["h"], "tmp": tmp}


def _bak(sayfa, ad, istek):
    (sayfa["tmp"] / f"{ad}.json").write_text(json.dumps(istek, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", str(JS / "bakis.js"), str(sayfa["html"]), str(sayfa["tmp"] / f"{ad}.json"),
                        str(sayfa["tmp"] / f"{ad}_sonuc.json")], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    d = json.loads((sayfa["tmp"] / f"{ad}_sonuc.json").read_text(encoding="utf-8"))
    assert d["hatalar"] == [], d["hatalar"]
    return d


def _ilk(d, onek):
    return sum(n for k, n in d["ilk"].items() if k.startswith(onek))


def _pencere(sayfa, u_cm, h_cm, nv=5):
    """Arka saçakta (duvar dış yüzü y = derinlik) dışa doğru u cm'de, h cm yükseklik aralığında, x 100–800 cm boyunca dikey pencere."""
    dis, X = sayfa["dis"], (lambda x: x / 100 - sayfa["dis"][0] / 200)
    z = dis[1] / 200 - (dis[1] + u_cm) / 100
    return {"bas": [X(100), h_cm[0] / 100, z], "u": [X(800) - X(100), 0, 0], "v": [0, (h_cm[1] - h_cm[0]) / 100, 0], "nu": 40, "nv": nv}


def test_omeganin_ustunde_sacak_saci_yok(sayfa):
    dis, X, H = sayfa["dis"], (lambda x: x / 100 - sayfa["dis"][0] / 200), sayfa["h"]
    z0, z1 = dis[1] / 200 - (dis[1] - 2.5) / 100, dis[1] / 200 - (dis[1] - 0.5) / 100   # duvarın 0,5–2,5 cm içi, omeganın üstü
    istek = {"bas": [X(100), (H + 5) / 100, z0], "u": [X(800) - X(100), 0, 0], "v": [0, 0, z1 - z0], "nu": 40, "nv": 5,
             "yon": [0, -1, 0], "dahil": IKI}
    d = _bak(sayfa, "ust", istek)
    assert _ilk(d, "Saçak sacı") == 0, f"omeganın üstünde saçak sacı var: {d['ilk']}"
    assert _ilk(d, "100’lük saçak omegası") >= 0.9 * d["isin"], d["ilk"]


def test_tirnak_dudagin_icinde_kanadin_disinda(sayfa):
    H, K = sayfa["h"], _kesit()
    alt, ust = K["tirnak_alt"] - 0.05, K["ezme_alt"] + 0.05      # tırnağın alt ucunun 0,5 mm üstünden dudağın ezmesinin 0,5 mm altına
    u = (K["tirnak_dis"] + K["dudak_ic"](alt)) / 2               # tırnağın dış yüzü ile dudağın iç yüzünün ortası (pencerenin en dar yerinde)
    assert ust < alt and K["tirnak_dis"] + 0.03 <= u <= K["dudak_ic"](alt) - 0.03, f"tırnak dudağın içine sığmıyor: {K['tirnak_dis']:.3f} … {K['dudak_ic'](alt):.3f}"
    istek = {**_pencere(sayfa, u, (H - alt, H - ust)), "yon": [0, 0, 1], "dahil": IKI}   # dudağın içinden duvara doğru
    d = _bak(sayfa, "dudak", istek)
    assert _ilk(d, "Saçak sacı") >= 0.9 * d["isin"], f"dudağın içinde önce tırnak görünmeli: {d['ilk']}"
    disaridan = _bak(sayfa, "dudak_dis", {**_pencere(sayfa, K["dudak_ic"](alt) + 1.0, (H - alt, H - ust)), "yon": [0, 0, 1], "dahil": IKI})   # dudağın dışından
    assert _ilk(disaridan, "100’lük saçak omegası") >= 0.9 * disaridan["isin"], f"dışarıdan bakınca önce dudak görünmeli (tırnak dudağın içinde): {disaridan['ilk']}"


def test_tirnak_asagi_iner(sayfa):
    H, K = sayfa["h"], _kesit()
    alt = K["tirnak_alt"] - 0.05                                  # tırnağın alt ucunun 0,5 mm üstü
    u = K["tirnak_dis"] + 0.02
    istek = {**_pencere(sayfa, u, (H - alt, H - alt + 1.0)), "yon": [0, 0, 1], "dahil": IKI}  # tırnağın alt 1 cm'si
    d = _bak(sayfa, "boy", istek)
    assert _ilk(d, "Saçak sacı") >= 0.9 * d["isin"], f"tırnak aşağı inmeli: {d['ilk']}"
    altinda = _bak(sayfa, "boy_alt", {**_pencere(sayfa, u, (H - alt - 0.6, H - alt - 0.1)), "yon": [0, 0, 1], "dahil": IKI})   # alt ucun altı
    assert _ilk(altinda, "Saçak sacı") == 0, f"tırnak kural tablosundaki boydan uzun: {altinda['ilk']}"
