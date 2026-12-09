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
  const consoleErrors = [];
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(BASE); await page.getByText('API disponível').waitFor();
  // carregando: hold the reply
  let release; const gate = new Promise((r) => { release = r; });
  await page.route('**/messages', async (route) => { await gate; await route.continue(); });
  await pick('Cliente', 'Ana Exemplo Souza'); await send(MSG1);
  await page.getByText('Enviando').waitFor(); await page.waitForTimeout(400);
  await frame('02-carregando');
  note('loading-dom', await page.evaluate(() => ({ busy: [...document.querySelectorAll('[aria-busy=true]')].length, skeletons: document.querySelectorAll('.skeleton').length, disclaimer: document.body.innerText.includes('Valores fictícios, não são ofertas') })));
  release(); await page.getByTestId('readiness-status').waitFor(); await page.unroute('**/messages');
  // erro de API
  await page.route('**/messages', (route) => route.abort('failed'));
  await send(MSG1);
  await page.getByTestId('error-banner').waitFor(); await page.waitForTimeout(400);
  await frame('06-erro-de-api');
  note('apierr-dom', await page.evaluate(() => ({ banner: document.querySelector('[data-testid=error-banner]').innerText.replace(/\n/g, ' | '), retry: !!([...document.querySelectorAll('button')].find((b) => b.innerText.includes('Tentar novamente'))), role: document.querySelector('[data-testid=error-banner]').getAttribute('role') })));
  await page.unroute('**/messages');
  // acesso negado: mgr-002 on cus-001
  await pick('Gerente', 'Gerente Exemplo Dois'); await pick('Cliente', 'Ana Exemplo Souza'); await send(MSG1);
  await page.getByTestId('error-banner').waitFor(); await page.waitForTimeout(400);
  await frame('08-acesso-negado');
  note('denied-dom', await page.evaluate(() => ({ banner: document.querySelector('[data-testid=error-banner]').innerText.replace(/\n/g, ' | '), retry: !!([...document.querySelectorAll('button')].find((b) => b.innerText.includes('Tentar novamente'))), readiness: !!document.querySelector('[data-testid=readiness-status]'), scen: document.querySelectorAll('[data-testid=scenario]').length })));
  // tempo esgotado: real 60 s wait with the reply held
  await page.goto(BASE); await page.getByText('API disponível').waitFor();
  await page.route('**/messages', async (route) => { await new Promise((r) => setTimeout(r, 70000)); try { await route.abort(); } catch (e) {} });
  await send(MSG1);
  await page.getByTestId('error-banner').waitFor({ timeout: 75000 }); await page.waitForTimeout(400);
  await frame('07-tempo-esgotado');
  note('timeout-dom', await page.evaluate(() => document.querySelector('[data-testid=error-banner]').innerText.replace(/\n/g, ' | ')));
  await page.unroute('**/messages');
  note('console', consoleErrors);
  return JSON.stringify(results, null, 1);
}
