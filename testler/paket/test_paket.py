"""İE-18 · Paket üreteci (`python -m araclar.paket`): ad kuralı, her dosya Var ya da Yok: neden, kör modelde kıyas yok, çıktıda ad ve
numara yok, çizim ve liste canlıdaki işlevlerin çıktısıyla aynı, rehber kart modeliyle ve eski rehberle aynı adetler (sağlama).

Rehber 62 m² rehberinin şablonundan (D-28; şablonun 62'yi aynen verdiğini `test_rehber.py` sınar). Sağlama (`veri/saglama.json`):
AP-19'da (PK-01) 24 Ekim rehberinin paftadan okunmuş parçaları (kart başına) ve oda sırası, TK-01'de İş Emri r06'nın rehberi. Pano, H,
köşe direği, makas, kapı ve veranda adetleri veriden (kart modeliyle aynı); bütün kartlar sayfanın izinden (Node, Playwright ve
three.js 0.160.0 varsa; yoksa o test atlanır). Kayıtta olmayan ev `--is-emri` ile (çizim masası): kayıttaki TK-01'le aynı paket, adlar
kodla, numaralar maskeli. LLM yok, ağ yok; GLB bu testte üretilmez.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from araclar.paket import uret as U  # noqa: E402
from araclar.paket.rehber import veri as V  # noqa: E402
from araclar.paket.rehber import iz  # noqa: E402

SAGLAMA = json.loads((Path(__file__).with_name("veri") / "saglama.json").read_text(encoding="utf-8"))
KODLAR = ["AP-19", "TK-01", "AP-13", "AP-02"]
KALEM = r"(bilgi\.md|bayi_paftasi\.pdf|plan\.png|gorunusler\.pdf|cizim\.dxf|montaj_paftasi\.(pdf|dxf)|yukleme_listesi(_asma|_ters)?\.xlsx|model\.ifc|rehber_modeli\.ifc|rehber_paftasi\.pdf|rehber_konu_paftasi\.(pdf|dxf)|" \
        r"montaj_rehberi\.html|model\.glb|kiyas\.xlsx)"


@pytest.fixture(scope="module")
def paketler(tmp_path_factory):
    kok = tmp_path_factory.mktemp("Modeller")
    gec = tmp_path_factory.mktemp("gecici")
    k = U.kayit()
    satir = {m["kod"]: U.paket(m, kok, gec, glb=False, kayit_=k) for m in k["modeller"] if m["kod"] in KODLAR}
    return kok, gec, satir


def _model(kod):
    return next(m for m in U.kayit()["modeller"] if m["kod"] == kod)


def _rehber_verisi(html: Path) -> dict:
    m = re.search(r'<script type="application/json" id="pafta">(.*?)</script>', html.read_text(encoding="utf-8"), re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


def _bilgi_durum(md: Path) -> dict[str, str]:
    t = md.read_text(encoding="utf-8").split("## Dosyalar", 1)[1].split("\n## ", 1)[0]
    return {m.group(1): m.group(2) for m in re.finditer(r"^\| `([^`]+)` \| (.+) \|$", t, re.M)}


def test_kayit():
    k = U.kayit()
    kodlar = [m["kod"] for m in k["modeller"]]
    assert len(kodlar) == 29 and len(set(kodlar)) == 29
    assert kodlar[:28] == [f"AP-{i:02d}" for i in range(1, 29)] and "TK-01" in kodlar
    assert Counter(m["kume"] for m in k["modeller"]) == {"açık": 8, "kör": 19, "kapalı": 1, "teklif": 1}
    for m in k["modeller"]:
        assert m["adim"] in k["adimlar"], m["kod"]
        for yol in [m.get("is_emri"), m.get("kor_test")] + list((m.get("hakem") or {}).values()):
            assert yol is None or (KOK / yol).exists(), (m["kod"], yol)
        ie = json.loads((KOK / m["is_emri"]).read_text(encoding="utf-8")) if m.get("is_emri") else None
        if ie:                                                  # İş Emri'nde ad yok: alıcı ve bayi alanında yalnız kod
            assert re.fullmatch(r"[A-Z]{2}-?\d\d", ie["talep"]["musteri_adi"]) and re.fullmatch(r"Bayi [A-Z]{2}-\d\d", ie["talep"]["bayi"]["ad"])


def test_ad_kurali_ve_durum(paketler):
    kok, _, satir = paketler
    for kod in KODLAR:
        klasor = kok / "prefabrik" / kod
        for p in klasor.iterdir():
            assert re.fullmatch(re.escape(kod) + "_" + KALEM, p.name), p.name
        durum = _bilgi_durum(klasor / f"{kod}_bilgi.md")
        assert len(durum) == 16 + (kod == "TK-01"), (kod, durum)        # BK-56: montaj_paftasi.dxf; BK-126: rehber_modeli.ifc; BK-128: rehber_paftasi.pdf + rehber_konu_paftasi.pdf/.dxf
        for ad, d in durum.items():
            assert d == "Var" or re.fullmatch(r"Yok: .{10,}", d), (ad, d)
            assert (d == "Var") == (klasor / ad).exists(), (ad, d)
        assert durum == {a: v for a, v in satir[kod]["dosyalar"].items()} | {f"{kod}_bilgi.md": "Var"}


def test_beklenen_dosyalar(paketler):
    _, _, s = paketler
    var = {k: {a.split("_", 1)[1] for a, v in s[k]["dosyalar"].items() if v == "Var"} for k in KODLAR}
    # BK-56: montaj paftasının düzenlenebilir DXF'i, PDF'in yanında (aynı sayfalardan)
    assert var["AP-19"] == {"bilgi.md", "bayi_paftasi.pdf", "plan.png", "cizim.dxf", "montaj_paftasi.pdf", "montaj_paftasi.dxf", "yukleme_listesi.xlsx", "model.ifc",
                            "montaj_rehberi.html", "kiyas.xlsx"}
    assert var["TK-01"] == {"bilgi.md", "bayi_paftasi.pdf", "plan.png", "cizim.dxf", "montaj_paftasi.pdf", "montaj_paftasi.dxf", "yukleme_listesi_asma.xlsx",
                            "yukleme_listesi_ters.xlsx", "model.ifc", "montaj_rehberi.html"}
    # İE-29: çıkıntısız cumbada liste; İE-15 K6 (D-53): kart modeli ve montaj paftası da (çapraz cumbanın çatısı `motor/cati_capraz.py`)
    # BK-77 (63 m² rehber bakımı): rehber OSB + nem bariyeri katmanını kurar; AP-13'ün rehberi artık çıkar
    assert var["AP-13"] == {"bilgi.md", "bayi_paftasi.pdf", "plan.png", "cizim.dxf", "yukleme_listesi.xlsx", "model.ifc", "montaj_paftasi.pdf",
                            "montaj_paftasi.dxf", "montaj_rehberi.html"}
    assert var["AP-02"] == {"bilgi.md"}
    d13 = s["AP-13"]["dosyalar"]
    assert "dört görünüş (ön, arka, sol, sağ)" in d13["AP-13_gorunusler.pdf"]
    assert "kör" in d13["AP-13_kiyas.xlsx"]
    assert "adım 3" in s["AP-02"]["dosyalar"]["AP-02_bayi_paftasi.pdf"]
    assert "teklif" in s["TK-01"]["dosyalar"]["TK-01_kiyas.xlsx"]


def test_kor_modelde_liste_icerigi_yok(paketler):
    """Kör modelde kıyas yok; bilgi.md listenin yalnız kimliğini (bayt, SHA) taşır."""
    kok, _, _ = paketler
    klasor = kok / "prefabrik" / "AP-13"
    assert not (klasor / "AP-13_kiyas.xlsx").exists()
    md = (klasor / "AP-13_bilgi.md").read_text(encoding="utf-8")
    assert "kör protokolüyle" in md
    assert U.muhur("AP-13")["dosya"] and all(d["sha256"] in md for d in U.muhur("AP-13")["dosya"])


def test_ad_ve_numara_yok(paketler):
    """Çıktıda telefon numarası biçiminde dizi yok (`beyin/numara.py`); başlıklarda yalnız kod."""
    from beyin import numara
    kok, _, _ = paketler
    for p in (kok / "prefabrik").rglob("*"):
        if p.suffix in (".md", ".html"):
            t = p.read_text(encoding="utf-8")
        elif p.suffix == ".xlsx":
            from openpyxl import load_workbook
            t = "\n".join(str(c) for ws in load_workbook(p).worksheets for r in ws.iter_rows(values_only=True) for c in r if c is not None)
        else:
            continue
        t = re.sub(r"`[0-9a-f]{64}`|`[A-Za-z0-9_-]{25,40}`|\b[0-9a-f]{64}\b", "", t)      # SHA-256 ve Drive kimliği
        t = re.sub(r"data:image/[a-z]+;base64,[A-Za-z0-9+/=]+", "", t)   # gömülü görüntü (İE-15 K6: rehberin altındaki ön onay sayfası); yazı değil
        assert numara.maskele(t) == t, p.name
    html = (kok / "prefabrik" / "TK-01" / "TK-01_montaj_rehberi.html").read_text(encoding="utf-8")
    assert "<title>TK-01 Montaj Rehberi</title>" in html


def _dxf_ozet(yol: Path) -> list:
    import ezdxf
    d = ezdxf.readfile(yol)
    out = []
    for e in d.modelspace():
        t = e.dxftype()
        v = e.dxf.text if t == "TEXT" else e.text if t == "MTEXT" else [tuple(round(c, 3) for c in p) for p in e.get_points()] if t == "LWPOLYLINE" else \
            (tuple(round(c, 3) for c in e.dxf.start), tuple(round(c, 3) for c in e.dxf.end)) if t == "LINE" else None
        if isinstance(v, str) and "Üretim:" in v:
            v = v.split("Üretim:")[0]
        out.append((t, e.dxf.layer, v))
    return out


@pytest.mark.parametrize("kod", ["AP-19", "AP-13"])
def test_cizim_canlidakiyle_ayni(paketler, tmp_path, kod):
    """Paketteki DXF ve plan görseli `dxf_out.uret` ve `bayi_gorseli.plan_gorseli`'nin çıktısıyla aynı (DXF'te üretim damgası hariç)."""
    from motor import bayi_gorseli, dxf_out
    kok, _, _ = paketler
    ie = json.loads((KOK / _model(kod)["is_emri"]).read_text(encoding="utf-8"))
    m = dxf_out.uret(copy.deepcopy(ie), tmp_path)
    assert _dxf_ozet(kok / "prefabrik" / kod / f"{kod}_cizim.dxf") == _dxf_ozet(tmp_path / m["dxf"])
    v = json.loads((tmp_path / "validation.json").read_text(encoding="utf-8"))
    png = bayi_gorseli.plan_gorseli(copy.deepcopy(ie), tmp_path / "plan.png", v)
    assert (kok / "prefabrik" / kod / f"{kod}_plan.png").read_bytes() == png.read_bytes()


def test_liste_canlidakiyle_ayni(paketler):
    """TK-01'in iki listesi liste üretecinin satırlarıyla aynı (teklif r06'nın listeleri: asma 133, ters 131 satır; komut satırı ve teklifle
    aynı yol, `is_emrinden`). D-29 (Lokman 29 Ekim, TK-02 yorumları) ile 128 / 126: pencerenin iki yanı 62,75'lik yarım pano (dolu panonun
    dört boyu tek boya), giriş nişinde köşe direği yerine 3'lü H (10'luk köşe direği 8 → 6, dış T'si 3'lü H 6 → 8), kapılı pano 115,5.
    D-30 (Lokman 29 Ekim 10:48) ile 125 / 123: dış ölçü 898,5 × 888,5, kesik son panolar (1245, 620) tam boya (1250, 625), makas açıklığı
    8980 → 8985. İE-27 (D-45, Lokman 3 Kasım 2026): 5,5 × 25 trapez vida satırı, 126 / 124. D-104 (Lokman 15 Kasım 2026 07:32:42, kart
    07:55:12; iç 60): nişte üçlü H yerine köşe direği (10'luk köşe direği 6 → 8, dış T'si 3'lü H 8 → 6), kapılı pano 125,5, nişin yan
    duvarında ve hol duvarında 120,5; 60'lık kasalı pano 1200'lük yeni satır, 127 / 125. D-122 (Lokman kartı 16 Kasım 2026 21:43:53): şase
    pul satırı yok, 126 / 124."""
    from openpyxl import load_workbook
    from motor import prefabrik_liste as PL
    kok, _, _ = paketler
    ie = json.loads((KOK / _model("TK-01")["is_emri"]).read_text(encoding="utf-8"))
    for s, n in (("asma", 126), ("ters", 124)):
        L = PL.is_emrinden(copy.deepcopy(ie), ozellikler={"Tavan": s.capitalize()})
        ws = load_workbook(kok / "prefabrik" / "TK-01" / f"TK-01_yukleme_listesi_{s}.xlsx").active
        satir = [r[1:5] for r in ws.iter_rows(min_row=3, values_only=True)]
        assert len(satir) == n == len(L["satirlar"])
        assert satir == [(x["kalem"], x["olcu"], x["adet"], x["birim"]) for x in L["satirlar"]]


def _kart_sayisi(d: dict) -> Counter:
    """Rehberin verisinden planın parçaları: pano, H, köşe direği, ana makas, iç kapı, veranda kolon ve kirişi (kart başına)."""
    c = Counter(x["card"] for x in d["panels"] + d["hs"] + d["posts"])
    c.update("MA-01" if m["rol"] == "bas" else "MA-02" for m in d["makas"] if m["aile"] == "ana")
    c.update(["K-01"] * len(d["doors"]))
    for v in d["verandalar"]:
        c.update(["V-01"] * len(v["kolon"]) + ["V-02"] * len(v["kiris"]))
    return c


@pytest.mark.parametrize("kod", ["TK-01", "AP-19"])
def test_saglama(paketler, kod):
    """Rehberin planı kart modeliyle ve sağlamayla aynı adetler; oda sırası ve adım sayısı."""
    kok, gec, _ = paketler
    d = _rehber_verisi(kok / "prefabrik" / kod / f"{kod}_montaj_rehberi.html")
    r = SAGLAMA[kod]
    c = _kart_sayisi(d)
    model = {k["kod"]: k["adet"] for k in json.loads(next(gec.glob(f"{kod}_*/kart/*_kart_sayim.json")).read_text(encoding="utf-8"))["kartlar"]}
    assert dict(c) == {k: model[k] for k in c}
    ortak = [k for k in c if k in r["kartlar"]]            # 24 Ekim PK-01 rehberinde veranda kolonu ve kirişi kartsızdı
    assert len(ortak) >= 18 and {k: c[k] for k in ortak} == {k: r["kartlar"][k] for k in ortak}
    assert [x["ad"] for x in d["rooms"]] == r["oda_sirasi"]
    if kod == "TK-01":
        assert d["N"] == r["adim"]
        assert {v: sum(1 for m in d["makas"] if m["aile"] == "veranda" and m["R"] == R) for v, R in (("ön veranda", "V1"), ("arka veranda", "V2"))} == r["yavru_makas"]
    else:
        assert [(len(v["kolon"]), len(v["kiris"])) for v in d["verandalar"]] == [(1, 2)]


@pytest.mark.parametrize("kod", ["TK-01", "AP-19"])
def test_kiris_boyu_listeden(paketler, kod):
    """D-28 madde 1: kirişin kartındaki boy ve "Liste" satırı yükleme listesinden; kartların boyları listedeki kiriş satırlarıyla bire bir
    (TK-01 r06: dış kiriş 386 / 261 kolonların dış yüzünden dış yüzüne, yan 171 / 120, nişin ağzı 125,5; AP-19: 324 / 190, çizimde açık kenar
    boyunca)."""
    import re
    from openpyxl import load_workbook
    kok, _, _ = paketler
    d = _rehber_verisi(kok / "prefabrik" / kod / f"{kod}_montaj_rehberi.html")
    ad = f"{kod}_yukleme_listesi_asma.xlsx" if kod == "TK-01" else f"{kod}_yukleme_listesi.xlsx"
    ws = load_workbook(kok / "prefabrik" / kod / ad).active
    liste = Counter()
    for r in ws.iter_rows(min_row=3, values_only=True):
        if (r[1] or "").startswith("Kutu profil (kiriş)"):
            liste[r[2]] += r[3]
    kart = Counter()
    for k in (k for v in d["verandalar"] for k in v["kiris"]):
        L_ = float(re.search(r"· L ([\d,]+) cm", k["bu"]).group(1).replace(",", "."))
        olcu = f"L {round(L_ * 10)}"
        assert k["liste"].startswith(f"Kutu profil (kiriş) 100 × 100 {olcu} · "), (k["bu"], k["liste"])
        kart[olcu] += 1
    assert kart and kart == liste
    if kod == "TK-01":                                    # Patron 28 Ekim (karar kartı A): liste ile çizim aynı boy, kartta fark notu yok
        assert sorted(k["bu"] for v in d["verandalar"] for k in v["kiris"] if " · dış kiriş · " in k["bu"]) == [
            "arka veranda · dış kiriş · L 261 cm (kolonların üstünde)", "ön veranda · dış kiriş · L 386 cm (kolonların üstünde)"]
        assert not any("çizimde" in k["bu"] for v in d["verandalar"] for k in v["kiris"])


ACIK_TAVAN = {"TK-01": ([{"ad": "Giriş nişi", "yon": "y", "rects": [[391.5, 10, 507, 125.5]]},
                         {"ad": "Ön veranda", "yon": "y", "rects": [[266, -171, 632, 0]]},             # taşan verandalar: kolon ve kirişlerin arası
                         {"ad": "Arka veranda", "yon": "y", "rects": [[10, 888.5, 251, 1008.5]]}], 6),
              "AP-19": ([{"ad": "Veranda", "yon": "y", "rects": [[266, 10, 590, 200]]}], 4)}


@pytest.mark.parametrize("kod", ["TK-01", "AP-19"])
def test_acik_mahal_tavani(paketler, kod):
    """Lokman, 31 Ekim 2026 19:23 ("verandayı yeşil alçıpan ile ters tavan yap"): ana çatının altındaki açık mahalin (AP-19 gömme verandası,
    TK-01 nişi) tavanı ters tavan, yeşil alçıpan; odaların tavanı asma olsa da. Alan mahal eksi kolon ve kirişler, omega yönü kart modelinden.
    Taşan verandada da (İE-24, pano 73.5): kart modeli tavan omegasını yavru makasların altına, kolon ve kirişlerin arasına koyar (TK-01
    önde 6, arkada 4 hat); rehber alçıpanı altına serer, "kart modelinde yok" notu kalktı.
    D-200 (kural `tavan_omegasi_sacakta`; Lokman, 4 Aralık 2026 14:44:47 UTC "100'lük sacak sacının geldiği yere 60'lık omega gelmez"): saçak
    omegasının geldiği yerdeki hat rehberde çizilmez; TK-01'de önde 5, arkada 3 hat kalır (kart modeli ve liste aynen 6 ve 4)."""
    kok, _, _ = paketler
    d = _rehber_verisi(kok / "prefabrik" / kod / f"{kod}_montaj_rehberi.html")
    assert d["tavan"]["tip"] == "asma" and d["tavan"]["acik"] == ACIK_TAVAN[kod][0]
    p = next(a for a in d["adimlar"] if a.get("ad") == "Asma tavan alçıpanı")["p"]
    adlar = {"TK-01": "Giriş nişi, ön veranda ve arka veranda", "AP-19": "Veranda"}[kod]
    assert f"{adlar} tavanı ters tavan: tavan omegalarının altına yeşil alçıpan" in p and "tavan yok" not in p
    assert "Taşan verandaların tavanı da yeşil alçıpan" not in p and "kart modelinde yok" not in p
    om = next(a for a in d["adimlar"] if a.get("ad") == "Tavan omegaları ve H’lar")["p"]
    assert ("Ön veranda ve arka veranda tavanı ters tavan: tavan omegaları yavru makasların altında" in om) == (kod == "TK-01")
    v = [o for o in d["omega"] if o["oda"] == "veranda" and (o["bas"] < 0 or o["son"] > 888.5)]   # taşan verandaların omegası (kart modelinden)
    assert len(v) == (8 if kod == "TK-01" else 0) and all(o["yon"] == "y" for o in v)
    assert (sum(o["bas"] < 0 for o in v), sum(o["son"] > 888.5 for o in v)) == ((5, 3) if kod == "TK-01" else (0, 0))
    assert ("Saçak omegasının geldiği yere tavan omegası gelmez" in om) == (kod == "TK-01")


def test_sacak_omegasi_z_ve_veranda_asigi_kart_modelinden(paketler):
    """D-39 rehbere (BK-19'un İE-18'e bıraktığı üç iş; 1 Kasım 2026): saçak omegası kart modelinin CK-01 parçaları (duvar ve kiriş
    boyunca, saçağa uzamaz, D-41; sayı saçak boyundan); Z'nin parça boyu kart modelinden, 3B'de
    kenar başına ⌈eğik ÷ 2,8⌉ parça, sayı kart modelinin o kenardaki Z'sinden (liste ve kart modeli 12; sayfa izi `test_rehber_izi`); veranda
    aşığının sıraları kart modelinden,
    listenin ortak işleviyle (`prefabrik_liste.asik_mesafeleri`, saçak eşiği 30 cm)."""
    from motor.prefabrik_liste import _pr, asik_mesafeleri, kurallari_oku
    kok, gec, _ = paketler
    d = _rehber_verisi(kok / "prefabrik" / "TK-01" / "TK-01_montaj_rehberi.html")
    say = json.loads(next(gec.glob("TK-01_*/kart/*_kart_sayim.json")).read_text(encoding="utf-8"))
    om = [o for o in d["omega_duvar"] if o["tur"] == "sacak"]
    kp = [p for p in say["kenar"]["parcalar"] if p["kart"] == "CK-01"]
    assert len(om) == len(kp) == 6 and [round(o["a1"] - o["a0"], 1) for o in om] == [p["boy_cm"] for p in kp]
    assert [o["yer"] for o in om] == ["sol duvar", "sağ duvar", "ön veranda sol yan kirişi", "ön veranda sağ yan kirişi",
                                      "arka veranda sol yan kirişi", "arka veranda sağ yan kirişi"]
    assert {k["z_parca"] for k in d["kalkan"]} == {280} and say["kenar"]["liste"]["CK-04"] == SAGLAMA["TK-01"]["kartlar"]["CK-04"] == 12
    assert [k["z_n"] for k in d["kalkan"]] == [{"A": 2, "B": 2}, {"A": 2, "B": 2}, {"A": 1, "B": 1}, {"A": 1, "B": 1}]   # ön, arka, iki veranda
    # D-40: tek kat panelin kesiti kart modelinin kuralından, yalıtımsız (62 m²'nin 27/200 trapezi; sandviç panelde kalınlaşır)
    assert d["kaplama"]["profil"] == {"hadve": 2.7, "tepe": 4.2, "taban": 7.4, "kenar": 4.5, "kapatir": 100}
    esik = _pr(kurallari_oku()["prefabrik"], "asik_sacak_esigi_m") * 100
    for R, cati_ in (("V1", "ÖN VERANDA"), ("V2", "ARKA VERANDA")):
        for yan, yuz in (("L", "sol"), ("R", "sag")):
            ds = sorted({p["bilgi"]["MahyadanEgik_cm"] for p in say["yerlesim"]["parcalar"]
                         if p["parca"].startswith("VERANDA_ASIK") and p["bilgi"]["Cati"] == cati_ and p["bilgi"]["Yuz"] == yuz})
            egik = ds[-1]
            assert ds == [round(x, 2) for x in asik_mesafeleri(egik, 60, esik)], (R, yan)
            sr = d["asik"]["yuzler"][R + yan]["sira"]                      # saçaktan eğim boyunca; uçtaki iki sıra kesit kadar içeride
            assert len(sr) == len(ds) and all(abs(a - b) < 0.05 for a, b in zip(sr[1:-1], sorted(egik - x for x in ds[1:-1]))), (R, yan, sr)
    assert d["asik"]["yuzler"]["V2L"]["sira"] == d["asik"]["yuzler"]["V2R"]["sira"] == [4.58, 49.01, 109.01, 164.43]


def test_baslikta_brut_ve_net(paketler):
    """D-95 (Lokman, 14 Kasım 2026 21:01 UTC: "biz verandayıda net alana alır sayarız", "biz çatı ile kapattığımız her yeri bürütten
    sayarız"): rehberin başlığında brüt çatının örttüğü oturum (yükleme listesinin `bina_m2`'si, D-49), net bütün mahaller (veranda, niş,
    balkon dahil). Sahnenin genel bakış etiketi (rozet) brütü yazar (21:07:29 "her zaman brüt m² ile hesaplarız"). Başlık ön onay antedinin
    yazısıdır (`dxf_out.alan_yazisi`, tek kaynak)."""
    from motor import dxf_out, geometry as G
    from motor.prefabrik_liste import bina_brut_cm2
    kok, _, _ = paketler
    beklenen = {"TK-01": "90,21 m² brüt · 84,53 m² net", "AP-19": "60,00 m² brüt · 55,53 m² net"}   # TK-01 r06, PK-01 (D-104: niş köşesi, 84,54 → 84,53)
    for kod, yazi in beklenen.items():
        ie = json.loads((KOK / _model(kod)["is_emri"]).read_text(encoding="utf-8"))
        plan = G.kur(ie)
        assert yazi.startswith(f"{bina_brut_cm2(plan) / 1e4:.2f}".replace(".", ",")) and dxf_out.alan_yazisi(plan) == yazi
        G.lento_ayarla({})                                   # lento modül durumudur (BK-23): öteki testlere sızmaz
        yol = kok / "prefabrik" / kod / f"{kod}_montaj_rehberi.html"
        d = _rehber_verisi(yol)
        assert d["kabuk"]["chip"] == yazi and f'<span class="chip">{yazi}</span>' in yol.read_text(encoding="utf-8"), kod
        assert d["rozet"].endswith(" · " + yazi.split(" · ")[0]), kod


@pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber izi: {iz.hazir()}")
@pytest.mark.parametrize("kod", ["TK-01", "AP-19"])
def test_rehber_izi(paketler, tmp_path, kod):
    """Sayfa hatasız açılır; sahnedeki parçalar kart başına sağlamayla aynı (AP-19'da 24 Ekim rehberiyle birebir). Açık mahalin tavanı yeşil
    alçıpan levhalar, omegalara dik (AP-19: 324 × 190 → 2 × 2; TK-01 nişi: 115,5 × 115,5 → 1, ön veranda 366 × 171 → 2 × 2, arka veranda
    241 × 120 → 1). D-200 (kural `tavan_omegasi_sacakta`): TK-01'de saçak omegasının geldiği yerdeki 2 tavan omegası (ön ve arka verandada
    birer hat) rehberde çizilmez; kart modelinin sağlaması 40, sahne 38 parçadır."""
    kok, _, _ = paketler
    z = iz.al(kok / "prefabrik" / kod / f"{kod}_montaj_rehberi.html", tmp_path / "iz.json")
    assert z["hatalar"] == []
    beklenen = dict(SAGLAMA[kod]["kartlar"])
    if kod == "TK-01":
        assert beklenen["OM-01"] == 40
        beklenen["OM-01"] -= 2
    assert dict(Counter(x["kod"] for x in z["parts"] if x["kod"] and x["kod"] in SAGLAMA[kod]["kartlar"])) == beklenen
    tav = [x for x in z["parts"] if x["ad"].endswith(" tavanı · yeşil alçıpan (ters tavan)")]
    assert len(tav) == ACIK_TAVAN[kod][1] and all(x["s"] == tav[0]["s"] for x in tav)


def test_kiyas_pk01(paketler):
    """AP-19'un kıyası: hakemin pafta okumasıyla kart modeli (kapıdaki satırlar geçer), kör test özeti, model ve Motor'un listesi."""
    from openpyxl import load_workbook
    kok, _, _ = paketler
    wb = load_workbook(kok / "prefabrik" / "AP-19" / "AP-19_kiyas.xlsx")
    assert wb.sheetnames == ["Pafta", "Gerçek liste (kör test)", "Model ve Motor'un listesi"]
    pafta = {r[0]: r for r in wb["Pafta"].iter_rows(min_row=3, values_only=True) if r[0]}
    for a in ("h_plani.dis", "h_plani.h_standart", "makas_bas", "makas_orta", "asik", "sandvic_panel", "bas_makas_betopan"):
        assert pafta[a][4] == "geçer", pafta[a]
    ozet = {r[0]: r[1] for r in wb["Gerçek liste (kör test)"].iter_rows(min_row=3, max_row=12, values_only=True)}
    # D-32 (Lokman 29 Ekim 13:12 ve 21:12): baş makas omegası (gerçek 5) aday sütunundan tutuyor, 60 → 59. İE-27 (D-45): çektirme U'su 60
    # yerinden 1 (gerçek 2), 59 → 58; doğru 69 → 72 (köşe direği tipsiz ve eş adlar ayrım ve aday olarak tutuyor)
    assert ozet["aynı"] == 58


def test_oda_sirasi():
    """Dizilim sırası kuralı TK-01'in ve 24 Ekim PK-01 rehberinin elle verilen sırasını verir; başka başlangıç köşesi desteklenmez."""
    def oda(ad, x0, x1, y0, y1, acik=False):
        return {"ad": ad, "acik": acik, "poligon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}
    pk01 = [oda("YATAK ODASI 1", 10, 258, 621.5, 990), oda("BANYO", 201.25, 383.5, 747, 990), oda("YATAK ODASI 2", 389.5, 590, 621.5, 990),
            oda("HOL", 264, 383.5, 210, 741), oda("MUTFAK", 10, 258, 10, 615.5), oda("SALON", 389.5, 590, 210, 615.5),
            oda("VERANDA", 266, 600, 0, 200, True)]
    assert V.oda_sirasi(pk01, {"x": "min", "y": "max"})[0] == ["YATAK ODASI 1", "BANYO", "YATAK ODASI 2", "SALON", "HOL", "MUTFAK"]
    with pytest.raises(V.Desteklenmiyor):
        V.oda_sirasi(pk01, {"x": "max", "y": "max"})
    assert V.oda_adi("E. BANYO", []) == "Ebeveyn banyosu" and V.oda_adi("HOL", ["ANTRE"]) == "Hol ve antre"
    assert V.oda_adi("YATAK ODASI 2", []) == "Yatak odası 2" and V.oda_adi("İŞLİK", []) == "İşlik"


def test_eski_tasinir_silinmez(tmp_path):
    k = tmp_path / "AP-99"
    k.mkdir()
    (k / "AP-99_bilgi.md").write_text("eski", encoding="utf-8")
    (k / "_betik").mkdir(); (k / "_betik" / "x.py").write_text("x", encoding="utf-8")
    tarih = U._eskiyi_tasi(k)
    assert sorted(p.name for p in k.iterdir()) == ["_eski"]
    assert (k / "_eski" / tarih / "AP-99_bilgi.md").read_text(encoding="utf-8") == "eski"
    assert (k / "_eski" / tarih / "_betik" / "x.py").exists()
    assert U._eskiyi_tasi(k) is None
    for yeni in ("ikinci", "üçüncü"):                     # aynı gün yeniden üretim: önceki arşiv üzerine yazılmaz
        (k / "AP-99_bilgi.md").write_text(yeni, encoding="utf-8")
        assert U._eskiyi_tasi(k) == tarih
    assert sorted(p.read_text(encoding="utf-8") for p in (k / "_eski" / tarih).glob("AP-99_bilgi*.md")) == sorted(["eski", "ikinci", "üçüncü"])


def _yazilar(klasor: Path) -> dict[str, str]:
    """Paketin okunur yazıları: md, html, Excel hücreleri, PDF metni, DXF yazıları, IFC (ham)."""
    import ezdxf
    import fitz
    from openpyxl import load_workbook
    out = {}
    for p in klasor.iterdir():
        if p.suffix in (".md", ".html", ".ifc"):
            out[p.name] = p.read_text(encoding="utf-8", errors="replace")
            if p.suffix == ".html":                 # İE-15 K6: rehberin altındaki sayfa ön onay PDF'inin görüntüsü (yazısı PDF'te okunur)
                out[p.name] = re.sub(r"data:image/[a-z]+;base64,[A-Za-z0-9+/=]+", "", out[p.name])
        elif p.suffix == ".xlsx":
            out[p.name] = "\n".join(str(c) for ws in load_workbook(p).worksheets for r in ws.iter_rows(values_only=True) for c in r if c is not None)
        elif p.suffix == ".pdf":
            out[p.name] = "".join(s.get_text() for s in fitz.open(p))
        elif p.suffix == ".dxf":
            out[p.name] = "\n".join(e.dxf.text if e.dxftype() == "TEXT" else e.text for e in ezdxf.readfile(p).modelspace() if e.dxftype() in ("TEXT", "MTEXT"))
    return out


def test_is_emri_ile_paket(paketler, tmp_path):
    """`--is-emri` (çizim masası, 28 Ekim 2026): kayıtta olmayan kodla İş Emri dosyasından paket. TK-01'in İş Emri'si (sahte) kişi ve bayi adıyla,
    numarayla yazılınca listeler ve rehber kayıttaki TK-01'inkiyle aynı (kod dışında); çıktıda ad ve numara yok, antette kod; kıyas Yok."""
    import hashlib
    from beyin import numara
    from openpyxl import load_workbook
    kok, _, _ = paketler
    ie = json.loads((KOK / _model("TK-01")["is_emri"]).read_text(encoding="utf-8"))
    no = "05" + "32 111 22 33"                          # sahte numara, parçalı (sır ve numara taramaları test verisini numara sanmasın)
    ie["talep"] = {"bayi": {"kod": "XBAYIX9", "ad": "Sahtebayi Yapi"}, "musteri_adi": "Musteri Sahteadi", "metin": f"Musteri Sahteadi {no}"}
    ie["pafta_uyarilari"] = [f"Arayacak numara {no.replace(' ', '')}"]
    yol = tmp_path / "talep.json"
    yol.write_text(json.dumps(ie, ensure_ascii=False), encoding="utf-8")
    cikti = tmp_path / "Modeller"
    assert U.main(["TK-98", str(cikti), "--is-emri", str(yol), "--tavan", "asma,ters", "--gecici", str(tmp_path / "gec")]) == 0
    a, b = kok / "prefabrik" / "TK-01", cikti / "prefabrik" / "TK-98"
    durum = _bilgi_durum(b / "TK-98_bilgi.md")
    assert {k for k, v in durum.items() if v == "Var"} == {f"TK-98_{x}" for x in (
        "bilgi.md", "bayi_paftasi.pdf", "plan.png", "cizim.dxf", "montaj_paftasi.pdf", "montaj_paftasi.dxf", "yukleme_listesi_asma.xlsx",
        "yukleme_listesi_ters.xlsx", "model.ifc", "montaj_rehberi.html")}
    assert "teklif projesi" in durum["TK-98_kiyas.xlsx"]
    bilgi = (b / "TK-98_bilgi.md").read_text(encoding="utf-8")
    assert "--is-emri" in bilgi and hashlib.sha256(yol.read_bytes()).hexdigest() in bilgi
    assert "| Veranda | taşan: önde 386 × 181, arkada 261 × 130; gömme 1,4 m² |" in bilgi and "| Çatı (paftada) | beşik %33, tek kat panel (antrasit) |" in bilgi
    assert "| Dış ölçü (İş Emri) | 898 × 888 cm, duvar 250 cm |" in bilgi
    for s in ("asma", "ters"):                          # başlık satırında üretim saati var
        sat = lambda p: list(load_workbook(p).active.iter_rows(min_row=2, values_only=True))
        assert sat(b / f"TK-98_yukleme_listesi_{s}.xlsx") == sat(a / f"TK-01_yukleme_listesi_{s}.xlsx"), s
    html = (b / "TK-98_montaj_rehberi.html").read_text(encoding="utf-8")
    ka = (a / "TK-01_montaj_rehberi.html").read_text(encoding="utf-8")
    # İE-15 K6: rehberin altındaki ön onay sayfası görüntüdür, antetinde kod yazar (TK-98 / TK-01): görüntü dışında aynı, sayfa ikisinde de
    kagit = re.compile(r'"src":"data:image/jpeg;base64,[A-Za-z0-9+/=]+"')
    assert len(kagit.findall(html)) == len(kagit.findall(ka)) == 1
    assert kagit.sub('"src":""', html).replace("TK-98", "TK-01").replace("TK98", "TK01") == kagit.sub('"src":""', ka)
    yazi = _yazilar(b)
    # antette kime ait ve m² (D-31 madde 14, Lokman 29 Ekim 2026 13:13; önceden "PORTMAN | Bayi TK-98 / TK-98 | İş Emri"); brüt verandayla (D-49; TK-01 r06, listedeki bina_m2 90,211)
    assert "PORTMAN | Bayi TK-98 / TK-98 | 90,21 m² brüt · 84,53 m² net | İş Emri" in yazi["TK-98_cizim.dxf"] and "'TK-98 " in yazi["TK-98_model.ifc"]
    for ad, t in yazi.items():
        t = re.sub(r"`[0-9a-f]{64}`", "", t)
        assert not any(x in t for x in ("Sahteadi", "Sahtebayi", "XBAYIX9", no[-9:], no[-9:].replace(" ", ""))), ad
        assert ad.endswith(".ifc") or numara.maskele(t) == t, ad          # IFC'nin uzun sayıları (kimlik, koordinat) numara değil


def test_is_emri_kimlik_ve_frenler(tmp_path):
    """Model satırı İş Emri'nden ve Motor'un planından; kayıttaki teklif projesinden yalnız takma ad ve tavan seçenekleri. Tek ev, kod deseni,
    kayıttaki açık ya da kör model, bilinmeyen tavan ve `--is-emri`'siz `--tavan` durdurur; klasöre bir şey yazılmaz."""
    yol = KOK / _model("TK-01")["is_emri"]
    k = U.kayit()
    m, ie = U.talep_modeli("TK-97", yol, None, k)
    assert (m["kume"], m["m2"], m["govde"], m["adim"], m["tavan_secenekleri"]) == ("teklif", "80", "dış ölçü 898,5 × 888,5", "teklif", None)   # D-30
    assert (m["veranda"], m["cati"]) == ("taşan: önde 386 × 181, arkada 261 × 130; gömme 1,4 m²", "beşik %33, tek kat panel (antrasit)")
    assert ie["talep"] == {"bayi": {"kod": "TK97", "ad": "Bayi TK-97"}, "musteri_adi": "TK-97"}
    m1, _ = U.talep_modeli("TK-01", yol, None, k)
    assert m1["tavan_secenekleri"] == ["asma", "ters"]
    ayni = ("takma", "kume", "m2", "govde", "veranda", "cati", "adim", "girdi_sha256")
    assert {a: m1[a] for a in ayni} == {a: m[a] for a in ayni}
    assert U.talep_modeli("TK-97", yol, ["ters"], k)[0]["tavan_secenekleri"] == ["ters"]
    for argv in (["hepsi", "--is-emri", str(yol)], ["AP-19", "--is-emri", str(yol)], ["tk2", "--is-emri", str(yol)], ["TK-2", "--is-emri", str(yol)],
                 ["TK-97", "--is-emri", str(yol), "--tavan", "alçı"], ["AP-19", "--tavan", "asma"], ["TK-97"]):
        with pytest.raises(SystemExit):
            U.main([argv[0], str(tmp_path / "M"), *argv[1:]])
    assert not (tmp_path / "M").exists()


def test_is_emri_revizyonu_kimlikte(tmp_path):
    """Kayıttaki teklif projesine yeni revizyon: kimlik satırı kayıttan değil, verilen İş Emri'nden (geometri hakemi, 28 Ekim 2026: ön veranda
    derinliği 250, eğim %25 ile TK-01 satırı eski ölçüleri yazıyordu)."""
    ie = json.loads((KOK / _model("TK-01")["is_emri"]).read_text(encoding="utf-8"))
    on = next(v for v in ie["verandalar"] if v["cephe"] == "on")
    on["derinlik_cm"] = 250; ie["cati"]["egim_yuzde"] = 25
    yol = tmp_path / "r07.json"; yol.write_text(json.dumps(ie, ensure_ascii=False), encoding="utf-8")
    m, _ = U.talep_modeli("TK-01", yol, None, U.kayit())
    assert "önde 386 × 250" in m["veranda"] and m["cati"].startswith("beşik %25") and m["tavan_secenekleri"] == ["asma", "ters"]


@pytest.mark.parametrize("ad", sorted(str(p.relative_to(KOK)) for g in ("is_emri/**/*.json", "beyin/testler/is_emri_*.json", "araclar/paket/girdi/*.json",
                                                                         "testler/motor/veri/*.json", "testler/cizim/evler/*.json")
                                      for p in KOK.glob(g) if "yapi" in json.loads(p.read_text(encoding="utf-8"))))
def test_is_emri_dis_olcusuz(ad):
    """`yapi.dis_olcu_cm` isteğe bağlı (İE-11): ızgara İş Emri'sinde dış ölçü ve m² Motor'un gövdesinden, `bilgi.md` satırı da (KeyError yok)."""
    m, ie = U.talep_modeli("TK-96", KOK / ad, None, U.kayit())
    assert re.fullmatch(r"dış ölçü [\d,]+ × [\d,]+", m["govde"]) and m["m2"].isdigit(), m["govde"]      # D-30 ile 898,5: ondalık virgülle
    import datetime as dt
    b = U.bilgi_md(m, U.kayit(), {}, [], {"dal": "d", "commit": "c", "temiz": True}, dt.datetime(2026, 10, 28), None, ie, {})
    satir = next(x for x in b.splitlines() if x.startswith("| Dış ölçü (İş Emri) |"))
    assert ("yazılı değil (ızgaradan; Motor: " + m["govde"] + ")" in satir) != bool(ie["yapi"].get("dis_olcu_cm")), satir


@pytest.mark.parametrize("hal", ["dogrulanmadi", "cizemedi"])
def test_k23_teslim_ciktisi_yok(tmp_path, monkeypatch, hal):
    """K23: Motor'un doğrulaması geçmezse (ya da Motor çizemezse) bayi PDF'i, plan görseli, liste, model, montaj paftası ve rehber yazılmaz;
    DXF denetim için yazılır (geometri hakemi, 28 Ekim 2026: montaj paftası yazılıyordu)."""
    gercek = U.cizim

    def sahte(ie, gec):
        if hal == "cizemedi":
            raise ValueError("deneme")
        cz = gercek(ie, gec)
        return cz | {"pdf": None, "neden": "Motor'un doğrulaması geçmedi; teslim PDF'i üretilmedi (deneme)"}
    monkeypatch.setattr(U, "cizim", sahte)
    m, ie = U.talep_modeli("TK-95", KOK / _model("TK-01")["is_emri"], ["asma", "ters"], U.kayit())
    r = U.paket(m, tmp_path / "M", tmp_path / "gec", ie=ie)
    var = {a.split("_", 1)[1] for a, v in r["dosyalar"].items() if v == "Var"}
    assert var == ({"bilgi.md", "cizim.dxf"} if hal == "dogrulanmadi" else {"bilgi.md"})
    assert sorted(p.name for p in (tmp_path / "M" / "prefabrik" / "TK-95").iterdir()) == sorted(f"TK-95_{x}" for x in var)
    for a in ("yukleme_listesi.xlsx", "model.ifc", "montaj_paftasi.pdf", "montaj_paftasi.dxf", "montaj_rehberi.html", "model.glb", "kiyas.xlsx"):
        assert "K23" in r["dosyalar"][f"TK-95_{a}"], a
