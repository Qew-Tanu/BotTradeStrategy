import pandas as pd
import numpy as np
import os
import glob

def load_data(data_folder):
    # Load all 2026 data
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

def run_backtest(df, spread=0.200):
    # --- INDICATORS ---
    print("Calculating indicators...")
    # 15m EMAs
    df_15m = df.resample('15min').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    df_15m['EMA_50'] = df_15m['Close'].ewm(span=50, adjust=False).mean()
    df_15m['EMA_100'] = df_15m['Close'].ewm(span=100, adjust=False).mean()
    
    df_15m_shifted = df_15m[['EMA_50', 'EMA_100']].shift(1)
    df['EMA_50_15m'] = df_15m_shifted['EMA_50'].reindex(df.index, method='ffill')
    df['EMA_100_15m'] = df_15m_shifted['EMA_100'].reindex(df.index, method='ffill')
    
    # 1m EMAs
    df['EMA_12'] = df['Close'].ewm(span=12, adjust=False).mean()
    df['EMA_26'] = df['Close'].ewm(span=26, adjust=False).mean()
    
    # Stochastic 9, 5, 3
    low_min = df['Low'].rolling(window=9).min()
    high_max = df['High'].rolling(window=9).max()
    df['Stoch_K_Fast'] = 100 * (df['Close'] - low_min) / (high_max - low_min)
    df['Stoch_K'] = df['Stoch_K_Fast'].rolling(window=5).mean()
    df['Stoch_D'] = df['Stoch_K'].rolling(window=3).mean()
    
    # Williams Fractal N=3
    is_highest = (df['High'] > df['High'].shift(1)) & (df['High'] > df['High'].shift(2)) & (df['High'] > df['High'].shift(3)) & \
                 (df['High'] > df['High'].shift(-1)) & (df['High'] > df['High'].shift(-2)) & (df['High'] > df['High'].shift(-3))
    is_lowest = (df['Low'] < df['Low'].shift(1)) & (df['Low'] < df['Low'].shift(2)) & (df['Low'] < df['Low'].shift(3)) & \
                (df['Low'] < df['Low'].shift(-1)) & (df['Low'] < df['Low'].shift(-2)) & (df['Low'] < df['Low'].shift(-3))
    
    df['Last_Fractal_High'] = np.nan
    df['Last_Fractal_Low'] = np.nan
    
    df.loc[is_highest.shift(3).fillna(False), 'Last_Fractal_High'] = df['High'].shift(3)
    df.loc[is_lowest.shift(3).fillna(False), 'Last_Fractal_Low'] = df['Low'].shift(3)
    
    df['Last_Fractal_High'] = df['Last_Fractal_High'].ffill()
    df['Last_Fractal_Low'] = df['Last_Fractal_Low'].ffill()
    
    # --- LOGIC ---
    print("Running simulation...")
    trades = []
    
    in_position = False
    current_trade = {}
    
    pullback_touched = False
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
    
    for i in range(1, len(df)):
        if np.isnan(arr_ema100_15m[i]) or np.isnan(arr_stod[i]) or np.isnan(arr_fractal_high[i]):
            continue
            
        current_trend = 1 if arr_ema50_15m[i] > arr_ema100_15m[i] else -1
        if current_trend != trend_15m:
            pullback_touched = False
            sto_ready = False
            trend_15m = current_trend
            
        zone_high = max(arr_ema50_15m[i], arr_ema100_15m[i])
        zone_low = min(arr_ema50_15m[i], arr_ema100_15m[i])
        
        if arr_low[i] <= zone_high and arr_high[i] >= zone_low:
            pullback_touched = True
            
        if pullback_touched:
            if trend_15m == 1 and arr_stok[i] < 20:
                sto_ready = True
            elif trend_15m == -1 and arr_stok[i] > 80:
                sto_ready = True
                
        if in_position:
            if current_trade['Type'] == 'BUY':
                if arr_low[i] <= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['SL']
                    current_trade['PnL'] = current_trade['SL'] - current_trade['Entry_Price']
                    current_trade['Reason'] = 'SL'
                    trades.append(current_trade)
                    in_position = False
                elif arr_high[i] >= current_trade['TP']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['TP']
                    current_trade['PnL'] = current_trade['TP'] - current_trade['Entry_Price']
                    current_trade['Reason'] = 'TP'
                    trades.append(current_trade)
                    in_position = False
            elif current_trade['Type'] == 'SELL':
                if arr_high[i] + spread >= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['SL'] - spread
                    current_trade['PnL'] = current_trade['Entry_Price'] - current_trade['SL'] # SL already includes spread
                    current_trade['Reason'] = 'SL'
                    trades.append(current_trade)
                    in_position = False
                elif arr_low[i] + spread <= current_trade['TP']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['TP'] - spread
                    current_trade['PnL'] = current_trade['Entry_Price'] - current_trade['TP']
                    current_trade['Reason'] = 'TP'
                    trades.append(current_trade)
                    in_position = False
                    
            if not in_position:
                pullback_touched = False
                sto_ready = False
                
        if not in_position and pullback_touched and sto_ready:
            if trend_15m == 1:
                if arr_ema12[i] > arr_ema26[i]:
                    if arr_stok[i-1] < arr_stod[i-1] and arr_stok[i] > arr_stod[i]:
                        entry = arr_close[i] + spread
                        sl = arr_fractal_low[i]
                        risk = entry - sl
                        if risk > 0 and risk < 30: # reasonable SL size
                            tp = entry + 3 * risk
                            current_trade = {'Type': 'BUY', 'Entry_Time': dates[i], 'Entry_Price': entry, 'SL': sl, 'TP': tp, 'Risk': risk}
                            in_position = True
            elif trend_15m == -1:
                if arr_ema12[i] < arr_ema26[i]:
                    if arr_stok[i-1] > arr_stod[i-1] and arr_stok[i] < arr_stod[i]:
                        entry = arr_close[i]
                        sl = arr_fractal_high[i] + spread
                        risk = sl - entry
                        if risk > 0 and risk < 30:
                            tp = entry - 3 * risk
                            current_trade = {'Type': 'SELL', 'Entry_Time': dates[i], 'Entry_Price': entry, 'SL': sl, 'TP': tp, 'Risk': risk}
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
    print("Backtest finished.")
    
    trades_df.to_csv('trades_V1.csv', index=False)
    processed_df.to_pickle('processed_df.pkl')
    
    stats = calculate_statistics(trades_df)
    print("\n=== Backtest Statistics ===")
    for k, v in stats.items():
        print(f"{k}: {v}")
