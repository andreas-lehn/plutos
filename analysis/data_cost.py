""" ask Databento what historical data would cost. Nothing is bought or downloaded.
    usage: data_cost.py [START END]      default: the year before our first session, 2025-08-31 2026-08-31

    The API key is read from the environment variable DATABENTO_API_KEY.
    If it is not set, the script asks for it (the input is not shown and not stored). """
import getpass
import os
import sys
import databento as db

DATASET = 'GLBX.MDP3'       # CME Globex
SYMBOL = 'MNQ.v.0'          # always the MNQ contract with the highest volume
SCHEMAS = {
    'tbbo':     'each trade with best bid/ask: exact value area, order flow at the line',
    'trades':   'each trade, as used today: exact value area',
    'ohlcv-1s': '1 second bars: value area can only be approximated',
}
OUR_DAYS = ('2026-08-31', '2026-10-31')     # the sessions we already have as trades


def print_costs(client: db.Historical, start: str, end: str):
    """ costs and size of each schema; END is exclusive """
    print(f"\n{SYMBOL} from {start} to {end} (end exclusive)")
    for schema, description in SCHEMAS.items():
        query = dict(dataset=DATASET, symbols=SYMBOL, stype_in='continuous', schema=schema, start=start, end=end)
        try:
            cost = client.metadata.get_cost(**query)
            size = client.metadata.get_billable_size(**query)
            print(f"  {schema:9s} {cost:9.2f} USD  {size / 1e9:7.2f} GB   {description}")
        except db.BentoError as error:
            print(f"  {schema:9s} failed: {error}")


if __name__ == '__main__':
    if len(sys.argv) not in (1, 3):
        sys.exit(__doc__)
    start, end = sys.argv[1:] or ('2025-08-31', '2026-08-31')
    key = os.environ.get('DATABENTO_API_KEY') or getpass.getpass('Databento API key: ')
    client = db.Historical(key)
    print_costs(client, start, end)
    print_costs(client, *OUR_DAYS)
