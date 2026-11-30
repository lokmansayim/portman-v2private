"""BK-88 (D-163) · etiketli plan WhatsApp akışında (gerçek Postgres, kayıtlı okuma; LLM yok; sahte WhatsApp).

Çizimden çizilen planın PDF'inden sonra etiketli görsel gider (altyazıda bu planda uygulanabilen örnek). Bayinin "O1 öne büyüt" yazısı
LLM'le düzeltme çağrısı olmadan kodla uygulanır (aynı proje, sonraki revizyon). Yön yoksa ve iki iç duvar kayabiliyorsa "Hangi duvar?"
düğmeyle sorulur (`q:etiket_duvar:<duvar>`); düğme ya da yazılı "ön" komutu tamamlar. Olumsuz komut planı değiştirmez.

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_etiket_komutu.py -q
"""
from __future__ import annotations

import time
from pathlib import Path

from conftest import NUMARA_A, sorgu, talep

import kalici
from test_gorsel_akisi import BASIT, ayar, bayiye, buton, dugmeler, isle_hepsi, teyit_al, yaz


def _r01(depo, wa, tmp_path):
    s = ayar(tmp_path, BASIT)          # düzeltme kaydı yok: LLM'le düzeltme yoluna girilirse iş düşer
    _, dis = teyit_al(depo, wa, tmp_path, s)
    d, _ = depo.konusma_oku(NUMARA_A)
    assert depo.mesaj_kaydet(buton(f"c:{d['cizim_okuma']['iz']}:d", context_id=dis))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "is_emri", r
    return s


def _mahal(rev: dict, ad: str) -> list:
    return next(m["konum_cm"] for m in rev["is_emri"]["mahaller"] if m["ad"] == ad)


def test_r01_etiketli_gorsel_pdfden_sonra(depo, wa, tmp_path, hizli_motor):
    _r01(depo, wa, tmp_path)
    satirlar = bayiye(depo)
    turler = [x["kind"] for x in satirlar]
    i = turler.index("document")
    g = satirlar[i + 1]
    assert g["kind"] == "image" and Path(g["satir"]["file"]).name == "etiketli_plan.png"
    assert g["govde"].startswith("Değişiklik için bu görseldeki adları yazın. Örnek: \"O1 öne büyüt\", \"P1 120x180 olsun\".")


def test_yonlu_komut_kodla_r02(depo, wa, tmp_path, hizli_motor):
    s = _r01(depo, wa, tmp_path)
    ilk = sorgu(depo, "SELECT proje_id, is_emri FROM revizyonlar")[0]
    time.sleep(1.1)
    yaz(depo, "O1 öne büyüt", talep("revizyon", "O1 öne büyüt"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "is_emri", r
    rev = sorgu(depo, "SELECT proje_id, rev, is_emri FROM revizyonlar ORDER BY id DESC")[0]
    assert rev["rev"] == 2 and rev["proje_id"] == ilk["proje_id"] and rev["is_emri"]["talep"]["kaynak"] == "cizim-okuma"
    once, sonra = _mahal(ilk, "YATAK ODASI 1"), _mahal(rev, "YATAK ODASI 1")
    assert max(b[3] for b in sonra) - max(b[3] for b in once) == 62.75
    m = [x for x in bayiye(depo) if x["kind"] == "interactive"][0]
    assert m["govde"].startswith("Uygulanan: O1 (YATAK ODASI 1) ön duvarı yarım pano büyüdü:")
    d, _ = depo.konusma_oku(NUMARA_A)
    assert d["cizim_okuma"]["etiket_islemleri"][0]["ad"] == "YATAK ODASI 1"


def test_yonsuz_komut_duvari_sorar_dugmeyle_tamamlar(depo, wa, tmp_path, hizli_motor):
    s = _r01(depo, wa, tmp_path)
    kalici.gonder(depo, wa)
    yaz(depo, "O2'yi büyüt", talep("revizyon", "O2 büyüt"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "sor", r
    [m] = [x for x in bayiye(depo) if x["kind"] == "interactive"]
    assert m["govde"] == "O2 (BANYO) hangi duvardan büyüsün?"          # yalnız planın kurulabildiği duvarlar
    assert dugmeler(m) == ["q:etiket_duvar:sol", "q:etiket_duvar:sag"]
    kalici.gonder(depo, wa)
    dis = sorgu(depo, "SELECT dis_id FROM giden WHERE kind = 'interactive' ORDER BY olusturuldu DESC, sira DESC")[0]["dis_id"]
    time.sleep(1.1)
    assert depo.mesaj_kaydet(buton("q:etiket_duvar:sol", context_id=dis))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "is_emri", r
    assert [x for x in bayiye(depo) if x["kind"] == "interactive"][0]["govde"].startswith("Uygulanan: O2 (BANYO) sol duvarı")


def test_yonsuz_komut_yazili_cevap(depo, wa, tmp_path, hizli_motor):
    s = _r01(depo, wa, tmp_path)
    yaz(depo, "O2'yi büyüt", talep("revizyon", "O2 büyüt"))
    isle_hepsi(depo, s)
    time.sleep(1.1)
    yaz(depo, "sağdan", talep("diger", "sağdan"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "is_emri", r
    assert [x for x in bayiye(depo) if x["kind"] == "interactive"][0]["govde"].startswith("Uygulanan: O2 (BANYO) sağ duvarı")


def test_tek_kayabilen_duvar_sorulmadan(depo, wa, tmp_path, hizli_motor):
    s = _r01(depo, wa, tmp_path)
    time.sleep(1.1)
    yaz(depo, "O1'i büyüt", talep("revizyon", "O1 büyüt"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "is_emri", r
    assert [x for x in bayiye(depo) if x["kind"] == "interactive"][0]["govde"].startswith(
        "Uygulanan: O1 (YATAK ODASI 1) ön duvarı yarım pano büyüdü (kayabilen tek duvar)")


def test_olumsuz_komut_plan_degismez(depo, wa, tmp_path, hizli_motor):
    s = _r01(depo, wa, tmp_path)
    yaz(depo, "O1'i büyütmeyin", talep("revizyon", "O1 büyütmeyin"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "cevapla", r
    assert sorgu(depo, "SELECT count(*) AS n FROM revizyonlar")[0]["n"] == 1
    assert "değişmedi" in bayiye(depo)[0]["govde"]


# ─── WhatsApp çıkmazı (27 Kasım canlı, 12,40 × 6,00 m): soru beklerken "onaylıyorum" / "standarda göre al" ───
def _soru_bekleyen(depo, tmp_path):
    import json
    from test_gorsel_akisi import cizim_gonder
    bozuk = json.loads(json.dumps(BASIT))
    next(z for z in bozuk["zincirler"] if z["kenar"] == "ust")["olculer_cm"] = [387, 126, 280]
    s = ayar(tmp_path, bozuk)
    cizim_gonder(depo, tmp_path)
    isle_hepsi(depo, s)
    return bozuk


def test_soru_beklerken_onay_soruyu_yineler(depo, tmp_path, hizli_motor):
    bozuk = _soru_bekleyen(depo, tmp_path)
    s = ayar(tmp_path, bozuk)                     # düzeltme kaydı yok: LLM'e gidilmez
    yaz(depo, "Mevcut planı onaylıyorum", talep("onay", "onay"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "sor" and r["gerekce"] == "çizim okuması: soru beklerken onay", r
    g = bayiye(depo)[0]["govde"]
    assert g.startswith("Planı çizmem için bu soruların cevabı lazım:\n1. Üstteki ölçü zinciri 387 + 126 + 280 = 793 cm")
    assert "değişecek bir şey çıkaramadım" not in g


def test_soru_beklerken_degismeyen_cevap_soruyu_yineler(depo, tmp_path, hizli_motor):
    bozuk = _soru_bekleyen(depo, tmp_path)
    s = ayar(tmp_path, bozuk, {"niyet": "duzeltme", "okuma": bozuk, "degisenler": []})
    yaz(depo, "hmm bakalım", talep("diger", "belirsiz"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "sor", r
    g = bayiye(depo)[0]["govde"]
    assert g.startswith("Planı çizmem için bu soruların cevabı lazım:") and "değişecek bir şey çıkaramadım" not in g


def test_standarda_gore_al_izgaraya_uyan(depo, tmp_path, hizli_motor):
    """Lokman, kart 29 Kasım 2026 09:35:20 UTC "Pano ızgarasına uyan": zincir 793, yazılı 773 → 773 (ızgaraya uyan); LLM yok."""
    bozuk = _soru_bekleyen(depo, tmp_path)
    s = ayar(tmp_path, bozuk)                     # düzeltme kaydı yok: LLM'e gidilirse iş düşer
    yaz(depo, "standarda göre al", talep("diger", "standart"))
    [r] = isle_hepsi(depo, s)
    assert r["eylem"] == "sor" and r["gerekce"] == "çizim okundu: teyit", r
    g = [x for x in bayiye(depo) if x["kind"] == "interactive"][0]["govde"]
    assert g.startswith("Standart: Üstteki ölçüde pano ızgarasına uyan 773 cm'yi aldım (zincirin toplamı 793 cm).")
