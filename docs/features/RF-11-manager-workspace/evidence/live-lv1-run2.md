# RF-11 live check LV-1, run 2 (AC-19), with the 60 s client timeout

- Date: 2026-12-09
- Commit it ran against: 1658495 (code identical to 04d8f64; `REQUEST_TIMEOUT_MS` = 60 000)
- Model: `deepseek/deepseek-v4.1-flash-1017` via OpenRouter (real entry `app.main`, key only in the process environment)
- Stack: own database `agente_itau_claude_rf11_live2` (dropped), own MCP container (8094, removed), own API (8014), `vite preview` build (5187), headless Chromium 1280 px via playwright-cli. All processes stopped.
- Cost: about US$0.005 (estimated: 8 runs, 10 model calls, 14.6k input and 6.8k output tokens from the debug metrics; per-call `cost_usd` seen 0.0003 to 0.0008). Cap US$0.30 respected.
- Result: **PASS**, with the caveat on the key question below.
- Browser console errors: **0** (checked after the first send and after every later send).

| Step | Result |
|---|---|
| L1 | Health line "API disponível · Base de conhecimento pronta"; no "Modelo de linguagem não configurado"; no CORS error. PASS |
| L2 | First send of the scenario 1 message succeeded at the first attempt, no retry, no timeout state: READY (simulação), facts with the "Fato" label (capacidade R$ 1.200,00), scenario A 12 months "não cabe" and scenario B 24 months "cabe", disclaimer in the panel. PASS |
| L3 | Debug on: two `llm.call` (analyzer) events with `input_tokens` 1534 and 1529, `output_tokens` 530 and 704, `cost_usd` 0.00029762 and 0.00075757 (attempt 2 was a model-level retry). PASS |
| L4 | Follow-up (`E se eu pudesse pagar um pouco mais, uns 1500 por mes?`) rendered a second READY run; summed cost far below US$0.30. PASS |
| L5 | Console error count 0. PASS |

## Key question: a run longer than 15 s

- First send (L2): the server run took about 13 to 14 s (sum of the timeline: `node.context_intelligence` 12.2 s with LLM calls of 4.0 s and 6.7 s, plus MCP calls). **This is under 15 s, so the first send alone did not exercise the fix** (the old 15 s timeout would have just passed; run 1 had 17.7 s).
- To get a slow run I sent more messages (about US$0.004 extra). Seven further runs: most took 5 to 12 s wall, but the 4th message of the conversation (`Posso pagar ate 1800 por mes se for preciso quitar mais rapido.`) took **18.0 s** wall from click to the API response. It rendered READY at the first attempt, with no timeout state, no retry button and 0 console errors. With the old 15 s timeout this request would have been aborted, so the fix was exercised on that follow-up (not on a first send).
- Four more fresh conversations (first sends in a new session) took 6 to 12 s, so no first send above 15 s was obtained in this round. The claim supported is: a real run of 18 s completes in the UI without a retry and without console errors; a first send above 15 s was not observed.
