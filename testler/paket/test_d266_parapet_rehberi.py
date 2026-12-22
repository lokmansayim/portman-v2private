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
        "Duvar omegası", "Ana makaslar", "Kısa ve çapraz makaslar", "Tavan panelleri", "Üçgen çatı panelleri", "Parapet çerçeveleri", "Aşıklar",
        "Özel büküm dere · 1. parça", "Özel büküm dere · 2. parça", "Katmanlar (3B)"]
    # 15. adım son montaj adımı; 16. adım katmanlı 3B (Lokman, 20 Aralık 2026 06:22:17 UTC: "15. adım son 16. ve diğer adımları sil …")
    assert d["N"] == 16 == len(d["adimlar"]) - 1
    say = {}
    for e in d["ek"]:
        say[e["adim"]] = say.get(e["adim"], 0) + 1
    assert say == {8: 6, 9: 10, 10: 17, 11: 4, 12: 6, 13: 22, 14: 8, 15: 4}            # 14: dere 4 hat + 4 iniş
    # tavan omegası yok (Lokman, 20 Aralık 2026 05:49:27 UTC); çatı izolasyonu şimdilik yok (05:49:59 UTC, yeri soruldu); örtü yok (06:22:17 UTC)
    assert d["omega"] == [] and d["S"]["tomega"] == d["S"]["omega"] and "izo" not in d["S"] and "yalitim" not in d["S"]
    assert "osb" not in d["S"] and "kaplama" not in d["S"]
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
    # sac kalınlığı mühürlü kesitle aynı (M-25; Lokman 20.12.2026 06:08:46 UTC "Özel büküm dere yi 1,5mm kalınlığa çıkar")
    muhur = json.loads((KOK / "kurallar" / "prefabrik" / "parapet.json").read_text(encoding="utf-8"))["ozel_bukum_dere"]["deger"]
    assert DK["sac_mm"] == muhur["sac_mm"] == 1.5
    assert DK["sac_yazi"].startswith("1,5 mm galvaniz sac")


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
    assert not [r for a in satir.values() for r in a if r[1].startswith(("Trapez sac", "Mahya bandı"))]   # örtü OSB + shingle: trapez satırı bağlanmaz
    bozuk = [dict(r, adet=5) if r["kalem"].startswith("Makas (ana, tam)") else r for r in L]
    with pytest.raises(ValueError, match="üretim dosyasında 6"):
        P.kur(_vekil_veri(), copy.deepcopy(IE), L=bozuk)


def test_ortu_kubbedeki_gibi_osb_bitum_shingle():
    """Çatı örtüsünün kodu (rehberde 20 Aralık 2026 06:22:17 UTC'den beri çizilmez): 63 m²'nin kubbesi gibi (Lokman, 19 Aralık 2026 21:24:13 UTC)
    OSB 122 × 244 levhalar, bitüm izolasyon fırçayla, yaprak shingle. Katmanlar dört yüzü örter, kırma çizgisinde iki yüzün katmanı aynı
    noktalarda buluşur; OSB derenin 11 cm'lik kenarının üstünde."""
    from araclar.paket.rehber import ek as EK
    o = P._ortu(W, D, H + 0.25, IE["cati"], P.kural())
    osb = [e for e in o if e["adim"] == "osb"]
    bit = [e for e in o if e["adim"] == "kaplama" and e["ad"] == "Bitüm izolasyon"]
    shi = [e for e in o if e["adim"] == "kaplama" and e["ad"] == "Yaprak shingle (antrasit)"]
    assert len(osb) == 42 and all(e["mat"] == "osb" for e in osb) and sum("tam levha 122 × 244" in e["satir"][0][1] for e in osb) == 4
    assert len(bit) == 4 and all(e["surme"] and e["mat"] == "bitum" for e in bit)
    assert len(shi) == 4 and all(e["zemin_mat"] == "golge" and e["mat"] == "shingle" for e in shi)
    C, KR = IE["cati"], P.kural()
    yuz, p3, egik = P._yuzler(W, D, H + 0.25, C)
    alan = sum(g.area for g in yuz)
    assert abs(alan - 2 * (W + 20) * egik) < 1                                       # 2 yamuk + 2 üçgen = 2 × saçak boyu × eğik boy
    K = EK.KUBBE_KATMAN
    # sac 1,5 mm (M-25, 20.12.2026); 1 mm sacla 3,98
    assert abs(P._dere_kenari(C, KR) - 4.00) < 0.01 and P._dere_kenari(C, KR) > K["asik"] + EK.SAC
    nokta = lambda e: {tuple(e["mesh"]["v"][i:i + 3]) for i in range(0, len(e["mesh"]["v"]), 3)}
    kirma = lambda q: abs(q[0] - q[1]) < 0.011 and q[0] < 150                       # sol ön kırma çizgisi (köşegen x = y)
    on, sol = (next(e for e in bit if e["sira"] == c) for c in (0, 3))
    assert {q for q in nokta(on) if kirma(q)} == {q for q in nokta(sol) if kirma(q)} != set()


def test_yalitim_gozleri_makaslarin_arasinda():
    """Çatı izolasyonunun gözleri (kod; rehberde şimdilik çizilmez, yeri Lokman'a soruldu 20 Aralık 2026): makasların arasında, sayısı tavan
    paneli sayısı (17); köşe gözünü çapraz makas iki üçgene böler."""
    K = P.kayit(IE)
    y = P._yalitim(W, D, H + 0.25, K, P._cerceveler(K), (10, 502), P.kural())
    assert len(y) == 17 and all(e["mat"] == "izocam" for e in y)
    assert sum("üçgen" in e["satir"][0][1] for e in y) == 8 and sum("iki ana makasın arasında" in e["satir"][0][1] for e in y) == 5
    zb = H + 0.25
    for e in y:
        v = e["mesh"]["v"]
        assert {round(z, 2) for z in v[2::3]} == {round(zb + 0.1, 2), round(zb + 10.1, 2)}
        assert min(v[0::3]) >= 10 and max(v[0::3]) <= W - 10 and min(v[1::3]) >= 10 and max(v[1::3]) <= D - 10
    assert 38 < sum(e["alan_m2"] for e in y) < 43.6                                 # iç alan 43,6 m²; makasların yeri düşer


def test_katman_adimi_onizlemedeki_gibi():
    """16. adım katmanlı 3B (Lokman, 20 Aralık 2026 06:22:17, 06:22:39, 06:23:50 UTC): her parça tek bir katmandadır; karkasın renkleri çatı
    karkası önizlemesinin renkleri (hakem: PF `TK-22/celik_karkas_ESKIZ/3B_onizleme/index.html` › RENK); aşık katmanı vardır."""
    d = P.kur(_vekil_veri(), copy.deepcopy(IE))
    K = d["katman"]
    assert K["adim"] == d["N"] == 16 == d["S"]["dograma"]                              # kapı ve pencere adımı yok; parçaları bu adımda katman
    st = d["adimlar"][16]
    assert st["ad"] == "Katmanlar (3B)" and st["rows"] == [] and st["drop"] == 0
    kat = {k["ad"]: k for k in K["katmanlar"]}
    assert kat["Duvar panoları"]["adim"] == [2, 3, 4, 5, 6] and kat["Kapı ve pencereler"]["adim"] == [16]
    onizleme = {"Tam makas": "#1f4e9c", "Kesik makas": "#c0392b", "Dik kısa makas": "#1e8449", "Çapraz makas": "#8e44ad", "Tavan paneli": "#e0a11b",
                "Köşe paneli": "#d35400", "Çatı paneli": "#1f8a70", "Parapet": "#3c4248", "Dere sacı 1. parça": "#a9b6c2", "Dere sacı 2. parça": "#2ca02c"}
    assert {a: kat[a]["renk"] for a in onizleme} == onizleme
    assert kat["Aşık"]["adim"] == [13] and kat["Aşık"]["renk"] not in onizleme.values()
    uy = lambda k, e: e["adim"] in k["adim"] and (not k["parca"] or e["ad"] in k["parca"])
    for e in d["ek"]:                                                                   # her ek parça tam bir katmanda
        assert sum(uy(k, e) for k in K["katmanlar"]) == 1, e["ad"]
    assert set(range(1, 17)) == {n for k in K["katmanlar"] for n in k["adim"]}        # her adımın parçası bir katmanda


def test_render_galerisi_derenin_birlesimi():
    """Render görselleri (Lokman, 20 Aralık 2026 06:52:56 UTC: "… birleşim elemanlarının rander'lı halleri vardı yine yapabilir misin özellikle
    derenin makas tavan paneli parapet aşık ve en önemlisi derelerin 2 parçasını gösterebilir misin …"): parapetli çatıda çatı katmanı yerine
    derenin kesiti ve köşesi, 16. adımın renkleriyle; etiketlenen her parça rehberde var; çatısız görünüş duvar omegasından derenin 2. parçasına
    kadar gizler."""
    from araclar.paket.rehber import galeri as G
    d = P.kur(_vekil_veri(), copy.deepcopy(IE))
    s = G.sahne(d)
    assert s["gorunumler"] == ["on_sol", "on_sag", "arka_sol", "catisiz", "dere_kesiti", "dere_kose"] == list(G.gorunumler(d))
    assert s["catisiz"] == list(range(d["S"]["omega"], d["S"]["dere2"] + 1)) == list(range(7, 16))
    assert list(s["detay_etiket"])[:2] == ["Dere · 2. parça", "Dere · 1. parça"]       # derenin iki parçası önce etiketlenir
    adlar = {e["ad"] for e in d["ek"]}
    for et, parcalar in G.DETAY_ETIKET.items():
        assert parcalar and set(parcalar) <= adlar, (et, set(parcalar) - adlar)
    assert s["detay_etiket"] == {**G.DETAY_ETIKET, "Yağmur suyu → iniş": ["Su"]}       # su yalnız görselde (rehberin parçası değil)
    # anlatıcı görünüş (Lokman 07:44:04 UTC "renkli … daha keskin renkler ama bu kadar gerçekçi olmasın"): renkler 16. adımın katmanlarından
    assert s["anlatici"]["su"] is True
    assert [(k["adim"], k["parca"], k["renk"]) for k in s["anlatici"]["renk"]] == [
        (k["adim"], k.get("parca"), k.get("renk")) for k in d["katman"]["katmanlar"]]
    b = G.basliklar(d)
    assert set(b) == set(s["gorunumler"]) | {"pafta"} and "1. ve 2. parçası" in b["dere_kesiti"]
