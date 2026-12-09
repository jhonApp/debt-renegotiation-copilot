async page => {
  // Measures the product build (vite preview) for one frame at both widths. The API is answered by page.route
  // from the repository fixtures (no API, database or model); hypotheses and the conflict are derived stubs.
  const MAP = /*MAP*/null;
  const FRAME = /*FRAME*/null;
  const CORE = /*CORE*/null;
  const FIX = /*FIX*/null;
  const SHOT = /*SHOT*/null;
  const BASE = /*PRODUCT_BASE*/null;
  const API = "http://127.0.0.1:9";
  const MSG = "Quero diminuir a parcela, consigo pagar 1200 por mes.";
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const readyBody = () => {
    const f = clone(FIX.scenario1_ready);
    f.body.evidence.hypotheses = [
      { statement: "A mensagem diz 'quitar a parcela pagando 1200 por mes'; 'quitar' aponta para quitacao, mas 'parcela' pode indicar reducao do valor da parcela.", evidence_refs: ["msg-1"] },
      { statement: "O valor de 1200 por mes pode ser a capacidade total de pagamento ou apenas o valor desejado para a parcela.", evidence_refs: ["msg-1", "doc-002"] },
    ];
    return f;
  };
  const replyFor = (frame) => {
    if (frame === "notready") return FIX.scenario2_missing_capacity;
    if (frame === "unsupported") return FIX.scenario5_unsupported;
    if (frame === "erro") return FIX.error_internal;
    if (frame === "negado") return FIX.scenario7_forbidden;
    if (frame === "conflito") {
      const f = readyBody();
      f.body.evidence.conflicts = [{ field: "declared_monthly_income", sources: ["conversation:msg-1", "mcp"], blocking: true }];
      return f;
    }
    return readyBody();
  };
  const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "GET,POST,OPTIONS", "access-control-expose-headers": "X-Trace-Id" };
  const answer = (route, fx) => {
    const headers = { ...cors };
    if (fx.trace_id_header) headers["X-Trace-Id"] = fx.trace_id_header;
    return route.fulfill({ status: fx.status, headers, contentType: "application/json; charset=utf-8", body: JSON.stringify(fx.body) });
  };
  const external = [];
  const consoleErrors = [];
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (!["127.0.0.1", "localhost"].includes(u.hostname) && u.protocol.startsWith("http")) external.push(r.url());
  });
  page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text().slice(0, 160)); });
  const result = { side: "product", frame: FRAME, widths: {} };
  const holdReply = FRAME === "carregando" || FRAME === "timeout";
  for (const width of [1440, 1024]) {
    if (FRAME === "cabecalho-1024" && width !== 1024) continue;
    const [vw, vh] = MAP.viewports.product[width];
    await page.unrouteAll({ behavior: "ignoreErrors" });
    await page.setViewportSize({ width: vw, height: vh });
    await page.route(API + "/**", async (route) => {
      const req = route.request();
      const path = new URL(req.url()).pathname;
      if (req.method() === "OPTIONS") return route.fulfill({ status: 204, headers: cors });
      if (path === "/healthz") return answer(route, FIX.health_ok);
      if (path === "/messages") {
        if (holdReply) return new Promise(() => {});
        return answer(route, replyFor(FRAME));
      }
      if (path.startsWith("/debug/runs/")) return answer(route, FIX.debug_run);
      if (path === "/debug/runs") return answer(route, FIX.debug_runs);
      if (path === "/debug/metrics") return answer(route, FIX.debug_metrics);
      return route.fulfill({ status: 404, headers: cors, contentType: "application/json", body: "{}" });
    });
    if (FRAME === "timeout") await page.clock.install();
    await page.goto(BASE + "/");
    await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
    await page.goto(BASE + "/");
    await page.getByText(/API dispon/).first().waitFor({ timeout: 20000 });
    await page.evaluate(() => document.fonts.ready);
    const send = async (text) => {
      await page.getByLabel("Mensagem").fill(text);
      await page.getByRole("button", { name: "Enviar" }).click();
    };
    if (FRAME === "cabecalho-1024") {
      await page.locator("select").nth(0).selectOption("mgr-002");
      await page.locator("select").nth(1).selectOption("cus-005");
    }
    if (FRAME === "digitando") await page.getByLabel("Mensagem").fill("O cliente quer quitar a parcela pagando 1200 por mes.");
    if (["ready", "notready", "unsupported", "erro", "negado", "debug", "conflito"].includes(FRAME)) {
      await send(MSG);
      if (FRAME === "erro" || FRAME === "negado") await page.getByTestId("error-banner").waitFor({ timeout: 15000 });
      else await page.getByTestId("readiness-status").waitFor({ timeout: 15000 });
    }
    if (FRAME === "carregando") {
      await send(MSG);
      await page.waitForTimeout(600);
    }
    if (FRAME === "timeout") {
      await send(MSG);
      await page.waitForTimeout(300);
      await page.clock.runFor(60000);
      await page.getByTestId("error-banner").waitFor({ timeout: 15000 });
    }
    if (FRAME === "debug") {
      await page.getByRole("checkbox", { name: "Depuração" }).check({ force: true });
      await page.getByTestId("event-row").first().waitFor({ timeout: 15000 }).catch(() => {});
    }
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(500);
    const rows = MAP.rows.filter((r) => r.frames.includes(FRAME) && (r.widths ?? [1440, 1024]).includes(width) && r.w && r.id !== "H-12");
    const rec = await page.evaluate(CORE, { rows, side: "product" });
    await page.screenshot({ path: `${SHOT}/product-${FRAME}-${width}.png`, fullPage: true });
    if (FRAME === "cabecalho-1024") {
      await page.locator("select").nth(0).selectOption("__other__");
      await page.locator('input[type="text"]').fill("manager-with-a-very-long-identifier-0123456789-0123456789-0123456789");
      const extra = await page.evaluate(CORE, { rows: MAP.rows.filter((r) => r.id === "H-12"), side: "product" });
      Object.assign(rec.rows, extra.rows);
    }
    rec.external = external.slice();
    rec.consoleErrors = consoleErrors.slice();
    result.widths[width] = rec;
  }
  await page.unrouteAll({ behavior: "ignoreErrors" });
  return result;
}
