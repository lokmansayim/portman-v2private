"""BK-109 (D-200) · Sac parçalarının kural satırları, rehberli evlerin hepsinde çizilmiş sahneden ölçülür (D-183 madde 4 ve 6).

Kural tablosu `kurallar/rehber/sac_parcalari.json`. Lokman, 3 Aralık 2026 07:24:28 UTC: "her bir malzemeyi düzelt tekrar tekrar
söylemeyeyim"; 2 Aralık 2026 21:22:10 UTC: "lütfen bir daha bozulmasın". Ölçüm `araclar/paket/rehber/kutular.js` ile sahnenin kendisinden
alınır: her parçanın her gövdesinin (mesh) üç kenarı. Beklenen sayı tablodan okunur; sahnenin sabitinden okunmaz.

Ev listesi `testler/paket/hakem/rehberli_evler.json` (13 ev). Fark satırı D-183 madde 5 biçimindedir: kural | ev | parça | beklenen | çıkan.
Node, Playwright ve three.js 0.160.0 (`THREE_DIR`) ister; yoksa sahne testleri atlanır, CI'da kurulur (`dogrulama.yml`).

Bu dosyanın ölçtüğü satırlar `OLCULEN`'dedir. Tablonun öteki satırları `OLCULMEYEN`'dedir; onların testi yazılana kadar o satırlar hakem
sayılmaz (D-183 madde 6). `makas_kulagi`'nın kol boyu ve sacı varsayımdır: test yalnız sahnenin tabloyu okuduğunu denetler.
`h_direk`'in `govde_100_mm`, `govde_60_mm` ve `kanat_mm` değerleri sac malzeme dosyasının ölçüsüdür; rehber onları çizmez (gövde duvar
kalınlığınca, kanat `yanak_cm`), bu yüzden ölçülmez.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hakem_sacak_dere as H  # noqa: E402
from araclar.paket.rehber import iz, sayfa  # noqa: E402

TABLO_YOLU = KOK / "kurallar" / "rehber" / "sac_parcalari.json"
TABLO = json.loads(TABLO_YOLU.read_text(encoding="utf-8"))
P = TABLO["parcalar"]
JS = KOK / "araclar" / "paket" / "rehber" / "kutular.js"
EVLER = H.evler()
EV_ADI = [e.get("kod") or e["ad"] for e in EVLER]

EPS = 0.011           # cm: ölçüm 0,001 cm'ye yuvarlaktır; eğik gövdede (saçak dudağı) 0,01 cm'ye kadar sapar
OMEGA_SAC = 0.1       # cm: duvar üstü omegalarının, alt çerçeve ezmesinin ve çektirme U'sunun çizim sacı (kartlarda "sac 1 mm")
H_KANAT_CIFT = 0.2    # cm: H kanadının çift kat yanı (sac uçta 180° döner)
MAKAS_SIRT = 8.0      # cm: makasın duvar boyunca kalınlığı (üretim çiziminde C kesit, sırt 80 mm; `makas_kulagi.okuma`)

OLCULEN = {"h_direk", "makas_kulagi", "duvar_omegasi_100", "omega_uclari", "cektirme_usu", "alt_cerceve"}
OLCULMEYEN = {"ters_mahya", "metal_tahta", "kaplama_vadi", "kirma_mahyasi", "kubbe_damlaligi", "trapez_mahya", "kaplama_sacak",
              "kubbe_kose_diregi", "kubbe_kose_kapamasi", "kaplama_dizilimi", "kose_inisi", "pencere_kasasi", "kubbe_kaplamasi",
              "kubbe_penceresi"}

AD_SUZGECI = r"^H |^3'lü H|^Özel H|duvar omegası \(iç duvar üstü\)$|^100’lük duvar omegası$|^100’lük saçak omegası$|^Baş makas omegası$|alt çerçeve$|^Çektirme U'su"
H_ADI = re.compile(r"^H |^3'lü H|^Özel H")


# ---------------------------------------------------------------------------------------------------------------- tablo (sahnesiz)
def test_tablo_her_satir_olculen_ya_da_olculmeyen():
    """Tabloya giren her satır ya bu dosyada ölçülür ya da açıkça "ölçülmüyor" diye yazılıdır; sessiz kalan satır yok."""
    assert OLCULEN.isdisjoint(OLCULMEYEN)
    assert set(P) == OLCULEN | OLCULMEYEN, sorted(set(P) ^ (OLCULEN | OLCULMEYEN))
    assert TABLO["test"] == str(Path(__file__).resolve().relative_to(KOK))


def test_tablo_lokman_satirinda_soz_ve_saat():
    """D-183 madde 6: Lokman'a dayanan satırda sözü ve saati yazar; değerler sayıdır."""
    for ad, p in P.items():
        if str(p.get("durum", "")).startswith("lokman"):
            k = p.get("kaynak") or ""
            assert "Lokman" in k and re.search(r"\d{2}:\d{2}:\d{2}", k) and '"' in k, f"{ad}: kaynakta Lokman'ın sözü ve saati yok"
        for a, v in (p.get("deger") or {}).items():
            assert isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0, f"{ad}.{a}: {v!r}"
        for yol in re.findall(r"(?:araclar|kurallar|testler)/[\w/]+\.(?:js|py|json)", p.get("kod") or ""):
            assert (KOK / yol).exists(), f"{ad}.kod: {yol} yok"


def test_sayfa_tabloyu_aynen_verir():
    """Sahne sayıyı `D.sac`'tan okur; `D.sac` tablonun `deger`'idir (eve özel anahtar yok)."""
    sac = sayfa.sac_tablosu()["sac"]
    assert set(sac) == {ad for ad, p in P.items() if "deger" in p}
    for ad, s in sac.items():
        assert {a: v for a, v in s.items() if a != "kural"} == P[ad]["deger"], ad


# ---------------------------------------------------------------------------------------------------------------- sahne ölçümü
@pytest.fixture(scope="module")
def olcum(tmp_path_factory):
    """Evin rehberi kurulur ve sac parçaları sahneden ölçülür; her ev bir kez (testler aynı ölçümü paylaşır)."""
    kasa: dict[int, dict] = {}

    def al(i: int) -> dict:
        if i not in kasa:
            klasor = tmp_path_factory.mktemp(f"ev{i}")
            d, _ = H.veri(EVLER[i])
            html = sayfa.yaz(d, klasor / "rehber.html")
            r = subprocess.run(["node", str(JS), str(html.resolve()), str(klasor / "kutular.json"), AD_SUZGECI], capture_output=True, text=True, timeout=900)
            assert r.returncode == 0, r.stderr[-2000:]
            kasa[i] = {**json.loads((klasor / "kutular.json").read_text(encoding="utf-8")), "veri": d}
            assert kasa[i]["hatalar"] == [], kasa[i]["hatalar"][:3]
        return kasa[i]

    return al


sahne = pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber denetimi: {iz.hazir()}")
her_evde = pytest.mark.parametrize("i", range(len(EVLER)), ids=EV_ADI)


def _yakin(a: float, b: float) -> bool:
    return abs(a - b) <= EPS


def _kesitler(p: dict) -> list[tuple[float, float]]:
    """Düz profilin her gövdesinin kesiti (kalınlık, en): gövdenin üç kenarından parçanın boyu çıkarılır. Boy bütün gövdelerde ortak
    olan en büyük kenardır (kısa parçada boy kesitin eninden küçük olabilir; sıraya güvenilmez)."""
    g0 = p["govde"][0][:3]
    boy = max(x for x in g0 if all(any(_yakin(x, y) for y in g[:3]) for g in p["govde"]))
    out = []
    for g in p["govde"]:
        k = sorted(g[:3])
        k.pop(min(range(3), key=lambda j: abs(k[j] - boy)))
        out.append((k[0], k[1]))
    return out


def _say(kesitler: list[tuple[float, float]], kalinlik: float, en: float) -> int:
    a, b = sorted((kalinlik, en))
    return sum(1 for k in kesitler if _yakin(k[0], a) and _yakin(k[1], b))


def _f(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _rapor(farklar: list[tuple]) -> str:
    return "kural | ev | parça | beklenen | çıkan\n" + "\n".join(" | ".join(str(x) for x in r) for r in farklar[:12]) + (f"\n… {len(farklar)} fark" if len(farklar) > 12 else "")


def _profil(olc: dict, ev: str, adlar, kural: str, beklenen: list[tuple[str, float, float, int]]) -> tuple[int, list[tuple]]:
    """Adı `adlar`'a uyan her parçada beklenen kesit gövdeleri sayılır: (yazı, kalınlık, en, adet)."""
    n, farklar = 0, []
    for p in olc["parcalar"]:
        if not adlar(p["ad"]):
            continue
        n += 1
        ks = _kesitler(p)
        for yazi, t, w, adet in beklenen:
            c = _say(ks, t, w)
            if c != adet:
                farklar.append((kural, ev, f"{p['ad']} (adım {p['adim']})", f"{yazi}: {adet} gövde, {_f(t)} × {_f(w)} cm", f"{c} gövde; kesitler {sorted(set(ks))}"))
    return n, farklar


def _h_olc(p: dict) -> dict:
    """H'nın gövdeleri: duvar boyundaki saclar (kesit: kalınlık, en), gövde sacı ve duvarın üstündeki kulak gövdeleri."""
    hd = P["h_direk"]["deger"]
    boy = max(g[2] for g in p["govde"])
    tam = [g for g in p["govde"] if _yakin(g[2], boy)]
    govde = [g for g in tam if _yakin(g[0], hd["govde_sac_cm"]) and g[1] > hd["yanak_cm"] + 1]
    tavan = max(g[7] for g in tam)
    return {"tam": [(g[0], g[1]) for g in tam], "govde": govde, "kulak": [g for g in p["govde"] if g[4] >= tavan - EPS]}


@sahne
@her_evde
def test_h_direk(olcum, i):
    """`h_direk`: gövde sacı iki panonun arasında ve duvar kalınlığınca; kanat her panoya `yanak_cm` biner; dört uçtan en çok ikisi
    ezmeli, ezmeli uç tek kat. Evin her H'ı çizilir: gövde sacı verideki H'nın (`hs`) yerinde ve onun duvar kalınlığında."""
    hd, ev, farklar, n = P["h_direk"]["deger"], EV_ADI[i], [], 0
    ez = hd["ezme_mm"] / 10
    veri = olcum(i)["veri"]
    (gx, gy), kalan = veri["dis"], list(veri["hs"])   # sahne evin ortasına göre kurulur: x = plan x - en / 2, z = boy / 2 - plan y
    for p in olcum(i)["parcalar"]:
        if not H_ADI.search(p["ad"]):
            continue
        n += 1
        o, ad = _h_olc(p), f"{p['ad']} (adım {p['adim']})"
        if len(o["govde"]) != 1:
            farklar.append(("h_direk", ev, ad, f"1 gövde sacı, {_f(hd['govde_sac_cm'])} cm", f"{len(o['govde'])} gövde sacı"))
        else:
            g = o["govde"][0]
            cx, cz = (g[3] + g[6]) / 2, (g[5] + g[8]) / 2
            h = min(kalan, key=lambda h: abs(h["xy"][0] - gx / 2 - cx) + abs(gy / 2 - h["xy"][1] - cz), default=None)
            if h is None or abs(h["xy"][0] - gx / 2 - cx) + abs(gy / 2 - h["xy"][1] - cz) > 1:
                farklar.append(("h_direk", ev, ad, "gövde sacı verideki bir H'nın yerinde", f"sahnede x {_f(cx)}, z {_f(cz)}"))
            else:
                kalan.remove(h)
                if not _yakin(g[1], h["t"]):
                    farklar.append(("h_direk", ev, ad, f"gövde sacı duvar kalınlığınca: {_f(h['t'])} cm", f"{_f(g[1])} cm"))
        tek, ezme, cift = _say(o["tam"], hd["govde_sac_cm"], hd["yanak_cm"]), _say(o["tam"], H_KANAT_CIFT - hd["govde_sac_cm"], ez), _say(o["tam"], H_KANAT_CIFT, hd["yanak_cm"])
        uclu = p["ad"].startswith("3'lü")
        if not (ezme == tek and (ezme in (1, 2) if uclu else ezme == 2) and cift >= 1):
            farklar.append(("h_direk", ev, ad, f"tek kat kanat {_f(hd['yanak_cm'])} cm ve ucunda {_f(ez)} cm ezme: {'1 ya da 2' if uclu else '2'}; çift kat kanat var",
                            f"tek kat {tek}, ezme {ezme}, çift kat {cift}"))
    assert n, f"{ev}: H ölçülmedi"
    assert not kalan, f"{ev}: verideki {len(kalan)} H sahnede yok; ilk: {kalan[0]['ad']} {kalan[0]['xy']}"
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_makas_kulagi(olcum, i):
    """`makas_kulagi` (Lokman, 3.12.2026 08:39:30 UTC): kulaklı H'nın üstünde U vardır, makas iki kolun tam arasına girer; çubuk yok.
    Kulaksız H'nın üstünde parça yok."""
    ku, ev, farklar, n = P["makas_kulagi"]["deger"], EV_ADI[i], [], 0
    sac, ara = ku["sac_cm"], MAKAS_SIRT + 2 * ku["bosluk_cm"]
    for p in olcum(i)["parcalar"]:
        if not H_ADI.search(p["ad"]):
            continue
        k, ad = _h_olc(p)["kulak"], f"{p['ad']} (adım {p['adim']})"
        if "kulaklı" not in p["ad"]:
            if k:
                farklar.append(("makas_kulagi", ev, ad, "kulaksız H'nın üstünde parça yok", f"{len(k)} gövde"))
            continue
        n += 1
        taban = [g for g in k if _yakin(g[0], sac) and any(_yakin(x, ara + 2 * sac) for x in g[1:3]) and _yakin(g[7] - g[4], sac)]
        kol = [g for g in k if _yakin(g[0], sac) and _yakin(g[7] - g[4], ku["kol_cm"] - sac)]
        if len(k) != 3 or len(taban) != 1 or len(kol) != 2:
            farklar.append(("makas_kulagi", ev, ad, f"U: 1 taban + 2 kol, sac {_f(sac)} cm, kol {_f(ku['kol_cm'])} cm", f"{len(k)} gövde: {[g[:3] for g in k]}"))
            continue
        eks = 3 if kol[0][6] - kol[0][3] < kol[0][8] - kol[0][5] else 5   # kolların dizildiği yatay eksen: kolun sac kalınlığındaki kenarı
        a, b = sorted(kol, key=lambda g: g[eks])
        if not _yakin(b[eks] - a[eks + 3], ara):
            farklar.append(("makas_kulagi", ev, ad, f"iki kolun arası {_f(ara)} cm (makas {_f(MAKAS_SIRT)} cm)", f"{_f(b[eks] - a[eks + 3])} cm"))
    assert n, f"{ev}: kulaklı H ölçülmedi"
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_duvar_ustu_omegalari(olcum, i):
    """`duvar_omegasi_100` ve `omega_uclari`: 100'lük duvar omegasının kesiti; bütün duvar üstü omegalarında uç ezmeleri."""
    om, uc, ev, olc = P["duvar_omegasi_100"]["deger"], P["omega_uclari"]["deger"], EV_ADI[i], olcum(i)
    s, ez = OMEGA_SAC, om["ezme_mm"] / 10
    n1, f1 = _profil(olc, ev, lambda ad: ad == "100’lük duvar omegası", "duvar_omegasi_100", [
        ("üst", s, om["ust_mm"] / 10 + 2 * s, 1), ("kanat", s, om["derinlik_mm"] / 10, 2), ("ayak", s, om["ayak_mm"] / 10, 2), ("ayak ucunda ezme", s, ez, 2)])
    n2, f2 = _profil(olc, ev, lambda ad: ad.endswith("duvar omegası (iç duvar üstü)"), "omega_uclari", [("kulak ucunda ezme", s, ez, 2)])
    n3, f3 = _profil(olc, ev, lambda ad: ad == "100’lük saçak omegası", "omega_uclari", [
        ("ayak ucunda ezme", s, ez, 1), ("dudak ucunda ezme", s, uc["sacak_dudagi_ezme_mm"] / 10, 1)])
    n4, f4 = _profil(olc, ev, lambda ad: ad == "Baş makas omegası", "omega_uclari", [
        ("ayak ucunda ezme", s, ez, 1), ("U yanağının ucunda ezme", s, uc["bas_makas_yanagi_ezme_mm"] / 10, 1)])
    assert n3 and n4, f"{ev}: saçak omegası {n3}, baş makas omegası {n4} parça ölçüldü"
    assert not f1 + f2 + f3 + f4, _rapor(f1 + f2 + f3 + f4)


@sahne
@her_evde
def test_alt_cerceve(olcum, i):
    """`alt_cerceve`: iki kanadın ucunda içe `ezme_mm` ezme; 100'lük ve 60'lık alt çerçevede aynı."""
    n, f = _profil(olcum(i), EV_ADI[i], lambda ad: ad.endswith("alt çerçeve"), "alt_cerceve", [("kanat ucunda ezme", OMEGA_SAC, P["alt_cerceve"]["deger"]["ezme_mm"] / 10, 2)])
    assert n, f"{EV_ADI[i]}: alt çerçeve ölçülmedi"
    assert not f, _rapor(f)


@sahne
@her_evde
def test_cektirme_usu(olcum, i):
    """`cektirme_usu`: kanat `kanat_mm`, iki kanadın ucunda içe `ezme_mm` ezme. Parça her evde yoktur; sayım `test_her_aile_olculdu`'da."""
    cu = P["cektirme_usu"]["deger"]
    _, f = _profil(olcum(i), EV_ADI[i], lambda ad: ad.startswith("Çektirme U'su"), "cektirme_usu", [
        ("kanat", OMEGA_SAC, cu["kanat_mm"] / 10, 2), ("kanat ucunda ezme", OMEGA_SAC, cu["ezme_mm"] / 10, 2)])
    assert not f, _rapor(f)


@sahne
def test_her_aile_olculdu(olcum):
    """Parça adı değişirse ölçüm boş kalır ve testler boşuna yeşil olur: her aile en az şu kadar evde ölçülmüş olmalı."""
    aile = {"H": H_ADI.search, "kulaklı H": lambda ad: H_ADI.search(ad) and "kulaklı" in ad, "100'lük duvar omegası": lambda ad: ad == "100’lük duvar omegası",
            "iç duvar üstü omegası": lambda ad: ad.endswith("duvar omegası (iç duvar üstü)"), "100'lük iç duvar üstü omegası": lambda ad: ad == "100’lük duvar omegası (iç duvar üstü)",
            "saçak omegası": lambda ad: ad == "100’lük saçak omegası", "baş makas omegası": lambda ad: ad == "Baş makas omegası",
            "alt çerçeve": lambda ad: ad.endswith("alt çerçeve"), "çektirme U'su": lambda ad: ad.startswith("Çektirme U'su")}
    en_az = {"H": 13, "kulaklı H": 13, "100'lük duvar omegası": 12, "iç duvar üstü omegası": 12, "100'lük iç duvar üstü omegası": 2, "saçak omegası": 13,
             "baş makas omegası": 13, "alt çerçeve": 13, "çektirme U'su": 9}
    ev_sayisi = {a: sum(1 for i in range(len(EVLER)) if any(f(p["ad"]) for p in olcum(i)["parcalar"])) for a, f in aile.items()}
    assert len(EVLER) >= 13
    eksik = {a: (ev_sayisi[a], n) for a, n in en_az.items() if ev_sayisi[a] < n}
    assert not eksik, f"aile: (ölçülen ev, beklenen en az) {eksik}"
