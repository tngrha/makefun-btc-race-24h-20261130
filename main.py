"""Regime-filtered washout-recovery bot for the make.fun BTC 24h race.

Strategy (winner pattern: 1-5 trades per 24h, deep dip + long hold, no
forced buys, distinct behaviour):

  Sit in cash. Buy only a deep washout that is already turning AND is not
  part of a falling regime:
    * close >= 130 bps below the 120-bar rolling high (a real washout), and
    * close >= 30 bps above the 30-bar low (a V is forming, not a slow
      bleed), and
    * close above the previous close (uptick), and
    * the 240-bar return is >= -120 bps (regime filter: refuse dips inside
      a downtrend, where repeated stop-outs bled the previous version).
  One full-cash position at a time, never below $100, never more than cash.

  Exit on +250 bps take-profit, a trailing stop (armed at +50 bps, 90 bps
  giveback), a -150 bps stop-loss, or a 1000-bar max hold. 120-bar
  cooldown after any exit; never open after bar 1380.

  Pure integer arithmetic on the bars (raw price ints), no clock, no
  randomness, no network, no environment reads, so two runs are
  byte-identical.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Entry (all bps unless noted).
DIP_BPS = 130            # close this far below the 120-bar high
BOUNCE_BPS = 30          # close this far above the 30-bar low
REGIME_BPS = -120        # 240-bar return must be at or above this
HI_BARS = 120
BOUNCE_BARS = 30
REGIME_BARS = 240

# Exits.
TP_BPS = 250             # take-profit above the fill price
TRAIL_ARM_BPS = 50       # trailing stop arms once this far above the fill
TRAIL_GIVE_BPS = 90      # ... then exits on this much giveback from the peak
STOP_BPS = 150           # catastrophic stop below the fill price
MAX_HOLD_BARS = 1000
COOLDOWN_BARS = 120
NO_ENTRY_AFTER = 1380
MAX_SLIPPAGE_BPS = 300


def bps(numerator, denominator):
    """Signed basis points of numerator/denominator - 1, integer math."""
    return (numerator - denominator) * 10000 // denominator


class WashoutBot:
    def __init__(self):
        self.closes = []        # raw-int closes, one per bar seen
        self.lows = []          # raw-int lows, one per bar seen
        self.entry_price = None  # raw fill price of the open position
        self.entry_seq = -1
        self.peak_price = None   # highest close since entry
        self.cooldown_until = -1
        self.pending_buy = None  # client_id of a buy awaiting its fill

    def on_batch(self, state, batch):
        # 1) Learn the entry price from a filled buy, and clear a finished
        #    position when a sell fills.
        for fill in batch.get("fills", []):
            if fill.get("symbol") != SYMBOL:
                continue
            if fill.get("status") != "filled":
                if fill.get("client_id") == self.pending_buy:
                    self.pending_buy = None
                continue
            if fill.get("side") == "buy" and fill.get("client_id") == self.pending_buy:
                self.entry_price = int(fill["price"])
                self.entry_seq = state.seq
                self.peak_price = self.entry_price
                self.pending_buy = None
            elif fill.get("side") == "sell":
                self.entry_price = None
                self.peak_price = None

        # 2) Record this bar.
        close = state.close(SYMBOL)
        bar = state.latest.get(SYMBOL)
        if close is None or bar is None:
            return []
        self.closes.append(close)
        self.lows.append(int(bar["l"]))
        seq = state.seq

        # A position the harness reports but we have no fill price for (e.g.
        # a buy filled before we tracked it) is measured from its cost.
        holding = state.positions.get(SYMBOL)
        if holding is not None and self.entry_price is None:
            self.entry_price = holding.cost * 10 ** 7 // holding.qty
            self.entry_seq = seq
            self.peak_price = self.entry_price

        # 3) Manage an open position.
        if holding is not None:
            if close > self.peak_price:
                self.peak_price = close
            gain = bps(close, self.entry_price)
            giveback = bps(close, self.peak_price)
            held = seq - self.entry_seq
            exit_now = (
                gain >= TP_BPS
                or (gain >= TRAIL_ARM_BPS and giveback <= -TRAIL_GIVE_BPS)
                or gain <= -STOP_BPS
                or held >= MAX_HOLD_BARS
            )
            if exit_now:
                self.cooldown_until = seq + COOLDOWN_BARS
                return [{
                    "side": "sell",
                    "symbol": SYMBOL,
                    "qty": holding.qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
            return []

        # 4) Flat: look for a washout that is turning in a non-falling regime.
        if seq < REGIME_BARS or seq > NO_ENTRY_AFTER:
            return []
        if seq < self.cooldown_until:
            return []
        if len(self.closes) < 2 or close <= self.closes[-2]:
            return []  # need an uptick
        high = max(self.closes[-HI_BARS:])
        if bps(close, high) > -DIP_BPS:
            return []
        low = min(self.lows[-BOUNCE_BARS:])
        if bps(close, low) < BOUNCE_BPS:
            return []
        if bps(close, self.closes[-REGIME_BARS - 1]) < REGIME_BPS:
            return []
        if state.cash < 100 * 1000000:
            return []  # never trade below $100
        order = {
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": state.cash,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }
        self.pending_buy = state.client_id()
        order["client_id"] = self.pending_buy
        return [order]


makefun_bars.run(WashoutBot().on_batch)
