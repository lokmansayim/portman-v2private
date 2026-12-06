"""İE-48 · Listede malzeme kesit ikonları: hakemin üç ölçüsü.

Lokman, 4 Aralık 2026 05:20:27 UTC, kart "İkonlu listenin doğruluğunu bu üç ölçüyle denetleyeyim mi?" → "Evet, bu üç ölçüyle":
1. İkonun kesiti rehber modelindeki parçanın kesitiyle aynıdır (eşik 0,011 cm). Kütüphane (`kurallar/liste/ikonlar/`) depoya girene
   kadar ve Node / three.js (`THREE_DIR`) yoksa atlanır.
2. 63 m² evin (TK-11 r02) listesinde hangi satırın hangi ikonu aldığı dondurulmuştur (`TK11_r02_esleme.json`; eskiz onayı 3 Aralık 2026
   21:41:10 UTC "Doğru").
3. İkon eklenince sayfanın hiçbir hücresi değişmez: ikonsuz çıktıyla bütün hücreler aynıdır.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from motor import liste_ikon, prefabrik_liste  # noqa: E402

IE = KOK / "testler" / "teklif_formu" / "TK11_r02" / "is_emri.json"
HEDEF = Path(__file__).with_name("TK11_r02_esleme.json")
TEKLIF = ["--tavan", "ters", "--crm", "testler/teklif_formu/TK11/crm_20261123-061938.json", "--istisna",
          "kurallar/fiyat/istisna/2026-11_bayi_listesi.json", "--proje-fiyat", "testler/teklif_formu/TK11/proje_fiyat.json", "--bayi",
          "testler/teklif_formu/TK11_r02/form_girdisi.json", "--tarih", "26.11.2026", "--oneri"]


@pytest.fixture(scope="module")
def liste() -> dict:
    return prefabrik_liste.is_emrinden(json.loads(IE.read_text(encoding="utf-8")))


@pytest.fixture()
def kutuphane(tmp_path, monkeypatch) -> Path:
    """Her ikon için boş bir PNG (ölçü 2 ve 3 çizimi değil eşlemeyi ve sayfayı ölçer)."""
    from PIL import Image
    k = tmp_path / "ikonlar"; k.mkdir()
    for ad in liste_ikon.kural()["ikonlar"]:
        Image.new("RGBA", (8, 8), (0, 0, 0, 255)).save(k / f"{ad}.png")
    monkeypatch.setattr(liste_ikon, "KLASOR", k)
    return k


def hucreler(yol: Path) -> dict:
    from openpyxl import load_workbook
    wb = load_workbook(yol)
    return {ws.title: [[c.value for c in r] for r in ws.iter_rows()] for ws in wb}


def resimler(yol: Path) -> dict:
    from openpyxl import load_workbook
    wb = load_workbook(yol)
    return {ws.title: sorted((im.anchor._from.row + 1, im.anchor._from.col + 1) for im in ws._images) for ws in wb}


def test_kural_dosyasi():
    """Her kalemin ikonu tanımlıdır, her ikon en az bir kalemde kullanılır; söz ve saat yazılıdır (D-183 madde 6)."""
    K = liste_ikon.kural()
    assert set(K["kalemler"].values()) == set(K["ikonlar"])
    assert all(t["tur"] in ("kesit", "gorunus") and t["parca"] for t in K["ikonlar"].values())
    assert "3 Aralık 2026 21:32:30 UTC" in K["kural"]["soz_saati"] and "Doğru" in K["kural"]["eskiz_onayi"]
    assert K["olcu"]["kesit_esigi_cm"] == 0.011


def test_esleme_63m2(liste):
    """Ölçü 2: 63 m² evin listesinde satır ↔ ikon eşlemesi dondurulmuş hedefle aynıdır. 136 satırın 2'si adet 0'dır (yazılmaz);
    kalan 134 satırın 71'i ikonlu, 63'ü ikonsuzdur."""
    hedef = json.loads(HEDEF.read_text(encoding="utf-8"))["satirlar"]
    cikan = [[s["kalem"], s["olcu"], liste_ikon.ikon_adi(s["kalem"], s["olcu"])] for s in liste["satirlar"]]
    assert cikan == hedef
    yazilan = [s for s in liste["satirlar"] if s["adet"] != 0]
    ikonlu = [s for s in yazilan if liste_ikon.ikon_adi(s["kalem"], s["olcu"])]
    assert (len(liste["satirlar"]), len(yazilan), len(ikonlu)) == (136, 134, 71)


def test_eslemesi_olmayan_kalem_ikonsuz():
    """Kod kalem adından tahmin etmez: eşlemede olmayan kalem ikon almaz."""
    assert liste_ikon.ikon_adi("Köşebent", "L 2500") is None
    assert liste_ikon.ikon_adi("Pencere alt panel (120/120)", "100 × 1250 × 800") is None
    assert liste_ikon.ikon_adi("Makas (baş) · ana çatı", "açıklık 8357,5") == "makas_bas"
    assert liste_ikon.ikon_adi("PVC pencere", "120/180") == "pvc_pencere_120_180"


def test_yukleme_listesi_hucreleri_ayni(liste, tmp_path, monkeypatch, kutuphane):
    """Ölçü 3, yükleme listesi: ikonlu ve ikonsuz sayfanın bütün hücreleri aynıdır; ikon yalnız eşlemesi olan satırda, Kalem sütununda."""
    prefabrik_liste.xlsx(liste, tmp_path / "ikonlu.xlsx")
    monkeypatch.setattr(liste_ikon, "KLASOR", tmp_path / "yok")
    prefabrik_liste.xlsx(liste, tmp_path / "ikonsuz.xlsx")
    assert hucreler(tmp_path / "ikonlu.xlsx") == hucreler(tmp_path / "ikonsuz.xlsx")
    assert resimler(tmp_path / "ikonsuz.xlsx") == {"Liste": []}
    bekle = sorted((i + 3, 2) for i, s in enumerate(liste["satirlar"]) if liste_ikon.ikon_adi(s["kalem"], s["olcu"]))
    assert resimler(tmp_path / "ikonlu.xlsx") == {"Liste": bekle} and len(bekle) == 71   # adedi 0 olan 2 satır bu sayfada yazılır; ikisi de ikonsuz kalemdir


def test_fiyatli_liste_hucreleri_ayni(tmp_path, monkeypatch, kutuphane):
    """Ölçü 3, fiyatlı liste (teklifin Excel'i): ikonlu ve ikonsuz dosyada bütün sayfaların bütün hücreleri (formüller dahil) aynıdır;
    seçenek sayfasında 71 ikon vardır ve her biri kendi kaleminin satırındadır."""
    from araclar import teklif
    monkeypatch.chdir(KOK)
    assert teklif.main([str(IE), str(tmp_path / "a"), *TEKLIF]) == 0
    monkeypatch.setattr(liste_ikon, "KLASOR", tmp_path / "yok")
    assert teklif.main([str(IE), str(tmp_path / "b"), *TEKLIF]) == 0
    a, b = tmp_path / "a" / "AP24_teklif.xlsx", tmp_path / "b" / "AP24_teklif.xlsx"
    H = hucreler(a)
    assert H == hucreler(b)
    assert all(not v for v in resimler(b).values())
    R = resimler(a)
    assert [k for k, v in R.items() if v] == ["Ters tavan"] and len(R["Ters tavan"]) == 71
    assert json.loads((tmp_path / "a" / "AP24_teklif.json").read_text(encoding="utf-8")) == json.loads((tmp_path / "b" / "AP24_teklif.json").read_text(encoding="utf-8"))
    for r, c in R["Ters tavan"]:                            # resmin satırındaki kalem eşlemede ikonlu bir kalemdir
        satir = H["Ters tavan"][r - 1]
        assert c == 1 and liste_ikon.ikon_adi(satir[0], satir[1]), satir


def _kutuphane_yok() -> str | None:
    if not (liste_ikon.KLASOR / "kesitler.json").is_file():
        return "ikon kütüphanesi depoda yok (BK-109 main'e girince üretilir)"
    if not (os.environ.get("THREE_DIR") and shutil.which("node")):
        return "Node ve three.js (THREE_DIR) yok"
    return None


@pytest.mark.skipif(_kutuphane_yok() is not None, reason=str(_kutuphane_yok()))
def test_kesitler_rehber_modeliyle_ayni(tmp_path):
    """Ölçü 1: kütüphanedeki her kesit, mihenk taşı evin rehberi yeniden kurulup modelden yeniden ölçülünce aynıdır (eşik 0,011 cm);
    kütüphanedeki PNG'ler de aynı çizimden çıkar."""
    from araclar.liste_ikon import uret
    html = os.environ.get("LISTE_IKON_REHBER")
    if not html:
        r = subprocess.run([sys.executable, "-m", "araclar.paket", "TK-11", str(tmp_path / "paket"), "--is-emri",
                            "araclar/paket/girdi/TK11_r02_rehber.json", "--tavan", "ters"], cwd=KOK, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-2000:]
        html = str(next((tmp_path / "paket").rglob("*rehber*.html")))
    K = liste_ikon.kural()
    kayit = json.loads((liste_ikon.KLASOR / "kesitler.json").read_text(encoding="utf-8"))["kesitler"]
    H = uret.ham(Path(html), K, yalniz_kesit=True)             # kesit geometriden ölçülür; CI'da ekran kartı yoktur, görünüş çizilmez
    esik = K["olcu"]["kesit_esigi_cm"]
    assert set(kayit) == {ad for ad, t in K["ikonlar"].items() if t["tur"] == "kesit"}
    for ad, k in kayit.items():
        yeni = sorted(uret.duzle(H[ad]["seg"], bool(K["ikonlar"][ad].get("genis_yatay"))))
        eski = sorted(k["seg_cm"])
        assert len(yeni) == len(eski), ad
        fark = max(abs(x - y) for a, b in zip(yeni, eski) for x, y in zip(a, b))
        assert fark <= esik, f"{ad}: kesit modelden {fark} cm ayrı"
    for ad in K["ikonlar"]:
        assert (liste_ikon.KLASOR / f"{ad}.png").is_file(), ad
