const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const metadataPath = path.resolve(__dirname, '../../docs/store-metadata-draft.json');
const metadata = JSON.parse(fs.readFileSync(metadataPath, 'utf8'));

assert.equal(metadata.status, 'draft_for_owner_review');
assert.ok(metadata.locales.fr, 'French listing must exist');
assert.ok(metadata.locales.en, 'English listing must exist');
assert.ok(metadata.locales.ar, 'Arabic listing must exist');
assert.ok(metadata.locales.de, 'German listing must exist');

const limits = {
  apple: {
    appName: 30,
    subtitle: 30,
    keywords: 100,
    promotionalText: 170,
    description: 4000,
  },
  google: {
    appName: 30,
    shortDescription: 80,
    fullDescription: 4000,
  },
};

let failed = false;

for (const locale of Object.keys(metadata.locales)) {
  for (const store of ['apple', 'google']) {
    const listing = metadata.locales[locale][store];
    assert.ok(listing, locale + ' ' + store + ' listing must exist');

    for (const [field, maxLength] of Object.entries(limits[store])) {
      const value = listing[field];
      if (typeof value !== 'string' || value.trim().length === 0) {
        failed = true;
        console.error(locale + '/' + store + '/' + field + ': missing text');
        continue;
      }

      if (value.length > maxLength) {
        failed = true;
        console.error(
          locale + '/' + store + '/' + field + ': ' +
          value.length + ' characters; maximum is ' + maxLength,
        );
      } else {
        console.log(
          locale + '/' + store + '/' + field + ': ' +
          value.length + '/' + maxLength + ' characters OK',
        );
      }
    }
  }
}

assert.ok(
  Array.isArray(metadata.owner_inputs_before_submission) &&
  metadata.owner_inputs_before_submission.length > 0,
  'Owner decisions and legal/store review inputs must be documented',
);

if (failed) process.exit(1);
console.log('Store listing metadata length checks: OK (copy remains draft).');
