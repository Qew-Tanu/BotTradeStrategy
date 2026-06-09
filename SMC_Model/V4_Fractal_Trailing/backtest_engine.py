import pandas as pd
import numpy as np
import os
import glob

def load_data(data_folder, year='2026'):
    files = sorted(glob.glob(os.path.join(data_folder, f'DAT_MT_XAUUSD_M1_{year}*.csv')))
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

def calculate_smc(df):
    print("Calculating SMC 15m HTF Filter...")
    df_15m = df.resample('15min').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    df_15m['EMA_50'] = df_15m['Close'].ewm(span=50, adjust=False).mean()
    df_15m['HTF_Trend'] = np.where(df_15m['Close'] > df_15m['EMA_50'], 1, -1)
    df_15m_shifted = df_15m.shift(1)
    df['HTF_Trend'] = df_15m_shifted['HTF_Trend'].reindex(df.index, method='ffill')

    print("Calculating SMC 5m Market Structure...")
    df_5m = df.resample('5min').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    
    is_highest = (df_5m['High'] > df_5m['High'].shift(1)) & (df_5m['High'] > df_5m['High'].shift(2)) & (df_5m['High'] > df_5m['High'].shift(3)) & \
                 (df_5m['High'] > df_5m['High'].shift(-1)) & (df_5m['High'] > df_5m['High'].shift(-2)) & (df_5m['High'] > df_5m['High'].shift(-3))
    is_lowest = (df_5m['Low'] < df_5m['Low'].shift(1)) & (df_5m['Low'] < df_5m['Low'].shift(2)) & (df_5m['Low'] < df_5m['Low'].shift(3)) & \
                (df_5m['Low'] < df_5m['Low'].shift(-1)) & (df_5m['Low'] < df_5m['Low'].shift(-2)) & (df_5m['Low'] < df_5m['Low'].shift(-3))
    
    # Eliminate lookahead bias by shifting the condition 3 bars into the future (when it is actually confirmed)
    df_5m['Swing_High'] = np.where(is_highest.shift(3), df_5m['High'].shift(3), np.nan)
    df_5m['Swing_Low'] = np.where(is_lowest.shift(3), df_5m['Low'].shift(3), np.nan)
    df_5m['Last_Swing_High'] = df_5m['Swing_High'].ffill()
    df_5m['Last_Swing_Low'] = df_5m['Swing_Low'].ffill()
    
    arr_open = df_5m['Open'].values
    arr_high = df_5m['High'].values
    arr_low = df_5m['Low'].values
    arr_close = df_5m['Close'].values
    arr_swing_h = df_5m['Last_Swing_High'].values
    arr_swing_l = df_5m['Last_Swing_Low'].values
    
    ob_high = np.full(len(df_5m), np.nan)
    ob_low = np.full(len(df_5m), np.nan)
    ob_type = np.zeros(len(df_5m))
    
    current_ob_h = np.nan
    current_ob_l = np.nan
    current_ob_t = 0
    last_swing_h_broken = 0.0
    last_swing_l_broken = 0.0
    
    for i in range(5, len(df_5m)):
        if np.isnan(arr_swing_h[i]) or np.isnan(arr_swing_l[i]):
            continue
            
        if arr_close[i] > arr_swing_h[i] and arr_swing_h[i] != last_swing_h_broken:
            last_swing_h_broken = arr_swing_h[i]
            
            lowest_idx = i
            for j in range(i-1, max(0, i-40), -1):
                if arr_low[j] < arr_low[lowest_idx]:
                    lowest_idx = j
            
            # Liquidity Sweep Check: Disabled (Option A) to increase trade frequency
            is_sweep = True
                
            if is_sweep:
                has_fvg = False
                for j in range(lowest_idx, i-1):
                    if arr_low[j+2] > arr_high[j]:
                        has_fvg = True
                        break
                        
                if has_fvg:
                    current_ob_h = arr_high[lowest_idx]
                    current_ob_l = arr_low[lowest_idx]
                    current_ob_t = 1
                
        elif arr_close[i] < arr_swing_l[i] and arr_swing_l[i] != last_swing_l_broken:
            last_swing_l_broken = arr_swing_l[i]
            
            highest_idx = i
            for j in range(i-1, max(0, i-40), -1):
                if arr_high[j] > arr_high[highest_idx]:
                    highest_idx = j
                    
            # Liquidity Sweep Check: Disabled (Option A)
            is_sweep = True
                
            if is_sweep:
                has_fvg = False
                for j in range(highest_idx, i-1):
                    if arr_high[j+2] < arr_low[j]:
                        has_fvg = True
                        break
                        
                if has_fvg:
                    current_ob_h = arr_high[highest_idx]
                    current_ob_l = arr_low[highest_idx]
                    current_ob_t = -1
                
        ob_high[i] = current_ob_h
        ob_low[i] = current_ob_l
        ob_type[i] = current_ob_t
        
    df_5m['OB_High'] = ob_high
    df_5m['OB_Low'] = ob_low
    df_5m['OB_Type'] = ob_type
    
    df_5m_shifted = df_5m.shift(1)
    df['OB_High_5m'] = df_5m_shifted['OB_High'].reindex(df.index, method='ffill')
    df['OB_Low_5m'] = df_5m_shifted['OB_Low'].reindex(df.index, method='ffill')
    df['OB_Type_5m'] = df_5m_shifted['OB_Type'].reindex(df.index, method='ffill')
    
    print("Calculating 1m Fractals for Trailing Stop...")
    # Calculate 1m Fractals N=3
    is_highest_1m = (df['High'] > df['High'].shift(1)) & (df['High'] > df['High'].shift(2)) & (df['High'] > df['High'].shift(3)) & \
                    (df['High'] > df['High'].shift(-1)) & (df['High'] > df['High'].shift(-2)) & (df['High'] > df['High'].shift(-3))
    is_lowest_1m = (df['Low'] < df['Low'].shift(1)) & (df['Low'] < df['Low'].shift(2)) & (df['Low'] < df['Low'].shift(3)) & \
                   (df['Low'] < df['Low'].shift(-1)) & (df['Low'] < df['Low'].shift(-2)) & (df['Low'] < df['Low'].shift(-3))
    
    # Must shift by window size (3) to avoid lookahead bias during iteration
    df['Fractal_High_1m'] = np.where(is_highest_1m.shift(3), df['High'].shift(3), np.nan)
    df['Fractal_Low_1m'] = np.where(is_lowest_1m.shift(3), df['Low'].shift(3), np.nan)
    
    # Get 2nd most recent fractal for looser trailing
    s_high = df['Fractal_High_1m'].dropna().shift(1)
    df['Prev_Fractal_High_1m'] = s_high.reindex(df.index).ffill()
    
    s_low = df['Fractal_Low_1m'].dropna().shift(1)
    df['Prev_Fractal_Low_1m'] = s_low.reindex(df.index).ffill()

    return df

def run_backtest(df, spread=0.200):
    df = calculate_smc(df)
    
    print("Running SMC V4 M1 Execution (Fractal Trailing)...")
    trades = []
    in_position = False
    current_trade = {}
    
    dates = df.index
    arr_open = df['Open'].values
    arr_high = df['High'].values
    arr_low = df['Low'].values
    arr_close = df['Close'].values
    
    arr_ob_h = df['OB_High_5m'].values
    arr_ob_l = df['OB_Low_5m'].values
    arr_ob_type = df['OB_Type_5m'].values
    arr_htf_trend = df['HTF_Trend'].values
    arr_hour = df.index.hour.values
    
    arr_prev_frac_h_1m = df['Prev_Fractal_High_1m'].values
    arr_prev_frac_l_1m = df['Prev_Fractal_Low_1m'].values
    
    ob_mitigated = False
    active_ob_h = np.nan
    active_ob_l = np.nan
    
    for i in range(1, len(df)):
        if arr_ob_h[i] != active_ob_h or arr_ob_l[i] != active_ob_l:
            active_ob_h = arr_ob_h[i]
            active_ob_l = arr_ob_l[i]
            ob_mitigated = False
            
        if in_position:
            if current_trade['Type'] == 'BUY':
                # Fractal Trailing Stop (using 2nd most recent)
                if not np.isnan(arr_prev_frac_l_1m[i]) and arr_prev_frac_l_1m[i] > current_trade['SL']:
                    current_trade['SL'] = arr_prev_frac_l_1m[i] - spread
                    
                # Exit when low hits SL
                if arr_low[i] <= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['SL']
                    current_trade['PnL'] = current_trade['SL'] - current_trade['Entry_Price']
                    current_trade['Reason'] = 'Trailing_SL' if current_trade['SL'] > current_trade['Entry_Price'] else 'SL'
                    trades.append(current_trade)
                    in_position = False
                    
            elif current_trade['Type'] == 'SELL':
                # Fractal Trailing Stop (using 2nd most recent)
                if not np.isnan(arr_prev_frac_h_1m[i]) and (arr_prev_frac_h_1m[i] + spread) < current_trade['SL']:
                    current_trade['SL'] = arr_prev_frac_h_1m[i] + spread
                    
                # Exit when high hits SL
                if arr_high[i] + spread >= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['SL'] - spread
                    current_trade['PnL'] = current_trade['Entry_Price'] - current_trade['SL'] 
                    current_trade['Reason'] = 'Trailing_SL' if current_trade['SL'] < current_trade['Entry_Price'] + spread else 'SL'
                    trades.append(current_trade)
                    in_position = False
                    
        # Entry Logic (Killzones 09:00 - 19:00)
        if not in_position and not ob_mitigated and not np.isnan(active_ob_h):
            if arr_hour[i] >= 9 and arr_hour[i] < 19:
                if arr_ob_type[i] == 1 and arr_htf_trend[i] == 1:
                    # Match MT5 CheckEntryOnNewBar: previous bar low touched OB
                    if arr_low[i-1] <= active_ob_h:
                        entry = arr_open[i] + spread
                        sl = active_ob_l - spread
                        risk = (entry - sl) / 0.01 # Assume 0.01 is 1 point for Gold
                        if risk > 0 and risk <= 5000:
                            current_trade = {'Type': 'BUY', 'Entry_Time': dates[i], 'Entry_Price': entry, 'SL': sl, 'Risk': risk, 'Entry_Index': i, 'Initial_SL': sl}
                            in_position = True
                            ob_mitigated = True
                            
                elif arr_ob_type[i] == -1 and arr_htf_trend[i] == -1:
                    # Match MT5 CheckEntryOnNewBar: previous bar high touched OB
                    if arr_high[i-1] >= active_ob_l:
                        entry = arr_open[i]
                        sl = active_ob_h + spread
                        risk = (sl - entry) / 0.01
                        if risk > 0 and risk <= 5000:
                            current_trade = {'Type': 'SELL', 'Entry_Time': dates[i], 'Entry_Price': entry, 'SL': sl, 'Risk': risk, 'Entry_Index': i, 'Initial_SL': sl}
                            in_position = True
                            ob_mitigated = True
                        
    return pd.DataFrame(trades), df

def calculate_statistics(trades_df):
    if len(trades_df) == 0:
        return {"Error": "No trades executed."}
    
    total_trades = len(trades_df)
    profitable_trades = len(trades_df[trades_df['PnL'] > 0])
    losing_trades = len(trades_df[trades_df['PnL'] < 0])
    be_trades = len(trades_df[trades_df['PnL'] == 0])
    
    win_rate = (profitable_trades / total_trades) * 100
    non_loss_rate = ((profitable_trades + be_trades) / total_trades) * 100
    
    gross_profit = trades_df[trades_df['PnL'] > 0]['PnL'].sum()
    gross_loss = abs(trades_df[trades_df['PnL'] < 0]['PnL'].sum())
    net_profit = gross_profit - gross_loss
    profit_factor = gross_profit / gross_loss if gross_loss != 0 else float('inf')
    
    cumulative_pnl = trades_df['PnL'].cumsum()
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
    print("Loading data...")
    df = load_data('../data/')
    print(f"Data loaded: {len(df)} rows.")
    trades_df, processed_df = run_backtest(df)
    print("SMC Backtest V4 finished.")
    
    if len(trades_df) > 0:
        trades_df.to_csv('trades_SMC.csv', index=False)
        
        stats = calculate_statistics(trades_df)
        print("\n=== SMC Backtest V4 (Trailing Stop) Statistics ===")
        for k, v in stats.items():
            print(f"{k}: {v}")
    else:
        print("No trades found.")
