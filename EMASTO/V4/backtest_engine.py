import pandas as pd
import numpy as np
import os
import glob

def load_data(data_folder):
    files = sorted(glob.glob(os.path.join(data_folder, 'DAT_MT_XAUUSD_M1_2026*.csv')))
    dfs = []
    for f in files:
        df = pd.read_csv(f, names=['Date', 'Time', 'Open', 'High', 'Low', 'Close', 'Volume'])
        dfs.append(df)
    
    df = pd.concat(dfs, ignore_index=True)
    df['Datetime'] = pd.to_datetime(df['Date'] + ' ' + df['Time'])
    df.set_index('Datetime', inplace=True)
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

def run_backtest(df, spread=0.200):
    print("Calculating indicators...")
    # 15m Data
    df_15m = df.resample('15min').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    df_15m['EMA_50'] = df_15m['Close'].ewm(span=50, adjust=False).mean()
    df_15m['EMA_100'] = df_15m['Close'].ewm(span=100, adjust=False).mean()
    
    df_15m_shifted = df_15m.shift(1)
    df['EMA_50_15m'] = df_15m_shifted['EMA_50'].reindex(df.index, method='ffill')
    df['EMA_100_15m'] = df_15m_shifted['EMA_100'].reindex(df.index, method='ffill')
    
    df['Open_15m'] = df_15m_shifted['Open'].reindex(df.index, method='ffill')
    df['High_15m'] = df_15m_shifted['High'].reindex(df.index, method='ffill')
    df['Low_15m'] = df_15m_shifted['Low'].reindex(df.index, method='ffill')
    df['Close_15m'] = df_15m_shifted['Close'].reindex(df.index, method='ffill')
    
    # 1m EMAs & Stoch
    df['EMA_12'] = df['Close'].ewm(span=12, adjust=False).mean()
    df['EMA_26'] = df['Close'].ewm(span=26, adjust=False).mean()
    
    low_min = df['Low'].rolling(window=9).min()
    high_max = df['High'].rolling(window=9).max()
    df['Stoch_K_Fast'] = 100 * (df['Close'] - low_min) / (high_max - low_min)
    df['Stoch_K'] = df['Stoch_K_Fast'].rolling(window=5).mean()
    df['Stoch_D'] = df['Stoch_K'].rolling(window=3).mean()
    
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
    
    # Previous Fractals
    df['Prev_Fractal_High'] = np.nan
    last_high_changed = df['Last_Fractal_High'] != df['Last_Fractal_High'].shift(1)
    df.loc[last_high_changed, 'Prev_Fractal_High'] = df['Last_Fractal_High'].shift(1)
    df['Prev_Fractal_High'] = df['Prev_Fractal_High'].ffill()
    
    df['Prev_Fractal_Low'] = np.nan
    last_low_changed = df['Last_Fractal_Low'] != df['Last_Fractal_Low'].shift(1)
    df.loc[last_low_changed, 'Prev_Fractal_Low'] = df['Last_Fractal_Low'].shift(1)
    df['Prev_Fractal_Low'] = df['Prev_Fractal_Low'].ffill()
    
    # PA
    df = calculate_pa(df)
    
    print("Running simulation V4...")
    trades = []
    in_position = False
    current_trade = {}
    pullback_touched = False
    pa_ready = False
    trend_15m = 0
    sto_ready = False
    
    dates = df.index
    arr_high = df['High'].values
    arr_low = df['Low'].values
    arr_close = df['Close'].values
    
    arr_ema50_15m = df['EMA_50_15m'].values
    arr_ema100_15m = df['EMA_100_15m'].values
    arr_ema12 = df['EMA_12'].values
    arr_ema26 = df['EMA_26'].values
    arr_stok = df['Stoch_K'].values
    arr_stod = df['Stoch_D'].values
    arr_fractal_high = df['Last_Fractal_High'].values
    arr_fractal_low = df['Last_Fractal_Low'].values
    arr_prev_fractal_high = df['Prev_Fractal_High'].values
    arr_prev_fractal_low = df['Prev_Fractal_Low'].values
    arr_pa_bullish = df['PA_Bullish'].values
    arr_pa_bearish = df['PA_Bearish'].values
    
    for i in range(2, len(df)):
        if np.isnan(arr_ema100_15m[i]) or np.isnan(arr_stod[i]) or np.isnan(arr_fractal_high[i]):
            continue
            
        current_trend = 1 if arr_ema50_15m[i] > arr_ema100_15m[i] else -1
        if current_trend != trend_15m:
            pullback_touched = False
            pa_ready = False
            sto_ready = False
            trend_15m = current_trend
            
        zone_high = max(arr_ema50_15m[i], arr_ema100_15m[i])
        zone_low = min(arr_ema50_15m[i], arr_ema100_15m[i])
        
        if arr_low[i] <= zone_high and arr_high[i] >= zone_low:
            pullback_touched = True
            
        if pullback_touched:
            if trend_15m == 1:
                if arr_pa_bullish[i]:
                    pa_ready = True
                if pa_ready and arr_stok[i] < 20:
                    sto_ready = True
            elif trend_15m == -1:
                if arr_pa_bearish[i]:
                    pa_ready = True
                if pa_ready and arr_stok[i] > 80:
                    sto_ready = True
                    
        if in_position:
            if current_trade['Type'] == 'BUY':
                if not current_trade.get('partial_closed', False):
                    # Check Partial TP (1:2)
                    if arr_high[i] >= current_trade['Partial_TP']:
                        current_trade['partial_closed'] = True
                        current_trade['partial_exit_price'] = current_trade['Partial_TP']
                        current_trade['partial_exit_time'] = dates[i]
                        # Move SL to BE immediately
                        current_trade['SL'] = max(current_trade['SL'], current_trade['Entry_Price'])
                
                if current_trade.get('partial_closed', False):
                    # Trail SL with Previous Fractal Low (only if it secures BE/Profit)
                    new_sl = arr_prev_fractal_low[i]
                    if not np.isnan(new_sl) and new_sl >= current_trade['Entry_Price']:
                        if new_sl > current_trade['SL']:
                            current_trade['SL'] = new_sl
                            
                # Check Exit via SL
                if arr_low[i] <= current_trade['SL']:
                    current_trade['trailing_exit_time'] = dates[i]
                    current_trade['trailing_exit_price'] = current_trade['SL']
                    if current_trade.get('partial_closed', False):
                        pnl1 = current_trade['partial_exit_price'] - current_trade['Entry_Price']
                        pnl2 = current_trade['trailing_exit_price'] - current_trade['Entry_Price']
                        current_trade['PnL'] = (pnl1 + pnl2) / 2
                        current_trade['Exit_Time'] = dates[i]
                        current_trade['Reason'] = 'Partial_&_Trailing'
                    else:
                        current_trade['PnL'] = current_trade['SL'] - current_trade['Entry_Price']
                        current_trade['Exit_Time'] = dates[i]
                        current_trade['Reason'] = 'SL'
                    trades.append(current_trade)
                    in_position = False
                    
            elif current_trade['Type'] == 'SELL':
                if not current_trade.get('partial_closed', False):
                    # Check Partial TP (1:2)
                    if arr_low[i] + spread <= current_trade['Partial_TP']:
                        current_trade['partial_closed'] = True
                        current_trade['partial_exit_price'] = current_trade['Partial_TP']
                        current_trade['partial_exit_time'] = dates[i]
                        # Move SL to BE immediately
                        current_trade['SL'] = min(current_trade['SL'], current_trade['Entry_Price'] - spread)
                
                if current_trade.get('partial_closed', False):
                    # Trail SL with Previous Fractal High
                    new_sl = arr_prev_fractal_high[i] + spread
                    if not np.isnan(new_sl) and new_sl <= current_trade['Entry_Price'] - spread:
                        if new_sl < current_trade['SL']:
                            current_trade['SL'] = new_sl
                            
                # Check Exit via SL
                if arr_high[i] + spread >= current_trade['SL']:
                    current_trade['trailing_exit_time'] = dates[i]
                    current_trade['trailing_exit_price'] = current_trade['SL'] - spread
                    if current_trade.get('partial_closed', False):
                        pnl1 = current_trade['Entry_Price'] - current_trade['partial_exit_price']
                        pnl2 = current_trade['Entry_Price'] - current_trade['trailing_exit_price']
                        current_trade['PnL'] = (pnl1 + pnl2) / 2
                        current_trade['Exit_Time'] = dates[i]
                        current_trade['Reason'] = 'Partial_&_Trailing'
                    else:
                        current_trade['PnL'] = current_trade['Entry_Price'] - current_trade['SL']
                        current_trade['Exit_Time'] = dates[i]
                        current_trade['Reason'] = 'SL'
                    trades.append(current_trade)
                    in_position = False
                    
            if not in_position:
                pullback_touched = False
                pa_ready = False
                sto_ready = False
                
        if not in_position and pullback_touched and pa_ready and sto_ready:
            if trend_15m == 1:
                if arr_ema12[i] > arr_ema26[i]:
                    if arr_stok[i-1] < arr_stod[i-1] and arr_stok[i] > arr_stod[i]:
                        entry = arr_close[i] + spread
                        sl = arr_fractal_low[i]
                        risk = entry - sl
                        if risk > 0 and risk < 30: 
                            partial_tp = entry + 2 * risk
                            current_trade = {'Type': 'BUY', 'Entry_Time': dates[i], 'Entry_Price': entry, 'Initial_SL': sl, 'SL': sl, 'Partial_TP': partial_tp, 'Risk': risk, 'Entry_Index': i}
                            in_position = True
            elif trend_15m == -1:
                if arr_ema12[i] < arr_ema26[i]:
                    if arr_stok[i-1] > arr_stod[i-1] and arr_stok[i] < arr_stod[i]:
                        entry = arr_close[i]
                        sl = arr_fractal_high[i] + spread
                        risk = sl - entry
                        if risk > 0 and risk < 30:
                            partial_tp = entry - 2 * risk
                            current_trade = {'Type': 'SELL', 'Entry_Time': dates[i], 'Entry_Price': entry, 'Initial_SL': sl, 'SL': sl, 'Partial_TP': partial_tp, 'Risk': risk, 'Entry_Index': i}
                            in_position = True

    return pd.DataFrame(trades), df

def calculate_statistics(trades_df):
    if len(trades_df) == 0:
        return {"Error": "No trades executed."}
    
    total_trades = len(trades_df)
    profitable_trades = len(trades_df[trades_df['PnL'] > 0])
    losing_trades = len(trades_df[trades_df['PnL'] <= 0])
    win_rate = (profitable_trades / total_trades) * 100
    
    gross_profit = trades_df[trades_df['PnL'] > 0]['PnL'].sum()
    gross_loss = abs(trades_df[trades_df['PnL'] <= 0]['PnL'].sum())
    net_profit = gross_profit - gross_loss
    profit_factor = gross_profit / gross_loss if gross_loss != 0 else float('inf')
    
    cumulative_pnl = trades_df['PnL'].cumsum()
    max_drawdown = (cumulative_pnl.cummax() - cumulative_pnl).max()
    
    avg_trade = net_profit / total_trades
    
    stats = {
        "Total Trades": total_trades,
        "Profitable Trades": profitable_trades,
        "Losing Trades": losing_trades,
        "Win Rate (%)": round(win_rate, 2),
        "Gross Profit": round(gross_profit, 2),
        "Gross Loss": round(gross_loss, 2),
        "Net Profit": round(net_profit, 2),
        "Profit Factor": round(profit_factor, 2),
        "Max Drawdown": round(max_drawdown, 2),
        "Avg Trade": round(avg_trade, 2)
    }
    return stats

if __name__ == "__main__":
    print("Loading data...")
    df = load_data('../data/')
    print(f"Data loaded: {len(df)} rows.")
    trades_df, processed_df = run_backtest(df)
    print("Backtest V4 finished.")
    
    trades_df.to_csv('trades_V4.csv', index=False)
    processed_df.to_pickle('processed_df_V4.pkl')
    
    stats = calculate_statistics(trades_df)
    print("\n=== Backtest Statistics V4 ===")
    for k, v in stats.items():
        print(f"{k}: {v}")
