#
# Kairos is the position manager of Plutos: it uses the favourable moment signalled to it
#

import math

from ..chart import Candle, Chart

from . import config


class PositionManager:
    """ manages an imagined position based on the candles of a chart

    The position manager decides at the end of each candle
    whether to enter, to stay in or to leave a position.
    It writes its decisions into the candle, so they can be visualized:

     * `contracts`  number of contracts at the end of the candle: > 0 (long), < 0 (short), 0 (flat)
     * `stop_loss`  absolute stop loss price in ticks, None if flat
     * `entry`      True if a position is entered at the end of this candle
     * `exit`       True if the position was stopped out within this candle
     * `sideways`   True if the value area of the last hour is too narrow (see config.MIN_VALUE_AREA_WIDTH)
     * `locked`     True if trading is locked, because of the time (see config.TRADING_LOCKS)
                    or because of a sideways market: no new position is entered

    The position is imagined: it is not known what the broker really executes.
    An entry is assumed to be executed at the beginning of the next candle.
    A stop out is assumed if the low (long) or high (short) of a candle crosses the stop loss.
    While trading is locked, no new position is entered. An open position goes on as usual.
    """

    FIELDNAMES = ['contracts', 'stop_loss', 'entry', 'exit', 'sideways', 'locked']

    def __init__(self):
        self.contracts: int = 0         # > 0 = long, < 0 = short, 0 = flat
        self.stop_loss: int = None      # absolute stop loss price in ticks
        self.trailing_distance: int = 0 # distance of the trailing stop to low (long) / high (short)
        self.swing_buffer: int = 0      # distance of a trailed stop loss beyond a new swing

    @property
    def is_flat(self) -> bool:
        return self.contracts == 0

    def on_candle(self, candle: Candle, chart: Chart):
        """ process a candle and update the position """
        candle.entry, candle.exit = False, False
        candle.sideways = PositionManager.is_sideways(candle)
        candle.locked = PositionManager.is_trading_locked(candle)

        if not self.is_flat:
            if self.is_stopped_out(candle):
                self.leave()
                candle.exit = True
            else:
                self.trail_stop_loss(candle)

        if self.is_flat and not candle.exit and not candle.locked:
            self.try_entry(candle, chart)
            candle.entry = not self.is_flat

        candle.contracts = self.contracts
        candle.stop_loss = self.stop_loss

    @staticmethod
    def is_trading_locked(candle: Candle) -> bool:
        """ True if the candle lies within one of the trading locks (config.TRADING_LOCKS, candle indices)
        or if the market goes sideways """
        return (any(first <= candle.index < end for first, end in config.TRADING_LOCKS)
                or PositionManager.is_sideways(candle))

    @staticmethod
    def is_sideways(candle: Candle) -> bool:
        """ True if the value area of the last hour is too narrow or not known yet """
        width = candle.value_area_width
        return width is None or width < config.MIN_VALUE_AREA_WIDTH

    def is_stopped_out(self, candle: Candle) -> bool:
        """ True if the price crossed the stop loss within the candle """
        if self.contracts > 0:
            return candle.low < self.stop_loss
        return candle.high > self.stop_loss

    def leave(self):
        self.contracts = 0
        self.stop_loss = None
        self.trailing_distance = 0
        self.swing_buffer = 0

    def enter(self, contracts: int, stop_loss: int, atr: float):
        """ enter a position; distances for trailing the stop loss are fixed with the ATR at entry """
        self.contracts, self.stop_loss = contracts, stop_loss
        self.trailing_distance = round(config.TRAILING_STOP_ATR * atr)
        self.swing_buffer = round(config.SWING_STOP_BUFFER_ATR * atr)

    def try_entry(self, candle: Candle, chart: Chart):
        """ enter a position if the candle carries a signal and an entry is possible (see entry_stop_loss)

        candle.signal_long and candle.signal_short are given by the signal source (e.g. hephaistos).
        No entry if long and short are both signalled and possible: the direction is not clear.
        """
        stop_long  = PositionManager.entry_stop_loss( 1, candle, chart) if candle.signal_long  else None
        stop_short = PositionManager.entry_stop_loss(-1, candle, chart) if candle.signal_short else None
        if (stop_long is None) == (stop_short is None):
            return
        side, stop_loss = (1, stop_long) if stop_long is not None else (-1, stop_short)
        contracts = side * PositionManager.position_size(abs(PositionManager.entry_price(side, candle.close) - stop_loss))
        if contracts:
            self.enter(contracts, stop_loss, candle.atr)

    @staticmethod
    def entry_price(contracts: int, price: float) -> int:
        """ the price of an entry at price, rounded against the position to a whole tick:
        up for a buy (long), down for a sell (short)

        Prices of a candle are averages of trades and need not lie on the tick grid.
        Rounding against the position makes the risk of a trade at most one tick bigger
        and its result at most one tick smaller, never the other way round.
        """
        return math.ceil(price) if contracts > 0 else math.floor(price)

    @staticmethod
    def position_size(risk: int) -> int:
        """ number of contracts, so that a stop out at the initial stop loss costs at most config.MAX_LOSS

        risk is the distance to the initial stop loss in ticks. The fees count as loss, too.
        Never more than config.MAX_CONTRACTS.
        0 if already a single contract would lose more than config.MAX_LOSS: no entry.
        """
        return min(config.MAX_LOSS // (risk + config.FEE), config.MAX_CONTRACTS)

    @staticmethod
    def entry_stop_loss(contracts: int, candle: Candle, chart: Chart) -> int | None:
        """ the initial stop loss if an entry long (contracts > 0) or short is possible, else None

        Ignores the model signal and trading locks. An entry is possible if
          - the swing is young (MAX_SWING_AGE): the trend has just started, we want to join it early,
          - the close is already MIN_SWING_DISTANCE_ATR times the ATR away from the swing:
            we join a trend continuation, not a trend start,
          - the risk from the entry price (see entry_price) to the initial stop loss (see initial_stop_loss)
            is positive and at most MAX_RISK_ATR times the ATR: beyond, the trend has mostly run.
        The distance to the swing describes the market and uses the close itself, the risk describes the trade.
        """
        if contracts > 0:
            age, distance = candle.swing_low_age, candle.close - candle.swing_low
        else:
            age, distance = candle.swing_high_age, candle.swing_high - candle.close
        if age > config.MAX_SWING_AGE or distance < config.MIN_SWING_DISTANCE_ATR * candle.atr:
            return None
        stop_loss = PositionManager.initial_stop_loss(contracts, candle, chart)
        entry = PositionManager.entry_price(contracts, candle.close)
        risk = entry - stop_loss if contracts > 0 else stop_loss - entry
        if not 0 < risk <= config.MAX_RISK_ATR * candle.atr:
            return None
        return stop_loss

    @staticmethod
    def initial_stop_loss(contracts: int, candle: Candle, chart: Chart) -> int:
        """ the lowest low (long) or highest high (short) since the last swing

        Usually this is the swing itself. But candles after the swing may already have
        gone beyond it (e.g. a wick of the signal candle), before a new swing is detected.
        chart[-1] is the current candle, chart[-age] the first candle after the swing.
        """
        if contracts > 0:
            recent = [chart[-1 - i].low for i in range(min(candle.swing_low_age, len(chart)))]
            return min([candle.swing_low] + recent)
        else:
            recent = [chart[-1 - i].high for i in range(min(candle.swing_high_age, len(chart)))]
            return max([candle.swing_high] + recent)

    def trail_stop_loss(self, candle: Candle):
        """ trail the stop loss (see N032)

         1. The stop loss follows the latest swing low (long) or swing high (short),
            placed SWING_STOP_BUFFER_ATR times the ATR at entry beyond the swing.
         2. Trailing stop: the stop loss follows the low (long) or high (short) of the candle
            at a distance of TRAILING_STOP_ATR times the ATR at entry. Typical counter moves
            within a trend shall not stop us out.

        Of both the tighter one wins. The stop loss is only moved in the direction of profit,
        never widened, and it always stays on the safe side of the close of the candle.
        """
        if self.contracts > 0:
            self.move_stop_loss(candle.swing_low - self.swing_buffer, candle)
            self.move_stop_loss(candle.low - self.trailing_distance, candle)
        else:
            self.move_stop_loss(candle.swing_high + self.swing_buffer, candle)
            self.move_stop_loss(candle.high + self.trailing_distance, candle)

    def move_stop_loss(self, candidate: int, candle: Candle):
        """ move the stop loss to candidate if it is in the direction of profit and on the safe side of the close """
        if self.contracts > 0 and self.stop_loss < candidate < candle.close:
            self.stop_loss = candidate
        elif self.contracts < 0 and candle.close < candidate < self.stop_loss:
            self.stop_loss = candidate
