"""İE-49 (D-276) · okundu / yazıyor bildirimi, alıntılı cevap ve sesli mesaj. Gerçek Postgres, sahte Graph API; ağ ve LLM yok.

Ölçü (docs/is_emirleri/IE-49.md): metin hedef örnekle harfi harfine aynı; "okundu" cevap verilecek mesajda ilk turda gider, öteki mesajda
gitmez; "ilettim" yalnız ses kaydı gerçekten indiyse yazılır; iki ayar kapalıyken giden yükler bugünkü gibidir."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from conftest import AYAR, BAYI_A, BAYI_B, KOK, NUMARA_A, NUMARA_B, mesaj, sorgu, talep, tek
from sahte_meta import SahteMeta

import ayarlar as AY
import gonderici as G
import kalici
import meta_api as M
import webhook as WH
import worker as W

PNID = "106000000000001"
NUMARA_P = "900000000909"
HEDEF = json.loads((KOK / "testler" / "bayi_metinleri" / "hedef.json").read_text(encoding="utf-8"))
OKUMA = {"gorsel_okuma": {"acik": True, "bekle_sn": 0}}
AYAR_AC = {**AYAR, "enabled": True, "dry_run": False, "okundu_yaziyor": {"acik": True}, "alintili_cevap": {"acik": True}, **OKUMA}
AYAR_KAPALI = {**AYAR, "enabled": True, "dry_run": False}


@pytest.fixture
def meta():
    return SahteMeta()


@pytest.fixture
def gonderici(depo, meta):
    """tur(ayar): göndericinin bir turu. Dönen: turun sayımı."""
    istemci = M.GraphIstemci(M.MetaAyar(phone_number_id=PNID, access_token="t" * 40, app_secret="s" * 20, verify_token="v"), http=meta)
    durum = {"ayar": AYAR_AC}
    g = G.GonderenMeta(depo, istemci, W.KANAL, ayar_oku=lambda: durum["ayar"])

    def tur(ayar=AYAR_AC):
        durum["ayar"] = ayar
        return G.tur(depo, g, istemci, W.KANAL, ayar)
    return tur


def selam(metin="merhaba", **k):
    return mesaj(metin, talep("selam", "selam"), **k)


def isle(depo, ayar=AYAR):
    return kalici.bir_is(depo, ayar, "test-isleyici")


def geri_al(depo, mid: str, sn: int) -> None:
    """Son bildirimi sn saniye öncesine alır (beklemeden yenileme denemesi)."""
    with depo.baglan() as c, c.transaction():
        c.execute("UPDATE mesajlar SET yaziyor_bildirildi = yaziyor_bildirildi - make_interval(secs => %s) WHERE id = %s", (sn, mid))


# ───────────────────────── okundu / yazıyor ─────────────────────────
def test_okundu_ve_yaziyor_ilk_turda_cevaptan_once(depo, gonderici, meta):
    g = selam(); depo.mesaj_kaydet(g)
    assert gonderici()["okundu"] == {"bildirildi": 1, "hata": 0}                       # ajan işi daha almadı: tik ve "yazıyor" ilk turda
    assert meta.okundular() == [{"messaging_product": "whatsapp", "status": "read", "message_id": g["id"], "typing_indicator": {"type": "text"}}]
    r = tek(depo, "SELECT okundu_bildirildi - alindi < interval '5 seconds' AS hizli, yaziyor_sayisi FROM mesajlar")
    assert r == {"hizli": True, "yaziyor_sayisi": 1}
    isle(depo); gonderici()
    assert len(meta.okundular()) == 1 and len(meta.gidenler()) == 1                    # cevap gitti; ikinci bildirim yok


def test_is_bitmisse_yalniz_okundu(depo, gonderici, meta):
    depo.mesaj_kaydet(selam()); isle(depo)                                             # ajan göndericiden hızlı: cevap aynı turda gider
    gonderici()
    [o] = meta.okundular()
    assert "typing_indicator" not in o
    assert [i["url"].rsplit("/", 1)[1] for i in meta.istekler] == ["messages", "messages"] and json.loads(meta.istekler[0]["data"])["status"] == "read"


def test_uzun_iste_yaziyor_yenilenir_ve_tavanda_durur(depo, gonderici, meta):
    g = selam(); depo.mesaj_kaydet(g)
    assert depo.is_al("yavas-isleyici") is not None                                    # iş sürüyor
    gonderici(); gonderici()
    assert len(meta.okundular()) == 1                                                  # 20 saniye dolmadan yenilenmez
    for _ in range(12):
        geri_al(depo, g["id"], 21); gonderici()
    assert len(meta.okundular()) == depo.YAZIYOR_EN_COK == 9 and all("typing_indicator" in o for o in meta.okundular())


def test_arka_arkaya_mesajda_ikisi_de_okunur_yalniz_sonuncu_yenilenir(depo, gonderici, meta):
    t = time.time()
    a, b = selam("bir", ts=t - 5), selam("iki", ts=t - 3)
    depo.mesaj_kaydet(a); depo.mesaj_kaydet(b)
    gonderici()
    assert [o["message_id"] for o in meta.okundular()] == [a["id"], b["id"]]
    geri_al(depo, a["id"], 21); geri_al(depo, b["id"], 21); gonderici()
    assert [o["message_id"] for o in meta.okundular()][2:] == [b["id"]]


def test_cevap_verilmeyecek_ve_deneme_mesajinda_gitmez(depo, gonderici, meta):
    kayitsiz = selam(numara=NUMARA_B, bayi=BAYI_B)
    depo.kayitsiz_mesaj_kaydet({**kayitsiz, "bayi": None}, "Bu hat bayiler içindir.")   # sahiplenilmeyen mesaj
    depo.bayi_yaz("900000000303", ad="Kuru Koşu", kod="TEST", rol="test")
    depo.mesaj_kaydet(selam(numara="900000000303", bayi=depo.gelen_bayisi("900000000303")))   # kuru koşu kartı
    depo.mesaj_kaydet({**selam(), "phone_number_id": "106000000000999"})               # başka hattın mesajı
    eski = selam(); depo.mesaj_kaydet(eski)
    with depo.baglan() as c, c.transaction():
        c.execute("UPDATE mesajlar SET alindi = now() - interval '11 minutes' WHERE id = %s", (eski["id"],))
    gonderici()
    assert meta.okundular() == []


@pytest.mark.parametrize("ayar", [AYAR_KAPALI, {**AYAR_AC, "enabled": False}, {**AYAR_AC, "dry_run": True}])
def test_ayar_kapali_kanal_kapali_ya_da_dry_run(depo, gonderici, meta, ayar):
    depo.mesaj_kaydet(selam()); gonderici(ayar)
    assert meta.istekler == [] and tek(depo, "SELECT yaziyor_sayisi FROM mesajlar")["yaziyor_sayisi"] == 0


def test_okundu_hatasi_cevabi_durdurmaz_ve_her_turda_denenmez(depo, gonderici, meta, capsys):
    meta.hatalar["okundu"] = True
    g = selam(); depo.mesaj_kaydet(g); isle(depo)
    say = gonderici()
    assert say["okundu"] == {"bildirildi": 0, "hata": 1} and say["kabul_edildi"] == 1
    cikti = capsys.readouterr().out
    assert "okundu bildirilemedi" in cikti and g["id"] not in cikti and NUMARA_A not in cikti and "t" * 40 not in cikti
    gonderici()
    assert len(meta.okundular()) == 1                                                  # 20 saniye dolmadı
    meta.hatalar.clear(); geri_al(depo, g["id"], 21); gonderici()
    assert len(meta.okundular()) == 2 and tek(depo, "SELECT okundu_bildirildi FROM mesajlar")["okundu_bildirildi"] is not None


def test_baglanti_hatasinda_ve_sure_dolunca_kalan_sonraki_tura_kalir(depo, gonderici, meta, monkeypatch):
    """İnceleme bulgusu: asılı kalan bildirim çağrısı bekleyen cevapları geciktirmesin."""
    t = time.time()
    for i in range(3):
        depo.mesaj_kaydet(selam(f"m{i}", ts=t - 5 + i))
    isle(depo)
    asil = M.GraphIstemci.okundu; cagri = []

    def kop(self, mid, yaziyor=False):
        cagri.append(mid); raise M.MetaHatasi("bağlantı: timed out")
    monkeypatch.setattr(M.GraphIstemci, "okundu", kop)
    say = gonderici()
    assert len(cagri) == 1 and say["okundu"] == {"bildirildi": 0, "hata": 1} and say["kabul_edildi"] == 1
    monkeypatch.setattr(M.GraphIstemci, "okundu", asil); monkeypatch.setattr(G, "OKUNDU_TUR_SN", 0)
    assert gonderici()["okundu"] == {"bildirildi": 0, "hata": 0} and meta.okundular() == []
    monkeypatch.setattr(G, "OKUNDU_TUR_SN", 5)
    assert gonderici()["okundu"]["bildirildi"] == 2 and M.OKUNDU_ZAMAN_ASIMI_SN <= 5


# ───────────────────────── alıntılı cevap ─────────────────────────
def test_tek_mesajda_alinti_yok_iki_mesajda_ikisi_de_alintili(depo, gonderici, meta):
    t = time.time()
    depo.mesaj_kaydet(selam("tek", ts=t - 60)); isle(depo); gonderici()
    assert "context" not in meta.gidenler()[0]
    a, b = selam("bir", ts=t - 5), selam("iki", ts=t - 3)
    depo.mesaj_kaydet(a); depo.mesaj_kaydet(b)
    isle(depo); gonderici(); isle(depo); gonderici()
    _, ca, cb = meta.gidenler()
    assert ca["context"] == {"message_id": a["id"]} and cb["context"] == {"message_id": b["id"]}
    assert [r["alinti_id"] for r in sorgu(depo, "SELECT alinti_id FROM giden ORDER BY olusturuldu, sira")] == [None, a["id"], b["id"]]


def test_cevaptan_sonra_yazilan_mesaj_ve_baska_bayi_alinti_dogurmaz(depo, gonderici, meta):
    t = time.time()
    depo.mesaj_kaydet(selam("bir", ts=t - 5)); isle(depo); gonderici()                  # cevap gitti
    depo.mesaj_kaydet(selam("iki", ts=t)); depo.mesaj_kaydet(selam("öteki bayi", numara=NUMARA_B, bayi=BAYI_B, ts=t))
    isle(depo); isle(depo); gonderici()
    assert len(meta.gidenler()) == 3 and not any("context" in y for y in meta.gidenler())


def test_cevabin_yalniz_ilk_satiri_alintilar_erken_satir_dahil(depo, gonderici, meta):
    t = time.time(); a = selam("bir", ts=t - 5)
    depo.mesaj_kaydet(a); depo.mesaj_kaydet(selam("iki", ts=t - 3))
    alinan = depo.is_al("test-isleyici")
    depo.ara_satir_yaz(alinan["is"]["id"], "test-isleyici", a["id"], W.giden_metin(a, "Planınızı hazırlıyorum.", depo.ERKEN_SIRA))
    gonderici()
    with depo.baglan() as c, c.transaction():                                          # aynı cevabın ikinci satırı
        s = W.giden_metin(a, "Planınız hazır.", 1)
        c.execute("INSERT INTO giden (id, is_id, mesaj_id, sira, alici, tur, kind, govde, satir) VALUES (%s, %s, %s, 1, %s, 'cevap', 'text', %s, %s)",
                  (s["id"], alinan["is"]["id"], a["id"], NUMARA_A, s["body"], json.dumps(s)))
    gonderici()
    erken, sonra = meta.gidenler()
    assert erken["context"] == {"message_id": a["id"]} and "context" not in sonra


def test_hazirliyorum_satiri_cevap_sayilmaz(depo, gonderici, meta):
    """İnceleme bulgusu: "hazırlıyorum" gittikten sonra yazılan ikinci mesajın cevabı da kendi mesajını alıntılar."""
    a = selam("bir", ts=time.time() - 5); depo.mesaj_kaydet(a)
    alinan = depo.is_al("test-isleyici")
    depo.ara_satir_yaz(alinan["is"]["id"], "test-isleyici", a["id"], W.giden_metin(a, "Planınızı hazırlıyorum.", depo.ERKEN_SIRA))
    gonderici()
    b = selam("iki"); depo.mesaj_kaydet(b)
    depo.is_geri_birak(alinan["is"]["id"], "test-isleyici", "test"); isle(depo); isle(depo); gonderici()
    erken, ca, cb = meta.gidenler()
    assert "context" not in erken and ca["context"] == {"message_id": a["id"]} and cb["context"] == {"message_id": b["id"]}


def test_patron_bildirimi_alintilamaz_ve_ayar_kapaliyken_yuk_aynidir(depo, gonderici, meta):
    depo.bayi_yaz(NUMARA_P, ad="Patron", rol="patron")
    p = selam(numara=NUMARA_P, bayi=depo.gelen_bayisi(NUMARA_P), ts=time.time() - 30); p["role"] = "patron"
    depo.mesaj_kaydet(p); isle(depo); gonderici(AYAR_KAPALI)
    t = time.time()
    for ts in (t - 5, t - 3):
        depo.mesaj_kaydet(mesaj("", talep("diger"), tur="sticker", ts=ts))
    isle(depo); gonderici(AYAR_AC); isle(depo); gonderici(AYAR_KAPALI)
    y = meta.gidenler()[1:]
    assert [(NUMARA_P == x["to"], "context" in x) for x in y] == [(False, True), (True, False), (False, False), (True, False)]


def test_alinti_hatasi_cevabi_dusurmez(depo, gonderici, meta, monkeypatch):
    t = time.time()
    depo.mesaj_kaydet(selam("bir", ts=t - 5)); depo.mesaj_kaydet(selam("iki", ts=t - 3)); isle(depo)

    def patlat(*a):
        raise RuntimeError("sorgu hatası")
    monkeypatch.setattr(depo, "alinti_gerekir", patlat)
    assert gonderici()["kabul_edildi"] == 1 and "context" not in meta.gidenler()[0]


# ───────────────────────── sesli mesaj ─────────────────────────
def webhook_mesaji(depo, tur: str, mid: str, numara: str = NUMARA_A) -> str:
    k = WH.Kanal(depo=depo, meta=M.MetaAyar(phone_number_id=PNID, access_token="t" * 40, app_secret="s" * 20, verify_token="v"), veri=W.KANAL)
    m = {"id": mid, "from": numara, "timestamp": str(int(time.time())), "type": tur, tur: {"id": "77001", "mime_type": "audio/ogg; codecs=opus", "voice": True}}
    return WH.mesaj_isle(k, m, {}, {"enabled": True, "mode": "kayitli", "enabled_at": 0}, int(time.time()))


def bayiye(depo) -> list[str]:
    return [r["govde"] for r in sorgu(depo, "SELECT govde FROM giden WHERE alici = %s ORDER BY olusturuldu, sira", NUMARA_A)]


def test_ses_iner_onayli_metin_ve_patron_bildirimi(depo, gonderici, meta):
    depo.bayi_yaz(NUMARA_A, ad="Deneme Bayi A", kod="TSTA")
    meta.medya_icerik = b"OggS" + b"\0" * 60
    assert webhook_mesaji(depo, "audio", "wamid.SES1") == "sahiplenildi"
    assert gonderici()["medya"] == {"indirildi": 1, "hata": 0}
    r = isle(depo, {**AYAR, **OKUMA})
    assert r["eylem"] == "cevapla" and r["gerekce"] == "sesli mesaj"
    assert bayiye(depo) == [HEDEF["sesli_mesaj"]]
    d = tek(depo, "SELECT yol, mime FROM gelen_dosyalar")
    assert Path(d["yol"]).read_bytes() == meta.medya_icerik and d["yol"].endswith(".ogg")            # Lokman panelden indirip dinler
    [p] = sorgu(depo, "SELECT govde FROM giden WHERE alici = 'PATRON'")
    assert "sesli mesaj gönderdi. Panelden indirip dinleyebilirsiniz." in p["govde"] and NUMARA_A not in p["govde"]


def test_ses_inmediyse_ilettim_yazmaz(depo, gonderici, meta):
    depo.bayi_yaz(NUMARA_A, ad="Deneme Bayi A", kod="TSTA")
    meta.hatalar["indir"] = True
    webhook_mesaji(depo, "audio", "wamid.SES2"); gonderici()
    isle(depo, {**AYAR, **OKUMA})
    assert bayiye(depo) == [HEDEF["sesli_mesaj_kayit_inmedi"]]
    assert "Ses kaydı indirilemedi." in tek(depo, "SELECT govde FROM giden WHERE alici = 'PATRON'")["govde"]


def test_ses_beklenirken_iner_ve_yeniden_denenen_is_yeniden_beklemez(depo, monkeypatch):
    """Kayıt iş başladıktan sonra inerse cevap onu görür; bekleme en çok SES_BEKLE_SN; sonuç iş satırında."""
    g = mesaj("", None, tur="audio"); depo.mesaj_kaydet(g)
    cagri = []
    monkeypatch.setattr(kalici, "medya_bekle", lambda *a, **k: cagri.append(k) or {"yol": "x"})
    isle(depo, {**AYAR, **OKUMA})
    assert cagri == [{"en_cok_sn": kalici.SES_BEKLE_SN}] and bayiye(depo) == [HEDEF["sesli_mesaj"]]
    assert tek(depo, "SELECT cikarim FROM isler")["cikarim"] == {"ses": {"indi": True}}


def test_medya_bekle_tavani(depo):
    g = mesaj("", None, tur="audio"); depo.mesaj_kaydet(g); depo.gelen_dosya_ekle(g["id"], "77001", None, "audio/ogg")
    uyku = []
    assert kalici.medya_bekle(depo, g, {}, uyu=uyku.append, en_cok_sn=kalici.SES_BEKLE_SN) is None
    assert sum(uyku) == kalici.SES_BEKLE_SN == 30


def test_kayitsiz_gonderenin_sesi_ve_bayinin_cikartmasi_inmez(depo):
    """İE-52'den beri bayinin videosu da iner (test_ie52_konum_isaret_video.py); kayıtsız gönderenin sesi ve çıkartma inmez."""
    depo.bayi_yaz(NUMARA_A, ad="Deneme Bayi A", kod="TSTA")
    assert webhook_mesaji(depo, "audio", "wamid.SES3", numara=NUMARA_B).startswith("kayitsiz")
    assert webhook_mesaji(depo, "sticker", "wamid.CIK3") == "sahiplenildi"
    assert sorgu(depo, "SELECT * FROM gelen_dosyalar") == []


@pytest.mark.parametrize("mime, uzanti", [("audio/ogg; codecs=opus", ".ogg"), ("audio/mpeg", ".mp3"), ("audio/mp4", ".m4a"), ("audio/aac", ".aac"),
                                          ("audio/amr", ".amr")])
def test_ses_dosyasi_uzantili_iner(mime, uzanti):
    assert G.guvenli_ad(None, mime, "77001") == f"medya_77001{uzanti}"


# ───────────────────────── ayar ─────────────────────────
def test_ayarlar_varsayilan_kapali_ve_birlesir(tmp_path):
    assert AY.VARSAYILAN["okundu_yaziyor"] == {"acik": False} and AY.VARSAYILAN["alintili_cevap"] == {"acik": False}
    assert AY.oku(tmp_path)["okundu_yaziyor"]["acik"] is False
    assert AY.main(["--veri", str(tmp_path), "yaz", "okundu_yaziyor", '{"acik": true}']) == 0
    a = AY.oku(tmp_path)
    assert a["okundu_yaziyor"] == {"acik": True} and a["alintili_cevap"] == {"acik": False}


@pytest.mark.parametrize("anahtar", ["okundu_yaziyor", "alintili_cevap"])
def test_yanlis_bicimli_ayar_yazilmaz_ve_gonderimi_durdurmaz(depo, gonderici, meta, tmp_path, capsys, anahtar):
    """İnceleme bulgusu: `ayar.sh okundu_yaziyor true` reddedilir; elle yazılmışsa kapalı sayılır, cevap gider."""
    assert AY.main(["--veri", str(tmp_path), "yaz", anahtar, "true"]) == 1 and "DUR" in capsys.readouterr().err
    assert AY.oku(tmp_path)[anahtar] == {"acik": False}
    depo.mesaj_kaydet(selam()); isle(depo)
    assert gonderici({**AYAR_KAPALI, anahtar: True})["kabul_edildi"] == 1 and meta.okundular() == []
