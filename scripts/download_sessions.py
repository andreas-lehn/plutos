"""
download all sessions of a period

Does the same as 'plutos download <day>' for each trading day. Days which are already downloaded
are skipped, so the script can be started again after an interruption.

A day without any trade is not a trading day. Databento is asked for the number of trades,
so there is no need for a calendar with the holidays of the CME.

environment variables:
    DATABENTO_API_KEY   the databento API key
    DATABENTO_DIR       directory for the downloaded files

usage: python scripts/download_sessions.py [--dry-run] 2026-01-01 2026-12-18
"""

from datetime import date, datetime, timedelta

import click
import databento as db

from plutos import cme
from plutos.marketdata import download_session

PRODUCT_CODE = 'MNQ'
SATURDAY = 5
ISO_DATE = click.DateTime(formats=["%Y-%m-%d"])


def days(first: date, last: date):
    """ all days of the period, the last one is included """
    while first <= last:
        yield first
        first += timedelta(days=1)


def number_of_trades(client: db.Historical, symbol: str, day: date) -> int:
    start, end = cme.session(day)
    return client.metadata.get_record_count(
        dataset="GLBX.MDP3", symbols=symbol, schema="tbbo", start=start, end=end)


def download_sessions(first: date, last: date, dry_run: bool = False):
    """ download all sessions from first to last (included) """
    client = db.Historical()
    for day in days(first, last):
        if day.weekday() >= SATURDAY:
            continue

        symbol = cme.active_symbol(PRODUCT_CODE, day)
        n_trades = number_of_trades(client, symbol, day)
        if n_trades == 0:
            click.echo(f"{day} {day:%a} {symbol}  no trading day")
            continue

        click.echo(f"{day} {day:%a} {symbol}  {n_trades:9,d} trades", nl=dry_run)
        if not dry_run:
            data = download_session(PRODUCT_CODE, day)
            click.echo("  already there" if data is None else f"  {data.nbytes:,d} bytes downloaded")


@click.command()
@click.argument('first', type=ISO_DATE)
@click.argument('last', type=ISO_DATE)
@click.option('--dry-run', is_flag=True, help="only show the trading days, download nothing")
def download_sessions_cmd(first: datetime, last: datetime, dry_run: bool):
    """ download all sessions from FIRST to LAST (included) """
    download_sessions(first.date(), last.date(), dry_run)


if __name__ == '__main__':
    download_sessions_cmd()
