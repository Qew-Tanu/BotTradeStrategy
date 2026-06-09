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

def run_backtest(df):
    spread = 0.200
    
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

    df_5m_shifted = df_5m.shift(1)
    df['EMA_50_5m'] = df_5m_shifted['EMA_50'].reindex(df.index, method='ffill')
    df['EMA_100_5m'] = df_5m_shifted['EMA_100'].reindex(df.index, method='ffill')
    df['Stoch_K_5m'] = df_5m_shifted['Stoch_K'].reindex(df.index, method='ffill')
    df['Stoch_D_5m'] = df_5m_shifted['Stoch_D'].reindex(df.index, method='ffill')
    df['ATR_5m'] = df_5m_shifted['ATR'].reindex(df.index, method='ffill')
    
    df['Open_5m'] = df_5m_shifted['Open'].reindex(df.index, method='ffill')
    df['High_5m'] = df_5m_shifted['High'].reindex(df.index, method='ffill')
    df['Low_5m'] = df_5m_shifted['Low'].reindex(df.index, method='ffill')
    df['Close_5m'] = df_5m_shifted['Close'].reindex(df.index, method='ffill')
    
    # 1m EMAs
    df['EMA_12'] = df['Close'].ewm(span=12, adjust=False).mean()
    df['EMA_26'] = df['Close'].ewm(span=26, adjust=False).mean()
    
    # Fractals N=3
    is_highest = (df['High'] > df['High'].shift(1)) & (df['High'] > df['High'].shift(2)) & (df['High'] > df['High'].shift(3)) & \
                 (df['High'] > df['High'].shift(-1)) & (df['High'] > df['High'].shift(-2)) & (df['High'] > df['High'].shift(-3))
    is_lowest = (df['Low'] < df['Low'].shift(1)) & (df['Low'] < df['Low'].shift(2)) & (df['Low'] < df['Low'].shift(3)) & \
                (df['Low'] < df['Low'].shift(-1)) & (df['Low'] < df['Low'].shift(-2)) & (df['Low'] < df['Low'].shift(-3))
    
    df.loc[is_highest, 'Is_Fractal_High'] = True
    df.loc[is_lowest, 'Is_Fractal_Low'] = True
    
    df['Last_Fractal_High'] = np.nan
    df['Last_Fractal_Low'] = np.nan
    df.loc[is_highest.shift(3).fillna(False), 'Last_Fractal_High'] = df['High'].shift(3)
    df.loc[is_lowest.shift(3).fillna(False), 'Last_Fractal_Low'] = df['Low'].shift(3)
    df['Last_Fractal_High'] = df['Last_Fractal_High'].ffill()
    df['Last_Fractal_Low'] = df['Last_Fractal_Low'].ffill()
    
    df = calculate_pa(df)
    
    trades = []
    in_position = False
    current_trade = {}
    
    state = 0
    trend_5m = 0
    current_wave_extreme = 0
    bos_level = np.nan
    pa_ready = False
    sto_ready = False
    
    dates = df.index
    arr_high = df['High'].values
    arr_low = df['Low'].values
    arr_close = df['Close'].values
    arr_high_5m = df['High_5m'].values
    arr_low_5m = df['Low_5m'].values
    arr_close_5m = df['Close_5m'].values
    
    arr_ema50_5m = df['EMA_50_5m'].values
    arr_ema100_5m = df['EMA_100_5m'].values
    arr_ema12 = df['EMA_12'].values
    arr_ema26 = df['EMA_26'].values
    arr_stok_5m = df['Stoch_K_5m'].values
    arr_stod_5m = df['Stoch_D_5m'].values
    arr_atr_5m = df['ATR_5m'].values
    arr_fractal_high = df['Last_Fractal_High'].values
    arr_fractal_low = df['Last_Fractal_Low'].values
    arr_pa_bullish = df['PA_Bullish'].values
    arr_pa_bearish = df['PA_Bearish'].values
    
    for i in range(2, len(df)):
        if np.isnan(arr_ema100_5m[i]) or np.isnan(arr_stod_5m[i]) or np.isnan(arr_fractal_high[i]):
            continue
            
        current_trend = 1 if arr_ema50_5m[i] > arr_ema100_5m[i] else -1
        if current_trend != trend_5m:
            state = 0
            pa_ready = False
            sto_ready = False
            trend_5m = current_trend
            current_wave_extreme = arr_high_5m[i] if current_trend == 1 else arr_low_5m[i]
            bos_level = np.nan
            
        zone_high = max(arr_ema50_5m[i], arr_ema100_5m[i])
        zone_low = min(arr_ema50_5m[i], arr_ema100_5m[i])
        touched_zone = (arr_low[i] <= zone_high and arr_high[i] >= zone_low)
        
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
                if arr_pa_bullish[i]:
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
                if arr_pa_bearish[i]:
                    pa_ready = True
                if arr_stok_5m[i] > 80:
                    sto_ready = True
                    
        if in_position:
            if current_trade['Type'] == 'BUY':
                if arr_high[i] >= current_trade['Entry_Price'] + 2.0 * current_trade['Risk']:
                    current_trade['SL'] = max(current_trade['SL'], current_trade['Entry_Price'])
                    
                if arr_low[i] <= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['PnL_USD'] = (current_trade['SL'] - current_trade['Entry_Price']) * current_trade['Lot'] * 100
                    trades.append(current_trade)
                    in_position = False
                elif arr_high[i] >= current_trade['TP']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['PnL_USD'] = (current_trade['TP'] - current_trade['Entry_Price']) * current_trade['Lot'] * 100
                    trades.append(current_trade)
                    in_position = False
            elif current_trade['Type'] == 'SELL':
                if arr_low[i] + spread <= current_trade['Entry_Price'] - 2.0 * current_trade['Risk']:
                    current_trade['SL'] = min(current_trade['SL'], current_trade['Entry_Price'] + spread)
                    
                if arr_high[i] + spread >= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['PnL_USD'] = (current_trade['Entry_Price'] - current_trade['SL']) * current_trade['Lot'] * 100
                    trades.append(current_trade)
                    in_position = False
                elif arr_low[i] + spread <= current_trade['TP']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['PnL_USD'] = (current_trade['Entry_Price'] - current_trade['TP']) * current_trade['Lot'] * 100
                    trades.append(current_trade)
                    in_position = False
                    
        if not in_position and state == 3 and pa_ready and sto_ready:
            if arr_atr_5m[i] < 1.0:
                continue
                
            if trend_5m == 1:
                if arr_ema12[i] > arr_ema26[i] and arr_stok_5m[i] > arr_stod_5m[i]:
                    entry = arr_close[i] + spread
                    sl = arr_fractal_low[i] - (0.5 * arr_atr_5m[i])
                    risk = entry - sl
                    if risk > 0 and risk < 30: 
                        lot_size = math.floor((20.0 / (risk * 100)) * 100) / 100.0
                        if lot_size < 0.01: lot_size = 0.01
                        tp = entry + 3.0 * risk
                        current_trade = {'Type': 'BUY', 'Entry_Price': entry, 'SL': sl, 'TP': tp, 'Risk': risk, 'Lot': lot_size}
                        in_position = True
                        state = 1
                        pa_ready = False
                        sto_ready = False
            elif trend_5m == -1:
                if arr_ema12[i] < arr_ema26[i] and arr_stok_5m[i] < arr_stod_5m[i]:
                    entry = arr_close[i]
                    sl = arr_fractal_high[i] + spread + (0.5 * arr_atr_5m[i])
                    risk = sl - entry
                    if risk > 0 and risk < 30:
                        lot_size = math.floor((20.0 / (risk * 100)) * 100) / 100.0
                        if lot_size < 0.01: lot_size = 0.01
                        tp = entry - 3.0 * risk
                        current_trade = {'Type': 'SELL', 'Entry_Price': entry, 'SL': sl, 'TP': tp, 'Risk': risk, 'Lot': lot_size}
                        in_position = True
                        state = 1
                        pa_ready = False
                        sto_ready = False

    return pd.DataFrame(trades)

if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    df = load_data('../../data/')
    trades_df = run_backtest(df.copy())
    
    trades_df['Exit_Time'] = pd.to_datetime(trades_df['Exit_Time'])
    trades_df = trades_df.sort_values('Exit_Time')
    trades_df['Week'] = trades_df['Exit_Time'].dt.isocalendar().week
    
    total_budget_spent = 0
    total_withdrawn = 0
    busted_weeks = 0
    survived_weeks = 0
    
    print("| สัปดาห์ที่ | จำนวนไม้เทรดจริง | PnL ภายในวีค | ยอดคงเหลือ (จากทุน $100) | สถานะพอร์ต | ถอนกำไรสุทธิสัปดาห์นี้ |")
    print("|---|---|---|---|---|---|")
    
    for week, group in trades_df.groupby('Week'):
        balance = 100.0
        week_pnl = 0
        trades_taken = 0
        status = "✅ รอด"
        
        for _, trade in group.iterrows():
            if balance <= 0:
                break # พอร์ตแตกไปแล้วในสัปดาห์นี้ ไม่ให้เทรดต่อ
                
            balance += trade['PnL_USD']
            week_pnl += trade['PnL_USD']
            trades_taken += 1
            
            if balance <= 0:
                balance = 0
                status = "💥 พอร์ตแตก"
                break
                
        total_budget_spent += 100
        withdrawal = balance
        total_withdrawn += withdrawal
        
        if status == "💥 พอร์ตแตก":
            busted_weeks += 1
        else:
            survived_weeks += 1
            
        net_weekly_profit = withdrawal - 100
        print(f"| Week {week:02d} | {trades_taken} | ${week_pnl:.2f} | ${balance:.2f} | {status} | ${net_weekly_profit:.2f} |")
        
    print("\n")
    print("### 💰 สรุปผลลัพธ์ (โมเดลเติมเงิน $100 ต่อสัปดาห์)")
    print(f"- **จำนวนสัปดาห์ทั้งหมด:** {len(trades_df['Week'].unique())} สัปดาห์")
    print(f"- **รอดชีวิต (เทรดจบวีคโดยพอร์ตไม่แตก):** {survived_weeks} สัปดาห์")
    print(f"- **พอร์ตแตก (ล้าง $100):** {busted_weeks} สัปดาห์")
    print(f"- **เงินลงทุนทั้งหมด (เติมสัปดาห์ละ $100):** ${total_budget_spent:.2f}")
    print(f"- **เงินที่ถอนออกทั้งหมด (ณ สิ้นสัปดาห์):** ${total_withdrawn:.2f}")
    print(f"- **กำไรสุทธิ (Net Profit):** ${total_withdrawn - total_budget_spent:.2f}")
