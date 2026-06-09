import pandas as pd
import numpy as np

# Load Data
df = pd.read_pickle('processed_df_V5_5m.pkl')
trades = pd.read_csv('trades_V5_5m.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])
trades['Exit_Time'] = pd.to_datetime(trades['Exit_Time'])

mfe_list = []
ema_dist_list = []
trend_duration_list = []

for idx, trade in trades.iterrows():
    entry_time = trade['Entry_Time']
    exit_time = trade['Exit_Time']
    
    start_idx = df.index.get_loc(entry_time)
    end_idx = df.index.get_loc(exit_time)
    
    trade_df = df.iloc[start_idx:end_idx+1]
    entry_row = df.loc[entry_time]
    
    # Calculate Maximum Favorable Excursion (MFE)
    if trade['Type'] == 'BUY':
        max_price = trade_df['High'].max()
        mfe_pts = max_price - trade['Entry_Price']
    else:
        min_price = trade_df['Low'].min()
        mfe_pts = trade['Entry_Price'] - min_price
        
    mfe_rr = mfe_pts / trade['Risk'] if trade['Risk'] > 0 else 0
    mfe_list.append(mfe_rr)
    
    # Calculate EMA Distance (Trend Strength at entry)
    ema50 = entry_row['EMA_50_5m']
    ema100 = entry_row['EMA_100_5m']
    ema_dist = abs(ema50 - ema100)
    ema_dist_list.append(ema_dist)
    
trades['MFE_RR'] = mfe_list
trades['EMA_Dist'] = ema_dist_list

losses = trades[trades['PnL'] <= 0]
wins = trades[trades['PnL'] > 0]

print("=== LOSS ANALYSIS ===")
print(f"Total Losses: {len(losses)} (Out of {len(trades)} trades)")
print("")
print("1. Did we set the target too far? (MFE Analysis)")
print(f"- Losses that reached > RR 1.0 before reversing: {len(losses[losses['MFE_RR'] >= 1.0])} trades")
print(f"- Losses that reached > RR 1.5 before reversing: {len(losses[losses['MFE_RR'] >= 1.5])} trades")
print(f"- Losses that reached > RR 2.0 before reversing: {len(losses[losses['MFE_RR'] >= 2.0])} trades")
print(f"- Losses that reached > RR 2.5 before reversing: {len(losses[losses['MFE_RR'] >= 2.5])} trades")

if len(losses) > 0:
    avg_mfe_loss = losses['MFE_RR'].mean()
    print(f"- On average, losing trades go up to RR {avg_mfe_loss:.2f} before reversing and hitting SL.")

print("\n2. Market State Analysis (EMA Ribbon Width)")
# Compare EMA distance of wins vs losses
print(f"- Avg EMA 5m distance for WINS: {wins['EMA_Dist'].mean():.2f}")
print(f"- Avg EMA 5m distance for LOSSES: {losses['EMA_Dist'].mean():.2f}")

# Look at tight EMA
tight_ema_losses = len(losses[losses['EMA_Dist'] < 1.0])
print(f"- Losses occurred when EMA distance < 1.0 (Weak Trend/Sideway): {tight_ema_losses} trades")

# Average Risk in points
print(f"\n3. Stop Loss Distance")
print(f"- Avg SL Distance for WINS: {wins['Risk'].mean():.2f} pts")
print(f"- Avg SL Distance for LOSSES: {losses['Risk'].mean():.2f} pts")
