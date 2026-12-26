"""İE-51 (D-279), İE-52 (D-280) · resimli standart formu (`kanal/formlar/standart_resimli.json`: `standart.json`'a uygulanan tarif; `talep_formu.tanim`).

Ölçü: form `standart.json`'dan (D-148) türer; alan, seçenek, yazı, seçili gelen standart ve gönderilen cevap aynıdır, yalnız çatı
kaplaması resimle ve çatı rengi renk kutusuyla seçilir (Lokman, 25 Aralık 2026 07:39:51 UTC). İE-52: öteki seçenekler de resimlidir;
alan bugünkü gibi açılır listedir, form kısa kalır. Resimler onaylanan eskizlerdekilerdir.
Ağ, Meta ve WhatsApp yok (yerel sahte Graph)."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
for _y in (KOK, KOK / "kanal", KOK / "testler"):
    if str(_y) not in sys.path:
        sys.path.insert(0, str(_y))
import talep_formu as TF                                                     # noqa: E402
from test_flow_taslak import SahteGraph, _yazma_istekleri, etc, kos          # noqa: E402, F401  (etc: fixture)

ONAYLI = {"trapez": "d312527b1aaa2304", "kiremit": "8280acbef7c9ee37", "tek_kat": "8baee802db41a84b", "shingle": "3bdab8e0ba83e5d2", "sandvic": "9a6016d43e9093b0"}      # sha256, ilk 16 hane

ONAYLI_SECENEK = {
    "dis_duvar_100": "5af971c0eb8f342a",
    "dis_duvar_160": "20df1f9df12d7895",
    "ek_alcipan": "57f29391fd843aa4",
    "ek_cift_yun": "0787bf44f96a0cd9",
    "ek_lata": "e164b8db56df95ed",
    "ic_duvar_100": "eb530b0d57a56dd9",
    "ic_duvar_60": "85c520b6228cd36d",
    "tavan_asma": "89708f9dc63a80b6",
    "tavan_ters": "ba465ab0040e8b5a",
    "yukseklik_250": "31972e9c3cfeb160",
    "yukseklik_280": "220191b31b7f5437",
    "yukseklik_300": "9dd4cf3aba7a683a",
}
RESIMLI = {"kaplama": "kaplama/{}", "yukseklik": "secenek/yukseklik_{}", "dis_duvar": "secenek/dis_duvar_{}", "ic_duvar": "secenek/ic_duvar_{}",
           "tavan": "secenek/tavan_{}", "ek": "secenek/ek_{}"}
RENKLI = {"cati_rengi": {"antrasit": "#383E42", "kirmizi": "#6D342D"}, "pencere_rengi": {"beyaz": "#FFFFFF", "antrasit": "#383E42"}}


def _alanlar(f: dict) -> dict:
    [e] = f["screens"]
    return {c.get("name") or c["type"]: c for c in e["layout"]["children"]}


def test_yalniz_seceneklerin_gorunusu_degisir():
    r, s = TF.tanim("standart_resimli"), TF.tanim("standart")
    a, b = _alanlar(r), _alanlar(s)
    assert list(a) == list(b) and r["version"] == s["version"] and r["screens"][0]["id"] == s["screens"][0]["id"] == "STANDART_P"
    assert {k for k in a if a[k] != b[k]} == set(RESIMLI) | set(RENKLI) == {k for k in b if "data-source" in b[k]}     # resimsiz seçenek yok
    for ad in (*RESIMLI, *RENKLI):
        assert a[ad]["type"] == ("RadioButtonsGroup" if ad in ("kaplama", "cati_rengi") else b[ad]["type"])
        for x in ("name", "label", "required", "init-value"):
            assert a[ad].get(x) == b[ad].get(x)
        yalin = [{k: v for k, v in o.items() if k not in ("image", "alt-text", "color")} for o in a[ad]["data-source"]]
        assert yalin == b[ad]["data-source"]
        if ad != "ek":
            assert a[ad]["init-value"] == TF.STANDART[ad]                   # İE-50: form her açılışta standartlar seçili gelir
    assert {ad for ad in a if "media-size" in a[ad]} == {"kaplama", "ek"}    # Meta: açılır listede `media-size` yok


def test_resimler_onayli_ve_meta_sinirinda():
    from PIL import Image
    a, izler = _alanlar(TF.tanim("standart_resimli")), {}
    for ad, yol in RESIMLI.items():
        for o in a[ad]["data-source"]:
            veri = base64.b64decode(o["image"], validate=True)
            izler[yol.format(o["id"])] = hashlib.sha256(veri).hexdigest()[:16]
            assert len(veri) <= TF.RESIM_EN_COK == 100 * 1024 and Image.open(io.BytesIO(veri)).size == (600, 450) and o["alt-text"]
    assert izler == {**{f"kaplama/{k}": v for k, v in ONAYLI.items()}, **{f"secenek/{k}": v for k, v in ONAYLI_SECENEK.items()}}
    assert {ad: {o["id"]: o["color"] for o in a[ad]["data-source"]} for ad in RENKLI} == RENKLI
    assert len(json.dumps(TF.tanim("standart_resimli"))) < 10 * 1024 * 1024  # Meta: Flow JSON ≤ 10 MB


@pytest.mark.parametrize("tur", ["standart_resimli", "prefabrik_resimli", "celik_resimli"])
def test_renk_kodu_metanin_kalibinda(tur):
    """Meta'nın taslak denetimi (26 Aralık 2026 08:51 UTC): "Property 'color' should match the pattern '^#([A-Fa-f0-9]{6})$'". Kalıba uymayan
    renk, aynı alanın sabit `init-value`'sunu da hatalı gösterir."""
    renkler = [o["color"] for e in TF.tanim(tur)["screens"] for c in e["layout"]["children"] for o in c.get("data-source") or [] if "color" in o]
    assert len(renkler) == 4 and all(re.fullmatch(r"#[A-Fa-f0-9]{6}", r) for r in renkler)


def test_kaynaga_eklenen_secenek_resimsiz_girmez(tmp_path, monkeypatch):
    """`standart.json`'a yeni kaplama eklenirse form sessizce resimsiz çıkmaz: tarif de değişene kadar kurulmaz."""
    d = tmp_path / "formlar"; shutil.copytree(TF.FORMLAR, d); monkeypatch.setattr(TF, "FORMLAR", d)
    f = json.loads((d / "standart.json").read_text(encoding="utf-8"))
    _alanlar(f)["kaplama"]["data-source"].append({"id": "yeni", "title": "Yeni kaplama"})
    (d / "standart.json").write_text(json.dumps(f, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(KeyError):
        TF.tanim("standart_resimli")


def test_ayni_cevap_ayni_okuma():
    """Resimli formun cevabı bugünkü standart formununkiyle aynı alanlarda gelir; `kanal/talep_formu.py` değişmeden okur."""
    yuk = next(c for c in TF.tanim("standart_resimli")["screens"][0]["layout"]["children"] if c["type"] == "Footer")["on-click-action"]
    assert yuk["name"] == "complete" and set(TF.STANDART) <= set(yuk["payload"])
    oz = TF.cevap_ozeti(json.dumps({"flow_token": "sf:abc123", **TF.STANDART, "kaplama": "sandvic", "cati_rengi": "kirmizi"}, ensure_ascii=False))
    bo, _ = TF.standart_ozellikleri(oz)
    assert oz["form"] == "standart" and bo["Çatı Kaplaması"] == "sandviç panel"


def test_flow_taslak_resimli_formu_ayri_kurar(etc):
    """`--form standart_resimli` yeni bir form kurar; yayımlı standart formuna dokunmaz."""
    g = SahteGraph()
    try:
        assert kos(etc, g, "--form", "standart", "--yayimla").returncode == 0
        g.istekler.clear()
        r = kos(etc, g, "--form", "standart_resimli")
        assert r.returncode == 0, r.stdout + r.stderr
        [y] = _yazma_istekleri(g); govde = json.loads(y["govde"])
        assert y["yol"].endswith("/flows") and govde["name"] == "Portman Resimli Standart Formu" and govde["publish"] is False
        assert json.loads(govde["flow_json"]) == TF.tanim("standart_resimli") and "STANDART_P" in r.stdout
        assert sorted(f["status"] for f in g.formlar.values()) == ["DRAFT", "PUBLISHED"]
    finally:
        g.kapat()
