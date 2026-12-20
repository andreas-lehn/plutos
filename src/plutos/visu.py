import pandas as pd
import numpy as np
import mplfinance as mpf
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from scipy.signal import find_peaks
import io
import click
from . import marketdata

@click.command()
@click.argument('chart_file', type=click.File('r', encoding='utf-8'), help="chart file")
@click.option('-s', '--start', type=int, default=0, help="start offset (sec) of candle in charts file")
@click.option('-n', '--num-candles', type=int, help="number of candles to be drawn into chart")
def show(chart_file: io.TextIOWrapper, start:int, num_candles: int): 
    """ show chart diagram """

    df_sticks = pd.read_csv(chart_file)
    if num_candles:
        df_sticks = df_sticks.iloc[start:start + num_candles]
    else:
        df_sticks = df_sticks.iloc[start:]

    df_sticks['open'] = df_sticks['open'] / 4
    df_sticks['low'] = df_sticks['low'] / 4
    df_sticks['average'] = df_sticks['average'] / 4
    df_sticks['high'] = df_sticks['high'] / 4
    df_sticks['close'] = df_sticks['close'] / 4
    df_sticks['Date'] = pd.to_datetime(df_sticks['timestamp'], unit='s')
    df_sticks.set_index('Date', inplace=True)
    df_sticks.sort_index(inplace=True)
    df_sticks.rename(columns={
                        'open': 'Open',
                        'low': 'Low',
                        'high': 'High',
                        'close': 'Close',
                        'volume': 'Volume',
                    }, inplace=True)

    n_sticks = len(df_sticks)
    markersize  = max(2.0, 600.0 / n_sticks)
    markerwidth = max(0.5, 30.0 / n_sticks)

    additional_plots = []
    if 'average' in df_sticks.columns:
        additional_plots.append(mpf.make_addplot(df_sticks['average'], type='scatter', color='grey', marker='o', markersize=markersize, panel=0))

    for average in ['ema_fast', 'ema_slow']:
        if average in df_sticks.columns:
            df_sticks[average] = df_sticks[average] / 4
            additional_plots.append(mpf.make_addplot(df_sticks[average], width=0.6, panel=0))

    for swing in ['swing_low', 'swing_high']:
        if swing in df_sticks.columns:
            marker = '1' if swing == 'swing_high' else '2'
            df_sticks[swing] = df_sticks[swing] / 4
            additional_plots.append(mpf.make_addplot(df_sticks[swing], type="scatter", marker=marker, color="grey", linewidths=0.5, panel=0))

    # point of control and value area of the last hour
    for level, width in [('poc', 1.2), ('value_area_low', 0.6), ('value_area_high', 0.6)]:
        if level in df_sticks.columns:
            df_sticks[level] = df_sticks[level] / 4
            additional_plots.append(mpf.make_addplot(df_sticks[level], type='step', stepwhere='mid', color='purple', width=width, panel=0, secondary_y=False))

    next_panel = 2
    if 'contracts' in df_sticks.columns:
        additional_plots.append(mpf.make_addplot(df_sticks['contracts'], type='bar', width=0.5, panel=next_panel))
        next_panel += 1

    # labeler: result of a trade entered at this candle (ticks, profit up, loss down)
    results = [(c, color) for c, color in [('result_long', 'blue'), ('result_short', 'red')]
               if c in df_sticks.columns and df_sticks[c].notna().any()]
    for column, color in results:
        additional_plots.append(mpf.make_addplot(df_sticks[column], type='bar', width=0.8, color=color, alpha=0.5,
                                                 panel=next_panel, ylabel='result'))
    if results:
        zero = pd.Series(0, index=df_sticks.index)
        additional_plots.append(mpf.make_addplot(zero, color='grey', width=0.5, panel=next_panel))

    if {'stop_loss', 'entry', 'exit', 'contracts'} <= set(df_sticks.columns):
        # the stop set at the end of candle n-1 is the one that is active during candle n
        active_stop = df_sticks['stop_loss'].shift(1) / 4
        if active_stop.notna().any():
            additional_plots.append(mpf.make_addplot(active_stop.values, type='scatter', marker='_', color='dimgrey', markersize=4*markersize, panel=0))

        # entry: decided at candle n, filled at the open of candle n+1
        entered = df_sticks['entry'].shift(1, fill_value=False).astype(bool)
        entry_side = df_sticks['contracts'].shift(1)
        # exit: stop out at the active stop
        exit_price = active_stop
        exited = df_sticks['exit'].astype(bool)
        exit_side = df_sticks['contracts'].shift(1)   # position held before the exit

        buy  = np.where(entered & (entry_side > 0), df_sticks['Open'], np.where(exited & (exit_side < 0), exit_price, np.nan))
        sell = np.where(entered & (entry_side < 0), df_sticks['Open'], np.where(exited & (exit_side > 0), exit_price, np.nan))
        for prices, marker, color in [(buy, '^', 'blue'), (sell, 'v', 'gold')]:
            if not np.isnan(prices).all():
                additional_plots.append(mpf.make_addplot(prices, type='scatter', marker=marker, color=color, edgecolors='black', linewidths=0.5, markersize=6*markersize, panel=0))

    if 'target_long' in df_sticks.columns:
        df_sticks["long"]  = np.where(df_sticks["target_long"], df_sticks["Low"] - 2, np.nan)
        if df_sticks["long"].notna().any():
            additional_plots.append(mpf.make_addplot(df_sticks["long"].values, type="scatter", marker="^", color="lightskyblue", edgecolors="black", linewidths=0.5, markersize=4*markersize, panel=0))

    if 'target_short' in df_sticks.columns:
        df_sticks["short"] = np.where(df_sticks["target_short"], df_sticks["High"] + 2, np.nan)
        if df_sticks["short"].notna().any():
            additional_plots.append(mpf.make_addplot(df_sticks["short"], type="scatter", marker="v", color="khaki", edgecolors="black", linewidths=0.5, markersize=4*markersize, panel=0))
        
    if 'target_trade' in df_sticks.columns:
        df_sticks["trade"]  = np.where(df_sticks["target_trade"] == False, df_sticks["average"], np.nan)
        if df_sticks["trade"].notna().any():
            additional_plots.append(mpf.make_addplot(df_sticks["trade"].values, type="scatter", marker="o", color="red", edgecolors="black", linewidths=0.5, markersize=4*markersize, panel=0))
        
    if 'signal_long' in df_sticks.columns:
        df_sticks["s_long"]  = np.where(df_sticks["signal_long"], df_sticks["Low"] - 4, np.nan)
        if df_sticks["s_long"].notna().any():
            additional_plots.append(mpf.make_addplot(df_sticks["s_long"].values, type="scatter", marker="^", color="white", edgecolors="black", linewidths=0.5, markersize=4*markersize, panel=0))

    if 'signal_short' in df_sticks.columns:
        df_sticks["s_short"] = np.where(df_sticks["signal_short"], df_sticks["High"] + 4, np.nan)
        if df_sticks["s_short"].notna().any():
            additional_plots.append(mpf.make_addplot(df_sticks["s_short"], type="scatter", marker="v", color="black", edgecolors="black", linewidths=0.5, markersize=4*markersize, panel=0))

    # 3. Candlestick-Basisplot erstellen und Achsen abfangen
    fig, axlist = mpf.plot(
        df_sticks, 
        type='candle', 
        #title=chart_file,
        volume=True,
        volume_panel=1,
        panel_ratios=(5,1),
        addplot=additional_plots,
        datetime_format='%H:%M:%S', # Zeigt Stunden:Minuten auf der X-Achse
        returnfig=True,
        figsize=(16, 9),
    )

    ax_main = axlist[0]  # Oberer Hauptplot (Kerzen)

    # order flow: bought (green, left half) and sold (red, right half) volume drawn over the volume bar
    if 'delta' in df_sticks.columns:
        ax_volume = axlist[2]
        width = ax_volume.patches[0].get_width() if ax_volume.patches else 0.8
        x = np.arange(len(df_sticks))
        bought = (df_sticks['Volume'] + df_sticks['delta']) / 2
        sold   = (df_sticks['Volume'] - df_sticks['delta']) / 2
        ax_volume.bar(x - width / 4, bought, width=width / 2, color='green', alpha=0.8, zorder=3)
        ax_volume.bar(x + width / 4, sold,   width=width / 2, color='red',   alpha=0.8, zorder=3)
    ax_overlay = ax_main.twiny()
    ax_overlay.get_xaxis().set_visible(False)

    # 2. ZWEITE CSV: Volumen-Profil (Volumen pro Preis) laden
    click.echo(f"chart file is '{chart_file}'")
    file_parts = marketdata.parse_path(chart_file.name)
    file_parts['content'] = 'volume-profile'
    profile_file = marketdata.assemble_path(file_parts)
    if profile_file.exists():
        click.echo(f"profile file is '{profile_file}'")
        with open(profile_file, 'r', encoding='utf-8'):
            df_prof = pd.read_csv(profile_file)
            df_prof['price'] = df_prof['price'] / 4
            max_vol_wert = df_prof['volume'].max()


            # 4. BREITE DER HORIZONTALEN BALKEN SKALIEREN
            # Wir ermitteln die zeitliche Breite des Charts, damit die Balken nicht zu lang werden
            x_min, x_max = ax_main.get_xlim()
            chart_breite = x_max - x_min
            offset_ratio = abs(x_min) /chart_breite
            max_vol_limit = max_vol_wert * 10 # Balken nehmen maximal 25% der Chartbreite ein
            offset = 0 # -(max_vol_limit * offset_ratio) / 2
            ax_overlay.set_xlim(offset, max_vol_limit)

            # 5. DIE HORIZONTALEN BALKEN AUS DER ZWEITEN CSV EINZEICHNEN
            # Wir bestimmen die Höhe eines einzelnen Balkens dynamisch aus den Preisabständen
            if len(df_prof) > 1:
                balken_hoehe = (df_prof['price'].iloc[1] - df_prof['price'].iloc[0]) # * 0.8
            else:
                balken_hoehe = 0.5

            ax_overlay.barh(
                y=df_prof['price'],             # Y-Position: Die Preise aus der zweiten CSV
                width=df_prof['volume'],       # X-Länge: Das skalierte Volumen
                height=balken_hoehe,            # Dicke der Balken
                color='#1f77b4',
                alpha=0.5,                     # Transparent, damit die Kerzen sichtcandle bleiben
                align='center',
            )
            ax_overlay.plot(df_prof['smooth_volume'], df_prof['price'], color='#1f77b4', linewidth=1)

            # ==========================================
            # 4.5 PEAK DETECTION & S/R-LINIEN EINZEICHNEN
            # ==========================================

            # 1. Mathematische Peaks (HVNs) auf der geglätteten Kurve finden
            # distance=5 verhindert, dass Linien zu nah beieinanderliegen
            # prominence filtert das Rauschen (nur Peaks, die mind. 5% des Max-Volumens herausragen)
            smoothed_volumes = df_prof['smooth_volume']
            prices = df_prof['price']

            min_prominence = smoothed_volumes.max() * 0.05
            peaks, _ = find_peaks(smoothed_volumes, distance=5, prominence=min_prominence)

            # Die exakten Preise der Peaks extrahieren
            sr_levels = prices[peaks]

            # 2. Die Linien direkt in das Candlestick-Diagramm (ax_candles) zeichnen
            for level in sr_levels:
                # axhline zieht eine Linie quer über die gesamte Breite der Kerzen-Achse
                ax_main.axhline(
                    y=level, 
                    color='#1f77b4',
                    linestyle='--',           # Gestrichelte Linie
                    linewidth=1,            # Dezente Linienstärke
                    alpha=0.5,
                )
            
    # Den fertig modifizierten Chart anzeigen
    plt.show()

if __name__ == "__main__":
    show()
