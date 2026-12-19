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
    adim += [{"ad": "omega", "kamera": {}}, {"ad": "makas", "kamera": {"t": [0, 2.6, 0]}},
             {"ad": "Tavan omegaları ve H’lar", "kamera": {"t": [0, 2.3, 0.3]},
              "rows": [["OM-01", "Tavan omegası (oda içi)", "11 parça", "model"], [None, "60'lık duvar omegası (asma dizme tavan) 60 × 3750", "15 adet", "liste"],
                       ["-", "Modelde H", "47 parça"]]},
             {"ad": "Çatı izolasyonu", "kamera": {"t": [444.25, 2.6, 261.0], "plan": True}}, {"ad": "Kapı ve pencereler", "p": "x"}]
    return {"dis": [W, D], "h": H, "adimlar": adim, "S": {"alt": 1, "omega": 7, "makas": 8, "tomega": 9, "izo": 10, "dograma": 11}, "N": 11,
            "izo": {"ana": {"yon": "y", "bas": 10, "L": 502}, "ek": []}, "omega": [{"yon": "x", "konum": 135.5, "bas": 10, "son": 375, "oda": "ofis"}],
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
        "Duvar omegası", "Ana makaslar", "Kısa ve çapraz makaslar", "Tavan omegaları", "Tavan panelleri", "Çatı izolasyonu", "Üçgen çatı panelleri",
        "Parapet çerçeveleri", "Aşıklar", "Özel büküm dere · 1. parça", "Özel büküm dere · 2. parça", "OSB", "Bitüm izolasyon ve yaprak shingle",
        "Kapı ve pencereler"]
    assert d["N"] == 20 == len(d["adimlar"]) - 1
    say = {}
    for e in d["ek"]:
        say[e["adim"]] = say.get(e["adim"], 0) + 1
    # 10: tavan omegaları şablondan (ek parça yok); 12: 17 göz yün; 16: dere 4 hat + 4 iniş; 18: 42 OSB levhası; 19: 4 yüz bitüm + 4 yüz shingle
    assert say == {8: 6, 9: 10, 11: 17, 12: 17, 13: 4, 14: 6, 15: 22, 16: 8, 17: 4, 18: 42, 19: 8}
    assert d["S"]["tomega"] == 10 and d["omega"] and "izo" not in d["S"]              # tavan omegası vekil evin hatları; şablonun yünü yok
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
    assert [r[2] for r in satir["Tavan omegaları"] if r[1].startswith("60'lık duvar omegası")] == ["15 adet"]
    assert [r[2] for r in satir["Çatı izolasyonu"] if r[1].startswith("Çatı şiltesi")] == ["5 adet"]
    assert not [r for a in satir.values() for r in a if r[1].startswith(("Trapez sac", "Mahya bandı"))]   # örtü OSB + shingle: trapez satırı bağlanmaz
    bozuk = [dict(r, adet=5) if r["kalem"].startswith("Makas (ana, tam)") else r for r in L]
    with pytest.raises(ValueError, match="üretim dosyasında 6"):
        P.kur(_vekil_veri(), copy.deepcopy(IE), L=bozuk)


def test_ortu_kubbedeki_gibi_osb_bitum_shingle():
    """Çatı örtüsü 63 m²'nin kubbesi gibi (Lokman, 19 Aralık 2026 21:24:13 UTC): OSB 122 × 244 levhalar, bitüm izolasyon fırçayla, yaprak shingle.
    Katmanlar dört yüzü örter, kırma çizgisinde iki yüzün katmanı aynı noktalarda buluşur; OSB derenin 11 cm'lik kenarının üstünde."""
    from araclar.paket.rehber import ek as EK
    d = P.kur(_vekil_veri(), copy.deepcopy(IE))
    S = d["S"]
    osb = [e for e in d["ek"] if e["adim"] == S["osb"]]
    bit = [e for e in d["ek"] if e["adim"] == S["kaplama"] and e["ad"] == "Bitüm izolasyon"]
    shi = [e for e in d["ek"] if e["adim"] == S["kaplama"] and e["ad"] == "Yaprak shingle (antrasit)"]
    assert len(osb) == 42 and all(e["mat"] == "osb" for e in osb) and sum("tam levha 122 × 244" in e["satir"][0][1] for e in osb) == 4
    assert len(bit) == 4 and all(e["surme"] and e["mat"] == "bitum" for e in bit)
    assert len(shi) == 4 and all(e["zemin_mat"] == "golge" and e["mat"] == "shingle" for e in shi)
    C, KR = IE["cati"], P.kural()
    yuz, p3, egik = P._yuzler(W, D, H + 0.25, C)
    alan = sum(g.area for g in yuz)
    assert abs(alan - 2 * (W + 20) * egik) < 1                                       # 2 yamuk + 2 üçgen = 2 × saçak boyu × eğik boy
    K = EK.KUBBE_KATMAN
    assert abs(P._dere_kenari(C, KR) - 3.98) < 0.01 and P._dere_kenari(C, KR) > K["asik"] + EK.SAC
    nokta = lambda e: {tuple(e["mesh"]["v"][i:i + 3]) for i in range(0, len(e["mesh"]["v"]), 3)}
    kirma = lambda q: abs(q[0] - q[1]) < 0.011 and q[0] < 150                       # sol ön kırma çizgisi (köşegen x = y)
    on, sol = (next(e for e in bit if e["sira"] == c) for c in (0, 3))
    assert {q for q in nokta(on) if kirma(q)} == {q for q in nokta(sol) if kirma(q)} != set()


def test_yalitim_gozleri_makaslarin_arasinda():
    """Çatı izolasyonu (Lokman kartı 19 Aralık 2026 21:23:19 UTC: "Olsun, standart evdeki gibi"): 63 m² kuralıyla 10 cm rulo cam yünü, makas
    tabanından 0,1 cm yukarıda; gözler makasların arasında, sayısı tavan paneli sayısı (17); köşe gözünü çapraz makas iki üçgene böler."""
    d = P.kur(_vekil_veri(), copy.deepcopy(IE))
    y = [e for e in d["ek"] if e["adim"] == d["S"]["yalitim"]]
    assert len(y) == 17 and all(e["mat"] == "izocam" for e in y)
    assert sum("üçgen" in e["satir"][0][1] for e in y) == 8 and sum("iki ana makasın arasında" in e["satir"][0][1] for e in y) == 5
    zb = H + 0.25
    for e in y:
        v = e["mesh"]["v"]
        assert {round(z, 2) for z in v[2::3]} == {round(zb + 0.1, 2), round(zb + 10.1, 2)}
        assert min(v[0::3]) >= 10 and max(v[0::3]) <= W - 10 and min(v[1::3]) >= 10 and max(v[1::3]) <= D - 10
    assert 38 < sum(e["alan_m2"] for e in y) < 43.6                                 # iç alan 43,6 m²; makasların yeri düşer
