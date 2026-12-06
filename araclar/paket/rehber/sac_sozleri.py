"""BK-109 (D-200) · Rehberde sac parçalarının adım ve kart yazıları: tek yerde, her çatı yolu ve 62 m² hedef örneği buradan okur.

Sayılar `kurallar/rehber/sac_parcalari.json`'dan. Yazılar Sade Teknik Türkçe ile (D-70): talimatta emir kipi, bir cümle bir iş.
Kaynak sözler kural dosyasının `kaynak` alanlarındadır (Lokman, 2 ve 3 Aralık 2026).
"""
from __future__ import annotations

import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[3]
KURAL = KOK / "kurallar" / "rehber" / "sac_parcalari.json"


def _s(n) -> str:
    """Şablonun `fmtc`'si: iki haneye yuvarlar, gereksiz sıfır yazmaz (125,5; 100)."""
    s = repr(round(n * 100) / 100)
    return (s[:-2] if s.endswith(".0") else s).replace(".", ",")


def parcalar() -> dict:
    return json.loads(KURAL.read_text(encoding="utf-8"))["parcalar"]


def asik_kesiti(ust: bool = True) -> str:
    """Aşığın kesit yazısı (kural tablosu `asik`): "96 × 35 mm, üst 35, sac 0,8 mm"."""
    a = parcalar()["asik"]["deger"]
    return (f"{a['taban_mm']:g} × {a['yukseklik_mm']:g} mm" + (f", üst {a['ust_mm']:g}" if ust else "")
            + f", sac {a['sac_mm']:g} mm".replace(".", ","))


def asik_ekseni() -> list:
    """Aşığın kesiti, sacın ekseni (cm): `sahne.js` › ASIK_EKSEN ile aynı hesap (1 mm'lik sacın yarısı kadar içeride)."""
    a, sac = parcalar()["asik"]["deger"], 0.1
    yuk = a["yukseklik_mm"] / 10
    return [(x / 10, sac / 2 + y / 10 * (1 - sac / yuk)) for x, y in a["kesit_mm"]]


def alin_metni() -> dict:
    """Alın sacının kart yazıları (kural tablosu `alin_saci`): 62 m² ve öteki evler aynı yazıyı okur."""
    a = parcalar()["alin_saci"]["deger"]
    t, uk, ut = _s(a["tirnak_mm"] / 10), _s(a["ust_kanat_mm"] / 10), _s(a["ust_tirnak_mm"] / 10)
    ue = _s(a["ust_tirnak_ezme_mm"])
    return {
        "alin": ("{h} cm: saçak altından kaplamanın kenar hadvesinin üstüne; saçak altının altına inmez; kenar boyunca tek biçim; "
                 "köşede ucu derenin biçiminde kesilir; ayrı alt uç parçası yok (sac malzeme dosyası; Lokman, 4.12.2026)"),
        "kaynak": "sac malzeme dosyasındaki kesit, saçak 30 cm (Lokman, 4.12.2026); yeri Lokman çizimleri (24.10.2026, 9.11.2026)",
        "profil": (f"tırnak {t} (baş makas Z'sine) → saçak altı (duvardan alına {a['sacak_cm']:g}) → alın → üst kanat {uk} "
                   f"(kenar hadvesinin üstünde) → tırnak {ut} (aşağı, {a['ust_tirnak_derece']:g}°; ucunda {ue} mm ezme)"),
    }


def sacak_saci_metni(sacak_cm: float) -> dict:
    """Saçak sacının adım cümleleri ve satırları (kural tablosu `sacak_saci`; sac malzeme dosyası; Lokman, 4.12.2026: "saçak sacında çizime uy
    ama 30 cm olacak"). Tırnağın yönü ve yeri yerleşim kuralından (`sacak_saci_yerlesimi`; Lokman çizimi, 28.11.2026): aşağı, dudağın içine."""
    d = parcalar()["sacak_saci"]["deger"]
    t, a, k, e = (_s(d[x] / 10) for x in ("tirnak_mm", "alin_mm", "kivrim_mm", "ezme_mm"))
    return {
        "adim": (f"{t} cm tırnağı aşağı kıvrıktır; saçak omegasının dudağının içine iner. Saçak altı {_s(sacak_cm)} cm, alın {a} cm, "
                 f"makasa doğru kıvrım {k} cm'dir. Kıvrımın ucunda {e} cm ezme vardır. "),
        "profil": f"{t} + {_s(sacak_cm)} + {a} + {k} + {e} cm",
        "sac": f"{_s(d['sac_mm'])} mm",
    }


def alin_saci_ustu() -> str:
    """Alın sacının üst ucunun adım cümlesi (kural tablosu `alin_saci`; sac malzeme dosyası; Lokman, 4.12.2026)."""
    a = parcalar()["alin_saci"]["deger"]
    return (f"üstte {_s(a['ust_kanat_mm'] / 10)} cm üst kanat kaplamanın kenar hadvesinin üstünden geçer, ucundaki "
            f"{_s(a['ust_tirnak_mm'] / 10)} cm tırnak aşağı iner")


def kose_yakin() -> float:
    """Köşeye yakın inişin eşiği (cm): duvarın ucundan en çok bu kadar içerideki iniş köşe direğinin hizasına alınır (`kose_inisi.yakin_cm`)."""
    return parcalar()["kose_inisi"]["deger"]["yakin_cm"]


def _in(ad: str) -> str:
    """Kaplama adının tamlayan hâli: trapez sacın, sandviç panelin."""
    k = ad.replace("I", "ı").replace("İ", "i").lower()
    return k + ("ın" if k.endswith("sac") else "in")


def sacak(trapez: bool, dere_var: bool) -> str:
    """Saçakta trapez sac derenin içine girer (`kaplama_sacak`)."""
    d = parcalar()["kaplama_sacak"]["deger"]
    return f"Saçakta sacın ucunu derenin içine {_s(d['en_az_cm'])}-{_s(d['en_cok_cm'])} cm uzatın (Lokman, 3.12.2026). " if trapez and dere_var else ""


def dizilim(trapez: bool, mahya_var: bool, onden: list[str], cikan: bool) -> str:
    """Trapez sacın dizilimi: aynı kalkandan, önden arkaya, son levhadan çıkan parça (`kaplama_dizilimi`). İkinci yöntem yalnız yazıda
    (Lokman, 3 Aralık 2026 05:32:35 UTC: "ama sen çizimde burayı düz yapsanda olur zaten alın sacının altında kalacak")."""
    k = parcalar()["kaplama_dizilimi"]["deger"]
    return ((" Mahyada buluşan yüzlerin levhalarını aynı kalkandan başlatın. Hadveler mahyada karşılaşır (Lokman, 3.12.2026)." if trapez and mahya_var else "") +
            (f" Önden arkaya dizilen yüzde ({', '.join(onden)}) levhaları ön uçtan başlatın; arkaya doğru dizin." if onden else "") +
            (" Son levhayı kalkanda kesin. Çıkan parçayı son levhanın üstüne koyun; hadvesi alın sacının altında kalır. "
             f"Son levha hadvesiz biterse sacı {_s(k['uzun_birakma_en_az_cm'])}-{_s(k['uzun_birakma_en_cok_cm'])} cm uzun kesin ve ucunu alın sacının içine yukarı kıvırın. "
             "Alın sacını üstten vidalayın." if cikan else ""))


CIKAN_MONTAJ = ("son levhanın üstüne, kalkan kenarına konur; hadvesi alın sacının altında kalır. Alın sacı üstüne kapatılır "
                "ve üstten vidalanır (Lokman, 3.12.2026)")


def ters_mahya_kapatir() -> str:
    """Ters mahyanın her yüzde kapattığı en (`ters_mahya.kanat_cm`); 3 Aralık 2026'ya kadar yazıda 20 cm yazardı."""
    return f"iki yüzde {_s(parcalar()['ters_mahya']['deger']['kanat_cm'])} cm kapatır. "


def ters_mahya(osb: bool) -> str:
    """Ters mahya adımının metal tahta cümleleri (`ters_mahya`, `metal_tahta`)."""
    t = parcalar()["ters_mahya"]["deger"]
    return (f"Ters mahyanın iki kenarında {_s(t['kivrim_yukari_cm'] * 10)} mm'lik kıvrım vardır. "
            "Her kenara bir metal tahta takın. Metal tahtanın ağzını aşağı çevirin, kenar kıvrımını örtün. "
            f"Metal tahtayı {'nem bariyerinin üstünden ' if osb else ''}aşıklara vidalayın. DİKKAT: Ters mahyanın içine vida atmayın.")


def vadi_kenari(kap_ad: str) -> str:
    """Kaplama adımının vadi kenarı cümleleri (`metal_tahta.trapez_tasma_cm`)."""
    m = parcalar()["metal_tahta"]["deger"]
    return (f" Vadi kenarında {_in(kap_ad)} ucunu metal tahtanın üstüne oturtun. Kaplama metal tahtadan vadiye "
            f"{_s(m['trapez_tasma_cm'])} cm taşar. Vidayı metal tahtaya atın; ters mahyanın içine vida atmayın.")


# Ters mahyanın kenarına gelen parça rehberde her yerde bu adla geçer; yükleme listesindeki satırın adı da budur (BK-111, D-204).
# Eski ad ve "(listede: …)" eki hiçbir yazıda yok (Lokman, 2 Aralık 2026 20:33:19 UTC; 4 Aralık 2026 14:06:40 UTC).
TAHTA_AD = "metal tahta"


def tahta_metni(liste: str, osb: bool, kap_ad: str = "Trapez sac") -> dict:
    """Ters mahyanın kesit yazısı ve metal tahtanın kart yazıları."""
    P = parcalar()
    t, m = P["ters_mahya"]["deger"], P["metal_tahta"]["deger"]
    kap = _in(kap_ad)
    kap = kap[:1].upper() + kap[1:]
    return {"kesit": (f"tek parça, iki kanat; her kanat {_s(t['kanat_cm'] * 10)} mm. Her kanadın dış kenarında kıvrım: {_s(t['kivrim_yukari_cm'] * 10)} mm yukarı, "
                      f"{_s(t['kivrim_ice_cm'] * 10)} mm içe (sac açılım dosyası; Lokman, 2.12.2026)"),
            "tahta_ad": "Metal tahta",
            "tahta_kesit": f"U kesit {_s(m['kanat_cm'] * 10)} / {_s(m['govde_cm'] * 10)} / {_s(m['kanat_cm'] * 10)} mm; ağzı aşağı bakar",
            "tahta_yer": "ters mahyanın kenar kıvrımının üstünde, dışa kayık (Lokman, 2.12.2026)",
            "tahta_montaj": (f"{'nem bariyerinin üstünden ' if osb else ''}aşıklara vidalanır. {kap} ucu metal tahtanın üstüne oturur, tahtadan vadiye "
                             f"{_s(m['trapez_tasma_cm'])} cm taşar. {kap} vidası metal tahtaya atılır"),
            "tahta_gorev": "ince ters mahyanın kenarını güçlendirir; ters mahyanın içine vida atılmaz",
            "tahta_liste": liste}


def eski_yazi_degisimleri() -> dict:
    """62 m² hedef örneğinin onaylı adım yazısında sac malzeme dosyasıyla değişen cümleler (Lokman, 4.12.2026): adım başlığı → [(eski, yeni)].
    Öteki evlerin yazısı aynı işlevlerden kurulur (`veri.py`); 62 m² evin yazısı `testler/paket/rehber62/metin.json`'dan gelir, burada çevrilir."""
    u, ayak = parcalar()["omega_uclari"]["deger"], _s(parcalar()["omega_uclari"]["deger"]["ayak_mm"] / 10)
    return {
        "Saçak, duvar ve baş makas omegası": [
            ("(içte 3 cm kanat ve ayak, dışta 3 cm kanat ve eğik dudak)",
             f"(içte 3 cm kanat ve {ayak} cm ayak, dışta 3 cm kanat ve {_s(u['sacak_dudagi_mm'] / 10)} cm eğik dudak)"),
            ("dışta baş makas betopanının gireceği 1 cm U yanak", f"dışta baş makas betopanının gireceği U yanak (U dıştan {_s(u['bas_makas_u_mm'])} mm)"),
            ("3 cm kulaklar", f"{ayak} cm kulaklar"),
        ],
        "Saçak sacı": [("3 cm tırnağı saçak omegasının üstüne, makasın altına girer; 30 cm saçak altı, 13 cm alın ve makasa doğru 10 cm kıvrım. ",
                        sacak_saci_metni(30)["adim"])],
        "Alın sacları": [("üstte trapezin kenar hadvesini kavrar", alin_saci_ustu())],
    }


TAVAN_OMEGASI_SACAKTA = "Saçak omegasının geldiği yere tavan omegası gelmez; tavanın kenarı saçak omegasının iç kulağına gelir."


def tavan_omegasi_sacakta(omega: list, omega_duvar: list, yuvarla=lambda v: v, turler=("sacak",)) -> tuple[list, int]:
    """Saçak omegasının geldiği yere 60'lık tavan omegası gelmez (kural tablosu `tavan_omegasi_sacakta`; Lokman, 4 Aralık 2026 14:44:47 UTC:
    "100'lük sacak sacının geldiği yere 60'lık omega gelmez zaten 100'lük saçak sacının iç tarafında kulak var"). Tavan omegası hattının saçak
    omegasının izine düşen kısmı çizilmez: tavanın kenarı saçak omegasının iç kulağına gelir. İz: omeganın sırtının yarısı + iç kulak. Taşan
    parça `kisa_parca_cm`'den kısaysa o da çizilmez. Döner: (çizilen hatlar, kısalan ya da kalkan hat sayısı). Dokunulmayan hat aynen döner."""
    p = parcalar()
    iz = p["duvar_omegasi_100"]["deger"]["ust_mm"] / 20 + p["omega_uclari"]["deger"]["ayak_mm"] / 10
    kisa = p["tavan_omegasi_sacakta"]["deger"]["kisa_parca_cm"]
    kalan, cikan = [], 0
    for o in omega:
        ust = sorted((s_["a0"], s_["a1"]) for s_ in omega_duvar if s_["tur"] in turler and (s_["o"] == "v") == (o["yon"] == "y")
                     and abs(s_["perp"] - o["konum"]) <= iz and min(s_["a1"], o["son"]) - max(s_["a0"], o["bas"]) > 0)
        if not ust:
            kalan.append(o)
            continue
        cikan += 1
        bas = o["bas"]
        for a0, a1 in ust + [(o["son"], o["son"])]:
            if min(a0, o["son"]) - bas >= kisa:
                kalan.append({**o, "bas": yuvarla(bas), "son": yuvarla(min(a0, o["son"])), "boy": yuvarla(min(a0, o["son"]) - bas)})
            bas = max(bas, a1)
    return kalan, cikan


INIS_ESKI = "boru köşe direği kaplamasının yanından kelepçeyle iner."
INIS_YENI = "boru kelepçeyle iner. Köşeye yakın inişi köşe direğinin hizasında indirin."
AGIZ_DIREK = "derenin köşe ucunda, borunun hizasında; kaz boynu duvara dik döner, boru köşe direğinin hizasında iner (Lokman, 2.12.2026)"


def mahya_bicimi(kanat: str, kapatir: str) -> str:
    """Trapez sac mahyasının kart yazısı (`trapez_mahya`); kanat ve kapatma yazıyla (cm)."""
    return (f"tek parça; sacla aynı 27/200 biçiminde presli; kanat {kanat} + {kanat} cm, boyu levhanın kapattığı kadar ({kapatir} cm). "
            "İki kanat tepede yuvarlak bükülür, keskin kırım yoktur; büküm yerinde pres kıvrımları vardır. "
            "Her hadvesi sacın hadvesinin üstüne oturur (Lokman, 10.11.2026 ve 2.12.2026)")


def kose_diregi_yapisi(lama_adet: int) -> str:
    """Özel açılı köşe direğinin kart yazısı (`kubbe_kose_diregi`)."""
    return f"açılı iki çektirme U'su; arkada {lama_adet} küçük lama iki U'yu kaynakla bağlar; içi boş (Lokman, 3.12.2026)"


def kose_kapamasi(binis_cm) -> str:
    """Özel açılı köşe direğinin kart yazısı (`kubbe_kose_kapamasi`)."""
    return f"iç kapama direği içten, dış kapama dıştan kapatır; her kapama iki panonun yüzüne {_s(binis_cm)} cm biner (Lokman, 3.12.2026)"
