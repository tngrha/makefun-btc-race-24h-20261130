"""Deep-washout bounce bot for the make.fun btc-race-24h-20261130-0200 race.

Strategy (written from scratch for this competition):
  Sit in cash almost the whole race. Only buy when cbBTC has washed out
  steeply below its recent high AND has started to tick back up off the
  local low (a bounce, not a falling knife). Buy with the full cash balance,
  then exit on a take-profit, a trailing stop once the trade is in profit,
  a stop-loss, or a maximum hold time. No forced buys, no re-entry churn:
  after any exit the bot waits out a cooldown before it may buy again.

  Everything is integer arithmetic on the bars the harness sends; no clock,
  no network, no randomness, so two runs on the same data are identical.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- strategy constants ---
LOOKBACK = 120          # bars of closes forming the rolling high
ENTRY_DIP_BPS = 130
BOUNCE_BARS = 5         # bounce: close must beat the low of the previous N bars
TAKE_PROFIT_BPS = 250
STOP_LOSS_BPS = 200
TRAIL_ARM_BPS = 100
TRAIL_GIVEBACK_BPS = 120
MAX_HOLD_BARS = 1000
COOLDOWN_BARS = 120     # bars to wait after an exit before buying again
NO_ENTRY_AFTER = 1380   # never open a position this late in the window
MAX_SLIP_BPS = 200      # max slippage allowed on any order
MIN_BUY_USD = 100       # never open a position smaller than this (USDC)

_closes = []
_entry_px = None        # fill price of the open position (price-scale units)
_entry_bar = None
_peak_px = None
_last_exit_bar = -10 ** 9


def _dip_bps(close, high):
    return (close - high) * 10000 // high


def on_batch(state, batch):
    global _entry_px, _entry_bar, _peak_px, _last_exit_bar
    bar = state.latest.get(SYMBOL)
    if bar is None:
        return []
    close = int(bar["c"])
    _closes.append(close)
    seq = state.seq

    holding = state.positions.get(SYMBOL)
    if holding is not None and holding.qty > 0:
        if _entry_px is None:
            # First batch after the fill: recover the fill price from cost.
            # value(qty, price) = qty * price // 10**7, so price = cost * 10**7 // qty.
            _entry_px = holding.cost * 10 ** 7 // holding.qty
            _entry_bar = seq
            _peak_px = close
        if close > _peak_px:
            _peak_px = close
        held = seq - _entry_bar
        sell = False
        if close * 10000 >= _entry_px * (10000 + TAKE_PROFIT_BPS):
            sell = True  # take profit
        elif (
            _peak_px * 10000 >= _entry_px * (10000 + TRAIL_ARM_BPS)
            and close * 10000 <= _peak_px * (10000 - TRAIL_GIVEBACK_BPS)
        ):
            sell = True  # trailing stop: gave back too much of the run-up
        elif close * 10000 <= _entry_px * (10000 - STOP_LOSS_BPS):
            sell = True  # stop loss
        elif held >= MAX_HOLD_BARS:
            sell = True  # time stop: free the capital for the next washout
        if sell:
            _entry_px = None
            _entry_bar = None
            _peak_px = None
            _last_exit_bar = seq
            return [{"side": "sell", "symbol": SYMBOL, "qty": holding.qty,
                     "max_slippage_bps": MAX_SLIP_BPS}]
        return []

    # Flat: reset any stale entry state and look for a washout to buy.
    _entry_px = None
    _entry_bar = None
    _peak_px = None
    if seq > NO_ENTRY_AFTER or seq - _last_exit_bar < COOLDOWN_BARS:
        return []
    if len(_closes) < 2:
        return []
    high = max(_closes[-LOOKBACK:])
    if _dip_bps(close, high) > -ENTRY_DIP_BPS:
        return []  # not washed out enough
    recent = _closes[-BOUNCE_BARS - 1:-1]
    if not recent or close <= min(recent):
        return []  # still falling: no bounce yet
    if close <= _closes[-2]:
        return []  # need an up-tick off the low
    notional = state.cash
    if notional < MIN_BUY_USD * 1_000_000:
        return []
    return [{"side": "buy", "symbol": SYMBOL, "notional_quote_units": notional,
             "max_slippage_bps": MAX_SLIP_BPS}]


makefun_bars.run(on_batch)
