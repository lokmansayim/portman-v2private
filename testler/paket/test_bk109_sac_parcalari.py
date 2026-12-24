"""BK-109 (D-200) · Sac parçalarının kural satırları, rehberli evlerin hepsinde çizilmiş sahneden ölçülür (D-183 madde 4 ve 6).

Kural tablosu `kurallar/rehber/sac_parcalari.json`. Lokman, 3 Aralık 2026 07:24:28 UTC: "her bir malzemeyi düzelt tekrar tekrar
söylemeyeyim"; 2 Aralık 2026 21:22:10 UTC: "lütfen bir daha bozulmasın". Ölçüm `araclar/paket/rehber/kutular.js` ile sahnenin kendisinden
alınır: her parçanın her gövdesinin (mesh) üç kenarı. Beklenen sayı tablodan okunur; sahnenin sabitinden okunmaz.

Ev listesi `testler/paket/hakem/rehberli_evler.json` (13 ev). Fark satırı D-183 madde 5 biçimindedir: kural | ev | parça | beklenen | çıkan.
Node, Playwright ve three.js 0.160.0 (`THREE_DIR`) ister; yoksa sahne testleri atlanır, CI'da kurulur (`dogrulama.yml`).

Tablonun her satırı dört kümeden birindedir (`test_tablo_her_satirin_yeri_belli`):
- `OLCULEN`: bu dosya ölçer. Bu satırların ölçülmeyen sayıları `OLCULMEYEN_DEGER`'dedir, nedeniyle.
- `BASKA_HAKEM`: hakemi başka bir testtir (kubbe: M-21 hedef örneği; onaydan sonra D-02 ile yeniden dondurulur).
- `HAKEM_DEGIL`: durumu varsayım olan satır (D-183 madde 6).
- `OLCULMEYEN`: testi henüz yok; test yazılana kadar o satır hakem sayılmaz. Bugün boştur; yeni satır testiyle birlikte girer.
`makas_kulagi`'nın kol boyu ve sacı, `kubbe_kose_diregi`'nin lama ölçüleri ve `kubbe_kose_kapamasi`'nın binişi varsayımdır: test yalnız
çizimin tabloyu okuduğunu denetler.

4 Aralık 2026 (Lokman, 05:09:45 UTC: "geriye kalan tümünü mühendis çizimine uy"): köşe direği, aşık, baş makas Z'si, alın sacı, C kapama,
saçak sacı ve kubbe saçak sacı satırları ile omegaların ayağı, dudağı ve U'su sac malzeme dosyasındaki kesitle ölçülür.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hakem_sacak_dere as H  # noqa: E402
from araclar.paket.rehber import iz, sayfa  # noqa: E402

TABLO_YOLU = KOK / "kurallar" / "rehber" / "sac_parcalari.json"
TABLO = json.loads(TABLO_YOLU.read_text(encoding="utf-8"))
P = TABLO["parcalar"]
JS = KOK / "araclar" / "paket" / "rehber" / "kutular.js"
EVLER = H.evler()
EV_ADI = [e.get("kod") or e["ad"] for e in EVLER]

EPS = 0.011           # cm: ölçüm 0,001 cm'ye yuvarlaktır; eğik gövdede (saçak dudağı) 0,01 cm'ye kadar sapar
OMEGA_SAC = 0.1       # cm: duvar üstü omegalarının, alt çerçeve ezmesinin ve çektirme U'sunun çizim sacı (kartlarda "sac 1 mm")
H_KANAT_CIFT = 0.2    # cm: H kanadının çift kat yanı (sac uçta 180° döner)
MAKAS_SIRT = 8.0      # cm: makasın duvar boyunca kalınlığı (üretim çiziminde C kesit, sırt 80 mm; `makas_kulagi.okuma`)
YARIM_HADVE = 10.0    # cm: trapez sacın hadve aralığının yarısı (27/200: hadveler 20 cm arayla)
ALIN_PAYI = 0.2       # cm: çapraz cumba yolunda çatı yüzü alın çizgisinden bu kadar taşar; çıkan parçanın hadvesi alın çizgisine göre konur
BORU_DUVAR_PAYI = 8.0  # cm: duvardan inen borunun ekseni duvar yüzünden en çok bu kadar açıkta (çizimde 4 cm)
ALT_KANAT = 2.7       # cm: alt çerçevenin kanadı (kartta "kanat 27 mm"); kapı kasası alt çerçevenin çevresinde kesilir
ALIN_SACAK_FARKI = 1.0  # cm: alın sacının saçak altı tırnaktan alına ölçülür; tırnak Z'ye oturur, Z duvarın 1,2 cm dışındadır, alın 0,2 cm dışarıdadır (`alin_saci.okuma`: 290 mm)
BET_PAY = 0.2         # cm: baş makas betopanının üst kenarı makasın üst başlığının dış çizgisinin bu kadar altındadır (`sahne.js` › Kalkanlar: G.h(s) − 0.2)
ACILI_SAC = 0.03      # cm: uçları açılı kesilen şeritte (kubbenin altındaki alt çerçeve) köşe noktalarından ölçülen sac kalınlığı bu kadar sapar (0,16 yerine 0,18)
EGIK_SAC = 0.02       # cm: çatı eğiminde duran şeritte köşe noktalarından ölçülen sac kalınlığı bu kadar sapar (0,1 yerine 0,111)

OLCULEN = {"h_direk", "makas_kulagi", "duvar_omegasi_100", "omega_uclari", "cektirme_usu", "alt_cerceve", "pencere_kasasi", "kaplama_sacak",
           "kaplama_dizilimi", "kose_inisi", "ters_mahya", "metal_tahta", "trapez_mahya", "kubbe_kose_diregi", "kubbe_kose_kapamasi", "kapi_kasasi",
           "kose_diregi", "asik", "bas_makas_zsi", "alin_saci", "c_kapama", "sacak_saci", "kubbeli_kapama", "uclu_h", "tavan_omegasi_sacakta", "kubbe_alt_cercevesi", "betopan_cumba_makasi", "ic_kapi_kanadi"}
OLCULMEYEN_DEGER = {   # ölçülen satırların ölçülmeyen sayıları
    "h_direk": {"govde_100_mm": "sac malzeme dosyasının ölçüsü; rehber gövdeyi duvar kalınlığınca çizer", "govde_60_mm": "aynı",
                "kanat_mm": "sac malzeme dosyasının ölçüsü; rehber `yanak_cm` çizer (satırın notu)"},
    "metal_tahta": {"icte_cm": "oturumun okuması, Lokman'ın sözü değil (satırın `okuma`sı)", "trapez_tasma_cm": "sacın vadi kenarı çok gövdelidir; ölçüsü yazılmadı"},
    "trapez_mahya": {"pres_kivrimi_adet": "pres kıvrımı gövdeleri sayıyla bire bir değil; ölçüsü yazılmadı", "pres_kivrimi_cikinti_cm": "aynı"},
    "kubbe_kose_diregi": {"u_sac_cm": "U'nun sacı kapamanın altında kalır; kanat ve ezme `cektirme_usu`'ndan ölçülür"},
    "kubbe_kose_kapamasi": {"sac_cm": "rehber kapamayı H kanadının kalınlığında çizer; satırdaki sayı okunmaz"},
    "kapi_kasasi": {"donus_mm": "sac malzeme dosyasının ölçüsü; rehber panoyu anma kalınlığında çizer, dönüş kasanın eninden çıkar (satırın `okuma`sı, madde 5)",
                    "pano_boslugu_100_mm": "aynı", "pano_boslugu_60_mm": "aynı"},
    "asik": {"ust_mm": "sac malzeme dosyasının yazılı ölçüsü; çizilen dış çizgi `kesit_mm`'dir (üst düzlük 32 mm, pahlı omuzlarla 37,4 mm)",
             "sac_mm": "sacın gerçek kalınlığı; rehber sacı 1 mm çizer (satırın notu)",
             "oluk_eksenden_mm": "oluk tek gövdeli profilin iç ayrıntısıdır, kutudan ölçülmez; `test_tablo_asik_kesiti_olculeriyle_tutar` çizilen kesitte sınar",
             "oluk_genislik_mm": "aynı", "oluk_derinlik_mm": "aynı"},
    "bas_makas_zsi": {"sac_mm": "sacın gerçek kalınlığı; rehber sacı 1 mm çizer (satırın notu)"},
    "alin_saci": {"ust_tirnak_derece": "tırnak gövdesinin kendi ekseni kalkandan kalkana değişir; açı kutudan okunmaz (boyu ölçülür)",
                  "sac_mm": "sacın gerçek kalınlığı; rehber sacı 1 mm çizer"},
    "c_kapama": {"sac_mm": "sacın gerçek kalınlığı; rehber sacı 1 mm çizer"},
    "sacak_saci": {"sac_mm": "sacın gerçek kalınlığı; rehber sacı 1 mm, kıvrımı ve ezmeyi 0,5 mm çizer (satırın notu)"},
    "kubbeli_kapama": {"sac_mm": "sacın gerçek kalınlığı; rehber sacı 1 mm çizer (kartın \"Sac\" satırı bu sayıyı yazar)"},
    "kose_inisi": {"yakin_cm": "eşik oturumun okuması; test köşe direği ile eşik arasının boş olduğunu sınar, eşiğin kendisini sınamaz (13 evde uçtan 30 ile 33 cm arasında iniş yok)"},
}
M21 = "testler/paket/test_m21_tk11_kubbe.py"
BASKA_HAKEM = {"kubbe_damlaligi": M21, "kubbe_kaplamasi": M21, "kubbe_penceresi": M21, "kirma_mahyasi": "testler/paket/test_rehber_tk11_birlesim.py",
               "dere_kosesi": "testler/paket/test_bk114_ic_kose_dere.py",   # BK-114, D-208: köşede 45° kesim, hakem K3
               "vadi_ucu": "testler/paket/test_bk117_vadi_ucu.py",          # BK-117, D-212: vadi ucunda dere + 10 cm, hakem K2
               "damlalik_vadide": "testler/paket/test_bk118_damlalik_renk.py",   # BK-118, D-213: damlalık vadi yanında basamaksız
               "tavan_omegasi_duvar_omegasinda": "testler/paket/test_bk118_damlalik_renk.py",   # BK-118, D-213
               "ic_kiris": "testler/paket/test_bk118_damlalik_renk.py",                         # BK-118, D-213
               "osb_dizilimi": "testler/paket/test_bk118_damlalik_renk.py",                     # BK-118, D-213: OSB levha levha, nem bariyeri serilir
               "ek_inis": "testler/paket/test_bk164_ek_inis.py",            # BK-164, D-274: listedeki 5. ve 6. dere inişi
               "kubbe_bitum": M21}                                                              # BK-118, D-213: kubbede bitüm izolasyon (M-21 hedefi)
HAKEM_DEGIL = {"kaplama_vadi", "celik_kapi"}   # celik_kapi: görünüş onaylı, ölçüler varsayım (BK-118, D-213)
OLCULMEYEN: set[str] = set()

AD_SUZGECI = r"^H |^3'lü H|^Özel H|duvar omegası \(iç duvar üstü\)$|^100’lük duvar omegası$|^100’lük saçak omegası$|^Baş makas omegası$|alt çerçeve$|^Baş makas betopanı|^Cumba makası$|^Makas \(baş\)$|^Çektirme U'su|^PVC pencere 120/|^Metal dere$|^Galvaniz eksiz oluk \(dere\)$|^Trapez sac|^Metal tahta$|^Ters mahya|^İniş borusu|karkaslı \+ kasalı pano$|^Amerikan kapı|köşe direği \d+ × \d+$|^Özel köşe direği · A |^Aşık \(omega\)|^Baş makas Z'si$|^Alın sacı$|^C kapama$|^Saçak sacı$|^60'lık tavan omegası|^60'lık duvar omegası \(ters tavan\)$"
H_ADI = re.compile(r"^H |^3'lü H|^Özel H")
TAVAN_OMEGASI_ADI = re.compile(r"^60'lık tavan omegası|^60'lık duvar omegası \(ters tavan\)$")   # ikincisi 62 m² evin paftasındaki ad
DERE_ADI = ("Metal dere", "Galvaniz eksiz oluk (dere)")   # ikincisi 62 m² evin paftasındaki ad
KASALI_PANO = re.compile(r"karkaslı \+ kasalı pano$")
KOSE_ADI = re.compile(r"köşe direği \d+ × \d+$|^Özel köşe direği · A ")   # "10'luk köşe direği 100 × 100", "6'lık köşe direği 60 × 60"; 62 m² evin veranda köşesi


# ---------------------------------------------------------------------------------------------------------------- tablo (sahnesiz)
def test_tablo_her_satirin_yeri_belli():
    """Tabloya giren her satır dört kümeden tam birindedir; sessiz kalan satır ve sayı yok."""
    kumeler = [OLCULEN, set(BASKA_HAKEM), HAKEM_DEGIL, OLCULMEYEN]
    assert sum(len(k) for k in kumeler) == len(set().union(*kumeler)), "bir satır iki kümede"
    assert set(P) == set().union(*kumeler), sorted(set(P) ^ set().union(*kumeler))
    assert TABLO["test"] == str(Path(__file__).resolve().relative_to(KOK))
    assert all((KOK / yol).exists() for yol in BASKA_HAKEM.values())
    assert all(str(P[ad].get("durum", "")).startswith("varsayim") for ad in HAKEM_DEGIL)
    for ad, sayilar in OLCULMEYEN_DEGER.items():
        assert ad in OLCULEN and set(sayilar) <= set(P[ad]["deger"]), ad


def _sayi(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def test_tablo_lokman_satirinda_soz_ve_saat():
    """D-183 madde 6: Lokman'a dayanan satırda sözü ve saati yazar; değerler sayıdır."""
    for ad, p in P.items():
        if str(p.get("durum", "")).startswith("lokman"):
            k = p.get("kaynak") or ""
            assert "Lokman" in k and re.search(r"\d{2}:\d{2}:\d{2}", k) and '"' in k, f"{ad}: kaynakta Lokman'ın sözü ve saati yok"
        for a, v in (p.get("deger") or {}).items():
            if a.endswith("kesit_mm"):   # kesit çizgisi: [x, y] noktaları (mm; x eksenden ölçülür, eksi olur). Öteki her değer artı sayıdır.
                assert isinstance(v, list) and len(v) >= 3 and all(isinstance(n, list) and len(n) == 2 and all(_sayi(c) for c in n) for n in v), f"{ad}.{a}: {v!r}"
                continue
            assert _sayi(v) and v > 0, f"{ad}.{a}: {v!r}"
        for yol in re.findall(r"(?:araclar|kurallar|testler)/[\w/]+\.(?:js|py|json)", p.get("kod") or ""):
            assert (KOK / yol).exists(), f"{ad}.kod: {yol} yok"


def test_sayfa_tabloyu_aynen_verir():
    """Sahne sayıyı `D.sac`'tan okur; `D.sac` tablonun `deger`'idir (eve özel anahtar yok)."""
    sac = sayfa.sac_tablosu()["sac"]
    assert set(sac) == {ad for ad, p in P.items() if "deger" in p}
    for ad, s in sac.items():
        assert {a: v for a, v in s.items() if a != "kural"} == P[ad]["deger"], ad


def test_tablo_asik_kesiti_olculeriyle_tutar():
    """`asik`: çizilen dış çizgi (`kesit_mm`) satırın ölçüleriyle tutar: taban, yükseklik, iki yanda ayak; kesit eksene göre simetriktir."""
    a = P["asik"]["deger"]
    k = a["kesit_mm"]
    assert max(x for x, _y in k) - min(x for x, _y in k) == a["taban_mm"] and max(y for _x, y in k) == a["yukseklik_mm"] and min(y for _x, y in k) == 0
    assert k[0][1] == k[1][1] == 0 and k[1][0] - k[0][0] == a["ayak_mm"] and k[-1][1] == k[-2][1] == 0 and k[-1][0] - k[-2][0] == a["ayak_mm"]
    assert [[-x, y] for x, y in reversed(k)] == k, "kesit eksene göre simetrik değil"
    # üst yüzdeki 2 oluk (Lokman, 4.12.2026 12:15:00 UTC: "çizimde mühendisler nasıl çizmiş ise öyle yap"): dibi eksenden `oluk_eksenden_mm`'de,
    # `oluk_derinlik_mm` derin; ağzı `oluk_genislik_mm` geniş; üst yüzün gerisi düzdür
    e, w, d = a["oluk_eksenden_mm"], a["oluk_genislik_mm"], a["oluk_derinlik_mm"]
    ust = [p for p in k if p[1] > a["yukseklik_mm"] - d - 1e-9 and abs(p[0]) <= e + w / 2]
    assert [-e, a["yukseklik_mm"] - d] in ust and [e, a["yukseklik_mm"] - d] in ust, ust
    assert all([x, a["yukseklik_mm"]] in ust for x in (-e - w / 2, -e + w / 2, e - w / 2, e + w / 2)), ust
    assert all(y == a["yukseklik_mm"] or abs(abs(x) - e) < w / 2 for x, y in ust), ust


def test_sacak_omegasi_dudagi_tablodan():
    """`omega_uclari`: saçak omegasının dudağı tablonun ölçüsündedir. `sahne.js` dudağı tek satırda çizer (`lc(uD + SAC / 2, H - 3, …`; iki
    hakem bu satırı okur, biçimi değişmez). Kubbe saçak omegası aynı dudağı `ek.py › OMEGA_DUDAK`'tan çizer. Dudağın boyu ucundan çıkar."""
    from araclar.paket.rehber import ek
    uc = P["omega_uclari"]["deger"]
    m = re.search(r"lc\(uD \+ SAC / 2, H - 3, uD \+ ([\d.]+), H - ([\d.]+),", (KOK / "araclar" / "paket" / "rehber" / "sahne.js").read_text(encoding="utf-8"))
    assert m, "sahne.js'te saçak omegası dudağının satırı bulunamadı"
    disa, yukari = (float(m.group(1)) - OMEGA_SAC / 2) * 10, (3 - float(m.group(2))) * 10
    assert abs(disa - uc["sacak_dudagi_disa_mm"]) <= 0.01 and abs(yukari - uc["sacak_dudagi_yukari_mm"]) <= 0.01, (disa, yukari)
    assert abs(math.hypot(uc["sacak_dudagi_disa_mm"], uc["sacak_dudagi_yukari_mm"]) - uc["sacak_dudagi_mm"]) <= 0.05
    (u0, h0), (u1, h1) = ek.OMEGA_DUDAK
    assert abs((u1 - u0) * 10 - uc["sacak_dudagi_disa_mm"]) <= 0.01 and abs((h1 - h0) * 10 - uc["sacak_dudagi_yukari_mm"]) <= 0.01, ek.OMEGA_DUDAK


def _prizmalar(mesh: dict) -> list[dict]:
    """`ek.py › _prizma` gövdeleri: taban dörtgeni (plan) ve yükseklik aralığı."""
    v, out = mesh["v"], []
    for k in range(0, len(v), 24):
        q = [(v[k + 3 * j], v[k + 3 * j + 1]) for j in range(4)]
        kenar = sorted(((q[(j + 1) % 4][0] - q[j][0]) ** 2 + (q[(j + 1) % 4][1] - q[j][1]) ** 2) ** 0.5 for j in range(4))
        out.append({"q": q, "z0": v[k + 2], "z1": v[k + 14], "kisa": kenar[0], "uzun": kenar[-1]})
    return out


def _icinde(q: list, p: tuple) -> bool:
    """Nokta dışbükey dörtgenin içinde mi (kenarlar dahil değil)."""
    s = [(q[(j + 1) % 4][0] - q[j][0]) * (p[1] - q[j][1]) - (q[(j + 1) % 4][1] - q[j][1]) * (p[0] - q[j][0]) for j in range(4)]
    return all(x > 1e-6 for x in s) or all(x < -1e-6 for x in s)


def _aci_kosesi(t: float = 10.0, aci: float = 45.0) -> list[tuple[float, float]]:
    """Deneme tabanı: `t` kalınlığında iki pano ucu S köşesinde `aci` dereceyle buluşur; yüz hizaları C'de kesişir (S, A, C, B)."""
    import math
    a = math.radians(aci)
    A, B = (t, 0.0), (t * math.cos(a), t * math.sin(a))
    r = t / math.cos(a / 2)
    return [(0.0, 0.0), A, (r * math.cos(a / 2), r * math.sin(a / 2)), B]


def test_kubbe_kose_diregi_iki_u_ve_lama():
    """`kubbe_kose_diregi` (Lokman, 3.12.2026 08:40:20 UTC: "açılı köyenin içi boş … 2 tane çektirme U'sunu … arkaya küçük 2 lama koyarak
    birbirine kaynatıyoruz"): gövde iki çektirme U'sudur (kanat ve ezme `cektirme_usu`'ndan), ortası boştur, lamalar iki U'yu bağlar."""
    from araclar.paket.rehber import ek
    kd, cu = P["kubbe_kose_diregi"]["deger"], P["cektirme_usu"]["deger"]
    olcu = {**kd, "u_kanat_cm": cu["kanat_mm"] / 10, "u_ezme_cm": cu["ezme_mm"] / 10}
    q, M, boy = _aci_kosesi(), {"v": [], "f": []}, 250.0
    ek.kose_diregi_govdesi(M, q, olcu, 0.0, boy)
    pr = _prizmalar(M)
    tam = [x for x in pr if x["z0"] == 0 and x["z1"] == boy]
    lama = [x for x in pr if x not in tam]
    orta = (sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4)
    assert not any(_icinde(x["q"], orta) for x in tam), "köşe direğinin ortası dolu"
    assert len(lama) == kd["lama_adet"] and all(_yakin(x["z1"] - x["z0"], kd["lama_en_cm"]) and abs(x["kisa"] - kd["lama_sac_cm"]) <= 0.02 for x in lama), lama
    assert sorted(x["z0"] for x in lama) == sorted([kd["lama_uctan_cm"], boy - kd["lama_uctan_cm"] - kd["lama_en_cm"]][:kd["lama_adet"]])
    ab = ((q[1][0] - q[3][0]) ** 2 + (q[1][1] - q[3][1]) ** 2) ** 0.5
    assert all(abs(x["uzun"] - ab) <= 0.25 for x in lama), "lama iki U'nun açık yandaki köşelerini birleştirmiyor"
    ezme = [x for x in tam if abs(x["uzun"] - olcu["u_ezme_cm"]) <= 0.02 and abs(x["kisa"] - kd["u_sac_cm"]) <= 0.02]
    kanat = [x for x in tam if abs(x["kisa"] - kd["u_sac_cm"]) <= 0.02 and olcu["u_kanat_cm"] - 0.02 <= x["uzun"] <= olcu["u_kanat_cm"] + 2 * kd["u_sac_cm"] + 0.02]
    assert len(ezme) == 4 and len(kanat) == 4 and len(tam) == 10, (len(ezme), len(kanat), len(tam))


def test_kubbe_kose_kapamasi_binisi():
    """`kubbe_kose_kapamasi` (Lokman, 3.12.2026 07:12:45 UTC: "açılı köye direğini içten ve dıştan kapatıyor"): iki kapama; her biri iki
    panonun yüzüne `binis_cm` biner; biri iç, biri dış kapamadır."""
    from araclar.paket.rehber import ek
    kk, q = P["kubbe_kose_kapamasi"]["deger"], _aci_kosesi()
    kap = ek.kose_kapamalari(q, (-100.0, -100.0), kk["binis_cm"], ek.H_KANAT)
    uz = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5   # noqa: E731
    assert len(kap) == 2 and sorted(k[2] for k in kap) == [False, True]
    for hat, _uzak, _ic in kap:
        assert _yakin(uz(hat[0], hat[1]), kk["binis_cm"]) and _yakin(uz(hat[-1], hat[-2]), kk["binis_cm"]), hat


def test_kubbe_kose_diregi_63_m2():
    """63 m² evin (kubbeli tek ev) rehber verisinde dört özel açılı köşe direği: içi boş; `lama_adet` lama, sacı `lama_sac_cm`, uçtan
    `lama_uctan_cm`; iki kapamanın dört ucu panoya `binis_cm` biner (şeridin köşe kesiminde kenar en çok 0,1 cm kısa). Öteki ölçüler M-21 hedefinde."""
    from araclar.paket.rehber import ek
    i = next(k for k, e in enumerate(EVLER) if e.get("kod") == "TK-11")
    kd, kk = P["kubbe_kose_diregi"]["deger"], P["kubbe_kose_kapamasi"]["deger"]
    direkler = [e for e in _veri(i)["ek"] if e["ad"] == "Özel açılı köşe direği + kapaması"]
    assert len(direkler) == 4
    for sira, e in enumerate(direkler, 1):
        pr, yer = _prizmalar(e["mesh"]), f"{sira}. köşe direği"
        boy = max(x["z1"] for x in pr) - min(x["z0"] for x in pr)
        tam = [x for x in pr if _yakin(x["z1"] - x["z0"], boy)]
        ks = [k for x in tam for k in x["q"]]
        orta = (sum(k[0] for k in ks) / len(ks), sum(k[1] for k in ks) / len(ks))   # sacların köşelerinin ortası: direğin içi
        assert not any(_icinde(x["q"], orta) for x in tam), f"{yer}: ortası dolu"
        lama, z0, z1 = [x for x in pr if _yakin(x["z1"] - x["z0"], kd["lama_en_cm"])], min(x["z0"] for x in pr), max(x["z1"] for x in pr)
        assert len(lama) == kd["lama_adet"], f"{yer}: lama sayısı {len(lama)}"
        assert all(abs(x["kisa"] - kd["lama_sac_cm"]) <= 0.02 for x in lama), f"{yer}: lama sacı {[x['kisa'] for x in lama]}"
        assert sorted(round(x["z0"] - z0, 2) for x in lama) == sorted([kd["lama_uctan_cm"], round(z1 - z0 - kd["lama_uctan_cm"] - kd["lama_en_cm"], 2)][:kd["lama_adet"]]), f"{yer}: lamanın yeri"
        binis = [x["uzun"] for x in tam if abs(x["kisa"] - ek.H_KANAT) <= 0.02 and kk["binis_cm"] - 0.1 <= x["uzun"] <= kk["binis_cm"] + 0.02]
        assert len(binis) == 4, f"{yer}: kapamanın panoya binen ucu {_f(kk['binis_cm'])} cm, 4 uç; çıkan {sorted(round(x['uzun'], 2) for x in tam if abs(x['kisa'] - ek.H_KANAT) <= 0.02)}"


def test_kubbe_sacak_omegasi_ezmesi_63_m2():
    """`omega_uclari`: 63 m² evin kubbe saçak omegasında (3 parça) evin saçak omegasının iki ezmesi vardır. Ayağın ucunda üstte
    `duvar_omegasi_100.ezme_mm`; dudağın ucunda, dudağın duvara bakan yüzünde `sacak_dudagi_ezme_mm`. Parça tek ağdır; ölçüm rehber verisinden."""
    i = next(k for k, e in enumerate(EVLER) if e.get("kod") == "TK-11")
    ayak_ez, dudak_ez, tol = P["duvar_omegasi_100"]["deger"]["ezme_mm"] / 10, P["omega_uclari"]["deger"]["sacak_dudagi_ezme_mm"] / 10, 0.02
    omegalar = [e for e in _veri(i)["ek"] if e["ad"] == "Saçak omegası · kubbe"]
    assert len(omegalar) == 3
    es = lambda a, b: all(abs(x - y) <= tol for x, y in zip(a, b))   # noqa: E731
    for sira, e in enumerate(omegalar, 1):
        v, yer = e["mesh"]["v"], f"{sira}. kubbe saçak omegası"
        govde = [[tuple(v[k + 3 * j:k + 3 * j + 3]) for j in range(8)] for k in range(0, len(v), 24)]
        w = max(((b[0] - a[0], b[1] - a[1]) for g in govde for a, b in zip(g[:4], g[4:])), key=lambda d: d[0] ** 2 + d[1] ** 2)   # parçanın boyu (plan)
        w = (w[0] / (w[0] ** 2 + w[1] ** 2) ** 0.5, w[1] / (w[0] ** 2 + w[1] ** 2) ** 0.5)
        dik = lambda n: w[0] * n[1] - w[1] * n[0]   # noqa: E731  boya dik plan koordinatı
        pr, serit = [], []
        for g in govde:
            if max(n[2] for n in g[:4]) - min(n[2] for n in g[:4]) <= 1e-6:   # `_prizma`: taban düz
                d = [dik(n) for n in g[:4]]
                pr.append({"n": g, "z0": g[0][2], "z1": g[4][2], "en": max(d) - min(d), "kalin": g[4][2] - g[0][2]})
            else:                                                                # `_govde`: kesit (boya dik, yükseklik), iki uçta aynı
                q = [(dik(n), n[2]) for n in g[:4]]
                kenar = sorted(((q[(j + 1) % 4][0] - q[j][0]) ** 2 + (q[(j + 1) % 4][1] - q[j][1]) ** 2) ** 0.5 for j in range(4))
                serit.append({"n": g, "q": q, "kisa": kenar[0], "uzun": kenar[-1]})
        ust = max(pr, key=lambda x: x["en"])                                    # üst: en geniş gövde, duvarın üstünde
        duvar = sum(dik(n) for n in ust["n"]) / 8
        # ayağın ucunda ezme: sac kalınlığında, ayağın üstünde, ayağın ucuyla aynı hizada
        ez = [x for x in pr if abs(x["kalin"] - OMEGA_SAC) <= tol and abs(x["en"] - ayak_ez) <= tol]
        assert len(ez) == 1, f"{yer}: ayak ucunda {_f(ayak_ez)} cm ezme 1 tane; çıkan {len(ez)} (enler {sorted(round(x['en'], 2) for x in pr)})"
        ayak = [x for x in pr if x is not ez[0] and abs(x["kalin"] - OMEGA_SAC) <= tol and abs(x["z1"] - ez[0]["z0"]) <= EPS]
        assert len(ayak) == 1 and ayak[0]["en"] > ez[0]["en"] + 1, f"{yer}: ezme ayağın üstünde değil"
        ortak = [n for n in ez[0]["n"][:4] if any(abs(n[0] - m[0]) <= tol and abs(n[1] - m[1]) <= tol for m in ayak[0]["n"][:4])]
        assert len(ortak) == 2, f"{yer}: ezmenin iki köşesi ayağın ucunda olmalı; çıkan {len(ortak)}"
        uzak = max(abs(dik(n) - duvar) for n in ayak[0]["n"][:4])
        assert all(abs(abs(dik(n) - duvar) - uzak) <= tol for n in ortak), f"{yer}: ezme ayağın ucunda değil (ayağın dibinde)"
        # dudağın ucunda ezme: sac kalınlığında, dudağın tepe köşesine bitişik, dudağın duvara bakan yüzünde
        assert len(serit) == 2, f"{yer}: eğik gövde 2 tane (dudak ve ezmesi); çıkan {len(serit)}"
        dudak, dez = sorted(serit, key=lambda x: -x["uzun"])
        assert abs(dez["kisa"] - OMEGA_SAC) <= tol and abs(dez["uzun"] - dudak_ez) <= tol, f"{yer}: dudak ucunda ezme {_f(dudak_ez)} cm; çıkan {dez['kisa']:.2f} × {dez['uzun']:.2f}"
        tepe = max(dudak["n"][:4], key=lambda n: n[2])
        bitisik = [n for n in dez["n"][:4] if es(n, tepe)]
        assert len(bitisik) == 1, f"{yer}: ezme dudağın ucuna bitişik değil"
        orta = sum(dik(n) for n in dez["n"]) / 8
        assert abs(orta - duvar) < abs(dik(tepe) - duvar) - 0.05, f"{yer}: ezme dudağın duvara bakan yüzünde değil"
        assert min(n[2] for n in dez["n"]) >= min(n[2] for n in dudak["n"]) + 1, f"{yer}: ezme dudağın ucunda değil"
        kesit = next(t for b, t in e["satir"] if b == "Kesit")
        assert f"ayağın ucunda {ayak_ez * 10:g} mm ezme" in kesit and f"dudağın ucunda {dudak_ez * 10:g} mm ezme" in kesit, kesit


def _dik_uzaklik(p, a, b) -> float:
    """`p` noktasının `a`–`b` doğrusuna uzaklığı (3B)."""
    ab, ap = [b[k] - a[k] for k in range(3)], [p[k] - a[k] for k in range(3)]
    c = (ab[1] * ap[2] - ab[2] * ap[1], ab[2] * ap[0] - ab[0] * ap[2], ab[0] * ap[1] - ab[1] * ap[0])
    return math.hypot(*c) / math.hypot(*ab)


def test_kubbeli_kapama_63_m2():
    """`kubbeli_kapama` (Lokman, 4.12.2026 UTC: 22:00:15 "kubbeli kapama doğru zaman içinde üretim bu parçayı saçak sacına çevirmiş sen yine
    orjinal halini rehbere sok sadece 150 olan kısmı 170 yapacaksın"; 22:03:07 "bu kıvrımın olduğu yere OSB biniyor"; 22:04:10 "kubbeli
    kapama önce her zamanki gibi aşığın üstüne geliyor onun üstünede OSB geliyor sonra ziftli membran sonra yaprak desen shingle"; eskize
    5.12.2026 08:24:01 UTC "onaylıyorum"). 63 m² evin kubbeli kapaması (3 parça) altı şerittir: tırnak `tirnak_mm` aşağı, saçak altı
    (kubbenin saçağı: 17 cm), alın (`alin_mm`, en çok `alin_payi_mm` ayrılır), saçaktaki aşığın üstünde üst şerit `ust_mm`, kıvrım
    `kivrim_mm` (yüzeyden `kivrim_derece` aşağı), uç `uc_mm` (yüzeye geri çıkar). Kapama aşık adımındadır, aşıklardan sonra, OSB'den önce.
    OSB üst şeridin üstüne oturur. Kubbe saçak sacı çizilmez. Parça tek ağdır; ölçüm rehber verisinden (`ek.py`'nin gövde sırası).
    5 Aralık 2026'ya kadar bu test kubbe saçak sacını ölçüyordu (`test_kubbe_sacak_saci_63_m2`; `docs/is_emirleri/BK-109.md`)."""
    i = next(k for k, e in enumerate(EVLER) if e.get("kod") == "TK-11")
    D = _veri(i)
    ks, tol, sacak = P["kubbeli_kapama"]["deger"], 0.02, 17.0   # saçak: Lokman, 28.11.2026 14:09:43 UTC: "… ana makaslarda saçak 30 kubbede 17 cm"
    ek = D["ek"]
    assert not [e["ad"] for e in ek if e["ad"].startswith("Kubbe saçak sacı")], "kubbe saçak sacı çizilmez; yerine kubbeli kapama"
    yer_ = lambda ad: [k for k, e in enumerate(ek) if e["ad"] == ad]   # noqa: E731
    asik, kap, osb = yer_("Aşık (omega) · kubbe"), yer_("Kubbeli kapama"), yer_("OSB 11 mm · kubbe")
    assert len(kap) == 3 and len(osb) == 3 and asik
    assert {ek[k]["adim"] for k in kap} == {D["S"]["asik"]} and max(asik) < min(kap) and max(kap) < min(osb), "sıra: aşık, kubbeli kapama, OSB"
    govdeler = lambda e: [[tuple(e["mesh"]["v"][k + 3 * j:k + 3 * j + 3]) for j in range(8)] for k in range(0, len(e["mesh"]["v"]), 24)]   # noqa: E731
    yuk = lambda g: max(n[2] for n in g) - min(n[2] for n in g)   # noqa: E731

    def duzlem(a, b, c):
        """`a`, `b`, `c`'den geçen düzleme işaretli uzaklık (yukarı artı)."""
        u, w = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        boy = math.hypot(*n) * (1 if n[2] > 0 else -1)
        return lambda p: sum(n[k] * (p[k] - a[k]) for k in range(3)) / boy

    ust_en, ust_kot, ust_bosluk = [], [], []
    for sira, k in enumerate(kap, 1):
        e, yer = ek[k], f"{sira}. kubbeli kapama"
        govde = govdeler(e)
        assert len(govde) == 6, f"{yer}: 6 şerit (tırnak, saçak altı, alın, üst, kıvrım, uç); çıkan {len(govde)}"
        tirnak, alt, alin, ust, kivrim, uc = govde
        v, f = e["mesh"]["v"], e["mesh"]["f"]                                    # sahne tek yüzlü malzeme kullanır: her şeridin yüzleri dışa bakar (işaretli hacim artı)
        nk = [v[j:j + 3] for j in range(0, len(v), 3)]
        hacim = [sum(a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
                     for a, b, c in ((nk[f[j]], nk[f[j + 1]], nk[f[j + 2]]) for j in range(36 * g, 36 * g + 36, 3))) / 6 for g in range(6)]
        assert len(f) == 6 * 36 and all(h > 0 for h in hacim), f"{yer}: bir şeridin yüzleri içe bakıyor (hacimler {[round(h, 2) for h in hacim]})"
        assert abs(yuk(tirnak) - ks["tirnak_mm"] / 10) <= tol, f"{yer}: tırnak {_f(ks['tirnak_mm'] / 10)} cm; çıkan {yuk(tirnak):.2f}"
        assert abs(yuk(alt) - OMEGA_SAC) <= tol and abs(max(n[2] for n in alt) - max(n[2] for n in tirnak)) <= tol, f"{yer}: saçak altı tırnağın üst ucunda değil"
        en_alt = _dik_uzaklik(alt[3], alt[0], alt[1])
        assert abs(en_alt - sacak) <= tol, f"{yer}: saçak altı {_f(sacak)} cm; çıkan {en_alt:.2f}"
        assert abs(min(n[2] for n in alin) - min(n[2] for n in alt)) <= tol, f"{yer}: alın saçak altının ucundan başlamıyor"
        assert abs(yuk(alin) - ks["alin_mm"] / 10) <= ks["alin_payi_mm"] / 10 + tol, f"{yer}: alın {_f(ks['alin_mm'] / 10)} ± {_f(ks['alin_payi_mm'] / 10)} cm; çıkan {yuk(alin):.2f}"
        assert f"bu yüzde {yuk(alin):.1f} cm".replace(".", ",") in next(t for b_, t in e["satir"] if b_ == "Alın"), f"{yer}: kartın alın yazısı ölçüyle tutmuyor"
        assert abs(max(n[2] for n in alin) - max(ust[4][2], ust[5][2])) <= tol, f"{yer}: üst şerit alnın üst ucundan başlamıyor"
        en_u = _dik_uzaklik(ust[7], ust[4], ust[5])                              # şeridin eni: saçak kenarına dik, eğim boyunca
        # BK-117 (D-212; Lokman, 6 Aralık 2026 05:43:32 UTC "kubbe saçak sacları kimisi geride kimisi ileride kesimde 45 derecelik açıyla
        # yapılmamış gibi"; 06:48:23 UTC "kubbe saçak sacları doğru"): üst şerit bütün yüzlerde aynı kotta biter, köşede gönyeli buluşur.
        # En kısa yüzde `ust_mm`; uzun yüzde eğim az olduğu için şerit o kota daha uzun boyla varır.
        assert en_u >= ks["ust_mm"] / 10 - tol, f"{yer}: üst şerit en az {_f(ks['ust_mm'] / 10)} cm; çıkan {en_u:.2f}"
        ust_en.append(en_u)
        ust_kot.append((max(ust[6][2], ust[7][2]), min(ust[4][2], ust[5][2])))
        ustu, alti = duzlem(ust[4], ust[5], ust[7]), duzlem(ust[0], ust[1], ust[3])   # üst şeridin üst ve alt yüzünün düzlemi
        # saçaktaki aşık (aynı yüzün 1. sırası): en dik yüzde şerit aşığa değer; öteki yüzlerde şerit aynı kotta kaldığı için aşığın
        # en çok 0,6 cm üstündedir (BK-117, D-212: üst şerit bütün yüzlerde aynı kot)
        sacaktaki = [a for a in asik if dict(ek[a]["satir"])["Bu parça"] == dict(e["satir"])["Bu parça"] + ", 1. sıra"]
        assert len(sacaktaki) == 1, f"{yer}: yüzün saçaktaki aşığı bulunamadı"
        bosluk = -max(alti(n) for g in govdeler(ek[sacaktaki[0]]) for n in g)
        assert -tol <= bosluk <= 0.6, f"{yer}: üst şerit aşığın üstünde değil; aradaki boşluk {bosluk:.2f} cm"
        ust_bosluk.append(bosluk)
        vo = ek[osb[sira - 1]]["mesh"]["v"]                                      # aynı yüzün OSB'si: alt yüzünün saçak köşeleri üst şeridin üst yüzünün köşeleridir
        assert all(min(math.dist(n, vo[j:j + 3]) for j in range(0, len(vo), 3)) <= tol for n in (ust[4], ust[5])), f"{yer}: OSB üst şeridin üstüne oturmuyor"
        assert abs(min(vo[2::3]) - ust[4][2]) <= tol, f"{yer}: OSB'nin en alt noktası üst şeridin üst yüzünde değil"
        assert math.dist(kivrim[4], ust[7]) <= tol and math.dist(kivrim[5], ust[6]) <= tol, f"{yer}: kıvrım üst şeridin ucunda değil"
        en_k = _dik_uzaklik(kivrim[7], kivrim[4], kivrim[5])
        oran = en_u / (ks["ust_mm"] / 10)                                        # uzun yüzde şerit, kıvrım ve uç aynı oranla uzun çizilir (köşede gönyeli buluşsun; gösterim)
        assert abs(en_k - oran * ks["kivrim_mm"] / 10) <= tol, f"{yer}: kıvrım {_f(oran * ks['kivrim_mm'] / 10)} cm; çıkan {en_k:.2f}"
        dip = ks["kivrim_mm"] / 10 * math.sin(math.radians(ks["kivrim_derece"]))
        assert abs(ustu(kivrim[7]) + dip) <= tol, f"{yer}: kıvrım yüzeyden {ks['kivrim_derece']}° aşağı inmiyor ({_f(dip)} cm); çıkan {-ustu(kivrim[7]):.2f}"
        assert math.dist(uc[4], kivrim[7]) <= tol and math.dist(uc[5], kivrim[6]) <= tol, f"{yer}: uç kıvrımın ucunda değil"
        en_c = _dik_uzaklik(uc[7], uc[4], uc[5])
        assert abs(en_c - oran * ks["uc_mm"] / 10) <= (tol if oran < 1.01 else 0.1), f"{yer}: uç {_f(oran * ks['uc_mm'] / 10)} cm; çıkan {en_c:.2f}"
        assert abs(ustu(uc[7])) <= tol, f"{yer}: uç yüzeye (OSB'nin altına) geri çıkmıyor; çıkan {ustu(uc[7]):.2f}"
        kart = dict(e["satir"])
        for yazi in (f"tırnak {_f(ks['tirnak_mm'] / 10)} →", f"saçak altı {_f(sacak)} →", f"aşığın üstünde {_f(ks['ust_mm'] / 10)} →",
                     f"kıvrım {_f(ks['kivrim_mm'] / 10)} →", f"uç {_f(ks['uc_mm'] / 10)} "):
            assert yazi in kart["Profil"], (yazi, kart["Profil"])
        assert kart["Sac"] == f"{_f(ks['sac_mm'])} mm" and kart["Sıra"] == "aşıktan sonra, OSB'den önce takılır", kart
        assert kart["Liste"].startswith("Kubbe saçak sacı (antrasit)"), kart["Liste"]   # yükleme listesi mühürlü: satırın adı değişmedi
    assert min(ust_bosluk) <= tol, f"en dik yüzde üst şerit aşığa değer; çıkan boşluklar {[round(b, 2) for b in ust_bosluk]}"
    assert abs(min(ust_en) - ks["ust_mm"] / 10) <= tol, f"en kısa yüzde üst şerit {_f(ks['ust_mm'] / 10)} cm; çıkan {min(ust_en):.2f}"
    assert max(k[0] for k in ust_kot) - min(k[0] for k in ust_kot) <= tol and max(k[1] for k in ust_kot) - min(k[1] for k in ust_kot) <= tol, \
        f"üst şerit bütün yüzlerde aynı kotta başlar ve biter; çıkan {ust_kot}"
    adim = {a["ad"]: a for a in D["adimlar"] if a.get("ad")}
    assert "kubbeli kapama takın: 3 yüzde 3 parça." in adim["Aşıklar"]["p"] and "ubbe" not in adim["Saçak sacı"]["p"]
    assert " Kubbede OSB'yi aşıkların ve kubbeli kapamanın üstüne vidalayın." in adim["OSB ve nem bariyeri"]["p"]


# ---------------------------------------------------------------------------------------------------------------- sahne ölçümü
def _cm(mm: float) -> str:
    """mm → cm yazısı (20 → "2", 125 → "12,5")."""
    return f"{mm / 10:g}".replace(".", ",")


def _mm(mm: float) -> str:
    return f"{mm:g}".replace(".", ",")


def test_kart_olculeri_tabloyla_tutar():
    """Parça kartının "Kart ölçüsü" yazısı (`kurallar/urun/kartlar.json › olcu`) kesiti kural tablosundaki sayılarla yazar. Sayının kaynağı
    tablodur (D-28 madde 1); kart yazısı elle yazılır, bu test ikisini bağlar. Köşe direğinde L'nin kolları duvar kalınlığı + pay."""
    kart = {k["kod"]: k["olcu"] for k in json.loads((KOK / "kurallar" / "urun" / "kartlar.json").read_text(encoding="utf-8"))["kartlar"]}
    kd, a, z, al, c, sc, om = (P[x]["deger"] for x in ("kose_diregi", "asik", "bas_makas_zsi", "alin_saci", "c_kapama", "sacak_saci", "omega_uclari"))
    ayak_ezme = P["duvar_omegasi_100"]["deger"]["ezme_mm"]
    kose = lambda t: [f"L {_mm(t + kd['l_uzun_payi_mm'])} / {_mm(t + kd['l_kisa_payi_mm'])} mm", f"kanatlar {_mm(kd['z_ust_kanat_mm'])} ve {_mm(kd['z_alt_kanat_mm'])} mm",
                      f"kanatlar {_mm(kd['u_kanat_mm'])} mm)", f"sac {_mm(kd['sac_mm'])} mm"]   # noqa: E731
    beklenen = {
        "B-01": kose(100), "B-02": kose(60),
        "AS-01": [f"omega kesit {_mm(a['taban_mm'])} × {_mm(a['yukseklik_mm'])} mm, üst {_mm(a['ust_mm'])}, ayak {_mm(a['ayak_mm'])}, sac {_mm(a['sac_mm'])} mm",
                  f"üst yüzde 2 oluk ({_mm(a['oluk_genislik_mm'])} mm geniş, {_mm(a['oluk_derinlik_mm'])} mm derin)"],
        "CK-01": [f"içte {_cm(om['ayak_mm'])} cm ayak, ucunda {_mm(ayak_ezme)} mm ezme", f"dışta {_cm(om['sacak_dudagi_mm'])} cm dudak",
                  f"ucunda {_mm(om['sacak_dudagi_ezme_mm'])} mm ezme"],
        "CK-02": [f"tırnak {_cm(sc['tirnak_mm'])} (aşağı) → saçak altı {_mm(sc['sacak_cm'])} → alın {_cm(sc['alin_mm'])} → kıvrım {_cm(sc['kivrim_mm'])} → ezme {_cm(sc['ezme_mm'])} cm",
                  f"açınım ≈ {_cm(sc['tirnak_mm'] + sc['sacak_cm'] * 10 + sc['alin_mm'] + sc['kivrim_mm'] + sc['ezme_mm'])} cm", f"sac {_mm(sc['sac_mm'])} mm"],
        "CK-03": [f"tırnak {_cm(al['tirnak_mm'])} (aşağı, baş makas Z'sine) → saçak altı {_mm(al['sacak_cm'])} → alın {_cm(al['alin_mm'])} → üst kanat {_cm(al['ust_kanat_mm'])} "
                  f"→ üst tırnak {_cm(al['ust_tirnak_mm'])} cm ({_mm(al['ust_tirnak_derece'])}°, aşağı; ucunda {_mm(al['ust_tirnak_ezme_mm'])} mm ezme), sac {_mm(al['sac_mm'])} mm"],
        "CK-04": [f"üst kanat {_cm(z['ust_mm'])} cm", f"gövde {_cm(z['govde_mm'])} cm, tırnak {_cm(z['tirnak_mm'])} cm gövdeyle {_mm(z['tirnak_govdeyle_derece'])}°, sac {_mm(z['sac_mm'])} mm"],
        "CK-05": [f"gövde {_cm(c['govde_mm'])} cm", f"kanatlar {_cm(c['kanat_mm'])} cm içeri, sac {_mm(c['sac_mm'])} mm"],
    }
    eksik = [(kod, parca) for kod, parcalar in beklenen.items() for parca in parcalar if parca not in kart[kod]]
    assert not eksik, eksik


VERI: dict[int, dict] = {}


def _veri(i: int) -> dict:
    """Evin rehber verisi; her ev bir kez kurulur."""
    if i not in VERI:
        VERI[i] = H.veri(EVLER[i])[0]
    return VERI[i]


@pytest.fixture(scope="module")
def olcum(tmp_path_factory):
    """Evin rehberi kurulur ve sac parçaları sahneden ölçülür; her ev bir kez (testler aynı ölçümü paylaşır)."""
    kasa: dict[int, dict] = {}

    def al(i: int) -> dict:
        if i not in kasa:
            klasor = tmp_path_factory.mktemp(f"ev{i}")
            d = _veri(i)
            html = sayfa.yaz(d, klasor / "rehber.html")
            r = subprocess.run(["node", str(JS), str(html.resolve()), str(klasor / "kutular.json"), AD_SUZGECI], capture_output=True, text=True, timeout=900)
            assert r.returncode == 0, r.stderr[-2000:]
            kasa[i] = {**json.loads((klasor / "kutular.json").read_text(encoding="utf-8")), "veri": d}
            assert kasa[i]["hatalar"] == [], kasa[i]["hatalar"][:3]
        return kasa[i]

    return al


sahne = pytest.mark.skipif(iz.hazir() is not None, reason=f"rehber denetimi: {iz.hazir()}")
her_evde = pytest.mark.parametrize("i", range(len(EVLER)), ids=EV_ADI)


def _yakin(a: float, b: float) -> bool:
    return abs(a - b) <= EPS


def _kesitler(p: dict) -> list[tuple[float, float]]:
    """Düz profilin her gövdesinin kesiti (kalınlık, en): gövdenin üç kenarından parçanın boyu çıkarılır. Boy bütün gövdelerde ortak
    olan en büyük kenardır (kısa parçada boy kesitin eninden küçük olabilir; sıraya güvenilmez)."""
    g0 = p["govde"][0][:3]
    # boy: bütün gövdelerde ortak olan en büyük kenar; yoksa en çok gövdenin en uzun kenarı. Saçak ucunda iç kulağı kesik baş makas omegasında (D-218) kulak gövdeleri
    # kısadır: boyu taşımayan gövdede kesit, en uzun kenar çıkarılarak okunur
    ortak = [x for x in g0 if all(any(_yakin(x, y) for y in g[:3]) for g in p["govde"])]
    uzun = [max(g[:3]) for g in p["govde"]]
    boy = max(ortak) if ortak and max(ortak) > 0.15 else max(uzun, key=lambda x: (sum(_yakin(x, y) for y in uzun), x))   # 0,15 cm: sacın kalınlığı boy değildir
    out = []
    for g in p["govde"]:
        k = sorted(g[:3])
        k.pop(min(range(3), key=lambda j: abs(k[j] - boy)) if any(_yakin(boy, y) for y in k) else 2)
        out.append((k[0], k[1]))
    return out


def _say(kesitler: list[tuple[float, float]], kalinlik: float, en: float) -> int:
    a, b = sorted((kalinlik, en))
    return sum(1 for k in kesitler if _yakin(k[0], a) and _yakin(k[1], b))


def _f(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".").replace(".", ",")


BILINEN = {(b["kural"], b["ev"], b["yer"]) for b in json.loads((KOK / "testler/paket/hakem/bilinen_aciklar.json").read_text(encoding="utf-8"))["aciklar"]}


def _yeni(farklar: list[tuple]) -> list[tuple]:
    """D-183 madde 7: Lokman'ın tabloda görüp kabul ettiği fark (`hakem/bilinen_aciklar.json`; kural, ev kodu, parça) kırmızı yapmaz."""
    return [r for r in farklar if tuple(r[:3]) not in BILINEN]


def _rapor(farklar: list[tuple]) -> str:
    return "kural | ev | parça | beklenen | çıkan\n" + "\n".join(" | ".join(str(x) for x in r) for r in farklar[:12]) + (f"\n… {len(farklar)} fark" if len(farklar) > 12 else "")


def _profil(olc: dict, ev: str, adlar, kural: str, beklenen: list[tuple[str, float, float, int]]) -> tuple[int, list[tuple]]:
    """Adı `adlar`'a uyan her parçada beklenen kesit gövdeleri sayılır: (yazı, kalınlık, en, adet)."""
    n, farklar = 0, []
    for p in olc["parcalar"]:
        if not adlar(p["ad"]):
            continue
        n += 1
        ks = _kesitler(p)
        for yazi, t, w, adet in beklenen:
            c = _say(ks, t, w)
            if c != adet:
                farklar.append((kural, ev, f"{p['ad']} (adım {p['adim']})", f"{yazi}: {adet} gövde, {_f(t)} × {_f(w)} cm", f"{c} gövde; kesitler {sorted(set(ks))}"))
    return n, farklar


def _birlestir(beklenen: list[tuple[str, float, float, int]]) -> list[tuple[str, float, float, int]]:
    """Aynı kesitli satırları tek satırda toplar (ayak ve dudak aynı boydaysa sayım ikisini birlikte görür)."""
    out: dict[tuple[float, float], tuple[str, float, float, int]] = {}
    for yazi, t, w, adet in beklenen:
        k = (round(t, 3), round(w, 3))
        out[k] = (f"{out[k][0]} + {yazi}", t, w, out[k][3] + adet) if k in out else (yazi, t, w, adet)
    return list(out.values())


def _serit_say(p: dict, kalinlik: float, en: float, pay: float = 0.0) -> int:
    """Parçanın `kalinlik` × `en` (cm) kesitli sac şeritlerinin sayısı; boy serbesttir (parçanın şeritleri köşede farklı boyda biter).
    Kesit gövdenin köşe noktalarından (`kutular.js` › e0, e1, e2): çatı eğiminde ya da kendi ekseninde dönük duran şeritte de sacın kendi
    kalınlığı ve eni. Eninden kısa kesilmiş şeritte (köşede, baş makasın betopanında) en üçüncü kenardır. `pay`: enin iki yana payı
    (çatının katmanından çıkan ölçüde, tablodan)."""
    return sum(1 for g in p["govde"] if abs(g[9] - kalinlik) <= EGIK_SAC and (abs(g[10] - en) <= pay + EPS or abs(g[11] - en) <= pay + EPS))


def _h_olc(p: dict) -> dict:
    """H'nın gövdeleri: duvar boyundaki saclar (kesit: kalınlık, en), gövde sacı ve duvarın üstündeki kulak gövdeleri."""
    hd = P["h_direk"]["deger"]
    boy = max(g[2] for g in p["govde"])
    tam = [g for g in p["govde"] if _yakin(g[2], boy)]
    govde = [g for g in tam if _yakin(g[0], hd["govde_sac_cm"]) and g[1] > hd["yanak_cm"] + 1]
    tavan = max(g[7] for g in tam)
    return {"tam": [(g[0], g[1]) for g in tam], "govde": govde, "kulak": [g for g in p["govde"] if g[4] >= tavan - EPS]}


@sahne
@her_evde
def test_h_direk(olcum, i):
    """`h_direk`: gövde sacı iki panonun arasında ve duvar kalınlığınca; kanat her panoya `yanak_cm` biner; dört uçtan en çok ikisi
    ezmeli, ezmeli uç tek kat. Evin her H'ı çizilir: gövde sacı verideki H'nın (`hs`) yerinde ve onun duvar kalınlığında."""
    hd, ev, farklar, n = P["h_direk"]["deger"], EV_ADI[i], [], 0
    ez = hd["ezme_mm"] / 10
    veri = olcum(i)["veri"]
    (gx, gy), kalan = veri["dis"], list(veri["hs"])   # sahne evin ortasına göre kurulur: x = plan x - en / 2, z = boy / 2 - plan y
    for p in olcum(i)["parcalar"]:
        if not H_ADI.search(p["ad"]):
            continue
        n += 1
        o, ad = _h_olc(p), f"{p['ad']} (adım {p['adim']})"
        if len(o["govde"]) != 1:
            farklar.append(("h_direk", ev, ad, f"1 gövde sacı, {_f(hd['govde_sac_cm'])} cm", f"{len(o['govde'])} gövde sacı"))
        else:
            g = o["govde"][0]
            cx, cz = (g[3] + g[6]) / 2, (g[5] + g[8]) / 2
            h = min(kalan, key=lambda h: abs(h["xy"][0] - gx / 2 - cx) + abs(gy / 2 - h["xy"][1] - cz), default=None)
            if h is None or abs(h["xy"][0] - gx / 2 - cx) + abs(gy / 2 - h["xy"][1] - cz) > 1:
                farklar.append(("h_direk", ev, ad, "gövde sacı verideki bir H'nın yerinde", f"sahnede x {_f(cx)}, z {_f(cz)}"))
            else:
                kalan.remove(h)
                if not _yakin(g[1], h["t"]):
                    farklar.append(("h_direk", ev, ad, f"gövde sacı duvar kalınlığınca: {_f(h['t'])} cm", f"{_f(g[1])} cm"))
        tek, ezme, cift = _say(o["tam"], hd["govde_sac_cm"], hd["yanak_cm"]), _say(o["tam"], H_KANAT_CIFT - hd["govde_sac_cm"], ez), _say(o["tam"], H_KANAT_CIFT, hd["yanak_cm"])
        if not (ezme == tek == 2 and cift >= 1):   # 3'lü H da standart H'dır: kanat duvarın iki yüzünde (`uclu_h`)
            farklar.append(("h_direk", ev, ad, f"tek kat kanat {_f(hd['yanak_cm'])} cm ve ucunda {_f(ez)} cm ezme: 2; çift kat kanat var",
                            f"tek kat {tek}, ezme {ezme}, çift kat {cift}"))
    assert n, f"{ev}: H ölçülmedi"
    assert not kalan, f"{ev}: verideki {len(kalan)} H sahnede yok; ilk: {kalan[0]['ad']} {kalan[0]['xy']}"
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_uclu_h(olcum, i):
    """`uclu_h`: 3'lü H standart H ile çektirme U'sunun birleşimidir (H'ın kendisi `test_h_direk`'te ölçülür). U üçüncü duvarın kalınlığındadır;
    sırtı H'ın o duvara bakan sırtına, tam ortaya kaynaklıdır; kanadı ve ezmesi `cektirme_usu`'ndandır; boyu H'dan kısadır: altta ve üstte
    `bosluk_cm`. Evin her 3'lü H'ında ölçülür; üçüncü duvarın yönü ve kalınlığı veriden (`hs[].stub`, `stub_t`)."""
    uh, cu, ev, farklar, s = P["uclu_h"]["deger"], P["cektirme_usu"]["deger"], EV_ADI[i], [], OMEGA_SAC
    veri = olcum(i)["veri"]
    (gx, gy), yuk, bos = veri["dis"], veri["h"], uh["bosluk_cm"]
    kalan, n = [h for h in veri["hs"] if h["tur"].startswith("uclu")], 0
    assert all(h.get("stub") for h in kalan), f"{ev}: üçüncü duvarı bulunmayan 3'lü H: {[h['xy'] for h in kalan if not h.get('stub')]}"
    for p in olcum(i)["parcalar"]:
        if not p["ad"].startswith("3'lü H"):
            continue
        n += 1
        o, ad = _h_olc(p), f"{p['ad']} (adım {p['adim']})"
        if len(o["govde"]) != 1:
            continue   # `test_h_direk` söyler
        g = o["govde"][0]
        cx, cz = (g[3] + g[6]) / 2, (g[5] + g[8]) / 2
        h = min(kalan, key=lambda h: abs(h["xy"][0] - gx / 2 - cx) + abs(gy / 2 - h["xy"][1] - cz), default=None)
        if h is None or abs(h["xy"][0] - gx / 2 - cx) + abs(gy / 2 - h["xy"][1] - cz) > 1:
            farklar.append(("uclu_h", ev, ad, "verideki bir 3'lü H'nın yerinde", f"sahnede x {_f(cx)}, z {_f(cz)}"))
            continue
        kalan.remove(h)
        t3, u = h["stub_t"], [g for g in p["govde"] if _yakin(g[2], yuk - 2 * bos)]
        ks = [(g[0], g[1]) for g in u]
        say = (_say(ks, s, t3 + 2 * s), _say(ks, s, cu["kanat_mm"] / 10), _say(ks, s, cu["ezme_mm"] / 10))
        if say != (1, 2, 2) or len(u) != 5:
            farklar.append(("uclu_h", ev, ad, f"U {_f(yuk - 2 * bos)} cm boyunda: 1 sırt {_f(t3 + 2 * s)} cm, 2 kanat {_f(cu['kanat_mm'] / 10)} cm, 2 ezme {_f(cu['ezme_mm'] / 10)} cm",
                            f"sırt {say[0]}, kanat {say[1]}, ezme {say[2]}; o boyda {len(u)} gövde"))
            continue
        if not all(_yakin(g[4], bos) and _yakin(g[7], yuk - bos) for g in u):
            farklar.append(("uclu_h", ev, ad, f"U altta ve üstte {_f(bos)} cm boşluk bırakır", f"alt {sorted({round(g[4], 2) for g in u})}, üst {sorted({round(g[7], 2) for g in u})}"))
        sirt = next(g for g in u if _yakin(g[0], s) and _yakin(g[1], t3 + 2 * s))
        (dx, dy), uzak = h["stub"], h["t"] / 2 + H_KANAT_CIFT + s / 2   # H'ın ekseninde (tam orta), üçüncü duvarın geldiği yüzde, kanadın hemen dışında
        bx, bz, ux, uz = cx + dx * uzak, cz - dy * uzak, (sirt[3] + sirt[6]) / 2, (sirt[5] + sirt[8]) / 2
        if not (_yakin(ux, bx) and _yakin(uz, bz)):
            farklar.append(("uclu_h", ev, ad, f"U'nun sırtı H'ın ekseninde, üçüncü duvarın geldiği yüzdeki sırtta: x {_f(bx)}, z {_f(bz)}", f"x {_f(ux)}, z {_f(uz)}"))
    assert n, f"{ev}: 3'lü H ölçülmedi"
    assert not kalan, f"{ev}: verideki {len(kalan)} 3'lü H sahnede yok; ilk: {kalan[0]['tur']} {kalan[0]['xy']}"
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_tavan_omegasi_sacakta(olcum, i):
    """`tavan_omegasi_sacakta`: saçak omegasının geldiği yere 60'lık tavan omegası gelmez. Çizilen hiçbir tavan omegası saçak omegasının izine
    boyuna girmez (ucu iç kulağa değebilir: omegaya dik gelen hattın ucu duvar yüzündedir); çizilen her parça `kisa_parca_cm`'den uzundur."""
    to, om, uc, ev, farklar = P["tavan_omegasi_sacakta"]["deger"], P["duvar_omegasi_100"]["deger"], P["omega_uclari"]["deger"], EV_ADI[i], []
    veri = olcum(i)["veri"]
    kulak = (om["ust_mm"] / 10 - 10) / 2 + uc["ayak_mm"] / 10 + OMEGA_SAC   # 100'lük duvarın iç yüzünden saçak omegasının iç kulağının ucuna
    som = [_plan(veri, p["kutu"]) for p in olcum(i)["parcalar"] if p["ad"] == "100’lük saçak omegası"]
    tav = [(p, _plan(veri, p["kutu"])) for p in olcum(i)["parcalar"] if TAVAN_OMEGASI_ADI.search(p["ad"])]
    assert som and tav, f"{ev}: saçak omegası {len(som)}, tavan omegası {len(tav)} parça ölçüldü"
    assert len(tav) == len(veri["omega"]), f"{ev}: veride {len(veri['omega'])} tavan omegası, sahnede {len(tav)}"
    for p, k in tav:
        ad, x_boyunca = f"{p['ad']} (adım {p['adim']})", k[2] - k[0] > k[3] - k[1]
        boy = k[2] - k[0] if x_boyunca else k[3] - k[1]
        if boy < to["kisa_parca_cm"] - EPS:
            farklar.append(("tavan_omegasi_sacakta", ev, ad, f"parça en az {_f(to['kisa_parca_cm'])} cm", f"{_f(boy)} cm"))
        for q in som:
            ox, oy = min(k[2], q[2]) - max(k[0], q[0]), min(k[3], q[3]) - max(k[1], q[1])
            boyuna, yana = (ox, oy) if x_boyunca else (oy, ox)
            if yana > EPS and boyuna > kulak + EPS:
                farklar.append(("tavan_omegasi_sacakta", ev, ad, "saçak omegasının izine boyuna girmez", f"plan {[_f(v) for v in k]}: saçak omegasının üstünde {_f(boyuna)} cm"))
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_makas_kulagi(olcum, i):
    """`makas_kulagi` (Lokman, 3.12.2026 08:39:30 UTC): kulaklı H'nın üstünde U vardır, makas iki kolun tam arasına girer; çubuk yok.
    Kulaksız H'nın üstünde parça yok."""
    ku, ev, farklar, n = P["makas_kulagi"]["deger"], EV_ADI[i], [], 0
    sac, ara = ku["sac_cm"], MAKAS_SIRT + 2 * ku["bosluk_cm"]
    for p in olcum(i)["parcalar"]:
        if not H_ADI.search(p["ad"]):
            continue
        k, ad = _h_olc(p)["kulak"], f"{p['ad']} (adım {p['adim']})"
        if "kulaklı" not in p["ad"]:
            if k:
                farklar.append(("makas_kulagi", ev, ad, "kulaksız H'nın üstünde parça yok", f"{len(k)} gövde"))
            continue
        n += 1
        taban = [g for g in k if _yakin(g[0], sac) and any(_yakin(x, ara + 2 * sac) for x in g[1:3]) and _yakin(g[7] - g[4], sac)]
        kol = [g for g in k if _yakin(g[0], sac) and _yakin(g[7] - g[4], ku["kol_cm"] - sac)]
        if len(k) != 3 or len(taban) != 1 or len(kol) != 2:
            farklar.append(("makas_kulagi", ev, ad, f"U: 1 taban + 2 kol, sac {_f(sac)} cm, kol {_f(ku['kol_cm'])} cm", f"{len(k)} gövde: {[g[:3] for g in k]}"))
            continue
        eks = 3 if kol[0][6] - kol[0][3] < kol[0][8] - kol[0][5] else 5   # kolların dizildiği yatay eksen: kolun sac kalınlığındaki kenarı
        a, b = sorted(kol, key=lambda g: g[eks])
        if not _yakin(b[eks] - a[eks + 3], ara):
            farklar.append(("makas_kulagi", ev, ad, f"iki kolun arası {_f(ara)} cm (makas {_f(MAKAS_SIRT)} cm)", f"{_f(b[eks] - a[eks + 3])} cm"))
    assert n, f"{ev}: kulaklı H ölçülmedi"
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_duvar_ustu_omegalari(olcum, i):
    """`duvar_omegasi_100` ve `omega_uclari`: 100'lük duvar omegasının kesiti; bütün duvar üstü omegalarında uç ezmeleri."""
    om, uc, ev, olc = P["duvar_omegasi_100"]["deger"], P["omega_uclari"]["deger"], EV_ADI[i], olcum(i)
    s, ez = OMEGA_SAC, om["ezme_mm"] / 10
    n1, f1 = _profil(olc, ev, lambda ad: ad == "100’lük duvar omegası", "duvar_omegasi_100", [
        ("üst", s, om["ust_mm"] / 10 + 2 * s, 1), ("kanat", s, om["derinlik_mm"] / 10, 2), ("ayak", s, om["ayak_mm"] / 10, 2), ("ayak ucunda ezme", s, ez, 2)])
    ayak, dudak = uc["ayak_mm"] / 10, uc["sacak_dudagi_mm"] / 10
    n2, f2 = _profil(olc, ev, lambda ad: ad.endswith("duvar omegası (iç duvar üstü)"), "omega_uclari", [("ayak", s, ayak, 2), ("kulak ucunda ezme", s, ez, 2)])
    n3, f3 = _profil(olc, ev, lambda ad: ad == "100’lük saçak omegası", "omega_uclari", _birlestir([
        ("ayak", s, ayak, 1), ("dudak", s, dudak, 1), ("ayak ucunda ezme", s, ez, 1), ("dudak ucunda ezme", s, uc["sacak_dudagi_ezme_mm"] / 10, 1)]))
    n4, f4 = _profil(olc, ev, lambda ad: ad == "Baş makas omegası", "omega_uclari", _birlestir([
        ("ayak", s, ayak, 1), ("U tabanı (dıştan dışa)", s, uc["bas_makas_u_mm"] / 10, 1), ("U yanağı (tabanın üstünde)", s, uc["bas_makas_yanagi_mm"] / 10 - s, 1),
        ("ayak ucunda ezme", s, ez, 1), ("U yanağının ucunda ezme", s, uc["bas_makas_yanagi_ezme_mm"] / 10, 1)]))
    assert n3 and n4, f"{ev}: saçak omegası {n3}, baş makas omegası {n4} parça ölçüldü"
    # saçak omegasının dudağı yukarı ve dışa eğiktir: ucu dibinden `sacak_dudagi_disa_mm` dışarıda, `sacak_dudagi_yukari_mm` yukarıda
    disa, yukari, f5 = uc["sacak_dudagi_disa_mm"] / 10, uc["sacak_dudagi_yukari_mm"] / 10, []
    boy = math.hypot(disa, yukari)
    for p in olc["parcalar"]:
        if p["ad"] != "100’lük saçak omegası":
            continue
        egik = [g for g in p["govde"] if _yakin(g[0], s) and _yakin(g[1], dudak) and g[7] - g[4] > 2 * s and min(g[6] - g[3], g[8] - g[5]) > 2 * s]
        # eğimli yan kirişin üstündeki parça (BK-113, `rehber.kiris_omegasi`) kirişin eğiminde yatar: dudağın düşey uzanımı kesitin
        # uzanımı × cos + parçanın boyu × sin olur; eğim veriden (`sundurma.yan`), düz parçada 0
        aci = max((math.atan(abs(k["ust_duvar"] - k["ust_dis"]) / k["L"]) for su in olc["veri"].get("sundurma") or [] for k in su.get("yan") or []),
                  default=0.0) if "yan kirişi" in (p["bu"] or "") else 0.0
        dusey = lambda g: (yukari + s * disa / boy) * math.cos(aci) + g[2] * math.sin(aci)   # noqa: E731
        if aci:                                           # yatık parçada ayak da düşeyde uzanır: eğik gövde yatayda dudağın eninden dardır
            egik = [g for g in egik if min(g[6] - g[3], g[8] - g[5]) < dudak - 2 * s]
        if len(egik) != 1 or not (_yakin(egik[0][7] - egik[0][4], dusey(egik[0])) and _yakin(min(egik[0][6] - egik[0][3], egik[0][8] - egik[0][5]), disa + s * yukari / boy)):
            f5.append(("omega_uclari", ev, f"{p['ad']} (adım {p['adim']})", f"dudağın ucu {_f(disa * 10)} mm dışarıda, {_f(yukari * 10)} mm yukarıda",
                       f"{len(egik)} eğik gövde; uzanım {[(round(min(g[6] - g[3], g[8] - g[5]), 3), round(g[7] - g[4], 3)) for g in egik]}"))
    assert not f1 + f2 + f3 + f4 + f5, _rapor(f1 + f2 + f3 + f4 + f5)


@sahne
@her_evde
def test_alt_cerceve(olcum, i):
    """`alt_cerceve`: iki kanadın ucunda içe `ezme_mm` ezme; 100'lük ve 60'lık alt çerçevede aynı. Kubbenin altındaki parçanın uçları
    açılı kesilir (`kubbe_alt_cercevesi`): orada ezme şeridin köşe noktalarından sayılır (düz profil ölçümü ortak boy ister)."""
    olc, ezme = olcum(i), P["alt_cerceve"]["deger"]["ezme_mm"] / 10
    duz = {**olc, "parcalar": [p for p in olc["parcalar"] if not _kubbe_alti(p)]}
    n, f = _profil(duz, EV_ADI[i], lambda ad: ad.endswith("alt çerçeve"), "alt_cerceve", [("kanat ucunda ezme", OMEGA_SAC, ezme, 2)])
    for p in olc["parcalar"]:
        if _kubbe_alti(p):
            n, c = n + 1, _serit_say(p, OMEGA_SAC, ezme)
            if c != 2:
                f.append(("alt_cerceve", EV_ADI[i], f"{p['ad']} ({p['bu']})", f"kanat ucunda ezme: 2 şerit, {_f(OMEGA_SAC)} × {_f(ezme)} cm", f"{c} şerit"))
    assert n, f"{EV_ADI[i]}: alt çerçeve ölçülmedi"
    assert not f, _rapor(f)


@sahne
@her_evde
def test_betopan_cumba_makasi(olcum, i):
    """`betopan_cumba_makasi` (Lokman, 4.12.2026 21:52:06 UTC: "ana makasın önüne gelen cumba makasının olduğu yerde betopan kaplama
    yapmıyoruz"): cumbanın iç ucundaki her makasın önünde durduğu kalkan bellidir (`onde`). O kalkanın betopan gövdeleri sahneden ölçülür:
    makasın önde durduğu yerde gövde yoktur; betopan makasın üst başlığının dış çizgisinin levhanın üst kenarını geçtiği yerde başlar;
    makasın önündeki gövdenin alt kenarı makasın çizgisinde, üst kenarı kalkanın kendi makasının çizgisinin `BET_PAY` altındadır.
    Çizgiler sahnedeki iki makasın tepesinden ve çatının eğiminden. İç uç makası olmayan evde hiçbir kalkanın önünde makas yoktur."""
    o = olcum(i)
    d, ev = o["veri"], EV_ADI[i]
    ic = [m for m in d["makas"] if m.get("ic_uc")]
    onde = [(k, q) for k in d["kalkan"] for q in k.get("onde", [])]
    assert sorted(q["ad"] for _k, q in onde) == sorted(m["ad"] for m in ic), f"{ev}: iç uç makası {[m['ad'] for m in ic]}, kalkanların önünde {[q['ad'] for _k, q in onde]}"
    for k, q in onde:
        m = next(x for x in ic if x["ad"] == q["ad"])
        assert abs(k["r"] - math.pi / 2) < 1e-3 and k["p"] == 1, f"{ev}: {k['ad']}: test yalnız sağ kalkanı ölçer"
        assert q["s"] == [round(m["bas"] - k["O"][1], 2), round(m["son"] - k["O"][1], 2)] and q["R"] == m["R"], (q, m["bas"], m["son"])
        RA, RC, x0 = d["R"][k["R"]], d["R"][q["R"]], d["dis"][0] / 2

        def tepe(ad: str, x: float) -> float:
            p = [p for p in o["parcalar"] if p["ad"] == ad and p["kutu"][0] - EPS <= x - x0 <= p["kutu"][3] + EPS]
            assert len(p) == 1, f"{ev}: {ad} (plan x {x:g}) sahnede {len(p)} tane"
            return p[0]["kutu"][4]

        ana_tepe, cumba_tepe = tepe("Makas (baş)", k["O"][0] - 3.7), tepe("Cumba makası", m["konum"])
        ana = lambda s: ana_tepe - abs(s + k["O"][1] - RA["M"]) * RA["tan"] - BET_PAY      # noqa: E731  betopanın üst kenarı
        cum = lambda s: cumba_tepe - abs(s + k["O"][1] - RC["M"]) * RC["tan"]              # noqa: E731  öndeki makasın üst başlığının dış çizgisi
        ornek = [q["s"][0] + j * 0.05 for j in range(int((q["s"][1] - q["s"][0]) / 0.05) + 1)]
        acik = [s for s in ornek if ana(s) - cum(s) > 0]                                    # betopanın kaldığı yer (makasın çizgisi üst kenarın altında)
        assert acik and len(acik) < len(ornek), f"{ev}: {k['ad']}: makas kalkanın ya tamamını ya hiçbir yerini kapatıyor"
        govde = [(d["dis"][1] / 2 - g[8] - k["O"][1], d["dis"][1] / 2 - g[5] - k["O"][1], g[4], g[7])
                 for p in o["parcalar"] if p["ad"].startswith("Baş makas betopanı") and k["ad"] in (p["bu"] or "") for g in p["govde"]]
        assert govde, f"{ev}: {k['ad']}: betopan ölçülmedi"
        f, tol = [], 0.06
        for s0, s1, y0, y1 in govde:
            orta = (s0 + s1) / 2
            if q["s"][0] < orta < q["s"][1] and ana(orta) - cum(orta) <= 0:
                f.append(("betopan_cumba_makasi", ev, f"{k['ad']}, {_f(s0)}–{_f(s1)} cm", "makasın önde durduğu yerde betopan yok", f"gövde var (alt {_f(y0)}, üst {_f(y1)} cm)"))
            if s0 >= q["s"][0] - EPS and s1 <= q["s"][1] + EPS and not any(c1 > s0 and c0 < s1 for c0, c1, *_ in k.get("yarik", [])):
                alt, ust = min(cum(s0), cum(s1)), max(ana(s0), ana(s1))
                if abs(y0 - alt) > tol or abs(y1 - ust) > tol:
                    f.append(("betopan_cumba_makasi", ev, f"{k['ad']}, {_f(s0)}–{_f(s1)} cm", f"alt {_f(alt)} cm (makasın çizgisi), üst {_f(ust)} cm", f"alt {_f(y0)}, üst {_f(y1)} cm"))
        icte = [g for g in govde if g[0] < q["s"][1] - EPS and g[1] > q["s"][0] + EPS]
        if acik[0] > q["s"][0] + 0.05 and abs(min(g[0] for g in icte) - acik[0]) > 0.11:   # örnek adımı 0,05 cm
            f.append(("betopan_cumba_makasi", ev, k["ad"], f"betopan {_f(acik[0])} cm'de başlar (makasın çizgisi üst kenarı orada geçer)", f"{_f(min(g[0] for g in icte))} cm'de başlıyor"))
        f = _yeni(f)
        assert not f, _rapor(f)
    for k in d["kalkan"]:
        assert ("onde" in k) == any(k is kk for kk, _q in onde)


def _kubbe_alti(p: dict) -> bool:
    """Kubbenin duvarının altındaki alt çerçeve parçası (kimlik kartındaki yeri: "kubbe, … duvarın altı")."""
    return p["ad"].endswith("alt çerçeve") and "kubbe" in (p.get("bu") or "")


@sahne
def test_kubbe_alt_cercevesi_63_m2(olcum):
    """`kubbe_alt_cercevesi` (Lokman, 4.12.2026 21:47:54 UTC: "1. Adım alt çerçeve kubbenin altınada geliyor"): 63 m² evde (kubbeli tek ev)
    kubbenin üç duvarının altında 100'lük alt çerçeve vardır. Her kubbe panosunun karkası bir parçanın eksenindedir. Komşu iki parça köşede
    buluşur ve açıortaydan kesilir (üst üste binmez). Oda ile kubbe arasındaki açıklıkta alt çerçeve yoktur; ana duvarın alt çerçevesi
    açıklığın iki yanında kubbenin parçasına bir pano kalınlığından yakın biter. Çizilen parça ana duvarın alt çerçevesiyle aynı adımda ve
    aynı kesittedir (taban, 2 kanat, 2 ezme)."""
    i = next(k for k, e in enumerate(EVLER) if e.get("kod") == "TK-11")
    o = olcum(i)
    d = o["veri"]
    kub = [s for s in d["alt"] if s["o"] == "e"]
    assert len(kub) == 3, f"kubbenin altında 3 parça; çıkan {len(kub)}"
    assert all(s["t"] == 10 and s["duvar"] == "dis" for s in kub), "kubbenin altındaki alt çerçeve 100'lük"

    def birim(s):
        (ax, ay), (bx, by) = s["eksen"]
        boy = math.hypot(bx - ax, by - ay)
        return (bx - ax) / boy, (by - ay) / boy, boy

    def uzerinde(s, x, y) -> bool:
        ux, uy, boy = birim(s)
        t, n = (x - s["eksen"][0][0]) * ux + (y - s["eksen"][0][1]) * uy, (x - s["eksen"][0][0]) * uy - (y - s["eksen"][0][1]) * ux
        return abs(n) <= 0.05 and -0.05 <= t <= boy + 0.05

    panolar = [e for e in d["ek"] if e["ad"].startswith("Karkaslı özel pencere panosu") and "kubbe" in e["ad"]]
    assert len(panolar) == 3
    alti = []
    for e in panolar:
        hangi = [k for k, s in enumerate(kub) if all(uzerinde(s, c[0], c[1]) and uzerinde(s, c[3], c[4]) for c in e["cubuk"])]
        assert len(hangi) == 1, f"{e['ad']}: karkası bir alt çerçevenin ekseninde değil ({hangi})"
        alti.append(hangi[0])
    assert sorted(alti) == [0, 1, 2], f"her kubbe duvarının altında bir parça; çıkan {alti}"
    for a, b in zip(kub, kub[1:]):
        C = a["eksen"][1]
        assert all(abs(p - q) <= 0.01 for p, q in zip(C, b["eksen"][0])), "komşu iki parça köşede buluşmuyor"
        n = (birim(a)[0] + birim(b)[0], birim(a)[1] + birim(b)[1])
        n = (n[0] / math.hypot(*n), n[1] / math.hypot(*n))               # açıortay kesiminin normali
        c = n[0] * C[0] + n[1] * C[1]
        ka = [k for k in a["kes"] if abs(k[0] + n[0]) <= 1e-3 and abs(k[1] + n[1]) <= 1e-3 and abs(k[2] + c) <= 0.01]
        kb = [k for k in b["kes"] if abs(k[0] - n[0]) <= 1e-3 and abs(k[1] - n[1]) <= 1e-3 and abs(k[2] - c) <= 0.01]
        assert len(ka) == 1 and len(kb) == 1, f"köşede açıortay kesimi yok: {a['kes']} / {b['kes']}"
    u0, u1 = kub[0]["eksen"][0], kub[-1]["eksen"][1]
    hat = [s for s in d["alt"] if s["o"] in ("v", "h") and all(abs(s["perp"] - u[0 if s["o"] == "v" else 1]) <= 0.01 for u in (u0, u1))]
    assert hat, "kubbenin iki ucu ana duvarın alt çerçevesinin ekseninde değil"
    k = 1 if hat[0]["o"] == "v" else 0
    lo, hi = sorted((u0[k], u1[k]))
    assert not [s for s in hat if s["a1"] > lo + EPS and s["a0"] < hi - EPS], "oda ile kubbe arasındaki açıklıkta alt çerçeve var"
    assert any(0 <= lo - s["a1"] <= kub[0]["t"] for s in hat) and any(0 <= s["a0"] - hi <= kub[0]["t"] for s in hat), "ana duvarın alt çerçevesi kubbenin parçasına bitişmiyor"
    cizilen = [p for p in o["parcalar"] if _kubbe_alti(p)]
    duz = next(p for p in o["parcalar"] if p["ad"] == "100'lük alt çerçeve" and not _kubbe_alti(p))
    assert len(cizilen) == 3 and all(p["ad"] == "100'lük alt çerçeve" and p["adim"] == duz["adim"] and p["kod"] == duz["kod"] for p in cizilen), [(p["ad"], p["adim"]) for p in cizilen]
    kesit = lambda p: sorted((g[10], g[9]) for g in p["govde"])   # noqa: E731  (en, kalınlık)
    for p in cizilen:
        assert len(p["govde"]) == len(duz["govde"]) == 5, f"{p['bu']}: {len(p['govde'])} gövde"
        assert all(abs(x[0] - y[0]) <= EPS and abs(x[1] - y[1]) <= ACILI_SAC for x, y in zip(kesit(p), kesit(duz))), f"{p['bu']}: kesit {kesit(p)}; ana duvarda {kesit(duz)}"
        assert _serit_say(p, OMEGA_SAC, P["alt_cerceve"]["deger"]["ezme_mm"] / 10) == 2, f"{p['bu']}: kanat ucunda 2 ezme yok"


@sahne
@her_evde
def test_cektirme_usu(olcum, i):
    """`cektirme_usu`: kanat `kanat_mm`, iki kanadın ucunda içe `ezme_mm` ezme. Parça her evde yoktur; sayım `test_her_aile_olculdu`'da."""
    cu = P["cektirme_usu"]["deger"]
    _, f = _profil(olcum(i), EV_ADI[i], lambda ad: ad.startswith("Çektirme U'su"), "cektirme_usu", [
        ("kanat", OMEGA_SAC, cu["kanat_mm"] / 10, 2), ("kanat ucunda ezme", OMEGA_SAC, cu["ezme_mm"] / 10, 2)])
    assert not f, _rapor(f)


def _plan(veri: dict, k: list) -> list[float]:
    """Sahnedeki dünya kutusu [x0, y0, z0, x1, y1, z1] → plan kutusu [x0, y0, x1, y1] (cm; İş Emri'nin eksenleri)."""
    gx, gy = veri["dis"]
    return [k[0] + gx / 2, gy / 2 - k[5], k[3] + gx / 2, gy / 2 - k[2]]


@sahne
@her_evde
def test_pencere_kasasi(olcum, i):
    """`pencere_kasasi` (Lokman, 2.12.2026 17:33:13 ve 17:34:23 UTC): iki H'nın arasındaki `pano_cm` panoda pencere `pencere_cm`'dir;
    kasası iki yanda dıştan H'nın yanağına `h_yanagi_cm` biner. Geniş özel panodaki pencerenin yanı H değildir; söz onu kapsamaz, ölçülmez."""
    pk, ev, farklar, olc = P["pencere_kasasi"]["deger"], EV_ADI[i], [], olcum(i)
    for p in olc["parcalar"]:
        if p["ad"].startswith("PVC pencere 120/"):
            en = max(p["kutu"][3] - p["kutu"][0], p["kutu"][5] - p["kutu"][2])
            if not _yakin(en, pk["pencere_cm"] + 2 * pk["h_yanagi_cm"]):
                farklar.append(("pencere_kasasi", ev, f"{p['ad']} (adım {p['adim']})", f"kasa dıştan dışa {_f(pk['pencere_cm'] + 2 * pk['h_yanagi_cm'])} cm", f"{_f(en)} cm"))
    for pn in olc["veri"]["panels"]:
        for op in pn.get("ops") or ([pn["op"]] if pn.get("op") else []):
            if op.get("kind") != "win" or pn["tur"] != "STD" or not str(op.get("size", "")).startswith("120/"):
                continue
            a0, a1 = (pn["rect"][0], pn["rect"][2]) if pn["o"] == "h" else (pn["rect"][1], pn["rect"][3])
            if not (_yakin(a1 - a0, pk["pano_cm"]) and _yakin(op["a1"] - op["a0"], pk["pencere_cm"]) and min(op["a0"] - a0, a1 - op["a1"]) >= pk["h_yanagi_cm"]):
                farklar.append(("pencere_kasasi", ev, f"pano {pn['id']} ({op['size']})", f"pano {_f(pk['pano_cm'])} cm, boşluk {_f(pk['pencere_cm'])} cm, iki yanda en az {_f(pk['h_yanagi_cm'])} cm",
                                f"pano {_f(a1 - a0)} cm, boşluk {_f(op['a1'] - op['a0'])} cm, solda {_f(op['a0'] - a0)} cm, sağda {_f(a1 - op['a1'])} cm"))
    assert not farklar, _rapor(farklar)


def _dere_girisleri(olc: dict) -> list[dict]:
    """Deresi olan her saçakta o saçağa inen trapez sac levhaları: levhanın alt kenarının (tabanının) derenin iç yüzünden içeri girdiği boy.
    Dere hattı veriden (`dere.hatlar`), derenin ve levhanın yeri sahneden. İki saçağın köşesinde (uçtan 45 cm) levha ölçülmez: kırma
    hattındaki parça komşu saçağın çizgisini de keser. Vadi yanında levha metal tahtanın üstüne yükselir; taban yine ölçülür. Hadve tepesinin
    ucu tabandan ileridedir (kesim saca diktir); söz sacın ucunu söyler, taban ölçülür."""
    veri, out = olc["veri"], []
    dereler = [_plan(veri, p["kutu"]) for p in olc["parcalar"] if p["ad"] in DERE_ADI and p["govde"]]
    levhalar = [p for p in olc["parcalar"] if p["ad"].startswith("Trapez sac") and "mahya" not in p["ad"] and "(sundurma)" not in p["ad"] and p["govde"]]
    for h in veri["dere"]["hatlar"]:
        e = 0 if h["yon"] == "x" else 1
        b, yon, (lo, hi) = 1 - e, h["out"], sorted((h["a0"], h["a1"]))
        dere = [q for q in dereler if q[2 + e] - q[e] > q[2 + b] - q[b] and q[b] - 1 <= h["kenar"] + yon * 5 <= q[2 + b] + 1 and min(q[2 + e], hi) - max(q[e], lo) > 10]
        if not dere:
            continue
        ic = dere[0][b] if yon > 0 else dere[0][2 + b]
        for p in levhalar:
            l = _plan(veri, p["kutu"])
            uc = ((l[2 + b] if yon > 0 else l[b]) - ic) * yon
            if min(l[2 + e], hi - 45) - max(l[e], lo + 45) < 5 or not l[b] < ic < l[2 + b] or uc > 20:
                continue
            a = _plan(veri, min(p["govde"], key=lambda g: g[4])[3:9])   # en alçak gövde: levhanın tabanı
            taban = (a[2 + b] if yon > 0 else a[b])
            out.append({"hat": h["ad"], "levha": f"{p['ad']} (adım {p['adim']})", "giris": (taban - ic) * yon, "kenardan": (taban - h["kenar"]) * yon})
    return out


@sahne
@her_evde
def test_kaplama_sacak(olcum, i):
    """`kaplama_sacak` (Lokman, 3.12.2026 06:24:13 UTC: "sac 3-5 cm derenin içine girmeli"): deresi olan saçakta trapez sacın ucu derenin
    içine `en_az_cm`…`en_cok_cm` girer; çizimdeki ölçü saçak kenarından `dereye_tasma_cm`'dir (yükselmeyen levhada). Vadi yanındaki levha
    metal tahtanın üstüne yükselir ve ucu ileride kalır: tek levhası ölçülen kısa hatta (62 m² evin cumba yanları) yalnız aralık denetlenir."""
    ks, ev, farklar = P["kaplama_sacak"]["deger"], EV_ADI[i], []
    assert ks["en_az_cm"] <= ks["dereye_tasma_cm"] <= ks["en_cok_cm"]
    hatlar: dict[str, list] = {}
    for g in _dere_girisleri(olcum(i)):
        hatlar.setdefault(g["hat"], []).append(g)
        if not ks["en_az_cm"] <= g["giris"] <= ks["en_cok_cm"]:
            farklar.append(("kaplama_sacak", ev, f"{g['hat']} · {g['levha']}", f"dereye {_f(ks['en_az_cm'])} ile {_f(ks['en_cok_cm'])} cm arası girer", f"{_f(g['giris'])} cm"))
    for hat, gs in hatlar.items():
        en_kisa = min(g["kenardan"] for g in gs)
        if len(gs) > 1 and abs(en_kisa - ks["dereye_tasma_cm"]) > 0.05:
            farklar.append(("kaplama_sacak", ev, hat, f"saçak kenarından {_f(ks['dereye_tasma_cm'])} cm", f"{_f(en_kisa)} cm"))
    assert not farklar, _rapor(farklar)


def _kapatir_yazilari(veri: dict) -> list[str]:
    """Ters mahya adımının yazısında ters mahyanın her yüzde kapattığı en (yazıdaki sayı)."""
    return [m for y in _yazilar(veri) for m in re.findall(r"iki yüzde (\S+) cm kapatır", y)]


@sahne
@her_evde
def test_vadi_saclari(olcum, i):
    """`ters_mahya` ve `metal_tahta` (Lokman, 2.12.2026): ters mahya tek parça, iki kanat; her kanadın dış kenarında kıvrım (yukarı, sonra
    içe). Ters mahyanın her kenarına bir metal tahta gelir: U kesit, ağzı aşağı. Ölçüm sac şeridin kendi eninden (`kutular.js` e0, e1).
    Kanat vadi hattından ölçülür; eğimi farklı iki yüzün vadisinde (63 m²; veride yüzün `vadi_komsu`'su) iki kanat vadide gönyeyle kesilir
    ve şerit en çok 2 cm kısalır. Öteki evlerde kanat tam `kanat_cm`'dir. Adım yazısı ters mahyanın her yüzde kapattığı eni tablodan yazar."""
    tm, mt, ev, farklar, kenar, tahta = P["ters_mahya"]["deger"], P["metal_tahta"]["deger"], EV_ADI[i], [], 0, 0
    kisalir = 2 if any("vadi_komsu" in Y for Y in olcum(i)["veri"]["yuz"].values()) else EPS
    for p in olcum(i)["parcalar"]:
        ad = f"{p['ad']} (adım {p['adim']})"
        if p["ad"].startswith("Ters mahya"):
            ince = [g for g in p["govde"] if g[9] <= 0.12]
            kanat = [g[10] for g in ince if g[10] > 10]
            yukari = [g for g in ince if _yakin(g[0], tm["kivrim_yukari_cm"]) and _yakin(g[10], tm["kivrim_yukari_cm"])]
            ice = [g for g in ince if g[0] <= 0.12 and _yakin(g[10], tm["kivrim_ice_cm"])]
            kenar += len(kanat)
            if len(kanat) != 2 or not all(tm["kanat_cm"] - kisalir <= k <= tm["kanat_cm"] + EPS for k in kanat):
                farklar.append(("ters_mahya", ev, ad, f"2 kanat, her biri {_f(tm['kanat_cm'])} cm" + (" (vadide en çok 2 cm kısa)" if kisalir > 1 else ""), f"{[_f(k) for k in kanat]} cm"))
            if len(yukari) != len(kanat) or len(ice) != len(kanat) or len(p["govde"]) != 3 * len(kanat):
                farklar.append(("ters_mahya", ev, ad, f"her kanatta kıvrım: {_f(tm['kivrim_yukari_cm'])} cm yukarı, {_f(tm['kivrim_ice_cm'])} cm içe", f"yukarı {len(yukari)}, içe {len(ice)}, gövde {len(p['govde'])}"))
        elif p["ad"] == "Metal tahta":
            tahta += 1
            govde = [g for g in p["govde"] if g[0] <= 0.12 and _yakin(g[10], mt["govde_cm"])]
            kanat = [g for g in p["govde"] if g[9] <= 0.12 and mt["kanat_cm"] - 0.25 <= g[0] <= mt["kanat_cm"]]
            if len(p["govde"]) != 3 or len(govde) != 1 or len(kanat) != 2:
                farklar.append(("metal_tahta", ev, ad, f"U kesit: gövde {_f(mt['govde_cm'])} cm, iki kanat {_f(mt['kanat_cm'])} cm", f"{[(_f(g[0]), _f(g[10])) for g in p['govde']]}"))
    if tahta != kenar:
        farklar.append(("metal_tahta", ev, "vadi", f"ters mahyanın her kenarına bir metal tahta: {kenar}", f"{tahta}"))
    for en in _kapatir_yazilari(olcum(i)["veri"]):
        if en != _f(tm["kanat_cm"]):
            farklar.append(("ters_mahya", ev, "adım yazısı", f"iki yüzde {_f(tm['kanat_cm'])} cm kapatır", f"iki yüzde {en} cm kapatır"))
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_trapez_mahya_bukumu(olcum, i):
    """`trapez_mahya` (Lokman, 2.12.2026): iki kanat tepede yuvarlak bükülür; büküm her kanatta `bukum_boyu_cm`. Büküm şeridi kalınlığından
    tanınır (0,25 cm; pres kıvrımı 0,41 cm); mahyanın ucundaki 15 cm'lik kısa parçada da aynıdır."""
    tr, ev, farklar = P["trapez_mahya"]["deger"], EV_ADI[i], []
    for p in olcum(i)["parcalar"]:
        if p["ad"] != "Trapez sac mahyası":
            continue
        bukum = [g[10] for g in p["govde"] if 0.15 <= g[9] <= 0.35]
        if len(bukum) < 2 or not all(abs(b - tr["bukum_boyu_cm"]) <= 0.02 for b in bukum):
            farklar.append(("trapez_mahya", ev, f"{p['ad']} (adım {p['adim']})", f"her kanatta {_f(tr['bukum_boyu_cm'])} cm büküm", f"{[_f(b) for b in bukum]} cm"))
    assert not farklar, _rapor(farklar)


def _hadveler(olc: dict) -> list[dict]:
    """Trapez sacın sahnedeki hadveleri (mahya ve sundurma hariç). Hadve gövdesi sac şeridi değildir (şerit kalınlığı e0 > 2 cm); plandaki
    bir kenarı profilin `taban`'ıdır. `ek`: hadvelerin dizildiği eksen (0: plan x, 1: plan y; taban tutmazsa None); `c`: o eksendeki yeri
    (plan, cm); `s`: eğim boyunca aralığı; `y1`: üst ucunun yüksekliği; `cikan`: son levhadan çıkan parçanın hadvesi."""
    veri = olc["veri"]
    taban, (gx, gy), out = veri["kaplama"]["profil"]["taban"], veri["dis"], []
    for p in olc["parcalar"]:
        if not p["ad"].startswith("Trapez sac") or "mahya" in p["ad"] or "(sundurma)" in p["ad"]:
            continue
        for g in p["govde"]:
            x0, _y0, z0, x1, y1, z1 = g[3:9]
            if g[9] <= 2:
                continue
            ek = 0 if abs(x1 - x0 - taban) <= 0.02 else 1 if abs(z1 - z0 - taban) <= 0.02 else None
            out.append({"ek": ek, "c": (x0 + x1) / 2 + gx / 2 if ek == 0 else gy / 2 - (z0 + z1) / 2, "s": (z0, z1) if ek == 0 else (x0, x1), "y1": y1,
                        "en": min(x1 - x0, z1 - z0), "cikan": "çıkan parça" in p["ad"], "ad": f"{p['ad']} (adım {p['adim']})"})
    return out


def _karsilasanlar(hadveler: list[dict]) -> list[tuple[dict, dict, float]]:
    """Mahyada karşılaşan hadve çiftleri: aynı eksende dizilen, üst uçları aynı yükseklikte (1,5 cm) ve eğim boyunca uç uca gelen (mahyanın
    altındaki açıklık en çok 15 cm) iki dizilim hadvesi. Dönen: (hadve, hadve, dizilim eksenindeki uzaklıkları)."""
    out, duz = [], [h for h in hadveler if h["ek"] is not None and not h["cikan"]]
    for j, a in enumerate(duz):
        for b in duz[j + 1:]:
            if a["ek"] == b["ek"] and abs(a["y1"] - b["y1"]) <= 1.5 and -0.5 <= max(b["s"][0] - a["s"][1], a["s"][0] - b["s"][1]) <= 15:
                out.append((a, b, abs(a["c"] - b["c"])))
    return out


def _yazilar(o) -> list[str]:
    return [o] if isinstance(o, str) else [y for v in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else []) for y in _yazilar(v)]


def _mahyada_bulusan(veri: dict, ad: str) -> list[str]:
    """Yüzle mahyada buluşan yüzler: aynı eksende dizilir, eksene paralel bir kenarı paylaşır ve o kenarda yükseklikleri aynıdır
    (yükseklik yüzün `E`, `d` ve çatısının eğiminden; rehberin verisi)."""
    yuz = veri["yuz"]

    def kenarlar(Y):
        e, Q = 0 if Y["eksen"] == "x" else 1, Y["poly"]
        return [(a[1 - e], min(a[e], b[e]), max(a[e], b[e])) for a, b in zip(Q, Q[1:] + Q[:1]) if abs(a[1 - e] - b[1 - e]) < 0.05 and abs(a[e] - b[e]) > 1]

    def yuk(Y, c, v):
        q = (v, c) if Y["eksen"] == "x" else (c, v)
        return ((q[0] - Y["E"][0]) * Y["d"][0] + (q[1] - Y["E"][1]) * Y["d"][1]) * veri["R"][Y["R"]]["tan"]

    A = yuz[ad]
    return [k for k, B in yuz.items() if k != ad and B["eksen"] == A["eksen"] and any(
        abs(c1 - c2) < 0.5 and min(h1, h2) - max(l1, l2) > 1 and abs(yuk(A, c1, (max(l1, l2) + min(h1, h2)) / 2) - yuk(B, c2, (max(l1, l2) + min(h1, h2)) / 2)) < 1
        for c1, l1, h1 in kenarlar(A) for c2, l2, h2 in kenarlar(B))]


def _cizgiyi_veren(veri: dict, ad: str, kapatir: float) -> list[str]:
    """İlk levhası kesik yüzün (`serit.faz`) levha çizgisini veren yüzler: mahyalarla bağlı aynı dizilimde, tam levhayla başlayan ve başı o çizgide olan."""
    grup, sira = {ad}, [ad]
    while sira:
        for k in _mahyada_bulusan(veri, sira.pop()):
            if k not in grup:
                grup.add(k)
                sira.append(k)
    faz = veri["yuz"][ad]["serit"]["faz"]
    kay = lambda v: abs((v - faz) / kapatir - round((v - faz) / kapatir)) * kapatir   # noqa: E731
    return [k for k in sorted(grup - {ad}) if "faz" not in veri["yuz"][k]["serit"] and kay(veri["yuz"][k]["serit"]["bas"]) < 0.05]


@sahne
@her_evde
def test_kaplama_dizilimi(olcum, i):
    """`kaplama_dizilimi` (Lokman, 3.12.2026 05:03:45–05:32:35 UTC), trapez sacta. (1) Hadveler mahyada karşılaşır: karşılaşan iki hadve
    aynı hizadadır; yarım hadve aralığına kadar kaçık çift olmaz. (2) Önden arkaya dizilen yüzde dizilim ön uçtan (planın küçük y ucu) başlar;
    kesilen son levha arkada kalır. Dizilim tam levhayla başlar: ilk levha yalnız yüzün mahyada buluştuğu yüzün levha çizgisini izlemek için
    kesilir (`serit.faz`); planda üst üste gelen ama yüksekliği farklı iki çatı (90 m² evde ön veranda çatısı ile ana çatı) buluşmaz. (3) Dizilim alın sacı takılan kalkanda bitiyorsa çıkan parça çizilir: hadvesi yüzün o ucundan profilin
    `kenar`'ı kadar içeridedir (çapraz cumba yolunda `ALIN_PAYI` fazla), tabanına dizilim hadvesi değmez. (4) İkinci yöntem yalnız adım
    yazısındadır; sayıları tablodandır."""
    kd, ev, farklar, olc = P["kaplama_dizilimi"]["deger"], EV_ADI[i], [], olcum(i)
    veri = olc["veri"]
    cikan_parca = [p for p in olc["parcalar"] if "çıkan parça" in p["ad"]]
    yuzler = {ad: Y for ad, Y in veri["yuz"].items() if "serit" in Y}
    uclu = {ad: Y for ad, Y in yuzler.items() if "uc_hadve" in Y["serit"]}
    if not veri["kaplama"].get("mahya_hadveli"):   # trapez sac değil: söz trapez sac içindir
        assert not cikan_parca and not uclu and not any(p["ad"].startswith("Trapez sac") for p in olc["parcalar"])
        return
    pr, hadveler = veri["kaplama"]["profil"], _hadveler(olc)
    for h in hadveler:
        if h["ek"] is None:
            farklar.append(("kaplama_dizilimi", ev, h["ad"], f"hadvenin tabanı {_f(pr['taban'])} cm", f"{_f(h['en'])} cm"))
    for a, b, d in _karsilasanlar(hadveler):                                                   # (1)
        if EPS < d <= YARIM_HADVE + EPS:
            farklar.append(("kaplama_dizilimi", ev, f"{a['ad']} · {b['ad']}", "hadveler mahyada karşılaşır (aynı hizada)", f"{_f(d)} cm kaçık ({_f(a['c'])} ve {_f(b['c'])} cm)"))
    for ad, Y in yuzler.items():                                                               # (2)
        if Y["eksen"] == "y" and not (Y["serit"]["yon"] == 1 and Y["serit"]["bas"] < Y["serit"]["son"]):
            farklar.append(("kaplama_dizilimi", ev, f"yüz {ad} ({Y['serit']['ad']})", "önden arkaya dizilir (ön uçtan başlar)", f"baş {_f(Y['serit']['bas'])}, son {_f(Y['serit']['son'])} cm"))
        if "faz" in Y["serit"] and not _cizgiyi_veren(veri, ad, pr["kapatir"]):
            farklar.append(("kaplama_dizilimi", ev, f"yüz {ad} ({Y['serit']['ad']})", "dizilim tam levhayla başlar; ilk levha yalnız mahyada buluşan yüzün çizgisi için kesilir",
                            f"ilk levha kesik (çizgi {_f(Y['serit']['faz'])} cm); mahyada buluştuğu yüzlerden hiçbiri bu çizgiden tam levhayla başlamıyor"))
    for p in cikan_parca:                                                                      # (3)
        if not p["govde"]:
            farklar.append(("kaplama_dizilimi", ev, f"{p['ad']} (adım {p['adim']})", "çıkan parça çizilir (hadvesi alın sacının altında)", "kartı var, gövdesi yok"))
    cikanlar = [h for h in hadveler if h["cikan"] and h["ek"] is not None]
    for ad, Y in uclu.items():
        S, e = Y["serit"], 0 if Y["eksen"] == "x" else 1
        uc, yer = (S["son"] - S["uc_hadve"]) * S["yon"], f"yüz {ad} ({S['ad']})"
        kenar_ucu = (max if S["yon"] > 0 else min)(q[e] for q in Y["poly"])
        if not any(h["ek"] == e and _yakin(h["c"], S["uc_hadve"]) for h in cikanlar):
            farklar.append(("kaplama_dizilimi", ev, yer, f"çıkan parçanın hadvesi {_f(S['uc_hadve'])} cm'de çizilir", "o yerde çıkan parça hadvesi yok"))
        if not (abs(S["son"] - kenar_ucu) <= 0.01 and pr["kenar"] - EPS <= uc <= pr["kenar"] + ALIN_PAYI + EPS):
            farklar.append(("kaplama_dizilimi", ev, yer, f"hadve kalkan kenarından {_f(pr['kenar'])} cm içeride (en çok {_f(ALIN_PAYI)} cm fazla)", f"{_f(uc)} cm; yüzün ucu {_f(kenar_ucu)}, dizilimin sonu {_f(S['son'])} cm"))
        degen = [v for v in veri["kaplama"]["hadve"][Y["hadve"]] if EPS < abs(v - S["uc_hadve"]) < pr["taban"] - EPS]
        if degen or not any(_yakin(v, S["uc_hadve"]) for v in veri["kaplama"]["hadve"][Y["hadve"]]):
            farklar.append(("kaplama_dizilimi", ev, yer, "çıkan parçanın tabanına dizilim hadvesi değmez", f"yüzün hadveleri {[_f(v) for v in degen]} cm"))
    for h in cikanlar:
        if not any((0 if Y["eksen"] == "x" else 1) == h["ek"] and _yakin(h["c"], Y["serit"]["uc_hadve"]) for Y in uclu.values()):
            farklar.append(("kaplama_dizilimi", ev, h["ad"], "çıkan parça yalnız kalkanda biten dizilimde", f"{_f(h['c'])} cm'de hadve; o yüzün dizilimi kalkanda bitmiyor"))
    yazi = [y for y in _yazilar(veri) if "uzun kesin" in y]                                      # (4)
    beklenen = f"sacı {_f(kd['uzun_birakma_en_az_cm'])}-{_f(kd['uzun_birakma_en_cok_cm'])} cm uzun kesin"
    if bool(uclu) != bool(yazi) or not all(beklenen in y for y in yazi):
        farklar.append(("kaplama_dizilimi", ev, "adım yazısı", f"çıkan parça varsa: \"{beklenen}\"", f"{[y[max(0, y.find('uzun kesin') - 40):y.find('uzun kesin') + 10] for y in yazi]}"))
    assert not farklar, _rapor(farklar)


def _inis_uclari(olc: dict, yakin: float) -> list[tuple[dict, list[tuple[float, float]]]]:
    """Duvar boyunca inen her iniş borusu için: (parça, [(borunun duvar yüzünün ucuna uzaklığı, duvar kalınlığı)]). Borunun yeri sahneden
    (düşey uzun gövde); sundurmanın üstünde biten inişte düşey boru yoktur, ölçülmez. Duvar yüzü veriden: dış panoların ve köşe direklerinin
    aynı banttaki koşusu; borunun baktığı yanda başka bir duvarın örttüğü yerde yüz biter (iç köşe). Uzaklık eksiyse boru yüzün ucundan
    dışarıdadır. Yüzden `BORU_DUVAR_PAYI`'dan açıkta duran ya da uçtan `yakin`'dan fazla dışarıda kalan boru o duvarın değildir (veranda
    kolonundan inen boru); listesi boş kalır."""
    veri, out = olc["veri"], []
    gx, gy = veri["dis"]
    dis = [p["rect"] for p in veri["panels"] if p["duvar"] == "dis"]
    dolu = dis + [p["rect"] for p in veri["posts"] if not p.get("ic")]
    for p in olc["parcalar"]:
        dik = [g for g in p["govde"] if g[7] - g[4] > 100] if p["ad"].startswith("İniş borusu") else []
        if not dik:
            continue
        g = max(dik, key=lambda g: g[7] - g[4])
        c, uclar, gorulen = ((g[3] + g[6]) / 2 + gx / 2, gy / 2 - (g[5] + g[8]) / 2), [], set()
        for r0 in dis:
            e = 0 if r0[2] - r0[0] > r0[3] - r0[1] else 1
            b = 1 - e
            b0, b1 = r0[b], r0[2 + b]
            uzak = max(b0 - c[b], c[b] - b1)
            if (e, round(b0, 1), round(b1, 1)) in gorulen or not 0 < uzak <= BORU_DUVAR_PAYI:
                continue
            gorulen.add((e, round(b0, 1), round(b1, 1)))
            bantta = lambda r: min(r[2 + b], b1) - max(r[b], b0) >= min(b1 - b0, r[2 + b] - r[b]) - 0.05   # noqa: E731
            tasmaz = lambda r: r[b] >= b0 - 0.05 if c[b] < b0 else r[2 + b] <= b1 + 0.05                  # noqa: E731  borunun yanına taşmayan
            orter = lambda r: r[b] < b0 - 0.5 <= r[2 + b] if c[b] < b0 else r[b] <= b1 + 0.5 < r[2 + b]   # noqa: E731  borunun baktığı yüzü örten
            kosu: list[list[float]] = []
            for a0, a1 in sorted((r[e], r[2 + e]) for r in dolu if bantta(r) and tasmaz(r)):
                if kosu and a0 <= kosu[-1][1] + 3:
                    kosu[-1][1] = max(kosu[-1][1], a1)
                else:
                    kosu.append([a0, a1])
            ortu = sorted((r[e], r[2 + e]) for r in dolu if orter(r))
            for lo, hi in kosu:
                x = lo
                for o0, o1 in ortu + [(hi, hi)]:
                    if o1 <= x or o0 > hi:
                        continue
                    if o0 > x and min(c[e] - x, o0 - c[e]) >= -yakin:
                        uclar.append((min(c[e] - x, o0 - c[e]), b1 - b0))
                    x = max(x, o1)
        out.append((p, uclar))
    return out


@sahne
@her_evde
def test_kose_inisi(olcum, i):
    """`kose_inisi` (Lokman, 2.12.2026 17:29:22 UTC: "köşeye yakın dereleri her zaman köşe direği hizasında indir bu kuraldır bir daha
    bozulmasın"): duvar boyunca inen boru ya köşe direğinin hizasındadır (ekseni duvar yüzünün ucundan en çok duvar kalınlığı kadar) ya da
    köşeye yakın değildir (uçtan `yakin_cm`'den uzak); arası boş kalır. Eski çizim boruyu uçtan 17 cm içeride indiriyordu."""
    ki, ev, farklar = P["kose_inisi"]["deger"], EV_ADI[i], []
    for p, uclar in _inis_uclari(olcum(i), ki["yakin_cm"]):
        if uclar and not any(abs(du) <= t + EPS or du > ki["yakin_cm"] for du, t in uclar):
            du, t = min(uclar, key=lambda u: (u[0] < 0, abs(u[0])))   # borunun önünde durduğu duvar (uzaklık artı) önce
            farklar.append(("kose_inisi", ev, f"{p['ad']} (adım {p['adim']})", f"boru köşe direğinin hizasında (duvarın ucundan en çok {_f(t)} cm) ya da uçtan {_f(ki['yakin_cm'])} cm'den uzak",
                            f"duvarın ucundan {_f(du)} cm"))
    assert not farklar, _rapor(farklar)


def _kapi_bosluklari(veri: dict) -> list[dict]:
    """İç kapı boşlukları: pano, duvar ekseni, boşluğun iki ucu ve üstü, duvar kalınlığı, kanadın açıldığı taraf (+1 | -1; kanat yoksa 0)."""
    out = []
    for pn in veri["panels"]:
        for op in pn["ops"] if pn.get("ops") and len(pn["ops"]) > 1 else ([pn["op"]] if pn.get("op") else []):
            if op.get("kind") != "door":
                continue
            yatay = pn["o"] == "h"
            cc = (pn["rect"][1] + pn["rect"][3]) / 2 if yatay else (pn["rect"][0] + pn["rect"][2]) / 2
            kanat = [d for d in veri["doors"] if abs(d["hinge"][1 if yatay else 0] - cc) < 0.6 and min(abs(d["hinge"][0 if yatay else 1] - op["a0"]), abs(d["hinge"][0 if yatay else 1] - op["a1"])) < 0.6]
            yn = (1 if kanat[0]["open"][1 if yatay else 0] > 0 else -1) if len(kanat) == 1 else 0
            out.append({"pano": pn["id"], "yatay": yatay, "cc": cc, "a0": op["a0"], "a1": op["a1"], "ust": op["top"], "t": pn["t"], "yn": yn, "kanat": kanat[0] if len(kanat) == 1 else None})
    return out


def _duvar_kutusu(veri: dict, b: dict, k: list) -> tuple[float, float, float, float, float, float]:
    """Dünya kutusu → kapı boşluğunun duvarına göre (boyunca a0, a1; eksenden kademe tarafına w0, w1; yükseklik h0, h1)."""
    x0, y0, x1, y1 = _plan(veri, k)
    (a0, a1), (c0, c1) = ((x0, x1), (y0, y1)) if b["yatay"] else ((y0, y1), (x0, x1))
    w = sorted(((c0 - b["cc"]) * (b["yn"] or 1), (c1 - b["cc"]) * (b["yn"] or 1)))
    return a0, a1, w[0], w[1], k[1], k[4]


@sahne
@her_evde
def test_kapi_kasasi(olcum, i):
    """`kapi_kasasi` (Lokman, 3.12.2026 20:44:03 UTC, eskize: "evet tam öyle"): iç kapının kasası sac malzeme dosyasındaki kesitle çizilir ve pano ucunu sarar.
    Her kapı boşluğunun iki dikmesinde kesitin parçaları sahneden ölçülür: kademe, bini, alın (duvara göre 67 ya da 110 mm), iki kol, iki dudak, 100'lükte iki ezme.
    Kademe kapının açıldığı taraftadır; kanat kademenin içindedir ve bine dayanır. Kasa alt çerçeveye, H'ya ve çektirme U'suna girmez."""
    kk, ev, farklar, olc = P["kapi_kasasi"]["deger"], EV_ADI[i], [], olcum(i)
    veri = olc["veri"]
    t, kd, bn, dd = kk["sac_mm"] / 10, kk["kademe_mm"] / 10, kk["bini_mm"] / 10, kk["dudak_mm"] / 10
    kisa, uzun, ezme, kanat_t = kk["kol_kisa_mm"] / 10, kk["kol_uzun_mm"] / 10, kk["ezme_100_mm"] / 10, kk["kanat_kalinligi_mm"] / 10
    panolar = [p for p in olc["parcalar"] if KASALI_PANO.search(p["ad"])]
    kanatlar = [p for p in olc["parcalar"] if p["ad"].startswith("Amerikan kapı")]
    komsular = [(p["ad"], g[3:9]) for p in olc["parcalar"] if H_ADI.search(p["ad"]) or p["ad"].endswith("alt çerçeve") or p["ad"].startswith("Çektirme U'su") for g in p["govde"]]
    for b in _kapi_bosluklari(veri):
        yer = f"pano {b['pano']} (kapı boşluğu {_f(b['a0'])}–{_f(b['a1'])})"
        if not b["yn"]:
            farklar.append(("kapi_kasasi", ev, yer, "boşluğun bir ucunda tek kanat menteşesi", "kanat bulunamadı"))
            continue
        alin = (kk["alin_60_mm"] if b["t"] <= 6 else kk["alin_100_mm"]) / 10
        yari, orta = (kd - t + alin) / 2, (b["a0"] + b["a1"]) / 2
        pano = [p for p in panolar if (lambda q: q[0] - EPS <= orta <= q[1] + EPS and q[2] < 0 < q[3])(_duvar_kutusu(veri, b, p["kutu"]))]
        if len(pano) != 1:
            farklar.append(("kapi_kasasi", ev, yer, "boşluğu taşıyan tek kasalı pano", f"{len(pano)} pano"))
            continue
        sac = [_duvar_kutusu(veri, b, g[3:9]) for g in pano[0]["govde"] if _yakin(g[0], t)]
        govde = [g[3:9] for g in pano[0]["govde"] if _yakin(g[0], t)]
        en = (min(q[2] for q in sac), max(q[3] for q in sac)) if sac else (0, 0)
        if not (_yakin(en[0], -yari) and _yakin(en[1], yari)):
            farklar.append(("kapi_kasasi", ev, yer, f"kasanın iki yüzü eksenden {_f(yari)} cm (en {_f(2 * yari)} cm)", f"{_f(en[0])} ve {_f(en[1])} cm"))
        u_arka = t - kisa   # kolların arka ucu: pano ucunun arkasında
        # alt: 0 → gövde yerden başlar · "kol" → yerden ya da (komşu alt çerçeve değiyorsa) kanadın üstünden · None → kendi alt çerçevesinin kanadının üstünden
        beklenen = [("kademe", 0, t, yari - kd, yari, 0, b["ust"]), ("bini", 0, bn, yari - kd, yari - kd + t, 0, b["ust"]), (f"alın {_f(alin * 10)} mm", bn - t, bn, -yari, yari - kd + t, 0, b["ust"]),
                    ("kısa kol", u_arka, t, yari - t, yari, "kol", b["ust"] - u_arka), ("uzun kol", bn - uzun, bn, -yari, -yari + t, "kol", b["ust"] - u_arka),
                    ("dudak (kademe tarafı)", u_arka, u_arka + dd, b["t"] / 2, b["t"] / 2 + t, None, b["ust"] - u_arka), ("dudak (öteki taraf)", u_arka, u_arka + dd, -b["t"] / 2 - t, -b["t"] / 2, None, b["ust"] - u_arka)]
        ezmeler = [("ezme (kademe tarafı)", u_arka + dd - ezme, u_arka + dd, b["t"] / 2 + t, b["t"] / 2 + 2 * t, None, b["ust"] - u_arka),
                   ("ezme (öteki taraf)", u_arka + dd - ezme, u_arka + dd, -b["t"] / 2 - 2 * t, -b["t"] / 2 - t, None, b["ust"] - u_arka)]
        for uc, yon, dikme in ((b["a0"], 1, "soldaki dikme"), (b["a1"], -1, "sağdaki dikme")):
            dik = [(*sorted((yon * (q[0] - uc), yon * (q[1] - uc))), q[2], q[3], q[4], q[5]) for q in sac if q[5] - q[4] > 50 and abs((q[0] + q[1]) / 2 - uc) < 8]
            for ad, u0, u1, w0, w1, h0, h1 in beklenen + (ezmeler if b["t"] > 6 else []):
                alt_tamam = lambda z: _yakin(z, ALT_KANAT) if h0 is None else _yakin(z, 0) or (h0 == "kol" and _yakin(z, ALT_KANAT))  # noqa: E731
                n = sum(1 for q in dik if all(_yakin(x, y) for x, y in zip(q[:4], (u0, u1, w0, w1))) and alt_tamam(q[4]) and _yakin(q[5], h1))
                if n != 1:
                    farklar.append(("kapi_kasasi", ev, f"{yer}, {dikme}", f"{ad}: pano ucundan {_f(u0)}…{_f(u1)} cm, eksenden {_f(w0)}…{_f(w1)} cm, üst {_f(h1)} cm; 1 gövde", f"{n} gövde"))
            if b["t"] <= 6:
                n = sum(1 for q in dik if _yakin(q[1] - q[0], ezme) and _yakin(abs(q[2] + q[3]) / 2, b["t"] / 2 + 1.5 * t))
                if n:
                    farklar.append(("kapi_kasasi", ev, f"{yer}, {dikme}", "60'lık kasada ezme yok", f"{n} gövde"))
        ust = [q for q in sac if _yakin(q[4], b["ust"] - bn) and _yakin(q[5], b["ust"] - bn + t) and _yakin(q[3] - q[2], alin) and _yakin(q[0], b["a0"] + bn) and _yakin(q[1], b["a1"] - bn)]
        if len(ust) != 1:
            farklar.append(("kapi_kasasi", ev, f"{yer}, üst parça", f"alın {_f(alin * 10)} mm, kapı boşluğunun üstünden {_f(bn)} cm aşağıda; 1 gövde", f"{len(ust)} gövde"))
        # kanat: kademenin içinde, bine dayanır
        mentese = b["kanat"]["hinge"]
        kn = []
        for p in kanatlar:
            g = max(p["govde"], key=lambda g: g[0] * g[1] * g[2])
            q = _duvar_kutusu(veri, b, g[3:9])
            if q[0] >= b["a0"] - EPS and q[1] <= b["a1"] + EPS and abs((q[2] + q[3]) / 2) < yari + kanat_t:
                kn.append((g, q))
        if len(kn) != 1:
            farklar.append(("kapi_kasasi", ev, yer, "boşlukta tek kapı kanadı", f"{len(kn)} kanat (menteşe {mentese})"))
        elif veri.get("ic_kapi_lamba"):   # BK-148 (D-255): lambalı kanat (Lokman, 19.12.2026 05:43:37 UTC, eskize: "bunu onaylıyorum"); yalnız `rehber.ic_kapi: "lambali"` yazan evde
            L = P["ic_kapi_kanadi"]["deger"]
            kl, lc, lk, bs, alt = (L[k] / 10 for k in ("kanat_kalinligi_mm", "lamba_cikinti_mm", "lamba_kalinligi_mm", "kasa_boslugu_mm", "alt_bosluk_mm"))
            g0, g1, gu = b["a0"] + t + bs, b["a1"] - t - bs, b["ust"] - t - bs
            kutular = [_duvar_kutusu(veri, b, x[3:9]) for x in next(p for p in kanatlar if any(x is kn[0][0] for x in p["govde"]))["govde"]]
            for ad, bek in (("gövde", (g0, g1, yari - kd + t + bs, yari + bs, alt, gu)), ("lamba", (g0 - lc, g1 + lc, yari + bs, yari + bs + lk, alt, gu + lc))):
                n = sum(1 for k in kutular if all(_yakin(x, y) for x, y in zip(k, bek)))
                if n != 1:
                    farklar.append(("ic_kapi_kanadi", ev, f"{yer}, kanat", f"{ad}: boyunca {_f(bek[0])}…{_f(bek[1])}, eksenden {_f(bek[2])}…{_f(bek[3])} cm, yerden {_f(bek[4])}…{_f(bek[5])} cm; 1 gövde", f"{n} gövde"))
            if not _yakin(lk + yari + bs - (yari - kd + t + bs), kl):
                farklar.append(("ic_kapi_kanadi", ev, f"{yer}, kanat", f"kalınlık {_f(kl)} cm", f"{_f(lk + kd - t)} cm"))
            # D-257 (Lokman, 19.12.2026 06:30:33 UTC, karttan: "Doğru, koda al ve mührü aç"): menteşeler, aynalı kol, kilit aynası
            adet, mb, mu, cap = L["mentese_adet"], L["mentese_boyu_mm"] / 10, L["mentese_uctan_mm"] / 10, L["mentese_capi_mm"] / 10
            ae, ab, ak, kb, ky, kx, le, lb = (L[k] / 10 for k in ("kol_aynasi_en_mm", "kol_aynasi_boy_mm", "kol_aynasi_kalinlik_mm", "kol_boyu_mm", "kol_yuksekligi_mm", "kol_kenardan_mm", "kilit_aynasi_en_mm", "kilit_aynasi_boy_mm"))
            boy, en, der = (lambda k: k[5] - k[4]), (lambda k: k[1] - k[0]), (lambda k: k[3] - k[2])
            ayak = sorted(k[4] for k in kutular if _yakin(boy(k), mb + 3) and _yakin(en(k), cap))               # menteşenin kasadaki yaprağı
            mafsal = [k for k in kutular if _yakin(en(k), cap) and _yakin(der(k), cap) and boy(k) < mb / 3]
            ayna = [k for k in kutular if _yakin(en(k), ae) and _yakin(boy(k), ab) and _yakin(der(k), ak)]
            kol = [k for k in kutular if _yakin(en(k), kb) and boy(k) < 3]
            kilit = [k for k in kutular if _yakin(boy(k), lb) and _yakin(der(k), le)]
            for ad, bek, cik in (("menteşe", f"{adet} menteşe: yaprak altı yerden {_f(alt + mu - 1.5)} ve {_f(gu + lc - mu - mb - 1.5)} cm; {3 * adet} mafsal", (len(ayak) == adet and len(mafsal) == 3 * adet and _yakin(ayak[0], alt + mu - 1.5) and _yakin(ayak[-1], gu + lc - mu - mb - 1.5), f"{len(ayak)} yaprak {[_f(a) for a in ayak]}, {len(mafsal)} mafsal")),
                                 ("kol aynası", f"iki yüzde {_f(ae)} × {_f(ab)} × {_f(ak)} cm; üstü yerden {_f(ky + 7)} cm; ekseni gövdenin kenarından {_f(kx)} cm", (len(ayna) == 2 and all(_yakin(k[5], ky + 7) and _yakin(min((k[0] + k[1]) / 2 - g0, g1 - (k[0] + k[1]) / 2), kx) for k in ayna), f"{len(ayna)} ayna {[[_f(x) for x in k] for k in ayna]}")),
                                 ("kol", f"iki yüzde {_f(kb)} cm; ekseni yerden {_f(ky)} cm", (len(kol) == 2 and all(_yakin((k[4] + k[5]) / 2, ky) for k in kol), f"{len(kol)} kol")),
                                 ("kilit aynası", f"gövdenin kenarında {_f(le)} × {_f(lb)} cm; 1 gövde", (len(kilit) == 1 and all(min(abs(k[0] - g0), abs(k[1] - g0), abs(k[0] - g1), abs(k[1] - g1)) < 0.2 for k in kilit), f"{len(kilit)} gövde"))):
                if not cik[0]:
                    farklar.append(("ic_kapi_kanadi", ev, f"{yer}, {ad}", bek, cik[1]))
        else:
            g, q = kn[0]
            if not (_yakin(g[0], kanat_t) and _yakin(q[2], yari - kd + t) and q[3] <= yari + EPS and q[0] >= b["a0"] + t - EPS and q[1] <= b["a1"] - t + EPS):
                farklar.append(("kapi_kasasi", ev, f"{yer}, kanat", f"kalınlık {_f(kanat_t)} cm; iç yüzü binde (eksenden {_f(yari - kd + t)} cm), dış yüzü kasanın içinde (en çok {_f(yari)} cm); iki kademenin arasında",
                                f"kalınlık {_f(g[0])} cm; eksenden {_f(q[2])}…{_f(q[3])} cm; boyunca {_f(q[0])}…{_f(q[1])}"))
        # kasa komşu sac parçalara girmez
        for k in govde:
            for ad, o in komsular:
                if all(min(k[j + 3], o[j + 3]) - max(k[j], o[j]) > EPS for j in range(3)):
                    farklar.append(("kapi_kasasi", ev, yer, f"kasa {ad} parçasına girmez", f"kasa kutusu {[round(x, 2) for x in k]} ↔ {[round(x, 2) for x in o]}"))
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_kose_diregi(olcum, i):
    """`kose_diregi` (Lokman, 4.12.2026 05:09:45 UTC: "geriye kalan tümünü mühendis çizimine uy"): köşe direği üç sactır. L dış köşeyi
    sarar: uzun kol duvar + `l_uzun_payi_mm`, kısa kol duvar + `l_kisa_payi_mm`. Z'nin gövdesi iki panonun arasındadır; kanatları
    `z_ust_kanat_mm` ve `z_alt_kanat_mm`. U'nun gövdesi içeri giren panonun ucundadır; iki kanadı `u_kanat_mm`.
    İki duvarın kalınlığı evin verisinden (`posts`). Sac malzeme dosyasında iki çizim vardır: iki duvarı da 100'lük ve iki duvarı da 60'lık
    köşe. 100'lük duvarın 60'lık duvarla yaptığı köşede aynı paylar oturumun okumasıdır (`kose_diregi.okuma`)."""
    kd, ev, farklar, n = P["kose_diregi"]["deger"], EV_ADI[i], [], 0
    s = kd["sac_mm"] / 10
    veri = olcum(i)["veri"]
    (gx, gy), kalan = veri["dis"], list(veri["posts"])   # sahne evin ortasına göre kurulur: x = plan x - en / 2, z = boy / 2 - plan y
    for p in olcum(i)["parcalar"]:
        if not KOSE_ADI.search(p["ad"]):
            continue
        n += 1
        ad, (cx, cz) = f"{p['ad']} (adım {p['adim']})", ((p["kutu"][0] + p["kutu"][3]) / 2 + gx / 2, gy / 2 - (p["kutu"][2] + p["kutu"][5]) / 2)
        uzak = lambda k: abs((k["rect"][0] + k["rect"][2]) / 2 - cx) + abs((k["rect"][1] + k["rect"][3]) / 2 - cz)   # noqa: E731,B023
        k = min(kalan, key=uzak, default=None)
        if k is None or uzak(k) > 8:
            farklar.append(("kose_diregi", ev, ad, "verideki bir köşe direğinin yerinde", f"planda x {_f(cx)}, y {_f(cz)}"))
            continue
        kalan.remove(k)
        x0, y0, x1, y1 = k["rect"]
        w, dep = (x1 - x0 if abs(k["db"][0]) else y1 - y0), (x1 - x0 if abs(k["dt"][0]) else y1 - y0)   # içeri giren ve biten duvarın kalınlığı
        boy = max(g[2] for g in p["govde"])
        ks = [(g[0], g[1]) for g in p["govde"] if _yakin(g[2], boy)]   # duvar boyundaki saclar; veranda kirişinin bağlantı levhası kısadır
        if len(ks) != 8:
            farklar.append(("kose_diregi", ev, ad, "8 sac: L 2, Z 3, U 3", f"{len(ks)} sac; kesitler {sorted(set(ks))}"))
        for yazi, t, en, adet in _birlestir([
                ("L uzun kolu", s, w + kd["l_uzun_payi_mm"] / 10 + s, 1), ("L kısa kolu", s, dep + kd["l_kisa_payi_mm"] / 10, 1), ("Z gövdesi", s, dep, 1),
                ("U gövdesi", s, w, 1), ("Z üst kanadı", s, kd["z_ust_kanat_mm"] / 10, 1), ("Z alt kanadı", s, kd["z_alt_kanat_mm"] / 10, 1),
                ("U kanadı", s, kd["u_kanat_mm"] / 10, 2)]):
            c = _say(ks, t, en)
            if c != adet:
                farklar.append(("kose_diregi", ev, ad, f"{yazi}: {adet} gövde, {_f(t)} × {_f(en)} cm", f"{c} gövde; kesitler {sorted(set(ks))}"))
    assert n, f"{ev}: köşe direği ölçülmedi"
    assert not kalan, f"{ev}: verideki {len(kalan)} köşe direği sahnede yok; ilk: {kalan[0]['rect']}"
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_asik(olcum, i):
    """`asik` (Lokman, 4.12.2026 05:09:45 UTC): evin her aşığı ve kubbe aşığı tek kesittir: taban `taban_mm`, yükseklik `yukseklik_mm`."""
    a, ev, farklar, n = P["asik"]["deger"], EV_ADI[i], [], 0
    taban, yuk = a["taban_mm"] / 10, a["yukseklik_mm"] / 10
    for p in olcum(i)["parcalar"]:
        if not p["ad"].startswith("Aşık (omega)"):
            continue
        n += 1
        g = p["govde"][0]
        # Taban ve yükseklik gövdenin kendi kutusundan ya da köşe noktalarından: ucu açılı kesilen aşıkta köşe noktalarından ölçüm sapar
        # (yükseklik 0,03 cm; oluklu kesitte taban 0,012 cm, 62 m² trapez evde 1 aşık; 4.12.2026).
        if len(p["govde"]) != 1 or min(abs(g[1] - taban), abs(g[10] - taban)) > EPS or min(abs(g[0] - yuk), abs(g[9] - yuk)) > 0.03:
            farklar.append(("asik", ev, f"{p['ad']} (adım {p['adim']}; {p.get('bu') or ''})", f"tek gövde, taban {_f(taban)} cm, yükseklik {_f(yuk)} cm",
                            f"{len(p['govde'])} gövde; kutu {g[:3]}, köşelerden {g[9:12]}"))
    assert n, f"{ev}: aşık ölçülmedi"
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_bas_makas_zsi(olcum, i):
    """`bas_makas_zsi` (Lokman, 4.12.2026 05:09:45 UTC; mühürlü konu M-17'nin yeni kesiti): üst kanat `ust_mm`, gövde `govde_mm`, tırnak
    `tirnak_mm`; tırnak gövdeyle `tirnak_govdeyle_derece` derece yapar (tırnağın Z'nin eksenlerindeki kutusundan)."""
    z, ev, farklar, n, s = P["bas_makas_zsi"]["deger"], EV_ADI[i], [], 0, OMEGA_SAC
    t, aci = z["tirnak_mm"] / 10, math.radians(z["tirnak_govdeyle_derece"])
    kutu = sorted((t * math.cos(aci) + s * math.sin(aci), t * math.sin(aci) + s * math.cos(aci)))
    for p in olcum(i)["parcalar"]:
        if p["ad"] != "Baş makas Z'si":
            continue
        n += 1
        ad, tirnak = f"{p['ad']} (adım {p['adim']}; {p.get('bu') or ''})", [g for g in p["govde"] if abs(g[9] - s) <= EGIK_SAC and _yakin(g[10], t)]
        sayim = (_serit_say(p, s, z["ust_mm"] / 10), _serit_say(p, s, z["govde_mm"] / 10), len(tirnak), len(p["govde"]))
        if sayim != (1, 1, 1, 3):
            farklar.append(("bas_makas_zsi", ev, ad, f"3 şerit: üst kanat {_f(z['ust_mm'] / 10)}, gövde {_f(z['govde_mm'] / 10)}, tırnak {_f(t)} cm",
                            f"üst {sayim[0]}, gövde {sayim[1]}, tırnak {sayim[2]}, toplam {sayim[3]}; köşelerden {[tuple(g[9:11]) for g in p['govde']]}"))
        elif not (_yakin(tirnak[0][0], kutu[0]) and _yakin(tirnak[0][1], kutu[1])):
            farklar.append(("bas_makas_zsi", ev, ad, f"tırnak gövdeyle {z['tirnak_govdeyle_derece']}°: kutusu {_f(kutu[0])} × {_f(kutu[1])} cm", f"{tirnak[0][0]} × {tirnak[0][1]} cm"))
    assert n, f"{ev}: baş makas Z'si ölçülmedi"
    farklar = _yeni(farklar)                             # D-183 madde 7: Lokman'ın kabul ettiği bilinen açık (37 m², 16 Aralık 2026 20:36:50 UTC)
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_alin_saci(olcum, i):
    """`alin_saci` (Lokman, 4.12.2026 05:08:50 UTC: "bunu 30 olacak şeklide çiz"; 05:09:45 UTC): her kalkan yüzünde iki parça çizilir.
    Alttaki parça: tırnak `tirnak_mm` ve saçak altı (saçak `sacak_cm`; sac tırnaktan alına `ALIN_SACAK_FARKI` kısa ölçülür).
    Üstteki parça: alın (düşey; `alin_mm`, çatının katmanına göre en çok `alin_payi_mm` ayrılır), üst kanat `ust_kanat_mm`, üst tırnak
    `ust_tirnak_mm`, tırnağın ucunda yarım sac kalınlığında `ust_tirnak_ezme_mm` ezme (Lokman, 4.12.2026 12:15:00 UTC). Sandviç panelde alın yalıtım kadar yüksektir (M-06; evin verisinden `kaplama.profil.yalitim`). Alın saçak altının
    altına inmez: 6 cm'lik eski iniş yok (alın beklenenden `alin_payi_mm`'den çok ayrılamaz). Köşede parçaya derenin ucunu örten ve
    saçak altını aşağı büken küçük gövdeler eklenir; onlar sayılmaz."""
    al, ev, farklar, n, s = P["alin_saci"]["deger"], EV_ADI[i], [], 0, OMEGA_SAC
    alin_cm = al["alin_mm"] / 10 + (olcum(i)["veri"]["kaplama"]["profil"].get("yalitim") or 0)
    for p in olcum(i)["parcalar"]:
        if p["ad"] != "Alın sacı":
            continue
        n += 1
        ad = f"{p['ad']} (adım {p['adim']}; {p.get('bu') or ''})"
        if "alın ve üst kıvrım" in (p.get("bu") or ""):
            alin = [g for g in p["govde"] if abs(g[9] - s) <= EGIK_SAC and abs(g[10] - alin_cm) <= al["alin_payi_mm"] / 10 + EPS and min(g[6] - g[3], g[8] - g[5]) <= s + EPS]
            sayim = (len(alin), _serit_say(p, s, al["ust_kanat_mm"] / 10), _serit_say(p, s, al["ust_tirnak_mm"] / 10))
            ezme = _serit_say(p, s / 2, al["ust_tirnak_ezme_mm"] / 10)
            if ezme != sayim[2]:   # her üst tırnağın ucunda bir ezme
                farklar.append(("alin_saci", ev, ad, f"her üst tırnağın ucunda {_f(al['ust_tirnak_ezme_mm'] / 10)} cm ezme ({sayim[2]} tırnak)", f"{ezme} ezme"))
            if not all(sayim):
                farklar.append(("alin_saci", ev, ad, f"alın {_f(alin_cm)} ± {_f(al['alin_payi_mm'] / 10)} cm (düşey), üst kanat {_f(al['ust_kanat_mm'] / 10)} cm, "
                                f"üst tırnak {_f(al['ust_tirnak_mm'] / 10)} cm", f"alın {sayim[0]}, üst kanat {sayim[1]}, üst tırnak {sayim[2]}; köşelerden {sorted({(g[9], g[10]) for g in p['govde']})[-6:]}"))
        else:
            sayim = (_serit_say(p, s, al["tirnak_mm"] / 10), _serit_say(p, s, al["sacak_cm"] - ALIN_SACAK_FARKI))
            if sayim != (1, 1):
                farklar.append(("alin_saci", ev, ad, f"tırnak {_f(al['tirnak_mm'] / 10)} cm ve saçak altı {_f(al['sacak_cm'] - ALIN_SACAK_FARKI)} cm, birer şerit",
                                f"tırnak {sayim[0]}, saçak altı {sayim[1]}; köşelerden {[tuple(g[9:12]) for g in p['govde']]}"))
    assert n, f"{ev}: alın sacı ölçülmedi"
    farklar = _yeni(farklar)
    assert not farklar, _rapor(farklar)


@sahne
@her_evde
def test_c_kapama(olcum, i):
    """`c_kapama` (Lokman, 4.12.2026 05:09:45 UTC): gövde aşık uçlarının önünde (`govde_mm`; çatıdan çıkar, en çok `govde_payi_mm` ayrılır),
    üstte ve altta `kanat_mm` kanat."""
    c, ev, farklar, n, s = P["c_kapama"]["deger"], EV_ADI[i], [], 0, OMEGA_SAC
    for p in olcum(i)["parcalar"]:
        if p["ad"] != "C kapama":
            continue
        n += 1
        sayim = (_serit_say(p, s, c["govde_mm"] / 10, c["govde_payi_mm"] / 10), _serit_say(p, s, c["kanat_mm"] / 10), len(p["govde"]))
        if sayim != (1, 2, 3):
            farklar.append(("c_kapama", ev, f"{p['ad']} (adım {p['adim']}; {p.get('bu') or ''})", f"3 şerit: gövde {_f(c['govde_mm'] / 10)} ± {_f(c['govde_payi_mm'] / 10)} cm, 2 kanat {_f(c['kanat_mm'] / 10)} cm",
                            f"gövde {sayim[0]}, kanat {sayim[1]}, toplam {sayim[2]}; köşelerden {[tuple(g[9:11]) for g in p['govde']]}"))
    assert not farklar, _rapor(farklar)   # parça her evde yoktur; sayım `test_her_aile_olculdu`'da


@sahne
@her_evde
def test_sacak_saci(olcum, i):
    """`sacak_saci` (Lokman, 4.12.2026 05:09:03 UTC: "saçak sacında çizime uy ama 30 cm olacak"): tırnak `tirnak_mm` aşağı (saçak altının
    üst yüzünden), saçak altı tırnaktan alına `sacak_cm`, alın (`alin_mm`; çatıdan çıkar, en çok `alin_payi_mm` ayrılır), kıvrım `kivrim_mm`,
    kıvrımın ucunda `ezme_mm` ezme. Kıvrım ve ezme yarım sac kalınlığında çizilir. Saçak altı ve tırnak baş makasın betopanında kesilir
    (Lokman, 26.10.2026): kalkan saçağında kalan uç parçasında (boyu saçaktan kısa) ikisi birlikte yoktur; öteki her parçada ikisi de vardır."""
    sc, ev, farklar, n, s = P["sacak_saci"]["deger"], EV_ADI[i], [], 0, OMEGA_SAC
    # BK-117 (D-212; Lokman, 6 Aralık 2026 05:45:19 UTC "OSB'nin üstünde kalmalı"; 06:29:02 UTC "Evet doğrusu bu"): OSB'li çatıda kıvrım OSB'nin
    # ve nem bariyerinin üstündedir; alın o katmanların kalınlığı kadar yüksektir (alın sacındaki yalıtım gibi).
    osb = (olcum(i)["veri"]["kaplama"].get("osb") or {}) if olcum(i)["veri"].get("d212") else {}   # şimdilik yalnız `rehber.surum: "D-212"` yazan evde (63 m²)
    alin_cm = sc["alin_mm"] / 10 + (osb.get("kal", 0) + osb.get("nem", 0) if osb else 0)
    for p in olcum(i)["parcalar"]:
        if p["ad"] != "Saçak sacı":
            continue
        n += 1
        sayim = (_serit_say(p, s, sc["tirnak_mm"] / 10 - s), _serit_say(p, s, sc["sacak_cm"] - s), _serit_say(p, s, alin_cm, sc["alin_payi_mm"] / 10),
                 _serit_say(p, s / 2, sc["kivrim_mm"] / 10), _serit_say(p, s / 2, sc["ezme_mm"] / 10))
        boy = re.search(r"· L ([\d,]+) cm", p.get("bu") or "")
        uc_parcasi = boy is not None and float(boy.group(1).replace(",", ".")) < sc["sacak_cm"] and not sayim[0] and not sayim[1]
        if not all(sayim[2:]) or not (all(sayim[:2]) or uc_parcasi):
            farklar.append(("sacak_saci", ev, f"{p['ad']} (adım {p['adim']}; {p.get('bu') or ''})",
                            f"tırnak {_f(sc['tirnak_mm'] / 10 - s)} (saçak altının altında), saçak altı {_f(sc['sacak_cm'] - s)} (alnın iç yüzüne), alın {_f(alin_cm)} ± "
                            f"{_f(sc['alin_payi_mm'] / 10)}, kıvrım {_f(sc['kivrim_mm'] / 10)}, ezme {_f(sc['ezme_mm'] / 10)} cm",
                            f"tırnak {sayim[0]}, saçak altı {sayim[1]}, alın {sayim[2]}, kıvrım {sayim[3]}, ezme {sayim[4]}; köşelerden {sorted({(g[9], g[10]) for g in p['govde']})}"))
    assert n, f"{ev}: saçak sacı ölçülmedi"
    assert not farklar, _rapor(farklar)


@sahne
@pytest.mark.parametrize("i", range(len(EVLER)), ids=EV_ADI)
def test_adim_yazilari_tablodan(i):
    """Saçak sacı ve alın sacı adımının yazısı kesiti kural tablosundan yazar (`sac_sozleri.py`): her evde aynı cümle, aynı sayı.
    62 m² evin onaylı yazısındaki eski cümleler de aynı işlevle çevrilir (`eski_yazi_degisimleri`)."""
    from araclar.paket.rehber import sac_sozleri as SS
    adim = {a["ad"]: a for a in _veri(i)["adimlar"] if a.get("ad")}
    sm = SS.sacak_saci_metni(P["sacak_saci"]["deger"]["sacak_cm"])
    sa, al = adim["Saçak sacı"], adim["Alın sacları"]
    assert sm["adim"].strip() in sa["p"], sa["p"]
    satir = {r[1]: r[2] for r in sa["rows"] if r[0] == "-"}
    assert satir.get("Profil") == sm["profil"] and satir.get("Sac") == sm["sac"], satir
    assert SS.alin_saci_ustu() in al["p"], al["p"]
    for eskiler in SS.eski_yazi_degisimleri().values():
        for eski, _yeni in eskiler:
            assert all(eski not in (a.get("p") or "") for a in adim.values()), eski


def test_her_aile_olculdu(olcum):
    """Parça adı değişirse ölçüm boş kalır ve testler boşuna yeşil olur: her aile en az şu kadar evde ölçülmüş olmalı."""
    aile = {"H": H_ADI.search, "kulaklı H": lambda ad: H_ADI.search(ad) and "kulaklı" in ad, "100'lük duvar omegası": lambda ad: ad == "100’lük duvar omegası",
            "iç duvar üstü omegası": lambda ad: ad.endswith("duvar omegası (iç duvar üstü)"), "100'lük iç duvar üstü omegası": lambda ad: ad == "100’lük duvar omegası (iç duvar üstü)",
            "saçak omegası": lambda ad: ad == "100’lük saçak omegası", "baş makas omegası": lambda ad: ad == "Baş makas omegası",
            "alt çerçeve": lambda ad: ad.endswith("alt çerçeve"), "çektirme U'su": lambda ad: ad.startswith("Çektirme U'su"),
            "120'lik pencere": lambda ad: ad.startswith("PVC pencere 120/"), "ters mahya": lambda ad: ad.startswith("Ters mahya"),
            "metal tahta": lambda ad: ad == "Metal tahta", "trapez sac mahyası": lambda ad: ad == "Trapez sac mahyası",
            "kasalı kapı panosu": KASALI_PANO.search, "100'lük kasalı kapı panosu": lambda ad: ad == "100'lük karkaslı + kasalı pano", "iç kapı kanadı": lambda ad: ad.startswith("Amerikan kapı"),
            "köşe direği": KOSE_ADI.search, "aşık": lambda ad: ad.startswith("Aşık (omega)"), "baş makas Z'si": lambda ad: ad == "Baş makas Z'si", "alın sacı": lambda ad: ad == "Alın sacı",
            "C kapama": lambda ad: ad == "C kapama", "saçak sacı": lambda ad: ad == "Saçak sacı",
            "3'lü H": lambda ad: ad.startswith("3'lü H"), "tavan omegası": TAVAN_OMEGASI_ADI.search}
    en_az = {"H": 13, "kulaklı H": 13, "100'lük duvar omegası": 12, "iç duvar üstü omegası": 12, "100'lük iç duvar üstü omegası": 2, "saçak omegası": 13,
             "baş makas omegası": 13, "alt çerçeve": 13, "çektirme U'su": 9, "120'lik pencere": 13,
             "ters mahya": 7, "metal tahta": 7, "trapez sac mahyası": 10, "kasalı kapı panosu": 13, "100'lük kasalı kapı panosu": 2, "iç kapı kanadı": 13,
             "köşe direği": 13, "aşık": 13, "baş makas Z'si": 13, "alın sacı": 13, "C kapama": 13, "saçak sacı": 13, "3'lü H": 13, "tavan omegası": 13}
    ev_sayisi = {a: sum(1 for i in range(len(EVLER)) if any(f(p["ad"]) for p in olcum(i)["parcalar"])) for a, f in aile.items()}
    assert len(EVLER) >= 13
    ev_sayisi["dereye giren trapez sac"], en_az["dereye giren trapez sac"] = sum(1 for i in range(len(EVLER)) if _dere_girisleri(olcum(i))), 10
    ev_sayisi["mahyada karşılaşan hadve"], en_az["mahyada karşılaşan hadve"] = sum(1 for i in range(len(EVLER)) if sum(1 for _a, _b, d in _karsilasanlar(_hadveler(olcum(i))) if d <= EPS) >= 20), 10
    ev_sayisi["köşe direği hizasında inen boru"], en_az["köşe direği hizasında inen boru"] = sum(
        1 for i in range(len(EVLER)) if any(abs(du) <= t + EPS for _p, uclar in _inis_uclari(olcum(i), P["kose_inisi"]["deger"]["yakin_cm"]) for du, t in uclar)), 12
    ev_sayisi["son levhadan çıkan parça"], en_az["son levhadan çıkan parça"] = sum(1 for i in range(len(EVLER)) if any(h["cikan"] for h in _hadveler(olcum(i)))), 10
    ev_sayisi["önünde cumba makası duran kalkan"], en_az["önünde cumba makası duran kalkan"] = sum(1 for i in range(len(EVLER)) if any(k.get("onde") for k in olcum(i)["veri"]["kalkan"])), 1
    ev_sayisi["ters mahya adım yazısı"], en_az["ters mahya adım yazısı"] = sum(1 for i in range(len(EVLER)) if _kapatir_yazilari(olcum(i)["veri"])), 6
    eksik = {a: (ev_sayisi[a], n) for a, n in en_az.items() if ev_sayisi[a] < n}
    assert not eksik, f"aile: (ölçülen ev, beklenen en az) {eksik}"
