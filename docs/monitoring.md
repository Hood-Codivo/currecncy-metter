# Local forward monitoring — OHLC pressure v2

Activated November 26, 2026. User selected a refresh every three hours with a daily local report.

## Schedule and operating requirements

A systemd user timer runs at **00:00, 03:00, 06:00, 09:00, 12:00, 15:00, 18:00 and 21:00 Africa/Lagos**. An initial collection was started immediately on activation. A batch requests 96 completed/recent M15 candles per pair, paced at least 15.5 seconds apart. Eight scheduled baskets require 224 requests/day, within the meter's 280-request local cap; the shared provider account may impose additional limits. Manual refreshes use the same cap and cooldown.

This is local automation, not a hosted service or a promise of chat notifications. The computer and systemd user manager must be running, with internet access for collection. The timer is persistent: after downtime it schedules a catch-up invocation, not one invocation for every missed interval. Fetch coverage is roughly the latest 24 hours; a long outage can leave gaps. Do not move the project while these absolute-path units are installed.

Unit source files are in `ops/systemd/`. The active timer is `currency-meter-monitor.timer`; its oneshot worker is `currency-meter-monitor.service`. The worker has a 25-minute timeout. A cross-process SQLite refresh lease, cooldown and request budget coordinate scheduled and dashboard collection. A crashed collection lease expires after 30 minutes. Failed baskets never replace the last complete market snapshot.

## Frozen forward trial

The trial began **November 26, 2026 at 22:23:33 Lagos time** (21:23:33 UTC), with a $10,000 paper account. Historical v1/v2 backtest trades are excluded.

`monitoring/protocol.json` freezes model identity, parameters, source-code hash and start time. The account uses v2 defaults: four-bar smoothing, two-close confirmation, 10-point candidate gap, eight-bar maximum hold, 25% equity exposure, two bps round-trip spread and 0.5 bps slippage per side. Prior prices may warm up smoothing/oscillators, but entries and confirmation counts start after the trial begins.

The monitor stops if the model code, specification or frozen settings change. It never silently resets the trial. Future research changes need a deliberately separate trial; preserve the existing records before starting one.

First-seen candles are retained separately in `monitoring/candles.sqlite3`; later provider revisions do not overwrite them. Each collection recomputes the causal paper account using newly available data. This is **delayed prospective paper replay**, not contemporaneous broker fills or intrabar monitoring. Newly supplied missing candles can change reconstructed results; reports are not immutable live execution receipts. Account simulation halts when an open position cannot be valued through missing history.

## Reports

- `monitoring/latest.json`: latest collection status, saved candle timestamp, forward observation count and cumulative account/trades/equity curve.
- `monitoring/daily/YYYY-MM-DD.md`: readable daily report in Lagos time.
- `monitoring/daily/YYYY-MM-DD.json`: equivalent structured daily metrics.
- `monitoring/checks.jsonl`: append-only check/status journal.
- `monitoring/protocol.json`: frozen baseline and assumptions.
- `monitoring/last-error.json`: a recorded protocol failure, if one occurs; its timestamp matters because it may be historical.

Today's report is provisional and refreshed after each collection. Prior-day reports are updated when subsequent observations provide day-end coverage. End-of-day valuation includes the candle closing at midnight; trades are grouped by their exit timestamps. Daily equity change includes unrealized P&L and estimated closing costs and may differ from realized trade P&L. No-observation days have unavailable performance, not a claimed successful zero-return result.

Reports track trade count, realized P&L, equity, drawdown, open exposure and collection/account errors. Costs remain assumptions. The local monitoring directory is ignored by Git.

## Inspect or manage

From `currency-meter/`:

```bash
systemctl --user list-timers currency-meter-monitor.timer
systemctl --user status currency-meter-monitor.service
journalctl --user -u currency-meter-monitor.service -n 30 --no-pager

# Recalculate reports from already saved prices; no provider requests:
.venv/bin/python scripts/monitor.py

# Request an extra paced collection, respecting cooldown/budget:
systemctl --user start currency-meter-monitor.service

# Pause future scheduled refreshes:
systemctl --user stop currency-meter-monitor.timer

# Disable future scheduled refreshes across restarts:
systemctl --user disable --now currency-meter-monitor.timer

# Enable/resume:
systemctl --user enable --now currency-meter-monitor.timer
```

Stopping the timer does not interrupt a collection already in progress. An explicitly requested cancellation can stop its service separately. No messages, orders or trading-account actions are sent by this monitor.

Validation: 51 backend tests passed before activation, covering forward-only results, immutable first-seen candles, model-change blocking, idempotent initialization, error reporting and cross-process refresh locking, plus prior model/account tests.
