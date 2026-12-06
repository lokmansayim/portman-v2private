"""BK-112 (A4), D-207 · Mühürlü kural testlerinin kuralı mihenk taşı 63 m² evde de tutar.

Lokman, 6 Aralık 2026 05:06:11 UTC, kart "31 kural testinde eski 3 ev ne olsun?" → "A: 63 m2 eklensin, eskiler kalsın".
Bu üç testin dosyası mühür kilididir (M-01, M-02); dosyalar değişmez. Aynı test işlevi burada 63 m² evin girdisiyle çağrılır.

Hakem:
- Neyle: mühürlü testin kendisi (işlev aynen çağrılır); girdi `araclar/paket/girdi/TK11_r02_rehber.json`.
- Hangi ölçüyle: test 63 m² evde de geçer. Eşik: fark 0.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
MIHENK_63 = KOK / "araclar" / "paket" / "girdi" / "TK11_r02_rehber.json"


def _modul(yol: str):
    p = KOK / yol
    spec = importlib.util.spec_from_file_location("mihenk63_" + p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_pencere_yazisi_alttan_ya_da_sagdan_okunur_63(tmp_path):
    """D-29 madde 6 (M-02): pencere yazısı alttan ya da sağdan okunur."""
    _modul("testler/motor/test_d29_tk02_yorumlari.py").test_pencere_yazisi_alttan_ya_da_sagdan_okunur(
        json.loads(MIHENK_63.read_text(encoding="utf-8")), tmp_path)


def test_ozel_pano_olcu_yazilari_ust_uste_binmez_63(tmp_path):
    """D-29 madde 7 (M-02): özel pano ölçülerinin yazıları birbirine binmez."""
    _modul("testler/motor/test_d29_tk02_yorumlari.py").test_ozel_pano_olcu_yazilari_ust_uste_binmez(MIHENK_63, tmp_path)


def test_sacak_omegasi_betopanla_ve_omegayla_cakismaz_63(tmp_path):
    """D-41 (M-01): saçak omegası betopanla ve öteki omegayla çakışmaz; hatların toplamı saçak boyudur."""
    _modul("testler/kimlik/test_k5b.py").test_sacak_omegasi_betopanla_ve_omegayla_cakismaz("TK11_63", MIHENK_63, tmp_path)


# Bilinen açık (D-183 madde 7). Lokman, karar kartı 6 Aralık 2026 05:23:53 UTC, soru "63 m2 kat planında HOL yazısı 122,5
# ölçüsüne biniyor, düzelteyim mi?": "B: Bilinen açık olarak kalsın". Çizim M-23'te mühürlüdür, aynen kalır; ayrı işle kapanır.
# strict: açık kapanınca bu işaret kırmızı verir ve kaldırılır.
@pytest.mark.parametrize("rol", ["ANA", "KOPYA"])
@pytest.mark.xfail(strict=True, reason="bilinen açık: 63 m² evde HOL yazısı 122,5 pano ölçüsüne 2,5 cm biner "
                                       "(Lokman, 6 Aralık 2026 05:23:53 UTC)")
def test_her_bolmenin_adinin_altinda_net_m2_63(rol):
    """D-31 madde 15 (M-02): oda adı ve net m² yazısı ölçü yazısına binmez."""
    m = _modul("testler/motor/test_d31_gorunus.py")
    m.ODA_M2_EVLER["TK11_63"] = MIHENK_63
    m.test_her_bolmenin_adinin_altinda_net_m2("TK11_63", rol)
