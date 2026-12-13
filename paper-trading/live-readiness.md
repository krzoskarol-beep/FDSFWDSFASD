# Live readiness — BLOCKED
This repository remains paper-only. The historical v1 expectation is not evidence of profitability of the frozen parameters.
Before any live release:
- Run the full regression suite, including gap fills, partial fills, data staleness and session boundaries.
- Independently reproduce frozen v1 on point-in-time data including delisted securities, corporate actions and timestamped FX.
- Compare out-of-sample net returns with exposure-matched benchmarks; account for multiple testing and stress costs.
- Replace retrospective forward replay with an append-only timestamped order/fill ledger and durable state across runs.
- Implement broker-specific sandbox adapter, idempotent client order IDs, order reconciliation, position reconciliation, exchange calendars, bounded order sizing, kill switch, stale quote rejection, restart recovery and explicit human authorization.
- Verify paper/shadow execution against broker records; demonstrate no duplicate orders and fail-closed behavior under disconnects.
- Independently review risk limits and live account constraints. No real orders until all gates pass.
Current changes address causal ORB execution and missing-universe coverage only. No broker integration or deployment authorization is provided.
