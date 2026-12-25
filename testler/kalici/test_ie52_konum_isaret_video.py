"""İE-52 (D-280) · arsanın konumu, mesaja konan işaret (👍) ve bayinin videosu. Gerçek Postgres, sahte Graph API; ağ, LLM ve gerçek Motor yok.

Ölçü (docs/is_emirleri/IE-52.md): metinler hedef örnekle harfi harfine aynı; konum isteği plan onayından sonra ev başına bir kez gider ve gelen
konum evin kaydında durur; işaret onay sayılmaz, 24 saatleri başlatmaz; "Videonuzu … ilettim" yalnız video gerçekten indiyse yazılır."""
from __future__ import annotations

import json
import time

import pytest

from conftest import AYAR, KOK, NUMARA_A, NUMARA_B, mesaj, sorgu, talep, tek
from sahte_meta import SahteMeta

import ayarlar as AY
import gonderici as G
import isaret as IS
import kalici
import konum as KO
import meta_api as M
import webhook as WH
import worker as W
from test_celik_akisi import buton
from test_panel import DOGRU, Istemci, pn  # noqa: F401  (pn: fixture)

PNID = "106000000000001"
HEDEF = json.loads((KOK / "testler" / "bayi_metinleri" / "hedef.json").read_text(encoding="utf-8"))
OKUMA = {"gorsel_okuma": {"acik": True, "bekle_sn": 0}}
KATMAN = {**AYAR, "enabled": True, "dry_run": False, "mesaj_katmani": True}
KONUM = {**KATMAN, "konum_isteme": {"acik": True}}
BAYI = {"kod": "TSTA", "ad": "Deneme Bayi A", "rol": "bayi", "numara": NUMARA_A}
YER = {"latitude": 37.215, "longitude": 28.363, "name": "Arsa", "address": "Muğla"}
PA04 = talep(ozet="PA-04", katalog_kodu="PA-04", yapi_turu="prefabrik")


@pytest.fixture
def meta():
    return SahteMeta()


@pytest.fixture
def gonderici(depo, meta):
    istemci = M.GraphIstemci(M.MetaAyar(phone_number_id=PNID, access_token="t" * 40, app_secret="s" * 20, verify_token="v"), http=meta)
    g = G.GonderenMeta(depo, istemci, W.KANAL, ayar_oku=lambda: KATMAN)
    return lambda: G.tur(depo, g, istemci, W.KANAL, KATMAN)


@pytest.fixture
def bayi(depo):
    depo.bayi_yaz(NUMARA_A, ad="Deneme Bayi A", kod="TSTA")
    depo.aday_yaz("PA04", "gecerli", referans_model="PA04", muhendis_kabulu={"kim": "test", "tarih": "2026-12-25", "not": ""})


def gelir(depo, tur: str, icerik: dict, mid: str, numara: str = NUMARA_A, ts: int | None = None, **ek) -> str:
    """Meta'nın mesajı webhook'un okuyucusundan geçer."""
    k = WH.Kanal(depo=depo, meta=M.MetaAyar(phone_number_id=PNID, access_token="t" * 40, app_secret="s" * 20, verify_token="v"), veri=W.KANAL)
    m = {"id": mid, "from": numara, "timestamp": str(int(ts or time.time())), "type": tur, tur: icerik, **ek}
    return WH.mesaj_isle(k, m, {}, {"enabled": True, "mode": "kayitli", "enabled_at": 0}, int(time.time()))


def tepki(depo, hedef: str, isaret: str | None = "👍", mid: str = "wamid.TEPKI1", **k) -> str:
    return gelir(depo, "reaction", {"message_id": hedef, **({"emoji": isaret} if isaret is not None else {})}, mid, **k)


def isle(depo, ayar=KATMAN) -> dict | None:
    """Kuyruktaki işi yapar → işin sonuç kaydı (iş yoksa None)."""
    r = kalici.bir_is(depo, ayar, "test-isleyici")
    return r and tek(depo, "SELECT sonuc FROM isler WHERE id = %s", r["is_id"])["sonuc"]


def gidenler(depo, alici: str = NUMARA_A) -> list[dict]:
    return sorgu(depo, "SELECT id, mesaj_id, dis_id, govde, satir FROM giden WHERE alici = %s ORDER BY olusturuldu, sira", alici)


def plan(depo, gonderici) -> dict:
    """PA-04 çizilir ve gönderilir: [Onayla] düğmeli mesajın giden satırı."""
    assert depo.mesaj_kaydet(mesaj("PA-04 olsun", PA04, bayi=BAYI)); isle(depo); gonderici()
    return next(r for r in gidenler(depo) if IS.onay_dugmesi(r["satir"]))


def onayla(depo, p: dict, ayar) -> dict:
    no, rev = IS.onay_dugmesi(p["satir"])
    g = buton(f"o:{no}:{rev}", p["dis_id"]); g["timestamp"] += 2                         # plan ulaştıktan sonra yazılmış (saniye çözünürlüğü)
    assert depo.mesaj_kaydet(g)
    r = isle(depo, ayar)
    assert r["onay"]["kabul"], r
    return g


# ───────────────────────── konum ─────────────────────────
def test_onaydan_sonra_konum_istenir_ve_gelen_konum_evin_kaydina_yazilir(depo, bayi, gonderici, meta, hizli_motor, pn):  # noqa: F811
    p = plan(depo, gonderici); no = p["satir"]["is_emri_no"]
    g = onayla(depo, p, KONUM); gonderici()
    son = [r for r in gidenler(depo) if r["mesaj_id"] == g["id"]][-1]                    # onayın cevabından sonra, ayrı mesaj
    assert son["govde"] == HEDEF["konum_istegi"]
    assert meta.gidenler()[-1]["interactive"] == {"type": "location_request_message", "body": {"text": HEDEF["konum_istegi"]},
                                                 "action": {"name": "send_location"}}
    assert gelir(depo, "location", YER, "wamid.KONUM1", context={"id": son["dis_id"], "from": PNID}) == "sahiplenildi"
    r = isle(depo, KONUM)
    assert (r["eylem"], r["konum"]) == ("cevapla", no) and gidenler(depo)[-1]["govde"] == HEDEF["konum_kaydedildi"]
    k = tek(depo, "SELECT konum FROM projeler")["konum"]
    assert (k["enlem"], k["boylam"], k["ad"], k["mesaj_id"]) == (37.215, 28.363, "Arsa", "wamid.KONUM1")
    haber = gidenler(depo, "PATRON")[-1]["govde"]
    assert "arsanın konumunu gönderdi" in haber and NUMARA_A not in haber and "37.2" not in haber
    c = Istemci(pn); c.giris(DOGRU)
    sayfa = c.git("GET", f"/panel/konusma/{NUMARA_A}")[1].decode()
    assert "Arsa konumu" in sayfa and "query=37.215000,28.363000" in sayfa


def test_konum_ev_basina_bir_kez_istenir_ve_ayar_kapaliyken_istenmez(depo, bayi, gonderici, hizli_motor):
    p = plan(depo, gonderici)
    onayla(depo, p, KATMAN)                                                              # ayar yok: bugünkü cevap
    assert HEDEF["konum_istegi"] not in [r["govde"] for r in gidenler(depo)]
    class K:                                                                             # aynı evin ikinci onayı (revizyon)
        d: dict = {}
    cikti = {"satirlar": [], "sonuc": {"onay": {"is_emri_no": "PM-1", "rev": 1, "kabul": True}}}
    for _ in range(2):
        KO.istek_kancasi(mesaj("Onayla", None), K, cikti, KONUM)
    assert [s["body"] for s in cikti["satirlar"]] == [HEDEF["konum_istegi"]]
    ret = {"satirlar": [], "sonuc": {"onay": {"is_emri_no": "PM-2", "rev": 1, "kabul": False}}}
    KO.istek_kancasi(mesaj("Onayla", None), K, ret, KONUM)
    assert ret["satirlar"] == []


def test_konumu_gelen_evden_onayda_yeniden_istenmez(depo, bayi, gonderici, hizli_motor):
    p = plan(depo, gonderici)
    gelir(depo, "location", YER, "wamid.KONUM0"); assert isle(depo, KONUM)["konum"] == p["satir"]["is_emri_no"]      # bayi konumu kendiliğinden gönderdi
    g = onayla(depo, p, KONUM)
    assert HEDEF["konum_istegi"] not in [r["govde"] for r in gidenler(depo) if r["mesaj_id"] == g["id"]]


def test_evi_olmayan_konum_kaydedilir_ve_talep_istenir(depo, bayi):
    assert gelir(depo, "location", YER, "wamid.KONUM2") == "sahiplenildi"
    r = isle(depo, {**KATMAN, **OKUMA})
    assert r["konum"] == "evsiz" and gidenler(depo)[-1]["govde"] == HEDEF["konum_evsiz"]
    assert depo.konusma_mesajlari(NUMARA_A)[0]["konum"]["enlem"] == 37.215


@pytest.mark.parametrize("v", [None, {}, {"latitude": "x", "longitude": 1}, {"latitude": 91, "longitude": 0}, {"latitude": float("nan"), "longitude": 0}])
def test_bozuk_konum_okunmaz(v):
    assert KO.coz({"type": "location", "location": v}) is None and KO.harita_adresi(v) is None


# ───────────────────────── işaret ─────────────────────────
def test_onay_bekleyen_plana_begeni_onay_sayilmaz_ve_bir_kez_hatirlatilir(depo, bayi, gonderici, meta, hizli_motor):
    p = plan(depo, gonderici); once = len(gidenler(depo))
    assert tepki(depo, p["dis_id"], "👍🏽") == "isaret+cevap"
    assert isle(depo) is None                                                            # iş açılmaz
    assert tek(depo, "SELECT durum FROM revizyonlar")["durum"] == "onay_bekliyor"
    gonderici(); son = meta.gidenler()[-1]
    assert son["text"]["body"] == HEDEF["isaret_onay_degil"] and son["context"] == {"message_id": p["dis_id"]}
    assert tepki(depo, p["dis_id"], "👍🏽") == "tekrar"                                     # aynı bildirim ikinci kez
    assert tepki(depo, p["dis_id"], None, "wamid.TEPKI2") == "isaret" and tepki(depo, p["dis_id"], "👍", "wamid.TEPKI3") == "isaret"
    assert len(gidenler(depo)) == once + 1
    onayla(depo, p, KATMAN)                                                              # düğme bugünkü gibi çalışır


def test_baska_isaret_baska_mesaj_ve_onayli_plan_cevap_dogurmaz(depo, bayi, gonderici, hizli_motor):
    p = plan(depo, gonderici); baska = next(r for r in gidenler(depo) if r["dis_id"] and r["dis_id"] != p["dis_id"])
    assert tepki(depo, p["dis_id"], "❤️", "wamid.T1") == "isaret"
    assert tepki(depo, baska["dis_id"], "👍", "wamid.T2") == "isaret"
    assert tepki(depo, "wamid.BILINMEYEN", "👍", "wamid.T3") == "isaret"
    onayla(depo, p, KATMAN); n = len(gidenler(depo))
    assert tepki(depo, p["dis_id"], "👍", "wamid.T4") == "isaret" and len(gidenler(depo)) == n


def test_dugmesi_calismayan_plana_begeni_hatirlatma_dogurmaz(depo, bayi, gonderici, hizli_motor):
    """Bayi "Revize et"e bastı: eski revizyon kayıtta "onay bekliyor" kalır ama Onayla artık çalışmaz."""
    p = plan(depo, gonderici); no, rev = IS.onay_dugmesi(p["satir"])
    assert depo.mesaj_kaydet(buton(f"r:{no}:{rev}", p["dis_id"])); isle(depo)
    assert tepki(depo, p["dis_id"]) == "isaret"


def test_isaret_gelen_kutusunda_son_mesajin_yerine_gecmez(depo, bayi, gonderici, hizli_motor):
    p = plan(depo, gonderici); [once] = depo.konusma_listesi()
    tepki(depo, p["dis_id"], "❤️", ts=int(time.time()) + 1)
    assert depo.konusma_listesi() == [once] and once["son_metin"] == "PA-04 olsun" and once["sahiplenildi"]


def test_kayitsiz_ya_da_eski_isaret_yazilmaz(depo, bayi):
    assert tepki(depo, "wamid.X1", numara=NUMARA_B) == "atlandi"
    assert tepki(depo, "wamid.X1", ts=int(time.time()) - WH.ESKI_SN - 5) == "atlandi"
    assert gelir(depo, "reaction", {}, "wamid.T5") == "atlandi"
    assert sorgu(depo, "SELECT id FROM mesajlar") == []


def test_isaret_cevap_penceresini_acmaz_ve_panelde_gorunur(depo, bayi, gonderici, hizli_motor, pn):  # noqa: F811
    p = plan(depo, gonderici); once = depo.son_gelen_zamani(NUMARA_A)
    with depo.baglan() as c, c.transaction():
        c.execute("UPDATE mesajlar SET wa_zamani = wa_zamani - interval '30 hours' WHERE gonderen = %s", (NUMARA_A,))
    tepki(depo, p["dis_id"])
    assert depo.son_gelen_zamani(NUMARA_A) == pytest.approx(once - 30 * 3600, abs=1)
    gonderici()
    assert gidenler(depo)[-1]["dis_id"] is None                                          # pencere kapalı: hatırlatma gitmez
    c = Istemci(pn); c.giris(DOGRU)
    assert "mesaja işaret (onay sayılmaz)" in c.git("GET", f"/panel/konusma/{NUMARA_A}")[1].decode()


# ───────────────────────── video ─────────────────────────
def test_video_iner_ve_bayiye_soylenir(depo, bayi, gonderici, meta):
    meta.medya_icerik = b"\0\0\0\x18ftypmp42" + b"\0" * 40
    assert gelir(depo, "video", {"id": "77002", "mime_type": "video/mp4"}, "wamid.VID1") == "sahiplenildi"
    assert gonderici()["medya"] == {"indirildi": 1, "hata": 0}
    r = isle(depo, {**KATMAN, **OKUMA})
    assert (r["eylem"], r["video"]) == ("cevapla", "indi") and gidenler(depo)[-1]["govde"] == HEDEF["video"]
    assert tek(depo, "SELECT yol FROM gelen_dosyalar")["yol"].endswith(".mp4")
    assert "video gönderdi. Panelden indirip izleyebilirsiniz." in gidenler(depo, "PATRON")[-1]["govde"]


def test_video_inmediyse_ilettim_yazmaz_ve_kayitsizin_videosu_inmez(depo, bayi, gonderici, meta):
    meta.hatalar["indir"] = True
    gelir(depo, "video", {"id": "77003", "mime_type": "video/mp4"}, "wamid.VID2"); gonderici()
    isle(depo, {**KATMAN, **OKUMA})
    assert gidenler(depo)[-1]["govde"] == HEDEF["video_kayit_inmedi"] and "Video indirilemedi." in gidenler(depo, "PATRON")[-1]["govde"]
    n = tek(depo, "SELECT count(*) AS n FROM gelen_dosyalar")["n"]
    assert gelir(depo, "video", {"id": "77004", "mime_type": "video/mp4"}, "wamid.VID3", numara=NUMARA_B).startswith("kayitsiz")
    assert tek(depo, "SELECT count(*) AS n FROM gelen_dosyalar")["n"] == n


@pytest.mark.parametrize("mime, uzanti", [("video/mp4", ".mp4"), ("video/3gpp", ".3gp")])
def test_video_dosyasi_uzantili_iner(mime, uzanti):
    assert G.guvenli_ad(None, mime, "77002") == f"medya_77002{uzanti}"


# ───────────────────────── ayar ve yük ─────────────────────────
def test_ayar_kapali_baslar(tmp_path):
    assert AY.VARSAYILAN["konum_isteme"] == {"acik": False} and AY.oku(tmp_path)["konum_isteme"]["acik"] is False
    assert AY.main(["--veri", str(tmp_path), "yaz", "konum_isteme", '{"acik": true}']) == 0 and AY.oku(tmp_path)["konum_isteme"] == {"acik": True}


def test_konum_isteginin_basligi_olmaz():
    i = {"type": "location_request_message", "body": {"text": "x"}, "action": {"name": "send_location"}, "footer": {"text": "y"}}
    with pytest.raises(M.EtkilesimGecersiz):
        M.etkilesim_yuku({"body": "x", "interactive": i}, None)
