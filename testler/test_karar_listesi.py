"""Karar listesi koddan üretilir (D-262, BK-154).

Hakem: depodaki karar dosyaları. Ölçü: üretilen listede her karar dosyası bir kez görünür (eksik 0, çift numara 0),
her dosyanın başlığı dosya adıyla tutar; numara komutu main'de ve açık PR'larda kullanılmamış numarayı verir.
"""
import importlib.util
import re
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("karar_listesi", KOK / "araclar" / "karar_listesi.py")
K = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(K)


def test_her_karar_dosyasi_listede_bir_kez():
    dosyalar = sorted(p.name for p in (KOK / "KARARLAR").glob("[Dd]-*.md"))
    ks = K.kararlar()
    assert len(dosyalar) >= 240                                   # 19 Aralık 2026: 239 karar + D-262
    assert sorted(k["dosya"] for k in ks) == dosyalar             # eksik 0, fazla 0
    nolar = [k["no"] for k in ks]
    assert len(set(nolar)) == len(nolar)                          # çift numara 0
    assert nolar == sorted(nolar)


def test_baslik_dosya_adiyla_tutar():
    assert K.denetle() == []
    for k in K.kararlar():
        assert k["baslik"], k["dosya"]


def test_tablo_her_karari_bir_satirda_verir():
    metin = K.tablo()
    satirlar = re.findall(r"^\| \[(D-\d+)\]\((D-\d+)\.md\) \| .+ \|$", metin, flags=re.M)
    assert len(satirlar) == len(K.kararlar())
    assert all(a == b for a, b in satirlar)
    assert "| [D-262](D-262.md) | Karar listesi elle yazılmaz" in metin


def test_denetim_bozuk_basligi_ve_cift_numarayi_bulur(tmp_path):
    (tmp_path / "KARARLAR").mkdir()
    (tmp_path / "docs" / "is_emirleri").mkdir(parents=True)
    (tmp_path / "KARARLAR" / "D-01.md").write_text("# D-01 · ilk karar\n", encoding="utf-8")
    (tmp_path / "KARARLAR" / "D-02.md").write_text("# D-03 · yanlış numara\n", encoding="utf-8")
    (tmp_path / "KARARLAR" / "d-01.md").write_text("# D-01 · aynı numara\n", encoding="utf-8")
    (tmp_path / "KARARLAR" / "README.md").write_text("# Karar defteri\n", encoding="utf-8")
    hatalar = K.denetle(tmp_path)
    assert any(h.startswith("D-02.md: ilk satır") for h in hatalar)
    assert any(h.startswith("D-01: iki dosya") for h in hatalar)
    assert any(h.startswith("d-01.md: dosya adı") for h in hatalar)


def test_numaralar_dosya_yolundan_ve_pr_basligindan():
    n = K.numaralar(
        ["KARARLAR/D-261.md", "KARARLAR/README.md", "docs/is_emirleri/BK-153.md", "docs/is_emirleri/IE-04-canli.md",
         "motor/dxf_out.py", "KARARLAR/muhurlu.json"],
        ["BK-152 (D-260): prefabrikte parapetli kırma çatı", "İE-43 PR-13: disk arşivi", "TK-21 teklifi, PR-2"])
    assert n == {"D": {260, 261}, "BK": {152, 153}, "İE": {4, 43}}


def test_siradaki_bos_butun_kaynaklarin_en_buyugunden_sonra():
    ana = K.numaralar(["KARARLAR/D-258.md", "docs/is_emirleri/BK-150.md", "docs/is_emirleri/IE-48.md"])
    pr1 = K.numaralar(["KARARLAR/D-259.md", "docs/is_emirleri/BK-151.md"])
    pr2 = K.numaralar([], ["BK-153 (D-261): kırma çatının çelik karkası"])
    assert K.siradaki_bos(ana) == {"D": 259, "BK": 151, "İE": 49}
    assert K.siradaki_bos(ana, pr1, pr2) == {"D": 262, "BK": 154, "İE": 49}
    assert K.siradaki_bos({}) == {"D": 1, "BK": 1, "İE": 1}


def test_yerel_numara_depodaki_son_dosyadan_sonra():
    bos = K.siradaki_bos(K.numaralar(K.yerel_yollar()))
    assert bos["D"] == max(k["no"] for k in K.kararlar()) + 1
    assert bos["BK"] >= 155 and bos["İE"] >= 49


def test_liste_depoya_yazilmaz(tmp_path, capsys):
    assert K.main(["--yaz", str(KOK / "KARARLAR" / "LISTE.md")]) == 1
    assert not (KOK / "KARARLAR" / "LISTE.md").exists()
    assert K.main(["--yaz", str(tmp_path / "liste.md")]) == 0
    assert (tmp_path / "liste.md").read_text(encoding="utf-8") == K.tablo()


def test_defter_notu_ve_is_emri_komutu_komutu_gosterir():
    defter = (KOK / "KARARLAR" / "README.md").read_text(encoding="utf-8")
    assert defter.count("araclar/karar_listesi.py") >= 2          # karar tablosunun ve numara defterinin başında
    komut = (KOK / ".claude" / "skills" / "is-emri" / "SKILL.md").read_text(encoding="utf-8")
    assert "araclar/karar_listesi.py numara" in komut
