"""
data model for trading bot

contains classes for trades, candles, charts,...
"""

import io
import ast
import csv
import sys
import click

from collections import deque
from collections.abc import Iterable
from pathlib import Path

from .sample import VolumeProfile, Sample, OrderFlow


class Candle:
    """ accumulates multipe samples """

    def __init__(self, size: int = 36):
        if size <= 0:
            raise ValueError(f"Candle(): 'size' must be greater than zero")
        
        self._timestamp: int = None
        self._index: int = None
        self._sample_index: int = None # index of the latest sample in its session
        self._volumes: VolumeProfile = VolumeProfile()
        self._orders: OrderFlow = OrderFlow()   # order flow of the aggressor orders of the samples
        self._open: float = None
        self._high: int = None
        self._size: int = size

        self._ema_fast: float = None # fast moving average in ticks
        self._ema_slow: float = None # slow moving average in ticks

        self._pivot_low: float = None           # pivot low in ticks
        self._pivot_low_index: int = None       # index of pivot low candle
        self._last_pivot_low: float = None      # last pivot low in ticks
        self._last_pivot_low_index: int = None  # index of last pivot low candle

        self._pivot_high: float = None           # pivot high in ticks
        self._pivot_high_index: int = None       # index of pivot high candle
        self._last_pivot_high: float = None      # last pivot high in ticks
        self._last_pivot_high_index: int = None  # index of last pivot low in candles

        # swings are like pivots, but based on low/high instead of average of the candles
        self._swing_low: int = None              # swing low in ticks
        self._swing_low_index: int = None        # index of swing low candle
        self._swing_high: int = None             # swing high in ticks
        self._swing_high_index: int = None       # index of swing high candle

        # volume profile of the last hour up to this candle, set by the chart (see Chart.poc_chart)
        self.poc: int = None                     # point of control in ticks
        self.value_area_low: int = None          # lowest price of the value area in ticks
        self.value_area_high: int = None         # highest price of the value area in ticks

    @property
    def timestamp(self) -> int:
        return self._timestamp

    @property
    def index(self) -> int:
        return self._index 

    @property
    def ema_fast(self) -> float:
        return self._ema_fast if self._ema_fast else self.average

    @property
    def ema_slow(self) -> float:
        return self._ema_slow if self._ema_slow else self.average
    
    @property
    def pivot_low(self) -> float:
        return self._pivot_low if self._pivot_low else self.low

    @property
    def pivot_low_age(self) -> int:
        return self._index - self._pivot_low_index if self._pivot_low_index else 0

    @property
    def pivot_low_dt(self) -> float:
        if not self._last_pivot_low: return 0.0
        dt = self._pivot_low_index - self._last_pivot_low_index
        return (self._pivot_low - self._last_pivot_low) / dt if dt != 0 else 0.0

    def set_pivot_low(self, low: float, age: int):
        """ set a new pivot low """
        self._last_pivot_low, self._last_pivot_low_index = self._pivot_low, self._pivot_low_index
        self._pivot_low, self._pivot_low_index = low, self._index - age

    @property
    def pivot_high(self) -> float:
        return self._pivot_high if self._pivot_high else self.high

    @property
    def pivot_high_age(self) -> int:
        return self._index - self._pivot_high_index if self._pivot_high_index else 0

    @property
    def pivot_high_dt(self) -> float:
        if not self._last_pivot_high: return 0.0
        dt = self._pivot_high_index - self._last_pivot_high_index
        return (self._pivot_high - self._last_pivot_high) / dt if dt != 0 else 0.0

    def set_pivot_high(self, low: float, age: int):
        self._last_pivot_high, self._last_pivot_high_index = self._pivot_high, self._pivot_high_index
        self._pivot_high, self._pivot_high_index = low, self._index - age

    @property
    def swing_low(self) -> int:
        return self._swing_low if self._swing_low else self.low

    @property
    def swing_low_age(self) -> int:
        return self._index - self._swing_low_index if self._swing_low_index else 0

    def set_swing_low(self, low: int, age: int):
        """ set a new swing low """
        self._swing_low, self._swing_low_index = low, self._index - age

    @property
    def swing_high(self) -> int:
        return self._swing_high if self._swing_high else self.high

    @property
    def swing_high_age(self) -> int:
        return self._index - self._swing_high_index if self._swing_high_index else 0

    def set_swing_high(self, high: int, age: int):
        """ set a new swing high """
        self._swing_high, self._swing_high_index = high, self._index - age

    @property
    def size(self) -> int:
        return self._size
    
    @property
    def open(self) -> float:
        return self._open

    @property
    def low(self) -> int:
        return self._volumes.low

    @property
    def average(self) -> float:
        return self._volumes.average

    @property
    def high(self) -> int:
        return self._volumes.high

    @property
    def close(self) -> float:
        return self._close

    @property
    def volume(self) -> int:
        return self._volumes.volume

    @property
    def volumes(self) -> VolumeProfile:
        return self._volumes

    @property
    def delta(self) -> int:
        """ order flow: volume of aggressive buyers minus volume of aggressive sellers """
        return self._volumes.delta

    @property
    def orders(self) -> OrderFlow:
        """ order flow of the aggressor orders: the sum of the order flows of the samples """
        return self._orders

    @property
    def range(self) -> int:
        return self.high - self.low

    @property
    def body(self) -> int:
        """ price change of the candle body: close - open """
        return self.close - self.open

    @property
    def ema_spread(self) -> int:
        return self.ema_fast - self.ema_slow

    @property
    def value_area_width(self) -> int:
        """ a narrow value area means a sideways market, None without a value area """
        return self.value_area_high - self.value_area_low if self.value_area_high is not None else None

    def tangent(self, price: int, n: int = 1) -> int:
        return self.volumes.tangent(price, n) # pragma: no cover
    
    def to_dict(self) -> dict:
        return {
            'index': self.index,
            'timestamp': self.timestamp,
            'size': self._size,
            'open': self.open,
            'low': self.low,
            'average': self.average,
            'high': self.high,
            'close': self.close,
            'volume': self.volume,
            'volumes': [self._volumes[p] for p in range (self.low, self.high + 1)]
        }

    FIELDNAMES = ['index', 'timestamp', 'open', 'low', 'average', 'high', 'close', 'volume', 'delta', 'ema_slow', 'ema_fast', 'pivot_low', 'pivot_high', 'swing_low', 'swing_high',
                  'poc', 'value_area_low', 'value_area_high', 'value_area_width']

    def to_filtered_dict(self, keys: Iterable[str]) -> dict:
        return {key: getattr(self, key) for key in keys}


    def append(self, sample: Sample):
        if self._index is None:
            self._index = sample.index // self._size
        elif not self.accepts(sample):
            raise ValueError(
                f"sample index {sample.index} does not match candle index {self._index}"
                f" or is before the latest sample index {self._sample_index}")
        self._sample_index = sample.index
        self._timestamp = sample.timestamp
        if self._open is None:
            self._open = sample.average
        self._close = sample.average
        self._volumes += sample.volumes
        self._orders += sample.orders


    def accepts(self, sample: Sample) -> bool:
        """ returns True if sample can be added to candle

        The sample index never decreases within a session.
        A smaller index than the latest one belongs to a new session and therefore to a new candle.
        """
        if self._index is None:
            return True
        return sample.index // self._size == self._index and sample.index >= self._sample_index

    @property
    def sample_index_range(self) -> int:
        """ returns the range of indices for the samples of candle """
        return range(self.index * self._size, (self.index + 1) * self._size)


    @property
    def last_sample_index(self) -> int:
        """ returns the index of the last sample of candle """
        return (self.index + 1) * self._size - 1


    def __repr__(self): # pragma: no cover
        return (
            "Candle("
                f"index={self.index},"
                f"timestamp={self.timestamp},"
                f"size={self.size},"
                f"open={self.open},"
                f"low={self.low},"
                f"avg={self.average},"
                f"high={self.high},"
                f"close={self.close},"
                f"vol={self.volume}"
            ")"
        )


class RollingCandle:
    """ a longer candle that rolls with every new candle: it holds the latest n candles

    The candles are referenced, not merged. Every property is calculated from the candles it holds.
    A pushed candle enters as the newest; when the rolling candle is full, its oldest candle drops out.
    """

    def __init__(self, n: int):
        if n <= 0:
            raise ValueError(f"RollingCandle(): 'n' must be greater than zero")
        self._candles: deque[Candle] = deque(maxlen=n)

    def push(self, candle: Candle) -> Candle | None:
        """ adds candle as the newest candle and returns the candle that dropped out, None if none did """
        dropped = self._candles[0] if self.is_full else None
        self._candles.append(candle)
        return dropped

    def __len__(self) -> int:
        return len(self._candles)

    @property
    def is_full(self) -> bool:
        return len(self._candles) == self._candles.maxlen

    @property
    def candles(self) -> list[Candle]:
        """ the candles, oldest first """
        return list(self._candles)

    @property
    def open(self) -> float | None:
        return self._candles[0].open if self._candles else None

    @property
    def high(self) -> int | None:
        return max(c.high for c in self._candles) if self._candles else None

    @property
    def low(self) -> int | None:
        return min(c.low for c in self._candles) if self._candles else None

    @property
    def average(self) -> float | None:
        """ the volume weighted average price (VWAP) of all trades of its candles, exact as Candle.average """
        return self.volumes.average if self._candles else None

    @property
    def close(self) -> float | None:
        return self._candles[-1].close if self._candles else None

    @property
    def volume(self) -> int:
        return sum(c.volume for c in self._candles)

    @property
    def delta(self) -> int:
        """ order flow: volume of aggressive buyers minus volume of aggressive sellers """
        return sum(c.delta for c in self._candles)

    @property
    def volumes(self) -> VolumeProfile:
        """ the volume profile of its candles: a new profile, the profiles of the candles stay unchanged """
        profile = VolumeProfile()
        for candle in self._candles:
            profile += candle.volumes
        return profile


class RollingChart:
    """ a chart of rolling candles: a chain of `length` RollingCandles with n candles each

    A pushed candle enters the newest rolling candle; the candle dropping out of it enters the next one, and so on.
    So after every push, rolling candle k (0 = newest) holds the candles t-n*k-n+1 .. t-n*k,
    where t is the latest pushed candle: the rolling candles are always complete and end at the latest candle.
    """

    def __init__(self, n: int, length: int):
        if length <= 0:
            raise ValueError(f"RollingChart(): 'length' must be greater than zero")
        self._candles = [RollingCandle(n) for _ in range(length)]  # newest first

    def push(self, candle: Candle):
        """ adds candle to the newest rolling candle and passes the dropped candles on to the older ones """
        for rolling in self._candles:
            candle = rolling.push(candle)
            if candle is None:
                break

    def attach_to(self, chart: 'Chart'):
        """ pushes every candle the chart finishes """
        chart.register_callback(lambda candle, _: self.push(candle))

    def __len__(self) -> int:
        return len(self._candles)

    @property
    def is_full(self) -> bool:
        return self._candles[-1].is_full

    @property
    def candles(self) -> list[RollingCandle]:
        """ the rolling candles, oldest first like in Chart """
        return list(reversed(self._candles))

    @property
    def volumes(self) -> VolumeProfile:
        """ the volume profile of all its candles, e.g. of the last hour """
        profile = VolumeProfile()
        for rolling in self._candles:
            profile += rolling.volumes
        return profile


class SwingFilter:
    """ Filters low/high in a given detection time """

    def __init__(self, detection_time):
        self._detection_time = detection_time
        self._values = deque(maxlen = 2 * detection_time + 1)

    @property
    def detection_time(self):
        return self._detection_time
    
    @property
    def value(self):
        return self._values[self.detection_time]

    def append(self, value):
        self._values.append(value)

    @property
    def is_low(self):
        return self.compare(SwingFilter._low)

    @property
    def is_high(self):
        return self.compare(SwingFilter._high)
    
    def compare(self, operation) -> bool:
        if len(self._values) != self._values.maxlen: return False
        ref = self.value
        values  = [self._values[i] for i in range(0, self.detection_time)]
        values += [self._values[i] for i in range(self.detection_time + 1, self._values.maxlen)]
        fulfilled = True
        for v in values:
            fulfilled = fulfilled and operation(v, ref)
        return fulfilled

    def _low(value, reference):
        return value > reference

    def _high(value, reference):
        return value < reference


class Chart():
    """ a chart contains a sequence of Candles all with the same size 
    
    A chart has a limited size.
    New candles cause old candles to disappear.

    """

    SWING_DETECTION_TIME = 2

    def __init__(self, candle_size: int, maxlen: int = None):
        self._candle_size = candle_size
        self._current_candle = Candle(candle_size)
        self._maxlen = maxlen if maxlen else sys.maxsize
        self._candles = deque()
        self._volumes = VolumeProfile()
        self._callbacks = []
        self.poc_chart: Chart = None    # source of poc and value area of the candles, None: the volumes of this chart
        self._avg_pivot_filter = SwingFilter(Chart.SWING_DETECTION_TIME)  # pivots, based on average
        self._low_filter = SwingFilter(Chart.SWING_DETECTION_TIME)        # swing lows, based on low
        self._high_filter = SwingFilter(Chart.SWING_DETECTION_TIME)       # swing highs, based on high

    def register_callback(self, callback):
        self._callbacks.append(callback)

    def unregister_callback(self, callback):
        self._callbacks.remove(callback)

    def _notify_listeners(self, candle):
        for cb in self._callbacks:
            cb(candle, self)

    def average_range(self, n: int = 5) -> int:
        if n == 0:
            return 0
        
        if len(self) < n:
            return self.average_range(len(self))
        
        sum_range = 0
        for i, candle in enumerate(reversed(self._candles)):
            if i == n:
                break # pragma: no cover
            sum_range += candle.range
        return round(sum_range / n)

    @property
    def volumes(self) -> VolumeProfile:
        return self._volumes


    #def from_samples(samples, candle_size, maxlen=None):
    #    chart = Chart(candle_size, maxlen)
    #    for sample in samples:
    #        chart.append(sample)
    #    return chart


    def append(self, sample: Sample):
        """ appends sample to a chart
        
        Appending samples to a chart is the way to build up a chart.
        Dependingn on the candle size new candles will be addded sone times.

        When a candle is added to a chart, some characteristic propertys often used in trading applications
        are calculated and attached as properties to the candle.
        These properties are:

         * `ema_fast`   exponential moving average with periodicity 3 (short term moving average)
         * `ema_slow`   exponential moving average with periodicity 19 (long term moving average)
         * `direction`  direction, in which the candle is moving expressed as a positiv/negative number showing the strength in ticks
        
        """
        self._volumes += sample.volumes
        if self._current_candle.accepts(sample):
            self._current_candle.append(sample)
            if self._current_candle.last_sample_index <= sample.index:
                self._commit_current_candle()
        else:
            self._commit_current_candle()
            self._current_candle.append(sample)


    def popleft(self) -> Candle:
        candle = self._candles.popleft()
        self._volumes -= candle.volumes
        return candle


    EMA_FAST_FACTOR = 0.5   # = 2 / (3 + 1)
    EMA_SLOW_FACTOR = EMA_FAST_FACTOR / 5

    def _exp_moving_avg(value: float, ema: float, factor: float):
        """ calculates the exponetial moving average of candle """
        return value * factor + ema * (1 - factor)


    def _commit_current_candle(self):
        """ add the current candle to the chart, calculate its properties, notifies listener and starts a new candle """

        candle = self._current_candle
        self._avg_pivot_filter.append(candle.average)
        self._low_filter.append(candle.low)
        self._high_filter.append(candle.high)
        if len(self._candles) > 0:
            last_candle = self[-1]
            candle._ema_fast = Chart._exp_moving_avg(candle.average, last_candle.ema_fast, Chart.EMA_FAST_FACTOR)
            candle._ema_slow = Chart._exp_moving_avg(candle.average, last_candle.ema_slow, Chart.EMA_SLOW_FACTOR)

            # swing low/high based on low/high values
            if self._low_filter.is_low:
                candle.set_swing_low(self._low_filter.value, self._low_filter.detection_time)
            else:
                candle.set_swing_low(last_candle.swing_low, last_candle.swing_low_age + 1)

            if self._high_filter.is_high:
                candle.set_swing_high(self._high_filter.value, self._high_filter.detection_time)
            else:
                candle.set_swing_high(last_candle.swing_high, last_candle.swing_high_age + 1)

            # pivot low/high based on average
            if self._avg_pivot_filter.is_low:
                candle.set_pivot_low(self._avg_pivot_filter.value, self._avg_pivot_filter.detection_time)
            else:
                candle.set_pivot_low(last_candle.pivot_low, last_candle.pivot_low_age + 1)
                        
            if self._avg_pivot_filter.is_high:
                candle.set_pivot_high(self._avg_pivot_filter.value, self._avg_pivot_filter.detection_time)
            else:
                candle.set_pivot_high(last_candle.pivot_high, last_candle.pivot_high_age + 1)
            
        self._candles.append(candle)
        if len(self._candles) > self._maxlen:
            # chart is full, remove an old one
            self.popleft()

        candle.global_high = self.volumes.high
        candle.global_low = self.volumes.low
        candle.atr = self.average_range(9)
        if self.poc_chart is None:
            candle.poc = self.volumes.poc
            candle.value_area_low, candle.value_area_high = self.volumes.value_area()
        elif len(self.poc_chart) > 0:
            last_hour = self.poc_chart[-1]
            candle.poc = last_hour.poc
            candle.value_area_low, candle.value_area_high = last_hour.value_area_low, last_hour.value_area_high

        self._notify_listeners(self._current_candle)
        self._current_candle = Candle(self._candle_size)


    def to_file(self, file: str | Path, fieldnames = Candle.FIELDNAMES): # pragma: no cover
        with open(file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows([candle.to_filtered_dict(fieldnames) for candle in self])

    def __getitem__(self, index: int) -> int:
        return self._candles[index]

    def look_back(self, n: int) -> int:
        if n >= len(self._candles):
            return self._candles[0]
        return self._candles[-(n + 1)]

    def __iter__(self):
        return self._candles.__iter__()

    def __len__(self):
        return len(self._candles)
    

class MarketModel:
    """ MarketModell contains charts and feeds them

    The poc chart contains the candles of the last hour only. Therefore the point of control
    and the value area of its latest candle poc_chart[-1] describe the last hour.
    """

    POC_CANDLE_SIZE = 36    # seconds
    POC_CANDLES = 100       # 100 candles of 36 s = 1 hour

    def __init__(self):
        self.charts = []
        self.poc_chart = Chart(candle_size=MarketModel.POC_CANDLE_SIZE, maxlen=MarketModel.POC_CANDLES)
        self.time = 0

    def add_chart(self, chart: Chart):
        """ add a chart to be fed, its candles get the poc and the value area of the last hour """
        chart.poc_chart = self.poc_chart
        self.charts.append(chart)

    def feed_with_samples(self, samples: Iterable[Sample]):
        for sample in samples:
            self.time += 1
            self.poc_chart.append(sample) # first, so that the last hour is up to date for all other charts
            for chart in self.charts:
                chart.append(sample)

    @classmethod
    def default_model(cls):
        """ default model contain a short, mid, retail and long term chart
        
         * short term chart is 12s
         * mid term chart is 36s
         * retail chart is 60s 
         * long term chart is 720s (12 min)

        all charts are unlimited
        """
        model = cls()
        model.add_chart(Chart(candle_size=12, maxlen=15))  #  3 min
        model.add_chart(Chart(candle_size=36, maxlen=60))  # 36 min
        model.add_chart(Chart(candle_size=60, maxlen=36))  # 36 min
        model.add_chart(Chart(candle_size=720, maxlen=120))# 24 Std
        return model

    def simulate_file(self, file: str | Path, duration: int = 0): # pragma: no cover
        """ simulates file for a duration (in seconds) """
    
        from . import marketdata
        from tqdm import tqdm

        if duration == 0:
            duration = marketdata.SECONDS_OF_DAY

        reader = marketdata.from_file(file, duration=duration)
        self.feed_with_samples(tqdm(
            reader, 
            desc=f"Processing file {file}",
            bar_format="{desc}: {n} records read [{elapsed}, {rate_fmt}]")
        )


@click.command('chart')
@click.argument('file', type=click.Path(), help='name of marked data file (.dbn)')
@click.option('-s', '--candle-size', type=int, default=36, help="size of candle in seconds")
@click.option('-n', '--num', type=int, default=0, help='number of candles')
@click.option('-p', '--volume-profile', is_flag=True, help="output volume profile")
def chart_cmd(file: Path, candle_size: int, num: int, volume_profile: bool): # pragma: no cover
    """ create a chart from market data """
    main_chart = Chart(candle_size=candle_size)
    model = MarketModel()
    model.add_chart(main_chart)
    model.simulate_file(file, num * candle_size)

    from . import marketdata
    file_parts = marketdata.parse_path(file)
    file_parts['parent'] = '.'
    file_parts['suffix'] = '.csv'
    file_parts['content'] = 'chart'

    chart_file = marketdata.assemble_path(file_parts)
    with open(chart_file, 'w', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=Candle.FIELDNAMES)
        writer.writeheader()
        writer.writerows([candle.to_filtered_dict(Candle.FIELDNAMES) for candle in main_chart])
    click.echo(f"chart written to '{chart_file}'")

    if volume_profile:
        file_parts['content'] = 'volume-profile'
        profile_file = marketdata.assemble_path(file_parts)
        with open(profile_file, 'w', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['price', "volume", 'smooth_volume'])
            writer.writeheader()
            smoothed_volumes = main_chart.volumes.convolute(main_chart.average_range() // 2)
            for p, v in main_chart.volumes:
                writer.writerow({'price': p, 'volume': v, 'smooth_volume': smoothed_volumes[p]})
        click.echo(f"volume profile written to '{profile_file}'")
