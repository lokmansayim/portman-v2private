"""BK-156 (D-266): montaj rehberinde parapetli kırma çatı (46 m² ofis).

Hakem: çatının çelik karkası orijinal üretim dosyasıyla aynı (43 çerçeve, 489 çubuk; fark 0); adım sırası, aşık ve özel büküm dere kesiti
Lokman'ın 19 Aralık 2026 sözleri (`kurallar/rehber/parapet_cati.json`). Rehberin bütünü taslaktır: Lokman onaylayınca sayfanın izi hedef olur.
"""
import copy
import json
import math
from pathlib import Path

from araclar.paket.rehber import parapet as P

KOK = Path(__file__).resolve().parents[2]
IE = json.loads((KOK / "araclar" / "paket" / "girdi" / "TK22_r02_rehber.json").read_text(encoding="utf-8"))
W, D, H = 888.5, 522.0, 280.0


def _vekil_veri():
    """`veri.kur`'un duvar çıktısının bu dosyanın dokunduğu alanları (5 oda)."""
    adim = [{"ad": "Genel bakış", "p": ""}, {"ad": "Alt çerçeve"}] + [{"oda": o} for o in ("ofis", "mescit", "wc", "depo", "mutfak")]
    adim += [{"ad": "omega", "kamera": {}}, {"ad": "makas", "kamera": {"t": [0, 2.6, 0]}}, {"ad": "Kapı ve pencereler", "p": "x"}]
    return {"dis": [W, D], "h": H, "adimlar": adim, "S": {"alt": 1, "omega": 7, "makas": 8, "dograma": 9}, "N": 9,
            "omega_duvar": [{"tur": "ic", "a0": 0, "a1": 100}, {"tur": "bas"}], "kaplama": {"profil": {}}, "metin": {"bolum_cati": "Çatı"},
            "genel": [{"grp": "Duvar panoları"}, {"pre": ["D-"]}, {"grp": "Çatı"}, [None, "Makas (baş)", "2 adet", "liste"],
                      [None, "Çelik dübel", "18 adet", "liste"], {"grp": "Kapı ve pencere"}, {"pre": ["K-"]}],
            "kabuk": {"spec": ["", "", "", "", "", ""], "note": ""}}


def test_yalniz_parapetli_kirma_cati():
    assert P.gerekli(IE)
    for ad in ("TK20_r04_rehber.json", "TK11_r02_rehber.json"):
        assert not P.gerekli(json.loads((KOK / "araclar" / "paket" / "girdi" / ad).read_text(encoding="utf-8")))
    assert P.vekil(IE)["cati"]["tip"] == "besik" and IE["cati"]["tip"] == "kirma"


def test_karkas_uretim_dosyasiyla_ayni():
    K = P.kayit(IE)
    FR = P._cerceveler(K)
    assert len(FR) == 43 and sum(len(f["parcalar"]) for f in FR.values()) == 489
    assert K["adet"] == {"tam": 4, "kesik": 2, "kisa": 6, "capraz": 4, "tavan": 9, "kose": 8, "cati": 4, "parapet": 6}
    d = P.kur(_vekil_veri(), copy.deepcopy(IE))
    cb = [c for e in d["ek"] if "uretim" in e for c in e["cubuk"]]
    assert len(cb) == 489 and d["parapet"]["profil_m"] == 571.7
    for c in cb:                                   # her çubuk parapetin dış yüzünün içinde, duvar üstü ile parapet üstü arasında
        for x, y, z in (c[0:3], c[3:6]):
            assert -40.1 <= x <= W + 40.1 and -40.1 <= y <= D + 40.1 and H <= z <= H + 0.25 + 118
        assert abs(math.hypot(*c[8:11]) - 1) < 1e-6


def test_adim_sirasi_onayli_sira():
    d = P.kur(_vekil_veri(), copy.deepcopy(IE))
    assert [a.get("ad") for a in d["adimlar"][7:]] == [
        "Duvar omegası", "Ana makaslar", "Kısa ve çapraz makaslar", "Tavan panelleri", "Üçgen çatı panelleri", "Parapet çerçeveleri", "Aşıklar",
        "Özel büküm dere · 1. parça", "Özel büküm dere · 2. parça", "Trapez sac ve mahya", "Kapı ve pencereler"]
    assert d["N"] == 17 == len(d["adimlar"]) - 1
    say = {}
    for e in d["ek"]:
        say[e["adim"]] = say.get(e["adim"], 0) + 1
    assert say == {8: 6, 9: 10, 10: 17, 11: 4, 12: 6, 13: 22, 14: 8, 15: 4, 16: 9}      # 14: dere 4 hat + 4 iniş; 16: 4 yüz + mahya + 4 kırma
    assert d["makas"] == [] and d["kalkan"] == [] and d["dere"]["hatlar"] == []      # beşik çatının parçası kalmaz
    assert [x for x in d["genel"] if isinstance(x, list) and x[1] == "Makas (baş)"] == []


def test_asik_sacakta_makas_ucuyla_sifir_ve_kosede_uc_uca():
    d = P.kur(_vekil_veri(), copy.deepcopy(IE))
    a = [e for e in d["ek"] if e["ad"] == "Aşık (omega)"]
    on, sol = (next(e for e in a if e["sira"] == s)["mesh"]["v"] for s in (0, 3))     # saçak sırası: ön ve sol yüz
    assert abs(min(on[1::3]) + 10) < 0.05 and abs(min(sol[0::3]) + 10) < 0.05                         # alt kulak makasın ucunda (duvardan 10 cm dışarıda)
    kose = lambda v: {(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3) if abs(v[i] - v[i + 1]) < 0.011 and v[i] < 100}
    assert kose(on) and kose(on) == kose(sol)                                         # köşegende aynı noktalar: iki aşık uç uca değer


def test_ozel_bukum_dere_kesiti():
    DK = P.kural()["ozel_bukum_dere"]["deger"]
    boy = lambda h: [round(math.hypot(b[0] - a[0], b[1] - a[1]), 1) for a, b in zip(h, h[1:])]
    assert boy(DK["parca_1"]["kesit_cm"]) == [43.0, 22.0, 24.0, 11.0]
    assert boy(DK["parca_2"]["kesit_cm"]) == [5.0, 45.0]
    assert DK["sac_mm"] == 1.0


def test_cati_adetleri_yukleme_listesinden():
    """D-260 listesi çatı adımlarına bağlanır; adet üretim dosyasıyla tutmazsa rehber kurulmaz."""
    import pytest
    from araclar.paket import uret
    L = uret.listeler(copy.deepcopy(IE), None)[""]["satirlar"]
    d = P.kur(_vekil_veri(), copy.deepcopy(IE), L=L)
    satir = {a["ad"]: [r for r in a.get("rows", []) if r[0] is None] for a in d["adimlar"] if "ad" in a}
    assert [r[2] for r in satir["Ana makaslar"]] == ["4 adet", "2 adet"]
    assert sum(int(r[2].split()[0]) for r in satir["Tavan panelleri"]) == 17
    assert satir["Özel büküm dere · 1. parça"][0][2] == "17 adet" and d["liste_bagli"]
    assert [r[2] for r in satir["Özel büküm dere · 1. parça"] if r[1].startswith("Metal dere inişi")] == ["4 adet"]
    assert [r[2] for r in satir["Trapez sac ve mahya"] if r[1].startswith("Trapez sac mahyası")] == ["20 adet"]
    bozuk = [dict(r, adet=5) if r["kalem"].startswith("Makas (ana, tam)") else r for r in L]
    with pytest.raises(ValueError, match="üretim dosyasında 6"):
        P.kur(_vekil_veri(), copy.deepcopy(IE), L=bozuk)
