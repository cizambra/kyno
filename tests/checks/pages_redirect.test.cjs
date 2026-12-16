const { test, after } = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { mkdtempSync, readFileSync, readdirSync, rmSync } = require('node:fs');
const { tmpdir } = require('node:os');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../..');
const output = mkdtempSync(path.join(tmpdir(), 'kyno-pages-'));
after(() => rmSync(output, { recursive: true, force: true }));
execFileSync(process.env.PYTHON || 'python', [
  path.join(root, 'site-src/build-pages.py'), '--output', output,
]);

const newBase = 'https://kyno.epicureandigital.com/';
const files = readdirSync(output, { recursive: true }).filter(file => file.endsWith('.html'));

test('all existing HTML pages have a redirect script', () => {
  assert.ok(files.length > 0);
  const sitemap = readFileSync(path.join(output, 'sitemap.xml'), 'utf8');
  assert.equal(files.length, (sitemap.match(/<loc>/g) || []).length);
});

for (const file of files) {
  const html = readFileSync(path.join(output, file), 'utf8');
  const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const route = file.split(path.sep).join('/').replace(/index\.html$/, '');
  test(`${file}: exact path, query and fragment survive redirect`, () => {
    for (const [search, hash] of [
      ['', ''],
      ['?utm_source=old&x=a%20b&x=2', '#faq-mcp'],
      ['?next=https%3A%2F%2Fevil.example%2F', '#//evil.example'],
    ]) {
      const redirects = [];
      const window = { location: { search, hash, replace: url => redirects.push(url) } };
      vm.runInNewContext(script, { window, URL });
      assert.deepEqual(redirects, [newBase + route + search + hash]);
      assert.equal(new URL(redirects[0]).origin, new URL(newBase).origin);
    }
  });
}
