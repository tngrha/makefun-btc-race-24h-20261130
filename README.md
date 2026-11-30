# Deep-Washout Bounce Bot — btc-race-24h-20261130-0200

Entry for the [make.fun BTC 24h race](https://make.fun/bounty/btc-race-24h-20261130-0200)
(`btc-race-24h-20261130-0200`): a Python 3.13, stdlib-only bot speaking
`agent-fun/bars-replay/v1` that trades cbBTC/USDC on 1-minute bars with
$1,000 of paper capital.

## Strategy

Sit in cash almost the whole race. Buy only when cbBTC has washed out
steeply below its 120-bar rolling high **and** has started to tick back up
off the local low (a bounce, not a falling knife). Buy with the full cash
balance, then exit on a +250 bps take-profit, a trailing stop (armed at
+100 bps, 120 bps giveback), a −200 bps catastrophic stop-loss, or a
1,000-bar maximum hold. After any exit, wait 120 bars before buying again,
and never open a position after bar 1380. No forced buys: if no washout
comes, the bot holds cash and scores $0.

Dev-window result (kit harness, exact grader fill model): **+$27.69 net PnL,
1 round trip, max drawdown 1.00%** — buy bar 636 @ $58,832.29, sell bar 1229
@ $60,509.56. Best kit baseline on the same window is hold-cash at $0.00.
Two runs on the dev window produce byte-identical action logs.

## Run

```sh
python3 -P -s main.py   # reads hello/batches on stdin, replies on stdout
```

`vendor/makefun_bars.py` is the kit's protocol shim, copied byte-for-byte.

## Links

- Competition: https://make.fun/bounty/btc-race-24h-20261130-0200
- make.fun: https://make.fun
