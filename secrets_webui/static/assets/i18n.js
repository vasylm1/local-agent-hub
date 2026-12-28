/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Interface languages. Texts live in i18n/<code>.json; English fills any gap. */
(function () {
  const LANGS = { en: 'English', de: 'Deutsch', zh: '简体中文', uk: 'Українська', pl: 'Polski', fr: 'Français', es: 'Español' };
  let texts = {}, english = {}, plural = new Intl.PluralRules('en');

  function pick() {
    let saved = null;
    try { saved = localStorage.getItem('lang'); } catch (e) {}
    return [saved, ...(navigator.languages || [])].map(l => String(l || '').slice(0, 2).toLowerCase()).find(l => l in LANGS) || 'en';
  }
  async function load(code) {
    const res = await fetch(`/assets/i18n/${code}.json`);
    return res.ok ? res.json() : {};
  }
  /* t('key', { n: 3 }): a text with plural forms picks one by n. */
  window.t = function (key, vars = {}) {
    let text = texts[key] ?? english[key] ?? key;
    if (typeof text === 'object') text = text[plural.select(vars.n)] ?? text.other;
    return text.replace(/\{(\w+)\}/g, (all, name) => name in vars ? String(vars[name]) : all);
  };
  function translatePage() {
    document.querySelectorAll('[data-i18n]').forEach(n => { n.textContent = t(n.dataset.i18n); });
    for (const attr of ['placeholder', 'aria-label', 'title']) {
      document.querySelectorAll(`[data-i18n-${attr}]`).forEach(n => n.setAttribute(attr, t(n.getAttribute(`data-i18n-${attr}`))));
    }
  }
  function fillPicker(code) {
    const select = document.getElementById('langSelect');
    for (const [id, name] of Object.entries(LANGS)) select.add(new Option(name, id, id === code, id === code));
    select.onchange = () => { try { localStorage.setItem('lang', select.value); } catch (e) {} location.reload(); };
  }
  const dom = new Promise(done => document.addEventListener('DOMContentLoaded', done));
  const code = pick();
  document.documentElement.lang = code === 'zh' ? 'zh-Hans' : code;
  window.i18n = {
    code,
    ready: Promise.all([load('en'), code === 'en' ? {} : load(code).catch(() => ({})), dom]).then(([en, own]) => {
      english = en; texts = own; plural = new Intl.PluralRules(code);
      translatePage(); fillPicker(code);
    }),
  };
})();
