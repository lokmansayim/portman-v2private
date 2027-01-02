"""Metrajdan teklif formu (`araclar/teklif_metraj.py`): girdi denetimi, fiyatsız Ek-1, adedi 0 olan satır, taslak."""
import copy

import pytest

from araclar import teklif_metraj as tm

GIRDI = {
    "kod": "TK-00",
    "bilgi": {"Bayi": "Örnek Bayi"},
    "urun": "Tek Kat Çelik Konstrüksiyon Hangar", "alan_m2": 1125,
    "fiyat": {"tutar": 1000000, "kdv_orani": 0},
    "kosullar": {"Teslim süresi": "30 gün", "Teslim şekli": "Fabrika Teslim", "Ödeme şekli": "Nakit"},
    "teknik": [["Çatı", "11 mm OSB + membran"]],
    "kapsam_disi": ["Montaj."],
    "liste": [{"grup": "Çelik karkas", "kalem": "Çelik karkas", "olcu": "", "birim": "kg", "adet": 28000},
              {"grup": "Dış cephe", "kalem": "Boardex", "olcu": "12,5 × 1200 × 2400", "birim": "levha", "adet": 197},
              {"grup": "Dış cephe", "kalem": "Nem bariyeri", "olcu": "", "birim": "paket", "adet": 0}],
}


def test_form_ve_ek_fiyatsiz(tmp_path):
    D = tm.hazirla(copy.deepcopy(GIRDI))
    assert D["eksik"] == [] and [s["kalem"] for s in D["liste"]] == ["Çelik karkas", "Boardex"]       # adedi 0 olan satır yok
    form = tm.form_oku()
    ilk = tm.ilk_sayfa(D, form, "01.12.2026")
    assert "1.000.000,00 TL" in ilk and "TASLAK" not in ilk
    _, bas, satirlar = tm.ek_satirlari(D, form)
    ek = bas + "".join(h for _, _, h in satirlar)
    assert bas.count("<th") == 4 and "fiyat" not in ek.lower() and " TL" not in ek and "28.000" in ek
    yol = tm.pdf_yaz(D, tmp_path / tm.dosya_adi(D, form), form, "01.12.2026")
    import pymupdf
    with pymupdf.open(yol) as doc:
        metin = "".join(s.get_text() for s in doc)
        assert doc.page_count == 2
    assert metin.count("1.000.000,00 TL") == 4 and "Nem bariyeri" not in metin and "Boardex" in metin


def test_bos_deger_durur_taslakta_yazilir():
    G = copy.deepcopy(GIRDI)
    G["kosullar"]["Ödeme şekli"] = ""
    with pytest.raises(ValueError, match="boş değer"):
        tm.hazirla(G)
    D = tm.hazirla(G, taslak=True)
    assert D["eksik"] == ["kosullar.Ödeme şekli"]
    assert "TASLAK" in tm.ilk_sayfa(D, tm.form_oku(), "01.12.2026") and tm.dosya_adi(D, tm.form_oku()).endswith("_TASLAK.pdf")


@pytest.mark.parametrize("degisiklik", [{"bilinmeyen": 1}, {"liste": []}, {"fiyat": {"tutar": -1}},
                                        {"liste": [{"grup": "g", "kalem": "k", "adet": "3"}]}])
def test_hatali_girdi_durur(degisiklik):
    with pytest.raises(ValueError):
        tm.hazirla({**copy.deepcopy(GIRDI), **degisiklik})


def test_statik_rapor_maddesi_her_formda(tmp_path):
    """D-236: "Statik rapor ücretlidir." her çelik formun 05 bölümünün son maddesidir; metin kural dosyasından, girdi yazmasa da."""
    import json
    kural = json.loads(tm.CELIK_FORM_YOLU.read_text(encoding="utf-8"))["sabit_kapsam_disi"]
    assert [m["madde"] for m in kural] == ["Statik rapor ücretlidir."] and all(m["karar"] and m["kaynak"] for m in kural)
    D = tm.hazirla(copy.deepcopy(GIRDI))
    assert D["kapsam_disi"] == ["Montaj.", "Statik rapor ücretlidir."]
    ilk = tm.ilk_sayfa(D, tm.form_oku(), "15.12.2026")
    assert ilk.count("Statik rapor ücretlidir.") == 1 and ilk.index("KAPSAM DIŞI") < ilk.index("Statik rapor ücretlidir.")
    yol = tm.pdf_yaz(D, tmp_path / tm.dosya_adi(D, tm.form_oku()), tm.form_oku(), "15.12.2026")
    import pymupdf
    with pymupdf.open(yol) as doc:
        assert doc[0].get_text().count("Statik rapor ücretlidir.") == 1
    G = copy.deepcopy(GIRDI)
    G["kapsam_disi"] = ["Statik rapor ücretlidir", "Montaj."]                                        # girdi yazmışsa ikinci kez yazılmaz
    assert tm.hazirla(G)["kapsam_disi"] == ["Statik rapor ücretlidir", "Montaj."]


def test_kalin_ve_paketten_cikarilanlar():
    """D-64 kalın kısım, D-234 kırmızı başlık; çıkarılan kalem 04'te satırsa ya da kalın kısım 04'te yoksa form durur."""
    G = {**copy.deepcopy(GIRDI), "kalin": {"Çatı": ["11 mm OSB"]}, "paketten_cikarilanlar": ["Pencereler"]}
    form = tm.form_oku()
    ilk = tm.ilk_sayfa(tm.hazirla(G), form, "29.12.2026")
    assert "<b>11 mm OSB</b> + membran" in ilk
    assert ilk.index(form["paketten_cikarilanlar"]["baslik"]) < ilk.index("<tr class='cikan'><td>• Pencereler") and ilk.count("Pencereler") == 1
    with pytest.raises(ValueError, match="kapsam dışı kalem 04'te de yazıyor"):
        tm.hazirla({**G, "teknik": [["Çatı", "11 mm OSB"], ["Pencereler", "PVC"]]})
    with pytest.raises(ValueError, match="kalın kısım 04'te yok"):
        tm.hazirla({**G, "kalin": {"Çatı": ["trapez"]}})


def test_grup_basligi_turkce_buyuk_harf():
    _, _, satirlar = tm.ek_satirlari(tm.hazirla(copy.deepcopy(GIRDI)), tm.form_oku())
    assert "ÇELİK KARKAS" in satirlar[0][2] and "DIŞ CEPHE" in satirlar[2][2]


@pytest.fixture(scope="module")
def kosu(tmp_path_factory):
    """Ç8801'in Motor koşusu ve onun listesinden form girdisi."""
    import json

    from motor.genel import uret
    d = tmp_path_factory.mktemp("kosu")
    tanim = tm.KOK / "modeller" / "C8801.json"
    assert uret.uret(tanim, d, perspektif=False, bayi=False)["passed"]
    oku = lambda ad: json.loads((d / ad).read_text(encoding="utf-8"))       # noqa: E731
    satirlar = [("Liste", *tm.motor_satiri(s)) for s in oku("C8801_yukleme.json")["satirlar"] if s["adet"] and not s["kalem"].startswith("Toplam")]
    return d, {**copy.deepcopy(GIRDI), "alan_m2": oku("C8801_girdi.json")["bina_m2"], "cizim": {"tanim": str(tanim), "gorunusler": "C8801_gorunusler.png"},
               "liste": [dict(zip(("grup", "kalem", "olcu", "birim", "adet"), s)) for s in satirlar]}


def test_cizim_sayfalari(kosu, tmp_path, monkeypatch):
    """`cizim`: form, kat planı (dikey), görünüş (yatay), Ek-1; planda TASLAK yalnız önizlemede yazar."""
    import pymupdf

    from motor.genel import bayi_gorseli
    d, G = kosu
    yazilan, plan_bayi = [], bayi_gorseli.plan_bayi
    monkeypatch.setattr(bayi_gorseli, "plan_bayi", lambda *a, **k: (yazilan.append(k["taslak_yaz"]), plan_bayi(*a, **k))[1])
    yol = tm.pdf_yaz(tm.hazirla(copy.deepcopy(G)), tmp_path / "f.pdf", tm.form_oku(), "29.12.2026", d)
    with pymupdf.open(yol) as doc:
        assert [s.rect.width > s.rect.height for s in doc][:4] == [False, False, True, False]
        assert f"sayfa 3 / {doc.page_count}" in doc[2].get_text() and len(doc[1].get_images()) == 1
    tm.pdf_yaz(tm.hazirla({**copy.deepcopy(G), "urun": ""}, taslak=True), tmp_path / "t.pdf", tm.form_oku(), "29.12.2026", d)
    assert yazilan == [False, True]


def test_perspektif_sayfasi(kosu, tmp_path, monkeypatch):
    """`cizim.perspektif`: 3. sayfa tanımdan (perspektif, çatı planı, dört görünüş); kuraldan önceki tarihte Motor'un görünüş PNG'si olduğu gibi (BK-171)."""
    import shutil

    import pymupdf

    from motor.genel import perspektif_golgeli as pg
    d, G = kosu
    sayfa, cagri = pg.sayfa, []
    monkeypatch.setattr(pg, "sayfa", lambda t, yol, **k: (cagri.append(t["kod"]), sayfa(t, yol, dpi=50, en=300, kat=1, gok=6, gunes=1))[1])
    form = lambda cizim, ad, klasor=d: tm.pdf_yaz(tm.hazirla({**copy.deepcopy(G), "cizim": cizim}), tmp_path / ad, tm.form_oku(), "29.12.2026", klasor)      # noqa: E731
    with pymupdf.open(form({**G["cizim"], "perspektif": True}, "p.pdf")) as doc:
        assert cagri == ["Ç8801"] and doc[2].rect.width > doc[2].rect.height and len(doc[2].get_images()) == 1
        assert doc[2].get_images()[0][2:4] == (800, 554)
    form(G["cizim"], "g.pdf")                                                                                     # 29 Aralık: kuraldan önce
    assert len(cagri) == 1
    with pytest.raises(ValueError, match="perspektif"):
        tm.hazirla({**copy.deepcopy(G), "cizim": {**G["cizim"], "perspektif": "evet"}})
    kopya = tmp_path / "kosu"                                                                                     # koşunun IFC'si okunmaz: eskiyse sayfa iki ayrı ev göstermez
    shutil.copytree(d, kopya); (kopya / "C8801.ifc").write_text("eski")
    with pymupdf.open(form({**G["cizim"], "perspektif": True}, "y.pdf", kopya)) as a, pymupdf.open(tmp_path / "p.pdf") as b:
        assert a[2].get_pixmap().samples == b[2].get_pixmap().samples


@pytest.mark.parametrize("tarih, cizim, beklenen", [
    ("30.12.2026", {}, False), ("31.12.2026", {}, True), ("02.01.2027", {}, True),                                    # kural tarihle başlar, girdiye yazılmaz
    ("02.01.2027", {"perspektif": False}, False), ("30.12.2026", {"perspektif": True}, True)])                         # Lokman o ev için başka isterse
def test_perspektif_sayfasi_kurali(tarih, cizim, beklenen):
    """D-293 (Lokman, 31 Aralık 2026 12:54:49 UTC: "bu formatı kural haline gedir"): çelik formun 3. sayfası perspektif, çatı planı ve dört görünüş."""
    assert tm.perspektif_kurali(cizim, tarih) is beklenen


def test_cizim_ve_liste_ayni_motor_kosusundan(kosu, tmp_path):
    """K23 ve D-28 madde 1: koşu geçmemişse, tanım, alan ya da liste o koşununki değilse form durur."""
    import json
    import shutil
    d, G = kosu
    yaz = lambda g, klasor=d: tm.pdf_yaz(tm.hazirla(copy.deepcopy(g)), tmp_path / "x.pdf", tm.form_oku(), "29.12.2026", klasor)      # noqa: E731
    with pytest.raises(ValueError, match="görünüş dosyası yok"):
        yaz({**G, "cizim": {**G["cizim"], "gorunusler": "yok.png"}})
    with pytest.raises(ValueError, match="Ek-1 Motor'un listesi değil"):
        yaz({**G, "liste": [{**G["liste"][0], "olcu": G["liste"][0]["olcu"].replace(" kg", "0 kg")}, *G["liste"][1:]]})        # yalnız ağırlık
    with pytest.raises(ValueError, match="alan 1125 m²"):
        yaz({**G, "alan_m2": 1125})
    with pytest.raises(ValueError, match="evinin Motor koşusu değil"):
        yaz({**G, "cizim": {**G["cizim"], "tanim": str(tm.KOK / "modeller" / "C8201.json")}})
    tanim = json.loads((tm.KOK / "modeller" / "C8801.json").read_text(encoding="utf-8"))
    (tmp_path / "t.json").write_text(json.dumps({**tanim, "kat_yuksekligi": tanim["kat_yuksekligi"] + 20}, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="bu tanımla"):
        yaz({**G, "cizim": {**G["cizim"], "tanim": str(tmp_path / "t.json")}})
    kotu = tmp_path / "kotu"
    shutil.copytree(d, kotu)
    v = json.loads((kotu / "validation.json").read_text(encoding="utf-8"))
    (kotu / "validation.json").write_text(json.dumps({**v, "passed": False, "errors": ["deneme"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="K23"):
        yaz(G, kotu)


def test_satir_kg_kapaliysa_listede_agirlik_yok(kosu, tmp_path):
    """BK-170: `satir_kg: false` Ek-1'in çelik satırlarından ağırlığı kaldırır; kalem, birim ve adet yine Motor'unki. Yazılmazsa ağırlık yazar."""
    import re

    import pymupdf
    d, G = kosu
    agirlik = re.compile(r"[\d.]+,\d\d kg")                                       # çelik satırının ağırlığı; "kova 17,5 kg" ölçüdür, kalır
    kgsiz = [{**s, "olcu": " · ".join(o for o in s["olcu"].split(" · ") if not agirlik.fullmatch(o))} for s in G["liste"]]
    assert any(a != b for a, b in zip(G["liste"], kgsiz))
    with pymupdf.open(tm.pdf_yaz(tm.hazirla({**copy.deepcopy(G), "satir_kg": False, "liste": kgsiz}), tmp_path / "k.pdf", tm.form_oku(), "29.12.2026", d)) as doc:
        ek = "".join(p.get_text() for p in list(doc)[3:])
        assert not agirlik.search(ek) and "kova 17,5 kg" in ek
    for g in ({**G, "liste": kgsiz}, {**G, "satir_kg": False}):
        with pytest.raises(ValueError, match="Ek-1 Motor'un listesi değil"):
            tm.pdf_yaz(tm.hazirla(copy.deepcopy(g)), tmp_path / "x.pdf", tm.form_oku(), "29.12.2026", d)
    with pytest.raises(ValueError, match="satir_kg"):
        tm.hazirla({**copy.deepcopy(G), "satir_kg": "yok"})


def test_tek_kat_celikte_malzeme_listesi_verilmez(kosu, tmp_path):
    """D-291: tek kat çelikte bayiye ilk 3 sayfa (form, kat planı, görünüşler). Eski tarihli form ve öteki yapılar Ek-1'le; liste yine Motor'unki."""
    import json

    import pymupdf
    d, G = kosu
    kural = json.loads(tm.CELIK_FORM_YOLU.read_text(encoding="utf-8"))["ek1_verilmez"]
    assert (kural["urun_basi"], kural["baslangic"], kural["karar"]) == ("Tek Kat", "2026-12-30", "D-291") and "malzeme listesini vermeyelim" in kural["kaynak"]

    def metinler(urun, tarih):
        with pymupdf.open(tm.pdf_yaz(tm.hazirla({**copy.deepcopy(G), "urun": urun}), tmp_path / "e.pdf", tm.form_oku(), tarih, d)) as doc:
            return [" ".join(p.get_text(flags=pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES).split()) for p in doc]
    yeni = metinler("Tek Kat Hafif Çelik Yapı", "30.12.2026")
    assert len(yeni) == 3 and yeni[0].endswith("sayfa 1 / 3") and not any("Ek-1" in m or "MALZEME LİSTESİ" in m for m in yeni)
    assert " ".join(kural["fiyat_aciklamasi"].split()) in yeni[0]
    for urun, tarih in (("Tek Kat Hafif Çelik Yapı", "29.12.2026"), ("Çift Kat Hafif Çelik Yapı", "30.12.2026")):
        eski = metinler(urun, tarih)
        assert len(eski) > 3 and "Ek-1'deki malzeme listesiyle" in eski[0] and any("MALZEME LİSTESİ" in m for m in eski[3:])
    with pytest.raises(ValueError, match="Ek-1 Motor'un listesi değil"):
        tm.pdf_yaz(tm.hazirla({**copy.deepcopy(G), "liste": G["liste"][1:]}), tmp_path / "x.pdf", tm.form_oku(), "30.12.2026", d)


def test_urun_ek_satiri_02de_yazar_04te_yinelenmez():
    """BK-170 (Lokman, 30 Aralık 2026 12:35:41 UTC: "Soba Bacasını Ürün Detayına yaz"): ek satır ürünün altında, genel toplamdan önce."""
    form, ek = tm.form_oku(), "Soba Bacası (36 × 36 cm)"
    sayfa = tm.ilk_sayfa(tm.hazirla({**copy.deepcopy(GIRDI), "urun_ek_satirlari": [ek]}), form, "30.12.2026")
    assert sayfa.index("ÜRÜN DETAYI") < sayfa.index(ek) < sayfa.index("Gen. Toplam") and sayfa.count(ek) == 1
    assert ek not in tm.ilk_sayfa(tm.hazirla(copy.deepcopy(GIRDI)), form, "30.12.2026")
    with pytest.raises(ValueError, match="04'te de yazıyor"):
        tm.hazirla({**copy.deepcopy(GIRDI), "urun_ek_satirlari": [GIRDI["teknik"][0][0] + " (ek)"]})
