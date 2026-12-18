#!/bin/sh
# compute all tables for all days and the overview
#
# usage: analysis/run_all.sh OUT_DIR [KEY=VALUE ...]
#   e.g. analysis/run_all.sh ../data/analysis/c12
#        analysis/run_all.sh ../data/analysis/c60 CANDLE_SIZE=60 RISK=100
#
# run from the project root. Market data is read from ../data/bento.
set -e
OUT=$1; shift
A=analysis
BENTO=../data/bento
PAR=${PAR:-8}
mkdir -p $OUT/out $OUT/sit $OUT/flow $OUT/prof

# jobs: one line per script and day; profile.py needs the previous trading day
ls $BENTO/*_trades.dbn | awk -F_ '{print $(NF-1), $0}' | sort | awk -v O=$OUT -v A=$A '
    BEGIN { prev = "-" }
    {
        f = $2; n = split(f, p, "/"); b = p[n]; sub(/_trades.dbn/, "", b)
        print A"/entries.py",   f, O"/out/"b"_entries.csv"
        print A"/situation.py", f, O"/sit/"b"_situation.csv"
        print A"/orderflow.py", f, O"/flow/"b"_flow.csv"
        print A"/profile.py",   f, prev, O"/prof/"b"_profile.csv"
        prev = f
    }' > $OUT/jobs.txt

xargs -P $PAR -L 1 sh -c 'uv run python -I '$A'/run_with.py '"$*"' "$@" >/dev/null 2>&1 || echo "FEHLER: $@"' sh < $OUT/jobs.txt
uv run python -I $A/analyze.py $OUT/out
