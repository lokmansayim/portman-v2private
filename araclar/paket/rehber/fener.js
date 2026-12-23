/* Fener sekmesi (BK-161, D-271; `kurallar/rehber/fener.json`). `sayfa.py` bu dosyayı yalnız deneme sayfasına koyar (`fener_sayfasi`);
   rehberin kendisi ve sitedeki sayfa bu dosyayı taşımaz. Işığın değdiği yerde öndeki katmanlar daire biçiminde açılır, arkadaki parçalar görünür.
   Yöntem: sekme açılınca görünen parçaların bir kopyası malzeme başına tek ağa toplanır (dünya koordinatında); rehberin kendi parçaları
   gizlenir, yerleri ve malzemeleri değişmez. Kesim, kopyanın gölgelendiricisindedir: merkezi fenerin değdiği nokta (uP) olan kürenin içinde
   kalan öndeki katman çizilmez. Katman başına yarıçap kural dosyasındadır. Işıkta görünen parça, aynı kesim kuralıyla ışın atılarak bulunur;
   adı parçanın kimlik kartından gelir. Sekme kapanınca kopya silinir, sahne eski hâline döner. */
if (D.fener && DR && renderer) {
  const FN = D.fener, IS = FN.isik, V3 = THREE.Vector3;
  const DOKUNMA = matchMedia('(pointer: coarse)').matches, DAR = Math.min(window.innerWidth, window.innerHeight) < 760 || DOKUNMA;
  const ay = { cap: IS.ilk, gece: true, asili: false };
  let acik = false, M = null;                                 // M: sekme açıkken kopya ve kayıtları

  /* ---------- Düğme, pano, sahne üstü yazılar ---------- */
  const st = document.createElement('style');
  st.textContent = `.tabs.alti{display:grid;grid-template-columns:repeat(6,1fr);border-radius:18px}.tabs.alti button{grid-column:span 2}.tabs.alti button:nth-child(n+4){grid-column:span 3}
#fenPane label{display:flex;justify-content:space-between;gap:8px;margin-top:4px;font-size:14px}
#fenPane label b,.fnt td:last-child{font-family:var(--f-mono);font-size:13px;font-weight:500;white-space:nowrap}
#fenPane input[type=range]{width:100%;margin:2px 0 8px;height:26px;accent-color:var(--accent)}
#fenPane ol{margin:0 0 12px;padding-left:20px;font-size:14px}
.fnd{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 12px}.fnd .rkstd{margin:0}
.fnls{list-style:none;margin:6px 0 12px;padding:0;min-height:120px}
.fnls li{border-top:1px dashed var(--line)}
.fnls button{display:grid;grid-template-columns:12px 1fr auto;gap:2px 9px;align-items:baseline;width:100%;text-align:left;border:0;background:none;color:var(--ink);font:inherit;font-size:14px;line-height:1.3;padding:7px 0;cursor:pointer}
.fnls i{width:12px;height:12px;border-radius:3px;border:1px solid var(--line);align-self:start;margin-top:3px}
.fnls span{overflow-wrap:anywhere}.fnls small{grid-column:2/4;color:var(--muted);font-size:12.5px}.fnls b{font-family:var(--f-mono);font-size:12px;font-weight:500;color:var(--muted);white-space:nowrap}
.fnls .bos{color:var(--muted);font-size:14px;padding:8px 0}
.fnt{width:100%;border-collapse:collapse;font-size:13px}.fnt td{padding:4px 0;border-top:1px dashed var(--line)}.fnt td:last-child{text-align:right}
.app.fener .dock,.app.fener .tools{display:none}
.fnust{position:absolute;inset:0;pointer-events:none;overflow:hidden}
.fnust svg{position:absolute;inset:0;width:100%;height:100%}
.fnust line{stroke:#ffd48a;stroke-width:1.2;opacity:.9}.fnust circle{fill:#ffd48a;stroke:#1a1206;stroke-width:1}
.fnet{position:absolute;left:0;top:0;pointer-events:none;cursor:pointer;border:0;border-radius:7px;padding:4px 9px;background:rgba(12,16,24,.82);color:#fff3dc;font-family:var(--f-body);font-size:13px;line-height:1.25;text-align:left;max-width:210px;box-shadow:0 1px 0 rgba(255,212,138,.35) inset;will-change:transform}
.fnbar{position:absolute;left:50%;bottom:12px;transform:translateX(-50%);display:flex;gap:4px;border-radius:999px;padding:5px;box-shadow:0 6px 18px rgba(10,20,30,.25)}
.fnbar .ctl{font-size:15px;white-space:nowrap}.fnbar .ctl[aria-pressed="true"]{background:var(--accent);color:var(--on-accent)}
.app.fener #viewport canvas{cursor:none}.app.fener.asili #viewport canvas{cursor:grab}
.app.fener.asili .fnet{pointer-events:auto}
.app.fener .info{bottom:76px}
@media (max-width:760px){.fnet{font-size:11.5px;padding:3px 7px;max-width:132px}.fnbar .ctl{font-size:14px;padding:6px 11px}}`;
  document.head.appendChild(st);
  const tabs = document.querySelector('.tabs'), tb = document.createElement('button');
  tb.type = 'button'; tb.setAttribute('role', 'tab'); tb.id = 'tabFen'; tb.setAttribute('aria-selected', 'false'); tb.textContent = FN.sekme;
  tabs.appendChild(tb); tabs.classList.toggle('alti', tabs.children.length === 5);
  const pane = document.createElement('section'); pane.className = 'card'; pane.id = 'fenPane'; pane.style.display = 'none';
  pane.innerHTML = `<div class="eyebrow">${FN.baslik}</div><h2>${FN.sekme}</h2><p class="note" style="margin-bottom:8px">${FN.aciklama}</p>
<ol>${(DOKUNMA ? FN.kullan_dokunma : FN.kullan_fare).map(s => `<li>${s}</li>`).join('')}</ol>
<div class="eyebrow">${FN.bakis_baslik}</div><div class="fnd" id="fnBak">${FN.bakislar.map((b, i) => `<button class="rkstd" type="button" data-i="${i}">${b.ad}</button>`).join('')}</div>
<label for="fnCap"><span>${IS.ad}</span><b id="fnCapY"></b></label><input id="fnCap" type="range" min="${IS.en_az}" max="${IS.en_cok}" step="${IS.adim}">
<h3 id="fnLB">${FN.liste_baslik}</h3><ul class="fnls" id="fnL"></ul>
<table class="fnt"><tbody><tr><td>${FN.akicilik}</td><td id="fnAk"></td></tr></tbody></table>
<p class="dikkat"><b>DİKKAT:</b> ${FN.dikkat}</p>`;
  $(['havPane', 'penPane', 'renkPane'].find(id => $(id))).after(pane);
  const sahneEl = document.querySelector('.stage'), ust = document.createElement('div'), bar = document.createElement('div');
  ust.className = 'fnust'; ust.hidden = true; ust.innerHTML = '<svg aria-hidden="true"></svg>'; sahneEl.insertBefore(ust, $('info'));
  bar.className = 'fnbar glass'; bar.hidden = true; bar.style.display = 'none';
  bar.innerHTML = `<button class="ctl" id="fnAs" type="button" aria-pressed="false"></button><button class="ctl" id="fnGun" type="button" aria-pressed="false">${FN.gunduz}</button><button class="ctl" id="fnCat" type="button" aria-pressed="false"></button>`;
  sahneEl.insertBefore(bar, $('gal'));

  /* ---------- Gölgelendirici: kesim, kesit yüzeyi, fenerin ışığı ----------
     kA: (katmanın yarıçap payı, tip, doku, parça no + 1). Tip 0: kapalı cisim, bütünüyle kesilir · 1: pano levhası, yalnız kameraya bakan
     levha kesilir (kN: levhanın dışa bakan yönü) · 2: içi tek parça çizilmiş pano (kubbe), yalnız ön yüzü kesilir · 3: panonun içi (EPS).
     Levha ile EPS'in değdiği yüzler aynı düzlemdedir. Öndeki katmanın kapattığı yerde arkadakinin o yüzü çizilmez; yoksa iki yüz çakışır. */
  const U = { uP: { value: new V3(0, -50, 0) }, uN: { value: new V3(0, 0, 1) }, uL: { value: new V3() }, uB: { value: new V3() }, uR: { value: 0.001 }, uG: { value: 0 }, uGB: { value: 0 },
    uE: { value: new THREE.Vector2(0.015, 0.04) }, uKimlik: { value: 0 }, uRk: { value: 0 }, uPE: { value: (FN.katmanlar.find(k => k.anahtar.includes('eps')) || { pay: 1 }).pay } };
  const VS0 = 'attribute vec4 kA; attribute vec3 kN; varying vec3 fW, fKN, fNW; varying vec4 fA;\n';
  const VS1 = '\nfW = (modelMatrix * vec4(position, 1.)).xyz; fA = kA; fKN = kN; fNW = mat3(modelMatrix) * normal;';
  const FS0 = `varying vec3 fW, fKN, fNW; varying vec4 fA; uniform vec3 uP, uN, uL, uB; uniform vec2 uE; uniform float uR, uG, uGB, uKimlik, uRk, uPE;
float fnH(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
float fnD(vec3 p, float t, float w){   // doku: 1 EPS taneleri, 2 OSB yongaları, 3 cam yünü lifleri, 4 betopan; w: pikselin genişliği (m)
  if (t < 0.5) return 1.; if (t < 1.5) { float y = clamp(2.4 - 4. * w / 0.0065, 0., 1.); if (y <= 0.) return 0.95; vec3 q = p / 0.0065, c = floor(q - 0.5); float a = 9., b = 9., h = 0.;
    for (int i = 0; i < 8; i++) { vec3 e = c + vec3(i & 1, (i >> 1) & 1, i >> 2), o = e + 0.5 + 0.44 * (vec3(fnH(e), fnH(e + 17.), fnH(e + 41.)) - 0.5); float d = distance(q, o); if (d < a) { b = a; a = d; h = fnH(e + 71.); } else b = min(b, d); }
    return mix(0.95, 0.91 + 0.10 * h - 0.17 * (1. - smoothstep(0.02, 0.22, b - a)), y); }
  if (t < 2.5) { vec3 a = floor(vec3(p.x / 0.016, p.y / 0.03, p.z / 0.075)), b = floor(vec3((p.x + p.z) / 0.06, p.y / 0.03, (p.x - p.z) / 0.014)); return mix(1., 0.80 + 0.24 * fnH(a) + 0.16 * fnH(b + 3.), clamp(2.2 - 3. * w / 0.014, 0., 1.)); }
  if (t < 3.5) { vec3 a = floor(vec3(p.x / 0.05, p.y / 0.004, p.z / 0.05)), b = floor(vec3(p.x / 0.006, p.y / 0.008, p.z / 0.03)); return mix(1., 0.82 + 0.2 * fnH(a) + 0.14 * fnH(b), clamp(2.2 - 3. * w / 0.008, 0., 1.)); }
  return mix(1., 0.95 + 0.08 * fnH(floor(p / 0.004)), clamp(2.2 - 4. * w / 0.004, 0., 1.)); }
float fnG(vec3 q, vec3 s){   // q noktasından ışığa giden çizgi, öndeki yüzeyde açılan dairenin içinden geçiyor mu (dairenin kenarının gölgesi)
  float d = dot(uP - q, uN); if (d < uE.x) return 1.; vec3 v = s - q; float k = dot(v, uN); if (k < 1e-3) return 0.;
  float r = distance(q + v * (d / k), uP); return mix(1., 1. - smoothstep(uR * 0.96, uR * 0.96 + 0.012 + d * 0.16, r), smoothstep(uE.x, uE.y, d)); }
void main() {`;
  const FS1 = `
  vec3 fQ = fW; float fPx = length(fwidth(fW)) * 0.6, fKen = 0., fKes = 0., fAcik = 0., fHam = 0.;
#ifdef FNKES
  { float fr = uR * fA.x, fd = distance(fW, uP), tip = fA.y; vec3 fc = cameraPosition;
    bool on = tip < 0.5 || tip > 2.5 || (tip < 1.5 ? dot(fc - fW, fKN) > 0. : gl_FrontFacing);
    if (fd < fr && on) discard; if (gl_FrontFacing && (tip > 2.5 ? fd > uR && abs(dot(fNW, fKN)) > 0.9 : tip > 0.5 && tip < 1.5 && !on && fd > uR * uPE && dot(fNW, fKN) < -0.9)) discard; if (tip > 0.5 && tip < 1.5) { if (on) fAcik = 1.; else fHam = 1.; }   // fAcik: evin dışında kalan yüz, delik gölgesi düşmez · fHam: levhanın boyasız arka yüzü
    if (!gl_FrontFacing && (tip < 1.5 || tip > 2.5)) {   // delikten görünen arka yüz: ışının küreden çıktığı yer kesit yüzeyidir
      vec3 dr = fW - fc; float u = length(dr); dr /= u; vec3 oc = fc - uP; float b = dot(oc, dr), c = dot(oc, oc) - fr * fr, h = b * b - c;
      if (h > 0.) { float t = -b + sqrt(h); if (t > 0. && t < u) { fQ = fc + dr * t; fKes = 1.; } } }
    if (on && fKes < 0.5) fKen = exp(-max(fd - fr, 0.) / max(0.005, 1.3 * fPx)); if (fKes > 0.5) fKen = 0.55 * exp(-max(dot(uP - fQ, uN), 0.) / 0.010); }
#endif
  if (uKimlik > 0.5) { float id = floor(fA.w + 0.5); gl_FragColor = vec4(mod(id, 256.) / 255., floor(id / 256.) / 255., uRk > 0. ? step(distance(fW, uP), uRk) : (fKes + 2. * floor(fA.z + 0.5)) / 255., 1.); return; }`;
  const FS2 = `
  if (fKes > 0.5) { normal = normalize((viewMatrix * vec4(uP - fQ, 0.)).xyz); }`;
  const FS3 = `
  diffuseColor.rgb *= fnD(fQ, fKes > 0.5 || fA.z < 3.5 ? fA.z : 0., fPx); if (fKes > 0.5) { diffuseColor.rgb *= 0.92; if (fA.y > 0.5 && fA.y < 1.5) fHam = 1.; } diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.40, 0.41, 0.40) * fnD(fQ, 4., fPx), fHam);`;
  const FS4 = `
  { vec3 fn = inverseTransformDirection(normal, viewMatrix), v = uL - fQ; float d2 = dot(v, v), d = sqrt(d2); v /= d;
    vec3 E = vec3(1.0, 0.72, 0.40) * uG * max(dot(fn, v), 0.) / (d2 + 0.07) * smoothstep(5., 1.5, d) * max(fAcik * (1. - fKes), fnG(fQ, uL));
    vec3 a = uP - uB; float l0 = length(a); a /= l0; float h = dot(fQ - uB, a), r = length(fQ - uB - a * h) * l0 / max(h, 0.05), m = 1. - smoothstep(uR * 0.86, uR * 1.32, r);
    if (m > 0. && uGB > 0.) { vec3 b = normalize(uB - fQ), hb = normalize(b + normalize(cameraPosition - fQ)); float g = m * uGB * max(fAcik * (1. - fKes), fnG(fQ, uB)) * smoothstep(9., 4., h);
      E += vec3(1.0, 0.93, 0.80) * g * max(dot(fn, b), 0.); reflectedLight.directSpecular += vec3(1.0, 0.9, 0.75) * g * pow(max(dot(fn, hb), 0.), 48.) * 0.16 * (1. - roughnessFactor); }
    reflectedLight.directDiffuse += E * RECIPROCAL_PI * material.diffuseColor; }
  totalEmissiveRadiance += vec3(1.0, 0.55, 0.14) * fKen * uGB * 0.28;`;
  const enj = s => {
    Object.assign(s.uniforms, U);
    s.vertexShader = VS0 + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>' + VS1);
    s.fragmentShader = s.fragmentShader.replace('void main() {', FS0).replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>' + FS1)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>' + FS2).replace('#include <color_fragment>', '#include <color_fragment>' + FS3)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>' + FS4);
  };
  const isle = (m, kes) => { m.defines = { ...m.defines, ...(kes ? { FNKES: '' } : {}) }; if (kes) { if (m.side === THREE.FrontSide) m.shadowSide = THREE.BackSide; m.side = THREE.DoubleSide; } m.onBeforeCompile = enj; m.customProgramCacheKey = () => 'fener'; return m; };

  /* ---------- Kopya: malzeme başına tek ağ + parça başına kayıt (ışın bu kayıtları okur) ---------- */
  const KAT_L = FN.katmanlar.map(k => ({ ...k, re: k.parca ? new RegExp(k.parca) : null }));
  const kisa = ad => ad.replace(/\s*\(.*$/, '').replace(/ · (kesim parçası|son levhadan.*)$/, '');
  const mm = v => (Math.round(v * 10000) / 10).toLocaleString('tr-TR') + ' mm';
  function kur() {
    scene.updateMatrixWorld(true);
    const gr = new Map(), kayit = [], a = new V3(), b = new V3(), c = new V3(), n = new V3(), nm = new THREE.Matrix3();
    parts.forEach((q, pi) => {
      const info = q.obj.userData.info, bizim = [], disDuvar = /^dış/.test((info.satir.find(s => s && s[0] === 'Duvar') || [])[1] || '');
      const gez = o => { if (!o.visible) return; if (o.isMesh) bizim.push(o); o.children.forEach(gez); }; gez(q.obj);
      const kayitlar = bizim.map(o => {
        const m = o.material, k = KAT_L.find(x => x.anahtar.includes(m.name) && (!x.re || x.re.test(info.ad))), kp = m.clippingPlanes && m.clippingPlanes.length ? m.clippingPlanes : null;
        const cati = ROOF_STEPS.includes(q.step), key = [m.name, m.userData.boya ? 'b' : '', cati ? 'c' : '', k ? 'k' : '', kp ? m.uuid : m.side].join('|');
        if (!gr.has(key)) gr.set(key, { m, k: !!k, cati, kp, v: 0, i: 0, ler: [] });
        const G = gr.get(key), geo = o.geometry, po = geo.attributes.position, ix = geo.index, nv = po.count, ni = ix ? ix.count : nv, P = new Float32Array(nv * 3), Nr = new Float32Array(nv * 3), no = geo.attributes.normal;
        nm.getNormalMatrix(o.matrixWorld); const kutu = new THREE.Box3();
        for (let i = 0; i < nv; i++) { a.fromBufferAttribute(po, i).applyMatrix4(o.matrixWorld); a.toArray(P, 3 * i); kutu.expandByPoint(a); n.fromBufferAttribute(no, i).applyMatrix3(nm).normalize().toArray(Nr, 3 * i); }
        // en geniş yüzünün yönü ve o yöndeki kalınlığı (levha ve panonun içi)
        let en = 0; const N = new V3(); const id = i => ix ? ix.getX(i) : i;
        for (let i = 0; i < ni; i += 3) { a.fromArray(P, 3 * id(i)); b.fromArray(P, 3 * id(i + 1)).sub(a); c.fromArray(P, 3 * id(i + 2)).sub(a); b.cross(c); const l = b.length(); if (l > en * 1.0001) { en = l; N.copy(b).divideScalar(l); } }
        const boyut = N => { let e0 = Infinity, e1 = -Infinity; for (let i = 0; i < nv; i++) { const s = P[3 * i] * N.x + P[3 * i + 1] * N.y + P[3 * i + 2] * N.z; e0 = Math.min(e0, s); e1 = Math.max(e1, s); } return e1 - e0; };
        const kr = kutu.getBoundingSphere(new THREE.Sphere()), r = { p: pi, G, k, N, boyut, kal: boyut(N), P, Nr, ix: Uint32Array.from({ length: ni }, (_, i) => id(i)), x: kr.center.x, y: kr.center.y, z: kr.center.z, rr: kr.radius + 1e-4,
          pay: k ? k.pay : 0, tip: 0, cift: !!k || m.side === THREE.DoubleSide, kp, kes: !!m.clipIntersection, ad: '', renk: m, seffaf: m.transparent };
        kayit.push(r); return r;
      });
      // pano levhası: dışa bakan yön, panonun içinden (EPS) levhaya doğrudur. İçi tek parça çizilmiş panoda (kubbe) EPS yoktur: tip 2.
      const eps = kayitlar.filter(r => r.renk.name === 'eps'), o = eps.reduce((s, r) => s.add(new V3(r.x, r.y, r.z)), new V3()).divideScalar(eps.length || 1);
      kayitlar.forEach(r => { const k = r.k; if (k && k.yuz) { if (!eps.length) r.tip = 2; else { r.tip = 1; if ((r.x - o.x) * r.N.x + (r.y - o.y) * r.N.y + (r.z - o.z) * r.N.z < 0) r.N.negate(); } }
        if (r.renk.name === 'eps') { const lv = kayitlar.find(x => x.k && x.k.yuz); if (lv) { r.tip = 3; r.N.copy(lv.N); r.kal = r.boyut(lv.N); } }
        const yuz = k && k.yuz && r.tip === 1 && disDuvar ? (r.renk.userData.boya ? FN.dis : FN.ic) + ' ' : '';   // rehber dış yüzü boyanan malzemeyle çizer (`boyali`: önü oda olmayan yüz)
        const t = k && k.ad ? yuz + k.ad + (k.olcu && r.tip !== 2 ? ' · ' + mm(r.kal) : '') : kisa(info.ad); r.ad = t[0].toLocaleUpperCase('tr') + t.slice(1); });
    });
    kayit.forEach(r => { r.G.ler.push(r); r.v0 = r.G.v; r.G.v += r.P.length / 3; r.G.i += r.ix.length; });
    const kok = new THREE.Group(); kok.name = 'Fener'; scene.add(kok);
    const gruplar = [...gr.values()].map(G => {
      const P = new Float32Array(G.v * 3), Nr = new Float32Array(G.v * 3), A = new Float32Array(G.v * 4), KN = new Float32Array(G.v * 3), I = new Uint32Array(G.i); let q = 0;
      G.ler.forEach(r => { P.set(r.P, 3 * r.v0); Nr.set(r.Nr, 3 * r.v0); for (let i = r.v0; i < r.v0 + r.P.length / 3; i++) { A.set([r.pay, r.tip, r.k ? r.k.doku || 0 : 0, r.p + 1], 4 * i); if (r.tip === 1 || r.tip === 3) r.N.toArray(KN, 3 * i); } for (let i = 0; i < r.ix.length; i++) I[q++] = r.ix[i] + r.v0; r.Nr = null; r.boyut = null; });
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(Nr, 3)); g.setAttribute('kA', new THREE.BufferAttribute(A, 4)); g.setAttribute('kN', new THREE.BufferAttribute(KN, 3)); g.setIndex(new THREE.BufferAttribute(I, 1));
      const m = G.m.clone(); m.emissiveIntensity = 0; if (G.kp) { m.clippingPlanes = G.kp; m.clipIntersection = G.m.clipIntersection; }
      G.o = new THREE.Mesh(g, isle(m, G.k)); G.o.castShadow = G.m.name !== 'glass'; G.o.receiveShadow = true; G.o.frustumCulled = false; G.o.matrixAutoUpdate = false; kok.add(G.o); return G; });
    return { kok, gruplar, kayit };
  }

  /* ---------- Işın: kopyanın üçgenleri, gölgelendiricideki kesim kuralıyla aynı ---------- */
  const vur = { r: null, t: 0, x: 0, y: 0, z: 0, nx: 0, ny: 0, nz: 0, isikta: false };   // isikta: ev kapalıyken bu ışının değdiği yüzey ışığın içinde mi
  function isin(ox, oy, oz, dx, dy, dz, kesim, aday) {        // kesim: açılan katmanlar yok sayılır; false: ev kapalıymış gibi
    let en = Infinity, kt = Infinity; vur.r = null; vur.isikta = false;   // kt: ışının geçtiği en öndeki açık katman
    const px = U.uP.value.x, py = U.uP.value.y, pz = U.uP.value.z, R = U.uR.value, K = camera.position;
    for (const r of aday) {
      if (!r.G.o.visible) continue;
      const lx = r.x - ox, ly = r.y - oy, lz = r.z - oz, tc = lx * dx + ly * dy + lz * dz;
      if (tc + r.rr < 0 || tc - r.rr > en || lx * lx + ly * ly + lz * lz - tc * tc > r.rr * r.rr) continue;
      const P = r.P, ix = r.ix, kr = R * r.pay, ort = kesim && (r.tip === 3 ? R : r.tip === 1 ? R * U.uPE.value : 0), yuzu = r.tip !== 1 || (K.x - r.x) * r.N.x + (K.y - r.y) * r.N.y + (K.z - r.z) * r.N.z > 0;
      for (let i = 0; i < ix.length; i += 3) {
        const A = 3 * ix[i], B = 3 * ix[i + 1], C = 3 * ix[i + 2], ax = P[A], ay_ = P[A + 1], az = P[A + 2], ex = P[B] - ax, ey = P[B + 1] - ay_, ez = P[B + 2] - az, fx = P[C] - ax, fy = P[C + 1] - ay_, fz = P[C + 2] - az;
        const hx = dy * fz - dz * fy, hy = dz * fx - dx * fz, hz = dx * fy - dy * fx, det = ex * hx + ey * hy + ez * hz;
        if (det < 0 ? !(r.cift && (kesim || !r.k)) : det === 0) continue;   // arka yüz yalnız çift yüzlü malzemede çizilir; ev kapalıyken ön yüz aranır
        if (Math.abs(det) < 1e-14) continue;
        const f = 1 / det, sx = ox - ax, sy = oy - ay_, sz = oz - az, u = f * (sx * hx + sy * hy + sz * hz); if (u < 0 || u > 1) continue;
        const qx = sy * ez - sz * ey, qy = sz * ex - sx * ez, qz = sx * ey - sy * ex, v = f * (dx * qx + dy * qy + dz * qz); if (v < 0 || u + v > 1) continue;
        const t = f * (fx * qx + fy * qy + fz * qz); if (t < 1e-4 || t >= en) continue;
        const x = ox + dx * t, y = oy + dy * t, z = oz + dz * t;
        if (r.kp) { let ic = 0; for (const pl of r.kp) if (pl.normal.x * x + pl.normal.y * y + pl.normal.z * z + pl.constant >= 0) ic++; if (r.kes ? !ic : ic < r.kp.length) continue; }
        if (ort && det > 0 && (r.tip === 3 || !yuzu)) {   // öndeki katmanın kapattığı bitişik yüz
          const wx = x - px, wy = y - py, wz = z - pz; if (wx * wx + wy * wy + wz * wz > ort * ort) { const mx = ey * fz - ez * fy, my = ez * fx - ex * fz, mz = ex * fy - ey * fx, d = (mx * r.N.x + my * r.N.y + mz * r.N.z) / Math.hypot(mx, my, mz); if (r.tip === 3 ? Math.abs(d) > 0.9 : d < -0.9) continue; } }
        if (kesim && r.k && yuzu && (r.tip !== 2 || det > 0)) { const wx = x - px, wy = y - py, wz = z - pz; if (wx * wx + wy * wy + wz * wz < kr * kr) { if (det > 0 || r.renk.side === THREE.DoubleSide) kt = Math.min(kt, t); continue; } }
        en = t; vur.r = r; vur.t = t; vur.x = x; vur.y = y; vur.z = z;
        vur.nx = ey * fz - ez * fy; vur.ny = ez * fx - ex * fz; vur.nz = ex * fy - ey * fx;
      }
    }
    vur.isikta = kt < en || !!vur.r && (vur.x - px) ** 2 + (vur.y - py) ** 2 + (vur.z - pz) ** 2 < R * R;
    if (vur.r) { const l = Math.hypot(vur.nx, vur.ny, vur.nz) * (vur.nx * dx + vur.ny * dy + vur.nz * dz > 0 ? -1 : 1); vur.nx /= l; vur.ny /= l; vur.nz /= l; }
    return vur.r ? vur : null;
  }

  /* ---------- Fenerin yeri ---------- */
  const hedef = { p: new V3(0, 1, 0), n: new V3(0, 0, 1), var: false }, P = U.uP.value, Nn = U.uN.value, Pb = new V3(), dK = new V3(), v1 = new V3(), v2 = new V3(), v3 = new V3();
  let nisan = null, Rh = 0;                                  // nisan: {x, y} ekran (−1…1) ya da {v} evdeki nokta
  function nisanAl() {
    if (!nisan) return;
    if (nisan.v) dK.copy(nisan.v).sub(camera.position).normalize(); else dK.set(nisan.x, nisan.y, 0.5).unproject(camera).sub(camera.position).normalize();
    const o = camera.position, h = isin(o.x, o.y, o.z, dK.x, dK.y, dK.z, false, M.kayit), yer = dK.y < -1e-3 ? -(o.y + 0.002) / dK.y : Infinity;
    if (h && h.t < yer) { hedef.p.set(h.x, h.y, h.z); hedef.n.set(h.nx, h.ny, h.nz); hedef.var = true; return; }
    if (yer < Infinity) { v1.copy(o).addScaledVector(dK, yer); if (Math.hypot(v1.x, v1.z) < 11) { hedef.p.copy(v1); hedef.n.set(0, 1, 0); hedef.var = true; return; } }
    camera.getWorldDirection(v2); const k = v1.copy(P).sub(o).dot(v2) / Math.max(dK.dot(v2), 0.1);   // evin dışı: fener evin yanında havada gezer
    hedef.p.copy(o).addScaledVector(dK, k); hedef.n.copy(v2).negate(); hedef.var = true;
  }

  /* Fenerin kendisi: küçük bir gemici feneri; ışık dairesinin üst kenarında durur, arkada kalıyorsa kameraya doğru gelir */
  function fenerKur(kok) {
    const g = new THREE.Group(), T = c => new THREE.MeshBasicMaterial({ color: c, fog: false }), koy = T(0x3a2a18), pir = T(0xb9823a), acikP = T(0xe0ab5c), cam = T(0xffe2a0), alev = T(0xfff6df);
    const ekle = (geo, m, y) => { const o = new THREE.Mesh(geo, m); o.position.y = y; g.add(o); return o; };
    ekle(new THREE.CylinderGeometry(0.046, 0.052, 0.022, 20), koy, -0.075); ekle(new THREE.CylinderGeometry(0.040, 0.046, 0.022, 20), pir, -0.053);
    ekle(new THREE.CylinderGeometry(0.032, 0.036, 0.075, 20), cam, -0.005); ekle(new THREE.SphereGeometry(0.017, 12, 10), alev, -0.008).scale.y = 1.7;
    ekle(new THREE.CylinderGeometry(0.022, 0.043, 0.030, 20), pir, 0.047); ekle(new THREE.CylinderGeometry(0.014, 0.020, 0.018, 16), koy, 0.071);
    ekle(new THREE.TorusGeometry(0.050, 0.0032, 6, 28, Math.PI), acikP, 0.040);
    [0, 1, 2, 3].forEach(i => { const t = Math.PI / 4 + i * Math.PI / 2, o = ekle(new THREE.CylinderGeometry(0.0024, 0.0024, 0.094, 5), koy, -0.003); o.position.x = Math.cos(t) * 0.041; o.position.z = Math.sin(t) * 0.041; });
    const cv = document.createElement('canvas'); cv.width = cv.height = 128; const c = cv.getContext('2d'), gd = c.createRadialGradient(64, 64, 0, 64, 64, 64);
    [[0, 1], [0.08, 0.72], [0.2, 0.34], [0.45, 0.10], [1, 0]].forEach(([k, a]) => gd.addColorStop(k, `rgba(255,190,95,${a})`)); c.fillStyle = gd; c.fillRect(0, 0, 128, 128);
    const hale = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv), blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, fog: false, transparent: true })); hale.scale.setScalar(0.85); hale.renderOrder = 950; g.add(hale);
    g.scale.setScalar(1.35); kok.add(g); return { g, hale, sal: 0, hiz: 0, bx: 0 };
  }
  function yildizlar(kok) {
    const n = 420, p = new Float32Array(n * 3); let s = 7; const r = () => (s = (s * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < n; i++) { const a = r() * 6.2832, y = 0.06 + 0.9 * r() * r(), k = Math.sqrt(1 - y * y); p.set([Math.cos(a) * k * 90, y * 90, Math.sin(a) * k * 90], 3 * i); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3));
    const o = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xcfdcff, size: 1.6 * renderer.getPixelRatio(), sizeAttenuation: false, fog: false, transparent: true, opacity: 0.75 })); o.frustumCulled = false; kok.add(o); return o;
  }

  /* ---------- Hava: gece ve gündüz. Sekme kapanınca ışık, sis ve zemin eski hâline döner ---------- */
  const isiklar = scene.children.filter(o => o.isLight).map(o => [o, o.intensity, o.color.clone(), o.groundColor && o.groundColor.clone()]);
  const kagit = scene.children.find(o => o.name === 'Ön onay sayfası') || null, once = { near: scene.fog.near, far: scene.fog.far, min: controls.minDistance, piksel: renderer.getPixelRatio(), dok: { ...controls.touches }, sol: controls.mouseButtons.LEFT, cati: false };
  const GECE = new THREE.Color(0x0b1220);
  function hava() {
    const g = ay.gece; applyTheme();
    if (g) { scene.background = GECE; scene.fog.color.copy(GECE); }
    isiklar.forEach(([o, i, c, gc]) => { o.color.copy(g ? new THREE.Color(o.isDirectionalLight ? 0xa9c1ff : 0x9db6e6) : c); if (gc) o.groundColor.copy(g ? new THREE.Color(0x141a26) : gc); o.intensity = g ? (o.isDirectionalLight ? 0.75 : 0.62) : i; });
    if (kagit) kagit.material.color.set(g ? 0x8f949c : 0xffffff); M.zemin.color.set(g ? 0x47524f : '#' + groundMat.color.getHexString()); M.yildiz.visible = g; U.uGB.value = g ? 2.5 : 1.2; M.isik = g ? 0.56 : 0.3;
    $('fnGun').textContent = g ? FN.gunduz : FN.gece; sun.shadow.needsUpdate = true;
  }

  /* ---------- Işıkta görünenler ----------
     Işığın kapladığı daireye eşit aralıklı ışın atılır (R2 dizisi). Ev kapalıyken ışığın içinde kalan yüzeye giden ışınlar sayılır (`isikta`);
     her birinin ilk değdiği, kesilmemiş parça görünür. `SAY` ışın ışığa girince ya da `COK` ışın atılınca sayım biter. */
  const SAY = 2000, COK = 8000, EN_AZ = FN.liste_payi;
  const gor = { n: 0, top: 0, say: new Map(), aday: [], son: new V3(), kam: new V3(), R: 0, durgun: 0, yaz: 0 }, ex = new V3(), ey = new V3(), bx = new V3(), by = new V3();
  const eksen = () => { ex.set(0, 1, 0).cross(Nn); if (ex.lengthSq() < 1e-4) ex.set(1, 0, 0); ex.normalize(); ey.crossVectors(Nn, ex).normalize(); };
  function adaylar() {   // dairenin gördüğü koninin içindeki parçalar
    const o = camera.position, L = v1.copy(P).sub(o).length(), ux = v1.x / L, uy = v1.y / L, uz = v1.z / L, R = U.uR.value, kon = 1.02 * R / Math.sqrt(Math.max(L * L - R * R, 0.01));
    gor.aday = M.kayit.filter(r => { if (!r.G.o.visible) return false; const lx = r.x - o.x, ly = r.y - o.y, lz = r.z - o.z, t = lx * ux + ly * uy + lz * uz; if (t + r.rr < 0) return false; const k = kon * Math.max(0, t + r.rr) + r.rr * Math.hypot(1, kon); return lx * lx + ly * ly + lz * lz - t * t < k * k; });
  }
  const bittiMi = () => gor.top >= SAY || gor.n >= COK;
  function isinAt(adet, ms) {   // en çok `adet` ışın ve `ms` milisaniye (telefonda kare süresini yemesin)
    const son = performance.now() + ms;
    const o = camera.position, bak = v1.copy(P).sub(o), L = bak.length(), R = U.uR.value, g = R * L / Math.sqrt(Math.max(L * L - R * R, 0.01)); bak.divideScalar(L);
    bx.crossVectors(bak, camera.up); if (bx.lengthSq() < 1e-6) bx.set(1, 0, 0); bx.normalize(); by.crossVectors(bx, bak);
    for (let q = 0; q < adet && !bittiMi(); q++) {
      if (q % 8 === 7 && performance.now() > son) break;
      const i = ++gor.n, rr = g * Math.sqrt((0.5 + i * 0.7548776662466927) % 1), a = 6.283185307179586 * ((0.5 + i * 0.5698402909980532) % 1), c = Math.cos(a) * rr, d = Math.sin(a) * rr;
      const x = P.x + bx.x * c + by.x * d - o.x, y = P.y + bx.y * c + by.y * d - o.y, z = P.z + bx.z * c + by.z * d - o.z, l = Math.hypot(x, y, z), h = isin(o.x, o.y, o.z, x / l, y / l, z / l, true, gor.aday);
      if (!vur.isikta) continue; gor.top++;
      if (!h || h.y < -0.002) continue;
      const key = h.r.p + '|' + h.r.ad; let s = gor.say.get(key); if (!s) gor.say.set(key, s = { p: h.r.p, ad: h.r.ad, r: h.r, n: 0, c: new V3(), pt: [] });
      s.n++; s.c.add(v3.set(h.x, h.y, h.z)); s.pt.push([h.x, h.y, h.z]); if (s.pt.length > 60) s.pt.shift();
    }
  }
  const sifirla = () => { gor.n = 0; gor.top = 0; gor.say.clear(); adaylar(); };
  /* Görünen parçalar: [{p: parça no, ad, pay, katman: [{ad, pay, nokta, renk}]}], payı büyükten küçüğe; payı `liste_payi`'ndan küçük kırıntı yazılmaz */
  function gorunen() {
    const m = new Map(), rk = r => '#' + (r.G.o.material.color).getHexString();
    gor.say.forEach(s => { if (!m.has(s.p)) m.set(s.p, { p: s.p, ad: parts[s.p].obj.userData.info.ad, n: 0, katman: [] }); const q = m.get(s.p); q.n += s.n; v1.copy(s.c).divideScalar(s.n); let en = Infinity, pt = s.pt[0]; s.pt.forEach(k => { const d = (k[0] - v1.x) ** 2 + (k[1] - v1.y) ** 2 + (k[2] - v1.z) ** 2; if (d < en) { en = d; pt = k; } }); q.katman.push({ ad: s.ad, pay: s.n / gor.top, nokta: pt, renk: rk(s.r) }); });
    return [...m.values()].filter(q => q.n >= EN_AZ * gor.top).map(q => ({ ...q, pay: q.n / gor.top, katman: q.katman.sort((a, b) => b.pay - a.pay) })).sort((a, b) => b.pay - a.pay);
  }

  /* ---------- Yazılar: sol pano listesi ve sahnedeki etiketler ---------- */
  let etiket = [], listeMetni = '';
  const svg = ust.querySelector('svg');
  function yaz() {
    $('fnCap').value = ay.cap; $('fnCapY').textContent = `${ay.cap} ${IS.birim}`;
    $('fnAs').textContent = ay.asili ? FN.al : FN.as; $('fnAs').setAttribute('aria-pressed', String(ay.asili)); $('fnCat').textContent = cutaway ? FN.cati_goster : FN.cati_gizle; $('fnCat').setAttribute('aria-pressed', String(cutaway));
    document.querySelector('.app').classList.toggle('asili', acik && ay.asili);
  }
  function listeYaz() {
    const L = gorunen(), ad = new Map();   // aynı adlı parçalar tek satır
    L.forEach(q => { if (!ad.has(q.ad)) ad.set(q.ad, { ad: q.ad, p: q.p, n: 0, kat: new Set(), renk: q.katman[0].renk }); const s = ad.get(q.ad); s.n++; q.katman.forEach(k => { if (k.ad !== kisa(q.ad) && k.ad.toLocaleLowerCase('tr') !== kisa(q.ad).toLocaleLowerCase('tr')) s.kat.add(k.ad); }); });
    const h = ad.size ? [...ad.values()].map(s => `<li><button type="button" data-p="${s.p}"><i style="background:${s.renk}"></i><span>${s.ad}</span><b>${s.n > 1 ? s.n + ' ' + FN.adet : ''}</b>${s.kat.size ? `<small>${[...s.kat].join(' · ')}</small>` : ''}</button></li>`).join('') : `<li class="bos">${FN.liste_bos}</li>`;
    if (h !== listeMetni) { listeMetni = h; $('fnL').innerHTML = h; }
    $('badgeNo').textContent = `${FN.sekme} · ${ay.gece ? FN.gece : FN.gunduz}`; $('badgeTitle').textContent = `${L.length} parça ışıkta`;
    etiketSec(L); M.gorunen = L;
  }
  function etiketSec(L) {   // sahnede en çok 6 (dar ekranda 5) etiket: aynı ad bir kez, payı en büyük olandan
    const m = new Map(); L.forEach(q => q.katman.forEach(k => { const e = m.get(k.ad); if (!e) m.set(k.ad, { ad: k.ad, pay: k.pay, en: k.pay, nokta: k.nokta, p: q.p }); else { e.pay += k.pay; if (k.pay > e.en) { e.en = k.pay; e.nokta = k.nokta; e.p = q.p; } } }));
    const sec = [...m.values()].filter(e => e.pay > 0.012).sort((a, b) => b.pay - a.pay).slice(0, DAR ? 5 : 6);
    etiket = etiket.filter(e => { if (sec.some(s => s.ad === e.ad)) return true; e.el.remove(); e.cz.remove(); e.nk.remove(); return false; });
    sec.forEach(s => { let e = etiket.find(x => x.ad === s.ad);
      if (!e) { const el = document.createElement('button'), ns = 'http://www.w3.org/2000/svg'; el.type = 'button'; el.className = 'fnet'; el.textContent = s.ad; el.tabIndex = -1; ust.appendChild(el);
        e = { ad: s.ad, el, cz: document.createElementNS(ns, 'line'), nk: document.createElementNS(ns, 'circle'), w: new V3(...s.nokta), y: null }; e.nk.setAttribute('r', 3.2); svg.append(e.cz, e.nk); el.addEventListener('click', () => showInfo(parts[e.p].obj)); etiket.push(e); e.bx = el.offsetWidth; e.by = el.offsetHeight; }
      e.p = s.p; e.h = new V3(...s.nokta); });
  }
  function etiketYeri(dt) {
    const W = vp.clientWidth, H = vp.clientHeight, ek = q => { v2.copy(q).project(camera); return [(v2.x + 1) / 2 * W, (1 - v2.y) / 2 * H]; };
    eksen(); const c = ek(P); let rx = 0; for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6, q = ek(v1.copy(P).addScaledVector(ex, Math.cos(a) * U.uR.value).addScaledVector(ey, Math.sin(a) * U.uR.value)); rx = Math.max(rx, Math.abs(q[0] - c[0])); }
    const sag = c[0] < W * 0.52, k = 1 - Math.exp(-dt * 12), L = etiket.slice(); L.forEach(e => { if (e.h) e.w.lerp(e.h, k); e.s = ek(e.w); }); L.sort((a, b) => a.s[1] - b.s[1]);
    const ara = 6, top = L.reduce((s, e) => s + e.by + ara, -ara); let y = Math.min(Math.max(c[1] - top / 2, 62), Math.max(62, H - 74 - top));
    L.forEach(e => { const x = sag ? Math.min(c[0] + rx + (DAR ? 14 : 34), W - e.bx - 8) : Math.max(c[0] - rx - (DAR ? 14 : 34) - e.bx, 8); e.x = e.x === undefined ? x : e.x + (x - e.x) * k; e.y = e.y === null ? y : e.y + (y - e.y) * k; y += e.by + ara;
      e.el.style.transform = `translate(${e.x.toFixed(1)}px,${e.y.toFixed(1)}px)`; e.cz.setAttribute('x1', e.s[0]); e.cz.setAttribute('y1', e.s[1]); e.cz.setAttribute('x2', sag ? e.x : e.x + e.bx); e.cz.setAttribute('y2', e.y + e.by / 2); e.nk.setAttribute('cx', e.s[0]); e.nk.setAttribute('cy', e.s[1]); });
  }

  /* ---------- Kare: fener yürür, ışın atılır, yazılar yenilenir ---------- */
  let sonT = 0, kareN = 0, kareT = 0, kareSn = 0, tur = null, dusuk = 0;
  function yuru(dt, aninda) {
    if (tur) { const t = (now() - tur.t0) / FN.tur.sure_sn, N = FN.tur.noktalar, k = Math.min(0.9999, Math.max(0, t)) * (N.length - 1), i = Math.floor(k), f = k - i, e = f * f * (3 - 2 * f); nisan = { v: tur.v.fromArray(N[i]).lerp(v3.fromArray(N[i + 1]), e) }; if (t >= 1) { tur = null; } }
    nisanAl(); if (tur === null && nisan && nisan.v && !tween) nisan = null;
    Pb.copy(P); const uz = hedef.p.distanceTo(P), kp = aninda ? 1 : 1 - Math.exp(-dt * 13), kn = aninda ? 1 : 1 - Math.exp(-dt * 9);
    P.lerp(hedef.p, kp); Nn.lerp(hedef.n, kn); if (Nn.lengthSq() < 1e-4) Nn.copy(hedef.n); Nn.normalize();
    Rh += ((hedef.var ? ay.cap / 200 : 0.001) * (1 - 0.55 * Math.min(1, uz / 0.7)) - Rh) * (aninda ? 1 : 1 - Math.exp(-dt * 7)); if (aninda) Rh = ay.cap / 200; U.uR.value = Math.max(0.001, Rh);
    U.uE.value.set(Math.abs(Nn.y) > 0.5 ? 0.045 : 0.016, Math.abs(Nn.y) > 0.5 ? 0.085 : 0.045);
    // fener dairenin üst kenarında; öne bir şey giriyorsa (saçak, dere) kameraya doğru çekilir
    v1.set(0, 1, 0).addScaledVector(Nn, -Nn.y); if (v1.lengthSq() < 0.02) v1.set(0, 0, -1).addScaledVector(Nn, Nn.z); v1.normalize();
    const L = v2.copy(P).addScaledVector(v1, Rh + 0.11).addScaledVector(Nn, 0.16 + 0.1 * Rh), o = camera.position; dK.copy(L).sub(o); let l = dK.length(); dK.divideScalar(l);
    const h = isin(o.x, o.y, o.z, dK.x, dK.y, dK.z, false, M.kayit); if (h && h.t < l + 0.12) L.copy(o).addScaledVector(dK, h.t - 0.14);
    const F = M.fener; if (aninda || !F.kur) { F.g.position.copy(L); F.kur = true; } else F.g.position.lerp(L, 1 - Math.exp(-dt * 16));
    camera.getWorldDirection(v3); v3.cross(camera.up).normalize(); const hx = v1.copy(P).sub(Pb).dot(v3) / Math.max(dt, 0.004); F.hiz += (-F.sal * 46 - F.hiz * 4.2 - (hx - F.bx) * 2.4) * dt; F.bx = hx; F.sal = Math.max(-0.7, Math.min(0.7, F.sal + F.hiz * dt)); F.g.quaternion.setFromAxisAngle(v1.copy(v3).cross(camera.up).normalize(), F.sal);
    const tit = 1 + 0.035 * Math.sin(now() * 9.1) + 0.025 * Math.sin(now() * 23.7); U.uL.value.copy(F.g.position); U.uG.value = M.isik * tit * (hedef.var ? 1 : 0); F.hale.material.opacity = (ay.gece ? 0.95 : 0.45) * tit;
    eksen(); v1.copy(o).sub(P).normalize(); U.uB.value.copy(P).addScaledVector(v1.multiplyScalar(0.55).addScaledVector(Nn, 0.6).addScaledVector(ey, 0.62).addScaledVector(ex, -0.42).normalize(), 2.6);   // ışık sol üstten gelir: açılan kenarın gölgesi içeriye düşer
    M.kok.updateMatrixWorld(true);
  }
  function kare() {   // her çizimden önce (`scene.onBeforeRender`): kamera o karenin kamerasıdır
    for (let s = 1; s <= N; s++) groups[s].visible = false;   // rehberin kendi parçaları kopyayla aynı yerdedir; ikisi birden çizilmez
    const sis = Math.max(ay.gece ? 16 : once.near, camera.position.distanceTo(controls.target) * 1.05); scene.fog.near = sis; scene.fog.far = sis + (ay.gece ? 36 : once.far - once.near);   // dar ekranda kamera uzaklaşınca ev sisin içinde kalmaz
    if (M.dur) return;
    const t = now(), dt = Math.min(0.1, Math.max(0.001, t - sonT)); sonT = t;
    yuru(dt, false);
    const oyn = P.distanceTo(gor.son) + camera.position.distanceTo(gor.kam) * 0.2 + Math.abs(U.uR.value - gor.R);
    if (oyn > 0.004) { if (gor.durgun > 2 || gor.n >= 96) sifirla(); else adaylar(); gor.durgun = 0; gor.son.copy(P); gor.kam.copy(camera.position); gor.R = U.uR.value; } else if (gor.durgun++ === 2) sifirla();
    isinAt(gor.durgun > 2 ? 120 : 40, gor.durgun > 2 ? 6 : 4);
    if (t - gor.yaz > 0.22 && (gor.top >= 80 || bittiMi() || gor.n > 400)) { gor.yaz = t; listeYaz(); }
    etiketYeri(dt);
    kareN++; if (t - kareT > 1) { kareSn = kareT ? kareN / (t - kareT) : 0; kareN = 0; kareT = t; uyum(); }
  }
  function uyum() {   // akıcılık: 30'un altındaysa çizim çözünürlüğü iner (%4 pay: 30'a kilitli ekran 29,9 ölçülür)
    $('fnAk').textContent = kareSn ? `${Math.round(kareSn)} kare/sn` : FN.olculuyor;
    if (!kareSn || document.hidden) return; dusuk = kareSn < 0.96 * FN.kare_hedefi ? dusuk + 1 : 0; const pr = renderer.getPixelRatio();
    if (dusuk >= 2 && pr > 1) { dusuk = 0; renderer.setPixelRatio(Math.max(1, pr - 0.25)); resize(); }
  }

  /* ---------- Fare ve parmak ----------
     Fare gezince fener onu izler; tıklayınca asılır ya da alınır; sürükleyince ev döner. Tek parmak feneri gezdirir (fener parmağın 64 piksel
     üstündedir, parmak ışığı örtmez), iki parmak evi döndürür. Tek parmak 90 ms bekler: ikinci parmak gelirse fener yürümez. */
  const el = renderer.domElement, parmak = new Map(), USTTE = 64; let bas = null, bekleyen = 0;
  const ekran = (e, yukari) => { const r = el.getBoundingClientRect(); nisan = { x: (e.clientX - r.left) / r.width * 2 - 1, y: 1 - (e.clientY - yukari - r.top) / r.height * 2 }; tur = null; };
  const dur = () => { nisan = null; tur = null; hedef.p.copy(P); };
  const beklemeBitti = () => { const v = !!bekleyen; clearTimeout(bekleyen); bekleyen = 0; return v; };
  const uzak = e => Math.hypot(e.clientX - bas.x, e.clientY - bas.y);
  const dokAyar = () => { controls.touches.ONE = ay.asili ? THREE.TOUCH.ROTATE : -1; controls.touches.TWO = THREE.TOUCH.DOLLY_ROTATE; };
  // kalem: evin dönmesi (OrbitControls onu fare sayar) yalnız fener asılıyken; asılı değilken kalem, parmak gibi feneri gezdirir
  vp.addEventListener('pointerdown', e => { if (acik) controls.mouseButtons.LEFT = e.pointerType === 'pen' && !ay.asili ? -1 : once.sol; }, true);
  el.addEventListener('pointerdown', e => {
    if (!acik) return;
    parmak.set(e.pointerId, 1); bas = { x: e.clientX, y: e.clientY, t: now() }; beklemeBitti();
    if (e.pointerType === 'mouse' || parmak.size > 1) dur();
    else if (!ay.asili) { tur = null; bekleyen = setTimeout(() => { bekleyen = 0; if (acik) ekran(e, USTTE); }, 90); }
  });
  el.addEventListener('pointermove', e => {
    if (!acik || ay.asili) return;
    if (e.pointerType === 'mouse') { if (!e.buttons) ekran(e, 0); return; }
    if (parmak.size !== 1 || !bas || !parmak.has(e.pointerId)) return;
    if (bekleyen ? uzak(e) > 5 : nisan) { beklemeBitti(); ekran(e, USTTE); }
  });
  const birak = e => {
    parmak.delete(e.pointerId); if (!acik) return; if (bas || e.target === el) clearSel();   // kartın ya da panonun üstündeki tıklama seçimi kaldırmaz
    if (e.pointerType !== 'mouse') { if (beklemeBitti() && e.type === 'pointerup') ekran(e, USTTE); }                 // kısa dokunuş: fener oraya gider
    else if (e.type === 'pointerup' && e.button === 0 && bas && e.target === el && uzak(e) < 6 && now() - bas.t < 0.5) as(!ay.asili, e);
    bas = null;
  };
  window.addEventListener('pointerup', birak); window.addEventListener('pointercancel', birak);
  function as(v, e) { ay.asili = v; if (v) { nisan = null; tur = null; } else if (e) ekran(e, 0); dokAyar(); yaz(); }
  $('fnAs').addEventListener('click', () => as(!ay.asili)); $('fnGun').addEventListener('click', () => { ay.gece = !ay.gece; hava(); yaz(); });
  $('fnCat').addEventListener('click', () => { $('roofTog').click(); catiUygula(); });
  $('fnCap').addEventListener('input', e => { ay.cap = +e.target.value; yaz(); });
  $('fnL').addEventListener('click', e => { const b = e.target.closest('button'); if (b) showInfo(parts[+b.dataset.p].obj); });
  $('fnBak').addEventListener('click', e => { const b = e.target.closest('button'); if (b) bak(+b.dataset.i); });
  pane.addEventListener('keydown', e => e.stopPropagation());
  function catiUygula() { M.gruplar.forEach(G => { G.o.visible = !(cutaway && G.cati); }); sun.shadow.needsUpdate = true; gor.durgun = 0; sifirla(); yaz(); }
  const bak = (i, sn = 1.3) => { const B = FN.bakislar[i], o = vp.clientWidth / Math.max(vp.clientHeight, 1), k = o < 1.2 ? Math.min(2, 1.2 / o) : 1, h = new V3(...B.hedef), p = new V3(...B.kamera).sub(h).multiplyScalar(k).add(h);   // dar ekranda kamera uzaklaşır
    tur = null; if (ay.asili) as(false); if (B.genislik) { ay.cap = B.genislik; yaz(); } if (cutaway !== !!B.cati_gizli) { $('roofTog').click(); catiUygula(); } nisan = { v: new V3(...B.fener) };
    if (sn > 0 && !reduced) tween = { t0: now(), dur: sn, from: camera.position.clone(), to: p, fromT: controls.target.clone(), toT: h }; else { tween = null; camera.position.copy(p); controls.target.copy(h); controls.update(); } };

  /* ---------- Sekmenin açılıp kapanması ---------- */
  const app = document.querySelector('.app');
  function ac() {
    if (acik) return;
    $('tabRenk').click(); $('renkPane').style.display = 'none'; $('tabRenk').setAttribute('aria-selected', 'false'); pane.style.display = ''; tb.setAttribute('aria-selected', 'true'); clearSel(); once.cati = cutaway;
    M = kur(); M.fener = fenerKur(M.kok); M.yildiz = yildizlar(M.kok); M.zemin = isle(groundMat.clone(), false); M.zeminE = ground.material; ground.material = M.zemin;
    if (kagit) { M.kagitE = kagit.material; kagit.material = isle(kagit.material.clone(), false); }
    acik = true; app.classList.add('fener'); ust.hidden = false; bar.hidden = false; bar.style.display = ''; controls.autoRotate = false; controls.minDistance = 1.4; dokAyar();
    if (DAR) { renderer.setPixelRatio(Math.min(once.piksel, 1.75)); resize(); }
    sun.shadow.autoUpdate = false; hava(); hedef.var = false; P.set(0, -50, 0); Rh = 0; sonT = now(); kareT = 0; kareN = 0; scene.onBeforeRender = kare;
    bak(0, 0); P.fromArray(FN.tur.noktalar[0]); if (!reduced) { nisan = null; tur = { t0: now() + 0.5, v: new V3() }; } yaz();
  }
  function kapa() {
    pane.style.display = 'none'; tb.setAttribute('aria-selected', 'false'); if (!acik) return; acik = false; tur = null; nisan = null; ay.asili = false; scene.onBeforeRender = () => {}; clearSel();
    app.classList.remove('fener', 'asili'); ust.hidden = true; bar.hidden = true; bar.style.display = 'none'; etiket.forEach(e => { e.el.remove(); e.cz.remove(); e.nk.remove(); }); etiket = []; listeMetni = ''; gor.say.clear(); gor.aday = [];
    M.kok.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) { if (o.material.map) o.material.map.dispose(); o.material.dispose(); } }); scene.remove(M.kok); ground.material = M.zeminE; M.zemin.dispose(); if (kagit) { kagit.material.dispose(); kagit.material = M.kagitE; } M = null;
    isiklar.forEach(([o, i, c, gc]) => { o.intensity = i; o.color.copy(c); if (gc) o.groundColor.copy(gc); }); scene.fog.near = once.near; scene.fog.far = once.far; applyTheme(); sun.shadow.autoUpdate = true; sun.shadow.needsUpdate = true;
    controls.minDistance = once.min; Object.assign(controls.touches, once.dok); controls.mouseButtons.LEFT = once.sol; if (cutaway !== once.cati) $('roofTog').click(); renderer.setPixelRatio(once.piksel); resize(); applyVisibility(); renderUI();
  }
  tb.addEventListener('click', ac); ['tabAdim', 'tabRenk', 'tabPen', 'tabHav'].forEach(id => $(id) && $(id).addEventListener('click', kapa, true));
  new MutationObserver(() => { if (acik) setTimeout(hava, 0); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => { if (acik) setTimeout(hava, 0); });
  window.addEventListener('keydown', e => { if (acik && !pane.contains(e.target) && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) $('tabAdim').click(); }, true);   // ok tuşu montaj adımına geçer; sekme kapanır
  yaz();

  /* Denetim ucu (`fener_iz.js`): fener bir noktaya konur, sayım bir kerede biter; `kimlik` her pikselde çizilen parçanın
     numarasını verir (kırmızı + 256 × yeşil = parça no + 1; mavi: ev açıkken kesit yüzeyi + 2 × doku, kapalıyken ışığın içi) */
  const koy = (v, cap) => { tur = null; M.dur = true; if (cap) ay.cap = cap; nisan = { v: new V3(...v) }; hedef.var = false; camera.updateMatrixWorld(true); yuru(0.016, true); nisan = null; gor.durgun = 9; sifirla(); isinAt(COK, 1e9); listeYaz(); for (let i = 0; i < 3; i++) etiketYeri(1); };
  function kimlik(w, h, acikMi = true) {
    const rt = new THREE.WebGLRenderTarget(w, h, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), px = new Uint8Array(w * h * 4), R = U.uR.value, bg = scene.background, gz = [M.fener.g, M.yildiz, ...(selHelper ? [selHelper] : [])], gv = gz.map(o => o.visible), sg = scene.onBeforeRender;
    gz.forEach(o => { o.visible = false; }); scene.background = null; scene.onBeforeRender = () => {}; U.uKimlik.value = 1; if (!acikMi) { U.uR.value = 1e-6; U.uRk.value = R; } for (let s = 1; s <= N; s++) groups[s].visible = false;
    const cc = renderer.getClearColor(new THREE.Color()), ca = renderer.getClearAlpha(); renderer.setRenderTarget(rt); renderer.setClearColor(0, 1); renderer.clear(); renderer.render(scene, camera); renderer.readRenderTargetPixels(rt, 0, 0, w, h, px); renderer.setRenderTarget(null); renderer.setClearColor(cc, ca);
    U.uKimlik.value = 0; U.uRk.value = 0; U.uR.value = R; scene.background = bg; scene.onBeforeRender = sg; gz.forEach((o, i) => { o.visible = gv[i]; }); rt.dispose(); return px;
  }
  window.__fener = { ac, kapa, bak, as, ay, koy, kimlik, hava, acik: () => acik, gorunen: () => M.gorunen, M: () => M, U, yer: () => ({ p: P.toArray(), n: Nn.toArray(), R: U.uR.value }), birak: () => { M.dur = false; sonT = now(); }, cati: v => { if (cutaway !== v) $('fnCat').click(); }, tuval: renderer, sayim: gor, kareSn: () => kareSn };
  if (FN.basta) requestAnimationFrame(ac);
}
