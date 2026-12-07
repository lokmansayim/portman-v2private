// İE-48 · Liste ikonlarının ham verisi: montaj rehberinin 3B modelinden parça türünün kesiti ya da görünüşü.
//   THREE_DIR=<three@0.160.0 klasörü> node kesit.js <rehber.html> <çıktı.json> <istek.json>
// istek: { yer: 0.37, px: 384, ikonlar: { <ad>: { parca: "<rehberdeki parça adı>", tur: "kesit" | "gorunus" } } }
// çıktı: { hatalar: [...], ikonlar: { <ad>: { e: [boy, en, kalınlık] (cm), seg: [[x0, y0, x1, y1], …] (cm) | png: "<base64>" } } }
// kesit: parçanın uzun eksenine dik düzlemle (boyun `yer` oranında) üçgen-düzlem kesişimi; çizim sahneden ölçülür, sabitten okunmaz.
// gorunus: parçanın kendi rengiyle eğik dik izdüşümü. Aynı adlı parçalardan köşegeni en uzun olan alınır (tam boy parça).
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [html, out, istekYol] = process.argv.slice(2);
  const istek = JSON.parse(fs.readFileSync(istekYol, 'utf8'));
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], env: { ...process.env, TMPDIR: '/tmp' } });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 } });
  const T = process.env.THREE_DIR;
  await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: T + '/' + r.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/', ''), contentType: 'application/javascript' }));
  await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  const hatalar = [];
  p.on('pageerror', e => hatalar.push(String(e)));
  await p.goto('file://' + html);
  await p.waitForFunction(() => window.__montaj, null, { timeout: 60000 });
  await p.evaluate(() => window.__montaj.goTo(window.__montaj.N, false));
  await p.waitForTimeout(4000);                                  // parçalar yerine otursun
  const sonuc = await p.evaluate(istek => {
    const M = window.__montaj, THREE = M.THREE, PX = istek.px || 384, v = new THREE.Vector3(), ikonlar = {}, eksik = [];
    let R = null;                                                // çizici yalnız görünüş istenirse kurulur: kesit geometriden ölçülür, ekran kartı istemez
    const cizici = () => { if (!R) { R = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }); R.setSize(PX, PX, false); R.setClearColor(0, 0); } return R; };
    const gorunur = (m, kok) => { for (let o = m; o && o !== kok.parent; o = o.parent) if (!o.visible) return false; return true; };
    for (const [ad, t] of Object.entries(istek.ikonlar)) {
      let obj = null, enb = -1, enbTam = -1;
      for (const pt of M.parts) {
        if (pt.obj.userData.info.ad !== t.parca) continue;
        pt.obj.updateWorldMatrix(true, true);
        const d = new THREE.Box3().setFromObject(pt.obj).getSize(new THREE.Vector3()).length();
        // eşit boyda parçalardan gövdesi tam olanı (sahada kesilmemiş): baş makas omegasının saçak ucunda iç kulağı kesik olabilir (D-218)
        let tam = 0; pt.obj.traverse(m => { if (m.isMesh) tam += new THREE.Box3().setFromObject(m).getSize(new THREE.Vector3()).length(); });
        if (d > enb + 1e-6 || (Math.abs(d - enb) <= 1e-6 && tam > enbTam + 1e-6)) { enb = Math.max(d, enb); enbTam = tam; obj = pt.obj; }
      }
      if (!obj) { eksik.push(ad + ': rehberde "' + t.parca + '" adlı parça yok'); continue; }
      const pts = [];
      obj.traverse(m => { if (!m.isMesh || !gorunur(m, obj)) return; const P = m.geometry.attributes.position;
        for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(m.matrixWorld); pts.push([v.x, v.y, v.z]); } });
      if (!pts.length) { eksik.push(ad + ': parçanın görünür gövdesi yok'); continue; }
      // ana eksenler: köşe noktalarının kovaryansı, Jacobi
      const n = pts.length, c = [0, 0, 0]; pts.forEach(q => { c[0] += q[0] / n; c[1] += q[1] / n; c[2] += q[2] / n; });
      const A = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]; pts.forEach(q => { for (let a = 0; a < 3; a++) for (let k = 0; k < 3; k++) A[a][k] += (q[a] - c[a]) * (q[k] - c[k]) / n; });
      const V = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
      for (let tur = 0; tur < 80; tur++) {
        let i = 0, j = 1; [[0, 2], [1, 2]].forEach(([a, k]) => { if (Math.abs(A[a][k]) > Math.abs(A[i][j])) { i = a; j = k; } });
        if (Math.abs(A[i][j]) < 1e-18) break;
        const th = 0.5 * Math.atan2(2 * A[i][j], A[j][j] - A[i][i]), cs = Math.cos(th), sn = Math.sin(th);
        for (let k = 0; k < 3; k++) { const x = A[k][i], y = A[k][j]; A[k][i] = cs * x - sn * y; A[k][j] = sn * x + cs * y; }
        for (let k = 0; k < 3; k++) { const x = A[i][k], y = A[j][k]; A[i][k] = cs * x - sn * y; A[j][k] = sn * x + cs * y; }
        for (let k = 0; k < 3; k++) { const x = V[k][i], y = V[k][j]; V[k][i] = cs * x - sn * y; V[k][j] = sn * x + cs * y; }
      }
      const ax = [0, 1, 2].sort((a, k) => A[k][k] - A[a][a]).map(j => new THREE.Vector3(V[0][j], V[1][j], V[2][j]).normalize());
      ax.forEach(a => { const m = Math.max(Math.abs(a.x), Math.abs(a.y), Math.abs(a.z)); if ((Math.abs(a.x) === m ? a.x : Math.abs(a.y) === m ? a.y : a.z) < 0) a.negate(); });   // yön sabit: en büyük bileşen artı
      const ext = ax.map(e => { let lo = 1e9, hi = -1e9; pts.forEach(q => { const s = q[0] * e.x + q[1] * e.y + q[2] * e.z; lo = Math.min(lo, s); hi = Math.max(hi, s); }); return [lo, hi]; });
      const e = ext.map(x => x[1] - x[0]), mid = new THREE.Vector3(); ax.forEach((a, i) => mid.addScaledVector(a, (ext[i][0] + ext[i][1]) / 2));
      const cm = x => Math.round(x * 1e5) / 1e3;
      let up = new THREE.Vector3(0, 1, 0);
      if (t.tur === 'kesit') {
        const dir = ax[0].clone(); if (Math.abs(dir.y) > 0.9) up = new THREE.Vector3(0, 0, -1);
        const t0 = ext[0][0] + e[0] * (istek.yer || 0.37), sag = new THREE.Vector3().crossVectors(up, dir).normalize(), yuk = new THREE.Vector3().crossVectors(dir, sag).normalize();
        const tri = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()], seg = [];
        obj.traverse(m => { if (!m.isMesh || !gorunur(m, obj)) return; const P = m.geometry.attributes.position, I = m.geometry.index, nt = (I ? I.count : P.count) / 3;
          for (let k = 0; k < nt; k++) {
            tri.forEach((q, j) => q.fromBufferAttribute(P, I ? I.getX(3 * k + j) : 3 * k + j).applyMatrix4(m.matrixWorld));
            const d = tri.map(q => q.dot(dir) - t0), ps = [];
            for (let j = 0; j < 3; j++) { const j2 = (j + 1) % 3; if ((d[j] < 0) !== (d[j2] < 0)) { const q = tri[j].clone().lerp(tri[j2], d[j] / (d[j] - d[j2])).sub(mid); ps.push([q.dot(sag), q.dot(yuk)]); } }
            if (ps.length === 2) seg.push([ps[0][0], ps[0][1], ps[1][0], ps[1][1]].map(cm));
          } });
        if (!seg.length) { eksik.push(ad + ': kesit düzlemi parçayı kesmedi'); continue; }
        ikonlar[ad] = { e: e.map(cm), seg };
      } else {
        const sc = new THREE.Scene(), g = new THREE.Group(); obj.parent.updateWorldMatrix(true, false); g.applyMatrix4(obj.parent.matrixWorld);
        const kl = obj.clone(true);
        kl.traverse(m => { if (m.isMesh && m.material) { const f = x => { const y = x.clone(); if (x.userData && x.userData.canli) y.color.copy(x.userData.canli); if (y.emissive) y.emissiveIntensity = 0; y.side = THREE.DoubleSide; return y; }; m.material = Array.isArray(m.material) ? m.material.map(f) : f(m.material); } });
        g.add(kl); sc.add(g); sc.add(new THREE.AmbientLight(0xffffff, 1.5)); const isik = new THREE.DirectionalLight(0xffffff, 2.2); sc.add(isik);
        let dir; const nrm = ax[2].clone();
        if (Math.abs(nrm.y) > 0.8) dir = new THREE.Vector3(1, 0.9, 1).normalize();
        else { nrm.y = 0; nrm.normalize(); dir = nrm.clone().addScaledVector(new THREE.Vector3().crossVectors(up, nrm), 0.7).addScaledVector(up, 0.45).normalize(); }
        const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 200); cam.position.copy(mid).addScaledVector(dir, 50); cam.lookAt(mid); cam.updateMatrixWorld(true);
        const inv = cam.matrixWorld.clone().invert(), cx = [1e9, -1e9], cy = [1e9, -1e9];
        pts.forEach(q => { v.set(q[0], q[1], q[2]).applyMatrix4(inv); cx[0] = Math.min(cx[0], v.x); cx[1] = Math.max(cx[1], v.x); cy[0] = Math.min(cy[0], v.y); cy[1] = Math.max(cy[1], v.y); });
        const h = Math.max(cx[1] - cx[0], cy[1] - cy[0]) * 0.54, ox = (cx[0] + cx[1]) / 2, oy = (cy[0] + cy[1]) / 2;
        cam.left = ox - h; cam.right = ox + h; cam.top = oy + h; cam.bottom = oy - h; cam.updateProjectionMatrix();
        isik.position.copy(cam.position).add(new THREE.Vector3(3, 8, 2));
        cizici().render(sc, cam);
        ikonlar[ad] = { e: e.map(cm), png: R.domElement.toDataURL('image/png').split(',')[1] };
      }
    }
    return { ikonlar, eksik };
  }, istek);
  fs.writeFileSync(out, JSON.stringify({ hatalar: hatalar.concat(sonuc.eksik), ikonlar: sonuc.ikonlar }));
  console.log(out, 'ikon', Object.keys(sonuc.ikonlar).length, 'hata', hatalar.length + sonuc.eksik.length);
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
