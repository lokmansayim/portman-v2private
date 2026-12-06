"""BK-118, D-213: Z damlalık vadi yanında basamak yapmaz; 63 m² evde çatı kaplaması adımı sonraki adımlarda solmaz.

Hakem (D-183): Lokman'ın 6 Aralık 2026 18:11:58 UTC "şuan doğru" dediği resimler ve 18:12:19 UTC kartıyla yeniden dondurulan onaylı örnek
(`testler/paket/rehber_tk11_63_onayli/iz.json`). Biçimin kendisini onaylı örneğin izi tutar (`test_rehber_tk11_onayli.py`), damlalık ile
trapez sacın birbirine girmediğini birleşim hakemi (`test_rehber_tk11_birlesim.py › test_k3_cakisma_yok`), rengi `test_rehber_renk.py`.
Bu dosya kural satırlarını ve kodun kural yerlerini sınar."""
from __future__ import annotations

import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
JS = (KOK / "araclar/paket/rehber/sahne.js").read_text(encoding="utf-8")


def test_kural_satirlari():
    sac = json.loads((KOK / "kurallar/rehber/sac_parcalari.json").read_text(encoding="utf-8"))["parcalar"]["damlalik_vadide"]
    assert sac["durum"] == "lokman" and "veranda ve cumba üstündeki damlalıkta kırılma var" in sac["kaynak"] and "şuan doğru" in sac["kaynak"]
    renk = json.loads((KOK / "kurallar/rehber/renkler.json").read_text(encoding="utf-8"))["soluk"]
    assert renk["deger"] == 0.72                                              # soluk oranı değişmedi (D-197)
    s = renk["solmayan_adim"]
    assert s["adim"] == "kaplama" and s["durum"] == "lokman" and "19 ve 20. adımda çatı renkli kalsın" in s["kaynak"]


def test_sahne_damlaligi_egimle_yukseltir():
    """Damlalık (`vadiBindir` mod yok): düz kopya `dO`'da biter, `dO`…`dK` bandında eğik kopya; ikisi de hadvenin eni kadar erken başlar."""
    assert "const HDV = mod ? 0 : 8, dK = VK.dK + HDV, dO = VK.dO + HDV;" in JS
    assert "c.material.clippingPlanes = [vadiDuzlem(Y, dO).negate(), ic[1], ic[2], ic[3]];" in JS          # düz kopya dO'da biter
    assert "r.material.clippingPlanes = [ic[0], vadiDuzlem(Y, dO), ic[2], ic[3]];" in JS                   # eğik kopya dO…dK
    assert "A = VK.YUK / Y.R.cos / 100 / (dK - dO)" in JS                                                  # dK'da 0, dO'da tam yükselme: basamak yok
    assert "if (renderer) renderer.localClippingEnabled = true;" in JS                                     # ekran kartı olmayan tarayıcıda sayfa durmaz


def test_sahne_cati_adimi_solmaz_yalniz_d212():
    assert "const sol = D.soluk && cur > 0 && s < cur && !(D212 && s === AD.kaplama);" in JS
    assert "const D212 = !!D.d212;" in JS                                                                  # anahtarı yazmayan evde renk kuralı aynı
