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
  const consoleErrors = []; const reqs = [];
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  page.on('pageerror', (e) => consoleErrors.push('pageerror ' + e.message));
  page.on('request', (r) => reqs.push(r.url()));
  const fontResp = [];
  page.on('response', (r) => { if (r.url().includes('/fonts/')) fontResp.push(r.url().split('/').pop() + ' ' + r.status()); });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(BASE);
  await page.getByText('API disponível').waitFor({ timeout: 15000 });
  await page.evaluate(() => document.fonts.ready);
  // V1
  note('V1', await page.evaluate(() => ({ disclaimer: document.body.innerText.includes('Valores fictícios, não são ofertas'), auth: document.body.innerText.includes('Autenticação simulada (POC): não é login real'),
    manager: document.querySelector('select').selectedOptions[0].text, customer: document.querySelectorAll('select')[1].selectedOptions[0].text, h1: document.querySelector('h1').textContent })));
  // V2
  note('V2', await page.evaluate(async () => { const loaded = [...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family + ' ' + f.style); return { loaded, ffBody: getComputedStyle(document.body).fontFamily, check: document.fonts.check('16px "Hanken Grotesk"'), checkItalic: document.fonts.check('italic 300 16px "Hanken Grotesk"') }; }));
  note('V2-fontResponses', fontResp);
  // V3
  note('V3', await page.evaluate(() => {
    const root = getComputedStyle(document.documentElement); const g = (n) => root.getPropertyValue(n).trim();
    const tok = { orange: g('--c-orange'), offwhite: g('--c-offwhite'), graphite: g('--c-graphite'), lightGrey: g('--c-light-grey'), blue: g('--c-blue'), rPanel: g('--r-panel'), rPill: g('--r-pill'), muted: g('--c-muted') };
    const send = [...document.querySelectorAll('button.primary')][0];
    const panel = document.querySelector('.panel');
    return { tok, panelRadius: getComputedStyle(panel).borderRadius, panelBg: getComputedStyle(panel).backgroundColor, h2: getComputedStyle(panel.querySelector('h2')).textTransform + ' ' + getComputedStyle(panel.querySelector('h2')).letterSpacing + ' ' + getComputedStyle(panel.querySelector('h2')).fontSize, sendBg: send && getComputedStyle(send).backgroundColor, sendColor: send && getComputedStyle(send).color, h1Size: getComputedStyle(document.querySelector('h1')).fontSize + ' ' + getComputedStyle(document.querySelector('h1')).fontWeight, bodyBgImg: getComputedStyle(document.body).backgroundSize };
  }));
  await frame('01-vazio');
  // READY
  await pick('Cliente', 'Ana Exemplo Souza'); await send(MSG1);
  await page.getByTestId('readiness-status').waitFor(); await page.getByTestId('scenario').first().waitFor();
  await page.waitForTimeout(500);
  await frame('03-ready');
  note('ready-dom', await page.evaluate(() => ({ chip: document.querySelector('[data-testid=readiness-status]').innerText, callout: document.querySelector('.callout')?.innerText, donut: document.querySelector('.donut')?.getAttribute('aria-label'), donutText: document.querySelector('.donut')?.textContent.trim(), rules: [...document.querySelectorAll('.rule-pill')].map((e) => e.innerText.replace(/\n/g, ' ')), scen: [...document.querySelectorAll('[data-testid=scenario]')].map((e) => ({ bar: !!e.querySelector('.capbar'), fill: e.querySelector('.capbar-fill')?.style.width, mark: e.querySelector('.capbar-mark')?.style.left, badge: e.querySelector('.badge').innerText, text: e.innerText.replace(/\n/g, ' | ') })), topicsInsideCentre: !!document.querySelector('.col-centre [data-testid=topics]'), disclaimerInScen: document.querySelector('[data-testid=scenarios]').innerText.includes('Valores fictícios, não são ofertas') })));
  // debug
  await page.locator('input[type=checkbox]').check();
  await page.getByTestId('timeline').waitFor(); await page.waitForTimeout(400);
  await frame('09-depuracao');
  note('debug-dom', await page.evaluate(() => ({ bars: [...document.querySelectorAll('[data-testid=event-row]')].map((r) => r.children[1].innerText + ' ' + (r.querySelector('.tl-bar')?.className.split(' ')[1]) + ' ' + r.querySelector('.tl-bar').style.left + '/' + r.querySelector('.tl-bar').style.width + ' | ' + r.children[5].innerText + ' | tok ' + r.children[6].innerText + ' | cost ' + r.children[7].innerText) })));
  await page.locator('input[type=checkbox]').uncheck();
  // NOT_READY
  await pick('Cliente', 'Bruno Teste Lima'); await send(MSG2);
  await page.getByTestId('readiness-status').waitFor(); await page.getByText('Pergunta sugerida').first().waitFor(); await page.waitForTimeout(400);
  await frame('04-not-ready');
  note('notready-dom', await page.evaluate(() => ({ chip: document.querySelector('[data-testid=readiness-status]').innerText, donut: document.querySelector('.donut')?.getAttribute('aria-label'), topicsInCentre: !!document.querySelector('.col-centre [data-testid=topics] .topic'), scenarios: document.querySelector('[data-testid=scenarios]').innerText.replace(/\n/g, ' | ') })));
  // UNSUPPORTED
  await pick('Cliente', 'Elisa Ficticia Prado'); await send(MSG1);
  await page.getByTestId('human-referral').waitFor(); await page.waitForTimeout(400);
  await frame('05-unsupported');
  note('unsupported-dom', await page.evaluate(() => ({ chip: document.querySelector('[data-testid=readiness-status]').innerText, donut: !!document.querySelector('.donut'), bars: document.querySelectorAll('.capbar').length, scenarios: document.querySelector('[data-testid=scenarios]').innerText.replace(/\n/g, ' | ') })));
  // conflict
  await pick('Cliente', 'Carla Modelo Alves'); await send(MSG3);
  await page.getByTestId('readiness-status').waitFor(); await page.locator('[data-kind=conflict]').first().waitFor(); await page.waitForTimeout(400);
  await frame('10-extra-conflito-renda');
  note('conflict-dom', await page.evaluate(() => [...document.querySelectorAll('[data-kind]')].map((e) => e.dataset.kind + ': ' + e.innerText.replace(/\n/g, ' | ').slice(0, 120))));
  // stale
  await pick('Cliente', 'Diego Amostra Reis'); await send(MSG1);
  await page.getByTestId('readiness-status').waitFor(); await page.getByText('o sistema consulta de novo na próxima mensagem').waitFor(); await page.waitForTimeout(400);
  await frame('11-extra-saldo-desatualizado');
  note('console', consoleErrors);
  const origins = [...new Set(reqs.map((u) => new URL(u).origin))];
  note('origins', origins);
  return JSON.stringify(results, null, 1);
}
