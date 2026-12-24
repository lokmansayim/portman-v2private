"""BK-128 (D-223) · Montaj paftası rehberin parçalarından: her montaj adımına bir A3 sayfa.

Lokman, 8 Aralık 2026 07:08:22 UTC, kart "Evet, bu biçimde" (soru: "Montaj paftası rehberden bu biçimde, her adıma bir sayfa olarak mı
üretilsin?").

Hakem:
- Neyle: mihenk taşı 63 m² evin onaylı rehber izi `rehber_tk11_63_onayli/iz.json` (510 parça; M-22, D-274).
- Hangi ölçüyle: sayfa sayısı rehberin adım sayısı (20); her sayfanın tablosundaki (kart, parça, adet) satırları izdeki o adımın (kod, ad)
  sayımıyla aynı; sayfanın yazısında adım numarası ve "Bu adımda N parça". Eşik: fark 0. Aynı IFC'den iki koşu bayt bayt aynı PDF.

Konu konu pafta (Lokman, 8 Aralık 2026 07:25:22 UTC kart "Konu konu, adım sayfaları da kalsın"; makas ve dere eskizine 07:27:26 UTC
"Evet Uygundur bu eskiz"): rehberin her parçası tam olarak bir konu sayfasında (510); her konu sayfasının (kart, parça) sayımı izdeki o
sayfanın adımlarıyla aynı; makas sayfasında 17 makas (MK01–MK17); planın dış ölçüsü 763 × 835,75. Eşik: fark 0; belirlenimli.
DXF (Lokman 07:54:45 UTC "… DXF olarak aynı mühendisinki gibi montaj paftası üret …"): konu sayfasının katmanında rehberin her parçası bir
kapalı çoklu çizgi (510); birim cm; MK01–MK17 yazıları; dış ölçü 763 ve 835,75; aynı girdi aynı bayt (karma tohumu farklı iki süreçte).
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

IE = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"
HEDEF = Path(__file__).with_name("rehber_tk11_63_onayli") / "iz.json"

pytest.importorskip("ifcopenshell")


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
def test_63m2_pafta_rehberle_adim_adim(tmp_path):
    from motor import geometry as G
    from araclar.paket import uret
    from araclar.paket.rehber import pafta as RP
    try:
        assert uret.main(["TK-11", str(tmp_path / "Modeller"), "--is-emri", str(IE), "--tavan", "ters", "--glb",
                          "--gecici", str(tmp_path / "gecici")]) == 0
    finally:
        G.lento_ayarla({})
    klasor = tmp_path / "Modeller" / "prefabrik" / "TK-11"
    pdf = klasor / "TK-11_rehber_paftasi.pdf"
    assert pdf.is_file(), (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")
    a = json.loads(HEDEF.read_text(encoding="utf-8"))
    beklenen = {s: Counter((p.get("kod") or "", p["ad"]) for p in a["parts"] if p["s"] == s) for s in {p["s"] for p in a["parts"]}}
    assert sorted(beklenen) == list(range(1, a["N"] + 1))
    # sayfanın verisi (üreten kodun özeti) izle aynı
    oz = RP.yaz(klasor / "TK-11_rehber_modeli.ifc", tmp_path / "ikinci.pdf", "TK-11")
    assert oz["sayfa"] == a["N"] == 20 and oz["parca"] == 510
    for x in oz["adimlar"]:
        assert Counter({(k, ad): n for k, ad, n in x["satir"]}) == beklenen[x["adim"]], x["adim"]
    # PDF'in kendisi: 20 sayfa, her sayfada adım numarası, parça sayısı ve tablodaki her satır
    import fitz
    with fitz.open(pdf) as d:
        assert d.page_count == 20
        for i, s in enumerate(d, 1):
            t = s.get_text()
            assert f"Adım {i} / 20" in t and f"Bu adımda {sum(beklenen[i].values())} parça" in t, i
            for (kod, ad), n in beklenen[i].items():
                assert (kod or "kart yok") in t, (i, kod)
            assert round(s.rect.width / 72 * 25.4) == 420 and round(s.rect.height / 72 * 25.4) == 297      # A3 yatay
    # belirlenimli: aynı IFC'den aynı başlıkla aynı bayt
    RP.yaz(klasor / "TK-11_rehber_modeli.ifc", tmp_path / "ucuncu.pdf", "TK-11")
    assert (tmp_path / "ikinci.pdf").read_bytes() == (tmp_path / "ucuncu.pdf").read_bytes()
    assert "Rehber paftası (BK-128, D-223): 20 sayfa, 510 parça" in (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")

    # konu konu pafta
    from araclar.paket.rehber import konu_pafta as RK
    konu = klasor / "TK-11_rehber_konu_paftasi.pdf"
    assert konu.is_file()
    ko = RK.yaz(klasor / "TK-11_rehber_modeli.ifc", tmp_path / "konu1.pdf", "TK-11")
    assert ko["sayfa"] == len(RK.SAYFALAR) == 10 and ko["parca"] == 510
    adimlar = [s for x in RK.SAYFALAR for s in x[1]]
    assert sorted(adimlar) == list(range(1, a["N"] + 1))                    # her adım tam olarak bir sayfada
    for x in ko["sayfalar"]:
        c = Counter()
        for k, ad, _b, n in x["satir"]:
            c[(k, ad)] += n
        assert c == sum((beklenen[s] for s in x["adimlar"]), Counter()), x["ad"]
    with fitz.open(konu) as d:
        assert d.page_count == 10
        for i, (s, x) in enumerate(zip(d, ko["sayfalar"]), 1):
            t = s.get_text()
            assert f"MONTAJ PAFTASI {i} / 10 · {x['ad']}" in t and f"Bu sayfada {x['parca']} parça" in t, i
            assert "763" in t.split() and "835,75" in t.split(), i
        t = d[2].get_text()
        assert all(f"MK{i:02d}" in t for i in range(1, 18)) and "MK18" not in t
    RK.yaz(klasor / "TK-11_rehber_modeli.ifc", tmp_path / "konu2.pdf", "TK-11")
    assert (tmp_path / "konu1.pdf").read_bytes() == (tmp_path / "konu2.pdf").read_bytes()
    assert "Rehber konu paftası (BK-128, D-223): 10 konu sayfası" in (klasor / "TK-11_bilgi.md").read_text(encoding="utf-8")

    # konu konu paftanın DXF'i
    import ezdxf
    import subprocess
    kdxf = klasor / "TK-11_rehber_konu_paftasi.dxf"
    assert kdxf.is_file()
    doc = ezdxf.readfile(kdxf)
    assert doc.header["$INSUNITS"] == 5
    msp = doc.modelspace()
    say = Counter(e.dxf.layer for e in msp.query("LWPOLYLINE") if e.dxf.layer[:2].isdigit())
    assert sum(say.values()) == 510 and len(say) == 10
    for x in ko["sayfalar"]:
        assert say[next(k for k in say if k.startswith(f"{x['sayfa']:02d}_"))] == x["parca"], x["ad"]
    yazi = {e.dxf.text for e in msp.query("TEXT")}
    assert {f"MK{i:02d}" for i in range(1, 18)} <= yazi and "MK18" not in yazi
    olcu = {round(e.get_measurement(), 2) for e in msp.query("DIMENSION")}
    assert {763.0, 835.75} <= olcu
    for t in (1, 2):
        subprocess.run([sys.executable, "-m", "araclar.paket.rehber.konu_pafta", str(klasor / "TK-11_rehber_modeli.ifc"), str(tmp_path / f"k{t}.dxf"),
                        "--baslik", "TK-11"], check=True, cwd=KOK, env={**__import__("os").environ, "PYTHONHASHSEED": str(t)})
    assert (tmp_path / "k1.dxf").read_bytes() == (tmp_path / "k2.dxf").read_bytes()
