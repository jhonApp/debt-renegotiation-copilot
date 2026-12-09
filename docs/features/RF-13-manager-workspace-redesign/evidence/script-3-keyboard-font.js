async page => {
const EV = 'docs/features/RF-13-manager-workspace-redesign/evidence';
const BASE = 'http://localhost:5188';
const MSG1 = 'Quero diminuir a parcela, consigo pagar 1200 por mes.';
const MSG2 = 'Quero renegociar minha divida.';
const MSG3 = 'Minha renda e 8000 por mes e consigo pagar 1200 de parcela.';
const results = [];
const note = (k, v) => results.push({ k, v });
const measure = () => page.evaluate(() => {
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const parse = (s) => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const bgOf = (el) => { for (let e = el; e; e = e.parentElement) { const c = parse(getComputedStyle(e).backgroundColor); if (c && c[3] > 0.99) return c; } return [255, 255, 255, 1]; };
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode()) {
    const n = walker.currentNode; const t = n.textContent.trim(); if (!t) continue;
    const el = n.parentElement; if (seen.has(el)) continue; seen.add(el);
    const r = el.getBoundingClientRect(); if (r.width <= 2 || r.height <= 2) continue;
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (el.closest('[aria-hidden="true"]') && !el.closest('svg')) { /* decorative text still measured */ }
    const fg = parse(el instanceof SVGElement ? cs.fill : cs.color); if (!fg) continue;
    const bg = bgOf(el);
    const a = fg[3]; const mix = [0, 1, 2].map((i) => fg[i] * a + bg[i] * (1 - a));
    const l1 = lum(mix), l2 = lum(bg); const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    const disabled = !!el.closest('button:disabled,[disabled]');
    out.push({ text: t.slice(0, 30), cls: el.className && el.className.baseVal === undefined ? el.className : '', fg: mix.map(Math.round).join(','), bg: bg.slice(0, 3).join(','), ratio: Math.round(ratio * 100) / 100, disabled, size: cs.fontSize });
  }
  const fails = out.filter((o) => o.ratio < 4.5 && !o.disabled);
  const orangeText = out.filter((o) => o.fg === '255,106,19');
  const lay = (sel) => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; };
  const cols = getComputedStyle(document.querySelector('.layout')).gridTemplateColumns;
  return { n: out.length, min: Math.min(...out.map((o) => o.ratio)), fails, orangeText, cols,
    docW: document.documentElement.scrollWidth, winW: window.innerWidth,
    boxes: { left: lay('.col-left'), centre: lay('.col-centre'), right: lay('.col-right'), footer: lay('.footer'), conversation: lay('[data-testid=conversation]'), review: lay('[data-testid=review]'), readiness: lay('[data-testid=readiness]'), evidence: lay('[data-testid=evidence]'), topics: lay('[data-testid=topics]'), scenarios: lay('[data-testid=scenarios]'), debug: lay('[data-testid=debug]') } };
});
const frame = async (name) => {
  const rec = {};
  for (const [w, h] of [[1440, 900], [1024, 768]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.waitForTimeout(250);
    await page.screenshot({ path: `${EV}/${name}-${w}.png`, fullPage: true });
    const m = await measure();
    rec[w] = { cols: m.cols, docW: m.docW, winW: m.winW, minContrast: m.min, fails: m.fails, orangeText: m.orangeText, boxes: m.boxes, n: m.n };
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  note('frame:' + name, rec);
};
const pick = async (label, text) => { await page.locator('select').nth(label === 'Gerente' ? 0 : 1).selectOption({ label: text }); };
const send = async (text) => { const i = page.getByLabel('Mensagem'); await i.click(); await i.fill(text); await page.getByRole('button', { name: 'Enviar' }).click(); };
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(BASE); await page.getByText('API disponível').waitFor();
  await pick('Gerente', 'Gerente Exemplo Um'); await pick('Cliente', 'Ana Exemplo Souza');
  const stops = [];
  await page.locator('body').click({ position: { x: 5, y: 5 } });
  for (let i = 0; i < 14; i++) {
    await page.keyboard.press('Tab');
    stops.push(await page.evaluate(() => { const e = document.activeElement; const cs = getComputedStyle(e); return { tag: e.tagName, label: (e.getAttribute('aria-label') || e.innerText || e.id || '').slice(0, 24).replace(/\n/g, ' '), outline: cs.outlineWidth + ' ' + cs.outlineStyle + ' ' + cs.outlineColor }; }));
  }
  note('V8-tab-stops', stops);
  // keyboard-only flow: type a message, Enter submits; result announced in live region
  await page.getByLabel('Mensagem').focus();
  await page.keyboard.type(MSG1); await page.keyboard.press('Enter');
  await page.getByTestId('readiness-status').waitFor(); await page.waitForTimeout(300);
  note('V8-live-region', await page.getByTestId('live-region').innerText());
  // Tab to a scenario radio and the register button with the keyboard
  note('V8-focus-ring-primary', await page.evaluate(() => { const b = document.querySelector('button.primary:not(:disabled)'); b.focus(); const cs = getComputedStyle(b); return { outline: cs.outlineWidth + ' ' + cs.outlineStyle + ' ' + cs.outlineColor, bg: cs.backgroundColor, color: cs.color }; }));
  // reduced motion
  await page.emulateMedia({ reducedMotion: 'reduce' });
  note('reduced-motion', await page.evaluate(() => { const s = document.createElement('div'); s.className = 'skeleton'; document.body.appendChild(s); const a = getComputedStyle(s).animationName; s.remove(); return a; }));
  // font blocked
  await page.route('**/fonts/**', (r) => r.abort());
  await page.goto(BASE); await page.getByText('API disponível').waitFor(); await page.waitForTimeout(500);
  note('font-blocked', await page.evaluate(() => ({ docW: document.documentElement.scrollWidth, winW: innerWidth, loaded: [...document.fonts].filter((f) => f.status === 'loaded').length })));
  await page.screenshot({ path: `${EV}/12-extra-fonte-bloqueada-1440.png`, fullPage: true });
  await page.unroute('**/fonts/**');
  return JSON.stringify(results, null, 1);
}
