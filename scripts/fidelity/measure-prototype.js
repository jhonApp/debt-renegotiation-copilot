async page => {
  // Measures the archived prototype (docs/design/manager-workspace) for one frame at both widths.
  // run.mjs replaces the three markers below before handing the file to `playwright-cli run-code`.
  const MAP = /*MAP*/null;
  const FRAME = /*FRAME*/null;
  const CORE = /*CORE*/null;
  const SHOT = /*SHOT*/null;
  const BASE = /*PROTO_BASE*/null;
  const TABS = { vazio: 1, carregando: 2, ready: 3, notready: 4, unsupported: 5, erro: 6, timeout: 7, negado: 8, debug: 9, conflito: 3, digitando: 1, "cabecalho-1024": 3 };
  const tabButton = (n) => page.getByRole("button", { name: new RegExp("^" + n + " · ") });
  const result = { side: "prototype", frame: FRAME, widths: {} };
  await page.setViewportSize({ width: MAP.viewports.prototype[1440][0], height: MAP.viewports.prototype[1440][1] });
  await page.goto(BASE + "/Manager%20Workspace.dc.html");
  await tabButton(1).waitFor({ timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  for (const width of [1440, 1024]) {
    if (FRAME === "cabecalho-1024" && width !== 1024) continue;
    const [vw, vh] = MAP.viewports.prototype[width];
    await page.setViewportSize({ width: vw, height: vh });
    await page.getByRole("button", { name: width === 1440 ? "Desktop 1440" : "Tablet 1024" }).click();
    await tabButton(TABS[FRAME]).click();
    if (FRAME === "conflito") {
      const off = page.getByRole("button", { name: /^Conflito de renda: desligado/ });
      if (await off.count()) await off.click();
    }
    if (FRAME === "digitando") await page.locator("#mw-msg").fill("O cliente quer quitar a parcela pagando 1200 por mes.");
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(500);
    const rows = MAP.rows.filter((r) => r.frames.includes(FRAME) && (r.widths ?? [1440, 1024]).includes(width) && r.p);
    result.widths[width] = await page.evaluate(CORE, { rows, side: "prototype" });
    await page.screenshot({ path: `${SHOT}/prototype-${FRAME}-${width}.png`, fullPage: true });
  }
  return result;
}
