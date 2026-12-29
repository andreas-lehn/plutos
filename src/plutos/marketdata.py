"""
interface to market data

 * supports funtionality to load, store and stream market data.
 * streams may be live or from files
 * uses Databento as data provider
"""

import os
import sys
import click
import csv

from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import databento as db

from .sample import Sample, VolumeProfile
from . import cme

SECONDS_OF_DAY = 86400

DATABENTO_DIR = Path(os.environ.get('DATABENTO_DIR', '.')) # directory of the downloaded .dbn files

def download_trades(symbol: str, start: str, end: str): # pragma: no cover
    """ downloads trades form Databento

    It downloads the trades for 'symbol' in the intervall (start, end).
    Start is included, end is not included anymore.

    Args:
        symbol: the symbol for which the trades should be downloaded MNQZ6
        start:  start date/time in ISO format
        end:    end date/time in ISO format

        DATABENTO_API_KEY environment variable must contain the databento API key

    Return:
        Data records with trades, each with the best bid and offer before the trade (TBBO)

    """
    client = db.Historical()  # DATABENTO_API_KEY will be used as default, if none is specified.
    return client.timeseries.get_range(
        dataset="GLBX.MDP3",  # CME Globex Datensatz
        symbols=symbol,
        schema="tbbo",  # each trade together with the best bid and offer immediately before it
        start=start,
        end=end,
    )


def aggressor_delta(side: str, volume: int) -> int:
    """ the delta of a trade, from the side of its aggressor in the databento record

    Databento names the side of the aggressor, a footprint chart the side where the trade was executed:
      'B'  aggressive buyer, executed at the ask: +volume
      'A'  aggressive seller, executed at the bid: -volume
      'N'  no aggressor (off-exchange trade only reported to the exchange, very rare):
           0, the volume is split evenly between buyers and sellers
    """
    if side == 'B':
        return volume
    if side == 'A':
        return -volume
    return 0


def quote_spread(record) -> int | None:
    """ spread (ask - bid in ticks) of the best bid and offer immediately before the trade

    None if the record has no quote (trades schema) or the quote is not valid:
    a missing price or an ask not above the bid (happens at the start of a session).
    """
    if not hasattr(record, 'levels'):
        return None
    quote = record.levels[0]
    if quote.bid_px == db.UNDEF_PRICE or quote.ask_px == db.UNDEF_PRICE or quote.ask_px <= quote.bid_px:
        return None
    return (quote.ask_px - quote.bid_px) // 250_000_000


class SampleBuilder:
    """ builds 1 sec samples from databento records """

    SAMPLE_RATE = 1 * 10**9 # 1 sec in nano seconds
    """ sample rate in nano seconds """

    @staticmethod
    def sample_index(ts_event: int) -> int:
        """ the index of the sample of a trade: the whole seconds since the start of its CME session

        ts_event is the time of the trade in nanoseconds since 1970 (UTC), as Databento sends it.
        Computed with integers only: in seconds as a float, a trade just before a full second may already
        count as the next second (a float has a resolution of only about 240 ns there).
        From 17:00 Chicago on, a trade belongs to the next session.
        """
        second = ts_event // 10**9
        start, end = (int(t.timestamp()) for t in cme.session(datetime.fromtimestamp(second, tz=timezone.utc)))
        return second - (end if second >= end else start)

    @classmethod
    def from_file(cls, path: str | Path, start_offset: int = 0, duration: int = sys.maxsize):
        """ delivers Samples form databento file
        
        path  source of Trades e.g, marketdata.from_file()
        start_offset    start offest in seconds: 
                        the timestamp of the first trade used to build a sample
                        must be 'start_offset' seconds greater than the timestamp of the first trade received
        duration        duration in seconds:
                        the timestamp of the last trade to be used to build a sample
                        is not longer away as 'duration' from the first trade used to build samples
        """
        return SampleBuilder(path, start_offset, duration)

    def __init__(self, path, start_offset: int = 0, duration: int = sys.maxsize):
        self.records = db.DBNStore.from_file(path)
        self.start_offset = start_offset
        self.end_offset = self.start_offset + duration

        self.timestamp_offset: int = 0
        self.timestamp: int = None
        self.sample = None
        self.order = None   # order under construction: [(ts_event, sequence), side, contracts, spread]

    def _close_order(self):
        """ adds the order under construction to the current sample """
        if self.order is not None:
            _, side, contracts, spread = self.order
            self.sample.orders.add_order(side, contracts, spread)
            self.order = None

    def __iter__(self):
        """ iterates of the trades and yields samples """
        for record in self.records:
            price = record.price // 250_000_000
            volume = record.size
            rec_stamp = record.ts_event / 10**9 # record timestamp in seconds
            timestamp = record.ts_event // SampleBuilder.SAMPLE_RATE # timestamp is now in sample units
            if self.timestamp is None:
                # this is the very first sample
                self.timestamp_offset = timestamp
                self.timestamp = 0

            timestamp -= self.timestamp_offset # timestamp is now relative to the start

            if timestamp < self.start_offset:
                continue
            elif timestamp > self.end_offset:
                return

            # the trades of an order follow each other and have the same ts_event and sequence.
            # Both are needed: the sequence numbers the messages of the exchange, one message may contain
            # several orders with different ts_event, and orders with the same ts_event may have different sequences.
            key = (record.ts_event, record.sequence)
            if self.order is not None and self.order[0] != key:
                self._close_order() # complete, it belongs to the current sample because of its ts_event

            if self.sample is None:
                # this is the first sample sample of the candle
                self.sample = Sample(rec_stamp, VolumeProfile())
                self.sample.index = SampleBuilder.sample_index(record.ts_event)
                self.timestamp = timestamp

            if timestamp > self.timestamp:
                # sample is ready to be delivered...
                yield self.sample
                # wir schicken das aktuelle sample erst ab, wenn ein neuer trade da ist.
                # damit verpassen wir einen Trade.
                # Obwohl wir diesen Trade schon empfangen haben,
                # verwenden wir ihn in unser darauffolgenden verarbeitung nicht.
                # Alternative: den Trade, der das verschiecken auslöst,
                # noch mit in das aktuelle Sample aufnehmen, obwohl es eigentlich zum nächsten gehört.
                # Dann fließt dieser Trade schon mit ein in die Kauf/Verkauf-Entscheidung.
                #
                # Für die Simulation ist das jetzt egal, aber im Live-System muss das so gemacht werden.
                # Deshalb muss das hier nochmal umgebaut werden.
                self.timestamp = timestamp
                self.sample = Sample(rec_stamp, VolumeProfile())
                self.sample.index = SampleBuilder.sample_index(record.ts_event)

            if self.order is None:
                self.order = [key, record.side, 0, quote_spread(record)]
            self.order[2] += volume
            self.sample.volumes.add_trade(price, volume, aggressor_delta(record.side, volume))
            self.sample.timestamp = max(self.sample.timestamp, rec_stamp) # timestamp of the sample is the timestamp of the last trade in the sample

        if self.sample is not None:
            self._close_order()
        if self.sample and self.sample.volumes.volume > 0:
            # there is a sample left...
            yield self.sample

        # prepare to start again
        self.timestamp_offset: int = 0
        self.timestamp: int = None
        self.sample = None
        self.order = None


def from_file(file: str | Path, start: int = 0, duration: int = SECONDS_OF_DAY) -> SampleBuilder:
    return SampleBuilder.from_file(file, start, duration)


def make_sample(date: str, index: int, low: int, volumes: list[int]) -> Sample:
    """ creates a sample from the given parameters """
    start, _ = cme.session(datetime.fromisoformat(date))
    sample = Sample(start.timestamp() + index, VolumeProfile.make(low, volumes))
    sample.index = index
    return sample


def from_live_stream(): # pragma: no cover
    """ streams live market data """
    pass


def parse_path(path: Path | str):
    """ parse a path and return its components 
    
    A plutos file name has the following syntax:

        plutos_file_name ::= PATH '/' file_name
               file-Name ::= SYMBOL '_' ISO_DATE '_' (range '_')? CONTENT '.' SUFFIX
                   range ::= '[' FLOAT ':' FLOAT ']'
    """

    if isinstance(path, str):
        path = Path(path)

    name_parts = path.stem.split('_')
    n_parts = len(name_parts)
    if not n_parts in (3, 4):
        raise ValueError(f"parse_path(): path '{path}' doesn't following Plutos naming convention")
    
    range = None
    if n_parts == 4:
        # range is present
        range_str = name_parts[2][1:-1] # eckige Klammern wegschneiden
        start, end = range_str.split(':')
        range = (float(start), float(end))

    return {
        'parent': path.parent,
        'symbol': name_parts[0],
        'date': date.fromisoformat(name_parts[1]),
        'range': range,
        'content': name_parts[-1],
        'suffix': path.suffix,
    }    


def assemble_path(parts: dict) -> Path:
    """ assemble a Path according to Plutos naming conventions """

    range_str = ""
    if 'range' in parts.keys() and parts['range']:
        range = parts['range']
        start = str(range[0]) if range[0] and range[0] != 0 else ""
        end   = str(range[1]) if range[1] and range[1] < SECONDS_OF_DAY else ""
        range_str = f"[{start}:{end}]_"
        if range_str == '[:]_':
            range_str = ""

    parent = Path('.')
    if 'parent' in parts.keys():
        parent = parts['parent']
        if isinstance(parent, str):
            parent = Path(parent)

    d = parts['date']
    if isinstance(d, str):
        d = date.fromisoformat(d)
    elif isinstance(d, (int, float)):
        d = date.fromtimestamp(d)

    return parent / f"{parts['symbol']}_{d.isoformat()}_{range_str}{parts['content']}{parts['suffix']}" 


#
# samples command
#
@click.command()
@click.argument('file', type=click.Path(exists=True, dir_okay=False), help='path to .dbn file')
@click.option('-s', '--start', type=int, default=0, help="start offest in seconds")
@click.option('-d', '--duration', type=int, default=SECONDS_OF_DAY, help="duration in seconds")
def samples(file, start: int, duration: int): # pragma: no cover
    """ creates samples form a Datebento file (*.dbn -> *_samples.csv) """

    click.echo(f"reading form file '{file}'")
    reader = from_file(file, start, duration)

    file_parts = parse_path(file)
    file_parts['parent'] = '.'
    file_parts['content'] = 'samples'
    file_parts['suffix'] = '.csv'
    file_parts['range'] = (start, start + duration)
    out_file = assemble_path(file_parts)

    n_samples = 0
    with open(out_file, 'w', encoding='utf-8') as out:
        writer = csv.DictWriter(out, fieldnames=Sample.FIELDNAMES)
        writer.writeheader()
        for sample in reader:
            writer.writerow(sample.to_dict())
            n_samples += 1

    click.echo(f"{n_samples} samples written to file '{out_file}'")


#
# info command
#
@click.command()
@click.argument('file', type=click.Path(exists=True, dir_okay=False), help='path to .dbn file')
def info(file: Path): # pragma: no cover
    """ info about .dbn file """
    data = db.read_dbn(file)
    click.secho(f"info about {file}:", bold=True)
    meta = data.metadata
    click.echo(f"    {meta.dataset} {meta.schema}")
    click.echo(f"    {', '.join(meta.symbols)}")
    start, end = meta.start, meta.end
    start_date = datetime.fromtimestamp(start // 10**9, timezone.utc) # databento timestamps are in nanoseconds
    end_date = datetime.fromtimestamp(end // 10**9, timezone.utc)
    click.echo(f"    {start_date.isoformat()} ({start}) - {end_date.isoformat()} ({end})")


def session_path(product_code: str, day: date) -> Path:
    """ path of the file with the trades of a CME session """
    return assemble_path({
        'parent': DATABENTO_DIR,
        'symbol': cme.active_symbol(product_code, day),
        'date': day,
        'content': 'tbbo',
        'suffix': '.dbn',
    })


def download_session(product_code: str, day: date) -> db.DBNStore | None:
    """ download trades of a CME session from databento to session_path()

    Args:
        product_code: e.g. NQ, MNQ, ES
        day:          date of the session

    Return:
        the downloaded data or None if the file is already there
    """
    path = session_path(product_code, day)
    if path.exists():
        return None

    start, end = cme.session(day)
    symbol = cme.active_symbol(product_code, day)
    data = download_trades(symbol, start.isoformat(), end.isoformat())
    data.to_file(path)
    return data


#
# download command
#
@click.command('download')
@click.option('-p', '--product-code', type=str, default='MNQ', help="product code e.g., NQ, MNQ, ES,...)")
@click.argument('date', type=click.DateTime(formats=["%Y-%m-%d"]), required=True, help="date of session in ISO format")
def download_session_cmd(product_code: str, date: datetime):
    """ download trades of a CME session from databento into DATABENTO_DIR """
    day = date.date()
    path = session_path(product_code, day)
    symbol = cme.active_symbol(product_code, day)
    start, end = cme.session(day)
    click.echo(f"loading trades of {symbol} for intervall [{start.isoformat()}, {end.isoformat()}]")

    data = download_session(product_code, day)
    if data is None:
        click.echo(f"{path} is already there, nothing to download")
        return

    download_start = datetime.fromtimestamp(data.metadata.start // 10**9, timezone.utc)
    download_end = datetime.fromtimestamp(data.metadata.end // 10**9, timezone.utc)
    click.echo(f"downloaded records for intervall [{download_start.isoformat()}, {download_end.isoformat()}]")
    click.echo(f"{data.nbytes} bytes written to {path}")
