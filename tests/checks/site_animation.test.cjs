const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../../site/main.js'), 'utf8');

function run({ missing = [], reduced = false, full = false } = {}) {
  const elements = new Map();
  const timers = [];
  const copy = { dataset: { copy: 'pip install kyno' }, addEventListener(type, fn) { this[type] = fn; } };
  function el(key) {
    if (!full || missing.includes(key)) return null;
    if (!elements.has(key)) elements.set(key, {
      classList: { toggle() {}, add() {}, remove() {} },
      querySelector(selector) { return el(`${key} ${selector}`); },
      addEventListener(type, fn) { this[type] = fn; },
      getAttribute() { return 'false'; },
      setAttribute() {},
    });
    return elements.get(key);
  }
  vm.runInNewContext(source, {
    document: {
      querySelector: el,
      querySelectorAll(selector) { return selector === '[data-copy]' ? [copy] : []; },
      getElementById: el,
    },
    window: { location: { hash: '' }, matchMedia: () => ({ matches: reduced }) },
    navigator: {},
    setTimeout(fn) { timers.push(fn); return timers.length; },
    clearTimeout() {},
  });
  return { elements, timers, copy };
}

test('non-homepage DOM initializes copy handlers without animation', () => {
  const result = run();
  assert.equal(typeof result.copy.click, 'function');
  assert.equal(result.timers.length, 0);
});

for (const missing of ['agent-1', 'agent-2 .agent-version', 'store-version',
  'store-time', 'change-copy', 'route-operator', 'route-agent-3',
  '[data-stage="4"]', '.animation-toggle', '.lifecycle']) {
  test(`incomplete animation (${missing}) safely exits`, () => {
    assert.equal(run({ full: true, missing: [missing] }).timers.length, 0);
  });
}

test('full homepage starts animation', () => {
  const result = run({ full: true });
  assert.ok(result.timers.length > 0);
  assert.equal(result.elements.get('.animation-toggle').hidden, false);
});

test('reduced motion presents static version without timers', () => {
  const result = run({ full: true, reduced: true });
  assert.equal(result.elements.get('store-version').textContent, 'v9');
  assert.equal(result.timers.length, 0);
});
