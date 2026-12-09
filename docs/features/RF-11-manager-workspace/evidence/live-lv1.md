# RF-11 live check LV-1 (AC-19)

- Date: 2026-12-09
- Commit it ran against: fa197fd (branch feat/RF-11-manager-workspace)
- Model: `deepseek/deepseek-v4.1-flash-1017` via OpenRouter (real entry `app.main`, key only in the process environment)
- Stack: own database `agente_itau_claude_rf11_live` (dropped afterwards), own MCP container (port 8092), own API (8012), web build served by `vite preview` (5185), headless Chromium 1280 px via playwright-cli. All processes stopped.
- Cost (sum of `llm.call` `cost_usd` in the debug timeline / API log): about US$0.0023 over 4 model calls (about 4.7k input and 3.1k output tokens). Cap US$0.30 respected.
- Result: **PASS with one finding** (see L2).

| Step | Result |
|---|---|
| L1 | Health line "API disponível · Base de conhecimento pronta"; no "Modelo de linguagem não configurado". Page loaded from the web origin, no CORS error. PASS |
| L2 | Message 1 (`Quero diminuir a parcela, consigo pagar 1200 por mes.`). **First attempt failed in the UI**: the API run took 17.7 s (the model's first call needed an attempt 2, 4.6 s + 10.0 s), longer than the web client's `REQUEST_TIMEOUT_MS` of 15 s, so the browser aborted and showed "A API demorou demais para responder" with a retry button (1 console error, `api error: TIMEOUT`). After "Tentar novamente": status READY, route simulation, facts with the "Fato" label (capacidade R$ 1.200,00; objetivo REDUCE_INSTALLMENT), scenario A (12 months, R$ 1.650,00, "não cabe") and scenario B (24 months, R$ 975,00, "cabe"), disclaimer in the panel. PASS after retry |
| L3 | Debug toggle on: timeline contains `llm.call` (analyzer) with `input_tokens=1534 output_tokens=953 cost_usd=0.00043721` and the model name. PASS |
| L4 | Follow-up (`E se eu pudesse pagar um pouco mais, uns 1500 por mes?`): a second READY run rendered, 5.8 s model call. Summed cost greater than zero and far below US$0.30. PASS |
| L5 | Console: 1 error in total, the L2 timeout above; no other error, no CORS error. Strictly, "no error" is not met because of that timeout |

## Finding to track

With a real model the analyzer can exceed the web client's 15 s request timeout (observed 17.7 s for a run with a retried model call), so the first send can show the timeout state even though the server finishes the run. The retry button recovers it. Consider raising `REQUEST_TIMEOUT_MS` for `POST /messages` to cover `LLM_TIMEOUT_S` times retries. No code was changed in this check.
