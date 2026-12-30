// Test the same pure scanner shipped in the offline report, without a browser.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const html = fs.readFileSync("docs/matrix.html", "utf8");
const script = html.split("<script>")[1].split("const $=id=>")[0];
const {scan, runs} = vm.runInNewContext(script + "\n({scan,runs})");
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
