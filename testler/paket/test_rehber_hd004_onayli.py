"""71 m² 2+1 evin (disk arşivi HD-004) montaj rehberinin bütünü onaylı hedef örnektir (BK-113, D-210; D-28 madde 2 ve 3, D-183 madde 4).

Lokman, 6 Aralık 2026 05:37:19 UTC: "onaylıyorum". Rehber 20 adım ve bitmiş bina, 508 parçadır (D-224: 63 m² 508 parçanın düzeltmeleri bu evde de açık, Lokman kart 8 Aralık 2026
08:06:11 UTC "Onaylıyorum, böyle üretilsin"; önce D-216 ile 510, ondan önce 508). Kirişlerin üstündeki 2 saçak omegasının
kesiti D-211 ile yenilendi (Lokman, kart 6 Aralık 2026 08:11:22 UTC: "Sonra: ayaklı ve dudaklı kesit").

Hakem:
- Neyle: hedef sayfanın izi `rehber_hd004_71/iz.json` (kayıt aynı klasörde `README.md`).
- Hangi ölçüyle: komutun çıkardığı sayfanın izi hedef sayfanın iziyle aynıdır. Eşik: fark 0.

Girdi `araclar/paket/girdi/HD004_r01_rehber.json`. İz yalnız Lokman'ın onayıyla yeniden alınır (D-02).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "HD004_r01_rehber.json"
HEDEF = Path(__file__).with_name("rehber_hd004_71")
ISKELET, ASIK_C, OMEGA = "Veranda paneli iskeleti (8 cm C)", "Cumba aşık C'si", "100’lük saçak omegası"


def test_kayit():
    """Hedef örneğin kaydı (D-28 madde 2): girdi, komut, onayın sözü ve saati; sayfa hatası yok."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    assert (a["N"], a["parca"], len(a["parts"]), len(a["adimlar"]), a["hatalar"]) == (20, 508, 508, 21, [])
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ("6 Aralık 2026 05:37:19 UTC", "onaylıyorum", "araclar/paket/girdi/HD004_r01_rehber.json", "D-210",
              "5711b37c4082c11680e9f9acee38f2da5d2c1860050dbdcf962b4dd0060b18b5",
              "596cb733a56949f08af52a042ef1aca71de214dd6bac77902aa1299a8292dc41",
              "D-211", "08:11:22 UTC", "a7f4e5abe54bfc7d234be6fecaf5b4e5446ca9695d7c5365db8f9509d7664f41",
              "D-216", "7 Aralık 2026 11:13:04 UTC", "2286d116d6c1bac5725ec8200b437df0c2017fc7348f09fa4a32bb153db657f9",
              "D-224", "8 Aralık 2026 08:06:11 UTC", "04732d6dd87daf814b34dbf3da619e04d654da6a1269b23a5f87a8354eaaa3fa"):
        assert s in oku, s
    ie = json.loads(IE.read_text(encoding="utf-8"))
    assert ie["cati"]["mahal_catilari"][0]["duvar_alti_cm"] == 20
    r = ie["rehber"]
    assert (r["panel_iskeleti"], r["cumba_ic_ucu"], r["kiris_omegasi"], r["adim"]["veranda"]["aralik"]) == ("makas_adimi", "tek_c", "sacak", 0.8)
    assert r["surum"] == "D-212"                     # D-216: 63 m²'nin D-212 ve D-213 düzeltmeleri bu evde de açık
    assert (r["bas_makas_omegasi"], r["sacak_saci"], r["ic_bas_makas_omegasi"], r["osb_kalkan_ucu"], r["alin_ucu"], r["makas"],
            r["cati_birlesimi"]) == ("kulak_kesik_verandada", "omega_altinda", "yok", "tam", "catiya_gore", "sirayla",
                                     "kalkan_damlaligi")   # D-224: 63 m² 508 parçanın anahtarları
    assert r["adimsiz_oda"] == ["HOL"] and r["oda_sirasi"] == ["YATAK ODASI 1", "YATAK ODASI 2", "WC", "MUTFAK", "SALON"]


def test_onayli_parcalar_hedefte():
    """Lokman'ın 5 ve 6 Aralık 2026 sözleri (D-210): panelin çelik iskeleti ve cumbanın tek C'si makas adımında (9. adım); kirişlerin
    üstünde saçak omegası omega adımında (8. adım); kolon, ön kiriş ve yan kiriş 7. adımda; sağ yanda damlalık yok."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    ad = Counter(p["ad"] for p in a["parts"])
    assert (ad[ISKELET], ad[ASIK_C], ad["Sundurma paneli (8 cm C)"]) == (1, 1, 0)
    assert {p["s"] for p in a["parts"] if p["ad"] in (ISKELET, ASIK_C)} == {9}
    assert (ad["Makas (baş)"], ad["Makas (orta)"], ad["Cumba makası"]) == (2, 5, 1)
    bu = [dict(map(tuple, (r[:2] for r in p["satir"]))) for p in a["parts"]]
    om = [s["Bu parça"] for p, s in zip(a["parts"], bu) if p["ad"] == OMEGA and "kirişi" in s["Bu parça"]]
    assert len(om) == 2 and {p["s"] for p in a["parts"] if p["ad"] == OMEGA} == {8}
    assert sorted(p["ad"] for p in a["parts"] if p["s"] == 7) == ["Kutu profil (kiriş) 100 × 100"] * 4 + [
        "Özel kutu profil (kolon) 100 × 100"]                     # D-216: veranda ön ve yan kirişi + duvarsız sınırların 2 kirişi
    sinir = sorted(s["Bu parça"].split(" · ")[0] for p, s in zip(a["parts"], bu) if "duvarsız sınırın kirişi" in s.get("Bu parça", ""))
    assert sinir == ["hol ile mutfak arası", "salon ile mutfak arası"]
    assert ad["Z damlalık"] == 4 and not any("sağ yan" in s["Bu parça"] for p, s in zip(a["parts"], bu) if p["ad"] == "Z damlalık")
    # D-224 (Lokman, 8 Aralık 2026 07:51:46 UTC: "cumba çatısı ile ana çatının birleştiği yerede damlalık gelmesi gerekiyor"): 63 m²'deki gibi
    kz = [(p["s"], s["Bu parça"]) for p, s in zip(a["parts"], bu) if p["ad"] == "Z damlalık" and "kalkanının duvarı boyunca" in s["Bu parça"]]
    assert kz == [(17, "ön cumba sağ yüzü · 1. parça · 210 cm, ana çatı ön kalkanının duvarı boyunca")]
    p9 = a["adimlar"][9]["p"]
    assert "tek C profil" in p9 and "betopanı yoktur" in p9 and "çelik iskeleti" in p9


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehberin_butunu_onayli_ornek(tmp_path):
    """Komut (`python -m araclar.paket HD-04 <çıktı> --is-emri araclar/paket/girdi/HD004_r01_rehber.json`) sayfayı yazar; sayfanın izi
    Lokman'ın onayladığı sayfanın iziyle aynıdır (D-210)."""
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["HD-04", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "HD-04"
    html = klasor / "HD-04_montaj_rehberi.html"
    assert html.is_file(), (klasor / "HD-04_bilgi.md").read_text(encoding="utf-8")
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    b = iz.al(html, tmp_path / "iz.json")
    assert a["hatalar"] == [] and b["hatalar"] == []
    for k in ("N", "liste", "ilerleme", "parca"):
        assert a[k] == b[k], k
    fark = [(i, {k: (x[k], y.get(k)) for k in x if x[k] != y.get(k)}) for i, (x, y) in enumerate(zip(a["parts"], b["parts"])) if x != y]
    assert not fark, f"{len(fark)} parça farklı; ilk: {fark[:3]}"
    fark = [(x["i"], k) for x, y in zip(a["adimlar"], b["adimlar"]) for k in x if x[k] != y.get(k)]
    assert not fark, f"adımlarda fark: {fark[:10]}"
    assert a == b                                        # izin bütünü
