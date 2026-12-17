// Checks the sentence "… – mažiau nei daugumoje seniūnijų / apylinkių" for every area.
// Runs the page's own weakIndicators() (cut out of v2/index.html) and tests each result against the data
// with separately written conditions. Exit code 1 if any sentence would be false.
// Run from dashboardai/atlasas/:  node scripts/28_sakiniu_patikra.js
const fs = require('fs'), path = require('path');
const V2 = path.join(__dirname, '..', 'v2');
const json = f => JSON.parse(fs.readFileSync(path.join(V2, 'data', f), 'utf8'));
const html = fs.readFileSync(path.join(V2, 'index.html'), 'utf8');
const cut = (a, b) => { const i = html.indexOf(a), j = html.indexOf(b, i); if (i < 0 || j < 0) throw new Error(`not found: ${a}`); return html.slice(i, j); };
const R = json('rodikliai.json');
const S = { R, geo: { seniunijos: json('seniunijos.geojson'), apylinkes: json('apylinkes.geojson') } };
const weak = new Function('S', `${cut('const indMeta', 'function breaks')}
${cut('const isCount', 'function colorVar')}
${cut('function weakIndicators', 'function viewArea')}
return weakIndicators;`)(S);

let sentences = 0, bad = 0;
for (const level of ['seniunijos', 'apylinkes']) {
  const areas = S.geo[level].features.map(f => f.properties.id), per = {};
  let withAny = 0;
  for (const uid of areas) {
    const out = weak(level, uid);
    if (out.length) withAny++;
    for (const { m, v } of out) {
      sentences++; per[m.id] = (per[m.id] || 0) + 1;
      const all = areas.map(a => R.reiksmes[level][a]?.[m.id]?.reiksme).filter(x => x !== null && x !== undefined);
      const problems = [];
      if (2 * all.filter(x => x > v).length <= all.length) problems.push('not lower than in most areas');
      if (!(v < R.miestas[m.id].reiksme)) problems.push('not below the city value');
      if (level === 'apylinkes' && m.tik_seniunijos) problems.push('indicator is not shown at this level');
      if (m.kryptis !== 'daugiau') problems.push('context indicator');
      if (problems.length) { bad++; console.log('FALSE', level, uid, m.id, v, problems.join('; ')); }
    }
  }
  console.log(`${level}: ${withAny} of ${areas.length} areas get a sentence`, per);
}
console.log(`${sentences} sentences checked, ${bad} false`);
process.exit(bad ? 1 : 0);
