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
