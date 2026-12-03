// Rehberin parçalarının kutuları (BK-109, D-200): adı düzenli ifadeye uyan her parçanın her gövdesinin (mesh) boyları ve yeri.
// Sac parçalarının kural testleri bununla ölçer (`testler/paket/test_bk109_sac_parcalari.py`): H'nın gövdesi, duvar omegasının ayağı,
// saçakta sacın dereye girdiği boy. Ölçüm çizilmiş sahneden alınır; sayıyı kodun sabitinden okumaz.
//   THREE_DIR=<three@0.160.0 klasörü> node kutular.js <rehber.html> <kutular.json> <ad düzenli ifadesi>
// Çıktı: { hatalar, parcalar: [{ ad, kod, adim, bu, kutu: [x0, y0, z0, x1, y1, z1], govde: [[b0, b1, b2, x0, y0, z0, x1, y1, z1], …] }] }
//   b0 ≤ b1 ≤ b2: gövdenin kendi eksenlerindeki sınır kutusunun kenarları (cm; dönmüş gövdede de sacın gerçek kalınlığı ve eni);
//   x0 … z1: dünya eksenli sınır kutusu (cm; y yukarı). `bu`: kimlik kartının "Bu parça" satırı.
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
    return M.parts.filter(pt => R.test(pt.obj.userData.info.ad)).map(pt => {
      const i = pt.obj.userData.info, govde = [], tum = new THREE.Box3();
      pt.obj.updateWorldMatrix(true, true);
      pt.obj.traverse(m => {
        if (!m.isMesh) return;
        m.geometry.computeBoundingBox();
        const bb = m.geometry.boundingBox, W = m.matrixWorld;
        o.copy(bb.min).applyMatrix4(W);
        const boy = [[bb.max.x, bb.min.y, bb.min.z], [bb.min.x, bb.max.y, bb.min.z], [bb.min.x, bb.min.y, bb.max.z]].map(q => v.set(...q).applyMatrix4(W).distanceTo(o)).sort((a, c) => a - c);
        kose.copy(bb).applyMatrix4(W);
        tum.union(kose);
        govde.push([...boy, kose.min.x, kose.min.y, kose.min.z, kose.max.x, kose.max.y, kose.max.z].map(y));
      });
      return { ad: i.ad, kod: i.kod || null, adim: pt.step, bu: ((i.satir || []).find(r => r && r[0] === 'Bu parça') || [])[1] || null,
        kutu: [tum.min.x, tum.min.y, tum.min.z, tum.max.x, tum.max.y, tum.max.z].map(y), govde };
    });
  }, adR || '.');
  fs.writeFileSync(out, JSON.stringify({ hatalar, parcalar }));
  console.log(out, 'parça', parcalar.length, 'hata', hatalar.length);
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
