"""İE-04 · Bayi plan görseli: İş Emri'nden telefonda okunur, üstten, ölçülü şematik kat planı (PNG).

Aynı İş Emri'nden Motor'un kurduğu geometriyle çizilir (motor.geometry.kur); ayrı bir geometri yoktur. PDF'e ve DXF'e
dokunmaz. Oda adı ve net m², dış ölçüler, pencere ve kapılar, veranda ve açık kenarlar görünür. Şematiktir; üretim çizimi
değildir (altına yazılır). Bileşik görsel: seçenek mesajı için en çok üç adayın planı yan yana, puanlarıyla.
"""
from __future__ import annotations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Arc, Polygon as MPolygon

from . import geometry as G
from . import tefris as TF

RENK = {"salon": "#f3e7d3", "mutfak": "#f3e7d3", "hol": "#efefef", "yatak_odasi": "#dbe7f3", "banyo": "#d5ecec", "depo": "#e9e9e9",
        "teknik": "#e9e9e9", "calisma": "#dbe7f3", "giyinme": "#dbe7f3", "veranda": "#f7f1e6", "balkon": "#f7f1e6", "teras": "#f7f1e6",
        "sundurma": "#f7f1e6"}
DUVAR = "#2b2b2b"; PENCERE = "#4f93c8"; KAPI = "#8a6d3b"; OLCU = "#555555"


def _fmt(cm: float) -> str:
    """Ölçü yazısı DXF ve PDF'teki gibi; tek kaynak `dxf_out.fmt` (en çok iki ondalık, sondaki sıfırlar atılır, ondalık virgül:
    951,25 · 647,5 · 763). Eskiden burada tek ondalık vardı: 951,25 "951,2", 835,75 "835,8" yazılıyordu (BK-42; Lokman, 15.11.2026
    21:50 kartı "Evet, iş açılsın"). Yerel içe aktarma: `dxf_out` ezdxf'i yükler, görsel modülünün yüklenişi hafif kalır."""
    from .dxf_out import fmt
    return fmt(cm)


def _mentese_a0_ucunda(ac, kapi_mantik: bool = False) -> bool:
    """Menteşe boşluğun a0 (−x / ön) ucunda mı. DXF'teki sözleşmeyle aynı (`G.mentese_ucu`: menteşe adı, açılma yönünde yürürken sol / sağ).
    Eskiden "sol" her zaman a0 sayılıyordu; −y ve +x yönüne açılan iç kapılarda kanat DXF'e göre ters çiziliyordu (geometri hakemi, 13.10.2026, Ö4).
    Dış kapıda DXF sembolü yalnız `dizilim.kapi: mantik` varken menteşeye göre aynalanır (`dxf_out.py` `dis_ayna`); yoksa eski kural sürer
    (BK-12 geometri hakemi 2. tur: ayna planlarda giriş kapısı DXF ile ters düşmesin)."""
    if not ac.icine_normal or (ac.tur == "dis_kapi" and not kapi_mantik):
        return (ac.mentese or "sag") == "sol"
    return G.mentese_ucu(ac) == 0


def plan_gorseli(ie: dict, yol: Path, v: dict | None = None, genislik_px: int = 1400) -> Path:
    """İş Emri → PNG. v: Motor doğrulaması (validation.json; rooms_m2 varsa net alanlar oradan, yoksa geometriden)."""
    ie = G.vadili_veranda(ie)                      # BK-140 (D-244): saçak duvarındaki veranda beşiği ana çatının cumbası
    plan = G.kur(ie)
    kapi_mantik = ((ie.get("yapi") or {}).get("dizilim") or {}).get("kapi") == "mantik"
    W, H = plan.W, plan.H
    rooms = (v or {}).get("rooms_m2") or {}
    pay = 120.0                                  # ölçü çizgileri için kenar payı (cm)
    bx0, by0, bx1, by1 = 0.0, 0.0, W, H          # çerçeve: gövde ve taşan verandalar (BK-14; veranda yoksa gövde, eskisi gibi)
    for v_ in plan.dis_verandalar:
        x0, y0, x1, y1 = v_["rect"]; bx0, by0, bx1, by1 = min(bx0, x0), min(by0, y0), max(bx1, x1), max(by1, y1)
    for kb in plan.kubbeler:                     # İE-29: kubbe gövdenin dışında
        bx0, by0 = min([bx0] + [p_[0] for p_ in kb["dis"]]), min([by0] + [p_[1] for p_ in kb["dis"]])
        bx1, by1 = max([bx1] + [p_[0] for p_ in kb["dis"]]), max([by1] + [p_[1] for p_ in kb["dis"]])
    fig_w = genislik_px / 100
    fig = plt.figure(figsize=(fig_w, fig_w * (by1 - by0 + 2 * pay + 90) / (bx1 - bx0 + 2 * pay)), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_aspect("equal"); ax.axis("off")
    ax.set_xlim(bx0 - pay, bx1 + pay); ax.set_ylim(by0 - pay - 60, by1 + pay + 30)
    # mahaller
    esyalar = TF.yerlestir(plan)                 # İE-54 (D-295): mobilya yalnız `cikti.tefris` yazan planda (yoksa boş liste)
    tefrisli = TF.banyolar(esyalar)              # yazısı tek satır, pencere ölçüsü dışarıda olan odalar
    mobilyali = {e["mahal"] for e in esyalar if e["tur"] in TF.TASINIR} - tefrisli      # İE-54 (D-297): yazısı iki satır, yeri eşyaların arasında; pencere ölçüsü dışarıda
    mutfak = [e for e in esyalar if e["tur"] in TF.ODA_ESYASI["mutfak"]]        # İE-54 (D-296)
    etiketler = []                               # (oda çokgeni, ad yazısı, m² yazısı, ad yazısının y'si): çizimden sonra sığdırılır
    tek_satir = []                               # İE-54: mobilyalı odanın tek satır yazısı ("BANYO · 3,4 m²"): yeri çizimden sonra seçilir
    for ad, m in plan.mahaller.items():
        poly = m.poly
        if poly is None or poly.is_empty:
            continue
        if m.ek:                                 # İE-29: kubbenin içi mahalin
            from shapely.ops import unary_union
            poly = unary_union([poly] + m.ek)
        polys = list(poly.geoms) if hasattr(poly, "geoms") else [poly]
        for pg in polys:
            xs, ys = pg.exterior.xy
            ax.fill(xs, ys, color=RENK.get(m.tur, "#eeeeee"), zorder=1,
                    hatch="//" if m.acik else None, edgecolor="#c9b99b" if m.acik else "none", linewidth=0)
        c = poly.representative_point()
        alan = rooms.get(ad, m.alan_m2)
        if ad in tefrisli:
            t = ax.text(c.x, c.y, f"{ad} · {float(alan):.1f} m²".replace(".", ","), ha="center", va="center", fontsize=10, color="#1f1f1f",
                        zorder=7, fontweight="bold")
            tek_satir.append((ad, poly, [t]))
            continue
        t_ad = ax.text(c.x, c.y + 14, ad, ha="center", va="center", fontsize=10, color="#1f1f1f", zorder=5, fontweight="bold")
        t_alan = ax.text(c.x, c.y - 16, f"{float(alan):.1f} m²".replace(".", ","), ha="center", va="center", fontsize=9.5, color="#333333", zorder=5)
        if ad in mobilyali:
            tek_satir.append((ad, poly, [t_ad, t_alan]))
            continue
        etiketler.append((poly, t_ad, t_alan, c.y + 14))
    # açık kenarlar (veranda profili): kesik çizgi
    for (x0, y0, x1, y1, *_r) in plan.acik_kenarlar:
        ax.plot([x0, x1], [y0, y1], color="#b59a6a", linestyle=(0, (4, 3)), linewidth=1.6, zorder=3)
    # duvarlar ve köşeler
    for d in plan.duvarlar:
        for p in d.panolar:
            for (x0, y0, x1, y1) in p.rects():
                ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=DUVAR, edgecolor=DUVAR, linewidth=0.5, zorder=4))
            for ac_ in p.aciklar:                           # D-46: karkaslı panoda birden çok açıklık
                if ac_.tur == "kubbe":                    # İE-29: kubbenin tabanı boşluk; kubbe aşağıda
                    continue
                x0, y0, x1, y1 = p.bosluk_dortgeni(ac_)
                if ac_.tur == "pencere":
                    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor="white", edgecolor=PENCERE, linewidth=1.2, zorder=4))
                    disarida = ac_.mahal in tefrisli | mobilyali        # İE-54 (D-295): banyoda pencere ölçüsü duvarın dışında, eşyaya binmez
                    if d.yon == "x":
                        ust = (d.c < H / 2) != disarida
                        ax.plot([x0, x1], [(y0 + y1) / 2] * 2, color=PENCERE, linewidth=1.0, zorder=5)
                        ax.text((x0 + x1) / 2, y1 + 9 if ust else y0 - 9, ac_.olcu, ha="center", va="bottom" if ust else "top",
                                fontsize=7, color=PENCERE, zorder=5)
                    else:
                        sagda = (d.c < W / 2) != disarida
                        ax.plot([(x0 + x1) / 2] * 2, [y0, y1], color=PENCERE, linewidth=1.0, zorder=5)
                        ax.text(x1 + 9 if sagda else x0 - 9, (y0 + y1) / 2, ac_.olcu, ha="left" if sagda else "right", va="center",
                                fontsize=7, color=PENCERE, rotation=90, zorder=5)
                else:
                    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor="white", edgecolor="white", linewidth=0.5, zorder=4))
                    if ac_.tur == "gecis":                 # İE-24: kapısız geçiş (merdiven ağzı) boşluktur, kanat yayı çizilmez (DXF'te de "OPEN")
                        continue
                    w = ac_.genislik
                    if d.yon == "x":
                        yon = 1 if (ac_.icine_normal or "+y").endswith("y") and (ac_.icine_normal or "+y").startswith("+") else -1
                        cx = x0 if _mentese_a0_ucunda(ac_, kapi_mantik) else x1
                        ax.add_patch(Arc((cx, (y0 + y1) / 2), 2 * w, 2 * w, angle=0, theta1=0 if (cx == x0 and yon > 0) else (90 if (cx == x1 and yon > 0) else (180 if cx == x1 else 270)),
                                         theta2=(90 if (cx == x0 and yon > 0) else (180 if (cx == x1 and yon > 0) else (270 if cx == x1 else 360))), color=KAPI, linewidth=1.0, zorder=5))
                    else:
                        yon = 1 if (ac_.icine_normal or "+x").startswith("+") else -1
                        cy = y0 if _mentese_a0_ucunda(ac_, kapi_mantik) else y1
                        ax.add_patch(Arc(((x0 + x1) / 2, cy), 2 * w, 2 * w, angle=0, theta1=0 if (cy == y0 and yon > 0) else (270 if (cy == y1 and yon > 0) else (90 if cy == y0 else 180)),
                                         theta2=(90 if (cy == y0 and yon > 0) else (360 if (cy == y1 and yon > 0) else (180 if cy == y0 else 270))), color=KAPI, linewidth=1.0, zorder=5))
    for k in plan.koseler:
        x0, y0, x1, y1 = k.rect
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=DUVAR, edgecolor=DUVAR, linewidth=0.5, zorder=4))
    for kb in plan.kubbeler:                     # İE-29: kubbe (bant duvar renginde, üç panonun ortasında pencere)
        ax.add_patch(MPolygon(kb["bant"], closed=True, facecolor=DUVAR, edgecolor=DUVAR, linewidth=0.5, zorder=4))
        for q in kb["panolar"]:
            (ax_, ay_), (bx_, by_) = q["dis_kenar"]; (vx, vy), (nx, ny) = q["boyunca"], q["disari"]
            mx, my = (ax_ + bx_) / 2 - nx * G.T_DIS / 2, (ay_ + by_) / 2 - ny * G.T_DIS / 2
            w, t = G.pencere_kurali(q["pencere"]).en / 2, G.T_DIS / 2
            kose = [(mx + sa * vx * w + sb * nx * t, my + sa * vy * w + sb * ny * t) for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            ax.add_patch(MPolygon(kose, closed=True, facecolor="white", edgecolor=PENCERE, linewidth=1.2, zorder=4))
            ax.plot([mx - vx * w, mx + vx * w], [my - vy * w, my + vy * w], color=PENCERE, linewidth=1.0, zorder=5)
            ax.text(mx + nx * 22, my + ny * 22, q["pencere"], ha="center", va="center", fontsize=7, color=PENCERE, zorder=5)
    for (x0, y0, x1, y1) in plan.dikmeler:
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor="#6b5b45", edgecolor="#6b5b45", zorder=4))
    for e in esyalar:                            # İE-54 (D-295): mobilya çizgileri (yer ve biçim A4 çizimiyle aynı kaynaktan)
        for q in TF.cizgiler(e):
            ax.plot([a for a, _ in q], [b for _, b in q], color=TF.KURAL["gorsel_rengi"], linewidth=1.0, zorder=6, solid_capstyle="round")
    for _e, _kisa, acik, (x, y) in TF.makine_yazilari(esyalar):
        ax.text(x, y, acik, ha="center", va="center", fontsize=YAZI_EN_KUCUK_PT, color=TF.KURAL["gorsel_rengi"], zorder=7)
    # dış ölçüler
    oy = by0 - pay * 0.55
    ax.annotate("", xy=(0, oy), xytext=(W, oy), arrowprops=dict(arrowstyle="|-|", color=OLCU, lw=1.0, mutation_scale=4), zorder=6)
    ax.text(W / 2, oy - 12, f"{_fmt(W)} cm", ha="center", va="top", fontsize=9.5, color=OLCU, zorder=6)
    ox = bx0 - pay * 0.55
    ax.annotate("", xy=(ox, 0), xytext=(ox, H), arrowprops=dict(arrowstyle="|-|", color=OLCU, lw=1.0, mutation_scale=4), zorder=6)
    ax.text(ox - 12, H / 2, f"{_fmt(H)} cm", ha="right", va="center", fontsize=9.5, color=OLCU, rotation=90, zorder=6)
    # başlık ve not
    no = ie.get("is_emri_no", ""); rev = int(ie.get("revizyon") or 1)
    ax.text(W / 2, by1 + pay * 0.55, f"{no} · r{rev:02d} · {plan.nx:g}×{plan.ny:g} pano ({_fmt(W)}×{_fmt(H)} cm)", ha="center", va="center", fontsize=11,
            color="#1f1f1f", fontweight="bold", zorder=6)
    ax.text(W / 2, by0 - pay - 42, "Şematik kat planı · net alanlar m² · ölçüler cm · üretim çizimi değildir; ölçülü plan PDF'te", ha="center", va="center",
            fontsize=8, color="#666666", zorder=6)
    if any(e["tur"] in TF.TASINIR for e in esyalar):     # İE-54 (D-297)
        ax.text(W / 2, by0 - pay - 18, TF.MOBILYA["not"], ha="center", va="center", fontsize=10, color=TF.KURAL["gorsel_rengi"], zorder=6)
    if G.yeni_anahtar_var(ie):                   # anahtarsız İş Emri (P6001, 6×8, Yan) bayt bayt eski yoldan (İE-11)
        try:
            _mahal_yazilarini_sigdir(fig, ax, etiketler, _duvar_ve_pencereler(plan, mutfak))
        except Exception as e:                   # sığdırma hatası görseli düşürmez; görsel yine yazılır
            import warnings
            warnings.warn(f"plan görseli: mahal yazısı sığdırılamadı ({type(e).__name__}: {e})")
    if tek_satir:
        _tefrisli_yazilar(fig, ax, tek_satir, _duvar_ve_pencereler(plan), esyalar, {ad: TF.yazi_engelleri(plan, ad) for ad in sorted(tefrisli | mobilyali)})
    yol = Path(yol); yol.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(yol, dpi=100, facecolor="white"); plt.close(fig)
    return yol


def _tefrisli_yazilar(fig, ax, tek_satir, duvar, esyalar, kanatlar: dict) -> None:
    """İE-54 (D-295; taşınabilir eşyalı odada ad ve m² alt alta, birlikte kayar, D-297): mobilyalı odanın yazısı odanın içinde; duvara, pencere ölçüsüne, mobilyaya ve kapı kanadının yoluna binmeyen, oda
    ortasına en yakın yere konur. Öyle yer yoksa yazı 0,5 pt adımla küçülür (en az `YAZI_EN_KUCUK_PT`); hiç sığmazsa en az bineni kalır."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    rnd = fig.canvas.get_renderer(); ters = ax.transData.inverted()

    def alan(t):
        bb = t.get_window_extent(rnd)
        (x0, y0), (x1, y1) = ters.transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
        return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)
    engel = unary_union([duvar] + [box(*e["kutu"]) for e in esyalar] + [box(*alan(t)) for t in ax.texts if t.get_color() == PENCERE])
    for ad, poly, grup in tek_satir:
        yaylar = unary_union(kanatlar.get(ad, []))
        if len(grup) == 2:
            _iki_satir_yaz(grup, poly.difference(engel), poly, alan, yaylar)
            continue
        t = grup[0]
        bos = poly.difference(engel).difference(yaylar); x0, y0, x1, y1 = poly.bounds; c = poly.centroid
        en_iyi = None
        for fs in [t.get_fontsize() - 0.5 * i for i in range(int((t.get_fontsize() - YAZI_EN_KUCUK_PT) * 2) + 1)]:
            t.set_fontsize(fs); k = alan(t); w, h = (k[2] - k[0]) / 2 + 2, (k[3] - k[1]) / 2 + 2      # 2 cm nefes payı
            n, m = int((x1 - x0) / 3) + 1, int((y1 - y0) / 3) + 1
            for x, y in sorted(((x0 + 3 * i, y0 + 3 * j) for i in range(n) for j in range(m)), key=lambda p: ((p[0] - c.x) ** 2 + (p[1] - c.y) ** 2, p)):
                tasma = box(x - w, y - h, x + w, y + h).difference(bos).area
                if en_iyi is None or tasma < en_iyi[0] - 1e-6:
                    en_iyi = (tasma, x, y, fs)
                if tasma <= 1e-6:
                    break
            if en_iyi[0] <= 1e-6:
                break
        t.set_fontsize(en_iyi[3]); t.set_position((en_iyi[1], en_iyi[2]))


def _iki_satir_yaz(grup, bos, poly, alan, yaylar) -> None:
    """İE-54 (D-297): odanın adı ve altındaki m², aralarındaki uzaklık aynı kalarak, oda ortasına en yakın boş yere birlikte kayar; eşyadan 10 cm
    uzakta durur, kapının yayına (`yaylar`) değmez. Boş yer yoksa iki yazı 0,5 pt adımla birlikte küçülür (en az `YAZI_EN_KUCUK_PT`); hiç sığmazsa en az bineni kalır."""
    from shapely.geometry import box
    boylar, yerler = [t.get_fontsize() for t in grup], [t.get_position() for t in grup]
    c = poly.centroid
    x0, y0, x1, y1 = poly.bounds
    adaylar = sorted(((x0 + 3 * i, y0 + 3 * j) for i in range(int((x1 - x0) / 3) + 1) for j in range(int((y1 - y0) / 3) + 1)),
                     key=lambda p: ((p[0] - c.x) ** 2 + (p[1] - c.y) ** 2, p))
    orta = (yerler[0][1] + yerler[1][1]) / 2
    en_iyi = None
    for kucuk in [0.5 * i for i in range(int((min(boylar) - YAZI_EN_KUCUK_PT) * 2) + 1)]:
        for t, fs in zip(grup, boylar):
            t.set_fontsize(fs - kucuk)
        K = [alan(t) for t in grup]
        n = TF.MOBILYA["yazi_payi_cm"]                                          # yazının çevresinde boş kalan pay
        g = (min(k[0] for k in K) - yerler[0][0] - n, min(k[1] for k in K) - orta - n, max(k[2] for k in K) - yerler[0][0] + n, max(k[3] for k in K) - orta + n)
        for x, y in adaylar:
            tasma = box(x + g[0], y + g[1], x + g[2], y + g[3]).difference(bos).area + sum(
                box(k[0] - yerler[0][0] + x, k[1] - orta + y, k[2] - yerler[0][0] + x, k[3] - orta + y).intersection(yaylar).area for k in K)
            if en_iyi is None or tasma < en_iyi[0] - 1e-6:
                en_iyi = (tasma, x, y, kucuk)
            if tasma <= 1e-6:
                break
        if en_iyi[0] <= 1e-6:
            break
    if en_iyi[0] > 1e-6:
        import warnings
        warnings.warn(f"plan görseli: {grup[0].get_text()} yazısı için eşyaların arasında boş yer yok; en az binen yere yazıldı")
    for t, fs, (_x, y) in zip(grup, boylar, yerler):
        t.set_fontsize(fs - en_iyi[3])
        t.set_position((en_iyi[1], en_iyi[2] + y - orta))


YAZI_EN_KUCUK_PT = 7.0                           # mahal yazısı en çok bu boya küçülür (pencere ölçüsü yazısının boyu)


def _duvar_ve_pencereler(plan, esyalar=()):
    """Plan görselinde yazının binmemesi gereken koyu ve mavi yerler: duvar panoları, köşeler, kubbe bandı, dikmeler, pencere boşlukları;
    verilirse mobilya (İE-54)."""
    from shapely.geometry import box, Polygon as SPolygon
    from shapely.ops import unary_union
    parcalar = []
    for d in plan.duvarlar:
        for p in d.panolar:
            parcalar += [box(*r) for r in p.rects()]
            parcalar += [box(*p.bosluk_dortgeni(a)) for a in p.aciklar if a.tur == "pencere"]
    parcalar += [box(*k.rect) for k in plan.koseler] + [box(*r) for r in plan.dikmeler]
    parcalar += [SPolygon(kb["bant"]) for kb in plan.kubbeler] + [box(*e["kutu"]) for e in esyalar]
    return unary_union(parcalar) if parcalar else None


def _mahal_yazilarini_sigdir(fig, ax, etiketler, engel) -> None:
    """Mahal adı ve m² yazısı odanın içine sığmıyorsa (oda dışına, duvara, pencereye ya da pencere ölçüsü yazısına taşıyorsa) önce küçülür
    (en az `YAZI_EN_KUCUK_PT`), yine sığmazsa ad bir boşluktan iki satıra bölünür; hiçbiri sığmazsa en az taşanı kalır.
    Sığan yazıya dokunulmaz: o görsel bayt bayt eskisi gibidir. Ölçü çizimden sonra, yazı tipinin gerçek genişliğiyle
    alınır; sunucunun yazı tipi (DejaVu Sans) dar ıslak hacimde 10 pt kalın adı komşu odaya taşırıyordu (PA-33'ün
    95 cm'lik iki banyosu, 15.11.2026). Geometri ve yazının yeri (oda içindeki nokta) değişmez."""
    from shapely.geometry import box
    if not etiketler:
        return
    rnd = fig.canvas.get_renderer(); ters = ax.transData.inverted()

    def kutu(t):
        bb = t.get_window_extent(rnd)
        (x0, y0), (x1, y1) = ters.transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
        return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))

    def tasan(t, ic):                            # oda dışında kalan yazı alanı (cm²); 0,01 cm²'nin altı kenar teması, sayılmaz
        a = kutu(t).difference(ic).area
        return a if a > 0.01 else 0.0

    def boylar(bas):
        n = int(round((bas - YAZI_EN_KUCUK_PT) / 0.5))
        return [bas - 0.5 * i for i in range(n + 1)]

    from shapely.ops import unary_union
    pencere_yazilari = [kutu(t) for t in ax.texts if t.get_color() == PENCERE]     # pencere ölçüsü yazısı da engeldir
    engel = unary_union(([engel] if engel is not None else []) + pencere_yazilari) if pencere_yazilari else engel
    for poly, t_ad, t_alan, y_ad in etiketler:
        ic = poly.difference(engel) if engel is not None else poly
        if ic.is_empty:
            continue
        # m² yazısı: yalnız küçülür
        if tasan(t_alan, ic) > 0:
            bas = t_alan.get_fontsize(); en_iyi = (tasan(t_alan, ic), bas)
            for fs in boylar(bas)[1:]:
                t_alan.set_fontsize(fs); s = tasan(t_alan, ic)
                if s < en_iyi[0]:
                    en_iyi = (s, fs)
                if s == 0:
                    break
            t_alan.set_fontsize(en_iyi[1])
        # ad: önce küçülür, sonra iki satır (alt satırın altı tek satırın altında kalır, m² yazısına inmez)
        if tasan(t_ad, ic) == 0:
            continue
        metin = t_ad.get_text(); bas = t_ad.get_fontsize(); x = t_ad.get_position()[0]
        adaylar = [(metin, fs) for fs in boylar(bas)[1:]]
        sozler = metin.split(" ")
        bolumler = sorted((" ".join(sozler[:i]) + "\n" + " ".join(sozler[i:]) for i in range(1, len(sozler))),
                          key=lambda m: max(len(s) for s in m.split("\n")))
        adaylar += [(m, fs) for m in bolumler for fs in boylar(bas)]
        en_iyi = (tasan(t_ad, ic), metin, bas, y_ad)
        for m, fs in adaylar:
            t_ad.set_text(metin); t_ad.set_fontsize(fs); t_ad.set_position((x, y_ad))
            alt = kutu(t_ad).bounds[1]
            y = y_ad
            if "\n" in m:
                t_ad.set_text(m)
                y = y_ad + (alt - kutu(t_ad).bounds[1])
                t_ad.set_position((x, y))
            s = tasan(t_ad, ic)
            if s < en_iyi[0]:
                en_iyi = (s, m, fs, y)
            if s == 0:
                break
        _s, m, fs, y = en_iyi
        t_ad.set_text(m); t_ad.set_fontsize(fs); t_ad.set_position((x, y))


CATI_GORUNUSLERI = ("on", "sol")           # İE-37: çatı görselinde ön görünüş üstte, sol görünüş altta (kalkan, kırma ve cumba ikisinde ayrılır)
CATI_ZOOM = 4.0                              # pt → px (A4 bayi sayfasından kırpma; ~1150 px genişlik)


def cati_gorseli(pdf: Path, yerler: dict, yol: Path, gorunusler: tuple = CATI_GORUNUSLERI) -> Path:
    """İE-37 · çatı seçeneği görseli: Motor'un ön onay PDF'inden (`dxf_out.uret`, M-02) ön ve sol görünüş, alt alta (PNG). Görünüşler
    sayfadaki bölgelerinden (`dxf_out.uret(bolge_yerleri=)`, mm) kırpılır; yeniden çizilmez. Çatı seti görselinde kart budur
    (`bilesik_gorsel`); plan aynı olduğundan kat planı konmaz. Aynı PDF'ten aynı bayt."""
    import fitz
    from PIL import Image
    mm = 72 / 25.4
    parcalar = []
    with fitz.open(str(pdf)) as d:
        sayfa = d[0]
        for ad in gorunusler:
            if ad not in yerler:
                raise ValueError(f"çatı görseli: PDF'te {ad} görünüşü yok (bölgeler: {', '.join(sorted(yerler))})")
            x, y, w, h = (float(v) for v in yerler[ad])
            pix = sayfa.get_pixmap(matrix=fitz.Matrix(CATI_ZOOM, CATI_ZOOM), clip=fitz.Rect(x * mm, y * mm, (x + w) * mm, (y + h) * mm), alpha=False)
            parcalar.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    ara = 24
    W = max(p.width for p in parcalar); H = sum(p.height for p in parcalar) + ara * (len(parcalar) - 1)
    img = Image.new("RGB", (W, H), "white"); y = 0
    for p in parcalar:
        img.paste(p, ((W - p.width) // 2, y)); y += p.height + ara
    yol = Path(yol); yol.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(yol), "PNG", optimize=True)
    return yol


def _tr(x) -> str:
    """Türkçe sayı: 74.33 → "74,3", 88.0 → "88" (Lokman, 12.10.2026 göz denetimi: "74,3 m²")."""
    try:
        s = f"{float(x):.1f}".replace(".", ",")
    except (TypeError, ValueError):
        return str(x)
    return s[:-2] if s.endswith(",0") else s


def kart_altyazisi(a: dict) -> list[str]:
    """Seçenek görselinde kartın alt yazı satırları. Prefabrik: bugünkü tek satır (değişmez). Çelik (`motor == genel`, İE-08): iki satır —
    m² Türkçe biçimde ("88 m² katalog · kapalı 74,3 m²") ve çatı adı ("Çatı: Beşik + cumba, doğu ucu kırma"); kesilmez, çizimde sığdırılır.
    İE-37: prefabrik çatı setinin kartı (`cati_karti`, worker işaretler) önce çatı adı ("Çatı: Kırma"), sonra m²; iki satır, sığdırılır."""
    m2 = a.get("katalog_m2"); kapali = a.get("kapali_m2")
    cati = (a.get("sunum") or {}).get("cati_adi") if isinstance(a.get("sunum"), dict) else None     # çelik: çatı adı (K/L farkı)
    if a.get("cati_karti") and a.get("motor") != "genel":                  # İE-37: prefabrik çatı setinde kart çatıyı söyler, m² ikinci satırda
        return [s for s in ((f"Çatı: {cati}" if cati else ""),
                            (f"{_tr(m2)} m² katalog" if m2 is not None else "") + (f" · kapalı {_tr(kapali)} m²" if kapali is not None else "")) if s]
    if a.get("motor") == "genel":
        satirlar = [(f"{_tr(m2)} m² katalog" if m2 is not None else "") + (f" · kapalı {_tr(kapali)} m²" if kapali is not None else "")]
        if cati:
            satirlar.append(f"Çatı: {cati}")
        return [s.strip(" ·") for s in satirlar if s.strip(" ·")]
    satir = (f"{m2:g}" if isinstance(m2, (int, float)) else f"{m2}") + " m² katalog" + (f" · kapalı {kapali}" if kapali is not None else "")
    if cati:
        satir = f"{cati} · {satir}"
    return [satir[:44]]


def _sigdir(d, metin: str, font_yol: str, boy: int, genislik: int, en_kucuk: int = 12):
    """Metni verilen genişliğe sığdırır: önce yazı boyu küçülür (en az `en_kucuk`), yine sığmazsa sonu "…" ile kısalır. (font, metin) döner."""
    from PIL import ImageFont
    for b in range(boy, en_kucuk - 1, -1):
        f = ImageFont.truetype(font_yol, b)
        if d.textlength(metin, font=f) <= genislik:
            return f, metin
    f = ImageFont.truetype(font_yol, en_kucuk); m = metin
    while m and d.textlength(m + "…", font=f) > genislik:
        m = m[:-1]
    return f, (m.rstrip() + "…") if m != metin else metin


def bilesik_gorsel(adaylar: list[dict], yol: Path, baslik: str = "", panel_px: int = 460) -> Path | None:
    """Seçenek mesajı için en çok üç adayın plan görseli yan yana (sıra, kod, m², puan). Görseli olmayan aday atlanır; hiç yoksa None.
    Alt yazı `kart_altyazisi`: prefabrikte bugünkü tek satır (çizim değişmez); çelikte iki satır, kesilmeden sığdırılır (`_sigdir`)."""
    from PIL import Image, ImageDraw, ImageFont
    import matplotlib.font_manager as fm
    secili = [a for a in adaylar if a.get("gorsel_yolu") and Path(str(a["gorsel_yolu"])).is_file()][:3]
    if not secili:
        return None
    font_yol = fm.findfont("DejaVu Sans")
    f_b = ImageFont.truetype(font_yol, 26); f_n = ImageFont.truetype(font_yol, 20); f_s = ImageFont.truetype(font_yol, 16)
    ust, alt, ara = 64, 96, 16
    W = ara + len(secili) * (panel_px + ara); H = ust + panel_px + alt
    img = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(img)
    if baslik:
        d.text((ara, 18), baslik[:70], font=f_n, fill="#333333")
    for i, a in enumerate(secili):
        x = ara + i * (panel_px + ara); y = ust
        try:
            p = Image.open(str(a["gorsel_yolu"])).convert("RGB")
            p.thumbnail((panel_px, panel_px))
            img.paste(p, (x + (panel_px - p.width) // 2, y + (panel_px - p.height) // 2))
        except Exception:
            d.rectangle([x, y, x + panel_px, y + panel_px], outline="#cccccc")
        d.rectangle([x, y, x + panel_px, y + panel_px], outline="#bbbbbb", width=2)
        d.text((x + 8, y + panel_px + 8), f"{a.get('sira', i + 1)}. {a.get('gosterim') or a.get('kod', '')}", font=f_b, fill="#1f1f1f")
        puan = a.get("puan")
        satirlar = kart_altyazisi(a)
        if a.get("motor") == "genel" or a.get("cati_karti"):                  # çelik ve İE-37 prefabrik çatı kartı: satırlar sığdırılır; 1. satır puanın solunda
            for j, s in enumerate(satirlar[:2]):
                genislik = panel_px - 16 - (96 if (puan is not None and j == 0) else 0)
                f, s2 = _sigdir(d, s, font_yol, 16, genislik)
                d.text((x + 8, y + panel_px + 42 + 22 * j), s2, font=f, fill="#444444")
        else:
            d.text((x + 8, y + panel_px + 42), satirlar[0], font=f_s, fill="#444444")
        if puan is not None:
            d.text((x + panel_px - 8, y + panel_px + 8), f"{puan}", font=f_b, fill="#1d5fa8", anchor="ra")
            d.text((x + panel_px - 8, y + panel_px + 42), "/100 puan", font=f_s, fill="#1d5fa8", anchor="ra")
        if a.get("durum") == "test":
            d.text((x + 8, y + 8), "TEST VERİSİ", font=f_s, fill="#b00020")
    yol = Path(yol); yol.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(yol), "PNG", optimize=True)
    return yol
