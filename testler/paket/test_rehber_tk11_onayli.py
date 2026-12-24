"""63 m² tek evin (TK-11) montaj rehberinin bütünü onaylı hedef örnektir (BK-104, D-196; BK-109, D-200; D-28 madde 2 ve 3, D-183
madde 4).

Lokman, 5 Aralık 2026 09:20:15 UTC: "hepsini onaylıyorum mühürle" (D-200; kayıt `rehber_tk11_63_onayli/README.md`). Rehber 20 adım ve bitmiş bina, 468 parçadır:
sac parçaları sac malzeme dosyasındaki kesitlerle ve Lokman'ın 2, 3, 4 ve 5 Aralık 2026 sözleriyle (`kurallar/rehber/sac_parcalari.json`);
kubbe (M-21; saçağında kubbeli kapama), verandanın saçak sacı ve deresi (D-187), çatı birleşimleri (D-189), metal tahta, kubbe çatısının
Z damlalığı ve mastiği. Önceki onaylar: 4 Aralık 2026 14:02:48 UTC "onaylıyorum" (on birinci taslak, 469 parça); 1 Aralık 2026 15:41:50
UTC "onaylıyorum" (D-196; `main` `eb6f820f`, 462 parça). Hedef D-02 ile yeniden alındı; gerekçe `docs/is_emirleri/BK-109.md` › "Değişen
test vakaları" ve "5 Aralık 2026 sabah".

Hakem:
- Neyle: onaylanan sayfanın izi `rehber_tk11_63_onayli/iz.json` (kayıt aynı klasörde `README.md`).
- Hangi ölçüyle: komutun çıkardığı sayfanın izi onaylanan sayfanın iziyle aynıdır (adım sayısı, liste, parça sayısı; her parçanın adımı,
  sırası, kartı, yazısı ve köşeleri; adımların metni, satırları ve kamerası). Eşik: fark 0.

Girdi `araclar/paket/girdi/TK11_r02_rehber.json`. 27 Kasım'ın onaylı örneği (D-160; girdi `TK11_r02_cati.json`; D-200'den beri 430 parça,
önce 429) ayrı hedeftir (`test_rehber_tk11_63.py`). İz yalnız Lokman'ın onayıyla yeniden alınır (D-02).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket.rehber import iz  # noqa: E402

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
HEDEF = Path(__file__).with_name("rehber_tk11_63_onayli")
ESKI_HEDEF = Path(__file__).with_name("rehber_tk11_63") / "iz.json"          # D-160: eski girdinin izi; bu işte değişmez


def test_kayit():
    """Hedef örneğin kaydı (D-28 madde 2): girdi, komut, onayın sözü ve saati, onaylanan dosyanın özeti. Onaylanan sayfa 20 adım ve
    bitmiş bina, 468 parçadır; sayfa hatası yoktur. Önceki onaylar (D-196, 462 parça; 4 Aralık, 469 parça) kayıtta "Önceki onaylar"
    satırında durur."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    assert (a["N"], a["parca"], len(a["parts"]), len(a["adimlar"]), a["hatalar"]) == (20, 510, 510, 21, [])   # BK-164 (D-274): 508 → 510, 5. ve 6. dere inişi; BK-125 (D-220): 510 → 508, içteki baş makas omegası yok; BK-117 (D-212): 468 → 464; BK-118 (D-213): 464 → 510, OSB levhaları ve nem şeritleri ayrı parça (kayıt › Yeniden alınışlar; Lokman 6 Aralık 2026 19:53:26 UTC)
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ('5 Aralık 2026 09:20:15 UTC', '"hepsini onaylıyorum mühürle"', 'cmsg_01UAFvcnfVuTR1wfFux5fQPPUUS8jwjZnaw5FvDuZ1Evpq', "araclar/paket/girdi/TK11_r02_rehber.json",
              "--tavan ters", "fba0c489", "dc137a8f6a88efaec64dc6b0369108666622bb30f8849e4c6e00c8c7d4638a36", "D-200",
              '1 Aralık 2026 15:41:50 UTC', "eb6f820f", "D-196",
              '6 Aralık 2026 12:47:34 UTC', '"Evet, yeniden dondur"', "D-212", "80e2a5d1", "790ea032fb008bb5a66afb79e876fef59e47e9f05f1ca66557035b704af2366f",
              '6 Aralık 2026 18:12:19 UTC', '"Evet, aç ve yeniden dondur"', "D-213", "770fa3fcfcb4fd1c257f7f7fccd86173aaeaaff38d98be25973d080f8b5fac91",
              '6 Aralık 2026 19:53:26 UTC', '"Evet, doğru; dondur"', "a7163e03700ff55942fee61a23fc5bfa2ad191d2583e6b77e73cafe8c89e2923",
              '8 Aralık 2026 04:51:04 UTC', '"Evet, bağla"', "D-222", "45c3c6635c17e2e29d9396bea090366669e5f155babd561c1f5c471b072e971d",
              '19 Aralık 2026 05:43:37 UTC', '"bunu onaylıyorum"', "D-255", "a8feffc8ebf5527ed1a0f74ba976b08aa837e4cc0e051612bf75bf67957742a8",
              '19 Aralık 2026 06:30:33 UTC', '"Doğru, koda al ve mührü aç"', "D-257", "e674633e6c0a6884c74aa89e271f78d10b789c9c8a65fd280460f1a356f5059a",
              '19 Aralık 2026 06:28:25 UTC', '"süper onaylıyorum"', "cmsg_01UAFvcnfVuTR1wfFux5fQPPXny1hZR7jj5oG1kc9wMdYB", "D-256", "c89aca3477dfb3785372496974f3e999a08ca848b256bc1c80266b3a78d16310",
              '20 Aralık 2026 07:23:35 UTC', '"Doğru, koda al ve canlıya kur"', "cmsg_01UAFvcnfVuTR1wfFux5fQPP3WUfC3zRxLZAXz1WDZFFXy", "D-267", "933fd8e8a1cac854471a0994d651fcde461f0f9fe137277b6320b0d4e79426b6",
              '24 Aralık 2026 05:35:09 UTC', '"Doğru, 6 inişle mühürle"', "cmsg_01UAFvcnfVuTR1wfFux5fQPP9JMg7QdN4yfB1NXCEx6i3U", "D-274", "4fcd62439a3c10533ea62ccd0fd3233c6fa1fad25291d69bd2535c49c43d2990"):                       # son satır: önceki onay kayıtta durur
        assert s in oku, s
    ie = json.loads(IE.read_text(encoding="utf-8"))
    assert ie["rehber"]["cati_birlesimi"] == "standart"
    eski = json.loads(ESKI_HEDEF.read_text(encoding="utf-8"))                # eski hedef ayrı dosyadır; bu hedef onun yerine geçmez
    assert (eski["N"], eski["parca"]) == (20, 430)                            # D-200'e kadar 429 (`rehber_tk11_63/README.md` › Yeniden alınışlar)


def test_onayli_parcalar_hedefte():
    """Onaylanan sayfada rehberin 28 Kasım–5 Aralık parçaları vardır: "Ters mahya" adımında (17. adım) tek parça ters mahya ve iki
    metal tahta; kırma hattında düz mahya; kalkan duvarı boyunca ve kubbe çatısının düz duvar kenarında Z damlalık ve mastik (D-189;
    Lokman, 2.12.2026 17:27:48, 20:33:19, 21:15:01; D-200). Kubbenin saçağında 3 kubbeli kapama, aşık adımında (13. adım); kubbe saçak
    sacı yok (Lokman, 4.12.2026 22:00:15; eskize 5.12.2026 08:24:01 "onaylıyorum")."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    ad = [p["ad"] for p in a["parts"]]
    assert (ad.count("Ters mahya (dere içi)"), ad.count("Düz mahya (kırma hattı)"), ad.count("Z damlalık"), ad.count("Silikonize mastik")) == (1, 1, 5, 4)
    assert ad.count("Metal tahta") == 2
    assert {p["s"] for p in a["parts"] if p["ad"] in ("Ters mahya (dere içi)", "Metal tahta")} == {17}
    assert (ad.count("Kubbeli kapama"), ad.count("Kubbe saçak sacı (antrasit)")) == (3, 0)
    assert {p["s"] for p in a["parts"] if p["ad"] == "Kubbeli kapama"} == {13}
    assert {p["s"] for p in a["parts"] if p["ad"] in ("Düz mahya (kırma hattı)", "Z damlalık", "Silikonize mastik")} == {18}
    assert '<span>Ters mahya</span>' in a["liste"]


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehberin_butunu_onayli_ornek(tmp_path):
    """Komut (`python -m araclar.paket TK-11 <çıktı> --is-emri araclar/paket/girdi/TK11_r02_rehber.json --tavan ters`) sayfayı yazar;
    sayfanın izi Lokman'ın onayladığı sayfanın iziyle aynıdır (5 Aralık 2026 09:20:15 UTC "hepsini onaylıyorum mühürle"; D-200)."""
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["TK-11", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--tavan", "ters", "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "TK-11"
    html = klasor / "TK-11_montaj_rehberi.html"
    assert html.is_file(), (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")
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
