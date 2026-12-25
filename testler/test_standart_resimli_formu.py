"""İE-51 (D-279) · resimli standart formu (`kanal/formlar/standart_resimli.json`: `standart.json`'a uygulanan tarif; `talep_formu.tanim`).

Ölçü: form `standart.json`'dan (D-148) türer; alan, seçenek, yazı, seçili gelen standart ve gönderilen cevap aynıdır, yalnız çatı
kaplaması resimle ve çatı rengi renk kutusuyla seçilir. Resimler Lokman'ın 25 Aralık 2026 07:39:51 UTC'de onayladığı eskizdekilerdir.
Ağ, Meta ve WhatsApp yok (yerel sahte Graph)."""
from __future__ import annotations

import base64
import hashlib
import io
import json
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


def _alanlar(f: dict) -> dict:
    [e] = f["screens"]
    return {c.get("name") or c["type"]: c for c in e["layout"]["children"]}


RENK = {"antrasit": "383E42", "kirmizi": "6D342D"}                       # onaylanan eskizdeki renk kutuları: RAL 7016 ve RAL 3009


def test_yalniz_iki_alanin_gorunusu_degisir():
    r, s = TF.tanim("standart_resimli"), TF.tanim("standart")
    a, b = _alanlar(r), _alanlar(s)
    assert list(a) == list(b) and r["version"] == s["version"] and r["screens"][0]["id"] == s["screens"][0]["id"] == "STANDART_P"
    assert [k for k in a if a[k] != b[k]] == ["kaplama", "cati_rengi"]
    for ad in ("kaplama", "cati_rengi"):
        assert a[ad]["type"] == "RadioButtonsGroup" and b[ad]["type"] == "Dropdown"
        for x in ("name", "label", "required", "init-value"):
            assert a[ad][x] == b[ad][x]
        assert [(o["id"], o["title"]) for o in a[ad]["data-source"]] == [(o["id"], o["title"]) for o in b[ad]["data-source"]]
        assert a[ad]["init-value"] == TF.STANDART[ad]                       # İE-50: form her açılışta standartlar seçili gelir


def test_resimler_onayli_ve_meta_sinirinda():
    from PIL import Image
    a = _alanlar(TF.tanim("standart_resimli"))
    for o in a["kaplama"]["data-source"]:
        veri = base64.b64decode(o["image"], validate=True)
        assert hashlib.sha256(veri).hexdigest()[:16] == ONAYLI[o["id"]], o["id"]
        assert len(veri) <= TF.RESIM_EN_COK == 100 * 1024 and Image.open(io.BytesIO(veri)).size == (600, 450) and o["alt-text"]
    assert {o["id"]: o["color"] for o in a["cati_rengi"]["data-source"]} == RENK
    assert len(json.dumps(TF.tanim("standart_resimli"))) < 10 * 1024 * 1024  # Meta: Flow JSON ≤ 10 MB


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
