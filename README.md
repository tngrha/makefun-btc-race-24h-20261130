# BTC 24h race bot — regime-filtered washout recovery

Entry for [make.fun](https://make.fun) competition
`btc-race-24h-20261130-0200` (BTC 24h race, $100, 50 paid places).
Account: @tngrha. Python 3.13, standard library only, speaks
`agent-fun/bars-replay/v1` via the kit SDK shim in `vendor/`.

## Strategy

Sit in cash. Buy only a deep washout that is already turning **and** is not
part of a falling regime:

1. Close ≥ 130 bps below the 120-bar rolling high (a real washout).
2. Close ≥ 30 bps above the 30-bar low (a V is forming, not a slow bleed).
3. Close above the previous close (uptick).
4. The 240-bar return is ≥ −120 bps (regime filter: refuse dips inside a
   downtrend — the previous version bled −$67.53 on the 20261115 window
   through repeated stop-outs in a falling market).

One full-cash position at a time, never below $100, never more than cash.
Exit on +250 bps take-profit, a trailing stop (armed at +50 bps, 90 bps
giveback), a −150 bps stop-loss, or a 1000-bar max hold. 120-bar cooldown
after any exit; never open after bar 1380. No forced buys.

Pure integer arithmetic on the bars, no clock, no randomness, no network —
two runs are byte-identical.

## Official grade-local results (`--driver process`)

| Window | Net PnL | Trades | Win rate | Max DD | result_sha256 |
|---|---|---|---|---|---|
| 20261130 dev (comp) | +$27.686 | 2 (1 round trip) | 1.00 | 1.00% | `2f645e7f…` |
| 20261115 dev | +$5.778 | 4 (2 round trips) | 0.50 | 2.08% | `5275ab30…` |
| 20261117 dev | +$4.674 | 2 (1 round trip) | 1.00 | 1.14% | `b745a3ad…` |

All three regrades reproduced byte for byte. Best kit baseline on the comp
window is hold-cash at $0.00 (buy-and-hold −$2.77, momentum −$3.26,
ema-cross −$86.30) — the bot beats it by $27.69.

## Run

```sh
node cli/makefun.mjs grade-local --kit <kit-dir> --bot . --driver process
```

## Files

- `main.py` — the bot
- `vendor/makefun_bars.py` — kit SDK shim, byte-for-byte copy
- `LICENSE` — MIT
- `.makefun/owner.json` — wallet claim
