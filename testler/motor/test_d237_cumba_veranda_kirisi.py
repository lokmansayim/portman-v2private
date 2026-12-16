"""D-237 (BK-134, M-24; Lokman, 16 Aralık 2026 18:29:38 UTC): çapraz cumbalı evde veranda kirişi 37,5 cm içeride.

"bir kuralı işlemeni mühürlemeni istiyorum çapraz cumbalarda en son 85 m² deki gibi veranda profilini geri çekiyoruz". Kuralın kendisi
D-58'dir (Lokman, 5 Kasım 2026 11:00): ana çatı cumbanın baş makasının arkasından başlayınca (`ana_makas: cumba_makasindan`) verandanın
üstünde saçak kalmaz; veranda kirişi 30 cm saçak kalacak şekilde içeri alınır, kirişin duvara geldiği yere kolon konur.

Kural satırı `kurallar/prefabrik/veranda_kirisi.json`. Bu test kuralı taşıyan her evde koşar (D-183 madde 4) ve depodaki bütün prefabrik
İş Emri'lerini tarar: ana çatısı geri çekilen çapraz cumbalı her kayıt ya kurala uyar ya da kural dosyasının kapalı `eski_hal` listesindedir.
Motor'un kodu değişmez; 63 m² mihenk evinde çapraz cumba yoktur (taramada çıkmadığı da burada denetlenir).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from motor import cati_prefabrik as CP, geometry as G, prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "veranda_kirisi.json").read_text(encoding="utf-8"))
DEGER = KURAL["deger"]
ICERI = DEGER["kiris_dis_yuzu_iceride_cm"]
TASIYAN = sorted(KURAL["tasiyan_evler"])
ESKI = sorted(y for ad, liste in KURAL["eski_hal"].items() if ad != "aciklama" for y in liste)
TARANAN = ("is_emri/*.json", "is_emri/adaylar/*.json", "araclar/paket/girdi/*.json", "testler/motor/veri/*.json")
MIHENK = "araclar/paket/girdi/TK11_r02_rehber.json"
EPS = 1e-6


def _oku(yol: str) -> dict | None:
    try:
        ie = json.loads((KOK / yol).read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return ie if isinstance(ie, dict) and isinstance(ie.get("cati"), dict) and isinstance(ie.get("mahaller"), list) else None


def _govde_cumbasi(ie: dict) -> dict | None:
    """Ana çatıyı geri çeken çapraz cumba (`ana_makas: cumba_makasindan`); taşan verandanın cumbası (D-215) sayılmaz."""
    for u in ie["cati"].get("cumbalar") or []:
        if isinstance(u, dict) and "veranda" not in u and u.get("ana_makas") == "cumba_makasindan":
            return u
    return None


def _on_kenarlar(ie: dict):
    """(plan, cumba, cumbanın cephesine paralel ve cumbanın dışında kalan açık kenarların o cepheden uzaklığı). Kural yalnız ön cephede
    görüldü (Motor çerçevesinde y = 0); başka cephede cumba çıkarsa test durur, kural Lokman'a sorulur (K21)."""
    u = _govde_cumbasi(ie)
    plan = G.kur(copy.deepcopy(ie))
    assert u["cephe"] == "on", f"çapraz cumba {u['cephe']!r} cephesinde: D-237 yalnız ön cephede tanımlı, Lokman'a sorulur"
    bas, bit = float(u["bas_cm"]), float(u["bit_cm"])
    y = sorted({round(k[1], 3) for k in plan.acik_kenarlar
                if abs(k[1] - k[3]) < EPS and k[1] < ICERI + DEGER["sacak_cm"] and not (bas - EPS <= min(k[0], k[2]) and max(k[0], k[2]) <= bit + EPS)})
    return plan, u, y


def _tarama() -> dict[str, list[float]]:
    out = {}
    for desen in TARANAN:
        for p in sorted(KOK.glob(desen)):
            yol = p.relative_to(KOK).as_posix()
            ie = _oku(yol)
            if ie is None or _govde_cumbasi(ie) is None:
                continue
            try:
                _, _, y = _on_kenarlar(ie)
            except G.IsEmriHatasi:
                continue                          # Motor'un kurmadığı girdi (hata vakası) bu kuralın konusu değil
            if y:
                out[yol] = y
    return out


def test_kural_satiri():
    """Kural satırı tam: söz, durum, sayı, kod yeri, test; sayı Motor'un ana çatıyı geri çektiği ölçüden (7,5) + 30 cm saçak."""
    assert KURAL["sema"] == "portman.prefabrik_veranda_kirisi/1" and KURAL["durum"] == "onaylı"
    assert (KURAL["kural"], KURAL["is"], KURAL["muhur"]) == ("D-237", "BK-134", "M-24")
    assert (KOK / "KARARLAR" / "D-237.md").is_file() and (KOK / KURAL["test"]).is_file()
    assert len(KURAL["soz"]) == 2 and all("Lokman" in s for s in KURAL["soz"])
    assert DEGER == {"kiris_dis_yuzu_iceride_cm": 37.5, "sacak_cm": 30.0, "ana_cati_geri_cm": 7.5, "kolon_kesit_cm": [10.0, 10.0], "kolon_sayisi": 2}
    assert ICERI == DEGER["ana_cati_geri_cm"] + DEGER["sacak_cm"]
    assert not set(TASIYAN) & set(ESKI)
    for yol in TASIYAN + ESKI:
        assert (KOK / yol).is_file(), yol


def _tasiyanlar() -> list[str]:
    """Kural dosyasındaki onaylı örnekler + taramada kirişi içeride çıkan her yeni ev: test parçayı taşıyan bütün evlerde koşar."""
    return sorted(set(TASIYAN) | {y for y, v in _tarama().items() if v != [0.0]})


@pytest.mark.parametrize("yol", _tasiyanlar())
def test_tasiyan_evde_kiris_iceride(yol):
    """Kuralı taşıyan her evde: kirişin dış yüzü 37,5 cm içeride, önünde 30 cm saçak; kirişin duvara geldiği yerde ve köşede kolon; önündeki
    şerit bina dışı (girinti); çizimde kiriş (`girinti_kirisi`); listede iki kolon."""
    ie = _oku(yol)
    plan, u, y = _on_kenarlar(ie)
    assert y == [ICERI], (yol, y)
    assert float(ie["cati"]["sacak_cm"]) == DEGER["sacak_cm"]
    assert CP.ana_geri_cm(ie["cati"], plan) == DEGER["ana_cati_geri_cm"]
    # veranda mahali: çizimde kiriş anahtarı; ön kenarı kirişin çizgisinde
    ver = [m for m in ie["mahaller"] if m.get("girinti_kirisi")]
    assert len(ver) == 1, yol
    x0, y0, x1, _ = plan.mahaller[ver[0]["ad"]].poly.bounds
    assert y0 == ICERI
    # önündeki şerit bina dışı: cumbanın yanında kalan hiçbir mahal 37,5'in önüne geçmez
    bas, bit = float(u["bas_cm"]), float(u["bit_cm"])
    for ad, m in plan.mahaller.items():
        mx0, my0, mx1, _ = m.poly.bounds
        if mx0 >= bit - EPS or mx1 <= bas + EPS:
            assert my0 >= ICERI - EPS, (yol, ad, m.poly.bounds)
    # kolonlar: ikisi de kirişin çizgisinde, 10 × 10; biri kirişin duvara geldiği uçta, öteki köşe kolonu (PC-30)
    kx, ky = DEGER["kolon_kesit_cm"]
    kolon = sorted(d for d in plan.dikmeler if abs(d[1] - ICERI) < EPS)
    assert len(kolon) == DEGER["kolon_sayisi"] and all(abs(d[2] - d[0] - kx) < EPS and abs(d[3] - d[1] - ky) < EPS for d in kolon), (yol, kolon)
    assert abs(kolon[0][0] - x0) < EPS and abs(kolon[1][2] - x1) < EPS, (yol, kolon, (x0, x1))
    assert plan.kose_kolonlari == [kolon[1]], (yol, plan.kose_kolonlari)
    L = PL.is_emrinden(copy.deepcopy(ie))
    assert [s["adet"] for s in L["satirlar"] if s["kalem"].startswith("Özel kutu profil (kolon)")] == [DEGER["kolon_sayisi"]], yol


def test_depodaki_her_capraz_cumba_kayitli():
    """Ana çatısı geri çekilen çapraz cumbalı ve cumbanın cephesinde açık kenarı olan her İş Emri ya kuralı taşır (37,5) ya da kapalı
    `eski_hal` listesindedir. Yeni ev kurala uyar; uyan yeni ev listeye yazılmadan da `test_tasiyan_evde_kiris_iceride`'de koşar (D-183 madde 7; liste yalnız Lokman'ın kabulüyle değişir)."""
    t = _tarama()
    uyan = sorted(y for y, v in t.items() if v == [ICERI])
    uymayan = sorted(y for y, v in t.items() if v != [ICERI])
    assert set(TASIYAN) <= set(uyan), sorted(set(TASIYAN) - set(uyan))            # onaylı örnekler kuralı taşımayı sürdürür
    assert uymayan == ESKI, sorted(set(uymayan) ^ set(ESKI))
    assert all(t[y] == [0.0] for y in ESKI), {y: t[y] for y in ESKI if t[y] != [0.0]}


def test_mihenk_63_bu_kuralin_disinda():
    """63 m² mihenk evinde çapraz cumba yok: kural o eve dokunmaz, hedefleri (M-22, M-23) bu işle değişmez."""
    ie = _oku(MIHENK)
    assert ie is not None and not (ie["cati"].get("cumbalar") or [])
    assert MIHENK not in _tarama()
