#
# kairos/config.py
#

CANDLE_SIZE = 12 # size of a candle in seconds (see N046): the chart traded on, all candle indices and ATR values refer to it

MAX_SWING_AGE = 5 # max age of swing low/high
MIN_SWING_DISTANCE_ATR = 0.5 # close must already be this far (in ATR) away from the swing: trend continuation, not trend start
MAX_RISK_ATR = 2.0 # max distance (in ATR) of close to the initial stop loss: beyond, the trend has mostly run

# no new trades in a sideways market: value area of the last hour narrower than this (in ticks)
# the narrower, the more often the direction would have to be right to break even:
# 60 % of the trades below 200 ticks, 50 % above (training and eval days, 36s candles, Dec 2026)
MIN_VALUE_AREA_WIDTH = 200

# position size: number of contracts = MAX_LOSS // (risk + FEE), at most MAX_CONTRACTS
MAX_LOSS      = 160 # max loss per trade in ticks including fees: 80 $ for MNQ (0.50 $ per tick)
FEE           = 4 # costs of a trade (round trip) per contract in ticks: 3.5 at Tradovate, rounded up to be conservative
MAX_CONTRACTS = 10 # bigger orders sweep several price levels: median size at the best price is 4 contracts (MNQ, 2026-10-01)

TRAILING_STOP_ATR         = 1.5 # trailing stop: follows the low (long) / high (short) at this distance (in ATR at entry)
SWING_STOP_BUFFER_ATR     = 0.25 # trailed stop loss is placed this distance (in ATR at entry) beyond a new swing

# no new trades in volatile or illiquid phases (analysis of 12s candle ranges, 44 days, Dec 2026)
# (first, last + 1) candle index; computed from (hours * 60 + minutes) * 60 seconds since session start (17:00 Chicago)
TRADING_LOCKS = [
    (                    0,            60  * 60 // CANDLE_SIZE),  # 17:00 - 18:00  session open; the volume profile of the last hour
                                                                  #                needs a full hour to be meaningful
    ((15 * 60 + 20) * 60 // CANDLE_SIZE, (17 * 60) * 60 // CANDLE_SIZE),  # 08:20 - 10:00  Nasdaq open 8:30 (9:30 New York)
    ((21 * 60 + 45) * 60 // CANDLE_SIZE, (23 * 60) * 60 // CANDLE_SIZE),  # 14:45 - 16:00  New York close 15:00 (closing auction
                                                                          #                from 14:50), afterwards thin market
]
