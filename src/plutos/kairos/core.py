#
# Kairos is the position manager of Plutos: it uses the favourable moment signalled to it
#

from ..chart import Candle, Chart
from ..hephaistos import config as hephaistos_config   # P_THRESHOLD_*: to be replaced by a signal of the candle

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
     * `locked`     True if trading is locked (see config.TRADING_LOCKS): no new position is entered

    The position is imagined: it is not known what the broker really executes.
    An entry is assumed to be executed at the beginning of the next candle.
    A stop out is assumed if the low (long) or high (short) of a candle crosses the stop loss.
    While trading is locked, no new position is entered. An open position goes on as usual.
    """

    FIELDNAMES = ['contracts', 'stop_loss', 'entry', 'exit', 'locked']

    def __init__(self):
        self.contracts: int = 0         # > 0 = long, < 0 = short, 0 = flat (today always 1 contract)
        self.stop_loss: int = None      # absolute stop loss price in ticks
        self.candles_in_position = 0    # number of candles since entry
        self.min_distance: int = 0      # min distance of a trailed stop loss to low (long) / high (short)
        self.swing_buffer: int = 0      # distance of a trailed stop loss beyond a new swing

    @property
    def is_flat(self) -> bool:
        return self.contracts == 0

    def on_candle(self, candle: Candle, chart: Chart):
        """ process a candle and update the position """
        candle.entry, candle.exit = False, False
        candle.locked = PositionManager.is_trading_locked(candle)

        if not self.is_flat:
            self.candles_in_position += 1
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
        """ True if the candle lies within one of the trading locks (config.TRADING_LOCKS, candle indices) """
        return any(first <= candle.index < end for first, end in config.TRADING_LOCKS)

    def is_stopped_out(self, candle: Candle) -> bool:
        """ True if the price crossed the stop loss within the candle """
        if self.contracts > 0:
            return candle.low < self.stop_loss
        return candle.high > self.stop_loss

    def leave(self):
        self.contracts = 0
        self.stop_loss = None
        self.candles_in_position = 0
        self.min_distance = 0
        self.swing_buffer = 0

    def enter(self, contracts: int, stop_loss: int, atr: float):
        """ enter a position; distances for trailing the stop loss are fixed with the ATR at entry """
        self.contracts, self.stop_loss = contracts, stop_loss
        self.min_distance = round(config.TRAIL_MIN_DISTANCE_ATR * atr)
        self.swing_buffer = round(config.SWING_STOP_BUFFER_ATR * atr)

    def try_entry(self, candle: Candle, chart: Chart):
        """ enter a position if the model gives a signal and an entry is possible (see entry_stop_loss)

        No entry at all if the model signals long and short at the same time,
        regardless of whether an entry would be possible on either side.
        """
        signal_long  = candle.p_long  >= hephaistos_config.P_THRESHOLD_LONG
        signal_short = candle.p_short >= hephaistos_config.P_THRESHOLD_SHORT
        if signal_long and signal_short:
            return

        side = 1 if signal_long else -1 if signal_short else 0
        if side:
            stop_loss = PositionManager.entry_stop_loss(side, candle, chart)
            if stop_loss is not None:
                self.enter(side, stop_loss, candle.atr)

    @staticmethod
    def entry_stop_loss(contracts: int, candle: Candle, chart: Chart) -> int | None:
        """ the initial stop loss if an entry long (contracts > 0) or short is possible, else None

        Ignores the model signal and trading locks. An entry is possible if
          - the swing is young (MAX_SWING_AGE): the trend has just started, we want to join it early,
          - the close is already MIN_SWING_DISTANCE_ATR times the ATR away from the swing:
            we join a trend continuation, not a trend start,
          - the risk to the initial stop loss (see initial_stop_loss) is positive and at most
            MAX_RISK_ATR times the ATR: beyond, the trend has mostly run.
        """
        if contracts > 0:
            age, distance = candle.swing_low_age, candle.close - candle.swing_low
        else:
            age, distance = candle.swing_high_age, candle.swing_high - candle.close
        if age > config.MAX_SWING_AGE or distance < config.MIN_SWING_DISTANCE_ATR * candle.atr:
            return None
        stop_loss = PositionManager.initial_stop_loss(contracts, candle, chart)
        if not 0 < (candle.close - stop_loss) * contracts <= config.MAX_RISK_ATR * candle.atr:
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
         2. After STOP_LOSS_ADAPTION_DELAY candles in position, the stop loss
            additionally follows the low (long) or high (short) of the candle,
            filtered with STOP_LOSS_ADAPTION_FACTOR.

        The stop loss is only moved in the direction of profit, never widened,
        and it always stays on the safe side of the close of the candle.
        The adaption to the low/high (2.) keeps a min distance to the low (long) or high (short)
        of the candle: TRAIL_MIN_DISTANCE_ATR times the ATR at entry. Typical counter moves
        within a trend shall not stop us out. A new swing (1.) is followed without min distance.
        """
        if self.contracts > 0:
            swing = candle.swing_low - self.swing_buffer
        else:
            swing = candle.swing_high + self.swing_buffer
        self.move_stop_loss(swing, candle, min_distance=0)

        if self.candles_in_position >= config.STOP_LOSS_ADAPTION_DELAY:
            extreme = candle.low if self.contracts > 0 else candle.high
            f = config.STOP_LOSS_ADAPTION_FACTOR
            self.move_stop_loss(round(f * extreme + (1 - f) * self.stop_loss), candle, self.min_distance)

    def move_stop_loss(self, candidate: int, candle: Candle, min_distance: int):
        """ move the stop loss to candidate if it is in the direction of profit, on the safe side
            of the close and at least min_distance away from the low (long) or high (short) of the candle """
        if self.contracts > 0 and self.stop_loss < candidate < candle.close \
                and candidate <= candle.low - min_distance:
            self.stop_loss = candidate
        elif self.contracts < 0 and candle.close < candidate < self.stop_loss \
                and candidate >= candle.high + min_distance:
            self.stop_loss = candidate
