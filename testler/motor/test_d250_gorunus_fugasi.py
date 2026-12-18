"""D-250 (BK-143; Lokman, 17 Aralık 2026 23:10:42 UTC): "görünüşlerde ön cepheye aynı ölçülerde fuga deseni atar mısın?"; 23:12:36 UTC:
"karolaj ekleyebilir misin?"; onaylı eskiz 23:16:33 UTC: "seçenek B doğru".

İş Emri cepheyi `yapi.fugali_cepheler`'e yazarsa ön onay çiziminin o görünüşünde yatay fuga çizgileri çizilir; ölçü 62 m² montaj
rehberinin fugasıdır. Pencereye `karolaj: fransiz` yazılırsa her bölme 2 × 4 cama bölünür. Kural satırı
`kurallar/prefabrik/gorunus_fugasi.json`; sayılar oradan okunur. Hedef `testler/motor/veri/D250_gorunus_fugasi_beklenen.json` onaylı
eskizin (Seçenek B) çiziminden donduruldu. Anahtarı yazmayan İş Emri'nin çizimi aynen kalır (M-02).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import ezdxf
import pytest

from motor import dxf_out, geometry as G

KOK = Path(__file__).resolve().parents[2]
KURAL = json.loads((KOK / "kurallar" / "prefabrik" / "gorunus_fugasi.json").read_text(encoding="utf-8"))
FUGA, KAROLAJ = KURAL["deger"]["fuga"], KURAL["deger"]["karolaj"]
GIRDI = sorted(KURAL["tasiyan_evler"])
BEKLENEN = KOK / "testler" / "motor" / "veri" / "D250_gorunus_fugasi_beklenen.json"
TARANAN = ("is_emri/*.json", "is_emri/adaylar/*.json", "araclar/paket/girdi/*.json", "testler/motor/veri/*.json",
           "testler/havuz/is_emirleri/*.json")


def _ie(yol: str) -> dict:
    return json.loads((KOK / yol).read_text(encoding="utf-8"))


def _ciz(ie: dict, klasor: Path):
    r = dxf_out.uret(copy.deepcopy(ie), klasor, ad_govde="cizim")
    assert r["validation_passed"], r
    return ezdxf.readfile(klasor / "cizim.dxf")


def _ozet(doc) -> dict:
    """Fuga çizgileri (dünya koordinatı, 0,01 cm) ve karolajlı pencere bloklarının çizgi sayısı."""
    fuga = sorted([round(e.dxf.start.x, 2), round(e.dxf.end.x, 2), round(e.dxf.start.y, 2)]
                  for e in doc.modelspace() if e.dxf.layer == "ON_FUGA")
    blok = {b.name: sum(1 for e in b if e.dxftype() == "LINE") for b in doc.blocks if "-kr" in b.name}
    kullanim = sorted(e.dxf.name for e in doc.modelspace() if e.dxftype() == "INSERT" and "-kr" in e.dxf.name)
    return {"fuga": fuga, "karolaj_blok": blok, "karolaj_pencere": kullanim}


@pytest.fixture(scope="module")
def cizim(tmp_path_factory):
    return {yol: _ciz(_ie(yol), tmp_path_factory.mktemp("d250")) for yol in GIRDI}


def test_kural_satiri_62_m2_rehberin_fugasi():
    """Fuga ölçüsünün kaynağı 62 m² montaj rehberi: bantlar aynı; son fuganın üstünde `ust_bant_cm` kalır."""
    r62 = json.loads((KOK / "testler" / "paket" / "rehber62" / "veri.json").read_text(encoding="utf-8"))["fuga"]["bant"]
    assert FUGA["bant_cm"] == r62
    assert FUGA["bant_cm"][-1] + FUGA["fuga_cm"] + FUGA["ust_bant_cm"] == FUGA["duvar_yuksekligi_cm"]
    assert G.GORUNUS_FUGASI == KURAL["deger"]


@pytest.mark.parametrize("yol", GIRDI)
def test_hedefle_ayni(cizim, yol):
    """Onaylı eskizden dondurulan hedef: fuga çizgilerinin yeri ve karolaj çıtalarının sayısı (fark 0)."""
    assert _ozet(cizim[yol]) == json.loads(BEKLENEN.read_text(encoding="utf-8"))[yol]


@pytest.mark.parametrize("yol", GIRDI)
def test_fuga_yalniz_yazilan_cephede_ve_aciklikta_kesik(cizim, yol):
    ie, doc = _ie(yol), cizim[yol]
    cizgi = [e for e in doc.modelspace() if e.dxf.layer == "ON_FUGA"]
    assert cizgi and all(abs(e.dxf.start.y - e.dxf.end.y) < 1e-6 for e in cizgi)             # yatay
    ys = sorted({round(e.dxf.start.y, 3) for e in cizgi})
    assert len(ys) == 2 * len(FUGA["bant_cm"])                                              # her fuganın alt ve üst kenarı
    bot = ys[0] - FUGA["bant_cm"][0]
    assert [round(y - bot, 3) for y in ys] == sorted(z + k for z in FUGA["bant_cm"] for k in (0, FUGA["fuga_cm"]))
    plan = G.kur(copy.deepcopy(ie))
    x0 = min(min(e.dxf.start.x, e.dxf.end.x) for e in cizgi)
    assert max(max(e.dxf.start.x, e.dxf.end.x) for e in cizgi) - x0 == pytest.approx(plan.W)   # yalnız bir görünüş (ön), duvarın eninde
    from motor import cephe_gorunus as CG
    for a in CG.cephe(plan, "on")["acikliklar"]:                                              # pencere ve kapının içinden fuga geçmez
        z0 = a["z0"] if a["tur"] == "pencere" else 0.0
        for e in cizgi:
            z = e.dxf.start.y - bot
            if z0 < z < a["z1"]:
                lo, hi = sorted((e.dxf.start.x - x0, e.dxf.end.x - x0))
                assert hi <= a["u0"] + 1e-6 or lo >= a["u1"] - 1e-6, (a, lo, hi, z)


@pytest.mark.parametrize("yol", GIRDI)
def test_karolaj_cita_sayisi(cizim, yol):
    """Her bölmede (sütun − 1) düşey ve (satır − 1) yatay çıta; karolajsız pencerenin bloğu değişmez."""
    ie, doc = _ie(yol), cizim[yol]
    kr = KAROLAJ["fransiz"]
    ad = f"on-pencere-180x180-kr{kr['sutun']}x{kr['satir']}"
    duz = _ciz({**ie, "acikliklar": [{k: v for k, v in a.items() if k != "karolaj"} for a in ie["acikliklar"]]}, Path(doc.filename).parent / "duz")
    say = lambda d, n: sum(1 for e in d.blocks[n] if e.dxftype() == "LINE")
    bolme = G.PENCERE_BOLMELERI["180x180"]
    sabit = sum(1 for b in bolme if b["tur"] == "sabit")
    cita = len(bolme) * (kr["sutun"] - 1 + kr["satir"] - 1)
    assert say(doc, ad) == say(duz, "on-pencere-180x180") + cita - 3 * sabit                 # karolajlı sabitte 3 çizgili cam işareti yok
    assert sum(1 for e in doc.modelspace() if e.dxftype() == "INSERT" and e.dxf.name == ad) == sum(1 for a in ie["acikliklar"] if a.get("karolaj"))


@pytest.mark.parametrize("yol", GIRDI)
def test_anahtarsiz_cizim_aynen(cizim, yol, tmp_path):
    """Anahtarlar silinince fuga katmanı ve karolaj bloğu yok; öteki bütün varlıklar anahtarlı çizimdekilerle aynı (M-02)."""
    ie = _ie(yol)
    duz = copy.deepcopy(ie); del duz["yapi"]["fugali_cepheler"]
    duz["acikliklar"] = [{k: v for k, v in a.items() if k != "karolaj"} for a in duz["acikliklar"]]
    d0, d1 = _ciz(duz, tmp_path), cizim[yol]
    assert "ON_FUGA" not in d0.layers and not [b.name for b in d0.blocks if "-kr" in b.name]
    imza = lambda d: sorted((e.dxftype(), e.dxf.layer, e.dxf.name.split("-kr")[0] if e.dxftype() == "INSERT" else "",
                             str([round(v, 3) for v in (e.dxf.insert if e.dxftype() in ("INSERT", "TEXT", "MTEXT") and e.dxf.hasattr("insert")
                                                        else e.dxf.start if e.dxftype() == "LINE" else (0, 0, 0))]))
                            for e in d.modelspace() if e.dxf.layer != "ON_FUGA")
    assert imza(d0) == imza(d1)


def test_depoda_baska_ev_tasimiyor():
    """Yeni kural yalnız bu eve anahtarla girer (Lokman, 6 Aralık 2026 11:51:57 UTC): depodaki öteki İş Emri'lerinde iki anahtar da yok."""
    tasiyan = []
    for desen in TARANAN:
        for yol in sorted(KOK.glob(desen)):
            try:
                ie = json.loads(yol.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(ie, dict) and isinstance(ie.get("yapi"), dict) and (
                    "fugali_cepheler" in ie["yapi"] or any(isinstance(a, dict) and "karolaj" in a for a in ie.get("acikliklar") or [])):
                tasiyan.append(str(yol.relative_to(KOK)))
    assert tasiyan == GIRDI


def test_yanlis_yazim_acik_hata():
    """K21: bilinmeyen cephe, onaysız yükseklik, bölmesiz pencerede karolaj sessizce yutulmaz."""
    ie = _ie(GIRDI[0])
    for boz in (lambda d: d["yapi"].__setitem__("fugali_cepheler", ["onn"]),
                lambda d: d["yapi"].__setitem__("fugali_cepheler", "on"),
                lambda d: d["yapi"].__setitem__("duvar_yuksekligi_cm", 280),
                lambda d: next(a for a in d["acikliklar"] if a.get("olcu") == "60x40").__setitem__("karolaj", "fransiz"),
                lambda d: next(a for a in d["acikliklar"] if a.get("olcu") == "180x180").__setitem__("karolaj", "kare")):
        d = copy.deepcopy(ie); boz(d)
        with pytest.raises(G.IsEmriHatasi):
            G.kur(d)
