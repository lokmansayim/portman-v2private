"""BK-118, D-213: Z damlalık vadi yanında basamak yapmaz; 63 m² evde çatı kaplaması adımı sonraki adımlarda solmaz.

Hakem (D-183): Lokman'ın 6 Aralık 2026 18:11:58 UTC "şuan doğru" dediği resimler ve 18:12:19 UTC kartıyla yeniden dondurulan onaylı örnek
(`testler/paket/rehber_tk11_63_onayli/iz.json`). Biçimin kendisini onaylı örneğin izi tutar (`test_rehber_tk11_onayli.py`), damlalık ile
trapez sacın birbirine girmediğini birleşim hakemi (`test_rehber_tk11_birlesim.py › test_k3_cakisma_yok`), rengi `test_rehber_renk.py`.
Bu dosya kural satırlarını ve kodun kural yerlerini sınar."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
JS = (KOK / "araclar/paket/rehber/sahne.js").read_text(encoding="utf-8")


def test_kural_satirlari():
    sac = json.loads((KOK / "kurallar/rehber/sac_parcalari.json").read_text(encoding="utf-8"))["parcalar"]["damlalik_vadide"]
    assert sac["durum"] == "lokman" and "veranda ve cumba üstündeki damlalıkta kırılma var" in sac["kaynak"] and "şuan doğru" in sac["kaynak"]
    renk = json.loads((KOK / "kurallar/rehber/renkler.json").read_text(encoding="utf-8"))["soluk"]
    assert renk["deger"] == 0.72                                              # soluk oranı değişmedi (D-197)
    s = renk["solmayan_adim"]
    assert s["adim"] == "hepsi" and s["durum"] == "lokman" and "19 ve 20. adımda çatı renkli kalsın" in s["kaynak"]
    assert "geçmiş adımdaki malzemeler yeniden renksizleşmesin" in s["kaynak"] and "18:29:43" in s["kaynak"]


def test_sahne_damlaligi_egimle_yukseltir():
    """Damlalık (`vadiBindir` mod yok): düz kopya `dO`'da biter, `dO`…`dK` bandında eğik kopya; ikisi de hadvenin eni kadar erken başlar."""
    assert "const HDV = mod ? 0 : 8, dK = VK.dK + HDV, dO = VK.dO + HDV;" in JS
    assert "c.material.clippingPlanes = [vadiDuzlem(Y, dO).negate(), ic[1], ic[2], ic[3]];" in JS          # düz kopya dO'da biter
    assert "r.material.clippingPlanes = [ic[0], vadiDuzlem(Y, dO), ic[2], ic[3]];" in JS                   # eğik kopya dO…dK
    assert "A = VK.YUK / Y.R.cos / 100 / (dK - dO)" in JS                                                  # dK'da 0, dO'da tam yükselme: basamak yok
    assert "if (renderer) renderer.localClippingEnabled = true;" in JS                                     # ekran kartı olmayan tarayıcıda sayfa durmaz


def test_sahne_gecmis_adim_solmaz_yalniz_d212():
    assert "const sol = D.soluk && cur > 0 && s < cur && !D212;" in JS                                     # anahtarsız evde önceki adım solar (D-197)
    assert "const D212 = !!D.d212;" in JS                                                                  # anahtarı yazmayan evde renk kuralı aynı


# ---- veranda duvarında tavan omegası yok; iç kirişler rehberde (Lokman, 6 Aralık 2026 18:19:56 ve 18:20:55 UTC) ----
IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"


@pytest.fixture(scope="module")
def veri63(tmp_path_factory):
    """63 m² rehberin sayfa verisi, resmî komutla (D-28)."""
    k = tmp_path_factory.mktemp("bk118")
    r = subprocess.run([sys.executable, "-m", "araclar.paket", "TK-11", str(k / "c"), "--is-emri", str(IE), "--tavan", "ters"],
                       cwd=KOK, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    html = next((k / "c").rglob("*_montaj_rehberi.html")).read_text(encoding="utf-8")
    return json.loads(re.search(r'<script type="application/json" id="pafta">(.*?)</script>', html, re.S).group(1).replace("<\\/", "</"))


def test_kural_satirlari_omega_ve_kiris():
    P = json.loads((KOK / "kurallar/rehber/sac_parcalari.json").read_text(encoding="utf-8"))["parcalar"]
    a, b = P["tavan_omegasi_duvar_omegasinda"], P["ic_kiris"]
    assert a["durum"] == b["durum"] == "lokman"
    assert "iç içe geçmiş bir omega" in a["kaynak"] and "18:19:56" in a["kaynak"]
    assert "yaşam alanın tam ortasında profil var onuda göstermemiz lazım" in b["kaynak"] and "18:20:55" in b["kaynak"]
    assert "bu profili duvarın sıfırına al" in b["kaynak"] and "6. adımda veranda paneli ile beraber koy" in b["kaynak"]


def test_duvar_omegasinin_izinde_tavan_omegasi_yok(veri63):
    """100'lük duvar omegasının (açık mahale bakan dış duvar) izine düşen tavan omegası hattı çizilmez; iz ölçüsü kural tablosundan."""
    P = json.loads((KOK / "kurallar/rehber/sac_parcalari.json").read_text(encoding="utf-8"))["parcalar"]
    iz = P["duvar_omegasi_100"]["deger"]["ust_mm"] / 20 + P["omega_uclari"]["deger"]["ayak_mm"] / 10
    duvar = [s for s in veri63["omega_duvar"] if s["tur"] == "duvar"]
    assert len(duvar) >= 2 and len(veri63["omega"]) == 39                     # 6 Aralık 2026 18:19'a kadar 41 (veranda duvarında 2 parça)
    for o in veri63["omega"]:
        for s in duvar:
            ayni_yon = (s["o"] == "v") == (o["yon"] == "y")
            ust_uste = ayni_yon and abs(s["perp"] - o["konum"]) <= iz and min(s["a1"], o["son"]) - max(s["a0"], o["bas"]) > 0
            assert not ust_uste, (o, s)


def test_ic_kirisler_listeden_ve_plandan(veri63):
    """İki iç kiriş: yer ve boy listenin ve ön onay planının okuduğu işlevlerden; tavan omegası kirişin içinden geçmez; liste satırı var."""
    from motor import geometry as G
    from motor import prefabrik_liste as PL
    from motor import tavan_kirisi as TK
    ie = json.loads(IE.read_text(encoding="utf-8"))
    plan = G.kur(ie)
    tk, sinir = TK.bul(plan, ie)["kirisler"], PL.ic_kiris_hatlari(plan)
    K = veri63["ic_kirisler"]
    assert len(tk) == 1 and len(sinir) == 1 and [k["tur"] for k in K] == ["tavan", "sinir"]
    c, (a, b) = tk[0]["eksen_cm"], tk[0]["uclar_cm"]
    assert K[0]["rect"] == pytest.approx([a, c - 5, b, c + 5], abs=0.05) and tk[0]["yon"] == "x"
    x0, y0, x1, y1 = sinir[0]
    r = K[1]["rect"]
    # sınır kirişi devam ettiği duvarın sıfırında (Lokman, 6 Aralık 2026 18:40:34 UTC): yaşama alanı yüzü duvarın yüzüyle (sınır çizgisi) aynı
    duvar = next(d for d in plan.duvarlar if d.yon == "y" and abs(abs(x0 - d.c) - d.h) < 0.1 and abs(d.a0 - y1) < 0.1)
    assert x0 == x1 == pytest.approx(duvar.c + duvar.h) and r[2] == pytest.approx(x0, abs=0.05) and r[0] == pytest.approx(x0 - 10, abs=0.05)
    assert r[1] == pytest.approx(y0 + 3, abs=0.05) and r[3] == pytest.approx(y1 - 3, abs=0.05)   # uçlar 60'lık iç duvarların yüzünde
    t = K[0]["rect"]
    assert not (r[0] < t[2] - 0.05 and t[0] < r[2] - 0.05 and r[1] < t[3] - 0.05 and t[1] < r[3] - 0.05)   # iki kiriş birbirine girmez
    assert all("Kutu profil (kiriş)" in k["liste"] and "satırı yok" not in k["liste"] for k in K)
    for o in veri63["omega"]:                                                  # tavan omegası kirişin yüzünde biter
        for k in K:
            t = k["rect"]
            (p0, p1), (u0, u1) = ((t[1], t[3]), (t[0], t[2])) if o["yon"] == "x" else ((t[0], t[2]), (t[1], t[3]))
            assert not (p0 - 5.5 < o["konum"] < p1 + 5.5 and min(o["son"], u1) - max(o["bas"], u0) > 0.05), (o, k)


def test_anahtarsiz_evde_ic_kiris_ve_duvar_kurali_yok():
    """Kural yalnız `rehber.surum` anahtarıyla açılır (D-212 kapsam sözü): kod yolları D212 koşulundadır."""
    PY = (KOK / "araclar/paket/rehber/veri.py").read_text(encoding="utf-8")
    assert 'IC_KIRIS = []\n    if D212:\n        omega, _n = SS.tavan_omegasi_sacakta(omega, omega_duvar, _r, turler=("duvar",))' in PY
    assert '**({"ic_kirisler": IC_KIRIS} if IC_KIRIS else {}),' in PY


def test_kural_satiri_osb_dizilimi():
    """OSB levhası 122 × 244 cm, nem bariyeri 150 cm şerit (Lokman, 6 Aralık 2026 18:57:28 UTC)."""
    K = json.loads((KOK / "kurallar/rehber/sac_parcalari.json").read_text(encoding="utf-8"))["parcalar"]["osb_dizilimi"]
    assert K["deger"]["levha_en_cm"] == 122 and K["deger"]["levha_boy_cm"] == 244 and K["deger"]["nem_rulo_en_cm"] == 150
    assert "18:57:28" in json.dumps(K, ensure_ascii=False)


def test_sahne_osb_levha_levha_yalniz_d212():
    """Levha levha OSB ve serilen nem bariyeri yalnız anahtarlı evde; anahtarsız evde her yüzde tek levha kalır."""
    assert "if (D212) { OSBY.push([Y, YP]); return; }" in JS
    assert "byStep[AD.osb].push(...parts.slice(n0)); timing[AD.osb] = zamanla(byStep[AD.osb], AD.osb);" in JS
    assert "serme2: { sr, rp, rc, L: Lk" in JS
    assert "K.levha_en_cm" in JS and "K.nem_rulo_en_cm" in JS      # ölçüler kural tablosundan


def test_veri_osb_adiminin_yazisi(veri63):
    adim = next(a for a in veri63["adimlar"] if a.get("t") == "OSB ve nem bariyeri")
    assert any("122 × 244" in str(r) and "sırayla" in str(r) for r in adim["rows"])
    assert veri63["sac"]["osb_dizilimi"]["levha_boy_cm"] == 244
