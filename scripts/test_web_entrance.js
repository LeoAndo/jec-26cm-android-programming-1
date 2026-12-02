const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const source = readFileSync(path.join(__dirname, 'web-assets/entrance.js'), 'utf8');

function page({ codes = ['ja', 'en', 'fr'], hash = '', failHistory = false, sectionCodes = codes } = {}) {
  const events = {}, changes = {};
  const control = { hidden: true }, navigation = { hidden: false };
  const sections = sectionCodes.map(code => ({ id: `language-${code}`, hidden: false }));
  const select = {
    options: codes.map(value => ({ value })), value: codes[0],
    addEventListener(type, action) { changes[type] = action; },
    removeEventListener(type) { delete changes[type]; }
  };
  const history = [hash];
  let position = 0;
  const location = { hash };
  const context = {
    document: {
      querySelector(selector) {
        return { '.web-language-control': control, '#web-language-select': select, '.web-languages': navigation }[selector];
      },
      querySelectorAll() { return sections; }
    },
    location,
    history: {
      replaceState(_state, _title, newHash) {
        if (failHistory) throw Error('history is unavailable');
        history[position] = location.hash = newHash;
      },
      pushState(_state, _title, newHash) {
        if (failHistory) throw Error('history is unavailable');
        history.splice(position + 1);
        history.push(newHash);
        position++;
        location.hash = newHash;
      }
    },
    window: {
      addEventListener(type, action) { events[type] = action; },
      removeEventListener(type) { delete events[type]; }
    }
  };
  vm.runInNewContext(source, context);
  return {
    control, navigation, sections, select, location,
    visible: () => sections.filter(section => !section.hidden).map(section => section.id),
    choose(code) { select.value = code; changes.change(); },
    back() { location.hash = history[--position]; events.popstate(); },
    forward() { location.hash = history[++position]; events.popstate(); },
    link(newHash) { location.hash = newHash; events.hashchange(); }
  };
}

test('日本語を既定にし、初期化成功後にだけselectを表示する', () => {
  const p = page({ codes: ['en', 'ja'] });
  assert.equal(p.select.value, 'ja');
  assert.equal(p.location.hash, '');
  assert.deepEqual(p.visible(), ['language-ja']);
  assert.equal(p.control.hidden, false);
  assert.equal(p.navigation.hidden, true);
});

test('直リンクと再読み込みで同じ言語を表示する', () => {
  const p = page({ hash: '#language-en' });
  assert.equal(p.select.value, 'en');
  assert.deepEqual(p.visible(), ['language-en']);
  assert.deepEqual(page({ hash: p.location.hash }).visible(), ['language-en']);
});

test('選択、戻る、進む、hashリンクをURLと同期する', () => {
  const p = page();
  p.choose('en');
  p.choose('fr');
  p.back();
  assert.equal(p.select.value, 'en');
  assert.deepEqual(p.visible(), ['language-en']);
  p.back();
  assert.deepEqual(p.visible(), ['language-ja']);
  p.forward();
  assert.deepEqual(p.visible(), ['language-en']);
  p.link('#language-fr');
  assert.equal(p.select.value, 'fr');
  assert.deepEqual(p.visible(), ['language-fr']);
});

test('日本語なし・日本語のみの版でも実在する言語を表示する', () => {
  assert.deepEqual(page({ codes: ['en', 'fr'] }).visible(), ['language-en']);
  assert.deepEqual(page({ codes: ['ja'] }).visible(), ['language-ja']);
});

test('存在しない言語のURLは既定の言語へ正規化する', () => {
  const p = page({ hash: '#language-missing' });
  assert.equal(p.location.hash, '#language-ja');
  assert.deepEqual(p.visible(), ['language-ja']);
});

test('初期化失敗時はすべての一覧とリンクを残す', () => {
  const p = page({ failHistory: true, hash: '#language-missing' });
  assert.deepEqual(p.visible(), ['language-ja', 'language-en', 'language-fr']);
  assert.equal(p.control.hidden, true);
  assert.equal(p.navigation.hidden, false);
});

test('HTMLの不整合時は一部の言語だけを隠さない', () => {
  for (const sectionCodes of [['ja', 'en'], ['ja', 'ja', 'fr']]) {
    const p = page({ sectionCodes });
    assert.equal(p.sections.some(section => section.hidden), false);
    assert.equal(p.control.hidden, true);
    assert.equal(p.navigation.hidden, false);
  }
});
