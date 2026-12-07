// Rehberin parçalarının kutuları (BK-109, D-200): adı düzenli ifadeye uyan her parçanın her gövdesinin (mesh) boyları ve yeri.
// Sac parçalarının kural testleri bununla ölçer (`testler/paket/test_bk109_sac_parcalari.py`): H'nın gövdesi, duvar omegasının ayağı,
// saçakta sacın dereye girdiği boy. Ölçüm çizilmiş sahneden alınır; sayıyı kodun sabitinden okumaz.
//   THREE_DIR=<three@0.160.0 klasörü> node kutular.js <rehber.html> <kutular.json> <ad düzenli ifadesi>
// Çıktı: { hatalar, parcalar: [{ ad, kod, adim, bu, kutu: [x0, y0, z0, x1, y1, z1], govde: [[b0, b1, b2, x0, y0, z0, x1, y1, z1, e0, e1, e2], …] }] }
//   b0 ≤ b1 ≤ b2: gövdenin kendi eksenlerindeki sınır kutusunun kenarları (cm; dönmüş gövdede de sacın gerçek kalınlığı ve eni);
//   x0 … z1: dünya eksenli sınır kutusu (cm; y yukarı). `bu`: kimlik kartının "Bu parça" satırı.
//   e0, e1, e2: sac şeridin kalınlığı, eni ve boyu (cm), köşe noktalarından. Yüzün içinde çapraz duran şeritte (vadi hattı) kendi
//   eksenli kutu şeridin enini vermez. e0: noktaların en az yayıldığı eksendeki boy (şeridin düzlemine dik). e1: düzlemin içinde, gövdenin
//   kenarlarından birine dik en küçük uzanım (iki uzun kenarın arası; uçlar açılı kesilse de değişmez). e2: o kenar boyunca uzanım.
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [html, out, adR] = process.argv.slice(2);
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], env: { ...process.env, TMPDIR: '/tmp' } });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 } });
  const T = process.env.THREE_DIR;
  await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: T + '/' + r.request().url().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/', ''), contentType: 'application/javascript' }));
  await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  const hatalar = [];
  p.on('pageerror', e => hatalar.push(String(e)));
  await p.goto('file://' + html);
  await p.waitForFunction(() => window.__montaj, null, { timeout: 60000 });
  const parcalar = await p.evaluate(adR => {
    const M = window.__montaj, THREE = M.THREE, R = new RegExp(adR), y = x => Math.round(x * 1e5) / 1e3;   // m → cm, 0,001 cm'ye yuvarlak
    const v = new THREE.Vector3(), o = new THREE.Vector3(), kose = new THREE.Box3();
    const anaEksen = m => {   // köşe noktalarının kovaryansı → özvektörler (Jacobi) → en az yayılan eksen (düzlemin dikmesi) → kenarlara göre en ve boy
      const P = m.geometry.attributes.position, n = P.count, W = m.matrixWorld, pts = [], c = [0, 0, 0];
      for (let i = 0; i < n; i++) { v.fromBufferAttribute(P, i).applyMatrix4(W); pts.push([v.x, v.y, v.z]); c[0] += v.x / n; c[1] += v.y / n; c[2] += v.z / n; }
      const A = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
      pts.forEach(q => { for (let a = 0; a < 3; a++) for (let b = 0; b < 3; b++) A[a][b] += (q[a] - c[a]) * (q[b] - c[b]) / n; });
      const V = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
      for (let tur = 0; tur < 60; tur++) {
        let p = 0, q = 1; [[0, 2], [1, 2]].forEach(([a, b]) => { if (Math.abs(A[a][b]) > Math.abs(A[p][q])) { p = a; q = b; } });
        if (Math.abs(A[p][q]) < 1e-18) break;
        const th = 0.5 * Math.atan2(2 * A[p][q], A[q][q] - A[p][p]), cs = Math.cos(th), sn = Math.sin(th);
        for (let k = 0; k < 3; k++) { const akp = A[k][p], akq = A[k][q]; A[k][p] = cs * akp - sn * akq; A[k][q] = sn * akp + cs * akq; }
        for (let k = 0; k < 3; k++) { const apk = A[p][k], aqk = A[q][k]; A[p][k] = cs * apk - sn * aqk; A[q][k] = sn * apk + cs * aqk; }
        for (let k = 0; k < 3; k++) { const vkp = V[k][p], vkq = V[k][q]; V[k][p] = cs * vkp - sn * vkq; V[k][q] = sn * vkp + cs * vkq; }
      }
      const j = [0, 1, 2].sort((a, b) => A[a][a] - A[b][b])[0], nrm = [V[0][j], V[1][j], V[2][j]];
      const uzan = e => { let lo = 1e30, hi = -1e30; pts.forEach(q => { const t = q[0] * e[0] + q[1] * e[1] + q[2] * e[2]; lo = Math.min(lo, t); hi = Math.max(hi, t); }); return hi - lo; };
      const I = m.geometry.index, uc = k => pts[I ? I.getX(k) : k], gorulen = new Set(); let en = 1e30, boy = 0;
      for (let k = 0; k + 2 < (I ? I.count : n); k += 3) for (let a = 0; a < 3; a++) {
        const p0 = uc(k + a), p1 = uc(k + (a + 1) % 3), u = [p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]];
        const dn = u[0] * nrm[0] + u[1] * nrm[1] + u[2] * nrm[2]; u[0] -= dn * nrm[0]; u[1] -= dn * nrm[1]; u[2] -= dn * nrm[2];   // kenarın düzlemdeki izi
        const ul = Math.hypot(...u); if (ul < 1e-6) continue;
        u[0] /= ul; u[1] /= ul; u[2] /= ul;
        const anahtar = u.map(x => Math.round(Math.abs(x) * 2e4)).join(',') + (u[0] * u[1] < -1e-9 ? 'a' : '') + (u[0] * u[2] < -1e-9 ? 'b' : '') + (u[1] * u[2] < -1e-9 ? 'c' : '');
        if (gorulen.has(anahtar)) continue; gorulen.add(anahtar);
        const w = [nrm[1] * u[2] - nrm[2] * u[1], nrm[2] * u[0] - nrm[0] * u[2], nrm[0] * u[1] - nrm[1] * u[0]], e1 = uzan(w);
        if (e1 < en - 1e-9) { en = e1; boy = uzan(u); }
      }
      return [uzan(nrm), en > 1e29 ? 0 : en, boy];
    };
    return M.parts.filter(pt => R.test(pt.obj.userData.info.ad)).map(pt => {
      const i = pt.obj.userData.info, govde = [], tum = new THREE.Box3();
      pt.obj.updateWorldMatrix(true, true);
      pt.obj.traverse(m => {
        if (!m.isMesh || (m.parent && (m.parent.userData.vadiKopya || m.parent.userData.firca))) return;   // BK-118: sürme fırçası parça değildir   // BK-117 (D-212): vadi kenarında sacın üstüne binen kopya aynı parçadır, ikinci kez ölçülmez
        m.geometry.computeBoundingBox();
        const bb = m.geometry.boundingBox, W = m.matrixWorld;
        o.copy(bb.min).applyMatrix4(W);
        const boy = [[bb.max.x, bb.min.y, bb.min.z], [bb.min.x, bb.max.y, bb.min.z], [bb.min.x, bb.min.y, bb.max.z]].map(q => v.set(...q).applyMatrix4(W).distanceTo(o)).sort((a, c) => a - c);
        kose.copy(bb).applyMatrix4(W);
        tum.union(kose);
        govde.push([...boy, kose.min.x, kose.min.y, kose.min.z, kose.max.x, kose.max.y, kose.max.z, ...anaEksen(m)].map(y));
      });
      return { ad: i.ad, kod: i.kod || null, adim: pt.step, bu: ((i.satir || []).find(r => r && r[0] === 'Bu parça') || [])[1] || null,
        kutu: [tum.min.x, tum.min.y, tum.min.z, tum.max.x, tum.max.y, tum.max.z].map(y), govde };
    });
  }, adR || '.');
  fs.writeFileSync(out, JSON.stringify({ hatalar, parcalar }));
  console.log(out, 'parça', parcalar.length, 'hata', hatalar.length);
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
