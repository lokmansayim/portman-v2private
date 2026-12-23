"""İE-41 · rehber.portatifev.com sitesi main'deki koddan (`araclar/paket/site/`; Lokman, 14 Kasım 2026 20:37 UTC kartı "Siteyi main'den kur").

Paketleyici sahneyi değiştirmez, yalnız iç notları çıkarır. CI'da koşan sınamalar (esbuild ve yazı tipi paketleri gerekmez):
- kayıt: dokuz rehber (85 m² 17 Kasım 2026'da, 80 m² sundurmalı 21 Kasım 2026'da, 63 m² 1 Aralık 2026'da, Kerimoğlu 53 m² 2 Aralık
  2026'da (BK-108, D-199); yedisi canlı paketten sabit),
  klasörler eşsiz ve yayındaki üç yol korunur, adda kod yok, girdiler depoda;
- 62 m², kampanyalı ev (TK-04 r08) ve 63 m² ev (TK-11; BK-104, D-196), main'in komutuyla: veride iç not yok (`ortak.YASAK`), sayılar ve
  geometri aynı (metin dışındaki her değer main'in sayfasındakiyle aynı), başlıkta kod yok, ön onay paftasının üst satırı örtülü;
- 63 m² evin kartlarında veriden gelen "Kaynak" satırı ve betikteki `…_kaynak` alanı iç nottur, sitede çıkar; kartın öteki satırları aynen;
- açılış sayfası; `vps/rehber_yayin.sh` ve belirlenimci paket;
- sabit rehber ve sabit oyun (BK-104): klasör önceki paketten bayt bayt, açılış kartı canlıdakiyle aynı;
- render görselleri (46 m² ofis, D-266): galerinin gömülü JPEG'leri `gorsel/galeri_NN.jpg` dosyalarına ayrılır; sayı kayıttaki `render`
  ile tutmazsa paket durur, sabit rehberin sayfası galerisiz üretilir;
- montaj oyunu (İE-45, D-138): oyunun verisi kampanyalı evin main'deki sayfasından, hedef örnek `testler/paket/oyun/veri_80m2-21.json`
  ile aynı; sayfa CSP'li, iç notsuz; GLB'nin kök adından evin kodu çıkar (GLB'nin kendisi CI'da üretilmez: tarayıcıda WebGL gerekir).
Betik katı (esbuild) ve tam site `REHBER_SITE_ESBUILD` ve `REHBER_SITE_NPM` verilirse koşar; tarayıcı denemesi `araclar/paket/site/dene.js`.
"""
from __future__ import annotations

import io
import json
import os
import re
import struct
import subprocess
from pathlib import Path

import pytest

from araclar.paket.site import oyun, ortak, temizle, uret

KOK = Path(__file__).resolve().parents[2]
KAYIT = uret.kayit()
R = {r["klasor"]: r for r in KAYIT["rehberler"]}
ESBUILD, NPM = os.environ.get("REHBER_SITE_ESBUILD"), os.environ.get("REHBER_SITE_NPM")


def _veri(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="pafta">(.*?)</script>', html, re.S).group(1).replace("<\\/", "</"))


def _yapraklar(x, yol=()):
    """Metin dışındaki her değer (sayı, mantık, boş) yoluyla; iç kaynak alanları hariç."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in temizle.ATILAN_ANAHTAR:
                yield from _yapraklar(v, yol + (k,))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _yapraklar(v, yol + (i,))
    elif not isinstance(x, str):
        yield yol, x


def test_kayit():
    kl = [r["klasor"] for r in KAYIT["rehberler"]]
    assert len(kl) == len(set(kl)) == 13 and {"62m2", "80m2", "80m2-21"} <= set(kl)     # yayındaki yollar korunur
    for r in KAYIT["rehberler"]:
        assert re.fullmatch(r"[a-z0-9-]+", r["klasor"]) and not re.search(r"\b(TK|AP|PK|PA|HD)-?\d", r["ad"]), r
        assert (KOK / (r.get("veri") or r["is_emri"])).exists(), r
        assert isinstance(r["adim"], int) and isinstance(r["pafta"], bool)
        assert not ortak.bulgular(r["ad"] + temizle.not_metni(r))
    for o in KAYIT.get("oyunlar", []):                                       # İE-45: oyun bir İş Emri rehberinden, klasörü eşsiz
        assert re.fullmatch(r"[a-z0-9-]+", o["klasor"]) and o["klasor"] not in kl and R[o["rehber"]].get("kod")
        assert 1 <= o["kapak_adim"] <= R[o["rehber"]]["adim"] and not ortak.bulgular(o["ad"])


@pytest.fixture(scope="module")
def sayfalar(tmp_path_factory):
    g = tmp_path_factory.mktemp("site")
    return {k: uret.ham_sayfa(R[k], g / k).read_text(encoding="utf-8") for k in ("62m2", "80m2-21", "63m2", "53m2", "71m2")}


@pytest.mark.parametrize("kl", ["62m2", "80m2-21", "63m2", "53m2", "71m2"])
def test_veri_temiz_sahne_ayni(sayfalar, kl):
    from PIL import Image
    r = R[kl]
    ham = sayfalar[kl]
    html, pafta, oz = temizle.sayfa(ham, r, esbuild=None)
    a, b = _veri(ham), _veri(html)
    assert not ortak.bulgular(json.dumps(b, ensure_ascii=False)), ortak.bulgular(json.dumps(b, ensure_ascii=False))[:5]
    assert dict(_yapraklar(a)) == {k: v for k, v in _yapraklar(b)}          # sayılar ve geometri aynı
    assert set(a) - set(b) <= temizle.ATILAN_ANAHTAR and oz["adim"] == a["N"] == r["adim"]
    assert b["kod"] == b["kabuk"]["proje"] == r["ad"] and b["kabuk"]["chip"] == a["kabuk"]["chip"]
    assert f"<h1>{r['ad']} · Montaj Rehberi</h1>" in html and f'<p class="note">{temizle.not_metni(r)}</p>' in html
    assert "googleapis" not in html and "jsdelivr" not in html and "data:image/jpeg" not in html
    assert "prefabrik prefabrik" not in html                                  # 62 m² açıklaması (CIO, 14.11 23:09)
    assert (pafta is not None) == r["pafta"]
    if pafta:
        im = Image.open(io.BytesIO(pafta)).convert("L")
        assert im.size == temizle.PAFTA_BOYU and im.crop(temizle.PAFTA_ORTU).getextrema() == (255, 255)   # üst satır örtülü
        assert "gorsel/onay_pafta.jpg" in html


def test_galeri_ayir():
    """Render görselleri (D-266; Lokman, 20 Aralık 2026 10:17:59 UTC "onaylıyorum artık direk canlıya bu şekilde alabiliriz"): sayfaya
    gömülü JPEG'ler ayrı dosyaya iner, dizide yol ve başlık kalır; görsel sayısı kayıttaki `render` ile tutmazsa (Blender yoksa
    `araclar.paket` galerisiz sayfa yazar) site durur. Sabit rehberin sayfası galerisiz üretilir."""
    import base64
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (4, 3), (200, 10, 10)).save(b, "JPEG")
    uri = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode("ascii")
    gal = json.dumps([[uri, "Ön-soldan"], [uri, "Dere kesiti: </x>"]], ensure_ascii=False).replace("</", "<\\/")
    html = f'<script type="module">\nconst GORSELLER = {gal};\nconst X = 1;</script>'
    yeni, dosya = temizle.galeri_ayir(html, 2)
    assert [d[0] for d in dosya] == ["gorsel/galeri_01.jpg", "gorsel/galeri_02.jpg"] and dosya[1][1] == b.getvalue()
    assert "data:image" not in yeni and yeni.endswith('const GORSELLER = [["gorsel/galeri_01.jpg", "Ön-soldan"], '
                                                      '["gorsel/galeri_02.jpg", "Dere kesiti: <\\/x>"]];\nconst X = 1;</script>')
    with pytest.raises(ortak.SiteHatasi, match="BLENDER_PY"):
        temizle.galeri_ayir("const GORSELLER = [];", 7)
    with pytest.raises(ortak.SiteHatasi, match="0 beklenirdi"):
        temizle.galeri_ayir(html, 0)
    with pytest.raises(ortak.SiteHatasi, match="1 beklenirdi"):
        temizle.galeri_ayir(html + html, 2)
    assert temizle.galeri_ayir("const GORSELLER = [];", 0) == ("const GORSELLER = [];", [])
    assert uret.galeri_sayisi({**R["46m2-ofis"], "sabit": False}) == R["46m2-ofis"]["render"] == 7 and R["46m2-ofis"]["kod"] == "TK-22"
    assert uret.galeri_sayisi(R["46m2-ofis"]) == 0 == uret.galeri_sayisi(R["63m2"])      # sabit rehber yeniden çizilmez
    assert [r["klasor"] for r in KAYIT["rehberler"] if r.get("render")] == ["46m2-ofis"]


def test_63m2_kaynak_satirlari(sayfalar):
    """63 m² evin (BK-104) kubbe ve çatı parçalarının kartında veriden gelen ["Kaynak", "…"] satırı iç nottur (üretim çizimi, okuma notu):
    sitede satır bütünüyle çıkar, kartın öteki satırları aynen kalır. Kural öteki rehberlerin betikteki "Kaynak" satırı kuralıyla aynıdır."""
    ham = sayfalar["63m2"]
    html, _, oz = temizle.sayfa(ham, R["63m2"], esbuild=None)
    a, b = _veri(ham), _veri(html)
    n = 0
    for x, y in zip(a["ek"], b["ek"], strict=True):
        sa, sb = x.get("satir") or [], y.get("satir") or []
        n += sum(1 for s in sa if s[0] == "Kaynak")
        assert [s[0] for s in sb] == [s[0] for s in sa if s[0] != "Kaynak"], x.get("ad")
    assert n == 28 and '"Kaynak"' not in json.dumps(b, ensure_ascii=False)
    assert oz["chip"] == "63,77 m² brüt · 60,76 m² net" and "<h1>63 m² 2+1 · Montaj Rehberi</h1>" in html
    assert temizle.kaynak_satiri(["Kaynak", "x"]) and not temizle.kaynak_satiri(["Liste", "x"]) and not temizle.kaynak_satiri("Kaynak")


def test_betikte_kaynak_alani():
    """Betikteki sabit nesnede `…_kaynak: "…"` alanı iç nottur (Z damlalığın mastiği; BK-100'de iki rehberin ortak nesnesine taşındı).
    Alan ve onu okuyan "Kaynak" satırı çıkar; nesnenin öteki alanları ve kartın öteki satırları aynen kalır. esbuild gerekmez."""
    js = ('const Z_DAMLA={gorev:"duvardan süzülen suyu sacın üstüne akıtır",mastik_bu:"duvarla Z damlalık arasına sıkılır",'
          'mastik_kaynak:"Lokman, 20.11.2026 12:53:18: araya mastik sıkılıyor"};'
          'add({kod:null,ad:"Silikonize mastik",satir:[["Bu parça",Z_DAMLA.mastik_bu],["Liste",LS.mastik],["Kaynak",Z_DAMLA.mastik_kaynak]]});')
    assert ortak.bulgular(js)
    for desen, yeni, _ad in temizle.JS_DEGISIM:
        js = re.sub(desen, yeni, js, flags=re.S)
    assert js == ('const Z_DAMLA={gorev:"duvardan süzülen suyu sacın üstüne akıtır",mastik_bu:"duvarla Z damlalık arasına sıkılır"};'
                  'add({kod:null,ad:"Silikonize mastik",satir:[["Bu parça",Z_DAMLA.mastik_bu],["Liste",LS.mastik]]});')
    assert not ortak.bulgular(js)


def test_kampanyali_basliginda_brut_ve_net(sayfalar):
    html, _, _ = temizle.sayfa(sayfalar["80m2-21"], R["80m2-21"], esbuild=None)
    assert '<span class="chip">77,95 m² brüt · 73,04 m² net</span>' in html


def test_acilis():
    oz = {r["klasor"]: {"spec": ["a", "b", "c", "d", "e", "f"], "adim": r["adim"], "chip": "1 m²"} for r in KAYIT["rehberler"]}
    s = uret.acilis_sayfasi(KAYIT["rehberler"], oz)
    assert re.findall(r'<a class="kart" href="([^"]+)/">', s) == [r["klasor"] for r in KAYIT["rehberler"]]
    assert "Content-Security-Policy" in s and "__" not in s and not ortak.bulgular(s)
    # oyunun kartı rehber kartlarının önünde; rehber kartları aynen (sabit rehberin kartı canlıdakiyle aynı kalır)
    ov = {o["klasor"]: {"ad": R[o["rehber"]]["ad"], "adimlar": [0] * R[o["rehber"]]["adim"]} for o in KAYIT["oyunlar"]}
    s2 = uret.acilis_sayfasi(KAYIT["rehberler"], oz, KAYIT["oyunlar"], ov)
    assert re.findall(r'<a class="kart" href="([^"]+)/">', s2) == ["oyun"] + [r["klasor"] for r in KAYIT["rehberler"]]
    assert all(uret.kart_html(r, oz[r["klasor"]]) in s2 for r in KAYIT["rehberler"])
    assert '<span class="ac">Oyunu aç</span>' in s2 and "oyun/gorsel/kapak.jpg" in s2 and not ortak.bulgular(s2)


def test_yayin_betigi_ve_paket(tmp_path):
    betik = KOK / "vps" / "rehber_yayin.sh"
    assert subprocess.run(["bash", "-n", str(betik)]).returncode == 0
    assert betik.read_text(encoding="utf-8").count("# __PAKET_YERI__") == 1
    ozet = []
    for i in range(2):
        site = tmp_path / f"site{i}"
        (site / "a").mkdir(parents=True)
        (site / "index.html").write_text("<!doctype html><p>açılış</p>\n", encoding="utf-8")
        (site / "a" / "index.html").write_text("<!doctype html><p>rehber</p>\n", encoding="utf-8")
        cikti = tmp_path / f"cikti{i}"
        cikti.mkdir()
        sha, kur = ortak.paketle_ve_kur(site, cikti, mtime=KAYIT["mtime"])
        assert subprocess.run(["bash", "-n", str(kur)]).returncode == 0 and f"PAKET_SHA256='{sha}'" in kur.read_text(encoding="utf-8")
        ozet.append(sha)
    assert ozet[0] == ozet[1]                                                # belirlenimci


def test_63m2_sekmelerin_yazisi_aynen(sayfalar):
    """Site aracı 63 m² sekmelerinin onaylı yazısını değiştirmez (BK-158, 22 Aralık 2026). Alt notun kuralı sekmelerin açıklamasını da eziyordu
    ("Pencere düzeni" yayında 20 Aralık'tan beri böyleydi); "deneme" sözü geçen düğme yazısı da boş kalıyordu."""
    ham = sayfalar["63m2"]
    html, _, _ = temizle.sayfa(ham, R["63m2"], esbuild=None)
    a, b = _veri(ham), _veri(html)
    for k in ("dis_renkler", "pencere_duzeni", "hava_testi", "fener"):
        assert a[k] == b[k], k
    assert b["hava_testi"]["delik_ac"] == "Deneme: çatıya delik aç" and "denemez" in b["hava_testi"]["dikkat"]
    assert b["fener"]["baslik"] == "Bitmiş bina" and "Elektrik ve su tesisatı bu modelde yoktur" in b["fener"]["dikkat"]      # BK-162
    for x in ("PDZ.aciklama", "HT.aciklama", "HT.delik_aciklama"):
        assert html.count(f'<p class="note">${{{x}}}</p>') == ham.count(f'<p class="note">${{{x}}}</p>') == 1, x
    fener = '<p class="note" style="margin-bottom:8px">${FN.aciklama}</p>'
    assert html.count(fener) == ham.count(fener) == 1
    assert html.count(temizle.not_metni(R["63m2"])) == 2                      # alt not: kabukta ve sayfanın verisinde


def _yorumsuz(js: str) -> str:
    """Betiğin yorumları çıkmış hâli (CI'da esbuild yok). Tırnaklı metin ve şablon metni olduğu gibi kalır; onlar siteye de gider."""
    return re.sub(r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|(//[^\n]*|/\*.*?\*/)""", lambda m: "" if m.group(1) else m.group(0), js, flags=re.S)


@pytest.mark.parametrize("dosya", ["hava_testi.js", "fener.js"])
def test_sekme_betiginde_yasak_soz_yok(dosya):
    """"Hava testi" ve "Fener" sekmelerinin betiği siteye yorumsuz gider; kalan kodda sitenin yasak sözü bulunmaz. Betik katı CI'da koşmaz (esbuild yok);
    bu yüzden yasak söz taşıyan iç ad (`motor`) 22 Aralık 2026'da `main`'e girdi ve site paketi kurulamadı (BK-158)."""
    js = (KOK / "araclar" / "paket" / "rehber" / dosya).read_text(encoding="utf-8")
    kod = _yorumsuz(js)
    assert 0 < len(kod) < len(js)                                             # yorumlar çıktı, kod kaldı
    assert not ortak.bulgular(kod), ortak.bulgular(kod)[:5]
    assert ortak.bulgular(kod + "\nlet motor = null;")                        # ölçü kör değil


@pytest.mark.skipif(not (ESBUILD and NPM), reason="REHBER_SITE_ESBUILD ve REHBER_SITE_NPM yok (esbuild, three-0.160.0, fontsource)")
def test_sayfa_tam(sayfalar, tmp_path):
    for kl, ham in sayfalar.items():
        html, pafta, _ = temizle.sayfa(ham, R[kl], ESBUILD)
        assert "__CSP__" not in html and "Content-Security-Policy" in html
        addon = temizle.klasor_yaz(html, pafta, tmp_path / kl, Path(NPM))
        assert addon and (tmp_path / kl / "js" / "three.module.js").exists() and (tmp_path / kl / "yazi" / "yazi.css").exists()
    v, o = json.loads(OYUN_HEDEF.read_text(encoding="utf-8")), KAYIT["oyunlar"][0]
    addon = oyun.klasor_yaz(v, o, _glb("TK-04"), "TK-04", tmp_path / "oyun", Path(NPM), ESBUILD)
    assert "utils/BufferGeometryUtils.js" in addon and (tmp_path / "oyun" / "js" / "addons" / "utils" / "BufferGeometryUtils.js").exists()
    assert (tmp_path / "oyun" / "ev.glb").exists() and "Content-Security-Policy" in (tmp_path / "oyun" / "index.html").read_text(encoding="utf-8")


OYUN_HEDEF = KOK / "testler" / "paket" / "oyun" / "veri_80m2-21.json"


def test_oyun_verisi_hedef(sayfalar):
    """İE-45 (D-138): oyunun verisi (kartlar, ipuçları, oda bilgisi, kamera) kampanyalı evin main'deki rehberinden; hedef örnekle aynı."""
    o = next(o for o in KAYIT["oyunlar"] if o["rehber"] == "80m2-21")
    v = oyun.veri(oyun.rehber_verisi(sayfalar["80m2-21"], R["80m2-21"]), R["80m2-21"], o)
    assert v == json.loads(OYUN_HEDEF.read_text(encoding="utf-8"))
    assert [a["i"] for a in v["adimlar"]] == list(range(1, 22)) and sum(a["oda"] for a in v["adimlar"]) == 6
    assert not ortak.bulgular(json.dumps(v, ensure_ascii=False))


def test_oyun_sayfasi():
    v = json.loads(OYUN_HEDEF.read_text(encoding="utf-8"))
    o = KAYIT["oyunlar"][0]
    s = oyun.sayfa(v, o)
    assert s.startswith("<!doctype html>") and "Content-Security-Policy" in s and "connect-src 'self'" in s
    assert not re.search(r"__[A-Z]+__", s) and len(re.findall(r"'sha256-[^']+'", s)) == 2
    gomulu = re.search(r'<script type="application/json" id="veri">(.*?)</script>', s, re.S).group(1)
    assert json.loads(gomulu.replace("<\\/", "</")) == v
    assert "fetch('ev.glb')" in s and '"three": "./js/three.module.js"' in s and 'href="../80m2-21/"' in s
    assert "<title>PortatifEv · Evi kendin kur · 80 m² 2+1</title>" in s
    v2 = json.loads(json.dumps(v))
    v2["adimlar"][0]["ipucu"] = "Lokman böyle dedi"
    with pytest.raises(ortak.SiteHatasi):                                    # son kapı: iç not geçen oyun sayfası pakete girmez
        oyun.sayfa(v2, o)


def _glb(ad: str, ek: str = "") -> bytes:
    j = json.dumps({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
                    "nodes": [{"name": ad, "children": [1]}, {"name": "01 Alt çerçeve" + ek, "extras": {"ackapa": {"tip": "don", "max": 1.2}}}],
                    "buffers": [{"byteLength": 8}]}).encode()
    j += b" " * (-len(j) % 4)
    b = bytes(range(8))
    return (b"glTF" + struct.pack("<II", 2, 28 + len(j) + len(b)) + struct.pack("<II", len(j), 0x4E4F534A) + j
            + struct.pack("<II", len(b), 0x004E4942) + b)


def test_glb_kok_adi():
    g = oyun.glb_temizle(_glb("TK-04"), "TK-04")
    n = struct.unpack("<I", g[12:16])[0]
    j = json.loads(g[20:20 + n])
    assert j["nodes"][0]["name"] == "ev" and j["nodes"][1]["extras"]["ackapa"]["max"] == 1.2
    assert struct.unpack("<I", g[8:12])[0] == len(g) and n % 4 == 0 and g.endswith(bytes(range(8)))
    assert "tk-0" not in g[20:20 + n].decode().lower()
    with pytest.raises(ortak.SiteHatasi):
        oyun.glb_temizle(_glb("TK-04", " (Lokman)"), "TK-04")


def test_sabit_rehber_kaydi():
    """Sabit rehber (17 Kasım 2026): klasörü canlı paketten bayt bayt gelir; kayıtta paketin sürümü ve sha'sı durur."""
    sabit = [r for r in KAYIT["rehberler"] if r.get("sabit")]
    if sabit:
        sp = KAYIT["sabit_paket"]
        assert re.fullmatch(r"[0-9a-f]{64}", sp["sha256"]) and re.fullmatch(r"\d{14}", sp["surum"])
    with pytest.raises(ortak.SiteHatasi, match="--onceki"):
        uret.sabit_dosyalar({"rehberler": [{"sabit": True}], "sabit_paket": {"sha256": "0" * 64}}, None)
    assert uret.sabit_dosyalar({"rehberler": [{"klasor": "a"}]}, None) == {}
    with pytest.raises(ortak.SiteHatasi, match="--onceki"):                  # sabit oyun da önceki paketi ister (BK-104)
        uret.sabit_dosyalar({"rehberler": [{"klasor": "a"}], "oyunlar": [{"sabit": True}], "sabit_paket": {"sha256": "0" * 64}}, None)


def test_sabit_kopya(tmp_path):
    """Sabit rehberin ve sabit oyunun (BK-104, D-196) klasörü önceki paketten bayt bayt yazılır; başka klasörün dosyası karışmaz. Önceki
    pakette klasör yoksa ya da açılış kartı canlıdakinden farklıysa paket üretilmez."""
    eski = {"index.html": "<a>kart oyun</a><a>kart a</a>".encode(), "oyun/index.html": b"<p>oyun</p>", "oyun/ev.glb": bytes(range(200)),
            "oyun/js/addons/x.js": b"x", "a/index.html": b"<p>a</p>", "oyunlar/index.html": b"<p>baska</p>", "SHA256SUMS": b"-"}
    assert uret.sabit_kopya(eski, "oyun", tmp_path, "<a>kart oyun</a>", ne="oyun") == 3
    assert sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file()) == ["oyun/ev.glb", "oyun/index.html", "oyun/js/addons/x.js"]
    assert (tmp_path / "oyun" / "ev.glb").read_bytes() == bytes(range(200))
    assert uret.sabit_kopya(eski, "a", tmp_path, "<a>kart a</a>") == 1 and (tmp_path / "a" / "index.html").read_bytes() == b"<p>a</p>"
    with pytest.raises(ortak.SiteHatasi, match="önceki pakette bu oyun yok"):
        uret.sabit_kopya(eski, "oyun2", tmp_path, "<a>kart oyun</a>", ne="oyun")
    with pytest.raises(ortak.SiteHatasi, match="sabit oyunun kartı değişmez"):
        uret.sabit_kopya(eski, "oyun", tmp_path, "<a>yeni kart</a>", ne="oyun")
    with pytest.raises(ortak.SiteHatasi, match="sabit rehberin kartı değişmez"):
        uret.sabit_kopya(eski, "a", tmp_path, "<a>yeni kart</a>")


def test_kayitta_oyun_sabit():
    """BK-104 (D-196): 63 m² rehber eklenirken canlıdaki oyun aynen kalır; kayıtta oyun sabittir ve nedeni yazar."""
    o = KAYIT["oyunlar"][0]
    assert o.get("sabit") is True and "Lokman'ın sözüyle" in o["aciklama"] and R[o["rehber"]].get("sabit") is True
    assert [r["klasor"] for r in KAYIT["rehberler"] if not r.get("sabit")] == []


def test_yayinda_olmayan_rehber_siteye_girmez():
    """`yayinda`: false olan rehber kayıtta kalır, siteye girmez. 53 m² 6 Aralık 2026'da açıldı (Lokman, kart 06:33:19 UTC); 71 m² 8 Aralık
    2026'da, 63 m² 508 parçaya göre yeniden üretildikten sonra (D-224)."""
    assert [r["klasor"] for r in uret.yayindaki(KAYIT)["rehberler"] if not r.get("sabit")] == []
    assert "yayinda" not in R["53m2"] and "06:33:19" in R["53m2"]["kaynak"]
    assert "yayinda" not in R["71m2"] and "08:06:11" in R["71m2"]["kaynak"] and "D-224" in R["71m2"]["kaynak"]
    k = {"rehberler": [{"klasor": "a"}, {"klasor": "b", "yayinda": False}, {"klasor": "c", "yayinda": True}], "mtime": 1}
    assert [r["klasor"] for r in uret.yayindaki(k)["rehberler"]] == ["a", "c"] and len(k["rehberler"]) == 3


def test_onceki_paket(tmp_path):
    site = tmp_path / "site"
    (site / "a" / "gorsel").mkdir(parents=True)
    (site / "index.html").write_text("<p>açılış</p>\n", encoding="utf-8")
    (site / "a" / "index.html").write_text("<p>rehber</p>\n", encoding="utf-8")
    (site / "a" / "gorsel" / "kapak.jpg").write_bytes(bytes(range(256)))
    sha, kur = ortak.paketle_ve_kur(site, tmp_path, mtime=KAYIT["mtime"])
    for kaynak in (kur, tmp_path / "rehber_paket.tgz"):
        d = ortak.onceki_paket(kaynak, sha)
        assert d["a/gorsel/kapak.jpg"] == bytes(range(256)) and d["index.html"] == "<p>açılış</p>\n".encode()
        assert set(d) == {"index.html", "a/index.html", "a/gorsel/kapak.jpg", "SHA256SUMS"}
    with pytest.raises(ortak.SiteHatasi, match="sha256"):
        ortak.onceki_paket(kur, "0" * 64)
