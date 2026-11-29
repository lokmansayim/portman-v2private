"""63 m² tek evin (TK-11) montaj rehberinde 29 Kasım 2026 düzeltmeleri (BK-97, D-181).

Lokman, 29 Kasım 2026 (UTC), `main`'den (`07be6e25`) üretilen rehber için:
- 09:47:59 "kubbeyi onaylıyorum ama rehberde eksikler var kubbeyi mühürle"
- 09:48:27 "5. adımda hol diyor ama bir işlem yapmıyor"
- 09:49:27 "9. adımda makasları koyarken daha önceden zaten diğer montaj rehberlerinde olduğu gibi sırayla değil bir anda koyuyor önceki
  montaj rehberlerinde sırayla koyuyordu onlardan örnek al"
- 09:50:42 (kendi ekran görüntüsüyle) "10. adımda binanın arkasından değil bu persfektiften koy baş makas betopanı ve Z sini"
- 09:54:12 (kendi ekran görüntüsüyle) "dereleride bu açıyla koy ama 1 hata var şimdi onuda gönderiyorum"
- 10:01:51 (kendi ekran görüntüsüyle) "TK-11 montaj rehberindeki 7. adımı, daha önce yaptığımız, … 62m2 … 7. adımdaki veranda kolon ve
  kirişler gibi yerleştir"
- 10:08:35 "7. adım çok basit 62 m² deki gibi tek tek yerleştir profilleri ve benim sana verdiğim açıda yerleştir ha sıkıntı olacaksa
  62 m² deki gibi yakın markajdan yerleştir teknik hiç bir şey istemiyorum"
- 10:08:48 "sadece sunum açı ve yerleşim animasyonu"

Bu dosya dört düzeltmeyi dener: hol adımı, makasların sırası, üç adımın bakış açısı, veranda adımında profillerin tek tek gelmesi.
Verandanın saçak sacı, deresi ve inişleri (Lokman 09:53:09, 09:56:21, 09:57:51) bu işte yok: Lokman 11:15:58'de sırayı değiştirdi
(önce hakem tablosu, sonra düzeltme; `KARARLAR/D-181.md` › Sıra). `test_sacak_ve_dere_bu_iste_degismedi` bunu dener.

Düzeltmelerin hepsi evin rehber girdisindeki (`araclar/paket/girdi/TK11_r02_rehber.json`) `rehber` anahtarına bağlı; anahtarsız İş Emri
eski yoldan gider (`test_secimsiz_girdi_eski_yoldan`; 27 Kasım'ın hedef örneği `test_rehber_tk11_63.py`'de aynen). Kubbe M-21'de
(`test_m21_tk11_kubbe.py`). Bütün rehberin hedef örneği Lokman'ın rehber onayından sonra, ayrı PR'da (D-28 madde 2).
"""
from __future__ import annotations

import copy
import json
import math
import sys
from collections import Counter
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
SAHNE = KOK / "araclar" / "paket" / "rehber" / "sahne.js"
ODALAR = ["YATAK ODASI 1", "BANYO", "YATAK ODASI 2", "YAŞAMA ALANI", "HOL"]
# Lokman'ın ekran görüntülerindeki bakış: veranda (10:01:51), baş makas betopanı ve Z (09:50:42), dere (09:54:12); bina sağ arkadan
KAMERA = {"veranda": {"t": [0.2, 0.6, -0.2], "az": 2.15, "el": 0.62, "d": 14.5},
          "kalkan": {"t": [0, 1.8, 0], "az": 2.1, "el": 0.4, "d": 14},
          "dere": {"t": [0, 1.4, 0], "az": 2.1, "el": 0.6, "d": 15.5}}
REHBER = {"oda_sirasi": ODALAR[:-1], "adimsiz_oda": ["HOL"], "kubbe": "karkasli_pano", "makas": "sirayla",
          "adim": {"veranda": {"kamera": KAMERA["veranda"], "aralik": 0.8}, "kalkan": {"kamera": KAMERA["kalkan"]},
                   "dere": {"kamera": KAMERA["dere"]}}}
MAKASLAR = ["MK01", "MK02", "MK03", "MK04", "MK05", "MK14", "MK06",       # ana çatı: soldan sağa (iki uçta baş makas)
            "MK13", "MK07",                                               # sağ cumba
            "MK12", "MK11", "MK10", "MK08", "MK09",                       # verandanın kısa makasları, çapraz makas
            "K-MKS-14", "K-MKS-15", "K-MKS-16"]                           # kubbe


@pytest.fixture(scope="module")
def kurulum(tmp_path_factory):
    """Evin yükleme listesi ve kart modeli, bir kez (kart modeli ~20 sn). `kur(rehber)` rehber verisini aynı kart klasöründen, İş
    Emri'nin `rehber` anahtarı değiştirilerek kurar."""
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import veri
    ie = json.loads(IE.read_text(encoding="utf-8"))
    tmp = tmp_path_factory.mktemp("tk11_eksikler")
    satirlar = uret.listeler(copy.deepcopy(ie), ["ters"])["ters"]["satirlar"]
    uret.kart_modeli(copy.deepcopy(ie), tmp, "TK-11")

    def kur(rehber=None):
        ie_ = copy.deepcopy(ie)
        if rehber is not None:
            ie_["rehber"] = rehber
        try:
            return veri.kur(ie_, tmp / "kart", "TK-11", copy.deepcopy(satirlar), "TK-11")
        finally:
            G.lento_ayarla({})                           # lento modül durumudur (BK-23): öteki testlere sızmaz
    return {"ie": ie, "kur": kur}


@pytest.fixture(scope="module")
def d(kurulum):
    return kurulum["kur"]()


@pytest.fixture(scope="module")
def onceki(kurulum):
    """28 Kasım'ın (BK-95) seçimleriyle aynı ev: yalnız oda sırası ve kubbe. Bugünkü üç seçim yok."""
    return kurulum["kur"]({"oda_sirasi": ODALAR, "kubbe": "karkasli_pano"})


def test_girdinin_rehber_secimleri(kurulum):
    assert kurulum["ie"]["rehber"] == REHBER


# ---------------------------------------------------------------- hol adımı (09:48:27)

def test_holun_adimi_yok(d, onceki):
    """Holün duvarları önceki odalarla kurulur; holde takılacak pano, H ya da direk yok. Adımı kalktı: rehber 20 → 19 adım. Hol veride
    adıyla, alanıyla ve zeminiyle durur (tavanı ve yazıları için); adım numarası ve dizilim yazısı yok."""
    assert (onceki["N"], d["N"]) == (20, 19) and len(d["adimlar"]) == 20
    assert [r["ad"] for r in d["rooms"]] == ["Yatak odası 1", "Banyo", "Yatak odası 2", "Yaşama alanı", "Hol"]
    hol = d["rooms"][-1]
    assert "step" not in hol and "metin" not in hol and hol["m2"] > 0 and hol["rects"]
    assert [a["oda"] for a in d["adimlar"] if "oda" in a] == [r["id"] for r in d["rooms"][:4]]
    assert onceki["rooms"][-1]["step"] == 6 and onceki["rooms"][-1]["metin"].startswith("Bu odanın duvarları önceki odalarla kuruldu")
    # holden sonraki adımların anahtarı bir küçüldü; başlıkları ve sırası aynı
    assert {k: v - 1 for k, v in onceki["S"].items() if v > 6} == {k: v for k, v in d["S"].items() if v > 5}
    assert [a.get("t") for a in d["adimlar"][6:]] == [a.get("t") for a in onceki["adimlar"][7:]]
    # hiçbir parça adımsız kalmadı: pano, direk ve ek parçaların adımı 1–19
    for anahtar in ("panels", "posts", "ek"):
        assert all(isinstance(e.get("step", e.get("adim")), int) and 1 <= e.get("step", e.get("adim")) <= 19 for e in d[anahtar]), anahtar
    js = SAHNE.read_text(encoding="utf-8")
    assert "const ODALAR = D.rooms.filter(r => r.step !== undefined);" in js
    assert "`Adım ${cur} / ${N} · Oda ${roomIdx} / ${ODALAR.length}`" in js


@pytest.mark.parametrize("rehber, hata", [
    ({"adimsiz_oda": ["HOL"]}, "yalnız `rehber.oda_sirasi` ile birlikte yazılır"),
    ({"oda_sirasi": ODALAR[:-1], "adimsiz_oda": "HOL"}, "oda adlarının listesi olmalı"),
    ({"oda_sirasi": ODALAR[:-1], "adimsiz_oda": []}, "oda adlarının listesi olmalı"),
    ({"oda_sirasi": ODALAR, "adimsiz_oda": ["HOL"]}, "`rehber.oda_sirasi` ve `rehber.adimsiz_oda` evin odalarını birer kez yazmalı"),
    ({"oda_sirasi": ODALAR[:-2], "adimsiz_oda": ["HOL"]}, "evin odalarını birer kez yazmalı"),
    ({"oda_sirasi": [], "adimsiz_oda": ODALAR}, "evin odalarını birer kez yazmalı"),
    ({"makas": "birden"}, "`rehber.makas` 'birden'; bilinen değer: sirayla"),
])
def test_secimler_denetlenir(rehber, hata):
    """Yanlış yazılan seçim sessizce düşmez (K21): rehber kurulmaz."""
    from araclar.paket.rehber import veri
    with pytest.raises(veri.Desteklenmiyor, match=hata):
        veri.rehber_anahtarlari({"rehber": rehber}, sorted(ODALAR), True)
    assert veri.rehber_anahtarlari({"rehber": REHBER}, sorted(ODALAR), True) == REHBER


def test_kendi_isi_olan_oda_adimsiz_yazilamaz(kurulum):
    """Banyonun yalnız kendine değen panosu var (dış duvarı): adımsız yazılırsa o pano hiçbir adımda gelmez; rehber kurulmaz."""
    from araclar.paket.rehber import veri
    with pytest.raises(veri.Desteklenmiyor, match="`rehber.adimsiz_oda`: BANYO odasına düşen pano, H ya da direk var"):
        kurulum["kur"]({**REHBER, "oda_sirasi": ["YATAK ODASI 1", "YATAK ODASI 2", "YAŞAMA ALANI"], "adimsiz_oda": ["BANYO", "HOL"]})


# ---------------------------------------------------------------- makaslar sırayla (09:49:27)

def test_makaslar_sirayla(d, onceki):
    """Öteki rehberlerde makas adımın sıralı oynatmasında tek tek düşer. Bu evin makasları üretim çizimlerinden gelen ek parçalardır;
    28 Kasım'da adımın başında birlikte görünüyordu. Şimdi 17 makas sırayla: ana çatı soldan sağa, cumba, verandanın kısa makasları ve
    çapraz makas, en sonda kubbenin 3 makası. Sıra ve parçalar aynı; yalnız oynatma değişti."""
    yeni = sorted((e for e in d["ek"] if e["adim"] == d["S"]["makas"]), key=lambda e: e["sira"])
    eski = sorted((e for e in onceki["ek"] if e["adim"] == onceki["S"]["makas"]), key=lambda e: e["sira"])
    ad = lambda e: e.get("uretim") or e["ad"].rsplit(" · ", 1)[1]                    # noqa: E731
    assert [ad(e) for e in yeni] == MAKASLAR == [ad(e) for e in eski]
    assert [e["sira"] for e in yeni] == list(range(17)) and all(e["sirali"] is True for e in yeni)
    assert [e["sira"] for e in eski] == [0, 1, 2, 3, 4, 5, 6, 7, 8, 109, 110, 111, 112, 113, 200, 201, 202] and not any("sirali" in e for e in eski)
    for a, b in zip(yeni, eski):                                                    # parça aynı: çubuklar, ağ, yazı
        assert {k: v for k, v in a.items() if k not in ("adim", "sira", "sirali")} == {k: v for k, v in b.items() if k not in ("adim", "sira")}
    assert "aralik" not in d["adimlar"][d["S"]["makas"]]                            # aralık öteki rehberlerdeki gibi (şablonun 0,14 sn'si)


# ---------------------------------------------------------------- bakış açısı ve tek tek gelen profiller (09:50:42, 09:54:12, 10:01:51–10:08:48)

def test_uc_adimin_bakis_acisi(d, onceki):
    """Veranda, baş makas betopanı ve dere adımı Lokman'ın gönderdiği açıdan açılır (bina sağ arkadan). Öteki adımların bakışı aynı.
    Veranda adımında parçaların arası 0,8 sn: kolon ve iki kiriş tek tek gelir. Parça sayısı değişmedi (1 kolon, 2 kiriş)."""
    S = d["S"]
    for k, kam in KAMERA.items():
        assert d["adimlar"][S[k]]["kamera"] == kam, k
        assert onceki["adimlar"][onceki["S"][k]]["kamera"] != kam, k
    assert onceki["adimlar"][onceki["S"]["kalkan"]]["kamera"] == {"t": [0, 3.0, 417.875], "az": -0.9, "el": 0.3, "d": 16, "plan": True}   # arkadan
    assert {i: a["aralik"] for i, a in enumerate(d["adimlar"]) if "aralik" in a} == {S["veranda"]: 0.8}
    degisen = {S[k] for k in KAMERA}
    kalan = lambda v, atla: [a.get("kamera") for i, a in enumerate(v["adimlar"]) if i not in atla]      # noqa: E731
    assert kalan(d, degisen) == kalan(onceki, {onceki["S"][k] for k in KAMERA} | {6})                   # 6: holün (kalkan) adımı
    assert d["verandalar"] == onceki["verandalar"]
    js = SAHNE.read_text(encoding="utf-8")
    assert "const ar = D.adimlar[s] && D.adimlar[s].aralik;" in js and "if (ar) return { stagger: ar, dur: 0.6, total: maxO * ar + 0.6 };" in js


@pytest.mark.parametrize("adim, hata", [
    ([], "`rehber.adim` boş ya da sözlük değil"),
    ({}, "`rehber.adim` boş ya da sözlük değil"),
    ({"hol": {"aralik": 0.5}}, "`rehber.adim` altında bilinmeyen adım: hol"),
    ({"veranda": {}}, "`rehber.adim.veranda` yalnız `kamera` ve `aralik` yazar"),
    ({"veranda": {"hiz": 2}}, "`rehber.adim.veranda` yalnız `kamera` ve `aralik` yazar"),
    ({"veranda": {"kamera": {"t": [0, 1, 2], "az": 2.0, "el": 0.5}}}, r"`rehber.adim.veranda.kamera` `t` \[x, yükseklik, z\], `az`, `el`, `d` yazar"),
    ({"veranda": {"kamera": {"t": [0, 1], "az": 2.0, "el": 0.5, "d": 10}}}, "`rehber.adim.veranda.kamera`"),
    ({"veranda": {"kamera": {"t": [0, 1, "2"], "az": 2.0, "el": 0.5, "d": 10}}}, "`rehber.adim.veranda.kamera`"),
    ({"veranda": {"kamera": {"t": [0, 1, 2], "az": 2.0, "el": 0.5, "d": 0}}}, "`rehber.adim.veranda.kamera`"),
    ({"veranda": {"kamera": {"t": [0, 1, 2], "az": True, "el": 0.5, "d": 10}}}, "`rehber.adim.veranda.kamera`"),
    ({"veranda": {"aralik": 0}}, r"`rehber.adim.veranda.aralik` 0.1–2.0 sn olmalı; yazılan: 0"),
    ({"veranda": {"aralik": 5}}, r"`rehber.adim.veranda.aralik` 0.1–2.0 sn olmalı; yazılan: 5"),
    ({"veranda": {"aralik": "yavaş"}}, "`rehber.adim.veranda.aralik`"),
])
def test_adim_secimleri_denetlenir(adim, hata):
    from araclar.paket.rehber import veri
    S = {"alt": 1, "veranda": 6, "kalkan": 9, "dere": 16}
    with pytest.raises(veri.Desteklenmiyor, match=hata):
        veri.rehber_adimlari({"adim": adim}, S)
    assert veri.rehber_adimlari({}, S) == {}
    assert veri.rehber_adimlari({"adim": REHBER["adim"]}, S) == {6: REHBER["adim"]["veranda"], 9: REHBER["adim"]["kalkan"], 16: REHBER["adim"]["dere"]}


# ---------------------------------------------------------------- saçak ve dere: bu işte yok

def test_sacak_ve_dere_bu_iste_degismedi(d, onceki):
    """Bugünkü üç seçim saçak sacına, dereye ve inişlere dokunmaz: saçak hatları, dere hatları, inişler ve dere adımının ek parçaları
    28 Kasım'ın seçimleriyle kurulan rehberdekiyle aynı. Lokman'ın verandanın saçağı ve deresi için yazdığı düzeltme ayrı işte (İş 2)."""
    assert d["sacak"] == onceki["sacak"] and d["dere"] == onceki["dere"]
    ekler = lambda v, k: [{a: b for a, b in e.items() if a != "adim"} for e in v["ek"] if e["adim"] == v["S"][k]]      # noqa: E731
    assert ekler(d, "dere") == ekler(onceki, "dere") and ekler(d, "sacak") == ekler(onceki, "sacak")
    for k in ("sacak", "dere"):
        assert d["adimlar"][d["S"][k]]["p"] == onceki["adimlar"][onceki["S"][k]]["p"], k
    kalan = lambda v: Counter((e["ad"], e["adim"] - (v["N"] - 19 if e["adim"] > 5 else 0)) for e in v["ek"])          # noqa: E731
    assert kalan(d) == kalan(onceki)                                             # ek parça girmedi, çıkmadı


# ---------------------------------------------------------------- eski yol

def test_secimsiz_girdi_eski_yoldan(onceki):
    """Bugünkü üç seçim yazılmazsa rehber 28 Kasım'daki gibi kurulur: 20 adım (hol altıncı), makaslar sırasız, adımların kendi aralığı
    yok."""
    assert onceki["N"] == 20 and [r.get("step") for r in onceki["rooms"]] == [2, 3, 4, 5, 6]
    assert not any("sirali" in e for e in onceki["ek"] if e["adim"] == onceki["S"]["makas"])
    assert not any("aralik" in a for a in onceki["adimlar"])


# ---------------------------------------------------------------- sahne

@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber denetimi: {iz.hazir()}")
def test_sahnede_duzeltmeler(d, tmp_path):
    """Sayfanın izi: hatasız, 19 adım, 454 parça. Oda sayacı 4 oda sayar. Üç adımın kamerası seçilen açıda (iz en-boy 1,6 ile bakar:
    uzaklık `d`). Veranda adımında kolon, sağ yan kiriş, arka kiriş sırayla. Makas adımında 17 makas sırayla."""
    from araclar.paket.rehber import sayfa
    z = iz.al(sayfa.yaz(d, tmp_path / "rehber.html"), tmp_path / "iz.json")
    S = d["S"]
    assert z["hatalar"] == [] and (z["N"], z["parca"], len(z["adimlar"])) == (19, 454, 20)
    assert [a["eyebrow"] for a in z["adimlar"][2:7]] == [f"Adım {i} / 19 · Oda {i - 1} / 4" for i in (2, 3, 4, 5)] + ["Adım 6 / 19"]
    assert "Hol" not in z["liste"] and not [a for a in z["adimlar"] if a["t"].startswith("Hol")]
    for k, kam in KAMERA.items():
        pos, hedef = z["adimlar"][S[k]]["kamera"]
        yon = (math.cos(kam["el"]) * math.sin(kam["az"]), math.sin(kam["el"]), math.cos(kam["el"]) * math.cos(kam["az"]))
        assert hedef == pytest.approx(kam["t"], abs=1e-4), k
        assert pos == pytest.approx([t + u * kam["d"] for t, u in zip(kam["t"], yon)], abs=1e-3), k
        assert pos[0] > 0 and pos[2] < 0                                         # binanın sağ arkasından (sağ +x, arka −z)
    sirali = lambda s: sorted((p for p in z["parts"] if p["s"] == s), key=lambda p: p["o"])              # noqa: E731
    bu = lambda p: dict(p["satir"]).get("Bu parça", "")                                                 # noqa: E731
    ver = sirali(S["veranda"])
    assert [p["o"] for p in ver] == [0, 1, 2]
    assert [bu(p).split(" · ")[1] for p in ver] == ["arka sağ köşe kolonu", "sağ yan kiriş", "arka kiriş"]
    mk = sirali(S["makas"])
    assert [p["o"] for p in mk] == list(range(17)) and [bu(p).split(" · ")[0] for p in mk] == MAKASLAR
