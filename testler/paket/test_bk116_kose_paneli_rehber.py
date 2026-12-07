"""BK-116: Yakup Toyran 101 m² evinin montaj rehberi kurulur (çapraz cumba şerit çatıda, köşeyi dönen veranda paneli; D-209).

Hakem (D-183; Lokman, kart 6 Aralık 2026 05:23:32 UTC "Evet, bu hakemle yaz"):
- Neyle: onaylı kat planı ve Motor çatısı (girdi `araclar/paket/girdi/YT101_r01_rehber_taslak.json`; Motor girdisi BK-115), 63 m² evin
  mühürlü rehber kuralları (M-22), 53 m² evin veranda paneli (D-198).
- Hangi ölçüyle: rehberde 14 makas (10 + 2 + 2), 3 kubbe makası, 2 veranda paneli, 4 kolon; Motor'un listesiyle fark 0. Sayfa hatası 0.

Bu test hedef örnek DEĞİLDİR: rehber taslaktır, Lokman onaylamadı. Onaylanınca iz ayrı PR'da hedef olur (D-183 madde 4). Parça çakışması
ölçüsü bu testte yoktur: açık bulgu `docs/is_emirleri/BK-116.md` › "Bilinen sorunlar"dadır.
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "YT101_r01_rehber_taslak.json"


def test_girdi_rehber_anahtarlari():
    """Taslak `rehber` anahtarlarıyla ve tam oda adlarıyla gösterilir (71 m² evin dersi, 5 Aralık 2026)."""
    ie = json.loads(IE.read_text(encoding="utf-8"))
    r = ie["rehber"]
    assert r["oda_sirasi"] == ["YATAK ODASI 1", "WC", "YATAK ODASI 2", "YATAK ODASI 3", "HOL", "MUTFAK", "SALON"]
    assert {m["ad"] for m in ie["mahaller"]} >= set(r["oda_sirasi"]) and not any("Y.ODASI" in m["ad"] for m in ie["mahaller"])
    assert r["kubbe"] == "karkasli_pano"
    for k in ("kose_inisi", "panel_ustu_inis", "panel_deresi", "panel_damlaligi", "panel_yan_damlaligi", "panel_sacagi"):   # 53 m² evin kuralları
        assert k in r, k
    assert r["panel_damlaligi"] == "kisa_kol_duvarda"   # Lokman, 6 Aralık 2026 06:38:38 UTC; onay 07:30:05 UTC: 40 mm kol duvarda, 125 mm kol sacda
    mc = ie["cati"]["mahal_catilari"][0]
    # Lokman, 7 Aralık 2026 12:00:35 UTC: "bu boşluğu saçak omegasına değene kadar yukarı kaydır"; 12:18:50 UTC: "boşluk doğru" (panel 8 cm yukarı)
    assert (mc["tip"], mc["duvar_alti_cm"]) == ("kose_paneli", 12)


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehber_kurulur_ve_sayim_listeyle_ayni(tmp_path):
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["YT-01", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--tavan", "ters", "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "YT-01"
    html = klasor / "YT-01_montaj_rehberi.html"
    assert html.is_file(), (klasor / "YT-01_bilgi.md").read_text(encoding="utf-8")
    a = iz.al(html, tmp_path / "iz.json")
    assert a["hatalar"] == []
    ad = collections.Counter(p["ad"] for p in a["parts"])
    assert (ad["Makas (baş)"], ad["Makas (orta)"], ad["Cumba makası"]) == (2, 8, 5)           # ana çatı 10, sağ cumba 2, çapraz cumba 2 + 1 yavru (Lokman, kart 6 Aralık 2026 07:42:46 UTC)
    assert sum(v for k, v in ad.items() if k.startswith("Kubbe makası")) == 3
    assert ad["Özel kutu profil (kolon) 100 × 100"] == 4
    assert ad["Kutu profil (kiriş) 100 × 100"] == 4                                           # ön kiriş 2 parça, sağ kiriş, sol yan kiriş
    # köşe paneli: 2 panel; birinci panel gövdenin öne çıkan duvarının önünde kısa parçasıyla sürer (çizimde 3 parça)
    metin = html.read_text(encoding="utf-8")
    su, _ = json.JSONDecoder().raw_decode(metin[metin.index('"sundurma":[') + len('"sundurma":'):])
    # panel orijinal üretim çerçevesinin çubuklarıyla, makas adımında: ön 29 çubuk, sağ 17 çubuk (Lokman, 6 Aralık 2026 08:07:21 UTC
    # "doğrusu bu sen buna göre uydur"; 08:25:47 UTC köşe ucuna "tamam doğru")
    assert ad["Sundurma paneli (8 cm C)"] == 0 and ad["Veranda paneli iskeleti (8 cm C)"] == 2
    assert [len(q["cerceve"]["cubuklar"]) for q in su if q.get("cerceve")] == [29, 17]
    assert su[2]["cerceve"]["O"][0] == su[0]["cerceve"]["O"][0] + 761.0                         # sağ çerçeve ön çerçevenin dış köşedeki ucunda başlar
    assert len([q for q in su if not q.get("devam")]) == 2 and [bool(q.get("don")) for q in su] == [False, False, True]
    assert su[0]["kes"]["hat"] == su[2]["kes"]["hat"]                                          # iki kol aynı çapraz hatta birleşir
    assert abs(su[0]["alt_uc"] - su[2]["alt_uc"]) < 0.01                                       # saçak uçları aynı kotta
    # kubbe ön cephede, 63 m² evin onaylı parçalarıyla (Lokman, kart 6 Aralık 2026 06:20:10 UTC "63 m2 kubbesini ön cepheye çevir")
    assert (ad["Kubbeli kapama"], ad["Aşık (omega) · kubbe"], ad["OSB 11 mm · kubbe"], ad["Yaprak shingle (antrasit) · kubbe"]) == (3, 6, 3, 3)
    assert sum(v for k, v in ad.items() if k.startswith("Karkaslı özel pencere panosu") and "kubbe" in k) == 3
    assert ad["Ters mahya (dere içi)"] >= 1                                                    # çapraz cumbanın vadisi
