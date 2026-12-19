"""İE-17 PR-2 köşe kırması ve kubbe (63 m², AP-24): rehberin şablonunda (`sahne.js`) yeri olmayan parçalar, "ek parça" olarak.

Şablonun çatısı beşik yüzlerini kurar; köşe kırmasının tek eğimli mahal çatısı ve kubbe onun dışındadır. Bu parçalar rehbere iki
kaynaktan, kendi geometrileriyle gelir; rehber kendi geometrisini kurmaz (D-28 madde 1):

- **Kart modelinden** (`<kod>_model.ifc`, motorun 3B modeli): mahalin çatısının makasları (kısa ve çapraz makas, MA-06, MA-07), aşıkları,
  kaplaması, deresi ve inişleri; kubbenin pencereleri ve çatısı. Parça IFC'deki üçgenleriyle (`ifc_ucgen`) sahneye gelir.
- **Orijinal üretim çizimlerinden** (Lokman, 24 Kasım 2026 07:35:17: "Montaj Rehberlerinde bundan sonra orjinal üretim çizimleri
  dursun"): kubbenin çelik karkas duvarları, üst bandı ve makasları FrameBuilder dosyalarından (`araclar/uretim/veri/kubbe.json`, BK-76).
  Her çerçeve motorun kubbesindeki yerine (pano, bant, makas) oturtulur; çerçevenin kendi ölçüsü değişmez.
- **Kubbede duvar duvardır** (BK-89, D-164; Lokman, 28 Kasım 2026 05:16–06:23 UTC): İş Emri `rehber.kubbe: "karkasli_pano"` yazarsa
  kubbenin dört parçası karkaslı panodur (üretim karkası, iki yüzünde 8 mm fibercement); aralarında kart modelinin dört özel açılı köşe
  direği ve listedeki iki kubbe üstü H; üstteki 50 cm'lik panonun iki alt köşesi sahada açılı kesilir; kubbe panolarının üstünde saçak
  omegası, tavanında alttan alçıpan; pencere üretim karkasının boşluğunda (alt kenar 13 cm). Anahtarsız İş Emri eski yoldan gider.
- **Karkaslı kubbede pencere ve çatı** (BK-95, D-176; Lokman, 28 Kasım 2026 10:42–16:13 UTC): kubbe penceresi öteki pencereler gibi
  çerçeve ve camla, "Kapı ve pencereler" adımında; kubbenin çatısı ana çatı gibi katman katman ve kendi adımlarında (makas, aşık, OSB,
  saçak sacı, membran ve shingle; `_kubbe_catisi`); saçak omegası dudaklı; saçak payı 17 cm, çatının ucu saçak sacının alnıyla aynı hizada.
  Çatı üretim makaslarının üstünü izler (`_kubbe_cati_olcusu`; Lokman, 28 Kasım 2026 20:42–21:13 UTC, eskiz r10): makasın saçak hizasını
  geçen ucu sahada açılı kesilir, aşık makasın ucuyla sıfırdır, saçak sacının alnı aşığı ve OSB'yi içine alır, kıvrım OSB'nin üstündedir.
- **Çatı makasları da üretim çizimlerinden** (Lokman, 26 Kasım 2026 05:38:00 UTC: "… makasları yeniden üret doğru yerleşimde gerçek
  üretilecek makaslar olacak"): evin üretim dosyası `uretim_makaslari.json`'da kayıtlıysa ana, cumba, kısa ve çapraz makaslar
  `araclar/uretim/` çerçevelerinden çizilir; şablon makası ve kart modelinin makas üçgenleri çizilmez. Makasın yeri ve sayısı Motor'un
  çatı tanımındandır (`uretim_makaslari`); çerçeve adı ↔ yer eşlemesi kayıtta.

Veri biçimi (`sahne.js` › Ek parçalar): her parça {adim, sira, ad, kod, satir, mat} ve geometri olarak `mesh` ({v: [x, y, z, …] cm,
f: [i, j, k, …]}, plan çerçevesi) ya da `cubuk` ([x0, y0, z0, x1, y1, z1, en, derinlik, nx, ny, nz]: p→q boyunca kutu, derinlik n yönünde;
üretim makasının çubuğunda dört sayı daha: ağız yönü, sac, sırttan eksene uzaklık, dudak → dudaklı C kesit).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from shapely.geometry import Polygon, box

from . import sac_sozleri as SS

KOK = Path(__file__).resolve().parents[3]
URETIM = KOK / "araclar" / "uretim" / "veri" / "kubbe.json"
MAKAS_KAYDI = Path(__file__).with_name("uretim_makaslari.json")
YERLESIM = KOK / "kurallar" / "yerlesim" / "prefabrik.json"


def ifc_ozellik(ifc_yolu: Path, desen: str) -> dict[str, dict]:
    """Kart modelinde adı desene uyan parçaların bütün özellik setleri, tek sözlükte: {ad: {anahtar: değer}}."""
    import ifcopenshell
    import ifcopenshell.util.element as ue

    f = ifcopenshell.open(str(ifc_yolu))
    out = {}
    for p in f.by_type("IfcProduct"):
        if re.match(desen, p.Name or ""):
            d = {}
            for v in ue.get_psets(p).values():
                d.update({k: x for k, x in v.items() if k != "id"})
            out[p.Name] = d
    return out


def ifc_ucgen(ifc_yolu: Path, adlar: set[str]) -> dict[str, dict]:
    """Kart modelindeki parçaların üçgenleri (cm, plan çerçevesi): {ad: {v: [...], f: [...]}}."""
    import ifcopenshell
    import ifcopenshell.geom
    import numpy as np

    f = ifcopenshell.open(str(ifc_yolu))
    st = ifcopenshell.geom.settings()
    st.set(st.USE_WORLD_COORDS, True)
    out = {}
    for p in f.by_type("IfcProduct"):
        if (p.Name or "") not in adlar:
            continue
        s = ifcopenshell.geom.create_shape(st, p)
        v = (np.array(s.geometry.verts).reshape(-1, 3) * 100).round(2)
        out[p.Name] = {"v": [float(x) for x in v.reshape(-1)], "f": [int(i) for i in s.geometry.faces]}
    return out


def _birlesik(parcalar: list[dict]) -> dict:
    """Birden çok üçgen kümesini tek kümeye toplar."""
    v, f = [], []
    for p in parcalar:
        n = len(v) // 3
        v += p["v"]
        f += [i + n for i in p["f"]]
    return {"v": v, "f": f}


def _kaydir(m: dict, dz: float, dx: float = 0.0) -> dict:
    """Üçgen kümesini düşeyde (`dz`) ve x boyunca (`dx`) kaydırır (cm)."""
    if not dz and not dx:
        return m
    return {"v": [round(x + (dz if i % 3 == 2 else dx if i % 3 == 0 else 0.0), 2) for i, x in enumerate(m["v"])], "f": m["f"]}


def mahal(ifc_yolu: Path, mahal_adlari: set[str], ls, makassiz: bool = False, dz: float = 0.0, yuzsuz: bool = False,
          dx: dict | None = None) -> tuple[list[dict], set[str]]:
    """Köşe kırmasının parçaları kart modelinden. Dönen: (ek parçalar, şablonun atlaması gereken IFC adları). `makassiz`: makaslar
    üretim çizimlerinden gelir (`uretim_makaslari`), kart modelinin makas üçgenleri çizilmez. `dz`: aşık, kaplama, dere ve inişin
    düşey kayması (cm): kart modeli üst başlığı 10 cm derin çizer ve çatı parçalarını onun üstüne koyar; rehberde makasın üstü (aşık
    oturma yüzü) saçak ucunda duvar üstü + 0,25 + topuktur. `yuzsuz`: mahalin çatısı şablonun yüzüdür (`girinti._mahal_yuzleri`); aşık ve
    kaplama oradan çizilir, kart modelinin aşık ve kaplama üçgenleri çizilmez (dere ve iniş yine kart modelinden). `dx`: mahal adı → x
    boyunca kayma (cm; `mahal_kaymalari`): dere ve iniş makasın saçak ucuyla birlikte kayar."""
    if not mahal_adlari:
        return [], set()
    OZ = ifc_ozellik(ifc_yolu, r"^(MAKAS_\d+|ASIK_\d+|CATI_\d+|DERE_\d+|INIS_\d+)$")
    mahalde = lambda o: (o.get("CatiParcasi") or o.get("Cati") or o.get("Duzlem")) in mahal_adlari   # noqa: E731
    makaslar = sorted(n for n, o in OZ.items() if n.startswith("MAKAS_") and mahalde(o))
    import ifcopenshell
    f = ifcopenshell.open(str(ifc_yolu))
    uyeler = {mk: sorted(p.Name for p in f.by_type("IfcProduct") if (p.Name or "").startswith(mk + "_")) for mk in makaslar}
    tek = {n for n, o in OZ.items() if not n.startswith("MAKAS_") and mahalde(o)}
    U = ifc_ucgen(ifc_yolu, tek | ({u for us in uyeler.values() for u in us} if not makassiz else set()))
    mahal_adi = lambda o: o.get("CatiParcasi") or o.get("Cati") or o.get("Duzlem")                 # noqa: E731
    U = {n: (_kaydir(m, dz, (dx or {}).get(mahal_adi(OZ[n]), 0.0)) if n in tek else m) for n, m in U.items()}
    ek, sira = [], 0
    for mk in ([] if makassiz else makaslar):
        o = OZ[mk]
        kalem = o.get("BOMKalem", mk)
        ek.append({"adim": "makas", "sira": 100 + sira, "ad": kalem.split(" · ")[0], "kod": o.get("KartKodu"), "mat": "truss",
                   "mesh": _birlesik([U[u] for u in uyeler[mk] if u in U]),
                   "satir": [["Bu parça", f"{kalem} ({mk})"], ["Liste", ls(kalem)],
                             ["Kaynak", "yer ve sayı çatı tanımından (çizim, liste ve 3B modelle aynı); geometri kart modelinden"]]})
        sira += 1
    for n in sorted(tek):
        if yuzsuz and n.startswith(("ASIK_", "CATI_")):
            continue
        o = OZ[n]
        cati = o.get("Cati") or o.get("Duzlem")
        if n.startswith("ASIK_"):
            ek.append({"adim": "asik", "sira": 300 + sira, "ad": "Aşık (omega)", "kod": o.get("KartKodu"), "mat": "asik", "mesh": U[n],
                       "satir": [["Bu parça", f"{cati} · {n}"], ["Liste", ls("Aşık")], ["Kaynak", "kart modeli"]]})
        elif n.startswith("CATI_"):
            ek.append({"adim": "kaplama", "sira": 300 + sira, "ad": "Trapez sac", "kod": None, "mat": "roof", "mesh": U[n], "osb": True,
                       "satir": [["Bu parça", f"{cati} · tek eğimli yüz"], ["Liste", ls(f"Trapez sac · {cati}")],
                                 ["Kaynak", "kart modelinin çatı yüzeyi; levhalar ayrı gösterilmedi"]]})
        elif n.startswith("DERE_"):
            ek.append({"adim": "dere", "sira": 300 + sira, "ad": "Metal dere", "kod": o.get("KartKodu"), "mat": "gutter", "mesh": U[n],
                       "satir": [["Bu parça", f"{cati} saçağı · {n}"], ["Liste", ls("Metal dere")], ["Kaynak", "kart modeli"]]})
        elif n.startswith("INIS_"):
            ek.append({"adim": "dere", "sira": 300 + sira, "ad": "Metal dere inişi", "kod": o.get("KartKodu"), "mat": "gutter", "mesh": U[n],
                       "satir": [["Bu parça", f"{cati} · {n}"], ["Liste", ls("Metal dere inişi aparatı")], ["Kaynak", "kart modeli"]]})
        sira += 1
    return ek, tek | set(makaslar)


# ---------- çatı makasları: orijinal üretim çizimleri ----------
BOY_PAYI = 0.2              # cm: üretim çerçevesinin alt başlığı ile Motor'un makas boyu arasında izin verilen fark
MAHAL_DZ = 0.25 - 10.0      # cm: kart modeli makasın üstünü (aşık oturma yüzü) saçak ucunda duvar üstü + 20'de çizer (10 cm topuk + 10 cm
                            # derin üst başlık); üretim makasında ve şablonda duvar üstü + 0,25 + 10 (topuk). Köşe kırmasının aşığı,
                            # kaplaması, deresi ve inişi bu kadar iner; aşık üretim makasının üst başlığına oturur
DAYANAK_PAYI = 2.5          # cm: veranda makasının son ana makasın yüzüne otururken ekseni boyunca en çok kayması (63 m²: 1,24 ve 1,6)
YARIK_ARASI = 8.0           # cm: kalkan betopanında iki kesim arasında makasın eninden (sırt 80 mm) dar şerit kalmaz; kesimler birleşir


def uretim_esleme(ie: dict) -> dict | None:
    """Evin üretim makas kaydı (`uretim_makaslari.json`, İş Emri numarasıyla), çerçeveleri ve çubuğun gerçek kesiti (`kesit`); kayıt
    yoksa None (şablon makası)."""
    tum = json.loads(MAKAS_KAYDI.read_text(encoding="utf-8"))
    kayit = tum["evler"].get(str(ie.get("is_emri_no")))
    if kayit is None:
        return None
    yol = KOK / kayit["uretim"]
    girdi = json.loads(yol.with_name("girdi.json").read_text(encoding="utf-8"))
    # D-157: çapraz makas Motor'un plan boyundan yüksek uçta `uc_payi_mm` kadar kısa üretilir (üretim girdisi tek kaynak)
    return dict(kayit, kesit=tum["kesit"], cerceveler={f["cerceve"]: f for f in json.loads(yol.read_text(encoding="utf-8"))},
                uc_payi={m["ad"]: float(m.get("uc_payi_mm", 0.0)) / 10 for m in girdi["makaslar"]})


def cati_anahtarlari(UM: dict, ie: dict, Hata=ValueError) -> None:
    """Evin kaydı çatı anahtarı istiyorsa (`cati_anahtarlari`) İş Emri onları yazmalıdır: üretim makaslarının onaylı yerleşimi o
    anahtarlarla kurulur (63 m²: kısa makaslar paftadaki yerlerde, aşık sıraları mahyadan). Aynı numaralı ama anahtarsız İş Emri'nde
    (onaylı teklifin r02'si) kısa makaslar eşit aralıkta kalır ve cumba makaslarını keser; rehber kurulmaz (`Hata`)."""
    k, c = UM.get("cati_anahtarlari") or {}, ie.get("cati") or {}
    mc = c.get("mahal_catilari") or []
    eksik = [a for a in k.get("cati", []) if a not in c] + [a for a in k.get("mahal_catilari", []) if not mc or any(a not in m for m in mc)]
    if eksik:
        raise Hata(f"bu evin rehberi çatı tanımında {', '.join(eksik)} yazan İş Emri'nden kurulur (üretim makaslarının onaylı "
                   "yerleşimi); bu İş Emri yazmıyor")


def _alt_baslik(fr: dict) -> float:
    """Çerçevenin alt başlığının boyu (cm): x = 0'dan başlayan, ekseni 27 mm'de yatay çubuk (`dis_olcu_mm` dış ölçüdür, boy değil)."""
    alt = [p for p in fr["parcalar"] if p["x1"] == 0 and p["y1"] == p["y2"] and abs(p["y1"] - p["kanat"] / 2) < 0.01]
    if len(alt) != 1:
        raise ValueError(f"{fr['cerceve']}: alt başlık bulunamadı ({len(alt)} aday)")
    return alt[0]["x2"] / 10


def _gercek_kesit(KS: dict, p: dict) -> dict:
    """Çubuğun gerçek kesiti (`uretim_makaslari.json` › `kesit`): kanat ve dudak, mm. Kayıtta olmayan kesitle rehber kurulmaz."""
    k = KS.get(f"{p['kesit']}{p['sirt']:g}")
    if k is None or p["yon"] not in ("LABEL_NRM", "LABEL_INV"):
        raise ValueError(f"üretim makası {p['ad']}: kesit {p['kesit']} {p['sirt']:g}, etiket {p['yon']}; rehber kayıtlı C kesiti ve iki etiket yönünü çizer")
    return k


def _uc_tasmasi(fr: dict, KS: dict, bastan: bool) -> float:
    """Çerçevenin yüksek ucunda çubukların alt başlığın ucundan taşması (cm, ≥ 0): `bastan` ise uç x = 0'dadır (kısa makas), değilse
    alt başlığın öteki ucundadır (çapraz makas). Çubuğun düzlemdeki dört köşesinden, gerçek kesitle: sırt eksenden `kanat / 2` (27 mm),
    ağız kenarı öteki yanda `gerçek kanat − kanat / 2` (18 mm); yan `_makas_cubuklari`'ndaki ağız yönüyle aynı. 63 m²'de taşan parça üst
    başlığın ağız köşesidir (kalıp: `araclar/uretim/makas.py` › `YUKSEK_UCU`)."""
    xs = []
    for p in fr["parcalar"]:
        k = _gercek_kesit(KS, p)
        dx, dy = p["x2"] - p["x1"], p["y2"] - p["y1"]
        L = math.hypot(dx, dy)
        wx, s = dy / L, (-1 if p["yon"] == "LABEL_NRM" else 1)                # w = (dy, −dx): eksenin sağı
        for a in (-s * p["kanat"] / 2, s * (k["kanat_mm"] - p["kanat"] / 2)):
            xs += [p["x1"] + wx * a, p["x2"] + wx * a]
    return max(0.0, -min(xs) if bastan else max(xs) - _alt_baslik(fr) * 10) / 10


def mahal_kaymalari(UM: dict, T: dict, kisa: dict[str, list[dict]], bas: float, Hata=ValueError) -> dict[str, float]:
    """Köşe kırmasının çatısı kısa makaslarıyla birlikte x boyunca ne kadar kayık durur (mahal adı → cm, işaretli; saçağa doğru).
    Motor kısa makasın yüksek ucunu duvar çizgisine koyar. Rehberde makas son ana makasın yüzüne üst başlığının ucuyla değer (Soru 14 ve
    Soru 16): yüz duvar çizgisinden `yarı sırt − bas` dışarıda (şablonun baş makası, 0,3 cm), üst başlığın ucu alt başlığı `_uc_tasmasi`
    kadar geçer (0,94 cm). Aşık makasın üst başlığına oturur; bu yüzden mahalin yüzü (aşık, OSB, kaplama), deresi ve inişi de o kadar
    kayar (`girinti._mahal_yuzleri`, `mahal`). `kisa`: mahal adı → Motor'un kısa makasları (`ifc_uret._kirma_mahal_makaslari`);
    `bas`: baş makasın duvar dış yüzünden konumu (`girinti.BAS`). `uretim_makaslari` aynı kaymayı kendi hesabıyla doğrular."""
    ana = next(q for q in T["parcalar"] if q["rol"] == "ana")
    out = {}
    for ad, ms in kisa.items():
        ks = set()
        for m, cer in zip(sorted(ms, key=lambda m: m["konum"]), UM["kisa"]):
            sacak, yuksek = m["ust"]
            if abs(yuksek[1] - sacak[1]) > 1e-6:
                raise Hata(f"üretim makası {cer}: kısa makas x boyunca uzanmıyor; mahal çatısının kayması yalnız x boyunca kuruldu")
            fr, yon = UM["cerceveler"][cer], (1.0 if sacak[0] > yuksek[0] else -1.0)
            kenar = min(ana["a"], key=lambda a: abs(a - yuksek[0]))
            konum = kenar + bas if kenar == ana["a"][0] else kenar - bas
            yuz = konum + yon * fr["parcalar"][0]["sirt"] / 20
            ks.add(round(yon * ((yuz - yuksek[0]) * yon + _uc_tasmasi(fr, UM["kesit"], True)), 3))
        if len(ks) != 1:
            raise Hata(f"{ad}: kısa makasların kayması tek değer değil ({sorted(ks)})")
        out[ad] = ks.pop()
    return out


def _makas_cubuklari(fr: dict, A, B, z0: float, KS: dict) -> list[list[float]]:
    """Üretim makasını plan doğrusu A→B üzerine oturtur: çerçevenin x = 0'ı A'da, alt yüzü `z0` kotunda, düzlemi düşey. Çubuk üretim
    dosyasının ekseninden (mm → cm) ve gerçek kesitle çizilir: dudaklı C; sırt (80) makasın düzlemine dik, iki kanat (45) düzlemde,
    dudak (10) kanat ucundan içe. Üretim dosyasının ekseni vida hattıdır: sırttan `kanat / 2` (dosyadaki 54'ün yarısı, 27 mm); sırt
    eksenin ağzın tersindeki yanında kalır, bu yüzden makasın dış ölçüsü değişmez. Sondaki dört sayı: ağzın yönü (şablonun enine ekseni
    `w = n × d` boyunca +1 ya da −1), sac kalınlığı, sırttan eksene uzaklık, dudak (cm). Ağız üretim dosyasının etiket yönünden
    (`araclar/uretim/islem.py` › `Parca`: LABEL_NRM'de ağız eksenin solunda, LABEL_INV'de sağında); çerçevede `w` eksenin sağıdır, bu
    yüzden NRM −1, INV +1."""
    (ax, ay), (bx, by) = A, B
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    out = []
    for p in fr["parcalar"]:
        k = _gercek_kesit(KS, p)
        x1, y1, x2, y2 = (p[k_] / 10 for k_ in ("x1", "y1", "x2", "y2"))
        P = (ax + ux * x1, ay + uy * x1, z0 + y1)
        Q = (ax + ux * x2, ay + uy * x2, z0 + y2)
        out.append([round(v, 2) for v in (*P, *Q, k["kanat_mm"] / 10, p["sirt"] / 10, -uy, ux, 0)] +
                   [-1 if p["yon"] == "LABEL_NRM" else 1, p["kalinlik"] / 10, p["kanat"] / 20, k["dudak_mm"] / 10])
    return out


def uretim_makaslari(UM: dict, makas: list[dict], mahal_makaslari: list[dict], z0: float, ls, Hata=ValueError,
                     kaymalar: dict | None = None) -> list[dict]:
    """Çatı makasları üretim çizimlerinden (ek parça, adım "makas"). `makas`: rehberin ana ve cumba makasları (`girinti.cati`; yer Motor'un
    çatı tanımından, baş makas ve iç uç makası rehberin kalkan hizasında); `mahal_makaslari`: köşe kırmasının kısa ve çapraz makasları
    (`motor.ifc_uret._kirma_mahal_makaslari`). Çerçeve adı kayıttaki sırayla eşlenir; sayı ya da alt başlık boyu Motor'unkiyle tutmazsa
    `Hata`. Çerçevenin x = 0'ı: beşik makasında ön saçak ucu, kısa makasta duvar (yüksek) ucu, çapraz makasta saçak köşesi
    (`araclar/uretim/makas.py`). Eşlenen her şablon makası `uretim` adını alır (`sahne.js` onu çizmez; yeri ve adı öteki parçalar için kalır)."""
    FR = UM["cerceveler"]
    ek = []

    def parca(ad, kod, kalem, A, B, yer, cati, sira):
        fr = FR[ad]
        L, Lf = math.hypot(B[0] - A[0], B[1] - A[1]), _alt_baslik(fr)
        pay = UM.get("uc_payi", {}).get(ad, 0.0)          # D-157: çerçeve A'dan (saçak köşesi) başlar, yüksek uçta `pay` kadar kısa biter
        if abs(L - Lf - pay) > BOY_PAYI:
            raise Hata(f"üretim makası {ad}: alt başlık {Lf * 10:g} mm + uç payı {pay * 10:g} mm, Motor'un makası {L * 10:g} mm")
        kesit = sorted({(p["kesit"], p["sirt"], _gercek_kesit(UM["kesit"], p)["kanat_mm"], _gercek_kesit(UM["kesit"], p)["dudak_mm"], p["kalinlik"])
                        for p in fr["parcalar"]})
        ek.append({"adim": "makas", "sira": sira, "ad": kalem.split(" · ")[0], "kod": kod, "mat": "truss", "uretim": ad,
                   "cubuk": _makas_cubuklari(fr, A, B, z0, UM["kesit"]),
                   "satir": [["Bu parça", f"{ad} · alt başlık {str(round(Lf * 10, 1)).replace('.', ',').removesuffix(',0')} mm · {fr['ozet']['cubuk']} çubuk"],
                             ["Yer", yer], ["Çatı", cati],
                             ["Profil", "; ".join(f"{k} kesit: sırt {s:g} mm, kanat {w:g} mm, dudak {u:g} mm, sac {str(t).replace('.', ',')} mm"
                                                  for k, s, w, u, t in kesit)],
                             ["Liste", ls(kalem)],
                             ["Kaynak", "orijinal üretim çizimi (çelik üretim dosyası); yer ve sayı çatı tanımından (çizim, liste ve 3B modelle aynı)"]]})

    for aile in ("ana", "cumba"):
        ms = sorted((m for m in makas if m["aile"] == aile), key=lambda m: m["konum"])
        if len(ms) != len(UM[aile]):
            raise Hata(f"üretim dosyasında {len(UM[aile])} {aile} makası, çatı tanımında {len(ms)}")
        for m, ad in zip(ms, UM[aile]):
            if m.get("yon") not in ("y", "x"):
                raise Hata("üretim makası yalnız y ya da x boyunca uzanan makasta kurulur (63 m², 71 m²)")
            cati = m["cati"]
            kalem = ("Makas (baş)" if m["rol"] == "bas" else "Makas (orta)") if aile == "ana" else "Cumba makası · " + cati.split(" beşiği")[0]
            yx = m["yon"] == "x"                  # 71 m²: makas x boyunca (A, B planda (bas, konum) → (son, konum))
            parca(ad, m.get("kod") or ("MA-01" if m["rol"] == "bas" else "MA-02"), kalem,
                  (m["bas"], m["konum"]) if yx else (m["konum"], m["bas"]), (m["son"], m["konum"]) if yx else (m["konum"], m["son"]),
                  f"{m['ad']} · {'y' if yx else 'x'} = {str(m['konum']).replace('.', ',')} cm ({'ön dış yüzden' if yx else 'sol dış yüzden'})", cati, len(ek))
            m["uretim"] = ad
    kisa = sorted((m for m in mahal_makaslari if m["rol"] == "kisa"), key=lambda m: m["konum"])
    capraz = [m for m in mahal_makaslari if m["rol"] != "kisa"]
    ana_x = [m["konum"] for m in makas if m["aile"] == "ana"]
    for ms, anahtar, kod in ((kisa, "kisa", "MA-06"), (capraz, "capraz", "MA-07")):
        if len(ms) != len(UM[anahtar]):
            raise Hata(f"üretim dosyasında {len(UM[anahtar])} {anahtar} makas, çatı tanımında {len(ms)}")
        for m, ad in zip(ms, UM[anahtar]):
            sacak, yuksek = m["ust"]                                              # [saçak ucu, yüksek uç]
            A, B = (yuksek, sacak) if anahtar == "kisa" else (sacak, yuksek)
            # Soru 14 (Lokman, 26 Kasım 2026 23:33:13 UTC kartı "B: Son ana makasa, paftadaki gibi"): veranda makası son ana makasın
            # yüzüne dayanır. Motor yüksek ucu duvar çizgisine koyar; rehberde ana makasın dış yüzü oradan `BAS_DIS` dışarıdadır.
            # Soru 16 (Lokman, 27 Kasım 2026 06:03:53 UTC kartı "A: Üretim dosyası aynı kalsın"): üretim dosyasında üst başlığın ucu
            # alt başlığın ucunu geçer (`_uc_tasmasi`; 63 m²: 0,94 ve 0,93 cm). Makas o kadar geride durur: ana makasa üst başlığın
            # ucuyla değer, alt başlığın ucu ile ana makas arasında boşluk kalır. Çerçeve ekseni boyunca kayar (boyu değişmez).
            fr, yari = FR[ad], FR[ad]["parcalar"][0]["sirt"] / 20
            yon = 1.0 if sacak[0] > yuksek[0] else -1.0                           # veranda ana makasın hangi yanında (x boyunca)
            if abs(yuksek[0] - sacak[0]) < 1.0:
                raise Hata(f"üretim makası {ad}: veranda makası x boyunca uzanmıyor; dayanak yüzü yalnız y boyunca uzanan ana makasta kuruldu")
            yuz = min(ana_x, key=lambda x: abs(x - yuksek[0])) + yon * yari       # son ana makasın verandaya bakan yüzü
            L = math.hypot(B[0] - A[0], B[1] - A[1])
            ux, uy = (B[0] - A[0]) / L, (B[1] - A[1]) / L
            tas = _uc_tasmasi(fr, UM["kesit"], anahtar == "kisa")
            if anahtar == "kisa":                                                 # x = −taşma (üst başlığın ucu) yüzde
                kay = (yuz - A[0]) / ux + tas
            else:                                                                 # x = alt başlık boyu + taşma; yüze yakın köşe yüzde
                kay = (yuz + yon * abs(uy) * yari - A[0]) / ux - _alt_baslik(fr) - tas
            if not -0.01 <= kay * (1 if anahtar == "kisa" else -1) <= DAYANAK_PAYI:
                raise Hata(f"üretim makası {ad}: son ana makasın yüzüne ({yuz:g}) {kay:.2f} cm kayma; beklenen 0–{DAYANAK_PAYI:g} cm")
            if anahtar == "kisa" and kaymalar is not None and abs(ux * kay - kaymalar.get(m["duzlemler"][0], 1e9)) > 0.005:
                raise Hata(f"üretim makası {ad}: kayma {ux * kay:.3f} cm, mahalin çatısı {kaymalar.get(m['duzlemler'][0])} cm kaydırıldı")
            A, B = (A[0] + ux * kay, A[1] + uy * kay), (B[0] + ux * kay, B[1] + uy * kay)
            yer = (f"y = {str(round(m['konum'], 2)).replace('.', ',')} cm (ön dış yüzden)" if anahtar == "kisa" else
                   "kırma hattı boyunca, saçak köşesinden duvara")
            parca(ad, kod, m["kalem"], A, B, yer, m["kalem"].split(" · ")[-1], 100 + len(ek))
            bosluk = f"{tas:.1f}".replace(".", ",")
            ek[-1]["satir"].insert(2, ["Dayanak", "Makas son ana makasa dayanır (paftadaki gibi). Üst başlığın ucu ana makasa değer. Alt başlık ile ana makas "
                                                  f"arasında {bosluk} cm boşluk kalır. Kalkan betopanı makasın geçtiği yerde kesilir."])
            ek[-1]["dayanak"] = {"yuz": round(yuz, 3), "yon": yon, "kayma": round(abs(kay), 3), "yari": yari, "tasma": round(tas, 3)}
    return ek


def sacak_hizasinda_kes(ekler: list[dict], duzlemler: list[tuple[float, float, float]]) -> list[dict]:
    """Veranda makaslarının saçak hizasını geçen ucu (BK-99, D-187). Lokman, 30 Kasım 2026 20:30:49 UTC, köşedeki çapraz makasın ucuna:
    "montajcı burayı açıyla düzelterek aşık hizasına alır yani bu şekilde olmaz yada, sığmazsa kubbe makaslarındaki gibi spirel ile
    keser". Makas son ana makasa dayandığı için (`uretim_makaslari`) saçak ucu saçak çizgisini geçer; rehberde o uç saçak hizasında
    kesik çizilir (`_sahada_kes`, kubbe makasındaki yöntem). `duzlemler`: saçak çizgilerinin düşey düzlemleri
    (`girinti._mahal_sacaklari`). Yalnız dayanaklı (kısa ve çapraz) makaslar kesilir. Çubukların ölçüsü ve sayısı değişmez; kesilen
    çubuğun kalan parçası ağ olarak gelir. Üretim dosyası değişmez. Kesilen makasa `sacak_kesimi` kaydı ve "Saha kesimi" satırı girer.
    Dönen: kesilen makaslar."""
    out = []
    for e in ekler:
        if not e.get("dayanak"):
            continue
        n = len(e["cubuk"])
        cubuk, M, pay = _sahada_kes(e["cubuk"], duzlemler)
        if not M:
            continue
        e["cubuk"], e["mesh"] = cubuk, M
        e["sacak_kesimi"] = {"cubuk": n, "kesilen_cubuk": n - len(cubuk), "kesim_cm": round(pay, 2)}
        e["satir"].insert(3, ["Saha kesimi", f"makasın ucu saçak hizasını en çok {pay:.1f} cm geçer".replace(".", ",") + ". Montajcı ucu açıyla "
                              "düzeltir, aşık hizasına alır; sığmazsa kubbe makasındaki gibi spiralle keser. Üretim dosyası değişmez."])
        out.append(e)
    return out


def kalkan_yariklari(ekler: list[dict], bet0: float, bet1: float) -> list[dict]:
    """Soru 14 (B): veranda makaslarının kalkan betopanından geçtiği yerler. `bet0`–`bet1`: betopanın iç ve dış yüzü (ana makasın yüzünden
    dışarı, cm). Dönen: [{"x": ana makasın yüzü, "s": [y0, y1] (plan, cm), "z": makasın o yerdeki üst kotu, "uretim": ad}]. Yer çubukların
    plandaki izinden (eksen ± sırt / 2), kot çubukların dosyadaki dış ölçüsünden (eksen ± 27 mm)."""
    from shapely.geometry import Polygon, box
    out = []
    for e in ekler:
        d = e.get("dayanak")
        if not d:
            continue
        x0, x1 = sorted((d["yuz"] + d["yon"] * bet0, d["yuz"] + d["yon"] * bet1))
        serit = box(x0, -1e6, x1, 1e6)
        ys, zs = [], []
        for c in e["cubuk"]:
            (px, py, pz), (qx, qy, qz) = c[0:3], c[3:6]
            Lp = math.hypot(qx - px, qy - py)
            Lt = math.dist((px, py, pz), (qx, qy, qz))
            nx, ny = c[8], c[9]                                                   # plan normali (sırt yönü)
            if Lp < 1e-6:                                                         # dikme: planda nokta; düzlemdeki eni eksen ± 2,7
                iz = Polygon([(px + sx * 2.7 * ny + sn * nx * d["yari"], py - sx * 2.7 * nx + sn * ny * d["yari"])
                              for sx, sn in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            else:
                tx, ty = (qx - px) / Lp, (qy - py) / Lp
                pay = 2.7 * abs(qz - pz) / Lt                                     # eğik çubuğun ucunda dış ölçünün plandaki taşması
                a, b = (px - tx * pay, py - ty * pay), (qx + tx * pay, qy + ty * pay)
                iz = Polygon([(a[0] - nx * d["yari"], a[1] - ny * d["yari"]), (b[0] - nx * d["yari"], b[1] - ny * d["yari"]),
                              (b[0] + nx * d["yari"], b[1] + ny * d["yari"]), (a[0] + nx * d["yari"], a[1] + ny * d["yari"])])
            kes = iz.intersection(serit)
            if kes.is_empty or kes.area < 1e-6:
                continue
            ys += [kes.bounds[1], kes.bounds[3]]
            kos = Lp / Lt if Lt > 1e-6 else 0.0                                   # çubuğun düşeyle değil yatayla açısının kosinüsü
            zs.append(max(pz, qz) + (2.7 * kos if Lp > 1e-6 else 0.0))
        if ys:
            out.append({"x": d["yuz"], "s": [round(min(ys), 2), round(max(ys), 2)], "z": round(max(zs), 2), "uretim": e["uretim"]})
    return out


# ---------- kubbe: orijinal üretim çizimleri ----------
EN, DER = 5.4, 8.0          # C 80 × 54: çerçevenin düzleminde 5,4 cm, duvarın içine doğru 8 cm (FrameBuilder dosyası, BK-76)


def _cerceve_cubuklari(fr: dict, A, B, z0: float, nrm, merkez: bool = True) -> list[list[float]]:
    """Üretim çerçevesini plan doğrusu A→B üzerine (yerel x A'dan B'ye, yerel y yukarı, taban `z0`) oturtur. Çerçeve doğrunun ortasına
    ortalanır (`merkez`); çubuklar eksenlerinden (mm → cm)."""
    (ax, ay), (bx, by) = A, B
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    W = fr["ozet"]["dis_olcu_mm"][0] / 10
    x_bas = (L - W) / 2 if merkez else 0.0
    out = []
    for p in fr["parcalar"]:
        x1, y1, x2, y2 = (p[k] / 10 for k in ("x1", "y1", "x2", "y2"))
        P = (ax + ux * (x_bas + x1), ay + uy * (x_bas + x1), z0 + y1)
        Q = (ax + ux * (x_bas + x2), ay + uy * (x_bas + x2), z0 + y2)
        out.append([round(v, 2) for v in (*P, *Q, EN, DER, *nrm)])
    return out


KAPLAMA, OMEGA_SAC = 0.8, 0.1                      # cm: karkaslı panonun iki yüzünde 8 mm fibercement (Lokman, 28.11.2026); omega sacı 1 mm
H_GOVDE = SS.parcalar()["h_direk"]["deger"]["govde_sac_cm"]   # cm: H'nın gövdesi 1 mm sac, iki panonun arasında (kural tablosu `h_direk`; `sahne.js` › D.hs)
H_SIRT, H_KANAT = 2.5, 0.2                         # cm: H'nın görünen sırtı ekin iki yanına 2,5, kanat 2 mm (`sahne.js` › D.hs çizimindeki `fl`, `HS`)
H_EZME = SS.parcalar()["h_direk"]["deger"]["ezme_mm"] / 10    # cm: H'nın tek kat kanadının ucundaki ezme (kural tablosu `h_direk`; `sahne.js` › D.hs `kanat`)
# cm: saçak omegasının uç ezmeleri (kural tablosu `duvar_omegasi_100`, `omega_uclari`; `sahne.js` › OM_EZME, DUDAK_EZME). Kubbe saçak omegası da aynı.
OMEGA_AYAK_EZME = SS.parcalar()["duvar_omegasi_100"]["deger"]["ezme_mm"] / 10
OMEGA_DUDAK_EZME = SS.parcalar()["omega_uclari"]["deger"]["sacak_dudagi_ezme_mm"] / 10
OMEGA_AYAK = SS.parcalar()["omega_uclari"]["deger"]["ayak_mm"] / 10             # cm: saçak omegasının içteki ayağı (`sahne.js` › OMG_AYAK)
OMEGA_DUDAK_BOY = SS.parcalar()["omega_uclari"]["deger"]["sacak_dudagi_mm"] / 10   # cm: saçak omegasının dudağının boyu (kart yazısı)
PENCERE_PAYI = 1.0                                 # cm: İş Emri'ndeki kubbe penceresi ile üretim karkasının boşluğu arasında izin verilen fark


def _prizma(M: dict, q, z0: float, z1: float) -> None:
    """Dört köşeli tabanı `q` (plan, sırayla) z0–z1 arasında yükseltir; üçgenleri `M`'ye ekler. Yüzler dışa bakar: taban saat yönünün
    tersine yazıldıysa köşe sırası çevrilir (`sahne.js` tek yüzlü malzeme kullanır; içe bakan yüz çizilmez)."""
    if sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4)) > 0:
        q = q[::-1]
    n0 = len(M["v"]) // 3
    for z in (z0, z1):
        for x, y in q:
            M["v"] += [round(x, 2), round(y, 2), round(z, 2)]
    for a, b, c, d in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        M["f"] += [n0 + a, n0 + b, n0 + c, n0 + a, n0 + c, n0 + d]


def _serit(M: dict, hat, uzak, t: float, z0: float, z1: float, bosluk: float = 0.0) -> None:
    """Bükülmüş sac şerit: plan çizgisi `hat` (noktalar) boyunca, `t` kalınlığında, `uzak` noktasından uzağa doğru kalınlaşır; z0–z1.
    Bükümlerde gönyeli (komşu iki kenarın ötelenmiş doğruları kesiştirilir). `bosluk`: şeridin iç yüzü çizgiden bu kadar uzakta başlar
    (altında başka bir sac varsa)."""
    nrm = []
    for (ax, ay), (bx, by) in zip(hat, hat[1:]):
        d = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / d, (bx - ax) / d
        if ((ax + bx) / 2 - uzak[0]) * nx + ((ay + by) / 2 - uzak[1]) * ny < 0:
            nx, ny = -nx, -ny
        nrm.append((nx, ny))
    def otele(e: float) -> list:
        o = [(hat[0][0] + nrm[0][0] * e, hat[0][1] + nrm[0][1] * e)]
        for i in range(1, len(hat) - 1):
            (n0x, n0y), (n1x, n1y) = nrm[i - 1], nrm[i]
            k = 1 + n0x * n1x + n0y * n1y                                       # aynı doğru üstündeyse 2; gönye: p + e (n0 + n1) / (1 + n0·n1)
            o.append((hat[i][0] + e * (n0x + n1x) / k, hat[i][1] + e * (n0y + n1y) / k))
        return o + [(hat[-1][0] + nrm[-1][0] * e, hat[-1][1] + nrm[-1][1] * e)]
    ic, dis = (otele(bosluk) if bosluk else list(hat)), otele(bosluk + t)
    for i in range(len(hat) - 1):
        _prizma(M, [ic[i], ic[i + 1], dis[i + 1], dis[i]], z0, z1)


def _kose_noktalari(q) -> tuple:
    """Özel açılı köşe direğinin taban çokgeninden (dört köşe, sırasız) S, A, C, B: S iki pano ucunun ortak köşesi, S–A ve S–B pano
    uçları (duvar kalınlığında), A–C ve B–C panoların yüz hizası (C'de kesişir)."""
    cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
    q = sorted(q, key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
    kenar = lambda i: math.hypot(q[(i + 1) % 4][0] - q[i][0], q[(i + 1) % 4][1] - q[i][1])   # noqa: E731
    s = max(range(4), key=lambda i: kenar(i) + kenar((i - 1) % 4))             # S: iki pano ucunun ortak köşesi (iki uzun kenar)
    return q[s], q[(s + 1) % 4], q[(s + 2) % 4], q[(s + 3) % 4]


def kose_diregi_govdesi(M: dict, q, olcu: dict, z0: float, z1: float) -> None:
    """Özel açılı köşe direğinin gövdesi (Lokman, 3 Aralık 2026 08:40:20 UTC: "açılı köyenin içi boş şöyle düşün 2 tane çektirme
    U'sunu açılı bir çekilde arkaya küçük 2 lama koyarak birbirine kaynatıyoruz"). İki çektirme U'su: her biri bir panonun ucunu sarar
    (taban pano ucunda, kanatlar panonun iki yüzünde; kanat ucunda içe ezme, sac malzeme dosyası › Çektirme U'su). İki tabanın arası
    boştur. Lamalar iki U'nun açık yandaki köşelerini (A, B) birleştirir. Ölçüler kural tablosundan (`kubbe_kose_diregi`)."""
    S, A, C, B = _kose_noktalari(q)
    sac, kan, ez = olcu["u_sac_cm"], olcu["u_kanat_cm"], olcu["u_ezme_cm"]
    def birim(p, r):                                                            # r'den p'ye birim vektör
        d = math.hypot(p[0] - r[0], p[1] - r[1])
        return ((p[0] - r[0]) / d, (p[1] - r[1]) / d)
    for U in (A, B):                                                            # U: bu panonun, S'nin karşısındaki köşesi
        d1, nS, nU = birim(U, C), birim(S, U), birim(U, S)                      # pano boyunca köşeden uzağa; iki yüzden dışa
        P = lambda p, n, k, e: (p[0] + n[0] * e + d1[0] * k, p[1] + n[1] * e + d1[1] * k)   # noqa: E731
        pano = ((S[0] + U[0]) / 2 + d1[0] * kan, (S[1] + U[1]) / 2 + d1[1] * kan)
        # kanat panonun yüzünden bir sac kalınlığı dışarıdadır: arası kanadın ucundaki ezmeyle dolar (H'nın tek kat kanadı gibi)
        _serit(M, [P(S, nS, kan, sac), P(S, nS, 0, sac), P(U, nU, 0, sac), P(U, nU, kan, sac)], pano, sac, z0, z1)
        for p, n in ((S, nS), (U, nU)):
            _prizma(M, [P(p, n, kan - ez, 0), P(p, n, kan, 0), P(p, n, kan, sac), P(p, n, kan - ez, sac)], z0, z1)
    en, uc = olcu["lama_en_cm"], olcu["lama_uctan_cm"]
    for zl in (z0 + uc, z1 - uc - en)[:olcu["lama_adet"]]:
        _serit(M, [A, B], C, olcu["lama_sac_cm"], zl, zl + en)


def kose_kapamalari(q, ic, binis: float, t: float) -> list[tuple[list, tuple, bool]]:
    """Özel açılı köşe direğinin iki kapaması (Lokman, 3 Aralık 2026 07:12:45 UTC: "kubbe panolarında iç kapama ve dış kapamalar var
    … açılı köye direğini içten ve dıştan kapatıyor"). `q`: direğin taban çokgeni (dört köşe, sırasız). İki kenarı pano uçlarıdır
    (duvar kalınlığında; ortak köşeleri S), öteki iki kenar panoların yüz hizasıdır (C'de kesişir). Bir kapama açık yanı A → C → B
    boyunca örter, öteki S köşesini; ikisi de iki panonun yüzüne `binis` kadar biner (H'nın yanağı gibi). `ic`: binanın içinde bir
    nokta (hangi kapamanın iç kapama olduğu ondan). Dönen: [(plan çizgisi, kalınlığın uzaklaştığı nokta, iç kapama mı)]."""
    S, A, C, B = _kose_noktalari(q)
    def ote(p, r):                                                              # p'den, r'den uzaklaşan yönde `binis` kadar
        d = math.hypot(p[0] - r[0], p[1] - r[1])
        return (p[0] + (p[0] - r[0]) / d * binis, p[1] + (p[1] - r[1]) / d * binis)
    A1, B1 = ote(A, C), ote(B, C)
    S1, S2 = (S[0] + A1[0] - A[0], S[1] + A1[1] - A[1]), (S[0] + B1[0] - B[0], S[1] + B1[1] - B[1])
    uz = lambda p: math.hypot(p[0] - ic[0], p[1] - ic[1])                       # noqa: E731
    acik_icte = uz(C) < uz(S)
    return [([A1, A, C, B, B1], S, acik_icte), ([S1, S, S2], C, not acik_icte)]


def _govde(M: dict, alt, ust) -> None:
    """Aynı sayıda köşesi olan iki çokgenin (3B noktalar, aynı sırayla) arasındaki gövdeyi `M`'ye ekler: eğik şerit, eğik ya da üçgen
    levha. Yüzler dışa bakar (işaretli hacim artı; `sahne.js` tek yüzlü malzeme kullanır, içe bakan yüz çizilmez)."""
    n, n0 = len(alt), len(M["v"]) // 3
    P = [tuple(round(c, 2) for c in q) for q in (*alt, *ust)]
    F = [t for i in range(1, n - 1) for t in ((0, i + 1, i), (n, n + i, n + i + 1))]
    F += [t for i in range(n) for j in [(i + 1) % n] for t in ((i, j, n + j), (i, n + j, n + i))]
    hacim = sum(P[a][0] * (P[b][1] * P[c][2] - P[b][2] * P[c][1]) - P[a][1] * (P[b][0] * P[c][2] - P[b][2] * P[c][0])
                + P[a][2] * (P[b][0] * P[c][1] - P[b][1] * P[c][0]) for a, b, c in F)
    if hacim < 0:
        F = [(a, c, b) for a, b, c in F]
    M["v"] += [c for q in P for c in q]
    M["f"] += [n0 + k for t in F for k in t]


KUTU_YUZLERI = ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0))


def _cubuk_koseleri(c) -> list[tuple[float, float, float]]:
    """Çubuğun sekiz köşesi (cm). Şablonun çizdiği kutuyla aynı (`sahne.js` › ekCubuk): eksen P→Q, eksene ve n'ye dik yönde `en`,
    n yönünde `derinlik`. İlk dört köşe P ucunda, son dört köşe Q ucunda, aynı sırayla."""
    x0, y0, z0, x1, y1, z1, en, der, nx, ny, nz = c[:11]
    L = math.dist((x0, y0, z0), (x1, y1, z1))
    d = ((x1 - x0) / L, (y1 - y0) / L, (z1 - z0) / L)
    s = nx * d[0] + ny * d[1] + nz * d[2]
    n = (nx - s * d[0], ny - s * d[1], nz - s * d[2])
    b = math.hypot(*n)
    n = (n[0] / b, n[1] / b, n[2] / b)
    w = (n[1] * d[2] - n[2] * d[1], n[2] * d[0] - n[0] * d[2], n[0] * d[1] - n[1] * d[0])
    return [(p[0] + sw * en / 2 * w[0] + sn * der / 2 * n[0], p[1] + sw * en / 2 * w[1] + sn * der / 2 * n[1], p[2] + sw * en / 2 * w[2] + sn * der / 2 * n[2])
            for p in ((x0, y0, z0), (x1, y1, z1)) for sw, sn in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


KESIM_PAYI = 0.05                                  # cm: düzlemi bundan az geçen çubuk kesilmiş sayılmaz (yuvarlama)


def _sahada_kes(cubuklar: list[list[float]], duzlemler) -> tuple[list[list[float]], dict | None, float]:
    """Makasın sahada kesilen ucu. Lokman, 28 Kasım 2026 20:58:49 UTC: "saçak 17 cm olduğu kesin montajcı roll form makinalarından
    çıkan makas standart bir formda çıktığı için sahada kendisi el işçiliği ile spirel ile açılı kesiyor".

    `duzlemler`: düşey kesim düzlemleri, planda (a, b, c): a·x + b·y ≤ c kalan yandır (a² + b² = 1). Bütünü kalan yanda olan çubuk
    çubuk olarak döner (üretim çizimindeki gibi). Düzlemi geçen çubuğun kalan parçası üçgen ağa girer: kutu düzlemle kesilir, kesit
    yüzü kapatılır, yüzler dışa bakar. Dönen: (kesilmeyen çubuklar, kesilenlerin ağı ya da None, düzlemi en çok geçen köşenin payı cm)."""
    kalan, M, en_cok = [], {"v": [], "f": []}, 0.0
    for c in cubuklar:
        K = _cubuk_koseleri(c)
        gecen = max(a * x + b * y - cc for x, y, _ in K for a, b, cc in duzlemler)
        if gecen <= KESIM_PAYI:
            kalan.append(c)
            continue
        en_cok = max(en_cok, gecen)
        yuzler = [[K[i] for i in f] for f in KUTU_YUZLERI]
        for a, b, cc in duzlemler:
            yeni, kesit = [], []
            for Y in yuzler:
                out = []
                for i, p in enumerate(Y):
                    q = Y[(i + 1) % len(Y)]
                    fp, fq = a * p[0] + b * p[1] - cc, a * q[0] + b * q[1] - cc
                    if fp <= 0:
                        out.append(p)
                    if (fp <= 0) != (fq <= 0):
                        t = fp / (fp - fq)
                        r = tuple(p[k] + t * (q[k] - p[k]) for k in range(3))
                        out.append(r)
                        kesit.append(r)
                if len(out) >= 3:
                    yeni.append(out)
            tek = sorted({tuple(round(v, 4) for v in r) for r in kesit})
            if len(tek) >= 3:                                                   # kesit yüzü: düzlemin içinde, merkezin çevresinde açı sırasıyla
                mx, my, mz = (sum(r[k] for r in tek) / len(tek) for k in range(3))
                yeni.append(sorted(tek, key=lambda r: math.atan2(r[2] - mz, (r[0] - mx) * -b + (r[1] - my) * a)))   # noqa: B023
            yuzler = yeni
        if not yuzler:
            raise ValueError("makas çubuğunun bütünü kesim düzleminin dışında kalıyor; makasın yeri saçak hizasına uymuyor")
        P = [r for Y in yuzler for r in Y]
        g = tuple(sum(r[k] for r in P) / len(P) for k in range(3))              # gövdenin içinde bir nokta: yüzün dışa bakan yanını bulmak için
        for Y in yuzler:
            n0 = len(M["v"]) // 3
            nrm = [sum((Y[i][(k + 1) % 3] - Y[(i + 1) % len(Y)][(k + 1) % 3]) * (Y[i][(k + 2) % 3] + Y[(i + 1) % len(Y)][(k + 2) % 3])
                       for i in range(len(Y))) for k in range(3)]               # Newell: çokgenin normali
            if sum(nrm[k] * (Y[0][k] - g[k]) for k in range(3)) < 0:
                Y = Y[::-1]
            M["v"] += [round(v, 2) for r in Y for v in r]
            M["f"] += [n0 + k for i in range(1, len(Y) - 1) for k in (0, i, i + 1)]
    return kalan, (M if M["f"] else None), en_cok


def _cerceve_dis_olcusu(fr: dict) -> tuple[float, float, float, float]:
    """Üretim çerçevesinin gerçek dış ölçüsü (cm; x0, x1, y0, y1): yatay ve düşey çubukların dış kenarı (eksen ± çubuğun yarı eni).
    Dosyanın `dis_olcu_mm`'si çubuk payını iki kez sayar (KUBBE-DUVAR-1: 862 × 2074; gerçek 808 × 2030)."""
    xs, ys = [], []
    for p in fr["parcalar"]:
        x1, y1, x2, y2 = (p[k] / 10 for k in ("x1", "y1", "x2", "y2"))
        if abs(y1 - y2) < 0.01:                                                 # yatay çubuk: boyu x'te, eni y'de
            xs += [x1, x2]
            ys += [y1 - EN / 2, y1 + EN / 2]
        elif abs(x1 - x2) < 0.01:                                               # düşey çubuk
            xs += [x1 - EN / 2, x1 + EN / 2]
            ys += [y1, y2]
    return min(xs), max(xs), min(ys), max(ys)


def _pencere_boslugu(fr: dict) -> tuple[float, float, float, float]:
    """Üretim çerçevesindeki pencere boşluğu (cm; x0, x1, alt, üst): içteki iki boy dikmesinin ve alt/üst kaydın iç kenarları."""
    dik = sorted({p["x1"] / 10 for p in fr["parcalar"] if abs(p["x1"] - p["x2"]) < 0.1 and abs(p["y2"] - p["y1"]) > 1500})
    yat = sorted({p["y1"] / 10 for p in fr["parcalar"] if abs(p["y1"] - p["y2"]) < 0.1 and 50 < p["y1"] < 1950 and abs(p["x2"] - p["x1"]) > 500})
    if len(dik) < 4 or len(yat) < 2:
        raise ValueError(f"{fr['dosya']}: pencere boşluğu okunamadı (boy dikmesi {len(dik)}, kayıt {len(yat)})")
    return dik[1] + EN / 2, dik[-2] - EN / 2, yat[0] + EN / 2, yat[-1] - EN / 2


def _kubbe_pano_yani(kb: dict, q: dict) -> str:
    """Kubbe panosunun yeri, Lokman'ın adlarıyla (dışarıdan kubbeye bakışla): sağdaki açılı, karşıdaki, soldaki açılı."""
    on = next(p for p in kb["panolar"] if p["tur"] == "on")
    sag = (-on["disari"][1], on["disari"][0])                                  # dışarıdan kubbeye bakanın sağı (plan)
    orta_ = lambda p: ((p["dis_kenar"][0][0] + p["dis_kenar"][1][0]) / 2, (p["dis_kenar"][0][1] + p["dis_kenar"][1][1]) / 2)   # noqa: E731
    return ("karşıdaki" if q["tur"] == "on" else
            "sağdaki açılı" if (orta_(q)[0] - orta_(on)[0]) * sag[0] + (orta_(q)[1] - orta_(on)[1]) * sag[1] > 0 else "soldaki açılı")


def kubbe_alt_cercevesi(kb: dict) -> list[dict]:
    """Kubbenin duvarlarının altındaki alt çerçeve (kural tablosu `kubbe_alt_cercevesi`). Lokman, 4 Aralık 2026 21:47:54 UTC: "1. Adım alt
    çerçeve kubbenin altınada geliyor"; eskize 21:54:45 UTC: "evet doğru".

    Her kubbe duvarının ekseninde bir parça. Komşu kubbe duvarıyla köşede açıortayda biter (açılı kesim); düz duvarda açıklığın kenarında
    ve duvarın iç yüzünde biter. Oda ile kubbe arasındaki açıklıkta alt çerçeve yoktur. Dönen kayıtlar `veri.kur`'un `alt` listesine
    girer: `o: "e"` (eksenli), `eksen` (plan, cm), `kes` (parçanın kaldığı yarı düzlemler: [nx, ny, c] → nx·x + ny·y ≥ c), `a1` hattın
    boyu. Kesiti öteki alt çerçevelerle aynı sayılarla `sahne.js` › Alt çerçeve çizer."""
    P = kb["panolar"]
    on = next(q for q in P if q["tur"] == "on")
    d = on["disari"]                                                           # düz duvarın dışarı yönü
    tau = (-d[1], d[0])                                                        # düz duvar boyunca
    x0, y0, x1, y1 = kb["taban"]
    T = abs(d[0]) * (x1 - x0) + abs(d[1]) * (y1 - y0)                          # duvarın kalınlığı
    M = ((x0 + x1) / 2, (y0 + y1) / 2)                                         # düz duvarın ekseninde, açıklığın ortası
    nokta = lambda q: (q["dis_kenar"][0][0] - q["disari"][0] * T / 2, q["dis_kenar"][0][1] - q["disari"][1] * T / 2)   # noqa: E731  duvarın ekseninde bir nokta
    yon = lambda q: (-q["disari"][1], q["disari"][0])                           # noqa: E731

    def kesis(p, u, r, v):
        det = u[0] * (-v[1]) - (-v[0]) * u[1]
        if abs(det) < 1e-9:
            raise ValueError("kubbenin alt çerçevesi: iki duvarın ekseni paralel, köşe bulunamadı")
        t = ((r[0] - p[0]) * (-v[1]) - (-v[0]) * (r[1] - p[1])) / det
        return (p[0] + u[0] * t, p[1] + u[1] * t)

    hat = [(M, tau)] + [(nokta(q), yon(q)) for q in P] + [(M, tau)]
    C = [kesis(*a, *b) for a, b in zip(hat, hat[1:])]                          # eksenlerin köşeleri: düz duvar, pano 0, pano 1, … düz duvar
    uclar = [tau[0] * x0 + tau[1] * y0, tau[0] * x1 + tau[1] * y1]             # açıklığın iki kenarı (düz duvar boyunca)
    out = []
    for i, q in enumerate(P):
        A, B = C[i], C[i + 1]
        orta = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
        kes = []
        for uc, komsu in ((A, P[i - 1] if i else None), (B, P[i + 1] if i < len(P) - 1 else None)):
            if komsu is None:                                                  # düz duvardaki uç: açıklığın kenarı ve duvarın iç yüzü
                e = min(uclar, key=lambda v: abs(v - (tau[0] * uc[0] + tau[1] * uc[1])))   # noqa: B023
                s = 1.0 if tau[0] * M[0] + tau[1] * M[1] >= e else -1.0
                kes.append([s * tau[0], s * tau[1], s * e])
                kes.append([d[0], d[1], d[0] * M[0] + d[1] * M[1] - T / 2])
            else:                                                              # komşu kubbe duvarıyla köşe: açıortay
                b = (q["disari"][0] + komsu["disari"][0], q["disari"][1] + komsu["disari"][1])
                bl = math.hypot(*b)
                if bl < 1e-6:
                    raise ValueError("kubbenin alt çerçevesi: komşu iki duvar aynı doğruda ters yönde")
                m = (-b[1] / bl, b[0] / bl)
                if m[0] * (orta[0] - uc[0]) + m[1] * (orta[1] - uc[1]) < 0:
                    m = (-m[0], -m[1])
                kes.append([m[0], m[1], m[0] * uc[0] + m[1] * uc[1]])
        out.append({"o": "e", "perp": 0, "t": round(T, 2), "a0": 0, "a1": round(math.dist(A, B), 1), "duvar": "dis",
                    "eksen": [[round(A[0], 3), round(A[1], 3)], [round(B[0], 3), round(B[1], 3)]],
                    "kes": [[round(k[0], 6), round(k[1], 6), round(k[2], 3)] for k in kes],
                    "yer": f"kubbe, {_kubbe_pano_yani(kb, q)} duvarın altı"})
    return out


def _kubbe_karkasli(HZ: dict, kb: dict, FR: dict, ls) -> tuple[list[dict], list[tuple]]:
    """Kubbenin duvar parçaları, karkaslı pano olarak (BK-89, D-164). Lokman, 28 Kasım 2026 (UTC): 05:16:18 "… bunların hepsi kaplı gelir
    yani çıplak çelik bırakılmaz bunlara karkaslı pano denir …"; 05:16:56 "… kubbede duvar duvardır"; 05:18:47 "çelik karkasları aynı
    duvar mantığındaki gibi 8 mm iç dış fibercement ile kaplıyoruz"; 05:45:38 "… KUBBE ÜSTÜ H 100*100*500 2 / ÖZEL AÇILI KÖŞE DİREĞİ +
    KAPAMASI 100*100*2330 aynı H'lar gibi kullanılıyor"; 05:48:38–05:53:37 saha kesimi (üstteki 251/50 parçanın köşeleri açılı kesilir,
    parça 3 cm iner, toplam 250; direkler ve açılı panolar kesilmez; alttan alçıpan); 06:08:55 "burada saçak omegası var …"; eskiz
    onayı 06:23:20 (kart "Onaylıyorum").

    Panonun yeri motorun kubbesinden (`panolar[].dis_kenar`: pano gövdesinin dış kenarı, direkten direğe); köşe direkleri kart
    modelinde aynı çokgenlerle kurulduğu için (`ifc_uret`) kaplama direğe tam değer. Üretim karkası gövdenin ortasına oturur ve
    gövdeden geniştir (63 m²: 80,8 ve 127,0 cm; gövde 79 ve 125,5 cm): karkasın uçları direğin içine 0,9 ve 0,75 cm girer (bilinen
    sınır, BK-89). Dönen: (ek parçalar, [(boşluğun alt kotu, pano ekseninin ortası, boşluğun yeri ve ölçüsü)] pencereler için).

    Yalnız sağ dış duvardaki kubbe için (63 m²): üstteki panonun kesimi ve omeganın uçları o duvara göre kurulur; başka cephede açık
    hata. İş Emri'ndeki kubbe penceresi karkasın boşluğuna uymuyorsa da açık hata (`PENCERE_PAYI`).

    Her parça `kubbe_anahtar` (pano0…2, bant, h0, h2) ve `merkez` taşır, üstteki pano `kubbe_olcu` da (oda adımının yazısı için):
    `veri.kur` kubbeyi odanın diziliminde art arda sıralar ve bu anahtarları veriden çıkarır."""
    if kb.get("cephe") != "sag":
        raise ValueError(f"karkaslı kubbe yalnız sağ dış duvardaki kubbe için kurulur; bu evde kubbenin cephesi: {kb.get('cephe')}")
    ek, pen_yeri = [], []
    Hk, Hd = kb["duvar_cm"], HZ["bina"]["duvar_h"]
    x0, y0, x1, y1 = kb["taban"]
    T = x1 - x0                                                                 # kubbe duvarının kalınlığı, motorun kubbesinden
    mm = lambda v: f"{v * 10:g}".replace(".", ",")                             # noqa: E731
    tam = lambda v: f"{round(v * 10):d}"                                       # noqa: E731  karkasın dış ölçüsü tam mm
    duvar_ad = {0: "KUBBE-DUVAR1", 1: "KUBBE-DUVAR2", 2: "KUBBE-DUVAR3"}       # yan 1, ön 2, yan 3 (`_kubbe_girdisi`)
    on = next(q for q in kb["panolar"] if q["tur"] == "on")
    sag = (-on["disari"][1], on["disari"][0])                                  # dışarıdan kubbeye bakanın sağı (plan)
    orta_ = lambda q: ((q["dis_kenar"][0][0] + q["dis_kenar"][1][0]) / 2, (q["dis_kenar"][0][1] + q["dis_kenar"][1][1]) / 2)   # noqa: E731
    yan = lambda q: _kubbe_pano_yani(kb, q)                                    # noqa: E731  Lokman'ın adlarıyla: sağdaki, karşıdaki, soldaki
    for i, q in enumerate(kb["panolar"]):
        fr = FR[duvar_ad[i]]
        (ax, ay), (bx, by) = q["dis_kenar"]
        dx, dy = q["disari"]
        L = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / L, (by - ay) / L
        gx0, gx1, gy0, gy1 = _cerceve_dis_olcusu(fr)
        b0, b1, s0, s1 = _pencere_boslugu(fr)
        if abs((gy1 - gy0) - Hk) > 0.05:
            raise ValueError(f"{fr['dosya']}: karkas {mm(gy1 - gy0)} mm yüksek, motorun kubbe duvarı {mm(Hk)} mm")
        pw = re.fullmatch(r"(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", q["pencere"])
        if not pw or abs(float(pw[1]) - (b1 - b0)) > PENCERE_PAYI or abs(float(pw[2]) - (s1 - s0)) > PENCERE_PAYI:
            raise ValueError(f"{fr['dosya']}: karkasın pencere boşluğu {mm(b1 - b0)} × {mm(s1 - s0)} mm, İş Emri'ndeki kubbe penceresi {q['pencere']} cm")
        kay = L / 2 - (gx0 + gx1) / 2                                           # karkas pano gövdesinin (direkten direğe) ortasında
        D = lambda s_: (ax + ux * s_, ay + uy * s_)                             # noqa: E731  dış yüzde kenar boyunca nokta
        A = (ax - dx * T / 2 + ux * kay, ay - dy * T / 2 + uy * kay)             # karkasın ekseni: duvarın ortası
        # kaplama: dış ve iç yüzde 8 mm levha, pano gövdesinin boyunca; pencere boşluğu karkastan
        M = {"v": [], "f": []}
        for t0, t1 in ((0.0, KAPLAMA), (T - KAPLAMA, T)):
            dort = lambda sa, sb: [(D(s_)[0] - dx * t, D(s_)[1] - dy * t) for s_, t in ((sa, t0), (sb, t0), (sb, t1), (sa, t1))]   # noqa: E731
            _prizma(M, dort(0.0, b0 + kay), 0, Hk)
            _prizma(M, dort(b1 + kay, L), 0, Hk)
            _prizma(M, dort(b0 + kay, b1 + kay), 0, s0)
            _prizma(M, dort(b0 + kay, b1 + kay), s1, Hk)
        orta = [round(D(L / 2)[0] - dx * T / 2, 2), round(D(L / 2)[1] - dy * T / 2, 2)]
        pen_yeri.append((s0, orta, {"bas": D(b0 + kay), "u": (ux, uy), "d": (dx, dy), "T": T, "en": b1 - b0, "z0": s0, "z1": s1,
                                    "yan": yan(q), "acilir": q["tur"] == "on"}))
        pen = q["pencere"].replace("x", "/")
        ek.append({"adim": "kubbe_duvar", "sira": i, "ad": f"Karkaslı özel pencere panosu ({pen}) · kubbe, {yan(q)}",
                   "kod": None, "mat": "steel", "cubuk": _cerceve_cubuklari(fr, A, (A[0] + ux, A[1] + uy), 0.0, [dx, dy, 0], merkez=False),
                   "kap": M, "kubbe_anahtar": f"pano{i}", "merkez": orta,
                   "satir": [["Bu parça", f"karkaslı pano · {fr['dosya'].removesuffix('.csv')} · karkas {tam(gx1 - gx0)} × {tam(gy1 - gy0)} mm"],
                             ["Yer", f"kubbede, dışarıdan bakınca {yan(q)} pano"],
                             ["Yapı", "çelik karkas, iki yüzünde 8 mm fibercement"],
                             ["Açıklık", f"pencere {pen}" + ("" if q["tur"] == "on" else " · sabit cam") + f" · alt kenar {mm(s0 / 10)} cm"],
                             ["Liste", ls(f"Karkaslı özel pencere panosu ({pen})")],
                             ["Kaynak", "karkas orijinal üretim çiziminden (FrameBuilder); yer motorun kubbesinden"]]})
    # üstteki 50 cm'lik pano: düz duvarda kubbenin tabanının üstünde. Kubbe panoları ve açılı köşe direkleri 203 cm, pano 50 cm (253):
    # usta panonun iki alt köşesini açılı keser, pano 3 cm iner, üstü duvar üstünde (250) kalır. Kesim planda açılı panonun iç yüzü boyunca.
    fr = FR["KUBBE-DUVAR4"]
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    gx0, gx1, gy0, gy1 = _cerceve_dis_olcusu(fr)
    z_bant = Hd - (gy1 - gy0)
    KES = Hk - z_bant
    if not 0 < KES < 10:
        raise ValueError(f"kubbenin üst panosu {mm(z_bant)} mm'den başlar, kubbe duvarı {mm(Hk)} mm; saha kesimi {mm(KES)} mm çıkar")
    k_ic = kb["ic"][0][1] - y0                                                  # kesimin boyu iç yüzde (açılı panonun iç yüzü düz duvarın iç yüzünde)
    M = {"v": [], "f": []}
    for a, b in ((x0, x0 + KAPLAMA), (x1 - KAPLAMA, x1)):
        _prizma(M, [(a, y0), (b, y0), (b, y1), (a, y1)], Hk, Hd)
        _prizma(M, [(a, y0 + k_ic + a - x0), (b, y0 + k_ic + b - x0), (b, y1 - k_ic - (b - x0)), (a, y1 - k_ic - (a - x0))], z_bant, Hk)
    yb0 = ym - (gx0 + gx1) / 2                                                  # karkas tabanın ortasında
    ek.append({"adim": "kubbe_duvar", "sira": 3, "ad": "Kubbe özel pano 100 × 2500 × 500 · karkaslı", "kod": None, "mat": "steel",
               "cubuk": _cerceve_cubuklari(fr, (xm, yb0), (xm, yb0 + 1), z_bant, [1, 0, 0], merkez=False), "kap": M,
               "kubbe_anahtar": "bant", "merkez": [xm, ym], "kubbe_olcu": {"kesim": KES, "pano": gy1 - gy0, "ust": Hd},
               "satir": [["Bu parça", f"karkaslı pano · KUBBE-DUVAR-4 · karkas {tam(gx1 - gx0)} × {tam(gy1 - gy0)} mm"],
                         ["Yapı", "çelik karkas, iki yüzünde 8 mm fibercement"],
                         ["Yer", f"düz duvarda kubbenin üstü; alt kenar {mm(z_bant / 10)} cm, üst kenar {mm(Hd / 10)} cm"],
                         ["Saha kesimi", f"iki alt köşe açılı kesilir: {mm(KES / 10)} cm yüksek, açılı panonun iç yüzü boyunca; "
                                         f"pano {mm(KES / 10)} cm aşağı oturur. Açılı köşe direği ve açılı pano kesilmez"],
                         ["Liste", ls("Kubbe özel pano")],
                         ["Kaynak", "karkas orijinal üretim çiziminden (FrameBuilder); karkas çizimde kesilmeden durur"]]})
    # kubbe üstü H: üstteki panonun iki ucunda, H gibi (ekin iki yanına sırt, iki yüzde kanat)
    for anahtar, yj in (("h0", y0), ("h2", y1)):
        Mh = {"v": [], "f": []}
        for f, yon in ((x0, -1), (x1, 1)):                                      # kanat: ekin bir yanında çift kat, öteki yanında tek kat + uçta ezme
            for u0, u1, b0, b1 in ((0, H_KANAT, yj, yj + H_SIRT), (H_KANAT - H_GOVDE, H_KANAT, yj - H_SIRT, yj),
                                   (0, H_KANAT - H_GOVDE, yj - H_SIRT, yj - H_SIRT + H_EZME)):
                a, b = sorted((f + yon * u0, f + yon * u1))
                _prizma(Mh, [(a, b0), (b, b0), (b, b1), (a, b1)], z_bant, Hd)
        _prizma(Mh, [(x0, yj - H_GOVDE / 2), (x1, yj - H_GOVDE / 2), (x1, yj + H_GOVDE / 2), (x0, yj + H_GOVDE / 2)], z_bant, Hd)   # gövde: panoların arasında
        ek.append({"adim": "kubbe_duvar", "sira": 3, "ad": "Kubbe üstü H 100 × 100 × 500", "kod": None, "mat": "steel", "mesh": Mh,
                   "kubbe_anahtar": anahtar, "merkez": [xm, yj],
                   "satir": [["Bu parça", f"üstteki {mm((gy1 - gy0) / 10)} cm'lik panonun ucunda; H gibi kullanılır"], ["Liste", ls("Kubbe üstü H")]]})
    # kubbe saçak omegası: üç kubbe panosunun üstünde, kubbe saçağı buna oturur. Kesit evin saçak omegasının ölçüleriyle (`sahne.js` ›
    # omega_duvar, `sacak`): üst duvar kalınlığınca, iki yanda 3 cm kanat, içte `OMEGA_AYAK` ayak (tavan alçıpanı ayağa alttan gelir); dış
    # kanadın ucunda yukarı ve dışa eğik dudak (`OMEGA_DUDAK`; saçak sacının tırnağı dudağın içine iner: Lokman'ın 28 Kasım 2026
    # 15:38:25 UTC çizimi, kart 16:05:32 "Doğru; uç alınla aynı hizada"). Uçları düz duvarın dış yüzünde biter; köşelerde gönyeli.
    Od, Oi = [tuple(p) for p in kb["dis"]], [tuple(p) for p in kb["ic"]]
    for uc, kom in ((0, 1), (3, 2)):
        k_ = (x1 - Oi[uc][0]) / (Oi[kom][0] - Oi[uc][0])
        Oi[uc] = (x1, Oi[uc][1] + (Oi[kom][1] - Oi[uc][1]) * k_)
    Pn = lambda j, t: (Od[j][0] + (Oi[j][0] - Od[j][0]) * t / T, Od[j][1] + (Oi[j][1] - Od[j][1]) * t / T)   # noqa: E731
    for j, q in enumerate(kb["panolar"]):
        Mo = {"v": [], "f": []}
        for t0, t1, za, zb in ((-OMEGA_SAC, T + OMEGA_SAC, Hk, Hk + OMEGA_SAC), (-OMEGA_SAC, 0.0, Hk - 3, Hk),
                               (T, T + OMEGA_SAC, Hk - 3, Hk), (T, T + OMEGA_AYAK, Hk - 3 - OMEGA_SAC, Hk - 3)):
            _prizma(Mo, [Pn(j, t0), Pn(j + 1, t0), Pn(j + 1, t1), Pn(j, t1)], za, zb)
        (d0, h0), (d1, h1) = OMEGA_DUDAK                                        # dudak: sacın ekseni (dışa, yukarı), kalınlığı eksene dik
        boy = math.hypot(d1 - d0, h1 - h0)
        nd, nh = -(h1 - h0) / boy * OMEGA_SAC / 2, (d1 - d0) / boy * OMEGA_SAC / 2
        kesit = [(d0 - nd, h0 - nh), (d1 - nd, h1 - nh), (d1 + nd, h1 + nh), (d0 + nd, h0 + nh)]
        _govde(Mo, *([(*Pn(u, -d_), Hk + h_) for d_, h_ in kesit] for u in (j, j + 1)))
        # ezmeler (`omega_uclari`; Lokman, 3.12.2026 21:31:07 UTC: "kubbe saçak omegasına ezme eklensin"): evin saçak omegasındaki gibi
        # ayağın ucunda üstte; dudağın ucunda içte (uç içe ve geri kıvrılır, dudağın iç yüzüne yatar)
        _prizma(Mo, [Pn(j, T + OMEGA_AYAK - OMEGA_AYAK_EZME), Pn(j + 1, T + OMEGA_AYAK - OMEGA_AYAK_EZME), Pn(j + 1, T + OMEGA_AYAK), Pn(j, T + OMEGA_AYAK)],
                Hk - 3, Hk - 3 + OMEGA_SAC)
        ud, uh = (d1 - d0) / boy, (h1 - h0) / boy
        e0, e1 = (d1 - ud * OMEGA_DUDAK_EZME + 2 * nd, h1 - uh * OMEGA_DUDAK_EZME + 2 * nh), (d1 + 2 * nd, h1 + 2 * nh)   # dudağın iç yüzünde (duvara bakan yüz)
        ezme = [(e0[0] - nd, e0[1] - nh), (e1[0] - nd, e1[1] - nh), (e1[0] + nd, e1[1] + nh), (e0[0] + nd, e0[1] + nh)]
        _govde(Mo, *([(*Pn(u, -d_), Hk + h_) for d_, h_ in ezme] for u in (j, j + 1)))
        ek.append({"adim": "omega", "sira": 200 + j, "ad": "Saçak omegası · kubbe", "kod": None, "mat": "frame", "mesh": Mo,
                   "satir": [["Bu parça", f"kubbede {yan(q)} panonun üstünde; kubbe saçağı buna oturur"],
                             ["Kesit", f"üst {mm(T / 10)} cm, iki yanda 3 cm kanat, içte {OMEGA_AYAK:g} cm ayak; dış kanadın ucunda yukarı ve dışa eğik {OMEGA_DUDAK_BOY:g} cm dudak; "
                                       f"ayağın ucunda {OMEGA_AYAK_EZME * 10:g} mm ezme, dudağın ucunda {OMEGA_DUDAK_EZME * 10:g} mm ezme; sac 1 mm"],
                             ["Liste", ls("Kubbe saçak omegası")]]})
    # kubbe tavanı: alttan alçıpan, üstteki panonun alt kenarında (saçak omegasının iç ayağının altı)
    Ma = {"v": [], "f": []}
    _prizma(Ma, [tuple(p) for p in kb["ic"]], z_bant - 1.35, z_bant - 0.1)
    ek.append({"adim": "alcipan", "sira": 300, "ad": "Kubbe tavanı alçıpanı", "kod": None, "mat": "alcipan", "mesh": Ma,
               "satir": [["Bu parça", "kubbenin içinde, alttan takılır; içeriden bakınca çatı görünmez"],
                         ["Yer", f"üstteki panonun alt kenarında ({mm(z_bant / 10)} cm); saçak omegasının iç ayağına alttan"],
                         ["Liste", ls("Kubbe tavanı alçıpanı")]]})
    return ek, pen_yeri


def kubbe(HZ: dict, ifc_yolu: Path, ls, karkasli: bool = False, sacak_saci_olcusu: str | None = None,
          on_penceresi_bina_kodu: bool = False) -> tuple[list[dict], set[str]]:
    """Kubbenin parçaları: duvar, bant ve makas üretim çizimlerinden; pencere ve çatı kart modelinden. Dönen: (ek parçalar, motorun
    kubbe parçalarından şablonun çizmediği adlar (bilgi)).

    `karkasli` (İş Emri `rehber.kubbe: "karkasli_pano"`; BK-89, D-164): duvar parçaları karkaslı pano, aralarında özel açılı köşe
    direği ve kubbe üstü H, üstte saçak omegası, tavanda alçıpan (`_kubbe_karkasli`); pencere karkasın boşluğunda, öteki pencereler
    gibi çerçeve ve camla, "Kapı ve pencereler" adımında (`_kubbe_penceresi`); çatı katman katman, kendi adımlarında (`_kubbe_catisi`;
    `sacak_saci_olcusu`: listedeki kubbe saçak sacı satırının ölçüsü, saçak payı ondan). Yazılmazsa eski yol."""
    KB = HZ.get("kubbeler") or []
    if not KB:
        return [], set()
    if len(KB) != 1:
        raise ValueError(f"{len(KB)} kubbe; üretim çizimleri tek kubbenin (63 m²)")
    kb = kb_gercek = KB[0]
    don = karkasli and kb.get("cephe") == "on"                                  # BK-116: ön cephedeki kubbe (Lokman, kart 6.12.2026 06:20:10 UTC)
    if don:
        kb = _kubbe_saga(kb)
    FR = {f["cerceve"]: f for f in json.loads(URETIM.read_text(encoding="utf-8"))}
    ek = []
    if karkasli:
        ek, PEN_YERI = _kubbe_karkasli(HZ, kb, FR, ls)
    else:
        H_DUVAR = FR["KUBBE-DUVAR1"]["ozet"]["dis_olcu_mm"][1] / 10
        # duvarlar: yan 1, ön 2, yan 3 — motorun kubbesindeki pano sırası (yan, ön, yan; `_kubbe_girdisi`)
        duvar_ad = {0: "KUBBE-DUVAR1", 1: "KUBBE-DUVAR2", 2: "KUBBE-DUVAR3"}
        for i, q in enumerate(kb["panolar"]):
            fr = FR[duvar_ad[i]]
            (ax, ay), (bx, by) = q["dis_kenar"]
            dx, dy = q["disari"]
            A, B = (ax - dx * 5, ay - dy * 5), (bx - dx * 5, by - dy * 5)          # duvarın ekseni: dış yüzden 5 cm içeride
            ek.append({"adim": "kubbe_duvar", "sira": i, "ad": f"Kubbe duvarı · {fr['dosya'].removesuffix('.csv')}", "kod": None, "mat": "steel",
                       "cubuk": _cerceve_cubuklari(fr, A, B, 0.0, [dx, dy, 0]),
                       "satir": [["Bu parça", f"{fr['dosya'].removesuffix('.csv')} · {fr['ozet']['dis_olcu_mm'][0]:g} × {fr['ozet']['dis_olcu_mm'][1]:g} mm · "
                                              f"{fr['ozet']['cubuk']} çubuk"],
                                 ["Profil", "C 80 × 54, 0,8 mm (üretim dosyası)"],
                                 ["Yer", f"kubbenin {'ön' if q['tur'] == 'on' else 'yan'} duvarı ({q['boy']:g} cm pano yerine)"],
                                 ["Kaynak", "orijinal üretim çizimi (FrameBuilder); yerleşim motorun kubbesinden"]]})
        # üst bant: düz duvarda kubbenin tabanının üstünde (motorun "Kubbe özel pano 100 × 2500 × 500" yeri)
        fr = FR["KUBBE-DUVAR4"]
        x0, y0, x1, y1 = kb["taban"]
        xm = (x0 + x1) / 2
        z_bant = HZ["bina"]["duvar_h"] - fr["ozet"]["dis_olcu_mm"][1] / 10
        ek.append({"adim": "kubbe_duvar", "sira": 3, "ad": "Kubbe üst bandı · KUBBE-DUVAR-4", "kod": None, "mat": "steel",
                   "cubuk": _cerceve_cubuklari(fr, (xm, y0), (xm, y1), z_bant, [1, 0, 0]),
                   "satir": [["Bu parça", f"KUBBE-DUVAR-4 · {fr['ozet']['dis_olcu_mm'][0]:g} × {fr['ozet']['dis_olcu_mm'][1]:g} mm"],
                             ["Yer", "düz duvarda kubbenin üstü; üstü duvar üstü kotunda (yer varsayım)"], ["Liste", ls("Kubbe özel pano")],
                             ["Kaynak", "orijinal üretim çizimi (FrameBuilder)"]]})
    # makaslar: biri düz duvar boyunca (KMK14), ikisi tepeden ön köşelere (KMK15, KMK16)
    CO = None
    if karkasli:                                                                # yer ve saha kesimi üretim makaslarının ölçüsünden (`_kubbe_cati_olcusu`)
        CO = _kubbe_cati_olcusu(kb, FR, kubbe_sacak_payi(sacak_saci_olcusu))
        ek += _kubbe_makaslari(FR, CO, ls)
    else:
        tx, ty = kb["tepe"]
        z_m = kb["sacak_kotu"] - 2.7
        fr = FR["KMK14"]
        L14 = fr["ozet"]["dis_olcu_mm"][0] / 10
        ek.append({"adim": "makas", "sira": 200, "ad": "Kubbe makası · K-MKS-14", "kod": None, "mat": "truss",
                   "cubuk": _cerceve_cubuklari(fr, (tx, ty - L14 / 2), (tx, ty + L14 / 2), z_m, [1, 0, 0]),
                   "satir": [["Bu parça", f"K-MKS-14 · {fr['ozet']['dis_olcu_mm'][0]:g} × {fr['ozet']['dis_olcu_mm'][1]:g} mm · {fr['ozet']['cubuk']} çubuk"],
                             ["Yer", "düz duvar boyunca, kubbenin tepesinde ortalı (yer varsayım)"], ["Liste", ls("Kubbe makası")],
                             ["Kaynak", "orijinal üretim çizimi (FrameBuilder)"]]})
        s0, s3 = kb["sacak"][1], kb["sacak"][2]                                     # saçağın iki ön köşesi
        for j, (ad, kose) in enumerate((("KMK15", s0), ("KMK16", s3))):
            fr = FR[ad]
            L = fr["ozet"]["dis_olcu_mm"][0] / 10
            dx, dy = kose[0] - tx, kose[1] - ty
            d = math.hypot(dx, dy)
            ux, uy = dx / d, dy / d
            A = (tx + ux * L, ty + uy * L)                                          # alçak ucu köşeye doğru, yüksek ucu tepede
            ek.append({"adim": "makas", "sira": 201 + j, "ad": f"Kubbe makası · K-MKS-{ad[3:]}", "kod": None, "mat": "truss",
                       "cubuk": _cerceve_cubuklari(fr, A, (tx, ty), z_m, [-uy, ux, 0], merkez=False),
                       "satir": [["Bu parça", f"K-MKS-{ad[3:]} · {fr['ozet']['dis_olcu_mm'][0]:g} × {fr['ozet']['dis_olcu_mm'][1]:g} mm · {fr['ozet']['cubuk']} çubuk"],
                                 ["Yer", "tepeden kubbenin ön köşesine (yer varsayım)"], ["Liste", ls("Kubbe makası")],
                                 ["Kaynak", "orijinal üretim çizimi (FrameBuilder)"]]})
    # kart modelinden: pencereler ve kubbenin çatısı (OSB + membran + shingle)
    OZ = ifc_ozellik(ifc_yolu, r"^(CATI_KUBBE_\d+_\d+|PENCERE_.*" + (r"|KUBBE_\d+_KOSE_DIREGI_\d+" if karkasli else "") + r")$")
    pen = {n for n in OZ if n.startswith("PENCERE_") and _kubbede(ifc_yolu, n, kb_gercek)}
    kd = sorted(n for n in OZ if "_KOSE_DIREGI_" in n)
    KK, CU = SS.parcalar()["kubbe_kose_kapamasi"]["deger"], SS.parcalar()["cektirme_usu"]["deger"]
    KD = {**SS.parcalar()["kubbe_kose_diregi"]["deger"], "u_kanat_cm": CU["kanat_mm"] / 10, "u_ezme_cm": CU["ezme_mm"] / 10}   # U'nun kanadı ve ezmesi çektirme U'sunun
    kb_ic = (kb["taban"][0] - 100, (kb["taban"][1] + kb["taban"][3]) / 2)       # binanın içinde bir nokta: kubbe duvarının 1 m içerisi
    U = ifc_ucgen(ifc_yolu, pen | {n for n in OZ if n.startswith("CATI_KUBBE")} | set(kd))
    if don:                                                                     # kart modelinin üçgenleri de aynı sanal eksene
        for u_ in U.values():
            u_["v"] = [c for i in range(0, len(u_["v"]), 3) for c in (-u_["v"][i + 1], u_["v"][i], u_["v"][i + 2])]
    for n in kd:                                                                # özel açılı köşe direği + kapaması: panoların arasında (1, 2) ve düz duvarın ucunda (3, 4)
        xs, ys = U[n]["v"][0::3], U[n]["v"][1::3]
        arada = int(n.rsplit("_", 1)[1]) <= len(kb["panolar"]) - 1
        # direk iki pano ucunun arasında: açılı iki çektirme U'su, içi boş (kart modelinin dolu kaması yalnız yeri verir). İç kapama ve dış
        # kapama onu içten ve dıştan kapatır, iki panonun yüzüne H'nın yanağı gibi biner; U'nun kanadının ve ezmesinin üstünde durur.
        Md, zs, taban = {"v": [], "f": []}, U[n]["v"][2::3], sorted(set(zip(xs, ys)))
        kose_diregi_govdesi(Md, taban, KD, min(zs), max(zs))
        for hat, uzak, _ic in kose_kapamalari(taban, kb_ic, KK["binis_cm"], H_KANAT):
            _serit(Md, hat, uzak, H_KANAT, min(zs), max(zs), bosluk=2 * KD["u_sac_cm"])
        ek.append({"adim": "kubbe_duvar", "sira": 3, "ad": "Özel açılı köşe direği + kapaması", "kod": None, "mat": "post", "mesh": Md,
                   "kubbe_anahtar": f"direk{int(n.rsplit('_', 1)[1])}", "merkez": [round(sum(xs) / len(xs), 2), round(sum(ys) / len(ys), 2)],
                   "satir": [["Bu parça", ("iki kubbe panosunun arasında" if arada else "açılı pano ile düz duvarın arasında") + "; H gibi kullanılır"],
                             ["Yapı", SS.kose_diregi_yapisi(KD["lama_adet"])], ["Kapama", SS.kose_kapamasi(KK["binis_cm"])],
                             ["Boy", f"{max(U[n]['v'][2::3]) - min(U[n]['v'][2::3]):g} cm; sahada kesilmez".replace(".", ",")],
                             ["Liste", ls("Özel açılı köşe direği")], ["Kaynak", "kart modeli (yer motorun kubbesinden)"]]})
    for n in sorted(pen):
        e = {"adim": "kubbe_duvar", "sira": 10, "ad": f"PVC pencere {n.split('_')[1].replace('x', '/')} (kubbe)", "kod": None, "mat": "pvc",
             "mesh": U[n], "satir": [["Bu parça", n], ["Kaynak", "kart modeli (yer motorun kubbesinden)"]]}
        if karkasli:                                                            # pencere karkasın boşluğunda: kart modeli eşiği 30 cm çizer, üretim karkası 13 cm
            zs = U[n]["v"][2::3]
            cx, cy = sum(U[n]["v"][0::3]) / len(zs), sum(U[n]["v"][1::3]) / len(zs)
            ip = min(range(len(PEN_YERI)), key=lambda i: math.hypot(PEN_YERI[i][1][0] - cx, PEN_YERI[i][1][1] - cy))
            alt, _, gm = PEN_YERI[ip]
            cerceve, cam, kanat = _kubbe_penceresi(gm)
            # Lokman, 28 Kasım 2026 14:09:43 UTC: "pencereler aynen diğer pencereler ile birlikte takılır" → "Kapı ve pencereler" adımında,
            # o adımın parçalarından sonra (`sirali: "sonda"`); yaşama alanı adımında karkasın boşluğu açık durur. `kubbe_pano`: pencerenin
            # panosu; `veri.kur` pencereleri panoların dizilim sırasına koyar ve anahtarı veriden çıkarır.
            # Lokman, 5 Aralık 2026 08:26:03 UTC: "kubbenin sağdaki ve soldaki pencereleri sabit ortadaki pencere açılıp kapanıyor" →
            # yalnız karşıdaki pencerenin kanadı vardır ve hareket eder (`kanat`); yan pencereler sabit camdır.
            e.update(adim="dograma", sirali="sonda", mesh=cerceve, cam=cam, kubbe_pano=ip, **({"kanat": kanat} if kanat else {}),
                     satir=[["Bu parça", f"{n} · alt kenar {alt:g} cm".replace(".", ",")],
                            ["Yer", f"kubbede, dışarıdan bakınca {gm['yan']} panonun boşluğunda"],
                            ["Kanat", "bir yanı açılır kanat, öteki yanı sabit cam" if kanat else "sabit cam; açılmaz"],
                            ["Kaynak", "ölçü üretim karkasının boşluğundan; kasa, çerçeve ve cam binanın pencereleriyle aynı (Lokman, 3.12.2026)"]])
            if kanat and on_penceresi_bina_kodu:
                # BK-149, D-256 (Lokman, 19 Aralık 2026 06:03:36 UTC: "kubbe ön penceresini aynı diğer pencereler gibi 120/180 gibi yap farklı
                # bir koddan üretme aynı koddan üretilsin"): `rehber.kubbe_on_penceresi: "bina_kodu"` yazan evde kubbenin karşıdaki penceresi
                # hazır gövdeyle gelmez; `sahne.js` onu binanın pencere koduyla kurar (› pencereKur). Veri yalnız yeri ve ölçüyü taşır.
                for k_ in ("mesh", "cam", "kanat"):
                    del e[k_]
                e["bina_penceresi"] = _bina_penceresi(gm, n.split("_")[1].replace("x", "/"))
        ek.append(e)
    if karkasli:
        esler = sorted(e["kubbe_pano"] for e in ek if "kubbe_pano" in e)        # her boşluğa bir pencere: eksik ya da çift pencereyle rehber kurulmaz
        if esler != list(range(len(PEN_YERI))):
            raise ValueError(f"kubbe pencereleri karkasın boşluklarıyla eşleşmiyor: {len(PEN_YERI)} boşluk, kart modelinde {len(esler)} kubbe penceresi "
                             f"(eşleşen panolar: {esler})")
        ek = ek + _kubbe_catisi(kb, ls, CO, HZ["bina"]["duvar_h"]) + _kubbe_damlaligi(kb, ls, CO, HZ["bina"]["duvar_h"])
        if don:                                                                 # parçalar sanal eksende kuruldu; `sahne.js` düşey eksende geri döndürür
            for e in ek:
                e["don"] = True
                if "merkez" in e:                                               # odanın dizilim sırası gerçek yerden (`veri.kubbe_dizilimi`)
                    e["merkez"] = [e["merkez"][1], -e["merkez"][0]]
        return ek, {n for n in pen}
    for n in sorted(x for x in U if x.startswith("CATI_KUBBE")):
        ek.append({"adim": "kaplama", "sira": 400, "ad": "Kubbe çatısı (OSB + membran + shingle)", "kod": None, "mat": "roof", "mesh": U[n],
                   "satir": [["Bu parça", n], ["Liste", f"{ls('Kubbe OSB 11 mm')}; {ls('Kubbe üstü membran')}; {ls('Kubbe antrasit shingle')}"],
                             ["Kaynak", "kart modelinin kubbe çatısı"]]})
    return ek, {n for n in pen}


def _bina_penceresi(g: dict, olcu: str) -> dict:
    """Kubbenin karşıdaki penceresinin yeri, binanın pencere kodunun okuduğu biçimde (BK-149, D-256): `pano` bir duvar panosu gibidir
    (plandaki dikdörtgeni, yönü, kalınlığı, dışarı yönü), `aciklik` bir pencere açıklığıdır (duvar boyunca iki ucu, alt ve üst kot, ölçü).
    Yer ve ölçü karkasın boşluğundan (`g`; `_kubbe_karkasli`). Pano plan eksenlerinden birine paralel olmalıdır; değilse rehber kurulmaz."""
    (ox, oy), (ux, uy), (dx, dy), T, en = g["bas"], g["u"], g["d"], g["T"], g["en"]
    if min(abs(ux), abs(uy)) > 1e-6:
        raise ValueError("kubbe ön penceresi binanın pencere koduyla kurulamaz: karşıdaki pano plan eksenine paralel değil")
    o = "h" if abs(ux) > abs(uy) else "v"
    bas, uc = (ox, ox + ux * en) if o == "h" else (oy, oy + uy * en)
    c = (oy - dy * T / 2) if o == "h" else (ox - dx * T / 2)                    # duvarın ekseni; `d` dışarı bakar
    a0, a1 = round(min(bas, uc), 2), round(max(bas, uc), 2)
    rect = [a0, round(c - T / 2, 2), a1, round(c + T / 2, 2)] if o == "h" else [round(c - T / 2, 2), a0, round(c + T / 2, 2), a1]
    return {"pano": {"rect": rect, "o": o, "t": T, "out": 1 if (dy if o == "h" else dx) > 0 else -1},
            "aciklik": {"kind": "win", "size": olcu, "a0": a0, "a1": a1, "s": g["z0"], "top": g["z1"]}}


def _kubbe_penceresi(g: dict) -> tuple[dict, dict]:
    """Karkaslı kubbenin penceresi, öteki pencereler gibi çerçeve ve camla (Lokman, 28 Kasım 2026 10:42:51 UTC: "pencereleride
    kaplamışsın yav karkaslı panolar ile pencere boşluğu bırakılmış panolar arasında dışardan bakan bir göz olarak söylüyorum hiç bir
    fark yok"). Ölçüler şablonun pencere çizimindeki gibi (`sahne.js` › pencereler): kasa 5 cm, derinlik 7 cm, kanat çerçevesi 4 cm;
    100 cm'den genişte orta kayıt, bir yanı açılır kanat, öteki yanı sabit cam. Yer ve ölçü karkasın boşluğundan (`g`). Dönen: (çerçeve, cam,
    kanat); sabit pencerede kanat `None`.

    Açılır kanat binanın pencereleri gibi açılıp kapanır (Lokman, 4 Aralık 2026 21:57:18 UTC: "son adımda kubbenin öndeki pencere hareket
    etmiyor yani diğer pencereler gibi açılıp kapanmıyor"). Yan pencereler sabittir (Lokman, 5 Aralık 2026 08:26:03 UTC: "kubbenin sağdaki
    ve soldaki pencereleri sabit ortadaki pencere açılıp kapanıyor"; `g["acilir"]` yalnız karşıdaki pencerede doğru): sabit pencere binanın
    sabit camı gibi çizilir, kanat çerçevesi yoktur, cam kasaya oturur (mühendisin pencere tablosunda 59/170 sabit;
    `kurallar/rehber/sac_parcalari.json › kubbe_penceresi`). `kanat`: çerçevenin ve camın kanada ait gövdeleri (gövde sırası aralığı),
    menteşenin plandaki yeri (dış kayıtta, duvarın ortasından 3,85 cm içeride; `sahne.js` › pencereler) ve dönüş yönü (içe). Çerçevenin
    ve camın kendisi değişmez; `sahne.js` kanadın gövdelerini menteşede döndürür.

    BK-109 (Lokman, 3 Aralık 2026 05:09:50 UTC: "kubbenin pencereleri binanın pencerelerinden farklı gibi aynı pencereleri kullanacaksın";
    05:11:06 UTC: "kubbenin pencereleride binanın pencereleri ile aynı olacak"): binanın penceresindeki dıştan binili kasa kubbede de var
    (`PENCERE_KASA`; `sahne.js` › pencere kasası): kasanın kanadı boşluğun çevresine dıştan `binme` kadar biner, panonun dış yüzünde durur;
    gövdesi kör kasayı örter. Ölçü yine karkasın boşluğundan; kasa boşluktan taşan kısımdır."""
    (ox, oy), (ux, uy), (dx, dy), T, en, z0, z1 = g["bas"], g["u"], g["d"], g["T"], g["en"], g["z0"], g["z1"]
    c, f, dpt, kf = T / 2, 5.0, 3.5, 4.0
    P = lambda s_, t: (ox + ux * s_ - dx * t, oy + uy * s_ - dy * t)            # noqa: E731
    F, C = {"v": [], "f": []}, {"v": [], "f": []}
    kutu = lambda M, a0, a1, t0, t1, h0, h1: _prizma(M, [P(a0, t0), P(a1, t0), P(a1, t1), P(a0, t1)], h0, h1)   # noqa: E731
    kutu(F, 0, f, c - dpt, c + dpt, z0, z1)
    kutu(F, en - f, en, c - dpt, c + dpt, z0, z1)
    kutu(F, f, en - f, c - dpt, c + dpt, z1 - f, z1)
    kutu(F, f, en - f, c - dpt, c + dpt, z0, z0 + f)
    BN, IC, ka = PENCERE_KASA["binme"], PENCERE_KASA["ic"], -(PENCERE_KASA["yanak"] + PENCERE_KASA["kanat"])   # t = 0 panonun dış yüzü; eksi dışarı
    kutu(F, -BN, IC, ka, 0, z0 - BN, z1 + BN)                                    # kasanın kanadı: iki yan, üst, alt
    kutu(F, en - IC, en + BN, ka, 0, z0 - BN, z1 + BN)
    kutu(F, IC, en - IC, ka, 0, z1 - IC, z1 + BN)
    kutu(F, IC, en - IC, ka, 0, z0 - BN, z0 + IC)
    kutu(F, 0, IC, 0, c - dpt, z0, z1)                                           # kasanın gövdesi: kör kasadan panonun dış yüzüne
    kutu(F, en - IC, en, 0, c - dpt, z0, z1)
    kutu(F, IC, en - IC, 0, c - dpt, z1 - IC, z1)
    kutu(F, IC, en - IC, 0, c - dpt, z0, z0 + IC)
    am, i0, i1 = en / 2, z0 + f, z1 - f
    genis, kanat = en > 100, None
    if genis:
        kutu(F, am - 3, am + 3, c - dpt + 0.5, c + dpt - 0.5, i0, i1)
    for j, (b0, b1) in enumerate([(f, am - 3), (am + 3, en - f)] if genis else [(f, en - f)]):
        if j == 0 and g["acilir"]:                                              # açılır kanat: kanat çerçevesi ve camı
            d = c + 0.6
            mx, my = P(b0, c + 3.85)
            kanat = {"mesh": [len(F["v"]) // 24, len(F["v"]) // 24 + 4], "cam": [len(C["v"]) // 24, len(C["v"]) // 24 + 1],
                     "mentese": [round(mx, 2), round(my, 2)], "yon": 1 if uy * dx - ux * dy > 0 else -1}
            kutu(F, b0, b0 + kf, d - 3.25, d + 3.25, i0, i1)
            kutu(F, b1 - kf, b1, d - 3.25, d + 3.25, i0, i1)
            kutu(F, b0 + kf, b1 - kf, d - 3.25, d + 3.25, i1 - kf, i1)
            kutu(F, b0 + kf, b1 - kf, d - 3.25, d + 3.25, i0, i0 + kf)
            kutu(C, b0 + kf, b1 - kf, d - 0.3, d + 0.3, i0 + kf, i1 - kf)
        else:                                                                   # sabit cam
            kutu(C, b0, b1, c - 0.3, c + 0.3, i0, i1)
    return F, C, kanat


# Pencere kasası (cm; `sahne.js` › pencere kasası: BN, IC, PT, HS): boşluğun çevresine dıştan binme, boşluğun içindeki genişlik, kanadın
# kalınlığı, kanadın panonun yüzünden açıklığı (binada H yanağının kalınlığı). Kubbe penceresi binanın penceresiyle aynı kasayı alır.
PENCERE_KASA = {"binme": 2.5, "ic": 2.5, "kanat": 0.6, "yanak": 0.2}
# Şablonun (`sahne.js`) ölçüleri; ikisinin aynı kaldığını `testler/paket/test_rehber_tk11_kubbe.py` denetler.
ASIK_YAZI = SS.asik_kesiti()   # kart yazısı: "96 × 35 mm, üst 35, sac 0,8 mm"
ASIK_KESIT = SS.asik_ekseni()   # cm: aşığın kesiti, sacın ekseni (kural tablosu `asik`; `sahne.js` › ASIK_EKSEN, OMEGA_UP ile aynı)
# cm: saçak omegasının dudağı, sacın ekseni: (dış kanadın iç yüzünden dışa, duvar üstünden) (› Duvar üstü omegaları, `sacak`). Ucu kural
# tablosundan (`omega_uclari`: dışa 4,65 mm, yukarı 19,45 mm; sac malzeme dosyasındaki çizim). 4 Aralık 2026'ya kadar (1,3; −0,6).
_DUDAK = SS.parcalar()["omega_uclari"]["deger"]
OMEGA_DUDAK = ((0.05, -3.0), (round(0.05 + _DUDAK["sacak_dudagi_disa_mm"] / 10, 3), round(-3.0 + _DUDAK["sacak_dudagi_yukari_mm"] / 10, 3)))
MAKAS_TABANI, SAC = 0.25, 0.1                      # cm: makasın tabanı duvar üstünün üstünde (› TB = H + 0,25); saçak sacı 1 mm (› SAC)
KUBBE_KATMAN = {"asik": SS.parcalar()["asik"]["deger"]["yukseklik_mm"] / 10, "osb": 1.1, "membran": 0.05, "shingle": 0.4}    # cm, yüzeye dik: aşığın yüksekliği kural tablosundan (`asik`), OSB 11 mm (D-54), membran ve shingle gösterim kalınlığı


def kubbe_sacak_payi(olcu: str | None) -> float:
    """Kubbenin saçak payı (cm), yükleme listesindeki kubbe saçak sacı satırının ölçüsünden ("170 × 1500" → 17). Lokman, 28 Kasım 2026
    14:09:43 UTC: "listedeki açınım değil saçak sacının saçak payı yani ana makaslarda saçak 30 kubbede 17 cm"."""
    m = re.fullmatch(r"(\d+(?:,\d+)?) × (\d+(?:,\d+)?)", olcu or "")
    if not m:
        raise ValueError(f"kubbe saçak sacının liste ölçüsü okunamadı: {olcu!r} (beklenen: saçak payı × boy, mm)")
    return float(m[1].replace(",", ".")) / 10


def _kapama_kurali() -> dict:
    """Kubbeli kapamanın kesiti (cm: tırnak, alın, alın payı, üst, kıvrım, uç; kıvrımın açısı derece), kural tablosundan
    (`kurallar/rehber/sac_parcalari.json › kubbeli_kapama`: sac malzeme dosyasındaki Kubbeli Kapama; Lokman, 4 Aralık 2026 22:00:15 UTC:
    "kubbeli kapama doğru zaman içinde üretim bu parçayı saçak sacına çevirmiş sen yine orjinal halini rehbere sok sadece 150 olan kısmı
    170 yapacaksın"). Tırnağın yönü ve yeri `kurallar/yerlesim/prefabrik.json › sacak_saci_yerlesimi › tirnak` (Lokman'ın 28 Kasım 2026
    15:38:25 UTC çizimi, kart 16:05:32: tırnak aşağı, saçak omegasının dış kanadının dış yüzünde, dudağın içinde); kural başka bir yön
    yazarsa kubbe çizilmez. 5 Aralık 2026'ya kadar kubbenin saçağında kubbe saçak sacı çizildi (tırnak 16, alın 125, kıvrım 65, ezme
    15 mm; kıvrım OSB'nin üstündeydi)."""
    d = SS.parcalar()["kubbeli_kapama"]["deger"]
    tirnak = (json.loads(YERLESIM.read_text(encoding="utf-8"))["kurallar"]["sacak_saci_yerlesimi"].get("tirnak") or {}).get("deger") or {}
    if tirnak.get("yon") != "asagi":
        raise ValueError(f"saçak sacının tırnağı kuralda {tirnak or 'yazılı değil'}; kubbeli kapama aşağı tırnakla çizilir")
    return {"tirnak": d["tirnak_mm"] / 10, "alin": d["alin_mm"] / 10, "alin_payi": d["alin_payi_mm"] / 10, "ust": d["ust_mm"] / 10,
            "kivrim": d["kivrim_mm"] / 10, "aci": d["kivrim_derece"], "uc": d["uc_mm"] / 10, "sac": d["sac_mm"]}


# Yaprak shingle'ın gösterim ölçüleri (cm; varsayım, üretici kataloğundan alınmadı): yaprak adımı (şeritte 3 yaprak), görünen sıra yüksekliği,
# yapraklar arasındaki boşluk, yaprağın üst bandında zeminin (gölge) göründüğü pay, ilk sıranın saçaktan sarkma payı (sıra yüksekliğinin oranı).
KUBBE_YAPRAK = {"adim": 33.3, "sira": 13.3, "bosluk": 0.8, "golge": 0.22, "sarkma": 1.0}
# cm: kubbede alın yapıdan çıkar (saçak altından aşığın üstüne); dosyadaki kesitin alnından (`kubbeli_kapama.alin_mm`) fark bundan büyükse çizilmez
KUBBE_ALIN_PAYI = SS.parcalar()["kubbeli_kapama"]["deger"]["alin_payi_mm"] / 10
KESIM_NOTU = "saçak hizasını geçen uç sahada spiralle açılı kesilir"


def _ust_baslik(fr: dict) -> tuple[float, float]:
    """Üretim makasının alçak ucundan (x = 0) yükselen üst başlığı: (eğim, alçak uçta üst yüzün makas tabanından yüksekliği cm).
    Üst yüz: çubuğun ekseni + yarı en (C 80 × 54: 27 mm), eğime dik."""
    p = max((q for q in fr["parcalar"] if q["x2"] > q["x1"] and q["y2"] - q["y1"] > 100), key=lambda q: q["boy"])
    s = (p["y2"] - p["y1"]) / (p["x2"] - p["x1"])
    return s, (p["y1"] - p["x1"] * s) / 10 + EN / 2 * math.hypot(1, s)


def _kubbe_cati_olcusu(kb: dict, FR: dict, sacak_payi: float) -> dict:
    """Karkaslı kubbenin çatısının ölçüsü, üretim makaslarından (BK-95, D-176). Lokman, 28 Kasım 2026 (UTC), soru eskizi r08'e ve
    eskiz r09'a: 20:42:12 "cumba makası sağa ve sola kaç cm çıkıyor çaprazlarda tam ölçü oturmayabilir"; 20:42:58 "aşığın kulağı
    dışarda olamaz tam makasa sıfır oturur"; 20:43:15 "doğru bu ama böyle bir boşluk olmaz"; 20:58:49 "saçak 17 cm olduğu kesin …";
    eskiz r10'a 21:13:46 "evet böyle olsun".

    - Çatı makasın üstünü izler. Saçak hizası (çatının ucu) kubbe duvarının dış yüzünden `sacak_payi` dışarıda, motorun kubbesinin
      köşe doğrularında (`dis` → `sacak`; motor saçağı 18,5 cm çizer, D-54). Oradaki kot: makasın tabanı (`MAKAS_TABANI`) + makasın
      ucundaki yükseklik (üç makasta 80 mm) = 211,25. Motorun saçak kotu 213'tür (topuk 10); kubbe makasının ucu 8 cm'dir.
    - Düz duvardaki makas (K-MKS-14) düz duvarın dış yüzünün önünde, kubbenin ortasında durur: alt başlığı (2850 mm) kubbenin
      tabanından (251,0) iki yanda saçak payı kadar taşar. Çatının tepesi bu makasın dış yüzünde, makasın tepesindedir: 238,2
      (D-54: kubbe duvarı + 35 = 238).
    - Köşe makasları (K-MKS-15, K-MKS-16) saçağın ön köşesinden düz duvardaki tepe noktasına doğru durur: üst başlıkları karşıdaki
      yüzün düzlemindedir ve düz duvardaki makasın dış yüzünde o makasın tepesiyle aynı kota gelir (fark 0,2 mm).
    Makasların plandaki yeri bu işin okumasıdır (üretim çizimi yeri yazmaz); ölçüler birbirini tutmazsa açık hata: çatı uydurulmaz.
    Dönen: makas tabanı `z_m`, saçak kotu `ze`, tepe kotu `za`, saçak hizasının köşeleri `uc`, çatının tepesi `tepe`, düz duvardaki
    tepe noktası `duvar_tepe`, düz duvarın dışarı yönü `disari`, düz duvardaki makasın boyu `boy14`, `sacak_payi`."""
    on = next(q for q in kb["panolar"] if q["tur"] == "on")
    ox, oy = (float(v) for v in on["disari"])
    D_, S_, (tx, ty) = [tuple(q) for q in kb["dis"]], [tuple(q) for q in kb["sacak"]], kb["tepe"]
    dik = abs((S_[1][0] - D_[1][0]) * (D_[2][1] - D_[1][1]) - (S_[1][1] - D_[1][1]) * (D_[2][0] - D_[1][0])) / math.dist(D_[1], D_[2])   # motorun saçağı (18,5)
    U = [(D_[j][0] + (S_[j][0] - D_[j][0]) * sacak_payi / dik, D_[j][1] + (S_[j][1] - D_[j][1]) * sacak_payi / dik) for j in range(len(D_))]
    ust = {a: _ust_baslik(FR[a]) for a in ("KMK14", "KMK15", "KMK16")}
    uc_h = [h for _, h in ust.values()]
    if max(uc_h) - min(uc_h) > 0.05:
        raise ValueError(f"kubbe makaslarının ucundaki yükseklik aynı değil: {', '.join(f'{h:.2f}' for h in uc_h)} cm; çatının ucu tek kotta çizilir")
    boy14 = next(q for q in FR["KMK14"]["parcalar"] if q["x1"] == 0 and q["y1"] == q["y2"])["boy"] / 10
    tasma = (boy14 - math.dist(D_[0], D_[-1])) / 2
    if abs(tasma - sacak_payi) > 0.1:
        raise ValueError(f"düz duvardaki kubbe makası kubbenin tabanından iki yanda {tasma:.2f} cm taşıyor; saçak payı {sacak_payi:g} cm")
    h_tepe = ust["KMK14"][1] + ust["KMK14"][0] * boy14 / 2
    T2 = (tx + ox * DER, ty + oy * DER)
    for j, a in ((1, "KMK15"), (len(U) - 2, "KMK16")):
        L = math.dist(U[j], (tx, ty))
        ux, uy = (tx - U[j][0]) / L, (ty - U[j][1]) / L
        yol = ((U[j][0] - T2[0]) * ox + (U[j][1] - T2[1]) * oy) / -(ux * ox + uy * oy)   # saçağın köşesinden düz duvardaki makasın dış yüzüne, makas boyunca
        h = ust[a][1] + ust[a][0] * yol
        if abs(h - h_tepe) > 0.1:
            raise ValueError(f"köşe makası {a} düz duvardaki makasın dış yüzünde {h:.2f} cm yüksekte, o makasın tepesi {h_tepe:.2f} cm; makaslar bu kubbeye oturmuyor")
    z_m = kb["duvar_cm"] + MAKAS_TABANI
    return {"z_m": z_m, "ze": round(z_m + uc_h[0], 2), "za": round(z_m + h_tepe, 2), "uc": U, "tepe": T2, "duvar_tepe": (float(tx), float(ty)),
            "disari": (ox, oy), "boy14": boy14, "sacak_payi": sacak_payi}


def _kubbe_makaslari(FR: dict, CO: dict, ls) -> list[dict]:
    """Karkaslı kubbenin üç makası, orijinal üretim çiziminden; yerleri `_kubbe_cati_olcusu`'ndaki gibi. Makas makineden düz uçlu
    çıkar: saçak hizasını geçen ucu, köşe makasında düz duvardaki makasa giren üst köşesi de sahada açılı kesilir (`_sahada_kes`;
    Lokman, 28 Kasım 2026 20:58:49 UTC). Çubukların ölçüsü ve sayısı değişmez; kesilen çubuğun kalan parçası ağ olarak gelir."""
    (ox, oy), (tx, ty), U, T2, z_m = CO["disari"], CO["duvar_tepe"], CO["uc"], CO["tepe"], CO["z_m"]
    sacak = []                                                                  # saçak hizasının düşey düzlemleri; kalan yan tepeden yana
    for (ax, ay), (bx, by) in zip(U, U[1:]):
        L = math.hypot(bx - ax, by - ay)
        a, b = (by - ay) / L, -(bx - ax) / L
        c = a * ax + b * ay
        sacak.append((-a, -b, -c) if a * T2[0] + b * T2[1] > c else (a, b, c))
    yuz14 = (-ox, -oy, -(T2[0] * ox + T2[1] * oy))                              # düz duvardaki makasın dış yüzü; kalan yan dışarısı

    def parca(sira, ad, cubuklar, duzlemler, yer, kesim):
        fr = FR[ad]
        no = f"K-MKS-{ad[3:]}"
        cubuk, M, pay = _sahada_kes(cubuklar, duzlemler)
        e = {"adim": "makas", "sira": sira, "ad": f"Kubbe makası · {no}", "kod": None, "mat": "truss", "cubuk": cubuk,
             "kubbe_makas": {"cubuk": fr["ozet"]["cubuk"], "kesilen_cubuk": len(cubuklar) - len(cubuk), "kesim_cm": round(pay, 2)},
             "satir": [["Bu parça", f"{no} · {fr['ozet']['dis_olcu_mm'][0]:g} × {fr['ozet']['dis_olcu_mm'][1]:g} mm · {fr['ozet']['cubuk']} çubuk"],
                       ["Yer", yer], *([["Saha kesimi", kesim]] if M else []), ["Liste", ls("Kubbe makası")],
                       ["Kaynak", "orijinal üretim çizimi (FrameBuilder); yer ve saha kesimi rehberin okuması"]]}
        if M:
            e["mesh"] = M
        return e

    yx, yy, W = -oy, ox, CO["boy14"]                                            # düz duvar boyunca
    m = (tx + ox * DER / 2, ty + oy * DER / 2)
    ek = [parca(200, "KMK14", _cerceve_cubuklari(FR["KMK14"], (m[0] - yx * W / 2, m[1] - yy * W / 2), (m[0] + yx * W / 2, m[1] + yy * W / 2),
                                                 z_m, [ox, oy, 0], merkez=False), sacak,
                f"düz duvarın dış yüzünün önünde, kubbenin ortasında; iki yanda {CO['sacak_payi']:g} cm taşar".replace(".", ","), KESIM_NOTU)]
    for j, (ad, kose) in enumerate((("KMK15", U[1]), ("KMK16", U[-2]))):
        d = math.dist(kose, (tx, ty))
        ux, uy = (kose[0] - tx) / d, (kose[1] - ty) / d
        ek.append(parca(201 + j, ad, _cerceve_cubuklari(FR[ad], kose, (tx, ty), z_m, [-uy, ux, 0], merkez=False), sacak + [yuz14],
                        "saçağın ön köşesinden düz duvardaki makasa", KESIM_NOTU + "; üst köşe düz duvardaki makasın yüzünde kesilir"))
    return ek


KUBBE_ASIK_PAYI = 2.2   # cm: kubbenin ikinci sıra aşığı yüzeyden bu kadar yukarıda; kulakları makasın sırtına oturur (BK-117; gösterim payı)


KUBBE_KERT = {"cikinti": 1.6, "derinlik": 1.65, "alt_pay": 0.1}   # cm: baş makas omegasının dış ayağı duvarın dış yüzünden 1,6 cm çıkar; kert çıkıntıdan 0,5 mm öteye, omeganın 1 mm altından yukarı


def _kubbe_kerti(CO: dict, Hd: float) -> dict:
    """BK-117 (D-212); Lokman, 6 Aralık 2026 UTC: 11:16:33 "burayı makasa kadar çıkarman gerekiyor bir sorun yok sadece makasta bir çıkıntı
    var"; 11:18:12 "damlalığı yukarı kadar devam ettir tam makasa geldiği yeri kert spirel ile kesiliyormuş gibi düşün". Kubbenin örtüsü
    ve damlalığı tepeye kadar çıkar; düz duvardaki baş makas omegasının çıkıntısına geldiği yer kertilir. Kert: duvarın dış yüzünden
    `derinlik` cm'ye kadar, omeganın altından (`z`) yukarısı: orada omega ve kalkan betopanı durur. Damlalığın duvar kolu kertin dışındadır
    (çıkıntının üstüne biner, tam boy devam eder): boşluk görünmez; kolun dudağı ve mastik kertte biter. `sahne.js` kerti kesme düzlemiyle açar (`e.kert`)."""
    Tw, (ox, oy) = CO["duvar_tepe"], CO["disari"]
    return {"p": [round(Tw[0], 2), round(Tw[1], 2)], "o": [ox, oy], "d": KUBBE_KERT["derinlik"], "z": round(Hd - 3.1 - KUBBE_KERT["alt_pay"], 2)}


def _kubbe_ortu_eki(CO: dict) -> float:
    """BK-117 (D-212): kubbenin ikinci sıra aşığı makasın sırtının üstünde durur (yüzeyden `KUBBE_ASIK_PAYI` = 2,2 cm yukarıda; Lokman 6 Aralık 2026 11:10:01 UTC, 03d resmine: "en son bunu onayladık 1 cm yukarıda"). Aşığın üstündeki katmanlar
    (OSB, membran, shingle, damlalık) saçakta kapamanın üstünde kalır ve o aşığın üstüne oturur: tepedeki kotları bu kadar yükselir (cm).
    İkinci sıra yoksa 0."""
    from motor.prefabrik_liste import _ortak, kurallari_oku
    U, T, ze, za = CO["uc"], CO["tepe"], CO["ze"], CO["za"]
    aralik = _ortak(kurallari_oku()["ortak"], "asik", "aralik_m") * 100
    eg = []
    for k in range(len(U) - 1):
        Sa, Sb = U[k], U[k + 1]
        tb = math.dist(Sa, Sb)
        eg.append(math.hypot(abs((T[0] - Sa[0]) * (Sb[1] - Sa[1]) / tb - (T[1] - Sa[1]) * (Sb[0] - Sa[0]) / tb), za - ze))
    if min(eg) <= aralik + 1e-6:
        return 0.0
    return (KUBBE_ASIK_PAYI + 0.05) / (aralik / max(eg) - 2.0 / min(eg))                            # aşığın üst yüzünün alt kenarında (eksenden 2 cm aşağıda) 2,25 cm


def _kubbe_catisi(kb: dict, ls, CO: dict, Hd: float | None = None) -> list[dict]:
    """Karkaslı kubbenin çatısı, katman katman ve kendi adımlarında (BK-95, D-176). Lokman, 28 Kasım 2026 (UTC): 10:43:23 "kubbeyide
    aynı cumbalı çatı gibi yine makasların üzerine aşık ve osb + shingle gelecek"; 11:14:50 "… makasların üstüne aşık, sonra OSB, sonra
    shingle. Her biri kendi adımında gelecek. ana binada kullandığımız gibi saçak sacı var onuda unutma"; 14:09:43 "… ana makaslarda
    saçak 30 kubbede 17 cm … saçak sacı ana çatının saçak sacı ile birbir aynı sadece 17 cm 13 cm kısa"; kart 16:05:32 "Doğru; uç
    alınla aynı hizada"; kart 16:13:12 "Onaylıyorum, 3 bölüm girsin"; 20:42:58 "aşığın kulağı dışarda olamaz tam makasa sıfır oturur";
    20:59:35 "tamam kubbe saçak sacının alnı OSB yide içine almalı"; eskiz r10'a 21:13:46 "evet böyle olsun". D-54 (5 Kasım 2026
    10:41): "… üzerine standart çatı aşığı geliyor onunda üstüne 11mm OSB üzerine Membran ve onun üzerine shingle geliyor yine aynı
    normal çatı gibi saçak omegası ve saçak sacı geliyor".

    Ölçü üretim makaslarından (`CO`, `_kubbe_cati_olcusu`): çatının ucu saçak hizasında (duvardan 17 cm), kotu makasın ucunun üstü
    (211,25); tepe düz duvardaki makasın dış yüzünde (238,2). Üç yüz üçgendir: tabanı saçak hizasında, ucu tepede; yan yüzlerin
    levhası düz duvardaki makasın üstünü de örter (düz duvarın dış yüzüne kadar dar üçgen).
    - Aşık: her yüzde saçakta bir sıra (dış kulağı makasın ucuyla sıfır), sonra liste kuralının aralığıyla (`asik › aralik_m`), tepe
      hariç (liste üretecinin kubbe kuralı, `prefabrik_liste.kubbe_asigi_cm`); sıranın uçları yüzün kenarlarında biter.
    - Kubbeli kapama (`_kapama_kurali`; kesit sac malzeme dosyasından, saçak altı kubbenin saçağı kadar). Lokman, 4 Aralık 2026 (UTC):
      22:00:15 "… sen yine orjinal halini rehbere sok sadece 150 olan kısmı 170 yapacaksın"; 22:03:07 (15'lik kıvrıma) "bu kıvrımın
      olduğu yere OSB biniyor"; 22:04:10 "kubbeli kapama önce her zamanki gibi aşığın üstüne geliyor onun üstünede OSB geliyor sonra
      ziftli membran sonra yaprak desen shingle"; eskize 5 Aralık 2026 08:24:01 UTC "onaylıyorum". Tırnak aşağı, saçak omegasının dış
      kanadının dış yüzünde, dudağın içinde; saçak altı tırnaktan alına; alın çatının ucunda yukarı, aşığın üstüne kadar; üst şerit
      saçaktaki aşığın üstünde, tepeye doğru; ucunda kıvrım (yüzeyden aşağı) ve uç (yüzeye geri çıkar). Aşıktan sonra, OSB'den önce takılır.
    - OSB 11 mm kapamanın ve aşığın üstünde (aşığın üstünden bir sac kalınlığı yukarıda): her yüzde bir levha.
    - Membran OSB'nin üstünde, shingle membranın üstünde: kaplama adımında, her yüzde birer levha."""
    from motor.prefabrik_liste import _ortak, kurallari_oku
    aralik = _ortak(kurallari_oku()["ortak"], "asik", "aralik_m") * 100
    SC, K = _kapama_kurali(), KUBBE_KATMAN
    U, T, Tw, ze, za, sacak_payi = CO["uc"], CO["tepe"], CO["duvar_tepe"], CO["ze"], CO["za"], CO["sacak_payi"]
    zk = za + _kubbe_ortu_eki(CO)                                               # aşığın üstündeki katmanların tepe kotu (BK-117)
    D_ = [tuple(q) for q in kb["dis"]]
    dis = lambda j, d: (D_[j][0] + (U[j][0] - D_[j][0]) * d / sacak_payi, D_[j][1] + (U[j][1] - D_[j][1]) * d / sacak_payi)   # noqa: E731  duvarın dış yüzünden d dışarıda, köşe doğrusunda
    hs = kb["duvar_cm"] + MAKAS_TABANI - 0.05                                   # saçak altının üst yüzü (`sahne.js` › hs = TB − 0,05)
    t0 = OMEGA_SAC                                                              # tırnağın iç yüzü: saçak omegasının dış kanadının dış yüzü
    h_kap = K["asik"] + SAC                                                     # kapamanın üst şeridinin üst yüzü: şerit aşığın üstünde
    h_osb = h_kap                                                               # OSB kapamanın üstünde
    h_kiv = h_osb + K["osb"]                                                    # OSB'nin üst yüzü: membran OSB'nin üstünde
    lk = 1.0                                                                    # örtü tepeye kadar çıkar; makastaki çıkıntının yeri kertilir (`_kubbe_kerti`)
    kert = _kubbe_kerti(CO, Hd) if Hd is not None and zk > za + 1e-9 else None
    # Her parça kendi adımında, o adımın öteki parçalarından sonra düşer (`sirali: "sonda"`); adımın içinde yüz yüz. Sıra: aşık,
    # kubbeli kapama, OSB, membran, shingle (Lokman, 4 Aralık 2026 22:04:10 UTC). Kapama aşık adımında, aşıklardan sonra.
    P = {a: [] for a in ("asik", "kapama", "osb", "membran", "shingle")}
    adlar = _kubbe_yuz_adlari(kb)
    def _egik(k):                                                               # BK-117 (D-212) hata 3: sıralar bütün yüzlerde aynı kotta (en uzun eğik boya göre)
        Sa, Sb = U[k], U[k + 1]
        tb = math.dist(Sa, Sb)
        return math.hypot(abs((T[0] - Sa[0]) * (Sb[1] - Sa[1]) / tb - (T[1] - Sa[1]) * (Sb[0] - Sa[0]) / tb), za - ze)
    EG = max(_egik(k) for k in range(len(U) - 1))
    def _cos(k):                                                                # BK-117 (D-212) hata 4: kapamanın alnı ve üst şeridi bütün yüzlerde aynı kotta ve aynı köşe oranında
        Sa, Sb = U[k], U[k + 1]
        tb = math.dist(Sa, Sb)
        return abs((T[0] - Sa[0]) * (Sb[1] - Sa[1]) / tb - (T[1] - Sa[1]) * (Sb[0] - Sa[0]) / tb) / _egik(k)
    COSR = min(_cos(k) for k in range(len(U) - 1))
    EGK = min(_egik(k) for k in range(len(U) - 1))                              # kapamanın üst şeridi: en kısa eğik boya göre (aşığı her yüzde örter)
    for k in range(len(U) - 1):
        Sa, Sb = U[k], U[k + 1]
        taban = math.dist(Sa, Sb)
        ex, ey = (Sb[0] - Sa[0]) / taban, (Sb[1] - Sa[1]) / taban
        yatay = abs((T[0] - Sa[0]) * ey - (T[1] - Sa[1]) * ex)                  # tepenin saçak hizasına yatay uzaklığı
        egik = math.hypot(yatay, za - ze)
        cos = yatay / egik
        gx, gy = -ey, ex                                                        # saçaktan tepeye yatay yön
        if gx * (T[0] - Sa[0]) + gy * (T[1] - Sa[1]) < 0:
            gx, gy = -gx, -gy
        nrm = (-gx * (za - ze) / egik, -gy * (za - ze) / egik, cos)             # yüzün yukarı bakan birim normali
        duvar_ucu = Sa if k == 0 else Sb if k == len(U) - 2 else None           # yan yüzün düz duvardaki ucu
        # yüzde nokta: A köşesinden tepeye l (0 saçak, 1 tepe). `nokta`: yüzeye dik h yukarıda (aşığın kesiti). `ustte`: aynı yerin
        # düşeyinde, yüzeye dik h kalınlığın düşey karşılığı kadar yukarıda (levha ve kıvrım: kenarları düşey kesilir, komşu yüzün
        # levhasıyla köşe doğrusunda buluşur, düz duvarın dış yüzünde ve çatının ucunda düşey biter).
        nokta = lambda A, l, h: (A[0] + l * (T[0] - A[0]) + h * nrm[0], A[1] + l * (T[1] - A[1]) + h * nrm[1], ze + l * (za - ze) + h * nrm[2])   # noqa: E731,B023
        ustte = lambda A, l, h: (A[0] + l * (T[0] - A[0]), A[1] + l * (T[1] - A[1]), ze + l * (zk - ze) + h / COSR)   # noqa: E731,B023

        duvar_n = lambda l, h: (duvar_ucu[0] + l * (Tw[0] - duvar_ucu[0]), duvar_ucu[1] + l * (Tw[1] - duvar_ucu[1]), ze + l * (zk - ze) + h / COSR)   # noqa: E731,B023
        yuz_ucgeni = lambda h: ([ustte(Sa, 0.0, h), ustte(Sb, 0.0, h), ustte(Sa, 1.0, h)] if lk >= 1 else   # noqa: E731,B023
                                [ustte(Sa, 0.0, h), ustte(Sb, 0.0, h), ustte(Sb, lk, h), ustte(Sa, lk, h)])
        duvar_ucgeni = lambda h: [ustte(duvar_ucu, 0.0, h), ustte(duvar_ucu, lk, h) if lk < 1 else ustte(Sa, 1.0, h), duvar_n(lk, h)]   # noqa: E731,B023

        def levha(h0, h1):                                                      # yüzün üstünde h0–h1 arası üçgen levha
            M = {"v": [], "f": []}
            _govde(M, *(yuz_ucgeni(h) for h in (h0, h1)))
            if duvar_ucu:                                                       # noqa: B023  düz duvardaki makasın üstü: yüzün duvar ucu, çatının tepesi, düz duvardaki tepe noktası
                _govde(M, *(duvar_ucgeni(h) for h in (h0, h1)))
            return M

        s_, sira = 0.0, 0
        while s_ < egik - 1e-6:
            lc = -ASIK_KESIT[0][0] / egik if s_ == 0 else s_ / EG                  # sıranın ekseni; saçaktaki sıranın dış kulağı çatının ucunda (makasın ucuyla sıfır)
            if lc + ASIK_KESIT[-1][0] / egik > 1:                               # kesitin üst kenarı tepeyi geçerse sıra çizilemez
                raise ValueError(f"kubbe aşığının {sira + 1}. sırası tepeyi geçiyor: {adlar[k]} yüzün eğik boyu {egik:.1f} cm, sıra {s_:g} cm'de")
            M = {"v": [], "f": []}
            for (u0, h0), (u1, h1) in zip(ASIK_KESIT, ASIK_KESIT[1:]):          # kesitin her kolu 1 mm sac
                b = math.hypot(u1 - u0, h1 - h0)
                nu, nh = -(h1 - h0) / b * SAC / 2, (u1 - u0) / b * SAC / 2
                kol = [(u0 - nu, h0 - nh), (u1 - nu, h1 - nh), (u1 + nu, h1 + nh), (u0 + nu, h0 + nh)]
                if s_ == 0:
                    _govde(M, *([nokta(A, lc - u / egik, h) for u, h in kol] for A in (Sa, Sb)))
                else:                                                           # BK-117 (D-212) hata 3: birleşim kubbe makasının ekseninde (köşe doğrusundan 4 cm yan yüze), aşık makasın sırtına girmez (1,2 cm yukarıda); düz duvardaki uç duvara kadar
                    def _kay(A, k=k):
                        if duvar_ucu is not None and A == duvar_ucu:
                            return (0.0, 0.0)
                        B_ = U[0] if A == U[1] else U[-1]                        # yan yüzün düz duvardaki köşesi: kayma o yana
                        dx, dy = T[0] - A[0], T[1] - A[1]
                        n_ = math.hypot(dx, dy)
                        px, py = -dy / n_, dx / n_
                        if px * (B_[0] - A[0]) + py * (B_[1] - A[1]) < 0:
                            px, py = -px, -py
                        return (4.0 * px, 4.0 * py)
                    def _uc(A):
                        ox_, oy_ = _kay(A)
                        # kesit yüzün kendi eğiminde ve kendi ölçüsünde (kural tablosu `asik`: kubbede de aynı kesit); yalnız eksenin kotu ortak
                        return [(A[0] + ox_ + (lc - u / egik) * (T[0] - A[0]) + h * nrm[0], A[1] + oy_ + (lc - u / egik) * (T[1] - A[1]) + h * nrm[1],
                                 ze + (lc - u / egik) * (za - ze) + h * nrm[2] + KUBBE_ASIK_PAYI) for u, h in kol]
                    Pa, Pb = _uc(Sa), _uc(Sb)
                    if duvar_ucu is not None:                                   # düz duvardaki uç: aşık kendi doğrultusunda duvarın yüzüne kadar uzar
                        W0, W1 = duvar_ucu, Tw
                        wx, wy = W1[0] - W0[0], W1[1] - W0[1]
                        def _uzat(pd, po):
                            dx, dy = pd[0] - po[0], pd[1] - po[1]
                            det = dx * wy - dy * wx
                            t_ = ((W0[0] - po[0]) * wy - (W0[1] - po[1]) * wx) / det
                            return (po[0] + t_ * dx, po[1] + t_ * dy, po[2] + t_ * (pd[2] - po[2]))
                        if duvar_ucu == Sa:
                            Pa = [_uzat(a_, b_) for a_, b_ in zip(Pa, Pb)]
                        else:
                            Pb = [_uzat(b_, a_) for a_, b_ in zip(Pa, Pb)]
                    _govde(M, Pa, Pb)
            P["asik"].append({"adim": "asik", "sira": 300, "ad": "Aşık (omega) · kubbe", "kod": None, "mat": "asik", "mesh": M, "sirali": "sonda",
                        "kubbe_asik": {"yuz": k, "sira": sira, "aralik_cm": aralik},
                        "satir": [["Bu parça", f"kubbe, {adlar[k]} yüz, {sira + 1}. sıra"],
                                  ["Kesit", ASIK_YAZI],
                                  ["Sıra yeri", "saçakta; dış kulağı makasın ucuyla sıfır" if s_ == 0 else f"saçaktan eğim boyunca {s_:g} cm yukarıda"],
                                  ["Oturma", "kubbe makaslarının üstüne vidalanır"],
                                  ["Liste", ls("Aşık")]]})
            sira += 1
            s_ += aralik
        P["osb"].append({"adim": "osb", "sira": 300, "ad": "OSB 11 mm · kubbe", "kod": None, "mat": "osb", "mesh": levha(h_osb, h_kiv), "sirali": "sonda", **({"kert": kert} if kert else {}),
                    "satir": [["Bu parça", f"kubbe, {adlar[k]} yüz · 11 mm OSB"], ["Oturma", "kubbe aşıklarının ve kubbeli kapamanın üstüne vidalanır"],
                              ["Liste", ls("Kubbe OSB 11 mm")]]})
        # kubbeli kapama: tırnak (aşağı) → saçak altı → alın (çatının ucunda, yukarı; aşığın üstüne kadar) → üst (saçaktaki aşığın üstünde,
        # OSB'nin altında) → kıvrım (yüzeyden aşağı) → uç (yüzeye geri çıkar; OSB kıvrımın üstüne biner)
        ust2 = lambda A, l, h: (A[0] + l * (T[0] - A[0]), A[1] + l * (T[1] - A[1]), ze + l * (za - ze) + h / COSR)   # noqa: E731,B023
        zt = ze + h_kap / COSR                                                  # alnın üstü: üst şeridin üst yüzü, çatının ucunun düşeyinde
        alin = zt - (hs - SAC)
        if abs(alin - SC["alin"]) > SC["alin_payi"]:
            raise ValueError(f"kubbeli kapamanın alnı {alin:.2f} cm çıkıyor; kuralın alnı {SC['alin']:g} cm, payı {SC['alin_payi']:g} cm "
                             "(makasın ucu, makas tabanı ya da aşık değişmiş)")
        halka = lambda d, z: [(*dis(k, d), z), (*dis(k + 1, d), z)]             # noqa: E731,B023  yüz boyunca, duvardan d dışarıda, z kotunda iki nokta
        serit = lambda d0, d1, z0, z1: (halka(d0, z0) + halka(d1, z0)[::-1], halka(d0, z1) + halka(d1, z1)[::-1])   # noqa: E731
        Ms = {"v": [], "f": []}
        _govde(Ms, *serit(t0, t0 + SAC, hs - SC["tirnak"], hs))                 # tırnak
        _govde(Ms, *serit(t0, sacak_payi + SAC, hs - SAC, hs))                  # saçak altı
        _govde(Ms, *serit(sacak_payi, sacak_payi + SAC, hs - SAC, zt))          # alın
        _govde(Ms, *([ust2(A, l, hh) for A, l in ((Sa, 0.0), (Sb, 0.0), (Sb, SC["ust"] / EGK), (Sa, SC["ust"] / EGK))] for hh in (h_kap - SAC, h_kap)))   # üst
        # kıvrım ve uç yüzeye dik ölçüyle kurulur: eğim boyunca yer n (çatının ucundan, yüzeye dik izdüşüm), yüzeye dik h. `dik` aynı
        # noktayı `ustte` ile verir (uçlar komşu yüzle köşe doğrusunun düşey düzleminde buluşur): n = l × eğik boy + h × eğim.
        egim = (za - ze) / yatay
        dik = lambda A, n, h: ust2(A, (n - h * egim) / EGK, h)                # noqa: E731,B023
        dip = SC["kivrim"] * math.sin(math.radians(SC["aci"]))                  # kıvrımın ucu yüzeyden bu kadar aşağıda
        n1 = SC["ust"] + h_kap * egim
        n2 = n1 + SC["kivrim"] * math.cos(math.radians(SC["aci"]))
        n3 = n2 + math.sqrt(SC["uc"] ** 2 - dip ** 2)
        for (na, ha), (nb, hb) in (((n1, h_kap), (n2, h_kap - dip)), ((n2, h_kap - dip), (n3, h_kap))):   # kıvrım, uç
            _govde(Ms, *([dik(A, n, hh - dh) for A, n, hh in ((Sa, na, ha), (Sb, na, ha), (Sb, nb, hb), (Sa, nb, hb))] for dh in (SAC, 0.0)))
        c_ = lambda v: f"{v:g}".replace(".", ",")                               # noqa: E731
        P["kapama"].append({"adim": "asik", "sira": 300, "ad": "Kubbeli kapama", "kod": None, "mat": "trim", "mesh": Ms, "sirali": "sonda",
                    "kubbeli_kapama": {"yuz": k, "sacak_payi_cm": sacak_payi, "alin_cm": round(alin, 2)},
                    "satir": [["Bu parça", f"kubbe, {adlar[k]} yüz"],
                              ["Profil", f"tırnak {c_(SC['tirnak'])} → saçak altı {c_(sacak_payi)} → alın → aşığın üstünde {c_(SC['ust'])} → kıvrım {c_(SC['kivrim'])} → "
                                         f"uç {c_(SC['uc'])} (cm; kesit sac malzeme dosyasından, saçak altı kubbenin saçağı kadar)"],
                              ["Sac", f"{c_(SC['sac'])} mm"],
                              ["Tırnak", "aşağı kıvrılır; saçak omegasının dış kanadının dış yüzünde, dudağın içinde"],
                              ["Alın", f"saçak altından aşığın üstüne çıkar; bu yüzde {alin:.1f} cm (dosyadaki kesitte {SC['alin']:g} cm)".replace(".", ",")],
                              ["Üst", "saçaktaki aşığın üstüne oturur; OSB bu şeridin ve ucundaki kıvrımın üstüne biner"],
                              ["Sıra", "aşıktan sonra, OSB'den önce takılır"],
                              ["Liste", ls("Kubbe saçak sacı (antrasit)")],
                              ["Not", "yükleme listesinde bu parçanın adı kubbe saçak sacıdır"]]})
        # BK-118 (D-213; Lokman, 6 Aralık 2026 19:21:25 UTC: "kubbe OSB sinin üzerinede siyah ziftli membran serip üzerine yaprak shingle
        # seriyoruz"; 19:22:09 UTC: "fırça ile siyaha boya … bitüm izolasyon sürüyoruz deriz"): siyah, fırçayla sürülür (`surme`)
        P["membran"].append({"adim": "kaplama", "sira": 300, "ad": "Bitüm izolasyon · kubbe", "kod": None, "mat": "bitum", "surme": True, "mesh": levha(h_kiv, h_kiv + K["membran"]), "sirali": "sonda", **({"kert": kert} if kert else {}),
                    "satir": [["Bu parça", f"kubbe, {adlar[k]} yüz · OSB'nin üstüne fırçayla sürülür, siyah"], ["Sıra", "OSB'den sonra, yaprak shingle'dan önce"], ["Liste", ls("Kubbe üstü membran")]]})
        h = h_kiv + K["membran"]
        # Yaprak shingle (BK-109; Lokman, 3 Aralık 2026 05:08:17 UTC, üç ürün fotoğrafıyla: "kubbenin üstüne yaprak shingle döşemelisin yani
        # kubbenin üstünde OSB + Membran + Yaprak Shingle olmalı"): altıgen yapraklar sıra sıra, her sıra yarım yaprak kaydırılır. Zemin
        # levhası (koyu) membranın üstünde, yapraklar onun üstünde; yaprakların arası ve üst bandı zemini gösterir (fotoğraflardaki gölge).
        # Yüzün kendi düzleminde (u saçak boyunca, s eğim boyunca) kurulur; yaprak yüzün kenarında kesilir.
        Y_ = KUBBE_YAPRAK
        uv = lambda q: ((q[0] - Sa[0]) * ex + (q[1] - Sa[1]) * ey, ((q[0] - Sa[0]) * gx + (q[1] - Sa[1]) * gy) / cos)   # noqa: E731,B023  plan → (u, s)
        p3 = lambda u, s, hh: (Sa[0] + ex * u + gx * s * cos, Sa[1] + ey * u + gy * s * cos, ze + s * (zk - ze) / egik + hh / COSR)   # noqa: E731,B023
        cokgen = Polygon([uv(q) for q in yuz_ucgeni(0.0)])
        hz, hy = h + K["shingle"] / 2, h + K["shingle"]                         # zemin levhası kalınlığın yarısı, yapraklar öteki yarısı
        YP, p_, e_, bo = {"v": [], "f": []}, Y_["adim"], Y_["sira"], Y_["bosluk"]
        if duvar_ucu:                                                           # düz duvardaki makasın üstündeki dar üçgen: kendi düzleminde, desensiz
            _govde(YP, *(duvar_ucgeni(hh) for hh in (hz, hy)))
        u0, u1, s1 = cokgen.bounds[0], cokgen.bounds[2], cokgen.bounds[3]
        for r in range(int(s1 // e_) + 2):                                      # sıra r: yaprağın alt kenarı s = r × e_; tek sıralar yarım adım kayık
            n0 = math.floor((u0 - (p_ / 2 if r % 2 else 0)) / p_) - 1
            for n in range(n0, int((u1 - u0) // p_) + n0 + 4):
                uc, sb = n * p_ + (p_ / 2 if r % 2 else 0), r * e_ - e_ * Y_["sarkma"]
                # altıgen: alt düz kenar adımın üçte biri, en geniş yer bir sıra yukarıda, üst düz kenar iki sıra yukarıda (bal peteği)
                alti = Polygon([(uc - p_ / 6, sb), (uc + p_ / 6, sb), (uc + p_ / 3, sb + e_), (uc + p_ / 6, sb + 2 * e_), (uc - p_ / 6, sb + 2 * e_),
                                (uc - p_ / 3, sb + e_)]).buffer(-bo / 2, join_style=2)
                gor = alti.intersection(box(u0 - 1, sb, u1 + 1, sb + 2 * e_ * (1 - Y_["golge"]))).intersection(cokgen)   # üst bant gölgede: zemin görünür
                for parca in getattr(gor, "geoms", [gor]):
                    if parca.geom_type == "Polygon" and parca.area > 1.0:
                        halka = list(parca.exterior.coords)[:-1]
                        _govde(YP, [p3(u_, s_, hz) for u_, s_ in halka], [p3(u_, s_, hy) for u_, s_ in halka])
        P["shingle"].append({"adim": "kaplama", "sira": 300, "ad": "Yaprak shingle (antrasit) · kubbe", "kod": None, "mat": "shingle", "mesh": YP,
                    "zemin": levha(h, hz), "zemin_mat": "golge", "sirali": "sonda", **({"kert": kert} if kert else {}),
                    "satir": [["Bu parça", f"kubbe, {adlar[k]} yüz · membranın üstünde"],
                              ["Desen", "altıgen yaprak; her sıra yarım yaprak kaydırılır (Lokman, 3.12.2026). Yaprak ölçüsü gösterimdir (varsayım)"],
                              ["Liste", ls("Kubbe antrasit shingle")]]})
    return [e for a in P for e in P[a]]


def _kubbe_damlaligi(kb: dict, ls, CO: dict, Hd: float) -> list[dict]:
    """Kubbe damlalığı (BK-109, D-200; `kurallar/rehber/sac_parcalari.json › kubbe_damlaligi`). Lokman, 2 Aralık 2026 UTC: 17:27:48 "kubbenin
    üstünede damlalık geliyor"; 20:04:08 "kısa kenarını duvar uzun kenarını kubbenin çatısını doğru uzat"; 21:11:34 "bu doğru"; 21:12:17
    "yanlış olmasın koyduğun damlalık (özel mahya geniş olan) doğru". Kubbe çatısının düz duvara değdiği iki eğik hat boyunca damlalık
    (açılım 10 / 40 / 125 / 25 mm; 130°, 90°, 135°) ve mastik. 40 mm'lik kol duvarda (üst ucundaki 10 mm'lik dudak duvara yaslanır),
    125 mm'lik kol çatının üstünde duvardan dışarı, ucundaki 25 mm'lik dudak 45° aşağı. Kesit düşey (duvara dik) düzlemde.
    Duvardaki kol baş makas omegasının altında kalır (üst boşluk 1,2 cm): tepeye doğru kısalır. 125'lik kol saçak hizasında açıyla kesilir."""
    c45, c50, s50, T_ = math.sqrt(0.5), math.cos(math.radians(50)), math.sin(math.radians(50)), 0.1
    U, T2, Tw, ze, za, (ox, oy) = CO["uc"], CO["tepe"], CO["duvar_tepe"], CO["ze"], CO["za"], CO["disari"]
    za = za + _kubbe_ortu_eki(CO)                                               # damlalık shingle'ın üstünde: katmanların tepe kotu (BK-117)
    K = KUBBE_KATMAN
    h_ust = K["asik"] + K["osb"] + SAC + K["membran"] + K["shingle"]          # shingle'ın üst yüzü, yüzeye dik
    z_sinir = Hd - 3.1 - 1.2 - T_ / 2                                           # baş makas omegasının dış kanadının altı − üst boşluk
    _k = json.loads((KOK / "kurallar" / "rehber" / "sac_parcalari.json").read_text(encoding="utf-8"))["parcalar"]["kubbe_damlaligi"]["deger"]
    KOL_D, KOL_C, DUDAK_D, DUDAK_C = _k["duvar_kolu_cm"], _k["cati_kolu_cm"], _k["duvar_dudagi_cm"], _k["cati_dudagi_cm"]   # cm
    mm = lambda v: f"{v * 10:.0f}"                                              # noqa: E731
    YZ = H_KANAT + 0.02                                                         # duvarın yüzü: kubbe üstü H'nın kanadı duvardan 2 mm çıkar
    d0 = YZ + 0.1 + DUDAK_D * s50                                               # duvardaki kol duvardan bu kadar açıkta; dudağın ucu duvarda
    # BK-117 (D-212); Lokman, 6 Aralık 2026 11:40:44 UTC: "su almaması için damlalık makasın üstüne binecek". Duvardaki kol baş makas
    # omegasının çıkıntısının dışından geçer (çıkıntı + 1 mm); kolla duvar arasına mastik sıkılır.
    d0 = max(d0, KUBBE_KERT["cikinti"] + 0.1 + T_ / 2)
    d1 = d0 + KOL_C
    # çatının üst yüzü (shingle): yüzlerin ve düz duvardaki makasın üstündeki dar üçgenlerin alt zarfı
    yuzler = []
    for k in range(len(U) - 1):
        Sa, Sb = U[k], U[k + 1]
        tb = math.dist(Sa, Sb)
        ex, ey = (Sb[0] - Sa[0]) / tb, (Sb[1] - Sa[1]) / tb
        gx, gy = -ey, ex
        if gx * (T2[0] - Sa[0]) + gy * (T2[1] - Sa[1]) < 0:
            gx, gy = -gx, -gy
        yatay = (T2[0] - Sa[0]) * gx + (T2[1] - Sa[1]) * gy
        cos = yatay / math.hypot(yatay, za - ze)
        yuzler.append((Sa, (gx, gy), yatay, cos))
    hk = h_ust / min(y_[3] for y_ in yuzler) + 0.02                                  # katmanların düşey kalınlığı, en dik yüzünki: kırma hattında dik yüzün
    out = []                                                                    # katmanı ötekinin üstünde kalır; damlalık ona da girmesin
    for j, (ka, kf) in enumerate(((0, 0), (len(U) - 1, len(U) - 2))):
        Sa = U[ka]
        Lh = math.dist(Sa, Tw)
        wx, wy = (Tw[0] - Sa[0]) / Lh, (Tw[1] - Sa[1]) / Lh                    # duvar boyunca, saçaktan tepeye (yatay)
        taban = lambda vh: ze + hk + (za - ze) * vh / Lh              # noqa: E731,B023  duvar dibinde çatının üstü
        def ustu(vh, d):                                                        # noqa: B023  (vh, d) noktasında çatının üstü
            px, py = Sa[0] + vh * wx + d * ox, Sa[1] + vh * wy + d * oy         # noqa: B023
            zs = [taban(vh)]                                                    # noqa: B023
            for (S0, (gx, gy), yatay, cos) in yuzler:
                zs.append(ze + hk + (za - ze) * ((px - S0[0]) * gx + (py - S0[1]) * gy) / yatay)
            return min(zs)
        # saçak hizası: yüzün saçak kenarı duvardan vh'de ne kadar açıkta
        Sb = U[1] if ka == 0 else U[len(U) - 2]
        ew, en = (Sb[0] - Sa[0]) * wx + (Sb[1] - Sa[1]) * wy, (Sb[0] - Sa[0]) * ox + (Sb[1] - Sa[1]) * oy
        sacak = (lambda vh: vh * en / ew) if ew > 1e-6 else (lambda vh: 1e9)    # noqa: E731,B023
        P3 = lambda vh, d, z: (Sa[0] + vh * wx + d * ox, Sa[1] + vh * wy + d * oy, z)   # noqa: E731,B023
        dtip = d1 + DUDAK_C * c45
        def kesit(vh):                                                          # noqa: B023
            zb = max(taban(vh) + T_ / 2 + 0.02, ustu(vh, dtip) + DUDAK_C * c45 + T_ / 2 + 0.02)   # noqa: B023  kol duvar dibinde çatıya oturur; dudak çatıya girmez
            ust = zb + KOL_D                                                    # kol tam boy: makasa kadar çıkar, çıkıntıya geldiği yer kertilir (BK-117; boşluk görünmez)
            dis = max(d0, min(d1, sacak(vh)))                                   # noqa: B023
            return {"zb": zb, "ust": ust, "tam": zb + KOL_D <= z_sinir + 1e-9, "dis": dis, "genis": dis >= d1 - 1e-9,
                    "bosluk": zb - DUDAK_C * c45 - T_ / 2 - ustu(vh, dtip)}     # noqa: B023
        vf = d1 * ew / en if ew > 1e-6 else 0.0                                 # 125'lik kolun tam genişliğe ulaştığı yer
        f = lambda vh: z_sinir - (kesit(vh)["zb"] + KOL_D)                      # noqa: E731
        vt = Lh
        if f(Lh) < 0:                                                           # duvardaki kolun tam sığdığı son yer (ikiye bölerek)
            a, b = 0.0, Lh
            for _ in range(50):
                m = (a + b) / 2
                a, b = (m, b) if f(m) >= 0 else (a, m)
            vt = a
        # kırık yerleri: dudağın altındaki çatı yüzünün değiştiği ve dudağın kolu çatıdan kaldırdığı yerler. Kesit bu noktalarda da alınır;
        # yoksa iki kesit arasında düz giden dudak çatının kırma hattında shingle'ın içine girer
        def kirik(olc):                                                         # noqa: B023  olc(vh) → sıra no; değiştiği yerler (ikiye bölerek)
            out_, N_ = [], 240
            for q in range(N_):
                a_, b_ = Lh * q / N_, Lh * (q + 1) / N_                         # noqa: B023
                if olc(a_) == olc(b_):
                    continue
                for _ in range(40):
                    m_ = (a_ + b_) / 2
                    a_, b_ = (m_, b_) if olc(m_) == olc(a_) else (a_, m_)
                out_.append(round((a_ + b_) / 2, 4))
            return out_
        def alt_yuz(vh):                                                        # noqa: B023  dudağın ucunun altındaki yüz
            px, py = Sa[0] + vh * wx + dtip * ox, Sa[1] + vh * wy + dtip * oy   # noqa: B023
            zs = [taban(vh)] + [ze + hk + (za - ze) * ((px - S0[0]) * gx + (py - S0[1]) * gy) / yatay for (S0, (gx, gy), yatay, cos) in yuzler]   # noqa: B023
            return zs.index(min(zs))
        oturan = lambda vh: taban(vh) >= ustu(vh, dtip) + DUDAK_C * c45        # noqa: E731,B023  kol duvar dibinde mi oturuyor, dudak mı kaldırıyor
        ist = sorted({0.0, Lh, round(vf, 4), round(vt, 4), *kirik(alt_yuz), *kirik(oturan), *[Lh * q / 24 for q in range(1, 24)]})
        Lu = Lh                                                                 # damlalık tepeye kadar devam eder; makasa geldiği yer kertilir (BK-117, `_kubbe_kerti`)

        def dort(vh, p, q):                                                     # noqa: B023  kesitin bir kolu (orta çizgi p→q), sac kalınlığında dörtgen
            bx, bz = q[0] - p[0], q[1] - p[1]
            bl = math.hypot(bx, bz) or 1.0
            nx, nz = -bz / bl * T_ / 2, bx / bl * T_ / 2
            return [P3(vh, p[0] - nx, p[1] - nz), P3(vh, q[0] - nx, q[1] - nz), P3(vh, q[0] + nx, q[1] + nz), P3(vh, p[0] + nx, p[1] + nz)]   # noqa: B023
        M = {"v": [], "f": []}
        for v0, v1 in zip(ist, ist[1:]):
            k0, k1 = kesit(v0), kesit(v1)
            _govde(M, dort(v0, (d0, k0["ust"]), (d0, k0["zb"])), dort(v1, (d0, k1["ust"]), (d0, k1["zb"])))                 # duvardaki kol
            if True:                                                                                                          # duvardaki dudak (kertte kesilir)
                _govde(M, dort(v0, (d0 - DUDAK_D * s50, k0["ust"] + DUDAK_D * c50), (d0, k0["ust"])),
                       dort(v1, (d0 - DUDAK_D * s50, k1["ust"] + DUDAK_D * c50), (d0, k1["ust"])))
            if k1["dis"] > d0 + 0.3:                                                                                         # çatıdaki kol (saçakta açıyla kesik)
                _govde(M, dort(v0, (d0, k0["zb"]), (max(k0["dis"], d0 + 0.05), k0["zb"])), dort(v1, (d0, k1["zb"]), (k1["dis"], k1["zb"])))
            if v0 >= vf - 1e-6:                                                                                               # çatıdaki dudak (tam genişlikte)
                _govde(M, dort(v0, (d1, k0["zb"]), (dtip, k0["zb"] - DUDAK_C * c45)), dort(v1, (d1, k1["zb"]), (dtip, k1["zb"] - DUDAK_C * c45)))
        L = math.hypot(Lu, (za - ze) * Lu / Lh)
        yuz = "soldaki" if j == 0 else "sağdaki"
        out.append({"adim": "kaplama", "sira": 310 + j, "ad": "Z damlalık", "kod": None, "mat": "damla", "mesh": M, "sirali": "sonda", "kert": _kubbe_kerti(CO, Hd),
                    "satir": [["Bu parça", f"kubbe çatısı, {yuz} yüz · düz duvar boyunca {L:.0f} cm"],
                              ["Kesit", f"{mm(DUDAK_D)} / {mm(KOL_D)} / {mm(KOL_C)} / {mm(DUDAK_C)} mm; açılar 130°, 90°, 135° (sac açılım dosyası)"],
                              ["Yön", f"{mm(KOL_D)} mm'lik kısa kol duvarda, {mm(KOL_C)} mm'lik uzun kol kubbe çatısının üstünde (Lokman, 2.12.2026)"],
                              ["Montaj", "duvardaki kolun üst dudağı duvara yaslanır, damlalık vidayla sıkıştırılır; çatıdaki kolun dudağı shingle'a iner"],
                              ["Görev", "duvardan süzülen suyu kubbe çatısının üstüne akıtır"],
                              ["Kesim", f"saçak hizasında {mm(KOL_C)} mm'lik kol açıyla kesilir (ilk {vf:.0f} cm); duvardaki kol tepeye, makasa kadar çıkar ve baş makas omegasının çıkıntısının üstüne biner; kolun dudağı çıkıntının yerinde kertilir (son {Lh - vt:.0f} cm)"],
                              ["Liste", ls("Özel mahya")]]})
        Mm = {"v": [], "f": []}
        for v0, v1 in zip(ist, ist[1:]):
            k0, k1 = kesit(v0), kesit(v1)
            _govde(Mm, [P3(v0, YZ, k0["ust"] - 1.6), P3(v0, d0 - T_ / 2 - 0.02, k0["ust"] - 1.6), P3(v0, d0 - T_ / 2 - 0.02, k0["ust"] - 0.2), P3(v0, YZ, k0["ust"] - 0.2)],
                   [P3(v1, YZ, k1["ust"] - 1.6), P3(v1, d0 - T_ / 2 - 0.02, k1["ust"] - 1.6), P3(v1, d0 - T_ / 2 - 0.02, k1["ust"] - 0.2), P3(v1, YZ, k1["ust"] - 0.2)])
        out.append({"adim": "kaplama", "sira": 320 + j, "ad": "Silikonize mastik", "kod": None, "mat": "dubel", "mesh": Mm, "sirali": "sonda", "kert": _kubbe_kerti(CO, Hd),
                    "satir": [["Bu parça", f"duvarla Z damlalık arasına sıkılır (kubbe çatısı, {yuz} yüz)"]]})
    return out


def _kubbe_saga(kb: dict) -> dict:
    """BK-116: ön cephedeki kubbenin sanal eksendeki kaydı. Düzlem 90° döner, (x, y) → (−y, x): ön duvar sağ duvar olur, dışarısı +x.
    Dönme aynalamaz: panoların sırası, sağı ve solu aynı kalır. 63 m² evin onaylı kubbe kodu (M-21) bu kayıtla aynen koşar; çıkan
    parçaları `sahne.js` geri döndürür (`e.don`). Başka cephe açık hata verir (`_kubbe_karkasli`)."""
    R = lambda q: [-q[1], q[0]]                                                 # noqa: E731
    k = dict(kb, cephe="sag", yon="y")
    for a in ("dis", "ic", "bant", "sacak"):
        k[a] = [R(q) for q in kb[a]]
    k["tepe"] = R(kb["tepe"])
    k["panolar"] = [dict(q, dis_kenar=[R(u) for u in q["dis_kenar"]], disari=R(q["disari"])) for q in kb["panolar"]]
    x0, y0, x1, y1 = kb["taban"]
    k["taban"] = [-y1, x0, -y0, x1]
    return k


def _kubbe_yuz_adlari(kb: dict) -> list[str]:
    """Kubbenin üç yüzünün adı, dışarıdan bakışla (panoların adlarıyla aynı: sağdaki, karşıdaki, soldaki)."""
    on = next(q for q in kb["panolar"] if q["tur"] == "on")
    sag = (-on["disari"][1], on["disari"][0])
    orta_ = lambda q: ((q["dis_kenar"][0][0] + q["dis_kenar"][1][0]) / 2, (q["dis_kenar"][0][1] + q["dis_kenar"][1][1]) / 2)   # noqa: E731
    return ["karşıdaki" if q["tur"] == "on" else
            "sağdaki" if (orta_(q)[0] - orta_(on)[0]) * sag[0] + (orta_(q)[1] - orta_(on)[1]) * sag[1] > 0 else "soldaki" for q in kb["panolar"]]


def _kubbede(ifc_yolu: Path, ad: str, kb: dict) -> bool:
    from .veri import ifc_kutulari
    k = ifc_kutulari(ifc_yolu, "^" + re.escape(ad) + "$").get(ad)
    if not k:
        return False
    xs = [p[0] for p in kb["dis"]]
    ys = [p[1] for p in kb["dis"]]
    return min(xs) - 15 <= (k[0] + k[3]) / 2 <= max(xs) + 15 and min(ys) - 15 <= (k[1] + k[4]) / 2 <= max(ys) + 15
