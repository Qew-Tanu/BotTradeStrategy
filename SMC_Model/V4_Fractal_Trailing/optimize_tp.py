import pandas as pd
import numpy as np
from backtest_engine import load_data, calculate_smc, calculate_statistics

def run_execution(df, tp_ratio=3.0, spread=0.200):
    trades = []
    in_position = False
    current_trade = {}
    
    dates = df.index
    arr_high = df['High'].values
    arr_low = df['Low'].values
    arr_close = df['Close'].values
    
    arr_ob_h = df['OB_High_5m'].values
    arr_ob_l = df['OB_Low_5m'].values
    arr_ob_type = df['OB_Type_5m'].values
    arr_htf_trend = df['HTF_Trend'].values
    arr_hour = df.index.hour.values
    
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
                if arr_high[i] >= current_trade['Entry_Price'] + 2.0 * current_trade['Risk']:
                    current_trade['SL'] = max(current_trade['SL'], current_trade['Entry_Price'])
                    
                if arr_low[i] <= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['SL']
                    current_trade['PnL'] = current_trade['SL'] - current_trade['Entry_Price']
                    current_trade['Reason'] = 'SL' if current_trade['SL'] < current_trade['Entry_Price'] else 'BE'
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
                if arr_low[i] + spread <= current_trade['Entry_Price'] - 2.0 * current_trade['Risk']:
                    current_trade['SL'] = min(current_trade['SL'], current_trade['Entry_Price'] + spread)
                    
                if arr_high[i] + spread >= current_trade['SL']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['SL'] - spread
                    current_trade['PnL'] = current_trade['Entry_Price'] - current_trade['SL'] 
                    current_trade['Reason'] = 'SL' if current_trade['SL'] > current_trade['Entry_Price'] + spread else 'BE'
                    trades.append(current_trade)
                    in_position = False
                elif arr_low[i] + spread <= current_trade['TP']:
                    current_trade['Exit_Time'] = dates[i]
                    current_trade['Exit_Price'] = current_trade['TP'] - spread
                    current_trade['PnL'] = current_trade['Entry_Price'] - current_trade['TP']
                    current_trade['Reason'] = 'TP'
                    trades.append(current_trade)
                    in_position = False
                    
        if not in_position and not ob_mitigated and not np.isnan(active_ob_h):
            if arr_hour[i] >= 9 and arr_hour[i] < 19:
                if arr_ob_type[i] == 1 and arr_htf_trend[i] == 1:
                    if arr_low[i] <= active_ob_h:
                        entry = arr_close[i] + spread
                        sl = active_ob_l - spread
                        risk = entry - sl
                        if risk > 0 and risk < 50:
                            tp = entry + tp_ratio * risk
                            current_trade = {'Type': 'BUY', 'Entry_Time': dates[i], 'Entry_Price': entry, 'SL': sl, 'TP': tp, 'Risk': risk, 'Entry_Index': i, 'Initial_SL': sl}
                            in_position = True
                            ob_mitigated = True
                            
                elif arr_ob_type[i] == -1 and arr_htf_trend[i] == -1:
                    if arr_high[i] >= active_ob_l:
                        entry = arr_close[i]
                        sl = active_ob_h + spread
                        risk = sl - entry
                        if risk > 0 and risk < 50:
                            tp = entry - tp_ratio * risk
                            current_trade = {'Type': 'SELL', 'Entry_Time': dates[i], 'Entry_Price': entry, 'SL': sl, 'TP': tp, 'Risk': risk, 'Entry_Index': i, 'Initial_SL': sl}
                            in_position = True
                            ob_mitigated = True
                            
    return pd.DataFrame(trades)

if __name__ == "__main__":
    print("Loading data...")
    df = load_data('../data/')
    print("Calculating SMC...")
    df = calculate_smc(df)
    
    tp_ratios = [1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0]
    
    print("\n--- TP Optimization Results ---")
    print(f"{'TP Ratio':<10} | {'Trades':<8} | {'Win Rate':<10} | {'Non-Loss':<10} | {'Net PnL':<10} | {'Max DD':<10}")
    print("-" * 75)
    
    for tp in tp_ratios:
        trades_df = run_execution(df, tp_ratio=tp)
        stats = calculate_statistics(trades_df)
        
        trades = stats.get('Total Trades', 0)
        win_rate = stats.get('Win Rate (%)', 0.0)
        non_loss = stats.get('Non-Loss Rate (%)', 0.0)
        pnl = stats.get('Net Profit', 0.0)
        dd = stats.get('Max Drawdown', 0.0)
        
        print(f"1:{tp:<8} | {trades:<8} | {win_rate:<8.2f}% | {non_loss:<8.2f}% | {pnl:<10.2f} | {dd:<10.2f}")
