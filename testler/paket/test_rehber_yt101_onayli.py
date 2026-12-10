"""Yakup Toyran 101 m² evin montaj rehberinin bütünü onaylı hedef örnektir (BK-116, D-229; D-28 madde 2 ve 3, D-183 madde 4).

Lokman, kart 8 Aralık 2026 11:32:49 UTC, soru "Yakup Toyran 101 m2 montaj rehberinin tamamını onaylıyor musunuz?": "Onaylıyorum".
Rehber 23 adım ve bitmiş bina, 603 parçadır. Veranda panelinde panel sıfır saçak sacı ve sundurma yan kapama vardır (Lokman 8 Aralık
2026 09:50:25, 10:32:33, 10:58:15 UTC; parça onayı 11:32:09 UTC "onaylıyorum").

Hakem:
- Neyle: hedef sayfanın izi `rehber_yt101/iz.json` (kayıt aynı klasörde `README.md`).
- Hangi ölçüyle: komutun çıkardığı sayfanın izi hedef sayfanın iziyle aynıdır. Eşik: fark 0.

Girdi `araclar/paket/girdi/YT101_r01_rehber.json`. İz yalnız Lokman'ın onayıyla yeniden alınır (D-02).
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

IE = KOK / "araclar" / "paket" / "girdi" / "YT101_r01_rehber.json"
HEDEF = Path(__file__).with_name("rehber_yt101")
SIFIR, YAN = "Panel sıfır saçak sacı", "Sundurma yan kapama"
SHA = "344465758f2ab7afeb9c5aa51dcc8d9f365f44e424b8dad9e1ed8dfc6ef0c15c"
SHA_D231 = "720d6f0f59588765d6adde97f5043d05fdd541eaedad456c117fe982d7c8c6da"   # D-231: dere alın sacının önünde
SHA_D232 = "6ac29db688c8cf1f514f7dc174d208d8e41cbf8995ac818b25dc1f133539b541"   # D-232: liste veranda sacları rehberdeki adlarla


def _satir(p):
    return dict(map(tuple, (r[:2] for r in p["satir"])))


def test_kayit():
    """Hedef örneğin kaydı (D-28 madde 2): girdi, komut, onayın sözü ve saati; sayfa hatası yok."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    assert (a["N"], a["parca"], len(a["parts"]), len(a["adimlar"]), a["hatalar"]) == (23, 603, 603, 24, [])
    oku = (HEDEF / "README.md").read_text(encoding="utf-8")
    for s in ("8 Aralık 2026 11:32:49 UTC", "Onaylıyorum", "araclar/paket/girdi/YT101_r01_rehber.json", "D-229", "--tavan ters", SHA,
              "D-231", "16:38:57", SHA_D231, "D-232", "22:13:00", SHA_D232):
        assert s in oku, s
    karar = (KOK / "KARARLAR" / "D-229.md").read_text(encoding="utf-8")
    for s in ("11:32:49", "Onaylıyorum", "10:58:15", "değip kalmalı", SHA):
        assert s in karar, s
    r = json.loads(IE.read_text(encoding="utf-8"))["rehber"]
    assert (r["panel_kenar_saci"], r["kiris_omegasi"], r["surum"], r["kubbe"]) == ("sundurma_saclari", "sacak", "D-212", "karkasli_pano")
    assert r["kose_deresi"] == "alin_onunde"         # D-231 (Lokman, kart 8 Aralık 2026 16:38:57 UTC)


def test_onayli_parcalar_hedefte():
    """Lokman'ın 8 Aralık 2026 sözleri (D-229): veranda panelinin derenin geldiği kenarında 7 panel sıfır saçak sacı, hadvenin geldiği
    açık yanlarda 2 sundurma yan kapama; ikisi de veranda paneli adımında. Bu binada sundurma alın kapama yoktur."""
    a = json.loads((HEDEF / "iz.json").read_text(encoding="utf-8"))
    ad = Counter(p["ad"] for p in a["parts"])
    assert (ad[SIFIR], ad[YAN]) == (7, 2)
    assert {p["s"] for p in a["parts"] if p["ad"] in (SIFIR, YAN)} == {22}
    assert not any("alın kapama" in p["ad"].lower() for p in a["parts"])
    assert (ad["Makas (baş)"], ad["Makas (orta)"], ad["Cumba makası"]) == (2, 8, 5)
    sifir = [_satir(p) for p in a["parts"] if p["ad"] == SIFIR]
    assert all("dış kulağının içine" in s["Montaj"] and "içine geçmez" in s["Montaj"] for s in sifir)
    p22 = a["adimlar"][22]["p"]
    assert "panel sıfır saçak sacını" in p22 and "sundurma yan kapama" in p22
    # D-232 (Lokman, kart 8 Aralık 2026 22:13:00 UTC "Üçü de tablodaki gibi (öneri)"): kimlik kartı listeyi rehberdeki adlarla okur
    liste = {p["ad"]: _satir(p)["Liste"] for p in a["parts"] if p["ad"] in (SIFIR, YAN, "Düz mahya (kırma hattı)")}
    assert liste == {SIFIR: "Panel sıfır saçak sacı L 2500 · 6 adet", YAN: "Sundurma yan kapama L 2500 · 2 adet",
                     "Düz mahya (kırma hattı)": "Düz mahya (kırma hattı) L 2800 · 1 adet"}


def test_liste_veranda_saclari():
    """D-232 (Lokman, kart 8 Aralık 2026 22:13:00 UTC "Üçü de tablodaki gibi (öneri)"): yükleme listesinde veranda panelinin kenar sacları
    rehberdeki adlarla; köşe çaprazı yan sayılmaz, orada bir düz mahya. Eski adlar bu evin listesinde yok."""
    from motor import prefabrik_liste as P
    L = P.is_emrinden(json.loads(IE.read_text(encoding="utf-8")), ozellikler={"Tavan": "Ters"})
    s = {x["kalem"]: (x["olcu"], x["adet"]) for x in L["satirlar"]}
    assert (s[SIFIR], s[YAN], s["Düz mahya (kırma hattı)"]) == (("L 2500", 6), ("L 2500", 2), ("L 2800", 1))
    assert "Özel büküm saçak sacı" not in s and "Sundurma kapama" not in s


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_rehberin_butunu_onayli_ornek(tmp_path):
    """Komut (`python -m araclar.paket YT-01 <çıktı> --is-emri araclar/paket/girdi/YT101_r01_rehber.json --tavan ters`) sayfayı yazar;
    sayfanın izi Lokman'ın onayladığı sayfanın iziyle aynıdır (D-229)."""
    from motor import geometry as G
    from araclar.paket import uret
    try:
        assert uret.main(["YT-01", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--tavan", "ters",
                          "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})                               # lento modül durumudur (BK-23): öteki testlere sızmaz
    klasor = tmp_path / "Modeller" / "prefabrik" / "YT-01"
    html = klasor / "YT-01_montaj_rehberi.html"
    assert html.is_file(), (klasor / "YT-01_bilgi.md").read_text(encoding="utf-8")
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
