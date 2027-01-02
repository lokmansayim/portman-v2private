"""İE-50 (D-286, D-288) · onaylı altı adımlı görüşme akışı, kalıcı akış (gerçek Postgres, sahte WhatsApp, kayıtlı okuma; LLM yok).

Lokman, 2 Ocak 2027 08:14:04 UTC kartı "Evet, taslaktaki gibi"; 08:15:33 UTC "… 'Portman Kullanım Klavuzu' olarak değiştir ve bu akışı paylaş".
Mesajların metni `testler/test_kilavuz.py`'de onaylı taslakla kıyaslanır (gerçek Motor). Burada denenen: adımların sırası, geri dönüşler ve
kayıt. Cümle çeşidi denenmez (D-286): okunamayan söz tek yoldan geçer, bulunulan adımın düğmesi yeniden gelir.

Koşum: PORTMAN_TEST_PG="host=127.0.0.1 port=55432 user=postgres" python -m pytest testler/kalici/test_adimli_akis.py -q
"""
from __future__ import annotations

from conftest import NUMARA_A, mesaj, talep, tek

import adim as AD
import kalici
import worker as W
from test_celik_akisi import BAYI_KART, hizli_genel, isle_hepsi  # noqa: F401  (hizli_genel: fixture)
from test_cati_onaydan_sonra import _pf_kabul
from test_standart_adimi import ACIK, DIGER, PA06, bas, bayi, dugmeler, durum, form_token, formu_gonder, patron, rev, revler, yaz

AKIS = {**ACIK, "menu": {"acik": True}, "konum_isteme": {"acik": True}}
KILAVUZ = {**AKIS, "kilavuz": {"url": "https://portman.ornek.invalid/rehber/x/"}}
PLAN = ["Onayla", "Revize et"]


class Gorusme:
    """Bir bayi; her çağrı bir mesajdır ve bayiye giden satırları döner."""

    def __init__(self, depo, wa, ayar: dict = AKIS, **kabul):
        self.depo, self.wa, self.ayar, self.g = depo, wa, ayar, {}
        _pf_kabul(depo, *kabul.values())

    def _son(self, r: dict, g: dict) -> list[dict]:
        kalici.gonder(self.depo, self.wa)
        self.r, self.g = r, g
        return bayi(self.depo, g)

    def yaz(self, metin: str, t: dict | None = DIGER) -> list[dict]:
        return self._son(*yaz(self.depo, metin, t, self.ayar))

    def bas(self, satir: dict, baslik: str) -> list[dict]:
        return self._son(*bas(self.depo, secimler(satir)[baslik], self.ayar))

    def form(self, satir: dict, **alan) -> list[dict]:
        return self._son(*formu_gonder(self.depo, form_token(satir), self.ayar, **alan))

    def gonder(self, tur: str) -> list[dict]:
        g = mesaj("", None, bayi=BAYI_KART, tur=tur)
        assert self.depo.mesaj_kaydet(g)
        [r] = isle_hepsi(self.depo, self.ayar)
        return self._son(r, g)


def secimler(satir: dict) -> dict[str, str]:
    """Düğmelerin ya da liste satırlarının {başlık: kimlik}'i."""
    a = (satir.get("interactive") or {}).get("action") or {}
    return dugmeler(satir) or {r["title"]: r["id"] for x in a.get("sections", []) for r in x["rows"]}


def goru(satirlar: list[dict]) -> list[tuple[str, list[str]]]:
    """Bayinin gördüğü: [(mesajın ilk satırı, düğmeleri)]; PDF ve konum satırı da türüyle."""
    out = []
    for s in satirlar:
        i = s.get("interactive") or {}
        d = list(secimler(s)) or [v for k, v in ((i.get("action") or {}).get("parameters") or {}).items() if k in ("flow_cta", "display_text")]
        out.append(((s.get("body") or "").split("\n")[0].strip("*") if s["kind"] != "document" else "PDF", d))
    return out


# ───────────────────────── baştan sona ─────────────────────────
def test_plandan_teklife(depo, wa, hizli_motor):
    """Plan → çatı → özellikler formu → özet → "Değiştir" ile çatı ve pencere → özet → teklif. Her adım tek mesajda ve kendi düğmesiyle."""
    b = Gorusme(depo, wa)
    plan, pdf = b.yaz("PA-06 olsun", PA06)
    assert goru([plan, pdf]) == [("Adım 3 / 6 · Planı kontrol edin", PLAN), ("PDF", [])] and pdf["filename"] == "PA-06 r01.pdf"
    [cati] = b.bas(plan, "Onayla")[:1]
    assert goru([cati])[0][0] == "Adım 4 / 6 · Çatıyı seçin" and rev(depo)["durum"] != "onaylandi"      # M-08: onay o an kaydedilmez
    oz = b.bas(cati, "2. PA-06-K")
    form = oz[-1]
    assert goru([form]) == [("Adım 5 / 6 · Özellikler ve özet", ["Standartlar"])]
    assert all("Onayla" not in secimler(x) for x in oz), "çatı seçildikten sonra plan yeniden onaya gitmez"

    ozet = b.form(form, kaplama="sandvic", ic_duvar="100", musteri="Ayşe Kaya")[0]
    assert goru([ozet]) == [("Adım 5 / 6 · Özet", ["Teklif iste", "Değiştir"])]
    for satir in ("Ev: PA-06, 2+1, 87 m²", "Çatı: kırma", "Standart dışı: çatı kaplaması sandviç panel, iç duvar 100 mm", "Müşteri: Ayşe Kaya"):
        assert satir in ozet["body"].split("\n"), ozet["body"]

    [liste] = b.bas(ozet, "Değiştir")
    assert list(secimler(liste)) == ["Pencere ölçüsü", "Çatı", "Başka ev", "Özellikler", "Yeni çizim", "Lokman Bey'e not"]
    cati = b.bas(liste, "Çatı")[0]
    ozet = b.bas(cati, "3. PA-06-C")[0]                                     # özellikler durur, form yeniden gelmez
    assert goru([ozet])[0][0] == "Adım 5 / 6 · Özet" and "Çatı: beşik + salonda cumba" in ozet["body"] and "iç duvar 100 mm" in ozet["body"]

    [liste] = b.bas(ozet, "Değiştir")
    [pencere] = b.bas(liste, "Pencere ölçüsü")
    [olcu] = b.bas(pencere, "Mutfak · sol duvar")
    assert olcu["body"] == "Mutfak penceresi (sol, 120x100) hangi ölçü olsun?" and list(dugmeler(olcu)) == ["120x120", "160x120", "Başka ölçü"]
    assert b.bas(olcu, "Başka ölçü")[0]["body"] == AD.BASKA_OLCU
    assert b.yaz("geniş olsun")[0]["body"] == AD.OLCU_OKUNMADI
    plan = b.yaz("140x120")[0]
    assert goru([plan]) == [("Adım 3 / 6 · Planı kontrol edin", PLAN)]
    assert "Değişiklik: mutfak penceresi (sol) 140x120." in plan["body"]
    ozet = b.bas(plan, "Onayla")[0]                                         # çatı ve özellikler seçili: doğrudan özet
    assert goru([ozet])[0][0] == "Adım 5 / 6 · Özet" and "Plan değişikliği: mutfak penceresi (sol) 140x120" in ozet["body"]

    teklif = b.bas(ozet, "Teklif iste")
    assert goru(teklif)[0][0] == "Adım 6 / 6 · Kontrol ve teklif" and rev(depo)["durum"] == "onaylandi"
    assert [s["interactive"]["type"] for s in teklif if s.get("interactive")] == ["location_request_message"]
    x = b.yaz("tamam", talep("onay", "tamam"))
    assert "Sonucu bu sohbete yazacağım." in x[0]["body"], (x[0]["body"], b.r)


def test_her_cevap_bulunulan_adimla_biter(depo, wa, hizli_motor):
    """D-286: okunamayan söz, ses, emoji, "tamam" ve soru plana dokunmaz; cevap Adım 3'ün düğmeleriyle biter. Okunamayan istek son
    kontrole not düşer, Lokman'a ayrı mesaj gitmez."""
    b = Gorusme(depo, wa)
    plan, pdf = b.yaz("PA-06 olsun", PA06)
    bekliyor = "Adım 3 / 6: PA-06 r01 sizi bekliyor."
    for soz, t in (("tamam", talep("onay", "tamam")), ("👍", None), ("teşekkürler", DIGER), ("bu evin garantisi kaç yıl", talep("soru", "garanti"))):
        x = b.yaz(soz, t)
        assert x[-1]["body"].endswith(bekliyor) and list(dugmeler(x[-1])) == PLAN, (soz, goru(x), b.r)
    x = b.gonder("audio")
    assert x[-1]["body"].endswith(bekliyor) and list(dugmeler(x[-1])) == PLAN
    x = b.yaz("şu girişi biraz ferahlatsak mı", talep("revizyon", "girişi ferahlatmak"))
    assert x[-1]["body"] == f"Bunu kendim yapamıyorum. Lokman Bey'e not yazdım; son kontrolde görür.\n\n{bekliyor}" and not patron(depo, b.g)
    assert [n["metin"] for n in durum(depo)["yapilamayan"]] == ["şu girişi biraz ferahlatsak mı"]
    assert revler(depo) == [(1, "onay_bekliyor")]
    b.bas(plan, "Onayla")                                                   # ilk mesajın düğmesi hâlâ geçerli
    assert b.r["eylem"] == "secenek"


def test_revize_listesi(depo, wa, hizli_motor):
    """"Revize et" listesi: özellikler formu, başka ev, yeni çizim, not. Değişmeyen form yeni revizyon üretmez."""
    b = Gorusme(depo, wa)
    plan, pdf = b.yaz("PA-06 olsun", PA06)
    [liste] = b.bas(plan, "Revize et")
    assert list(secimler(liste)) == ["Pencere ölçüsü", "Başka ev", "Özellikler", "Yeni çizim", "Lokman Bey'e not"]
    [form] = b.bas(liste, "Özellikler")
    plan2 = b.form(form, ic_duvar="100")[0]
    assert goru([plan2]) == [("Adım 3 / 6 · Planı kontrol edin", PLAN)] and "PA-06 r02. Değişiklik: iç duvar 100 mm." in plan2["body"]
    [liste2] = b.bas(plan2, "Revize et")
    [form] = b.bas(liste2, "Özellikler")
    x = b.form(form, ic_duvar="100")
    assert x[-1]["body"] == f"{AD.OZELLIK_AYNI}\n\nAdım 3 / 6: PA-06 r02 sizi bekliyor." and len(revler(depo)) == 2
    assert b.bas(liste2, "Yeni çizim")[-1]["body"] == AD.CIZIM_ISTE
    assert b.bas(liste2, "Lokman Bey'e not")[-1]["body"] == AD.NOT_ISTE
    x = b.yaz("müşteri öğleden sonra aransın")
    assert x[-1]["body"] == f"{AD.NOT_YAZILDI}\n\nAdım 3 / 6: PA-06 r02 sizi bekliyor." and not patron(depo, b.g)
    assert [n["metin"] for n in durum(depo)["yapilamayan"]] == ["müşteri öğleden sonra aransın"]
    eski = b.bas(liste, "Pencere ölçüsü")                                    # r01'in listesi: plan değişti
    assert eski[-1]["body"].startswith(AD.ESKI_DUGME) and list(dugmeler(eski[-1])) == PLAN


def test_planlarim_kaldigi_adimdan(depo, wa, hizli_motor):
    """"/planlarim": her satır ev adı ve durumuyla. Seçilen plan kaldığı adımdan sürer; öteki plan listede kalır."""
    b = Gorusme(depo, wa, evler=("PA05", "PA06"))
    b.yaz("PA-06 olsun", PA06)
    b.yaz("PA-05 olsun", talep(ozet="PA-05", katalog_kodu="PA-05", yapi_turu="prefabrik"))
    [liste] = b.yaz("/planlarim", None)
    satir = {r["title"]: r["description"] for r in liste["interactive"]["action"]["sections"][0]["rows"]}
    assert list(satir) == ["PA-05 r01", "PA-06 r01"] and satir["PA-05 r01"].startswith("onay bekliyor · 2+1 · ")
    assert satir["PA-06 r01"].startswith("onaylanmadı · 2+1 · 87 m²")
    x = b.bas(liste, "PA-06 r01")
    assert x and x[0]["body"] == ("*Adım 3 / 6 · Planı kontrol edin*\nPA-06 r01\n" + AD.PLAN_SONU +
                                  "\n\nÖteki planınız (PA-05 r01) \"Planlarım\" listesinde duruyor.")
    assert list(dugmeler(x[0])) == PLAN and durum(depo)["son_is_emri"]["talep"]["kaynak"] == "PA06"
    assert [s["filename"] for s in x if s["kind"] == "document"] == ["PA-06 r01.pdf"]


# ───────────────────────── kılavuz ─────────────────────────
def test_kilavuz_ilk_kez_yazan_bayiye_bir_kez(depo, wa, hizli_motor):
    """Lokman, 2 Ocak 2027 08:15:33 UTC: yeni gelen bayiye akış gösterilir. Düğme ilk mesajda, cevaptan önce ve bir kez gider."""
    b = Gorusme(depo, wa, KILAVUZ)
    x = b.yaz("Yeni ev planı istiyorum", talep("selam", ""))
    assert sorted(goru(x)) == [("Adım 1 / 6 · Talep formu", ["Talep formu"]), ("Portman Kullanım Kılavuzu", [W.KILAVUZ_DUGMESI])]
    assert [y["govde"].split("\n")[0] for y in wa.gonderilen if y["alici"] == NUMARA_A] == ["*Portman Kullanım Kılavuzu*", "*Adım 1 / 6 · Talep formu*"]
    assert all(W.KILAVUZ_DUGMESI not in d for _, d in goru(b.yaz("merhaba", talep("selam", ""))))
    assert sorted(goru(b.yaz("Nasıl çalışır?", None))) == sorted(goru(x))                 # isteyince yine gelir, ardından Talep formu


def test_kilavuz_adresi_yoksa_gitmez(depo, wa, hizli_motor):
    b = Gorusme(depo, wa)
    assert goru(b.yaz("merhaba", talep("selam", ""))) == [("Adım 1 / 6 · Talep formu", ["Talep formu"])]
    assert tek(depo, "SELECT count(*) AS n FROM giden WHERE satir::text LIKE %s", f"%{W.KILAVUZ_DUGMESI}%")["n"] == 0
