"""D-258 (BK-150; Lokman, 19 Aralık 2026 06:32:56 UTC, eskizde Okuma 2'ye: "evet doğrusu bu bütünlük arz ediyor 9 pano fugalı"; kart
06:35:11 UTC: "Bu sayımla girsin").

Yükleme listesinde fuga tek cepheye sınırlanır: İş Emri'nin Açıklama'sı "fugalı" yazıyorsa ve `yapi.fugali_cepheler` doluysa liste
fugayı yalnız o cephelerin duvarlarında sayar. Cepheye açılan verandanın içine bakan duvar da o cephenin duvarıdır. Kural satırı
`kurallar/prefabrik/liste_fugasi.json`. Hedef `testler/motor/veri/D258_liste_fugasi_beklenen.json` onaylı sayım tablosundan donduruldu:
60 m² evde 9 pano fugalı, H latası 9, köşe latası 4 + 4, pencere latası 6 + 1. Açıklama'sı fugalı yazmayan liste ve cephe anahtarı
olmayan fugalı liste aynen kalır.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from motor import geometry as G
from motor import prefabrik_liste as PL

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "liste_fugasi.json").read_text(encoding="utf-8"))
HEDEF = json.loads((KOK / "testler" / "motor" / "veri" / "D258_liste_fugasi_beklenen.json").read_text(encoding="utf-8"))
EV = next(iter(KURAL["tasiyan_evler"]))
FUGALI = " (FUGALI)"
LATA = ("H'lar için lata", "Köşe latası", "Pencere latası")


def _ie(aciklama: str | None, cepheler: list[str] | None) -> dict:
    ie = json.loads((KOK / EV).read_text(encoding="utf-8"))
    if aciklama is not None:
        ie.setdefault("ozellikler", {})["Açıklama"] = aciklama
    if cepheler is None:
        ie["yapi"].pop("fugali_cepheler", None)
    else:
        ie["yapi"]["fugali_cepheler"] = cepheler
    return ie


def _liste(ie: dict, klasor: Path) -> list[dict]:
    g = klasor / "ie.json"
    g.write_text(json.dumps(ie, ensure_ascii=False), encoding="utf-8")
    assert PL.main([str(g), str(klasor / "c")]) == 0
    return json.loads(next((klasor / "c").glob("*_liste.json")).read_text(encoding="utf-8"))["satirlar"]


def _fuga(satirlar: list[dict]) -> dict:
    """Fugalı panolar ve latalar: [kalem, ölçü, adet]."""
    return {"pano": sorted([s["kalem"], s["olcu"], s["adet"]] for s in satirlar if FUGALI in s["kalem"]),
            "lata": [[s["kalem"], s["olcu"], s["adet"]] for s in satirlar if s["kalem"].startswith(LATA)]}


def _anahtar(satirlar: list[dict]) -> list:
    return [[s["grup"], s["kalem"], s["olcu"], s["adet"]] for s in satirlar]


@pytest.fixture(scope="module")
def L(tmp_path_factory):
    t = tmp_path_factory.mktemp
    return {"fugasiz": _liste(_ie(None, ["on"]), t("a")), "on": _liste(_ie(HEDEF["girdi"]["aciklama"], ["on"]), t("b")),
            "butun": _liste(_ie(HEDEF["girdi"]["aciklama"], None), t("c")),
            "dort": _liste(_ie(HEDEF["girdi"]["aciklama"], ["on", "arka", "sol", "sag"]), t("d"))}


def test_kural_satiri_ve_onay():
    assert KURAL["kural"] == "D-258" and KURAL["durum"] == "onaylı" and (KOK / "KARARLAR" / "D-258.md").exists()
    assert HEDEF["onay"] == {"zaman": "2026-12-19T06:35:11Z", "soz": "Bu sayımla girsin"}
    kitap = json.loads((KOK / "kurallar" / "liste" / "prefabrik.json").read_text(encoding="utf-8"))["kurallar"]["fugali_cephe"]["deger"]
    assert KURAL["deger"]["h_lata_yedek"] == kitap["h_lata_yedek"]          # yedek tek yerden okunur: kitabın satırı


def test_on_cephenin_duvarlari_verandanin_yan_duvariyla():
    """60 m² evde ön cephe: yatak odasının ön duvarı, salonun verandaya bakan duvarı ve verandanın yan duvarı (Okuma 2)."""
    ie = _ie(None, ["on"])
    plan = G.kur(copy.deepcopy(G.vadili_veranda(ie)))
    f = PL.fugali_duvarlar(plan, ["on"])
    duvar = {d.id: d for d in plan.duvarlar}
    assert sorted((duvar[i].yon, duvar[i].c, len(duvar[i].panolar)) for i in f["duvarlar"]) == [tuple(x) for x in HEDEF["duvarlar"]]
    assert f["h"] == HEDEF["h_eki"] and f["kose"] == HEDEF["kose_diregi"]
    assert PL.LISTE_FUGASI == KURAL["deger"] and KURAL["deger"]["veranda_duvari"] is True      # kod değeri kural satırından okur


def test_nisin_yan_duvari_yan_cepheye_girmez():
    """Açık mahale bakan duvar yalnız mahalin açıldığı cepheye girer: öne açılan giriş nişinin yan duvarları sol ve sağ cephede yok."""
    ie = json.loads((KOK / "testler" / "havuz" / "is_emirleri" / "HD130.json").read_text(encoding="utf-8"))
    plan = G.kur(copy.deepcopy(G.vadili_veranda(ie)))
    duvar = {d.id: d for d in plan.duvarlar}
    yon = lambda c: {duvar[i].yon for i in PL.fugali_duvarlar(plan, [c])["duvarlar"]}   # noqa: E731
    assert "y" in yon("on")                                     # nişin yan duvarları ön cephede
    on_y = {i for i in PL.fugali_duvarlar(plan, ["on"])["duvarlar"] if duvar[i].yon == "y"}
    assert not on_y & set(PL.fugali_duvarlar(plan, ["sol"])["duvarlar"]) and not on_y & set(PL.fugali_duvarlar(plan, ["sag"])["duvarlar"])


@pytest.mark.parametrize("ev, neden", [("HD217", "taşan verandalı"), ("HD048", "kubbeli")])
def test_hedefi_olmayan_evde_liste_yazilmaz(ev, neden):
    """K21, D-183: taşan verandalı ve kubbeli evde tek cephe sayımının onaylı kuralı yok; kod sayı uydurmaz, durur."""
    ie = json.loads((KOK / "testler" / "havuz" / "is_emirleri" / f"{ev}.json").read_text(encoding="utf-8"))
    ie.setdefault("ozellikler", {})["Açıklama"] = "Ön cephe fugalı"
    ie["yapi"]["fugali_cepheler"] = ["on"]
    with pytest.raises(PL.ListeYazilmaz) as h:
        PL.is_emrinden(copy.deepcopy(ie))
    assert neden in h.value.neden and "D-258" in h.value.neden
    ie["ozellikler"].pop("Açıklama")                             # Açıklama fugalı yazmazsa cephe anahtarı listeyi durdurmaz (çizim anahtarı)
    assert PL.is_emrinden(copy.deepcopy(ie))["satirlar"]


def test_on_cephe_fugali_liste_hedefle_ayni(L):
    """Onaylı sayım: 9 pano fugalı, H latası 6 + 3 = 9, köşe latası 4 + 4, pencere latası 6 + 1 (fark 0)."""
    cikan = _fuga(L["on"])
    assert cikan == {"pano": HEDEF["pano"], "lata": HEDEF["lata"]}
    assert sum(p[2] for p in cikan["pano"]) == 9
    assert [x[2] for x in cikan["lata"]] == [9, 4, 4, 6, 1]


def test_fugali_olmayan_panolar_ve_oteki_satirlar_ayni(L):
    """Yalnız ad değişir: fugalı panolar fugasız listedeki aynı ölçülü panolardan düşer; lata dışındaki satırlar aynı."""
    def pano_top(s):
        t = {}
        for x in s:
            if x["grup"] == "1001":
                k = (x["kalem"].replace(FUGALI, ""), x["olcu"])
                t[k] = t.get(k, 0) + x["adet"]
        return t
    assert pano_top(L["on"]) == pano_top(L["fugasiz"])
    oteki = lambda s: [a for a in _anahtar(s) if a[0] != "1001" and not a[1].startswith(LATA)]   # noqa: E731
    assert oteki(L["on"]) == oteki(L["fugasiz"])


def test_aciklama_fugali_yazmazsa_listede_fuga_yok(L):
    """Onaylı teklifin İş Emri (D-253): cephe anahtarı var, Açıklama fugalı yazmaz; liste 120 satır, fuga satırı yok."""
    assert len(L["fugasiz"]) == HEDEF["fugasiz_satir"] == 120
    assert _fuga(L["fugasiz"]) == {"pano": [], "lata": []}


def test_cephe_anahtari_yoksa_butun_dis_cephe(L):
    """Eski yol aynen: bütün dış panolar fugalı, H latası 21 + 3, köşe latası 6 + 6, pencere latası 12 + 1."""
    assert [x[2] for x in _fuga(L["butun"])["lata"]] == HEDEF["butun_cephe_lata"] == [24, 6, 6, 12, 1]
    assert not any(s["grup"] == "1001" and s["kalem"].startswith(("100'lük", "Karkaslı")) and FUGALI not in s["kalem"] for s in L["butun"])


def test_dort_cephe_butun_cepheyle_ayni(L):
    """Dört cephenin toplamı bütün dış cephedir: adetler aynı (yalnız hesap yazısı farklı)."""
    assert _anahtar(L["dort"]) == _anahtar(L["butun"])
