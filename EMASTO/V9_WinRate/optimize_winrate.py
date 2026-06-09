import pandas as pd
import numpy as np
import os
import glob
import math

def load_data(data_folder):
    files = sorted(glob.glob(os.path.join(data_folder, 'DAT_MT_XAUUSD_M1_2025*.csv')))
    dfs = []
    for f in files:
        df = pd.read_csv(f, names=['Date', 'Time', 'Open', 'High', 'Low', 'Close', 'Volume'])
        dfs.append(df)
    
    df = pd.concat(dfs, ignore_index=True)
    df['Datetime'] = pd.to_datetime(df['Date'] + ' ' + df['Time'])
    df.set_index('Datetime', inplace=True)
    df = df[~df.index.duplicated(keep='last')]
    df.drop(columns=['Date', 'Time'], inplace=True)
    return df

def calculate_pa(df):
    body = abs(df['Open'] - df['Close'])
    tail_lower = df[['Open', 'Close']].min(axis=1) - df['Low']
    tail_upper = df['High'] - df[['Open', 'Close']].max(axis=1)
    
    bull_pinbar = (tail_lower > 2 * body) & (tail_upper < body)
    prev_bearish = df['Close'].shift(1) < df['Open'].shift(1)
    bull_engulfing = prev_bearish & (df['Close'] > df['Open'].shift(1)) & (df['Open'] < df['Close'].shift(1))
    prev2_bearish = df['Close'].shift(2) < df['Open'].shift(2)
    bull_2c_engulfing = prev2_bearish & (df['Close'] > df['Open'].shift(2))
    df['PA_Bullish'] = bull_pinbar | bull_engulfing | bull_2c_engulfing
    
    bear_pinbar = (tail_upper > 2 * body) & (tail_lower < body)
    prev_bullish = df['Close'].shift(1) > df['Open'].shift(1)
    bear_engulfing = prev_bullish & (df['Close'] < df['Open'].shift(1)) & (df['Open'] > df['Close'].shift(1))
    prev2_bullish = df['Close'].shift(2) > df['Open'].shift(2)
    bear_2c_engulfing = prev2_bullish & (df['Close'] < df['Open'].shift(2))
    df['PA_Bearish'] = bear_pinbar | bear_engulfing | bear_2c_engulfing
    return df

def run_backtest(df, htf_filter=False, deep_pullback=False, dynamic_sl=False, vol_confirm=False):
    spread = 0.200
    print("Calculating indicators...")
    
    # 15m HTF Data
    df_15m = df.resample('15min').agg({'Close': 'last'}).dropna()
    df_15m['EMA_50_15m'] = df_15m['Close'].ewm(span=50, adjust=False).mean()
    df_15m['EMA_100_15m'] = df_15m['Close'].ewm(span=100, adjust=False).mean()
    
    # 5m Data
    df_5m = df.resample('5min').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    df_5m['EMA_50'] = df_5m['Close'].ewm(span=50, adjust=False).mean()
    df_5m['EMA_100'] = df_5m['Close'].ewm(span=100, adjust=False).mean()
    
    # 5m Stochastic
    low_min_5m = df_5m['Low'].rolling(window=5).min()
    high_max_5m = df_5m['High'].rolling(window=5).max()
    df_5m['Stoch_K_Fast'] = 100 * (df_5m['Close'] - low_min_5m) / (high_max_5m - low_min_5m)
    df_5m['Stoch_K'] = df_5m['Stoch_K_Fast'].rolling(window=3).mean()
    df_5m['Stoch_D'] = df_5m['Stoch_K'].rolling(window=3).mean()
    
    # Calculate TR and ATR
    df_5m['H-L'] = df_5m['High'] - df_5m['Low']
    df_5m['H-pC'] = abs(df_5m['High'] - df_5m['Close'].shift(1))
    df_5m['L-pC'] = abs(df_5m['Low'] - df_5m['Close'].shift(1))
    df_5m['TR'] = df_5m[['H-L', 'H-pC', 'L-pC']].max(axis=1)
    df_5m['ATR'] = df_5m['TR'].rolling(14).mean()

    # Align 15m to 5m
    df_5m = df_5m.join(df_15m[['EMA_50_15m', 'EMA_100_15m']].shift(1))
    df_5m['EMA_50_15m'] = df_5m['EMA_50_15m'].ffill()
    df_5m['EMA_100_15m'] = df_5m['EMA_100_15m'].ffill()

    df_5m_shifted = df_5m.shift(1)
    df['EMA_50_5m'] = df_5m_shifted['EMA_50'].reindex(df.index, method='ffill')
    df['EMA_100_5m'] = df_5m_shifted['EMA_100'].reindex(df.index, method='ffill')
    df['Stoch_K_5m'] = df_5m_shifted['Stoch_K'].reindex(df.index, method='ffill')
    df['Stoch_D_5m'] = df_5m_shifted['Stoch_D'].reindex(df.index, method='ffill')
    df['ATR_5m'] = df_5m_shifted['ATR'].reindex(df.index, method='ffill')
    
    df['EMA_50_15m'] = df_5m_shifted['EMA_50_15m'].reindex(df.index, method='ffill')
    df['EMA_100_15m'] = df_5m_shifted['EMA_100_15m'].reindex(df.index, method='ffill')
    
    df['Open_5m'] = df_5m_shifted['Open'].reindex(df.index, method='ffill')
    df['High_5m'] = df_5m_shifted['High'].reindex(df.index, method='ffill')
    df['Low_5m'] = df_5m_shifted['Low'].reindex(df.index, method='ffill')
    df['Close_5m'] = df_5m_shifted['Close'].reindex(df.index, method='ffill')
    
    # 1m EMAs & Volume MA
    df['EMA_12'] = df['Close'].ewm(span=12, adjust=False).mean()
    df['EMA_26'] = df['Close'].ewm(span=26, adjust=False).mean()
    df['Vol_MA20'] = df['Volume'].rolling(20).mean()
    
    # Fractals N=3
    is_highest = (df['High'] > df['High'].shift(1)) & (df['High'] > df['High'].shift(2)) & (df['High'] > df['High'].shift(3)) & \
                 (df['High'] > df['High'].shift(-1)) & (df['High'] > df['High'].shift(-2)) & (df['High'] > df['High'].shift(-3))
    is_lowest = (df['Low'] < df['Low'].shift(1)) & (df['Low'] < df['Low'].shift(2)) & (df['Low'] < df['Low'].shift(3)) & \
                (df['Low'] < df['Low'].shift(-1)) & (df['Low'] < df['Low'].shift(-2)) & (df['Low'] < df['Low'].shift(-3))
    
    df['Is_Fractal_High'] = False
    df['Is_Fractal_Low'] = False
    df.loc[is_highest, 'Is_Fractal_High'] = True
    df.loc[is_lowest, 'Is_Fractal_Low'] = True
    
    df['Last_Fractal_High'] = np.nan
    df['Last_Fractal_Low'] = np.nan
    df.loc[is_highest.shift(3).fillna(False), 'Last_Fractal_High'] = df['High'].shift(3)
    df.loc[is_lowest.shift(3).fillna(False), 'Last_Fractal_Low'] = df['Low'].shift(3)
    df['Last_Fractal_High'] = df['Last_Fractal_High'].ffill()
    df['Last_Fractal_Low'] = df['Last_Fractal_Low'].ffill()
    
    # PA
    df = calculate_pa(df)
    
    print("Running simulation...")
    trades = []
    in_position = False
    current_trade = {}
    
    state = 0
    trend_5m = 0
    current_wave_extreme = 0
    bos_level = np.nan
    pa_ready = False
    sto_ready = False
    
    df['State'] = 0
    df['BOS_Level'] = np.nan
    
    dates = df.index
    arr_high = df['High'].values
    arr_low = df['Low'].values
    arr_close = df['Close'].values
    arr_vol = df['Volume'].values
    arr_vol_ma20 = df['Vol_MA20'].values
    arr_high_5m = df['High_5m'].values
    arr_low_5m = df['Low_5m'].values
    arr_close_5m = df['Close_5m'].values
    
    arr_ema50_5m = df['EMA_50_5m'].values
    arr_ema100_5m = df['EMA_100_5m'].values
    arr_ema50_15m = df['EMA_50_15m'].values
    arr_ema100_15m = df['EMA_100_15m'].values
    arr_ema12 = df['EMA_12'].values
    arr_ema26 = df['EMA_26'].values
    arr_stok_5m = df['Stoch_K_5m'].values
    arr_stod_5m = df['Stoch_D_5m'].values
    arr_atr_5m = df['ATR_5m'].values
    arr_fractal_high = df['Last_Fractal_High'].values
    arr_fractal_low = df['Last_Fractal_Low'].values
    arr_pa_bullish = df['PA_Bullish'].values
    arr_pa_bearish = df['PA_Bearish'].values
    
    state_arr = np.zeros(len(df))
    bos_arr = np.full(len(df), np.nan)
    
    for i in range(2, len(df)):
        if np.isnan(arr_ema100_5m[i]) or np.isnan(arr_stod_5m[i]) or np.isnan(arr_fractal_high[i]) or np.isnan(arr_ema100_15m[i]):
            continue
            
        current_trend = 1 if arr_ema50_5m[i] > arr_ema100_5m[i] else -1
        if current_trend != trend_5m:
            state = 0
            pa_ready = False
            sto_ready = False
            trend_5m = current_trend
            current_wave_extreme = arr_high_5m[i] if current_trend == 1 else arr_low_5m[i]
            bos_level = np.nan
            
        if trend_5m == 1:
            if deep_pullback:
                touched_zone = (arr_low[i] <= arr_ema100_5m[i])
            else:
                touched_zone = (arr_low[i] <= max(arr_ema50_5m[i], arr_ema100_5m[i]))
        else:
            if deep_pullback:
                touched_zone = (arr_high[i] >= arr_ema100_5m[i])
            else:
                touched_zone = (arr_high[i] >= min(arr_ema50_5m[i], arr_ema100_5m[i]))
        
        if trend_5m == 1:
            if state == 0:
                current_wave_extreme = max(current_wave_extreme, arr_high_5m[i])
                if touched_zone:
                    bos_level = current_wave_extreme
                    state = 1
            elif state == 1:
                if arr_close_5m[i] > bos_level:
                    state = 2
                    current_wave_extreme = arr_high_5m[i]
            elif state == 2:
                current_wave_extreme = max(current_wave_extreme, arr_high_5m[i])
                if arr_stok_5m[i] < 20:
                    sto_ready = True
                if touched_zone:
                    bos_level = current_wave_extreme
                    state = 3
                    pa_ready = False
            elif state == 3:
                if arr_close_5m[i] > bos_level:
                    state = 2
                    current_wave_extreme = arr_high_5m[i]
                
                pa_valid = arr_pa_bullish[i]
                if vol_confirm and pa_valid:
                    pa_valid = (arr_vol[i] > arr_vol_ma20[i])
                
                if pa_valid:
                    pa_ready = True
                
                if arr_stok_5m[i] < 20:
                    sto_ready = True
                    
        elif trend_5m == -1:
            if state == 0:
                current_wave_extreme = min(current_wave_extreme, arr_low_5m[i])
                if touched_zone:
                    bos_level = current_wave_extreme
                    state = 1
            elif state == 1:
                if arr_close_5m[i] < bos_level:
                    state = 2
                    current_wave_extreme = arr_low_5m[i]
            elif state == 2:
                current_wave_extreme = min(current_wave_extreme, arr_low_5m[i])
                if arr_stok_5m[i] > 80:
                    sto_ready = True
                if touched_zone:
                    bos_level = current_wave_extreme
                    state = 3
                    pa_ready = False
            elif state == 3:
                if arr_close_5m[i] < bos_level:
                    state = 2
                    current_wave_extreme = arr_low_5m[i]
                
                pa_valid = arr_pa_bearish[i]
                if vol_confirm and pa_valid:
                    pa_valid = (arr_vol[i] > arr_vol_ma20[i])
                
                if pa_valid:
                    pa_ready = True
                
                if arr_stok_5m[i] > 80:
                    sto_ready = True
                    
        state_arr[i] = state
        bos_arr[i] = bos_level
                    
        if in_position:
            if current_trade['Type'] == 'BUY':
                if arr_high[i] >= current_trade['Entry_Price'] + 2.0 * current_trade['Risk']:
                    current_trade['SL'] = max(current_trade['SL'], current_trade['Entry_Price'])
                    
                if arr_low[i] <= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['SL']
                    current_trade['PnL'] = current_trade['SL'] - current_trade['Entry_Price']
                    current_trade['PnL_USD'] = current_trade['PnL'] * current_trade['Lot'] * 100
                    current_trade['Reason'] = 'SL' if current_trade['SL'] < current_trade['Entry_Price'] else 'BE'
                    trades.append(current_trade)
                    in_position = False
                elif arr_high[i] >= current_trade['TP']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['TP']
                    current_trade['PnL'] = current_trade['TP'] - current_trade['Entry_Price']
                    current_trade['PnL_USD'] = current_trade['PnL'] * current_trade['Lot'] * 100
                    current_trade['Reason'] = 'TP'
                    trades.append(current_trade)
                    in_position = False
            elif current_trade['Type'] == 'SELL':
                if arr_low[i] + spread <= current_trade['Entry_Price'] - 2.0 * current_trade['Risk']:
                    current_trade['SL'] = min(current_trade['SL'], current_trade['Entry_Price'] + spread)
                    
                if arr_high[i] + spread >= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['SL'] - spread
                    current_trade['PnL'] = current_trade['Entry_Price'] - current_trade['SL']
                    current_trade['PnL_USD'] = current_trade['PnL'] * current_trade['Lot'] * 100
                    current_trade['Reason'] = 'SL' if current_trade['SL'] > current_trade['Entry_Price'] + spread else 'BE'
                    trades.append(current_trade)
                    in_position = False
                elif arr_low[i] + spread <= current_trade['TP']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['TP'] - spread
                    current_trade['PnL'] = current_trade['Entry_Price'] - current_trade['TP']
                    current_trade['PnL_USD'] = current_trade['PnL'] * current_trade['Lot'] * 100
                    current_trade['Reason'] = 'TP'
                    trades.append(current_trade)
                    in_position = False
                    
        if not in_position and state == 3 and pa_ready and sto_ready:
            # Baseline V8 Filter
            if arr_atr_5m[i] < 1.0:
                continue
                
            if trend_5m == 1:
                if htf_filter and arr_ema50_15m[i] <= arr_ema100_15m[i]:
                    continue
                    
                if arr_ema12[i] > arr_ema26[i]:
                    if arr_stok_5m[i] > arr_stod_5m[i]:
                        entry = arr_close[i] + spread
                        buffer = 0.5 * arr_atr_5m[i] if dynamic_sl else 0.500
                        sl = arr_fractal_low[i] - buffer
                        risk = entry - sl
                        if risk > 0 and risk < 30: 
                            lot_size = math.floor((20.0 / (risk * 100)) * 100) / 100.0
                            if lot_size < 0.01: lot_size = 0.01
                            
                            tp = entry + 3.0 * risk
                            current_trade = {'Type': 'BUY', 'Entry_Time': dates[i], 'Entry_Price': entry, 'SL': sl, 'TP': tp, 'Risk': risk, 'Lot': lot_size, 'Entry_Index': i, 'Initial_SL': sl}
                            in_position = True
                            state = 1
                            pa_ready = False
                            sto_ready = False
            elif trend_5m == -1:
                if htf_filter and arr_ema50_15m[i] >= arr_ema100_15m[i]:
                    continue
                    
                if arr_ema12[i] < arr_ema26[i]:
                    if arr_stok_5m[i] < arr_stod_5m[i]:
                        entry = arr_close[i]
                        buffer = 0.5 * arr_atr_5m[i] if dynamic_sl else 0.500
                        sl = arr_fractal_high[i] + spread + buffer
                        risk = sl - entry
                        if risk > 0 and risk < 30:
                            lot_size = math.floor((20.0 / (risk * 100)) * 100) / 100.0
                            if lot_size < 0.01: lot_size = 0.01
                            
                            tp = entry - 3.0 * risk
                            current_trade = {'Type': 'SELL', 'Entry_Time': dates[i], 'Entry_Price': entry, 'SL': sl, 'TP': tp, 'Risk': risk, 'Lot': lot_size, 'Entry_Index': i, 'Initial_SL': sl}
                            in_position = True
                            state = 1
                            pa_ready = False
                            sto_ready = False

    df['State'] = state_arr
    df['BOS_Level'] = bos_arr
    return pd.DataFrame(trades), df

def calculate_statistics(trades_df):
    if len(trades_df) == 0:
        return {"Error": "No trades executed."}
    
    total_trades = len(trades_df)
    profitable_trades = len(trades_df[trades_df['PnL_USD'] > 0])
    losing_trades = len(trades_df[trades_df['PnL_USD'] < 0])
    be_trades = len(trades_df[trades_df['PnL_USD'] == 0])
    
    win_rate = (profitable_trades / total_trades) * 100
    non_loss_rate = ((profitable_trades + be_trades) / total_trades) * 100
    
    gross_profit = trades_df[trades_df['PnL_USD'] > 0]['PnL_USD'].sum()
    gross_loss = abs(trades_df[trades_df['PnL_USD'] < 0]['PnL_USD'].sum())
    net_profit = gross_profit - gross_loss
    profit_factor = gross_profit / gross_loss if gross_loss != 0 else float('inf')
    
    cumulative_pnl = trades_df['PnL_USD'].cumsum()
    max_drawdown = (cumulative_pnl.cummax() - cumulative_pnl).max()
    
    avg_trade = net_profit / total_trades
    
    stats = {
        "Total Trades": total_trades,
        "Profitable Trades": profitable_trades,
        "Break-Even Trades": be_trades,
        "Losing Trades": losing_trades,
        "Win Rate (%)": round(win_rate, 2),
        "Non-Loss Rate (%)": round(non_loss_rate, 2),
        "Gross Profit": round(gross_profit, 2),
        "Gross Loss": round(gross_loss, 2),
        "Net Profit": round(net_profit, 2),
        "Profit Factor": round(profit_factor, 2),
        "Max Drawdown": round(max_drawdown, 2),
        "Avg Trade": round(avg_trade, 2)
    }
    return stats

if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    print("Loading data...")
    df = load_data('../../data/')
    print(f"Data loaded: {len(df)} rows.\n")
    
    tests = [
        {"name": "Base V8 Final (SL Buf 0.5 + ATR > 1.0)", "htf": False, "dp": False, "dsl": False, "vol": False},
        {"name": "Test 1: HTF Trend (15m)", "htf": True, "dp": False, "dsl": False, "vol": False},
        {"name": "Test 2: Deep Pullback (EMA100)", "htf": False, "dp": True, "dsl": False, "vol": False},
        {"name": "Test 3: Dynamic SL (0.5 * ATR)", "htf": False, "dp": False, "dsl": True, "vol": False},
        {"name": "Test 4: Vol Confirmation (>MA20)", "htf": False, "dp": False, "dsl": False, "vol": True}
    ]
    
    results = []
    
    for t in tests:
        print(f"Running {t['name']}...")
        trades_df, _ = run_backtest(df.copy(), htf_filter=t['htf'], deep_pullback=t['dp'], dynamic_sl=t['dsl'], vol_confirm=t['vol'])
        stats = calculate_statistics(trades_df)
        stats['Test Name'] = t['name']
        results.append(stats)
        
    print("\n" + "="*50)
    print("=== OPTIMIZATION RESULTS (V9 WIN RATE) ===")
    print("="*50)
    for res in results:
        print(f"\n{res['Test Name']}")
        if "Error" in res:
            print(res["Error"])
        else:
            print(f"Win Rate: {res.get('Win Rate (%)', 'N/A')}% | Non-Loss Rate: {res.get('Non-Loss Rate (%)', 'N/A')}%")
            print(f"Net Profit: ${res.get('Net Profit', 'N/A')} | Max DD: ${res.get('Max Drawdown', 'N/A')} | Total Trades: {res.get('Total Trades', 'N/A')}")
