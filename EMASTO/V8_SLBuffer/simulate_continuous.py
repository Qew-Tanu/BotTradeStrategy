import pandas as pd
import numpy as np
import sys
sys.stdout.reconfigure(encoding='utf-8')

trades = pd.read_csv('trades_V6.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])
trades = trades.sort_values('Entry_Time')

def simulate_continuous(initial_balance):
    balance = initial_balance
    peak_balance = initial_balance
    max_dd = 0
    blown = False
    blown_at = None
    
    balances = []
    dates = []
    
    for idx, trade in trades.iterrows():
        balance += trade['PnL_USD']
        
        if balance > peak_balance:
            peak_balance = balance
            
        dd = peak_balance - balance
        if dd > max_dd:
            max_dd = dd
            
        balances.append(balance)
        dates.append(trade['Entry_Time'])
        
        if balance <= 0:
            blown = True
            blown_at = trade['Entry_Time']
            break
            
    return balances, dates, blown, blown_at, max_dd

initial_capitals = [100, 200, 300, 400, 500, 1000]

print("=== CONTINUOUS RUN (Fixed Risk $20/Trade) ===")
for cap in initial_capitals:
    bals, dts, is_blown, blown_time, mdd = simulate_continuous(cap)
    if is_blown:
        print(f"Initial Cap: ${cap} -> 💥 BLOWN at {blown_time.strftime('%Y-%m-%d')} (Max DD before blow: ${mdd:.2f})")
    else:
        net_profit = bals[-1] - cap
        roi = (net_profit / cap) * 100
        print(f"Initial Cap: ${cap} -> ✅ SURVIVED | Net Profit: ${net_profit:.2f} ({roi:.2f}%) | Max DD: ${mdd:.2f}")

