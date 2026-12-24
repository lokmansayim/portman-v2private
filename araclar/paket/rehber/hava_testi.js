/* Hava testi sekmesi · yağmur (BK-158, D-268; `kurallar/rehber/hava_testi.json`). `sayfa.py` bu dosyayı yalnız kural dosyasının `evler`
   listesindeki evin sayfasına koyar (`sahne.js` › HAVA_TESTI yeri); öteki evlerin sayfası aynı kalır. Sekme açılana kadar hiçbir şey kurulmaz;
   sekme kapanınca sahne eski hâline döner. Parça, adım, yazı ve ölçü değişmez.
   Bu bir geometri ve akış hesabıdır; laboratuvar su testi değildir.
   Yöntem: bitmiş binanın üstten 1 cm'lik yükseklik haritası (sahnedeki parçaların kendisi) üstünde sığ su çözücüsü (yerel atalet yaklaşımı,
   Bates ve ark. 2010; Manning sürtünmesi). Çözücü ekran kartında koşar (WebGL2, float doku). */
if (D.hava_testi && DR && renderer) {
  const HT = D.hava_testi, YA = HT.yagmur, f1 = v => v.toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const DAR = Math.min(window.innerWidth, window.innerHeight) < 760 || matchMedia('(pointer: coarse)').matches;
  const ay = { yagmur: YA.siddet.ilk, ruzgar: YA.ruzgar.ilk, yon: YA.yon.ilk, acik: true, duraklat: false, elle: false };
  let cozucu = null, acik = false;

  /* ---------- Düğme ve pano ---------- */
  const st = document.createElement('style');
  st.textContent = `.tabs.dort{display:grid;grid-template-columns:1fr 1fr;border-radius:18px}
#havPane label{display:flex;justify-content:space-between;gap:8px;margin-top:10px;font-size:14px}
#havPane label b{font-family:var(--f-mono);font-size:13px;font-weight:500;white-space:nowrap}
#havPane input[type=range]{width:100%;margin:2px 0 0;height:26px;accent-color:var(--accent)}
#havPane .hvd{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
#havPane .hvd .rkstd{margin:0}
#havPane .rkstd[aria-pressed="true"]{background:var(--accent);color:var(--on-accent)}
.hvson{border-radius:10px;padding:10px 12px;margin:10px 0;color:#fff;background:#0d4d3a}
.hvson.ic{background:#6a1b9a}.hvson.yok{background:#5b6670}
.hvson b{display:block;font-family:var(--f-display);font-size:19px;font-weight:600;line-height:1.15}.hvson span{font-size:12.5px;opacity:.92}
.hvcub{display:flex;height:14px;border-radius:7px;overflow:hidden;background:color-mix(in srgb,var(--ink) 12%,transparent)}.hvcub i{display:block;height:100%}
.hvlj{display:grid;grid-template-columns:10px 1fr auto;gap:3px 8px;align-items:center;font-size:13px;margin:8px 0 4px}
.hvlj i{width:10px;height:10px;border-radius:2px}.hvlj b,.hvt td:last-child{font-family:var(--f-mono);font-size:12.5px;font-weight:500;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.hvt{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}.hvt td{padding:4px 0;border-top:1px dashed var(--line)}
.hvyok :is(.hvcub,.hvlj,label,input,.hvd,.hvt,.note,.eyebrow.rkalt,.dikkat){display:none!important}
.app.hava .dock,.app.hava .tools{display:none}`;
  document.head.appendChild(st);
  const tabs = document.querySelector('.tabs'); tabs.classList.add('dort');
  const tb = document.createElement('button'); tb.type = 'button'; tb.setAttribute('role', 'tab'); tb.id = 'tabHav'; tb.setAttribute('aria-selected', 'false'); tb.textContent = HT.sekme;
  tabs.appendChild(tb);
  const pane = document.createElement('section'); pane.className = 'card'; pane.id = 'havPane'; pane.style.display = 'none';
  const surgu = (id, o) => `<label for="${id}"><span>${o.ad}</span><b id="${id}Y"></b></label><input id="${id}" type="range" min="${o.en_az}" max="${o.en_cok}" step="${o.adim}">`;
  pane.innerHTML = `<div class="eyebrow">${HT.baslik}</div><h2>${HT.sekme}</h2><p class="note">${HT.aciklama}</p>
<div class="hvson" id="hvSon" role="status"><b></b><span></span></div><div class="hvcub" id="hvCub"></div><div class="hvlj" id="hvLj"></div>
${surgu('hvYag', YA.siddet)}${surgu('hvRuz', YA.ruzgar)}${surgu('hvYon', YA.yon)}
<div class="hvd"><button class="rkstd" id="hvAc" type="button" aria-pressed="true"></button><button class="rkstd" id="hvDur" type="button"></button><button class="rkstd" id="hvKur" type="button">${HT.bastan}</button></div>
<div class="eyebrow rkalt">${HT.bakis_baslik}</div><div class="hvd" id="hvBak"></div>
<table class="hvt"><tbody id="hvT"></tbody></table>
<div class="hvd"><button class="rkstd" id="hvAn" type="button" aria-pressed="false">${HT.hiz_rengi}</button><button class="rkstd" id="hvDel" type="button" aria-pressed="false">${HT.delik_ac}</button></div>
<p class="note" id="hvBil" hidden></p><p class="note">${HT.delik_aciklama}</p>
<p class="dikkat"><b>DİKKAT:</b> ${HT.dikkat}</p>`;
  $(document.getElementById('penPane') ? 'penPane' : 'renkPane').after(pane);

  /* ---------- Çözücü ve görüntü (sekme ilk açılınca bir kez kurulur) ---------- */
  function kur() {
    if (!renderer.capabilities.isWebGL2 || !renderer.extensions.get('EXT_color_buffer_float')) return null;
    const c = 0.01, G = 9.81, DT = 0.006, MANNING = 0.012, HMIN = 2e-5, YER = 1.5, BLK = 8;
    const x0 = X(-70), x1 = X(D.dis[0] + 110), zA = Z(D.dis[1] + 190), zB = Z(-190);
    const W = Math.round((x1 - x0) / c), Hh = Math.round((zB - zA) / c), NC = W * Hh, HL_ = c * c * 1000;   // HL_: 1 m su yüksekliğinin hücredeki litresi
    const say = { simT: 0, beklenen: 0, sayilan: 0, yagan: 0, duran: 0, inis: 0, kubbe: 0, yer: 0, ic: 0, icYer: [], kacak: [], delik: false, oran: 1, kareSn: 0 };
    const kok = new THREE.Group(); kok.name = 'Hava testi'; scene.add(kok);

    /* 1. Yükseklik haritası (üstten derinlik resmi) */
    scene.updateMatrixWorld(true);
    const haritaCek = yalniz => {   // yalniz: verilirse öteki parçalar resim çekilirken gizlenir
      const yK = 8, cam = new THREE.OrthographicCamera(-(x1 - x0) / 2, (x1 - x0) / 2, (zB - zA) / 2, -(zB - zA) / 2, 0.1, yK + 1);
      cam.position.set((x0 + x1) / 2, yK, (zA + zB) / 2); cam.up.set(0, 0, -1); cam.lookAt((x0 + x1) / 2, 0, (zA + zB) / 2); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
      const rt = new THREE.WebGLRenderTarget(W, Hh, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
      const eski = scene.overrideMaterial, bg = scene.background;
      scene.overrideMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide }); scene.background = null;
      const gizli = []; if (yalniz) parts.forEach(q => { if (q.obj.visible && !yalniz(q)) { q.obj.visible = false; gizli.push(q.obj); } }); scene.traverse(o => { if (o.visible && (o.isLine || o.isPoints || o.isSprite)) { o.visible = false; gizli.push(o); } });
      const cc = renderer.getClearColor(new THREE.Color()), ca = renderer.getClearAlpha(), sm = renderer.shadowMap.enabled;
      renderer.shadowMap.enabled = false;
      renderer.setRenderTarget(rt); renderer.setClearColor(0xffffff, 1); renderer.clear(); renderer.render(scene, cam); renderer.setRenderTarget(null); renderer.setClearColor(cc, ca);
      renderer.shadowMap.enabled = sm;
      gizli.forEach(o => { o.visible = true; }); scene.overrideMaterial.dispose(); scene.overrideMaterial = eski; scene.background = bg;
      const px = new Uint8Array(NC * 4); renderer.readRenderTargetPixels(rt, 0, 0, W, Hh, px); rt.dispose();
      const h = new Float32Array(NC), k = 255 / 256;
      for (let i = 0; i < NC; i++) { const d = k * (px[4 * i] / 255 / 16777216 + px[4 * i + 1] / 255 / 65536 + px[4 * i + 2] / 255 / 256 + px[4 * i + 3] / 255); h[i] = Math.max(0, yK - (0.1 + d * (yK + 1 - 0.1))); }
      return h;
    };
    // İniş borusu haritaya girmez: çatı örtüsü değildir. Derenin ucundan dışarı çıkan boru üstten görünür; altındaki yer yine yerdir (BK-164, D-274).
    const BORU = /ni[sş] borusu/i, ORTU = new RegExp(HT.ortu.parcalar.join('|')), hmap = haritaCek(q => !BORU.test((q.obj.userData.info || {}).ad || '')), hOrtu = haritaCek(q => ORTU.test((q.obj.userData.info || {}).ad || ''));
    const iOf = x => Math.floor((x - x0) / c), jOf = z => Math.floor((zB - z) / c);
    const hAl = (x, z) => { const i = iOf(x), j = jOf(z); return i < 0 || j < 0 || i >= W || j >= Hh ? 0 : hmap[j * W + i]; };

    /* 2. Hücre türü (T: kot, tür, işaret, pay): 0 yer, 1 çatı, 2 iniş ağzı. İşaret 1 kubbenin çevresi (kubbenin
       kenarından damlayan su ayrı sayılır; 2 hücre yakınında kubbeden yüksek çatı varsa su oradan gelir, sayılmaz). Pay: çatı hücresinin yağış payı (`yagisYaz`), inişte iniş numarası. */
    const T = new Float32Array(NC * 4);
    let kubbe = null;
    { const B = new THREE.Box3(); parts.forEach(q => { const u = q.obj.userData.info; if (u && /kubbe/i.test(u.ad + ' ' + ((u.satir[0] || [])[1] || '')) && /shingle|kapama/i.test(u.ad)) B.expandByObject(q.obj); });
      if (!B.isEmpty()) kubbe = [B.min.x - 0.15, B.min.z - 0.15, B.max.x + 0.15, B.max.z + 0.15, B.max.y + 0.05]; }
    const yuksek = (i, j) => { for (let dj = -2; dj <= 2; dj++) for (let di = -2; di <= 2; di++) { const a = i + di, b = j + dj; if (a >= 0 && b >= 0 && a < W && b < Hh && hmap[b * W + a] > kubbe[4]) return true; } return false; };
    for (let j = 0; j < Hh; j++) for (let i = 0; i < W; i++) {
      const n = j * W + i, x = x0 + (i + 0.5) * c, z = zB - (j + 0.5) * c;
      T[4 * n] = hmap[n]; T[4 * n + 1] = hmap[n] < YER ? 0 : 1; T[4 * n + 2] = kubbe && x > kubbe[0] && x < kubbe[2] && z > kubbe[1] && z < kubbe[3] && !(hmap[n] < YER && yuksek(i, j)) ? 1 : 0;
    }
    // iniş ağzı ve borunun ucu rehberin iniş parçalarından (ağız aparatı 7 × 5 cm kutu; en alttaki kutu borunun ucu)
    const inisler = [];
    parts.forEach(q => { const u = q.obj.userData.info; if (!u || !BORU.test(u.ad || '')) return;
      let ap = null, alt = null; const v = new THREE.Vector3();
      q.obj.traverse(o => { if (!o.isMesh || !o.geometry || o.geometry.type !== 'BoxGeometry') return; const p = o.geometry.parameters; o.getWorldPosition(v);
        if (Math.abs(p.width - 0.07) < 1e-6 && Math.abs(p.height - 0.05) < 1e-6) ap = v.clone();
        if (!alt || v.y < alt.p.y) alt = { p: v.clone(), o }; });
      if (!ap) return;
      const eksen = new THREE.Vector3(0, 1, 0).applyQuaternion(alt.o.getWorldQuaternion(new THREE.Quaternion())), yon = eksen.clone(); yon.y = 0; if (yon.lengthSq() < 1e-6) yon.set(1, 0, 0); yon.normalize();   // eksen: borunun son parçasının yönü (dışa ve aşağı)
      const g = alt.o.geometry.parameters;
      inisler.push({ agiz: ap, cikis: alt.p.clone().addScaledVector(eksen, g.height / 2), eksen, yon, en: g.depth, kalin: g.width, L: 0, Lonce: 0, debi: 0 });
    });
    inisler.forEach((p, k) => { const ic = iOf(p.agiz.x), jc = jOf(p.agiz.z); let zmin = 9; p.hucre = 0;
      for (let dj = -4; dj <= 4; dj++) for (let di = -4; di <= 4; di++) { const n = (jc + dj) * W + ic + di; if (n >= 0 && n < NC && hmap[n] > YER) zmin = Math.min(zmin, hmap[n]); }
      for (let dj = -4; dj <= 4; dj++) for (let di = -4; di <= 4; di++) { if (di * di + dj * dj > 12) continue; const n = (jc + dj) * W + ic + di; if (n < 0 || n >= NC) continue;
        if (hmap[n] > YER && hmap[n] < zmin + 0.012) { T[4 * n] = zmin - 0.5; T[4 * n + 1] = 2; T[4 * n + 3] = k; p.hucre++; } }
    });
    /* Dere kapakları: kapak 1 mm sacdır, 1 cm'lik harita görmez; derenin ucundaki satıra derenin dudağı kadar yükseklik yazılır. Gönyeli uçta kapak yoktur. */
    const hucre = (px, py) => { const i = iOf(X(px)), j = jOf(Z(py)); return i < 0 || j < 0 || i >= W || j >= Hh ? -1 : j * W + i; };
    const enine = (h, s) => { const o = []; for (let k = -1; k <= 17; k++) { const p = h.kenar + h.out * (k + 0.5); o.push(h.yon === 'x' ? hucre(s, p) : hucre(p, s)); } return o; };
    const kesit = (h, s) => { const e = enine(h, s); let zmin = 9; e.forEach(n => { if (n >= 0 && T[4 * n + 1] === 1) zmin = Math.min(zmin, T[4 * n]); });
      let lip = 0; const z = e.map(n => n >= 0 && T[4 * n + 1] === 1 && T[4 * n] < zmin + 0.085 ? T[4 * n] : null); z.forEach(v => { if (v !== null) lip = Math.max(lip, v); }); return { e, z, lip, zmin }; };
    const kapakYaz = (h, s, ic) => { const K = kesit(h, s + ic * 8); enine(h, s + ic * 0.5).forEach((n, q) => { if (n >= 0 && K.z[q] !== null && T[4 * n + 1] !== 2) { T[4 * n] = K.lip; T[4 * n + 1] = 1; } }); };
    (D.dere.hatlar || []).forEach(h => { if (h.alt !== undefined) return; const g = [...(h.gonye || []), ...(h.gonye_ic || [])];
      if (!g.includes('a0')) kapakYaz(h, Math.min(h.a0, h.a1), 1);
      if (!g.includes('a1')) kapakYaz(h, Math.max(h.a0, h.a1), -1); });
    /* Dere ile alın sacı arası: dere alın sacının önüne asılıyken (`dereAlinOnu`, D-267) modelde arada 5 mm durur; yapıda derenin arka duvarı alın sacına
       değer. Harita bu aralığı 1 cm'lik tam hücre gördüğü için iki yanı örtü olan tek hücrelik aralık kapalı sayılır (`dere_alin_bitisik`).
       `say.aralik` kapatılan hücre sayısıdır; `ay.aralikAcik` ile aralık açık bırakılıp suyun ne kadarının oradan indiği ölçülür. */
    say.aralik = 0;
    if ((HT.dere_alin_bitisik || {}).deger && !ay.aralikAcik) (D.dere.hatlar || []).forEach(h => { if (h.alt !== undefined) return;
      const sA = Math.min(h.a0, h.a1), sB = Math.max(h.a0, h.a1), lip = kesit(h, (sA + sB) / 2).lip;
      for (let s = Math.floor(sA) + 0.5; s < sB; s++) { const e = enine(h, s).slice(0, 4); for (let q = 1; q < e.length - 1; q++) { const n = e[q]; if (n >= 0 && T[4 * n + 1] === 0 && T[4 * e[q - 1] + 1] === 1 && T[4 * e[q + 1] + 1] === 1) { T[4 * n] = Math.min(lip, T[4 * e[q - 1]]); T[4 * n + 1] = 1; say.aralik++; } } } });
    const YERY = -0.1;   // yerin kotu (m)
    /* Örtü açığı: üstten bakınca en üstte çatı örtüsünden (sac, mahya, alın sacı, dere, shingle; `ortu.parcalar`) olmayan bir parça görünüyorsa orada örtü
       yoktur. Oraya yağan ve akan su tavanda dursa da örtünün altına inmiştir: evin üstündeyse içeri giren, değilse yere düşen sayılır. */
    // Tek başına duran hücre açıklık değildir: iki sacın kıvrım çizgisi tam hücrenin ortasına düşünce resim aradan alttaki parçayı görür (`say.cizgi`).
    const acikMi = n => T[4 * n + 1] === 1 && hmap[n] - hOrtu[n] > HT.ortu.pay_mm / 1000, acikHucre = []; say.cizgi = 0;
    for (let j = 1; j < Hh - 1; j++) for (let i = 1; i < W - 1; i++) { const n = j * W + i; if (!acikMi(n)) continue;
      if ([-W - 1, -W, -W + 1, -1, 1, W - 1, W, W + 1].some(q => acikMi(n + q))) acikHucre.push(n); else say.cizgi++; }
    say.acik = acikHucre.length; acikHucre.forEach(n => T.set([0.05, 0, 0, 1], 4 * n));
    const texT = new THREE.DataTexture(T, W, Hh, THREE.RGBAFormat, THREE.FloatType); texT.minFilter = texT.magFilter = THREE.NearestFilter; texT.needsUpdate = true;
    const BW = Math.ceil(W / BLK), BH = Math.ceil(Hh / BLK), bmax = new Float32Array(BW * BH);   // blok başına en yüksek çatı kotu (düşen damlanın başlangıcı)
    for (let j = 0; j < Hh; j++) for (let i = 0; i < W; i++) { const b = Math.floor(j / BLK) * BW + Math.floor(i / BLK); if (hmap[j * W + i] > bmax[b]) bmax[b] = hmap[j * W + i]; }
    const kenarKot = (bi, bj) => { let m = 0; for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) { const a = bi + di, b = bj + dj; if (a >= 0 && b >= 0 && a < BW && b < BH) m = Math.max(m, bmax[b * BW + a]); } return m; };

    /* 2b. İçeri giren su: oda tabanına inen su. Odalar rehberin oda dikdörtgenlerinden (`D.rooms`). Su oraya ancak çatı örtüsünde açıklık varsa iner.
       Deneme deliği (çatıda 30 × 30 cm) ölçünün çalıştığını gösterir. */
    const odaKutu = (D.rooms || []).flatMap(o => (o.rects || []).map(q => ({ ad: o.ad, xa: X(q[0]), xb: X(q[2]), za: Z(q[3]), zb: Z(q[1]) })));
    const odaBul = (x, z, d = 0) => odaKutu.find(q => x > q.xa - d && x < q.xb + d && z > q.za - d && z < q.zb + d);   // d: duvarın payı (duvarın üstü de evin içidir)
    const icBlok = new Uint8Array(BW * BH);
    for (let bj = 0; bj < BH; bj++) for (let bi = 0; bi < BW; bi++) icBlok[bj * BW + bi] = odaBul(x0 + (bi + 0.5) * BLK * c, zB - (bj + 0.5) * BLK * c) ? 1 : 0;
    acikHucre.forEach(n => { const i = n % W, j = Math.floor(n / W), x = x0 + (i + 0.5) * c, z = zB - (j + 0.5) * c; if (odaBul(x, z, 0.12)) icBlok[Math.floor(j / BLK) * BW + Math.floor(i / BLK)] = 1; });
    let delikGor = null, delikEski = null;
    function delik(ac) { const o = odaKutu.slice().sort((a, b) => (b.xb - b.xa) * (b.zb - b.za) - (a.xb - a.xa) * (a.zb - a.za))[0]; if (!o || ac === say.delik) return;
      const cx = (o.xa + o.xb) / 2, cz = (o.za + o.zb) / 2, R = 0.15;
      if (ac) { delikEski = [];
        for (let j = jOf(cz + R); j <= jOf(cz - R); j++) for (let i = iOf(cx - R); i <= iOf(cx + R); i++) { const n = j * W + i; delikEski.push([n, T[4 * n], T[4 * n + 1], T[4 * n + 2], T[4 * n + 3]]); T.set([0.05, 0, 0, 1], 4 * n); }
        const kose = [[-R, -R], [R, -R], [R, R], [-R, R]].map(([a, b]) => new THREE.Vector3(cx + a, hAl(cx + a, cz + b) + 0.012, cz + b));
        delikGor = new THREE.Mesh(new THREE.BufferGeometry().setFromPoints([kose[0], kose[1], kose[2], kose[0], kose[2], kose[3]]), new THREE.MeshBasicMaterial({ color: 0x08090b, side: THREE.DoubleSide })); delikGor.renderOrder = 905; kok.add(delikGor); }
      else { delikEski.forEach(([n, ...v]) => T.set(v, 4 * n)); kok.remove(delikGor); delikGor.geometry.dispose(); delikGor = null; }
      say.delik = ac; yagisYaz(); }

    /* 3. Çözücü (ekran kartında) */
    const rtAyar = { type: THREE.FloatType, format: THREE.RGBAFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false, stencilBuffer: false };
    const A = new THREE.WebGLRenderTarget(W, Hh, rtAyar), B = new THREE.WebGLRenderTarget(W, Hh, rtAyar), rtS = new THREE.WebGLRenderTarget(BW, BH, rtAyar);
    const VS = 'in vec3 position; void main(){ gl_Position = vec4(position.xy, 0., 1.); }';
    const ORT = `precision highp float; precision highp sampler2D; uniform sampler2D S, T; uniform float dt; out vec4 o;
    const float dx = ${c.toFixed(4)}, G = ${G.toFixed(2)}, N2 = ${(MANNING * MANNING).toExponential(4)}, HMIN = ${HMIN.toExponential(2)};
    ivec2 sz; ivec2 kl(ivec2 p){ return clamp(p, ivec2(0), sz - 1); }
    bool cati(vec4 t){ return t.y > 0.5 && t.y < 1.5; }
    vec2 zh(ivec2 p){ p = kl(p); vec4 t = texelFetch(T, p, 0); return vec2(t.x, cati(t) ? texelFetch(S, p, 0).r : 0.); }`;
    const mAki = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, uniforms: { S: { value: null }, T: { value: texT }, dt: { value: DT } }, vertexShader: VS, fragmentShader: ORT + `
    float aki(float q, float qa, float qb, vec2 a, vec2 b){
      float ea = a.x + a.y, eb = b.x + b.y, hf = max(ea, eb) - max(a.x, b.x);
      if (hf < HMIN) return 0.;
      float qs = 0.8 * q + 0.1 * (qa + qb);
      float qn = (qs - G * hf * dt * (eb - ea) / dx) / (1. + G * dt * N2 * abs(q) / pow(hf, 2.3333));
      float lim = (qn > 0. ? a.y : b.y) * dx / dt;
      return clamp(qn, -lim, lim);
    }
    void main(){ sz = textureSize(S, 0); ivec2 p = ivec2(gl_FragCoord.xy); vec4 s = texelFetch(S, p, 0);
      vec2 m = zh(p);
      float qx = p.x >= sz.x - 1 ? 0. : aki(s.g, texelFetch(S, kl(p - ivec2(1, 0)), 0).g, texelFetch(S, kl(p + ivec2(1, 0)), 0).g, m, zh(p + ivec2(1, 0)));
      float qy = p.y >= sz.y - 1 ? 0. : aki(s.b, texelFetch(S, kl(p - ivec2(0, 1)), 0).b, texelFetch(S, kl(p + ivec2(0, 1)), 0).b, m, zh(p + ivec2(0, 1)));
      o = vec4(s.r, qx, qy, s.a); }` });
    const mDer = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, uniforms: { S: { value: null }, T: { value: texT }, dt: { value: DT }, yagmur: { value: 0 } }, vertexShader: VS, fragmentShader: ORT + `
    uniform float yagmur;
    float cik(ivec2 p){ p = kl(p); return max(texelFetch(S, p, 0).g, 0.) + max(-texelFetch(S, kl(p - ivec2(1, 0)), 0).g, 0.) + max(texelFetch(S, p, 0).b, 0.) + max(-texelFetch(S, kl(p - ivec2(0, 1)), 0).b, 0.); }
    float K(ivec2 p){ float c_ = cik(p); return c_ > 0. ? min(1., zh(p).y * dx / (dt * c_)) : 1.; }
    void main(){ sz = textureSize(S, 0); ivec2 p = ivec2(gl_FragCoord.xy); vec4 s = texelFetch(S, p, 0), t = texelFetch(T, p, 0);
      float qe = s.g, qn = s.b, qw = p.x > 0 ? texelFetch(S, p - ivec2(1, 0), 0).g : 0., qs = p.y > 0 ? texelFetch(S, p - ivec2(0, 1), 0).b : 0.;
      float kc = K(p);
      qe *= qe > 0. ? kc : K(p + ivec2(1, 0)); qw *= qw > 0. ? K(p - ivec2(1, 0)) : kc;
      qn *= qn > 0. ? kc : K(p + ivec2(0, 1)); qs *= qs > 0. ? K(p - ivec2(0, 1)) : kc;
      float dh = dt / dx * (qw - qe + qs - qn);
      if (cati(t)) {
        o = vec4(max(0., s.r + dh + yagmur * t.a * dt), s.g, s.b, 0.);
      } else { float g_ = max(dh, 0.) + (t.y < 0.5 ? yagmur * t.a * dt : 0.); o = vec4(s.r * (1. - dt / 0.12) + g_, s.g, s.b, s.a + g_); } }` });
    const mSay = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, uniforms: { S: { value: null }, T: { value: texT } }, vertexShader: VS, fragmentShader: `precision highp float; precision highp sampler2D; uniform sampler2D S, T; out vec4 o;
    void main(){ ivec2 sz = textureSize(S, 0), b = ivec2(gl_FragCoord.xy) * ${BLK}; vec4 a = vec4(0.);
      for (int j = 0; j < ${BLK}; j++) for (int i = 0; i < ${BLK}; i++) { ivec2 p = b + ivec2(i, j); if (p.x >= sz.x || p.y >= sz.y) continue; vec4 s = texelFetch(S, p, 0), t = texelFetch(T, p, 0);
        if (t.y > 1.5) a.a += s.a; else if (t.y > 0.5) a.r += s.r; else if (t.z > 0.5) a.b += s.a; else a.g += s.a; }
      o = a; }` });
    const qs = new THREE.Scene(), qc = new THREE.Camera(), qm = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mAki); qm.frustumCulled = false; qs.add(qm);
    const gec = (mat, hedef) => { qm.material = mat; renderer.setRenderTarget(hedef); renderer.render(qs, qc); };
    const ruzgar = () => { const t = ay.ruzgar / 3.6 / 9, a = ay.yon * Math.PI / 180; return new THREE.Vector3(Math.sin(a) * t, -1, -Math.cos(a) * t); };   // yağmurun hız yönü (düşey bileşen −1; damla 9 m/sn düşer)
    /* Hücrenin yağış payı (T'nin 4. sayısı): düz çatıda 1; rüzgâra dönük yüz daha çok, arkadaki yüz daha az alır (0–3). Deneme deliği 1'dir.
       Beklenen yağış çözücüden ayrı toplanır: pay × hücre alanı × şiddet × süre. `say.yagan` ise çözücüdeki suyun toplamıdır (çatıda duran + inişten
       inen + kubbeden damlayan + yere düşen + içeri giren). İkisinin farkı "su hesabı farkı"dır. */
    let yagisAlan = 0;   // m²: yağmur alan etkin çatı alanı
    function yagisYaz() { const r = ruzgar(), z = (i, j) => T[4 * (Math.min(Hh - 1, Math.max(0, j)) * W + Math.min(W - 1, Math.max(0, i)))], sn = v => Math.max(-2, Math.min(2, v)); let a = 0;
      for (let j = 0; j < Hh; j++) for (let i = 0; i < W; i++) { const n = 4 * (j * W + i), tur = T[n + 1]; if (tur === 0) { a += T[n + 3]; continue; } if (tur !== 1) continue;
        a += T[n + 3] = Math.max(0, Math.min(3, 1 + r.x * sn((z(i + 1, j) - z(i - 1, j)) / (2 * c)) - r.z * sn((z(i, j + 1) - z(i, j - 1)) / (2 * c)))); }
      yagisAlan = a * c * c; texT.needsUpdate = true; }
    function adim(n) {
      const v = ay.acik ? ay.yagmur / 3.6e6 : 0; mDer.uniforms.yagmur.value = v;
      for (let k = 0; k < n; k++) { mAki.uniforms.S.value = A.texture; gec(mAki, B); mDer.uniforms.S.value = B.texture; gec(mDer, A); }
      renderer.setRenderTarget(null); say.simT += n * DT; say.beklenen += yagisAlan * v * n * DT * 1000;
    }
    const sbuf = new Float32Array(BW * BH * 4), kacakOnce = new Float32Array(BW * BH), kubbeOnce = new Float32Array(BW * BH);
    let sayT = 0;
    function sayim() {
      mSay.uniforms.S.value = A.texture; gec(mSay, rtS); renderer.setRenderTarget(null);
      renderer.readRenderTargetPixels(rtS, 0, 0, BW, BH, sbuf);
      const dts = Math.max(1e-3, say.simT - sayT); sayT = say.simT;
      let duran = 0, yer = 0, kub = 0, icG = 0; inisler.forEach(p => { p.Lonce = p.L; p.L = 0; });
      const yeni = [];
      for (let bj = 0; bj < BH; bj++) for (let bi = 0; bi < BW; bi++) { const n = bj * BW + bi, r = sbuf[4 * n], g = sbuf[4 * n + 1], b = sbuf[4 * n + 2], a = sbuf[4 * n + 3];
        duran += r; kub += b; if (icBlok[n]) icG += g; else yer += g;
        if (a > 0) { const x = x0 + (bi + 0.5) * BLK * c, z = zB - (bj + 0.5) * BLK * c; let en = null, d2 = 1e9; inisler.forEach(p => { const d = (p.agiz.x - x) ** 2 + (p.agiz.z - z) ** 2; if (d < d2) { d2 = d; en = p; } }); if (en) en.L += a * HL_; }
        if (g > kacakOnce[n]) { if (icBlok[n]) icEkle(bi, bj, (g - kacakOnce[n]) * HL_); else yeni.push([bi, bj, (g - kacakOnce[n]) * HL_, 1, g * HL_]); kacakOnce[n] = g; }
        if (b > kubbeOnce[n]) { yeni.push([bi, bj, (b - kubbeOnce[n]) * HL_, 2, 0]); kubbeOnce[n] = b; } }
      say.duran = duran * HL_; say.yer = yer * HL_; say.ic = icG * HL_; say.kubbe = kub * HL_; say.inis = inisler.reduce((s, p) => s + p.L, 0);
      say.yagan = say.duran + say.yer + say.kubbe + say.inis + say.ic; say.sayilan = say.beklenen;
      return { yeni, dts };
    }
    const fark = () => say.sayilan > 0 ? Math.abs(say.yagan - say.sayilan) / say.sayilan : 0;   // sayilan: son sayım anındaki beklenen yağış (iki sayım arasında su ilerler)
    function bosalt(hedefler) { const cc = renderer.getClearColor(new THREE.Color()), ca = renderer.getClearAlpha(); hedefler.forEach(t => { renderer.setRenderTarget(t); renderer.setClearColor(0x000000, 0); renderer.clear(); }); renderer.setRenderTarget(null); renderer.setClearColor(cc, ca); }   // dört kanal da sıfırlanır
    function kurut() { bosalt([A, B, rtS]);
      kacakOnce.fill(0); kubbeOnce.fill(0); inisler.forEach(p => { p.L = p.Lonce = p.debi = 0; }); zemin.kurut(); say.kacak.length = 0; say.icYer.length = 0; isaret.children.forEach(o => { if (o.material) { if (o.material.map) o.material.map.dispose(); o.material.dispose(); } }); isaret.clear(); Object.assign(say, { beklenen: 0, sayilan: 0, yagan: 0, duran: 0, inis: 0, kubbe: 0, yer: 0, ic: 0, simT: 0 }); sayT = 0; birikim = 0; kareNo = 0; }

    // hücrelerin durumu (su derinliği m, iki yöndeki debi m²/sn, biriken m); yalnız test okur (`hava_testi_iz.js`)
    const oku = () => { const f = new Float32Array(NC * 4); renderer.readRenderTargetPixels(A, 0, 0, W, Hh, f); return f; };

    /* 4. Su yüzeyi */
    const su = (() => {
      const ST = DAR ? 2 : 1, Ws = Math.floor((W - 1) / ST) + 1, Hs = Math.floor((Hh - 1) / ST) + 1;   // telefonda su ağı 2 cm (hesap yine 1 cm)
      const ij = new Float32Array(Ws * Hs * 2); for (let j = 0, n = 0; j < Hs; j++) for (let i = 0; i < Ws; i++) { ij[n++] = i * ST; ij[n++] = j * ST; }
      const ix = new Uint32Array((Ws - 1) * (Hs - 1) * 6); for (let j = 0, n = 0; j < Hs - 1; j++) for (let i = 0; i < Ws - 1; i++) { const a = j * Ws + i, b = a + 1, d = a + Ws, e = d + 1; ix[n++] = a; ix[n++] = b; ix[n++] = d; ix[n++] = b; ix[n++] = e; ix[n++] = d; }
      const g = new THREE.BufferGeometry(); g.setAttribute('ij', new THREE.BufferAttribute(ij, 2)); g.setIndex(new THREE.BufferAttribute(ix, 1));
      g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 50);
      const m = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, transparent: true, depthWrite: false, side: THREE.DoubleSide,
        uniforms: { S: { value: null }, T: { value: texT }, org: { value: new THREE.Vector3(x0, zB, c) }, t: { value: 0 }, yagmur: { value: 0 }, sis: { value: new THREE.Vector4() }, sisR: { value: new THREE.Color() }, kam: { value: new THREE.Vector3() }, analiz: { value: 0 } },
        vertexShader: `precision highp float; precision highp sampler2D; in vec2 ij; uniform sampler2D S, T; uniform mat4 viewMatrix, projectionMatrix; uniform vec3 org;
        out float vIslak, vDerin, vKacak; out vec3 vN, vW; out vec2 vHiz;
        ivec2 sz; ivec2 kl(ivec2 p){ return clamp(p, ivec2(0), sz - 1); }
        bool cati(vec4 t){ return t.y > 0.5 && t.y < 1.5; }
        float eta(ivec2 p){ p = kl(p); vec4 t = texelFetch(T, p, 0); return t.x + (cati(t) ? texelFetch(S, p, 0).r : 0.); }
        float kac(ivec2 p){ p = kl(p); vec4 t = texelFetch(T, p, 0); return (t.y < 0.5 && t.z < 0.5 && texelFetch(S, p, 0).r > 4e-5) ? 1. : 0.; }
        void main(){ sz = textureSize(S, 0); ivec2 p = ivec2(ij); vec4 s = texelFetch(S, p, 0), t = texelFetch(T, p, 0); float c = org.z;
          bool ct = cati(t); float h = ct ? s.r : 0.;
          float y = t.x + h; if (t.y < 0.5 && t.x < 0.02) y = -0.0985; else if (t.y > 1.5) y = t.x + 0.5;
          float ex = (eta(p + ivec2(1, 0)) - eta(p - ivec2(1, 0))) / (2. * c), ez = -(eta(p + ivec2(0, 1)) - eta(p - ivec2(0, 1))) / (2. * c);
          vN = normalize(vec3(-clamp(ex, -1.5, 1.5), 1., -clamp(ez, -1.5, 1.5)));
          float qw = texelFetch(S, kl(p - ivec2(1, 0)), 0).g, qs = texelFetch(S, kl(p - ivec2(0, 1)), 0).b;
          vHiz = ct ? vec2(0.5 * (s.g + qw), -0.5 * (s.b + qs)) / max(h, 1e-4) : vec2(0.);
          if (ct) { vIslak = smoothstep(6e-6, 5e-5, h); vDerin = smoothstep(2.5e-4, 5e-3, h);
            vKacak = max(max(kac(p + ivec2(1, 0)), kac(p - ivec2(1, 0))), max(kac(p + ivec2(0, 1)), kac(p - ivec2(0, 1)))); }
          else if (t.y < 0.5) { vIslak = 0.45 * smoothstep(3e-5, 4e-4, s.r); vDerin = 0.6 * vIslak; vKacak = t.z < 0.5 ? 1. : 0.; }
          else { vIslak = 0.; vDerin = 0.; vKacak = 0.; }
          vec3 w = vec3(org.x + (ij.x + 0.5) * c, y + 0.0025, org.y - (ij.y + 0.5) * c); vW = w;
          gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.); }`, fragmentShader: `precision highp float; in float vIslak, vDerin, vKacak; in vec3 vN, vW; in vec2 vHiz; uniform float t, yagmur, analiz; uniform vec4 sis; uniform vec3 sisR, kam; out vec4 o;
        float hs(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float gn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hs(i), hs(i + vec2(1, 0)), f.x), mix(hs(i + vec2(0, 1)), hs(i + vec2(1, 1)), f.x), f.y); }
        void main(){ if (vIslak < 0.02) discard;
          vec3 yn = normalize(cross(dFdx(vW), dFdy(vW))); if (abs(yn.y) < 0.035 && vKacak < 0.5) discard;   // 30 cm'den büyük kot farkında ağ dik perdeye döner: su duvardan sızıyor gibi görünmesin
          vec3 V = normalize(kam - vW); float hz = length(vHiz);
          vec2 d = hz > 1e-3 ? vHiz / hz : vec2(0., 1.), e = vec2(-d.y, d.x);
          float a_ = dot(vW.xz, d), b_ = dot(vW.xz, e);
          float cizgi = gn(vec2(b_ * 55., (a_ - hz * t) * 7.)) * 0.65 + gn(vec2(b_ * 140., (a_ - hz * t) * 16.)) * 0.35;
          float dalga = gn(vW.xz * 90. + t * 7.) - 0.5;
          vec3 N = normalize(vN + vec3(dalga, 0., gn(vW.zx * 90. - t * 7.) - 0.5) * (0.10 + 0.25 * vDerin) * min(1., yagmur * 1.5 + hz));
          if (dot(N, V) < 0.) N = -N;
          float F = 0.03 + 0.97 * pow(1. - max(dot(N, V), 0.), 5.); F = min(1., F * 1.6 + 0.07);
          vec3 R = reflect(-V, N); vec3 gok = mix(vec3(0.42, 0.47, 0.52), vec3(0.80, 0.84, 0.88), smoothstep(-0.1, 0.9, R.y));
          vec3 Ls = normalize(vec3(0.35, 0.8, 0.5)); float par = pow(max(dot(R, Ls), 0.), 180.) * 1.6;
          float kopuk = smoothstep(0.50, 0.85, cizgi) * smoothstep(0.06, 0.7, hz) * (0.45 + 0.55 * vDerin);
          vec3 govde = mix(vec3(0.05, 0.08, 0.10), vec3(0.10, 0.34, 0.50), vDerin);
          if (analiz > 0.5) govde = mix(vec3(0.0, 0.25, 0.9), vec3(0.0, 0.95, 0.9), clamp(hz / 1.2, 0., 1.));
          govde = mix(govde, vec3(1.0, 0.45, 0.0), vKacak);
          float alfa = mix(0.16, 0.72, vDerin); if (analiz > 0.5) alfa = 0.85; alfa = mix(alfa, 0.9, vKacak);
          vec3 renk = govde * alfa + gok * F + par + vec3(0.85, 0.92, 0.97) * kopuk * 0.55;
          float A_ = clamp(alfa + F + kopuk * 0.5 + par, 0., 1.) * vIslak;
          renk = renk / max(clamp(alfa + F + kopuk * 0.5 + par, 0., 1.), 1e-3);
          float sf = smoothstep(sis.x, sis.y, length(kam - vW)); renk = mix(renk, sisR, sf);
          o = vec4(pow(renk, vec3(1. / 2.2)), A_); }` });
      const o = new THREE.Mesh(g, m); o.frustumCulled = false; o.renderOrder = 900; kok.add(o); return o;
    })();
    /* 5. Yağmur çizgileri, sıçrama, düşen su (yalnız görüntü) */
    const NY = 9000, yg = new Float32Array(NY * 6), ygS = [];
    const ygGeo = new THREE.BufferGeometry(); ygGeo.setAttribute('position', new THREE.BufferAttribute(yg, 3));
    const ygMat = new THREE.LineBasicMaterial({ color: 0xdfe8ef, transparent: true, opacity: 0.32, depthWrite: false });
    const ygCiz = new THREE.LineSegments(ygGeo, ygMat); ygCiz.frustumCulled = false; ygCiz.renderOrder = 950; kok.add(ygCiz);
    const ALAN = { x0: x0 - 2.5, x1: x1 + 2.5, z0: zA - 2.5, z1: zB + 2.5, y: 7.5 };
    const ygDogur = (s, ilk) => { const r = ruzgar(); s.y = ilk ? Math.random() * ALAN.y : ALAN.y + Math.random() * 0.8; s.hx = ALAN.x0 + Math.random() * (ALAN.x1 - ALAN.x0); s.hz = ALAN.z0 + Math.random() * (ALAN.z1 - ALAN.z0);
      s.v = 7.5 + Math.random() * 3; s.x = s.hx - r.x * s.y; s.z = s.hz - r.z * s.y; };   // (hx, hz): yere varacağı yer
    for (let i = 0; i < NY; i++) { const s = {}; ygDogur(s, true); ygS.push(s); }
    const yuvarlak = (() => { const cv = document.createElement('canvas'); cv.width = cv.height = 32; const g = cv.getContext('2d'), gr = g.createRadialGradient(16, 16, 2, 16, 16, 15); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.6, 'rgba(255,255,255,0.9)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 32, 32); return new THREE.CanvasTexture(cv); })();
    const NP = 14000, pp = new Float32Array(NP * 3).fill(-99), pc = new Float32Array(NP * 3), pS = new Array(NP); let pi = 0;
    for (let i = 0; i < NP; i++) pS[i] = { o: 0, vx: 0, vy: 0, vz: 0, yer: 0, buyuk: 0 };
    const pGeo = new THREE.BufferGeometry(); pGeo.setAttribute('position', new THREE.BufferAttribute(pp, 3)); pGeo.setAttribute('color', new THREE.BufferAttribute(pc, 3));
    const pMat = new THREE.PointsMaterial({ size: 0.02, map: yuvarlak, vertexColors: true, transparent: true, opacity: 0.6, depthWrite: false, sizeAttenuation: true });
    const pNok = new THREE.Points(pGeo, pMat); pNok.frustumCulled = false; pNok.renderOrder = 960; kok.add(pNok);
    const NB = 5000, bp = new Float32Array(NB * 3).fill(-99), bc = new Float32Array(NB * 3), bS = new Array(NB); let bi_ = 0;
    for (let i = 0; i < NB; i++) bS[i] = { o: 0, vx: 0, vy: 0, vz: 0 };
    const bGeo = new THREE.BufferGeometry(); bGeo.setAttribute('position', new THREE.BufferAttribute(bp, 3)); bGeo.setAttribute('color', new THREE.BufferAttribute(bc, 3));
    const bNok = new THREE.Points(bGeo, new THREE.PointsMaterial({ size: 0.045, map: yuvarlak, vertexColors: true, transparent: true, opacity: 0.9, depthWrite: false, sizeAttenuation: true })); bNok.frustumCulled = false; bNok.renderOrder = 961; kok.add(bNok);
    const sicrat = (x, y, z, n, guc, r, g, b) => { for (let k = 0; k < n; k++) { const s = pS[pi], a = Math.random() * 6.283, v = guc * (0.3 + Math.random() * 0.7);
      s.o = 0.16 + Math.random() * 0.16; s.vx = Math.cos(a) * v * 0.6; s.vz = Math.sin(a) * v * 0.6; s.vy = v * (0.9 + Math.random() * 0.8); pp[3 * pi] = x; pp[3 * pi + 1] = y + 0.004; pp[3 * pi + 2] = z; pc[3 * pi] = r; pc[3 * pi + 1] = g; pc[3 * pi + 2] = b; pi = (pi + 1) % NP; } };
    const dusur = (x, y, z, vx, vy, vz, r, g, b) => { const s = bS[bi_]; s.o = 3; s.vx = vx; s.vy = vy; s.vz = vz; bp[3 * bi_] = x; bp[3 * bi_ + 1] = y; bp[3 * bi_ + 2] = z; bc[3 * bi_] = r; bc[3 * bi_ + 1] = g; bc[3 * bi_ + 2] = b; bi_ = (bi_ + 1) % NB; };
    function parcacik(dt) {
      const r = ruzgar(), etkin = ay.acik ? Math.min(NY, Math.round(NY * Math.min(1, ay.yagmur / 150))) : 0, uz = 0.035;
      for (let i = 0; i < NY; i++) { const s = ygS[i], o = 6 * i;
        if (i >= etkin && s.y > ALAN.y - 0.01) { yg[o + 1] = yg[o + 4] = -99; continue; }
        s.y -= s.v * dt; s.x = s.hx - r.x * s.y; s.z = s.hz - r.z * s.y;   // r.x = yatay hız / düşey hız
        const yer = hAl(s.x, s.z);
        if (s.y <= yer) { if (Math.random() < 0.55) sicrat(s.x, yer, s.z, yer > YER ? 3 : 2, yer > YER ? 1.1 : 0.8, 0.86, 0.91, 0.95); ygDogur(s, false); if (i >= etkin) { yg[o + 1] = yg[o + 4] = -99; continue; } }
        yg[o] = s.x; yg[o + 1] = s.y; yg[o + 2] = s.z; yg[o + 3] = s.x - r.x * s.v * uz; yg[o + 4] = s.y + s.v * uz; yg[o + 5] = s.z - r.z * s.v * uz; }
      ygGeo.attributes.position.needsUpdate = true;
      for (let i = 0; i < NP; i++) { const s = pS[i]; if (s.o <= 0) continue; s.o -= dt; if (s.o <= 0) { pp[3 * i + 1] = -99; continue; } s.vy -= 9.81 * dt; pp[3 * i] += s.vx * dt; pp[3 * i + 1] += s.vy * dt; pp[3 * i + 2] += s.vz * dt; }
      pGeo.attributes.position.needsUpdate = true; pGeo.attributes.color.needsUpdate = true;
      for (let i = 0; i < NB; i++) { const s = bS[i]; if (s.o <= 0) continue; s.o -= dt; s.vy -= 9.81 * dt; bp[3 * i] += s.vx * dt; bp[3 * i + 1] += s.vy * dt; bp[3 * i + 2] += s.vz * dt;
        const yer0 = hAl(bp[3 * i], bp[3 * i + 2]), yer = yer0 < 0.02 ? YERY : yer0;
        if (s.o <= 0 || (bp[3 * i + 1] <= yer && s.vy < 0)) { if (s.o > 0) sicrat(bp[3 * i], yer, bp[3 * i + 2], 3, 1.3, bc[3 * i], bc[3 * i + 1], bc[3 * i + 2]); s.o = 0; bp[3 * i + 1] = -99; } }
      bGeo.attributes.position.needsUpdate = true; bGeo.attributes.color.needsUpdate = true;
    }

    /* 6. Yere düşen suyun ve içeri giren suyun yeri (işaret) */
    const isaret = new THREE.Group(); kok.add(isaret);
    const etiket = n => { const cv = document.createElement('canvas'); cv.width = cv.height = 96; const g = cv.getContext('2d'); g.fillStyle = '#b26a00'; g.beginPath(); g.arc(48, 48, 44, 0, 6.3); g.fill(); g.strokeStyle = '#fff'; g.lineWidth = 6; g.stroke();
      g.fillStyle = '#fff'; g.font = 'bold 56px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(String(n), 48, 52);
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv), depthTest: false, transparent: true, sizeAttenuation: false })); sp.scale.set(0.045, 0.045, 1); sp.renderOrder = 990; return sp; };
    const icSprite = t => { const cv = document.createElement('canvas'); cv.width = 512; cv.height = 96; const g = cv.getContext('2d'); g.fillStyle = '#6a1b9a'; g.beginPath(); g.roundRect(4, 10, 504, 72, 16); g.fill(); g.fillStyle = '#fff'; g.font = 'bold 36px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(t, 256, 48);
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv), depthTest: false, transparent: true, sizeAttenuation: false })); sp.scale.set(0.17, 0.032, 1); sp.renderOrder = 993; return sp; };
    function icEkle(bi, bj, L) { const x = x0 + (bi + 0.5) * BLK * c, z = zB - (bj + 0.5) * BLK * c; let k = say.icYer.find(q => (q.x - x) ** 2 + (q.z - z) ** 2 < 0.8 * 0.8);
      if (!k) { const o = odaBul(x, z) || odaBul(x, z, 0.2); k = { x, z, L: 0, ad: o ? o.ad : 'oda' }; say.icYer.push(k); const sp = icSprite(HT.ic_isaret + ' · ' + k.ad); sp.position.set(x, 2.9, z); isaret.add(sp); k.sp = sp; }
      k.L += L; }
    function kacakEkle(bi, bj, L, toplamBlok) {
      const x = x0 + (bi + 0.5) * BLK * c, z = zB - (bj + 0.5) * BLK * c;
      let k = say.kacak.find(q => (q.x - x) ** 2 + (q.z - z) ** 2 < 0.6 * 0.6);
      if (!k) { if (toplamBlok < 0.08) return null; k = { x, z, y: kenarKot(bi, bj), L: 0, debi: 0, yeniL: 0, no: say.kacak.length + 1 }; say.kacak.push(k); const sp = etiket(k.no); sp.position.set(x, k.y + 0.22, z); isaret.add(sp); k.sp = sp; }
      k.L += L; k.yeniL += L; return k;
    }

    /* 6b. İnişten çıkan su: boru, ağız, hava, yer. Dördü de akış hesabıdır. Yalnız görüntüdür; litre hesabına girmez (o su inişin ağzında sayılmıştır).
       Boru: inişe giren debi ağza gecikmeyle gelir; düşey borudaki suyun hızı Wyly-Eaton bağıntısından (V = 3 (Q/D)^0,4; ft/sn, gal/dk, inç).
       Ağız: su son parçanın tabanından ince akar; derinliği ve hızı Manning'den (genişlik borunun eni, eğim borunun eğimi).
       Hava: her su parçası ağızdaki hızıyla çıkar, yerçekimiyle düşer. Levhanın kenarlarını yüzey gerilimi toplar (Taylor-Culick hızı); hızlandıkça incelir.
       Yer: tam sığ su denklemleri (HLL akısı, hidrostatik kurgu: Audusse ve ark. 2004), hücre 1,25 cm, adım 3 ms. Su yere debisi ve momentumuyla girer. */
    const zemin = (() => {
      const N = Math.max(1, inisler.length), ZC = 0.0125, ZN = 208, SU = Math.ceil(Math.sqrt(N)), ZW = SU * ZN, ZH = Math.ceil(N / SU) * ZN, ZDT = 0.003, BN = 0.013, GER = 0.072, KR = 0.035;
      const ZT = new Float32Array(ZW * ZH * 4), evX = D.dis[0] / 200, evZ = D.dis[1] / 200;
      const gur = (x, z) => { const hs = (a, b) => { const v = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return v - Math.floor(v); }; const i = Math.floor(x), k = Math.floor(z), fx = x - i, fz = z - k, u = fx * fx * (3 - 2 * fx), w = fz * fz * (3 - 2 * fz); return (hs(i, k) * (1 - u) + hs(i + 1, k) * u) * (1 - w) + (hs(i, k + 1) * (1 - u) + hs(i + 1, k + 1) * u) * w; };
      inisler.forEach((p, k) => { p.ax = k % SU * ZN; p.ay = Math.floor(k / SU) * ZN; p.ox = p.cikis.x + p.yon.x * 0.75 - ZN * ZC / 2; p.oz = p.cikis.z + p.yon.z * 0.75 - ZN * ZC / 2; p.akis = [];
        // yer duvardan dışa %2 eğimlidir; 1–2 mm'lik düzgünsüzlük birikintinin kenarını belirler. Tür: 0 evin altı (duvar), 1 yer, 2 karonun kenarı (su dışarı akar)
        for (let j = 0; j < ZN; j++) for (let i = 0; i < ZN; i++) { const x = p.ox + (i + 0.5) * ZC, z = p.oz + (j + 0.5) * ZC, n = 4 * ((p.ay + j) * ZW + p.ax + i), kn = Math.min(i, j, ZN - 1 - i, ZN - 1 - j);
          const dis = (x - p.cikis.x) * p.yon.x + (z - p.cikis.z) * p.yon.z;
          ZT[n + 1] = Math.abs(x) < evX && Math.abs(z) < evZ ? 0 : kn < 2 ? 2 : 1; ZT[n] = kn < 2 ? -0.2 : -0.02 * dis + 0.0016 * gur(x * 3.1, z * 3.1) + 0.0006 * gur(x * 15, z * 15); ZT[n + 2] = Math.min(1, kn * ZC / 0.35); } });
      const texZ = new THREE.DataTexture(ZT, ZW, ZH, THREE.RGBAFormat, THREE.FloatType); texZ.minFilter = texZ.magFilter = THREE.NearestFilter; texZ.needsUpdate = true;
      let Z0 = new THREE.WebGLRenderTarget(ZW, ZH, rtAyar), Z1 = new THREE.WebGLRenderTarget(ZW, ZH, rtAyar);
      const kay = inisler.map(() => new THREE.Vector4()), mom = inisler.map(() => new THREE.Vector3()); if (!kay.length) { kay.push(new THREE.Vector4()); mom.push(new THREE.Vector3()); }
      const mZem = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, uniforms: { S: { value: null }, T: { value: texZ }, kay: { value: kay }, mom: { value: mom } }, vertexShader: VS, fragmentShader: `precision highp float; precision highp sampler2D; uniform sampler2D S, T; uniform vec4 kay[${N}]; uniform vec3 mom[${N}]; out vec4 o;
      const float G = ${G.toFixed(2)}, dx = ${ZC.toFixed(5)}, dt = ${ZDT.toFixed(4)}, HK = 1e-5, HT = 7e-4;   // HT: kuru zemine ilerlemek için gereken film kalınlığı (ıslatma açısı)
      vec2 hiz(vec3 q){ float h2 = q.x * q.x, h4 = h2 * h2; return q.yz * q.x * 1.41421356 / sqrt(h4 + max(h4, 1e-16)); }
      // L ve R: (derinlik, dik hız, yan hız). Döner: yüzden geçen kütle ve momentum; yan: hangi hücre için (0 sol, 1 sağ)
      vec3 yuz(vec3 L, float zl, vec3 R, float zr, float yan, bool acik){
        float zm = max(zl, zr), hl = max(0., L.x + zl - zm), hr = max(0., R.x + zr - zm), h0 = yan < 0.5 ? L.x : R.x, hs = yan < 0.5 ? hl : hr, ek = 0.5 * G * (h0 * h0 - hs * hs);
        if (!acik && ((R.x < HK && hl < HT) || (L.x < HK && hr < HT))) return vec3(0., 0.5 * G * h0 * h0, 0.);
        if (max(hl, hr) < HK) return vec3(0., ek + 0.5 * G * hs * hs, 0.);
        float cl = sqrt(G * hl), cr = sqrt(G * hr), sl = min(L.y - cl, R.y - cr), sr = max(L.y + cl, R.y + cr);
        if (hl < HK) { sl = R.y - 2. * cr; sr = R.y + cr; } if (hr < HK) { sr = L.y + 2. * cl; sl = L.y - cl; }
        vec3 UL = vec3(hl, hl * L.y, hl * L.z), UR = vec3(hr, hr * R.y, hr * R.z), FL = vec3(UL.y, UL.y * L.y + 0.5 * G * hl * hl, UL.y * L.z), FR = vec3(UR.y, UR.y * R.y + 0.5 * G * hr * hr, UR.y * R.z);
        vec3 F = sl >= 0. ? FL : sr <= 0. ? FR : (sr * FL - sl * FR + sl * sr * (UR - UL)) / (sr - sl);
        return F + vec3(0., ek, 0.);
      }
      void main(){ ivec2 p = ivec2(gl_FragCoord.xy); vec4 s = texelFetch(S, p, 0), t = texelFetch(T, p, 0); if (t.y < 0.5) { o = vec4(0.); return; }
        vec2 v = hiz(s.xyz); vec3 net = vec3(0.);
        for (int k = 0; k < 4; k++) { ivec2 d = k == 0 ? ivec2(1, 0) : k == 1 ? ivec2(-1, 0) : k == 2 ? ivec2(0, 1) : ivec2(0, -1), q = p + d;
          if (q.x < 0 || q.y < 0 || q.x >= ${ZW} || q.y >= ${ZH}) continue;
          vec4 sn = texelFetch(S, q, 0), tn = texelFetch(T, q, 0); vec2 vn = hiz(sn.xyz); bool xy = k < 2; float yon = (k == 0 || k == 2) ? 1. : -1.;
          vec3 B = vec3(s.x, xy ? v : v.yx), K = tn.y < 0.5 ? vec3(s.x, -B.y, B.z) : vec3(sn.x, xy ? vn : vn.yx); float zk = tn.y < 0.5 ? t.x : tn.x; bool acik = t.y > 1.5 || tn.y > 1.5;
          vec3 F = yon > 0. ? yuz(B, t.x, K, zk, 0., acik) : yuz(K, zk, B, t.x, 1., acik); net -= yon * (xy ? F : F.xzy); }
        if (t.y > 1.5) { o = vec4(0., 0., 0., s.a + max(0., net.x) * dt / dx); return; }
        vec3 u = s.xyz + net * dt / dx; u.x = max(0., u.x);
        int k = p.x / ${ZN} + ${SU} * (p.y / ${ZN}); if (k < ${N}) { vec2 r = (vec2(p) + 0.5 - kay[k].xy) / kay[k].z; float w = 1. - dot(r, r); if (w > 0.) { float m = kay[k].w * w * dt; u += vec3(m, m * (mom[k].xy + mom[k].z * r)); } }
        vec2 w = hiz(u); float h = max(u.x, 1e-4), hb = length(w); u.yz = u.x * w / (1. + dt * (G * ${(BN * BN).toExponential(4)} * hb / pow(h, 1.33333) + 3e-6 / (h * h)));   // Manning ve ince filmde ağdalık
        hb = u.x > HK ? length(u.yz) / u.x : 0.; if (hb > 2.) u.yz *= 2. / hb; if (u.x < HK) u.yz = vec2(0.);
        o = vec4(u, max(s.a * (1. - dt / 90.), u.x > 3e-5 ? 1. : 0.)); }` });

      /* boru ve ağız */
      // akis: {t: suyun ağza vardığı an, v: o ana kadar ağızdan çıkan litre}. Litre sayımdan gelir (p.L); debi litrenin 0,45 sn'deki artışıdır. Böylece boruya giren her litre ağızdan çıkar.
      const PENCERE = 0.45, hacim = (p, t) => { const a = p.akis; if (!a.length || t <= a[0].t) return a.length ? a[0].v : 0; for (let i = a.length - 1; i > 0; i--) if (t >= a[i - 1].t) { const b = a[i - 1], d = a[i]; return t >= d.t ? d.v : b.v + (d.v - b.v) * (t - b.t) / Math.max(1e-6, d.t - b.t); } return a[0].v; };
      const debi = (p, t) => (hacim(p, t) - hacim(p, t - PENCERE)) / PENCERE / 1000;   // m³/sn
      const agiz = (p, q) => { const S = Math.max(0.05, -p.eksen.y), h = Math.pow(q * MANNING / (p.en * Math.sqrt(S)), 0.6); return { h, v: q / (p.en * Math.max(h, 1e-6)) }; };
      const boruda = (p, q) => { const cap = 4 * p.en * p.kalin / (2 * (p.en + p.kalin)), V = 0.3048 * 3 * Math.pow(Math.max(q, 1e-6) * 15850.3 / (cap * 39.37), 0.4); return (p.agiz.y - p.cikis.y) / V; };   // düşey boruda suyun son hızı (Wyly ve Eaton) → borudaki süre, sn
      const giren = (p, t, dts) => { const a = p.akis, q = Math.max(0, p.L - p.Lonce) / dts / 1000, v = boruda(p, q) + t; let ilk = null; if (!a.length) { if (q < 1e-7) return; a.push({ t: v - dts, v: p.Lonce }); }   // t: sayım anı
        while (a.length && a[a.length - 1].t > v - 0.02) ilk = a.pop();   // hızlı su öndeki yavaş suya yetişir ve onu da götürür
        if (!a.length) a.push({ t: v - 0.3, v: ilk.v }); a.push({ t: v, v: p.L }); while (a.length > 3 && a[1].t < say.simT - 2) a.shift(); };
      const titre = (p, t, k) => { const s = k * 17.3 + p.ax * 0.37 + p.ay * 0.71, n = x => { const i = Math.floor(x), f = x - i, h = v => { const q = Math.sin(v * 127.1 + s) * 43758.5453; return q - Math.floor(q); }; return h(i) + (h(i + 1) - h(i)) * f * f * (3 - 2 * f); }; return (n(t * 11) - 0.5) * 1.3 + (n(t * 27) - 0.5) * 0.7; };   // akışın çalkantısı, −1…1

      /* havadaki su: halka = aynı anda ağızdan çıkmış su. Yeri ve hızı serbest düşüşten; kesiti kütlenin korunumundan. */
      const HALKA = 34, DILIM = 20, NV = (HALKA + 1) * (DILIM + 1), ix = []; for (let i = 0; i < HALKA; i++) for (let k = 0; k < DILIM; k++) { const a = i * (DILIM + 1) + k, b = a + DILIM + 1; ix.push(a, b, a + 1, b, b + 1, a + 1); }
      const suMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide,
        vertexShader: 'attribute vec3 bilgi; varying vec3 vB, vN, vP; void main(){ vB = bilgi; vN = normalize(normalMatrix * normal); vec4 mv = modelViewMatrix * vec4(position, 1.); vP = mv.xyz; gl_Position = projectionMatrix * mv; }',   // bilgi: ağızdan çıktığı an, enine yer, düşme oranı
        fragmentShader: `varying vec3 vB, vN, vP;
          float hs(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
          float gn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hs(i), hs(i + vec2(1, 0)), f.x), mix(hs(i + vec2(0, 1)), hs(i + vec2(1, 1)), f.x), f.y); }
          void main(){ float n1 = gn(vec2(vB.y * 5., vB.x * 24.)), n2 = gn(vec2(vB.y * 13. + 7., vB.x * 60.));   // desen suyla birlikte akar: aynı anda çıkan su aynı deseni taşır
            vec3 N = normalize(vN + 0.55 * vec3(n1 - 0.5, n2 - 0.5, n1 - n2)), V = normalize(-vP); if (dot(N, V) < 0.) N = -N; float nv = max(dot(N, V), 0.), F = 0.03 + 0.97 * pow(1. - nv, 4.);
            vec3 R = reflect(-V, N), gok = mix(vec3(0.42, 0.47, 0.52), vec3(0.80, 0.84, 0.88), smoothstep(-0.2, 0.9, R.y)); float par = pow(max(dot(R, normalize(vec3(0.35, 0.8, 0.5))), 0.), 90.) * 1.3;
            float kopuk = smoothstep(0.60, 0.92, n1 * 0.6 + n2 * 0.4) * (0.15 + 0.75 * vB.z);
            float alfa = 0.20 + 0.10 * vB.z, A = clamp(alfa + F * 0.9 + kopuk * 0.6 + par, 0., 0.96);
            vec3 renk = (vec3(0.10, 0.34, 0.50) * alfa + gok * F * 0.9 + vec3(0.85, 0.92, 0.97) * kopuk * 0.6 + par) / max(alfa + F * 0.9 + kopuk * 0.6 + par, 1e-3);
            gl_FragColor = vec4(pow(renk, vec3(1. / 2.2)), A); }` });
      inisler.forEach(p => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(NV * 3), 3)); g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(NV * 3), 3)); g.setAttribute('bilgi', new THREE.BufferAttribute(new Float32Array(NV * 3), 3)); g.setIndex(ix);
        p.ak = new THREE.Mesh(g, suMat); p.ak.frustumCulled = false; p.ak.renderOrder = 903; p.ak.visible = false; kok.add(p.ak);
        p.yan = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), p.yon).normalize(); p.ust = new THREE.Vector3().crossVectors(p.eksen, p.yan).normalize(); if (p.ust.y < 0) p.ust.negate();
        // borunun ağzı: model parçası dolu kutudur; ağızda koyu bir yüz borunun içini gösterir
        const a = new THREE.Mesh(new THREE.PlaneGeometry(p.en - 0.006, p.kalin - 0.006), new THREE.MeshBasicMaterial({ color: 0x050607 })); a.position.copy(p.cikis).addScaledVector(p.eksen, 0.0012); a.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(p.yan, new THREE.Vector3().crossVectors(p.eksen, p.yan), p.eksen)); a.renderOrder = 1; kok.add(a); });
      const P = new THREE.Vector3(), Vv = new THREE.Vector3(), Nn = new THREE.Vector3(), g9 = new THREE.Vector3(0, -G, 0);
      const cikan = (p, te, q) => { const a = agiz(p, q), v = a.v * (1 + 0.06 * titre(p, te, 1)); return { a, v, p0: p.cikis.clone().addScaledVector(p.ust, -p.kalin / 2 + 0.003 + a.h / 2), v0: p.eksen.clone().multiplyScalar(v).addScaledVector(p.yan, 0.05 * titre(p, te, 2)) }; };
      const dusus = c => { const b = -c.v0.y, h = c.p0.y - YERY; return (-b + Math.sqrt(b * b + 2 * G * h)) / G; };   // yere varış süresi
      function havada(p, t) { const q0 = debi(p, t), qs = debi(p, t - 0.25); if (q0 < 1e-7 && qs < 1e-7) { p.ak.visible = false; p.yerQ = 0; return; }
        const sure = dusus(cikan(p, t, Math.max(q0, qs))), at = p.ak.geometry.attributes, po = at.position.array, no = at.normal.array, bi = at.bilgi.array;
        for (let i = 0; i <= HALKA; i++) { const ta = sure * i / HALKA * 1.02, te = t - ta, q = debi(p, te), c = cikan(p, te, Math.max(q, 1e-7)), e0 = Math.max(c.a.h, 2e-4);
          P.copy(c.p0).addScaledVector(c.v0, ta).addScaledVector(g9, 0.5 * ta * ta); Vv.copy(c.v0).addScaledVector(g9, ta); const hiz = Vv.length(), A = q / hiz;
          const en = Math.max(2 * Math.sqrt(A / Math.PI), p.en - 0.006 - 2 * Math.sqrt(2 * GER / (1000 * e0)) * ta) * (1 + 0.10 * titre(p, te, 3)), kal = 4 * A / (Math.PI * Math.max(en, 1e-4));   // Taylor-Culick: levhanın kenarı içeri çekilir
          Nn.crossVectors(Vv, p.yan).normalize(); if (Nn.y < 0) Nn.negate();
          for (let k = 0; k <= DILIM; k++) { const f = k / DILIM * 2 * Math.PI, s = Math.cos(f), u = Math.sin(f), n = 3 * (i * (DILIM + 1) + k), y = u * kal / 2 * (0.7 + 0.9 * s * s);
            po[n] = P.x + p.yan.x * s * en / 2 + Nn.x * y; po[n + 1] = P.y + p.yan.y * s * en / 2 + Nn.y * y; po[n + 2] = P.z + p.yan.z * s * en / 2 + Nn.z * y;
            const a = s / Math.max(en, 1e-4), b = u / Math.max(kal, 1e-4), l = Math.hypot(a, b); no[n] = (p.yan.x * a + Nn.x * b) / l; no[n + 1] = (p.yan.y * a + Nn.y * b) / l; no[n + 2] = (p.yan.z * a + Nn.z * b) / l;
            bi[n] = te % 1000; bi[n + 1] = s; bi[n + 2] = i / HALKA; } }
        at.position.needsUpdate = at.normal.needsUpdate = at.bilgi.needsUpdate = true; p.ak.visible = true;
        // yere varan su: `sure` önce ağızdan çıkmıştır
        const q1 = debi(p, t - sure), sn = dusus(cikan(p, t - sure, Math.max(q1, 1e-7))), te = t - sn, q = debi(p, te), c = cikan(p, te, Math.max(q, 1e-7)); P.copy(c.p0).addScaledVector(c.v0, sn).addScaledVector(g9, 0.5 * sn * sn); Vv.copy(c.v0).addScaledVector(g9, sn); p.yerQ = q; p.yerP = P.clone(); p.yerV = Vv.clone(); }
      function kaynak() {   // düşen suyun yere girişi: debi ve yatay momentum; düşey hız çarpma yerinden dışa açılır
        inisler.forEach((p, k) => { if (!p.yerQ) { kay[k].set(0, 0, 1, 0); return; } const cx = p.ax + (p.yerP.x - p.ox) / ZC, cy = p.ay + (p.yerP.z - p.oz) / ZC, R = KR / ZC; let w = 0;
          for (let j = Math.floor(cy - R - 1); j <= cy + R + 1; j++) for (let i = Math.floor(cx - R - 1); i <= cx + R + 1; i++) w += Math.max(0, 1 - ((i + 0.5 - cx) ** 2 + (j + 0.5 - cy) ** 2) / (R * R));
          kay[k].set(cx, cy, R, p.yerQ / (w * ZC * ZC)); mom[k].set(p.yerV.x, p.yerV.z, 1.1 * Math.abs(p.yerV.y)); }); }

      /* sıçrayan damlalar: çarpma hızının bir kısmıyla fırlar, yerçekimiyle düşer */
      const ND = 1400, dp = new Float32Array(ND * 3).fill(-99), db = new Float32Array(ND), dS = Array.from({ length: ND }, () => ({ vx: 0, vy: 0, vz: 0, c: 0 })); let di_ = 0;
      const dGeo = new THREE.BufferGeometry(); dGeo.setAttribute('position', new THREE.BufferAttribute(dp, 3)); dGeo.setAttribute('boy', new THREE.BufferAttribute(db, 1));
      const dMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { olcek: { value: 500 } }, vertexShader: 'attribute float boy; uniform float olcek; varying float vS; void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * mv; float b = boy * olcek * projectionMatrix[1][1] / -mv.z; gl_PointSize = max(b, 1.); vS = min(1., b); }',
        fragmentShader: 'varying float vS; void main(){ vec2 q = gl_PointCoord * 2. - 1.; float r = dot(q, q); if (r > 1.) discard; float k = smoothstep(0.25, 1., r) * 0.5 + smoothstep(0.35, 0., length(q - vec2(-0.3, -0.4))); gl_FragColor = vec4(mix(vec3(0.42, 0.50, 0.56), vec3(0.93, 0.97, 1.), k), (0.35 + 0.6 * k) * vS); }' });
      const dNok = new THREE.Points(dGeo, dMat); dNok.frustumCulled = false; dNok.renderOrder = 962; kok.add(dNok);
      function damlalar(dt) { dMat.uniforms.olcek.value = renderer.domElement.height / 2;
        for (let i = 0; i < ND; i++) { const s = dS[i]; if (!s.c) continue; s.vy -= G * dt; dp[3 * i] += s.vx * dt; dp[3 * i + 1] += s.vy * dt; dp[3 * i + 2] += s.vz * dt; if (dp[3 * i + 1] < YERY + 0.003) { s.c = 0; dp[3 * i + 1] = -99; } }
        inisler.forEach(p => { if (!p.yerQ) return; let n = p.yerQ * 2.4e6 * dt; n = Math.floor(n) + (Math.random() < n % 1 ? 1 : 0); const vc = p.yerV.length();
          for (let k = 0; k < n; k++) { const s = dS[di_], a = Math.random() * 6.2832, e = 0.5 + Math.random() * 0.85, v = vc * (0.18 + 0.45 * Math.random() ** 2), r = 0.012 + Math.random() * 0.02; s.c = 1;
            s.vx = Math.cos(a) * Math.cos(e) * v + p.yerV.x * 0.22; s.vz = Math.sin(a) * Math.cos(e) * v + p.yerV.z * 0.22; s.vy = Math.sin(e) * v; dp[3 * di_] = p.yerP.x + Math.cos(a) * r; dp[3 * di_ + 1] = YERY + 0.006; dp[3 * di_ + 2] = p.yerP.z + Math.sin(a) * r; db[di_] = 0.0022 + 0.0048 * Math.random() ** 2; di_ = (di_ + 1) % ND; } });
        dGeo.attributes.position.needsUpdate = true; dGeo.attributes.boy.needsUpdate = true; }

      /* yerdeki suyun yüzeyi */
      const ST = DAR ? 2 : 1, M = Math.floor((ZN - 1) / ST) + 1, ij = new Float32Array(M * M * 2), zx = new Uint32Array((M - 1) * (M - 1) * 6); for (let j = 0, n = 0; j < M; j++) for (let i = 0; i < M; i++) { ij[n++] = i * ST; ij[n++] = j * ST; }
      for (let j = 0, n = 0; j < M - 1; j++) for (let i = 0; i < M - 1; i++) { const a = j * M + i, b = a + 1, d = a + M, e = d + 1; zx[n++] = a; zx[n++] = d; zx[n++] = b; zx[n++] = b; zx[n++] = d; zx[n++] = e; }
      const zGeo = new THREE.BufferGeometry(); zGeo.setAttribute('ij', new THREE.BufferAttribute(ij, 2)); zGeo.setIndex(new THREE.BufferAttribute(zx, 1)); zGeo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 50);
      const ortak = { S: { value: null }, T: { value: texZ }, t: { value: 0 }, sis: su.material.uniforms.sis, sisR: su.material.uniforms.sisR, kam: su.material.uniforms.kam, analiz: su.material.uniforms.analiz };
      inisler.forEach(p => { const m = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, transparent: true, depthWrite: false, uniforms: { ...ortak, yer: { value: new THREE.Vector4(p.ax, p.ay, p.ox, p.oz) }, vur: { value: p.vur = new THREE.Vector3(0, 0, 0) } },
        vertexShader: `precision highp float; precision highp sampler2D; in vec2 ij; uniform sampler2D S, T; uniform mat4 viewMatrix, projectionMatrix; uniform vec4 yer; out float vH, vIz, vSol; out vec3 vN, vW; out vec2 vHiz;
        vec2 al(ivec2 p){ p = clamp(p, ivec2(0), ivec2(${ZN - 1})) + ivec2(yer.xy); vec4 t = texelFetch(T, p, 0); return vec2(t.x, t.y > 0.5 && t.y < 1.5 ? texelFetch(S, p, 0).x : 0.); }
        void main(){ ivec2 p = ivec2(ij); vec4 s = texelFetch(S, p + ivec2(yer.xy), 0), t = texelFetch(T, p + ivec2(yer.xy), 0); bool z = t.y > 0.5 && t.y < 1.5; vSol = z ? t.z : 0.; float hh = 0., iz = 0.; vec2 qq = vec2(0.);   // 3 × 3 ağırlıklı ortalama: su kenarı hücre basamağı göstermez
          for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) { ivec2 q = clamp(p + ivec2(i, j), ivec2(0), ivec2(${ZN - 1})) + ivec2(yer.xy); vec4 a = texelFetch(S, q, 0); float w = (i == 0 ? 2. : 1.) * (j == 0 ? 2. : 1.) / 16.; if (texelFetch(T, q, 0).y > 1.5) continue; hh += w * a.x; iz += w * a.a; qq += w * a.yz; } vH = hh; vIz = iz;
          vec2 a = al(p + ivec2(1, 0)), b = al(p - ivec2(1, 0)), c = al(p + ivec2(0, 1)), d = al(p - ivec2(0, 1)); vN = normalize(vec3((b.y - a.y) / ${(2 * ZC).toFixed(4)}, 1., (d.y - c.y) / ${(2 * ZC).toFixed(4)}));
          vHiz = vH > 1e-4 ? qq / max(vH, 3e-4) : vec2(0.); vW = vec3(yer.z + (ij.x + 0.5) * ${ZC.toFixed(5)}, ${(YERY + 0.0035).toFixed(4)} + vH, yer.w + (ij.y + 0.5) * ${ZC.toFixed(5)}); gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.); }`,
        fragmentShader: `precision highp float; in float vH, vIz, vSol; in vec3 vN, vW; in vec2 vHiz; uniform float t, analiz; uniform vec4 sis; uniform vec3 sisR, kam, vur; out vec4 o;
        float hs(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float gn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hs(i), hs(i + vec2(1, 0)), f.x), mix(hs(i + vec2(0, 1)), hs(i + vec2(1, 1)), f.x), f.y); }
        // desen suyun kendi hızıyla taşınır: iki evreli taşıma (0,3 sn'de bir yenilenir), akış yönünde uzar
        float cizgi(vec2 P, vec2 d, float k){ float a = 0.; for (int i = -2; i <= 2; i++) a += gn((P + d * float(i) * 0.017) * k); return a / 5.; }
        void main(){ float film = smoothstep(1.2e-4, 5e-4, vH), islak = max(film, 0.45 * smoothstep(0.2, 0.8, vIz)) * vSol; if (islak < 0.01) discard; float hz = length(vHiz); vec2 d = vHiz / max(hz, 0.02);
          float f = fract(t / 0.3), g = fract(t / 0.3 + 0.5), w = abs(2. * f - 1.); vec2 Pa = vW.xz - vHiz * (f - 0.5) * 0.3 + mod(floor(t / 0.3), 64.) * 0.37, Pb = vW.xz - vHiz * (g - 0.5) * 0.3 + mod(floor(t / 0.3 + 0.5), 64.) * 0.61 + 5.;
          float c1 = mix(cizgi(Pa, d, 90.), cizgi(Pb, d, 90.), w), c2 = mix(cizgi(Pa + 3., d, 170.), cizgi(Pb + 3., d, 170.), w), canli = film * smoothstep(0.01, 0.35, hz);
          vec2 rr = vW.xz - vur.xy; float r = length(rr), dl = 0.; vec2 e = rr / max(r, 1e-3);   // çarpma yerinden yayılan küçük dalgalar (boy 2–3,5 cm; suyla birlikte dışa gider)
          { float yk = smoothstep(0.26, 0.08, r) * min(1., vur.z * 3.), dd = gn(e * 13. + t * 0.9), cp = gn(vec2(r * 75. - t * 55., 0.) + e * 9.);   // çarpma yerinde su ışınlar hâlinde dışa açılır
            c1 = mix(c1, dd, yk); c2 = mix(c2, 0.35 * gn(e * 27. - t * 1.3) + 0.65 * cp, yk); }
          { float b = gn(rr * 9. + 3.) * 5., s1 = r * 190. - t * 50. + b, s2 = r * 285. - t * 80. + b * 1.7; dl = (sin(s1) * 0.6 + sin(s2) * 0.4) * vur.z * exp(-r / 0.28) * smoothstep(0.08, 0.20, r) * film; }
          vec3 V = normalize(kam - vW), N = normalize(vN * vec3(2.2, 1., 2.2) + vec3(c1 - 0.5, 0., c2 - 0.5) * 1.7 * canli + vec3(e.x, 0., e.y) * dl * 0.13);
          float F = min(1., (0.03 + 0.97 * pow(1. - max(dot(N, V), 0.), 5.)) * 1.6 + 0.04); vec3 R = reflect(-V, N), gok = mix(vec3(0.30, 0.35, 0.40), vec3(0.86, 0.90, 0.94), smoothstep(0.1, 0.95, R.y)); float par = pow(max(dot(R, normalize(vec3(0.35, 0.8, 0.5))), 0.), 120.) * 1.5 * film;
          F *= 0.35 + 0.65 * film; float derin = smoothstep(4e-4, 8e-3, vH);
          float kopuk = max(smoothstep(0.50, 0.74, c1 * 0.45 + c2 * 0.55) * smoothstep(0.05, 0.55, hz) * mix(0.6, 0.42, smoothstep(0.3, 0.1, r)), vur.z * exp(-r * r / 0.0022) * (0.35 + 0.65 * smoothstep(0.42, 0.62, c2))) * film;
          vec3 govde = mix(vec3(0.010, 0.022, 0.030), vec3(0.08, 0.28, 0.42), derin * film); if (analiz > 0.5) govde = mix(vec3(0.0, 0.25, 0.9), vec3(0.0, 0.95, 0.9), clamp(hz / 1.2, 0., 1.));
          float alfa = mix(0.38, 0.62, derin); if (analiz > 0.5 && film > 0.5) alfa = 0.85; float top = alfa + F + kopuk * 0.7 + par;
          vec3 renk = (govde * alfa + gok * F + vec3(0.85, 0.92, 0.97) * kopuk * 0.7 + par) / max(top, 1e-3); renk = mix(renk, sisR, smoothstep(sis.x, sis.y, length(kam - vW)));
          o = vec4(pow(renk, vec3(1. / 2.2)), clamp(top, 0., 1.) * islak); }` });
        const o = new THREE.Mesh(zGeo, m); o.frustumCulled = false; o.renderOrder = 895; kok.add(o); });

      let artik = 0;
      return { giren, debi, Z: () => Z0, ZC, ZN, ZW, ZH, ZT,
        oku() { const f = new Float32Array(ZW * ZH * 4); renderer.readRenderTargetPixels(Z0, 0, 0, ZW, ZH, f); return f; },   // yalnız test okur
        adim(sn) { const t = say.simT; inisler.forEach(p => havada(p, t)); kaynak(); artik += sn; let n = Math.floor(artik / ZDT + 1e-6); artik -= n * ZDT;
          for (; n > 0; n--) { mZem.uniforms.S.value = Z0.texture; gec(mZem, Z1); [Z0, Z1] = [Z1, Z0]; } renderer.setRenderTarget(null); damlalar(sn);
          ortak.S.value = Z0.texture; ortak.t.value = t % 600; inisler.forEach(p => { if (p.yerQ) p.vur.set(p.yerP.x, p.yerP.z, Math.min(1, p.yerQ * 6e4 / 6)); else p.vur.z = 0; }); },
        kurut() { bosalt([Z0, Z1]); inisler.forEach(p => { p.akis.length = 0; p.yerQ = 0; p.ak.visible = false; p.vur.z = 0; }); dS.forEach((s, i) => { s.c = 0; dp[3 * i + 1] = -99; }); dGeo.attributes.position.needsUpdate = true; artik = 0; ortak.S.value = Z0.texture; } };
    })();
    // iniş ağzı evin ya da çatının arkasındaysa etiketi gizlenir: kameradan ağza giden çizgi evin gövdesinden (odaların kutusu) ve çatı yüzeyinden
    // (üstündeki 30 cm'lik kabuk; saçağın altından geçen çizgi kabuğa girmez) geçmemeli
    const govde = new THREE.Box3(); odaKutu.forEach(q => { govde.expandByPoint(new THREE.Vector3(q.xa, 0, q.za)); govde.expandByPoint(new THREE.Vector3(q.xb, 2.4, q.zb)); });
    const onde = q => { const y = new THREE.Vector3().subVectors(q, camera.position), u = y.length(), v = new THREE.Ray(camera.position, y.normalize()).intersectBox(govde, new THREE.Vector3()); if (v && v.distanceTo(camera.position) <= u - 0.02) return false;
      for (let a = 0; a < u; a += 0.05) { const px = camera.position.x + y.x * a, py = camera.position.y + y.y * a, h = hAl(px, camera.position.z + y.z * a); if (h > YER && py < h && py > h - 0.3) return false; } return true; };
    const yaziSprite = () => { const cv = document.createElement('canvas'); cv.width = 256; cv.height = 80; const tx = new THREE.CanvasTexture(cv); const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tx, depthTest: false, transparent: true, sizeAttenuation: false })); sp.scale.set(0.115, 0.036, 1).multiplyScalar(DAR ? 0.8 : 1); sp.renderOrder = 991;
      sp.userData.yaz = t => { const g = cv.getContext('2d'); g.clearRect(0, 0, 256, 80); g.fillStyle = 'rgba(18,60,92,.88)'; g.beginPath(); g.roundRect(4, 8, 248, 64, 30); g.fill(); g.fillStyle = '#fff'; g.font = 'bold 38px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(t, 128, 42); tx.needsUpdate = true; }; return sp; };
    inisler.forEach(p => { p.grup = new THREE.Group(); kok.add(p.grup);
      p.yazi = yaziSprite(); p.yazi.position.set(p.cikis.x + p.yon.x * 0.1, p.cikis.y + 0.42, p.cikis.z + p.yon.z * 0.1); p.yazi.visible = false; p.grup.add(p.yazi); p.yazilan = ''; });
    function yaziGuncelle() {   // sayımdan sonra: inişin L/dk yazısı
      inisler.forEach(p => { p.debi = zemin.debi(p, say.simT) * 6e4; const t = `${f1(p.debi)} L/dk`; if (p.debi >= 0.3 && t !== p.yazilan) { p.yazi.userData.yaz(t); p.yazilan = t; } }); }

    /* 7. Hava: kapalı gökyüzü ışığı. Sekme kapanınca (`havaGeri`) ışık, sis, zemin ve ön onay sayfası eski hâline döner. */
    const isiklar = [], kagitlar = []; scene.traverse(o => { if (o.isLight) isiklar.push([o, o.intensity]); if (o.name === 'Ön onay sayfası') kagitlar.push([o, o.visible]); });
    const once = { near: scene.fog.near, far: scene.fog.far, rough: groundMat.roughness, metal: groundMat.metalness };
    function hava() {
      const sc = new THREE.Color(0x8a959d); scene.background = sc; scene.fog.color.copy(sc); scene.fog.near = 18; scene.fog.far = 60;
      isiklar.forEach(([o, i]) => { o.intensity = o.isDirectionalLight ? i * 0.42 : i * 0.78; });
      groundMat.color.set(0x454c4f); groundMat.roughness = 0.22; groundMat.metalness = 0;
      kagitlar.forEach(([o]) => { o.visible = false; });
      su.material.uniforms.sis.value.set(scene.fog.near, scene.fog.far, 0, 0); su.material.uniforms.sisR.value.copy(sc);
      kok.visible = true; renderer.shadowMap.autoUpdate = false; renderer.shadowMap.needsUpdate = true;   // sahne durağan: gölge bir kez
    }
    function havaGeri() {
      kok.visible = false; scene.fog.near = once.near; scene.fog.far = once.far; isiklar.forEach(([o, i]) => { o.intensity = i; });
      groundMat.roughness = once.rough; groundMat.metalness = once.metal; kagitlar.forEach(([o, v]) => { o.visible = v; }); applyTheme();
      renderer.shadowMap.autoUpdate = true; renderer.shadowMap.needsUpdate = true;
    }
    const ok = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 5.2, 0), 1.6, 0xffffff, 0.45, 0.28); ok.traverse(o => { if (o.material) { o.material.depthTest = false; o.material.transparent = true; o.material.opacity = 0.85; } }); ok.renderOrder = 980; kok.add(ok);   // rüzgâr oku

    /* 8. Kare. Hesap adımı sabittir (6 ms; 3 ms ile fark: yere düşen %0,03, iniş %1,5): kare hızı sonucu değiştirmez, yalnız benzetimin hızını değiştirir. */
    let sonT = 0, kareNo = 0, birikim = 0, uyum = 0;
    const HIZ = { sinir: DAR ? 5 : 7, en_cok: 7, kare_sn: 1 / 60, oran: 1, piksel: 0 };
    function ileri(dt) {   // dt: saniye (benzetim süresi)
      if (!ay.duraklat) {
        birikim += dt; const n = Math.min(ay.elle ? 20 : HIZ.sinir, Math.floor(birikim / DT + 1e-6)); birikim -= n * DT; if (birikim > 3 * DT) birikim = 0;
        if (n) adim(n);
        say.sonN = n;
        zemin.adim(n * DT); parcacik(Math.min(dt, 0.05));
        if (++kareNo % 10 === 0) { const { yeni, dts } = sayim();
          say.kacak.forEach(k => { k.yeniL = 0; });
          yeni.forEach(([bi, bj, L, tur, top]) => { const x = x0 + (bi + 0.5) * BLK * c, z = zB - (bj + 0.5) * BLK * c, y = kenarKot(bi, bj);
            if (tur === 1) kacakEkle(bi, bj, L, top);
            const adet = Math.min(6, Math.ceil(L / 0.004)); for (let k = 0; k < adet; k++) dusur(x + (Math.random() - 0.5) * 0.08, y - Math.random() * 0.3, z + (Math.random() - 0.5) * 0.08, 0, -Math.random(), 0, ...(tur === 1 ? [1, 0.72, 0.1] : [0.55, 0.8, 1])); });
          say.kacak.forEach(k => { k.debi = 0.6 * k.debi + 0.4 * k.yeniL / dts * 60; k.sp.material.opacity = k.debi > 0.01 ? 1 : 0.55; });
          inisler.forEach(p => zemin.giren(p, say.simT, dts)); yaziGuncelle(); yaz(); }
      }
      inisler.forEach(p => { p.yazi.visible = p.debi >= 0.3 && onde(p.cikis); });   // kamera dönünce ve duraklatılmışken de güncellenir
      const u = su.material.uniforms; u.S.value = A.texture; u.t.value = say.simT; u.yagmur.value = ay.acik ? ay.yagmur / 100 : 0; u.kam.value.copy(camera.position);
      const r = ruzgar(), d = new THREE.Vector3(r.x, 0, r.z), l = d.length(); ok.visible = l > 0.02; if (l > 0.02) { ok.setDirection(d.normalize()); ok.setLength(0.8 + 1.6 * Math.min(1, l), 0.45, 0.28); }
      ygMat.opacity = 0.18 + 0.2 * Math.min(1, ay.yagmur / 100);
    }
    /* Akıcılık: kare süresi hedeften uzunsa kare başına hesap adımı azalır (benzetim yavaşlar, sonuç aynı kalır); yetmezse çizim çözünürlüğü iner. */
    function uyarla(ham) {
      HIZ.kare_sn += (Math.min(ham, 2) - HIZ.kare_sn) * (uyum < 10 ? 0.4 : 0.1);
      if (++uyum % 20) { if (uyum > 10) say.kareSn = 1 / HIZ.kare_sn; return; } const hedef = 1 / HT.kare_hedefi;
      if (HIZ.kare_sn > hedef * 1.04) {   // ekranı 30 kare/sn'de sabit olan telefon yavaş sayılmaz
        if (HIZ.sinir > 2) HIZ.sinir = Math.max(2, Math.floor(HIZ.sinir * 0.75)); else if (HIZ.piksel < 2) { if (!HIZ.piksel++) HIZ.tam = renderer.getPixelRatio(); renderer.setPixelRatio(Math.max(0.6, renderer.getPixelRatio() * 0.75)); resize(); } }
      else if (HIZ.kare_sn < hedef * 0.75 && HIZ.sinir < HIZ.en_cok) HIZ.sinir++;
      say.kareSn = 1 / HIZ.kare_sn; }
    const uyumBastan = () => { if (HIZ.piksel) { renderer.setPixelRatio(HIZ.tam); resize(); } sonT = 0; uyum = 0; HIZ.piksel = 0; HIZ.kare_sn = 1 / 60; HIZ.sinir = DAR ? 5 : 7; say.kareSn = 0; };   // sekme açılınca ve sayfa yeniden görününce ölçüm ve çizim çözünürlüğü baştan başlar
    // sis kameranın uzaklığına uyar: dar ekranda kamera uzaklaşınca ev sisin içinde kalmaz
    const sisAyar = () => { const d = Math.max(18, camera.position.distanceTo(controls.target) * 1.05); scene.fog.near = d; scene.fog.far = d + 42; su.material.uniforms.sis.value.set(d, d + 42, 0, 0); };
    function kare() { sisAyar(); if (say.ruzgarDegisti) { say.ruzgarDegisti = false; yagisYaz(); } const t = performance.now() / 1000, ham = sonT ? t - sonT : 1 / 60; sonT = t; if (ay.elle) return; uyarla(ham); ileri(Math.min(0.05, ham));
      if (!ay.duraklat) { HIZ.oran += ((say.sonN || 0) * DT / Math.max(ham, 1e-3) - HIZ.oran) * 0.05; say.oran = HIZ.oran; } }
    yagisYaz();
    return { ay, say, inisler, kubbe, kok, W, Hh, T, c, x0, zB, DT, adim, sayim, ileri, kurut, delik, fark, yagisYaz, uyumBastan, oku, icBlok, BW, BLK, alan: () => yagisAlan, su, hava, havaGeri, uyarla, kare, zemin };
  }

  /* ---------- Yazılar ve düğmeler ---------- */
  const L = v => (v > 0 && v < 0.001 ? '< 0,001' : v > 0 && v < 0.05 ? v.toLocaleString('tr-TR', { minimumFractionDigits: 3, maximumFractionDigits: 3 }) : f1(v)) + ' L';
  function yaz() {
    $('hvYagY').textContent = `${ay.yagmur} ${YA.siddet.birim}`; $('hvRuzY').textContent = `${ay.ruzgar} ${YA.ruzgar.birim}`; $('hvYonY').textContent = `${ay.yon}${YA.yon.birim}`;
    $('hvAc').textContent = ay.acik ? HT.yagmur_acik : HT.yagmur_kapali; $('hvAc').setAttribute('aria-pressed', String(ay.acik)); $('hvDur').textContent = ay.duraklat ? HT.devam : HT.duraklat;
    if (!cozucu) return;
    const bil = [cozucu.su.material.uniforms.analiz.value ? HT.hiz_aciklama : '', cozucu.say.kacak.length ? HT.numara_aciklama : ''].filter(Boolean).join(' '); $('hvBil').hidden = !bil; $('hvBil').textContent = bil;
    const s = cozucu.say, y = Math.max(s.yagan, 1e-6), yz = v => `%${f1(100 * v / y)}`, ic = s.ic > 0, H = HT.hesap;
    const bas = ic ? `${H.iceri}: ${L(s.ic)}` : H.iceri_yok, alt = `${f1(s.simT)} saniyede ${f1(s.yagan)} L yağdı. ${H.yere}: ${L(s.yer)} (${yz(s.yer)}).`;
    $('hvSon').classList.toggle('ic', ic); $('hvSon').children[0].textContent = bas; $('hvSon').children[1].textContent = (ic ? [...new Set(s.icYer.map(k => k.ad))].join(', ') + '. ' : '') + alt;
    $('badgeNo').textContent = `${HT.sekme} · ${f1(s.simT)} sn · ${ay.yagmur} ${YA.siddet.birim}`; $('badgeTitle').textContent = bas;
    const P = [['#5c9ded', s.duran, H.duran], ['#1565c0', s.inis, H.inis], ['#7e57c2', s.kubbe, H.kubbe], ['#ffb300', s.yer, H.yere], ['#6a1b9a', s.ic, H.iceri]];
    $('hvCub').innerHTML = P.map(p => `<i style="width:${100 * p[1] / y}%;background:${p[0]}"></i>`).join('');
    $('hvLj').innerHTML = P.map(p => `<i style="background:${p[0]}"></i><span>${p[2]}</span><b>${L(p[1])}</b>`).join('');
    $('hvT').innerHTML = cozucu.inisler.map((p, i) => `<tr><td>${H.inis_no} ${i + 1}</td><td>${f1(p.debi)} L/dk</td></tr>`).join('')
      + `<tr><td>${H.fark}</td><td>%${f1(100 * cozucu.fark())}</td></tr><tr><td>${H.akicilik}</td><td>${s.kareSn ? Math.round(s.kareSn) + ' kare/sn' : H.olculuyor}${s.kareSn && s.oran < 0.9 ? ` · ${H.hiz} × ${f1(s.oran)}` : ''}</td></tr>`;
  }
  const bagla = (id, ad) => { $(id).value = ay[ad]; $(id).addEventListener('input', e => { ay[ad] = +e.target.value; if (cozucu && ad !== 'yagmur') cozucu.say.ruzgarDegisti = true; yaz(); }); };
  bagla('hvYag', 'yagmur'); bagla('hvRuz', 'ruzgar'); bagla('hvYon', 'yon');
  $('hvAc').addEventListener('click', () => { ay.acik = !ay.acik; yaz(); });
  $('hvDur').addEventListener('click', () => { ay.duraklat = !ay.duraklat; yaz(); });
  $('hvKur').addEventListener('click', () => { if (cozucu) { cozucu.kurut(); ay.duraklat = false; ay.acik = true; yaz(); } });
  $('hvAn').addEventListener('click', e => { if (!cozucu) return; const v = cozucu.su.material.uniforms.analiz; v.value = v.value ? 0 : 1; e.currentTarget.setAttribute('aria-pressed', String(!!v.value)); yaz(); });
  $('hvDel').addEventListener('click', e => { if (!cozucu) return; const v = !cozucu.say.delik; cozucu.delik(v); cozucu.kurut(); e.currentTarget.setAttribute('aria-pressed', String(v)); e.currentTarget.textContent = v ? HT.delik_kapat : HT.delik_ac; yaz(); });
  const bak = (i, sn = 1.4) => { let { kamera: p, hedef: h } = HT.bakislar[i]; const o = vp.clientWidth / Math.max(vp.clientHeight, 1);   // dar ekranda kamera uzaklaşır
    if (o < 1.2) { const k = Math.min(2, 1.2 / o); h = [h[0], h[1] + (i ? 0 : 1.2 * (k - 1)), h[2]]; p = p.map((v, q) => h[q] + (v - HT.bakislar[i].hedef[q]) * k); }
    tween = { t0: now(), dur: sn, from: camera.position.clone(), to: new THREE.Vector3(...p), fromT: controls.target.clone(), toT: new THREE.Vector3(...h) }; };
  $('hvBak').innerHTML = HT.bakislar.map((b, i) => `<button class="rkstd" type="button" data-i="${i}">${b.ad}</button>`).join('');
  $('hvBak').addEventListener('click', e => { const b = e.target.closest('button'); if (b) bak(+b.dataset.i); });

  /* ---------- Sekmenin açılıp kapanması ---------- */
  const app = document.querySelector('.app'), onceki = { min: controls.minDistance, piksel: renderer.getPixelRatio() };
  let kareId = 0;
  const dongu = () => { cancelAnimationFrame(kareId); if (!acik) return; if (cur !== 0 || cutaway) { $('tabAdim').click(); return; } cozucu.kare(); kareId = requestAnimationFrame(dongu); };   // adım değişirse (ok tuşu) sekme kapanır
  const ac = () => {
    if (acik) return;
    $('tabRenk').click(); $('renkPane').style.display = 'none'; $('tabRenk').setAttribute('aria-selected', 'false'); pane.style.display = ''; tb.setAttribute('aria-selected', 'true'); clearSel();
    if (!cozucu) cozucu = kur();
    if (!cozucu) { pane.classList.add('hvyok'); $('hvSon').classList.add('yok'); $('hvSon').children[0].textContent = HT.desteklenmiyor; $('hvSon').children[1].textContent = HT.desteklenmiyor_alt; return; }
    acik = true; app.classList.add('hava'); controls.autoRotate = false; controls.minDistance = 0.6; if (DAR) { renderer.setPixelRatio(Math.min(onceki.piksel, 1.5)); resize(); }
    cozucu.uyumBastan(); cozucu.hava(); bak(0); yaz(); dongu();
  };
  const kapa = () => {
    pane.style.display = 'none'; tb.setAttribute('aria-selected', 'false'); if (!acik) return; acik = false;
    app.classList.remove('hava'); controls.minDistance = onceki.min; renderer.setPixelRatio(onceki.piksel); resize(); cozucu.havaGeri(); renderUI();
  };
  tb.addEventListener('click', ac); ['tabAdim', 'tabRenk', 'tabPen'].forEach(id => $(id) && $(id).addEventListener('click', kapa));
  new MutationObserver(() => { if (acik) setTimeout(cozucu.hava, 0); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => { if (acik) setTimeout(cozucu.hava, 0); });
  document.addEventListener('visibilitychange', () => { if (acik && !document.hidden) cozucu.uyumBastan(); });
  renderer.domElement.addEventListener('webglcontextrestored', () => { if (cozucu) setTimeout(() => { cozucu.kurut(); yaz(); }, 0); });   // ekran kartı sıfırlanırsa su da hesap da baştan başlar
  pane.addEventListener('keydown', e => e.stopPropagation());   // sürgüde ok tuşu değeri değiştirir; montaj adımına geçmez
  yaz();
  window.__hava = { ac, kapa, bak, ay, yaz, acik: () => acik, cozucu: () => cozucu };
}
