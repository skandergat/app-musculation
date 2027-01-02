const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const sourcePath = path.resolve(__dirname, '../src/utils/date.ts');
const source = fs.readFileSync(sourcePath, 'utf8');
const compiled = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
}).outputText;
const compiledModule = { exports: {} };
vm.runInNewContext(compiled, {
  module: compiledModule,
  exports: compiledModule.exports,
  Date,
});
const { parseApiDate } = compiledModule.exports;

process.env.TZ = 'Europe/Paris';

const legacyUtc = parseApiDate('2026-12-31T23:30:00');
assert.equal(legacyUtc.toISOString(), '2026-12-31T23:30:00.000Z');
assert.equal(legacyUtc.getFullYear(), 2027);
assert.equal(legacyUtc.getMonth(), 0);
assert.equal(legacyUtc.getDate(), 1);
assert.equal(legacyUtc.getHours(), 0);

const explicitOffset = parseApiDate('2027-01-01T00:30:00+01:00');
assert.equal(explicitOffset.toISOString(), '2026-12-31T23:30:00.000Z');

const explicitUtc = parseApiDate('2026-12-31T23:30:00Z');
assert.equal(explicitUtc.toISOString(), '2026-12-31T23:30:00.000Z');

console.log('LIFTELY API date parsing tests: OK');
