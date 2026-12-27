"""
data model for trading bot

contains classes for trades, candles, charts,...
"""

import ast
import csv
import sys

from pathlib import Path
from datetime import datetime

import numpy as np

from .trade import Trade


class VolumeProfile():
    """ Volume profiel maps volumes to prices

    Internally one numpy array with two rows, both rows always have the same length:
    row TOTAL is the volume per price, row DELTA the delta per price.

    The delta is the order flow: volume bought by aggressive buyers (at the ask)
    minus volume sold by aggressive sellers (at the bid). Volumes and deltas can be
    added and subtracted, ratios like delta / volume are computed only when asked for.
    At each price |delta| <= volume.
    """

    VOLUMES_BLOCK_SIZE = 64
    TOTAL = 0  # row of the volumes
    DELTA = 1  # row of the deltas

    def __init__(self):
        self._low = sys.maxsize
        self._high = 0
        self._volumes = VolumeProfile._alloc_blocks(1)
        self._base_price = None
        self._volume = 0
        self._delta = 0
        self._price_x_volume = 0

    @property
    def low(self) -> int:
        return self._low

    @property
    def high(self) -> int:
        return self._high
    
    @property
    def average(self) -> float:
        """ the volume weighted average price (VWAP) in ticks, 0 for an empty profile

        Exact, not rounded: it lies between two ticks if the volume is spread over several prices.
        """
        return self._price_x_volume / self._volume if self.volume != 0 else 0

    @property
    def volume(self):
        return self._volume

    @property
    def delta(self) -> int:
        """ delta of the whole profile: aggressive buy volume minus aggressive sell volume """
        return self._delta

    def delta_at(self, price: int) -> int:
        """ delta of a single price """
        if self._base_price is None or price < self._base_price or price >= self._max_price:
            return 0
        return int(self._volumes[VolumeProfile.DELTA, price - self._base_price])

    def add_trade(self, price: int, volume: int, delta: int):
        """ add a trade: its volume and its delta (+volume aggressive buyer, -volume aggressive seller, 0 unknown) """
        assert abs(delta) <= volume, "the delta of a trade can not be bigger than its volume"
        self._add(price, np.array([[volume], [delta]], dtype=np.int64))

    @property
    def poc(self) -> int | None:
        """ point of control: the price with the highest volume, None if the profile is empty

        If several prices have the same volume, the one closest to the average price wins.
        """
        if self.volume == 0:
            return None
        return max(self, key=lambda item: (item[1], -abs(item[0] - self.average)))[0]

    def value_area(self, share: float = 0.7) -> tuple[int, int] | None:
        """ lowest and highest price of the value area, None if the profile is empty

        The value area is the price range around the point of control (poc) in which
        the given share of the volume was traded. It starts at the poc and grows price by price
        to the side with the higher volume, to both sides if the volumes are equal.
        """
        if self.volume == 0:
            return None
        low = high = self.poc
        volume = self[low]
        while volume < share * self.volume:
            below = self[low - 1] if low > self.low else -1     # -1: end of the profile
            above = self[high + 1] if high < self.high else -1
            if below >= above:
                low -= 1
                volume += below
            if above >= below:
                high += 1
                volume += above
        return low, high

    def convolute(self, n: int):
        """ convolutes the profile in range [-n .. n]

        Only the volumes are smoothed, the deltas of the result are 0.
        """
        if self.volume == 0:
            return VolumeProfile()
        width = 2 * n + 1
        smoothed = np.convolve(self._slice(self.low, self.high), np.ones(width, dtype=np.int64))[n:-n or None]
        return VolumeProfile.make(self.low, np.rint(smoothed / width).astype(np.int64))

    def tangent(self, price: int, n: int = 1) -> int:
        return round((self[price + n] - self[price - n]) / (2 * n))

    def range(self) -> int:
        return self.high - self.low

    FIELDNAMES = ['low', 'high', 'volumes']

    def to_dict(self) -> dict:
        return {
            "low": self.low,
            "high": self.high,
            "volumes": self._slice(self.low, self.high).tolist(),
        }

    @classmethod
    def from_dict(cls, data):
        return cls.make(data['low'], data['volumes'])

    @classmethod
    def make(cls, low: int, volumes: list[int]):
        """ creates a volume profile from a low price and a list of volumes """
        profile = cls()
        volumes = np.asarray(volumes, dtype=np.int64)
        profile._add(low, np.stack([volumes, np.zeros_like(volumes)]))
        return profile

    def copy(self):
        profile = VolumeProfile()
        profile._add(self.low, self._rows(self.low, self.high).copy())
        return profile

    def _slice(self, low: int, high: int) -> np.ndarray:
        """ view on the volumes of the prices from low to high (included) """
        return self._rows(low, high)[VolumeProfile.TOTAL]

    def _rows(self, low: int, high: int) -> np.ndarray:
        """ view on both rows (volumes and deltas) of the prices from low to high (included) """
        if self._base_price is None or high < low:
            return np.zeros((2, 0), dtype=np.int64)
        return self._volumes[:, low - self._base_price:high - self._base_price + 1]

    def _reserve(self, price: int):
        """ make sure that there is a place for the volume of price """
        if self._base_price is None:
            self._base_price = price - VolumeProfile.VOLUMES_BLOCK_SIZE // 2
        if price < self._base_price or price >= self._max_price:
            self._resize(price)

    def _add(self, low: int, rows: np.ndarray):
        """ add volumes and deltas (rows TOTAL and DELTA) to the prices beginning with low """
        volumes = rows[VolumeProfile.TOTAL]
        if len(volumes) == 0:
            return
        high = low + len(volumes) - 1
        self._reserve(low)
        self._reserve(high)
        volume = int(volumes.sum())
        self._volume += volume
        self._delta += int(rows[VolumeProfile.DELTA].sum())
        self._price_x_volume += low * volume + int(np.dot(volumes, np.arange(len(volumes))))
        self._rows(low, high)[:] += rows
        self._low, self._high = min(self._low, low), max(self._high, high)
        self._trim()

    def _trim(self):
        """ low and high are the outermost prices with a volume; bring an empty profile back to init state """
        while self[self._low] == 0:
            self._low += 1
            if self._low > self._high:
                self._low = sys.maxsize
                self._high = 0
                return
        while self[self._high] == 0:
            self._high -= 1

    def _resize(self, price):
        if price < self._base_price:
            delta = self._base_price - price
            blocks_needed = delta // VolumeProfile.VOLUMES_BLOCK_SIZE + 1
            self._volumes = np.concatenate([VolumeProfile._alloc_blocks(blocks_needed), self._volumes], axis=1)
            self._base_price -= blocks_needed * VolumeProfile.VOLUMES_BLOCK_SIZE
        elif price >= self._max_price:
            delta = price - self._base_price + self._volumes.shape[1]
            blocks_needed = delta // VolumeProfile.VOLUMES_BLOCK_SIZE + 1
            self._volumes = np.concatenate([self._volumes, VolumeProfile._alloc_blocks(blocks_needed)], axis=1)

    def _alloc_blocks(n: int):
        """ returns n blocks of both rows (volumes and deltas) """
        return np.zeros((2, n * VolumeProfile.VOLUMES_BLOCK_SIZE), dtype=np.int64)

    @property
    def _max_price(self):
        return self._base_price + self._volumes.shape[1]

    def __getitem__(self, price):
        if self._base_price is None or price < self._base_price or price >= self._max_price:
            return 0
        return int(self._volumes[VolumeProfile.TOTAL, price - self._base_price])

    def __setitem__(self, price, volume):
        self.update(price, volume)

    def __iter__(self):
        for price in range(self._low, self._high + 1):
            volume = self[price]
            if volume > 0:
                yield (price, volume)

    def update(self, price, volume):
        """ updates the volume of price and all dependant variables

        Only the volume is set, the delta of the price stays as it is: use add_trade for trades.
        """
        self._reserve(price)
        self._high = max(self._high, price)
        self._low  = min(self._low, price)

        delta_volume = volume - self[price]
        self._volumes[VolumeProfile.TOTAL, price - self._base_price] = volume
        self._volume += delta_volume
        self._price_x_volume += delta_volume * price
        self._trim()

    def __iadd__(self, other):
        if not isinstance(other, VolumeProfile):
            raise TypeError("__iadd__() 'other' must be an instance of VolumeProfile") # pragma: no cover

        self._add(other.low, other._rows(other.low, other.high))
        return self

    def __isub__(self, other):
        if not isinstance(other, VolumeProfile):
            raise TypeError("__isub__() 'other' must be an instance of VolumeProfile")

        self._add(other.low, -other._rows(other.low, other.high))
        return self

    def __repr__(self): # pragma: no cover
        return (
            'VolumeProfile('
                f'low={self.low},'
                f'avg={self.average},'
                f'high={self.high},'
                f'volume={self.volume}'
            ')'
        )


class OrderFlow:
    """ statistics of the aggressor orders of a period

    An order is the set of trades with the same ts_event and sequence number: an aggressor order
    that sweeps several prices is split into one trade per price. Only orders of an aggressive buyer
    ('B') or seller ('A') are counted, orders without aggressor ('N') are ignored.

    'Order' means the part of an order that is executed immediately by the aggressor. The data does not
    show the rest of a partly executed limit order: it waits passively in the book and is executed later
    by trades of the other side.

    The spread (ask - bid in ticks) is the one of the quote (best bid and offer) immediately before the order.
    All trades of an order carry the same quote, so each order counts with one spread.

    Order flows add up: counts and sums are added, maxima are maximized. So the order flow of
    a candle is the sum of the order flows of its samples.
    """

    def __init__(self):
        self.orders_buy = 0         # number of orders of aggressive buyers
        self.orders_sell = 0        # number of orders of aggressive sellers
        self.max_order_buy = 0      # contracts of the largest buy order
        self.max_order_sell = 0     # contracts of the largest sell order
        self._spread_sum = 0        # sum of the spreads of the orders with a valid spread
        self._spread_count = 0      # number of orders with a valid spread
        self.spread_max = 0         # largest spread

    def add_order(self, side: str, contracts: int, spread: int | None):
        """ adds an order: side of the aggressor, its contracts, the spread in ticks before it (None: unknown) """
        if side == 'B':
            self.orders_buy += 1
            self.max_order_buy = max(self.max_order_buy, contracts)
        elif side == 'A':
            self.orders_sell += 1
            self.max_order_sell = max(self.max_order_sell, contracts)
        else:
            return
        if spread is not None:
            self._spread_sum += spread
            self._spread_count += 1
            self.spread_max = max(self.spread_max, spread)

    @property
    def spread_mean(self) -> float | None:
        """ mean spread of the orders in ticks, None if no spread is known """
        return self._spread_sum / self._spread_count if self._spread_count else None

    def __iadd__(self, other):
        self.orders_buy += other.orders_buy
        self.orders_sell += other.orders_sell
        self.max_order_buy = max(self.max_order_buy, other.max_order_buy)
        self.max_order_sell = max(self.max_order_sell, other.max_order_sell)
        self._spread_sum += other._spread_sum
        self._spread_count += other._spread_count
        self.spread_max = max(self.spread_max, other.spread_max)
        return self

    def __eq__(self, other):
        return isinstance(other, OrderFlow) and vars(self) == vars(other)

    def __repr__(self): # pragma: no cover
        return 'OrderFlow(' + ','.join(f'{k}:{v}' for k, v in vars(self).items()) + ')'


class Sample:
    """ a Sample associates a volume profile with a timestamp

    timestamp is the timestamp of the latest trade in the volume profile
    orders are the statistics of the aggressor orders in the sample
    """

    def __init__(self, timestamp: int = 0, volumes: VolumeProfile = None, orders: OrderFlow = None):
        self.timestamp = timestamp
        self.index = 0 # index of the sample in its CME session
        self.volumes = volumes
        self.orders = orders if orders is not None else OrderFlow()

    @property
    def low(self) -> int:
        return self.volumes.low

    @property
    def high(self) -> int:
        return self.volumes.high

    @property
    def average(self) -> float:
        return self.volumes.average

    @property
    def volume(self) -> int:
        return self.volumes.volume 

    @property
    def delta(self) -> int:
        return self.volumes.delta
    
    def from_dict(d: dict):
        return Sample(d['timestamp'], VolumeProfile.from_dict(d))

    FIELDNAMES = ['index', 'timestamp'] + VolumeProfile.FIELDNAMES

    def to_dict(self) -> dict:
        result = self.volumes.to_dict()
        result['index'] = self.index
        result['timestamp'] = self.timestamp
        return result

    def __repr__(self): # pragma: no cover
        return 'Sample(index:' + str(self.index) + ',timestamp:' + str(self.timestamp) + ',' + self.volumes.__repr__() + ')'


class SampleReader:
    """ reads samples from a file"""

    def __init__(self, file: str | Path):
        self.file = file

    @classmethod
    def from_file(cls, file: str | Path):
        return cls(file)

    def __iter__(self):
        with open(self.file, mode="r", newline="") as file:
            reader = csv.DictReader(file)
            for row in reader:
                yield Sample.from_dict({
                    'timestamp': int(row['timestamp']),
                    'high': int(row["high"]),
                    'low':  int(row["low"]),
                    'volumes': ast.literal_eval(row["volumes"]),
                })
