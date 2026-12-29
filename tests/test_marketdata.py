from pathlib import Path
from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import math
import pandas as pd
import databento as db
import pytest

from click.testing import CliRunner

from plutos import marketdata


@pytest.fixture
def dbn_path():
    return Path(__file__).resolve().parent / "test_trades.dbn"


@pytest.fixture
def tbbo_path():
    """ first 3000 trades of the session 2026-10-02 with the best bid and offer (TBBO) """
    return Path(__file__).resolve().parent / "test_tbbo.dbn"


def test_parse_path():
    parts = marketdata.parse_path("/data/bento/MNQZ6_2026-10-26_trades.dbn")
    assert parts["parent"] == Path("/data/bento")
    assert parts["symbol"] == "MNQZ6"
    assert parts["date"] == date(2026, 10, 26)
    assert parts["range"] == None
    assert parts["suffix"] == ".dbn"

    parts = marketdata.parse_path("MNQZ6_2026-10-27_[12.5:34]_candles.csv")
    assert parts["parent"] == Path(".")
    assert parts["symbol"] == "MNQZ6"
    assert parts["date"] == date(2026, 10, 27)
    assert parts["range"] == (12.5, 34.0)
    assert parts["suffix"] == ".csv"

    with pytest.raises(ValueError):
        marketdata.parse_path('a_path_with_too_much.csv')

    with pytest.raises(ValueError):
        marketdata.parse_path('too_less.dbn')

    
def test_assemble_path():
    path = marketdata.assemble_path({
        'symbol': 'MNQZ6',
        'date': '2026-10-15',
        'content': 'trades',
        'suffix': '.csv',
    })
    assert path == Path('./MNQZ6_2026-10-15_trades.csv')

    path = marketdata.assemble_path({
        'parent': 'data/bento',
        'symbol': 'MNQZ6',
        'date': date(2026, 10, 17),
        'range': (12, 14),
        'content': 'candles',
        'suffix': '.dbn',
    })
    assert path == Path('data/bento/MNQZ6_2026-10-17_[12:14]_candles.dbn')

    path = marketdata.assemble_path({
        'parent': 'data/bento',
        'symbol': 'MNQZ6',
        'date': date(2026, 10, 17),
        'range': (0, marketdata.SECONDS_OF_DAY),
        'content': 'candles',
        'suffix': '.dbn',
    })
    assert path == Path('data/bento/MNQZ6_2026-10-17_candles.dbn')

    path = marketdata.assemble_path({
        'symbol': 'MNQZ6',
        'date': datetime(2026, 10, 16).timestamp(),
        'content': 'trades',
        'suffix': '.csv',
    })
    assert path == Path('./MNQZ6_2026-10-16_trades.csv')


def test_sample_builder_from_file(dbn_path):
    """ create samples form .dbn file and compare them with Samples created with Pandas in a independent path """

    def dump_record(record: db.DBNRecord):
        """ helper function to convert a record in a dict """
        return {
            "group": record.ts_event // 10**9,
            "timestamp": record.ts_event / 10**9,
            "data": datetime.fromtimestamp(record.ts_event / 10**9),
            "price": record.price // 250_000_000,
            "volume": record.size,
        }

    data = db.DBNStore.from_file(dbn_path)
    df = pd.DataFrame([dump_record(record) for record in data])
    df = df.groupby("group").agg(
        timestamp=('timestamp', 'last'),
        low=('price',  min),
        high=('price', max),
        volume=('volume', sum),
    )
    # df contains the reference samples
    # now we build the samples with SampleBuilder and assert that they are equal.
    builder = marketdata.from_file(dbn_path)
    for sample in builder:
        ref = df.loc[math.floor(sample.timestamp)]
        assert ref.low == sample.low
        assert ref.high == sample.high
        assert ref.timestamp == sample.timestamp


def test_sample_builder_delta(dbn_path):
    """ delta per price of each sample, compared with an independent computation with pandas """
    records = pd.DataFrame([{
        "second": record.ts_event // 10**9,
        "price": record.price // 250_000_000,
        "delta": record.size if record.side == 'B' else -record.size if record.side == 'A' else 0,
        "volume": record.size,
    } for record in db.DBNStore.from_file(dbn_path)])
    ref = records.groupby(["second", "price"]).delta.sum()

    samples = list(marketdata.from_file(dbn_path))
    assert sum(sample.delta for sample in samples) == records.delta.sum() != 0
    assert sum(sample.volume for sample in samples) == records.volume.sum()
    for sample in samples:
        second = math.floor(sample.timestamp)
        assert sample.delta == ref.loc[second].sum()
        for price, delta in ref.loc[second].items():
            assert sample.volumes.delta_at(price) == delta


@pytest.mark.parametrize('side, volume, delta', [
    ('B', 5, 5),    # aggressive buyer, executed at the ask
    ('A', 5, -5),   # aggressive seller, executed at the bid
    ('N', 5, 0),    # no aggressor: split evenly
])
def test_aggressor_delta(side, volume, delta):
    assert marketdata.aggressor_delta(side, volume) == delta


def quote(bid_px: int, ask_px: int):
    """ a TBBO record with the given best bid and offer """
    return SimpleNamespace(levels=[SimpleNamespace(bid_px=bid_px, ask_px=ask_px)])


TICK = 250_000_000


@pytest.mark.parametrize('record, spread', [
    (quote(100 * TICK, 101 * TICK), 1),
    (quote(100 * TICK, 102 * TICK), 2),
    (quote(100 * TICK, 100 * TICK), None),          # ask not above the bid
    (quote(102 * TICK, 100 * TICK), None),          # crossed quote at the start of a session
    (quote(db.UNDEF_PRICE, 100 * TICK), None),      # missing bid
    (quote(100 * TICK, db.UNDEF_PRICE), None),      # missing ask
    (SimpleNamespace(), None),                      # trades schema: no quote
])
def test_quote_spread(record, spread):
    assert marketdata.quote_spread(record) == spread


def test_sample_builder_orders(tbbo_path):
    """ order flow of each sample, compared with an independent computation with pandas """
    trades = pd.DataFrame([{
        "second": record.ts_event // 10**9,
        "order": (record.ts_event, record.sequence),
        "side": record.side,
        "size": record.size,
        "bid": record.levels[0].bid_px,
        "ask": record.levels[0].ask_px,
    } for record in db.DBNStore.from_file(tbbo_path)])
    orders = trades.groupby("order").agg(second=("second", "first"), side=("side", "first"), size=("size", "sum"),
                                         bid=("bid", "first"), ask=("ask", "first"))
    assert (trades.groupby("order").side.nunique() == 1).all()
    orders = orders[orders.side.isin(['A', 'B'])]
    valid = (orders.ask > orders.bid) & (orders.bid != db.UNDEF_PRICE) & (orders.ask != db.UNDEF_PRICE)
    orders["spread"] = ((orders.ask - orders.bid) // TICK).where(valid)
    assert (trades.groupby("order").size() > 1).any()     # the test data contains orders over several prices

    samples = list(marketdata.from_file(tbbo_path))
    assert sum(s.orders.orders_buy + s.orders.orders_sell for s in samples) == len(orders)
    for sample in samples:
        ref = orders[orders.second == math.floor(sample.timestamp)]
        buy, sell = ref[ref.side == 'B'], ref[ref.side == 'A']
        o = sample.orders
        assert (o.orders_buy, o.orders_sell) == (len(buy), len(sell))
        assert (o.max_order_buy, o.max_order_sell) == (buy["size"].max() if len(buy) else 0, sell["size"].max() if len(sell) else 0)
        assert o.spread_mean == (pytest.approx(ref.spread.mean()) if ref.spread.count() else None)
        assert o.spread_max == (ref.spread.max() if ref.spread.count() else 0)


def test_sample_builder_without_quotes(dbn_path):
    """ trades schema: orders are counted, the spread is unknown """
    samples = list(marketdata.from_file(dbn_path))
    assert sum(s.orders.orders_buy + s.orders.orders_sell for s in samples) > 0
    assert all(s.orders.spread_mean is None for s in samples)


def test_sample_builder_with_range(dbn_path):
    """ create samples form .dbn file with start offset and duration """

    builder = marketdata.from_file(dbn_path, start=0, duration=3)
    ref_sample = [sample for sample in builder]
    assert len(ref_sample) == 3

    start_secound = math.floor(ref_sample[0].timestamp)
    builder = marketdata.from_file(dbn_path, start=1, duration=2)
    samples = [sample for sample in builder]  
    assert len(samples) == 2
    assert math.floor(samples[0].timestamp) == start_secound + 1


def test_sample_index_of_a_trade_just_before_a_full_second(dbn_path):
    """ the index of a sample is the second of its trades, also if its last trade lies just before the next second

    Case of 2026-11-13: the last trade of second 9778 of the session came 561 ns before the full second.
    As seconds in a float, the former cme.sample_index rounded it to the next second: the sample got the index 9779,
    the next sample as well. In a chart of 12 s candles this gave two candles with the index 814.
    """
    ts_events = [1794534177_907567145, 1794534178_999999439, 1794534179_339723955]   # seconds 9777, 9778, 9779
    builder = marketdata.from_file(dbn_path)
    builder.records = [SimpleNamespace(ts_event=ts, sequence=n, price=21_000 * TICK, size=1, side='B')
                       for n, ts in enumerate(ts_events)]   # the trades of the case instead of the test file
    assert [sample.index for sample in builder] == [9777, 9778, 9779]


def test_sample_index_at_start_and_end_of_session():
    """ the whole seconds since the start of the session (17:00 Chicago), from 17:00 on the next session """
    tz = ZoneInfo('America/Chicago')
    start = int(datetime(2026,  9, 30, 17, tzinfo=tz).timestamp())
    end   = int(datetime(2026, 10,  1, 17, tzinfo=tz).timestamp())

    for i in range(60):
        ts_event = (start + i) * 10**9 + i * 10**7      # i * 0.01 s after the full second
        assert marketdata.SampleBuilder.sample_index(ts_event) == i

    for i in range(60):
        ts_event = (end - (60 - i)) * 10**9 + i * 10**7
        assert marketdata.SampleBuilder.sample_index(ts_event) == 24 * 60 * 60 - (60 - i)

    assert marketdata.SampleBuilder.sample_index(end * 10**9) == 0     # the next session has begun


def test_make_sample():
    session_date = "2026-10-15"
    sample = marketdata.make_sample(session_date, 5, 100, [1, 2, 3])
    start, _ = marketdata.cme.session(datetime.fromisoformat(session_date))
    assert sample.timestamp == start.timestamp() + 5
    assert sample.index == 5
    assert sample.low == 100
    assert sample.volumes[100] == 1
    assert sample.volumes[101] == 2
    assert sample.volumes[102] == 3


@pytest.fixture
def download_requests(monkeypatch, tmp_path):
    """ replaces the download from Databento, collects the requests and writes to tmp_path """
    requests = []

    def fake_download(*args):
        requests.append(args)
        return SimpleNamespace(
            nbytes=10,
            metadata=SimpleNamespace(start=0, end=0),
            to_file=lambda path: path.write_text('downloaded'),
        )

    monkeypatch.setattr(marketdata, 'download_trades', fake_download)
    monkeypatch.setattr(marketdata, 'DATABENTO_DIR', tmp_path)
    return requests


def test_session_path(monkeypatch):
    monkeypatch.setattr(marketdata, 'DATABENTO_DIR', Path('/data/bento'))
    assert marketdata.session_path('MNQ', date(2026, 10, 1)) == Path('/data/bento/MNQZ6_2026-10-01_tbbo.dbn')


def test_download_session(download_requests):
    """ the download asks for the complete session of the contract which is active at that date """
    day = date(2026, 10, 1)

    data = marketdata.download_session('MNQ', day)

    assert data.nbytes == 10

    # 17:00 in Chicago is 22:00 UTC in summer
    assert download_requests == [('MNQZ6', '2026-09-30T22:00:00+00:00', '2026-10-01T22:00:00+00:00')]
    assert marketdata.session_path('MNQ', day).read_text() == 'downloaded'


def test_download_session_skips_existing_file(download_requests):
    """ a session which is already there is neither downloaded again nor overwritten """
    day = date(2026, 10, 1)
    path = marketdata.session_path('MNQ', day)
    path.write_text('existing')

    assert marketdata.download_session('MNQ', day) is None

    assert download_requests == []
    assert path.read_text() == 'existing'


def test_download_session_cmd(download_requests):
    """ the first call downloads the session, the second one finds the file """
    first = CliRunner().invoke(marketdata.download_session_cmd, ['2026-10-01'])
    second = CliRunner().invoke(marketdata.download_session_cmd, ['2026-10-01'])

    assert first.exception is None
    assert '10 bytes written' in first.output
    assert second.exception is None
    assert 'already there' in second.output
    assert len(download_requests) == 1


def test_info(dbn_path):
    """ info shows the metadata of the file, times are in UTC """
    result = CliRunner().invoke(marketdata.info, [str(dbn_path)])

    assert result.exception is None
    assert 'GLBX.MDP3 trades' in result.output
    assert '2026-10-09T00:00:00+00:00' in result.output
    assert '2026-10-09T00:01:00+00:00' in result.output
