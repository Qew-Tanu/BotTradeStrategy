import pandas as pd
import numpy as np

# Load Data
df = pd.read_pickle('processed_df_V5_5m.pkl')
trades = pd.read_csv('trades_V5_5m.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])
trades['Exit_Time'] = pd.to_datetime(trades['Exit_Time'])

wins = trades[trades['PnL'] > 0]
print(f"=== BREAK-EVEN (BE) OPTIMIZATION ANALYSIS ===")
print(f"Total Winning Trades (Hit TP 1:3): {len(wins)}\n")

thresholds = [0.5, 1.0, 1.5, 2.0, 2.5]
spread = 0.200

for thresh in thresholds:
    killed_count = 0
    for idx, trade in wins.iterrows():
        entry_time = trade['Entry_Time']
        exit_time = trade['Exit_Time']
        
        start_idx = df.index.get_loc(entry_time)
        end_idx = df.index.get_loc(exit_time)
        
        trade_df = df.iloc[start_idx:end_idx+1]
        
        # Calculate the price that triggers the BE move
        if trade['Type'] == 'BUY':
            trigger_price = trade['Entry_Price'] + (thresh * trade['Risk'])
        else:
            trigger_price = trade['Entry_Price'] - (thresh * trade['Risk'])
        
        triggered = False
        killed = False
        
        for i, row in trade_df.iterrows():
            # 1. Check if it hits the trigger threshold
            if not triggered:
                if trade['Type'] == 'BUY' and row['High'] >= trigger_price:
                    triggered = True
                elif trade['Type'] == 'SELL' and row['Low'] <= trigger_price:
                    triggered = True
            
            # 2. Once triggered, check if it pulls back to Entry Price
            if triggered:
                if trade['Type'] == 'BUY' and row['Low'] <= trade['Entry_Price']:
                    killed = True
                    break
                elif trade['Type'] == 'SELL' and (row['High'] + spread) >= trade['Entry_Price']:
                    killed = True
                    break
                    
        if killed:
            killed_count += 1
            
    survival_rate = ((len(wins) - killed_count) / len(wins)) * 100
    print(f"If we set BE at RR {thresh:.1f}:")
    print(f"  - {killed_count} winning trades would have been KILLED (stopped at BE instead of hitting TP).")
    print(f"  - {len(wins) - killed_count} trades would survive and hit TP.")
    print(f"  - Survival Rate: {survival_rate:.1f}%\n")
