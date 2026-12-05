"""BK-111, D-204: "Ters mahya kenar kutusu"nun adı her çıktıda "Metal tahta".

Lokman, 27 Ekim 2026 10:33 (C1.9); 2 Aralık 2026 20:33:19 UTC: "ters mahya kenar kutusu bundan sonra metal tahta olacak onuda ters mahyaya
geçiriyoruz"; 4 Aralık 2026 14:06:40 UTC: "lütfen rica ediyorum artık şunu değiştir 'Ters mahya kenar kutusu' 'Metal Tahta' olarak geçiyor".

Hakem: satırın adı tek yerden (`kurallar/liste/kurallar.json › ters_mahya_kenar_kutusu.deger.ad`); güncel kitapla üretilen listede, fiyatlı
listede ve teklifte eski ad 0 kez geçer; adet ve ölçü aynı kalır; adı yazmayan dondurulmuş set (0.19) eski adı yazar (D-07).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from motor import prefabrik_liste as PL  # noqa: E402

ESKI = re.compile(r"kenar\s+kutu", re.I)
AD, OLCU = "Metal tahta", "L 21 × 40 × 21 × 2800"
KITAP = json.loads((KOK / "kurallar" / "liste" / "kurallar.json").read_text(encoding="utf-8"))


def test_ad_kural_dosyasinda_tek_yerde():
    k = KITAP["ters_mahya_kenar_kutusu"]
    assert k["deger"]["ad"] == AD and k["deger"]["boyut"] == OLCU and k["deger"]["ters_mahya_basina"] == 2
    assert "14:06:40" in k["kaynak"] and "20:33:19" in k["kaynak"] and "D-204" in k["kaynak"]
    # çeviri çifti kalktı: ad artık satırın kendisinde, ikinci bir kaynak yok
    assert not any(ESKI.search(e) or y == AD for e, y in KITAP["urun_adlari"]["deger"]["degistir"])
    # prefabrik liste kitabın sabit setini (0.19) okur; adı kendi kural dosyasından alır. İki dosyadaki ad aynı olmalı
    P = json.loads((KOK / "kurallar" / "liste" / "prefabrik.json").read_text(encoding="utf-8"))["kurallar"]["metal_tahta_adi"]
    assert P["deger"] == AD and P["durum"] == "lokman" and "14:06:40" in P["kaynak"]


def test_kod_eski_adi_yalniz_eski_set_icin_yazar():
    """Motor ve araç kodunda eski ad yalnız genel motorda, adı yazmayan eski set (0.12–0.19) için (`.get("ad") or …`)."""
    bulunan = []
    for kok in ("motor", "araclar", "beyin", "kanal"):
        for p in sorted((KOK / kok).rglob("*")):
            if p.suffix in (".py", ".js", ".html", ".md", ".json") and p.is_file():
                for i, s in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if '"Ters mahya kenar kutusu"' in s or "'Ters mahya kenar kutusu'" in s:
                        bulunan.append((str(p.relative_to(KOK)), s.strip()))
    assert sorted({b[0] for b in bulunan}) == ["motor/genel/yukleme.py"], bulunan
    assert all('.get("ad") or "Ters mahya kenar kutusu"' in s for _, s in bulunan), bulunan


CUMBALI = ["is_emri/TK09_r04.json", "testler/kor/projeler/AP03/is_emri.json"]


@pytest.mark.parametrize("yol", CUMBALI)
def test_prefabrik_listede_ad_metal_tahta(yol):
    L = PL.is_emrinden(json.loads((KOK / yol).read_text(encoding="utf-8")))
    S = L["satirlar"]
    assert not [s["kalem"] for s in S if ESKI.search(s["kalem"])]
    mt = [s for s in S if s["kalem"] == AD]
    ters = [s for s in S if s["kalem"] == "Ters mahya (dere içi)"]
    assert len(mt) == 1 and len(ters) == 1
    assert mt[0]["olcu"] == OLCU and mt[0]["adet"] == 2 * ters[0]["adet"]


def _genel(tmp_path, *ek):
    cik = tmp_path / "c"
    subprocess.run([sys.executable, "-m", "motor.genel.uret", "modeller/C8801.json", str(cik), "--perspektifsiz", "--bayisiz", *ek],
                   cwd=KOK, check=True, capture_output=True)
    return cik


def test_celik_listede_ad_metal_tahta_eski_sette_eski_ad(tmp_path):
    yeni = _genel(tmp_path / "y")
    L = json.loads(next(yeni.rglob("*_yukleme.json")).read_text(encoding="utf-8"))
    mt = [s for s in L["satirlar"] if s["kalem"] == AD]
    assert len(mt) == 1 and mt[0]["boyut"] == OLCU and "liste_adi" not in mt[0]
    assert not [s for s in L["satirlar"] if ESKI.search(s["kalem"]) or ESKI.search(s.get("liste_adi") or "")]
    for p in yeni.rglob("*_yukleme.md"):
        assert not ESKI.search(p.read_text(encoding="utf-8")) and AD in p.read_text(encoding="utf-8")
    eski = _genel(tmp_path / "e", "--set", "kurallar/liste/setler/0.19.json")
    Le = json.loads(next(eski.rglob("*_yukleme.json")).read_text(encoding="utf-8"))
    assert [s["adet"] for s in Le["satirlar"] if s["kalem"] == "Ters mahya kenar kutusu"] == [mt[0]["adet"]]


# ── fiyat kuralı (D-206; Lokman 4 Aralık 2026 21:42:16 UTC) ─────────────────────────────────────────────────────────────────────────

MT = "Metal tahta | L 21 × 40 × 21 × 2800"
U60 = "Çektirme U'su 60 | 60 × 2440"
CRM_23_KASIM = KOK / "testler" / "teklif_formu" / "TK11" / "crm_20261123-061938.json"


def _goruntu(tmp_path, gun: str, u60: float | None = None) -> Path:
    """23 Kasım 2026 CRM görüntüsü, başka bir günün saatiyle (ve istenirse 60'lık çektirme U'sunun başka fiyatıyla)."""
    A = json.loads(CRM_23_KASIM.read_text(encoding="utf-8"))
    A["generated_at"] = f"{gun}T06:15:00+03:00"
    if u60 is not None:
        for x in A["data"]:
            if x["urunkodu"].strip() == "MA41":
                x["fiyat"] = u60
    p = tmp_path / f"crm_{gun}_{u60}.json"
    p.write_text(json.dumps(A, ensure_ascii=False), encoding="utf-8")
    return p


def test_metal_tahta_fiyati_60lik_244_cektirme_usunun_fiyati(tmp_path):
    """Lokman, 4 Aralık 2026 21:42:16 UTC: "Metal tahta fiyatı 60'lık 244 cm çektirme U'su ile aynı fiyat kurala girsin bir daha
    uğraşmayalım" (D-206). Kural eşlemededir: metal tahta CRM'de 60'lık 244 cm çektirme U'sunun koduna bağlıdır; U'nun fiyatı
    değişince metal tahtanınki de değişir. Kural 4 Aralık 2026 görüntüsünden beri geçerlidir; önceki görüntüde satır fiyatsızdır."""
    from araclar import crm_fiyat as C
    from araclar import fiyatla as F
    E = C.oku(C.ESLEME)
    assert C.esleme_denetle(E) == []
    for hat in ("prefabrik", "celik"):
        g = E["hatlar"][hat]["kalemler"][MT]
        assert (g["kod"], g["hesap"], g["esleme"], g["birim"], g["baslangic"]) == ("MA41", "ayni", "kural", "adet", "2026-12-04"), hat
        assert g["onceki"]["esleme"] == "CRM'de yok" and "21:42:16 UTC" in g["not"]
    assert E["hatlar"]["prefabrik"]["kalemler"][U60]["kod"] == "MA41"          # aynı CRM kodu: iki fiyat ayrışamaz

    for u60 in (None, 135.5):
        D = C.defter_uret(C.anlik_oku(_goruntu(tmp_path, "2026-12-04", u60)))
        u = D["hatlar"]["prefabrik"]["kalemler"][U60]["fiyat"]
        assert u == (128.0 if u60 is None else 135.5)
        for hat in ("prefabrik", "celik"):
            k = D["hatlar"][hat]["kalemler"][MT]
            assert (k["fiyat"], k["kaynak"], k["kaynak_satir"], k["onay"]) == (u, "CRM", ["MA41"], True), hat
    R = F.fiyatla({"satirlar": [{"grup": "1006", "kalem": "Metal tahta", "olcu": "L 21 × 40 × 21 × 2800", "adet": 6, "birim": "adet"}]},
                  D, hat="prefabrik")
    s = R["satirlar"][0]
    assert (s["birim_fiyat"], s["tutar"]) == (135.5, 813.0) and not R["ozet"]["fiyatsiz"]

    for gun in ("2026-11-23", "2026-12-03"):                                   # kapanmış teklif kendi gününün görüntüsüyle aynen
        k = C.defter_uret(C.anlik_oku(_goruntu(tmp_path, gun)))["hatlar"]["prefabrik"]["kalemler"][MT]
        assert (k["fiyat"], k["durum"], k["onay"]) == (None, "kaynakta yok", False), gun


def test_baslangicli_kayit_denetlenir():
    """`baslangic` ve `onceki` birlikte olur; yoksa eşleme denetimi söyler."""
    import copy
    from araclar import crm_fiyat as C
    E = copy.deepcopy(C.oku(C.ESLEME))
    del E["hatlar"]["prefabrik"]["kalemler"][MT]["onceki"]
    assert any("baslangic" in s for s in C.esleme_denetle(E))
