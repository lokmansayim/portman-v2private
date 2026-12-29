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


def test_cizim_sayfalari(tmp_path):
    """`cizim`: form, kat planı (dikey), görünüş (yatay), Ek-1; planda TASLAK satırı yok (Motor'un varsayılanı değişmez)."""
    import json

    import pymupdf
    tanim = tm.KOK / "modeller" / "C8801.json"
    gorunus = tmp_path / "g.png"
    pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20)).save(gorunus)
    G = {**copy.deepcopy(GIRDI), "cizim": {"tanim": str(tanim), "gorunusler": str(gorunus)}}
    yol = tm.pdf_yaz(tm.hazirla(G), tmp_path / "f.pdf", tm.form_oku(), "29.12.2026", tmp_path)
    with pymupdf.open(yol) as doc:
        assert [s.rect.width > s.rect.height for s in doc] == [False, False, True, False]
        assert "sayfa 3 / 4" in doc[2].get_text() and len(doc[1].get_images()) == 1
    with pytest.raises(ValueError, match="görünüş dosyası yok"):
        tm.pdf_yaz(tm.hazirla({**G, "cizim": {"tanim": str(tanim), "gorunusler": "yok.png"}}), tmp_path / "h.pdf", None, None, tmp_path)
    assert json.loads(tanim.read_text(encoding="utf-8"))["kod"]
