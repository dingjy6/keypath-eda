// Test the same pure scanner shipped in the offline report, without a browser.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const html = fs.readFileSync("docs/matrix.html", "utf8");
const script = html.split("<script>")[1].split("const $=id=>")[0];
const {scan, runs, diagnose, keys} = vm.runInNewContext(script + "\n({scan,runs,diagnose,keys})");
assert.equal(runs.length, 2);
for (const run of runs) {
  let wrong = 0;
  const counts = Array.from({length:17}, () => ({total:0,wrong:0,ghost:0,missing:0}));
  for (let mask = 0; mask < 65536; mask++) {
    const {actual} = scan(mask, run.bridges);
    const b = counts[mask.toString(2).replace(/0/g,"").length];
    b.total++;
    if (actual !== mask) {wrong++; b.wrong++;}
    if (actual & ~mask) b.ghost++;
    if (mask & ~actual) b.missing++;
  }
  assert.deepEqual(counts,JSON.parse(JSON.stringify(run.counts)));
  assert.equal(wrong,run.wrong);
  console.log(run.bridges.length, "bridges,", wrong, "deviations");
}
const sample = scan(19, runs[0].bridges);
assert.equal(sample.actual,51);
assert.equal(sample.paths.get(5).find(edge => edge.back).ref,"D1");
assert.equal(scan(19,[]).actual,19);
const plain = obj => JSON.parse(JSON.stringify(obj));
const bits = labels => labels.reduce((mask, key) => mask | (1 << keys.indexOf(key)), 0);
for (const run of runs) for (const example of run.examples) {
  assert.deepEqual(plain(diagnose(bits(example.pressed),bits(example.observed))),plain(example.diagnosis));
}
assert.deepEqual(plain(diagnose(19,51)), {matches_original:false,candidates:["D1"]});
assert.deepEqual(plain(diagnose(19,19)), {matches_original:true,candidates:[]});
assert.deepEqual(plain(diagnose(19,18)), {matches_original:false,candidates:[]});
assert.deepEqual(plain(diagnose(19 | (19<<10),51 | (51<<10))),{matches_original:false,candidates:[]});
assert.deepEqual(plain(diagnose(608,1632)), {matches_original:false,candidates:["D6"]});
console.log("Full reading diagnosis agrees with Python for every stored example");
// Every three-corner chord on this board identifies the opposite of the
// missing corner. This oracle uses only grid positions, not graph paths.
let rectangles=0;
for (let corner=0;corner<16;corner++) for (let other=0;other<16;other++) {
  const row=corner&12, col=corner&3, r=other&12, c=other&3;
  if (row===r || col===c) continue;
  const held=(1<<corner)|(1<<(row+c))|(1<<(r+col));
  const read=held|(1<<other);
  assert.deepEqual(plain(diagnose(held,read)),{matches_original:false,candidates:["D"+(corner+1)]});
  rectangles++;
}
assert.equal(rectangles,144);
console.log(rectangles,"three-corner chords identify the expected single bridge");
